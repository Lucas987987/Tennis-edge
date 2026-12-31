#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_rho_foot.py — paquet 1222 (31/12/2026, Lucas : « lance tout »). LES PETITS SCORES (0-0, 1-0, 0-1, 1-1),
championnat par championnat. La correction ρ (Dixon-Coles) est aujourd'hui ré-estimée à chaque ajustement sur les seuls
matchs récents pondérés : elle bouge beaucoup d'une semaine à l'autre (Ligue 2 de −0,01 à +0,08 sur deux saisons).
Un ρ propre au championnat, appris sur dix saisons, fait-il mieux ? Étude sportive seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py, ρ ré-estimé à
chaque ajustement, recalage, nul 1215, buts 1219). Candidat : mêmes buts attendus λ, μ, mais ρ FIXE du championnat ;
tout le reste (recalage, nul 1215) inchangé. ρ fixe appris sur 2011-12 → 2021-22 (rejeu de production), grille
−0,20 → +0,10 (pas de 0,01 ; à égalité, le plus proche du ρ médian du tenant), critère : somme des log loss moyennes des
pronostics PUBLIÉS du championnat. JUGEMENT 1 (2022-23 → 2025-26, en deux moitiés) : gain de ce critère ≥ 0,001 sur
≥ 1 000 matchs, > 0 dans chaque moitié, ECE 1N2 pas pire de plus de 0,005. Retenu : le ρ fixe remplace le ρ ré-estimé
dans la production du championnat (site et bilan, même chaîne). JUGEMENT 2 : matchs du 31/12/2026 au 31/05/2027, à
partir du 01/06/2027 : gain du critère > 0, sinon retiré.
Sortie : foot/etude_rho_foot.json.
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

PAQUET = 1222
SORTIE = os.path.join(ICI, "etude_rho_foot.json")
GRILLE = [round(-0.20 + 0.01 * i, 2) for i in range(31)]
DU, AU, LANCER_LE = dt.date(2026, 12, 31), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "rho_1222"}


def probas(l: dict, rho: float | None, reg: dict) -> dict:
    if rho is None:
        return l["p"]
    return CF.recaler(MO.marches(MO.grille(l["lam"], l["mu"], rho)), reg, l["s"])


def juger(L, rho, reg, pub):
    P1 = [probas(l, rho, reg) for l in L]
    g = np.array([BU.perte(l["p"], l, pub) - BU.perte(p, l, pub) for p, l in zip(P1, L)])
    mo = [np.array([i for i, l in enumerate(L) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "rho": rho, "gain": round(float(g.mean()), 5),
         "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
         "rho_tenant_median": round(float(np.median([l["rho"] for l in L])), 3),
         "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4), "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4),
         "nuls_annonces_pct": [round(100 * float(np.mean([l["p"]["N"] for l in L])), 2), round(100 * float(np.mean([p["N"] for p in P1])), 2)],
         "nuls_reels_pct": round(100 * float(np.mean([l["r"] == "N" for l in L])), 2)}
    d["retenue"] = bool(d["n"] >= BU.N_MIN and d["gain"] >= BU.GAIN_MIN and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
    """{div: ρ fixe} retenus (jugement 2 compris s'il a eu lieu)."""
    chemin = chemin or SORTIE
    try:
        X = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ret = dict(X.get("retenus") or {})
    try:
        S = json.load(open(chemin.replace(".json", "_suite.json"), encoding="utf-8"))
        if S.get("juge"):
            ret = {d: r for d, r in ret.items() if d in (S.get("retenus") or [])}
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
        A = CF.rejouer_recale(div, E5.APPRENTISSAGE, reg, ch)
        J = CF.rejouer_recale(div, E5.JUGEMENT, reg, ch)
        med = float(np.median([l["rho"] for l in A]))
        crit = {r: float(np.mean([BU.perte(probas(l, r, reg), l, pub) for l in A])) for r in GRILLE}
        r = min(GRILLE, key=lambda v: (round(crit[v], 9), abs(v - med)))
        v = juger(J, r, reg, pub)
        res["championnats"][div] = v
        if v["retenue"]:
            res["retenus"][div] = r
        journal(f"1222 {div} : ρ {r:+.2f} (tenant médian {v['rho_tenant_median']:+.3f}) · gain {v['gain']} · {'retenu' if v['retenue'] else 'non'}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, r in (X.get("retenus") or {}).items():
        reg = tenant(div)
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[k] for k in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[k])) <= AU})
        L = [l for l in CF.rejouer_recale(div, saisons, reg, ch) if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        pub = reg["publiables"]
        g = float(np.mean([BU.perte(l["p"], l, pub) - BU.perte(probas(l, r, reg), l, pub) for l in L])) if L else 0.0
        ok = bool(L and g > 0)
        res["jugement_2"][div] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
        if ok:
            res["retenus"].append(div)
    journal(f"1222 jugement 2 : {res['retenus'] or 'aucun'}")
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
