#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/nouveaux_foot.py — paquet 954 : les nouveaux pronostics de l'algo foot (fonctions pures de production).

Trois familles, jugées par foot/etude_nouveaux_foot.py (règle pré-enregistrée, verdicts et paramètres gelés dans
foot/etude_nouveaux_foot.json) :

1. depuis_grille(g, p1n2=None) : double chance, une équipe marque, une équipe n'encaisse pas, plus/moins 0,5 but —
   lus dans la grille de scores du modèle de production (modele_foot.grille), sans aucun nouveau modèle.
2. mi_temps(lam, mu, kappa, rho) : résultat à la mi-temps et plus de 0,5 / 1,5 but en première période.
   Buts attendus à la mi-temps = κ × buts attendus du match, même forme Dixon-Coles avec un ρ propre.
3. Corners et cartons jaunes : Comptes (tableaux d'un comptage par équipe), ajuster_comptes (forces par équipe
   pondérées dans le temps, même principe que modele_foot.ajuster), taux, predire_comptes.
       log λ (comptage domicile)  = c + h + att[dom] − def[ext]
       log μ (comptage extérieur) = c     + att[ext] − def[dom]
   total du match ~ Poisson(λ + μ), ou binomiale négative de taille r si l'étude l'a retenue ;
   partage du total entre les deux équipes ~ binomiale(part λ / (λ + μ)), ou bêta-binomiale de concentration s.
   Pour les cartons : att = cartons reçus, −def = cartons provoqués chez l'adversaire, c = effet championnat.

