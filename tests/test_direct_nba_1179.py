"""1179 : direct NBA (modèle 810 adapté : 48 minutes, 6 fautes, sans « sur le terrain »), appris sur 2021-22 → 2024-25,
jugé une fois sur 2025-26. La page (pDirect810) doit rendre le même % que le Python."""
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
import etude_direct_nba as DN  # noqa: E402


def test_1179_verdict_et_modele():
    d = json.load(open(DN.SORTIE, encoding='utf-8'))
    assert d['paquet'] == 1179 and d['regle'].startswith('RÈGLE')
    for st, v in d['stats'].items():
        j = v['jugement']
        assert j['verifie'] is bool(j['calibree'] and j['cas'] >= DN.SEUIL_CAS)
        assert (st in d['verifie']) is j['verifie']
    M = DN.modele_page()
    assert M['min'][2] == 0.0 and M['min'][6:] == [48.0, 6, 3.0, 2] and set(M['stats']) == set(d['verifie'])


def test_1179_reconstruction():
    T = {'1': 'Jump Shot', '2': 'Defensive Rebound', '3': 'Substitution', '4': 'Personal Foul', '5': 'Shooting Foul Technical'}
    box = {'A': [['p1', 'x', 1], ['p2', 'y', 0]], 'B': [['q1', 'z', 1]]}
    pm = {'j': [[1, '11:00', 'A', ['p1', 'p2'], 1, 3, 3, 0, 0, 0, 3], [1, '10:00', 'B', ['q1'], 2, 0, 3, 0],
                [1, '9:00', 'A', ['p2', 'p1'], 3, 0, 3, 0], [1, '8:00', 'A', ['p2'], 4, 0, 3, 0], [1, '7:00', 'A', ['p2'], 5, 0, 3, 0]]}
    rec, ec = DN.reconstruire(pm, T, box)
    i0 = rec['p1']['inst'][0]                                    # Q1 6:00 : 6 minutes écoulées
    assert i0[2] == 3 and i0[5] == 1 and abs(i0[0] - 3.0) < 1e-9
    i2 = rec['p2']['inst'][0]
    assert i2[4] == 1 and i2[1] == 1 and abs(i2[0] - 3.0) < 1e-9    # la faute technique ne compte pas
    assert rec['q1']['inst'][0][3] == 1 and ec[0] == 3


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_1179_page_egale_python(tmp_path):
    html = open(os.path.join(R, 'algo', 'basket.html'), encoding='utf-8').read()
    def f(nom):
        return re.search(r'function ' + nom + r'\(.*?\n}', html, re.S).group(0)
    r810 = re.search(r'const R810 = \[[^\]]*\];', html).group(0)
    M = DN.modele_page()
    cas = [(st, 2.0, 22.0, 30.0, 18.0, 6.0, 2, 4, 0.75) for st in M['stats']] + [('points', 9.0, 20.0, 34.0, 20.0, 10.0, 3, 12, 0.5)]
    js = r810 + '\n' + '\n'.join(f(n) for n in ('minRestantes810', 'attendu810', 'lireTable810', 'pDirect810')) + '\n'
    js += 'const M = ' + json.dumps(M) + ';\nconst C = ' + json.dumps(cas) + ';\n'
    js += ('console.log(JSON.stringify(C.map(([st, cur, s0, m0, mj, n, fa, e, r]) => '
           'pDirect810(M.min, M.stats[st], st, cur + n, s0, m0, cur, mj, fa, 0, e, r, 2))));')
    (tmp_path / 't.js').write_text(js, encoding='utf-8')
    out = json.loads(subprocess.run(['node', str(tmp_path / 't.js')], capture_output=True, text=True, check=True).stdout)
    P = M['min']
    Pm = [P[0], P[1], P[3], P[4], P[5]]
    for (st, cur, s0, m0, mj, n, fa, e, r), pj in zip(cas, out):
        a = lambda v: np.array([float(v)])  # noqa: E731
        mr = DN.v_minutes_restantes(Pm, a(m0), a(mj), a(r), a(fa), a(e))
        mu = DN.v_attendu(M['stats'][st]['p'], a(s0), a(m0), a(cur), a(mj), a(r), mr)
        k = DN.R_INST.index(r)
        pp = DN.v_p(M['stats'][st], mu, a(n), np.array([k]))[0]
        assert abs(pp - pj) < 1e-9, (st, pp, pj)
