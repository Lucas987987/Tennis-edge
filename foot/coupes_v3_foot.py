#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/coupes_v3_foot.py — paquet 987 : les briques de la troisième étape des Coupes d'Europe (fonctions pures,
partagées par l'étude foot/etude_coupes_v3_foot.py et par la production foot/previsions_foot.py). Le module ne lit ni
n'écrit aucun fichier ; numpy seul. Les briques du 983 (foot/coupes_v2_foot.py) ne changent pas : le modèle publié
reste calculé par elles, à l'identique.

ÉTHIQUE DE MESURE (écrite le 14/12/2026 AVANT tout calcul de ce paquet, non modifiable ensuite)
  La période 2021-22 → 2025-26 a déjà servi DEUX fois pour le 1N2, « plus de 2,5 buts » et « les deux marquent » en
  coupe (études 966 et 983). Elle ne sert pas une troisième fois pour ces trois pronostics :
    - toute amélioration du modèle qui les touche (le CANDIDAT) se DÉCIDE sur l'apprentissage 2011-12 → 2020-21
      seulement (rejeu glissant du 983 : chaque saison de 2015-16 à 2020-21 prédite par les saisons d'avant) ;
    - elle se JUGE ensuite EN DIRECT, en « fantôme » : chaque match de coupe reçoit les % du modèle publié ET ceux du
      candidat, figés au coup d'envoi, jamais montrés ; à 150 matchs jugés, une seule fois, le candidat remplace le
      modèle publié pour un pronostic si sa log loss est meilleure de plus de 2 erreurs types (écart mesuré match par
      match) ; sinon on garde le modèle publié.
  Les NOUVEAUX pronostics de coupe (jamais jugés en coupe) suivent la règle normale : appris sur 2011-21, jugés UNE
  fois sur 2021-26 (règle complète dans foot/etude_coupes_v3_foot.py).

LE CANDIDAT : le modèle du 983 (mêmes forces de championnat, mêmes niveaux, mêmes options) avec en plus
  1. tous les championnats disponibles (ceux du 983 et ceux lus sur ESPN : Croatie, Serbie, Tchéquie, Ukraine…) :
     moins d'équipes au niveau « inconnu » ;
  2. six covariables, chacune retenue ou écartée AUTOMATIQUEMENT, dans cet ordre fixe, sur le rejeu glissant de
     l'apprentissage, par le critère du 983 (la somme des trois log loss baisse d'au moins 0,001 ET de plus de 2
     erreurs types) ; z s'ajoute à log λ (domicile) et à log μ (extérieur) avec un coefficient appris :
       tempo         t = moyenne des deux écarts attaque − défense : (t, t). Le 983 n'a qu'un coefficient (β) pour
                     l'écart de force ; celui-ci règle à part le NIVEAU DE BUTS du match (pente trop faible de
                     « plus de 2,5 buts » : le total de buts varie moins d'un match à l'autre que le modèle ne le dit) ;
       forme_champ   forme récente en championnat : différence de buts moyenne des 5 derniers matchs de championnat
                     avant le match, moins celle des 38 derniers (0 sous 10 matchs) : (f_dom − f_ext, f_ext − f_dom) ;
       debut_saison  niveau de la saison en cours contre la saison passée (transferts) : n / (n + 8) × (différence de
                     buts moyenne de la saison en cours − celle de la saison passée), n = matchs joués cette saison ;
       fatigue       un match (championnat ou coupe) dans les 3 jours avant : (f_ext − f_dom, f_dom − f_ext) ;
       aller         match retour : d = buts d'avance de l'équipe qui reçoit après l'aller, borné à ±3 : un
                     coefficient sur λ, un sur μ ;
       deplacement   distance entre les pays des deux championnats, en milliers de km (1,5 si un pays est inconnu,
                     0 dans le même pays) : (dist, −dist).
     Une équipe « inconnue » a 0 pour la forme, le début de saison et la fatigue de championnat.
  3. un recalage du 1N2 à deux paramètres par coupe, p_k ∝ p_k^α · exp(d · [k = nul]) — le terme du nul vise l'ECE
     de la Ligue des champions, juste au-dessus du seuil au 983 —, retenu seulement s'il fait mieux que α seul sur
     le rejeu glissant de l'apprentissage, saison par saison laissée de côté (même critère : 0,001 et 2 erreurs
     types sur la log loss du 1N2).

