"""764 : absents récents (« incertains »), bloc fiabilité, score en direct."""
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import previsions as P  # noqa: E402
import fiabilite_basket as F  # noqa: E402

H = (R / 'algo/basket.html').read_text(encoding='utf-8')


def _m(i, joueurs):
    return {'comp': 'E', 'saison': 2026, 'num': i, 'joueurs': {'AAA': [(p, np.zeros(3), p) for p in joueurs]}}


def test_absents_recents():
    M = [_m(1, ['x', 'y', 'z']), _m(2, ['x', 'y', 'z']), _m(3, ['x', 'y']), _m(4, ['x'])]
    assert P.absents_recents(M, 'E', 2026, 'AAA') == {'z'}          # y a joué le 3e, z aucun des 2 derniers
    assert P.absents_recents(M[:1], 'E', 2026, 'AAA') == set()       # moins de 2 matchs : rien
    s = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert "e['incertain'] = 1" in s


def test_fiabilite():
    assert F.favori(30, 70, 80) == (70, 1) and F.favori(60, 70, 80) == (60, 0)
    T = F.tranches([(55, 1), (57, 0), (72, 1)])
    assert T == [{'de': 50, 'a': 60, 'n': 2, 'annonce': 56.0, 'reel': 50.0}, {'de': 70, 'a': 80, 'n': 1, 'annonce': 72.0, 'reel': 100.0}]
    J = json.loads((R / 'basket/fiabilite_basket.json').read_text(encoding='utf-8'))
    assert J['equipes']['E']['n'] > 1000 and J['equipes']['U']['n'] > 500
    assert 'points' in J['joueurs']['calibrees']
    assert "'fiabilite': fiabilite()" in (R / 'basket/previsions.py').read_text(encoding='utf-8')


def test_page_764():
    for x in ('function blocFiabilite', "r.n >= 30 ? dec(r.reel, 0)", '⚠️ absent des 2 derniers matchs', 'sa présence est incertaine',
              "fetch('/basket/direct.json'", 'setInterval(suivreDirect, 45000)', 'avant : '):
        assert x in H, x


def test_six_stats_de_plus_764():
    q = P.questions_calibrees_764()
    assert set(q) == {'minutes', 't3_reussis', 'lf_tentes', 'rebonds_off', 'pertes', 'interceptions'}
    assert "'questions2': questions_calibrees_764()" in (R / 'basket/previsions.py').read_text(encoding='utf-8')
    for x in ('function pAuMoinsStat(loi, T, att, n)', '(D.questions2 || {})[k]', '16 statistiques sur 18'):
        assert x in H, x
