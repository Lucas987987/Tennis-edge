#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_ameliorations_foot.py — paquet 956 : trois pistes pour améliorer l'algo foot, jugées une à une.

RÈGLE (écrite le 13/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite)

Données : celles de l'étude 945 (7 championnats, saisons 2010-11 → 2025-26, aucune cote). Rejeu « comme en
production » : chaque lundi, le modèle est réajusté sur les matchs joués avant ce lundi puis prédit la semaine.

0. Référence = le modèle de production actuel de chaque championnat : réglages gelés de l'étude 945 (ξ, pénalité,
   δ, modèle B ou C), puis recalage gelé de l'étude 946 appliqué aux seuls marchés où il a été retenu
   (etude_recalage_foot.recaler). Les pistes passent par la même chaîne : mêmes réglages, même recalage gelé
   (ni les réglages ni le recalage ne sont réappris).
1. Apprentissage : prédictions des saisons 2011-12 → 2021-22. Tout ce qu'une piste apprend (réglage ou
   coefficient) l'est sur ce bloc seul. Critère d'apprentissage : somme des log loss moyennes 1N2 + plus/moins
   2,5 + les deux marquent, après recalage gelé.
2. Les trois pistes, chacune seule (jamais combinées), définies ici une fois pour toutes :
   A. Promus / relégués : une équipe absente du championnat la saison passée mais présente la saison passée
      dans l'autre division des données (Ligue 2 → Ligue 1, Championship → Premier League ; en sens inverse
      les relégués de Ligue 1 en Ligue 2 et de Premier League en Championship) part d'un a priori
      (attaque et défense) = κ · sa force dans l'autre division + décalage, au lieu de −δ. Sa force dans l'autre
      division = attaque et défense du modèle de production de cette division (ses réglages gelés), ajusté sur les
      matchs joués avant le premier match de la saison (dans l'une ou l'autre division), centrées sur la moyenne
      des équipes de cette division la saison passée. Les autres nouveaux venus (montés d'une division absente
      des données) gardent −δ. κ parmi {0,5 ; 0,75 ; 1} et |décalage| parmi {0,1 ; 0,25 ; 0,4 ; 0,55 ; 0,7}
      (négatif pour un promu, positif pour un relégué), choisis par le critère d'apprentissage.
      Bundesliga, Serie A, Liga : pas de division inférieure dans les données → piste A NON APPLICABLE.
   B. Avantage du terrain par équipe : un terme η[équipe à domicile] ajouté à log λ et retiré de log μ, ramené
      vers 0 par une pénalité L2 choisie parmi {25 ; 50 ; 100 ; 200 ; 400} par le critère d'apprentissage.
   C. Repos : jours depuis le dernier match de championnat de chaque équipe (les coupes ne sont pas dans les
      données). Deux variables par match : court(dom) − court(ext) et long(dom) − long(ext), où court = repos
      ≤ 4 jours et long = repos de 9 à 30 jours (au-delà ou sans match avant : 0). Effet β · x ajouté à log λ
      et retiré de log μ. Les deux coefficients β sont appris par maximum de vraisemblance de Poisson sur les
      buts réels de l'apprentissage, à partir des λ, μ du rejeu de production, puis gelés et utilisés dans
      l'ajustement comme dans la prédiction.
   Le réglage choisi à l'apprentissage est jugé tel quel, même s'il n'y bat pas la production.
3. Jugement UNIQUE : saisons 2022-23 → 2025-26, en deux moitiés (2022-24 et 2024-26).
4. Une piste est RETENUE dans un championnat si, par rapport à la référence (point 0), la somme des gains de
   log loss (1N2 + plus/moins 2,5 + les deux marquent) est ≥ 0,001 sur ≥ 1 000 matchs jugés, > 0 dans chaque
   moitié, et si l'ECE 1N2 de la piste n'est pas pire que celle de la référence de plus de 0,005.
5. Chaque championnat et chaque piste sont jugés indépendamment. Une piste retenue ne change rien en production
   avant un paquet qui la branche ; les marchés publiables ne sont pas rejugés ici.

