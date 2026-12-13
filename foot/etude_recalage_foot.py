#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_recalage_foot.py — paquet 946 : recaler les % de l'algo foot, championnat par championnat.

POURQUOI : l'étude 945 (foot/etude_modele_foot.json) montre un modèle qui bat très largement le naïf en 1N2,
mais trop prudent dans plusieurs championnats : les favoris gagnent plus souvent que le % annoncé, les petits %
se réalisent moins. En Ligue 1, Serie A et Liga, le 1N2 échoue ainsi au contrôle de calibration de la règle 945.

RÈGLE (écrite le 13/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite)

1. Modèle de départ : celui retenu par l'étude 945 dans chaque championnat (B ou C), avec ses réglages gelés.
2. Recalage appris UNIQUEMENT sur le rejeu des saisons d'apprentissage 2011-12 → 2021-22 :
   - 1N2 : un exposant α unique (p_k ∝ p_k^α, puis renormalisation), α > 1 étire les %, α < 1 les resserre ;
   - plus de 1,5 / 2,5 / 3,5 buts et les deux marquent : logit(p') = a + b · logit(p), (a, b) par marché.
   Ajustés par maximum de vraisemblance (log loss) sur l'apprentissage, puis gelés.
3. Jugement UNIQUE sur 2022-23 → 2025-26 (moitiés 2022-24 et 2024-26), marché par marché :
   le recalage est RETENU pour un marché si sa log loss gagne ≥ 0,001 sur le modèle brut, sur ≥ 1 000 matchs,
   avec un gain > 0 dans chaque moitié, et une ECE pas pire que celle du brut de plus de 0,005.
4. Publication (inchangée, règle 4 de l'étude 945) appliquée à la version finale de chaque marché (recalée si
   retenue, brute sinon) : gain ≥ 0,001 sur le naïf sur ≥ 1 000 matchs, > 0 dans chaque moitié, ECE ≤ ECE du
   naïf + 0,01.
5. Chaque championnat est jugé indépendamment. En production : α et (a, b) gelés, règle de retrait habituelle.

Sortie : foot/etude_recalage_foot.json (aucun nom d'équipe, aucune cote).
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
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

BINAIRES = ("plus1.5", "plus2.5", "plus3.5", "btts")
EPS = 1e-9


def _proba_bin(p: dict, cle: str) -> float:
    return p["btts"] if cle == "btts" else p["plus"][float(cle[4:])]


def _issue_bin(l: dict, cle: str) -> bool:
    return l["btts"] if cle == "btts" else l["tot"] > float(cle[4:])


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def etirer_1n2(p: dict, alpha: float) -> dict:
    v = {k: max(p[k], EPS) ** alpha for k in ("1", "N", "2")}
    s = sum(v.values())
    return {k: v[k] / s for k in v}


def apprendre(lignes: list[dict]) -> dict:
    def ll_alpha(a):
        return -sum(math.log(etirer_1n2(l["p"], a)[l["r"]]) for l in lignes) / len(lignes)

    alpha = MO.section_doree(ll_alpha, 0.5, 2.5)
    coefs = {}
    for c in BINAIRES:
        x = logit(np.array([_proba_bin(l["p"], c) for l in lignes]))
        y = np.array([1.0 if _issue_bin(l, c) else 0.0 for l in lignes])

        coefs[c] = logistique(x, y)
    return {"alpha": alpha, "binaires": coefs}


def logistique(x: np.ndarray, y: np.ndarray) -> list[float]:
    """(a, b) de logit(p') = a + b·x par maximum de vraisemblance (Newton, numpy seul — paquet 948)."""
    ab = np.array([0.0, 1.0])
    X = np.column_stack([np.ones_like(x), x])
    for _ in range(50):
        q = 1 / (1 + np.exp(-(X @ ab)))
        g = X.T @ (q - y)
        H = (X * (q * (1 - q))[:, None]).T @ X + 1e-9 * np.eye(2)
        pas = np.linalg.solve(H, g)
        ab = ab - pas
        if np.max(np.abs(pas)) < 1e-10:
            break
    return [float(ab[0]), float(ab[1])]


def recaler(l: dict, rc: dict, marches_ok: set) -> dict:
    """Copie de la ligne avec les % recalés pour les marchés retenus."""
    p = dict(l["p"])
    p["plus"] = dict(l["p"]["plus"])
    if "1n2" in marches_ok:
        p.update(etirer_1n2(l["p"], rc["alpha"]))
    for c in BINAIRES:
        if c in marches_ok:
            a, b = rc["binaires"][c]
            q = float(1 / (1 + math.exp(-(a + b * float(logit(np.array([_proba_bin(l["p"], c)]))[0])))))
            if c == "btts":
                p["btts"] = q
            else:
                p["plus"][float(c[4:])] = q
    return {**l, "p": p}


def main(argv: list[str]) -> int:
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        e945 = json.load(f)
    divs = [a for a in argv if a in CO.DIVS] or list(CO.DIVS)
    doc = {"paquet": 946, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(), "championnats": {}}
    for div in divs:
        info = e945["championnats"][div]
        reg = info["reglages"]
        w = reg["w_C"] if info["modele_retenu"] == "C" else 0.0
        ch = MO.Championnat(CO.charger(div))
        app = E5.rejouer(ch, E5.APPRENTISSAGE, reg["xi"], reg["pen"], reg["delta"], w)
        rc = apprendre(app)
        jug = E5.rejouer(ch, E5.JUGEMENT, reg["xi"], reg["pen"], reg["delta"], w)
        moities = [np.array([i for i, l in enumerate(jug) if l["s"] in m]) for m in E5.MOITIES]
        tout = set(E5.MARCHES)
        rec = [recaler(l, rc, tout) for l in jug]
        retenus, detail = set(), {}
        for c in E5.MARCHES:
            brut, _ = E5.pertes(jug, c)
            recl, _ = E5.pertes(rec, c)
            g = brut - recl
            d = {"n": len(g), "gain": round(float(g.mean()), 5),
                 "gain_moities": [round(float(g[i].mean()), 5) for i in moities],
                 "ece_brut": round(E5.ece(jug, c), 4), "ece_recale": round(E5.ece(rec, c), 4)}
            d["retenu"] = bool(d["n"] >= 1000 and d["gain"] >= 0.001 and all(x > 0 for x in d["gain_moities"])
                               and d["ece_recale"] <= d["ece_brut"] + 0.005)
            if d["retenu"]:
                retenus.add(c)
            detail[c] = d
        final = [recaler(l, rc, retenus) for l in jug]
        pub = {}
        for c in E5.MARCHES:
            lm, ln = E5.pertes(final, c)
            r = E5.comparer(lm, ln, moities)
            r["ece_modele"] = round(E5.ece(final, c), 4)
            r["ece_naif"] = round(E5.ece(final, c, naif=True), 4)
            r["publiable"] = bool(r["n"] >= 1000 and r["gain"] >= 0.001 and all(x > 0 for x in r["gain_moities"])
                                  and r["ece_modele"] <= r["ece_naif"] + 0.01)
            pub[c] = r
        tranches = {}
        for l in final:
            for o in ("1", "N", "2"):
                t = min(int(l["p"][o] * 10), 9)
                v = tranches.setdefault(t, [0, 0.0, 0])
                v[0] += 1
                v[1] += l["p"][o]
                v[2] += 1 if l["r"] == o else 0
        calib = [{"tranche": f"{10 * t}-{10 * t + 10} %", "n": v[0], "annonce": round(100 * v[1] / v[0], 1),
                  "realise": round(100 * v[2] / v[0], 1)} for t, v in sorted(tranches.items()) if v[0] >= 30]
        doc["championnats"][div] = {
            "nom": CO.DIVS[div], "modele_945": info["modele_retenu"],
            "recalage": {"alpha": round(rc["alpha"], 4),
                         "binaires": {c: [round(x, 4) for x in v] for c, v in rc["binaires"].items()}},
            "recalage_retenu": sorted(retenus), "jugement_recalage": detail, "publication": pub,
            "publiables": [c for c in E5.MARCHES if pub[c]["publiable"]], "calibration_1n2": calib}
        print(div, "α=%.3f" % rc["alpha"], "recalés :", sorted(retenus), "→ publiables :",
              doc["championnats"][div]["publiables"], flush=True)
    with open(os.path.join(ICI, "etude_recalage_foot.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
