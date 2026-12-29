"""791 : les « séries » dans le % « au moins N » (basket/etude_series.py). Règle écrite avant, jugé une seule fois sur
2020-21 + 2021-26, compétition par compétition ; branché dans basket/previsions.py et algo/basket.html (avant-match).
Sans réseau ; ni yaml, ni Pillow, ni scikit-learn."""
import datetime as dt
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_series as S  # noqa: E402
import etude_questions as EQ  # noqa: E402
import etude_joueurs as EJ  # noqa: E402
import previsions as P  # noqa: E402

SRC = (R / 'basket/etude_series.py').read_text(encoding='utf-8')
PREV = (R / 'basket/previsions.py').read_text(encoding='utf-8')
HTML = (R / 'algo/basket.html').read_text(encoding='utf-8')
SORTIE = R / 'basket/etude_series.json'
RETENUS = {'E': ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'rebonds_off', 'rebonds', 'passes',
                 'interceptions', 'fautes', 'fautes_provoquees'],
           'U': ['points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_tentes', 'rebonds_def', 'passes', 'interceptions']}


@pytest.fixture(scope='module')
def rap():
    assert SORTIE.exists(), 'basket/etude_series.json manque : lancer python basket/etude_series.py'
    return json.loads(SORTIE.read_text(encoding='utf-8'))


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_en_tete_avant_tout_calcul():
    tete = SRC[:SRC.index('import datetime')]
    for mot in ('AVANT tout calcul', 'elle ne bouge plus', 'UNE SEULE FOIS', 'TOUJOURS À PART', 'TROIS variantes', 'ARRONDIE à une décimale',
                '2008-09 → 2014-15', '2015-16 → 2019-20', '2008-09 → 2019-20', '2020-21 + 2021-22 → 2025-26', 'plus de 3 erreurs types',
                'PAR GRAPPES', 'par match ET par joueur', 'PLUS GRANDE', '1 000 cas', "au moins 200 questions", '≤ 3 points',
                'QUATRE conditions', 'Rien n\'est\n    rattrapé après coup', 'saison en cours et la saison précédente', 'Aucune constante',
                'En direct, la correction ne s\'applique PAS', 'aucune cote'):
        assert mot in tete, mot
    assert tete.index('RÈGLE') < tete.index("NOTES D'EXÉCUTION")
    assert not re.search(r'bookmaker|marché|\bpari', SRC, flags=re.I)
    for src in (SRC, pathlib.Path(__file__).read_text(encoding='utf-8')):
        imports = re.findall(r'^\s*(?:import|from)\s+([\w.]+)', src, flags=re.M)
        assert not {i.split('.')[0] for i in imports} & {'yaml', 'PIL', 'sklearn', 'scipy', 'pandas', 'requests', 'urllib'}


def test_constantes_conformes_a_la_regle():
    assert S.REGLAGE == (2008, 2014) and S.VALIDATION == (2015, 2019) and S.APPRENDRE == (2008, 2019) and S.JUGER == (2020, 2025)
    assert S.LONGUEURS == (5, 10) and S.VARIANTES == {'V5': (5,), 'V10': (10,), 'V5+10': (5, 10)}
    assert S.EPS == 0.005 and S.SEUIL_N == 1000 and S.SEUIL_SE == 3.0 and S.GRANDES == ('points', 'minutes', 'evaluation')
    assert 'APRÈS le jugement' in S.NOTES


