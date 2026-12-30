"""1188 : soirée d'adresse (aucun facteur commun) ; 1189 : combinés rejugés (aucun retenu) ; 1190 : correction du calcul
(logistique robuste) et joueurs qui jouent moins de 10 minutes (NBA) ; 1191 : même chose en Europe."""
import json
import os
import sys

import numpy as np

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('basket', 'basket/nba'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))


def test_logistique_robuste_ne_diverge_pas():
    import etude_tables_joueur_nba as T
    rng = np.random.default_rng(3)
    p = rng.uniform(0.05, 0.95, 4000)
    h = (rng.uniform(size=4000) < p).astype(float)
    a, b = T.platt(p, h)
    assert abs(a) < 0.3 and 0.8 < b < 1.2
    p2 = np.where(rng.uniform(size=4000) < 0.5, 1 - 1e-9, 0.6)   # presque saturé : autrefois des coefficients ~1e8
    h2 = (rng.uniform(size=4000) < 0.7).astype(float)
    a2, b2 = T.platt(p2, h2)
    assert abs(a2) <= T.BORNE_COEF and abs(b2) <= T.BORNE_COEF
    assert np.all(np.isfinite(T.recaler(p2, a2, b2)))


def test_aucun_coefficient_diverge_dans_les_etudes():
    def coefs(o, chemin=''):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from coefs(v, chemin + '/' + str(k))
        elif isinstance(o, list):
            for v in o:
                yield from coefs(v, chemin)
        elif isinstance(o, (int, float)) and not isinstance(o, bool) and ('/M/' in chemin or '/recalage/' in chemin):
            yield chemin, o
    for f in ('basket/nba/etude_tables_joueur_nba.json', 'basket/nba/etude_seuils_joueur_nba.json',
              'basket/nba/etude_minutes_dabord_simples_nba.json', 'basket/etude_lois_joueur_europe.json',
              'basket/etude_recalage_souple.json', 'basket/etude_minutes_dabord_europe.json'):
        X = json.load(open(os.path.join(R, f), encoding='utf-8'))
        assert 'correction_calcul' in X and 'règle n\'a pas changé' in X['correction_calcul']
        for ch, v in coefs(X.get('site')):
            assert abs(v) <= 50, (f, ch, v)


def test_1188_soiree_adresse():
    X = json.load(open(os.path.join(R, 'basket/nba/etude_soiree_adresse_nba.json'), encoding='utf-8'))
    assert X['paquet'] == 1188 and X['regle'].startswith('RÈGLE') and X['tau'] == 0.0 and X['branches'] == []


def test_1189_combines():
    X = json.load(open(os.path.join(R, 'basket/nba/etude_combines_joueur_nba.json'), encoding='utf-8'))
    assert X['paquet'] == 1189 and X['retenus'] == [] and len(X['types']) == 8
    assert not any(v['retenu'] for v in X['types'].values())


def test_1190_verdict_et_regle():
    import etude_joueur_moins_10_min_nba as M
    X = json.load(open(M.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1190 and X['regle'].startswith('RÈGLE')
    import etude_tables_joueur_nba as T
    for k, v in X['jugement_1'].items():
        assert v['passe_1'] is T.passe(v), k
    assert X['retenus'] == ['deux_points', 't3_reussis', 'rebonds']
    q = X['site']['q']
    assert len(q) == 5 and all(a <= b for a, b in zip(q, q[1:])) and q[0] < 0.7 < q[-1]
    assert X['decision_lucas']['criteres'] == ['points', 'passes', 'pts_reb_pas', 'pts_reb', 'pts_pas', 'reb_pas']   # exceptions de Lucas
    A = M.actifs()
    assert set(A['g']) == {'t2_reussis', 't3_reussis', 'rebonds', 'points', 'passes', 'pts_reb_pas', 'pts_reb', 'pts_pas', 'reb_pas'}


def test_1190_corriger():
    import etude_joueur_moins_10_min_nba as M
    t = M.corriger([0.95, 0.8, 0.5, 0.2], [0.4, 0.1], 0.9)
    assert t == sorted(t, reverse=True) and t[0] == round(0.9 * 0.95 + 0.1 * 0.4, 4) and t[3] == round(0.9 * 0.2, 4)


def test_1190_branche_sur_le_site():
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    r = PN.regles_nba()
    assert 'moins_10_1190' in r
    v2 = np.zeros(len(W.IX))
    for k, x in dict(minutes=14, t3_tentes=3, tirs_tentes=6, tirs_reussis=3, t3_reussis=1.1, rebonds=3.5, passes=1.5,
                     points=7.0, lf_tentes=1.2, lf_reussis=0.9).items():
        v2[W.IX[k]] = x
    ad = {'deux_points': 0.52, 't3_reussis': 0.36, 'lf_reussis': 0.78}
    d = (v2, v2, v2, None, ad)
    sans = dict(r, moins_10_1190={})
    _, e0 = PN.joueur_s_extras(sans, d)
    _, e1 = PN.joueur_s_extras(r, d)
    assert e1['t']['rebonds'][3] < e0['t']['rebonds'][3] and e1['t']['points'][6] < e0['t']['points'][6]
    assert all(a >= b for a, b in zip(e1['t']['rebonds'], e1['t']['rebonds'][1:]))


def test_1191_europe():
    import etude_joueur_moins_10_min_europe as ME
    X = json.load(open(ME.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1191 and X['regle'].startswith('RÈGLE')
    assert X['retenus'] == {'E': ['points', 'rebonds', 't3_reussis', 't2_reussis'], 'U': ['points', 't3_reussis']}
    A = ME.actifs()
    t = {'points': [0.99, 0.9, 0.6, 0.3], 'passes': [0.8, 0.5]}
    ME.corriger_joueur(A['U'], 8.0, t)
    assert t['passes'] == [0.8, 0.5] and t['points'][2] < 0.6
    src = open(os.path.join(R, 'basket', 'previsions.py'), encoding='utf-8').read()
    assert 'MM91.corriger_joueur(' in src and "'_v2min'" in src
