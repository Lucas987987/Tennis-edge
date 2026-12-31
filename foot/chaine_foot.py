#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/chaine_foot.py — paquet 1108 (21/12/2026, Lucas : « une seule source de vérité ») : LA CHAÎNE DE PRODUCTION des % des championnats, écrite
UNE SEULE FOIS et lue à la fois par
  - foot/previsions_foot.py          les % publiés (réajustés à chaque passage sur tous les matchs déjà joués) ;
  - foot/bilan_historique_foot.py    le bilan public (rejeu 2022-23 → 2025-26, réajusté chaque lundi) ;
  - foot/radar_foot_efficacite.py    la table d'efficacité du radar (même rejeu) ;
  - foot/etude_face_a_face_plus25_foot.py   la série 1103 (même rejeu, « le chemin du bilan public »).
Avant ce paquet, la production appliquait en Ligue 2 les a priori des relégués de Ligue 1 (étude 956, piste A,
option A de foot/modele_foot_v2.py) alors que le rejeu du bilan, du radar et de la série 1103 ne les appliquait pas
(relevé par l'étude 1104) : le bilan public ne reflétait donc pas exactement l'algo publié.

Ce que la chaîne applique, championnat par championnat (rien n'est appris ici, tout est lu dans les études gelées) :
  - modèle et réglages de l'étude 945 (foot/etude_modele_foot.json) : B (buts, w = 0) ou C (tirs cadrés, w = w_C),
    ξ (oubli), pénalité, δ (malus des promus) ; ρ Dixon-Coles réestimé à chaque ajustement (modele_foot.estimer_rho) ;
  - recalage de l'étude 946 (foot/etude_recalage_foot.json) : α (1N2) et coefficients des pronostics binaires,
    appliqués aux SEULS pronostics où il est retenu (« recales ») ;
  - 1133 : recalage 1N2 GLISSANT (foot/etude_recalage_glissant_foot.json), réappris chaque saison, à la place de celui de 946 dans les
    seuls championnats où il est retenu (aujourd'hui : Liga) ;
  - pronostics publiables : étude 968 (foot/etude_calibration_foot.json), sinon la liste de l'étude 946 ;
  - options de foot/modele_foot_v2.py (étude 956) : A (a priori des promus / relégués venus de l'autre division)
    là où la piste A est retenue ET applicable (aujourd'hui : Ligue 2 seulement) ; B (avantage du terrain par équipe)
    et C (repos) ne sont retenues nulle part, donc jamais branchées (règle 956-5 : une piste retenue ne change rien en
    production avant un paquet qui la branche ; seule la piste A a été branchée, au paquet 956).
Rien ici ne lit de cote. Le module ne fait que lire les fichiers d'études du dépôt et foot/brut.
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
import collecte_foot as CO  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import modele_foot_v2 as V2  # noqa: E402

PAQUET = 1108
SEUILS_NAIF = (1.5, 2.5, 3.5)      # référence naïve du rejeu (mêmes clés que etude_modele_foot.rejouer)
# 1108 : les options de foot/modele_foot_v2.py BRANCHÉES en production (règle 956-5). Seule la piste A l'est.
OPTIONS_BRANCHEES = ("A",)


def _lire(nom: str) -> dict:
    with open(os.path.join(ICI, nom), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------------------------------- la configuration
def calibration_968() -> dict:
    """968 : les listes de pronostics publiables jugées avec le nouveau test de calibration (etude_calibration_foot)."""
    p = os.path.join(ICI, "etude_calibration_foot.json")
    try:
        return _lire("etude_calibration_foot.json")["championnats"] if os.path.exists(p) else {}
    except (ValueError, KeyError):
        return {}


def glissant_1133() -> dict:
    """1133 : {div: {saison: [α, b_N, b_2]}} — le recalage 1N2 réappris chaque saison (foot/etude_recalage_glissant_foot.json), pour les
    seuls championnats où il est retenu (règle passée ET confirmée sur la saison en cours)."""
    p = os.path.join(ICI, "etude_recalage_glissant_foot.json")
    try:
        d = _lire("etude_recalage_glissant_foot.json") if os.path.exists(p) else {}
    except ValueError:
        return {}
    return {div: dict(d["coefs"]) for div, v in (d.get("championnats") or {}).items() if v.get("statut") == "retenu"}


def reglages() -> dict:
    """{div: réglages de production} : 945 (modèle, ξ, pénalité, δ, w), 946 (recalage), 968 (publiables), 1133 (glissant),
    1215 (nul décalé)."""
    gl = glissant_1133()
    e5 = _lire("etude_modele_foot.json")["championnats"]
    e6 = _lire("etude_recalage_foot.json")["championnats"]
    e8 = calibration_968()
    out = {}
    pub = CO.publies()                                   # 1246 : les 7 + les championnats en rodage (jamais SC0)
    for div, v in e5.items():
        if div not in pub:
            continue
        r, rc = v["reglages"], e6.get(div, {})
        out[div] = {"xi": r["xi"], "pen": r["pen"], "delta": r["delta"],
                    "w": r["w_C"] if v["modele_retenu"] == "C" else 0.0,
                    "recalage": {"alpha": rc.get("recalage", {}).get("alpha", 1.0),
                                 "binaires": rc.get("recalage", {}).get("binaires", {})},
                    "recales": set(rc.get("recalage_retenu", [])),
                    "publiables": list(e8.get(div, {}).get("publiables_945_946", rc.get("publiables", [])))}
        if div in gl:
            out[div]["glissant"] = gl[div]
    import etude_nuls_foot as NU15                       # 1215 : le nul décalé (Serie A), après le recalage
    for div, beta in NU15.actifs().items():
        if div in out:
            out[div]["nul_1215"] = beta
    import etude_buts_foot as BU19                       # 1219 : buts attendus (fin de saison, matchs annoncés fermés)
    for div, pistes in BU19.actifs().items():
        if div in out:
            out[div]["buts_1219"] = pistes
    import etude_rho_foot as RH22                        # 1222 : ρ fixe du championnat (petits scores)
    for div, r in RH22.actifs().items():
        if div in out:
            out[div]["rho_1222"] = r
    import etude_heure_foot as HE33                      # 1233 : heure du coup d'envoi (midi, après-midi, soir)
    for div, kap in HE33.actifs().items():
        if div in out:
            out[div]["heure_1233"] = kap
    import etude_fin_saison_foot as FS20                 # 1220 : enjeux de fin de saison (piste E)
    for div, pistes in FS20.actifs().items():
        if div in out and "E" in pistes:
            out[div]["fin_1220"] = {"E": pistes["E"]}
    return out


def pistes_956() -> dict:
    """956 : les pistes A retenues ET applicables (aujourd'hui : relégués de Ligue 1 en Ligue 2) — {div: {autre, kappa,
    decalage}}. Les pistes B et C ne sont pas branchées (OPTIONS_BRANCHEES)."""
    p = os.path.join(ICI, "etude_ameliorations_foot.json")
    if not os.path.exists(p):
        return {}
    out = {}
    for div, v in _lire("etude_ameliorations_foot.json")["championnats"].items():
        a = v.get("pistes", {}).get("A", {})
        if a.get("retenue") and a.get("applicable"):
            out[div] = {"autre": a["autre_division"], **a["appris"]}
    return out


def configuration() -> dict:
    """1108 : la configuration complète, lisible (pour le test d'égalité production / bilan et le rapport) :
    {div: {modele, xi, pen, delta, w, alpha, recales, publiables, option_A, option_B, option_C}}."""
    e5 = _lire("etude_modele_foot.json")["championnats"]
    regs, pa = reglages(), pistes_956()
    out = {}
    for div, r in regs.items():
        out[div] = {"modele": e5[div]["modele_retenu"], "xi": r["xi"], "pen": r["pen"], "delta": r["delta"],
                    "w": r["w"], "alpha": r["recalage"]["alpha"] if "1n2" in r["recales"] and not r.get("glissant") else None,
                    "glissant": r.get("glissant"),
                    "recales": sorted(r["recales"]), "publiables": list(r["publiables"]),
                    "option_A": pa.get(div), "option_B": None, "option_C": None}
    return out


# ------------------------------------------------------------------------------------------- un ajustement
def priors_autre_division(div: str, ch: MO.Championnat, cur: str, promus: set) -> dict | None:
    """956 : a priori des équipes venues de l'autre division (force mesurée là-bas la saison passée), pour la saison
    `cur`. Force = attaque et défense du modèle de production de l'autre division ajusté sur les matchs joués avant le
    premier match de la saison `cur` de ce championnat (aujourd'hui si la saison n'a pas commencé)."""
    piste = pistes_956().get(div)
    if not piste:
        return None
    autre = MO.Championnat(CO.charger(piste["autre"]))
    prec = MO.saison_precedente(cur)
    venus = {e for e in promus if e in autre.equipes_saison.get(prec, set())}
    if not venus:
        return None
    jours = [int(ch.j[k]) for k in range(len(ch.j)) if ch.saison[k] == cur]
    coupure = min(jours) if jours else dt.date.today().toordinal()
    r = reglages()[piste["autre"]]
    forces = V2.forces_division(autre, coupure, r["xi"], r["pen"], r["delta"], r["w"], prec)
    return V2.priors_autre_division(venus, forces, piste["kappa"], piste["decalage"]) or None


def ajuster(ch: MO.Championnat, coupure: int, reg: dict, promus: set, priors: dict | None = None, init=None,
            a_predire=()) -> dict | None:
    """L'ajustement de production : option A de modele_foot_v2 quand il y a des a priori, sinon modele_foot.ajuster."""
    if priors:                                          # 956 : Ligue 2, les relégués de Ligue 1
        return V2.ajuster_v2(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus, init=init,
                             a_predire=a_predire, priors=priors)
    return MO.ajuster(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus, init=init,
                      a_predire=a_predire)


def recaler(p: dict, reg: dict, saison: str | None = None) -> dict:
    """Les % recalés (946) d'un dictionnaire de marchés (MO.marches) pour les seuls pronostics retenus.
    1133 : là où le recalage glissant est retenu, il REMPLACE celui de 946 pour le 1N2 (jamais les deux) ; saison = celle du match,
    sinon (ou sans coefficients pour elle) la dernière connue."""
    q = RC.recaler({"p": p}, reg["recalage"], reg["recales"])["p"]
    gl = reg.get("glissant")
    if gl:
        import etude_recalage_glissant_foot as RG
        q = {**q, **RG.appliquer(p, gl.get(saison) or gl[max(gl)])}
    if reg.get("nul_1215"):                              # 1215 : nul décalé de β (logit), domicile / extérieur au prorata
        import etude_nuls_foot as NU15
        q = NU15.appliquer(q, reg["nul_1215"])
    return q


def rho_de(par: dict, reg: dict) -> float:
    """ρ des petits scores : celui de l'ajustement, ou le ρ fixe du championnat si l'étude 1222 l'a retenu."""
    return reg["rho_1222"] if reg.get("rho_1222") is not None else par["rho"]


def buts_match(par: dict, ch: MO.Championnat, dom: str, ext: str, reg: dict, mois: int | None = None,
               enjeu: tuple | None = None, heure: str | None = None) -> tuple[float, float]:
    """λ, μ de production : le modèle, puis les pistes 1219 retenues du championnat (mois du match), puis la piste E de
    1220 (une seule des deux équipes sans enjeu, de mars à mai)."""
    lam, mu = MO.buts_attendus(par, ch, dom, ext)
    if reg.get("buts_1219") and mois:
        import etude_buts_foot as BU19
        lam, mu = BU19.ajuster_buts(lam, mu, mois, reg["buts_1219"])
    if reg.get("fin_1220") and mois in (3, 4, 5) and enjeu is not None:
        import etude_fin_saison_foot as FS20
        fl, fm = FS20.facteurs("E", reg["fin_1220"]["E"], enjeu)
        lam, mu = lam * fl, mu * fm
    if reg.get("heure_1233") and heure:                # 1233 : heure du coup d'envoi
        import etude_heure_foot as HE33
        x = reg["heure_1233"].get(HE33.classe(heure) or "", 0.0)
        if x:
            lam, mu = lam * math.exp(x), mu * math.exp(x)
    return lam, mu


def probas_match(par: dict, ch: MO.Championnat, dom: str, ext: str, reg: dict, saison: str | None = None,
                 mois: int | None = None, enjeu: tuple | None = None, heure: str | None = None) -> tuple[float, float, dict]:
    """(λ, μ, % recalés) d'un match avec les paramètres d'un ajustement de production (1219 : mois ; 1220 : enjeux ;
    1233 : heure du coup d'envoi)."""
    lam, mu = buts_match(par, ch, dom, ext, reg, mois, enjeu, heure)
    return lam, mu, recaler(MO.marches(MO.grille(lam, mu, rho_de(par, reg))), reg, saison)


# ------------------------------------------------------------------------------------------- le rejeu
def lundi(o: int) -> int:
    return o - dt.date.fromordinal(o).weekday()


def rejouer(div: str, ch: MO.Championnat, saisons, reg: dict) -> list[dict]:
    """Le rejeu de production : chaque lundi, le modèle de production (MÊME ajustement que foot/previsions_foot.py,
    a priori 956 A compris là où ils sont branchés) est réajusté sur les seuls matchs joués AVANT ce lundi, puis
    prédit la semaine. Mêmes lignes que etude_modele_foot.rejouer (« p » = % BRUTS, à recaler par `recaler`), avec en
    plus l'indice du match, les noms, λ, μ, ρ. Hors Ligue 2, le résultat est exactement celui de
    etude_modele_foot.rejouer (même ajustement modele_foot.ajuster, même démarrage à chaud)."""
    garde = set(saisons)
    groupes: dict[int, list[int]] = {}
    for k in range(len(ch.j)):
        if ch.saison[k] in garde:
            groupes.setdefault(lundi(int(ch.j[k])), []).append(k)
    sortie, init, priors_saison = [], None, {}
    hre = {}
    if reg.get("heure_1233"):                          # 1233 : heure du coup d'envoi de chaque match (base brute)
        import etude_heure_foot as HE33
        hre = HE33.heures(div)
    enj = {}
    if reg.get("fin_1220"):                            # 1220 : classement avant le jour de chaque match (mars-mai)
        import etude_fin_saison_foot as FS20
        enj = FS20.enjeux(ch)
    for coupure in sorted(groupes):
        ks = groupes[coupure]
        s = ch.saison[ks[0]]
        promus = ch.promus(s)
        if s not in priors_saison:                     # une fois par saison, comme la production pour la saison en cours
            priors_saison[s] = priors_autre_division(div, ch, s, promus)
        noms = {ch.equipes[ch.dom[k]] for k in ks} | {ch.equipes[ch.ext[k]] for k in ks}
        par = ajuster(ch, coupure, reg, promus, priors_saison[s], init=init, a_predire=noms)
        if par is None:
            continue
        init = par
        m = (ch.j < coupure) & (ch.j >= coupure - 3 * 365)      # naïf : fréquences des 3 ans précédents
        bd, be = ch.bd[m], ch.be[m]
        nv = {"1": np.mean(bd > be), "N": np.mean(bd == be), "2": np.mean(bd < be),
              "btts": np.mean((bd > 0) & (be > 0))}
        for sl in SEUILS_NAIF:
            nv[sl] = np.mean(bd + be > sl)
        for k in ks:
            dom, ext = ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]
            jour_k = dt.date.fromordinal(int(ch.j[k]))
            lam, mu = buts_match(par, ch, dom, ext, reg, jour_k.month, enj.get(k), hre.get((jour_k.isoformat(), dom, ext)))
            mk = MO.marches(MO.grille(lam, mu, rho_de(par, reg)))
            x, y = ch.bd[k], ch.be[k]
            sortie.append({"s": s, "k": k, "dom": dom, "ext": ext, "lam": lam, "mu": mu, "rho": rho_de(par, reg),
                           "p": mk, "nv": nv, "r": "1" if x > y else ("N" if x == y else "2"),
                           "tot": x + y, "btts": bool(x > 0 and y > 0), "a_priori": bool(priors_saison[s])})
    return sortie


def rejouer_recale(div: str, saisons, reg: dict | None = None, ch: MO.Championnat | None = None) -> list[dict]:
    """Le rejeu de production d'un championnat, % recalés (946) : ce que publiait la production chaque semaine."""
    reg = reg or reglages()[div]
    ch = ch or MO.Championnat(CO.charger(div))
    return [{**l, "p": recaler(l["p"], reg, l["s"])} for l in rejouer(div, ch, saisons, reg)]