NOUVEAUX PRONOSTICS (tirés de la grille de scores du modèle PUBLIÉ, sans nouveau modèle de buts)
  plus de 1,5 / 3,5 buts (recalage logistique par coupe appris sur le rejeu glissant de l'apprentissage) ; double
  chance 1N, N2, 12 (somme des issues du 1N2 recalé) ; écart de buts (victoire par 2 buts ou plus, domicile /
  extérieur) ; score exact (15 scores + « autre ») ; mi-temps (buts attendus à la mi-temps = κ × ceux du match, ρ
  propre, comme le paquet 954) ; QUALIFICATION d'un match retour, règle écrite d'avance :
     score cumulé = aller + retour (grille du temps réglementaire) ; égalité : jusqu'en 2020-21 la règle des buts à
     l'extérieur départage (elle est supprimée depuis 2021-22) ; sinon prolongation = 30 minutes au tiers des buts
     attendus du match (Poisson indépendants, FACTEUR_PROLONGATION = 1/3) ; encore égalité : tirs au but à 50 / 50.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calibration_foot as CA  # noqa: E402
import coupes_v2_foot as C2  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import nouveaux_foot as NF  # noqa: E402

COVARIABLES = ("tempo", "forme_champ", "debut_saison", "fatigue", "aller", "deplacement")
FORME_COURTE, FORME_LONGUE, FORME_MIN = 5, 38, 10
K_DEBUT = 8.0
JOURS_FATIGUE = 3
ALLER_BORNE = 3
DIST_INCONNUE = 1.5
FACTEUR_PROLONGATION = 1.0 / 3.0
DERNIERE_SAISON_BUTS_EXTERIEUR = 2020            # 2020-21 : dernière saison avec la règle des buts à l'extérieur
MOIS_ALLER_RETOUR = (2, 3, 4, 5, 7, 8)           # confrontations aller-retour : tours préliminaires et phase finale
FANTOME_N, FANTOME_Z = 150, 2.0
PRONOS_FANTOME = ("1n2", "plus2.5", "btts")
BINAIRES = ("plus1.5", "plus2.5", "plus3.5", "btts")
SCORES = ("0-0", "1-0", "0-1", "1-1", "2-0", "0-2", "2-1", "1-2", "2-2", "3-0", "0-3", "3-1", "1-3", "3-2", "2-3")
AUTRE = "autre"
EPS = 1e-9
# centre approximatif du pays de chaque championnat (latitude, longitude) : pour la covariable « deplacement »
PAYS = {"F1": (46.6, 2.4), "F2": (46.6, 2.4), "E0": (52.5, -1.5), "E1": (52.5, -1.5), "D1": (51.0, 10.0),
        "I1": (42.8, 12.5), "SP1": (40.2, -3.6), "P1": (39.6, -8.0), "N1": (52.2, 5.3), "B1": (50.6, 4.6),
        "SC0": (56.5, -4.0), "T1": (39.0, 35.0), "G1": (38.5, 23.0), "AUT": (47.6, 14.1), "SWZ": (46.8, 8.2),
        "DNK": (56.0, 10.0), "NOR": (61.0, 9.0), "SWE": (60.0, 15.0), "POL": (52.0, 19.4), "ROU": (45.9, 25.0),
        "RUS": (55.7, 37.6), "IRL": (53.2, -8.0), "FIN": (62.0, 25.5), "CRO": (45.2, 15.5), "SRB": (44.0, 20.9),
        "CZE": (49.8, 15.5), "UKR": (49.0, 31.4), "ISR": (31.5, 34.9), "CYP": (35.0, 33.2), "HUN": (47.2, 19.4),
        "BUL": (42.7, 25.3), "SVK": (48.7, 19.5), "SVN": (46.1, 14.8), "AZE": (40.3, 47.7), "KAZ": (48.0, 67.0),
        "BLR": (53.7, 27.9), "BIH": (44.2, 17.8)}


# ---------------------------------------------------------------- noms : les championnats lus sur ESPN

def noms_complets(noms: dict, championnats: dict, codes_espn) -> dict:
    """La table des noms, complétée pour les championnats lus sur ESPN : leurs équipes portent déjà le nom ESPN (la
    même source écrit les coupes), la table y est l'identité. Les autres championnats ne changent pas."""
    out = {d: dict(t) for d, t in (noms or {}).items() if isinstance(t, dict)}
    for d in codes_espn:
        ch = championnats.get(d)
        if ch is not None and len(ch.j):
            out[d] = {e: e for e in ch.equipes}
    return out


# ---------------------------------------------------------------- covariables

def distance(a: str, b: str) -> float:
    """Milliers de km entre les pays de deux championnats ; DIST_INCONNUE si l'un est inconnu ; 0 dans le même pays."""
    if a not in PAYS or b not in PAYS:
        return DIST_INCONNUE
    (la, lo), (lb, lob) = PAYS[a], PAYS[b]
    if (la, lo) == (lb, lob):
        return 0.0
    p1, p2 = math.radians(la), math.radians(lb)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lob - lo) / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h))) / 1000.0


def histoires(championnats: dict) -> dict:
    """{(championnat, équipe): (jours triés, différences de buts, saisons)} : les matchs de championnat de chaque équipe."""
    brut: dict = {}
    for d, ch in championnats.items():
        for k in range(len(ch.j)):
            x, y, j, s = float(ch.bd[k]), float(ch.be[k]), int(ch.j[k]), ch.saison[k]
            brut.setdefault((d, ch.equipes[ch.dom[k]]), []).append((j, x - y, s))
            brut.setdefault((d, ch.equipes[ch.ext[k]]), []).append((j, y - x, s))
    out = {}
    for cle, v in brut.items():
        v.sort(key=lambda t: t[0])
        out[cle] = (np.array([t[0] for t in v], dtype=np.int64), np.array([t[1] for t in v]), [t[2] for t in v])
    return out


def forme_championnat(h, o: int) -> float:
    """Différence de buts moyenne des 5 derniers matchs de championnat avant le jour o, moins celle des 38 derniers."""
    if h is None:
        return 0.0
    n = int(np.searchsorted(h[0], o, side="left"))
    if n < FORME_MIN:
        return 0.0
    return float(h[1][max(0, n - FORME_COURTE):n].mean() - h[1][max(0, n - FORME_LONGUE):n].mean())


def debut_saison(h, o: int, saison: str) -> float:
    """n / (n + 8) × (différence de buts moyenne de la saison en cours − celle de la saison passée)."""
    if h is None:
        return 0.0
    n = int(np.searchsorted(h[0], o, side="left"))
    prec = MO.saison_precedente(saison)
    cur = [h[1][i] for i in range(max(0, n - 60), n) if h[2][i] == saison]
    avant = [h[1][i] for i in range(max(0, n - 120), n) if h[2][i] == prec]
    if not cur or len(avant) < FORME_MIN:
        return 0.0
    return float(len(cur) / (len(cur) + K_DEBUT) * (np.mean(cur) - np.mean(avant)))


