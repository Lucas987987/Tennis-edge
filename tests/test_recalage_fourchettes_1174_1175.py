"""1174 : recalage par tranches (NBA et EuroLeague 3 points branchés) ; 1175 : fourchettes NBA tirées de la même loi
que le % (points, 2 points, rebonds, rebonds défensifs). Règles écrites avant ; retirés si le jugement 2 échoue."""
import datetime as dt
import json
import os
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
sys.path.insert(0, os.path.join(R, 'basket'))


def test_1174_verdicts():
    d = json.load(open(os.path.join(R, 'basket', 'etude_recalage_souple.json'), encoding='utf-8'))
    assert d['paquet'] == 1174 and d['regle'].startswith('RÈGLE')
    for c, Rj in d['jugement_1'].items():
        for k, v in Rj.items():
            pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
            ok = v['gain'] >= 0.002 and v['z'] > 2 and pc <= pt + 1.0 and (c == 'N' or v['n'] >= 1000)
            assert v['passe_1'] is bool(ok), (c, k)
    assert d['branches'] == {'N': ['t3_reussis'], 'E': ['t3_reussis'], 'U': []}


def test_1174_outils():
    import etude_recalage_souple as RS
    assert RS.pav([0.1, 0.3, 0.2, 0.5], [1, 1, 1, 1]) == pytest.approx([0.1, 0.25, 0.25, 0.5])
    p = np.linspace(0.01, 0.99, 3000)
    h = (np.random.default_rng(0).random(3000) < p ** 1.3).astype(float)
    T = RS.apprendre_tranches(p, h)
    q = RS.recaler_tranches(p, T)
    assert np.all(np.diff(q) >= -1e-12) and 0 < q.min() and q.max() < 1
    Ch = RS.actifs()['N']['t3_reussis']
    t = RS.table_site(Ch, [0.9, 0.7, 0.5, 0.3, 0.15, 0.07, 0.03, 0.01, 0.005, 0.002], 2.5)
    assert all(a >= b for a, b in zip(t, t[1:]))


def test_1175_verdicts_et_lignes():
    import etude_fourchettes_joueur_nba as FJ
    d = json.load(open(FJ.SORTIE, encoding='utf-8'))
    assert d['paquet'] == 1175 and d['regle'].startswith('RÈGLE')
    for k, v in d['jugement_1'].items():
        assert v['passe_1'] is FJ.passe(v), k
    assert d['passent_1'] == ['points', 'deux_points', 'rebonds', 'passes', 'rebonds_def']
    assert set(FJ.actifs()) == {'points', 't2_reussis', 'rebonds', 'passes', 'rebonds_def'}
    L = FJ.ligne_depuis_table(8.4, [0.99, 0.97, 0.93, 0.86, 0.76, 0.64, 0.52, 0.41, 0.31, 0.22, 0.15, 0.09, 0.05], 0.85, 0.67)
    assert L[3] == 1 and L[1] <= L[4] <= L[5] <= L[2] and L[1] <= 8.4 <= L[2]


def test_site_nba_1174_1175():
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    r = PN.regles_nba()
    assert 't3_reussis' in r['tables_1174'] and set(r['fourchettes_1175']) == {'points', 't2_reussis', 'rebonds', 'passes', 'rebonds_def'}
    v2 = np.zeros(len(W.IX))
    for k, x in dict(minutes=33, t3_tentes=7, tirs_tentes=17, tirs_reussis=8, t3_reussis=2.8, rebonds=8.5, passes=6.2,
                     points=21, lf_tentes=4.5, rebonds_def=6.5).items():
        v2[W.IX[k]] = x
    s, ex = PN.joueur_s_extras(r, (v2, v2, v2, None, {'t3_reussis': 0.4, 'deux_points': 0.52, 'lf_reussis': 0.8}))
    for k in ('points', 't2_reussis', 'rebonds', 'rebonds_def'):
        v = s[k]
        assert len(v) == 6 and v[1] <= v[4] <= v[5] <= v[2] and v[1] <= v[0] <= v[2], (k, v)
    assert len(ex['t']['t3_reussis']) == 10


def test_site_europe_1174():
    import etude_lois_joueur_europe as LE
    import etude_recalage_souple as RS
    Ac, X = LE.actifs()
    v2 = np.zeros(18)
    for k, x in dict(points=14, t2_tentes=7, t3_tentes=5, lf_tentes=3, t3_reussis=1.8).items():
        v2[LE.IXE[k]] = x
    t = LE.tables_joueur(X, 'E', Ac['E'], v2, {'t3': 0.38, 't2': 0.55, 'lf': 0.78}, RS.actifs().get('E'))
    assert set(t) == {'points', 't2_reussis', 't3_reussis'} and len(t['t3_reussis']) == 8


@pytest.mark.parametrize('mod', ['etude_recalage_souple', 'etude_fourchettes_joueur_nba'])
def test_jugement_2_refuse_avant_la_date(mod):
    m = __import__(mod)
    with pytest.raises(SystemExit) as e:
        m.etude_suite(True, aujourdhui=dt.date(2027, 2, 28))
    assert '2027-03-01' in str(e.value)
