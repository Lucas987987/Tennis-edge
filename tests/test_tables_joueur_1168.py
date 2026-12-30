"""1168 : tables « au moins N » propres au joueur, critère par critère (règle écrite avant). Jugement 1 : seul le 3 points
passe ; le 2 points (0,00199 pour 0,002) est branché aussi sur décision de Lucas ; les deux sont retirés si le jugement 2
(01/03/2027) échoue."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
J = os.path.join(R, 'basket/nba/etude_tables_joueur_nba.json')


def test_1168_verdict():
    d = json.load(open(J, encoding='utf-8'))
    assert d['paquet'] == 1168 and d['regle'].startswith('RÈGLE')
    for k, v in d['jugement_1'].items():
        pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
        assert v['passe_1'] is bool(v['gain'] >= 0.002 and v['z'] > 2 and pc <= pt + 1.0), k
    assert d['passent_1'] == ['deux_points', 't3_reussis']   # 1190 : correction du calcul (30/12/2026)


def test_1168_criteres_actifs_et_retrait(tmp_path):
    import etude_tables_joueur_nba as T
    A = T.criteres_actifs(J, str(tmp_path / 'absent.json'))
    assert list(A) == ['t3_reussis', 'deux_points'] and 0.3 < A['t3_reussis']['ligue'] < 0.4 and 0.45 < A['deux_points']['ligue'] < 0.6
    assert list(T.EXCEPTIONS) == ['deux_points'] and A['deux_points']['table_commune']['au_moins']
    s = tmp_path / 'suite.json'
    s.write_text(json.dumps({'juge': True, 'retenus': [], 'a_retirer': ['t3_reussis', 'deux_points']}), encoding='utf-8')
    assert T.criteres_actifs(J, str(s)) == {}
    s.write_text(json.dumps({'juge': True, 'retenus': ['t3_reussis'], 'a_retirer': ['deux_points']}), encoding='utf-8')
    assert list(T.criteres_actifs(J, str(s))) == ['t3_reussis']
    s.write_text(json.dumps({'juge': False, 'lignes_a_ce_jour': 10}), encoding='utf-8')
    assert len(T.criteres_actifs(J, str(s))) == 2
    assert T.criteres_actifs(str(tmp_path / 'rien.json')) == {}


def test_1168_table_joueur_decroissante_et_volume():
    import etude_tables_joueur_nba as T
    A = T.criteres_actifs(J, '/nonexistent')['t3_reussis']
    petit, gros = T.table_joueur('t3_reussis', A, 0.8), T.table_joueur('t3_reussis', A, 3.5)
    assert len(gros) == T.N_SITE['t3_reussis']
    assert all(a >= b for a, b in zip(gros, gros[1:])) and all(0 <= x <= 1 for x in gros)
    assert gros[0] > petit[0] and gros[2] > petit[2]


def test_1168_adresse_avant_le_match():
    import numpy as np
    import etude_tables_joueur_nba as T
    a = T.adresse_par_ligne([0, 1, 2], ['x', 'x', 'x'], np.array([5.0, 0, 0]), np.array([5.0, 0, 0]),
                            np.array([True, False, True]), 0.36, 100.0)
    assert abs(a[0] - 0.36) < 1e-9 and a[1] > 0.36 and abs(a[1] - a[2]) < 1e-12


def test_1168_extras_joueur_et_site():
    import numpy as np
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    regles = PN.regles_nba()
    assert 't3_reussis' in regles.get('tables_1168', {})
    v2 = np.zeros(len(W.IX))
    v2[W.IX['t3_tentes']] = 7.0
    out = PN.extras_joueur(regles, v2, v2, v2, None, {'t3_reussis': 0.40})
    assert len(out['t']['t3_reussis']) == 10 and out['t']['t3_reussis'][0] > 0.8
    assert not {'t3_reussis', 't2_reussis'} & set(PN.extras_joueur(regles, v2, v2, v2, None, None).get('t', {}))   # sans adresse
    v2[W.IX['tirs_tentes']], v2[W.IX['tirs_reussis']], v2[W.IX['t3_reussis']] = 17.0, 8.0, 2.8
    ad = {'t3_reussis': 0.40, 'deux_points': 0.52}
    t = PN.extras_joueur(regles, v2, v2, v2, None, ad)['t']
    assert {'t3_reussis', 't2_reussis'} <= set(t) and len(t['t2_reussis']) == 16   # 1169 ajoute rebonds et passes
    l2 = PN.stats_joueur(regles, v2, v2, v2, None, ad)['t2_reussis']
    assert abs(l2[0] - 5.2) < 0.06 and l2[1] <= l2[0] <= l2[2] and l2[3] == 1
    assert 't2_reussis' not in PN.stats_joueur(regles, v2, v2, v2, None, None)
    assert PN.questions_nba(regles)['t2_reussis']['loi'] == 'empirique'
    d = json.load(open(J, encoding='utf-8'))['site']['fourchettes_80']['deux_points']['couverture_80']
    assert 0.8 <= d <= 0.86
    page = open(os.path.join(R, 'algo/basket.html'), encoding='utf-8').read()
    assert page.count('pJoueur(') == 2 and 'pj != null ? p0 : corrigeSerie' in page
    assert 'j.t || {}' in open(os.path.join(R, 'workers/algo/bankroll.js'), encoding='utf-8').read()


def test_1168_jugement_2_refuse_avant_la_date():
    import datetime as dt
    import etude_tables_joueur_nba as T
    try:
        T.etude_suite(True, aujourdhui=dt.date(2027, 2, 28))
    except SystemExit as e:
        assert '2027-03-01' in str(e)
    else:
        raise AssertionError('aurait dû refuser')
