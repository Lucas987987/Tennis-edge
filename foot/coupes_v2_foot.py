#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/coupes_v2_foot.py — paquet 983 : les briques du modèle des Coupes d'Europe, version 2 (fonctions pures,
partagées par l'étude foot/etude_coupes_v2_foot.py et par la production foot/previsions_foot.py : le même chemin de
calcul des deux côtés). Le module ne lit ni n'écrit aucun fichier ; numpy seul. Les briques du paquet 966
(foot/coupes_foot.py) ne changent pas : reconnaissance des noms et forces centrées d'un championnat viennent de là.

CE QUI CHANGE PAR RAPPORT AU 966
  1. Toutes les équipes sont prévues. Une équipe dont le championnat n'est pas connu prend le niveau « championnat
     inconnu » (code INC : un couple attaque / défense appris comme les autres décalages de niveau), plus sa FORME DE
     COUPE : ses matchs de coupe joués avant le lundi du match, depuis le début de l'avant-dernière saison (les deux
     saisons précédentes et la saison en cours), comparés à ce que le modèle attendait d'une équipe « inconnue »
     moyenne, avec un fort rétrécissement (K = 6 buts fictifs conformes à l'attendu) :
         forme d'attaque = ln((buts marqués + K) / (buts attendus + K))
         forme de défense = −ln((buts encaissés + K) / (buts encaissés attendus + K))
     Sans match de coupe récent, la forme vaut 0 : l'équipe est une équipe moyenne des championnats inconnus.
     Une équipe reconnue dont le championnat n'a pas encore assez d'historique prend la moyenne de son championnat.
  2. Options du modèle (chacune retenue ou non par l'étude, sur l'apprentissage seulement) :
       etirement     un coefficient β sur l'écart de force des équipes (1 + β multiplie les forces de championnat) ;
       phase         un avantage du terrain propre à la phase finale (matchs du 1er février au 30 juin), par coupe ;
       retour        deux coefficients communs aux coupes pour un match retour (niveau de buts, avantage du terrain) ;
       recence       les saisons récentes pèsent plus dans l'apprentissage des niveaux (0,85 par saison d'ancienneté) ;
       forme_connus  la forme de coupe est aussi ajoutée aux équipes des championnats connus.
  3. Recalage par coupe, appris sur le rejeu glissant de l'apprentissage puis gelé : exposant α sur le 1N2
     (p_k ∝ p_k^α), logistique (a, b) sur « plus de 2,5 buts » et « les deux marquent » (comme le paquet 946).

MODÈLE D'UN MATCH
    log λ (domicile)  = c + h + [phase finale]·h_ko + [retour]·(c_r + h_r) + (1 + β)(att[dom] − def[ext]) + A[dom] − D[ext]
    log μ (extérieur) = c     +                       [retour]·c_r         + (1 + β)(att[ext] − def[dom]) + A[ext] − D[dom]
  att / def : force centrée dans le championnat (+ forme de coupe) ; A, D : niveau du championnat (référence = 0,
  pénalité L2 vers 0, « INC » compris) ; c, h, h_ko par coupe ; ρ estimé sur l'apprentissage.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupes_foot as CF  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402

INCONNU = "INC"
K_FORME = 6.0
RECENCE = 0.85
RETOUR_JOURS = 40
OPTIONS = ("etirement", "phase", "retour", "recence", "forme_connus")
SEUIL_OPTION = 0.001
Z_OPTION = 2.0
RECALAGE_MIN = 200
RECALES = ("1n2", "plus2.5", "btts")
EPS = 1e-9


def phase_finale(o: int) -> bool:
    """Un match joué du 1er février au 30 juin (seizièmes, huitièmes… finale)."""
    return 2 <= dt.date.fromordinal(o).month <= 6


def annee(s: str) -> int:
    """« 2526 » → 2025 (l'année de départ de la saison)."""
    a = int(s[:2])
    return 2000 + a if a < 90 else 1900 + a


# ---------------------------------------------------------------- lignes de base (reconnaissance + forces)

