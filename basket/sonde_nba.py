#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/sonde_nba.py — paquet 761 (08/12/2026, Lucas : « ok pour la NBA »). Sonde lancée À LA MAIN depuis GitHub : quelles
sources NBA gratuites répondent depuis un serveur GitHub, et jusqu'où remonte l'historique ? Rien n'est écrit dans le
dépôt ; un échantillon (formes des réponses, jamais de données brutes en masse) part en artefact. Aucune cote.

  (a) stats.nba.com — connu pour couper les serveurs (AWS, Azure…) : on vérifie, une requête, 20 s au plus ;
  (b) cdn.nba.com — calendrier de la saison, tableau du jour, feuille d'un match récent (joueurs, minutes, statistiques,
      joueurs inactifs) et feuilles anciennes (2010, 2015, 2019, 2022, 2025) : jusqu'où remonte l'historique ?
  (c) rapport officiel des blessures (PDF, plusieurs fois par jour) : le dernier publié, lisible ?
  (d) ESPN (secours) : tableau d'un jour ancien et résumé d'un match (feuille, blessés).

Usage : python basket/sonde_nba.py [--echantillon DOSSIER]
"""
import argparse
import datetime as dt
import io
import json
import os
import re
import time
import urllib.error
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
      'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'en-US,en;q=0.9'}
STATS_NBA = {**UA, 'Referer': 'https://www.nba.com/', 'Origin': 'https://www.nba.com', 'x-nba-stats-origin': 'stats',
             'x-nba-stats-token': 'true'}
CDN = 'https://cdn.nba.com/static/json'
SAISONS_ANCIENNES = (10, 15, 19, 22, 25)           # feuilles anciennes à tester : 0021000001, 0021500001…
ET_DECALAGE = -5                                   # heure de New York en hiver (le rapport des blessures est daté ainsi)


def get(url, headers=None, timeout=30, octets=False):
    time.sleep(0.4)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or UA), timeout=timeout) as r:
            x = r.read()
            return r.status, (x if octets else x.decode('utf-8', 'replace'))
    except urllib.error.HTTPError as e:
        return e.code, b'' if octets else ''
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, b'' if octets else ''


def forme(x, prof=0):
    """La forme d'un JSON (clés, types, longueurs), jamais les valeurs en masse."""
    if prof > 4:
        return '…'
    if isinstance(x, dict):
        return {k: forme(v, prof + 1) for k, v in list(x.items())[:25]}
    if isinstance(x, list):
        return [len(x), forme(x[0], prof + 1)] if x else [0]
    return type(x).__name__


def id_match(saison2, n=1, type_='2'):
    """Identifiant NBA d'un match : 00 + type (2 = saison régulière) + année de début sur 2 chiffres + numéro sur 5."""
    return f'00{type_}{saison2:02d}{n:05d}'


def lire_json(code, x):
    try:
        return json.loads(x) if code == 200 and x else None
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------- (a)
def sonde_stats(journal):
    hier = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime('%m/%d/%Y')
    t0 = time.time()
    code, x = get(f'https://stats.nba.com/stats/scoreboardv2?GameDate={hier}&LeagueID=00&DayOffset=0', STATS_NBA, timeout=20)
    journal.append(f'(a) stats.nba.com → {code}, {len(x)} caractères, {time.time() - t0:.0f} s')
    return {'code': code, 'taille': len(x)}


# ------------------------------------------------------------------------------------------------- (b)
def joueurs_feuille(j):
    g = (j or {}).get('game') or {}
    out = {}
    for c in ('homeTeam', 'awayTeam'):
        P = (g.get(c) or {}).get('players') or []
        out[c] = {'joueurs': len(P), 'ont_joue': sum(1 for p in P if p.get('played') == '1'),
                  'inactifs': sum(1 for p in P if p.get('status') == 'INACTIVE'),
                  'raisons': sorted({str(p.get('notPlayingReason')) for p in P if p.get('notPlayingReason')})[:8],
                  'stats': sorted(((P[0].get('statistics') or {}) if P else {}).keys())}
    return out


