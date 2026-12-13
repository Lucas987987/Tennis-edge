#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_calibration_foot.py — paquet 968 : rejuger la calibration des pronostics foot avec un test juste.

    python foot/etude_calibration_foot.py            # les 7 championnats
    python foot/etude_calibration_foot.py I1 F1      # seulement ceux-là (les autres sont gardés)

POURQUOI : les études 945, 946 et 954 refusent un pronostic si « ECE du modèle > ECE du naïf + 0,01 ». Ce contrôle
est injuste : le naïf annonce presque toujours le même % (les fréquences du championnat), son ECE est donc quasi
nulle par construction, alors qu'un modèle parfaitement calibré qui étale ses % a une ECE de 0,01 à 0,02 par
simple bruit d'échantillonnage. Exemple : en Serie A, le 1N2 gagne 0,095 de log loss sur le naïf mais est refusé
(ECE 0,017 contre 0,004 + 0,01).

TRANSPARENCE : ce changement de contrôle est décidé APRÈS avoir vu les verdicts des études 945, 946 et 954 (ce
n'est donc pas un jugement « à l'aveugle » comme les précédents). Pour qu'il ne puisse pas servir à repêcher un
pronostic choisi, il est écrit ci-dessous avant tout calcul, il remplace l'ancien contrôle PARTOUT, sans aucune
exception (un pronostic publié jusqu'ici peut donc aussi être retiré), et le critère de log loss ne change pas.

RÈGLE (écrite le 14/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite)

1. Périmètre : les 7 championnats ; les 5 pronostics de l'étude 946 (1N2, plus de 1,5 / 2,5 / 3,5 buts, les deux
   marquent) dans leur version finale de production (recalée là où l'étude 946 a retenu le recalage, brute
   ailleurs) ; et TOUS les pronostics de l'étude 954 (double chance, une équipe marque / n'encaisse pas,
   plus de 0,5 but, mi-temps, corners, cartons jaunes).
2. Rien n'est réappris : modèles, réglages et paramètres gelés sont lus dans les résultats des études 945, 946 et
   954 (les valeurs écrites dans leurs fichiers, celles que la production utilise). Même rejeu hebdomadaire
   « comme en production », même jugement UNIQUE sur 2022-23 → 2025-26 (moitiés 2022-24 et 2024-26), même
   référence naïve (fréquences du championnat sur les 3 ans précédant chaque lundi), mêmes exclusions.
3. Critère de log loss INCHANGÉ : gain ≥ 0,001 sur le naïf, sur ≥ 1 000 matchs jugés, et gain > 0 dans chaque
   moitié.
4. Le contrôle « ECE du modèle ≤ ECE du naïf + 0,01 » est REMPLACÉ par le test de foot/calibration_foot.py :
   A. ECE compatible avec un modèle bien calibré : on tire 2 000 fois les issues selon les % annoncés (graine
      fixe 968), on calcule l'ECE de chaque tirage (mêmes 10 tranches, trois issues empilées) ; refus si l'ECE
      observée dépasse le quantile 95 % des ECE simulées ;
   B. pente de calibration (régression logistique de l'issue sur logit(p), intervalle à 95 % robuste par
      match) : le garde-fou passe si l'intervalle contient 1 OU si 0,8 ≤ pente ≤ 1,25 ; il refuse si la pente
      s'écarte de 1 à la fois sûrement et nettement (modèle trop sûr de lui, ou trop prudent).
   Calibration acceptée = A ET B.
5. Un pronostic est PUBLIABLE dans un championnat si 3 ET 4 sont vrais. Chaque championnat est jugé
   indépendamment. Aucun seuil n'est ajusté après coup ; le test a 5 % de chances de refuser à tort un pronostic
   bien calibré : c'est accepté.
