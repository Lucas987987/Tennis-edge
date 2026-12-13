"""810 : la Demande en direct refaite — modèle du RESTANT d'un joueur (minutes restantes probables, rendement du match,
loi du restant apprise), appris sur 2021-22 → 2025-26, jugé une fois sur 2026-27. Règle écrite avant, modèle scalaire =
vecteurs = JavaScript de la page, sortie, branchement."""
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_direct_joueurs_810 as E  # noqa: E402

HTML = (R / 'algo/basket.html').read_text(encoding='utf-8')
SRC = (R / 'basket/etude_direct_joueurs_810.py').read_text(encoding='utf-8')
RAP = json.loads((R / 'basket/etude_direct_joueurs_810.json').read_text(encoding='utf-8'))
PM = [0.99, 100.0, 1.4, 0.4, 0.8, 0.3]
VERIFIE = {'E': ['rebonds_def', 'passes', 't2_tentes', 'fautes_provoquees'], 'U': ['points', 'rebonds', 'rebonds_off', 't2_tentes', 'evaluation']}


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_avant():
    d = E.__doc__
    assert d.index('RÈGLE') < d.index('FORME DU MODÈLE') < d.index('AMENDEMENT DU POINT 3') < d.index("NOTES D'EXÉCUTION") < d.index('Usage :')
    assert E.APPRENDRE == (2021, 2025) and E.JUGER == 2026 and E.VALID_APPRENDRE == (2021, 2024) and E.VALID_REGARDER == 2025
    assert (E.SEUIL_CAS, E.SEUIL_TRANCHE, E.SEUIL_ECART, E.MAX_Q, E.P_MIN, E.P_MAX) == (1000, 200, 3.0, 6, 0.05, 0.95)
    assert E.FENETRE == (0.125, 0.875) and E.R_INST == [E.E7.temps_direct(q, f'{s // 60:02d}:{s % 60:02d}')[1] for q, s in E.INSTANTS]
    assert [n for n, _ in E.MOMENTS] == ['début', 'milieu', 'fin'] and sorted(k for _, ks in E.MOMENTS for k in ks) == list(range(7))
    assert len(E.BORNES_GROUPES) == 11 and E.BORNES_GROUPES[0] == 0 and E.BORNES_GROUPES[-1] == 1
    assert RAP['regle'].startswith('(écrite ici AVANT') and "NOTES D'EXÉCUTION" not in RAP['regle'] and 'AMENDEMENT' in RAP['regle']
    for txt in (SRC, json.dumps(RAP, ensure_ascii=False)):
        assert 'marché' not in txt.lower() and 'bookmaker' not in txt.lower()


# ------------------------------------------------------------------------------------------------- le modèle
def test_minutes_restantes():
    f = E.minutes_restantes
    assert f(PM, 25, 20, 0.5, 5, 1, 0) == 0 and f(PM, 25, 20, 0, 0, 1, 0) == 0          # éliminé, match fini
    base = f(PM, 25, 12, 0.5, 1, 0, 2)
    assert 0 < base < 20.5
    assert f(PM, 25, 12, 0.5, 1, 1, 2) > base                                            # sur le terrain : un peu plus
    assert f(PM, 25, 12, 0.5, 4, 0, 2) < base                                            # gêné par les fautes
    assert f(PM, 25, 12, 0.5, 2, 0, 2) == pytest.approx(base)                            # 2 fautes à la mi-temps : pas de gêne
    assert f(PM, 32, 16, 0.25, 1, 0, 25) < f(PM, 32, 16, 0.25, 1, 0, 3)                  # match plié : le cadre joue moins
    assert f(PM, 6, 2, 0.25, 0, 0, 25) > f(PM, 6, 2, 0.25, 0, 0, 3)                      # … et le remplaçant plus
    assert f(PM, 30, 20, 0.5, 0, 0, 0) > f(PM, 10, 20, 0.5, 0, 0, 0)                     # minutes attendues
    assert f(PM, 20, 18, 0.5, 0, 0, 0) > f(PM, 20, 4, 0.5, 0, 0, 0)                      # minutes déjà jouées
    assert f(PM, 40, 35, 0.125, 0, 1, 0) <= 5 + 5                                        # jamais plus que le temps restant (prolongation comprise)
    # prolongation : plus probable quand le score est serré en fin de match
    assert f(PM, 40, 35, 0.125, 0, 1, 0) > 40 * 0.125 * 0.9 and f([1, 1e9, 1.4, 0, 0, 0.3], 40, 0, 0.125, 0, 1, 0) > 5


