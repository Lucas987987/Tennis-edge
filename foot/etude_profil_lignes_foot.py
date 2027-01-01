#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_profil_lignes_foot.py — paquet 1262 (01/01/2027, Lucas : « voir les différents % que l'algo estime »,
« fais le 1 »). LE PROFIL DU MATCH : les lignes de buts de l'algo lues ENSEMBLE, pas une par une. Étude sportive seulement
(aucune cote, rien du marché).

LA QUESTION. Plus de 1,5 / 2,5 / 3,5 buts et « les deux équipes marquent » viennent des mêmes buts attendus (λ, μ) :
elles bougent ensemble par construction. Mais leur FORME peut différer d'un match à l'autre : beaucoup de buts attendus
d'un seul côté (les deux marquent plutôt bas) ou des deux côtés (les deux marquent haut). Quand « les deux marquent »
est haut pour un total donné — ou bas —, le résultat réel s'écarte-t-il de ce que chaque ligne annonce ?

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Chaque championnat jugé seul, chaque ligne seule (plus1.5, plus2.5, plus3.5, btts ; jamais combinées pour décider).
Données : le rejeu de production (foot/chaine_foot.rejouer_recale : ce que publiait la production chaque semaine).
Forme du profil : δ = logit(p_btts) − logit(p_plus2.5), centré sur sa moyenne d'apprentissage du championnat.
  TENANT  : logit(p') = a + b · logit(p_ligne)                 (le % publié, recalé sur l'apprentissage) ;
  PROFIL  : logit(p') = a + b · logit(p_ligne) + c · δ          (le même, plus la forme du profil).
Tous deux appris par maximum de vraisemblance (ridge 1e-3) sur 2011-12 → 2021-22, jugés UNE fois sur 2022-23 →
2025-26 : gain = log loss moyenne du TENANT − log loss moyenne du PROFIL (le profil n'est crédité que de ce qu'il ajoute
au % recalé). RETENU (championnat × ligne) si : au moins 1 000 matchs jugés ; gain ≥ 0,001 ; gain > 0 dans chaque
moitié (2022-23 + 2023-24, 2024-25 + 2025-26) ; gain > 2 erreurs types (par match). Publié aussi (ne décide rien) : le
gain du seul recalage a + b · logit(p) face au % publié, et c.
Un (championnat × ligne) retenu serait proposé à Lucas en fantôme, avec un jugement sur les matchs à venir (règle
écrite avant) ; rien n'entre dans l'algo par ce paquet.

LE « DÉJÀ VU » DU PROFIL (descriptif, publié sur le site, ne change aucun %) : sur les saisons jugées, les matchs rangés
par tranche de 10 points du % « plus de 2,5 buts » et du % « les deux marquent » annoncés ; pour chaque case : nombre de
matchs, % annoncé moyen et % réel de plus de 1,5 / 2,5 / 3,5 buts et des deux qui marquent. Une case n'est montrée
qu'avec 30 matchs au moins, dans le championnat ; sinon, tous championnats ensemble (dit comme tel).
Sortie : foot/etude_profil_lignes_foot.json (l'étude) et foot/profil_lignes_foot.json (le déjà vu, lu par le site).
Aucun nom d'équipe, aucune cote.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import chaine_foot as CF  # noqa: E402
import etude_modele_foot as E5  # noqa: E402

PAQUET = 1262
SORTIE = os.path.join(ICI, "etude_profil_lignes_foot.json")
SORTIE_SITE = os.path.join(ICI, "profil_lignes_foot.json")
LIGNES = ("plus1.5", "plus2.5", "plus3.5", "btts")
N_MIN, GAIN_MIN, ERREURS_TYPES, RIDGE = 1000, 0.001, 2.0, 1e-3
N_CASE = 30
EPS = 1e-6


def lg(p: float) -> float:
    p = min(max(float(p), EPS), 1 - EPS)
    return math.log(p / (1 - p))


def proba(l: dict, ligne: str) -> float | None:
    p = l["p"]
    if ligne == "btts":
        return p.get("btts")
    s = float(ligne[4:])
    return (p.get("plus") or {}).get(s)


def issue(l: dict, ligne: str) -> int:
    return int(bool(l["btts"])) if ligne == "btts" else int(l["tot"] > float(ligne[4:]))


def ajuster(X: np.ndarray, y: np.ndarray, it: int = 50) -> np.ndarray:
    """Régression logistique (Newton, ridge léger hors constante)."""
    w = np.zeros(X.shape[1])
    w[1] = 1.0 if X.shape[1] > 1 else 0.0
    R = RIDGE * np.eye(X.shape[1])
    R[0, 0] = 0.0
    for _ in range(it):
        z = np.clip(X @ w, -30, 30)
        q = 1 / (1 + np.exp(-z))
        g = X.T @ (q - y) + R @ w
        H = (X * (q * (1 - q))[:, None]).T @ X + R
        pas = np.linalg.solve(H, g)
        w -= pas
        if np.max(np.abs(pas)) < 1e-9:
            break
    return w


def pertes(z: np.ndarray, y: np.ndarray) -> np.ndarray:
    z = np.clip(z, -30, 30)
    return np.logaddexp(0, -(2 * y - 1) * z)


def tableau(L: list[dict], ligne: str, centre: float | None = None):
    """(X tenant, X profil, y, saisons, centre de δ) pour une ligne."""
    R = [l for l in L if proba(l, ligne) is not None and proba(l, "btts") is not None and proba(l, "plus2.5") is not None]
    zl = np.array([lg(proba(l, ligne)) for l in R])
    d = np.array([lg(proba(l, "btts")) - lg(proba(l, "plus2.5")) for l in R])
    c = float(d.mean()) if centre is None and len(d) else (centre or 0.0)
    un = np.ones(len(R))
    return (np.column_stack([un, zl]), np.column_stack([un, zl, d - c]), np.array([issue(l, ligne) for l in R], float),
            [l["s"] for l in R], c, zl)


def juger_ligne(A: list[dict], J: list[dict], ligne: str) -> dict:
    XtA, XpA, yA, _, c, _ = tableau(A, ligne)
    XtJ, XpJ, yJ, sJ, _, zJ = tableau(J, ligne, c)
    if len(yA) < 200 or len(yJ) < 50:
        return {"n": int(len(yJ)), "note": "trop peu de matchs", "retenue": False}
    wt, wp = ajuster(XtA, yA), ajuster(XpA, yA)
    lt, lp, l0 = pertes(XtJ @ wt, yJ), pertes(XpJ @ wp, yJ), pertes(zJ, yJ)
    g = lt - lp
    mo = [np.array([s in m for s in sJ]) for m in E5.MOITIES]
    et = float(g.std(ddof=1) / math.sqrt(len(g))) if len(g) > 1 else float("inf")
    d = {"n": int(len(g)), "gain": round(float(g.mean()), 5), "erreur_type": round(et, 5),
         "gain_moities": [round(float(g[k].mean()), 5) if k.any() else 0.0 for k in mo],
         "c_profil": round(float(wp[2]), 4), "recalage_seul_face_au_publie": round(float((l0 - lt).mean()), 5),
         "a_b_tenant": [round(float(wt[0]), 4), round(float(wt[1]), 4)], "centre_delta": round(c, 4),
         "profil_abc": [round(float(v), 6) for v in wp]}          # 1263 : les coefficients du fantôme (appris, figés ici)
    d["retenue"] = bool(d["n"] >= N_MIN and d["gain"] >= GAIN_MIN and all(v > 0 for v in d["gain_moities"])
                        and d["gain"] > ERREURS_TYPES * et)
    return d


def tranche(p: float) -> int:
    return min(9, max(0, int(p * 10)))


def deja_vu(L: list[dict]) -> dict:
    """{'t25,tbtts': [n, [annoncé moyen ×4], [réel ×4]]} (en %, une décimale), pour les lignes LIGNES."""
    C: dict[str, list] = {}
    for l in L:
        p25, pb = proba(l, "plus2.5"), proba(l, "btts")
        if p25 is None or pb is None or any(proba(l, x) is None for x in LIGNES):
            continue
        k = f"{tranche(p25)},{tranche(pb)}"
        c = C.setdefault(k, [0, [0.0] * 4, [0] * 4])
        c[0] += 1
        for i, x in enumerate(LIGNES):
            c[1][i] += proba(l, x)
            c[2][i] += issue(l, x)
    return {k: [n, [round(100 * a / n, 1) for a in an], [round(100 * r / n, 1) for r in re]] for k, (n, an, re) in C.items()}


def etude(divs=None, journal=print) -> tuple[dict, dict]:
    divs = list(divs or CF.reglages().keys())
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {}, "retenus": {}}
    site = {"paquet": PAQUET, "genere_le": res["genere_le"], "n_case": N_CASE, "lignes": list(LIGNES),
            "saisons": [E5.JUGEMENT[0], E5.JUGEMENT[-1]], "championnats": {}, "tous": {}}
    tous_J: list[dict] = []
    for div in divs:
        try:
            L = CF.rejouer_recale(div, E5.APPRENTISSAGE + E5.JUGEMENT)
        except Exception as e:                           # un championnat sans données n'arrête pas l'étude
            res["championnats"][div] = {"note": f"rejeu impossible ({type(e).__name__})"}
            journal(f"1262 {div} : rejeu impossible")
            continue
        A = [l for l in L if l["s"] in E5.APPRENTISSAGE]
        J = [l for l in L if l["s"] in E5.JUGEMENT]
        tous_J += J
        out = {"matchs": {"apprentissage": len(A), "jugement": len(J)}}
        for x in LIGNES:
            v = juger_ligne(A, J, x)
            out[x] = v
            if v.get("retenue"):
                res["retenus"].setdefault(div, []).append(x)
            journal(f"1262 {div} {x} : n {v.get('n')} · gain {v.get('gain')} ± {v.get('erreur_type')} · moitiés {v.get('gain_moities')} · "
                    f"c {v.get('c_profil')} · {'RETENUE' if v.get('retenue') else 'non'}")
        res["championnats"][div] = out
        site["championnats"][div] = deja_vu(J)
    site["tous"] = deja_vu(tous_J)
    res["verdict"] = ("RETENU : " + " ; ".join(f"{d} {', '.join(v)}" for d, v in res["retenus"].items())
                      + " — proposé à Lucas en fantôme") if res["retenus"] else "NON RETENU : le profil n'ajoute rien au % de chaque ligne"
    journal("Verdict : " + res["verdict"])
    return res, site


def main(argv) -> int:
    res, site = etude()
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    with open(SORTIE_SITE, "w", encoding="utf-8") as f:
        json.dump(site, f, ensure_ascii=False, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
