"""758 : « Demande à l'algo » (basket privé) — étude de calibration et page."""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_questions as EQ  # noqa: E402
import previsions as P  # noqa: E402

HTML = (R / 'algo/basket.html').read_text(encoding='utf-8')
T = [[0, 5, *[-4 + 8 * k / 48 for k in range(49)]], [5, 99, *[-8 + 16 * k / 48 for k in range(49)]]]


def test_regle_ecrite_avant():
    s = (R / 'basket/etude_questions.py').read_text(encoding='utf-8')
    assert "RÈGLE (écrite ici AVANT tout calcul" in s and 'UNE SEULE FOIS sur 2021-22 → 2025-26' in s
    assert 'au plus de 3 points' in s


def test_p_au_moins():
    p = [EQ.p_au_moins(T, 10, n) for n in range(0, 25)]
    assert all(a >= b for a, b in zip(p, p[1:]))                 # décroît avec N
    assert abs(EQ.p_au_moins(T, 10, 10.5) - 0.5) < 0.02            # seuil 10 → x = 0 → médiane
    assert 0 <= min(p) and max(p) <= 1 and p[0] > 0.97 and p[-1] < 0.03


def test_questions_calibrees():
    Q = P.questions_calibrees()
    etude = json.loads((R / 'basket/etude_questions.json').read_text(encoding='utf-8'))
    attendues = {k for k, v in etude['joueurs'].items() if v['fiabilite']['calibree']}
    assert set(Q) == attendues and 'points' in Q and 'interceptions' not in Q
    assert all(len(t) == 51 for tab in Q.values() for t in tab)
    assert not any(v.get('retenu') for k, v in etude['equipes'].items() if not k.startswith('prolongation'))


def test_page_demande():
    for x in ('data-v="demande"', 'data-o="demande"', 'function pAuMoins', 'function blocDemande', 'function vueDemande',
              'Qui gagne ?', "s'il joue", '8 fois sur 10', "n'est pas encore assez fiable"):
        assert x in HTML, x
    bas = HTML.lower()
    for mot in ('cote ', 'cotes', 'marché', 'pinnacle', 'parier', 'bet', 'betting'):   # 764 : page bilingue (over, under : de l'anglais ordinaire)
        assert not re.search(r'(?<![a-zà-ÿ])' + mot + r'(?![a-zà-ÿ])', bas.replace('cote juste', '').replace('this site gives no betting advice. sports betting is for adults only', '')), mot   # 763 : la cote juste, comme au tennis


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_egal_python(tmp_path):
    m = re.search(r'const QS = .*?\n(function pAuMoins\(.*?\n})', HTML, re.S)
    js = m.group(0) + f'\nconst T = {json.dumps(T)};\nconsole.log(JSON.stringify([0,3,8,10,11,14,20,30].map(n => pAuMoins(T, 10, n)).concat([pAuMoins(T, 2, 3)])));'
    f = tmp_path / 'q.js'
    f.write_text(js, encoding='utf-8')
    r = subprocess.run(['node', str(f)], capture_output=True, text=True, check=True)
    js_v = json.loads(r.stdout)
    py_v = [EQ.p_au_moins(T, 10, n) for n in (0, 3, 8, 10, 11, 14, 20, 30)] + [EQ.p_au_moins(T, 2, 3)]
    assert all(abs(a - b) < 1e-9 for a, b in zip(js_v, py_v)), (js_v, py_v)


def test_choix_du_match_760():
    for x in ('data-dmgo="', 'class="ask"', '💬 Demander', 'data-dmliste="1"', '‹ Autres matchs', 'id="qd"', "'Demain'",
              "if (b.dataset.v === 'demande') E.dm = null", "for (const id of ['q', 'qj', 'qd'])"):
        assert x in HTML, x
    assert 'id="dmm"' not in HTML                              # l'ancienne liste déroulante des matchs a disparu
    assert '100 - Math.round(p)' in HTML                       # 94 % + 6 %, plus 94 % + 7 %
