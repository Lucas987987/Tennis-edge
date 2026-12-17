"""806 : pages Google de la NBA (basket/nba/pages_nba.py) — une page par match, équipe et joueur de la saison, en
français (/nba/…) et en anglais (/en/nba/…) ; rien d'un calcul sur un match à venir (ni %, ni score attendu) ; mots
interdits absents ; pas de match des étoiles ; adresses uniques ; plan du site ; envoi au coffre ; branchements.
Sans réseau."""
import datetime as dt
import gzip
import html
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import pages_basket as P  # noqa: E402
import pages_nba as N  # noqa: E402

MAINTENANT = dt.datetime(2026, 12, 8, 12, 40, tzinfo=dt.timezone.utc)
INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bpari\b', r'\bparis\b', r'(?i)\bpari(?:er|eurs?|ez|ons)\b', r'(?i)\bmarch[ée]s?\b',
             r'(?i)\bmarkets?\b', r'(?i)\bpinnacle\b', r'(?i)\bvalue\b', r'(?i)\bbookmakers?\b', r'(?i)\bmises?\b',
             r'(?i)\bodds\b', r'(?i)\bbets?\b', r'(?i)\bbetting\b', r'(?i)\bbettors?\b', r'(?i)\bwagers?\b', r'(?i)\bstakes?\b')


def ligne(pid, nom, mn, pts, reb=4, ast=3, titulaire=1):
    # [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]
    return [pid, nom, titulaire, mn, pts, 8, 16, 2, 5, 4, 5, 1, reb - 1, reb, ast, 1, 1, 2, 3, 5]


def match(date, dom, ext, pd_, pe, k=0, **kw):
    return {'date': date, 'type': 'reguliere', 'dom': dom, 'ext': ext, 'pd': pd_, 'pe': pe, 'prol': 0,
            'joueurs': {dom: [ligne('101', 'Zion Williamson', 30 + k, 22 + k, 7, 4), ligne('102', 'Jordan Poole', 20, 12),
                              ligne('109', 'Sur Le Banc', 0, 0, 1, 1, 0)] if dom == 'NO' else [ligne('3' + dom, 'Joueur ' + dom, 28, 18)],
                        ext: [ligne('101', 'Zion Williamson', 30 + k, 22 + k, 7, 4), ligne('102', 'Jordan Poole', 20, 12)] if ext == 'NO'
                        else [ligne('201', 'Stephen Curry', 31, 47, 2, 3), ligne('202', 'Draymond Green', 26, 5, 10, 9)] if ext == 'GS'
                        else [ligne('3' + ext, 'Joueur ' + ext, 28, 18)]},
            'absents': {}, 'blesses': {}, **kw}


MATCHS = {
    '401000001': match('2026-10-21T23:30Z', 'NO', 'LAL', 110, 101, 0),
    '401000002': match('2026-10-24T00:00Z', 'BOS', 'NO', 120, 99, 1),
    '401000003': match('2026-11-02T01:00Z', 'NO', 'SA', 105, 104, 2),
    '401000004': match('2026-11-10T01:00Z', 'NO', 'NY', 131, 129, 3, prol=2),
    '401000005': match('2026-11-20T03:30Z', 'LAL', 'NO', 100, 111, 4),
    '401000006': match('2026-12-08T01:00Z', 'NO', 'GS', 119, 120, 5),            # le 7 au soir là-bas : le 8, 2 h 00, à Paris
    '401000007': match('2026-11-15T20:00Z', 'BOS', 'NY', 108, 99),
    '401000090': {**match('2027-02-15T01:00Z', 'EAST', 'WEST', 180, 175), 'etoiles': True},   # match des étoiles : jamais de page
    '401000091': match('2026-11-30T01:00Z', 'NO', 'XYZ', 100, 90),                 # hors des 30 franchises
    '401000092': match('2026-11-30T01:00Z', 'SA', 'NY', 100, 100),                 # score impossible
}
# l'affiche d'un match à venir telle que la collecte l'écrit ; on y ajoute, par erreur volontaire, un % (61.7), un score
# attendu (147-139) et des joueurs : rien de cela ne doit sortir sur une page
A_VENIR = {'du': '2026-12-08', 'au': '2026-12-10', 'matchs': [
    {'id': '401000010', 'date': '2026-12-09T00:30Z', 'dom': 'LAL', 'ext': 'NO', 'saison': 2026, 'type': 'reguliere', 'etoiles': False,
     'p_dom': 61.7, 'score_dom': 147, 'score_ext': 139, 'joueurs': {'dom': [{'nom': 'Fantome Secret', 's': {'points': [43.9]}}]}},
    {'id': '401000011', 'date': '2026-12-10T03:00Z', 'dom': 'GS', 'ext': 'BOS', 'saison': 2026, 'type': 'reguliere', 'etoiles': False, 'p_dom': 73.4},
    {'id': '401000012', 'date': '2026-12-10T01:00Z', 'dom': 'EAST', 'ext': 'WEST', 'saison': 2026, 'type': 'reguliere', 'etoiles': True},
    {'id': '401000013', 'date': '2026-12-09T01:00Z', 'dom': 'DEN', 'ext': 'UTAH', 'saison': 2026, 'type': 'reguliere', 'etoiles': True},
    {'id': '401000006', 'date': '2026-12-08T01:00Z', 'dom': 'NO', 'ext': 'GS', 'saison': 2026, 'type': 'reguliere', 'etoiles': False},   # déjà joué
    {'id': '401000014', 'date': '2026-12-01T01:00Z', 'dom': 'SA', 'ext': 'NY', 'saison': 2026, 'type': 'reguliere', 'etoiles': False},   # périmé
]}


