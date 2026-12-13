"""916 : joueurs v2 Europe (basket/etude_joueurs_v2_europe.py) — règle écrite avant, verdicts appliqués à la lettre,
les centres 783 intacts, branchement tout ou rien, jamais une table apprise autour d'un autre centre."""
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import etude_joueurs_v2_europe as XV  # noqa: E402
import previsions as PV  # noqa: E402

J = json.loads((R / 'basket' / 'etude_joueurs_v2_europe.json').read_text(encoding='utf-8'))
PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_regle_et_decoupage():
    assert J['paquet'] == 916 and J['regle'].startswith('RÈGLE') and 'AVANT tout calcul' in J['regle']
    assert J['decoupage'] == {'apprendre': [2010, 2019], 'juger': [2021, 2025], 'exclue': 2020, 'en_cours_jamais_jugee': 2026}
    assert set(J['branches_783_exclues']) == {'E:t2_tentes', 'U:points', 'U:t2_tentes'}


def test_verdicts_a_la_lettre():
    for comp, C in J['competitions'].items():
        assert C['cas']['juges'] >= 1000
        for s, b in C['stats'].items():
            j = b['juge']
            neg = s == 'evaluation'
            attendu = (not b['exclue_783'] and j['n'] >= 1000 and j['gain_pct'] >= 1.0 and j['z'] > 3.0
                       and b['fourchettes_jugees']['bonne_80'] and (neg or b['table_jugee']['calibree']))
            assert b['retenu'] == attendu, (comp, s)
            assert not (b['exclue_783'] and b['retenu'])


def test_regles_du_site():
    V = PV.regle_v2_europe()
    for comp, C in J['competitions'].items():
        assert set(V.get(comp, {}).get('stats', {})) == {s for s, b in C['stats'].items() if b['retenu']}
        for s, x in V.get(comp, {}).get('stats', {}).items():
            b = C['stats'][s]
            assert (x['table'] is not None) == bool(b.get('table') and b['table_jugee'].get('calibree'))
    assert PV.regle_v2_europe(str(R / 'absent.json')) == {}


def test_ligne_v2():
    x = {'affiche_50': True, 'fourchettes': {'bornes': [1.0, 5.0], 'quantiles': [[-1, -0.5, 0.5, 1], [-3, -1, 1, 3], [-6, -2, 2, 6]]}}
    assert PV.ligne_v2(x, 3.0, 'points') == [3.0, 0.0, 6.0, 1, 2.0, 4.0]
    v = PV.ligne_v2(x, 0.4, 'points')
    assert v[1] == 0.0 and 0 <= v[1] <= v[4] <= v[5] <= v[2]
    e = PV.ligne_v2(x, -2.0, 'evaluation')                     # l'évaluation peut être négative
    assert e[0] == -2.0 and e[1] == -3.0 and e[2] == -1.0


def test_sans_v2_et_tables():
    faits = {'E': ['passes', 'rebonds'], 'U': ['evaluation']}
    assert PV.sans_v2({'E': {'passes': [1, 2], 't2_tentes': [3, 4]}, 'U': {'evaluation': [1, 1]}}, faits) == {'E': {'t2_tentes': [3, 4]}}
    assert PV.sans_v2({'E': ['rebonds', 't2_tentes'], 'U': ['t3_reussis']}, faits) == {'E': ['t2_tentes'], 'U': ['t3_reussis']}
    d810 = {'E': {'min': [1, 1, 1, 1, 1, 1], 'stats': {'passes': {}, 'rebonds_def': {}}}, 'U': {'min': [1] * 6, 'stats': {'evaluation': {}}}}
    assert PV.sans_v2(d810, faits) == {'E': {'min': [1, 1, 1, 1, 1, 1], 'stats': {'rebonds_def': {}}}}
    V = PV.regle_v2_europe()
    faits = {c: sorted(X['stats']) for c, X in V.items()}
    Q = PV.questions_v2({'E': {'t2_tentes': [[0, 1]]}}, faits)
    assert Q['E']['t2_tentes'] == [[0, 1]]                     # les tables 788 restent
    for c, L in faits.items():
        for s in L:
            if V[c]['stats'][s]['table']:
                assert Q[c][s]['loi'] == 'empirique' and Q[c][s]['table'][0][0] == V[c]['stats'][s]['table']['centres'][0]
            else:
                assert s not in Q.get(c, {})


def test_tout_ou_rien():
    assert PV.centres_v2_europe([], [], None, {(0, 'a'): {}}, {}) == ({}, {})
    assert PV.centres_v2_europe([], [], 'brut', {}, {}) == ({}, {})
    out = PV.centres_v2_europe([{'comp': 'E'}], [None], '/n_existe_pas', {(0, 'a'): {'temoin': [0] * 18}}, {s: {} for s in XV.NOMS})
    assert out == ({}, {}) or out[0]                           # jamais une erreur : au pire l'affichage d'avant


def test_page_jamais_une_table_d_un_autre_centre():
    f = PAGE[PAGE.index('function tableQ(comp, k, s) {'):PAGE.index('function corrigeSerie(')]
    assert "if (((D.questions_bloquees || {})[comp] || []).includes(k)) return null;" in f
    assert f.index("if (comp === 'N')") < f.index('questions_bloquees') < f.index('(D.questions || {})[k]')
    src = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    assert "'questions_bloquees': {c: [s for s in L if not (regle_v2_europe()[c]['stats'][s].get('table'))]" in src
    assert 'SER = sans_v2(series_pour_page(bool(p783)), faits_v2)' in src
    assert "'direct_810': direct_810(bool(p783))" in src                 # 921 : le direct part de l'ancien centre (s0)


def test_etat_sans_regard_en_avant():
    import datetime as dt

    def m(k, pts):
        v = np.zeros(18)
        v[0], v[1] = 30, pts
        return {'comp': 'E', 'saison': 2024, 'num': k, 'date': dt.date(2024, 11, 1) + dt.timedelta(days=7 * k), 'dom': 'A', 'ext': 'B',
                'pd': 80, 'pe': 70, 'stats': None, 'joueurs': {'A': [('p1', v, 'X')], 'B': [('q1', v.copy(), 'Y')]}}
    M = [m(k, 10 + k) for k in range(4)]
    F = XV.passe(M, [None] * 4, {})
    assert F[(3, 'p1')]['dernier'][1] == 12 and (0, 'p1') not in F
    fut = dict(m(4, 0), futur=True)
    nxt = m(5, 50)
    F2 = XV.passe(M + [fut, nxt], [None] * 6, {})
    assert F2[(5, 'p1')]['dernier'][1] == 13                     # la feuille fictive ne compte pas


def test_jamais_sur_une_stat_783():
    """Relecture 916 : si un jour 788 branche une statistique retenue par v2, le centre 783 garde la main (et sa table)."""
    src = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    f = src[src.index('def centres_v2_europe('):src.index('def sans_v2(')]
    assert "if s_ not in (B.get(comp) or {})" in f and 'B = branchement_788()' in f
