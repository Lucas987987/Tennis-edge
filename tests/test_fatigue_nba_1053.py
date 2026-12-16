"""1053 (16/12/2026, Lucas : « badges de fatigue NBA ») — les faits de calendrier de chaque équipe d'un match NBA
(basket/nba/fatigue_nba.py, posés par basket/nba/previsions_nba.py) et leur affichage dans algo/basket.html (carte de
la liste, fiche du match, y compris verrouillée). Petit calendrier factice : la veille, 3 en 4, repos, tournée,
changement de fuseau / minuit, jours non couverts. Aucun réseau ; rien n'est écrit dans le dépôt (tmp_path)."""
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import fatigue_nba as FN  # noqa: E402

PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
SRC_P = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
D0 = dt.date(2026, 12, 1)
UTC = dt.timezone.utc


def j(n):
    return D0 + dt.timedelta(days=n)


def mt(i, n, dom, ext, **k):
    return dict({'id': str(i), 'jour': j(n), 'dom': dom, 'ext': ext}, **k)


# ================================================================================================ 1. le calcul
def test_veille_et_modele():
    M = [mt(1, 0, 'BOS', 'MIA'), mt(2, 1, 'NY', 'BOS'), mt(3, 3, 'BOS', 'NY')]
    B = FN.badges(M, None, joues={'1'})
    b = B['2']['ext']                                                     # Boston : joué la veille (match 1, déjà appris)
    assert b['b2b'] is True and b['b2b_algo'] is True and b['repos'] == 0 and b['tournee'] == 1
    assert B['2']['dom']['b2b'] is False and B['2']['dom']['repos'] is None    # 1er match de New York : rien
    assert 'b2b_algo' not in B['3']['dom'] and B['3']['dom']['repos'] == 1 and B['3']['dom']['tournee'] == 0
    # le match de la veille n'est pas encore joué (pas appris) : « 2e soir de suite », mais pas encore dans le %
    assert FN.badges(M, None, joues=())['2']['ext']['b2b_algo'] is False
    assert FN.badges(M, None, joues={'1'}, algo_veille=False)['2']['ext']['b2b_algo'] is False


def test_trois_en_quatre():
    M = [mt(1, 0, 'BOS', 'MIA'), mt(2, 2, 'BOS', 'NY'), mt(3, 3, 'BOS', 'CHI'),      # 0, 2, 3 : 3e en 4 soirs, la veille
         mt(4, 5, 'BOS', 'DAL'), mt(5, 7, 'BOS', 'DEN'), mt(6, 9, 'BOS', 'LAL')]        # tous les deux jours : jamais 3 en 4
    B = FN.badges(M)
    assert B['3']['dom']['trois_en_quatre'] is True and B['3']['dom']['b2b'] is True
    assert B['2']['dom']['trois_en_quatre'] is False
    assert B['4']['dom']['trois_en_quatre'] is True and B['4']['dom']['b2b'] is False   # 2, 3, 5 : 3 en 4 sans la veille
    assert B['5']['dom']['trois_en_quatre'] is False and B['6']['dom']['trois_en_quatre'] is False
    assert [B[str(i)]['dom']['repos'] for i in range(1, 7)] == [None, 1, 0, 1, 1, 1]


def test_repos_et_jours_non_couverts():
    M = [mt(1, 0, 'BOS', 'MIA'), mt(2, 4, 'MIA', 'BOS')]
    assert FN.badges(M)['2']['ext']['repos'] == 3 and FN.badges(M)['2']['dom']['repos'] == 3
    couverts = {j(n) for n in range(0, 5) if n != 2}                              # un jour sans données au milieu
    B = FN.badges(M, couverts)
    assert B['2']['ext']['repos'] is None and B['2']['ext']['tournee'] is None      # rien plutôt que faux
    assert B['2']['ext']['b2b'] is False


def test_tournee_et_terrain_neutre():
    M = [mt(1, 0, 'LAL', 'BOS'), mt(2, 2, 'MIA', 'LAL'), mt(3, 4, 'NY', 'LAL'), mt(4, 5, 'BKN', 'LAL'),
         mt(5, 7, 'BOS', 'LAL'), mt(6, 9, 'LAL', 'MIA')]
    B = FN.badges(M)
    assert [B[str(i)]['ext']['tournee'] for i in (2, 3, 4, 5)] == [1, 2, 3, 4]
    assert B['6']['dom']['tournee'] == 0 and B['1']['dom']['tournee'] == 0
    # terrain neutre : hors de chez elle pour les deux équipes
    N = [mt(1, 0, 'BOS', 'MIA'), mt(2, 2, 'SA', 'BOS'), mt(3, 4, 'BOS', 'SA', neutre=True), mt(4, 6, 'DAL', 'BOS')]
    B = FN.badges(N)
    assert B['3']['dom']['tournee'] == 2 and B['3']['ext']['tournee'] == 1 and B['4']['ext']['tournee'] == 3
    # un jour non couvert au milieu de la tournée : pas de compte
    assert FN.badges(M, {j(n) for n in range(10) if n != 3})['5']['ext']['tournee'] is None


