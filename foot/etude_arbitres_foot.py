#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_arbitres_foot.py — paquet 1232 (31/12/2026, Lucas : « oui »). LES ARBITRES, Premier League et Championship
(seuls championnats où l'arbitre est connu, collecte 1207, historique depuis 2010-11). Certains arbitres ont-ils des matchs
plus ouverts, ou un avantage du terrain plus marqué, que ce que l'algo annonce ? Étude sportive seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Premier League et Championship, chacun jugé seul, chaque piste seule (jamais combinées). Tenant : les % publiés (rejeu de
production foot/chaine_foot.py). Passé d'un arbitre avant un match : ses matchs du même championnat joués AVANT ce jour
(toutes saisons de la base), avec les λ, μ publiés et le score réel.
  B. Buts : λ et μ multipliés par (O + k) / (A + k), O = buts réels, A = buts attendus (λ + μ) de ses matchs passés.
  D. Domicile : λ × exp(h), μ × exp(−h), h = (Σ (buts domicile − λ) − Σ (buts extérieur − μ)) / (2 (n + k)), n = nombre
     de ses matchs passés.
k dans {5, 10, 20, 40, 80, 160, 320} (en buts pour B, en matchs pour D), appris sur 2011-12 → 2021-22 (rejeu de
production), critère : somme des log loss moyennes des pronostics PUBLIÉS. JUGEMENT 1 (2022-23 → 2025-26, en deux
moitiés), matchs dont l'arbitre est connu : gain de ce critère ≥ 0,001 sur ≥ 1 000 matchs, > 0 dans chaque moitié, ECE 1N2
pas pire de plus de 0,005. Deux pistes retenues dans un championnat : la meilleure au jugement 1 seulement. Retenu :
appliqué aux matchs dont l'arbitre est connu AVANT le match (sinon rien) ; JUGEMENT 2 sur les matchs du 31/12/2026 au
31/05/2027, à partir du 01/06/2027 : gain du critère > 0, sinon retiré.
Sortie : foot/etude_arbitres_foot.json.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import chaine_foot as CF  # noqa: E402
import collecte_foot as CO  # noqa: E402
import etude_buts_foot as BU  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1232
SORTIE = os.path.join(ICI, "etude_arbitres_foot.json")
DIVS = ("E0", "E1")
GRILLE = [5, 10, 20, 40, 80, 160, 320]
FICHIER_ARBITRES = os.path.join(ICI, "brut", "arbitres.json.gz")


def arbitres(div: str) -> dict:
    """{'AAAA-MM-JJ|domicile|extérieur': arbitre} du championnat."""
    try:
        A = json.load(gzip.open(FICHIER_ARBITRES, "rt", encoding="utf-8"))["divs"].get(div) or {}
    except (OSError, ValueError, KeyError):
        return {}
    out = {}
    for d in A.values():
        out.update(d)
    return out


def poser_passe(L: list, ch: MO.Championnat, ARB: dict) -> None:
    """Pose sur chaque ligne son arbitre et le passé de celui-ci avant le jour du match (O, A, n, rd, re)."""
    L.sort(key=lambda l: ch.j[l["k"]])
    passe: dict = {}
    i = 0
    while i < len(L):
        j0 = ch.j[L[i]["k"]]
        grp = [l for l in L[i:] if ch.j[l["k"]] == j0]
        for l in grp:
            a = ARB.get(f"{dt.date.fromordinal(int(j0)).isoformat()}|{l['dom']}|{l['ext']}")
            l["arbitre"] = a
            l["passe"] = tuple(passe.get(a, (0.0, 0.0, 0, 0.0, 0.0))) if a else None
        for l in grp:
            a = l["arbitre"]
            if a:
                O, A_, n, rd, re_ = passe.get(a, (0.0, 0.0, 0, 0.0, 0.0))
                passe[a] = (O + l["tot"], A_ + l["lam_t"] + l["mu_t"], n + 1, rd + l["bd"] - l["lam_t"], re_ + l["be"] - l["mu_t"])
        i += len(grp)


