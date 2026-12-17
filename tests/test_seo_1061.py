"""1061 (17/12/2026, Lucas : captures Search Console — 21,3 k impressions, 0,4 % de clics, « pacers vs grizzlies »
1 736 impressions et 0 clic, adresses http:// et https://www. dans le rapport) :
  1. une seule adresse officielle : le worker renvoie http://… et www.… en 301 vers https://gamesetalgo.com, avant
     toute autre route (workers/algo/test_seo_1061.mjs, branché dans deploy_algo.yml) ;
  2. des titres que Google n'a pas à couper (environ 60 caractères) et qui commencent comme on cherche :
     « Pacers vs Grizzlies (13/12/2026) : pronostic de l'algo · NBA », « X vs Y prediction today: fair odds & win % »,
     « X – Y : pronostic et résultat (17/12/2026, tennis de table) » ; descriptions d'environ 155 caractères ;
  3. jamais un % ni une cote juste chiffrée dans le titre d'un match à venir ; les mots interdits restent absents.
Sans réseau ; tout est écrit dans tmp_path, jamais dans le dépôt."""
import datetime as dt
import html
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
for d in ('scripts', 'basket', 'basket/nba', 'tennis_de_table', 'badminton', 'tests'):
    sys.path.insert(0, str(R / d))
import pages_seo as PS  # noqa: E402
import pages_nba as N  # noqa: E402
import pages_tt as TT  # noqa: E402
import pages_badminton as BD  # noqa: E402
import test_basket_nba_pages_806 as T806  # noqa: E402 — le jeu de matchs NBA des tests 806 (aucune écriture)

INTERDITS_TITRE = re.compile(r'(?i)march[ée]|pinnacle|\bvalue\b|\bparier\b|\bbet\b|\bbetting\b|bookmaker')


def titre(p):
    return html.unescape(re.search(r'<title>([^<]*)</title>', p).group(1))


def desc(p):
    return html.unescape(re.search(r'name="description" content="([^"]*)"', p).group(1))


# ------------------------------------------------------------------------------------------------ 1. le worker
def test_worker_redirige_http_et_www_avant_tout():
    W = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    i = W.index('async fetch(req, env, ctx) {')
    assert W.index('adresseOfficielle(req, url)', i) < W.index("url.pathname === '/site.json'", i)   # avant toute autre route
    f = W[W.index('export function adresseOfficielle'):]
    f = f[:f.index('\n}\n')]
    assert "req.method !== 'GET' && req.method !== 'HEAD'" in f and 'websocket' in f and "url.protocol === 'https:'" in f
    y = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_seo_1061.mjs' in y and (R / 'workers' / 'algo' / 'test_seo_1061.mjs').exists()
    assert not re.search(r'(?m)^\s*-?\s*name:.*: ', y)                       # un « name: » de workflow sans « : »


# ------------------------------------------------------------------------------------------------ 2. NBA
def test_nba_titres_x_vs_y(tmp_path):
    G = T806.pages(tmp_path)
    fr, en = G['nba/match/lakers-pelicans-2026-12-09.html'], G['en/nba/match/lakers-pelicans-2026-12-09.html']
    assert titre(fr) == "Lakers vs Pelicans (09/12/2026) : pronostic de l'algo · NBA"
    assert titre(en) == 'Lakers vs Pelicans prediction (9 Dec 2026) · NBA algo'
    assert '<h1>Los Angeles Lakers – New Orleans Pelicans : pronostic NBA du 9 décembre 2026</h1>' in html.unescape(fr)   # le h1 ne change pas
    assert desc(fr).startswith('Lakers vs Pelicans, NBA, 9 décembre 2026') and 'gratuit avec un compte' in desc(fr)
    assert desc(en).startswith('Lakers vs Pelicans prediction, NBA') and len(desc(en)) <= N.DESC_MAX
    assert titre(G['nba/match/pelicans-warriors-2026-12-08.html']) == 'Pelicans vs Warriors 119-120 : résultat et stats (08/12/2026)'
    assert titre(G['en/nba/match/pelicans-warriors-2026-12-08.html']) == 'Pelicans vs Warriors 119-120: result and stats (8 Dec 2026)'
    titres = [titre(p) for c, p in G.items() if c.endswith('.html')]
    assert len(titres) == len(set(titres))                                    # aucun titre en double
    for c, p in G.items():
        if '/match/' not in c:
            continue
        assert len(titre(p)) <= N.TITRE_MAX and len(desc(p)) <= N.DESC_MAX, (c, titre(p), desc(p))
        assert not re.search(r'\d\s*%|%\s*\d', titre(p) + desc(p)) and not INTERDITS_TITRE.search(titre(p)), c
        assert re.match(r'^[A-Z0-9][A-Za-z0-9 ]+ vs [A-Z0-9][A-Za-z0-9 ]+', titre(p)), c