# ------------------------------------------------------------------------------------------------- la correction
def test_x_serie_et_correction():
    v = [12, 3, 8, 5, 5, 0, 9, 4, 6, 7]                       # le plus récent d'abord
    assert S.x_serie(v, 5, 0.6, 5) == pytest.approx((4 - 5 * 0.6) / 5)
    assert S.x_serie(v, 5, 0.6, 10) == pytest.approx((7 - 10 * 0.6) / 10)
    assert S.x_serie(v[:3], 5, 0.6, 10) == pytest.approx((2 - 3 * 0.6) / 10)   # moins de matchs : poids plus faible
    assert S.x_serie([], 5, 0.6, 5) == 0
    p = S.corriger(0.6, [0.5, 1.2], v, 5)
    assert p == pytest.approx(1 / (1 + math.exp(-(math.log(0.6 / 0.4) + 0.5 * 0.2 + 1.2 * 0.1))))
    assert S.corriger(0.6, [0.0, 1.2], [9] * 10, 5) > 0.6 > S.corriger(0.6, [0.0, 1.2], [1] * 10, 5)
    # sans coefficient, sans match, ou série neutre : le % de la loi, tel quel (même 0 ou 1)
    assert S.corriger(0.6, None, v, 5) == 0.6 and S.corriger(0.6, [0.5, 1.2], [], 5) == 0.6 and S.corriger(1.0, [0.0, 0.0], v, 5) == 1.0
    assert S.corriger(0.5, [0.0, 2.0], [9, 1] * 5, 5) == 0.5
    # un % de 100 ou 0 est ramené à 99,5 / 0,5 % avant correction : jamais d'infini
    assert 0.97 < S.corriger(1.0, [0.0, 1.5], [0] * 10, 5) < 0.995 and 0.005 < S.corriger(0.0, [0.0, 1.5], [9] * 10, 5) < 0.03


def _fictif(stat, n=400, graine=3):
    rng = np.random.default_rng(graine)
    att = np.round(rng.uniform(0.2, 18, n), 1)
    reel = rng.poisson(att).astype(float)
    der = rng.poisson(att[:, None], (n, 10)).astype(float)
    nb = rng.integers(0, 11, n)
    for i, k in enumerate(nb):
        der[i, k:] = np.nan
    return att, reel, der


def test_grille_et_colonnes_egales_au_calcul_question_par_question():
    commun, _ = S.lois_et_tables()
    for stat in ('points', 't3_reussis', 'passes'):
        loi, T = commun[stat]
        att, reel, der = _fictif(stat)
        Q = S.questions(stat, loi, T, att, reel, der)
        larg = 6 if stat == 'points' else 3
        att_q = att[Q['ligne']]
        assert (Q['n'] >= 1).all() and (np.abs(Q['n'] - np.rint(att_q)) <= larg).all()
        assert len(Q['p']) == sum(1 for a in att for d in range(-larg, larg + 1) if int(round(a)) + d >= 1)   # la grille 758
        assert (Q['y'] == (reel[Q['ligne']] >= Q['n'])).all()
        assert (Q['n5'] <= 5).all() and (Q['k5'] <= Q['n5']).all() and (Q['k10'] <= Q['n10']).all() and (Q['k5'] <= Q['k10']).all()
        for v, coef in (('V5', [1.3]), ('V10', [0.9]), ('V5+10', [0.4, -0.7])):
            a = dict(zip(S.VARIANTES[v], coef))
            pv = S.corrige_v(Q, v, coef)
            ps = [S.corriger(S.p_loi(loi, T, float(att[l]), int(n)), [a.get(5, 0), a.get(10, 0)], [x for x in der[l] if x == x], int(n))
                  for l, n in zip(Q['ligne'], Q['n'])]
            assert np.abs(pv - np.array(ps)).max() < 1e-12
            sans = Q['n10'] == 0
            assert sans.any() and (pv[sans] == Q['p'][sans]).all()            # aucun match passé : le % de la loi


def test_evaluation_garde_les_n_negatifs():
    att, reel, der = np.array([1.2, 0.0]), np.array([3.0, -2.0]), np.full((2, 10), np.nan)
    T = [[-5, 40] + [round(-8 + 0.33 * k, 2) for k in range(49)]]
    Q = S.questions('evaluation', 'ecarts', T, att, reel, der)
    assert len(Q['n']) == 26 and Q['n'].min() == -6
    assert len(S.questions('points', 'ecarts', T, att, reel, der)['n']) == 13     # N ≥ 1 seulement (7 + 6)


def test_ajuster_retrouve_un_coefficient_connu():
    rng = np.random.default_rng(5)
    n = 60000
    p = rng.uniform(0.05, 0.95, n)
    X = np.stack([rng.normal(0, 0.25, n), rng.normal(0, 0.2, n)], 1)
    dec = np.log(p / (1 - p))
    y = (rng.random(n) < 1 / (1 + np.exp(-(dec + X @ np.array([0.5, 1.5]))))).astype(float)
    a = S.ajuster(dec, X, y)
    assert abs(a[0] - 0.5) < 0.12 and abs(a[1] - 1.5) < 0.15
    assert abs(S.ajuster(dec, X[:, :1], (rng.random(n) < p).astype(float))[0]) < 0.12   # rien à trouver : proche de 0
    assert S.ajuster(dec[:0], X[:0], y[:0]) == [0.0, 0.0]


