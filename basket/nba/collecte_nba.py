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
octobre 2020 comprise). Saison régulière (2), play-in (5) et phases finales (3) ; ni présaison ni All-Star.

Ordre à chaque passage : les 3 derniers jours (résultats de la nuit), puis l'historique du plus ancien au plus récent
depuis le 01/10/2015, jusqu'à --minutes. Politesse : une requête toutes les PAUSE secondes, nouvelles tentatives
espacées, arrêt propre si ESPN répond 429.

Usage : python basket/nba/collecte_nba.py [--minutes 40] [--depuis 2015-10-01] [--echantillon DOSSIER]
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


def lire_tableau(j):
    """Tableau d'un jour → [{id, saison, type, fini}] (saisons ESPN = année de FIN → année de début)."""
    out = []
    for ev in (j or {}).get('events') or []:
        s = ev.get('season') or {}
        t = s.get('type')
        comp = (ev.get('competitions') or [{}])[0]
        st = ((comp.get('status') or ev.get('status') or {}).get('type') or {})
        if t not in TYPES or not ev.get('id') or not s.get('year'):
            continue
        out.append({'id': str(ev['id']), 'saison': int(s['year']) - 1, 'type': TYPES[t], 'fini': bool(st.get('completed'))})
    return out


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
    periode = ((hdr.get('status') or {}).get('period'))
    m['prol'] = max(0, int(periode) - 4) if isinstance(periode, (int, float)) else 0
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


def jours_a_parcourir(aujourd_hui, faits, depuis=DEPUIS):
    """Les 3 derniers jours d'abord (toujours), puis l'historique non encore parcouru, du plus ancien au plus récent.
    Juillet à fin septembre sautés (intersaison), sauf 2020 (saison 2019-20 finie en octobre dans la bulle)."""
    recents = [aujourd_hui - dt.timedelta(days=k) for k in (1, 2, 3)]
    out, d = list(recents), depuis
    faits = set(faits)
    while d < aujourd_hui - dt.timedelta(days=3):
        if (d.month not in (7, 8, 9) or d.year == 2020) and d.isoformat() not in faits:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


# ------------------------------------------------------------------------------------------------- collecte
def collecter(minutes=40, aujourd_hui=None, get=http, journal=print, echantillon='', depuis=DEPUIS):
    aujourd_hui = aujourd_hui or dt.datetime.now(dt.timezone.utc).date()
    fin = time.time() + 60 * minutes
    etat = lire_etat()
    saisons, modifiees = {}, set()
    nouveaux = jours = incoherents = 0
    ech = {}
    try:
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


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--minutes', type=float, default=40)
    a.add_argument('--depuis', default=DEPUIS.isoformat())
    a.add_argument('--echantillon', default='')
    o = a.parse_args(argv)
    collecter(o.minutes, echantillon=o.echantillon, depuis=dt.date.fromisoformat(o.depuis))
    return 0


if __name__ == '__main__':
    sys.exit(main())
