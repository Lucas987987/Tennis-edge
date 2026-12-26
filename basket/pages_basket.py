#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/pages_basket.py — PAGES GOOGLE DU BASKET (08/12/2026, paquet 766, Lucas : « des pages Google pour chaque match,
chaque équipe (et joueur) du basket »).

Des pages statiques, légères (aucun script), en français, pour la saison en cours d'EuroLeague et d'EuroCup :
  /basket/match/<id>            (id = e2026-17) un match JOUÉ : le résultat, la feuille de match, et — pour les matchs
                                depuis le lancement du 08/12/2026 — le % publié avant le match et si l'algo a vu juste ;
                                un match À VENIR : l'affiche, la date, l'heure, le classement et les derniers résultats
                                des deux équipes, et le renvoi vers /basket. JAMAIS le %, le favori ni un score attendu ;
  /basket/equipe/<comp>-<nom>   une équipe : bilan de la saison, classement, matchs, joueurs principaux (moyennes réelles) ;
  /basket/joueur/<nom>          un joueur : ses moyennes réelles de la saison, ses matchs ;
  /basket/equipes, /basket/matchs, /basket/joueurs   les index ;
  /sitemap-basket.xml           le plan de ces pages (annoncé dans robots.txt par le worker).

RÈGLE : le dépôt est public et ces pages sont servies à tous. Rien de ce script ne lit le % d'un match à venir :
  - les matchs joués, les équipes et les joueurs viennent des données officielles (basket/brut : résultats et feuilles) ;
  - le % publié d'un match JOUÉ vient du suivi (coffre : site/algo/basket_suivi.json), lu seulement pour un match dont
    le résultat est dans basket/brut ;
  - l'affiche d'un match à venir vient de la version libre (coffre : site/algo/basket_libre.json), réduite par
    affiche() aux seuls champs de CHAMPS_VENIR (ni p_dom, ni score_dom, ni score_ext, ni joueurs).
08/12/2026, paquet 775 (Lucas : « On va travailler sur le référencement du basket ») : titres, descriptions et H1
travaillés (« pronostic EuroLeague du 10 décembre 2026 »), fil d'Ariane (visible et BreadcrumbList), une page par
compétition (/basket/euroleague, /basket/eurocup), les matchs du jour en tête de l'index, davantage de liens internes,
date de mise à jour exacte dans le plan du site (le jour où la page a vraiment changé, gardé avec son empreinte) et
signalement des pages nouvelles ou modifiées à IndexNow (scripts/indexnow.py, un seul envoi, jamais bloquant).

08/12/2026, paquet 777 (Lucas : « Fais les pages en anglais ») : chaque page existe aussi en anglais sous /en/basket/…
(mêmes adresses, mêmes slugs, comme le tennis : scripts/pages_seo.py). Textes, dates et nombres à l'anglaise, adresse
officielle propre à chaque langue, renvois hreflang fr / en / x-default (le français) sur chaque page des deux langues,
liens internes dans la langue (les pages anglaises pointent vers /en/basket/… et vers /basket?lang=en pour l'appli),
mention jeu responsable des pages anglaises du tennis. Mêmes règles : rien d'un match à venir, aucun mot interdit
(français et anglais). Le plan du site, les empreintes et IndexNow couvrent les deux langues.

Les pages partent au coffre R2 (site/algo/basket/…, site/algo/en/basket/…), jamais au dépôt ; seules les pages qui ont changé sont renvoyées
(empreintes gardées au coffre privé, prive/basket/pages.json). Aucune cote, aucun conseil.

Usage : python basket/pages_basket.py [dossier brut] [--sortie DOSSIER] [--suivi FICHIER] [--libre FICHIER]
  avec les clés R2 : lit le suivi et la version libre au coffre et y envoie les pages ;
  --sortie : écrit les pages dans DOSSIER (basket/match/….html, en/basket/match/….html, sitemap-basket.xml) — essais, jamais dans le dépôt.
"""
import argparse
import datetime as dt
import glob
import gzip
import hashlib
import html
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import seo_qualite as SQ  # noqa: E402  (1065 : les pages minces hors de Google — la règle unique indexable())

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://gamesetalgo.com'
BASE = '/basket'
PREFIXE = 'site/algo/'                         # coffre R2 : site/algo/basket/…, site/algo/en/basket/…, site/algo/sitemap-basket.xml
CLE_SUIVI = 'site/algo/basket_suivi.json'
CLE_LIBRE = 'site/algo/basket_libre.json'
CLE_ETAT = 'prive/basket/pages.json'           # empreintes des pages déjà envoyées (rien n'est renvoyé sans changement)
SITEMAP = 'sitemap-basket.xml'
LANCEMENT = '2026-12-08'                       # le suivi des % publiés commence là (basket/previsions.py)
COMPS = {'E': ('EuroLeague', 'euroleague'), 'U': ('EuroCup', 'eurocup')}
CHAMPS_VENIR = ('id', 'comp', 'date', 'heure', 'tour', 'debut', 'dom', 'ext', 'offert')   # tout ce qu'une page à venir peut lire
LANGUES = ('fr', 'en')                         # 777 : /basket/… en français, /en/basket/… en anglais (comme le tennis)
PLAFOND_INDEXNOW = 5000                        # 775 : adresses signalées à IndexNow par passage, au plus (un seul envoi) ; 777 : deux langues
EN_VUE = 5                                     # 775 : joueurs les plus utilisés cités sur une page de match à venir
DERNIERS = 5                                   # derniers résultats montrés sur une page de match à venir
PRINCIPAUX = 14                                # joueurs listés sur une page d'équipe
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
MOIS_ANGLAIS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
MOIS_EN = {m: i + 1 for i, m in enumerate(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'))}
TOURS = {'RS': 'saison régulière', 'TS': 'Top 16', 'PI': 'barrages', 'PO': 'quarts de finale', 'FF': 'Final Four',
         '8F': 'huitièmes de finale', '4F': 'quarts de finale', '2F': 'demi-finales', 'Final': 'finale'}
TOURS_ANGLAIS = {'RS': 'regular season', 'TS': 'Top 16', 'PI': 'play-in', 'PO': 'playoffs', 'FF': 'Final Four',
                 '8F': 'round of 16', '4F': 'quarter-finals', '2F': 'semi-finals', 'Final': 'final'}
# statistiques d'une ligne de feuille de match : (clé courte, clé officielle)
STATS = (('pts', 'Points'), ('t2r', 'FieldGoalsMade2'), ('t2t', 'FieldGoalsAttempted2'), ('t3r', 'FieldGoalsMade3'),
         ('t3t', 'FieldGoalsAttempted3'), ('lfr', 'FreeThrowsMade'), ('lft', 'FreeThrowsAttempted'),
         ('ro', 'OffensiveRebounds'), ('rd', 'DefensiveRebounds'), ('reb', 'TotalRebounds'), ('pd', 'Assistances'),
         ('int', 'Steals'), ('bp', 'Turnovers'), ('ctr', 'BlocksFavour'), ('eval', 'Valuation'))
SIGLES = frozenset(('FC', 'BC', 'KK', 'JL', 'BH', 'LDLC', 'ASVEL', 'PAOK', 'U-BT', 'IBI', 'EA7', 'AS', 'CB', 'BK', 'SC',
                    'CSKA', 'ALBA', 'AEK', 'MKS', 'JDA', 'SIG', 'AX', 'UNICS'))
PARTICULES = frozenset(('en', 'de', 'la', 'le', 'du', 'des', 'sur'))
LETTRES = str.maketrans({'ł': 'l', 'Ł': 'L', 'ø': 'o', 'Ø': 'O', 'đ': 'd', 'Đ': 'D', 'ß': 'ss', 'æ': 'ae', 'œ': 'oe', 'ı': 'i'})
try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo('Europe/Paris')
except Exception:  # noqa: BLE001
    PARIS = dt.timezone(dt.timedelta(hours=1))

e = html.escape


# ------------------------------------------------------------------------------------------------- langues (777)
def pre(L):
    """Le préfixe d'adresse d'une langue, comme au tennis : « » en français, « /en » en anglais."""
    return '' if L == 'fr' else '/en'


def base(L):
    """La racine des pages d'une langue : /basket ou /en/basket."""
    return pre(L) + BASE


def appli(L):
    """L'appli du basket dans la langue de la page : /basket, ou /basket?lang=en."""
    return BASE if L == 'fr' else BASE + '?lang=en'


def tx(L, fr, en):
    """Le texte français d'origine, ou sa traduction (comme tx(fr, en) dans algo/basket.html)."""
    return fr if L == 'fr' else en


# ------------------------------------------------------------------------------------------------- noms, dates
def slug(nom, n=80):
    s = unicodedata.normalize('NFD', str(nom or '').translate(LETTRES)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:n].strip('-')


def _capitale(mot):
    """« LUWAWU-CABARROT » → « Luwawu-Cabarrot », « O'NEALE » → « O'Neale », « A.J. » → « A.J. »."""
    return re.sub(r"(^|[-'’.&])([a-zà-ÿ])", lambda m: m.group(1) + m.group(2).upper(), mot.lower())


def nom_equipe(brut):
    """« COSEA JL BOURG-EN-BRESSE » → « Cosea JL Bourg-en-Bresse » (les noms officiels sont en capitales)."""
    out = []
    for mot in str(brut or '').split():
        if mot.upper() in SIGLES or any(c.isdigit() for c in mot):
            out.append(mot.upper())
            continue
        parts = mot.split('-')
        out.append('-'.join(p.lower() if i and p.lower() in PARTICULES else _capitale(p) for i, p in enumerate(parts)))
    return ' '.join(out)


# 849 : le nom usuel d'une équipe, comme Sofascore (« Fenerbahçe », pas « Fenerbahce Tarfin Istanbul ») : c'est ce que les gens tapent.
# Même table que NOMS_USUELS dans algo/basket.html (un test compare les deux). Motifs sur le nom officiel en capitales, sans accents.
NOMS_USUELS = (
    (r'^ANADOLU EFES', 'Anadolu Efes'), (r'OLIMPIA MILAN', 'Olimpia Milan'), (r'^BESIKTAS', 'Besiktas'), (r'^CRVENA ZVEZDA', 'Crvena Zvezda'),
    (r'^DUBAI', 'Dubai'), (r'^FC BAYERN', 'Bayern Munich'), (r'^FENERBAHCE', 'Fenerbahçe'), (r'^HAPOEL .*TEL AVIV', 'Hapoel Tel Aviv'), (r'BASKONIA', 'Baskonia'),
    (r'ASVEL', 'ASVEL'), (r'^MACCABI .*TEL AVIV', 'Maccabi Tel Aviv'), (r'^OLYMPIACOS', 'Olympiacos'), (r'^PANATHINAIKOS', 'Panathinaikos'),
    (r'^PARTIZAN', 'Partizan Belgrade'), (r'^VIRTUS .*BOLOGNA', 'Virtus Bologne'), (r'^FC BARCELONA', 'Barcelone'), (r'^REAL MADRID', 'Real Madrid'),
    (r'^VALENCIA BASKET', 'Valence'), (r'^ZALGIRIS', 'Žalgiris'), (r'^PARIS BASKETBALL', 'Paris Basketball'), (r'^AS MONACO', 'Monaco'),
    (r'JL BOURG', 'Bourg-en-Bresse'), (r'^LIETKABELIS', 'Lietkabelis'), (r'^TOFAS', 'Tofas Bursa'), (r'^TURK TELEKOM', 'Türk Telekom'), (r'^U-BT CLUJ', 'Cluj'),
    (r'^PROMETEY', 'Prometey'), (r'^HAPOEL .*JERUSALEM', 'Hapoel Jérusalem'), (r'^CEDEVITA', 'Cedevita Olimpija'), (r'REYER', 'Venise'),
    (r'^DOLOMITI ENERGIA', 'Trento'), (r'^ALBA BERLIN', 'Alba Berlin'), (r'^RATIOPHARM ULM', 'Ulm'), (r'^BUDUCNOST', 'Buducnost'), (r'^SLASK', 'Slask Wroclaw'),
    (r'^ARIS ', 'Aris'), (r'^BAHCESEHIR', 'Bahçeşehir'), (r'BURGOS$', 'Burgos'), (r'^BOSNA ', 'Bosna Sarajevo'), (r'^SKYLINERS', 'Francfort'), (r'^NEPTUNAS', 'Neptunas'),
    (r'^LE MANS', 'Le Mans'), (r'MANRESA$', 'Manresa'), (r'^NAPOLI', 'Naples'), (r'CHEMNITZ$', 'Chemnitz'), (r'^PAOK', 'PAOK'), (r'^RIGA ZELLI', 'Riga'),
    (r'^ROSTOCK', 'Rostock'), (r'^SIAULIAI', 'Siauliai'), (r'TENERIFE$', 'Tenerife'), (r'TORTONA$', 'Tortona'), (r'^LONDON LIONS', 'London Lions'),
    (r'^BALKAN', 'Balkan Botevgrad'), (r'^ROMA BASKETBALL', 'Rome'), (r'^MAXIMA ROMA', 'Rome'))
_NOMS_USUELS = tuple((re.compile(a), b) for a, b in NOMS_USUELS)


def nom_usuel(brut):
    """« FENERBAHCE TARFIN ISTANBUL » → « Fenerbahçe » ; un club absent de la table garde son nom officiel bien écrit (nom_equipe)."""
    u = unicodedata.normalize('NFD', str(brut or '').upper())
    u = ''.join(c for c in u if not unicodedata.combining(c))
    for x, n in _NOMS_USUELS:
        if x.search(u):
            return n
    return nom_equipe(brut)


def nom_joueur(brut):
    """« BACOT JR., ARMANDO » → « Armando Bacot Jr. » ; « COLEMAN -JONES, JARED » → « Jared Coleman-Jones »."""
    s = re.sub(r'\s*-\s*', '-', re.sub(r'\s+', ' ', str(brut or '').strip()))
    fam, _, pre = s.partition(',')
    def mot(m, prenom):                                          # « IV », « III » et les prénoms « TJ », « DJ » restent en capitales
        if re.fullmatch(r'I{2,3}|IV', m) or (prenom and len(m) == 2 and m.isalpha() and not set(m) & set('AEIOUY')):
            return m
        return _capitale(m)
    return ' '.join([mot(m, True) for m in pre.upper().split()] + [mot(m, False) for m in fam.upper().split()]) or 'Joueur'


def date_de(s):
    """« Sep 29, 2026 » (résultats officiels) ou « 2026-09-29 » → date ; None si illisible."""
    try:
        if re.match(r'^\d{4}-\d\d-\d\d', str(s)):
            return dt.date.fromisoformat(str(s)[:10])
        m, j, a = str(s).replace(',', '').split()
        return dt.date(int(a), MOIS_EN[m[:3]], int(j))
    except (ValueError, KeyError):
        return None


def heure_de(s):
    m = re.match(r'^(\d{1,2}):(\d\d)', str(s or ''))
    return (int(m.group(1)), int(m.group(2))) if m and int(m.group(1)) < 24 and int(m.group(2)) < 60 else None


def jour_fr(d):
    return f"{d.day}{'er' if d.day == 1 else ''} {MOIS[d.month - 1]} {d.year}"


def quand_fr(d, heure):
    h = heure_de(heure)
    return jour_fr(d) + (f" à {h[0]} h {h[1]:02d}" if h else '')


def jour_txt(d, L='fr'):
    """« 10 décembre 2026 » · « 10 December 2026 »."""
    return jour_fr(d) if L == 'fr' else f"{d.day} {MOIS_ANGLAIS[d.month - 1]} {d.year}"


def quand_txt(d, heure, L='fr'):
    """« 10 décembre 2026 à 20 h 45 » · « 10 December 2026 at 20:45 »."""
    if L == 'fr':
        return quand_fr(d, heure)
    h = heure_de(heure)
    return jour_txt(d, L) + (f" at {h[0]}:{h[1]:02d}" if h else '')


def debut_iso(d, heure):
    """Le début (l'heure officielle est celle de l'Europe centrale) en ISO, pour les données structurées."""
    h = heure_de(heure)
    if not h:
        return d.isoformat()
    return dt.datetime(d.year, d.month, d.day, h[0], h[1], tzinfo=PARIS).isoformat(timespec='minutes')


def minutes(txt):
    try:
        m, s = str(txt).split(':')
        return int(m) + int(s) / 60
    except (ValueError, AttributeError):
        return 0.0


def nb(x, n=1, L='fr'):
    """Nombre à la française : 12,3 ; à l'anglaise : 12.3."""
    s = f"{x:.{n}f}"
    return s.replace('.', ',') if L == 'fr' else s


def rang_fr(r):
    return f"{r}{'er' if r == 1 else 'e'}"


def rang_txt(r, L='fr'):
    """« 1er », « 2e » · « 1st », « 2nd », « 3rd », « 11th »."""
    if L == 'fr':
        return rang_fr(r)
    return f"{r}{'th' if 10 < r % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')}"


def pluriel(n, mot):
    return f"{n} {mot}{'s' if n > 1 else ''}"


def saison_en_cours(aujourd_hui=None):
    d = aujourd_hui or dt.date.today()
    return d.year if d.month >= 8 else d.year - 1


def saison_fr(an):
    return f"{an}-{(an + 1) % 100:02d}"


def id_page(comp, saison, num):
    return f"{comp}{saison}-{num}".lower()


def tour_fr(tour, groupe=''):
    t = TOURS.get(str(tour or ''), str(tour or ''))
    g = str(groupe or '')
    if g and g.lower() != 'regular season' and len(g) <= 3:
        return f"{t} · groupe {g}" if t else f"groupe {g}"
    return t


def compte(n, mot, plusieurs=None):
    """Le pluriel à l'anglaise : « 0 wins », « 1 win », « 2 losses » (le français, lui, écrit « 0 victoire »)."""
    return f"{n} {mot if n == 1 else (plusieurs or mot + 's')}"


def tour_txt(tour, groupe='', L='fr'):
    """Le tour et le groupe dans la langue de la page : « saison régulière · groupe A » · « regular season · group A »."""
    if L == 'fr':
        return tour_fr(tour, groupe)
    t = TOURS_ANGLAIS.get(str(tour or ''), str(tour or ''))
    g = str(groupe or '')
    if g and g.lower() != 'regular season' and len(g) <= 3:
        return f"{t} · group {g}" if t else f"group {g}"
    return t


def versus(m, L='fr'):
    """L'affiche : « Real Madrid – Olympiacos » · « Real Madrid vs Olympiacos »."""
    return f"{m['nom_dom']} – {m['nom_ext']}" if L == 'fr' else f"{m['nom_dom']} vs {m['nom_ext']}"


# ------------------------------------------------------------------------------------------------- données
def charger(dossier, saison):
    """Les matchs JOUÉS de la saison (basket/brut/E<saison>.json.gz, U<saison>.json.gz), triés par date. Chaque match :
    {id, comp, saison, num, date, heure, tour, groupe, dom, ext, nom_dom, nom_ext, pd, pe, quarts, joueurs}."""
    out = []
    for f in sorted(glob.glob(os.path.join(dossier, f'[EU]{saison}.json.gz'))):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError, EOFError):
            continue
        comp = str(d.get('saison') or os.path.basename(f))[0]
        if comp not in COMPS:
            continue
        for r in d.get('resultats') or []:
            if str(r.get('played') or '').lower() != 'true':
                continue
            date = date_de(r.get('date'))
            try:
                num, pd_, pe = int(r.get('gamenumber') or 0), int(r['homescore']), int(r['awayscore'])
            except (KeyError, ValueError, TypeError):
                continue
            if date is None or not num or pd_ == pe or not r.get('homecode') or not r.get('awaycode'):
                continue
            m = {'id': id_page(comp, saison, num), 'comp': comp, 'saison': saison, 'num': num, 'date': date,
                 'heure': r.get('time') or '', 'tour': r.get('round') or 'RS', 'groupe': str(r.get('group') or ''),
                 'dom': r['homecode'], 'ext': r['awaycode'], 'nom_dom': nom_usuel(r.get('hometeam') or r['homecode']), 'off_dom': nom_equipe(r.get('hometeam') or r['homecode']),
                 'nom_ext': nom_usuel(r.get('awayteam') or r['awaycode']), 'off_ext': nom_equipe(r.get('awayteam') or r['awaycode']), 'pd': pd_, 'pe': pe, 'quarts': None, 'joueurs': {}}
            fe = (d.get('feuilles') or {}).get(str(num)) or {}
            for eq in fe.get('Stats') or []:
                for p in eq.get('PlayersStats') or []:
                    mn, pid, code = minutes(p.get('Minutes')), str(p.get('Player_ID') or '').strip(), p.get('Team')
                    if mn <= 0 and pid and code in (m['dom'], m['ext']) and p.get('Player'):   # 1073 : « n'a pas joué »
                        m.setdefault('dnp', {}).setdefault(code, []).append(nom_joueur(p.get('Player')))
                    if mn <= 0 or not pid or code not in (m['dom'], m['ext']):
                        continue
                    v = {'min': mn}
                    for k, off in STATS:
                        try:
                            v[k] = float(p.get(off) or 0)
                        except (TypeError, ValueError):
                            v[k] = 0.0
                    try:                                          # 1073 : fautes (FoulsCommited) pour la feuille complète
                        v['pf'] = float(p.get('FoulsCommited') or 0)
                    except (TypeError, ValueError):
                        v['pf'] = 0.0
                    x = {'pid': pid, 'nom': nom_joueur(p.get('Player')), 'v': v, 'titulaire': p.get('IsStarter') == 1}   # 1073
                    if isinstance(p.get('Plusminus'), (int, float)) and not isinstance(p.get('Plusminus'), bool):
                        x['pm'] = p['Plusminus']                  # 1073 : le +/− de la feuille officielle
                    m['joueurs'].setdefault(code, []).append(x)
            q = fe.get('ByQuarter') or []
            if len(q) == 2 and all(isinstance(x, dict) for x in q):
                def ligne(x):
                    return [x[k] for k in sorted(x) if re.match(r'^(Quarter|Extra)\d+$', k) and isinstance(x[k], int)
                            and (k.startswith('Quarter') or x[k])]
                a, b = ligne(q[0]), ligne(q[1])
                if sum(a) == pe and sum(b) == pd_:
                    a, b = b, a                                   # au cas où la feuille liste le visiteur d'abord
                if sum(a) == pd_ and sum(b) == pe and len(a) == len(b):
                    m['quarts'] = (a, b)
            out.append(m)
    out.sort(key=lambda m: (m['date'], m['comp'], m['num']))
    return out