def test_attendu_restant():
    P = [1.0, 0.0, 50.0]
    mr = E.minutes_restantes(PM, 25, 12, 0.5, 1, 0, 2)
    assert E.attendu_restant(PM, P, 'points', 12.5, 25, 6, 12, 0.5, 1, 0, 2) == pytest.approx((50 * 0.5 + 6) / 62 * mr)
    assert E.attendu_restant(PM, P, 'minutes', 25, 25, 12, 12, 0.5, 1, 0, 2) == pytest.approx(mr)
    chaud = E.attendu_restant(PM, P, 'points', 12.5, 25, 14, 12, 0.5, 1, 0, 2)
    froid = E.attendu_restant(PM, P, 'points', 12.5, 25, 0, 12, 0.5, 1, 0, 2)
    assert froid < E.attendu_restant(PM, P, 'points', 12.5, 25, 6, 12, 0.5, 1, 0, 2) < chaud       # rétréci vers le match en cours
    assert E.attendu_restant(PM, [1, 0, 1e9], 'points', 12.5, 25, 14, 12, 0.5, 1, 0, 2) == pytest.approx(0.5 * mr)   # K immense : avant-match seul
    assert E.attendu_restant(PM, P, 'rebonds', 0.0, 0.0, 0, 0, 0.5, 0, 0, 0) == 0
    assert E.attendu_restant(PM, P, 'evaluation', 2.0, 20, -9, 10, 0.5, 0, 0, 0) < 0 == E.attendu_restant(PM, P, 'points', 2.0, 20, -9, 10, 0.5, 0, 0, 0)


TAB = [[1.0, 0.5, 0.2, 0.0], [3.0, 0.9, 0.6, 0.3]]


def test_lire_table():
    s = [1.0, 2.0, 3.0]
    assert E.lire_table(TAB, s, 0.2, 1) == 0.5 and E.lire_table(TAB, s, 9, 3) == 0.3       # hors des groupes : le plus proche
    assert E.lire_table(TAB, s, 2.0, 2) == pytest.approx(0.4) and E.lire_table(TAB, s, 2.5, 1) == pytest.approx(0.8)
    assert E.lire_table(TAB, s, 3.0, 4) == 0 and E.lire_table(TAB, s, 3.0, 0.5) == 0.9
    sm = [0.05, 1.0, 2.0]                                                                    # minutes : entre deux seuils
    assert E.lire_table(TAB, sm, 3.0, 0.525) == pytest.approx(0.75) and E.lire_table(TAB, sm, 3.0, 1.5) == pytest.approx(0.45)
    assert E.lire_table([TAB[0]], s, 7, 2) == 0.2


def _S():
    return {'p': [1.0, 0.0, 50.0], 's': [1.0, 2.0, 3.0], 't': [TAB] * 3 + [[[1.0, 0.4, 0.1, 0.0], [3.0, 0.8, 0.5, 0.2]]] * 4}