def brut(tmp_path):
    d = tmp_path / 'brut'
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2026, 'matchs': MATCHS}, f)
    with gzip.open(d / 'NBA2025.json.gz', 'wt', encoding='utf-8') as f:      # une saison passée : jamais de page
        json.dump({'saison': 2025, 'matchs': {'400999999': match('2025-11-01T00:00Z', 'MIA', 'CHI', 101, 90)}}, f)
    (d / 'a_venir.json').write_text(json.dumps(A_VENIR), encoding='utf-8')
    return str(d)


def pages(tmp_path, venir=A_VENIR):
    return N.generer(brut(tmp_path), venir, MAINTENANT)


def _valeurs(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from _valeurs(v)
    elif isinstance(x, list):
        for v in x:
            yield from _valeurs(v)
    else:
        yield x


def texte(page):
    """Ce que lit un visiteur ou Google : titre, descriptions, données structurées, texte — sans la feuille de style ni
    les adresses des liens."""
    s = re.sub(r'<style>.*?</style>', ' ', page, flags=re.S)
    metas = ' '.join(re.findall(r'content="([^"]*)"', s))
    lds = ' '.join(json.dumps([v for v in _valeurs(json.loads(x)) if not str(v).startswith('http')], ensure_ascii=False)
                   for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, flags=re.S))
    s = re.sub(r'<script[^>]*>.*?</script>', ' ', s, flags=re.S)
    return html.unescape(re.sub(r'<[^>]+>', ' ', s) + ' ' + re.sub(r'https?://\S+', ' ', metas) + ' ' + lds)


def lds(page):
    return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, flags=re.S)]


VENIR = ('nba/match/lakers-pelicans-2026-12-09.html', 'nba/match/warriors-celtics-2026-12-10.html')


# ------------------------------------------------------------------------------------------------- les pages
def test_pages_de_la_saison_en_cours_dans_les_deux_langues(tmp_path):
    G = pages(tmp_path)
    fr = sorted(c for c in G if c.startswith('nba/'))
    en = sorted(c for c in G if c.startswith('en/nba/'))
    assert [c[3:] for c in en] == fr and fr                                   # mêmes adresses, mêmes slugs
    assert set(G) == set(fr) | set(en) | {'sitemap-nba.xml'}
    for attendu in ('nba/matchs.html', 'nba/equipes.html', 'nba/joueurs.html', 'nba/match/pelicans-warriors-2026-12-08.html',
                    'nba/match/pelicans-lakers-2026-10-22.html', 'nba/match/celtics-knicks-2026-11-15.html',
                    'nba/equipe/new-orleans-pelicans.html', 'nba/equipe/los-angeles-lakers.html', 'nba/joueur/zion-williamson.html',
                    'nba/joueur/stephen-curry.html') + VENIR:
        assert attendu in G, attendu
    assert sum(1 for c in fr if c.startswith('nba/match/')) == 7 + 2          # 7 matchs joués entre franchises, 2 à venir
    assert sum(1 for c in fr if c.startswith('nba/equipe/')) == 6             # NO, LAL, BOS, SA, NY, GS
    assert not any('2025' in c or 'heat' in c or 'bulls' in c for c in G)     # la saison passée n'a pas de page
    assert not any('banc' in c for c in G)                                    # 0 minute : pas de page de joueur
    for c, t in G.items():
        if c.endswith('.html'):
            assert t.startswith('<!doctype html>') and '<script src' not in t and f'<html lang="{"en" if c.startswith("en/") else "fr"}">' in t


