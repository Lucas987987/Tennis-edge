#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/fantome_profil_foot.py — paquet 1263 (01/01/2027, Lucas : « oui »). LE FANTÔME DU PROFIL DU MATCH : les six lignes
retenues par l'étude 1262 (foot/etude_profil_lignes_foot.py) suivies sur les matchs À VENIR, sans rien changer aux % publiés.

Lignes suivies (celles que la règle 1262 a retenues, lues dans foot/etude_profil_lignes_foot.json → « retenus ») :
Eredivisie plus de 3,5 ; Portugal plus de 1,5 ; Belgique plus de 2,5 ; Turquie plus de 1,5, 2,5 et 3,5.
Candidat : logit(p') = a + b · logit(p_ligne) + c · (δ − centre), δ = logit(p_btts) − logit(p_plus2.5), avec les
coefficients APPRIS ET FIGÉS par l'étude 1262 (« profil_abc », « centre_delta ») — jamais réappris ici. Les % utilisés
sont ceux de la production (chaine_foot.probas_match, recalés), pour chaque match d'un championnat suivi, avant le
coup d'envoi ; les deux % (publié, fantôme) sont figés dans le suivi privé (prive/foot/suivi.json, clé « prof_1262 »).
Transparence : en Turquie, logit(p) et δ sont presque confondus (corrélation −0,99 sur les saisons jugées) ; le
candidat y revient surtout à une autre façon de recaler le %, c'est ce que le fantôme doit confirmer.

RÈGLE (écrite ici AVANT tout match suivi ; elle ne bouge plus)
================================================================
Chaque championnat × ligne jugé seul, UNE fois, à partir du 01/06/2027, sur les matchs joués du 02/01/2027 au
31/05/2027 dont le score est connu (score final ; championnats seulement, pas de prolongation). Gain = log loss du % de
la production − log loss du % du fantôme. CONFIRMÉ si : au moins 150 matchs ; gain ≥ 0,001 ; gain > 0 dans chaque
moitié (02/01 → 31/03, 01/04 → 31/05). 150 matchs et non 1 000 : un championnat joue environ 190 matchs de janvier à
mai. Confirmé : proposé à Lucas pour les % publiés de cette seule ligne de ce seul championnat (rien d'automatique).
Non confirmé : abandonné. Avant le 01/06/2027 : « en attente », seuls les comptes sont publiés (chiffres seulement).
"""
from __future__ import annotations

import json
import math
import os

ICI = os.path.dirname(os.path.abspath(__file__))
ETUDE = os.path.join(ICI, "etude_profil_lignes_foot.json")
DEBUT, FIN, JUGE_LE = "2027-01-02", "2027-05-31", "2027-06-01"
MOITIES = (("2027-01-02", "2027-03-31"), ("2027-04-01", "2027-05-31"))
N_MIN, GAIN_MIN = 150, 0.001
EPS = 1e-6
_COEFS: dict | None = None


def lg(p: float) -> float:
    p = min(max(float(p), EPS), 1 - EPS)
    return math.log(p / (1 - p))


def coefficients(chemin: str = ETUDE) -> dict:
    """{div: {ligne: {'abc': [a, b, c], 'centre': c0}}} — les seules lignes retenues par l'étude 1262."""
    global _COEFS
    if _COEFS is not None and chemin == ETUDE:
        return _COEFS
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    out = {}
    for div, L in (d.get("retenus") or {}).items():
        for x in L:
            v = ((d.get("championnats") or {}).get(div) or {}).get(x) or {}
            if isinstance(v.get("profil_abc"), list) and len(v["profil_abc"]) == 3 and "centre_delta" in v:
                out.setdefault(div, {})[x] = {"abc": v["profil_abc"], "centre": v["centre_delta"]}
    if chemin == ETUDE:
        _COEFS = out
    return out


def proba(p: dict, ligne: str):
    return p.get("btts") if ligne == "btts" else (p.get("plus") or {}).get(float(ligne[4:]))


def calculer(div: str, p: dict, coefs: dict | None = None) -> dict | None:
    """{'pub': {ligne: %}, 'cand': {ligne: %}} pour un match d'un championnat suivi, ou None."""
    C = (coefs if coefs is not None else coefficients()).get(div)
    if not C or not isinstance(p, dict):
        return None
    pb, p25 = proba(p, "btts"), proba(p, "plus2.5")
    if not isinstance(pb, (int, float)) or not isinstance(p25, (int, float)):
        return None
    pub, cand = {}, {}
    for x, k in C.items():
        px = proba(p, x)
        if not isinstance(px, (int, float)):
            continue
        a, b, c = k["abc"]
        z = a + b * lg(px) + c * (lg(pb) - lg(p25) - k["centre"])
        pub[x], cand[x] = round(float(px), 4), round(1 / (1 + math.exp(-max(-30.0, min(30.0, z)))), 4)
    return {"pub": pub, "cand": cand} if pub else None


def perte(p: float, y: int) -> float:
    p = min(max(float(p), EPS), 1 - EPS)
    return -math.log(p if y else 1 - p)


def issue(ligne: str, score) -> int:
    x, y = score
    return int(x > 0 and y > 0) if ligne == "btts" else int(x + y > float(ligne[4:]))


def juger(suivi: dict, jour: str) -> dict:
    """État du fantôme : comptes, et le jugement à partir du 01/06/2027 (chiffres seulement, aucun nom d'équipe)."""
    G: dict = {}
    for k, v in (suivi or {}).items():
        if k.startswith("_") or not isinstance(v, dict) or not isinstance(v.get("prof_1262"), dict):
            continue
        sc, d = v.get("score"), str(v.get("date") or "")[:10]
        if not (isinstance(sc, list) and len(sc) == 2) or not (DEBUT <= d <= FIN):
            continue
        for x, pc in (v["prof_1262"].get("cand") or {}).items():
            pp = (v["prof_1262"].get("pub") or {}).get(x)
            if isinstance(pp, (int, float)) and isinstance(pc, (int, float)):
                y = issue(x, sc)
                G.setdefault((v.get("div"), x), []).append((d, perte(pp, y) - perte(pc, y)))
    out = {"jour": jour, "statut": "en attente" if jour < JUGE_LE else "jugé", "lignes": {}}
    for (div, x), L in sorted(G.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        g = [v for _, v in L]
        e = {"n": len(g)}                                  # avant le jugement : les comptes seulement, aucun gain lu
        if jour >= JUGE_LE:
            e["gain"] = round(sum(g) / len(g), 5)
            mo = [[v for d, v in L if a <= d <= b] for a, b in MOITIES]
            e["gain_moities"] = [round(sum(m) / len(m), 5) if m else 0.0 for m in mo]
            e["confirme"] = bool(e["n"] >= N_MIN and e["gain"] >= GAIN_MIN and all(w > 0 for w in e["gain_moities"]))
        out["lignes"][f"{div} {x}"] = e
    return out
