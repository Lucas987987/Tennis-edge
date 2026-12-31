#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_enjeux_foot.py — paquet 1221 (30/12/2026, Lucas : « fais-le mais il ne faut pas mélanger les
championnats »). LES ENJEUX DE FIN DE SAISON, deuxième version, avec un vrai minimum de matchs concernés. L'étude 1220
(équipe « sans enjeu » au sens strict) n'avait que 18 à 60 matchs concernés par championnat sur 2022-26 ; la Ligue 2
était passée sur 18 matchs seulement. Ici : une définition plus large (équipe PRATIQUEMENT fixée sur son sort), chaque
championnat seul, et un minimum de matchs concernés. 1221 REMPLACE 1220 (demande de Lucas) : 1220 est retiré partout,
ce verdict décide seul.

Avant d'écrire cette règle, seul le NOMBRE de matchs concernés a été compté (aucun %, aucun résultat) : avec la marge
« 1 point par match restant », de 58 (Ligue 2) à 154 (Championship) matchs sur 2022-26.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul (jamais mélangés). Tenant : les % publiés (rejeu de production foot/chaine_foot.py,
nul 1215 et buts 1219 compris, SANS 1220). Seuls les matchs de mars à mai peuvent changer.
Classement au moment du match : points des matchs de la saison joués avant le jour du match ; R = matchs restants de
l'équipe. Une équipe est « SANS ENJEU » si points − points de la 4e en partant du bas > R ET points + R < points de la 6e
(il lui faudrait plus d'un point par match restant pour changer de zone). Piste : quand une seule des deux équipes est sans
enjeu, ses buts attendus sont multipliés par exp(−κ) et ceux de l'autre par exp(+κ) ; κ dans −0,10 → +0,50 (pas de 0,02),
appris sur 2011-12 → 2021-22 (rejeu de production), critère : somme des log loss moyennes des pronostics PUBLIÉS.
JUGEMENT 1 (2022-23 → 2025-26) : NON JUGEABLE si moins de 80 matchs concernés ; sinon RETENU si le gain du critère sur
les matchs CONCERNÉS est ≥ 0,01 ET z > 2 (match par match) ET > 0 dans chaque moitié (2022-24, 2024-26) ET l'ECE 1N2 de
tout le championnat n'est pas pire de plus de 0,005. Retenu : appliqué aux % de production de mars à mai (site et bilan,
même chaîne). JUGEMENT 2 : matchs de mars à mai 2027, à partir du 01/06/2027 : gain sur les matchs concernés > 0, sinon
retiré.
Sortie : foot/etude_enjeux_foot.json.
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

PAQUET = 1221
SORTIE = os.path.join(ICI, "etude_enjeux_foot.json")
GRILLE = [round(-0.10 + 0.02 * i, 2) for i in range(31)]
MOIS_FIN = (3, 4, 5)
BAS, HAUT, MARGE = 4, 6, 1
N_CONCERNES_MIN, GAIN_MIN = 80, 0.01
DU, AU, LANCER_LE = dt.date(2027, 3, 1), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def sans_enjeu(pts: dict, equipes, joues: dict) -> set:
    eq = list(equipes)
    n = len(eq)
    if n < HAUT + BAS:
        return set()
    tri = sorted((pts.get(e, 0) for e in eq), reverse=True)
    p_bas, p_haut = tri[n - BAS], tri[HAUT - 1]
    out = set()
    for e in eq:
        R = 2 * (n - 1) - joues.get(e, 0)
        if pts.get(e, 0) - p_bas > MARGE * R and pts.get(e, 0) + MARGE * R < p_haut:
            out.add(e)
    return out


def _resultat(pts, joues, d, e, x, y):
    pts[d] = pts.get(d, 0) + (3 if x > y else (1 if x == y else 0))
    pts[e] = pts.get(e, 0) + (3 if y > x else (1 if x == y else 0))
    joues[d], joues[e] = joues.get(d, 0) + 1, joues.get(e, 0) + 1


