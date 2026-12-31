"""1216 : audit du % de production du tennis (hors échantillon) ; 1217 : étirer le % final (rien) ; 1218 : audit des
pronostics foot publiés hors 1N2 ; 1219 : buts attendus du foot (Bundesliga, Ligue 2, Championship)."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('simulateur', 'foot'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))


def _lire(*p):
    return json.load(open(os.path.join(R, *p), encoding='utf-8'))


def test_1216_audit_production_tennis():
    import audit_production_tennis as AP
    X = _lire('simulateur', 'audit_production_tennis.json')
    assert X['paquet'] == 1216 and X['regle'].startswith('RÈGLE') and X['matchs'] > 5000
    for e in X['ecarts_nets']:
        assert e['matchs'] >= 300 and abs(e['ecart_pts']) >= 3 and abs(e['z']) >= 3
    m = AP.mesurer([(0.6, 1), (0.6, 0), (0.8, 1)])
    assert m['matchs'] == 3 and m['annonce_pct'] == 66.67 and m['reel_pct'] == 66.67
    f = {'surface': 'Red clay', 'tour': 'Round of 16', 'categorie': 'Challenger', 'debut': '1796128200'}
    T = AP.tranches({'p_algo': 0.3, 'p_sim': 0.35, 'p_elo': 0.2, 'jour': '2026-12-01', 't': 0, 'circuit': 'CH'}, f)
    assert T['circuit_surface'] == 'CH_terre' and T['tour'] == '8es_quarts' and T['force_favori'] == 'CH_70-80'
    assert T['moment'] == 'nov_dec' and T['desaccord'] == '10_et_plus'


def test_1217_etirement_rien():
    import etude_etirement_final as EF
    X = _lire('simulateur', 'rapport_etirement_final.json')
    assert X['paquet'] == 1217 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and EF.actifs() == {}
    for c, v in X['circuits'].items():
        ok = v['n'] >= 500 and v['gain'] >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1
        assert v['retenu'] is bool(ok) and v['alpha'] in EF.GRILLE, c
    assert abs(EF.etirer(0.5, 1.3) - 0.5) < 1e-12 and EF.etirer(0.7, 1.2) > 0.7 and abs(EF.etirer(0.7, 1.0) - 0.7) < 1e-9
    assert EF.pire_tranche([(0.75, 1)] * 30 + [(0.75, 0)] * 10) == 0.0


def test_1218_audit_publies_foot():
    import audit_pronostics_publies_foot as AF
    X = _lire('foot', 'audit_pronostics_publies_foot.json')
    assert X['paquet'] == 1218 and X['regle'].startswith('RÈGLE')
    for e in X['ecarts_nets']:
        assert e['matchs'] >= 300 and abs(e['ecart_pts']) >= 3 and abs(e['z']) >= 3
        assert all(m * e['ecart_pts'] > 0 for m in e['moities_pts'])
    l = {'p': {'btts': 0.55, 'plus': {1.5: 0.8, 3.5: 0.3}}, 'btts': True, 'tot': 3}
    assert AF.oui(l, 'btts') == (0.55, 1) and AF.oui(l, 'plus1.5') == (0.8, 1) and AF.oui(l, 'plus3.5') == (0.3, 0)


def test_1219_buts_foot():
    import chaine_foot as CF
    import etude_buts_foot as BU
    X = _lire('foot', 'etude_buts_foot.json')
    assert X['paquet'] == 1219 and X['regle'].startswith('RÈGLE')
    assert X['retenus'] == {'D1': {'F': 0.04}, 'F2': {'F': 0.04}, 'E1': {'B': 0.4}}
    for d, v in X['championnats'].items():
        for p in 'FB':
            x = v[p]
            ok = (x['n'] >= 1000 and x['gain'] >= 0.001 and all(g > 0 for g in x['gain_moities'])
                  and x['ece_1n2_piste'] <= x['ece_1n2_production'] + 0.005)
            assert x['retenue'] is bool(ok), (d, p)
            assert x['parametre'] in BU.GRILLES[p]
    assert BU.ajuster_buts(1.4, 1.1, 4, {'F': 0.04}) == (1.4 * __import__('math').exp(0.04), 1.1 * __import__('math').exp(0.04))
    assert BU.ajuster_buts(1.4, 1.1, 10, {'F': 0.04}) == (1.4, 1.1)
    lam, mu = BU.ajuster_buts(1.2, 0.8, 10, {'B': 0.4})                # T = 2,0 → 2,24
    assert abs(lam + mu - 2.24) < 1e-12 and abs(lam / mu - 1.5) < 1e-12
    assert BU.ajuster_buts(1.6, 1.2, 10, {'B': 0.4}) == (1.6, 1.2)      # T ≥ 2,6 : rien
    R = CF.reglages()
    assert R['D1']['buts_1219'] == {'F': 0.04} and R['E1']['buts_1219'] == {'B': 0.4}
    assert 'buts_1219' not in R['F1'] and 'buts_1219' not in BU.tenant('D1')
    src = open(os.path.join(R_ := os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'foot', 'previsions_foot.py'),
               encoding='utf-8').read()
    assert 'mois=int(str(date)[5:7])' in src and R_


def test_1220_fin_de_saison_foot():
    import datetime as dt
    import chaine_foot as CF
    import etude_fin_saison_foot as FS
    X = _lire('foot', 'etude_fin_saison_foot.json')
    assert X['paquet'] == 1220 and X['regle'].startswith('RÈGLE') and X['retenus'] == {'F2': {'E': 0.3}}
    for d, v in X['championnats'].items():
        for p in 'NE':
            x = v[p]
            ok = (x['n'] >= 1000 and x['gain'] >= 0.001 and all(g > 0 for g in x['gain_moities'])
                  and x['ece_1n2_piste'] <= x['ece_1n2_production'] + 0.005)
            assert x['retenue'] is bool(ok), (d, p)
            assert x['parametre'] in FS.GRILLES[p]
    # classement : 11 équipes, 2 (n − 1) = 20 matchs ; A a 40 points après 15 matchs (R = 5) : bas (4e en partant du bas)
    # 10 points, 6e 60 points → 40 − 10 > 15 et 40 + 15 < 60 : sans enjeu ; les autres jouent encore quelque chose
    pts = {'A': 40, 'B': 70, 'C': 68, 'D': 66, 'E': 64, 'F': 62, 'K': 60, 'G': 10, 'H': 9, 'I': 8, 'J': 7}
    joues = {e: 15 for e in pts}
    assert FS.sans_enjeu(pts, pts, joues) == {'A'}
    assert FS.facteurs('E', 0.3, (True, False)) == (__import__('math').exp(-0.3), __import__('math').exp(0.3))
    assert FS.facteurs('E', 0.3, (True, True)) == (1.0, 1.0) and FS.facteurs('E', 0.3, None) == (1.0, 1.0)
    R = CF.reglages()
    assert FS.actifs() == {} and all('fin_1220' not in r for r in R.values())          # remplacée par 1221
    assert FS.actifs(FS.SORTIE) == {'F2': {'E': 0.3}}                                  # le verdict de 1220 reste lisible
    import collecte_foot as CO
    import modele_foot as MO
    ch = MO.Championnat(CO.charger('F2'))
    assert FS.enjeu_match(ch, '2526', dt.date(2025, 12, 1), 'x', 'y') is None
    E = FS.enjeux(ch)
    k = next(k for k in sorted(E) if ch.saison[k] == '2425' and any(E[k]))
    jour = dt.date.fromordinal(int(ch.j[k]))
    assert FS.enjeu_match(ch, '2425', jour, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]) == E[k]   # production = rejeu


def test_1221_enjeux_foot():
    import chaine_foot as CF
    import etude_enjeux_foot as EN
    X = _lire('foot', 'etude_enjeux_foot.json')
    assert X['paquet'] == 1221 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and EN.actifs() == {}
    for d, v in X['championnats'].items():
        assert v['parametre'] in EN.GRILLE
        assert v['jugeable'] is (v['n_concernes'] >= 80), d
        if v['jugeable']:
            ok = (v['parametre'] != 0 and v['gain_concernes'] >= 0.01 and v['z'] > 2 and all(g > 0 for g in v['gain_moities'])
                  and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
            assert v['retenue'] is bool(ok), d
    assert X['championnats']['F2']['jugeable'] is False
    pts = {'A': 40, 'B': 70, 'C': 68, 'D': 66, 'E': 64, 'F': 62, 'K': 60, 'G': 10, 'H': 9, 'I': 8, 'J': 7}
    joues = {e: 15 for e in pts}                                  # R = 5 : 40 − 10 > 5 et 40 + 5 < 60
    assert EN.sans_enjeu(pts, pts, joues) == {'A'}
    joues = {e: 0 for e in pts}                                   # R = 20 : personne n'est fixé
    assert EN.sans_enjeu(pts, pts, joues) == set()
    assert EN.facteurs(0.2, (False, True)) == (__import__('math').exp(0.2), __import__('math').exp(-0.2))
    assert all('enjeux_1221' not in r for r in CF.reglages().values())