def test_erreur_type_par_grappes_et_fiabilite():
    d = np.array([1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0])
    m, se_g = S.moyenne_grappes(d, np.array([0, 0, 0, 0, 1, 1, 1, 1]))
    _, se_q = S.moyenne_grappes(d, np.arange(8))
    assert m == 0.5 and se_g > 2 * se_q                                         # des questions liées : erreur type plus grande
    assert se_q == pytest.approx(math.sqrt(8 / 7 * 8 * 0.25) / 8)
    assert S.moyenne_grappes(d, np.zeros(8, int))[1] == float('inf')
    rng = np.random.default_rng(2)
    p = rng.random(5000)
    y = (rng.random(5000) < np.clip(p + 0.05, 0, 1)).astype(float)
    assert S.fiabilite_v(p, y) == EQ.fiabilite(list(zip(p.tolist(), y.astype(int).tolist())))
    assert S.fiabilite_v(p, y)['calibree'] is False and S.pire_ecart_v(p, y) > 3
    ll = S.log_loss_v(np.array([0.0, 1.0, 0.5]), np.array([1.0, 1.0, 0.0]))
    assert ll == pytest.approx([-math.log(0.005), -math.log(0.995), -math.log(0.5)])


def test_decision():
    cal = {'calibree': True}
    bon = {'cas': 5000, 'gain': 0.002, 'gain_en_erreurs_types': 4.2, 'fiabilite_corrige': cal, 'pire_ecart_corrige': 1.0}
    assert S.decider({'gain': 0.001}, bon) == (True, 'les quatre conditions sont remplies')
    assert S.decider({'gain': 0.001}, {**bon, 'cas': 999})[0] is False
    assert S.decider({'gain': 0.001}, {**bon, 'gain_en_erreurs_types': 3.0})[0] is False       # strictement plus de 3
    assert S.decider({'gain': 0.001}, {**bon, 'gain': -0.002, 'gain_en_erreurs_types': -4.2})[0] is False
    assert S.decider({'gain': 0.0}, bon)[0] is False and S.decider({}, bon)[0] is False
    ok, raison = S.decider({'gain': 0.001}, {**bon, 'fiabilite_corrige': {'calibree': False}, 'pire_ecart_corrige': 4.03})
    assert ok is False and 'calibration' in raison and '4.03' in raison


def _match(i, comp, saison, joueurs):
    return {'comp': comp, 'saison': saison, 'num': i, 'date': dt.date(saison, 10, 1) + dt.timedelta(days=i), 'dom': 'AAA', 'ext': 'BBB',
            'joueurs': {'AAA': [(pid, np.full(EJ.NS, float(v)), pid) for pid, v in joueurs]}}


def test_historique_seulement_les_matchs_d_avant():
    M = [_match(0, 'E', 2018, [('x', 1)]), _match(1, 'E', 2019, [('x', 2), ('y', 50)]), _match(2, 'U', 2020, [('x', 99)])]
    M += [_match(3 + k, 'E', 2020, [('x', 10 + k)]) for k in range(12)]
    M += [_match(20, 'E', 2021, [('x', 30)]), _match(21, 'E', 2023, [('x', 40)])]          # indices 15 et 16 dans M
    A, prec, ou = S.historiques(M)
    der = lambda i: [float(A[t, 1]) for t in prec[ou[(i, 'x')]] if t >= 0]   # noqa: E731
    assert der(0) == [] and der(1) == [1.0]
    assert der(3) == [2.0]                                # 2020 : la saison 2019 compte, pas 2018 ; pas l'autre compétition
    assert der(4) == [10.0, 2.0] and der(14) == [20.0 - k for k in range(10)]          # le plus récent d'abord, 10 au plus
    assert der(15) == [21.0 - k for k in range(10)]       # la saison précédente compte
    assert der(16) == []                                  # deux saisons d'écart : plus rien
    assert [float(A[t, 1]) for t in prec[ou[(2, 'x')]] if t >= 0] == []


