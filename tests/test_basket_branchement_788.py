"""788 : les valeurs attendues de l'étude 783 branchées dans basket/previsions.py, avec une table « au moins N » réapprise
par compétition autour du nouveau centre (basket/calibration_788.py). Règle écrite avant ; jugé une seule fois.
Sans réseau ; ni yaml, ni Pillow, ni scikit-learn."""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import calibration_788 as C  # noqa: E402
import etude_questions as EQ  # noqa: E402
import etude_calibration_stats as ECS  # noqa: E402
import previsions as P  # noqa: E402

SRC = (R / 'basket/calibration_788.py').read_text(encoding='utf-8')
PREV = (R / 'basket/previsions.py').read_text(encoding='utf-8')
HTML = (R / 'algo/basket.html').read_text(encoding='utf-8')
SORTIE = R / 'basket/calibration_788.json'
BRANCHE = {'E': ['t2_tentes'], 'U': ['points', 't2_tentes']}


@pytest.fixture(scope='module')
def rap():
    assert SORTIE.exists(), 'basket/calibration_788.json manque : lancer python basket/calibration_788.py'
    return json.loads(SORTIE.read_text(encoding='utf-8'))


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_en_tete_avant_tout_calcul():
    tete = SRC[:SRC.index('import datetime')]
    for mot in ('AVANT tout calcul', 'elle ne bouge plus', 'UNE SEULE FOIS', 'Chaque compétition À PART', 'TROIS conditions',
                '2015-16 → 2019-20', '2021-22 → 2025-26', 'huis clos 2020-21 à part', 'au moins 200 questions', '≤ 3 points',
                '1 000 cas', 'UNE SEULE loi par statistique', 'ARRONDI à une décimale', '75-85 %', '45-55 %',
                'Rien n\'est rattrapé après coup', 'Aucune cote', "NOTES D'EXÉCUTION"):
        assert mot in tete, mot
    assert tete.index('RÈGLE') < tete.index("NOTES D'EXÉCUTION")
    assert not re.search(r'bookmaker|marché|\bpari', SRC, flags=re.I)
    for src in (SRC, pathlib.Path(__file__).read_text(encoding='utf-8')):
        imports = re.findall(r'^\s*(?:import|from)\s+([\w.]+)', src, flags=re.M)
        assert not {i.split('.')[0] for i in imports} & {'yaml', 'PIL', 'sklearn', 'requests', 'urllib'}


def test_constantes_conformes_a_la_regle():
    assert C.APPRENDRE == (2015, 2019) and C.JUGER == (2021, 2025) and C.HUIS_CLOS == 2020
    assert C.APPRENDRE == EQ.VALIDATION and C.JUGER == EQ.JUGER              # les périodes des études 758 et 764
    assert C.SEUIL_N == 1000 and C.CIBLE_80 == (75.0, 85.0) and C.CIBLE_50 == (45.0, 55.0)
    assert C.GRANDES == ('points', 'minutes', 'evaluation')


def test_lois_en_production():
    """Une seule loi par statistique : celle que la page utilise déjà (758 sinon 764) ; rien pour les stats sans %."""
    L = C.lois_en_production()
    assert L == {**{s: x['loi'] for s, x in P.questions_calibrees_764().items()}, **{s: 'ecarts' for s in P.questions_calibrees()}}
    assert L['points'] == L['t2_tentes'] == L['passes'] == 'ecarts' and L['interceptions'] == 'empirique'
    assert 'lf_reussis' not in L and 'contres' not in L


