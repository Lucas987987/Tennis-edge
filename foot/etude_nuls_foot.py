#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_nuls_foot.py — paquet 1215 (30/12/2026, Lucas : « il faut le prendre en compte »). Le MATCH NUL, championnat
par championnat. L'audit 1213 a relevé les nuls de Serie A annoncés 3,6 points trop bas (1 520 matchs, z 3,3) ; le 1N2 de
Serie A est publié. Étude sportive seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py, recalage compris).
Candidat : le % de nul passe de p_N à p_N' = 1 / (1 + exp(−(logit p_N + β))) ; domicile et extérieur gardent leur rapport et
se partagent 1 − p_N'. β appris sur les saisons 2011-12 → 2021-22 (rejeu de production), grille −0,30 → +0,30 (pas de
0,02), critère : log loss 1N2 moyenne.
JUGEMENT 1 (saisons 2022-23 → 2025-26, en deux moitiés), règle 4 de l'étude 956 telle quelle : gain de log loss
(1N2 + plus/moins 2,5 + les deux marquent, seul le 1N2 bouge) ≥ 0,001 sur ≥ 1 000 matchs, > 0 dans chaque moitié, ECE 1N2
pas pire de plus de 0,005. Retenu : β appliqué au 1N2 publié après le recalage (même chaîne pour le site et le bilan).
JUGEMENT 2 : matchs du 30/12/2026 au 31/03/2027 du championnat, à partir du 01/04/2027 : gain de log loss 1N2 > 0, sinon
retiré.
Sortie : foot/etude_nuls_foot.json.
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
import collecte_foot as CO  # noqa: E402
import etude_ameliorations_foot as AM  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1215
SORTIE = os.path.join(ICI, "etude_nuls_foot.json")
GRILLE = [round(-0.30 + 0.02 * i, 2) for i in range(31)]
DU, AU, LANCER_LE = dt.date(2026, 12, 30), dt.date(2027, 3, 31), dt.date(2027, 4, 1)


def decaler(p1: float, pn: float, p2: float, beta: float) -> tuple[float, float, float]:
    """Le 1N2 avec le nul décalé de β sur l'échelle logit ; domicile / extérieur gardent leur rapport."""
    if not beta:
        return p1, pn, p2
    pn_ = min(max(pn, 1e-9), 1 - 1e-9)
    q = 1 / (1 + math.exp(-(math.log(pn_ / (1 - pn_)) + beta)))
    r = (1 - q) / max(p1 + p2, 1e-12)
    return p1 * r, q, p2 * r


def appliquer(p: dict, beta: float) -> dict:
    """Un dictionnaire de marchés (recalé) avec le nul décalé : seules les clés 1, N, 2 changent."""
    a, b, c = decaler(p["1"], p["N"], p["2"], beta)
    return {**p, "1": a, "N": b, "2": c}


def ll_1n2(lignes, beta: float) -> float:
    return float(np.mean([-math.log(max(appliquer(l["p"], beta)[l["r"]], E5.EPS)) for l in lignes]))


def actifs(chemin: str | None = None) -> dict:
    """{div: β} des championnats retenus (jugement 2 compris s'il a eu lieu) ; {} sinon."""
    chemin = chemin or SORTIE
    try:
        with open(chemin, encoding="utf-8") as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = dict(X.get("retenus") or {})
    try:
        with open(chemin.replace(".json", "_suite.json"), encoding="utf-8") as f:
            S = json.load(f)
        if S.get("juge"):
            ret = {d: b for d, b in ret.items() if d in (S.get("retenus") or [])}
    except (OSError, ValueError):
        pass
    return ret


def tenant(div: str) -> dict:
    """Les réglages de production SANS le nul décalé (le tenant de cette étude, même si elle est déjà branchée)."""
    return {k: v for k, v in CF.reglages()[div].items() if k != "nul_1215"}


def etude(journal=print) -> dict:
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {}, "retenus": {}}
    for div in CO.DIVS:
        ch = MO.Championnat(CO.charger(div))
        app = CF.rejouer_recale(div, E5.APPRENTISSAGE, tenant(div), ch=ch)
        crit = {b: ll_1n2(app, b) for b in GRILLE}
        beta = min(GRILLE, key=lambda b: (crit[b], abs(b)))
        jug = CF.rejouer_recale(div, E5.JUGEMENT, tenant(div), ch=ch)
        piste = [{**l, "p": appliquer(l["p"], beta)} for l in jug]
        v = AM.juger(jug, piste)
        n = len(jug)
        v.update({"beta": beta, "nul_annonce_pct": round(100 * sum(l["p"]["N"] for l in jug) / n, 2),
                  "nul_piste_pct": round(100 * sum(l["p"]["N"] for l in piste) / n, 2),
                  "nul_reel_pct": round(100 * sum(l["r"] == "N" for l in jug) / n, 2)})
        res["championnats"][div] = v
        if v["retenue"] and beta:
            res["retenus"][div] = beta
        journal(f"1215 {div} : β {beta:+.2f} · gain {v['gain']} · {'retenu' if v['retenue'] else 'non'}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    """Jugement 2 (règle) : β figé, matchs du 30/12/2026 au 31/03/2027, à partir du 01/04/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-04-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, beta in (X.get("retenus") or {}).items():
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[k] for k in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[k])) <= AU})
        L = [l for l in CF.rejouer_recale(div, saisons, tenant(div), ch=ch) if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        g = (ll_1n2(L, 0.0) - ll_1n2(L, beta)) if L else 0.0
        v = {"n": len(L), "gain": round(g, 5), "retenu": bool(L and g > 0)}
        res["jugement_2"][div] = v
        if v["retenu"]:
            res["retenus"].append(div)
    journal(f"1215 jugement 2 : {res['retenus'] or 'aucun'}")
    return res


def main(argv) -> int:
    if "--juger-suite" in argv[1:]:
        r = etude_suite(True)
        with open(SORTIE.replace(".json", "_suite.json"), "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        return 0
    res = etude()
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
