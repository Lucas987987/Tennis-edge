"""874 (11/12/2026, Lucas : « fais 1-2-3-4 ») : classement de l'algo et statistiques avancées NBA, meilleurs joueurs par
statistique (Europe et NBA, pages Google et appli), clés du match (pages Google des matchs à venir et appli), post X de
la projection (administrateur), projection de la veille gardée au suivi. Sans réseau."""
import datetime as dt
import html
import importlib.util
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'scripts'))
import projection as PJ  # noqa: E402
import pages_basket as P  # noqa: E402


def _charger(nom, fichier):
    s = importlib.util.spec_from_file_location(nom, R / 'tests' / fichier)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


T766 = _charger('t766b', 'test_basket_pages_766.py')
T806 = _charger('t806b', 'test_basket_nba_pages_806.py')
T872 = _charger('t872b', 'test_saison_basket_872.py')
B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
AUJ = dt.date(2026, 12, 11)


def texte(h):
    h = re.sub(r'<footer>.*?</footer>|<script.*?</script>|<style>.*?</style>', ' ', h, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


# ------------------------------------------------------------------------------------------------ projection.py
def test_stats_avancees_nba():
    def j(fgm, fga, tpm, ftm, oreb, dreb, to, mn=48):
        return [0, 'x', 1, mn, 0, fgm, fga, tpm, 0, ftm, 0, oreb, dreb, 0, 0, 0, 0, to, 0, 0]
    M = [{'saison': 2026, 'exploitable': True, 'type': 'reguliere', 'dom': 'BOS', 'ext': 'NY', 'pd': 110, 'pe': 100, 'poss': 100.0,
          'minutes_equipe': 240.0, 'joueurs': {'BOS': [j(40, 85, 12, 18, 10, 35, 12)] * 5, 'NY': [j(38, 88, 10, 14, 9, 33, 14)] * 5}},
         {'saison': 2026, 'exploitable': True, 'type': 'play_in', 'dom': 'BOS', 'ext': 'NY', 'pd': 1, 'pe': 0, 'poss': 1.0, 'joueurs': {}},
         {'saison': 2025, 'exploitable': True, 'type': 'reguliere', 'dom': 'BOS', 'ext': 'NY', 'pd': 1, 'pe': 0, 'poss': 1.0, 'joueurs': {}}]
    S = PJ.stats_avancees_nba(M, 2026)
    b = S['N:BOS']
    assert b['n'] == 1 and b['rythme'] == 100.0 and b['off'] == 110.0 and b['def'] == 100.0
    assert b['efg'] == round(100 * (200 + 30) / 425, 1) and b['tov'] == 60.0 and b['rangs']['net'] == 1


def test_memoriser_la_veille():
    pr = {'E': [{'equipes': {'A': {'zones': [60.0, 30.0, 10.0]}}}]}
    S = {}
    assert PJ.memoriser(S, pr, '2026-12-10') == {}
    pr['E'][0]['equipes']['A']['zones'][0] = 70.0
    assert PJ.memoriser(S, pr, '2026-12-10') == {}                      # même jour : la veille ne bouge pas
    assert PJ.memoriser(S, {'E': [{'equipes': {'A': {'zones': [80.0]}}}]}, '2026-12-11') == {'E:A': 70.0}
    assert S['_projection']['actuel'] == {'E:A': 80.0} and S['_projection']['jour'] == '2026-12-11'
    src = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    assert "doc['projection_veille'] = PJ.memoriser(suivi" in src
    assert "doc['projection_veille'] = PJ.memoriser(suivi" in (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')


def test_force_nba(monkeypatch):
    import previsions_nba as PN
    import modele_nba as V
    vus = []

    def prevoir(et, m):
        vus.append(m)
        return {'p_dom': 60.0 if m['dom'] == 'BOS' else 50.0, 'score_dom': 110.0, 'score_ext': 105.0}
    monkeypatch.setattr(V, 'prevoir', prevoir)
    et = {'jour_pente': '2026-12-10'}
    F = PN.force_nba(et, 2026, dt.datetime(2026, 12, 11, 9, tzinfo=dt.timezone.utc))
    assert len(vus) == 30 * 29 and all(m['neutre'] is True for m in vus) and et['jour_pente'] == '2026-12-10'
    assert F['N:BOS']['rang'] == 1 and F['N:BOS']['force'] == 60.0 and F['N:BOS']['att'] == 110.0 and F['N:BOS']['unite'] == 'match'
    assert PN.force_nba(et, None, dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc)) == {}
    src = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    i = src.index('def main(')
    assert "doc['force'] = force_nba(rejeux['vivant'][1]" in src[i:] and "doc['equipes'][k]['av'] = v" in src[i:]


# ------------------------------------------------------------------------------------------------ meilleurs
def jeu_essai():
    ms = [{'id': i, 'comp': 'E'} for i in range(4)]
    def j(pid, nom, eq, vals):
        return {'pid': pid, 'nom': nom, 'equipe': ('E', eq), 'slug': pid,
                'lignes': [(ms[i], eq, {'min': 20 if v is not None else 0, 'pts': v or 0, 't3r': 1, 't3t': 2}) for i, v in enumerate(vals)]}
    return {'a': j('a', 'UN, JOUEUR', 'X', [10, 20, 30, 40]), 'b': j('b', 'DEUX, JOUEUR', 'X', [50, None, None, None]),
            'c': j('c', 'TROIS, JOUEUR', 'X', [20, 20, None, None]), 'd': j('d', 'QUATRE, AUTRE', 'Y', [5, 5, 5, 5])}


def test_meilleurs_regle():
    L = P.meilleurs(jeu_essai(), lambda j: True, 'pts')
    assert [x[0]['pid'] for x in L] == ['a', 'c', 'd']               # b : 1 match sur 4, sous la moitié
    assert L[0][1] == 4 and L[0][2] == 25.0 and L[1][2] == 20.0 and L[0][4] == 50.0
    assert '%' not in P.table_meilleurs(L, 't3r', lambda j: j['nom'], lambda j: 'X')
    assert P.nom_joueur_txt('DE COLO, NANDO') == 'Nando De Colo' and P.nom_joueur_txt('LeBron James') == 'LeBron James'


def test_pages_meilleurs_europe(tmp_path):
    G = P.generer(T766.brut(tmp_path), None, T766.LIBRE, AUJ)
    assert 'basket/euroleague/meilleurs-joueurs.html' in G and 'en/basket/euroleague/meilleurs-joueurs.html' in G
    t = texte(G['basket/euroleague/meilleurs-joueurs.html'])
    assert 'Meilleurs joueurs EuroLeague 2026-27' in t and 'Meilleurs marqueurs' in t
    plan = G['sitemap-basket.xml']
    assert 'https://gamesetalgo.com/basket/euroleague/meilleurs-joueurs<' in plan
    for k, p in G.items():
        if 'meilleurs' in k:
            for motif in T766.INTERDITS + (r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b'):
                assert not re.search(motif, texte(p)), (k, motif)
    assert [x[0] for x in P.MEILLEURS] == ['marqueurs', 'rebondeurs', 'passeurs', 'intercepteurs', 'contreurs', 'tireurs-a-3-points', 'evaluation']


# ------------------------------------------------------------------------------------------------ clés du match
def av(r, **k):
    x = {c: 50.0 for c in PJ.CLES_AV}
    x['n'] = 10
    x.update(k)
    x['rangs'] = {c: r.get(c, 10) for c in PJ.CLES_AV}
    return x


def test_phrases_cles():
    a = av({'off': 1, 'rythme': 1, 'orb': 2, 'efg': 1}, tendance=6.0)
    b = av({'def': 20, 'rythme': 20, 'orb_c': 20, 'efg_c': 19})
    P_ = P.phrases_cles(a, b, 'Alpha', 'Beta', 20)
    assert len(P_) == 4
    t = ' '.join(P_)
    assert "Alpha a la 1re attaque, Beta la 20e défense" in t and 'Opposition de styles : Alpha joue vite' in t
    choc = P.phrases_cles(av({'off': 2}), av({'def': 1}), 'A', 'B', 20)
    assert choc == ['Le choc : la 2e attaque (A) contre la 1re défense (B).']
    assert P.phrases_cles(av({}), av({}), 'A', 'B', 20) == []
    en = P.phrases_cles(av({'off': 1}), av({'def': 20}), 'A', 'B', 20, 'en')
    assert en == ['A has the 1st-ranked offence, B the 20th-ranked defence: edge A on paper.']


def test_cles_sur_la_page_a_venir(tmp_path):
    L = T872.libre872()
    G = P.generer(T766.brut(tmp_path), None, L, AUJ)
    t = texte(G['basket/match/e2026-5.html'])                         # Real Madrid – ASVEL, à venir
    assert 'Les clés du match' in t and 'Pertes provoquées' in t and 'le petit nombre est le rang sur 4' in t
    assert 'Keys to the match' in texte(G['en/basket/match/e2026-5.html'])
    assert 'Les clés du match' not in texte(G['basket/match/e2026-4.html'])   # match joué : la page ne change plus
    for f in ('61.7', '61,7'):
        assert f not in G['basket/match/e2026-5.html']
    assert not re.search(r'\d\s?%', texte(G['basket/match/e2026-5.html']).replace('eFG%', ''))   # aucun % sur un match à venir


# ------------------------------------------------------------------------------------------------ NBA
def force_essai():
    import pages_nba as N
    codes = sorted(N.FRANCHISES)
    F = {f'N:{c}': {'force': 80.0 - i, 'att': 115.0, 'def': 108.0, 'rang': i + 1, 'unite': 'match'} for i, c in enumerate(codes)}
    A = {f'N:{c}': av({k: (i % 30) + 1 for k in PJ.CLES_AV}, rythme=99.1, off=114.2 - i / 10, net=3.0 - i / 10, tendance=1.0) for i, c in enumerate(codes)}
    return F, A


def test_pages_nba_874(tmp_path):
    import pages_nba as N
    F, A = force_essai()
    G = N.generer(T806.brut(tmp_path), T806.A_VENIR, T806.MAINTENANT, force=F, av=A)
    for k in ('nba/classement-algo.html', 'nba/stats-avancees.html', 'en/nba/classement-algo.html', 'en/nba/stats-avancees.html'):
        assert k in G, k
    t = texte(G['nba/classement-algo.html'])
    assert "Classement NBA de l'algorithme 2026-27" in t and 'Knicks' in t and re.search(r'\d+\s%', t) and 'en rodage' in t
    assert 'power rankings' in texte(G['en/nba/classement-algo.html']).lower()
    assert 'quatre facteurs' in texte(G['nba/stats-avancees.html']).lower() and 'par 48 minutes' in texte(G['nba/stats-avancees.html'])
    venir = [k for k in G if k.startswith('nba/match/') and 'Les clés du match' in G[k]]
    assert venir and all(k in T806.VENIR for k in venir)
    assert '/nba/classement-algo' in G['nba/equipes.html'] and '/nba/meilleurs-joueurs' in G['nba/equipes.html']
    plan = G['sitemap-nba.xml']
    assert 'https://gamesetalgo.com/nba/classement-algo<' in plan and 'https://gamesetalgo.com/en/nba/stats-avancees<' in plan
    for k, p in G.items():
        if any(x in k for x in ('classement-algo', 'stats-avancees', 'meilleurs', 'match/')):
            for motif in T806.INTERDITS + (r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b'):
                assert not re.search(motif, texte(p)), (k, motif)
    G0 = N.generer(T806.brut(tmp_path / 'b'), T806.A_VENIR, T806.MAINTENANT)
    assert 'nba/classement-algo.html' not in G0 and '/nba/classement-algo' not in G0['nba/equipes.html']


def test_meilleurs_nba_sans_evaluation():
    import pages_nba as N
    assert 'evaluation' not in [x[0] for x in N.MEILLEURS_NBA] and len(N.MEILLEURS_NBA) == 6
    src = (R / 'basket' / 'nba' / 'pages_nba.py').read_text(encoding='utf-8')
    assert "force_ = libre.get('force')" in src and 'force=force_, av=av_' in src


# ------------------------------------------------------------------------------------------------ appli, worker
def test_appli():
    for x in ('function carteCles874', 'function phrasesCles874', "${carteCles874(m)}${m.comp !== 'N' ? carteFaceAFace(m) : ''}", 'function vueMeilleurs', "['lead', tx('🏅 Meilleurs joueurs'",
              "E.vcl === 'lead' ? vueMeilleurs(E.cl)", 'D.force = Object.assign({}, D.force || {}, NBA.force || {})',
              'D.projection_veille = Object.assign', 'function pxProjection', 'function pxBoutonsProj', "data-px=\"proj\"",
              "if (PX.mode === 'proj') return pxProjection("):
        assert x in B, x
    i = B.index('function pxProjection')
    bloc = B[i:B.index('function pxTexte', i)]
    for mot in ('cote', 'pari', 'marché', 'pinnacle', 'value', 'conseil', 'mise', 'bookmaker'):
        assert not re.search(r'(?<![\wÀ-ÿ])' + mot + r'(?![\wÀ-ÿ])', bloc, re.I), mot


def test_worker():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    rb = re.compile(re.search(r'export const PAGES_BASKET = /(.+?)/;', w).group(1).replace('\\/', '/'))
    rn = re.compile(re.search(r'export const PAGES_NBA = /(.+?)/;', w).group(1).replace('\\/', '/'))
    for c in ('euroleague', 'eurocup'):
        for x in P.MEILLEURS:
            assert rb.match(f'/basket/{c}/meilleurs-{x[0]}') and rb.match(f'/en/basket/{c}/meilleurs-joueurs')
    for p in ('classement-algo', 'stats-avancees', 'meilleurs-joueurs', 'meilleurs-tireurs-a-3-points'):
        assert rn.match(f'/nba/{p}') and rn.match(f'/en/nba/{p}')
    assert not rb.match('/basket/euroleague/meilleurs-') and not rn.match('/nba/meilleurs-x/y')


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '874']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value'):
        assert mot not in e[-1]['quoi'].lower()
