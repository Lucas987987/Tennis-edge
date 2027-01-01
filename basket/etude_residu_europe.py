#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_residu_europe.py — paquet 1253 (31/12/2026, Lucas : « On fait tout »). La même question que l'étude NBA 1251
(basket/nba/etude_residu_nba.py), pour l'EuroLeague et l'EuroCup, CHAQUE COMPÉTITION JUGÉE À PART : l'écart d'une équipe
entre ses victoires réelles et ses victoires attendues (somme des % d'avant-match de l'algo) sur ses derniers matchs
améliore-t-il le % du match suivant ?

RÈGLES ÉCRITES AVANT LE CALCUL (ne changent pas après) :
  • Base : le % de l'algo Europe (etude_possessions.possessions_simulees, réglages du candidat publié, pente comprise),
    rejoué au fil de l'eau, tous les matchs de la compétition (saison régulière et phases finales).
  • Écart, variantes A (10 matchs), B (20 matchs), C (10 matchs, matchs serrés seuls : 5 points ou moins) et règle de
    décision : celles de l'étude NBA 1251, sans changement (moins de 5 matchs : écart 0).
  • β appris sur les saisons 2008 à 2020 ; jugement sur P1 = 2021 à 2023 et P2 = 2024 et 2025 ; RETENUE si log loss ET
    Brier meilleurs que la base sur P1 ET P2 ; plusieurs : la plus forte baisse de log loss sur P1. La saison en cours
    (2026) n'entre pas.
  • EuroLeague (E) et EuroCup (U) : deux verdicts séparés.

Écrit basket/etude_residu_europe.json. Des nombres seulement dans le journal.
"""
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, 'nba'))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
import etude_residu_nba as RN  # noqa: E402

APPRENTISSAGE = (2008, 2020)
P1, P2 = (2021, 2023), (2024, 2025)
COMPS = ('E', 'U')
SORTIE = os.path.join(ICI, 'etude_residu_europe.json')


def etudier(M, p):
    """Même calcul que l'étude NBA, avec les périodes Europe."""
    sauve = RN.APPRENTISSAGE, RN.P1, RN.P2
    RN.APPRENTISSAGE, RN.P1, RN.P2 = APPRENTISSAGE, P1, P2
    try:
        return RN.etudier(M, p)
    finally:
        RN.APPRENTISSAGE, RN.P1, RN.P2 = sauve


def reglage_retenu(comp, racine=None):
    """Production : (n, serrés, β) retenus pour la compétition, ou None."""
    try:
        with open(os.path.join(racine or ICI, 'etude_residu_europe.json') if racine is None else
                  os.path.join(racine, 'basket', 'etude_residu_europe.json'), encoding='utf-8') as f:
            d = (json.load(f).get('competitions') or {}).get(comp) or {}
        k = (d.get('verdict') or {}).get('retenue')
        return (RN.VARIANTES[k]['n'], RN.VARIANTES[k]['serres'], float(d['variantes'][k]['beta'])) if k in RN.VARIANTES else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def decalage_courant(tout, P, comp, saison, dom, ext, reglage):
    """Production : décalage du logit pour un match à venir, d'après les matchs JOUÉS de la saison de la compétition
    (tout : matchs triés, futurs compris ; P : % de base alignés, None pour un match sans %)."""
    if not reglage:
        return 0.0
    M = [m for m, x in zip(tout, P) if not m.get('futur') and x is not None and m['comp'] == comp]
    pv = [x for m, x in zip(tout, P) if not m.get('futur') and x is not None and m['comp'] == comp]
    return RN.decalage_courant([dict(m, type='reguliere') for m in M], pv, saison, dom, ext, reglage)


def main(argv):
    import etude_possessions as EP
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    M = EP.charger(os.path.join(racine, 'basket', 'brut'))
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    out = {'regles': {'apprentissage': APPRENTISSAGE, 'p1': P1, 'p2': P2, 'variantes': RN.VARIANTES}, 'competitions': {}}
    for c in COMPS:
        idx = [i for i, m in enumerate(M) if m['comp'] == c and R[i] and APPRENTISSAGE[0] <= m['saison'] <= P2[1]]
        Mc = [M[i] for i in idx]
        pc = [float(EP.pente(R[i][0], eq['pente'])) for i in idx]
        out['competitions'][c] = etudier(Mc, pc)
    with open(os.path.join(racine, 'basket', 'etude_residu_europe.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('Écart réel − attendu (Europe) :', json.dumps({c: {'n': v['n'], 'verdict': v['verdict']['retenue'],
          'variantes': {k: [x['beta'], x['p1']['gain_log_loss'], x['p2']['gain_log_loss']] for k, x in v['variantes'].items()}}
          for c, v in out['competitions'].items()}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
