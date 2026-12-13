#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_fiabilite_foot.py — paquet 960 : une note de fiabilité MESURÉE (v2) vaut-elle mieux que la note v1 ?

POURQUOI : la note v1 (paquet 949) est une formule : 100 − 4 × l'écart annoncé / réalisé de la tranche, − 4 par
match manquant sous 6, − 5 pour un promu. Les deux pénalités sont posées, pas mesurées. La note v2 (comme au
tennis) dit à quel point, dans des matchs SEMBLABLES rejoués, le % annoncé a collé au réel.

RÈGLE (écrite le 13/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite)

1. Rejeu du modèle de production, championnat par championnat : réglages gelés de l'étude 945, modèle B ou C
   retenu, recalages retenus par l'étude 946, réajusté chaque lundi sur les seuls matchs déjà joués. Le % jugé
   est le % PRINCIPAL du championnat (celui que porte la note v1) : le 1N2 quand il est publiable, sinon le
   premier pronostic publiable. « Favori » = l'issue au % le plus haut ; « réussite » = le favori s'est réalisé.
   Sur l'apprentissage, l'ajustement emploie la cible corrigée du diagnostic 959 (un match sans tirs cadrés
   garde ses buts pour cible) : sans elle, les % de Ligue 2 d'avant 2019 sont faussés par un défaut de code qui
   n'existe plus sur les saisons récentes. Sur le jugement, le code de production tel qu'il est.
