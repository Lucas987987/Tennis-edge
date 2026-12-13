#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/alleger.py — paquet 942 (13/12/2026, Lucas : « que la page basket reste rapide »).

La page basket charge le fichier du basket (Europe) et celui de la NBA ; l'historique des matchs de chaque joueur
(joueurs[id].jeux, 40 derniers matchs) en fait plus du tiers. Il part dans un fichier à part, public (rien de réservé :
des feuilles de match), chargé par la page juste après le reste : la liste des matchs s'affiche plus vite.
  - site/algo/<base>.json        : COMPLET, inchangé (lu par les vidéos, les posts, les notifications) ;
  - site/algo/<base>_plus.json   : le même sans « jeux » (servi à l'accès Plus sous /<base>.json) ;
  - site/algo/<base>_libre.json, <base>_compte.json : sans « jeux » ;
  - site/algo/<base>_jeux.json   : {id joueur: jeux} (servi à tous sous /<base>_jeux.json).
"""
import copy


def sans_jeux(doc):
    """→ (copie du document sans les « jeux » des joueurs, {id: jeux})."""
    J = {k: (v or {}).get('jeux') or [] for k, v in (doc.get('joueurs') or {}).items()}
    d = dict(doc)
    d['joueurs'] = {k: {kk: vv for kk, vv in (v or {}).items() if kk != 'jeux'} for k, v in (doc.get('joueurs') or {}).items()}
    return d, J


def sans_jeux_profond(doc):
    """Comme sans_jeux, pour un document qui sera modifié ensuite (copie profonde)."""
    return sans_jeux(copy.deepcopy(doc))
