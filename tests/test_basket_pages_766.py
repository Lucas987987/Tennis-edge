"""766 : pages Google du basket (basket/pages_basket.py) — une page par match, équipe et joueur de la saison ; rien du
calcul de l'algo sur un match à venir ; mots interdits absents ; adresse officielle ; plan du site ; branchements."""
import datetime as dt
import gzip
import html
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import pages_basket as P  # noqa: E402

AUJ = dt.date(2026, 12, 10)
INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bpari\b', r'\bparis\b', r'(?i)\bpari(?:er|eurs?|ez|ons)\b', r'(?i)\bmarch[ée]s?\b',
             r'(?i)\bmarkets?\b', r'(?i)\bpinnacle\b', r'(?i)\bvalue\b', r'(?i)\bbookmakers?\b', r'(?i)\bmises?\b')



def sans_scripts(p):
    """Le HTML sans les scripts permis : celui des matchs à venir (846) et celui de la page Comparer et ses données (894)."""
    import profil_basket as PB
    p = p.replace('<script>' + P.VENIR_JS + '</script>', '').replace('<script>' + PB.comparer_js(True) + '</script>', '')
    p = p.replace('<script>' + PB.comparer_js(False) + '</script>', '')
    return re.sub(r'<script type="application/json" id="cmp-d">.*?</script>', '', p, flags=re.S)

def joueur(pid, nom, code, mn, pts, reb=3, pd=2):
    return {'Player_ID': pid + '   ', 'Team': code, 'Player': nom, 'Minutes': mn, 'Points': pts, 'FieldGoalsMade2': 3,
            'FieldGoalsAttempted2': 6, 'FieldGoalsMade3': 1, 'FieldGoalsAttempted3': 4, 'FreeThrowsMade': 2,
            'FreeThrowsAttempted': 2, 'OffensiveRebounds': 1, 'DefensiveRebounds': reb - 1, 'TotalRebounds': reb,
            'Assistances': pd, 'Steals': 1, 'Turnovers': 2, 'BlocksFavour': 0, 'FoulsCommited': 2, 'FoulsReceived': 3, 'Valuation': pts}


def resultat(num, date, dom, ext, pd_, pe, groupe='Regular Season', noms=None):
    noms = noms or {}
    return {'round': 'RS', 'date': date, 'time': '20:45', 'gamenumber': str(num), 'group': groupe, 'played': 'true',
            'hometeam': noms.get(dom, dom), 'homecode': dom, 'homescore': str(pd_), 'awayteam': noms.get(ext, ext),
            'awaycode': ext, 'awayscore': str(pe)}


def feuille(dom, ext, pd_, pe):
    return {'ByQuarter': [{'Team': dom, 'Quarter1': pd_ - 60, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 20},
                          {'Team': ext, 'Quarter1': pe - 60, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 20}],
            'Stats': [{'PlayersStats': [joueur('P001', 'DE COLO, NANDO', dom, '25:30', 18), joueur('P009', 'BANC, SUR LE', dom, 'DNP', 0)]},
                      {'PlayersStats': [joueur('P002', 'BALDWIN IV, WADE', ext, '30:00', 22), joueur('P003', "O'NEALE, TJ", ext, '12:10', 4)]}]}


NOMS = {'MAD': 'REAL MADRID', 'PRS': 'PARIS BASKETBALL', 'ASV': 'LDLC ASVEL VILLEURBANNE', 'BOU': 'COSEA JL BOURG-EN-BRESSE',
        'LLI': 'LONDON LIONS', 'ULM': 'RATIOPHARM ULM'}


