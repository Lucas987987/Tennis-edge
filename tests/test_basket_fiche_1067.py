"""1067 (17/12/2026, Lucas : « que la fiche joueur basket dépasse celle d'un concurrent ») : potentiel derrière chaque
barre (occasions de rebond reconstruites du jeu par jeu, points possibles, tirs à 3 points tentés), face-à-face sur tout
l'historique, profil de l'adversaire (règles chiffrées), saison précédente en pâle ; fichier à part servi avec le même
contrôle d'accès que la fiche actuelle. Sans réseau, rien n'est écrit dans le dépôt (tmp_path)."""
import gzip
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import fiche_plus as FP  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
INTERDITS = r'\b(cotes?|paris?|parier|march[ée]|value|odds|bet|bookmakers?|pinnacle)\b'


# ------------------------------------------------------------------------------------------------ occasions de rebond
def match_europe():
    """Un petit match EuroLeague : A (a1..a6), B (b1..b5) ; a6 remplace a5 au 2e quart-temps."""
    tit = {'A': {'a1', 'a2', 'a3', 'a4', 'a5'}, 'B': {'b1', 'b2', 'b3', 'b4', 'b5'}}
    roster = {p: e for e, S in tit.items() for p in S}
    roster['a6'] = 'A'
    L = [[1, '', '', '', 'BP', None, None],
         [1, '09:30', 'A', 'a1', '2FGA', None, None], [1, '09:28', 'B', 'b1', 'D', None, None],
         [1, '09:00', 'B', 'b2', '3FGA', None, None], [1, '08:58', 'A', '', 'D', None, None],          # rebond d'équipe
         [1, '08:00', 'A', 'a2', 'FTA', None, None], [1, '08:00', 'A', 'a2', 'FTM', 1, 0],            # 1er lancer manqué : pas d'occasion
         [1, '07:00', 'B', 'b3', 'FTM', 1, 1], [1, '07:00', 'B', 'b3', 'FTA', None, None],            # dernier manqué : occasion
         [1, '06:59', 'A', 'a5', 'D', None, None],
         [1, '', '', '', 'EP', None, None], [2, '', '', '', 'BP', None, None],
         [2, '10:00', 'A', 'a5', 'OUT', None, None], [2, '10:00', 'A', 'a6', 'IN', None, None],
         [2, '05:00', 'A', 'a6', '2FGA', None, None], [2, '04:58', 'A', 'a6', 'O', None, None],
         [2, '04:50', 'A', 'a6', '2FGM', 3, 1], [2, '', '', '', 'EP', None, None]]
    for per in (3, 4):
        L += [[per, '', '', '', 'BP', None, None], [per, '05:00', 'B', 'b4', '2FGM', 2, 2], [per, '', '', '', 'EP', None, None]]
    return L, roster, tit


def test_reconstruction_europe():
    L, roster, tit = match_europe()
    evs = FP.normaliser_europe(L)
    assert [g for _, _, g, _ in evs if g in ('mt', 'ml')] == ['mt', 'mt', 'ml', 'mt']           # le 1er lancer manqué ne compte pas
    R = FP.reconstruire(evs, roster, tit, FP.DUREES['E'])
    assert R['occ']['a1'] == 4 and R['occ']['a5'] == 3 and R['occ']['a6'] == 1 and R['occ']['b1'] == 4
    assert R['reb'] == {'b1': 1, 'a5': 1, 'a6': 1}
    assert abs(R['sec']['a5'] - 600) < 1e-6 and abs(R['sec']['a6'] - 1800) < 1e-6 and abs(R['sec']['a1'] - 2400) < 1e-6
    assert R['cinq'] == 1.0 and R['acteurs'] == 1.0
    mins = {p: 40 for p in roster}
    mins.update({'a5': 10, 'a6': 30})
    o, v = FP.occasions_match(evs, roster, tit, mins, FP.DUREES['E'])
    assert v['ok'] and o['a1'] == 4 and o['a6'] == 1
    mins['a6'] = 12                                                                            # minutes de la feuille incohérentes
    o2, v2 = FP.occasions_match(evs, roster, tit, mins, FP.DUREES['E'])
    assert o2 == {} and not v2['ok']                                                           # rien plutôt qu'une valeur douteuse


