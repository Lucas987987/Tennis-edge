#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
partitions_privees.py — 1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») :
le MÉCANISME COMMUN des partitions hebdomadaires en AJOUT SEUL qui quittent le dépôt public pour le coffre R2 privé.

Né de scripts/derives_prives.py (paquet 1057, relevés des marchés dérivés), généralisé ici sans rien changer à son
comportement : derives_prives.py n'est plus qu'une configuration de cette classe (même clé, même bloc .gitignore, même
interrupteur DERIVES_PRIVES, mêmes messages), et scripts/courbes_privees.py en est la seconde (parts/hist_book_*,
parts/hist_set1_*, parts/hist_set2_*, interrupteur COURBES_PRIVEES).

Une FAMILLE = des partitions parts/<préfixe>_<AAAA>-W<ss>[_n].jsonl[.gz] (une par semaine ISO, suffixe _2, _3… au-delà
de 70 Mo, compressées en .jsonl.gz une fois closes), dont la liste n'est pas fixe. Pour chacune :

  Rédacteurs  tirer --ecrivain au début (la copie du coffre est FUSIONNÉE dans la copie locale : rien de local n'est
              jamais perdu), puis, après l'écriture, envoyer :
                1. (si la famille le fait) compresse les partitions closes de la fenêtre, vérifiées ;
                2. envoie au coffre les partitions de la fenêtre (semaine en cours et précédente) : fusion par lignes
                   (.jsonl : union des lignes ; .jsonl.gz : r2_io.merge_gz), écriture CONDITIONNELLE (If-Match /
                   If-None-Match) reprise jusqu'à 5 fois ; deux runs qui se croisent gardent les lignes des deux ; une
                   version plus courte n'écrase JAMAIS une plus longue. Puis RELECTURE : chaque ligne locale doit y être ;
                3. MIGRATION (mode prive) : chaque partition encore suivie par git part au coffre (même envoi, même
                   relecture ; absente du disque — compressée dans ce run — : comparée par sa version git) puis sort du
                   suivi (git rm --cached) ; le bloc .gitignore de la famille est posé et indexé.
  Lecteurs    tirer [--semaines N] (ou, pour les courbes, r2_io.materialize_hist) : seulement ce qu'ils lisent ; les
              fichiers rapatriés sont exclus de git sur le runner (.git/info/exclude), jamais republiés.

SANS R2 — rien ne casse : avant la migration, comportement d'avant (git add) ; après, rien ne va dans git et « envoyer »
sort en erreur (job rouge) avec un NOMBRE de fichiers non sauvegardés.
INTERRUPTEUR (variable de dépôt propre à chaque famille) : prive (défaut) | depot (retour arrière : tout est rapatrié du
coffre, vérifié, le bloc .gitignore retiré et les partitions remises dans git ; le coffre reste complet).
Journaux d'Actions publics : des NOMBRES seulement — jamais un nom de fichier, une cote, un book ni un joueur.
"""
import datetime as dt
import gzip
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import coffre as C  # noqa: E402
import r2_io  # noqa: E402

DOSSIER = 'parts'
GITIGNORE = '.gitignore'
ESSAIS = 5


# ── semaines (communes à toutes les familles) ────────────────────────────────

def _maintenant(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return now if now.tzinfo else now.replace(tzinfo=dt.timezone.utc)


def _libelle(d):
    a, s, _ = d.isocalendar()
    return f"{a}-W{s:02d}"


def semaines_recentes(n, now=None):
    """Les n dernières semaines ISO (celle en cours comprise)."""
    now = _maintenant(now)
    return {_libelle(now - dt.timedelta(days=7 * k)) for k in range(max(1, int(n)))}


def fenetre(now=None):
    """Semaines qu'un rédacteur peut écrire : celle en cours et la précédente (run de dimanche 23 h 45 fini lundi)."""
    return semaines_recentes(2, now)


def base(nom):
    nom = os.path.basename(nom)
    return nom[:-3] if nom.endswith('.gz') else nom


# ── lignes et fusions (ajout seul) ───────────────────────────────────────────

def lignes(nom, octets):
    """Lignes non vides (octets, sans le saut de ligne) d'une partition .jsonl ou .jsonl.gz."""
    if octets is None:
        return []
    if str(nom).endswith('.gz'):
        return r2_io.gz_line_list(octets)
    return [l_ for l_ in octets.split(b'\n') if l_.strip()]


