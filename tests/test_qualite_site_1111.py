"""1111 (22/12/2026, Lucas : « Fais preuve d'autonomie et de rigueur pour que le site soit de meilleure qualité et
SIMPLE » ; Search Console : les matchs terminés de ping et de badminton ramenaient le plus de clics après l'accueil).

Vérifié ici, sans réseau, dans tmp_path (rien n'est écrit dans le dépôt) :
  — liens internes : chaque lien des pages fixes (algo/*.html) et des pages ping / badminton construites mène à une
    adresse que le worker sert (sinon : 404) ; /foot/radar (page publique du 1102, liée partout) est servie ;
  — canonical : toujours https://gamesetalgo.com (jamais www), www et http redirigés en 301 ; /en/top et
    /en/joueurs-algo ont leur propre adresse canonique ;
  — règle R4 réécrite (scripts/seo_qualite.py) : un match terminé de ping ou de badminton est indexé seulement avec score
    détaillé + % de l'algo d'avant-match + un bloc de faits + corps utile suffisant, mesurés sur sa page réelle ; sinon
    noindex ; aucune page des plans en noindex, chaque page indexable de match dans le plan ;
  — aucun mot interdit sur les pages publiques modifiées ; règles d'algo/index.html (methode.html deux fois, jamais
    « capture ») ; les moteurs de recherche voient les pages fixes en français (adresse canonique française).
"""
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
for d in ('scripts', 'tennis_de_table', 'badminton'):
    sys.path.insert(0, str(R / d))
import seo_qualite as SQ  # noqa: E402
import pages_tt  # noqa: E402
import pages_badminton  # noqa: E402

NODE = shutil.which('node')
WORKER = R / 'workers' / 'algo' / 'worker.js'
FIXES = ('index', 'basket', 'foot', 'tennis-de-table', 'badminton', 'methode', 'apropos', 'arena', 'top', 'algo_joueurs')
MODIFIEES = ('tennis-de-table', 'badminton', 'methode', 'apropos', 'arena', 'top', 'algo_joueurs', 'foot', 'index')
INTERDITS = ('marché', 'pinnacle', 'oddspapi', 'leovegas', '4casters')
INTERDITS_PAGES = ('marché', 'pinnacle', 'cote', 'odds', 'value', 'clôture', 'closing', 'bookmaker', 'conseil de pari :',
                   'workers.dev', 'github', 'fiabilit')


class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, data, content_type=None):
        self.d[k] = data


def _m(i, h, a, g, t, manches=True, **x):
    man = ([[11, 5], [9, 11], [11, 7], [11, 9]] if g == 1 else [[5, 11], [11, 9], [7, 11], [9, 11]]) if manches else []
    return {'id': i, 'ligue': 'Poland', 't': t, 'tournoi': 'Liga Pro, MS', 'h': h, 'a': a, 'g': g, 'p_h': 0.61,
            'bon': g == 1, 'manches': man, 'juge': True, 'statut': 'termine', **x}


T0 = int(dt.datetime(2026, 12, 20, 10, tzinfo=dt.timezone.utc).timestamp())
NOW = dt.datetime(2026, 12, 22, 12, tzinfo=dt.timezone.utc)


def _publier(P):
    """Un passage avec : deux habitués (bloc de faits), un match sans manches, un match de deux inconnus."""
    cf = Coffre()
    L = [_m(100 + k, 'Jan Kowalski', 'Adam Nowak', 1 + k % 2, T0 + 900 * k) for k in range(5)]
    L += [_m(200, 'Jan Kowalski', 'Adam Nowak', 1, T0 + 9000, manches=False)]       # score sans manches : retiré
    L += [_m(300, 'Inconnu Un', 'Inconnu Deux', 1, T0 + 9900)]                        # aucun fait de plus : retiré
    P.publier(cf, L, NOW, None, journal=lambda *_: None)
    return cf