def enrichir(lignes: list[dict], championnats: dict) -> list[dict]:
    """Les lignes de coupes_v2_foot.preparer avec leurs covariables : l["z"] = {"fc", "ds", "fat", "al", "dist"} et
    l["aller"] = (buts de l'équipe qui reçoit au retour, buts de l'autre) lors de l'aller, s'il est connu. Rien n'est
    lu après la veille du match."""
    H = histoires(championnats)
    coupe_jours: dict = {}
    par_affiche: dict = {}
    for l in lignes:
        for ident in (l["idd"], l["ide"]):
            coupe_jours.setdefault(ident, []).append(l["o"])
        if l["x"] is not None and l["y"] is not None:
            par_affiche.setdefault((l["coupe"], l["idd"], l["ide"]), []).append(l)
    out = []
    for l in lignes:
        o = l["o"]
        v = {}
        for cote, ident in (("d", l["idd"]), ("e", l["ide"])):
            h = H.get(ident)
            fat = any(o - JOURS_FATIGUE <= j < o for j in coupe_jours.get(ident, ()))
            if not fat and h is not None:
                n = int(np.searchsorted(h[0], o, side="left"))
                fat = n > 0 and int(h[0][n - 1]) >= o - JOURS_FATIGUE
            v[cote] = (forme_championnat(h, o), debut_saison(h, o, l["s"]), 1.0 if fat else 0.0)
        aller = None
        if l.get("retour"):
            cands = [a for a in par_affiche.get((l["coupe"], l["ide"], l["idd"]), ()) if 0 < o - a["o"] <= C2.RETOUR_JOURS]
            if cands:
                a = max(cands, key=lambda t: t["o"])
                aller = (int(a["y"]), int(a["x"]))            # l'équipe qui reçoit au retour jouait à l'extérieur à l'aller
        z = {"fc": v["d"][0] - v["e"][0], "ds": v["d"][1] - v["e"][1], "fat": v["e"][2] - v["d"][2],
             "al": float(max(-ALLER_BORNE, min(ALLER_BORNE, aller[0] - aller[1]))) if aller else 0.0,
             "dist": distance(l["idd"][0], l["ide"][0])}
        out.append({**l, "z": z, "aller": aller})
    return out


def _options(options: dict | None) -> dict:
    return {o: bool((options or {}).get(o)) for o in C2.OPTIONS + COVARIABLES}


def colonnes(l: dict, opt: dict) -> list[tuple[float, float]]:
    """Les covariables actives d'une ligne, dans l'ordre fixe : [(ajout à log λ, ajout à log μ)] par coefficient."""
    z = l.get("z") or {}
    out = []
    if opt.get("tempo"):
        (_, ad, dd), (_, ae, de) = l["dom"], l["ext"]
        t = ((ad - de) + (ae - dd)) / 2.0
        out.append((t, t))
    for cle, nom in (("forme_champ", "fc"), ("debut_saison", "ds"), ("fatigue", "fat")):
        if opt.get(cle):
            out.append((z.get(nom, 0.0), -z.get(nom, 0.0)))
    if opt.get("aller"):
        out += [(z.get("al", 0.0), 0.0), (0.0, z.get("al", 0.0))]
    if opt.get("deplacement"):
        out.append((z.get("dist", 0.0), -z.get("dist", 0.0)))
    return out


# ---------------------------------------------------------------- apprentissage (le 983 + covariables)

def apprendre(lignes: list, divs, reference: str, pen: float, options: dict | None = None) -> dict:
    """coupes_v2_foot.apprendre avec les covariables en plus (même vraisemblance de Poisson, même pénalité, même
    Newton). Sans covariable active, le résultat est celui du 983. Renvoie les mêmes clés, plus "cov" (les
    coefficients des covariables dans l'ordre de colonnes())."""
    opt = _options(options)
    lignes = [l for l in lignes if l["x"] is not None and l["y"] is not None]
    n = len(lignes)
    if n == 0:
        raise ValueError("aucun match d'apprentissage")
    libres = sorted(d for d in (set(divs) | {C2.INCONNU}) if d != reference)
    coupes = sorted({l["coupe"] for l in lignes})
    nl, nc = len(libres), len(coupes)
    il = {d: k for k, d in enumerate(libres)}
    ic = {c: k for k, c in enumerate(coupes)}
    j_ko = 2 * nl + 2 * nc
    j_ret = j_ko + (nc if opt["phase"] else 0)
    j_beta = j_ret + (2 if opt["retour"] else 0)
    j_cov = j_beta + (1 if opt["etirement"] else 0)
    ncov = len(colonnes(lignes[0], opt))
    p = j_cov + ncov
    X = np.zeros((2 * n, p))
    off = np.zeros(2 * n)
    y = np.zeros(2 * n)
    w = np.ones(2 * n)
    dernier = max(C2.annee(l["s"]) for l in lignes)
    for k, l in enumerate(lignes):
        (ld, ad, dd), (le, ae, de) = l["dom"], l["ext"]
        c = 2 * nl + 2 * ic[l["coupe"]]
        off[2 * k], off[2 * k + 1] = ad - de, ae - dd
        y[2 * k], y[2 * k + 1] = l["x"], l["y"]
        X[2 * k, c] = X[2 * k, c + 1] = X[2 * k + 1, c] = 1.0
        if ld in il:
            X[2 * k, il[ld]] += 1.0
            X[2 * k + 1, nl + il[ld]] -= 1.0
        if le in il:
            X[2 * k + 1, il[le]] += 1.0
            X[2 * k, nl + il[le]] -= 1.0
        if opt["phase"] and l.get("ko"):
            X[2 * k, j_ko + ic[l["coupe"]]] = 1.0
        if opt["retour"] and l.get("retour"):
            X[2 * k, j_ret] = X[2 * k + 1, j_ret] = 1.0
            X[2 * k, j_ret + 1] = 1.0
        if opt["etirement"]:
            X[2 * k, j_beta], X[2 * k + 1, j_beta] = ad - de, ae - dd
        for i, (zl, zm) in enumerate(colonnes(l, opt)):
            X[2 * k, j_cov + i], X[2 * k + 1, j_cov + i] = zl, zm
        if opt["recence"]:
            w[2 * k] = w[2 * k + 1] = C2.RECENCE ** (dernier - C2.annee(l["s"]))
    masque = np.zeros(p)
    masque[:2 * nl] = 1.0

    def valeur(t):
        e = off + X @ t
        return float(np.sum(w * (np.exp(np.clip(e, -30, 30)) - y * e)) + pen * np.sum(masque * t * t))

    t = np.zeros(p)
    base = math.log(max(float(y.mean()), 0.3))
    for k in range(nc):
        t[2 * nl + 2 * k] = base
    ft = valeur(t)
    for _ in range(100):
        mu = np.exp(np.clip(off + X @ t, -30, 30))
        g = X.T @ (w * (mu - y)) + 2 * pen * masque * t
        H = (X * (w * mu)[:, None]).T @ X + np.diag(2 * pen * masque + 1e-6)
        try:
            pas = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            pas = g
        s, q, fq = 1.0, t, ft
        while s > 1e-8:
            q = t - s * pas
            fq = valeur(q)
            if fq <= ft - 1e-4 * s * float(g @ pas):
                break
            s *= 0.5
        if not fq <= ft:
            break
        ecart, t, ft = ft - fq, q, fq
        if abs(ecart) < 1e-10 or np.max(np.abs(s * pas)) < 1e-9:
            break
    mu = np.exp(np.clip(off + X @ t, -30, 30))
    rho = MO.estimer_rho(y[0::2], y[1::2], mu[0::2], mu[1::2], w[0::2])
    compte: dict = {}
    for l in lignes:
        for d in {l["dom"][0], l["ext"][0]}:
            compte[d] = compte.get(d, 0) + 1
    dec = {d: {"att": round(float(t[il[d]]), 5), "def": round(float(t[nl + il[d]]), 5), "n": compte.get(d, 0)}
           for d in libres}
    dec[reference] = {"att": 0.0, "def": 0.0, "n": compte.get(reference, 0)}
    return {"reference": reference, "pen_niveau": pen, "n": n, "rho": round(float(rho), 5), "options": opt,
            "beta": round(float(t[j_beta]), 5) if opt["etirement"] else 0.0,
            "retour": {"c": round(float(t[j_ret]), 5), "h": round(float(t[j_ret + 1]), 5)} if opt["retour"]
            else {"c": 0.0, "h": 0.0},
            "cov": [round(float(v), 5) for v in t[j_cov:j_cov + ncov]],
            "decalages": dict(sorted(dec.items())),
            "coupes": {c: {"c": round(float(t[2 * nl + 2 * k]), 5), "h": round(float(t[2 * nl + 2 * k + 1]), 5),
                           "h_ko": round(float(t[j_ko + k]), 5) if opt["phase"] else 0.0,
                           "n": sum(1 for l in lignes if l["coupe"] == c)} for c, k in ic.items()}}