def sonde_cdn(journal):
    out = {}
    code, x = get(f'{CDN}/staticData/scheduleLeagueV2_1.json')
    j = lire_json(code, x)
    jours = ((j or {}).get('leagueSchedule') or {}).get('gameDates') or []
    matchs = [g for d in jours for g in d.get('games') or []]
    joues = [g for g in matchs if g.get('gameStatus') == 3]
    a_venir = [g for g in matchs if g.get('gameStatus') == 1]
    out['calendrier'] = {'code': code, 'saison': ((j or {}).get('leagueSchedule') or {}).get('seasonYear'), 'matchs': len(matchs),
                         'joues': len(joues), 'a_venir': len(a_venir), 'forme_match': forme(matchs[0]) if matchs else None}
    journal.append(f"(b) calendrier → {code}, saison {out['calendrier']['saison']}, {len(matchs)} matchs ({len(joues)} joués, "
                   f"{len(a_venir)} à venir)")
    code, x = get(f'{CDN}/liveData/scoreboard/todaysScoreboard_00.json')
    j = lire_json(code, x)
    out['tableau_du_jour'] = {'code': code, 'matchs': len(((j or {}).get('scoreboard') or {}).get('games') or [])}
    journal.append(f"(b) tableau du jour → {code}, {out['tableau_du_jour']['matchs']} matchs")
    if joues:
        gid = joues[-1].get('gameId')
        code, x = get(f'{CDN}/liveData/boxscore/boxscore_{gid}.json')
        j = lire_json(code, x)
        out['feuille_recente'] = {'id': gid, 'code': code, 'joueurs': joueurs_feuille(j)}
        if j:
            out['feuille_recente']['forme'] = forme(j)
        jr = out['feuille_recente']['joueurs']
        journal.append(f"(b) feuille récente {gid} → {code}, {jr.get('homeTeam', {}).get('joueurs', 0)} + "
                       f"{jr.get('awayTeam', {}).get('joueurs', 0)} joueurs, inactifs "
                       f"{jr.get('homeTeam', {}).get('inactifs', 0) + jr.get('awayTeam', {}).get('inactifs', 0)}, "
                       f"{len(jr.get('homeTeam', {}).get('stats', []))} statistiques par joueur")
    if a_venir:
        gid = a_venir[0].get('gameId')
        code, x = get(f'{CDN}/liveData/boxscore/boxscore_{gid}.json')
        out['feuille_a_venir'] = {'id': gid, 'code': code, 'taille': len(x)}
        journal.append(f'(b) feuille du prochain match {gid} → {code}, {len(x)} caractères')
    out['anciennes'] = {}
    for s in SAISONS_ANCIENNES:
        gid = id_match(s, 100)
        code, x = get(f'{CDN}/liveData/boxscore/boxscore_{gid}.json')
        j = lire_json(code, x)
        jr = joueurs_feuille(j) if j else {}
        out['anciennes'][gid] = {'code': code, 'joueurs': sum(v['joueurs'] for v in jr.values()) if jr else 0}
        journal.append(f"(b) feuille ancienne 20{s:02d}-{s + 1:02d} ({gid}) → {code}, {out['anciennes'][gid]['joueurs']} joueurs")
    return out


# ------------------------------------------------------------------------------------------------- (c)
def noms_rapports(maintenant_utc, heures=30):
    """Noms possibles du rapport des blessures sur les dernières heures (heure de New York), du plus récent au plus
    ancien : formats 2025 (« _05PM ») et 2026 (« _03_15PM », tous les quarts d'heure)."""
    t = (maintenant_utc + dt.timedelta(hours=ET_DECALAGE)).replace(second=0, microsecond=0)
    t = t.replace(minute=t.minute - t.minute % 15)
    out = []
    for k in range(heures * 4):
        x = t - dt.timedelta(minutes=15 * k)
        h12 = x.hour % 12 or 12
        ap = 'AM' if x.hour < 12 else 'PM'
        out.append(f'Injury-Report_{x:%Y-%m-%d}_{h12:02d}_{x.minute:02d}{ap}.pdf')
        if x.minute == 0:
            out.append(f'Injury-Report_{x:%Y-%m-%d}_{h12:02d}{ap}.pdf')
    return out


