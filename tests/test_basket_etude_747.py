"""747 : étude basket (simulation par possessions contre Elo), règle écrite avant le calcul."""
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_possessions as B  # noqa: E402


def test_regle_dans_l_en_tete():
    s = (R / 'basket/etude_possessions.py').read_text(encoding='utf-8')
    tete = s[:s.index('import datetime')]
    for x in ('2021-22 → 2025-26', '2020-21 exclue', 'au moins 1 000 matchs', 'gain ≥ 0,001', '2 erreurs types',
              'EuroLeague ET en EuroCup', '2015-16 → 2019-20', 'Aucune cote'):
        assert x in tete


def test_loi_des_points():
    v = np.array([0.5, 0.1, 0.3, 0.1])
    d = B.puissance(v, 3)
    assert abs(d.sum() - 1) < 1e-12 and len(d) == 10
    L = B.loi_points(1.0, [0.3, 0.5, 0.2], 70.5)
    assert abs(L.sum() - 1) < 1e-9
    assert abs(float(np.dot(np.arange(len(L)), L)) - 70.5) < 1e-6        # espérance = possessions × points par possession


def test_proba_symetrique_et_monotone():
    p, ec, to = B.proba_victoire(1.05, [0.3, 0.5, 0.2], 1.05, [0.3, 0.5, 0.2], 72)
    assert abs(p - 0.5) < 1e-6 and abs(ec) < 1e-9 and abs(to - 151.2) < 1e-6
    assert B.proba_victoire(1.10, [0.3, 0.5, 0.2], 1.05, [0.3, 0.5, 0.2], 72)[0] > 0.6


def test_elo_et_neutre():
    M = [{'comp': 'E', 'saison': 2021, 'tour': 'RS', 'dom': 'A', 'ext': 'B', 'pd': 80, 'pe': 70},
         {'comp': 'E', 'saison': 2021, 'tour': 'FF', 'dom': 'C', 'ext': 'D', 'pd': 80, 'pe': 70}]
    P = B.elo(M, 20, 80, 0.8, 0)
    assert P[0] > 0.6 and abs(P[1] - 0.5) < 1e-9                          # Final Four : terrain neutre


def test_resultat_publie():
    import json
    r = json.loads((R / 'basket/etude_possessions.json').read_text(encoding='utf-8'))
    assert r['juge']['n'] >= 1000 and 'retenu' in r and set(r['par_competition']) == {'E', 'U'}
