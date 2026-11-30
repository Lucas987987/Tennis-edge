"""Paquet 591 — profils de service et styles sur nos feuilles depuis 2023 (verdict de l'étude du paquet 588)."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import feuilles as FE  # noqa: E402
import nos_donnees as ND  # noqa: E402

D = dt.date


def test_historique_b_puis_feuilles_d_apres(monkeypatch):
    S = [{'date': D(2022, 1, 3), 'nom_g': 'A', 'nom_p': 'B'}, {'date': D(2026, 6, 2), 'nom_g': 'C', 'nom_p': 'D'}]
    F = [{'date': D(2026, 6, 1), 'nom_g': 'E', 'nom_p': 'F'}, {'date': D(2026, 7, 1), 'nom_g': 'G', 'nom_p': 'H'}]
    monkeypatch.setattr(FE, 'charger', lambda r: F)

    def b(s, r, marge_jours=0):
        ND.COMPTES.clear()
        ND.COMPTES['actif'] = True
        return [S[0]]
    monkeypatch.setattr(ND, 'historique', b)
    H, src = ND.avec_feuilles_apres(S, 'x')
    assert src == 'nos_feuilles_depuis_2023' and [m['nom_g'] for m in H] == ['A', 'G']

    def inactif(s, r, marge_jours=0):
        ND.COMPTES.clear()
        ND.COMPTES['actif'] = False
        return s
    monkeypatch.setattr(ND, 'historique', inactif)
    monkeypatch.setattr(FE, 'apres_archive', lambda s, f, r: [x for x in f if x['date'] > D(2026, 6, 2)])
    H, src = ND.avec_feuilles_apres(S, 'x')
    assert src == 'archive' and [m['nom_g'] for m in H] == ['A', 'C', 'G']        # comme avant (paquet 587)


def test_branche_dans_les_profils_et_les_styles():
    for nom in ('profils_service', 'styles_descriptifs'):
        src = open(os.path.join(ICI, '..', 'simulateur', nom + '.py'), encoding='utf-8').read()
        assert 'ND.avec_feuilles_apres(M, racine)' in src, nom
