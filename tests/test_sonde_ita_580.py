"""Paquet 580 — sonde du classement universitaire ITA (lecture des tables, comptage par période, règle des 1 000)."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import sonde_ita as S  # noqa: E402


def _table(n, double=False):
    lignes = ''.join(f'<tr><td>{i}</td><td>Joueur {i}{" / Autre" if double else ""}</td><td>Univ</td><td>10-2</td><td>{i}</td></tr>'
                     for i in range(1, n + 1))
    return f'<table><tr><th>Rank</th><th>Player</th><th>School</th><th>Record</th><th>Prev</th></tr>{lignes}</table>'


def test_table_simple_lue_et_doubles_ecartes():
    L = S.classement_simple('<p>x</p>' + _table(10, double=True) + _table(30))
    assert len(L) == 30 and L[0] == (1, 'Joueur 1', 'Univ')
    assert S.classement_simple(_table(10)) == []          # trop courte : pas un classement


def test_sexe_du_titre():
    assert S.sexe_du_titre("DI Women's Singles Rankings") == 'f'
    assert S.sexe_du_titre("Division I Men's Rankings") == 'h'


def test_comptage_par_periode_et_fenetre():
    cle = lambda n: n.lower()
    vus = {('2024-04-01', 'h'): [(5, 'Jean Dupont', 'U')], ('2024-04-01', 'f'): [(3, 'Ana Lopez', 'U')]}
    idx = S.index_classes(vus, cle)
    M = [{'circuit': 'CH', 'date': dt.date(2024, 9, 1), 'nom_g': 'Jean Dupont', 'nom_p': 'X'},
         {'circuit': 'CH', 'date': dt.date(2025, 5, 1), 'nom_g': 'Jean Dupont', 'nom_p': 'X'},   # > 365 j : hors fenêtre
         {'circuit': 'WTA', 'date': dt.date(2024, 6, 1), 'nom_g': 'Y', 'nom_p': 'Ana Lopez'},
         {'circuit': 'ATP', 'date': dt.date(2024, 3, 1), 'nom_g': 'Jean Dupont', 'nom_p': 'X'},  # avant d'être classé
         {'circuit': 'ITF', 'date': dt.date(2024, 9, 1), 'nom_g': 'Jean Dupont', 'nom_p': 'X'}]  # ITF : jamais
    c = S.compter(M, idx, cle)
    assert c == {('apprentissage', 'CH'): 1, ('apprentissage', 'WTA'): 1}


def test_regle_des_1000_sur_les_deux_periodes():
    assert not S.verdict({('apprentissage', 'CH'): 5000, ('jugement', 'CH'): 999})['etude_possible']
    v = S.verdict({('apprentissage', 'CH'): 1000, ('jugement', 'CH'): 1000})
    assert v == {'etude_possible': True, 'circuits': ['CH']}


def test_aucune_cote_ni_sackmann():
    src = open(os.path.join(ICI, '..', 'scripts', 'sonde_ita.py'), encoding='utf-8').read()
    for mot in ('pinnacle', 'odds', 'book', 'tennis-sackmann', 'donnees.charger'):
        assert mot not in src.lower()
