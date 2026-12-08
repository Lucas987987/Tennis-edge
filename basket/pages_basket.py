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

Les pages partent au coffre R2 (site/algo/basket/…), jamais au dépôt ; seules les pages qui ont changé sont renvoyées
(empreintes gardées au coffre privé, prive/basket/pages.json). Aucune cote, aucun conseil.

Usage : python basket/pages_basket.py [dossier brut] [--sortie DOSSIER] [--suivi FICHIER] [--libre FICHIER]
  avec les clés R2 : lit le suivi et la version libre au coffre et y envoie les pages ;
  --sortie : écrit les pages dans DOSSIER (basket/match/….html, sitemap-basket.xml) — essais, jamais dans le dépôt.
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

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://gamesetalgo.com'
BASE = '/basket'
PREFIXE = 'site/algo/'                         # coffre R2 : site/algo/basket/…, site/algo/sitemap-basket.xml
CLE_SUIVI = 'site/algo/basket_suivi.json'
CLE_LIBRE = 'site/algo/basket_libre.json'
CLE_ETAT = 'prive/basket/pages.json'           # empreintes des pages déjà envoyées (rien n'est renvoyé sans changement)
SITEMAP = 'sitemap-basket.xml'
LANCEMENT = '2026-12-08'                       # le suivi des % publiés commence là (basket/previsions.py)
COMPS = {'E': ('EuroLeague', 'euroleague'), 'U': ('EuroCup', 'eurocup')}
CHAMPS_VENIR = ('id', 'comp', 'date', 'heure', 'tour', 'debut', 'dom', 'ext', 'offert')   # tout ce qu'une page à venir peut lire
PLAFOND_INDEXNOW = 2000                        # 775 : adresses signalées à IndexNow par passage, au plus (un seul envoi)
EN_VUE = 5                                     # 775 : joueurs les plus utilisés cités sur une page de match à venir
DERNIERS = 5                                   # derniers résultats montrés sur une page de match à venir
PRINCIPAUX = 14                                # joueurs listés sur une page d'équipe
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
MOIS_EN = {m: i + 1 for i, m in enumerate(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'))}
TOURS = {'RS': 'saison régulière', 'TS': 'Top 16', 'PI': 'barrages', 'PO': 'quarts de finale', 'FF': 'Final Four',
         '8F': 'huitièmes de finale', '4F': 'quarts de finale', '2F': 'demi-finales', 'Final': 'finale'}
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


def nb(x, n=1):
    """Nombre à la française : 12,3."""
    return f"{x:.{n}f}".replace('.', ',')


def rang_fr(r):
    return f"{r}{'er' if r == 1 else 'e'}"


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
                 'dom': r['homecode'], 'ext': r['awaycode'], 'nom_dom': nom_equipe(r.get('hometeam') or r['homecode']),
                 'nom_ext': nom_equipe(r.get('awayteam') or r['awaycode']), 'pd': pd_, 'pe': pe, 'quarts': None, 'joueurs': {}}
            fe = (d.get('feuilles') or {}).get(str(num)) or {}
            for eq in fe.get('Stats') or []:
                for p in eq.get('PlayersStats') or []:
                    mn, pid, code = minutes(p.get('Minutes')), str(p.get('Player_ID') or '').strip(), p.get('Team')
                    if mn <= 0 or not pid or code not in (m['dom'], m['ext']):
                        continue
                    v = {'min': mn}
                    for k, off in STATS:
                        try:
                            v[k] = float(p.get(off) or 0)
                        except (TypeError, ValueError):
                            v[k] = 0.0
                    m['joueurs'].setdefault(code, []).append({'pid': pid, 'nom': nom_joueur(p.get('Player')), 'v': v})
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
                'dom': str(dom['code']), 'ext': str(ext['code']), 'nom_dom': nom_equipe(dom.get('nom') or dom['code']),
                'nom_ext': nom_equipe(ext.get('nom') or ext['code']), 'offert': x.get('offert') is True}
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
        for code, nom, pf, pc in ((m['dom'], m['nom_dom'], m['pd'], m['pe']), (m['ext'], m['nom_ext'], m['pe'], m['pd'])):
            x = E.setdefault((m['comp'], code), {'comp': m['comp'], 'code': code, 'nom': nom, 'v': 0, 'd': 0, 'pour': 0,
                                                'contre': 0, 'matchs': [], 'venir': [], 'rang': None})
            x['nom'] = nom                                       # le nom le plus récent (les parrains changent)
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
        s = COMPS[x['comp']][1] + '-' + (slug(x['nom'], 70) or x['code'].lower())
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
th,td{padding:5px 8px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}th{color:var(--dim);font-weight:600}
th:first-child,td:first-child{text-align:left}td.n{white-space:normal}
.kpi{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.kpi div{flex:1 1 90px;background:rgba(255,255,255,.06);border:1px solid var(--line);border-radius:12px;padding:8px 10px}
.kpi b{display:block;font-size:1.15rem}.kpi span{font-size:.78rem;color:var(--dim)}
.cta{display:inline-block;margin-top:8px;background:var(--ball);color:#141225;font-weight:600;padding:9px 15px;border-radius:18px;text-decoration:none}
footer{color:var(--dim);font-size:.8rem;margin-top:24px}.fil{color:var(--dim);font-size:.82rem;margin:0 0 4px}.fil a{color:var(--dim)}"""
MENTION_JEU = ("Ce site ne donne aucun conseil de pari. Les paris sportifs sont interdits aux mineurs ; jouer comporte des "
               "risques : 09 74 75 13 13 (appel non surtaxé).")   # 764 : la mention jeu responsable des pages du tennis
APPEL = "Le % de l'algo et les stats attendues de chaque joueur sur gamesetalgo.com/basket"
PIED = ("Résultats et feuilles de match : données officielles de l'EuroLeague et de l'EuroCup. Game Set Algo publie ses "
        "calculs avant chaque match et les compare ensuite au résultat. " + MENTION_JEU)



def fil_ariane(etapes):
    """775 : fil d'Ariane — [(nom, chemin)] après « Game Set Algo › Basket » ; la dernière étape est la page elle-même.
    → (le fil visible, les données structurées BreadcrumbList)."""
    tout = [('Game Set Algo', '/'), ('Basket', BASE)] + list(etapes)
    visible = ' › '.join(f'<a href="{e(c)}">{e(n)}</a>' for n, c in tout[:-1]) + f' › <span>{e(tout[-1][0])}</span>'
    ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': n, 'item': SITE + c} for i, (n, c) in enumerate(tout, 1)]}
    return f'<nav class="fil" aria-label="Fil d\'Ariane">{visible}</nav>', ld


def page(titre, desc, chemin, corps, ld=None, indexer=True, fil=None, og='article'):
    visible, ld_fil = fil_ariane(fil) if fil else ('', None)
    lds = ''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace('</', '<\\/') + '</script>'
                  for x in list(ld or []) + ([ld_fil] if ld_fil else []))
    nav = (f'<a href="{BASE}">Pronostics basket du jour</a> · <a href="{BASE}/{COMPS["E"][1]}">EuroLeague</a> · '
           f'<a href="{BASE}/{COMPS["U"][1]}">EuroCup</a> · <a href="{BASE}/matchs">Matchs</a> · <a href="{BASE}/equipes">Équipes</a>'
           f' · <a href="{BASE}/joueurs">Joueurs</a> · <a href="/">Tennis</a>')
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{SITE}{e(chemin)}">
{'' if indexer else '<meta name="robots" content="noindex, follow">'}<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{SITE}{e(chemin)}"><meta property="og:type" content="{og}">
<meta property="og:site_name" content="Game Set Algo"><meta property="og:locale" content="fr_FR"><meta property="og:image" content="{SITE}/partage.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">{lds}
<style>{CSS}</style></head><body><div class="w">
<header><img src="/mascotte/logo.svg" alt="" width="30" height="30"><a href="{BASE}">Game Set Algo · basket</a></header>
{visible}{corps}
<footer><p>{nav}</p><p>{e(PIED)}</p></footer>
</div></body></html>
"""


def bloc_appel(offert=False):
    plus = ('<p><small>Ce match est offert aujourd\'hui : il est ouvert à tous.</small></p>' if offert
            else '<p><small>Avec l\'accès Plus ; deux matchs sont offerts chaque jour.</small></p>')
    return f'<a class="cta" href="{BASE}">{e(APPEL)}</a>{plus}'


def lien_equipe(E, comp, code, nom=None):
    x = E.get((comp, code))
    return f'<a href="{BASE}/equipe/{x["slug"]}">{e(x["nom"])}</a>' if x else e(nom or code)


def lien_joueur(J, pid, nom=None):
    j = J.get(pid)
    return f'<a href="{BASE}/joueur/{j["slug"]}">{e(j["nom"])}</a>' if j else e(nom or '')


def ligne_resultat(m, code, E, avec_date=True):
    """« V 92-85 contre Real Madrid (22 octobre 2026) » vu de l'équipe code, avec le lien du match."""
    dom = code == m['dom']
    pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
    adv = lien_equipe(E, m['comp'], m['ext'] if dom else m['dom'], m['nom_ext'] if dom else m['nom_dom'])
    v = '<b class="ok">V</b>' if pf > pc else '<b class="ko">D</b>'
    return (f'{v} <a href="{BASE}/match/{m["id"]}">{pf}-{pc}</a> {"contre" if dom else "chez"} {adv}'
            + (f' <small>({e(jour_fr(m["date"]))})</small>' if avec_date else ''))


def ligne_classement(x):
    if not x or not x.get('rang'):
        return ''
    return (f"{rang_fr(x['rang'])} sur {x['sur']} ({e(x['groupe'])}) · {pluriel(x['cv'], 'victoire')}, {pluriel(x['cd'], 'défaite')}")


def evenement(m, E):
    """Données structurées d'un match (schema.org SportsEvent) : rien d'autre que l'affiche, la date et, joué, le score."""
    comp = COMPS[m['comp']][0]
    eqs = []
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        x = {'@type': 'SportsTeam', 'name': nom}
        if (m['comp'], code) in E:
            x['url'] = f"{SITE}{BASE}/equipe/{E[(m['comp'], code)]['slug']}"
        eqs.append(x)
    debut = debut_iso(m['date'], m['heure'])
    return {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{m['nom_dom']} – {m['nom_ext']}",
            'sport': 'Basketball', 'startDate': debut, 'endDate': debut, 'homeTeam': eqs[0], 'awayTeam': eqs[1],
            'competitor': eqs, 'performer': eqs, 'url': f"{SITE}{BASE}/match/{m['id']}",
            'eventStatus': 'https://schema.org/EventScheduled',
            'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
            'image': [SITE + '/partage.png'], 'location': {'@type': 'Place', 'name': f"{comp} · {m['nom_dom']}"},
            'superEvent': {'@type': 'SportsEvent', 'name': f"{comp} {saison_fr(m['saison'])}"}}


# ------------------------------------------------------------------------------------------------- pages
def page_match(m, E, J, p_publie=None):
    """Un match JOUÉ : résultat, quart-temps, % publié avant le match (s'il a été suivi) et verdict, feuille de match."""
    comp = COMPS[m['comp']][0]
    dom_gagne = m['pd'] > m['pe']
    gagnant, perdant = (m['nom_dom'], m['nom_ext']) if dom_gagne else (m['nom_ext'], m['nom_dom'])
    sc = f"{max(m['pd'], m['pe'])}-{min(m['pd'], m['pe'])}"
    quand = quand_fr(m['date'], m['heure'])
    sous = ' · '.join(x for x in (comp, tour_fr(m['tour'], m['groupe']), quand) if x)
    algo, d_algo = '', ''
    if p_publie is not None:
        fav_dom = p_publie >= 50
        fav, pct = (m['nom_dom'] if fav_dom else m['nom_ext']), round(p_publie if fav_dom else 100 - p_publie)
        bon = fav_dom == dom_gagne
        verdict = '<span class="ok">✅ l\'algo a vu juste</span>' if bon else '<span class="ko">❌ l\'algo s\'est trompé</span>'
        algo = (f'<p><b>L\'algo avant le match :</b> {e(fav)} gagnant à {pct} % — {verdict}.</p><p><small>Ce % a été publié avant '
                f'le match, figé, puis comparé au résultat : tous les matchs comptent, erreurs comprises.</small></p>')
        d_algo = f" L'algo donnait {fav} gagnant à {pct} % avant le match : {'vu juste' if bon else 'manqué'}."
    quarts = ''
    if m.get('quarts'):
        a, b = m['quarts']
        noms = [f"QT{i + 1}" if i < 4 else f"Prol. {i - 3}" for i in range(len(a))]
        quarts = ('<table><tr><th>Équipe</th>' + ''.join(f'<th>{n}</th>' for n in noms) + '<th>Total</th></tr>'
                  + ''.join(f'<tr><td>{e(n)}</td>' + ''.join(f'<td>{x}</td>' for x in L) + f'<td><b>{t}</b></td></tr>'
                            for n, L, t in ((m['nom_dom'], a, m['pd']), (m['nom_ext'], b, m['pe']))) + '</table>')
    feuilles = ''
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        L = sorted(m['joueurs'].get(code, []), key=lambda p: (-p['v']['min'], p['nom']))
        if not L:
            continue
        lignes = ''.join(f"<tr><td class=\"n\">{lien_joueur(J, p['pid'], p['nom'])}</td><td>{round(p['v']['min'])}</td><td><b>{p['v']['pts']:.0f}</b></td>"
                         f"<td>{p['v']['reb']:.0f}</td><td>{p['v']['pd']:.0f}</td><td>{p['v']['eval']:.0f}</td></tr>" for p in L)
        feuilles += (f'<div class="panel"><h2>{lien_equipe(E, m["comp"], code, nom)}</h2><table><tr><th>Joueur</th><th>Min</th><th>Pts</th>'
                     f'<th>Reb</th><th>Passes</th><th>Éval</th></tr>{lignes}</table></div>')
    quoi = "résultat et pronostic de l'algo" if p_publie is not None else 'résultat et statistiques'   # 775 : jamais « pronostic » sans % publié
    corps = f"""<h1>{e(m['nom_dom'])} – {e(m['nom_ext'])} : {quoi}</h1>
<p class="sub">{e(sous)}</p>
<div class="panel"><p class="sc">{e(m['nom_dom'])} {m['pd']} – {m['pe']} {e(m['nom_ext'])}</p>
<p><b>Résultat :</b> {e(gagnant)} bat {e(perdant)} {sc}.</p>{quarts}{algo}</div>
<p>Les équipes : {lien_equipe(E, m['comp'], m['dom'], m['nom_dom'])} · {lien_equipe(E, m['comp'], m['ext'], m['nom_ext'])} · <a href="{BASE}/{COMPS[m['comp']][1]}">{comp} : matchs et classement</a></p>
{feuilles}<div class="panel"><p>Avant chaque match d'EuroLeague et d'EuroCup :</p>{bloc_appel()}</div>"""
    titre = f"{m['nom_dom']} – {m['nom_ext']} ({m['pd']}-{m['pe']}) : {quoi} · {comp}"
    desc = f"{comp}, {jour_fr(m['date'])} : {gagnant} bat {perdant} {sc}.{d_algo} La feuille de match, joueur par joueur."
    ld = evenement(m, E)
    ld['description'] = desc
    return page(titre, desc, f"{BASE}/match/{m['id']}", corps, [ld],
                fil=[(comp, f"{BASE}/{COMPS[m['comp']][1]}"), (f"{m['nom_dom']} – {m['nom_ext']}", f"{BASE}/match/{m['id']}")])


def page_a_venir(m, E, J=None):
    """Un match À VENIR (même adresse que sa future page de résultat) : l'affiche, la date, l'heure, le classement et
    les derniers résultats des deux équipes, et le renvoi vers /basket. Ne reçoit que l'affiche (affiche()) : ni %, ni
    favori, ni score attendu."""
    comp = COMPS[m['comp']][0]
    quand = quand_fr(m['date'], m['heure'])
    sous = ' · '.join(x for x in (comp, tour_fr(m['tour'], m.get('groupe')), quand + (' (heure française)' if heure_de(m['heure']) else '')) if x)
    blocs = ''
    for code, nom in ((m['dom'], m['nom_dom']), (m['ext'], m['nom_ext'])):
        x = E.get((m['comp'], code))
        cl = ligne_classement(x)
        der = [mm for mm in (x['matchs'] if x else []) if mm['date'] < m['date']][-DERNIERS:][::-1]
        res = ''.join(f'<li>{ligne_resultat(mm, code, E)}</li>' for mm in der)
        # 775 : les joueurs les plus utilisés de la saison (feuilles officielles des matchs JOUÉS) — des noms et des liens,
        # aucun chiffre, rien de la prévision
        vus = ' · '.join(lien_joueur(J, j['pid']) for j, _ in joueurs_equipe(J or {}, (m['comp'], code))[:EN_VUE])
        blocs += (f'<div class="panel"><h2>{lien_equipe(E, m["comp"], code, nom)}</h2>'
                  + (f'<p>Classement : {cl}</p>' if cl else '')
                  + (f'<p>Ses derniers résultats :</p><ul class="l">{res}</ul>' if res else '<p><small>Pas encore de match cette saison.</small></p>')
                  + (f'<p>Ses joueurs les plus utilisés cette saison : {vus}</p>' if vus else '')
                  + '</div>')
    deja = [mm for mm in (E.get((m['comp'], m['dom'])) or {}).get('matchs', []) if {mm['dom'], mm['ext']} == {m['dom'], m['ext']}]
    face = ''
    if deja:
        face = ('<div class="panel"><h2>Déjà joué cette saison</h2><ul class="l">'
                + ''.join(f'<li><a href="{BASE}/match/{mm["id"]}">{e(mm["nom_dom"])} {mm["pd"]}-{mm["pe"]} {e(mm["nom_ext"])}</a> '
                          f'<small>({e(jour_fr(mm["date"]))})</small></li>' for mm in deja[::-1]) + '</ul></div>')
    hub = f"{BASE}/{COMPS[m['comp']][1]}"
    corps = f"""<h1>{e(m['nom_dom'])} – {e(m['nom_ext'])} : pronostic {comp} du {e(jour_fr(m['date']))}</h1>
<p class="sub">{e(sous)}</p>
<div class="panel"><h2>Qui va gagner ?</h2><p>Le pronostic de l'algo pour ce match est calculé à partir des feuilles de match officielles. Il est publié avant le début, puis jugé ici après le match : le résultat, et si l'algo a vu juste.</p>
{bloc_appel(m.get('offert') is True)}</div>
{blocs}{face}<p><a href="{hub}">Pronostics {comp}</a> · <a href="{BASE}/matchs">Tous les matchs</a></p>"""
    titre = f"{m['nom_dom']} – {m['nom_ext']} : pronostic {comp} du {jour_fr(m['date'])}"
    desc = (f"{comp}, {quand} : {m['nom_dom']} reçoit {m['nom_ext']}. Classement et derniers résultats des deux équipes ; "
            f"le pronostic de l'algorithme est publié avant le match sur gamesetalgo.com/basket.")
    ld = evenement(m, E)
    ld['description'] = desc
    return page(titre, desc, f"{BASE}/match/{m['id']}", corps, [ld],
                fil=[(comp, hub), (f"{m['nom_dom']} – {m['nom_ext']}", f"{BASE}/match/{m['id']}")])


def joueurs_equipe(J, cle):
    """Les joueurs d'une équipe (leurs matchs sous ce maillot), du plus utilisé au moins utilisé."""
    out = []
    for j in J.values():
        L = [x for x in j['lignes'] if (x[0]['comp'], x[1]) == cle]
        if L:
            out.append((j, moyennes(L)))
    out.sort(key=lambda x: (-x[1]['min'] * x[1]['n'], x[0]['nom']))
    return out


def page_equipe(x, E, J):
    comp = COMPS[x['comp']][0]
    n = x['v'] + x['d']
    sa = saison_fr(x['matchs'][0]['saison'])
    cl = ligne_classement(x)
    kpi = (f'<div class="kpi"><div><b>{x["v"]} – {x["d"]}</b><span>victoires – défaites</span></div>'
           + (f'<div><b>{rang_fr(x["rang"])}</b><span>{e(x["groupe"])}</span></div>' if x.get('rang') else '')
           + f'<div><b>{nb(x["pour"] / n)}</b><span>points marqués par match</span></div>'
           f'<div><b>{nb(x["contre"] / n)}</b><span>points encaissés par match</span></div></div>')
    venir = ''
    if x['venir']:
        venir = ('<div class="panel"><h2>Prochains matchs</h2><ul class="l">' + ''.join(
            f'<li><a href="{BASE}/match/{m["id"]}">{e(m["nom_dom"])} – {e(m["nom_ext"])} : pronostic</a> <small>({e(quand_fr(m["date"], m["heure"]))})</small></li>'
            for m in x['venir']) + f'</ul>{bloc_appel()}</div>')
    res = ''.join(f'<li>{ligne_resultat(m, x["code"], E)}</li>' for m in x['matchs'][::-1])
    eff = joueurs_equipe(J, (x['comp'], x['code']))[:PRINCIPAUX]
    lignes = ''.join(f'<tr><td class="n">{lien_joueur(J, j["pid"])}</td><td>{m["n"]}</td><td>{nb(m["min"])}</td><td><b>{nb(m["pts"])}</b></td>'
                     f'<td>{nb(m["reb"])}</td><td>{nb(m["pd"])}</td><td>{nb(m["eval"])}</td></tr>' for j, m in eff)
    effectif = (f'<div class="panel"><h2>Joueurs principaux</h2><p><small>Moyennes réelles par match cette saison.</small></p><table><tr><th>Joueur</th><th>Matchs</th>'
                f'<th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th><th>Éval</th></tr>{lignes}</table></div>') if eff else ''
    hub = f"{BASE}/{COMPS[x['comp']][1]}"
    corps = f"""<h1>{e(x['nom'])} : pronostics et résultats {comp} {sa}</h1>
<p class="sub">{e(comp)} · saison {sa}</p>
<div class="panel"><h2>Bilan de la saison</h2>{kpi}{f'<p>Classement : {cl}</p>' if cl else ''}</div>
{venir}{effectif}<div class="panel"><h2>Matchs de la saison</h2><ul class="l">{res}</ul></div>
<p><a href="{hub}">Pronostics {comp}</a> · <a href="{BASE}/equipes">Toutes les équipes</a></p>"""
    titre = f"{x['nom']} : pronostics et résultats {comp} {sa}"
    desc = (f"{x['nom']} en {comp} {sa} : {pluriel(x['v'], 'victoire')}, {pluriel(x['d'], 'défaite')}"
            + (f", {rang_fr(x['rang'])} ({x['groupe']})" if x.get('rang') else '')
            + f", {nb(x['pour'] / n)} points marqués par match. Prochains matchs, résultats et joueurs.")
    ld = [{'@context': 'https://schema.org', '@type': 'SportsTeam', 'name': x['nom'], 'sport': 'Basketball',
           'url': f"{SITE}{BASE}/equipe/{x['slug']}", 'memberOf': {'@type': 'SportsOrganization', 'name': comp},
           'athlete': [{'@type': 'Person', 'name': j['nom'], 'url': f"{SITE}{BASE}/joueur/{j['slug']}"} for j, _ in eff]}]
    return page(titre, desc, f"{BASE}/equipe/{x['slug']}", corps, ld, og='website',
                fil=[(comp, hub), (x['nom'], f"{BASE}/equipe/{x['slug']}")])


def page_joueur(j, E, J):
    moy = moyennes(j['lignes'])
    eq = E.get(j['equipe'])
    comp = COMPS[j['equipe'][0]][0]
    sa = saison_fr(j['lignes'][0][0]['saison'])
    nom_eq = eq['nom'] if eq else j['equipe'][1]

    def pct(v):
        return nb(v) + ' %' if v is not None else '–'
    kpi = ('<div class="kpi">' + ''.join(f'<div><b>{v}</b><span>{l}</span></div>' for v, l in (
        (moy['n'], 'matchs joués'), (nb(moy['min']), 'minutes'), (nb(moy['pts']), 'points'), (nb(moy['reb']), 'rebonds'),
        (nb(moy['pd']), 'passes décisives'), (nb(moy['eval']), 'évaluation'))) + '</div>')
    detail = ('<table><tr><th>Par match</th><th>Moyenne</th></tr>' + ''.join(f'<tr><td>{l}</td><td>{v}</td></tr>' for l, v in (
        ('Interceptions', nb(moy['int'])), ('Contres', nb(moy['ctr'])), ('Balles perdues', nb(moy['bp'])),
        ('Rebonds offensifs', nb(moy['ro'])), ('Rebonds défensifs', nb(moy['rd'])),
        ('Tirs à 2 points', f"{nb(moy['t2r'])} sur {nb(moy['t2t'])} ({pct(moy['p2'])})"),
        ('Tirs à 3 points', f"{nb(moy['t3r'])} sur {nb(moy['t3t'])} ({pct(moy['p3'])})"),
        ('Lancers francs', f"{nb(moy['lfr'])} sur {nb(moy['lft'])} ({pct(moy['plf'])})"))) + '</table>')
    lignes = ''
    for m, code, v in j['lignes'][::-1]:
        dom = code == m['dom']
        pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
        adv = lien_equipe(E, m['comp'], m['ext'] if dom else m['dom'], m['nom_ext'] if dom else m['nom_dom'])
        lignes += (f'<tr><td class="n">{m["date"].day:02d}/{m["date"].month:02d} · {"contre" if dom else "chez"} {adv} · '
                   f'<a href="{BASE}/match/{m["id"]}"><span class="{"ok" if pf > pc else "ko"}">{"V" if pf > pc else "D"}</span> {pf}-{pc}</a></td>'
                   f'<td>{round(v["min"])}</td><td><b>{v["pts"]:.0f}</b></td><td>{v["reb"]:.0f}</td><td>{v["pd"]:.0f}</td><td>{v["eval"]:.0f}</td></tr>')
    # 775 : le prochain match de son équipe (l'affiche seulement), vers sa page
    suite = (eq or {}).get('venir') or []
    prochain = (f'<p>Prochain match : <a href="{BASE}/match/{suite[0]["id"]}">{e(suite[0]["nom_dom"])} – {e(suite[0]["nom_ext"])}</a> '
                f'<small>({e(quand_fr(suite[0]["date"], suite[0]["heure"]))})</small></p>') if suite else ''
    corps = f"""<h1>{e(j['nom'])} : statistiques {comp} {sa}</h1>
<p class="sub">{lien_equipe(E, j['equipe'][0], j['equipe'][1])} · {e(comp)} · saison {sa}</p>
<div class="panel"><h2>Moyennes réelles par match</h2>{kpi}{detail}</div>
<div class="panel"><h2>Ses matchs</h2><table><tr><th>Match</th><th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th><th>Éval</th></tr>{lignes}</table></div>
<div class="panel">{prochain}<p>Avant chaque match de {e(nom_eq)} :</p>{bloc_appel()}</div>
<p>{lien_equipe(E, j['equipe'][0], j['equipe'][1])} · <a href="{BASE}/joueurs">Tous les joueurs</a></p>"""
    titre = f"{j['nom']} : statistiques {comp} {sa}"
    if len(titre) + len(nom_eq) + 3 <= 65:                        # le club dans le titre s'il tient sans être coupé par Google
        titre += f" ({nom_eq})"
    desc = (f"{j['nom']} ({nom_eq}, {comp} {sa}) : {nb(moy['pts'])} points, {nb(moy['reb'])} rebonds et {nb(moy['pd'])} passes "
            f"décisives de moyenne en {pluriel(moy['n'], 'match')}. Ses statistiques match par match.")
    ld = [{'@context': 'https://schema.org', '@type': 'Person', 'name': j['nom'], 'url': f"{SITE}{BASE}/joueur/{j['slug']}",
           'jobTitle': 'Joueur de basket', 'memberOf': {'@type': 'SportsTeam', 'name': nom_eq,
                                                       **({'url': f"{SITE}{BASE}/equipe/{eq['slug']}"} if eq else {})}}]
    return page(titre, desc, f"{BASE}/joueur/{j['slug']}", corps, ld, og='profile',
                fil=([(nom_eq, f"{BASE}/equipe/{eq['slug']}")] if eq else [('Joueurs', f'{BASE}/joueurs')])
                + [(j['nom'], f"{BASE}/joueur/{j['slug']}")])


def classements(E, comp):
    """Les classements d'une compétition, groupe par groupe (un tableau par groupe), chaque équipe vers sa page."""
    nom, out = COMPS[comp][0], ''
    groupes = {}
    for x in E.values():
        if x['comp'] == comp:
            groupes.setdefault(x.get('cle_groupe') or ('', ''), []).append(x)
    for g in sorted(groupes):
        L = sorted(groupes[g], key=lambda x: (x.get('rang') or 99, x['nom']))
        titre = nom + (' · ' + L[0]['groupe'] if L[0].get('rang') else '')
        lignes = ''.join(f'<tr><td class="n">{(str(x["rang"]) + ". ") if x.get("rang") else ""}<a href="{BASE}/equipe/{x["slug"]}">{e(x["nom"])}</a></td>'
                         f'<td>{x["v"]}</td><td>{x["d"]}</td><td>{nb(x["pour"] / (x["v"] + x["d"]))}</td><td>{nb(x["contre"] / (x["v"] + x["d"]))}</td></tr>' for x in L)
        out += (f'<div class="panel"><h2>{e(titre)}</h2><table><tr><th>Équipe</th><th>V</th><th>D</th><th>Pts marqués</th>'
                f'<th>Pts encaissés</th></tr>{lignes}</table></div>')
    return out


def ligne_venir(m, avec_comp=True):
    """Un match à venir dans une liste : l'affiche, la date et l'heure — rien d'autre."""
    quand = e(quand_fr(m["date"], m["heure"]))
    return (f'<li><a href="{BASE}/match/{m["id"]}">{e(m["nom_dom"])} – {e(m["nom_ext"])} : pronostic</a> '
            f'<small>({(COMPS[m["comp"]][0] + " · ") if avec_comp else ""}{quand})</small></li>')


def ligne_joue(m):
    return (f'<li><a href="{BASE}/match/{m["id"]}">{e(m["nom_dom"])} {m["pd"]}-{m["pe"]} {e(m["nom_ext"])}</a> '
            f'<small>({e(jour_fr(m["date"]))})</small></li>')


def index_equipes(E, saison):
    corps = f'<h1>Basket : équipes et classements d\'EuroLeague et d\'EuroCup {saison_fr(saison)}</h1><p class="sub">Saison {saison_fr(saison)} · classements et bilans</p>'
    for comp in COMPS:
        corps += classements(E, comp)
    corps += f'<div class="panel">{bloc_appel()}</div>'
    return page(f"Basket : équipes et classements EuroLeague et EuroCup {saison_fr(saison)}",
                f"Les équipes d'EuroLeague et d'EuroCup {saison_fr(saison)} : classement, bilan, points marqués et encaissés, joueurs.",
                f'{BASE}/equipes', corps, og='website', fil=[('Équipes', f'{BASE}/equipes')])


def page_competition(comp, joues, venir, E, saison, auj):
    """775 : la page d'une compétition (/basket/euroleague, /basket/eurocup) — les matchs à venir (l'affiche seulement),
    le classement, les derniers résultats. Aucun %, aucun favori."""
    nom, sl = COMPS[comp]
    sa = saison_fr(saison)
    V = [m for m in venir if m['comp'] == comp]
    R = [m for m in joues if m['comp'] == comp][::-1]
    corps = (f'<h1>Pronostics {nom} {sa} : matchs, classement et résultats</h1><p class="sub">Basket · saison {sa}</p>'
             f'<div class="panel"><p>Avant chaque match d\'{nom}, l\'algorithme de Game Set Algo publie son pronostic : le % de victoire '
             f'de chaque équipe, le score attendu et les statistiques attendues de chaque joueur. Après le match, la page garde le '
             f'résultat et dit si l\'algo a vu juste.</p>{bloc_appel()}</div>')
    if V:
        du_jour = [m for m in V if m['date'] == auj]
        if du_jour:
            corps += f'<div class="panel"><h2>Aujourd\'hui en {nom}</h2><ul class="l">' + ''.join(ligne_venir(m, False) for m in du_jour) + '</ul></div>'
        suite = [m for m in V if m['date'] != auj]
        if suite:
            corps += f'<div class="panel"><h2>Matchs à venir</h2><ul class="l">' + ''.join(ligne_venir(m, False) for m in suite) + '</ul></div>'
    corps += classements(E, comp)
    if R:
        corps += ('<div class="panel"><h2>Derniers résultats</h2><ul class="l">' + ''.join(ligne_joue(m) for m in R[:12])
                  + f'</ul><p><a href="{BASE}/matchs">Tous les matchs et résultats</a></p></div>')
    autre = next(c for c in COMPS if c != comp)
    corps += (f'<p><a href="{BASE}/{COMPS[autre][1]}">Pronostics {COMPS[autre][0]}</a> · <a href="{BASE}/equipes">Équipes</a> · '
              f'<a href="{BASE}/joueurs">Joueurs</a></p>')
    titre = f"Pronostics {nom} {sa} : matchs, classement et résultats · basket"
    desc = (f"Pronostics {nom} {sa} par algorithme : les matchs à venir, le classement et les résultats. Le pronostic de l'algo "
            f"est publié avant chaque match, puis comparé au résultat.")
    ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': titre, 'description': desc, 'url': f'{SITE}{BASE}/{sl}',
           'inLanguage': 'fr', 'about': {'@type': 'SportsOrganization', 'name': nom, 'sport': 'Basketball'}}]
    return page(titre, desc, f'{BASE}/{sl}', corps, ld, og='website', fil=[(nom, f'{BASE}/{sl}')])


