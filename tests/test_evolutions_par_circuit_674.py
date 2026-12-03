"""674 : évolutions service–retour (hiérarchie, incertitude, non linéaire) refaites circuit par circuit — chaque
circuit appris et jugé seul, base = Elo de production, témoin = base + simulation simple."""
import datetime as dt
import json
import os
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_evolutions_par_circuit as EV  # noqa: E402

SCRIPT = os.path.join(R, 'simulateur', 'etude_evolutions_par_circuit.py')
RAPPORT = os.path.join(R, 'simulateur', 'rapport_evolutions_par_circuit.json')
CHAMPS = ('service_retour', 'hierarchie_service_retour', 'incertitude_dynamique', 'hierarchie_incertitude')


def _lignes(n, effet, graine, circuits=('ATP',)):
    """Lignes artificielles : la hiérarchie porte un effet réel sur le premier circuit seulement."""
    rnd = np.random.default_rng(graine)
    L = []
    for k, c in enumerate(circuits):
        for i in range(n):
            z, s, h = rnd.normal(0, 1), rnd.normal(0, 0.5), rnd.normal(0, 0.6)
            y = int(rnd.random() < 1 / (1 + np.exp(-(z + 0.3 * s + (effet * h if k == 0 else 0)))))
            d = dt.date(2018, 1, 1) + dt.timedelta(days=int(i * 3100 / n))
            L.append({'c': c, 'd': d, 'sem': f'{d.isocalendar()[0]}-S{d.isocalendar()[1]:02d}', 'y': y, 'z': z,
                      'lg': {'service_retour': z + s, 'hierarchie_service_retour': z + s + h,
                             'incertitude_dynamique': z + s + rnd.normal(0, 0.05),
                             'hierarchie_incertitude': z + s + h + rnd.normal(0, 0.05)},
                      'balles': 2000.0, 'matchs': 100.0, 'surface': 'Hard', 'bo': 3})
    return L


def test_regle_ecrite_avant_tout_calcul():
    s = open(SCRIPT, encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s and 'CHAQUE CIRCUIT SEUL' in s
    assert (EV.MIN_JUGES, EV.MARGE, EV.ERREURS_TYPES) == (1000, 0.001, 2.0)
    assert EV.CIRCUITS == ('ATP', 'WTA', 'CH') and EV.PAQUET == 674
    assert (EV.DEBUT, EV.COUPURE, EV.FIN) == (dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1))
    for mot in ('marché', 'Pinnacle', 'import yaml', 'PIL', '--maximum'):
        assert mot not in s


def test_candidats_importes_de_l_etude_d_origine():
    import etude_evolutions as ORI
    C = EV.candidats()
    assert C['hierarchie_service_retour'] == [ORI.CHAMPS['hierarchie_service_retour']]
    assert C['hierarchie_et_incertitude'] == list(ORI.CHAMPS.values())
    assert set(C) == {'hierarchie_service_retour', 'incertitude_dynamique', 'hierarchie_et_incertitude'}


def test_ajuster_retrouve_un_effet():
    rnd = np.random.default_rng(3)
    z, x, b = rnd.normal(0, 1, 6000), rnd.normal(0, 1, 6000), rnd.normal(0, 1, 6000)
    y = (rnd.random(6000) < 1 / (1 + np.exp(-(z + 0.5 * x)))).astype(float)
    beta, _, ok = EV.ajuster(z, np.column_stack([x, b]), y)
    assert ok and abs(beta[0] - 0.5) < 0.08 and abs(beta[1]) < 0.08
    b0, _, ok0 = EV.ajuster(z, np.zeros((6000, 0)), y)
    assert ok0 and len(b0) == 0


def test_gain_et_erreurs_types():
    y = np.array([1.0, 0.0, 1.0, 1.0])
    z0, z1 = np.zeros(4), np.array([1.0, -1.0, 1.0, 1.0])
    g = EV.gain(z0, z1, y, ['a', 'a', 'b', 'b'])
    attendu = np.log(2) - np.log(1 + np.exp(-1))
    assert g['matchs'] == 4 and g['gain'] == pytest.approx(attendu, abs=1e-5)
    assert g['erreur_type'] == max(g['erreur_type_par_match'], g['erreur_type_par_semaine'])
    assert EV.gain([], [], [], []) == {'matchs': 0}


