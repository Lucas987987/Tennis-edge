#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/force_alignee_foot.py — paquet 1105 (21/12/2026, Lucas : « Creuse ces pistes ») : la variable « FORCE DE
L'ÉQUIPE ALIGNÉE », calculée sans fuite à partir de l'archive des compositions (foot/archive_donnees_match_foot.py).
Module séparé : il n'est branché sur RIEN (ni modele_foot*.py, ni previsions_foot.py). Son étude :
foot/etude_compositions_foot.py.

RÈGLE (écrite AVANT le code ; elle ne change plus)
  F1. HABITUÉS : pour un match M d'une équipe (coup d'envoi t), ses N = 10 derniers matchs de championnat de l'archive
      dont le coup d'envoi est STRICTEMENT avant t et dont le XI est connu (un match passé est fini avant t : sa
      composition officielle ou constatée après coup est un fait connu à t). Poids d'un joueur = titularisations / nombre
      de ces matchs (0 à 1). Le match M lui-même et tout match postérieur n'y entrent jamais.
  F2. FORCE ALIGNÉE de l'équipe pour M = Σ des poids des 11 titulaires de M / Σ des 11 plus grands poids (le « XI
      habituel »), entre 0 et 1 : 1 = le XI habituel au complet ; 0,8 = un cinquième du poids habituel manque.
      Variante descriptive : part des titulaires de M qui sont dans le XI habituel (habitues).
  F3. PAS DE FORCE (None) si moins de N_MIN = 5 matchs connus avant t, ou si le XI de M n'est pas UTILISABLE :
      en direct, seulement une composition « officielle » lue avant le coup d'envoi (archive, H3-H4) ; dans une étude
      du passé seulement (mode="etude"), une composition « apres_coup » est admise (hypothèse H60 de l'archive : la
      feuille officielle sort ~1 h avant le match et liste les mêmes titulaires). Jamais les entrées en cours de match.
  F4. JOUEURS : identifiant ESPN quand il existe (« e:123 »), sinon le nom normalisé (« n:… »). ÉQUIPES : le nom du
      site (football-data) quand l'archive le connaît, sinon « espn:<nom ESPN> ».
  F5. VARIABLE DU MODÈLE : x = f_dom − f_ext (0 quand l'une des deux manque) ; elle s'ajoute à log λ et se retranche
      de log μ, comme l'option « repos » de modele_foot_v2 (coefficient appris dans l'étude, jamais ici).