def index_matchs(joues, venir, saison, auj=None):
    corps = (f'<h1>Pronostics basket : les matchs d\'EuroLeague et d\'EuroCup {saison_fr(saison)}</h1><p class="sub">Saison {saison_fr(saison)} · '
             f'<a href="{BASE}/{COMPS["E"][1]}">EuroLeague</a> · <a href="{BASE}/{COMPS["U"][1]}">EuroCup</a></p>')
    # 775 : les matchs du jour en tête (à venir : l'affiche seulement ; joués : le score)
    du_jour = [m for m in venir if m['date'] == auj]
    finis = [m for m in joues if m['date'] == auj]
    if du_jour or finis:
        corps += ('<div class="panel"><h2>Les matchs du jour</h2><ul class="l">' + ''.join(ligne_venir(m) for m in du_jour)
                  + ''.join(ligne_joue(m) for m in finis) + f'</ul>{bloc_appel()}</div>')
    suite = [m for m in venir if m['date'] != auj]
    if suite:
        corps += ('<div class="panel"><h2>À venir</h2><ul class="l">' + ''.join(ligne_venir(m) for m in suite)
                  + f'</ul>{"" if du_jour or finis else bloc_appel()}</div>')
    for comp, (nom, _) in COMPS.items():
        L = [m for m in joues if m['comp'] == comp][::-1]
        if L:
            corps += f'<div class="panel"><h2>{nom} · résultats</h2><ul class="l">' + ''.join(ligne_joue(m) for m in L) + '</ul></div>'
    return page(f"Pronostics basket : matchs et résultats EuroLeague et EuroCup {saison_fr(saison)}",
                f"Tous les matchs d'EuroLeague et d'EuroCup {saison_fr(saison)} : les matchs du jour et à venir avec le pronostic de l'algo, les résultats et la feuille de chaque match.",
                f'{BASE}/matchs', corps, og='website', fil=[('Matchs', f'{BASE}/matchs')])


