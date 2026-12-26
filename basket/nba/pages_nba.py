#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/pages_nba.py — PAGES GOOGLE DE LA NBA (08/12/2026, paquet 806, Lucas : « les pages Google NBA, comme
l'Europe »).

Des pages statiques, légères (aucun script), en français (/nba/…) et en anglais (/en/nba/…), pour la saison NBA en
cours, sur le modèle de basket/pages_basket.py (dont ce script reprend les fonctions : noms, dates, nombres, repères,
moyennes, plan du site, envoi au coffre, IndexNow) :
  /nba/match/<équipes>-<date>   (pelicans-warriors-2026-12-08) un match JOUÉ : le score, les prolongations, les meilleurs
                                joueurs, la feuille de match ; un match À VENIR : l'affiche, la date et l'heure de Paris,
                                le classement et les derniers résultats des deux équipes, le renvoi vers /basket.
                                JAMAIS un %, un favori ni un score attendu ;
  /nba/equipe/<nom>             une franchise : bilan, domicile et extérieur, classement de sa conférence (Est, Ouest),
                                matchs, joueurs principaux (moyennes réelles) ;
  /nba/joueur/<nom>             un joueur : moyennes réelles, ses matchs, « Ses repères sur les 10 derniers matchs »
                                (points, rebonds, passes, minutes) et leur phrase dans la description ;
  /nba/matchs, /nba/equipes, /nba/joueurs   les index ;
  /sitemap-nba.xml              le plan de ces pages (annoncé dans robots.txt par le worker).
  (/nba tout court n'est pas une page : le worker renvoie vers /basket?comp=N, l'appli filtrée sur la NBA.)

RÈGLE : ce script ne lit QUE les données publiques de la collecte (basket/nba/brut : NBA<saison>.json.gz pour les
matchs joués, a_venir.json pour l'affiche des matchs à venir, réduite à CHAMPS_VENIR). Il ne lit ni le modèle, ni le
fantôme, ni les prévisions : aucun % de match n'existe ici, pas même pour un match joué (le % NBA est en rodage).
926 : la page d'un joueur montre en plus « La projection de l'algo pour son prochain match » (points, rebonds, passes,
minutes : valeur et fourchette), SEULEMENT quand ce match est offert dans la version libre publiée (site/algo/nba_libre.json,
déjà publique) ; jamais un %, jamais un match verrouillé.
Aucune cote, aucun conseil. Les matchs des étoiles (All-Star Game, Rising Stars) n'ont pas de page.

Dates : la NBA joue la nuit en France ; toutes les dates et heures des pages sont celles de Paris (un match du 7 au
soir à La Nouvelle-Orléans est daté du 8 décembre, 2 h 00, heure française), et l'adresse du match porte cette date.

Les pages partent au coffre R2 (site/algo/nba/…, site/algo/en/nba/…, site/algo/sitemap-nba.xml), jamais au dépôt ;
seules les pages qui ont changé sont renvoyées (empreintes au coffre privé, prive/nba/pages.json) ; les pages nouvelles
ou modifiées sont signalées à IndexNow (un envoi, jamais bloquant), comme l'Europe.

Usage : python basket/nba/pages_nba.py [dossier brut] [--sans-envoi DOSSIER] [--une-fois-par-jour HEURE] [--forcer]
  avec les clés R2 : envoie les pages au coffre ;
  --sans-envoi DOSSIER : écrit les pages dans DOSSIER (nba/match/….html, en/nba/…, sitemap-nba.xml) — essais, jamais
                         dans le dépôt, rien n'est envoyé ;
  --une-fois-par-jour 12 : (workflow, toutes les 3 h) ne fait rien avant 12 h UTC ni si les pages ont déjà été faites
                         ce jour-là (témoin au coffre privé : prive/nba/pages_jour.json) ; --forcer passe outre.
"""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..'))
import pages_basket as P  # noqa: E402 — le modèle : tout ce qui n'est pas propre à la NBA vient de là

e, tx, pre, nb, slug = P.e, P.tx, P.pre, P.nb, P.slug
SITE = P.SITE
BASE = '/nba'
COMP = 'N'                                     # comme dans l'appli (algo/basket.html) et basket/nba/previsions_nba.py
NOM = 'NBA'
RACINE = 'nba'
CLE_ETAT = 'prive/nba/pages.json'              # empreintes des pages déjà envoyées (rien n'est renvoyé sans changement)
CLE_JOUR = 'prive/nba/pages_jour.json'         # témoin « pages faites ce jour » (--une-fois-par-jour)
SITEMAP = 'sitemap-nba.xml'
LANCEMENT = '2026-12-08'                       # les pages NBA existent depuis ce jour (date minimale du plan du site)
LANGUES = P.LANGUES
CHAMPS_VENIR = ('id', 'date', 'dom', 'ext', 'saison', 'type', 'etoiles')   # tout ce qu'une page à venir peut lire
PERIME_H = 12                                  # un match « à venir » commencé depuis plus de 12 h n'a plus de page d'affiche
# les 30 franchises : code de la collecte (ESPN) → (nom complet, nom court, conférence) — mêmes codes que
# collecte_nba.FRANCHISES, mêmes noms que etude_nba.NOMS_EQUIPES, mêmes conférences que modele_nba.LIEUX (vérifié par
# tests/test_basket_nba_pages_806.py ; recopiés ici pour ne dépendre ni de numpy ni du modèle)
FRANCHISES = {
    'ATL': ('Atlanta Hawks', 'Hawks', 'E'), 'BKN': ('Brooklyn Nets', 'Nets', 'E'), 'BOS': ('Boston Celtics', 'Celtics', 'E'),
    'CHA': ('Charlotte Hornets', 'Hornets', 'E'), 'CHI': ('Chicago Bulls', 'Bulls', 'E'), 'CLE': ('Cleveland Cavaliers', 'Cavaliers', 'E'),
    'DAL': ('Dallas Mavericks', 'Mavericks', 'O'), 'DEN': ('Denver Nuggets', 'Nuggets', 'O'), 'DET': ('Detroit Pistons', 'Pistons', 'E'),
    'GS': ('Golden State Warriors', 'Warriors', 'O'), 'HOU': ('Houston Rockets', 'Rockets', 'O'), 'IND': ('Indiana Pacers', 'Pacers', 'E'),
    'LAC': ('LA Clippers', 'Clippers', 'O'), 'LAL': ('Los Angeles Lakers', 'Lakers', 'O'), 'MEM': ('Memphis Grizzlies', 'Grizzlies', 'O'),
    'MIA': ('Miami Heat', 'Heat', 'E'), 'MIL': ('Milwaukee Bucks', 'Bucks', 'E'), 'MIN': ('Minnesota Timberwolves', 'Timberwolves', 'O'),
    'NO': ('New Orleans Pelicans', 'Pelicans', 'O'), 'NY': ('New York Knicks', 'Knicks', 'E'), 'OKC': ('Oklahoma City Thunder', 'Thunder', 'O'),
    'ORL': ('Orlando Magic', 'Magic', 'E'), 'PHI': ('Philadelphia 76ers', '76ers', 'E'), 'PHX': ('Phoenix Suns', 'Suns', 'O'),
    'POR': ('Portland Trail Blazers', 'Trail Blazers', 'O'), 'SA': ('San Antonio Spurs', 'Spurs', 'O'), 'SAC': ('Sacramento Kings', 'Kings', 'O'),
    'TOR': ('Toronto Raptors', 'Raptors', 'E'), 'UTAH': ('Utah Jazz', 'Jazz', 'O'), 'WSH': ('Washington Wizards', 'Wizards', 'E')}
CONFS = {'E': ('Est', 'East'), 'O': ('Ouest', 'West')}
TYPES = {'reguliere': ('saison régulière', 'regular season'), 'play_in': ('play-in', 'play-in'), 'finales': ('playoffs', 'playoffs')}
# une ligne de feuille de la collecte : [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb,
# ast, stl, blk, to, pf, pm] → les clés des pages de l'Europe (pages_basket.STATS) ; pas d'évaluation en NBA (0, jamais montrée)
COLONNES = {'min': 3, 'pts': 4, 't3r': 7, 't3t': 8, 'lfr': 9, 'lft': 10, 'ro': 11, 'rd': 12, 'reb': 13, 'pd': 14, 'int': 15,
            'ctr': 16, 'bp': 17, 'pf': 18}   # 935 : fautes (note de performance)

APPEL = "Les stats attendues de chaque joueur et le % de l'algo (en rodage) sur gamesetalgo.com/basket"
APPEL_EN = "Each player's expected stats and the algo's % (still in its learning phase) on gamesetalgo.com/basket"
PIED = ("Résultats et feuilles de match : données publiques des matchs NBA ; dates et heures de Paris. En NBA, le % de victoire "
        "de l'algo est en rodage. " + P.MENTION_JEU)
PIED_EN = ("Results and box scores: public NBA match data; dates and times are Paris time. In the NBA, the algo's win % is "
           "still in its learning phase. " + P.MENTION_JEU_EN)


# ------------------------------------------------------------------------------------------------- langues, adresses
def base(L):
    """La racine des pages d'une langue : /nba ou /en/nba."""
    return pre(L) + BASE


def appli(L):
    """L'appli du basket filtrée sur la NBA : /basket?comp=N, ou /basket?lang=en&comp=N."""
    return '/basket?comp=N' if L == 'fr' else '/basket?lang=en&comp=N'


def conf_txt(c, L='fr'):
    """« conférence Est » · « Eastern Conference »."""
    return f"conférence {CONFS[c][0]}" if L == 'fr' else f"{CONFS[c][1]}ern Conference"


def type_txt(t, L='fr'):
    return TYPES.get(t, TYPES['reguliere'])[0 if L == 'fr' else 1]


# ------------------------------------------------------------------------------------------------- données
def instant(s):
    """« 2026-12-08T01:00Z » → datetime UTC ; None si illisible."""
    try:
        t = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


def base_match(mid, m, saison):
    """Les champs communs à un match joué et à un match à venir, ou None (date illisible, équipe hors des 30
    franchises, match des étoiles). La date et l'heure sont celles de Paris."""
    if not isinstance(m, dict) or m.get('etoiles') or m.get('dom') not in FRANCHISES or m.get('ext') not in FRANCHISES \
            or m['dom'] == m['ext']:
        return None
    t = instant(m.get('date'))
    if t is None:
        return None
    p = t.astimezone(P.PARIS)
    return {'espn': str(mid), 'comp': COMP, 'saison': saison, 'debut': t, 'date': p.date(), 'heure': f'{p.hour:02d}:{p.minute:02d}',
            'type': m.get('type') if m.get('type') in TYPES else 'reguliere', 'dom': m['dom'], 'ext': m['ext'],
            'nom_dom': FRANCHISES[m['dom']][0], 'nom_ext': FRANCHISES[m['ext']][0]}


def ligne_joueur(j):
    """Une ligne de feuille → {pid, nom, titulaire, v} ; None si le joueur n'a pas joué ou si la ligne est illisible."""
    try:
        pid, nom = str(j[0]).strip(), re.sub(r'\s+', ' ', str(j[1])).strip()
        v = {k: float(j[c] or 0) for k, c in COLONNES.items()}
        v['t2r'], v['t2t'] = max(0.0, float(j[5] or 0) - v['t3r']), max(0.0, float(j[6] or 0) - v['t3t'])
    except (IndexError, TypeError, ValueError):
        return None
    if not pid or not nom or v['min'] <= 0:
        return None
    v['eval'] = 0.0                                              # pas d'évaluation en NBA : la clé existe pour pages_basket.moyennes
    x = {'pid': pid, 'nom': nom, 'titulaire': bool(j[2]), 'v': v}
    if len(j) > 19 and isinstance(j[19], (int, float)) and not isinstance(j[19], bool):
        x['pm'] = j[19]                                          # 1073 : le +/− de la feuille (feuille complète de la page)
    return x


def quarts_de(brut, pd_, pe):
    """811 : les scores par quart-temps (puis par prolongation) d'un match brut, ([domicile…], [extérieur…]) comme
    l'Europe, ou None s'ils manquent, sont incomplets ou ne font pas le score final."""
    q = brut.get('quarts')
    try:
        if not isinstance(q, list) or len(q) < 4 or any(not isinstance(x, list) or len(x) != 2 for x in q):
            return None
        a, b = [int(x[0]) for x in q], [int(x[1]) for x in q]
    except (TypeError, ValueError):
        return None
    return (a, b) if sum(a) == pd_ and sum(b) == pe and min(a + b) >= 0 else None


def table_quarts(m, L='fr'):
    """811 : le tableau des quarts-temps d'un match joué (même forme que basket/pages_basket.py), ou '' sans données."""
    if not m.get('quarts'):
        return ''
    a, b = m['quarts']
    noms = [tx(L, f"QT{i + 1}", f"Q{i + 1}") if i < 4 else tx(L, f"Prol. {i - 3}", f"OT{i - 3}") for i in range(len(a))]
    return (f'<table><tr><th>{tx(L, "Équipe", "Team")}</th>' + ''.join(f'<th>{n}</th>' for n in noms) + '<th>Total</th></tr>'
            + ''.join(f'<tr><td>{e(n)}</td>' + ''.join(f'<td>{x}</td>' for x in Lq) + f'<td><b>{t}</b></td></tr>'
                      for n, Lq, t in ((m['nom_dom'], a, m['pd']), (m['nom_ext'], b, m['pe']))) + '</table>')


def charger(dossier, saison):
    """Les matchs JOUÉS de la saison (basket/nba/brut/NBA<saison>.json.gz) entre franchises, du plus ancien au plus
    récent : {espn, comp, saison, debut, date, heure, type, dom, ext, nom_dom, nom_ext, pd, pe, prol, joueurs, quarts
    (811 : ([domicile…], [extérieur…]) ou None)}.
    Rend None si le fichier de la saison n'existe pas ou est illisible."""
    try:
        with gzip.open(os.path.join(dossier, f'NBA{saison}.json.gz'), 'rt', encoding='utf-8') as h:
            doc = json.load(h)
    except (OSError, ValueError, EOFError):
        return None
    out = []
    for mid, brut in sorted(((doc or {}).get('matchs') or {}).items()):
        m = base_match(mid, brut, saison)
        try:
            pd_, pe = int(brut['pd']), int(brut['pe'])
        except (KeyError, TypeError, ValueError):
            continue
        if m is None or pd_ == pe or min(pd_, pe) < 50:          # même garde que l'étude (etude_nba.charger)
            continue
        try:
            prol = max(0, min(9, int(brut.get('prol') or 0)))
        except (TypeError, ValueError):
            prol = 0
        m.update({'pd': pd_, 'pe': pe, 'prol': prol, 'joueurs': {}, 'quarts': quarts_de(brut, pd_, pe)})
        for code in (m['dom'], m['ext']):
            L = [x for x in (ligne_joueur(j) for j in ((brut.get('joueurs') or {}).get(code) or []) if isinstance(j, list)) if x]
            if L:
                m['joueurs'][code] = L
            A = [re.sub(r'\s+', ' ', str(a[1])).strip() for a in ((brut.get('absents') or {}).get(code) or [])
                 if isinstance(a, list) and len(a) >= 2 and str(a[1] or '').strip()]
            if A:
                m.setdefault('dnp', {})[code] = A                # 1073 : les joueurs de la feuille qui n'ont pas joué
        out.append(m)
    out.sort(key=lambda m: (m['debut'], m['espn']))
    return out


def affiche(m, saison):
    """L'affiche d'un match à venir, réduite à CHAMPS_VENIR : jamais un %, jamais un score attendu, jamais un joueur."""
    if not isinstance(m, dict):
        return None
    x = {k: m[k] for k in CHAMPS_VENIR if k in m}
    if not x.get('id') or x.get('saison') not in (None, saison):
        return None
    return base_match(x['id'], x, saison)


def a_venir(doc, joues, saison, maintenant):
    """Les matchs à venir de la collecte (a_venir.json : du jour à J+2), pas encore dans les matchs joués."""
    faits = {m['espn'] for m in joues}
    out, vus = [], set()
    for brut in (doc or {}).get('matchs') or [] if isinstance(doc, dict) else []:
        m = affiche(brut, saison)
        if not m or m['espn'] in faits or m['espn'] in vus or m['debut'] < maintenant - dt.timedelta(hours=PERIME_H):
            continue
        vus.add(m['espn'])
        out.append(m)
    out.sort(key=lambda m: (m['debut'], m['espn']))
    return out


def nommer(joues, venir):
    """L'adresse de chaque match : « pelicans-warriors-2026-12-08 » (domicile, extérieur, date de Paris), unique ; la
    même pour l'affiche et, ensuite, pour le résultat. En cas de doublon, le numéro du match départage."""
    pris = {}
    for m in sorted(joues + venir, key=lambda m: (m['debut'], m['espn'])):
        s = f"{slug(FRANCHISES[m['dom']][1])}-{slug(FRANCHISES[m['ext']][1])}-{m['date'].isoformat()}"
        if s in pris:
            s = f"{s}-{slug(m['espn'])}"[:80]
        pris[s] = m['espn']
        m['id'] = s


def equipes_de(joues, venir):
    """{('N', code): {nom, court, slug, conf, v, d, pour, contre, vd, dd, ve, de, matchs, venir, rang, sur}} — bilan et
    classement sur la saison régulière (comme la NBA), « matchs » : tous les matchs de la saison."""
    E = {}
    for m in joues:
        for code, pf, pc, dom in ((m['dom'], m['pd'], m['pe'], True), (m['ext'], m['pe'], m['pd'], False)):
            nom, court, conf = FRANCHISES[code]
            x = E.setdefault((COMP, code), {'comp': COMP, 'code': code, 'nom': nom, 'court': court, 'conf': conf, 'slug': slug(nom, 70),
                                           'v': 0, 'd': 0, 'pour': 0, 'contre': 0, 'vd': 0, 'dd': 0, 've': 0, 'de': 0,
                                           'matchs': [], 'venir': [], 'rang': None})
            x['matchs'].append(m)
            if m['type'] != 'reguliere':
                continue
            x['v' if pf > pc else 'd'] += 1
            x[('v' if pf > pc else 'd') + ('d' if dom else 'e')] += 1
            x['pour'] += pf
            x['contre'] += pc
    for m in venir:
        for c in ('dom', 'ext'):
            if (COMP, m[c]) in E:
                E[(COMP, m[c])]['venir'].append(m)
    for conf in CONFS:                                           # % de victoires, puis écart de points (comme l'appli)
        L = [x for x in E.values() if x['conf'] == conf and x['v'] + x['d']]
        L.sort(key=lambda x: (-x['v'] / (x['v'] + x['d']), -(x['pour'] - x['contre']), x['code']))
        for r, x in enumerate(L, 1):
            x['rang'], x['sur'] = r, len(L)
    return E


# ------------------------------------------------------------------------------------------------- gabarit
def fil_ariane(etapes, L='fr'):
    """Game Set Algo › Basket › NBA › … ; la dernière étape est la page elle-même. → (fil visible, BreadcrumbList)."""
    tout = [('Game Set Algo', tx(L, '/', '/?lang=en')), (tx(L, 'Basket', 'Basketball'), P.appli(L)), (NOM, f'{base(L)}/matchs')]
    tout += [x for x in etapes if x[1] != tout[-1][1]]
    visible = ' › '.join(f'<a href="{e(c)}">{e(n)}</a>' for n, c in tout[:-1]) + f' › <span>{e(tout[-1][0])}</span>'
    ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': n, 'item': SITE + c} for i, (n, c) in enumerate(tout, 1)]}
    return f'<nav class="fil" aria-label="{tx(L, "Fil d&#x27;Ariane", "Breadcrumb")}">{visible}</nav>', ld


def page(titre, desc, chemin, corps, ld=None, fil=(), og='article', L='fr', script=''):
    """chemin : sans préfixe de langue (« /nba/match/… ») ; chaque page existe dans les deux langues, avec sa propre
    adresse officielle et les mêmes renvois hreflang (fr, en, x-default = le français) — le gabarit de l'Europe."""
    visible, ld_fil = fil_ariane(list(fil), L)
    lds = ''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace('</', '<\\/') + '</script>'
                  for x in list(ld or []) + [ld_fil])
    B, A, EU = base(L), e(appli(L)), P.base(L)
    url = SITE + pre(L) + chemin
    autre = 'en' if L == 'fr' else 'fr'
    alt = (''.join(f'<link rel="alternate" hreflang="{x}" href="{SITE}{e(pre(x) + chemin)}">' for x in LANGUES)
           + f'<link rel="alternate" hreflang="x-default" href="{SITE}{e(chemin)}">')
    nav = (f'<a href="{A}">{tx(L, "Pronostics NBA du jour", "Today&#x27;s NBA predictions")}</a> · <a href="{B}/matchs">{tx(L, "Matchs NBA", "NBA matches")}</a>'
           f' · <a href="{B}/equipes">{tx(L, "Équipes", "Teams")}</a> · <a href="{B}/joueurs">{tx(L, "Joueurs", "Players")}</a>'
           f' · <a href="{EU}/euroleague">EuroLeague</a> · <a href="{EU}/eurocup">EuroCup</a> · <a href="{tx(L, "/", "/?lang=en")}">Tennis</a>')
    return f"""<!doctype html>
<html lang="{L}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}">{alt}
<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(url)}"><meta property="og:type" content="{og}">
<meta property="og:site_name" content="Game Set Algo"><meta property="og:locale" content="{tx(L, 'fr_FR', 'en_GB')}"><meta property="og:image" content="{SITE}/partage.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">{lds}
<style>{P.CSS}</style></head><body><div class="w">
<header><img src="/mascotte/logo-duo.svg" alt="" width="30" height="30"><a href="{A}">Game Set Algo · {tx(L, 'basket NBA', 'NBA basketball')}</a><a class="lg" href="{e(pre(autre) + chemin)}" hreflang="{autre}" lang="{autre}">{tx(L, 'English', 'Français')}</a></header>
{visible}{corps}
<footer><p>{nav}</p><p>{e(tx(L, PIED, PIED_EN))}</p></footer>
</div>{('<script>' + script + '</script>') if script else ''}</body></html>
"""


