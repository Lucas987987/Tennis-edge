#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/calibration_foot.py — paquet 968 : test de calibration « compatible avec un modèle bien calibré ».

POURQUOI : l'ancien contrôle (« ECE du modèle ≤ ECE du naïf + 0,01 ») compare deux choses qui ne se comparent pas.
Le naïf annonce presque toujours le même % : son ECE est quasi nulle par construction. Un modèle PARFAITEMENT
calibré qui étale ses % a, lui, une ECE de 0,01 à 0,02 par simple bruit d'échantillonnage. La bonne question est :
« l'écart observé est-il plus grand que celui qu'aurait un modèle dont les % sont exacts ? »

TEST (écrit le 14/12/2026 AVANT tout calcul, non modifiable ensuite)

A. ECE compatible. À partir des % annoncés (p_i pour un pronostic à deux issues, le triplet de chaque match pour
   un pronostic à trois issues), on tire B = 2 000 fois les issues selon ces % mêmes (graine fixe 968) : c'est ce
   que donnerait un modèle exactement calibré sur ces mêmes matchs. Pour chaque tirage, on calcule l'ECE comme
   dans les études (10 tranches de 10 %, trois issues empilées). Refus si l'ECE observée dépasse le quantile 95 %
   des ECE simulées.
B. Pente de calibration (garde-fou). Régression logistique de l'issue sur logit(p) : issue ~ a + b · logit(p)
   (trois issues : les trois lignes de chaque match empilées). b = 1 : les % sont étalés comme il faut ; b < 1 :
   modèle trop sûr de lui ; b > 1 : modèle trop prudent. Intervalle à 95 % : b ± 1,96 × écart-type robuste
   (« sandwich », lignes d'un même match regroupées). Le garde-fou passe si l'intervalle contient 1 OU si
   0,8 ≤ b ≤ 1,25. Il ne refuse donc que si la pente s'écarte de 1 à la fois sûrement (intervalle) et nettement
   (plus de 20 % dans un sens ou dans l'autre). Si tous les % sont identiques, la pente n'existe pas : le
   garde-fou ne s'applique pas.
C. Calibration acceptée = A ET B.

Fonctions pures, numpy seul. Formats : p de forme (n,) avec o booléen, ou p de forme (n, 3) avec o = indice de
l'issue réalisée (0, 1 ou 2).
"""
from __future__ import annotations

import numpy as np

B_TIRAGES = 2000
GRAINE = 968
QUANTILE = 0.95
TRANCHES = 10
PENTE_MIN = 0.8
PENTE_MAX = 1.25
Z95 = 1.96
EPS = 1e-9
_BLOC = 4_000_000                      # nombres tirés par bloc (mémoire bornée)


def _empiler(p: np.ndarray, o: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """% et issues (0/1) à plat ; trois issues : les trois lignes de chaque match à la suite."""
    p = np.asarray(p, dtype=float)
    o = np.asarray(o)
    if p.ndim == 2:
        return p.ravel(), (np.arange(p.shape[1])[None, :] == o[:, None]).astype(float).ravel()
    return p, o.astype(float)


def ece(p: np.ndarray, o: np.ndarray, bins: int = TRANCHES) -> float:
    """Même calcul que etude_modele_foot.ece et etude_nouveaux_foot.ece."""
    ps, os_ = _empiler(p, o)
    b = np.minimum((ps * bins).astype(int), bins - 1)
    sp = np.bincount(b, weights=ps, minlength=bins)
    so = np.bincount(b, weights=os_, minlength=bins)
    return float(np.abs(sp - so).sum() / len(ps))


def ece_simulees(p: np.ndarray, tirages: int = B_TIRAGES, graine: int = GRAINE, bins: int = TRANCHES) -> np.ndarray:
    """ECE de `tirages` jeux d'issues tirés selon les % annoncés (modèle exactement calibré)."""
    p = np.asarray(p, dtype=float)
    rng = np.random.default_rng(graine)
    n = p.shape[0]
    cols = p[:, None] if p.ndim == 1 else p / p.sum(axis=1, keepdims=True)
    brut = p[:, None] if p.ndim == 1 else p
    k = cols.shape[1]
    tr = np.minimum((brut * bins).astype(int), bins - 1)                     # tranche de chaque %
    une = [(tr[:, j][:, None] == np.arange(bins)[None, :]).astype(np.float32) for j in range(k)]
    sp = sum(np.bincount(tr[:, j], weights=brut[:, j], minlength=bins) for j in range(k))
    cum = np.cumsum(cols, axis=1)
    out = np.empty(tirages)
    pas = max(1, _BLOC // max(n, 1))
    for d in range(0, tirages, pas):
        u = rng.random((min(pas, tirages - d), n))
        so = np.zeros((u.shape[0], bins))
        if p.ndim == 1:
            so += (u < cols[:, 0]).astype(np.float32) @ une[0]
        else:
            issue = (u >= cum[:, 0]).astype(np.int8) + (u >= cum[:, 1])
            for j in range(k):
                so += (issue == j).astype(np.float32) @ une[j]
        out[d:d + u.shape[0]] = np.abs(sp[None, :] - so).sum(axis=1) / (n * k)
    return out


def test_ece(p: np.ndarray, o: np.ndarray, tirages: int = B_TIRAGES, graine: int = GRAINE) -> dict:
    """A. {"ece", "seuil_q95", "p_valeur", "ok"} — ok si l'ECE observée ne dépasse pas le quantile 95 %."""
    obs = ece(p, o)
    sim = ece_simulees(p, tirages, graine)
    q = float(np.quantile(sim, QUANTILE))
    return {"ece": obs, "seuil_q95": q, "p_valeur": float(np.mean(sim >= obs)), "ok": bool(obs <= q)}


def pente(p: np.ndarray, o: np.ndarray) -> dict:
    """B. Pente de calibration b, intervalle à 95 % robuste par match, et verdict du garde-fou."""
    ps, y = _empiler(p, o)
    k = 1 if np.asarray(p).ndim == 1 else np.asarray(p).shape[1]
    q0 = np.clip(ps, EPS, 1 - EPS)
    x = np.log(q0 / (1 - q0))
    if len(x) < 3 or float(np.var(x)) < 1e-10:
        return {"pente": None, "ic95": None, "ok": True, "note": "tous les % identiques : garde-fou sans objet"}
    X = np.column_stack([np.ones_like(x), x])
    ab = np.array([0.0, 1.0])
    for _ in range(100):
        q = 1 / (1 + np.exp(-np.clip(X @ ab, -35, 35)))
        H = (X * (q * (1 - q))[:, None]).T @ X + 1e-9 * np.eye(2)
        d = np.linalg.solve(H, X.T @ (q - y))
        ab = ab - d
        if np.max(np.abs(d)) < 1e-10:
            break
    q = 1 / (1 + np.exp(-np.clip(X @ ab, -35, 35)))
    H = (X * (q * (1 - q))[:, None]).T @ X + 1e-9 * np.eye(2)
    S = (X * (q - y)[:, None]).reshape(-1, k, 2).sum(axis=1)                 # score par match
    Hi = np.linalg.inv(H)
    V = Hi @ (S.T @ S) @ Hi
    b, et = float(ab[1]), float(np.sqrt(max(V[1, 1], 0.0)))
    bas, haut = b - Z95 * et, b + Z95 * et
    return {"pente": b, "ic95": [bas, haut], "ok": bool(bas <= 1.0 <= haut or PENTE_MIN <= b <= PENTE_MAX)}


def tester(p: np.ndarray, o: np.ndarray, tirages: int = B_TIRAGES, graine: int = GRAINE) -> dict:
    """C. Le test complet : {"ece", "seuil_q95", "p_valeur", "ece_ok", "pente", "pente_ic95", "pente_ok", "ok"}."""
    a, b = test_ece(p, o, tirages, graine), pente(p, o)
    return {"ece": a["ece"], "seuil_q95": a["seuil_q95"], "p_valeur": a["p_valeur"], "ece_ok": a["ok"],
            "pente": b["pente"], "pente_ic95": b["ic95"], "pente_ok": b["ok"], "ok": bool(a["ok"] and b["ok"])}


def arrondi(t: dict) -> dict:
    """Le résultat de tester(), arrondi pour un JSON."""
    return {"ece": round(t["ece"], 4), "seuil_q95": round(t["seuil_q95"], 4), "p_valeur": round(t["p_valeur"], 4),
            "ece_ok": t["ece_ok"], "pente": None if t["pente"] is None else round(t["pente"], 3),
            "pente_ic95": None if t["pente_ic95"] is None else [round(v, 3) for v in t["pente_ic95"]],
            "pente_ok": t["pente_ok"], "ok": t["ok"]}


def depuis_lignes(lignes: list[dict], cle: str, naif: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """(p, o) à partir des lignes de etude_modele_foot.rejouer ; cle = "1n2", "btts" ou "plusX"."""
    src = [l["nv"] if naif else l["p"] for l in lignes]
    if cle == "1n2":
        ordre = {"1": 0, "N": 1, "2": 2}
        return (np.array([[s["1"], s["N"], s["2"]] for s in src], dtype=float).reshape(-1, 3),
                np.array([ordre[l["r"]] for l in lignes], dtype=int))
    if cle == "btts":
        return np.array([s["btts"] for s in src], dtype=float), np.array([bool(l["btts"]) for l in lignes])
    sl = float(cle[4:])
    return (np.array([(s[sl] if naif else s["plus"][sl]) for s in src], dtype=float),
            np.array([l["tot"] > sl for l in lignes]))


def tester_lignes(lignes: list[dict], cle: str, tirages: int = B_TIRAGES, graine: int = GRAINE) -> dict:
    return tester(*depuis_lignes(lignes, cle), tirages=tirages, graine=graine)
