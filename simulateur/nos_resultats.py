#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nos_resultats.py — nos matchs joués depuis juin 2026 (21/10/2026).

Noms et tournoi : clv_history (avec la clôture Pinnacle) et closing_lines ;
résultat : set_results.json (vainqueur du match, set 1, set 2), retrouvé par
date et paire de joueurs (identifiant exact, ou date ± 1 jour, dans les deux
ordres). Surface : déduite du nom du tournoi grâce aux tournois de l'archive
Sackmann (table construite par surfaces_tournois). Une surface inconnue reste inconnue :
elle ne doit jamais être transformée silencieusement en « Hard ».
"""
import datetime as dt
import glob
import importlib.util
import json
import os
import re
import sys
import unicodedata

import contexte_optionnel as CO

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.abspath(os.path.join(ICI, '..'))
_sp = importlib.util.spec_from_file_location('tennis_edge_nr_books', os.path.join(RACINE, 'Tennis_Edge_Lab', 'books.py'))
books = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(books)

MOTS_VIDES = {'atp', 'wta', 'itf', 'challenger', 'men', 'women', 'singles', 'masters', 'open', 'ch', 'qualifying',
              'qualifiers', 'qualification', 'the', 'de', 'cup', 'championships', 'international', 'grand', 'prix',
              'tennis', 'classic', 'trophy', 'w', 'm', 'h', 'ladies'}
SURFACES = ('Hard', 'Clay', 'Grass')
# Corrections explicites pour les noms dont le rapprochement par mots est trompeur.
# 31/10/2026 : « ATP Paris » (Masters de Paris-Bercy, dur en salle) tombait sur le mot « paris », que l'archive associe
# à la terre battue : les matchs du Masters auraient été simulés sur terre. Roland-Garros reste reconnu avant (Clay).
SURFACES_IMPOSEES = ((r'vienna|vienne', 'Hard'), (r'french open|roland garros', 'Clay'),
                     (r'atp paris|paris masters|rolex paris|bercy', 'Hard'),
                     (r'wimbledon', 'Grass'), (r'australian open|us open', 'Hard'))


def slug(s):
    s = unicodedata.normalize('NFD', str(s or '').lower().strip())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '_', s).strip('_')


def mots_tournoi(t):
    return [m for m in re.split(r'[^a-z]+', slug(t).replace('_', ' ')) if len(m) > 2 and m not in MOTS_VIDES]


def surfaces_tournois(matchs_sackmann, depuis=dt.date(2023, 1, 1)):
    """{mot du tournoi: surface la plus fréquente} depuis l'archive Sackmann."""
    c = {}
    for m in matchs_sackmann:
        if m['date'] < depuis:
            continue
        if m.get('surface') not in SURFACES:
            continue
        for w in mots_tournoi(m.get('tournoi')):
            d = c.setdefault(w, {})
            d[m['surface']] = d.get(m['surface'], 0) + 1
    return {w: max(d, key=d.get) for w, d in c.items()}


def surface_de(tournoi, table):
    texte = str(tournoi or '')
    for motif, surface in SURFACES_IMPOSEES:
        if re.search(motif, texte, re.I):
            return surface
    votes = {}
    for w in mots_tournoi(texte):
        if table.get(w) in SURFACES:
            votes[table[w]] = votes.get(table[w], 0) + 1
    return max(votes, key=votes.get) if votes else None


def grand_chelem(t):
    return bool(re.search(r'(wimbledon|us open|french open|roland|australian open)', str(t or ''), re.I))


# 03/12/2026 (paquet 665) : les neuf Masters 1000 masculins, reconnus par le nom du tournoi (jamais un Grand Chelem)
MASTERS_1000 = (r'indian wells|miami|monte[ -]?carlo|madrid|\brome\b|\broma\b|italian|internazionali|'
                r'canada|toronto|montr[eé]al|national bank|cincinnati|shanghai|\bparis\b|bercy')


