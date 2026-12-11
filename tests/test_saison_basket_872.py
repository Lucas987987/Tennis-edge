"""872 (11/12/2026, Lucas : « fais 1, 2, 3, 4 … il faut qu'on se différencie ») : la saison du basket vue par l'algo —
projection de fin de saison, enjeu des matchs à venir, classement de l'algo, statistiques avancées ; leurs pages Google
(français et anglais), leur place dans le plan du site, l'appli et la version libre. Sans réseau."""
import datetime as dt
import html
import importlib.util
import json
import pathlib
import re
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'scripts'))
import projection as PJ  # noqa: E402
import pages_basket as P  # noqa: E402

_s = importlib.util.spec_from_file_location('t766', R / 'tests' / 'test_basket_pages_766.py')
T = importlib.util.module_from_spec(_s)
_s.loader.exec_module(T)                                         # le jeu d'essai du 766 (brut, version libre)


# ------------------------------------------------------------------------------------------------ projection
def test_restants_aller_retour():
    R_ = PJ.restants(['A', 'B', 'C'], {('A', 'B'), ('C', 'A')})
    assert sorted(R_) == [('A', 'C'), ('B', 'A'), ('B', 'C'), ('C', 'B')]


def test_bornes():
    assert PJ.bornes([6, 10], 20) == [(0, 6), (6, 10), (10, 20)]
    assert PJ.bornes([4], 8) == [(0, 4), (4, 8)]


def groupe4():
    codes = ['A', 'B', 'C', 'D']
    bilan = {'A': [3, 0, 40], 'B': [2, 1, 10], 'C': [1, 2, -10], 'D': [0, 3, -40]}
    h2h = {('A', 'B'): 1, ('A', 'C'): 1, ('A', 'D'): 1, ('B', 'C'): 1, ('B', 'D'): 1, ('C', 'D'): 1}
    joues = {('A', 'B'), ('A', 'C'), ('A', 'D'), ('B', 'C'), ('B', 'D'), ('C', 'D')}
    matchs = [(a, b, 0.6) for a, b in PJ.restants(codes, joues)]
    return codes, bilan, h2h, matchs


def test_simuler_sommes_et_graine():
    codes, bilan, h2h, matchs = groupe4()
    par, _ = PJ.simuler(codes, bilan, h2h, matchs, [2], n=4000, graine=7)
    par2, _ = PJ.simuler(codes, bilan, h2h, matchs, [2], n=4000, graine=7)
    assert par == par2                                            # même graine, même projection (la page ne bouge pas)
    for c, x in par.items():
        assert abs(sum(x['places']) - 100) < 0.5 and abs(sum(x['zones']) - 100) < 0.5
        assert x['v'] <= x['v_bas'] <= x['v_att'] <= x['v_haut'] <= x['v'] + 3
    for i in range(4):                                            # chaque place est prise une fois par saison simulée
        assert abs(sum(x['places'][i] for x in par.values()) - 100) < 0.5
    assert par['A']['zones'][0] > par['B']['zones'][0] > par['C']['zones'][0] > par['D']['zones'][0]


def test_simuler_certitudes():
    """Un club qui ne peut plus être rattrapé est qualifié à 100 % ; un club qui ne peut plus rattraper, à 0 %."""
    codes = ['A', 'B', 'C', 'D']
    bilan = {'A': [6, 0, 90], 'B': [3, 3, 0], 'C': [3, 3, 0], 'D': [0, 5, -90]}
    par, _ = PJ.simuler(codes, bilan, {}, [('D', 'B', 0.5)], [1], n=2000, graine=1)
    assert par['A']['zones'] == [100.0, 0.0] and par['A']['premier'] == 100.0
    assert par['D']['zones'][0] == 0.0


def test_departage_confrontations_directes():
    """À égalité de victoires, les confrontations directes passent avant l'écart de points."""
    codes = ['A', 'B']
    bilan = {'A': [1, 1, -50], 'B': [1, 1, 50]}
    par, _ = PJ.simuler(codes, bilan, {('A', 'B'): 2}, [], [1], n=500, graine=3)
    assert par['A']['premier'] == 100.0