# ------------------------------------------------------------------------------------------------- la sortie
def test_sortie_et_verdicts_conformes_a_la_regle(rap):
    assert SORTIE.stat().st_size < 400_000 and rap['paquet'] == 791
    assert 'AVANT tout calcul' in rap['regle'] and 'APRÈS le jugement' in rap['notes_d_execution']
    commun, par_comp = S.lois_et_tables()
    assert len(commun) == 16 and 'lf_reussis' not in commun and 'contres' not in commun
    for comp in ('E', 'U'):
        assert set(rap['stats'][comp]) == set(commun)                         # les 16 statistiques calibrées, chaque compétition
        for s, b in rap['stats'][comp].items():
            assert b['centre'] == ('etude_783_table_788' if s in par_comp.get(comp, {}) else 'page_758_764')
            assert set(b['variantes']) == set(S.VARIANTES)                    # trois variantes, pas une de plus
            mieux = max(b['variantes'], key=lambda v: b['variantes'][v]['gain'])
            assert b['variantes'][b['variante']]['gain'] == b['variantes'][mieux]['gain']
            a = dict(zip(S.LONGUEURS, b['coef']))
            assert all((a[L] != 0) <= (L in S.VARIANTES[b['variante']]) for L in S.LONGUEURS)
            jg = b['juge']
            assert jg['cas'] >= 20000 and jg['questions'] > 3 * jg['cas']
            se = max(jg['erreur_type_par_match'], jg['erreur_type_par_joueur'])                # la plus grande des deux
            if se >= 2e-5:                                                                     # (au-dessous, l'arrondi écrit domine)
                assert jg['gain_en_erreurs_types'] == pytest.approx(jg['gain'] / se, rel=0.05, abs=0.1)
            assert jg['gain'] == pytest.approx(jg['log_loss_loi'] - jg['log_loss_corrige'], abs=2e-5)
            assert (b['retenu'], b['raison']) == S.decider(b['validation'], jg)                # le verdict écrit = la règle
            if b['retenu']:
                assert rap['retenus'][comp][s] == b['coef'] and jg['gain_en_erreurs_types'] > 3 and jg['pire_ecart_corrige'] <= 3
                assert all(abs(t['annonce'] - t['reel']) <= 3.05 for t in jg['fiabilite_corrige']['tranches'] if t['n'] >= 200)
            else:
                assert s not in rap['retenus'][comp] and rap['non_retenus'][comp][s] == b['raison']
        assert sorted(rap['retenus'][comp]) == sorted(RETENUS[comp])
    assert 'calibration' in rap['non_retenus']['E']['lf_tentes'] and 'calibration' in rap['non_retenus']['U']['rebonds_off']
    e = rap['stats']['E']['points']['juge']
    assert e['cas'] == 42902 and e['gain_en_erreurs_types'] > 10
    x = e['selon_la_serie']['atteint_10_fois_sur_10']
    assert x['annonce_pct'] < x['corrige_pct'] and abs(x['corrige_pct'] - x['reel_pct']) < abs(x['annonce_pct'] - x['reel_pct'])


# ------------------------------------------------------------------------------------------------- le branchement
def test_previsions_lit_les_coefficients(rap, monkeypatch, tmp_path):
    P._S791.clear()
    Sr = P.series_791()
    assert Sr == rap['retenus'] and {c: sorted(x) for c, x in Sr.items()} == {c: sorted(x) for c, x in RETENUS.items()}
    B = P.branchement_788()
    assert P.series_pour_page(True) == Sr
    sans = P.series_pour_page(False)                      # centres 783 en panne : pas de correction apprise autour d'eux
    for comp in ('E', 'U'):
        assert set(Sr[comp]) - set(sans[comp]) == set(B.get(comp, {})) & set(Sr[comp])
    assert 't2_tentes' not in sans['E'] and 'points' not in sans['U'] and 'points' in sans['E']
    assert P.series_pour_page(False, {'U': {'points': [0.1, 0]}}, {'U': {'points': {}}}) == {}
    P._S791.clear()
    monkeypatch.setattr(P, 'ICI', str(tmp_path))          # fichier absent, puis abîmé : rien, sans erreur
    assert P.series_791() == {}
    P._S791.clear()
    (tmp_path / 'etude_series.json').write_text('{"retenus": {"E": {"points": [1, "x"], "inconnue": [1, 2], "passes": [0, 0], "rebonds": [0.2, 0]}}}', encoding='utf-8')
    assert P.series_791() == {'E': {'rebonds': [0.2, 0.0]}}
    P._S791.clear()


