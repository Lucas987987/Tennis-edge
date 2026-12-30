"""1176 : fourchettes Europe tirées de la loi du joueur (EuroLeague points et 2 points, EuroCup points) ; combinés NBA
alignés sur les % propres au joueur ; 1177 : combinaisons NBA (points + rebonds, rebonds + passes) ; 1178 : points +
rebonds + passes avec le recalage par tranches. Règles écrites avant ; retirés si le jugement 2 échoue."""
import datetime as dt
import json
import os
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
sys.path.insert(0, os.path.join(R, 'basket'))


def test_1176_verdicts():
    import etude_fourchettes_joueur_europe as FE
    d = json.load(open(FE.SORTIE, encoding='utf-8'))
    assert d['paquet'] == 1176 and d['regle'].startswith('RÈGLE')
    for c, Rj in d['jugement_1'].items():
        for k, v in Rj.items():
            assert v['passe_1'] is FE.passe(v), (c, k)
    assert d['passent_1'] == {'E': ['points', 't2_reussis'], 'U': ['points']}
    assert set(FE.actifs()['E']) == {'points', 't2_reussis'}


def test_1177_1178_verdicts():
    import etude_combinaisons_joueur_nba as CB
    import etude_combinaisons_recalage_nba as CR
    d = json.load(open(CB.SORTIE, encoding='utf-8'))
    assert d['paquet'] == 1177 and d['passent_1'] == ['pts_reb', 'reb_pas']
    for k, v in d['jugement_1'].items():
        pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
        assert v['passe_1'] is bool(v['gain'] >= 0.002 and v['z'] > 2 and pc <= pt + 1.0), k
    e = json.load(open(CR.SORTIE, encoding='utf-8'))
    assert e['paquet'] == 1178 and e['passent_1'] == ['pts_reb_pas']


def test_convolution():
    import etude_combinaisons_joueur_nba as CB
    P = np.array([[0.5, 0.5]])
    Q = np.array([[0.2, 0.8]])
    assert CB.convoluer(P, Q) == pytest.approx(np.array([[0.1, 0.5, 0.4]]))
    assert CB.au_moins(np.array([[0.1, 0.5, 0.4]]), 3)[:, 0] == pytest.approx([0.9, 0.4, 1e-6], abs=1e-6)


def test_site_combos():
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    r = PN.regles_nba()
    v2 = np.zeros(len(W.IX))
    for k, x in dict(minutes=33, t3_tentes=7, tirs_tentes=17, tirs_reussis=8, t3_reussis=2.8, rebonds=8.5, passes=6.2,
                     points=21, lf_tentes=4.5, rebonds_def=6.5, contres=0.8, interceptions=1.1).items():
        v2[W.IX[k]] = x
    _, ex = PN.joueur_s_extras(r, (v2, v2, v2, None, {'t3_reussis': 0.4, 'deux_points': 0.52, 'lf_reussis': 0.8}))
    for k, n in (('pts_reb_pas', 70), ('pts_reb', 60), ('reb_pas', 30)):
        t = ex['t'][k]
        assert len(t) == n and all(a >= b for a, b in zip(t, t[1:]))
    assert 'con_int' not in ex['t']   # 1182 : points + passes branché par « minutes d'abord »


def test_site_europe_fourchettes_branche():
    src = open(os.path.join(R, 'basket', 'previsions.py'), encoding='utf-8').read()
    assert 'FE76.actifs()' in src and 'FJ75.ligne_depuis_table' in src


@pytest.mark.parametrize('mod', ['etude_fourchettes_joueur_europe', 'etude_combinaisons_joueur_nba', 'etude_combinaisons_recalage_nba'])
def test_jugement_2_refuse_avant_la_date(mod):
    m = __import__(mod)
    with pytest.raises(SystemExit) as e:
        m.etude_suite(True, aujourdhui=dt.date(2027, 2, 28))
    assert '2027-03-01' in str(e.value)
