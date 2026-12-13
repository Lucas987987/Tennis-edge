#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/modele_foot_v2.py — paquet 956 : extensions optionnelles du modèle de buts (étude des améliorations).

Même modèle que foot/modele_foot.py (Dixon-Coles pondéré, numpy seul, Newton), avec trois options, toutes
éteintes par défaut (dans ce cas `ajuster_v2` rend le même résultat que `modele_foot.ajuster`) :

    log λ (buts domicile)  = c + h + att[dom] − def[ext] + η[dom] + β · x
    log μ (buts extérieur) = c     + att[ext] − def[dom] − η[dom] − β · x

- A. `priors` : valeur a priori (attaque, défense) propre à certaines équipes, à la place du malus fixe −δ
  des promus. Sert à faire partir un promu (ou un relégué) de sa force mesurée dans l'autre division
  (`forces_division`, `priors_autre_division`).
- B. `pen_terrain` : avantage du terrain propre à chaque équipe η[dom], ramené vers 0 par une pénalité L2
  (force `pen_terrain`). h reste l'avantage moyen du championnat.
- C. `repos` = (β, x) : x est un tableau (nombre de matchs du championnat × k) de variables de repos connues
  avant le match (`variables_repos`), β les k coefficients FIXES (appris ailleurs, pas réajustés ici).

Rien ici ne lit de cote. Le module ne lit ni n'écrit aucun fichier. Numpy seul.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modele_foot as MO  # noqa: E402

REPOS_COURT = 4      # repos « court » : dernier match de championnat il y a 4 jours ou moins
REPOS_LONG = (9, 30)  # repos « long » : entre 9 et 30 jours (au-delà : intersaison, ignorée)


def ajuster_v2(ch: MO.Championnat, coupure: int, xi: float, pen: float, delta: float, w: float,
               promus: set, init=None, a_predire=(), priors: dict | None = None,
               pen_terrain: float | None = None, repos=None) -> dict | None:
    """Comme modele_foot.ajuster, avec les options A (priors), B (pen_terrain) et C (repos).

    priors : {nom d'équipe: (a priori attaque, a priori défense)} — remplace −δ pour ces équipes.
    pen_terrain : None ou 0 = pas d'avantage du terrain par équipe.
    repos : None ou (β, x) avec x de forme (len(ch.j), len(β)).
    """
    m = (ch.j < coupure) & (ch.j >= coupure - MO.FENETRE_JOURS)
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
    prior_a, prior_d = np.zeros(n), np.zeros(n)
    for e in promus:
        g = ch.idx.get(e)
        if g is not None and g in loc:
            prior_a[loc[g]] = prior_d[loc[g]] = -delta
    for e, (pa, pd) in (priors or {}).items():
        g = ch.idx.get(e)
        if g is not None and g in loc:
            prior_a[loc[g]], prior_d[loc[g]] = pa, pd
    terrain = bool(pen_terrain)
    if repos is not None and len(repos[0]):
        beta = np.asarray(repos[0], dtype=float)
        dec = np.asarray(repos[1], dtype=float)[m] @ beta
    else:
        beta, dec = None, np.zeros(len(di))
    sw = wt.sum()
    nm = len(di)
    P = 2 * n + 2 + (n if terrain else 0)
    lig = np.arange(nm)
    Xd, Xe = np.zeros((nm, P)), np.zeros((nm, P))
    Xd[lig, di] = 1.0
    Xd[lig, n + ei] = -1.0
    Xd[:, 2 * n] = 1.0
    Xd[:, 2 * n + 1] = 1.0
    Xe[lig, ei] = 1.0
    Xe[lig, n + di] = -1.0
    Xe[:, 2 * n] = 1.0
    if terrain:
        Xd[lig, 2 * n + 2 + di] = 1.0
        Xe[lig, 2 * n + 2 + di] = -1.0
    pen_vec = np.zeros(P)
    pen_vec[:2 * n] = pen
    cible = np.zeros(P)
    cible[:n], cible[n:2 * n] = prior_a, prior_d
    if terrain:
        pen_vec[2 * n + 2:] = pen_terrain

    def valeur(p):
        ed = Xd @ p + dec
        ee = Xe @ p - dec
        v = np.sum(wt * (np.exp(ed) - yd * ed)) + np.sum(wt * (np.exp(ee) - ye * ee))
        return (v + np.sum(pen_vec * (p - cible) ** 2)) / sw

    def derivees(p):
        ld = np.exp(Xd @ p + dec)
        le = np.exp(Xe @ p - dec)
        g = Xd.T @ (wt * (ld - yd)) + Xe.T @ (wt * (le - ye)) + 2 * pen_vec * (p - cible)
        H = (Xd * (wt * ld)[:, None]).T @ Xd + (Xe * (wt * le)[:, None]).T @ Xe
        H[np.arange(P), np.arange(P)] += 2 * pen_vec
        return g / sw, H / sw

    x0 = np.zeros(P)
    x0[2 * n] = math.log(max((np.sum(wt * (bd + be)) / (2 * sw)), 0.3))
    x0[2 * n + 1] = 0.25
    if init is not None:
        for g_, k in loc.items():
            if g_ in init["att"]:
                x0[k] = init["att"][g_]
                x0[n + k] = init["def"][g_]
                if terrain and g_ in init.get("terrain", {}):
                    x0[2 * n + 2 + k] = init["terrain"][g_]
        x0[2 * n], x0[2 * n + 1] = init["c"], init["h"]
    p = x0.copy()
    fp = valeur(p)
    for _ in range(50):
        g, H = derivees(p)
        try:
            pas = np.linalg.solve(H + 1e-9 * np.eye(P), g)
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
    lam = np.exp(Xd @ p + dec)
    mu = np.exp(Xe @ p - dec)
    rho = MO.estimer_rho(bd, be, lam, mu, wt)
    par = {"att": {g: float(a[k]) for g, k in loc.items()}, "def": {g: float(d[k]) for g, k in loc.items()},
           "c": float(c), "h": float(h), "rho": rho, "conv": conv, "n": int(m.sum()),
           "prior": {g: float(prior_a[k]) for g, k in loc.items()},
           "prior_def": {g: float(prior_d[k]) for g, k in loc.items()}}
    if terrain:
        par["terrain"] = {g: float(p[2 * n + 2 + k]) for g, k in loc.items()}
    if beta is not None:
        par["repos"] = [float(b) for b in beta]
    return par


