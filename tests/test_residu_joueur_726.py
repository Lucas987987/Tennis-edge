# -*- coding: utf-8 -*-
"""Paquet 726 : résidu par joueur contre la simulation — mécanique sans archive."""
import datetime as dt
import os
import random
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))

import etude_residu_joueur as ER  # noqa: E402


def test_residu_connu_avant_le_match_et_fenetre():
    j0 = dt.date(2024, 1, 1)
    rows = [{'c': 'CH', 'jour': j0, 'g': 'a', 'p': 'b', 'pv': 0.4},
            {'c': 'CH', 'jour': j0, 'g': 'a', 'p': 'c', 'pv': 0.4},          # même jour : ne voit pas le précédent
            {'c': 'CH', 'jour': j0 + dt.timedelta(days=1), 'g': 'a', 'p': 'd', 'pv': 0.5},
            {'c': 'ATP', 'jour': j0 + dt.timedelta(days=1), 'g': 'd', 'p': 'a', 'pv': 0.5},   # autre circuit : à part
            {'c': 'CH', 'jour': j0 + dt.timedelta(days=500), 'g': 'a', 'p': 'e', 'pv': 0.5}]
    ER.lignes_residus(rows)
    assert rows[0]['x']['V1_toute_histoire'] == 0 and rows[1]['x']['V1_toute_histoire'] == 0
    assert abs(rows[2]['x']['V1_toute_histoire'] - (1.2 / 22 - 0)) < 1e-12    # a : +0,6 +0,6 ; d : rien en CH
    assert rows[3]['x']['V1_toute_histoire'] == 0
    assert abs(rows[4]['x']['V2_365_jours']) < 1e-12 and rows[4]['x']['V1_toute_histoire'] > 0


def test_juger_retient_un_vrai_effet():
    rnd = random.Random(5)
    rows = []
    for i in range(16000):
        d = dt.date(2024, 1, 1) + dt.timedelta(days=i * 900 // 16000)
        z0, x = rnd.gauss(0, 1), rnd.gauss(0, 0.05)
        gagne = rnd.random() < 1 / (1 + 2.718281828 ** (-(z0 + 6 * x)))
        z, xx = (z0, x) if gagne else (-z0, -x)
        rows.append({'c': 'WTA', 'jour': d, 'pv': 1 / (1 + 2.718281828 ** (-z)),
                     'x': {'V1_toute_histoire': xx, 'V2_365_jours': 0.0}})
    v = ER.juger(rows, 'WTA', 'V1_toute_histoire')
    assert v['retenu'] and v['beta_appris'] > 3
    assert not ER.juger(rows, 'WTA', 'V2_365_jours')['retenu']


def test_regle_et_rien_en_production():
    t = open(os.path.join(R, 'simulateur', 'etude_residu_joueur.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 06/12/2026, AVANT TOUT RÉSULTAT' in t and "'en_production': False" in t
    w = open(os.path.join(R, '.github', 'workflows', 'etude_residu_joueur.yml'), encoding='utf-8').read()
    assert 'simulateur/etude_residu_joueur.py' in w and 'schedule' not in w