# ------------------------------------------------------------------------------------------------- les fonctions
def test_grille_et_critere_des_etudes_758_764():
    T = [[0, 5, *np.linspace(-4, 6, 49)], [5, 40, *np.linspace(-9, 9, 49)]]
    q = C.questions([(12.3, 14.0)], 'ecarts', T, 'points')
    assert len(q) == 13 and q[0] == (EQ.p_au_moins(T, 12.3, 6), 1) and q[-1] == (EQ.p_au_moins(T, 12.3, 18), 0)
    q = C.questions([(1.2, 0.0)], 'ecarts', T, 't2_tentes')                 # ±3, N ≥ 1
    assert [round(p, 6) for p, _ in q] == [round(EQ.p_au_moins(T, 1.2, n), 6) for n in (1, 2, 3, 4)]
    TE = [[0.5, 0.4, 0.1], [2.0, 0.85, 0.6, 0.3]]
    lignes = [(0.8, 1.0), (1.7, 0.0), (3.2, 2.0)]
    assert C.questions(lignes, 'empirique', TE, 'interceptions') == ECS.questions(lignes, 'empirique', TE, 'interceptions')
    with pytest.raises(ValueError):
        C.apprendre('autre', [1.0], [1.0])


def test_apprentissage_sur_donnees_fictives():
    """Des données fictives bien faites (Poisson autour du centre) : la table apprise est calibrée, la mauvaise ne l'est pas."""
    g = np.random.default_rng(788)
    c = np.round(g.gamma(4.0, 1.2, 24000), 1)
    y = g.poisson(np.maximum(c, 0.05)).astype(float)
    sais = np.repeat([2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2025], 2000)
    L = [(int(s), float(v), float(a), max(0.0, a - 2.5), a + 3.0, max(0.0, a - 1.2), a + 1.4) for s, v, a in zip(sais, y, c)]
    b = C.juger_un('U', 't2_tentes', 'ecarts', L)
    assert b['n_appris'] == 10000 and b['n_juge'] == 12000 and b['huis_clos_2020_21']['n'] == 2000
    assert b['calibree'] and b['fiabilite']['calibree'] and b['pire_ecart'] <= 3 and len(b['table']) == 10
    assert all(len(t) == 51 for t in b['table']) and b['table'] == [[round(x, 2) for x in t] for t in b['table']]
    assert 60 < b['fourchette_affichee']['couverture_80'] < 95 and b['eam_centre_juge'] > 0
    e = C.juger_un('U', 'interceptions', 'empirique', L)
    assert e['loi'] == 'empirique' and e['fiabilite']['calibree']
    faux = [(s, v + 2.0 * (s > 2020), a, lo, hi, l5, h5) for s, v, a, lo, hi, l5, h5 in L]     # le réel dérive après coup
    assert not C.juger_un('U', 't2_tentes', 'ecarts', faux)['calibree']
    peu = [x for x in L if x[0] <= 2019] + [x for x in L if x[0] == 2021][:900]               # moins de 1 000 cas jugés
    assert not C.juger_un('U', 't2_tentes', 'ecarts', peu)['calibree']


def test_couverture_telle_qu_affichee():
    """Les bornes sont arrondies à une décimale, comme sur la page : un bas à 0,04 s'affiche 0,0 et contient le 0."""
    L = [(2021, 0.0, 0.6, 0.04, 2.0, 0.04, 1.0), (2021, 3.0, 0.6, 0.04, 2.0, 0.04, 1.0)]
    assert C.couverture(L, 3, 4) == 50.0 and C.couverture([], 3, 4) is None
    assert C.couverture([(2021, 0.0, 0.6, 0.06, 2.0, 0.06, 1.0)], 3, 4) == 0.0


