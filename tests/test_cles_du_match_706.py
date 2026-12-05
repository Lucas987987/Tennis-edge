"""Paquet 706 — « Les clés du match » : récit d'avant-match écrit automatiquement (descriptif, sans cote ni %)."""
import collections
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as P  # noqa: E402


def _site(nb=(8, 5)):
    class S:
        pass
    S.duels = collections.defaultdict(list)
    S.par_joueur = collections.defaultdict(list)
    for nom, v in zip(('Clara Burel', 'Teodora Kostovic'), nb):
        for i in range(10):
            m = {'home': nom, 'away': f'X{nom[0]}{i}', 'debut': f'2026-11-{i + 1:02d}T10:00',
                 'reel': {'gagnant': 'home' if i < v else 'away', 'sets': '2-1' if i % 2 else '2-0'}}
            S.par_joueur[nom].append(m)
    return S


PROF = {P.PSA.cle('Clara Burel'): {'tout': {'m': 30, 'ps': 58.4, 'p1': 61.7, 'bs': 53.2, 'bc': 48.3, 'tb': [9, 8]},
                                    'cl': {'rang': 152}},
        P.PSA.cle('Teodora Kostovic'): {'tout': {'m': 25, 'ps': 61.0, 'p1': 64.3, 'bs': 56.5, 'bc': 41.0, 'tb': [4, 6]},
                                         'cl': {'rang': 150}}}
M = {'home': 'Clara Burel', 'away': 'Teodora Kostovic', 'circuit': 'WTA', 'uid': 'u'}


def test_recit_complet_et_ordonne():
    ph, cmp_ = P.cles_du_match('Clara Burel', 'Teodora Kostovic', _site(), 'fr', PROF, 'WTA')
    txt = [re.sub('<[^>]+>', '', p) for p, _ in ph]
    assert txt[0].startswith('Clara Burel (152e mondiale) affronte Teodora Kostovic (150e).')
    assert 'Premier face-à-face' in txt[0]
    assert any(t.startswith('Au service, avantage Teodora Kostovic.') for t in txt)
    assert any(t.startswith('Au retour, avantage Clara Burel.') for t in txt)
    assert any('8 de ses 10 derniers matchs analysés' in t for t in txt)
    poids = [w for _, w in ph[1:]]
    assert poids == sorted(poids, reverse=True)                                  # le plus marqué d'abord
    assert {c[0] for c in cmp_} >= {'Classement', 'Points gagnés au service', '10 derniers matchs'}


def test_bloc_html_fr_en_sans_cote_ni_pct_algo():
    for L in ('fr', 'en'):
        b = P.bloc_cles(M, _site(), L, PROF)
        assert b.startswith('<div class="panel cles">') and 'cm-b' in b
        bas = b.lower()
        for mot in ('cote', 'odds', 'marché', 'pinnacle', 'pari'):
            assert mot not in bas, mot
    assert 'joueuses' in P.bloc_cles(M, _site(), 'fr', PROF)


def test_trop_peu_de_donnees_pas_de_bloc():
    vide = _site()
    vide.par_joueur.clear()
    assert P.bloc_cles(M, vide, 'fr', {}) == ''


def test_rang_un():
    p = {k: dict(v, cl={'rang': 1}) for k, v in PROF.items()}
    ph, _ = P.cles_du_match('Clara Burel', 'Teodora Kostovic', _site(), 'fr', p, 'WTA')
    assert '(1re mondiale)' in ph[0][0]


def test_branche_sur_la_page_a_venir():
    s = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert '{bloc_cles(m, S, L)}' in s and '<div class="duo">' in s
    assert '.cm-b{' in s


def test_708_points_gagnes_au_retour():
    rangs = {'retours': {P.PSA.cle('Clara Burel'): {'WTA': [430, 1000, 200, 600, 12], 'CH': [10, 20, 5, 12, 1]},
                         P.PSA.cle('Teodora Kostovic'): {'WTA': [400, 1000, 190, 600, 9]}}}
    r = P.retour_de('Clara Burel', 'WTA', rangs)
    assert round(r[0], 1) == round(100 * 440 / 1020, 1) and r[3] == 13          # circuits additionnés
    assert P.retour_de('Teodora Kostovic', 'WTA', {'retours': {P.PSA.cle('Teodora Kostovic'): {'WTA': [40, 100, 19, 60, 4]}}}) is None
    ph, cmp_ = P.cles_du_match('Clara Burel', 'Teodora Kostovic', _site(), 'fr', PROF, 'WTA', rangs)
    t = [re.sub('<[^>]+>', '', p) for p, _ in ph]
    ret = [x for x in t if x.startswith('Au retour')]
    assert len(ret) == 1 and 'des points gagnés au retour (Teodora Kostovic 40 %)' in ret[0]
    assert 'contre la 1re balle' in ret[0] and 'de balles de break converties' in ret[0]
    assert 'Points gagnés au retour' in [c[0] for c in cmp_]
    en = P.bloc_cles(M, _site(), 'en', PROF, rangs)
    assert 'of return points won' in en


def test_708_tops_exporte_les_retours():
    import tops
    a = {'nom': 'Clara Burel', 'm': 6, 'r_gagnes': 40, 'r_pts': 100, 'r1_gagnes': 20, 'r1_pts': 60}
    assert tops.retours({'WTA': {1: a}}) == {'clara burel': {'WTA': [40, 100, 20, 60, 6]}}
    assert tops.retours({'WTA': {1: a, 2: dict(a)}}) == {}                      # homonymes : écartés
    s = open(os.path.join(R, 'scripts', 'tops.py'), encoding='utf-8').read()
    assert "'retours': retours(J)" in s


def test_709_retour_dans_le_profil_de_saison():
    prof = {P.PSA.cle('Alex de Minaur'): {'an': 2026, 'tout': {'m': 60, 'v': 40, 'ps': 64.0, 'p1': 70.0, 'p2': 52.0,
                                                               'pr': 60.0, 'ac': 4.1, 'df': 2.9, 'bs': 62.0, 'bc': 43.0,
                                                               'tb': [17, 9]}}}
    rangs = {'retours': {P.PSA.cle('Alex de Minaur'): {'ATP': [4000, 10000, 1900, 6000, 60]}}}
    b = P.bloc_profil_saison('Alex de Minaur', 'fr', prof, rangs)
    vis, reste = b.split('<details')
    assert 'Points gagnés au retour' in vis and "d'après 60 feuilles de match" in vis and '40 %' in vis
    assert vis.index('Balles de break sauvées') < vis.index('Points gagnés au retour') < vis.index('Balles de break converties')
    assert 'Au retour de la 1re balle' in reste and '32 %' in reste and 'Au retour de la 2e balle' in reste and '52 %' in reste
    assert 'Return points won' in P.bloc_profil_saison('Alex de Minaur', 'en', prof, rangs)
    assert 'Points gagnés au retour' not in P.bloc_profil_saison('Alex de Minaur', 'fr', prof, {'retours': {}})
