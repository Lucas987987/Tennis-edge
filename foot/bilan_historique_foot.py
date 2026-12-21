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

1108 (21/12/2026, Lucas : « une seule source de vérité ») : le rejeu passe désormais par foot/chaine_foot.py, la
MÊME chaîne que les % publiés (foot/previsions_foot.py) : mêmes réglages, même recalage, mêmes pronostics publiables,
et les a priori des relégués de Ligue 1 en Ligue 2 (étude 956, piste A), que la production applique depuis le paquet
956 et que ce bilan oubliait jusqu'ici (relevé par l'étude 1104). Les saisons rejouées, la règle (réajusté chaque
lundi sur les seuls matchs déjà joués) et le format du fichier ne changent pas.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import chaine_foot as CF  # noqa: E402  (1108 : la chaîne de production, partagée avec foot/previsions_foot.py)
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402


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


def lignes_production(div: str, reg: dict | None = None) -> list[dict]:
    """1108 : le rejeu 2022-23 → 2025-26 d'un championnat par la chaîne de production (foot/chaine_foot.py), % recalés."""
    return CF.rejouer_recale(div, E5.JUGEMENT, reg)


def bilan_div(div: str, reg: dict | None = None) -> dict:
    """Le bilan d'un championnat ; reg = réglages de production (chaine_foot.reglages()[div] par défaut)."""
    reg = reg or CF.reglages()[div]
    F = lignes_production(div, reg)
    pub = list(reg["publiables"])                         # 968 : les listes du nouveau test de calibration
    out = {"nom": CO.DIVS[div], "saisons": "2022-23 → 2025-26", "n": len(F), "publiables": pub}
    out["a_priori_956"] = div in CF.pistes_956()            # 1108 : a priori des relégués (956 A), comme la production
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
    regs = CF.reglages()
    # 1108 : « chaine » dit que ce bilan est calculé par la chaîne de production partagée (foot/chaine_foot.py)
    doc = {"paquet": 949, "chaine": CF.PAQUET, "date": dt.date.today().isoformat(), "championnats": {}}
    for div in CO.DIVS:
        doc["championnats"][div] = bilan_div(div, regs[div])
        b = doc["championnats"][div]
        print(div, b["n"], b["brier_1n2"], b["brier_1n2_naif"], b["favori_gagne"], flush=True)
    with open(os.path.join(ICI, "bilan_historique_foot.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
