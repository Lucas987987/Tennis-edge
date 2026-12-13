"""807 : l'estimation « au moins N » EN DIRECT vérifiée sur des matchs passés (jeu par jeu 2021-22 → 2025-26) :
formule de la page reproduite à l'identique, reconstruction des instantanés, règle écrite avant, verdicts, branchement."""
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
import etude_direct_joueurs as E  # noqa: E402

HTML = (R / 'algo/basket.html').read_text(encoding='utf-8')
SRC = (R / 'basket/etude_direct_joueurs.py').read_text(encoding='utf-8')
RAP = json.loads((R / 'basket/etude_direct_joueurs.json').read_text(encoding='utf-8'))
T = E.tables_page()


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_avant():
    d = E.__doc__
    assert d.index('RÈGLE') < d.index("NOTES D'EXÉCUTION") < d.index('Usage :')
    assert E.ETAPE1 == (2021, 2025) and E.APPRENDRE == (2021, 2023) and E.JUGER2 == (2024, 2025) and E.INFO == 2026
    assert (E.SEUIL_CAS, E.SEUIL_TRANCHE, E.SEUIL_ECART, E.MAX_Q, E.P_MIN, E.P_MAX) == (1000, 200, 3.0, 6, 0.05, 0.95)
    assert len(E.INSTANTS) == 7 and E.FENETRE == (0.125, 0.875)
    assert E.FENETRE[0] <= E.FENETRE_PAGE[0] < E.FENETRE_PAGE[1] <= E.FENETRE[1]        # jamais plus large que ce qui est jugé
    assert len(E.GRILLE_F) == 9 and len(E.GRILLE_W) == 11 and len(E.GRILLE_B) == 9 and 1.0 in E.GRILLE_F and 0.0 in E.GRILLE_W
    assert 'lf_reussis' not in E.STATS_PAGE and 'contres' not in E.STATS_PAGE and len(E.STATS_PAGE) == 16
    assert RAP['regle'].startswith('(écrite ici AVANT') and "NOTES D'EXÉCUTION" not in RAP['regle']
    for txt in (SRC, json.dumps(RAP, ensure_ascii=False)):
        assert 'marché' not in txt.lower() and 'bookmaker' not in txt.lower()


# ------------------------------------------------------------------------------------------------- formule = page
def test_temps_direct():
    assert E.temps_direct(1, '10:00') == [0, 1.0] and E.temps_direct(2, '05:00')[1] == 0.625
    assert E.temps_direct(1, '00:00') == [1, 0.75] and E.temps_direct(4, '05:00')[1] == 0.125
    assert E.temps_direct(5, '02:30')[1] == 2.5 / 40 and E.temps_direct(3, '')[1] == 0.5
    rs = [E.temps_direct(q, f'{s // 60:02d}:{s % 60:02d}')[1] for q, s in E.INSTANTS]
    assert rs == [0.875, 0.75, 0.625, 0.5, 0.375, 0.25, 0.125]


def test_p_direct_cas_simples():
    Q = E.table_q(T, 'E', 'points', 0)
    assert E.p_direct(Q, 12.0, 10, 10, 0.5) == 1 and E.p_direct(Q, 12.0, 10, 9, 0.5) == 1
    assert E.p_direct(Q, 12.0, 10, 12, 0.5, fautes=5) == 0                        # éliminé : plus rien à attendre
    assert E.p_direct(None, 12.0, 10, 12, 0.5) is None and E.p_direct(Q, 0.0, 0, 1, 0.5) == 0
    a, b = E.p_direct(Q, 12.0, 10, 12, 0.5), E.p_direct(Q, 12.0, 10, 16, 0.5)
    assert 0 < b < a < 1
    assert E.p_direct(Q, 12.0, 10, 12, 0.5, corr=[1.0, 0.0, 1.0]) == a            # f = 1, w = 0, b = 1 : formule actuelle
    assert E.attendu_restant(12.0, 10, 0.5, [0.9, 0.3, 1.1]) == pytest.approx(0.9 * 0.5 * (12 + 0.3 * 4))
    assert E.attendu_restant(2.0, -9, 0.5, [0.9, 1.0, 1.0]) == 0


