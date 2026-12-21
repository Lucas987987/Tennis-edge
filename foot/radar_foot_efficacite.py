#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/radar_foot_efficacite.py — paquet 1102 (21/12/2026, Lucas : « Créer un radar foot sur les meilleurs choix à
faire, sur les vainqueurs des matchs mais aussi sur les différents critères où l'on est efficace. Il faut que l'on
mette en avant notre algo. »). LA TABLE D'EFFICACITÉ DU RADAR : dans quels couples (championnat, critère) l'algo foot
a-t-il PROUVÉ qu'il fait mieux que la référence naïve, avec des % fidèles ? Le radar public (foot/radar_foot.py) ne
montre QUE ces couples-là. Aucune cote n'est lue ici : l'algo reste indépendant des prix.

RÈGLE D'EFFICACITÉ — ÉCRITE LE 21/12/2026 AVANT LE CODE (non modifiable ensuite sans nouveau paquet)

  Critères examinés (ceux que l'algo produit vraiment et que le score final suffit à juger) :
    « 1n2 »    vainqueur : victoire domicile / nul / victoire extérieur (le côté annoncé = l'issue la plus probable) ;
    « 1N », « N2 », « 12 »  double chance (domicile ou nul, nul ou extérieur, pas de nul) ;
    « plus1.5 », « plus2.5 », « plus3.5 »  plus / moins de 1,5, 2,5, 3,5 buts (côté annoncé : plus si p ≥ 50 %) ;
    « btts »   les deux équipes marquent (oui si p ≥ 50 %, sinon non).
    Écartés : mi-temps, corners, cartons (autres modèles, jugés à part), score exact (jamais jugé seul, règle 945-6),
    qualification. Coupes d'Europe : aucun rejeu match par match n'existe → elles ne peuvent passer que par le direct.

  Prévisions SANS FUITE, deux sources :
    a. REJEU : saisons 2022-23 → 2025-26 rejouées comme en production — chaque lundi, le modèle (réglages gelés de
       l'étude 945, appris sur 2011-22) est réajusté sur les seuls matchs déjà joués, puis prédit la semaine ; recalages
       de l'étude 946 (appris sur 2011-22) ; double chance = somme des issues du 1N2 final (étude 954, règle 5) ;
       référence naïve = fréquences du championnat sur les 3 ans précédant chaque lundi. C'est le rejeu du bilan public
       (foot/bilan_historique_foot.py).
    b. DIRECT : le suivi figé (prive/foot/suivi.json) — le % publié figé avant le coup d'envoi, la référence naïve du
       moment, puis le score (score à 90 minutes en coupe). Le direct d'un couple n'entre dans le calcul que quand il
       a au moins 30 matchs jugés ; il est alors mis en commun avec le rejeu.

  Un couple (championnat, critère) PASSE si, sur les prévisions retenues (rejeu, plus le direct quand n ≥ 30) :
    1. le critère est publié aujourd'hui dans ce championnat (liste du jour, retraits compris) ;
    2. n ≥ 30 matchs jugés ;
    3. Brier de l'algo < Brier de la référence naïve, ET l'intervalle à 95 % de l'écart (Brier naïf − Brier algo),
       bootstrap de 2 000 tirages des matchs (graine fixe 1102, percentiles 2,5 et 97,5), est tout entier au-dessus de 0 ;
       le 1N2 est jugé avec le Brier à trois issues, les autres critères avec le Brier binaire ;
    4. calibration correcte : par tranche de 10 points de la probabilité du CÔTÉ ANNONCÉ, sur toutes les tranches qui
       ont au moins 30 matchs, |% annoncé moyen − % réalisé| ≤ 5 points (et au moins une tranche de 30 matchs) ;
    5. garde-fou du direct : dès que le direct du couple a 30 matchs, son Brier seul ne doit pas être pire que celui
       de la référence naïve du direct (sinon le couple est suspendu, raison « direct »).
  Le radar n'affiche que les couples qui passent. Rien d'autre n'est appris ici : c'est un constat.

  Pour chaque couple, la table garde aussi la PREUVE affichée sur une carte (tranche de 10 points du côté annoncé :
  n, % annoncé moyen, % réalisé) et le TAUX DU CRITÈRE AU SEUIL DU RADAR (sur les prévisions retenues, les matchs où
  le côté annoncé atteignait le seuil du radar — p ≥ 65 % et au moins 10 points au-dessus de la fréquence de base de
  ce côté — : combien, et combien de fois c'est arrivé). Seuils : foot/radar_foot.py (P_MIN, AVANCE_MIN).

Sortie (python foot/radar_foot_efficacite.py) : foot/radar_foot_efficacite.json, la table calculée sur le REJEU seul
(le direct s'ajoute à chaque passage du radar, au coffre). Aucun nom d'équipe, aucune cote, aucun match.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import zlib

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 1102
CRITERES = ("1n2", "1N", "N2", "12", "plus1.5", "plus2.5", "plus3.5", "btts")
FAMILLES = {"1n2": "resultat", "1N": "resultat", "N2": "resultat", "12": "resultat",
            "plus1.5": "buts", "plus2.5": "buts", "plus3.5": "buts", "btts": "btts"}
N_MIN = 30                 # règle 2 (et le direct n'entre qu'à partir de 30 matchs)
TRANCHE_MIN = 30           # règle 4 : tranches prises en compte
CAL_MAX = 5.0              # règle 4 : écart maximal (points)
B_TIRAGES = 2000           # règle 3
GRAINE = 1102
P_MIN, AVANCE_MIN = 0.65, 0.10   # seuil du radar (repris par foot/radar_foot.py)
COUPES = ("CL", "EL", "ECL")
JSON_SORTIE = os.path.join(ICI, "radar_foot_efficacite.json")


# ------------------------------------------------------------------------------------------------ une prévision
def _issue_score(crit: str, x: int, y: int):
    """L'issue d'un critère pour un score (temps réglementaire)."""
    if crit == "1n2":
        return "1" if x > y else ("N" if x == y else "2")
    if crit == "1N":
        return x >= y
    if crit == "N2":
        return x <= y
    if crit == "12":
        return x != y
    if crit == "btts":
        return x > 0 and y > 0
    return x + y > float(crit[4:])


def sens_annonce(crit: str, p):
    """(côté annoncé, probabilité de ce côté) : l'issue la plus probable du 1N2, sinon « oui » si p ≥ 50 %."""
    if crit == "1n2":
        r = max("1N2", key=lambda k: p[k])
        return r, float(p[r])
    p = float(p)
    return ("oui", p) if p >= 0.5 else ("non", 1.0 - p)


def base_sens(crit: str, sens: str, nv) -> float | None:
    """La fréquence de base (référence naïve) du côté annoncé."""
    try:
        if crit == "1n2":
            return float(nv[sens])
        v = float(nv)
        return v if sens == "oui" else 1.0 - v
    except (KeyError, TypeError, ValueError):
        return None


def reussi(crit: str, sens: str, o) -> bool:
    return (o == sens) if crit == "1n2" else (bool(o) == (sens == "oui"))


def brier(crit: str, p, o) -> float:
    if crit == "1n2":
        return sum((float(p[r]) - (1.0 if o == r else 0.0)) ** 2 for r in "1N2")
    return (float(p) - (1.0 if o else 0.0)) ** 2


def naif_de(crit: str, nv: dict):
    """La référence naïve d'un critère à partir des fréquences {1, N, 2, plus1.5|1.5, …, btts}."""
    if not isinstance(nv, dict):
        return None
    try:
        if crit == "1n2":
            return {r: float(nv[r]) for r in "1N2"}
        if crit in ("1N", "N2", "12"):
            a, b = {"1N": ("1", "N"), "N2": ("N", "2"), "12": ("1", "2")}[crit]
            return float(nv[a]) + float(nv[b])
        if crit == "btts":
            return float(nv["btts"])
        s = float(crit[4:])
        return float(nv[crit] if crit in nv else nv[s] if s in nv else nv[str(s)])
    except (KeyError, TypeError, ValueError):
        return None


def ligne(crit: str, p, nv, o) -> dict | None:
    """Une prévision jugée pour un critère : {b (Brier algo), bn (Brier naïf), pc, ok, base}."""
    if p is None or nv is None or o is None:
        return None
    try:
        sens, pc = sens_annonce(crit, p)
        return {"b": brier(crit, p, o), "bn": brier(crit, nv, o), "pc": pc, "ok": reussi(crit, sens, o),
                "base": base_sens(crit, sens, nv)}
    except (KeyError, TypeError, ValueError):
        return None


# ------------------------------------------------------------------------------------------------ rejeu
def lignes_rejeu_div(div: str) -> dict:
    """{critère: [ligne]} du rejeu 2022-26 d'un championnat (le rejeu du bilan public, foot/bilan_historique_foot.py)."""
    import collecte_foot as CO
    import etude_modele_foot as E5
    import etude_recalage_foot as RC
    import modele_foot as MO
    e5 = json.load(open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8"))["championnats"][div]
    e6 = json.load(open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8"))["championnats"][div]
    r = e5["reglages"]
    w = r["w_C"] if e5["modele_retenu"] == "C" else 0.0
    L = E5.rejouer(MO.Championnat(CO.charger(div)), E5.JUGEMENT, r["xi"], r["pen"], r["delta"], w)
    rc = {"alpha": e6["recalage"]["alpha"], "binaires": e6["recalage"]["binaires"]}
    out = {c: [] for c in CRITERES}
    for l in L:
        f = RC.recaler(l, rc, set(e6["recalage_retenu"]))
        p = f["p"]
        s = 1.0 / (p["1"] + p["N"] + p["2"])
        q = {k: p[k] * s for k in "1N2"}
        nv = {**{k: float(l["nv"][k]) for k in ("1", "N", "2", "btts")},
              **{f"plus{sl}": float(l["nv"][sl]) for sl in (1.5, 2.5, 3.5)}}
        o_1n2 = l["r"]
        vals = {"1n2": (q, o_1n2), "1N": (q["1"] + q["N"], o_1n2 != "2"), "N2": (q["N"] + q["2"], o_1n2 != "1"),
                "12": (q["1"] + q["2"], o_1n2 != "N"), "btts": (p["btts"], bool(l["btts"]))}
        for sl in (1.5, 2.5, 3.5):
            vals[f"plus{sl}"] = (p["plus"][sl], bool(l["tot"] > sl))
        for c, (pv, o) in vals.items():
            x = ligne(c, pv, naif_de(c, nv), o)
            if x:
                out[c].append(x)
    return out


def lignes_rejeu(divs=None) -> dict:
    """{div: {critère: [ligne]}} pour les 7 championnats publiés."""
    import collecte_foot as CO
    return {d: lignes_rejeu_div(d) for d in (divs or CO.DIVS)}


# ------------------------------------------------------------------------------------------------ direct
def lignes_direct(suivi: dict) -> dict:
    """{div: {critère: [ligne]}} du suivi figé : le % publié avant le coup d'envoi, la référence naïve du moment, le
    score (à 90 minutes en coupe ; un match allé en prolongation sans score à 90 minutes connu est écarté)."""
    import reglementaire_foot as RG
    out: dict = {}
    for k, v in (suivi or {}).items():
        if str(k).startswith("_") or not isinstance(v, dict) or "score" not in v or not isinstance(v.get("p"), dict):
            continue
        s = RG.score_juge(v, COUPES)
        if not s or len(s) < 2:
            continue
        try:
            x, y = int(s[0]), int(s[1])
        except (TypeError, ValueError):
            continue
        for c in CRITERES:
            if c not in v["p"]:
                continue
            l = ligne(c, v["p"][c], naif_de(c, v.get("nv") or {}), _issue_score(c, x, y))
            if l:
                out.setdefault(v.get("div"), {}).setdefault(c, []).append(l)
    return out


# ------------------------------------------------------------------------------------------------ la règle
def _graine(div: str, crit: str) -> list:
    return [GRAINE, zlib.crc32(f"{div}:{crit}".encode("utf-8"))]


def ic_bootstrap(d: np.ndarray, graine, tirages: int = B_TIRAGES) -> list:
    """Intervalle à 95 % (percentiles) de la moyenne de d, bootstrap des matchs."""
    rng = np.random.default_rng(graine)
    n = len(d)
    moy = np.empty(tirages)
    pas = max(1, 2_000_000 // max(n, 1))
    for i in range(0, tirages, pas):
        j = min(tirages, i + pas)
        moy[i:j] = d[rng.integers(0, n, size=(j - i, n))].mean(axis=1)
    return [float(np.percentile(moy, 2.5)), float(np.percentile(moy, 97.5))]


def tranches(L: list, mini: int = 1) -> list:
    """Calibration du côté annoncé par tranche de 10 points : [{tranche, n, annonce, realise, ecart}]."""
    t: dict = {}
    for l in L:
        k = min(int(l["pc"] * 10), 9)
        v = t.setdefault(k, [0, 0.0, 0])
        v[0] += 1
        v[1] += l["pc"]
        v[2] += 1 if l["ok"] else 0
    return [{"tranche": f"{10 * k}-{10 * k + 10}", "n": v[0], "annonce": round(100 * v[1] / v[0], 1),
             "realise": round(100 * v[2] / v[0], 1), "ecart": round(100 * (v[2] - v[1]) / v[0], 1)}
            for k, v in sorted(t.items()) if v[0] >= mini]


def au_seuil(L: list, p_min: float = P_MIN, avance: float = AVANCE_MIN) -> dict:
    """Le taux du critère au seuil du radar : {n, ok}."""
    S = [l for l in L if l["pc"] >= p_min - 1e-12 and l["base"] is not None and l["pc"] - l["base"] >= avance - 1e-12]
    return {"n": len(S), "ok": sum(1 for l in S if l["ok"])}


def juger_couple(div: str, crit: str, rejeu: list, direct: list, publie: bool, tirages: int = B_TIRAGES) -> dict:
    """La règle 1-5 pour un couple. → {div, critere, n, n_rejeu, n_direct, brier, brier_naif, gain, ic, tranches,
    cal_max, passe, raisons, au_seuil}."""
    rejeu, direct = list(rejeu or []), list(direct or [])
    avec_direct = len(direct) >= N_MIN
    L = rejeu + (direct if avec_direct else [])
    out = {"div": div, "critere": crit, "famille": FAMILLES[crit], "publie": bool(publie), "n": len(L),
           "n_rejeu": len(rejeu), "n_direct": len(direct), "direct_compte": avec_direct, "raisons": []}
    R = out["raisons"]
    if not publie:
        R.append("non publié dans ce championnat")
    if len(L) < N_MIN:
        R.append(f"moins de {N_MIN} matchs jugés")
        out.update({"brier": None, "brier_naif": None, "gain": None, "ic": None, "tranches": tranches(L),
                    "cal_max": None, "au_seuil": au_seuil(L), "passe": False})
        return out
    b = np.array([l["b"] for l in L])
    bn = np.array([l["bn"] for l in L])
    gain = float(bn.mean() - b.mean())
    ic = ic_bootstrap(bn - b, _graine(div, crit), tirages)
    out.update({"brier": round(float(b.mean()), 4), "brier_naif": round(float(bn.mean()), 4), "gain": round(gain, 4),
                "ic": [round(ic[0], 4), round(ic[1], 4)]})
    if not (gain > 0 and ic[0] > 0):
        R.append("Brier pas nettement meilleur que la référence naïve (intervalle à 95 % touchant 0)")
    T = tranches(L)
    G = [t for t in T if t["n"] >= TRANCHE_MIN]
    out["tranches"] = T
    out["cal_max"] = round(max(abs(t["ecart"]) for t in G), 1) if G else None
    if not G:
        R.append(f"aucune tranche de {TRANCHE_MIN} matchs pour juger la calibration")
    elif out["cal_max"] > CAL_MAX:
        R.append(f"calibration : écart de {out['cal_max']} points dans une tranche (plus de {CAL_MAX:g})")
    if avec_direct:
        bd = float(np.mean([l["b"] for l in direct]))
        bdn = float(np.mean([l["bn"] for l in direct]))
        out["direct"] = {"brier": round(bd, 4), "brier_naif": round(bdn, 4)}
        if bd > bdn:
            R.append("direct : Brier pire que la référence naïve depuis le lancement")
    out["au_seuil"] = au_seuil(L)
    out["passe"] = not R
    return out


def table(rejeu: dict, direct: dict, publies: dict, tirages: int = B_TIRAGES) -> dict:
    """La table complète : {(div, critère) → couple jugé} sous forme de liste triée, + les couples qui passent."""
    divs = sorted(set(rejeu) | set(direct) | set(publies), key=lambda d: (d in COUPES, d))
    couples = []
    for d in divs:
        for c in CRITERES:
            r, x = (rejeu.get(d) or {}).get(c) or [], (direct.get(d) or {}).get(c) or []
            if not r and not x and c not in (publies.get(d) or []):
                continue
            couples.append(juger_couple(d, c, r, x, c in (publies.get(d) or []), tirages))
    return {"paquet": PAQUET, "couples": couples,
            "passent": [f"{x['div']}:{x['critere']}" for x in couples if x["passe"]]}


def preuve(couple: dict, pc: float) -> dict | None:
    """La tranche de 10 points du côté annoncé où tombe pc, si elle a au moins 30 matchs (sinon pas de preuve)."""
    k = min(int(pc * 10), 9)
    nom = f"{10 * k}-{10 * k + 10}"
    for t in couple.get("tranches") or []:
        if t["tranche"] == nom and t["n"] >= TRANCHE_MIN:
            return {"tranche": nom, "n": t["n"], "annonce": t["annonce"], "realise": t["realise"]}
    return None


def publies_du_doc(doc: dict) -> dict:
    """{div: [critères publiés]} d'un document du jour (publiables + nouveaux 954, retraits ôtés)."""
    out = {}
    for d, ch in ((doc or {}).get("championnats") or {}).items():
        if not isinstance(ch, dict):
            continue
        ret = set(ch.get("retires") or [])
        out[d] = [c for c in CRITERES if c in set(ch.get("publiables") or []) | set(ch.get("nouveaux") or []) and c not in ret]
    return out


def publies_etudes() -> dict:
    """Sans document du jour : les listes des études (945/946/968 et 954/968), comme foot/previsions_foot.py."""
    c = json.load(open(os.path.join(ICI, "etude_calibration_foot.json"), encoding="utf-8"))["championnats"]
    return {d: [k for k in CRITERES if k in set(v.get("publiables_945_946") or []) | set(v.get("publiables_954") or [])]
            for d, v in c.items()}


def main(argv: list[str]) -> int:
    rej = lignes_rejeu()
    T = table(rej, {}, publies_etudes())
    T["date"] = dt.date.today().isoformat()
    T["regle"] = ("n ≥ 30 ; Brier algo < Brier naïf avec l'intervalle à 95 % (bootstrap 2 000, graine 1102) de l'écart "
                  "au-dessus de 0 ; calibration du côté annoncé ≤ 5 points sur les tranches de 30 matchs ; critère publié ; "
                  "direct mis en commun dès 30 matchs, jamais pire que la référence naïve")
    T["source"] = "rejeu 2022-23 → 2025-26 seul (le direct s'ajoute à chaque passage du radar)"
    with open(JSON_SORTIE, "w", encoding="utf-8") as f:
        json.dump(T, f, ensure_ascii=False, indent=1)
    for x in T["couples"]:
        print(f"{x['div']:4} {x['critere']:8} n={x['n']:5} passe={x['passe']}", flush=True)
    print(f"{len(T['passent'])} couples passent sur {len(T['couples'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