def test_nba_pacers_grizzlies_et_noms_longs():
    m = {'dom': 'IND', 'ext': 'MEM', 'date': dt.date(2026, 12, 13), 'pd': 112, 'pe': 104}
    assert N.titre_a_venir(m) == "Pacers vs Grizzlies (13/12/2026) : pronostic de l'algo · NBA"
    assert N.titre_a_venir(m, 'en') == 'Pacers vs Grizzlies prediction (13 Dec 2026) · NBA algo'
    assert N.titre_joue(m, True).startswith('Pacers vs Grizzlies 112-104 : résultat et pronostic')
    long_ = {'dom': 'MIN', 'ext': 'POR', 'date': dt.date(2026, 12, 13), 'pd': 101, 'pe': 99}
    for L in ('fr', 'en'):
        for t in (N.titre_a_venir(long_, L), N.titre_joue(long_, True, L), N.titre_joue(long_, False, L)):
            assert t.startswith('Timberwolves vs Trail Blazers') and len(t) <= N.TITRE_MAX, t
    assert N.ajuster(['x' * 70, 'y' * 80], 62) == 'x' * 70                   # rien ne tient : le plus court


# ------------------------------------------------------------------------------------------------ 3. tennis
def _construire(tmp_path):
    passes = [T_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Nicolas Kicker', 'Carlos Eduardo Lino', 0.7),
              T_m('2026-11-21_aa_cc', '2026-11-21T10:00', 'Nicolas Kicker', 'Eee Fff', 0.4, g='away', score='4-6 5-7')]
    venir = [{'uid': '2026-11-26_kk_ll', 'debut': '2026-11-26T15:00', 'home': 'Nicolas Kicker', 'away': 'Leo Borg', 'tournoi': 'ATP Challenger Test',
              'circuit': 'CH', 'surface': 'Clay', 'meilleur_des': 3, 'p_home': 0.8123, 'cotes_justes': [1.23, 5.32]},
             {'uid': '2026-11-27_kk_mm', 'debut': '2026-11-27T12:00', 'home': 'Nicolas Kicker', 'away': 'Carlos Eduardo Lino',
              'tournoi': 'ATP Challenger Montevideo', 'circuit': 'CH', 'surface': 'Clay', 'meilleur_des': 3, 'p_home': 0.6}]
    PS.construire({'matchs': passes}, str(tmp_path), maintenant='2026-11-26T08:00', bilans={}, donnees={'matchs': venir})
    return lambda rel: (tmp_path / rel).read_text(encoding='utf-8')


def T_m(*a, **k):
    import test_pages_seo as TPS
    return TPS._m(*a, **k)


def test_tennis_prediction_today_et_titres_courts(tmp_path):
    lire = _construire(tmp_path)
    auj_en, auj_fr = lire('en/match/2026-11-26_kk_ll.html'), lire('match/2026-11-26_kk_ll.html')
    assert titre(auj_en).startswith('Nicolas Kicker vs Leo Borg prediction today: fair odds & win %')
    assert titre(auj_fr) == "Pronostic Nicolas Kicker – Leo Borg aujourd'hui : cote juste"   # « : % et cote juste » ne tient plus
    assert PS.T['fr']['venir']['titre'].format(h='A B', a='C D', j="aujourd'hui", t='Doha', y='2026') == "Pronostic A B – C D aujourd'hui : % et cote juste | Doha"
    dem_en, dem_fr = lire('en/match/2026-11-27_kk_mm.html'), lire('match/2026-11-27_kk_mm.html')
    assert titre(dem_en) == 'Nicolas Kicker vs Carlos Eduardo Lino prediction for Nov 27' and 'today' not in titre(dem_en)
    assert titre(dem_fr) == 'Pronostic Nicolas Kicker – Carlos Eduardo Lino du 27 nov.'
    for p in (auj_en, auj_fr, dem_en, dem_fr):                                # à venir : ni %, ni cote juste chiffrée
        assert len(titre(p)) <= PS.TITRE_MAX and len(desc(p)) <= PS.DESC_MAX
        assert not re.search(r'\d\s*%|%\s*\d|(?<![\d.,])\d[.,]\d\d(?!\d)', titre(p) + desc(p)), titre(p)   # ni %, ni cote juste chiffrée
        for fuite in ('81', '1.23', '1,23', '5.32'):
            assert fuite not in titre(p) + desc(p)
    joue_fr, joue_en = lire('match/2026-11-20_aa_bb.html'), lire('en/match/2026-11-20_aa_bb.html')
    assert titre(joue_fr).startswith('Pronostic Nicolas Kicker – Carlos Eduardo Lino : résultat') and len(titre(joue_fr)) <= PS.TITRE_MAX
    assert titre(joue_en).startswith('Nicolas Kicker vs Carlos Eduardo Lino prediction and result') and len(titre(joue_en)) <= PS.TITRE_MAX
    assert 'cote juste 1,43' in desc(joue_fr) and 'fair odds 1.43' in desc(joue_en) and len(desc(joue_fr)) <= PS.DESC_MAX
    # la page du jour : titre inchangé (642), description raccourcie, toujours sans « cote » ni « odds »
    j = lire('en/tennis-predictions-today.html')
    assert titre(j) == 'Tennis predictions today (November 26, 2026): ATP, WTA & Challenger'
    assert desc(j).startswith('Tennis predictions today, November 26, 2026') and len(desc(j)) <= 160
    assert not re.search(r'(?i)cote|odds', desc(j) + desc(lire('tennis-predictions-today.html')))


