#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/fiabilite_foot.py — paquet 960 : la note de fiabilité v2 d'un match de foot (fonctions de production).

La note v2 d'un match = à quel point, dans des matchs SEMBLABLES rejoués (saisons 2011-12 → 2021-22), le % annoncé
a collé au réel. Les paramètres gelés (table des écarts, lissage, pente) sont lus dans
foot/etude_fiabilite_foot.json, écrit par foot/etude_fiabilite_foot.py ; rien n'est appris ici.

Matchs semblables : même championnat, même tranche du % le plus haut, même sens du favori (domicile, nul, extérieur ;
oui / non pour un pronostic à deux issues), même contexte (début de saison ou non — moins de 6 matchs joués cette
saison par l'équipe la moins connue —, promu ou non).

Écart mesuré avec lissage, jamais de petite case seule : l'erreur moyenne (réussite du favori − % annoncé) d'une
case est ramenée vers celle de la case plus large, comme si K matchs de la case plus large y étaient ajoutés :
    championnat → tranche → tranche × sens → tranche × sens × contexte.
Note = 100 − PENTE × |erreur lissée en points|, bornée entre 0 et 100.

    note_v2(div, pronostic, p, joues_min, promu, params=None) -> int | None

Toutes les fonctions sont pures, sauf `parametres()` qui lit le JSON (une fois). Numpy inutile, pas de scipy.
"""
from __future__ import annotations

import json
import os

ICI = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(ICI, "etude_fiabilite_foot.json")

BORNES_TRANCHES = (40, 50, 60, 70)      # tranches du % le plus haut : < 40, 40-50, 50-60, 60-70, ≥ 70
JOUES_DEBUT = 6                         # début de saison : moins de 6 matchs joués par l'équipe la moins connue
K_LISSAGE = 250.0                       # force du lissage, en matchs
PENTE = 4.0                             # points de note perdus par point d'écart (comme la note v1)

_CACHE: dict = {}


def parametres(chemin: str | None = None) -> dict:
    """Les paramètres gelés de l'étude 960 ({} si le fichier manque ou est illisible)."""
    chemin = chemin or CHEMIN
    if chemin not in _CACHE:
        try:
            with open(chemin, encoding="utf-8") as f:
                _CACHE[chemin] = json.load(f)
        except (OSError, UnicodeError, json.JSONDecodeError):
            _CACHE[chemin] = {}
    return _CACHE[chemin]


def favori(p) -> tuple[float, str]:
    """(% le plus haut entre 0 et 1, sens du favori) d'un pronostic principal.

    p : {"1": .., "N": .., "2": ..} pour le 1N2, ou un nombre (probabilité du « oui ») pour un pronostic à deux
    issues (plus de x buts, les deux équipes marquent)."""
    if isinstance(p, dict):
        sens = max("1N2", key=lambda r: p[r])
        return float(p[sens]), sens
    p = float(p)
    return (p, "oui") if p >= 0.5 else (1 - p, "non")


def tranche(v: float) -> str:
    x = 100 * v
    bas = 0
    for b in BORNES_TRANCHES:
        if x < b:
            return f"{bas}-{b}"
        bas = b
    return f"{bas}-100"


def contexte(joues_min: int, promu: bool) -> str:
    return ("debut" if joues_min < JOUES_DEBUT else "lance") + ("+promu" if promu else "")


def cles(v: float, sens: str, joues_min: int, promu: bool) -> tuple[str, str, str]:
    """Les trois cases emboîtées d'un match : tranche, tranche × sens, tranche × sens × contexte."""
    t = tranche(v)
    return t, f"{t}|{sens}", f"{t}|{sens}|{contexte(joues_min, promu)}"


def construire_table(lignes: list[dict], k: float = K_LISSAGE) -> dict:
    """La table lissée d'un championnat.

    lignes : [{"v": % le plus haut (0-1), "sens": .., "ok": favori réussi, "joues_min": .., "promu": ..}, ...].
    Rend {"n": .., "championnat": erreur moyenne, "cases": {clé: [n, erreur lissée]}} (erreur = réussite − annoncé)."""
    n = len(lignes)
    m0 = sum((1.0 if l["ok"] else 0.0) - l["v"] for l in lignes) / n if n else 0.0
    sommes: dict[str, list] = {}
    for l in lignes:
        d = (1.0 if l["ok"] else 0.0) - l["v"]
        for c in cles(l["v"], l["sens"], l["joues_min"], l["promu"]):
            s = sommes.setdefault(c, [0, 0.0])
            s[0] += 1
            s[1] += d
    cases: dict[str, list] = {}
    for c in sorted(sommes, key=lambda x: x.count("|")):          # les cases larges d'abord
        parent = c.rsplit("|", 1)[0] if "|" in c else None
        base = cases[parent][1] if parent else m0
        nb, tot = sommes[c]
        cases[c] = [nb, (tot + k * base) / (nb + k)]
    return {"n": n, "championnat": round(m0, 5), "cases": {c: [x[0], round(x[1], 5)] for c, x in sorted(cases.items())}}


def erreur_lissee(table: dict, v: float, sens: str, joues_min: int, promu: bool) -> float:
    """Erreur attendue (réussite − annoncé, entre −1 et 1) : la case la plus fine connue, sinon la plus large."""
    cases = table.get("cases", {})
    for c in reversed(cles(v, sens, joues_min, promu)):
        if c in cases:
            return float(cases[c][1])
    return float(table.get("championnat", 0.0))


def note_depuis_table(table: dict, v: float, sens: str, joues_min: int, promu: bool, pente: float = PENTE) -> int:
    e = abs(100 * erreur_lissee(table, v, sens, joues_min, promu))
    return int(max(0, min(100, round(100 - pente * e))))


def note_v2(div: str, pronostic: str, p, joues_min: int, promu: bool, params: dict | None = None) -> int | None:
    """La note de fiabilité v2 (0-100) d'un match, ou None si elle ne s'applique pas.

    div        : code du championnat (« F1 », « E0 », ...).
    pronostic  : le pronostic principal publié du championnat (« 1n2 », « plus1.5 », ...).
    p          : son % — {"1": .., "N": .., "2": ..} pour le 1N2, sinon la probabilité du « oui ».
    joues_min  : matchs déjà joués cette saison par l'équipe la moins connue des deux.
    promu      : vrai si l'une des deux équipes est promue (ou nouvelle) dans le championnat.
    params     : le contenu de foot/etude_fiabilite_foot.json (lu sur disque si None).

    None quand la note v2 n'a pas été RETENUE dans ce championnat, ou quand le pronostic principal n'est plus
    celui de l'étude (retrait) : l'appelant garde alors la note v1."""
    params = parametres() if params is None else params
    c = (params.get("championnats") or {}).get(div)
    if not c or not c.get("retenue") or c.get("principal") != pronostic or p is None:
        return None
    v, sens = favori(p)
    gel = params.get("gel", {})
    return note_depuis_table(c["table"], v, sens, int(joues_min), bool(promu), float(gel.get("pente", PENTE)))
