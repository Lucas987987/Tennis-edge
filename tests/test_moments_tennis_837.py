# -*- coding: utf-8 -*-
"""Paquet 837 — tennis : après un 1er set perdu / gagné, au set décisif, contre le top 20/50/100 (pages et direct)."""
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402

I = (R / 'algo/index.html').read_text(encoding='utf-8')


def _r(jour, g, score):
    return {'jour': jour, 'g': g, 'score': score}


def test_lire_moments():
    a, b, c = 'aaa', 'bbb', 'ccc'
    R_ = {frozenset((a, b)): [_r('2026-03-01', a, '4-6 6-3 6-2'),        # a perd le 1er set, gagne au set décisif
                              _r('2026-04-01', b, '6-3 6-4'),            # b gagne en 2 sets
                              _r('2026-05-01', a, '6-4 2-1'),            # abandon : écarté
                              _r('2025-05-01', a, '6-4 6-4')],           # autre saison : écartée
          frozenset((a, c)): [_r('2026-06-01', c, '6-7 6-4 3-6 7-5 6-4')]}  # 2 sets gagnants sur 5 pour a : c gagne au 5e
    M = P.lire_moments(R_, {b: {'cl': {'rang': 15}}, c: {'cl': {'rang': 80}}})
    assert M[a]['an'] == '2026'
    assert M[a]['s1p'] == [2, 1] and M[a]['s1g'] == [1, 0] and M[a]['dec'] == [2, 1]
    assert M[a]['top'] == {'20': [2, 1], '50': [2, 1], '100': [3, 1]}
    assert M[b]['s1g'] == [2, 1] and M[c]['s1p'] == [1, 1] and M[c]['dec'] == [1, 1]


def test_pages():
    src = (R / 'scripts/pages_seo.py').read_text(encoding='utf-8')
    assert '{bloc_pression(nom, L)}{bloc_moments(nom, L)}' in src and '{cmp_html}{bloc_moments_cles(h, a, L)}' in src
    assert "_ecrire(dossier, 'moments.json'" in src and 'MOMENTS.update(lire_moments(RENCONTRES, PROFILS))' in src


def test_direct_js():
    i, j = I.index('let MOMENTS_J = null;'), I.index('function pctLive(m, r){')
    sf = re.search(r'function setFini\(g,o,dernierTb\)\{[^\n]*\}', I).group(0)
    code = (f"let L='fr'; const tx=(a,b)=>a; const esc=x=>String(x); const court=n=>String(n).split(' ').slice(-1)[0];\n{sf}\n{I[i:j]}\n"
            "MOMENTS_J={'arthur fils':[25,8,35,34,17,14,2026],'ugo humbert':[22,1,34,28,22,7,2026]};"
            "const m={home:'Arthur Fils',away:'Ugo Humbert',simulation:{sets_gagnants:2}};"
            "console.log(momentsLive(m,{x:{score_home:{sets:[4,2]},score_away:{sets:[6,1]}}}));"
            "console.log(momentsLive(m,{x:{score_home:{sets:[4,6,1]},score_away:{sets:[6,3,1]}}}));"
            "console.log(JSON.stringify(momentsLive(m,{x:{score_home:{sets:[3]},score_away:{sets:[2]}}})));")
    out = subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout.splitlines()
    assert 'Fils a perdu le 1er set' in out[0] and '8 victoires sur 25' in out[0] and '28 victoires sur 34' in out[0]
    assert 'Set décisif' in out[1] and 'Fils 14 victoires sur 17' in out[1]
    assert out[2] == '""'