def affiche(m):
    """L'affiche d'un match à venir, réduite à CHAMPS_VENIR : jamais un %, jamais un score attendu, jamais un joueur."""
    if not isinstance(m, dict):
        return None
    x = {k: m[k] for k in CHAMPS_VENIR if k in m}
    try:
        comp, saison, num = re.match(r'^([EU])(20\d\d)_(\d{1,4})$', str(x['id'])).groups()
        date = date_de(x['date'])
        dom, ext = x['dom'], x['ext']
        if date is None or not dom.get('code') or not ext.get('code'):
            return None
        return {'id': id_page(comp, int(saison), int(num)), 'comp': comp, 'saison': int(saison), 'num': int(num), 'date': date,
                'heure': str(x.get('heure') or ''), 'tour': str(x.get('tour') or 'RS'), 'groupe': '',
                'dom': str(dom['code']), 'ext': str(ext['code']), 'nom_dom': nom_usuel(dom.get('nom') or dom['code']), 'off_dom': nom_equipe(dom.get('nom') or dom['code']),
                'nom_ext': nom_usuel(ext.get('nom') or ext['code']), 'off_ext': nom_equipe(ext.get('nom') or ext['code']), 'offert': x.get('offert') is True}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def a_venir(libre, joues, saison):
    """Les matchs à venir de la version libre (statut « a_venir », pas encore dans les résultats officiels)."""
    faits = {m['id'] for m in joues}
    out = []
    for m in (libre or {}).get('matchs') or []:
        if not isinstance(m, dict) or m.get('statut') != 'a_venir':
            continue
        x = affiche(m)
        if x and x['saison'] == saison and x['id'] not in faits:
            out.append(x)
    out.sort(key=lambda m: (m['date'], m['heure'], m['comp'], m['num']))
    return out


def publies(suivi, joues):
    """{id de page: % publié pour l'équipe à domicile} — seulement des matchs JOUÉS (résultat officiel connu), figés
    avant leur début, depuis le lancement."""
    out = {}
    for m in joues:
        x = (suivi or {}).get(f"{m['comp']}{m['saison']}_{m['num']}")
        if not isinstance(x, dict) or isinstance(x.get('p_dom'), bool) or not isinstance(x.get('p_dom'), (int, float)):
            continue
        debut, fige = str(x.get('debut') or ''), str(x.get('fige_le') or '')
        if not 0 <= x['p_dom'] <= 100 or debut[:10] < LANCEMENT or (fige and debut and fige >= debut):
            continue
        out[m['id']] = float(x['p_dom'])
    return out


def equipes_de(joues, venir):
    """{(comp, code): {nom, slug, v, d, pour, contre, matchs, venir, rang, groupe, cv, cd}} pour la saison."""
    E = {}
    for m in joues:
        for code, nom, off, pf, pc in ((m['dom'], m['nom_dom'], m.get('off_dom') or m['nom_dom'], m['pd'], m['pe']),
                                       (m['ext'], m['nom_ext'], m.get('off_ext') or m['nom_ext'], m['pe'], m['pd'])):
            x = E.setdefault((m['comp'], code), {'comp': m['comp'], 'code': code, 'nom': nom, 'officiel': off, 'v': 0, 'd': 0, 'pour': 0,
                                                'contre': 0, 'matchs': [], 'venir': [], 'rang': None})
            x['nom'], x['officiel'] = nom, off                   # le nom le plus récent (les parrains changent) ; 849 : nom usuel + nom officiel
            x['v' if pf > pc else 'd'] += 1
            x['pour'] += pf
            x['contre'] += pc
            x['matchs'].append(m)
    for m in venir:
        for c, n in (('dom', 'nom_dom'), ('ext', 'nom_ext')):
            x = E.get((m['comp'], m[c]))
            if x:
                m[n] = x['nom']                                  # même nom partout
                x['venir'].append(m)
    vus = {}
    for k, x in sorted(E.items()):
        s = COMPS[x['comp']][1] + '-' + (slug(x.get('officiel') or x['nom'], 70) or x['code'].lower())   # 849 : adresse inchangée (nom officiel)
        if s in vus:
            s += '-' + x['code'].lower()
        vus[s] = k
        x['slug'] = s
    # classement : la dernière phase de groupes (plus de deux équipes), groupe par groupe — victoires puis écart
    for comp in COMPS:
        phases = {}
        for m in joues:
            if m['comp'] == comp:
                phases.setdefault((m['tour'], m['groupe']), []).append(m)
        tailles = {g: len({c for m in L for c in (m['dom'], m['ext'])}) for g, L in phases.items()}
        groupes = {g: L for g, L in phases.items() if tailles[g] > 2}
        if not groupes:
            continue
        dernier = max(groupes, key=lambda g: max(m['date'] for m in groupes[g]))[0]
        for (tour, groupe), L in groupes.items():
            if tour != dernier:
                continue
            T = {}
            for m in L:
                for code, pf, pc in ((m['dom'], m['pd'], m['pe']), (m['ext'], m['pe'], m['pd'])):
                    t = T.setdefault(code, [0, 0, 0])
                    t[0 if pf > pc else 1] += 1
                    t[2] += pf - pc
            for r, (code, (v, d, diff)) in enumerate(sorted(T.items(), key=lambda kv: (-kv[1][0], kv[1][1], -kv[1][2], kv[0])), 1):
                E[(comp, code)].update({'rang': r, 'groupe': tour_fr(tour, groupe), 'cle_groupe': (tour, groupe), 'cv': v, 'cd': d,
                                        'diff': diff, 'sur': len(T)})
    return E


def joueurs_de(joues):
    """{pid: {nom, slug, equipe: (comp, code), lignes: [(match, code, stats)]}} pour la saison."""
    J = {}
    for m in joues:
        for code, L in m['joueurs'].items():
            for p in L:
                j = J.setdefault(p['pid'], {'pid': p['pid'], 'nom': p['nom'], 'lignes': []})
                j['nom'], j['equipe'] = p['nom'], (m['comp'], code)
                j['lignes'].append((m, code, p['v']))
    par_slug = {}
    for pid, j in J.items():
        par_slug.setdefault(slug(j['nom']) or 'joueur', []).append(pid)
    for s, L in par_slug.items():
        for pid in L:                                            # homonymes : le numéro officiel départage
            J[pid]['slug'] = s if len(L) == 1 else f"{s}-{slug(pid)}"[:90]
    return J


def moyennes(lignes):
    n = len(lignes)
    if not n:
        return None
    t = {k: sum(v[k] for _, _, v in lignes) for k in ['min'] + [k for k, _ in STATS]}
    m = {k: x / n for k, x in t.items()}
    m['n'] = n
    for nom, r, tt in (('p2', 't2r', 't2t'), ('p3', 't3r', 't3t'), ('plf', 'lfr', 'lft')):
        m[nom] = 100 * t[r] / t[tt] if t[tt] else None
    return m


# ------------------------------------------------------------------------------------------------- gabarit
# Feuille de style sans aucun « % » : une page de match à venir ne contient donc jamais un nombre suivi de « % ».
CSS = """:root{--bg:#0E0A24;--panel:#191338;--ink:#F4F1FF;--dim:#A9A2CC;--ok:#3ee08a;--ko:#ff6b7d;--ball:#D4FF3A;--line:rgba(255,255,255,.12)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.w{max-width:760px;margin:0 auto;padding:14px}header{display:flex;gap:10px;align-items:center;margin-bottom:10px}
header a{color:var(--ink);text-decoration:none;font-weight:700}a{color:#2EE6FF}h1{font-size:1.5rem;line-height:1.2;margin:14px 0 6px}
h2{font-size:1.1rem;margin:0 0 8px}.sub{color:var(--dim);margin:0 0 12px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:12px 14px;margin:12px 0;overflow-x:auto}
.ok{color:var(--ok)}.ko{color:var(--ko)}ul.l{padding-left:18px;margin:6px 0}ul.l li{margin:6px 0}small{color:var(--dim)}
.sc{font-size:1.9rem;font-weight:700;margin:4px 0}
table{border-collapse:collapse;font-size:.92rem;margin:6px 0}
tr.tot td{font-weight:700;border-top:2px solid var(--line)}
th,td{padding:5px 8px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}th{color:var(--dim);font-weight:600}
th:first-child,td:first-child{text-align:left}td.n{white-space:normal}.cp th,.cp td{padding:4px 5px;font-size:.84rem}.cp td.n{min-width:96px;text-align:left}.hm td:first-child,.hm th:first-child{position:sticky;left:0;background:var(--panel);z-index:1}
.nt{display:inline-block;min-width:24px;padding:0 5px;border-radius:6px;font-weight:700;color:#141225}.nt.h{background:#45F0A0}.nt.m{background:#E8B931}.nt.b{background:#FF9A3C}
.kpi{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.kpi div{flex:1 1 90px;background:rgba(255,255,255,.06);border:1px solid var(--line);border-radius:12px;padding:8px 10px}
.kpi b{display:block;font-size:1.15rem}.kpi span{font-size:.78rem;color:var(--dim)}
.cta{display:inline-block;margin-top:8px;background:var(--ball);color:#141225;font-weight:600;padding:9px 15px;border-radius:18px;text-decoration:none}
footer{color:var(--dim);font-size:.8rem;margin-top:24px}.fil{color:var(--dim);font-size:.82rem;margin:0 0 4px}.fil a{color:var(--dim)}
header a.lg{margin-left:auto;font-weight:400;font-size:.85rem;color:var(--dim);border:1px solid var(--line);border-radius:12px;padding:2px 9px}"""
MENTION_JEU = ("Ce site ne donne aucun conseil de pari. Les paris sportifs sont interdits aux mineurs ; jouer comporte des "
               "risques : 09 74 75 13 13 (appel non surtaxé).")   # 764 : la mention jeu responsable des pages du tennis
# 777 : la mention anglaise, mot pour mot celle des pages anglaises du tennis (scripts/pages_seo.py, T['en']['pied'])
MENTION_JEU_EN = 'This site gives no betting advice. Sports betting is for adults only and carries risks.'
APPEL = "Le % de l'algo et les stats attendues de chaque joueur sur gamesetalgo.com/basket"
APPEL_EN = "The algo's % and each player's expected stats on gamesetalgo.com/basket"
PIED = ("Résultats et feuilles de match : données officielles de l'EuroLeague et de l'EuroCup. Game Set Algo publie ses "
        "calculs avant chaque match et les compare ensuite au résultat. " + MENTION_JEU)
PIED_EN = ("Results and box scores: official EuroLeague and EuroCup data. Game Set Algo publishes its calculations before "
           "each match and then compares them with the result. " + MENTION_JEU_EN)


def fil_ariane(etapes, L='fr'):
    """775 : fil d'Ariane — [(nom, chemin)] après « Game Set Algo › Basket » ; la dernière étape est la page elle-même.
    → (le fil visible, les données structurées BreadcrumbList). 777 : en anglais, les deux premières étapes mènent à
    l'accueil et à l'appli en anglais (?lang=en)."""
    tout = [('Game Set Algo', tx(L, '/', '/?lang=en')), (tx(L, 'Basket', 'Basketball'), appli(L))] + list(etapes)
    visible = ' › '.join(f'<a href="{e(c)}">{e(n)}</a>' for n, c in tout[:-1]) + f' › <span>{e(tout[-1][0])}</span>'
    ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': n, 'item': SITE + c} for i, (n, c) in enumerate(tout, 1)]}
    nom = tx(L, "Fil d'Ariane", 'Breadcrumb')
    return f'<nav class="fil" aria-label="{nom}">{visible}</nav>', ld


def page(titre, desc, chemin, corps, ld=None, indexer=True, fil=None, og='article', L='fr', script=''):
    """chemin : sans préfixe de langue (« /basket/match/e2026-17 ») ; la page existe dans les deux langues (777), chacune
    avec sa propre adresse officielle et les mêmes renvois hreflang (fr, en, x-default = le français)."""
    visible, ld_fil = fil_ariane(fil, L) if fil else ('', None)
    lds = ''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace('</', '<\\/') + '</script>'
                  for x in list(ld or []) + ([ld_fil] if ld_fil else []))
    B, A = base(L), appli(L)
    url = SITE + pre(L) + chemin
    autre = 'en' if L == 'fr' else 'fr'
    alt = (''.join(f'<link rel="alternate" hreflang="{x}" href="{SITE}{e(pre(x) + chemin)}">' for x in LANGUES)
           + f'<link rel="alternate" hreflang="x-default" href="{SITE}{e(chemin)}">')
    nav = (f'<a href="{A}">{tx(L, "Pronostics basket du jour", "Today&#x27;s basketball predictions")}</a> · <a href="{B}/{COMPS["E"][1]}">EuroLeague</a> · '
           f'<a href="{B}/{COMPS["U"][1]}">EuroCup</a> · <a href="{B}/matchs">{tx(L, "Matchs", "Matches")}</a> · <a href="{B}/equipes">{tx(L, "Équipes", "Teams")}</a>'
           f' · <a href="{B}/joueurs">{tx(L, "Joueurs", "Players")}</a> · <a href="{tx(L, "/", "/?lang=en")}">Tennis</a>')
    return f"""<!doctype html>
<html lang="{L}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}">{alt}
{'' if indexer else '<meta name="robots" content="noindex, follow">'}<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(url)}"><meta property="og:type" content="{og}">
<meta property="og:site_name" content="Game Set Algo"><meta property="og:locale" content="{tx(L, 'fr_FR', 'en_GB')}"><meta property="og:image" content="{SITE}/partage.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">{lds}
<style>{CSS}</style></head><body><div class="w">
<header><img src="/mascotte/logo-duo.svg" alt="" width="30" height="30"><a href="{A}">Game Set Algo · {tx(L, 'basket', 'basketball')}</a><a class="lg" href="{e(pre(autre) + chemin)}" hreflang="{autre}" lang="{autre}">{tx(L, 'English', 'Français')}</a></header>
{visible}{corps}
<footer><p>{nav}</p><p>{e(tx(L, PIED, PIED_EN))}</p></footer>
</div>{('<script>' + script + '</script>') if script else ''}</body></html>
"""


# 846 (10/12/2026, Lucas : « comme pour le tennis, on affiche le % » ; « il faut que l'on voie clairement compte
# gratuit ») : sur la page d'un match À VENIR, le % de l'algo est GRATUIT avec un compte confirmé. Le HTML n'en contient
# aucun (Google ne voit jamais un %) : VENIR_JS demande au site le fichier du basket que CE visiteur a le droit de lire
# (« compte » ou « plus » s'il est connecté, « libre » sinon, avec les deux matchs offerts du jour) et remplit le panneau ;
# sinon, l'appel au compte gratuit. Le générateur, lui, ne lit toujours que la version libre.
VENIR_JS = (
    "(function(){var z=document.querySelector('.panel.prono-b[data-id]');if(!z||!window.fetch)return;var fr=document.documentElement.lang!=='en';"
    "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c];});}"
    "function cj(v){var x=(100/Math.max(v,0.1)).toFixed(2);return fr?x.replace('.',','):x;}"
    "fetch(z.getAttribute('data-src'),{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){"
    "var m=((d&&d.matchs)||[]).filter(function(x){return x.id===z.getAttribute('data-id')&&typeof x.p_dom==='number';})[0];if(!m)return;"
    "var p=Math.round(m.p_dom),q=100-p,s=fr?' %':'%',dom=z.getAttribute('data-dom'),ext=z.getAttribute('data-ext');"
    "z.innerHTML='<h2 style=\"margin-top:0\">'+e(z.querySelector('h2').textContent)+'</h2>'"
    "+'<p class=\"vs\"><b>'+e(dom)+'</b> '+p+s+' – '+q+s+' <b>'+e(ext)+'</b></p>'"
    "+'<p><small>'+(fr?'Cote juste : ':'Fair odds: ')+cj(m.p_dom)+' – '+cj(100-m.p_dom)+(m.en_rodage?(fr?' · 🧪 en rodage':' · 🧪 learning'):'')+'</small></p>'"
    "+'<a class=\"cta\" href=\"'+e(z.getAttribute('data-app'))+'\">'+(fr?'Voir le match dans l\\'appli →':'See the match in the app →')+'</a>';"
    "}).catch(function(){});})();")


def panneau_compte(id_appli, src, dom, ext, L='fr'):
    """846 : le panneau « % de l'algo » d'un match à venir — fermé dans le HTML, ouvert par VENIR_JS."""
    ins = '/?compte=inscription' if L == 'fr' else '/?lang=en&compte=inscription'
    cx = ins.replace('inscription', 'connexion')
    if L == 'fr':
        h, txt, cta, deja = ("Le % de l'algo", "🔓 Le % de victoire de l'algo pour ce match est <b>gratuit avec un compte</b> "
                             "(une adresse e-mail suffit).", 'Créer mon compte gratuit', "J'ai déjà un compte")
    else:
        h, txt, cta, deja = ("The algo's %", "🔓 The algo's win % for this match is <b>free with an account</b> "
                             "(an email address is enough).", 'Create my free account', 'I already have an account')
    return (f'<div class="panel prono-b" data-id="{e(id_appli)}" data-src="{e(src)}" data-dom="{e(dom)}" data-ext="{e(ext)}" '
            f'data-app="{e(appli(L))}"><h2 style="margin-top:0">{e(h)}</h2><p>{txt}</p>'
            f'<p><a class="cta" href="{e(ins)}">{e(cta)} →</a> <a href="{e(cx)}">{e(deja)}</a></p></div>')


def bloc_appel(offert=False, L='fr'):
    if L == 'fr':
        plus = ('<p><small>Ce match est offert aujourd\'hui : il est ouvert à tous.</small></p>' if offert
                else '<p><small>Le % est gratuit avec un compte ; le reste du calcul et les joueurs avec l\'accès Plus (deux matchs offerts en entier chaque jour). '
                      '<b>Compte gratuit : 3 jours d\'accès Plus offerts, sans carte bancaire ni abonnement à activer.</b></small></p>')   # 944
    else:
        plus = ('<p><small>This match is free today: it is open to everyone.</small></p>' if offert
                else '<p><small>The % is free with an account; the rest of the calculation and the players with Plus access (two matches fully free every day). '
                      '<b>Free account: 3 days of Plus access on us when you sign up, no card and no subscription to activate.</b></small></p>')   # 944
    return f'<a class="cta" href="{appli(L)}">{e(tx(L, APPEL, APPEL_EN))}</a>{plus}'


def lien_equipe(E, comp, code, nom=None, L='fr'):
    x = E.get((comp, code))
    return f'<a href="{base(L)}/equipe/{x["slug"]}">{e(x["nom"])}</a>' if x else e(nom or code)


def lien_joueur(J, pid, nom=None, L='fr'):
    j = J.get(pid)
    return f'<a href="{base(L)}/joueur/{j["slug"]}">{e(j["nom"])}</a>' if j else e(nom or '')


def ligne_resultat(m, code, E, avec_date=True, L='fr'):
    """« V 92-85 contre Real Madrid (22 octobre 2026) » vu de l'équipe code, avec le lien du match
    (en anglais : « W 92-85 vs Real Madrid (22 October 2026) »)."""
    dom = code == m['dom']
    pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
    adv = lien_equipe(E, m['comp'], m['ext'] if dom else m['dom'], m['nom_ext'] if dom else m['nom_dom'], L)
    v = f'<b class="ok">{tx(L, "V", "W")}</b>' if pf > pc else f'<b class="ko">{tx(L, "D", "L")}</b>'
    return (f'{v} <a href="{base(L)}/match/{m["id"]}">{pf}-{pc}</a> {lieu(dom, L)} {adv}'
            + (f' <small>({e(jour_txt(m["date"], L))})</small>' if avec_date else ''))


def lieu(dom, L='fr'):
    return tx(L, 'contre' if dom else 'chez', 'vs' if dom else 'at')


def groupe_de(x, L='fr'):
    """Le nom de la phase et du groupe d'une équipe classée, dans la langue de la page."""
    return tour_txt(*x['cle_groupe'], L) if x and x.get('cle_groupe') else ''


def ligne_classement(x, L='fr'):
    if not x or not x.get('rang'):
        return ''
    if L == 'fr':
        return (f"{rang_fr(x['rang'])} sur {x['sur']} ({e(x['groupe'])}) · {pluriel(x['cv'], 'victoire')}, {pluriel(x['cd'], 'défaite')}")
    return (f"{rang_txt(x['rang'], L)} of {x['sur']} ({e(groupe_de(x, L))}) · {compte(x['cv'], 'win')}, {compte(x['cd'], 'loss', 'losses')}")


def evenement(m, E, L='fr'):
    """Données structurées d'un match (schema.org SportsEvent) : rien d'autre que l'affiche, la date et, joué, le score."""
    comp = COMPS[m['comp']][0]
    eqs = []
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        x = {'@type': 'SportsTeam', 'name': nom}
        if (m['comp'], code) in E:
            x['url'] = f"{SITE}{base(L)}/equipe/{E[(m['comp'], code)]['slug']}"
        eqs.append(x)
    debut = debut_iso(m['date'], m['heure'])
    return {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': versus(m, L),
            'sport': 'Basketball', 'startDate': debut, 'endDate': debut, 'homeTeam': eqs[0], 'awayTeam': eqs[1],
            'competitor': eqs, 'performer': eqs, 'url': f"{SITE}{base(L)}/match/{m['id']}",
            'eventStatus': 'https://schema.org/EventScheduled',
            'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
            'image': [SITE + '/partage.png'], 'location': {'@type': 'Place', 'name': f"{comp} · {m['nom_dom']}"},
            # 844 (10/12/2026, Search Console : 38 « Événements » non valides, « startDate » et « location » manquants) :
            # c'était le superEvent « EuroLeague 2026-27 », lu par Google comme un second événement incomplet. Retiré ;
            # l'organisateur, sûr, est ajouté (recommandé par Google).
            'organizer': {'@type': 'SportsOrganization', 'name': 'Euroleague Basketball', 'url': 'https://www.euroleaguebasketball.net'}}