def test_decider_applique_chaque_condition():
    bon, inv = {'matchs': 2000, 'gain': 0.002, 'erreur_type': 0.0005}, {'gain': 0.001}
    assert EV.decider(bon, inv) == (True, [])
    assert not EV.decider({**bon, 'matchs': 999}, inv)[0]
    assert not EV.decider({**bon, 'gain': 0.0009}, inv)[0]
    assert not EV.decider({**bon, 'erreur_type': 0.001}, inv)[0]          # exactement 2 erreurs types : ne passe pas
    assert not EV.decider(bon, {'gain': -0.0001})[0]


def test_chaque_circuit_seul_et_effet_retenu_la_ou_il_existe():
    L = _lignes(7000, 0.5, 5, circuits=('WTA', 'ATP'))
    out = EV.analyser(L, non_lineaire=False)
    w, a = out['WTA']['candidats']['hierarchie_service_retour'], out['ATP']['candidats']['hierarchie_service_retour']
    assert w['retenu'] and w['raisons'] == [] and w['jugement_2023_2026']['matchs'] >= 1000
    assert not a['retenu'] and a['raisons']
    assert out['CH']['matchs_juges'] == 0 and 'candidats' not in out['CH']
    # la WTA ne change pas quand on retire ou modifie l'ATP : rien de mélangé
    seul = EV.analyser([r for r in L if r['c'] == 'WTA'], non_lineaire=False)
    assert seul['WTA'] == out['WTA']


def test_temoin_contient_la_simulation():
    L = _lignes(4000, 0.0, 7)
    A = EV.bloc(L, 'ATP', EV.DEBUT, EV.COUPURE)
    b, ok, zt = EV.temoin(A)
    assert ok and len(b) == 1 and abs(b[0] - 0.3) < 0.15
    assert np.allclose(zt(A), A['z'] + b[0] * A['e:service_retour'])


def test_non_lineaire_tourne_et_reste_symetrique():
    L = _lignes(1500, 0.0, 9)
    A, J = EV.bloc(L, 'ATP', EV.DEBUT, EV.COUPURE), EV.bloc(L, 'ATP', EV.COUPURE, EV.FIN)
    v = EV.juger_non_lineaire(A, J)
    assert v['jugement_2023_2026']['matchs'] == J['n'] and 'retenu' in v and v['parametres']['tours'] == 60
    assert len(EV.x_non_lineaire(L[0])) == len(v['variables'])


def test_ligne_orientee_comme_l_origine():
    row = {'y': 0, 'circuit': 'WTA', 'date': dt.date(2024, 5, 1), 'semaine': '2024-S18', 'surface': 'Clay', 'bo': 3,
           'documentation_balles': 800, 'documentation_matchs': 40, 'service_retour': 0.4, 'mcp_a': 1.5,
           'mcp_deux_joueurs_couverts': True}
    x = EV.ligne(row, 0.8, ['service_retour'])
    assert x['z'] == -0.8 and x['lg']['service_retour'] == pytest.approx(np.log(0.4 / 0.6)) and 'x' not in x
    x = EV.ligne({**row, 'y': 1}, 0.8, ['service_retour'], ('mcp_a',))
    assert x['z'] == 0.8 and x['x'] == {'mcp_a': 1.5} and x['couvert'] is True


def test_rapport_publie():
    if not os.path.exists(RAPPORT):
        pytest.skip('rapport non produit')
    brut = open(RAPPORT, encoding='utf-8').read()
    doc = json.loads(brut)
    assert doc['paquet'] == 674 and doc['nature'] == "étude seule : rien ne change dans l'algo"
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in doc['regle']
    for mot in ('marché', 'Pinnacle', 'nom_g', 'nom_p'):
        assert mot not in brut
    assert set(doc['circuits']) == {'ATP', 'WTA', 'CH'}
    for c in ('ATP', 'WTA'):
        B = doc['circuits'][c]
        assert B['matchs_juges'] >= 5000                                  # aucun plafond : loin des 815 et 834 d'origine
        for nom, v in B['candidats'].items():
            j = v['jugement_2023_2026']
            assert j['matchs'] == B['matchs_juges']
            assert v['retenu'] == EV.decider(j, v['sens_inverse']['gain_sur_2018_2022'])[0]
            assert bool(v['raisons']) != v['retenu']
        assert 'hierarchie_service_retour' in B['candidats']
