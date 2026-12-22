"""777 (Lucas : « Fais les pages en anglais ») : les pages Google du basket existent aussi en anglais sous /en/basket/…
(basket/pages_basket.py) — mêmes adresses et mêmes slugs, textes, dates et nombres à l'anglaise, adresse officielle
propre à chaque langue, hreflang croisés (fr, en, x-default = le français), liens internes dans la langue, mention jeu
responsable des pages anglaises du tennis, RIEN d'un match à venir (ni %, ni favori, ni score attendu), aucun mot
interdit en anglais, plan du site, empreintes et IndexNow dans les deux langues, route du worker. Sans réseau."""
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

_s = importlib.util.spec_from_file_location('t766_en', R / 'tests' / 'test_basket_pages_766.py')
T = importlib.util.module_from_spec(_s)
_s.loader.exec_module(T)                                         # le jeu d'essai du 766 (brut, version libre, suivi)

SITE = 'https://gamesetalgo.com'
# mots interdits en anglais (la mention jeu responsable exacte est retirée avant le contrôle)
INTERDITS_EN = (r'(?i)\bodds\b', r'(?i)\bbets?\b', r'(?i)\bbetting\b', r'(?i)\bbettors?\b', r'(?i)\bwagers?\b', r'(?i)\bwagering\b',
                r'(?i)\bmarkets?\b', r'(?i)\bpinnacle\b', r'(?i)\bvalue\b', r'(?i)\btips?\b', r'(?i)\btipsters?\b', r'(?i)\btip-?off\b',
                r'(?i)\block(?:s|ed)?\b', r'(?i)\bunlock(?:s|ed)?\b', r'(?i)\bbookmakers?\b', r'(?i)\bbookies?\b', r'(?i)\bstakes?\b',
                r'(?i)\bgambl\w*')
# ce que le jeu d'essai cache dans la version libre et le suivi pour les matchs à venir (%, scores et stats attendus)
FUITES = ('61.7', '61,7', '62', '73.4', '73,4', '73', '58.3', '58,3', '58', '137', '129', '141', '133', '43.9', '43,9', '41.1', '47.3')
# du français resté dans une page anglaise (hors noms propres : « Paris Basketball », « Cosea JL Bourg-en-Bresse »)
FRANCAIS = (r'(?i)\bpronostics?\b', r'(?i)\bjoueurs?\b', r'(?i)\béquipes?\b', r'(?i)\bmatchs\b', r'(?i)\brésultats?\b', r'(?i)\bclassements?\b',
            r'(?i)\bsaison\b', r'\bcontre\b', r'\bchez\b', r'(?i)\bvictoires?\b', r'(?i)\bdéfaites?\b', r'(?i)\bpasses\b', r'(?i)\bÉval\b',
            r'(?i)\b(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\b', r'\d,\d', r'\d h \d\d',
            r'\d \%', r' [:;?!]', r'(?i)(?<![/.])\bbasket\b', r'(?i)\bà venir\b', r"(?i)aujourd'hui", r'(?i)\bfeuille\b', r'(?i)\bl\'algo\b', r'\bQT\d')


def anglaises(G):
    return {c: p for c, p in G.items() if c.startswith('en/')}


def sans_style(p):
    return re.sub(r'<style>.*?</style>', '', p, flags=re.S)


def lds(page):
    return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, flags=re.S)]


def titre_h1(p):
    p = html.unescape(p)
    return re.search(r'<title>([^<]+)</title>', p).group(1), re.sub(r'<[^>]+>', '', re.search(r'<h1>(.*?)</h1>', p).group(1))


