"""847 (10/12/2026, Lucas : « logo en haut à gauche qui ne fonctionne pas » ; « sur la page joueur NBA, la stat PIR est à
0, et je ne sais même pas ce que c'est ») : le worker servait seulement /mascotte/<lettres>.svg (logo-duo refusé) ;
en NBA, l'évaluation NBA (ÉVAL) remplace le PIR absent des feuilles, et la page explique les deux."""
import glob
import json
import os
import re
import subprocess

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
H = open(os.path.join(R, 'algo', 'basket.html'), encoding='utf-8').read()


def test_tout_dessin_reference_est_servi():
    motif = re.compile(re.search(r'export const MASCOTTE = /(.*?)/;', W).group(1).replace('\\/', '/'))
    sources = glob.glob(os.path.join(R, 'algo', '*.html')) + [os.path.join(R, *c) for c in (
        ('scripts', 'pages_seo.py'), ('basket', 'pages_basket.py'), ('basket', 'nba', 'pages_nba.py'),
        ('tennis_de_table', 'pages_tt.py'), ('badminton', 'pages_badminton.py'))]
    vus = set()
    for f in sources:
        vus |= set(re.findall(r'/mascotte/[A-Za-z0-9_.-]+\.svg', open(f, encoding='utf-8').read()))
    assert '/mascotte/logo-duo.svg' in vus
    for c in vus:
        assert motif.match(c), c
        assert os.path.exists(os.path.join(R, 'algo', c.lstrip('/'))), c


def test_evaluation_nba_calculee():
    i = H.index('function evalDe(')
    f = H[i:H.index('\n}\n', i) + 2]
    stats = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
             'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
    code = (f"const D = {{stats: {json.dumps([{'cle': k} for k in stats])}}};\n"
            "const iStat = k => D.stats.findIndex(s => s.cle === k);\n" + f +
            # Duncan Robinson 05/12 : 10 pts, 3/4 à 2 pts, 1/5 à 3 pts, 1/1 LF, 3 reb, 2 passes, 1 int, 0 ctr, 1 perte
            "\nconst g = ['2026-12-05','BOS','D',30,10,3,4,1,5,1,1,0,3,3,2,1,1,0,2,null,null];\n"
            "console.log(JSON.stringify([evalDe('N', g, 3), evalDe('E', g, 3), evalDe('N', g.map((x, i) => i === 5 ? null : x), 3)]));")
    with open('/tmp/_847.js', 'w', encoding='utf-8') as fh:
        fh.write(code)
    r = subprocess.run(['node', '/tmp/_847.js'], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # 10 + 3 + 2 + 1 + 0 − (9 − 4) − (1 − 1) − 1 = 10
    assert json.loads(r.stdout) == [10, None, None]


def test_page_explique_et_nomme():
    assert "const labEval = comp => comp === 'N' ? tx('ÉVAL', 'EFF') : 'PIR';" in H
    assert "C'est quoi le PIR ?" in H and 'Performance Index Rating' in H and '${AIDE_EVAL()}' in H
    assert '<small>PIR</small>' not in H and '${labEval(j.comp)}' in H