def test_table_q_comme_la_page():
    assert E.table_q(T, 'E', 't2_tentes', 1) is T['questions_comp']['E']['t2_tentes']
    assert E.table_q(T, 'E', 't2_tentes', 0) is T['questions']['t2_tentes']
    assert E.table_q(T, 'U', 't3_reussis', 0) is T['questions2']['t3_reussis']
    assert E.table_q(T, 'E', 'contres', 0) is None


def _cas(n_par=12):
    rnd = random.Random(807)
    cas = []
    for comp in 'EU':
        for s in E.STATS_PAGE:
            for algo in (0, 1):
                for _ in range(n_par):
                    q, t = rnd.choice([1, 2, 3, 4, 5]), rnd.choice(['05:00', '00:00', '10:00', '07:31', '02:05', '', '0:45'])
                    s0 = round(rnd.uniform(0, 25 if s in ('points', 'evaluation', 'minutes') else 8), 1)
                    cur = rnd.choice([0, 0, 1, 2, 3, 5, 8, 12, 3.4, -2])
                    cas.append([comp, s, algo, q, t, s0, cur, int(cur) + rnd.choice([0, 1, 1, 2, 3, 4, 6, 9]), rnd.choice([0, 1, 4, 5])])
    return cas


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_egal_python(tmp_path):
    """Le code même de la page (tempsDirect, pAuMoins, pAuMoinsStat, tableQ et les lignes de la branche en direct)."""
    def bloc(debut, fin):
        a = HTML.index(debut)
        return HTML[a:HTML.index(fin, a)]
    a = HTML.index('    const CD = ((D.direct_corr')
    lignes = HTML[a:HTML.index('\n', HTML.index('    const okD = ', a)) + 1]
    assert lignes.count('\n') == 7                                                # 921 : + ancien centre (s0) pour les stats v2
    cas = _cas()
    Dok = {'direct_ok': RAP['verifie'], 'direct_corr': RAP['corrections'], 'direct_fenetre': RAP['fenetre_page']}
    D0 = {k: T[k] for k in ('questions', 'questions2', 'questions_comp')}
    js = ("const QS = Array.from({length: 49}, (_, k) => +(0.02 * (k + 1)).toFixed(2));\nlet D = {};\n"
          + bloc('function tempsDirect(d)', 'function scoreFin') + bloc('function pAuMoinsStat(', 'const VERBES') + bloc('const tableCommune = k =>', '// 791')
          + "function f(comp, k, algo, q, t, s0, cur, n, fautes) {\n  const m = {comp}, s = [s0, 0, 0, algo], Q = tableQ(comp, k, s), dirM = {q, t}, E = {dn: n}, j = {s: {}};\n"
          "  const [, r] = tempsDirect(dirM), dehors = fautes >= 5, rr = dehors ? 0 : r, reste = E.dn - cur;\n" + lignes + "  return [v, okD, r];\n}\n"
          f"const cas = {json.dumps(cas)}, D0 = {json.dumps(D0)}, D1 = {json.dumps(Dok)};\n"
          "const o = {}; D = D0; o.sans = cas.map(c => f(...c)); D = Object.assign({}, D0, D1); o.avec = cas.map(c => f(...c));\n"
          "console.log(JSON.stringify(o));")
    t = tmp_path / 'd.js'
    t.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(t)], capture_output=True, text=True, check=True).stdout)
    n_corr = n_ok = 0
    for (comp, s, algo, q, tt, s0, cur, n, fa), (v0, ok0, r), (v1, ok1, _) in zip(cas, o['sans'], o['avec']):
        Q = E.table_q(T, comp, s, algo)
        rp = E.temps_direct(q, tt)[1]
        assert r == rp
        assert v0 == pytest.approx(E.p_direct(Q, s0, cur, n, rp, fa), abs=1e-12) and ok0 is False      # sans l'étude : page d'avant
        corr = (RAP['corrections'].get(comp) or {}).get(s)
        assert v1 == pytest.approx(E.p_direct(Q, s0, cur, n, rp, fa, corr), abs=1e-12)
        if not corr:
            assert v1 == v0
        elif abs(v1 - v0) > 0.005:
            n_corr += 1
        att = s in RAP['verifie'][comp] and q <= 4 and RAP['fenetre_page'][0] <= rp <= RAP['fenetre_page'][1]
        assert ok1 is att
        n_ok += att
    assert n_corr > 3 and n_ok > 3


