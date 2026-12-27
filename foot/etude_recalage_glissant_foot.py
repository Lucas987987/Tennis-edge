#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_recalage_glissant_foot.py — paquet 1133 (27/12/2026, Lucas : « Oui, lance les trois ») : corriger la prudence de l'algo foot sur
les favoris (analyse 1132 : 55-75 % annoncés, 3 à 5 points de plus réalisés). Aucune cote.

POURQUOI : le recalage de l'étude 946 est appris une fois pour toutes sur 2011-22. Celui-ci se réapprend chaque saison.

RÈGLE
  Tenant : le % 1N2 publié aujourd'hui (946 gelé là où il est retenu, brut ailleurs).
  Candidats, appris sur le rejeu BRUT des 5 saisons terminées avant la saison jugée (jamais dedans) :
    A. p_k ∝ p_k^α, α par championnat ;
    B. p_k ∝ p_k^α × e^(b_k), b_1 = 0 ; α, b_N, b_2 communs aux 7 championnats.
  Jugement 2022-23 → 2025-26 (moitiés 2022-24 et 2024-26) ; la saison en cours 2026-27, jamais regardée avant, en CONFIRMATION.
  1. Écrit AVANT le calcul : les 7 championnats ENSEMBLE, ≥ 1 000 matchs, gain de log loss ≥ 0,001, gain > 0 dans chaque moitié.
  2. Ajouté APRÈS avoir vu les résultats (ce tri n'était donc pas annoncé d'avance) : B passe le point 1, mais son gain change de signe
     selon le championnat ; comme chaque championnat se juge à part, B n'est branché que là où les mêmes seuils passent aussi pour lui
     seul ET où la saison en cours va dans le même sens. Seuils passés mais saison en cours contraire : « à l'essai », rien ne change.
     Ce tri a pu retenir un championnat en partie par chance : à revoir en fin de saison.
  La période 2022-26 avait déjà été regardée (étude 946, analyse 1132) : la confirmation compte donc plus que le jugement.
En production (foot/chaine_foot.py) : les coefficients de la saison du match, gelés pour la saison ; saison sans coefficients : les
derniers connus. Le rejeu public utilise les coefficients de chaque saison (appris avant elle) : production et bilan restent identiques.

Usage (à la main) : python foot/etude_recalage_glissant_foot.py → foot/etude_recalage_glissant_foot.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
SORTIE = os.path.join(ICI, "etude_recalage_glissant_foot.json")
FENETRE = 5
JUGEMENT, CONFIRMATION = ("2223", "2324", "2425", "2526"), ("2627",)


def appliquer(p: dict, t) -> dict:
    """{1, N, 2} étirés et décalés ; t = (α, b_N, b_2)."""
    a, bn, b2 = (float(x) for x in t)
    s = sum(p[k] for k in "1N2")
    z = {k: a * np.log(max(p[k] / s, 1e-9)) + b for k, b in (("1", 0.0), ("N", bn), ("2", b2))}
    m = max(z.values())
    e = {k: float(np.exp(v - m)) for k, v in z.items()}
    t_ = sum(e.values())
    return {k: v / t_ for k, v in e.items()}


def _app(P, t):
    Z = t[0] * np.log(P) + np.array([0.0, t[1], t[2]])
    E = np.exp(Z - Z.max(1, keepdims=True))
    return E / E.sum(1, keepdims=True)


def _ll(P, y):
    return -np.log(P[np.arange(len(y)), y])


