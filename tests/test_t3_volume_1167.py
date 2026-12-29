"""1167 : tables 3 points par volume × adresse (règle écrite avant) — non retenues au jugement 1 (calibration)."""
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_1167_verdict():
    d = json.load(open(os.path.join(R, 'basket/nba/etude_t3_volume_nba.json'), encoding='utf-8'))
    assert d['paquet'] == 1167 and d['regle'].startswith('RÈGLE') and d['passent_1'] == [] and d['retenus'] == []
    for v in d['jugement_1']['N'].values():
        pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
        assert v['passe_1'] is bool(v['gain'] >= 0.002 and v['z'] > 2 and pc <= pt + 1.0)
    assert 'etude_t3_volume' not in open(os.path.join(R, 'basket/nba/previsions_nba.py'), encoding='utf-8').read()


def test_1167_jugement_2_refuse_avant_la_date():
    import datetime as dt
    import sys
    sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
    import etude_t3_volume_nba as T
    try:
        T.etude_suite(True, aujourdhui=dt.date(2027, 1, 31))
    except SystemExit as e:
        assert '2027-02-01' in str(e)
    else:
        raise AssertionError('aurait dû refuser')
