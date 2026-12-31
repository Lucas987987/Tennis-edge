#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_niveau_buts_saison_foot.py — paquet 1229 (31/12/2026, Lucas : « continue les autres améliorations »). LE
NIVEAU DE BUTS DE LA SAISON EN COURS. La surveillance 1227 (premier passage) signale la Serie A 2026-27 avec bien plus de
matchs à plus de 2,5 buts que prévu (+12,5 points sur 160 matchs). Le modèle suit chaque équipe, mais une saison entière
peut être plus ouverte ou plus fermée que les précédentes. Faut-il suivre le niveau de buts de la saison ? Étude sportive
seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py, toutes les études
retenues comprises). Pour un match, sur les matchs de la même saison du championnat joués AVANT son jour : O = buts
marqués, A = buts attendus (λ + μ publiés de ces matchs). Candidat : λ et μ multipliés par (O + k) / (A + k) ; k (en buts)
dans {25, 50, 100, 200, 400, 800, 1600}, appris sur 2011-12 → 2021-22 (rejeu de production), critère : somme des log loss
moyennes des pronostics PUBLIÉS. JUGEMENT 1 (2022-23 → 2025-26, en deux moitiés) : gain de ce critère ≥ 0,001 sur
≥ 1 000 matchs, > 0 dans chaque moitié, ECE 1N2 pas pire de plus de 0,005. Retenu : appliqué aux buts attendus de
production du championnat (site et bilan, même chaîne). JUGEMENT 2 : matchs du 31/12/2026 au 31/05/2027, à partir du
01/06/2027 : gain du critère > 0, sinon retiré.
Sortie : foot/etude_niveau_buts_saison_foot.json.
"""
from __future__ import annotations

import datetime as dt
import json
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

PAQUET = 1229
SORTIE = os.path.join(ICI, "etude_niveau_buts_saison_foot.json")
GRILLE = [25, 50, 100, 200, 400, 800, 1600]
DU, AU, LANCER_LE = dt.date(2026, 12, 31), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def cumuls(L: list, ch: MO.Championnat) -> None:
    """Pose sur chaque ligne O et A : buts réels et attendus des matchs de la même saison joués avant son jour."""
    par: dict = {}
    for l in L:
        par.setdefault(l["s"], []).append(l)
    for s, ls in par.items():
        ls.sort(key=lambda l: ch.j[l["k"]])
        O = A = 0.0
        i = 0
        while i < len(ls):
            j0 = ch.j[ls[i]["k"]]
            grp = [l for l in ls[i:] if ch.j[l["k"]] == j0]
            for l in grp:
                l["O"], l["A"] = O, A
            for l in grp:
                O += l["tot"]
                A += l["lam_t"] + l["mu_t"]
            i += len(grp)


def facteur(O: float, A: float, k: float) -> float:
    return (O + k) / (A + k)


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "niveau_1229"}


def lignes(div, ch, saisons, reg):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["lam_t"], l["mu_t"] = l["lam"], l["mu"]
    cumuls(L, ch)
    return L


def probas(l: dict, k, reg: dict) -> dict:
    if k is None:
        return l["p"]
    f = facteur(l["O"], l["A"], k)
    return CF.recaler(MO.marches(MO.grille(l["lam_t"] * f, l["mu_t"] * f, l["rho"])), reg, l["s"])


def juger(L, k, reg, pub):
    P1 = [probas(l, k, reg) for l in L]
    g = np.array([BU.perte(l["p"], l, pub) - BU.perte(p, l, pub) for p, l in zip(P1, L)])
    mo = [np.array([i for i, l in enumerate(L) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "k": k, "gain": round(float(g.mean()), 5),
         "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
         "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4), "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4)}
    d["retenue"] = bool(d["n"] >= BU.N_MIN and d["gain"] >= BU.GAIN_MIN and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
    """{div: k} retenus (jugement 2 compris s'il a eu lieu)."""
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
        reg = tenant(div)
        pub = list(reg["publiables"])
        ch = MO.Championnat(CO.charger(div))
        A = lignes(div, ch, E5.APPRENTISSAGE, reg)
        J = lignes(div, ch, E5.JUGEMENT, reg)
        crit = {k: float(np.mean([BU.perte(probas(l, k, reg), l, pub) for l in A])) for k in GRILLE}
        k = min(GRILLE, key=lambda v: (round(crit[v], 9), -v))
        v = juger(J, k, reg, pub)
        res["championnats"][div] = v
        if v["retenue"]:
            res["retenus"][div] = k
        journal(f"1229 {div} : k {k} · gain {v['gain']} · {'retenu' if v['retenue'] else 'non'}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, k in (X.get("retenus") or {}).items():
        reg = tenant(div)
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[i] for i in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[i])) <= AU})
        L = [l for l in lignes(div, ch, saisons, reg) if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        pub = reg["publiables"]
        g = float(np.mean([BU.perte(l["p"], l, pub) - BU.perte(probas(l, k, reg), l, pub) for l in L])) if L else 0.0
        ok = bool(L and g > 0)
        res["jugement_2"][div] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
        if ok:
            res["retenus"].append(div)
    journal(f"1229 jugement 2 : {res['retenus'] or 'aucun'}")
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