def test_fuseau_et_minuit():
    assert FN.jour_du('2026-12-12T03:30Z') == dt.date(2026, 12, 11)               # Los Angeles 19 h 30 : le soir du 11
    assert FN.jour_du('2026-12-11T23:30Z', 'Europe/Paris') == dt.date(2026, 12, 12)
    assert FN.jour_du('2026-07-01T03:30Z') == dt.date(2026, 6, 30) and FN.jour_du('illisible') is None
    # midi à New York le 11 (17 h UTC), puis 22 h à New York le 12 (3 h UTC le 13) : la veille, en jours de New York
    cal = [{'id': '1', 'date': '2026-12-11T17:00Z', 'dom': 'BOS', 'ext': 'MIA', 'type': 'reguliere', 'etat': 'post', 'fini': True},
           {'id': '2', 'date': '2026-12-13T03:00Z', 'dom': 'LAL', 'ext': 'BOS', 'type': 'reguliere', 'etat': 'pre', 'fini': False}]
    T, neutres, couverts, joues = FN.calendrier_saison([], cal, 2026, [], 2026, dt.date(2026, 12, 11))
    assert T['2']['jour'] == dt.date(2026, 12, 12)
    assert FN.badges(list(T.values()))['2']['ext']['b2b'] is True
    # 3 h 30 UTC le 12 (Los Angeles, le 11 au soir) puis 0 h 30 UTC le 13 (le 12 au soir) : la veille aussi
    cal = [dict(cal[0], date='2026-12-12T03:30Z'), dict(cal[1], date='2026-12-13T00:30Z')]
    T = FN.calendrier_saison([], cal, 2026, [], 2026, dt.date(2026, 12, 11))[0]
    assert FN.badges(list(T.values()))['2']['ext']['b2b'] is True


def test_calendrier_saison_sources():
    M = [{'id': '10', 'saison': 2026, 'jour': '2026-12-01', 'dom': 'BOS', 'ext': 'MIA'},
         {'id': '11', 'saison': 2026, 'jour': '2026-12-03', 'dom': 'MIA', 'ext': 'BOS'},
         {'id': '9', 'saison': 2025, 'jour': '2026-04-10', 'dom': 'BOS', 'ext': 'NY'}]
    cal = [{'id': '11', 'date': '2026-12-04T00:00Z', 'dom': 'MIA', 'ext': 'BOS', 'type': 'reguliere', 'fini': True, 'etat': 'post', 'neutre': True},
           {'id': '12', 'date': '2026-12-05T00:00Z', 'dom': 'BOS', 'ext': 'NY', 'type': 'reguliere', 'fini': False, 'etat': 'post'},    # reporté
           {'id': '13', 'date': '2026-12-06T00:00Z', 'dom': 'BOS', 'ext': 'NY', 'type': 'reguliere', 'fini': False, 'etoiles': True, 'etat': 'pre'},
           {'id': '14', 'date': '2026-12-06T00:00Z', 'dom': 'BOS', 'ext': 'XXX', 'type': 'reguliere', 'fini': False, 'etat': 'pre'},
           {'id': '15', 'date': '2026-12-07T00:00Z', 'dom': 'BOS', 'ext': 'NY', 'type': 'reguliere', 'fini': False, 'etat': 'pre'}]
    av = [{'id': '16', 'date': '2026-12-08T00:30Z', 'dom': 'NY', 'ext': 'BOS', 'saison': 2026, 'type': 'reguliere'},
          {'id': '17', 'date': '2026-12-08T00:30Z', 'dom': 'NY', 'ext': 'BOS', 'saison': 2027, 'type': 'reguliere'}]
    T, neutres, couverts, joues = FN.calendrier_saison(M, cal, 2026, av, 2026, dt.date(2026, 12, 4))
    assert sorted(T) == ['10', '11', '15', '16'] and T['11']['jour'] == dt.date(2026, 12, 3)     # les matchs joués d'abord
    assert neutres == {'11'} and joues == {'10', '11'} and couverts == {dt.date(2026, 12, n) for n in (1, 2, 3)}
    assert FN.calendrier_saison(M, cal, 2025, av, 2026, dt.date(2026, 12, 4))[0].keys() == {'10', '11', '16'}   # autre saison
    c = FN.couverture(couverts, ['2026-12-03', '2026-12-04', 'x'], '2026-12-06', dt.date(2026, 12, 4))
    assert c == {dt.date(2026, 12, n) for n in range(1, 7)}
    # a_venir.json ne garde que les matchs pas encore commencés : aujourd'hui n'est pas couvert par lui
    assert dt.date(2026, 12, 4) not in FN.couverture(set(), [], '2026-12-06', dt.date(2026, 12, 4))


