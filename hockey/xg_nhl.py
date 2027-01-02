#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hockey/xg_nhl.py — paquet 1268 (02/01/2027, Lucas : « fais tout, il faut que ce soit parfaitement fait »). LES BUTS
ATTENDUS PAR TIR (xG) : la chance qu'une tentative de tir devienne un but, selon d'où et comment elle est tirée.
Aucune cote : seulement le fil des matchs collecté (hockey/collecte_nhl.py → hockey/brut/fil/).

Tentatives comptées : les tirs NON CONTRÉS (buts, tirs cadrés, tirs ratés) du temps réglementaire et de la
prolongation ; jamais les tirs au but (période 5 d'un match de saison régulière, période ≥ 5 hors phase finale), jamais
les tirs contrés (leur position est celle du contre, pas celle du tireur).
Géométrie : les buts sont en x = ±89 pieds. Le but attaqué par une équipe dans une période = le côté où se trouvent la
majorité de ses tentatives de la période (le fil ne dit pas de quel côté elle attaque) ; distance et angle sont mesurés
vers ce but. Variables (fixées ici, avant tout calcul) :
  distance, ln(distance), angle (degrés, 0 = face au but), angle², distance × angle ; type de tir (poignet, frappé,
  sur réception, revers, déviation, redirection, enroulé, autre) ; rebond (une tentative de la même équipe moins de 3
  secondes avant, même période) ; supériorité (plus de patineurs que l'adversaire), infériorité ; cage vide (l'adversaire
  n'a pas de gardien) ; prolongation.
Modèle : régression logistique (ridge léger, variables standardisées), apprise une fois (hockey/etude_xg_nhl.py dit sur quelles saisons) ; les
coefficients sont figés dans la sortie de l'étude et relus ensuite (jamais réappris en production).
"""
import math

import numpy as np

BUT_X = 89.0
TYPES = ('wrist', 'slap', 'snap', 'backhand', 'tip-in', 'deflected', 'wrap-around')
NOMS = (['constante', 'distance', 'ln_distance', 'angle', 'angle2', 'distance_x_angle']
        + [f'type_{t}' for t in TYPES] + ['rebond', 'superiorite', 'inferiorite', 'cage_vide', 'prolongation'])


def situation(code, camp):
    """(patineurs du tireur, patineurs adverses, gardien adverse présent) depuis le code NHL « GePePdGd »
    (gardien ext, patineurs ext, patineurs dom, gardien dom) ; None si illisible."""
    s = str(code or '')
    if len(s) != 4 or not s.isdigit():
        return None
    ge, pe, pd, gd = (int(c) for c in s)
    return (pd, pe, ge == 1) if camp == 'dom' else (pe, pd, gd == 1)


def cotes_attaque(tirs):
    """{(période, camp): signe de x du but attaqué} : le côté où se trouvent la majorité des tentatives."""
    S = {}
    for t in tirs:
        if t[4] is not None and t[0] is not None:
            S.setdefault((t[0], t[2]), []).append(t[4])
    return {k: (1.0 if float(np.median(v)) >= 0 else -1.0) for k, v in S.items()}


def tentatives(fil, type_match=2):
    """[(variables, but, camp, cage_vide, période)] des tentatives non contrées d'un match (ordre du fil)."""
    tirs = (fil or {}).get('tirs') or []
    cote = cotes_attaque(tirs)
    out, dernier = [], {}
    for t in tirs:
        per, sec, camp, code, x, y = t[0], t[1], t[2], t[3], t[4], t[5]
        if per is None or sec is None:
            continue
        rebond = camp in dernier and dernier[camp][0] == per and 0 <= sec - dernier[camp][1] <= 3
        dernier[camp] = (per, sec)
        if code not in ('G', 'S', 'M') or x is None or y is None:
            continue
        if per >= 5 and type_match != 3:                   # tirs au but : jamais comptés
            continue
        sgn = cote.get((per, camp), 1.0)
        dx = max(1.0, BUT_X - sgn * float(x))
        dy = abs(float(y))
        dist = math.hypot(dx, dy)
        ang = math.degrees(math.atan2(dy, dx))
        sit = situation(t[7] if len(t) > 7 else None, camp)
        sup = inf = vide = False
        if sit:
            sup, inf, vide = sit[0] > sit[1], sit[0] < sit[1], not sit[2]
        typ = str(t[6] or '')
        v = [1.0, dist, math.log(dist), ang, ang * ang / 90.0, dist * ang / 900.0]
        v += [1.0 if typ == ty else 0.0 for ty in TYPES]
        v += [float(rebond), float(sup), float(inf), float(vide), float(per >= 4)]
        out.append((v, int(code == 'G'), camp, vide, per))
    return out


def ajuster(X, y, it=60):
    X, y = np.asarray(X, float), np.asarray(y, float)
    mu, sd = X.mean(0), X.std(0)
    mu[0], sd[0] = 0.0, 1.0
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    w = np.zeros(Z.shape[1])
    w[0] = math.log(max(y.mean(), 1e-4) / max(1 - y.mean(), 1e-4))
    R = np.eye(Z.shape[1])                                  # ridge léger (variables standardisées), jamais sur la constante
    R[0, 0] = 0.0
    for _ in range(it):
        q = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))
        pas = np.linalg.solve((Z * (q * (1 - q))[:, None]).T @ Z + R, Z.T @ (q - y) + R @ w)
        w -= pas
        if np.max(np.abs(pas)) < 1e-9:
            break
    b = w / sd                                             # coefficients sur les variables brutes
    b[0] = w[0] - float(np.sum(w[1:] * mu[1:] / sd[1:]))
    return [round(float(v), 8) for v in b]


def proba(coefs, v):
    z = sum(c * x for c, x in zip(coefs, v))
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def xg_match(coefs, fil, type_match=2):
    """{'dom', 'ext' : xG du match (prolongation comprise) ; 'dom60', 'ext60' : xG des 60 minutes ; 'tentatives'}
    (None si pas de fil)."""
    T = tentatives(fil, type_match)
    if not T:
        return None
    out = {'dom': 0.0, 'ext': 0.0, 'dom60': 0.0, 'ext60': 0.0, 'tentatives': len(T)}
    for v, _, camp, _, per in T:
        p = proba(coefs, v)
        out[camp] += p
        if per <= 3:
            out[camp + '60'] += p
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}