2. Table construite UNIQUEMENT sur l'apprentissage 2011-12 → 2021-22. Matchs semblables : même championnat, même
   tranche du % le plus haut (< 40, 40-50, 50-60, 60-70, ≥ 70), même sens du favori, même contexte (début de
   saison = moins de 6 matchs joués cette saison par l'équipe la moins connue ; promu ou non). Erreur d'une
   case = moyenne de (réussite − % annoncé), lissée vers la case plus large avec K = 250 matchs :
   championnat → tranche → tranche × sens → tranche × sens × contexte. Aucun de ces choix (tranches, K, pente)
   n'est réglé sur des données : ils sont posés ici.
   Note v2 = 100 − 4 × |erreur lissée en points|, bornée entre 0 et 100 (même pente que la v1).
3. Jugement UNIQUE sur 2022-23 → 2025-26 (moitiés 2022-24 et 2024-26), chaque championnat indépendamment.
   Les matchs jugés sont classés par note ; tiers le plus haut et tiers le plus bas (égalités départagées par
   un tirage au sort de graine fixe 960, le même pour les deux notes). Dans un tiers, l'écart E est l'écart moyen
   |% annoncé − % réalisé| du favori par tranche de 10 points, pondéré par le nombre de matchs (une ECE, en
   points). Séparation S = E(tiers bas) − E(tiers haut) : positive quand la note classe bien la fiabilité.
4. Note de comparaison : la note v1 À ARMES ÉGALES, c'est-à-dire la formule v1 inchangée
   (previsions_foot.note_fiabilite) avec ses tranches mesurées sur l'apprentissage, comme la v2. La v1 publiée
   lit ses tranches sur 2022-2026, les saisons mêmes du jugement : elle connaît déjà les réponses, sa
   séparation y est flatteuse par construction ; elle est donnée pour information seulement.
5. La note v2 est RETENUE dans un championnat si, tout à la fois :
   - au moins 1 000 matchs jugés (donc au moins 300 par tiers) ;
   - S(v2) ≥ 1,0 point ;
   - S(v2) ≥ S(v1 à armes égales) + 1,0 point ;
   - S(v2) > 0 dans chaque moitié (tiers refaits dans chaque moitié).
   Sinon la note v1 reste en place dans ce championnat.
6. Pour information seulement (hors règle) : la log loss du % principal par tiers. Elle n'est pas le critère
   car elle récompense la force du favori (un match à 75 % a une meilleure log loss qu'un match à 40 %, même
   si les deux % sont exacts), pas le fait que le % annoncé colle au réel.
7. En production : table et paramètres gelés (foot/fiabilite_foot.py les lit dans ce JSON) ; nouvelle étude
   pour tout changement.

Sortie : foot/etude_fiabilite_foot.json (aucun nom d'équipe).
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
import bilan_historique_foot as BH  # noqa: E402
import collecte_foot as CO  # noqa: E402
import diagnostic_f2_foot as DG  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import fiabilite_foot as FI  # noqa: E402
import modele_foot as MO  # noqa: E402
import previsions_foot as PF  # noqa: E402

N_MIN, N_TIERS_MIN = 1000, 300
SEP_MIN, AVANCE_MIN = 1.0, 1.0
GRAINE = 960


def reglages() -> dict:
    """Les réglages de production (comme previsions_foot.reglages)."""
    return PF.reglages()


def rejouer(ch: MO.Championnat, saisons: list[str], reg: dict, ajuster=None) -> list[dict]:
    """etude_modele_foot.rejouer + recalage de production + ce qui est connu avant le match (joués, promu)."""
    ajuster = ajuster or MO.ajuster
    garde = set(saisons)
    groupes: dict[int, list[int]] = {}
    for k in range(len(ch.j)):
        if ch.saison[k] in garde:
            groupes.setdefault(E5.lundi(int(ch.j[k])), []).append(k)
    principal = PF.principal(reg["publiables"])
    sortie, init = [], None
    for coupure in sorted(groupes):
        ks = groupes[coupure]
        s = ch.saison[ks[0]]
        promus = ch.promus(s)
        noms = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        par = ajuster(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus, init=init, a_predire=noms)
        if par is None:
            continue
        init = par
        joues: dict[int, int] = {}
        for k in np.nonzero((ch.j < coupure) & (np.array([x == s for x in ch.saison])))[0]:
            for g in (int(ch.dom[k]), int(ch.ext[k])):
                joues[g] = joues.get(g, 0) + 1
        for k in ks:
            d, e = ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]
            lam, mu = MO.buts_attendus(par, ch, d, e)
            x, y = ch.bd[k], ch.be[k]
            l = {"p": MO.marches(MO.grille(lam, mu, par["rho"])), "r": "1" if x > y else ("N" if x == y else "2"),
                 "tot": x + y, "btts": bool(x > 0 and y > 0)}
            p = RC.recaler(l, reg["recalage"], reg["recales"])["p"]
            if principal == "1n2":
                pp = {r: p[r] for r in "1N2"}
                v, sens = FI.favori(pp)
                ok = l["r"] == sens
            else:
                pp = BH.proba({"p": p}, principal)
                v, sens = FI.favori(pp)
                ok = BH.issue(l, principal) == (sens == "oui")
            sortie.append({"s": s, "v": v, "sens": sens, "ok": bool(ok), "pp": pp,
                           "ll": -math.log(max(pp[l["r"]] if principal == "1n2" else (v if ok else 1 - v), 1e-12)),
                           "joues_min": min(joues.get(int(ch.dom[k]), 0), joues.get(int(ch.ext[k]), 0)),
                           "promu": d in promus or e in promus})
    return sortie


def tranches_v1(lignes: list[dict], principal: str) -> dict:
    """Les tranches de la note v1 (bilan_historique_foot : 10 points, au moins 20 matchs) sur ces lignes."""
    return {"fiabilite": {"marche": principal, "tranches": BH.tranches(((l["v"], l["ok"]) for l in lignes), 20)}}


def note_v1(hist_div: dict, l: dict, principal: str) -> int:
    return PF.note_fiabilite(hist_div, {principal: l["pp"]}, principal, l["joues_min"], l["promu"])


def ecart_tiers(lignes: list[dict]) -> float:
    """ECE du favori (tranches de 10 points), en points."""
    t: dict[int, list] = {}
    for l in lignes:
        c = t.setdefault(min(int(l["v"] * 10), 9), [0, 0.0, 0])
        c[0] += 1
        c[1] += l["v"]
        c[2] += 1 if l["ok"] else 0
    return 100 * sum(abs(t[k][1] - t[k][2]) for k in t) / len(lignes)


def tiers(lignes: list[dict], notes: list[int], alea: np.ndarray) -> tuple[list[dict], list[dict]]:
    """(tiers le plus haut, tiers le plus bas) ; égalités départagées par le tirage `alea`."""
    ordre = sorted(range(len(lignes)), key=lambda i: (notes[i], alea[i]))
    n3 = len(lignes) // 3
    return [lignes[i] for i in ordre[-n3:]], [lignes[i] for i in ordre[:n3]]


def separation(lignes: list[dict], notes: list[int], alea: np.ndarray) -> dict:
    haut, bas = tiers(lignes, notes, alea)
    eh, eb = ecart_tiers(haut), ecart_tiers(bas)
    return {"n_tiers": len(haut), "ecart_tiers_haut": round(eh, 2), "ecart_tiers_bas": round(eb, 2),
            "separation": round(eb - eh, 2),
            "logloss_tiers_haut": round(float(np.mean([l["ll"] for l in haut])), 4),
            "logloss_tiers_bas": round(float(np.mean([l["ll"] for l in bas])), 4)}


def juger_note(lignes: list[dict], notes: list[int], alea: np.ndarray) -> dict:
    out = separation(lignes, notes, alea)
    out["separation_moities"] = []
    for m in E5.MOITIES:
        idx = [i for i, l in enumerate(lignes) if l["s"] in m]
        out["separation_moities"].append(
            separation([lignes[i] for i in idx], [notes[i] for i in idx], alea[idx])["separation"])
    q = np.percentile(notes, [0, 25, 50, 75, 100])
    out["notes"] = {"min": int(q[0]), "quart": int(q[1]), "mediane": int(q[2]), "trois_quarts": int(q[3]),
                    "max": int(q[4]), "distinctes": len(set(notes))}
    return out


def verdict(n: int, v2: dict, v1: dict) -> dict:
    conds = {"au_moins_1000_matchs": bool(n >= N_MIN and v2["n_tiers"] >= N_TIERS_MIN),
             "separation_v2_au_moins_1_point": bool(v2["separation"] >= SEP_MIN),
             "avance_sur_v1_au_moins_1_point": bool(v2["separation"] >= v1["separation"] + AVANCE_MIN),
             "positive_dans_chaque_moitie": bool(all(x > 0 for x in v2["separation_moities"]))}
    return {"conditions": conds, "retenue": bool(all(conds[c] for c in conds))}


def etude_div(div: str, reg: dict, hist_publie: dict) -> dict:
    principal = PF.principal(reg["publiables"])
    if not principal:
        return {"nom": CO.DIVS[div], "principal": None, "retenue": False, "raison": "aucun pronostic publiable"}
    ch = MO.Championnat(CO.charger(div))
    app = rejouer(ch, E5.APPRENTISSAGE, reg, ajuster=DG.ajuster_corrige)
    table = FI.construire_table(app, FI.K_LISSAGE)
    hist_app = tranches_v1(app, principal)
    jug = rejouer(ch, E5.JUGEMENT, reg)
    alea = np.random.default_rng(GRAINE).random(len(jug))
    n2 = [FI.note_depuis_table(table, l["v"], l["sens"], l["joues_min"], l["promu"], FI.PENTE) for l in jug]
    n1 = [note_v1(hist_app, l, principal) for l in jug]
    n1p = [note_v1(hist_publie, l, principal) for l in jug] if hist_publie else None
    j2, j1 = juger_note(jug, n2, alea), juger_note(jug, n1, alea)
    ver = verdict(len(jug), j2, j1)
    return {"nom": CO.DIVS[div], "principal": principal, "modele": "C" if reg["w"] > 0 else "B",
            "recalage_du_principal": principal in reg["recales"],
            "n_apprentissage": len(app), "n_jugement": len(jug),
            "table": table, "tranches_v1_apprentissage": hist_app["fiabilite"]["tranches"],
            "jugement": {"v2": j2, "v1_armes_egales": j1,
                         "v1_publiee_pour_information": juger_note(jug, n1p, alea) if n1p else None},
            **ver}


def main(argv: list[str]) -> int:
    regs, hist = reglages(), PF.historique()
    doc = {"paquet": 960, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(),
           "gel": {"k_lissage": FI.K_LISSAGE, "pente": FI.PENTE, "bornes_tranches": list(FI.BORNES_TRANCHES),
                   "joues_debut": FI.JOUES_DEBUT},
           "criteres": {"n_min": N_MIN, "n_tiers_min": N_TIERS_MIN, "separation_min": SEP_MIN,
                        "avance_min": AVANCE_MIN, "graine": GRAINE},
           "championnats": {}}
    for div in CO.DIVS:
        c = etude_div(div, regs[div], hist.get(div))
        doc["championnats"][div] = c
        if c.get("jugement"):
            j = c["jugement"]
            print(div, c["principal"], "v2 S=%.2f %s" % (j["v2"]["separation"], j["v2"]["separation_moities"]),
                  "v1 S=%.2f" % j["v1_armes_egales"]["separation"],
                  "(v1 publiée S=%.2f)" % j["v1_publiee_pour_information"]["separation"],
                  "→ RETENUE" if c["retenue"] else "→ v1 gardée", flush=True)
    doc["retenues"] = [d for d, c in doc["championnats"].items() if c["retenue"]]
    with open(os.path.join(ICI, "etude_fiabilite_foot.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