def masters_1000(t):
    t = str(t or '')
    return bool(re.search(MASTERS_1000, t, re.I)) and not grand_chelem(t) and not re.search(r'challenger|itf|wta', t, re.I)


# 14/12/2026 (paquets 996 et 1001) — QUALIFICATIONS D'UN GRAND CHELEM : 2 sets gagnants chez les hommes aussi. Le nom du
# tournoi est le même que celui du tableau final ; sans le tour, seule la date les distingue. (motif du tournoi, premier
# jour possible des qualifications, limite = veille du tableau final à midi UTC) — dates du site officiel, les mêmes que
# scripts/pages_seo.GRANDS_CHELEMS.
QUALIFS_GC_DATES = ((re.compile(r'australian open', re.I), '2027-01-09T00:00', '2027-01-16T12:00'),)


def qualifs_gc_par_date(tournoi, debut):
    """Vrai si ce match de Grand Chelem tombe, par son nom (« Qualif… ») ou sa date, dans les qualifications."""
    t = str(tournoi or '')
    if re.search(r'qualif', t, re.I):
        return True
    try:
        d = (debut if isinstance(debut, dt.datetime) else dt.datetime.fromisoformat(str(debut))).replace(tzinfo=None).isoformat()[:16]
    except (TypeError, ValueError):
        return False
    return any(motif.search(t) and du <= d < au for motif, du, au in QUALIFS_GC_DATES)


def cinq_sets(t, debut=None):
    """1001 : avec la date du match (debut), un match de qualifications n'est jamais en 5 sets."""
    t = str(t or '')
    if debut is not None and qualifs_gc_par_date(t, debut):
        return False
    return bool(re.search(r'(wimbledon|us open|french open|roland|australian open)', t, re.I)) and \
        bool(re.search(r'\bmen', t, re.I)) and not re.search(r'women', t, re.I)


def score_valide(score, meilleur_des=3):
    """Score COMPLET d'un match terminé, sans sets incomplets ni jeux impossibles."""
    try:
        morceaux = str(score or '').split()
        if meilleur_des not in (3, 5) or not morceaux or len(morceaux) > meilleur_des:
            return False
        sets = []
        for morceau in morceaux:
            m = re.fullmatch(r'(\d+)-(\d+)(?:\(\d+\))?', morceau)
            if not m:
                return False
            a, b = int(m.group(1)), int(m.group(2))
            if a == b:
                return False
            hi, lo = max(a, b), min(a, b)
            if not ((hi == 6 and lo <= 4) or (hi == 7 and lo in (5, 6))):
                return False
            sets.append((a, b))
        cible = meilleur_des // 2 + 1
        gh = sum(a > b for a, b in sets)
        ga = len(sets) - gh
        return (gh == cible and ga < cible) or (ga == cible and gh < cible)
    except (TypeError, ValueError):
        return False


def gagnant_score(score, meilleur_des=3):
    if not score_valide(score, meilleur_des):
        return None
    sets = [tuple(map(int, re.match(r'(\d+)-(\d+)', x).groups())) for x in score.split()]
    return 'home' if sum(a > b for a, b in sets) > sum(b > a for a, b in sets) else 'away'


def resultat(sr, d0, h, a):
    """(résultat set_results, sens) pour un match (date, home, away) : identifiant exact
    ou date ± 1 jour, dans les deux ordres ; sens = −1 si home/away sont inversés."""
    for d in (d0, d0 - dt.timedelta(days=1), d0 + dt.timedelta(days=1)):
        k1, k2 = f"{d}_{slug(h)}_{slug(a)}", f"{d}_{slug(a)}_{slug(h)}"
        if sr.get(k1, {}).get('match') in ('home', 'away'):
            return sr[k1], 1
        if sr.get(k2, {}).get('match') in ('home', 'away'):
            return sr[k2], -1
    return None, 1


