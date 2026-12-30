"""1211 : audit par tranches du tennis ; 1212 : doubles-doubles NBA et moins de 10 minutes (décision de Lucas) ; 1213 : audit par
tranches du foot ; 1214 : jours à aces selon le profil des serveurs (rien). Rien ne change dans les % du site."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('simulateur', 'basket', 'basket/nba', 'foot'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))


def _lire(*p):
    return json.load(open(os.path.join(R, *p), encoding='utf-8'))


def test_1211_audit_tennis():
    X = _lire('simulateur', 'audit_tranches_tennis.json')
    assert X['paquet'] == 1211 and X['regle'].startswith('RÈGLE') and X['matchs'] > 50000
    for e in X['ecarts_nets']:
        assert e['matchs'] >= 300 and abs(e['ecart_pts']) >= 2 and abs(e['z']) >= 3
        assert e['avant_ecart_pts'] * e['ecart_pts'] > 0 and abs(e['avant_ecart_pts']) >= 1


def test_1212_doubles_decision_lucas():
    import etude_tables_joueur_nba as T
    import etude_doubles_moins_10_min_nba as DM
    X = _lire('basket', 'nba', 'etude_doubles_moins_10_min_nba.json')
    assert X['paquet'] == 1212 and X['regle'].startswith('RÈGLE') and X['retenus'] == []
    assert 'DÉCISION' not in X['regle']                          # la décision reste hors de la règle
    for k, v in X['jugement_1'].items():
        assert v['passe_1'] is bool(T.passe(v)), k
    assert X['decision_lucas']['criteres'] == ['dd', 'td'] and DM.criteres(X) == ['dd', 'td']
    A = DM.actifs()
    assert set(A['g']) == {'dd', 'td'}
    q0 = A['q'][0]
    assert DM.corriger_pct(20.0, 8.0, A, 'dd') == round(100 * (q0 * 0.2 + (1 - q0) * A['g']['dd'][0]), 1)
    assert DM.corriger_pct(20.0, 36.0, A, 'dd') <= 20.0
    src = open(os.path.join(R, 'basket', 'nba', 'previsions_nba.py'), encoding='utf-8').read()
    assert "out['doubles_1212'] = D12" in src and 'DM12.corriger_pct(' in src


def test_1213_audit_foot():
    import audit_tranches_foot as AF
    X = _lire('foot', 'audit_tranches_foot.json')
    assert X['paquet'] == 1213 and X['regle'].startswith('RÈGLE')
    for e in X['ecarts_nets']:
        assert e['matchs'] >= 300 and abs(e['ecart_pts']) >= 2.5 and abs(e['z']) >= 3
    m = AF.mesurer([(0.5, 1), (0.5, 0), (0.6, 1), (0.4, 0)])
    assert m['matchs'] == 4 and m['annonce_pct'] == 50.0 and m['reel_pct'] == 50.0 and m['ecart_pts'] == 0.0
    assert AF.mesurer([]) is None
    assert set(X['tranches']) == {'championnat', 'moment_de_saison', 'promu', 'force_favori', 'lieu_du_favori'}


def test_1214_aces_profil_rien():
    import etude_aces_profil as AP
    X = _lire('simulateur', 'rapport_aces_profil.json')
    assert X['paquet'] == 1214 and X['regle'].startswith('RÈGLE') and X['retenus'] == {}
    for c, v in X['circuits'].items():
        ok = v['gain'] >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1
        assert v['retenu'] is bool(ok), c
        assert len(v['sigma_par_tiers']) == 3 and v['seuils_tiers'][0] <= v['seuils_tiers'][1]
    e = ('2024-01-01', 'ATP', {'f': 0.6, 'a': 0.1}, {'f': 0.5, 'a': 0.2}, None, None, 3)
    assert abs(AP.taux(e) - 0.16) < 1e-12


def test_1215_nuls_serie_a():
    import chaine_foot as CF
    import etude_nuls_foot as NU
    X = _lire('foot', 'etude_nuls_foot.json')
    assert X['paquet'] == 1215 and X['regle'].startswith('RÈGLE') and X['retenus'] == {'I1': 0.12}
    for d, v in X['championnats'].items():
        ok = (v['n'] >= 1000 and v['gain'] >= 0.001 and all(x > 0 for x in v['gain_moities'])
              and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
        assert v['retenue'] is bool(ok), d
        assert v['beta'] in NU.GRILLE
    p = {'1': 0.45, 'N': 0.24, '2': 0.31, 'plus': {2.5: 0.5}, 'btts': 0.5}
    q = NU.appliquer(p, 0.12)
    assert q['N'] > 0.24 and abs(q['1'] + q['N'] + q['2'] - 1) < 1e-12 and abs(q['1'] / q['2'] - 0.45 / 0.31) < 1e-12
    assert q['plus'] == p['plus'] and NU.appliquer(p, 0.0) == p
    R = CF.reglages()
    assert R['I1']['nul_1215'] == 0.12 and all('nul_1215' not in r for d, r in R.items() if d != 'I1')
    assert 'nul_1215' not in NU.tenant('I1')                    # le tenant de l'étude reste sans décalage
    a = CF.recaler(dict(p), R['I1'])
    b = CF.recaler(dict(p), NU.tenant('I1'))
    assert a['N'] > b['N'] and abs(a['1'] + a['N'] + a['2'] - 1) < 1e-9