# ------------------------------------------------------------------------------------------------- feuille (1073)
# 1073 (18/12/2026, Lucas : « après chaque match terminé, le résultat et les stats des joueurs, avec à côté ce que l'algo
# avait annoncé ») — la feuille de match COMPLÈTE d'une page « match joué », commune à l'Europe et à la NBA
# (basket/nba/pages_nba.py) : tous les joueurs entrés en jeu, triés par minutes ; minutes, points, rebonds, passes,
# (évaluation en Europe), interceptions, contres, balles perdues, tirs, 3 points, lancers, fautes, +/− ; la ligne des
# totaux ; les joueurs qui n'ont pas joué. Des faits de la feuille officielle. Aucune nouvelle
# famille de pages : le contenu des pages existantes s'enrichit (scripts/seo_qualite.py inchangé).
def _rt(r, t):
    return f'{r:.0f}/{t:.0f}'


def _pm(x):
    if x is None:
        return '–'
    x = round(float(x))
    return f'+{x}' if x > 0 else ('−' + str(-x) if x < 0 else '0')


def table_feuille(m, code, entete, lien, L='fr', nba=False):
    """Le panneau d'une équipe : la feuille complète (vide si l'équipe n'a aucune ligne). lien(p) → le nom (lien ou texte)."""
    Lj = sorted(m['joueurs'].get(code, []), key=lambda p: (-p['v']['min'], p['nom']))
    if not Lj:
        return ''
    g = lambda p, k: float(p['v'].get(k) or 0)   # noqa: E731
    tirs = lambda p: (g(p, 't2r') + g(p, 't3r'), g(p, 't2t') + g(p, 't3t'))   # noqa: E731
    tete = ([tx(L, 'Joueur', 'Player'), 'Min', 'Pts', 'Reb', tx(L, 'Passes', 'Ast')] + ([] if nba else [tx(L, 'Éval', 'PIR')])
            + [tx(L, 'Int', 'Stl'), tx(L, 'Ctr', 'Blk'), tx(L, 'BP', 'TO'), tx(L, 'Tirs', 'FG'), tx(L, '3 pts', '3P'), tx(L, 'LF', 'FT'),
               tx(L, 'F', 'PF'), '+/−'])

    def cases(p):
        t = tirs(p)
        c = [f"{round(g(p, 'min'))}", f"<b>{g(p, 'pts'):.0f}</b>", f"{g(p, 'reb'):.0f}", f"{g(p, 'pd'):.0f}"]
        if not nba:
            c.append(f"{g(p, 'eval'):.0f}")
        c += [f"{g(p, 'int'):.0f}", f"{g(p, 'ctr'):.0f}", f"{g(p, 'bp'):.0f}", _rt(*t), _rt(g(p, 't3r'), g(p, 't3t')),
              _rt(g(p, 'lfr'), g(p, 'lft')), f"{g(p, 'pf'):.0f}", _pm(p.get('pm'))]
        return c
    lignes = ''.join('<tr><td class="n">' + lien(p) + ('*' if p.get('titulaire') else '') + '</td>'
                     + ''.join(f'<td>{c}</td>' for c in cases(p)) + '</tr>' for p in Lj)
    S = {k: sum(g(p, k) for p in Lj) for k in ('min', 'pts', 'reb', 'pd', 'eval', 'int', 'ctr', 'bp', 't2r', 't2t', 't3r', 't3t', 'lfr', 'lft', 'pf')}
    tr_, tt_ = S['t2r'] + S['t3r'], S['t2t'] + S['t3t']
    tot = [f"{round(S['min'])}", f"<b>{S['pts']:.0f}</b>", f"{S['reb']:.0f}", f"{S['pd']:.0f}"] + ([] if nba else [f"{S['eval']:.0f}"]) + [
        f"{S['int']:.0f}", f"{S['ctr']:.0f}", f"{S['bp']:.0f}", _rt(tr_, tt_), _rt(S['t3r'], S['t3t']), _rt(S['lfr'], S['lft']), f"{S['pf']:.0f}", '']
    ligne_tot = f'<tr class="tot"><td>{tx(L, "Total", "Total")}</td>' + ''.join(f'<td>{c}</td>' for c in tot) + '</tr>'
    # (aucun pourcentage ici : une page de match sans % publié n'affiche aucun « N % », 775 — les tirs restent en réussis/tentés)
    adresse = f"<p><small>{tx(L, '* dans le cinq de départ · Tirs, 3 pts, LF : réussis/tentés.', '* starter · FG, 3P, FT: made/attempted.')}</small></p>"
    D = [x for x in (m.get('dnp') or {}).get(code) or [] if x]
    dnp = (f"<p><small>{tx(L, 'N’ont pas joué', 'Did not play')}{' : ' if L == 'fr' else ': '}{e(', '.join(D))}.</small></p>" if D else '')
    return (f'<div class="panel"><h2>{entete}</h2><table><tr>' + ''.join(f'<th>{x}</th>' for x in tete) + f'</tr>{lignes}{ligne_tot}</table>'
            f'{adresse}{dnp}</div>')


def resume_publie(x, depuis='2026-12-14'):
    """Les projections publiées des joueurs les plus attendus d'un match JOUÉ, gardées par le suivi
    (basket/projections_suivi.py : [[nom, valeur, bas, haut, réel]], figées avant le début), ou None."""
    if not isinstance(x, dict) or not isinstance(x.get('resume'), list):
        return None
    debut, fige = str(x.get('debut') or ''), str(x.get('fige_le') or '')
    if debut[:10] < depuis or (fige and debut and fige >= debut):
        return None
    R = [z for z in x['resume'] if isinstance(z, list) and len(z) >= 5 and z[0]
         and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in z[1:5])]
    return R or None


def bloc_projections(resume, nommer, L='fr'):
    """Le panneau « projections publiées avant le match » : ✅ dans la fourchette, ⚠️ au-dessus, ❌ en dessous."""
    if not resume:
        return ''
    li = []
    for nom, c, lo, hi, r in resume:
        if lo <= r <= hi:
            v, cl = tx(L, '✅ dans la fourchette', '✅ inside the range'), 'ok'
        elif r > hi:
            v, cl = tx(L, '⚠️ au-dessus de la fourchette', '⚠️ above the range'), 'ko'
        else:
            v, cl = tx(L, '❌ en dessous de la fourchette', '❌ below the range'), 'ko'
        if L == 'fr':
            li.append(f'<li><b>{e(nommer(nom))}</b> : {r:.0f} points (projection {nb(c, 1, L)}, fourchette {nb(lo, 0, L)} à {nb(hi, 0, L)}) — <span class="{cl}">{v}</span></li>')
        else:
            li.append(f'<li><b>{e(nommer(nom))}:</b> {r:.0f} points (projection {nb(c, 1, L)}, range {nb(lo, 0, L)} to {nb(hi, 0, L)}) — <span class="{cl}">{v}</span></li>')
    titre_ = tx(L, "Les projections de l'algo, publiées avant le match", "The algo's projections, published before the match")
    note = tx(L, "Les joueurs les plus attendus aux points. La projection et sa fourchette (8 fois sur 10, la valeur tombe dedans) ont été publiées avant le match, figées, puis comparées au réel : erreurs comprises.",
              'The players expected to score the most. The projection and its range (8 times out of 10, the figure lands inside) were published before the match, frozen, then compared with the actual figure: misses included.')
    return f'<div class="panel"><h2>{titre_}</h2><ul class="l">{"".join(li)}</ul><p><small>{note}</small></p></div>'


# ------------------------------------------------------------------------------------------------- pages
def page_match(m, E, J, p_publie=None, L='fr', resume=None):
    """Un match JOUÉ : résultat, quart-temps, % publié avant le match (s'il a été suivi) et verdict, feuille de match.
    1073 : la feuille complète (table_feuille) et, s'il y en a, les projections des joueurs publiées avant le match
    (resume : [[nom, valeur, bas, haut, réel]], suivi des projections, basket/projections_suivi.py)."""
    B = base(L)
    comp = COMPS[m['comp']][0]
    dom_gagne = m['pd'] > m['pe']
    gagnant, perdant = (m['nom_dom'], m['nom_ext']) if dom_gagne else (m['nom_ext'], m['nom_dom'])
    sc = f"{max(m['pd'], m['pe'])}-{min(m['pd'], m['pe'])}"
    quand = quand_txt(m['date'], m['heure'], L)
    sous = ' · '.join(x for x in (comp, tour_txt(m['tour'], m['groupe'], L), quand) if x)
    aff = versus(m, L)
    algo, d_algo = '', ''
    if p_publie is not None:
        fav_dom = p_publie >= 50
        fav, pct = (m['nom_dom'] if fav_dom else m['nom_ext']), round(p_publie if fav_dom else 100 - p_publie)
        bon = fav_dom == dom_gagne
        # 845 (Lucas : « on devrait parler des cotes ») : la cote juste de l'algo, 1 / probabilité — comme sur /basket
        cj = f"{round(100 / max(p_publie if fav_dom else 100 - p_publie, 0.1), 2):.2f}"
        cj = cj.replace('.', ',') if L == 'fr' else cj
        if L == 'fr':
            verdict = '<span class="ok">✅ l\'algo a vu juste</span>' if bon else '<span class="ko">❌ l\'algo s\'est trompé</span>'
            algo = (f'<p><b>L\'algo avant le match :</b> {e(fav)} gagnant à {pct} % (cote juste {cj}) — {verdict}.</p><p><small>Ce % a été publié avant '
                    f'le match, figé, puis comparé au résultat : tous les matchs comptent, erreurs comprises.</small></p>')
            d_algo = f" L'algo donnait {fav} gagnant à {pct} % avant le match (cote juste {cj}) : {'vu juste' if bon else 'manqué'}."
        else:
            verdict = '<span class="ok">✅ the algo was right</span>' if bon else '<span class="ko">❌ the algo was wrong</span>'
            algo = (f'<p><b>The algo before the match:</b> {e(fav)} to win at {pct}% (fair odds {cj}) — {verdict}.</p><p><small>This % was published '
                    f'before the match, frozen, then compared with the result: every match counts, errors included.</small></p>')
            d_algo = f" The algo had {fav} to win at {pct}% before the match (fair odds {cj}): {'right' if bon else 'wrong'}."
    quarts = ''
    if m.get('quarts'):
        a, b = m['quarts']
        noms = [tx(L, f"QT{i + 1}", f"Q{i + 1}") if i < 4 else tx(L, f"Prol. {i - 3}", f"OT{i - 3}") for i in range(len(a))]
        quarts = (f'<table><tr><th>{tx(L, "Équipe", "Team")}</th>' + ''.join(f'<th>{n}</th>' for n in noms) + '<th>Total</th></tr>'
                  + ''.join(f'<tr><td>{e(n)}</td>' + ''.join(f'<td>{x}</td>' for x in Lq) + f'<td><b>{t}</b></td></tr>'
                            for n, Lq, t in ((m['nom_dom'], a, m['pd']), (m['nom_ext'], b, m['pe']))) + '</table>')
    feuilles = ''
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        # 1073 : la feuille COMPLÈTE (tirs, 3 points, lancers, interceptions, contres, balles perdues, fautes, +/−), triée
        # par minutes, avec la ligne des totaux et les joueurs qui n'ont pas joué
        feuilles += table_feuille(m, code, lien_equipe(E, m["comp"], code, nom, L), lambda p: lien_joueur(J, p['pid'], p['nom'], L), L)
    feuilles = bloc_projections(resume, nom_joueur, L) + feuilles     # 1073 : les projections publiées avant le match
    if L == 'fr':
        quoi = "résultat et pronostic de l'algo" if p_publie is not None else 'résultat et statistiques'   # 775 : jamais « pronostic » sans % publié
    else:
        quoi = "result and the algo's prediction" if p_publie is not None else 'result and stats'
    eqs = f"{lien_equipe(E, m['comp'], m['dom'], m['nom_dom'], L)} · {lien_equipe(E, m['comp'], m['ext'], m['nom_ext'], L)}"
    hub = f"{B}/{COMPS[m['comp']][1]}"
    if L == 'fr':
        corps = f"""<h1>{e(aff)} : {quoi}</h1>
<p class="sub">{e(sous)}</p>
<div class="panel"><p class="sc">{e(m['nom_dom'])} {m['pd']} – {m['pe']} {e(m['nom_ext'])}</p>
<p><b>Résultat :</b> {e(gagnant)} bat {e(perdant)} {sc}.</p>{quarts}{algo}</div>
<p>Les équipes : {eqs} · <a href="{hub}">{comp} : matchs et classement</a></p>
{feuilles}<div class="panel"><p>Avant chaque match d'EuroLeague et d'EuroCup :</p>{bloc_appel()}</div>"""
        titre = f"{aff} ({m['pd']}-{m['pe']}) : {quoi} · {comp}"
        desc = f"{comp}, {jour_fr(m['date'])} : {gagnant} bat {perdant} {sc}.{d_algo} La feuille de match, joueur par joueur."
    else:
        corps = f"""<h1>{e(aff)}: {e(quoi)}</h1>
<p class="sub">{e(sous)}</p>
<div class="panel"><p class="sc">{e(m['nom_dom'])} {m['pd']} – {m['pe']} {e(m['nom_ext'])}</p>
<p><b>Result:</b> {e(gagnant)} beat {e(perdant)} {sc}.</p>{quarts}{algo}</div>
<p>The teams: {eqs} · <a href="{hub}">{comp}: matches and standings</a></p>
{feuilles}<div class="panel"><p>Before each EuroLeague and EuroCup match:</p>{bloc_appel(L=L)}</div>"""
        titre = f"{aff} ({m['pd']}-{m['pe']}): {quoi} · {comp}"
        desc = f"{comp}, {jour_txt(m['date'], L)}: {gagnant} beat {perdant} {sc}.{d_algo} The box score, player by player."
    ld = evenement(m, E, L)
    ld['description'] = desc
    return page(titre, desc, f"{BASE}/match/{m['id']}", corps, [ld], L=L,
                fil=[(comp, hub), (aff, f"{B}/match/{m['id']}")])


def page_a_venir(m, E, J=None, L='fr'):
    """Un match À VENIR (même adresse que sa future page de résultat) : l'affiche, la date, l'heure, le classement et
    les derniers résultats des deux équipes, et le renvoi vers /basket. Ne reçoit que l'affiche (affiche()) : ni %, ni
    favori, ni score attendu — dans les deux langues."""
    B = base(L)
    comp = COMPS[m['comp']][0]
    quand = quand_txt(m['date'], m['heure'], L)
    fuseau = tx(L, ' (heure française)', ' (Paris time)') if heure_de(m['heure']) else ''
    sous = ' · '.join(x for x in (comp, tour_txt(m['tour'], m.get('groupe'), L), quand + fuseau) if x)
    aff = versus(m, L)
    blocs = ''
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        x = E.get((m['comp'], code))
        cl = ligne_classement(x, L)
        der = [mm for mm in (x['matchs'] if x else []) if mm['date'] < m['date']][-DERNIERS:][::-1]
        res = ''.join(f'<li>{ligne_resultat(mm, code, E, L=L)}</li>' for mm in der)
        # 775 : les joueurs les plus utilisés de la saison (feuilles officielles des matchs JOUÉS) — des noms et des liens,
        # aucun chiffre, rien de la prévision
        vus = ' · '.join(lien_joueur(J, j['pid'], L=L) for j, _ in joueurs_equipe(J or {}, (m['comp'], code))[:EN_VUE])
        if L == 'fr':
            blocs += (f'<div class="panel"><h2>{lien_equipe(E, m["comp"], code, nom)}</h2>'
                      + (f'<p>Classement : {cl}</p>' if cl else '')
                      + (f'<p>Ses derniers résultats :</p><ul class="l">{res}</ul>' if res else '<p><small>Pas encore de match cette saison.</small></p>')
                      + (f'<p>Ses joueurs les plus utilisés cette saison : {vus}</p>' if vus else '')
                      + '</div>')
        else:
            blocs += (f'<div class="panel"><h2>{lien_equipe(E, m["comp"], code, nom, L)}</h2>'
                      + (f'<p>Standings: {cl}</p>' if cl else '')
                      + (f'<p>Latest results:</p><ul class="l">{res}</ul>' if res else '<p><small>No match yet this season.</small></p>')
                      + (f'<p>Most-used players this season: {vus}</p>' if vus else '')
                      + '</div>')
    deja = [mm for mm in (E.get((m['comp'], m['dom'])) or {}).get('matchs', []) if {mm['dom'], mm['ext']} == {m['dom'], m['ext']}]
    face = ''
    if deja:
        face = (f'<div class="panel"><h2>{tx(L, "Déjà joué cette saison", "Already played this season")}</h2><ul class="l">'
                + ''.join(f'<li><a href="{B}/match/{mm["id"]}">{e(mm["nom_dom"])} {mm["pd"]}-{mm["pe"]} {e(mm["nom_ext"])}</a> '
                          f'<small>({e(jour_txt(mm["date"], L))})</small></li>' for mm in deja[::-1]) + '</ul></div>')
    hub = f"{B}/{COMPS[m['comp']][1]}"
    if L == 'fr':
        corps = f"""<h1>{e(aff)} : pronostic {comp} du {e(jour_fr(m['date']))}</h1>
<p class="sub">{e(sous)}</p>
{panneau_compte(f"{m['comp']}{m['saison']}_{m['num']}", '/basket.json', m['nom_dom'], m['nom_ext'], L)}
<div class="panel"><h2>Qui va gagner ?</h2><p>Le pronostic de l'algo pour ce match est calculé à partir des feuilles de match officielles. Il est publié avant le début, puis jugé ici après le match : le résultat, et si l'algo a vu juste.</p>
{bloc_appel(m.get('offert') is True)}</div>
{cles_europe(m, E, L)}{blocs}{face}<p><a href="{hub}">Pronostics {comp}</a> · <a href="{B}/matchs">Tous les matchs</a></p>"""
        titre = f"{aff} : pronostic {comp} du {jour_fr(m['date'])}"
        desc = (f"{comp}, {quand} : {m['nom_dom']} reçoit {m['nom_ext']}. Classement et derniers résultats des deux équipes ; "
                f"le pronostic de l'algorithme est publié avant le match sur gamesetalgo.com/basket.")
    else:
        corps = f"""<h1>{e(aff)}: {comp} prediction, {e(jour_txt(m['date'], L))}</h1>
<p class="sub">{e(sous)}</p>
{panneau_compte(f"{m['comp']}{m['saison']}_{m['num']}", '/basket.json', m['nom_dom'], m['nom_ext'], L)}
<div class="panel"><h2>Who will win?</h2><p>The algo's prediction for this match is computed from the official box scores. It is published before the start, then judged here after the match: the result, and whether the algo was right.</p>
{bloc_appel(m.get('offert') is True, L)}</div>
{cles_europe(m, E, L)}{blocs}{face}<p><a href="{hub}">{comp} predictions</a> · <a href="{B}/matchs">All matches</a></p>"""
        titre = f"{aff}: {comp} prediction, {jour_txt(m['date'], L)}"
        desc = (f"{comp}, {quand}: {m['nom_dom']} host {m['nom_ext']}. Standings and latest results of both teams; "
                f"the algorithm's prediction is published before the match on gamesetalgo.com/basket.")
    ld = evenement(m, E, L)
    ld['description'] = desc
    return page(titre, desc, f"{BASE}/match/{m['id']}", corps, [ld], L=L,
                fil=[(comp, hub), (aff, f"{B}/match/{m['id']}")], script=VENIR_JS)


def joueurs_equipe(J, cle):
    """Les joueurs d'une équipe (leurs matchs sous ce maillot), du plus utilisé au moins utilisé."""
    out = []
    for j in J.values():
        Lj = [x for x in j['lignes'] if (x[0]['comp'], x[1]) == cle]
        if Lj:
            out.append((j, moyennes(Lj)))
    out.sort(key=lambda x: (-x[1]['min'] * x[1]['n'], x[0]['nom']))
    return out