def lire_rapport(pdf):
    try:
        from pypdf import PdfReader
    except ImportError:
        return {'lisible': None, 'note': 'pypdf absent'}
    try:
        txt = '\n'.join((p.extract_text() or '') for p in PdfReader(io.BytesIO(pdf)).pages)
    except Exception as e:  # noqa: BLE001
        return {'lisible': False, 'note': type(e).__name__}
    statuts = {s: len(re.findall(r'\b' + s + r'\b', txt)) for s in ('Out', 'Questionable', 'Doubtful', 'Probable', 'Available')}
    return {'lisible': True, 'pages': txt.count('Page '), 'statuts': statuts, 'repos': len(re.findall(r'\bRest\b', txt)),
            'non_transmis': txt.count('NOT YET SUBMITTED'), 'extrait_forme': [ligne[:60] for ligne in txt.splitlines()[:6]]}


def sonde_blessures(journal, maintenant=None, budget=60):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    trouve = None
    page = None
    for u in ('https://official.nba.com/nba-injury-report-2026-27-season/', 'https://official.nba.com/nba-injury-report-2025-26-season/'):
        code, h = get(u)
        liens = re.findall(r'https://ak-static\.cms\.nba\.com/referee/injury/Injury-Report_[0-9A-Za-z_\-]+\.pdf', h or '')
        journal.append(f'(c) page officielle {u} → {code}, {len(liens)} liens de rapport')
        if liens:
            page, trouve = u, sorted(set(liens))[-1]
            break
    essais = 0
    if not trouve:
        for nom in noms_rapports(maintenant):
            if essais >= budget:
                break
            essais += 1
            u = 'https://ak-static.cms.nba.com/referee/injury/' + nom
            code, _ = get(u, octets=True, timeout=15)
            if code == 200:
                trouve = u
                break
        journal.append(f'(c) recherche directe : {essais} noms essayés → {"trouvé" if trouve else "rien"}')
    out = {'page': page, 'essais': essais, 'rapport': trouve.rsplit('/', 1)[-1] if trouve else None}
    if trouve:
        code, pdf = get(trouve, octets=True)
        out.update({'code': code, 'taille': len(pdf)})
        if code == 200:
            out['lecture'] = lire_rapport(pdf)
        journal.append(f"(c) dernier rapport {out['rapport']} → {code}, {len(pdf)} octets, lecture : "
                       f"{(out.get('lecture') or {}).get('statuts') or (out.get('lecture') or {}).get('note')}")
    return out


# ------------------------------------------------------------------------------------------------- (d)
def sonde_espn(journal):
    out = {}
    base = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba'
    for jour in ('20160115', '20211215', (dt.date.today() - dt.timedelta(days=1)).strftime('%Y%m%d')):
        code, x = get(f'{base}/scoreboard?dates={jour}')
        j = lire_json(code, x)
        ev = (j or {}).get('events') or []
        out[f'tableau_{jour}'] = {'code': code, 'matchs': len(ev)}
        journal.append(f'(d) ESPN tableau du {jour} → {code}, {len(ev)} matchs')
        if ev and jour == '20160115':
            code, x = get(f"{base}/summary?event={ev[0].get('id')}")
            s = lire_json(code, x)
            bx = ((s or {}).get('boxscore') or {}).get('players') or []
            out['resume_2016'] = {'code': code, 'equipes': len(bx), 'cles': sorted((s or {}).keys())[:20],
                                  'statistiques': (((bx[0].get('statistics') or [{}])[0]).get('labels') if bx else None)}
            journal.append(f"(d) ESPN résumé d'un match de 2016 → {code}, {len(bx)} équipes, statistiques "
                           f"{out['resume_2016']['statistiques']}")
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--echantillon', default='/tmp/sonde_nba')
    a = ap.parse_args(argv[1:])
    os.makedirs(a.echantillon, exist_ok=True)
    journal, res = [], {}
    for cle, f in (('a_stats_nba', sonde_stats), ('b_cdn', sonde_cdn), ('c_blessures', sonde_blessures), ('d_espn', sonde_espn)):
        try:
            res[cle] = f(journal)
        except Exception as e:  # noqa: BLE001 — une sonde ne casse jamais les autres
            journal.append(f'{cle} : erreur {type(e).__name__} {e}')
    with open(os.path.join(a.echantillon, 'sonde_nba.json'), 'w', encoding='utf-8') as f:
        json.dump({'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'journal': journal, **res},
                  f, ensure_ascii=False, indent=1, default=str)
    print('\n'.join(journal), flush=True)
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main(sys.argv))
