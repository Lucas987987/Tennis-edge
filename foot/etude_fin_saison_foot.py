#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_fin_saison_foot.py — paquet 1220 (30/12/2026, Lucas : « fais-le »). LES ENJEUX DE FIN DE SAISON : après les
buts (1219), les nuls et les équipes qui n'ont plus rien à jouer. Étude sportive seulement (aucune cote).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul, chaque piste seule (jamais combinées). Tenant : les % publiés (rejeu de production
foot/chaine_foot.py, buts 1219 et nul 1215 compris). Seuls les matchs de mars à mai peuvent changer.
CLASSEMENT au moment du match : points (3 / 1 / 0) des matchs de la saison joués AVANT le jour du match ; matchs restants
R = 2 (n − 1) − joués (n équipes de la saison). Une équipe est « SANS ENJEU » si elle ne peut plus descendre ni monter
dans le haut du tableau : points − points de la 4e équipe en partant du bas > 3 R ET points + 3 R < points de la 6e.
  N. Nul de fin de saison : % de nul décalé de β sur l'échelle logit (domicile / extérieur au prorata) ; β dans
     −0,30 → +0,30 (pas de 0,02).
  E. Enjeu : quand une seule des deux équipes est sans enjeu, ses buts attendus sont multipliés par exp(−κ) et ceux de
     l'autre par exp(+κ) ; κ dans −0,10 → +0,30 (pas de 0,02).
Apprentissage 2011-12 → 2021-22 (rejeu de production), critère : somme des log loss moyennes des pronostics PUBLIÉS du
championnat. JUGEMENT 1 (2022-23 → 2025-26, en deux moitiés) : gain de ce critère ≥ 0,001 sur ≥ 1 000 matchs (tous les
matchs du championnat, ceux hors mars-mai ne changent pas), > 0 dans chaque moitié, ECE 1N2 pas pire de plus de 0,005.
Deux pistes retenues dans un même championnat : la meilleure au jugement 1 seulement. Retenu : appliqué aux % de
production de mars à mai (site et bilan, même chaîne). JUGEMENT 2 : matchs de mars à mai 2027, à partir du 01/06/2027 :
gain du critère > 0, sinon retiré.
Sortie : foot/etude_fin_saison_foot.json.

REMPLACÉE PAR 1221 (30/12/2026, demande de Lucas : refaire avec un vrai minimum de matchs concernés, sans mélanger les
championnats) : foot/etude_enjeux_foot.py décide seul ; la piste Ligue 2 de 1220 (18 matchs concernés) n'est plus appliquée.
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
import etude_nuls_foot as NU  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1220
SORTIE = os.path.join(ICI, "etude_fin_saison_foot.json")
GRILLES = {"N": [round(-0.30 + 0.02 * i, 2) for i in range(31)], "E": [round(-0.10 + 0.02 * i, 2) for i in range(21)]}
MOIS_FIN = (3, 4, 5)
BAS, HAUT = 4, 6
DU, AU, LANCER_LE = dt.date(2027, 3, 1), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def sans_enjeu(pts: dict, equipes, joues: dict) -> set:
    """Les équipes sans enjeu (règle) d'un classement {équipe: points} ; joues = {équipe: matchs joués}."""
    eq = list(equipes)
    n = len(eq)
    if n < HAUT + BAS:
        return set()
    tri = sorted((pts.get(e, 0) for e in eq), reverse=True)
    p_bas, p_haut = tri[n - BAS], tri[HAUT - 1]
    out = set()
    for e in eq:
        R = 2 * (n - 1) - joues.get(e, 0)
        if pts.get(e, 0) - p_bas > 3 * R and pts.get(e, 0) + 3 * R < p_haut:
            out.add(e)
    return out


