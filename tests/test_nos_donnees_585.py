"""Paquet 585 — nos feuilles à la place de l'archive depuis 2023 (Challenger 2024) : l'historique B de l'étude 531."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import nos_donnees as ND  # noqa: E402
import etude_nos_donnees_2023 as EN  # noqa: E402

D = dt.date


def _s(d, c, g, p):
    return {'date': d, 'fin': d, 'circuit': c, 'surface': 'Hard', 'nom_g': g, 'nom_p': p, 'sets': [(6, 4), (6, 4)],
            'complet': True, 'niveau': 'A', 'tour': 1, 'num': 1, 'stats': None}


def _f(d, c, g, p, i):
    return dict(_s(d, c, g, p), niveau='', source='tennisapi', id=i, gc=(i == 99), ancienne=True)


def test_historique_b(monkeypatch):
    S = [_s(D(2022, 5, 2), 'ATP', 'Ana A', 'Bob B'),          # avant 2023 : gardé
         _s(D(2023, 3, 6), 'ATP', 'Cid C', 'Dan D'),          # retrouvé : remplacé par la feuille
         _s(D(2023, 4, 3), 'WTA', 'Eva E', 'Fay F'),          # non retrouvé : retiré
         _s(D(2023, 5, 1), 'CH', 'Gus G', 'Hal H'),           # Challenger 2023 : gardé
         _s(D(2024, 2, 5), 'ITF', 'Ivy I', 'Joy J'),          # ITF : gardé
         _s(D(2026, 6, 2), 'ITF', 'Kim K', 'Lea L')]          # fin de l'archive
    F = [_f(D(2023, 3, 8), 'ATP', 'Cid C', 'Dan D', 1),
         _f(D(2023, 9, 1), 'CH', 'Max M', 'Ned N', 2),        # Challenger 2023 en feuille : pas pris
         _f(D(2024, 9, 1), 'CH', 'Oli O', 'Pat P', 3),
         _f(D(2025, 1, 20), 'ATP', 'Ray R', 'Sam S', 99),     # Grand Chelem
         _f(D(2026, 7, 1), 'ATP', 'Tom T', 'Uma U', 4)]       # après l'archive : lu ailleurs, comme avant
    monkeypatch.setattr(EN, 'collecte_finie', lambda r: (10, 10))
    monkeypatch.setattr(EN, 'feuilles_toutes', lambda r: F)
    monkeypatch.setattr(EN, 'alias_communs', lambda r, s, f: {})
    monkeypatch.delenv('NOS_DONNEES', raising=False)
    M = ND.historique(S, 'x')
    vus = [(m['date'], m['nom_g'], m.get('source', 'sackmann')) for m in M]
    assert vus == [(D(2022, 5, 2), 'Ana A', 'sackmann'), (D(2023, 3, 8), 'Cid C', 'tennisapi'), (D(2023, 5, 1), 'Gus G', 'sackmann'),
                   (D(2024, 2, 5), 'Ivy I', 'sackmann'), (D(2024, 9, 1), 'Oli O', 'tennisapi'), (D(2025, 1, 20), 'Ray R', 'tennisapi'),
                   (D(2026, 6, 2), 'Kim K', 'sackmann')]
    assert next(m for m in M if m['nom_g'] == 'Ray R')['niveau'] == 'G'
    assert ND.COMPTES['archive_retiree_non_retrouvee'] == 1 and ND.COMPTES['archive_remplacee_par_feuille'] == 1
    assert ND.noms_feuilles(M) == {'Cid C', 'Dan D', 'Oli O', 'Pat P', 'Ray R', 'Sam S'}


def test_retour_arriere_et_collecte_incomplete(monkeypatch):
    S = [_s(D(2023, 3, 6), 'ATP', 'Cid C', 'Dan D')]
    monkeypatch.setenv('NOS_DONNEES', '0')
    assert ND.historique(S, 'x') is S and not ND.COMPTES['actif']
    monkeypatch.delenv('NOS_DONNEES')
    monkeypatch.setattr(EN, 'collecte_finie', lambda r: (5, 10))
    assert ND.historique(S, 'x') is S and 'incomplètes' in ND.COMPTES['raison']


def test_branche_dans_l_elo_et_l_elo_service_retour():
    bp = open(os.path.join(ICI, '..', 'simulateur', 'backtest_pronostic.py'), encoding='utf-8').read()
    assert 'M = ND.historique(S, racine, marge_jours=3)' in bp and 'fin_sack = max(m[\'date\'] for m in S)' in bp
    assert 'choisir_options(S, cle_c' in bp and 'NR.surfaces_tournois(S)' in bp
    sr = open(os.path.join(ICI, '..', 'simulateur', 'elo_service_retour.py'), encoding='utf-8').read()
    assert 'M = ND.historique(M, racine)' in sr


def test_marge_des_trois_jours(monkeypatch):
    """Le classement Elo lit les feuilles après fin + 3 jours : l'historique prend celles d'entre-deux."""
    S = [_s(D(2026, 6, 1), 'CH', 'Ana A', 'Bob B')]
    F = [_f(D(2026, 6, 4), 'CH', 'Ana A', 'Bob B', 1), _f(D(2026, 6, 4), 'ATP', 'Cid C', 'Dan D', 2),
         _f(D(2026, 6, 6), 'ATP', 'Eva E', 'Fay F', 3)]
    monkeypatch.setattr(EN, 'collecte_finie', lambda r: (10, 10))
    monkeypatch.setattr(EN, 'feuilles_toutes', lambda r: F)
    monkeypatch.setattr(EN, 'alias_communs', lambda r, s, f: {})
    monkeypatch.delenv('NOS_DONNEES', raising=False)
    assert [m['nom_g'] for m in ND.historique(S, 'x')] == []                       # Elo service / retour : F après fin
    assert [m['nom_g'] for m in ND.historique(S, 'x', marge_jours=3)] == ['Ana A', 'Cid C']
