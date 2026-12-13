#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/modele_foot.py — paquet 945 : le modèle de buts de l'algo foot (indépendant des cotes).

Dixon-Coles pondéré dans le temps, réajusté sur tous les résultats connus à chaque passage (l'algo apprend
de chaque journée) :
    log λ (buts domicile)  = c + h + att[dom] − def[ext]
    log μ (buts extérieur) = c     + att[ext] − def[dom]
    P(x, y) = τρ(x, y) · Poisson(x | λ) · Poisson(y | μ)       (τ : correction des scores 0-0, 1-0, 0-1, 1-1)

- poids d'un match = exp(−ξ · âge en jours) : les vieux matchs comptent de moins en moins ;
- pénalité L2 (force `pen`) qui ramène chaque équipe vers sa valeur a priori : 0 pour une équipe déjà dans
  le championnat la saison passée, −δ (attaque et défense) pour un promu ;
- variante « tirs cadrés » (w > 0) : la cible n'est plus le nombre de buts mais
  (1 − w) · buts + w · conv · tirs cadrés, où conv = buts / tirs cadrés du championnat sur la fenêtre.
  Les tirs cadrés sont plus nombreux et moins chanceux que les buts : ils mesurent mieux la force réelle.
  ρ est toujours ajusté sur les vrais buts.

Rien ici ne lit de cote. Le module ne lit ni n'écrit aucun fichier.
Numpy seul (paquet 948) : le test « Appliquer un paquet » n'a pas scipy. Le problème est convexe : méthode de
Newton avec recherche linéaire, section dorée pour ρ.
"""
from __future__ import annotations

import datetime as dt
import math

import numpy as np

MAX_BUTS = 10
FENETRE_JOURS = 1100


def jour(iso: str) -> int:
    return dt.date.fromisoformat(iso).toordinal()


def saison_precedente(s: str) -> str:
    a = int(s[:2])
    return f"{(a - 1) % 100:02d}{a:02d}"


class Championnat:
    """Les matchs d'un championnat sous forme de tableaux (une fois pour toutes)."""

    def __init__(self, doc: dict):
        lignes = []
        for s, ms in sorted(doc["saisons"].items()):
            for m in ms:
                lignes.append((jour(m[0]), s, m[2], m[3], m[4], m[5], m[10], m[11]))
        lignes.sort(key=lambda x: x[0])
        self.equipes = sorted({l[2] for l in lignes} | {l[3] for l in lignes})
        self.idx = {e: i for i, e in enumerate(self.equipes)}
        self.j = np.array([l[0] for l in lignes], dtype=np.int64)
        self.saison = [l[1] for l in lignes]
        self.dom = np.array([self.idx[l[2]] for l in lignes], dtype=np.int64)
        self.ext = np.array([self.idx[l[3]] for l in lignes], dtype=np.int64)
        self.bd = np.array([l[4] for l in lignes], dtype=float)
        self.be = np.array([l[5] for l in lignes], dtype=float)
        cd = np.array([np.nan if l[6] is None else l[6] for l in lignes], dtype=float)
        ce = np.array([np.nan if l[7] is None else l[7] for l in lignes], dtype=float)
        ok = ~(np.isnan(cd) | np.isnan(ce))
        self.cd = np.where(ok, cd, self.bd)    # tirs cadrés absents : on retombe sur les buts
        self.ce = np.where(ok, ce, self.be)
        self.cadres_ok = ok
        self.equipes_saison: dict[str, set] = {}
        for l in lignes:
            self.equipes_saison.setdefault(l[1], set()).update((l[2], l[3]))

    def promus(self, s: str, equipes=None) -> set:
        """Équipes de la saison s absentes du championnat la saison précédente."""
        avant = self.equipes_saison.get(saison_precedente(s))
        if avant is None:
            return set()
        cur = set(equipes) if equipes is not None else self.equipes_saison.get(s, set())
        return {e for e in cur if e not in avant}


