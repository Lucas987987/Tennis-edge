# -*- coding: utf-8 -*-
"""Paquet 724 : listes fixes de facteurs par circuit (études 721 et 724) — en production."""
import json
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))

import facteurs as FA  # noqa: E402


def test_listes_fixes_egales_aux_gardes_de_721():
    with open(os.path.join(R, 'simulateur', 'rapport_facteurs_circuits.json'), encoding='utf-8') as f:
        d = json.load(f)
    nom = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
    for c, L in FA.FIXES_PAR_CIRCUIT.items():
        assert L == d['circuits'][nom[c]]['gardes'], c
        assert all(g in FA.GROUPES for g in L)
        assert not set(L) & set(FA.NON_JUGEABLES_721)
    assert 'charting' not in FA.FIXES_PAR_CIRCUIT['WTA'] and 'densite_air' not in FA.FIXES_PAR_CIRCUIT['CH']
    assert 'dotation' not in FA.FIXES_PAR_CIRCUIT['ATP'] and 'adversaires_communs' in FA.FIXES_PAR_CIRCUIT['ATP']


def test_arbres_par_circuit_decides_par_l_etude():
    with open(os.path.join(R, 'simulateur', 'rapport_facteurs_arbres.json'), encoding='utf-8') as f:
        d = json.load(f)
    nom = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
    for c in ('ATP', 'WTA', 'CH'):
        assert FA.ARBRES_PAR_CIRCUIT[c] == d['circuits'][nom[c]]['choix']


def test_facteurs_en_place_liste_fixe():
    import pronostics_du_jour as PD
    ancien = PD.FACTEURS
    try:
        arb_commun, arb_ch = {'arbres': [1], 'variables': ['x']}, {'arbres': [2], 'variables': ['y']}
        bloc = lambda propres: {'groupes': {}, 'liste_fixe': True, 'adoptes': ['profil'], 'arbres_propres': propres,  # noqa: E731
                                'coefs': {'service': {'s': 0.1}, 'aces': {'b': 0.2}}}
        PD.FACTEURS = {'adoptes': ['charting', 'dotation'], 'coefs': {'aces': {'a': 1.0}, '_arbres_service': arb_commun},
                       'modele_complet': {'circuits': None}, '_arbres_circuits': {'CH': arb_ch},
                       'par_circuit': {'ATP': bloc(False), 'CH': bloc(True), 'WTA': bloc(True)}}
        g, c = PD.facteurs_en_place('ATP')                 # ATP : groupes gardés seuls, jamais les arbres communs
        assert g == ['profil'] and c == {'service': {'s': 0.1}, 'aces': {'b': 0.2}}
        g, c = PD.facteurs_en_place('CH')                  # Challenger : arbres propres figés + aces du circuit
        assert g == ['profil'] and c == {'aces': {'b': 0.2}, '_arbres_service': arb_ch}
        g, c = PD.facteurs_en_place('WTA')                 # arbres propres absents du fichier : groupes du circuit
        assert c == {'service': {'s': 0.1}, 'aces': {'b': 0.2}}
        PD.FACTEURS['par_circuit']['ATP'].pop('liste_fixe')
        g, _ = PD.facteurs_en_place('ATP')                 # ancien fichier (avant le lundi) : comportement d'avant
        assert g == ['charting', 'dotation']
    finally:
        PD.FACTEURS = ancien


def test_arbres_figes_lecture(tmp_path):
    p = tmp_path / 'a.json'
    p.write_text(json.dumps({'circuits': {'CH': {'modele': {'arbres': [1]}}, 'WTA': {}}}), encoding='utf-8')
    assert FA.arbres_figes(str(p)) == {'CH': {'arbres': [1]}}
    assert FA.arbres_figes(str(tmp_path / 'absent.json')) == {}
    assert FA.ARBRES_PAR_CIRCUIT == {'ATP': 'G', 'WTA': 'AP', 'CH': 'AP'}


def test_retrait_cumule_branche():
    t = open(os.path.join(R, 'simulateur', 'facteurs.py'), encoding='utf-8').read()
    assert 'ST.decider_cumule(etat_st, f"facteur724:{g}:{circ}", True' in t
    assert "'liste_fixe': fixe is not None" in t and 'arbres_par_circuit(appr, juge, doc[\'par_circuit\'], etat_st)' in t


def test_juger_par_circuit_listes_fixes(tmp_path):
    import stabilite as ST
    vieux = FA.juger_groupe, FA.apprendre, FA.SORTIE
    vst = ST.lire, ST.ecrire
    etat = {}
    try:
        FA.juger_groupe = lambda A, J, g: {'adopte': g == 'charting', 'raison': '',
                                           'paires': {'vainqueur': [('2026-12-01', 0.6, 0.6)]}}
        FA.apprendre = lambda L, gs: {'service': {g: 1.0 for g in gs}}
        ST.lire, ST.ecrire = (lambda: etat), (lambda e: None)
        FA.SORTIE = str(tmp_path / 'facteurs.json')
        json.dump({'adoptes': ['charting'], 'par_circuit': {}}, open(FA.SORTIE, 'w'))
        L = [{'circuit': c, 'jour': '2026-11-01'} for c in ('ATP', 'WTA', 'CH') for _ in range(400)]
        out = FA.juger_par_circuit(L, L, {'adoptes': ['charting']})
        for c in ('ATP', 'WTA', 'CH'):
            assert out[c]['liste_fixe'] is True
            assert [g for g in out[c]['adoptes'] if g not in FA.NON_JUGEABLES_721] == FA.FIXES_PAR_CIRCUIT[c]
            assert 'charting' not in out[c]['adoptes']           # adopté par l'ancienne règle, hors de la liste
        assert etat['facteur724:profil:ATP']['adopte'] is True and etat['facteur724:profil:ATP']['regle'] == 'cumulee'
    finally:
        FA.juger_groupe, FA.apprendre, FA.SORTIE = vieux
        ST.lire, ST.ecrire = vst
