"""1199 : « jours à aces » au tennis (facteur commun aux deux serveurs) — verdict, branchement dans la simulation (la
victoire et le score ne bougent pas), tenant gardé pour le jugement 2."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))

C = {'f': 0.62, 'a': 0.12, 'w1': 0.72, 'd': 0.06, 'w2j': 0.52, 'ra': 0, 'r1': 0, 'r2j': 0}
C2 = dict(C, a=0.08, w1=0.68)


def test_1199_verdict_suit_la_regle():
    import etude_aces_jour as A
    X = json.load(open(A.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1199 and X['regle'].startswith('RÈGLE')
    for c, v in X['circuits'].items():
        ok = (v['matchs_jugement'] >= A.MIN_JUGE and v['gain'] >= 0.002 and v['z'] > 2
              and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1)
        assert v['retenu'] is ok, c
        assert (c in X['retenus']) is ok
    assert set(X['retenus']) == {'WTA', 'CH'}


def test_outils_de_l_etude():
    import numpy as np
    import etude_aces_jour as A
    assert abs(A.points_jeu(0.5) - 6.75) < 1e-9
    q = A.queue_poisson([3.0])[0]
    assert abs(q[0] - (1 - np.exp(-3))) < 1e-9 and all(a >= b for a, b in zip(q, q[1:]))
    W, L = np.array([0.3, 0.7]), np.array([4.0, 9.0])
    p = A.probas(W, L, 1.0, 0.0)
    assert abs(p[0] - (0.3 * (1 - np.exp(-4)) + 0.7 * (1 - np.exp(-9)))) < 1e-9
    w, l = A.compresser(W, L)
    assert np.allclose(A.probas(w, l, 1.1, 0.2), A.probas(W, L, 1.1, 0.2))


def test_simulation_victoire_inchangee_tenant_garde():
    import match_simule as MS
    r0 = MS.simuler(C, C2, 0.6, 2, 1500, 0.15, cle='t1199')
    r1 = MS.simuler(C, C2, 0.6, 2, 1500, 0.15, cle='t1199', reglages={'aces_jour': {'kappa': 1.05, 'sigma': 0.3}})
    assert r0['victoire_A'] == r1['victoire_A'] and r0['sets'] == r1['sets'] and r0['scores'] == r1['scores']
    assert r1['plus_de_sans_aces_jour'] == r0['plus_de']['aces'][2]
    assert r1['feuille'][0]['aces']['moy'] > r0['feuille'][0]['aces']['moy']
    assert 'plus_de_sans_aces_jour' not in r0


def test_reglages_du_site_lisent_les_circuits_retenus():
    import pronostics_du_jour as PJ
    import match_simule as MS
    reg = PJ.charger_reglages(R)
    X = json.load(open(os.path.join(R, 'simulateur', 'rapport_aces_jour.json'), encoding='utf-8'))
    for c, v in X['retenus'].items():
        assert MS.reglages_du_circuit(reg, c)['aces_jour'] == {'kappa': v['kappa'], 'sigma': v['sigma_f']}
    assert 'aces_jour' not in (MS.reglages_du_circuit(reg, 'ATP') or {})
