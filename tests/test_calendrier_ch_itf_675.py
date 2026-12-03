"""675 : le calendrier en Challenger recalculé en comptant les matchs ITF hommes — étude seule, Challenger seul jugé,
ATP et WTA en information, version sans ITF sur les mêmes matchs."""
import datetime as dt
import json
import os
import sys

import numpy as np

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_calendrier_ch_itf as EC  # noqa: E402
import etude_pistes_par_circuit as EP  # noqa: E402

SCRIPT = os.path.join(R, 'simulateur', 'etude_calendrier_ch_itf.py')
RAPPORT = os.path.join(R, 'simulateur', 'rapport_calendrier_ch_itf.json')


def test_regle_ecrite_avant_tout_calcul():
    s = open(SCRIPT, encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s and 'CHALLENGER SEUL' in s
    assert 'QUE DEPUIS JUIN 2024' in s and 'minutes par jeu médianes' in s
    assert EC.PAQUET == 675 and EC.CIRCUIT_JUGE == 'CH' and EC.CIRCUITS_INFORMATION == ('ATP', 'WTA')
    assert (EC.DEBUT, EC.COUPURE, EC.FIN) == (dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1))
    assert (EP.MIN_JUGES, EP.MARGE, EP.ERREURS_TYPES) == (1000, 0.001, 2.0)
    assert EC.JUGEE == 'avec_itf' and set(EC.VERSIONS) >= {'sans_itf', 'avec_itf'}
    for mot in ('marché', 'Pinnacle', 'import yaml', 'PIL'):
        assert mot not in s


def test_variables_importees_de_l_etude_d_origine():
    import etude_pistes as EPI
    assert EC.variables() == EPI.FAMILLES['calendrier_fatigue_absence'] and len(EC.variables()) == 14


def test_debuts_des_tournois_itf():
    f = [{'id': 1, 'jour': '2025-03-02', 'tournoi_id': 7},      # dimanche de qualifications
         {'id': 2, 'jour': '2025-03-04', 'tournoi_id': 7}, {'id': 3, 'jour': '2025-03-06', 'tournoi_id': 7},
         {'id': 4, 'jour': '2025-03-08', 'tournoi_id': 7}, {'id': 5, 'jour': '2025-03-09', 'tournoi_id': 7},
         {'id': 6, 'jour': '2025-03-19', 'tournoi_id': 7},      # même identifiant, plus de 4 jours après : autre tournoi
         {'id': 8, 'jour': '2025-03-21', 'tournoi_id': None}, {'id': 9, 'jour': 'faux', 'tournoi_id': 7}]
    d = EC.debuts_tournois(f)
    assert {d[i] for i in (1, 2, 3, 4, 5)} == {(dt.date(2025, 3, 3), 'itf:7')}
    assert d[6] == (dt.date(2025, 3, 17), 'itf:7') and d[8] == (dt.date(2025, 3, 17), '') and 9 not in d


def _m(date, g, p, circuit='CH', minutes=90, tournoi='t1', **k):
    return dict({'date': date, 'gagnant': 'atp:' + g, 'perdant': 'atp:' + p, 'nom_g': 'Prenom ' + g, 'nom_p': 'Prenom ' + p,
                 'circuit': circuit, 'surface': 'Hard', 'bo': 3, 'sets': [(6, 4), (6, 4)], 'complet': True, 'abandon': False,
                 'minutes': minutes, 'tournoi_base': tournoi, 'tournoi': tournoi, 'tour': 1, 'num': 1}, **k)


def test_match_itf_a_l_echelle():
    itf = {'date': dt.date(2025, 3, 6), 'id': 3, 'circuit': 'ITFH', 'surface': 'Clay', 'nom_g': 'Prenom a', 'nom_p': 'Prenom z',
           'gagnant': 'x', 'perdant': 'y', 'sets': [(6, 4), (6, 4)], 'complet': True}
    m = EC.match_itf_a_l_echelle(itf, {3: (dt.date(2025, 3, 3), 'itf:7')}, 4.0)
    assert (m['date'], m['tournoi_base'], m['bo'], m['minutes']) == (dt.date(2025, 3, 3), 'itf:7', 3, 80)
    assert EC.match_itf_a_l_echelle(itf, {}, None)['minutes'] is None
    assert EC.match_itf_a_l_echelle(dict(itf, sets=[]), {}, 4.0)['minutes'] is None
    assert itf['date'] == dt.date(2025, 3, 6)                    # l'original (base Elo) n'est pas touché