def index_joueurs(E, J, saison):
    corps = f'<h1>Basket : joueurs et statistiques d\'EuroLeague et d\'EuroCup {saison_fr(saison)}</h1><p class="sub">Saison {saison_fr(saison)} · moyennes réelles</p>'
    par = {}
    for j in J.values():
        par.setdefault(j['equipe'], []).append(j)
    for cle in sorted(par, key=lambda k: (k[0], (E.get(k) or {}).get('nom', k[1]))):
        L = sorted(par[cle], key=lambda j: j['nom'])
        corps += (f'<div class="panel"><h2>{lien_equipe(E, cle[0], cle[1])} <small>· {COMPS[cle[0]][0]}</small></h2><p>'
                  + ' · '.join(f'<a href="{BASE}/joueur/{j["slug"]}">{e(j["nom"])}</a>' for j in L) + '</p></div>')
    return page(f"Basket : joueurs et statistiques EuroLeague et EuroCup {saison_fr(saison)}",
                f"Les joueurs d'EuroLeague et d'EuroCup {saison_fr(saison)}, équipe par équipe : leurs moyennes réelles et leurs matchs.",
                f'{BASE}/joueurs', corps, og='website', fil=[('Joueurs', f'{BASE}/joueurs')])


def sitemap(chemins):
    l = ''.join(f"  <url><loc>{e(SITE + c)}</loc><lastmod>{d}</lastmod></url>\n" for c, d in chemins)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{l}</urlset>\n'