def test_nba_remplacements_par_paire_sens_retrouve():
    """Forme ESPN : remplacements par paire, rien entre les périodes ; l'ordre « qui entre » est retrouvé."""
    types = {'1': 'Jump Shot', '2': 'Defensive Rebound', '3': 'Substitution', '4': 'Free Throw - 1 of 2',
             '5': 'Free Throw - 2 of 2', '6': 'End Period', '7': 'Technical Foul', '8': 'Offensive Rebound'}
    A, Bq = [f'a{i}' for i in range(1, 7)], [f'b{i}' for i in range(1, 6)]
    roster = dict({p: 'AAA' for p in A}, **{p: 'BBB' for p in Bq})
    tit = {'AAA': set(A[:5]), 'BBB': set(Bq)}
    for entre in (0, 1):
        paire = ['a6', 'a5'] if entre == 0 else ['a5', 'a6']                                   # (entre, sort) ou (sort, entre)
        L = [[1, '11:00', 'AAA', ['a1'], 1, 0, 0, 0, 25, 10, 2], [1, '10:58', 'BBB', ['b1'], 2, 0, 0, 0],
             [1, '10:00', 'AAA', ['a2'], 4, 0, 0, 0], [1, '10:00', 'AAA', ['a2'], 5, 0, 0, 0],    # 1 sur 2 manqué : pas d'occasion
             [1, '9:59', 'BBB', [], 2, 0, 0, 0],
             [1, '6:00', 'AAA', paire, 3, 0, 0, 0], [1, '5:00', 'AAA', ['a6'], 1, 0, 0, 0, 25, 20, 3],
             [1, '4:59', 'AAA', ['a6'], 8, 0, 0, 0], [1, '0:00', None, [], 6, 0, 0, 0],
             [1, '45.3', 'BBB', ['b9'], 7, 0, 0, 0]]                                            # technique (banc) : ignorée
        for per in (2, 3, 4):
            L += [[per, '6:00', 'AAA', ['a6'], 1, 2, 2, 0, 25, 5, 2], [per, '5:00', 'AAA', ['a1', 'b2'], 99, 0, 0, 0],
                  [per, '4:00', 'BBB', ['b3'], 1, 2, 2, 2, 25, 5, 2]]
        evs = FP.normaliser_nba(L, types)
        mins = {p: 48 for p in roster}
        mins.update({'a5': 6, 'a6': 42})
        o, v = FP.occasions_match(evs, roster, tit, mins, FP.DUREES['N'])
        assert v['ok'] and v['sens'] == entre, (entre, v)
        assert o['a5'] == 2 and o['a6'] == 1 and o['b1'] == 3                                    # a5 sorti à 6:00 du 1er quart


def test_secondes():
    assert FP.secondes('07:31') == 451 and FP.secondes('7:31') == 451 and FP.secondes('45.3') == 45.3
    assert FP.secondes('') is None and FP.secondes('x') is None


# ------------------------------------------------------------------------------------------------ profils
def test_profils_regles():
    """6 équipes, 10 matchs chacune : tiers = 2 équipes."""
    L = []
    for i, eq in enumerate('ABCDEF'):
        for _ in range(10):
            L.append(('N', 2026, eq, 90 + i, 48.0, {'tpm': 10 + i, 'fgm2': 20 + i, 'fga2': 40, 'reb': 50 - i}))
    L.append(('N', 2026, 'G', 120, 48.0, {'tpm': 30, 'fgm2': 0, 'fga2': 40, 'reb': 90}))      # 1 match : pas de profil
    P = FP.profils_equipes(L, {'N': 48})
    assert ('N', 2026, 'G') not in P
    assert P[('N', 2026, 'F')]['p'] == ['rapide', 'trois'] and P[('N', 2026, 'E')]['p'] == ['rapide', 'trois']
    assert P[('N', 2026, 'A')]['p'] == ['lent', 'deux', 'rebonds'] and P[('N', 2026, 'C')]['p'] == []
    assert P[('N', 2026, 'F')]['m']['rythme'] == [95.0, 1, 6] and P[('N', 2026, 'A')]['m']['deux_c'] == [50.0, 6, 6]
    assert FP.masque(['lent', 'rebonds']) == 2 + 16 and FP.PROFILS == ('rapide', 'lent', 'trois', 'deux', 'rebonds')
    assert FP.MIN_MATCHS_PROFIL == 10 and 'tiers' in FP.REGLE