def preparer(matchs: list[dict], championnats: dict, reglages: dict, noms: dict, divs_avant=None,
             journal=lambda t: None) -> list[dict]:
    """Une ligne par match de coupe, TOUS gardés (un nom non reconnu devient une équipe « INC »).

    matchs = [{"coupe", "o" (jour ordinal), "L" (lundi), "s" (saison), "dom", "ext" (noms ESPN), "x", "y" (buts, None
    pour un match à venir)}]. championnats = {code: modele_foot.Championnat} ; reglages = {code: {xi, pen, delta, w}}.
    Chaque ligne : {"coupe", "s", "L", "o", "x", "y", "dom0" / "ext0": (championnat ou INC, attaque centrée, défense
    centrée), "idd" / "ide": l'identité de l'équipe (championnat, nom), "ko", "retour", "connus" (0, 1 ou 2 équipes
    d'un championnat connu), "avant" (le match était jugeable par le 966 : deux équipes reconnues, avec leur force,
    dans les championnats `divs_avant`)}. L'ordre des matchs est gardé."""
    cache: dict = {}
    par_saison: dict = {}

    def qui(nom, s):
        if (nom, s) not in cache:
            if s not in par_saison:
                par_saison[s] = {d: CF.equipes_de(ch, s) for d, ch in championnats.items() if len(ch.j)}
            cache[(nom, s)] = CF.reconnaitre(nom, noms, par_saison[s])
        return cache[(nom, s)]

    besoins: dict = {}
    reco = []
    for m in matchs:
        rd, re_ = qui(m["dom"], m["s"]), qui(m["ext"], m["s"])
        reco.append((rd, re_))
        for r in (rd, re_):
            if r:
                besoins.setdefault(r[0], set()).add((m["L"], m["s"]))
    forces: dict = {}
    for d in sorted(besoins):
        init, k = None, 0
        for L, s in sorted(besoins[d]):
            f, par = CF.forces_centrees(championnats[d], L, reglages[d], s, init=init)
            if par is not None:
                init, forces[(d, L, s)] = par, f
                k += 1
        journal(f"  {d} : {k} ajustements")
    avant = set(divs_avant) if divs_avant is not None else set(championnats)
    # match retour : la même affiche inversée, même coupe, jouée au plus RETOUR_JOURS jours plus tôt
    allers: dict = {}
    for m in matchs:
        allers.setdefault((m["coupe"], m["dom"], m["ext"]), []).append(m["o"])
    lignes = []
    for m, (rd, re_) in zip(matchs, reco):
        cote, n_connus, juge_avant = [], 0, True
        for r, nom in ((rd, m["dom"]), (re_, m["ext"])):
            if not r:
                cote.append(((INCONNU, 0.0, 0.0), (INCONNU, nom)))
                juge_avant = False
                continue
            n_connus += 1
            f = forces.get((r[0], m["L"], m["s"]))
            if f and r[1] in f:
                cote.append(((r[0],) + tuple(f[r[1]]), r))
                juge_avant = juge_avant and r[0] in avant
            else:                                          # championnat connu, historique trop court : sa moyenne
                cote.append(((r[0], 0.0, 0.0), r))
                juge_avant = False
        retour = any(0 < m["o"] - o <= RETOUR_JOURS for o in allers.get((m["coupe"], m["ext"], m["dom"]), ()))
        lignes.append({"coupe": m["coupe"], "s": m["s"], "L": m["L"], "o": m["o"], "x": m["x"], "y": m["y"],
                       "dom0": cote[0][0], "ext0": cote[1][0], "dom": cote[0][0], "ext": cote[1][0],
                       "idd": cote[0][1], "ide": cote[1][1], "ko": phase_finale(m["o"]), "retour": bool(retour),
                       "connus": n_connus, "avant": bool(juge_avant)})
    return lignes


# ---------------------------------------------------------------- apprentissage des niveaux