def test_enrichir_document_et_versions_libres():
    M = [{'id': '1', 'saison': 2026, 'jour': '2026-12-10', 'dom': 'BOS', 'ext': 'MIA'}]
    av = {'du': '2026-12-11', 'au': '2026-12-13',
          'matchs': [{'id': '2', 'date': '2026-12-12T00:30Z', 'dom': 'NY', 'ext': 'BOS', 'saison': 2026, 'type': 'reguliere'},
                     {'id': '3', 'date': '2026-12-15T00:30Z', 'dom': 'MIA', 'ext': 'NY', 'saison': 2026, 'type': 'reguliere'}]}
    cal_jours = ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15']
    doc = {'saison': 2026, 'matchs': [
        {'id': 'N2026_2', 'comp': 'N', 'statut': 'a_venir', 'debut': '2026-12-12T00:30Z', 'p_dom': 61.0, 'score_dom': 110, 'score_ext': 105,
         'dom': {'code': 'NY', 'nom': 'New York Knicks'}, 'ext': {'code': 'BOS', 'nom': 'Boston Celtics'}, 'joueurs': {'dom': [], 'ext': []}},
        {'id': 'N2026_3', 'comp': 'N', 'statut': 'a_venir', 'debut': '2026-12-15T00:30Z', 'p_dom': 40.0,
         'dom': {'code': 'MIA', 'nom': 'Miami Heat'}, 'ext': {'code': 'NY', 'nom': 'New York Knicks'}, 'joueurs': {'dom': [], 'ext': []}},
        {'id': 'E2026_9', 'comp': 'E', 'statut': 'a_venir', 'debut': '2026-12-12T19:00Z'}]}
    n = FN.enrichir(doc, M, [], 2026, cal_jours, av, dt.datetime(2026, 12, 11, 15, tzinfo=UTC))
    assert n == 2 and 'fatigue' not in doc['matchs'][2]                                   # l'Europe : rien
    f = doc['matchs'][0]['fatigue']
    assert f['ext'] == {'b2b': True, 'b2b_algo': True, 'trois_en_quatre': False, 'repos': 0, 'tournee': 1}
    assert doc['matchs'][1]['fatigue']['ext']['repos'] == 2 and doc['matchs'][1]['fatigue']['dom']['repos'] == 3
    # verrouillé (sans accès, compte gratuit) : les badges restent, le % caché ne revient pas
    import previsions_nba as P
    L = P.version_libre(doc, [], '2026-12-11T15:00Z')
    m = L['matchs'][0]
    assert m['verrou'] and 'p_dom' not in m and 'score_dom' not in m and m['fatigue'] == f
    C = P.version_compte(doc, [], '2026-12-11T15:00Z')
    assert C['matchs'][0]['fatigue'] == f and 'score_dom' not in C['matchs'][0]


def test_algo_lit_la_veille_et_branchement():
    assert FN.algo_lit_la_veille() is True                                  # modele_nba : veille_dom / veille_ext dans l'étage 1
    i = SRC_P.index('# 1053 (16/12/2026, Lucas : « badges de fatigue')   # le bloc des badges (le bilan 7 jours a aussi un 1053)
    assert SRC_P.index('garder_en_cours(doc,') < i < SRC_P.index('suivi = suivre(doc,')
    assert 'FN.enrichir(doc, M, cal_, s_cal_, jours_cal_' in SRC_P[i:i + 1200] and "except Exception as x:  # noqa: BLE001 — sans badges" in SRC_P