Sortie : foot/etude_ameliorations_foot.json (aucun nom d'équipe, aucune cote).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import modele_foot_v2 as V2  # noqa: E402

AUTRE_DIVISION = {"F1": ("F2", -1), "E0": ("E1", -1), "F2": ("F1", 1), "E1": ("E0", 1)}   # (division, signe)
GRILLE_KAPPA = (0.5, 0.75, 1.0)
GRILLE_DECALAGE = (0.1, 0.25, 0.4, 0.55, 0.7)
GRILLE_TERRAIN = (25.0, 50.0, 100.0, 200.0, 400.0)
TROIS = ("1n2", "plus2.5", "btts")
GAIN_MIN, N_MIN, ECE_TOL = 0.001, 1000, 0.005


def reglages_production() -> dict:
    """Réglages gelés (945) + recalage gelé (946), comme previsions_foot.reglages()."""
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        e5 = json.load(f)["championnats"]
    with open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8") as f:
        e6 = json.load(f)["championnats"]
    out = {}
    for div, v in e5.items():
        r, rc = v["reglages"], e6[div]
        out[div] = {"xi": r["xi"], "pen": r["pen"], "delta": r["delta"],
                    "w": r["w_C"] if v["modele_retenu"] == "C" else 0.0, "modele": v["modele_retenu"],
                    "recalage": rc["recalage"], "recales": set(rc["recalage_retenu"])}
    return out


def rejouer(ch: MO.Championnat, saisons: list[str], reg: dict, priors_saison: dict | None = None,
            pen_terrain: float | None = None, repos=None) -> list[dict]:
    """Même rejeu hebdomadaire que etude_modele_foot.rejouer, avec les options de modele_foot_v2.
    priors_saison : {saison: {nom: (a priori attaque, a priori défense)}} ; repos : (β, x)."""
    garde = set(saisons)
    groupes: dict[int, list[int]] = {}
    for k in range(len(ch.j)):
        if ch.saison[k] in garde:
            groupes.setdefault(E5.lundi(int(ch.j[k])), []).append(k)
    sortie, init = [], None
    for coupure in sorted(groupes):
        ks = groupes[coupure]
        s = ch.saison[ks[0]]
        promus = ch.promus(s)
        noms = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        par = V2.ajuster_v2(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus, init=init,
                            a_predire=noms, priors=(priors_saison or {}).get(s), pen_terrain=pen_terrain,
                            repos=repos)
        if par is None:
            continue
        init = par
        for k in ks:
            xr = repos[1][k] if repos is not None else None
            lam, mu = V2.buts_attendus_v2(par, ch, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]], xr)
            mk = MO.marches(MO.grille(lam, mu, par["rho"]))
            x, y = ch.bd[k], ch.be[k]
            sortie.append({"s": s, "k": k, "lam": lam, "mu": mu, "p": mk,
                           "r": "1" if x > y else ("N" if x == y else "2"),
                           "tot": x + y, "btts": bool(x > 0 and y > 0)})
    return sortie


def recaler(lignes: list[dict], reg: dict) -> list[dict]:
    return [RC.recaler(l, reg["recalage"], reg["recales"]) for l in lignes]


def pertes3(lignes: list[dict]) -> dict:
    """Log loss par match de chacun des trois marchés jugés (modèle seul, pas de naïf ici)."""
    out = {}
    for c in TROIS:
        if c == "1n2":
            out[c] = np.array([-np.log(max(l["p"][l["r"]], E5.EPS)) for l in lignes])
        elif c == "btts":
            out[c] = np.array([E5._ll_bin(l["p"]["btts"], l["btts"]) for l in lignes])
        else:
            out[c] = np.array([E5._ll_bin(l["p"]["plus"][2.5], l["tot"] > 2.5) for l in lignes])
    return out


def critere(lignes: list[dict]) -> float:
    return float(sum(v.mean() for v in pertes3(lignes).values()))


def ece_1n2(lignes: list[dict]) -> float:
    return E5.ece(lignes, "1n2")


def juger(prod: list[dict], piste: list[dict], concernes: np.ndarray | None = None) -> dict:
    """Règle 4 : piste contre production, lignes déjà recalées, dans le même ordre."""
    assert [l["k"] for l in prod] == [l["k"] for l in piste]
    pp, pq = pertes3(prod), pertes3(piste)
    g = sum(pp[c] - pq[c] for c in TROIS)
    moities = [np.array([i for i, l in enumerate(prod) if l["s"] in m], dtype=int) for m in E5.MOITIES]
    d = {"n": int(len(g)), "gain": round(float(g.mean()), 5),
         "gain_moities": [round(float(g[i].mean()), 5) for i in moities],
         "gain_par_marche": {c: round(float((pp[c] - pq[c]).mean()), 5) for c in TROIS},
         "ece_1n2_production": round(ece_1n2(prod), 4), "ece_1n2_piste": round(ece_1n2(piste), 4)}
    if concernes is not None:
        d["n_matchs_concernes"] = int(concernes.sum())
        d["gain_matchs_concernes"] = round(float(g[concernes].mean()), 5) if concernes.any() else None
    d["retenue"] = bool(d["n"] >= N_MIN and d["gain"] >= GAIN_MIN and all(x > 0 for x in d["gain_moities"])
                        and d["ece_1n2_piste"] <= d["ece_1n2_production"] + ECE_TOL)
    return d