# ------------------------------------------------------------------------------------------------ génération
def test_chaque_page_existe_dans_les_deux_langues(tmp_path):
    G = T.pages(tmp_path)
    fr = {c for c in G if c.startswith('basket/')}
    en = set(anglaises(G))
    assert en == {'en/' + c for c in fr} and len(en) == len(fr) >= 20          # mêmes adresses, mêmes slugs
    assert len(G) == len(fr) + len(en) + 1 and P.SITEMAP in G
    for c in ('en/basket/match/e2026-1.html', 'en/basket/match/e2026-5.html', 'en/basket/match/u2026-4.html',
              'en/basket/equipe/euroleague-real-madrid.html', 'en/basket/equipe/eurocup-cosea-jl-bourg-en-bresse.html',
              'en/basket/joueur/nando-de-colo.html', 'en/basket/joueur/wade-baldwin-iv.html', 'en/basket/equipes.html',
              'en/basket/matchs.html', 'en/basket/joueurs.html', 'en/basket/euroleague.html', 'en/basket/eurocup.html'):
        assert c in G, c
    for c, p in anglaises(G).items():
        assert len(p.encode('utf-8')) < 120_000
        assert p != G[c[3:]]                                      # une vraie traduction, pas une copie
    assert P.LANGUES == ('fr', 'en') and P.pre('fr') == '' and P.pre('en') == '/en'
    assert P.base('en') == '/en/basket' and P.appli('en') == '/basket?lang=en' and P.appli('fr') == '/basket'
    # une seule langue à la demande (essais) : le français seul redonne les pages françaises, à l'identique
    F = P.generer(T.brut(tmp_path / 'fr'), T.SUIVI, T.LIBRE, T.AUJ, langues=('fr',))
    assert not anglaises(F) and all(F[c] == G[c] for c in F if c != P.SITEMAP)


