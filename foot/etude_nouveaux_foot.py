#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_nouveaux_foot.py — paquet 954 : de nouveaux pronostics foot sont-ils publiables, championnat par
championnat ? (double chance, une équipe marque / n'encaisse pas, plus/moins 0,5 but, mi-temps, corners, cartons)

RÈGLE (écrite le 13/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite)

Données : celles de l'étude 945 (7 championnats, saisons 2010-11 → 2025-26 ; scores, scores à la mi-temps, corners
et cartons jaunes par équipe). Rejeu « comme en production » : chaque lundi, tout est réajusté sur les matchs joués
avant ce lundi, puis les matchs de la semaine sont prédits. Jamais un résultat futur.

1. Apprentissage : prédictions des saisons 2011-12 → 2021-22 (2010-11 sert d'amorce). Tout paramètre de cette
   étude est appris sur ce bloc seul, par championnat, puis gelé.
2. Jugement UNIQUE : saisons 2022-23 → 2025-26, en deux moitiés (2022-24 et 2024-26).
3. Référence naïve : fréquence du même événement dans le championnat sur les 3 ans précédant chaque lundi.
4. Un pronostic est PUBLIABLE dans un championnat s'il bat le naïf : gain de log loss ≥ 0,001 sur ≥ 1 000 matchs
   jugés, gain > 0 dans chaque moitié, et ECE du modèle ≤ ECE du naïf + 0,01 (10 tranches ; pour un pronostic à
   trois issues, les trois % de chaque match sont mis en commun). Chaque championnat est jugé indépendamment.
5. Famille 1 — tirée de la grille de scores du modèle de production (réglages gelés de l'étude 945, modèle B ou C
   retenu ; aucun nouveau modèle, aucun nouveau paramètre) : double chance 1N, N2, 12 ; le domicile marque ;
   l'extérieur marque ; le domicile n'encaisse pas ; l'extérieur n'encaisse pas ; plus/moins 0,5 but.
   La double chance est la somme des deux issues du 1N2 final de production : 1N2 recalé (exposant α de
   l'étude 946) là où ce recalage a été retenu, 1N2 brut ailleurs. Les autres pronostics de la famille sont lus
   dans la grille brute (aucun recalage de l'étude 946 ne les concerne).
6. Famille 2 — mi-temps : buts attendus à la mi-temps = κ × buts attendus du match (λ, μ du modèle de
   production), même grille Dixon-Coles avec un ρ propre à la mi-temps. κ = buts de première période / buts
   attendus du match, sommés sur l'apprentissage ; ρ par maximum de vraisemblance sur l'apprentissage, entre
   −0,25 et 0,25 (ρ = 0 : Poisson indépendant). Pronostics : résultat à la mi-temps (trois issues), plus de 0,5
   but et plus de 1,5 but en première période. Aucun recalage.
7. Famille 3 — corners : forces par équipe (corners obtenus / corners concédés) + niveau du championnat +
   avantage du terrain, ajustées comme le modèle de buts (poids exp(−ξ · âge), fenêtre de 1 100 jours,
   pénalité L2 vers 0, pas de traitement particulier des promus). (ξ, pénalité) choisis parmi
   {0,0005 ; 0,0015 ; 0,003} × {5 ; 20 ; 80} sur l'apprentissage ; critère : log-vraisemblance de Poisson des
   deux comptages. Total du match : Poisson(λ + μ) ; une binomiale négative (taille r, maximum de vraisemblance
   sur l'apprentissage) la remplace seulement si elle y gagne ≥ 0,001 de log loss par match sur le total exact.
   Partage du total entre les deux équipes : binomiale de part λ / (λ + μ) ; une bêta-binomiale (concentration s,
   maximum de vraisemblance sur l'apprentissage) la remplace seulement si elle y gagne ≥ 0,001 par match.
   Pronostics : plus de 8,5 / 9,5 / 10,5 corners dans le match ; qui obtient le plus de corners (domicile,
   égalité, extérieur — trois issues).
8. Famille 4 — cartons jaunes : même modèle (forces « cartons reçus » et « cartons provoqués » par équipe, niveau
   du championnat, effet du terrain), même grille de réglages, même choix Poisson / binomiale négative pour le
   total. Pronostics : plus de 3,5 / 4,5 / 5,5 cartons jaunes dans le match.
9. Un match sans score à la mi-temps, sans corners ou sans cartons renseignés est exclu de l'ajustement, du naïf
   et du jugement des pronostics concernés ; le nombre de matchs exclus est écrit dans le résultat. Un match n'est
   jugé que si le modèle et le naïf disposent d'au moins 60 matchs renseignés avant le lundi.
10. En production : paramètres gelés lus dans le résultat de cette étude, réajustement des forces à chaque passage,
    seuls les pronostics publiables d'un championnat sont affichés ; règle de retrait habituelle ensuite.

Sortie : foot/etude_nouveaux_foot.json (aucun nom d'équipe).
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
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import nouveaux_foot as NF  # noqa: E402

APPRENTISSAGE = ["1112", "1213", "1314", "1415", "1516", "1617", "1718", "1819", "1920", "2021", "2122"]
JUGEMENT = ["2223", "2324", "2425", "2526"]
MOITIES = (["2223", "2324"], ["2425", "2526"])
GRILLE_XI = (0.0005, 0.0015, 0.003)
GRILLE_PEN = (5.0, 20.0, 80.0)
SEUIL_LOI = 0.001
FAMILLE_1 = ("1N", "N2", "12", "dom_marque", "ext_marque", "dom_sans_encaisser", "ext_sans_encaisser", "plus0.5")
FAMILLE_2 = ("mt_1n2", "mt_plus0.5", "mt_plus1.5")
FAMILLE_3 = tuple(f"corners_plus{s}" for s in NF.SEUILS_CORNERS) + ("corners_le_plus",)
FAMILLE_4 = tuple(f"jaunes_plus{s}" for s in NF.SEUILS_CARTONS)
PRONOSTICS = FAMILLE_1 + FAMILLE_2 + FAMILLE_3 + FAMILLE_4
EPS = 1e-12


def lundi(o: int) -> int:
    return o - dt.date.fromordinal(o).weekday()


def mi_temps_alignee(doc: dict, ch: MO.Championnat):
    """Scores à la mi-temps dans l'ordre exact des tableaux de modele_foot.Championnat."""
    lignes = []
    for s, ms in sorted(doc["saisons"].items()):
        for m in ms:
            lignes.append((MO.jour(m[0]), m[2], m[6], m[7]))
    lignes.sort(key=lambda x: x[0])
    assert [ch.idx[l[1]] for l in lignes] == ch.dom.tolist()
    ok = np.array([l[2] is not None and l[3] is not None for l in lignes])
    md = np.array([l[2] if l[2] is not None else 0 for l in lignes], dtype=float)
    me = np.array([l[3] if l[3] is not None else 0 for l in lignes], dtype=float)
    return md, me, ok


def groupes_lundi(j, saison, saisons) -> dict:
    garde = set(saisons)
    groupes: dict[int, list[int]] = {}
    for k in range(len(j)):
        if saison[k] in garde:
            groupes.setdefault(lundi(int(j[k])), []).append(k)
    return groupes


def rejouer_buts(ch: MO.Championnat, mt, saisons, xi, pen, delta, w) -> dict:
    """Rejeu hebdomadaire du modèle de production (identique à etude_modele_foot.rejouer) : λ, μ, ρ et naïfs."""
    md, me, mok = mt
    groupes = groupes_lundi(ch.j, ch.saison, saisons)
    K, L, M, R = [], [], [], []
    nv: dict[str, list] = {}
    init = None
    for coupure in sorted(groupes):
        ks = groupes[coupure]
        s = ch.saison[ks[0]]
        noms = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        par = MO.ajuster(ch, coupure, xi, pen, delta, w, ch.promus(s), init=init, a_predire=noms)
        if par is None:
            continue
        init = par
        m = (ch.j < coupure) & (ch.j >= coupure - 3 * 365)
        bd, be = ch.bd[m], ch.be[m]
        f = {"1N": np.mean(bd >= be), "N2": np.mean(bd <= be), "12": np.mean(bd != be),
             "dom_marque": np.mean(bd > 0), "ext_marque": np.mean(be > 0),
             "dom_sans_encaisser": np.mean(be == 0), "ext_sans_encaisser": np.mean(bd == 0),
             "plus0.5": np.mean(bd + be > 0)}
        mm = m & mok
        if mm.sum() >= NF.MATCHS_MIN:
            hd, he = md[mm], me[mm]
            f.update({"mt_1": np.mean(hd > he), "mt_N": np.mean(hd == he), "mt_2": np.mean(hd < he),
                      "mt_plus0.5": np.mean(hd + he > 0.5), "mt_plus1.5": np.mean(hd + he > 1.5), "mt_ok": 1.0})
        else:
            f.update({"mt_1": np.nan, "mt_N": np.nan, "mt_2": np.nan, "mt_plus0.5": np.nan,
                      "mt_plus1.5": np.nan, "mt_ok": 0.0})
        for k in ks:
            lam, mu = MO.buts_attendus(par, ch, ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]])
            K.append(k)
            L.append(lam)
            M.append(mu)
            R.append(par["rho"])
            for c, v in f.items():
                nv.setdefault(c, []).append(float(v))
    return {"k": np.array(K, dtype=np.int64), "lam": np.array(L), "mu": np.array(M), "rho": np.array(R),
            "nv": {c: np.array(v) for c, v in nv.items()}}


def rejouer_comptes(cc: NF.Comptes, saisons, xi, pen, seuils=()) -> dict:
    """Rejeu hebdomadaire d'un comptage : comptages attendus de chaque match et naïfs (3 ans précédents)."""
    groupes = groupes_lundi(cc.j, cc.saison, saisons)
    K, L, M = [], [], []
    nv: dict[str, list] = {}
    init = None
    for coupure in sorted(groupes):
        ks = groupes[coupure]
        noms = {cc.equipes[cc.dom[k]] for k in ks} | {cc.equipes[cc.ext[k]] for k in ks}
        par = NF.ajuster_comptes(cc, coupure, xi, pen, init=init, a_predire=noms)
        if par is None:
            continue
        init = par
        m = (cc.j < coupure) & (cc.j >= coupure - 3 * 365)
        if m.sum() < NF.MATCHS_MIN:
            continue
        cd, ce = cc.bd[m], cc.be[m]
        f = {"dom": np.mean(cd > ce), "egal": np.mean(cd == ce), "ext": np.mean(cd < ce)}
        for sl in seuils:
            f[sl] = np.mean(cd + ce > sl)
        for k in ks:
            lam, mu = NF.taux(par, cc, cc.equipes[cc.dom[k]], cc.equipes[cc.ext[k]])
            K.append(k)
            L.append(lam)
            M.append(mu)
            for c, v in f.items():
                nv.setdefault(c, []).append(float(v))
    return {"k": np.array(K, dtype=np.int64), "lam": np.array(L), "mu": np.array(M),
            "nv": {c: np.array(v) for c, v in nv.items()}}


# ------------------------------------------------------------------------------------------------ mesures

def log_loss(p: np.ndarray, o: np.ndarray) -> np.ndarray:
    """Par match. p de forme (n,) avec o booléen, ou (n, 3) avec o = indice de l'issue."""
    if p.ndim == 1:
        q = np.clip(p, EPS, 1 - EPS)
        return -np.log(np.where(o, q, 1 - q))
    return -np.log(np.maximum(p[np.arange(len(o)), o], EPS))


def ece(p: np.ndarray, o: np.ndarray, bins: int = 10) -> float:
    if p.ndim == 2:
        ps = p.ravel()
        os_ = (np.arange(p.shape[1])[None, :] == o[:, None]).astype(float).ravel()
    else:
        ps, os_ = p, o.astype(float)
    b = np.minimum((ps * bins).astype(int), bins - 1)
    tot = 0.0
    for i in range(bins):
        m = b == i
        if m.any():
            tot += m.sum() * abs(ps[m].mean() - os_[m].mean())
    return float(tot / len(ps))


def verdict(pm: np.ndarray, pn: np.ndarray, o: np.ndarray, saisons: list[str], exclus: int) -> dict:
    lm, ln = log_loss(pm, o), log_loss(pn, o)
    g = ln - lm
    sa = np.array(saisons)
    moit = [float(g[np.isin(sa, mo)].mean()) if np.isin(sa, mo).any() else float("nan") for mo in MOITIES]
    r = {"n": int(len(g)), "exclus": int(exclus), "gain": round(float(g.mean()), 5),
         "gain_moities": [round(x, 5) for x in moit],
         "ll_modele": round(float(lm.mean()), 5), "ll_naif": round(float(ln.mean()), 5),
         "ece_modele": round(ece(pm, o), 4), "ece_naif": round(ece(pn, o), 4)}
    r["publiable"] = bool(r["n"] >= 1000 and r["gain"] >= 0.001 and all(x > 0 for x in r["gain_moities"])
                          and r["ece_modele"] <= r["ece_naif"] + 0.01)
    return r


# ------------------------------------------------------------------------------------------------ apprentissage

def apprendre_mi_temps(rj: dict, mt) -> dict:
    md, me, mok = mt
    k = rj["k"][mok[rj["k"]]]
    sel = mok[rj["k"]]
    lam, mu = rj["lam"][sel], rj["mu"][sel]
    x, y = md[k], me[k]
    kappa = float((x + y).sum() / (lam + mu).sum())
    bas = (x <= 1) & (y <= 1)
    xb, yb, lb, mb = x[bas], y[bas], kappa * lam[bas], kappa * mu[bas]

    def nll(r):
        t = MO.tau(xb, yb, lb, mb, r)
        if np.any(t <= 1e-9):
            return 1e9
        return -float(np.sum(np.log(t)))

    return {"kappa": round(kappa, 4), "rho": round(MO.section_doree(nll, -0.25, 0.25), 4), "n_apprentissage": int(len(k))}


def regler_comptes(cc: NF.Comptes, journal) -> dict:
    """(ξ, pénalité) puis lois du total et du partage, sur l'apprentissage seul."""
    meilleur = None
    for xi in GRILLE_XI:
        for pen in GRILLE_PEN:
            rj = rejouer_comptes(cc, APPRENTISSAGE, xi, pen)
            cd, ce = cc.bd[rj["k"]], cc.be[rj["k"]]
            crit = float(-(NF.log_total(cd, rj["lam"]) + NF.log_total(ce, rj["mu"])).mean())
            journal(f"    {cc.famille} ξ={xi} pen={pen} → {crit:.5f}")
            if meilleur is None or crit < meilleur[0]:
                meilleur = (crit, xi, pen, rj)
    crit, xi, pen, rj = meilleur
    cd, ce = cc.bd[rj["k"]], cc.be[rj["k"]]
    tot, m = cd + ce, rj["lam"] + rj["mu"]
    ll_p = float(-NF.log_total(tot, m).mean())
    lr = MO.section_doree(lambda u: float(-NF.log_total(tot, m, math.exp(u)).mean()), math.log(2), math.log(5000))
    ll_nb = float(-NF.log_total(tot, m, math.exp(lr)).mean())
    r = round(math.exp(lr), 2) if ll_p - ll_nb >= SEUIL_LOI else None
    part = rj["lam"] / m
    ll_b = float(-NF.log_partage(cd, tot, part).mean())
    ls = MO.section_doree(lambda u: float(-NF.log_partage(cd, tot, part, math.exp(u)).mean()),
                          math.log(2), math.log(20000))
    ll_bb = float(-NF.log_partage(cd, tot, part, math.exp(ls)).mean())
    s = round(math.exp(ls), 2) if (cc.famille == "corners" and ll_b - ll_bb >= SEUIL_LOI) else None
    return {"xi": xi, "pen": pen, "r": r, "s": s,
            "loi_total": "binomiale négative" if r is not None else "Poisson",
            "loi_partage": "bêta-binomiale" if s is not None else "binomiale",
            "apprentissage": {"n": int(len(tot)), "critere": round(crit, 5),
                              "dispersion_total": round(float(np.mean((tot - m) ** 2 / m)), 3),
                              "gain_binomiale_negative": round(ll_p - ll_nb, 5), "r_essaye": round(math.exp(lr), 2),
                              "gain_beta_binomiale": round(ll_b - ll_bb, 5), "s_essaye": round(math.exp(ls), 2)}}


# ------------------------------------------------------------------------------------------------ jugement

def juger_buts(ch, mt, rj: dict, alpha: float | None, reg_mt: dict) -> dict:
    md, me, mok = mt
    k = rj["k"]
    n = len(k)
    sais = [ch.saison[i] for i in k]
    pm = {c: np.zeros(n) for c in FAMILLE_1}
    pmt = np.zeros((n, 3))
    pm05, pm15 = np.zeros(n), np.zeros(n)
    for i in range(n):
        g = MO.grille(rj["lam"][i], rj["mu"][i], rj["rho"][i])
        p1n2 = None
        if alpha is not None:
            brut = {"1": float(np.tril(g, -1).sum()), "N": float(np.trace(g)), "2": float(np.triu(g, 1).sum())}
            p1n2 = RC.etirer_1n2(brut, alpha)
        d = NF.depuis_grille(g, p1n2)
        for c in FAMILLE_1:
            pm[c][i] = d[c]
        h = NF.mi_temps(rj["lam"][i], rj["mu"][i], reg_mt["kappa"], reg_mt["rho"])
        pmt[i] = (h["1"], h["N"], h["2"])
        pm05[i], pm15[i] = h["plus"][0.5], h["plus"][1.5]
    bd, be = ch.bd[k], ch.be[k]
    issues = {"1N": bd >= be, "N2": bd <= be, "12": bd != be, "dom_marque": bd > 0, "ext_marque": be > 0,
              "dom_sans_encaisser": be == 0, "ext_sans_encaisser": bd == 0, "plus0.5": bd + be > 0}
    res = {c: verdict(pm[c], rj["nv"][c], issues[c], sais, 0) for c in FAMILLE_1}
    ok = mok[k] & (rj["nv"]["mt_ok"] > 0)
    exclus = int(n - ok.sum())
    hd, he = md[k][ok], me[k][ok]
    sm = [s for s, o in zip(sais, ok) if o]
    o3 = np.where(hd > he, 0, np.where(hd == he, 1, 2))
    nv3 = np.column_stack([rj["nv"]["mt_1"], rj["nv"]["mt_N"], rj["nv"]["mt_2"]])[ok]
    res["mt_1n2"] = verdict(pmt[ok], nv3, o3, sm, exclus)
    res["mt_plus0.5"] = verdict(pm05[ok], rj["nv"]["mt_plus0.5"][ok], hd + he > 0.5, sm, exclus)
    res["mt_plus1.5"] = verdict(pm15[ok], rj["nv"]["mt_plus1.5"][ok], hd + he > 1.5, sm, exclus)
    return res


def juger_comptes(cc: NF.Comptes, reg: dict, seuils, prefixe: str, le_plus: bool, n_saisons: int) -> dict:
    rj = rejouer_comptes(cc, JUGEMENT, reg["xi"], reg["pen"], seuils)
    k = rj["k"]
    n = len(k)
    sais = [cc.saison[i] for i in k]
    exclus = n_saisons - n
    pp = {sl: np.zeros(n) for sl in seuils}
    p3 = np.zeros((n, 3))
    for i in range(n):
        d = NF.predire_comptes(rj["lam"][i], rj["mu"][i], reg["r"], reg["s"], seuils)
        for sl in seuils:
            pp[sl][i] = d["plus"][sl]
        p3[i] = (d["dom"], d["egal"], d["ext"])
    cd, ce = cc.bd[k], cc.be[k]
    res = {f"{prefixe}_plus{sl}": verdict(pp[sl], rj["nv"][sl], cd + ce > sl, sais, exclus) for sl in seuils}
    if le_plus:
        o3 = np.where(cd > ce, 0, np.where(cd == ce, 1, 2))
        nv3 = np.column_stack([rj["nv"]["dom"], rj["nv"]["egal"], rj["nv"]["ext"]])
        res[f"{prefixe}_le_plus"] = verdict(p3, nv3, o3, sais, exclus)
    return res


def etudier(div: str, e945: dict, e946: dict, journal) -> dict:
    t0 = time.time()
    doc = CO.charger(div)
    ch = MO.Championnat(doc)
    mt = mi_temps_alignee(doc, ch)
    info, rc = e945["championnats"][div], e946["championnats"][div]
    reg = info["reglages"]
    w = reg["w_C"] if info["modele_retenu"] == "C" else 0.0
    recale = "1n2" in rc.get("recalage_retenu", [])
    alpha = rc["recalage"]["alpha"] if recale else None
    journal(f"== {div} {CO.DIVS[div]} ({len(ch.j)} matchs), modèle {info['modele_retenu']}")
    app = rejouer_buts(ch, mt, APPRENTISSAGE, reg["xi"], reg["pen"], reg["delta"], w)
    reg_mt = apprendre_mi_temps(app, mt)
    journal(f"    mi-temps κ={reg_mt['kappa']} ρ={reg_mt['rho']}")
    jug = rejouer_buts(ch, mt, JUGEMENT, reg["xi"], reg["pen"], reg["delta"], w)
    res = juger_buts(ch, mt, jug, alpha, reg_mt)
    n_saisons = sum(1 for s in ch.saison if s in JUGEMENT)
    sans = {"mi_temps": int(sum(1 for i, s in enumerate(ch.saison) if s in JUGEMENT and not mt[2][i]))}
    regs = {}
    for fam, seuils, prefixe, le_plus in (("corners", NF.SEUILS_CORNERS, "corners", True),
                                          ("cartons", NF.SEUILS_CARTONS, "jaunes", False)):
        cc = NF.Comptes(doc, fam)
        sans[fam] = int(sum(1 for s in cc.absents if s in JUGEMENT))
        regs[fam] = regler_comptes(cc, journal)
        journal(f"    {fam} : ξ={regs[fam]['xi']} pen={regs[fam]['pen']} r={regs[fam]['r']} s={regs[fam]['s']}")
        res.update(juger_comptes(cc, regs[fam], seuils, prefixe, le_plus, n_saisons))
    res = {c: res[c] for c in PRONOSTICS}
    pub = [c for c in PRONOSTICS if res[c]["publiable"]]
    journal(f"   publiables : {', '.join(pub) or 'aucun'}")
    return {"nom": CO.DIVS[div],
            "parametres": {"modele": info["modele_retenu"], "double_chance_recalee": recale,
                           "mi_temps": reg_mt, "corners": regs["corners"], "cartons": regs["cartons"]},
            "matchs_saisons_jugees": n_saisons, "matchs_sans_donnee": sans,
            "pronostics": res, "publiables": pub, "duree_s": round(time.time() - t0, 1)}


def main(argv: list[str]) -> int:
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        e945 = json.load(f)
    with open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8") as f:
        e946 = json.load(f)
    divs = [a for a in argv if a in CO.DIVS] or list(CO.DIVS)
    sortie_p = os.path.join(ICI, "etude_nouveaux_foot.json")
    doc = {"paquet": 954, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(),
           "date": dt.date.today().isoformat(), "pronostics": list(PRONOSTICS), "championnats": {}}
    if os.path.exists(sortie_p) and divs != list(CO.DIVS):
        with open(sortie_p, encoding="utf-8") as f:
            doc["championnats"] = json.load(f).get("championnats", {})

    def journal(t):
        print(t, flush=True)

    for div in divs:
        doc["championnats"][div] = etudier(div, e945, e946, journal)
        with open(sortie_p, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
