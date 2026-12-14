#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_coupes_v2_foot.py — paquet 983 : les Coupes d'Europe, version 2 (toutes les équipes, modèle recalé).

    python foot/etude_coupes_v2_foot.py                     # refuse de juger si les données sont incomplètes
    python foot/etude_coupes_v2_foot.py --malgre-absences   # juge même s'il manque des saisons ou un championnat

RÈGLE (écrite le 14/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite — décisions de Lucas du
14/12/2026 : « On n'aura jamais le nombre de matchs nécessaire sachant que les équipes changent régulièrement. On
doit avoir absolument les Coupes d'Europe. » et « Il faut absolument continuer d'améliorer la Ligue des champions »)

0. CE QUI EST DÉJÀ CONNU, NOIR SUR BLANC. La période 2021-22 → 2025-26 A DÉJÀ SERVI UNE FOIS : l'étude 966 y a été
   jugée le 14/12/2026 et ses résultats sont connus (Ligue des champions : 541 matchs jugés sur 753, gain de log
   loss du 1N2 +0,0598 mais pente de calibration 1,405, donc refusé : modèle trop prudent ; Ligue Europa : 363 sur
   799, gain +0,0079 ; Conference League : 115 sur 729, gain +0,0089, moitiés de signes contraires). La version 2
   est jugée DE NOUVEAU sur cette même période : ce n'est plus un jugement vierge. L'idée même du recalage vient de
   ce premier jugement. Pour limiter ce biais, TOUT ce qui se règle (options du modèle, niveaux, recalage) est
   appris sur les saisons d'apprentissage 2011-12 → 2020-21 seulement, par une procédure fixée ici, sans aucun
   choix fait à la main d'après 2021-26 ; et le suivi en direct, avec sa règle de retrait (point 9), reste le seul
   juge sans mémoire. Cette étude est lancée UNE fois ; on ne retouche pas la règle après avoir vu le résultat.

1. Les coupes sont jugées SÉPARÉMENT : Ligue des champions (CL), Ligue Europa (EL), Conference League (ECL).
2. Données : résultats des coupes (ESPN, depuis 2011-12) ; championnats football-data : les 7 publiés, les 6
   « données » du paquet 964 et 10 de plus tirés de la page « new leagues » (Autriche, Suisse, Danemark, Norvège,
   Suède, Pologne, Roumanie, Russie, Irlande, Finlande). Seuls les scores sont lus. Réglages des modèles de
   championnat : gelés (etude_modele_foot.json) pour les 7 publiés ; fixés d'avance pour tous les autres
   (ξ = 0,0015, pen = 4, δ = 0,2, w = 0).
3. TOUS les matchs joués sont jugés. Reconnaissance d'un nom : celle du 966 (table des noms, sinon nom normalisé,
   difflib ratio ≥ 0,85 et 0,1 d'avance). Une équipe non reconnue (championnat absent : Kazakhstan, Israël, Chypre,
   Croatie, Serbie…) prend le niveau « championnat inconnu » (INC), appris comme les autres décalages de niveau,
   plus sa forme de coupe : ses matchs de coupe joués avant le lundi du match depuis le 1er juillet de
   l'avant-dernière saison, comparés à l'attendu d'une équipe inconnue moyenne, rétrécis par K = 6 buts fictifs
   (formules dans foot/coupes_v2_foot.py). Une équipe reconnue dont le championnat n'a pas assez d'historique ce
   lundi-là prend la moyenne de son championnat. La couverture est comptée avant (critère du 966, 13 championnats)
   et après.
