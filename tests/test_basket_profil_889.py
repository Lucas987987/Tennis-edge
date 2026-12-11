"""889 (11/12/2026, Lucas : « tout le travail d'aujourd'hui sur le basket », « 1-2-3-4-5-6 ») : le profil des matchs de
chaque équipe (mi-temps, retours, matchs serrés, prolongations, 4e quart-temps, deux matchs en deux jours) et ses grands
rendez-vous (phase finale, Final Four, titres) — sur sa page en questions-réponses (FAQPage), dans la fiche du match de
l'appli (/basket/profils.json), sur /basket/curiosites et /nba/curiosites ; et /basket/bilan-tranches. Des résultats
seulement ; aucun « % » sur les pages NBA (le % NBA est en rodage)."""
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import pages_basket as PBK  # noqa: E402
import profil_basket as PB  # noqa: E402

INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bpari\b', r'\bparis\b', r'(?i)\bmarch[ée]s?\b', r'(?i)\bpinnacle\b', r'(?i)\bvalue\b',
             r'(?i)\bbookmakers?\b', r'(?i)\bmises?\b', r'(?i)\bodds\b')


def _m(date, dom, ext, pd_, pe, q=None, c='E', saison=2025, phase='RS', groupe=''):
    return {'c': c, 'saison': saison, 'date': date, 'dom': dom, 'ext': ext, 'pd': pd_, 'pe': pe, 'q': q, 'phase': phase, 'groupe': groupe}


def test_profil():
    M = []
    for i in range(12):                                  # AAA mène à la pause et gagne 10 fois sur 12
        g = i < 10
        M.append(_m(f'2026-01-{i + 1:02d}', 'AAA', 'BBB', 80 if g else 70, 72 if g else 75, ([25, 20, 15, 20 if g else 10], [20, 20, 17, 15 if g else 23])))
    for i in range(10):                                  # menée à la pause : 3 retours, en prolongation 2 fois
        g = i < 3
        q = ([15, 15, 20, 20, 10], [20, 20, 15, 15, 5]) if i < 2 else ([15, 15, 25, 25], [20, 20, 15, 15]) if g else ([15, 15, 20, 10], [20, 20, 15, 15])
        M.append(_m(f'2026-02-{2 * i + 1:02d}', 'CCC', 'AAA', sum(q[1]), sum(q[0]), (q[1], q[0])))
    M.append(_m('2026-02-02', 'AAA', 'DDD', 90, 60))                                  # lendemain du 01/02 ; sans quarts
    x = PB.profil(sorted(M, key=lambda m: m['date']), 'AAA')
    assert x['n'] == 23 and x['tout'] == [23, 14] and x['fin'] == '2026-02-19'
    assert x['mt_v'] == [12, 10] and x['mt_r'] == [10, 3] and x['q4'] == [22, 13]
    assert 'prol' not in x                                                             # 2 cas : sous MIN_PROL
    assert x['b2b'][0] == 13                                                           # 11 en janvier, 2 en février


def test_titres_et_grands():
    M = [_m('2025-05-23', 'AAA', 'BBB', 80, 70, phase='FF', groupe='SEMIFINAL A'), _m('2025-05-23', 'CCC', 'DDD', 70, 75, phase='FF', groupe='SEMIFINAL B'),
         _m('2025-05-25', 'AAA', 'DDD', 81, 79, phase='FF', groupe='CHAMPIONSHIP GAME'), _m('2025-04-20', 'AAA', 'EEE', 90, 80, phase='PO'),
         _m('2025-04-02', 'XXX', 'YYY', 80, 70, c='U', phase='Final', groupe='FINALS'), _m('2025-04-05', 'YYY', 'XXX', 80, 70, c='U', phase='Final', groupe='FINALS'),
         _m('2025-04-08', 'XXX', 'YYY', 80, 70, c='U', phase='Final', groupe='FINALS'), _m('2025-03-30', 'XXX', 'ZZZ', 80, 70, c='U', phase='Final', groupe='SEMIFINAL 1')]
    M += [_m(f'2025-06-{d:02d}', 'OKC', 'IND', 100, 90 if d != 10 else 105, c='N', saison=2024, phase='finales') for d in (5, 7, 10, 12, 14)]
    T = PB.titres(M)
    assert T[('E', 'AAA')] == [2025] and T[('U', 'XXX')] == [2025] and T[('N', 'OKC')] == [2024] and ('U', 'ZZZ') not in T
    # NBA : une dernière série jouée en même temps qu'une autre n'est pas la finale (finale absente des données)
    N2 = [_m(f'2021-06-{d:02d}', 'PHX', 'LAC', 110, 100, c='N', saison=2020, phase='finales') for d in (20, 22, 24, 26)]
    N2 += [_m(f'2021-06-{d:02d}', 'MIL', 'ATL', 110, 100, c='N', saison=2020, phase='finales') for d in (21, 23, 25, 27)]
    assert not any(k[0] == 'N' and 2020 in v for k, v in PB.titres(N2).items())
    G = PB.grands(M)
    assert G[('E', 'AAA')]['pf'] == [3, 3] and G[('E', 'AAA')]['ff'] == [2, 2] and G[('E', 'AAA')]['ff_n'] == 1
    assert G[('U', 'XXX')]['pf'] == [4, 3] and G[('N', 'IND')]['pf'] == [5, 1]
    assert PB.palmares('E', G[('E', 'AAA')], 'fr').startswith('1 titre (2026) · 1 Final Four (2 victoires, 0 défaite)')
    assert PB.palmares('N', G[('N', 'IND')], 'fr') == 'Aucun titre depuis 2015-16 · play-offs : 1 victoire, 4 défaites (saisons 2015-16 et suivantes).'


