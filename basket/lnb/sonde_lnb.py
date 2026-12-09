#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/lnb/sonde_lnb.py — faisabilité de la Betclic Élite (LNB Élite), lancée À LA MAIN depuis GitHub. Rien n'est écrit
dans le dépôt ; un échantillon (formes des réponses, jamais de données en masse) part en artefact. Aucune cote.

  Paquet 815 (09/12/2026) : la source officielle du site lnb.fr (api-prod.lnb.fr) → 403 partout depuis GitHub, même le
  jeton anonyme et les pages du site : la LNB ferme sa porte aux serveurs. On ne la contourne pas.
  Paquet 817 (09/12/2026) : BasketAPI (RapidAPI, basketapi1, formule Basic déjà active pour les compositions, 50 requêtes
  par jour, même clé RAPIDAPI_KEY) — compétition 156 (« LNB Élite », ex-Pro A). 12 requêtes au plus :
    (a) saisons disponibles (jusqu'où remonte l'historique) ;
    (b) matchs joués de 3 saisons (récente, milieu, la plus ancienne) : scores, quarts, prolongations, statuts ;
    (c) feuille (compositions + statistiques des joueurs, minutes ?) d'un match ancien et d'un récent ; détail d'un récent ;
    (d) matchs à venir de la saison en cours.
  La clé n'est JAMAIS écrite (ni journal, ni échantillon).

Usage : python basket/lnb/sonde_lnb.py [--echantillon DOSSIER]
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request

HOTE = 'basketapi1.p.rapidapi.com'
TOURNOI = 156                                     # LNB Élite (Betclic Élite), ex-« France Pro A »
BUDGET = 12
CLES_QUARTS = ('period1', 'period2', 'period3', 'period4', 'overtime')


def brut(url, headers, timeout=40):
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, ''


class Rapid:
    def __init__(self, cle, budget=BUDGET):
        self._cle, self.n, self.budget = cle, 0, budget

    def get(self, chemin):
        if self.n >= self.budget:
            return 'budget', None
        self.n += 1
        code, x = brut(f'https://{HOTE}{chemin}', {'X-RapidAPI-Key': self._cle, 'X-RapidAPI-Host': HOTE,
                                                   'Accept': 'application/json'})
        try:
            return code, (json.loads(x) if x else None)
        except ValueError:
            return code, None


def forme(x, prof=0):
    """La forme d'un JSON (clés, types, longueurs), jamais les valeurs en masse."""
    if prof > 4:
        return '…'
    if isinstance(x, dict):
        return {k: forme(v, prof + 1) for k, v in list(x.items())[:30]}
    if isinstance(x, list):
        return [len(x), forme(x[0], prof + 1)] if x else [0]
    return type(x).__name__


def resume_matchs(evs):
    """Ce qu'une page de matchs joués apprend : nombre, statuts, quarts présents, prolongations, dates extrêmes."""
    fin = [e for e in evs if (e.get('status') or {}).get('type') == 'finished']
    quarts = sum(1 for e in fin if all(k in (e.get('homeScore') or {}) for k in CLES_QUARTS[:4]))
    prol = sum(1 for e in fin if 'overtime' in (e.get('homeScore') or {}))
    ts = sorted(e.get('startTimestamp') for e in evs if e.get('startTimestamp'))
    statuts = {}
    for e in evs:
        s = (e.get('status') or {}).get('type')
        statuts[s] = statuts.get(s, 0) + 1
    return {'matchs': len(evs), 'finis': len(fin), 'avec_4_quarts': quarts, 'prolongations': prol, 'statuts': statuts,
            'premier_ts': ts[0] if ts else None, 'dernier_ts': ts[-1] if ts else None,
            'tournois': sorted({(e.get('tournament') or {}).get('name') for e in evs if e.get('tournament')})[:4]}


def resume_feuille(j):
    """Compositions : joueurs par équipe, clés des statistiques individuelles (minutes ?), absents."""
    out = {}
    for cote in ('home', 'away'):
        x = (j or {}).get(cote) or {}
        P = x.get('players') or []
        stats = sorted({k for p in P for k in (p.get('statistics') or {})})
        out[cote] = {'joueurs': len(P), 'avec_stats': sum(1 for p in P if p.get('statistics')),
                     'cles_stats': stats[:40], 'minutes': any('minute' in k.lower() or k in ('secondsPlayed',) for k in stats),
                     'absents': len(x.get('missingPlayers') or [])}
    return out