def bloc_appel(L='fr'):
    plus = tx(L, "Le % est gratuit avec un compte ; le reste du calcul et les joueurs avec l'accès Plus (deux matchs offerts en entier chaque jour). Compte gratuit : 3 jours d'accès Plus offerts dès la confirmation de ton adresse e-mail, sans carte bancaire ni abonnement à activer.",
              'The % is free with an account; the rest of the calculation and the players with Plus access (two matches fully free every day). Free account: 3 days of Plus access on us as soon as you confirm your email, no card and no subscription to activate.')   # 846 ; 944
    return f'<a class="cta" href="{e(appli(L))}">{e(tx(L, APPEL, APPEL_EN))}</a><p><small>{e(plus)}</small></p>'


def lien_equipe(E, code, L='fr', court=False):
    x = E.get((COMP, code))
    nom = FRANCHISES[code][1 if court else 0]
    return f'<a href="{base(L)}/equipe/{x["slug"]}">{e(nom)}</a>' if x else e(nom)


def lien_joueur(J, pid, nom=None, L='fr'):
    j = J.get(pid)
    return f'<a href="{base(L)}/joueur/{j["slug"]}">{e(j["nom"])}</a>' if j else e(nom or '')


def quand(m, L='fr'):
    """« 8 décembre 2026 à 2 h 00 (heure française) » · « 8 December 2026 at 2:00 (Paris time) »."""
    return P.quand_txt(m['date'], m['heure'], L) + tx(L, ' (heure française)', ' (Paris time)')


TITRE_MAX, DESC_MAX = 62, 155                    # 1061 : ce que Google affiche sans couper (environ)


def ajuster(candidats, n):
    """1061 (17/12/2026, Lucas : « Search Console : "pacers vs grizzlies" 1 736 impressions, 0 clic ») : le premier texte
    qui tient en n caractères, sinon le plus court — les candidats vont du plus complet au plus court."""
    for c in candidats:
        if len(c) <= n:
            return c
    return min(candidats, key=len)


def date_titre(d, L='fr'):
    """1061 : la date courte d'un titre — « 13/12/2026 » · « 13 Dec 2026 »."""
    return f"{d.day:02d}/{d.month:02d}/{d.year}" if L == 'fr' else f"{d.day} {P.MOIS_ANGLAIS[d.month - 1][:3]} {d.year}"


def affiche_courte(m):
    """1061 : « Pacers vs Grizzlies » — les noms courts, dans l'ordre de l'adresse (domicile, extérieur), comme on les
    tape dans Google, dans les deux langues."""
    return f"{FRANCHISES[m['dom']][1]} vs {FRANCHISES[m['ext']][1]}"


def titre_a_venir(m, L='fr'):
    """1061 : « Pacers vs Grizzlies (13/12/2026) : pronostic de l'algo · NBA » — jamais un %, ni une cote juste (le % d'un
    match à venir n'est jamais dans la page lue par Google)."""
    a, d = affiche_courte(m), date_titre(m['date'], L)
    if L == 'fr':
        return ajuster([f"{a} ({d}) : pronostic de l'algo · NBA", f"{a} ({d}) : pronostic de l'algo", f"{a} ({d}) : pronostic NBA",
                        f"{a} : pronostic NBA"], TITRE_MAX)
    return ajuster([f"{a} prediction ({d}) · NBA algo", f"{a} prediction ({d})", f"{a}: NBA prediction"], TITRE_MAX)


def titre_joue(m, publie, L='fr'):
    """1061 : « Pacers vs Grizzlies 112-104 : résultat et stats (13/12/2026) » ; « pronostic » quand le % avait été publié
    avant le match (le mot que l'on cherche, gardé après le match, comme au tennis : 632)."""
    a, d = f"{affiche_courte(m)} {m['pd']}-{m['pe']}", date_titre(m['date'], L)
    if L == 'fr':
        q, qc = (("résultat et pronostic de l'algo", 'résultat et pronostic') if publie else ('résultat et stats', 'résultat et stats'))
    else:
        q, qc = (("result and the algo's prediction", 'result and prediction') if publie else ('result and stats', 'result and stats'))
    return ajuster([f"{a} : {q} ({d})" if L == 'fr' else f"{a}: {q} ({d})", f"{a} : {qc} ({d})" if L == 'fr' else f"{a}: {qc} ({d})",
                    f"{a} : {q}" if L == 'fr' else f"{a}: {q}", f"{a} : {qc}" if L == 'fr' else f"{a}: {qc}"], TITRE_MAX)


def ligne_resultat(m, code, E, L='fr'):
    """« V 120-119 chez New Orleans Pelicans (8 décembre 2026) » vu de l'équipe code, avec le lien du match."""
    dom = code == m['dom']
    pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
    v = f'<b class="ok">{tx(L, "V", "W")}</b>' if pf > pc else f'<b class="ko">{tx(L, "D", "L")}</b>'
    return (f'{v} <a href="{base(L)}/match/{m["id"]}">{pf}-{pc}</a> {P.lieu(dom, L)} {lien_equipe(E, m["ext"] if dom else m["dom"], L)}'
            f' <small>({e(P.jour_txt(m["date"], L))})</small>')


def ligne_classement(x, L='fr'):
    """« 3e de la conférence Ouest · 15 victoires, 7 défaites » — des rangs et des nombres de matchs, aucun %."""
    if not x or not x.get('rang'):
        return ''
    if L == 'fr':
        return f"{P.rang_fr(x['rang'])} de la {conf_txt(x['conf'])} · {P.pluriel(x['v'], 'victoire')}, {P.pluriel(x['d'], 'défaite')}"
    return f"{P.rang_txt(x['rang'], L)} in the {conf_txt(x['conf'], L)} · {P.compte(x['v'], 'win')}, {P.compte(x['d'], 'loss', 'losses')}"


def ligne_venir(m, L='fr'):
    """Un match à venir dans une liste : l'affiche, la date et l'heure de Paris — rien d'autre."""
    return (f'<li><a href="{base(L)}/match/{m["id"]}">{e(P.versus(m, L))}{tx(L, " : pronostic", ": prediction")}</a> '
            f'<small>({e(P.quand_txt(m["date"], m["heure"], L))})</small></li>')


def ligne_joue(m, L='fr'):
    return (f'<li><a href="{base(L)}/match/{m["id"]}">{e(m["nom_dom"])} {m["pd"]}-{m["pe"]} {e(m["nom_ext"])}</a> '
            f'<small>({e(P.jour_txt(m["date"], L))})</small></li>')


