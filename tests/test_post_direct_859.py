"""859 : le bouton « 🔴 Post X · en direct » du basket (administrateur), et son texte.

Règle : seulement pendant un match en direct (pas encore fini) ; le score et le moment, le % de l'algo avant le match,
la stat d'équipe la plus nette, le meilleur marqueur et ses points attendus, le repère de fin de quart-temps ; version
courte ≤ 280 signes comptés par X ; aucun mot interdit."""
import json
import os
import shutil
import subprocess

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()
BLOC = PAGE[PAGE.index('const PX = { mode: null'):PAGE.index('function pxBoutonsListe() {')]


def test_branchements():
    assert 'data-px="direct">🔴 Post X · en direct</button>' in BLOC
    assert "const enDirect = etat(m) === 'live' && DIRECT[m.id] && !finDirect(DIRECT[m.id]);" in BLOC
    assert "PX.mode === 'direct' && m ? pxDirect(m, c)" in PAGE and "b.dataset.px === 'direct'" in PAGE
    assert "direct: 'Post X · en direct'" in PAGE


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_texte():
    stats = ['minutes', 'points']
    m = {'id': 'E2026_142', 'comp': 'E', 'statut': 'a_venir', 'p_dom': 75.0, 'score_dom': 86.0, 'score_ext': 78.0,
         'dom': {'code': 'ULK', 'nom': 'FENERBAHCE TARFIN ISTANBUL'}, 'ext': {'code': 'IST', 'nom': 'ANADOLU EFES ISTANBUL'},
         'joueurs': {'dom': [{'id': 'E:P1', 'nom': 'CLYBURN, WILL', 's': {'points': [10.2, 4, 17, 0]}}],
                     'ext': [{'id': 'E:P2', 'nom': 'PAYNE, CAMERON', 's': {'points': [14.0, 6, 22, 0]}}]}}
    eq_a = [66, 12, 25, 11, 27, 9, 10, 0, 0, 28, 16, 6, 6, 2, 12]
    eq_b = [52, 12, 25, 7, 22, 7, 8, 0, 0, 30, 14, 1, 12, 4, 11]
    d = {'a': 66, 'b': 52, 'q': 3, 't': '00:00', 'quarts': [[21, 16], [20, 22], [25, 14]], 'eq': [eq_a, eq_b],
         'joueurs': {'P1': [20, 12], 'P2': [18, 9]}}
    stub = f"""
const document = {{addEventListener() {{}}}};
const tx = (f, e) => f, esc = s => String(s), nq = s => ({{'FENERBAHCE TARFIN ISTANBUL': 'Fenerbahçe', 'ANADOLU EFES ISTANBUL': 'Anadolu Efes'}})[s] || s;
const nomJ = n => {{ const p = String(n).split(','); return p.length > 1 ? (p[1].trim() + ' ' + p[0].trim()).toLowerCase().replace(/(^|\\s)\\S/g, c => c.toUpperCase()) : n; }};
const titre = s => s, COMP = {{E: 'EuroLeague', U: 'EuroCup', N: 'NBA'}}, STATS = {json.dumps(stats)};
const iStat = k => STATS.indexOf(k), pidDe = id => String(id).split(':').pop(), etat = m => 'live';
const DIRECT = {{'E2026_142': {json.dumps(d)}}};
const qDirect = d => d.q, finDirect = d => false, tempsDirect = d => [3, 0.25], scoreFin = (m, d) => [87.4, 74.6];
const D = {{matchs: [], equipes: {{'E:IST': {{qt: {{s: [[0,0,0,0],[0,0,7,0],[0,0,6,0]], t: [[0,0,0,0],[0,0,0,0],[0,0,0,0]]}}}}}}}};
const E = {{}}, jourP = x => '', $ = () => null, rend = () => null;
"""
    code = stub + BLOC + f"\nconst m = {json.dumps(m)};\nconsole.log(JSON.stringify([pxDirect(m, true), pxDirect(m, false), pxLong(pxDirect(m, true))]));"
    court, long_, n = json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)
    assert n <= 280
    assert court.startswith('🔴 EuroLeague · fin du 3e quart-temps\nFenerbahçe 66-52 Anadolu Efes')
    assert "🎯 Avant le match, l'algo avait Fenerbahçe à 75 %" in court
    assert '🔥 Fenerbahçe : 6 interceptions, contre 1' in court        # la stat la plus nette d'abord
    assert '• Anadolu Efes : 12 pertes de balle, contre 6' in long_ and '• Fenerbahçe : 11 tirs à 3 réussis, contre 7' in long_
    assert '📉 Anadolu Efes, mené à la fin du 3e quart-temps cette saison : 0 victoire sur 6' in long_
    assert '⭐ Will Clyburn : 12 points (10,2 attendus)' in long_
    assert 'score attendu 86-78' in long_ and '#GameSetAlgo #EuroLeague #Basket' in long_
    import re
    i = PAGE.index('const PX_INTERDIT')
    rx = subprocess.run(['node', '-e', PAGE[i:PAGE.index('\n', PAGE.index("].join('|')", i))] + '\nconsole.log(PX_INTERDIT.source)'],
                        capture_output=True, text=True, check=True).stdout.strip()
    for t in (court, long_):
        assert not re.search(rx.replace('(?<![\\wÀ-ÿ])', r'(?<![\wÀ-ÿ])'), t, re.I)