def brut(tmp_path):
    d = tmp_path / 'brut'
    d.mkdir(parents=True)
    E = [resultat(1, 'Oct 01, 2026', 'MAD', 'PRS', 91, 80, noms=NOMS), resultat(2, 'Oct 08, 2026', 'PRS', 'ASV', 85, 84, noms=NOMS),
         resultat(3, 'Dec 08, 2026', 'ASV', 'MAD', 70, 95, noms=NOMS), resultat(4, 'Dec 09, 2026', 'PRS', 'MAD', 99, 90, noms=NOMS)]
    U = [resultat(1, 'Oct 02, 2026', 'BOU', 'LLI', 88, 77, 'A', NOMS), resultat(2, 'Oct 09, 2026', 'LLI', 'ULM', 81, 79, 'A', NOMS),
         resultat(3, 'Oct 16, 2026', 'ULM', 'BOU', 66, 90, 'A', NOMS)]
    for nom, L in (('E2026', E), ('U2026', U)):
        doc = {'saison': nom, 'resultats': L, 'complet': False,
               'feuilles': {r['gamenumber']: feuille(r['homecode'], r['awaycode'], int(r['homescore']), int(r['awayscore'])) for r in L}}
        with gzip.open(d / f'{nom}.json.gz', 'wt', encoding='utf-8') as f:
            json.dump(doc, f)
    # une saison passée : jamais de page
    with gzip.open(d / 'E2025.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 'E2025', 'resultats': [resultat(9, 'Oct 01, 2025', 'ZZZ', 'YYY', 80, 70)], 'feuilles': {}}, f)
    return str(d)


def venir(i, comp, date, dom, ext, **kw):
    return {'id': i, 'comp': comp, 'date': date, 'heure': '19:00', 'tour': 'RS', 'statut': 'a_venir', 'debut': date + 'T18:00Z',
            'dom': {'code': dom, 'nom': NOMS[dom]}, 'ext': {'code': ext, 'nom': NOMS[ext]}, **kw}


# la version libre telle que la sert le worker : le match offert porte son % (61.7), son score attendu (137-129) et ses
# joueurs ; le match verrouillé non. On y ajoute un match « verrouillé » qui aurait gardé un % par erreur (73.4).
LIBRE = {'matchs': [
    venir('E2026_5', 'E', '2026-12-11', 'MAD', 'ASV', offert=True, p_dom=61.7, score_dom=137, score_ext=129,
          joueurs={'dom': [{'id': 'E:P001', 'nom': 'DE COLO, NANDO', 's': {'points': [43.9, 41.1, 47.3, 1]}}], 'ext': []}),
    venir('U2026_4', 'U', '2026-12-12', 'LLI', 'BOU', verrou=True, joueurs={'dom': [], 'ext': []}),
    venir('U2026_5', 'U', '2026-12-13', 'ULM', 'LLI', verrou=True, p_dom=73.4, score_dom=141, score_ext=133),
    {'id': 'E2026_4', 'comp': 'E', 'date': '2026-12-09', 'heure': '20:45', 'statut': 'termine', 'pd': 99, 'pe': 90, 'p_dom': 38.2,
     'dom': {'code': 'PRS', 'nom': 'PARIS BASKETBALL'}, 'ext': {'code': 'MAD', 'nom': 'REAL MADRID'}},
    venir('E2025_77', 'E', '2026-12-12', 'MAD', 'ASV'), {'id': '../x', 'statut': 'a_venir'}, 'n\'importe quoi']}
SUIVI = {'E2026_4': {'comp': 'E', 'debut': '2026-12-09T19:45Z', 'p_dom': 38.2, 'fige_le': '2026-12-09T16:23Z', 'pd': 99, 'pe': 90},
         'E2026_3': {'comp': 'E', 'debut': '2026-12-08T19:45Z', 'p_dom': 55.5, 'fige_le': '2026-12-08T12:23Z'},
         'E2026_2': {'comp': 'E', 'debut': '2026-10-08T18:45Z', 'p_dom': 66.6, 'fige_le': '2026-10-08T12:00Z'},   # avant le lancement
         'E2026_5': {'comp': 'E', 'debut': '2026-12-11T18:00Z', 'p_dom': 61.7, 'fige_le': '2026-12-10T06:23Z'},
         'U2026_4': {'comp': 'U', 'debut': '2026-12-12T18:00Z', 'p_dom': 58.3, 'fige_le': '2026-12-10T06:23Z'},
         '_offerts': {'2026-12-11': ['E2026_5']}}


def pages(tmp_path, suivi=SUIVI, libre=LIBRE):
    return P.generer(brut(tmp_path), suivi, libre, AUJ)


def texte(page):
    """Ce que lit un visiteur ou Google : le titre, les descriptions, les données structurées et le texte — sans la
    feuille de style ni les adresses des liens (« /basket/equipe/euroleague-paris-basketball »)."""
    s = re.sub(r'<style>.*?</style>', ' ', page, flags=re.S)
    metas = ' '.join(re.findall(r'content="([^"]*)"', s))
    lds = ' '.join(json.dumps([v for v in _valeurs(json.loads(x)) if not str(v).startswith('http')], ensure_ascii=False)
                   for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, flags=re.S))
    s = re.sub(r'<script[^>]*>.*?</script>', ' ', s, flags=re.S)
    return html.unescape(re.sub(r'<[^>]+>', ' ', s) + ' ' + re.sub(r'https?://\S+', ' ', metas) + ' ' + lds)