def test_aucune_page_pour_les_matchs_des_etoiles_ni_hors_franchises(tmp_path):
    G = pages(tmp_path)
    tout = ' '.join(G) + ' '.join(G.values())
    for interdit in ('EAST', 'WEST', 'east-west', '180', '175', 'XYZ', 'nuggets-jazz', 'spurs-knicks-2026-12'):
        assert interdit not in tout, interdit
    assert N.base_match('1', {'date': '2027-02-15T01:00Z', 'dom': 'BOS', 'ext': 'NY', 'etoiles': True}, 2026) is None
    assert N.base_match('1', {'date': '2027-02-15T01:00Z', 'dom': 'BOS', 'ext': 'NY'}, 2026)['date'] == dt.date(2027, 2, 15)


def test_adresses_propres_et_uniques(tmp_path):
    G = pages(tmp_path)
    for c in G:
        assert re.fullmatch(r'(?:en/)?nba/(?:(?:match|equipe|joueur)/[a-z0-9]+(?:-[a-z0-9]+)*|matchs|equipes|joueurs|projection|classement-algo|stats-avancees|meilleurs-[a-z0-9-]+|curiosites)\.html|sitemap-nba\.xml', c), c   # 873-874 ; 889 : curiosites
    locs = re.findall(r'<loc>([^<]+)</loc>', G['sitemap-nba.xml'])
    # 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : le plan = toutes les pages SAUF celles en
    # noindex (scripts/seo_qualite.py) — ici les joueurs de moins de BASKET_JOUEUR_MIN matchs (R7)
    retirees = {c for c, p in G.items() if c.endswith('.html') and 'content="noindex, follow"' in p}
    assert retirees and all('/joueur/' in c for c in retirees)
    assert len(locs) == len(set(locs)) == len(G) - 1 - len(retirees)
    assert not {'https://gamesetalgo.com/' + c[:-5] for c in retirees} & set(locs)
    # deux matchs entre les mêmes équipes le même jour de Paris, et deux joueurs du même nom : le numéro départage
    M = dict(MATCHS)
    M['401000050'] = match('2026-12-08T03:30Z', 'NO', 'GS', 100, 90)
    M['401000050']['joueurs']['GS'].append(ligne('777', 'Stephen Curry', 12, 6))
    d = tmp_path / 'b2'
    d.mkdir()
    with gzip.open(d / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2026, 'matchs': M}, f)
    G2 = N.generer(str(d), None, MAINTENANT)
    assert 'nba/match/pelicans-warriors-2026-12-08.html' in G2 and 'nba/match/pelicans-warriors-2026-12-08-401000050.html' in G2
    assert 'nba/joueur/stephen-curry-201.html' in G2 and 'nba/joueur/stephen-curry-777.html' in G2 and 'nba/joueur/stephen-curry.html' not in G2
    # l'affiche et, ensuite, le résultat gardent la même adresse
    avant = N.base_match('401000006', MATCHS['401000006'], 2026)
    N.nommer([], [avant])
    assert avant['id'] == 'pelicans-warriors-2026-12-08'


