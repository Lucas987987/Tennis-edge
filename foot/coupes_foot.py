#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/coupes_foot.py — paquet 966 : les briques du modèle des Coupes d'Europe (fonctions pures, réutilisables en
production). Le module ne lit ni n'écrit aucun fichier ; numpy seul.

RECONNAISSANCE D'UN NOM ESPN (règle fixée le 13/12/2026)
  1. d'abord la table des noms ESPN → football-data (espn_foot.charger_noms(), tous championnats confondus) : le nom
     football-data trouvé est retenu s'il joue dans UN championnat connu la saison du match (une équipe connue de la
     table mais absente de tous les championnats cette saison-là n'est pas reconnue) ;
  2. sinon le nom normalisé (minuscules, accents retirés, tirets / points / apostrophes → espaces, sigles « FC »,
     « AFC », « SC »… retirés) est comparé aux noms normalisés des équipes football-data des championnats la saison
     du match : il est retenu seulement si UNE SEULE équipe correspond nettement (difflib ratio ≥ 0,85 et au moins
     0,1 d'avance sur la deuxième). Dans le doute, l'équipe n'est pas reconnue et le match n'est pas jugé.

MODÈLE D'UN MATCH DE COUPE
  force d'une équipe = sa force dans son championnat (modèle de championnat ajusté sur les matchs avant le lundi),
  centrée sur la moyenne des équipes de son championnat cette saison, plus le décalage de niveau de son championnat :
      log λ (buts domicile)  = c + h + (att[dom] + A[championnat dom]) − (def[ext] + D[championnat ext])
      log μ (buts extérieur) = c     + (att[ext] + A[championnat ext]) − (def[dom] + D[championnat dom])
  A et D (un couple par championnat, référence = 0), c et h (par coupe) : maximum de vraisemblance de Poisson sur
  l'apprentissage, pénalité L2 vers 0 sur A et D. ρ (correction des petits scores) estimé sur l'apprentissage.
"""
from __future__ import annotations

import datetime as dt
import difflib
import math
import os
import sys
import unicodedata

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modele_foot as MO  # noqa: E402

RATIO_MIN = 0.85
AVANCE_MIN = 0.1
SIGLES = {"fc", "afc", "sc", "cf", "ac", "as", "ss", "ssc", "us", "rc", "cd", "ud", "sv", "fk", "sk", "kv", "krc",
          "rsc"}


# ---------------------------------------------------------------- noms

def normaliser(nom: str) -> str:
    """« Atlético-Nord F.C. » → « atletico nord »."""
    t = unicodedata.normalize("NFKD", str(nom or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = t.replace(".", "")
    t = "".join(c if c.isalnum() else " " for c in t)
    mots = t.split()
    utiles = [m for m in mots if m not in SIGLES]
    return " ".join(utiles or mots)


def reconnaitre(nom: str, table: dict, equipes_par_div: dict):
    """(championnat, nom football-data) d'un nom ESPN, ou None.

    table = espn_foot.charger_noms() ({championnat: {nom ESPN: nom football-data}}) ;
    equipes_par_div = {championnat: équipes football-data de ce championnat la saison du match}."""
    nom = str(nom or "").strip()
    if not nom:
        return None
    connus = {t[nom] for t in (table or {}).values() if isinstance(t, dict) and nom in t}
    if connus:
        places = [(d, fd) for fd in connus for d, eq in equipes_par_div.items() if fd in eq]
        return places[0] if len(places) == 1 else None
    cible = normaliser(nom)
    if not cible:
        return None
    notes = []
    for d, eq in equipes_par_div.items():
        for fd in eq:
            notes.append((difflib.SequenceMatcher(None, cible, normaliser(fd)).ratio(), d, fd))
    if not notes:
        return None
    notes.sort(key=lambda x: (-x[0], x[1], x[2]))
    r1, d1, fd1 = notes[0]
    r2 = notes[1][0] if len(notes) > 1 else 0.0
    if r1 >= RATIO_MIN and r1 - r2 >= AVANCE_MIN:
        return d1, fd1
    return None


# ---------------------------------------------------------------- dates

def saison_du(iso: str) -> str:
    """Saison « 2526 » d'une date AAAA-MM-JJ (bascule au 1er juillet, comme football-data)."""
    j = dt.date.fromisoformat(iso[:10])
    a = j.year if j.month >= 7 else j.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"


def lundi(o: int) -> int:
    return o - dt.date.fromordinal(o).weekday()


# ---------------------------------------------------------------- forces d'un championnat

def equipes_de(ch: MO.Championnat, saison: str) -> set:
    """Les équipes du championnat cette saison (à défaut : celles de la saison précédente, début de saison en production)."""
    return set(ch.equipes_saison.get(saison) or ch.equipes_saison.get(MO.saison_precedente(saison)) or ())


def forces_centrees(ch: MO.Championnat, coupure: int, reglage: dict, saison: str, init=None, equipes=None):
    """Forces (attaque, défense) de chaque équipe du championnat, centrées sur la moyenne du championnat cette saison.

    Modèle de championnat ajusté sur les matchs joués AVANT le jour `coupure` (ordinal) avec le réglage gelé
    {"xi", "pen", "delta", "w"}. Renvoie ({équipe: (attaque centrée, défense centrée)}, ajustement) — l'ajustement se
    repasse en `init` la semaine suivante (départ à chaud) — ou (None, None) si l'historique est trop court."""
    eq = set(equipes) if equipes else equipes_de(ch, saison)
    eq = {e for e in eq if e in ch.idx}
    if not eq or len(ch.j) == 0:
        return None, None
    par = MO.ajuster(ch, coupure, reglage["xi"], reglage["pen"], reglage["delta"], reglage.get("w", 0.0),
                     ch.promus(saison, eq), init=init, a_predire=eq)
    if par is None:
        return None, None
    ids = [ch.idx[e] for e in eq if ch.idx[e] in par["att"]]
    ma = float(np.mean([par["att"][g] for g in ids]))
    md = float(np.mean([par["def"][g] for g in ids]))
    return {ch.equipes[g]: (par["att"][g] - ma, par["def"][g] - md) for g in ids}, par


# ---------------------------------------------------------------- niveaux des championnats

def apprendre(lignes: list, divs, reference: str, pen: float) -> dict:
    """Décalages de niveau par championnat (attaque, défense), c et h par coupe, ρ.

    lignes = [{"coupe", "dom": (championnat, attaque centrée, défense centrée), "ext": (…), "x": buts dom, "y": buts ext}].
    Maximum de vraisemblance de Poisson (convexe : Newton avec recherche linéaire), pénalité L2 `pen` vers 0 sur les
    décalages, championnat `reference` fixé à 0."""
    libres = sorted(d for d in set(divs) if d != reference)
    coupes = sorted({l["coupe"] for l in lignes})
    nl, nc, n = len(libres), len(coupes), len(lignes)
    if n == 0:
        raise ValueError("aucun match d'apprentissage")
    il = {d: k for k, d in enumerate(libres)}
    ic = {c: k for k, c in enumerate(coupes)}
    p = 2 * nl + 2 * nc
    X = np.zeros((2 * n, p))
    off = np.zeros(2 * n)
    y = np.zeros(2 * n)
    for k, l in enumerate(lignes):
        (ld, ad, dd), (le, ae, de) = l["dom"], l["ext"]
        c = 2 * nl + 2 * ic[l["coupe"]]
        off[2 * k], off[2 * k + 1] = ad - de, ae - dd
        y[2 * k], y[2 * k + 1] = l["x"], l["y"]
        X[2 * k, c] = X[2 * k, c + 1] = X[2 * k + 1, c] = 1.0
        if ld in il:
            X[2 * k, il[ld]] += 1.0                # attaque du championnat à domicile
            X[2 * k + 1, nl + il[ld]] -= 1.0       # sa défense
        if le in il:
            X[2 * k + 1, il[le]] += 1.0
            X[2 * k, nl + il[le]] -= 1.0
    masque = np.zeros(p)
    masque[:2 * nl] = 1.0

    def valeur(t):
        e = off + X @ t
        return float(np.sum(np.exp(e) - y * e) + pen * np.sum(masque * t * t))

    t = np.zeros(p)
    base = math.log(max(float(y.mean()), 0.3))
    for k in range(nc):
        t[2 * nl + 2 * k] = base
    ft = valeur(t)
    for _ in range(100):
        mu = np.exp(off + X @ t)
        g = X.T @ (mu - y) + 2 * pen * masque * t
        H = (X * mu[:, None]).T @ X + np.diag(2 * pen * masque + 1e-9)
        try:
            pas = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            pas = g
        s = 1.0
        while s > 1e-8:
            q = t - s * pas
            fq = valeur(q)
            if fq <= ft - 1e-4 * s * float(g @ pas):
                break
            s *= 0.5
        ecart, t, ft = ft - fq, q, fq
        if abs(ecart) < 1e-10 or np.max(np.abs(s * pas)) < 1e-9:
            break
    mu = np.exp(off + X @ t)
    x_, y_ = y[0::2], y[1::2]
    rho = MO.estimer_rho(x_, y_, mu[0::2], mu[1::2], np.ones(n))
    compte = {d: 0 for d in set(divs)}
    for l in lignes:
        for d in {l["dom"][0], l["ext"][0]}:
            compte[d] = compte.get(d, 0) + 1
    dec = {d: {"att": round(float(t[il[d]]), 5), "def": round(float(t[nl + il[d]]), 5), "n": compte.get(d, 0)}
           for d in libres}
    dec[reference] = {"att": 0.0, "def": 0.0, "n": compte.get(reference, 0)}
    return {"reference": reference, "pen_niveau": pen, "n": n, "rho": round(float(rho), 5),
            "decalages": dict(sorted(dec.items())),
            "coupes": {c: {"c": round(float(t[2 * nl + 2 * k]), 5), "h": round(float(t[2 * nl + 2 * k + 1]), 5),
                           "n": sum(1 for l in lignes if l["coupe"] == c)} for c, k in ic.items()}}


def heriter(params: dict, herite: dict) -> dict:
    """Une coupe sans apprentissage prend les c et h d'une autre (Conference League ← Ligue Europa)."""
    for c, source in (herite or {}).items():
        if source in params["coupes"]:
            params["coupes"][c] = {"c": params["coupes"][source]["c"], "h": params["coupes"][source]["h"], "n": 0,
                                   "herite_de": source}
    return params


# ---------------------------------------------------------------- prédiction

def buts_attendus(params: dict, coupe: str, dom: tuple, ext: tuple) -> tuple[float, float]:
    """dom, ext = (championnat, attaque centrée, défense centrée) ; params = paramètres gelés de l'étude."""
    (ld, ad, dd), (le, ae, de) = dom, ext
    k = params["coupes"][coupe]
    nul = {"att": 0.0, "def": 0.0}
    Ad, Ae = params["decalages"].get(ld, nul), params["decalages"].get(le, nul)
    lam = math.exp(k["c"] + k["h"] + ad + Ad["att"] - de - Ae["def"])
    mu = math.exp(k["c"] + ae + Ae["att"] - dd - Ad["def"])
    return lam, mu


def predire(params: dict, coupe: str, dom: tuple, ext: tuple) -> dict:
    """Les probabilités d'un match de coupe (1, N, 2, plus de x buts, les deux marquent, scores les plus probables)."""
    lam, mu = buts_attendus(params, coupe, dom, ext)
    return MO.marches(MO.grille(lam, mu, params["rho"]))