def manquantes(nom_ref, ref, nom, octets):
    """Lignes de (nom, octets) absentes de (nom_ref, ref)."""
    vues = set(lignes(nom_ref, ref))
    return [l_ for l_ in lignes(nom, octets) if l_ not in vues]


def fusion(nom, distant, local):
    """Version qui contient distant ET les lignes de local (jamais plus courte que distant)."""
    if distant is None:
        return local
    if local is None or local == distant:
        return distant
    if str(nom).endswith('.gz'):
        return r2_io.merge_gz(distant, local)
    return C.union_jsonl(distant, local)


def preferes(noms):
    """{base: nom à lire} — le .jsonl.gz quand les deux formes existent."""
    out = {}
    for n in sorted(noms):
        b = base(n)
        if n.endswith('.gz') or b not in out:
            out[b] = n
    return out


def nb_lignes(nom, octets):
    return r2_io.gz_lines(octets) if str(nom).endswith('.gz') else sum(1 for l_ in octets.split(b'\n') if l_.strip())


def _lire(p):
    try:
        with open(p, 'rb') as f:
            return f.read()
    except OSError:
        return None


def _type(nom):
    return 'application/gzip' if str(nom).endswith('.gz') else 'application/x-ndjson'


def _git(racine, *args):
    try:
        return subprocess.run(['git', '-C', racine, *args], capture_output=True)
    except OSError:
        return None