def test_decision():
    v = {'fourchette_50_affichable': True}
    bloc = {'n_juge': 5000, 'fiabilite': {'calibree': True, 'tranches': []}, 'pire_ecart': 1.0,
            'fourchette_affichee': {'couverture_80': 81.0, 'couverture_50': 51.0}}
    assert C.decider(v, True, bloc)[:2] == (True, True)
    assert C.decider(v, False, bloc)[:2] == (False, False) and '783' in C.decider(v, False, bloc)[2]
    assert C.decider(v, True, None)[:2] == (False, False)
    assert C.decider(v, True, {**bloc, 'n_juge': 999})[:2] == (False, False)
    non = {**bloc, 'fiabilite': {'calibree': False, 'tranches': [{'n': 500, 'annonce': 30.0, 'reel': 35.0}]}}
    assert C.decider(v, True, non)[:2] == (False, False) and 'annoncé 30.0 %, réel 35.0 %' in C.decider(v, True, non)[2]
    assert C.decider(v, True, {**bloc, 'fourchette_affichee': {'couverture_80': 85.9, 'couverture_50': 51.0}})[:2] == (False, False)
    assert C.decider(v, True, {**bloc, 'fourchette_affichee': {'couverture_80': 81.0, 'couverture_50': 58.0}})[:2] == (True, False)
    assert C.decider({'fourchette_50_affichable': False}, True, bloc)[:2] == (True, False)


def test_lignes_783():
    v = np.arange(18, dtype=float)
    M = [{'comp': 'U', 'saison': 2022, 'dom': 'A', 'ext': 'B', 'joueurs': {'A': [('p1', v, 'UN')], 'B': [('p2', v + 1, 'DEUX')]}},
         {'comp': 'E', 'saison': 2022, 'dom': 'A', 'ext': 'B', 'joueurs': {'A': [('p1', v, 'UN')], 'B': []}},
         {'comp': 'U', 'saison': 2026, 'dom': 'A', 'ext': 'B', 'futur': True, 'joueurs': {'A': [('p1', v * 0, 'UN')], 'B': []}}]
    x = [1.234, 0.5, 3.0, 0.9, 2.0, 1.0, 1]
    p = {(0, 'p1'): {'points': x}, (0, 'p2'): {'points': x[:6] + [0]}, (1, 'p1'): {'points': x}, (2, 'p1'): {'points': x}}
    assert C.lignes_783(M, p, 'U', 'points') == [(2022, 1.0, 1.2, 0.5, 3.0, 0.9, 2.0)]      # ni l'autre compétition, ni le futur


# ------------------------------------------------------------------------------------------------- la sortie
def test_sortie_petite_et_verdicts_conformes_a_la_regle(rap):
    assert SORTIE.stat().st_size < 300_000 and rap['paquet'] == 788 and 'AVANT tout calcul' in rap['regle']
    doc783 = json.loads((R / 'basket/etude_precision.json').read_text(encoding='utf-8'))
    cles = [f'{c}:{s}' for c in ('E', 'U') for s in rap['stats'][c]]
    assert sorted(cles) == sorted(doc783['resume']['centre_retenu'])             # les candidats : les centres retenus, rien d'autre
    lois = C.lois_en_production()
    for comp, s, cond1, v783 in C.candidats(doc783):
        x = rap['stats'][comp][s]
        assert x['etude_783'] == v783 and v783['centre'] == 'retenu' and v783['gain_eam_pct'] >= 2
        assert cond1 == (doc783['stats'][comp][s]['a_brancher'] == {'centre': True, 'fourchette': 'nouveau'})
        if not cond1:
            assert 'table' not in x and not x['branchee']                        # rien n'est calculé pour elle
            continue
        assert x['loi'] == lois[s] and x['n_juge'] >= 1000 and x['n_appris'] >= 1000
        assert x['huis_clos_2020_21']['n'] > 0 and x['fiabilite']['questions'] > 50_000
        ecarts = [abs(t['annonce'] - t['reel']) for t in x['fiabilite']['tranches'] if t['n'] >= 200]
        if max(ecarts) <= 2.9:
            assert x['fiabilite']['calibree']
        if max(ecarts) > 3.1:
            assert not x['fiabilite']['calibree']
        bloc = {k: x[k] for k in ('n_juge', 'fiabilite', 'pire_ecart', 'fourchette_affichee')}
        assert (x['branchee'], x['affiche_50'], x['raison']) == C.decider(v783, cond1, bloc), (comp, s)
        assert (s in rap['branche'][comp]) == x['branchee'] == (s not in rap['non_branche'][comp])
        if x['loi'] == 'ecarts':
            assert len(x['table']) == 10 and all(len(t) == 51 for t in x['table'])
    assert rap['branche'] == BRANCHE
    assert set(rap['non_branche']['U']) == {'t2_reussis', 'lf_reussis', 'lf_tentes', 'passes', 'interceptions'} and not rap['non_branche']['E']
    assert '783' in rap['non_branche']['U']['lf_reussis'] and 'non calibrée' in rap['non_branche']['U']['lf_tentes']
    for s in ('t2_reussis', 'passes', 'interceptions'):
        assert 'hors cible' in rap['non_branche']['U'][s] and rap['stats']['U'][s]['fiabilite']['calibree']
    for comp, L in BRANCHE.items():
        for s in L:
            x = rap['stats'][comp][s]
            assert x['pire_ecart'] <= 2 and x['affiche_50'] and 79 <= x['fourchette_affichee']['couverture_80'] <= 83