def test_enjeu_gagner_mieux_que_perdre():
    codes, bilan, h2h, matchs = groupe4()
    a, b = matchs[0][:2]
    _, enj = PJ.simuler(codes, bilan, h2h, matchs, [2], n=6000, graine=5, suivis=[(a, b)])
    e = enj[(a, b)]
    for c in (a, b):
        assert len(e[c]['gagne']) == 1 and e[c]['gagne'][0] >= e[c]['perd'][0]


def test_projeter_groupes_et_enjeux():
    J = lambda d: dt.date(2026, 10, d)   # noqa: E731
    M = [{'comp': 'U', 'saison': 2026, 'num': i + 1, 'date': J(i + 1), 'tour': 'RS', 'dom': a, 'ext': b, 'pd': 80, 'pe': 70, 'stats': None}
         for i, (a, b) in enumerate([('A', 'B'), ('C', 'D'), ('A', 'C'), ('B', 'D')])]
    cle_de = {('U2026', i + 1): ('U2026', 'RS', 'A') for i in range(4)}
    out, enj = PJ.projeter(M, 2026, (cle_de, {('U2026', 'RS', 'A'): 4}, None), lambda c, a, b: 0.55,
                           lambda c, s, n: [2], dt.date(2026, 12, 11), suivis=[('U', 'B', 'A')], n=2000)
    g = out['U'][0]
    assert g['n_restants'] == 8 and g['groupe'] == 'A' and set(g['equipes']) == {'A', 'B', 'C', 'D'}
    assert g['equipes']['A']['v'] == 2 and g['zones_fr'][-1] == 'Éliminé'
    assert ('U', 'B', 'A') in enj
    assert PJ.projeter(M, 2026, None, None, None, dt.date(2026, 12, 11)) == ({}, {})


def test_noms_zones():
    assert PJ.noms_zones('E', [6, 10]) == ['Quarts de finale', 'Play-in', 'Éliminé']
    assert PJ.noms_zones('U', [4], 'en') == ['Eighth-finals', 'Out']


# ------------------------------------------------------------------------------------------------ force, stats
def test_force():
    notes = lambda c, a, b: ({'A': 0.7, 'B': 0.5, 'C': 0.3}[a], 1.1, 1.0)   # noqa: E731
    F = PJ.force({'E': ['A', 'B', 'C']}, notes)
    assert F['E:A'] == {'force': 70.0, 'att': 110.0, 'def': 100.0, 'rang': 1} and F['E:C']['rang'] == 3


def stats(pts, f2=(20, 40), f3=(10, 30), lf=(15, 20), ro=10, rd=25, to=12):
    return {'Minutes': '200:00', 'Points': pts, 'FieldGoalsMade2': f2[0], 'FieldGoalsAttempted2': f2[1], 'FieldGoalsMade3': f3[0],
            'FieldGoalsAttempted3': f3[1], 'FreeThrowsMade': lf[0], 'FreeThrowsAttempted': lf[1], 'OffensiveRebounds': ro,
            'DefensiveRebounds': rd, 'Turnovers': to}


def test_stats_avancees_formules():
    a, b = stats(85), stats(70, f2=(15, 40), f3=(8, 30), lf=(16, 20), ro=8, rd=30, to=14)
    M = [{'comp': 'E', 'saison': 2026, 'dom': 'A', 'ext': 'B', 'pd': 85, 'pe': 70, 'stats': (a, b)}]
    S = PJ.stats_avancees(M, 2026)
    po = ((40 + 30 + 0.44 * 20 - 10 + 12) + (40 + 30 + 0.44 * 20 - 8 + 14)) / 2
    A = S['E:A']
    assert A['rythme'] == round(po, 1) and A['off'] == round(8500 / po, 1) and A['def'] == round(7000 / po, 1)
    assert A['efg'] == round(100 * (30 + 5) / 70, 1) and A['orb'] == round(100 * 10 / 40, 1) and A['ftr'] == round(100 * 15 / 70, 1)
    assert A['efg_c'] == S['E:B']['efg'] and A['rangs']['net'] == 1 and S['E:B']['rangs']['def'] == 2
    assert 'tendance' not in A                                   # pas de tendance avant 10 matchs
    assert PJ.stats_avancees(M, 2025) == {}