def test_lignes_adversaire():
    H = [('2024-01-0%d' % i, 'N', 2023, 'BOS' if i % 2 else 'NY', [i, 10 * i]) for i in range(1, 8)]
    H += [('2026-12-01', 'N', 2026, 'NY', [99, 0]), ('2026-12-20', 'N', 2026, 'BOS', [50, 0])]   # le dernier : après le match
    prof = {('N', 2023, 'NY'): ['rapide'], ('N', 2026, 'NY'): ['rapide', 'lent']}
    (fl, fd), (pr, pd) = FP.lignes_adversaire(H, 'BOS', '2026-12-15', lambda x: x, lambda c, s, a: prof.get((c, s, a)) or [], ['rapide'], 2024)
    assert fl == [[7, 70], [5, 50], [3, 30], [1, 10]] and fd == 2023
    assert pr == [[1, 99, 0]] and pd == 2026                                                    # 2023 < saison minimale (2024)


# ------------------------------------------------------------------------------------------------ assemblage NBA
def ligne_espn(pid, tit, mn, pts, reb):
    return [pid, 'Nom ' + pid, tit, mn, pts, 4, 9, 1, 3, 2, 3, 1, reb - 1, reb, 2, 1, 0, 1, 2, 0]


def test_fiche_nba(tmp_path):
    import previsions_nba as PN
    M = []
    jours = [('2015-11-0%d' % i, 2015) for i in range(1, 4)] + [('2025-03-0%d' % i, 2025) for i in range(1, 6)] + \
        [('2026-11-0%d' % i, 2026) for i in range(1, 4)]
    for n, (jour, s) in enumerate(jours):
        adv = 'BOS' if n % 2 == 0 else 'NY'
        J = {'LAL': [ligne_espn(f'l{i}', 1 if i < 5 else 0, 30 if i < 5 else 20, 10 + n, 5) for i in range(6)],
             adv: [ligne_espn(f'{adv}{i}', 1 if i < 5 else 0, 30 if i < 5 else 20, 8, 4) for i in range(6)]}
        M.append({'id': str(100 + n), 'saison': s, 'jour': jour, 'date': jour + 'T01:00Z', 'type': 'reguliere', 'dom': 'LAL',
                  'ext': adv, 'exploitable': True, 'poss': 100.0, 'minutes_equipe': 240.0, 'joueurs': J})
    doc = {'saison': 2026, 'matchs': [{'statut': 'a_venir', 'date': '2026-12-20', 'dom': {'code': 'LAL'}, 'ext': {'code': 'BOS'},
                                       'joueurs': {'dom': [{'id': 'N:l0'}], 'ext': []}}]}
    pbp = tmp_path / 'pbp'
    pbp.mkdir()
    types = {'1': 'Jump Shot', '3': 'Substitution', '2': 'Defensive Rebound'}
    jeu = [[1, '11:00', 'LAL', ['l0'], 1, 0, 0, 0, 25, 10, 2], [1, '10:58', 'NY', ['NY0'], 2, 0, 0, 0]]
    for per in (2, 3, 4):
        jeu += [[per, '6:00', 'LAL', ['l1', 'NY1'], 99, 0, 0, 0]]
    with gzip.open(pbp / 'NBA2026_2026-11.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'types': types, 'matchs': {'109': {'e': {}, 'j': jeu}}}, f)
    traces = []
    F = FP.fiche_nba(M, doc, str(tmp_path), PN.valeurs18, journal=traces.append)
    e = F['j']['N:l0']
    assert F['st'] == list(FP.ST_NBA)
    assert len(e['a']['BOS']['fl']) == 6 and e['a']['BOS']['fd'] == 2015 and e['a']['BOS']['fl'][0][0] == 20   # tout l'historique
    assert len(e['prec']) == 5 and e['prec'][0][0] == '2025-03-05' and len(e['prec'][0]) == 21                  # 3 matchs cette saison, 5 la précédente
    assert 'occ' not in e and F['verif_occasions'] == {'matchs': 1, 'verifies': 0}             # jeu par jeu incohérent : rien
    assert traces and not any('Nom ' in t for t in traces)                                                       # journal public : aucun nom
    libre = FP.version_libre(F, FP.joueurs_ouverts({'matchs': [{'statut': 'a_venir', 'verrou': True, 'joueurs': {'dom': [{'id': 'N:l0'}]}}]}))
    assert libre['j'] == {} and libre['acces'] == 'libre'
    assert FP.joueurs_ouverts({'matchs': [{'statut': 'a_venir', 'joueurs': {'dom': [{'id': 'N:l0'}], 'ext': []}}]}) == {'N:l0'}
    assert not re.search(INTERDITS, json.dumps(F, ensure_ascii=False), re.I)


# ------------------------------------------------------------------------------------------------ page (node)
def test_page_fiche(tmp_path):
    import notes_perf as NP
    NOMS = NP.NOMS18
    bloc = B[B.index('function noteValeur('):B.index('function vueJoueur(')]

    def ligne(**k):
        v = [0] * 18
        for a, b in k.items():
            v[NOMS.index(a)] = b
        return v
    jeux = [[f'2026-12-{10 - i:02d}', 'DEN', 'D'] + ligne(minutes=30, points=10 + i, rebonds=6 + i, t2_tentes=6, t2_reussis=3,
                                                         t3_tentes=4, t3_reussis=1, lf_tentes=2, lf_reussis=1) for i in range(4)]
    prec = [[f'2026-03-{20 - i:02d}', 'SA', 'E'] + ligne(minutes=28, points=20, rebonds=12, t2_tentes=8, t2_reussis=5,
                                                        t3_tentes=3, t3_reussis=2, lf_tentes=4, lf_reussis=3) for i in range(6)]
    st = list(FP.ST_NBA)
    fl = [[20, 9] + [0] * 6] * 6 + [[5, 2] + [0] * 6] * 3
    pr = [[2, 15, 8] + [0] * 6] * 3 + [[4, 30, 3] + [0] * 6] * 6
    fiche = {'st': st, 'profils': {'ordre': list(FP.PROFILS), 'libelles': FP.LIBELLES},
             'eq': {'N:SA': {'p': ['lent', 'trois'], 'm': {'rythme': [97.1, 28, 30]}}},
             'j': {'N:1': {'prec': prec, 'occ': {g[0]: 40 for g in jeux + prec}, 'a': {'SA': {'fl': fl, 'fd': 2015, 'pr': pr, 'pd': 2024}}}}}
    stubs = """
const NOMS = %s; const D = {stats: NOMS.map(c => ({cle: c})), notes_ref: {}, defense_postes: {}}; const E = {joueur: 'N:1'};
const iStat = k => NOMS.indexOf(k); const tx = (a, b) => a; const esc = x => String(x); const nq = x => x; const COMP = {N: 'NBA'};
const dec = (v, d = 1) => v == null ? '–' : Number(v).toFixed(d).replace('.', ','); const jourCourt = x => x;
function moy(a) { a = a.filter(x => x != null); return a.length ? a.reduce((x, y) => x + y, 0) / a.length : null; }
const libStat = k => k; const libEn = k => k; const alerteSeuil = () => ''; const tableQ = () => [[0]]; const pAuMoins = (Q, c, n) => 0.6; const pAuMoinsStat = () => 0.5; const corrigeSerie = (c, k, j, p) => p; const pJoueur = () => null;
""" % json.dumps(NOMS)
    script = """
const P = {jeux: %s};
const ctx = {c: 'dom', m: {comp: 'N', dom: {code: 'BOS', nom: 'Boston'}, ext: {code: 'SA', nom: 'Spurs'}}, j: {h2h: [['2026-01-01', 'D'].concat(%s)]}};
const avant = matchParMatch(P, ctx, 'points', [12, 8, 16], 'N');
FICHE.N = %s;
E.seuil = null; const pts = matchParMatch(P, ctx, 'points', [12, 8, 16], 'N');
E.seuil = null; const reb = matchParMatch(P, ctx, 'rebonds', [8, 5, 11], 'N');
E.pot = {rebonds: true}; E.seuil = null; const reb2 = matchParMatch(P, ctx, 'rebonds', [8, 5, 11], 'N');
E.seuil = null; const pas = matchParMatch(P, ctx, 'passes', [3, 1, 5], 'N');
console.log(JSON.stringify({avant, pts, reb, reb2, pas}));
""" % (json.dumps(jeux), json.dumps(ligne(minutes=30, points=24)), json.dumps(fiche))
    f = tmp_path / 't.js'
    f.write_text(stubs + bloc + script, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    # sans fiche : comme avant (4 matchs cette saison, face-à-face court), rien de pâle ni de profil
    assert '1/1 (dernier face à eux)' in o['avant'] and 'Barres pâles' not in o['avant'] and 'Profil' not in o['avant']
    assert 'Points possibles' in o['avant']                                                     # feuilles : déjà là sans la fiche
    # saison précédente en pâle, 10 derniers = 4 + 6
    assert 'Barres pâles : saison précédente (6 matchs, il a joué 4 matchs cette saison)' in o['pts'] and 'opacity=".32"' in o['pts']
    assert 'sur ses 10 derniers matchs' in o['pts'] and 'Cette saison' in o['pts']
    # face-à-face sur tout l'historique, avec la période
    assert 'Face à Spurs' in o['pts'] and '6/9 depuis 2015‑16' in o['pts'] and 'dernier face à eux' not in o['pts']
    # profil : points → « concède à 3 points » (avant « rythme lent ») ; 6 matchs à 30 points, seuil 12 : 6/6
    assert 'Profil · concède à 3 points' in o['pts'] and '6/6 contre ces équipes depuis 2024‑25' in o['pts']
    assert 'Profil de Spurs cette saison' in o['pts'] and 'rythme lent · concède à 3 points' in o['pts'] and '28e sur 30' in o['pts']
    # rebonds : profil « rythme lent » (3 matchs) → pas de conclusion sous 5
    assert 'Profil · rythme lent' in o['reb'] and 'pas de conclusion sous 5' in o['reb']
    # potentiel : points en pointillés par défaut ; rebonds repliés au départ, la ligne « occasions · % captées » toujours là
    assert 'stroke-dasharray="3 3"' in o['pts'] and 'En pointillés : ses points possibles' in o['pts'] and 'de réussite au tir' in o['pts']
    assert 'stroke-dasharray="3 3"' not in o['reb'] and 'occasions de rebond par match' in o['reb'] and '<b>26 %</b> captées' in o['reb']   # (6+7+8+9+6×12) / (10×40)
    assert '<b>40,0</b> occasions de rebond par match · <b>' in o['reb'] and 'aria-pressed="false"' in o['reb']
    assert 'stroke-dasharray="3 3"' in o['reb2'] and 'aria-pressed="true"' in o['reb2']
    assert 'data-pot=' not in o['pas'] and 'Profil · rythme lent' in o['pas']                   # passes : pas de potentiel (aucune donnée)
    for t in o.values():
        assert not re.search(INTERDITS, t, re.I)


def test_branchements_page():
    assert "if (ctx) chargerFiche(compJ);" in B and "'/nba_fiche.json' : '/basket_fiche.json'" in B
    assert "const pb = e.target.closest('[data-pot]');" in B and "'dstat', 'pot']" in B
    assert 'capture' not in (R / 'algo/index.html').read_text(encoding='utf-8')


# ------------------------------------------------------------------------------------------------ worker, workflows, scripts
def test_worker_et_deploiement():
    assert "'/nba_fiche.json': 'nba_fiche.json', '/basket_fiche.json': 'basket_fiche.json'," in W
    assert "'/nba_fiche.json': 'nba_fiche_libre.json', '/basket_fiche.json': 'basket_fiche_libre.json' });" in W
    D = (R / '.github/workflows/deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_fiche_basket_1067.mjs' in D and (R / 'workers/algo/test_fiche_basket_1067.mjs').exists()


def test_scripts_et_workflows():
    PN = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    PE = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert "CLE_FICHE = 'site/algo/nba_fiche.json'" in PN and "FPL.fiche_nba(M, doc, brut, valeurs18" in PN
    assert "vers += [(CLE_FICHE, fiche_), (CLE_FICHE_LIBRE, fiche_libre_)]" in PN
    assert "CLE_FICHE = 'site/algo/basket_fiche.json'" in PE and "FPL.fiche_europe(M, doc, brut, EJ.NOMS" in PE
    assert "r2.put(CLE_FICHE_LIBRE," in PE
    Q = (R / '.github/workflows/basket_quotidien.yml').read_text(encoding='utf-8')
    assert 'python basket/collecte_pbp.py --de "$S" --a "$S" --minutes 5' in Q
    for wf in ('basket_quotidien.yml', 'basket_nba_collecte.yml', 'deploy_algo.yml'):
        for ligne in (R / '.github/workflows' / wf).read_text(encoding='utf-8').splitlines():
            if re.match(r'\s*(- )?name:', ligne) and not ligne.strip().startswith('- name:') and ligne.startswith('name:'):
                assert ': ' not in ligne.split('name:', 1)[1], ligne


def test_collecte_pbp_ne_reecrit_pas_sans_nouveau(tmp_path, monkeypatch):
    import collecte as CO
    import collecte_pbp as CP
    monkeypatch.setattr(CO, 'BRUT', str(tmp_path))
    monkeypatch.setattr(CP, 'a_demander', lambda s: [1])
    CP.ecrire({'saison': 'E2026', 'matchs': {'1': [[1, '10:00', 'A', 'x', '2FGA', None, None]]}, 'complet': False})
    avant = (tmp_path / 'pbp_E2026.json.gz').read_bytes()
    n, etat = CP.collecter('E2026', True, 1e18, get=lambda u: (500, ''), journal=lambda *_: None)
    assert n == 0 and 'rien de nouveau' in etat and (tmp_path / 'pbp_E2026.json.gz').read_bytes() == avant


def test_vraies_donnees_europe_si_presentes():
    """Sur un vrai match de la copie (si le jeu par jeu y est) : la reconstruction passe ses vérifications."""
    p, f = R / 'basket/brut/pbp_E2025.json.gz', R / 'basket/brut/E2025.json.gz'
    if not (p.exists() and f.exists()):
        return
    with gzip.open(p, 'rt', encoding='utf-8') as h:
        pb = json.load(h)
    with gzip.open(f, 'rt', encoding='utf-8') as h:
        d = json.load(h)
    ok = n = 0
    for g in list(pb['matchs'])[:25]:
        fe = (d.get('feuilles') or {}).get(g)
        if not fe:
            continue
        roster, tit, mins = {}, {}, {}
        for eq in fe.get('Stats') or []:
            for x in eq.get('PlayersStats') or []:
                pid, t = str(x.get('Player_ID') or '').strip(), x.get('Team')
                mm, ss = str(x.get('Minutes') or '0:0').split(':') if ':' in str(x.get('Minutes') or '') else ('0', '0')
                roster[pid], mins[pid] = t, int(mm) + int(ss) / 60
                if x.get('IsStarter'):
                    tit.setdefault(t, set()).add(pid)
        _, v = FP.occasions_match(FP.normaliser_europe(pb['matchs'][g]), roster, tit, mins, FP.DUREES['E'])
        n += 1
        ok += v['ok']
    assert n >= 20 and ok >= 0.9 * n
