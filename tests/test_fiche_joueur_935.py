"""935 : fiche joueur « Match par match » (seuil), note de performance, défense adverse par poste — page exécutée dans node
avec des données d'essai ; la note de la page est celle de basket/notes_perf.py."""
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
import notes_perf as NP  # noqa: E402
import defense_postes as DP  # noqa: E402

NOMS18 = NP.NOMS18


def bloc():
    return B[B.index('function noteValeur('):B.index('function vueJoueur(')]


def executer(tmp_path, script):
    stubs = """
const NOMS = %s; const D = {stats: NOMS.map(c => ({cle: c})), notes_ref: %s, defense_postes: %s}; const E = {joueur: 'N:1'};
const iStat = k => NOMS.indexOf(k); const tx = (a, b) => a; const esc = x => String(x); const nq = x => x; const COMP = {N: 'NBA', E: 'EuroLeague'};
const dec = (v, d = 1) => v == null ? '–' : Number(v).toFixed(d).replace('.', ','); const jourCourt = x => x;
function moy(a) { a = a.filter(x => x != null); return a.length ? a.reduce((x, y) => x + y, 0) / a.length : null; }
const libStat = k => k; const libEn = k => k; const suit = k => false; const alerteSeuil = () => ''; const tableQ = () => [[0]]; const pAuMoins = (Q, c, n) => n <= c ? 0.6 : 0.4; const pAuMoinsStat = () => 0.5; const corrigeSerie = (c, k, j, p) => p; const pJoueur = () => null;
""" % (json.dumps(NOMS18), json.dumps({c: (NP.references().get(c) or {}).get('seuils') for c in ('N', 'E')}),
       json.dumps({'N': {'groupes': list(DP.GROUPES), 'n_equipes': 30, 'part_connue': 88.0,
                         'equipes': {'SA': {'exterieurs': {'points': [27.2, 21], 'tir': [42.9, 12]}, 'ailiers': {'points': [15.1, 1]},
                                            'interieurs': {'points': [21.4, 29]}}},
                         'ligue': {'exterieurs': {'points': 23.1}, 'ailiers': {'points': 17.0}, 'interieurs': {'points': 21.4}}}}))
    f = tmp_path / 't.js'
    f.write_text(stubs + bloc() + script, encoding='utf-8')
    return subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout


def ligne(**k):
    v = [0] * 18
    for a, b in k.items():
        v[NOMS18.index(a)] = b
    return v


def test_note_identique_a_python(tmp_path):
    L = [ligne(minutes=34, points=27, t2_reussis=7, t2_tentes=13, t3_reussis=3, t3_tentes=8, lf_reussis=4, lf_tentes=5, rebonds_off=1,
               rebonds_def=6, passes=7, interceptions=2, contres=1, fautes=2, pertes=3),
         ligne(minutes=12, points=2, t2_reussis=1, t2_tentes=5, pertes=2, fautes=3), ligne(minutes=0)]
    js = 'const R = %s.map(v => noteDe("N", ["2026-12-01", "BOS", "D"].concat(v))); console.log(JSON.stringify(R));' % json.dumps(L)
    assert json.loads(executer(tmp_path, js)) == [NP.note_de('N', v) for v in L]
    assert NP.note_de('N', L[0]) >= 90 and NP.note_de('N', L[1]) < 20 and NP.note_de('N', L[2]) is None


def test_cartes(tmp_path):
    jeux = [[f'2026-12-{20 - i:02d}', 'DEN', 'E' if i % 2 else 'D'] + ligne(minutes=30, points=p, t2_reussis=5, t2_tentes=10, rebonds=4,
                                                                            passes=5, rebonds_def=4)
            for i, p in enumerate([21, 20, 22, 20, 19, 13, 11, 19, 20, 11, 15, 25])]
    js = """
const P = {jeux: %s, poste: 'exterieurs'};
const ctx = {c: 'dom', m: {comp: 'N', dom: {code: 'BOS', nom: 'Boston'}, ext: {code: 'SA', nom: 'Spurs'}}, j: {h2h: [['2026-01-01', 'D'].concat(%s)]}};
const a = matchParMatch(P, ctx, 'points', [17.9, 11, 25], 'N');
E.seuil = 21; const b = matchParMatch(P, ctx, 'points', [17.9, 11, 25], 'N');
console.log(JSON.stringify({a, b, n: noteCarte(P, 'N'), d: defensePoste(ctx, P, 'points'), x: defensePoste(ctx, P, 'interceptions'), seuil: E.seuil}));
""" % (json.dumps(jeux), json.dumps(ligne(minutes=30, points=24)))
    o = json.loads(executer(tmp_path, js))
    assert 'Au moins 18 : 7 fois sur ses 10 derniers matchs' in o['a'] and "L'algo : au moins 18" in o['a'] and '60 %' in o['a']
    assert 'Au moins 21 : 2 fois' in o['b'] and o['seuil'] == 21                     # le seuil choisi reste
    assert 'Face à Spurs' in o['a'] and '1/1 (dernier face à eux)' in o['a'] and 'À domicile' in o['a'] and '20 derniers' not in o['a']
    assert "30'" in o['a'] and 'ses minutes' in o['a']                                   # minutes sous chaque match
    assert '⭐ Note de performance' in o['n'] and 'class="nt ' in o['n']
    assert 'son poste' in o['d'] and '<b>10e défense la plus généreuse</b> sur 30' in o['d'] and '+18 %' in o['d'] and '−11 %' not in o['d']
    assert '88 %' in o['d'] and '-11 %' in o['d'] and o['x'] == ''                       # ailiers 15,1 contre 17,0 ; pas de détail : pas de carte
    for t in o.values():
        if isinstance(t, str):
            assert not re.search(r'\b(cote|pari|marché|value|odds|bet)\b', t, re.I)


