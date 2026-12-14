#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/classements_foot.py — paquet 987 : classements, résultats, statistiques de compétition, buteurs, passeurs,
cartons et chronologie des matchs (Lucas, 14/12/2026 : « le plus complet possible, à l'image de TennisExplorer mais
pour le foot »). Des FAITS descriptifs, visibles par tous : rien ici n'entre dans un % de l'algo ni dans une étude.
Fonctions pures (aucun fichier lu ni écrit), sans numpy.

RÈGLE DU CLASSEMENT (écrite avant le code)
  3 points la victoire, 1 le nul, 0 la défaite. Départage, dans l'ordre : points, différence de buts, buts marqués,
  puis ordre alphabétique (pour un affichage stable). Les confrontations directes ne sont PAS appliquées et les
  pénalités de points (retraits décidés par une ligue) ne sont PAS connues de nos sources : le classement officiel
  peut différer d'un rang ; la page le dit en petit. Forme : les 5 derniers matchs, du plus ancien au plus récent
  (V, N, D). Saison : du 1er juillet au 30 juin ; un championnat d'été (année civile) : du 1er janvier au 31 décembre.
  Coupes d'Europe : classement unique de la phase de ligue (format à 36 équipes, depuis 2024-25) sur les matchs joués
  du 1er septembre au 31 janvier ; avant 2024-25 (phases de groupes), pas de classement unique.

JOUEURS : buteurs (buts marqués, penalties compris et comptés à part ; un but contre son camp n'est crédité à aucun
buteur), passeurs (quand le résumé ESPN du match donne la passe décisive), cartons jaunes et rouges ; classés par
total puis par nom. D'après les tableaux ESPN : un match sans chronologie ne compte pas, la page affiche le nombre de
matchs comptés.
"""
from __future__ import annotations

import datetime as dt

TOP_JOUEURS = 25
PHASE_DE_LIGUE_DEPUIS = 2024
NOTE_CLASSEMENT = {"fr": "Départage : points, différence de buts, buts marqués. Confrontations directes et pénalités de "
                         "points non prises en compte : le classement officiel peut différer.",
                   "en": "Tie-break: points, goal difference, goals scored. Head-to-head and points deductions are not "
                         "applied: the official table may differ."}


def debut_saison(jour: dt.date, ete: bool = False) -> str:
    if ete:
        return f"{jour.year}-01-01"
    return f"{jour.year if jour.month >= 7 else jour.year - 1}-07-01"


def lignes_saison(doc: dict, jour: dt.date, ete: bool = False) -> list:
    """Les matchs joués de la saison en cours d'un document de collecte_foot, triés par date."""
    debut = debut_saison(jour, ete)
    out = [r for lignes in (doc or {}).get("saisons", {}).values() for r in lignes
           if debut <= r[0] <= jour.isoformat() and r[4] is not None and r[5] is not None]
    out.sort(key=lambda r: (r[0], r[1] or "", r[2]))
    return out


def classement(matchs: list) -> list[dict]:
    """matchs = [(date, domicile, extérieur, buts dom, buts ext)] (ou des lignes de collecte_foot) → le classement
    [{"e", "j", "g", "n", "p", "bp", "bc", "diff", "pts", "forme"}], rang = position dans la liste."""
    t: dict = {}
    for m in sorted(((r[0], r[2], r[3], r[4], r[5]) if len(r) > 5 else tuple(r) for r in matchs), key=lambda m: m[0]):
        _, dom, ext, x, y = m
        if x is None or y is None:
            continue
        for e, gf, ga in ((dom, int(x), int(y)), (ext, int(y), int(x))):
            v = t.setdefault(e, {"e": e, "j": 0, "g": 0, "n": 0, "p": 0, "bp": 0, "bc": 0, "pts": 0, "f": []})
            v["j"] += 1
            v["bp"] += gf
            v["bc"] += ga
            r = "V" if gf > ga else ("N" if gf == ga else "D")
            v["g" if r == "V" else ("n" if r == "N" else "p")] += 1
            v["pts"] += 3 if r == "V" else (1 if r == "N" else 0)
            v["f"].append(r)
    out = []
    for v in t.values():
        out.append({"e": v["e"], "j": v["j"], "g": v["g"], "n": v["n"], "p": v["p"], "bp": v["bp"], "bc": v["bc"],
                    "diff": v["bp"] - v["bc"], "pts": v["pts"], "forme": "".join(v["f"][-5:])})
    out.sort(key=lambda v: (-v["pts"], -v["diff"], -v["bp"], v["e"]))
    return out


