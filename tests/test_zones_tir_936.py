"""936 : zones de tir (géométrie NBA et FIBA, auto-vérification, agrégats, collecte des tirs de l'EuroLeague) et vue
« défense par poste, matchs à venir »."""
import gzip
import json
import pathlib
import random
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
import zones_tir as ZT  # noqa: E402


def test_geometrie():
    z = ZT.zone
    assert z('N', 25, 6) == 'cercle' and z('N', 30, 15) == 'raquette' and z('N', 25, 22) == 'mi_distance'
    assert z('N', 2, 3, 3) == 'corner_g' and z('N', 48, 3, 3) == 'corner_d' and z('N', 25, 31, 3) == 'trois'
    assert z('N', 25, 31) == 'trois' and z('N', -2147483648, 0) is None
    assert z('E', 0, 50) == 'cercle' and z('E', 150, 300) == 'raquette' and z('E', 400, 300) == 'mi_distance'
    assert z('E', -690, 50, 3) == 'corner_g' and z('E', 690, 50, 3) == 'corner_d' and z('E', 0, 720, 3) == 'trois'


def tirs_nba(n=800, graine=1):
    g = random.Random(graine)
    T = []
    for i in range(n):
        if i % 3 == 0:
            x, y, v = 25 + g.uniform(-3, 3), 25 + 5.25 + g.uniform(0, 4), 3
        else:
            x, y, v = 25 + g.uniform(-6, 6), 5.25 + g.uniform(-1, 12), 2
        T.append({'equipe': 'A' if i % 2 else 'B', 'adv': 'B' if i % 2 else 'A', 'joueur': f'N:{i % 7}', 'x': x, 'y': y, 'valeur': v, 'reussi': g.random() < .5})
    return T


def test_verification_et_agregats():
    b, J = ZT.agreger('N', tirs_nba(), {'A': 10, 'B': 10})
    assert b['ok'] and b['verif']['trois_ok_pct'] == 100.0 and b['n_equipes'] == 2
    assert set(b['defense']['A']) >= {'trois', 'cercle'} and b['defense']['A']['trois'][1] in (1, 2)
    assert sum(x[0] for x in J['N:1'].values()) > 0
    faux = [dict(t, x=t['x'] / 3, y=t['y'] / 3) for t in tirs_nba()]                       # mauvaise échelle : refusé
    assert not ZT.agreger('N', faux, {})[0]['ok']
    assert not ZT.agreger('N', tirs_nba(100), {})[0]['ok']                                  # trop peu de tirs vérifiés
    T = tirs_nba() + [{'equipe': 'A', 'adv': 'B', 'joueur': None, 'x': -214748340, 'y': -214748340, 'valeur': 2, 'reussi': False}] * 300
    assert ZT.agreger('N', T, {})[0]['ok']                                                  # sentinelles : ignorées


def test_depuis_nba(tmp_path):
    (tmp_path / 'pbp').mkdir()
    with gzip.open(tmp_path / 'NBA2026.json.gz', 'wt') as f:
        json.dump({'matchs': {'1': {'dom': 'BOS', 'ext': 'MIA', 'pd': 100}}}, f)
    ev = [[1, '11:00', 'BOS', ['7'], 92, 3, 3, 0, 25, 31, 3], [1, '10:00', 'MIA', ['8'], 92, 0, 3, 0, 25, 6, 2],
          [1, '9:00', 'MIA', ['8'], 98, 1, 3, 1, 25, 19, 1], [1, '8:00', 'BOS', ['7'], 10, 0, 3, 1]]
    with gzip.open(tmp_path / 'pbp' / 'NBA2026_2026-12.json.gz', 'wt') as f:
        json.dump({'types': {'98': 'Free Throw - 1 of 2'}, 'matchs': {'1': {'j': ev}}}, f)
    T, nm = ZT.depuis_nba(str(tmp_path), 2026)
    assert nm == {'BOS': 1, 'MIA': 1} and len(T) == 2
    assert T[0] == {'equipe': 'BOS', 'adv': 'MIA', 'joueur': 'N:7', 'x': 25, 'y': 31, 'valeur': 3, 'reussi': True}
    assert T[1]['reussi'] is False and T[1]['adv'] == 'BOS'