def test_page_a_venir_ni_pourcentage_ni_score_attendu(tmp_path):
    G = pages(tmp_path)
    for L in ('', 'en/'):
        for c in VENIR:
            p = G[L + c]
            assert not re.search(r'\d\s*%', p), c                             # aucun nombre suivi de « % »
            assert not re.search(r'%\s*\d', p), c                             # aucun « % » suivi d'un nombre
            t = texte(p)
            for fuite in ('61.7', '61,7', '62', '38', '73.4', '73,4', '147', '139', 'Fantome', '43.9', 'p_dom', 'score_dom', 'favori', 'favourite', 'favorite'):
                assert fuite not in t, (c, fuite)
            assert not re.search(r'(?i)score attendu|expected score|scores? pr[ée]vus?', t), c
            assert 'gamesetalgo.com/basket' in t and 'href="/basket?' in p     # le renvoi vers l'appli
    fr, en = G[VENIR[0]], G['en/' + VENIR[0]]
    assert 'Los Angeles Lakers – New Orleans Pelicans : pronostic NBA du 9 décembre 2026' in html.unescape(fr)
    assert '9 décembre 2026 à 1 h 30 (heure française)' in fr                 # 00:30 UTC = 1 h 30 à Paris
    assert 'Ses derniers résultats' in fr and 'pelicans-warriors-2026-12-08' in fr and 'lakers-pelicans-2026-11-20' in fr
    assert 'Déjà joué cette saison' in fr and 'href="/basket?comp=N"' in fr
    assert 'Los Angeles Lakers vs New Orleans Pelicans: NBA prediction, 9 December 2026' in html.unescape(en)
    assert '9 December 2026 at 1:30 (Paris time)' in en and 'Latest results' in en and 'href="/basket?lang=en&amp;comp=N"' in en
    assert 'href="/en/nba/match/pelicans-warriors-2026-12-08"' in en and 'href="/nba/match/pelicans-warriors-2026-12-08"' not in en
    # l'affiche ne garde que les champs permis
    a = N.affiche(A_VENIR['matchs'][0], 2026)
    assert set(a) == {'espn', 'comp', 'saison', 'debut', 'date', 'heure', 'type', 'dom', 'ext', 'nom_dom', 'nom_ext'}
    assert 'p_dom' not in N.CHAMPS_VENIR and 'score_dom' not in N.CHAMPS_VENIR and 'joueurs' not in N.CHAMPS_VENIR
    # le script ne lit ni le modèle, ni le fantôme, ni les prévisions
    src = (R / 'basket/nba/pages_nba.py').read_text(encoding='utf-8')
    assert not re.search(r'^\s*(?:import|from)\s+(?:modele_nba|fantome_nba|previsions_nba|etude_nba|numpy)', src, flags=re.M)
    # 846 : seule exception, l'adresse que le SCRIPT de la page demande au site (servie selon l'accès du visiteur)
    assert 'apercu_nba' not in src and "'prive/nba/fantome" not in src and 'nba.json' not in src.replace("'/nba.json'", '')


def test_aucun_pourcentage_de_match_nulle_part_hors_adresse_des_tirs(tmp_path):
    """Le % NBA est en rodage : aucune page (jouée, équipe, index) ne donne un % de victoire ; seuls les % de réussite
    aux tirs d'un joueur (ses moyennes réelles) portent un nombre suivi de « % »."""
    G = pages(tmp_path)
    for c, p in G.items():
        if '/joueur/' in c or c.endswith('.xml'):
            continue
        assert not re.search(r'\d\s*%', p) and not re.search(r'%\s*\d', p), c
    assert re.search(r'\(\d+,\d %\)', G['nba/joueur/zion-williamson.html'])
    assert re.search(r'\(\d+\.\d%\)', G['en/nba/joueur/zion-williamson.html'])


def test_mots_interdits_absents_en_francais_et_en_anglais(tmp_path):
    G = pages(tmp_path)
    n = 0
    for c, p in G.items():
        if c.endswith('.xml'):
            continue
        t = texte(p)
        assert P.MENTION_JEU in t or P.MENTION_JEU_EN in t, c                 # la mention jeu responsable, mot pour mot
        t = t.replace(P.MENTION_JEU, ' ').replace(P.MENTION_JEU_EN, ' ')
        for motif in INTERDITS:
            assert not re.search(motif, t), (c, motif, re.search(motif, t).group(0))
        n += 1
    assert n == len(G) - 1
    assert 'heure de Paris' in texte(G['nba/matchs.html']) and 'Paris time' in texte(G['en/nba/matchs.html'])   # la ville, elle, reste


def test_page_de_match_joue(tmp_path):
    G = pages(tmp_path)
    fr, en = G['nba/match/pelicans-warriors-2026-12-08.html'], G['en/nba/match/pelicans-warriors-2026-12-08.html']
    t = html.unescape(fr)
    assert '<title>Pelicans vs Warriors 119-120 : résultat et stats (08/12/2026)</title>' in t   # 1061 : noms courts « X vs Y », comme on les tape dans Google
    assert '<h1>New Orleans Pelicans – Golden State Warriors : résultat et statistiques</h1>' in t   # le titre de la page, lui, ne change pas
    assert 'Golden State Warriors bat New Orleans Pelicans 120-119.' in t and '8 décembre 2026 à 2 h 00 (heure française)' in t
    assert 'Les meilleurs joueurs du match' in t and 'Stephen Curry</a> 47 points' in t and 'Draymond Green</a> 10 rebonds' in t
    assert 'Stephen Curry : 47 points.' in re.search(r'name="description" content="([^"]*)"', t).group(1)
    assert 'href="/nba/joueur/stephen-curry"' in fr and 'href="/nba/equipe/golden-state-warriors"' in fr and 'href="/basket?comp=N"' in fr
    assert '<th>Int</th><th>Ctr</th>' in fr and 'Éval' not in fr and 'PIR' not in en
    assert 'Golden State Warriors beat New Orleans Pelicans 120-119.' in en and 'Top performers' in en and '47 points' in en
    assert 'href="/en/nba/joueur/stephen-curry"' in en and '8 December 2026 at 2:00 (Paris time)' in en
    assert "l'algo a vu juste" not in t and 'the algo was' not in en          # aucun verdict : pas de % publié en NBA
    pr = html.unescape(G['nba/match/pelicans-knicks-2026-11-10.html'])
    assert 'New Orleans Pelicans bat New York Knicks 131-129 après 2 prolongations.' in pr
    assert 'beat New York Knicks 131-129 after 2 overtimes.' in G['en/nba/match/pelicans-knicks-2026-11-10.html']