def evenement(m, E, L='fr'):
    """Données structurées d'un match (schema.org SportsEvent) : l'affiche, la date et le lieu — rien d'autre."""
    eqs = []
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        x = {'@type': 'SportsTeam', 'name': nom}
        if (COMP, code) in E:
            x['url'] = f"{SITE}{base(L)}/equipe/{E[(COMP, code)]['slug']}"
        eqs.append(x)
    debut = P.debut_iso(m['date'], m['heure'])
    return {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': P.versus(m, L), 'sport': 'Basketball',
            'startDate': debut, 'endDate': debut, 'homeTeam': eqs[0], 'awayTeam': eqs[1], 'competitor': eqs, 'performer': eqs,
            'url': f"{SITE}{base(L)}/match/{m['id']}", 'eventStatus': 'https://schema.org/EventScheduled',
            'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode', 'image': [SITE + '/partage.png'],
            'location': {'@type': 'Place', 'name': f"{NOM} · {m['nom_dom']}"},
            # 844 : plus de superEvent (Google le lisait comme un événement sans date ni lieu) ; l'organisateur à la place
            'organizer': {'@type': 'SportsOrganization', 'name': 'NBA', 'url': 'https://www.nba.com'}}


# ------------------------------------------------------------------------------------------------- pages
def meilleurs(m, code):
    """Les meilleurs d'une équipe dans un match : [(clé, joueur)] pour les points, les rebonds et les passes."""
    Lj = m['joueurs'].get(code) or []
    return [(k, max(Lj, key=lambda p: (p['v'][k], p['v']['min'], p['nom']))) for k in ('pts', 'reb', 'pd')] if Lj else []


LANCEMENT_PCT = '2026-12-09'                   # 846 : le % NBA est publié (et figé) depuis ce jour (previsions_nba.LANCEMENT_NBA)
CLE_LIBRE = 'site/algo/nba_libre.json'          # 873 : la version libre (on n'y lit que la projection)
CLE_SUIVI = 'site/algo/nba_suivi.json'          # 846 : les % publiés avant chaque match, figés


def publies(suivi, joues):
    """846 : {id de page: % publié pour l'équipe à domicile} — matchs JOUÉS, % figé AVANT le début, depuis le lancement."""
    out = {}
    for m in joues:
        x = (suivi or {}).get(f"N{m['saison']}_{m['espn']}")
        if not isinstance(x, dict) or isinstance(x.get('p_dom'), bool) or not isinstance(x.get('p_dom'), (int, float)):
            continue
        debut, fige = str(x.get('debut') or ''), str(x.get('fige_le') or '')
        if not 0 <= x['p_dom'] <= 100 or debut[:10] < LANCEMENT_PCT or (fige and debut and fige >= debut):
            continue
        out[m['id']] = float(x['p_dom'])
    return out


def bloc_algo(m, p_publie, L='fr'):
    """846 (Lucas : « comme le tennis, on affiche le % ») : le % publié avant le match, sa cote juste et le verdict,
    comme l'Europe ; « en rodage » en NBA."""
    if p_publie is None:
        return '', ''
    fav_dom, dom_gagne = p_publie >= 50, m['pd'] > m['pe']
    fav, pct = (m['nom_dom'] if fav_dom else m['nom_ext']), round(p_publie if fav_dom else 100 - p_publie)
    cj = f"{round(100 / max(p_publie if fav_dom else 100 - p_publie, 0.1), 2):.2f}"
    bon = fav_dom == dom_gagne
    if L == 'fr':
        cj = cj.replace('.', ',')
        v = '<span class="ok">✅ l\'algo a vu juste</span>' if bon else '<span class="ko">❌ l\'algo s\'est trompé</span>'
        return ((f'<p><b>L\'algo avant le match :</b> {e(fav)} gagnant à {pct} % (cote juste {cj}) — {v}.</p><p><small>🧪 En rodage en NBA. '
                 f'Ce % a été publié avant le match, figé, puis comparé au résultat : tous les matchs comptent, erreurs comprises.</small></p>'),
                f" L'algo donnait {fav} gagnant à {pct} % avant le match (cote juste {cj}) : {'vu juste' if bon else 'manqué'}.")
    v = '<span class="ok">✅ the algo was right</span>' if bon else '<span class="ko">❌ the algo was wrong</span>'
    return ((f'<p><b>The algo before the match:</b> {e(fav)} to win at {pct}% (fair odds {cj}) — {v}.</p><p><small>🧪 Learning phase in the NBA. '
             f'This % was published before the match, frozen, then compared with the result: every match counts, errors included.</small></p>'),
            f" The algo had {fav} to win at {pct}% before the match (fair odds {cj}): {'right' if bon else 'wrong'}.")


def page_match(m, E, J, L='fr', p_publie=None, resume=None):
    """Un match JOUÉ : le score, les prolongations, les meilleurs joueurs, la feuille de match ; 846 : et le % publié
    avant le match (s'il a été suivi depuis le lancement), sa cote juste et le verdict."""
    B, fr = base(L), L == 'fr'
    dom_gagne = m['pd'] > m['pe']
    gagnant, perdant = (m['nom_dom'], m['nom_ext']) if dom_gagne else (m['nom_ext'], m['nom_dom'])
    sc = f"{max(m['pd'], m['pe'])}-{min(m['pd'], m['pe'])}"
    aff = P.versus(m, L)
    prol = ''
    if m['prol']:
        prol = (f" après {'prolongation' if m['prol'] == 1 else str(m['prol']) + ' prolongations'}" if fr
                else f" after {'overtime' if m['prol'] == 1 else str(m['prol']) + ' overtimes'}")
    sous = ' · '.join((NOM, type_txt(m['type'], L), quand(m, L)))
    noms_stat = {'pts': ('points', 'points'), 'reb': ('rebonds', 'rebounds'), 'pd': ('passes', 'assists')}
    tops, feuilles, d_top = '', '', ''
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        Lj = sorted(m['joueurs'].get(code, []), key=lambda p: (-p['v']['min'], p['nom']))
        if not Lj:
            continue
        T = meilleurs(m, code)
        tops += (f'<li><b>{e(FRANCHISES[code][1])}</b> : ' if fr else f'<li><b>{e(FRANCHISES[code][1])}</b>: ') + ', '.join(
            f"{lien_joueur(J, p['pid'], p['nom'], L)} {p['v'][k]:.0f} {noms_stat[k][0 if fr else 1]}" for k, p in T) + '</li>'
        # 1073 : la feuille COMPLÈTE (pages_basket.table_feuille, commune avec l'Europe) : tirs, 3 points, lancers,
        # interceptions, contres, balles perdues, fautes, +/−, ligne des totaux, joueurs qui n'ont pas joué
        feuilles += P.table_feuille(m, code, lien_equipe(E, code, L), lambda p: lien_joueur(J, p['pid'], p['nom'], L), L, nba=True)
    gagnant_code = m['dom'] if dom_gagne else m['ext']
    T = meilleurs(m, gagnant_code)
    if T:
        d_top = (f" {T[0][1]['nom']} : {T[0][1]['v']['pts']:.0f} points." if fr else f" {T[0][1]['nom']}: {T[0][1]['v']['pts']:.0f} points.")
    bloc_tops = (f'<div class="panel"><h2>{tx(L, "Les meilleurs joueurs du match", "Top performers")}</h2><ul class="l">{tops}</ul></div>' if tops else '')
    eqs = f"{lien_equipe(E, m['dom'], L)} · {lien_equipe(E, m['ext'], L)}"
    algo, d_algo = bloc_algo(m, p_publie, L)
    feuilles = P.bloc_projections(resume, lambda n: n, L) + feuilles   # 1073 : projections publiées avant le match
    quoi = (tx(L, "résultat et pronostic de l'algo", "result and the algo's prediction") if p_publie is not None
            else tx(L, 'résultat et statistiques', 'result and stats'))
    if fr:
        corps = f"""<h1>{e(aff)} : {quoi}</h1>
<p class="sub">{e(sous)}</p>
<div class="panel"><p class="sc">{e(m['nom_dom'])} {m['pd']} – {m['pe']} {e(m['nom_ext'])}</p>
<p><b>Résultat :</b> {e(gagnant)} bat {e(perdant)} {sc}{prol}.</p>{table_quarts(m, L)}{algo}</div>
{bloc_tops}<p>Les équipes : {eqs} · <a href="{B}/matchs">NBA : matchs et résultats</a> · <a href="{B}/equipes">classements</a></p>
{feuilles}<div class="panel"><p>Avant chaque match NBA :</p>{bloc_appel(L)}</div>"""
        titre = titre_joue(m, p_publie is not None, L)           # 1061 : « Pacers vs Grizzlies 112-104 : … » (avant : nom complet, sans date)
        desc = f"NBA, {P.jour_fr(m['date'])} : {gagnant} bat {perdant} {sc}{prol}.{d_algo or d_top}"
        desc = ajuster([desc + " La feuille de match, joueur par joueur.", desc + " La feuille de match.", desc], DESC_MAX)   # 1061 : ≤ 155 caractères si possible
    else:
        corps = f"""<h1>{e(aff)}: {e(quoi)}</h1>
<p class="sub">{e(sous)}</p>
<div class="panel"><p class="sc">{e(m['nom_dom'])} {m['pd']} – {m['pe']} {e(m['nom_ext'])}</p>
<p><b>Result:</b> {e(gagnant)} beat {e(perdant)} {sc}{prol}.</p>{table_quarts(m, L)}{algo}</div>
{bloc_tops}<p>The teams: {eqs} · <a href="{B}/matchs">NBA: matches and results</a> · <a href="{B}/equipes">standings</a></p>
{feuilles}<div class="panel"><p>Before each NBA match:</p>{bloc_appel(L)}</div>"""
        titre = titre_joue(m, p_publie is not None, L)           # 1061
        desc = f"NBA, {P.jour_txt(m['date'], L)}: {gagnant} beat {perdant} {sc}{prol}.{d_algo or d_top}"
        desc = ajuster([desc + " The box score, player by player.", desc + " The box score.", desc], DESC_MAX)   # 1061
    ld = evenement(m, E, L)
    ld['description'] = desc
    return page(titre, desc, f"{BASE}/match/{m['id']}", corps, [ld], L=L, fil=[(aff, f"{B}/match/{m['id']}")])


def page_a_venir(m, E, J=None, L='fr'):
    """Un match À VENIR (même adresse que sa future page de résultat) : l'affiche, la date et l'heure de Paris, le
    classement et les derniers résultats des deux équipes, et le renvoi vers /basket. Ne reçoit que l'affiche
    (affiche()) : ni %, ni favori, ni score attendu — dans les deux langues."""
    B, fr = base(L), L == 'fr'
    sous = ' · '.join((NOM, type_txt(m['type'], L), quand(m, L)))
    aff = P.versus(m, L)
    blocs = ''
    for code in (m['dom'], m['ext']):
        x = E.get((COMP, code))
        cl = ligne_classement(x, L)
        der = [mm for mm in (x['matchs'] if x else []) if mm['debut'] < m['debut']][-P.DERNIERS:][::-1]
        res = ''.join(f'<li>{ligne_resultat(mm, code, E, L)}</li>' for mm in der)
        # les joueurs les plus utilisés de la saison (feuilles des matchs JOUÉS) : des noms et des liens, aucun chiffre
        vus = ' · '.join(lien_joueur(J, j['pid'], L=L) for j, _ in P.joueurs_equipe(J or {}, (COMP, code))[:P.EN_VUE])
        if fr:
            blocs += (f'<div class="panel"><h2>{lien_equipe(E, code, L)}</h2>' + (f'<p>Classement : {cl}</p>' if cl else '')
                      + (f'<p>Ses derniers résultats :</p><ul class="l">{res}</ul>' if res else '<p><small>Pas encore de match cette saison.</small></p>')
                      + (f'<p>Ses joueurs les plus utilisés cette saison : {vus}</p>' if vus else '') + '</div>')
        else:
            blocs += (f'<div class="panel"><h2>{lien_equipe(E, code, L)}</h2>' + (f'<p>Standings: {cl}</p>' if cl else '')
                      + (f'<p>Latest results:</p><ul class="l">{res}</ul>' if res else '<p><small>No match yet this season.</small></p>')
                      + (f'<p>Most-used players this season: {vus}</p>' if vus else '') + '</div>')
    deja = [mm for mm in (E.get((COMP, m['dom'])) or {}).get('matchs', []) if {mm['dom'], mm['ext']} == {m['dom'], m['ext']}]
    face = ''
    if deja:
        face = (f'<div class="panel"><h2>{tx(L, "Déjà joué cette saison", "Already played this season")}</h2><ul class="l">'
                + ''.join(ligne_joue(mm, L) for mm in deja[::-1]) + '</ul></div>')
    if fr:
        corps = f"""<h1>{e(aff)} : pronostic NBA du {e(P.jour_fr(m['date']))}</h1>
<p class="sub">{e(sous)}</p>
{P.panneau_compte(f"N{m['saison']}_{m['espn']}", '/nba.json', m['nom_dom'], m['nom_ext'], L)}
<div class="panel"><h2>Avant le match</h2><p>Avant le début, l'algo publie les statistiques attendues de chaque joueur, calculées à partir des feuilles de match. Son % de victoire, lui, est encore en rodage en NBA. Après le match, cette page garde le résultat et la feuille de match.</p>
{bloc_appel(L)}</div>
{cles_nba(m, L)}{blocs}{face}<p><a href="{B}/matchs">Tous les matchs NBA</a> · <a href="{B}/equipes">Classements</a></p>"""
        titre = titre_a_venir(m, L)                               # 1061 : « Pacers vs Grizzlies (13/12/2026) : pronostic de l'algo · NBA »
        desc = ajuster([f"{affiche_courte(m)}, NBA, {quand(m)} : classement, forme et joueurs clés des deux équipes. Le % de l'algo est gratuit avec un compte.",
                        f"{affiche_courte(m)}, NBA, {quand(m)} : classement et forme des deux équipes. Le % de l'algo est gratuit avec un compte.",
                        f"NBA, {quand(m)} : {m['nom_dom']} reçoit {m['nom_ext']}. Classement et forme des deux équipes."], DESC_MAX)   # 1061
    else:
        corps = f"""<h1>{e(aff)}: NBA prediction, {e(P.jour_txt(m['date'], L))}</h1>
<p class="sub">{e(sous)}</p>
{P.panneau_compte(f"N{m['saison']}_{m['espn']}", '/nba.json', m['nom_dom'], m['nom_ext'], L)}
<div class="panel"><h2>Before the match</h2><p>Before the start, the algo publishes each player's expected stats, computed from the box scores. Its win %, however, is still in its learning phase in the NBA. After the match, this page keeps the result and the box score.</p>
{bloc_appel(L)}</div>
{cles_nba(m, L)}{blocs}{face}<p><a href="{B}/matchs">All NBA matches</a> · <a href="{B}/equipes">Standings</a></p>"""
        titre = titre_a_venir(m, L)                               # 1061
        desc = ajuster([f"{affiche_courte(m)} prediction, NBA, {quand(m, L)}: standings, form and key players of both teams. The algo's % is free with an account.",
                        f"{affiche_courte(m)} prediction, NBA, {quand(m, L)}: standings and form of both teams. The algo's % is free with an account.",
                        f"NBA, {quand(m, L)}: {m['nom_dom']} host {m['nom_ext']}. Standings and form of both teams."], DESC_MAX)   # 1061
    ld = evenement(m, E, L)
    ld['description'] = desc
    return page(titre, desc, f"{BASE}/match/{m['id']}", corps, [ld], L=L, fil=[(aff, f"{B}/match/{m['id']}")],
                script=P.VENIR_JS)


