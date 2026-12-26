# -*- coding: utf-8 -*-
"""Paquet 1124 (26/12/2026, Lucas : « travaille sur le référencement ») — les mots que l'on tape dans les titres : les
trois sports sur l'accueil, la NBA sur /basket, et des liens utiles sur la page tennis du jour les jours sans match."""
import html
import re
import sys
from pathlib import Path
from types import SimpleNamespace

R = Path(__file__).resolve().parents[1]
for d in ('scripts', 'simulateur'):
    sys.path.insert(0, str(R / d))
import pages_seo as P  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
W = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')


def balises(h):
    return (html.unescape(re.search(r'<title>([^<]+)</title>', h).group(1)),
            html.unescape(re.search(r'<meta name="description" content="([^"]+)">', h).group(1)))


def test_accueil_les_trois_sports_dans_le_titre_et_le_h1():
    t, d = balises(I)
    assert 'Game Set Algo' in t and len(t) <= 70 and len(d) <= 160
    for mot in ('ronostics', 'tennis', 'foot', 'basket'):
        assert mot in t and mot in d
    h1 = re.findall(r'<h1[^>]*>([^<$]*)</h1>', I[:I.index('<script>\n(function(){')])
    assert len(h1) == 1 and h1[0].startswith('Pronostics tennis, foot et basket')
    assert "titre: 'Game Set Algo: tennis, football and basketball predictions by algorithm'" in W and 'the tennis algorithm: win %' not in W


def test_basket_annonce_la_nba_et_mene_a_ses_pages():
    t, d = balises(B)
    assert 'NBA' in t and 'NBA' in d and len(t) <= 70 and len(d) <= 160
    assert B.count('href="/nba/matchs"') >= 2 and B.count('href="/nba/classement-algo"') >= 2      # français et anglais


def test_tennis_du_jour_sans_match_mene_ailleurs():
    S = SimpleNamespace(donnees={'matchs': []}, matchs=[], jour='2026-12-26')
    for L, p in (('fr', ''), ('en', '/en')):
        h = P.page_du_jour(S, L, '2026-12-26T09:00:00Z')
        for c in ('/grand-chelem/open-australie-2027', '/foot/pronostics-aujourd-hui', '/nba/matchs'):
            assert f'<li><a href="{p}{c}">' in h, (L, c)
    assert '<li><a href="/grand-chelem/' not in P.page_du_jour(S, 'fr', '2027-03-20T09:00:00Z')