def test_page_equipe_bilan_domicile_exterieur_classement(tmp_path):
    G = pages(tmp_path)
    fr, en = html.unescape(G['nba/equipe/new-orleans-pelicans.html']), G['en/nba/equipe/new-orleans-pelicans.html']
    assert 'New Orleans Pelicans : pronostics et résultats NBA 2026-27' in fr and 'conférence Ouest' in fr
    assert '<b>4 – 2</b><span>victoires – défaites</span>' in fr                                   # 6 matchs : 4 gagnés
    assert '<b>3 – 1</b><span>à domicile</span>' in fr and "<b>1 – 1</b><span>à l'extérieur</span>" in fr
    assert 'Classement : 2e de la conférence Ouest · 4 victoires, 2 défaites' in fr and 'Classement de la conférence Ouest' in fr
    assert 'Joueurs principaux' in fr and 'Zion Williamson' in fr and 'Prochains matchs' in fr and 'lakers-pelicans-2026-12-09' in fr
    assert 'Matchs de la saison' in fr and fr.count('class="ok">V</b>') == 4 and fr.count('class="ko">D</b>') == 2
    assert 'Western Conference' in en and '<span>at home</span>' in en and '<span>away</span>' in en and 'Main players' in en
    assert '2nd in the Western Conference · 4 wins, 2 losses' in en
    eq = html.unescape(G['nba/equipes.html'])
    assert 'NBA · conférence Est' in eq and 'NBA · conférence Ouest' in eq and '<th>Domicile</th><th>Extérieur</th>' in eq
    assert eq.index('Boston Celtics') < eq.index('New York Knicks')                              # Est : Boston (2-0) devant New York (0-2)
    assert 'Eastern Conference' in G['en/nba/equipes.html'] and 'Western Conference' in G['en/nba/equipes.html']


def test_page_joueur_moyennes_matchs_et_reperes(tmp_path):
    G = pages(tmp_path)
    fr, en = html.unescape(G['nba/joueur/zion-williamson.html']), html.unescape(G['en/nba/joueur/zion-williamson.html'])
    assert '<title>Zion Williamson : statistiques NBA 2026-27 (New Orleans Pelicans)</title>' in fr
    assert 'Moyennes réelles par match' in fr and '<b>6</b><span>matchs joués</span>' in fr and '<b>24,5</b><span>points</span>' in fr
    assert '<b>32,5</b><span>minutes</span>' in fr and 'Ses matchs' in fr and fr.count('/nba/match/') >= 6
    assert 'Ses repères sur les 10 derniers matchs' in fr
    bloc = fr.split('Ses repères sur les 10 derniers matchs')[1].split('</table>')[0]
    for nom in ('Points', 'Rebonds', 'Passes', 'Minutes'):
        assert f'<td>{nom}</td>' in bloc, nom
    assert '27 · 26 · 25 · 24 · 23 · 22' in bloc and '35 · 34 · 33 · 32 · 31 · 30' in bloc    # du plus récent au plus ancien
    desc = re.search(r'name="description" content="([^"]*)"', fr).group(1)
    assert 'Au moins 20 points dans 6 de ses 6 derniers matchs.' in desc and '24,5 points' in desc
    assert 'Prochain match' in fr and 'lakers-pelicans-2026-12-09' in fr
    assert 'Key markers over his last 10 matches' in en and '<td>Minutes</td>' in en and '24.5 points' in en
    assert 'At least 20 points in 6 of his last 6 matches.' in re.search(r'name="description" content="([^"]*)"', en).group(1)
    assert 'Ses repères' not in G['nba/joueur/stephen-curry.html']            # un seul match : pas de repères
    j = html.unescape(G['nba/joueurs.html'])
    assert 'Zion Williamson' in j and 'Stephen Curry' in j and 'Sur Le Banc' not in j


