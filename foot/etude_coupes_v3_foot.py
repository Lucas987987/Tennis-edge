#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_coupes_v3_foot.py — paquet 987 : les Coupes d'Europe, troisième étape (le candidat du fantôme, les
nouveaux pronostics de coupe, la reconnaissance des équipes).

    python foot/etude_coupes_v3_foot.py                     # refuse si les données sont incomplètes
    python foot/etude_coupes_v3_foot.py --malgre-absences   # passe même s'il manque des saisons ou un championnat
    python foot/etude_coupes_v3_foot.py --ajustement-apprentissage   # coefficients du candidat ajustés sur 2011-21 seulement

RÈGLE (écrite le 14/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite — demande de Lucas du
14/12/2026 : améliorer « Reconnaissance des équipes, Le modèle de coupe, Plus de pronostics, Toutes les statistiques
possibles et inimaginables »)

0. ÉTHIQUE DE MESURE. La période 2021-22 → 2025-26 A DÉJÀ SERVI DEUX FOIS pour le 1N2, « plus de 2,5 buts » et « les
   deux marquent » en coupe (études 966 et 983 ; résultats du 983 connus : Ligue des champions 1N2 +0,0914 mais ECE
   0,0319 pour un seuil de 0,0293, publié par exception ; plus de 2,5 buts refusé en Ligue Europa, pente 0,49 ; les
   deux marquent refusé partout). ELLE NE SERT PAS UNE TROISIÈME FOIS pour ces trois pronostics : cette étude n'en
   calcule AUCUNE mesure sur 2021-26 et ne modifie pas ce qui est publié.