def _jsonl(path):
    try:
        with open(path, encoding='utf-8') as f:
            for l in f:
                try:
                    yield json.loads(l)
                except ValueError:
                    continue
    except OSError:
        return


def charger(racine=RACINE, table_surfaces=None):
    """[{date, debut, home, away, tournoi, surface, bo, gagnant ('home'/'away'), sets ('2-0'… du point de vue home),
    set1, pin (cote juste home, ou None)}] triés par heure de début."""
    try:
        sr = json.load(open(os.path.join(racine, 'set_results.json'), encoding='utf-8'))
    except (OSError, ValueError):
        sr = {}
    cand = {}
    for f in sorted(glob.glob(os.path.join(racine, 'clv_history', '*.jsonl'))) + [os.path.join(racine, 'clv_history.jsonl')]:
        for r in _jsonl(f):
            if r.get('home') and r.get('away') and r.get('commence_time'):
                k = (str(r['commence_time'])[:10], frozenset((slug(r['home']), slug(r['away']))))
                cand[k] = r
    try:
        sys.path.insert(0, os.path.join(racine, 'scripts'))
        import closing_store
        cwd = os.getcwd()
        os.chdir(racine)
        try:
            cl = closing_store.load_all('closing_lines.json', max_age_days=None)
        finally:
            os.chdir(cwd)
        for m in cl.values():
            if m.get('home') and m.get('away') and m.get('commence_time'):
                k = (str(m['commence_time'])[:10], frozenset((slug(m['home']), slug(m['away']))))
                cand.setdefault(k, m)
    except Exception as e:  # noqa: BLE001
        print(f"  closing_lines non lu ({type(e).__name__}) : clv_history seul")
    out = []
    for (jour, _), r in cand.items():
        try:
            d0 = dt.date.fromisoformat(jour)
            debut_utc = CO.instant(str(r['commence_time']))
            debut = debut_utc.replace(tzinfo=None)       # UTC naïf conservé pour les anciens consommateurs
        except ValueError:
            continue
        h, a = r['home'], r['away']
        res, sens = resultat(sr, d0, h, a)
        if not res:
            continue
        o = (lambda v: v) if sens == 1 else (lambda v: {'home': 'away', 'away': 'home'}.get(v))
        g, s1, s2 = o(res.get('match')), o(res.get('set1')), o(res.get('set2'))
        bo = 5 if cinq_sets(r.get('tournament'), debut) else 3      # 1001 : qualifications de Grand Chelem en 3 sets
        sets = None
        if bo == 3 and s1 in ('home', 'away') and s2 in ('home', 'away') and not (s1 == s2 and g != s1):
            sets = ('2-0' if g == 'home' else '0-2') if s1 == s2 else ('2-1' if g == 'home' else '1-2')
        pin = None
        try:
            ch, ca = float(r['home_metrics']['close']), float(r['away_metrics']['close'])
            if ch > 1 and ca > 1:
                k = books.power_exponent(ch, ca)
                pin = (1 / ch) ** k if k else (1 / ch) / (1 / ch + 1 / ca)
        except (KeyError, TypeError, ValueError):
            pass
        surface = surface_de(r.get('tournament'), table_surfaces or {})
        if surface is None:
            continue
        out.append({'date': d0, 'debut': debut, 'debut_utc': debut_utc.isoformat(),
                    'horodatage': {'nature': 'debut_planifie', 'source': 'commence_time',
                                   'fuseau': 'UTC', 'interpole': False, 'fin_utc': None},
                    'home': h, 'away': a, 'tournoi': r.get('tournament') or '',
                    'surface': surface, 'bo': bo, 'gagnant': g,
                    'sets': sets, 'set1': s1 if s1 in ('home', 'away') else None, 'pin': pin,
                    'grand_chelem': grand_chelem(r.get('tournament'))})
    out.sort(key=lambda x: x['debut'])
    return out
