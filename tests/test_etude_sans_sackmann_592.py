"""Paquet 592 — étude « l'Elo sans l'archive Sackmann » : historique C sans aucune ligne de l'archive, règle écrite avant."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import etude_sans_sackmann as ES  # noqa: E402

D = dt.date


def test_periodes():
    assert ES.periode(D(2024, 12, 31)) is None and ES.periode(D(2025, 1, 1)) == 'P1'
    assert ES.periode(D(2025, 9, 1)) == 'P2' and ES.periode(D(2026, 6, 1)) is None


def test_comparer_ne_filtre_que_sur_b():
    Q = [(1, D(2025, 3, 1), 'g', 'p', 'CH', 'Hard', 2, 'P1'), (2, D(2025, 3, 1), 'g', 'p', 'CH', 'Hard', 2, 'P1')]
    rb = {1: (0.6, 50, 50), 2: (0.6, 2, 50)}
    rc = {1: (0.5, 0, 0), 2: (0.7, 0, 0)}                  # C ne connaît personne : le match 1 compte quand même
    c = ES.comparer(Q, rb, rc)['P1']['CH']
    assert c['n'] == 1 and c['ecart'] > 0


def test_regle():
    ok = {'n': 1500, 'ecart': 0.0009}
    comp = {nom: {per: {c: dict(ok) for c in ('ATP', 'WTA', 'CH')} for per in ('P1', 'P2')}
            for nom in ('Elo résultats', 'Elo service / retour')}
    assert ES.decider(comp)[0] == "l'Elo peut se passer de l'archive Sackmann"
    comp['Elo résultats']['P1']['WTA'] = {'n': 1500, 'ecart': 0.0011}
    v, d = ES.decider(comp)
    assert v.startswith("garder l'archive") and d['Elo résultats WTA'] == 'C pire'


def test_aucune_ligne_de_l_archive_dans_c():
    src = open(os.path.join(ICI, '..', 'simulateur', 'etude_sans_sackmann.py'), encoding='utf-8').read()
    assert 'C = evenements(F, cle) + evenements(itf, cle)' in src
    assert 'RÈGLE ÉCRITE LE 30/11/2026, AVANT TOUT CALCUL' in src
    for mot in ('pinnacle', 'odds', 'closing'):
        assert mot not in src.lower()
