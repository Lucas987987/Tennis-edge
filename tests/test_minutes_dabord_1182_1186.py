"""1182 : minutes d'abord (combinaisons NBA, double-double) ; 1183 : play-off (passes) ; 1184 : minutes d'abord Europe ;
1185 : minutes d'abord stats simples NBA ; 1186 : recalage des annonces tennis (non retenu). Règles écrites avant."""
import json
import os
import sys

import numpy as np

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
sys.path.insert(0, os.path.join(R, 'basket'))


def _passe(v):
    return bool(v['gain'] >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1.0)


def test_1182_verdicts():
    import etude_minutes_dabord_nba as MD
    d = json.load(open(MD.SORTIE, encoding='utf-8'))
    assert d['paquet'] == 1182 and d['regle'].startswith('RÈGLE')
    for k, v in d['jugement_1']['combinaisons'].items():
        assert v['passe_1'] is _passe(v), k
    assert d['branches'] == ['pts_reb_pas', 'pts_reb', 'pts_pas', 'reb_pas', 'dd']
    assert len(d['site']['scenarios']) == 5 and all(len(s) == 10 for s in d['site']['scenarios'])


def test_1183_1185_verdicts():
    import etude_playoffs_joueur_nba as PO
    import etude_minutes_dabord_simples_nba as MS
    d = json.load(open(PO.SORTIE, encoding='utf-8'))
    assert d['retenus'] == ['passes'] and PO.actifs() == {'passes': d['site']['delta']['passes']}
    t = PO.corriger([0.9, 0.6, 0.3], -0.14)
    assert t[0] < 0.9 and t[1] < 0.6 and all(a >= b for a, b in zip(t, t[1:]))
    e = json.load(open(MS.SORTIE, encoding='utf-8'))
    for k, v in e['jugement_1'].items():
        assert v['passe_1'] is _passe(v) and v['branche'] is bool(v['passe_1'] and v['gain'] > v['gain_branche_avant']), k
    assert e['branches'] == ['points', 'deux_points', 't3_reussis', 'rebonds', 'passes']


def test_1184_europe():
    import etude_minutes_dabord_europe as ME
    import etude_lois_joueur_europe as LE
    d = json.load(open(ME.SORTIE, encoding='utf-8'))
    assert d['branches'] == {'E': ['points', 'rebonds', 'passes', 't3_reussis', 't2_reussis'], 'U': ['points', 't3_reussis']}
    S = ME.actifs()
    v2 = np.zeros(18)
    for k, x in dict(minutes=26, t2_tentes=7, t3_tentes=5, lf_tentes=3, rebonds=5, passes=3).items():
        v2[LE.IXE[k]] = x
    t = ME.site_joueur(S['E'], v2, {'t3': 0.38, 't2': 0.55, 'lf': 0.78})
    assert set(t) == {'points', 'rebonds', 'passes', 't3_reussis', 't2_reussis'}
    for L in t.values():
        assert all(a >= b for a, b in zip(L, L[1:]))


def test_site_nba_1182_1185():
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    r = PN.regles_nba()
    assert 'minutes_1182' in r and 'simples_1185' in r and r['playoffs_1183'] == {'passes': json.load(
        open(os.path.join(R, 'basket/nba/etude_playoffs_joueur_nba.json')))['site']['delta']['passes']}
    v2 = np.zeros(len(W.IX))
    for k, x in dict(minutes=33, t3_tentes=7, tirs_tentes=17, tirs_reussis=8, t3_reussis=2.8, rebonds=8.5, passes=6.2,
                     points=21, lf_tentes=4.5, rebonds_def=6.5, contres=0.8, interceptions=1.1).items():
        v2[W.IX[k]] = x
    ad = {'t3_reussis': 0.4, 'deux_points': 0.52, 'lf_reussis': 0.8}
    s, ex = PN.joueur_s_extras(r, (v2, v2, v2, None, ad))
    for k in ('pts_reb_pas', 'pts_reb', 'pts_pas', 'reb_pas', 'points', 't2_reussis', 't3_reussis', 'rebonds', 'passes'):
        assert all(a >= b for a, b in zip(ex['t'][k], ex['t'][k][1:])), k
    assert 0 < ex['dd'] < 100
    _, ex2 = PN.joueur_s_extras(r, (v2, v2, v2, None, ad), 'finales')
    assert ex2['t']['passes'][5] < ex['t']['passes'][5] and ex2['t']['rebonds'] == ex['t']['rebonds']


def test_1186_tennis():
    d = json.load(open(os.path.join(R, 'simulateur/etude_recalage_annonces_tennis.json'), encoding='utf-8'))
    assert d['paquet'] == 1186 and d['retenus'] == []
    for k, v in d['jugement_1'].items():
        if 'gain' in v:
            assert v['passe_1'] is _passe(v), k


def test_jugements_2_refusent_avant_la_date():
    import datetime as dt
    import pytest
    for mod in ('etude_minutes_dabord_nba', 'etude_minutes_dabord_simples_nba', 'etude_minutes_dabord_europe'):
        m = __import__(mod)
        with pytest.raises(SystemExit) as e:
            m.etude_suite(True, aujourdhui=dt.date(2027, 2, 28))
        assert '2027-03-01' in str(e.value)
