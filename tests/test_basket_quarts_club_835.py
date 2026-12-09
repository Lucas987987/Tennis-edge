# -*- coding: utf-8 -*-
"""Paquet 835 — mène / mené à la fin de chaque quart-temps, club par club ; et la fin de match en direct (période 0)."""
import gzip
import json
import os
import pathlib
import sys
import tempfile

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'basket'))
import previsions as P  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def _brut(dossier, saison, matchs):
    res, fe = [], {}
    for i, (dom, ext, pd, pe, q_dom, q_ext) in enumerate(matchs, 1):
        res.append({'played': 'true', 'gamenumber': str(i), 'homecode': dom, 'awaycode': ext, 'homescore': str(pd), 'awayscore': str(pe)})
        cum = lambda q: {f'Quarter{k + 1}': str(sum(q[:k + 1])) for k in range(4)}
        fe[str(i)] = {'EndOfQuarter': [cum(q_dom), cum(q_ext)]}
    with gzip.open(os.path.join(dossier, f'{saison}.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump({'saison': saison, 'resultats': res, 'feuilles': fe}, f)


def test_menes_quarts():
    with tempfile.TemporaryDirectory() as d:
        # A mène après Q1 (25-20) et gagne ; B mène après Q1 (22-18) mais perd ; feuille fausse (total ≠ résultat) ignorée
        _brut(d, 'E2026', [('AAA', 'BBB', 90, 80, [25, 20, 25, 20], [20, 20, 20, 20]),
                           ('BBB', 'AAA', 70, 75, [22, 18, 15, 15], [18, 20, 17, 20]),
                           ('AAA', 'BBB', 99, 1, [25, 20, 25, 20], [20, 20, 20, 20])])
        _brut(d, 'E2015', [('AAA', 'BBB', 80, 90, [10, 20, 20, 30], [20, 20, 20, 30])])
        Q = P.menes_quarts(d, 2026)
    a, b = Q['E:AAA'], Q['E:BBB']
    assert a['s'][0] == [1, 1, 1, 1] and b['s'][0] == [1, 0, 1, 0]          # [menait, gagnés, mené, gagnés] fin du 1er quart
    assert a['t'][0] == [1, 1, 2, 1] and b['t'][0] == [2, 1, 1, 0]          # + la saison 2015 (A mené 10-20, perd)
    assert P.menes_quarts('/nexiste/pas', 2026) == {}


def test_page_club_et_direct():
    assert 'function phraseQt(m, c, qn, mene)' in B and "return gen + lignesClubsQt(m, qn, a > b ? 'dom' : 'ext');" in B
    assert "⏱️ Quand il mène, quand il est mené" in B and '${der}${qm}${qt}${mom}' in B
    assert 'const qDirect = d =>' in B and B.count('const finDirect') == 1
    assert "(qDirect(d) >= 4 && /^0?0:00/.test(String(d.t || '')))" in B and "const q = qq || 1" in B