def test_branchements():
    assert '${matchParMatch(P, ctx, k, s, compJ)}${defensePoste(ctx, P, k)}${zonesCarte(P, ctx, compJ)}${noteCarte(P, compJ, ctx)}${reperes(P, k, s)}${clair}' in B
    assert "D.notes_ref = Object.assign({}, D.notes_ref || {}, NBA.notes_ref || {});" in B and "closest('[data-seuil]')" in B


def test_defense_postes_et_groupes():
    assert [DP.groupe(x) for x in ('PG', 'sg', 'G-F', 'SF', 'PF', 'F', 'C', 'Center', 'Guard', 'Forward', '', None, 'X')] == \
        ['exterieurs', 'exterieurs', 'exterieurs', 'ailiers', 'ailiers', 'ailiers', 'interieurs', 'interieurs', 'exterieurs', 'ailiers', None, None, None]
    v = lambda p: ligne(minutes=30, points=p, t2_reussis=4, t2_tentes=10, rebonds=3, passes=2)   # noqa: E731
    M = [{'comp': 'N', 'dom': a, 'ext': b, 'J': {a: [(f'N:{a}g', v(20)), (f'N:{a}c', v(10))], b: [(f'N:{b}g', v(10 + i)), (f'N:{b}c', v(8)), ('N:x', v(30))]}}
         for i in range(6) for a, b in (('A', 'B'), ('B', 'C'), ('C', 'A'))]
    pos = {'Ag': 'PG', 'Ac': 'C', 'Bg': 'G', 'Bc': 'C', 'Cg': 'SG', 'Cc': 'C'}
    R = DP.calculer(M, lambda c, pid: pos.get(pid.split(':')[1]))['N']
    assert R['n_equipes'] == 3 and R['part_connue'] < 100
    E = R['equipes']
    assert all(E[k]['exterieurs']['points'][1] in (1, 2, 3) for k in 'ABC') and E['A']['interieurs']['points'][0] == 9.0   # 8 (Bc) et 10 (Cc)
    assert E['A']['exterieurs']['tir'] == [40.0, E['A']['exterieurs']['tir'][1]]


def test_collecte_postes_nba(tmp_path, monkeypatch):
    sys.path.insert(0, str(R / 'basket' / 'nba'))
    import collecte_nba as CN
    import datetime as dt
    monkeypatch.setattr(CN, 'BRUT', str(tmp_path))
    rep = {'/teams': {'sports': [{'leagues': [{'teams': [{'team': {'id': '2', 'abbreviation': 'BOS'}}, {'team': {'id': '99', 'abbreviation': 'XXX'}}]}]}]},
           '/teams/2/roster': {'athletes': [{'id': '1', 'position': {'abbreviation': 'pg'}}, {'id': '2', 'position': {'abbreviation': 'C'}}]}}
    get = lambda u: (200, json.dumps(rep.get(u.split('/nba', 1)[1], {})))   # noqa: E731
    assert CN.collecter_postes(get, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 14)) == 2
    d = json.loads((tmp_path / 'postes.json').read_text())
    assert d['joueurs'] == {'1': 'PG', '2': 'C'} and d['jour'] == '2026-12-14'
    assert CN.collecter_postes(get, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 14)) == 0     # une fois par jour


def test_collecte_postes_europe(tmp_path, monkeypatch):
    import collecte as CO
    import datetime as dt
    monkeypatch.setattr(CO, 'BRUT', str(tmp_path))
    xml = '<clubs><club code="IST"><roster><player name="LARKIN, SHANE" code="P007200" position="Guard"/><player code="012345" position="Center"/></roster></club></clubs>'
    js = {'data': [{'person': {'code': 'P000777'}, 'positionName': 'Forward'}]}

    def get(u):
        if 'v1/teams' in u and 'E2026' in u:
            return 200, xml
        if 'v2/competitions/U' in u:
            return 200, json.dumps(js)
        return 404, ''
    assert CO.collecter_postes(get, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 14)) == 3
    d = json.loads((tmp_path / 'postes_europe.json').read_text())
    assert d['joueurs'] == {'7200': 'Guard', '12345': 'Center', '777': 'Forward'}
    assert d['sources']['E']['source'] == 'v1/teams' and d['sources']['U']['source'] == 'v2/people'
    assert CO.code_poste('P007200  ') == '7200'
    lire = DP.poste_lecteur(str(tmp_path / 'postes_europe.json'), CO.code_poste)
    assert lire('E', 'E:P007200') == 'Guard' and DP.groupe(lire('E', 'E:P007200')) == 'exterieurs'


def test_pages_google_note():
    import pages_basket as PB
    v = {'min': 30, 'pts': 25, 't2r': 7, 't2t': 12, 't3r': 2, 't3t': 6, 'lfr': 5, 'lft': 6, 'ro': 1, 'rd': 5, 'reb': 6, 'pd': 6, 'int': 1,
         'bp': 2, 'ctr': 0, 'pf': 2, 'eval': 24}
    assert PB.note_perf('E', v) == NP.note(NP.references()['E']['seuils'], 24.0)
    assert PB.note_perf('N', v) is not None and PB.note_perf('N', {k: x for k, x in v.items() if k != 'pf'}) is None
    assert 'class="nt ' in PB.case_note(70) and PB.case_note(None) == '<td>–</td>'