def page_equipe(x, E, J, L='fr'):
    B = base(L)
    comp = COMPS[x['comp']][0]
    n = x['v'] + x['d']
    sa = saison_fr(x['matchs'][0]['saison'])
    cl = ligne_classement(x, L)
    N = lambda v: nb(v, 1, L)   # noqa: E731
    kpi = (f'<div class="kpi"><div><b>{x["v"]} – {x["d"]}</b><span>{tx(L, "victoires – défaites", "wins – losses")}</span></div>'
           + (f'<div><b>{rang_txt(x["rang"], L)}</b><span>{e(groupe_de(x, L))}</span></div>' if x.get('rang') else '')
           + f'<div><b>{N(x["pour"] / n)}</b><span>{tx(L, "points marqués par match", "points scored per match")}</span></div>'
           f'<div><b>{N(x["contre"] / n)}</b><span>{tx(L, "points encaissés par match", "points conceded per match")}</span></div></div>')
    venir = ''
    if x['venir']:
        venir = (f'<div class="panel"><h2>{tx(L, "Prochains matchs", "Upcoming matches")}</h2><ul class="l">' + ''.join(
            f'<li><a href="{B}/match/{m["id"]}">{e(versus(m, L))}{tx(L, " : pronostic", ": prediction")}</a> <small>({e(quand_txt(m["date"], m["heure"], L))})</small></li>'
            for m in x['venir']) + f'</ul>{bloc_appel(L=L)}</div>')
    res = ''.join(f'<li>{ligne_resultat(m, x["code"], E, L=L)}</li>' for m in x['matchs'][::-1])
    eff = joueurs_equipe(J, (x['comp'], x['code']))[:PRINCIPAUX]
    lignes = ''.join(f'<tr><td class="n">{lien_joueur(J, j["pid"], L=L)}</td><td>{m["n"]}</td><td>{N(m["min"])}</td><td><b>{N(m["pts"])}</b></td>'
                     f'<td>{N(m["reb"])}</td><td>{N(m["pd"])}</td><td>{N(m["eval"])}</td></tr>' for j, m in eff)
    if not eff:
        effectif = ''
    elif L == 'fr':
        effectif = (f'<div class="panel"><h2>Joueurs principaux</h2><p><small>Moyennes réelles par match cette saison.</small></p><table><tr><th>Joueur</th><th>Matchs</th>'
                    f'<th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th><th>Éval</th></tr>{lignes}</table></div>')
    else:
        effectif = (f'<div class="panel"><h2>Main players</h2><p><small>Real averages per match this season.</small></p><table><tr><th>Player</th><th>Matches</th>'
                    f'<th>Min</th><th>Pts</th><th>Reb</th><th>Ast</th><th>PIR</th></tr>{lignes}</table></div>')
    hub = f"{B}/{COMPS[x['comp']][1]}"
    o = x.get('officiel') or x['nom']
    off = '' if o == x['nom'] else f" · {tx(L, 'nom officiel', 'official name')} : {e(o)}".replace(' : ', ': ' if L != 'fr' else ' : ')
    if L == 'fr':
        corps = f"""<h1>{e(x['nom'])} : pronostics et résultats {comp} {sa}</h1>
<p class="sub">{e(comp)} · saison {sa}{off}</p>
<div class="panel"><h2>Bilan de la saison</h2>{kpi}{f'<p>Classement : {cl}</p>' if cl else ''}</div>
{venir}{bloc_saison_equipe(x, L)}{effectif}<div class="panel"><h2>Matchs de la saison</h2><ul class="l">{res}</ul></div>
<p><a href="{hub}">Pronostics {comp}</a> · <a href="{B}/equipes">Toutes les équipes</a></p>"""
        titre = f"{x['nom']} : pronostics et résultats {comp} {sa}"
        desc = (f"{x['nom']} en {comp} {sa} : {pluriel(x['v'], 'victoire')}, {pluriel(x['d'], 'défaite')}"
                + (f", {rang_fr(x['rang'])} ({x['groupe']})" if x.get('rang') else '')
                + f", {nb(x['pour'] / n)} points marqués par match. Prochains matchs, résultats et joueurs.")
    else:
        corps = f"""<h1>{e(x['nom'])}: {comp} {sa} predictions and results</h1>
<p class="sub">{e(comp)} · {sa} season{off}</p>
<div class="panel"><h2>Season record</h2>{kpi}{f'<p>Standings: {cl}</p>' if cl else ''}</div>
{venir}{bloc_saison_equipe(x, L)}{effectif}<div class="panel"><h2>Season matches</h2><ul class="l">{res}</ul></div>
<p><a href="{hub}">{comp} predictions</a> · <a href="{B}/equipes">All teams</a></p>"""
        titre = f"{x['nom']}: {comp} {sa} predictions and results"
        desc = (f"{x['nom']} in the {comp} {sa}: {compte(x['v'], 'win')}, {compte(x['d'], 'loss', 'losses')}"
                + (f", {rang_txt(x['rang'], L)} ({groupe_de(x, L)})" if x.get('rang') else '')
                + f", {N(x['pour'] / n)} points scored per match. Upcoming matches, results and players.")
    import profil_basket as PB                                   # 889 : le profil de ses matchs, en questions-réponses
    pf, faq = PB.bloc_equipe(x['comp'], x['code'], x['nom'], PROFIL['P'], PROFIL['G'], L, pct=True)
    if pf and PROFIL.get('M'):                                  # 894 : vers la page Comparer
        pf += ('<p><a href="' + B + '/comparer?c=' + x['comp'] + '&amp;a=' + x['code'] + '">' + tx(L, 'Comparer avec une autre équipe →', 'Compare with another team →') + '</a></p>')
    if pf:
        corps = corps.replace('<div class="panel"><h2>Matchs de la saison</h2>', pf + '<div class="panel"><h2>Matchs de la saison</h2>', 1) \
            .replace('<div class="panel"><h2>Season matches</h2>', pf + '<div class="panel"><h2>Season matches</h2>', 1)
    ld = [{'@context': 'https://schema.org', '@type': 'SportsTeam', 'name': x['nom'], 'sport': 'Basketball',
           **({'alternateName': o} if o != x['nom'] else {}),
           'url': f"{SITE}{B}/equipe/{x['slug']}", 'memberOf': {'@type': 'SportsOrganization', 'name': comp},
           'athlete': [{'@type': 'Person', 'name': j['nom'], 'url': f"{SITE}{B}/joueur/{j['slug']}"} for j, _ in eff]}]
    return page(titre, desc, f"{BASE}/equipe/{x['slug']}", corps, ld + ([faq] if faq else []), og='website', L=L,
                fil=[(comp, hub), (x['nom'], f"{B}/equipe/{x['slug']}")])


def seuils_reperes(base):
    """785/791 : mêmes seuils que la fiche joueur du site (pas de 5 au-dessus de 12, de 2 au-dessus de 5, sinon 1)."""
    pas = 5 if base >= 12 else 2 if base >= 5 else 1
    t1 = max(pas, int(base // pas) * pas)
    return [x for x in (t1 - pas, t1, t1 + pas) if x > 0]


def reperes(lignes, L='fr'):
    """791 (Lucas : repères sur les pages Google) : ses 10 derniers matchs, « au moins N dans X des 10 derniers »,
    régularité et tendance, pour les points, rebonds et passes. Descriptif, comme sur la fiche du site. Rend (html, phrase)."""
    fr = L == 'fr'
    if len(lignes) < 5:
        return '', ''
    der = [v for _, _, v in lignes[-10:]][::-1]
    tous = [v for _, _, v in lignes][::-1]
    blocs, phrase = [], ''
    for k, nom_fr, nom_en in (('pts', 'points', 'points'), ('reb', 'rebonds', 'rebounds'), ('pd', 'passes', 'assists'), ('min', 'minutes', 'minutes')):   # 803 : + minutes
        if any(k not in x for x in der):
            continue
        v = [x[k] for x in der]
        n, m = len(v), sum(v) / len(v)
        S = seuils_reperes(m)
        cpt = [(t, sum(1 for x in v if x >= t)) for t in S]
        sd = (sum((x - m) ** 2 for x in v) / n) ** 0.5
        cv = sd / m if m > 0.5 else None
        reg = None if cv is None else (tx(L, 'très régulier', 'very consistent') if cv < 0.25 else tx(L, 'régulier', 'consistent') if cv < 0.4
                                       else tx(L, 'irrégulier', 'inconsistent') if cv < 0.6 else tx(L, 'très irrégulier', 'very inconsistent'))
        m5 = sum(x[k] for x in tous[:5]) / min(5, len(tous))
        avt = [x[k] for x in tous[5:20]]
        sens = ''
        if len(avt) >= 3:
            mA = sum(avt) / len(avt)
            d = m5 - mA
            sens = tx(L, 'stable', 'steady') if abs(d) < max(1, 0.12 * abs(mA)) else (tx(L, 'en hausse', 'rising') if d > 0 else tx(L, 'en baisse', 'falling'))
        nom = nom_fr if fr else nom_en
        t_ = ', '.join(f"{tx(L, 'au moins', 'at least')} {t} : <b>{c}/{n}</b>" if fr else f"at least {t}: <b>{c}/{n}</b>" for t, c in cpt)
        vals = ' · '.join(f'{x:.0f}' for x in v)
        blocs.append(f"<tr><td>{nom.capitalize()}</td><td>{vals}</td><td>{t_}</td><td>{reg or '–'}{(' · ' + sens) if sens else ''}</td></tr>")
        if k == 'pts' and not phrase:
            t, c = max(((t, c) for t, c in cpt if c >= 0.7 * n), default=(None, None))
            if t:
                phrase = tx(L, f"Au moins {t} points dans {c} de ses {n} derniers matchs.", f"At least {t} points in {c} of his last {n} matches.")
    html = (f'<div class="panel"><h2>{tx(L, "Ses repères sur les 10 derniers matchs", "Key markers over his last 10 matches")}</h2>'
            f'<table><tr><th>{tx(L, "Stat", "Stat")}</th><th>{tx(L, "Du plus récent au plus ancien", "Most recent first")}</th>'
            f'<th>{tx(L, "Au moins", "At least")}</th><th>{tx(L, "Régularité · tendance", "Consistency · trend")}</th></tr>{"".join(blocs)}</table>'
            f'<p><small>{tx(L, "Repères tirés de ses matchs : ils décrivent, ils ne prédisent pas. Tendance : ses 5 derniers matchs comparés aux 15 d’avant.", "Markers from his matches: they describe, they don’t predict. Trend: his last 5 matches compared with the 15 before.")}</small></p></div>')
    return html, phrase


COURTES_18 = {'min': 'minutes', 'pts': 'points', 't2r': 't2_reussis', 't2t': 't2_tentes', 't3r': 't3_reussis', 't3t': 't3_tentes',
              'lfr': 'lf_reussis', 'lft': 'lf_tentes', 'ro': 'rebonds_off', 'rd': 'rebonds_def', 'reb': 'rebonds', 'pd': 'passes',
              'int': 'interceptions', 'bp': 'pertes', 'ctr': 'contres', 'pf': 'fautes', 'eval': 'evaluation'}


def note_perf(comp, v):
    """935 : la note de performance (0 à 100, basket/notes_perf.py) d'une ligne de page ({min, pts, …}) ; None sinon."""
    import notes_perf as NP
    x = [None] * len(NP.NOMS18)
    for k, nom in COURTES_18.items():
        if k in v:
            x[NP.IX[nom]] = v[k]
    if comp == 'N' and x[NP.IX['fautes']] is None:
        return None
    return NP.note_de(comp, x)


def case_note(n):
    return '<td>–</td>' if n is None else f'<td><span class="nt {"h" if n >= 60 else "m" if n >= 45 else "b"}">{n}</span></td>'


def note_moyenne(comp, lignes):
    N_ = [note_perf(comp, v) for _, _, v in lignes]
    N_ = [x for x in N_ if x is not None]
    return round(sum(N_) / len(N_)) if N_ else None


def legende_note(comp, L='fr'):
    base_ = tx(L, 'du « game score »', 'the game score') if comp == 'N' else tx(L, "de l'évaluation", 'the PIR')
    return (f'<p><small>{tx(L, "Note de performance (sur 100) : où se place le match parmi tous les matchs de joueurs de la compétition, saisons 2021-22 à 2025-26 ; 70 = mieux que 70 % d’entre eux. Calculée à partir ", "Performance score (out of 100): where the match ranks among all player matches of the competition, 2021-22 to 2025-26; 70 = better than 70% of them. Based on ")}'
            f'{base_}.</small></p>')


def page_joueur(j, E, J, L='fr'):
    B = base(L)
    moy = moyennes(j['lignes'])
    eq = E.get(j['equipe'])
    comp = COMPS[j['equipe'][0]][0]
    sa = saison_fr(j['lignes'][0][0]['saison'])
    nom_eq = eq['nom'] if eq else j['equipe'][1]
    N = lambda v: nb(v, 1, L)   # noqa: E731

    def pct(v):
        return N(v) + tx(L, ' %', '%') if v is not None else '–'

    def tirs(r, t, p):                                           # « 3,0 sur 6,0 (50,0 %) » · « 3.0 of 6.0 (50.0%) »
        return f"{N(moy[r])} {tx(L, 'sur', 'of')} {N(moy[t])} ({pct(moy[p])})"
    fr = L == 'fr'
    kpi = ('<div class="kpi">' + ''.join(f'<div><b>{v}</b><span>{l}</span></div>' for v, l in (
        (moy['n'], 'matchs joués' if fr else 'matches played'), (N(moy['min']), 'minutes'), (N(moy['pts']), 'points'),
        (N(moy['reb']), 'rebonds' if fr else 'rebounds'), (N(moy['pd']), 'passes décisives' if fr else 'assists'),
        (N(moy['eval']), 'évaluation' if fr else 'PIR'))) + (lambda n: f'<div><b>{n}</b><span>{tx(L, "note de performance", "performance score")}</span></div>'
                                                             if n is not None else '')(note_moyenne(j['equipe'][0], j['lignes'])) + '</div>')   # 935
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
    for m, code, v in j['lignes'][::-1]:
        dom = code == m['dom']
        pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
        adv = lien_equipe(E, m['comp'], m['ext'] if dom else m['dom'], m['nom_ext'] if dom else m['nom_dom'], L)
        jour = f'{m["date"].day:02d}/{m["date"].month:02d}' if fr else f'{m["date"].day} {MOIS_ANGLAIS[m["date"].month - 1][:3]}'
        gagne = pf > pc
        lignes += (f'<tr><td class="n">{jour} · {lieu(dom, L)} {adv} · '
                   f'<a href="{B}/match/{m["id"]}"><span class="{"ok" if gagne else "ko"}">{tx(L, "V", "W") if gagne else tx(L, "D", "L")}</span> {pf}-{pc}</a></td>'
                   f'<td>{round(v["min"])}</td><td><b>{v["pts"]:.0f}</b></td><td>{v["reb"]:.0f}</td><td>{v["pd"]:.0f}</td><td>{v["eval"]:.0f}</td>'
                   f'{case_note(note_perf(m["comp"], v))}</tr>')   # 935
    # 775 : le prochain match de son équipe (l'affiche seulement), vers sa page
    suite = (eq or {}).get('venir') or []
    prochain = (f'<p>{tx(L, "Prochain match :", "Next match:")} <a href="{B}/match/{suite[0]["id"]}">{e(versus(suite[0], L))}</a> '
                f'<small>({e(quand_txt(suite[0]["date"], suite[0]["heure"], L))})</small></p>') if suite else ''
    l_eq = lien_equipe(E, j['equipe'][0], j['equipe'][1], L=L)
    rep, phrase = reperes(j['lignes'], L)                        # 791
    if fr:
        corps = f"""<h1>{e(j['nom'])} : statistiques {comp} {sa}</h1>
<p class="sub">{l_eq} · {e(comp)} · saison {sa}</p>
<div class="panel"><h2>Moyennes réelles par match</h2>{kpi}{detail}</div>
{rep}{panneau_zones(NOUV_940.get('zt', {}).get(j['equipe'][0]), NOUV_940.get('jz', {}).get((j['equipe'][0], norm_id(j['pid']))), L)}<div class="panel"><h2>Ses matchs</h2><table><tr><th>Match</th><th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th><th>Éval</th><th>Note</th></tr>{lignes}</table>{legende_note(j['equipe'][0], L)}</div>
<div class="panel">{prochain}<p>Avant chaque match de {e(nom_eq)} :</p>{bloc_appel()}</div>
<p>{l_eq} · <a href="{B}/joueurs">Tous les joueurs</a></p>"""
        titre = f"{j['nom']} : statistiques {comp} {sa}"
        desc = (f"{j['nom']} ({nom_eq}, {comp} {sa}) : {nb(moy['pts'])} points, {nb(moy['reb'])} rebonds et {nb(moy['pd'])} passes "
                f"décisives de moyenne en {pluriel(moy['n'], 'match')}. " + (phrase + ' ' if phrase else '') + "Ses statistiques match par match.")
    else:
        corps = f"""<h1>{e(j['nom'])}: {comp} {sa} stats</h1>
<p class="sub">{l_eq} · {e(comp)} · {sa} season</p>
<div class="panel"><h2>Real averages per match</h2>{kpi}{detail}</div>
{rep}{panneau_zones(NOUV_940.get('zt', {}).get(j['equipe'][0]), NOUV_940.get('jz', {}).get((j['equipe'][0], norm_id(j['pid']))), L)}<div class="panel"><h2>His matches</h2><table><tr><th>Match</th><th>Min</th><th>Pts</th><th>Reb</th><th>Ast</th><th>PIR</th><th>Score</th></tr>{lignes}</table>{legende_note(j['equipe'][0], L)}</div>
<div class="panel">{prochain}<p>Before each {e(nom_eq)} match:</p>{bloc_appel(L=L)}</div>
<p>{l_eq} · <a href="{B}/joueurs">All players</a></p>"""
        titre = f"{j['nom']}: {comp} {sa} stats"
        desc = (f"{j['nom']} ({nom_eq}, {comp} {sa}): {N(moy['pts'])} points, {N(moy['reb'])} rebounds and {N(moy['pd'])} assists "
                f"on average in {compte(moy['n'], 'match', 'matches')}. " + (phrase + ' ' if phrase else '') + "His stats match by match.")
    if len(titre) + len(nom_eq) + 3 <= 65:                        # le club dans le titre s'il tient sans être coupé par Google
        titre += f" ({nom_eq})"
    ld = [{'@context': 'https://schema.org', '@type': 'Person', 'name': j['nom'], 'url': f"{SITE}{B}/joueur/{j['slug']}",
           'jobTitle': tx(L, 'Joueur de basket', 'Basketball player'), 'memberOf': {'@type': 'SportsTeam', 'name': nom_eq,
                                                                                    **({'url': f"{SITE}{B}/equipe/{eq['slug']}"} if eq else {})}}]
    return page(titre, desc, f"{BASE}/joueur/{j['slug']}", corps, ld, og='profile', L=L,
                fil=([(nom_eq, f"{B}/equipe/{eq['slug']}")] if eq else [(tx(L, 'Joueurs', 'Players'), f'{B}/joueurs')])
                + [(j['nom'], f"{B}/joueur/{j['slug']}")])


def classements(E, comp, L='fr'):
    """Les classements d'une compétition, groupe par groupe (un tableau par groupe), chaque équipe vers sa page."""
    nom, out = COMPS[comp][0], ''
    groupes = {}
    for x in E.values():
        if x['comp'] == comp:
            groupes.setdefault(x.get('cle_groupe') or ('', ''), []).append(x)
    for g in sorted(groupes):
        Lg = sorted(groupes[g], key=lambda x: (x.get('rang') or 99, x['nom']))
        titre = nom + (' · ' + groupe_de(Lg[0], L) if Lg[0].get('rang') else '')
        lignes = ''.join(f'<tr><td class="n">{(str(x["rang"]) + ". ") if x.get("rang") else ""}<a href="{base(L)}/equipe/{x["slug"]}">{e(x["nom"])}</a></td>'
                         f'<td>{x["v"]}</td><td>{x["d"]}</td><td>{nb(x["pour"] / (x["v"] + x["d"]), 1, L)}</td><td>{nb(x["contre"] / (x["v"] + x["d"]), 1, L)}</td></tr>' for x in Lg)
        tete = ('<th>Équipe</th><th>V</th><th>D</th><th>Pts marqués</th><th>Pts encaissés</th>' if L == 'fr'
                else '<th>Team</th><th>W</th><th>L</th><th>Pts scored</th><th>Pts conceded</th>')
        out += f'<div class="panel"><h2>{e(titre)}</h2><table><tr>{tete}</tr>{lignes}</table></div>'
    return out


def ligne_venir(m, avec_comp=True, L='fr'):
    """Un match à venir dans une liste : l'affiche, la date et l'heure — rien d'autre."""
    quand = e(quand_txt(m["date"], m["heure"], L))
    return (f'<li><a href="{base(L)}/match/{m["id"]}">{e(versus(m, L))}{tx(L, " : pronostic", ": prediction")}</a> '
            f'<small>({(COMPS[m["comp"]][0] + " · ") if avec_comp else ""}{quand})</small></li>')


def ligne_joue(m, L='fr'):
    return (f'<li><a href="{base(L)}/match/{m["id"]}">{e(m["nom_dom"])} {m["pd"]}-{m["pe"]} {e(m["nom_ext"])}</a> '
            f'<small>({e(jour_txt(m["date"], L))})</small></li>')


def index_equipes(E, saison, L='fr'):
    B, sa = base(L), saison_fr(saison)
    if L == 'fr':
        corps = f'<h1>Basket : équipes et classements d\'EuroLeague et d\'EuroCup {sa}</h1><p class="sub">Saison {sa} · classements et bilans</p>'
        titre = f"Basket : équipes et classements EuroLeague et EuroCup {sa}"
        desc = f"Les équipes d'EuroLeague et d'EuroCup {sa} : classement, bilan, points marqués et encaissés, joueurs."
    else:
        corps = f'<h1>Basketball: EuroLeague and EuroCup {sa} teams and standings</h1><p class="sub">{sa} season · standings and records</p>'
        titre = f"Basketball: EuroLeague and EuroCup {sa} teams and standings"
        desc = f"The EuroLeague and EuroCup {sa} teams: standings, record, points scored and conceded, players."
    for comp in COMPS:
        corps += classements(E, comp, L)
    corps += f'<div class="panel">{bloc_appel(L=L)}</div>'
    return page(titre, desc, f'{BASE}/equipes', corps, og='website', L=L, fil=[(tx(L, 'Équipes', 'Teams'), f'{B}/equipes')])


def page_competition(comp, joues, venir, E, saison, auj, L='fr'):
    """775 : la page d'une compétition (/basket/euroleague, /basket/eurocup) — les matchs à venir (l'affiche seulement),
    le classement, les derniers résultats. Aucun %, aucun favori."""
    B = base(L)
    nom, sl = COMPS[comp]
    sa = saison_fr(saison)
    V = [m for m in venir if m['comp'] == comp]
    R = [m for m in joues if m['comp'] == comp][::-1]
    if L == 'fr':
        corps = (f'<h1>Pronostics {nom} {sa} : matchs, classement et résultats</h1><p class="sub">Basket · saison {sa}</p>'
                 f'<div class="panel"><p>Avant chaque match d\'{nom}, l\'algorithme de Game Set Algo publie son pronostic : le % de victoire '
                 f'de chaque équipe, le score attendu et les statistiques attendues de chaque joueur. Après le match, la page garde le '
                 f'résultat et dit si l\'algo a vu juste.</p>{bloc_appel()}</div>')
    else:
        corps = (f'<h1>{nom} predictions {sa}: matches, standings and results</h1><p class="sub">Basketball · {sa} season</p>'
                 f'<div class="panel"><p>Before each {nom} match, the Game Set Algo algorithm publishes its prediction: each team\'s win %, '
                 f'the expected score and each player\'s expected stats. After the match, the page keeps the result and says whether '
                 f'the algo was right.</p>{bloc_appel(L=L)}</div>')
    if V:
        du_jour = [m for m in V if m['date'] == auj]
        if du_jour:
            corps += (f'<div class="panel"><h2>{tx(L, "Aujourd&#x27;hui en " + nom, "Today in the " + nom)}</h2><ul class="l">'
                      + ''.join(ligne_venir(m, False, L) for m in du_jour) + '</ul></div>')
        suite = [m for m in V if m['date'] != auj]
        if suite:
            corps += (f'<div class="panel"><h2>{tx(L, "Matchs à venir", "Upcoming matches")}</h2><ul class="l">'
                      + ''.join(ligne_venir(m, False, L) for m in suite) + '</ul></div>')
    corps += bloc_saison_competition(comp, E, L) + classements(E, comp, L)   # 872
    if R:
        corps += (f'<div class="panel"><h2>{tx(L, "Derniers résultats", "Latest results")}</h2><ul class="l">' + ''.join(ligne_joue(m, L) for m in R[:12])
                  + f'</ul><p><a href="{B}/matchs">{tx(L, "Tous les matchs et résultats", "All matches and results")}</a></p></div>')
    autre = next(c for c in COMPS if c != comp)
    if L == 'fr':
        corps += (f'<p><a href="{B}/{COMPS[autre][1]}">Pronostics {COMPS[autre][0]}</a> · <a href="{B}/equipes">Équipes</a> · '
                  f'<a href="{B}/joueurs">Joueurs</a></p>')
        titre = f"Pronostics {nom} {sa} : matchs, classement et résultats · basket"
        desc = (f"Pronostics {nom} {sa} par algorithme : les matchs à venir, le classement et les résultats. Le pronostic de l'algo "
                f"est publié avant chaque match, puis comparé au résultat.")
    else:
        corps += (f'<p><a href="{B}/{COMPS[autre][1]}">{COMPS[autre][0]} predictions</a> · <a href="{B}/equipes">Teams</a> · '
                  f'<a href="{B}/joueurs">Players</a></p>')
        titre = f"{nom} predictions {sa}: matches, standings and results · basketball"
        desc = (f"{nom} {sa} predictions by algorithm: upcoming matches, standings and results. The algo's prediction "
                f"is published before each match, then compared with the result.")
    ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/{sl}',
           'inLanguage': L, 'about': {'@type': 'SportsOrganization', 'name': nom, 'sport': 'Basketball'}}]
    corps += ('<p>' + (f'<a href="{B}/curiosites">{tx(L, "Records et curiosités", "Records and curiosities")}</a> · ' if PROFIL.get('curio') else '')
              + f'<a href="{B}/bilan-tranches">{tx(L, "L&#x27;algo tient-il ses % ?", "Does the algo keep its %?")}</a></p>')   # 889
    return page(titre, desc, f'{BASE}/{sl}', corps, ld, og='website', L=L, fil=[(nom, f'{B}/{sl}')])