def test_vecteur_egal_scalaire():
    rs = np.random.RandomState(1)
    for comp, s, algo in (('E', 'points', 0), ('U', 'points', 1), ('E', 't2_tentes', 1), ('U', 't3_reussis', 0), ('E', 'minutes', 1), ('E', 'evaluation', 1)):
        Q = E.table_q(T, comp, s, algo)
        L = E.Loi(Q)
        s0, cur = np.round(rs.uniform(0, 26, 400), 1), rs.randint(-2, 15, 400).astype(float) + (0.37 if s == 'minutes' else 0)
        n, r = np.floor(cur) + rs.randint(1, 9, 400), rs.choice([0, .125, .25, .375, .5, .625, .75, .875], 400)
        for corr in (None, [0.8, 0.3, 1.2]):
            v = E.p_vecteur(L, s0, cur, n, r, corr)
            sc = [E.p_direct(Q, a, b, c, d, 0, corr) for a, b, c, d in zip(s0, cur, n, r)]
            assert np.abs(v - np.array(sc)).max() < 1e-9


# ------------------------------------------------------------------------------------------------- jeu par jeu
EV = [[1, '', '', '', 'BP', None, None], [1, '09:40', 'AAA', 'P1', '2FGM', 2, 0], [1, '09:40', 'AAA', 'P2', 'AS', None, None],
      [1, '05:00', 'BBB', 'P9', '3FGA', None, None], [1, '05:00', 'AAA', 'P1', 'D', None, None], [1, '04:59', 'AAA', 'P1', 'OUT', None, None],
      [1, '04:59', 'AAA', 'P3', 'IN', None, None], [1, '02:00', 'AAA', 'P3', 'CM', None, None], [1, '02:00', 'BBB', 'P9', 'RV', None, None],
      [1, '02:00', 'BBB', 'P9', 'FTM', 2, 1], [1, '02:00', 'BBB', 'P9', 'FTA', None, None], [1, '', '', '', 'EP', None, None],
      [2, '10:00', 'AAA', 'P1', 'IN', None, None], [2, '10:00', 'AAA', 'P3', 'OUT', None, None], [2, '08:00', 'AAA', 'P1', '3FGM', 5, 1],
      [2, '07:00', 'AAA', '', 'O', None, None], [2, '03:00', 'AAA', 'P1', 'TO', None, None], [2, '03:00', 'BBB', 'P9', 'ST', None, None],
      [3, '06:00', 'AAA', 'P1', 'OF', None, None], [3, '04:00', 'BBB', 'P9', '2FGA', None, None], [3, '04:00', 'AAA', 'P1', 'FV', None, None],
      [3, '04:00', 'BBB', 'P9', 'AG', None, None], [4, '00:30', 'AAA', 'P1', '2FGM', 7, 1], [4, '', '', '', 'EG', None, None]]


def _feuille():
    def j(pid, eq, mn, tit, **k):
        d = {'Player_ID': pid + '   ', 'Team': eq, 'IsStarter': tit, 'Minutes': mn}
        d.update({c: 0 for _, c in E.EJ.STATS[1:]})
        d.update(k)
        return d
    return {'Stats': [{'PlayersStats': [
        j('P1', 'AAA', '35:01', 1, Points=7, FieldGoalsMade2=2, FieldGoalsAttempted2=2, FieldGoalsMade3=1, FieldGoalsAttempted3=1,
          DefensiveRebounds=1, TotalRebounds=1, Turnovers=1, BlocksFavour=1, FoulsCommited=1, Valuation=7),
        j('P2', 'AAA', '40:00', 1, Assistances=1, Valuation=1),
        j('P3', 'AAA', '04:59', 0, FoulsCommited=1, Valuation=-1)]},
        {'PlayersStats': [j('P9', 'BBB', '40:00', 1, Points=1, FieldGoalsAttempted2=1, FieldGoalsAttempted3=1, FreeThrowsMade=1,
                            FreeThrowsAttempted=2, Steals=1, FoulsReceived=1, Valuation=-1)]}]}


