"""664 : gros favoris en Masters 1000, invités (WC), joueurs à domicile — étude seule ; nationalité dans l'archive."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_invites_masters as EI  # noqa: E402


def test_pays_des_tournois():
    M = ([{'tournoi_base': '520', 'entree_g': 'WC', 'pays_g': 'FRA', 'entree_p': '', 'pays_p': 'ESP'}] * 3
         + [{'tournoi_base': '520', 'entree_g': '', 'pays_g': 'USA', 'entree_p': 'WC', 'pays_p': 'USA'}]
         + [{'tournoi_base': '999', 'entree_g': 'WC', 'pays_g': 'ITA', 'entree_p': '', 'pays_p': ''}] * 2)
    assert EI.pays_des_tournois(M) == {'520': 'FRA'}                # 999 : moins de 3 invités


def test_variables():
    r = {'z': 1.2, 'masters': True, 'wc_v': 1, 'wc_p': 0, 'dom_v': 1, 'dom_p': 0}
    x = EI.variables(r)
    assert x['A_masters_gros_favori'] == -1.0 and x['B_invite'] == 1.0 and x['C_domicile'] == 1.0
    assert x['C_local_invite'] == 1.0 and x['B2_invite_favori'] == -1.0
    r = dict(r, z=0.3, masters=True)                                 # favori à 57 % : pas « gros favori »
    assert EI.variables(r)['A_masters_gros_favori'] == 0.0
    r = {'z': -0.8, 'masters': False, 'wc_v': 1, 'wc_p': 0, 'dom_v': 0, 'dom_p': 1}
    x = EI.variables(r)
    assert x['B2_invite_favori'] == 0.0 and x['C_domicile'] == -1.0   # l'invité est l'outsider


def test_donnees_et_rapport():
    s = open(os.path.join(R, 'simulateur', 'donnees.py'), encoding='utf-8').read()
    assert "'pays_g': str(r.get('winner_ioc') or '').upper()" in s
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_invites_masters.json'), encoding='utf-8'))
    assert rap['paquet'] == 664 and 'rien n' in rap['nature']
    assert set(rap['resultats']) == set(EI.PISTES)
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle'):
        assert mot not in t