def test_p_direct_810():
    S = _S()
    a = (12.5, 25, 6, 12, 1, 0, 2)
    assert E.p_direct_810(PM, S, 'points', 6, *a, 0.5) == 1.0 and E.p_direct_810(PM, S, 'points', 5, *a, 0.05) == 1.0
    assert E.p_direct_810(PM, S, 'points', 8, *a, 0.5, 5) is None                          # prolongation : pas de %
    assert E.p_direct_810(PM, S, 'points', 8, *a, 0.1) is None and E.p_direct_810(PM, S, 'points', 8, *a, 0.9) is None   # hors fenêtre
    assert E.p_direct_810(PM, None, 'points', 8, *a, 0.5) is None and E.p_direct_810(None, S, 'points', 8, *a, 0.5) is None
    assert E.p_direct_810(PM, S, 'points', 8, 12.5, 25, 6, 12, 5, 0, 2, 0.5) == 0.0        # éliminé
    assert E.p_direct_810(PM, S, 'points', 1, 0.0, 0.0, 0, 0, 0, 0, 2, 0.5) == 0.0         # rien à attendre
    p = [E.p_direct_810(PM, S, 'points', n, *a, 0.5) for n in (7, 8, 9, 10)]
    assert 1 > p[0] > p[1] > p[2] > p[3] == 0
    mu = E.attendu_restant(PM, S['p'], 'points', *a[:4], 0.5, *a[4:])
    assert p[0] == pytest.approx(E.lire_table(S['t'][3], S['s'], mu, 1))                   # à un instantané : sa table
    mu2 = E.attendu_restant(PM, S['p'], 'points', *a[:4], 0.5625, *a[4:])                  # entre deux : moitié-moitié
    assert E.p_direct_810(PM, S, 'points', 7, *a, 0.5625) == pytest.approx((E.lire_table(S['t'][2], S['s'], mu2, 1) + E.lire_table(S['t'][3], S['s'], mu2, 1)) / 2)
    assert E.p_direct_810(PM, S, 'points', 7, *a, 0.875) is not None and E.p_direct_810(PM, S, 'points', 7, *a, 0.125) is not None


def test_vecteur_egal_scalaire():
    rs = np.random.RandomState(810)
    n = 600
    m0, mj, r = rs.uniform(0, 36, n), rs.uniform(0, 30, n), rs.choice(E.R_INST, n)
    fa, te, ec = rs.randint(0, 6, n).astype(float), rs.randint(0, 2, n).astype(float), rs.randint(0, 35, n).astype(float)
    v = E.v_minutes_restantes(PM, m0, mj, r, fa, te, ec)
    assert np.abs(v - np.array([E.minutes_restantes(PM, *x) for x in zip(m0, mj, r, fa, te, ec)])).max() < 1e-9
    k = np.array([E.R_INST.index(x) for x in r])
    for stat, comp in (('passes', 'E'), ('points', 'U'), ('evaluation', 'U')):
        S = RAP['modele'][comp]['stats'][stat]
        Pm = RAP['modele'][comp]['min']
        s0, cur = np.round(rs.uniform(0, 22, n), 1), rs.randint(-3 if stat == 'evaluation' else 0, 14, n).astype(float)
        mr = E.v_minutes_restantes(Pm, m0, mj, r, fa, te, ec)
        mu = E.v_attendu(S['p'], stat, s0, m0, cur, mj, r, mr)
        N = cur + rs.randint(1, 9, n)
        pv = E.v_p(S, stat, mu, N - cur, k)
        ps = np.array([E.p_direct_810(Pm, S, stat, *x) for x in zip(N, s0, m0, cur, mj, fa, te, ec, r)], float)
        ok = fa < 5
        assert ok.sum() > 300 and np.abs(pv - ps)[ok].max() < 1e-9 and ((pv[ok] > 0) & (pv[ok] < 1)).sum() > 100