def test_reconstruire_et_controler():
    fe = _feuille()
    rec = E.reconstruire(EV, E.titulaires_de(fe))
    I = E.IDX
    p1, p3, p9 = rec[('AAA', 'P1')], rec[('AAA', 'P3')], rec[('BBB', 'P9')]
    assert p1.shape == (8, 18)
    assert list(p1[:, I['points']]) == [2, 2, 5, 5, 5, 5, 5, 7]                   # 7 instantanés puis le total
    assert list(p1[:, I['rebonds']]) == [1] * 8                                   # l'événement marqué 05:00 compte
    assert list(p1[:, I['fautes']]) == [0, 0, 0, 0, 1, 1, 1, 1]                   # faute offensive = faute
    assert list(p1[:, I['contres']]) == [0, 0, 0, 0, 0, 1, 1, 1]
    assert p1[0, 0] == pytest.approx(5.0) and p1[1, 0] == pytest.approx(301 / 60) and p1[2, 0] == pytest.approx(301 / 60 + 5)
    assert p1[-1, 0] == pytest.approx(35 + 1 / 60) and p3[-1, 0] == pytest.approx(299 / 60) and p3[0, 0] == 0
    assert list(p9[:, I['lf_tentes']]) == [0, 2, 2, 2, 2, 2, 2, 2] and p9[-1, I['evaluation']] == -1
    assert p1[-1, I['evaluation']] == 7 and rec[('AAA', 'P2')][-1, I['evaluation']] == 1
    ok, conc = E.controler(rec, fe)
    assert ok and all(c.all() for c in conc.values())
    fe['Stats'][0]['PlayersStats'][0]['Points'] = 9                                # un point de différence : match écarté
    assert E.controler(rec, fe)[0] is False
    fe = _feuille()
    fe['Stats'][0]['PlayersStats'][2]['FoulsCommited'] = 2                         # autre statistique : la ligne seule est écartée
    ok, conc = E.controler(rec, fe)
    assert ok and not conc[('AAA', 'P3')][I['fautes']] and conc[('AAA', 'P3')][I['points']]
    assert E.reconstruire([e for e in EV if e[0] != 3]) is None and E.reconstruire([]) is None


def test_valeur_affichee_comme_stats_ligne():
    import previsions as PV
    eq, rj = PV.regles()
    rs = np.random.RandomState(3)
    t, p = rs.uniform(0.2, 14, 18), rs.uniform(0.2, 14, 18)
    d = {'temoin': t, **{s: float(p[j]) for j, s in enumerate(E.NOMS)}}
    st = PV.stats_ligne(rj, d, [t], 'E')
    for s in E.STATS_PAGE:
        assert E.valeur_affichee(rj, s, t, p, p) == (st[s][0], st[s][3])
    c = [7.26, 3.0, 12.0, 5.0, 9.0, 1.0, 1]
    st = PV.stats_ligne(rj, d, [t], 'E', {'t2_tentes': c})
    assert E.valeur_affichee(rj, 't2_tentes', t, p, p, c) == (st['t2_tentes'][0], st['t2_tentes'][3]) == (7.3, 1)


# ------------------------------------------------------------------------------------------------- questions, critère
def _lignes(n=300, graine=5):
    rs = np.random.RandomState(graine)
    X = []
    for i in range(n):
        s0 = round(float(rs.uniform(2, 16)), 1)
        final = rs.poisson(s0)
        inst = np.zeros((7, 18), np.float32)
        inst[:, E.IDX['points']] = [rs.binomial(final, f) if False else int(final * f) for f in (0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875)]
        inst[:, 0] = [5, 10, 15, 20, 25, 30, 35]
        if i % 50 == 0:
            inst[3:, E.IDX['fautes']] = 5
        reel = np.zeros(18, np.float32)
        reel[E.IDX['points']] = final
        X.append({'i': i, 'comp': 'E', 'saison': 2021 + i % 6, 'pid': f'P{i}', 's0': np.full(len(E.STATS_PAGE), s0),
                  'algo': np.zeros(len(E.STATS_PAGE)), 'inst': inst, 'reel': reel, 'conc': np.ones(18, bool)})
    return X