6. L'ancien verdict est recalculé à côté du nouveau, pour montrer ce qui change dans les deux sens.
7. En production : les listes « publiables_945_946 » et « publiables_954 » de ce résultat remplacent les listes
   « publiables » des études 946 et 954 ; règle de retrait habituelle ensuite. Toute étude foot à venir (dont
   l'étude des coupes 966, pas encore lancée) utilise ce même test.

Sortie : foot/etude_calibration_foot.json (aucun nom d'équipe).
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
import calibration_foot as CA  # noqa: E402
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_nouveaux_foot as NV  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import nouveaux_foot as NF  # noqa: E402

SORTIE = os.path.join(ICI, "etude_calibration_foot.json")
N_MIN = 1000
GAIN_MIN = 0.001
ANCIENNE_MARGE = 0.01
PRONOSTICS_946 = tuple(E5.MARCHES)
PRONOSTICS_954 = tuple(NV.PRONOSTICS)


def juger(pm: np.ndarray, pn: np.ndarray, o: np.ndarray, saisons: list[str], exclus: int = 0) -> dict:
    """Ancien et nouveau verdict d'un pronostic. Même signature que etude_nouveaux_foot.verdict."""
    lm, ln = NV.log_loss(pm, o), NV.log_loss(pn, o)
    g = ln - lm
    sa = np.array(saisons)
    moit = [float(g[np.isin(sa, mo)].mean()) if np.isin(sa, mo).any() else float("nan") for mo in NV.MOITIES]
    r = {"n": int(len(g)), "exclus": int(exclus), "gain": round(float(g.mean()), 5),
         "gain_moities": [round(x, 5) for x in moit],
         "ll_modele": round(float(lm.mean()), 5), "ll_naif": round(float(ln.mean()), 5),
         "ece_naif": round(CA.ece(pn, o), 4)}
    r["log_loss_ok"] = bool(r["n"] >= N_MIN and r["gain"] >= GAIN_MIN and all(x > 0 for x in r["gain_moities"]))
    t = CA.arrondi(CA.tester(pm, o))
    r.update({"ece_modele": t["ece"], "seuil_q95": t["seuil_q95"], "p_valeur": t["p_valeur"], "ece_ok": t["ece_ok"],
              "pente": t["pente"], "pente_ic95": t["pente_ic95"], "pente_ok": t["pente_ok"],
              "calibration_ok": t["ok"]})
    r["publiable_ancien"] = bool(r["log_loss_ok"] and r["ece_modele"] <= r["ece_naif"] + ANCIENNE_MARGE)
    r["publiable"] = bool(r["log_loss_ok"] and r["calibration_ok"])
    motifs = []
    if not r["log_loss_ok"]:
        motifs.append("log loss")
    if not r["ece_ok"]:
        motifs.append("ECE au-dessus du seuil")
    if not r["pente_ok"]:
        motifs.append("pente")
    r["refus"] = motifs
    r["changement"] = ("devient publiable" if r["publiable"] and not r["publiable_ancien"]
                       else "retiré" if r["publiable_ancien"] and not r["publiable"] else None)
    return r


def juger_946(ch: MO.Championnat, info945: dict, info946: dict) -> dict:
    """Les 5 pronostics de l'étude 946, version finale de production (recalage gelé lu dans son résultat)."""
    reg = info945["reglages"]
    w = reg["w_C"] if info945["modele_retenu"] == "C" else 0.0
    lignes = E5.rejouer(ch, E5.JUGEMENT, reg["xi"], reg["pen"], reg["delta"], w)
    retenus = set(info946.get("recalage_retenu", []))
    final = [RC.recaler(l, info946["recalage"], retenus) for l in lignes]
    sais = [l["s"] for l in final]
    res = {}
    for c in PRONOSTICS_946:
        pm, o = CA.depuis_lignes(final, c)
        pn, _ = CA.depuis_lignes(final, c, naif=True)
        res[c] = juger(pm, pn, o, sais)
        res[c]["recale"] = c in retenus
    return res


def juger_954(doc: dict, ch: MO.Championnat, info945: dict, info946: dict, info954: dict) -> dict:
    """Tous les pronostics de l'étude 954 : ses propres rejeux et jugements, paramètres gelés lus dans son
    résultat ; seul son verdict est remplacé (le temps de l'appel) par juger()."""
    reg, par = info945["reglages"], info954["parametres"]
    w = reg["w_C"] if info945["modele_retenu"] == "C" else 0.0
    alpha = info946["recalage"]["alpha"] if "1n2" in info946.get("recalage_retenu", []) else None
    mt = NV.mi_temps_alignee(doc, ch)
    ancien = NV.verdict
    NV.verdict = juger
    try:
        rj = NV.rejouer_buts(ch, mt, NV.JUGEMENT, reg["xi"], reg["pen"], reg["delta"], w)
        res = NV.juger_buts(ch, mt, rj, alpha, par["mi_temps"])
        n_saisons = sum(1 for s in ch.saison if s in NV.JUGEMENT)
        for fam, seuils, prefixe, le_plus in (("corners", NF.SEUILS_CORNERS, "corners", True),
                                              ("cartons", NF.SEUILS_CARTONS, "jaunes", False)):
            res.update(NV.juger_comptes(NF.Comptes(doc, fam), par[fam], seuils, prefixe, le_plus, n_saisons))
    finally:
        NV.verdict = ancien
    return {c: res[c] for c in PRONOSTICS_954}


def etudier(div: str, e945: dict, e946: dict, e954: dict, journal=lambda t: None) -> dict:
    t0 = time.time()
    doc = CO.charger(div)
    ch = MO.Championnat(doc)
    i5, i6, i54 = e945["championnats"][div], e946["championnats"][div], e954["championnats"][div]
    r946 = juger_946(ch, i5, i6)
    r954 = juger_954(doc, ch, i5, i6, i54)
    p946 = [c for c in PRONOSTICS_946 if r946[c]["publiable"]]
    p954 = [c for c in PRONOSTICS_954 if r954[c]["publiable"]]
    a946 = [c for c in PRONOSTICS_946 if r946[c]["publiable_ancien"]]
    a954 = [c for c in PRONOSTICS_954 if r954[c]["publiable_ancien"]]
    tout = {**r946, **r954}
    out = {"nom": CO.DIVS[div], "modele": i5["modele_retenu"], "recalage_retenu": sorted(i6.get("recalage_retenu", [])),
           "pronostics_945_946": r946, "pronostics_954": r954,
           "publiables_945_946": p946, "publiables_954": p954,
           "anciens_publiables_945_946": a946, "anciens_publiables_954": a954,
           "ancien_verdict_conforme": {"946": a946 == list(i6.get("publiables", [])),
                                       "954": a954 == list(i54.get("publiables", []))},
           "deviennent_publiables": [c for c, r in tout.items() if r["changement"] == "devient publiable"],
           "retires": [c for c, r in tout.items() if r["changement"] == "retiré"],
           "duree_s": round(time.time() - t0, 1)}
    journal(f"== {div} {CO.DIVS[div]} ({out['duree_s']} s)")
    journal(f"   945/946 : {', '.join(p946) or 'aucun'}")
    journal(f"   954     : {', '.join(p954) or 'aucun'}")
    journal(f"   deviennent publiables : {', '.join(out['deviennent_publiables']) or 'aucun'} ; "
            f"retirés : {', '.join(out['retires']) or 'aucun'}")
    return out


def main(argv: list[str]) -> int:
    def lire(nom):
        with open(os.path.join(ICI, nom), encoding="utf-8") as f:
            return json.load(f)

    t0 = time.time()
    e945, e946, e954 = (lire("etude_modele_foot.json"), lire("etude_recalage_foot.json"),
                        lire("etude_nouveaux_foot.json"))
    divs = [a for a in argv if a in CO.DIVS] or list(CO.DIVS)
    doc = {"paquet": 968, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "transparence": __doc__.split("TRANSPARENCE :", 1)[1].split("RÈGLE", 1)[0].strip(),
           "date": dt.date.today().isoformat(),
           "test": {"tirages": CA.B_TIRAGES, "graine": CA.GRAINE, "quantile": CA.QUANTILE,
                    "pente_min": CA.PENTE_MIN, "pente_max": CA.PENTE_MAX},
           "pronostics_945_946": list(PRONOSTICS_946), "pronostics_954": list(PRONOSTICS_954), "championnats": {}}
    if os.path.exists(SORTIE) and divs != list(CO.DIVS):
        with open(SORTIE, encoding="utf-8") as f:
            doc["championnats"] = json.load(f).get("championnats", {})

    def journal(t):
        print(t, flush=True)

    for div in divs:
        doc["championnats"][div] = etudier(div, e945, e946, e954, journal)
        doc["championnats"] = {d: doc["championnats"][d] for d in CO.DIVS if d in doc["championnats"]}
        doc["publiables_945_946"] = {d: v["publiables_945_946"] for d, v in doc["championnats"].items()}
        doc["publiables_954"] = {d: v["publiables_954"] for d, v in doc["championnats"].items()}
        doc["duree_s"] = round(time.time() - t0)
        with open(SORTIE, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
    journal(f"écrit : foot/etude_calibration_foot.json ({doc['duree_s']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
