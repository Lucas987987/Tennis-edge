# -*- coding: utf-8 -*-
"""Paquet 720 : les deux % d'un match font toujours 100 (Burel 50 % – Falei 51 % le 06/12/2026)."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))

CAS = [i / 1000 for i in range(1, 1000)] + [0.495, 0.505, 0.485, 0.515, 0.125, 0.875, 0.005, 0.995]


def test_python_pages_et_x():
    import pages_seo as S
    import post_x_tennis as X
    for p in CAS:
        a, b = int(S.pc(p).split()[0]), int(S.pc(1 - p).split()[0])
        assert a + b == 100, p
        a, b = int(X.pc(p).split()[0]), int(X.pc(1 - p).split()[0])
        assert a + b == 100, p
    assert S.pc(0.495) == '50 %' and S.pc(0.505) == '50 %'


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_site_et_pages():
    html = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    m = re.search(r'function r100\(p\)\{.*?\n.*?\}', html, re.S)
    assert m and 'r100(p)' in html[html.index('function pc0'):html.index('function pc0') + 120]
    assert html.count("const pct = v => r100(v) + '") == 3 and 'Math.round(p*100)' not in html[html.index('function pc0'):html.index('function pc0') + 120]
    seo = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    i = seo.index('"function pc(v){var x=')
    pc_seo = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', seo[i:seo.index('\n', seo.index('\n', i) + 1)]))
    js = m.group(0) + '\nvar fr=true;' + pc_seo + """
const C=%s; let bad=[];
for (const p of C){ if (r100(p)+r100(1-p)!==100) bad.push(['r100',p]);
  if (parseInt(pc(p))+parseInt(pc(1-p))!==100) bad.push(['pc',p]); }
console.log(JSON.stringify({bad, a:r100(0.495), b:r100(0.505)}));""" % json.dumps(CAS)
    out = subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=30)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['bad'] == [] and r['a'] == 50 and r['b'] == 50, (r, out.stderr)