def attendus(params: dict, l: dict) -> tuple[float, float]:
    """Buts attendus (domicile, extérieur) : ceux du 983, multipliés par l'effet des covariables retenues."""
    lam, mu = C2.attendus(params, l)
    cov = params.get("cov") or []
    if cov:
        cols = colonnes(l, params.get("options") or {})
        lam *= math.exp(sum(c * z[0] for c, z in zip(cov, cols)))
        mu *= math.exp(sum(c * z[1] for c, z in zip(cov, cols)))
    return lam, mu


def predire(params: dict, l: dict) -> dict:
    lam, mu = attendus(params, l)
    return MO.marches(MO.grille(lam, mu, params["rho"]))


def modele(lignes_app: list[dict], lignes: list[dict], divs, reference: str, pen: float, options: dict,
           herite: dict | None) -> tuple[dict, dict, list[dict]]:
    """Les deux passes du 983 : (1) p0 sans forme ni covariable (le même que le 983) ; (2) formes de coupe d'après
    p0 ; (3) p1 avec les formes et les covariables."""
    saisons = {l["s"] for l in lignes_app}
    p0 = C2.heriter(C2.apprendre(lignes_app, divs, reference, pen, options), herite)
    avec = C2.formes(lignes, p0, options)
    p1 = C2.heriter(apprendre([l for l in avec if l["s"] in saisons], divs, reference, pen, options), herite)
    return p0, p1, avec


def issue(l: dict, p: dict) -> dict:
    return {**C2.issue(l, p), "x": l["x"], "y": l["y"], "o": l["o"]}


def rejouer(lignes: list[dict], divs, reference: str, pen: float, options: dict, apprentissage: list, plis: list,
            herite: dict | None) -> list[dict]:
    """Le rejeu glissant du 983 (chaque saison de `plis` prédite par les saisons d'apprentissage d'avant)."""
    out = []
    for f in plis:
        avant = {s for s in apprentissage if C2.annee(s) < C2.annee(f)}
        app = [l for l in lignes if l["s"] in avant]
        if not app:
            continue
        vues = [l for l in lignes if l["s"] in avant or l["s"] == f]
        _p0, p1, avec = modele(app, vues, divs, reference, pen, options, herite)
        for l in avec:
            if l["s"] == f and l["x"] is not None and l["coupe"] in p1["coupes"]:
                out.append(issue(l, predire(p1, l)))
    return out


def choisir(lignes: list[dict], divs, reference: str, pen: float, apprentissage: list, plis: list, herite: dict | None,
            base: dict | None = None, seuil: float = C2.SEUIL_OPTION, journal=lambda t: None):
    """Choix glouton des covariables, dans l'ordre fixe COVARIABLES, à partir des options `base` (celles du 983), par
    le critère du 983. Renvoie (options, détail, rejeu final)."""
    retenues = _options(base)
    for o in COVARIABLES:
        retenues[o] = False
    pred = rejouer(lignes, divs, reference, pen, retenues, apprentissage, plis, herite)
    notes = C2.notes(pred)
    detail = {"n": len(pred), "depart": round(float(notes.mean()), 5) if len(notes) else None, "seuil": seuil,
              "erreurs_types": C2.Z_OPTION, "options": {}}
    journal(f"  candidat — rejeu glissant de l'apprentissage : {len(pred)} matchs, note de départ {detail['depart']}")
    for o in COVARIABLES:
        if len(notes) < 2:
            detail["options"][o] = {"gain": None, "retenue": False}
            continue
        essai = {**retenues, o: True}
        pe = rejouer(lignes, divs, reference, pen, essai, apprentissage, plis, herite)
        d = notes - C2.notes(pe)
        g, et = float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))
        ok = bool(g >= seuil and g > C2.Z_OPTION * et)
        detail["options"][o] = {"gain": round(g, 5), "erreur_type": round(et, 5), "retenue": ok}
        journal(f"  covariable {o:13} gain {g:+.5f} (erreur type {et:.5f}) → {'retenue' if ok else 'écartée'}")
        if ok:
            retenues, pred, notes = essai, pe, notes - d
    detail["arrivee"] = round(float(notes.mean()), 5) if len(notes) else None
    return retenues, detail, pred