def page_equipe(x, E, J, L='fr'):
    B, fr = base(L), L == 'fr'
    n = (x['v'] + x['d']) or 1
    sa = P.saison_fr(x['matchs'][0]['saison'])
    cl = ligne_classement(x, L)
    N = lambda v: nb(v, 1, L)   # noqa: E731
    kpi = (f'<div class="kpi"><div><b>{x["v"]} – {x["d"]}</b><span>{tx(L, "victoires – défaites", "wins – losses")}</span></div>'
           + (f'<div><b>{P.rang_txt(x["rang"], L)}</b><span>{e(conf_txt(x["conf"], L))}</span></div>' if x.get('rang') else '')
           + f'<div><b>{x["vd"]} – {x["dd"]}</b><span>{tx(L, "à domicile", "at home")}</span></div>'
           f'<div><b>{x["ve"]} – {x["de"]}</b><span>{tx(L, "à l&#x27;extérieur", "away")}</span></div>'
           f'<div><b>{N(x["pour"] / n)}</b><span>{tx(L, "points marqués par match", "points scored per match")}</span></div>'
           f'<div><b>{N(x["contre"] / n)}</b><span>{tx(L, "points encaissés par match", "points conceded per match")}</span></div></div>')
    venir = ''
    if x['venir']:
        venir = (f'<div class="panel"><h2>{tx(L, "Prochains matchs", "Upcoming matches")}</h2><ul class="l">'
                 + ''.join(ligne_venir(m, L) for m in x['venir']) + f'</ul>{bloc_appel(L)}</div>')
    res = ''.join(f'<li>{ligne_resultat(m, x["code"], E, L)}</li>' for m in x['matchs'][::-1])
    eff = P.joueurs_equipe(J, (COMP, x['code']))[:P.PRINCIPAUX]
    lignes = ''.join(f'<tr><td class="n">{lien_joueur(J, j["pid"], L=L)}</td><td>{m["n"]}</td><td>{N(m["min"])}</td><td><b>{N(m["pts"])}</b></td>'
                     f'<td>{N(m["reb"])}</td><td>{N(m["pd"])}</td></tr>' for j, m in eff)
    if not eff:
        effectif = ''
    elif fr:
        effectif = ('<div class="panel"><h2>Joueurs principaux</h2><p><small>Moyennes réelles par match cette saison.</small></p><table><tr><th>Joueur</th>'
                    f'<th>Matchs</th><th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th></tr>{lignes}</table></div>')
    else:
        effectif = ('<div class="panel"><h2>Main players</h2><p><small>Real averages per match this season.</small></p><table><tr><th>Player</th>'
                    f'<th>Matches</th><th>Min</th><th>Pts</th><th>Reb</th><th>Ast</th></tr>{lignes}</table></div>')
    conf = sorted((y for y in E.values() if y['conf'] == x['conf'] and y.get('rang')), key=lambda y: y['rang'])
    tableau = (f'<div class="panel"><h2>{e(tx(L, "Classement de la " + conf_txt(x["conf"]), conf_txt(x["conf"], L) + " standings"))}</h2>'
               f'<table><tr><th>{tx(L, "Équipe", "Team")}</th><th>{tx(L, "V", "W")}</th><th>{tx(L, "D", "L")}</th></tr>'
               + ''.join(f'<tr><td class="n">{y["rang"]}. ' + (f'<b>{e(y["nom"])}</b>' if y is x else lien_equipe(E, y['code'], L))
                         + f'</td><td>{y["v"]}</td><td>{y["d"]}</td></tr>' for y in conf) + '</table></div>') if conf else ''
    if fr:
        corps = f"""<h1>{e(x['nom'])} : pronostics et résultats NBA {sa}</h1>
<p class="sub">NBA · {e(conf_txt(x['conf']))} · saison {sa}</p>
<div class="panel"><h2>Bilan de la saison</h2>{kpi}{f'<p>Classement : {cl}</p>' if cl else ''}</div>
{venir}{effectif}{tableau}<div class="panel"><h2>Matchs de la saison</h2><ul class="l">{res}</ul></div>
<p><a href="{B}/matchs">Matchs NBA</a> · <a href="{B}/equipes">Toutes les équipes</a></p>"""
        titre = f"{x['nom']} : pronostics et résultats NBA {sa}"
        desc = (f"{x['nom']} en NBA {sa} : {P.pluriel(x['v'], 'victoire')}, {P.pluriel(x['d'], 'défaite')}"
                + (f", {P.rang_fr(x['rang'])} de la {conf_txt(x['conf'])}" if x.get('rang') else '')
                + f", {nb(x['pour'] / n)} points marqués par match. Domicile et extérieur, prochains matchs, résultats et joueurs.")
        desc = ajuster([desc, desc.replace(' Domicile et extérieur, prochains matchs, résultats et joueurs.', ' Calendrier, résultats et joueurs.')], DESC_MAX)   # 1061
    else:
        corps = f"""<h1>{e(x['nom'])}: NBA {sa} predictions and results</h1>
<p class="sub">NBA · {e(conf_txt(x['conf'], L))} · {sa} season</p>
<div class="panel"><h2>Season record</h2>{kpi}{f'<p>Standings: {cl}</p>' if cl else ''}</div>
{venir}{effectif}{tableau}<div class="panel"><h2>Season matches</h2><ul class="l">{res}</ul></div>
<p><a href="{B}/matchs">NBA matches</a> · <a href="{B}/equipes">All teams</a></p>"""
        titre = f"{x['nom']}: NBA {sa} predictions and results"
        desc = (f"{x['nom']} in the NBA {sa}: {P.compte(x['v'], 'win')}, {P.compte(x['d'], 'loss', 'losses')}"
                + (f", {P.rang_txt(x['rang'], L)} in the {conf_txt(x['conf'], L)}" if x.get('rang') else '')
                + f", {N(x['pour'] / n)} points scored per match. Home and away, upcoming matches, results and players.")
        desc = ajuster([desc, desc.replace(' Home and away, upcoming matches, results and players.', ' Schedule, results and players.')], DESC_MAX)   # 1061
    import profil_basket as PB                                   # 889 : le profil de ses matchs (sans « % » : le % NBA est en rodage)
    pf, faq = PB.bloc_equipe('N', x['code'], x['nom'], P.PROFIL['P'], P.PROFIL['G'], L, pct=False)
    if pf and P.PROFIL.get('M'):                                  # 894 : vers la page Comparer
        pf += ('<p><a href="' + B + '/comparer?c=N&amp;a=' + x['code'] + '">' + tx(L, 'Comparer avec une autre équipe →', 'Compare with another team →') + '</a></p>')
    if pf:
        corps = corps.replace('<div class="panel"><h2>Matchs de la saison</h2>', pf + '<div class="panel"><h2>Matchs de la saison</h2>', 1) \
            .replace('<div class="panel"><h2>Season matches</h2>', pf + '<div class="panel"><h2>Season matches</h2>', 1)
    ld = [{'@context': 'https://schema.org', '@type': 'SportsTeam', 'name': x['nom'], 'sport': 'Basketball',
           'url': f"{SITE}{B}/equipe/{x['slug']}", 'memberOf': {'@type': 'SportsOrganization', 'name': NOM},
           'athlete': [{'@type': 'Person', 'name': j['nom'], 'url': f"{SITE}{B}/joueur/{j['slug']}"} for j, _ in eff]}]
    return page(titre, desc, f"{BASE}/equipe/{x['slug']}", corps, ld + ([faq] if faq else []), og='website', L=L,
                fil=[(x['nom'], f"{B}/equipe/{x['slug']}")])


def page_curiosites(E, auj, L='fr'):
    """889 : /nba/curiosites — les records et curiosités de la NBA (profil des matchs, play-offs, titres), sans « % »."""
    import profil_basket as PB
    B = base(L)
    nom_lien = lambda code: lien_equipe(E, code, L) if code in FRANCHISES else e(code)  # noqa: E731
    h = PB.corps_curiosites('N', P.PROFIL['P'], P.PROFIL['G'], auj, nom_lien, L, pct=False)
    if not h:
        return ''
    corps = (f'<h1>{tx(L, "Records et curiosités de la NBA", "NBA records and curiosities")}</h1>'
             f'<p class="sub">{tx(L, "Les franchises sur les 24 derniers mois (retours, matchs serrés, prolongations, 4e quart-temps, deux matchs en deux jours), puis les play-offs et les titres depuis 2015-16. Des résultats seulement.", "Franchises over the last 24 months (comebacks, close games, overtime, fourth quarter, back-to-backs), then playoffs and titles since 2015-16. Results only.")}</p>'
             f'{h}<p><a href="{B}/equipes">{tx(L, "Toutes les équipes", "All teams")}</a> · <a href="/basket/curiosites">EuroLeague · EuroCup</a></p>')
    return page(tx(L, 'Records et curiosités de la NBA', 'NBA records and curiosities'),
                tx(L, 'Les franchises qui reviennent le plus souvent, les meilleures dans les matchs serrés, en prolongation et en back-to-back, les titres NBA depuis 2016.',
                   'The franchises that come back most often, the best in close games, overtime and back-to-backs, NBA titles since 2016.'),
                f'{BASE}/curiosites', corps, og='website', L=L, fil=[(tx(L, 'Records et curiosités', 'Records and curiosities'), f'{B}/curiosites')])


def page_comparer(E, L='fr'):
    """894 : /nba/comparer — deux franchises côte à côte : profil de leurs matchs (24 derniers mois, « 41 sur 51 », sans
    « % » : le % NBA est en rodage), titres et play-offs depuis 2015-16, face-à-face. Rien sans profil calculé."""
    import profil_basket as PB
    if not P.PROFIL.get('M'):
        return ''
    B = base(L)
    T = sorted(([x['code'], x['nom'], f"{B}/equipe/{x['slug']}"] for k, x in E.items() if k[0] == 'N'), key=lambda t: t[1])
    if len(T) < 2:
        return ''
    D = {'c': {'N': {'nom': NOM, 't': T, 'h2h': PB.face_a_face(P.PROFIL['M'], {k for k in E if k[0] == 'N'}).get('N', {}),
                     'debut': PB.DEBUT['N'], 'phase': tx(L, 'Play-offs', 'Playoffs')}}}
    intro = (f'<h1>{tx(L, "Comparer deux équipes NBA", "Compare two NBA teams")}</h1>'
             f'<p class="sub">{tx(L, "Choisis deux franchises pour voir le profil de leurs matchs, leurs titres, leurs play-offs et leur face-à-face.", "Pick two franchises to see how their games go, their titles, their playoffs and their head to head.")}</p>')
    pied = tx(L, "Profil des matchs : 24 derniers mois. Titres, play-offs et face-à-face : depuis 2015-16. Des résultats seulement.",
              'Game profile: last 24 months. Titles, playoffs and head to head: since 2015-16. Results only.') + \
        (f' <a href="{pre(L)}/basket/comparer">EuroLeague · EuroCup</a>' if any(k[0] in 'EU' for k in P.PROFIL.get('P') or {}) else '')
    return page(tx(L, 'Comparer deux équipes NBA', 'Compare two NBA teams'),
                tx(L, 'Deux franchises NBA côte à côte : retours, matchs serrés, prolongations, titres, play-offs et face-à-face.',
                   'Two NBA franchises side by side: comebacks, close games, overtime, titles, playoffs and head to head.'),
                f'{BASE}/comparer', PB.comparer_corps(D, L, intro, pied), og='website', L=L,
                fil=[(tx(L, 'Comparer deux équipes', 'Compare two teams'), f'{B}/comparer')], script=PB.comparer_js(False))


def projections_offertes(libre):
    """926 (13/12/2026, Lucas : « on fait tout ») : les projections des joueurs que la version libre publie déjà (les
    matchs offerts du jour, non verrouillés, à venir) : {pid sans « N: »: (début, match, s)}, le plus proche d'abord.
    Rien d'autre : un match verrouillé n'a pas de joueurs dans la version libre."""
    out = {}
    for m in (libre or {}).get('matchs') or []:
        if m.get('verrou') or m.get('statut') != 'a_venir' or not m.get('debut'):
            continue
        for c in ('dom', 'ext'):
            for jj in (m.get('joueurs') or {}).get(c) or []:
                pid = str(jj.get('id', '')).split(':', 1)[-1]
                if pid and jj.get('s') and (pid not in out or m['debut'] < out[pid][0]):
                    out[pid] = (m['debut'], m, jj['s'])
    return out


STATS_BILAN = (('points', 'Points', 'Points'), ('rebonds', 'Rebonds', 'Rebounds'), ('passes', 'Passes décisives', 'Assists'),
               ('minutes', 'Minutes', 'Minutes'), ('pts_reb_pas', 'Points + rebonds + passes', 'Points + rebounds + assists'))