def test_table_ecrite_redonne_la_fiabilite_ecrite(rap):
    """La table jugée est celle de la sortie : relue par la fonction de l'étude 758, elle donne des % cohérents."""
    T = rap['stats']['U']['points']['table']
    p = [EQ.p_au_moins(T, 12.0, n) for n in range(1, 30)]
    assert all(a >= b - 1e-9 for a, b in zip(p, p[1:])) and p[0] > 0.9 and p[-1] < 0.1
    assert 0.3 < EQ.p_au_moins(T, 12.0, 12) < 0.7


# ------------------------------------------------------------------------------------------------- le branchement
def test_branchement_lu_par_previsions(rap):
    B = P.branchement_788()
    assert {c: sorted(S) for c, S in B.items()} == {c: sorted(L) for c, L in BRANCHE.items()}
    Q = P.questions_par_competition()
    for comp, L in BRANCHE.items():
        for s in L:
            assert Q[comp][s] == rap['stats'][comp][s]['table'] and isinstance(Q[comp][s], list)   # même format que D.questions
    q2 = P.questions_par_competition({'U': {'interceptions': {'loi': 'empirique', 'table': [[1, 0.5]]}}, 'E': {}})
    assert q2 == {'U': {'interceptions': {'loi': 'empirique', 'table': [[1, 0.5]]}}}              # même format que D.questions2
    j = P.fiabilite()['joueurs']
    # 789 : couvertures mesurées sur ce qui est affiché ; les petits nombres (contres, interceptions) dépassent 85 %
    assert 75 <= j['couverture_min'] <= j['couverture_max'] <= 91 and 45 <= j['couverture_50_min'] <= j['couverture_50_max'] <= 55


def _ligne():
    _, J = P.regles()
    d = {s: 5.0 for s in J}
    d['temoin'] = [20.0, 14.0] + [2.0] * 16
    return J, d, [[20, 30] + [2] * 16, [20, 1] + [2] * 16]


def test_stats_ligne_avec_le_nouveau_centre():
    J, d, L = _ligne()
    n = [12.34, 4.06, 21.55, 8.12, 16.49, 1.1, 1]
    avant = P.stats_ligne(J, d, L, 'U')
    st = P.stats_ligne(J, d, L, 'U', {'points': n, 't2_tentes': [4.44, 1.01, 8.26, 2.5, 6.0, 0.9, 1],
                                      'passes': [9.9, 9.0, 11.0, 9.5, 10.5, 1.0, 1]})
    assert st['points'] == [12.3, 4.1, 21.6, 1, 8.1, 16.5]                   # valeur, 80 %, 1 = algo, 50 %
    assert st['t2_tentes'] == [4.4, 1.0, 8.3, 1, 2.5, 6.0]
    assert st['passes'] == avant['passes']                                   # non branchée : affichage actuel, même si 783 la rend
    assert {s: v for s, v in st.items() if s not in ('points', 't2_tentes')} == {s: v for s, v in avant.items() if s not in ('points', 't2_tentes')}
    e = P.stats_ligne(J, d, L, 'E', {'points': n, 't2_tentes': [4.44, 1.01, 8.26, 2.5, 6.0, 0.9, 1]})
    assert e['points'] == P.stats_ligne(J, d, L, 'E')['points'] and e['t2_tentes'][0] == 4.4 and e['t2_tentes'][3] == 1
    # une ligne 783 autour du centre ACTUEL (drapeau 0) n'est jamais prise
    assert P.stats_ligne(J, d, L, 'U', {'points': n[:6] + [0]})['points'] == avant['points']
    assert P.stats_ligne(J, d, L, None, {'points': n}) == P.stats_ligne(J, d, L)