def _cas(n_par=150):
    rnd = random.Random(810)
    cas = []
    for comp, L in VERIFIE.items():
        for s in L + ['minutes']:
            for _ in range(n_par):
                cur = rnd.choice([0, 0, 1, 2, 5, 9, -3 if s == 'evaluation' else 3]) if s != 'minutes' else round(rnd.uniform(0, 30), 2)
                cas.append([comp, s, int(cur) + rnd.choice([0, 1, 1, 2, 3, 5, 8]), round(rnd.uniform(0, 25), 1), round(rnd.uniform(0, 35), 1), cur,
                            round(rnd.uniform(0, 30), 2), rnd.choice([0, 1, 3, 4, 5]), rnd.choice([0, 1]), rnd.choice([0, 3, 8, 15, 30]),
                            rnd.choice([0.875, 0.5, 0.125, 0.3, 0.71, 0.05, 0.9, 0.126, 0.874]), rnd.choice([1, 2, 4, 4, 5])])
    return cas


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_egal_python(tmp_path):
    """Les fonctions mêmes de la page (minRestantes810, attendu810, lireTable810, pDirect810) contre le Python, à 1e-9."""
    a = HTML.index('const R810 = ')
    js = HTML[a:HTML.index('function blocDemande(m) {', a)]
    assert all(f'function {f}(' in js for f in ('minRestantes810', 'attendu810', 'lireTable810', 'pDirect810'))
    assert 'D.' not in re.sub(r'//.*', '', js) and 'document' not in js                    # fonctions pures
    M = {c: {'min': RAP['modele'][c]['min'], 'stats': dict(RAP['modele'][c]['stats'])} for c in 'EU'}
    for c in 'EU':                                    # une statistique « minutes » d'essai (K sans objet) pour couvrir sa branche
        M[c]['stats']['minutes'] = {'p': [0.98, 0.08, 0.0], 's': [0.05, 1.0, 2.0, 3.0], 't': [[[0.5, 0.6, 0.3, 0.1, 0.0], [6.0, 0.95, 0.9, 0.8, 0.7]]] * 7}
    cas = _cas()
    t = tmp_path / 'd.js'
    t.write_text(js + f"const M = {json.dumps(M)}, cas = {json.dumps(cas)};\n"
                 "console.log(JSON.stringify(cas.map(c => { const X = M[c[0]]; return [pDirect810(X.min, X.stats[c[1]], ...c.slice(1)),"
                 " attendu810(X.min, X.stats[c[1]].p, c[1], c[3], c[4], c[5], c[6], c[10], c[7], c[8], c[9]),"
                 " minRestantes810(X.min, c[4], c[6], c[10], c[7], c[8], c[9])]; })));", encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(t)], capture_output=True, text=True, check=True).stdout)
    entre = 0
    for c, (pj, muj, mrj) in zip(cas, o):
        X = M[c[0]]
        pp = E.p_direct_810(X['min'], X['stats'][c[1]], *c[1:])
        assert mrj == pytest.approx(E.minutes_restantes(X['min'], c[4], c[6], c[10], c[7], c[8], c[9]), abs=1e-9)
        assert muj == pytest.approx(E.attendu_restant(X['min'], X['stats'][c[1]]['p'], c[1], c[3], c[4], c[5], c[6], c[10], c[7], c[8], c[9]), abs=1e-9)
        assert (pp is None) == (pj is None)
        if pp is not None:
            assert pj == pytest.approx(pp, abs=1e-9)
            entre += 0 < pp < 1
    assert entre > 300 and sum(x[0] is None for x in o) > 100


# ------------------------------------------------------------------------------------------------- données, apprentissage
EV = [[1, '', '', '', 'BP', None, None], [1, '09:40', 'AAA', 'P1', '2FGM', 2, None], [1, '05:00', 'AAA', 'P1', 'OUT', None, None],
      [1, '05:00', 'AAA', 'P3', 'IN', None, None], [1, '04:59', 'BBB', 'P9', '3FGM', 2, 3], [1, '', '', '', 'EP', None, None],
      [2, '10:00', 'AAA', 'P1', 'IN', None, None], [2, '10:00', 'AAA', 'P3', 'OUT', None, None], [2, '08:00', 'AAA', 'P1', '3FGM', 5, 3],
      [3, '06:00', 'BBB', 'P9', '2FGM', 5, 5], [4, '04:00', 'AAA', 'P1', '2FGM', 7, 5], [4, '', '', '', 'EG', None, None]]


def test_contexte():
    terrain, ecarts, prol = E.contexte(EV, [('AAA', 'P1'), ('BBB', 'P9')])
    assert prol == 0 and ecarts == [2, 1, 2, 2, 0, 0, 0]                 # l'événement marqué 05:00 compte, celui de 04:59 non
    assert terrain[('AAA', 'P1')] == [0, 0, 1, 1, 1, 1, 1]               # sorti à 05:00 du 1er quart, rentré au début du 2e
    assert terrain[('AAA', 'P3')] == [1, 1, 0, 0, 0, 0, 0] and terrain[('BBB', 'P9')] == [1] * 7
    assert E.contexte(EV + [[5, '03:00', 'AAA', 'P1', '2FGM', 9, 7]], [])[2] == 1


