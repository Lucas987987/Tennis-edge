#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_1n2_diagnostic_foot.py — paquet 1104 (21/12/2026) : où l'algo foot perd-il en 1N2 face aux cotes de
clôture, et des pistes pour l'améliorer SANS AUCUNE COTE.

1104 (21/12/2026, Lucas : « améliorer le 1N2 ») : la série 1103 (foot/etude_face_a_face_plus25_foot.py --serie) montre
que sur 2024-25 et 2025-26, le Brier 1N2 de l'algo est en dessous des cotes de clôture sans marge dans les 7
championnats (écart +0,007 à +0,021), avec une calibration 1N2 nettement moins bonne que la clôture en Ligue 1,
Bundesliga et Liga. Cette étude dit où se concentre l'écart, puis juge des pistes d'amélioration.

RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)
  Principe absolu : l'algo reste INDÉPENDANT DES COTES. Aucune cote n'entre dans le modèle, ni pour l'entraîner, ni
  pour choisir un réglage, ni pour le recaler. Les cotes de clôture ne servent qu'à MESURER l'écart, en privé.
  Version actuelle (« actuel ») : exactement le chemin du bilan public (foot/bilan_historique_foot.py, celui de la
  série 1103) : modele_foot.py, réglages gelés de l'étude 945, recalage gelé de l'étude 946 là où il est retenu, rejeu
  hebdomadaire de etude_modele_foot.rejouer. Contrôles : sur 2022-23 → 2025-26, le Brier 1N2 redonne celui du bilan
  public (à 0,0001 près) ; sur 2024-26, l'écart algo − clôture redonne celui de la série 1103.
  Clôture de référence (mesure seulement) : grand book (B365CH/CD/CA) sans marge, proportionnelle ; pour les saisons où
  il n'existe pas (avant 2019-20) : book sharp (PSCH/PSCD/PSCA) sans marge, proportionnelle (le rapport donne la part
  de chaque source). Cotes lues dans les fichiers Football-Data (--csv DOSSIER), jamais écrites.

  1. DIAGNOSTIC. Périodes : 2024-25 + 2025-26 (« récent », celle de la série 1103) et 2016-17 → 2023-24
     (« historique », pour la stabilité ; NB : les réglages 945/946 ont été choisis sur 2011-22, 2016-22 est donc
     « dans l'échantillon » pour ces réglages — jamais pour les résultats : le rejeu ne voit aucun résultat futur).
     Les 7 championnats ensemble, et chacun. Écart = Brier 1N2 algo − Brier clôture, Brier = Σ_{1,N,2}(p − o)².
     a. Par issue : composante (p_k − o_k)² de chaque issue (1, N, 2), les trois s'additionnent en l'écart total ;
        biais moyen (p_k moyen − fréquence observée) ; fiabilité (REL, la calibration) et résolution (RES, la
        discrimination) de Murphy par issue (10 tranches).
     b. Segments (chaque match dans une seule case par segment) : tranche du favori (max(p1, p2) de la clôture : < 40 %,
        40-50, 50-60, 60-70, ≥ 70 %) ; écart de force de l'algo |λ − μ| (< 0,25 ; 0,25-0,5 ; 0,5-0,75 ; 0,75-1 ; 1-1,5 ;
        ≥ 1,5 but), avec le taux de nul prévu (algo, clôture) et observé ; début de saison (journées 1-8 contre le
        reste ; journée = 1 + le plus grand nombre de matchs de championnat déjà joués par l'une des deux équipes) ; fin
        de saison (5 dernières journées ; nombre de journées connu d'avance = 2 × (équipes − 1)) ; promu (venu de la
        division inférieure) ; descendu (venu de la division supérieure : Ligue 2, Championship) ; bas de classement
        (une des 3 dernières du classement final de la saison, connu après coup : diagnostic seulement) ; repos court
        (au moins une équipe a joué son dernier match de championnat moins de 4 jours avant) ; match en semaine
        (mardi-jeudi) ; équipe européenne (indicateur indirect : une des 6 premières du championnat la saison
        précédente, élite seulement — les matchs de Coupe d'Europe eux-mêmes ne sont pas dans foot/brut) ; avantage du
        terrain de l'équipe qui reçoit (points par match à domicile − à l'extérieur sur les 2 saisons précédentes de ce
        championnat, ≥ 15 matchs de chaque : tiers bas / moyen / haut, « inconnu » sinon) ; mois.
     c. Pour chaque case : n, Brier algo, Brier clôture, écart et IC95 par bootstrap apparié par match (2 000 tirages,
        graine 1104, percentiles 2,5 / 97,5), et la PART de l'écart total portée par la case (somme de ses écarts /
        somme de tous les écarts). « L'écart se concentre » dans une case si sa part de l'écart dépasse sa part de
        matchs d'au moins 10 points ET si son IC95 est entièrement > 0.
  2. PISTES, chacune seule, SANS FUITE : même rejeu hebdomadaire (aucun résultat du jour du match ni d'après) ; tout ce
     qu'une piste choisit ou apprend l'est sur le rejeu 2016-17 → 2021-22 SEULEMENT (« apprentissage »), puis est gelé
     et évalué sur 2022-23 → 2025-26 (« évaluation », jamais vue). Réglage dans une grille : le plus petit Brier 1N2 de
     l'apprentissage ; coefficient continu : maximum de vraisemblance (log loss) sur l'apprentissage. Chaque
     championnat a son propre réglage.
     P1 nuls : la diagonale de la grille des scores (0-0, 1-1, 2-2…) multipliée par (1 + θ), puis renormalisation ;
        θ ∈ {−0,10 ; −0,05 ; 0 ; 0,05 ; 0,10 ; 0,15 ; 0,20 ; 0,30} ; recalage 946 gelé ensuite. Touche aussi les buts.
     P2 ρ Dixon-Coles fixe par championnat à la place du ρ réestimé chaque lundi :
        ρ ∈ {−0,25 ; −0,20 ; −0,15 ; −0,10 ; −0,05 ; 0 ; 0,05} ; recalage 946 gelé ensuite. Touche aussi les buts.
     P3 recalage 1N2 par issue : p'_k ∝ exp(b_k) · p_k^α (b_1 = 0 ; α, b_N, b_2 par maximum de vraisemblance), appliqué
        aux % bruts À LA PLACE du recalage α de l'étude 946.
     P4 recalage isotonique par issue (régression monotone de l'issue sur le % brut, une par issue, puis
        renormalisation ; % bornés à [0,5 % ; 99,5 %]), à la place du recalage 946.
     P5 demi-vie des pondérations : ξ ∈ {0,0005 ; 0,00075 ; 0,001 ; 0,0015 (actuel)} (la grille 945 s'arrêtait à
        0,0015, retenu partout : on regarde plus long) ; le reste de la chaîne inchangé (recalage 946 gelé).
     P6 fin de saison : décalages b_N, b_2 (comme P3, α = 1) appris sur les seules 5 dernières journées de
        l'apprentissage, par-dessus la version actuelle, appliqués aux 5 dernières journées.
     P7 début de saison : exposant α (comme 946) appris sur les seules journées 1-8 de l'apprentissage, par-dessus la
        version actuelle, appliqué à elles.
     Déjà testé et rejeté, NON refait (le rapport le dit et rappelle les chiffres) : avantage du terrain par équipe
     (956 B), priors des promus / relégués (956 A : retenu seulement en Ligue 2, où il est déjà en production — pas
     dans le bilan public), repos de championnat (956 C), recalage α seul (946 : retenu en Ligue 1, Serie A et Liga,
     déjà dans la version actuelle, rejeté ailleurs). Non testables : xG (absents de Football-Data ; le second
     fournisseur ne les relève que depuis décembre 2026), absences (foot/absents_foot.py : relevées seulement depuis
     le 15/12/2026, aucun historique sans fuite), repos dû aux Coupes d'Europe (matchs de coupe absents de foot/brut).
  3. MESURES de chaque piste sur l'évaluation 2022-26 (7 championnats ensemble et chacun) : écarts de Brier 1N2 et de
     log loss piste − actuel avec IC95 (bootstrap apparié par match, 2 000 tirages, graine 1104) ; calibration 1N2
     (écart moyen pondéré |prévu − observé| sur 10 tranches, en points ; nul prévu moyen contre observé) ; écart de
     Brier plus25 piste − actuel (IC95) ; écart restant piste − clôture sur 2024-26 (IC95), à côté de actuel − clôture.
  4. RÈGLE DE RETENUE (contrôle de multiplicité, 7 pistes) : une piste est RETENUE si, sur l'évaluation 2022-26,
     a. l'écart de Brier 1N2 piste − actuel des 7 championnats ensemble a son IC95 ENTIÈREMENT < 0 ;
     b. l'écart de Brier 1N2 est < 0 dans au moins 5 des 7 championnats ;
     c. plus25 n'est pas dégradé : écart de Brier plus25 piste − actuel des 7 championnats ≤ +0,0002 ET son IC95 n'est
        pas entièrement > 0.
     Rien d'autre (ni la clôture, ni la log loss) ne décide. Les pistes retenues sont ensuite combinées dans l'ordre
     P5, P2, P1, (P3 ou P4 : celle de meilleur Brier d'apprentissage si les deux passent), P7, P6, chaque réglage ou
     coefficient étant rechoisi sur l'apprentissage par-dessus les précédentes, pour donner l'écart restant contre la
     clôture. Rien n'est branché en production par ce paquet.
  Rapport PRIVÉ (mesures contre les cotes, noms de book) : JSON + texte dans --sortie (hors du dépôt, refusé sinon),
  au coffre R2 (prive/etudes/foot_1n2/) avec --coffre. Dans un workflow : toujours par scripts/discret.py.

Usage : python foot/etude_1n2_diagnostic_foot.py --sortie DOSSIER [--csv DOSSIER] [--championnat E0 ...] [--coffre]
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, "scripts"))
import collecte_foot as CO  # noqa: E402
import etude_face_a_face_plus25_foot as FF  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import modele_foot_v2 as V2  # noqa: E402

