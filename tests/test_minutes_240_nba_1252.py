# 1252 (31/12/2026, Lucas : « 5 joueurs sur le terrain pendant 48 minutes… le total n'est pas bon ») : l'étude des 240 minutes
import json
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'basket' / 'nba'))
import etude_minutes_240_nba as T  # noqa: E402


def test_regles_figees():
    assert T.CIBLE == 240.0 and T.SEUIL_BANC == 20.0 and T.P1 == (2023,) and T.P2 == (2024, 2025)
    assert T.GAIN_MIN_PCT == 1.0 and T.SEUIL_Z == 3.0


def test_corrections():
    m = [36, 34, 30, 30, 28, 24, 20, 18, 12, 10, 8, 4]        # 254 minutes
    v1 = T.corriger(m, 'V1')
    assert abs(v1.sum() - 240) < 1e-9 and abs(v1[0] / v1[-1] - 9) < 1e-9
    v2 = T.corriger(m, 'V2')
    assert abs(v2.sum() - 240) < 1e-9 and list(v2[:7]) == [36, 34, 30, 30, 28, 24, 20]   # titulaires intacts
    assert (v2 >= 0).all()
    assert list(T.corriger([30] * 7, 'V2')) == [30] * 7       # 210 minutes : rien ne change en V2
    assert abs(T.corriger([30] * 7, 'V1').sum() - 240) < 1e-9


def test_verdict_publie():
    d = json.loads((RACINE / 'basket' / 'nba' / 'etude_minutes_240_nba.json').read_text(encoding='utf-8'))
    assert d['verdict']['retenue'] is None and d['verdict']['stats_avec_minutes_corrigees'] == []
    assert d['total_prevu']['moyenne'] > 240                   # le constat de Lucas : le total prévu dépasse 240
    for v in ('V1', 'V2'):
        assert d['variantes'][v]['stats']['minutes']['tout']['gain_pct'] < 0