def bilan_visible(B, auj):
    """932 : {stat: {n, dedans_pct, dessous_pct}} des projections NBA notées (basket/projections_suivi.py, bilan publié dans
    la version libre), seulement après BILAN_JOURS jours de suivi et pour les statistiques d'au moins BILAN_MIN_N cas."""
    try:
        depuis = dt.date.fromisoformat(str((B or {}).get('depuis')))
    except ValueError:
        return {}
    if (auj - depuis).days < BILAN_JOURS:
        return {}
    X = (B or {}).get(COMP) or {}
    return {k: v for k, v in X.items() if isinstance(v, dict) and (v.get('n') or 0) >= BILAN_MIN_N}


def page_bilan_projections(B, auj, L='fr'):
    """932 : /nba/bilan-projections — les projections publiées avant chaque match, contre le réel (version libre)."""
    V = bilan_visible(B, auj)
    lig = ''.join(f'<tr><td class="n">{lf if L == "fr" else le}</td><td>{V[k]["n"]}</td><td><b>{nb(V[k]["dedans_pct"], 1, L)}{tx(L, " %", "%")}</b></td>'
                  f'<td>{nb(V[k]["dessous_pct"], 1, L)}{tx(L, " %", "%")}</td></tr>' for k, lf, le in STATS_BILAN if k in V)
    if not lig:
        return None
    Bs, dep = base(L), dt.date.fromisoformat(str(B['depuis']))
    if L == 'fr':
        titre = 'Projections NBA des joueurs : le bilan, contre le réel'
        desc = (f"Les projections de l'algo pour chaque joueur NBA, publiées avant le match, comparées aux statistiques réelles depuis le "
                f"{P.jour_txt(dep, L)} : part des valeurs dans la fourchette « 8 fois sur 10 » et sous la valeur centrale.")
        corps = (f'<h1>{titre}</h1><p class="sub">NBA · depuis le {P.jour_txt(dep, L)} · mis à jour le {P.jour_txt(auj, L)}</p>'
                 '<div class="panel"><p>Avant chaque match, l\'algo publie pour chaque joueur une valeur attendue et une fourchette « 8 fois sur '
                 '10 ». Ici, ces projections <b>figées avant le match</b> sont comparées à ce que le joueur a vraiment fait (joueurs entrés en jeu). '
                 'Une fourchette juste contient environ <b>80 %</b> des valeurs réelles ; une valeur centrale juste en laisse environ <b>50 %</b> en dessous.</p>'
                 f'<table class="cp"><tr><th>Statistique</th><th>Cas</th><th>Dans la fourchette</th><th>Sous la valeur centrale</th></tr>{lig}</table>'
                 '<p><small>Aucune statistique n\'est montrée avant 30 cas. Tout est compté, bons et mauvais jours.</small></p></div>')
    else:
        titre = 'NBA player projections: the record, against reality'
        desc = (f"The algo's projection for each NBA player, published before the match, compared with real stats since "
                f"{P.jour_txt(dep, L)}: share inside the “8 times out of 10” range and below the central figure.")
        corps = (f'<h1>{titre}</h1><p class="sub">NBA · since {P.jour_txt(dep, L)} · updated {P.jour_txt(auj, L)}</p>'
                 '<div class="panel"><p>Before each match, the algo publishes an expected figure and an “8 times out of 10” range for every '
                 'player. Here, those projections, <b>frozen before the match</b>, are compared with what the player really did (players who played). '
                 'A sound range holds about <b>80%</b> of real values; a sound central figure leaves about <b>50%</b> below it.</p>'
                 f'<table class="cp"><tr><th>Stat</th><th>Cases</th><th>Inside the range</th><th>Below the central figure</th></tr>{lig}</table>'
                 '<p><small>No stat is shown before 30 cases. Everything counts, good and bad days.</small></p></div>')
    corps += liens_nba(L, 'bilan-projections')
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{Bs}/bilan-projections',
           'inLanguage': L, 'dateModified': auj.isoformat()}]
    return page(titre, desc, f'{BASE}/bilan-projections', corps, ld, og='website', L=L,
                fil=[(tx(L, 'Bilan des projections', 'Projection record'), f'{Bs}/bilan-projections')])


def ligne_bilan_joueur(auj, L='fr'):
    """932 : une ligne sur la page d'un joueur (points), renvoi vers le bilan complet."""
    V = bilan_visible(BILAN_PROJ, auj).get('points')
    if not V:
        return ''
    Bs = base(L)
    return (f'<p><small>{tx(L, "Les projections de points de l’algo, figées avant chaque match NBA", "The algo’s points projections, frozen before each NBA match")} : '
            f'<b>{nb(V["dedans_pct"], 1, L)}{tx(L, " %", "%")}</b> {tx(L, "des valeurs réelles dans la fourchette", "of real values inside the range")} '
            f'({V["n"]} {tx(L, "cas", "cases")}). <a href="{Bs}/bilan-projections">{tx(L, "Le bilan complet", "Full record")}</a></small></p>')


def bloc_projection_joueur(pid, L='fr'):
    """926 : « La projection de l'algo » pour son prochain match, quand ce match est offert (points, rebonds, passes :
    valeur centrale et fourchette). Sinon, rien (le renvoi vers l'appli suit)."""
    x = PROJ_JOUEURS.get(pid)
    if not x:
        return ''
    _, m, S = x
    fr = L == 'fr'
    lig = ''
    for k, lf, le in (('points', 'Points', 'Points'), ('rebonds', 'Rebonds', 'Rebounds'), ('passes', 'Passes décisives', 'Assists'),
                      ('minutes', 'Minutes', 'Minutes')):
        v = S.get(k)
        if v and len(v) >= 3:
            lig += (f'<tr><td>{lf if fr else le}</td><td><b>{nb(v[0], 1, L)}</b></td>'
                    f'<td>{nb(v[1], 0, L)} – {nb(v[2], 0, L)}</td></tr>')
    if not lig:
        return ''
    vs = f"{(m.get('dom') or {}).get('nom', '')} – {(m.get('ext') or {}).get('nom', '')}"
    if fr:
        return (f'<div class="panel"><h2>La projection de l\'algo pour son prochain match</h2><p>{e(vs)} (match offert du jour)</p>'
                f'<table><tr><th>Stat</th><th>Attendu</th><th>Fourchette</th></tr>{lig}</table>'
                '<p><small>Calculée avant le rapport des blessures de la veille au soir : elle peut bouger. La version à jour, '
                'et celle de chaque joueur pour chaque match, est dans l\'appli.</small></p></div>')
    return (f'<div class="panel"><h2>The algo\'s projection for his next match</h2><p>{e(vs)} (free match of the day)</p>'
            f'<table><tr><th>Stat</th><th>Expected</th><th>Range</th></tr>{lig}</table>'
            '<p><small>Computed before the evening injury report: it can move. The live version, and every player\'s '
            'projection for every match, is in the app.</small></p></div>')


def page_joueur(j, E, J, L='fr'):
    B, fr = base(L), L == 'fr'
    moy = P.moyennes(j['lignes'])
    eq = E.get(j['equipe'])
    code = j['equipe'][1]
    sa = P.saison_fr(j['lignes'][0][0]['saison'])
    nom_eq = FRANCHISES[code][0]
    N = lambda v: nb(v, 1, L)   # noqa: E731

    def pct(v):
        return N(v) + tx(L, ' %', '%') if v is not None else '–'

    def tirs(r, t, p):                                           # « 3,0 sur 6,0 (50,0 %) » · « 3.0 of 6.0 (50.0%) »
        return f"{N(moy[r])} {tx(L, 'sur', 'of')} {N(moy[t])} ({pct(moy[p])})"
    nm = P.note_moyenne('N', j['lignes'])                         # 935
    kpi = ('<div class="kpi">' + ''.join(f'<div><b>{v}</b><span>{l}</span></div>' for v, l in (
        (moy['n'], 'matchs joués' if fr else 'matches played'), (N(moy['min']), 'minutes'), (N(moy['pts']), 'points'),
        (N(moy['reb']), 'rebonds' if fr else 'rebounds'), (N(moy['pd']), 'passes décisives' if fr else 'assists'))
        + (((nm, tx(L, 'note de performance', 'performance score')),) if nm is not None else ())) + '</div>')
    detail = (f'<table><tr><th>{tx(L, "Par match", "Per match")}</th><th>{tx(L, "Moyenne", "Average")}</th></tr>'
              + ''.join(f'<tr><td>{l}</td><td>{v}</td></tr>' for l, v in (
                  ('Interceptions' if fr else 'Steals', N(moy['int'])), ('Contres' if fr else 'Blocks', N(moy['ctr'])),
                  ('Balles perdues' if fr else 'Turnovers', N(moy['bp'])),
                  ('Rebonds offensifs' if fr else 'Offensive rebounds', N(moy['ro'])),
                  ('Rebonds défensifs' if fr else 'Defensive rebounds', N(moy['rd'])),
                  ('Tirs à 2 points' if fr else 'Two-pointers', tirs('t2r', 't2t', 'p2')),
                  ('Tirs à 3 points' if fr else 'Three-pointers', tirs('t3r', 't3t', 'p3')),
                  ('Lancers francs' if fr else 'Free throws', tirs('lfr', 'lft', 'plf')))) + '</table>')
    lignes = ''
    for m, c, v in j['lignes'][::-1]:
        dom = c == m['dom']
        pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
        jour = f'{m["date"].day:02d}/{m["date"].month:02d}' if fr else f'{m["date"].day} {P.MOIS_ANGLAIS[m["date"].month - 1][:3]}'
        gagne = pf > pc
        lignes += (f'<tr><td class="n">{jour} · {P.lieu(dom, L)} {lien_equipe(E, m["ext"] if dom else m["dom"], L, court=True)} · '
                   f'<a href="{B}/match/{m["id"]}"><span class="{"ok" if gagne else "ko"}">{tx(L, "V", "W") if gagne else tx(L, "D", "L")}</span> {pf}-{pc}</a></td>'
                   f'<td>{round(v["min"])}</td><td><b>{v["pts"]:.0f}</b></td><td>{v["reb"]:.0f}</td><td>{v["pd"]:.0f}</td>'
                   f'<td>{v["int"]:.0f}</td><td>{v["ctr"]:.0f}</td>{P.case_note(P.note_perf("N", v))}</tr>')   # 935
    suite = (eq or {}).get('venir') or []                        # le prochain match de son équipe (l'affiche seulement)
    prochain = (f'<p>{tx(L, "Prochain match :", "Next match:")} <a href="{B}/match/{suite[0]["id"]}">{e(P.versus(suite[0], L))}</a> '
                f'<small>({e(P.quand_txt(suite[0]["date"], suite[0]["heure"], L))})</small></p>') if suite else ''
    l_eq = lien_equipe(E, code, L)
    rep, phrase = P.reperes(j['lignes'], L)                      # « Ses repères sur les 10 derniers matchs » (791, 803 : + minutes)
    rep += bloc_projection_joueur(j['pid'], L)                   # 926
    rep += ligne_bilan_joueur(BILAN_JOUR.get('auj') or dt.date.today(), L)   # 932
    rep += P.panneau_zones(NOUV_NBA.get('zt'), (NOUV_NBA.get('jz') or {}).get(j['pid']), L)   # 940
    if fr:
        corps = f"""<h1>{e(j['nom'])} : statistiques NBA {sa}</h1>
<p class="sub">{l_eq} · NBA · saison {sa}</p>
<div class="panel"><h2>Moyennes réelles par match</h2>{kpi}{detail}</div>
{rep}<div class="panel"><h2>Ses matchs</h2><table><tr><th>Match</th><th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th><th>Int</th><th>Ctr</th><th>Note</th></tr>{lignes}</table>{P.legende_note('N', L)}</div>
<div class="panel">{prochain}<p>Avant chaque match de {e(nom_eq)} :</p>{bloc_appel(L)}</div>
<p>{l_eq} · <a href="{B}/joueurs">Tous les joueurs</a></p>"""
        titre = f"{j['nom']} : statistiques NBA {sa}"
        desc = (f"{j['nom']} ({nom_eq}, NBA {sa}) : {nb(moy['pts'])} points, {nb(moy['reb'])} rebonds et {nb(moy['pd'])} passes "
                f"décisives de moyenne en {P.pluriel(moy['n'], 'match')}. " + (phrase + ' ' if phrase else '') + "Ses statistiques match par match.")
    else:
        corps = f"""<h1>{e(j['nom'])}: NBA {sa} stats</h1>
<p class="sub">{l_eq} · NBA · {sa} season</p>
<div class="panel"><h2>Real averages per match</h2>{kpi}{detail}</div>
{rep}<div class="panel"><h2>His matches</h2><table><tr><th>Match</th><th>Min</th><th>Pts</th><th>Reb</th><th>Ast</th><th>Stl</th><th>Blk</th><th>Score</th></tr>{lignes}</table>{P.legende_note('N', L)}</div>
<div class="panel">{prochain}<p>Before each {e(nom_eq)} match:</p>{bloc_appel(L)}</div>
<p>{l_eq} · <a href="{B}/joueurs">All players</a></p>"""
        titre = f"{j['nom']}: NBA {sa} stats"
        desc = (f"{j['nom']} ({nom_eq}, NBA {sa}): {N(moy['pts'])} points, {N(moy['reb'])} rebounds and {N(moy['pd'])} assists "
                f"on average in {P.compte(moy['n'], 'match', 'matches')}. " + (phrase + ' ' if phrase else '') + "His stats match by match.")
    if len(titre) + len(nom_eq) + 3 <= 65:                        # la franchise dans le titre s'il tient sans être coupé par Google
        titre += f" ({nom_eq})"
    ld = [{'@context': 'https://schema.org', '@type': 'Person', 'name': j['nom'], 'url': f"{SITE}{B}/joueur/{j['slug']}",
           'jobTitle': tx(L, 'Joueur de basket', 'Basketball player'),
           'memberOf': {'@type': 'SportsTeam', 'name': nom_eq, **({'url': f"{SITE}{B}/equipe/{eq['slug']}"} if eq else {})}}]
    return page(titre, desc, f"{BASE}/joueur/{j['slug']}", corps, ld, og='profile', L=L,
                fil=([(nom_eq, f"{B}/equipe/{eq['slug']}")] if eq else [(tx(L, 'Joueurs', 'Players'), f'{B}/joueurs')])
                + [(j['nom'], f"{B}/joueur/{j['slug']}")])