4. Modèle : celui du 966 (force centrée dans le championnat le lundi + niveau du championnat, pénalité L2 de force
   4, référence Premier League = 0, c et h par coupe, ρ sur l'apprentissage ; la Conference League, née en 2021-22,
   prend c, h, h_ko et le recalage de la Ligue Europa), avec en plus cinq options. Chaque option est retenue ou
   écartée AUTOMATIQUEMENT, dans cet ordre fixe, sur le rejeu glissant de l'apprentissage (point 5) : elle est
   retenue si elle fait baisser la somme des trois log loss (1N2 + plus de 2,5 buts + les deux marquent, moyenne
   par match, coupes confondues) d'au moins 0,001 ET de plus de 2 erreurs types (écart mesuré match par match), les
   options déjà retenues restant en place :
     a. etirement : un coefficient β sur l'écart de force des équipes ;
     b. phase : un avantage du terrain propre à la phase finale (1er février → 30 juin), par coupe ;
     c. retour : match retour (même affiche inversée dans la même coupe, 40 jours au plus avant) : deux coefficients
        communs aux coupes (niveau de buts, avantage du terrain) ;
     d. recence : poids 0,85 par saison d'ancienneté dans l'apprentissage des niveaux ;
     e. forme_connus : la forme de coupe (point 3) ajoutée aussi aux équipes des championnats connus.
   Le modèle s'apprend en deux passes fixées d'avance : niveaux sans forme, formes d'après ces niveaux, puis niveaux
   définitifs avec les formes.
5. Rejeu glissant de l'apprentissage : chaque saison de 2015-16 à 2020-21 est prédite par un modèle appris sur les
   seules saisons d'apprentissage qui la précèdent (au moins quatre). Aucun match de 2021-26 n'y entre.
6. Recalage par coupe, appris sur les prédictions de ce rejeu glissant (options retenues), puis GELÉ : 1N2 : un
   exposant α (p_k ∝ p_k^α, α > 1 étire les %) ; plus de 2,5 buts et les deux marquent : logit(p') = a + b·logit(p).
   Maximum de vraisemblance. Une coupe avec moins de 200 matchs dans le rejeu hérite (ECL ← EL), sinon reste
   neutre (α = 1, a = 0, b = 1). Le recalage est toujours appliqué.
7. Apprentissage final : 2011-12 → 2020-21. Jugement : 2021-22 → 2025-26, en deux moitiés (2021-23 et 2023-26).
   Référence naïve : celle du 966 (fréquences de la coupe sur les 3 ans précédant chaque lundi ; moins de 100
   matchs : celles de la Ligue Europa). Matchs annulés ou sans score : exclus. Le score est celui d'ESPN (une
   prolongation éventuelle y est comprise : limite connue, quelques matchs par saison).
8. PUBLICATION « EN RODAGE » (décision de Lucas, comme la NBA du basket) : un pronostic (1N2, plus de 2,5 buts, les
   deux marquent) d'une coupe est publié en rodage si, sur le jugement, le modèle recalé bat le naïf : gain de log
   loss > 0 sur l'ensemble ET dans chaque moitié, ET calibration acceptée par le test de foot/calibration_foot.py
   (ECE observée ≤ quantile 95 % de 2 000 tirages, graine fixe 968 ; pente de calibration dont l'intervalle à 95 %
   contient 1 ou qui vaut entre 0,8 et 1,25). Le nombre de matchs n'est PLUS bloquant (on publie et on mesure en
   direct) ; il est affiché partout, avec la mention « en rodage ».
9. EN DIRECT : chaque % est figé au coup d'envoi puis comparé au résultat. La règle de retrait des championnats
   (previsions_foot.retraits : log loss pire que le naïf du moment de plus de 2 erreurs types) s'applique par coupe
   et par pronostic dès 150 matchs suivis, puis par paliers de 50 (200, 250…), une fois par palier. Un pronostic
   retiré ne revient qu'après une nouvelle étude.