def ajuster(ch: Championnat, coupure: int, xi: float, pen: float, delta: float, w: float,
            promus: set, init=None, a_predire=()) -> dict | None:
    """Ajuste le modèle sur les matchs joués avant le jour `coupure` (ordinal)."""
    m = (ch.j < coupure) & (ch.j >= coupure - FENETRE_JOURS)
    if m.sum() < 60:
        return None
    age = (coupure - ch.j[m]).astype(float)
    wt = np.exp(-xi * age)
    dom, ext = ch.dom[m], ch.ext[m]
    bd, be = ch.bd[m], ch.be[m]
    if w > 0:
        okc = ch.cadres_ok[m]
        tot_c = (ch.cd[m][okc] + ch.ce[m][okc]) * wt[okc]
        tot_b = (bd[okc] + be[okc]) * wt[okc]
        conv = tot_b.sum() / max(tot_c.sum(), 1e-9)
        # 959 : un match sans tirs cadrés garde ses buts tels quels (avant : ses buts étaient rabotés de 18 à 25 %,
        # Ligue 2 2010-2017 sans tirs cadrés dans la source)
        yd = np.where(okc, (1 - w) * bd + w * conv * ch.cd[m], bd)
        ye = np.where(okc, (1 - w) * be + w * conv * ch.ce[m], be)
    else:
        conv, yd, ye = None, bd, be
    presents = sorted(set(dom.tolist()) | set(ext.tolist()) | {ch.idx[e] for e in a_predire if e in ch.idx})
    loc = {g: k for k, g in enumerate(presents)}
    n = len(presents)
    di = np.array([loc[g] for g in dom])
    ei = np.array([loc[g] for g in ext])
    prior = np.zeros(n)
    for e in promus:
        g = ch.idx.get(e)
        if g is not None and g in loc:
            prior[loc[g]] = -delta
    sw = wt.sum()

    def valeur(p):
        a, d, c, h = p[:n], p[n:2 * n], p[2 * n], p[2 * n + 1]
        ed = c + h + a[di] - d[ei]
        ee = c + a[ei] - d[di]
        v = np.sum(wt * (np.exp(ed) - yd * ed)) + np.sum(wt * (np.exp(ee) - ye * ee))
        return (v + pen * (np.sum((a - prior) ** 2) + np.sum((d - prior) ** 2))) / sw

    def derivees(p):
        a, d, c, h = p[:n], p[n:2 * n], p[2 * n], p[2 * n + 1]
        ld = np.exp(c + h + a[di] - d[ei])
        le = np.exp(c + a[ei] - d[di])
        rd, re_ = wt * (ld - yd), wt * (le - ye)
        g = np.concatenate([np.bincount(di, rd, n) + np.bincount(ei, re_, n) + 2 * pen * (a - prior),
                            -np.bincount(ei, rd, n) - np.bincount(di, re_, n) + 2 * pen * (d - prior),
                            [rd.sum() + re_.sum(), rd.sum()]])
        H = np.zeros((2 * n + 2, 2 * n + 2))
        C, Hh = np.full(len(di), 2 * n), np.full(len(di), 2 * n + 1)
        for poids, idx, sg in ((wt * ld, (di, n + ei, C, Hh), (1, -1, 1, 1)),
                               (wt * le, (ei, n + di, C), (1, -1, 1))):
            for u, su in zip(idx, sg):
                for v, sv in zip(idx, sg):
                    np.add.at(H, (u, v), su * sv * poids)
        H[np.arange(2 * n), np.arange(2 * n)] += 2 * pen
        return g / sw, H / sw

    x0 = np.zeros(2 * n + 2)
    x0[2 * n] = math.log(max((np.sum(wt * (bd + be)) / (2 * sw)), 0.3))
    x0[2 * n + 1] = 0.25
    if init is not None:
        for g_, k in loc.items():
            if g_ in init["att"]:
                x0[k] = init["att"][g_]
                x0[n + k] = init["def"][g_]
        x0[2 * n], x0[2 * n + 1] = init["c"], init["h"]
    p = x0.copy()
    fp = valeur(p)
    for _ in range(50):
        g, H = derivees(p)
        try:
            pas = np.linalg.solve(H + 1e-9 * np.eye(len(p)), g)
        except np.linalg.LinAlgError:
            pas = g
        t = 1.0
        while t > 1e-6:
            q = p - t * pas
            fq = valeur(q)
            if fq <= fp - 1e-4 * t * float(g @ pas):
                break
            t *= 0.5
        p, ecart = q, fp - fq
        fp = fq
        if abs(ecart) < 1e-12 or np.max(np.abs(t * pas)) < 1e-8:
            break
    a, d, c, h = p[:n], p[n:2 * n], p[2 * n], p[2 * n + 1]
    lam = np.exp(c + h + a[di] - d[ei])
    mu = np.exp(c + a[ei] - d[di])
    rho = estimer_rho(bd, be, lam, mu, wt)
    return {"att": {g: float(a[k]) for g, k in loc.items()}, "def": {g: float(d[k]) for g, k in loc.items()},
            "c": float(c), "h": float(h), "rho": rho, "conv": conv, "n": int(m.sum()),
            "prior": {g: float(prior[k]) for g, k in loc.items()}}


