"""924 : « Pourquoi cette projection ? » (la valeur v2 décomposée, matchs à venir) ; 925 : alertes quand une projection
bouge après le rapport des blessures (jamais dans les versions libres)."""
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'tests'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import etude_joueurs_v2_nba as W  # noqa: E402
import previsions_nba as N  # noqa: E402

PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_decomposition_somme_egale_valeur():
    import test_basket_nba_previsions_801 as T
    d = T.monde()['doc']
    vus = 0
    for m in d['matchs']:
        for c in ('dom', 'ext'):
            for j in m['joueurs'][c]:
                if m['statut'] == 'termine':
                    assert 'pq' not in j
                    continue
                for s, P in j['pq'].items():
                    tot = sum(P.values())
                    if tot > 0.1:                                                 # au-dessus du plancher à 0
                        assert abs(tot - j['s'][s][0]) <= 0.06 + 0.005 * len(P), (s, P, j['s'][s])
                vus += 1
    assert vus > 10
    assert set(W.GROUPES_STAT) <= set(k for k in PAGE[PAGE.index('const PQ_LIB'):PAGE.index('function pourquoiProjection')].split("'") if k.isidentifier()) | set(W.GROUPES_STAT)


def test_page_pourquoi():
    f = PAGE[PAGE.index('function pourquoiProjection('):PAGE.index('/* 913 : combinaisons attendues')]
    assert "const P = (j.pq || {})[k];" in f and 'Sa moyenne de la saison' in f and "${vedette}${pourquoiP}" in PAGE
    for g in list(W.GROUPES_STAT) + list(W.GROUPES_MIN):
        assert f"{g}: [" in PAGE[PAGE.index('const PQ_LIB'):PAGE.index('function pourquoiProjection')], g


def test_alertes():
    ancien = {'joueurs': {'N:a': {'points': [20.0, 12, 28]}, 'N:b': {'points': [10.0, 4, 16]}, 'N:c': {'points': [3.0, 0, 7]}}}
    m = {'id': 'N2026_1', 'debut': '2026-12-15T00:30Z', 'avec_absences': True, 'dom': {'nom': 'Boston Celtics'}, 'ext': {'nom': 'X'},
         'joueurs': {'dom': [{'id': 'N:a', 'nom': 'A', 's': {'points': [24.0]}}, {'id': 'N:b', 'nom': 'B', 's': {'points': [11.0]}}],
                     'ext': [{'id': 'N:c', 'nom': 'C', 's': {'points': [5.6]}}]}}
    L = N.alertes_projections(ancien, m, [])
    assert [(a['id'], a['avant'], a['apres']) for a in L] == [('N:a', 20.0, 24.0), ('N:c', 3.0, 5.6)]
    assert L[0]['equipe'] == 'Boston Celtics'
    assert N.alertes_projections(ancien, dict(m, avec_absences=False), []) == []           # sans rapport : rien
    m2 = dict(m, joueurs={'dom': [{'id': 'N:a', 'nom': 'A', 's': {'points': [26.0]}}], 'ext': []})
    L2 = N.alertes_projections(ancien, m2, L)
    assert [(a['id'], a['apres']) for a in L2] == [('N:c', 5.6), ('N:a', 26.0)]              # la plus récente remplace


def test_jamais_dans_les_versions_libres():
    doc = {'matchs': [], 'projections_bougent': [{'id': 'N:a'}]}
    assert 'projections_bougent' not in N.version_libre(doc, set(), '2026-12-14T20:00Z')
    assert 'projections_bougent' not in N.version_compte(doc, set(), '2026-12-14T20:00Z')