# ---------------------------------------------------------------- recalage du candidat

def recaler_1n2(p: dict, alpha: float, nul: float = 0.0) -> dict:
    """p_k ∝ p_k^α · exp(nul · [k = N])."""
    v = {k: max(p[k], EPS) ** alpha * (math.exp(nul) if k == "N" else 1.0) for k in "1N2"}
    s = sum(v.values())
    return {k: v[k] / s for k in "1N2"}


def apprendre_nul(lignes: list[dict]) -> tuple[float, float]:
    """(α, d) du recalage à deux paramètres, par maximum de vraisemblance (Newton, numpy seul)."""
    L = np.log(np.clip(np.array([[l["p"]["1"], l["p"]["N"], l["p"]["2"]] for l in lignes], dtype=float), EPS, 1.0))
    obs = np.array(["1N2".index(l["r"]) for l in lignes])
    F = np.stack([L, np.tile(np.array([0.0, 1.0, 0.0]), (len(lignes), 1))], axis=2)        # (n, 3, 2)
    t = np.array([1.0, 0.0])
    for _ in range(60):
        e = F @ t
        e -= e.max(axis=1, keepdims=True)
        q = np.exp(e)
        q /= q.sum(axis=1, keepdims=True)
        moy = (q[:, :, None] * F).sum(axis=1)
        g = (F[np.arange(len(lignes)), obs] - moy).sum(axis=0)
        H = np.einsum("nk,nki,nkj->ij", q, F, F) - moy.T @ moy + 1e-9 * np.eye(2)
        pas = np.linalg.solve(H, g)
        t = t + np.clip(pas, -1.0, 1.0)
        if np.max(np.abs(pas)) < 1e-10:
            break
    return float(min(max(t[0], 0.3), 3.0)), float(min(max(t[1], -1.0), 1.0))


def apprendre_recalage(pred: list[dict], coupes, herite: dict | None, nul: bool = False,
                       n_min: int = C2.RECALAGE_MIN) -> dict:
    """{coupe: {"alpha", "nul", "binaires": {plus1.5, plus2.5, plus3.5, btts: [a, b]}, "n"}} sur les lignes du rejeu
    glissant de l'apprentissage. Moins de `n_min` lignes : la coupe hérite, sinon reste neutre."""
    out = {}
    for c in coupes:
        L = [l for l in pred if l["coupe"] == c]
        if len(L) < n_min:
            continue
        rc = RC.apprendre(L)
        a, d = apprendre_nul(L) if nul else (float(rc["alpha"]), 0.0)
        out[c] = {"alpha": round(a, 4), "nul": round(d, 4),
                  "binaires": {k: [round(float(v), 4) for v in rc["binaires"][k]] for k in BINAIRES}, "n": len(L)}
    for c in coupes:
        if c not in out:
            source = (herite or {}).get(c)
            if source in out:
                out[c] = {**out[source], "n": 0, "herite_de": source}
            else:
                out[c] = {"alpha": 1.0, "nul": 0.0, "binaires": {k: [0.0, 1.0] for k in BINAIRES}, "n": 0}
    return out


def recaler(p: dict, rc: dict | None) -> dict:
    """Les probabilités recalées d'un match : 1N2 (α, terme du nul), plus de 1,5 / 2,5 / 3,5 buts, les deux marquent."""
    if not rc:
        return p
    q = dict(p)
    q["plus"] = dict(p["plus"])
    q.update(recaler_1n2(p, rc.get("alpha", 1.0), rc.get("nul", 0.0)))
    for k, (a, b) in (rc.get("binaires") or {}).items():
        v = p["btts"] if k == "btts" else p["plus"][float(k[4:])]
        v = min(max(v, EPS), 1 - EPS)
        r = 1.0 / (1.0 + math.exp(-(a + b * math.log(v / (1 - v)))))
        if k == "btts":
            q["btts"] = r
        else:
            q["plus"][float(k[4:])] = r
    return q


def choisir_nul(pred: list[dict], coupes, herite: dict | None, seuil: float = C2.SEUIL_OPTION,
                n_min: int = C2.RECALAGE_MIN) -> dict:
    """Le terme du nul est-il retenu ? Chaque saison du rejeu est recalée par les AUTRES saisons du rejeu, avec α seul
    puis avec (α, d) ; retenu si la log loss du 1N2 baisse d'au moins `seuil` ET de plus de 2 erreurs types."""
    saisons = sorted({l["s"] for l in pred})
    d = []
    if len(saisons) >= 2:
        for s in saisons:
            reste = [l for l in pred if l["s"] != s]
            ra = apprendre_recalage(reste, coupes, herite, nul=False, n_min=n_min)
            rn = apprendre_recalage(reste, coupes, herite, nul=True, n_min=n_min)
            for l in pred:
                if l["s"] == s and l["coupe"] in ra:
                    pa = recaler_1n2(l["p"], ra[l["coupe"]]["alpha"])
                    pn = recaler_1n2(l["p"], rn[l["coupe"]]["alpha"], rn[l["coupe"]]["nul"])
                    d.append(-math.log(max(pa[l["r"]], EPS)) + math.log(max(pn[l["r"]], EPS)))
    if len(d) < 2:
        return {"n": len(d), "gain": None, "retenue": False}
    x = np.array(d)
    g, et = float(x.mean()), float(x.std(ddof=1) / math.sqrt(len(x)))
    return {"n": len(d), "gain": round(g, 5), "erreur_type": round(et, 5),
            "retenue": bool(g >= seuil and g > C2.Z_OPTION * et)}