def test_donnees_structurees_fil_d_ariane_et_adresses_officielles(tmp_path):
    G = pages(tmp_path)
    types = lambda c: [x['@type'] for x in lds(G[c])]   # noqa: E731
    assert types('nba/match/pelicans-warriors-2026-12-08.html') == ['SportsEvent', 'BreadcrumbList']
    assert types(VENIR[0]) == ['SportsEvent', 'BreadcrumbList']
    assert types('nba/equipe/new-orleans-pelicans.html') == ['SportsTeam', 'BreadcrumbList']
    assert types('en/nba/joueur/zion-williamson.html') == ['Person', 'BreadcrumbList']
    ev = lds(G[VENIR[0]])[0]
    assert ev['startDate'].startswith('2026-12-09T01:30') and ev['homeTeam']['name'] == 'Los Angeles Lakers'
    assert ev['awayTeam']['url'] == 'https://gamesetalgo.com/nba/equipe/new-orleans-pelicans' and ev['sport'] == 'Basketball'
    assert not ({'offers', 'aggregateRating', 'review', 'homeScore', 'p_dom'} & set(ev))
    fil = lds(G['en/nba/joueur/zion-williamson.html'])[1]['itemListElement']
    assert [x['name'] for x in fil] == ['Game Set Algo', 'Basketball', 'NBA', 'New Orleans Pelicans', 'Zion Williamson']
    assert [x['item'] for x in fil][1:4] == ['https://gamesetalgo.com/basket?lang=en', 'https://gamesetalgo.com/en/nba/matchs',
                                             'https://gamesetalgo.com/en/nba/equipe/new-orleans-pelicans']
    assert [x['name'] for x in lds(G['nba/matchs.html'])[-1]['itemListElement']] == ['Game Set Algo', 'Basket', 'NBA']
    for c, p in G.items():
        if c.endswith('.xml'):
            continue
        chemin = '/' + c[:-5]
        sans = chemin[3:] if chemin.startswith('/en/') else chemin
        assert f'<link rel="canonical" href="https://gamesetalgo.com{chemin}">' in p, c
        for L, pre in (('fr', ''), ('en', '/en'), ('x-default', '')):
            assert f'<link rel="alternate" hreflang="{L}" href="https://gamesetalgo.com{pre}{sans}">' in p, (c, L)
        assert ('noindex' not in p or ('/joueur/' in c and p.count('content="noindex, follow"') == 1)) and 'aria-label="' in p   # 1065 : R7
        for lien in re.findall(r'href="(/[^"]*)"', re.sub(r'<a class="lg"[^>]*>', '', p)):   # hors bouton de langue : les liens restent dans la langue
            if lien.startswith(('/nba/', '/en/nba/', '/basket/', '/en/basket/')):
                assert lien.startswith('/en/') == c.startswith('en/'), (c, lien)
    # tous les liens internes vers une page NBA mènent à une page générée
    for c, p in G.items():
        for lien in re.findall(r'href="(/(?:en/)?nba/[^"]*)"', p):
            assert lien[1:] + '.html' in G, (c, lien)


def test_plan_du_site(tmp_path):
    G = pages(tmp_path)
    plan = G['sitemap-nba.xml']
    assert plan.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    D = dict(re.findall(r'<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>', plan))
    assert D['https://gamesetalgo.com/nba/matchs'] == '2026-12-08' and 'https://gamesetalgo.com/en/nba/joueur/zion-williamson' in D
    assert D['https://gamesetalgo.com/nba/match/pelicans-lakers-2026-10-22'] == N.LANCEMENT   # jamais avant le lancement des pages
    assert all(re.fullmatch(r'https://gamesetalgo\.com/(?:en/)?nba/[a-z0-9/-]+', u) and d <= '2026-12-08' for u, d in D.items())


def test_rien_sans_donnees_de_la_saison(tmp_path):
    assert N.generer(str(tmp_path), None, MAINTENANT) == {}
    assert N.generer(brut(tmp_path), None, dt.datetime(2027, 9, 1, 12, tzinfo=dt.timezone.utc)) == {}   # saison 2027-28 : pas encore de fichier
    sans = N.generer(brut(tmp_path), None, MAINTENANT)                         # a_venir.json absent : les matchs joués seulement
    assert VENIR[0] not in sans and 'nba/match/pelicans-warriors-2026-12-08.html' in sans