def _tableaux(n=400, graine=3):
    rs = np.random.RandomState(graine)
    X = []
    for i in range(n):
        s0, m0 = round(float(rs.uniform(1, 14)), 1), round(float(rs.uniform(8, 32)), 1)
        final = rs.poisson(s0)
        inst = np.zeros((7, 18), np.float32)
        parts = np.array([0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875])
        inst[:, E.IDX['points']] = np.floor(final * parts)
        inst[:, 0] = m0 * parts
        if i % 40 == 0:
            inst[4:, E.IDX['fautes']] = 5
        reel = np.zeros(18, np.float32)
        reel[E.IDX['points']], reel[0] = final, m0
        s0s = np.full(len(E.STATS_PAGE), s0)
        s0s[E.STATS_PAGE.index('minutes')] = m0
        X.append({'i': i // 8, 'comp': 'E', 'saison': 2021 + i % 6, 'pid': f'P{i}', 's0': s0s, 'inst': inst, 'reel': reel,
                  'conc': np.ones(18, bool), 'terrain': rs.randint(0, 2, 7).astype(np.int8), 'ecart': rs.randint(0, 20, 7).astype(np.float32), 'prol': 0})
    return E.tableaux(X)


def test_loi_questions_et_jugement():
    A = _tableaux()
    S = E.de_stat(A, 'points')
    mr = E.v_minutes_restantes(PM, A['m0'], A['mj'], A['r'], A['fautes'], A['terrain'], A['ecart'])
    mu = E.v_attendu([1.0, 0.0, 50.0], 'points', S['s0'], A['m0'], S['cur'], A['mj'], A['r'], mr)
    L = E.apprendre_loi(A, S, 'points', mu, (2021, 2025))
    assert len(L['t']) == 7 and all(1 <= len(T) <= 10 for T in L['t']) and L['s'][:3] == [1.0, 2.0, 3.0]
    for T in L['t']:
        assert all(a[0] < b[0] for a, b in zip(T, T[1:])) and all(len(l) == len(L['s']) + 1 for l in T)
        assert all(l[j] >= l[j + 1] for l in T for j in range(1, len(l) - 1)) and all(0 <= v <= 1 for l in T for v in l[1:])
    Sm = dict(p=[1.0, 0.0, 50.0], **L)
    p, y, o = E.questions(A, S, Sm, 'points', mu, A['saison'] <= 2025)
    assert len(p) and p.min() >= 0.05 and p.max() <= 0.95 and set(np.unique(y)) <= {0.0, 1.0} and np.bincount(o).max() <= 6
    assert not (A['fautes'][o] >= 5).any()                                  # joueur éliminé : aucune question
    J = E.juger(A, S, Sm, 'points', mu, (2026, 2026))
    assert J['cas'] < 1000 and J['provisoire'] is True and J['verifie'] is False       # moins de 1 000 cas : jamais « vérifié »
    assert set(J['moments']) == {'début', 'milieu', 'fin'} and J['questions'] == sum(v['questions'] for v in J['moments'].values())
    Lm = E.apprendre_loi(A, E.de_stat(A, 'minutes'), 'minutes', mr, (2021, 2025))
    assert Lm['s'][0] == 0.05 and Lm['s'][1] == 1.0


def test_fiabilite_critere():
    p = np.array([0.25] * 300 + [0.75] * 100)
    y = np.array([1] * 60 + [0] * 240 + [1] * 50 + [0] * 50)                # 25 → 20 % : 5 points ; 75 → 50 mais < 200 questions
    f = E.fiabilite(p, y)
    assert f['ok'] is False and f['pire_ecart'] == 5.0 and f['questions'] == 400
    assert E.fiabilite(p, np.array([1] * 69 + [0] * 231 + [1] * 50 + [0] * 50))['ok'] is True
    assert E.fiabilite(np.zeros(0), np.zeros(0))['ok'] is False


