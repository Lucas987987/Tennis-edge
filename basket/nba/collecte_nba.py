#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/collecte_nba.py — paquet 769 (08/12/2026, Lucas : « lance le collecteur […] la NBA aura ses analyses
indépendantes »). ÉTAPE 1 de la NBA : les données, rien d'autre. Aucun modèle, aucun %, rien de publié, aucune cote.

Source : ESPN (public, sans clé). La sonde du 08/12 (paquet 761) l'a vérifié depuis GitHub : stats.nba.com coupe les
serveurs, cdn.nba.com refuse (403), ESPN répond, historique compris (feuille complète d'un match de 2016).
  - tableau d'un jour : https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=AAAAMMJJ
  - résumé d'un match : https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=ID
    (feuille de match joueur par joueur, joueurs absents et leur raison, blessés annoncés).

Stockage (léger, reprenable) : basket/nba/brut/NBA<année de début>.json.gz = {saison, maj, matchs: {id: {date, type,
dom, ext, pd, pe, prol, joueurs: {équipe: [[id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb,
reb, ast, stl, blk, to, pf, pm], …]}, absents: {équipe: [[id, nom, raison], …]}, blesses: {équipe: [[id, nom,
statut], …]}}}} ; basket/nba/brut/etat.json = les jours déjà parcourus (un jour terminé n'est plus jamais redemandé).
Saison : l'année de DÉBUT (NBA2025 = 2025-26), d'après la saison ESPN de chaque match (fin de saison 2019-20 en
octobre 2020 comprise). Saison régulière (2), play-in (5) et phases finales (3) ; pas de présaison.

Paquet 796 (08/12/2026, après l'étude 795) :
  - « prol » = nombre de prolongations : périodes jouées − 4 quand ESPN les donne, sinon d'après les minutes de la
    feuille (25 minutes de plus par équipe et par prolongation). Reste 0 si la feuille n'a pas ses minutes ;
  - les matchs des étoiles (All-Star Game, Rising Stars : ESPN les range en saison régulière, avec des codes d'équipe
    hors des 30 franchises) portent « etoiles: true » ; « neutre: true » quand ESPN annonce un terrain neutre ;
  - les matchs À VENIR (du jour à J+2) vont dans un fichier à part, basket/nba/brut/a_venir.json = {du, au, matchs:
    [{id, date (UTC), dom, ext, saison, type, etoiles, neutre si ESPN le dit}]}, réécrit à chaque passage ;
  - « --completer » (sans réseau) applique prolongations et étoiles aux saisons déjà collectées ; la collecte normale
    le fait aussi d'elle-même au passage suivant.

Paquet 811 (08/12/2026, Lucas : « les quarts-temps NBA ») :
  - « quarts » = [[dom, ext], …] : les points de chaque quart-temps, puis de chaque prolongation, lus dans les
    « linescores » des deux équipes (résumé du match, à défaut tableau du jour : aucune requête de plus). Gardés
    seulement s'ils sont complets (4 périodes au moins, autant des deux côtés) et si leur somme est le score final ;
  - « --quarts » (reprise de l'historique, reprenable) : pour les matchs déjà collectés sans « quarts », redemande le
    tableau du jour du match (UNE requête par JOUR de matchs, pas par match), à défaut le résumé du match (une
    requête) ; un match qu'ESPN ne donne pas porte « essai_quarts » et n'est plus redemandé. Du plus ancien au plus
    récent, jusqu'à --minutes ; relancer tant qu'il en reste.

Ordre à chaque passage : les 3 derniers jours (résultats de la nuit), puis l'historique du plus ancien au plus récent
depuis le 01/10/2015, jusqu'à --minutes. Politesse : une requête toutes les PAUSE secondes, nouvelles tentatives
espacées, arrêt propre si ESPN répond 429.

Usage : python basket/nba/collecte_nba.py [--minutes 40] [--depuis 2015-10-01] [--echantillon DOSSIER] [--completer]
        python basket/nba/collecte_nba.py --quarts [--minutes 35]
"""
import argparse
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
BRUT = os.path.join(ICI, 'brut')
BASE = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba'
UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo collecte basket ; lecture seule)', 'Accept': 'application/json'}
PAUSE = 0.35
ESSAIS = 3
DEPUIS = dt.date(2015, 10, 1)
TYPES = {2: 'reguliere', 3: 'finales', 5: 'play_in'}
STATS = ('min', 'pts', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'blk', 'to', 'pf', 'pm')
# étiquettes ESPN → positions dans STATS (« FG » = « réussis-tentés »)
ETIQUETTES = {'MIN': ('min',), 'PTS': ('pts',), 'FG': ('fgm', 'fga'), '3PT': ('tpm', 'tpa'), 'FT': ('ftm', 'fta'),
              'OREB': ('oreb',), 'DREB': ('dreb',), 'REB': ('reb',), 'AST': ('ast',), 'STL': ('stl',), 'BLK': ('blk',),
              'TO': ('to',), 'PF': ('pf',), '+/-': ('pm',)}
# 776 : certaines feuilles (≈ 12 % en 2015-2017) n'ont pas d'étiquettes courtes mais des noms longs (« keys ») :
# lus aussi, sinon la ligne restait à zéro (premier passage du 08/12 : 434 matchs à zéro, repris par reparer())
CLES = {'MINUTES': ('min',), 'POINTS': ('pts',), 'FIELDGOALSMADE-FIELDGOALSATTEMPTED': ('fgm', 'fga'),
        'THREEPOINTFIELDGOALSMADE-THREEPOINTFIELDGOALSATTEMPTED': ('tpm', 'tpa'),
        'FREETHROWSMADE-FREETHROWSATTEMPTED': ('ftm', 'fta'), 'OFFENSIVEREBOUNDS': ('oreb',), 'DEFENSIVEREBOUNDS': ('dreb',),
        'REBOUNDS': ('reb',), 'ASSISTS': ('ast',), 'STEALS': ('stl',), 'BLOCKS': ('blk',), 'TURNOVERS': ('to',),
        'FOULS': ('pf',), 'PERSONALFOULS': ('pf',), 'PLUSMINUS': ('pm',)}
ORDRE_ESPN = ['MIN', 'FG', '3PT', 'FT', 'OREB', 'DREB', 'REB', 'AST', 'STL', 'BLK', 'TO', 'PF', '+/-', 'PTS']   # ordre habituel
FRANCHISES = ('ATL', 'BKN', 'BOS', 'CHA', 'CHI', 'CLE', 'DAL', 'DEN', 'DET', 'GS', 'HOU', 'IND', 'LAC', 'LAL', 'MEM',
              'MIA', 'MIL', 'MIN', 'NO', 'NY', 'OKC', 'ORL', 'PHI', 'PHX', 'POR', 'SA', 'SAC', 'TOR', 'UTAH', 'WSH')
JOURS_A_VENIR = 2          # 796 : matchs à venir, du jour à J+2
JOURS_BLESSES = 2          # 776 : ESPN donne les blessés du JOUR, même pour un vieux match : gardés seulement si récent


class TropDeRequetes(Exception):
    """ESPN a répondu 429 : on s'arrête proprement, reprise au passage suivant."""


def http(url, essais=ESSAIS, pause=PAUSE):
    """(statut, texte). Statut int (200, 404…) ou nom d'erreur. 429 → TropDeRequetes."""
    dernier = None
    for i in range(essais):
        time.sleep(pause * (1 + 3 * i))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise TropDeRequetes()
            if e.code in (400, 404):
                return e.code, ''
            dernier = e.code
        except Exception as e:  # noqa: BLE001
            dernier = type(e).__name__
    return dernier, ''


def lire_json(st, txt):
    try:
        return json.loads(txt) if st == 200 and txt else None
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------- lecture ESPN
def nombre(x):
    try:
        return float(str(x).replace('+', '').strip())
    except (TypeError, ValueError):
        return 0.0


def ligne_stats(etiquettes, valeurs):
    """Les valeurs ESPN d'un joueur (chaînes, « 8-15 » pour les tirs) → liste dans l'ordre de STATS."""
    v = dict.fromkeys(STATS, 0.0)
    for e, x in zip(etiquettes, valeurs):
        cles = ETIQUETTES.get(str(e).upper()) or CLES.get(str(e).upper())
        if not cles:
            continue
        if len(cles) == 2:
            a, _, b = str(x).partition('-')
            v[cles[0]], v[cles[1]] = nombre(a), nombre(b)
        else:
            v[cles[0]] = nombre(x)
    if not v['reb'] and (v['oreb'] or v['dreb']):
        v['reb'] = v['oreb'] + v['dreb']
    return [int(v[k]) if float(v[k]).is_integer() else v[k] for k in STATS]


def dico(x):
    return x if isinstance(x, dict) else {}


def liste(x):
    return x if isinstance(x, list) else []


def code_equipe(c):
    return str(dico(dico(c).get('team')).get('abbreviation') or '')


def est_etoiles(dom, ext, *textes):
    """Match des étoiles (All-Star Game, Rising Stars…) : un code d'équipe hors des 30 franchises, ou ESPN le dit."""
    if (dom and dom not in FRANCHISES) or (ext and ext not in FRANCHISES):
        return True
    t = ' '.join(str(x) for x in textes if x).upper().replace('-', ' ').replace('_', ' ')
    return 'ALL STAR' in t or 'ALLSTAR' in t or 'RISING STARS' in t


def date_utc(x):
    """« 2026-12-09T00:30Z » → datetime UTC (ou None)."""
    try:
        t = dt.datetime.fromisoformat(str(x).replace('Z', '+00:00'))
    except ValueError:
        return None
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t.astimezone(dt.timezone.utc)


def points_periodes(c):
    """Les points par période d'une équipe (« linescores » : [{value | displayValue}, …]) → [int, …], ou None si une
    période n'est pas un nombre entier ≥ 0 (ou si le champ manque)."""
    out = []
    for x in liste(dico(c).get('linescores')):
        x = dico(x)
        v = x.get('value') if x.get('value') is not None else x.get('displayValue')
        if isinstance(v, bool):
            return None
        try:
            f = float(str(v).strip())
        except (TypeError, ValueError):
            return None
        if f != f or f < 0 or f > 150 or f != int(f):
            return None
        out.append(int(f))
    return out or None


def lire_quarts(c_dom, c_ext, pd=None, pe=None):
    """811 : [[dom, ext], …] par quart-temps puis par prolongation, ou None. Exigé : 4 périodes au moins, autant des deux
    côtés, et la somme = le score final (pd, pe ; à défaut le « score » de chaque équipe)."""
    a, b = points_periodes(c_dom), points_periodes(c_ext)
    if not a or not b or len(a) != len(b) or len(a) < 4 or len(a) > 14:
        return None
    for L, sc, c in ((a, pd, c_dom), (b, pe, c_ext)):
        if sc is None:
            brut = dico(c).get('score')
            brut = dico(brut).get('value', dico(brut).get('displayValue')) if isinstance(brut, dict) else brut
            try:
                sc = float(str(brut).strip())
            except (TypeError, ValueError):
                return None
        if isinstance(sc, bool) or sum(L) != sc:
            return None
    return [[x, y] for x, y in zip(a, b)]


def quarts_valides(q, pd, pe):
    """Des « quarts » déjà lus conviennent-ils à ce score ?"""
    try:
        return (isinstance(q, list) and len(q) >= 4 and all(isinstance(x, list) and len(x) == 2 for x in q)
                and sum(x[0] for x in q) == pd and sum(x[1] for x in q) == pe)
    except TypeError:
        return False


def lire_tableau(j):
    """Tableau d'un jour → [{id, saison, type, fini, + 796 : date (UTC), dom, ext, etat, periodes, etoiles, neutre}]
    (saisons ESPN = année de FIN → année de début). Lecture défensive : un champ absent ou d'une autre forme → la
    valeur reste vide ; un événement sans id, sans saison ou d'un type non suivi est sauté."""
    out = []
    for ev in liste(dico(j).get('events')):
        ev = dico(ev)
        s = dico(ev.get('season'))
        t = s.get('type')
        comp = dico((liste(ev.get('competitions')) or [{}])[0])
        statut = dico(comp.get('status') or ev.get('status'))
        st = dico(statut.get('type'))
        try:
            annee = int(s.get('year'))
        except (TypeError, ValueError):
            continue
        if isinstance(t, bool) or t not in TYPES or not ev.get('id'):
            continue
        cpt = {dico(c).get('homeAway'): dico(c) for c in liste(comp.get('competitors'))}
        dom, ext = code_equipe(cpt.get('home')), code_equipe(cpt.get('away'))
        periodes = statut.get('period')
        if not isinstance(periodes, int) or isinstance(periodes, bool):
            periodes = max([len(liste(c.get('linescores'))) for c in cpt.values()] or [0])
        e = {'id': str(ev['id']), 'saison': annee - 1, 'type': TYPES[t], 'fini': bool(st.get('completed')),
             'date': str(comp.get('date') or ev.get('date') or ''), 'dom': dom, 'ext': ext,
             'etat': str(st.get('state') or ''), 'nom_etat': str(st.get('name') or ''), 'periodes': periodes,
             'etoiles': est_etoiles(dom, ext, dico(comp.get('type')).get('abbreviation'), ev.get('name'),
                                    *[dico(n).get('headline') for n in liste(comp.get('notes'))])}
        if isinstance(comp.get('neutralSite'), bool):
            e['neutre'] = comp['neutralSite']
        q = lire_quarts(cpt.get('home'), cpt.get('away')) if e['fini'] else None      # 811
        if q:
            e['quarts'] = q
        out.append(e)
    return out


def lire_a_venir(j, maintenant):
    """Tableau d'un jour → les matchs PAS ENCORE COMMENCÉS : [{id, date (UTC, « AAAA-MM-JJTHH:MMZ »), dom, ext, saison,
    type, etoiles, neutre (seulement si ESPN le dit)}]. Sautés : match fini, en cours, reporté ou annulé, sans date
    lisible, sans les deux équipes."""
    out = []
    for e in lire_tableau(j):
        t = date_utc(e['date'])
        if t is None or not e['dom'] or not e['ext'] or e['fini']:
            continue
        if any(x in e['nom_etat'].upper() for x in ('POSTPONED', 'CANCEL', 'SUSPENDED')):
            continue
        if e['etat'] != 'pre' and (e['etat'] or t <= maintenant):
            continue
        m = {'id': e['id'], 'date': t.strftime('%Y-%m-%dT%H:%MZ'), 'dom': e['dom'], 'ext': e['ext'], 'saison': e['saison'],
             'type': e['type'], 'etoiles': e['etoiles']}
        if 'neutre' in e:
            m['neutre'] = e['neutre']
        out.append(m)
    return out


def prol_minutes(m):
    """Nombre de prolongations d'après les minutes de la feuille (une prolongation = 25 minutes de plus par équipe) :
    on prend l'équipe qui a le MOINS de minutes (quelques feuilles gonflent une seule des deux équipes). None si la
    feuille ne permet pas de le dire (moins de 200 minutes d'un côté)."""
    try:
        mn = [sum(j[3] for j in (m.get('joueurs') or {}).get(c) or []) for c in (m.get('dom'), m.get('ext'))]
    except (TypeError, IndexError):
        return None
    if min(mn) < 200:
        return None
    return max(0, int(round((min(mn) - 240) / 25.0)))


def completer(m):
    """796 (sans réseau) : marque un match des étoiles (etoiles: true) et remplit « prol » d'après les minutes quand
    il est à 0. → True si le match a changé."""
    if est_etoiles(m.get('dom'), m.get('ext')):
        if m.get('etoiles') is True:
            return False
        m['etoiles'] = True
        return True
    if not m.get('prol'):
        p = prol_minutes(m)
        if p:
            m['prol'] = p
            return True
    return False


def choisir_etiquettes(bloc):
    """Les étiquettes des colonnes : courtes (labels / names) si elles contiennent PTS, sinon les noms longs (keys), sinon
    l'ordre habituel d'ESPN si le nombre de colonnes correspond."""
    for k in ('labels', 'names', 'keys'):
        L = bloc.get(k) or []
        if any(str(e).upper() in ('PTS', 'POINTS') for e in L):
            return L
    a = next((x.get('stats') for x in bloc.get('athletes') or [] if x.get('stats')), None)
    return ORDRE_ESPN if a and len(a) == len(ORDRE_ESPN) else []


def coherent(m):
    """La somme des points des joueurs = le score de chaque équipe."""
    return all(sum(j[4] for j in m['joueurs'].get(c, [])) == sc for c, sc in ((m['dom'], m['pd']), (m['ext'], m['pe'])))


def lire_resume(j):
    """Résumé d'un match → le match compact (voir l'en-tête), ou None si la feuille n'est pas lisible."""
    if not isinstance(j, dict):
        return None
    hdr = (((j.get('header') or {}).get('competitions')) or [{}])[0]
    cpt = {c.get('homeAway'): c for c in hdr.get('competitors') or []}
    if 'home' not in cpt or 'away' not in cpt:
        return None
    ab = lambda c: str(((c.get('team') or {}).get('abbreviation')) or '')
    dom, ext = ab(cpt['home']), ab(cpt['away'])
    m = {'date': str(hdr.get('date') or ''), 'dom': dom, 'ext': ext, 'pd': int(nombre(cpt['home'].get('score'))),
         'pe': int(nombre(cpt['away'].get('score'))), 'joueurs': {}, 'absents': {}, 'blesses': {}}
    # 796 : prolongations = périodes jouées − 4 (statut, sinon scores par période) ; à défaut, les minutes (plus bas)
    periode = dico(hdr.get('status')).get('period')
    if not isinstance(periode, (int, float)) or isinstance(periode, bool) or periode < 4:
        periode = max(len(liste(dico(c).get('linescores'))) for c in cpt.values())
    m['prol'] = max(0, int(periode) - 4)
    q = lire_quarts(cpt['home'], cpt['away'], m['pd'], m['pe'])           # 811 : scores par quart-temps et prolongation
    if q:
        m['quarts'] = q
    if hdr.get('neutralSite') is True:
        m['neutre'] = True
    for eq in ((j.get('boxscore') or {}).get('players')) or []:
        code = str(((eq.get('team') or {}).get('abbreviation')) or '')
        bloc = (eq.get('statistics') or [{}])[0]
        etq = choisir_etiquettes(bloc)
        J, A = [], []
        for a in bloc.get('athletes') or []:
            at = a.get('athlete') or {}
            pid, nom = str(at.get('id') or ''), at.get('displayName') or ''
            if not pid:
                continue
            if a.get('didNotPlay') or not a.get('stats'):
                A.append([pid, nom, a.get('reason') or ''])
                continue
            J.append([pid, nom, int(bool(a.get('starter')))] + ligne_stats(etq, a.get('stats')))
        m['joueurs'][code], m['absents'][code] = J, A
    for eq in j.get('injuries') or []:
        code = str(((eq.get('team') or {}).get('abbreviation')) or '')
        m['blesses'][code] = [[str((x.get('athlete') or {}).get('id') or ''), (x.get('athlete') or {}).get('displayName') or '',
                               x.get('status') or ''] for x in eq.get('injuries') or []]
    if not any(m['joueurs'].values()):
        return None
    completer(m)
    return m


def forme(x, prof=0):
    """La forme d'un JSON (clés, types), pour l'échantillon : jamais les valeurs en masse."""
    if prof > 5:
        return '…'
    if isinstance(x, dict):
        return {k: forme(v, prof + 1) for k, v in list(x.items())[:30]}
    if isinstance(x, list):
        return [len(x), forme(x[0], prof + 1)] if x else [0]
    return type(x).__name__


# ------------------------------------------------------------------------------------------------- stockage
def chemin(saison):
    return os.path.join(BRUT, f'NBA{saison}.json.gz')


def lire_saison(saison):
    try:
        with gzip.open(chemin(saison), 'rt', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'saison': saison, 'matchs': {}}


def ecrire_saison(doc):
    os.makedirs(BRUT, exist_ok=True)
    tmp = chemin(doc['saison']) + '.tmp'
    with gzip.GzipFile(tmp, 'wb', compresslevel=9, mtime=0) as f:            # mtime 0 : mêmes octets si rien ne change
        f.write(json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'))
    os.replace(tmp, chemin(doc['saison']))


def lire_etat():
    try:
        with open(os.path.join(BRUT, 'etat.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'jours_faits': []}


def ecrire_etat(etat):
    os.makedirs(BRUT, exist_ok=True)
    etat['jours_faits'] = sorted(set(etat['jours_faits']))
    with open(os.path.join(BRUT, 'etat.json'), 'w', encoding='utf-8') as f:
        json.dump(etat, f, separators=(',', ':'))


def chemin_a_venir():
    return os.path.join(BRUT, 'a_venir.json')


def lire_fichier_a_venir():
    try:
        with open(chemin_a_venir(), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get('matchs'), list) else {'matchs': []}
    except (OSError, ValueError):
        return {'matchs': []}


def collecter_a_venir(aujourd_hui, maintenant, get=http, journal=print, ech=None):
    """796 : les matchs à venir, du jour à J+2 → basket/nba/brut/a_venir.json = {du, au, matchs: [{id, date (UTC), dom,
    ext, saison, type, etoiles, neutre}]}, triés par date. On demande aussi la veille (la « journée » d'ESPN est celle
    de l'Amérique : à 3 h UTC, les matchs de la soirée sont encore rangés la veille). Un tableau illisible → on garde
    pour ce passage les matchs à venir déjà connus. Le fichier n'est réécrit que s'il change."""
    jours = [aujourd_hui + dt.timedelta(days=k) for k in range(-1, JOURS_A_VENIR + 1)]
    vus, rate = {}, 0
    for d in jours:
        j = lire_json(*get(f'{BASE}/scoreboard?dates={d:%Y%m%d}'))
        if j is None:
            rate += 1
            continue
        A = lire_a_venir(j, maintenant)
        for m in A:
            vus[m['id']] = m
        if ech is not None and A and 'a_venir' not in ech:           # la forme d'un match à venir, pour contrôle
            ev = next((dico(e) for e in liste(j.get('events')) if str(dico(e).get('id')) == A[0]['id']), {})
            ech['a_venir'] = {'evenement': forme({k: v for k, v in ev.items() if k != 'competitions'}),
                              'competition': forme(dico((liste(ev.get('competitions')) or [{}])[0])), 'lu': A[0]}
    ancien = lire_fichier_a_venir()
    if rate:
        if rate == len(jours):
            journal('Matchs à venir : aucun tableau lisible, fichier gardé tel quel.')
            return None
        for m in ancien['matchs']:
            t = date_utc(dico(m).get('date'))
            if t is not None and t > maintenant and m.get('id') and m['id'] not in vus:
                vus[m['id']] = m
    doc = {'du': aujourd_hui.isoformat(), 'au': jours[-1].isoformat(),
           'matchs': sorted(vus.values(), key=lambda m: (m['date'], m['id']))}
    if doc != ancien:
        os.makedirs(BRUT, exist_ok=True)
        with open(chemin_a_venir() + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, indent=0, sort_keys=True)
        os.replace(chemin_a_venir() + '.tmp', chemin_a_venir())
    journal(f'Matchs à venir ({doc["du"]} → {doc["au"]}) : {len(doc["matchs"])}'
            + (f' ; {rate} tableau(x) illisible(s)' if rate else '')
            + (f' ; dont {sum(1 for m in doc["matchs"] if m["etoiles"])} des étoiles' if any(m['etoiles'] for m in doc['matchs']) else ''))
    return doc


# ------------------------------------------------------------------------------------------------- 873 : calendrier
# 873 (11/12/2026, Lucas : « oui » à la projection NBA, calendrier relu une fois par jour) : le calendrier COMPLET de
# la saison régulière (le tableau d'ESPN, jour par jour, la même lecture que lire_tableau) → basket/nba/brut/
# calendrier.json = {saison, jours: {AAAA-MM-JJ: {vu: AAAA-MM-JJ, matchs: [{id, date, dom, ext, type, etoiles, fini,
# etat, neutre?}]}}}. Politesse : un jour des CAL_PROCHE prochains jours est relu une fois par jour ; un jour plus
# lointain une fois tous les CAL_RELIRE jours ; au plus CAL_MAX requêtes par passage (le plus proche d'abord). En
# régime de croisière : une vingtaine de requêtes par jour. Les jours passés sortent du fichier.
CAL_PROCHE = 14
CAL_RELIRE = 7
CAL_MAX = 150


def chemin_calendrier():
    return os.path.join(BRUT, 'calendrier.json')


def lire_fichier_calendrier():
    try:
        with open(chemin_calendrier(), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get('jours'), dict) else {'jours': {}}
    except (OSError, ValueError):
        return {'jours': {}}


def saison_de(jour):
    """Année de DÉBUT de la saison qui couvre ce jour (août → juillet)."""
    return jour.year if jour.month >= 8 else jour.year - 1


def jours_calendrier(aujourd_hui, cal):
    """Les jours à (re)lire, du plus proche au plus lointain : de la veille au 20 avril de la fin de saison."""
    saison = saison_de(aujourd_hui)
    fin = dt.date(saison + 1, 4, 20)
    d = max(aujourd_hui - dt.timedelta(days=1), dt.date(saison, 10, 1))
    out = []
    while d <= fin:
        vu = (cal.get('jours') or {}).get(d.isoformat(), {}).get('vu')
        age = (aujourd_hui - dt.date.fromisoformat(vu)).days if vu else None
        proche = d <= aujourd_hui + dt.timedelta(days=CAL_PROCHE)
        if age is None or (proche and age >= 1) or age >= CAL_RELIRE:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def collecter_calendrier(aujourd_hui, get=http, journal=print, maxi=CAL_MAX):
    """873 : met à jour basket/nba/brut/calendrier.json (voir plus haut). Rend le document."""
    cal = lire_fichier_calendrier()
    saison = saison_de(aujourd_hui)
    if cal.get('saison') != saison:
        cal = {'saison': saison, 'jours': {}}
    lus = rate = 0
    for d in jours_calendrier(aujourd_hui, cal)[:maxi]:
        j = lire_json(*get(f'{BASE}/scoreboard?dates={d:%Y%m%d}'))
        if j is None:
            rate += 1
            continue
        L = []
        for e in lire_tableau(j):
            if not e['dom'] or not e['ext']:
                continue
            m = {k: e[k] for k in ('id', 'date', 'dom', 'ext', 'type', 'etoiles', 'fini', 'etat')}
            if 'neutre' in e:
                m['neutre'] = e['neutre']
            L.append(m)
        cal['jours'][d.isoformat()] = {'vu': aujourd_hui.isoformat(), 'matchs': sorted(L, key=lambda m: (m['date'], m['id']))}
        lus += 1
    limite = (aujourd_hui - dt.timedelta(days=1)).isoformat()
    cal['jours'] = {k: v for k, v in sorted(cal['jours'].items()) if k >= limite}
    if lus:
        os.makedirs(BRUT, exist_ok=True)
        with open(chemin_calendrier() + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(cal, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        os.replace(chemin_calendrier() + '.tmp', chemin_calendrier())
    n = sum(1 for v in cal['jours'].values() for m in v['matchs'] if m['type'] == 'reguliere' and not m['fini'] and not m['etoiles'])
    journal(f'Calendrier NBA : {lus} jour(s) relu(s){f", {rate} illisible(s)" if rate else ""} ; {n} matchs de saison régulière à jouer.')
    return cal


def juillet_2021(d):
    """894 : du 1er au 22 juillet 2021, la fin des play-offs 2020-21 (finale MIL-PHX du 6 au 20 juillet)."""
    return d.year == 2021 and d.month == 7 and d.day <= 22

def jours_a_parcourir(aujourd_hui, faits, depuis=DEPUIS):
    """Les 3 derniers jours d'abord (toujours), puis l'historique non encore parcouru, du plus ancien au plus récent.
    Juillet à fin septembre sautés (intersaison), sauf 2020 (saison 2019-20 finie en octobre dans la bulle) et
    juillet 2021 jusqu'au 22 (894, Lucas : la finale 2020-21 MIL-PHX s'est jouée du 6 au 20 juillet 2021 ; sautée
    jusque-là, elle manquait aux données et au palmarès)."""
    recents = [aujourd_hui - dt.timedelta(days=k) for k in (1, 2, 3)]
    out, d = list(recents), depuis
    faits = set(faits)
    while d < aujourd_hui - dt.timedelta(days=3):
        if (d.month not in (7, 8, 9) or d.year == 2020 or juillet_2021(d)) and d.isoformat() not in faits:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


# ------------------------------------------------------------------------------------------------- collecte
def collecter(minutes=40, aujourd_hui=None, get=http, journal=print, echantillon='', depuis=DEPUIS, maintenant=None):
    if maintenant is None:
        maintenant = (dt.datetime.now(dt.timezone.utc) if aujourd_hui is None
                      else dt.datetime.combine(aujourd_hui, dt.time(0), dt.timezone.utc))
    aujourd_hui = aujourd_hui or maintenant.date()
    fin = time.time() + 60 * minutes
    etat = lire_etat()
    saisons, modifiees = {}, set()
    nouveaux = jours = incoherents = 0
    ech = {}
    try:
        collecter_a_venir(aujourd_hui, maintenant, get, journal, ech if echantillon else None)     # 796 : d'abord, c'est court (4 tableaux)
        try:
            collecter_calendrier(aujourd_hui, get, journal)          # 873 : le calendrier complet (projection de fin de saison)
        except TropDeRequetes:
            raise
        except Exception as x:  # noqa: BLE001 — jamais bloquant pour la collecte
            journal(f'Calendrier NBA : échec ({type(x).__name__}).')
        # 776 : d'abord les réparations (au plus 30 % du temps), puis les jours
        reparer(saisons, modifiees, min(fin, time.time() + 0.3 * 60 * minutes), get, journal, ech if echantillon else None)
        for d in jours_a_parcourir(aujourd_hui, etat['jours_faits'], depuis):
            if time.time() > fin:
                journal(f'Temps écoulé : reprise au prochain passage (dernier jour vu {d}).')
                break
            st, txt = get(f'{BASE}/scoreboard?dates={d:%Y%m%d}')
            j = lire_json(st, txt)
            if j is None:
                journal(f'{d} : tableau illisible ({st})')
                continue
            if echantillon and 'tableau' not in ech and j.get('events'):
                ech['tableau'] = forme(j)
            evs = lire_tableau(j)
            tout_fini = True
            for ev in evs:
                doc = saisons.get(ev['saison']) or saisons.setdefault(ev['saison'], lire_saison(ev['saison']))
                if ev['id'] in doc['matchs']:
                    continue
                if not ev['fini']:
                    tout_fini = False
                    continue
                st2, txt2 = get(f'{BASE}/summary?event={ev["id"]}')
                r = lire_json(st2, txt2)
                if echantillon and 'resume' not in ech and r:
                    ech['resume'] = forme(r)
                m = lire_resume(r)
                if m is None:
                    tout_fini = False
                    journal(f'{d} : feuille {ev["id"]} illisible ({st2})')
                    continue
                m['type'] = ev['type']
                if not m['prol'] and ev['periodes'] > 4 and not m.get('etoiles'):
                    m['prol'] = ev['periodes'] - 4                    # 796 : le tableau du jour le dit quand le résumé se tait
                if 'quarts' not in m and quarts_valides(ev.get('quarts'), m['pd'], m['pe']):
                    m['quarts'] = ev['quarts']                        # 811 : le tableau du jour quand le résumé se tait
                if ev['etoiles']:
                    m['etoiles'] = True
                if ev.get('neutre') is True:
                    m['neutre'] = True
                if d < aujourd_hui - dt.timedelta(days=JOURS_BLESSES):
                    m['blesses'] = {}                                  # 776 : blessés du jour, pas ceux du match
                if not coherent(m):
                    incoherents += 1
                    if echantillon and 'bloc_incoherent' not in ech:
                        b = (((r.get('boxscore') or {}).get('players')) or [{}])[0].get('statistics') or [{}]
                        ech['bloc_incoherent'] = {'id': ev['id'], 'champs': sorted(b[0].keys()),
                                                  **{k: b[0].get(k) for k in ('labels', 'names', 'keys') if k in b[0]},
                                                  'stats_1er': ((b[0].get('athletes') or [{}])[0]).get('stats')}
                doc['matchs'][ev['id']] = m
                modifiees.add(ev['saison'])
                nouveaux += 1
                if nouveaux % 100 == 0:
                    for s in modifiees:
                        ecrire_saison(saisons[s])
                    ecrire_etat(etat)
                    journal(f'    … {nouveaux} feuilles (jour {d})')
            jours += 1
            if tout_fini and d < aujourd_hui - dt.timedelta(days=3):
                etat['jours_faits'].append(d.isoformat())
    except TropDeRequetes:
        journal('ESPN demande de ralentir (429) : arrêt propre, reprise au prochain passage.')
    for s in modifiees:
        ecrire_saison(saisons[s])
    ecrire_etat(etat)
    if echantillon:
        os.makedirs(echantillon, exist_ok=True)
        with open(os.path.join(echantillon, 'formes_espn.json'), 'w', encoding='utf-8') as f:
            json.dump(ech, f, ensure_ascii=False, indent=1)
    par_saison = {s: len(lire_saison(s)['matchs']) for s in sorted(modifiees)}
    journal(f'{jours} jours parcourus, {nouveaux} nouvelles feuilles ({incoherents} où points des joueurs ≠ score) ; par saison : {par_saison} ; '
            f'{len(etat["jours_faits"])} jours terminés en tout.')
    return nouveaux


def reparer(saisons, modifiees, fin, get, journal, ech=None):
    """776 : reprend, dans toutes les saisons déjà collectées, les feuilles incohérentes (points des joueurs ≠ score, en
    pratique des lignes à zéro) en redemandant le résumé du match, et retire les blessés des matchs passés (ESPN donnait
    ceux du jour). Plafonné par le temps restant."""
    import glob
    for f in sorted(glob.glob(os.path.join(BRUT, 'NBA*.json.gz'))):
        s = int(os.path.basename(f)[3:7])
        doc = saisons.get(s) or saisons.setdefault(s, lire_saison(s))
        a_reprendre = [i for i, m in doc['matchs'].items() if not coherent(m) and not m.get('essai_reparation')]
        n796 = sum([completer(m) for m in doc['matchs'].values()])     # 796 : prolongations et matchs des étoiles (sans réseau)
        if n796:
            modifiees.add(s)
            journal(f'Saison {s} : {n796} matchs complétés (prolongations d\'après les minutes, matchs des étoiles).')
        for m in doc['matchs'].values():
            if m.get('blesses') and m.get('date', '')[:10] < (dt.date.today() - dt.timedelta(days=JOURS_BLESSES + 1)).isoformat():
                m['blesses'] = {}
                modifiees.add(s)
        n = ok = 0
        for i in a_reprendre:
            if time.time() > fin:
                break
            st, txt = get(f'{BASE}/summary?event={i}')
            r = lire_json(st, txt)
            m = lire_resume(r)
            n += 1
            if m is not None and coherent(m):
                m['type'], m['blesses'] = doc['matchs'][i].get('type'), {}
                if doc['matchs'][i].get('neutre') is True:
                    m['neutre'] = True
                for k in ('quarts', 'essai_quarts'):                    # 811 : ce qui était connu reste
                    if k not in m and k in doc['matchs'][i] and (k != 'quarts' or quarts_valides(doc['matchs'][i][k], m['pd'], m['pe'])):
                        m[k] = doc['matchs'][i][k]
                doc['matchs'][i] = m
                ok += 1
                modifiees.add(s)
            else:
                doc['matchs'][i]['essai_reparation'] = 1                # une seule tentative : la feuille d'ESPN est ainsi
                modifiees.add(s)
            if not ok and ech is not None and 'bloc_incoherent' not in ech and r:
                b = (((r.get('boxscore') or {}).get('players')) or [{}])[0].get('statistics') or [{}]
                ech['bloc_incoherent'] = {'id': i, 'champs': sorted(b[0].keys()),
                                          **{k: b[0].get(k) for k in ('labels', 'names', 'keys') if k in b[0]},
                                          'stats_1er': ((b[0].get('athletes') or [{}])[0]).get('stats')}
        if a_reprendre:
            journal(f'Saison {s} : {len(a_reprendre)} feuilles incohérentes, {n} reprises, {ok} corrigées.')


def completer_tout(journal=print):
    """796, sans réseau (« --completer ») : prolongations et matchs des étoiles dans toutes les saisons déjà collectées.
    La collecte normale le fait aussi à chaque passage (reparer). → {saison: matchs complétés}."""
    import glob
    out = {}
    for f in sorted(glob.glob(os.path.join(BRUT, 'NBA????.json.gz'))):
        s = int(os.path.basename(f)[3:7])
        doc = lire_saison(s)
        n = sum([completer(m) for m in doc['matchs'].values()])
        if n:
            ecrire_saison(doc)
        M = doc['matchs'].values()
        out[s] = n
        journal(f'Saison {s} : {n} matchs complétés ; {sum(1 for m in M if m.get("prol"))} avec prolongation, '
                f'{sum(1 for m in M if m.get("etoiles"))} des étoiles, '
                f'{sum(1 for m in M if not m.get("etoiles") and prol_minutes(m) is None)} feuilles sans minutes (prolongation inconnue).')
    return out


# ------------------------------------------------------------------------------------------------- 811 : --quarts
def jour_espn(date_iso):
    """Le jour du tableau ESPN (jour d'Amérique) d'un match d'après sa date UTC : 6 heures plus tôt (un match du soir
    à New York ou à Los Angeles commence après minuit UTC). None si la date n'est pas lisible."""
    t = date_utc(date_iso)
    return (t - dt.timedelta(hours=6)).date() if t is not None else None


def collecter_quarts(minutes=35, get=http, journal=print, saisons=None):
    """811 (« --quarts », reprenable) : remplit « quarts » des matchs déjà collectés qui ne l'ont pas. Par saison, du
    plus ancien au plus récent ; par jour de matchs : UN tableau du jour (les matchs du jour d'un coup), puis, pour un
    match que le tableau ne donne pas, le résumé du match (une requête). Un match sans quarts
    lisibles chez ESPN porte « essai_quarts: 1 » (plus redemandé) ; un tableau ou un résumé ILLISIBLE (panne) ne marque
    rien : il sera redemandé au passage suivant. Écrit la saison tous les 40 jours et à la fin ; s'arrête à --minutes
    ou si ESPN répond 429. → {'remplis', 'sans', 'restent', 'requetes'}."""
    import glob
    fin = time.time() + 60 * minutes
    remplis = sans = requetes = 0
    restent = {}
    stop = None
    if saisons is None:
        saisons = [int(os.path.basename(f)[3:7]) for f in sorted(glob.glob(os.path.join(BRUT, 'NBA????.json.gz')))]

    def demander(url):
        nonlocal requetes
        requetes += 1
        return lire_json(*get(url))

    for s in saisons:
        doc = lire_saison(s)
        par_jour = {}
        for i, m in doc['matchs'].items():
            m = dico(m)
            if quarts_valides(m.get('quarts'), m.get('pd'), m.get('pe')) or m.get('essai_quarts'):
                continue
            par_jour.setdefault(jour_espn(m.get('date')), []).append(i)
        a_faire = sum(len(v) for v in par_jour.values())
        if not a_faire:
            continue
        if stop:
            restent[s] = a_faire
            continue
        change = n_s = jours = 0
        try:
            for d in sorted(par_jour, key=lambda x: (x is None, x or dt.date.min)):
                if time.time() > fin:
                    stop = 'temps'
                    break
                vus, lisible = {}, d is None
                if d is not None:
                    j = demander(f'{BASE}/scoreboard?dates={d:%Y%m%d}')
                    if j is not None:
                        lisible = True
                        vus = {e['id']: e.get('quarts') for e in lire_tableau(j)}
                for i in par_jour[d]:
                    m = doc['matchs'][i]
                    q = vus.get(i)
                    if not quarts_valides(q, m.get('pd'), m.get('pe')):
                        if not lisible or time.time() > fin:
                            continue                                    # panne ou plus de temps : au passage suivant
                        r = demander(f'{BASE}/summary?event={i}')
                        if r is None:
                            continue
                        hdr = dico((liste(dico(r.get('header')).get('competitions')) or [{}])[0])
                        cpt = {dico(c).get('homeAway'): dico(c) for c in liste(hdr.get('competitors'))}
                        q = lire_quarts(cpt.get('home'), cpt.get('away'), m.get('pd'), m.get('pe'))
                    if q:
                        m['quarts'] = q
                        remplis += 1
                        n_s += 1
                    else:
                        m['essai_quarts'] = 1
                        sans += 1
                    change += 1
                jours += 1
                if change and jours % 40 == 0:
                    ecrire_saison(doc)
                    change = 0
        except TropDeRequetes:
            stop = '429'
        if change:
            ecrire_saison(doc)
        reste = sum(1 for m in doc['matchs'].values()
                    if not quarts_valides(m.get('quarts'), m.get('pd'), m.get('pe')) and not m.get('essai_quarts'))
        if reste:
            restent[s] = reste
        journal(f'Saison {s} : {n_s} matchs avec leurs quarts-temps en plus, {reste} à reprendre.')
    total = sum(restent.values())
    journal(f'Quarts-temps NBA : {remplis} matchs remplis, {sans} sans quarts chez ESPN, {requetes} requêtes ; '
            + ('ESPN demande de ralentir (429), ' if stop == '429' else '')
            + (f'RESTE {total} matchs : relancer le mode quarts.' if total else 'TERMINÉ, tous les matchs collectés ont été vus.'))
    return {'remplis': remplis, 'sans': sans, 'restent': total, 'requetes': requetes}


# ------------------------------------------------------------------------------------------------- 935 : postes
# 13/12/2026 (paquet 935, Lucas : « la défense de l'adversaire par poste ») : le poste de chaque joueur, lu dans l'effectif
# des 30 franchises (ESPN, 31 requêtes, une fois par jour au plus) : basket/nba/brut/postes.json = {maj, jour, joueurs:
# {id ESPN: poste ESPN (PG, SG, SF, PF, C, G, F…)}}. Un joueur qui a quitté la ligue garde son dernier poste connu.
def chemin_postes():
    return os.path.join(BRUT, 'postes.json')


def _postes_de(x, out):
    """Tous les {id, position.abbreviation} d'une réponse ESPN, à toute profondeur."""
    if isinstance(x, dict):
        p = x.get('position')
        if x.get('id') is not None and isinstance(p, dict) and p.get('abbreviation'):
            out[str(x['id'])] = str(p['abbreviation']).upper()
        for v in x.values():
            _postes_de(v, out)
    elif isinstance(x, list):
        for v in x:
            _postes_de(v, out)
    return out


def collecter_postes(get=http, journal=print, aujourd_hui=None):
    jour = (aujourd_hui or dt.date.today()).isoformat()
    try:
        with open(chemin_postes(), encoding='utf-8') as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {'joueurs': {}}
    if doc.get('jour') == jour:
        journal('Postes NBA : déjà faits aujourd\'hui')
        return 0
    st, txt = get(f'{BASE}/teams')
    T = []
    for d in _iter_dicts(lire_json(st, txt)):
        t = d.get('team') if isinstance(d.get('team'), dict) else None
        if t and t.get('id') and t.get('abbreviation') in FRANCHISES:
            T.append(str(t['id']))
    T = sorted(set(T))
    n = 0
    for tid in T:
        try:
            st, txt = get(f'{BASE}/teams/{tid}/roster')
        except TropDeRequetes:
            break
        P = _postes_de(lire_json(st, txt), {})
        doc['joueurs'].update(P)
        n += len(P)
    if n:
        doc.update(jour=jour, maj=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'))
        os.makedirs(BRUT, exist_ok=True)
        with open(chemin_postes(), 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    journal(f'Postes NBA : {len(T)} effectifs, {n} joueurs lus, {len(doc["joueurs"])} connus')
    return n


def _iter_dicts(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _iter_dicts(v)
    elif isinstance(x, list):
        for v in x:
            yield from _iter_dicts(v)


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--minutes', type=float, default=40)
    a.add_argument('--depuis', default=DEPUIS.isoformat())
    a.add_argument('--echantillon', default='')
    a.add_argument('--completer', action='store_true', help='sans réseau : prolongations et matchs des étoiles, puis s\'arrête')
    a.add_argument('--quarts', action='store_true', help='811 : reprise des scores par quart-temps des matchs déjà collectés, puis s\'arrête')
    a.add_argument('--postes', action='store_true', help='935 : postes des joueurs (effectifs ESPN), puis s\'arrête')
    o = a.parse_args(argv)
    if o.postes:
        collecter_postes()
        return 0
    if o.quarts:
        collecter_quarts(o.minutes)
        return 0
    if o.completer:
        completer_tout()
        return 0
    collecter(o.minutes, echantillon=o.echantillon, depuis=dt.date.fromisoformat(o.depuis))
    return 0


if __name__ == '__main__':
    sys.exit(main())
