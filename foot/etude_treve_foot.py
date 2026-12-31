#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_treve_foot.py — paquet 1241 (31/12/2026, Lucas : « d'autres angles… des zones d'ombre »). LE PREMIER MATCH
APRÈS UNE TRÊVE INTERNATIONALE : les deux équipes n'ont pas joué en championnat depuis au moins 12 jours, en septembre,
octobre, novembre ou mars (les fenêtres des sélections). Aucune étude n'avait regardé ce moment (1223 : repos COURT ;
1240 : coupe d'Europe). Étude sportive seulement (aucune cote).

Avant d'écrire cette règle, seul le NOMBRE de matchs concernés a été compté (aucun %, aucun résultat) — apprentissage
2011-22 / jugement 2022-26 : Ligue 1 334 / 110, Premier League 348 / 118, Bundesliga 304 / 109, Serie A 338 / 115,
Liga 328 / 118, Ligue 2 314 / 122, Championship 409 / 142.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py, réglages de
production). Match CONCERNÉ : repos des DEUX équipes ≥ 12 jours (jours depuis leur dernier match de championnat de la même
saison ; premier match de la saison exclu) ET match en septembre, octobre, novembre ou mars. Deux pistes, chacune avec son
paramètre appris sur 2011-12 → 2021-22 (matchs concernés, rejeu de production ; critère : somme des log loss moyennes des
pronostics PUBLIÉS ; paramètre dans −0,20 → +0,20, pas de 0,02 ; à égalité, le plus proche de 0) :
  A. LES BUTS : les buts attendus des deux équipes multipliés par exp(γ) ;
  B. LE TERRAIN : ceux de l'équipe à domicile par exp(η), ceux de l'extérieur par exp(−η).
JUGEMENT 1 (2022-23 → 2025-26), par piste : NON JUGEABLE si moins de 100 matchs concernés ; sinon RETENUE si le gain du
critère sur les matchs concernés est ≥ 0,01 ET z > 2 (match par match) ET > 0 dans chaque moitié (2022-24, 2024-26) ET
l'ECE 1N2 de tout le championnat n'est pas pire de plus de 0,005. Si les deux pistes passent dans un championnat : celle
au plus grand gain seule. Retenue : appliquée aux % de production (site et bilan, même chaîne).
JUGEMENT 2 : matchs du 31/12/2026 au 31/05/2027, à partir du 01/06/2027 : gain sur les matchs concernés > 0, sinon retirée.
Sortie : foot/etude_treve_foot.json.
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
import etude_buts_foot as BU  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1241
SORTIE = os.path.join(ICI, "etude_treve_foot.json")
GRILLE = [round(-0.20 + 0.02 * i, 2) for i in range(21)]
REPOS_MIN, MOIS = 12, (9, 10, 11, 3)
PISTES = ("A", "B")
N_CONCERNES_MIN, GAIN_MIN = 100, 0.01
DU, AU, LANCER_LE = dt.date(2026, 12, 31), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def concernes(ch: MO.Championnat) -> set:
    """Les indices des matchs concernés (règle)."""
    out, last = set(), {}
    for k in sorted(range(len(ch.j)), key=lambda k: ch.j[k]):
        s, o, a, b = ch.saison[k], int(ch.j[k]), ch.dom[k], ch.ext[k]
        ra = o - last[(s, a)] if (s, a) in last else None
        rb = o - last[(s, b)] if (s, b) in last else None
        last[(s, a)] = last[(s, b)] = o
        if ra is not None and rb is not None and min(ra, rb) >= REPOS_MIN and dt.date.fromordinal(o).month in MOIS:
            out.add(k)
    return out


def facteurs(piste: str, x: float) -> tuple[float, float]:
    if not x:
        return 1.0, 1.0
    return (math.exp(x), math.exp(x)) if piste == "A" else (math.exp(x), math.exp(-x))


