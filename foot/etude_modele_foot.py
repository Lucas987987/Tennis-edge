#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_modele_foot.py — paquet 945 : l'algo foot est-il publiable, championnat par championnat ?

RÈGLE (écrite le 13/12/2026 AVANT tout calcul, non modifiable ensuite)

Données : football-data.co.uk, 7 championnats (Ligue 1, Premier League, Bundesliga, Serie A, Liga, Ligue 2,
Championship), saisons 2010-11 → 2025-26. Aucune cote n'est lue : l'algo est indépendant des cotes.

Rejeu « comme en production » : chaque lundi, le modèle (foot/modele_foot.py) est réajusté sur tous les matchs joués
avant ce lundi, puis prédit les matchs de la semaine. Il n'utilise jamais un résultat futur.

1. Apprentissage : prédictions des saisons 2011-12 → 2021-22 (2010-11 sert d'amorce). Les réglages (ξ, pénalité,
   δ des promus, poids w des tirs cadrés) sont choisis PAR CHAMPIONNAT sur ce bloc seul, par recherche successive :
   (ξ, pénalité) parmi {0,0015 ; 0,003 ; 0,005} × {1 ; 4 ; 15} avec δ = 0,2 et w = 0 ; puis δ parmi {0 ; 0,2 ; 0,4} ;
   puis w parmi {0 ; 0,25 ; 0,5}. Critère : somme des log loss moyennes 1N2 + plus/moins 2,5 + les deux marquent.
   Modèle B = meilleur réglage avec w = 0 ; modèle C = B avec le meilleur w > 0.
2. Jugement UNIQUE : saisons 2022-23 → 2025-26, en deux moitiés (2022-24 et 2024-26).
3. Référence naïve : fréquences du championnat sur les 3 ans précédant chaque lundi (1/N/2, plus de 1,5 / 2,5 / 3,5
   buts, les deux marquent).
4. Un marché (1N2, plus/moins 1,5, 2,5, 3,5, les deux marquent) est PUBLIABLE dans un championnat si le modèle
   retenu (B, ou C s'il est retenu) bat le naïf : gain de log loss ≥ 0,001 sur ≥ 1 000 matchs jugés, gain > 0 dans
   chaque moitié, et ECE du modèle ≤ ECE du naïf + 0,01 (calibration pas pire).
5. Tirs cadrés : C est retenu à la place de B dans un championnat si la somme des gains de log loss (1N2 + 2,5 +
   les deux marquent) de C sur B est ≥ 0,001 sur ≥ 1 000 matchs, > 0 dans chaque moitié, et si l'ECE 1N2 de C
   n'est pas pire que celle de B de plus de 0,005.
6. Les scores exacts ne sont jamais jugés seuls : affichés comme « scores les plus probables » seulement si le 1N2
   est publiable.
7. En production : réglages gelés, réajustement sur tous les résultats à chaque passage (l'algo apprend de chaque
   journée) ; règle de retrait habituelle ensuite.

Sortie : foot/etude_modele_foot.json (aucun nom d'équipe, aucune cote).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import modele_foot as MO  # noqa: E402

APPRENTISSAGE = ["1112", "1213", "1314", "1415", "1516", "1617", "1718", "1819", "1920", "2021", "2122"]
JUGEMENT = ["2223", "2324", "2425", "2526"]
MOITIES = (["2223", "2324"], ["2425", "2526"])
GRILLE_XI = (0.0015, 0.003, 0.005)
GRILLE_PEN = (1.0, 4.0, 15.0)
GRILLE_DELTA = (0.0, 0.2, 0.4)
GRILLE_W = (0.25, 0.5)
SEUILS = (1.5, 2.5, 3.5)
MARCHES = ("1n2", "plus1.5", "plus2.5", "plus3.5", "btts")
EPS = 1e-12


def lundi(o: int) -> int:
    return o - dt.date.fromordinal(o).weekday()


def rejouer(ch: MO.Championnat, saisons: list[str], xi, pen, delta, w) -> list[dict]:
    garde = set(saisons)
    groupes: dict[int, list[int]] = {}
    for k in range(len(ch.j)):
        if ch.saison[k] in garde:
            groupes.setdefault(lundi(int(ch.j[k])), []).append(k)
    sortie, init = [], None
    for coupure in sorted(groupes):
        ks = groupes[coupure]
        s = ch.saison[ks[0]]
        promus = ch.promus(s)
        noms = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        par = MO.ajuster(ch, coupure, xi, pen, delta, w, promus, init=init, a_predire=noms)
        if par is None:
            continue
        init = par
        # naïf : fréquences des 3 ans précédents
        m = (ch.j < coupure) & (ch.j >= coupure - 3 * 365)
        bd, be = ch.bd[m], ch.be[m]
        nv = {"1": np.mean(bd > be), "N": np.mean(bd == be), "2": np.mean(bd < be),
              "btts": np.mean((bd > 0) & (be > 0))}
        for sl in SEUILS:
            nv[sl] = np.mean(bd + be > sl)
        for k in ks:
            lam, mu = MO.buts_attendus(par, ch, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]])
            mk = MO.marches(MO.grille(lam, mu, par["rho"]))
            x, y = ch.bd[k], ch.be[k]
            sortie.append({"s": s, "p": mk, "nv": nv, "r": "1" if x > y else ("N" if x == y else "2"),
                           "tot": x + y, "btts": bool(x > 0 and y > 0)})
    return sortie