# ---------------------------------------------------------------- nouveaux pronostics

def classe_score(x: int, y: int) -> str:
    k = f"{int(x)}-{int(y)}"
    return k if k in SCORES else AUTRE


def depuis_grille(g: np.ndarray, p1n2: dict | None = None) -> dict:
    """Double chance, écart de buts et score exact tirés d'une grille de scores (somme 1). p1n2 : le 1N2 recalé du
    modèle publié (la double chance est la somme de deux de ses issues)."""
    g = np.asarray(g, dtype=float)
    g = g / g.sum()
    if p1n2 is None:
        p1n2 = {"1": float(np.tril(g, -1).sum()), "N": float(np.trace(g)), "2": float(np.triu(g, 1).sum())}
    s = p1n2["1"] + p1n2["N"] + p1n2["2"]
    k = np.arange(g.shape[0])
    ecart = k[:, None] - k[None, :]
    sc = {c: float(g[int(c[0]), int(c[2])]) for c in SCORES}
    sc[AUTRE] = max(1.0 - sum(sc.values()), 0.0)
    b = lambda v: float(min(max(v, 0.0), 1.0))                                   # noqa: E731
    return {"1N": b((p1n2["1"] + p1n2["N"]) / s), "N2": b((p1n2["N"] + p1n2["2"]) / s),
            "12": b((p1n2["1"] + p1n2["2"]) / s), "ecart_dom2": b(g[ecart >= 2].sum()),
            "ecart_ext2": b(g[ecart <= -2].sum()), "score_exact": sc}


def buts_exterieur(saison: str) -> bool:
    """La règle des buts à l'extérieur s'applique-t-elle cette saison ? (jusqu'en 2020-21)."""
    return C2.annee(saison) <= DERNIERE_SAISON_BUTS_EXTERIEUR


def aller_retour(l: dict) -> bool:
    """Un vrai match retour d'une confrontation aller-retour (pas le match « retour » d'une phase de groupes)."""
    return bool(l.get("retour") and l.get("aller") and dt.date.fromordinal(l["o"]).month in MOIS_ALLER_RETOUR)


def qualification(lam: float, mu: float, rho: float, aller: tuple[int, int], regle_ext: bool) -> float:
    """Probabilité que l'équipe qui reçoit au retour se qualifie. aller = (ses buts à l'aller, ceux de l'adversaire).
    Règle écrite d'avance (docstring du module)."""
    g = MO.grille(lam, mu, rho)
    k = np.arange(g.shape[0])
    x, y = k[:, None], k[None, :]
    a, b = x + aller[0], y + aller[1]                       # scores cumulés (équipe qui reçoit, visiteur)
    passe = (a > b)
    egal = (a == b)
    if regle_ext:                                           # buts à l'extérieur : aller[0] pour celle qui reçoit, y pour le visiteur
        passe = passe | (egal & (aller[0] > y))
        egal = egal & (aller[0] == y)
    pe = float(g[egal].sum())
    q = float(g[passe].sum())
    if pe > 0:
        ge = np.outer(MO.poisson_pmf(k, lam * FACTEUR_PROLONGATION), MO.poisson_pmf(k, mu * FACTEUR_PROLONGATION))
        ge = ge / ge.sum()
        q += pe * (float(np.tril(ge, -1).sum()) + 0.5 * float(np.trace(ge)))
    return float(min(max(q, 0.0), 1.0))


def qui_passe(l: dict, det: dict | None, rejoue: tuple[bool, bool] | None = None):
    """Qui s'est qualifié à l'issue d'un match retour joué : "dom", "ext" ou None (indéterminable → match non jugé).
    Dans l'ordre : ce que dit ESPN (« advance »), le score cumulé (prolongation comprise), les tirs au but, les buts
    à l'extérieur (jusqu'en 2020-21), enfin l'équipe qui rejoue ensuite dans la même coupe la même saison."""
    det = det or {}
    if det.get("qual") in ("dom", "ext"):
        return det["qual"]
    if not l.get("aller") or l["x"] is None or l["y"] is None:
        return None
    a, b = l["x"] + l["aller"][0], l["y"] + l["aller"][1]
    if a != b:
        return "dom" if a > b else "ext"
    tab = det.get("tab")
    if tab and tab[0] != tab[1]:
        return "dom" if tab[0] > tab[1] else "ext"
    if buts_exterieur(l["s"]) and l["aller"][0] != l["y"] and det.get("fin") != "tab":
        return "dom" if l["aller"][0] > l["y"] else "ext"
    if rejoue and rejoue[0] != rejoue[1]:
        return "dom" if rejoue[0] else "ext"
    return None


def rejouent(lignes: list[dict]) -> dict:
    """{indice de ligne: (l'équipe à domicile rejoue ensuite, l'équipe à l'extérieur rejoue ensuite)} dans la même
    coupe et la même saison, pour les matchs retour."""
    jours: dict = {}
    for l in lignes:
        for ident in (l["idd"], l["ide"]):
            jours.setdefault((l["coupe"], l["s"], ident), []).append(l["o"])
    return {i: tuple(any(j > l["o"] for j in jours[(l["coupe"], l["s"], ident)]) for ident in (l["idd"], l["ide"]))
            for i, l in enumerate(lignes) if l.get("retour")}