def test_saison_dans_previsions():
    src = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    assert 'def saison_872' in src and "'projection': P872.get('projection')" in src and "equipes[k]['av'] = v" in src
    import previsions as PV
    doc = {'matchs': [{'id': 'x', 'statut': 'a_venir', 'debut': '2026-12-12T18:00Z', 'p_dom': 60.0, 'score_dom': 80, 'score_ext': 75,
                       'joueurs': {}, 'enjeu_proj': {'dom': {'gagne': [80.0], 'perd': [60.0]}}}]}
    L = PV.version_libre(doc, [], '2026-12-11T10:00Z')
    assert 'enjeu_proj' not in L['matchs'][0]                    # verrouillé : ni %, ni enjeu (on en déduirait le %)
    C = PV.version_compte(doc, [], '2026-12-11T10:00Z')
    assert C['matchs'][0]['enjeu_proj'] and C['matchs'][0]['p_dom'] == 60.0
    O = PV.version_libre(doc, ['x'], '2026-12-11T10:00Z')
    assert O['matchs'][0]['enjeu_proj']                          # match offert : tout


# ------------------------------------------------------------------------------------------------ pages Google
def libre872():
    L = json.loads(json.dumps(T.LIBRE))
    eq = lambda v, d, z, pl: {'v': v, 'd': d, 'v_att': v + 10.5, 'v_bas': v + 8, 'v_haut': v + 13, 'premier': pl[0], 'zones': z,  # noqa: E731
                              'places': pl, 'rang_moy': 1 + sum(i * p for i, p in enumerate(pl)) / 100}
    L['projection'] = {'E': [{'phase': 'RS', 'groupe': 'Regular Season', 'lignes': [1, 2], 'n_restants': 3,
                              'zones_fr': ['Quarts de finale', 'Play-in', 'Éliminé'], 'zones_en': ['Playoffs', 'Play-in', 'Out'],
                              'equipes': {'MAD': eq(3, 1, [80.0, 15.0, 5.0], [80.0, 15.0, 5.0]),
                                          'PRS': eq(2, 1, [15.0, 70.0, 15.0], [15.0, 70.0, 15.0]),
                                          'ASV': eq(0, 3, [5.0, 15.0, 80.0], [5.0, 15.0, 80.0])}}]}
    L['force'] = {f'E:{c}': {'force': f, 'att': 112.0, 'def': 108.5, 'rang': r} for r, (c, f) in enumerate((('MAD', 71.2), ('PRS', 52.3), ('ASV', 30.1), ('ZZZ', 20.0)), 1)}
    av = lambda n: {'n': 4, 'rythme': 71.5, 'off': 115.2 - n, 'def': 108.1 + n, 'net': 7.1 - 2 * n, 'efg': 55.0, 'tov': 14.2, 'orb': 30.1, 'ftr': 21.0,  # noqa: E731
                    'efg_c': 51.0, 'tov_c': 15.0, 'orb_c': 28.0, 'ftr_c': 19.0, 'tendance': 4.2 - n,
                    'rangs': {k: n + 1 for k in PJ.CLES_AV}}
    L['equipes'] = {'E:MAD': {'av': av(0)}, 'E:PRS': {'av': av(1)}, 'E:ASV': {'av': av(2)}, 'E:ZZZ': {'av': av(3)}}
    return L


def generer(tmp_path, libre):
    return P.generer(T.brut(tmp_path), None, libre, dt.date(2026, 12, 11))