def test_stats_ligne_sans_fourchette_50(monkeypatch):
    J, d, L = _ligne()
    monkeypatch.setattr(P, '_B788', [{'U': {'points': {'loi': 'ecarts', 'table': [], 'affiche_50': False}}}])
    assert P.stats_ligne(J, d, L, 'U', {'points': [12.34, 4.06, 21.55, 8.12, 16.49, 1.1, 1]})['points'] == [12.3, 4.1, 21.6, 1]


def test_fichier_absent_ou_abime(monkeypatch, tmp_path):
    monkeypatch.setattr(P, '_B788', [])
    monkeypatch.setattr(P, 'ICI', str(tmp_path))
    assert P.branchement_788() == {} and P.questions_par_competition() == {}
    (tmp_path / 'calibration_788.json').write_text('{"stats": {"U": {"points": {"branchee": false, "table": [], "loi": "ecarts"}}}}')
    monkeypatch.setattr(P, '_B788', [])
    assert P.branchement_788() == {}
    assert P.centres_783([], {}, {}, 'brut', set(), []) == {}                 # rien de branché : aucun calcul


def test_centres_783_tout_ou_rien(monkeypatch, capsys):
    """Si prevoir_783 échoue, ou s'il manque une seule valeur affichée, previsions continue avec l'affichage actuel."""
    import etude_precision as EPR
    monkeypatch.setattr(EPR, 'complements', lambda brut: {})
    monkeypatch.setattr(EPR, 'charger_sortie', lambda chemin=None: {})
    tout = [{'comp': 'U'}, {'comp': 'E'}]
    x = [10.0, 5.0, 15.0, 8.0, 12.0, 1.0, 1]
    complet = {(0, 'a'): {'points': x, 't2_tentes': x}, (1, 'b'): {'t2_tentes': x}}
    appels = []

    def faux(M, rj, re_, C_, doc, matchs=None):
        appels.append(matchs)
        return complet
    monkeypatch.setattr(EPR, 'prevoir_783', faux)
    assert P.centres_783(tout, {}, {}, 'brut', {0, 1}, [(0, 'a'), (1, 'b')]) == complet and appels == [{0, 1}]
    assert 'Centres 783 branchés (paquet 788)' in capsys.readouterr().out
    assert P.centres_783(tout, {}, {}, None, {0, 1}, [(0, 'a')]) == {}       # sans dossier brut : rien
    # une valeur manquante (le joueur c n'a pas de ligne ; ou une statistique branchée absente ; ou centre « actuel »)
    for p in (complet, {**complet, (0, 'c'): {'points': x}}, {**complet, (0, 'c'): {'points': x, 't2_tentes': x[:6] + [0]}},
              {**complet, (0, 'c'): {'points': x, 't2_tentes': [float('nan')] + x[1:]}}):
        monkeypatch.setattr(EPR, 'prevoir_783', lambda *a, _p=p, **k: _p)
        assert P.centres_783(tout, {}, {}, 'brut', {0, 1}, [(0, 'a'), (1, 'b'), (0, 'c')]) == {}
        assert 'affichage actuel conservé' in capsys.readouterr().out

    def casse(*a, **k):
        raise RuntimeError('panne')
    monkeypatch.setattr(EPR, 'prevoir_783', casse)
    assert P.centres_783(tout, {}, {}, 'brut', {0, 1}, [(0, 'a')]) == {}
    assert 'Centres 783 indisponibles (RuntimeError: panne)' in capsys.readouterr().out