def classements(E, L='fr'):
    """Les deux conférences, chaque équipe vers sa page : victoires, défaites, domicile, extérieur, points par match."""
    out = ''
    for conf in CONFS:
        Lg = sorted((x for x in E.values() if x['conf'] == conf), key=lambda x: (x.get('rang') or 99, x['nom']))
        if not Lg:
            continue
        lignes = ''.join(
            f'<tr><td class="n">{(str(x["rang"]) + ". ") if x.get("rang") else ""}{lien_equipe(E, x["code"], L)}</td><td>{x["v"]}</td><td>{x["d"]}</td>'
            f'<td>{x["vd"]}-{x["dd"]}</td><td>{x["ve"]}-{x["de"]}</td><td>{nb(x["pour"] / ((x["v"] + x["d"]) or 1), 1, L)}</td>'
            f'<td>{nb(x["contre"] / ((x["v"] + x["d"]) or 1), 1, L)}</td></tr>' for x in Lg)
        tete = ('<th>Équipe</th><th>V</th><th>D</th><th>Domicile</th><th>Extérieur</th><th>Pts marqués</th><th>Pts encaissés</th>' if L == 'fr'
                else '<th>Team</th><th>W</th><th>L</th><th>Home</th><th>Away</th><th>Pts scored</th><th>Pts conceded</th>')
        titre = f"NBA · {conf_txt(conf)}" if L == 'fr' else f"NBA · {conf_txt(conf, L)}"
        out += f'<div class="panel"><h2>{e(titre)}</h2><table><tr>{tete}</tr>{lignes}</table></div>'
    return out


def page_projection(PR, E, saison, auj, L='fr'):
    """873 : /nba/projection — la projection de fin de saison régulière, conférence par conférence (version libre :
    previsions_nba.projection_nba, en rodage). Les chances de chaque zone et de chaque place ; jamais le % d'un match."""
    G = [g for g in (PR or {}).get(COMP) or [] if g.get('equipes')]
    if not G:
        return None
    B, sa = base(L), P.saison_fr(saison)
    corps = ''
    for g in G:
        conf = 'E' if g['groupe'] == 'Est' else 'O'
        zones = g['zones_fr' if L == 'fr' else 'zones_en']
        T = sorted(g['equipes'].items(), key=lambda kv: (kv[1]['rang_moy'], -kv[1]['v_att']))
        tete = ''.join(f'<th>{e(z.split(" directs")[0])}</th>' for z in zones[:-1])
        lignes = ''.join(
            f'<tr><td class="n">{lien_equipe(E, c, L, court=True)}</td><td>{x["v"]}–{x["d"]}</td><td><b>{P.nb(x["v_att"], 1, L)}</b><br>'
            f'<small>{x["v_bas"]}–{x["v_haut"]}</small></td>' + ''.join(f'<td>{P.pc(v, L)}</td>' for v in x['zones'][:-1])
            + f'<td>{P.pc(x["premier"], L)}</td></tr>' for c, x in T)
        chaleur = ''.join(f'<tr><td class="n">{lien_equipe(E, c, L, court=True)}</td>' + ''.join(P.case_chaleur(v, L) for v in x['places']) + '</tr>'
                          for c, x in T)
        corps += (f'<div class="panel"><h2>{e(tx(L, "NBA · " + conf_txt(conf), "NBA · " + conf_txt(conf, L)))}</h2><table class="cp"><tr>'
                  f'<th>{tx(L, "Équipe", "Team")}</th><th>{tx(L, "Bilan", "Record")}</th><th>{tx(L, "V. att.", "Proj. W")}</th>{tete}<th>{tx(L, "1er", "1st")}</th></tr>'
                  f'{lignes}</table></div><div class="panel"><h2>{tx(L, "Chances de finir à chaque place", "Chances of finishing in each position")} · '
                  f'{e(conf_txt(conf, L))}</h2><table class="cp hm"><tr><th>{tx(L, "Équipe", "Team")}</th>'
                  + ''.join(f'<th>{i}</th>' for i in range(1, len(T) + 1)) + f'</tr>{chaleur}</table></div>')
    if L == 'fr':
        intro = (f'<h1>Projection NBA {sa} : chances de playoffs et de play-in de chaque équipe</h1>'
                 f'<p class="sub">Basket · saison {sa} · calculée le {P.jour_txt(auj, L)} · 🧪 en rodage</p>'
                 f'<div class="panel"><p>L\'algorithme de Game Set Algo joue <b>10 000 fois la fin de la saison régulière</b> : chaque match '
                 f'restant du calendrier est tiré au sort avec le % de victoire de l\'algo NBA, puis chaque conférence est classée (victoires, '
                 f'puis confrontations directes, puis écart de points). <b>1 à 6</b> : playoffs directs ; <b>7 à 10</b> : play-in.</p>'
                 f'<p><small>En NBA, l\'algo est en rodage : il apprend au fil des matchs. Une projection, pas une certitude ; aucun conseil. '
                 f'<b>V. att.</b> : victoires attendues ; dessous, 8 saisons simulées sur 10.</small></p></div>')
        titre = f"Projection NBA {sa} : chances de playoffs et de play-in de chaque équipe (Est et Ouest)"
        desc = (f"Projection de fin de saison NBA {sa} par algorithme : victoires attendues, chances de playoffs directs, de play-in "
                f"et de finir à chaque place dans les conférences Est et Ouest, recalculées chaque jour.")
    else:
        intro = (f'<h1>NBA {sa} projections: each team\'s playoff and play-in chances</h1>'
                 f'<p class="sub">Basketball · {sa} season · calculated on {P.jour_txt(auj, L)} · 🧪 learning</p>'
                 f'<div class="panel"><p>The Game Set Algo algorithm plays the rest of the regular season <b>10,000 times</b>: each remaining '
                 f'match on the schedule is drawn with the NBA algo\'s win %, then each conference is ranked (wins, then head-to-head, then '
                 f'points difference). <b>1 to 6</b>: straight to the playoffs; <b>7 to 10</b>: play-in.</p>'
                 f'<p><small>In the NBA, the algo is still learning match after match. A projection, not a certainty; no advice. '
                 f'<b>Proj. W</b>: projected wins; below, 8 simulated seasons out of 10.</small></p></div>')
        titre = f"NBA {sa} projections: each team's playoff and play-in chances (East and West)"
        desc = (f"NBA {sa} end-of-season projections by algorithm: projected wins, chances of reaching the playoffs, the play-in and of "
                f"finishing in each position in the Eastern and Western Conferences, updated daily.")
    corps = intro + corps + f'<p><a href="{B}/equipes">{tx(L, "Équipes et classements NBA", "NBA teams and standings")}</a> · <a href="{B}/matchs">{tx(L, "Matchs NBA", "NBA matches")}</a></p>'
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/projection',
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': 'NBA', 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/projection', corps, ld, og='website', L=L, fil=[(tx(L, 'Projection', 'Projections'), f'{B}/projection')])


# ------------------------------------------------------------------------------------------------- 874
# 874 (11/12/2026, Lucas : « fais 1-2-3-4 ») : /nba/classement-algo (le classement de l'algo NBA, en rodage),
# /nba/stats-avancees (statistiques avancées réelles, pour 100 possessions, rythme par 48 minutes), /nba/meilleurs-…
# (les meilleurs joueurs par statistique, moyennes réelles), et les clés du match sur la page d'un match à venir. Lu dans
# la version libre de la NBA (force, equipes[…].av) ; rien de l'algo sur un match à venir.
SAISON = {'force': {}, 'av': {}}
MEILLEURS_NBA = tuple(x for x in P.MEILLEURS if x[1] != 'eval')        # pas d'évaluation en NBA


def rangs_officiels(E):
    return {x['code']: x.get('rang') for x in E.values()}


def page_classement_algo(E, saison, auj, L='fr'):
    F = {k.split(':', 1)[1]: v for k, v in SAISON['force'].items() if k.startswith(COMP + ':') and (COMP, k.split(':', 1)[1]) in E}
    if len(F) < 3:
        return None
    B, sa = base(L), P.saison_fr(saison)
    lignes = ''
    for c in sorted(F, key=lambda c: F[c]['rang']):
        f, x, a = F[c], E[(COMP, c)], SAISON['av'].get(f'{COMP}:{c}') or {}
        tnd = a.get('tendance')
        fl = '' if tnd is None else (f'<span class="ok">▲{round(tnd)}</span>' if tnd >= 3 else f'<span class="ko">▼{round(-tnd)}</span>' if tnd <= -3 else '=')
        lignes += (f'<tr><td>{f["rang"]}</td><td class="n">{lien_equipe(E, c, L, court=True)}</td><td><b>{P.pc(f["force"], L)}</b></td>'
                   f'<td>{nb(f["att"], 1, L)}</td><td>{nb(f["def"], 1, L)}</td><td>{x["v"]}–{x["d"]}</td><td>{fl}</td></tr>')
    tete = (f'<tr><th>#</th><th style="text-align:left">{tx(L, "Équipe", "Team")}</th><th>{tx(L, "Force", "Strength")}</th><th>{tx(L, "Att.", "Off.")}</th>'
            f'<th>{tx(L, "Déf.", "Def.")}</th><th>{tx(L, "Bilan", "Record")}</th><th>{tx(L, "Forme", "Form")}</th></tr>')
    if L == 'fr':
        intro = (f'<h1>Classement NBA de l\'algorithme {sa} : la vraie force de chaque équipe (power ranking)</h1>'
                 f'<p class="sub">Basket · saison {sa} · calculé le {P.jour_txt(auj, L)} · 🧪 en rodage</p>'
                 '<div class="panel"><p>Le bilan compte les victoires ; l\'algo mesure le <b>niveau de jeu</b>, possession par possession, '
                 'en tenant compte des adversaires, du terrain, du repos et des voyages.</p><p><small><b>Force</b> : % moyen de victoire contre '
                 'chacune des 29 autres équipes, sur terrain neutre. <b>Att. / Déf.</b> : points marqués / encaissés attendus par match. '
                 '<b>Forme</b> : écart de points pour 100 possessions des 5 derniers matchs comparé à la saison (▲ / ▼ au-delà de 3). '
                 'En NBA, l\'algo est en rodage.</small></p></div>')
        titre = f"Classement NBA {sa} de l'algorithme : power ranking des 30 équipes"
        desc = (f"Power ranking NBA {sa} : le classement de l'algorithme de Game Set Algo, force de chaque équipe sur terrain neutre, "
                f"points marqués et encaissés attendus, forme récente. Mis à jour chaque jour.")
    else:
        intro = (f'<h1>NBA {sa} power rankings by algorithm: each team\'s real strength</h1>'
                 f'<p class="sub">Basketball · {sa} season · calculated on {P.jour_txt(auj, L)} · 🧪 learning</p>'
                 '<div class="panel"><p>Records count wins; the algo measures the <b>level of play</b>, possession by possession, taking '
                 'opponents, home court, rest and travel into account.</p><p><small><b>Strength</b>: average win % against each of the other 29 '
                 'teams, on a neutral court. <b>Off. / Def.</b>: expected points scored / conceded per game. <b>Form</b>: net rating of the '
                 'last 5 games compared with the season (▲ / ▼ beyond 3). In the NBA, the algo is still learning.</small></p></div>')
        titre = f"NBA {sa} power rankings by algorithm: all 30 teams"
        desc = (f"NBA {sa} power rankings: the Game Set Algo algorithm's ranking, each team's strength on a neutral court, expected points "
                f"scored and conceded, recent form. Updated daily.")
    corps = intro + f'<div class="panel"><table class="cp">{tete}{lignes}</table></div>' + liens_nba(L, 'classement-algo')
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/classement-algo',
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': 'NBA', 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/classement-algo', corps, ld, og='website', L=L, fil=[(tx(L, "Classement de l'algo", 'Power rankings'), f'{B}/classement-algo')])


def page_stats_avancees(E, saison, auj, L='fr'):
    AV = {k.split(':', 1)[1]: v for k, v in SAISON['av'].items() if k.startswith(COMP + ':') and (COMP, k.split(':', 1)[1]) in E}
    if len(AV) < 3:
        return None
    B, sa = base(L), P.saison_fr(saison)
    ordre = sorted(AV, key=lambda c: -AV[c]['net'])
    le = lambda c: lien_equipe(E, c, L, court=True)   # noqa: E731
    t1 = ''.join(f'<tr><td class="n">{le(c)}</td><td>{AV[c]["n"]}</td>' + ''.join(P.val_rang(AV[c], k, L, k == 'net') for k, *_ in P.COLONNES_AV) + '</tr>' for c in ordre)
    th = ''.join(f'<th>{f[1] if len(f) == 2 else tx(L, f[1], f[2])}</th>' for f in P.FACTEURS)
    t2 = ''.join(f'<tr><td class="n">{le(c)}</td>' + ''.join(P.val_rang(AV[c], f[0], L) for f in P.FACTEURS) + '</tr>' for c in ordre)
    t3 = ''.join(f'<tr><td class="n">{le(c)}</td>' + ''.join(P.val_rang(AV[c], f[0] + '_c', L) for f in P.FACTEURS) + '</tr>' for c in ordre)
    eff = ''.join(f'<th>{tx(L, c[1], c[2])}</th>' for c in P.COLONNES_AV)
    if L == 'fr':
        corps = (f'<h1>Statistiques avancées NBA {sa} : rythme, offensive et defensive rating, quatre facteurs</h1>'
                 f'<p class="sub">Basket · saison régulière {sa} · feuilles de match · calculées le {P.jour_txt(auj, L)}</p>'
                 '<div class="panel"><p>Tout est ramené à <b>100 possessions</b> (rythme : possessions par 48 minutes). Le petit nombre est le rang sur 30.</p></div>'
                 f'<div class="panel"><h2>Efficacité</h2><table class="cp"><tr><th>Équipe</th><th>Matchs</th>{eff}</tr>{t1}</table></div>'
                 f'<div class="panel"><h2>Les quatre facteurs en attaque</h2><table class="cp"><tr><th>Équipe</th>{th}</tr>{t2}</table>'
                 '<p><small><b>eFG%</b> : réussite au tir, un tir à 3 points comptant 1,5. <b>Pertes</b> : pour 100 possessions. <b>Reb. off.</b> : '
                 'part des rebonds offensifs pris. <b>LF / tir</b> : lancers francs réussis pour 100 tirs tentés.</small></p></div>'
                 f'<div class="panel"><h2>Les quatre facteurs en défense (adversaires)</h2><table class="cp"><tr><th>Équipe</th>{th}</tr>{t3}</table></div>')
        titre = f"Statistiques avancées NBA {sa} : rythme, offensive et defensive rating, quatre facteurs"
        desc = (f"Statistiques avancées des 30 équipes NBA {sa} : possessions, points pour 100 possessions en attaque et en défense, eFG%, "
                f"pertes, rebonds offensifs, lancers francs. Mises à jour après chaque soir de matchs.")
    else:
        corps = (f'<h1>NBA {sa} advanced stats: pace, offensive and defensive rating, four factors</h1>'
                 f'<p class="sub">Basketball · {sa} regular season · box scores · calculated on {P.jour_txt(auj, L)}</p>'
                 '<div class="panel"><p>Everything per <b>100 possessions</b> (pace: possessions per 48 minutes). The small number is the rank out of 30.</p></div>'
                 f'<div class="panel"><h2>Efficiency</h2><table class="cp"><tr><th>Team</th><th>Games</th>{eff}</tr>{t1}</table></div>'
                 f'<div class="panel"><h2>Four factors on offence</h2><table class="cp"><tr><th>Team</th>{th}</tr>{t2}</table>'
                 '<p><small><b>eFG%</b>: shooting with a three counting as 1.5. <b>TOV%</b>: per 100 possessions. <b>ORB%</b>: share of '
                 'offensive rebounds grabbed. <b>FT rate</b>: free throws made per 100 field-goal attempts.</small></p></div>'
                 f'<div class="panel"><h2>Four factors on defence (opponents)</h2><table class="cp"><tr><th>Team</th>{th}</tr>{t3}</table></div>')
        titre = f"NBA {sa} advanced stats: pace, offensive and defensive rating, four factors"
        desc = (f"NBA {sa} team advanced stats for all 30 teams: possessions, points per 100 possessions on offence and defence, eFG%, "
                f"turnovers, offensive rebounds, free throws. Updated after every night of games.")
    corps += liens_nba(L, 'stats-avancees')
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/stats-avancees',
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': 'NBA', 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/stats-avancees', corps, ld, og='website', L=L, fil=[(tx(L, 'Statistiques avancées', 'Advanced stats'), f'{B}/stats-avancees')])