# 1104 (21/12/2026, Lucas : « améliorer le 1N2 ») : constantes de la règle écrite ci-dessus
PAQUET = 1104
CHAMPIONNATS = ("E0", "F1", "D1", "I1", "SP1", "F2", "E1")
APPRENTISSAGE = ["1617", "1718", "1819", "1920", "2021", "2122"]
EVALUATION = list(E5.JUGEMENT)                         # 2223, 2324, 2425, 2526
RECENT = ["2425", "2526"]
HISTORIQUE = APPRENTISSAGE + ["2223", "2324"]
N_BOOT = 2000
GRAINE = 1104
EPS = 1e-12
GRILLE_THETA = (-0.10, -0.05, 0.0, 0.05, 0.10, 0.15, 0.20, 0.30)
GRILLE_RHO = (-0.25, -0.20, -0.15, -0.10, -0.05, 0.0, 0.05)
GRILLE_XI = (0.0005, 0.00075, 0.001, 0.0015)
JOURNEES_DEBUT = 8
JOURNEES_FIN = 5
REPOS_COURT = 4                                          # repos « court » : moins de 4 jours
TOP_EUROPE = 6
ELITE = ("E0", "F1", "D1", "I1", "SP1")
SUPERIEURE = {"F2": "F1", "E1": "E0"}
INFERIEURE = {"F1": "F2", "E0": "E1"}
ISO_BORNES = (0.005, 0.995)
SEUIL_CONCENTRATION = 10.0                               # points : part de l'écart − part des matchs
MIN_CHAMPIONNATS = 5
TOL_PLUS25 = 0.0002
ORDRE_COMBINAISON = ("P5", "P2", "P1", "P3", "P4", "P7", "P6")
CLE_COFFRE = "prive/etudes/foot_1n2/"
MOIS = {1: "janvier", 2: "février", 3: "mars", 4: "avril", 5: "mai", 6: "juin", 7: "juillet", 8: "août",
        9: "septembre", 10: "octobre", 11: "novembre", 12: "décembre"}
LIBELLES_PISTES = {
    "P1": "nuls : inflation de la diagonale des scores (θ)",
    "P2": "ρ Dixon-Coles fixe par championnat",
    "P3": "recalage 1N2 par issue (α, b_N, b_2)",
    "P4": "recalage isotonique par issue",
    "P5": "demi-vie des pondérations (ξ)",
    "P6": "fin de saison : décalages b_N, b_2 (5 dernières journées)",
    "P7": "début de saison : exposant α (journées 1-8)",
}
# 1104 : ce qui a déjà été jugé (et rejeté) ou qui ne peut pas l'être — dit dans le rapport, jamais refait
DEJA_TESTE = {
    "pen_terrain": "avantage du terrain par équipe — étude 956 (piste B) : rejeté dans les 7 championnats",
    "priors_promus": "priors des promus / relégués (option A de modele_foot_v2) — étude 956 (piste A) : retenu "
                     "seulement en Ligue 2 (déjà en production pour elle, pas dans le bilan public), rejeté en Ligue 1, "
                     "Premier League, Championship, non applicable ailleurs",
    "repos": "repos de championnat (option C de modele_foot_v2) — étude 956 (piste C) : rejeté dans les 7 championnats",
    "alpha_seul": "recalage α seul du 1N2 — étude 946 : retenu en Ligue 1, Serie A, Liga (déjà dans la version "
                  "actuelle), rejeté en Premier League, Bundesliga, Ligue 2, Championship",
}
NON_TESTABLE = {
    "xg": "xG : absents des fichiers Football-Data ; le second fournisseur ne les relève que depuis décembre 2026 "
          "(quelques matchs par jour) — aucun historique",
    "absences": "absences (foot/absents_foot.py) : relevées seulement depuis le 15/12/2026 — aucun historique sans fuite",
    "coupes": "repos dû aux Coupes d'Europe : les matchs de coupe ne sont pas dans foot/brut (seulement le championnat) ; "
              "seul un indicateur indirect (équipe européenne) est regardé au diagnostic",
}


# ───────────────────────────────────────────────────────────────────────────── rejeu (chemin du bilan public)
def rejouer_detail(ch: MO.Championnat, saisons, xi: float, pen: float, delta: float, w: float) -> list[dict]:
    """1104 : exactement etude_modele_foot.rejouer (même boucle, mêmes appels), en gardant en plus l'indice du match,
    λ, μ et ρ (pour les pistes P1 et P2). Réajusté chaque lundi sur les seuls matchs joués AVANT ce lundi."""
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
        par = MO.ajuster(ch, coupure, xi, pen, delta, w, promus, init=init, a_predire=noms)
        if par is None:
            continue
        init = par
        for k in ks:
            lam, mu = MO.buts_attendus(par, ch, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]])
            mk = MO.marches(MO.grille(lam, mu, par["rho"]))
            x, y = ch.bd[k], ch.be[k]
            sortie.append({"s": s, "k": k, "lam": lam, "mu": mu, "rho": par["rho"], "p": mk,
                           "r": "1" if x > y else ("N" if x == y else "2"), "tot": x + y,
                           "btts": bool(x > 0 and y > 0)})
    return sortie