def _ll_bin(p, o):
    p = min(max(p, EPS), 1 - EPS)
    return -math.log(p if o else 1 - p)


def pertes(lignes: list[dict], cle: str) -> tuple[np.ndarray, np.ndarray]:
    """(log loss modèle, log loss naïf) par match pour un marché."""
    lm, ln = [], []
    for l in lignes:
        if cle == "1n2":
            lm.append(-math.log(max(l["p"][l["r"]], EPS)))
            ln.append(-math.log(max(l["nv"][l["r"]], EPS)))
        elif cle == "btts":
            lm.append(_ll_bin(l["p"]["btts"], l["btts"]))
            ln.append(_ll_bin(l["nv"]["btts"], l["btts"]))
        else:
            sl = float(cle[4:])
            lm.append(_ll_bin(l["p"]["plus"][sl], l["tot"] > sl))
            ln.append(_ll_bin(l["nv"][sl], l["tot"] > sl))
    return np.array(lm), np.array(ln)


def ece(lignes: list[dict], cle: str, naif: bool = False, bins: int = 10) -> float:
    ps, os_ = [], []
    for l in lignes:
        src = l["nv"] if naif else l["p"]
        if cle == "1n2":
            for r in ("1", "N", "2"):
                ps.append(src[r])
                os_.append(1.0 if l["r"] == r else 0.0)
        elif cle == "btts":
            ps.append(src["btts"])
            os_.append(1.0 if l["btts"] else 0.0)
        else:
            sl = float(cle[4:])
            ps.append(src[sl] if naif else src["plus"][sl])
            os_.append(1.0 if l["tot"] > sl else 0.0)
    ps, os_ = np.array(ps), np.array(os_)
    b = np.minimum((ps * bins).astype(int), bins - 1)
    tot = 0.0
    for i in range(bins):
        m = b == i
        if m.any():
            tot += m.sum() * abs(ps[m].mean() - os_[m].mean())
    return float(tot / len(ps))


def critere(lignes: list[dict]) -> float:
    return float(sum(pertes(lignes, c)[0].mean() for c in ("1n2", "plus2.5", "btts")))


def regler(ch: MO.Championnat, journal) -> dict:
    essais = {}

    def essai(xi, pen, delta, w):
        cle = (xi, pen, delta, w)
        if cle not in essais:
            essais[cle] = critere(rejouer(ch, APPRENTISSAGE, xi, pen, delta, w))
            journal(f"    ξ={xi} pen={pen} δ={delta} w={w} → {essais[cle]:.5f}")
        return essais[cle]

    best = min(((x, p) for x in GRILLE_XI for p in GRILLE_PEN), key=lambda t: essai(t[0], t[1], 0.2, 0.0))
    xi, pen = best
    delta = min(GRILLE_DELTA, key=lambda d: essai(xi, pen, d, 0.0))
    w = min(GRILLE_W, key=lambda v: essai(xi, pen, delta, v))
    return {"xi": xi, "pen": pen, "delta": delta, "w_C": w,
            "critere_B": round(essai(xi, pen, delta, 0.0), 5), "critere_C": round(essai(xi, pen, delta, w), 5)}