class Famille:
    """Une famille de partitions privées. Les sous-classes peuvent tenir un manifeste (voir courbes_privees)."""

    def __init__(self, *, libelle, motifs, regex, prefixe, var_mode, begin, end, exclusions, note_exclude,
                 grace_env, min_mb_env=None, min_mb=5.0, compresse=True, aide_perte=''):
        self.libelle = libelle                  # « Relevés dérivés » : début des lignes du journal
        self.motifs = list(motifs)              # chemins git : ['parts/hist_derives_*']
        self.regex = regex                      # groupes nommés a (année) et w (semaine, absente pour un mois)
        self.prefixe = prefixe                  # clé au coffre : <prefixe><nom du fichier>
        self.var_mode = var_mode
        self.begin, self.end = begin, end
        self.exclusions = list(exclusions)      # lignes du bloc .gitignore et de .git/info/exclude
        self.note_exclude = note_exclude
        self.grace_h = float(os.environ.get(grace_env, '6'))
        self.min_mb = float(os.environ.get(min_mb_env, str(min_mb))) if min_mb_env else float(min_mb)
        self.compresse = compresse
        self.aide_perte = aide_perte

    # ── noms ────────────────────────────────────────────────────────────────
    def mode(self, environ=None):
        m = str((environ if environ is not None else os.environ).get(self.var_mode, 'prive')).strip().lower()
        return m if m in ('prive', 'depot') else 'prive'

    def cle(self, nom):
        return self.prefixe + os.path.basename(nom)

    def est(self, nom):
        return bool(self.regex.match(os.path.basename(nom)))

    def semaine(self, nom):
        """« 2026-W51 » d'un nom de partition, ou None (autre nom, ou partition mensuelle)."""
        m = self.regex.match(os.path.basename(nom))
        return f"{m.group('a')}-W{m.group('w')}" if m and m.group('w') else None

    def fige(self, nom, now=None):
        """Partition close : semaine passée, et plus de grace_h heures après le changement de semaine."""
        s = self.semaine(nom)
        now = _maintenant(now)
        if s is None or s >= _libelle(now):
            return False
        lundi = (now - dt.timedelta(days=now.isoweekday() - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
        if s == _libelle(lundi - dt.timedelta(days=1)) and now < lundi + dt.timedelta(hours=self.grace_h):
            return False
        return True

    def _chemin(self, racine, nom):
        return os.path.join(racine, DOSSIER, os.path.basename(nom))

    # ── git ─────────────────────────────────────────────────────────────────
    def suivis(self, racine='.'):
        """Noms des partitions de la famille suivies par git (présentes ou non sur le disque)."""
        r = _git(racine, 'ls-files', '-z', '--', *self.motifs)
        if r is None or r.returncode != 0:
            return set()
        return {os.path.basename(p) for p in r.stdout.decode('utf-8', 'replace').split('\0') if self.est(p)}

    def version_git(self, racine, nom):
        """Octets de la version indexée par git (extrait partiel : téléchargée à la demande), ou None."""
        r = _git(racine, 'cat-file', 'blob', f':{DOSSIER}/{os.path.basename(nom)}')
        return r.stdout if r is not None and r.returncode == 0 else None

    def lire_bloc(self, racine='.'):
        t = _lire(os.path.join(racine, GITIGNORE))
        return t is not None and self.begin.encode('utf-8') in t

    def ecrire_bloc(self, racine='.', present=True):
        """Pose (ou retire) le bloc .gitignore. Rend True si le fichier a changé."""
        p = os.path.join(racine, GITIGNORE)
        t = (_lire(p) or b'').decode('utf-8')
        avant = t
        if self.begin in t:
            tete, reste = t.split(self.begin, 1)
            queue = reste.split(self.end, 1)[1] if self.end in reste else ''
            t = tete.rstrip('\n') + '\n' + queue.lstrip('\n')
        if present:
            t = t.rstrip('\n') + '\n\n' + '\n'.join([self.begin, *self.exclusions, self.end]) + '\n'
        if t == avant:
            return False
        with open(p, 'w', encoding='utf-8') as f:
            f.write(t)
        return True

    def exclure(self, racine='.'):
        """Exclut les partitions de git sur CE runner (.git/info/exclude, jamais publié)."""
        p = os.path.join(racine, '.git', 'info', 'exclude')
        if not os.path.isdir(os.path.dirname(p)):
            return False
        deja = (_lire(p) or b'').decode('utf-8', 'replace').splitlines()
        manque = [e for e in self.exclusions if e not in deja]
        if manque:
            with open(p, 'a', encoding='utf-8') as f:
                f.write('\n# ' + self.note_exclude + '\n' + '\n'.join(manque) + '\n')
        return True

    def ajouter_git(self, racine='.'):
        """Comportement d'avant (sans coffre avant la migration, ou retour arrière) : les partitions vont dans git."""
        r = _git(racine, 'add', '-A', '-f', '--', *self.motifs)
        return r is not None and r.returncode == 0

    # ── coffre ──────────────────────────────────────────────────────────────
    def liste_coffre(self, r2):
        """{nom: taille} des partitions de la famille au coffre."""
        out = {}
        for k, taille in r2.list(self.prefixe):
            n = k[len(self.prefixe):]
            if '/' not in n and self.est(n):
                out[n] = taille
        return out

    # crochets des sous-classes (manifeste des courbes) — rien pour une famille sans manifeste
    def debut(self, r2):
        """Début d'un passage de rédacteur."""

    def deja_au_coffre(self, nom, data):
        """True si le coffre a déjà, vérifiée, exactement cette version (évite deux téléchargements)."""
        return False

    def noter(self, nom, data, etag):
        """Une version vérifiée au coffre (pour le manifeste)."""

    def fin(self, r2):
        """Fin d'un passage : rend le nombre d'échecs (manifeste non écrit…)."""
        return 0

    def a_replier(self, bases, noms_coffre):
        """Doublons .jsonl / .jsonl.gz du coffre à replier à ce passage."""
        return bases

    def noter_repli(self, b, plat, gz):
        """Le .gz couvre désormais toutes les lignes du .jsonl b (vérifié)."""

    def vu(self, racine, nom, taille):
        """La version du coffre de cette taille est fusionnée dans la copie locale."""

    def envoyer_un(self, r2, nom, data):
        """Fusionne data dans la copie du coffre (écriture conditionnelle), puis RELIT : True si chaque ligne de data y
        est. Rend (ok, version du coffre). Jamais d'exception : un coffre en panne rend (False, None)."""
        try:
            if self.deja_au_coffre(nom, data):
                return True, data
            return self._envoyer_un(r2, nom, data)
        except Exception:  # noqa: BLE001
            return False, None

    def _envoyer_un(self, r2, nom, data):
        k = self.cle(nom)
        for _ in range(ESSAIS):
            got = r2.get_with_etag(k)
            try:
                cible = fusion(nom, got[0] if got else None, data)
            except r2_io.DivergentData:
                return False, None
            if got is not None and cible == got[0]:
                break
            try:
                r2.put(k, cible, create_only=got is None, if_match=got[1] if got else None, content_type=_type(nom))
                break
            except r2_io.PreconditionFailed:
                continue
        else:
            return False, None
        got = r2.get_with_etag(k)                     # relecture : l'empreinte de chaque ligne locale doit y être
        if got is None:
            return False, None
        try:
            ok = not manquantes(nom, got[0], nom, data)
        except Exception:  # noqa: BLE001 — copie du coffre illisible : non vérifiée
            return False, None
        if ok:
            self.noter(nom, got[0], got[1])
        return ok, got[0]

    def replier(self, r2, bases, noms_coffre=None):
        """Doublon .jsonl / .jsonl.gz au coffre : les lignes du .jsonl absentes du .gz y sont ajoutées. Rend les échecs."""
        noms = noms_coffre if noms_coffre is not None else self.liste_coffre(r2)
        echecs = 0
        for b in sorted(self.a_replier(set(bases), noms)):
            if b not in noms or b + '.gz' not in noms:
                continue
            plat, gz = r2.get(self.cle(b)), r2.get(self.cle(b + '.gz'))
            if plat is None or gz is None:
                continue
            try:
                reste = manquantes(b + '.gz', gz, b, plat)
            except Exception:  # noqa: BLE001
                echecs += 1
                continue
            if reste:
                ok, gz = self.envoyer_un(r2, b + '.gz', r2_io.gz_member(reste))
                if not ok:
                    echecs += 1
                    continue
                try:                                  # le .gz relu doit couvrir tout le .jsonl
                    ok = not manquantes(b + '.gz', gz, b, plat)
                except Exception:  # noqa: BLE001
                    ok = False
                if not ok:
                    echecs += 1
                    continue
            self.noter_repli(b, plat, gz)
        return echecs

    # ── tirer (lecteurs et rédacteurs) ──────────────────────────────────────
    def tirer(self, r2, racine='.', semaines=None, ecrivain=False, filtre=None):
        """Rapatrie dans parts/ les partitions des semaines voulues (None : toutes ; filtre(nom) : en plus, seulement
        ces noms). Rend {'coffre': n, 'git_garde': n, 'git_repris': n, 'echecs': n}."""
        S = None if semaines is None else set(semaines)
        st = {'coffre': 0, 'git_garde': 0, 'git_repris': 0, 'echecs': 0}
        os.makedirs(os.path.join(racine, DOSSIER), exist_ok=True)
        self.exclure(racine)
        dans_git = self.suivis(racine)
        try:
            au_coffre = self.liste_coffre(r2) if r2 is not None else {}
        except Exception:  # noqa: BLE001 — coffre indisponible : copies locales seulement
            au_coffre, st['echecs'] = {}, st['echecs'] + 1
        voulu = (lambda n: (S is None or self.semaine(n) in S) and (filtre is None or filtre(n)))
        choix = preferes([n for n in au_coffre if voulu(n)])
        bases = set(choix) | {base(n) for n in dans_git if voulu(n)}
        for b in sorted(bases):
            formes = (b, b + '.gz')
            sur_disque = [n for n in formes if os.path.exists(self._chemin(racine, n))]
            if not ecrivain and any(n in dans_git for n in sur_disque):
                st['git_garde'] += 1                     # transition : la copie git du checkout n'est pas touchée
                continue
            n = choix.get(b)
            if n is not None:
                try:
                    distant = r2.get(self.cle(n))
                    local = _lire(self._chemin(racine, n))
                    neuf = fusion(n, distant, local)
                except Exception:  # noqa: BLE001
                    st['echecs'] += 1
                    continue
                if neuf is not None and neuf != local:
                    r2_io._write_atomic(self._chemin(racine, n), neuf)
                st['coffre'] += 1
                autre = b if n.endswith('.gz') else b + '.gz'
                pa = self._chemin(racine, autre)
                if os.path.exists(pa):                   # l'autre forme locale : ses lignes sont-elles toutes dans n ?
                    try:
                        reste = manquantes(n, neuf, autre, _lire(pa))
                    except Exception:  # noqa: BLE001
                        reste = [b'?']
                    if reste:                            # jamais perdues : ajoutées à la forme lue
                        ajout = r2_io.gz_member(reste) if n.endswith('.gz') else b''.join(l_ + b'\n' for l_ in reste)
                        r2_io._write_atomic(self._chemin(racine, n), fusion(n, neuf, ajout))
                    if autre not in dans_git:
                        os.remove(pa)
                if distant is not None:
                    self.vu(racine, n, len(distant))
                continue
            for n in formes:                             # pas au coffre : la version git (extrait partiel)
                if n in dans_git and not os.path.exists(self._chemin(racine, n)):
                    v = self.version_git(racine, n)
                    if v is not None:
                        r2_io._write_atomic(self._chemin(racine, n), v)
                        st['git_repris'] += 1
        return st

    # ── envoyer (rédacteurs) ────────────────────────────────────────────────
    def compresser(self, racine='.', now=None, min_mb=None):
        """Compresse les partitions closes de la fenêtre (vérifiées avant de supprimer le .jsonl). Rend le nombre."""
        min_mb = self.min_mb if min_mb is None else min_mb
        F = fenetre(now)
        n = 0
        d = os.path.join(racine, DOSSIER)
        for nom in sorted(os.listdir(d) if os.path.isdir(d) else []):
            p = self._chemin(racine, nom)
            if not self.est(nom) or nom.endswith('.gz') or self.semaine(nom) not in F or not self.fige(nom, now):
                continue
            if os.path.exists(p + '.gz') or os.path.getsize(p) < min_mb * 1e6 or os.path.getsize(p) == 0:
                continue
            data = _lire(p)
            gz = gzip.compress(data, compresslevel=6, mtime=0)
            if gzip.decompress(gz) != data:
                continue
            r2_io._write_atomic(p + '.gz', gz)
            if _lire(p + '.gz') == gz:
                os.remove(p)
                n += 1
        return n

    def migrer(self, r2, racine='.'):
        """Partitions suivies par git → coffre (vérifiées) → git rm --cached. Rend (sorties, gardées)."""
        sorties = gardees = 0
        au_coffre = None
        for nom in sorted(self.suivis(racine)):
            p = self._chemin(racine, nom)
            ok = False
            if os.path.exists(p):
                ok = self.envoyer_un(r2, nom, _lire(p) or b'')[0]
            else:                                        # compressée dans ce run (ou extrait partiel) : version git
                v = self.version_git(racine, nom)
                if v is not None:
                    try:
                        if au_coffre is None:
                            au_coffre = self.liste_coffre(r2)
                        lu = preferes([n for n in au_coffre if base(n) == base(nom)]).get(base(nom))
                        ok = lu is not None and not manquantes(lu, r2.get(self.cle(lu)), nom, v)
                    except Exception:  # noqa: BLE001
                        ok = False
                    if not ok:
                        ok = self.envoyer_un(r2, nom, v)[0]
            r = _git(racine, 'rm', '-q', '--cached', '--', f'{DOSSIER}/{nom}') if ok else None
            if r is not None and r.returncode == 0:
                sorties += 1
            else:
                gardees += 1
        return sorties, gardees

    def tout_rapatrier(self, r2, racine='.'):
        """Pour le retour arrière : rapatrie ce qui doit revenir dans git. Rend le nombre d'échecs."""
        return self.tirer(r2, racine, None, ecrivain=True)['echecs']

    def annuler(self, r2, racine='.'):
        """RETOUR ARRIÈRE : tout rapatrier du coffre, retirer le bloc .gitignore, remettre dans git. Rend 0 / 1."""
        if r2 is None:
            return 1
        if self.tout_rapatrier(r2, racine):
            return 1
        if self.ecrire_bloc(racine, present=False):
            _git(racine, 'add', '--', GITIGNORE)
        return 0 if self.ajouter_git(racine) else 1

    def locaux(self, racine='.', now=None):
        d = os.path.join(racine, DOSSIER)
        F = fenetre(now)
        return sorted(n for n in (os.listdir(d) if os.path.isdir(d) else []) if self.est(n) and self.semaine(n) in F)

    def envoyer(self, r2, racine='.', now=None, m=None):
        """Fin de passage d'un rédacteur. Rend (code, bilan) — code 1 seulement si des partitions risquent d'être
        perdues."""
        m = m or self.mode()
        bloc = self.lire_bloc(racine)
        st = {'envoyes': 0, 'compresses': 0, 'sortis': 0, 'gardes': 0, 'echecs': 0, 'git': False}
        if m == 'depot':
            if r2 is not None:
                self.debut(r2)
                for nom in self.locaux(racine, now):
                    st['envoyes' if self.envoyer_un(r2, nom, _lire(self._chemin(racine, nom)) or b'')[0]
                       else 'echecs'] += 1
                st['echecs'] += self.fin(r2)
                if bloc and self.annuler(r2, racine):
                    st['echecs'] += 1
            st['git'] = self.ajouter_git(racine)
            return 0, st
        if r2 is None:
            if bloc:
                st['echecs'] = len(self.locaux(racine, now))
                return (1 if st['echecs'] else 0), st
            st['git'] = self.ajouter_git(racine)          # avant la migration, sans coffre : comme avant
            return 0, st
        self.exclure(racine)
        try:
            self.debut(r2)
        except Exception:  # noqa: BLE001 — coffre illisible : chaque envoi échouera et sera compté
            pass
        if self.compresse:
            st['compresses'] = self.compresser(racine, now)
        for nom in self.locaux(racine, now):
            st['envoyes' if self.envoyer_un(r2, nom, _lire(self._chemin(racine, nom)) or b'')[0] else 'echecs'] += 1
        if st['echecs'] and not bloc:                     # avant la migration, coffre en panne : rien ne se perd
            self.fin(r2)
            st['git'] = self.ajouter_git(racine)
            return 0, st
        if st['echecs']:
            self.fin(r2)
            return 1, st
        st['sortis'], st['gardes'] = self.migrer(r2, racine)
        try:                                              # doublons .jsonl / .jsonl.gz au coffre
            noms = self.liste_coffre(r2)
            st['echecs'] += self.replier(r2, {base(n) for n in noms}, noms)
        except Exception:  # noqa: BLE001 — le repli attendra le passage suivant
            pass
        st['echecs'] += self.fin(r2)
        if self.ecrire_bloc(racine, present=True):
            _git(racine, 'add', '--', GITIGNORE)
        return 0, st

    def etat(self, r2, racine='.'):
        au_coffre = self.liste_coffre(r2) if r2 is not None else {}
        return {'git': len(self.suivis(racine)), 'coffre': len(au_coffre), 'octets_coffre': sum(au_coffre.values()),
                'bloc': self.lire_bloc(racine), 'mode': self.mode()}

    # ── ligne de commande ───────────────────────────────────────────────────
    def code_tirer(self, st, r2, ecrivain):
        """Code de sortie de « tirer » (0 : la famille des relevés dérivés ne bloque jamais son rédacteur)."""
        return 0

    def main(self, argv=None, usage=''):
        argv = list(sys.argv[1:] if argv is None else argv)
        action = argv[0] if argv else ''
        if action not in ('tirer', 'envoyer', 'annuler', 'etat'):
            print(usage)
            return 2
        sem = None
        if '--semaines' in argv[:-1]:
            try:
                sem = semaines_recentes(int(argv[argv.index('--semaines') + 1]))
            except ValueError:
                print(usage)
                return 2
        m = self.mode()
        r2 = r2_io.client(quiet=True)
        L = self.libelle
        if action == 'tirer':
            ecrivain = '--ecrivain' in argv
            st = self.tirer(r2, '.', sem, ecrivain=ecrivain)
            print(f"{L} (mode {m}{'' if r2 else ', R2 absent'}) : {st['coffre']} fichier(s) du coffre, "
                  f"{st['git_garde']} copie(s) git gardée(s), {st['git_repris']} reprise(s) de git, {st['echecs']} échec(s)")
            if st['echecs']:
                print(f"::warning::{L.lower()} : {st['echecs']} lecture(s) au coffre impossible(s) — lecture partielle")
            return self.code_tirer(st, r2, ecrivain)
        if action == 'etat':
            e = self.etat(r2)
            print(f"{L} (mode {e['mode']}) : {e['git']} fichier(s) suivis par git, {e['coffre']} au coffre "
                  f"({e['octets_coffre'] / 1e6:.1f} Mo), bloc .gitignore {'posé' if e['bloc'] else 'absent'}")
            return 0
        if action == 'annuler':
            code = self.annuler(r2)
            print(f"{L} : retour au dépôt {'fait' if code == 0 else 'IMPOSSIBLE (coffre indisponible ?) — rien changé'}")
            return code
        code, st = self.envoyer(r2, '.', None, m)
        print(f"{L} (mode {m}{'' if r2 else ', R2 absent'}) : {st['envoyes']} fichier(s) envoyé(s) et "
              f"vérifié(s) au coffre, {st['compresses']} compressé(s), {st['sortis']} sorti(s) du dépôt public, "
              f"{st['gardes']} gardé(s) dans git, {st['echecs']} échec(s){', ajoutés à git (comme avant)' if st['git'] else ''}")
        if code:
            print(f"::error::{L.lower()} : {st['echecs']} fichier(s) de ce passage NON sauvegardés au coffre (R2 "
                  f"indisponible) — {self.aide_perte}")
        elif st['echecs'] or st['gardes']:
            print(f"::warning::{L.lower()} : {st['echecs']} échec(s), {st['gardes']} fichier(s) encore dans git — "
                  f"repris au passage suivant")
        return code