def test_construire_branche_et_garde_la_coherence():
    """construire reçoit le dossier brut, appelle centres_783 après la boucle qui remplit prev, et n'écrit les tables par
    compétition que si les nouveaux centres sont bien là (jamais une nouvelle table sur un ancien centre)."""
    assert 'def construire(M, cal, auj, regle_eq, regle_j, groupes_=None, brut=None):' in PREV
    assert 'doc = construire(M, cal, auj, eq, J, gr, brut)' in PREV
    c = PREV[PREV.index('def construire('):]
    assert c.index('for (i, cp, sa, v, t, p, pa, pid, nom) in EJ.rejouer(') < c.index('p783 = centres_783(tout, regle_j, regle_eq, brut, recents, list(prev))') < c.index("stats_ligne(regle_j, d, [x[6] for x in avant], m['comp'], p783.get((i, pid)),")
    assert "'questions_comp': questions_v2(questions_par_competition() if p783 else {}, faits_v2)" in c     # 916 : + tables v2
    assert "'questions': questions_calibrees(), 'questions2': questions_calibrees_764()" in c    # les tables communes restent
    f = PREV[PREV.index('def centres_783('):PREV.index('def stats_ligne(')]
    assert 'except Exception' in f and f.count('return {}') == 3 and 'matchs=recents' in f


def test_temps_de_calcul_et_workflow():
    """Le calcul ajoute environ 70 s (mesuré : 46 s → 115 s) ; le travail a 60 minutes et tout basket/ est récupéré."""
    y = (R / '.github/workflows/basket_quotidien.yml').read_text(encoding='utf-8')
    m = re.search(r'timeout-minutes:\s*(\d+)', y)
    assert m and int(m.group(1)) >= 30
    assert '/basket/' in y and 'pip install --quiet numpy' in y and 'python basket/previsions.py basket/brut' in y
    for f in ('etude_precision.py', 'etude_precision.json', 'etude_profils.py', 'etude_profils.json', 'calibration_788.json'):
        assert (R / 'basket' / f).exists(), f
    for f in ('etude_precision.py', 'etude_profils.py', 'etude_questions.py'):                   # numpy seul au moment du calcul
        imports = re.findall(r'^\s*(?:import|from)\s+([\w.]+)', (R / 'basket' / f).read_text(encoding='utf-8'), flags=re.M)
        assert not {i.split('.')[0] for i in imports} & {'sklearn', 'scipy', 'pandas', 'yaml', 'PIL'}, f