def test_titres_h1_et_textes_anglais(tmp_path):
    G = T.pages(tmp_path)
    t, h = titre_h1(G['en/basket/match/e2026-5.html'])             # à venir
    assert t == h == 'Real Madrid vs ASVEL: EuroLeague prediction, 11 December 2026'
    t, h = titre_h1(G['en/basket/match/e2026-4.html'])             # joué, % publié avant le match
    assert t == "Paris Basketball vs Real Madrid (99-90): result and the algo's prediction · EuroLeague"
    assert h == "Paris Basketball vs Real Madrid: result and the algo's prediction"
    t, h = titre_h1(G['en/basket/match/e2026-1.html'])             # joué avant le lancement : pas de « prediction » sans % publié
    assert t == 'Real Madrid vs Paris Basketball (91-80): result and stats · EuroLeague' and 'prediction' not in h
    t, h = titre_h1(G['en/basket/equipe/euroleague-real-madrid.html'])
    assert t == h == 'Real Madrid: EuroLeague 2026-27 predictions and results'
    t, h = titre_h1(G['en/basket/joueur/nando-de-colo.html'])
    assert t == 'Nando De Colo: EuroLeague 2026-27 stats (Paris Basketball)' and h == 'Nando De Colo: EuroLeague 2026-27 stats'
    assert titre_h1(G['en/basket/euroleague.html'])[1] == 'EuroLeague predictions 2026-27: matches, standings and results'
    assert titre_h1(G['en/basket/eurocup.html'])[0] == 'EuroCup predictions 2026-27: matches, standings and results · basketball'
    assert titre_h1(G['en/basket/matchs.html'])[0] == 'Basketball predictions: EuroLeague and EuroCup 2026-27 matches and results'
    assert titre_h1(G['en/basket/equipes.html'])[0] == 'Basketball: EuroLeague and EuroCup 2026-27 teams and standings'
    assert titre_h1(G['en/basket/joueurs.html'])[0] == 'Basketball: EuroLeague and EuroCup 2026-27 players and stats'
    titres = [titre_h1(p)[0] for c, p in G.items() if c.endswith('.html')]
    assert len(titres) == len(set(titres))                        # aucun titre en double, d'une langue à l'autre non plus
    # match joué : résultat, quart-temps, % publié et verdict, feuille de match
    p = html.unescape(G['en/basket/match/e2026-4.html'])
    assert 'Paris Basketball beat Real Madrid 99-90' in p and 'Real Madrid to win at 62%' in p and 'the algo was wrong' in p
    assert '<th>Q1</th>' in p and '<th>Ast</th><th>PIR</th>' in p and '/en/basket/joueur/nando-de-colo' in p
    juste = html.unescape(P.page_match(P.charger(T.brut(tmp_path / 'b'), 2026)[0], {}, {}, 71.4, L='en'))
    assert 'Real Madrid to win at 71%' in juste and 'the algo was right' in juste
    avant = G['en/basket/match/e2026-2.html']                      # avant le lancement : le résultat, pas de %
    assert 'Paris Basketball beat ASVEL 85-84' in html.unescape(avant) and not re.search(r'\d\s*%', sans_style(avant))
    # équipe et joueur : nombres, rangs et dates à l'anglaise
    eq = html.unescape(G['en/basket/equipe/euroleague-real-madrid.html'])
    assert '<b>2 – 1</b><span>wins – losses</span>' in eq and 'Standings: 1st of 3 (regular season) · 2 wins, 1 loss' in eq
    assert 'Main players' in eq and 'Upcoming matches' in eq and '<b>92.0</b><span>points scored per match</span>' in eq
    assert '(11 December 2026 at 19:00)' in eq and '<b class="ok">W</b>' in eq and '<b class="ko">L</b>' in eq
    assert 'Standings: 3rd of 3 (regular season) · 0 wins, 2 losses' in html.unescape(G['en/basket/match/e2026-5.html'])
    assert 'Standings: 1st of 3 (regular season · group A)' in html.unescape(G['en/basket/equipe/eurocup-cosea-jl-bourg-en-bresse.html'])
    j = html.unescape(G['en/basket/joueur/nando-de-colo.html'])
    assert 'Real averages per match' in j and '<b>18.0</b><span>points</span>' in j and '25.5' in j
    assert '<td>Three-pointers</td><td>1.0 of 4.0 (25.0%)</td>' in j and '9 Dec · vs ' in j and '/en/basket/match/e2026-4' in j
    assert 'EuroCup · regular season · group A' in html.unescape(G['en/basket/equipes.html'])
    assert [P.rang_txt(n, 'en') for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 101, 111)] == [
        '1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '23rd', '101st', '111th']
    assert P.nb(12.34, 1, 'en') == '12.3' and P.nb(12.34) == '12,3' and P.jour_txt(dt.date(2026, 12, 1), 'en') == '1 December 2026'
    assert P.quand_txt(dt.date(2026, 12, 10), '20:45', 'en') == '10 December 2026 at 20:45'
    assert P.tour_txt('PO', '', 'en') == 'playoffs' and P.tour_txt('RS', 'B', 'en') == 'regular season · group B'


def test_pas_de_francais_dans_les_pages_anglaises(tmp_path):
    for jour in (T.AUJ, dt.date(2026, 12, 11)):
        G = P.generer(T.brut(tmp_path / jour.isoformat()), T.SUIVI, T.LIBRE, jour)
        for c, p in anglaises(G).items():
            t = T.texte(p)
            for motif in FRANCAIS:
                assert not re.search(motif, t), (c, motif, re.search(motif, t).group(0))
            assert 'Français' in p                                 # sauf le lien vers la page française


# ------------------------------------------------------------------------------------------------ règle absolue
def test_rien_d_un_match_a_venir_en_anglais(tmp_path):
    """Ni %, ni favori, ni score attendu d'un match à venir, nulle part dans les pages anglaises (le jeu d'essai porte
    61,7 %, 137-129, 73,4 %… dans la version libre et le suivi)."""
    joue = r'en/basket/match/e2026-[1-4]\.html|en/basket/match/u2026-[1-3]\.html'
    for jour in (T.AUJ, dt.date(2026, 12, 11)):
        G = P.generer(T.brut(tmp_path / jour.isoformat()), T.SUIVI, T.LIBRE, jour)
        vus = 0
        for c, p in anglaises(G).items():
            s = sans_style(p)
            t = T.texte(p)
            if re.fullmatch(joue, c):
                continue                                          # un match JOUÉ : son % publié, s'il a été suivi
            if c.startswith(('en/basket/match/', 'en/basket/euro', 'en/basket/matchs', 'en/basket/equipes', 'en/basket/joueurs')):
                assert not re.search(r'\d\s*(?:%|&#37;|&percnt;|percent|per cent)', s), c      # aucun nombre suivi de « % »
                vus += 1
            for v in ('61.7', '61,7', '73.4', '73,4', '58.3', '58,3', '137', '129', '141', '133', '43.9', '43,9', '41.1', '47.3'):
                assert v not in s, (c, v)
            assert not re.search(r'(?i)favou?rites?|underdog|to win at|expected score of|will win\b(?!\?)|should win|\bhad .{1,60} (?:to win|winning)',
                                 t.replace(P.APPEL_EN, '')), c
        assert vus >= 8
        for c in ('en/basket/match/e2026-5.html', 'en/basket/match/u2026-4.html', 'en/basket/match/u2026-5.html'):
            p = G[c]
            corps = re.sub(r'<[^>]+>', ' ', sans_style(p)[p.index('<body>') - len(p):])
            for v in FUITES:                                      # ni le % arrondi (62, 73, 58), ni un score attendu
                assert not re.search(r'(?<![\d-])' + re.escape(v) + r'(?![\d-])', corps), (c, v)
            assert P.APPEL_EN in html.unescape(p) and 'href="/basket?lang=en"' in p
            assert 'Who will win?' in p and 'Standings:' in p and 'Latest results:' in p
            assert '19:00 (Paris time)' in T.texte(p) and 'December 2026' in T.texte(p)
    G = T.pages(tmp_path / 'z')
    assert 'free today' in G['en/basket/match/e2026-5.html'] and 'free today' not in G['en/basket/match/u2026-4.html']
    sans = T.pages(tmp_path / 'y', suivi=None)                    # sans suivi : aucun % de match, même joué
    assert 'to win at' not in sans['en/basket/match/e2026-4.html']
    # la page anglaise d'un match à venir ne reçoit que l'affiche, comme la française
    src = (R / 'basket' / 'pages_basket.py').read_text(encoding='utf-8')
    assert "'score_dom'" not in src and "'score_ext'" not in src and "'p_dom'" in src and src.count("['p_dom']") == 2
    assert 'page_a_venir(m, E, J, L)' in src and not {'p_dom', 'score_dom', 'score_ext', 'joueurs'} & set(P.CHAMPS_VENIR)


def test_mots_interdits_en_anglais(tmp_path):
    for jour in (T.AUJ, dt.date(2026, 12, 11)):
        G = P.generer(T.brut(tmp_path / jour.isoformat()), T.SUIVI, T.LIBRE, jour)
        for c, p in anglaises(G).items():
            brut = T.texte(p)
            assert brut.count(P.MENTION_JEU_EN) == 1, c           # la mention jeu responsable, une fois, en bas de page
            t = re.sub(r'(?i)cote juste|fair odds', '', brut.replace(P.MENTION_JEU_EN, ''))  # 845 : seule la cote juste de l'algo (« cote juste », « fair odds ») est permise
            for motif in INTERDITS_EN + T.INTERDITS:              # les mots interdits anglais ET français
                assert not re.search(motif, t), (c, motif, re.search(motif, t).group(0))
            assert P.MENTION_JEU not in brut and '09 74 75 13 13' not in brut
            assert '<script src' not in p and 'http://' not in p
        for c, p in G.items():                                    # les pages françaises gardent leur mention et leurs règles
            if c.startswith('basket/'):
                t = T.texte(p)
                assert t.count(P.MENTION_JEU) == 1 and P.MENTION_JEU_EN not in t, c
                for motif in T.INTERDITS + INTERDITS_EN[:6] + INTERDITS_EN[9:]:   # (« value » est déjà dans la liste française)
                    assert not re.search(motif, re.sub(r'(?i)cote juste|fair odds', '', t.replace(P.MENTION_JEU, ''))), (c, motif)   # 845
    # le garde-fou attrape bien ce qu'il doit attraper
    for mot in ('odds', 'a bet', 'Betting', 'wager', 'market', 'Pinnacle', 'value bet', 'tip', 'tipster', 'lock', 'tip-off'):
        assert any(re.search(m, mot) for m in INTERDITS_EN), mot
    for mot in ('Real Betis', 'alphabet', 'Lockett', 'multiple', 'Bettina'):
        assert not any(re.search(m, mot) for m in INTERDITS_EN), mot


def test_mention_jeu_responsable_mot_pour_mot_celle_du_tennis():
    seo = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    m = re.search(r"pied='(Probabilities[^']*)'\s*\n\s*'([^']*)'", seo)
    tennis = m.group(1) + m.group(2)
    assert P.MENTION_JEU_EN == 'This site gives no betting advice. Sports betting is for adults only and carries risks.'
    assert tennis.endswith(P.MENTION_JEU_EN) and P.PIED_EN.endswith(P.MENTION_JEU_EN)


# ------------------------------------------------------------------------------------------------ balises, liens
def test_canonical_et_hreflang_croises(tmp_path):
    G = T.pages(tmp_path)
    n = 0
    for c, p in G.items():
        if not c.endswith('.html'):
            continue
        en = c.startswith('en/')
        neutre = '/' + (c[3:] if en else c)[:-5]                  # /basket/match/e2026-5, sans langue
        ici = SITE + ('/en' if en else '') + neutre
        assert p.startswith(f'<!doctype html>\n<html lang="{"en" if en else "fr"}">'), c
        assert re.findall(r'<link rel="canonical" href="([^"]+)">', p) == [ici], c       # une adresse officielle par langue
        assert f'<meta property="og:url" content="{ici}">' in p
        assert f'<meta property="og:locale" content="{"en_GB" if en else "fr_FR"}">' in p
        alt = dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', p))
        assert alt == {'fr': SITE + neutre, 'en': SITE + '/en' + neutre, 'x-default': SITE + neutre}, c
        assert p.count('<link rel="alternate" hreflang=') == 3
        for cible in (alt['fr'], alt['en']):                      # croisés : les deux pages existent et se répondent
            assert cible[len(SITE) + 1:] + '.html' in G, (c, cible)
        autre = G[('' if en else 'en/') + (c[3:] if en else c)]
        assert dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', autre)) == alt
        # le lien visible vers l'autre langue
        assert (f'<a class="lg" href="{neutre}" hreflang="fr" lang="fr">Français</a>' if en
                else f'<a class="lg" href="/en{neutre}" hreflang="en" lang="en">English</a>') in p, c
        d = re.search(r'<meta name="description" content="([^"]+)">', p)
        assert d and 50 <= len(html.unescape(d.group(1))) <= 260, (c, d and len(html.unescape(d.group(1))))
        assert re.search(r'<title>[^<]{20,140}</title>', p) and p.count('<h1>') == 1 and 'noindex' not in p
        p = T.sans_scripts(p)   # 846 : le script des matchs à venir ; 894 : la page Comparer
        assert not re.search(r'<script(?! type="application/ld\+json")', p) and not re.search(r'\son[a-z]+="', p)
        assert not re.search(r'(?:src|href)="https?://(?!gamesetalgo\.com)', p)
        n += 1
    assert n == len(G) - 1


def test_liens_internes_dans_la_langue(tmp_path):
    G = T.pages(tmp_path)
    en = anglaises(G)
    connus = {'/' + c[:-5] for c in en} | {'/basket?lang=en', '/?lang=en', '/?lang=en&amp;compte=inscription', '/?lang=en&amp;compte=connexion'}   # 846
    for c, p in en.items():
        liens = [(a, re.sub(r'^(/en/basket/comparer)\?.*$', r'\1', h)) for a, h in re.findall(r'<a ([^>]*)href="([^"]+)"', T.sans_scripts(p))]   # 846 ; 894
        vers_fr = [h for a, h in liens if 'class="lg"' in a]
        assert vers_fr == ['/' + c[3:-5]], c                      # un seul lien vers le français : le changement de langue
        for a, h in liens:
            if 'class="lg"' not in a:
                assert h in connus, (c, h)                        # tout le reste reste en anglais et existe
        assert {'/basket?lang=en', '/en/basket/matchs', '/en/basket/equipes', '/en/basket/joueurs', '/en/basket/euroleague',
                '/en/basket/eurocup', '/?lang=en'} <= {h for _, h in liens}, c
        assert 'href="/basket"' not in p and 'href="/"' not in p
    for c, p in G.items():                                        # et les pages françaises ne partent jamais vers l'anglais
        if c.startswith('basket/'):
            assert [h for h in re.findall(r'<a [^>]*href="([^"]+)"', p) if h.startswith('/en/') or 'lang=en' in h] == ['/en/' + c[:-5]], c
    v = {h for _, h in re.findall(r'<a ([^>]*)href="([^"]+)"', en['en/basket/match/e2026-5.html'])}
    assert {'/en/basket/equipe/euroleague-real-madrid', '/en/basket/equipe/euroleague-ldlc-asvel-villeurbanne',
            '/en/basket/joueur/nando-de-colo', '/en/basket/match/e2026-3'} <= v
    assert 'Next match: <a href="/en/basket/match/e2026-5">Real Madrid vs ASVEL</a>' in html.unescape(en['en/basket/joueur/wade-baldwin-iv.html'])


def test_fil_d_ariane_et_donnees_structurees_en_anglais(tmp_path):
    G = T.pages(tmp_path)
    for c, p in anglaises(G).items():
        L = lds(p)
        assert all(x['@context'] == 'https://schema.org' for x in L)
        (fil,) = [x for x in L if x['@type'] == 'BreadcrumbList']
        el = fil['itemListElement']
        assert el[0] == {'@type': 'ListItem', 'position': 1, 'name': 'Game Set Algo', 'item': SITE + '/?lang=en'}
        assert el[1] == {'@type': 'ListItem', 'position': 2, 'name': 'Basketball', 'item': SITE + '/basket?lang=en'}
        assert el[-1]['item'] == SITE + '/' + c[:-5] and len(el) >= 3
        for x in el[2:-1]:
            assert x['item'].startswith(SITE + '/en/basket/') and x['item'][len(SITE) + 1:] + '.html' in G, (c, x['item'])
        # toutes les adresses des données structurées restent en anglais (ou des adresses sans langue : image, schema.org)
        for v in T._valeurs(L):
            if isinstance(v, str) and v.startswith(SITE + '/basket/'):
                raise AssertionError((c, v))
    ev = lds(G['en/basket/match/e2026-5.html'])[0]
    assert ev['@type'] == 'SportsEvent' and ev['name'] == 'Real Madrid vs ASVEL' and ev['startDate'] == '2026-12-11T19:00+01:00'
    assert ev['url'] == SITE + '/en/basket/match/e2026-5' and ev['homeTeam']['url'] == SITE + '/en/basket/equipe/euroleague-real-madrid'
    assert ev['description'].startswith('EuroLeague, 11 December 2026 at 19:00: Real Madrid host ASVEL.')
    el = [x for x in lds(G['en/basket/match/e2026-5.html']) if x['@type'] == 'BreadcrumbList'][0]['itemListElement']
    assert [x['name'] for x in el] == ['Game Set Algo', 'Basketball', 'EuroLeague', 'Real Madrid vs ASVEL']
    pers = lds(G['en/basket/joueur/nando-de-colo.html'])[0]
    assert pers['@type'] == 'Person' and pers['jobTitle'] == 'Basketball player' and pers['url'] == SITE + '/en/basket/joueur/nando-de-colo'
    assert pers['memberOf']['url'].startswith(SITE + '/en/basket/equipe/euroleague-')
    eq = lds(G['en/basket/equipe/euroleague-real-madrid.html'])[0]
    assert eq['@type'] == 'SportsTeam' and all(a['url'].startswith(SITE + '/en/basket/joueur/') for a in eq['athlete'])
    comp = lds(G['en/basket/euroleague.html'])[0]
    assert comp['@type'] == 'CollectionPage' and comp['inLanguage'] == 'en' and comp['url'] == SITE + '/en/basket/euroleague'
    assert lds(G['basket/euroleague.html'])[0]['inLanguage'] == 'fr'


def test_matchs_du_jour_en_anglais(tmp_path):
    G = P.generer(T.brut(tmp_path), T.SUIVI, T.LIBRE, dt.date(2026, 12, 11))
    p = html.unescape(G['en/basket/matchs.html'])
    assert "<h2>Today's matches</h2>" in p and p.index("Today's matches") < p.index('<h2>Upcoming</h2>') < p.index('results</h2>')
    bloc = p[p.index("Today's matches"):p.index('<h2>Upcoming</h2>')]
    assert '/en/basket/match/e2026-5' in bloc and '/en/basket/match/u2026-4' not in bloc and 'href="/basket?lang=en"' in bloc
    assert '<h2>Today in the EuroLeague</h2>' in html.unescape(G['en/basket/euroleague.html'])
    assert "Today's matches" not in html.unescape(T.pages(tmp_path / 'b')['en/basket/matchs.html'])


# ------------------------------------------------------------------------------------------------ plan, coffre, IndexNow
def test_plan_du_site_deux_langues(tmp_path):
    G = T.pages(tmp_path)
    s = G[P.SITEMAP]
    locs = re.findall(r'<loc>([^<]+)</loc>', s)
    assert sorted(locs) == sorted(SITE + '/' + c[:-5] for c in G if c.endswith('.html')) and len(locs) == len(set(locs))
    fr = [x for x in locs if x.startswith(SITE + '/basket/')]
    en = [x for x in locs if x.startswith(SITE + '/en/basket/')]
    assert len(fr) == len(en) == len(locs) // 2 and {x.replace('/en/basket/', '/basket/') for x in en} == set(fr)
    d = dict(re.findall(r'<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>', s))
    assert all(d[x] == d[x.replace('/en/basket/', '/basket/')] and re.fullmatch(r'20\d\d-\d\d-\d\d', d[x]) for x in en)   # mêmes dates


def test_coffre_empreintes_et_indexnow_couvrent_l_anglais(tmp_path):
    G = T.pages(tmp_path)
    c = T.Coffre()
    mod = []
    j1, j2 = dt.date(2026, 12, 10), dt.date(2026, 12, 12)
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=j1, modifiees=mod) == len(G)
    assert c.o['site/algo/en/basket/match/e2026-1.html'].startswith(b'<!doctype html>\n<html lang="en">')
    assert c.o['site/algo/basket/match/e2026-1.html'].startswith(b'<!doctype html>\n<html lang="fr">')
    assert ('site/algo/en/basket/equipes.html', 'text/html; charset=utf-8') in c.envois
    etat = json.loads(c.o[P.CLE_ETAT])
    assert set(etat) == set(G) and all(re.fullmatch(r'[0-9a-f]{20}', v[0]) for v in etat.values())
    c.envois.clear()                                              # rien n'a changé : rien ne repart, ni en français ni en anglais
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=j2) == 0 and c.envois == []
    # une seule page anglaise change : elle seule repart (avec le plan, qui porte sa nouvelle date), elle seule est signalée
    G2 = dict(G, **{'en/basket/equipes.html': G['en/basket/equipes.html'] + '<!-- -->'})
    mod2 = []
    assert P.publier(c, G2, journal=lambda *_: None, aujourd_hui=j2, modifiees=mod2) == 2
    assert mod2 == ['en/basket/equipes.html', P.SITEMAP]
    assert [k for k, _ in c.envois] == ['site/algo/en/basket/equipes.html', 'site/algo/sitemap-basket.xml', P.CLE_ETAT]
    d = dict(re.findall(r'<loc>https://gamesetalgo\.com/([^<]+)</loc><lastmod>([^<]+)</lastmod>', c.o['site/algo/sitemap-basket.xml'].decode()))
    assert d['en/basket/equipes'] == '2026-12-12' and d['basket/equipes'] == '2026-12-10' and len(d) == len(G) - 1
    assert P.adresses_indexnow(mod2) == [SITE + '/en/basket/equipes']
    # premier passage : toutes les adresses des deux langues, en un seul envoi, les index d'abord
    urls = P.adresses_indexnow(mod)
    assert len(urls) == len(G) - 1 and sum(1 for u in urls if u.startswith(SITE + '/en/basket/')) == len(urls) // 2
    assert all('/basket/' in u and not u.endswith(('.html', '.xml')) for u in urls) and all(u.count('/') <= 5 for u in urls[:10])
    lots = []
    assert P.signaler_indexnow(mod, journal=lambda *_: None, envoyer=lambda u: IN.envoyer(u, poster=lambda corps: lots.append(json.loads(corps)) or 200)) == [200]
    assert len(lots) == 1 and sorted(lots[0]['urlList']) == sorted(urls)
    assert P.adresses_indexnow(['en/basket/../x.html', 'en/sitemap-basket.xml', 'fr/basket/matchs.html', 'en/en/basket/matchs.html',
                                'en/basket/matchs.html']) == [SITE + '/en/basket/matchs']
    # une saison complète dans les deux langues tient dans un seul envoi
    assert len(P.adresses_indexnow([f'{p}basket/joueur/j{i}.html' for i in range(1500) for p in ('', 'en/')])) == 3000 <= P.PLAFOND_INDEXNOW <= IN.LOT