def liens_nba(L='fr', sauf=None):
    B = base(L)
    P_ = [('projection', tx(L, 'Projection de fin de saison', 'Season projection')), ('classement-algo', tx(L, "Classement de l'algo", 'Power rankings')),
          ('stats-avancees', tx(L, 'Statistiques avancées', 'Advanced stats')), ('meilleurs-joueurs', tx(L, 'Meilleurs joueurs', 'Stat leaders')),
          ('bilan-projections', tx(L, 'Bilan des projections', 'Projection record')),
          ('equipe-type', tx(L, 'Équipe type de la semaine', 'Team of the week')), ('defense-par-poste', tx(L, 'Défense par poste', 'Defence by position'))]
    existe = {'projection': bool(PROJECTION.get(COMP)), 'classement-algo': bool(SAISON['force']), 'stats-avancees': bool(SAISON['av']),
              'meilleurs-joueurs': True, 'bilan-projections': bool(bilan_visible(BILAN_PROJ, BILAN_JOUR.get('auj') or dt.date.today())),
              'equipe-type': bool(((NOUV_NBA.get('et') or {}).get(COMP) or {}).get('cinq')), 'defense-par-poste': (NOUV_NBA.get('dp') or {}).get('n_equipes', 0) >= 4}   # 940
    return '<p>' + ' · '.join(f'<a href="{B}/{c}">{t}</a>' for c, t in P_ if c != sauf and existe[c]) + f' · <a href="{B}/equipes">{tx(L, "Classements", "Standings")}</a></p>'


def page_meilleurs_nba(J, E, saison, auj, sl_stat, L='fr'):
    B, sa = base(L), P.saison_fr(saison)
    garder = lambda j: True   # noqa: E731
    lj = lambda j: lien_joueur(J, j['pid'], L=L)   # noqa: E731
    le = lambda j: lien_equipe(E, j['equipe'][1], L, court=True)   # noqa: E731
    regle = tx(L, "Moyennes réelles par match, saison en cours ; au moins la moitié des matchs de son équipe joués.",
               "Real averages per game, current season; at least half of the team's games played.")
    autres = ' · '.join(f'<a href="{B}/meilleurs-{x[0]}">{tx(L, x[2], x[3])}</a>' for x in MEILLEURS_NBA if x[0] != sl_stat)
    if sl_stat is None:
        corps = ''
        for s_, cle, tf, te, uf, ue, court in MEILLEURS_NBA:
            rows = P.meilleurs(J, garder, cle, 5)
            if rows:
                corps += (f'<div class="panel"><h2>{tx(L, tf, te)}</h2>{P.table_meilleurs(rows, cle, lj, le, L)}'
                          f'<p><a href="{B}/meilleurs-{s_}">{tx(L, "Le classement complet →", "Full ranking →")}</a></p></div>')
        if not corps:
            return None
        titre = tx(L, f"Meilleurs joueurs NBA {sa} : marqueurs, rebondeurs, passeurs", f"NBA {sa} stat leaders: points, rebounds, assists")
        desc = tx(L, f"Les meilleurs joueurs NBA {sa} statistique par statistique : points, rebonds, passes, interceptions, contres et tirs à 3 points "
                     f"par match. Mis à jour après chaque soir de matchs.",
                  f"The best NBA {sa} players stat by stat: points, rebounds, assists, steals, blocks and three-pointers per game. "
                  f"Updated after every night of games.")
        corps = f'<h1>{e(tx(L, f"Meilleurs joueurs NBA {sa} : les leaders de chaque statistique", f"NBA {sa} stat leaders"))}</h1><p class="sub">{e(regle)}</p>' + corps
        chemin, fil = f'{BASE}/meilleurs-joueurs', [(tx(L, 'Meilleurs joueurs', 'Stat leaders'), f'{B}/meilleurs-joueurs')]
    else:
        s_, cle, tf, te, uf, ue, court = next(x for x in MEILLEURS_NBA if x[0] == sl_stat)
        rows = P.meilleurs(J, garder, cle)
        if len(rows) < 3:
            return None
        j1, n1, v1 = rows[0][0], rows[0][1], rows[0][2]
        titre = tx(L, f"{tf} NBA {sa} : classement des {uf}", f"NBA {sa} {te.lower()}: {ue} leaders")
        desc = tx(L, f"{tf} NBA {sa} : {P.nom_joueur_txt(j1['nom'])} en tête avec {nb(v1, 1, L)} {uf} ({n1} matchs). Le classement complet, "
                     f"mis à jour après chaque soir de matchs.",
                  f"NBA {sa} {te.lower()}: {P.nom_joueur_txt(j1['nom'])} leads with {nb(v1, 1, L)} {ue} ({n1} games). The full ranking, "
                  f"updated after every night of games.")
        corps = (f'<h1>{e(tx(L, f"{tf} NBA {sa} : le classement ({uf})", f"NBA {sa} {te.lower()}: {ue} ranking"))}</h1>'
                 f'<p class="sub">{e(regle)} {tx(L, "Calculé le", "Calculated on")} {P.jour_txt(auj, L)}.</p>'
                 f'<div class="panel"><h2>{e(tx(L, tf, te))}</h2>{P.table_meilleurs(rows, cle, lj, le, L)}</div>')
        chemin = f'{BASE}/meilleurs-{s_}'
        fil = [(tx(L, 'Meilleurs joueurs', 'Stat leaders'), f'{B}/meilleurs-joueurs'), (tx(L, tf, te), f'{B}/meilleurs-{s_}')]
    corps += f'<div class="panel"><p>{autres}</p>{liens_nba(L, "meilleurs-joueurs" if sl_stat is None else None)}</div>'
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': SITE + pre(L) + chemin,
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': 'NBA', 'sport': 'Basketball'}}]
    return page(titre, desc, chemin, corps, ld, og='website', L=L, fil=fil)


def cles_nba(m, L='fr'):
    AV = SAISON['av']
    return P.bloc_cles_match(AV.get(f"{COMP}:{m['dom']}"), AV.get(f"{COMP}:{m['ext']}"), FRANCHISES[m['dom']][1], FRANCHISES[m['ext']][1],
                             sum(1 for k in AV if k.startswith(COMP + ':')), L, 48)


def index_equipes(E, saison, L='fr'):
    B, sa = base(L), P.saison_fr(saison)
    if L == 'fr':
        corps = f'<h1>NBA {sa} : équipes et classements des conférences Est et Ouest</h1><p class="sub">Saison {sa} · classements et bilans (saison régulière)</p>'
        titre = f"NBA {sa} : équipes et classements Est et Ouest"
        desc = f"Les 30 équipes de la NBA {sa} : classement des conférences Est et Ouest, bilan à domicile et à l'extérieur, points marqués et encaissés, joueurs."
    else:
        corps = f'<h1>NBA {sa}: teams and Eastern and Western Conference standings</h1><p class="sub">{sa} season · standings and records (regular season)</p>'
        titre = f"NBA {sa}: teams and East and West standings"
        desc = f"The 30 NBA teams in {sa}: Eastern and Western Conference standings, home and away records, points scored and conceded, players."
    corps += (classements(E, L) + (f'<p><a href="{B}/projection">{tx(L, "🔮 Projection de fin de saison : chances de playoffs et de play-in", "🔮 Season projection: playoff and play-in chances")}</a></p>'
                                   if PROJECTION.get(COMP) else '') + liens_nba(L) + f'<div class="panel">{bloc_appel(L)}</div>')   # 873
    return page(titre, desc, f'{BASE}/equipes', corps, og='website', L=L, fil=[(tx(L, 'Équipes', 'Teams'), f'{B}/equipes')])


