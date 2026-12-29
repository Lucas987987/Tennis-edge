"""1166 : correction propre au joueur des tables 3 points (règle écrite avant) — non retenue au jugement 1."""
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_1166_verdict():
    d = json.load(open(os.path.join(R, 'basket/nba/etude_t3_correction_nba.json'), encoding='utf-8'))
    assert d['paquet'] == 1166 and d['regle'].startswith('RÈGLE') and d['retenus'] == [] and d['passent_1'] == []
    for v in d['jugement_1'].values():
        pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
        assert v['passe_1'] is bool(v['gain'] >= 0.002 and v['z'] > 2 and (pt is None or pc is None or pc <= pt + 1.0))
    assert 'etude_t3_correction' not in open(os.path.join(R, 'basket/nba/previsions_nba.py'), encoding='utf-8').read()


def test_1166_jugement_2_refuse_avant_la_date():
    import datetime as dt
    import sys
    sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
    import etude_t3_correction_nba as T
    try:
        T.etude_suite(True, aujourdhui=dt.date(2027, 1, 31))
    except SystemExit as e:
        assert '2027-02-01' in str(e)
    else:
        raise AssertionError('aurait dû refuser')