def stats_competition(matchs: list) -> dict:
    """Buts par match, % de victoires à domicile / nuls / victoires à l'extérieur, plus de 2,5 buts, les deux marquent."""
    ms = [((r[4], r[5]) if len(r) > 5 else (r[3], r[4])) for r in matchs]
    ms = [(int(x), int(y)) for x, y in ms if x is not None and y is not None]
    n = len(ms)
    if not n:
        return {"n": 0}
    pc = lambda k: round(100.0 * k / n, 1)                                        # noqa: E731
    return {"n": n, "buts": round(sum(x + y for x, y in ms) / n + 1e-9, 2), "dom": pc(sum(x > y for x, y in ms)),
            "nul": pc(sum(x == y for x, y in ms)), "ext": pc(sum(x < y for x, y in ms)),
            "plus25": pc(sum(x + y > 2.5 for x, y in ms)), "btts": pc(sum(x > 0 and y > 0 for x, y in ms))}


def historique(doc: dict, equipes, saison_en_cours: str) -> dict:
    """{équipe: [[saison, rang final, points, matchs]]} pour les saisons TERMINÉES du document (les plus récentes
    d'abord), d'après la règle du classement ci-dessus (étiquette de saison de football-data)."""
    equipes = set(equipes)
    out: dict = {e: [] for e in equipes}
    for s in sorted((doc or {}).get("saisons", {}), key=lambda s: (int(s[:2]) + (0 if int(s[:2]) < 90 else -100)), reverse=True):
        if s == saison_en_cours:
            continue
        cl = classement(doc["saisons"][s])
        for k, v in enumerate(cl):
            if v["e"] in equipes:
                out[v["e"]].append([s, k + 1, v["pts"], v["j"]])
    return {e: v for e, v in out.items() if v}


def phase_de_ligue(matchs: list, jour: dt.date) -> list[dict] | None:
    """Le classement de la phase de ligue d'une coupe cette saison, ou None (ancien format, ou pas encore de match).
    matchs = [(date, domicile, extérieur, buts dom, buts ext)] de la coupe."""
    a = jour.year if jour.month >= 7 else jour.year - 1
    if a < PHASE_DE_LIGUE_DEPUIS:
        return None
    ms = [m for m in matchs if f"{a}-09-01" <= m[0] <= f"{a + 1}-01-31" and m[0] <= jour.isoformat()]
    return classement(ms) if ms else None


def _top(compte: dict, extra: dict | None = None, n: int = TOP_JOUEURS) -> list:
    L = sorted(compte.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:n]
    return [[nom, eq, k] + ([extra.get((nom, eq), 0)] if extra is not None else []) for (nom, eq), k in L]


def joueurs(matchs: list[dict], equipe=lambda nom: nom) -> dict:
    """matchs = [{"dom", "ext", "ev": [[minute, texte, type, côté, joueur, passeur]]}] (foot/brut/joueurs.json.gz) →
    {"n": matchs avec chronologie, "buteurs": [[joueur, équipe, buts, dont penalties]], "passeurs": [[joueur, équipe,
    passes]], "jaunes": […], "rouges": […]}. equipe : traduit le nom ESPN d'une équipe en nom du site."""
    buts, pens, passes, jaunes, rouges, n = {}, {}, {}, {}, {}, 0
    for m in matchs:
        ev = m.get("ev") or []
        if not ev:
            continue
        n += 1
        for e in ev:
            if not isinstance(e, (list, tuple)) or len(e) < 6 or not e[4] or e[3] not in ("dom", "ext"):
                continue
            cle = (str(e[4]), str(equipe(m["dom"] if e[3] == "dom" else m["ext"])))
            if e[2] in ("but", "pen"):
                buts[cle] = buts.get(cle, 0) + 1
                if e[2] == "pen":
                    pens[cle] = pens.get(cle, 0) + 1
                if e[5]:
                    cp = (str(e[5]), cle[1])
                    passes[cp] = passes.get(cp, 0) + 1
            elif e[2] == "jaune":
                jaunes[cle] = jaunes.get(cle, 0) + 1
            elif e[2] == "rouge":
                rouges[cle] = rouges.get(cle, 0) + 1
    return {"n": n, "buteurs": _top(buts, pens), "passeurs": _top(passes), "jaunes": _top(jaunes), "rouges": _top(rouges)}