def test_un_match_itf_enleve_le_faux_repos():
    V = EC.variables()
    vieux = [_m(dt.date(2025, 1, 6), 'a', 'c'), _m(dt.date(2025, 1, 6), 'b', 'd')]
    cible = _m(dt.date(2025, 3, 10), 'a', 'b', tournoi='t9')
    sans = EC.calendrier(vieux + [cible], {id(cible)}, EC.cle_nom, V)[id(cible)]
    assert sans['fatigue_repos_log'] == 0 and sans['fatigue_matchs_14j'] == 0 and sans['fatigue_retour_absence_60j'] == 0
    assert EC.calendrier(vieux + [cible], {id(cible)}, EC.cle_archive, V)[id(cible)] == sans
    itf = EC.match_itf_a_l_echelle({'date': dt.date(2025, 3, 6), 'id': 3, 'circuit': 'ITFH', 'surface': 'Hard', 'nom_g': 'Prenom a',
                                    'nom_p': 'Prenom z', 'gagnant': 'x', 'perdant': 'y', 'sets': [(6, 4), (6, 4)], 'complet': True},
                                   {3: (dt.date(2025, 3, 3), 'itf:7')}, 4.0)
    avec = EC.calendrier(vieux + [itf, cible], {id(cible)}, EC.cle_nom, V)[id(cible)]
    assert avec['fatigue_repos_log'] < 0 and avec['fatigue_matchs_14j'] == 1 and avec['fatigue_retour_absence_60j'] == -1
    assert avec['fatigue_minutes_14j'] > 0 and avec['fatigue_tournois_14j'] == 1 and avec['fatigue_enchainement_7j'] == 1
    # un résultat du même jour n'est pas connu
    meme = dict(itf, date=cible['date'])
    assert EC.calendrier(vieux + [meme, cible], {id(cible)}, EC.cle_nom, V)[id(cible)] == sans


def _lignes(n, graine, circuit):
    """Lignes artificielles : la première variable porte un effet réel dans les deux versions ; l'ITF ne change qu'après
    juin 2024."""
    rnd = np.random.default_rng(graine)
    V, L = EC.variables(), []
    for i in range(n):
        z = rnd.normal(0, 1)
        x = {v: float(rnd.normal(0, 1)) for v in V}
        y = int(rnd.random() < 1 / (1 + np.exp(-(z + 0.5 * x[V[0]]))))
        d = dt.date(2018, 1, 1) + dt.timedelta(days=int(i * 3100 / n))
        xi = dict(x)
        if d >= EC.DEBUT_ITF and i % 3 == 0:
            xi[V[1]] += 1.0
        L.append({'c': circuit, 'd': d, 'sem': f'{d.isocalendar()[0]}-S{d.isocalendar()[1]:02d}', 'y': y, 'z': z,
                  'x': {'sans_itf_674': x, 'sans_itf': x, 'avec_itf': xi, 'avec_itf_duree_inconnue': xi}})
    return L


def test_analyse_challenger_juge_les_autres_en_information():
    L = _lignes(8000, 1, 'CH') + _lignes(3000, 2, 'ATP') + _lignes(3000, 3, 'WTA')
    A = EC.analyser(L)
    ch = A['CH']
    assert ch['avec_itf']['retenu'] is True and ch['sans_itf']['retenu'] is True
    assert set(ch['avec_itf']['gain_par_annee']) == {'2023', '2024', '2025', '2026'}
    assert ch['sans_itf']['jugement_2023_2026']['matchs'] == ch['avec_itf']['jugement_2023_2026']['matchs']
    assert ch['comparaison']['part_avant_juin_2024'] == 0 and ch['comparaison']['part_depuis_juin_2024'] > 0.2
    assert ch['avec_itf']['parametres_appris_2018_2022'] == ch['sans_itf']['parametres_appris_2018_2022']
    assert set(ch['coefficients_pour_un_fantome_2018_2026']['coefficients']) == set(EC.variables())
    for c in ('ATP', 'WTA'):
        assert 'retenu' not in A[c]['avec_itf'] and 'coefficients_pour_un_fantome_2018_2026' not in A[c]


def test_rapport_coherent():
    if not os.path.exists(RAPPORT):
        return
    brut = open(RAPPORT, encoding='utf-8').read()
    for mot in ('marché', 'Pinnacle'):
        assert mot not in brut
    d = json.loads(brut)
    assert d['paquet'] == 675 and d['nature'] == "étude seule : rien ne change dans l'algo"
    assert d['regle'].startswith('RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL') and d['circuit_juge'] == 'CH'
    ch = d['circuits']['CH']
    j, i = ch['avec_itf']['jugement_2023_2026'], ch['avec_itf']['sens_inverse']['gain_sur_2018_2022']
    assert EP.decider(j, i)[0] == ch['avec_itf']['retenu'] == d['retenu']
    assert ('RETENU' in d['verdict']) and (d['verdict'].startswith('NON') != d['retenu'])
    assert set(ch['avec_itf']['gain_par_annee']) == {'2023', '2024', '2025', '2026'}
    assert sum(a['matchs'] for a in ch['avec_itf']['gain_par_annee'].values()) == j['matchs']
    assert ch['sans_itf']['jugement_2023_2026']['matchs'] == j['matchs'] == ch['sans_itf_674']['jugement_2023_2026']['matchs']
    assert ch['comparaison']['part_avant_juin_2024'] == 0
    assert ('coefficients_pour_un_fantome_2018_2026' in ch) == d['retenu']
    if d['controle_du_paquet_674'].get('fait'):
        assert d['controle_du_paquet_674']['identiques'] is True
        ref = d['reference_paquet_674_challenger']
        assert abs(ch['sans_itf_674']['jugement_2023_2026']['gain'] - ref['gain']) < 1e-9
    for c in ('ATP', 'WTA'):
        assert 'retenu' not in d['circuits'][c]['avec_itf']
