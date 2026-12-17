#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
courbes_privees.py — 1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») :
LES COURBES DE PRIX DES BOOKS (parts/hist_book_*, parts/hist_set1_*, parts/hist_set2_*, formes .jsonl et .jsonl.gz,
suffixes _2, _3…) QUITTENT ENTIÈREMENT LE DÉPÔT PUBLIC. Le coffre R2 privé fait foi ; git n'en reçoit plus aucune
copie — ni la semaine en cours, ni les semaines closes que scripts/hist_r2.py n'avait pas encore sorties.

Même mécanisme que les relevés dérivés (paquet 1057) : scripts/partitions_privees.py, classe Famille. Différences :

  Clé au coffre   parts/hist/<nom du fichier> — LA MÊME que scripts/hist_r2.py (historique figé, 16/10/2026) : une
                  seule copie par partition, un seul manifeste (parts/hist/_manifest.json : taille, SHA-256, lignes),
                  et les lecteurs n'ont qu'une source. Chaque envoi vérifié met à jour l'entrée du manifeste.
  Rédacteur       fetch_book_curves.yml (scripts/fetch_book_curves.py, seul script qui écrit ces partitions) :
                    tirer --ecrivain --semaines 2   avant la collecte (fusion du coffre dans les copies locales) ;
                                                    APRÈS la migration, coffre injoignable = sortie 1 : la collecte est
                                                    sautée (elle ne verrait pas ce qui est déjà collecté et
                                                    redemanderait des matchs), rien n'est perdu ;
                    envoyer                         après compress_hist_partitions.py (qui reste la compression des
                                                    partitions closes, sans nom dans le journal).
                  Une partition déjà au coffre à l'identique (taille du coffre et empreinte du manifeste) n'est ni
                  retéléchargée ni renvoyée.
  Lecteurs        rien à ajouter : r2_io.materialize_hist (R2_HIST_MATERIALIZE=1, déjà posé par tous les workflows qui
                  lisent l'historique, et hist_r2.py pull) rapatrie ce qui manque ET reprend une partition courante
                  plus longue au coffre (fusion par lignes, jamais une ligne locale perdue) ; il exclut ces fichiers
                  de git sur le runner (.git/info/exclude).
  Doublon         .jsonl + .jsonl.gz d'une même partition au coffre (la partition est compressée après avoir été
                  envoyée en clair ; rien n'est jamais supprimé dans R2) : les lignes du .jsonl absentes du .gz y sont
                  ajoutées, puis le manifeste note que le .gz « couvre » ce .jsonl (taille, empreinte) : les lecteurs ne
                  rapatrient plus que le .gz. Les doublons hérités de hist_r2 (bloc hist_r2 du .gitignore) ne sont pas
                  touchés : leur lecture reste celle d'avant (décision à part, voir hist_r2.py).
  Bloc .gitignore « courbes_privees » (motifs /parts/hist_book_*, /parts/hist_set1_*, /parts/hist_set2_*) — à côté du
                  bloc hist_r2, qui reste tel quel : hist_r2.py pull / verifier / annuler marchent comme avant.

SANS R2 — rien ne casse :
  - avant la migration (pas de bloc) : comportement d'avant, les courbes restent dans git (git add) ;
  - après : rien ne va dans git ; la collecte est sautée (tirer sort en 1) ; « envoyer » sort en erreur (job rouge) si
    des courbes de ce passage n'ont pas pu être sauvegardées ; les lecteurs l'annoncent (::warning:: lecture partielle).

INTERRUPTEUR : variable de dépôt COURBES_PRIVEES (indépendante de DERIVES_PRIVES, ETAT_CHAUD, HIST_R2_AUTO).
  prive (défaut, variable absente) : ci-dessus.
  depot : RETOUR ARRIÈRE. Au passage suivant de fetch_book_curves (ou « annuler » à la main) : les partitions qui ne
          sont PAS dans le bloc hist_r2 (donc celles que ce module a sorties, et les suivantes) sont rapatriées du coffre
          et vérifiées, le bloc .gitignore « courbes_privees » est retiré et elles sont remises dans git ; ensuite chaque
          passage les renvoie AUSSI au coffre (qui reste complet). L'historique figé de hist_r2 reste au coffre comme
          avant. Pour revenir au privé : supprimer la variable (ou la mettre à prive) ; le passage suivant refait la
          migration.

Journaux d'Actions publics : des NOMBRES seulement — jamais un nom de fichier, une cote, un book ni un joueur.

Usage : python scripts/courbes_privees.py tirer [--semaines N] [--ecrivain] | envoyer | annuler | etat
"""
import hashlib
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import hist_r2  # noqa: E402
import partitions_privees as PP  # noqa: E402
import r2_io  # noqa: E402

MOTIFS = ['parts/hist_book_*', 'parts/hist_set1_*', 'parts/hist_set2_*']
# groupes nommés a (année), w (semaine) ; les partitions mensuelles (2026-06…, toutes figées) sont reconnues pour la
# migration mais n'appartiennent à aucune semaine
REGEX = re.compile(r'^hist_(?P<marche>book|set1|set2)_(?P<a>\d{4})-(?:W(?P<w>\d{2})|(?P<m>\d{2}))(?:_(\d+))?'
                   r'\.jsonl(\.gz)?$')
PREFIXE = r2_io.FAMILIES['hist']['prefix']
FAMILLE_MANIFESTE = 'hist'
EXCLUSIONS = list(r2_io.COURBES_EXCLUSIONS)
BEGIN = (r2_io.COURBES_BLOC + ' : courbes de prix (hist_book, hist_set1, hist_set2), au coffre privé R2 '
         '(scripts/courbes_privees.py) — ne pas éditer à la main')
END = '# <<< courbes_privees'


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class Courbes(PP.Famille):
    """Famille des courbes : tient le manifeste hist (empreintes) et ne touche jamais l'historique figé de hist_r2."""

    def __init__(self):
        super().__init__(libelle='Courbes de prix', motifs=MOTIFS, regex=REGEX, prefixe=PREFIXE,
                         var_mode='COURBES_PRIVEES', begin=BEGIN, end=END, exclusions=EXCLUSIONS,
                         note_exclude='courbes de prix au coffre privé (scripts/courbes_privees.py)',
                         grace_env='COURBES_GRACE_HEURES', compresse=False,
                         aide_perte='les matchs non sauvegardés seront redemandés au passage suivant')
        self._racine = '.'
        self._man = None
        self._liste = {}
        self._maj = {}
        self._rapatries = set()
        self._now = None

    # ── historique figé de hist_r2 : jamais remis dans git par ce module ────
    def figees(self, racine=None):
        return set(hist_r2.read_block(os.path.join(racine or self._racine, PP.GITIGNORE)))

    # ── manifeste ───────────────────────────────────────────────────────────
    def debut(self, r2):
        self._maj = {}
        self._man = None
        self._liste = {}
        r2_io.hist_oublier()
        self._man = r2_io.load_manifest(r2, FAMILLE_MANIFESTE, use_cache=False)[0].get('files') or {}
        self._liste = self.liste_coffre(r2)

    def deja_au_coffre(self, nom, data):
        ent = (self._man or {}).get(os.path.basename(nom))
        return bool(ent and self._liste.get(os.path.basename(nom)) == len(data) == ent.get('size')
                    and ent.get('sha256') == _sha(data))

    def _entree(self, nom, data, etag):
        nom = os.path.basename(nom)
        e = r2_io.entry_for(FAMILLE_MANIFESTE, nom, data, etag or hashlib.md5(data).hexdigest(),
                            PP.nb_lignes(nom, data))
        ancien = self._maj.get(nom) or (self._man or {}).get(nom) or {}
        if ancien.get('couvre'):                       # un .gz ne fait que grandir : il couvre toujours son .jsonl
            e['couvre'] = ancien['couvre']
        return e

    def noter(self, nom, data, etag):
        self._maj[os.path.basename(nom)] = self._entree(nom, data, etag)

    def a_replier(self, bases, noms_coffre):
        figees = self.figees()
        out = set()
        for b in bases:
            if b in figees or (b + '.gz') in figees:
                continue                               # doublon hérité de hist_r2 : lecture d'avant, pas touché
            c = ((self._maj.get(b + '.gz') or (self._man or {}).get(b + '.gz') or {}).get('couvre') or {})
            if c.get('nom') == b and c.get('size') == noms_coffre.get(b):
                continue                               # déjà replié et noté : rien à télécharger
            out.add(b)
        return out

    def noter_repli(self, b, plat, gz):
        e = self._maj.get(b + '.gz') or self._entree(b + '.gz', gz, None)
        e['couvre'] = {'nom': b, 'size': len(plat), 'sha256': _sha(plat)}
        self._maj[b + '.gz'] = e

    def fin(self, r2):
        maj, self._maj = self._maj, {}
        if not maj or r2 is None:
            return 0
        try:
            r2_io.save_manifest(r2, FAMILLE_MANIFESTE, maj)
        except Exception:  # noqa: BLE001 — les copies sont au coffre, vérifiées ; le manifeste suivra au passage suivant
            return 1
        finally:
            r2_io.hist_oublier()
        return 0

    def vu(self, racine, nom, taille):
        r2_io.hist_vu_noter(racine, nom, taille)

    # ── git : jamais l'historique figé de hist_r2 ───────────────────────────
    def ajouter_git(self, racine='.'):
        """Comportement d'avant (sans coffre avant la migration, ou retour arrière). Comme l'ancien
        « git add -A -- 'parts/hist_*' » (modifications, suppressions des .jsonl compressés) ; les partitions non
        suivies de la fenêtre (et celles qu'un retour arrière a rapatriées) sont ajoutées de force, car ce runner les
        exclut (.git/info/exclude) ; jamais une partition figée du bloc hist_r2 (rapatriée par les lecteurs)."""
        ok = True
        for motif in self.motifs:                     # un motif à la fois : git refuse tout si l'un ne trouve rien
            r = PP._git(racine, 'add', '-A', '--', motif)
            ok = ok and r is not None and (r.returncode == 0 or b'did not match any files' in (r.stderr or b''))
        figees = self.figees(racine)
        fen = PP.fenetre(self._now)
        dans_git = self.suivis(racine)
        d = os.path.join(racine, PP.DOSSIER)
        neufs = [f'{PP.DOSSIER}/{n}' for n in sorted(os.listdir(d) if os.path.isdir(d) else [])
                 if self.est(n) and n not in dans_git and n not in figees
                 and (self.semaine(n) in fen or n in self._rapatries)]
        if neufs:
            r = PP._git(racine, 'add', '-f', '--', *neufs)
            ok = ok and r is not None and r.returncode == 0
        return ok

    def tout_rapatrier(self, r2, racine='.'):
        figees = self.figees(racine)
        voulu = (lambda n: n not in figees and PP.base(n) not in figees)  # noqa: E731
        try:
            self._rapatries = {n for n in self.liste_coffre(r2) if voulu(n)}
        except Exception:  # noqa: BLE001
            return 1
        return self.tirer(r2, racine, None, ecrivain=True, filtre=voulu)['echecs']

    def envoyer(self, r2, racine='.', now=None, m=None):
        self._racine, self._now = racine, now
        try:
            return super().envoyer(r2, racine, now, m)
        finally:
            self._racine, self._now = '.', None

    def annuler(self, r2, racine='.'):
        ancien, self._racine = self._racine, racine
        try:
            return super().annuler(r2, racine)
        finally:
            self._racine = ancien

    def code_tirer(self, st, r2, ecrivain):
        """Rédacteur, APRÈS la migration, coffre injoignable ou lecture incomplète : sortie 1 — la collecte est sautée
        (elle redemanderait des matchs déjà collectés et écrirait dans une partition incomplète)."""
        if ecrivain and self.mode() == 'prive' and self.lire_bloc('.') and (r2 is None or st['echecs']):
            print("::error::courbes de prix : coffre R2 indisponible — collecte sautée à ce passage (rien n'est perdu, "
                  "reprise au passage suivant)")
            return 1
        return 0


F = Courbes()

# interface au niveau du module (comme derives_prives)
mode = F.mode
cle = F.cle
semaine = F.semaine
suivis = F.suivis
lire_bloc = F.lire_bloc
ecrire_bloc = F.ecrire_bloc
exclure = F.exclure
liste_coffre = F.liste_coffre
envoyer_un = F.envoyer_un
replier = F.replier
tirer = F.tirer
migrer = F.migrer
annuler = F.annuler
envoyer = F.envoyer
etat = F.etat


def main(argv=None):
    return F.main(argv, __doc__)


if __name__ == '__main__':
    sys.exit(main())