1. PARTIE A — LE CANDIDAT (1N2, plus de 2,5 buts, les deux marquent). Tout se DÉCIDE sur l'apprentissage 2011-12 →
   2020-21, par le rejeu glissant du 983 (chaque saison de 2015-16 à 2020-21 prédite par les seules saisons
   d'apprentissage qui la précèdent) :
     a. le candidat part du modèle du 983 (options retenues par le 983) et lit TOUS les championnats disponibles :
        ceux du 983 plus ceux lus sur ESPN (résultats seuls ; réglage fixé d'avance ξ = 0,0015, pen = 4, δ = 0,2,
        w = 0) ;
     b. six covariables — tempo, forme_champ, debut_saison, fatigue, aller, deplacement (définitions dans
        foot/coupes_v3_foot.py) — retenues ou écartées AUTOMATIQUEMENT, dans cet ordre fixe : retenue si la somme
        des trois log loss baisse d'au moins 0,001 ET de plus de 2 erreurs types (écart match par match), les
        covariables déjà retenues restant en place ;
     c. recalage par coupe appris sur ce rejeu : exposant α du 1N2, logistiques des pronostics de buts ; le terme du
        nul (p_k ∝ p_k^α · exp(d · [k = nul])) est retenu seulement s'il fait mieux que α seul, chaque saison du
        rejeu étant recalée par les autres (0,001 et 2 erreurs types sur la log loss du 1N2) ;
     d. une fois ces choix faits, les COEFFICIENTS du candidat sont ajustés sur toutes les saisons terminées
        (2011-12 → 2025-26), et son recalage sur le rejeu glissant étendu à ces saisons : ajuster n'est pas décider,
        aucun choix n'est fait d'après 2021-26 et aucune mesure du candidat sur 2021-26 n'est calculée ni écrite
        (avec --ajustement-apprentissage : 2011-21 seulement) ;
     e. le candidat n'est JUGÉ QU'EN DIRECT, en fantôme (foot/previsions_foot.py) : chaque match de coupe reçoit les
        % du modèle publié ET du candidat, figés au coup d'envoi, jamais montrés. BASCULE, par pronostic, coupes
        confondues, jugée UNE fois sur les 150 premiers matchs suivis : si la log loss du candidat est meilleure de
        plus de 2 erreurs types, il remplace le modèle publié pour ce pronostic (annoncé dans le journal de la page) ;
        sinon on garde. PROMOTION, par coupe, pour un pronostic que le 983 n'a pas publié dans cette coupe, jugée
        UNE fois sur les 150 premiers matchs suivis de la coupe : si le candidat bat la référence naïve du moment de
        plus de 2 erreurs types, le pronostic est publié « en rodage » (puis règle de retrait habituelle).
2. PARTIE B — LES NOUVEAUX PRONOSTICS DE COUPE (jamais jugés en coupe : règle normale). Ils sont tirés de la grille de
   scores du modèle PUBLIÉ (paramètres et recalage gelés du 983, inchangés) :
     plus1.5, plus3.5      recalage logistique par coupe appris sur le rejeu glissant de l'apprentissage ;
     1N, N2, 12            double chance : somme de deux issues du 1N2 recalé ;
     ecart_dom2, ecart_ext2  victoire par 2 buts ou plus (domicile, extérieur) ;
     score_exact           15 scores (0-0 … 3-2, 2-3) + « autre » : 16 issues ;
     mt_1n2, mt_plus0.5, mt_plus1.5   mi-temps : buts attendus = κ × ceux du match, ρ propre (κ, ρ appris sur les
                           matchs d'apprentissage dont la mi-temps est connue, au moins 300) ;
     qualif                un match retour d'une confrontation aller-retour (tours préliminaires et phase finale) :
                           probabilité que l'équipe qui reçoit se qualifie, d'après le score de l'aller ; égalité au
                           cumul : buts à l'extérieur jusqu'en 2020-21, puis prolongation au tiers des buts attendus
                           du match, puis tirs au but à 50 / 50. Qui s'est qualifié : ESPN, sinon le score cumulé,
                           les tirs au but, les buts à l'extérieur, enfin l'équipe qui rejoue ensuite dans la coupe ;
                           indéterminable : match non jugé.
   Apprentissage 2011-12 → 2020-21 ; jugement UNIQUE 2021-22 → 2025-26, en deux moitiés (2021-23 et 2023-26), coupe
   par coupe. Référence naïve : la fréquence du même événement dans la coupe sur les 3 ans avant le lundi du match
   (moins de 100 matchs : celle de la Ligue Europa) ; score exact : fréquences lissées (+0,5 par issue) ;
   qualification : la fréquence de qualification de l'équipe qui reçoit au retour selon qu'elle mène, est à égalité
   ou est menée après l'aller, coupes confondues, sur les 3 ans d'avant (au moins 30 cas, sinon tous états confondus).
   PUBLICATION « EN RODAGE » (comme le 983) : gain de log loss > 0 sur l'ensemble ET dans chaque moitié, ET
   calibration acceptée par foot/calibration_foot.py (ECE ≤ quantile 95 % de 2 000 tirages, graine 968 ; pente dont
   l'intervalle contient 1 ou entre 0,8 et 1,25). Un pronostic déjà jugé n'est JAMAIS rejugé : son verdict est relu
   du fichier de sortie. Un pronostic dont les données manquent (mi-temps connue pour moins de 90 % des matchs du
   jugement de la coupe ; moins de 30 matchs retour jugeables) reste « en attente » et sera jugé une fois, plus tard.
   Règle de retrait en direct : celle du 983 (dès 150 matchs suivis, paliers de 50) pour les pronostics que le score
   suffit à juger.
3. PARTIE C — RECONNAISSANCE DES ÉQUIPES : part des matchs de coupe avec au moins une équipe au niveau « inconnu »,
   avant (championnats du 983) et après (tous les championnats), par coupe. Un comptage : aucun résultat n'est lu.
4. PARTIE D — DIAGNOSTIC DES BUTS, sur le rejeu glissant de l'APPRENTISSAGE seulement : pente de calibration de
   « plus de 2,5 buts » et « les deux marquent » (modèle du 983 puis candidat), % annoncé contre % réalisé par
   tiers. Pour comprendre, pas pour publier.
5. Refus (rien n'est calculé) si l'étude 983 n'a pas jugé, si l'historique des coupes n'est pas lu jusqu'à la fin du
   jugement ou si la table des noms manque ; s'il manque des saisons ou un championnat du 983 : refus aussi, sauf
   --malgre-absences.

Sortie : foot/etude_coupes_v3_foot.json (aucun nom d'équipe) : le candidat (options, coefficients, recalage,
identifiant), les nouveaux pronostics par coupe (verdicts, « publiables », paramètres de production), la part
d'équipes inconnues avant / après, le diagnostic des buts.
"""
from __future__ import annotations

import datetime as dt
import hashlib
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
import coupes_v2_foot as C2  # noqa: E402
import coupes_v3_foot as C3  # noqa: E402
import etude_coupes_foot as EC  # noqa: E402
import etude_coupes_v2_foot as E2  # noqa: E402
import modele_foot as MO  # noqa: E402

COUPES = dict(E2.COUPES)
HERITE = dict(E2.HERITE)
APPRENTISSAGE, JUGEMENT, MOITIES, PLIS = list(E2.APPRENTISSAGE), list(E2.JUGEMENT), E2.MOITIES, list(E2.PLIS)
REFERENCE, PEN_NIVEAU, NAIF_SECOURS, NAIF_MIN = E2.REFERENCE, E2.PEN_NIVEAU, E2.NAIF_SECOURS, E2.NAIF_MIN
PRONOSTICS = ("plus1.5", "plus3.5", "1N", "N2", "12", "ecart_dom2", "ecart_ext2", "score_exact", "mt_1n2",
              "mt_plus0.5", "mt_plus1.5", "qualif")
MI_TEMPS = ("mt_1n2", "mt_plus0.5", "mt_plus1.5")
MT_APP_MIN, MT_COUVERTURE = 300, 0.9
QUALIF_MIN, QUALIF_NAIF_MIN = 30, 30
CLASSES = list(C3.SCORES) + [C3.AUTRE]
SORTIE = os.path.join(ICI, "etude_coupes_v3_foot.json")
SORTIE_V2 = os.path.join(ICI, "etude_coupes_v2_foot.json")


def matchs_joues(doc_coupes: dict, coupes) -> list[dict]:
    """etude_coupes_foot.matchs_joues, avec l'identifiant ESPN du match (pour relier la mi-temps)."""
    out = []
    for c in coupes:
        for ident, m in sorted((doc_coupes.get("matchs", {}).get(c) or {}).items()):
            if len(m) < 6 or m[5] != "post" or m[3] is None or m[4] is None:
                continue
            jour = str(m[0])[:10]
            o = MO.jour(jour)
            out.append({"coupe": c, "o": o, "L": CF.lundi(o), "s": CF.saison_du(jour), "dom": m[1], "ext": m[2],
                        "x": int(m[3]), "y": int(m[4]), "id": str(ident)})
    out.sort(key=lambda r: (r["o"], r["coupe"]))
    return out


def retrograder(lignes: list[dict], divs) -> list[dict]:
    """Les lignes telles que le modèle publié les voit : une équipe d'un championnat absent de `divs` (ceux du 983)
    redevient une équipe « inconnue » (niveau INC, identité = son nom ESPN)."""
    divs = set(divs)
    out = []
    for l in lignes:
        n = dict(l)
        for cle, ident, nom in (("dom", "idd", l["nd"]), ("ext", "ide", l["ne"])):
            if l[cle + "0"][0] != C2.INCONNU and l[cle + "0"][0] not in divs:
                n[cle + "0"] = n[cle] = (C2.INCONNU, 0.0, 0.0)
                n[ident] = (C2.INCONNU, nom)
        n["connus"] = sum(1 for cle in ("dom0", "ext0") if n[cle][0] != C2.INCONNU)
        out.append(n)
    return out


def part_inconnus(lignes: list[dict], coupes, saisons=None) -> dict:
    """{coupe: {"matchs", "avec_inconnue", "part"}} : matchs avec au moins une équipe au niveau « inconnu »."""
    out = {}
    for c in coupes:
        L = [l for l in lignes if l["coupe"] == c and (saisons is None or l["s"] in set(saisons))]
        k = sum(1 for l in L if l["dom0"][0] == C2.INCONNU or l["ext0"][0] == C2.INCONNU)
        out[c] = {"matchs": len(L), "avec_inconnue": k, "part": round(k / len(L), 4) if L else None}
    return out


def _tiers(couples: list[tuple]) -> list[dict]:
    """% annoncé contre % réalisé par tiers du % annoncé."""
    if len(couples) < 30:
        return []
    c = sorted(couples)
    n = len(c)
    out = []
    for i in range(3):
        b = c[i * n // 3:(i + 1) * n // 3]
        out.append({"n": len(b), "annonce": round(100 * float(np.mean([x[0] for x in b])), 1),
                    "realise": round(100 * float(np.mean([x[1] for x in b])), 1)})
    return out


def diagnostic_buts(rejeu: list[dict], coupes) -> dict:
    """Sur un rejeu de l'apprentissage : pente de calibration et tiers de « plus de 2,5 buts » et « les deux marquent »."""
    out = {}
    for c in list(coupes) + ["toutes"]:
        L = [l for l in rejeu if c == "toutes" or l["coupe"] == c]
        if len(L) < 30:
            continue
        r = {"n": len(L)}
        for cle in ("plus2.5", "btts"):
            p, o = CA.depuis_lignes(L, cle)
            b = CA.pente(p, o)
            r[cle] = {"pente": None if b["pente"] is None else round(b["pente"], 3),
                      "pente_ic95": None if b["ic95"] is None else [round(v, 3) for v in b["ic95"]],
                      "annonce": round(100 * float(p.mean()), 1), "realise": round(100 * float(np.mean(o)), 1),
                      "tiers": _tiers(list(zip(p.tolist(), [bool(x) for x in o])))}
        out[c] = r
    return out


class Naif:
    """Les références naïves des nouveaux pronostics : fréquences de la coupe sur les 3 ans avant le lundi."""

    def __init__(self, lignes: list[dict], details: dict, coupes, secours: str, rejoue: dict):
        self.secours = secours
        self.h = {}
        for c in set(coupes) | {secours}:
            L = [l for l in lignes if l["coupe"] == c and l["x"] is not None]
            mt = [(details.get(l.get("id")) or {}).get("mt") for l in L]
            self.h[c] = {"o": np.array([l["o"] for l in L]), "x": np.array([l["x"] for l in L]),
                         "y": np.array([l["y"] for l in L]),
                         "cl": np.array([CLASSES.index(C3.classe_score(l["x"], l["y"])) for l in L], dtype=int),
                         "mt_ok": np.array([m is not None for m in mt], dtype=bool),
                         "ma": np.array([m[0] if m else 0 for m in mt]), "mb": np.array([m[1] if m else 0 for m in mt])}
        self.q = []                                           # (jour, état après l'aller : 1 / 0 / −1, l'équipe qui reçoit passe)
        for i, l in enumerate(lignes):
            if C3.aller_retour(l) and l["x"] is not None:
                r = C3.qui_passe(l, details.get(l.get("id")), rejoue.get(i))
                if r:
                    self.q.append((l["o"], int(np.sign(l["aller"][0] - l["aller"][1])), r == "dom"))
        self.memo: dict = {}

    def score(self, c: str, L: int):
        if (c, L) not in self.memo:
            v = None
            for source in (c, self.secours):
                h = self.h.get(source)
                if h is None or not len(h["o"]):
                    continue
                k = (h["o"] < L) & (h["o"] >= L - 3 * 365)
                if k.sum() >= NAIF_MIN:
                    x, y = h["x"][k], h["y"][k]
                    cpt = np.bincount(h["cl"][k], minlength=len(CLASSES)) + 0.5
                    v = {"plus1.5": float(np.mean(x + y > 1.5)), "plus3.5": float(np.mean(x + y > 3.5)),
                         "1N": float(np.mean(x >= y)), "N2": float(np.mean(x <= y)), "12": float(np.mean(x != y)),
                         "ecart_dom2": float(np.mean(x - y >= 2)), "ecart_ext2": float(np.mean(y - x >= 2)),
                         "score_exact": (cpt / cpt.sum()).tolist()}
                    km = k & h["mt_ok"]
                    if km.sum() >= NAIF_MIN:
                        a, b = h["ma"][km], h["mb"][km]
                        v.update({"mt_1n2": [float(np.mean(a > b)), float(np.mean(a == b)), float(np.mean(a < b))],
                                  "mt_plus0.5": float(np.mean(a + b > 0.5)), "mt_plus1.5": float(np.mean(a + b > 1.5))})
                    break
            self.memo[(c, L)] = v
        return self.memo[(c, L)]

    def qualif(self, L: int, etat: int):
        avant = [(e, r) for o, e, r in self.q if L - 3 * 365 <= o < L]
        meme = [r for e, r in avant if e == etat]
        if len(meme) >= QUALIF_NAIF_MIN:
            return float(np.mean(meme))
        if len(avant) >= QUALIF_NAIF_MIN:
            return float(np.mean([r for _, r in avant]))
        return None


def probabilites(l: dict, p1: dict, rc_v2: dict | None, bin_c: dict | None, mt_par: dict | None) -> dict:
    """Tous les nouveaux pronostics d'une ligne, d'après le modèle PUBLIÉ (même chemin en étude et en production)."""
    lam, mu = C2.attendus(p1, l)
    g = MO.grille(lam, mu, p1["rho"])
    p = C2.recaler(MO.marches(g), rc_v2)
    out = C3.depuis_grille(g, {k: p[k] for k in "1N2"})
    brut = MO.marches(g)
    for k in ("plus1.5", "plus3.5"):
        a, b = (bin_c or {}).get(k, [0.0, 1.0])
        out[k] = C3.recaler({**brut, "plus": dict(brut["plus"])}, {"binaires": {k: [a, b]}})["plus"][float(k[4:])]
    if mt_par:
        out.update(C3.mi_temps(lam, mu, mt_par))
    if C3.aller_retour(l):
        out["qualif"] = C3.qualification(lam, mu, p1["rho"], l["aller"], C3.buts_exterieur(l["s"]))
    return out


def _colonne(k: str, P: list[dict]):
    if k == "score_exact":
        return np.array([[q[k][c] for c in CLASSES] for q in P], dtype=float)
    if k == "mt_1n2":
        return np.array([[q[k]["1"], q[k]["N"], q[k]["2"]] for q in P], dtype=float)
    return np.array([q[k] for q in P], dtype=float)


def issue_de(k: str, l: dict, mt, qual):
    """L'issue réalisée d'un nouveau pronostic (booléen ou indice), ou None si elle n'est pas connue."""
    x, y = l["x"], l["y"]
    if k.startswith("plus"):
        return x + y > float(k[4:])
    if k == "1N":
        return x >= y
    if k == "N2":
        return x <= y
    if k == "12":
        return x != y
    if k == "ecart_dom2":
        return x - y >= 2
    if k == "ecart_ext2":
        return y - x >= 2
    if k == "score_exact":
        return CLASSES.index(C3.classe_score(x, y))
    if k in MI_TEMPS:
        if not mt:
            return None
        a, b = mt
        return (0 if a > b else 1 if a == b else 2) if k == "mt_1n2" else a + b > float(k[7:])
    if k == "qualif":
        return None if qual is None else qual == "dom"
    return None


def etudier(championnats: dict, reglages: dict, noms: dict, doc_coupes: dict, details: dict, etude_v2: dict,
            coupes=COUPES, herite=HERITE, apprentissage=APPRENTISSAGE, jugement=JUGEMENT, moities=MOITIES, plis=PLIS,
            reference=REFERENCE, pen_niveau=PEN_NIVEAU, divs_v2=None, codes_espn=(), naif_secours=NAIF_SECOURS,
            deja: dict | None = None, ajustement_apprentissage: bool = False, tirages: int = CA.B_TIRAGES,
            jour: str | None = None, journal=lambda t: None) -> dict:
    """Le cœur de l'étude (aucun fichier lu ni écrit). details = {identifiant ESPN: {"mt", "tab", "fin", "qual"}}."""
    jour = jour or dt.date.today().isoformat()
    garde = list(apprentissage) + list(jugement)
    ms = [m for m in matchs_joues(doc_coupes, coupes) if m["s"] in set(garde)]
    divs = list(championnats)
    divs_v2 = [d for d in (divs_v2 if divs_v2 is not None else divs) if d in championnats]
    noms2 = C3.noms_complets(noms, championnats, codes_espn)

    # lignes : reconnaissance, forces de championnat, covariables (une seule préparation, tous championnats)
    lignes = C2.preparer(ms, championnats, reglages, noms2, divs_avant=divs_v2, journal=journal)
    lignes = [{**l, "id": m["id"], "nd": m["dom"], "ne": m["ext"]} for l, m in zip(lignes, ms)]
    lignes = C3.enrichir(lignes, championnats)
    lignes_v2 = retrograder(lignes, divs_v2)
    s_app, s_jug = set(apprentissage), set(jugement)

    # ---- PARTIE C : équipes « inconnues » avant / après (un comptage)
    reco = {"avant": part_inconnus(lignes_v2, coupes), "apres": part_inconnus(lignes, coupes),
            "avant_jugement": part_inconnus(lignes_v2, coupes, jugement),
            "apres_jugement": part_inconnus(lignes, coupes, jugement),
            "championnats_avant": len(divs_v2), "championnats_apres": len(divs)}
    for c in coupes:
        journal(f"  {c} : matchs avec une équipe « inconnue » : {reco['avant'][c]['avec_inconnue']} → "
                f"{reco['apres'][c]['avec_inconnue']} sur {reco['apres'][c]['matchs']} "
                f"({reco['avant'][c]['part']} → {reco['apres'][c]['part']})")

    # ---- PARTIE A : le candidat, décidé sur l'apprentissage seulement
    base = {o: bool((etude_v2.get("options") or {}).get(o)) for o in C2.OPTIONS}
    app = [l for l in lignes if l["s"] in s_app]
    options, choix, rejeu_cand = C3.choisir(app, divs, reference, pen_niveau, apprentissage, plis, herite, base=base,
                                            journal=journal)
    nul = C3.choisir_nul(rejeu_cand, list(coupes), herite)
    journal(f"  recalage du nul : gain {nul.get('gain')} (erreur type {nul.get('erreur_type')}) → "
            f"{'retenu' if nul['retenue'] else 'écarté'}")
    if ajustement_apprentissage:
        s_fit, plis_fit = list(apprentissage), list(plis)
    else:
        s_fit, plis_fit = garde, list(plis) + list(jugement)
    fit = [l for l in lignes if l["s"] in set(s_fit)]
    p0c, p1c, _ = C3.modele(fit, lignes, divs, reference, pen_niveau, options, herite)
    rejeu_fit = rejeu_cand if ajustement_apprentissage else C3.rejouer(fit, divs, reference, pen_niveau, options, s_fit,
                                                                      plis_fit, herite)
    recal_c = C3.apprendre_recalage(rejeu_fit, list(coupes), herite, nul=nul["retenue"])
    corps = {"options": options, "parametres": p1c, "parametres_forme": p0c, "recalage": recal_c}
    candidat = {"id": "987-" + hashlib.sha1(json.dumps(corps, sort_keys=True).encode("utf-8")).hexdigest()[:10],
                "date": jour, **corps, "choix": choix, "nul": nul, "k_forme": C2.K_FORME, "championnats": sorted(divs),
                "reglages_championnats": {d: reglages[d] for d in divs}, "codes_espn": sorted(set(codes_espn) & set(divs)),
                "ajustement": [s_fit[0], s_fit[-1]], "fantome": {"n": C3.FANTOME_N, "erreurs_types": C3.FANTOME_Z}}
    journal(f"  candidat {candidat['id']} : covariables retenues : "
            f"{', '.join(o for o in C3.COVARIABLES if options[o]) or 'aucune'} ; coefficients {p1c['cov']} ; ajusté sur "
            f"{s_fit[0]} → {s_fit[-1]} ({p1c['n']} matchs)")

    # ---- modèle PUBLIÉ (983, gelé) : rejeu de l'apprentissage pour le recalage des nouveaux seuils et le diagnostic
    p0, p1 = etude_v2["parametres_forme"], etude_v2["parametres"]
    rc_v2 = etude_v2.get("recalage") or {}
    app_v2 = [l for l in lignes_v2 if l["s"] in s_app]
    rejeu_v2 = C2.rejouer(app_v2, divs_v2, reference, pen_niveau, base, apprentissage, plis, herite)
    bin_v2 = C3.apprendre_recalage(rejeu_v2, list(coupes), herite)
    diag = {"modele_983": diagnostic_buts(rejeu_v2, coupes), "candidat": diagnostic_buts(rejeu_cand, coupes)}
    for nom_, dd in diag.items():
        t = dd.get("toutes") or {}
        if t:
            journal(f"  diagnostic des buts ({nom_}, apprentissage) : pente plus de 2,5 = {t['plus2.5']['pente']} ; "
                    f"pente les deux marquent = {t['btts']['pente']}")

    # ---- PARTIE B : les nouveaux pronostics, jugés UNE fois
    avec = C2.formes(lignes_v2, p0, base, etude_v2.get("k_forme", C2.K_FORME))
    rejoue = C3.rejouent(avec)
    couples = []
    for l in avec:
        mt = (details.get(l["id"]) or {}).get("mt")
        if l["s"] in s_app and mt and l["coupe"] in p1["coupes"]:
            lam, mu = C2.attendus(p1, l)
            couples.append((lam, mu, int(mt[0]), int(mt[1])))
    mt_par = C3.apprendre_mi_temps(couples) if len(couples) >= MT_APP_MIN else None
    journal(f"  mi-temps : {len(couples)} matchs d'apprentissage avec la mi-temps → "
            f"{mt_par if mt_par else 'pas encore assez (en attente)'}")
    naif = Naif(avec, details, coupes, naif_secours, rejoue)
    resultats = {}
    for c, nom in coupes.items():
        anciens = (((deja or {}).get("coupes") or {}).get(c) or {}).get("pronostics") or {}
        J = [(i, l) for i, l in enumerate(avec) if l["coupe"] == c and l["s"] in s_jug and c in p1["coupes"]]
        P = {i: probabilites(l, p1, rc_v2.get(c), (bin_v2.get(c) or {}).get("binaires"), mt_par) for i, l in J}
        n_mt = sum(1 for _i, l in J if (details.get(l["id"]) or {}).get("mt"))
        pron = {}
        for k in PRONOSTICS:
            if (anciens.get(k) or {}).get("juge"):                # jugement UNIQUE : un verdict rendu n'est jamais refait
                pron[k] = anciens[k]
                continue
            if k in MI_TEMPS and (mt_par is None or not J or n_mt < MT_COUVERTURE * len(J)):
                pron[k] = {"juge": False, "publiable": False, "raison": f"mi-temps connue pour {n_mt} matchs sur {len(J)} "
                           f"du jugement ({len(couples)} à l'apprentissage) : en attente"}
                continue
            ps, os_, nvs, ss = [], [], [], []
            for i, l in J:
                det = details.get(l["id"]) or {}
                o = issue_de(k, l, det.get("mt"), C3.qui_passe(l, det, rejoue.get(i)) if k == "qualif" else None)
                if k == "qualif":
                    nv = naif.qualif(l["L"], int(np.sign(l["aller"][0] - l["aller"][1]))) if "qualif" in P[i] else None
                else:
                    nv = (naif.score(c, l["L"]) or {}).get(k)
                if o is None or nv is None or k not in P[i]:
                    continue
                ps.append(P[i])
                os_.append(o)
                nvs.append(nv)
                ss.append(l["s"])
            if k == "qualif" and len(ps) < QUALIF_MIN:
                pron[k] = {"juge": False, "publiable": False, "raison": f"{len(ps)} matchs retour jugeables : en attente"}
                continue
            if not ps:
                pron[k] = {"juge": False, "publiable": False, "raison": "aucun match jugeable : en attente"}
                continue
            r = C3.mesurer(_colonne(k, ps), np.array(os_), np.array(nvs, dtype=float), ss, moities, tirages=tirages)
            pron[k] = {**r, "juge": True, "juge_le": jour}
            journal(f"   {c} {k:12} n = {r['n']} ; gain {r['gain']:+.5f} (moitiés {r['gain_moities']}) ; ECE "
                    f"{r['ece_modele']} (seuil {r['seuil_q95']}) ; pente {r['pente']} {r['pente_ic95']} → "
                    f"{'PUBLIABLE en rodage' if r['publiable'] else 'non publié'}")
        resultats[c] = {"nom": nom, "en_rodage": True, "pronostics": pron,
                        "publiables": [k for k in PRONOSTICS if pron[k].get("juge") and pron[k].get("publiable")],
                        "en_attente": [k for k in PRONOSTICS if not pron[k].get("juge")]}
        journal(f"== {c} {nom} : nouveaux pronostics publiables en rodage : {', '.join(resultats[c]['publiables']) or 'aucun'}"
                + (f" ; en attente : {', '.join(resultats[c]['en_attente'])}" if resultats[c]["en_attente"] else ""))
    nouveaux = {"binaires": {c: {k: (bin_v2.get(c) or {}).get("binaires", {}).get(k, [0.0, 1.0]) for k in ("plus1.5", "plus3.5")}
                             for c in coupes},
                "mi_temps": mt_par, "prolongation": C3.FACTEUR_PROLONGATION,
                "derniere_saison_buts_exterieur": C3.DERNIERE_SAISON_BUTS_EXTERIEUR}
    return {"candidat": candidat, "coupes": resultats, "nouveaux": nouveaux, "reconnaissance": reco,
            "diagnostic_buts": diag}


def charger_championnats() -> tuple[dict, list]:
    """Les championnats du 983 et ceux lus sur ESPN (seulement s'ils ont des résultats)."""
    import espn_foot as ES
    out = E2.charger_championnats()
    espn = []
    for d in ES.LIGUES_ESPN:
        ch = MO.Championnat(CO.charger(d))
        if len(ch.j):
            out[d] = ch
            espn.append(d)
    return out, espn


def details_par_id(doc_details: dict) -> dict:
    return {str(i): v for c in (doc_details.get("matchs") or {}).values() for i, v in c.items() if isinstance(v, dict)}


def main(argv: list[str]) -> int:
    import espn_foot as ES

    def journal(t):
        print(t, flush=True)

    t0 = time.time()
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        reglages = E2.reglages_geles(json.load(f))
    championnats, espn = charger_championnats()
    for d in espn:
        reglages[d] = dict(E2.REGLAGE_DONNEES)
    noms, doc_coupes = ES.charger_noms(), ES.charger_coupes()
    try:
        etude_v2 = json.load(open(SORTIE_V2, encoding="utf-8"))
    except (OSError, ValueError):
        etude_v2 = {}
    try:
        deja = json.load(open(SORTIE, encoding="utf-8"))
    except (OSError, ValueError):
        deja = {}
    doc = {"paquet": 987, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat()}
    bloquants, absences, notes = E2.manques({d: ch for d, ch in championnats.items() if d not in espn}, noms, doc_coupes)
    if etude_v2.get("etat") != "juge" or not etude_v2.get("parametres"):
        bloquants.append("l'étude 983 (foot/etude_coupes_v2_foot.json) n'a pas jugé")
    doc["absences"], doc["notes"] = absences, notes
    if absences and "--malgre-absences" not in argv:
        bloquants += [f"absence — {a}" for a in absences]
    if bloquants:
        doc.update({"etat": "donnees_incompletes", "manques": bloquants,
                    "coupes": (deja.get("coupes") if deja.get("etat") == "juge" else None)
                    or {c: {"nom": n, "publiables": []} for c, n in COUPES.items()}})
        if deja.get("etat") == "juge":                       # un jugement déjà rendu n'est jamais effacé
            doc = {**deja, "dernier_refus": {"date": doc["date"], "manques": bloquants}}
        journal("Étude refusée : données incomplètes (rien n'a été calculé, à relancer plus tard).")
        for b in bloquants:
            journal(f"  - {b}")
        print("::warning::étude des coupes v3 : données incomplètes, rien n'a été jugé")
    else:
        doc["etat"] = "juge"
        pleins = {d: ch for d, ch in championnats.items() if len(ch.j)}
        divs_v2 = [d for d in (etude_v2.get("reglages_championnats") or {}) if d in pleins]
        doc.update(etudier(pleins, reglages, noms, doc_coupes, details_par_id(ES.charger_details()), etude_v2,
                           divs_v2=divs_v2, codes_espn=espn, deja=deja if deja.get("etat") == "juge" else None,
                           ajustement_apprentissage="--ajustement-apprentissage" in argv, journal=journal))
        cv = {c: v.get("couverture_jugement") for c, v in (etude_v2.get("coupes") or {}).items()}
        doc["reconnaissance"]["rappel_983"] = cv
    doc["duree_s"] = round(time.time() - t0)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    journal(f"écrit : foot/etude_coupes_v3_foot.json ({doc['etat']}, {doc['duree_s']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
