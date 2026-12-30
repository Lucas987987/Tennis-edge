"""1202 : jours à doubles fautes (ATP, WTA) ; 1203 : audit par tranches NBA ; 1204 : joueurs incertains (rien) ; 1205 :
moment de la saison (rien)."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('simulateur', 'basket', 'basket/nba'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))

C = {'f': 0.62, 'a': 0.12, 'w1': 0.72, 'd': 0.06, 'w2j': 0.52, 'ra': 0, 'r1': 0, 'r2j': 0}
C2 = dict(C, a=0.08, w1=0.68, d=0.08)


def test_1202_verdict_suit_la_regle():
    import etude_doubles_fautes_jour as DF
    X = json.load(open(DF.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1202 and X['regle'].startswith('RÈGLE')
    assert ('RÈGLE' + DF.__doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip()) == X['regle']
    for c, v in X['circuits'].items():
        ok = (v['matchs_jugement'] >= DF.MIN_JUGE and v['gain'] >= 0.002 and v['z'] > 2
              and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1)
        assert v['retenu'] is ok and (c in X['retenus']) is ok, c
    assert set(X['retenus']) == {'ATP', 'WTA'}


def test_1202_compensation_garde_le_service():
    import match_simule as MS
    for fd in (0.6, 1.0, 1.4, 3.0):
        c = MS.ajuster_df(C, fd)
        assert abs(MS.p_service(c) - MS.p_service(C)) < 1e-12 and c['d0'] == C['d'] and c['w2j'] <= 1.0


def test_1202_simulation_tenant_garde():
    import match_simule as MS
    r0 = MS.simuler(C, C2, 0.6, 2, 1500, 0.15, cle='t1202')
    r1 = MS.simuler(C, C2, 0.6, 2, 1500, 0.15, cle='t1202', reglages={'df_jour': {'kappa': 0.95, 'sigma': 0.25}})
    assert 'plus_de_sans_df_jour' in r1 and 'plus_de_sans_df_jour' not in r0
    assert abs(r1['victoire_A'] - r0['victoire_A']) < 0.06


def test_1202_reglages_du_site():
    import pronostics_du_jour as PJ
    import match_simule as MS
    reg = PJ.charger_reglages(R)
    X = json.load(open(os.path.join(R, 'simulateur', 'rapport_doubles_fautes_jour.json'), encoding='utf-8'))
    for c, v in X['retenus'].items():
        assert MS.reglages_du_circuit(reg, c)['df_jour'] == {'kappa': v['kappa'], 'sigma': v['sigma_f']}
    assert 'df_jour' not in (MS.reglages_du_circuit(reg, 'CH') or {})
    assert 'aces_jour' in MS.reglages_du_circuit(reg, 'WTA')          # 1199 et 1202 ensemble en WTA


def test_1203_audit():
    X = json.load(open(os.path.join(R, 'basket', 'nba', 'audit_tranches_nba.json'), encoding='utf-8'))
    assert X['paquet'] == 1203 and X['regle'].startswith('RÈGLE')
    for e in X['ecarts_nets']:
        assert e['questions'] >= 2000 and abs(e['ecart_pts']) >= 1.5 and abs(e['z']) >= 3


def test_1204_1205_verdicts():
    import etude_tables_joueur_nba as T
    for f, paq in (('etude_statut_rapport_nba.json', 1204), ('etude_moment_saison_nba.json', 1205)):
        X = json.load(open(os.path.join(R, 'basket', 'nba', f), encoding='utf-8'))
        assert X['paquet'] == paq and X['regle'].startswith('RÈGLE') and X['retenus'] == []
        for k, v in X['jugement_1'].items():
            assert v['passe_1'] is bool((v['n'] >= 1000 if paq == 1204 else True) and T.passe(v)), (paq, k)
    import etude_moment_saison_nba as MSN
    assert MSN.actifs() == {} and MSN.phase_du_mois(11) == 0 and MSN.phase_du_mois(3) == 2 and MSN.phase_du_mois(6) == -1


def test_1206_nouveaux_dans_l_equipe():
    import numpy as np
    import etude_nouveaux_equipe_nba as NE
    import etude_tables_joueur_nba as T
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    X = json.load(open(NE.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1206 and X['regle'].startswith('RÈGLE')
    for k, v in X['jugement_1'].items():
        assert v['passe_1'] is bool(v['n'] >= 1000 and T.passe(v)), k
    assert X['retenus'] == ['rebonds', 'pts_reb_pas', 'reb_pas'] and set(NE.actifs()) == set(X['retenus'])
    r = PN.regles_nba()
    v2 = np.zeros(len(W.IX))
    for k, x in dict(minutes=24, t3_tentes=3, tirs_tentes=9, tirs_reussis=4, t3_reussis=1.1, rebonds=6, passes=2.5,
                     points=11.0, lf_tentes=2, lf_reussis=1.5).items():
        v2[W.IX[k]] = x
    ad = {'deux_points': 0.52, 't3_reussis': 0.36, 'lf_reussis': 0.78}
    _, a = PN.joueur_s_extras(r, (v2, v2, v2, None, ad))
    _, b = PN.joueur_s_extras(r, (v2, v2, v2, None, ad), nouveau=True)
    assert b['t']['rebonds'][5] > a['t']['rebonds'][5] and a['t']['points'] == b['t']['points']
    assert all(y <= x for x, y in zip(b['t']['reb_pas'], b['t']['reb_pas'][1:]))


def test_1208_1209_1210():
    import numpy as np
    import etude_tables_joueur_nba as T
    X = json.load(open(os.path.join(R, 'basket', 'nba', 'etude_coequipiers_absents_nba.json'), encoding='utf-8'))
    assert X['paquet'] == 1208 and X['retenus'] == []
    for k, v in X['jugement_1'].items():
        assert v['passe_1'] is bool(T.passe(v)), k
    A9 = json.load(open(os.path.join(R, 'basket', 'audit_tranches_europe.json'), encoding='utf-8'))
    assert A9['paquet'] == 1209 and all(e['questions'] >= 1500 and abs(e['ecart_pts']) >= 1.5 and abs(e['z']) >= 3
                                        for e in A9['ecarts_nets'])
    import etude_tranches_minutes_europe as TM
    X = json.load(open(TM.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1210 and X['regle'].startswith('RÈGLE') and X['retenus'] == {'E': ['passes'], 'U': []}
    for c, Rc in X['jugement_1'].items():
        for k, v in Rc.items():
            assert v['passe_1'] is bool(v['n'] >= 1000 and T.passe(v)), (c, k)
    A = TM.actifs()
    t = {'passes': [0.9, 0.6, 0.3, 0.1], 'points': [0.9, 0.5]}
    TM.corriger_joueur(A['E'], 8.0, t)                           # petit temps de jeu : passes revues à la baisse
    assert t['passes'][1] < 0.6 and t['points'] == [0.9, 0.5] and all(b <= a for a, b in zip(t['passes'], t['passes'][1:]))
    src = open(os.path.join(R, 'basket', 'previsions.py'), encoding='utf-8').read()
    assert 'TM10.corriger_joueur(' in src
    assert np is not None
