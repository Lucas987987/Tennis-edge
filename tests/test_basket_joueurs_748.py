"""748 : étude basket joueur par joueur (toutes les statistiques), règle écrite avant le calcul."""
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_joueurs as J  # noqa: E402


def test_regle_et_stats():
    s = (R / 'basket/etude_joueurs.py').read_text(encoding='utf-8')
    tete = s[:s.index('import datetime')]
    for x in ('gain ≥ 2 %', '2 erreurs types', 'EuroLeague ET en EuroCup', 'entre\n    75 % et 85 %', 'ne donne pas les compositions'):
        assert x.replace('\n    ', ' ') in tete.replace('\n    ', ' ')
    assert len(J.STATS) == 18 and J.NOMS[0] == 'minutes' and 'evaluation' in J.NOMS


def test_minutes_et_pond():
    assert J.minutes('31:58') > 31.9 and J.minutes('DNP') == 0.0
    p = J.Pond(2)
    p.ajouter(np.array([10.0, 20.0]), 1.0, 0.5)
    p.ajouter(np.array([20.0, 40.0]), 1.0, 0.5)
    assert np.allclose(p.s / p.w, [50 / 3, 100 / 3])


def test_evaluer_et_couverture():
    v = np.zeros(J.NS)
    v[1] = 10
    t, p = v.copy(), v.copy()
    t[1], p[1] = 14, 11
    L = [(0, 'E', 2022, v, t, p, p, 'x', 'X'), (1, 'U', 2022, v, t, p, p, 'y', 'Y')]
    r = J.evaluer(L, 1, J.JUGER, False)
    assert r['n'] == 2 and r['gain_pct'] == 75.0
    Q = [(0.0, 100.0, -2.0, 2.0)]
    assert J.couverture(L, 1, False, Q, J.JUGER) == 100.0


def test_resultat():
    r = json.loads((R / 'basket/etude_joueurs.json').read_text(encoding='utf-8'))
    assert set(r['stats']) == set(J.NOMS)
    assert all('retenu' in x and 'couverture_80_pct' in x for x in r['stats'].values())