def test_derniers_matchs_du_joueur():
    assert P.valeur_serie(12.0) == 12 and isinstance(P.valeur_serie(12.0), int)
    assert P.valeur_serie(19.97) == 19.9 and P.valeur_serie(20.0) == 20 and P.valeur_serie(0.3) == 0.3   # « au moins 20 » reste exact
    v = lambda x: np.full(EJ.NS, float(x))   # noqa: E731
    d = dt.date
    h = [(d(2024, 11, 1), 'E', 2024, 'A', 'B', 'D', v(1), 'x'), (d(2025, 11, 1), 'E', 2025, 'A', 'B', 'D', v(2), 'x'),
         (d(2025, 12, 1), 'U', 2025, 'A', 'B', 'D', v(99), 'x')]
    h += [(d(2026, 10, 1 + k), 'E', 2026, 'A', 'B', 'D', v(10 + k + 0.25), 'x') for k in range(12)]
    out = P.derniers_matchs(h, 'E', 2026, d(2026, 12, 9), ['points', 'minutes'])
    assert out['points'] == [21.2 - k for k in range(10)] and len(out['minutes']) == 10
    assert P.derniers_matchs(h, 'E', 2026, d(2026, 10, 3), ['points'])['points'] == [11.2, 10.2, 2]     # avant la date ; saison précédente
    assert P.derniers_matchs(h, 'E', 2026, d(2026, 10, 1), ['points'])['points'] == [2]                  # pas la saison 2024
    assert P.derniers_matchs(h, 'U', 2026, d(2026, 12, 9), ['points'])['points'] == [99]
    assert P.derniers_matchs(h, 'E', 2026, d(2026, 12, 9), []) == {} and P.derniers_matchs([], 'E', 2026, d(2026, 12, 9), ['points']) == {}


def test_construire_publie_series_et_derniers_matchs():
    c = PREV[PREV.index('def construire('):]
    assert c.index('p783 = centres_783(') < c.index('SER = sans_v2(series_pour_page(bool(p783)), faits_v2)') < c.index("e['ser'] = ser")
    assert "ser = derniers_matchs(hist.get(pid, []), m['comp'], m['saison'], m['date'], SER.get(m['comp']) or ())" in c
    bloc = c[c.index('if fini:\n                    e[\'r\']'):c.index('L.append(e)')]
    assert bloc.index('else:') < bloc.index("e['ser'] = ser")                 # seulement pour un match à venir
    assert "'series': SER," in c
    f = PREV[PREV.index('def version_libre('):PREV.index('def profils_joueurs(')]
    assert "m['joueurs'] = {'dom': [], 'ext': []}" in f                         # match verrouillé : aucun joueur, donc aucune série
    assert (R / 'basket/etude_series.json').exists()
    y = (R / '.github/workflows/basket_quotidien.yml').read_text(encoding='utf-8')
    assert '/basket/' in y                                                      # le fichier des coefficients est bien récupéré


