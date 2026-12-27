#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/combines_donnees.py — paquet 1141. Écrit workers/algo/combines_donnees.js à partir des deux études des
combinés (basket/nba/etude_combines_nba.json, foot/etude_combines_foot.json) : les corrélations NBA et les verdicts,
pour l'outil privé /compte/admin/combines. Aucune cote, aucun nom. À relancer après chaque nouvelle étude.

Usage : python3 scripts/combines_donnees.py
"""
from __future__ import annotations

import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NBA = os.path.join(RACINE, 'basket', 'nba', 'etude_combines_nba.json')
FOOT = os.path.join(RACINE, 'foot', 'etude_combines_foot.json')
SORTIE = os.path.join(RACINE, 'workers', 'algo', 'combines_donnees.js')


def verdicts(doc, cle_annonce):
    return {t: {'libelle': doc['libelles'][t], 'retenu': bool(v['retenu']), 'n': v['n'], 'gain_ll': v['gain_ll'],
                'lien': v['effet_du_lien'], 'realise': v['realise'], 'annonce': v[cle_annonce],
                'pire_ecart': v.get('pire_ecart_copule', v.get('pire_ecart_grille'))}
            for t, v in sorted(doc['types'].items())}


def contenu(nba, foot):
    d = {'paquet': 1141, 'nba': {'liens': nba['correlations'], 'tiers': nba['tiers_minutes'], 'min_minutes': nba['min_minutes'],
                                 'stats': nba['stats'], 'verdicts': verdicts(nba, 'annonce_copule')},
         'foot': {'verdicts': verdicts(foot, 'annonce_grille')}}
    return ('// Écrit par scripts/combines_donnees.py (paquet 1141) à partir de basket/nba/etude_combines_nba.json et\n'
            '// foot/etude_combines_foot.json — ne pas modifier à la main. Privé : sert à /compte/admin/combines.\n'
            f'export const DONNEES_COMBINES = Object.freeze({json.dumps(d, ensure_ascii=False, sort_keys=True)});\n')


def main():
    with open(NBA, encoding='utf-8') as f:
        nba = json.load(f)
    with open(FOOT, encoding='utf-8') as f:
        foot = json.load(f)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        f.write(contenu(nba, foot))
    print('→', SORTIE)
    return 0


if __name__ == '__main__':
    sys.exit(main())
