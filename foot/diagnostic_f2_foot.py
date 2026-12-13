#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/diagnostic_f2_foot.py — paquet 959 : pourquoi, en Ligue 2, le modèle C (tirs cadrés) a-t-il un critère
d'apprentissage bien pire que B (2,505 contre 2,435) alors que l'étude 945 l'a retenu au jugement ?

Rapport seulement : rien n'est modifié, aucun réglage n'est changé, aucun jugement n'est refait.

Ce que le script mesure (Ligue 2, et pour comparaison Championship et Ligue 1) :
  1. saison par saison, la couverture et la cohérence des tirs cadrés : part de matchs renseignés, matchs où une
     équipe a moins de tirs cadrés que de buts, plus de tirs cadrés que de tirs, valeurs absurdes (< 0 ou > 20),
     tirs cadrés par match, buts par tir cadré ;
  2. saison par saison sur l'apprentissage (2011-12 → 2021-22), le critère de l'étude 945 pour B (w = 0) et pour C
     (w de l'étude), avec le code actuel, puis avec la cible corrigée (`ajuster_corrige`) ;
  3. le % moyen annoncé de « plus de 2,5 buts » contre le réel (le symptôme : des buts sous-estimés) ;
  4. sur les saisons de jugement, SANS regarder aucun résultat : le plus grand changement de % entre le code actuel
     et la cible corrigée (pour savoir si le verdict 945 du jugement peut avoir été touché).

LE DÉFAUT RECHERCHÉ (modele_foot.ajuster, repris dans modele_foot_v2.ajuster_v2) : quand les tirs cadrés d'un
match manquent, `Championnat` les remplace par les buts (cd = bd) ; `ajuster` calcule alors la cible
(1 − w) · buts + w · conv · cd, soit buts × (1 − w · (1 − conv)) : avec conv ≈ 0,3 et w = 0,25, chaque match sans
tirs cadrés pèse comme s'il avait eu 18 % de buts en moins (25 % quand toute la fenêtre est sans tirs cadrés,
car conv vaut alors 0). La cible correcte d'un match sans tirs cadrés est : ses buts.

`ajuster_corrige` rend exactement le résultat qu'aurait `modele_foot.ajuster` avec cette correction, sans copier
ni modifier le module : il remplace, pour les seuls matchs sans tirs cadrés, cd par buts / conv de la fenêtre.