def _valeurs(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from _valeurs(v)
    elif isinstance(x, list):
        for v in x:
            yield from _valeurs(v)
    else:
        yield x


def test_pages_generees_saison_en_cours_seulement(tmp_path):
    G = pages(tmp_path)
    for c in ('basket/equipes.html', 'basket/matchs.html', 'basket/joueurs.html', 'sitemap-basket.xml',
              'basket/match/e2026-1.html', 'basket/match/e2026-5.html', 'basket/match/u2026-4.html', 'basket/match/u2026-5.html',
              'basket/equipe/euroleague-real-madrid.html', 'basket/equipe/euroleague-paris-basketball.html',
              'basket/equipe/eurocup-cosea-jl-bourg-en-bresse.html', 'basket/joueur/nando-de-colo.html',
              'basket/joueur/wade-baldwin-iv.html', 'basket/joueur/tj-o-neale.html'):
        assert c in G, c
    assert not [c for c in G if '2025' in c]                      # ni saison passée, ni match à venir d'une autre saison
    assert not [c for c in G if 'banc' in c]                      # un joueur resté sur le banc n'a pas de page
    assert sum(1 for c in G if c.startswith('basket/match/')) == 7 + 3
    assert sum(1 for c in G if c.startswith('basket/equipe/')) == 6
    for c, t in G.items():
        assert re.fullmatch(r'sitemap-basket\.xml|(en/)?basket/(match/[eu]20\d\d-\d{1,4}|equipe/(euroleague|eurocup)-[a-z0-9-]{1,80}'
                            r'|joueur/[a-z0-9-]{1,90}|equipes|matchs|joueurs|euroleague|eurocup|curiosites|bilan-tranches|comparer'
                            r'|(euroleague|eurocup)/(projection|classement-algo|stats-avancees|meilleurs-[a-z0-9-]+))\.html', c), c   # 775 : + une page par compétition ; 872-874 : pages de saison
        assert len(t.encode('utf-8')) < 120_000                   # des pages légères
    # 777 : chaque page existe aussi en anglais, à la même adresse sous en/
    assert {c for c in G if c.startswith('en/')} == {'en/' + c for c in G if c.startswith('basket/')}
    assert P.generer(str(tmp_path / 'vide'), None, None, AUJ) == {}


def test_noms_lisibles():
    assert P.nom_joueur('BACOT JR., ARMANDO') == 'Armando Bacot Jr.'
    assert P.nom_joueur('COLEMAN -JONES, JARED') == 'Jared Coleman-Jones'
    assert P.nom_joueur('WARREN, TJ') == 'TJ Warren' and P.nom_joueur('BALDWIN IV, WADE') == 'Wade Baldwin IV'
    assert P.nom_equipe('COSEA JL BOURG-EN-BRESSE') == 'Cosea JL Bourg-en-Bresse'
    assert P.nom_equipe('LDLC ASVEL VILLEURBANNE') == 'LDLC ASVEL Villeurbanne'


def test_match_a_venir_sans_aucun_calcul(tmp_path):
    G = pages(tmp_path)
    for c in ('basket/match/e2026-5.html', 'basket/match/u2026-4.html', 'basket/match/u2026-5.html'):
        p = G[c]
        t = texte(p)
        sans_style = re.sub(r'<style>.*?</style>', '', p, flags=re.S)
        assert not re.search(r'\d\s*(?:%|&#37;|&percnt;|pour cent)', sans_style), c      # aucun nombre suivi de « % », nulle part
        for v in ('61.7', '61,7', '62 ', '73.4', '73,4', '58.3', '58,3', '137', '129', '141', '133', '43.9', '43,9', '41.1', '47.3'):
            assert v not in sans_style, (c, v)
        assert not re.search(r'(?i)score attendu|favori|gagnant à|donnait ', t), c
        assert P.APPEL in html.unescape(p) and 'href="/basket"' in p
        assert 'Classement :' in p and 'derniers résultats' in p  # l'affiche, le classement, la forme
        assert '19 h 00' in t and 'décembre 2026' in t
    assert 'offert' in G['basket/match/e2026-5.html'] and 'offert aujourd' not in G['basket/match/u2026-4.html']
    assert P.APPEL == "Le % de l'algo et les stats attendues de chaque joueur sur gamesetalgo.com/basket"
    # les index et les pages d'équipe qui citent ces matchs n'en disent pas plus
    for c in ('basket/matchs.html', 'basket/equipe/euroleague-real-madrid.html', 'basket/equipe/eurocup-london-lions.html'):
        sans_style = re.sub(r'<style>.*?</style>', '', G[c], flags=re.S)
        for v in ('61.7', '61,7', '73.4', '73,4', '58.3', '58,3', '137', '129', '141', '133'):
            assert v not in sans_style, (c, v)


def test_affiche_ne_garde_que_l_affiche():
    a = P.affiche(LIBRE['matchs'][0])
    assert set(a) == {'id', 'comp', 'saison', 'num', 'date', 'heure', 'tour', 'groupe', 'dom', 'ext', 'nom_dom', 'nom_ext', 'off_dom', 'off_ext', 'offert'}   # 849 : + nom officiel
    assert not {'p_dom', 'score_dom', 'score_ext', 'joueurs'} & set(P.CHAMPS_VENIR)
    assert P.affiche({'id': 'E2026_5'}) is None and P.affiche(None) is None
    # le script ne lit nulle part le % ou le score attendu de la version libre
    src = (R / 'basket' / 'pages_basket.py').read_text(encoding='utf-8')
    assert "'score_dom'" not in src and "'score_ext'" not in src
    # 846 : seule exception, l'adresse que le SCRIPT de la page demande au site (servie selon l'accès du visiteur)
    assert 'basket.json' not in src.replace('basket_libre.json', '').replace('basket_suivi.json', '').replace("'/basket.json'", '')   # jamais le fichier complet


def test_match_joue_resultat_et_pourcent_publie(tmp_path):
    G = pages(tmp_path)
    p = html.unescape(G['basket/match/e2026-4.html'])              # suivi : 38,2 % pour Paris à domicile, Paris gagne 99-90
    assert 'Paris Basketball bat Real Madrid 99-90' in p
    assert 'Real Madrid gagnant à 62 %' in p and "l'algo s'est trompé" in p
    assert 'Nando De Colo' in p and '/basket/joueur/nando-de-colo' in p and '<th>QT1</th>' in p
    avant = G['basket/match/e2026-2.html']                         # avant le lancement : le résultat, pas de %
    assert 'Paris Basketball bat ASVEL 85-84' in html.unescape(avant)
    assert not re.search(r'\d\s*%', re.sub(r'<style>.*?</style>', '', avant, flags=re.S)) and 'gagnant à' not in avant
    juste = html.unescape(P.page_match(P.charger(brut(tmp_path / 'b'), 2026)[0], {}, {}, 71.4))
    assert 'Real Madrid gagnant à 71 %' in juste and "l'algo a vu juste" in juste
    # sans suivi : aucune page ne parle de %, sauf l'appel
    S = pages(tmp_path / 'c', suivi=None)
    assert 'gagnant à' not in S['basket/match/e2026-4.html']


def test_pourcent_publie_seulement_si_fige_avant_le_debut(tmp_path):
    J = P.charger(brut(tmp_path), 2026)
    assert P.publies(SUIVI, J) == {'e2026-4': 38.2, 'e2026-3': 55.5}        # jamais un match à venir ni d'avant le lancement
    tard = {'E2026_4': {'debut': '2026-12-09T19:45Z', 'p_dom': 38.2, 'fige_le': '2026-12-09T19:45Z'}}
    assert P.publies(tard, J) == {} and P.publies({'E2026_4': {'debut': '2026-12-09T19:45Z', 'p_dom': 'x'}}, J) == {}
    assert P.publies(None, J) == {} and P.publies({'E2026_4': 3}, J) == {}


def test_equipe_et_joueur(tmp_path):
    G = pages(tmp_path)
    p = html.unescape(G['basket/equipe/euroleague-real-madrid.html'])
    assert '<b>2 – 1</b>' in p and 'Classement : 1er sur 3 (saison régulière)' in p and 'Joueurs principaux' in p
    assert 'Prochains matchs' in p and '/basket/match/e2026-5' in p and '/basket/match/e2026-1' in p
    u = html.unescape(G['basket/equipe/eurocup-cosea-jl-bourg-en-bresse.html'])
    assert 'Classement : 1er sur 3 (saison régulière · groupe A)' in u
    j = html.unescape(G['basket/joueur/nando-de-colo.html'])
    assert 'Moyennes réelles par match' in j and '<b>18,0</b><span>points</span>' in j and '25,5' in j
    assert 'Tirs à 3 points' in j and '25,0 %' in j and '/basket/match/e2026-4' in j
    e = html.unescape(G['basket/equipes.html'])
    assert 'EuroLeague · saison régulière' in e and 'EuroCup · saison régulière · groupe A' in e


def test_mots_interdits_absents(tmp_path):
    G = pages(tmp_path)
    assert 'Paris Basketball' in texte(G['basket/equipe/euroleague-paris-basketball.html'])   # le club, lui, garde son nom
    for c, p in G.items():
        if not c.endswith('.html'):
            continue                                              # le plan : des adresses seulement (« …-paris-basketball »)
        t = texte(p).replace(P.MENTION_JEU, '')                 # 764 : la mention jeu responsable, seule exception
        t = re.sub(r'(?i)cote juste|fair odds', '', t)  # 845 : seule la cote juste de l'algo (« cote juste », « fair odds ») est permise
        for motif in INTERDITS:
            assert not re.search(motif, t), (c, motif, re.search(motif, t).group(0))
        assert '<script src' not in p and 'http://' not in p.replace('http://www.sitemaps.org', '')


def test_balises_comme_au_tennis(tmp_path):
    G = pages(tmp_path)
    for c, p in G.items():
        if not c.endswith('.html'):
            continue
        chemin = '/' + c[:-5]
        assert p.startswith(f'<!doctype html>\n<html lang="{"en" if c.startswith("en/") else "fr"}">')   # 777 : + anglais
        assert p.count('<link rel="canonical"') == 1 and f'<link rel="canonical" href="https://gamesetalgo.com{chemin}">' in p
        assert f'<meta property="og:url" content="https://gamesetalgo.com{chemin}">' in p
        d = re.search(r'<meta name="description" content="([^"]+)">', p)
        assert d and 50 <= len(html.unescape(d.group(1))) <= 260, (c, d and len(d.group(1)))
        assert re.search(r'<title>[^<]{20,140}</title>', p) and p.count('<h1>') == 1
        assert 'noindex' not in p
        # compatible avec la CSP du worker : aucun script exécuté, aucune ressource externe
        p = sans_scripts(p)   # 846 : le script des matchs à venir ; 894 : celui de /basket/comparer et ses données (CSP : inline permis)
        assert not re.search(r'<script(?! type="application/ld\+json")', p) and not re.search(r'(?:src|href)="https?://(?!gamesetalgo\.com)', p)
        assert not re.search(r'\son[a-z]+="', p)
        for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', p, flags=re.S):
            assert json.loads(x)['@context'] == 'https://schema.org'
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', G['basket/match/e2026-5.html'], flags=re.S).group(1))
    assert ld['@type'] == 'SportsEvent' and ld['startDate'] == '2026-12-11T19:00+01:00' and ld['homeTeam']['name'] == 'Real Madrid'
    assert json.loads(re.search(r'ld\+json">(.*?)</script>', G['basket/joueur/nando-de-colo.html'], flags=re.S).group(1))['@type'] == 'Person'
    assert json.loads(re.search(r'ld\+json">(.*?)</script>', G['basket/equipe/euroleague-real-madrid.html'], flags=re.S).group(1))['@type'] == 'SportsTeam'


def test_liens_internes_existent(tmp_path):
    G = pages(tmp_path)
    connus = {'/' + c[:-5] for c in G if c.endswith('.html')} | {'/basket', '/', '/basket?lang=en', '/?lang=en',   # 777 : + anglais
              '/?compte=inscription', '/?compte=connexion', '/?lang=en&amp;compte=inscription', '/?lang=en&amp;compte=connexion'}   # 846
    for c, p in G.items():
        for h in re.findall(r'<a [^>]*href="([^"]+)"', sans_scripts(p)):   # 846
            h = re.sub(r'^(/(?:en/)?basket/comparer)\?.*$', r'\1', h)   # 894 : /basket/comparer?c=E&amp;a=MAD
            assert h in connus, (c, h)


def test_plan_du_site(tmp_path):
    G = pages(tmp_path)
    s = G['sitemap-basket.xml']
    assert s.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
    locs = re.findall(r'<loc>([^<]+)</loc>', s)
    assert sorted(locs) == sorted('https://gamesetalgo.com/' + c[:-5] for c in G if c.endswith('.html'))
    assert len(locs) == len(set(locs)) and all(re.fullmatch(r'20\d\d-\d\d-\d\d', d) and d <= AUJ.isoformat()
                                              for d in re.findall(r'<lastmod>([^<]+)</lastmod>', s))


class Coffre:
    def __init__(self):
        self.o, self.envois = {}, []

    def get(self, k):
        return self.o.get(k)

    def put(self, k, data, content_type='application/octet-stream', **kw):
        assert isinstance(data, bytes)
        self.o[k] = data
        self.envois.append((k, content_type))


def test_envoi_au_coffre_seulement_ce_qui_change(tmp_path):
    G = pages(tmp_path)
    c = Coffre()
    assert P.publier(c, G, journal=lambda *_: None) == len(G)
    assert c.o['site/algo/basket/match/e2026-1.html'].startswith(b'<!doctype html>')
    assert ('site/algo/sitemap-basket.xml', 'application/xml; charset=utf-8') in c.envois
    assert ('site/algo/basket/equipes.html', 'text/html; charset=utf-8') in c.envois
    assert all(k.startswith(('site/algo/basket/', 'site/algo/en/basket/', 'site/algo/sitemap-basket.xml', 'prive/basket/pages.json')) for k, _ in c.envois)   # 777 : + anglais
    c.envois.clear()
    assert P.publier(c, G, journal=lambda *_: None) == 0 and c.envois == []        # rien n'a changé : rien n'est renvoyé
    G2 = dict(G, **{'basket/equipes.html': G['basket/equipes.html'] + '<!-- -->'})
    assert P.publier(c, G2, journal=lambda *_: None) == 1
    assert [k for k, _ in c.envois] == ['site/algo/basket/equipes.html', 'prive/basket/pages.json']


def test_ecriture_locale_et_ligne_de_commande(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv('R2_ACCESS_KEY_ID', raising=False)
    (tmp_path / 'libre.json').write_text(json.dumps(LIBRE), encoding='utf-8')
    (tmp_path / 'suivi.json').write_text(json.dumps(SUIVI), encoding='utf-8')
    monkeypatch.setattr(P, 'saison_en_cours', lambda *_: 2026)
    assert P.main([brut(tmp_path), '--sortie', str(tmp_path / 'sortie'), '--libre', str(tmp_path / 'libre.json'),
                   '--suivi', str(tmp_path / 'suivi.json')]) == 0
    assert (tmp_path / 'sortie' / 'basket' / 'match' / 'e2026-5.html').is_file() and (tmp_path / 'sortie' / 'sitemap-basket.xml').is_file()
    assert 'Pages du basket : 10 matchs, 6 équipes' in capsys.readouterr().out


def test_branchements_worker_et_workflow():
    """Le worker et le workflow sont modifiés par des patchs (PATCHS_766) : appliqués ou non, les ajouts sont là."""
    def avec_patch(chemin, patch):
        s = (R / chemin).read_text(encoding='utf-8')
        f = R / 'PATCHS_766' / patch
        return s + ('\n' + '\n'.join(l[1:] for l in f.read_text(encoding='utf-8').splitlines() if l.startswith('+') and not l.startswith('+++'))
                    if f.is_file() else '')
    w = avec_patch('workers/algo/worker.js', 'worker.js.diff')
    assert 'export const PAGES_BASKET' in w and 'sitemap-basket.xml' in w and "'/basket': 'basket.html'" in w
    m = re.search(r'export const PAGES_BASKET = /(.+?)/;', w)
    regle = re.compile(m.group(1).replace('\\/', '/'))
    for ok in ('/basket/match/e2026-17', '/basket/equipe/euroleague-real-madrid', '/basket/joueur/nando-de-colo', '/basket/equipes'):
        assert regle.match(ok), ok
    for ko in ('/basket', '/basket.json', '/basket/match/../x', '/basket/joueur/A', '/basket/equipe/nba-x', '/basket/match/e2026-17.html'):
        assert not regle.match(ko), ko
    y = avec_patch('.github/workflows/basket_quotidien.yml', 'basket_quotidien.yml.diff')
    assert 'python basket/pages_basket.py basket/brut' in y
    assert y.index('python basket/previsions.py') < y.index('python basket/pages_basket.py')   # après les prévisions (suivi à jour)
    assert '/basket/' in y and '/scripts/r2_io.py' in y                                        # fichiers présents dans la copie partielle
    assert 'git add' not in y[y.index('pages_basket.py'):]                                     # jamais commitées