def index_matchs(joues, venir, saison, auj, L='fr'):
    """L'index des matchs, qui sert aussi de page d'entrée de la NBA : les matchs du jour (à venir : l'affiche
    seulement ; joués : le score), les matchs à venir, tous les résultats de la saison."""
    B, sa = base(L), P.saison_fr(saison)
    if L == 'fr':
        corps = (f'<h1>Pronostics NBA : cette nuit et à venir</h1><p class="sub">Saison {sa} · dates et heures de Paris · '
                 f'<a href="{B}/equipes">classements</a> · <a href="{B}/joueurs">joueurs</a></p>')
    else:
        corps = (f'<h1>NBA predictions: tonight and upcoming</h1><p class="sub">{sa} season · Paris dates and times · '
                 f'<a href="{B}/equipes">standings</a> · <a href="{B}/joueurs">players</a></p>')
    # 1123 (26/12/2026, Lucas : « travaille pour faire des visites ») : « cette nuit », comme on le cherche — les matchs
    # d'aujourd'hui dès 18 h et ceux de demain avant midi (heure de Paris), en tête de page
    try:
        demain = (dt.date.fromisoformat(str(auj)) + dt.timedelta(days=1)).isoformat()
    except ValueError:
        demain = ''
    nuit = [m for m in venir if (m['date'] == auj and str(m.get('heure') or '') >= '18') or (m['date'] == demain and '00' <= str(m.get('heure') or '') < '12')]
    if nuit:
        corps += (f'<div class="panel"><h2>{tx(L, "Cette nuit en NBA", "NBA tonight")}</h2><ul class="l">' + ''.join(ligne_venir(m, L) for m in nuit)
                  + f'</ul>{bloc_appel(L)}</div>')
        venir = [m for m in venir if m not in nuit]
    du_jour = [m for m in venir if m['date'] == auj]
    finis = [m for m in joues if m['date'] == auj]
    if du_jour or finis:
        corps += (f'<div class="panel"><h2>{tx(L, "Les matchs du jour", "Today&#x27;s matches")}</h2><ul class="l">' + ''.join(ligne_venir(m, L) for m in du_jour)
                  + ''.join(ligne_joue(m, L) for m in finis) + f'</ul>{bloc_appel(L)}</div>')
    suite = [m for m in venir if m['date'] != auj]
    if suite:
        corps += (f'<div class="panel"><h2>{tx(L, "À venir", "Upcoming")}</h2><ul class="l">' + ''.join(ligne_venir(m, L) for m in suite)
                  + f'</ul>{"" if du_jour or finis else bloc_appel(L)}</div>')
    if not (du_jour or finis or suite):
        corps += f'<div class="panel">{bloc_appel(L)}</div>'
    if joues:
        corps += (f'<div class="panel"><h2>NBA · {tx(L, "résultats", "results")}</h2><ul class="l">' + ''.join(ligne_joue(m, L) for m in joues[::-1])
                  + '</ul></div>')
    if L == 'fr':
        titre = f"Pronostics NBA cette nuit et à venir : matchs et résultats {sa}"
        desc = (f"Tous les matchs de la NBA {sa} : les matchs du jour et à venir (heure de Paris), les résultats et la feuille de chaque "
                f"match. Les statistiques attendues des joueurs sont publiées avant chaque match.")
    else:
        titre = f"NBA predictions tonight and upcoming: {sa} matches and results"
        desc = (f"Every NBA {sa} match: today's and upcoming matches (Paris time), the results and the box score of each match. "
                f"The players' expected stats are published before each match.")
    ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/matchs',
           'inLanguage': L, 'about': {'@type': 'SportsOrganization', 'name': NOM, 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/matchs', corps, ld, og='website', L=L, fil=[(NOM, f'{B}/matchs')])


def index_joueurs(E, J, saison, L='fr'):
    B, sa = base(L), P.saison_fr(saison)
    if L == 'fr':
        corps = f'<h1>NBA {sa} : joueurs et statistiques</h1><p class="sub">Saison {sa} · moyennes réelles</p>'
        titre = f"NBA {sa} : joueurs et statistiques"
        desc = f"Les joueurs de la NBA {sa}, équipe par équipe : leurs moyennes réelles, leurs matchs et leurs repères sur les 10 derniers matchs."
    else:
        corps = f'<h1>NBA {sa}: players and stats</h1><p class="sub">{sa} season · real averages</p>'
        titre = f"NBA {sa}: players and stats"
        desc = f"The NBA {sa} players, team by team: their real averages, their matches and their key markers over the last 10 matches."
    par = {}
    for j in J.values():
        par.setdefault(j['equipe'][1], []).append(j)
    for code in sorted(par, key=lambda c: FRANCHISES[c][0]):
        Lj = sorted(par[code], key=lambda j: j['nom'])
        corps += (f'<div class="panel"><h2>{lien_equipe(E, code, L)}</h2><p>'
                  + ' · '.join(f'<a href="{B}/joueur/{j["slug"]}">{e(j["nom"])}</a>' for j in Lj) + '</p></div>')
    return page(titre, desc, f'{BASE}/joueurs', corps, og='website', L=L, fil=[(tx(L, 'Joueurs', 'Players'), f'{B}/joueurs')])


# ------------------------------------------------------------------------------------------------- assemblage
BILAN_PROJ = {}                                # 932 : bilan public des projections des joueurs (version libre)
BILAN_MIN_N, BILAN_JOURS = 30, 30              # 932 : rien avant 30 jours de suivi, ni une statistique sous 30 cas
PROJ_JOUEURS = {}                              # 926
BILAN_JOUR = {}                                # 932 : le jour des pages (generer)
NOUV_NBA = {}                                  # 940 : {pid: (début, match, s)} des matchs OFFERTS de la version libre
PROJECTION = {}                                # 873 : la projection de la version libre (main, ou generer(projection=…))


def generer(brut, venir_doc=None, maintenant=None, langues=LANGUES, suivi=None, cartes=None, projection=None, force=None, av=None,
            offertes=None, bilan=None, libre_doc=None):
    """{chemin relatif (« nba/match/pelicans-warriors-2026-12-08.html », « en/nba/… », « sitemap-nba.xml »): texte}
    pour la saison en cours, en français et en anglais. {} s'il n'y a aucune donnée de la saison."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    if isinstance(maintenant, dt.date) and not isinstance(maintenant, dt.datetime):
        maintenant = dt.datetime(maintenant.year, maintenant.month, maintenant.day, 12, tzinfo=dt.timezone.utc)
    auj = maintenant.astimezone(P.PARIS).date()
    saison = P.saison_en_cours(maintenant.date())
    joues = charger(brut, saison)
    if not joues:
        return {}
    venir = a_venir(venir_doc, joues, saison, maintenant)
    nommer(joues, venir)
    PROJECTION.clear()
    PROJECTION.update(projection or {})                          # 873
    PROJ_JOUEURS.clear()
    PROJ_JOUEURS.update(offertes or {})                          # 926
    BILAN_PROJ.clear()
    BILAN_PROJ.update(bilan or {})                               # 932
    BILAN_JOUR['auj'] = auj
    L_ = libre_doc or {}                                          # 940 : équipe type, défense par poste, zones de tir
    NOUV_NBA.clear()
    NOUV_NBA.update(et=L_.get('equipe_type') or {}, dp=(L_.get('defense_postes') or {}).get(COMP), zt=(L_.get('zones_tir') or {}).get(COMP),
                    jz={k.split(':', 1)[1]: v['zt'] for k, v in (L_.get('joueurs') or {}).items() if isinstance(v, dict) and v.get('zt')})
    SAISON['force'], SAISON['av'] = force or {}, av or {}        # 874
    E = equipes_de(joues, venir)
    J = P.joueurs_de(joues)
    Pp = publies(suivi, joues)                                    # 846 : les % publiés et figés
    RS = {m['id']: P.resume_publie((suivi or {}).get(f"N{m['saison']}_{m['espn']}")) for m in joues}   # 1073 : projections publiées
    P.charger_profils(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(brut))), 'brut'))   # 889 : profil des matchs
    pages, plan = {}, []
    jour = maintenant.date().isoformat()
    plaf = P.SQ.Plafonds()                                       # 1065 : « plus de vague » (plafond par famille)
    decision = {}                                                # 1065 : {chemin: indexable ?}, décidé en français

    def poser(L, chemin, texte, maj, famille=None, infos=None):
        # 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : comme l'Europe (basket/pages_basket.py)
        if famille and (L == langues[0] or chemin not in decision):   # R6 mesuré en français, l'anglais suit
            decision[chemin] = P.SQ.indexable(famille, dict(infos or {}, texte=P.SQ.longueur_utile(texte)))
        if famille and not (decision[chemin] and plaf.accepter(famille, L)):
            texte = P.SQ.marquer_noindex(texte)
        pages[(pre(L) + chemin)[1:] + '.html'] = texte
        if not P.SQ.est_noindex(texte):
            plan.append((pre(L) + chemin, maj))

    def depuis(d):                                               # la date d'une page : celle de son dernier match, bornée
        return min(jour, max(d.isoformat(), LANCEMENT))
    for L in langues:
        poser(L, f'{BASE}/matchs', index_matchs(joues, venir, saison, auj, L), jour)
        poser(L, f'{BASE}/equipes', index_equipes(E, saison, L), jour)
        poser(L, f'{BASE}/joueurs', index_joueurs(E, J, saison, L), jour)
        t_c = page_curiosites(E, auj, L)                          # 889
        if t_c:
            poser(L, f'{BASE}/curiosites', t_c, jour)
        t_k = page_comparer(E, L)                                 # 894
        if t_k:
            poser(L, f'{BASE}/comparer', t_k, jour)
        for ch_, t_ in (('equipe-type', page_equipe_type_nba(E, J, L)), ('defense-par-poste', page_defense_nba(E, L))):   # 940
            if t_:
                poser(L, f'{BASE}/{ch_}', t_, jour)
        t_b = page_bilan_projections(BILAN_PROJ, auj, L)          # 932
        if t_b:
            poser(L, f'{BASE}/bilan-projections', t_b, jour)
        pr = page_projection(PROJECTION, E, saison, auj, L)       # 873
        if pr:
            poser(L, f'{BASE}/projection', pr, jour)
        for ch_, t_ in (('classement-algo', page_classement_algo(E, saison, auj, L)), ('stats-avancees', page_stats_avancees(E, saison, auj, L))):   # 874
            if t_:
                poser(L, f'{BASE}/{ch_}', t_, jour)
        for st_ in [None] + [x[0] for x in MEILLEURS_NBA]:
            t_ = page_meilleurs_nba(J, E, saison, auj, st_, L)
            if t_:
                poser(L, f'{BASE}/meilleurs-' + (st_ or 'joueurs'), t_, jour)
        for m in venir:
            poser(L, f"{BASE}/match/{m['id']}", page_a_venir(m, E, J, L), jour, 'nba_match_a_venir')   # 1065 : gardées
        for m in joues:                                          # 1065 : feuille de match complète — gardées (R6 seulement)
            poser(L, f"{BASE}/match/{m['id']}", page_match(m, E, J, L, Pp.get(m['id']), resume=RS.get(m['id'])), depuis(m['date']), 'nba_match_joue', {'jours': (auj - m['date']).days})
        for x in E.values():
            poser(L, f"{BASE}/equipe/{x['slug']}", page_equipe(x, E, J, L), depuis(x['matchs'][-1]['date']), 'nba_equipe')
        for j in sorted(J.values(), key=lambda j: -len(j['lignes'])):   # 1065 : R7 — « bien remplie » : BASKET_JOUEUR_MIN matchs joués
            poser(L, f"{BASE}/joueur/{j['slug']}", page_joueur(j, E, J, L), depuis(j['lignes'][-1][0]['date']), 'nba_joueur', {'n': len(j['lignes'])})
    pages[SITEMAP] = P.sitemap(plan)
    # 853 : une image de partage par match récent ou à venir (basket/cartes_basket.py) ; sans Pillow, l'image générique
    import cartes_basket as CB
    S = CB.specs(joues, venir, Pp, auj, 'nba', langues)
    if CB.disponible():
        CB.appliquer(pages, S, 'nba')
        if cartes is not None:
            cartes.update(S)
    return pages


def publier(r2, pages, journal=print, aujourd_hui=None, modifiees=None):
    """L'envoi de l'Europe (pages_basket.publier : seules les pages qui ont changé, dates gardées pour le plan du site),
    avec l'état et le plan de la NBA."""
    return P.publier(r2, pages, journal, aujourd_hui, modifiees, cle_etat=CLE_ETAT, plan_site=SITEMAP, nom='Pages NBA')


def signaler_indexnow(modifiees, journal=print, envoyer=None, pages=None):
    """Comme l'Europe : un envoi groupé, plafonné, seulement dans le workflow (INDEXNOW_ACTIF=1), jamais bloquant.
    1069 : pages = {chemin: html} du passage ; les pages noindex (seo_qualite, paquet 1065) ne sont jamais signalées."""
    return P.signaler_indexnow(modifiees, journal, envoyer, racine=RACINE, pages=pages)


def deja_fait(r2, heure, maintenant=None):
    """--une-fois-par-jour : la raison de ne rien faire à ce passage (avant l'heure UTC voulue, ou pages déjà faites ce
    jour), ou None s'il faut y aller."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    if maintenant.hour < heure:
        return f"avant {heure} h UTC"
    try:
        fait = (json.loads(r2.get(CLE_JOUR) or b'{}') or {}).get('jour')
    except (ValueError, AttributeError):
        fait = None
    return "déjà faites aujourd'hui" if fait == maintenant.date().isoformat() else None


def noter_jour(r2, maintenant=None):
    jour = (maintenant or dt.datetime.now(dt.timezone.utc)).date().isoformat()
    r2.put(CLE_JOUR, json.dumps({'jour': jour}).encode('utf-8'), content_type='application/json; charset=utf-8')


def resume(pages):
    """La ligne du journal : des nombres de pages et un poids — aucun %."""
    n = {k: sum(1 for c in pages if c.startswith(f'{RACINE}/{k}/')) for k in ('match', 'equipe', 'joueur')}
    return (f"Pages NBA : {n['match']} matchs, {n['equipe']} équipes, {n['joueur']} joueurs, "
            f"{sum(1 for c in pages if c.endswith('.html') and c.count('/') == 1 and c[len(RACINE) + 1:-5] in ('matchs', 'equipes', 'joueurs'))} index, 1 plan · "
            f"{sum(1 for c in pages if c.endswith('.html') and c.count('/') == 1 and c[len(RACINE) + 1:-5] not in ('matchs', 'equipes', 'joueurs'))} pages de saison · "   # 873-874
            f"en français et en anglais : {sum(1 for c in pages if c.endswith('.html'))} pages · "
            f"{sum(len(t.encode('utf-8')) for t in pages.values()) // 1024} Ko")


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('brut', nargs='?', default=os.path.join(ICI, 'brut'))
    a.add_argument('--sans-envoi', default='', metavar='DOSSIER')
    a.add_argument('--une-fois-par-jour', type=int, default=None, metavar='HEURE')
    a.add_argument('--forcer', action='store_true')
    a.add_argument('--libre', default='', metavar='FICHIER')     # 873 : essais sans coffre (la version libre de la NBA)
    o = a.parse_args(argv)
    r2 = None
    if os.environ.get('R2_ACCESS_KEY_ID') and not o.sans_envoi:
        sys.path.insert(0, os.path.join(ICI, '..', '..', 'scripts'))
        import r2_io
        r2 = r2_io.client(quiet=True)
        if o.une_fois_par_jour is not None and not o.forcer:
            raison = deja_fait(r2, o.une_fois_par_jour)
            if raison:
                print(f'Pages NBA : rien à ce passage ({raison}).')
                return 0
    suivi = None
    if r2:                                                        # 846 : les % publiés (coffre)
        try:
            suivi = json.loads(r2.get(CLE_SUIVI) or b'null')
        except ValueError:
            suivi = None
    projection = None
    try:                                                          # 873 : la projection (version libre publiée, ou --libre)
        libre = json.loads(r2.get(CLE_LIBRE) or b'null') if r2 else (P.lire_json(o.libre) if o.libre else None)
        projection = (libre or {}).get('projection') if isinstance(libre, dict) else None
    except ValueError:
        libre, projection = None, None
    libre = libre if isinstance(libre, dict) else {}
    force_ = libre.get('force') or {}                             # 874
    av_ = {k: v['av'] for k, v in (libre.get('equipes') or {}).items() if isinstance(v, dict) and v.get('av')}
    cartes = {}
    pages = generer(o.brut, P.lire_json(os.path.join(o.brut, 'a_venir.json')), suivi=suivi, cartes=cartes, projection=projection, force=force_, av=av_,
                   offertes=projections_offertes(libre), bilan=libre.get('bilan_joueurs'), libre_doc=libre)   # 926 ; 932 ; 940
    if not pages:
        print('Pages NBA : aucune donnée de la saison en cours, rien à faire.')
        return 0
    print(resume(pages), flush=True)
    import cartes_basket as CB
    images = CB.dessiner(cartes) if cartes else {}                 # 853 : les images de partage
    if o.sans_envoi:
        P.ecrire(pages, o.sans_envoi)
        for c, data in images.items():
            os.makedirs(os.path.dirname(os.path.join(o.sans_envoi, c)), exist_ok=True)
            with open(os.path.join(o.sans_envoi, c), 'wb') as h:
                h.write(data)
    if r2:
        modifiees = []
        publier(r2, pages, modifiees=modifiees)
        if images:
            CB.publier(r2, images, 'prive/nba/cartes.json')
        noter_jour(r2)
        signaler_indexnow(modifiees, pages=pages)                  # 1069 : sans les pages noindex
    return 0



def page_equipe_type_nba(E, J, L='fr'):
    """940 : /nba/equipe-type."""
    ET = NOUV_NBA.get('et') or {}
    r = P.corps_equipe_type(ET.get(COMP), ET.get('du', ''), ET.get('au', ''), NOM, lambda x: lien_joueur(J, x['id'].split(':', 1)[-1], x['nom'], L),
                            lambda c: FRANCHISES.get(c, (c,))[0], L)
    if not r:
        return None
    titre, desc, corps = r
    return page(titre, desc, f'{BASE}/equipe-type', corps + liens_nba(L, 'equipe-type'), None, L=L,
                fil=[(tx(L, 'Équipe type', 'Team of the week'), f'{base(L)}/equipe-type')])


def page_defense_nba(E, L='fr'):
    """940 : /nba/defense-par-poste."""
    r = P.corps_defense_postes(NOUV_NBA.get('dp'), NOM, lambda c: lien_equipe(E, c, L, court=True), L)
    if not r:
        return None
    titre, desc, corps = r
    return page(titre, desc, f'{BASE}/defense-par-poste', corps + liens_nba(L, 'defense-par-poste'), None, L=L,
                fil=[(tx(L, 'Défense par poste', 'Defence by position'), f'{base(L)}/defense-par-poste')])


if __name__ == '__main__':   # 940 : à la fin (les pages des nouveautés sont définies plus haut)
    sys.exit(main())
