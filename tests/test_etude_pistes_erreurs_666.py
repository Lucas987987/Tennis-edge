"""666 : pistes de l'étude des grosses erreurs refaite circuit par circuit — chaque circuit appris et jugé seul."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_pistes_erreurs as EP  # noqa: E402
import etude_grosses_erreurs as EG  # noqa: E402


def test_valeurs():
    su = EG.Suivi()
    d = dt.date(2025, 5, 1)
    m = {'sets': [(6, 3), (6, 4)], 'bo': 3, 'minutes': 80}
    su.jouer('a', d, False, m, 1600, 't0', False, False)
    v = EP.valeurs(su, 'a', d + dt.timedelta(days=7), 't1', '', 1600)
    assert v == {'perdu_precedent': 1, 'premier_match': 1, 'issu_qualifs': 0, 'elo_en_hausse': 0}
    su.jouer('b', d, True, m, 1500, 't1', True, False)               # qualifs du tournoi t1
    assert EP.valeurs(su, 'b', d + dt.timedelta(days=1), 't1', '', 1500)['issu_qualifs'] == 1
    assert EP.valeurs(su, 'c', d, 't1', 'LL', 1500)['issu_qualifs'] == 1


def test_par_circuit_et_rapport():
    assert set(EP.PISTES) == {'ATP', 'WTA', 'CH'} and EP.PISTES['WTA'] == ()
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_pistes_erreurs.json'), encoding='utf-8'))
    assert rap['paquet'] == 666 and set(rap['resultats']) == {'ATP', 'WTA', 'CH'}
    assert 'CHAQUE CIRCUIT SEUL' in rap['regle']
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle'):
        assert mot not in t
