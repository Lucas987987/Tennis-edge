#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_coupes_foot.py — paquet 966 : l'algo foot est-il publiable en Coupes d'Europe, coupe par coupe ?

    python foot/etude_coupes_foot.py                     # refuse de juger si les données sont incomplètes
    python foot/etude_coupes_foot.py --malgre-absences   # juge même s'il manque des saisons d'un championnat

RÈGLE (écrite le 13/12/2026 AVANT tout calcul, non modifiable ensuite — décidée par Lucas :
« le niveau des coupes est différent, on doit les séparer ; on baisse le seuil »)

Données : résultats des coupes (ESPN, depuis 2011-12) et des 13 championnats football-data (les 7 publiés et les 6
collectés comme données : Portugal, Pays-Bas, Belgique, Écosse, Turquie, Grèce). Seuls les scores sont lus.

1. Les coupes sont jugées SÉPARÉMENT : Ligue des champions (CL), Ligue Europa (EL), Conference League (ECL).
2. Modèle : pour un match de coupe de la semaine du lundi L, chaque équipe prend sa force dans son championnat
   (modèle de championnat réajusté sur les matchs joués avant L ; réglages gelés de etude_modele_foot.json pour les 7
   championnats publiés ; pour les 6 championnats « données », réglages fixés d'avance : ξ = 0,0015, pen = 4,
   δ = 0,2, w = 0), centrée sur la moyenne de son championnat cette saison, plus un décalage de niveau par
   championnat (attaque et défense) appris par maximum de vraisemblance de Poisson sur l'apprentissage (pénalité L2
   de force 4 vers 0, référence Premier League = 0), plus c et h par coupe ; ρ estimé sur l'apprentissage. La
   Conference League n'existe que depuis 2021-22 : elle prend les c et h de la Ligue Europa (fixé d'avance).
3. Apprentissage : saisons de coupe 2011-12 → 2020-21 (une saison va du 1er juillet au 30 juin).
   Jugement UNIQUE : 2021-22 → 2025-26, en deux moitiés (2021-23 et 2023-26).