def probas(l: dict, piste: str, x: float, reg: dict) -> dict:
    fl, fm = facteurs(piste, x)
    if not l.get("treve") or (fl, fm) == (1.0, 1.0):
        return l["p"]
    return CF.recaler(MO.marches(MO.grille(l["lam"] * fl, l["mu"] * fm, l["rho"])), reg, l["s"])


def lignes(div, ch, saisons, reg, K):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["treve"] = l["k"] in K
    return L


def juger(L, piste, x, reg, pub):
    C = [l for l in L if l["treve"]]
    d = {"n_concernes": len(C), "parametre": x}
    if len(C) < N_CONCERNES_MIN:
        d.update({"jugeable": False, "retenue": False})
        return d
    g = np.array([BU.perte(l["p"], l, pub) - BU.perte(probas(l, piste, x, reg), l, pub) for l in C])
    mo = [np.array([i for i, l in enumerate(C) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    sd = float(g.std(ddof=1)) if len(g) > 1 else 0.0
    P1 = [probas(l, piste, x, reg) for l in L]
    d.update({"jugeable": True, "gain_concernes": round(float(g.mean()), 5),
              "z": round(float(g.mean()) / (sd / math.sqrt(len(g))), 1) if sd > 0 else 0.0,
              "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
              "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4), "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4)})
    d["retenue"] = bool(x and d["gain_concernes"] >= GAIN_MIN and d["z"] > 2 and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
    """{div: [piste, paramètre]} retenus (jugement 2 compris)."""
    chemin = chemin or SORTIE
    try:
        X = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ret = dict(X.get("retenus") or {})
    try:
        S = json.load(open(chemin.replace(".json", "_suite.json"), encoding="utf-8"))
        if S.get("juge"):
            ret = {d: k for d, k in ret.items() if d in (S.get("retenus") or [])}
    except (OSError, ValueError):
        pass
    return ret


def etude(journal=print) -> dict:
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {}, "retenus": {}}
    for div in CO.DIVS:
        reg = CF.reglages()[div]
        pub = list(reg["publiables"])
        ch = MO.Championnat(CO.charger(div))
        K = concernes(ch)
        A = [l for l in lignes(div, ch, E5.APPRENTISSAGE, reg, K) if l["treve"]]
        J = lignes(div, ch, E5.JUGEMENT, reg, K)
        V = {}
        for piste in PISTES:
            crit = {x: sum(BU.perte(probas(l, piste, x, reg), l, pub) for l in A) for x in GRILLE}
            x = min(GRILLE, key=lambda v: (round(crit[v], 9), abs(v)))
            V[piste] = juger(J, piste, x, reg, pub)
            V[piste]["n_concernes_apprentissage"] = len(A)
        res["championnats"][div] = V
        ok = [p for p in PISTES if V[p]["retenue"]]
        if ok:
            p = max(ok, key=lambda p: V[p]["gain_concernes"])
            res["retenus"][div] = [p, V[p]["parametre"]]
        journal(f"1241 {div} : " + " · ".join(f"{p} {V[p]['parametre']:+.2f} {'retenue' if V[p]['retenue'] else 'non'}" for p in PISTES)
                + f" · concernés {V['A']['n_concernes']}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, (piste, x) in (X.get("retenus") or {}).items():
        reg = CF.reglages()[div]
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[k] for k in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[k])) <= AU})
        L = [l for l in lignes(div, ch, saisons, reg, concernes(ch))
             if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU and l["treve"]]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        pub = reg["publiables"]
        g = float(np.mean([BU.perte(l["p"], l, pub) - BU.perte(probas(l, piste, x, reg), l, pub) for l in L])) if L else 0.0
        ok = bool(L and g > 0)
        res["jugement_2"][div] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
        if ok:
            res["retenus"].append(div)
    journal(f"1241 jugement 2 : {res['retenus'] or 'aucun'}")
    return res


def main(argv) -> int:
    if "--juger-suite" in argv[1:]:
        r = etude_suite(True)
        json.dump(r, open(SORTIE.replace(".json", "_suite.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return 0
    r = etude()
    json.dump(r, open(SORTIE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
