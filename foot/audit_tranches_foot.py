#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/audit_tranches_foot.py — paquet 1213 (30/12/2026, Lucas : « lance tout »). AUDIT PAR TRANCHES des % du foot,
tels que la production les publiait (rejeu de production foot/chaine_foot.py, saisons 2022-23 → 2025-26, réajusté chaque
lundi sur les seuls matchs déjà joués). Même méthode que les audits du basket (1203, 1209) et du tennis (1211).
Descriptif : rien ne change ; un écart net ouvre une étude avec sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Championnats publiés (Ligue 1, Premier League, Bundesliga, Serie A, Liga, Ligue 2, Championship). Questions : victoire du
favori de l'algo (le plus haut des % domicile / extérieur), match nul, plus de 2,5 buts.
Tranches (connues avant le match) : championnat ; moment de la saison (août-octobre, novembre-février, mars-mai) ; promu
dans le match (aucun, le favori, l'outsider) ; force du favori (moins de 45 %, 45-55, 55-65, 65 % et plus) ; favori à
domicile ou à l'extérieur.
Mesure par (question, tranche) : matchs, % annoncé moyen, % réel, écart en points, z. ÉCART NET si au moins 300 matchs ET
|écart| ≥ 2,5 points ET |z| ≥ 3.
Sortie : foot/audit_tranches_foot.json.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import chaine_foot as CF  # noqa: E402
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1213
SORTIE = os.path.join(ICI, "audit_tranches_foot.json")
ORIGINE = dt.date(2000, 1, 1)


def mesurer(P):
    n = len(P)
    if not n:
        return None
    pa = sum(p for p, _ in P) / n
    re_ = sum(y for _, y in P) / n
    var = sum(p * (1 - p) for p, _ in P)
    z = (sum(y for _, y in P) - sum(p for p, _ in P)) / math.sqrt(var) if var > 0 else 0.0
    return {"matchs": n, "annonce_pct": round(100 * pa, 2), "reel_pct": round(100 * re_, 2),
            "ecart_pts": round(100 * (re_ - pa), 2), "z": round(z, 1)}


def main() -> int:
    groupes: dict = {}
    total = 0
    for div in CO.DIVS:
        ch = MO.Championnat(CO.charger(div))
        L = CF.rejouer_recale(div, E5.JUGEMENT, ch=ch)
        promus = {s: ch.promus(s) for s in E5.JUGEMENT}
        for l in L:
            p1, pn, p2 = l["p"]["1"], l["p"]["N"], l["p"]["2"]
            fav_dom = p1 >= p2
            pf = max(p1, p2)
            yf = int(l["r"] == ("1" if fav_dom else "2"))
            mois = dt.date.fromordinal(int(ch.j[l["k"]])).month
            moment = "aout-oct" if mois in (7, 8, 9, 10) else ("nov-fev" if mois in (11, 12, 1, 2) else "mars-mai")
            pr = promus.get(l["s"], set())
            fav, out = (l["dom"], l["ext"]) if fav_dom else (l["ext"], l["dom"])
            promu = "favori" if fav in pr else ("outsider" if out in pr else "aucun")
            force = "<45" if pf < 0.45 else ("45-55" if pf < 0.55 else ("55-65" if pf < 0.65 else ">=65"))
            pp = (l["p"].get("plus") or {}).get(2.5)
            T = {"championnat": div, "moment_de_saison": moment, "promu": promu, "force_favori": force,
                 "lieu_du_favori": "domicile" if fav_dom else "exterieur"}
            for fam, v in T.items():
                g = groupes.setdefault((fam, v), {"favori": [], "nul": [], "plus2.5": []})
                g["favori"].append((pf, yf))
                g["nul"].append((pn, int(l["r"] == "N")))
                if pp is not None:
                    g["plus2.5"].append((pp, int(l["tot"] > 2.5)))
            total += 1
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "matchs": total,
           "tranches": {}, "ecarts_nets": []}
    for (fam, v), G in sorted(groupes.items()):
        for q, P in G.items():
            x = mesurer(P)
            if not x:
                continue
            x["ecart_net"] = bool(x["matchs"] >= 300 and abs(x["ecart_pts"]) >= 2.5 and abs(x["z"]) >= 3)
            res["tranches"].setdefault(fam, {}).setdefault(v, {})[q] = x
            if x["ecart_net"]:
                res["ecarts_nets"].append({"tranche": fam, "valeur": v, "question": q, **x})
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"1213 : {total} matchs, {len(res['ecarts_nets'])} écarts nets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
