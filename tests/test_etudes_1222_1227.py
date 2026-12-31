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