def apprendre(lignes: list, divs, reference: str, pen: float, options: dict | None = None) -> dict:
    """Niveaux par championnat (« INC » compris), c / h (/ h_ko) par coupe, coefficients des options, ρ.

    Maximum de vraisemblance de Poisson (convexe : Newton avec recherche linéaire), pénalité L2 `pen` vers 0 sur les
    niveaux, championnat `reference` fixé à 0. Seules les lignes avec un score comptent."""
    opt = {o: bool((options or {}).get(o)) for o in OPTIONS}
    lignes = [l for l in lignes if l["x"] is not None and l["y"] is not None]
    n = len(lignes)
    if n == 0:
        raise ValueError("aucun match d'apprentissage")
    libres = sorted(d for d in (set(divs) | {INCONNU}) if d != reference)
    coupes = sorted({l["coupe"] for l in lignes})
    nl, nc = len(libres), len(coupes)
    il = {d: k for k, d in enumerate(libres)}
    ic = {c: k for k, c in enumerate(coupes)}
    j_ko = 2 * nl + 2 * nc
    j_ret = j_ko + (nc if opt["phase"] else 0)
    j_beta = j_ret + (2 if opt["retour"] else 0)
    p = j_beta + (1 if opt["etirement"] else 0)
    X = np.zeros((2 * n, p))
    off = np.zeros(2 * n)
    y = np.zeros(2 * n)
    w = np.ones(2 * n)
    dernier = max(annee(l["s"]) for l in lignes)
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
        if opt["recence"]:
            w[2 * k] = w[2 * k + 1] = RECENCE ** (dernier - annee(l["s"]))
    masque = np.zeros(p)
    masque[:2 * nl] = 1.0

    def valeur(t):
        e = off + X @ t
        return float(np.sum(w * (np.exp(e) - y * e)) + pen * np.sum(masque * t * t))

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
    mu = np.exp(off + X @ t)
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
            "decalages": dict(sorted(dec.items())),
            "coupes": {c: {"c": round(float(t[2 * nl + 2 * k]), 5), "h": round(float(t[2 * nl + 2 * k + 1]), 5),
                           "h_ko": round(float(t[j_ko + k]), 5) if opt["phase"] else 0.0,
                           "n": sum(1 for l in lignes if l["coupe"] == c)} for c, k in ic.items()}}


def heriter(params: dict, herite: dict | None) -> dict:
    """Une coupe sans apprentissage prend c, h et h_ko d'une autre (Conference League ← Ligue Europa)."""
    for c, source in (herite or {}).items():
        if c not in params["coupes"] and source in params["coupes"]:
            k = params["coupes"][source]
            params["coupes"][c] = {"c": k["c"], "h": k["h"], "h_ko": k.get("h_ko", 0.0), "n": 0, "herite_de": source}
    return params


# ---------------------------------------------------------------- prédiction

def attendus(params: dict, l: dict, base: bool = False) -> tuple[float, float]:
    """Buts attendus (domicile, extérieur) d'une ligne ; base = True : sans la forme de coupe (dom0 / ext0)."""
    (ld, ad, dd), (le, ae, de) = (l["dom0"], l["ext0"]) if base else (l["dom"], l["ext"])
    k = params["coupes"][l["coupe"]]
    nul = {"att": 0.0, "def": 0.0}
    Ad, Ae = params["decalages"].get(ld, nul), params["decalages"].get(le, nul)
    b = 1.0 + params.get("beta", 0.0)
    r = params.get("retour") or {"c": 0.0, "h": 0.0}
    ret = 1.0 if l.get("retour") else 0.0
    ko = 1.0 if l.get("ko") else 0.0
    lam = math.exp(k["c"] + k["h"] + ko * k.get("h_ko", 0.0) + ret * (r["c"] + r["h"]) + b * (ad - de)
                   + Ad["att"] - Ae["def"])
    mu = math.exp(k["c"] + ret * r["c"] + b * (ae - dd) + Ae["att"] - Ad["def"])
    return lam, mu


def predire(params: dict, l: dict) -> dict:
    """Les probabilités brutes (avant recalage) d'une ligne : 1, N, 2, plus de x buts, les deux marquent, scores."""
    lam, mu = attendus(params, l)
    return MO.marches(MO.grille(lam, mu, params["rho"]))


# ---------------------------------------------------------------- forme de coupe

