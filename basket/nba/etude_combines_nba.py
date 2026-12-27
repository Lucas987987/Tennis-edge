#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""basket/nba/etude_combines_nba.py — paquet 1141 (27/12/2026, Lucas : « fais le basket avec la NBA et les joueurs »).
LES COMBINÉS D'UN MÊME MATCH NBA (« Créer son pari ») : les liens entre les événements d'un match.

Le problème : un combiné « l'équipe gagne + son meilleur joueur marque au moins 25 points » n'a pas pour probabilité le
produit des deux %. Les deux vont ensemble (un gros match du joueur fait gagner l'équipe). L'algo donne déjà le % de
chaque élément (paliers 1110 pour les équipes, tables « au moins N » 795/913 pour les joueurs). Ce module apprend les
LIENS entre ces éléments et les juge sur des saisons jamais vues. PRIVÉ : rien n'est affiché sur le site, aucun book,
aucune cote de book ici ; l'outil privé /compte/admin/combines s'en sert pour donner la cote juste d'un combiné.

MÉTHODE (copule gaussienne)
  - Chaque grandeur d'un match a une valeur attendue (centre) : points du domicile, de l'extérieur, écart, total, et pour
    chaque joueur de la rotation (au moins 15 minutes attendues) points, rebonds, passes, tirs à 3 réussis.
  - Sa valeur réelle est ramenée à un « rang normal » z : la loi empirique de la valeur réelle sachant le décile du centre
    (et, pour un joueur, son niveau de minutes attendues), u = milieu de [F(y−1), F(y)], z = Φ⁻¹(u).
  - Les corrélations des z sont apprises par familles de paires (équipe–équipe ; joueur–son équipe, selon ses minutes ;
    joueur–l'adversaire ; deux stats du même joueur ; deux coéquipiers ; deux adversaires).
  - Un élément « valeur ≥ N » de % p équivaut à « z ≥ Φ⁻¹(1 − p) ». La probabilité du combiné est celle que tous les z
    passent leur seuil, sous la loi normale multivariée de ces corrélations (tirages).

RÈGLE ÉCRITE AVANT LE CALCUL (27/12/2026)
  - Apprendre : saisons 2016-17 → 2022-23 sauf 2020-21 (bulle). Juger : 2023-24 (période 1) et 2024-25 + 2025-26
    (période 2), jamais vues. 2026-27 : jamais jugée.
  - Huit types de combinés, un par match et par type (les joueurs les plus utilisés), lignes au plus près du centre :
    T1 joueur points + son équipe gagne ; T2 joueur points + total du match ; T3 deux coéquipiers points ;
    T4 points + passes du même joueur ; T5 points + rebonds du même joueur ; T6 équipe gagne + total ;
    T7 équipe gagne + deux de ses joueurs points ; T8 un joueur de chaque équipe, points.
  - Les % de chaque élément sont ceux de la loi empirique apprise (les mêmes pour la copule et pour l'indépendance) :
    seule la manière de les combiner change.
  - Un type est RETENU si la copule fait mieux que le simple produit des % (indépendance) en log loss d'au moins
    0,001 par combiné, sur au moins 1 000 combinés jugés, dans le même sens sur les deux périodes, ET si sa calibration
    est bonne (tranches de 10 % d'au moins 100 combinés : écart annoncé / réalisé ≤ 4 points).
  - Un type non retenu reste calculé dans l'outil privé, marqué « non jugé bon » (l'indépendance y est affichée à côté).

JOURNAL (honnêteté sur l'ordre des calculs, 27/12/2026)
  - Calcul 1 (règle telle quelle) : la copule bat l'indépendance sur T1, T2, T4, T5, T7, T8 ; calibration mauvaise sur
    les types « joueurs ». Diagnostic : ce sont les % de CHAQUE élément qui sont trop bas pour les joueurs les plus
    utilisés (ils dépassent leur valeur attendue plus souvent qu'annoncé), pas le lien.
  - Calculs 2 et 3, décidés APRÈS le calcul 1 : corrélations puis lois des joueurs séparées par niveau de minutes
    (< 24, 24 à 31, ≥ 31). C'est la version écrite dans le fichier ; elle a été jugée une fois, sur les mêmes saisons.
    Ce n'est donc plus un jugement « à l'aveugle » : les verdicts se lisent comme une exception assumée, et l'outil
    privé reste jugé en direct sur des combinés relevés à blanc avant tout euro.

Écrit basket/nba/etude_combines_nba.json : corrélations par famille, verdicts par type, « effet du lien » moyen
(probabilité jointe / produit). Aucun nom de joueur, aucune cote.

Usage : python3 basket/nba/etude_combines_nba.py [sortie.json] [--brut DOSSIER]
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_nba as E  # noqa: E402

PAQUET = 1141
SORTIE = os.path.join(ICI, 'etude_combines_nba.json')
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022)
JUGER = {'periode_1': (2023,), 'periode_2': (2024, 2025)}
MIN_MINUTES = 15.0
STATS_C = ('points', 'rebonds', 'passes', 't3_reussis')
IX = {s: E.NOMS_STATS.index(s) for s in STATS_C}
TIERS = (24.0, 31.0)                     # minutes attendues : < 24 ; 24 à 31 ; ≥ 31
TIRAGES = 20000
GAIN_MIN, N_MIN, CAL_TOL, CAL_MIN = 0.001, 1000, 4.0, 100
EQUIPE = ('D', 'X', 'S', 'T')            # points domicile, extérieur, écart (D−X), total (D+X)


# ------------------------------------------------------------------------------------------------ outils
def phi_inv(u):
    """Φ⁻¹ (Acklam), vectorisé."""
    u = np.clip(np.asarray(u, dtype=float), 1e-9, 1 - 1e-9)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    out = np.empty_like(u)
    lo, hi = u < 0.02425, u > 1 - 0.02425
    mid = ~(lo | hi)
    q = np.sqrt(-2 * np.log(u[lo]))
    out[lo] = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = np.sqrt(-2 * np.log(1 - u[hi]))
    out[hi] = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = u[mid] - 0.5
    r = q * q
    out[mid] = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    return out


class Loi:
    """Loi empirique de la valeur réelle (entière) sachant le décile du centre, apprise une fois."""

    def __init__(self, centre, y):
        self.bornes = np.quantile(centre, np.linspace(0.1, 0.9, 9))
        k = np.searchsorted(self.bornes, centre, side='right')
        self.lo = int(np.floor(y.min())) - 1
        self.hi = int(np.ceil(y.max())) + 1
        self.F = np.zeros((10, self.hi - self.lo + 1))
        for d in range(10):
            v = np.round(y[k == d]).astype(int)
            h = np.bincount(v - self.lo, minlength=self.F.shape[1]).astype(float) + 0.5   # lissage minimal
            self.F[d] = np.cumsum(h) / h.sum()

    def cdf(self, centre, v):
        """P(Y ≤ v) (v entier), vectorisé."""
        k = np.searchsorted(self.bornes, centre, side='right')
        j = np.clip(np.asarray(v, dtype=int) - self.lo, -1, self.F.shape[1] - 1)
        return np.where(j < 0, 0.0, self.F[k, np.maximum(j, 0)])

    def z(self, centre, y):
        y = np.round(y).astype(int)
        u = 0.5 * (self.cdf(centre, y - 1) + self.cdf(centre, y))
        return phi_inv(u)

    def p_au_moins(self, centre, n):
        return 1.0 - self.cdf(centre, np.asarray(n, dtype=int) - 1)


def corr(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 50:
        return 0.0
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def tier(minutes):
    return int(np.searchsorted(TIERS, minutes, side='right'))


def proche_psd(R):
    w, V = np.linalg.eigh((R + R.T) / 2)
    w = np.maximum(w, 1e-6)
    R2 = (V * w) @ V.T
    d = np.sqrt(np.diag(R2))
    return R2 / np.outer(d, d)


def joint_copule(R, seuils, rng, n=TIRAGES):
    """P(z_k ≥ s_k pour tout k) sous N(0, R) — tirages (mêmes tirages pour toute la série d'appels via rng)."""
    L = np.linalg.cholesky(proche_psd(R))
    Z = rng.standard_normal((n, len(seuils))) @ L.T
    return float(np.mean(np.all(Z >= np.asarray(seuils)[None, :], axis=1)))


# ------------------------------------------------------------------------------------------------ données
def preparer(brut):
    M, _ = E.charger(brut)
    _, eq = E.etude_equipes(M, juger=False)
    with open(os.path.join(ICI, 'etude_nba.json'), encoding='utf-8') as f:
        reg = json.load(f)['joueurs']['reglages']
    C = E.passe_joueurs(M, eq['P'])
    cand = E.previsions_joueurs(C, reg)
    tot, mu = np.asarray(eq['total'], float), np.asarray(eq['mu'], float)
    equipes = []
    for i, m in enumerate(M):
        equipes.append({'saison': m['saison'], 'bulle': m['bulle'], 'cd': (tot[i] + mu[i]) / 2, 'ce': (tot[i] - mu[i]) / 2,
                        'pd': m['pd'], 'pe': m['pe'], 'ok': bool(np.isfinite(tot[i]) and np.isfinite(mu[i]))})
    joueurs = {}
    for r in range(len(C['match'])):
        if cand[r, 0] < MIN_MINUTES or not np.all(np.isfinite(cand[r])):
            continue
        joueurs.setdefault(int(C['match'][r]), []).append(
            {'camp': int(C['camp'][r]), 'min': float(cand[r, 0]), 'c': {s: float(cand[r, IX[s]]) for s in STATS_C},
             'y': {s: float(C['y'][r, IX[s]]) for s in STATS_C}})
    for L in joueurs.values():
        L.sort(key=lambda j: -j['min'])
    return equipes, joueurs


def lois_apprises(equipes, joueurs, saisons):
    ok = [i for i, e in enumerate(equipes) if e['ok'] and e['saison'] in saisons and not e['bulle']]
    cd = np.array([equipes[i]['cd'] for i in ok]); ce = np.array([equipes[i]['ce'] for i in ok])
    pd_ = np.array([equipes[i]['pd'] for i in ok], float); pe = np.array([equipes[i]['pe'] for i in ok], float)
    lois = {'D': Loi(cd, pd_), 'X': Loi(ce, pe), 'S': Loi(cd - ce, pd_ - pe), 'T': Loi(cd + ce, pd_ + pe)}
    for s in STATS_C:
        for t in range(len(TIERS) + 1):
            c, y = [], []
            for i in ok:
                for j in joueurs.get(i, []):
                    if tier(j['min']) == t:
                        c.append(j['c'][s]); y.append(j['y'][s])
            lois[f'{s}|{t}'] = Loi(np.array(c), np.array(y))
    return lois


def loi_de(lois, x):
    return lois[f"{x['s']}|{tier(x['min'])}"] if x['g'] == 'jo' else lois[x['v']]


def z_equipe(lois, e):
    c = {'D': e['cd'], 'X': e['ce'], 'S': e['cd'] - e['ce'], 'T': e['cd'] + e['ce']}
    y = {'D': e['pd'], 'X': e['pe'], 'S': e['pd'] - e['pe'], 'T': e['pd'] + e['pe']}
    return {k: float(lois[k].z(np.array([c[k]]), np.array([y[k]]))[0]) for k in EQUIPE}


def apprendre_correlations(equipes, joueurs, lois, saisons):
    """Corrélations des rangs normaux par familles de paires."""
    acc = {}

    def add(cle, a, b):
        acc.setdefault(cle, ([], []))
        acc[cle][0].append(a); acc[cle][1].append(b)

    for i, e in enumerate(equipes):
        if not (e['ok'] and e['saison'] in saisons and not e['bulle']):
            continue
        ze = z_equipe(lois, e)
        for a in range(4):
            for b in range(a + 1, 4):
                add(f'eq|{EQUIPE[a]}|{EQUIPE[b]}', ze[EQUIPE[a]], ze[EQUIPE[b]])
        J = joueurs.get(i, [])
        Z = []
        for j in J:
            Z.append({s: float(lois[f"{s}|{tier(j['min'])}"].z(np.array([j['c'][s]]), np.array([j['y'][s]]))[0]) for s in STATS_C})
        for j, zj in zip(J, Z):
            t = tier(j['min'])
            own, opp = ('D', 'X') if j['camp'] == 0 else ('X', 'D')
            marge = ze['S'] if j['camp'] == 0 else -ze['S']
            for s in STATS_C:
                add(f'jo|{s}|equipe|{t}', zj[s], ze[own])
                add(f'jo|{s}|adverse|{t}', zj[s], ze[opp])
                add(f'jo|{s}|marge|{t}', zj[s], marge)
                add(f'jo|{s}|total|{t}', zj[s], ze['T'])
            for a in range(len(STATS_C)):
                for b in range(a + 1, len(STATS_C)):
                    add(f'mj|{STATS_C[a]}|{STATS_C[b]}|{t}', zj[STATS_C[a]], zj[STATS_C[b]])
        for u in range(len(J)):
            for v in range(u + 1, len(J)):
                fam = 'co' if J[u]['camp'] == J[v]['camp'] else 'op'
                tt = '|'.join(str(x) for x in sorted((tier(J[u]['min']), tier(J[v]['min']))))
                for s in STATS_C:
                    for t in STATS_C:
                        k = '|'.join(sorted((s, t)))
                        add(f'{fam}|{k}|{tt}', Z[u][s], Z[v][t])
    return {k: round(corr(a, b), 4) for k, (a, b) in sorted(acc.items())}, {k: len(a) for k, (a, b) in acc.items()}


def rho(Rc, a, b):
    """Corrélation entre deux éléments décrits par (genre, …) — la même règle que l'outil privé (combines.js)."""
    if a['g'] == 'eq' and b['g'] == 'eq':
        if a['v'] == b['v']:
            return 1.0
        k = sorted((a['v'], b['v']), key=EQUIPE.index)
        return Rc.get(f'eq|{k[0]}|{k[1]}', 0.0)
    if a['g'] == 'eq':
        a, b = b, a
    if b['g'] == 'eq':                           # a joueur, b équipe
        t = tier(a['min'])
        v = b['v']
        if v == 'T':
            return Rc.get(f"jo|{a['s']}|total|{t}", 0.0)
        if v == 'S':
            r = Rc.get(f"jo|{a['s']}|marge|{t}", 0.0)
            return r if a['camp'] == 0 else -r
        own = 'D' if a['camp'] == 0 else 'X'
        return Rc.get(f"jo|{a['s']}|{'equipe' if v == own else 'adverse'}|{t}", 0.0)
    if a['id'] == b['id']:
        if a['s'] == b['s']:
            return 1.0
        k = sorted((a['s'], b['s']), key=STATS_C.index)
        return Rc.get(f"mj|{k[0]}|{k[1]}|{tier(a['min'])}", 0.0)
    fam = 'co' if a['camp'] == b['camp'] else 'op'
    tt = '|'.join(str(x) for x in sorted((tier(a['min']), tier(b['min']))))
    return Rc.get(f"{fam}|{'|'.join(sorted((a['s'], b['s'])))}|{tt}", 0.0)


# ------------------------------------------------------------------------------------------------ combinés jugés
def elements_types(e, J):
    """Pour un match : {type: [éléments]} ; élément = description + p (loi) + issue réelle."""
    dom = [j for j in J if j['camp'] == 0]
    ext = [j for j in J if j['camp'] == 1]
    out = {}
    if not dom or not ext:
        return out

    def jo(j, s, idj):
        n = max(1, int(round(j['c'][s])))
        return {'g': 'jo', 's': s, 'camp': j['camp'], 'min': j['min'], 'id': idj, 'centre': j['c'][s], 'n': n,
                'ok': j['y'][s] >= n}

    def eq(v):
        if v == 'S':
            return {'g': 'eq', 'v': 'S', 'n': 1, 'ok': e['pd'] - e['pe'] >= 1, 'centre': e['cd'] - e['ce']}
        c = e['cd'] + e['ce']
        n = int(math.floor(c)) + 1
        return {'g': 'eq', 'v': 'T', 'n': n, 'ok': e['pd'] + e['pe'] >= n, 'centre': c}

    a = dom[0]
    win_dom = eq('S')
    out['T1'] = [jo(a, 'points', 'a'), win_dom]
    out['T2'] = [jo(a, 'points', 'a'), eq('T')]
    if len(dom) > 1:
        out['T3'] = [jo(dom[0], 'points', 'a'), jo(dom[1], 'points', 'b')]
        out['T7'] = [win_dom, jo(dom[0], 'points', 'a'), jo(dom[1], 'points', 'b')]
    out['T4'] = [jo(a, 'points', 'a'), jo(a, 'passes', 'a')]
    out['T5'] = [jo(a, 'points', 'a'), jo(a, 'rebonds', 'a')]
    out['T6'] = [win_dom, eq('T')]
    out['T8'] = [jo(dom[0], 'points', 'a'), jo(ext[0], 'points', 'c')]
    return out


def p_element(lois, x):
    loi = loi_de(lois, x)
    return float(loi.p_au_moins(np.array([x['centre']]), np.array([x['n']]))[0])


def calibration(p, y):
    p, y = np.asarray(p), np.asarray(y, float)
    out, pire = [], 0.0
    for lo in range(0, 100, 10):
        m = (p * 100 >= lo) & (p * 100 < lo + 10)
        if m.sum() >= CAL_MIN:
            a, r = 100 * p[m].mean(), 100 * y[m].mean()
            out.append({'tranche': f'{lo}-{lo + 10}', 'n': int(m.sum()), 'annonce': round(a, 1), 'realise': round(r, 1)})
            pire = max(pire, abs(a - r))
    return out, round(pire, 1)


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def juger(equipes, joueurs, lois, Rc, rng, glissantes=False):
    res = {}
    cache = {}
    for per, saisons in JUGER.items():
        for i, e in enumerate(equipes):
            if not (e['ok'] and e['saison'] in saisons):
                continue
            if glissantes:
                s0 = e['saison']
                if s0 not in cache:
                    cache[s0] = lois_apprises(equipes, joueurs, tuple(x for x in (s0 - 2, s0 - 1) if x != 2020))
                lois = cache[s0]
            for typ, els in elements_types(e, joueurs.get(i, [])).items():
                ps = [p_element(lois, x) for x in els]
                if not all(0.02 < p < 0.98 for p in ps):
                    continue
                R = np.array([[rho(Rc, a, b) if a is not b else 1.0 for b in els] for a in els])
                s = phi_inv(1 - np.array(ps))
                pj = joint_copule(R, s, rng, 4000)
                pi = float(np.prod(ps))
                y = all(x['ok'] for x in els)
                d = res.setdefault(typ, {'periode_1': [], 'periode_2': []})
                d[per].append((pj, pi, y))
    out = {}
    for typ, d in sorted(res.items()):
        r = {'periodes': {}}
        tout = d['periode_1'] + d['periode_2']
        for per, L in d.items():
            if not L:
                continue
            A = np.array(L, float)
            g = ll(A[:, 1], A[:, 2]) - ll(A[:, 0], A[:, 2])
            r['periodes'][per] = {'n': len(L), 'gain_ll': round(float(g.mean()), 5),
                                  'erreur_type': round(float(g.std(ddof=1) / math.sqrt(len(g))), 5)}
        A = np.array(tout, float)
        g = ll(A[:, 1], A[:, 2]) - ll(A[:, 0], A[:, 2])
        cal, pire = calibration(A[:, 0], A[:, 2])
        cal_i, pire_i = calibration(A[:, 1], A[:, 2])
        sens = all(x['gain_ll'] > 0 for x in r['periodes'].values()) and len(r['periodes']) == 2
        r.update(n=len(tout), gain_ll=round(float(g.mean()), 5), meme_sens=sens,
                 realise=round(100 * float(A[:, 2].mean()), 1), annonce_copule=round(100 * float(A[:, 0].mean()), 1),
                 annonce_independance=round(100 * float(A[:, 1].mean()), 1),
                 effet_du_lien=round(float(A[:, 0].mean() / A[:, 1].mean()), 3),
                 calibration_copule=cal, pire_ecart_copule=pire, calibration_independance=cal_i, pire_ecart_independance=pire_i)
        r['retenu'] = bool(r['gain_ll'] >= GAIN_MIN and r['n'] >= N_MIN and sens and pire <= CAL_TOL)
        out[typ] = r
    return out


TYPES = {'T1': 'joueur points + son équipe gagne', 'T2': 'joueur points + total du match',
         'T3': 'deux coéquipiers points', 'T4': 'points + passes du même joueur', 'T5': 'points + rebonds du même joueur',
         'T6': 'équipe gagne + total', 'T7': 'équipe gagne + deux de ses joueurs points', 'T8': 'un joueur de chaque équipe, points'}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    sortie, brut = SORTIE, E.BRUT
    i = 0
    while i < len(argv):
        if argv[i] == '--brut':
            brut, i = argv[i + 1], i + 2
        else:
            sortie, i = argv[i], i + 1
    t0 = time.time()
    equipes, joueurs = preparer(brut)
    print(f'préparé : {len(equipes)} matchs, {sum(len(v) for v in joueurs.values())} lignes joueurs ({time.time() - t0:.0f} s)', flush=True)
    lois = lois_apprises(equipes, joueurs, APPRENDRE)
    Rc, nc = apprendre_correlations(equipes, joueurs, lois, APPRENDRE)
    rng = np.random.default_rng(1141)
    types = juger(equipes, joueurs, lois, Rc, rng)
    gliss = juger(equipes, joueurs, lois, Rc, np.random.default_rng(1141), glissantes=True)
    doc = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': __doc__.split('RÈGLE ÉCRITE AVANT LE CALCUL')[1].split('Écrit basket')[0].strip(),
           'apprendre': list(APPRENDRE), 'juger': {k: list(v) for k, v in JUGER.items()},
           'stats': list(STATS_C), 'tiers_minutes': list(TIERS), 'min_minutes': MIN_MINUTES,
           'correlations': Rc, 'n_paires': nc, 'libelles': TYPES, 'types': types,
           'retenus': sorted(k for k, v in types.items() if v['retenu']),
           'controle_marges_glissantes': {
               'pourquoi': "Ajouté APRÈS le premier calcul (27/12/2026), en information : la règle juge les % de chaque élément "
                           "avec une loi apprise sur 2016-2022, or les scores ont monté depuis ; la calibration du combiné "
                           "mesure alors surtout l'erreur des % de chaque élément, pas le lien. Ici, les % de chaque élément "
                           "viennent des deux saisons précédant la saison jugée (comme une production qui se met à jour) ; "
                           "les corrélations restent celles de l'apprentissage. Le verdict de la règle ne change pas.",
               'types': gliss, 'bons': sorted(k for k, v in gliss.items() if v['retenu'])},
           'temps_s': round(time.time() - t0, 1)}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for k, v in types.items():
        print(k, TYPES[k], '| n', v['n'], '| gain', v['gain_ll'], '| lien ×', v['effet_du_lien'], '| réel', v['realise'],
              'copule', v['annonce_copule'], 'indép.', v['annonce_independance'], '| pire', v['pire_ecart_copule'],
              '| retenu', v['retenu'], flush=True)
    for k, v in gliss.items():
        print('glissantes', k, '| gain', v['gain_ll'], '| réel', v['realise'], 'copule', v['annonce_copule'], 'indép.',
              v['annonce_independance'], '| pire', v['pire_ecart_copule'], '| bon', v['retenu'], flush=True)
    print(f'{time.time() - t0:.0f} s → {sortie}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