def chrono(v: dict) -> dict:
    """Ce que la page affiche d'un match terminé : {"ev": [[texte de la minute, type, côté, joueur, passeur]], "st":
    {statistique: [dom, ext]}, "mt": [dom, ext]} — seulement les clés présentes et bien formées."""
    out: dict = {}
    ev = [[str(e[1] or (f"{e[0]}'" if e[0] is not None else "")), str(e[2]), str(e[3]), str(e[4] or ""), str(e[5] or "")]
          for e in (v.get("ev") or []) if isinstance(e, (list, tuple)) and len(e) >= 6
          and e[2] in ("but", "pen", "csc", "jaune", "rouge")]
    if ev:
        out["ev"] = ev
    st = {k: [x[0], x[1]] for k, x in (v.get("st") or {}).items()
          if isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(y, (int, float)) for y in x)}
    if st:
        out["st"] = st
    mt = v.get("mt")
    if isinstance(mt, (list, tuple)) and len(mt) == 2 and all(isinstance(y, int) for y in mt):
        out["mt"] = [mt[0], mt[1]]
    return out


def face_a_face(doc: dict, dom: str, ext: str, avant: str, n: int = 8) -> dict | None:
    """Toutes les confrontations connues des deux équipes dans ce championnat avant le jour `avant` : le bilan vu de
    `dom` et les `n` dernières."""
    L = sorted((r for lignes in (doc or {}).get("saisons", {}).values() for r in lignes
                if r[0] < avant and {r[2], r[3]} == {dom, ext} and r[4] is not None and r[5] is not None), key=lambda r: r[0])
    if not L:
        return None
    vu = [(r[4], r[5]) if r[2] == dom else (r[5], r[4]) for r in L]
    return {"n": len(L), "v": sum(a > b for a, b in vu), "nuls": sum(a == b for a, b in vu), "d": sum(a < b for a, b in vu),
            "bp": int(sum(a for a, _ in vu)), "bc": int(sum(b for _, b in vu)),
            "matchs": [{"d": r[0], "dom": r[2], "ext": r[3], "s": [int(r[4]), int(r[5])]} for r in L[-n:]]}


def competition(code: str, nom: str, lignes: list, jour: dt.date, doc: dict | None = None, saison: str | None = None,
                matchs_joueurs: list | None = None, equipe=lambda n: n, resultats: bool = True, coupe: bool = False,
                europe: dict | None = None) -> dict:
    """Le bloc d'une compétition pour les documents du site. lignes = matchs joués de la saison [(date, dom, ext, x,
    y)] ou lignes de collecte_foot."""
    ms = sorted(((r[0], r[2], r[3], int(r[4]), int(r[5])) if len(r) > 5 else (r[0], r[1], r[2], int(r[3]), int(r[4]))
                 for r in lignes), key=lambda m: m[0])
    cl = phase_de_ligue(ms, jour) if coupe else classement(ms)
    out = {"nom": nom, "stats": stats_competition([(m[0], "", m[1], m[2], m[3], m[4]) for m in ms])}
    if coupe:
        out["coupe"] = True
    if cl:
        out["classement"] = cl
    if resultats:
        out["resultats"] = [list(m) for m in ms]
    if matchs_joueurs is not None:
        j = joueurs(matchs_joueurs, equipe)
        if j["n"]:
            out["joueurs"] = j
    if doc is not None and saison and cl:
        h = historique(doc, {v["e"] for v in cl}, saison)
        if h:
            out["historique"] = h
    if europe:
        out["europe"] = europe
    return out