def apprendre(P, y, decalages: bool):
    """[α, b_N, b_2] qui minimisent la log loss (convexe) : Newton, numpy seul. Sans décalages : b_N = b_2 = 0."""
    X = np.stack([np.log(P), np.tile([0.0, 1.0, 0.0], (len(P), 1)), np.tile([0.0, 0.0, 1.0], (len(P), 1))], axis=2)[:, :, :3 if decalages else 1]
    t = np.array([1.0, 0.0, 0.0])[:X.shape[2]]
    for _ in range(50):
        Q = _app(P, (*t, 0.0, 0.0)[:3])
        m = np.einsum("nk,nkj->nj", Q, X)
        g = (m - X[np.arange(len(y)), y]).mean(0)
        H = (np.einsum("nk,nki,nkj->ij", Q, X, X) - m.T @ m) / len(y)
        pas = np.linalg.solve(H, g)
        t = t - pas
        if np.abs(pas).max() < 1e-10:
            break
    return [round(float(v), 4) for v in (*t, 0.0, 0.0)[:3]]


def main() -> int:
    import chaine_foot as CF
    import collecte_foot as CO
    import modele_foot as MO
    S = [f"{a:02d}{a + 1:02d}" for a in range(int(JUGEMENT[0][:2]) - FENETRE - 1, int(CONFIRMATION[0][:2]) + 1)]
    R = CF.reglages()
    M = lambda L, f: np.clip(np.array([[f(l)[k] for k in "1N2"] for l in L]), 1e-9, 1)   # noqa: E731
    norme = lambda P: P / P.sum(1, keepdims=True)   # noqa: E731
    D = {}
    for d in CO.DIVS:
        L = CF.rejouer(d, MO.Championnat(CO.charger(d)), S, R[d])
        tenant = {k: v for k, v in R[d].items() if k != "glissant"}            # 946 seul, même une fois ce paquet branché
        D[d] = (np.array([l["s"] for l in L]), np.array(["1N2".index(l["r"]) for l in L]), norme(M(L, lambda l: l["p"])),
                norme(M(L, lambda l: CF.recaler(l["p"], tenant))))
    coefs, G = {}, {"A": {}, "B": {}}
    for s in JUGEMENT + CONFIRMATION:
        avant = S[S.index(s) - FENETRE:S.index(s)]
        app = {d: np.isin(D[d][0], avant) for d in D}
        coefs[s] = apprendre(np.concatenate([D[d][2][app[d]] for d in D]), np.concatenate([D[d][1][app[d]] for d in D]), True)
        for d in D:
            j = D[d][0] == s
            y, P, T = D[d][1][j], D[d][2][j], D[d][3][j]
            ta = apprendre(D[d][2][app[d]], D[d][1][app[d]], False)
            G["A"][(d, s)] = _ll(T, y) - _ll(_app(P, ta), y)
            G["B"][(d, s)] = _ll(T, y) - _ll(_app(P, coefs[s]), y)
    moy = lambda c, d, ss: round(float(np.concatenate([G[c][(x, s)] for x in d for s in ss]).mean()), 5)   # noqa: E731
    out = {"paquet": 1133, "regle": __doc__.split("RÈGLE", 1)[1].split("Usage")[0].strip(), "date": "2026-12-27", "candidat": "B",
           "coefs": coefs, "ensemble": {}, "championnats": {}}
    for c in "AB":
        out["ensemble"][c] = {"n": sum(len(G[c][(d, s)]) for d in D for s in JUGEMENT), "gain": moy(c, D, JUGEMENT),
                              "gain_moities": [moy(c, D, JUGEMENT[:2]), moy(c, D, JUGEMENT[2:])], "saison_en_cours": moy(c, D, CONFIRMATION)}
    for d in D:
        n, g, m, q = sum(len(G["B"][(d, s)]) for s in JUGEMENT), moy("B", [d], JUGEMENT), [moy("B", [d], JUGEMENT[:2]), moy("B", [d], JUGEMENT[2:])], moy("B", [d], CONFIRMATION)
        regle = n >= 1000 and g >= 0.001 and min(m) > 0
        out["championnats"][d] = {"n": n, "gain": g, "gain_moities": m, "saison_en_cours": q, "n_saison_en_cours": len(G["B"][(d, CONFIRMATION[0])]),
                                  "statut": "retenu" if regle and q > 0 else "a_l_essai" if regle else "refuse"}
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("coefs", "ensemble", "championnats")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
