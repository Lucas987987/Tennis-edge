"""674 : Match Charting refait sur l'ATP seul et sur la WTA seule — matchs couverts de chaque circuit, base = Elo de
production, témoin = base + simulation simple ; Challenger laissé de côté."""
import datetime as dt
import json
import os
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_charting_par_circuit as EC  # noqa: E402
import etude_evolutions_par_circuit as EV  # noqa: E402

SCRIPT = os.path.join(R, 'simulateur', 'etude_charting_par_circuit.py')
RAPPORT = os.path.join(R, 'simulateur', 'rapport_charting_par_circuit.json')


def _lignes(n, effet, graine):
    """Lignes artificielles : la première variable porte un effet réel en WTA seulement ; 1 match sur 5 non couvert."""
    rnd = np.random.default_rng(graine)
    V = EC.variables()
    L = []
    for c in ('ATP', 'WTA', 'CH'):
        for i in range(n):
            z, s = rnd.normal(0, 1), rnd.normal(0, 0.5)
            x = {v: float(rnd.normal(0, 1)) for v in V}
            y = int(rnd.random() < 1 / (1 + np.exp(-(z + 0.3 * s + (effet * x[V[0]] if c == 'WTA' else 0)))))
            d = dt.date(2018, 1, 1) + dt.timedelta(days=int(i * 3100 / n))
            L.append({'c': c, 'd': d, 'sem': f'{d.isocalendar()[0]}-S{d.isocalendar()[1]:02d}', 'y': y, 'z': z,
                      'lg': {'service_retour': z + s}, 'balles': 2000.0, 'matchs': 100.0, 'surface': 'Hard', 'bo': 3,
                      'x': x, 'couvert': i % 5 != 0})
    return L


def test_regle_ecrite_avant_tout_calcul():
    s = open(SCRIPT, encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s and 'CHAQUE CIRCUIT SEUL' in s
    assert 'LAISSÉ DE CÔTÉ' in s
    assert EC.CIRCUITS == ('ATP', 'WTA') and EC.LAISSE_DE_COTE == ('CH',) and EC.PAQUET == 674
    assert (EC.MIN_JUGES, EC.MARGE, EC.ERREURS_TYPES) == (1000, 0.001, 2.0)
    assert (EC.DEBUT, EC.COUPURE, EC.FIN) == (dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1))
    for mot in ('marché', 'Pinnacle', 'import yaml', 'PIL', '--maximum'):
        assert mot not in s


def test_variables_importees_des_etudes_d_origine():
    import charting_atp_wta as CAW
    import etude_charting as ORI
    assert EC.variables() == ORI.VARIABLES == CAW.VARIABLES and len(EC.variables()) == 4


def test_seuls_les_matchs_couverts_du_circuit_comptent():
    L = _lignes(6000, 0.4, 11)
    out = EC.analyser(L)
    assert set(out) == {'ATP', 'WTA'}                                     # le Challenger n'est ni appris ni jugé
    couverts = sum(1 for r in L if r['c'] == 'WTA' and r['couvert'] and r['d'] >= EC.COUPURE)
    assert out['WTA']['matchs_juges'] == out['WTA']['jugement_2023_2026']['matchs'] == couverts
    assert out['WTA']['retenu'] and not out['ATP']['retenu'] and out['ATP']['raisons']
    assert abs(out['WTA']['parametres_appris_2018_2022'][EC.variables()[0]] - 0.4) < 0.1
    # chaque circuit seul : changer les lignes non couvertes ou celles d'un autre circuit ne change rien
    L2 = [r for r in L if r['c'] == 'WTA' and r['couvert']]
    assert EC.analyser(L2)['WTA'] == out['WTA']
    assert out['WTA']['information_temoin_sans_simulation']['ne_decide_rien'] is True


def test_couverture_par_circuit_et_periode():
    cv = EC.couverture(_lignes(500, 0.0, 2))
    assert set(cv) == {'ATP', 'WTA', 'CH'}
    for c in cv:
        for p in ('2018_2022', '2023_2026'):
            assert cv[c][p]['couverture_pct'] == pytest.approx(80.0, abs=0.5)


def test_trop_peu_de_matchs_couverts():
    L = [r for r in _lignes(200, 0.0, 3) if r['d'] < EC.COUPURE]
    out = EC.analyser(L)
    assert out['ATP']['retenu'] is False and out['ATP']['matchs_juges'] == 0


def test_rapport_publie():
    if not os.path.exists(RAPPORT):
        pytest.skip('rapport non produit')
    brut = open(RAPPORT, encoding='utf-8').read()
    doc = json.loads(brut)
    assert doc['paquet'] == 674 and doc['nature'] == "étude seule : rien ne change dans l'algo"
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in doc['regle']
    for mot in ('marché', 'Pinnacle', 'nom_g', 'nom_p'):
        assert mot not in brut
    assert set(doc['circuits']) == {'ATP', 'WTA'} and 'laissé de côté' in doc['challenger']
    for c in ('ATP', 'WTA'):
        B = doc['circuits'][c]
        j = B['jugement_2023_2026']
        assert j['matchs'] == B['matchs_juges'] == doc['couverture'][c]['2023_2026']['deux_joueurs_couverts']
        assert j['matchs'] >= 1000                                        # aucun plafond : loin des 770 et 731 d'origine
        assert B['retenu'] == EV.decider(j, B['sens_inverse']['gain_sur_2018_2022'])[0]
        assert bool(B['raisons']) != B['retenu']
        assert list(B['variables_ajoutees_au_temoin']) == doc['variables']


def test_variables_sans_donnee_et_fichiers_absents(tmp_path):
    L = _lignes(300, 0.0, 4)
    V = EC.variables()
    assert EC.variables_sans_donnee(L) == []
    for r in L:
        r['x'][V[1]] = 0.0
    assert EC.variables_sans_donnee(L) == [V[1]]
    (tmp_path / 'charting-m-matches.csv').write_text('match_id\n', encoding='utf-8')
    absents = EC.fichiers_absents(str(tmp_path))
    assert 'charting-m-matches.csv' not in absents and 'charting-w-matches.csv' in absents and len(absents) == 7


def test_rapport_dit_ce_qui_n_a_pas_ete_teste():
    if not os.path.exists(RAPPORT):
        pytest.skip('rapport non produit')
    doc = json.load(open(RAPPORT, encoding='utf-8'))
    nulles = doc['variables_sans_donnee_non_testees']
    assert bool(nulles) == ('ÉTUDE INCOMPLÈTE' in doc['verdict'])
    for c in ('ATP', 'WTA'):
        for v in nulles:
            assert doc['circuits'][c]['parametres_appris_2018_2022'][v] == 0.0
