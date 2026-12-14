#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
foot/decalages_foot.py — paquet 977 (14/12/2026). LES DÉCALAGES DU JOUR, au foot.

La demande (Lucas, 14/12/2026) : « voir si quand telle équipe a tel % de chances de gagner, ça se produit réellement
ou si c'est en plus, en moins, s'il y a un décalage ; utiliser ce qu'on a utilisé pour le tennis et le basket, le mettre
en place sur le foot. » Le modèle : scripts/decalages.py (paquet 898, tennis).

    python foot/decalages_foot.py --r2 [--local DOSSIER]   # le passage du jour (coffre R2 privé)
    python foot/decalages_foot.py --rejeu                  # le rejeu historique -> foot/etude_decalages_foot.json

RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)
  - Le % ANNONCÉ : la probabilité rendue juste (marge retirée en proportion) du prix de la référence relevé dans les
    fichiers de football-data. Historique : le prix de clôture, sinon le prix d'avant-match. Match à venir : le prix du
    fichier des matchs à venir (« probabilité du moment »). Trois issues (1, N, 2) et plus / moins de 2,5 buts. On ne
    garde que les probabilités ; aucun prix n'est écrit dans un document publié, ni dans le dépôt.
  - Matchs : ceux des 7 championnats publiés (Ligue 1, Premier League, Bundesliga, Serie A, Liga, Ligue 2,
    Championship) qui commencent dans les FENETRE_H prochaines heures et ont une probabilité du moment.
  - Historique d'une équipe : ses matchs des SAISONS_AVANT saisons précédentes et de la saison en cours, strictement
    avant le jour du match, dans les 7 championnats (une équipe promue ou reléguée garde ses matchs de l'autre
    division).
  - Situations d'une équipe pour CE match :
      tr      sa tranche de % de victoire du moment (bornes fixées d'avance : 20, 30, 40, 50, 60, 70 %) : ses matchs
              passés où son % de victoire était dans la même tranche, à domicile comme à l'extérieur → elle gagne ;
      lieu    favori / outsider (favori : son % de victoire ≥ celui de l'adversaire), à domicile / à l'extérieur : ses
              matchs passés dans le même rôle au même lieu → elle gagne ;
      nul     ses matchs passés au même lieu (domicile ou extérieur) → match nul ;
      plus25  tous ses matchs passés → plus de 2,5 buts (seulement si le match du jour a une probabilité du moment de
              plus de 2,5 buts).
    Une situation est un DÉCALAGE si elle compte au moins MIN_N matchs et si l'écart entre le réel et l'annoncé vaut au
    moins MIN_Z fois l'incertitude : z = (réalisés − Σ a) / √Σ a(1 − a), a = le % annoncé de chaque match passé
    (la formule du tennis, avec un % qui change à chaque match). Les deux sens.
  - Au plus PAR_EQUIPE décalages par équipe (les plus nets) ; la liste est triée du plus net au moins net.
  - Le décalage OFFERT (comptes gratuits) : le plus net de la liste.
  - FIGÉ : un décalage entre dans le journal (coffre privé) la première fois qu'il est signalé, AVANT le coup d'envoi,
    avec sa probabilité du moment (victoire de l'équipe, nul ou plus de 2,5 buts selon la situation) ; il n'est plus
    jamais modifié ni retiré, même s'il ne passe plus le seuil.
  - JUGÉ après le match, avec nos résultats (foot/brut) : l'issue (victoire, nul, plus de 2,5 buts) contre la
    probabilité figée. Match introuvable 7 jours après (reporté) : écarté.
  - Le bilan public (« les décalages tiennent-ils ? ») : par sens (plus souvent, moins souvent) et par situation, réel
    contre annoncé ; « peu de cas » sous MIN_N. Rien n'est conclu avant 30.
  - REJEU HISTORIQUE (--rejeu) : les saisons SAISONS_REJEU, match après match dans l'ordre des dates. Pour chaque
    match, les décalages qui auraient été signalés avec SEULEMENT les matchs des jours précédents (même règle, la
    clôture comme probabilité du moment), puis l'issue contre la probabilité de clôture de ce match. Résultat par sens,
    par situation et par saison : n, annoncé, réel, z. Verdict fixé d'avance, lu sur z dans le sens signalé : « tient »
    si n ≥ MIN_N et z ≥ MIN_Z ; « inverse » si n ≥ MIN_N et z ≤ −MIN_Z ; « pas d'écart net » sinon ; « peu de cas » sous
    MIN_N. Le fichier publié (foot/etude_decalages_foot.json) ne contient que ces agrégats : ni prix, ni équipe.
  - Une INFORMATION, jamais un conseil : aucun « à jouer », aucune mise, aucun gain affiché. L'algo foot n'est pas
    touché : il reste indépendant des cotes, et rien d'ici n'entre dans foot/brut.

Coffre R2 (privé) :
  prive/foot/cotes/passees.json     les probabilités justes des saisons terminées (téléchargées une seule fois)
  prive/foot/cotes/en_cours.json    celles de la saison en cours (secours si football-data ne répond pas)
  prive/foot/decalages/journal.json le journal figé ; jour.json (accès Plus) ; libre.json (compte gratuit)
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import math
import os
import sys
import time
import zoneinfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
import collecte_foot as CO  # noqa: E402

PAQUET = 977
FENETRE_H = 48
MIN_N = 30
MIN_Z = 2.0
PAR_EQUIPE = 2
SAISONS_AVANT = 3
JUGE_APRES_H = 3
ECARTE_JOURS = 7
GARDE_JOURS = 400
MAX_ECHECS = 2
SAISONS_REJEU = ("2324", "2425", "2526", "2627")
BORNES = (0.20, 0.30, 0.40, 0.50, 0.60, 0.70)
NOMS_TRANCHES = ("0–20", "20–30", "30–40", "40–50", "50–60", "60–70", "70+")
TYPES = ("tr", "lieu", "nul", "plus25")
VICTOIRE = ("tr", "lieu")
GROUPES = (("tr", "Selon son % de chances de gagner", "By its % chance of winning"),
           ("lieu", "Favori ou outsider, à domicile ou à l'extérieur", "Favourite or underdog, home or away"),
           ("nul", "Matchs nuls", "Draws"),
           ("plus25", "Plus de 2,5 buts", "Over 2.5 goals"))
SENS = (("+", "plus souvent", "more often"), ("-", "moins souvent", "less often"))
LONDRES = zoneinfo.ZoneInfo("Europe/London")
CLE_PASSEES = "prive/foot/cotes/passees.json"
CLE_EN_COURS = "prive/foot/cotes/en_cours.json"
DOSSIER_R2 = "prive/foot/decalages/"
ETUDE = os.path.join(ICI, "etude_decalages_foot.json")
URL_SAISON, URL_A_VENIR = CO.URL_SAISON, CO.URL_CALENDRIER

# Colonnes de football-data, de la plus fiable à la moins fiable : la clôture ('c') d'abord, puis l'avant-match ('o').
COLS_1N2 = (("PSCH", "PSCD", "PSCA", "c"), ("AvgCH", "AvgCD", "AvgCA", "c"), ("B365CH", "B365CD", "B365CA", "c"),
            ("PSH", "PSD", "PSA", "o"), ("AvgH", "AvgD", "AvgA", "o"), ("B365H", "B365D", "B365A", "o"),
            ("BbAvH", "BbAvD", "BbAvA", "o"))
COLS_PLUS = (("PC>2.5", "PC<2.5"), ("AvgC>2.5", "AvgC<2.5"), ("B365C>2.5", "B365C<2.5"), ("P>2.5", "P<2.5"),
             ("Avg>2.5", "Avg<2.5"), ("B365>2.5", "B365<2.5"), ("BbAv>2.5", "BbAv<2.5"))


# ----------------------------------------------------------------------------------- lecture des fichiers
def _prix(v):
    try:
        x = float(str(v or "").strip().replace(",", "."))
    except ValueError:
        return None
    return x if 1.0 < x < 1000 and math.isfinite(x) else None


def justes(prix):
    """Les probabilités rendues justes (marge retirée en proportion), ou None si un prix manque ou est incohérent."""
    c = [_prix(x) for x in prix]
    if any(x is None for x in c):
        return None
    s = sum(1 / x for x in c)
    if not 0.97 <= s <= 1.5:
        return None
    return [round((1 / x) / s, 4) for x in c]


def lire_cotes(texte, divs=None):
    """[(div, [date, heure, dom, ext, buts dom, buts ext, p1, pN, p2, p plus de 2,5 | None, 'c' | 'o'])] : les matchs
    des championnats publiés qui ont une probabilité 1 N 2. Lecteur tolérant : colonne absente ou valeur illisible →
    on passe à la source suivante ; aucun prix n'est gardé. Score None pour un match pas encore joué."""
    divs = CO.DIVS if divs is None else divs
    out = []
    for r in csv.DictReader(io.StringIO((texte or "").lstrip("﻿"))):
        r = {(k or "").strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
        div = (r.get("Div") or "").strip()
        d = CO.date_iso(r.get("Date") or "")
        dom, ext = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        if div not in divs or not d or not dom or not ext:
            continue
        p, ref = None, None
        for a, n, b, quoi in COLS_1N2:
            p = justes((r.get(a), r.get(n), r.get(b)))
            if p:
                ref = quoi
                break
        if not p:
            continue
        plus = None
        for a, b in COLS_PLUS:
            q = justes((r.get(a), r.get(b)))
            if q:
                plus = q[0]
                break
        out.append((div, [d, (r.get("Time") or "").strip(), dom, ext, CO._ent(r.get("FTHG")), CO._ent(r.get("FTAG")),
                          p[0], p[1], p[2], plus, ref]))
    return out


def debut_utc(date, heure):
    """football-data donne l'heure de Londres ; sans heure, midi (comme foot/previsions_foot.py)."""
    try:
        h, m = (heure.split(":") + ["0"])[:2] if heure else ("12", "0")
        d = dt.datetime.fromisoformat(date).replace(hour=int(h), minute=int(m), tzinfo=LONDRES)
    except ValueError:
        d = dt.datetime.fromisoformat(date).replace(hour=12, tzinfo=LONDRES)
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def saisons_fenetre(saison, avant=SAISONS_AVANT):
    """« 2627 » → ('2324', '2425', '2526', '2627') : les saisons d'historique d'un match de cette saison."""
    a = int(saison[:2])
    return tuple(f"{(a - i) % 100:02d}{(a - i + 1) % 100:02d}" for i in range(avant, -1, -1))


# ----------------------------------------------------------------------------------- la règle
def tranche(p):
    for i, b in enumerate(BORNES):
        if p < b:
            return i
    return len(BORNES)


def fiches(row, saison):
    """Les deux fiches (domicile, extérieur) d'un match joué : (équipe, [date, saison, lieu, % victoire, % victoire de
    l'adversaire, % nul, % plus de 2,5 | None, gagné, nul, plus de 2,5])."""
    d, _, dom, ext, bd, be, p1, pn, p2, plus = row[:10]
    if bd is None or be is None or p1 is None:
        return []
    nul, haut = int(bd == be), int(bd + be >= 3)
    return [(dom, [d, saison, "dom", p1, p2, pn, plus, int(bd > be), nul, haut]),
            (ext, [d, saison, "ext", p2, p1, pn, plus, int(be > bd), nul, haut])]


def histoire(cotes):
    """{équipe: [fiches triées par date]} à partir de {« DIV_saison »: [lignes de lire_cotes]}."""
    H = {}
    for cle, rows in (cotes or {}).items():
        saison = cle.rsplit("_", 1)[-1]
        for row in rows or []:
            for eq, f in fiches(row, saison):
                H.setdefault(eq, []).append(f)
    for L in H.values():
        L.sort(key=lambda f: f[0])
    return H


def passe(F, saison, jour):
    """Les fiches de la fenêtre d'historique : saisons précédentes et en cours, strictement avant le jour du match."""
    S = saisons_fenetre(saison)
    return [f for f in F or [] if f[1] in S and f[0] < jour]


def mesure(cas):
    """cas : [(% annoncé, issue 0|1)] → {n, v, reel, ann, pts, z} ou None. z : écart en nombre d'incertitudes."""
    n = len(cas)
    if not n:
        return None
    A = [min(max(float(a), 0.01), 0.99) for a, _ in cas]
    v = sum(int(r) for _, r in cas)
    var = sum(a * (1 - a) for a in A)
    z = (v - sum(A)) / math.sqrt(var)
    reel, ann = 100 * v / n, 100 * sum(A) / n
    return {"n": n, "v": v, "reel": round(reel, 1), "ann": round(ann, 1), "pts": round(reel - ann, 1), "z": round(z, 2)}


def situations(F, lieu, p, p_adv, plus):
    """[(type, paramètre, cas)] d'une équipe pour ce match (voir la règle). F : son passé (déjà fenêtré)."""
    role = "favori" if p >= p_adv else "outsider"
    t = tranche(p)
    out = [("tr", NOMS_TRANCHES[t], [(f[3], f[7]) for f in F if tranche(f[3]) == t]),
           ("lieu", role + "|" + lieu, [(f[3], f[7]) for f in F if f[2] == lieu and (f[3] >= f[4]) == (role == "favori")]),
           ("nul", lieu, [(f[5], f[8]) for f in F if f[2] == lieu])]
    if plus is not None:
        out.append(("plus25", "", [(f[6], f[9]) for f in F if f[6] is not None]))
    return out


def decalages_equipe(F, lieu, p, p_adv, plus):
    """Les décalages d'une équipe pour ce match : au moins MIN_N cas, |z| ≥ MIN_Z, les PAR_EQUIPE plus nets."""
    P = []
    for t, q, cas in situations(F, lieu, p, p_adv, plus):
        if len(cas) < MIN_N:
            continue
        m = mesure(cas)
        if abs(m["z"]) < MIN_Z:
            continue
        P.append({"type": t, "q": q, **m, "sens": "+" if m["z"] > 0 else "-"})
    P.sort(key=lambda e: -abs(e["z"]))
    return P[:PAR_EQUIPE]


def du_jour(H, a_venir, maintenant, saison=None):
    """La liste des décalages du jour (voir la règle), du plus net au moins net. a_venir : lire_cotes(matchs à venir).
    Chaque élément porte p0, la probabilité du moment de l'issue visée : elle ne sort jamais du coffre."""
    saison = saison or CO.saison_en_cours(maintenant.date())
    bas = maintenant.strftime("%Y-%m-%dT%H:%MZ")
    haut = (maintenant + dt.timedelta(hours=FENETRE_H)).strftime("%Y-%m-%dT%H:%MZ")
    L, vus = [], set()
    for div, row in a_venir or []:
        d, heure, dom, ext, _, _, p1, pn, p2, plus = row[:10]
        debut = debut_utc(d, heure)
        mid = f"{div}:{d}:{dom}:{ext}"
        if div not in CO.DIVS or not (bas < debut <= haut) or mid in vus:
            continue
        vus.add(mid)
        for eq, adv, lieu, p, pa in ((dom, ext, "dom", p1, p2), (ext, dom, "ext", p2, p1)):
            for e in decalages_equipe(passe(H.get(eq), saison, d), lieu, p, pa, plus):
                p0 = p if e["type"] in VICTOIRE else pn if e["type"] == "nul" else plus
                L.append({"id": f"{mid}|{eq}|{e['type']}|{e['q']}", "mid": mid, "div": div, "comp": CO.DIVS[div],
                          "debut": debut, "dom": dom, "ext": ext, "equipe": eq, "adv": adv, "lieu": lieu,
                          "role": "favori" if p >= pa else "outsider", **e, "p0": round(float(p0), 4)})
    L.sort(key=lambda e: (-abs(e["z"]), e["debut"], e["id"]))
    return L


def offert(L):
    """Le décalage offert : le plus net (L est trié)."""
    return L[0] if L else None


def public(e):
    """Un décalage tel qu'il est servi : sans la probabilité du moment (elle reste au journal privé)."""
    return {k: v for k, v in e.items() if k != "p0"}


# ----------------------------------------------------------------------------------- le journal
CHAMPS = ("mid", "div", "comp", "debut", "dom", "ext", "equipe", "adv", "lieu", "role", "type", "q", "n", "v", "reel",
          "ann", "pts", "z", "sens", "p0")


def figer(journal, L, maintenant):
    """Ajoute au journal les décalages nouveaux d'un match pas encore commencé. Rend le nombre d'ajouts."""
    E = journal.setdefault("entrees", {})
    n, t = 0, maintenant.strftime("%Y-%m-%dT%H:%MZ")
    for e in L:
        if e["id"] in E or e["debut"] <= t or e.get("p0") is None:
            continue
        E[e["id"]] = {**{k: e[k] for k in CHAMPS}, "fige": t}
        n += 1
    return n


def resultats():
    """{« div:date:dom:ext »: [buts dom, buts ext]} : nos résultats (foot/brut), football-data puis les résultats
    rapides. Aucune cote ici."""
    out = {}
    p = os.path.join(CO.BRUT, "rapides.json")
    if os.path.exists(p):
        try:
            out.update(json.load(open(p, encoding="utf-8")).get("resultats", {}))
        except (ValueError, OSError):
            pass
    for div in CO.DIVS:
        for s in CO.charger(div)["saisons"].values():
            for r in s:
                out[f"{div}:{r[0]}:{r[2]}:{r[3]}"] = [r[4], r[5]]
    return out


def _score(RES, e):
    div, d, dom, ext = e["mid"].split(":", 3)
    j0 = dt.date.fromisoformat(d)
    for dj in (0, 1, -1):
        s = RES.get(f"{div}:{(j0 + dt.timedelta(days=dj)).isoformat()}:{dom}:{ext}")
        if s and s[0] is not None and s[1] is not None:
            return int(s[0]), int(s[1])
    return None


def issue(e, score):
    """0 | 1 : l'issue visée par le décalage, pour ce score (buts domicile, buts extérieur)."""
    bd, be = score
    if e["type"] in VICTOIRE:
        return int(bd > be) if e["lieu"] == "dom" else int(be > bd)
    return int(bd == be) if e["type"] == "nul" else int(bd + be >= 3)


def juger(journal, RES, maintenant):
    """Juge les décalages des matchs finis (voir la règle). Rend le nombre de décalages jugés ou écartés."""
    lim = (maintenant - dt.timedelta(hours=JUGE_APRES_H)).strftime("%Y-%m-%dT%H:%MZ")
    vieux = (maintenant - dt.timedelta(days=ECARTE_JOURS)).strftime("%Y-%m-%dT%H:%MZ")
    n = 0
    for e in (journal.get("entrees") or {}).values():
        if "res" in e or e["debut"] > lim:
            continue
        s = _score(RES, e)
        if s is None:
            if e["debut"] < vieux:
                e["res"] = {"void": "introuvable"}
                n += 1
            continue
        e["res"] = {"r": issue(e, s), "p": e["p0"]}
        n += 1
    return n


def nettoyer(journal, maintenant):
    lim = (maintenant - dt.timedelta(days=GARDE_JOURS)).strftime("%Y-%m-%d")
    E = journal.get("entrees") or {}
    for i in [i for i, e in E.items() if e["debut"][:10] < lim]:
        del E[i]


def ligne(cas, verdict=False):
    """cas : [(% annoncé du match jugé, issue)] → {n, v, reel, ann, peu} (+ pts, z et verdict pour le rejeu)."""
    m = mesure(cas)
    if not m:
        return None
    x = {"n": m["n"], "v": m["v"], "reel": m["reel"], "ann": m["ann"], "peu": m["n"] < MIN_N}
    if verdict:
        x.update(pts=m["pts"], z=m["z"])
    return x


def _verdict(x, sens):
    """Le verdict du rejeu (voir la règle) : z lu dans le sens signalé."""
    if not x:
        return None
    z = x["z"] if sens == "+" else -x["z"]
    x["verdict"] = "peu" if x["peu"] else "tient" if z >= MIN_Z else "inverse" if z <= -MIN_Z else "pas_net"
    return x


def tableau(J, verdict=False):
    """J : [(type, sens, % annoncé, issue)] → le bilan par sens et par situation."""
    def l(f, sens):
        x = ligne([(p, r) for t, s, p, r in J if f(t, s)], verdict)
        return _verdict(x, sens) if verdict else x
    G = []
    for t, fr, en in GROUPES:
        for s, sfr, sen in SENS:
            x = l(lambda t2, s2, t=t, s=s: t2 == t and s2 == s, s)
            G.append({"g": t + s, "fr": f"{fr} · {sfr}", "en": f"{en} · {sen}", **(x or {"n": 0})})
    return {"n": len(J), "plus": l(lambda t, s: s == "+", "+"), "moins": l(lambda t, s: s == "-", "-"), "groupes": G}


def bilan(journal):
    """Le bilan des décalages jugés en direct : par sens et par situation, réel contre annoncé."""
    E = list((journal.get("entrees") or {}).values())
    J = [(e["type"], e["sens"], e["res"]["p"], e["res"]["r"]) for e in E if "r" in (e.get("res") or {})]
    return {"depuis": min((e["fige"][:10] for e in E), default=None), **tableau(J)}


def libre(L):
    """La version des comptes gratuits : le décalage offert en entier ; des autres, l'heure, le championnat, le sens
    et l'écart seulement (ni équipe, ni situation)."""
    o = offert(L)
    return {"offert": public(o) if o else None, "total": len(L), "plus": sum(1 for e in L if e["sens"] == "+"),
            "autres": [{"debut": e["debut"], "div": e["div"], "comp": e["comp"], "sens": e["sens"], "pts": e["pts"]}
                       for e in L if e is not o]}


def rejeu_public(chemin=ETUDE):
    """Le rejeu historique tel qu'il est joint aux documents du jour (agrégats seulement), ou None."""
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not d.get("plus"):
        return None
    return {k: d.get(k) for k in ("maj", "saisons", "matchs", "plus", "moins", "groupes", "par_saison")}


def documents(L, journal, maintenant, rejeu=None):
    """{nom: document} : jour.json (accès Plus), libre.json (compte gratuit), journal.json (privé)."""
    B = bilan(journal)
    maj = maintenant.strftime("%Y-%m-%dT%H:%MZ")
    commun = {"maj": maj, "fenetre_h": FENETRE_H, "bilan": B, "rejeu": rejeu}
    return {"jour.json": {**commun, "liste": [public(e) for e in L]}, "libre.json": {**commun, **libre(L)},
            "journal.json": journal}


# ----------------------------------------------------------------------------------- le rejeu historique
def rejeu(cotes, saisons=SAISONS_REJEU):
    """cotes : {« DIV_saison »: [lignes]} (saisons jugées et leurs SAISONS_AVANT précédentes). Rend l'étude : des
    agrégats seulement (voir la règle)."""
    M = []
    for cle, rows in (cotes or {}).items():
        div, saison = cle.rsplit("_", 1)
        for row in rows or []:
            if row[4] is not None and row[5] is not None:
                M.append((row[0], saison, div, row))
    M.sort(key=lambda x: (x[0], x[2], x[3][2]))
    H, J, n_matchs, ref = {}, [], 0, {"cloture": 0, "avant_match": 0}
    i = 0
    while i < len(M):
        j = i
        while j < len(M) and M[j][0] == M[i][0]:
            j += 1
        for d, saison, div, row in M[i:j]:
            if saison not in saisons:
                continue
            _, _, dom, ext, bd, be, p1, pn, p2, plus = row[:10]
            n_matchs += 1
            ref["cloture" if (row[10] if len(row) > 10 else "c") == "c" else "avant_match"] += 1
            for eq, lieu, p, pa in ((dom, "dom", p1, p2), (ext, "ext", p2, p1)):
                for e in decalages_equipe(passe(H.get(eq), saison, d), lieu, p, pa, plus):
                    x = {"type": e["type"], "lieu": lieu}
                    p0 = p if e["type"] in VICTOIRE else pn if e["type"] == "nul" else plus
                    J.append((e["type"], e["sens"], p0, issue(x, (bd, be)), saison))
        for d, saison, div, row in M[i:j]:
            for eq, f in fiches(row, saison):
                H.setdefault(eq, []).append(f)
        i = j
    T = tableau([x[:4] for x in J], verdict=True)
    par_saison = {}
    for s in saisons:
        Js = [x[:4] for x in J if x[4] == s]
        if Js:
            t = tableau(Js, verdict=True)
            par_saison[s] = {"n": t["n"], "plus": t["plus"], "moins": t["moins"]}
    return {"paquet": PAQUET, "maj": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "regle": {"min_n": MIN_N, "min_z": MIN_Z, "par_equipe": PAR_EQUIPE, "saisons_avant": SAISONS_AVANT,
                      "tranches": list(NOMS_TRANCHES)},
            "saisons": [s for s in saisons if s in par_saison], "championnats": sorted(CO.DIVS),
            "matchs": n_matchs, "reference": ref, "decalages": T["n"],
            "plus": T["plus"], "moins": T["moins"], "groupes": T["groupes"], "par_saison": par_saison,
            "note": "Un match peut compter plusieurs fois (deux équipes, plusieurs situations) : les cas ne sont pas "
                    "tous indépendants, z est un peu optimiste. Agrégats seulement : ni prix, ni équipe."}


VERDICTS = {"tient": "TIENT", "inverse": "INVERSE", "pas_net": "pas d'écart net", "peu": "peu de cas"}


def resume(E):
    """Le résumé imprimé par le workflow : les chiffres du rejeu."""
    def l(nom, x):
        if not x or not x.get("n"):
            return f"  {nom:<62} aucun cas"
        return (f"  {nom:<62} n={x['n']:>5}  annoncé {x['ann']:>5.1f} %  réel {x['reel']:>5.1f} %  "
                f"({x['pts']:+.1f} pts, z={x['z']:+.2f})  {VERDICTS.get(x.get('verdict'), '')}")
    L = [f"Rejeu historique des décalages du foot (paquet {PAQUET}) — saisons {', '.join(E['saisons']) or 'aucune'}",
         f"{E['matchs']} matchs avec une probabilité, {E['decalages']} décalages signalés avec les seules données antérieures.",
         l("Signalés « plus souvent »", E["plus"]), l("Signalés « moins souvent »", E["moins"]), "Par situation :"]
    L += [l(g["fr"], g) for g in E["groupes"]]
    L.append("Par saison :")
    for s, t in E["par_saison"].items():
        L += [l(f"{s} · plus souvent", t["plus"]), l(f"{s} · moins souvent", t["moins"])]
    L.append("Lecture : « tient » = l'écart signalé se retrouve ensuite (z ≥ 2 dans le sens signalé) ; rien n'est conclu avant 30.")
    return "\n".join(L)


# ----------------------------------------------------------------------------------- téléchargements
def telecharger_saison(div, saison, telecharger=None):
    """Les lignes d'un championnat pour une saison (probabilités justes seulement ; le fichier n'est jamais écrit)."""
    telecharger = telecharger or CO.telecharger
    return [row for d, row in lire_cotes(telecharger(URL_SAISON.format(s=saison, d=div)), divs=(div,))]


def charger_passees(doc, saisons, telecharger=None, pause=0.3, journal=print):
    """Complète doc (« DIV_saison » → lignes) avec les saisons terminées manquantes. Rend le nombre d'ajouts."""
    n, ko = 0, 0
    for s in saisons:
        for div in CO.DIVS:
            cle = f"{div}_{s}"
            if doc.get(cle) or ko >= MAX_ECHECS:        # football-data ne répond pas : on n'insiste pas
                continue
            try:
                rows = telecharger_saison(div, s, telecharger)
            except Exception as x:  # noqa: BLE001 — jamais bloquant : réessayé au passage suivant
                ko += 1
                journal(f"::warning::{div} {s} : {type(x).__name__}")
                continue
            if rows:
                doc[cle] = rows
                n += 1
            time.sleep(pause)
    return n


def charger_en_cours(saison, secours=None, telecharger=None, pause=0.3, journal=print):
    """La saison en cours de chaque championnat ; si football-data ne répond pas, la copie du coffre."""
    doc, ko = {}, 0
    for div in CO.DIVS:
        cle = f"{div}_{saison}"
        try:
            rows = telecharger_saison(div, saison, telecharger) if ko < MAX_ECHECS else None
        except Exception as x:  # noqa: BLE001
            ko += 1
            journal(f"::warning::{div} {saison} : {type(x).__name__} (copie du coffre)")
            rows = None
        if rows is None or len(rows) < len((secours or {}).get(cle) or []):
            rows = (secours or {}).get(cle) or []
        if rows:
            doc[cle] = rows
        time.sleep(pause)
    return doc


def _json(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def main(argv):
    maintenant = dt.datetime.now(dt.timezone.utc)
    saison = CO.saison_en_cours(maintenant.date())
    if "--rejeu" in argv:
        avant = saisons_fenetre(SAISONS_REJEU[0])[:-1]
        toutes = [s for s in avant + SAISONS_REJEU if s <= saison]
        cotes = {}
        n = charger_passees(cotes, toutes)
        print(f"{n} fichiers lus sur {len(toutes) * len(CO.DIVS)} ({', '.join(toutes)})", flush=True)
        if not n:
            print("::error::aucun fichier lu : étude non écrite")
            return 1
        E = rejeu(cotes, tuple(s for s in SAISONS_REJEU if s <= saison))
        E["fichiers"] = {"lus": n, "attendus": len(toutes) * len(CO.DIVS)}
        with open(ETUDE, "w", encoding="utf-8") as f:
            json.dump(E, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(resume(E))
        return 0

    r2 = None
    if os.environ.get("R2_ACCESS_KEY_ID") and "--r2" in argv:
        import r2_io
        r2 = r2_io.client(quiet=True)

    def lire(cle):
        brut = r2.get(cle) if r2 else None
        if not brut:
            return {}
        try:
            return json.loads(brut)
        except ValueError:                      # jamais réécrire un journal illisible par du vide
            raise SystemExit(f"{cle} illisible au coffre : arrêt sans rien écrire (à vérifier à la main).")

    T = "application/json; charset=utf-8"
    passees = lire(CLE_PASSEES)
    if charger_passees(passees, saisons_fenetre(saison)[:-1]) and r2:
        r2.put(CLE_PASSEES, _json(passees), content_type=T)
    en_cours = charger_en_cours(saison, lire(CLE_EN_COURS))
    if en_cours and r2:
        r2.put(CLE_EN_COURS, _json(en_cours), content_type=T)
    H = histoire({**passees, **en_cours})
    journal = lire(DOSSIER_R2 + "journal.json")
    try:
        L = du_jour(H, lire_cotes(CO.telecharger(URL_A_VENIR)), maintenant, saison)
    except Exception as x:  # noqa: BLE001 — matchs à venir illisibles : on garde la liste précédente, pas encore jouée
        print(f"::warning::matchs à venir illisibles ({type(x).__name__}) : liste précédente gardée")
        t = maintenant.strftime("%Y-%m-%dT%H:%MZ")
        E = journal.get("entrees") or {}
        L = [{"id": e["id"], **E[e["id"]]} for e in (lire(DOSSIER_R2 + "jour.json").get("liste") or [])
             if e.get("id") in E and e.get("debut", "") > t]
    a = figer(journal, L, maintenant)
    jg = juger(journal, resultats(), maintenant)
    nettoyer(journal, maintenant)
    D = documents(L, journal, maintenant, rejeu_public())
    if "--local" in argv:
        dossier = argv[argv.index("--local") + 1]
        os.makedirs(dossier, exist_ok=True)
        for nom, d in D.items():
            with open(os.path.join(dossier, nom), "wb") as f:
                f.write(_json(d))
    print(f"Décalages du foot : {len(L)} dans les {FENETRE_H} h ({a} nouveaux figés, {jg} jugés, "
          f"{D['jour.json']['bilan']['n']} au bilan) · {len(H)} équipes, {sum(len(v) for v in H.values()) // 2} matchs d'historique")
    if r2 is None:
        print("R2 absent : rien d'envoyé.")
        return 0
    for nom, d in D.items():
        r2.put(DOSSIER_R2 + nom, _json(d), content_type=T)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