def _PG():
    P = {('E', 'AAA'): {'n': 40, 'depuis': '2025-01-01', 'fin': '2026-12-01', 'tout': [40, 30], 'mt_v': [25, 22], 'mt_r': [15, 8], 'serre': [16, 11],
                        'q4': [40, 24], 'b2b': [10, 6]},
         ('E', 'OLD'): {'n': 40, 'depuis': '2020-01-01', 'fin': '2021-05-01', 'tout': [40, 30], 'mt_r': [20, 19]},
         ('N', 'OKC'): {'n': 80, 'depuis': '2025-01-01', 'fin': '2026-12-01', 'tout': [80, 60], 'mt_v': [50, 45]}}
    G = {('E', 'AAA'): {'pf': [30, 20], 'ff': [6, 4], 'ff_n': 3, 'titres': [2014]}, ('N', 'OKC'): {'pf': [40, 25], 'ff': [0, 0], 'ff_n': 0, 'titres': [2024]}}
    return P, G


def test_bloc_et_faq():
    P, G = _PG()
    h, ld = PB.bloc_equipe('E', 'AAA', 'Alpha', P, G, 'fr', pct=True)
    assert 'Le profil de ses matchs' in h and "Quel est le bilan de Alpha quand l&#x27;équipe est menée à la mi-temps ?" in h
    assert '8 victoires sur 15 (53 %)' in h and '1 titre (2015) · 3 Final Four' in h
    assert ld['@type'] == 'FAQPage' and len(ld['mainEntity']) == 6
    h, ld = PB.bloc_equipe('N', 'OKC', 'Oklahoma City Thunder', P, G, 'en', pct=False)
    assert not re.search(r'\d\s*%', h) and '45 wins out of 50, over the last 24 months.' in h and '1 title (2025)' in h
    assert PB.bloc_equipe('U', 'ZZZ', 'Z', P, G, 'fr') == ('', None)
    for x in (PB.bloc_equipe('E', 'AAA', 'Alpha', P, G, 'fr')[0], PB.bloc_equipe('E', 'AAA', 'Alpha', P, G, 'en')[0]):
        for mot in INTERDITS:
            assert not re.search(mot, x), mot


def test_json_et_curiosites():
    P, G = _PG()
    J = PB.json_app(P, G)
    assert J['E']['AAA']['g'] == {'pf': [30, 20], 'ff': [6, 4], 'ff_n': 3, 't': [2015]} and 'fin' not in J['E']['AAA'] and J['N']['OKC']['mt_v'] == [50, 45]
    C = PB.curiosites(P, G, 'E', '2026-12-11')
    assert [z[0] for z in C['mt_r']] == ['AAA'] and C['titres'] == [('AAA', 1, [2015])] and C['pf'][0][:2] == ('AAA', 20 / 30)   # OLD : plus active
    h = PB.corps_curiosites('N', P, G, '2026-12-11', lambda c: c, 'fr', pct=False)
    assert 'OKC' in h and not re.search(r'\d\s*%', h)


def test_tranches():
    joues = [{'id': f'e{i}', 'pd': 80 if i % 4 else 70, 'pe': 75} for i in range(8)]
    Pp = {f'e{i}': 70.0 for i in range(8)}
    Pp['e0'] = 30.0                                                       # l'extérieur favori à 70 %, et il gagne (70-75)
    R = PBK.bandes_favori(joues, Pp)
    assert [(a, k) for a, b, k, pm, g in R] == [(50, 0), (55, 0), (65, 8), (80, 0)]
    assert R[2][4] == 7 / 8 and R[2][3] == 70.0
    h = PBK.page_tranches(joues, Pp, None, 'fr')
    assert "L&#x27;algo tient-il ses % ?" in h and '8 matchs jugés' in h and 'l&amp;#x27;' not in h and not re.search(r'(?i)favou?ri', h)
    for mot in INTERDITS:
        assert not re.search(mot, h.split('<footer>')[0]), mot


def test_branchements():
    s = (R / 'basket' / 'pages_basket.py').read_text(encoding='utf-8')
    assert "charger_profils(brut)                                        # 889" in s and 'r2.put(CLE_PROFILS, pj.encode' in s and "ecrire({'basket/profils.json': pj}, o.sortie)" in s
    assert "poser(L, f'{BASE}/bilan-tranches'" in s and "poser(L, f'{BASE}/curiosites', t_c, jour)" in s
    n = (R / 'basket' / 'nba' / 'pages_nba.py').read_text(encoding='utf-8')
    assert "PB.bloc_equipe('N', x['code'], x['nom'], P.PROFIL['P'], P.PROFIL['G'], L, pct=False)" in n and "poser(L, f'{BASE}/curiosites', t_c, jour)" in n
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    rb = re.compile(re.search(r'export const PAGES_BASKET = /(.+?)/;', w).group(1).replace('\\/', '/'))
    rn = re.compile(re.search(r'export const PAGES_NBA = /(.+?)/;', w).group(1).replace('\\/', '/'))
    for c in ('/basket/curiosites', '/en/basket/curiosites', '/basket/bilan-tranches', '/basket/equipes'):
        assert rb.match(c), c
    assert rn.match('/nba/curiosites') and rn.match('/en/nba/curiosites') and not rb.match('/basket/curiosites-x')
    assert "if (url.pathname === '/basket/profils.json')" in w and "'site/algo/basket/profils.json'" in w
    b = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    assert '${carteProfil889(m)}${carteCles874(m)}' in b and "fetch('/basket/profils.json'" in b
    i = b.index('// 889 (11/12/2026'); j = b.index('function carteCles874(m) {', i)
    for mot in INTERDITS:
        assert not re.search(mot, b[i:j].split('\n', 3)[-1]), mot


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '889']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