def buts_attendus_v2(par: dict, ch: MO.Championnat, dom: str, ext: str, x_repos=None) -> tuple[float, float]:
    """(λ, μ) d'un match ; x_repos = variables de repos du match (même ordre que par["repos"])."""
    lam, mu = MO.buts_attendus(par, ch, dom, ext)
    z = 0.0
    if "terrain" in par:
        z += par["terrain"].get(ch.idx.get(dom), 0.0)
    if x_repos is not None and par.get("repos"):
        z += float(np.dot(par["repos"], x_repos))
    if z:
        lam, mu = lam * math.exp(z), mu * math.exp(-z)
    return lam, mu


# ---------------------------------------------------------------- A. force dans l'autre division

def forces_division(ch: MO.Championnat, coupure: int, xi: float, pen: float, delta: float, w: float,
                    saison: str) -> dict:
    """{nom: (attaque, défense)} des équipes de la saison `saison` de ce championnat, ajustées sur les matchs
    joués avant `coupure`, centrées sur la moyenne de ces équipes."""
    eq = ch.equipes_saison.get(saison)
    if not eq:
        return {}
    par = MO.ajuster(ch, coupure, xi, pen, delta, w, ch.promus(saison))
    if par is None:
        return {}
    ok = [e for e in eq if ch.idx[e] in par["att"]]
    if not ok:
        return {}
    ma = float(np.mean([par["att"][ch.idx[e]] for e in ok]))
    md = float(np.mean([par["def"][ch.idx[e]] for e in ok]))
    return {e: (par["att"][ch.idx[e]] - ma, par["def"][ch.idx[e]] - md) for e in ok}


def priors_autre_division(promus: set, forces: dict, kappa: float, decalage: float) -> dict:
    """A priori (attaque, défense) = κ · force dans l'autre division + décalage, pour les équipes qui en viennent.
    décalage < 0 pour un promu (il monte), > 0 pour un relégué (il descend)."""
    return {e: (kappa * forces[e][0] + decalage, kappa * forces[e][1] + decalage) for e in promus if e in forces}


# ---------------------------------------------------------------- C. repos

def jours_repos(ch: MO.Championnat) -> tuple[np.ndarray, np.ndarray]:
    """Jours depuis le dernier match de championnat (dans ces données) de l'équipe à domicile / à l'extérieur.
    nan si aucun match avant."""
    dernier: dict[int, int] = {}
    rd, re_ = np.full(len(ch.j), np.nan), np.full(len(ch.j), np.nan)
    for k in range(len(ch.j)):
        j, a, b = int(ch.j[k]), int(ch.dom[k]), int(ch.ext[k])
        if a in dernier:
            rd[k] = j - dernier[a]
        if b in dernier:
            re_[k] = j - dernier[b]
        dernier[a] = dernier[b] = j
    return rd, re_


def _indic(r):
    r = np.asarray(r, dtype=float)
    with np.errstate(invalid="ignore"):
        court = (r <= REPOS_COURT).astype(float)
        long_ = ((r >= REPOS_LONG[0]) & (r <= REPOS_LONG[1])).astype(float)
    return court, long_


def variables_repos_match(repos_dom, repos_ext) -> np.ndarray:
    """x = [court(dom) − court(ext), long(dom) − long(ext)] ; vaut 0 quand les deux équipes sont dans le même cas."""
    cd, ld = _indic(repos_dom)
    ce, le = _indic(repos_ext)
    return np.stack([cd - ce, ld - le], axis=-1)


def variables_repos(ch: MO.Championnat) -> np.ndarray:
    """Tableau (matchs × 2) des variables de repos de tous les matchs du championnat."""
    return variables_repos_match(*jours_repos(ch))


def repos_avant(ch: MO.Championnat, equipe: str, jour: int) -> float:
    """Jours de repos d'une équipe avant un match à venir le jour `jour` (ordinal) ; nan si aucun match avant."""
    g = ch.idx.get(equipe)
    if g is None:
        return float("nan")
    m = ((ch.dom == g) | (ch.ext == g)) & (ch.j < jour)
    return float(jour - ch.j[m].max()) if m.any() else float("nan")


def apprendre_repos(lam, mu, bd, be, x, ridge: float = 1e-6) -> list[float]:
    """β par maximum de vraisemblance de Poisson : buts dom ~ λ·exp(β·x), buts ext ~ μ·exp(−β·x) (Newton)."""
    lam, mu, bd, be = (np.asarray(v, dtype=float) for v in (lam, mu, bd, be))
    x = np.asarray(x, dtype=float)
    b = np.zeros(x.shape[1])
    for _ in range(50):
        z = x @ b
        ld, le = lam * np.exp(z), mu * np.exp(-z)
        g = x.T @ (ld - bd) - x.T @ (le - be) + 2 * ridge * b
        H = (x * (ld + le)[:, None]).T @ x + 2 * ridge * np.eye(len(b))
        pas = np.linalg.solve(H, g)
        b = b - pas
        if np.max(np.abs(pas)) < 1e-10:
            break
    return [float(v) for v in b]