def apprendre_mi_temps(couples: list[tuple]) -> dict | None:
    """couples = [(λ, μ, buts domicile à la mi-temps, buts extérieur à la mi-temps)] de l'apprentissage → {"kappa",
    "rho", "n"} : κ = buts de première période / buts attendus du match ; ρ par maximum de vraisemblance entre −0,25
    et 0,25 (comme le paquet 954)."""
    if not couples:
        return None
    tot = sum(c[0] + c[1] for c in couples)
    kappa = sum(c[2] + c[3] for c in couples) / max(tot, EPS)
    if not 0.05 < kappa < 0.95:
        return None

    def ll(rho):
        s = 0.0
        for lam, mu, a, b in couples:
            g = MO.grille(max(kappa * lam, 1e-6), max(kappa * mu, 1e-6), rho)
            s -= math.log(max(float(g[min(a, MO.MAX_BUTS), min(b, MO.MAX_BUTS)]), 1e-12))
        return s / len(couples)
    return {"kappa": round(float(kappa), 5), "rho": round(float(MO.section_doree(ll, -0.25, 0.25, tol=1e-3)), 4),
            "n": len(couples)}


def mi_temps(lam: float, mu: float, par: dict) -> dict:
    """{"mt_1n2": {1, N, 2}, "mt_plus0.5", "mt_plus1.5"}."""
    m = NF.mi_temps(lam, mu, par["kappa"], par.get("rho", 0.0))
    return {"mt_1n2": {k: m[k] for k in "1N2"}, "mt_plus0.5": m["plus"][0.5], "mt_plus1.5": m["plus"][1.5]}


# ---------------------------------------------------------------- mesure d'un pronostic (deux, trois ou k issues)

def _ece_simulees_k(p: np.ndarray, tirages: int, graine: int, bins: int = CA.TRANCHES) -> np.ndarray:
    """calibration_foot.ece_simulees pour un nombre quelconque d'issues (score exact)."""
    rng = np.random.default_rng(graine)
    n, k = p.shape
    cum = np.cumsum(p / p.sum(axis=1, keepdims=True), axis=1)[:, :-1]
    tr = np.minimum((p * bins).astype(int), bins - 1)
    sp = np.bincount(tr.ravel(), weights=p.ravel(), minlength=bins)
    lig = np.arange(n)
    out = np.empty(tirages)
    for b in range(tirages):
        tire = (rng.random(n)[:, None] >= cum).sum(axis=1)
        so = np.bincount(tr[lig, tire], minlength=bins)
        out[b] = np.abs(sp - so).sum() / (n * k)
    return out


def tester(p: np.ndarray, o: np.ndarray, tirages: int = CA.B_TIRAGES, graine: int = CA.GRAINE) -> dict:
    """Le test de calibration du 968 (ECE compatible + pente), pour 2, 3 ou k issues."""
    p = np.asarray(p, dtype=float)
    if p.ndim == 1 or p.shape[1] == 3:
        return CA.tester(p, o, tirages=tirages, graine=graine)
    obs = CA.ece(p, o)
    sim = _ece_simulees_k(p, tirages, graine)
    q = float(np.quantile(sim, CA.QUANTILE))
    b = CA.pente(p, o)
    return {"ece": obs, "seuil_q95": q, "p_valeur": float(np.mean(sim >= obs)), "ece_ok": bool(obs <= q),
            "pente": b["pente"], "pente_ic95": b["ic95"], "pente_ok": b["ok"], "ok": bool(obs <= q and b["ok"])}