# ------------------------------------------------------------------------------------------------- envoi
class Coffre:
    def __init__(self):
        self.o, self.puts = {}, []

    def get(self, k):
        return self.o.get(k)

    def put(self, k, data, content_type=None):
        self.o[k] = data
        self.puts.append((k, content_type))


def test_envoi_au_coffre_empreintes_et_rien_sans_changement(tmp_path):
    G = pages(tmp_path)
    r2, mod, lignes = Coffre(), [], []
    n = N.publier(r2, G, lignes.append, dt.date(2026, 12, 8), mod)
    assert n == len(G) and len(mod) == len(G)
    assert 'site/algo/nba/match/pelicans-warriors-2026-12-08.html' in r2.o and 'site/algo/en/nba/joueur/zion-williamson.html' in r2.o
    assert 'site/algo/sitemap-nba.xml' in r2.o and N.CLE_ETAT == 'prive/nba/pages.json' and N.CLE_ETAT in r2.o
    assert all(k.startswith(('site/algo/nba/', 'site/algo/en/nba/')) or k in ('site/algo/sitemap-nba.xml', N.CLE_ETAT) for k in r2.o)
    assert P.CLE_ETAT not in r2.o and 'site/algo/sitemap-basket.xml' not in r2.o                 # l'Europe n'est pas touchée
    assert dict(r2.puts)['site/algo/nba/matchs.html'] == 'text/html; charset=utf-8' and dict(r2.puts)['site/algo/sitemap-nba.xml'].startswith('application/xml')
    assert lignes[-1].startswith('Pages NBA : ') and '%' not in lignes[-1]
    r2.puts.clear()
    mod2 = []
    assert N.publier(r2, G, lambda *_: None, dt.date(2026, 12, 9), mod2) == 0 and mod2 == [] and r2.puts == []   # rien renvoyé
    G2 = dict(G)
    G2['nba/joueur/zion-williamson.html'] += '<!-- modifiée -->'
    mod3 = []
    N.publier(r2, G2, lambda *_: None, dt.date(2026, 12, 9), mod3)
    assert mod3 == ['nba/joueur/zion-williamson.html', 'sitemap-nba.xml']                         # la page, et le plan (sa date)
    D = dict(re.findall(r'<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>', r2.o['site/algo/sitemap-nba.xml'].decode()))
    assert D['https://gamesetalgo.com/nba/joueur/zion-williamson'] == '2026-12-09' and D['https://gamesetalgo.com/nba/matchs'] == '2026-12-08'


def test_indexnow_comme_l_europe(tmp_path, monkeypatch):
    mod = ['nba/joueur/zion-williamson.html', 'en/nba/match/pelicans-warriors-2026-12-08.html', 'nba/matchs.html', 'sitemap-nba.xml',
           'prive/nba/pages.json', 'basket/matchs.html']
    recu = []
    codes = N.signaler_indexnow(mod, lambda *_: None, lambda urls: recu.append(urls) or [200])
    assert codes == [200] and recu == [['https://gamesetalgo.com/nba/matchs', 'https://gamesetalgo.com/en/nba/match/pelicans-warriors-2026-12-08',
                                        'https://gamesetalgo.com/nba/joueur/zion-williamson']]
    monkeypatch.delenv('INDEXNOW_ACTIF', raising=False)
    assert N.signaler_indexnow(mod, lambda *_: None) is None                   # hors du workflow : aucun envoi
    assert P.adresses_indexnow(['basket/matchs.html', 'nba/matchs.html']) == ['https://gamesetalgo.com/basket/matchs']   # l'Europe inchangée


def test_une_fois_par_jour():
    r2 = Coffre()
    t = lambda h, j=8: dt.datetime(2026, 12, j, h, 37, tzinfo=dt.timezone.utc)   # noqa: E731
    assert N.deja_fait(r2, 12, t(9)) == 'avant 12 h UTC'
    assert N.deja_fait(r2, 12, t(12)) is None and N.deja_fait(r2, 12, t(15)) is None    # un passage de 12 h manqué : le suivant y va
    N.noter_jour(r2, t(12))
    assert N.deja_fait(r2, 12, t(15)) and N.deja_fait(r2, 12, t(23))
    assert N.deja_fait(r2, 12, t(3, 9)) and N.deja_fait(r2, 12, t(12, 9)) is None       # le lendemain : de nouveau à 12 h
    assert list(r2.o) == ['prive/nba/pages_jour.json']


