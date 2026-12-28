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
