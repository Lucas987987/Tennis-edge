# 1253 (31/12/2026) : l'écart victoires réelles − attendues, EuroLeague et EuroCup jugées à part
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'basket'))
sys.path.insert(0, str(RACINE / 'basket' / 'nba'))
import etude_residu_europe as RE  # noqa: E402


def test_regles():
    assert RE.APPRENTISSAGE == (2008, 2020) and RE.P1 == (2021, 2023) and RE.P2 == (2024, 2025) and RE.COMPS == ('E', 'U')
    assert RE.RN.VARIANTES['A'] == {'n': 10, 'serres': False}


def test_verdicts_et_branchement():
    d = json.loads((RACINE / 'basket' / 'etude_residu_europe.json').read_text(encoding='utf-8'))['competitions']
    for c, v in d.items():
        k = v['verdict']['retenue']
        if k:
            x = v['variantes'][k]
            assert all(x[p]['gain_log_loss'] > 0 and x[p]['gain_brier'] > 0 for p in ('p1', 'p2')), c
        assert (RE.reglage_retenu(c) is None) == (k is None)
    s = (RACINE / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    assert 'd_1253 = RE.decalage_courant(tout, PB_1253' in s and "REG_1253 = {c: RE.reglage_retenu(c) for c in ('E', 'U')}" in s


def test_decalage_ne_lit_que_les_matchs_joues():
    m = lambda d, e, pd, pe, fut=False: {'comp': 'E', 'saison': 2026, 'dom': d, 'ext': e, 'pd': pd, 'pe': pe, 'futur': fut}
    tout = [m('A', 'B', 90, 80) for _ in range(6)] + [m('A', 'B', 0, 0, True)]
    P = [0.5] * 6 + [None]
    d = RE.decalage_courant(tout, P, 'E', 2026, 'A', 'B', (10, False, -0.44))
    assert abs(d - (-0.44) * (6 * 0.5 / 10 - (-6 * 0.5 / 10))) < 1e-9
    assert RE.decalage_courant(tout, P, 'U', 2026, 'A', 'B', (10, False, -0.44)) == 0.0