def test_sans_envoi_ecrit_dans_un_dossier(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('R2_ACCESS_KEY_ID', 'x')                               # même avec des clés : --sans-envoi n'envoie rien
    monkeypatch.setattr(N.dt, 'datetime', type('D', (dt.datetime,), {'now': classmethod(lambda cls, tz=None: MAINTENANT)}))
    sortie = tmp_path / 'sortie'
    assert N.main([brut(tmp_path), '--sans-envoi', str(sortie)]) == 0
    assert (sortie / 'nba/match/pelicans-warriors-2026-12-08.html').exists() and (sortie / 'en/nba/equipes.html').exists()
    assert (sortie / 'sitemap-nba.xml').exists() and (sortie / VENIR[0]).exists()
    out = capsys.readouterr().out
    assert re.search(r'^Pages NBA : 9 matchs, 6 équipes, \d+ joueurs, 3 index, 1 plan', out) and '%' not in out


# ------------------------------------------------------------------------------------------------- cohérence, branchements
def test_franchises_coherentes_avec_la_collecte_et_le_modele():
    sys.path.insert(0, str(R / 'basket' / 'nba'))
    import collecte_nba as C
    assert set(N.FRANCHISES) == set(C.FRANCHISES) and len(N.FRANCHISES) == 30
    assert sum(1 for x in N.FRANCHISES.values() if x[2] == 'E') == 15
    assert len({P.slug(x[0]) for x in N.FRANCHISES.values()}) == 30 and len({P.slug(x[1]) for x in N.FRANCHISES.values()}) == 30
    assert all(nom.endswith(court) for nom, court, _ in N.FRANCHISES.values())
    src = (R / 'basket/nba/modele_nba.py').read_text(encoding='utf-8')         # lu comme un texte : pas besoin de numpy
    conf = dict(re.findall(r"'([A-Z]{2,4})': \([-\d.]+, [-\d.]+, '([EO])'\)", src))
    assert conf == {c: x[2] for c, x in N.FRANCHISES.items()}
    etude = (R / 'basket/nba/etude_nba.py').read_text(encoding='utf-8')
    for c, (nom, _, _) in N.FRANCHISES.items():
        assert f"'{nom}': '{c}'" in etude, nom


def test_workflow_une_etape_par_jour_apres_la_publication():
    y = (R / '.github/workflows/basket_nba_collecte.yml').read_text(encoding='utf-8')
    assert y.index('- name: Publier les feuilles') < y.index('- name: Pages Google NBA')
    etape = y.split('- name: Pages Google NBA')[1].split('- name:')[0]
    assert 'continue-on-error: true' in etape and 'pages_nba.py' in etape and '--une-fois-par-jour 12' in etape
    for s in ('R2_ACCESS_KEY_ID: ${{ secrets.R2_ACCESS_KEY_ID }}', 'R2_SECRET_ACCESS_KEY: ${{ secrets.R2_SECRET_ACCESS_KEY }}',
              'R2_ENDPOINT: ${{ secrets.R2_ENDPOINT }}', "INDEXNOW_ACTIF: '1'", 'GITHUB_STEP_SUMMARY'):
        assert s in etape, s
    assert '%' not in etape
    sc = y.split('sparse-checkout: |')[1].split('sparse-checkout-cone-mode')[0]
    assert '/basket/' in sc and '/scripts/r2_io.py' in sc and '/scripts/indexnow.py' in sc


def test_worker_et_appli_branches():
    w = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
    assert 'export const PAGES_NBA' in w and "'/nba': '/basket?comp=N'" in w and "'/en/nba': '/basket?lang=en&comp=N'" in w
    assert 'sitemap-nba.xml' in w
    h = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert "new URLSearchParams(location.search).get('comp')" in h
    f = h.split('function filtreURL()')[1].split('\n}')[0]
    assert "COMP_URL !== 'N'" in f and "some(m => m.comp === 'N')" in f and "E.comp = 'N'" in f   # seulement si la NBA est dans D
    assert 'filtreURL();' in h.split('function fusionNBA()')[1].split('\n}')[0]
    j = json.loads((R / 'simulateur/journal_changements.json').read_text(encoding='utf-8'))
    x = [c for c in j['changements'] if c.get('paquet') == 806]
    assert len(x) == 1 and x[0]['date'] == '2026-12-08' and 'basket/nba/pages_nba.py' in x[0]['fichiers']
