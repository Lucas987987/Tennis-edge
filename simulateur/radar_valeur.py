#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
radar_valeur.py — LE RADAR DE VALEUR PRIVÉ : tennis, basket, foot (14/12/2026, paquet 984).

PRIVÉ : Telegram privé (TELEGRAM_CHAT_ID) et coffre R2 (prive/radar/) seulement. Jamais le site, jamais le dépôt pour
les prix : dans le dépôt, seulement ce code ; dans le journal GitHub (public), seulement des agrégats sans prix, sans
nom de joueur ou d'équipe et sans nom de book. Aucun conseil : une hypothèse suivie, pas un pari. L'algo n'est pas touché.

LA DEMANDE (Lucas, 14/12/2026)
  « Il faut que l'on arrive à trouver quelque chose qui trouve les meilleurs matchs à jouer », puis « Construis le
  radar ». Trois rejeux du jour disent que la clôture Pinnacle a déjà raison : l'algo ne la bat pas, et les décalages
  d'un joueur ou d'une équipe face à ses cotes ne se retrouvent pas ensuite (tennis, foot). Le radar ne cherche donc
  pas le bon MATCH mais le bon PRIX : un book français qui paie, au même moment, plus que le prix juste de Pinnacle.

RÈGLE ÉCRITE AVANT LE CODE (14/12/2026 — elle ne change plus ; son empreinte est gardée dans chaque signal figé)
  1. MATCHS : à venir, tennis ATP, WTA, Challenger et Grand Chelem en simple (jamais d'ITF, jamais de double) ; basket
     NBA, EuroLeague, EuroCup ; foot : les 7 championnats publiés. Un sport sans prix d'un book français ne donne
     aucun signal (c'est dit, rien n'est inventé).
  2. RELEVÉ : à chaque passage t, pour chaque issue (2 au tennis et au basket ; 1, N, 2 au foot) :
       - le prix PINNACLE de TOUTES les issues, chacun relevé au plus 15 minutes avant t, et relevés à 10 minutes
         d'écart au plus entre eux ;
       - le prix d'un BOOK FRANÇAIS (opérateur agréé ANJ : Tennis_Edge_Lab/books.py, drapeau jouable_fr), relevé au
         plus 10 minutes avant t, et à 10 minutes d'écart au plus du relevé Pinnacle de la même issue.
     p = probabilité JUSTE de Pinnacle, marge retirée par la méthode puissance (celle du Lab : books.fair_close).
     VALEUR ATTENDUE = prix français × p − 1.
  3. SIGNAL si, au même relevé :
       - 2 % ≤ valeur < 8 % (au-delà : surtout des prix erronés ou des issues inversées — leçon de H19) ;
       - 1,30 ≤ prix français ≤ 4,00 (en dessous, la valeur tient dans l'arrondi du prix ; au-dessus, le choix de la
         méthode qui retire la marge pèse plus que la valeur mesurée) ;
       - le match commence dans 5 minutes au moins et 48 heures au plus.
     UN signal par (match, issue) : le PREMIER relevé qui remplit la règle, au book français qui paie le plus.
  4. FIGÉ la première fois dans prive/radar/journal.json : prix français, book, p Pinnacle au signal, valeur, heure du
     relevé, début du match, empreinte de la règle. Jamais modifié, jamais retiré, même si le prix disparaît.
  5. JUGÉ après le début : CLV = prix français pris × p juste de CLÔTURE Pinnacle − 1. C'est la SEULE validation.
     Clôture : le dernier relevé Pinnacle de toutes les issues avant le début, pris au plus 35 minutes avant le
     début (comme la capture) et APRÈS le signal. Sans clôture fiable 7 jours après le début : écarté (compté, dit).
     Le résultat réel (gain pour une mise de 1) est AFFICHÉ quand on le connaît, JAMAIS jugé.
  6. BILAN : par sport, puis par circuit ou compétition, book, tranche de prix (1,30–1,60 · 1,60–2,00 · 2,00–2,50 ·
     2,50–4,00), niveau de valeur (2–3 · 3–4 · 4–6 · 6–8 %) et délai avant le début (< 1 h · 1–6 h · 6–24 h ·
     24–48 h). Par case : n, CLV moyenne, intervalle à 95 % (moyenne ± 1,96 erreur type ; l'erreur type la plus
     prudente des deux : signaux indépendants, ou jours indépendants — deux signaux du même jour se ressemblent).
     VERDICT : « tient » si n ≥ 30 et intervalle entièrement au-dessus de 0 ; « ne tient pas » si n ≥ 30 et
     intervalle entièrement en dessous ; « pas d'écart net » sinon ; RIEN n'est conclu sous 30.
  7. TÉMOIN : regarder des dizaines de cases garantit des « trouvailles » par hasard. Le même bilan est refait dans
     un monde où la case ne compte pas (les CLV sont mélangées entre les signaux du même sport) ; le nombre moyen
     de cases qui « tiennent » par hasard est affiché à côté. Le total d'un sport ne change pas quand on mélange : il
     se lit seul, sur son intervalle ; le témoin dit si les CASES apprennent quelque chose de plus que ce total.
  8. Un signal n'est pas un pari. Tant que le total d'un sport ne « tient » pas (n ≥ 30, intervalle > 0), aucune mise.

REJEU (--rejeu) : la règle appliquée TELLE QUELLE (aucun réglage choisi sur les données : rien à apprendre, donc pas
  de coupe apprentissage / jugement ; le bilan est aussi donné par moitié des dates, pour voir s'il est stable).
    tennis : les courbes de prix par book gardées depuis juin 2026 (parts/hist_book_*, coffre R2). Chaque relevé d'un
             book français est un passage t. En plus : le prix est-il encore là 10 minutes après (peut-on le prendre) ?
    basket : les relevés du coffre (prive/basket/cotes/, depuis le 12/12/2026) — les books français n'y entrent
             qu'à partir du paquet 984 : rien à rejouer avant.
    foot   : football-data ne relève AUCUN book français. À titre INDICATIF seulement, la même règle avec le prix
             d'avant-match de chaque colonne disponible (un grand book étranger, la moyenne et le maximum des books)
             contre la clôture Pinnacle juste ; un bilan séparé par colonne ; heure du relevé inconnue (pas de délai).

Usage :
  python simulateur/radar_valeur.py --direct tennis|basket [--telegram] [--local DOSSIER]
  python simulateur/radar_valeur.py --rejeu [tennis,basket,foot] [--telegram] [--local DOSSIER] [racine]
"""
import bisect
import csv
import datetime as dt
import glob
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
import random
import re
import sys
import unicodedata
from collections import defaultdict
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import carte_valeur as CV  # noqa: E402 — tranche(), _fr() : mêmes écritures que la carte de la valeur (704)


def _module(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


books = _module('tennis_edge_books_radar', os.path.join(RACINE, 'Tennis_Edge_Lab', 'books.py'))
meta = _module('tennis_edge_meta_radar', os.path.join(RACINE, 'Tennis_Edge_Lab', 'tennis_meta.py'))

PAQUET = 984
# ── LA RÈGLE (14/12/2026) — NE PAS MODIFIER : toute retouche change l'empreinte et ouvre un nouveau bilan ──────────
REGLE = {
    'paquet': 984,
    'ecrite_le': '2026-12-14',
    'reference': 'pinnacle',
    'books': 'opérateurs agréés ANJ (Tennis_Edge_Lab/books.py, jouable_fr)',
    'marge_retiree': 'puissance',
    'tennis': ['ATP', 'WTA', 'Challenger', 'Grand Chelem'],
    'basket': ['nba', 'euroleague', 'eurocup'],
    'foot': ['F1', 'E0', 'D1', 'I1', 'SP1', 'F2', 'E1'],
    'valeur_min': 0.02,
    'valeur_max': 0.08,
    'prix_min': 1.30,
    'prix_max': 4.00,
    'fraicheur_fr_min': 10,
    'fraicheur_pinnacle_min': 15,
    'ecart_temps_max_min': 10,
    'delai_min_min': 5,
    'delai_max_h': 48,
    'cloture_max_min': 35,
    'ecarte_jours': 7,
    'n_min': 30,
    'z': 1.96,
    'un_signal_par': 'match et issue, premier relevé, meilleur book français',
}
# ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
REF = REGLE['reference']
N_MIN, Z = REGLE['n_min'], REGLE['z']
PRIX = (1.30, 1.60, 2.00, 2.50)                     # tranches de prix (la dernière s'arrête à prix_max)
NIVEAUX = (0.02, 0.03, 0.04, 0.06)                  # niveaux de valeur (le dernier s'arrête à valeur_max)
DELAIS = ((60, '< 1 h'), (360, '1–6 h'), (1440, '6–24 h'), (2880, '24–48 h'))
DIMS = ('comp', 'book', 'prix', 'niveau', 'delai')
TIRAGES = int(os.environ.get('RADAR_TIRAGES', '200'))
TENU_MIN = 10                                       # rejeu : le prix est-il encore là 10 minutes après ?
PREFIXE = 'prive/radar/'
CLE_JOURNAL = PREFIXE + 'journal.json'
CLE_BILAN = PREFIXE + 'bilan.json'
CLE_REJEU = PREFIXE + 'rejeu.json'
PREFIXE_BASKET = 'prive/basket/cotes/'
PARIS = ZoneInfo('Europe/Paris')
ISSUES_2, ISSUES_3 = ('home', 'away'), ('home', 'draw', 'away')
NOMS_SPORT = {'tennis': '🎾 Tennis', 'basket': '🏀 Basket', 'foot': '⚽ Foot'}
SAISONS_FOOT = ('2324', '2425', '2526', '2627')
# football-data : (nom du bilan, colonnes d'avant-match 1 N 2). Aucun book français dans cette source.
COLONNES_FOOT = (('grand book étranger', ('B365H', 'B365D', 'B365A')), ('moyenne des books', ('AvgH', 'AvgD', 'AvgA')),
                 ('maximum des books', ('MaxH', 'MaxD', 'MaxA')))
PIN_FOOT, PIN_FOOT_CLOTURE = ('PSH', 'PSD', 'PSA'), ('PSCH', 'PSCD', 'PSCA')


def empreinte(regle=None):
    return hashlib.sha256(json.dumps(regle or REGLE, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


# ───────────────────────────────────────────── outils ─────────────────────────────────────────────
def _dt(s):
    """Heure UTC sans fuseau (les courbes et la capture écrivent en UTC), ou None."""
    try:
        d = dt.datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
    except (ValueError, TypeError):
        return None
    return d.astimezone(dt.timezone.utc).replace(tzinfo=None) if d.tzinfo else d


def _iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%SZ')


def _cote(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if 1.0001 < x < 1000 and math.isfinite(x) else None


def _norm(s):
    s = unicodedata.normalize('NFD', str(s or '').lower().strip())
    return re.sub(r'[^a-z0-9]+', '_', ''.join(c for c in s if not unicodedata.combining(c))).strip('_')


def book_francais(book):
    return bool(books.flags(book)['jouable_fr'])


def p_justes(cotes):
    """Probabilités justes (somme 1), marge retirée par la méthode puissance. 2 issues : books.fair_close (le Lab) ;
    3 issues : la même méthode (k tel que Σ (1/c)^k = 1). None si un prix manque ou si les prix sont incohérents."""
    c = [_cote(x) for x in cotes]
    if len(c) < 2 or any(x is None for x in c):
        return None
    s = sum(1 / x for x in c)
    if not 0.97 <= s <= 1.25:
        return None
    if len(c) == 2:
        f = books.fair_close(c[0], c[1])
        return [1 / f, 1 - 1 / f] if f else None
    bas, haut = 0.2, 5.0
    for _ in range(100):
        k = (bas + haut) / 2
        if sum((1 / x) ** k for x in c) > 1:
            bas = k
        else:
            haut = k
    p = [(1 / x) ** ((bas + haut) / 2) for x in c]
    t = sum(p)
    return [x / t for x in p] if abs(t - 1) < 1e-6 else None


def tranche_prix(prix):
    if prix is None or not PRIX[0] <= prix <= REGLE['prix_max']:
        return None
    return CV.tranche(min(prix, REGLE['prix_max'] - 1e-9), PRIX + (REGLE['prix_max'],))


def niveau_valeur(v):
    for i in range(len(NIVEAUX) - 1, -1, -1):
        if v >= NIVEAUX[i]:
            haut = NIVEAUX[i + 1] if i + 1 < len(NIVEAUX) else REGLE['valeur_max']
            return f'{round(100 * NIVEAUX[i])}–{round(100 * haut)} %'
    return None


def tranche_delai(minutes):
    if minutes is None:
        return 'heure du relevé inconnue'
    for borne, nom in DELAIS:
        if minutes < borne:
            return nom
    return DELAIS[-1][1]


# ───────────────────────────────────────────── le match et le relevé ─────────────────────────────────────────────
def nouveau_match(mid, sport, comp, debut, noms, tournoi=''):
    """{id, sport, comp, tournoi, debut (UTC), noms {issue: nom}, cotes {book: {issue: [(t, prix)] triés}}}"""
    return {'id': str(mid), 'sport': sport, 'comp': comp, 'tournoi': tournoi or comp, 'debut': debut,
            'noms': dict(noms), 'cotes': {}}


def ajouter(m, book, issue, points):
    """Ajoute les relevés d'un book : seulement ceux d'AVANT le début, prix valides, triés."""
    pts = sorted((t, c) for t, c in ((p[0] if isinstance(p[0], dt.datetime) else _dt(p[0]), _cote(p[1])) for p in points)
                 if t and c and t < m['debut'])
    if pts:
        m['cotes'].setdefault(str(book).lower(), {})[issue] = pts


def issues(m):
    return ISSUES_3 if 'draw' in m['noms'] else ISSUES_2


def dernier(points, t):
    """Le dernier relevé (heure, prix) au plus tard à t, ou None."""
    i = bisect.bisect_right(points, (t, float('inf')))
    return points[i - 1] if i else None


def pinnacle_a(m, t, regle=REGLE):
    """{issue: (heure, prix, p juste)} de Pinnacle à t si TOUTES les issues ont un relevé frais et proche ; sinon None."""
    ref = m['cotes'].get(REF) or {}
    pts = [dernier(ref.get(i) or [], t) for i in issues(m)]
    if any(p is None for p in pts):
        return None
    heures = [p[0] for p in pts]
    if (t - min(heures)).total_seconds() > 60 * regle['fraicheur_pinnacle_min'] \
            or (max(heures) - min(heures)).total_seconds() > 60 * regle['ecart_temps_max_min']:
        return None
    p = p_justes([x[1] for x in pts])
    return {i: (x[0], x[1], q) for i, x, q in zip(issues(m), pts, p)} if p else None


def candidats(m, t, regle=REGLE):
    """Tous les prix français comparables à Pinnacle au relevé t : [{issue, book, prix, p, pin, valeur, t_fr, t_pin}]."""
    pin = pinnacle_a(m, t, regle)
    if not pin:
        return []
    out = []
    for book, par in m['cotes'].items():
        if book == REF or not book_francais(book):
            continue
        for issue in issues(m):
            q = dernier(par.get(issue) or [], t)
            if not q:
                continue
            if (t - q[0]).total_seconds() > 60 * regle['fraicheur_fr_min'] \
                    or abs((q[0] - pin[issue][0]).total_seconds()) > 60 * regle['ecart_temps_max_min']:
                continue
            out.append({'issue': issue, 'book': book, 'prix': q[1], 'p': pin[issue][2], 'pin': pin[issue][1],
                        'valeur': q[1] * pin[issue][2] - 1, 't_fr': q[0], 't_pin': pin[issue][0]})
    return out


def delai_ok(m, t, regle=REGLE):
    reste = (m['debut'] - t).total_seconds() / 60
    return regle['delai_min_min'] <= reste <= 60 * regle['delai_max_h']


def remplit(c, regle=REGLE):
    v = c['valeur'] + 1e-9                                   # 2,04 × 0,5 − 1 vaut bien 2 % (arrondi des flottants)
    return regle['valeur_min'] <= v < regle['valeur_max'] and regle['prix_min'] <= c['prix'] <= regle['prix_max']


def identifiant(m, issue):
    return f"{m['sport']}|{m['id']}|{issue}"


def signaux(m, t, regle=REGLE):
    """Les signaux du match au relevé t : un par issue, au book français qui paie le plus, s'il remplit la règle."""
    if not delai_ok(m, t, regle):
        return []
    par = defaultdict(list)
    for c in candidats(m, t, regle):
        par[c['issue']].append(c)
    out = []
    for issue, L in par.items():
        c = max(L, key=lambda x: (x['prix'], x['book']))
        if not remplit(c, regle):
            continue
        autres = [n for i, n in m['noms'].items() if i != issue and i != 'draw']
        out.append({'id': identifiant(m, issue), 'sport': m['sport'], 'comp': m['comp'], 'tournoi': m['tournoi'],
                    'match': m['id'], 'debut': _iso(m['debut']), 'issue': issue, 'nom': m['noms'].get(issue, issue),
                    'contre': ' / '.join(autres) if issue != 'draw' else ' – '.join(autres),
                    'book': c['book'], 'prix': round(c['prix'], 3), 'p': round(c['p'], 5), 'pin': round(c['pin'], 3),
                    'valeur': round(c['valeur'], 5), 't': _iso(t), 't_fr': _iso(c['t_fr']), 't_pin': _iso(c['t_pin']),
                    'delai_min': round((m['debut'] - t).total_seconds() / 60, 1), 'regle': empreinte(regle)[:12]})
    out.sort(key=lambda s: (-s['valeur'], s['id']))
    return out


# ───────────────────────────────────────────── figer, juger ─────────────────────────────────────────────
def figer(journal, S):
    """Ajoute au journal les signaux NOUVEAUX ; un signal déjà figé n'est jamais touché. Rend les signaux ajoutés."""
    E = journal.setdefault('entrees', {})
    nouveaux = []
    for s in S:
        if s['id'] in E:
            continue
        E[s['id']] = dict(s)
        nouveaux.append(s)
    return nouveaux


def cloture(m, apres, regle=REGLE):
    """La clôture Pinnacle juste : {issue: p} et son heure, ou None. Dernier relevé de TOUTES les issues avant le
    début, au plus cloture_max_min minutes avant le début, et après `apres` (l'heure du signal)."""
    ref = m['cotes'].get(REF) or {}
    pts = [(ref.get(i) or [None])[-1] for i in issues(m)]
    if any(p is None for p in pts):
        return None
    tot = min(p[0] for p in pts)
    if (m['debut'] - tot).total_seconds() > 60 * regle['cloture_max_min'] or tot <= apres:
        return None
    p = p_justes([x[1] for x in pts])
    return ({i: q for i, q in zip(issues(m), p)}, tot) if p else None


def juger(journal, matchs, maintenant, resultats=None, regle=REGLE, sports=None):
    """Juge les signaux figés dont le match a commencé : CLV contre la clôture Pinnacle juste (bloc « juge », écrit une
    fois) ; écarte ceux qui n'ont toujours pas de clôture fiable après ecarte_jours ; note le résultat réel (affiché,
    jamais jugé). matchs : {id du match: match}. resultats : {id du match: issue gagnante}. sports : les sports de ce
    passage (un passage tennis ne juge ni n'écarte jamais un signal de basket). Rend (jugés, écartés)."""
    n_j = n_e = 0
    sports = {m['sport'] for m in (matchs or {}).values()} if sports is None else set(sports)
    for e in (journal.get('entrees') or {}).values():
        debut = _dt(e.get('debut'))
        if debut is None or debut > maintenant or e.get('sport') not in sports:
            continue
        m = (matchs or {}).get(e.get('match'))
        if m is not None and m['sport'] != e.get('sport'):
            m = None
        if 'juge' not in e and 'ecarte' not in e:
            c = cloture(m, _dt(e['t']), regle) if m else None
            if c and e['issue'] in c[0]:
                pc = c[0][e['issue']]
                e['juge'] = {'p_cloture': round(pc, 5), 'clv': round(e['prix'] * pc - 1, 5), 't_cloture': _iso(c[1]),
                             'le': _iso(maintenant)}
                n_j += 1
            elif (maintenant - debut).days >= regle['ecarte_jours']:
                e['ecarte'] = {'raison': 'pas de clôture Pinnacle fiable', 'le': _iso(maintenant)}
                n_e += 1
        g = (resultats or {}).get(e.get('match'))
        if 'resultat' not in e and g:
            gagne = g == e['issue']
            e['resultat'] = {'gagne': gagne, 'gain': round(e['prix'] - 1, 3) if gagne else -1.0}
    return n_j, n_e


# ───────────────────────────────────────────── bilan, verdict, témoin ─────────────────────────────────────────────
def mesure(vals, jours=None):
    """{n, moy, ic: [bas, haut]} — erreur type la plus prudente : signaux indépendants ou jours indépendants."""
    n = len(vals)
    if not n:
        return {'n': 0, 'moy': None, 'ic': None}
    m = sum(vals) / n
    if n < 2:
        return {'n': n, 'moy': m, 'ic': None}
    et = math.sqrt(sum((v - m) ** 2 for v in vals) / (n - 1) / n)
    if jours:
        par = defaultdict(float)
        for v, j in zip(vals, jours):
            par[j] += v - m
        g = len(par)
        if g >= 2:
            et = max(et, math.sqrt(g / (g - 1) * sum(x * x for x in par.values())) / n)
    return {'n': n, 'moy': m, 'ic': [m - Z * et, m + Z * et]}


def verdict(s):
    if s['n'] < N_MIN or not s['ic']:
        return 'rien à conclure'
    if s['ic'][0] > 0:
        return 'tient'
    if s['ic'][1] < 0:
        return 'ne tient pas'
    return "pas d'écart net"


def lignes(entrees):
    """Les signaux JUGÉS, prêts pour le bilan : {sport, clv, jour, gain, dims}."""
    out = []
    for e in entrees:
        if 'juge' not in e:
            continue
        out.append({'sport': e['sport'], 'clv': e['juge']['clv'], 'jour': str(e.get('debut'))[:10],
                    'gain': (e.get('resultat') or {}).get('gain'), 'tenu': e.get('tenu'),
                    'dims': {'comp': e.get('comp'), 'book': e.get('book'), 'prix': tranche_prix(e.get('prix')),
                             'niveau': niveau_valeur(e.get('valeur', 0)), 'delai': tranche_delai(e.get('delai_min'))}})
    return out


def _case(L):
    s = mesure([r['clv'] for r in L], [r['jour'] for r in L])
    g = [r['gain'] for r in L if r.get('gain') is not None]
    t = [r['tenu'] for r in L if r.get('tenu') is not None]
    s.update({'verdict': verdict(s), 'resultats': len(g), 'gain_moy': sum(g) / len(g) if g else None,
              'tenu': sum(t) / len(t) if t else None})
    return s


def cases(rows):
    """{sport: {'total': case, 'cases': [{dim, valeur, …case}]}}"""
    out = {}
    par = defaultdict(list)
    for r in rows:
        par[r['sport']].append(r)
    for sport, L in sorted(par.items()):
        C = []
        for d in DIMS:
            g = defaultdict(list)
            for r in L:
                if r['dims'].get(d) is not None:
                    g[r['dims'][d]].append(r)
            C += [{'dim': d, 'valeur': v, **_case(x)} for v, x in sorted(g.items(), key=lambda kv: str(kv[0]))]
        out[sport] = {'total': _case(L), 'cases': C}
    return out


def tiennent(B):
    return sum(c['verdict'] == 'tient' for s in B.values() for c in s['cases'])


def temoin(rows, tirages=None, graine=PAQUET):
    """Nombre moyen de CASES qui « tiennent » quand les CLV sont mélangées entre les signaux du même sport."""
    tirages = TIRAGES if tirages is None else tirages
    if not rows or tirages <= 0:
        return None
    rng = random.Random(graine)
    par = defaultdict(list)
    for i, r in enumerate(rows):
        par[r['sport']].append(i)
    total = 0
    for _ in range(tirages):
        monde = [dict(r) for r in rows]
        for idx in par.values():
            v = [rows[i]['clv'] for i in idx]
            rng.shuffle(v)
            for i, x in zip(idx, v):
                monde[i]['clv'] = x
        total += tiennent(cases(monde))
    return round(total / tirages, 2)


def bilan(entrees, tirages=None):
    E = list(entrees)
    rows = lignes(E)
    B = cases(rows)
    return {'regle': empreinte()[:12], 'figes': len(E), 'juges': len(rows),
            'ecartes': sum('ecarte' in e for e in E),
            'en_attente': sum('juge' not in e and 'ecarte' not in e for e in E),
            'sports': B, 'cases_qui_tiennent': tiennent(B), 'temoin': temoin(rows, tirages)}


def bilan_journal(journal, tirages=None):
    """Le bilan des signaux figés avec la règle en vigueur (une règle retouchée ouvre un nouveau bilan)."""
    r = empreinte()[:12]
    return bilan([e for e in (journal.get('entrees') or {}).values() if e.get('regle') == r], tirages)


def public(B):
    """Ce qui peut être écrit dans un journal public ou dans le dépôt : des agrégats, sans prix, sans nom de joueur ou
    d'équipe, et sans nom de book (la case « book » est retirée)."""
    def c(x):
        return {'n': x['n'], 'clv_pct': None if x['moy'] is None else round(100 * x['moy'], 2),
                'ic_pct': [round(100 * v, 2) for v in x['ic']] if x['ic'] else None, 'verdict': x['verdict']}
    return {'regle': B['regle'], 'figes': B['figes'], 'juges': B['juges'], 'ecartes': B['ecartes'],
            'en_attente': B['en_attente'], 'temoin': B['temoin'],
            'cases_qui_tiennent': sum(x['verdict'] == 'tient' for s in B['sports'].values() for x in s['cases']
                                      if x['dim'] != 'book'),
            'sports': {sp: {'total': c(s['total']),
                            'cases': [{'dim': x['dim'], 'valeur': x['valeur'], **c(x)} for x in s['cases'] if x['dim'] != 'book']}
                       for sp, s in B['sports'].items()}}


# ───────────────────────────────────────────── textes ─────────────────────────────────────────────
def _pct(x, k=1):
    return '—' if x is None else f'{100 * x:+.{k}f} %'.replace('.', ',')


def _nom_book(b):
    b = str(b or '?').replace('.fr', '')
    return b.upper() if b == 'pmu' else b.capitalize()


def _heure(iso):
    d = _dt(iso)
    if not d:
        return '?'
    p = d.replace(tzinfo=dt.timezone.utc).astimezone(PARIS)
    return f"{('lun.', 'mar.', 'mer.', 'jeu.', 'ven.', 'sam.', 'dim.')[p.weekday()]} {p:%d/%m %H:%M}"


def _dans(minutes):
    minutes = max(0, int(minutes))
    return f'{minutes} min' if minutes < 60 else f'{minutes // 60} h {minutes % 60:02d}'


def ligne_bilan(B, sport=None):
    """Le bilan CLV en une ligne (un sport, ou tous)."""
    S = [sport] if sport else sorted(B['sports'])
    bouts = []
    for sp in S:
        t = (B['sports'].get(sp) or {}).get('total')
        if not t or not t['n']:
            continue
        ic = f" [{_pct(t['ic'][0])} ; {_pct(t['ic'][1])}]" if t['ic'] and t['n'] >= N_MIN else ''
        bouts.append(f"{sp} {t['n']} jugés, CLV {_pct(t['moy'], 2)}{ic} — "
                     + (t['verdict'] if t['n'] >= N_MIN else f"rien à conclure avant {N_MIN}"))
    if not bouts:
        return f"Bilan CLV : aucun signal jugé encore ({B['figes']} figés) — rien à conclure avant {N_MIN}."
    return 'Bilan CLV : ' + ' · '.join(bouts) + '.'


def message(nouveaux, B, maintenant, M=None):
    """Le message du Telegram privé : les signaux du moment, par valeur attendue. None s'il n'y a aucun signal."""
    if not nouveaux:
        return None
    L = ['<b>🎯 Radar de valeur (privé)</b>',
         '<i>Un book français paie plus que le prix juste de Pinnacle au même relevé.</i>', '']
    for i, s in enumerate(sorted(nouveaux, key=lambda x: (-x['valeur'], x['id'])), 1):
        reste = ((_dt(s['debut']) or maintenant) - maintenant).total_seconds() / 60
        qui = 'Match nul' if s['issue'] == 'draw' else s['nom']
        L.append(f"<b>{i}. {_pct(s['valeur'])}</b> · {_nom_book(s['book'])} <b>{CV._fr(s['prix'])}</b> · {qui}")
        L.append(f"   {NOMS_SPORT.get(s['sport'], s['sport'])} · {s['tournoi']} · {'' if s['issue'] == 'draw' else 'contre '}{s['contre']}")
        L.append(f"   {_heure(s['debut'])} (dans {_dans(reste)}) · prix juste {CV._fr(1 / s['p'])}")
        dg = (((M or {}).get(s['match']) or {}).get('diag') or {}).get(s['book'])   # 1010 : âge du prix du book
        if dg and _dt(dg.get('chg')) and _dt(dg.get('t')):
            age = (_dt(dg['t']) - _dt(dg['chg'])).total_seconds() / 60
            L.append(f"   prix du book inchangé depuis {_dans(age)} au relevé" + (' ⚠️ vieux prix : à vérifier dans l’appli' if age > 180 else ''))
    L += ['', ligne_bilan(B),
          '<i>Hypothèse suivie, jugée sur la CLV seule. Pas un pari tant que le bilan ne « tient » pas '
          f'(n ≥ {N_MIN}, intervalle au-dessus de 0). Le prix peut avoir déjà bougé. Ne pas diffuser.</i>']
    return '\n'.join(L)


def texte_bilan(B, titre, avec_books=True, html=True):
    """Le bilan lisible sur téléphone (Telegram privé) ; avec_books=False : la version sans nom de book."""
    g = (lambda s: f'<b>{s}</b>') if html else (lambda s: s)
    L = [g(titre), f"Signaux figés {B['figes']} · jugés {B['juges']} · en attente {B['en_attente']} · écartés {B['ecartes']}"]
    noms = {'comp': 'Circuit / compétition', 'book': 'Book', 'prix': 'Tranche de prix', 'niveau': 'Niveau de valeur',
            'delai': 'Délai avant le début'}
    for sp, s in B['sports'].items():
        t = s['total']
        L.append('')
        L.append(g(f"{NOMS_SPORT.get(sp, sp)} — {_ligne_case(t)}"))
        if t.get('tenu') is not None:
            L.append(f"  prix encore là {TENU_MIN} min après : {100 * t['tenu']:.0f} % des signaux")
        if t['resultats']:
            L.append(f"  gain réel (affiché, jamais jugé) : {_pct(t['gain_moy'])} sur {t['resultats']} résultats")
        for d in DIMS:
            if d == 'book' and not avec_books:
                continue
            X = [c for c in s['cases'] if c['dim'] == d]
            if X:
                L.append(f'{noms[d]} :')
                L += [f"  {_nom_book(c['valeur']) if d == 'book' else c['valeur']} — {_ligne_case(c)}" for c in X]
    n_cases = sum(1 for s in B['sports'].values() for c in s['cases'] if avec_books or c['dim'] != 'book')
    n_tient = sum(c['verdict'] == 'tient' for s in B['sports'].values() for c in s['cases'] if avec_books or c['dim'] != 'book')
    L += ['', f"Cases qui tiennent : {n_tient} sur {n_cases} · témoin (CLV mélangées dans le sport) : "
              f"{'—' if B['temoin'] is None else str(B['temoin']).replace('.', ',')} par hasard"]
    return '\n'.join(L)


def _ligne_case(c):
    if not c['n']:
        return 'aucun signal jugé'
    if c['n'] < N_MIN or not c['ic']:
        return f"n {c['n']}, CLV {_pct(c['moy'], 2)} — rien à conclure avant {N_MIN}"
    return f"n {c['n']}, CLV {_pct(c['moy'], 2)} [{_pct(c['ic'][0])} ; {_pct(c['ic'][1])}] — {c['verdict']}"


# ───────────────────────────────────────────── sources : tennis ─────────────────────────────────────────────
def circuit_tennis(tournoi):
    """ATP / WTA / Challenger / Grand Chelem, ou None : jamais d'ITF, jamais de double, rien d'inconnu."""
    t = str(tournoi or '').lower()
    if re.search(r'\bitf\b|\butr\b|double', t):
        return None
    c = meta.circuit_of(tournoi)
    return c if c in REGLE['tennis'] else None


def matchs_tennis(lignes_jsonl, seulement=None):
    """{uid: match} depuis des lignes de courbes (parts/hist_book_* ou book_curves_live.jsonl : même forme).
    Seuls Pinnacle et les books français sont gardés ; premier enregistrement de chaque (match, book)."""
    M, vus = {}, set()
    for l in lignes_jsonl:
        if isinstance(l, (bytes, str)):
            if not l.strip():
                continue
            try:
                r = json.loads(l)
            except ValueError:
                continue
        else:
            r = l
        book, uid = str(r.get('book') or '').lower(), r.get('uid')
        if not uid or (book != REF and not book_francais(book)) or (uid, book) in vus:
            continue
        if seulement is not None and uid not in seulement:
            continue
        comp, debut = circuit_tennis(r.get('tournament')), _dt(r.get('commence_time'))
        if not comp or not debut:
            continue
        vus.add((uid, book))
        m = M.get(uid) or M.setdefault(uid, nouveau_match(uid, 'tennis', comp, debut,
                                                          {'home': r.get('home') or '?', 'away': r.get('away') or '?'},
                                                          r.get('tournament') or comp))
        ajouter(m, book, 'home', [q for q in r.get('home_curve') or [] if q and len(q) > 1])
        ajouter(m, book, 'away', [q for q in r.get('away_curve') or [] if q and len(q) > 1])
    return M


def _ouvrir(p):
    return gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')


def utiles(lignes_texte):
    """Tri rapide sur le texte, avant de lire le JSON : seulement les lignes de Pinnacle ou d'un book français."""
    mots = ['"' + REF + '"'] + ['"' + b + '"' for b in sorted(books.ANJ_FR)]
    for l in lignes_texte:
        if any(m in l for m in mots):
            yield l


def lignes_historique(racine):
    """Les lignes des courbes gardées (parts/hist_book_*, et les anciennes partitions à la racine). Un .jsonl et son
    .jsonl.gz sont lus tous les deux (contenus différents depuis le 26/08) : matchs_tennis ne garde qu'une courbe par
    (match, book)."""
    chemins = sorted(set(glob.glob(os.path.join(racine, 'parts', 'hist_book_*')) + glob.glob(os.path.join(racine, 'hist_book_*'))))
    for p in chemins:
        try:
            with _ouvrir(p) as f:
                yield from utiles(f)
        except (OSError, EOFError):
            continue


def resultats_tennis(racine, M):
    """{uid: 'home' | 'away'} depuis nos résultats (Tennis_Edge_Lab/live/pronostics_resultats.json), orientés comme les
    courbes ; abandon et score invalide écartés ; orientation douteuse : rien."""
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            R = json.load(f).get('matchs') or []
    except (OSError, ValueError):
        return {}
    out = {}
    for r in R:
        m, g = M.get(r.get('uid')), r.get('reel') or {}
        if not m or g.get('gagnant') not in ISSUES_2 or g.get('interrompu') or g.get('score_invalide'):
            continue
        if _norm(r.get('home')) == _norm(m['noms']['home']):
            out[m['id']] = g['gagnant']
        elif _norm(r.get('home')) == _norm(m['noms']['away']):
            out[m['id']] = 'away' if g['gagnant'] == 'home' else 'home'
    return out


# ───────────────────────────────────────────── sources : basket ─────────────────────────────────────────────
def matchs_basket(mois):
    """{fid: match} depuis les documents du coffre prive/basket/cotes/AAAA-MM.json ({fid: {comp, commence_time, home,
    away, history: [{t, home, away}] (Pinnacle), fr: {book: [{t, home, away}]}}})."""
    M = {}
    for doc in mois or []:
        for fid, e in (doc or {}).items():
            debut = _dt(e.get('commence_time'))
            if not debut or e.get('comp') not in REGLE['basket']:
                continue
            m = nouveau_match(fid, 'basket', e['comp'], debut, {'home': e.get('home') or '?', 'away': e.get('away') or '?'},
                              {'nba': 'NBA', 'euroleague': 'EuroLeague', 'eurocup': 'EuroCup'}[e['comp']])
            for book, H in [(REF, e.get('history') or [])] + sorted((e.get('fr') or {}).items()):
                for issue in ISSUES_2:
                    ajouter(m, book, issue, [(h.get('t'), h.get(issue)) for h in H if isinstance(h, dict)])
                if book != REF and H and isinstance(H[-1], dict) and H[-1].get('chg'):
                    m.setdefault('diag', {})[book] = {'chg': H[-1]['chg'], 't': H[-1].get('t')}   # 1010
            M[m['id']] = m
    return M


# ───────────────────────────────────────────── le rejeu ─────────────────────────────────────────────
def rejeu_match(m, resultat=None, regle=REGLE):
    """Rejoue un match : chaque relevé d'un book français est un passage t (dans l'ordre). Rend les signaux figés,
    jugés quand la clôture est fiable, avec « tenu » (le prix est-il encore là TENU_MIN minutes après ?)."""
    heures = sorted({t for b, par in m['cotes'].items() if b != REF and book_francais(b) for pts in par.values() for t, _ in pts})
    journal, restants = {'entrees': {}}, set(issues(m))
    for t in heures:
        if not restants:
            break
        for s in figer(journal, [x for x in signaux(m, t, regle) if x['issue'] in restants]):
            restants.discard(s['issue'])
            plus_tard = _dt(s['t']) + dt.timedelta(minutes=TENU_MIN)
            if plus_tard < m['debut']:
                q = dernier(m['cotes'][s['book']].get(s['issue']) or [], plus_tard)
                journal['entrees'][s['id']]['tenu'] = bool(q and q[1] >= s['prix'] - 1e-9)
    juger(journal, {m['id']: m}, m['debut'] + dt.timedelta(days=regle['ecarte_jours'] + 1),
          {m['id']: resultat} if resultat else None, regle)
    return list(journal['entrees'].values())


def _quantile(v, q):
    return v[min(len(v) - 1, int(q * len(v)))] if v else None


def ecarts(M, regle=REGLE):
    """Où sont les prix français par rapport au prix juste de Pinnacle ? Pour chaque relevé d'un book français dans la
    fenêtre de délai, comparable à Pinnacle (mêmes garde-fous de temps que la règle) : {book ou 'tous': {releves,
    mediane, decile_9, centile_99, au_dessus_du_juste, au_moins_2pct}} et le nombre de relevés sans Pinnacle frais."""
    V, sans = defaultdict(list), 0
    for m in M.values():
        if REF not in m['cotes']:
            continue
        for b, par in m['cotes'].items():
            if b == REF or not book_francais(b):
                continue
            for t in sorted({t for pts in par.values() for t, _ in pts}):
                if not delai_ok(m, t, regle):
                    continue
                C = [c for c in candidats(m, t, regle) if c['book'] == b and c['t_fr'] == t]
                sans += not C
                for c in C:
                    V[b].append(c['valeur'])
                    V['tous'].append(c['valeur'])
    out = {}
    for b, v in sorted(V.items(), key=lambda kv: (kv[0] != 'tous', kv[0])):
        v.sort()
        out[b] = {'releves': len(v), 'mediane': round(_quantile(v, 0.5), 4), 'decile_9': round(_quantile(v, 0.9), 4),
                  'centile_99': round(_quantile(v, 0.99), 4), 'au_dessus_du_juste': round(sum(x >= 0 for x in v) / len(v), 4),
                  'au_moins_2pct': round(sum(x >= regle['valeur_min'] for x in v) / len(v), 4)}
    return {'books': out, 'releves_sans_pinnacle_frais': sans}


def _moities(E):
    """Le bilan par moitié des dates (stabilité) : {'première moitié': total, 'seconde moitié': total, 'coupe': jour}."""
    J = sorted(str(e['debut'])[:10] for e in E if 'juge' in e)
    if len(J) < 2:
        return None
    coupe = J[len(J) // 2]
    out = {'coupe': coupe}
    for nom, garde in (('première moitié', lambda j: j < coupe), ('seconde moitié', lambda j: j >= coupe)):
        L = lignes([e for e in E if garde(str(e['debut'])[:10])])
        out[nom] = _case(L) if L else {'n': 0, 'moy': None, 'ic': None, 'verdict': 'rien à conclure', 'resultats': 0,
                                       'gain_moy': None, 'tenu': None}
    return out


def rejeu_matchs(M, resultats=None, tirages=None):
    """Le rejeu d'un ensemble de matchs : données vues, bilan, témoin, moitiés."""
    E, avec_fr, avec_ref = [], 0, 0
    for m in M.values():
        fr = [b for b in m['cotes'] if b != REF and book_francais(b)]
        avec_ref += REF in m['cotes']
        if not fr or REF not in m['cotes']:
            continue
        avec_fr += 1
        E += rejeu_match(m, (resultats or {}).get(m['id']))
    J = sorted(str(_iso(m['debut']))[:10] for m in M.values())
    return {'donnees': {'matchs': len(M), 'avec_pinnacle': avec_ref, 'avec_un_book_francais': avec_fr,
                        'periode': [J[0], J[-1]] if J else None,
                        'books_francais': sorted({b for m in M.values() for b in m['cotes'] if b != REF and book_francais(b)})},
            'ecarts': ecarts(M), 'bilan': bilan(E, tirages), 'moities': _moities(E)}


def rejeu_tennis(racine, tirages=None):
    M = matchs_tennis(lignes_historique(racine))
    return rejeu_matchs(M, resultats_tennis(racine, M), tirages)


def rejeu_basket(cf, tirages=None):
    mois = []
    if cf is not None:
        for cle, _ in cf.list(PREFIXE_BASKET):
            if re.search(r'/\d{4}-\d{2}\.json$', cle):
                try:
                    mois.append(json.loads(cf.get(cle) or b'{}'))
                except ValueError:
                    pass
    return rejeu_matchs(matchs_basket(mois), None, tirages)


def lire_foot(texte, div, saison):
    """Les lignes de football-data d'un championnat : [{id, jour, comp, noms, pin (1 N 2), cloture (1 N 2), colonnes
    {nom: (1 N 2)}, gagnant}] — lecteur tolérant (colonne absente : la colonne manque, pas le match)."""
    out = []
    for r in csv.DictReader(io.StringIO((texte or '').lstrip('﻿'))):
        r = {(k or '').strip(): (v or '').strip() for k, v in r.items() if isinstance(v, str) or v is None}
        j = None
        for f in ('%d/%m/%Y', '%d/%m/%y'):
            try:
                j = dt.datetime.strptime(r.get('Date', ''), f).date().isoformat()
                break
            except ValueError:
                continue
        dom, ext = r.get('HomeTeam'), r.get('AwayTeam')
        if (r.get('Div') or div) != div or not j or not dom or not ext:
            continue
        pin = [_cote(r.get(c)) for c in PIN_FOOT]
        clo = [_cote(r.get(c)) for c in PIN_FOOT_CLOTURE]
        if None in pin or None in clo:
            continue
        cols = {nom: [_cote(r.get(c)) for c in C] for nom, C in COLONNES_FOOT}
        out.append({'id': f'{div}:{j}:{dom}:{ext}', 'jour': j, 'comp': div, 'saison': saison,
                    'noms': {'home': dom, 'draw': 'nul', 'away': ext}, 'pin': pin, 'cloture': clo,
                    'colonnes': {n: c for n, c in cols.items() if None not in c},
                    'gagnant': {'H': 'home', 'D': 'draw', 'A': 'away'}.get(r.get('FTR'))})
    return out


def signaux_foot(L, regle=REGLE):
    """La règle sur les lignes de football-data, colonne par colonne (INDICATIF : aucun book français). Un seul relevé
    par match, d'heure inconnue : ni fraîcheur ni délai. Rend {colonne: [entrées jugées]}."""
    out = defaultdict(list)
    for x in L:
        p, pc = p_justes(x['pin']), p_justes(x['cloture'])
        if not p or not pc:
            continue
        for nom, C in x['colonnes'].items():
            for k, issue in enumerate(ISSUES_3):
                c = {'valeur': C[k] * p[k] - 1, 'prix': C[k]}
                if not remplit(c, regle):
                    continue
                e = {'id': f"foot|{x['id']}|{issue}", 'sport': f'foot · {nom}', 'comp': x['comp'], 'match': x['id'],
                     'debut': x['jour'] + 'T12:00:00Z', 'issue': issue, 'book': nom, 'prix': C[k], 'p': p[k],
                     'valeur': c['valeur'], 'delai_min': None, 'regle': empreinte(regle)[:12],
                     'juge': {'p_cloture': pc[k], 'clv': C[k] * pc[k] - 1}}
                if x['gagnant']:
                    e['resultat'] = {'gagne': x['gagnant'] == issue, 'gain': C[k] - 1 if x['gagnant'] == issue else -1.0}
                out[nom].append(e)
    return out


def rejeu_foot(telecharger=None, tirages=None, saisons=SAISONS_FOOT, journal=print):
    """Télécharge les saisons de football-data (en mémoire : aucun prix écrit sur le disque) et applique la règle."""
    sys.path.insert(0, os.path.join(RACINE, 'foot'))
    import collecte_foot as CO
    telecharger = telecharger or CO.telecharger
    L, manque = [], 0
    for s in saisons:
        for div in REGLE['foot']:
            try:
                L += lire_foot(telecharger(CO.URL_SAISON.format(s=s, d=div)), div, s)
            except Exception as e:  # noqa: BLE001
                manque += 1
                journal(f'rejeu foot : {div} {s} indisponible ({type(e).__name__})')
    S = signaux_foot(L)
    E = [e for nom, _ in COLONNES_FOOT for e in S.get(nom, [])]
    J = sorted(x['jour'] for x in L)
    return {'donnees': {'matchs': len(L), 'fichiers_manquants': manque, 'periode': [J[0], J[-1]] if J else None,
                        'books_francais': [], 'colonnes': [n for n, _ in COLONNES_FOOT],
                        'note': 'INDICATIF : football-data ne relève aucun book français'},
            'bilan': bilan(E, tirages),
            'moities': {nom: _moities(S.get(nom, [])) for nom, _ in COLONNES_FOOT}}


def texte_rejeu(doc, avec_books=True, html=True):
    g = (lambda s: f'<b>{s}</b>') if html else (lambda s: s)
    L = [g('🎯 Radar de valeur — REJEU (privé)' if avec_books else 'Radar de valeur — rejeu (agrégats)'),
         'Règle appliquée telle quelle (valeur 2–8 %, prix 1,30–4,00, 5 min à 48 h avant) · CLV seule validation · '
         f'rien avant n ≥ {N_MIN}.']
    for sport in ('tennis', 'basket', 'foot'):
        d = doc.get(sport)
        if not d:
            continue
        D = d['donnees']
        L += ['', g(f"{NOMS_SPORT[sport]} — données")]
        per = f"du {D['periode'][0]} au {D['periode'][1]}" if D.get('periode') else 'aucune date'
        if sport == 'foot':
            L.append(f"{D['matchs']} matchs ({per}), {D['fichiers_manquants']} fichier(s) manquant(s). {D['note']}.")
        else:
            L.append(f"{D['matchs']} matchs ({per}) · avec Pinnacle {D['avec_pinnacle']} · avec un book français "
                     f"{D['avec_un_book_francais']}" + (f" ({', '.join(_nom_book(b) for b in D['books_francais'])})"
                                                        if avec_books and D['books_francais'] else ''))
            if not D['avec_un_book_francais']:
                L.append('Aucun prix de book français : rien à rejouer.')
            X = (d.get('ecarts') or {}).get('books') or {}
            if X:
                L.append('Prix français contre prix juste de Pinnacle, au même relevé (médiane · 9e décile · 99e centile · '
                         'part des relevés au-dessus du juste · part à +2 % ou plus) :')
                for b, x in X.items():
                    if b != 'tous' and not avec_books:
                        continue
                    L.append(f"  {'tous les books français' if b == 'tous' else _nom_book(b)} ({x['releves']} relevés) : "
                             f"{_pct(x['mediane'])} · {_pct(x['decile_9'])} · {_pct(x['centile_99'])} · "
                             f"{100 * x['au_dessus_du_juste']:.1f} % · {100 * x['au_moins_2pct']:.2f} %".replace('.', ','))
                L.append(f"  ({d['ecarts']['releves_sans_pinnacle_frais']} relevés français sans prix Pinnacle frais au même "
                         'moment : non comparés)')
        if d['bilan']['figes']:
            L.append(texte_bilan(d['bilan'], 'Bilan', avec_books, html))
        M = d.get('moities')
        for nom, X in ((M or {}).items() if sport == 'foot' else [('', M)]):
            if X:
                L.append(f"Stabilité{' · ' + nom if nom else ''} (coupe au {X['coupe']}) : première moitié — "
                         f"{_ligne_case(X['première moitié'])} ; seconde moitié — {_ligne_case(X['seconde moitié'])}")
    L += ['', "Un total qui « tient » n'est pas un pari : il ouvre le suivi en direct, jugé à nouveau sur les signaux "
              "figés. Le rejeu voit le prix à l'instant du relevé ; en vrai il faut encore le prendre."]
    return '\n'.join(L)


def public_rejeu(doc):
    return {'paquet': PAQUET, 'regle': empreinte()[:12],
            **{sp: {'donnees': {k: v for k, v in d['donnees'].items() if k != 'books_francais'},
                    'ecarts': ((d.get('ecarts') or {}).get('books') or {}).get('tous'),
                    'bilan': public(d['bilan'])} for sp, d in doc.items() if isinstance(d, dict) and 'bilan' in d}}


# ───────────────────────────────────────────── coffre (journal) ─────────────────────────────────────────────
class Dossier:
    """Un coffre de remplacement dans un dossier local (--local, tests) : mêmes get / put / list que r2_io.R2."""

    def __init__(self, racine):
        self.racine = racine

    def _p(self, cle):
        return os.path.join(self.racine, *cle.split('/'))

    def get_with_etag(self, cle):
        try:
            with open(self._p(cle), 'rb') as f:
                b = f.read()
        except OSError:
            return None
        return b, hashlib.md5(b).hexdigest()

    def get(self, cle):
        g = self.get_with_etag(cle)
        return g[0] if g else None

    def put(self, cle, data, if_match=None, create_only=False, **_):
        os.makedirs(os.path.dirname(self._p(cle)), exist_ok=True)
        with open(self._p(cle), 'wb') as f:
            f.write(data)

    def list(self, prefixe):
        out = []
        for d, _, F in os.walk(self._p(prefixe.rstrip('/'))):
            for n in F:
                p = os.path.join(d, n)
                out.append((os.path.relpath(p, self.racine).replace(os.sep, '/'), os.path.getsize(p)))
        return sorted(out)


def fusionner(notre, autre):
    """Deux journaux : un signal figé ne change jamais (celui du coffre gagne) ; un jugement ou un résultat que l'un des
    deux a déjà écrit est gardé."""
    E = {k: dict(v) for k, v in (autre.get('entrees') or {}).items()}
    for k, v in (notre.get('entrees') or {}).items():
        if k not in E:
            E[k] = dict(v)
            continue
        for bloc in ('juge', 'ecarte', 'resultat'):
            if bloc in v and bloc not in E[k]:
                E[k][bloc] = v[bloc]
    return {**autre, **{k: v for k, v in notre.items() if k != 'entrees'}, 'entrees': E}


def lire_journal(cf):
    g = cf.get_with_etag(CLE_JOURNAL) if cf is not None else None
    if not g:
        return {'paquet': PAQUET, 'entrees': {}}, None
    try:
        return json.loads(g[0]), g[1]
    except ValueError:
        raise SystemExit('::error::radar : journal du coffre illisible — rien écrit (jamais écrasé)')


def ecrire_journal(cf, journal, etag, essais=4):
    """Écrit le journal seulement si le coffre n'a pas bougé depuis la lecture ; sinon relit, fusionne et réessaie (le
    tennis et le basket écrivent le même journal depuis deux workflows)."""
    for _ in range(essais):
        data = json.dumps(journal, ensure_ascii=False, separators=(',', ':')).encode()
        try:
            cf.put(CLE_JOURNAL, data, if_match=etag) if etag else cf.put(CLE_JOURNAL, data, create_only=True)
            return journal
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ != 'PreconditionFailed':
                raise
            autre, etag = lire_journal(cf)
            journal = fusionner(journal, autre)
    raise SystemExit('::error::radar : journal du coffre occupé — rien écrit ce passage')


# ───────────────────────────────────────────── passages ─────────────────────────────────────────────
def passage(cf, M, maintenant, sport, resultats=None, envoyer=None, journal_txt=print):
    """Un passage en direct sur les matchs d'UN sport : signaux, figés, jugés, bilan, message. Rend le message ou None."""
    journal, etag = lire_journal(cf)
    S = [s for m in M.values() if m['debut'] > maintenant for s in signaux(m, maintenant)]
    nouveaux = figer(journal, S)
    n_j, n_e = juger(journal, M, maintenant, resultats, sports=(sport,))
    journal['maj'] = _iso(maintenant)
    B = bilan_journal(journal)
    if cf is not None and (nouveaux or n_j or n_e or etag is None):
        journal = ecrire_journal(cf, journal, etag)
        cf.put(CLE_BILAN, json.dumps({'maj': _iso(maintenant), 'bilan': B}, ensure_ascii=False).encode())
    texte = message(nouveaux, B, maintenant, M)
    if texte and envoyer:
        envoyer(texte)
    journal_txt(f"radar : {len(M)} matchs lus, {len(nouveaux)} nouveau(x) signal(aux), {n_j} jugé(s), {n_e} écarté(s) ; "
                f"journal {B['figes']} figés, {B['juges']} jugés")
    return texte


def _coffre(argv):
    if '--local' in argv:
        return Dossier(argv[argv.index('--local') + 1])
    sys.path.insert(0, os.path.join(RACINE, 'scripts'))
    import r2_io
    return r2_io.client(quiet=True)


def _envoi(argv):
    if '--telegram' not in argv:
        return None
    import telegram_envoi as TE
    return lambda t: TE.envoyer(t, html=True)


def direct(sport, argv):
    cf = _coffre(argv)
    if cf is None:
        print('::warning::radar : coffre R2 indisponible, rien fait')
        return 0
    maintenant = _dt(os.environ.get('RADAR_MAINTENANT')) or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    if sport == 'tennis':
        chemin = os.environ.get('CURVES', 'book_curves_live.jsonl')
        if not os.path.exists(chemin):
            print('radar tennis : courbes en direct absentes, rien fait')
            return 0
        with open(chemin, encoding='utf-8') as f:
            M = matchs_tennis(utiles(f))
        res = resultats_tennis(RACINE, M)
    elif sport == 'basket':
        mois = {maintenant.strftime('%Y-%m'), (maintenant - dt.timedelta(days=REGLE['ecarte_jours'] + 1)).strftime('%Y-%m'),
                (maintenant + dt.timedelta(hours=REGLE['delai_max_h'])).strftime('%Y-%m')}
        docs = []
        for m in sorted(mois):
            try:
                docs.append(json.loads(cf.get(f'{PREFIXE_BASKET}{m}.json') or b'{}'))
            except ValueError:
                pass
        M, res = matchs_basket(docs), None
    else:
        print(f'radar : pas de prix de book français pour « {sport} » — aucun signal possible')
        return 0
    passage(cf, M, maintenant, sport, res, _envoi(argv))
    return 0


def rejeu(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    if '--local' in argv:
        args.remove(argv[argv.index('--local') + 1])
    choix = [a for a in args if set(a.split(',')) <= {'tennis', 'basket', 'foot'}]
    sports = choix[0].split(',') if choix else ['tennis', 'basket', 'foot']
    racine = next((a for a in args if a not in choix and os.path.isdir(a)), RACINE)
    cf = _coffre(argv)
    doc = {}
    if 'tennis' in sports:
        try:                                               # Actions : l'historique figé des courbes vient de R2
            sys.path.insert(0, os.path.join(racine, 'scripts'))
            import oddspapi_v5 as ov
            if os.path.abspath(racine) == os.path.abspath('.'):
                ov._r2_hist('book')
        except Exception:  # noqa: BLE001
            pass
        doc['tennis'] = rejeu_tennis(racine)
    if 'basket' in sports:
        doc['basket'] = rejeu_basket(cf)
    if 'foot' in sports:
        doc['foot'] = rejeu_foot()
    doc['genere_le'] = _iso(dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))
    if cf is not None:
        cf.put(CLE_REJEU, json.dumps(doc, ensure_ascii=False).encode())
    envoyer = _envoi(argv)
    if envoyer:
        envoyer(texte_rejeu(doc))
    import telegram_envoi as TE
    print(texte_rejeu(doc, avec_books=TE.journal_public() is False, html=False))
    return 0


def main(argv):
    if '--direct' in argv:
        i = argv.index('--direct')
        return direct(argv[i + 1] if i + 1 < len(argv) else 'tennis', argv)
    if '--rejeu' in argv:
        return rejeu(argv)
    print(__doc__.split('Usage :')[1])
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