"""
from __future__ import annotations

import bisect
import datetime as dt
import os
import sys
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import archive_donnees_match_foot as AR  # noqa: E402

N_HABITUELS, N_MIN = 10, 5
CHAMPIONNATS = ("E0", "F1", "D1", "I1", "SP1", "F2", "E1")


def cle_joueur(ligne) -> str:
    """F4 : [id, nom, poste, numéro, …] → « e:id » ou « n:nom normalisé » ; "" si rien."""
    if not isinstance(ligne, (list, tuple)) or len(ligne) < 2:
        return ""
    ident = str(ligne[0] or "").strip()
    if ident and ident.isdigit():
        return "e:" + ident
    t = unicodedata.normalize("NFKD", str(ligne[1] or ""))
    t = " ".join("".join(c for c in t if not unicodedata.combining(c)).lower().replace(".", " ").split())
    return "n:" + t if t else ""


def xi_de(cote) -> list:
    """Les 11 clés des titulaires d'un côté de composition ; [] si le côté n'a pas 11 titulaires identifiables."""
    L = [cle_joueur(x) for x in AR._l(AR._d(cote).get("onze"))]
    L = [k for k in L if k]
    return L if len(L) == 11 and len(set(L)) == 11 else []


def equipe_de(m: dict, cote: str) -> str:
    """F4 : le nom du site, sinon « espn:<nom ESPN> »."""
    n = m.get(cote)
    if n:
        return str(n)
    e = m.get(cote + "_espn")
    return f"espn:{e}" if e else ""


def matchs_depuis_archive(docs, divs=CHAMPIONNATS) -> list:
    """Les fichiers de jour de l'archive → [{"id", "div", "t" (datetime), "dom", "ext", "xi": {côté: (XI, statut)}}]
    pour les matchs de championnat. Pour chaque côté : la dernière composition OFFICIELLE utilisable (H3-H4) ; sinon la
    dernière « apres_coup » (marquée comme telle : elle ne vaut que pour l'historique, ou pour une étude — F3)."""
    out = []
    for doc in docs or []:
        for ident, m in AR._d(AR._d(doc).get("matchs")).items():
            m = AR._d(m)
            t = AR._t(m.get("coup_envoi"))
            if m.get("div") not in divs or t is None:
                continue
            xi = {}
            compos = sorted((r for r in AR._l(m.get("compos")) if isinstance(r, dict) and AR._t(r.get("lue_a"))),
                            key=lambda r: AR._t(r["lue_a"]))
            for cote in ("dom", "ext"):
                off = [xi_de(r.get(cote)) for r in compos if AR.statut_compo(r, m.get("coup_envoi")) == "officielle"]
                apr = [xi_de(r.get(cote)) for r in compos if AR.statut_compo(r, m.get("coup_envoi")) == "apres_coup"]
                off, apr = [x for x in off if x], [x for x in apr if x]
                if off:
                    xi[cote] = (off[-1], "officielle")
                elif apr:
                    xi[cote] = (apr[-1], "apres_coup")
            dom, ext = equipe_de(m, "dom"), equipe_de(m, "ext")
            if dom and ext:
                out.append({"id": ident, "div": m["div"], "t": t, "dom": dom, "ext": ext, "xi": xi,
                            "score": m.get("score")})
    out.sort(key=lambda x: (x["t"], x["id"]))
    return out


def historiques(matchs: list) -> dict:
    """{équipe: ([t triés], [XI])} : les XI connus de chaque équipe (officiels ou constatés après coup : un match
    PASSÉ est fini — F1)."""
    h: dict = {}
    for m in matchs:
        for cote in ("dom", "ext"):
            x = m["xi"].get(cote)
            if x:
                ts, xs = h.setdefault(m[cote], ([], []))
                i = bisect.bisect_left(ts, m["t"])
                ts.insert(i, m["t"])
                xs.insert(i, x[0])
    return h


def poids(hist, t: dt.datetime, n: int = N_HABITUELS) -> tuple[dict, int]:
    """F1 : ({joueur: titularisations / matchs}, nombre de matchs retenus) sur les n derniers matchs STRICTEMENT
    avant t."""
    if not hist:
        return {}, 0
    ts, xs = hist
    i = bisect.bisect_left(ts, t)                # strictement avant t
    garde = xs[max(0, i - n):i]
    w: dict = {}
    for xi in garde:
        for p in xi:
            w[p] = w.get(p, 0) + 1
    k = len(garde)
    return ({p: c / k for p, c in w.items()} if k else {}), k


def force(xi: list, w: dict) -> float | None:
    """F2 : Σ poids(XI) / Σ des 11 plus grands poids ; None si le XI ou les poids manquent."""
    if len(xi) != 11 or not w:
        return None
    ref = sum(sorted(w.values(), reverse=True)[:11])
    return round(min(1.0, sum(w.get(p, 0.0) for p in xi) / ref), 4) if ref > 0 else None


def habitues(xi: list, w: dict) -> float | None:
    """F2 (variante) : part des titulaires qui sont dans le XI habituel (les 11 plus grands poids)."""
    if len(xi) != 11 or not w:
        return None
    top = set(sorted(w, key=lambda p: (-w[p], p))[:11])
    return round(sum(1 for p in xi if p in top) / 11, 4)


def forces_matchs(matchs: list, mode: str = "direct", n: int = N_HABITUELS, n_min: int = N_MIN) -> dict:
    """{id: {"f_dom", "f_ext", "h_dom", "h_ext", "x"}} pour chaque match ; F3 : en direct, seul un XI « officielle »
    du match lui-même compte ; en étude, « apres_coup » est admis. x = f_dom − f_ext (0 si l'une manque)."""
    h = historiques(matchs)
    out = {}
    for m in matchs:
        r = {}
        for cote in ("dom", "ext"):
            x = m["xi"].get(cote)
            f = hb = None
            if x and (x[1] == "officielle" or mode == "etude"):
                w, k = poids(h.get(m[cote]), m["t"], n)
                if k >= n_min:
                    f, hb = force(x[0], w), habitues(x[0], w)
            r["f_" + cote], r["h_" + cote] = f, hb
        r["x"] = round(r["f_dom"] - r["f_ext"], 4) if r["f_dom"] is not None and r["f_ext"] is not None else 0.0
        out[m["id"]] = r
    return out
