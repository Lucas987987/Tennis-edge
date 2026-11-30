"""Paquet 588 — étude des profils de service sur nos données : mesure par balle et règle de non-infériorité."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import etude_profils_nos_donnees as EP  # noqa: E402


def _q(j, per, c):
    return (j, None, 'g', 'p', c, 'Hard', 2, per)


def test_comparer_ne_juge_que_les_joueurs_connus_des_deux_cotes():
    Q = [_q(1, 'jugement', 'CH'), _q(2, 'jugement', 'CH')]
    L = {'f': (60.0, 100), 'a': (30.0, 60)}
    ra = {(1, 'g'): (500, L), (1, 'p'): (50, L), (2, 'g'): (500, L)}
    rb = {(1, 'g'): (500, {'f': (61.0, 100), 'a': (30.0, 60)}), (1, 'p'): (500, L), (2, 'g'): (80, L)}
    c = EP.comparer(Q, ra, rb)['jugement']['CH']
    assert c['f'] == {'n': 1, 'balles': 100, 'll_A': 0.6, 'll_B': 0.61, 'ecart': 0.01}
    assert c['a']['ecart'] == 0.0


def test_regle():
    ok = {'n': 1200, 'ecart': 0.0005}
    comp = {per: {c: {k: dict(ok) for k in EP.TAUX_JUGES} for c in ('ATP', 'WTA', 'CH')} for per in ('apprentissage', 'jugement')}
    assert EP.decider(comp)[0] == 'profils de service sur nos feuilles depuis 2023'
    comp['apprentissage']['CH']['w1'] = {'n': 1200, 'ecart': 0.0015}
    v, d = EP.decider(comp)
    assert v.startswith('garder Sackmann') and d['CH w1'] == 'B pire'
    petit = {per: {'ATP': {k: {'n': 10, 'ecart': -0.1} for k in EP.TAUX_JUGES}} for per in ('apprentissage', 'jugement')}
    assert EP.decider(petit)[0] == 'pas assez de matchs : rien ne change'


def test_regle_ecrite_avant_et_aucune_cote():
    src = open(os.path.join(ICI, '..', 'simulateur', 'etude_profils_nos_donnees.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 30/11/2026, AVANT TOUT CALCUL' in src
    for mot in ('pinnacle', 'odds', 'closing', 'cote_'):
        assert mot not in src.lower()
