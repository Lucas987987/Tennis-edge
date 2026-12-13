"""937 équipe type · 938 note attendue · 939 comparer · 940 pages Google · 941 alerte seuil · 942 historique à part ·
943 fiabilité par joueur."""
import datetime as dt
import json
import pathlib
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
import equipe_type as ET  # noqa: E402
import notes_perf as NP  # noqa: E402


def v18(mn, pts, reb=5, pas=5):
    v = [0] * 18
    v[0], v[1], v[2], v[3], v[10], v[11], v[17] = mn, pts, pts // 2, pts, reb, pas, pts
    return v


def test_937_equipe_type():
    assert ET.semaine_ecoulee(dt.date(2026, 12, 14)) == (dt.date(2026, 12, 7), dt.date(2026, 12, 13))
    assert ET.semaine_ecoulee(dt.date(2026, 12, 13)) == (dt.date(2026, 11, 30), dt.date(2026, 12, 6))
    sem = (dt.date(2026, 12, 7), dt.date(2026, 12, 13))
    L = [('E', dt.date(2026, 12, 9), f'E:P{i}', f'J{i}', 'MAD', v18(25, 5 + 3 * i)) for i in range(8)]
    L += [('E', dt.date(2026, 12, 1), 'E:Pvieux', 'Vieux', 'MAD', v18(30, 40)), ('E', dt.date(2026, 12, 9), 'E:Pbanc', 'Banc', 'MAD', v18(5, 40))]
    pos = {'E:P7': 'C', 'E:P6': 'C', 'E:P5': 'F', 'E:P1': 'F', 'E:P0': 'G', 'E:P2': 'G'}
    import defense_postes as DP
    r = ET.calculer(L, sem, lambda c, p: DP.groupe(pos.get(p)), NP.note_de)['E']
    ids = [x['id'] for x in r['cinq']]
    assert len(ids) == 5 and 'E:Pvieux' not in ids and 'E:Pbanc' not in ids                 # hors semaine ; moins de 10 minutes
    assert {'E:P7', 'E:P5', 'E:P2'} <= set(ids) and 'E:P6' not in ids                         # un seul intérieur, deux arrières
    assert r['meilleur_match']['id'] == 'E:P7' and r['joueurs'] == 8
    rn = ET.calculer([('N', dt.date(2026, 12, 9), 'N:1', 'A', 'BOS', v18(30, 40))], sem, lambda c, p: None, lambda c, v: 90)['N']
    assert rn['cinq'] == [] and rn['meilleur_match']['id'] == 'N:1'                            # NBA : 2 matchs au moins dans le cinq


def test_938_note_attendue():
    d = json.loads((R / 'basket/nba/etude_note_attendue_nba.json').read_text(encoding='utf-8'))
    assert d['retenu'] is True and 'RÈGLE' in d['regle'] and set(d['production']) == {'q10', 'q90'}
    s = {k: [v, 0, 0] for k, v in dict(points=25, tirs_reussis=9, tirs_tentes=18, lf_reussis=5, lf_tentes=6, rebonds_off=1, rebonds_def=6,
                                         interceptions=1, passes=6, contres=1, fautes=2, pertes=3).items()}
    n = NP.note_attendue('N', s)
    assert n[1] < n[0] < n[2] and n[0] >= 80
    assert NP.note_attendue('N', {'points': [25, 0, 0]}) is None
    e = NP.note_attendue('E', {'evaluation': [15.0, 6.0, 25.0]})
    assert e == [NP.note(NP.references()['E']['seuils'], 15.0), NP.note(NP.references()['E']['seuils'], 6.0), NP.note(NP.references()['E']['seuils'], 25.0)]
    assert "const na = ctx && ctx.j && ctx.j.na;" in B


