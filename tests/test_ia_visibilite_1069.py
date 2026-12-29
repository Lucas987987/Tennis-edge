# -*- coding: utf-8 -*-
"""1069 (18/12/2026, Lucas : « être mieux trouvé et cité par les IA (ChatGPT, Claude, Perplexity, Gemini, Copilot) ;
je ne bloque AUCUN robot »). Vérifié ici, sans réseau, dans tmp_path, sans jamais écrire dans le dépôt :
  · robots.txt (workers/algo/worker.js) : les règles d'avant pour « * », un bloc par robot des IA qui les répète toutes,
    une ligne vers /llms.txt ; workers.dev toujours « Disallow: / » ;
  · /llms.txt : format llmstxt.org, liens absolus vers des pages publiques servies par le worker, prix de Plus = celui
    du site (ventes.js), aucun mot interdit, jamais de pronostic ITF ; servi seulement sur gamesetalgo.com ;
  · la page « Notre projet » (algo/apropos.html) : l'encadré « Game Set Algo en bref » écrit en dur (6 à 8 faits),
    données structurées Organization + WebSite (sameAs = ceux de l'accueil), pas de FAQPage (pas de FAQ visible) ;
  · IndexNow : les pages fixes (tennis, foot…) signalées, les pages noindex (seo_qualite, paquet 1065) jamais, ni
    /llms.txt ; le basket, la NBA et le foot filtrent les pages noindex, le ping et le badminton les matchs terminés ;
  · le test du worker est dans le déploiement ; contraintes de algo/index.html inchangées.
"""
import json
import os
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'tests'))
import indexnow as IN  # noqa: E402
import publier_r2 as PR  # noqa: E402
import seo_qualite as SQ  # noqa: E402
from test_publier_r2 import FauxR2, site  # noqa: E402

W = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
A = (R / 'algo' / 'apropos.html').read_text(encoding='utf-8')
I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')
SITE = 'https://gamesetalgo.com'
IA = ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot', 'Claude-SearchBot', 'Claude-User', 'ClaudeBot', 'PerplexityBot',
      'Perplexity-User', 'Google-Extended', 'Applebot', 'Applebot-Extended', 'Bingbot', 'CCBot', 'Meta-ExternalAgent',
      'Bytespider', 'Amazonbot', 'DuckAssistBot', 'MistralAI-User']
INTERDITS = [r'march[ée]', r'pinnacle', r'value', r'parier', r'bookmaker', r'oddspapi', r'closing', r'cl[ôo]ture',
             r'\bodds\b', r'\bmarket']


def llms():
    i = W.index('export const LLMS_TXT = `') + len('export const LLMS_TXT = `')
    return W[i:W.index('`;', i)].replace('${SITE_OFFICIEL}', SITE)


def prix_mois():
    m = re.search(r'export const TARIFS = Object\.freeze\(\{ mois: (\d+)\.(\d+),', V)
    return f'{m.group(1)},{m.group(2)} €'


