#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
derives_prives.py — 1057 (17/12/2026, Lucas : « passe les en privé ») : LES RELEVÉS DE NUIT DES MARCHÉS DÉRIVÉS
(parts/hist_derives_*, écrits par scripts/fetch_book_curves.py via scripts/marches_derives.py et par
scripts/rattrapage_derives.py) QUITTENT LE DÉPÔT PUBLIC. Le coffre R2 privé fait foi ; git n'en reçoit plus aucune copie.

Même schéma que les cotes en privé (scripts/cotes_privees.py, scripts/coffre.py), adapté à des partitions
HEBDOMADAIRES en AJOUT SEUL (une par semaine ISO, suffixe _2, _3… au-delà de 70 Mo, compressée en .jsonl.gz une fois
close) : la liste des fichiers n'est pas fixe, d'où ce module plutôt qu'un groupe de coffre.py.

  Clé au coffre   prive/derives/<nom du fichier> (jamais confondue avec prive/archive/…, l'archive de 1014).
  Rédacteurs      tirer --ecrivain au début (la copie du coffre est FUSIONNÉE dans la copie locale : rien de local
                  n'est jamais perdu), puis, après l'écriture, envoyer :
                    1. compresse les partitions closes de la fenêtre (semaine en cours et précédente, 6 h de marge après
                       le changement de semaine, ≥ DERIVES_MIN_MB, 5 Mo comme compress_hist_partitions.py), vérifiées ;
                    2. envoie au coffre les partitions de la fenêtre : fusion par lignes (.jsonl : union des lignes ;
                       .jsonl.gz : r2_io.merge_gz), écriture CONDITIONNELLE (If-Match / If-None-Match) reprise jusqu'à
                       5 fois. Deux runs qui se croisent gardent les lignes des deux ; une version plus courte n'écrase
                       JAMAIS une plus longue. Puis RELECTURE : chaque ligne locale doit être au coffre ;
                    3. MIGRATION (mode prive) : chaque partition encore suivie par git part au coffre (même envoi,
                       même relecture ; une partition suivie absente du disque — compressée dans ce run — est comparée
                       par sa version git) puis sort du suivi (git rm --cached) ; le bloc .gitignore ci-dessous est
                       posé et indexé : un « git add -A » ne peut plus les remettre. Aucun SUPPRIMER.txt : rien n'est
                       retiré avant que le coffre l'ait.
                  Les workflows ne font plus JAMAIS « git add » de ces fichiers (fetch_book_curves les exclut de son
                  « git add -A -- 'parts/hist_*' », rattrapage_derives ne les nomme plus).
  Lecteurs        tirer [--semaines N] : seulement ce qu'ils lisent (selection_du_jour : 2 semaines ; bilan_derives,
                  decalages, etude_marches_derives, carte_valeur : tout). Une copie suivie par git présente sur le
                  disque n'est jamais touchée (transition) ; une copie suivie mais absente du disque (extrait partiel)
                  est reprise de git si le coffre ne l'a pas. Les fichiers rapatriés sont exclus de git sur le runner
                  (.git/info/exclude) : jamais republiés, même avant que le bloc .gitignore soit arrivé.
  Doublon .jsonl / .jsonl.gz d'une même partition au coffre (rien n'est jamais supprimé dans R2) : on lit le .gz ; à
                  chaque passage d'un rédacteur, les lignes du .jsonl absentes du .gz y sont ajoutées (repli).

SANS R2 (secrets absents ou coffre en panne) — rien ne casse :
  - avant la migration (pas de bloc .gitignore) : comportement d'avant, les partitions restent dans git (git add) ;
    rien n'est retiré de git ;
  - après la migration : rien ne va dans git ; « envoyer » sort en erreur (job rouge) avec le nombre de fichiers non
    sauvegardés — le rattrapage (rattrapage_derives.yml) peut redemander les matchs Pinnacle manquants ;
  - lecteurs : lecture des copies locales seulement.