def test_arrondi():
    assert E.arr(198.1234) == 198.1 and E.arr(0.043219) == 0.04322 and E.arr(0) == 0.0 and E.arr(-1.23456) == -1.235


# ------------------------------------------------------------------------------------------------- la sortie
def test_sortie_et_verdicts():
    assert (R / 'basket/etude_direct_joueurs_810.json').stat().st_size < 300_000
    assert RAP['paquet'] == 810 and RAP['etat'] == 'terminé' and RAP['fenetre'] == [0.125, 0.875]
    assert RAP['periodes']['apprise'] == '2021-22 → 2025-26' and RAP['periodes']['jugee'] == '2026-27'
    assert RAP['verifie'] == VERIFIE and RAP['provisoire'] == {'E': [], 'U': []}
    assert RAP['non_juge']['E'] == {} and list(RAP['non_juge']['U']) == ['minutes']
    for c in 'EU':
        C = RAP['controle'][c]
        assert C['incoherents'] == 0 and C['matchs_2026_27_coherents'] >= 100 and C['lignes_2026_27'] >= 2000
        assert set(RAP['stats'][c]) | set(RAP['non_juge'][c]) == set(E.STATS_PAGE)
        Pm = RAP['modele'][c]['min']
        assert len(Pm) == 6 and Pm == list(RAP['minutes_modele'][c]['parametres'].values()) and Pm[1] > 0 and Pm[2] > 0
        assert set(RAP['modele'][c]['stats']) == set(RAP['verifie'][c])                  # tables publiées : les vérifiées seulement
        for s, x in RAP['stats'][c].items():
            J = x['jugement_2026_27']
            assert len(x['parametres']) == 3 and J['cas'] >= 1000 and not J['provisoire']
            blocs = [J['global']] + [J['moments'][k] for k in ('début', 'milieu', 'fin')]
            assert J['questions'] == J['global']['questions'] == sum(b['questions'] for b in blocs[1:])
            pres = all(abs(t[2] - t[3]) <= 3.06 for b in blocs for t in b['tranches'] if t[1] >= 200)
            loin = any(abs(t[2] - t[3]) > 3.11 for b in blocs for t in b['tranches'] if t[1] >= 200)
            assert J['calibree'] == all(b['ok'] for b in blocs) == J['verifie'] == (s in RAP['verifie'][c])
            assert (not J['verifie'] or pres) and (not loin or not J['verifie'])          # tranches arrondies au dixième : marge de 0,06
            assert J['pire_ecart'] == max(b['pire_ecart'] for b in blocs) and (J['pire_ecart'] <= 3.0) == J['verifie']
            assert all(5 <= t[2] <= 95 for b in blocs for t in b['tranches'])
            assert set(x['validation_interne']['moments']) == {'début', 'milieu', 'fin'}
            if s in RAP['modele'][c]['stats']:
                S = RAP['modele'][c]['stats'][s]
                assert S['p'] == list(x['parametres'].values()) and len(S['t']) == 7 and len(S['s']) <= E.MAX_COL
                assert all(len(l) == len(S['s']) + 1 for T in S['t'] for l in T) and all(a[0] < b[0] for T in S['t'] for a, b in zip(T, T[1:]))