def forme(hist: list, k: float = K_FORME) -> tuple[float, float]:
    """hist = [(buts marqués, buts encaissés, attendus marqués, attendus encaissés)] → (forme d'attaque, de défense)."""
    gf = sum(h[0] for h in hist)
    ga = sum(h[1] for h in hist)
    ef = sum(h[2] for h in hist)
    ea = sum(h[3] for h in hist)
    return math.log((gf + k) / (ef + k)), -math.log((ga + k) / (ea + k))


def formes(lignes: list[dict], p0: dict, options: dict | None = None, k: float = K_FORME) -> list[dict]:
    """Les lignes avec la forme de coupe ajoutée aux équipes « INC » (et aux autres si l'option forme_connus est
    retenue). p0 = paramètres appris SANS forme : ils donnent l'attendu des matchs passés. Seuls comptent les matchs
    de l'équipe (même identité) joués avant le lundi de la ligne, depuis le 1er juillet de l'avant-dernière saison."""
    tous = bool((options or {}).get("forme_connus"))
    ordre = sorted(range(len(lignes)), key=lambda i: (lignes[i]["o"], i))
    hist: dict = {}
    out: list = [None] * len(lignes)
    for i in ordre:
        l = lignes[i]
        a = annee(l["s"])
        cotes = []
        for cle, ident in (("dom0", l["idd"]), ("ext0", l["ide"])):
            d, at, de = l[cle]
            if d == INCONNU or tous:
                h = [e[2:] for e in hist.get(ident, ()) if e[0] < l["L"] and e[1] >= a - 2]
                if h:
                    fa, fd = forme(h, k)
                    at, de = at + fa, de + fd
            cotes.append((d, at, de))
        out[i] = {**l, "dom": cotes[0], "ext": cotes[1]}
        if l["x"] is not None and l["y"] is not None and l["coupe"] in p0["coupes"]:
            lam, mu = attendus(p0, l, base=True)
            hist.setdefault(l["idd"], []).append((l["o"], a, l["x"], l["y"], lam, mu))
            hist.setdefault(l["ide"], []).append((l["o"], a, l["y"], l["x"], mu, lam))
    return out


def modele(lignes_app: list[dict], lignes: list[dict], divs, reference: str, pen: float, options: dict,
           herite: dict | None) -> tuple[dict, dict, list[dict]]:
    """Deux passes, fixées d'avance : (1) p0 appris sans forme sur `lignes_app` ; (2) formes de toutes les `lignes`
    d'après p0 ; (3) p1 appris sur les lignes d'apprentissage avec leurs formes. Renvoie (p0, p1, lignes avec formes)."""
    saisons = {l["s"] for l in lignes_app}
    p0 = heriter(apprendre(lignes_app, divs, reference, pen, options), herite)
    avec = formes(lignes, p0, options)
    p1 = heriter(apprendre([l for l in avec if l["s"] in saisons], divs, reference, pen, options), herite)
    return p0, p1, avec


def issue(l: dict, p: dict) -> dict:
    """Une ligne prédite au format des études (etude_modele_foot.pertes, calibration_foot.tester_lignes)."""
    x, y = l["x"], l["y"]
    return {"s": l["s"], "coupe": l["coupe"], "L": l["L"], "p": p, "r": "1" if x > y else ("N" if x == y else "2"),
            "tot": x + y, "btts": bool(x > 0 and y > 0), "connus": l["connus"], "avant": l["avant"]}


def rejouer(lignes: list[dict], divs, reference: str, pen: float, options: dict, apprentissage: list, plis: list,
            herite: dict | None) -> list[dict]:
    """Rejeu glissant de l'apprentissage : chaque saison de `plis` est prédite par un modèle appris sur les saisons
    d'apprentissage qui la précèdent (aucune autre saison n'est lue)."""
    out = []
    for f in plis:
        avant = {s for s in apprentissage if annee(s) < annee(f)}
        app = [l for l in lignes if l["s"] in avant]
        if not app:
            continue
        vues = [l for l in lignes if l["s"] in avant or l["s"] == f]
        _p0, p1, avec = modele(app, vues, divs, reference, pen, options, herite)
        for l in avec:
            if l["s"] == f and l["x"] is not None and l["coupe"] in p1["coupes"]:
                out.append(issue(l, predire(p1, l)))
    return out