def log_pertes(p: np.ndarray, o: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    if p.ndim == 1:
        q = np.clip(p, EPS, 1 - EPS)
        return -np.log(np.where(np.asarray(o, dtype=bool), q, 1 - q))
    return -np.log(np.clip(p[np.arange(len(p)), np.asarray(o, dtype=int)], EPS, 1.0))


def mesurer(p, o, nv, saisons: list, moities, tirages: int = CA.B_TIRAGES) -> dict:
    """Un pronostic contre sa référence naïve : gain de log loss (ensemble, moitiés), calibration, verdict. p, nv :
    (n,) pour deux issues avec o booléen, (n, k) pour k issues avec o = indice de l'issue réalisée."""
    p, nv, o = np.asarray(p, dtype=float), np.asarray(nv, dtype=float), np.asarray(o)
    n = len(p)
    if n == 0:
        return {"n": 0, "publiable": False}
    d = log_pertes(nv, o) - log_pertes(p, o)
    mi = [np.array([i for i, s in enumerate(saisons) if s in set(m)], dtype=int) for m in moities]
    r = {"n": n, "gain": round(float(d.mean()), 5),
         "gain_moities": [round(float(d[i].mean()), 5) if len(i) else None for i in mi],
         "n_moities": [int(len(i)) for i in mi], "ll_modele": round(float(log_pertes(p, o).mean()), 5),
         "ll_naif": round(float(log_pertes(nv, o).mean()), 5)}
    cal = CA.arrondi(tester(p, o, tirages=tirages))
    r.update({"ece_modele": cal["ece"], "seuil_q95": cal["seuil_q95"], "p_valeur": cal["p_valeur"], "ece_ok": cal["ece_ok"],
              "pente": cal["pente"], "pente_ic95": cal["pente_ic95"], "pente_ok": cal["pente_ok"],
              "calibration_ok": cal["ok"]})
    r["publiable"] = bool(r["gain"] > 0 and all(g is not None and g > 0 for g in r["gain_moities"])
                          and r["calibration_ok"])
    return r


# ---------------------------------------------------------------- le fantôme (suivi en direct du candidat)

def perte(k: str, p, x: int, y: int) -> float:
    """Log loss d'un des trois pronostics du fantôme pour le score (x, y)."""
    if k == "1n2":
        return -math.log(max(p["1" if x > y else ("N" if x == y else "2")], EPS))
    o = (x > 0 and y > 0) if k == "btts" else (x + y > float(k[4:]))
    q = min(max(float(p), EPS), 1 - EPS)
    return -math.log(q if o else 1 - q)


def _verdict(d: list[float], n: int = FANTOME_N, z: float = FANTOME_Z) -> dict:
    x = np.array(d[:n], dtype=float)
    g, et = float(x.mean()), float(x.std(ddof=1) / math.sqrt(len(x)))
    return {"n": int(len(x)), "gain": round(g, 5), "erreur_type": round(et, 5), "mieux": bool(g > z * et)}


def juger_fantome(suivi: dict, etat: dict | None, candidat: str, jour: str, coupes, publies: dict,
                  n: int = FANTOME_N, z: float = FANTOME_Z) -> dict:
    """La règle du fantôme, appliquée au suivi (fixée d'avance, docstring du module).

    suivi : {id: {"div", "debut", "score", "nv", "fant": {"id": candidat, "pub": {1n2, plus2.5, btts},
    "cand": {…}}}}. publies = {coupe: pronostics publiés par l'étude}. etat (privé, relu à chaque passage) =
    {"candidat", "jugements": {pronostic: verdict}, "bascules": {pronostic: verdict}, "promotions":
    {"coupe:pronostic": verdict}, "essais": {…}, "journal": [{"date", "fr", "en"}]}.
      BASCULE — par pronostic (1N2, plus de 2,5 buts, les deux marquent), coupes confondues : sur les `n` premiers
      matchs jugés portant les % des deux modèles, jugé UNE fois ; si la log loss du candidat est meilleure de plus
      de `z` erreurs types, le candidat remplace le modèle publié pour ce pronostic ; sinon on garde.
      PROMOTION — par coupe, pour un pronostic que l'étude n'a PAS publié dans cette coupe : sur les `n` premiers
      matchs jugés de la coupe, jugé UNE fois ; si le candidat bat la référence naïve du moment de plus de `z`
      erreurs types, le pronostic est publié « en rodage » dans cette coupe avec les % du candidat (la règle de
      retrait s'applique ensuite comme aux autres).
    Un changement de candidat remet le fantôme à zéro (le journal est gardé)."""
    etat = etat if isinstance(etat, dict) else {}
    if etat.get("candidat") != candidat:
        etat = {"candidat": candidat, "depuis": jour, "jugements": {}, "bascules": {}, "promotions": {}, "essais": {},
                "journal": list(etat.get("journal", []))}
    for cle in ("jugements", "bascules", "promotions", "essais", "journal"):
        etat.setdefault(cle, [] if cle == "journal" else {})
    L = sorted((v for k, v in suivi.items() if not k.startswith("_") and isinstance(v, dict) and "score" in v
                and v.get("div") in coupes and isinstance(v.get("fant"), dict) and v["fant"].get("id") == candidat),
               key=lambda v: (v["debut"], v.get("dom", "")))
    etat["suivis"] = len(L)
    noms_fr = {"1n2": "victoire / nul", "plus2.5": "plus de 2,5 buts", "btts": "les deux équipes marquent"}
    noms_en = {"1n2": "win / draw", "plus2.5": "over 2.5 goals", "btts": "both teams to score"}
    for k in PRONOS_FANTOME:
        if k in etat["jugements"]:
            continue
        d = [perte(k, v["fant"]["pub"][k], *v["score"]) - perte(k, v["fant"]["cand"][k], *v["score"]) for v in L
             if k in v["fant"].get("pub", {}) and k in v["fant"].get("cand", {})]
        if len(d) < n:
            continue
        r = {**_verdict(d, n, z), "date": jour}
        etat["jugements"][k] = r
        if r["mieux"]:
            etat["bascules"][k] = r
            etat["journal"].append({"date": jour, "fr": f"Coupes d'Europe, {noms_fr[k]} : après {r['n']} matchs suivis en "
                                    "parallèle, le nouveau modèle fait mieux que l'ancien ; il le remplace.",
                                    "en": f"European cups, {noms_en[k]}: after {r['n']} matches tracked side by side, the "
                                    "new model does better than the old one; it replaces it."})
        else:
            etat["journal"].append({"date": jour, "fr": f"Coupes d'Europe, {noms_fr[k]} : après {r['n']} matchs suivis en "
                                    "parallèle, le nouveau modèle ne fait pas nettement mieux ; l'ancien est gardé.",
                                    "en": f"European cups, {noms_en[k]}: after {r['n']} matches tracked side by side, the "
                                    "new model is not clearly better; the old one stays."})
    for c in coupes:
        for k in PRONOS_FANTOME:
            cle = f"{c}:{k}"
            if k in (publies or {}).get(c, []) or cle in etat["essais"]:
                continue
            d = []
            for v in L:
                if v["div"] != c or k not in v["fant"].get("cand", {}):
                    continue
                nv = {r: v["nv"][r] for r in "1N2"} if k == "1n2" and all(r in v.get("nv", {}) for r in "1N2") \
                    else (v.get("nv", {}).get(k) if k != "1n2" else None)
                if nv is not None:
                    d.append(perte(k, nv, *v["score"]) - perte(k, v["fant"]["cand"][k], *v["score"]))
            if len(d) < n:
                continue
            r = {**_verdict(d, n, z), "date": jour}
            etat["essais"][cle] = r
            if r["mieux"]:
                etat["promotions"][cle] = r
                etat["journal"].append({"date": jour, "coupe": c, "fr": f"{noms_fr[k].capitalize()} : après {r['n']} matchs "
                                        "suivis sans être montré, ce pronostic bat la référence naïve dans cette coupe ; il "
                                        "est publié en rodage.",
                                        "en": f"{noms_en[k].capitalize()}: after {r['n']} matches tracked without being shown, "
                                        "this prediction beats the naive baseline in this cup; it is now published, still "
                                        "learning."})
    return etat


def bascules(etat: dict | None, candidat: str | None) -> set:
    """Les pronostics pour lesquels le candidat a remplacé le modèle publié."""
    if not etat or not candidat or etat.get("candidat") != candidat:
        return set()
    return set(etat.get("bascules", {}))


def promotions(etat: dict | None, candidat: str | None) -> dict:
    """{coupe: [pronostics publiés en direct par la règle de promotion]}."""
    out: dict = {}
    if etat and candidat and etat.get("candidat") == candidat:
        for cle in etat.get("promotions", {}):
            c, k = cle.split(":", 1)
            out.setdefault(c, []).append(k)
    return out