def test_tennis_titres_courts_sans_mots_interdits():
    for L in ('fr', 'en'):
        for x in PS.T[L]['titres_match_courts'] + PS.T[L]['venir']['titres_courts']:
            assert not INTERDITS_TITRE.search(x) and '{c}' not in x and '{p}' not in x, x
        assert '{c}' in PS.T[L]['desc_match_courte'] and '{c}' not in PS.T[L]['venir']['desc_mini']
    assert PS.ajuster(['abc', 'a'], 2) == 'a' and PS.ajuster(['abc', 'abcd'], 2) == 'abc'


# ------------------------------------------------------------------------------------------------ 4. ping, badminton
def test_ping_badminton_titres_dates_et_courts():
    t = 1797500000                                                           # 17/12/2026, heure de Paris
    venir = {'id': 17714019, 'h': 'Jan Kowalski', 'a': 'Piotr Nowak', 't': t, 'ligue': 'PL', 'tournoi': 'Liga Pro'}
    joue = dict(venir, g=1, p_h=0.62, manches=[[11, 5], [11, 7], [11, 9]], bon=True)
    assert titre(TT.page_a_venir(venir, {}, 'fr')) == 'Jan Kowalski – Piotr Nowak : pronostic (17/12/2026)'
    assert titre(TT.page_a_venir(venir, {}, 'en')) == 'Jan Kowalski vs Piotr Nowak prediction (Dec 17, 2026)'
    assert titre(TT.page_match(joue, {}, None, 'fr')) == 'Jan Kowalski – Piotr Nowak : pronostic et score (17/12/2026)'
    assert titre(TT.page_match(joue, {}, None, 'en')) == 'Jan Kowalski vs Piotr Nowak prediction & result (Dec 17, 2026)'
    court = dict(venir, h='Li Wu', a='Ma Lo')
    assert titre(TT.page_a_venir(court, {}, 'fr')) == 'Li Wu – Ma Lo : pronostic (17/12/2026, tennis de table)'
    assert titre(TT.page_a_venir(dict(venir, h='Li', a='Ma'), {}, 'fr')) == "Li – Ma : pronostic de l'algo (17/12/2026, tennis de table)"
    b = {'id': 17712219, 'h': 'Viktor Axelsen', 'a': 'Shi Yu Qi', 't': t, 'epreuve': 'MS', 'tournoi': 'World Tour Finals'}
    assert titre(BD.page_a_venir(b, {}, 'fr')) == 'Viktor Axelsen – Shi Yu Qi : pronostic (17/12/2026, badminton)'
    assert titre(BD.page_match(dict(b, g=2, p_h=0.55, manches=[[19, 21], [18, 21]], bon=False), {}, None, 'en')).startswith('Viktor Axelsen vs Shi Yu Qi prediction')
    for p in (TT.page_a_venir(venir, {}, 'fr'), TT.page_match(joue, {}, None, 'en'), BD.page_a_venir(b, {}, 'en')):
        assert len(titre(p)) <= TT.TITRE_MAX and not re.search(r'(?i)cote|odds|march[ée]|pinnacle|value', titre(p) + desc(p))