def _routes(chemins):
    """Les adresses que le worker ne sert pas (lu par node dans worker.js, sans réseau)."""
    js = ("import fs from 'node:fs';const W=await import(process.argv[1]);const L=JSON.parse(fs.readFileSync(0,'utf8'));"
          "const ok=p=>(p in W.PUBLICS)||(p in W.INDEX_SEO)||W.PAGES_SEO.test(p)||W.PAGES_BASKET.test(p)||W.PAGES_NBA.test(p)"
          "||W.PAGES_FOOT.test(p)||W.EMPREINTES.test(p)||W.MASCOTTE.test(p)||W.PARTAGE_IMG.test(p)"
          "||/^\\/(compte|live|stats|recherche|bc|pm|dc|polices|sceaux)(\\/|$)/.test(p);"
          "console.log(JSON.stringify(L.filter(p=>!ok(p))));")
    r = subprocess.run([NODE, '--input-type=module', '-e', js, str(WORKER)], input=json.dumps(sorted(chemins)),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def _liens(h):
    out = set()
    for href in re.findall(r'href="([^"#]+)', h):
        u = href.replace('&amp;', '&')
        if '${' in u or not (u.startswith('/') or u.startswith('https://gamesetalgo.com')):
            continue
        out.add(re.sub(r'^https://gamesetalgo\.com', '', u).split('?')[0] or '/')
    return out


# ------------------------------------------------------------------------------------------------ R4 réécrite
def test_regle_r4_ecrite_et_mesuree():
    src = (R / 'scripts' / 'seo_qualite.py').read_text(encoding='utf-8')
    assert '1111' in src and 'faits_match_fini' in src and "RÉÉCRITE le 22/12/2026" in src
    assert 'tt_match_fini' not in SQ.TYPES_RETIRES and SQ.TYPES_FAITS == {'tt_match_fini', 'bad_match_fini'}
    assert not SQ.indexable('tt_match_fini') and not SQ.indexable('bad_match_fini')          # sans faits : retiré
    page = ('<body><div class="panel"><p data-fait="score"><b>Résultat :</b> A bat B 3-1 (11-5, 9-11, 11-7, 11-9).</p>'
            '<p data-fait="algo"><b>L\'algo avant le match :</b> A gagnant à 61 %.</p></div>'
            '<div class="panel" data-fait="bloc"><ul><li>A : 12 matchs suivis, 8 victoires ; l\'algo a trouvé le vainqueur 9 fois '
            'sur 12.</li></ul></div><p>' + 'x' * 600 + '</p></body>')
    f = SQ.faits_match_fini(page)
    assert f['manches'] == 4 and f['pct'] and f['blocs'] == 1 and f['texte'] >= SQ.SEUIL_TEXTE
    assert SQ.indexable('tt_match_fini', f)
    assert not SQ.indexable('tt_match_fini', SQ.faits_match_fini(page.replace(' (11-5, 9-11, 11-7, 11-9)', '')))
    assert not SQ.indexable('bad_match_fini', SQ.faits_match_fini(page.replace(' data-fait="bloc"', '')))
    assert not SQ.indexable('bad_match_fini', SQ.faits_match_fini(page.replace('x' * 600, '')))
    assert SQ.PLAFONDS['tt_match_fini'] == 30 and SQ.PLAFONDS['bad_match_fini'] == 30      # 1125 : le grand tri


@pytest.mark.parametrize('P', [pages_tt, pages_badminton], ids=['tt', 'bad'])
def test_matchs_termines_indexables_selon_la_regle(P):
    cf = _publier(P)
    plan = cf.d[P.CLE_SITEMAP].decode()
    adresses = set(SQ.adresses_du_plan(plan))
    vus = {'index': 0, 'noindex': 0}
    for k, v in cf.d.items():
        if '/match/' not in k or not k.endswith('.html'):
            continue
        h = v.decode()
        chemin = '/' + k[len('site/algo/'):-5]
        fr = h if '/en/' not in k else cf.d[k.replace('site/algo/en/', 'site/algo/')].decode()
        attendu = SQ.indexable('tt_match_fini', SQ.faits_match_fini(fr))      # la règle, sur la page française réelle
        assert SQ.est_noindex(h) == (not attendu), k
        assert (chemin in adresses) == attendu, k                             # indexable ⇔ dans le plan
        vus['index' if attendu else 'noindex'] += 1
    assert vus == {'index': 10, 'noindex': 4}                                 # 5 matchs × 2 langues ; 2 × 2 retirés
    assert SQ.est_noindex(cf.d[f'{P.PREFIXE}match/200.html'].decode())       # sans manches
    assert SQ.est_noindex(cf.d[f'{P.PREFIXE}match/300.html'].decode())       # aucun fait de plus
    assert 'data-fait="bloc"' in cf.d[f'{P.PREFIXE}match/104.html'].decode()
    for u in adresses:                                                       # aucune page des plans en noindex
        c = 'site/algo' + u + '.html'
        if c in cf.d:
            assert not SQ.est_noindex(cf.d[c].decode()), u
    E = json.loads(cf.d[P.CLE_ETAT])
    assert {m['id']: bool(m.get('ix')) for m in E['matchs']} == {100: True, 101: True, 102: True, 103: True, 104: True,
                                                                  200: False, 300: False}


@pytest.mark.parametrize('P', [pages_tt, pages_badminton], ids=['tt', 'bad'])
def test_pages_ping_badminton_propres(P):
    cf = _publier(P)
    for k, v in cf.d.items():
        if not k.endswith('.html'):
            continue
        h = v.decode()
        bas = h.lower()
        for w in INTERDITS_PAGES:
            assert w not in bas, (k, w)
        assert 'undefined' not in h and 'NaN' not in h and '>None' not in h and ' 0-0.' not in h, k
        c = re.search(r'<link rel="canonical" href="([^"]+)"', h)
        assert c and c.group(1).startswith('https://gamesetalgo.com/') and 'www.' not in c.group(1), k
    h = cf.d[f'{P.PREFIXE}match/104.html'].decode()
    assert 'Leurs autres face-à-face suivis : 5' in h and 'Jan Kowalski gagne.' in h and '(tennis, ping-pong, badminton)' not in h
    assert h.count('Les joueurs :') == 0                                    # le bloc porte déjà les liens des joueurs
    assert 'Les joueurs :' in cf.d[f'{P.PREFIXE}match/300.html'].decode()   # sans bloc : la ligne d'avant


@pytest.mark.skipif(not NODE, reason='node absent')
def test_liens_internes_servis_par_le_worker():
    chemins = set()
    for f in FIXES:
        chemins |= _liens((R / 'algo' / f'{f}.html').read_text(encoding='utf-8'))
    for P in (pages_tt, pages_badminton):
        cf = _publier(P)
        for k, v in cf.d.items():
            if k.endswith('.html'):
                chemins |= _liens(v.decode())
    chemins |= {'/foot/radar', '/en/foot/radar', '/en/top', '/en/joueurs-algo'}
    # servies par des routes à part du worker (vérifiées par leurs propres tests) : étude, widget, radar privé
    a_part = {'/etudes/kalshi', '/integrer', '/en/integrer', '/widget', '/foot/radar_prive'}
    assert sorted(set(_routes(chemins)) - a_part) == []


@pytest.mark.skipif(not NODE, reason='node absent')
def test_worker_www_canonical_et_pages_anglaises(tmp_path):
    w = WORKER.read_text(encoding='utf-8')
    assert "radar)$/;   // 1111" in w
    top = (R / 'algo' / 'top.html').read_text(encoding='utf-8')
    (tmp_path / 'top.html').write_text(top, encoding='utf-8')
    js = ("const W=await import(process.argv[1]);const fs=await import('node:fs');const top=fs.readFileSync(process.argv[2],'utf8');"
          "const env={COFFRE:{get:async k=>k==='site/algo/top.html'?{body:top,size:top.length}:null}};const out={};"
          "for(const c of ['/top','/en/top']){const r=await W.publique(new Request('https://gamesetalgo.com'+c),c,env);"
          "const t=await r.text();out[c]=[r.status,(t.match(/<link rel=\"canonical\" href=\"([^\"]+)\"/)||[])[1],(t.match(/<html lang=\"(..)\"/)||[])[1]];}"
          "for(const u of ['https://www.gamesetalgo.com/tennis-de-table/match/1?x=1','http://gamesetalgo.com/basket'])"
          "out[u]=W.adresseOfficielle(new Request(u),new URL(u));"
          "out.radar=[W.PAGES_FOOT.test('/foot/radar'),W.PAGES_FOOT.test('/en/foot/radar'),W.PAGES_FOOT.test('/foot/radar/x')];"
          "console.log(JSON.stringify(out));")
    r = subprocess.run([NODE, '--input-type=module', '-e', js, str(WORKER), str(tmp_path / 'top.html')],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout.strip().splitlines()[-1])
    assert o['/top'] == [200, 'https://gamesetalgo.com/top', 'fr']
    assert o['/en/top'] == [200, 'https://gamesetalgo.com/en/top', 'en']
    assert o['https://www.gamesetalgo.com/tennis-de-table/match/1?x=1'] == 'https://gamesetalgo.com/tennis-de-table/match/1?x=1'
    assert o['http://gamesetalgo.com/basket'] == 'https://gamesetalgo.com/basket'
    assert o['radar'] == [True, True, False]


def test_canonical_sans_www_partout():
    for f in FIXES:
        h = (R / 'algo' / f'{f}.html').read_text(encoding='utf-8')
        c = re.findall(r'<link rel="canonical" href="([^"]+)"', h)
        assert len(c) == 1 and c[0].startswith('https://gamesetalgo.com/') and 'www.' not in c[0], f
    for f in ('scripts/pages_seo.py', 'basket/pages_basket.py', 'foot/pages_foot.py', 'tennis_de_table/pages_tt.py',
              'badminton/pages_badminton.py'):
        s = (R / f).read_text(encoding='utf-8')
        assert re.search(r'''^SITE = ["']https://gamesetalgo\.com["']$''', s, re.M), f
        assert 'www.gamesetalgo' not in s, f


def test_pages_fixes_modifiees_et_regles_index():
    for f in MODIFIEES:
        bas = (R / 'algo' / f'{f}.html').read_text(encoding='utf-8').lower()
        for w in INTERDITS:
            assert w not in bas, (f, w)
    i = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert i.count('href="methode.html"') == 2 and 'capture' not in i
    # les moteurs de recherche voient les pages fixes en français (leur adresse canonique est française)
    for f in ('tennis-de-table', 'badminton', 'methode', 'apropos', 'top', 'algo_joueurs', 'arena', 'foot', 'basket', 'index'):
        assert 'bot|crawler|spider|Google-InspectionTool' in (R / 'algo' / f'{f}.html').read_text(encoding='utf-8'), f
    for f in ('tennis-de-table', 'badminton'):
        h = (R / 'algo' / f'{f}.html').read_text(encoding='utf-8')
        assert re.search(r'<p class="sous" id="sous">Le % de victoire[^<]{40,}</p>', h), f    # texte lisible sans script
        assert 'id="b-fav" type="button" aria-pressed="false" hidden' in h and '.panel:empty{display:none}' in h
    for f in ('methode', 'apropos', 'top'):                                       # vert lisible en thème clair
        h = (R / 'algo' / f'{f}.html').read_text(encoding='utf-8')
        assert '--ball:#587700' in h and '--ball:#6F9500' not in h, f
