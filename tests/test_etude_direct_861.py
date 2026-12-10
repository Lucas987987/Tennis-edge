"""861 : la deuxième étude du % en direct (basket/etude_direct_861.py).

Ce que l'on vérifie : la règle écrite en tête (jugement prospectif depuis le 11/12/2026, seuil 1000, une seule fois) ;
le modèle redonne le % d'avant-match à t = 0 ; l'apprentissage retrouve des réglages connus ; aucun chiffre de
performance avant le seuil ; jamais rejugé."""
import os
import re
import sys

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import etude_direct_861 as T  # noqa: E402


def test_regle():
    d = T.__doc__
    assert 'RÈGLE ÉCRITE AVANT DE CALCULER' in d and 'UNE SEULE FOIS' in d and '11 DÉCEMBRE 2026' in d
    assert T.DEPUIS == '2026-12-11' and T.SEUIL == 1000
    assert 'aucun chiffre de performance' in d


def test_modele():
    p = T.p_direct([0.3, 0.7, 0.55], [0, 0, 0], [0, 0, 0], 18, 0.55, 0.25)
    assert np.allclose(p, [0.3, 0.7, 0.55], atol=1e-6)                  # à t = 0 : le % d'avant-match
    a = T.p_direct([0.5], [10], [0.75], 18, 0.55, 0.25)[0]
    b = T.p_direct([0.5], [10], [0.25], 18, 0.55, 0.25)[0]
    assert a > b > 0.5                                                   # la même avance pèse plus tard dans le match
    assert abs(float(T.phi(np.array([1.0]))[0]) - 0.841344746) < 1e-6


def test_apprentissage_retrouve_les_reglages():
    rng = np.random.default_rng(1)
    X = []
    for _ in range(4000):
        p0 = rng.uniform(0.2, 0.8)
        for t in (0.25, 0.5, 0.75):
            c = rng.normal(0, 12)
            p = T.p_direct([p0], [c], [t], 15.0, 0.5, 0.75)[0]
            X.append((p0, c, t, float(rng.random() < p)))
    r = T.apprendre(X)
    assert abs(r['sigma'] - 15.0) <= 1.5 and abs(r['beta'] - 0.5) <= 0.1 and abs(r['gamma'] - 0.75) <= 0.25 and not r['au_bord']


def test_rien_avant_le_seuil_puis_une_seule_fois():
    rng = np.random.default_rng(2)
    appr = {'E': lambda: [(0.6, rng.normal(0, 10), 0.5, float(rng.random() < 0.6)) for _ in range(600)]}
    peu = {'E': lambda: [(0.6, 3.0, 0.5, 1.0)] * 999}
    r = T.passage({}, appr, peu)
    x = r['competitions']['E']
    assert x['instantanes'] == 999 and 'verdict' not in x and 'appris' in x
    assert set(x) == {'appris', 'instantanes', 'compte_le'}              # aucun chiffre de performance
    J = [(0.6, float(c), 0.5, float(rng.random() < 0.6)) for c in rng.normal(0, 10, 1200)]
    r = T.passage(r, appr, {'E': lambda: J})
    v = r['competitions']['E']['verdict']
    assert v['n'] == 1200 and 'retenu' in v and 'calibration' in v
    r2 = T.passage(r, appr, {'E': lambda: J[:5]})
    assert r2['competitions']['E']['verdict'] == v                       # jamais rejugé


def test_workflow():
    y = open(os.path.join(RACINE, '.github', 'workflows', 'etude_direct_861.yml'), encoding='utf-8').read()
    assert ': ' not in re.search(r'^name:\s*(.+)$', y, re.M).group(1)
    assert 'python basket/etude_direct_861.py --coffre' in y and 'git add -- basket/rapport_direct_861.json' in y
