"""1181 : absences de l'adversaire dans la prévision des joueurs NBA (règle écrite avant) — non retenu, rien ne change."""
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_1181_verdict():
    d = json.load(open(os.path.join(R, 'basket/nba/etude_absences_adverses_nba.json'), encoding='utf-8'))
    assert d['paquet'] == 1181 and d['regle'].startswith('RÈGLE') and d['retenus'] == []
    for k, v in d['stats'].items():
        h, t = v['absence_adverse'], v['tout']
        assert v['retenu'] is bool(h['n'] >= 300 and h['gain_pct'] >= 1.0 and h['z'] > 2 and t['gain_pct'] >= 0), k
    assert 'etude_absences_adverses' not in open(os.path.join(R, 'basket/nba/previsions_nba.py'), encoding='utf-8').read()