# ------------------------------------------------------------------------------------------------- assemblage
def generer(brut, suivi=None, libre=None, aujourd_hui=None):
    """{chemin relatif (« basket/match/e2026-17.html », « sitemap-basket.xml »): texte} pour la saison en cours."""
    auj = aujourd_hui or dt.datetime.now(dt.timezone.utc).date()
    saison = saison_en_cours(auj)
    joues = charger(brut, saison)
    if not joues and not glob.glob(os.path.join(brut, f'[EU]{saison}.json.gz')):
        return {}
    venir = a_venir(libre, joues, saison)
    E = equipes_de(joues, venir)
    J = joueurs_de(joues)
    P = publies(suivi, joues)
    pages, plan = {}, []
    jour = auj.isoformat()

    def poser(chemin, texte, maj):
        pages[chemin[1:] + '.html'] = texte
        plan.append((chemin, maj))
    poser(f'{BASE}/equipes', index_equipes(E, saison), jour)
    poser(f'{BASE}/matchs', index_matchs(joues, venir, saison, auj), jour)
    for comp, (_, sl) in COMPS.items():                          # 775 : une page par compétition
        if any(x['comp'] == comp for x in E.values()):
            poser(f'{BASE}/{sl}', page_competition(comp, joues, venir, E, saison, auj), jour)
    poser(f'{BASE}/joueurs', index_joueurs(E, J, saison), jour)
    for m in venir:
        poser(f"{BASE}/match/{m['id']}", page_a_venir(m, E, J), jour)
    for m in joues:
        poser(f"{BASE}/match/{m['id']}", page_match(m, E, J, P.get(m['id'])), min(jour, max(m['date'].isoformat(), LANCEMENT)))
    for x in E.values():
        poser(f"{BASE}/equipe/{x['slug']}", page_equipe(x, E, J), min(jour, max(x['matchs'][-1]['date'].isoformat(), LANCEMENT)))
    for j in J.values():
        poser(f"{BASE}/joueur/{j['slug']}", page_joueur(j, E, J), min(jour, max(j['lignes'][-1][0]['date'].isoformat(), LANCEMENT)))
    pages[SITEMAP] = sitemap(plan)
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


