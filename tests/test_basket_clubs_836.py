# -*- coding: utf-8 -*-
"""Paquet 836 — club par club : quart-temps, matchs serrés, remontées, séries, face-à-face, l'algo et le club."""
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
    for i, (date, dom, ext, pd, pe, q_dom, q_ext) in enumerate(matchs, 1):
        res.append({'played': 'true', 'gamenumber': str(i), 'homecode': dom, 'awaycode': ext, 'homescore': str(pd), 'awayscore': str(pe), 'date': date})
        cum = lambda q: {f'Quarter{k + 1}': str(sum(q[:k + 1])) for k in range(4)}
        fe[str(i)] = {'EndOfQuarter': [cum(q_dom), cum(q_ext)]}
    with gzip.open(os.path.join(dossier, f'{saison}.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump({'saison': saison, 'resultats': res, 'feuilles': fe}, f)


def test_stats_clubs():
    with tempfile.TemporaryDirectory() as d:
        _brut(d, 'E2026', [('Oct 10, 2026', 'AAA', 'BBB', 80, 78, [15, 20, 25, 20], [25, 20, 15, 18]),     # A mené de 10 après Q1, gagne de 2
                           ('Oct 17, 2026', 'BBB', 'AAA', 90, 70, [20, 20, 25, 25], [22, 18, 15, 15])])    # A mène de 2 après Q1, perd
        _brut(d, 'E2015', [('Oct 10, 2015', 'AAA', 'BBB', 70, 80, [20, 20, 15, 15], [20, 20, 20, 20])])
        C, Du = P.stats_clubs(d, 2026)
    a = C['E:AAA']
    assert a['qm_n'] == 2 and a['qm'] == [-4.0, -1.0, 0.0, -4.0]     # quarts : (−10 + 2)/2, (0 − 2)/2, (10 − 10)/2, (2 − 10)/2
    assert a['serres'] == {'s': [1, 1], 't': [1, 1]}
    assert a['remontee'][0] == 10 and a['remontee'][2] == 'BBB' and a['perdu'][0] == 2
    f = P.face_a_face(Du, 'E', 'AAA', 'BBB')
    assert f['n'] == 3 and f['v'] == 1 and f['der'][0][2:] == [70, 90] and f['der'][0][1] == 0
    assert P.face_a_face(Du, 'E', 'AAA', 'BBB', avant='2026-10-17')['n'] == 2


def test_page():
    for x in ('function carteFaceAFace(m)', 'function algoEtClub(comp, code)', 'function phraseSerie(m, c)', 'function phraseQuartsForts(m)',
              'function phraseSerres(m)', 'function lignesDirect836(m, qn, c)', "📊 Quart-temps par quart-temps", "🤏 Dans les moments serrés"):
        assert x in B, x
    assert "${m.comp !== 'N' ? carteFaceAFace(m) : ''}${ong}${corps}" in B
    assert '${prochain}${der}${qm}${qt}${mom}${algoEtClub(comp, code)}${joueurs}' in B