def test_collecte_tirs_europe(tmp_path, monkeypatch):
    import collecte as CO
    import collecte_tirs as CT
    import time
    monkeypatch.setattr(CO, 'BRUT', str(tmp_path))
    monkeypatch.setattr(CO, 'lire_saison', lambda s: {'resultats': [1, 2, 3], 'feuilles': {'1': {}, '2': {}, '3': {}}})
    monkeypatch.setattr(CO, 'numero', lambda g: g)
    monkeypatch.setattr(CO, 'joue', lambda g: True)
    rows = {'Rows': [{'TEAM': 'MAD', 'ID_PLAYER': 'P003469 ', 'ID_ACTION': '3FGM', 'COORD_X': -690, 'COORD_Y': 40},
                     {'TEAM': 'MAD', 'ID_PLAYER': 'P003469', 'ID_ACTION': 'FTM', 'COORD_X': 0, 'COORD_Y': 0},
                     {'TEAM': 'PAN', 'ID_PLAYER': 'P001', 'ID_ACTION': '2FGA', 'COORD_X': 10, 'COORD_Y': 60}]}

    def get(u):
        return (200, json.dumps(rows)) if 'gamecode=1&' in u else (200, '{"Rows": []}') if 'gamecode=2&' in u else (500, '')
    monkeypatch.setattr(CT, 'RECENTS', 1)                                      # le match 3 est « récent »
    n, fini = CT.collecter(['E2026'], time.time() + 60, get=get, journal=lambda *_: None)
    d = CT.lire('E2026')
    assert n == 1 and fini and d['matchs']['1'] == [['MAD', 'P003469', '3FGM', -690, 40], ['PAN', 'P001', '2FGA', 10, 60]]
    assert d['vides'] == ['2']                                                              # 3 : illisible (et récent), redemandé
    rows['Rows'] = []
    assert CT.collecter(['E2026'], time.time() + 60, get=lambda u: (200, '{"Rows": []}'), journal=lambda *_: None)[0] == 0
    assert CT.lire('E2026')['vides'] == ['2']                                               # récent et vide : pas « sans tirs »
    T, nm = ZT.depuis_europe(str(tmp_path), 'E', 2026, lambda g: ('MAD', 'PAN') if g == '1' else None)
    assert [(t['zone'] if 'zone' in t else ZT.zone('E', t['x'], t['y'], t['valeur'])) for t in T] == ['corner_g', 'cercle']
    assert T[0]['adv'] == 'PAN' and T[0]['reussi'] and not T[1]['reussi'] and nm == {'MAD': 1, 'PAN': 1}


def test_page(tmp_path):
    b = B[B.index('const ZONES_LIB'):B.index('function vueJoueur(')]
    stubs = """
const D = {zones_tir: {N: {ok: true, zones: ['cercle', 'raquette', 'mi_distance', 'corner_g', 'corner_d', 'trois'], n_equipes: 30, n_par_zone: {},
  ligue: {cercle: 63, raquette: 42, mi_distance: 41, corner_g: 38, corner_d: 38, trois: 35},
  defense: {SA: {cercle: [58, 4, 30], trois: [37.5, 23, 35], corner_g: [36, 6, 3]}}}},
  defense_postes: {N: {groupes: ['exterieurs'], ligue: {exterieurs: {points: 20}}, equipes: {SA: {exterieurs: {points: [24, 25]}}, BOS: {exterieurs: {points: [18, 3]}}}}},
  matchs: [{id: 'N1', comp: 'N', statut: 'a_venir', debut: '2026-12-15T00:30Z', dom: {code: 'BOS', nom: 'Boston'}, ext: {code: 'SA', nom: 'Spurs'}}]};
const E = {}; const tx = (a, b) => a; const esc = x => String(x); const nq = x => x; const nomJ = x => x; const COMP = {N: 'NBA'};
const dec = (v, d = 1) => Number(v).toFixed(d).replace('.', ','); const jourCourt = x => x; const jourP = x => '15/12';
const GROUPES_LIB = {exterieurs: ['Meneurs et arrières', 'Guards']}; const STATS_DEF = {points: ['points', 'points']};
"""
    script = """
const P = {nom: 'Derrick White', zt: {cercle: [40, 26], raquette: [10, 4], mi_distance: [12, 5], corner_g: [8, 4], corner_d: [3, 1], trois: [60, 22]}};
const ctx = {c: 'dom', m: {comp: 'N', dom: {code: 'BOS', nom: 'Boston'}, ext: {code: 'SA', nom: 'Spurs'}}};
const a = zonesCarte(P, ctx, 'N'); E.zt = 'def'; const d = zonesCarte(P, ctx, 'N'); E.zt = 'av'; const v = zonesCarte(P, ctx, 'N');
console.log(JSON.stringify({a, d, v, x: zonesCarte({nom: 'X', zt: {cercle: [5, 2]}}, ctx, 'N'), j: vueDefense()}));
"""
    f = tmp_path / 't.js'
    f.write_text(stubs + b + script, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    assert '🎯 Zones de tir' in o['a'] and '65 %' in o['a'] and '30 % de ses tirs' in o['a'] and 'trop peu de tirs' in o['a']
    assert '23e' in o['d'] and '4e' in o['d'] and 'concédés' in o['d'] and 'aria-pressed="true">Défense Spurs' in o['d']
    assert '−3' in o['v'] and '+10' in o['v'] and '+4' in o['v'] and 'lui 65 % · déf. 58 %' in o['v']   # cercle (65−63)+(58−63) ; corner (50−38)+(36−38) ; 3 pts
    assert o['x'] == ''                                                                    # moins de 20 tirs : pas de carte
    assert 'Défense Boston' in o['j'] and '+20 %' in o['j'] and '-10 %' in o['j'] and 'data-match="N1"' in o['j']
    assert "v === 'defense' ? vueDefense()" in B and 'data-v="defense"' in B and "closest('[data-zt],[data-dstat]')" in B
