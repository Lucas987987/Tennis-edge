#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_repos_foot.py — paquet 1223 (31/12/2026, Lucas : « lance tout »). LES MATCHS RAPPROCHÉS : une équipe qui
rejoue au plus 3 jours après son dernier match de championnat, contre un adversaire plus reposé. Seul le calendrier du
championnat est connu (les coupes n'y sont pas). Étude sportive seulement (aucune cote).

Avant d'écrire cette règle, seul le NOMBRE de matchs concernés a été compté (aucun %, aucun résultat), sur 2022-26 :
Ligue 1 38, Premier League 165, Bundesliga 51, Serie A 56, Liga 142, Ligue 2 23, Championship 307.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py). Repos d'une
équipe = jours depuis son dernier match de championnat de la base. Match CONCERNÉ : une seule des deux équipes a un repos
de 3 jours ou moins (l'autre plus de 3), hors premier match de la saison. Piste : les buts attendus de l'équipe au repos
court sont multipliés par exp(−κ), ceux de l'autre par exp(+κ) ; κ dans −0,10 → +0,30 (pas de 0,02), appris sur
2011-12 → 2021-22 (matchs concernés, rejeu de production), critère : somme des log loss moyennes des pronostics PUBLIÉS.
JUGEMENT 1 (2022-23 → 2025-26) : NON JUGEABLE si moins de 100 matchs concernés ; sinon RETENU si le gain du critère sur
les matchs concernés est ≥ 0,01 ET z > 2 (match par match) ET > 0 dans chaque moitié (2022-24, 2024-26) ET l'ECE 1N2 de
tout le championnat n'est pas pire de plus de 0,005. Retenu : appliqué aux % de production (site et bilan, même chaîne).
JUGEMENT 2 : matchs du 31/12/2026 au 31/05/2027, à partir du 01/06/2027 : gain sur les matchs concernés > 0, sinon retiré.
Sortie : foot/etude_repos_foot.json.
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

PAQUET = 1223
SORTIE = os.path.join(ICI, "etude_repos_foot.json")
GRILLE = [round(-0.10 + 0.02 * i, 2) for i in range(21)]
COURT = 3
N_CONCERNES_MIN, GAIN_MIN = 100, 0.01
DU, AU, LANCER_LE = dt.date(2026, 12, 31), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def repos(ch: MO.Championnat) -> dict:
    """{k: (repos domicile, repos extérieur)} en jours (None : premier match de la saison pour l'équipe)."""
    out, last = {}, {}
    for k in sorted(range(len(ch.j)), key=lambda k: ch.j[k]):
        a, b, s = ch.dom[k], ch.ext[k], ch.saison[k]
        ra = ch.j[k] - last[(s, a)] if (s, a) in last else None
        rb = ch.j[k] - last[(s, b)] if (s, b) in last else None
        out[k] = (ra, rb)
        last[(s, a)] = last[(s, b)] = ch.j[k]
    return out


def repos_match(ch: MO.Championnat, saison: str, jour: dt.date, dom: str, ext: str) -> tuple:
    """Production : (repos domicile, repos extérieur) d'un match à venir, d'après les matchs de la saison avant ce jour."""
    o, der = jour.toordinal(), {}
    for k in range(len(ch.j)):
        if ch.saison[k] == saison and ch.j[k] < o:
            for t in (ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]):
                der[t] = max(der.get(t, 0), ch.j[k])
    return tuple((o - der[t]) if t in der else None for t in (dom, ext))


def concerne(r) -> bool:
    if r is None or r[0] is None or r[1] is None or min(r) <= 0:
        return False
    return (r[0] <= COURT) != (r[1] <= COURT)


def facteurs(x: float, r) -> tuple[float, float]:
    if not x or not concerne(r):
        return 1.0, 1.0
    return (math.exp(-x), math.exp(x)) if r[0] <= COURT else (math.exp(x), math.exp(-x))


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "repos_1223"}


def probas(l: dict, x: float, reg: dict) -> dict:
    fl, fm = facteurs(x, l["repos"])
    if (fl, fm) == (1.0, 1.0):
        return l["p"]
    return CF.recaler(MO.marches(MO.grille(l["lam"] * fl, l["mu"] * fm, l["rho"])), reg, l["s"])


def lignes(div, ch, saisons, reg, Rp):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["repos"] = Rp.get(l["k"])
    return L


def juger(L, x, reg, pub):
    C = [l for l in L if concerne(l["repos"])]
    d = {"n_concernes": len(C), "parametre": x}
    if len(C) < N_CONCERNES_MIN:
        d.update({"jugeable": False, "retenue": False})
        return d
    g = np.array([BU.perte(l["p"], l, pub) - BU.perte(probas(l, x, reg), l, pub) for l in C])
    mo = [np.array([i for i, l in enumerate(C) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    sd = float(g.std(ddof=1)) if len(g) > 1 else 0.0
    P1 = [probas(l, x, reg) for l in L]
    d.update({"jugeable": True, "gain_concernes": round(float(g.mean()), 5),
              "z": round(float(g.mean()) / (sd / math.sqrt(len(g))), 1) if sd > 0 else 0.0,
              "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
              "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4), "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4)})
    d["retenue"] = bool(x and d["gain_concernes"] >= GAIN_MIN and d["z"] > 2 and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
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
        Rp = repos(ch)
        A = [l for l in lignes(div, ch, E5.APPRENTISSAGE, reg, Rp) if concerne(l["repos"])]
        J = lignes(div, ch, E5.JUGEMENT, reg, Rp)
        crit = {x: sum(BU.perte(probas(l, x, reg), l, pub) for l in A) for x in GRILLE}
        x = min(GRILLE, key=lambda v: (round(crit[v], 9), abs(v)))
        v = juger(J, x, reg, pub)
        v["n_concernes_apprentissage"] = len(A)
        res["championnats"][div] = v
        if v["retenue"]:
            res["retenus"][div] = x
        journal(f"1223 {div} : κ {x:+.2f} · concernés {v['n_concernes']} · "
                f"{'retenue' if v['retenue'] else ('non jugeable' if not v['jugeable'] else 'non')}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    for div, x in (X.get("retenus") or {}).items():
        reg = tenant(div)
        ch = MO.Championnat(CO.charger(div))
        saisons = sorted({ch.saison[k] for k in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[k])) <= AU})
        L = [l for l in lignes(div, ch, saisons, reg, repos(ch))
             if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU and concerne(l["repos"])]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        pub = reg["publiables"]
        g = float(np.mean([BU.perte(l["p"], l, pub) - BU.perte(probas(l, x, reg), l, pub) for l in L])) if L else 0.0
        ok = bool(L and g > 0)
        res["jugement_2"][div] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
        if ok:
            res["retenus"].append(div)
    journal(f"1223 jugement 2 : {res['retenus'] or 'aucun'}")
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