10. Jugement refusé (rien n'est jugé) tant que l'historique des coupes n'est pas lu jusqu'à la fin du jugement, que
   la table des noms manque ou qu'un des 13 championnats du 966 est vide ; s'il manque des saisons ou un des 10
   nouveaux championnats, l'étude refuse aussi, sauf demande explicite (--malgre-absences : ses équipes passent
   alors par le repli du point 3, et l'absence est écrite dans le résultat).

Sortie : foot/etude_coupes_v2_foot.json (aucun nom d'équipe) : résultats par coupe et par pronostic (v2 recalé, v2
brut, rappel du 966), « publiables », couverture avant / après, options retenues, paramètres gelés et recalage pour
la production, bilan par coupe pour la page.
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
import coupes_v2_foot as C2  # noqa: E402
import etude_coupes_foot as EC  # noqa: E402
import etude_modele_foot as EM  # noqa: E402
import modele_foot as MO  # noqa: E402

COUPES = dict(EC.COUPES)
HERITE = dict(EC.HERITE)
NAIF_SECOURS, NAIF_MIN = EC.NAIF_SECOURS, EC.NAIF_MIN
APPRENTISSAGE = list(EC.APPRENTISSAGE)
JUGEMENT = list(EC.JUGEMENT)
MOITIES = EC.MOITIES
PLIS = APPRENTISSAGE[4:]                                 # 2015-16 → 2020-21
FIN_JUGEMENT = EC.FIN_JUGEMENT
REFERENCE = EC.REFERENCE
PEN_NIVEAU = EC.PEN_NIVEAU
REGLAGE_DONNEES = dict(EC.REGLAGE_DONNEES)
PRONOSTICS = ("1n2", "plus2.5", "btts")
DIVS_966 = list(CO.DIVS) + list(CO.DIVS_DONNEES)
RETRAIT_MIN, RETRAIT_PAS = 150, 50
SORTIE = os.path.join(ICI, "etude_coupes_v2_foot.json")
SORTIE_966 = os.path.join(ICI, "etude_coupes_foot.json")


def reglages_geles(doc_modele: dict) -> dict:
    """{championnat: {xi, pen, delta, w}} : les 13 du 966 et les 10 nouveaux (réglage fixé d'avance)."""
    out = EC.reglages_geles(doc_modele)
    for div in CO.DIVS_NOUVEAUX:
        out[div] = dict(REGLAGE_DONNEES)
    return out


def reference_naive(tous: list[dict], coupes, naif_secours: str):
    """La référence naïve du 966 : fréquences de la coupe sur les 3 ans avant le lundi (secours : une autre coupe)."""
    hist = {c: (np.array([m["o"] for m in tous if m["coupe"] == c]),
                np.array([m["x"] for m in tous if m["coupe"] == c]),
                np.array([m["y"] for m in tous if m["coupe"] == c])) for c in set(coupes) | {naif_secours}}
    memo: dict = {}

    def naif(c, L):
        if (c, L) not in memo:
            v = None
            for source in (c, naif_secours):
                o, x, y = hist.get(source, (np.array([]),) * 3)
                k = (o < L) & (o >= L - 3 * 365) if len(o) else np.array([], dtype=bool)
                if k.sum() >= NAIF_MIN:
                    x, y = x[k], y[k]
                    v = {"1": float(np.mean(x > y)), "N": float(np.mean(x == y)), "2": float(np.mean(x < y)),
                         "btts": float(np.mean((x > 0) & (y > 0))), 2.5: float(np.mean(x + y > 2.5))}
                    break
            memo[(c, L)] = v
        return memo[(c, L)]
    return naif


def _mesure(jug: list[dict], cle: str, moities) -> dict:
    lm, ln = EM.pertes(jug, cle)
    mi = [np.array([i for i, l in enumerate(jug) if l["s"] in set(m)], dtype=int) for m in moities]
    r = {"n": len(jug), "gain": round(float((ln - lm).mean()), 5),
         "gain_moities": [round(float((ln - lm)[i].mean()), 5) if len(i) else None for i in mi],
         "n_moities": [int(len(i)) for i in mi],
         "ll_modele": round(float(lm.mean()), 5), "ll_naif": round(float(ln.mean()), 5),
         "ece_modele": round(EM.ece(jug, cle), 4)}
    cal = CA.arrondi(CA.tester_lignes(jug, cle))
    r.update({"seuil_q95": cal["seuil_q95"], "p_valeur": cal["p_valeur"], "ece_ok": cal["ece_ok"],
              "pente": cal["pente"], "pente_ic95": cal["pente_ic95"], "pente_ok": cal["pente_ok"],
              "calibration_ok": cal["ok"]})
    r["publiable"] = bool(r["n"] > 0 and r["gain"] > 0 and all(g is not None and g > 0 for g in r["gain_moities"])
                          and r["calibration_ok"])
    return r


def _gain(jug: list[dict], cle: str) -> dict:
    if not jug:
        return {"n": 0, "gain": None}
    lm, ln = EM.pertes(jug, cle)
    return {"n": len(jug), "gain": round(float((ln - lm).mean()), 5)}


def _tranches(couples, n_min: int = 30) -> list[dict]:
    t: dict = {}
    for p, o in couples:
        k = min(int(p * 10), 9)
        v = t.setdefault(k, [0, 0.0, 0])
        v[0] += 1
        v[1] += p
        v[2] += 1 if o else 0
    return [{"tranche": f"{10 * k}-{10 * k + 10}", "n": v[0], "annonce": round(100 * v[1] / v[0], 1),
             "realise": round(100 * v[2] / v[0], 1)} for k, v in sorted(t.items()) if v[0] >= n_min]


def bilan(jug: list[dict], saisons: list) -> dict:
    """Le bilan d'une coupe pour la page (mêmes clés que foot/bilan_historique_foot.json)."""
    if not jug:
        return {}
    s0, s1 = saisons[0], saisons[-1]
    return {"saisons": f"20{s0[:2]}-{s0[2:]} → 20{s1[:2]}-{s1[2:]}", "n": len(jug),
            "brier_1n2": round(float(np.mean([sum((l["p"][o] - (l["r"] == o)) ** 2 for o in "1N2") for l in jug])), 4),
            "brier_1n2_naif": round(float(np.mean([sum((l["nv"][o] - (l["r"] == o)) ** 2 for o in "1N2") for l in jug])), 4),
            "favori_gagne": round(100 * float(np.mean([max("1N2", key=lambda o: l["p"][o]) == l["r"] for l in jug])), 1),
            "calibration_1n2": _tranches((l["p"][o], l["r"] == o) for l in jug for o in "1N2")}


def etudier(championnats: dict, reglages: dict, noms: dict, doc_coupes: dict, coupes=COUPES, herite=HERITE,
            apprentissage=APPRENTISSAGE, jugement=JUGEMENT, moities=MOITIES, plis=PLIS, reference=REFERENCE,
            pen_niveau=PEN_NIVEAU, divs_avant=DIVS_966, naif_secours=NAIF_SECOURS, recalage_min=C2.RECALAGE_MIN,
            journal=lambda t: None) -> dict:
    """Le cœur de l'étude (aucun fichier lu ni écrit). championnats = {div: modele_foot.Championnat}."""
    garde = set(apprentissage) | set(jugement)
    tous = EC.matchs_joues(doc_coupes, coupes)
    ms = [m for m in tous if m["s"] in garde]
    divs = list(championnats)

    # 1. lignes de base : tous les matchs (reconnaissance, forces de championnat, repli « INC »)
    lignes = C2.preparer(ms, championnats, reglages, noms, divs_avant=divs_avant, journal=journal)
    app = [l for l in lignes if l["s"] in set(apprentissage)]

    # 2. options, sur le rejeu glissant de l'apprentissage SEULEMENT
    options, detail, rejeu = C2.choisir_options(app, divs, reference, pen_niveau, apprentissage, plis, herite,
                                                journal=journal)
    # 3. recalage par coupe, sur ce même rejeu, puis gelé
    recal = C2.apprendre_recalage(rejeu, list(coupes), herite, n_min=recalage_min)
    for c in coupes:
        journal(f"  recalage {c} : α = {recal[c]['alpha']} ; plus 2,5 {recal[c]['binaires']['plus2.5']} ; "
                f"les deux marquent {recal[c]['binaires']['btts']} (n = {recal[c]['n']}"
                + (f", hérité de {recal[c]['herite_de']}" if recal[c].get("herite_de") else "") + ")")

    # 4. modèle final appris sur l'apprentissage ; formes de toutes les lignes (seulement d'après le passé de chacune)
    p0, p1, avec = C2.modele(app, lignes, divs, reference, pen_niveau, options, herite)
    journal(f"  apprentissage : {p1['n']} matchs ; ρ = {p1['rho']} ; β = {p1['beta']} ; niveau INC = "
            f"{p1['decalages'][C2.INCONNU]}")

    # 5. jugement, coupe par coupe
    naif = reference_naive(tous, coupes, naif_secours)
    resultats = {}
    for c, nom in coupes.items():
        cv: dict = {}
        for l in lignes:
            if l["coupe"] == c:
                v = cv.setdefault(l["s"], {"joues": 0, "juges_avant": 0, "deux_connues": 0, "juges": 0})
                v["joues"] += 1
                v["juges_avant"] += l["avant"]
                v["deux_connues"] += l["connus"] == 2
        brut, sans_naif = [], 0
        for l in avec:
            if l["coupe"] != c or l["s"] not in set(jugement) or c not in p1["coupes"]:
                continue
            nv = naif(c, l["L"])
            if nv is None:
                sans_naif += 1
                continue
            cv[l["s"]]["juges"] += 1
            brut.append({**C2.issue(l, C2.predire(p1, l)), "nv": nv})
        jug = [{**l, "p": C2.recaler(l["p"], recal[c])} for l in brut]
        for l in avec:                                      # les saisons d'apprentissage sont toutes « jugeables »
            if l["coupe"] == c and l["s"] not in set(jugement):
                cv[l["s"]]["juges"] += 1
        pron = {}
        for cle in PRONOSTICS:
            if not jug:
                pron[cle] = {"n": 0, "publiable": False}
                continue
            r = _mesure(jug, cle, moities)
            b = _mesure(brut, cle, moities)
            r["brut"] = {k: b[k] for k in ("gain", "gain_moities", "ece_modele", "seuil_q95", "pente", "pente_ic95",
                                           "calibration_ok")}
            r["perimetre_966"] = _gain([l for l in jug if l["avant"]], cle)
            r["avec_equipe_inconnue"] = _gain([l for l in jug if l["connus"] < 2], cle)
            pron[cle] = r
        cj = [cv[s] for s in jugement if s in cv]
        joues = sum(v["joues"] for v in cj)
        juges = sum(v["juges"] for v in cj)
        avant = sum(v["juges_avant"] for v in cj)
        for v in cv.values():
            v["taux"] = round(v["juges"] / v["joues"], 4) if v["joues"] else None
        resultats[c] = {"nom": nom, "en_rodage": True, "pronostics": pron,
                        "publiables": [k for k in PRONOSTICS if pron[k]["publiable"]],
                        "couverture": dict(sorted(cv.items())),
                        "couverture_jugement": {"joues": joues, "juges": juges,
                                                "taux": round(juges / joues, 4) if joues else None,
                                                "juges_avant": avant,
                                                "taux_avant": round(avant / joues, 4) if joues else None},
                        "sans_reference_naive": sans_naif, "historique": bilan(jug, jugement)}
        journal(f"== {c} {nom} : {juges} matchs jugés sur {joues} joués (avant, critère du 966 : {avant}) ; "
                f"publiables en rodage : {', '.join(resultats[c]['publiables']) or 'aucun'}")
        for cle in PRONOSTICS:
            r = pron[cle]
            if not r["n"]:
                continue
            journal(f"   {cle:8} v2 recalé : gain {r['gain']:+.5f} (moitiés {r['gain_moities']}) ; ECE "
                    f"{r['ece_modele']} (seuil {r['seuil_q95']}) ; pente {r['pente']} {r['pente_ic95']} → "
                    f"{'PUBLIABLE en rodage' if r['publiable'] else 'non publié'}")
            journal(f"            v2 brut   : gain {r['brut']['gain']:+.5f} (moitiés {r['brut']['gain_moities']}) ; "
                    f"pente {r['brut']['pente']} {r['brut']['pente_ic95']}")
            pa, pi = r["perimetre_966"], r["avec_equipe_inconnue"]
            journal(f"            matchs déjà jugeables par le 966 : {pa['n']} (gain {pa['gain']}) ; avec une équipe "
                    f"« inconnue » : {pi['n']} (gain {pi['gain']})")
    return {"options": options, "choix_options": detail, "recalage": recal, "parametres": p1, "parametres_forme": p0,
            "k_forme": C2.K_FORME, "coupes": resultats}


def manques(championnats: dict, noms: dict, doc_coupes: dict) -> tuple[list[str], list[str], list[str]]:
    """(bloquants, absences, notes) : ce qui empêche le jugement ; les absences ne bloquent pas avec
    --malgre-absences ; les notes ne bloquent jamais (elles sont écrites dans le résultat)."""
    bloquants, absences, notes = [], [], []
    for c in COUPES:
        lu = (doc_coupes.get("jusqua") or {}).get(c)
        if not lu or lu < FIN_JUGEMENT:
            bloquants.append(f"historique {c} lu jusqu'au {lu or 'néant'} (il faut {FIN_JUGEMENT})")
    if not noms:
        bloquants.append("table des noms ESPN absente")
    attendues = [CO.PREMIERE_SAISON] + APPRENTISSAGE + JUGEMENT
    for d in DIVS_966:
        ch = championnats.get(d)
        if ch is None or len(ch.j) == 0:
            bloquants.append(f"championnat {d} sans données")
            continue
        abs_ = [s for s in attendues if s not in ch.equipes_saison]
        if abs_:
            absences.append(f"{d} : {', '.join(abs_)}")
    for d in CO.DIVS_NOUVEAUX:
        ch = championnats.get(d)
        if ch is None or len(ch.j) == 0:
            absences.append(f"{d} : nouveau championnat sans données (ses équipes passent par le repli « inconnu »)")
        elif not (noms or {}).get(d):
            notes.append(f"{d} : aucun nom ESPN relié (reconnaissance par le nom normalisé seulement)")
    return bloquants, absences, notes


def rappel_966() -> dict:
    """Les chiffres du premier jugement (966), s'ils sont dans le dépôt : pour l'affichage avant / après."""
    try:
        doc = json.load(open(SORTIE_966, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for c, v in (doc.get("coupes") or {}).items():
        out[c] = {k: {x: r.get(x) for x in ("n", "gain", "gain_moities", "pente", "calibration_ok", "publiable")}
                  for k, r in (v.get("pronostics") or {}).items()}
    return out


def charger_championnats() -> dict:
    out = {}
    for d in DIVS_966 + list(CO.DIVS_NOUVEAUX):
        ch = MO.Championnat(CO.charger(d))
        if len(ch.j) or d in DIVS_966:
            out[d] = ch
    return out


def main(argv: list[str]) -> int:
    import espn_foot as ES

    def journal(t):
        print(t, flush=True)

    t0 = time.time()
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        reglages = reglages_geles(json.load(f))
    championnats = charger_championnats()
    noms, doc_coupes = ES.charger_noms(), ES.charger_coupes()
    doc = {"paquet": 983, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(), "reglages_championnats": {d: reglages[d] for d in championnats},
           "retrait": {"des": RETRAIT_MIN, "pas": RETRAIT_PAS}}
    bloquants, absences, notes = manques(championnats, noms, doc_coupes)
    doc["absences"], doc["notes"] = absences, notes
    for x in notes:
        journal(f"  note — {x}")
    if absences and "--malgre-absences" not in argv:
        bloquants += [f"absence — {a}" for a in absences]
    if bloquants:
        doc.update({"etat": "donnees_incompletes", "manques": bloquants,
                    "coupes": {c: {"nom": n, "publiables": []} for c, n in COUPES.items()}})
        journal("Jugement refusé : données incomplètes (rien n'a été jugé, à relancer plus tard).")
        for b in bloquants:
            journal(f"  - {b}")
        print("::warning::étude des coupes v2 : données incomplètes, rien n'a été jugé")
    else:
        doc["etat"] = "juge"
        pleins = {d: ch for d, ch in championnats.items() if len(ch.j)}
        doc.update(etudier(pleins, reglages, noms, doc_coupes, journal=journal))
        avant = rappel_966()
        doc["rappel_966"] = avant
        for c in COUPES:
            for cle, r in (avant.get(c) or {}).items():
                journal(f"   rappel 966 {c} {cle:8} : n = {r.get('n')}, gain {r.get('gain')}, pente {r.get('pente')}, "
                        f"publiable : {r.get('publiable')}")
    doc["duree_s"] = round(time.time() - t0)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    journal(f"écrit : foot/etude_coupes_v2_foot.json ({doc['etat']}, {doc['duree_s']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