def enjeux(ch: MO.Championnat) -> dict:
    """{indice de match k: (domicile sans enjeu, extérieur sans enjeu)} pour les matchs de mars à mai."""
    out = {}
    par_saison: dict = {}
    for k in range(len(ch.j)):
        par_saison.setdefault(ch.saison[k], []).append(k)
    for s, ks in par_saison.items():
        ks.sort(key=lambda k: ch.j[k])
        eqs = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        pts, joues = {}, {}
        i = 0
        while i < len(ks):
            jour = ch.j[ks[i]]
            jk = [k for k in ks[i:] if ch.j[k] == jour]
            if dt.date.fromordinal(int(jour)).month in MOIS_FIN:
                se = sans_enjeu(pts, eqs, joues)
                for k in jk:
                    out[k] = (ch.equipes[ch.dom[k]] in se, ch.equipes[ch.ext[k]] in se)
            for k in jk:
                d, e = ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]
                x, y = ch.bd[k], ch.be[k]
                pts[d] = pts.get(d, 0) + (3 if x > y else (1 if x == y else 0))
                pts[e] = pts.get(e, 0) + (3 if y > x else (1 if x == y else 0))
                joues[d], joues[e] = joues.get(d, 0) + 1, joues.get(e, 0) + 1
            i += len(jk)
    return out


def enjeu_match(ch: MO.Championnat, saison: str, jour: dt.date, dom: str, ext: str) -> tuple[bool, bool] | None:
    """Production : (domicile sans enjeu, extérieur sans enjeu) d'un match à venir, classement des matchs de la saison
    joués avant ce jour ; None hors mars-mai."""
    if jour.month not in MOIS_FIN:
        return None
    o = jour.toordinal()
    pts, joues, eqs = {}, {}, set(ch.equipes_saison.get(saison, set()))
    for k in range(len(ch.j)):
        if ch.saison[k] != saison or ch.j[k] >= o:
            continue
        d, e = ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]
        eqs |= {d, e}
        x, y = ch.bd[k], ch.be[k]
        pts[d] = pts.get(d, 0) + (3 if x > y else (1 if x == y else 0))
        pts[e] = pts.get(e, 0) + (3 if y > x else (1 if x == y else 0))
        joues[d], joues[e] = joues.get(d, 0) + 1, joues.get(e, 0) + 1
    se = sans_enjeu(pts, eqs, joues)
    return dom in se, ext in se


def facteurs(piste: str, x: float, se: tuple | None) -> tuple[float, float]:
    if piste != "E" or not x or se is None or se[0] == se[1]:
        return 1.0, 1.0
    return (math.exp(-x), math.exp(x)) if se[0] else (math.exp(x), math.exp(-x))


def probas(l: dict, piste: str, x: float, reg: dict) -> dict:
    if not x or l["mois"] not in MOIS_FIN:
        return l["p_tenant"]
    if piste == "N":
        return NU.appliquer(l["p_tenant"], x)
    fl, fm = facteurs(piste, x, l.get("enjeu"))
    if fl == 1.0 and fm == 1.0:
        return l["p_tenant"]
    return CF.recaler(MO.marches(MO.grille(l["lam"] * fl, l["mu"] * fm, l["rho"])), reg, l["s"])


def tenant(div: str) -> dict:
    return {k: v for k, v in CF.reglages()[div].items() if k != "fin_1220"}


def lignes(div, ch, saisons, reg, E):
    L = CF.rejouer_recale(div, saisons, reg, ch)
    for l in L:
        l["mois"] = dt.date.fromordinal(int(ch.j[l["k"]])).month
        l["p_tenant"] = l["p"]
        l["enjeu"] = E.get(l["k"])
    return L