# ------------------------------------------------------------------------------------------------- 872 : saison
# 872 (11/12/2026, Lucas : « il faut qu'on se différencie … dès que quelqu'un recherche quelque chose, il tombe sur
# notre site ») : trois pages par compétition, en français et en anglais, lues dans la version libre (basket_libre.json,
# clés 'projection', 'force' et equipes[…]['av'] posées par basket/projection.py) :
#   /basket/<comp>/projection        la projection de fin de saison (chances de chaque zone, de chaque place) ;
#   /basket/<comp>/classement-algo   le classement de l'algo (force sur terrain neutre, attaque et défense attendues) ;
#   /basket/<comp>/stats-avancees    les statistiques avancées réelles (rythme, efficacités, quatre facteurs).
# Une projection de classement, jamais le % d'un match à venir ; aucun conseil. Sans ces clés : pas de page.
PAGES_SAISON = ('projection', 'classement-algo', 'stats-avancees')
SAISON_872 = {'projection': {}, 'force': {}, 'av': {}}


def poser_saison(libre):
    """Range les données 872 de la version libre (ou les vide)."""
    libre = libre or {}
    NOUV_940.clear()                                              # 940 : équipe type, défense par poste, zones de tir
    NOUV_940.update(et=libre.get('equipe_type') or {}, dp=libre.get('defense_postes') or {}, zt=libre.get('zones_tir') or {},
                    jz={(k.split(':', 1)[0], norm_id(k)): v['zt'] for k, v in (libre.get('joueurs') or {}).items() if isinstance(v, dict) and v.get('zt')})
    SAISON_872['projection'] = libre.get('projection') or {}
    SAISON_872['force'] = libre.get('force') or {}
    SAISON_872['av'] = {k: v['av'] for k, v in (libre.get('equipes') or {}).items() if isinstance(v, dict) and v.get('av')}


NOUV_940 = {}


def pc(v, L='fr'):
    """Un % lisible : « 87 % », « <1 % », « >99 % », « 0 % », « 100 % » (en anglais sans espace)."""
    s = ' %' if L == 'fr' else '%'
    if v is None:
        return '–'
    if v <= 0:
        return '0' + s
    if v >= 100:
        return '100' + s
    if v < 1:
        return '&lt;1' + s
    if v > 99:
        return '&gt;99' + s
    return f'{round(v)}' + s


def case_chaleur(v, L='fr'):
    """Une case du tableau des places : fond plus vif quand la chance est grande."""
    a = 0 if not v else min(0.85, 0.08 + v / 100 * 1.4)
    return f'<td style="background:rgba(62,224,138,{a:.2f})">{pc(v, L) if v and v >= 0.5 else ""}</td>'


def liens_saison(comp, L='fr', sauf=None):
    B = base(L)
    sl = COMPS[comp][1]
    noms = {'projection': tx(L, 'Projection de fin de saison', 'Season projection'),
            'classement-algo': tx(L, "Classement de l'algo", 'Algo power rankings'),
            'stats-avancees': tx(L, 'Statistiques avancées', 'Advanced stats')}
    nouv = ([f'<a href="{B}/{sl}/equipe-type">{tx(L, "Équipe type de la semaine", "Team of the week")}</a>'] if ((NOUV_940.get('et') or {}).get(comp) or {}).get('cinq') else []) \
        + ([f'<a href="{B}/{sl}/defense-par-poste">{tx(L, "Défense par poste", "Defence by position")}</a>'] if ((NOUV_940.get('dp') or {}).get(comp) or {}).get('n_equipes', 0) >= 4 else [])   # 940
    return ' · '.join([f'<a href="{B}/{sl}/{p}">{noms[p]}</a>' for p in PAGES_SAISON if p != sauf]
                      + [f'<a href="{B}/{sl}/meilleurs-joueurs">{tx(L, "Meilleurs joueurs", "Stat leaders")}</a>'] + nouv)   # 874


def page_projection(comp, E, saison, auj, L='fr'):
    """872 : /basket/<comp>/projection."""
    G = SAISON_872['projection'].get(comp) or []
    if not G:
        return None
    B = base(L)
    nom, sl = COMPS[comp]
    sa = saison_fr(saison)
    z1 = G[0]['zones_fr' if L == 'fr' else 'zones_en']
    corps = ''
    for g in G:
        zones = g['zones_fr' if L == 'fr' else 'zones_en']
        T = sorted(g['equipes'].items(), key=lambda kv: (kv[1]['rang_moy'], -kv[1]['v_att']))
        n = len(T)
        tete = ''.join(f'<th>{e(z.split(" de ")[0])}</th>' for z in zones[:-1])
        lignes = ''.join(
            f'<tr><td class="n">{lien_equipe(E, comp, c, L=L)}</td><td>{x["v"]}–{x["d"]}</td><td><b>{nb(x["v_att"], 1, L)}</b><br>'
            f'<small>{x["v_bas"]}–{x["v_haut"]}</small></td>' + ''.join(f'<td>{pc(v, L)}</td>' for v in x['zones'][:-1])
            + f'<td>{pc(x["premier"], L)}</td></tr>' for c, x in T)
        titre_g = '' if len(G) == 1 else f'<h2>{tx(L, "Groupe", "Group")} {e(g["groupe"])}</h2>'
        if L == 'fr':
            tableau = (f'<table class="cp"><tr><th>Équipe</th><th>Bilan</th><th>V. att.</th>{tete}<th>1er</th></tr>{lignes}</table>'
                       f'<p><small>{g["n_restants"]} matchs restants dans {"ce groupe" if len(G) > 1 else "la saison régulière"}. '
                       f'<b>V. att.</b> : victoires attendues en fin de saison ; dessous, 8 saisons simulées sur 10 finissent dans cette fourchette.</small></p>')
        else:
            tableau = (f'<table class="cp"><tr><th>Team</th><th>Record</th><th>Proj. W</th>{tete}<th>1st</th></tr>{lignes}</table>'
                       f'<p><small>{g["n_restants"]} matches left in {"this group" if len(G) > 1 else "the regular season"}. '
                       f'<b>Proj. W</b>: projected wins at season end; below, 8 simulated seasons out of 10 end within this range.</small></p>')
        chaleur = ''.join(f'<tr><td class="n">{lien_equipe(E, comp, c, L=L)}</td>' + ''.join(case_chaleur(v, L) for v in x['places']) + '</tr>'
                          for c, x in T)
        corps += (f'<div class="panel">{titre_g}{tableau}</div><div class="panel"><h2>{tx(L, "Chances de finir à chaque place", "Chances of finishing in each position")}'
                  f'{"" if len(G) == 1 else " · " + tx(L, "groupe ", "group ") + e(g["groupe"])}</h2><table class="cp hm"><tr><th>{tx(L, "Équipe", "Team")}</th>'
                  + ''.join(f'<th>{i}</th>' for i in range(1, n + 1)) + f'</tr>{chaleur}</table></div>')
    if L == 'fr':
        intro = (f'<h1>Projection {nom} {sa} : les chances de chaque équipe ({e(z1[0].lower())}{", " + e(z1[1].lower()) if len(z1) > 2 else ""})</h1>'
                 f'<p class="sub">Basket · saison {sa} · calculée le {jour_txt(auj, L)}</p>'
                 + f'<div class="panel"><p>L\'algorithme de Game Set Algo joue <b>20 000 fois la fin de la saison régulière</b> : chaque match '
                 f'restant est tiré au sort avec le % de victoire de l\'algo (le même que ses pronostics), puis le classement est établi '
                 f'(victoires, puis confrontations directes, puis écart de points). Le tableau donne, pour chaque équipe, les victoires '
                 f'attendues et la part des saisons simulées où elle finit dans chaque zone.</p><p><small>Une projection, pas une certitude : '
                 f'elle change après chaque journée. Aucun conseil.</small></p><p>{liens_saison(comp, L, "projection")}</p></div>')
        titre = f"Projection {nom} {sa} : chances de {z1[0].lower()} et de {z1[1].lower() if len(z1) > 2 else 'qualification'} de chaque équipe"
        desc = (f"Projection de fin de saison {nom} {sa} par algorithme : victoires attendues, chances de "
                f"{z1[0].lower()}{', de ' + z1[1].lower() if len(z1) > 2 else ''} et de finir à chaque place, recalculées chaque jour.")
    else:
        intro = (f'<h1>{nom} {sa} projections: each team\'s chances ({e(z1[0].lower())}{", " + e(z1[1].lower()) if len(z1) > 2 else ""})</h1>'
                 f'<p class="sub">Basketball · {sa} season · calculated on {jour_txt(auj, L)}</p>'
                 f'<div class="panel"><p>The Game Set Algo algorithm plays the rest of the regular season <b>20,000 times</b>: each remaining '
                 f'match is drawn with the algo\'s win % (the same as its predictions), then the standings are built (wins, then head-to-head, '
                 f'then points difference). The table gives each team\'s projected wins and the share of simulated seasons in which it finishes '
                 f'in each zone.</p><p><small>A projection, not a certainty: it changes after every round. No advice.</small></p>'
                 f'<p>{liens_saison(comp, L, "projection")}</p></div>')
        titre = f"{nom} {sa} projections: each team's {z1[0].lower()} and {z1[1].lower() if len(z1) > 2 else 'qualification'} chances"
        desc = (f"{nom} {sa} end-of-season projections by algorithm: projected wins, chances of reaching the "
                f"{z1[0].lower()}{', the ' + z1[1].lower() if len(z1) > 2 else ''} and of finishing in each position, updated daily.")
    corps = intro + corps + f'<p><a href="{B}/{sl}">{tx(L, "Pronostics " + nom, nom + " predictions")}</a> · <a href="{B}/equipes">{tx(L, "Équipes", "Teams")}</a></p>'
    chemin = f'{BASE}/{sl}/projection'
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/{sl}/projection',
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': nom, 'sport': 'Basketball'}}]
    return page(titre, desc, chemin, corps, ld, og='website', L=L,
                fil=[(nom, f'{B}/{sl}'), (tx(L, 'Projection', 'Projections'), f'{B}/{sl}/projection')])


def page_classement_algo_basket(comp, E, saison, auj, L='fr'):
    """872 : /basket/<comp>/classement-algo."""
    F = {k.split(':', 1)[1]: v for k, v in SAISON_872['force'].items() if k.startswith(comp + ':') and (comp, k.split(':', 1)[1]) in E}
    if len(F) < 3:
        return None
    B = base(L)
    nom, sl = COMPS[comp]
    sa = saison_fr(saison)
    AV = SAISON_872['av']
    rangs = {c: r for r, c in enumerate(sorted(F, key=lambda c: F[c]['rang']), 1)}
    lignes = ''
    for c in sorted(F, key=lambda c: rangs[c]):
        f, x, a = F[c], E[(comp, c)], AV.get(f'{comp}:{c}') or {}
        tnd = a.get('tendance')
        fl = '' if tnd is None else (f'<span class="ok">▲{round(tnd)}</span>' if tnd >= 3 else f'<span class="ko">▼{round(-tnd)}</span>' if tnd <= -3 else '=')
        lignes += (f'<tr><td>{rangs[c]}</td><td class="n">{lien_equipe(E, comp, c, L=L)}</td><td><b>{pc(f["force"], L)}</b></td>'
                   f'<td>{nb(f["att"], 1, L)}</td><td>{nb(f["def"], 1, L)}</td><td>{x.get("rang") or "–"} <small>{x["v"]}–{x["d"]}</small></td>'
                   f'<td>{fl}</td></tr>')
    if L == 'fr':
        tableau = (f'<table class="cp"><tr><th>#</th><th style="text-align:left">Équipe</th><th>Force</th><th>Att.</th><th>Déf.</th><th>Clas.</th><th>Forme</th></tr>{lignes}</table>'
                   '<p><small><b>Force</b> : % moyen de victoire de l\'équipe contre chacune des autres, sur terrain neutre, selon l\'algo. '
                   '<b>Att. / Déf.</b> : points marqués / encaissés attendus pour 100 possessions contre une équipe moyenne. '
                   '<b>Clas.</b> : place au classement officiel, et le bilan. <b>Forme</b> : écart de points pour 100 possessions des 5 derniers '
                   'matchs comparé à celui de la saison (▲ / ▼ au-delà de 3 points).</small></p>')
        corps = (f'<h1>Classement {nom} de l\'algorithme {sa} : la vraie force de chaque équipe</h1>'
                 f'<p class="sub">Basket · saison {sa} · calculé le {jour_txt(auj, L)}</p>'
                 f'<div class="panel"><p>Le classement officiel compte les victoires ; celui de l\'algo mesure le <b>niveau de jeu</b>, '
                 f'possession par possession, en tenant compte des adversaires et du terrain. Une équipe peut être 3e au classement et 8e '
                 f'pour l\'algo : ses victoires ont peut-être été serrées, ou obtenues contre des équipes faibles.</p><p>{liens_saison(comp, L, "classement-algo")}</p></div>'
                 f'<div class="panel">{tableau}</div>')
        titre = f"Classement {nom} {sa} de l'algorithme : la force de chaque équipe (power ranking)"
        desc = (f"Power ranking {nom} {sa} : le classement de l'algorithme de Game Set Algo, force de chaque équipe sur terrain neutre, "
                f"attaque et défense pour 100 possessions, forme récente. Mis à jour chaque jour.")
    else:
        tableau = (f'<table class="cp"><tr><th>#</th><th style="text-align:left">Team</th><th>Strength</th><th>Off.</th><th>Def.</th><th>Stand.</th><th>Form</th></tr>{lignes}</table>'
                   '<p><small><b>Strength</b>: the team\'s average win % against each of the others, on a neutral court, according to the algo. '
                   '<b>Off. / Def.</b>: expected points scored / conceded per 100 possessions against an average team. '
                   '<b>Stand.</b>: position in the official standings, and the record. <b>Form</b>: net rating of the last 5 matches '
                   'compared with the season (▲ / ▼ beyond 3 points).</small></p>')
        corps = (f'<h1>{nom} {sa} power rankings by algorithm: each team\'s real strength</h1>'
                 f'<p class="sub">Basketball · {sa} season · calculated on {jour_txt(auj, L)}</p>'
                 f'<div class="panel"><p>The official standings count wins; the algo\'s ranking measures the <b>level of play</b>, possession '
                 f'by possession, taking opponents and home court into account. A team can be 3rd in the standings and 8th for the algo: '
                 f'its wins may have been close, or against weak teams.</p><p>{liens_saison(comp, L, "classement-algo")}</p></div>'
                 f'<div class="panel">{tableau}</div>')
        titre = f"{nom} {sa} power rankings by algorithm: each team's strength"
        desc = (f"{nom} {sa} power rankings: the Game Set Algo algorithm's ranking, each team's strength on a neutral court, offence and "
                f"defence per 100 possessions, recent form. Updated daily.")
    corps += f'<p><a href="{B}/{sl}">{tx(L, "Pronostics " + nom, nom + " predictions")}</a> · <a href="{B}/equipes">{tx(L, "Équipes", "Teams")}</a></p>'
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/{sl}/classement-algo',
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': nom, 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/{sl}/classement-algo', corps, ld, og='website', L=L,
                fil=[(nom, f'{B}/{sl}'), (tx(L, "Classement de l'algo", 'Power rankings'), f'{B}/{sl}/classement-algo')])


COLONNES_AV = (('rythme', 'Rythme', 'Pace'), ('off', 'Attaque', 'Off. rtg'), ('def', 'Défense', 'Def. rtg'), ('net', 'Écart', 'Net rtg'))
FACTEURS = (('efg', 'eFG%'), ('tov', 'Pertes', 'TOV%'), ('orb', 'Reb. off.', 'ORB%'), ('ftr', 'LF / tir', 'FT rate'))


def val_rang(a, k, L, gras=False):
    v = nb(a[k], 1, L)
    return f'<td>{"<b>" + v + "</b>" if gras else v} <small>{a.get("rangs", {}).get(k, "")}</small></td>'


