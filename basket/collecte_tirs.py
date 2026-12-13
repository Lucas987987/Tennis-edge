#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/collecte_tirs.py — paquet 936 (13/12/2026, Lucas : « zones de tir », Europe). Collecte seulement : aucun modèle,
aucun %, rien de public, aucune cote.

Source : l'EuroLeague publie la position de chaque tir d'un match (public, sans clé) :
  https://live.euroleague.net/api/Points?gamecode=N&seasoncode=E2026   → {"Rows": [{TEAM, ID_PLAYER, ID_ACTION (2FGM,
  2FGA, 3FGM, 3FGA, FTM, FTA…), COORD_X, COORD_Y, ZONE, …}]}. Lecture tolérante (noms de champs en majuscules ou non).
Stockage (reprenable) : basket/brut/tirs_<saison>.json.gz = {saison, maj, matchs: {gamecode: [[équipe, joueur, action, x,
y], …]}, vides: [gamecodes sans tirs]} — lancers francs exclus. Seuls les matchs joués déjà présents dans la collecte des
feuilles (basket/brut/<saison>.json.gz) sont demandés ; par défaut, la saison en cours, EuroLeague et EuroCup.
Un match n'est marqué « sans tirs » que si la réponse est lisible et vide ; une réponse illisible sera redemandée.

Usage : python basket/collecte_tirs.py [--minutes 8] [--de 2026] [--a 2026]
"""
import argparse
import gzip
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte as CO  # noqa: E402

PAQUET = 936
URL_TIRS = 'https://live.euroleague.net/api/Points?gamecode={g}&seasoncode={s}'
RECENTS = 20                    # les 20 derniers matchs joués d'une saison : une réponse vide sera redemandée (API en retard)


def chemin(saison):
    return os.path.join(CO.BRUT, f'tirs_{saison}.json.gz')


def lire(saison):
    try:
        with gzip.open(chemin(saison), 'rt', encoding='utf-8') as f:
            d = json.load(f)
        d.setdefault('matchs', {})
        d.setdefault('vides', [])
        return d
    except (OSError, ValueError):
        return {'saison': saison, 'matchs': {}, 'vides': []}


def ecrire(doc):
    os.makedirs(CO.BRUT, exist_ok=True)
    tmp = chemin(doc['saison']) + '.tmp'
    with gzip.GzipFile(tmp, 'wb', compresslevel=9, mtime=0) as f:
        f.write(json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'))
    os.replace(tmp, chemin(doc['saison']))


def _g(d, *cles):
    for k in cles:
        for kk in (k, k.lower(), k.title()):
            if kk in d and d[kk] is not None:
                return d[kk]
    return None


def reduire(j):
    """Réponse Points → [[équipe, joueur, action, x, y]] (sans lancers francs) ; None si illisible."""
    if not isinstance(j, dict):
        return None
    rows = _g(j, 'Rows')
    if not isinstance(rows, list):
        return None
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        a = str(_g(r, 'ID_ACTION') or '').strip().upper()
        if not a or a.startswith('FT') or a[:1] not in ('2', '3'):
            continue
        x, y = _g(r, 'COORD_X'), _g(r, 'COORD_Y')
        try:
            x, y = int(float(x)), int(float(y))
        except (TypeError, ValueError):
            continue
        out.append([str(_g(r, 'TEAM') or '').strip(), str(_g(r, 'ID_PLAYER') or '').strip(), a, x, y])
    return out


def collecter(saisons, fin, get=CO.http, journal=print):
    total = 0
    for s in saisons:
        doc = lire(s)
        d = CO.lire_saison(s)
        nums = [n for n in (CO.numero(g) for g in d.get('resultats') or [] if CO.joue(g)) if n and str(n) in (d.get('feuilles') or {})]
        L = [str(n) for n in nums if str(n) not in doc['matchs'] and str(n) not in doc['vides']]
        recents = {str(n) for n in nums[-RECENTS:]}                # les derniers matchs joués : jamais marqués « sans tirs »
        n = 0
        for g in L:
            if time.time() > fin:
                ecrire(doc)
                journal(f'{s} : +{n} (arrêt : temps), RESTE {len(L) - n}')
                return total + n, False
            st, txt = get(URL_TIRS.format(g=g, s=s))
            try:
                j = json.loads(txt) if st == 200 and txt else None
            except ValueError:
                j = None
            r = reduire(j)
            if r is None:
                continue                                       # illisible : redemandé au prochain passage
            if r:
                doc['matchs'][g] = r
                n += 1
            elif g not in recents:
                doc['vides'].append(g)                         # vide et pas récent : l'API n'a pas ces tirs
        doc['maj'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        ecrire(doc)
        journal(f'{s} : +{n}, {len(doc["matchs"])} matchs avec tirs, {len(doc["vides"])} sans')
        total += n
    return total, True


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--minutes', type=float, default=8)
    a.add_argument('--de', type=int, default=None)
    a.add_argument('--a', type=int, default=None)
    o = a.parse_args(argv)
    courant = CO.saison_en_cours()
    saisons = [f'{c}{an}' for an in range(o.de or courant, (o.a or courant) + 1) for c in CO.COMPETITIONS]
    n, fini = collecter(saisons, time.time() + 60 * o.minutes)
    print(f'Tirs Europe : +{n} matchs' + ('' if fini else ' — RESTE (relancer)'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