# ---------------------------------------------------------------- piste A

def forces_par_saison(ch: MO.Championnat, autre: MO.Championnat, reg_autre: dict, saisons: list[str]) -> dict:
    """{saison: {nom: (attaque, défense)}} : forces dans l'autre division avant le premier match de la saison."""
    out = {}
    for s in saisons:
        debuts = [int(c.j[k]) for c in (ch, autre) for k in range(len(c.j)) if c.saison[k] == s]
        if not debuts:
            continue
        out[s] = V2.forces_division(autre, min(debuts), reg_autre["xi"], reg_autre["pen"], reg_autre["delta"],
                                    reg_autre["w"], MO.saison_precedente(s))
    return out


def priors_par_saison(ch: MO.Championnat, forces: dict, kappa: float, decalage: float) -> dict:
    return {s: V2.priors_autre_division(ch.promus(s), f, kappa, decalage) for s, f in forces.items()}


def concernes_A(ch: MO.Championnat, lignes: list[dict], priors: dict) -> np.ndarray:
    return np.array([ch.equipes[ch.dom[l["k"]]] in priors.get(l["s"], {})
                     or ch.equipes[ch.ext[l["k"]]] in priors.get(l["s"], {}) for l in lignes], dtype=bool)


def piste_A(div, ch, regs, app_prod, jug_prod, journal) -> dict:
    if div not in AUTRE_DIVISION:
        return {"applicable": False, "retenue": False,
                "motif": "pas de division inférieure (ni supérieure) de ce championnat dans les données"}
    reg = regs[div]
    od, signe = AUTRE_DIVISION[div]
    autre = MO.Championnat(CO.charger(od))
    forces = forces_par_saison(ch, autre, regs[od], E5.APPRENTISSAGE + E5.JUGEMENT)
    base = critere(app_prod)
    essais = []
    for kappa in GRILLE_KAPPA:
        for dec in GRILLE_DECALAGE:
            pr = priors_par_saison(ch, forces, kappa, signe * dec)
            cr = critere(recaler(rejouer(ch, E5.APPRENTISSAGE, reg, priors_saison=pr), reg))
            essais.append({"kappa": kappa, "decalage": signe * dec, "critere": round(cr, 5), "_c": cr})
            journal(f"    A κ={kappa} décalage={signe * dec:+.2f} → {cr:.5f} (production {base:.5f})")
    best = min(essais, key=lambda e: e["_c"])
    pr = priors_par_saison(ch, forces, best["kappa"], best["decalage"])
    jug = recaler(rejouer(ch, E5.JUGEMENT, reg, priors_saison=pr), reg)
    n_eq = {s: len(v) for s, v in pr.items()}
    d = juger(jug_prod, jug, concernes_A(ch, jug_prod, pr))
    return {"applicable": True, "autre_division": od, "sens": "promus" if signe < 0 else "relégués",
            "appris": {"kappa": best["kappa"], "decalage": best["decalage"]},
            "apprentissage": {"critere_production": round(base, 5), "critere_piste": best["critere"],
                              "grille": [{k: v for k, v in e.items() if k != "_c"} for e in essais]},
            "equipes_concernees_par_saison": n_eq, "jugement": d, "retenue": d["retenue"]}


# ---------------------------------------------------------------- piste B

def piste_B(div, ch, regs, app_prod, jug_prod, journal) -> dict:
    reg = regs[div]
    base = critere(app_prod)
    essais = []
    for pt in GRILLE_TERRAIN:
        cr = critere(recaler(rejouer(ch, E5.APPRENTISSAGE, reg, pen_terrain=pt), reg))
        essais.append({"pen_terrain": pt, "critere": round(cr, 5), "_c": cr})
        journal(f"    B pénalité terrain={pt} → {cr:.5f} (production {base:.5f})")
    best = min(essais, key=lambda e: e["_c"])
    jug = recaler(rejouer(ch, E5.JUGEMENT, reg, pen_terrain=best["pen_terrain"]), reg)
    d = juger(jug_prod, jug)
    return {"applicable": True, "appris": {"pen_terrain": best["pen_terrain"]},
            "apprentissage": {"critere_production": round(base, 5), "critere_piste": best["critere"],
                              "grille": [{k: v for k, v in e.items() if k != "_c"} for e in essais]},
            "jugement": d, "retenue": d["retenue"]}


# ---------------------------------------------------------------- piste C

