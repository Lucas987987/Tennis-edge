"""769 : collecteur NBA (ESPN) — hors réseau, avec de fausses réponses à la forme d'ESPN."""
import datetime as dt
import gzip
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import collecte_nba as C  # noqa: E402

ETQ = ['MIN', 'PTS', 'FG', '3PT', 'FT', 'REB', 'AST', 'TO', 'STL', 'BLK', 'OREB', 'DREB', 'PF', '+/-']


def resume(eid):
    joueur = lambda i, n, st: {'athlete': {'id': i, 'displayName': n}, 'starter': st, 'didNotPlay': False,
                               'stats': ['34', '25', '9-18', '3-7', '4-4', '6', '5', '2', '1', '0', '1', '5', '3', '+7']}
    return {'header': {'competitions': [{'date': '2016-01-15T00:30Z', 'status': {'period': 5},
                                         'competitors': [{'homeAway': 'home', 'team': {'abbreviation': 'GS'}, 'score': '112'},
                                                         {'homeAway': 'away', 'team': {'abbreviation': 'CHI'}, 'score': '105'}]}]},
            'boxscore': {'players': [{'team': {'abbreviation': 'GS'}, 'statistics': [{'labels': ETQ, 'athletes': [
                joueur('1', 'Stephen Curry', True), {'athlete': {'id': '2', 'displayName': 'Andrew Bogut'}, 'didNotPlay': True,
                                                     'reason': 'DNP-REST', 'stats': []}]}]},
                                     {'team': {'abbreviation': 'CHI'}, 'statistics': [{'labels': ETQ, 'athletes': [joueur('3', 'Jimmy Butler', True)]}]}]},
            'injuries': [{'team': {'abbreviation': 'CHI'}, 'injuries': [{'athlete': {'id': '4', 'displayName': 'Joakim Noah'}, 'status': 'Out'}]}]}


def tableau(*evs):
    return {'events': [{'id': i, 'season': {'year': 2016, 'type': t}, 'status': {'type': {'completed': fini}}} for i, t, fini in evs]}


def test_lecture():
    m = C.lire_resume(resume('9'))
    assert m['dom'] == 'GS' and m['ext'] == 'CHI' and (m['pd'], m['pe']) == (112, 105) and m['prol'] == 1
    assert m['joueurs']['GS'][0][:3] == ['1', 'Stephen Curry', 1]
    assert dict(zip(C.STATS, m['joueurs']['GS'][0][3:])) == {'min': 34, 'pts': 25, 'fgm': 9, 'fga': 18, 'tpm': 3, 'tpa': 7, 'ftm': 4, 'fta': 4,
                                                             'oreb': 1, 'dreb': 5, 'reb': 6, 'ast': 5, 'stl': 1, 'blk': 0, 'to': 2, 'pf': 3, 'pm': 7}
    assert m['absents']['GS'] == [['2', 'Andrew Bogut', 'DNP-REST']] and m['blesses']['CHI'] == [['4', 'Joakim Noah', 'Out']]
    assert C.lire_resume({}) is None and C.lire_resume(None) is None
    T = C.lire_tableau(tableau(('10', 2, True), ('11', 1, True), ('12', 3, False), ('13', 5, True)))
    assert [(x['id'], x['saison'], x['type'], x['fini']) for x in T] == [('10', 2015, 'reguliere', True), ('12', 2015, 'finales', False),
                                                                         ('13', 2015, 'play_in', True)]


def test_jours():
    J = C.jours_a_parcourir(dt.date(2015, 10, 10), [], depuis=dt.date(2015, 10, 1))
    assert J[:3] == [dt.date(2015, 10, 9), dt.date(2015, 10, 8), dt.date(2015, 10, 7)] and J[3] == dt.date(2015, 10, 1)
    J2 = C.jours_a_parcourir(dt.date(2021, 1, 1), ['2015-10-01'], depuis=dt.date(2015, 10, 1))
    assert dt.date(2015, 10, 1) not in J2[3:] and dt.date(2016, 8, 1) not in J2 and dt.date(2020, 8, 1) in J2   # bulle 2020


def test_collecte_reprenable(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    appels = []

    def get(url):
        appels.append(url)
        if 'scoreboard' in url:
            return 200, json.dumps(tableau(('10', 2, True), ('12', 3, False)) if url.endswith('20151002') else {'events': []})
        return 200, json.dumps(resume('10'))
    n = C.collecter(5, aujourd_hui=dt.date(2015, 10, 8), get=get, journal=lambda *_: None, depuis=dt.date(2015, 10, 1))
    assert n == 1
    doc = json.load(gzip.open(tmp_path / 'NBA2015.json.gz', 'rt'))
    assert list(doc['matchs']) == ['10'] and doc['matchs']['10']['type'] == 'reguliere'
    etat = json.loads((tmp_path / 'etat.json').read_text())
    assert '2015-10-01' in etat['jours_faits'] and '2015-10-02' not in etat['jours_faits']   # un match pas fini : à revoir
    octets = (tmp_path / 'NBA2015.json.gz').read_bytes()
    appels.clear()
    assert C.collecter(5, aujourd_hui=dt.date(2015, 10, 8), get=get, journal=lambda *_: None, depuis=dt.date(2015, 10, 1)) == 0
    assert not any('summary?event=10' in u for u in appels)       # déjà là : jamais redemandé
    assert (tmp_path / 'NBA2015.json.gz').read_bytes() == octets   # rien de neuf, rien de réécrit


def test_workflow():
    w = (R / '.github/workflows/basket_nba_collecte.yml').read_text(encoding='utf-8')
    assert 'secrets.' not in w and "cron: '37 */3 * * *'" in w and 'basket/nba/brut' in w
