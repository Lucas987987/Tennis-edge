# 1251 (31/12/2026, Lucas : « Lance l'étude ») : l'écart victoires réelles − attendues (NBA), règles écrites avant
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'basket' / 'nba'))
import etude_residu_nba as R  # noqa: E402


def _m(s, d, e, pd, pe, prol=0):
    return {'saison': s, 'dom': d, 'ext': e, 'pd': pd, 'pe': pe, 'prol': prol, 'type': 'reguliere'}


def test_regles_figees():
    assert R.APPRENTISSAGE == (2015, 2020) and R.P1 == (2021, 2023) and R.P2 == (2024, 2025) and R.MIN_MATCHS == 5
    assert R.VARIANTES == {'A': {'n': 10, 'serres': False}, 'B': {'n': 20, 'serres': False}, 'C': {'n': 10, 'serres': True}}


def test_ecarts_sans_avenir():
    M = [_m(2021, 'A', 'B', 100, 90) for _ in range(6)] + [_m(2021, 'A', 'B', 90, 100)]
    E = R.ecarts(M, [0.5] * 7, 10, False)
    assert E[4, 0] == 0.0                         # 4 matchs joués avant : moins de 5, écart 0
    assert abs(E[5, 0] - 5 * 0.5 / 10) < 1e-9 and abs(E[5, 1] + 0.25) < 1e-9   # que des matchs d'avant
    S = R.ecarts(M, [0.5] * 7, 10, True)          # aucun match serré : tout compte 0
    assert S[6, 0] == 0.0


def test_production_decalage(tmp_path):
    M = [_m(2026, 'A', 'B', 100, 90) for _ in range(10)]
    d = R.decalage_courant(M, [0.5] * 10, 2026, 'A', 'B', (20, False, 0.36))
    assert abs(d - 0.36 * (10 * 0.5 / 20 - (-10 * 0.5 / 20))) < 1e-9
    assert R.decalage_courant(M, [0.5] * 10, 2026, 'A', 'B', None) == 0.0
    assert R.decaler(50.0, 0.0) == 50.0 and R.decaler(50.0, 0.18) == 54.5
    (tmp_path / 'basket' / 'nba').mkdir(parents=True)
    (tmp_path / 'basket' / 'nba' / 'etude_residu_nba.json').write_text(json.dumps({'verdict': {'retenue': None}}))
    assert R.reglage_retenu(str(tmp_path)) is None
    (tmp_path / 'basket' / 'nba' / 'etude_residu_nba.json').write_text(json.dumps({'verdict': {'retenue': 'B'}, 'variantes': {'B': {'beta': 0.36}}}))
    assert R.reglage_retenu(str(tmp_path)) == (20, False, 0.36)


def test_verdict_publie_et_branche():
    d = json.loads((RACINE / 'basket' / 'nba' / 'etude_residu_nba.json').read_text(encoding='utf-8'))
    k = d['verdict']['retenue']
    if k:
        v = d['variantes'][k]
        assert all(v[p]['gain_log_loss'] > 0 and v[p]['gain_brier'] > 0 for p in ('p1', 'p2'))
    s = (RACINE / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    assert "p_pub = RES.decaler(p_pub, d_1251)" in s and "'r1251': round(float(d_1251 or 0.0), 6)" in s
    assert 'const d1251 = typeof e.r1251' in (RACINE / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')


def test_worker_rejoue_le_decalage(tmp_path):
    if not shutil.which('node'):
        pytest.skip('node absent')
    f = tmp_path / 't.mjs'
    f.write_text("import { recalerNBA } from '" + str(RACINE / 'workers' / 'algo' / 'worker.js') + "';\n"
                 "const e = { mu0: 0, pente: 0.1, beta: [0, 0, 0], joueurs: {}, absents: [], incertains: [] };\n"
                 "const a = recalerNBA(e, [], [], false), b = recalerNBA({ ...e, r1251: 0.18 }, [], [], false);\n"
                 "console.log(JSON.stringify([a.p, b.p]));\n", encoding='utf-8')
    r = subprocess.run(['node', str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    assert json.loads(r.stdout) == [50, 54.5]