# ------------------------------------------------------------------------------------------------- la page
def test_page_utilise_la_table_de_la_competition():
    assert 'function tableQ(comp, k, s) {' in HTML
    b = HTML[HTML.index('function blocDemande(m) {'):HTML.index('function vueDemande()')]
    assert 'Q = tableQ(m.comp, k, s);' in b and "tableQ(m.comp, x.cle) ? ' · %' : ''" in b
    assert '(D.questions || {})[' not in b and '(D.questions2 || {})[' not in b                 # plus de lecture directe
    assert 'pAuMoins(QL, pr, reste)' in b and 'pAuMoins(Q, s[0], E.dn)' in b                     # 921 : QL = Q (ou table commune, stat v2)
    assert 'QL = A0 ? tableCommune(k) : Q' in b
    assert HTML.count('pAuMoins(Q,') == 1 and HTML.count('pAuMoinsStat(Q.loi, Q.table,') == 1 and HTML.count('pAuMoinsStat(QL.loi, QL.table,') == 1
    bas = HTML.lower()
    for mot in ('marché', 'pinnacle', 'parier'):
        assert not re.search(r'(?<![a-zà-ÿ])' + mot + r'(?![a-zà-ÿ])', bas), mot


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_egal_python(tmp_path, rap):
    """La page, avec la table de la compétition, donne les mêmes % que l'étude ; et elle retombe sur l'ancienne table
    quand la compétition n'a pas de table, ou quand la valeur du joueur n'est pas le nouveau centre."""
    TU, TE = rap['stats']['U']['points']['table'], rap['stats']['E']['t2_tentes']['table']
    commun = json.loads((R / 'basket/etude_questions.json').read_text(encoding='utf-8'))['joueurs']['points']['table']
    D = {'questions': {'points': commun}, 'questions2': {'interceptions': {'loi': 'empirique', 'table': [[0.5, 0.4, 0.1], [2.0, 0.85, 0.6]]}},
         'questions_comp': {'U': {'points': TU}, 'E': {'t2_tentes': TE}}}
    m = re.search(r'const QS = .*?\n(function pAuMoinsStat\(.*?\n})\n(function pAuMoins\(.*?\n})', HTML, re.S)
    t = re.search(r'function tableQ\(comp, k, s\) \{.*?\n}', HTML, re.S)
    cas = [(12.3, n) for n in (1, 6, 10, 12, 13, 15, 20, 30)] + [(2.0, 3), (25.4, 20), (12.3 * 0.4, 3)]   # dont « en direct »
    js = (m.group(0) + '\n' + t.group(0) + f'\nlet D = {json.dumps(D)};\nconst cas = {json.dumps(cas)};\n'
          "const o = {u: cas.map(([a, n]) => pAuMoins(tableQ('U', 'points', [a, 0, 0, 1]), a, n)),\n"
          " e: cas.map(([a, n]) => pAuMoins(tableQ('E', 't2_tentes', [a, 0, 0, 1]), a, n)),\n"
          " meme: [tableQ('U', 'points', [1, 0, 0, 1]) === D.questions_comp.U.points, tableQ('U', 'points') === D.questions_comp.U.points,\n"
          "  tableQ('U', 'points', [1, 0, 0, 0]) === D.questions.points, tableQ('E', 'points', [1, 0, 0, 1]) === D.questions.points,\n"
          "  tableQ('U', 'interceptions', [1, 0, 0, 0]) === D.questions2.interceptions, tableQ('U', 'contres', [1, 0, 0, 0]) === undefined]};\n"
          "D = {questions: D.questions}; o.sans = [tableQ('U', 'points', [1, 0, 0, 1]) === D.questions.points, tableQ('U', 'passes') === undefined];\n"
          'console.log(JSON.stringify(o));')
    f = tmp_path / 'q.js'
    f.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    assert o['meme'] == [True] * 6 and o['sans'] == [True, True]
    assert all(abs(a - EQ.p_au_moins(TU, c, n)) < 1e-9 for a, (c, n) in zip(o['u'], cas))
    assert all(abs(a - EQ.p_au_moins(TE, c, n)) < 1e-9 for a, (c, n) in zip(o['e'], cas))
    assert any(abs(a - EQ.p_au_moins(commun, c, n)) > 0.005 for a, (c, n) in zip(o['u'], cas))   # ce n'est pas l'ancienne table


# ------------------------------------------------------------------------------------------------- le journal
def test_journal():
    Jn = json.loads((R / 'simulateur/journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in Jn if x.get('paquet') == 788]
    assert len(e) == 1 and e[0]['date'] == '2026-12-08' and e[0]['statut'] == 'production'
    for f in ('basket/calibration_788.py', 'basket/calibration_788.json', 'basket/previsions.py', 'algo/basket.html',
              'tests/test_basket_branchement_788.py', 'tests/test_basket_precision_783.py'):
        assert f in e[0]['fichiers'] and (R / f).exists(), f
    q = e[0]['quoi']
    for mot in ('EuroLeague', 'EuroCup', 'tirs à 2 tentés', 'points', 'NON BRANCHÉ', 'lancers'):
        assert mot in q, mot
    assert not re.search(r'bookmaker|marché|\bcotes?\b|\bpari', q, flags=re.I)