Le module ne lit qu'un fichier (parametres() : le JSON de l'étude) et n'en écrit aucun. Numpy seul.
"""
from __future__ import annotations

import json
import math
import os

import numpy as np

import modele_foot as MO

ICI = os.path.dirname(os.path.abspath(__file__))
JSON_ETUDE = os.path.join(ICI, "etude_nouveaux_foot.json")

T_MAX = 45                      # total maximal de la loi des comptages (corners, cartons)
SEUILS_CORNERS = (8.5, 9.5, 10.5)
SEUILS_CARTONS = (3.5, 4.5, 5.5)
COLONNES = {"corners": (12, 13), "cartons": (14, 15)}
MATCHS_MIN = 60


# ------------------------------------------------------------------------------------------------ famille 1

def depuis_grille(g: np.ndarray, p1n2: dict | None = None) -> dict:
    """Pronostics tirés d'une grille de scores g[buts domicile, buts extérieur] (somme 1).

    p1n2 : {"1", "N", "2"} déjà recalé (étude 946) ; la double chance est alors la somme de ces issues.
    Sans p1n2, les trois issues sont lues dans la grille.
    """
    g = np.asarray(g, dtype=float)
    if p1n2 is None:
        p1, pn, p2 = float(np.tril(g, -1).sum()), float(np.trace(g)), float(np.triu(g, 1).sum())
    else:
        p1, pn, p2 = float(p1n2["1"]), float(p1n2["N"]), float(p1n2["2"])
    s = p1 + pn + p2
    p1, pn, p2 = p1 / s, pn / s, p2 / s
    tot = float(g.sum())
    zero = float(g[0, 0]) / tot

    def borne(x):
        return float(min(max(x, 0.0), 1.0))

    return {"1N": borne(p1 + pn), "N2": borne(pn + p2), "12": borne(p1 + p2),
            "dom_marque": borne(float(g[1:, :].sum()) / tot), "ext_marque": borne(float(g[:, 1:].sum()) / tot),
            "dom_sans_encaisser": borne(float(g[:, 0].sum()) / tot),
            "ext_sans_encaisser": borne(float(g[0, :].sum()) / tot),
            "plus0.5": borne(1.0 - zero), "moins0.5": borne(zero)}


# ------------------------------------------------------------------------------------------------ famille 2

def mi_temps(lam: float, mu: float, kappa: float, rho: float = 0.0) -> dict:
    """Pronostics de première période à partir des buts attendus du match (lam, mu)."""
    lm, mm = max(kappa * lam, 1e-6), max(kappa * mu, 1e-6)
    g = MO.grille(lm, mm, rho)
    k = np.arange(g.shape[0])
    tot = k[:, None] + k[None, :]
    return {"1": float(np.tril(g, -1).sum()), "N": float(np.trace(g)), "2": float(np.triu(g, 1).sum()),
            "plus": {0.5: float(g[tot > 0.5].sum()), 1.5: float(g[tot > 1.5].sum())},
            "attendu_dom": float(lm), "attendu_ext": float(mm)}


# ------------------------------------------------------------------------------------------------ famille 3

class Comptes:
    """Un comptage par équipe (corners, cartons…) sous forme de tableaux ; les matchs non renseignés sont écartés.

    Même interface que modele_foot.Championnat pour ce qui sert ici : j, saison, dom, ext, bd (comptage domicile),
    be (comptage extérieur), equipes, idx.
    """

    def __init__(self, doc: dict, famille: str = "corners", colonnes: tuple[int, int] | None = None):
        i_d, i_e = colonnes if colonnes is not None else COLONNES[famille]
        lignes, absents = [], []
        noms = set()
        for s, ms in sorted(doc["saisons"].items()):
            for m in ms:
                noms.update((m[2], m[3]))
                if m[i_d] is None or m[i_e] is None:
                    absents.append(s)
                    continue
                lignes.append((MO.jour(m[0]), s, m[2], m[3], m[i_d], m[i_e]))
        lignes.sort(key=lambda x: x[0])
        self.famille = famille
        self.equipes = sorted(noms)
        self.idx = {e: i for i, e in enumerate(self.equipes)}
        self.j = np.array([l[0] for l in lignes], dtype=np.int64)
        self.saison = [l[1] for l in lignes]
        self.dom = np.array([self.idx[l[2]] for l in lignes], dtype=np.int64)
        self.ext = np.array([self.idx[l[3]] for l in lignes], dtype=np.int64)
        self.bd = np.array([l[4] for l in lignes], dtype=float)
        self.be = np.array([l[5] for l in lignes], dtype=float)
        self.absents = absents          # saison de chaque match sans comptage renseigné

    @classmethod
    def tableaux(cls, jours, dom, ext, cd, ce, saisons=None, famille: str = "comptes"):
        """À partir de ses propres tableaux (jours ordinaux, noms d'équipes, comptages)."""
        o = cls.__new__(cls)
        ordre = np.argsort(np.asarray(jours), kind="stable")
        o.famille = famille
        o.equipes = sorted(set(dom) | set(ext))
        o.idx = {e: i for i, e in enumerate(o.equipes)}
        o.j = np.asarray(jours, dtype=np.int64)[ordre]
        o.saison = [saisons[i] if saisons is not None else "" for i in ordre]
        o.dom = np.array([o.idx[dom[i]] for i in ordre], dtype=np.int64)
        o.ext = np.array([o.idx[ext[i]] for i in ordre], dtype=np.int64)
        o.bd = np.asarray(cd, dtype=float)[ordre]
        o.be = np.asarray(ce, dtype=float)[ordre]
        o.absents = []
        return o


def ajuster_comptes(cc, coupure: int, xi: float, pen: float, init: dict | None = None, a_predire=()) -> dict | None:
    """Forces par équipe ajustées sur les matchs joués avant le jour `coupure` (ordinal), fenêtre de
    modele_foot.FENETRE_JOURS jours, poids exp(−ξ · âge), pénalité L2 `pen` vers 0. Newton, numpy seul.

    Renvoie {"att": {indice: valeur}, "def": {...}, "c", "h", "n"} ou None s'il y a moins de 60 matchs.
    """
    m = (cc.j < coupure) & (cc.j >= coupure - MO.FENETRE_JOURS)
    nobs = int(m.sum())
    if nobs < MATCHS_MIN:
        return None
    wt = np.exp(-xi * (coupure - cc.j[m]).astype(float))
    dom, ext = cc.dom[m], cc.ext[m]
    plus = [cc.idx[e] for e in a_predire if e in cc.idx]
    presents = np.unique(np.concatenate([dom, ext, np.array(plus, dtype=np.int64)]))
    n = len(presents)
    pos = np.full(len(cc.equipes), -1, dtype=np.int64)
    pos[presents] = np.arange(n)
    di, ei = pos[dom], pos[ext]
    r = np.arange(nobs)
    X = np.zeros((2 * nobs, 2 * n + 2))
    X[r, di] = 1.0
    X[r, n + ei] = -1.0
    X[r, 2 * n] = 1.0
    X[r, 2 * n + 1] = 1.0
    X[nobs + r, ei] = 1.0
    X[nobs + r, n + di] = -1.0
    X[nobs + r, 2 * n] = 1.0
    y = np.concatenate([cc.bd[m], cc.be[m]])
    W = np.concatenate([wt, wt])
    sw = float(wt.sum())
    penv = np.zeros(2 * n + 2)
    penv[:2 * n] = pen

    def valeur(p):
        eta = X @ p
        return float((np.sum(W * (np.exp(eta) - y * eta)) + np.sum(penv * p * p)) / sw)

    p = np.zeros(2 * n + 2)
    p[2 * n] = math.log(max(float(np.sum(W * y) / (2 * sw)), 0.05))
    if init is not None:
        for k, g in enumerate(presents.tolist()):
            if g in init["att"]:
                p[k], p[n + k] = init["att"][g], init["def"][g]
        p[2 * n], p[2 * n + 1] = init["c"], init["h"]
    fp = valeur(p)
    for _ in range(50):
        mu = np.exp(X @ p)
        g = (X.T @ (W * (mu - y)) + 2 * penv * p) / sw
        H = ((X * (W * mu)[:, None]).T @ X + np.diag(2 * penv)) / sw
        try:
            pas = np.linalg.solve(H + 1e-9 * np.eye(len(p)), g)
        except np.linalg.LinAlgError:
            pas = g
        t, pente = 1.0, float(g @ pas)
        q, fq = p, fp
        while t > 1e-6:
            q = p - t * pas
            fq = valeur(q)
            if fq <= fp - 1e-4 * t * pente:
                break
            t *= 0.5
        ecart = fp - fq
        p, fp = q, fq
        if abs(ecart) < 1e-12 or np.max(np.abs(t * pas)) < 1e-8:
            break
    return {"att": {g: float(p[k]) for k, g in enumerate(presents.tolist())},
            "def": {g: float(p[n + k]) for k, g in enumerate(presents.tolist())},
            "c": float(p[2 * n]), "h": float(p[2 * n + 1]), "n": nobs}


def taux(par: dict, cc, dom: str, ext: str) -> tuple[float, float]:
    """Comptages attendus (domicile, extérieur) ; une équipe inconnue vaut la moyenne du championnat."""
    gd, ge = cc.idx.get(dom), cc.idx.get(ext)
    ad, dd = par["att"].get(gd, 0.0), par["def"].get(gd, 0.0)
    ae, de = par["att"].get(ge, 0.0), par["def"].get(ge, 0.0)
    return math.exp(par["c"] + par["h"] + ad - de), math.exp(par["c"] + ae - dd)


def lgam(x) -> np.ndarray:
    """log Γ(x) pour x > 0 (récurrence puis Stirling), vectorisé, numpy seul."""
    z = np.array(x, dtype=float)
    acc = np.zeros_like(z)
    for _ in range(8):
        acc += np.log(z)
        z = z + 1.0
    z2 = z * z
    st = (z - 0.5) * np.log(z) - z + 0.5 * math.log(2 * math.pi) + 1 / (12 * z) - 1 / (360 * z * z2) \
        + 1 / (1260 * z * z2 * z2)
    return st - acc


def log_total(t, m, r: float | None = None) -> np.ndarray:
    """log P(total = t) : Poisson(m), ou binomiale négative de moyenne m et de taille r."""
    t = np.asarray(t, dtype=float)
    m = np.maximum(np.asarray(m, dtype=float), 1e-9)
    if r is None:
        return -m + t * np.log(m) - lgam(t + 1)
    return lgam(t + r) - lgam(r) - lgam(t + 1) + r * np.log(r / (r + m)) + t * np.log(m / (r + m))


def log_partage(x, t, part, s: float | None = None) -> np.ndarray:
    """log P(domicile = x | total = t) : binomiale(t, part), ou bêta-binomiale de concentration s."""
    x, t = np.asarray(x, dtype=float), np.asarray(t, dtype=float)
    part = np.clip(np.asarray(part, dtype=float), 1e-9, 1 - 1e-9)
    y = t - x
    comb = lgam(t + 1) - lgam(x + 1) - lgam(y + 1)
    if s is None:
        return comb + x * np.log(part) + y * np.log(1 - part)
    a, b = part * s, (1 - part) * s
    return comb + lgam(x + a) + lgam(y + b) - lgam(t + s) - lgam(a) - lgam(b) + lgam(a + b)


def loi_total(m: float, r: float | None = None) -> np.ndarray:
    """Loi du total du match sur 0…T_MAX (somme 1)."""
    p = np.exp(log_total(np.arange(T_MAX + 1), m, r))
    return p / p.sum()


def predire_comptes(lam: float, mu: float, r: float | None = None, s: float | None = None,
                    seuils=SEUILS_CORNERS) -> dict:
    """Pronostics d'un comptage (corners, cartons) à partir des comptages attendus des deux équipes.

    r : taille de la binomiale négative du total (None = Poisson) ; s : concentration de la bêta-binomiale du
    partage (None = binomiale). Renvoie {"attendu_dom", "attendu_ext", "attendu", "plus": {seuil: p},
    "dom", "egal", "ext"} où dom / egal / ext = qui en obtient le plus.
    """
    m = lam + mu
    pt = loi_total(m, r)
    k = np.arange(T_MAX + 1)
    T, x = k[:, None], k[None, :]
    ok = x <= T
    lp = log_partage(np.where(ok, x, 0), T + 0 * x, lam / m, s)
    S = np.where(ok, np.exp(lp), 0.0)
    S = S / S.sum(axis=1, keepdims=True)
    joint = pt[:, None] * S
    pd = float(joint[ok & (2 * x > T)].sum())
    pe = float(joint[ok & (2 * x == T)].sum())
    px = max(1.0 - pd - pe, 0.0)
    return {"attendu_dom": float(lam), "attendu_ext": float(mu), "attendu": float(m),
            "plus": {float(sl): float(min(max(pt[k > sl].sum(), 0.0), 1.0)) for sl in seuils},
            "dom": pd, "egal": pe, "ext": px}


def pronostics_comptes(cc, coupure: int, rencontres, reg: dict, seuils=None, init: dict | None = None) -> list:
    """Ajustement + prédiction : rencontres = [(dom, ext), …], reg = {"xi", "pen", "r", "s"} (JSON de l'étude).

    Renvoie une liste de dict (predire_comptes) dans l'ordre des rencontres, ou [] si l'historique est trop court.
    """
    if seuils is None:
        seuils = SEUILS_CARTONS if getattr(cc, "famille", "") == "cartons" else SEUILS_CORNERS
    noms = {e for d, e_ in rencontres for e in (d, e_)}
    par = ajuster_comptes(cc, coupure, reg["xi"], reg["pen"], init=init, a_predire=noms)
    if par is None:
        return []
    return [predire_comptes(*taux(par, cc, d, e), r=reg.get("r"), s=reg.get("s"), seuils=seuils)
            for d, e in rencontres]


def parametres(div: str | None = None, chemin: str | None = None) -> dict:
    """Paramètres gelés de l'étude 954 : {"mi_temps": {"kappa", "rho"}, "corners": {"xi", "pen", "r", "s"},
    "cartons": {...}, "publiables": [...]} pour un championnat, ou {div: …} pour tous."""
    with open(chemin or JSON_ETUDE, encoding="utf-8") as f:
        doc = json.load(f)["championnats"]
    tout = {d: {**v["parametres"], "publiables": v["publiables"]} for d, v in doc.items()}
    return tout if div is None else tout[div]