def probas_grille(lam, mu, rho, theta: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """1104 : (P n × 3 [1, N, 2], p plus de 2,5 buts) de grilles Dixon-Coles, en un seul calcul vectorisé.
    Identique à MO.marches(MO.grille(λ, μ, ρ)) pour θ = 0 ; θ ≠ 0 : diagonale × (1 + θ) puis renormalisation (P1)."""
    lam, mu = np.atleast_1d(np.asarray(lam, float)), np.atleast_1d(np.asarray(mu, float))
    rho = np.broadcast_to(np.asarray(rho, float), lam.shape)
    k = np.arange(MO.MAX_BUTS + 1)
    lg = np.array([math.lgamma(x + 1) for x in k])
    pl = np.exp(-lam[:, None] + k[None, :] * np.log(lam)[:, None] - lg[None, :])
    pm = np.exp(-mu[:, None] + k[None, :] * np.log(mu)[:, None] - lg[None, :])
    g = pl[:, :, None] * pm[:, None, :]
    g[:, 0, 0] *= 1 - lam * mu * rho
    g[:, 0, 1] *= 1 + lam * rho
    g[:, 1, 0] *= 1 + mu * rho
    g[:, 1, 1] *= 1 - rho
    g = np.clip(g, 0, None)
    g /= g.sum(axis=(1, 2))[:, None, None]
    if theta:
        g[:, k, k] *= 1 + theta
        g /= g.sum(axis=(1, 2))[:, None, None]
    tot = k[:, None] + k[None, :]
    bas = k[:, None] > k[None, :]                         # lignes = buts du domicile
    P = np.stack([(g * bas).sum(axis=(1, 2)), g[:, k, k].sum(axis=1), (g * bas.T).sum(axis=(1, 2))], axis=1)
    return P, (g * (tot > 2.5)).sum(axis=(1, 2))


def recaler_tableaux(P, p25, rc: dict, retenus) -> tuple[np.ndarray, np.ndarray]:
    """1104 : le recalage gelé 946 (RC.recaler) sur des tableaux : α du 1N2 s'il est retenu, (a, b) de plus2.5 s'il est
    retenu. Mêmes formules que RC.etirer_1n2 et RC.recaler."""
    P, p25 = np.asarray(P, float).copy(), np.asarray(p25, float).copy()
    if "1n2" in retenus:
        v = np.maximum(P, RC.EPS) ** rc["alpha"]
        P = v / v.sum(axis=1, keepdims=True)
    if "plus2.5" in retenus:
        a, b = rc["binaires"]["plus2.5"]
        p25 = 1 / (1 + np.exp(-(a + b * RC.logit(p25))))
    return P, p25


# ───────────────────────────────────────────────────────────────────────────── mesures
def brier_1n2_match(P, r) -> np.ndarray:
    """Brier multiclasse par match Σ_{1,N,2}(p − o)² (même formule que la série 1103)."""
    return FF.brier_1n2_match(P, r)


def composantes_1n2(P, r) -> np.ndarray:
    """1104 : les trois composantes (p_k − o_k)² par match (n × 3) ; leur somme est le Brier du match."""
    P = np.asarray(P, float)
    O = np.zeros_like(P)
    O[np.arange(len(P)), np.asarray(r, int)] = 1.0
    return (P - O) ** 2


def log_loss_match(P, r) -> np.ndarray:
    P = np.asarray(P, float)
    return -np.log(np.clip(P[np.arange(len(P)), np.asarray(r, int)], EPS, 1))


def bootstrap(d, n: int = N_BOOT, graine: int = GRAINE, bloc: int = 200) -> dict:
    """1104 : moyenne d'un écart par match et IC95 par bootstrap apparié (les mêmes matchs tirés pour les deux
    sources : l'écart est calculé match par match avant le tirage). Tirages par blocs (mémoire bornée)."""
    d = np.asarray(d, float)
    if not len(d):
        return {"diff": None, "ic95": [None, None], "n": 0}
    rng = np.random.default_rng(graine)
    moy = []
    for i in range(0, n, bloc):
        idx = rng.integers(0, len(d), size=(min(bloc, n - i), len(d)))
        moy.append(d[idx].mean(axis=1))
    m = np.concatenate(moy)
    return {"diff": round(float(d.mean()), 5), "ic95": [round(float(np.percentile(m, 2.5)), 5),
                                                      round(float(np.percentile(m, 97.5)), 5)], "n": int(len(d))}


def murphy(p, o, bins: int = 10) -> dict:
    """1104 : fiabilité (REL : calibration, plus petit = mieux) et résolution (RES : discrimination, plus grand = mieux)
    de Murphy pour une issue binaire, 10 tranches. Brier ≈ REL − RES + incertitude."""
    p, o = np.asarray(p, float), np.asarray(o, float)
    b = np.minimum((p * bins).astype(int), bins - 1)
    ob = o.mean()
    rel = res = 0.0
    for i in range(bins):
        m = b == i
        if m.any():
            w = m.mean()
            rel += w * (p[m].mean() - o[m].mean()) ** 2
            res += w * (o[m].mean() - ob) ** 2
    return {"rel": round(float(rel), 5), "res": round(float(res), 5), "inc": round(float(ob * (1 - ob)), 5)}


def ecart_calibration_pts(P, r, bins: int = 10) -> float:
    """1104 : calibration 1N2 résumée — écart moyen pondéré |prévu − observé| des 10 tranches, trois issues empilées,
    en points (= 100 × l'ECE de etude_modele_foot.ece)."""
    P = np.asarray(P, float)
    O = np.zeros_like(P)
    O[np.arange(len(P)), np.asarray(r, int)] = 1.0
    p, o = P.ravel(), O.ravel()
    b = np.minimum((p * bins).astype(int), bins - 1)
    tot = sum(abs(p[b == i].mean() - o[b == i].mean()) * (b == i).sum() for i in range(bins) if (b == i).any())
    return round(100 * float(tot / len(p)), 2)


def verdict_ic(ic) -> str:
    bas, haut = ic
    if bas is None:
        return "—"
    return "favorable" if haut < 0 else ("défavorable" if bas > 0 else "indécis")


# ───────────────────────────────────────────────────────────────────────────── calibrations (apprises sur le passé)
def ajuster_softmax(P, r, actifs=(True, True, True), init=(1.0, 0.0, 0.0)) -> list[float]:
    """1104 : (α, b_N, b_2) de p'_k ∝ exp(b_k) · p_k^α par maximum de vraisemblance (Newton, numpy seul).
    actifs : quels paramètres sont appris (les autres restent à leur valeur initiale : α = 1, b = 0)."""
    L = np.log(np.maximum(np.asarray(P, float), EPS))
    r = np.asarray(r, int)
    n = len(L)
    O = np.zeros((n, 3))
    O[np.arange(n), r] = 1.0
    J = np.zeros((n, 3, 3))                              # J[i, k, θ] = ∂z_ik / ∂θ
    J[:, :, 0] = L
    J[:, 1, 1] = 1.0
    J[:, 2, 2] = 1.0
    act = np.array(actifs, bool)
    th = np.array(init, float)

    def perte(t):
        z = L * t[0] + np.array([0.0, t[1], t[2]])
        z -= z.max(axis=1, keepdims=True)
        return float(-np.sum(z[np.arange(n), r] - np.log(np.exp(z).sum(axis=1))))

    f = perte(th)
    for _ in range(100):
        z = L * th[0] + np.array([0.0, th[1], th[2]])
        z -= z.max(axis=1, keepdims=True)
        q = np.exp(z)
        q /= q.sum(axis=1, keepdims=True)
        g = np.einsum("ik,ikt->t", q - O, J)
        W = q[:, :, None] * np.eye(3)[None] - q[:, :, None] * q[:, None, :]
        H = np.einsum("iks,ikl,ilt->st", J, W, J)
        ga, Ha = g[act], H[np.ix_(act, act)] + 1e-9 * np.eye(act.sum())
        pas = np.zeros(3)
        pas[act] = np.linalg.solve(Ha, ga)
        t = 1.0
        while t > 1e-8:
            nt = th - t * pas
            fn = perte(nt)
            if fn <= f + 1e-12:
                break
            t *= 0.5
        gain = f - fn
        th, f = nt, fn
        if np.max(np.abs(t * pas)) < 1e-10 or gain < 1e-12:
            break
    return [float(x) for x in th]


def appliquer_softmax(P, th) -> np.ndarray:
    L = np.log(np.maximum(np.asarray(P, float), EPS))
    z = L * th[0] + np.array([0.0, th[1], th[2]])
    z -= z.max(axis=1, keepdims=True)
    q = np.exp(z)
    return q / q.sum(axis=1, keepdims=True)


def pav(x, y) -> tuple[np.ndarray, np.ndarray]:
    """1104 : régression isotonique croissante (algorithme PAV, numpy seul) ; rend les points (x moyen, y moyen) des
    blocs, à interpoler ensuite."""
    o = np.argsort(np.asarray(x, float), kind="mergesort")
    xs, ys = np.asarray(x, float)[o], np.asarray(y, float)[o]
    bx, by, bw = [], [], []
    for a, b in zip(xs, ys):
        bx.append(a)
        by.append(b)
        bw.append(1.0)
        while len(by) > 1 and by[-2] > by[-1]:
            w = bw[-2] + bw[-1]
            by[-2] = (by[-2] * bw[-2] + by[-1] * bw[-1]) / w
            bx[-2] = (bx[-2] * bw[-2] + bx[-1] * bw[-1]) / w
            bw[-2] = w
            del bx[-1], by[-1], bw[-1]
    return np.array(bx), np.array(by)


def ajuster_isotonique(P, r) -> list:
    P = np.asarray(P, float)
    r = np.asarray(r, int)
    return [pav(P[:, k], (r == k).astype(float)) for k in range(3)]


def appliquer_isotonique(P, iso) -> np.ndarray:
    P = np.asarray(P, float)
    Q = np.column_stack([np.interp(P[:, k], iso[k][0], iso[k][1]) for k in range(3)])
    Q = np.clip(Q, *ISO_BORNES)
    return Q / Q.sum(axis=1, keepdims=True)


def choisir_grille(grille, critere_apprentissage) -> tuple:
    """1104 : le réglage de plus petit critère SUR L'APPRENTISSAGE seulement (la fonction ne reçoit que lui)."""
    essais = [(v, float(critere_apprentissage(v))) for v in grille]
    best = min(essais, key=lambda e: e[1])
    return best[0], [{"valeur": v, "brier_apprentissage": round(c, 5)} for v, c in essais]


# ───────────────────────────────────────────────────────────────────────────── variables des matchs (diagnostic)
def _classement(ch: MO.Championnat, s: str) -> list[int]:
    """Indices des équipes de la saison s, du premier au dernier (points, puis différence de buts)."""
    pts, dif = {}, {}
    for k in range(len(ch.j)):
        if ch.saison[k] != s:
            continue
        a, b, x, y = int(ch.dom[k]), int(ch.ext[k]), ch.bd[k], ch.be[k]
        for e in (a, b):
            pts.setdefault(e, 0)
            dif.setdefault(e, 0)
        pts[a] += 3 if x > y else (1 if x == y else 0)
        pts[b] += 3 if y > x else (1 if x == y else 0)
        dif[a] += x - y
        dif[b] += y - x
    return sorted(pts, key=lambda e: (-pts[e], -dif[e]))


def variables_matchs(ch: MO.Championnat, div: str, equipes_autres: dict | None = None) -> dict:
    """1104 : les variables de diagnostic de chaque match (indice k) — rien ici n'entre dans un % de l'algo.
    equipes_autres : {« sup » : {saison: noms}} de la division supérieure (Ligue 2, Championship)."""
    n = len(ch.j)
    sup = (equipes_autres or {}).get("sup", {})
    joues = {}
    journee = np.zeros(n, int)
    for k in range(n):                                   # matchs déjà joués avant le JOUR du match
        s, j = ch.saison[k], int(ch.j[k])
        nd = sum(1 for jj in joues.get((s, int(ch.dom[k])), []) if jj < j)
        ne = sum(1 for jj in joues.get((s, int(ch.ext[k])), []) if jj < j)
        journee[k] = 1 + max(nd, ne)
        joues.setdefault((s, int(ch.dom[k])), []).append(j)
        joues.setdefault((s, int(ch.ext[k])), []).append(j)
    nb_journees = {s: 2 * (len(eq) - 1) for s, eq in ch.equipes_saison.items()}
    fin = np.array([journee[k] > nb_journees[ch.saison[k]] - JOURNEES_FIN for k in range(n)])
    rd, re_ = V2.jours_repos(ch)
    with np.errstate(invalid="ignore"):
        court = (rd < REPOS_COURT) | (re_ < REPOS_COURT)
    semaine = np.array([dt.date.fromordinal(int(x)).weekday() in (1, 2, 3) for x in ch.j])
    mois = np.array([dt.date.fromordinal(int(x)).month for x in ch.j])
    saisons = sorted(ch.equipes_saison)
    bas3, europe = {}, {}
    for s in saisons:
        cl = _classement(ch, s)
        bas3[s] = set(cl[-3:])
        europe[MO_suivante(s)] = set(cl[:TOP_EUROPE]) if div in ELITE else set()
    promu = np.zeros(n, bool)
    descendu = np.zeros(n, bool)
    bas = np.zeros(n, bool)
    euro = np.zeros(n, bool)
    terrain = np.full(n, np.nan)
    cache_promus, cache_terrain = {}, {}
    for k in range(n):
        s = ch.saison[k]
        if s not in cache_promus:
            pr = ch.promus(s)
            prec = MO.saison_precedente(s)
            d_ = {e for e in pr if e in sup.get(prec, set())}
            cache_promus[s] = ({ch.idx[e] for e in pr - d_}, {ch.idx[e] for e in d_})
        pu, de = cache_promus[s]
        a, b = int(ch.dom[k]), int(ch.ext[k])
        promu[k] = a in pu or b in pu
        descendu[k] = a in de or b in de
        bas[k] = a in bas3.get(s, set()) or b in bas3.get(s, set())
        euro[k] = a in europe.get(s, set()) or b in europe.get(s, set())
        if s not in cache_terrain:
            cache_terrain[s] = avantage_terrain(ch, s)
        terrain[k] = cache_terrain[s].get(a, np.nan)
    return {"journee": journee, "fin": fin, "court": court, "semaine": semaine, "mois": mois, "promu": promu,
            "descendu": descendu, "bas": bas, "euro": euro, "terrain": terrain}


def MO_suivante(s: str) -> str:
    a = int(s[2:])
    return f"{a:02d}{(a + 1) % 100:02d}"


def avantage_terrain(ch: MO.Championnat, s: str, mini: int = 15) -> dict:
    """{équipe: points par match à domicile − à l'extérieur} sur les 2 saisons précédant s (ce championnat)."""
    p1 = MO.saison_precedente(s)
    garde = {p1, MO.saison_precedente(p1)}
    dom, ext = {}, {}
    for k in range(len(ch.j)):
        if ch.saison[k] not in garde:
            continue
        a, b, x, y = int(ch.dom[k]), int(ch.ext[k]), ch.bd[k], ch.be[k]
        dom.setdefault(a, []).append(3 if x > y else (1 if x == y else 0))
        ext.setdefault(b, []).append(3 if y > x else (1 if x == y else 0))
    return {e: float(np.mean(dom[e]) - np.mean(ext[e])) for e in dom
            if len(dom[e]) >= mini and len(ext.get(e, [])) >= mini}


# ───────────────────────────────────────────────────────────────────────────── contexte d'un championnat
def lire_clotures_div(div: str, dossier_csv: str | None, saisons) -> dict:
    """{(date, dom, ext): (P clôture [1, N, 2], source)} — B365C sans marge, sinon PSC (book sharp) sans marge.
    Mesure seulement : rien de ceci n'entre dans l'algo."""
    out = {}
    for s in saisons:
        try:
            t = FF.texte_saison(s, dossier_csv, div)
        except SystemExit:
            continue
        for cle, c in FF.lire_clotures(t, "1n2").items():
            if "B365C" in c:
                out[cle] = (FF.sans_marge_prop_n(c["B365C"]), "B365C")
            elif "PC" in c:
                out[cle] = (FF.sans_marge_prop_n(c["PC"]), "PC")
    return out


def tableaux(lignes: list[dict], rc: dict, retenus) -> dict:
    """1104 : les lignes d'un rejeu en tableaux : brut (1N2, plus25), actuel (recalage 946 gelé), issues, λ, μ, ρ."""
    Pb = np.array([[l["p"][o] for o in "1N2"] for l in lignes], float).reshape(-1, 3)
    p25b = np.array([l["p"]["plus"][2.5] for l in lignes], float)
    Pa, p25a = recaler_tableaux(Pb, p25b, rc, retenus)
    return {"k": np.array([l["k"] for l in lignes], int), "s": np.array([l["s"] for l in lignes]),
            "r": np.array(["1N2".index(l["r"]) for l in lignes], int),
            "plus": np.array([l["tot"] > 2.5 for l in lignes], float),
            "lam": np.array([l["lam"] for l in lignes], float), "mu": np.array([l["mu"] for l in lignes], float),
            "rho": np.array([l["rho"] for l in lignes], float), "Pb": Pb, "p25b": p25b, "Pa": Pa, "p25a": p25a}


def contexte(div: str, dossier_csv: str | None, journal=print) -> dict:
    """1104 : réglages gelés, rejeux d'apprentissage et d'évaluation (version actuelle), variables, clôtures."""
    e5 = json.load(open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8"))["championnats"][div]
    e6 = json.load(open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8"))["championnats"][div]
    bp = os.path.join(ICI, "bilan_historique_foot.json")
    bilan = json.load(open(bp, encoding="utf-8"))["championnats"].get(div, {}) if os.path.exists(bp) else {}
    r = e5["reglages"]
    reg = {"xi": r["xi"], "pen": r["pen"], "delta": r["delta"], "w": r["w_C"] if e5["modele_retenu"] == "C" else 0.0}
    rc = {"alpha": e6["recalage"]["alpha"], "binaires": e6["recalage"]["binaires"]}
    retenus = set(e6["recalage_retenu"])
    ch = MO.Championnat(CO.charger(div))
    autres = {}
    if div in SUPERIEURE:
        dsup = CO.charger(SUPERIEURE[div])
        autres["sup"] = {s: {m[2] for m in ms} | {m[3] for m in ms} for s, ms in dsup["saisons"].items()}
    t0 = time.time()
    app = tableaux(rejouer_detail(ch, APPRENTISSAGE, **reg), rc, retenus)
    ev = tableaux(rejouer_detail(ch, EVALUATION, **reg), rc, retenus)
    journal(f"   {div} : rejeux {len(app['k'])} + {len(ev['k'])} matchs ({time.time() - t0:.0f} s)")
    # contrôle 1 : le calcul vectorisé des grilles redonne MO.marches (θ = 0)
    P0, q0 = probas_grille(ev["lam"], ev["mu"], ev["rho"])
    ecart_grille = float(max(np.abs(P0 - ev["Pb"]).max(), np.abs(q0 - ev["p25b"]).max()))
    # contrôle 2 : le Brier 1N2 de la version actuelle redonne le bilan public
    b_ev = round(float(brier_1n2_match(ev["Pa"], ev["r"]).mean()), 4)
    var = variables_matchs(ch, div, autres)
    clo = lire_clotures_div(div, dossier_csv, HISTORIQUE + RECENT)
    for T in (app, ev):
        T["clo"] = np.full((len(T["k"]), 3), np.nan)
        T["src"] = np.array([""] * len(T["k"]), dtype=object)
        for i, k in enumerate(T["k"]):
            cle = (dt.date.fromordinal(int(ch.j[k])).isoformat(), ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]])
            if cle in clo:
                T["clo"][i], T["src"][i] = clo[cle][0], clo[cle][1]
        for v, tab in var.items():
            T[v] = tab[T["k"]]
        T["div"] = np.array([div] * len(T["k"]))
    return {"div": div, "nom": CO.DIVS[div], "ch": ch, "reg": reg, "rc": rc, "retenus": retenus, "app": app, "ev": ev,
            "controle": {"brier_1n2_evaluation": b_ev, "brier_1n2_bilan_public": bilan.get("brier_1n2"),
                         "identique_bilan": bilan.get("brier_1n2") is not None and b_ev == bilan.get("brier_1n2"),
                         "ecart_max_grille_vectorisee": float(f"{ecart_grille:.2e}"),
                         "recalage_946": sorted(retenus), "reglages_945": reg}}


# ───────────────────────────────────────────────────────────────────────────── 1. diagnostic
def _concat(ctxs, partie: str, saisons, cles) -> dict:
    """Les matchs de plusieurs championnats (partie « app » / « ev »), restreints aux saisons demandées."""
    out = {c: [] for c in cles}
    for ctx in ctxs:
        T = ctx[partie]
        m = np.isin(T["s"], list(saisons))
        for c in cles:
            out[c].append(T[c][m])
    return {c: (np.concatenate(v) if v else np.array([])) for c, v in out.items()}


CLES_DIAG = ("div", "s", "r", "Pa", "clo", "src", "lam", "mu", "journee", "fin", "court", "semaine", "mois", "promu",
             "descendu", "bas", "euro", "terrain")


def lignes_periode(ctxs, periode: str) -> dict:
    """1104 : les matchs d'une période avec algo ET clôture — « recent » (2024-26, grand book seulement, comme la
    série 1103) ou « historique » (2016-24, grand book sinon book sharp)."""
    if periode == "recent":
        D = _concat(ctxs, "ev", RECENT, CLES_DIAG)
        ok = D["src"] == "B365C"
    else:
        A = _concat(ctxs, "app", APPRENTISSAGE, CLES_DIAG)
        B = _concat(ctxs, "ev", ["2223", "2324"], CLES_DIAG)
        D = {c: np.concatenate([A[c], B[c]]) for c in CLES_DIAG}
        ok = D["src"] != ""
    return {c: v[ok] for c, v in D.items()}


def _case(d_tot: float, n_tot: int, comp_a, comp_c, mask, D, nuls: bool = False) -> dict:
    da = comp_a[mask].sum(axis=1)
    dc = comp_c[mask].sum(axis=1)
    d = da - dc
    b = bootstrap(d)
    out = {"n": int(mask.sum()), "part_matchs_pct": round(100 * mask.sum() / n_tot, 1),
           "brier_algo": round(float(da.mean()), 4) if mask.any() else None,
           "brier_cloture": round(float(dc.mean()), 4) if mask.any() else None,
           "ecart": b["diff"], "ic95": b["ic95"],
           "part_ecart_pct": round(100 * float(d.sum()) / d_tot, 1) if d_tot else None}
    if out["part_ecart_pct"] is not None:
        out["concentre"] = bool(out["part_ecart_pct"] - out["part_matchs_pct"] >= SEUIL_CONCENTRATION
                                and b["ic95"][0] is not None and b["ic95"][0] > 0)
    if nuls and mask.any():
        out["nul_prevu_algo_pct"] = round(100 * float(D["Pa"][mask, 1].mean()), 1)
        out["nul_prevu_cloture_pct"] = round(100 * float(D["clo"][mask, 1].mean()), 1)
        out["nul_observe_pct"] = round(100 * float((D["r"][mask] == 1).mean()), 1)
    return out


def segments(D: dict) -> dict:
    """1104 : les segments de la règle (b) — {segment: [(libellé, masque)]}."""
    fav = np.maximum(D["clo"][:, 0], D["clo"][:, 2])
    force = np.abs(D["lam"] - D["mu"])
    t = D["terrain"]
    connu = ~np.isnan(t)
    q1, q2 = (np.nanpercentile(t, [100 / 3, 200 / 3]) if connu.any() else (0, 0))
    seg = {
        "favori_cloture": [("< 40 %", fav < 0.4), ("40-50 %", (fav >= 0.4) & (fav < 0.5)),
                           ("50-60 %", (fav >= 0.5) & (fav < 0.6)), ("60-70 %", (fav >= 0.6) & (fav < 0.7)),
                           ("≥ 70 %", fav >= 0.7)],
        "ecart_force_algo": [("< 0,25", force < 0.25), ("0,25-0,5", (force >= 0.25) & (force < 0.5)),
                             ("0,5-0,75", (force >= 0.5) & (force < 0.75)), ("0,75-1", (force >= 0.75) & (force < 1)),
                             ("1-1,5", (force >= 1) & (force < 1.5)), ("≥ 1,5", force >= 1.5)],
        "debut_saison": [(f"journées 1-{JOURNEES_DEBUT}", D["journee"] <= JOURNEES_DEBUT),
                         (f"journées {JOURNEES_DEBUT + 1} et +", D["journee"] > JOURNEES_DEBUT)],
        "fin_saison": [(f"{JOURNEES_FIN} dernières journées", D["fin"]), ("le reste", ~D["fin"])],
        "promu": [("avec un promu", D["promu"]), ("sans", ~D["promu"])],
        "descendu": [("avec un descendu (Ligue 2, Championship)", D["descendu"]), ("sans", ~D["descendu"])],
        "bas_classement": [("avec une des 3 dernières", D["bas"]), ("sans", ~D["bas"])],
        "repos_court": [("une équipe a < 4 jours de repos", D["court"]), ("sinon", ~D["court"])],
        "semaine": [("mardi-jeudi", D["semaine"]), ("autres jours", ~D["semaine"])],
        "equipe_europeenne": [("avec une équipe européenne (top 6 n−1, élite)", D["euro"]), ("sans", ~D["euro"])],
        "terrain_domicile": [("tiers bas", connu & (t < q1)), ("tiers moyen", connu & (t >= q1) & (t < q2)),
                             ("tiers haut", connu & (t >= q2)), ("inconnu", ~connu)],
        "mois": [(MOIS[m], D["mois"] == m) for m in (7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6)],
    }
    return {k: [(lib, m) for lib, m in v if m.any()] for k, v in seg.items()}


def diagnostiquer(D: dict) -> dict:
    """1104 : la décomposition de l'écart de Brier algo − clôture (règle 1)."""
    n = len(D["r"])
    if not n:
        return {"n": 0}
    ca, cc = composantes_1n2(D["Pa"], D["r"]), composantes_1n2(D["clo"], D["r"])
    d = ca.sum(axis=1) - cc.sum(axis=1)
    d_tot = float(d.sum())
    out = {"n": n, "sources_cloture": {s: int((D["src"] == s).sum()) for s in ("B365C", "PC")},
           "brier_algo": round(float(ca.sum(axis=1).mean()), 4), "brier_cloture": round(float(cc.sum(axis=1).mean()), 4),
           "log_loss_algo": round(float(log_loss_match(D["Pa"], D["r"]).mean()), 4),
           "log_loss_cloture": round(float(log_loss_match(D["clo"], D["r"]).mean()), 4),
           "ecart": bootstrap(d),
           "calibration_pts": {"algo": ecart_calibration_pts(D["Pa"], D["r"]),
                               "cloture": ecart_calibration_pts(D["clo"], D["r"])}}
    out["par_issue"] = {}
    for kk, o in enumerate("1N2"):
        ok = (D["r"] == kk).astype(float)
        dk = ca[:, kk] - cc[:, kk]
        out["par_issue"][o] = {
            "ecart": bootstrap(dk), "part_ecart_pct": round(100 * float(dk.sum()) / d_tot, 1) if d_tot else None,
            "observe_pct": round(100 * float(ok.mean()), 1),
            "prevu_algo_pct": round(100 * float(D["Pa"][:, kk].mean()), 1),
            "prevu_cloture_pct": round(100 * float(D["clo"][:, kk].mean()), 1),
            "murphy_algo": murphy(D["Pa"][:, kk], ok), "murphy_cloture": murphy(D["clo"][:, kk], ok)}
    out["segments"] = {}
    for nom, cases in segments(D).items():
        out["segments"][nom] = {lib: _case(d_tot, n, ca, cc, m, D, nuls=nom in ("ecart_force_algo", "favori_cloture"))
                                for lib, m in cases}
    out["par_championnat"] = {}
    for div in CHAMPIONNATS:
        m = D["div"] == div
        if m.any():
            out["par_championnat"][div] = _case(d_tot, n, ca, cc, m, D)
            out["par_championnat"][div]["par_issue"] = {
                o: bootstrap((ca[m, kk] - cc[m, kk])) for kk, o in enumerate("1N2")}
            out["par_championnat"][div]["calibration_pts"] = {"algo": ecart_calibration_pts(D["Pa"][m], D["r"][m]),
                                                             "cloture": ecart_calibration_pts(D["clo"][m], D["r"][m])}
            out["par_championnat"][div]["nul"] = {
                "prevu_algo_pct": round(100 * float(D["Pa"][m, 1].mean()), 1),
                "prevu_cloture_pct": round(100 * float(D["clo"][m, 1].mean()), 1),
                "observe_pct": round(100 * float((D["r"][m] == 1).mean()), 1)}
    out["concentrations"] = sorted(
        ([nom, lib, c["part_ecart_pct"], c["part_matchs_pct"], c["ecart"], c["ic95"]]
         for nom, cases in out["segments"].items() for lib, c in cases.items() if c.get("concentre")),
        key=lambda x: -(x[2] - x[3]))
    return out


# ───────────────────────────────────────────────────────────────────────────── 2. pistes
def _brier(P, r) -> float:
    return float(brier_1n2_match(P, r).mean())


def piste_P1(ctx: dict, base: dict | None = None) -> dict:
    """P1 : diagonale × (1 + θ), θ choisi sur l'apprentissage ; recalage 946 gelé ensuite."""
    app, ev = (base or ctx)["app"], (base or ctx)["ev"]
    rc, ret = ctx["rc"], ctx["retenus"]

    def prevoir(T, th):
        P, q = probas_grille(T["lam"], T["mu"], T.get("rho_piste", T["rho"]), th)
        return recaler_tableaux(P, q, rc, ret)

    theta, grille = choisir_grille(GRILLE_THETA, lambda th: _brier(prevoir(app, th)[0], app["r"]))
    return {"reglage": {"theta": theta}, "grille": grille, "app": prevoir(app, theta), "ev": prevoir(ev, theta),
            "brut": lambda T: probas_grille(T["lam"], T["mu"], T.get("rho_piste", T["rho"]), theta)}


def piste_P2(ctx: dict, base: dict | None = None) -> dict:
    """P2 : ρ fixe par championnat à la place du ρ du lundi, choisi sur l'apprentissage ; recalage 946 gelé."""
    app, ev = (base or ctx)["app"], (base or ctx)["ev"]
    rc, ret = ctx["rc"], ctx["retenus"]

    def prevoir(T, rho):
        P, q = probas_grille(T["lam"], T["mu"], np.full(len(T["lam"]), rho))
        return recaler_tableaux(P, q, rc, ret)

    rho, grille = choisir_grille(GRILLE_RHO, lambda x: _brier(prevoir(app, x)[0], app["r"]))
    return {"reglage": {"rho": rho}, "grille": grille, "app": prevoir(app, rho), "ev": prevoir(ev, rho),
            "brut": lambda T: probas_grille(T["lam"], T["mu"], np.full(len(T["lam"]), rho))}


def piste_P3(ctx: dict, base: dict | None = None) -> dict:
    """P3 : p'_k ∝ exp(b_k) p_k^α appris sur les % BRUTS de l'apprentissage, à la place du recalage 946 du 1N2."""
    app, ev = (base or ctx)["app"], (base or ctx)["ev"]
    th = ajuster_softmax(app["Pb"], app["r"])
    return {"reglage": {"alpha": round(th[0], 4), "b_N": round(th[1], 4), "b_2": round(th[2], 4)},
            "app": (appliquer_softmax(app["Pb"], th), app["p25a"]), "ev": (appliquer_softmax(ev["Pb"], th), ev["p25a"])}


def piste_P4(ctx: dict, base: dict | None = None) -> dict:
    """P4 : isotonique par issue appris sur les % BRUTS de l'apprentissage, à la place du recalage 946 du 1N2."""
    app, ev = (base or ctx)["app"], (base or ctx)["ev"]
    iso = ajuster_isotonique(app["Pb"], app["r"])
    return {"reglage": {"blocs_par_issue": [int(len(x[0])) for x in iso]},
            "app": (appliquer_isotonique(app["Pb"], iso), app["p25a"]),
            "ev": (appliquer_isotonique(ev["Pb"], iso), ev["p25a"])}


def piste_P5(ctx: dict, journal=print) -> dict:
    """P5 : ξ choisi sur l'apprentissage (rejeu complet pour chaque valeur) ; recalage 946 gelé."""
    ch, reg, rc, ret = ctx["ch"], ctx["reg"], ctx["rc"], ctx["retenus"]
    rejeux = {}
    for xi in GRILLE_XI:
        if xi == reg["xi"]:
            rejeux[xi] = (ctx["app"], ctx["ev"])
        else:
            r2 = {**reg, "xi": xi}
            rejeux[xi] = (tableaux(rejouer_detail(ch, APPRENTISSAGE, **r2), rc, ret),
                          tableaux(rejouer_detail(ch, EVALUATION, **r2), rc, ret))
            for a, b in ((rejeux[xi][0], ctx["app"]), (rejeux[xi][1], ctx["ev"])):
                assert np.array_equal(a["k"], b["k"]), "P5 : les matchs du rejeu ne correspondent plus"
    xi, grille = choisir_grille(GRILLE_XI, lambda x: _brier(rejeux[x][0]["Pa"], rejeux[x][0]["r"]))
    a, e = rejeux[xi]
    journal(f"   {ctx['div']} P5 : ξ = {xi}")
    return {"reglage": {"xi": xi}, "grille": grille, "app": (a["Pa"], a["p25a"]), "ev": (e["Pa"], e["p25a"]),
            "tableaux": (a, e)}


def piste_P6(ctx: dict, base: dict | None = None, P_app=None, P_ev=None) -> dict:
    """P6 : b_N, b_2 appris sur les 5 dernières journées de l'apprentissage, par-dessus la version actuelle."""
    app, ev = (base or ctx)["app"], (base or ctx)["ev"]
    Pa_app = app["Pa"] if P_app is None else P_app
    Pa_ev = ev["Pa"] if P_ev is None else P_ev
    m = app["fin"]
    th = ajuster_softmax(Pa_app[m], app["r"][m], actifs=(False, True, True)) if m.any() else [1.0, 0.0, 0.0]

    def prevoir(P, masque):
        Q = P.copy()
        if masque.any():
            Q[masque] = appliquer_softmax(P[masque], th)
        return Q

    return {"reglage": {"b_N": round(th[1], 4), "b_2": round(th[2], 4), "n_apprentissage": int(m.sum())},
            "app": (prevoir(Pa_app, app["fin"]), app["p25a"]), "ev": (prevoir(Pa_ev, ev["fin"]), ev["p25a"])}


def piste_P7(ctx: dict, base: dict | None = None, P_app=None, P_ev=None) -> dict:
    """P7 : exposant α appris sur les journées 1-8 de l'apprentissage, par-dessus la version actuelle."""
    app, ev = (base or ctx)["app"], (base or ctx)["ev"]
    Pa_app = app["Pa"] if P_app is None else P_app
    Pa_ev = ev["Pa"] if P_ev is None else P_ev
    ma, me = app["journee"] <= JOURNEES_DEBUT, ev["journee"] <= JOURNEES_DEBUT
    th = ajuster_softmax(Pa_app[ma], app["r"][ma], actifs=(True, False, False)) if ma.any() else [1.0, 0.0, 0.0]

    def prevoir(P, masque):
        Q = P.copy()
        if masque.any():
            Q[masque] = appliquer_softmax(P[masque], th)
        return Q

    return {"reglage": {"alpha": round(th[0], 4), "n_apprentissage": int(ma.sum())},
            "app": (prevoir(Pa_app, ma), app["p25a"]), "ev": (prevoir(Pa_ev, me), ev["p25a"])}


def evaluer(ctxs: list[dict], preds: dict) -> dict:
    """1104 : mesures d'une piste sur l'évaluation 2022-26 (règle 3) et verdict (règle 4).
    preds = {div: (P évaluation, p25 évaluation)}, alignés sur ctx["ev"]."""
    dB, dL, d25, par = [], [], [], {}
    Pp_all, Pa_all, r_all = [], [], []
    rest_p, rest_a = [], []
    for ctx in ctxs:
        ev = ctx["ev"]
        Pp, q = preds[ctx["div"]]
        r = ev["r"]
        db = brier_1n2_match(Pp, r) - brier_1n2_match(ev["Pa"], r)
        dl = log_loss_match(Pp, r) - log_loss_match(ev["Pa"], r)
        dq = (q - ev["plus"]) ** 2 - (ev["p25a"] - ev["plus"]) ** 2
        dB.append(db)
        dL.append(dl)
        d25.append(dq)
        Pp_all.append(Pp)
        Pa_all.append(ev["Pa"])
        r_all.append(r)
        m = np.isin(ev["s"], RECENT) & (ev["src"] == "B365C")
        bc = brier_1n2_match(ev["clo"][m], r[m])
        rp, ra = brier_1n2_match(Pp[m], r[m]) - bc, brier_1n2_match(ev["Pa"][m], r[m]) - bc
        rest_p.append(rp)
        rest_a.append(ra)
        par[ctx["div"]] = {"n": int(len(r)), "brier_actuel": round(_brier(ev["Pa"], r), 4),
                           "brier_piste": round(_brier(Pp, r), 4), "ecart_brier": bootstrap(db),
                           "ecart_log_loss": bootstrap(dl), "ecart_plus25": bootstrap(dq),
                           "calibration_pts": {"actuel": ecart_calibration_pts(ev["Pa"], r),
                                               "piste": ecart_calibration_pts(Pp, r)},
                           "nul": {"prevu_actuel_pct": round(100 * float(ev["Pa"][:, 1].mean()), 1),
                                   "prevu_piste_pct": round(100 * float(Pp[:, 1].mean()), 1),
                                   "observe_pct": round(100 * float((r == 1).mean()), 1)},
                           "reste_cloture_2024_26": {"actuel": bootstrap(ra), "piste": bootstrap(rp)}}
    dB, dL, d25 = np.concatenate(dB), np.concatenate(dL), np.concatenate(d25)
    Pp_all, Pa_all, r_all = np.concatenate(Pp_all), np.concatenate(Pa_all), np.concatenate(r_all)
    out = {"n": int(len(dB)), "ecart_brier": bootstrap(dB), "ecart_log_loss": bootstrap(dL),
           "ecart_plus25": bootstrap(d25),
           "calibration_pts": {"actuel": ecart_calibration_pts(Pa_all, r_all), "piste": ecart_calibration_pts(Pp_all, r_all)},
           "nul": {"prevu_actuel_pct": round(100 * float(Pa_all[:, 1].mean()), 1),
                   "prevu_piste_pct": round(100 * float(Pp_all[:, 1].mean()), 1),
                   "observe_pct": round(100 * float((r_all == 1).mean()), 1)},
           "reste_cloture_2024_26": {"actuel": bootstrap(np.concatenate(rest_a)),
                                     "piste": bootstrap(np.concatenate(rest_p))},
           "par_championnat": par}
    out["championnats_ameliores"] = sum(1 for v in par.values() if v["ecart_brier"]["diff"] < 0)
    out["decision"] = retenir(out)
    return out


def retenir(ev: dict) -> dict:
    """1104 : règle de retenue (règle 4) — a. IC95 du Brier 1N2 des 7 ensemble entièrement < 0 ; b. ≥ 5 championnats
    améliorés ; c. plus25 non dégradé (écart ≤ +0,0002 et IC95 pas entièrement > 0)."""
    a = ev["ecart_brier"]["ic95"][1] is not None and ev["ecart_brier"]["ic95"][1] < 0
    b = ev["championnats_ameliores"] >= MIN_CHAMPIONNATS
    p = ev["ecart_plus25"]
    c = p["diff"] is not None and p["diff"] <= TOL_PLUS25 and not (p["ic95"][0] > 0)
    motifs = []
    if not a:
        motifs.append(f"IC95 du Brier 1N2 [{p_fmt(ev['ecart_brier']['ic95'][0])} ; {p_fmt(ev['ecart_brier']['ic95'][1])}]"
                      " pas entièrement < 0")
    if not b:
        motifs.append(f"seulement {ev['championnats_ameliores']} championnats améliorés sur 7 (5 exigés)")
    if not c:
        motifs.append(f"plus25 dégradé ({p_fmt(p['diff'])})")
    return {"a_ic95_favorable": bool(a), "b_5_sur_7": bool(b), "c_plus25_intact": bool(c),
            "retenue": bool(a and b and c), "motifs": motifs}


def p_fmt(x) -> str:
    return "—" if x is None else f"{x:+.5f}"


def lancer_pistes(ctxs: list[dict], journal=print) -> dict:
    """1104 : les 7 pistes, chacune seule, réglées sur l'apprentissage et jugées sur l'évaluation."""
    res = {}
    fonctions = {"P1": piste_P1, "P2": piste_P2, "P3": piste_P3, "P4": piste_P4, "P6": piste_P6, "P7": piste_P7}
    brutes = {}
    for nom in ("P1", "P2", "P3", "P4", "P5", "P6", "P7"):
        t0 = time.time()
        par_div = {}
        for ctx in ctxs:
            par_div[ctx["div"]] = piste_P5(ctx, journal) if nom == "P5" else fonctions[nom](ctx)
        brutes[nom] = par_div
        ev = evaluer(ctxs, {d: v["ev"] for d, v in par_div.items()})
        ev["reglages"] = {d: v["reglage"] for d, v in par_div.items()}
        ev["grilles"] = {d: v["grille"] for d, v in par_div.items() if "grille" in v}
        ev["brier_apprentissage"] = {d: {"actuel": round(_brier(c["app"]["Pa"], c["app"]["r"]), 5),
                                         "piste": round(_brier(par_div[d]["app"][0], c["app"]["r"]), 5)}
                                     for d, c in ((c["div"], c) for c in ctxs)}
        ev["libelle"] = LIBELLES_PISTES[nom]
        res[nom] = ev
        dcs = ev["decision"]
        journal(f"   {nom} {LIBELLES_PISTES[nom]} : écart Brier {p_fmt(ev['ecart_brier']['diff'])} "
                f"IC95 [{p_fmt(ev['ecart_brier']['ic95'][0])} ; {p_fmt(ev['ecart_brier']['ic95'][1])}] · "
                f"{ev['championnats_ameliores']}/7 · plus25 {p_fmt(ev['ecart_plus25']['diff'])} → "
                f"{'RETENUE' if dcs['retenue'] else 'rejetée'} ({time.time() - t0:.0f} s)")
    return res, brutes


def combiner(ctxs: list[dict], retenues: list[str], res: dict, brutes: dict, journal=print) -> dict | None:
    """1104 : les pistes retenues ensemble, dans l'ordre de la règle, chaque réglage rechoisi sur l'apprentissage
    par-dessus les précédentes. Rend l'évaluation de la combinaison (et l'écart restant contre la clôture)."""
    if not retenues:
        return None
    ordre = [p for p in ORDRE_COMBINAISON if p in retenues]
    if "P3" in ordre and "P4" in ordre:                  # une seule recalibration : la meilleure à l'apprentissage
        b3 = sum(v["piste"] for v in res["P3"]["brier_apprentissage"].values())
        b4 = sum(v["piste"] for v in res["P4"]["brier_apprentissage"].values())
        ordre.remove("P4" if b3 <= b4 else "P3")
    preds, reglages = {}, {}
    for ctx in ctxs:
        d = ctx["div"]
        app, ev = dict(ctx["app"]), dict(ctx["ev"])
        reg_d = {}
        if "P5" in ordre:
            a, e = brutes["P5"][d]["tableaux"]
            app, ev = dict(a), dict(e)
            for T, src in ((app, ctx["app"]), (ev, ctx["ev"])):
                for c in ("clo", "src", "div", "journee", "fin", "court", "semaine", "mois", "promu", "descendu",
                          "bas", "euro", "terrain"):
                    T[c] = src[c]
            reg_d["P5"] = brutes["P5"][d]["reglage"]
        base = {"app": app, "ev": ev}
        if "P2" in ordre:
            p2 = piste_P2(ctx, base)
            reg_d["P2"] = p2["reglage"]
            for T in (app, ev):
                T["rho_piste"] = np.full(len(T["lam"]), p2["reglage"]["rho"])
                T["Pb"], T["p25b"] = p2["brut"](T)
                T["Pa"], T["p25a"] = recaler_tableaux(T["Pb"], T["p25b"], ctx["rc"], ctx["retenus"])
        if "P1" in ordre:
            p1 = piste_P1(ctx, base)
            reg_d["P1"] = p1["reglage"]
            for T in (app, ev):
                T["Pb"], T["p25b"] = p1["brut"](T)
                T["Pa"], T["p25a"] = recaler_tableaux(T["Pb"], T["p25b"], ctx["rc"], ctx["retenus"])
        for nom, f in (("P3", piste_P3), ("P4", piste_P4)):
            if nom in ordre:
                p = f(ctx, base)
                reg_d[nom] = p["reglage"]
                app["Pa"], ev["Pa"] = p["app"][0], p["ev"][0]
        for nom, f in (("P7", piste_P7), ("P6", piste_P6)):
            if nom in ordre:
                p = f(ctx, base, app["Pa"], ev["Pa"])
                reg_d[nom] = p["reglage"]
                app["Pa"], ev["Pa"] = p["app"][0], p["ev"][0]
        preds[d] = (ev["Pa"], ev["p25a"])
        reglages[d] = reg_d
    out = evaluer(ctxs, preds)
    out["ordre"] = ordre
    out["reglages"] = reglages
    journal(f"   combinaison {'+'.join(ordre)} : écart Brier {p_fmt(out['ecart_brier']['diff'])} ; reste contre la "
            f"clôture 2024-26 {p_fmt(out['reste_cloture_2024_26']['piste']['diff'])} (actuel "
            f"{p_fmt(out['reste_cloture_2024_26']['actuel']['diff'])})")
    return out


def rappel_956() -> dict:
    """1104 : les chiffres des pistes déjà jugées (956 ; gain de log loss 1N2 sur 2022-26, positif = mieux)."""
    p = os.path.join(ICI, "etude_ameliorations_foot.json")
    if not os.path.exists(p):
        return {}
    doc = json.load(open(p, encoding="utf-8"))["championnats"]
    out = {}
    for nom, cle in (("A", "priors_promus"), ("B", "pen_terrain"), ("C", "repos")):
        out[cle] = {div: ({"gain_log_loss_1n2": v["pistes"][nom]["jugement"]["gain_par_marche"]["1n2"],
                           "retenue": v["pistes"][nom]["retenue"]} if v["pistes"][nom].get("applicable")
                          else "non applicable") for div, v in doc.items()}
    return out


# ───────────────────────────────────────────────────────────────────────────── rapport texte
def _ic(b) -> str:
    if not b or b.get("diff") is None:
        return "—"
    return f"{b['diff']:+.4f} [{b['ic95'][0]:+.4f} ; {b['ic95'][1]:+.4f}]"


def texte(doc: dict) -> str:
    L = [f"1N2 DE L'ALGO FOOT : DIAGNOSTIC ET PISTES (paquet {PAQUET}, {doc['date']}) — RAPPORT PRIVÉ", "",
         "Écart = Brier 1N2 (Σ sur 1/N/2) algo − clôture sans marge (grand book, sinon book sharp avant 2019-20) ; "
         "positif = l'algo fait moins bien. IC95 bootstrap apparié par match (2 000 tirages, graine 1104).", ""]
    L.append("CONTRÔLES")
    for div, c in doc["controles"].items():
        L.append(f"  {div} : Brier 1N2 2022-26 rejoué {c['brier_1n2_evaluation']} (bilan public "
                 f"{c['brier_1n2_bilan_public']}) → {'identique' if c['identique_bilan'] else 'DIFFÉRENT'} ; "
                 f"grille vectorisée écart max {c['ecart_max_grille_vectorisee']} ; recalage 946 {c['recalage_946']}")
    for per, titre in (("recent", "2024-25 + 2025-26"), ("historique", "2016-17 → 2023-24")):
        D = doc["diagnostic"][per]
        if not D.get("n"):
            continue
        L += ["", f"== DIAGNOSTIC {titre} : n = {D['n']} (sources de clôture {D['sources_cloture']})",
              f"  Brier algo {D['brier_algo']} · clôture {D['brier_cloture']} · écart {_ic(D['ecart'])} · log loss "
              f"{D['log_loss_algo']} / {D['log_loss_cloture']} · calibration (pts) algo {D['calibration_pts']['algo']} "
              f"clôture {D['calibration_pts']['cloture']}"]
        L.append("  Par issue (composante de l'écart, part, prévu algo / clôture / observé, Murphy REL·RES algo | clôture) :")
        for o, v in D["par_issue"].items():
            ma, mc = v["murphy_algo"], v["murphy_cloture"]
            L.append(f"    {o} : {_ic(v['ecart'])} part {v['part_ecart_pct']} % · prévu {v['prevu_algo_pct']} / "
                     f"{v['prevu_cloture_pct']} / obs {v['observe_pct']} % · REL {ma['rel']:.5f} RES {ma['res']:.5f} | "
                     f"REL {mc['rel']:.5f} RES {mc['res']:.5f}")
        L.append("  Par championnat (écart total ; par issue 1 / N / 2 ; calibration pts algo / clôture ; nul prévu "
                 "algo / clôture / obs) :")
        for div, v in D["par_championnat"].items():
            pi = v["par_issue"]
            L.append(f"    {div:<4} n={v['n']:<5} {_ic({'diff': v['ecart'], 'ic95': v['ic95']})} ; "
                     f"1 {pi['1']['diff']:+.4f} N {pi['N']['diff']:+.4f} 2 {pi['2']['diff']:+.4f} ; calib "
                     f"{v['calibration_pts']['algo']} / {v['calibration_pts']['cloture']} ; nul {v['nul']['prevu_algo_pct']}"
                     f" / {v['nul']['prevu_cloture_pct']} / {v['nul']['observe_pct']} %")
        for nom, cases in D["segments"].items():
            L.append(f"  Segment {nom} :")
            for lib, c in cases.items():
                x = (f"    {lib:<46} n={c['n']:<5} ({c['part_matchs_pct']:>5} % des matchs) écart "
                     f"{_ic({'diff': c['ecart'], 'ic95': c['ic95']})} part de l'écart {c['part_ecart_pct']} %")
                if "nul_observe_pct" in c:
                    x += (f" · nul prévu algo {c['nul_prevu_algo_pct']} / clôture {c['nul_prevu_cloture_pct']} / "
                          f"obs {c['nul_observe_pct']} %")
                if c.get("concentre"):
                    x += "  ← CONCENTRATION"
                L.append(x)
        L.append("  Concentrations (règle 1c) : " + ("; ".join(
            f"{n} « {l} » (part de l'écart {p} % pour {m} % des matchs)" for n, l, p, m, _, _ in D["concentrations"])
            or "aucune"))
    L += ["", "== PISTES (réglées sur 2016-22, jugées sur 2022-26 jamais vu ; écart piste − actuel, négatif = mieux)"]
    for nom, v in doc["pistes"].items():
        dcs = v["decision"]
        L.append(f"  {nom} {v['libelle']} : {'RETENUE' if dcs['retenue'] else 'REJETÉE'}"
                 + ("" if dcs["retenue"] else f" ({' ; '.join(dcs['motifs'])})"))
        L.append(f"     Brier 1N2 {_ic(v['ecart_brier'])} · log loss {_ic(v['ecart_log_loss'])} · plus25 "
                 f"{_ic(v['ecart_plus25'])} · {v['championnats_ameliores']}/7 · calibration (pts) "
                 f"{v['calibration_pts']['actuel']} → {v['calibration_pts']['piste']} · nul prévu "
                 f"{v['nul']['prevu_actuel_pct']} → {v['nul']['prevu_piste_pct']} (obs {v['nul']['observe_pct']}) %")
        L.append(f"     reste contre la clôture 2024-26 : actuel {_ic(v['reste_cloture_2024_26']['actuel'])} → piste "
                 f"{_ic(v['reste_cloture_2024_26']['piste'])}")
        for div, p in v["par_championnat"].items():
            L.append(f"       {div:<4} réglage {v['reglages'][div]} · Brier {p['brier_actuel']} → {p['brier_piste']} "
                     f"{_ic(p['ecart_brier'])} · plus25 {p_fmt(p['ecart_plus25']['diff'])} · calib "
                     f"{p['calibration_pts']['actuel']} → {p['calibration_pts']['piste']} · reste clôture "
                     f"{p_fmt(p['reste_cloture_2024_26']['actuel']['diff'])} → "
                     f"{p_fmt(p['reste_cloture_2024_26']['piste']['diff'])}")
    L += ["", "== DÉJÀ TESTÉ (non refait)"] + [f"  {v}" for v in DEJA_TESTE.values()]
    for cle, v in doc.get("rappel_956", {}).items():
        L.append(f"     956 {cle} (gain de log loss 1N2 2022-26, + = mieux) : " + " ; ".join(
            f"{d} {x if isinstance(x, str) else format(x['gain_log_loss_1n2'], '+.5f')}" for d, x in v.items()))
    L += ["", "== NON TESTABLE"] + [f"  {v}" for v in NON_TESTABLE.values()]
    c = doc.get("combinaison")
    L += ["", "== PISTES RETENUES : " + (", ".join(doc["retenues"]) or "aucune")]
    if c:
        L.append(f"  combinaison {'+'.join(c['ordre'])} : Brier {_ic(c['ecart_brier'])} · reste contre la clôture "
                 f"2024-26 {_ic(c['reste_cloture_2024_26']['piste'])} (actuel {_ic(c['reste_cloture_2024_26']['actuel'])})")
        for div, p in c["par_championnat"].items():
            L.append(f"    {div:<4} {c['reglages'][div]} · reste {p_fmt(p['reste_cloture_2024_26']['actuel']['diff'])} → "
                     f"{p_fmt(p['reste_cloture_2024_26']['piste']['diff'])}")
    else:
        L.append("  aucune piste ne passe la règle : la version actuelle reste la référence (écart restant inchangé).")
    return "\n".join(L) + "\n"


# ───────────────────────────────────────────────────────────────────────────── lancement
def etudier(divs, dossier_csv: str | None, journal=print) -> dict:
    t0 = time.time()
    ctxs = [contexte(d, dossier_csv, journal) for d in divs]
    doc = {"paquet": PAQUET, "date": dt.date.today().isoformat(), "championnats": list(divs),
           "regle": __doc__.split("RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)", 1)[1].split("Usage :", 1)[0].strip(),
           "controles": {c["div"]: c["controle"] for c in ctxs}, "diagnostic": {}}
    for per in ("recent", "historique"):
        doc["diagnostic"][per] = diagnostiquer(lignes_periode(ctxs, per))
        journal(f"   diagnostic {per} : n = {doc['diagnostic'][per].get('n')}")
    res, brutes = lancer_pistes(ctxs, journal)
    doc["pistes"] = res
    doc["retenues"] = [n for n, v in res.items() if v["decision"]["retenue"]]
    doc["combinaison"] = combiner(ctxs, doc["retenues"], res, brutes, journal)
    doc["deja_teste"] = DEJA_TESTE
    doc["rappel_956"] = rappel_956()
    doc["non_testable"] = NON_TESTABLE
    doc["duree_s"] = round(time.time() - t0)
    return doc


def main(argv: list[str]) -> int:
    def opt(nom):
        return argv[argv.index(nom) + 1] if nom in argv and argv.index(nom) + 1 < len(argv) else None

    sortie, dossier_csv = opt("--sortie"), opt("--csv")
    if not sortie:
        raise SystemExit("::error::--sortie DOSSIER obligatoire (hors du dépôt : rapport privé)")
    if not FF._hors_depot(sortie):
        raise SystemExit("::error::--sortie doit être HORS du dépôt (rapport privé)")
    divs = [a for a in argv if a in CHAMPIONNATS] or list(CHAMPIONNATS)
    os.makedirs(sortie, exist_ok=True)
    doc = etudier(divs, dossier_csv)
    t = texte(doc)
    pj, pt = os.path.join(sortie, "etude_1n2_foot.json"), os.path.join(sortie, "etude_1n2_foot.txt")
    with open(pj, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    with open(pt, "w", encoding="utf-8") as f:
        f.write(t)
    print(t)
    if "--coffre" in argv:
        FF.vers_coffre({CLE_COFFRE + "etude_1n2_foot.json": (pj, "application/json"),
                        CLE_COFFRE + "etude_1n2_foot.txt": (pt, "text/plain; charset=utf-8")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
