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


_CALAGE = {}   # 1010 : panier recalé d'après les tirs eux-mêmes (voir calibrer), par compétition, le temps d'un agreger


def geo(comp):
    G = GEO['N' if comp == 'N' else 'F']
    c = _CALAGE.get(comp)
    return dict(G, **c) if c else G


def calibrer(comp, tirs, seuil=95.0):
    """1010 (15/12/2026, Lucas : « il faut vraiment qu'on soit bien partout ») — le contrôle NBA tombait à 83,6 % de tirs
    à 3 points du bon côté de la ligne (2 points : 100 %) : le signe d'un panier mal placé dans les coordonnées ESPN (un
    panier trop près de la ligne de fond raccourcit les tirs du haut de l'arc, pas ceux des corners). On cherche la
    position du panier (x à ±1 pied, y de −3 à +9 pieds par quart de pied) qui met le plus de tirs des DEUX valeurs du bon
    côté (on maximise le moins bon des deux taux). Retenue seulement si les deux taux atteignent `seuil` : sinon rien
    (la vérification habituelle décide, la page ne montre rien). → {'hx', 'hy', 'trois_ok_pct', 'deux_ok_pct'} ou None."""
    base = GEO['N' if comp == 'N' else 'F']
    pas = 0.25 if comp == 'N' else 10.0
    T = []
    for x, y, v in tirs:
        try:
            T.append((float(x), float(y), v))
        except (TypeError, ValueError):
            continue
    if len(T) < MIN_TIRS:
        return None
    if len(T) > 15000:
        T = T[::max(1, len(T) // 15000)]
    lim3, lim2 = base['c3'] - base['marge'], base['a3'] + base['marge']
    meilleur = None
    for ix in range(-4, 5):
        hx = base['hx'] + ix * pas
        for iy in range(-12, 37):
            hy = (-3.0 + iy * 0.25) if comp == 'N' else (base['hy'] - 120 + iy * pas)
            t3 = t3ok = t2 = t2ok = 0
            for x, y, v in T:
                d = math.hypot(x - hx, y - hy)
                if d > (60 if comp == 'N' else 1800):
                    continue
                if v == 3:
                    t3 += 1
                    t3ok += d >= lim3
                elif v == 2:
                    t2 += 1
                    t2ok += d <= lim2
            if not t3 or not t2:
                continue
            p3, p2 = 100 * t3ok / t3, 100 * t2ok / t2
            # le moins bon des deux taux (au demi-point), puis, à égalité, le panier le plus proche de sa place prévue
            cle = (round(2 * min(p3, p2)) / 2, -abs(hy - base['hy']) - abs(hx - base['hx']))
            if meilleur is None or cle > meilleur[0]:
                meilleur = (cle, {'hx': hx, 'hy': hy, 'trois_ok_pct': round(p3, 1), 'deux_ok_pct': round(p2, 1)})
    if not meilleur or meilleur[1]['trois_ok_pct'] < seuil or meilleur[1]['deux_ok_pct'] < seuil:
        return None
    # garde-fou : avec ce panier, la moitié des tirs à 3 points doit être à une distance plausible (sinon l'échelle même
    # des coordonnées est fausse, et aucun déplacement du panier ne la corrige)
    c = meilleur[1]
    D = sorted(math.hypot(x - c['hx'], y - c['hy']) for x, y, v in T if v == 3)
    med = D[len(D) // 2] if D else 0
    D2 = sorted(math.hypot(x - c['hx'], y - c['hy']) for x, y, v in T if v == 2)
    med2 = D2[len(D2) // 2] if D2 else 1e9                        # et la moitié des tirs à 2 points près du panier
    lo, hi, max2 = (22.0, 30.0, 14.0) if comp == 'N' else (640.0, 900.0, 430.0)
    return c if lo <= med <= hi and med2 <= max2 else None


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


def _quantiles(comp, tirs):
    """Distances au panier des tirs à 3 points (5e, 25e, 50e percentiles) avec le panier retenu : pour le journal."""
    G = geo(comp)
    D = []
    for x, y, v in tirs:
        if v != 3:
            continue
        try:
            D.append(math.hypot(float(x) - G['hx'], float(y) - G['hy']))
        except (TypeError, ValueError):
            continue
    D = sorted(d for d in D if d <= (60 if comp == 'N' else 1800))
    if not D:
        return None
    q = lambda f: round(D[min(len(D) - 1, int(f * len(D)))], 1)  # noqa: E731
    return {'p5': q(0.05), 'p25': q(0.25), 'p50': q(0.5)}


def agreger(comp, tirs, n_matchs):
    """tirs : [{equipe, adv, joueur, x, y, valeur (2|3|None), reussi}] de la saison ; n_matchs : {équipe: matchs joués}.
    → (bloc de compétition, {joueur: {zone: [tentés, réussis]}})."""
    _CALAGE.pop(comp, None)
    connus = [(t['x'], t['y'], t['valeur']) for t in tirs if t.get('valeur') in (2, 3)]
    V = verifier(comp, connus)
    if not V['ok']:                                               # 1010 : on recale le panier d'après les tirs
        c = calibrer(comp, connus)
        if c:
            _CALAGE[comp] = {'hx': c['hx'], 'hy': c['hy']}
            V = dict(verifier(comp, connus), calage={'hx': c['hx'], 'hy': c['hy'], 'avant': {k: V[k] for k in ('trois_ok_pct', 'deux_ok_pct')}})
    V['distances_trois'] = _quantiles(comp, connus)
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
    _CALAGE.pop(comp, None)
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
