#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_coupe_repos_foot.py — paquet 1240 (31/12/2026, Lucas : « fais tout »). LE MATCH DE COUPE D'EUROPE DANS LES
JAMBES : une équipe qui rejoue en championnat au plus 3 jours après un match de Ligue des champions, de Ligue Europa ou
de Conference League, contre un adversaire plus reposé. L'étude 1223 ne connaissait que le calendrier du championnat ;
ici, les matchs de coupe (ESPN, collectés depuis 2011-12, noms reconnus par la règle de foot/coupes_foot.py) entrent dans
le repos. Étude sportive seulement (aucune cote).

Avant d'écrire cette règle, seul le NOMBRE de matchs concernés a été compté (aucun %, aucun résultat) — apprentissage
2011-22 / jugement 2022-26 : Ligue 1 311 / 145, Premier League 366 / 181, Bundesliga 369 / 162, Serie A 254 / 119,
Liga 417 / 144, Ligue 2 0 / 0, Championship 12 / 0.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Les 7 championnats, chacun jugé seul. Tenant : les % publiés (rejeu de production foot/chaine_foot.py, réglages de
production). Repos d'une équipe = jours depuis son dernier match, championnat OU coupe d'Europe (tours principaux de
la Ligue des champions, de la Ligue Europa et de la Conference League, matchs joués avant le jour du match, même
saison). Match CONCERNÉ : une seule des deux équipes a un repos de 1 à 3 jours ET son dernier match était un match de
coupe d'Europe ; l'autre a plus de 3 jours ; hors premier match de la saison de l'une des deux (les matchs où le repos
court vient du seul championnat sont ceux de l'étude 1223, déjà jugés : ils ne sont pas rejugés ici). Piste : les buts
attendus de l'équipe au repos court sont multipliés par exp(−κ), ceux de l'autre par exp(+κ) ; κ dans −0,10 → +0,30
(pas de 0,02), appris sur 2011-12 → 2021-22 (matchs concernés, rejeu de production), critère : somme des log loss
moyennes des pronostics PUBLIÉS.
JUGEMENT 1 (2022-23 → 2025-26) : NON JUGEABLE si moins de 100 matchs concernés ; sinon RETENU si le gain du critère sur
les matchs concernés est ≥ 0,01 ET z > 2 (match par match) ET > 0 dans chaque moitié (2022-24, 2024-26) ET l'ECE 1N2 de
tout le championnat n'est pas pire de plus de 0,005. Retenu : appliqué aux % de production (site et bilan, même chaîne).
JUGEMENT 2 : matchs du 31/12/2026 au 31/05/2027, à partir du 01/06/2027 : gain sur les matchs concernés > 0, sinon retiré.
Sortie : foot/etude_coupe_repos_foot.json.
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
import coupes_foot as CP  # noqa: E402
import etude_buts_foot as BU  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1240
SORTIE = os.path.join(ICI, "etude_coupe_repos_foot.json")
GRILLE = [round(-0.10 + 0.02 * i, 2) for i in range(21)]
COURT = 3
COUPES = ("CL", "EL", "ECL")
N_CONCERNES_MIN, GAIN_MIN = 100, 0.01
DU, AU, LANCER_LE = dt.date(2026, 12, 31), dt.date(2027, 5, 31), dt.date(2027, 6, 1)


def matchs_coupe(doc_coupes: dict, coupes=COUPES) -> list[tuple[int, str, str, str]]:
    """[(jour ordinal, saison, nom ESPN domicile, nom ESPN extérieur)] des matchs de coupe joués."""
    out = []
    for c in coupes:
        for _id, m in sorted(((doc_coupes or {}).get("matchs", {}).get(c) or {}).items()):
            if not isinstance(m, (list, tuple)) or len(m) < 6 or m[5] != "post":
                continue
            jour = str(m[0])[:10]
            try:
                out.append((MO.jour(jour), CP.saison_du(jour), str(m[1]), str(m[2])))
            except ValueError:
                continue
    return sorted(out)


def calendrier_coupe(div: str, ch: MO.Championnat, coupes_l: list, noms: dict, champs: dict) -> dict:
    """{(saison, nom football-data): [jours ordinaux des matchs de coupe]} pour les équipes de CE championnat.
    champs = {div: Championnat} (la reconnaissance compare aux équipes de tous les championnats, règle 966)."""
    cache, out = {}, {}
    for o, s, a, b in coupes_l:
        for nom in (a, b):
            k = (nom, s)
            if k not in cache:
                cache[k] = CP.reconnaitre(nom, noms, {d: c.equipes_saison.get(s, set()) for d, c in champs.items()})
            r = cache[k]
            if r and r[0] == div:
                out.setdefault((s, r[1]), []).append(o)
    return {k: sorted(v) for k, v in out.items()}


