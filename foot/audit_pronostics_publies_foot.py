#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/audit_pronostics_publies_foot.py — paquet 1218 (30/12/2026, Lucas : « continue les études »). AUDIT PAR TRANCHES
des pronostics foot PUBLIÉS autres que le 1N2 (plus de 1,5 / 2,5 / 3,5 buts, les deux marquent), championnat par
championnat, là seulement où ils sont publiés. L'audit 1213 ne regardait que le 1N2 et le plus de 2,5. Rejeu de production
(foot/chaine_foot.py, saisons 2022-23 → 2025-26, réajusté chaque lundi sur les seuls matchs joués, nul décalé 1215 compris).
Descriptif : rien ne change ; un écart net ouvre une étude avec sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Pour chaque championnat et chaque pronostic publié (hors 1N2) : le % annoncé du « oui » (plus de N buts, les deux
marquent). Tranches (connues avant le match) : tout ; moment de la saison (août-octobre, novembre-février, mars-mai) ;
promu dans le match (aucun, au moins un) ; buts attendus du match λ + μ (moins de 2,4, 2,4-2,9, 2,9 et plus).
Mesure : matchs, % annoncé moyen, % réel, écart en points, z. ÉCART NET si au moins 300 matchs ET |écart| ≥ 3 points ET
|z| ≥ 3 ET un écart de même signe dans chacune des deux moitiés (2022-24, 2024-26).
Sortie : foot/audit_pronostics_publies_foot.json.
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

PAQUET = 1218
SORTIE = os.path.join(ICI, "audit_pronostics_publies_foot.json")


def oui(l: dict, m: str) -> tuple[float, int]:
    if m == "btts":
        return l["p"]["btts"], int(l["btts"])
    s = float(m[4:])
    return l["p"]["plus"][s], int(l["tot"] > s)


def mesurer(P):
    n = len(P)
    if not n:
        return None
    a, y = sum(p for p, _ in P), sum(v for _, v in P)
    var = sum(p * (1 - p) for p, _ in P)
    return {"matchs": n, "annonce_pct": round(100 * a / n, 2), "reel_pct": round(100 * y / n, 2),
            "ecart_pts": round(100 * (y - a) / n, 2), "z": round((y - a) / math.sqrt(var), 1) if var > 0 else 0.0}


def main() -> int:
    regs = CF.reglages()
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {},
           "ecarts_nets": []}
    for div in CO.DIVS:
        pub = [m for m in regs[div]["publiables"] if m != "1n2"]
        if not pub:
            continue
        ch = MO.Championnat(CO.charger(div))
        L = CF.rejouer_recale(div, E5.JUGEMENT, regs[div], ch)
        pr = {s: ch.promus(s) for s in E5.JUGEMENT}
        G: dict = {}
        for l in L:
            mois = dt.date.fromordinal(int(ch.j[l["k"]])).month
            bt = l["lam"] + l["mu"]
            T = {"tout": "tout",
                 "moment_de_saison": "aout-oct" if mois in (7, 8, 9, 10) else ("nov-fev" if mois in (11, 12, 1, 2) else "mars-mai"),
                 "promu": "au_moins_un" if (l["dom"] in pr[l["s"]] or l["ext"] in pr[l["s"]]) else "aucun",
                 "buts_attendus": "<2.4" if bt < 2.4 else ("2.4-2.9" if bt < 2.9 else ">=2.9")}
            moitie = 0 if l["s"] in E5.MOITIES[0] else 1
            for m in pub:
                p, y = oui(l, m)
                for fam, v in T.items():
                    G.setdefault((m, fam, v), ([], [], []))
                    G[(m, fam, v)][0].append((p, y))
                    G[(m, fam, v)][1 + moitie].append((p, y))
        D = {}
        for (m, fam, v), (P, P0, P1) in sorted(G.items()):
            x = mesurer(P)
            a, b = mesurer(P0), mesurer(P1)
            meme = bool(a and b and a["ecart_pts"] * x["ecart_pts"] > 0 and b["ecart_pts"] * x["ecart_pts"] > 0)
            x["moities_pts"] = [a["ecart_pts"] if a else None, b["ecart_pts"] if b else None]
            x["ecart_net"] = bool(x["matchs"] >= 300 and abs(x["ecart_pts"]) >= 3 and abs(x["z"]) >= 3 and meme)
            D.setdefault(m, {}).setdefault(fam, {})[v] = x
            if x["ecart_net"]:
                res["ecarts_nets"].append({"championnat": div, "pronostic": m, "tranche": fam, "valeur": v, **x})
        res["championnats"][div] = D
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"1218 : {len(res['ecarts_nets'])} écarts nets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