def test_questions_de_la_regle():
    B = E.bloc(_lignes(), 'points')
    lois = (E.Loi(T['questions']['points']), None)
    p, y, o = E.questions(B, lois)
    assert len(p) and p.min() >= 0.05 and p.max() <= 0.95 and set(np.unique(y)) <= {0.0, 1.0}
    assert np.bincount(o).max() <= 6
    assert not (B['r'][o] == 0).any()                                             # joueur éliminé : aucune question
    k = int(np.where(B['r'] > 0)[0][10])                                          # une case, à la main
    att = []
    n = np.floor(B['cur'][k]) + 1
    while len(att) < 6:
        v = E.p_direct(T['questions']['points'], B['s0'][k], B['cur'][k], n, B['r'][k])
        if v < 0.05:
            break
        if v <= 0.95:
            att.append(v)
        n += 1
    assert sorted(p[o == k]) == pytest.approx(sorted(att))
    j = E.juger(B, lois, (2021, 2025))
    assert j['cas'] <= 250 and j['passe'] is False and j['assez_de_cas'] is False  # moins de 1 000 cas : pas de verdict
    c, det = E.apprendre(B, lois, (2021, 2023))
    assert c[0] in E.GRILLE_F and c[1] in E.GRILLE_W and c[2] in E.GRILLE_B and det['perte_corrigee'] <= det['perte_actuelle']


def test_fiabilite_critere():
    p = np.array([0.25] * 300 + [0.75] * 100)
    y = np.array([1] * 60 + [0] * 240 + [1] * 50 + [0] * 50)                      # 25 → 20 % : 5 points ; 75 → 50 mais < 200
    f = E.fiabilite(p, y)
    assert f['calibree'] is False and f['pire_ecart'] == 5.0 and f['questions'] == 400
    y2 = np.array([1] * 69 + [0] * 231 + [1] * 50 + [0] * 50)                     # 25 → 23 %
    assert E.fiabilite(p, y2)['calibree'] is True


# ------------------------------------------------------------------------------------------------- la sortie
def test_sortie_et_verdicts():
    assert (R / 'basket/etude_direct_joueurs.json').stat().st_size < 300_000
    assert RAP['paquet'] == 807 and RAP['etat'] == 'terminé' and RAP['fenetre_page'] == list(E.FENETRE_PAGE)
    for c in 'EU':
        C = RAP['controle'][c]
        assert C['gardes'] + C['incoherents'] + C['illisibles'] + C['sans_jeu_par_jeu'] == C['matchs_feuille'] and C['gardes'] > 1000
        assert all(C['concordance_pct'][s] == 100.0 for s in ('points', 'rebonds', 'passes'))
        vus = set(RAP['stats'][c]) | set(RAP['en_test'][c])
        assert vus == set(E.STATS_PAGE)
        for s, x in RAP['stats'][c].items():
            e1 = x['etape_1']
            calib = all(abs(t['annonce'] - t['reel']) <= 3.06 for t in e1['tranches'] if t['n'] >= 200)
            assert e1['passe'] == (e1['calibree'] and e1['cas'] >= 1000) and (e1['calibree'] <= calib)
            assert all(5 <= t['annonce'] <= 95 for t in e1['tranches'])
            if e1['passe']:
                assert 'etape_2' not in x and s in RAP['verifie'][c] and s not in RAP['corrections'][c]
            elif 'etape_2' in x:
                e2 = x['etape_2']
                f, w, b = e2['correction']
                assert f in E.GRILLE_F and w in E.GRILLE_W and b in E.GRILLE_B
                assert e2['retenue'] == e2['jugement']['passe'] == (s in RAP['verifie'][c]) == (s in RAP['corrections'][c])
                assert e2['apprentissage']['perte_corrigee'] <= e2['apprentissage']['perte_actuelle']
                if e2['retenue']:
                    assert RAP['corrections'][c][s] == e2['correction'] and e2['jugement']['pire_ecart'] <= 3 and e2['jugement']['cas'] >= 1000
                else:
                    assert s in RAP['en_test'][c]
        assert set(RAP['verifie'][c]).isdisjoint(RAP['en_test'][c])
    assert RAP['verifie'] == {'E': ['rebonds', 't2_tentes'], 'U': ['t2_tentes', 't3_reussis']}
    assert RAP['corrections'] == {'E': {'rebonds': [0.9, 0.3, 1.1]}, 'U': {'t3_reussis': [0.8, 0.3, 1.1]}}
    assert 'minutes' in RAP['en_test']['U'] and 'points' in RAP['en_test']['E']