# ------------------------------------------------------------------------------------------------ robots.txt
def test_robots_un_bloc_par_robot_ia_memes_regles():
    assert "export const ROBOTS_REGLES = ['Allow: /', 'Disallow: /compte/', 'Disallow: /live', 'Disallow: /admin'];" in W
    i = W.index('export const ROBOTS_IA = [')
    liste = re.findall(r"'([^']+)'", W[i:W.index('];', i)])
    assert sorted(liste) == sorted(IA)
    f = W[W.index('export function robotsTxt(officiel) {'):W.index('export const LLMS_TXT')]
    assert "if (!officiel) return 'User-agent: *\\nDisallow: /\\n';" in f                  # workers.dev : fermé à tous
    assert "bloc('*')" in f and 'ROBOTS_IA.map(bloc)' in f and "ROBOTS_REGLES.join('\\n')" in f   # chaque bloc répète tout
    assert '/llms.txt' in f and f.count('Disallow: /\\n') == 1
    for s in ('sitemap.xml', 'sitemap-tt.xml', 'sitemap-bad.xml', 'sitemap-basket.xml', 'sitemap-nba.xml', 'sitemap-foot.xml'):
        assert f"'{s}'" in W[W.index('export const SITEMAPS'):W.index('export function robotsTxt')], s
    assert 'workers/algo/test_ia_visibilite_1069.mjs' in (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')


# ------------------------------------------------------------------------------------------------ /llms.txt
def test_llms_txt_format_et_faits():
    t = llms()
    l = t.split('\n')
    assert l[0] == '# Game Set Algo' and l[1] == '' and l[2].startswith('> ')
    assert len(re.findall(r'^# ', t, re.M)) == 1
    titres = [x for x in l if x.startswith('## ')]
    assert titres == ['## Pages principales', '## Contrôle public', '## Pronostics par sport', "## Open d'Australie 2027", '## Accès', '## English', '## Optional']   # 1159
    liens = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', t)
    assert len(liens) >= 15
    for _, u in liens:
        assert u.startswith(SITE + '/') or u in ('https://x.com/GameSetAlgo', 'https://www.youtube.com/@GameSetAlgo',
                                                 'https://www.instagram.com/gamesetalgo/'), u
    # les réseaux : exactement les liens déjà sur le site (sameAs de l'accueil)
    for u in ('https://x.com/GameSetAlgo', 'https://www.youtube.com/@GameSetAlgo', 'https://www.instagram.com/gamesetalgo/'):
        assert f'({u})' in t and u in I
    # prix de Plus : celui du site, jamais inventé
    assert f'L\'accès Plus ({prix_mois()} par mois)' in t and '€9.99 a month' in t and prix_mois() == '9,99 €'
    assert '(aussi 3 mois ou 1 an)' in t and 'trimestre:' in V and 'annee:' in V
    # faits repris du site
    for f in ('jamais sur des prix extérieurs', '20 000 fois, point par point', 'publié avant le match', 'score de Brier',
              'calibration', 'jamais de pronostic ni de %', 'Joueurs Info Service : 09 74 75 13 13', '18+',
              '20 novembre 2026', '21 octobre 2026', 'EuroLeague', 'NBA', 'Ligue 1', 'tennis de table', 'badminton'):
        assert f in t, f
    assert '09 74 75 13 13' in A and 'joueurs-info-service.fr' in I                       # le site le dit déjà
    bilan = json.loads((R / 'algo' / 'donnees.json').read_text(encoding='utf-8'))['bilan']
    assert bilan['depuis'] == '2026-10-21'                                               # « depuis le 21 octobre 2026 »
    for re_ in INTERDITS + [r'\bparis?\b', r'\bbet\b', r'betting', r'garanti']:
        assert not re.search(re_, t, re.I), re_
    for x in l:
        if 'ITF' in x:
            assert 'jamais de pronostic' in x or 'No forecasts on ITF' in x, x
    assert t.index('## Pages principales') < t.index('## English')                      # français d'abord


def test_llms_txt_pages_servies_par_le_worker():
    """Chaque lien du site vise une page publique que le worker sert (jamais compte, direct, admin ni workers.dev)."""
    for _, u in re.findall(r'\[([^\]]+)\]\(([^)]+)\)', llms()):
        if not u.startswith(SITE):
            continue
        chemin = u[len(SITE):].split('?')[0].split('#')[0] or '/'
        assert not re.search(r'/(compte|live|admin|lab|tableau|prive)(/|$)', chemin), u
        if chemin == '/':
            continue
        nom = chemin.lstrip('/')
        assert (f"'{chemin}'" in W or f"'{nom}'" in W or re.search(r"[\['\s]" + re.escape(nom.split('/')[-1]) + "'", W)
                or chemin.startswith(('/nba/', '/foot/', '/en/foot/'))
                or (chemin.startswith(('/grand-chelem/', '/en/grand-chelem/')) and 'grand-chelem\\/[a-z0-9-]{3,80}(?:\\/[a-z0-9-]{2,90})?' in W)), u   # 1159 : pages de l'Open (PAGES_SEO)
    assert "if (url.pathname === '/llms.txt') return llmsTxt(req, officiel);" in W
    f = W[W.index('export function llmsTxt(req, officiel) {'):]
    f = f[:f.index('\n}\n')]
    assert "status: 404" in f and "'X-Robots-Tag': 'noindex, nofollow'" in f                 # workers.dev : refusé, noindex
    assert "'Content-Type': 'text/plain; charset=utf-8'" in f and "'Cache-Control': 'public, max-age=3600'" in f


# ------------------------------------------------------------------------------------------------ « en bref »
def test_encadre_en_bref_et_donnees_structurees():
    i, j = A.index('<section class="bref" id="en-bref"'), A.index('</section>', A.index('<section class="bref" id="en-bref"'))
    bloc = A[i:j]
    assert i < A.index('<div class="page" id="page">')                                   # en dur, en tête, sans JavaScript
    assert '<h2 id="bref-h">Game Set Algo en bref</h2>' in bloc
    assert 6 <= bloc.count('<li>') <= 8
    for f in ('20 novembre 2026', '21 octobre 2026', 'EuroLeague', 'NBA', 'tennis de table', 'badminton', '20 000 fois',
              'href="/accuracy"', 'href="/bilan-saison"', 'Brier', prix_mois() + ' par mois', 'ITF', 'gratuit'):
        assert f in bloc, f
    # anglais : même contenu, placé et traduit par le script
    assert "const BREF_EN = '<h2 id=\"bref-h\">Game Set Algo at a glance</h2><ul>'" in A and "if (L === 'en') b.innerHTML = BREF_EN;" in A
    k = A.index('const BREF_EN'); en = A[k:A.index('(function(){', k)]
    assert en.count('<li>') == bloc.count('<li>') and '€9.99 a month' in en and 'href="/en/accuracy"' in en
    assert 'ch.after(b)' in A
    # données structurées : Organization + WebSite, sameAs = ceux de l'accueil ; pas de FAQPage (aucune FAQ visible)
    jl = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', A, re.S).group(1))
    types = {n['@type']: n for n in jl['@graph']}
    assert {'Organization', 'WebSite'} <= set(types) and '"FAQPage"' not in A
    acc = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', I, re.S).group(1))
    org_acc = next(n for n in acc['@graph'] if n['@type'] == 'Organization')
    assert types['Organization']['sameAs'] == org_acc['sameAs'] and types['Organization']['@id'] == org_acc['@id']
    assert types['WebSite']['@id'] == 'https://gamesetalgo.com/#site' and types['WebSite']['publisher'] == {'@id': org_acc['@id']}
    assert 'foundingDate' not in A                                                        # aucune date inventée
    # règles de la page publique (tests existants) : aucun mot interdit, aucun nom, aucune adresse e-mail en dur
    for mot in ('marché', 'Pinnacle', 'cote', 'market', 'odds', 'value', 'Lucas'):
        assert mot not in A, mot
    assert not re.search(r'[\w.-]+@[\w-]+\.\w+', A) and A.count('@font-face') == 7


# ------------------------------------------------------------------------------------------------ IndexNow
def test_indexnow_pages_fixes_signalees():
    for rel, u in (('algo/index.html', '/'), ('algo/methode.html', '/methode.html'), ('algo/apropos.html', '/apropos.html'),
                   ('algo/basket.html', '/basket'), ('algo/foot.html', '/foot'), ('algo/tennis-de-table.html', '/tennis-de-table'),
                   ('algo/badminton.html', '/badminton'), ('algo/tennis-predictions-today.html', '/tennis-predictions-today'),
                   ('algo/en/tennis-predictions-today.html', '/en/tennis-predictions-today'), ('algo/accuracy.html', '/accuracy'),
                   ('algo/en/accuracy.html', '/en/accuracy'), ('algo/bilan-saison.html', '/bilan-saison'),
                   ('algo/itf.html', '/itf'), ('algo/resultats-itf.html', '/resultats-itf'), ('algo/top.html', '/top'),
                   ('algo/algo_joueurs.html', '/joueurs-algo')):
        assert IN.url_de(rel) == SITE + u, rel
    # jamais : fichiers, ITF d'un tournoi ou d'un jour (retirés de Google), /llms.txt (pas une page à indexer)
    for rel in ('algo/llms.txt', 'algo/itf/tournoi/x.html', 'algo/itf/jour/2026-12-01.html', 'algo/foot.json', 'algo/tops.json',
                'algo/en/tennis-predictions-today.json'):
        assert IN.url_de(rel) is None, rel


def test_indexnow_jamais_une_page_noindex(tmp_path):
    bon = '<html><head><link rel="canonical" href="x"></head><body>ok</body></html>'
    site(str(tmp_path), {'algo/index.html': bon, 'algo/joueur/aaa.html': bon,
                         'algo/joueur/mince.html': SQ.marquer_noindex(bon), 'algo/en/match/m1.html': SQ.marquer_noindex(bon),
                         'algo/accuracy.html': bon, 'algo/site.json': '{}'})
    rels = ['algo/index.html', 'algo/joueur/aaa.html', 'algo/joueur/mince.html', 'algo/en/match/m1.html', 'algo/accuracy.html', 'algo/site.json']
    assert IN.a_signaler(str(tmp_path), rels) == [SITE + '/', SITE + '/accuracy', SITE + '/joueur/aaa']
    assert IN.indexable_fichier(str(tmp_path / 'absent.html'))                           # illisible : comme avant
    liste = tmp_path / 'urls.txt'
    PR.envoyer(FauxR2(), str(tmp_path), journal=lambda *_: None, urls_indexnow=str(liste))
    assert liste.read_text().split() == [SITE + '/', SITE + '/accuracy', SITE + '/joueur/aaa']


def test_indexnow_basket_nba_foot_sans_noindex():
    import pages_basket as PB
    bon = '<html><head></head><body>page</body></html>'
    pages = {'basket/matchs.html': bon, 'basket/joueur/mince.html': SQ.marquer_noindex(bon),
             'en/basket/joueur/mince.html': SQ.marquer_noindex(bon), 'basket/equipe/euroleague-x.html': bon, 'sitemap-basket.xml': '<x/>'}
    vus = []
    PB.signaler_indexnow(list(pages), journal=lambda *_: None, envoyer=lambda u: vus.append(u) or [200], pages=pages)
    assert sorted(vus[0]) == [SITE + '/basket/equipe/euroleague-x', SITE + '/basket/matchs']
    vus.clear()                                                                          # sans pages : comme avant
    PB.signaler_indexnow(list(pages), journal=lambda *_: None, envoyer=lambda u: vus.append(u) or [200])
    assert len(vus[0]) == 4
    nba = (R / 'basket' / 'nba' / 'pages_nba.py').read_text(encoding='utf-8')
    assert 'return P.signaler_indexnow(modifiees, journal, envoyer, racine=RACINE, pages=pages)' in nba
    assert 'signaler_indexnow(modifiees, pages=pages)' in nba
    assert 'signaler_indexnow(modifiees, pages=pages)' in (R / 'basket' / 'pages_basket.py').read_text(encoding='utf-8')
    assert 'PB.signaler_indexnow(modifiees, racine="foot", pages=pages)' in (R / 'foot' / 'pages_foot.py').read_text(encoding='utf-8')
    # 1111 (22/12/2026) : R4 réécrite — un match terminé de ping ou de badminton est signalé seulement si sa page passe la
    # règle des faits (ix = match_indexable(...)) ; sans faits, jamais (indexable sans faits : False)
    for f, fam in (('tennis_de_table/pages_tt.py', 'tt_match_fini'), ('badminton/pages_badminton.py', 'bad_match_fini')):
        s = (R / f).read_text(encoding='utf-8')
        i = s.index("        if ix:\n")
        assert s[i:i + 200].count("/match/{x['id']}") == 1, f
        assert "ix = match_indexable(x, J, T)" in s[:i]
        assert not SQ.indexable(fam)                                                     # sans faits : jamais signalé


# ------------------------------------------------------------------------------------------------ garde-fous
def test_contraintes_du_depot():
    assert I.count('href="methode.html"') == 2 and 'capture' not in I
    for f in os.listdir(R / '.github' / 'workflows'):
        if f.endswith(('.yml', '.yaml')):
            for ligne in (R / '.github' / 'workflows' / f).read_text(encoding='utf-8').splitlines():
                m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', ligne)
                assert not m or ': ' not in m.group(1).split(' #')[0], (f, ligne)
    # aucun plafond relevé, aucune page nouvelle (garde-fou anti-vague du paquet 1065)
    assert SQ.PLAFONDS['tennis_face'] == 200 and SQ.SEUIL_TEXTE == 600
