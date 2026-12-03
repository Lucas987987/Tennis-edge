"""674 : pistes d'amélioration et pression V2 refaites circuit par circuit — chaque circuit appris et jugé seul, base =
Elo de production + signaux de calendrier en place, aucune décision mélangée."""
import datetime as dt
import json
import os
import sys

import numpy as np

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_pistes_par_circuit as EP  # noqa: E402

SCRIPT = os.path.join(R, 'simulateur', 'etude_pistes_par_circuit.py')
RAPPORT = os.path.join(R, 'simulateur', 'rapport_pistes_par_circuit.json')


def _lignes(n, effet, graine, circuit='ATP'):
    """Lignes artificielles : la variable 'bon' porte un effet réel, 'bruit' aucun."""
    rnd = np.random.default_rng(graine)
    L = []
    for i in range(n):
        z, bon, bruit = rnd.normal(0, 1), rnd.normal(0, 1), rnd.normal(0, 1)
        y = int(rnd.random() < 1 / (1 + np.exp(-(z + effet * bon))))
        d = dt.date(2018, 1, 1) + dt.timedelta(days=int(i * 3100 / n))
        L.append({'c': circuit, 'd': d, 'sem': f'{d.isocalendar()[0]}-S{d.isocalendar()[1]:02d}', 'y': y, 'z': z,
                  'sim': rnd.normal(0, 1), 'x': {'bon': bon, 'bruit': bruit}})
    return L


def test_regle_ecrite_avant_tout_calcul():
    s = open(SCRIPT, encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s and 'CHAQUE CIRCUIT SEUL' in s
    assert (EP.MIN_JUGES, EP.MARGE, EP.ERREURS_TYPES) == (1000, 0.001, 2.0)
    assert EP.CIRCUITS == ('ATP', 'WTA', 'CH') and EP.PAQUET == 674
    assert (EP.DEBUT, EP.COUPURE, EP.FIN) == (dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1))
    for mot in ('marché', 'Pinnacle', 'import yaml', 'PIL'):
        assert mot not in s


def test_familles_importees_des_etudes_d_origine():
    import etude_pistes as EPI
    import pression_v2 as PV2
    F = EP.familles()
    assert F['pistes'] == EPI.FAMILLES and F['pression_v2'] == {'pression_v2': PV2.VARIABLES}
    assert 'elo_dynamique' not in F['pistes']


def test_ajuster_retrouve_un_effet_et_ignore_le_bruit():
    L = _lignes(6000, 0.5, 1)
    z, y = np.array([r['z'] for r in L]), np.array([r['y'] for r in L], float)
    X = np.array([[r['x']['bon'], r['x']['bruit']] for r in L])
    b, sd, ok = EP.ajuster(z, X, y)
    assert ok and abs(b[0] - 0.5) < 0.08 and abs(b[1]) < 0.08
    b0, _, ok0 = EP.ajuster(z, np.zeros((len(L), 0)), y)
    assert ok0 and len(b0) == 0


def test_gain_et_erreurs_types():
    y = np.array([1.0, 0.0, 1.0, 1.0])
    g = EP.gain(np.zeros(4), np.array([1.0, -1.0, 1.0, 1.0]), y, ['a', 'a', 'b', 'b'])
    assert g['matchs'] == 4 and g['gain'] > 0 and g['semaines'] == 2
    assert g['erreur_type'] == max(g['erreur_type_par_match'], g['erreur_type_par_semaine'])
    assert EP.gain(np.zeros(0), np.zeros(0), np.zeros(0), []) == {'matchs': 0}
    assert abs(float(EP.pertes([0.0], [1])[0]) - np.log(2)) < 1e-12


def test_decider_applique_les_quatre_conditions():
    bon = {'matchs': 5000, 'gain': 0.003, 'erreur_type': 0.001}
    inv = {'gain': 0.002}
    assert EP.decider(bon, inv) == (True, [])
    assert not EP.decider(dict(bon, matchs=999), inv)[0]
    assert not EP.decider(dict(bon, gain=0.0009, erreur_type=0.0001), inv)[0]
    assert not EP.decider(dict(bon, erreur_type=0.0016), inv)[0]
    assert not EP.decider(bon, {'gain': -0.0001})[0]
    assert len(EP.decider({'matchs': 0}, {})[1]) == 4