def estimer_rho(x, y, lam, mu, wt) -> float:
    bas = (x <= 1) & (y <= 1)
    xb, yb, lb, mb, wb = x[bas], y[bas], lam[bas], mu[bas], wt[bas]

    def nll(r):
        t = tau(xb, yb, lb, mb, r)
        if np.any(t <= 1e-9):
            return 1e9
        return -np.sum(wb * np.log(t))

    borne_basse = max(-0.25, -0.99 / max(float(np.max(lb * mb)), 1e-9))
    return section_doree(nll, borne_basse, 0.15)


def section_doree(f, a: float, b: float, tol: float = 1e-6) -> float:
    """Minimum d'une fonction unimodale sur [a, b]."""
    r = (math.sqrt(5) - 1) / 2
    c, d = b - r * (b - a), a + r * (b - a)
    fc, fd = f(c), f(d)
    while b - a > tol:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - r * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + r * (b - a)
            fd = f(d)
    return float((a + b) / 2)


def poisson_pmf(k: np.ndarray, lam: float) -> np.ndarray:
    lg = np.array([math.lgamma(x + 1) for x in k])
    return np.exp(-lam + k * math.log(lam) - lg)


def tau(x, y, lam, mu, rho):
    out = np.ones(np.broadcast(x, y, lam, mu).shape)
    out = np.where((x == 0) & (y == 0), 1 - lam * mu * rho, out)
    out = np.where((x == 0) & (y == 1), 1 + lam * rho, out)
    out = np.where((x == 1) & (y == 0), 1 + mu * rho, out)
    out = np.where((x == 1) & (y == 1), 1 - rho, out)
    return out


def buts_attendus(par: dict, ch: Championnat, dom: str, ext: str) -> tuple[float, float]:
    gd, ge = ch.idx.get(dom), ch.idx.get(ext)

    def val(tab, g, e):
        if g is not None and g in tab:
            return tab[g]
        return -par.get("delta_inconnu", 0.0)

    ad, dd = val(par["att"], gd, dom), val(par["def"], gd, dom)
    ae, de = val(par["att"], ge, ext), val(par["def"], ge, ext)
    lam = math.exp(par["c"] + par["h"] + ad - de)
    mu = math.exp(par["c"] + ae - dd)
    return lam, mu


def grille(lam: float, mu: float, rho: float) -> np.ndarray:
    k = np.arange(MAX_BUTS + 1)
    g = np.outer(poisson_pmf(k, lam), poisson_pmf(k, mu))
    t = tau(k[:, None], k[None, :], lam, mu, rho)
    g = np.clip(g * t, 0, None)
    return g / g.sum()


def marches(g: np.ndarray) -> dict:
    """Les probabilités publiables d'une grille de scores."""
    k = np.arange(g.shape[0])
    tot = k[:, None] + k[None, :]
    p1 = float(np.tril(g, -1).sum())
    pn = float(np.trace(g))
    p2 = float(np.triu(g, 1).sum())
    plus = {s: float(g[tot > s].sum()) for s in (0.5, 1.5, 2.5, 3.5, 4.5)}
    btts = float(g[1:, 1:].sum())
    ordre = np.dstack(np.unravel_index(np.argsort(-g, axis=None), g.shape))[0][:6]
    scores = [[int(a), int(b), round(float(g[a, b]), 4)] for a, b in ordre]
    return {"1": p1, "N": pn, "2": p2, "plus": plus, "btts": btts, "scores": scores}