def comparer(a: np.ndarray, b: np.ndarray, moities_idx) -> dict:
    """gain = log loss b − log loss a (positif : a meilleur que b)."""
    g = b - a
    return {"n": int(len(g)), "gain": round(float(g.mean()), 5),
            "gain_moities": [round(float(g[i].mean()), 5) for i in moities_idx]}


def juger(ch: MO.Championnat, reg: dict) -> dict:
    B = rejouer(ch, JUGEMENT, reg["xi"], reg["pen"], reg["delta"], 0.0)
    C = rejouer(ch, JUGEMENT, reg["xi"], reg["pen"], reg["delta"], reg["w_C"])
    assert len(B) == len(C)
    moities_idx = [np.array([i for i, l in enumerate(B) if l["s"] in m]) for m in MOITIES]
    # 5. tirs cadrés
    gC = np.zeros(len(B))
    for c in ("1n2", "plus2.5", "btts"):
        gC += pertes(B, c)[0] - pertes(C, c)[0]
    tC = {"n": len(B), "gain": round(float(gC.mean()), 5),
          "gain_moities": [round(float(gC[i].mean()), 5) for i in moities_idx],
          "ece_1n2_B": round(ece(B, "1n2"), 4), "ece_1n2_C": round(ece(C, "1n2"), 4)}
    tC["retenu"] = bool(tC["n"] >= 1000 and tC["gain"] >= 0.001 and all(x > 0 for x in tC["gain_moities"])
                        and tC["ece_1n2_C"] <= tC["ece_1n2_B"] + 0.005)
    retenu = C if tC["retenu"] else B
    # 4. marchés publiables
    res = {}
    for c in MARCHES:
        lm, ln = pertes(retenu, c)
        r = comparer(lm, ln, moities_idx)
        r["ll_modele"] = round(float(lm.mean()), 5)
        r["ll_naif"] = round(float(ln.mean()), 5)
        r["ece_modele"] = round(ece(retenu, c), 4)
        r["ece_naif"] = round(ece(retenu, c, naif=True), 4)
        r["publiable"] = bool(r["n"] >= 1000 and r["gain"] >= 0.001 and all(x > 0 for x in r["gain_moities"])
                              and r["ece_modele"] <= r["ece_naif"] + 0.01)
        res[c] = r
    # calibration lisible 1N2 (tranches de 10 %)
    tranches = {}
    for l in retenu:
        for o in ("1", "N", "2"):
            t = min(int(l["p"][o] * 10), 9)
            v = tranches.setdefault(t, [0, 0.0, 0])
            v[0] += 1
            v[1] += l["p"][o]
            v[2] += 1 if l["r"] == o else 0
    calib = [{"tranche": f"{10 * t}-{10 * t + 10} %", "n": v[0], "annonce": round(100 * v[1] / v[0], 1),
              "realise": round(100 * v[2] / v[0], 1)} for t, v in sorted(tranches.items()) if v[0] >= 30]
    return {"tirs_cadres": tC, "modele_retenu": "C" if tC["retenu"] else "B", "marches": res,
            "calibration_1n2": calib}


def main(argv: list[str]) -> int:
    divs = [a for a in argv if a in CO.DIVS] or list(CO.DIVS)
    sortie_p = os.path.join(ICI, "etude_modele_foot.json")
    doc = {"paquet": 945, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(), "championnats": {}}
    if os.path.exists(sortie_p) and argv and divs != list(CO.DIVS):
        with open(sortie_p, encoding="utf-8") as f:
            doc["championnats"] = json.load(f).get("championnats", {})

    def journal(t):
        print(t, flush=True)

    for div in divs:
        t0 = time.time()
        ch = MO.Championnat(CO.charger(div))
        journal(f"== {div} {CO.DIVS[div]} ({len(ch.j)} matchs)")
        reg = regler(ch, journal)
        jug = juger(ch, reg)
        doc["championnats"][div] = {"nom": CO.DIVS[div], "reglages": reg, **jug,
                                    "duree_s": round(time.time() - t0)}
        pub = [c for c, r in jug["marches"].items() if r["publiable"]]
        journal(f"   modèle {jug['modele_retenu']} ; publiables : {', '.join(pub) or 'aucun'}")
        with open(sortie_p, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
