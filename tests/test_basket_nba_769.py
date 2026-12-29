"""769 : collecteur NBA (ESPN) — hors réseau, avec de fausses réponses à la forme d'ESPN."""
import datetime as dt
import gzip
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import collecte_nba as C  # noqa: E402

ETQ = ['MIN', 'PTS', 'FG', '3PT', 'FT', 'REB', 'AST', 'TO', 'STL', 'BLK', 'OREB', 'DREB', 'PF', '+/-']


def resume(eid, pd='112', pe='105', cles=None):
    joueur = lambda i, n, st: {'athlete': {'id': i, 'displayName': n}, 'starter': st, 'didNotPlay': False,
                               'stats': ['34', '25', '9-18', '3-7', '4-4', '6', '5', '2', '1', '0', '1', '5', '3', '+7']}
    return {'header': {'competitions': [{'date': '2016-01-15T00:30Z', 'status': {'period': 5},
                                         'competitors': [{'homeAway': 'home', 'team': {'abbreviation': 'GS'}, 'score': pd},
                                                         {'homeAway': 'away', 'team': {'abbreviation': 'CHI'}, 'score': pe}]}]},
            'boxscore': {'players': [{'team': {'abbreviation': 'GS'}, 'statistics': [{**({'keys': cles} if cles else {'labels': ETQ}), 'athletes': [
                joueur('1', 'Stephen Curry', True), {'athlete': {'id': '2', 'displayName': 'Andrew Bogut'}, 'didNotPlay': True,
                                                     'reason': 'DNP-REST', 'stats': []}]}]},
                                     {'team': {'abbreviation': 'CHI'}, 'statistics': [{**({'keys': cles} if cles else {'labels': ETQ}), 'athletes': [joueur('3', 'Jimmy Butler', True)]}]}]},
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
        return 200, json.dumps(resume('10', '25', '25'))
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
    # 801 : les secrets R2 ne servent qu'à l'étape « fantôme et prévisions préparées » ; la collecte n'en a aucun
    # 806 : … et à l'étape « Pages Google NBA » (envoi des pages au coffre), elle aussi après la collecte et la publication
    # 1043 : … et à l'étape « Radar privé des repères joueurs NBA » (coffre privé et Telegram privé), juste après les prévisions
    etapes = re.split(r'(?m)^      - name: ', w)
    avec = [x.split('\n')[0] for x in etapes if 'secrets.' in x]
    assert len(avec) == 5 and avec[0].startswith('Fantôme NBA et prévisions préparées') and avec[4].startswith('Pages Google NBA')
    assert avec[1].startswith('Radar privé des repères joueurs NBA')
    assert avec[2].startswith('Fantôme des joueurs NBA')                # 1154 : le fantôme des joueurs, juste après le radar
    assert avec[3].startswith('Rubrique privée Radar joueurs')          # 1076 : la rubrique 🎯 Radar joueurs, juste après le radar
    # 1043 : les secrets du Telegram privé ne sont donnés qu'à l'étape du radar
    assert all('TELEGRAM' not in x for x in etapes if not x.startswith('Radar privé des repères joueurs NBA'))
    hors_801 = ''.join(x for x in etapes if 'secrets.' not in x)
    assert 'secrets.' not in hors_801 and "cron: '37 */3 * * *'" in w and 'basket/nba/brut' in w


CLES = ['minutes', 'points', 'fieldGoalsMade-fieldGoalsAttempted', 'threePointFieldGoalsMade-threePointFieldGoalsAttempted',
        'freeThrowsMade-freeThrowsAttempted', 'rebounds', 'assists', 'turnovers', 'steals', 'blocks', 'offensiveRebounds',
        'defensiveRebounds', 'fouls', 'plusMinus']


def test_noms_longs_et_coherence_776():
    m = C.lire_resume(resume('9', '25', '25', cles=CLES))
    assert m['joueurs']['GS'][0][3:5] == [34, 25] and C.coherent(m)
    assert not C.coherent(C.lire_resume(resume('9')))                     # 25 points de joueurs pour 112 au score


def test_reparer_776(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    faux = C.lire_resume(resume('9', '25', '25'))
    faux['joueurs']['GS'][0][4] = 0                                       # ligne à zéro (étiquettes non lues)
    faux['type'], faux['blesses'] = 'reguliere', {'GS': [['5', 'X', 'Out']]}
    C.ecrire_saison({'saison': 2015, 'matchs': {'9': faux}})
    sais, mod = {}, set()
    C.reparer(sais, mod, 10 ** 12, lambda u: (200, json.dumps(resume('9', '25', '25', cles=CLES))), lambda *_: None)
    m = sais[2015]['matchs']['9']
    assert C.coherent(m) and m['type'] == 'reguliere' and m['blesses'] == {} and mod == {2015}
