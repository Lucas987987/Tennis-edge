# -*- coding: utf-8 -*-
"""Paquet 729 : page publique « bilan de la saison » (/bilan-saison)."""
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))

import pages_seo as P  # noqa: E402


def _m(uid, h, a, p, g, c='CH', d='2026-11-10T12:00', interrompu=False):
    return {'uid': uid, 'home': h, 'away': a, 'circuit': c, 'debut': d, 'tournoi': 'T', 'surface': 'Hard',
            'premier': {'combinaison': {'p_home': p}}, 'reel': {'gagnant': g, 'interrompu': interrompu}}


def test_chiffres_saison():
    M = [_m('1', 'A', 'B', 0.8, 'home'), _m('2', 'A', 'C', 0.9, 'away', c='ATP', d='2026-10-30T12:00'),
         _m('3', 'B', 'C', 0.4, 'away'), _m('4', 'A', 'B', 0.6, 'home', interrompu=True)]
    S = P.Site(M)
    x = P.saison(S)
    assert (x['k'], x['n']) == (2, 3)
    assert abs(x['brier'] - ((0.2 ** 2 + 0.9 ** 2 + 0.4 ** 2) / 3)) < 1e-9
    assert x['f70'] == (1, 2) and x['erreurs'][0]['uid'] == '2'
    assert [m for m, _, _ in x['mois']] == ['2026-10', '2026-11']


def test_page_sans_mot_interdit_et_branchee():
    M = [_m(str(i), 'A%d' % (i % 5), 'B%d' % (i % 7), 0.7, 'home' if i % 3 else 'away') for i in range(60)]
    S = P.Site(M)
    for L in ('fr', 'en'):
        h = P.page_saison(S, L).lower()
        b = h[h.index('<h1>'):h.index('<footer')]
        for mot in ('cote', 'marché', 'pari ', 'pinnacle', ' odds', 'betting'):
            assert mot not in b, (L, mot)
    s = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert "_ecrire(d, 'bilan-saison.html', page_saison(S, L))" in s
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "'accuracy', 'bilan-saison']" in w
    i = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert 'href="/bilan-saison" data-t="lg_saison"' in i and '"lg_saison":"Season review"' in i