def test_analyse_chaque_circuit_seul():
    F = {'pistes': {'vraie': ['bon'], 'fausse': ['bruit']}, 'pression_v2': {'pression_v2': ['bruit']}}
    L = _lignes(9000, 0.5, 2, 'ATP') + _lignes(9000, 0.0, 3, 'CH')
    out = EP.analyser(L, F)
    atp, ch = out['pistes']['ATP'], out['pistes']['CH']
    assert atp['familles']['vraie']['retenu'] and not atp['familles']['fausse']['retenu']
    assert not ch['familles']['vraie']['retenu']                      # l'effet de l'ATP ne passe pas au Challenger
    assert out['pistes']['WTA']['note'] == 'trop peu de matchs' and out['pistes']['WTA']['matchs_juges'] == 0
    assert atp['matchs_appris'] + atp['matchs_juges'] == 9000
    assert 'retenu' not in atp['combinaison_pour_information']
    assert atp['familles']['vraie']['information_base_avec_simulation']['ne_decide_rien'] is True
    assert 'combinaison_pour_information' not in out['pression_v2']['ATP']


def test_ligne_orientee_et_signaux():
    row = {'y': 0, 'circuit': 'CH', 'date': dt.date(2024, 5, 6), 'semaine': '2024-S19', 'service_retour': 0.5, 'a': 2, 'b': -1.0}
    ln = EP.ligne(row, 0.8, ['a', 'b'])
    assert ln['z'] == -0.8 and abs(ln['sim'] - 0.8) < 1e-9 and ln['x'] == {'a': 2.0, 'b': -1.0} and ln['y'] == 0
    assert EP.ligne(dict(row, y=1), 0.8, ['a'])['z'] == 0.8
    b = {'changement_surface': -0.2, 'retour_absence_court': -0.4, 'retour_absence_long': -0.9, 'age_vieux': -0.05, 'age_jeune': 0.07}
    assert abs(EP.decalage_signaux(b, 1, (1.0, 0.0), (2.0, -1.0)) - (-0.2 - 0.4 - 0.1 - 0.07)) < 1e-12
    assert EP.decalage_signaux({}, 1, (1.0, 1.0), None) == 0.0
    assert abs(EP.decalage_signaux(b, 0, (0.0, 0.0), None)) < 1e-12


def test_signaux_de_calendrier_en_place():
    betas, tout = EP.signaux_en_place(R)
    assert set(betas) == {'ATP', 'WTA', 'CH'}
    for c in betas:
        for nom, v in betas[c].items():
            assert nom in sum(EP.BETAS_DU_SIGNAL.values(), ()) and isinstance(v, float)
        for s in EP.SIGNAUX_CALENDRIER:
            assert (s in tout[c]) == all(n in betas[c] for n in EP.BETAS_DU_SIGNAL[s])


def test_rapport():
    rap = json.load(open(RAPPORT, encoding='utf-8'))
    assert rap['paquet'] == 674 and rap['nature'] == "étude seule : rien ne change dans l'algo"
    assert rap['regle'].startswith('RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL') and 'CHAQUE CIRCUIT SEUL' in rap['regle']
    assert set(rap['etudes']) == {'pistes', 'pression_v2'}
    for e, B in rap['etudes'].items():
        assert set(B) == {'ATP', 'WTA', 'CH'}
        for c, v in B.items():
            assert v['matchs_juges'] >= 5000                           # aucun plafond d'échantillon
            for nom, f in v['familles'].items():
                j = f['jugement_2023_2026']
                assert j['matchs'] == v['matchs_juges'] and f['matchs_appris'] == v['matchs_appris']
                assert f['retenu'] == (not f['raisons'])
                assert f['retenu'] == EP.decider(j, f['sens_inverse']['gain_sur_2018_2022'])[0]
                assert set(f['parametres_appris_2018_2022']) == set(rap['familles'][e][nom])
    assert 'combinaison_pour_information' in rap['etudes']['pistes']['ATP']
    assert rap['periodes'] == {'appris': ['2018-01-01', '2023-01-01'], 'juge': ['2023-01-01', '2026-07-01']}
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle', 'nom_g', 'nom_p'):
        assert mot not in t
