#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_heure_foot.py — paquet 1233 (31/12/2026, Lucas : « oui »). L'HEURE DU COUP D'ENVOI : les matchs du midi, de
l'après-midi et du soir ont-ils autant de buts que l'algo l'annonce ? L'heure est dans la base depuis 2019-20 (heure telle
que donnée par la source, la même pour tout le championnat). Étude sportive seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py). Classes : midi
(avant 14 h), après-midi (14 h - 17 h 59), soir (18 h et plus). Candidat : λ et μ multipliés par exp(κ_classe) ; chaque κ
dans −0,10 → +0,10 (pas de 0,02), appris sur 2019-20 → 2021-22 (seules saisons d'apprentissage avec l'heure ; rejeu de
production), classe par classe, critère : somme des log loss moyennes des pronostics PUBLIÉS. JUGEMENT 1 (2022-23 →
2025-26, en deux moitiés, matchs avec l'heure) : gain de ce critère ≥ 0,001 sur ≥ 1 000 matchs, > 0 dans chaque moitié,
ECE 1N2 pas pire de plus de 0,005. Retenu : appliqué aux matchs de production du championnat selon l'heure annoncée ;
JUGEMENT 2 sur les matchs du 31/12/2026 au 31/05/2027, à partir du 01/06/2027 : gain du critère > 0, sinon retiré.
Sortie : foot/etude_heure_foot.json.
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

PAQUET = 1233
SORTIE = os.path.join(ICI, "etude_heure_foot.json")
GRILLE = [round(-0.10 + 0.02 * i, 2) for i in range(11)]
APPRENDRE = ("1920", "2021", "2122")
CLASSES = ("midi", "apres_midi", "soir")
DU, AU, LANCER_LE = dt.date(2026, 12, 31), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def classe(heure: str | None) -> str | None:
    try:
        h = int(str(heure)[:2])
    except (TypeError, ValueError):
        return None
    return "midi" if h < 14 else ("apres_midi" if h < 18 else "soir")


def heures(div: str) -> dict:
    """{(date, domicile, extérieur): 'HH:MM'} depuis la base brute."""
    out = {}
    for s, L in (CO.charger(div).get("saisons") or {}).items():
        for m in L:
            if m[1]:
                out[(m[0], m[2], m[3])] = m[1]
    return out


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "heure_1233"}


def lignes(div, ch, saisons, reg, H):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["classe"] = classe(H.get((dt.date.fromordinal(int(ch.j[l["k"]])).isoformat(), l["dom"], l["ext"])))
    return [l for l in L if l["classe"]]


def probas(l, kap: dict, reg):
    x = (kap or {}).get(l["classe"], 0.0)
    if not x:
        return l["p"]
    f = math.exp(x)
    return CF.recaler(MO.marches(MO.grille(l["lam"] * f, l["mu"] * f, l["rho"])), reg, l["s"])


def juger(L, kap, reg, pub):
    P1 = [probas(l, kap, reg) for l in L]
    g = np.array([BU.perte(l["p"], l, pub) - BU.perte(p, l, pub) for p, l in zip(P1, L)])
    mo = [np.array([i for i, l in enumerate(L) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "kappa": kap, "gain": round(float(g.mean()), 5) if len(g) else 0.0,
         "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
         "par_classe": {c: sum(1 for l in L if l["classe"] == c) for c in CLASSES},
         "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4) if L else 0.0,
         "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4) if L else 0.0}
    d["retenue"] = bool(any(kap.values()) and d["n"] >= BU.N_MIN and d["gain"] >= BU.GAIN_MIN
                        and all(v > 0 for v in d["gain_moities"]) and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin=None) -> dict:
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
        H = heures(div)
        A = lignes(div, ch, APPRENDRE, reg, H)
        J = lignes(div, ch, E5.JUGEMENT, reg, H)
        kap = {}
        for c in CLASSES:
            Ac = [l for l in A if l["classe"] == c]
            if len(Ac) < 100:
                kap[c] = 0.0
                continue
            crit = {x: float(np.mean([BU.perte(probas(l, {c: x}, reg), l, pub) for l in Ac])) for x in GRILLE}
            kap[c] = min(GRILLE, key=lambda v: (round(crit[v], 9), abs(v)))
        v = juger(J, kap, reg, pub)
        v["n_apprentissage"] = len(A)
        res["championnats"][div] = v
        if v["retenue"]:
            res["retenus"][div] = kap
        journal(f"1233 {div} : κ {kap} · gain {v['gain']} · {'retenu' if v['retenue'] else 'non'}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, kap in (X.get("retenus") or {}).items():
        reg = tenant(div)
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[i] for i in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[i])) <= AU})
        L = [l for l in lignes(div, ch, saisons, reg, heures(div)) if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        pub = reg["publiables"]
        g = float(np.mean([BU.perte(l["p"], l, pub) - BU.perte(probas(l, kap, reg), l, pub) for l in L])) if L else 0.0
        ok = bool(L and g > 0)
        res["jugement_2"][div] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
        if ok:
            res["retenus"].append(div)
    journal(f"1233 jugement 2 : {res['retenus'] or 'aucun'}")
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