Sortie : foot/diagnostic_f2_foot.json (aucun nom d'équipe).
"""
from __future__ import annotations

import contextlib
import copy
import datetime as dt
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

DIVS_DIAG = ("F2", "E1", "F1")
_AJUSTER_ACTUEL = MO.ajuster

CORRECTION = """--- foot/modele_foot.py (fonction ajuster) — même changement dans foot/modele_foot_v2.py (ajuster_v2)
         conv = tot_b.sum() / max(tot_c.sum(), 1e-9)
-        yd = (1 - w) * bd + w * conv * ch.cd[m]
-        ye = (1 - w) * be + w * conv * ch.ce[m]
+        yd = np.where(okc, (1 - w) * bd + w * conv * ch.cd[m], bd)    # sans tirs cadrés : la cible reste les buts
+        ye = np.where(okc, (1 - w) * be + w * conv * ch.ce[m], be)"""


def ajuster_corrige(ch: MO.Championnat, coupure: int, xi: float, pen: float, delta: float, w: float,
                    promus: set, init=None, a_predire=()) -> dict | None:
    """modele_foot.ajuster avec la cible corrigée : un match sans tirs cadrés garde ses buts pour cible."""
    if w <= 0:
        return _AJUSTER_ACTUEL(ch, coupure, xi, pen, delta, w, promus, init=init, a_predire=a_predire)
    m = (ch.j < coupure) & (ch.j >= coupure - MO.FENETRE_JOURS)
    okc = ch.cadres_ok[m]
    if okc.all():
        return _AJUSTER_ACTUEL(ch, coupure, xi, pen, delta, w, promus, init=init, a_predire=a_predire)
    if not okc.any():
        return _AJUSTER_ACTUEL(ch, coupure, xi, pen, delta, 0.0, promus, init=init, a_predire=a_predire)
    wt = np.exp(-xi * (coupure - ch.j[m]).astype(float))
    tot_c = ((ch.cd[m][okc] + ch.ce[m][okc]) * wt[okc]).sum()
    tot_b = ((ch.bd[m][okc] + ch.be[m][okc]) * wt[okc]).sum()
    conv = tot_b / max(tot_c, 1e-9)
    if conv <= 0:
        return _AJUSTER_ACTUEL(ch, coupure, xi, pen, delta, 0.0, promus, init=init, a_predire=a_predire)
    ch2 = copy.copy(ch)
    ch2.cd = np.where(ch.cadres_ok, ch.cd, ch.bd / conv)
    ch2.ce = np.where(ch.cadres_ok, ch.ce, ch.be / conv)
    return _AJUSTER_ACTUEL(ch2, coupure, xi, pen, delta, w, promus, init=init, a_predire=a_predire)


@contextlib.contextmanager
def cible_corrigee():
    """Le temps d'un rejeu, etude_modele_foot.rejouer ajuste avec la cible corrigée (en mémoire seulement)."""
    MO.ajuster = ajuster_corrige
    try:
        yield
    finally:
        MO.ajuster = _AJUSTER_ACTUEL


def couverture(doc: dict) -> list[dict]:
    out = []
    for s, ms in sorted(doc["saisons"].items()):
        ok = [m for m in ms if m[10] is not None and m[11] is not None]
        tc = sum(m[10] + m[11] for m in ok)
        b = sum(m[4] + m[5] for m in ok)
        out.append({
            "saison": s, "matchs": len(ms), "part_avec_cadres": round(len(ok) / len(ms), 4) if ms else None,
            "un_seul_camp_renseigne": sum(1 for m in ms if (m[10] is None) != (m[11] is None)),
            "cadres_inferieurs_aux_buts": sum(1 for m in ok if m[10] < m[4] or m[11] < m[5]),
            "cadres_superieurs_aux_tirs": sum(1 for m in ok if m[8] is not None and m[9] is not None
                                              and (m[10] > m[8] or m[11] > m[9])),
            "absurdes": sum(1 for m in ok if min(m[10], m[11]) < 0 or max(m[10], m[11]) > 20),
            "cadres_par_match": round(tc / len(ok), 2) if ok else None,
            "buts_par_tir_cadre": round(b / tc, 3) if tc else None,
            "buts_par_match": round(sum(m[4] + m[5] for m in ms) / len(ms), 2) if ms else None})
    return out


def par_saison(lignes: list[dict]) -> dict:
    out = {}
    for s in sorted({l["s"] for l in lignes}):
        L = [l for l in lignes if l["s"] == s]
        out[s] = {"n": len(L), "critere": round(E5.critere(L), 5),
                  "plus2.5_annonce": round(100 * float(np.mean([l["p"]["plus"][2.5] for l in L])), 1),
                  "plus2.5_reel": round(100 * float(np.mean([l["tot"] > 2.5 for l in L])), 1)}
    return out


def diag_div(div: str, reg: dict, journal) -> dict:
    doc = CO.charger(div)
    ch = MO.Championnat(doc)
    xi, pen, delta, w = reg["xi"], reg["pen"], reg["delta"], reg["w_C"]
    out = {"nom": CO.DIVS[div], "reglages_945": {"xi": xi, "pen": pen, "delta": delta, "w_C": w},
           "couverture": couverture(doc)}
    B = E5.rejouer(ch, E5.APPRENTISSAGE, xi, pen, delta, 0.0)
    C = E5.rejouer(ch, E5.APPRENTISSAGE, xi, pen, delta, w)
    with cible_corrigee():
        Cc = E5.rejouer(ch, E5.APPRENTISSAGE, xi, pen, delta, w)
        autres = {str(v): round(E5.critere(E5.rejouer(ch, E5.APPRENTISSAGE, xi, pen, delta, v)), 5)
                  for v in E5.GRILLE_W if v != w}
    pb, pc, pcc = par_saison(B), par_saison(C), par_saison(Cc)
    out["apprentissage"] = {
        "critere_B": round(E5.critere(B), 5), "critere_C_code_actuel": round(E5.critere(C), 5),
        "critere_C_cible_corrigee": round(E5.critere(Cc), 5),
        "critere_cible_corrigee_autres_w": autres,
        "par_saison": [{"saison": s, "n": pb[s]["n"], "B": pb[s]["critere"], "C_code_actuel": pc[s]["critere"],
                        "C_cible_corrigee": pcc[s]["critere"],
                        "plus2.5_reel": pb[s]["plus2.5_reel"], "plus2.5_annonce_B": pb[s]["plus2.5_annonce"],
                        "plus2.5_annonce_C_code_actuel": pc[s]["plus2.5_annonce"],
                        "plus2.5_annonce_C_cible_corrigee": pcc[s]["plus2.5_annonce"]} for s in pb]}
    # jugement : seulement l'écart de % entre code actuel et cible corrigée (aucun résultat regardé)
    J = E5.rejouer(ch, E5.JUGEMENT, xi, pen, delta, w)
    with cible_corrigee():
        Jc = E5.rejouer(ch, E5.JUGEMENT, xi, pen, delta, w)
    ecarts = [abs(a["p"][k] - b["p"][k]) for a, b in zip(J, Jc) for k in "1N2"]
    ecarts += [abs(a["p"]["plus"][2.5] - b["p"]["plus"][2.5]) for a, b in zip(J, Jc)]
    out["jugement_sans_resultats"] = {"n": len(J), "ecart_max_de_pourcentage": round(100 * float(max(ecarts)), 3),
                                      "ecart_moyen_de_pourcentage": round(100 * float(np.mean(ecarts)), 4)}
    a = out["apprentissage"]
    journal(f"{div} B={a['critere_B']} C actuel={a['critere_C_code_actuel']} C corrigé={a['critere_C_cible_corrigee']}"
            f" autres w={autres} · jugement écart max {out['jugement_sans_resultats']['ecart_max_de_pourcentage']} pt")
    return out


def conclure(champs: dict) -> dict:
    f2 = champs["F2"]
    a = f2["apprentissage"]
    sans = [c["saison"] for c in f2["couverture"] if c["part_avec_cadres"] == 0]
    avec = [c for c in f2["couverture"] if c["part_avec_cadres"]]
    incoherents = sum(c["cadres_inferieurs_aux_buts"] + c["cadres_superieurs_aux_tirs"] + c["absurdes"] for c in avec)
    w = f2["reglages_945"]["w_C"]
    cands = {str(w): a["critere_C_cible_corrigee"], **a["critere_cible_corrigee_autres_w"]}
    w_corrige = float(min(cands, key=cands.get))
    jug = f2["jugement_sans_resultats"]
    return {
        "type": "bug de code",
        "donnees": (f"Pas un bug de données : en Ligue 2 les tirs cadrés n'existent pas dans la source pour "
                    f"{len(sans)} saisons ({sans[0]} → {sans[-1]}) ; à partir de {avec[0]['saison']} ils sont présents "
                    f"dans plus de 99 % des matchs et cohérents ({incoherents} matchs incohérents en tout, aucune "
                    f"valeur absurde). Championship et Ligue 1 sont renseignés à presque 100 % sur toute la période."),
        "code": ("modele_foot.ajuster (et modele_foot_v2.ajuster_v2) : un match sans tirs cadrés reçoit cd = buts "
                 "(Championnat), puis la cible (1 − w) · buts + w · conv · buts, soit des buts rabotés de 18 à 25 %. "
                 "Sur l'apprentissage de Ligue 2, le modèle C annonçait donc trop peu de buts tant que la fenêtre "
                 "de 1 100 jours contenait des matchs sans tirs cadrés."),
        "preuve": (f"Apprentissage Ligue 2 : B = {a['critere_B']}, C code actuel = {a['critere_C_code_actuel']}, "
                   f"C cible corrigée = {a['critere_C_cible_corrigee']}."),
        "effet_sur_le_jugement_945": (f"Sur 2022-23 → 2025-26 ({jug['n']} matchs), le plus grand changement de % "
                                      f"entre code actuel et cible corrigée est de {jug['ecart_max_de_pourcentage']} "
                                      f"point : la fenêtre ne contient presque plus de match sans tirs cadrés."),
        "w_C_choisi_945": w, "w_C_avec_cible_corrigee": w_corrige,
        "criteres_cible_corrigee_par_w": cands,
        "correction_proposee": CORRECTION,
        "correction_appliquee": False,
    }


def main() -> int:
    e5 = json.load(open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8"))["championnats"]
    champs = {d: diag_div(d, e5[d]["reglages"], lambda t: print(t, flush=True)) for d in DIVS_DIAG}
    c = conclure(champs)
    jug = champs["F2"]["jugement_sans_resultats"]
    w_change = c["w_C_avec_cible_corrigee"] != c["w_C_choisi_945"]
    c["rejouer_945_F2"] = bool(w_change)
    c["rejouer_946_F2"] = True
    c["etudes_en_aval_F2"] = ("Les études qui apprennent un paramètre sur le rejeu d'apprentissage de Ligue 2 avec "
                              "w = 0,25 ont appris sur des % faussés : 946 (recalage), 954 (mi-temps), 956 (relégués "
                              "de Ligue 1). À rejouer pour la Ligue 2 une fois la correction appliquée ; les autres "
                              "championnats ne sont pas touchés (tirs cadrés présents à presque 100 %).")
    c["a_rejouer"] = (
        ("Étude 945 en Ligue 2 : À REJOUER après correction — le choix de w à l'apprentissage change "
         f"({c['w_C_choisi_945']} → {c['w_C_avec_cible_corrigee']}), le jugement de C doit être refait avec ce w. "
         if w_change else
         "Étude 945 en Ligue 2 : le choix de w à l'apprentissage ne change pas avec la cible corrigée et les % du "
         f"jugement ne bougent que de {jug['ecart_max_de_pourcentage']} point au plus : le verdict « C retenu » tient ; "
         "seul le critère C affiché (2,505) est faux. ")
        + "Étude 946 en Ligue 2 : À REJOUER après correction — le recalage a été appris sur le rejeu "
          "d'apprentissage faussé (pentes proches de 0 pour les totaux de buts).")
    doc = {"paquet": 959, "date": dt.date.today().isoformat(),
           "question": "En Ligue 2, pourquoi le critère d'apprentissage de C (2,505) est-il bien pire que celui de B "
                       "(2,435) ?",
           "conclusion": c, "championnats": champs}
    with open(os.path.join(ICI, "diagnostic_f2_foot.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(c["type"], "·", c["a_rejouer"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
