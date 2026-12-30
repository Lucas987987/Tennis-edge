#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_buts_foot.py — paquet 1219 (30/12/2026, Lucas : « continue les études »). Les BUTS ATTENDUS, deux pistes
issues de l'audit 1218 : en Ligue 2, de mars à mai, plus de buts que prévu (les deux marquent +8,2 points, plus de 3,5
+6,5) ; en Championship, les matchs annoncés fermés (moins de 2,4 buts attendus) en ont plus que prévu (les deux marquent
+6,6, plus de 1,5 +6,0). Étude sportive seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul, chaque piste seule (jamais combinées). Tenant : les % publiés (rejeu de production
foot/chaine_foot.py : réglages, recalage, nul décalé 1215). Les pistes changent les buts attendus λ (domicile) et μ
(extérieur) AVANT la grille des scores ; tout le reste (ρ, recalage, nul décalé) est inchangé.
  F. Fin de saison : pour les matchs de mars à mai, λ et μ multipliés par exp(κ) ; κ dans −0,10 → +0,20 (pas de 0,02).
  B. Matchs annoncés fermés : T = λ + μ ; si T < 2,6, λ et μ multipliés par (T + γ (2,6 − T)) / T ; γ dans 0 → 0,60 (pas
     de 0,05).
Le paramètre est appris sur les saisons 2011-12 → 2021-22 (rejeu de production), critère : somme des log loss moyennes
des pronostics PUBLIÉS du championnat (1N2 compris). JUGEMENT 1 (saisons 2022-23 → 2025-26, en deux moitiés) : gain de ce
même critère ≥ 0,001 sur ≥ 1 000 matchs, > 0 dans chaque moitié, ECE 1N2 pas pire de plus de 0,005 (règle 4 de l'étude
956, critère sur les pronostics publiés). Retenu : la piste est appliquée aux buts attendus de production du championnat
(site et bilan, même chaîne). JUGEMENT 2 : matchs du 30/12/2026 au 31/05/2027 du championnat, à partir du 01/06/2027 :
gain du critère > 0, sinon retirée.
Sortie : foot/etude_buts_foot.json.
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
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1219
SORTIE = os.path.join(ICI, "etude_buts_foot.json")
GRILLES = {"F": [round(-0.10 + 0.02 * i, 2) for i in range(16)], "B": [round(0.05 * i, 2) for i in range(13)]}
T_FERME = 2.6
MOIS_FIN = (3, 4, 5)
N_MIN, GAIN_MIN, ECE_TOL = 1000, 0.001, 0.005
DU, AU, LANCER_LE = dt.date(2026, 12, 30), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def facteur(piste: str, x: float, lam: float, mu: float, mois: int) -> float:
    """Le facteur commun appliqué à λ et μ."""
    if not x:
        return 1.0
    if piste == "F":
        return math.exp(x) if mois in MOIS_FIN else 1.0
    T = lam + mu
    return (T + x * (T_FERME - T)) / T if 0 < T < T_FERME else 1.0


def ajuster_buts(lam: float, mu: float, mois: int, pistes: dict) -> tuple[float, float]:
    """λ, μ après les pistes retenues ({'F': κ} ou {'B': γ}) — utilisé par la production."""
    for p, x in (pistes or {}).items():
        f = facteur(p, x, lam, mu, mois)
        lam, mu = lam * f, mu * f
    return lam, mu


def probas(l: dict, mois: int, piste: str | None, x: float, reg: dict) -> dict:
    f = facteur(piste, x, l["lam"], l["mu"], mois) if piste else 1.0
    if f == 1.0 and "p_tenant" in l:
        return l["p_tenant"]
    return CF.recaler(MO.marches(MO.grille(l["lam"] * f, l["mu"] * f, l["rho"])), reg, l["s"])


def perte(p: dict, l: dict, pub: list) -> float:
    s = 0.0
    for m in pub:
        if m == "1n2":
            s += -math.log(max(p[l["r"]], 1e-12))
        else:
            q, y = (p["btts"], l["btts"]) if m == "btts" else (p["plus"][float(m[4:])], l["tot"] > float(m[4:]))
            q = min(max(q, 1e-12), 1 - 1e-12)
            s += -math.log(q if y else 1 - q)
    return s


def ece_1n2(P, L) -> float:
    return E5.ece([{**l, "p": p} for p, l in zip(P, L)], "1n2")


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "buts_1219"}


def lignes(div, ch, saisons, reg):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["mois"] = dt.date.fromordinal(int(ch.j[l["k"]])).month
        l["p_tenant"] = l["p"]
    return L


def juger(L, piste, x, reg, pub):
    P1 = [probas(l, l["mois"], piste, x, reg) for l in L]
    g = np.array([perte(l["p_tenant"], l, pub) - perte(p, l, pub) for p, l in zip(P1, L)])
    mo = [np.array([i for i, l in enumerate(L) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "gain": round(float(g.mean()), 5), "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
         "ece_1n2_production": round(ece_1n2([l["p_tenant"] for l in L], L), 4), "ece_1n2_piste": round(ece_1n2(P1, L), 4)}
    d["retenue"] = bool(d["n"] >= N_MIN and d["gain"] >= GAIN_MIN and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
    """{div: {'F': κ} ou {'B': γ}} retenus (jugement 2 compris s'il a eu lieu)."""
    chemin = chemin or SORTIE
    try:
        X = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ret = {d: dict(v) for d, v in (X.get("retenus") or {}).items()}
    try:
        S = json.load(open(chemin.replace(".json", "_suite.json"), encoding="utf-8"))
        if S.get("juge"):
            ret = {d: {p: x for p, x in v.items() if f"{d}_{p}" in (S.get("retenus") or [])} for d, v in ret.items()}
            ret = {d: v for d, v in ret.items() if v}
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
        out = {"publies": pub}
        for piste, G in GRILLES.items():
            crit = {x: float(np.mean([perte(probas(l, l["mois"], piste, x, reg), l, pub) for l in A])) for x in G}
            x = min(G, key=lambda v: (crit[v], abs(v)))
            v = juger(J, piste, x, reg, pub)
            v["parametre"] = x
            out[piste] = v
            if v["retenue"] and x:
                res["retenus"].setdefault(div, {})[piste] = x
            journal(f"1219 {div} {piste} : {x:+.2f} · gain {v['gain']} · {'retenue' if v['retenue'] else 'non'}")
        res["championnats"][div] = out
    # deux pistes retenues dans un même championnat : jamais combinées ; la meilleure au jugement 1 seulement
    for div, v in list(res["retenus"].items()):
        if len(v) > 1:
            best = max(v, key=lambda p: res["championnats"][div][p]["gain"])
            res["retenus"][div] = {best: v[best]}
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, v in (X.get("retenus") or {}).items():
        reg = tenant(div)
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[k] for k in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[k])) <= AU})
        L = [l for l in lignes(div, ch, saisons, reg) if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU]
        for piste, x in v.items():
            if not juger_:
                res["jugement_2"][f"{div}_{piste}"] = {"n_a_ce_jour": len(L)}
                continue
            g = float(np.mean([perte(l["p_tenant"], l, reg["publiables"]) - perte(probas(l, l["mois"], piste, x, reg), l, reg["publiables"])
                               for l in L])) if L else 0.0
            ok = bool(L and g > 0)
            res["jugement_2"][f"{div}_{piste}"] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
            if ok:
                res["retenus"].append(f"{div}_{piste}")
    journal(f"1219 jugement 2 : {res['retenus'] or 'aucun'}")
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