def page_stats_avancees(comp, E, saison, auj, L='fr'):
    """872 : /basket/<comp>/stats-avancees."""
    AV = {k.split(':', 1)[1]: v for k, v in SAISON_872['av'].items() if k.startswith(comp + ':') and (comp, k.split(':', 1)[1]) in E}
    if len(AV) < 3:
        return None
    B = base(L)
    nom, sl = COMPS[comp]
    sa = saison_fr(saison)
    ordre = sorted(AV, key=lambda c: -AV[c]['net'])
    t1 = ''.join(f'<tr><td class="n">{lien_equipe(E, comp, c, L=L)}</td><td>{AV[c]["n"]}</td>' + ''.join(val_rang(AV[c], k, L, k == 'net') for k, *_ in COLONNES_AV) + '</tr>' for c in ordre)
    noms_f = [f[1] if len(f) == 2 else tx(L, f[1], f[2]) for f in FACTEURS]
    t2 = ''.join(f'<tr><td class="n">{lien_equipe(E, comp, c, L=L)}</td>' + ''.join(val_rang(AV[c], f[0], L) for f in FACTEURS) + '</tr>' for c in ordre)
    t3 = ''.join(f'<tr><td class="n">{lien_equipe(E, comp, c, L=L)}</td>' + ''.join(val_rang(AV[c], f[0] + '_c', L) for f in FACTEURS) + '</tr>' for c in ordre)
    th = ''.join(f'<th>{x}</th>' for x in noms_f)
    if L == 'fr':
        corps = (f'<h1>Statistiques avancées {nom} {sa} : rythme, efficacité offensive et défensive, quatre facteurs</h1>'
                 f'<p class="sub">Basket · saison {sa} · feuilles de match officielles · calculées le {jour_txt(auj, L)}</p>'
                 f'<div class="panel"><p>Les points par match dépendent du rythme : une équipe qui joue vite marque plus sans être meilleure. '
                 f'Ces statistiques ramènent tout à <b>100 possessions</b>. Le petit nombre à côté de chaque valeur est le rang dans la compétition.</p>'
                 f'<p>{liens_saison(comp, L, "stats-avancees")}</p></div>'
                 f'<div class="panel"><h2>Efficacité</h2><table class="cp"><tr><th>Équipe</th><th>Matchs</th>'
                 + ''.join(f'<th>{c[1]}</th>' for c in COLONNES_AV) + f'</tr>{t1}</table>'
                 '<p><small><b>Rythme</b> : possessions par 40 minutes. <b>Attaque / Défense</b> : points marqués / encaissés pour 100 possessions. '
                 '<b>Écart</b> : la différence.</small></p></div>'
                 f'<div class="panel"><h2>Les quatre facteurs en attaque</h2><table class="cp"><tr><th>Équipe</th>{th}</tr>{t2}</table>'
                 '<p><small><b>eFG%</b> : réussite au tir, un tir à 3 points comptant pour 1,5. <b>Pertes</b> : pertes de balle pour 100 possessions. '
                 '<b>Reb. off.</b> : part des rebonds offensifs pris. <b>LF / tir</b> : lancers francs réussis pour 100 tirs tentés.</small></p></div>'
                 f'<div class="panel"><h2>Les quatre facteurs en défense (adversaires)</h2><table class="cp"><tr><th>Équipe</th>{th}</tr>{t3}</table>'
                 '<p><small>Les mêmes valeurs pour les adversaires : plus elles sont basses, meilleure est la défense (sauf les pertes provoquées).</small></p></div>')
        titre = f"Statistiques avancées {nom} {sa} : rythme, efficacité offensive et défensive, quatre facteurs"
        desc = (f"Statistiques avancées des équipes de {nom} {sa} : possessions, points pour 100 possessions en attaque et en défense, "
                f"eFG%, pertes, rebonds offensifs, lancers francs. Mises à jour après chaque match.")
    else:
        corps = (f'<h1>{nom} {sa} advanced stats: pace, offensive and defensive rating, four factors</h1>'
                 f'<p class="sub">Basketball · {sa} season · official box scores · calculated on {jour_txt(auj, L)}</p>'
                 f'<div class="panel"><p>Points per game depend on pace: a fast team scores more without being better. These stats bring '
                 f'everything back to <b>100 possessions</b>. The small number next to each figure is the rank in the competition.</p>'
                 f'<p>{liens_saison(comp, L, "stats-avancees")}</p></div>'
                 f'<div class="panel"><h2>Efficiency</h2><table class="cp"><tr><th>Team</th><th>Matches</th>'
                 + ''.join(f'<th>{c[2]}</th>' for c in COLONNES_AV) + f'</tr>{t1}</table>'
                 '<p><small><b>Pace</b>: possessions per 40 minutes. <b>Off. / Def. rtg</b>: points scored / conceded per 100 possessions. '
                 '<b>Net rtg</b>: the difference.</small></p></div>'
                 f'<div class="panel"><h2>Four factors on offence</h2><table class="cp"><tr><th>Team</th>{th}</tr>{t2}</table>'
                 '<p><small><b>eFG%</b>: shooting with a three counting as 1.5. <b>TOV%</b>: turnovers per 100 possessions. '
                 '<b>ORB%</b>: share of offensive rebounds grabbed. <b>FT rate</b>: free throws made per 100 field-goal attempts.</small></p></div>'
                 f'<div class="panel"><h2>Four factors on defence (opponents)</h2><table class="cp"><tr><th>Team</th>{th}</tr>{t3}</table>'
                 '<p><small>The same figures for opponents: the lower, the better the defence (except turnovers forced).</small></p></div>')
        titre = f"{nom} {sa} advanced stats: pace, offensive and defensive rating, four factors"
        desc = (f"{nom} {sa} team advanced stats: possessions, points per 100 possessions on offence and defence, eFG%, turnovers, "
                f"offensive rebounds, free throws. Updated after every match.")
    corps += f'<p><a href="{B}/{sl}">{tx(L, "Pronostics " + nom, nom + " predictions")}</a> · <a href="{B}/equipes">{tx(L, "Équipes", "Teams")}</a></p>'
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': f'{SITE}{B}/{sl}/stats-avancees',
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': nom, 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/{sl}/stats-avancees', corps, ld, og='website', L=L,
                fil=[(nom, f'{B}/{sl}'), (tx(L, 'Statistiques avancées', 'Advanced stats'), f'{B}/{sl}/stats-avancees')])


def bloc_saison_equipe(x, L='fr'):
    """872 : sur la page d'une équipe, sa projection, sa place dans le classement de l'algo et ses stats avancées."""
    comp, code = x['comp'], x['code']
    pr = None
    for g in SAISON_872['projection'].get(comp) or []:
        if code in g['equipes']:
            pr = (g, g['equipes'][code])
    f = SAISON_872['force'].get(f'{comp}:{code}')
    a = SAISON_872['av'].get(f'{comp}:{code}')
    if not (pr or f or a):
        return ''
    k = ''
    if pr:
        g, p = pr
        zones = g['zones_fr' if L == 'fr' else 'zones_en']
        k += f'<div><b>{nb(p["v_att"], 1, L)}</b><span>{tx(L, "victoires attendues en fin de saison", "projected wins at season end")}</span></div>'
        for z, v in list(zip(zones, p['zones']))[:-1]:
            k += f'<div><b>{pc(v, L)}</b><span>{e(z)}</span></div>'
    if f:
        k += f'<div><b>{rang_txt(f["rang"], L)}</b><span>{tx(L, "classement de l&#x27;algo", "algo power ranking")} ({pc(f["force"], L)})</span></div>'
    if a:
        k += (f'<div><b>{nb(a["off"], 1, L)}</b><span>{tx(L, "attaque, pts / 100 poss.", "off. rating")} ({rang_txt(a["rangs"]["off"], L)})</span></div>'
              f'<div><b>{nb(a["def"], 1, L)}</b><span>{tx(L, "défense, pts / 100 poss.", "def. rating")} ({rang_txt(a["rangs"]["def"], L)})</span></div>'
              f'<div><b>{nb(a["rythme"], 1, L)}</b><span>{tx(L, "rythme (possessions / 40 min)", "pace (possessions / 40 min)")}</span></div>')
    return (f'<div class="panel"><h2>{tx(L, "Projection et statistiques avancées", "Projection and advanced stats")}</h2><div class="kpi">{k}</div>'
            f'<p>{liens_saison(comp, L)}</p></div>')


def bloc_saison_competition(comp, E, L='fr'):
    """872 : sur la page d'une compétition, les trois équipes en tête de la projection et les liens."""
    G = SAISON_872['projection'].get(comp) or []
    if not (G or SAISON_872['force'] or SAISON_872['av']):
        return ''
    tete = ''
    if len(G) == 1:
        g = G[0]
        zones = g['zones_fr' if L == 'fr' else 'zones_en']
        T = sorted(g['equipes'].items(), key=lambda kv: kv[1]['rang_moy'])[:3]
        tete = '<ul class="l">' + ''.join(f'<li>{lien_equipe(E, comp, c, L=L)} : {nb(p["v_att"], 1, L)} {tx(L, "victoires attendues", "projected wins")}, '
                                         f'{e(zones[0].lower())} {pc(p["zones"][0], L)}</li>'.replace(' : ', ': ' if L != 'fr' else ' : ') for c, p in T) + '</ul>'
    return (f'<div class="panel"><h2>{tx(L, "La saison vue par l&#x27;algo", "The season according to the algo")}</h2>{tete}'
            f'<p>{liens_saison(comp, L)}</p></div>')


# ------------------------------------------------------------------------------------------------- 874 : meilleurs
# 874 (11/12/2026, Lucas : « fais 1-2-3-4 ») : les meilleurs joueurs de la saison, statistique par statistique (une page
# Google par statistique et par compétition : « meilleur marqueur EuroLeague »…), moyennes RÉELLES par match ; un joueur
# compte s'il a joué au moins la moitié des matchs de son équipe (au moins 2). Et les « clés du match » : ce qui oppose
# les deux équipes d'après leurs statistiques avancées réelles de la saison (rangs dans la compétition). Rien de l'algo
# sur un match à venir : que des statistiques réelles.
MEILLEURS = (('marqueurs', 'pts', 'Meilleurs marqueurs', 'Top scorers', 'points par match', 'points per game', 'Pts'),
             ('rebondeurs', 'reb', 'Meilleurs rebondeurs', 'Top rebounders', 'rebonds par match', 'rebounds per game', 'Reb'),
             ('passeurs', 'pd', 'Meilleurs passeurs', 'Assist leaders', 'passes décisives par match', 'assists per game', 'Passes'),
             ('intercepteurs', 'int', 'Meilleurs intercepteurs', 'Steals leaders', 'interceptions par match', 'steals per game', 'Int'),
             ('contreurs', 'ctr', 'Meilleurs contreurs', 'Blocks leaders', 'contres par match', 'blocks per game', 'Ctr'),
             ('tireurs-a-3-points', 't3r', 'Meilleurs tireurs à 3 points', 'Three-point leaders', 'tirs à 3 points réussis par match',
              'three-pointers made per game', '3 pts'),
             ('evaluation', 'eval', 'Meilleures évaluations', 'PIR leaders', 'évaluation par match', 'PIR per game', 'Éval'))
TOP_MEILLEURS = 25


def meilleurs(J, garder, cle, n=TOP_MEILLEURS):
    """[(joueur, matchs, moyenne, minutes, % à 3 points)] des n meilleurs pour cle, parmi les joueurs j tels que
    garder(j) ; au moins la moitié des matchs de son équipe (au moins 2)."""
    matchs_eq = {}
    for j in J.values():
        for m, code, v in j['lignes']:
            matchs_eq.setdefault((m['comp'], code), set()).add(id(m))   # les matchs joués par chaque équipe
    L = []
    for j in J.values():
        if not garder(j):
            continue
        lig = [v for m, code, v in j['lignes'] if (m['comp'], code) == j['equipe'] and v.get('min', 0) > 0]
        n_ = len(lig)
        if n_ < max(2, len(matchs_eq.get(j['equipe'], ())) / 2):
            continue
        moy = sum(v.get(cle, 0) for v in lig) / n_
        t3 = sum(v.get('t3t', 0) for v in lig)
        L.append((j, n_, moy, sum(v['min'] for v in lig) / n_, 100 * sum(v.get('t3r', 0) for v in lig) / t3 if t3 else None))
    L.sort(key=lambda x: (-x[2], -x[1], x[0]['nom']))
    return L[:n]


def table_meilleurs(rows, cle, lien_j, lien_e, L='fr'):
    """Le tableau d'une statistique : rang, joueur, équipe, matchs, moyenne (aucun % : les pages du basket n'en montrent
    jamais hors des pages de saison)."""
    tete = (f'<tr><th>#</th><th style="text-align:left">{tx(L, "Joueur", "Player")}</th><th style="text-align:left">{tx(L, "Équipe", "Team")}</th>'
            f'<th>{tx(L, "Matchs", "Games")}</th><th>{tx(L, "Moy.", "Avg")}</th></tr>')
    corps = ''.join(f'<tr><td>{r}</td><td class="n">{lien_j(j)}</td><td class="n">{lien_e(j)}</td><td>{n}</td><td><b>{nb(v, 1, L)}</b></td>'
                    + '</tr>' for r, (j, n, v, mn, p3) in enumerate(rows, 1))
    return f'<table class="cp">{tete}{corps}</table>'


def page_meilleurs(comp, J, E, saison, auj, sl_stat, L='fr'):
    """874 : /basket/<comp>/meilleurs-<stat> (une statistique) ou /basket/<comp>/meilleurs-joueurs (sl_stat None : le
    résumé, les 5 premiers de chaque statistique)."""
    B = base(L)
    nom, sl = COMPS[comp]
    sa = saison_fr(saison)
    garder = lambda j: j.get('equipe', ('', ''))[0] == comp   # noqa: E731
    lj = lambda j: lien_joueur(J, j['pid'], L=L)   # noqa: E731
    le = lambda j: lien_equipe(E, comp, j['equipe'][1], L=L)   # noqa: E731
    autres = ' · '.join(f'<a href="{B}/{sl}/meilleurs-{x[0]}">{tx(L, x[2], x[3])}</a>' for x in MEILLEURS if x[0] != sl_stat)
    regle = tx(L, "Moyennes réelles par match, saison en cours ; au moins la moitié des matchs de son équipe joués.",
               "Real averages per game, current season; at least half of the team's games played.")
    if sl_stat is None:
        corps = ''
        for s_, cle, tf, te, uf, ue, court in MEILLEURS:
            rows = meilleurs(J, garder, cle, 5)
            if rows:
                corps += (f'<div class="panel"><h2>{tx(L, tf, te)}</h2>{table_meilleurs(rows, cle, lj, le, L)}'
                          f'<p><a href="{B}/{sl}/meilleurs-{s_}">{tx(L, "Le classement complet →", "Full ranking →")}</a></p></div>')
        if not corps:
            return None
        titre = tx(L, f"Meilleurs joueurs {nom} {sa} : marqueurs, rebondeurs, passeurs, évaluation",
                   f"{nom} {sa} stat leaders: top scorers, rebounders, assists, PIR")
        desc = tx(L, f"Les meilleurs joueurs de l'{nom} {sa} statistique par statistique : points, rebonds, passes, interceptions, contres, "
                     f"tirs à 3 points et évaluation par match. Mis à jour après chaque match.",
                  f"The best {nom} {sa} players stat by stat: points, rebounds, assists, steals, blocks, three-pointers and PIR per game. "
                  f"Updated after every match.")
        h1 = tx(L, f"Meilleurs joueurs {nom} {sa} : les leaders de chaque statistique", f"{nom} {sa} stat leaders")
        chemin = f'{BASE}/{sl}/meilleurs-joueurs'
        corps = f'<h1>{e(h1)}</h1><p class="sub">{e(regle)}</p>' + corps
        fil = [(nom, f'{B}/{sl}'), (tx(L, 'Meilleurs joueurs', 'Stat leaders'), f'{B}/{sl}/meilleurs-joueurs')]
    else:
        s_, cle, tf, te, uf, ue, court = next(x for x in MEILLEURS if x[0] == sl_stat)
        rows = meilleurs(J, garder, cle)
        if len(rows) < 3:
            return None
        t = tx(L, tf, te)
        un = tx(L, uf, ue)
        j1, n1, v1 = rows[0][0], rows[0][1], rows[0][2]
        h1 = tx(L, f"{tf} {nom} {sa} : le classement ({uf})", f"{nom} {sa} {te.lower()}: {ue} ranking")
        titre = tx(L, f"{tf} {nom} {sa} : classement des {uf}", f"{nom} {sa} {te.lower()}: {ue} leaders")
        desc = tx(L, f"{tf} de l'{nom} {sa} : {nom_joueur_txt(j1['nom'])} en tête avec {nb(v1, 1, L)} {uf} ({n1} matchs). "
                     f"Le classement complet, mis à jour après chaque match.",
                  f"{nom} {sa} {te.lower()}: {nom_joueur_txt(j1['nom'])} leads with {nb(v1, 1, L)} {ue} ({n1} games). "
                  f"The full ranking, updated after every match.")
        corps = (f'<h1>{e(h1)}</h1><p class="sub">{e(regle)} {tx(L, "Calculé le", "Calculated on")} {jour_txt(auj, L)}.</p>'
                 f'<div class="panel"><h2>{e(t)} · {e(un)}</h2>{table_meilleurs(rows, cle, lj, le, L)}</div>')
        chemin = f'{BASE}/{sl}/meilleurs-{s_}'
        fil = [(nom, f'{B}/{sl}'), (tx(L, 'Meilleurs joueurs', 'Stat leaders'), f'{B}/{sl}/meilleurs-joueurs'), (t, f'{B}/{sl}/meilleurs-{s_}')]
    corps += (f'<div class="panel"><p>{autres}</p><p><a href="{B}/{sl}/meilleurs-joueurs">{tx(L, "Tous les leaders", "All stat leaders")}</a> · '
              f'<a href="{B}/{sl}">{tx(L, "Pronostics " + nom, nom + " predictions")}</a> · <a href="{B}/joueurs">{tx(L, "Joueurs", "Players")}</a></p></div>')
    ld = [{'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'description': desc, 'url': SITE + pre(L) + chemin,
           'inLanguage': L, 'dateModified': auj.isoformat(), 'about': {'@type': 'SportsOrganization', 'name': nom, 'sport': 'Basketball'}}]
    return page(titre, desc, chemin, corps, ld, og='website', L=L, fil=fil)


def nom_joueur_txt(nom):
    """« DE COLO, NANDO » → « Nando De Colo » (le nom tel que les pages l'affichent)."""
    p = str(nom or '').split(',')
    return ' '.join(x.strip().title() for x in (p[1:] + p[:1])).strip() if len(p) > 1 else str(nom or '')


# ------------------------------------------------------------------------------------------------- 874 : clés du match
LIGNES_CLES = (('rythme', 'Rythme', 'Pace'), ('off', 'Attaque', 'Off. rtg'), ('def', 'Défense', 'Def. rtg'), ('net', 'Écart', 'Net rtg'),
               ('efg', 'eFG%', 'eFG%'), ('tov', 'Pertes', 'TOV%'), ('orb', 'Reb. off.', 'ORB%'), ('ftr', 'LF / tir', 'FT rate'),
               ('tov_c', 'Pertes provoquées', 'TOV forced'))