def publier(r2, pages, journal=print, aujourd_hui=None, modifiees=None):
    """Envoie au coffre les pages qui ont changé depuis le dernier passage (empreintes au coffre privé).
    775 : l'état garde aussi le JOUR où chaque page a changé pour la dernière fois ; le plan du site est réécrit avec ces
    dates (lastmod exact : une page inchangée garde sa date). modifiees : liste remplie avec les pages envoyées."""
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
    journal(f'Pages du basket : {len(pages)} pages, {envoyees} envoyées au coffre (les autres inchangées).')
    return envoyees


def adresses_indexnow(modifiees, plafond=PLAFOND_INDEXNOW):
    """775 : les adresses publiques des pages envoyées, les plus utiles d'abord (index et compétitions, matchs, équipes,
    joueurs), plafonnées. Jamais le plan du site ni un fichier privé."""
    rang = lambda c: (0 if c.count('/') == 1 else 1 if '/match/' in c else 2 if '/equipe/' in c else 3, c)   # noqa: E731
    pages = sorted({c for c in modifiees if re.fullmatch(r'basket/[a-z0-9/-]+\.html', c)}, key=rang)
    return [f'{SITE}/{c[:-5]}' for c in pages[:max(0, plafond)]]


def signaler_indexnow(modifiees, journal=print, envoyer=None):
    """775 : signale à IndexNow (Bing, Yandex, Seznam, Naver…) les pages nouvelles ou modifiées, avec scripts/indexnow.py
    (même clé, même appel que le tennis) : UN envoi groupé, plafonné. Seulement dans le workflow (INDEXNOW_ACTIF=1),
    jamais depuis les tests ; un échec n'arrête jamais le passage. Google, lui, lit le plan du site."""
    urls = adresses_indexnow(modifiees)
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
    pages = generer(o.brut, suivi, libre)
    if not pages:
        print('Pages du basket : aucune donnée de la saison en cours, rien à faire.')
        return 0
    n = {k: sum(1 for c in pages if c.startswith(f'basket/{k}/')) for k in ('match', 'equipe', 'joueur')}
    print(f"Pages du basket : {n['match']} matchs, {n['equipe']} équipes, {n['joueur']} joueurs, "
          f"{sum(1 for c in pages if c.endswith('.html') and c.count('/') == 1)} index, 1 plan · "
          f"{sum(len(t.encode('utf-8')) for t in pages.values()) // 1024} Ko", flush=True)
    if o.sortie:
        ecrire(pages, o.sortie)
    if r2:
        modifiees = []
        publier(r2, pages, modifiees=modifiees)
        signaler_indexnow(modifiees)
    return 0


if __name__ == '__main__':
    sys.exit(main())