def facteurs(piste: str, k, passe) -> tuple[float, float]:
    if k is None or not passe:
        return 1.0, 1.0
    O, A, n, rd, re_ = passe
    if piste == "B":
        f = (O + k) / (A + k)
        return f, f
    h = (rd - re_) / (2 * (n + k))
    h = max(-0.5, min(0.5, h))
    return math.exp(h), math.exp(-h)


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "arbitres_1232"}


def lignes(div, ch, saisons, reg, ARB):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["lam_t"], l["mu_t"] = l["lam"], l["mu"]
        l["bd"], l["be"] = float(ch.bd[l["k"]]), float(ch.be[l["k"]])
    poser_passe(L, ch, ARB)
    return L


def probas(l, piste, k, reg):
    fl, fm = facteurs(piste, k, l.get("passe"))
    if (fl, fm) == (1.0, 1.0):
        return l["p"]
    return CF.recaler(MO.marches(MO.grille(l["lam_t"] * fl, l["mu_t"] * fm, l["rho"])), reg, l["s"])


def juger(L, piste, k, reg, pub):
    L = [l for l in L if l.get("arbitre")]
    P1 = [probas(l, piste, k, reg) for l in L]
    g = np.array([BU.perte(l["p"], l, pub) - BU.perte(p, l, pub) for p, l in zip(P1, L)])
    mo = [np.array([i for i, l in enumerate(L) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "k": k, "gain": round(float(g.mean()), 5) if len(g) else 0.0,
         "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
         "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4) if L else 0.0,
         "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4) if L else 0.0}
    d["retenue"] = bool(d["n"] >= BU.N_MIN and d["gain"] >= BU.GAIN_MIN and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin=None) -> dict:
    chemin = chemin or SORTIE
    try:
        X = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ret = {d: dict(v) for d, v in (X.get("retenus") or {}).items()}
    try:
        S = json.load(open(chemin.replace(".json", "_suite.json"), encoding="utf-8"))
        if S.get("juge"):
            ret = {d: v for d, v in ret.items() if any(f"{d}_{p}" in (S.get("retenus") or []) for p in v)}
    except (OSError, ValueError):
        pass
    return ret


def etude(journal=print) -> dict:
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {}, "retenus": {}}
    for div in DIVS:
        ARB = arbitres(div)
        reg = tenant(div)
        pub = list(reg["publiables"])
        ch = MO.Championnat(CO.charger(div))
        tout = lignes(div, ch, E5.APPRENTISSAGE + E5.JUGEMENT, reg, ARB)
        A = [l for l in tout if l["s"] in E5.APPRENTISSAGE and l.get("arbitre")]
        J = [l for l in tout if l["s"] in E5.JUGEMENT]
        out = {"matchs_avec_arbitre": {"apprentissage": len(A), "jugement": sum(1 for l in J if l.get("arbitre"))}}
        for piste in ("B", "D"):
            crit = {k: float(np.mean([BU.perte(probas(l, piste, k, reg), l, pub) for l in A])) for k in GRILLE}
            k = min(GRILLE, key=lambda v: (round(crit[v], 9), -v))
            v = juger(J, piste, k, reg, pub)
            out[piste] = v
            if v["retenue"]:
                res["retenus"].setdefault(div, {})[piste] = k
            journal(f"1232 {div} {piste} : k {k} · gain {v['gain']} · {'retenue' if v['retenue'] else 'non'}")
        res["championnats"][div] = out
    for div, v in list(res["retenus"].items()):
        if len(v) > 1:
            best = max(v, key=lambda p: res["championnats"][div][p]["gain"])
            res["retenus"][div] = {best: v[best]}
    return res


def main(argv) -> int:
    r = etude()
    json.dump(r, open(SORTIE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
