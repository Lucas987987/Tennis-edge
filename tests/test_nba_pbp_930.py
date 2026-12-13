"""930 : collecte du jeu par jeu NBA (ESPN) — lecture tolérante, reprise, rien de public."""
import json
import pathlib
import sys
import time

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import collecte_pbp_nba as CP  # noqa: E402

J = {'header': {'competitions': [{'competitors': [{'team': {'id': '2', 'abbreviation': 'BOS'}}, {'team': {'id': '14', 'abbreviation': 'MIA'}}]}]},
     'plays': [{'period': {'number': 1}, 'clock': {'displayValue': '11:42'}, 'team': {'id': '2'}, 'type': {'id': '92', 'text': 'Jump Shot'},
                'scoringPlay': True, 'scoreValue': 2, 'homeScore': 2, 'awayScore': 0, 'participants': [{'athlete': {'id': '4065648'}}],
                'shootingPlay': True, 'coordinate': {'x': 25, 'y': 14}},
               {'period': {'number': 1}, 'clock': {'displayValue': '11:20'}, 'team': {'id': '14'}, 'type': {'id': '584', 'text': 'Substitution'},
                'scoringPlay': False, 'scoreValue': 0, 'homeScore': 2, 'awayScore': 0,
                'participants': [{'athlete': {'id': '1'}}, {'athlete': {'id': '2'}}]}, 'pas un dict']}


def test_reduire():
    T = {}
    r = CP.reduire(J, T)
    assert r['e'] == {'2': 'BOS', '14': 'MIA'} and T == {'92': 'Jump Shot', '584': 'Substitution'}
    assert r['j'][0] == [1, '11:42', 'BOS', ['4065648'], 92, 2, 2, 0, 25, 14, 2]   # 935 : position du tir ; 936 : sa valeur
    assert len(r['j'][1]) == 8
    assert r['j'][1][2:6] == ['MIA', ['1', '2'], 584, 0]
    assert CP.reduire({'plays': []}) is None and CP.reduire(None) is None


def test_collecter(tmp_path, monkeypatch):
    monkeypatch.setattr(CP.CN, 'BRUT', str(tmp_path))
    import datetime as dt
    CP.CN.ecrire_saison({'saison': 2026, 'matchs': {'A': {'date': '2026-11-30T01:00Z', 'pd': 100}, 'B': {'date': '2026-12-02T01:00Z', 'pd': 99},
                                                    'C': {'date': '2026-12-03', 'pd': None}, 'D': {'date': '2026-12-03', 'pd': 1, 'etoiles': True},
                                                    'F': {'date': '2026-12-13T01:00Z', 'pd': 90}, 'G': {'date': '2026-12-01T01:00Z', 'pd': 90}}})
    appels = []

    def get(url):
        appels.append(url)
        if url.endswith('=A'):
            return 200, json.dumps(J)
        if url.endswith('=G'):
            return 200, '{tronqué'                                             # réponse illisible : redemandé plus tard
        return 200, json.dumps({'plays': []})
    auj = dt.date(2026, 12, 14)
    n, fini = CP.collecter([2026], time.time() + 60, get=get, journal=lambda *_: None, aujourd_hui=auj)
    assert n == 1 and fini and [u[-1] for u in appels] == ['F', 'B', 'G', 'A']
    nov, dec = CP.lire(2026, '2026-11'), CP.lire(2026, '2026-12')
    assert set(nov['matchs']) == {'A'} and nov['types']['92'] == 'Jump Shot'
    assert dec['vides'] == ['B']                                                # F : trop récent ; G : illisible
    appels.clear()
    CP.collecter([2026], time.time() + 60, get=get, journal=lambda *_: None, aujourd_hui=auj)
    assert [u[-1] for u in appels] == ['F', 'G']


def test_workflow():
    w = (R / '.github/workflows/basket_nba_pbp.yml').read_text(encoding='utf-8')
    assert 'group: basket-nba-pbp' in w and 'collecte_pbp_nba.py' in w and "cron: '7 8,12,16 * * *'" in w and 'exit 1' in w
    assert ': ' not in w.split('\n')[0].split('name: ', 1)[1]
