"""1165 : 3 points, tables « au moins N » par joueur (règle écrite avant ; rien n'est branché)."""
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_1165_verdict_suit_la_regle():
    d = json.load(open(os.path.join(R, 'basket/nba/etude_t3_tables_joueurs_nba.json'), encoding='utf-8'))
    assert d['paquet'] == 1165 and d['regle'].startswith('RÈGLE')
    for n, v in d['N'].items():
        j, t = v['juge'], v['temoin_zero']
        ok = j['joueurs_saisons'] >= 300 and j['ecart_quintiles_pts'] >= 4.0 and j['z'] > 3.0 and abs(t['ecart_quintiles_pts']) < 1.0
        assert v['retenu'] is bool(ok)
    assert d['retenus'] == ['1']
    assert 'etude_t3_tables_joueurs_nba' not in open(os.path.join(R, 'basket/nba/previsions_nba.py'), encoding='utf-8').read()


def test_1165_archive_dans_la_collecte():
    s = open(os.path.join(R, 'scripts/cotes_basket.py'), encoding='utf-8').read()
    assert "PREFIXE_ARCHIVE_NBA = 'prive/basket/radar/archive_lignes_'" in s and '_ajouter_jsonl(cf, f"{PREFIXE_ARCHIVE_NBA}' in s