# ------------------------------------------------------------------------------------------------- branchement
def test_previsions_publie(tmp_path):
    import previsions as PV
    D8 = PV.direct_810(True)
    assert {c: list(x['stats']) for c, x in D8.items()} == VERIFIE
    for c in 'EU':
        assert D8[c]['min'] == RAP['modele'][c]['min'] and D8[c]['stats'] == RAP['modele'][c]['stats']
    D0 = PV.direct_810(False)                               # centres 783 non branchés : pas de modèle appris sur ces valeurs-là
    assert 't2_tentes' not in D0['E']['stats'] and 'points' not in D0['U']['stats'] and 't2_tentes' not in D0['U']['stats']
    assert 'passes' in D0['E']['stats'] and 'rebonds' in D0['U']['stats']
    assert PV.direct_810(True, str(tmp_path / 'absent.json')) == {}
    d = json.loads(json.dumps(RAP))
    d['modele']['E']['stats']['passes']['p'] = [1.0, 'x', 3.0]             # paramètres abîmés : la statistique n'est pas publiée
    d['modele']['U']['min'] = [1, 2, 3]                                    # modèle de minutes abîmé : rien pour la compétition
    d['stats']['E']['rebonds_def']['jugement_2026_27']['verifie'] = False  # liste et verdict en désaccord : pas publié
    f = tmp_path / 'e.json'
    f.write_text(json.dumps(d), encoding='utf-8')
    X = PV.direct_810(True, str(f))
    assert list(X) == ['E'] and sorted(X['E']['stats']) == ['fautes_provoquees', 't2_tentes']
    d['etat'] = 'en cours'
    f.write_text(json.dumps(d), encoding='utf-8')
    assert PV.direct_810(True, str(f)) == {}
    src = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert "'direct_810': sans_v2(direct_810(bool(p783)), faits_v2)" in src
    assert "('direct_ok', 'direct_corr', 'direct_fenetre'), direct_807_v2(bool(p783), faits_v2)" in src      # 807/809 (916 : sans les stats v2)
    assert len(json.dumps(D8, separators=(',', ':'))) < 120_000


def test_page():
    assert "estimation en direct · vérifiée sur la saison en cours" in HTML and "live estimate · checked on the current season" in HTML
    a = HTML.index('  if (jl) {')
    direct = HTML[a:HTML.index('  } else if (Q) {', a)]
    # le nouveau modèle seulement pour une (compétition, statistique) publiée ; sinon le comportement 809, inchangé
    assert "const M8 = (D.direct_810 || {})[m.comp], S8 = M8 && M8.stats ? M8.stats[k] : null;" in direct
    assert "const v8 = S8 && j.s.minutes && reste > 0 && !dehors ? pDirect810(M8.min, S8, k, E.dn, s[0], j.s.minutes[0], cur, jl[0] || 0, jl[15] || 0, jl[18] ? 1 : 0, Math.abs(dirM.a - dirM.b) || 0, r, dirM.q || 1) : null;" in direct
    assert direct.index('const okD = ') < direct.index('const v8 = ') < direct.index('if (v8 != null) rep = ') < direct.index('    else\n    rep = `<div class="rep">${reste <= 0 ?')
    assert "Pas de % en direct ici" in direct and "estimation en direct · vérifié sur 2021-2026" in direct      # 809 et 807 toujours là
    assert 'cj(' not in direct and 'corrigeSerie' not in direct and 'marché' not in direct.lower()               # ni cote juste ni séries en direct
    assert direct.count('pDirect810(') == 1 and 'pDirect810' not in HTML[HTML.index('  } else if (Q) {', a):]     # en direct uniquement
    assert "Donnée de 5 minutes de jeu à 5 minutes de la fin." in direct and "Given from 5 minutes played to 5 minutes from the end." in direct


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_script_de_la_page_valide(tmp_path):
    sc = re.findall(r'<script(?![^>]*src)(?![^>]*ld\+json)[^>]*>(.*?)</script>', HTML, re.S)
    t = tmp_path / 'page.js'
    t.write_text(max(sc, key=len), encoding='utf-8')
    assert subprocess.run(['node', '--check', str(t)], capture_output=True).returncode == 0


def test_journal():
    Jn = json.loads((R / 'simulateur/journal_changements.json').read_text(encoding='utf-8'))['changements']
    x = [c for c in Jn if c.get('paquet') == 810]
    assert len(x) == 1 and x[0]['date'] == '2026-12-08' and x[0]['statut']
    for f in ('basket/etude_direct_joueurs_810.py', 'basket/etude_direct_joueurs_810.json', 'basket/previsions.py', 'basket/nba/previsions_nba.py', 'algo/basket.html',
              'tests/test_basket_direct_joueurs_810.py', 'simulateur/journal_changements.json'):
        assert f in x[0]['fichiers'] and (R / f).exists()
    assert 'marché' not in json.dumps(x[0], ensure_ascii=False).lower()
