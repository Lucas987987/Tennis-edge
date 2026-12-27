# -*- coding: utf-8 -*-
"""1141 : études des combinés (NBA et foot) et données de l'outil privé /compte/admin/combines."""
import importlib.util
import json
import os
import re
import sys

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NBA_J = os.path.join(RACINE, 'basket', 'nba', 'etude_combines_nba.json')
FOOT_J = os.path.join(RACINE, 'foot', 'etude_combines_foot.json')
MODULE = os.path.join(RACINE, 'workers', 'algo', 'combines_donnees.js')


def _charger(nom, chemin, dossier):
    if dossier not in sys.path:
        sys.path.insert(0, dossier)
    spec = importlib.util.spec_from_file_location(nom, chemin)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _nba():
    return _charger('etude_combines_nba', os.path.join(RACINE, 'basket', 'nba', 'etude_combines_nba.py'), os.path.join(RACINE, 'basket', 'nba'))


def _foot():
    return _charger('etude_combines_foot', os.path.join(RACINE, 'foot', 'etude_combines_foot.py'), os.path.join(RACINE, 'foot'))


def _gen():
    return _charger('combines_donnees', os.path.join(RACINE, 'scripts', 'combines_donnees.py'), os.path.join(RACINE, 'scripts'))


def test_fichiers_et_verdicts_coherents():
    for chemin, cle in ((NBA_J, 'pire_ecart_copule'), (FOOT_J, 'pire_ecart_grille')):
        with open(chemin, encoding='utf-8') as f:
            d = json.load(f)
        assert d['paquet'] == 1141
        assert d['types']
        for t, v in d['types'].items():
            attendu = (v['gain_ll'] >= 0.001 and v['n'] >= 1000 and v['meme_sens'] and v[cle] <= 4.0)
            assert v['retenu'] == attendu, t
        assert d['retenus'] == sorted(t for t, v in d['types'].items() if v['retenu'])


def test_aucun_mot_interdit_ni_nom():
    for chemin in (NBA_J, FOOT_J, MODULE):
        with open(chemin, encoding='utf-8') as f:
            txt = f.read().lower()
        for mot in ('marché', 'marche ', 'pinnacle', 'winamax', 'betclic', 'oddspapi', 'value'):
            assert mot not in txt, (chemin, mot)
    with open(NBA_J, encoding='utf-8') as f:
        assert '"nom"' not in f.read()


def test_module_du_worker_a_jour():
    G = _gen()
    with open(NBA_J, encoding='utf-8') as f:
        nba = json.load(f)
    with open(FOOT_J, encoding='utf-8') as f:
        foot = json.load(f)
    with open(MODULE, encoding='utf-8') as f:
        assert f.read() == G.contenu(nba, foot), 'relancer python3 scripts/combines_donnees.py'


def test_correlations_couvrent_toutes_les_paires():
    K = _nba()
    with open(NBA_J, encoding='utf-8') as f:
        R = json.load(f)['correlations']
    assert all(-1 <= v <= 1 for v in R.values())
    for s in K.STATS_C:
        for t in range(3):
            for fam in ('equipe', 'adverse', 'marge', 'total'):
                assert f'jo|{s}|{fam}|{t}' in R
    for fam in ('co', 'op'):
        for a in K.STATS_C:
            for b in K.STATS_C:
                for t1 in range(3):
                    for t2 in range(t1, 3):
                        assert f"{fam}|{'|'.join(sorted((a, b)))}|{t1}|{t2}" in R
    for a in range(4):
        for b in range(a + 1, 4):
            assert f'eq|{K.EQUIPE[a]}|{K.EQUIPE[b]}' in R


def test_rho_symetrique_et_signes():
    K = _nba()
    with open(NBA_J, encoding='utf-8') as f:
        R = json.load(f)['correlations']
    a = {'g': 'jo', 's': 'points', 'camp': 0, 'min': 33.0, 'id': 'a'}
    b = {'g': 'jo', 's': 'points', 'camp': 1, 'min': 33.0, 'id': 'b'}
    S = {'g': 'eq', 'v': 'S'}
    assert K.rho(R, a, S) == K.rho(R, S, a)
    assert K.rho(R, a, S) == -K.rho(R, b, S)          # l'écart est celui du domicile
    assert K.rho(R, a, a) == 1.0


def test_loi_empirique():
    K = _nba()
    rng = np.random.default_rng(0)
    c = rng.uniform(5, 30, 4000)
    y = np.round(c + rng.normal(0, 5, 4000)).clip(0)
    L = K.Loi(c, y)
    p = L.p_au_moins(np.full(5, 20.0), np.array([10, 15, 20, 25, 30]))
    assert np.all(np.diff(p) <= 0) and 0 < p[2] < 1
    z = L.z(np.array([20.0, 20.0]), np.array([10.0, 30.0]))
    assert z[0] < 0 < z[1]


def test_copule_python():
    K = _nba()
    rng = np.random.default_rng(1)
    p = K.joint_copule(np.eye(2), K.phi_inv(1 - np.array([0.5, 0.4])), rng, 200000)
    assert abs(p - 0.2) < 0.005
    assert abs(float(K.phi_inv(np.array([0.975]))[0]) - 1.959964) < 1e-4


def test_etude_foot_synthetique():
    F = _foot()
    rng = np.random.default_rng(3)
    L = []
    for i in range(400):
        lam, mu = rng.uniform(0.8, 2.0), rng.uniform(0.6, 1.6)
        L.append({'div': 'E0', 's': '2223' if i < 200 else '2425', 'lam': lam, 'mu': mu, 'rho': -0.05,
                  'x': int(rng.poisson(lam)), 'y': int(rng.poisson(mu))})
    out = F.etude(L)
    assert set(out) == set(F.TYPES)
    for v in out.values():
        assert v['n'] == 400 and not v['retenu']               # moins de 1 000 combinés : jamais retenu
        assert 0 < v['annonce_grille'] < 100


def test_regle_ecrite_dans_les_fichiers():
    for chemin in (NBA_J, FOOT_J):
        with open(chemin, encoding='utf-8') as f:
            d = json.load(f)
        assert re.search(r'0,001', d['regle']) and '1 000' in d['regle']
