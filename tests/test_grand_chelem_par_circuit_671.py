"""671 : pente Grand Chelem rejouée circuit par circuit (étude seule)."""
import json
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_rapport():
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_grand_chelem_par_circuit.json'), encoding='utf-8'))
    assert rap['paquet'] == 671 and set(rap['resultats']) == {'ATP', 'WTA'}
    assert 'CHAQUE CIRCUIT SEUL' in rap['regle']
    for c, v in rap['resultats'].items():
        assert v['jugement_2023_2026']['matchs'] >= 1000 and 'pente_apprise_2018_2022' in v
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle'):
        assert mot not in t
