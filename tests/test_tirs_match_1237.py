"""1237 : les tirs du match (basket) — la règle des zones de la page est celle de basket/zones_tir.py (même panier recalé),
la carte n'apparaît que si la géométrie est vérifiée, et aucun % ni aucune cote n'y est montré."""
import json
import pathlib
import random
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import zones_tir as ZT  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def _js(points, comp, calage):
    debut = B.index('const GEO1237 = ')
    fin = B.index('function carteTirs1237(')
    code = ('const D = {zones_tir: {%s: {ok: true, verif: %s}}};\n' % (json.dumps(comp), json.dumps({'calage': calage} if calage else {}))
            + B[debut:fin] + '\nconst G = geo1237(%s);\nconsole.log(JSON.stringify(%s.map(p => zone1237(G, p[0], p[1], p[2]))));'
            % (json.dumps(comp), json.dumps(points)))
    return json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)


def test_memes_zones_que_la_saison():
    g = random.Random(7)
    for comp, cal, (lo, hi, ylo, yhi) in (('N', None, (-5, 55, -12, 50)), ('N', {'hx': 25.25, 'hy': 6.5}, (-5, 55, -12, 50)),
                                          ('E', None, (-900, 900, -400, 1500)), ('U', {'hx': 10.0, 'hy': -20.0}, (-900, 900, -400, 1500))):
        pts = [[round(g.uniform(lo, hi), 2), round(g.uniform(ylo, yhi), 2), g.choice((2, 3))] for _ in range(3000)]
        ZT._CALAGE.clear()
        if cal:
            ZT._CALAGE[comp] = cal
        attendu = [ZT.zone(comp, x, y, v) for x, y, v in pts]
        ZT._CALAGE.clear()
        assert _js(pts, comp, cal) == attendu, comp


def test_carte_et_route():
    c = B[B.index('function carteTirs1237('):B.index('function carteStats1235(')]
    assert '!Z || !Z.ok' in c and 'f.ti' in c and 'data-ti=' in c
    assert not re.search(r'(?i)cote(?! juste)|marché|pinnacle|\bvalue\b|bookmaker', c.replace('Object.values', ''))
    assert 'carteStats1235(m, dir || dirF, filmDe(m)) + carteTirs1237(m, filmDe(m))' in B
    assert "closest('[data-ti]')" in B
    w = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
    assert 'live.euroleague.net/api/Points?gamecode=' in w and 'corps.dr = f.dr' in w and 'corps.ti = A.T' in w