# ================================================================================================ 2. la page
STUBS = r"""
let EN = false; const tx = (fr, en) => EN ? en : fr;
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const nq = n => String(n || '');
"""
SCRIPT = r"""
const M = (fd, fe) => ({id: 'N2026_1', comp: 'N', dom: {code: 'POR', nom: 'Portland Trail Blazers'}, ext: {code: 'BOS', nom: 'Boston Celtics'}, fatigue: {dom: fd, ext: fe}});
const o = {};
const a = M({b2b: false, trois_en_quatre: false, repos: 3, tournee: 0}, {b2b: true, b2b_algo: true, trois_en_quatre: true, repos: 0, tournee: 4});
o.carte = puceFatigue1053(a); o.fiche = carteFatigue1053(a);
o.pasAlgo = carteFatigue1053(M({b2b: true, b2b_algo: false, repos: 0, tournee: 0}, {b2b: false, repos: 2, tournee: 2}));
o.rien = [puceFatigue1053(M({b2b: false, repos: 2, tournee: 0}, {b2b: false, repos: null, tournee: null})), carteFatigue1053({id: 'E1', comp: 'E', dom: {nom: 'x'}, ext: {nom: 'y'}})];
EN = true; o.en = puceFatigue1053(a); o.ficheEn = carteFatigue1053(a);
o.ord = [1, 2, 3, 4, 11, 12, 13, 21, 22, 23].map(ordEn1053);
console.log(JSON.stringify(o));
"""


def _bloc():
    i = PAGE.index('// 1053 (16/12/2026, Lucas : « badges de fatigue NBA »)')
    return PAGE[i:PAGE.index('function carteMatch(m) {', i)]


def test_page_sous_node(tmp_path):
    f = tmp_path / 't.js'
    f.write_text(STUBS + _bloc() + SCRIPT, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    c = o['carte']
    assert c.startswith('<div class="fat1053">') and c.count('<span class="fz a"') == 1 and c.count('<span class="fz b"') == 3
    assert 'Blazers · 3 jours de repos' in c and 'Celtics · 2e soir de suite' in c and 'Celtics · 3e match en 4 soirs' in c
    assert "Celtics · 4e match de suite à l'extérieur" in c
    assert 'title="A joué la veille. Déjà pris en compte dans le % de l\'algo."' in c
    assert c.count("Contexte seulement : le % de l'algo est calculé à part.") == 3
    fi = o['fiche']
    assert '📅 Leur calendrier' in fi and '<div class="fat-e a"><b>Portland Trail Blazers</b>' in fi and '<div class="fat-e b"><b>Boston Celtics</b>' in fi
    assert '<li>2e soir de suite<small>A joué la veille. Déjà pris en compte dans le % de l' in fi and 'pas un conseil' in fi
    assert 'il en tiendra compte une fois le match de la veille joué' in o['pasAlgo'] and 'Déjà pris en compte' not in o['pasAlgo']
    assert 'repos' not in o['pasAlgo'] and 'extérieur' not in o['pasAlgo']                       # sous les seuils : rien
    assert o['rien'] == ['', '']
    assert 'Celtics · 2nd night in a row' in o['en'] and 'Blazers · 3 days of rest' in o['en'] and 'Celtics · 4th straight road game' in o['en']
    assert "Already taken into account in the algo" in o['en'] and '📅 Their schedule' in o['ficheEn'] and 'not advice' in o['ficheEn']
    assert o['ord'] == ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '23rd']


def test_page_branchements():
    assert "<span class=\"v ${vd[1]}\">${droite('ext')}</span></div>\n    ${puceFatigue1053(m)}${p != null ? `<div class=\"barre\">" in PAGE
    assert "${carteFatigue1053(m)}${p != null ? blocPlus() : blocCompte()}" in PAGE                # fiche verrouillée : pour tous
    assert '${tete}${pxBoutonsMatch(m)}${carteFatigue1053(m)}' in PAGE
    assert '.fz.a{color:var(--p1)}.fz.b{color:var(--p2)}' in PAGE and '${carteProfil889(m)}${carteCles874(m)}' in PAGE
    b = _bloc()
    for motif in (r'(?i)(?<![\wÀ-ÿ])cotes?(?![\wÀ-ÿ])', r'(?i)(?<![\wÀ-ÿ])march[ée]s?(?![\wÀ-ÿ])', r'(?i)pinnacle', r'(?i)\bvalue\b',
                  r'(?i)(?<![\wÀ-ÿ])pari(?:s|er|ez)?(?![\wÀ-ÿ])', r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b', r'(?i)mise'):
        assert not re.search(motif, b), motif