def test_un_etat_d_avant_777_ne_renvoie_pas_tout_deux_fois(tmp_path):
    """L'état du 775 ne connaît que les pages françaises : au premier passage tout part une fois (les pages françaises
    ont gagné leurs renvois hreflang), puis plus rien."""
    G = T.pages(tmp_path)
    c = T.Coffre()
    c.o[P.CLE_ETAT] = json.dumps({k: ['0' * 20, '2026-12-09'] for k in G if k.startswith('basket/')}).encode()
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 10)) == len(G)
    assert P.publier(c, G, journal=lambda *_: None, aujourd_hui=dt.date(2026, 12, 11)) == 0


def test_ligne_de_commande_ecrit_les_deux_langues(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv('R2_ACCESS_KEY_ID', raising=False)
    (tmp_path / 'libre.json').write_text(json.dumps(T.LIBRE), encoding='utf-8')
    monkeypatch.setattr(P, 'saison_en_cours', lambda *_: 2026)
    assert P.main([T.brut(tmp_path), '--sortie', str(tmp_path / 's'), '--libre', str(tmp_path / 'libre.json')]) == 0
    assert (tmp_path / 's' / 'en' / 'basket' / 'match' / 'e2026-5.html').is_file() and (tmp_path / 's' / 'basket' / 'match' / 'e2026-5.html').is_file()
    assert (tmp_path / 's' / 'en' / 'basket' / 'euroleague.html').read_text(encoding='utf-8').startswith('<!doctype html>\n<html lang="en">')
    sortie = capsys.readouterr().out
    assert 'Pages du basket : 10 matchs, 6 équipes' in sortie and 'en français et en anglais : 68 pages' in sortie   # 874 : + 16 pages des meilleurs joueurs ; 889 : + bilan par tranche ; 894 : + comparer


# ------------------------------------------------------------------------------------------------ branchements
def test_worker_sert_les_pages_anglaises():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    regle = re.compile(re.search(r'export const PAGES_BASKET = /(.+?)/;', w).group(1).replace('\\/', '/'))
    for ok in ('/en/basket/match/e2026-17', '/en/basket/equipe/euroleague-real-madrid', '/en/basket/joueur/nando-de-colo',
               '/en/basket/equipes', '/en/basket/matchs', '/en/basket/joueurs', '/en/basket/euroleague', '/en/basket/eurocup',
               '/basket/match/e2026-17', '/basket/euroleague'):
        assert regle.match(ok), ok
    for ko in ('/en/basket', '/en/basket/', '/en/basket.json', '/en/en/basket/matchs', '/fr/basket/matchs', '/en/basket/nba',
               '/en/basket/match/e2026-17.html', '/en/basket/match/../x', '/en/basket/joueur/A'):
        assert not regle.match(ko), ko
    assert "depuisR2(env, 'site/algo' + chemin + '.html')" in w      # /en/basket/x → site/algo/en/basket/x.html, où le script l'envoie
    assert P.PREFIXE + 'en/basket/matchs.html' == 'site/algo/en/basket/matchs.html'
    # 1112 (22/12/2026) : COMPORTEMENT VOULU CHANGÉ — /en/basket est l'adresse anglaise propre de l'appli (servie en
    # anglais) ; /basket?lang=en y redirige (301)
    assert "'/en/basket': { f: 'basket.html', fr: '/basket'," in w and "['/basket', '/en/basket']" in w
    # le workflow n'a pas changé d'appel : le même passage produit et envoie les deux langues
    y = (R / '.github' / 'workflows' / 'basket_quotidien.yml').read_text(encoding='utf-8')
    assert 'python basket/pages_basket.py basket/brut' in y and "INDEXNOW_ACTIF: '1'" in y
    # l'appli sait s'ouvrir en anglais à l'adresse que les pages anglaises utilisent
    assert "hreflang=\"en\" href=\"https://gamesetalgo.com/en/basket\"" in (R / 'algo' / 'basket.html').read_text(encoding='utf-8')   # 1112