INTERRUPTEUR : variable de dépôt DERIVES_PRIVES (indépendante d'ETAT_CHAUD, dont la valeur ne change rien ici).
  prive (défaut, variable absente) : ci-dessus.
  depot : RETOUR ARRIÈRE. Au passage suivant d'un rédacteur (ou « annuler » à la main) : toutes les partitions sont
          rapatriées du coffre et vérifiées, le bloc .gitignore est retiré et elles sont remises dans git (git add -f) ;
          ensuite chaque passage les renvoie AUSSI au coffre (qui reste complet) et les remet dans git. Rien n'est perdu.
          Sans coffre en mode depot : les partitions présentes sur le runner sont remises dans git, le reste au passage
          suivant (le bloc .gitignore n'est retiré qu'une fois TOUT rapatrié et vérifié).
          Pour revenir au privé : supprimer la variable (ou la mettre à prive) ; le passage suivant refait la migration.

Journaux d'Actions publics : des NOMBRES seulement — jamais un nom de fichier, une cote, un book ni un joueur.

Usage : python scripts/derives_prives.py tirer [--semaines N] [--ecrivain] | envoyer | annuler | etat
"""
import datetime as dt
import gzip
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import coffre as C  # noqa: E402
import r2_io  # noqa: E402

DOSSIER = 'parts'
MOTIF = 'parts/hist_derives_*'
REGEX = re.compile(r'^hist_derives_(\d{4})-W(\d{2})(?:_(\d+))?\.jsonl(\.gz)?$')
PREFIXE = C.PREFIXE + 'derives/'
GITIGNORE = '.gitignore'
EXCLUSION = '/parts/hist_derives_*'
BEGIN = ('# >>> derives_prives : relevés des marchés dérivés, au coffre privé R2 (scripts/derives_prives.py) '
         '— ne pas éditer à la main')
END = '# <<< derives_prives'
GRACE_H = float(os.environ.get('DERIVES_GRACE_HEURES', '6'))
MIN_MB = float(os.environ.get('DERIVES_MIN_MB', '5'))
ESSAIS = 5


# ── noms, semaines ───────────────────────────────────────────────────────────

def mode(environ=None):
    m = str((environ if environ is not None else os.environ).get('DERIVES_PRIVES', 'prive')).strip().lower()
    return m if m in ('prive', 'depot') else 'prive'


def cle(nom):
    return PREFIXE + os.path.basename(nom)


def semaine(nom):
    """« 2026-W51 » d'un nom de partition, ou None."""
    m = REGEX.match(os.path.basename(nom))
    return f"{m.group(1)}-W{m.group(2)}" if m else None


def base(nom):
    nom = os.path.basename(nom)
    return nom[:-3] if nom.endswith('.gz') else nom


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


def fige(nom, now=None):
    """Partition close : semaine passée, et plus de GRACE_H heures après le changement de semaine."""
    s = semaine(nom)
    now = _maintenant(now)
    if s is None or s >= _libelle(now):
        return False
    lundi = (now - dt.timedelta(days=now.isoweekday() - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    if s == _libelle(lundi - dt.timedelta(days=1)) and now < lundi + dt.timedelta(hours=GRACE_H):
        return False
    return True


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


def _lire(p):
    try:
        with open(p, 'rb') as f:
            return f.read()
    except OSError:
        return None


def _chemin(racine, nom):
    return os.path.join(racine, DOSSIER, os.path.basename(nom))


def _type(nom):
    return 'application/gzip' if str(nom).endswith('.gz') else 'application/x-ndjson'


# ── git ──────────────────────────────────────────────────────────────────────

def _git(racine, *args):
    try:
        return subprocess.run(['git', '-C', racine, *args], capture_output=True)
    except OSError:
        return None


def suivis(racine='.'):
    """Noms des partitions dérivées suivies par git (présentes ou non sur le disque)."""
    r = _git(racine, 'ls-files', '-z', '--', MOTIF)
    if r is None or r.returncode != 0:
        return set()
    return {os.path.basename(p) for p in r.stdout.decode('utf-8', 'replace').split('\0') if REGEX.match(os.path.basename(p))}


def version_git(racine, nom):
    """Octets de la version indexée par git (extrait partiel : téléchargée à la demande), ou None."""
    r = _git(racine, 'cat-file', 'blob', f':{DOSSIER}/{os.path.basename(nom)}')
    return r.stdout if r is not None and r.returncode == 0 else None


def lire_bloc(racine='.'):
    t = _lire(os.path.join(racine, GITIGNORE))
    return t is not None and BEGIN.encode('utf-8') in t


def ecrire_bloc(racine='.', present=True):
    """Pose (ou retire) le bloc .gitignore. Rend True si le fichier a changé."""
    p = os.path.join(racine, GITIGNORE)
    t = (_lire(p) or b'').decode('utf-8')
    avant = t
    if BEGIN in t:
        tete, reste = t.split(BEGIN, 1)
        queue = reste.split(END, 1)[1] if END in reste else ''
        t = tete.rstrip('\n') + '\n' + queue.lstrip('\n')
    if present:
        t = t.rstrip('\n') + '\n\n' + '\n'.join([BEGIN, EXCLUSION, END]) + '\n'
    if t == avant:
        return False
    with open(p, 'w', encoding='utf-8') as f:
        f.write(t)
    return True


def exclure(racine='.'):
    """Exclut les relevés de git sur CE runner (.git/info/exclude, jamais publié)."""
    p = os.path.join(racine, '.git', 'info', 'exclude')
    if not os.path.isdir(os.path.dirname(p)):
        return False
    deja = (_lire(p) or b'').decode('utf-8', 'replace').splitlines()
    if EXCLUSION not in deja:
        with open(p, 'a', encoding='utf-8') as f:
            f.write('\n# relevés des marchés dérivés au coffre privé (scripts/derives_prives.py)\n' + EXCLUSION + '\n')
    return True


def ajouter_git(racine='.'):
    """Comportement d'avant (sans coffre avant la migration, ou retour arrière) : les relevés vont dans git."""
    r = _git(racine, 'add', '-A', '-f', '--', MOTIF)
    return r is not None and r.returncode == 0


# ── coffre ───────────────────────────────────────────────────────────────────

def liste_coffre(r2):
    """{nom: taille} des partitions dérivées au coffre."""
    out = {}
    for k, taille in r2.list(PREFIXE):
        n = k[len(PREFIXE):]
        if '/' not in n and REGEX.match(n):
            out[n] = taille
    return out


def preferes(noms):
    """{base: nom à lire} — le .jsonl.gz quand les deux formes existent."""
    out = {}
    for n in sorted(noms):
        b = base(n)
        if n.endswith('.gz') or b not in out:
            out[b] = n
    return out


def envoyer_un(r2, nom, data):
    """Fusionne data dans la copie du coffre (écriture conditionnelle), puis RELIT : True si chaque ligne de data y est.
    Rend (ok, version du coffre). Jamais d'exception : un coffre en panne rend (False, None)."""
    try:
        return _envoyer_un(r2, nom, data)
    except Exception:  # noqa: BLE001
        return False, None


def _envoyer_un(r2, nom, data):
    k = cle(nom)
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
    got = r2.get_with_etag(k)                         # relecture : l'empreinte de chaque ligne locale doit y être
    if got is None:
        return False, None
    try:
        return (not manquantes(nom, got[0], nom, data)), got[0]
    except Exception:  # noqa: BLE001 — copie du coffre illisible : non vérifiée
        return False, None


def replier(r2, bases, noms_coffre=None):
    """Doublon .jsonl / .jsonl.gz au coffre : les lignes du .jsonl absentes du .gz y sont ajoutées. Rend les échecs."""
    noms = noms_coffre if noms_coffre is not None else liste_coffre(r2)
    echecs = 0
    for b in sorted(bases):
        if b not in noms or b + '.gz' not in noms:
            continue
        plat, gz = r2.get(cle(b)), r2.get(cle(b + '.gz'))
        if plat is None or gz is None:
            continue
        try:
            reste = manquantes(b + '.gz', gz, b, plat)
        except Exception:  # noqa: BLE001
            echecs += 1
            continue
        if reste and not envoyer_un(r2, b + '.gz', r2_io.gz_member(reste))[0]:
            echecs += 1
    return echecs


# ── tirer (lecteurs et rédacteurs) ───────────────────────────────────────────

def tirer(r2, racine='.', semaines=None, ecrivain=False):
    """Rapatrie dans parts/ les partitions des semaines voulues (None : toutes).
    Rend {'coffre': n, 'git_garde': n, 'git_repris': n, 'echecs': n}."""
    S = None if semaines is None else set(semaines)
    st = {'coffre': 0, 'git_garde': 0, 'git_repris': 0, 'echecs': 0}
    os.makedirs(os.path.join(racine, DOSSIER), exist_ok=True)
    exclure(racine)
    dans_git = suivis(racine)
    try:
        au_coffre = liste_coffre(r2) if r2 is not None else {}
    except Exception:  # noqa: BLE001 — coffre indisponible : copies locales seulement
        au_coffre, st['echecs'] = {}, st['echecs'] + 1
    voulu = (lambda n: S is None or semaine(n) in S)
    choix = preferes([n for n in au_coffre if voulu(n)])
    bases = set(choix) | {base(n) for n in dans_git if voulu(n)}
    for b in sorted(bases):
        formes = (b, b + '.gz')
        sur_disque = [n for n in formes if os.path.exists(_chemin(racine, n))]
        if not ecrivain and any(n in dans_git for n in sur_disque):
            st['git_garde'] += 1                         # transition : la copie git du checkout n'est pas touchée
            continue
        n = choix.get(b)
        if n is not None:
            try:
                distant = r2.get(cle(n))
                local = _lire(_chemin(racine, n))
                neuf = fusion(n, distant, local)
            except Exception:  # noqa: BLE001
                st['echecs'] += 1
                continue
            if neuf is not None and neuf != local:
                r2_io._write_atomic(_chemin(racine, n), neuf)
            st['coffre'] += 1
            autre = b if n.endswith('.gz') else b + '.gz'
            pa = _chemin(racine, autre)
            if os.path.exists(pa):                       # l'autre forme locale : ses lignes sont-elles toutes dans n ?
                try:
                    reste = manquantes(n, neuf, autre, _lire(pa))
                except Exception:  # noqa: BLE001
                    reste = [b'?']
                if reste:                                # jamais perdues : ajoutées à la forme lue
                    ajout = r2_io.gz_member(reste) if n.endswith('.gz') else b''.join(l_ + b'\n' for l_ in reste)
                    r2_io._write_atomic(_chemin(racine, n), fusion(n, neuf, ajout))
                if autre not in dans_git:
                    os.remove(pa)
            continue
        for n in formes:                                 # pas au coffre : la version git (extrait partiel)
            if n in dans_git and not os.path.exists(_chemin(racine, n)):
                v = version_git(racine, n)
                if v is not None:
                    r2_io._write_atomic(_chemin(racine, n), v)
                    st['git_repris'] += 1
    return st


# ── envoyer (rédacteurs) ─────────────────────────────────────────────────────

def compresser(racine='.', now=None, min_mb=MIN_MB):
    """Compresse les partitions closes de la fenêtre (vérifiées avant de supprimer le .jsonl). Rend le nombre."""
    F = fenetre(now)
    n = 0
    for nom in sorted(os.listdir(os.path.join(racine, DOSSIER)) if os.path.isdir(os.path.join(racine, DOSSIER)) else []):
        p = _chemin(racine, nom)
        if not REGEX.match(nom) or nom.endswith('.gz') or semaine(nom) not in F or not fige(nom, now):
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


def migrer(r2, racine='.'):
    """Partitions suivies par git → coffre (vérifiées) → git rm --cached. Rend (sorties, gardées)."""
    sorties = gardees = 0
    au_coffre = None
    for nom in sorted(suivis(racine)):
        p = _chemin(racine, nom)
        ok = False
        if os.path.exists(p):
            ok = envoyer_un(r2, nom, _lire(p) or b'')[0]
        else:                                            # compressée dans ce run (ou extrait partiel) : version git
            v = version_git(racine, nom)
            if v is not None:
                try:
                    if au_coffre is None:
                        au_coffre = liste_coffre(r2)
                    lu = preferes([n for n in au_coffre if base(n) == base(nom)]).get(base(nom))
                    ok = lu is not None and not manquantes(lu, r2.get(cle(lu)), nom, v)
                except Exception:  # noqa: BLE001
                    ok = False
                if not ok:
                    ok = envoyer_un(r2, nom, v)[0]
        r = _git(racine, 'rm', '-q', '--cached', '--', f'{DOSSIER}/{nom}') if ok else None
        if r is not None and r.returncode == 0:
            sorties += 1
        else:
            gardees += 1
    return sorties, gardees


def annuler(r2, racine='.'):
    """RETOUR ARRIÈRE : tout rapatrier du coffre, retirer le bloc .gitignore, remettre dans git. Rend 0 / 1."""
    if r2 is None:
        return 1
    st = tirer(r2, racine, None, ecrivain=True)
    if st['echecs']:
        return 1
    if ecrire_bloc(racine, present=False):
        _git(racine, 'add', '--', GITIGNORE)
    return 0 if ajouter_git(racine) else 1


def envoyer(r2, racine='.', now=None, m=None):
    """Fin de passage d'un rédacteur. Rend (code, bilan) — code 1 seulement si des relevés risquent d'être perdus."""
    m = m or mode()
    bloc = lire_bloc(racine)
    st = {'envoyes': 0, 'compresses': 0, 'sortis': 0, 'gardes': 0, 'echecs': 0, 'git': False}
    locaux = lambda: sorted(n for n in (os.listdir(os.path.join(racine, DOSSIER))  # noqa: E731
                                        if os.path.isdir(os.path.join(racine, DOSSIER)) else [])
                            if REGEX.match(n) and semaine(n) in fenetre(now))
    if m == 'depot':
        if r2 is not None:
            for nom in locaux():
                st['envoyes' if envoyer_un(r2, nom, _lire(_chemin(racine, nom)) or b'')[0] else 'echecs'] += 1
            if bloc and annuler(r2, racine):
                st['echecs'] += 1
        st['git'] = ajouter_git(racine)
        return 0, st
    if r2 is None:
        if bloc:
            st['echecs'] = len(locaux())
            return (1 if st['echecs'] else 0), st
        st['git'] = ajouter_git(racine)                  # avant la migration, sans coffre : comme avant
        return 0, st
    exclure(racine)
    st['compresses'] = compresser(racine, now)
    for nom in locaux():
        st['envoyes' if envoyer_un(r2, nom, _lire(_chemin(racine, nom)) or b'')[0] else 'echecs'] += 1
    if st['echecs'] and not bloc:                        # avant la migration, coffre en panne : rien ne se perd
        st['git'] = ajouter_git(racine)
        return 0, st
    if st['echecs']:
        return 1, st
    st['sortis'], st['gardes'] = migrer(r2, racine)
    try:                                                 # doublons .jsonl / .jsonl.gz au coffre (seules les paires sont lues)
        noms = liste_coffre(r2)
        st['echecs'] += replier(r2, {base(n) for n in noms}, noms)
    except Exception:  # noqa: BLE001 — le repli attendra le passage suivant
        pass
    if ecrire_bloc(racine, present=True):
        _git(racine, 'add', '--', GITIGNORE)
    return 0, st


def etat(r2, racine='.'):
    au_coffre = liste_coffre(r2) if r2 is not None else {}
    return {'git': len(suivis(racine)), 'coffre': len(au_coffre), 'octets_coffre': sum(au_coffre.values()),
            'bloc': lire_bloc(racine), 'mode': mode()}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    action = argv[0] if argv else ''
    if action not in ('tirer', 'envoyer', 'annuler', 'etat'):
        print(__doc__)
        return 2
    sem = None
    if '--semaines' in argv[:-1]:
        try:
            sem = semaines_recentes(int(argv[argv.index('--semaines') + 1]))
        except ValueError:
            print(__doc__)
            return 2
    m = mode()
    r2 = r2_io.client(quiet=True)
    if action == 'tirer':
        st = tirer(r2, '.', sem, ecrivain='--ecrivain' in argv)
        print(f"Relevés dérivés (mode {m}{'' if r2 else ', R2 absent'}) : {st['coffre']} fichier(s) du coffre, "
              f"{st['git_garde']} copie(s) git gardée(s), {st['git_repris']} reprise(s) de git, {st['echecs']} échec(s)")
        if st['echecs']:
            print(f"::warning::relevés dérivés : {st['echecs']} lecture(s) au coffre impossible(s) — lecture partielle")
        return 0
    if action == 'etat':
        e = etat(r2)
        print(f"Relevés dérivés (mode {e['mode']}) : {e['git']} fichier(s) suivis par git, {e['coffre']} au coffre "
              f"({e['octets_coffre'] / 1e6:.1f} Mo), bloc .gitignore {'posé' if e['bloc'] else 'absent'}")
        return 0
    if action == 'annuler':
        code = annuler(r2)
        print(f"Relevés dérivés : retour au dépôt {'fait' if code == 0 else 'IMPOSSIBLE (coffre indisponible ?) — rien changé'}")
        return code
    code, st = envoyer(r2, '.', None, m)
    print(f"Relevés dérivés (mode {m}{'' if r2 else ', R2 absent'}) : {st['envoyes']} fichier(s) envoyé(s) et "
          f"vérifié(s) au coffre, {st['compresses']} compressé(s), {st['sortis']} sorti(s) du dépôt public, "
          f"{st['gardes']} gardé(s) dans git, {st['echecs']} échec(s){', ajoutés à git (comme avant)' if st['git'] else ''}")
    if code:
        print(f"::error::relevés dérivés : {st['echecs']} fichier(s) de ce passage NON sauvegardés au coffre (R2 "
              f"indisponible) — rattrapage_derives.yml peut redemander les matchs manquants")
    elif st['echecs'] or st['gardes']:
        print(f"::warning::relevés dérivés : {st['echecs']} échec(s), {st['gardes']} fichier(s) encore dans git — "
              f"repris au passage suivant")
    return code


if __name__ == '__main__':
    sys.exit(main())
