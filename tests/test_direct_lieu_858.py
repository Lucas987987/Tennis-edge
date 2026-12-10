"""858 : dans le résumé du direct basket, le repère selon le lieu (domicile / extérieur), pour la ligue et pour chaque club.

Règle : saisons terminées depuis 2008 pour la ligue (au moins 30 matchs dans la tranche) ; pour le club, son bilan dans
la même situation, à domicile ou à l'extérieur selon où il joue ce soir ; descriptif, rien ne change le % de l'algo."""
import gzip
import json
import os
import shutil
import subprocess
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import previsions as P  # noqa: E402

PAGE = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()


def feuille(n, dom, ext, q_dom, q_ext):
    eq = [{'Team': dom, **{f'Quarter{i + 1}': v for i, v in enumerate(q_dom)}}, {'Team': ext, **{f'Quarter{i + 1}': v for i, v in enumerate(q_ext)}}]
    return {'gamenumber': n, 'homecode': dom, 'awaycode': ext, 'homescore': str(q_dom[-1]), 'awayscore': str(q_ext[-1]), 'played': 'true',
            'date': 'Oct 10, 2024'}, eq


def test_repere_par_lieu(tmp_path):
    R, F = [], {}
    # 2024 : DOM mène de 12 à la pause et gagne ; EXT mène de 6 à la pause à l'extérieur et perd
    for n, (dom, ext, qd, qe) in enumerate([('AAA', 'BBB', [20, 45, 60, 80], [18, 33, 50, 70]), ('CCC', 'AAA', [20, 40, 60, 82], [22, 46, 66, 80])], 1):
        r, eq = feuille(n, dom, ext, qd, qe)
        R.append(r)
        F[str(n)] = {'EndOfQuarter': eq}
    with gzip.open(tmp_path / 'E2024.json.gz', 'wt', encoding='utf-8') as h:
        json.dump({'saison': 'E2024', 'resultats': R, 'feuilles': F}, h)
    L = {}
    C, _ = P.stats_clubs(str(tmp_path), 2026, lieu=L)
    mt = {x[0]: x for x in L['E']['2']}
    assert mt[10][2:] == [1, 1, 0, 0]                                # meneur à domicile de 12 : 1 sur 1
    assert mt[5][2:] == [0, 0, 1, 0]                                 # meneur à l'extérieur de 6 : 0 sur 1
    a = C['E:AAA']['lieu']['t'][1]
    assert a == [1, 1, 0, 0, 1, 0, 0, 0]                             # AAA : mène à domicile (gagné), mène à l'extérieur (perdu)
    assert C['E:AAA']['qt']['t'][1] == [2, 1, 0, 0]


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_affichage():
    i, j = PAGE.index('function ligneHistorique(m, d) {'), PAGE.index('function tableQuarts(m, d) {')
    stub = """
const tx = (f, e) => f, esc = s => s, court = s => s, nq = s => s, nomClub = (c, x) => x, ordEn = q => q, ordQ = q => q + 'e', signe1 = x => x;
const COMP = {E: 'EuroLeague'};
const tempsDirect = d => [2, 0.5];
const D = {reperes: {E: {direct: {historique: {2: [[10, 14, 964, 837]]}, lieu: {2: [[10, 14, 586, 533, 342, 272]]}}}},
  equipes: {'E:RED': {qt: {s: [[0,0,0,0],[9,7,0,0],[0,0,0,0]], t: [[0,0,0,0],[168,120,0,0],[0,0,0,0]]},
                      qt_lieu: {s: [[0,0,0,0,0,0,0,0],[5,5,0,0,4,2,0,0],[0,0,0,0,0,0,0,0]], t: [[0,0,0,0,0,0,0,0],[100,80,0,0,68,40,0,0],[0,0,0,0,0,0,0,0]]}}}};
const REP = c => (D.reperes || {})[c] || {};
"""
    code = stub + PAGE[i:j] + """
console.log(ligneHistorique({comp: 'E', dom: {code: 'PAM', nom: 'Valence'}, ext: {code: 'RED', nom: 'Crvena Zvezda'}},
  {quarts: [[29, 26], [18, 31]]}));"""
    out = subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout
    assert "Quand cette équipe jouait à l'extérieur, comme Crvena Zvezda ce soir : 80 % (272 sur 342)." in out
    assert "Crvena Zvezda, quand il menait à la mi-temps : 7 victoires sur 9 cette saison · 120 sur 168 depuis 2008 · à l'extérieur : 2 sur 4 cette saison, 40 sur 68 depuis 2008." in out
