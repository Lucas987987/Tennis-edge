#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_face_a_face_plus25_foot.py — paquet 1102 (21/12/2026). FACE-À-FACE « plus de 2,5 buts », Premier League.

1102 (21/12/2026, Lucas : « le face-à-face sur les MÊMES matchs ») : un compte X a publié un modèle naïf « plus de 2,5
buts » en Premier League (10 derniers matchs du domicile à domicile + 10 du visiteur à l'extérieur), rejoué sur
2024-25 et 2025-26 : 760 matchs, 114 sans historique, 646 évalués, Brier 0,2631 contre 0,2437 pour la clôture du grand
book anglais sans marge. Notre bilan public (foot/bilan_historique_foot.json) donne 0,2418 pour E0 plus2.5, mais sur
2022-23 → 2025-26. Cette étude met les trois sources sur les MÊMES matchs.

RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)
  Matchs : Premier League (E0), saisons 2024-25 et 2025-26, résultats de foot/brut/E0.json.gz (football-data).
  Sources, pour chaque match, la probabilité de « plus de 2,5 buts » (3 buts ou plus) :
    ALGO    exactement le chemin du bilan public (foot/bilan_historique_foot.py) : modèle foot/modele_foot.py, réglages
            gelés de l'étude 945 (foot/etude_modele_foot.json, appris sur 2011-12 → 2021-22), recalages retenus par
            l'étude 946 (foot/etude_recalage_foot.json ; en E0, plus2.5 n'est pas recalé), rejeu walk-forward
            etude_modele_foot.rejouer sur les saisons de jugement 2022-23 → 2025-26 (réajusté chaque lundi sur les
            seuls matchs joués AVANT ce lundi : aucune donnée du jour du match ni d'après), puis on garde 2024-25 et
            2025-26. Contrôle : le Brier plus2.5 du rejeu complet doit redonner celui du bilan public (0,2418).
    NAÏF    le modèle du compte X recodé : historique = matchs de la saison précédente + matchs de la saison en cours
            joués un jour STRICTEMENT antérieur ; les 10 derniers matchs à domicile de l'équipe qui reçoit et les 10
            derniers matchs à l'extérieur de l'équipe qui se déplace ; p = (nombre de ces 20 matchs à 3 buts ou plus)/20 ;
            match omis si l'une des deux équipes a moins de 10 matchs dans ce rôle.
    CLÔTURE grand book anglais (B365C>2.5 / B365C<2.5) sans marge, de deux façons : proportionnelle (1/cote divisé
            par la somme) et Shin ; book sharp (PC>2.5 / PC<2.5) sans marge, mêmes deux façons ; pour info, la moyenne
            des books (AvgC) et la bourse (BFEC) en proportionnel. Cotes lues dans les fichiers football-data de la
            saison (jamais écrits sur le disque ni dans le dépôt ; --csv DOSSIER pour des copies locales).
  Échantillons :
    A « son échantillon » : matchs où le naïf existe ET l'algo ET la clôture des deux books (attendu : ≈ 646) ;
    B « tous » : matchs où l'algo ET la clôture du grand book existent (attendu : ≈ 760) ; le book sharp là où il
      existe.
  Mesures (sur A et sur B, et par saison) : Brier et log loss de chaque source ; différence de Brier algo − clôture
  (et naïf − clôture) avec IC95 par bootstrap apparié par match (2 000 tirages, graine 1102, percentiles 2,5 / 97,5) ;
  calibration par tranches de 10 points (n, prévu moyen, observé).
  Échantillon du compte X VALIDÉ si l'on retrouve 646 matchs (± 5) et un Brier naïf de 0,2631 (± 0,0010) ; sinon on
  donne l'écart.
  Simulation POUR INFORMATION SEULEMENT, jamais une validation : une unité sur « plus » si p × cote de clôture « plus »
  > 1, une unité sur « moins » si (1 − p) × cote « moins » > 1 (cotes du grand book) ; signaux, réussites, solde, ROI.
  Parier au prix de clôture donne une CLV nulle par construction : seule la CLV valide un pari ; aucun conseil.
  Rapport PRIVÉ (il contient des cotes et des noms de book) : JSON + texte dans --sortie (jamais dans le dépôt), et au
  coffre R2 (prive/etudes/face_a_face_plus25.json et .txt) avec --coffre. Dans un workflow : toujours par
  scripts/discret.py (journal public : nombres seulement).

Usage : python foot/etude_face_a_face_plus25_foot.py --sortie DOSSIER [--csv DOSSIER] [--coffre]

RÈGLE 1103 — GÉNÉRALISATION (21/12/2026, Lucas : « l'algo face aux cotes de clôture, championnat par championnat » ;
écrite AVANT de lancer sur les autres championnats, elle ne change plus ; la règle 1102 ci-dessus reste celle de E0
plus25, dont les résultats et les sorties par défaut sont inchangés)
  Championnats : E0, F1, D1, I1, SP1, F2, E1 ; saisons 2024-25 et 2025-26 ; même chemin de l'algo (bilan public).
  Critères : plus25 (le naïf 10 + 10 n'existe que pour lui, comme référence « modèle simple ») ; plus15, plus35, btts
    seulement là où l'algo les publie (liste du bilan public) ET si les fichiers football-data portent leurs clôtures
    (sinon le rapport le dit : « aucune clôture ») ; 1n2 partout.
  1n2 : Brier multiclasse Σ_{1,N,2}(p − o)² et log loss −ln p(issue) ; clôture du grand book (B365CH/CD/CA) sans marge
    à trois issues, proportionnelle et Shin ; book sharp (PSCH/PSCD/PSCA) là où il existe, mêmes deux façons ;
    moyenne (AvgC) pour info ; taux de réussite (issue la plus probable) de l'algo, de la clôture et de « toujours
    domicile », différence algo − clôture avec IC95 apparié.
  Échantillons : plus25 → A (naïf + algo + clôture du grand book) comme en 1102, et B ; autres critères → B (algo +
    clôture du grand book) et B_pinnacle. Bootstrap apparié par match (2 000 tirages, graine 1102), calibration par
    tranches de 10 points, résumée par l'écart moyen pondéré |prévu − observé| (points).
  Chiffre de tête (images, titres) : écart de Brier algo − clôture du grand book sans marge proportionnelle, sur A
    pour plus25 et sur B pour les autres. Titre AUTOMATIQUE : IC95 entièrement < 0 → « meilleur que les cotes de
    clôture » ; entièrement > 0 → « en dessous des cotes de clôture » ; sinon « au niveau des cotes de clôture ».
  Images pour X : jamais de nom de book (« Cotes de clôture (sans marge) »), « Aucun conseil de pari ».
  Rapport PRIVÉ comme en 1102 (cotes, noms de book) ; images au coffre seulement.

Usage 1103 : python foot/etude_face_a_face_plus25_foot.py --sortie DOSSIER [--championnat E0|F1|D1|I1|SP1|F2|E1]
             [--critere plus25|plus15|plus35|btts|1n2] [--csv DOSSIER] [--coffre]
             python foot/etude_face_a_face_plus25_foot.py --sortie DOSSIER --serie [--images DOSSIER] [--csv DOSSIER]
             [--coffre]   (les 7 championnats × tous les critères, tableau récapitulatif, images 1080 × 1080)

1108 (21/12/2026, Lucas : « une seule source de vérité ») : « le chemin du bilan public » est désormais le rejeu de la
chaîne de production (foot/chaine_foot.py), a priori des relégués de Ligue 1 en Ligue 2 compris (956 A), comme les %
publiés ; seule la Ligue 2 en change, les autres championnats redonnent exactement les mêmes % qu'avant.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, "scripts"))
import chaine_foot as CF  # noqa: E402  (1108 : le rejeu de production, celui du bilan public)
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1102
DIV = "E0"
SAISONS = ("2425", "2526")
N_HIST = 10
N_BOOT = 2000
GRAINE = 1102
EPS = 1e-12
BRIER_BILAN = 0.2418          # bilan public, E0 plus2.5, 2022-23 → 2025-26
CIBLE_N, CIBLE_BRIER = 646, 0.2631   # chiffres annoncés par le compte X
CLE_COFFRE = "prive/etudes/face_a_face_plus25.json"
CLE_COFFRE_TXT = "prive/etudes/face_a_face_plus25.txt"
# 1102 : colonnes de clôture « plus / moins de 2,5 buts » de football-data (aucune autre colonne de cote n'est lue)
CLOTURES = {"B365C": ("B365C>2.5", "B365C<2.5"), "PC": ("PC>2.5", "PC<2.5"),
            "AvgC": ("AvgC>2.5", "AvgC<2.5"), "BFEC": ("BFEC>2.5", "BFEC<2.5"), "MaxC": ("MaxC>2.5", "MaxC<2.5")}

# 1103 (21/12/2026, Lucas : « l'algo face aux cotes de clôture, championnat par championnat ») : la généralisation
PAQUET_SERIE = 1103
CHAMPIONNATS = ("E0", "F1", "D1", "I1", "SP1", "F2", "E1")
CRITERES = ("plus25", "plus15", "plus35", "btts", "1n2")
CLE_BILAN = {"plus25": "plus2.5", "plus15": "plus1.5", "plus35": "plus3.5", "btts": "btts", "1n2": "1n2"}
LIBELLES = {"plus25": "plus de 2,5 buts", "plus15": "plus de 1,5 but", "plus35": "plus de 3,5 buts",
            "btts": "les deux équipes marquent", "1n2": "victoire, nul, défaite (1N2)"}
TITRES_IMAGE = {"plus25": "Plus de 2,5 buts", "plus15": "Plus de 1,5 but", "plus35": "Plus de 3,5 buts",
                "btts": "Les deux équipes marquent", "1n2": "Victoire / nul / défaite"}
SEUIL = {"plus25": 2.5, "plus15": 1.5, "plus35": 3.5}
# 1103 : colonnes de clôture 1N2 de football-data (« PC » = book sharp, comme pour les buts ; l'avant-match n'est pas lu)
CLOTURES_1N2 = {"B365C": ("B365CH", "B365CD", "B365CA"), "PC": ("PSCH", "PSCD", "PSCA"),
                "AvgC": ("AvgCH", "AvgCD", "AvgCA"), "BFEC": ("BFECH", "BFECD", "BFECA"),
                "MaxC": ("MaxCH", "MaxCD", "MaxCA")}
VERDICTS = {"meilleur": "meilleur que les cotes de clôture", "niveau": "au niveau des cotes de clôture",
            "dessous": "en dessous des cotes de clôture"}


def colonnes_cloture(critere: str = "plus25") -> dict:
    """1103 : {source: colonnes} de clôture d'un critère. Football-data ne publie de clôtures « plus / moins » que pour
    2,5 buts et aucune pour « les deux marquent » : plus15, plus35 et btts cherchent des colonnes qui, à ce jour,
    n'existent pas (le rapport le dit alors franchement)."""
    if critere == "plus25":
        return CLOTURES
    if critere == "1n2":
        return CLOTURES_1N2
    if critere in ("plus15", "plus35"):
        s = "1.5" if critere == "plus15" else "3.5"
        return {src: (f"{src}>{s}", f"{src}<{s}") for src in ("B365C", "PC", "AvgC", "BFEC", "MaxC")}
    if critere == "btts":
        return {src: (f"{src}BTSY", f"{src}BTSN") for src in ("B365C", "PC", "AvgC")}
    raise ValueError(critere)


def verdict(ic95) -> str:
    """1103 : règle du titre — écart de Brier algo − clôture (négatif = algo meilleur), IC95 [bas ; haut]."""
    bas, haut = ic95
    if haut < 0:
        return "meilleur"
    if bas > 0:
        return "dessous"
    return "niveau"


# ───────────────────────────────────────────────────────────────────────────── retrait de la marge
def _cote(v):
    try:
        x = float(str(v or "").strip().replace(",", "."))
    except ValueError:
        return None
    return x if 1.0 < x < 1000 and math.isfinite(x) else None


def sans_marge_prop(o_plus: float, o_moins: float) -> float:
    """1102 : probabilité juste de « plus » — marge retirée en proportion (1/cote divisé par la somme)."""
    a, b = 1 / o_plus, 1 / o_moins
    return a / (a + b)


def sans_marge_shin(o_plus: float, o_moins: float) -> tuple[float, float]:
    """1102 : probabilité juste de « plus » par la méthode de Shin (1993) ; rend (p, z).
    p_i = (√(z² + 4(1 − z)·q_i²/S) − z) / (2(1 − z)), q_i = 1/cote, S = Σ q_i ; z tel que Σ p_i = 1 (dichotomie).
    Sans marge (S ≤ 1) : retombe sur la proportionnelle (z = 0)."""
    q = (1 / o_plus, 1 / o_moins)
    s = q[0] + q[1]
    if s <= 1.0:
        return q[0] / s, 0.0

    def probas(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]

    lo, hi = 0.0, 0.999
    for _ in range(200):
        mi = (lo + hi) / 2
        if sum(probas(mi)) > 1:
            lo = mi
        else:
            hi = mi
    z = (lo + hi) / 2
    p = probas(z)
    return p[0] / (p[0] + p[1]), z


def sans_marge_prop_n(cotes) -> list[float]:
    """1103 : probabilités justes de n issues (1/N/2…) — marge retirée en proportion."""
    q = [1 / o for o in cotes]
    s = sum(q)
    return [x / s for x in q]


def sans_marge_shin_n(cotes) -> tuple[list[float], float]:
    """1103 : Shin (1993) à n issues ; rend ([p_i], z). Même formule et même dichotomie que sans_marge_shin :
    p_i = (√(z² + 4(1 − z)·q_i²/S) − z) / (2(1 − z)), z tel que Σ p_i = 1. Sans marge (S ≤ 1) : proportionnelle."""
    q = [1 / o for o in cotes]
    s = sum(q)
    if s <= 1.0:
        return [x / s for x in q], 0.0

    def probas(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]

    lo, hi = 0.0, 0.999
    for _ in range(200):
        mi = (lo + hi) / 2
        if sum(probas(mi)) > 1:
            lo = mi
        else:
            hi = mi
    z = (lo + hi) / 2
    p = probas(z)
    t = sum(p)
    return [x / t for x in p], z


# ───────────────────────────────────────────────────────────────────────────── lecture des cotes
def lire_clotures(texte: str, critere: str = "plus25") -> dict:
    """{(date, dom, ext): {source: (cote plus, cote moins)}} — seulement les colonnes de clôture 2,5 buts.
    1103 : critere = « 1n2 » → {source: (cote 1, cote N, cote 2)} ; autres critères : leurs colonnes de clôture."""
    cols = colonnes_cloture(critere)
    out = {}
    for r in csv.DictReader(io.StringIO((texte or "").lstrip("\ufeff"))):
        r = {(k or "").strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
        d = CO.date_iso(r.get("Date") or "")
        dom, ext = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        if not d or not dom or not ext:
            continue
        c = {}
        for src, noms in cols.items():
            v = tuple(_cote(r.get(n)) for n in noms)
            if all(v):
                c[src] = v
        out[(d, dom, ext)] = c
    return out


def colonnes_presentes(texte: str, critere: str = "plus25") -> list[str]:
    tete = next(csv.reader(io.StringIO((texte or "").lstrip("\ufeff"))), [])
    return [c for paire in colonnes_cloture(critere).values() for c in paire if c in tete]


def texte_saison(saison: str, dossier: str | None, div: str = DIV) -> str:
    """Le fichier football-data de la saison : copie locale (--csv) ou téléchargement (en mémoire seulement)."""
    if dossier:
        for nom in (f"{div}_{saison}.csv", f"{div}_{saison}.csv.gz", f"{saison}_{div}.csv"):
            p = os.path.join(dossier, nom)
            if os.path.exists(p):
                op = gzip.open if p.endswith(".gz") else open
                with op(p, "rt", encoding="utf-8-sig", errors="replace") as f:
                    return f.read()
        raise SystemExit(f"::error::fichier de la saison {saison} absent du dossier --csv")
    return CO.telecharger(CO.URL_SAISON.format(s=saison, d=div))


# ───────────────────────────────────────────────────────────────────────────── matchs et modèle naïf
def matchs_du_doc(doc: dict) -> list[dict]:
    """Tous les matchs du fichier brut, triés par date : {s, date, dom, ext, tot}."""
    # 1103 : bd / be (buts de chaque équipe) pour le 1N2 et « les deux marquent »
    L = [{"s": s, "date": m[0], "dom": m[2], "ext": m[3], "tot": int(m[4]) + int(m[5]), "bd": int(m[4]), "be": int(m[5])}
         for s, ms in doc["saisons"].items() for m in ms if m[4] is not None and m[5] is not None]
    return sorted(L, key=lambda x: (x["date"], x["dom"]))


def naif_dcracks(matchs: list[dict], saisons=SAISONS, n=N_HIST) -> dict:
    """{(s, dom, ext): p | None} — le modèle naïf 10 + 10 du compte X, recodé.
    Historique = saison précédente + jours STRICTEMENT antérieurs de la saison en cours."""
    out = {}
    for m in matchs:
        if m["s"] not in saisons:
            continue
        prec = MO.saison_precedente(m["s"])
        hist = [x for x in matchs if (x["s"] == prec or (x["s"] == m["s"] and x["date"] < m["date"]))]
        dom = [x for x in hist if x["dom"] == m["dom"]]
        ext = [x for x in hist if x["ext"] == m["ext"]]
        if len(dom) < n or len(ext) < n:
            out[(m["s"], m["dom"], m["ext"])] = None
            continue
        dom = sorted(dom, key=lambda x: x["date"])[-n:]
        ext = sorted(ext, key=lambda x: x["date"])[-n:]
        out[(m["s"], m["dom"], m["ext"])] = sum(x["tot"] >= 3 for x in dom + ext) / (2 * n)
    return out


# ───────────────────────────────────────────────────────────────────────────── l'algo (chemin du bilan public)
def algo_plus25(doc: dict, reglages: dict, modele: str, recalage: dict | None = None, retenus=(),
                saisons_rejeu=None) -> tuple[dict, list[dict]]:
    """{(s, dom, ext): p plus2.5} et les lignes du rejeu, par etude_modele_foot.rejouer (le chemin du bilan public)."""
    P, L = algo_previsions(doc, reglages, modele, recalage, retenus, saisons_rejeu)
    return {k: float(l["p"]["plus"][2.5]) for k, l in P.items()}, L


def proba_algo(l: dict, critere: str):
    """1103 : la prévision de l'algo pour un critère (tuple (p1, pN, p2) pour le 1N2)."""
    if critere == "1n2":
        return tuple(float(l["p"][o]) for o in "1N2")
    if critere == "btts":
        return float(l["p"]["btts"])
    return float(l["p"]["plus"][SEUIL[critere]])


def issue_match(m: dict, critere: str):
    """1103 : l'issue réelle (0/1, ou l'indice 0/1/2 de 1/N/2)."""
    if critere == "1n2":
        return 0 if m["bd"] > m["be"] else (1 if m["bd"] == m["be"] else 2)
    if critere == "btts":
        return int(m["bd"] > 0 and m["be"] > 0)
    return int(m["tot"] > SEUIL[critere])


def algo_previsions(doc: dict, reglages: dict, modele: str, recalage: dict | None = None, retenus=(),
                    saisons_rejeu=None, div: str | None = None) -> tuple[dict, list[dict]]:
    """{(s, dom, ext): ligne du rejeu} et les lignes, par le chemin du bilan public.
    1103 : même code que l'algo_plus25 de 1102, la ligne entière est rendue (1N2, buts, les deux marquent).
    1108 (21/12/2026, Lucas : « une seule source de vérité ») : le chemin du bilan public est désormais le rejeu de la
    chaîne de production (foot/chaine_foot.rejouer) : mêmes ajustements que les % publiés, a priori des relégués de
    Ligue 1 en Ligue 2 compris (956 A) ; ailleurs, exactement etude_modele_foot.rejouer comme avant. div = le
    championnat (par défaut celui du document) ; les noms des équipes viennent des lignes du rejeu."""
    w = reglages["w_C"] if modele == "C" else 0.0
    ch = MO.Championnat(doc)
    reg = {"xi": reglages["xi"], "pen": reglages["pen"], "delta": reglages["delta"], "w": w}
    L = CF.rejouer(div or doc.get("div", ""), ch, list(saisons_rejeu or E5.JUGEMENT), reg)
    if recalage is not None:
        L = [RC.recaler(l, recalage, set(retenus)) for l in L]
    out = {}
    for l in L:
        out[(l["s"], l["dom"], l["ext"])] = l
    return out, L


# ───────────────────────────────────────────────────────────────────────────── mesures
def brier(p, o) -> float:
    p, o = np.asarray(p, float), np.asarray(o, float)
    return float(np.mean((p - o) ** 2))


def log_loss(p, o) -> float:
    p, o = np.clip(np.asarray(p, float), EPS, 1 - EPS), np.asarray(o, float)
    return float(np.mean(-(o * np.log(p) + (1 - o) * np.log(1 - p))))


def bootstrap_apparie(pa, pb, o, n=N_BOOT, graine=GRAINE) -> dict:
    """Différence de Brier a − b, IC95 par bootstrap apparié (les mêmes matchs tirés pour les deux sources)."""
    pa, pb, o = (np.asarray(x, float) for x in (pa, pb, o))
    d = (pa - o) ** 2 - (pb - o) ** 2
    return bootstrap_ecarts(d, n, graine)


def bootstrap_ecarts(d, n=N_BOOT, graine=GRAINE) -> dict:
    """1103 : moyenne d'un écart par match (Brier multiclasse, réussite…) et IC95 par bootstrap apparié
    (le cœur de bootstrap_apparie, inchangé : mêmes tirages pour une même graine)."""
    d = np.asarray(d, float)
    rng = np.random.default_rng(graine)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = d[idx].mean(axis=1)
    return {"diff": round(float(d.mean()), 5), "ic95": [round(float(np.percentile(m, 2.5)), 5),
                                                       round(float(np.percentile(m, 97.5)), 5)],
            "part_tirages_a_pire": round(float(np.mean(m > 0)), 4), "n": int(len(d))}


def brier_1n2_match(P, r) -> np.ndarray:
    """1103 : Brier multiclasse par match, Σ_{1,N,2}(p − o)² (P : n × 3, r : indice de l'issue 0/1/2)."""
    P = np.asarray(P, float)
    O = np.zeros_like(P)
    O[np.arange(len(P)), np.asarray(r, int)] = 1.0
    return ((P - O) ** 2).sum(axis=1)


def brier_1n2(P, r) -> float:
    return float(np.mean(brier_1n2_match(P, r)))


def log_loss_1n2(P, r) -> float:
    """1103 : log loss multiclasse, moyenne de −ln p(issue réelle)."""
    P = np.asarray(P, float)
    return float(np.mean(-np.log(np.clip(P[np.arange(len(P)), np.asarray(r, int)], EPS, 1))))


def reussite_1n2(P, r) -> np.ndarray:
    """1103 : 1 si l'issue la plus probable est l'issue réelle (égalité : la première, 1 puis N puis 2)."""
    return (np.argmax(np.asarray(P, float), axis=1) == np.asarray(r, int)).astype(float)


def ecart_calibration(cal: list[dict]) -> float | None:
    """1103 : calibration résumée — écart moyen pondéré |prévu − observé| des tranches, en points."""
    n = sum(t["n"] for t in cal)
    return round(sum(t["n"] * abs(t["prevu"] - t["observe"]) for t in cal) / n, 2) if n else None


def calibration(p, o) -> list[dict]:
    t = {}
    for x, y in zip(p, o):
        k = min(int(x * 10), 9)
        v = t.setdefault(k, [0, 0.0, 0])
        v[0] += 1
        v[1] += x
        v[2] += y
    return [{"tranche": f"{10 * k}-{10 * k + 10}", "n": v[0], "prevu": round(100 * v[1] / v[0], 1),
             "observe": round(100 * v[2] / v[0], 1)} for k, v in sorted(t.items())]


def simulation(p, o_plus, o_moins, issues) -> dict:
    """Pour information : une unité si p × cote > 1 (plus), ou (1 − p) × cote > 1 (moins). Jamais une validation."""
    res = {}
    for cote_cote in ("plus", "moins", "total"):
        res[cote_cote] = {"signaux": 0, "reussites": 0, "solde": 0.0}
    for x, a, b, y in zip(p, o_plus, o_moins, issues):
        for cote_cote, prob, cote, gagne in (("plus", x, a, y), ("moins", 1 - x, b, not y)):
            if prob * cote > 1:
                for k in (cote_cote, "total"):
                    r = res[k]
                    r["signaux"] += 1
                    r["reussites"] += int(bool(gagne))
                    r["solde"] += (cote - 1) if gagne else -1.0
    for r in res.values():
        r["solde"] = round(r["solde"], 2)
        r["roi_pct"] = round(100 * r["solde"] / r["signaux"], 1) if r["signaux"] else None
    return res


# ───────────────────────────────────────────────────────────────────────────── l'étude
def _bloc(lignes: list[dict], sources: list[str], references: list[str]) -> dict:
    if not lignes:
        return {"n": 0, "sources": {}, "differences": {}}
    o = [l["o"] for l in lignes]
    b = {"n": len(lignes), "taux_reel_pct": round(100 * float(np.mean(o)), 1) if lignes else None, "sources": {}}
    for s in sources:
        ps = [l[s] for l in lignes]
        b["sources"][s] = {"brier": round(brier(ps, o), 4), "log_loss": round(log_loss(ps, o), 4),
                           "prevu_moyen_pct": round(100 * float(np.mean(ps)), 1), "calibration": calibration(ps, o)}
    b["differences"] = {}
    for a in ("algo", "naif"):
        if a not in sources:
            continue
        for r in references:
            if r in sources:
                b["differences"][f"{a} - {r}"] = bootstrap_apparie([l[a] for l in lignes], [l[r] for l in lignes], o)
    if "algo" in sources and "naif" in sources:
        b["differences"]["algo - naif"] = bootstrap_apparie([l["algo"] for l in lignes], [l["naif"] for l in lignes], o)
    return b


def etudier(matchs: list[dict], algo: dict, naif: dict, clotures: dict, critere: str = "plus25",
            div: str | None = None) -> dict:
    """Le face-à-face d'un critère binaire (plus25 par défaut, exactement comme en 1102).
    1103 : critere (plus15, plus35, btts → pas de naïf, échantillons B seulement ; 1n2 → etudier_1n2) et div."""
    div = div or DIV
    if critere == "1n2":
        return etudier_1n2(matchs, algo, clotures, div)
    saisons = SAISONS
    p25 = critere == "plus25"
    lignes = []
    manques = {"algo": 0, "naif": 0, "B365C": 0, "PC": 0} if p25 else {"algo": 0, "B365C": 0, "PC": 0}
    for m in matchs:
        if m["s"] not in saisons:
            continue
        k = (m["s"], m["dom"], m["ext"])
        c = clotures.get((m["date"], m["dom"], m["ext"]), {})
        l = {"s": m["s"], "o": issue_match(m, critere), "algo": algo.get(k), "naif": naif.get(k) if p25 else None}
        for src in ("B365C", "PC", "AvgC", "BFEC"):
            if src in c:
                l[f"{src}_prop"] = sans_marge_prop(*c[src])
                if src in ("B365C", "PC"):
                    l[f"{src}_shin"] = sans_marge_shin(*c[src])[0]
        if "B365C" in c:
            l["cote_plus"], l["cote_moins"] = c["B365C"]
        for x in manques:
            if (l.get(x) if x in ("algo", "naif") else c.get(x)) is None:
                manques[x] += 1
        lignes.append(l)
    toutes = ["algo", "naif", "B365C_prop", "B365C_shin", "PC_prop", "PC_shin", "AvgC_prop", "BFEC_prop"]
    refs = ["B365C_prop", "B365C_shin", "PC_prop", "PC_shin"]
    # 1102 : A = son échantillon (naïf, algo et clôture du grand book) ; le book sharp manque sur une partie des matchs
    # (fichiers football-data), d'où les sous-échantillons « _pinnacle » où il existe.
    A = [l for l in lignes if all(l.get(s) is not None for s in ("algo", "naif", "B365C_prop"))]
    A_seul_b365 = [l for l in lignes if all(l.get(s) is not None for s in ("naif", "B365C_prop"))]
    B = [l for l in lignes if l.get("algo") is not None and l.get("B365C_prop") is not None]
    ensembles = {"A_son_echantillon": A, "A_pinnacle": [l for l in A if l.get("PC_prop") is not None],
                 "B_tous": B, "B_pinnacle": [l for l in B if l.get("PC_prop") is not None]}
    if not p25:                                            # 1103 : pas de naïf hors plus25 → échantillons B seuls
        ensembles = {k: v for k, v in ensembles.items() if k.startswith("B")}
    doc = {"paquet": PAQUET, "date": dt.date.today().isoformat(), "championnat": div, "saisons": list(saisons),
           "regle": __doc__.split("RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)", 1)[1].split("Usage :", 1)[0].strip(),
           "n_matchs": len(lignes), "manques": manques}
    if p25:
        doc["naif_sans_historique"] = sum(1 for l in lignes if l["naif"] is None)
    if p25 and div == "E0":                                # 1103 : le contrôle du compte X ne vaut que pour E0
        nv = [l["naif"] for l in A_seul_b365]
        ov = [l["o"] for l in A_seul_b365]
        bn = round(brier(nv, ov), 4) if nv else None
        doc["controle_compte_x"] = {
            "n_evalues": len(A_seul_b365), "brier_naif": bn,
            "brier_b365_prop": round(brier([l["B365C_prop"] for l in A_seul_b365], ov), 4) if nv else None,
            "cible": {"n": CIBLE_N, "brier_naif": CIBLE_BRIER, "brier_b365_prop": 0.2437},
            "ecart_n": len(A_seul_b365) - CIBLE_N,
            "ecart_brier": round(bn - CIBLE_BRIER, 4) if bn is not None else None,
            "naif_extremes_0_ou_1": sum(1 for x in nv if x in (0.0, 1.0))}
        doc["controle_compte_x"]["valide"] = bool(bn is not None and abs(len(A_seul_b365) - CIBLE_N) <= 5
                                                  and abs(bn - CIBLE_BRIER) <= 0.0010)
    for nom, ens in ensembles.items():
        # une source n'entre dans un échantillon que si elle existe sur TOUS ses matchs (comparaison appariée)
        srcs = [s for s in toutes if ens and all(l.get(s) is not None for l in ens)
                and not (nom.startswith("B") and s == "naif")]
        doc[nom] = _bloc(ens, srcs, refs)
        doc[nom]["par_saison"] = {s: _bloc([l for l in ens if l["s"] == s], srcs, refs) for s in saisons}
    if not p25:
        # 1103 : l'algo seul sur tous ses matchs (utile quand aucune clôture n'existe pour ce critère)
        al = [l for l in lignes if l["algo"] is not None]
        doc["algo_seul"] = {"n": len(al), "brier": round(brier([l["algo"] for l in al], [l["o"] for l in al]), 4)
                            if al else None}
        return doc
    sim = {"avertissement": "Pour information seulement : parier au prix de clôture donne une CLV nulle par "
                            "construction ; seule la CLV valide un pari. Aucun conseil.",
           "cotes": "B365C (clôture du grand book)"}
    for nom, ens, srcs in (("A", A, ("algo", "naif")), ("B", B, ("algo",))):
        for s in srcs:
            sim[f"{s}_{nom}"] = simulation([l[s] for l in ens], [l["cote_plus"] for l in ens],
                                           [l["cote_moins"] for l in ens], [bool(l["o"]) for l in ens])
    doc["simulation"] = sim
    return doc


def _bloc_1n2(lignes: list[dict], sources: list[str], references: list[str]) -> dict:
    """1103 : mesures 1N2 d'un échantillon — Brier multiclasse, log loss, taux de réussite, calibration (les trois
    issues mises ensemble, tranches de 10 points), écarts appariés algo − clôture."""
    if not lignes:
        return {"n": 0, "sources": {}, "differences": {}}
    r = [l["r"] for l in lignes]
    b = {"n": len(lignes), "issues_pct": {o: round(100 * float(np.mean([x == i for x in r])), 1)
                                          for i, o in enumerate("1N2")},
         "toujours_domicile_pct": round(100 * float(np.mean([x == 0 for x in r])), 1), "sources": {}}
    for s in sources:
        P = [l[s] for l in lignes]
        cal = calibration([p for q in P for p in q], [int(x == i) for x in r for i in range(3)])
        b["sources"][s] = {"brier": round(brier_1n2(P, r), 4), "log_loss": round(log_loss_1n2(P, r), 4),
                           "reussite_pct": round(100 * float(np.mean(reussite_1n2(P, r))), 1),
                           "calibration": cal, "ecart_calibration_pts": ecart_calibration(cal)}
    b["differences"] = {}
    if "algo" in sources:
        ba = brier_1n2_match([l["algo"] for l in lignes], r)
        for ref in references:
            if ref in sources:
                b["differences"][f"algo - {ref}"] = bootstrap_ecarts(ba - brier_1n2_match([l[ref] for l in lignes], r))
        ra = reussite_1n2([l["algo"] for l in lignes], r)
        b["reussite"] = {"algo - domicile": bootstrap_ecarts(ra - np.array([x == 0 for x in r], float))}
        if "B365C_prop" in sources:
            b["reussite"]["algo - B365C_prop"] = bootstrap_ecarts(ra - reussite_1n2([l["B365C_prop"] for l in lignes], r))
    return b


def etudier_1n2(matchs: list[dict], algo: dict, clotures: dict, div: str) -> dict:
    """1103 : le face-à-face 1N2 (algo contre clôtures sans marge à trois issues), échantillons B et B_pinnacle."""
    saisons = SAISONS
    lignes, manques = [], {"algo": 0, "B365C": 0, "PC": 0}
    for m in matchs:
        if m["s"] not in saisons:
            continue
        k = (m["s"], m["dom"], m["ext"])
        c = clotures.get((m["date"], m["dom"], m["ext"]), {})
        l = {"s": m["s"], "r": issue_match(m, "1n2"), "algo": algo.get(k)}
        for src in ("B365C", "PC", "AvgC", "BFEC"):
            if src in c:
                l[f"{src}_prop"] = sans_marge_prop_n(c[src])
                if src in ("B365C", "PC"):
                    l[f"{src}_shin"] = sans_marge_shin_n(c[src])[0]
        for x in manques:
            if (l.get(x) if x == "algo" else c.get(x)) is None:
                manques[x] += 1
        lignes.append(l)
    toutes = ["algo", "B365C_prop", "B365C_shin", "PC_prop", "PC_shin", "AvgC_prop", "BFEC_prop"]
    refs = ["B365C_prop", "B365C_shin", "PC_prop", "PC_shin"]
    B = [l for l in lignes if l.get("algo") is not None and l.get("B365C_prop") is not None]
    ensembles = {"B_tous": B, "B_pinnacle": [l for l in B if l.get("PC_prop") is not None]}
    doc = {"paquet": PAQUET_SERIE, "date": dt.date.today().isoformat(), "championnat": div, "critere": "1n2",
           "saisons": list(saisons), "n_matchs": len(lignes), "manques": manques}
    for nom, ens in ensembles.items():
        srcs = [s for s in toutes if ens and all(l.get(s) is not None for l in ens)]
        doc[nom] = _bloc_1n2(ens, srcs, refs)
        doc[nom]["par_saison"] = {s: _bloc_1n2([l for l in ens if l["s"] == s], srcs, refs) for s in saisons}
    return doc


# ───────────────────────────────────────────────────────────────────────────── rapport texte
def texte(doc: dict, entete: dict) -> str:
    crit = doc.get("critere", "plus25")                    # 1103 : autres critères et championnats
    if crit == "1n2":
        return texte_1n2(doc, entete)
    nom_ch = CO.DIVS.get(doc["championnat"], doc["championnat"])
    L = [f"FACE-À-FACE « {LIBELLES[crit]} » — {nom_ch} 2024-25 et 2025-26 (paquet {doc['paquet']}, {doc['date']})", ""]
    L.append(f"Colonnes de clôture trouvées : {', '.join(entete['colonnes']) or 'AUCUNE (football-data ne publie pas de clôture pour ce critère)'}")
    L.append(f"Contrôle de l'algo : Brier {entete.get('cle_bilan', 'plus2.5')} du rejeu 2022-26 = {entete['brier_rejeu_complet']} "
             f"(bilan public {entete.get('brier_bilan', BRIER_BILAN)}) sur {entete['n_rejeu_complet']} matchs")
    if "naif_sans_historique" in doc:
        L.append(f"Matchs : {doc['n_matchs']} ; naïf sans historique : {doc['naif_sans_historique']} ; manques : {doc['manques']}")
    else:
        L.append(f"Matchs : {doc['n_matchs']} ; manques : {doc['manques']}")
    c = doc.get("controle_compte_x")
    if c:
        L.append(f"Compte X : {c['n_evalues']} évalués (cible {CIBLE_N}, écart {c['ecart_n']:+d}), Brier naïf "
                 f"{c['brier_naif']} (cible {CIBLE_BRIER}, écart {c['ecart_brier']:+.4f}), Brier B365C prop "
                 f"{c['brier_b365_prop']} (cible 0.2437) → échantillon {'VALIDÉ' if c['valide'] else 'NON validé'}")
    if "algo_seul" in doc:
        L.append(f"Algo seul (tous ses matchs) : n = {doc['algo_seul']['n']}, Brier {doc['algo_seul']['brier']}")
    for nom in ("A_son_echantillon", "A_pinnacle", "B_tous", "B_pinnacle"):
        if nom not in doc:
            continue
        b = doc[nom]
        if not b["n"]:
            L += ["", f"== {nom} : n = 0 (aucun match avec l'algo et une clôture)"]
            continue
        L += ["", f"== {nom} : n = {b['n']}, taux réel {b['taux_reel_pct']} %"]
        for s, v in b["sources"].items():
            L.append(f"  {s:<11} Brier {v['brier']:.4f}  log loss {v['log_loss']:.4f}  prévu moyen {v['prevu_moyen_pct']} %")
        for k, v in b["differences"].items():
            L.append(f"  {k:<22} {v['diff']:+.5f}  IC95 [{v['ic95'][0]:+.5f} ; {v['ic95'][1]:+.5f}]  "
                     f"(tirages où a est pire : {100 * v['part_tirages_a_pire']:.1f} %)")
        for s in ("algo", "naif", "B365C_prop", "PC_prop"):
            if s in b["sources"]:
                L.append(f"  calibration {s} : " + " | ".join(
                    f"{t['tranche']} n={t['n']} prévu {t['prevu']} obs {t['observe']}" for t in b["sources"][s]["calibration"]))
        for sa, bs in b["par_saison"].items():
            if not bs["n"]:
                continue
            L.append(f"  saison {sa} (n = {bs['n']}) : " + " ; ".join(
                f"{s} {v['brier']:.4f}" for s, v in bs["sources"].items()))
            for k in ("algo - B365C_prop", "algo - PC_prop", "naif - B365C_prop"):
                if k in bs["differences"]:
                    v = bs["differences"][k]
                    L.append(f"      {k} {v['diff']:+.5f} IC95 [{v['ic95'][0]:+.5f} ; {v['ic95'][1]:+.5f}]")
    if "simulation" not in doc:
        return "\n".join(L) + "\n"
    L += ["", "== Simulation (POUR INFO, pas une validation ; CLV nulle au prix de clôture ; aucun conseil)"]
    def roi(r):
        return "—" if r["roi_pct"] is None else f"{r['roi_pct']:+.1f} %"

    for k, v in doc["simulation"].items():
        if isinstance(v, dict):
            L.append(f"  {k} : " + " | ".join(
                f"{c_} {r['signaux']} signaux, {r['reussites']} réussites, solde {r['solde']:+.2f} u, ROI {roi(r)}"
                for c_, r in v.items()))
    return "\n".join(L) + "\n"


def texte_1n2(doc: dict, entete: dict) -> str:
    """1103 : rapport texte du face-à-face 1N2 (privé : noms de book)."""
    nom_ch = CO.DIVS.get(doc["championnat"], doc["championnat"])
    L = [f"FACE-À-FACE « {LIBELLES['1n2']} » — {nom_ch} 2024-25 et 2025-26 (paquet {doc['paquet']}, {doc['date']})", ""]
    L.append(f"Colonnes de clôture trouvées : {', '.join(entete['colonnes']) or 'AUCUNE'}")
    L.append(f"Contrôle de l'algo : Brier 1n2 du rejeu 2022-26 = {entete['brier_rejeu_complet']} "
             f"(bilan public {entete.get('brier_bilan')}) sur {entete['n_rejeu_complet']} matchs")
    L.append(f"Matchs : {doc['n_matchs']} ; manques : {doc['manques']}")
    for nom in ("B_tous", "B_pinnacle"):
        b = doc[nom]
        if not b["n"]:
            L += ["", f"== {nom} : n = 0"]
            continue
        L += ["", f"== {nom} : n = {b['n']}, issues réelles 1/N/2 = {b['issues_pct']} %"]
        for s, v in b["sources"].items():
            L.append(f"  {s:<11} Brier {v['brier']:.4f}  log loss {v['log_loss']:.4f}  réussite {v['reussite_pct']} %  "
                     f"écart de calibration {v['ecart_calibration_pts']} pts")
        L.append(f"  toujours domicile : réussite {b['toujours_domicile_pct']} %")
        for k, v in b["differences"].items():
            L.append(f"  {k:<22} {v['diff']:+.5f}  IC95 [{v['ic95'][0]:+.5f} ; {v['ic95'][1]:+.5f}]  "
                     f"(tirages où a est pire : {100 * v['part_tirages_a_pire']:.1f} %)")
        for k, v in b.get("reussite", {}).items():
            L.append(f"  réussite {k:<18} {100 * v['diff']:+.1f} pts  IC95 [{100 * v['ic95'][0]:+.1f} ; "
                     f"{100 * v['ic95'][1]:+.1f}]")
        for s in ("algo", "B365C_prop", "PC_prop"):
            if s in b["sources"]:
                L.append(f"  calibration {s} : " + " | ".join(
                    f"{t['tranche']} n={t['n']} prévu {t['prevu']} obs {t['observe']}" for t in b["sources"][s]["calibration"]))
        for sa, bs in b["par_saison"].items():
            if not bs["n"]:
                continue
            L.append(f"  saison {sa} (n = {bs['n']}) : " + " ; ".join(
                f"{s} {v['brier']:.4f}" for s, v in bs["sources"].items()))
            for k in ("algo - B365C_prop", "algo - PC_prop"):
                if k in bs["differences"]:
                    v = bs["differences"][k]
                    L.append(f"      {k} {v['diff']:+.5f} IC95 [{v['ic95'][0]:+.5f} ; {v['ic95'][1]:+.5f}]")
    return "\n".join(L) + "\n"


def vers_coffre(chemins: dict) -> int:
    """Rapport au coffre R2 PRIVÉ (jamais dans le dépôt public : il contient des cotes et des noms de book)."""
    try:
        import r2_io
        c = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        c = None
    if c is None:
        print("::warning::coffre R2 absent : rapport non envoyé")
        return 0
    n = 0
    for cle, (p, typ) in chemins.items():
        try:
            with open(p, "rb") as f:
                c.put(cle, f.read(), content_type=typ)
            n += 1
        except Exception:  # noqa: BLE001
            print("::warning::un fichier de l'étude n'a pas pu être envoyé au coffre")
    print(f"{n} fichier(s) au coffre privé")
    return n


def _hors_depot(chemin: str) -> bool:
    a, r = os.path.realpath(chemin), os.path.realpath(RACINE)
    return os.path.commonpath([a, r]) != r


# ───────────────────────────────────────────────────────────────────────────── 1103 : analyse d'un critère
def contexte_div(div: str) -> dict:
    """1103 : tout ce qui ne dépend que du championnat — réglages, rejeu de l'algo (une seule fois), matchs, bilan."""
    e5 = json.load(open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8"))["championnats"][div]
    e6 = json.load(open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8"))["championnats"][div]
    bp = os.path.join(ICI, "bilan_historique_foot.json")
    bilan = json.load(open(bp, encoding="utf-8"))["championnats"].get(div, {}) if os.path.exists(bp) else {}
    doc_brut = CO.charger(div)
    manquantes = [s for s in SAISONS if len(doc_brut["saisons"].get(s, [])) == 0]
    if manquantes:
        raise SystemExit(f"::error::saisons absentes de foot/brut : {manquantes}")
    rc = {"alpha": e6["recalage"]["alpha"], "binaires": e6["recalage"]["binaires"]}
    P, L = algo_previsions(doc_brut, e5["reglages"], e5["modele_retenu"], rc, e6["recalage_retenu"], div=div)   # 1108
    return {"div": div, "e5": e5, "e6": e6, "bilan": bilan, "P": P, "L": L, "matchs": matchs_du_doc(doc_brut),
            "publiables": list(bilan.get("publiables", e6.get("publiables", [])))}


def analyser(ctx: dict, critere: str, textes: dict, defaut: bool = False) -> tuple[dict, dict]:
    """1103 : le face-à-face d'un critère dans un championnat ; textes = {saison: fichier football-data}.
    defaut = E0 plus25 lancé sans option : document identique à celui de 1102."""
    div, e5, e6, L = ctx["div"], ctx["e5"], ctx["e6"], ctx["L"]
    algo = {k: proba_algo(l, critere) for k, l in ctx["P"].items()}
    naif = naif_dcracks(ctx["matchs"]) if critere == "plus25" else {}
    clotures, colonnes = {}, set()
    for s in SAISONS:
        colonnes |= set(colonnes_presentes(textes[s], critere))
        clotures.update(lire_clotures(textes[s], critere))
    doc = etudier(ctx["matchs"], algo, naif, clotures, critere, div)
    if critere == "1n2":
        b_complet = round(brier_1n2([proba_algo(l, "1n2") for l in L], ["1N2".index(l["r"]) for l in L]), 4)
        b_bilan = ctx["bilan"].get("brier_1n2")
    else:
        iss = [l["btts"] if critere == "btts" else l["tot"] > SEUIL[critere] for l in L]
        b_complet = round(brier([proba_algo(l, critere) for l in L], iss), 4)
        b_bilan = BRIER_BILAN if defaut else ctx["bilan"].get("marches", {}).get(CLE_BILAN[critere], {}).get("brier")
    entete = {"colonnes": sorted(colonnes), "brier_rejeu_complet": b_complet, "n_rejeu_complet": len(L),
              "recalage_plus25": "plus2.5" in e6["recalage_retenu"], "modele": e5["modele_retenu"],
              "reglages": e5["reglages"]}
    if defaut:
        doc["controle_algo"] = {**entete, "brier_bilan_public": BRIER_BILAN, "identique": b_complet == BRIER_BILAN}
        return doc, entete
    entete.update({"cle_bilan": CLE_BILAN[critere], "brier_bilan": b_bilan,
                   "recale": CLE_BILAN[critere] in e6["recalage_retenu"],
                   "a_priori_956": div in CF.pistes_956()})      # 1108 : a priori des relégués, comme la production
    doc.update({"paquet": PAQUET_SERIE, "critere": critere, "publie_par_l_algo": CLE_BILAN[critere] in ctx["publiables"],
                "regle": __doc__.split("RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)", 1)[1]
                .split("Usage 1103 :", 1)[0].replace("Usage : python foot/etude_face_a_face_plus25_foot.py --sortie "
                                                     "DOSSIER [--csv DOSSIER] [--coffre]", "").strip()})
    doc["controle_algo"] = {**entete, "brier_bilan_public": b_bilan,
                            "identique": b_bilan is not None and b_complet == b_bilan}
    return doc, entete


def ligne_recap(doc: dict, critere: str, publie: bool) -> dict:
    """1103 : une ligne du tableau récapitulatif (chiffre de tête : A pour plus25, B sinon ; clôture du grand book
    sans marge proportionnelle) ; noms de book seulement dans ce rapport privé, jamais sur les images."""
    div = doc["championnat"]
    ech = "A_son_echantillon" if critere == "plus25" else "B_tous"
    b = doc.get(ech, {"n": 0})
    row = {"div": div, "nom": CO.DIVS.get(div, div), "critere": critere, "publie": publie, "echantillon": ech,
           "n": b["n"], "sans_cloture": not b["n"]}
    if not b["n"]:
        row["algo_seul"] = doc.get("algo_seul")
        return row
    S, D = b["sources"], b["differences"]
    row["brier"] = {k: S[s]["brier"] for k, s in (("algo", "algo"), ("cloture_prop", "B365C_prop"),
                                                  ("cloture_shin", "B365C_shin"), ("naif", "naif")) if s in S}
    row["log_loss"] = {k: S[s]["log_loss"] for k, s in (("algo", "algo"), ("cloture_prop", "B365C_prop"),
                                                        ("naif", "naif")) if s in S}
    row["ecart_calibration_pts"] = {k: ecart_calibration(S[s]["calibration"]) for k, s in
                                    (("algo", "algo"), ("cloture_prop", "B365C_prop"), ("naif", "naif")) if s in S}
    row["diff"] = D["algo - B365C_prop"]
    row["diff_shin"] = D.get("algo - B365C_shin")
    if "naif - B365C_prop" in D:
        row["diff_naif"] = D["naif - B365C_prop"]
        row["diff_algo_naif"] = D.get("algo - naif")
    row["verdict"] = verdict(row["diff"]["ic95"])
    bp = doc.get(ech.replace("son_echantillon", "pinnacle").replace("tous", "pinnacle"), {"n": 0})
    if bp["n"] and "PC_prop" in bp["sources"]:
        row["sharp"] = {"n": bp["n"], "brier_algo": bp["sources"]["algo"]["brier"],
                        "brier_prop": bp["sources"]["PC_prop"]["brier"], "brier_shin": bp["sources"]["PC_shin"]["brier"],
                        "diff": bp["differences"]["algo - PC_prop"], "verdict": verdict(bp["differences"]["algo - PC_prop"]["ic95"])}
    if critere == "1n2":
        row["reussite_pct"] = {"algo": S["algo"]["reussite_pct"], "cloture_prop": S["B365C_prop"]["reussite_pct"],
                               "domicile": b["toujours_domicile_pct"]}
        row["diff_reussite"] = b["reussite"]["algo - B365C_prop"]
    if critere == "plus25" and doc.get("B_tous", {}).get("n"):
        bb = doc["B_tous"]
        row["B_tous"] = {"n": bb["n"], "brier_algo": bb["sources"]["algo"]["brier"],
                         "brier_prop": bb["sources"]["B365C_prop"]["brier"], "diff": bb["differences"]["algo - B365C_prop"],
                         "verdict": verdict(bb["differences"]["algo - B365C_prop"]["ic95"])}
    return row


def texte_recap(recap: dict) -> str:
    """1103 : le tableau récapitulatif (privé)."""
    def f4(v):
        return "—" if v is None else f"{v:.4f}"

    L = [f"SÉRIE « l'algo face aux cotes de clôture » — 7 championnats, 2024-25 et 2025-26 (paquet {PAQUET_SERIE}, "
         f"{recap['date']})", "Clôture = grand book sans marge (prop / Shin) ; sharp = book sharp sans marge (prop), sur "
         "ses matchs ; écart = Brier algo − clôture prop (négatif = algo meilleur), IC95 bootstrap apparié 2 000.", ""]
    for r in recap["lignes"]:
        tete = f"{r['div']:<4} {r['critere']:<7} {'publié' if r['publie'] else 'NON publié':<10}"
        if r["sans_cloture"]:
            a = r.get("algo_seul") or {}
            L.append(f"{tete} aucune clôture dans les fichiers football-data (algo seul : n = {a.get('n')}, "
                     f"Brier {a.get('brier')})")
            continue
        B, d = r["brier"], r["diff"]
        t = (f"{tete} n={r['n']:<4} algo {f4(B['algo'])} clôt {f4(B['cloture_prop'])}/{f4(B.get('cloture_shin'))} "
             f"écart {d['diff']:+.4f} [{d['ic95'][0]:+.4f} ; {d['ic95'][1]:+.4f}] → {VERDICTS[r['verdict']]}")
        if "naif" in B:
            t += f" | naïf {f4(B['naif'])}"
        if r.get("sharp"):
            sh = r["sharp"]
            t += (f" | sharp n={sh['n']} algo {f4(sh['brier_algo'])} sharp {f4(sh['brier_prop'])} écart "
                  f"{sh['diff']['diff']:+.4f} [{sh['diff']['ic95'][0]:+.4f} ; {sh['diff']['ic95'][1]:+.4f}]")
        t += (f" | log loss algo {f4(r['log_loss']['algo'])} clôt {f4(r['log_loss']['cloture_prop'])}"
              f" | calib (pts) algo {r['ecart_calibration_pts']['algo']} clôt {r['ecart_calibration_pts']['cloture_prop']}")
        if "reussite_pct" in r:
            rp, dr = r["reussite_pct"], r["diff_reussite"]
            t += (f" | réussite algo {rp['algo']} % clôt {rp['cloture_prop']} % domicile {rp['domicile']} % "
                  f"(algo − clôt {100 * dr['diff']:+.1f} pts [{100 * dr['ic95'][0]:+.1f} ; {100 * dr['ic95'][1]:+.1f}])")
        if r.get("B_tous"):
            bt = r["B_tous"]
            t += (f" | B tous n={bt['n']} écart {bt['diff']['diff']:+.4f} [{bt['diff']['ic95'][0]:+.4f} ; "
                  f"{bt['diff']['ic95'][1]:+.4f}]")
        L.append(t)
    if recap.get("non_publies"):
        L += ["", "Critères non publiés par l'algo (non étudiés) : " + ", ".join(recap["non_publies"])]
    return "\n".join(L) + "\n"


# ───────────────────────────────────────────────────────────────────────────── 1103 : images 1080 × 1080 pour X
# Même style que le face-à-face publié (paquet 1102) : fond #191919, panneau #222222, algo #338ced, clôture en gris,
# modèle simple #e8704a, police Inter. JAMAIS de nom de book sur une image : « Cotes de clôture (sans marge) ».
FOND, PANNEAU, TXT, SUB, GRILLE = "#191919", "#222222", "#f2f2f2", "#a6a6a6", "#3a3a3a"
C_ALGO, C_NAIF, C_CLOT = "#338ced", "#e8704a", "#9a9a9a"
NOM_CLOT = "Cotes de clôture (sans marge)"
NOM_NAIF = "Modèle « 10 derniers matchs »"
DATE_CALCUL = "21/12/2026"


def _fr(v: float, nd: int = 4, signe: bool = False) -> str:
    """Nombre à la française (virgule, vrai signe moins)."""
    t = f"{v:+.{nd}f}" if signe else f"{v:.{nd}f}"
    return t.replace(".", ",").replace("-", "−")


def phrase_ecart(d: dict, n: int) -> str:
    """1103 : la ligne d'écart d'une image (sans nom de book)."""
    return (f"Écart algo − clôture : {_fr(d['diff'], 4, True)} (IC95 {_fr(d['ic95'][0], 4, True)} à "
            f"{_fr(d['ic95'][1], 4, True)}) · {n} matchs")


def titre_image(nom: str, verdicts: list[str]) -> str:
    """1103 : titre honnête et automatique d'une image de championnat."""
    if verdicts and all(v == verdicts[0] for v in verdicts):
        return f"{nom} : l'algo {VERDICTS[verdicts[0]]}"
    return f"{nom} : l'algo face aux cotes de clôture"


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    for f in fm.findSystemFonts():
        if "Inter" in os.path.basename(f) and "Display" not in os.path.basename(f):
            try:
                fm.fontManager.addfont(f)
            except Exception:  # noqa: BLE001
                pass
    noms = {f.name for f in fm.fontManager.ttflist}
    plt.rcParams["font.family"] = "Inter" if "Inter" in noms else "DejaVu Sans"
    return matplotlib, plt


def _ajuste(fig, x, y, s, taille, largeur=0.88, **kw):
    """Texte de figure réduit jusqu'à tenir dans la largeur (aucun texte coupé)."""
    t = fig.text(x, y, s, fontsize=taille, **kw)
    rd = fig.canvas.get_renderer()
    while t.get_window_extent(rd).width > largeur * fig.bbox.width and taille > 8:
        taille -= 0.5
        t.set_fontsize(taille)
    return t


def _panneau(fig, y0, y1):
    from matplotlib.patches import FancyBboxPatch
    fig.patches.append(FancyBboxPatch((0.04, y0), 0.92, y1 - y0, boxstyle="round,pad=0,rounding_size=0.012",
                                      transform=fig.transFigure, facecolor=PANNEAU, edgecolor="none", zorder=-10))


def _barres(matplotlib, fig, rect, noms, vals, cols, fmt, xlim, ticks, fmt_tick=None):
    ax = fig.add_axes(rect, facecolor=PANNEAU)
    y = list(range(len(vals)))[::-1]
    ax.barh(y, vals, color=cols, height=0.34)
    ax.set_xlim(*xlim)
    ax.set_xticks(ticks)
    ax.set_yticks([])
    ax.set_ylim(-0.35, len(vals) - 1 + 0.75)
    for yi, nm in zip(y, noms):
        ax.text(xlim[0] + (xlim[1] - xlim[0]) * 0.005, yi + 0.42, nm, color=TXT, fontsize=13.5, va="center")
    for yi, v in zip(y, vals):
        ax.text(v + (xlim[1] - xlim[0]) * 0.015, yi, fmt(v), va="center", color=TXT, fontsize=16, weight="bold")
    ax.tick_params(axis="x", colors=SUB, labelsize=11)
    ax.tick_params(axis="y", length=0)
    ft = fmt_tick or fmt
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: ft(v) if v else "0"))
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(axis="x", color=GRILLE, lw=0.8)
    ax.set_axisbelow(True)
    return ax


def _bornes_brier(vals):
    lo = math.floor((min(vals) - 0.012) * 100) / 100
    hi = max(vals) + (max(vals) - lo) * 0.22
    pas = 0.01 if hi - lo <= 0.06 else 0.02
    ticks = [round(lo + i * pas, 2) for i in range(int((hi - lo) / pas) + 1)]
    return (lo, hi), ticks


def _pied(fig, ligne):
    _ajuste(fig, 0.06, 0.058, ligne, 11, color=SUB)
    fig.text(0.06, 0.022, "GAMESETALGO.COM", color=C_ALGO, fontsize=18, weight="bold")


def image_championnat(rows: dict, chemin: str) -> str:
    """1103 : une image 1080 × 1080 par championnat — plus25 (avec le modèle simple) et 1N2 (avec la réussite)."""
    matplotlib, plt = _plt()
    p25, r12 = rows.get("plus25"), rows.get("1n2")
    nom = (p25 or r12)["nom"]
    fig = plt.figure(figsize=(10.8, 10.8), dpi=100, facecolor=FOND)
    verdicts = [r["verdict"] for r in (p25, r12) if r and not r["sans_cloture"]]
    _ajuste(fig, 0.06, 0.945, titre_image(nom, verdicts), 27, color=TXT, weight="bold")
    _ajuste(fig, 0.06, 0.905, "2024-25 et 2025-26 · erreur de prévision (Brier, plus bas = meilleur)", 15, color=SUB)
    fmt4 = lambda v: _fr(v, 4)  # noqa: E731
    fmt2 = lambda v: _fr(v, 2)  # noqa: E731
    # ── plus de 2,5 buts : algo, clôture, modèle simple, sur les MÊMES matchs
    _panneau(fig, 0.535, 0.878)
    if p25 and not p25["sans_cloture"]:
        _ajuste(fig, 0.07, 0.838, f"Plus de 2,5 buts : {VERDICTS[p25['verdict']]}", 19, largeur=0.86,
                color=TXT, weight="bold")
        B = p25["brier"]
        noms, vals, cols = [NOM_NAIF, "Game Set Algo", NOM_CLOT], [B["naif"], B["algo"], B["cloture_prop"]], \
            [C_NAIF, C_ALGO, C_CLOT]
        xl, tk = _bornes_brier(vals)
        _barres(matplotlib, fig, [0.07, 0.645, 0.86, 0.172], noms, vals, cols, fmt4, xl, tk, fmt2)
        _ajuste(fig, 0.07, 0.588, phrase_ecart(p25["diff"], p25["n"]), 13.5, largeur=0.86, color=TXT)
        note = ("Mêmes matchs pour les trois." if p25["publie"] else
                "Mêmes matchs pour les trois. Pronostic non publié sur le site dans ce championnat.")
        _ajuste(fig, 0.07, 0.553, note, 12, largeur=0.86, color=SUB)
    # ── victoire / nul / défaite
    _panneau(fig, 0.088, 0.515)
    if r12 and not r12["sans_cloture"]:
        _ajuste(fig, 0.07, 0.475, f"Victoire / nul / défaite : {VERDICTS[r12['verdict']]}", 19, largeur=0.86,
                color=TXT, weight="bold")
        B = r12["brier"]
        vals = [B["algo"], B["cloture_prop"]]
        xl, tk = _bornes_brier(vals)
        _barres(matplotlib, fig, [0.07, 0.355, 0.86, 0.100], ["Game Set Algo", NOM_CLOT], vals, [C_ALGO, C_CLOT],
                fmt4, xl, tk, fmt2)
        _ajuste(fig, 0.07, 0.303, phrase_ecart(r12["diff"], r12["n"]), 13.5, largeur=0.86, color=TXT)
        _ajuste(fig, 0.07, 0.265, "Résultat trouvé (issue jugée la plus probable)", 15, largeur=0.86, color=TXT,
                weight="bold")
        rp = r12["reussite_pct"]
        _barres(matplotlib, fig, [0.07, 0.122, 0.86, 0.125], ["Game Set Algo", NOM_CLOT, "« Toujours l'équipe à domicile »"],
                [rp["algo"], rp["cloture_prop"], rp["domicile"]], [C_ALGO, C_CLOT, C_NAIF],
                lambda v: f"{v:.1f} %".replace(".", ","), (0, 100), [0, 25, 50, 75, 100], lambda v: f"{v:.0f} %")
    _pied(fig, f"Brier : 0 = parfait. Données Football-Data, calcul Game Set Algo, {DATE_CALCUL}. Aucun conseil de pari.")
    fig.savefig(chemin, facecolor=FOND)
    plt.close(fig)
    return chemin


def image_synthese(recap: dict, chemin: str) -> str:
    """1103 : l'image « 7 championnats » — écart algo − clôture et IC95 par championnat, ligne 0."""
    matplotlib, plt = _plt()
    fig = plt.figure(figsize=(10.8, 10.8), dpi=100, facecolor=FOND)
    _ajuste(fig, 0.06, 0.945, "7 championnats : l'algo face aux cotes de clôture", 27, color=TXT, weight="bold")
    _ajuste(fig, 0.06, 0.905, "Écart d'erreur de prévision (Brier) algo − clôture, intervalle à 95 % · 2024-25 et 2025-26",
            15, color=SUB)
    couleur = {"meilleur": C_ALGO, "niveau": TXT, "dessous": C_NAIF}
    court = {"meilleur": "meilleur", "niveau": "au niveau", "dessous": "en dessous"}
    for (y0, y1), crit in (((0.515, 0.878), "plus25"), ((0.112, 0.475), "1n2")):
        rows = [r for r in recap["lignes"] if r["critere"] == crit and not r["sans_cloture"]]
        _panneau(fig, y0, y1)
        compte = {v: sum(r["verdict"] == v for r in rows) for v in ("meilleur", "niveau", "dessous")}
        resume = " · ".join(f"{compte[v]} {court[v]}" for v in ("meilleur", "niveau", "dessous") if compte[v])
        _ajuste(fig, 0.07, y1 - 0.042, f"{TITRES_IMAGE[crit]} : {resume}", 19, largeur=0.86, color=TXT, weight="bold")
        ax = fig.add_axes([0.33, y0 + 0.075, 0.45, y1 - y0 - 0.14], facecolor=PANNEAU)
        ys = list(range(len(rows)))[::-1]
        bas = min([0.0] + [r["diff"]["ic95"][0] for r in rows])
        haut = max([0.0] + [r["diff"]["ic95"][1] for r in rows])
        marge = max(haut - bas, 0.002) * 0.12
        ax.set_xlim(bas - marge, haut + marge)               # les limites AVANT de placer les noms (aucun décalage)
        ax.set_ylim(-0.6, len(rows) - 0.4)
        for yi, r in zip(ys, rows):
            d, c = r["diff"], couleur[r["verdict"]]
            ax.plot(d["ic95"], [yi, yi], color=c, lw=3, solid_capstyle="round", zorder=3)
            ax.plot([d["diff"]], [yi], "o", color=c, ms=11, markeredgecolor=PANNEAU, markeredgewidth=2, zorder=4)
            yf = fig.transFigure.inverted().transform(ax.transData.transform((0, yi)))[1]
            fig.text(0.07, yf, f"{r['nom']} ({r['n']})", color=TXT, fontsize=14, va="center")
            fig.text(0.80, yf, court[r["verdict"]], color=c, fontsize=14, va="center", weight="bold")
        ax.axvline(0, color=SUB, lw=1.2, ls="--", zorder=2)
        ax.set_yticks([])
        ax.tick_params(axis="x", colors=SUB, labelsize=11)
        nd = 3 if haut - bas < 0.05 else 2
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p, nd=nd: _fr(v, nd, True) if v else "0"))
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.grid(axis="x", color=GRILLE, lw=0.6)
        ax.set_axisbelow(True)
        x0 = fig.transFigure.inverted().transform(ax.transData.transform((0, 0)))[0]
        fig.text(x0 - 0.01, y0 + 0.018, "← algo meilleur", color=SUB, fontsize=12, ha="right")
        fig.text(x0 + 0.01, y0 + 0.018, "clôture meilleure →", color=SUB, fontsize=12, ha="left")
    _pied(fig, f"Cotes de clôture sans marge. Données Football-Data, calcul Game Set Algo, {DATE_CALCUL}. "
               "Aucun conseil de pari.")
    fig.savefig(chemin, facecolor=FOND)
    plt.close(fig)
    return chemin


def rendre_images(recap: dict, dossier: str) -> list[str]:
    """1103 : les 8 images (une par championnat + la synthèse)."""
    os.makedirs(dossier, exist_ok=True)
    out = []
    for div in CHAMPIONNATS:
        rows = {r["critere"]: r for r in recap["lignes"] if r["div"] == div and r["critere"] in ("plus25", "1n2")}
        if rows:
            out.append(image_championnat(rows, os.path.join(dossier, f"face_a_face_{div}.png")))
    out.append(image_synthese(recap, os.path.join(dossier, "face_a_face_7_championnats.png")))
    return out


# ───────────────────────────────────────────────────────────────────────────── lancement
def _ecrire(sortie: str, nom: str, doc: dict, t: str) -> tuple[str, str]:
    pj, pt = os.path.join(sortie, f"{nom}.json"), os.path.join(sortie, f"{nom}.txt")
    with open(pj, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    with open(pt, "w", encoding="utf-8") as f:
        f.write(t)
    return pj, pt


def main(argv: list[str]) -> int:
    def opt(nom):
        return argv[argv.index(nom) + 1] if nom in argv and argv.index(nom) + 1 < len(argv) else None

    sortie, dossier_csv = opt("--sortie"), opt("--csv")
    if not sortie:
        raise SystemExit("::error::--sortie DOSSIER obligatoire (hors du dépôt)")
    if not _hors_depot(sortie):
        raise SystemExit("::error::--sortie doit être HORS du dépôt (rapport privé)")
    div, critere, images = opt("--championnat") or DIV, opt("--critere") or "plus25", opt("--images")
    if div not in CHAMPIONNATS or critere not in CRITERES:
        raise SystemExit(f"::error::--championnat parmi {CHAMPIONNATS}, --critere parmi {CRITERES}")
    if images and not _hors_depot(images):
        raise SystemExit("::error::--images doit être HORS du dépôt")
    os.makedirs(sortie, exist_ok=True)
    serie = "--serie" in argv
    if not serie and div == DIV and critere == "plus25":
        # 1102 : le lancement par défaut, inchangé (mêmes calculs, mêmes fichiers, mêmes clés au coffre)
        ctx = contexte_div(DIV)
        doc, entete = analyser(ctx, "plus25", {s: texte_saison(s, dossier_csv) for s in SAISONS}, defaut=True)
        t = texte(doc, entete)
        pj, pt = _ecrire(sortie, "face_a_face_plus25", doc, t)
        print(t)
        if "--coffre" in argv:
            vers_coffre({CLE_COFFRE: (pj, "application/json"), CLE_COFFRE_TXT: (pt, "text/plain; charset=utf-8")})
        return 0
    envois = {}
    if not serie:
        ctx = contexte_div(div)
        doc, entete = analyser(ctx, critere, {s: texte_saison(s, dossier_csv, div) for s in SAISONS})
        t = texte(doc, entete)
        nom = f"face_a_face_{critere}_{div}"
        pj, pt = _ecrire(sortie, nom, doc, t)
        print(t)
        envois = {f"prive/etudes/face_a_face/{nom}.json": (pj, "application/json"),
                  f"prive/etudes/face_a_face/{nom}.txt": (pt, "text/plain; charset=utf-8")}
    else:
        recap = {"paquet": PAQUET_SERIE, "date": dt.date.today().isoformat(), "saisons": list(SAISONS),
                 "lignes": [], "non_publies": []}
        for d in CHAMPIONNATS:
            ctx = contexte_div(d)
            textes = {s: texte_saison(s, dossier_csv, d) for s in SAISONS}
            for c in CRITERES:
                publie = CLE_BILAN[c] in ctx["publiables"]
                if c in ("plus15", "plus35", "btts") and not publie:
                    recap["non_publies"].append(f"{d} {c}")
                    continue
                doc, entete = analyser(ctx, c, textes)
                nom = f"face_a_face_{c}_{d}"
                pj, pt = _ecrire(sortie, nom, doc, texte(doc, entete))
                envois[f"prive/etudes/face_a_face/{nom}.json"] = (pj, "application/json")
                envois[f"prive/etudes/face_a_face/{nom}.txt"] = (pt, "text/plain; charset=utf-8")
                recap["lignes"].append(ligne_recap(doc, c, publie))
                print(f"::progres:: {d} {c}", flush=True)
        t = texte_recap(recap)
        pj, pt = _ecrire(sortie, "face_a_face_serie", recap, t)
        envois["prive/etudes/face_a_face/face_a_face_serie.json"] = (pj, "application/json")
        envois["prive/etudes/face_a_face/face_a_face_serie.txt"] = (pt, "text/plain; charset=utf-8")
        print(t)
        if images:
            for p in rendre_images(recap, images):
                envois[f"prive/etudes/face_a_face/images/{os.path.basename(p)}"] = (p, "image/png")
                print(f"image : {os.path.basename(p)}")
    if "--coffre" in argv:
        vers_coffre(envois)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
