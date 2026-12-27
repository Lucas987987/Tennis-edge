"""1112 (22/12/2026, Lucas : « Oui fais-le ») — les pages de l'APPLI en anglais à leur adresse propre (/en/, /en/basket,
/en/foot, /en/tennis-de-table, /en/badminton, /en/methode, /en/apropos, /en/top, /en/joueurs-algo, /en/arena).

Vérifié ici, sans réseau, dans tmp_path (rien n'est écrit dans le dépôt), horloge fixée :
  — plan du site (scripts/pages_seo.py) : les adresses anglaises de l'appli y sont (APPLI_PLAN), jamais /en/recherche, et
    aucune page du plan n'est en noindex — ni la page française (fichier du dépôt), ni la version anglaise que sert le
    worker (versionAnglaise, lancé par node) ;
  — chaque page française de l'appli déclare hreflang fr / en / x-default vers les adresses propres (plus de ?lang=) ;
  — robots.txt n'écarte pas /en/ ; llms.txt donne les adresses anglaises propres ;
  — le worker : APPLI_EN = les adresses servies, redirection ?lang=en en 301 (paramètres gardés), entonnoir (1108)
    appelé seulement sur la page d'arrivée (une 301 n'est jamais comptée) ;
  — le test node du worker est lancé par le déploiement, sans lire de fichier hors de la copie partielle (1080).
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as PS  # noqa: E402
import seo_qualite as SQ  # noqa: E402

NODE = shutil.which('node')
WORKER = R / 'workers' / 'algo' / 'worker.js'
W = WORKER.read_text(encoding='utf-8')
SITE = 'https://gamesetalgo.com'
# adresse anglaise → (fichier, adresse française canonique)
PAIRES = {'/en/': ('index', '/'), '/en/basket': ('basket', '/basket'), '/en/foot': ('foot', '/foot'),
          '/en/tennis-de-table': ('tennis-de-table', '/tennis-de-table'), '/en/badminton': ('badminton', '/badminton'),
          '/en/methode': ('methode', '/methode.html'), '/en/apropos': ('apropos', '/apropos.html'), '/en/top': ('top', '/top'),
          '/en/joueurs-algo': ('algo_joueurs', '/joueurs-algo'), '/en/arena': ('arena', '/arena'),
          '/en/ticket': ('ticket', '/ticket'), '/en/pourquoi-plus': ('pourquoi-plus', '/pourquoi-plus')}   # 1129


def _page(f):
    return (R / 'algo' / f'{f}.html').read_text(encoding='utf-8')


def _m(uid, debut, h, a, p):
    return {'uid': uid, 'debut': debut, 'home': h, 'away': a, 'tournoi': 'ATP Challenger Test', 'circuit': 'CH', 'surface': 'Clay',
            'premier': {'combinaison': {'p_home': p}}, 'reel': {'gagnant': 'home', 'score': '6-4 6-3', 'sets': '2-0'}}


def _versions_anglaises(chemins):
    """Le HTML que le worker sert à chaque adresse anglaise (versionAnglaise sur le fichier du dépôt), par node."""
    js = ("import fs from 'node:fs';const W=await import(process.argv[1]);const L=JSON.parse(fs.readFileSync(0,'utf8'));const o={};"
          "for(const [c,f] of L)o[c]=W.versionAnglaise(fs.readFileSync(f,'utf8'),c);console.log(JSON.stringify(o));")
    entree = json.dumps([[c, str(R / 'algo' / f'{PAIRES[c][0]}.html')] for c in chemins])
    r = subprocess.run([NODE, '--input-type=module', '-e', js, str(WORKER)], input=entree, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_plan_du_site_avec_les_adresses_anglaises(tmp_path):
    assert set(PS.APPLI_PLAN) >= {'/en/', '/en/methode', '/en/apropos', '/en/tennis-de-table', '/en/badminton', '/en/basket', '/en/foot', '/en/arena'}
    assert '/en/recherche' not in PS.APPLI_PLAN and '/recherche' not in PS.APPLI_PLAN
    doc = {'matchs': [_m('2026-12-1%d_aaa_bbb' % k, '2026-12-1%dT10:00' % k, 'Aaa Bbb', 'Ccc Ddd', 0.6) for k in range(3)]}
    PS.construire(doc, str(tmp_path / 'site'), maintenant='2026-12-22T12:00')
    plan = SQ.adresses_du_plan((tmp_path / 'site' / 'sitemap.xml').read_text(encoding='utf-8'))
    assert len(plan) == len(set(plan))                                        # aucune adresse en double
    for c in PS.APPLI_PLAN + ('/', '/methode.html', '/apropos.html', '/basket', '/top', '/en/top', '/joueurs-algo', '/en/joueurs-algo'):
        assert c in plan, c
    assert not any('lang=' in c for c in plan)
    # aucune page de l'appli du plan en noindex : la française (fichier du dépôt) et l'anglaise (servie par le worker)
    francaises = {fr: f for f, fr in PAIRES.values()}
    for c in plan:
        if c in francaises:
            assert not SQ.est_noindex(_page(francaises[c])), c
    if NODE:
        en = _versions_anglaises([c for c in plan if c in PAIRES])
        assert set(en) == {c for c in plan if c in PAIRES}
        for c, h in en.items():
            assert not SQ.est_noindex(h), c
            assert f'<link rel="canonical" href="{SITE}{c}">' in h and '<html lang="en"' in h, c


def test_hreflang_reciproques_dans_les_pages_francaises():
    for en, (f, fr) in PAIRES.items():
        h = _page(f)
        alt = dict(re.findall(r'<link rel="alternate" hreflang="([a-zA-Z-]+)" href="([^"]+)">', h))
        assert alt == {'fr': SITE + fr, 'en': SITE + en, 'x-default': SITE + fr}, f
        assert re.findall(r'<link rel="canonical" href="([^"]+)">', h) == [SITE + fr], f       # la page française : inchangée
        assert '?lang=' not in ''.join(alt.values()), f


@pytest.mark.skipif(not NODE, reason='node absent')
def test_versions_anglaises_reciproques_et_en_anglais():
    en = _versions_anglaises(list(PAIRES))
    for c, h in en.items():
        f, fr = PAIRES[c]
        alt = dict(re.findall(r'<link rel="alternate" hreflang="([a-zA-Z-]+)" href="([^"]+)">', h))
        assert alt == {'fr': SITE + fr, 'en': SITE + c, 'x-default': SITE + fr}, c
        assert re.findall(r'<link rel="canonical" href="([^"]+)">', h) == [SITE + c], c
        assert '<html lang="en"' in h and '<html lang="fr"' not in h, c
        tete = h[:h.index('</head>')]
        titre = re.search(r'<title>([^<]*)</title>', tete).group(1)
        assert titre != re.search(r'<title>([^<]*)</title>', _page(f)).group(1), c
        for w in ('marché', 'pinnacle', 'oddspapi', ' odds', 'bookmaker', 'closing'):
            assert w not in titre.lower(), (c, w)


def test_robots_et_llms_pour_l_anglais():
    r = W[W.index('export function robotsTxt(officiel) {'):W.index('export const LLMS_TXT')]
    assert "'Allow: /'" in W and 'Disallow: /en' not in r
    i = W.index('export const LLMS_TXT = `') + len('export const LLMS_TXT = `')
    t = W[i:W.index('`;', i)]
    for c in ('/en/', '/en/methode', '/en/apropos', '/en/basket', '/en/foot', '/en/tennis-de-table', '/en/badminton'):
        assert '(${SITE_OFFICIEL}' + c + ')' in t, c
    assert 'lang=en' not in t
    for w in ('marché', 'pinnacle', 'value', 'odds', 'closing', 'oddspapi', 'bookmaker'):
        assert w not in t.lower(), w


def test_worker_redirection_et_entonnoir():
    assert 'export const APPLI_EN = Object.freeze({' in W and 'export function redirectionLangue(url)' in W
    for c in PAIRES:
        assert f"'{c}': {{ f: '{PAIRES[c][0]}.html'" in W, c
    # la redirection de langue passe AVANT finPage (1108) : une 301 n'est jamais comptée ; seule la page d'arrivée l'est
    f = W[W.index('async fetch(req, env, ctx) {'):]
    assert f.index('const versLangue = officiel ? redirectionLangue(url) : null;') < f.index('return finPage(req, url, env, ctx, await publiqueOuManifeste(')
    assert 'status: 301' in f[f.index('const versLangue'):f.index('const versLangue') + 300]
    # les fichiers lus en chemin relatif sous /en/ suivent la même route, réécrits avant toute autre route
    assert f.index('const sousEn = fichierSousEn(url.pathname);') < f.index("if (url.pathname === '/site.json'")
    # /en/basket et /en/foot ne redirigent plus vers ?lang=en (777, 955) : ce sont les adresses propres
    assert "Location: '/basket?lang=en'" not in W and "Location: '/foot?lang=en'" not in W
    e = (R / 'workers' / 'algo' / 'entonnoir.js').read_text(encoding='utf-8')
    assert "r.status < 200 || r.status >= 300" in e                           # finPage ne compte qu'une page en 2xx


def test_test_node_lance_par_le_deploiement():
    y = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_anglais_appli_1112.mjs' in y
    t = (R / 'workers' / 'algo' / 'test_anglais_appli_1112.mjs').read_text(encoding='utf-8')
    assert '.yml' not in t                                                    # 1080 : aucun workflow lu par le test
    assert re.findall(r"new URL\(`\.\./\.\./(\w+)/", t) == ['algo']          # seulement algo/*.html, copiés par le déploiement
