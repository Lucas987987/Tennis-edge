"""1150 : changement de rôle et minutes NBA (règle écrite avant le calcul ; non retenu : trop peu de cas jugés)."""
import json
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]


def lire(p):
    return json.loads((R / p).read_text(encoding='utf-8'))


def test_1150_verdict_suit_la_regle():
    d = lire('basket/nba/etude_role_minutes_nba.json')
    h, t = d['juge_role_hausse'], d['juge_tout']
    ok = bool(h and h['n'] >= 150 and h['gain_pct'] >= 3.0 and h['z'] > 2.0 and t['gain_pct'] >= 0.0)
    assert d['retenu'] is ok is False
    assert d['regle'].startswith('RÈGLE') and 'JUGER UNE SEULE FOIS' in d['regle']
    assert d['paquet'] == 1150 and 'coefficients_minutes' not in d


def test_1150_pas_branche_sur_le_site():
    assert 'etude_role_minutes_nba' not in (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    s = (R / 'basket/nba/etude_role_minutes_nba.py').read_text(encoding='utf-8')
    assert 'APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025)' in s and 'JUGER = 2026' in s


def test_1151_suite_pas_encore_jugee():
    d = lire('basket/nba/etude_role_minutes_suite_nba.json')
    assert d['paquet'] == 1151 and d['juge'] is False and 'retenu' not in d and 'juge_role_hausse' not in d
    assert 'du 29/12/2026 au 15/04/2027' in d['regle'] and 'au moins 100' in d['regle']
    s = (R / 'basket/nba/etude_role_minutes_suite_nba.py').read_text(encoding='utf-8')
    assert "LANCER_LE = dt.date(2027, 4, 16)" in s and "DU, AU = '2026-12-29', '2027-04-15'" in s
    assert 'etude_role_minutes_suite_nba' not in (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')


def test_1151_juger_refuse_avant_la_date():
    import datetime as dt
    import sys
    sys.path.insert(0, str(R / 'basket' / 'nba'))
    import etude_role_minutes_suite_nba as S
    try:
        S.etude(True, aujourdhui=dt.date(2027, 4, 15))
    except SystemExit as e:
        assert '2027-04-16' in str(e)
    else:
        raise AssertionError('le jugement aurait dû refuser')