def test_939_comparer(tmp_path):
    b = B[B.index('function vueComparer('):B.index('/* 924 : « Pourquoi cette projection')]
    stubs = """
const NOMS = ['minutes','points','rebonds','passes','t3_reussis','interceptions','contres']; const iStat = k => NOMS.indexOf(k);
const g = (m, p) => ['2026-12-01', 'X', 'D', m, p, 5, 4, 1, 1, 0];
const D = {joueurs: {'N:1': {nom: 'A', comp: 'N', jeux: [g(30, 20), g(30, 30)]}, 'N:2': {nom: 'B', comp: 'N', jeux: [g(25, 10)]}}, zones_tir: {}};
const E = {cmpA: 'N:1', cmpB: 'N:2'}; const tx = (a, b) => a; const esc = x => String(x); const nq = x => x; const nomJ = x => x; const COMP = {N: 'NBA'};
const dec = (v, d = 1) => Number(v).toFixed(d); const libStat = k => k; const noteDe = () => 50; const classeNote = () => 'm'; const contexte = () => null;
const ZONES_LIB = {}; const vueJoueurs = () => 'liste';
function moy(a) { a = a.filter(x => x != null); return a.length ? a.reduce((x, y) => x + y, 0) / a.length : null; }
"""
    f = tmp_path / 't.js'
    f.write_text(stubs + b + "const a = vueComparer(); E.cmpB = null; const l = vueComparer(); console.log(JSON.stringify({a, l}));", encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    assert '<td class="mieux">25.0</td>' in o['a'] and 'Pas de prochain match connu.' in o['a']
    assert 'data-cmpb="N:2"' in o['l'] and 'data-cmpb="N:1"' not in o['l']
    assert "v === 'comparer' ? vueComparer()" in B and 'data-cmp="${esc(E.joueur)}"' in B


def test_940_pages():
    import pages_basket as PB
    X = {'cinq': [{'id': 'E:P1', 'nom': 'Larkin', 'equipe': 'IST', 'note': 91, 'matchs': 2, 'pts': 24.5, 'reb': 3.0, 'pas': 6.0, 'poste': 'exterieurs'}],
         'meilleur_match': {'nom': 'Larkin', 'note': 97, 'jour': '2026-12-10'}}
    t = PB.corps_equipe_type(X, '2026-12-07', '2026-12-13', 'EuroLeague', lambda x: x['nom'], lambda c: c, 'fr')
    assert t and 'Équipe type EuroLeague de la semaine (07/12 – 13/12)' in t[0] and 'Meneurs et arrières' in t[2] and '97/100' in t[2]
    DPc = {'n_equipes': 4, 'equipes': {c: {'exterieurs': {'points': [20.0 + i, i + 1], 'tir': [45.0, 1]}} for i, c in enumerate('ABCD')},
           'ligue': {'exterieurs': {'points': 21.5}}}
    d = PB.corps_defense_postes(DPc, 'EuroLeague', lambda c: c, 'fr')
    assert d and d[2].index('<td class="n">D</td>') < d[2].index('<td class="n">A</td>')        # de la plus généreuse à la plus solide
    assert PB.corps_defense_postes({'n_equipes': 2, 'equipes': {}}, 'X', str) is None
    z = PB.panneau_zones({'ok': True, 'ligue': {'cercle': 63}}, {'cercle': [30, 21]}, 'fr')
    assert 'Zones de tir' in z and '70 %' in z and PB.panneau_zones({'ok': False}, {'cercle': [30, 21]}) == ''
    assert PB.norm_id('E:P007200  ') == '7200'


def test_941_942_943_branchements():
    assert 'const pref = `bk:s:${E.joueur}:${k}:`' in B and 'data-fav="${esc(c)}"' in B and "D.acces === 'libre'" in B
    assert "'/nba.json': 'nba_plus.json'" in W and "'/basket.json': 'basket_plus.json'" in W and "REPLIS[f]" in W
    assert "'/basket_jeux.json': 'basket_jeux.json', '/nba_jeux.json': 'nba_jeux.json'" in W
    assert "chargerJeux('/basket_jeux.json'); chargerJeux('/nba_jeux.json');" in B
    import alleger as AL
    doc = {'joueurs': {'E:1': {'nom': 'A', 'jeux': [[1]], 'zt': {}}}, 'matchs': []}
    d, J = AL.sans_jeux(doc)
    assert d['joueurs'] == {'E:1': {'nom': 'A', 'zt': {}}} and J == {'E:1': [[1]]} and doc['joueurs']['E:1']['jeux'] == [[1]]
    import projections_suivi as PS
    S = {'_par_joueur': {'E:1': {'points': [30, 24], 'minutes': [5, 4]}, 'E:2': {'points': [3, 3]}}}
    assert PS.par_joueur(S) == {'E:1': {'points': [30, 24]}} and PS.par_joueur(S, {'E:2'}) == {}
    assert "(D.fiabilite_joueurs || {})[E.joueur]" in B and 'fois sur ${f[0]}' in B


def test_943_noter_par_joueur():
    import projections_suivi as PS
    S = {'M1': {'debut': '2026-12-20T19:00Z', 'comp': 'E', 'joueurs': {'E:1': {'nom': 'A', 'points': [20.0, 12.0, 28.0]}}}}
    r = [0] * 18
    r[0], r[1] = 30, 22
    doc = {'matchs': [{'id': 'M1', 'statut': 'termine', 'joueurs': {'dom': [{'id': 'E:1', 'r': r}], 'ext': []}}]}
    PS.noter(S, doc)
    assert S['_par_joueur'] == {'E:1': {'points': [1, 1]}}


def test_937_brouillon_x():
    import post_nba_joueurs as PJ
    ET_ = {'du': '2026-12-07', 'au': '2026-12-13', 'N': {'cinq': [{'nom': f'Joueur N{i}', 'equipe': 'BOS', 'note': 90 - i, 'pts': 20.0, 'reb': 5.0, 'pas': 4.0}
                                                              for i in range(5)]}}
    t = PJ.texte_equipe(ET_, 'N', 'NBA')
    assert t and 'NBA · équipe type (07/12 – 13/12)' in t and '90 · N0 (BOS) 20/5/4' in t and '/nba/equipe-type' in t
    assert not PJ.PO.mots_interdits(t) and PJ.texte_equipe({}, 'N', 'NBA') is None
