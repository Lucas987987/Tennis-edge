#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/zones_tir.py — paquet 936 (13/12/2026, Lucas : « zones de tir », comme matchup-nba.fr). DESCRIPTIF.

Six zones, les mêmes en NBA et en Europe (avec les mesures de chaque terrain) : « cercle » (sous le panier : 4 pieds en
NBA, 1,25 m en FIBA), « raquette » (le reste de la raquette), « mi_distance » (les autres tirs à 2 points), « corner_g » et
« corner_d » (les tirs à 3 points pris dans la partie droite de la ligne, le long de la ligne de fond), « trois » (les
autres tirs à 3 points). Les lancers francs ne comptent pas.
Coordonnées :
  - NBA (jeu par jeu ESPN, basket/nba/collecte_pbp_nba.py) : en pieds, demi-terrain, x de 0 à 50 (panier en x = 25),
    y depuis la ligne de fond (panier en y = 5,25) ;
  - Europe (live.euroleague.net/api/Points, basket/collecte_tirs.py) : en centimètres, panier en (0, 0), y vers le terrain.
AUTO-VÉRIFICATION (rien n'est publié sans elle) : les tirs dont la valeur est connue (2 ou 3 points) doivent tomber du bon
côté de la ligne à 3 points d'après la géométrie : au moins 90 % des tirs à 3 points à plus de la distance minimale de la
ligne (moins une marge), au moins 90 % des tirs à 2 points en deçà de sa distance maximale (plus une marge), et au moins
MIN_TIRS tirs vérifiés. Sinon, le système de coordonnées n'est pas celui attendu : 'ok' faux, la page ne montre rien.
Agrégats (saison en cours) : par joueur, tirs tentés et réussis par zone ; par équipe, ce qu'elle CONCÈDE par zone (tirs
adverses par match, réussite adverse, rang : 1 = la défense qui laisse la plus faible réussite) ; la réussite de la ligue.
"""
import math

ZONES = ('cercle', 'raquette', 'mi_distance', 'corner_g', 'corner_d', 'trois')
MIN_TIRS = 500
MIN_EQUIPE = 40                       # tirs adverses d'une zone pour classer une équipe sur cette zone
GEO = {   # panier, rayon du cercle, demi-largeur et longueur (depuis le panier) de la raquette, ligne à 3 pts (corner, arc), fin du corner
    'N': {'hx': 25.0, 'hy': 5.25, 'cercle': 4.0, 'rl': 8.0, 'rp': 19.0 - 5.25, 'c3': 22.0, 'a3': 23.75, 'corner': 14.0 - 5.25, 'marge': 1.0},
    'F': {'hx': 0.0, 'hy': 0.0, 'cercle': 125.0, 'rl': 245.0, 'rp': 580.0 - 157.5, 'c3': 660.0, 'a3': 675.0, 'corner': 299.0 - 157.5, 'marge': 30.0},
}


def geo(comp):
    return GEO['N' if comp == 'N' else 'F']


def zone(comp, x, y, valeur=None):
    """Zone d'un tir ; None si les coordonnées sont illisibles ou hors terrain."""
    G = geo(comp)
    try:
        dx, dy = float(x) - G['hx'], float(y) - G['hy']
    except (TypeError, ValueError):
        return None
    d = math.hypot(dx, dy)
    if d > (60 if comp == 'N' else 1800) or dy < -(10 if comp == 'N' else 300):
        return None
    trois = valeur == 3 if valeur in (2, 3) else (d >= G['a3'] or (abs(dx) >= G['c3'] and dy <= G['corner']))
    if trois:
        if dy <= G['corner'] and abs(dx) >= G['c3'] - G['marge']:
            return 'corner_g' if dx < 0 else 'corner_d'
        return 'trois'
    if d <= G['cercle']:
        return 'cercle'
    if abs(dx) <= G['rl'] and dy <= G['rp']:
        return 'raquette'
    return 'mi_distance'


def verifier(comp, tirs):
    """tirs : [(x, y, valeur 2|3)]. → {'n', 'trois_ok_pct', 'deux_ok_pct', 'ok'}."""
    G = geo(comp)
    t3 = t3ok = t2 = t2ok = 0
    for x, y, v in tirs:
        if zone(comp, x, y) is None:                              # hors terrain (valeurs sentinelles) : ni pour ni contre
            continue
        dx, dy = float(x) - G['hx'], float(y) - G['hy']
        d = math.hypot(dx, dy)
        if v == 3:
            t3 += 1
            t3ok += d >= G['c3'] - G['marge']
        elif v == 2:
            t2 += 1
            t2ok += d <= G['a3'] + G['marge']
    r = {'n': t2 + t3, 'trois_ok_pct': round(100 * t3ok / t3, 1) if t3 else None, 'deux_ok_pct': round(100 * t2ok / t2, 1) if t2 else None}
    r['ok'] = bool(r['n'] >= MIN_TIRS and t3 and t2 and r['trois_ok_pct'] >= 90 and r['deux_ok_pct'] >= 90)
    return r