def phrases_cles(a, b, na, nb_, n, L='fr'):
    """874 : [phrase] — ce qui oppose deux équipes d'après leurs rangs (n équipes dans la compétition) ; les plus nettes
    d'abord, 4 au plus. Haut = dans les k premiers, bas = dans les k derniers (k = max(3, n // 6)) ; la netteté d'un
    rang du haut vaut k + 1 − rang, d'un rang du bas rang − (n − k) ; une phrase additionne ses deux rangs (la forme :
    la moitié de son écart). La même règle dans l'appli (algo/basket.html, phrasesCles874)."""
    k = max(3, n // 6)
    haut = lambda x, c: x['rangs'][c] <= k   # noqa: E731
    bas = lambda x, c: x['rangs'][c] > n - k   # noqa: E731
    fh = lambda x, c: k + 1 - x['rangs'][c]   # noqa: E731
    fb = lambda x, c: x['rangs'][c] - (n - k)   # noqa: E731
    R = lambda x, c: rang_txt(x['rangs'][c], L)   # noqa: E731
    Rf = lambda x, c: (f"{x['rangs'][c]}{'re' if x['rangs'][c] == 1 else 'e'}" if L == 'fr' else rang_txt(x['rangs'][c], L) + '-ranked')   # noqa: E731 — « la 1re attaque »
    out = []
    for x, y, nx, ny in ((a, b, na, nb_), (b, a, nb_, na)):
        if haut(x, 'off') and bas(y, 'def'):
            out.append((fh(x, 'off') + fb(y, 'def'), tx(L, f"{nx} a la {Rf(x, 'off')} attaque, {ny} la {Rf(y, 'def')} défense : avantage {nx} sur le papier.",
                                                      f"{nx} has the {Rf(x, 'off')} offence, {ny} the {Rf(y, 'def')} defence: edge {nx} on paper.")))
        elif haut(x, 'off') and haut(y, 'def'):
            out.append((fh(x, 'off') + fh(y, 'def'), tx(L, f"Le choc : la {Rf(x, 'off')} attaque ({nx}) contre la {Rf(y, 'def')} défense ({ny}).",
                                                      f"The clash: the {Rf(x, 'off')} offence ({nx}) against the {Rf(y, 'def')} defence ({ny}).")))
        if haut(x, 'orb') and bas(y, 'orb_c'):
            out.append((fh(x, 'orb') + fb(y, 'orb_c'), tx(L, f"{nx} prend beaucoup de rebonds offensifs ({R(x, 'orb')}) et {ny} en laisse beaucoup : les secondes chances compteront.",
                                                        f"{nx} grabs a lot of offensive rebounds ({R(x, 'orb')}) and {ny} allows many: second chances will matter.")))
        if haut(x, 'tov_c') and bas(y, 'tov'):
            out.append((fh(x, 'tov_c') + fb(y, 'tov'), tx(L, f"{nx} provoque beaucoup de pertes de balle ({R(x, 'tov_c')}) ; {ny} en commet beaucoup ({R(y, 'tov')}).",
                                                        f"{nx} forces a lot of turnovers ({R(x, 'tov_c')}); {ny} commits many ({R(y, 'tov')}).")))
        if haut(x, 'efg') and bas(y, 'efg_c'):
            out.append((fh(x, 'efg') + fb(y, 'efg_c'), tx(L, f"{nx} est l'une des équipes les plus adroites ({R(x, 'efg')} en eFG%) ; {ny} laisse ses adversaires bien tirer.",
                                                        f"{nx} is one of the best shooting teams ({R(x, 'efg')} in eFG%); {ny} lets opponents shoot well.")))
        t = x.get('tendance')
        if t is not None and abs(t) >= 5:
            out.append((abs(t) / 2, tx(L, f"{nx} {'est en forme' if t > 0 else 'traverse un creux'} : {'+' if t > 0 else '−'}{nb(abs(t), 1, L)} points d'écart pour 100 possessions sur ses 5 derniers matchs par rapport à sa saison.",
                                       f"{nx} is {'in form' if t > 0 else 'in a slump'}: {'+' if t > 0 else '−'}{nb(abs(t), 1, L)} net points per 100 possessions over its last 5 games compared with its season.")))
    if haut(a, 'rythme') and bas(b, 'rythme') or haut(b, 'rythme') and bas(a, 'rythme'):
        v, l_ = (a, na) if a['rangs']['rythme'] < b['rangs']['rythme'] else (b, nb_)
        w, s_ = (b, nb_) if v is a else (a, na)
        out.append((fh(v, 'rythme') + fb(w, 'rythme'), tx(L, f"Opposition de styles : {l_} joue vite ({R(v, 'rythme')} au rythme), {s_} lentement ({R(w, 'rythme')}).",
                                                          f"Clash of styles: {l_} plays fast ({R(v, 'rythme')} in pace), {s_} slowly ({R(w, 'rythme')}).")))
    elif haut(a, 'rythme') and haut(b, 'rythme'):
        out.append((fh(a, 'rythme') + fh(b, 'rythme'), tx(L, "Deux des équipes qui jouent le plus vite : beaucoup de possessions en vue.", "Two of the fastest teams: plenty of possessions ahead.")))
    elif bas(a, 'rythme') and bas(b, 'rythme'):
        out.append((fb(a, 'rythme') + fb(b, 'rythme'), tx(L, "Deux des équipes qui jouent le plus lentement : un match à peu de possessions en vue.", "Two of the slowest teams: a low-possession game ahead.")))
    out.sort(key=lambda t: -t[0])
    return [p for _, p in out[:4]]


def bloc_cles_match(a, b, na, nb_, n, L='fr', duree=40):
    """874 : le panneau « Clés du match » d'une page de match (statistiques avancées réelles des deux équipes)."""
    if not a or not b or 'rangs' not in a or 'rangs' not in b:
        return ''
    P_ = phrases_cles(a, b, na, nb_, n, L)
    lignes = ''.join(f'<tr><td class="n">{tx(L, f_, e_)}</td><td>{nb(a[k], 1, L)} <small>{a["rangs"][k]}</small></td>'
                     f'<td>{nb(b[k], 1, L)} <small>{b["rangs"][k]}</small></td></tr>' for k, f_, e_ in LIGNES_CLES)
    note = tx(L, f"Cette saison, pour 100 possessions ; rythme : possessions par {duree} minutes ; le petit nombre est le rang sur {n}.",
              f"This season, per 100 possessions; pace: possessions per {duree} minutes; the small number is the rank out of {n}.")
    return (f'<div class="panel"><h2>{tx(L, "🔑 Les clés du match", "🔑 Keys to the match")}</h2>'
            + (('<ul class="l">' + ''.join(f'<li>{e(p)}</li>' for p in P_) + '</ul>') if P_ else '')
            + f'<table class="cp"><tr><th></th><th>{e(na)}</th><th>{e(nb_)}</th></tr>{lignes}</table><p><small>{e(note)}</small></p></div>')


def cles_europe(m, E, L='fr'):
    """874 : les clés d'un match de l'Europe (page à venir ou jouée), d'après SAISON_872['av']."""
    AV = SAISON_872['av']
    a, b = AV.get(f"{m['comp']}:{m['dom']}"), AV.get(f"{m['comp']}:{m['ext']}")
    n = sum(1 for k in AV if k.startswith(m['comp'] + ':'))
    na = (E.get((m['comp'], m['dom'])) or {}).get('nom') or m.get('nom_dom') or m['dom']
    nb_ = (E.get((m['comp'], m['ext'])) or {}).get('nom') or m.get('nom_ext') or m['ext']
    return bloc_cles_match(a, b, na, nb_, n, L)


def index_matchs(joues, venir, saison, auj=None, L='fr'):
    B, sa = base(L), saison_fr(saison)
    if L == 'fr':
        corps = (f'<h1>Pronostics basket : les matchs d\'EuroLeague et d\'EuroCup {sa}</h1><p class="sub">Saison {sa} · '
                 f'<a href="{B}/{COMPS["E"][1]}">EuroLeague</a> · <a href="{B}/{COMPS["U"][1]}">EuroCup</a></p>')
    else:
        corps = (f'<h1>Basketball predictions: EuroLeague and EuroCup {sa} matches</h1><p class="sub">{sa} season · '
                 f'<a href="{B}/{COMPS["E"][1]}">EuroLeague</a> · <a href="{B}/{COMPS["U"][1]}">EuroCup</a></p>')
    # 775 : les matchs du jour en tête (à venir : l'affiche seulement ; joués : le score)
    du_jour = [m for m in venir if m['date'] == auj]
    finis = [m for m in joues if m['date'] == auj]
    if du_jour or finis:
        corps += (f'<div class="panel"><h2>{tx(L, "Les matchs du jour", "Today&#x27;s matches")}</h2><ul class="l">' + ''.join(ligne_venir(m, L=L) for m in du_jour)
                  + ''.join(ligne_joue(m, L) for m in finis) + f'</ul>{bloc_appel(L=L)}</div>')
    suite = [m for m in venir if m['date'] != auj]
    if suite:
        corps += (f'<div class="panel"><h2>{tx(L, "À venir", "Upcoming")}</h2><ul class="l">' + ''.join(ligne_venir(m, L=L) for m in suite)
                  + f'</ul>{"" if du_jour or finis else bloc_appel(L=L)}</div>')
    for comp, (nom, _) in COMPS.items():
        Lm = [m for m in joues if m['comp'] == comp][::-1]
        if Lm:
            corps += f'<div class="panel"><h2>{nom} · {tx(L, "résultats", "results")}</h2><ul class="l">' + ''.join(ligne_joue(m, L) for m in Lm) + '</ul></div>'
    if L == 'fr':
        titre = f"Pronostics basket : matchs et résultats EuroLeague et EuroCup {sa}"
        desc = f"Tous les matchs d'EuroLeague et d'EuroCup {sa} : les matchs du jour et à venir avec le pronostic de l'algo, les résultats et la feuille de chaque match."
    else:
        titre = f"Basketball predictions: EuroLeague and EuroCup {sa} matches and results"
        desc = f"Every EuroLeague and EuroCup {sa} match: today's and upcoming matches with the algo's prediction, the results and the box score of each match."
    return page(titre, desc, f'{BASE}/matchs', corps, og='website', L=L, fil=[(tx(L, 'Matchs', 'Matches'), f'{B}/matchs')])


def index_joueurs(E, J, saison, L='fr'):
    B, sa = base(L), saison_fr(saison)
    if L == 'fr':
        corps = f'<h1>Basket : joueurs et statistiques d\'EuroLeague et d\'EuroCup {sa}</h1><p class="sub">Saison {sa} · moyennes réelles</p>'
        titre = f"Basket : joueurs et statistiques EuroLeague et EuroCup {sa}"
        desc = f"Les joueurs d'EuroLeague et d'EuroCup {sa}, équipe par équipe : leurs moyennes réelles et leurs matchs."
    else:
        corps = f'<h1>Basketball: EuroLeague and EuroCup {sa} players and stats</h1><p class="sub">{sa} season · real averages</p>'
        titre = f"Basketball: EuroLeague and EuroCup {sa} players and stats"
        desc = f"The EuroLeague and EuroCup {sa} players, team by team: their real averages and their matches."
    par = {}
    for j in J.values():
        par.setdefault(j['equipe'], []).append(j)
    for cle in sorted(par, key=lambda k: (k[0], (E.get(k) or {}).get('nom', k[1]))):
        Lj = sorted(par[cle], key=lambda j: j['nom'])
        corps += (f'<div class="panel"><h2>{lien_equipe(E, cle[0], cle[1], L=L)} <small>· {COMPS[cle[0]][0]}</small></h2><p>'
                  + ' · '.join(f'<a href="{B}/joueur/{j["slug"]}">{e(j["nom"])}</a>' for j in Lj) + '</p></div>')
    return page(titre, desc, f'{BASE}/joueurs', corps, og='website', L=L, fil=[(tx(L, 'Joueurs', 'Players'), f'{B}/joueurs')])


def sitemap(chemins):
    """Le plan : une ligne par page et par langue (777 : /basket/… et /en/basket/…) ; les renvois entre langues sont
    dans chaque page (hreflang), comme au tennis."""
    l = ''.join(f"  <url><loc>{e(SITE + c)}</loc><lastmod>{d}</lastmod></url>\n" for c, d in chemins)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{l}</urlset>\n'


# ------------------------------------------------------------------------------------------------- assemblage
# 889 (11/12/2026, Lucas : « tout le travail d'aujourd'hui sur le basket ») : le profil des matchs de chaque équipe et ses
# grands rendez-vous (basket/profil_basket.py : des résultats seulement), sur sa page en questions-réponses (FAQPage),
# dans /basket/profils.json pour l'appli, sur /basket/curiosites ; et /basket/bilan-tranches : l'algo tient-il ses %,
# tranche par tranche (les % publiés avant les matchs, depuis le lancement ; jamais le mot « favori » : tests 775/777).
PROFIL = {'P': {}, 'G': {}, 'noms': {}}
CLE_PROFILS = 'site/algo/basket/profils.json'                   # 889 : pour la fiche du match de l'appli (public), hors des pages


def profils_json():
    """Le texte de /basket/profils.json (après charger_profils), ou None."""
    if not (PROFIL['P'] or PROFIL['G']):
        return None
    import profil_basket as PB
    return json.dumps(PB.json_app(PROFIL['P'], PROFIL['G']), ensure_ascii=False, separators=(',', ':'), sort_keys=True)


CLE_CURIO_X = 'prive/basket/curiosites_x.json'                   # 894 : pour le post X du mardi (privé)


def curiosites_x(aujourdhui):
    """894 (Lucas : « post X basket du mardi ») : les 3 premiers de chaque curiosité (EuroLeague, EuroCup, NBA), avec
    les noms, pour basket/post_offerts.py : {'maj', 'c': {comp: {type: [[nom, victoires, matchs], …]}}}. None sans profil."""
    import profil_basket as PB
    if not (PROFIL.get('P') or PROFIL.get('G')):
        return None
    noms_nba = {}
    try:
        sys.path.insert(0, os.path.join(ICI, 'nba'))
        import pages_nba as PN
        noms_nba = {k: v[0] for k, v in PN.FRANCHISES.items()}
    except Exception:  # noqa: BLE001 — la NBA sans ses noms : laissée de côté
        pass
    out = {}
    for c in ('E', 'U', 'N'):
        C = PB.curiosites(PROFIL['P'], PROFIL['G'], c, aujourdhui)
        nom = (lambda code: noms_nba.get(code)) if c == 'N' else (lambda code: nom_usuel(PROFIL['noms'].get((c, code)) or code))
        T = {}
        for t in ('mt_r', 'serre', 'prol', 'q4', 'b2b', 'mt_v'):
            L = [[nom(z[0]), z[3], z[2]] for z in C.get(t) or [] if nom(z[0])][:3]
            if len(L) == 3:
                T[t] = L
        if T:
            out[c] = T
    return {'maj': str(aujourdhui), 'c': out} if out else None


def charger_profils(brut):
    """Remplit PROFIL à partir de basket/brut et de basket/nba/brut (jamais bloquant)."""
    try:
        import profil_basket as PB
        M = PB.europe(brut) + PB.nba(os.path.join(os.path.dirname(os.path.abspath(brut)), 'nba', 'brut'))
        PROFIL['M'] = M                                          # 894 : pour le face-à-face de /basket/comparer
        PROFIL['P'] = {k: x for k, L in PB.par_equipe(M).items() for x in [PB.profil(L, k[1])] if x}
        PROFIL['G'] = PB.grands(M)
        PROFIL['noms'] = dict(PB.NOMS)
    except Exception as x:  # noqa: BLE001
        print(f'Profil des matchs du basket non calculé : {type(x).__name__} {x}')
    return PROFIL


BANDES = ((50, 55), (55, 65), (65, 80), (80, 101))


def bandes_favori(joues, P_publies):
    """[(de, à, matchs, % annoncé moyen, part des matchs gagnés)] : le % le plus haut des deux équipes, publié avant le
    match, tranche par tranche ; un match à 50 % tout rond est écarté."""
    x = []
    for m in joues:
        p = P_publies.get(m['id'])
        if p is None or p == 50:
            continue
        f = max(p, 100 - p)
        x.append((f, (p > 50) == (m['pd'] > m['pe'])))
    out = []
    for a, b in BANDES:
        y = [(f, g) for f, g in x if a <= f < b]
        out.append((a, b, len(y), sum(f for f, _ in y) / len(y) if y else None, sum(1 for _, g in y if g) / len(y) if y else None))
    return out


def page_tranches(joues, P_publies, auj, L='fr'):
    """/basket/bilan-tranches : l'algo tient-il ses % ? EuroLeague et EuroCup, depuis le lancement (jamais un match à venir)."""
    B = base(L)
    R = bandes_favori(joues, P_publies)
    n = sum(r[2] for r in R)
    pc_ = lambda v: f'{round(100 * v)} %' if L == 'fr' else f'{round(100 * v)}%'  # noqa: E731
    pp = lambda v: f'{v:.0f} %' if L == 'fr' else f'{v:.0f}%'  # noqa: E731
    lignes = ''.join(f'<tr><td>{a} – {min(b, 100)}{" %" if L == "fr" else "%"}</td><td>{k}</td><td>{pp(pm) if k else "—"}</td><td><b>{pc_(g) if k else "—"}</b></td>'
                     f'<td>{"" if not k else (("+" if 100 * g - pm > 0 else "−" if 100 * g - pm < 0 else "") + f"{abs(100 * g - pm):.0f} pt")}{"" if k >= 30 else " <small>(" + tx(L, "peu de matchs", "few games") + ")</small>" if k else ""}</td></tr>'
                     for a, b, k, pm, g in R)
    th = ''.join(f'<th>{h}</th>' for h in (tx(L, '% de l&#x27;algo', 'Algo %'), tx(L, 'Matchs', 'Games'), tx(L, 'Annoncé', 'Predicted'),
                                           tx(L, 'Gagné', 'Won'), tx(L, 'Écart', 'Gap')))
    corps = (f'<h1>{tx(L, "L&#x27;algo tient-il ses % ?", "Does the algo keep its %?")}</h1>'
             f'<p class="sub">{tx(L, f"EuroLeague et EuroCup · {n} matchs jugés depuis le 8 décembre 2026, chacun avec le % publié avant son début", f"EuroLeague and EuroCup · {n} games settled since 8 December 2026, each with the % published before the game")}</p>'
             f'<div class="panel"><p>{tx(L, "Quand l&#x27;algo donne 65 – 80 % à une équipe, gagne-t-elle vraiment 7 fois sur 10 ? Voici, tranche par tranche (le % le plus haut des deux équipes), ce qu&#x27;il annonçait en moyenne et ce qui est arrivé, défaites comprises.", "When the algo gives a team 65 – 80%, does it really win 7 times out of 10? Here is, band by band (the higher % of the two teams), what it predicted on average and what happened, misses included.")}</p>'
             f'<table><tr>{th}</tr>{lignes}</table>'
             f'<p class="sub">{tx(L, "Une tranche de moins de 30 matchs est trop petite pour conclure : le tableau se remplit à chaque journée.", "A band with fewer than 30 games is too small to conclude: the table fills up every round.")}</p></div>'
             f'<p><a href="{B}/euroleague">EuroLeague</a> · <a href="{B}/eurocup">EuroCup</a>'
             + (f' · <a href="{B}/curiosites">{tx(L, "Records et curiosités", "Records and curiosities")}</a>' if PROFIL.get('curio') else '') + '</p>')
    return page(tx(L, "Basket : l'algo tient-il ses % ? Tranche par tranche", "Basketball: does the algo keep its %? Band by band"),
                tx(L, f"EuroLeague et EuroCup : quand l'algo annonce 65 ou 80 %, l'équipe gagne-t-elle vraiment ? {n} matchs, tranche par tranche, défaites comprises.",
                   f"EuroLeague and EuroCup: when the algo says 65 or 80%, does the team really win? {n} games, band by band, misses included."),
                f'{BASE}/bilan-tranches', corps, og='website', L=L, fil=[(tx(L, "L'algo tient-il ses % ?", 'Does the algo keep its %?'), f'{B}/bilan-tranches')])


def page_curiosites(E, auj, L='fr'):
    """/basket/curiosites : les records et curiosités d'EuroLeague et d'EuroCup (profil des matchs et grands rendez-vous)."""
    import profil_basket as PB
    B = base(L)

    def nom_lien(comp):
        def f(code):
            x = E.get((comp, code))
            if x:
                return lien_equipe(E, comp, code, L=L)
            return e(nom_usuel(PROFIL['noms'].get((comp, code)) or code))
        return f
    h = ''
    for comp, (nom, sl) in COMPS.items():
        c = PB.corps_curiosites(comp, PROFIL['P'], PROFIL['G'], auj, nom_lien(comp), L, pct=True)
        if c:
            h += f'<h2 id="{sl}">{nom}</h2>{c}'
    if not h:
        return ''
    corps = (f'<h1>{tx(L, "Records et curiosités du basket", "Basketball records and curiosities")}</h1>'
             f'<p class="sub">{tx(L, "EuroLeague et EuroCup : les équipes en activité sur les 24 derniers mois (retours, matchs serrés, prolongations, 4e quart-temps), puis les palmarès depuis 2007-08. Des résultats seulement.", "EuroLeague and EuroCup: active teams over the last 24 months (comebacks, close games, overtime, fourth quarter), then the records since 2007-08. Results only.")}</p>'
             f'{h}<p><a href="{B}/bilan-tranches">{tx(L, "L&#x27;algo tient-il ses % ?", "Does the algo keep its %?")}</a> · <a href="/nba/curiosites">NBA</a></p>')
    return page(tx(L, 'Records et curiosités du basket : EuroLeague et EuroCup', 'Basketball records and curiosities: EuroLeague and EuroCup'),
                tx(L, "Les équipes qui reviennent le plus souvent, les meilleures dans les matchs serrés et en prolongation, les palmarès de l'EuroLeague et de l'EuroCup depuis 2007.",
                   'The teams that come back most often, the best in close games and overtime, EuroLeague and EuroCup records since 2007.'),
                f'{BASE}/curiosites', corps, og='website', L=L, fil=[(tx(L, 'Records et curiosités', 'Records and curiosities'), f'{B}/curiosites')])


def page_comparer(E, L='fr'):
    """894 (Lucas : « comparer deux équipes de basket ») : /basket/comparer — deux équipes de la saison (EuroLeague ou
    EuroCup) côte à côte : profil de leurs matchs (24 derniers mois), titres, phase finale, Final Four, face-à-face
    depuis 2007-08. Des résultats seulement ; rien si le profil n'a pas été calculé."""
    import profil_basket as PB
    if not PROFIL.get('M'):
        return ''
    B = base(L)
    equipes = {k for k in E if k[0] in COMPS}
    h2h = PB.face_a_face(PROFIL['M'], equipes)
    D = {'c': {}}
    for comp, (nom, sl) in COMPS.items():
        T = sorted(([x['code'], x['nom'], f"{B}/equipe/{x['slug']}"] for k, x in E.items() if k[0] == comp), key=lambda t: t[1])
        if len(T) >= 2:
            D['c'][comp] = {'nom': nom, 't': T, 'h2h': h2h.get(comp, {}), 'debut': PB.DEBUT[comp],
                            'phase': tx(L, 'Phase finale', 'Final phase')}
    if not D['c']:
        return ''
    intro = (f'<h1>{tx(L, "Comparer deux équipes de basket", "Compare two basketball teams")}</h1>'
             f'<p class="sub">{tx(L, "EuroLeague ou EuroCup : choisis deux équipes pour voir le profil de leurs matchs, leur palmarès et leur face-à-face.", "EuroLeague or EuroCup: pick two teams to see how their games go, their records and their head to head.")}</p>')
    pied = tx(L, "Profil des matchs : 24 derniers mois. Titres, phase finale et face-à-face : depuis 2007-08. Des résultats seulement : le % de l'algo n'en dépend pas.",
              "Game profile: last 24 months. Titles, final phase and head to head: since 2007-08. Results only: the algo's % does not use them.") + \
        (f' <a href="{pre(L)}/nba/comparer">NBA</a>' if any(k[0] == 'N' for k in PROFIL.get('P') or {}) else '')
    return page(tx(L, 'Comparer deux équipes de basket : EuroLeague et EuroCup', 'Compare two basketball teams: EuroLeague and EuroCup'),
                tx(L, "Deux équipes d'EuroLeague ou d'EuroCup côte à côte : retours, matchs serrés, prolongations, titres et face-à-face.",
                   'Two EuroLeague or EuroCup teams side by side: comebacks, close games, overtime, titles and head to head.'),
                f'{BASE}/comparer', PB.comparer_corps(D, L, intro, pied), og='website', L=L,
                fil=[(tx(L, 'Comparer deux équipes', 'Compare two teams'), f'{B}/comparer')], script=PB.comparer_js(True))


def generer(brut, suivi=None, libre=None, aujourd_hui=None, langues=LANGUES, cartes=None):
    """{chemin relatif (« basket/match/e2026-17.html », « en/basket/match/e2026-17.html », « sitemap-basket.xml »): texte}
    pour la saison en cours — 777 : chaque page en français et en anglais, mêmes adresses sous /en/."""
    auj = aujourd_hui or dt.datetime.now(dt.timezone.utc).date()
    saison = saison_en_cours(auj)
    joues = charger(brut, saison)
    if not joues and not glob.glob(os.path.join(brut, f'[EU]{saison}.json.gz')):
        return {}
    venir = a_venir(libre, joues, saison)
    poser_saison(libre)                                          # 872 : projection, classement de l'algo, stats avancées
    E = equipes_de(joues, venir)
    J = joueurs_de(joues)
    P = publies(suivi, joues)
    RS = {m['id']: resume_publie((suivi or {}).get(f"{m['comp']}{m['saison']}_{m['num']}")) for m in joues}   # 1073
    charger_profils(brut)                                        # 889
    PROFIL['curio'] = bool(page_curiosites(E, auj, 'fr'))        # 889 : un lien seulement si la page existe
    pages, plan = {}, []
    jour = auj.isoformat()
    plaf = SQ.Plafonds()                                         # 1065 : « plus de vague » (plafond par famille)
    decision = {}                                                # 1065 : {chemin: indexable ?}, décidé en français

    def poser(L, chemin, texte, maj, famille=None, infos=None):
        # 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : une page d'une famille générée en
        # masse passe par seo_qualite.indexable() ; retirée, elle garde tout son contenu, reçoit « noindex, follow » et
        # sort du plan du site (jamais une page noindex dans le plan)
        # (le corps utile, R6, se mesure sur la page française ; l'anglaise suit la même décision)
        if famille and (L == langues[0] or chemin not in decision):
            decision[chemin] = SQ.indexable(famille, dict(infos or {}, texte=SQ.longueur_utile(texte)))
        if famille and not (decision[chemin] and plaf.accepter(famille, L)):
            texte = SQ.marquer_noindex(texte)
        pages[(pre(L) + chemin)[1:] + '.html'] = texte
        if not SQ.est_noindex(texte):
            plan.append((pre(L) + chemin, maj))
    for L in langues:
        poser(L, f'{BASE}/equipes', index_equipes(E, saison, L), jour)
        poser(L, f'{BASE}/matchs', index_matchs(joues, venir, saison, auj, L), jour)
        for comp, (_, sl) in COMPS.items():                      # 775 : une page par compétition
            if any(x['comp'] == comp for x in E.values()):
                poser(L, f'{BASE}/{sl}', page_competition(comp, joues, venir, E, saison, auj, L), jour)
                for nom_p, f_p in (('projection', page_projection), ('classement-algo', page_classement_algo_basket),
                                   ('stats-avancees', page_stats_avancees)):   # 872
                    t_p = f_p(comp, E, saison, auj, L)
                    if t_p:
                        poser(L, f'{BASE}/{sl}/{nom_p}', t_p, jour)
                for nom_p, t_p in (('equipe-type', page_equipe_type_eu(comp, E, J, L)), ('defense-par-poste', page_defense_eu(comp, E, L))):   # 940
                    if t_p:
                        poser(L, f'{BASE}/{sl}/{nom_p}', t_p, jour)
                for st_ in [None] + [x[0] for x in MEILLEURS]:          # 874 : les meilleurs joueurs, statistique par statistique
                    t_m = page_meilleurs(comp, J, E, saison, auj, st_, L)
                    if t_m:
                        poser(L, f'{BASE}/{sl}/meilleurs-' + (st_ or 'joueurs'), t_m, jour)
        poser(L, f'{BASE}/joueurs', index_joueurs(E, J, saison, L), jour)
        poser(L, f'{BASE}/bilan-tranches', page_tranches(joues, P, auj, L), jour)   # 889
        t_c = page_curiosites(E, auj, L)                         # 889
        if t_c:
            poser(L, f'{BASE}/curiosites', t_c, jour)
        t_k = page_comparer(E, L)                                # 894
        if t_k:
            poser(L, f'{BASE}/comparer', t_k, jour)
        for m in venir:
            poser(L, f"{BASE}/match/{m['id']}", page_a_venir(m, E, J, L), jour, 'basket_match_a_venir')   # 1065 : gardées
        for m in joues:                                          # 1065 : feuille de match complète — gardées (R6 seulement)
            poser(L, f"{BASE}/match/{m['id']}", page_match(m, E, J, P.get(m['id']), L, resume=RS.get(m['id'])), min(jour, max(m['date'].isoformat(), LANCEMENT)), 'basket_match_joue', {'jours': (auj - m['date']).days})
        for x in E.values():
            poser(L, f"{BASE}/equipe/{x['slug']}", page_equipe(x, E, J, L), min(jour, max(x['matchs'][-1]['date'].isoformat(), LANCEMENT)), 'basket_equipe')
        for j in sorted(J.values(), key=lambda j: -len(j['lignes'])):   # 1065 : R7 — « bien remplie » : BASKET_JOUEUR_MIN matchs joués
            poser(L, f"{BASE}/joueur/{j['slug']}", page_joueur(j, E, J, L), min(jour, max(j['lignes'][-1][0]['date'].isoformat(), LANCEMENT)),
                  'basket_joueur', {'n': len(j['lignes'])})
    pages[SITEMAP] = sitemap(plan)
    # 853 : une image de partage par match récent ou à venir (cartes_basket.py) ; sans Pillow, l'image générique
    import cartes_basket as CB
    S = CB.specs(joues, venir, P, auj, 'basket', langues)
    if CB.disponible():
        CB.appliquer(pages, S, 'basket')
        if cartes is not None:
            cartes.update(S)
    return pages


def ecrire(pages, dossier):
    for chemin, texte in pages.items():
        f = os.path.join(dossier, chemin)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'w', encoding='utf-8') as h:
            h.write(texte)