def piste_C(div, ch, regs, app_brut, app_prod, jug_prod, journal) -> dict:
    reg = regs[div]
    x = V2.variables_repos(ch)
    ks = np.array([l["k"] for l in app_brut])
    beta = V2.apprendre_repos([l["lam"] for l in app_brut], [l["mu"] for l in app_brut],
                              ch.bd[ks], ch.be[ks], x[ks])
    base = critere(app_prod)
    cr = critere(recaler(rejouer(ch, E5.APPRENTISSAGE, reg, repos=(beta, x)), reg))
    journal(f"    C β court={beta[0]:+.4f} long={beta[1]:+.4f} → {cr:.5f} (production {base:.5f})")
    jug = recaler(rejouer(ch, E5.JUGEMENT, reg, repos=(beta, x)), reg)
    kj = np.array([l["k"] for l in jug_prod])
    d = juger(jug_prod, jug, np.any(x[kj] != 0, axis=1))
    return {"applicable": True,
            "appris": {"beta_court": round(beta[0], 5), "beta_long": round(beta[1], 5),
                       "court_jours_max": V2.REPOS_COURT, "long_jours": list(V2.REPOS_LONG)},
            "apprentissage": {"critere_production": round(base, 5), "critere_piste": round(cr, 5),
                              "n": int(len(ks)), "n_court_non_nul": int(np.sum(x[ks, 0] != 0)),
                              "n_long_non_nul": int(np.sum(x[ks, 1] != 0))},
            "jugement": d, "retenue": d["retenue"]}


# ---------------------------------------------------------------- principal

def controle_identite(ch, reg, jug_brut) -> float:
    """Options éteintes : le rejeu v2 doit redonner le rejeu de production (etude_modele_foot.rejouer)."""
    ref = E5.rejouer(ch, E5.JUGEMENT, reg["xi"], reg["pen"], reg["delta"], reg["w"])
    assert len(ref) == len(jug_brut)
    ecart = max(max(abs(a["p"][o] - b["p"][o]) for o in ("1", "N", "2")) for a, b in zip(ref, jug_brut))
    assert ecart < 1e-6, ecart
    return ecart


def etudier(div: str, regs: dict, journal) -> dict:
    t0 = time.time()
    reg = regs[div]
    ch = MO.Championnat(CO.charger(div))
    journal(f"== {div} {CO.DIVS[div]} ({len(ch.j)} matchs)")
    app_brut = rejouer(ch, E5.APPRENTISSAGE, reg)
    jug_brut = rejouer(ch, E5.JUGEMENT, reg)
    ecart = controle_identite(ch, reg, jug_brut)
    app_prod, jug_prod = recaler(app_brut, reg), recaler(jug_brut, reg)
    pistes = {"A": piste_A(div, ch, regs, app_prod, jug_prod, journal),
              "B": piste_B(div, ch, regs, app_prod, jug_prod, journal),
              "C": piste_C(div, ch, regs, app_brut, app_prod, jug_prod, journal)}
    for nom, p in pistes.items():
        if p.get("applicable"):
            j = p["jugement"]
            journal(f"   piste {nom} : gain {j['gain']:+.5f} moitiés {j['gain_moities']} ECE "
                    f"{j['ece_1n2_production']} → {j['ece_1n2_piste']} : {'RETENUE' if p['retenue'] else 'non'}")
        else:
            journal(f"   piste {nom} : non applicable")
    return {"nom": CO.DIVS[div],
            "production": {"modele": reg["modele"], "xi": reg["xi"], "pen": reg["pen"], "delta": reg["delta"],
                           "w": reg["w"], "recales": sorted(reg["recales"]),
                           "critere_apprentissage": round(critere(app_prod), 5),
                           "critere_jugement": round(critere(jug_prod), 5), "n_jugement": len(jug_prod),
                           "ecart_max_rejeu_v2_sans_option": float(f"{ecart:.2e}")},
            "pistes": pistes, "retenues": [n for n, p in pistes.items() if p["retenue"]],
            "duree_s": round(time.time() - t0)}


def main(argv: list[str]) -> int:
    divs = [a for a in argv if a in CO.DIVS] or list(CO.DIVS)
    sortie_p = os.path.join(ICI, "etude_ameliorations_foot.json")
    doc = {"paquet": 956, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(), "championnats": {}}
    if os.path.exists(sortie_p) and divs != list(CO.DIVS):
        with open(sortie_p, encoding="utf-8") as f:
            doc["championnats"] = json.load(f).get("championnats", {})
    regs = reglages_production()

    def journal(t):
        print(t, flush=True)

    for div in divs:
        doc["championnats"][div] = etudier(div, regs, journal)
        with open(sortie_p, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
