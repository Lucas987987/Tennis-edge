# -*- coding: utf-8 -*-
"""Paquet 1268 — relevé PRIVÉ des cotes de clôture NHL (scripts/cotes_hockey.py) et la part « hockey » du quota."""
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import cotes_hockey as CH  # noqa: E402
import quota_oddspapi as Q  # noqa: E402

N = dt.datetime(2027, 1, 5, 23, 47, tzinfo=dt.timezone.utc)


class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, content_type=None):
        self.d[k] = v


def _fx(fid, debut, h, a, x=None, mid=101, mid3=202):
    o = [{'marketId': mid, 'outcomeId': 1, 'bookmakerOutcomeId': 'home', 'price': h},
         {'marketId': mid, 'outcomeId': 2, 'bookmakerOutcomeId': 'away', 'price': a}]
    if x:
        o += [{'marketId': mid3, 'outcomeId': 11, 'bookmakerOutcomeId': 'home', 'price': x[0]},
              {'marketId': mid3, 'outcomeId': 12, 'bookmakerOutcomeId': 'draw', 'price': x[1]},
              {'marketId': mid3, 'outcomeId': 13, 'bookmakerOutcomeId': 'away', 'price': x[2]}]
    return {'fixtureId': fid, 'startTime': int(debut.timestamp()), 'tournament': {'tournamentId': 77},
            'participants': {'participant1Name': 'A', 'participant2Name': 'B'}, 'odds': {CH.BOOK: o}}


def _api(rep):
    appels = []

    def api(chemin, params):
        appels.append((chemin, params))
        return rep.get(chemin, ({}, 200))
    return api, appels


def test_sport_et_nhl():
    assert CH.trouver_sport([{'sportId': 3, 'sportName': 'Field Hockey'}, {'sportId': 4, 'sportName': 'Ice Hockey'}]) == 4
    assert CH.trouver_sport([{'sportId': 5, 'sportName': 'Basketball'}]) is None
    T = CH.trouver_nhl([{'tournamentId': 1, 'tournamentName': 'NHL Preseason'}, {'tournamentId': 2, 'tournamentName': 'NHL All-Star'},
                        {'tournamentId': 3, 'tournamentName': 'NHL, Regular Season'}, {'tournamentId': 4, 'tournamentName': 'NHL'},
                        {'tournamentId': 5, 'tournamentName': 'AHL'}])
    assert [t[0] for t in T] == [4, 3]


def test_marche_60_minutes_par_son_nom_seulement():
    F = [_fx(i, N + dt.timedelta(hours=i), 1.8, 2.1, (2.2, 4.1, 2.6)) for i in range(1, 5)]
    m = CH.marche_1n2(F, {101: 'Moneyline', 202: '1X2 Regular Time'})
    assert m and m['id'] == 202 and (m['home'], m['nul'], m['away']) == (11, 12, 13)
    assert CH.marche_1n2(F, {202: 'Something'}) is None                 # sans nom reconnu : on ne devine pas
    assert CH.marche_1n2(F, {202: '1X2 1st Period'}) is None            # une période n'est pas le match
    assert CH.marche_1n2(F[:2], {202: '1X2'}) is None                   # moins de 3 matchs


def test_sonde_puis_programme_puis_avant():
    cf = Coffre()
    F = [_fx(i + 1, N + dt.timedelta(minutes=10 + 60 * i), 1.5 + 0.3 * i, round(1 / (1.04 - 1 / (1.5 + 0.3 * i)), 2), (2.0, 4.2, 3.1)) for i in range(4)]
    api, appels = _api({'/sports': ([{'sportId': 4, 'sportName': 'Ice Hockey'}], 200),
                        '/tournaments': ([{'tournamentId': 77, 'tournamentName': 'NHL'}], 200),
                        '/markets': ([{'marketId': 101, 'marketName': 'Moneyline'}, {'marketId': 202, 'marketName': '1X2'}], 200),
                        '/fixtures/odds/main': (F, 200)})
    msgs = []
    config = CH.sonde(cf, api, N - dt.timedelta(hours=1), envoyer=msgs.append, journal=lambda *_: None)
    assert config['marche']['id'] == 101 and config['marche_1n2']['id'] == 202 and len(appels) == 4
    assert msgs and '✅' in msgs[0]
    J = []
    assert CH.programme(cf, api, N - dt.timedelta(hours=1), journal=J.append) == 'ok'
    M = json.loads(cf.d[CH.PREFIXE + '2027-01.json'])
    e = M['1']
    assert e['history'][-1]['home'] == 1.5 and e['h3'][-1] == {'t': '2027-01-05T22:47:00Z', 'home': 2.0, 'nul': 4.2, 'away': 3.1}
    assert json.loads(cf.d[CH.CLE_DEBUTS])['fixtures']
    # journal public : des nombres seulement
    assert not re.search(r'[A-Z][a-z]|pinnacle|\d\.\d', ' '.join(J).replace('NHL', ''))
    n = len(appels)
    assert CH.avant(cf, api, N, journal=J.append) == 'ok'                 # le match 1 commence dans 10 minutes
    assert appels[-1][1]['fixtureIds'] == '1' and len(appels) == n + 1
    assert CH.avant(cf, api, N + dt.timedelta(hours=6), journal=J.append) == 'rien' and len(appels) == n + 1


def test_sans_config_zero_requete():
    cf = Coffre()
    api, appels = _api({})
    assert CH.programme(cf, api, N, journal=lambda *_: None) == 'sans_config'
    assert CH.avant(cf, api, N, journal=lambda *_: None) == 'sans_config' and appels == []


def test_sonde_sans_nhl_n_ecrit_rien():
    cf = Coffre()
    api, _ = _api({'/sports': ([{'sportId': 4, 'sportName': 'Ice Hockey'}], 200), '/tournaments': ([], 200)})
    assert CH.sonde(cf, api, N, envoyer=lambda *_: None, journal=lambda *_: None) is None and not cf.d


def test_prive_seulement():
    src = (R / 'scripts' / 'cotes_hockey.py').read_text(encoding='utf-8')
    assert "PREFIXE = 'prive/hockey/cotes/'" in src and 'site/algo' not in src


def test_part_hockey_du_quota():
    assert Q.part('hockey') == 400 and Q.MARGE == 1400
    assert sum(p[1] for p in Q.PARTS.values()) + Q.RESERVE + Q.MARGE == Q.LIMITE_REF
    assert Q.PARTS['hockey'][0] == Q.PARTS['foot'][0] and Q.PARTS['hockey'][2] is False


def test_workflow():
    w = (R / '.github' / 'workflows' / 'hockey_cotes.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name: (.+)$', w, re.M).group(1)
    assert ': ' not in nom and '1268' in nom
    assert 'secrets.TELEGRAM_SITE_CHAT_ID || secrets.TELEGRAM_CHAT_ID' in w
    for f in ('r2_io.py', 'oddspapi_v5.py', 'quota_oddspapi.py', 'cotes_basket.py', 'cotes_hockey.py'):
        assert f'/scripts/{f}' in w
    assert "'51 15,21 * * *'" in w and "'17,47 0-3,16-23 * * *'" in w