def _etat(v):
    """Une ligne de l'état : « empreinte » (avant le 775) ou [empreinte, jour de la dernière modification]."""
    if isinstance(v, str):
        return v, None
    if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and re.fullmatch(r'20\d\d-\d\d-\d\d', str(v[1])):
        return v[0], v[1]
    return None, None


def publier(r2, pages, journal=print, aujourd_hui=None, modifiees=None, cle_etat=None, plan_site=None, nom='Pages du basket'):
    """Envoie au coffre les pages qui ont changé depuis le dernier passage (empreintes au coffre privé).
    775 : l'état garde aussi le JOUR où chaque page a changé pour la dernière fois ; le plan du site est réécrit avec ces
    dates (lastmod exact : une page inchangée garde sa date). modifiees : liste remplie avec les pages envoyées.
    806 : cle_etat, plan_site et nom permettent aux pages de la NBA (basket/nba/pages_nba.py) de passer par le même envoi,
    avec leur propre état (prive/nba/pages.json) et leur propre plan (sitemap-nba.xml)."""
    CLE_ETAT, SITEMAP = cle_etat or globals()['CLE_ETAT'], plan_site or globals()['SITEMAP']
    try:
        etat = json.loads(r2.get(CLE_ETAT) or b'{}')
    except ValueError:
        etat = {}
    etat = etat if isinstance(etat, dict) else {}
    jour = (aujourd_hui or dt.datetime.now(dt.timezone.utc).date()).isoformat()
    naturel = {c[len(SITE) + 1:] + '.html': d for c, d in re.findall(r'<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>', pages.get(SITEMAP) or '')}
    neuf, envoyees = {}, 0

    def envoyer(chemin, texte, date):
        nonlocal envoyees
        data = texte.encode('utf-8')
        h = hashlib.sha256(data).hexdigest()[:20]
        avant, quand = _etat(etat.get(chemin))
        if avant == h:
            neuf[chemin] = [h, quand or date]
            return
        neuf[chemin] = [h, jour]
        r2.put(PREFIXE + chemin, data, content_type='application/xml; charset=utf-8' if chemin.endswith('.xml') else 'text/html; charset=utf-8')
        envoyees += 1
        if modifiees is not None:
            modifiees.append(chemin)
        if envoyees % 200 == 0:                                  # point de reprise : un passage interrompu ne renvoie pas tout
            r2.put(CLE_ETAT, json.dumps({**etat, **neuf}, separators=(',', ':')).encode('utf-8'), content_type='application/json; charset=utf-8')
    for chemin, texte in sorted(pages.items()):
        if chemin != SITEMAP:
            envoyer(chemin, texte, min(jour, naturel.get(chemin) or jour))
    if SITEMAP in pages:                                         # le plan, en dernier : il porte les dates gardées dans l'état
        plan = [(c, neuf[c[1:] + '.html'][1]) for c in (x[len(SITE):] for x in re.findall(r'<loc>([^<]+)</loc>', pages[SITEMAP]))
                if c[1:] + '.html' in neuf]
        envoyer(SITEMAP, sitemap(plan), jour)
    if envoyees or etat != neuf:
        r2.put(CLE_ETAT, json.dumps(neuf, separators=(',', ':')).encode('utf-8'), content_type='application/json; charset=utf-8')
    journal(f'{nom} : {len(pages)} pages, {envoyees} envoyées au coffre (les autres inchangées).')
    return envoyees


def adresses_indexnow(modifiees, plafond=PLAFOND_INDEXNOW, racine='basket'):
    """775 : les adresses publiques des pages envoyées, les plus utiles d'abord (index et compétitions, matchs, équipes,
    joueurs), plafonnées. Jamais le plan du site ni un fichier privé. 777 : les pages anglaises (/en/basket/…) aussi.
    806 : racine « nba » pour les pages de la NBA (/nba/…, /en/nba/…)."""
    def rang(c):                                                 # 777 : les deux langues, le français d'abord à rang égal
        x = c[3:] if c.startswith('en/') else c
        return (0 if x.count('/') == 1 else 1 if '/match/' in x else 2 if '/equipe/' in x else 3, c)
    pages = sorted({c for c in modifiees if re.fullmatch(r'(?:en/)?' + re.escape(racine) + r'/[a-z0-9/-]+\.html', c)}, key=rang)
    return [f'{SITE}/{c[:-5]}' for c in pages[:max(0, plafond)]]


def signaler_indexnow(modifiees, journal=print, envoyer=None, racine='basket', pages=None):
    """775 : signale à IndexNow (Bing, Yandex, Seznam, Naver…) les pages nouvelles ou modifiées, avec scripts/indexnow.py
    (même clé, même appel que le tennis) : UN envoi groupé, plafonné. Seulement dans le workflow (INDEXNOW_ACTIF=1),
    jamais depuis les tests ; un échec n'arrête jamais le passage. Google, lui, lit le plan du site.
    1069 (18/12/2026, Lucas : « être mieux trouvé ») : pages = {chemin: html} du passage ; une page retirée de Google
    (balise « noindex » posée d'après seo_qualite.indexable(), paquet 1065) n'est JAMAIS signalée."""
    if pages is not None:
        modifiees = [c for c in modifiees if not SQ.est_noindex(pages.get(c) or '')]
    urls = adresses_indexnow(modifiees, racine=racine)
    if not urls:
        return None
    try:
        if envoyer is None:
            if os.environ.get('INDEXNOW_ACTIF') != '1':
                return None
            sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
            import indexnow
            envoyer = indexnow.envoyer
        codes = envoyer(urls)
        journal(f'IndexNow : {len(urls)} adresse(s) signalée(s) · réponses {codes}')
        return codes
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        journal(f'IndexNow : non signalé ({type(x).__name__}).')
        return None


def lire_json(chemin):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('brut', nargs='?', default=os.path.join(ICI, 'brut'))
    a.add_argument('--sortie', default='')
    a.add_argument('--suivi', default='')
    a.add_argument('--libre', default='')
    o = a.parse_args(argv)
    suivi = lire_json(o.suivi) if o.suivi else None
    libre = lire_json(o.libre) if o.libre else None
    r2 = None
    if os.environ.get('R2_ACCESS_KEY_ID') and not o.sortie:
        sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
        import r2_io
        r2 = r2_io.client(quiet=True)

        def du_coffre(cle):
            try:
                return json.loads(r2.get(cle) or b'null')
            except ValueError:
                return None
        suivi = suivi if suivi is not None else du_coffre(CLE_SUIVI)
        libre = libre if libre is not None else du_coffre(CLE_LIBRE)
    cartes = {}
    pages = generer(o.brut, suivi, libre, cartes=cartes)
    if not pages:
        print('Pages du basket : aucune donnée de la saison en cours, rien à faire.')
        return 0
    n = {k: sum(1 for c in pages if c.startswith(f'basket/{k}/')) for k in ('match', 'equipe', 'joueur')}
    print(f"Pages du basket : {n['match']} matchs, {n['equipe']} équipes, {n['joueur']} joueurs, "
          f"{sum(1 for c in pages if c.endswith('.html') and c.count('/') == 1)} index, 1 plan · "
          f"en français et en anglais : {sum(1 for c in pages if c.endswith('.html'))} pages · "
          f"{sum(len(t.encode('utf-8')) for t in pages.values()) // 1024} Ko", flush=True)
    import cartes_basket as CB
    images = CB.dessiner(cartes) if cartes else {}                 # 853 : les images de partage
    pj = profils_json()                                          # 889
    if o.sortie:
        ecrire(pages, o.sortie)
        if pj:
            ecrire({'basket/profils.json': pj}, o.sortie)
        for c, data in images.items():
            os.makedirs(os.path.dirname(os.path.join(o.sortie, c)), exist_ok=True)
            with open(os.path.join(o.sortie, c), 'wb') as h:
                h.write(data)
    if r2:
        modifiees = []
        publier(r2, pages, modifiees=modifiees)
        if pj:                                                   # 889 : le profil des matchs, pour l'appli
            r2.put(CLE_PROFILS, pj.encode('utf-8'), content_type='application/json; charset=utf-8')
        try:                                                     # 894 : pour le post X du mardi
            cx = curiosites_x(dt.datetime.now(dt.timezone.utc).date())
            if cx:
                r2.put(CLE_CURIO_X, json.dumps(cx, ensure_ascii=False).encode('utf-8'), content_type='application/json; charset=utf-8')
        except Exception as x:  # noqa: BLE001
            print(f'Curiosités pour X non écrites : {type(x).__name__}', flush=True)
            print(f"Profil des matchs du basket : {sum(len(v) for v in json.loads(pj).values())} équipes", flush=True)
        if images:
            CB.publier(r2, images, 'prive/basket/cartes.json')
        signaler_indexnow(modifiees, pages=pages)                  # 1069 : sans les pages noindex
    return 0



# ------------------------------------------------------------------------------------------------- 940 (et 937, 936)
# Pages Google des nouveautés du site (Lucas : « défense par poste, zones de tir, équipe type »), lues dans la version
# libre publiée (déjà publique) : équipe type de la semaine, défense par poste de la saison, zones de tir d'un joueur.
GROUPES_940 = (('exterieurs', 'Meneurs et arrières', 'Guards'), ('ailiers', 'Ailiers', 'Forwards'), ('interieurs', 'Intérieurs', 'Centres'))
STATS_940 = (('points', 'Points', 'Points'), ('rebonds', 'Rebonds', 'Rebounds'), ('passes', 'Passes', 'Assists'),
             ('pts_reb_pas', 'Pts+reb+pas', 'Pts+reb+ast'), ('t3_reussis', 'Paniers à 3 pts', '3-pointers'))
ZONES_940 = (('cercle', 'Cercle', 'Rim'), ('raquette', 'Raquette', 'Paint'), ('mi_distance', 'Mi-distance', 'Mid-range'),
             ('corner_g', 'Corner gauche', 'Left corner'), ('corner_d', 'Corner droit', 'Right corner'), ('trois', '3 points', '3-pointers'))


def norm_id(x):
    """« E:P007200  » ou « P007200 » → « 7200 » (comme collecte.code_poste)."""
    t = str(x or '').split(':', 1)[-1].strip().upper()
    t = t[1:] if t.startswith('P') else t
    return t.lstrip('0') or t


def corps_equipe_type(X, du, au, comp_nom, lien_j, nom_eq, L='fr'):
    """→ (titre, description, corps) ou None."""
    if not X or not X.get('cinq'):
        return None
    fr = L == 'fr'
    f = lambda d: f'{d[8:10]}/{d[5:7]}' if fr else f'{d[5:7]}/{d[8:10]}'   # noqa: E731
    g = {k: (a if fr else b) for k, a, b in GROUPES_940}
    lig = ''.join(f'<tr><td class="n">{lien_j(x)}<br><small>{e(nom_eq(x["equipe"]))}{" · " + e(g[x["poste"]]) if x.get("poste") in g else ""}</small></td>'
                  f'<td><b>{x["note"]}</b></td><td>{nb(x["pts"], 1, L)}</td><td>{nb(x["reb"], 1, L)}</td><td>{nb(x["pas"], 1, L)}</td><td>{x["matchs"]}</td></tr>'
                  for x in X['cinq'])
    mm = X.get('meilleur_match')
    if fr:
        titre = f'Équipe type {comp_nom} de la semaine ({f(du)} – {f(au)})'
        desc = (f"Les 5 meilleurs joueurs {comp_nom} de la semaine du {f(du)} au {f(au)}, d'après la note de performance sur 100 : "
                + ', '.join(f"{x['nom']} ({x['note']})" for x in X['cinq']) + '.')
        corps = (f'<h1>{e(titre)}</h1><div class="panel"><p>La note de performance (sur 100) place chaque match parmi tous les matchs de joueurs '
                 f'de la compétition des saisons 2021-22 à 2025-26. Ici, la moyenne de la semaine.</p><table><tr><th>Joueur</th><th>Note</th>'
                 f'<th>Pts</th><th>Reb</th><th>Passes</th><th>Matchs</th></tr>{lig}</table>'
                 + (f'<p>Meilleur match de la semaine : <b>{e(mm["nom"])}</b>, {mm["note"]}/100 ({f(mm["jour"])}).</p>' if mm else '') + '</div>')
    else:
        titre = f'{comp_nom} team of the week ({f(du)} – {f(au)})'
        desc = (f"The week's 5 best {comp_nom} players ({f(du)} – {f(au)}) by performance score out of 100: "
                + ', '.join(f"{x['nom']} ({x['note']})" for x in X['cinq']) + '.')
        corps = (f'<h1>{e(titre)}</h1><div class="panel"><p>The performance score (out of 100) ranks each match among all player matches of the '
                 f'competition from 2021-22 to 2025-26. Here, the weekly average.</p><table><tr><th>Player</th><th>Score</th>'
                 f'<th>Pts</th><th>Reb</th><th>Ast</th><th>Matches</th></tr>{lig}</table>'
                 + (f'<p>Best match of the week: <b>{e(mm["nom"])}</b>, {mm["note"]}/100 ({f(mm["jour"])}).</p>' if mm else '') + '</div>')
    return titre, desc, corps


def corps_defense_postes(DPc, comp_nom, lien_eq, L='fr'):
    """→ (titre, description, corps) ou None : pour chaque groupe de postes, les équipes de la plus généreuse à la plus solide."""
    if not DPc or not DPc.get('equipes') or DPc.get('n_equipes', 0) < 4:
        return None
    fr = L == 'fr'
    lig_ = DPc.get('ligue') or {}
    blocs = ''
    for g, gf, ge in GROUPES_940:
        T = sorted(((k, x[g]) for k, x in DPc['equipes'].items() if g in x and 'points' in x[g]), key=lambda kv: -kv[1]['points'][0])
        if not T:
            continue
        lig = ''.join(f'<tr><td class="n">{lien_eq(k)}</td>' + ''.join(
            f'<td>{nb(x[s][0], 1, L)}</td>' if s in x else '<td>–</td>' for s, _, _ in STATS_940) + (f'<td>{nb(x["tir"][0], 1, L)}{" %" if fr else "%"}</td>' if 'tir' in x else '<td>–</td>') + '</tr>'
            for k, x in T)
        moy = ''.join(f'<td>{nb(lig_.get(g, {}).get(s), 1, L) if lig_.get(g, {}).get(s) is not None else "–"}</td>' for s, _, _ in STATS_940)
        blocs += (f'<div class="panel"><h2>{e(gf if fr else ge)}</h2><table><tr><th>{"Équipe" if fr else "Team"}</th>'
                  + ''.join(f'<th>{e(a if fr else b)}</th>' for _, a, b in STATS_940) + f'<th>{"Tir" if fr else "FG"}</th></tr>{lig}'
                  + f'<tr><td class="n"><i>{"Moyenne" if fr else "Average"}</i></td>{moy}<td></td></tr></table></div>')
    if fr:
        titre = f'Défense par poste {comp_nom} : ce que chaque équipe concède'
        desc = (f"{comp_nom}, saison en cours : points, rebonds, passes et paniers à 3 points concédés par match aux meneurs et arrières, "
                f"aux ailiers et aux intérieurs adverses, équipe par équipe. Mis à jour chaque jour.")
        intro = ('<p>Moyenne par match de ce que chaque défense concède aux joueurs adverses de chaque groupe de postes (postes des effectifs '
                 'officiels), de la plus généreuse à la plus solide. Descriptif.</p>')
    else:
        titre = f'{comp_nom} defence by position: what each team allows'
        desc = (f"{comp_nom}, current season: points, rebounds, assists and 3-pointers allowed per match to opposing guards, forwards and "
                f"centres, team by team. Updated daily.")
        intro = '<p>Per-match average of what each defence allows to opposing players of each position group (official rosters), from most to least generous. Descriptive.</p>'
    return titre, desc, f'<h1>{e(titre)}</h1>{intro}{blocs}'


def panneau_zones(Zc, zt, L='fr'):
    """Panneau « Zones de tir » d'une page joueur (sa réussite par zone, la part de ses tirs, la ligue) ; '' sinon."""
    if not Zc or not Zc.get('ok') or not zt or sum(x[0] for x in zt.values()) < 20:
        return ''
    fr = L == 'fr'
    tot = sum(x[0] for x in zt.values())
    lig = ''.join(f'<tr><td>{e(a if fr else b)}</td><td>{zt[z][0]} ({nb(100 * zt[z][0] / tot, 0, L)}{" %" if fr else "%"})</td>'
                  f'<td><b>{nb(100 * zt[z][1] / zt[z][0], 0, L) if zt[z][0] else "–"}{" %" if fr else "%"}</b></td>'
                  f'<td>{nb((Zc.get("ligue") or {}).get(z) or 0, 0, L)}{" %" if fr else "%"}</td></tr>'
                  for z, a, b in ZONES_940 if z in zt)
    return (f'<div class="panel"><h2>{"Zones de tir" if fr else "Shooting zones"}</h2><table><tr><th>{"Zone" if fr else "Zone"}</th>'
            f'<th>{"Tirs (part)" if fr else "Shots (share)"}</th><th>{"Réussite" if fr else "FG%"}</th><th>{"Ligue" if fr else "League"}</th></tr>{lig}</table>'
            f'<p><small>{"Saison en cours, lancers francs exclus." if fr else "Current season, free throws excluded."}</small></p></div>')


def page_equipe_type_eu(comp, E, J, L='fr'):
    """940 : /basket/<compétition>/equipe-type."""
    ET = NOUV_940.get('et') or {}
    par_norm = {norm_id(k): k for k in J}
    lien_j = lambda x: lien_joueur(J, par_norm.get(norm_id(x['id'])), x['nom'], L)   # noqa: E731
    r = corps_equipe_type(ET.get(comp), ET.get('du', ''), ET.get('au', ''), COMPS[comp][0], lien_j,
                          lambda c: (E.get((comp, c)) or {}).get('nom') or c, L)
    if not r:
        return None
    titre, desc, corps = r
    B, sl = base(L), COMPS[comp][1]
    return page(titre, desc, f'{BASE}/{sl}/equipe-type', corps + f'<p>{liens_saison(comp, L)}</p>', None, L=L,
                fil=[(COMPS[comp][0], f'{B}/{sl}'), (tx(L, 'Équipe type', 'Team of the week'), f'{B}/{sl}/equipe-type')])


def page_defense_eu(comp, E, L='fr'):
    """940 : /basket/<compétition>/defense-par-poste."""
    r = corps_defense_postes((NOUV_940.get('dp') or {}).get(comp), COMPS[comp][0], lambda c: lien_equipe(E, comp, c, None, L), L)
    if not r:
        return None
    titre, desc, corps = r
    B, sl = base(L), COMPS[comp][1]
    return page(titre, desc, f'{BASE}/{sl}/defense-par-poste', corps + f'<p>{liens_saison(comp, L)}</p>', None, L=L,
                fil=[(COMPS[comp][0], f'{B}/{sl}'), (tx(L, 'Défense par poste', 'Defence by position'), f'{B}/{sl}/defense-par-poste')])


if __name__ == '__main__':   # 940 : à la fin (les pages des nouveautés sont définies plus haut)
    sys.exit(main())