def repos(ch: MO.Championnat, cal: dict) -> dict:
    """{k: (repos dom, repos ext, coupe dom, coupe ext)} — repos en jours (None : premier match de la saison), coupe =
    le dernier match de l'équipe était un match de coupe d'Europe."""
    out, last = {}, {}
    for k in sorted(range(len(ch.j)), key=lambda k: ch.j[k]):
        s, o, R = ch.saison[k], int(ch.j[k]), []
        for t in (ch.dom[k], ch.ext[k]):
            ll = last.get((s, t))
            cu = max((x for x in cal.get((s, ch.equipes[t]), ()) if x < o), default=None)
            if ll is None:
                R.append((None, False))
                continue
            der = max(ll, cu) if cu is not None else ll
            R.append((o - der, cu is not None and cu > ll))
        out[k] = (R[0][0], R[1][0], R[0][1], R[1][1])
        last[(s, ch.dom[k])] = last[(s, ch.ext[k])] = o
    return out


def concerne(r) -> bool:
    if r is None or r[0] is None or r[1] is None or min(r[0], r[1]) <= 0:
        return False
    court = (r[0] <= COURT, r[1] <= COURT)
    if court[0] == court[1]:
        return False
    return bool(r[2] if court[0] else r[3])


def facteurs(x: float, r) -> tuple[float, float]:
    if not x or not concerne(r):
        return 1.0, 1.0
    return (math.exp(-x), math.exp(x)) if r[0] <= COURT else (math.exp(x), math.exp(-x))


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


def _donnees():
    import espn_foot as ES
    champs = {d: MO.Championnat(CO.charger(d)) for d in CO.DIVS}
    return champs, ES.charger_noms(), matchs_coupe(ES.charger_coupes())


def etude(journal=print) -> dict:
    res = {"paquet": PAQUET, "genere_le": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "regle": "RÈGLE" + __doc__.split("RÈGLE", 1)[1].split("Sortie :")[0].rstrip(), "championnats": {}, "retenus": {}}
    champs, noms, coupes_l = _donnees()
    for div in CO.DIVS:
        reg = CF.reglages()[div]
        pub = list(reg["publiables"])
        ch = champs[div]
        Rp = repos(ch, calendrier_coupe(div, ch, coupes_l, noms, champs))
        A = [l for l in lignes(div, ch, E5.APPRENTISSAGE, reg, Rp) if concerne(l["repos"])]
        J = lignes(div, ch, E5.JUGEMENT, reg, Rp)
        crit = {x: sum(BU.perte(probas(l, x, reg), l, pub) for l in A) for x in GRILLE}
        x = min(GRILLE, key=lambda v: (round(crit[v], 9), abs(v)))
        v = juger(J, x, reg, pub)
        v["n_concernes_apprentissage"] = len(A)
        res["championnats"][div] = v
        if v["retenue"]:
            res["retenus"][div] = x
        journal(f"1240 {div} : κ {x:+.2f} · concernés {v['n_concernes']} · "
                f"{'retenue' if v['retenue'] else ('non jugeable' if not v['jugeable'] else 'non')}")
    return res


def etude_suite(juger_: bool, aujourdhui: dt.date | None = None, journal=print) -> dict:
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-06-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding="utf-8"))
    res = {"paquet": PAQUET, "juge": bool(juger_), "jugement_2": {}, "retenus": []}
    if not (X.get("retenus") or {}):
        journal("1240 jugement 2 : rien à juger")
        return res
    champs, noms, coupes_l = _donnees()
    for div, x in (X.get("retenus") or {}).items():
        reg = CF.reglages()[div]
        ch = champs[div]
        saisons = sorted({ch.saison[k] for k in range(len(ch.j)) if DU <= dt.date.fromordinal(int(ch.j[k])) <= AU})
        Rp = repos(ch, calendrier_coupe(div, ch, coupes_l, noms, champs))
        L = [l for l in lignes(div, ch, saisons, reg, Rp)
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
    journal(f"1240 jugement 2 : {res['retenus'] or 'aucun'}")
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
