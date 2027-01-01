# 1254 (31/12/2026) : la « chance de jouer » des joueurs NBA montrés, règles écrites avant
import json
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'basket' / 'nba'))
import etude_chance_jouer_nba as CJ  # noqa: E402


def test_regles():
    assert CJ.APPRENDRE == (2021, 2022) and CJ.P1 == (2023,) and CJ.P2 == (2024, 2025)
    assert CJ.MIN_TRANCHE == 200 and CJ.ECART_MAX == 3.0


def test_calibration_et_modele():
    p = np.array([0.15] * 300 + [0.85] * 300)
    y = np.array([0.0] * 255 + [1.0] * 45 + [1.0] * 255 + [0.0] * 45)
    c = CJ.calibration(p, y)
    assert c['calibree'] and c['pire_ecart_pts'] == 0.0
    assert not CJ.calibration(np.array([0.15] * 300), np.array([1.0] * 300))['calibree']
    assert 0 < CJ.chance([0, 1, 0, 0, 0, 0], 1.0, True, 30, False) < 1


def test_verdict_publie_et_non_branche():
    d = json.loads((RACINE / 'basket' / 'nba' / 'etude_chance_jouer_nba.json').read_text(encoding='utf-8'))
    ok = all(v['bat_le_temoin'] and v['calibration']['calibree'] for v in d['periodes'].values())
    assert d['verdict']['affichee'] is ok
    if not ok:
        assert 'chance_jouer' not in (RACINE / 'algo' / 'basket.html').read_text(encoding='utf-8')
