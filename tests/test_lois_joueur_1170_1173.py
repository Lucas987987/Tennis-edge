"""1170-1173 : lois propres au joueur, suite (règles écrites avant). 1170 : seuls les rebonds défensifs passent ;
1171 : points recomposés passent ; 1172 : double-double / triple-double non ; 1173 Europe : E points et 2 points,
U points et 3 points. Branchés tout de suite, retirés si le jugement 2 (01/03/2027) échoue."""
import datetime as dt
import json
import os
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
sys.path.insert(0, os.path.join(R, 'basket'))
NBA = os.path.join(R, 'basket', 'nba')


def _lire(nom):
    return json.load(open(os.path.join(NBA if 'europe' not in nom else os.path.join(R, 'basket'), nom), encoding='utf-8'))


def _verdict(v):
    pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
    return bool(v['gain'] >= 0.002 and v['z'] > 2 and pc <= pt + 1.0)


def test_1170_1171_verdicts():
    d = _lire('etude_autres_stats_joueur_nba.json')
    assert d['paquet'] == 1170 and d['regle'].startswith('RÈGLE')
    for k, v in d['jugement_1'].items():
        assert v['passe_1'] is _verdict(v), k
    assert d['passent_1'] == ['rebonds_def']
    p = _lire('etude_points_composes_nba.json')
    assert p['paquet'] == 1171 and p['passent_1'] == ['points'] and p['jugement_1']['points']['passe_1'] is _verdict(p['jugement_1']['points'])


def test_1172_non_retenu():
    d = _lire('etude_doubles_joueur_nba.json')
    assert d['paquet'] == 1172 and d['passent_1'] == []
    import etude_doubles_joueur_nba as DD
    assert DD.actifs() == {}
    for v in d['jugement_1'].values():
        assert v['passe_1'] is False and DD.passe(v) is False


def test_1173_verdicts_europe():
    d = json.load(open(os.path.join(R, 'basket', 'etude_lois_joueur_europe.json'), encoding='utf-8'))
    assert d['paquet'] == 1173 and d['regle'].startswith('RÈGLE')
    for c, Rj in d['jugement_1'].items():
        for k, v in Rj.items():
            assert v['passe_1'] is bool(_verdict(v) and v['n'] >= 1000), (c, k)
    assert d['passent_1'] == {'E': ['points', 't2_reussis'], 'U': ['points', 't3_reussis']}


def test_1173_tables_joueur_et_adresses(tmp_path):
    import etude_lois_joueur_europe as LE
    Ac, X = LE.actifs(None, str(tmp_path / 'absent.json'))
    assert Ac == {'E': ['points', 't2_reussis'], 'U': ['points', 't3_reussis']}
    v2 = np.zeros(18)
    for k, x in dict(points=14, t2_tentes=7, t3_tentes=4, lf_tentes=3, rebonds=4, passes=3).items():
        v2[LE.IXE[k]] = x
    t = LE.tables_joueur(X, 'E', Ac['E'], v2, {'t3': 0.37, 't2': 0.55, 'lf': 0.78})
    assert len(t['points']) == 35 and len(t['t2_reussis']) == 12
    for L in t.values():
        assert all(a >= b for a, b in zip(L, L[1:]))
    assert 0.3 < t['points'][13] < 0.75
    s = tmp_path / 's.json'
    s.write_text(json.dumps({'juge': True, 'retenus': {'E': ['points'], 'U': []}}), encoding='utf-8')
    assert LE.actifs(None, str(s))[0] == {'E': ['points']}
    M = [{'comp': 'E', 'dom': 'A', 'ext': 'B', 'stats': [1], 'joueurs': {'A': [('p', [30, 10, 4, 8, 2, 4, 0, 0] + [0] * 10, 'x')]}},
         {'comp': 'E', 'dom': 'A', 'ext': 'B', 'futur': True, 'joueurs': {'A': [('p', None, 'x')]}}]
    ad = LE.adresses_europe(M, {'E': {'t3': 0.36, 't2': 0.52, 'lf': 0.75}})
    assert abs(ad[(0, 'p')]['t3'] - 0.36) < 1e-9 and ad[(1, 'p')]['t3'] > 0.36 and ad[(1, 'p')]['lf'] == pytest.approx(0.75)


def test_site_nba_1170_1171():
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    r = PN.regles_nba()
    assert list(r['tables_1170']) == ['rebonds_def'] and 'tables_1171' in r
    v2 = np.zeros(len(W.IX))
    for k, x in dict(t3_tentes=7, tirs_tentes=17, tirs_reussis=8, t3_reussis=2.8, points=21, lf_tentes=4.5, rebonds_def=6.5).items():
        v2[W.IX[k]] = x
    t = PN.extras_joueur(r, v2, v2, v2, None, {'t3_reussis': 0.4, 'deux_points': 0.52, 'lf_reussis': 0.8})['t']
    assert len(t['points']) == 45 and len(t['rebonds_def']) == 18
    assert all(a >= b for a, b in zip(t['points'], t['points'][1:]))
    assert 'points' not in PN.extras_joueur(r, v2, v2, v2, None, {'t3_reussis': 0.4}).get('t', {})


def test_site_europe_branche():
    src = open(os.path.join(R, 'basket', 'previsions.py'), encoding='utf-8').read()
    assert 'def tables_joueur_1173(' in src and "e['t'] = t1173[(i, pid)]" in src


@pytest.mark.parametrize('mod', ['etude_autres_stats_joueur_nba', 'etude_points_composes_nba', 'etude_doubles_joueur_nba',
                                 'etude_lois_joueur_europe'])
def test_jugement_2_refuse_avant_la_date(mod):
    m = __import__(mod)
    with pytest.raises(SystemExit) as e:
        m.etude_suite(True, aujourdhui=dt.date(2027, 2, 28))
    assert '2027-03-01' in str(e.value)
