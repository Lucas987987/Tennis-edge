"""775 (Lucas : « On va travailler sur le référencement du basket ») : /basket lisible sans script (titre, description,
adresse officielle, langues, données structurées, texte de présentation remplacé par l'appli), pages Google du basket
(titres, fil d'Ariane, pages des compétitions, matchs du jour, liens internes, date de mise à jour exacte), IndexNow
(un seul envoi, plafonné, jamais bloquant), lien depuis les pages du tennis. Sans réseau."""
import datetime as dt
import html
import importlib.util
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'scripts'))
import pages_basket as P  # noqa: E402
import indexnow as IN  # noqa: E402

_s = importlib.util.spec_from_file_location('t766', R / 'tests' / 'test_basket_pages_766.py')
T = importlib.util.module_from_spec(_s)
_s.loader.exec_module(T)                                         # le jeu d'essai du 766 (brut, version libre, suivi)

SITE = 'https://gamesetalgo.com'
B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
TETE = B[:B.index('</head>')]
FUITES = ('61.7', '61,7', '73.4', '73,4', '58.3', '58,3', '137', '129', '141', '133', '43.9', '43,9')


def lds(page):
    return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, flags=re.S)]


def brut_texte(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


# ------------------------------------------------------------------------------------------------ /basket
def test_basket_balises_de_tete():
    t = re.search(r'<title>([^<]+)</title>', TETE).group(1)
    d = html.unescape(re.search(r'<meta name="description" content="([^"]+)">', TETE).group(1))
    assert t == 'Pronostics NBA, EuroLeague et EuroCup par algorithme · Game Set Algo' and len(t) <= 70      # 1124
    for mot in ('ronostics', 'EuroLeague', 'EuroCup', 'algorithme'):
        assert mot in t and mot in d, mot
    assert 110 <= len(d) <= 160
    assert TETE.count('<link rel="canonical"') == 1 and f'<link rel="canonical" href="{SITE}/basket">' in TETE
    # 1112 (22/12/2026) : COMPORTEMENT VOULU CHANGÉ — l'anglais a son adresse propre (/en/basket), plus de ?lang=
    for lg, adr in (('fr', '/basket'), ('en', '/en/basket'), ('x-default', '/basket')):
        assert f'<link rel="alternate" hreflang="{lg}" href="{SITE}{adr}">' in TETE
    for b in (f'<meta property="og:url" content="{SITE}/basket">', '<meta property="og:type" content="website">',
              '<meta property="og:site_name" content="Game Set Algo">', f'<meta property="og:image" content="{SITE}/partage.png">',
              '<meta property="og:title" content="', '<meta property="og:description" content="',
              '<meta name="twitter:card" content="summary_large_image">', '<meta name="twitter:title" content="'):
        assert b in TETE, b
    assert 'noindex' not in B
    # anglais : titre et description posés par le script de langue, comme avant
    assert "document.title='NBA, EuroLeague and EuroCup predictions by algorithm · Game Set Algo'" in TETE


def test_basket_donnees_structurees_sans_rien_inventer():
    (g,) = lds(TETE)
    assert g['@context'] == 'https://schema.org'
    par = {x['@type']: x for x in g['@graph']}
    assert set(par) == {'WebPage', 'FAQPage', 'BreadcrumbList'}
    assert par['WebPage']['url'] == SITE + '/basket'
    fil = par['BreadcrumbList']['itemListElement']
    assert [x['position'] for x in fil] == [1, 2] and fil[0]['item'] == SITE + '/' and fil[1]['item'] == SITE + '/basket'
    brut = json.dumps(g, ensure_ascii=False)
    for interdit in ('aggregateRating', 'ratingValue', 'Review', 'review', 'offers', 'price'):   # ni avis ni note ni prix inventés
        assert interdit not in brut, interdit
    # la FAQ des données structurées est mot pour mot celle qu'on lit dans la page
    seo = B[B.index('<div id="seo">'):B.index('</div></div>', B.index('<div id="seo">'))]
    visibles = dict(zip([brut_texte(x) for x in re.findall(r'<h3>(.*?)</h3>', seo)], [brut_texte(x) for x in re.findall(r'</h3><p>(.*?)</p>', seo)]))
    assert len(par['FAQPage']['mainEntity']) == len(visibles) >= 4
    for q in par['FAQPage']['mainEntity']:
        assert q['@type'] == 'Question' and visibles[q['name']] == q['acceptedAnswer']['text']


def test_basket_texte_lisible_sans_script():
    corps = B[B.index('<body>'):B.index('<script>', B.index('<body>'))]
    assert corps.count('<h1>') == 1 and '<h1>Pronostics basket NBA, EuroLeague et EuroCup par algorithme</h1>' in corps
    seo = brut_texte(corps[corps.index('<div id="seo">'):corps.index('<p class="pied-jeu">')])
    for mot in ('pronostic basket', 'EuroLeague', 'EuroCup', '65,7 %', '65,8 %', 'environ 62 %', 'jugée une seule fois sur 2021-2026',
                'possession', 'accès Plus', 'Deux matchs sont offerts', 'erreurs comprises'):
        assert mot in seo, mot
    for lien in ('/basket/matchs', '/basket/equipes', '/basket/joueurs', '/basket/euroleague', '/basket/eurocup', '/'):
        assert f'<a href="{lien}">' in corps, lien
    # les chiffres de fiabilité sont ceux de l'étude jugée une fois (basket/fiabilite_basket.json)
    F = json.loads((R / 'basket' / 'fiabilite_basket.json').read_text(encoding='utf-8'))['equipes']
    assert (F['E']['vainqueurs_pct'], F['U']['vainqueurs_pct']) == (65.7, 65.8)
    # mots interdits : nulle part dans le texte de présentation ni dans l'en-tête
    tete = brut_texte(re.sub(r'<style>.*?</style>|<script>.*?</script>', ' ', TETE, flags=re.S)) + ' ' + ' '.join(re.findall(r'content="([^"]*)"', TETE))
    ld = json.dumps(lds(TETE), ensure_ascii=False)
    for motif in T.INTERDITS + (r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b'):
        for quoi in (seo, tete, re.sub(r'https?://\S+', ' ', ld)):
            assert not re.search(motif, quoi), (motif, re.search(motif, quoi).group(0))


def test_basket_l_appli_remplace_le_texte():
    """Le texte de présentation vit DANS #vue : rend() réécrit #vue dès que les données arrivent — plus aucune trace,
    l'appli s'affiche comme avant. En anglais il est masqué (« Loading… » seul) ; sans script, « Chargement… » est masqué."""
    vue = B[B.index('<div id="vue">'):B.index('<p class="pied-jeu">')]
    assert vue.startswith('<div id="vue"><p class="vide">Chargement…</p>') and '<div id="seo">' in vue
    assert vue.rstrip().endswith('</div></div>') and vue.count('<div') == vue.count('</div>') == 2
    assert "$('#vue').innerHTML = fin(" in B and "$('#vue .vide').textContent = 'Loading…';" in B
    assert 'html[lang="en"] #seo{display:none}' in B and 'html:not(.js) #vue>.vide{display:none}' in B
    assert "document.documentElement.className+=' js'" in TETE
    assert B.count('id="seo"') == 1 and 'getElementById(\'seo\')' not in B
    # rien d'autre ne change dans la page : la barre du bas et la mention jeu responsable sont celles d'avant
    assert B.count('<nav class="nav-bas"') == 1 and 'Pour être aidé, appelez le 09 74 75 13 13 (appel non surtaxé).</p>' in B


# ------------------------------------------------------------------------------------------------ pages Google
def test_titres_et_h1(tmp_path):
    G = T.pages(tmp_path)

    def t_h1(c):
        p = html.unescape(G[c])
        return re.search(r'<title>([^<]+)</title>', p).group(1), re.search(r'<h1>(.*?)</h1>', p).group(1)
    t, h = t_h1('basket/match/e2026-5.html')                       # à venir
    assert t == h == 'Real Madrid – ASVEL : pronostic EuroLeague du 11 décembre 2026'
    t, h = t_h1('basket/match/e2026-4.html')                       # joué, % publié avant le match
    assert t == "Paris Basketball – Real Madrid (99-90) : résultat et pronostic de l'algo · EuroLeague"
    assert h == "Paris Basketball – Real Madrid : résultat et pronostic de l'algo"
    t, h = t_h1('basket/match/e2026-1.html')                       # joué avant le lancement : pas de « pronostic » sans % publié
    assert t == 'Real Madrid – Paris Basketball (91-80) : résultat et statistiques · EuroLeague' and 'pronostic de' not in h
    t, h = t_h1('basket/equipe/euroleague-real-madrid.html')
    assert t == h == 'Real Madrid : pronostics et résultats EuroLeague 2026-27'
    t, h = t_h1('basket/joueur/nando-de-colo.html')
    assert t.startswith('Nando De Colo : statistiques EuroLeague 2026-27') and h == 'Nando De Colo : statistiques EuroLeague 2026-27'
    assert t_h1('basket/euroleague.html')[1] == 'Pronostics EuroLeague 2026-27 : matchs, classement et résultats'
    assert t_h1('basket/eurocup.html')[0] == 'Pronostics EuroCup 2026-27 : matchs, classement et résultats · basket'
    assert t_h1('basket/matchs.html')[0] == 'Pronostics basket : matchs et résultats EuroLeague et EuroCup 2026-27'
    titres = [re.search(r'<title>([^<]+)</title>', p).group(1) for c, p in G.items() if c.endswith('.html')]
    assert len(titres) == len(set(titres))                        # aucun titre en double
    assert all('<meta property="og:type" content="' in p for c, p in G.items() if c.endswith('.html'))


def test_fil_d_ariane(tmp_path):
    G = T.pages(tmp_path)
    for c, p in G.items():
        if not c.endswith('.html'):
            continue
        fils = [x for x in lds(p) if x['@type'] == 'BreadcrumbList']
        assert len(fils) == 1, c
        el = fils[0]['itemListElement']
        assert [x['position'] for x in el] == list(range(1, len(el) + 1)) and len(el) >= 3
        if c.startswith('en/'):                                   # 777 : en anglais, l'accueil et l'appli en anglais
            assert el[0]['item'] == SITE + '/?lang=en' and el[1] == {'@type': 'ListItem', 'position': 2, 'name': 'Basketball', 'item': SITE + '/basket?lang=en'}
            assert '<nav class="fil" aria-label="Breadcrumb">' in p and p.index('<nav class="fil"') < p.index('<h1>')
        else:
            assert el[0]['item'] == SITE + '/' and el[1] == {'@type': 'ListItem', 'position': 2, 'name': 'Basket', 'item': SITE + '/basket'}
            assert '<nav class="fil" aria-label="Fil d\'Ariane">' in p and p.index('<nav class="fil"') < p.index('<h1>')
        assert el[-1]['item'] == SITE + '/' + c[:-5]               # la dernière étape est la page elle-même
        for x in el[2:-1]:                                        # les étapes du milieu existent
            assert x['item'][len(SITE) + 1:] + '.html' in G, (c, x['item'])
    el = [x for x in lds(G['basket/match/e2026-5.html']) if x['@type'] == 'BreadcrumbList'][0]['itemListElement']
    assert [x['name'] for x in el] == ['Game Set Algo', 'Basket', 'EuroLeague', 'Real Madrid – ASVEL']
    el = [x for x in lds(G['basket/joueur/nando-de-colo.html']) if x['@type'] == 'BreadcrumbList'][0]['itemListElement']
    assert el[2]['item'].startswith(SITE + '/basket/equipe/euroleague-')


def test_liens_internes(tmp_path):
    G = T.pages(tmp_path)

    def liens(c):
        return set(re.findall(r'<a [^>]*href="([^"]+)"', G[c]))
    for c in G:
        if c.endswith('.html') and c.startswith('en/'):           # 777 : en anglais, les mêmes liens dans la langue
            assert {'/basket?lang=en', '/en/basket/matchs', '/en/basket/equipes', '/en/basket/joueurs', '/en/basket/euroleague',
                    '/en/basket/eurocup', '/?lang=en'} <= liens(c), c
        elif c.endswith('.html'):                                 # chaque page : /basket, les index, les deux compétitions
            assert {'/basket', '/basket/matchs', '/basket/equipes', '/basket/joueurs', '/basket/euroleague', '/basket/eurocup', '/'} <= liens(c), c
    v = liens('basket/match/e2026-5.html')                        # à venir : ses équipes, leurs joueurs, sa compétition
    assert {'/basket/equipe/euroleague-real-madrid', '/basket/equipe/euroleague-ldlc-asvel-villeurbanne', '/basket/joueur/nando-de-colo'} <= v
    j = liens('basket/match/e2026-4.html')                        # joué : ses équipes, ses joueurs
    assert {'/basket/equipe/euroleague-paris-basketball', '/basket/equipe/euroleague-real-madrid', '/basket/joueur/nando-de-colo',
            '/basket/joueur/wade-baldwin-iv'} <= j
    assert '/basket/match/e2026-5' in liens('basket/equipe/euroleague-real-madrid.html')
    # un joueur : son équipe et le prochain match de son équipe
    lj = liens('basket/joueur/wade-baldwin-iv.html')               # son dernier match : avec le Real Madrid
    assert '/basket/equipe/euroleague-real-madrid' in lj and '/basket/match/e2026-5' in lj
    assert 'Prochain match : <a href="/basket/match/e2026-5">Real Madrid – ASVEL</a>' in html.unescape(G['basket/joueur/wade-baldwin-iv.html'])
    assert 'Prochain match' not in G['basket/joueur/nando-de-colo.html']      # Paris n'a pas de match à venir dans le jeu d'essai
    h = liens('basket/euroleague.html')                           # la compétition : ses matchs à venir, ses équipes, ses résultats
    assert {'/basket/match/e2026-5', '/basket/match/e2026-4', '/basket/equipe/euroleague-real-madrid', '/basket/eurocup'} <= h
    assert '/basket/match/u2026-4' not in h and '/basket/match/u2026-4' in liens('basket/eurocup.html')


def test_matchs_du_jour_en_tete_de_l_index(tmp_path):
    G = P.generer(T.brut(tmp_path), T.SUIVI, T.LIBRE, dt.date(2026, 12, 11))     # le jour de Real Madrid – ASVEL (à venir)
    p = html.unescape(G['basket/matchs.html'])
    assert '<h2>Les matchs du jour</h2>' in p and p.index('Les matchs du jour') < p.index('<h2>À venir</h2>') < p.index('résultats</h2>')
    bloc = p[p.index('Les matchs du jour'):p.index('<h2>À venir</h2>')]
    assert '/basket/match/e2026-5' in bloc and '/basket/match/u2026-4' not in bloc and 'href="/basket"' in bloc
    assert "<h2>Aujourd'hui en EuroLeague</h2>" in html.unescape(G['basket/euroleague.html'])
    # un jour sans match : pas de bloc vide
    assert 'Les matchs du jour' not in T.pages(tmp_path / 'b')['basket/matchs.html']


def test_rien_d_un_match_a_venir_nulle_part(tmp_path):
    """La règle absolue : ni %, ni favori, ni score attendu d'un match à venir — pages des compétitions, index, équipes,
    joueurs compris (le jeu d'essai porte 61,7 %, 137-129, 73,4 %… dans la version libre et le suivi)."""
    for jour in (T.AUJ, dt.date(2026, 12, 11)):
        G = P.generer(T.brut(tmp_path / jour.isoformat()), T.SUIVI, T.LIBRE, jour)
        for c, p in G.items():
            sans_style = re.sub(r'<style>.*?</style>', '', p, flags=re.S)
            joue = re.fullmatch(r'basket/match/e2026-[1-4]\.html|basket/match/u2026-[1-3]\.html', c)
            if c.startswith(('basket/match/', 'basket/euro', 'basket/matchs', 'basket/equipes')) and not joue:
                assert not re.search(r'\d\s*(?:%|&#37;|&percnt;|pour cent)', sans_style), c
            if not joue:
                for v in FUITES:
                    assert v not in sans_style, (c, v)
            if not c.startswith('basket/match/') or not joue:
                assert not re.search(r'(?i)score attendu de|favori|gagnant à|donnait ', T.texte(p).replace(P.APPEL, '')), c
            if c.endswith('.html'):
                t = re.sub(r'(?i)cote juste|fair odds', '', T.texte(p).replace(P.MENTION_JEU, ''))  # 845 : seule la cote juste de l'algo (« cote juste », « fair odds ») est permise
                for motif in T.INTERDITS:
                    assert not re.search(motif, t), (c, motif)
    assert not {'p_dom', 'score_dom', 'score_ext', 'joueurs'} & set(P.CHAMPS_VENIR)


# ------------------------------------------------------------------------------------------------ plan du site, IndexNow
def dates(coffre):
    s = coffre.o['site/algo/sitemap-basket.xml'].decode('utf-8')
    return dict(re.findall(r'<loc>https://gamesetalgo\.com/([^<]+)</loc><lastmod>([^<]+)</lastmod>', s))


def test_lastmod_exact(tmp_path):
    G = T.pages(tmp_path)
    c = T.Coffre()
    j1, j2, j3 = dt.date(2026, 12, 10), dt.date(2026, 12, 11), dt.date(2026, 12, 13)
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=j1) == len(G)
    d1 = dates(c)
    assert set(d1) == {k[:-5] for k in G if k.endswith('.html')} and set(d1.values()) == {'2026-12-10'}
    c.envois.clear()                                              # le lendemain, rien n'a changé : aucune date ne bouge, rien n'est renvoyé
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=j2) == 0 and c.envois == [] and dates(c) == d1
    G2 = dict(G, **{'basket/equipes.html': G['basket/equipes.html'] + '<!-- -->'})
    mod = []
    assert P.publier(c, G2, journal=lambda *_: None, aujourd_hui=j3, modifiees=mod) == 2          # la page et le plan
    assert mod == ['basket/equipes.html', 'sitemap-basket.xml']
    d3 = dates(c)
    assert d3['basket/equipes'] == '2026-12-13' and {k: v for k, v in d3.items() if k != 'basket/equipes'} == {k: v for k, v in d1.items() if k != 'basket/equipes'}
    etat = json.loads(c.o['prive/basket/pages.json'])
    assert etat['basket/equipes.html'][1] == '2026-12-13' and etat['basket/matchs.html'][1] == '2026-12-10'
    assert all(isinstance(v, list) and len(v) == 2 and re.fullmatch(r'[0-9a-f]{20}', v[0]) for v in etat.values())


