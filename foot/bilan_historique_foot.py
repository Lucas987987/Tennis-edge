#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/bilan_historique_foot.py — paquet 949 : le bilan public de l'algo foot sur les saisons rejouées 2022-2026.

Rejoue, championnat par championnat, le modèle final (réglages de l'étude 945, recalages retenus par l'étude 946)
sur les saisons de jugement 2022-23 → 2025-26, exactement comme en production (réajusté chaque lundi sur les seuls
matchs déjà joués). Écrit foot/bilan_historique_foot.json :
  - par championnat : nombre de matchs, Brier 1N2 de l'algo et de la référence naïve, favori de l'algo gagnant (%),
    calibration 1N2 par tranche de 10 % (annoncé contre réalisé), calibration des marchés publiables ;
  - « fiabilite » : par championnat et par tranche du % le plus haut du match, l'écart annoncé / réalisé —
    la base de la note de fiabilité de chaque match (foot/previsions_foot.py).
Aucun nom d'équipe, aucune cote. Rien n'est appris ici : c'est un constat.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import previsions_foot as PV  # noqa: E402


def proba(l: dict, cle: str) -> float:
    if cle == "btts":
        return l["p"]["btts"]
    return l["p"]["plus"][float(cle[4:])]


def issue(l: dict, cle: str) -> bool:
    return l["btts"] if cle == "btts" else l["tot"] > float(cle[4:])


def tranches(paires, mini=30) -> list[dict]:
    t = {}
    for p, o in paires:
        k = min(int(p * 10), 9)
        v = t.setdefault(k, [0, 0.0, 0])
        v[0] += 1
        v[1] += p
        v[2] += 1 if o else 0
    return [{"tranche": f"{10 * k}-{10 * k + 10}", "n": v[0], "annonce": round(100 * v[1] / v[0], 1),
             "realise": round(100 * v[2] / v[0], 1)} for k, v in sorted(t.items()) if v[0] >= mini]


def bilan_div(div: str, e5: dict, e6: dict) -> dict:
    r = e5["reglages"]
    w = r["w_C"] if e5["modele_retenu"] == "C" else 0.0
    ch = MO.Championnat(CO.charger(div))
    L = E5.rejouer(ch, E5.JUGEMENT, r["xi"], r["pen"], r["delta"], w)
    rc = {"alpha": e6["recalage"]["alpha"], "binaires": e6["recalage"]["binaires"]}
    F = [RC.recaler(l, rc, set(e6["recalage_retenu"])) for l in L]
    e8 = PV.calibration_968().get(div, {})               # 968 : les listes du nouveau test de calibration
    pub = e8.get("publiables_945_946", e6["publiables"])
    out = {"nom": CO.DIVS[div], "saisons": "2022-23 → 2025-26", "n": len(F), "publiables": pub}
    out["brier_1n2"] = round(float(np.mean([sum((l["p"][o] - (l["r"] == o)) ** 2 for o in "1N2") for l in F])), 4)
    out["brier_1n2_naif"] = round(float(np.mean([sum((l["nv"][o] - (l["r"] == o)) ** 2 for o in "1N2") for l in F])), 4)
    out["favori_gagne"] = round(100 * float(np.mean([max("1N2", key=lambda o: l["p"][o]) == l["r"] for l in F])), 1)
    out["calibration_1n2"] = tranches((l["p"][o], l["r"] == o) for l in F for o in "1N2")
    out["marches"] = {}
    for c in ("plus1.5", "plus2.5", "plus3.5", "btts"):
        if c in pub:
            ps = [(proba(l, c), issue(l, c)) for l in F]
            out["marches"][c] = {"calibration": tranches(ps),
                                 "brier": round(float(np.mean([(p - o) ** 2 for p, o in ps])), 4),
                                 "taux_reel": round(100 * float(np.mean([o for _, o in ps])), 1)}
    # fiabilité : par tranche du % le plus haut (1N2 si publiable, sinon le premier marché binaire publiable)
    principal = "1n2" if "1n2" in pub else (pub[0] if pub else None)
    fi = []
    if principal == "1n2":
        fi = tranches(((max(l["p"][o] for o in "1N2"), l["r"] == max("1N2", key=lambda o: l["p"][o])) for l in F), 20)
    elif principal:
        fi = tranches(((max(proba(l, principal), 1 - proba(l, principal)),
                        issue(l, principal) == (proba(l, principal) >= 0.5)) for l in F), 20)
    out["fiabilite"] = {"marche": principal, "tranches": fi}
    return out


def main() -> int:
    e5 = json.load(open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8"))["championnats"]
    e6 = json.load(open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8"))["championnats"]
    doc = {"paquet": 949, "date": dt.date.today().isoformat(), "championnats": {}}
    for div in CO.DIVS:
        doc["championnats"][div] = bilan_div(div, e5[div], e6[div])
        b = doc["championnats"][div]
        print(div, b["n"], b["brier_1n2"], b["brier_1n2_naif"], b["favori_gagne"], flush=True)
    with open(os.path.join(ICI, "bilan_historique_foot.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
