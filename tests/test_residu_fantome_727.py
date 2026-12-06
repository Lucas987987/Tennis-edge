# -*- coding: utf-8 -*-
"""Paquet 727 : fantôme « résidu par joueur » (ATP) — branchements et mécanique, sans archive."""
import datetime as dt
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))

import etude_residu_joueur as ER  # noqa: E402


def test_etat_final():
    j = dt.date(2025, 1, 1)
    rows = [{'c': 'ATP', 'jour': j, 'g': 'a', 'p': 'b', 'pv': 0.4},
            {'c': 'ATP', 'jour': j + dt.timedelta(days=3), 'g': 'a', 'p': 'c', 'pv': 0.5},
            {'c': 'CH', 'jour': j, 'g': 'z', 'p': 'a', 'pv': 0.5}]
    e = ER.etat_final(rows, 'ATP')
    assert abs(e['a'] - 1.1 / 22) < 1e-6 and abs(e['b'] + 0.6 / 21) < 1e-6 and 'z' not in e
    assert ER.BETA_FANTOME == {'ATP': 1.894}


def test_controle_fantome():
    import pronostics_du_jour as PD
    ancien = PD.RESIDUS_JOUEURS
    try:
        PD.RESIDUS_JOUEURS = {'beta': {'ATP': 1.894}, 'circuits': {'ATP': {'a': 0.05, 'b': -0.02}}}
        ctl = PD._residu_joueur_sur(0.5, 'ATP', 'a', 'b')
        assert ctl and ctl['p_home'] > 0.5 and abs(ctl['decalage'] - 1.894 * 0.07) < 1e-3
        assert PD._residu_joueur_sur(0.5, 'ATP', 'a', 'inconnu')['x'] == 0.05      # absent = 0, comme l'étude
        assert PD._residu_joueur_sur(0.5, 'ATP', 'x', 'y') is None                  # les deux absents
        assert PD._residu_joueur_sur(0.5, 'WTA', 'a', 'b') is None                  # ATP seul
        PD.RESIDUS_JOUEURS = None
        assert PD._residu_joueur_sur(0.5, 'ATP', 'a', 'b') is None
    finally:
        PD.RESIDUS_JOUEURS = ancien


def test_branchements():
    lire = lambda f: open(os.path.join(R, f), encoding='utf-8').read()  # noqa: E731
    pj = lire('simulateur/pronostics_du_jour.py')
    assert "rj_ctl=_residu_joueur_sur(p_base, c, h, a)" in pj
    assert "'residu_joueur', None if 'residu_joueur' in adoptes_ici else" in pj and 'residus_joueurs.json' in pj
    am = lire('simulateur/apres_match.py')
    assert "E['fantome_residu_joueur']" in am and "'fantome_residu_joueur')" in am
    import fantomes_circuits as FC
    assert 'residu_joueur' in FC.SIGNAUX
    w = lire('.github/workflows/pronostic.yml')
    assert 'etude_residu_joueur.py /tmp/sackmann . /tmp/mcp --exporter' in w and 'simulateur/residus_joueurs.json' in w
