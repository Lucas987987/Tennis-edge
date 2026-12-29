"""1164 : plus / moins par joueur contre la valeur de l'algo (règle écrite avant ; rien n'est branché)."""
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_1164_verdict_suit_la_regle():
    d = json.load(open(os.path.join(R, 'basket/nba/etude_plus_moins_joueurs_nba.json'), encoding='utf-8'))
    assert d['paquet'] == 1164 and d['regle'].startswith('RÈGLE')
    for k, v in d['stats'].items():
        j = v['juge']
        assert v['retenu'] is bool(j and j['joueurs_saisons'] >= 300 and j['ecart_quintiles_pts'] >= 4.0 and j['z'] > 3.0)
    assert d['retenus'] == ['t3_reussis'] and 'note_ecrite_apres_les_resultats' in d
    s = json.dumps(d, ensure_ascii=False)
    assert ' N:' not in s and '"nom"' not in s
    assert 'etude_plus_moins_joueurs_nba' not in open(os.path.join(R, 'basket/nba/previsions_nba.py'), encoding='utf-8').read()
