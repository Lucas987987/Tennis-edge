"""1222 : ρ fixe du foot (Serie A, Liga) ; 1223 : matchs rapprochés (rien) ; 1224 : audit aces / doubles fautes tennis ;
1225 : NBA deuxième soir de back-to-back (rien) ; 1226 : Europe, coéquipiers incertains (rien) ; 1227 : surveillance par
tranches."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('simulateur', 'foot', 'basket', 'basket/nba', 'scripts'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))


def _lire(*p):
    return json.load(open(os.path.join(R, *p), encoding='utf-8'))


def test_1222_rho_fixe():
    import chaine_foot as CF
    import etude_rho_foot as RH
    X = _lire('foot', 'etude_rho_foot.json')
    assert X['paquet'] == 1222 and X['regle'].startswith('RÈGLE') and X['retenus'] == {'I1': -0.07, 'SP1': -0.03}
    for d, v in X['championnats'].items():
        ok = (v['n'] >= 1000 and v['gain'] >= 0.001 and all(g > 0 for g in v['gain_moities'])
              and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
        assert v['retenue'] is bool(ok) and v['rho'] in RH.GRILLE, d
    Rg = CF.reglages()
    assert Rg['I1']['rho_1222'] == -0.07 and Rg['SP1']['rho_1222'] == -0.03 and 'rho_1222' not in Rg['F1']
    assert CF.rho_de({'rho': 0.05}, Rg['I1']) == -0.07 and CF.rho_de({'rho': 0.05}, Rg['F1']) == 0.05
    assert 'rho_1222' not in RH.tenant('I1')


def test_1223_repos_rien():
    import datetime as dt
    import etude_repos_foot as RP
    X = _lire('foot', 'etude_repos_foot.json')
    assert X['paquet'] == 1223 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and RP.actifs() == {}
    for d, v in X['championnats'].items():
        assert v['jugeable'] is (v['n_concernes'] >= 100), d
    assert RP.concerne((3, 7)) and RP.concerne((6, 2)) and not RP.concerne((3, 3)) and not RP.concerne((None, 2))
    import collecte_foot as CO
    import modele_foot as MO
    ch = MO.Championnat(CO.charger('E1'))
    Rp = RP.repos(ch)
    k = next(k for k in sorted(Rp, key=lambda k: ch.j[k]) if ch.saison[k] == '2425' and Rp[k][0] and Rp[k][1])
    jour = dt.date.fromordinal(int(ch.j[k]))
    assert RP.repos_match(ch, '2425', jour, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]) == Rp[k]   # production = rejeu


def test_1224_audit_aces_df():
    import audit_aces_df_tennis as AD
    X = _lire('simulateur', 'audit_aces_df_tennis.json')
    assert X['paquet'] == 1224 and X['regle'].startswith('RÈGLE') and X['lignes'] > 5000
    for e in X['ecarts_nets']:
        assert e['lignes'] >= 300 and abs(e['ecart_relatif_pct']) >= 10 and abs(e['z']) >= 3
    m = AD.mesurer([{'uid': 'a', 'a': 2.0, 'r': 3.0}, {'uid': 'a', 'a': 2.0, 'r': 1.0}, {'uid': 'b', 'a': 4.0, 'r': 4.0}])
    assert m['lignes'] == 3 and m['annonce'] == 2.667 and m['ecart_relatif_pct'] == 0.0


def test_1225_veille_rien():
    X = _lire('basket', 'nba', 'etude_veille_joueurs_nba.json')
    assert X['paquet'] == 1225 and X['regle'].startswith('RÈGLE') and X['retenus'] == []
    import etude_tables_joueur_nba as T
    for k, v in X['jugement_1'].items():
        assert v['passe_1'] is bool(v['n'] >= 1000 and T.passe(v)), k
    src = open(os.path.join(R, 'basket', 'nba', 'previsions_nba.py'), encoding='utf-8').read()
    assert 'etude_veille_joueurs_nba' not in src


def test_1226_incertains_europe_rien():
    import etude_coequipiers_incertains_europe as CI
    X = _lire('basket', 'etude_coequipiers_incertains_europe.json')
    assert X['paquet'] == 1226 and X['regle'].startswith('RÈGLE')
    assert all(not v for v in X['retenus'].values()) and CI.actifs() == {}
    import etude_tables_joueur_nba as T
    for c, Rc in X['jugement_1'].items():
        for k, v in Rc.items():
            assert v['passe_1'] is bool(T.passe(v) and v['n'] >= 1000), (c, k)
    M = [{'comp': 'E', 'saison': '2025', 'dom': 'A', 'ext': 'B', 'joueurs': {'A': [('p1', [30.0], 'x'), ('p2', [25.0], 'y')], 'B': []}},
         {'comp': 'E', 'saison': '2025', 'dom': 'A', 'ext': 'B', 'joueurs': {'A': [('p1', [30.0], 'x')], 'B': []}},
         {'comp': 'E', 'saison': '2025', 'dom': 'A', 'ext': 'B', 'joueurs': {'A': [('p1', [30.0], 'x')], 'B': []}},
         {'comp': 'E', 'saison': '2025', 'dom': 'A', 'ext': 'B', 'joueurs': {'A': [('p1', [30.0], 'x')], 'B': []}}]
    MP = CI.minutes_perdues(M)
    assert MP[(0, 'A')] == 0.0 and MP[(2, 'A')] == 0.0 and MP[(3, 'A')] == 25.0    # p2 absent des 2 derniers


def test_1227_surveillance(tmp_path, monkeypatch):
    import surveillance_tranches as ST
    assert ST.saison_foot(__import__('datetime').date(2026, 12, 31)) == '2627'
    assert ST.saison_foot(__import__('datetime').date(2027, 3, 1)) == '2627'
    assert ST.alerte_pct({'matchs': 150, 'ecart_pts': 4.0, 'z': 3.0}) and not ST.alerte_pct({'matchs': 149, 'ecart_pts': 9, 'z': 9})
    txt = ST.resume({'date': '2027-01-04', 'alertes': [{'sport': 'foot', 'championnat': 'I1', 'question': 'nul', 'tranche': 'tout',
                                                       'valeur': 'tout', 'ecart_pts': 4.5, 'z': 3.1, 'matchs': 160}]})
    assert 'I1 nul' in txt and '+4.5 pts' in txt
    monkeypatch.delenv('TELEGRAM_TOKEN', raising=False)
    assert ST.telegram('x') is False
    wf = open(os.path.join(R, '.github', 'workflows', 'surveillance_tranches.yml'), encoding='utf-8').read()
    assert 'scripts/surveillance_tranches.py --telegram' in wf and 'contents: read' in wf


def test_1228_recalage_aces_df_decision_lucas():
    import match_simule as MS
    import recalage_aces_df_1228 as RA
    assert 'DÉCISION DE LUCAS' in RA.__doc__ and 'JUGEMENT 2' in RA.__doc__
    # 1231 : le recalage Challenger terre est retiré (sols mal étiquetés) ; seul reste ATP doubles fautes
    assert RA.facteurs('CH', 'Clay') == {} and RA.facteurs('CH', 'Hard') == {}
    assert RA.facteurs('ATP', 'Grass') == {'df': 0.73} and RA.facteurs('WTA', 'Clay') == {}
    assert RA.facteurs('ATP', 'Clay', A={}) == {}
    for v in RA.RECALAGES.values():                              # facteur = réel / annoncé ÷ κ déjà en place
        a = v['audit']
        assert abs(v['facteur'] - a['reel'] / a['annonce'] / a['kappa_deja']) < 0.006
    c = {'f': 0.6, 'a': 0.08, 'w1': 0.72, 'd': 0.04, 'w2j': 0.52}
    r0 = MS.simuler(dict(c), dict(c), 0.55, 2, 3000, 0.15, cle='t1228', reglages=None, circuit='CH')
    r1 = MS.simuler(dict(c), dict(c), 0.55, 2, 3000, 0.15, cle='t1228', reglages={'recal_1228': {'aces': 1.10, 'df': 0.73}},
                    circuit='CH')
    assert r1['feuille'][0]['aces']['moy'] > r0['feuille'][0]['aces']['moy']
    assert r1['feuille'][0]['doubles_fautes']['moy'] < r0['feuille'][0]['doubles_fautes']['moy']
    assert abs(r1['victoire_A'] - r0['victoire_A']) < 0.03
    d = MS.ajuster_df(dict(c), 0.73)                             # le % de points gagnés en 2e balle ne bouge pas
    assert abs((1 - d['d']) * d['w2j'] - (1 - c['d']) * c['w2j']) < 1e-12
    src = open(os.path.join(R, 'simulateur', 'pronostics_du_jour.py'), encoding='utf-8').read()
    assert 'RA28.facteurs(c, s)' in src


def test_1229_niveau_buts_rien():
    import etude_niveau_buts_saison_foot as NB
    X = _lire('foot', 'etude_niveau_buts_saison_foot.json')
    assert X['paquet'] == 1229 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and NB.actifs() == {}
    for d, v in X['championnats'].items():
        ok = (v['n'] >= 1000 and v['gain'] >= 0.001 and all(g > 0 for g in v['gain_moities'])
              and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
        assert v['retenue'] is bool(ok) and v['k'] in NB.GRILLE, d
    assert NB.facteur(110, 100, 100) == 1.05


def test_1230_audit_jeux():
    import audit_jeux_tennis as AJ
    X = _lire('simulateur', 'audit_jeux_tennis.json')
    assert X['paquet'] == 1230 and X['regle'].startswith('RÈGLE') and X['matchs'] > 1000
    for e in X['ecarts_nets']:
        assert e['matchs'] >= 300 and abs(e['ecart']) >= 0.5 and abs(e['z']) >= 3
    m = AJ.mesurer([{'a': 22.0, 'r': 23.0}, {'a': 22.0, 'r': 21.0}, {'a': 24.0, 'r': 25.0}])
    assert m['matchs'] == 3 and m['ecart'] == 0.33 and m['annonce'] == 22.67


def test_1231_sols_tennisapi_d_abord():
    import pronostics_du_jour as PD
    import recalage_aces_df_1228 as RA
    t = {'charlottesville': 'Clay', 'florence': 'Hard', 'vienna': 'Clay'}
    assert PD.surface_du_match({'tournoi': 'ATP Challenger Charlottesville', 'surface_secours': 'Hardcourt indoor'}, t) == 'Hard'
    assert PD.surface_du_match({'tournoi': 'ATP Challenger Florence', 'surface_secours': 'Red clay'}, t) == 'Clay'
    assert PD.surface_du_match({'tournoi': 'ATP Challenger Florence'}, t) == 'Hard'            # sans TennisApi : le vote
    assert PD.surface_du_match({'tournoi': 'ATP Vienna', 'surface_secours': 'Red clay'}, t) == 'Hard'   # sol imposé d'abord
    assert PD.surface_du_match({'tournoi': 'Inconnu', 'surface_secours': '???'}, {}) == 'Hard'  # repli d'avant (321)
    assert PD.surface_du_match({'tournoi': 'Inconnu'}, {}) is None
    assert PD.sol_annonce('Grass') == 'Grass' and PD.sol_annonce('') is None and PD.sol_annonce('???') is None
    assert 'CH_terre_aces' not in RA.RECALAGES and RA.facteurs('CH', 'Clay') == {} and RA.facteurs('ATP', 'Hard') == {'df': 0.73}
    assert 'RETIRÉ' in RA.__doc__


def test_1231_surveillance_sols():
    import surveillance_tranches as ST
    txt = ST.resume({'date': '2027-01-04', 'alertes': [{'sport': 'tennis', 'question': 'sol', 'tranche': 'tournoi',
                                                       'valeur': 'ATP Challenger X', 'lignes': 6, 'algo': 'Clay',
                                                       'tennisapi': 'Hard', 'ecart_relatif_pct': 0.0, 'z': 0.0}]})
    assert 'algo Clay, TennisApi Hard (6 matchs)' in txt


def test_1232_arbitres_rien():
    import etude_arbitres_foot as AR
    X = _lire('foot', 'etude_arbitres_foot.json')
    assert X['paquet'] == 1232 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and AR.actifs() == {}
    for d, v in X['championnats'].items():
        for p in 'BD':
            x = v[p]
            ok = (x['n'] >= 1000 and x['gain'] >= 0.001 and all(g > 0 for g in x['gain_moities'])
                  and x['ece_1n2_piste'] <= x['ece_1n2_production'] + 0.005)
            assert x['retenue'] is bool(ok) and x['k'] in AR.GRILLE, (d, p)
    assert AR.facteurs('B', 10, (30.0, 20.0, 8, 0.0, 0.0)) == (40 / 30, 40 / 30)
    fl, fm = AR.facteurs('D', 10, (0.0, 0.0, 10, 4.0, -4.0))      # h = 8 / 40 = 0,2
    assert abs(fl - __import__('math').exp(0.2)) < 1e-12 and abs(fl * fm - 1) < 1e-12
    assert AR.facteurs('B', 10, None) == (1.0, 1.0)


def test_1233_heure_premier_league():
    import chaine_foot as CF
    import etude_heure_foot as HE
    X = _lire('foot', 'etude_heure_foot.json')
    assert X['paquet'] == 1233 and X['regle'].startswith('RÈGLE')
    assert X['retenus'] == {'E0': {'midi': -0.02, 'apres_midi': 0.02, 'soir': -0.06}}
    for d, v in X['championnats'].items():
        ok = (any(v['kappa'].values()) and v['n'] >= 1000 and v['gain'] >= 0.001 and all(g > 0 for g in v['gain_moities'])
              and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
        assert v['retenue'] is bool(ok), d
    assert HE.classe('12:30') == 'midi' and HE.classe('15:00') == 'apres_midi' and HE.classe('20:00') == 'soir'
    assert HE.classe('') is None and HE.classe(None) is None
    Rg = CF.reglages()
    assert Rg['E0']['heure_1233']['soir'] == -0.06 and 'heure_1233' not in Rg['E1'] and 'heure_1233' not in HE.tenant('E0')
    src = open(os.path.join(R, 'foot', 'previsions_foot.py'), encoding='utf-8').read()
    assert 'heure=heure' in src
