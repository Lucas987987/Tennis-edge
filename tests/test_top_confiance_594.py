"""Paquet 594 — tableau « nos 30 % de matchs les plus sûrs » et courbe du tableau des scores lisible en thème clair."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import vitrine as V  # noqa: E402


def test_top_30_trie_sur_le_pourcentage_annonce():
    pts = [(0.95, 1)] * 10 + [(0.2, 0)] * 5 + [(0.6, 0)] * 15 + [(0.55, 1)] * 20     # 50 matchs
    T = V._top_confiance(pts)
    assert T['part_pct'] == 30 and T['haut']['n'] == 15 and T['reste']['n'] == 35 and T['tous']['n'] == 50
    assert T['seuil_pct'] == 80.0                       # le 15e plus sûr : un favori à 80 % (p = 0,2 côté away)
    assert T['haut']['pct'] == 100.0 and T['haut']['annonce_pct'] == 90.0
    assert V._top_confiance(pts[:20]) is None           # moins de 30 matchs


def test_branche_dans_le_bilan_et_la_page():
    src = open(os.path.join(ICI, '..', 'simulateur', 'vitrine.py'), encoding='utf-8').read()
    assert "'top_confiance': _top_confiance(points)" in src and 'top_confiance=_top_confiance(v)' in src
    h = open(os.path.join(ICI, '..', 'algo', 'index.html'), encoding='utf-8').read()
    assert 'id="bilan-top"' in h and 'rendBilanTop(C ? C.top_confiance : B.top_confiance);' in h
    i = h.index('function courbeSvg(c)')
    assert '#D4FF3A' not in h[i:h.index('\n}', i)]       # la courbe suit la couleur du thème (lisible en clair)