# ------------------------------------------------------------------------------------------------- branchement
def test_previsions_publie(tmp_path):
    import previsions as PV
    ok, corr, fen = PV.direct_807(True)
    assert ok == RAP['verifie'] and corr == RAP['corrections'] and fen == RAP['fenetre_page']
    ok0, corr0, _ = PV.direct_807(False)                    # centres 783 non branchés : pas de « vérifié » sur leur table
    assert ok0 == {'E': ['rebonds'], 'U': ['t3_reussis']} and corr0 == corr
    assert PV.direct_807(True, str(tmp_path / 'absent.json')) == ({}, {}, None)
    d = json.loads(json.dumps(RAP))
    d['corrections']['E']['rebonds'] = [0.9, 'x', 1.1]
    f = tmp_path / 'e.json'
    f.write_text(json.dumps(d), encoding='utf-8')
    assert PV.direct_807(True, str(f))[0]['E'] == ['t2_tentes'] and 'E' not in PV.direct_807(True, str(f))[1]
    d['etat'] = 'en cours'
    f.write_text(json.dumps(d), encoding='utf-8')
    assert PV.direct_807(True, str(f)) == ({}, {}, None)
    src = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert "('direct_ok', 'direct_corr', 'direct_fenetre'), direct_807(bool(p783))" in src


def test_page():
    assert "estimation en direct · vérifié sur 2021-2026" in HTML and "live estimate · checked on 2021-2026" in HTML
    # 809 : le reste n'affiche plus de % en direct (l'étude montre qu'il annonçait trop haut), seulement « déjà / il faut encore »
    assert "Pas de % en direct ici" in HTML and "No live % here" in HTML and "estimation en direct · en test" not in HTML
    assert "notre estimation en direct annonçait trop haut" in HTML   # 809
    assert "Vérifié sur des matchs passés (2021-2026)" in HTML and "Checked on past matches (2021-2026)" in HTML
    assert "const CD = ((D.direct_corr || {})[m.comp] || {})[k], FD = D.direct_fenetre || [1, 0];" in HTML   # sans données : jamais « vérifié »
    a = HTML.index('  if (jl) {')
    direct = HTML[a:HTML.index('  } else if (Q) {', a)]
    assert 'okD' in direct and 'cj(' not in direct and 'corrigeSerie' not in direct             # ni cote juste ni séries en direct
    assert 'marché' not in direct.lower()


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_script_de_la_page_valide(tmp_path):
    sc = re.findall(r'<script(?![^>]*src)(?![^>]*ld\+json)[^>]*>(.*?)</script>', HTML, re.S)
    t = tmp_path / 'page.js'
    t.write_text(max(sc, key=len), encoding='utf-8')
    assert subprocess.run(['node', '--check', str(t)], capture_output=True).returncode == 0


def test_journal():
    Jn = json.loads((R / 'simulateur/journal_changements.json').read_text(encoding='utf-8'))['changements']
    x = [c for c in Jn if c.get('paquet') == 807]
    assert len(x) == 1 and x[0]['date'] == '2026-12-08' and x[0]['statut']
    assert 'basket/etude_direct_joueurs.py' in x[0]['fichiers'] and 'tests/test_basket_direct_joueurs_807.py' in x[0]['fichiers']
    assert 'marché' not in json.dumps(x[0], ensure_ascii=False).lower()