def agreger(comp, tirs, n_matchs):
    """tirs : [{equipe, adv, joueur, x, y, valeur (2|3|None), reussi}] de la saison ; n_matchs : {équipe: matchs joués}.
    → (bloc de compétition, {joueur: {zone: [tentés, réussis]}})."""
    V = verifier(comp, [(t['x'], t['y'], t['valeur']) for t in tirs if t.get('valeur') in (2, 3)])
    J, DEF, LIG = {}, {}, {z: [0, 0] for z in ZONES}
    for t in tirs:
        z = zone(comp, t['x'], t['y'], t.get('valeur'))
        if z is None:
            continue
        r = 1 if t.get('reussi') else 0
        if t.get('joueur'):
            a = J.setdefault(t['joueur'], {}).setdefault(z, [0, 0])
            a[0] += 1
            a[1] += r
        if t.get('adv'):
            a = DEF.setdefault(t['adv'], {}).setdefault(z, [0, 0])
            a[0] += 1
            a[1] += r
        LIG[z][0] += 1
        LIG[z][1] += r
    bloc = {'ok': V['ok'], 'verif': V, 'zones': list(ZONES),
            'ligue': {z: round(100 * r / t, 1) if t else None for z, (t, r) in LIG.items()},
            'part_ligue': {z: round(100 * t / max(1, sum(x[0] for x in LIG.values())), 1) for z, (t, _) in LIG.items()},
            'defense': {}}
    for z in ZONES:
        P = {e: (100 * x[z][1] / x[z][0], x[z][0]) for e, x in DEF.items() if z in x and x[z][0] >= MIN_EQUIPE}
        for i, e in enumerate(sorted(P, key=lambda e: (P[e][0], e))):
            bloc['defense'].setdefault(e, {})[z] = [round(P[e][0], 1), i + 1, round(P[e][1] / max(1, n_matchs.get(e, 1)), 1)]
    bloc['n_equipes'] = len(bloc['defense'])
    bloc['n_par_zone'] = {z: sum(1 for x in bloc['defense'].values() if z in x) for z in ZONES}
    return bloc, J


def depuis_nba(brut, saison):
    """Les tirs de la saison NBA (jeu par jeu ESPN, un fichier par mois) → (tirs, {équipe: matchs})."""
    import glob
    import gzip
    import json
    import os
    try:
        with gzip.open(os.path.join(brut, f'NBA{saison}.json.gz'), 'rt', encoding='utf-8') as f:
            S = (json.load(f) or {}).get('matchs') or {}
    except (OSError, ValueError):
        S = {}
    tirs, nm = [], {}
    for p in sorted(glob.glob(os.path.join(brut, 'pbp', f'NBA{saison}_*.json.gz'))):
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        ft = {k for k, t in (d.get('types') or {}).items() if 'free throw' in str(t).lower()}
        for mid, m in (d.get('matchs') or {}).items():
            b = S.get(mid) or {}
            if b.get('etoiles'):
                continue                                          # matchs des étoiles : jamais
            eqs = {b.get('dom'), b.get('ext')} - {None}
            if len(eqs) != 2:
                continue
            for e in eqs:
                nm[e] = nm.get(e, 0) + 1
            for ev in m.get('j') or []:
                if len(ev) < 10 or str(ev[4]) in ft or (len(ev) > 10 and ev[10] == 1):
                    continue
                eq = ev[2]
                if eq not in eqs:
                    continue
                adv = (eqs - {eq}).pop()
                tirs.append({'equipe': eq, 'adv': adv, 'joueur': f'N:{ev[3][0]}' if ev[3] else None, 'x': ev[8], 'y': ev[9],
                             'valeur': ev[10] if len(ev) > 10 and ev[10] in (2, 3) else None, 'reussi': (ev[5] or 0) > 0})
    return tirs, nm


def depuis_europe(brut, comp, saison, equipes_de):
    """Les tirs d'une saison européenne (basket/collecte_tirs.py) → (tirs, {équipe: matchs}). equipes_de(gamecode) →
    (dom, ext) ou None ; les joueurs gardent leur code brut (« P007200 »)."""
    import gzip
    import json
    import os
    try:
        with gzip.open(os.path.join(brut, f'tirs_{comp}{saison}.json.gz'), 'rt', encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return [], {}
    tirs, nm = [], {}
    for g, L in (d.get('matchs') or {}).items():
        eqs = equipes_de(g)
        if not eqs:
            continue
        for e in eqs:
            nm[e] = nm.get(e, 0) + 1
        for eq, pid, a, x, y in L:
            if eq not in eqs:
                continue
            tirs.append({'equipe': eq, 'adv': eqs[1] if eq == eqs[0] else eqs[0], 'joueur': pid, 'x': x, 'y': y,
                         'valeur': 3 if a.startswith('3') else 2, 'reussi': a.endswith('M')})
    return tirs, nm


def enrichir(doc, comp, tirs, n_matchs, id_doc=lambda p: p):
    """Pose doc['zones_tir'][comp] et, pour chaque joueur du document, 'zt' = {zone: [tentés, réussis]}."""
    bloc, J = agreger(comp, tirs, n_matchs)
    doc.setdefault('zones_tir', {})[comp] = bloc
    if bloc['ok']:
        Jd = doc.get('joueurs') or {}
        for p, Z in J.items():
            k = id_doc(p)
            if k in Jd:
                Jd[k]['zt'] = Z
    return bloc
