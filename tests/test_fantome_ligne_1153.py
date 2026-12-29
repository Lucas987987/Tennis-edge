"""1153 : le point hebdomadaire du fantôme NBA lit ses chiffres d'ensemble dans le journal (jamais un % de match)."""
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import fantome_nba as F  # noqa: E402
import modele_nba as V  # noqa: E402


def test_1153_ligne_bilan():
    rng = np.random.default_rng(1153)
    suivi = {}
    for i in range(150):
        p = float(rng.uniform(25, 85))
        dom = rng.uniform() < p / 100
        suivi[f'm{i}'] = {'debut': '2026-12-20T01:00Z', 'p_vivant': p, 'p_elo': 60.0, 'pd': 110 if dom else 100, 'pe': 100 if dom else 110}
    b = V.bilan_fantome_nba(suivi)
    l = F.ligne_bilan('vivant', b)
    assert l.startswith('Fantôme NBA · vivant : 150 matchs · gain sur l\'Elo ')
    assert 'erreur type' in l and 'calibration moyenne' in l and 'pire tranche (≥ 20 matchs)' in l
    import re
    assert not re.search(r'\d+[.,]\d+ ?%', l) and ' : annoncé ' in l and 'vainqueurs ' in l
    assert F.ligne_bilan('vivant', {'n': 0, 'verdict': 'en cours (0/1000 matchs)'}) == 'Fantôme NBA · vivant : aucun match jugé'


def test_1153_lignes_imprimees():
    s = (R / 'basket/nba/fantome_nba.py').read_text(encoding='utf-8')
    assert "print(ligne_bilan('vivant', doc['bilan']['vivant'])" in s
    assert "print(ligne_bilan('vivant + absences', doc['bilan']['vivant_absences'])" in s