def nom_saison(s):
    return s.get('year') or s.get('name')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--echantillon', default='/tmp/sonde_lnb')
    a = ap.parse_args(argv)
    os.makedirs(a.echantillon, exist_ok=True)
    journal, ech = [], {'tournoi': TOURNOI}
    cle = os.environ.get('RAPIDAPI_KEY', '')
    if not cle:
        print('pas de clé RAPIDAPI_KEY : sonde sautée')
        return
    R = Rapid(cle)
    try:
        # (a) saisons
        code, j = R.get(f'/api/basketball/tournament/{TOURNOI}/seasons')
        S = (j or {}).get('seasons') or []
        ech['saisons'] = [{'id': s.get('id'), 'annee': nom_saison(s)} for s in S]
        journal.append(f"(a) saisons LNB Élite ({TOURNOI}) → {code}, {len(S)} saisons"
                       + (f" : de {nom_saison(S[-1])} à {nom_saison(S[0])}" if S else '')
                       + (' (403 = pas abonné à BasketAPI)' if code == 403 else ''))
        # (b) matchs joués : la plus récente terminée, une du milieu, la plus ancienne
        choix = []
        for i in (1, len(S) // 2, len(S) - 1):
            if 0 <= i < len(S) and S[i] not in choix:
                choix.append(S[i])
        ids = []
        for s in choix:
            code, j = R.get(f"/api/basketball/tournament/{TOURNOI}/season/{s.get('id')}/matches/last/0")
            evs = (j or {}).get('events') or []
            r = resume_matchs(evs)
            r['page_suivante'] = (j or {}).get('hasNextPage')
            ech.setdefault('matchs', {})[str(nom_saison(s))] = r
            if evs and 'forme_page' not in ech:
                ech['forme_page'] = forme(j)
            journal.append(f"(b) {nom_saison(s)} matchs joués (page 0) → {code}, {r['matchs']} matchs, {r['finis']} finis, "
                           f"{r['avec_4_quarts']} avec les 4 quarts, {r['prolongations']} prolongations, "
                           f"page suivante : {r['page_suivante']}, statuts {r['statuts']}")
            fin = [e for e in evs if (e.get('status') or {}).get('type') == 'finished']
            if fin:
                ids.append((nom_saison(s), fin[-1].get('id')))
        # (c) feuilles : la plus récente et la plus ancienne ; détail de la récente
        for (an, mid) in ([ids[0], ids[-1]] if len(ids) > 1 else ids):
            code, j = R.get(f'/api/basketball/match/{mid}/lineups')
            f = resume_feuille(j) if j else None
            ech.setdefault('feuilles', {})[str(an)] = {'code': code, 'resume': f, 'forme': forme(j) if j else None}
            journal.append(f"(c) feuille d'un match de {an} → {code}"
                           + (f" · {f['home']['joueurs']} + {f['away']['joueurs']} joueurs, statistiques "
                              f"{f['home']['avec_stats']} + {f['away']['avec_stats']}, minutes : {f['home']['minutes']}, "
                              f"clés : {', '.join(f['home']['cles_stats'][:14])}" if f else ''))
        if ids:
            code, j = R.get(f'/api/basketball/match/{ids[0][1]}')
            ev = (j or {}).get('event') or {}
            ech['detail'] = forme(j) if j else None
            journal.append(f"(c) détail d'un match de {ids[0][0]} → {code}, score domicile : "
                           f"{sorted((ev.get('homeScore') or {}).keys())}, temps : {sorted((ev.get('time') or {}).keys())[:8]}")
        # (d) à venir
        if S:
            code, j = R.get(f"/api/basketball/tournament/{TOURNOI}/season/{S[0].get('id')}/matches/next/0")
            evs = (j or {}).get('events') or []
            journal.append(f"(d) {nom_saison(S[0])} matchs à venir → {code}, {len(evs)} matchs"
                           + (f", journée {(evs[0].get('roundInfo') or {}).get('round')}" if evs else ''))
    except Exception as e:  # noqa: BLE001
        journal.append(f'erreur {type(e).__name__} {e}')
    journal.append(f'{R.n} requêtes BasketAPI utilisées sur {BUDGET} au plus (plan Basic : 50 par jour)')
    with open(os.path.join(a.echantillon, 'sonde_lnb.json'), 'w', encoding='utf-8') as f:
        json.dump({'journal': journal, **ech}, f, ensure_ascii=False, indent=1, default=str)
    print('\n'.join(journal))


if __name__ == '__main__':
    main()