def juger(L, piste, x, reg, pub):
    P1 = [probas(l, piste, x, reg) for l in L]
    g = np.array([BU.perte(l["p_tenant"], l, pub) - BU.perte(p, l, pub) for p, l in zip(P1, L)])
    mo = [np.array([i for i, l in enumerate(L) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "n_concernes": int(sum(1 for l in L if l["mois"] in MOIS_FIN and (piste == "N" or (l["enjeu"] and l["enjeu"][0] != l["enjeu"][1])))),
         "gain": round(float(g.mean()), 5), "gain_moities": [round(float(g[i].mean()), 5) if len(i) else 0.0 for i in mo],
         "ece_1n2_production": round(BU.ece_1n2([l["p_tenant"] for l in L], L), 4), "ece_1n2_piste": round(BU.ece_1n2(P1, L), 4)}
    d["retenue"] = bool(d["n"] >= BU.N_MIN and d["gain"] >= BU.GAIN_MIN and all(v > 0 for v in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + BU.ECE_TOL)
    return d


def actifs(chemin: str | None = None) -> dict:
    """{div: {'N': β} ou {'E': κ}} retenus (jugement 2 compris s'il a eu lieu). 1221 (étude des enjeux, demande de
    Lucas) REMPLACE 1220 : dès que son fichier existe, 1220 n'est plus appliqué nulle part."""
    if chemin is None and os.path.exists(os.path.join(ICI, "etude_enjeux_foot.json")):
        return {}
    chemin = chemin or SORTIE
    try:
        X = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ret = {d: dict(v) for d, v in (X.get("retenus") or {}).items()}
    try:
        S = json.load(open(chemin.replace(".json", "_suite.json"), encoding="utf-8"))
        if S.get("juge"):
            ret = {d: v for d, v in ret.items() if any(f"{d}_{p}" in (S.get("retenus") or []) for p in v)}
    except (OSError, ValueError):
        pass
    return ret


def appliquer(p: dict, lam: float, mu: float, rho: float, mois: int, enjeu, pistes: dict, reg: dict, saison=None) -> tuple:
    """Production : (λ, μ, %) d'un match après la piste retenue du championnat (p = % déjà recalés du tenant)."""
    if mois not in MOIS_FIN or not pistes:
        return lam, mu, p
    for piste, x in pistes.items():
        if piste == "N":
            p = NU.appliquer(p, x)
        else:
            fl, fm = facteurs("E", x, enjeu)
            if (fl, fm) != (1.0, 1.0):
                lam, mu = lam * fl, mu * fm
                p = CF.recaler(MO.marches(MO.grille(lam, mu, rho)), reg, saison)
    return lam, mu, p


def etude(journal=print) -> dict:
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {}, "retenus": {}}
    for div in CO.DIVS:
        reg = tenant(div)
        pub = list(reg["publiables"])
        ch = MO.Championnat(CO.charger(div))
        E = enjeux(ch)
        A = lignes(div, ch, E5.APPRENTISSAGE, reg, E)
        J = lignes(div, ch, E5.JUGEMENT, reg, E)
        Af = [l for l in A if l["mois"] in MOIS_FIN]
        out = {"publies": pub, "matchs_sans_enjeu_jugement": sum(1 for l in J if l["enjeu"] and any(l["enjeu"]))}
        for piste, G in GRILLES.items():
            base = sum(BU.perte(l["p_tenant"], l, pub) for l in Af)
            crit = {x: sum(BU.perte(probas(l, piste, x, reg), l, pub) for l in Af) - base for x in G}
            x = min(G, key=lambda v: (round(crit[v], 9), abs(v)))
            v = juger(J, piste, x, reg, pub)
            v["parametre"] = x
            out[piste] = v
            if v["retenue"] and x:
                res["retenus"].setdefault(div, {})[piste] = x
            journal(f"1220 {div} {piste} : {x:+.2f} · gain {v['gain']} · {'retenue' if v['retenue'] else 'non'}")
        res["championnats"][div] = out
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
        L = [l for l in lignes(div, ch, saisons, reg, enjeux(ch)) if DU <= dt.date.fromordinal(int(ch.j[l["k"]])) <= AU]
        for piste, x in v.items():
            if not juger_:
                res["jugement_2"][f"{div}_{piste}"] = {"n_a_ce_jour": len(L)}
                continue
            g = float(np.mean([BU.perte(l["p_tenant"], l, reg["publiables"]) - BU.perte(probas(l, piste, x, reg), l, reg["publiables"])
                               for l in L])) if L else 0.0
            ok = bool(L and g > 0)
            res["jugement_2"][f"{div}_{piste}"] = {"n": len(L), "gain": round(g, 5), "retenu": ok}
            if ok:
                res["retenus"].append(f"{div}_{piste}")
    journal(f"1220 jugement 2 : {res['retenus'] or 'aucun'}")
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
