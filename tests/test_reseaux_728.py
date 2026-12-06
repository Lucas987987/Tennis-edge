# -*- coding: utf-8 -*-
"""Paquet 728 : liens X, YouTube et Instagram sur le site de l'algo."""
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
X, YT, IG = 'https://x.com/GameSetAlgo', 'https://www.youtube.com/@GameSetAlgo', 'https://www.instagram.com/gamesetalgo/'


def lire(f):
    return open(os.path.join(R, f), encoding='utf-8').read()


def test_accueil_pied_et_donnees_structurees():
    s = lire('algo/index.html')
    pied = s[s.index('<footer>'):s.index('</footer>')]
    for u in (X, YT, IG):
        assert f'href="{u}"' in pied
        assert u in s[:s.index('</head>')]                     # sameAs de l'Organization
    assert pied.count('rel="noopener me"') == 3 and "rs_suivre:'Follow the algo'" in s and '"rs_suivre":"Follow the algo"' in s


def test_autres_pages():
    for f in ('algo/apropos.html', 'algo/methode.html', 'scripts/pages_seo.py'):
        s = lire(f)
        assert all(u in s for u in (X, YT, IG)), f


def test_pages_seo_pied_genere():
    sys.path.insert(0, os.path.join(R, 'scripts'))
    import pages_seo as S
    assert X in open(S.__file__, encoding='utf-8').read()