4. Référence naïve : fréquences de la coupe sur les 3 ans précédant chaque lundi (1/N/2, plus de 2,5 buts, les deux
   marquent), tous matchs joués de la coupe. Si la coupe a moins de 100 matchs sur ces 3 ans (débuts de la
   Conference League), la référence prend les fréquences de la Ligue Europa (fixé d'avance).
5. Un pronostic (1N2, plus 2,5, les deux marquent) est PUBLIABLE dans une coupe si le modèle bat le naïf : gain de
   log loss ≥ 0,001 sur ≥ 500 matchs jugés (seuil baissé par Lucas), gain > 0 dans chaque moitié, et calibration
   acceptée par le test de foot/calibration_foot.py : l'ECE observée ne dépasse pas le quantile 95 % des ECE de
   2 000 tirages des issues selon les % annoncés (graine fixe 968), ET la pente de calibration a un intervalle à
   95 % qui contient 1 ou vaut entre 0,8 et 1,25.
   (Point modifié le 14/12/2026, paquet 968, AVANT tout calcul sur données réelles — cette étude n'a encore jamais
   été lancée : l'ancien contrôle « ECE du modèle ≤ ECE du naïf + 0,01 » était injuste, le naïf ayant une ECE
   quasi nulle par construction ; il est remplacé par le même test que pour les championnats, sans exception.)
6. Seuls les matchs dont les DEUX équipes sont reconnues sont jugés ; le taux de couverture est compté et publié par
   coupe et par saison. Reconnaissance d'un nom ESPN : d'abord la table des noms ESPN → football-data
   (charger_noms(), tous championnats) ; sinon le nom normalisé (accents, « FC », « AFC », « SC », tirets…) est
   comparé aux équipes football-data des championnats la saison du match : retenu seulement si une seule équipe
   correspond nettement (difflib ratio ≥ 0,85 et 0,1 d'avance sur la deuxième). Dans le doute : pas reconnue.
7. Matchs annulés (« annule ») ou sans score : exclus. Le score est celui donné par ESPN.
8. Jugement refusé (rien n'est jugé, à relancer plus tard) tant que l'historique des coupes n'est pas lu jusqu'à la
   fin du jugement, ou qu'un championnat ou la table des noms manque.

Sortie : foot/etude_coupes_foot.json (aucun nom d'équipe) : résultats par coupe, champ « publiables », couverture,
et paramètres gelés pour la production (décalages par championnat, c et h par coupe, ρ).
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
import coupes_foot as CF  # noqa: E402
import etude_modele_foot as EM  # noqa: E402
import modele_foot as MO  # noqa: E402

COUPES = {"CL": "Ligue des champions", "EL": "Ligue Europa", "ECL": "Conference League"}
HERITE = {"ECL": "EL"}
NAIF_SECOURS = "EL"
NAIF_MIN = 100
APPRENTISSAGE = ["1112", "1213", "1314", "1415", "1516", "1617", "1718", "1819", "1920", "2021"]
JUGEMENT = ["2122", "2223", "2324", "2425", "2526"]
MOITIES = (["2122", "2223"], ["2324", "2425", "2526"])
FIN_JUGEMENT = "2026-06-30"
REFERENCE = "E0"
PEN_NIVEAU = 4.0
REGLAGE_DONNEES = {"xi": 0.0015, "pen": 4.0, "delta": 0.2, "w": 0.0}
PRONOSTICS = ("1n2", "plus2.5", "btts")
N_MIN = 500
GAIN_MIN = 0.001
SORTIE = os.path.join(ICI, "etude_coupes_foot.json")


def reglages_geles(doc_modele: dict) -> dict:
    """{championnat: {xi, pen, delta, w}} : les 7 publiés (etude_modele_foot.json) et les 6 « données »."""
    out = {}
    for div, v in doc_modele.get("championnats", {}).items():
        r = v["reglages"]
        out[div] = {"xi": r["xi"], "pen": r["pen"], "delta": r["delta"],
                    "w": r["w_C"] if v.get("modele_retenu") == "C" else 0.0}
    for div in CO.DIVS_DONNEES:
        out[div] = dict(REGLAGE_DONNEES)
    return out


def matchs_joues(doc_coupes: dict, coupes) -> list[dict]:
    """Les matchs de coupe terminés avec un score (ni annulés, ni à venir), dans l'ordre des dates."""
    out = []
    for c in coupes:
        for _id, m in sorted((doc_coupes.get("matchs", {}).get(c) or {}).items()):
            if len(m) < 6 or m[5] != "post" or m[3] is None or m[4] is None:
                continue
            jour = str(m[0])[:10]
            o = MO.jour(jour)
            out.append({"coupe": c, "o": o, "L": CF.lundi(o), "s": CF.saison_du(jour), "dom": m[1], "ext": m[2],
                        "x": int(m[3]), "y": int(m[4])})
    out.sort(key=lambda r: (r["o"], r["coupe"]))
    return out


def etudier(championnats: dict, reglages: dict, noms: dict, doc_coupes: dict, coupes=COUPES, herite=HERITE,
            apprentissage=APPRENTISSAGE, jugement=JUGEMENT, moities=MOITIES, reference=REFERENCE,
            pen_niveau=PEN_NIVEAU, n_min=N_MIN, naif_secours=NAIF_SECOURS, journal=lambda t: None) -> dict:
    """Le cœur de l'étude (aucun fichier lu ni écrit). championnats = {div: modele_foot.Championnat}."""
    garde = set(apprentissage) | set(jugement)
    tous = matchs_joues(doc_coupes, coupes)
    ms = [m for m in tous if m["s"] in garde]

    # 1. reconnaissance des noms (une fois par nom et par saison)
    cache: dict = {}
    par_saison: dict = {}

    def qui(nom, s):
        if (nom, s) not in cache:
            if s not in par_saison:
                par_saison[s] = {d: ch.equipes_saison.get(s, set()) for d, ch in championnats.items()}
            cache[(nom, s)] = CF.reconnaitre(nom, noms, par_saison[s])
        return cache[(nom, s)]

    besoins: dict = {}
    for m in ms:
        m["rd"], m["re"] = qui(m["dom"], m["s"]), qui(m["ext"], m["s"])
        if m["rd"] and m["re"]:
            for d, _fd in (m["rd"], m["re"]):
                besoins.setdefault(d, set()).add((m["L"], m["s"]))

    # 2. forces de championnat, seulement aux lundis où le championnat a une équipe en coupe (départ à chaud)
    forces: dict = {}
    for d in sorted(besoins):
        t0, init, k = time.time(), None, 0
        for L, s in sorted(besoins[d]):
            f, par = CF.forces_centrees(championnats[d], L, reglages[d], s, init=init)
            if par is not None:
                init, forces[(d, L, s)] = par, f
                k += 1
        journal(f"  {d} : {k} ajustements en {time.time() - t0:.0f} s")

    # 3. lignes jugeables
    couverture = {c: {} for c in coupes}
    lignes = []
    for m in ms:
        cv = couverture[m["coupe"]].setdefault(m["s"], {"joues": 0, "reconnus": 0, "juges": 0})
        cv["joues"] += 1
        if not (m["rd"] and m["re"]):
            continue
        cv["reconnus"] += 1
        fd_, fe_ = forces.get((m["rd"][0], m["L"], m["s"])), forces.get((m["re"][0], m["L"], m["s"]))
        if not fd_ or not fe_ or m["rd"][1] not in fd_ or m["re"][1] not in fe_:
            continue
        cv["juges"] += 1
        lignes.append({"coupe": m["coupe"], "s": m["s"], "L": m["L"], "x": m["x"], "y": m["y"],
                       "dom": (m["rd"][0],) + fd_[m["rd"][1]], "ext": (m["re"][0],) + fe_[m["re"][1]]})
    for c in coupes:
        for cv in couverture[c].values():
            cv["taux"] = round(cv["juges"] / cv["joues"], 4) if cv["joues"] else None
        couverture[c] = dict(sorted(couverture[c].items()))

    # 4. apprentissage des niveaux
    app = [l for l in lignes if l["s"] in set(apprentissage)]
    params = CF.heriter(CF.apprendre(app, list(championnats), reference, pen_niveau), herite)
    journal(f"  apprentissage : {len(app)} matchs ; ρ = {params['rho']}")

    # 5. référence naïve : fréquences de la coupe sur les 3 ans avant chaque lundi
    hist = {c: (np.array([m["o"] for m in tous if m["coupe"] == c]),
                np.array([m["x"] for m in tous if m["coupe"] == c]),
                np.array([m["y"] for m in tous if m["coupe"] == c])) for c in set(coupes) | {naif_secours}}
    naifs: dict = {}

    def naif(c, L):
        if (c, L) not in naifs:
            v = None
            for source in (c, naif_secours):
                o, x, y = hist.get(source, (np.array([]),) * 3)
                k = (o < L) & (o >= L - 3 * 365) if len(o) else np.array([], dtype=bool)
                if k.sum() >= NAIF_MIN:
                    x, y = x[k], y[k]
                    v = {"1": float(np.mean(x > y)), "N": float(np.mean(x == y)), "2": float(np.mean(x < y)),
                         "btts": float(np.mean((x > 0) & (y > 0))), 2.5: float(np.mean(x + y > 2.5))}
                    break
            naifs[(c, L)] = v
        return naifs[(c, L)]

    # 6. jugement unique, coupe par coupe
    resultats = {}
    for c, nom in coupes.items():
        jug, sans_naif = [], 0
        for l in lignes:
            if l["coupe"] != c or l["s"] not in set(jugement) or c not in params["coupes"]:
                continue
            nv = naif(c, l["L"])
            if nv is None:
                sans_naif += 1
                continue
            x, y = l["x"], l["y"]
            jug.append({"s": l["s"], "p": CF.predire(params, c, l["dom"], l["ext"]), "nv": nv,
                        "r": "1" if x > y else ("N" if x == y else "2"), "tot": x + y, "btts": bool(x > 0 and y > 0)})
        mi = [np.array([i for i, l in enumerate(jug) if l["s"] in set(m)], dtype=int) for m in moities]
        pron = {}
        for cle in PRONOSTICS:
            if not jug:
                pron[cle] = {"n": 0, "publiable": False}
                continue
            lm, ln = EM.pertes(jug, cle)
            r = {"n": len(jug), "gain": round(float((ln - lm).mean()), 5),
                 "gain_moities": [round(float((ln - lm)[i].mean()), 5) if len(i) else None for i in mi],
                 "n_moities": [int(len(i)) for i in mi],
                 "ll_modele": round(float(lm.mean()), 5), "ll_naif": round(float(ln.mean()), 5),
                 "ece_modele": round(EM.ece(jug, cle), 4), "ece_naif": round(EM.ece(jug, cle, naif=True), 4)}
            cal = CA.arrondi(CA.tester_lignes(jug, cle))
            r.update({"seuil_q95": cal["seuil_q95"], "p_valeur": cal["p_valeur"], "ece_ok": cal["ece_ok"],
                      "pente": cal["pente"], "pente_ic95": cal["pente_ic95"], "pente_ok": cal["pente_ok"],
                      "calibration_ok": cal["ok"]})
            r["publiable"] = bool(r["n"] >= n_min and r["gain"] >= GAIN_MIN
                                  and all(g is not None and g > 0 for g in r["gain_moities"])
                                  and r["calibration_ok"])
            pron[cle] = r
        cj = [couverture[c][s] for s in jugement if s in couverture[c]]
        joues = sum(v["joues"] for v in cj)
        resultats[c] = {"nom": nom, "pronostics": pron, "publiables": [k for k in PRONOSTICS if pron[k]["publiable"]],
                        "couverture": couverture[c],
                        "couverture_jugement": {"joues": joues, "juges": sum(v["juges"] for v in cj),
                                                "taux": round(sum(v["juges"] for v in cj) / joues, 4) if joues else None},
                        "sans_reference_naive": sans_naif}
        journal(f"== {c} {nom} : {len(jug)} matchs jugés sur {joues} joués ; publiables : "
                f"{', '.join(resultats[c]['publiables']) or 'aucun'}")
        for cle in PRONOSTICS:
            r = pron[cle]
            if r["n"]:
                journal(f"   {cle:8} gain {r['gain']:+.5f} (moitiés {r['gain_moities']}) ; ECE {r['ece_modele']} "
                        f"(seuil {r['seuil_q95']}) ; pente {r['pente']} {r['pente_ic95']}")
    return {"parametres": params, "coupes": resultats}


def manques(championnats: dict, noms: dict, doc_coupes: dict) -> tuple[list[str], list[str]]:
    """(bloquants, saisons absentes) : ce qui empêche un jugement unique honnête."""
    bloquants, absences = [], []
    for c in COUPES:
        lu = (doc_coupes.get("jusqua") or {}).get(c)
        if not lu or lu < FIN_JUGEMENT:
            bloquants.append(f"historique {c} lu jusqu'au {lu or 'néant'} (il faut {FIN_JUGEMENT})")
    if not noms:
        bloquants.append("table des noms ESPN absente")
    attendues = [CO.PREMIERE_SAISON] + APPRENTISSAGE + JUGEMENT
    for d, ch in championnats.items():
        if len(ch.j) == 0:
            bloquants.append(f"championnat {d} sans données")
            continue
        abs_ = [s for s in attendues if s not in ch.equipes_saison]
        if abs_:
            absences.append(f"{d} : {', '.join(abs_)}")
    return bloquants, absences


def main(argv: list[str]) -> int:
    import espn_foot as ES

    def journal(t):
        print(t, flush=True)

    t0 = time.time()
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        reglages = reglages_geles(json.load(f))
    championnats = {d: MO.Championnat(CO.charger(d)) for d in list(CO.DIVS) + list(CO.DIVS_DONNEES)}
    noms, doc_coupes = ES.charger_noms(), ES.charger_coupes()
    doc = {"paquet": 966, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(), "reglages_championnats": reglages}
    bloquants, absences = manques(championnats, noms, doc_coupes)
    doc["saisons_absentes"] = absences
    if absences and "--malgre-absences" not in argv:
        bloquants += [f"saisons absentes — {a}" for a in absences]
    if bloquants:
        doc.update({"etat": "donnees_incompletes", "manques": bloquants,
                    "coupes": {c: {"nom": n, "publiables": []} for c, n in COUPES.items()}})
        journal("Jugement refusé : données incomplètes (rien n'a été jugé, à relancer plus tard).")
        for b in bloquants:
            journal(f"  - {b}")
        print("::warning::étude des coupes : données incomplètes, rien n'a été jugé")
    else:
        doc["etat"] = "juge"
        doc.update(etudier(championnats, reglages, noms, doc_coupes, journal=journal))
    doc["duree_s"] = round(time.time() - t0)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    journal(f"écrit : foot/etude_coupes_foot.json ({doc['etat']}, {doc['duree_s']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