def notes(pred: list[dict]) -> np.ndarray:
    """Par match : la somme des trois log loss (1N2, plus de 2,5 buts, les deux marquent). Plus bas = mieux."""
    out = np.zeros(len(pred))
    for i, l in enumerate(pred):
        t = -math.log(max(l["p"][l["r"]], EPS))
        for q, o in ((l["p"]["plus"][2.5], l["tot"] > 2.5), (l["p"]["btts"], l["btts"])):
            q = min(max(q, EPS), 1 - EPS)
            t -= math.log(q if o else 1 - q)
        out[i] = t
    return out


def note(pred: list[dict]) -> float:
    return float(notes(pred).mean()) if pred else float("inf")


def choisir_options(lignes: list[dict], divs, reference: str, pen: float, apprentissage: list, plis: list,
                    herite: dict | None, seuil: float = SEUIL_OPTION, journal=lambda t: None):
    """Choix glouton des options, dans l'ordre fixe OPTIONS, sur le rejeu glissant de l'apprentissage : une option est
    retenue si elle fait baisser la note moyenne d'au moins `seuil` ET de plus de 2 erreurs types (écart mesuré match
    par match, mêmes matchs). Renvoie (options, détail, rejeu final)."""
    retenues = {o: False for o in OPTIONS}
    pred = rejouer(lignes, divs, reference, pen, retenues, apprentissage, plis, herite)
    base = notes(pred)
    detail = {"n": len(pred), "depart": round(float(base.mean()), 5) if len(base) else None, "seuil": seuil,
              "erreurs_types": Z_OPTION, "options": {}}
    journal(f"  rejeu glissant de l'apprentissage : {len(pred)} matchs, note de départ {detail['depart']}")
    for o in OPTIONS:
        if len(base) < 2:
            detail["options"][o] = {"gain": None, "retenue": False}
            continue
        essai = {**retenues, o: True}
        pe = rejouer(lignes, divs, reference, pen, essai, apprentissage, plis, herite)
        d = base - notes(pe)
        g, et = float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))
        ok = bool(g >= seuil and g > Z_OPTION * et)
        detail["options"][o] = {"gain": round(g, 5), "erreur_type": round(et, 5), "retenue": ok}
        journal(f"  option {o:13} gain {g:+.5f} (erreur type {et:.5f}) → {'retenue' if ok else 'écartée'}")
        if ok:
            retenues, pred, base = essai, pe, base - d
    detail["arrivee"] = round(float(base.mean()), 5) if len(base) else None
    return retenues, detail, pred


# ---------------------------------------------------------------- recalage par coupe

NEUTRE = {"alpha": 1.0, "binaires": {"plus2.5": [0.0, 1.0], "btts": [0.0, 1.0]}, "n": 0}


def apprendre_recalage(pred: list[dict], coupes, herite: dict | None, n_min: int = RECALAGE_MIN) -> dict:
    """{coupe: {"alpha", "binaires": {"plus2.5": [a, b], "btts": [a, b]}, "n"}} appris sur les lignes du rejeu
    glissant de l'apprentissage. Moins de `n_min` lignes : la coupe hérite (herite), sinon reste neutre."""
    out = {}
    for c in coupes:
        L = [l for l in pred if l["coupe"] == c]
        if len(L) < n_min:
            continue
        rc = RC.apprendre(L)
        out[c] = {"alpha": round(float(rc["alpha"]), 4),
                  "binaires": {k: [round(float(v), 4) for v in rc["binaires"][k]] for k in ("plus2.5", "btts")},
                  "n": len(L)}
    for c in coupes:
        if c not in out:
            source = (herite or {}).get(c)
            if source in out:
                out[c] = {**out[source], "n": 0, "herite_de": source}
            else:
                out[c] = {"alpha": 1.0, "binaires": {k: list(v) for k, v in NEUTRE["binaires"].items()}, "n": 0}
    return out


def recaler(p: dict, rc: dict | None) -> dict:
    """Les probabilités recalées d'un match (1N2, plus de 2,5 buts, les deux marquent) ; le reste est inchangé."""
    if not rc:
        return p
    return RC.recaler({"p": p}, rc, set(RECALES))["p"]
