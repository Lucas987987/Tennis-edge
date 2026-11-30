"""Paquet 587 — nos feuilles après la fin de l'archive, sans les matchs déjà dans l'archive (126 doublons)."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import feuilles as FE  # noqa: E402

D = dt.date


def _m(d, g, p):
    return {'date': d, 'nom_g': g, 'nom_p': p}


def test_jumeau_de_fin_d_archive_ecarte():
    S = [_m(D(2026, 5, 25), 'Ana Lopez', 'Bea Ruiz'),          # Roland-Garros, daté du début du tournoi
         _m(D(2026, 6, 2), 'Cid Mora', 'Dan Vera')]
    F = [_m(D(2026, 6, 1), 'X Y', 'Z W'),                       # avant la fin : jamais pris (comme avant)
         _m(D(2026, 6, 6), 'Bea Ruiz', 'Ana Lopez'),           # 2e semaine de Roland-Garros : déjà dans l'archive
         _m(D(2026, 6, 25), 'Ana Lopez', 'Bea Ruiz'),          # revanche trois semaines plus tard : gardée
         _m(D(2026, 6, 4), 'Cid Mora', 'Dan Vera'),            # même tournoi : écartée
         _m(D(2026, 6, 4), 'Eva Sol', 'Fay Mar')]
    out = FE.apres_archive(S, F)
    assert [(m['date'], m['nom_g']) for m in out] == [(D(2026, 6, 25), 'Ana Lopez'), (D(2026, 6, 4), 'Eva Sol')]
    assert FE.DOUBLONS_ECARTES == {'ecartees': 2, 'gardees': 2}


def test_archive_vide_tout_garder():
    F = [_m(D(2026, 6, 4), 'Eva Sol', 'Fay Mar')]
    assert FE.apres_archive([], F) == F


def test_tous_les_lecteurs_passent_par_la_correction():
    for nom in ('facteurs', 'infos_avant_match', 'profil_rythme', 'reglage_match_simule',
                'rapport_desaccords', 'styles_jeu', 'vitesse_courts'):
        src = open(os.path.join(ICI, '..', 'simulateur', nom + '.py'), encoding='utf-8').read()
        assert 'FE.apres_archive(M, FE.charger(racine), racine)' in src, nom
    # 591 : profils de service et styles passent par nos_donnees.avec_feuilles_apres (correction 587 en retour arrière)
    nd = open(os.path.join(ICI, '..', 'simulateur', 'nos_donnees.py'), encoding='utf-8').read()
    assert 'S + FE.apres_archive(S, F, racine)' in nd
