# -*- coding: utf-8 -*-
"""867 (11/12/2026, Lucas : « Oui fait le ») — un match terminé garde sa courbe du % jeu après jeu, ses moments clés et
ses points : le point par point définitif est demandé une fois (gardé par le worker), plus toutes les 25 s."""
import pathlib
import re

R = pathlib.Path(__file__).resolve().parents[1]


def test_points_du_match_termine():
    h = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    f = re.search(r'function chargerPoints\(\)\{.*?\n\}', h, re.S).group(0)
    assert 'r = LIVE.par_uid[uid] || LIVE.vus[uid]' in f                   # direct ou liste des terminés
    assert "if (!enDirect && LIVE.pointsFinal[uid]) return;" in f           # définitif : plus aucune requête
    assert '(enDirect || !LIVE.points[uid] ? 25000 : 120000)' in f
    assert 'if (o.final && !enDirect) LIVE.pointsFinal[uid] = true;' in f
    assert 'points: {}, pointsFinal: {}, cal: {},' in h
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "connu && connu.final ? STATS_FINAL_TTL_MS" in w                 # le worker garde la feuille définitive