def test_etat_d_avant_775_relu(tmp_path):
    """L'état du 766 ({page: empreinte}) est relu : une page inchangée n'est pas renvoyée et garde la date du plan."""
    import hashlib
    G = T.pages(tmp_path)
    c = T.Coffre()
    c.o['prive/basket/pages.json'] = json.dumps({k: hashlib.sha256(t.encode('utf-8')).hexdigest()[:20] for k, t in G.items() if k != 'sitemap-basket.xml'}).encode()
    mod = []
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 12), modifiees=mod) == 1 and mod == ['sitemap-basket.xml']
    d = dates(c)
    assert d['basket/match/e2026-1'] == '2026-12-08' and d['basket/match/e2026-4'] == '2026-12-09' and max(d.values()) <= '2026-12-12'
    c.o['prive/basket/pages.json'] = b'pas du json'                # état illisible : tout repart, sans erreur
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 12)) == len(G)


def test_indexnow_un_seul_envoi_plafonne(tmp_path, monkeypatch):
    G = T.pages(tmp_path)
    mod = []
    P.publier(T.Coffre(), G, journal=lambda *_: None, modifiees=mod)
    urls = P.adresses_indexnow(mod)
    assert len(urls) == len(G) - 1 and all(u.startswith((SITE + '/basket/', SITE + '/en/basket/')) and not u.endswith(('.html', '.xml')) for u in urls)   # 777 : + anglais
    assert set(urls[:7]) == {SITE + '/basket/' + x for x in ('matchs', 'equipes', 'joueurs', 'euroleague', 'eurocup', 'bilan-tranches', 'comparer')}   # les index d'abord ; 889 ; 894
    assert set(urls[7:14]) == {SITE + '/en/basket/' + x for x in ('matchs', 'equipes', 'joueurs', 'euroleague', 'eurocup', 'bilan-tranches', 'comparer')}   # 777
    assert '/match/' in urls[14] and '/joueur/' in urls[-1]
    assert P.adresses_indexnow(['sitemap-basket.xml', 'prive/basket/pages.json', '../x.html', 'basket/matchs.html']) == [SITE + '/basket/matchs']
    assert len(P.adresses_indexnow([f'basket/joueur/j{i}.html' for i in range(5000)])) == P.PLAFOND_INDEXNOW <= IN.LOT
    # même clé, même appel que le tennis : scripts/indexnow.py, un seul lot
    lots, lignes = [], []
    codes = P.signaler_indexnow(mod, journal=lignes.append, envoyer=lambda u: IN.envoyer(u, poster=lambda corps: lots.append(json.loads(corps)) or 200))
    assert codes == [200] and len(lots) == 1 and lots[0]['key'] == IN.CLE and lots[0]['host'] == 'gamesetalgo.com'
    assert sorted(lots[0]['urlList']) == sorted(urls) and lignes == [f'IndexNow : {len(urls)} adresse(s) signalée(s) · réponses [200]']
    # hors du workflow (INDEXNOW_ACTIF absent) : rien ne part ; rien à signaler : rien ; une panne n'arrête rien
    monkeypatch.delenv('INDEXNOW_ACTIF', raising=False)
    monkeypatch.setattr(IN, 'envoyer', lambda *_a, **_k: (_ for _ in ()).throw(AssertionError('aucun envoi attendu')))
    assert P.signaler_indexnow(mod, journal=lignes.append) is None
    assert P.signaler_indexnow([], journal=lignes.append, envoyer=lambda u: 1 / 0) is None

    def panne(_):
        raise OSError('réseau coupé')
    assert P.signaler_indexnow(mod, journal=lignes.append, envoyer=panne) is None and lignes[-1] == 'IndexNow : non signalé (OSError).'
    assert IN.url_de('algo/basket.html') == SITE + '/basket' and IN.url_de('algo/basket.json') is None