def enjeux(ch: MO.Championnat) -> dict:
    """{k: (domicile sans enjeu, extérieur sans enjeu)} pour les matchs de mars à mai (classement avant le jour)."""
    out, par = {}, {}
    for k in range(len(ch.j)):
        par.setdefault(ch.saison[k], []).append(k)
    for s, ks in par.items():
        ks.sort(key=lambda k: ch.j[k])
        eqs = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        pts, joues, i = {}, {}, 0
        while i < len(ks):
            jour = ch.j[ks[i]]
            jk = [k for k in ks[i:] if ch.j[k] == jour]
            if dt.date.fromordinal(int(jour)).month in MOIS_FIN:
                se = sans_enjeu(pts, eqs, joues)
                for k in jk:
                    out[k] = (ch.equipes[ch.dom[k]] in se, ch.equipes[ch.ext[k]] in se)
            for k in jk:
                _resultat(pts, joues, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]], ch.bd[k], ch.be[k])
            i += len(jk)
    return out


def enjeu_match(ch: MO.Championnat, saison: str, jour: dt.date, dom: str, ext: str):
    """Production : (domicile sans enjeu, extérieur sans enjeu) d'un match à venir ; None hors mars-mai."""
    if jour.month not in MOIS_FIN:
        return None
    o = jour.toordinal()
    pts, joues, eqs = {}, {}, set(ch.equipes_saison.get(saison, set()))
    for k in range(len(ch.j)):
        if ch.saison[k] == saison and ch.j[k] < o:
            d, e = ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]
            eqs |= {d, e}
            _resultat(pts, joues, d, e, ch.bd[k], ch.be[k])
    se = sans_enjeu(pts, eqs, joues)
    return dom in se, ext in se


def concerne(enjeu) -> bool:
    return enjeu is not None and enjeu[0] != enjeu[1]


def facteurs(x: float, enjeu) -> tuple[float, float]:
    if not x or not concerne(enjeu):
        return 1.0, 1.0
    return (math.exp(-x), math.exp(x)) if enjeu[0] else (math.exp(x), math.exp(-x))


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k not in ("fin_1220", "enjeux_1221")}


def lignes(div, ch, saisons, reg, E):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["mois"] = dt.date.fromordinal(int(ch.j[l["k"]])).month
        l["enjeu"] = E.get(l["k"]) if l["mois"] in MOIS_FIN else None
    return L


def probas(l: dict, x: float, reg: dict) -> dict:
    fl, fm = facteurs(x, l["enjeu"])
    if (fl, fm) == (1.0, 1.0):
        return l["p"]
    return CF.recaler(MO.marches(MO.grille(l["lam"] * fl, l["mu"] * fm, l["rho"])), reg, l["s"])


def juger(L, x, reg, pub):
    C = [l for l in L if concerne(l["enjeu"])]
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
              "gain_championnat": round(float(g.sum()) / len(L), 5),
              "ece_1n2_production": round(BU.ece_1n2([l["p"] for l in L], L), 4), "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4)})
    d["retenue"] = bool(x and d["gain_concernes"] >= GAIN_MIN and d["z"] > 2 and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
    """{div: κ} retenus (jugement 2 compris s'il a eu lieu) ; {} sinon."""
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
        E = enjeux(ch)
        A = [l for l in lignes(div, ch, E5.APPRENTISSAGE, reg, E) if concerne(l["enjeu"])]
        J = lignes(div, ch, E5.JUGEMENT, reg, E)
        crit = {x: sum(BU.perte(probas(l, x, reg), l, pub) for l in A) for x in GRILLE}
        x = min(GRILLE, key=lambda v: (round(crit[v], 9), abs(v)))
        v = juger(J, x, reg, pub)
        v["n_concernes_apprentissage"] = len(A)
        res["championnats"][div] = v
        if v["retenue"]:
            res["retenus"][div] = x
        journal(f"1221 {div} : κ {x:+.2f} · concernés {v['n_concernes']} · {'retenue' if v['retenue'] else ('non jugeable' if not v['jugeable'] else 'non')}")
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
        L = [l for l in lignes(div, ch, saisons, reg, enjeux(ch))
             if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU and concerne(l["enjeu"])]
        if not juger_:
            res["jugement_2"][div] = {"n_a_ce_jour": len(L)}
            continue
        pub = reg["publiables"]
        g = float(np.mean([BU.perte(l["p"], l, pub) - BU.perte(probas(l, x, reg), l, pub) for l in L])) if L else 0.0
        ok = bool(L and g > 0)
        res["jugement_2"][div] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
        if ok:
            res["retenus"].append(div)
    journal(f"1221 jugement 2 : {res['retenus'] or 'aucun'}")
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
