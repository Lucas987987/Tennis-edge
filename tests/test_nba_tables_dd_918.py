"""918 : tables « au moins N » et double/triple-double NBA — A et B jugés sur 2023-26 (échec), C (table décalée au-delà
du dernier centre) jugé une seule fois sur 2026-27 ; le site ne prend que ce qui est affichable."""
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import etude_tables_dd_nba as G  # noqa: E402
import previsions_nba as N  # noqa: E402

J = json.loads((R / 'basket' / 'nba' / 'etude_tables_dd_nba.json').read_text(encoding='utf-8'))
PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_regle_et_verdicts():
    assert J['paquet'] == 918 and 'AVANT tout calcul' in J['regle'] and 'C. (ajouté APRÈS avoir vu A et B' in J['regle']
    for k, b in J['tables'].items():
        assert b['affichee'] == b['table_jugee']['calibree']
    for k, b in J['c']['tables'].items():
        assert b['affichee'] == (b['table_jugee_2026_27']['calibree'] and J['c']['cas_2026_27'] >= 1000)
    for k, b in list(J['doubles'].items()) + list(J['c']['doubles'].items()):
        jm = b.get('juge_modele') or b.get('juge_2026_27')
        assert b['affiche'] == (jm['n'] >= 1000 and jm['calibre'] and b['z'] > 3.0)


def test_proba_decalee():
    T = {'centres': [1.0, 2.0], 'au_moins': [[0.5, 0.2, 0.1], [0.8, 0.5, 0.3]]}
    p = G.proba_decalee(T, np.array([1.5, 2.0, 3.0, 3.0, 3.5, 3.0]), np.array([2, 2, 2, 3, 3, 0]))
    assert np.allclose(p, [0.35, 0.5, 0.8, 0.5, 0.65, 1.0])
    q = np.array([[0.5, 0.5, 0.0, 0.0, 0.0]])
    assert np.isclose(G.au_moins_k(q, 2)[0], 0.25) and np.isclose(G.au_moins_k(q, 1)[0], 0.75)


def test_site_et_page():
    Rg = N.regles_nba()
    attendues = {k for k, b in J['c']['tables'].items() if b['affichee'] and k in N.E.NOMS_STATS and not Rg['stats'][k].get('table')}
    assert set(Rg.get('tables_918') or {}) == attendues
    Q = N.questions_nba(Rg)
    for k in attendues:
        assert Q[k]['loi'] == 'empirique_decalee'
    f = PAGE[PAGE.index('function pAuMoinsStat('):PAGE.index('function pAuMoins(')]
    assert "if (loi === 'empirique_decalee')" in f and 'const S = t => (t <= 0 ? 1 : t < L.length ? L[t] : 0)' in f
    if (J['c']['doubles'].get('td') or {}).get('affiche'):
        e = N.extras_joueur(Rg, *[np.array([34, 27, 10, 9, 2, 1.5, 0.6, 3, 10, 20, 7, 6, 7, 1, 9, 2.5])] * 3)
        assert 0 < e['td'] < 100