def test_branchements():
    y = (R / '.github' / 'workflows' / 'basket_quotidien.yml').read_text(encoding='utf-8')
    copie = y[y.index('sparse-checkout: |'):y.index('sparse-checkout-cone-mode')]
    assert [l.strip() for l in copie.splitlines()[1:] if l.strip()] == ['/basket/', '/scripts/r2_io.py', '/scripts/indexnow.py',
                                                                       '/scripts/seo_qualite.py',   # 1065 : pages_basket lit la règle unique
                                                                       '/scripts/images_partage.py', '/algo/polices/',   # 853 : images de partage
                                                                       '/simulateur/telegram_envoi.py']   # 1076 : Telegram privé du radar joueurs Europe
    etape = y[y.index('- name: Pages Google du basket'):]
    assert "INDEXNOW_ACTIF: '1'" in etape and 'python basket/pages_basket.py basket/brut' in etape and "INDEXNOW_ACTIF" not in y[:y.index('- name: Pages Google du basket')]
    for ligne in y.splitlines():                                  # 770 : jamais de « : » nu dans un nom
        m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', ligne)
        assert not m or ': ' not in m.group(1).split(' #')[0], ligne
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    regle = re.compile(re.search(r'export const PAGES_BASKET = /(.+?)/;', w).group(1).replace('\\/', '/'))
    assert regle.match('/basket/euroleague') and regle.match('/basket/eurocup') and regle.match('/basket/match/e2026-17')
    assert not regle.match('/basket/nba') and not regle.match('/basket') and not regle.match('/basket/euroleague/x')
    assert 'sitemap-basket.xml' in w and "'/basket': 'basket.html'" in w
    # les pages du tennis renvoient vers le basket (pied commun), dans les deux langues
    s = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert """<a href="/basket{'' if L == 'fr' else '?lang=en'}">{'Basket EuroLeague' if L == 'fr' else 'EuroLeague basketball'}</a>""" in s
    assert "('/basket', jour)" in s                              # /basket reste dans le plan du site principal
    assert '<a href="/basket" data-t="lg_basket">Basket</a>' in (R / 'algo' / 'index.html').read_text(encoding='utf-8')
