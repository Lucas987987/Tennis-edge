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

1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») : le mécanisme est désormais
commun (scripts/partitions_privees.py, classe Famille) ; ce module n'en est plus que la configuration — comportement,
clés, bloc .gitignore, interrupteur et messages inchangés. Les courbes des books en sont la seconde famille
(scripts/courbes_privees.py).

Usage : python scripts/derives_prives.py tirer [--semaines N] [--ecrivain] | envoyer | annuler | etat
"""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import coffre as C  # noqa: E402
import partitions_privees as PP  # noqa: E402
import r2_io  # noqa: E402,F401 — gardé pour les appelants (r2_io.client)

DOSSIER = PP.DOSSIER
MOTIF = 'parts/hist_derives_*'
# 1058 : groupes nommés (a : année, w : semaine) pour le mécanisme commun — mêmes noms acceptés qu'en 1057
REGEX = re.compile(r'^hist_derives_(?P<a>\d{4})-W(?P<w>\d{2})(?:_(\d+))?\.jsonl(\.gz)?$')
PREFIXE = C.PREFIXE + 'derives/'
GITIGNORE = PP.GITIGNORE
EXCLUSION = '/parts/hist_derives_*'
BEGIN = ('# >>> derives_prives : relevés des marchés dérivés, au coffre privé R2 (scripts/derives_prives.py) '
         '— ne pas éditer à la main')
END = '# <<< derives_prives'
ESSAIS = PP.ESSAIS

F = PP.Famille(libelle='Relevés dérivés', motifs=[MOTIF], regex=REGEX, prefixe=PREFIXE, var_mode='DERIVES_PRIVES',
               begin=BEGIN, end=END, exclusions=[EXCLUSION],
               note_exclude='relevés des marchés dérivés au coffre privé (scripts/derives_prives.py)',
               grace_env='DERIVES_GRACE_HEURES', min_mb_env='DERIVES_MIN_MB', compresse=True,
               aide_perte='rattrapage_derives.yml peut redemander les matchs manquants')
GRACE_H = F.grace_h
MIN_MB = F.min_mb

# ── l'interface de 1057, inchangée ───────────────────────────────────────────
semaines_recentes = PP.semaines_recentes
fenetre = PP.fenetre
base = PP.base
lignes = PP.lignes
manquantes = PP.manquantes
fusion = PP.fusion
preferes = PP.preferes
mode = F.mode
cle = F.cle
semaine = F.semaine
fige = F.fige
suivis = F.suivis
version_git = F.version_git
lire_bloc = F.lire_bloc
ecrire_bloc = F.ecrire_bloc
exclure = F.exclure
ajouter_git = F.ajouter_git
liste_coffre = F.liste_coffre
envoyer_un = F.envoyer_un
replier = F.replier
tirer = F.tirer
compresser = F.compresser
migrer = F.migrer
annuler = F.annuler
envoyer = F.envoyer
etat = F.etat


def main(argv=None):
    return F.main(argv, __doc__)


if __name__ == '__main__':
    sys.exit(main())