def texte(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


NOUVELLES = ['basket/euroleague/projection.html', 'basket/euroleague/classement-algo.html', 'basket/euroleague/stats-avancees.html']


def test_pages_saison(tmp_path):
    G = generer(tmp_path, libre872())
    for k in NOUVELLES:
        assert k in G and 'en/' + k in G, k
        assert 'basket/eurocup/' + k.split('/', 2)[2] not in G   # pas de données EuroCup : pas de page
    pr = texte(G[NOUVELLES[0]])
    assert 'Projection EuroLeague 2026-27' in pr and '20 000 fois' in pr and 'Real Madrid' in pr
    assert '80 %' in pr and 'Chances de finir à chaque place' in pr and 'Quarts' in pr
    assert 'calculée le 11 décembre 2026' in pr
    ca = texte(G[NOUVELLES[1]])
    assert "Classement EuroLeague de l'algorithme 2026-27" in ca and '71 %' in ca and 'power ranking' in G[NOUVELLES[1]].lower()
    assert 'ZZZ' not in ca                                       # un club absent de la saison n'apparaît pas
    sa = texte(G[NOUVELLES[2]])
    assert 'quatre facteurs' in sa.lower() and '115,2' in sa and 'eFG%' in sa
    en = texte(G['en/' + NOUVELLES[0]])
    assert 'EuroLeague 2026-27 projections' in en and '20,000 times' in en and '80%' in en
    assert 'power rankings' in texte(G['en/' + NOUVELLES[1]]).lower() and 'advanced stats' in texte(G['en/' + NOUVELLES[2]]).lower()
    plan = G['sitemap-basket.xml']
    for k in NOUVELLES:
        chemin = '/' + k[:-5]
        assert f'https://gamesetalgo.com{chemin}<' in plan and f'https://gamesetalgo.com/en{chemin}<' in plan


def test_pages_saison_liens_et_equipe(tmp_path):
    G = generer(tmp_path, libre872())
    eq = next(k for k in G if k.startswith('basket/equipe/euroleague-real-madrid'))
    t = texte(G[eq])
    assert 'Projection et statistiques avancées' in t and '13,5' in t and '1er' in t and '115,2' in t
    assert '/basket/euroleague/projection' in G[eq]
    comp = G['basket/euroleague.html']
    assert "La saison vue par l'algo" in html.unescape(comp) and '/basket/euroleague/classement-algo' in comp
    assert 'Projection et statistiques' not in texte(G[next(k for k in G if k.startswith('basket/equipe/eurocup-'))])


def test_pages_saison_mots_interdits_et_fuites(tmp_path):
    G = generer(tmp_path, libre872())
    for k, p in G.items():
        if not any(x in k for x in ('projection', 'classement-algo', 'stats-avancees', 'equipe/', 'euroleague.html')):
            continue
        t = texte(re.sub(r'<footer>.*?</footer>|<script.*?</script>', '', p, flags=re.S))   # pied de page (jeu responsable), données structurées
        for motif in T.INTERDITS + (r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b'):
            assert not re.search(motif, t), (k, motif)
        for f in ('61.7', '61,7', '73.4', '73,4'):              # jamais le % d'un match à venir
            assert f not in p, (k, f)


def test_sans_donnees_pas_de_page(tmp_path):
    G = generer(tmp_path, T.LIBRE)
    assert not any(('projection' in k or 'classement-algo' in k or 'stats-avancees' in k) for k in G)
    assert "La saison vue par l'algo" not in html.unescape(G['basket/euroleague.html'])


def test_pc():
    assert [P.pc(v) for v in (0, 0.4, 37.6, 99.6, 100)] == ['0 %', '&lt;1 %', '38 %', '&gt;99 %', '100 %']
    assert P.pc(37.6, 'en') == '38%'


# ------------------------------------------------------------------------------------------------ appli, worker
def test_appli_basket():
    B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    for x in ('function vueProjection', 'function vueForce', 'function vueAvancees', 'function phraseEnjeu872', 'function tuilesClub872',
              'data-vcl', 'E.vcl = b.dataset.vcl', '${tuilesClub872(comp, code)}${prochain}', 'phraseEnjeu872(m).forEach',
              'href="/basket/euroleague/projection"'):
        assert x in B, x


def test_worker_route():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    regle = re.compile(re.search(r'export const PAGES_BASKET = /(.+?)/;', w).group(1).replace('\\/', '/'))
    for c in ('euroleague', 'eurocup'):
        for p in P.PAGES_SAISON:
            assert regle.match(f'/basket/{c}/{p}') and regle.match(f'/en/basket/{c}/{p}')
    assert not regle.match('/basket/euroleague/projection.html')


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '872']
    assert e and e[-1]['statut'] in ('site', 'outil')
    for mot in ('cote', 'marché', 'pinnacle', 'value'):
        assert mot not in e[-1]['quoi'].lower()


def test_numpy_seulement():
    src = (R / 'basket' / 'projection.py').read_text(encoding='utf-8')
    assert 'import numpy as np' in src and 'sklearn' not in src and 'yaml' not in src
    assert np.__name__ == 'numpy'