# ------------------------------------------------------------------------------------------------- la page
def test_page_applique_la_serie_avant_match_seulement():
    assert 'function corrigeSerie(comp, k, j, p, n) {' in HTML and HTML.count('corrigeSerie(') == 3      # définie, Demande + fiche joueur (935, avant-match)
    b = HTML[HTML.index('function blocDemande(m) {'):HTML.index('function vueDemande()')]
    direct, avant = b[b.index('if (jl) {'):b.index('} else if (Q) {')], b[b.index('} else if (Q) {'):b.index("  const top = k2")]
    assert 'corrigeSerie' not in direct and 'Pas de % en direct ici' in direct    # en direct : pas de série (809 : % seulement si vérifié)
    assert 'pAuMoins(QL, pr, reste)' in direct                                   # 921 : QL = Q, ou la table commune pour une stat v2
    assert 'const v = pj != null ? v0 : corrigeSerie(m.comp, k, j, v0, E.dn)' in avant and 'pAuMoins(Q, s[0], E.dn)' in avant
    assert 'Math.abs(v - v0) >= 0.005' in avant and '${serie}</div>' in avant
    assert 'tient compte de ses derniers matchs' in avant and 'takes his recent matches into account' in avant
    assert re.search(r"tx\(`📈 tient compte de ses derniers matchs", avant)
    bas = HTML.lower()
    for mot in ('marché', 'pinnacle', 'parier'):
        assert not re.search(r'(?<![a-zà-ÿ])' + mot + r'(?![a-zà-ÿ])', bas), mot


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_egal_python(tmp_path, rap):
    f = re.search(r'function corrigeSerie\(comp, k, j, p, n\) \{.*?\n}', HTML, re.S).group(0)
    Sr = rap['retenus']
    ser = {'points': [14, 21, 14, 37, 20, 27, 23, 16, 17, 25], 'minutes': [20.6, 30.9, 25.7, 39.4, 20.9, 33.7, 31.8, 24, 33.8, 30.6],
           'passes': [0, 3, 1], 'interceptions': [0, 2, 0, 1, 1, 3, 0]}
    cas = [(c, k, p, n) for c in ('E', 'U') for k in ('points', 'minutes', 'passes', 'interceptions', 'evaluation')
           for p in (0.0, 0.03, 0.31, 0.5, 0.86, 1.0) for n in (1, 2, 15, 21, 25, 40)]
    js = (f + f'\nconst D = {json.dumps({"series": Sr})}, j = {json.dumps({"ser": ser})}, cas = {json.dumps(cas)};\n'
          "const o = {v: cas.map(([c, k, p, n]) => corrigeSerie(c, k, j, p, n)),\n"
          " sans: [corrigeSerie('E', 'points', {}, 0.4, 10), corrigeSerie('E', 'points', {ser: {points: []}}, 0.4, 10), corrigeSerie('X', 'points', j, 0.4, 10),\n"
          "  corrigeSerie('E', 'points', null, 0.4, 10)]};\n"
          'console.log(JSON.stringify(o));')
    t = tmp_path / 's.js'
    t.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(t)], capture_output=True, text=True, check=True).stdout)
    assert o['sans'] == [0.4] * 4
    att = [S.corriger(p, (Sr.get(c) or {}).get(k), ser.get(k) or [], n) for c, k, p, n in cas]
    assert all(abs(a - b) < 1e-12 for a, b in zip(o['v'], att))
    assert sum(1 for (c, k, p, n), a in zip(cas, att) if abs(a - p) >= 0.005) > 40      # la correction joue vraiment
    assert all(a == p for (c, k, p, n), a in zip(cas, att) if k == 'evaluation' or (c, k) == ('U', 'minutes'))   # non retenues : inchangé


def test_script_de_la_page_valide(tmp_path):
    if not shutil.which('node'):
        pytest.skip('node absent')
    sc = re.findall(r'<script(?![^>]*src)(?![^>]*ld\+json)[^>]*>(.*?)</script>', HTML, re.S)
    t = tmp_path / 'page.js'
    t.write_text(max(sc, key=len), encoding='utf-8')
    assert subprocess.run(['node', '--check', str(t)], capture_output=True).returncode == 0


# ------------------------------------------------------------------------------------------------- le journal
def test_journal():
    Jn = json.loads((R / 'simulateur/journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in Jn if x.get('paquet') == 791]
    assert len(e) == 1 and e[0]['date'] == '2026-12-08' and e[0]['statut'] == 'production'
    for f in ('basket/etude_series.py', 'basket/etude_series.json', 'basket/previsions.py', 'algo/basket.html', 'tests/test_basket_series_791.py'):
        assert f in e[0]['fichiers'] and (R / f).exists(), f
    q = e[0]['quoi']
    for mot in ('EuroLeague', 'EuroCup', '21 couples sur 32', '3 erreurs types', 'NON RETENU', 'En direct', '2020-21'):
        assert mot in q, mot
    assert not re.search(r'bookmaker|marché|\bcotes?\b|\bpari', q, flags=re.I)
