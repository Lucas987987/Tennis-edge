#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/previsions_foot.py — paquets 947 et 949 : les % de l'algo foot, le suivi, le bilan, la fiabilité, le retrait.

    python foot/previsions_foot.py                    # calcule et envoie au coffre R2
    python foot/previsions_foot.py --local DOSSIER    # écrit foot.json, foot_compte.json, foot_libre.json dans DOSSIER
    python foot/previsions_foot.py --local DOSSIER --r2   # les deux (le workflow : les pages Google relisent DOSSIER)

L'algo apprend à chaque passage : chaque championnat est réajusté sur tous les résultats connus (pondérés dans le
temps), avec les réglages gelés par l'étude 945 et les recalages retenus par l'étude 946. Seuls les marchés jugés
PUBLIABLES (et non retirés) sont écrits. Indépendant des cotes : rien ici ne lit de cote.

Trois versions (comme le basket, paquets 761 et 846) :
  foot.json         accès Plus : tous les marchés publiables, buts attendus, scores probables, note de fiabilité ;
  foot_compte.json  compte gratuit confirmé : le % principal de chaque match (1N2, sinon le premier marché publiable) ;
  foot_libre.json   sans compte : deux matchs offerts par jour en entier, les autres sans % avant le match.
Le bilan (historique 2022-2026 et en direct depuis le lancement) est public dans les trois.

Coffre R2 :
  site/algo/foot.json, site/algo/foot_compte.json, site/algo/foot_libre.json
  prive/foot/suivi.json      les % figés au coup d'envoi, la référence naïve du moment, puis le score
  prive/foot/retraits.json   les marchés retirés par la règle de retrait

RÈGLE DE RETRAIT (949, écrite avant tout match suivi) : dans un championnat, un marché publié est retiré quand sa log
loss est pire que celle de la référence naïve du moment de plus de 2 erreurs types, jugé une seule fois par palier de
100 matchs suivis (300, 400, 500…, les plus anciens d'abord). Il ne revient qu'après une nouvelle étude.

COUPES D'EUROPE (983, décision de Lucas du 14/12/2026 : « On doit avoir absolument les Coupes d'Europe ») : Ligue des
champions, Ligue Europa et Conference League sont publiées « en rodage » comme des championnats, avec le modèle de
coupe recalé de foot/coupes_v2_foot.py et SEULEMENT les pronostics jugés publiables par
foot/etude_coupes_v2_foot.json. Tant que cette étude n'a pas jugé, rien n'est publié pour les coupes. Matchs à venir :
foot/brut/coupes.json.gz (ESPN), noms d'ESPN. Retrait : la même règle, par coupe, dès 150 matchs suivis puis par
paliers de 50 (fixé avant tout match suivi).

NOTE DE FIABILITÉ (949, v1) : 100 − 4 × l'écart (en points) entre % annoncé et % réalisé dans la même tranche, sur
les saisons rejouées 2022-2026 (foot/bilan_historique_foot.json), − 4 points par match manquant sous 6 matchs joués
cette saison par l'équipe la moins connue, − 5 pour un promu ; bornée entre 0 et 100.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import zoneinfo

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
import collecte_foot as CO  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import fiabilite_foot as FI  # noqa: E402
import modele_foot_v2 as V2  # noqa: E402
import nouveaux_foot as NF  # noqa: E402

CLE_SUIVI = "prive/foot/suivi.json"
CLE_RETRAITS = "prive/foot/retraits.json"
CLES = {"plus": "site/algo/foot.json", "compte": "site/algo/foot_compte.json", "libre": "site/algo/foot_libre.json"}
LIB = {"1n2": "Victoire / nul", "plus1.5": "Plus de 1,5 but", "plus2.5": "Plus de 2,5 buts",
       "plus3.5": "Plus de 3,5 buts", "btts": "Les deux équipes marquent"}
ORDRE_OFFERTS = ("F1", "E0", "SP1", "I1", "D1", "F2", "E1")
LONDRES, PARIS = zoneinfo.ZoneInfo("Europe/London"), zoneinfo.ZoneInfo("Europe/Paris")
RETRAIT_MIN, RETRAIT_Z = 300, 2.0
JOURS_TERMINES = 14
# 983 : les Coupes d'Europe, publiées « en rodage »
COUPES = {"CL": "Ligue des champions", "EL": "Ligue Europa", "ECL": "Conference League"}
SLUGS_COUPES = {"CL": "ligue-des-champions", "EL": "ligue-europa", "ECL": "conference-league"}
RETRAIT_COUPES_MIN, RETRAIT_COUPES_PAS = 150, 50
JOURS_COUPES = 21
FICTIFS = ("winner", "loser", "tbd", "tba", "to be ")       # affiches pas encore connues (« Winner QF1 »)
SLUGS = {"F1": "ligue-1", "E0": "premier-league", "D1": "bundesliga", "I1": "serie-a", "SP1": "liga",
         "F2": "ligue-2", "E1": "championship"}


def debut_utc(date: str, heure: str) -> str:
    """football-data donne l'heure de Londres ; sans heure, midi."""
    h, m = (heure.split(":") + ["0"])[:2] if heure else ("12", "0")
    d = dt.datetime.fromisoformat(date).replace(hour=int(h), minute=int(m), tzinfo=LONDRES)
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def calibration_968() -> dict:
    """968 : les listes de pronostics publiables jugées avec le nouveau test de calibration (etude_calibration_foot)."""
    p = os.path.join(ICI, "etude_calibration_foot.json")
    try:
        return json.load(open(p, encoding="utf-8"))["championnats"] if os.path.exists(p) else {}
    except (ValueError, KeyError):
        return {}


def reglages() -> dict:
    e5 = json.load(open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8"))["championnats"]
    e6 = json.load(open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8"))["championnats"]
    e8 = calibration_968()
    out = {}
    for div, v in e5.items():
        r, rc = v["reglages"], e6.get(div, {})
        out[div] = {"xi": r["xi"], "pen": r["pen"], "delta": r["delta"],
                    "w": r["w_C"] if v["modele_retenu"] == "C" else 0.0,
                    "recalage": {"alpha": rc.get("recalage", {}).get("alpha", 1.0),
                                 "binaires": rc.get("recalage", {}).get("binaires", {})},
                    "recales": set(rc.get("recalage_retenu", [])),
                    "publiables": list(e8.get(div, {}).get("publiables_945_946", rc.get("publiables", [])))}
    return out


def pistes_956() -> dict:
    """956 : les pistes retenues par l'étude des améliorations (aujourd'hui : relégués de Ligue 1 en Ligue 2)."""
    p = os.path.join(ICI, "etude_ameliorations_foot.json")
    if not os.path.exists(p):
        return {}
    out = {}
    for div, v in json.load(open(p, encoding="utf-8"))["championnats"].items():
        a = v.get("pistes", {}).get("A", {})
        if a.get("retenue") and a.get("applicable"):
            out[div] = {"autre": a["autre_division"], **a["appris"]}
    return out


def priors_autre_division(div: str, ch: MO.Championnat, cur: str, promus: set) -> dict | None:
    """956 : a priori des équipes venues de l'autre division (force mesurée là-bas la saison passée)."""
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


def nouveaux_954() -> dict:
    """954 : paramètres gelés et pronostics publiables de l'étude des nouveaux pronostics, par championnat."""
    try:
        out = NF.parametres()
    except (OSError, ValueError, KeyError):
        return {}
    for div, v in calibration_968().items():             # 968 : les listes jugées avec le nouveau test
        if div in out and "publiables_954" in v:
            out[div]["publiables"] = list(v["publiables_954"])
    return out


def historique() -> dict:
    p = os.path.join(ICI, "bilan_historique_foot.json")
    return json.load(open(p, encoding="utf-8"))["championnats"] if os.path.exists(p) else {}


def principal(pub: list) -> str | None:
    return "1n2" if "1n2" in pub else (pub[0] if pub else None)


def valeur_principale(p: dict, marche: str) -> float:
    if marche == "1n2":
        return max(p["1n2"].values())
    v = p[marche]
    return max(v, 1 - v)


def note_fiabilite(hist_div: dict, p: dict, marche: str, joues_min: int, promu: bool) -> int | None:
    fi = (hist_div or {}).get("fiabilite", {})
    if not marche or fi.get("marche") != marche or marche not in p:
        return None
    v = 100 * valeur_principale(p, marche)
    ecart = None
    for t in fi.get("tranches", []):
        lo, hi = (int(x) for x in t["tranche"].split("-"))
        if lo <= v < hi or (hi == 100 and v >= 100):
            ecart = abs(t["annonce"] - t["realise"])
    if ecart is None:                                   # tranche trop rare dans l'historique : prudence
        ecart = 8.0
    note = 100 - 4 * ecart - 4 * max(0, 6 - joues_min) - (5 if promu else 0)
    return int(max(0, min(100, round(note))))


def naif(ch: MO.Championnat, coupure: int) -> dict:
    m = (ch.j < coupure) & (ch.j >= coupure - 3 * 365)
    bd, be = ch.bd[m], ch.be[m]
    if not len(bd):
        return {}
    return {"1": float(np.mean(bd > be)), "N": float(np.mean(bd == be)), "2": float(np.mean(bd < be)),
            "plus1.5": float(np.mean(bd + be > 1.5)), "plus2.5": float(np.mean(bd + be > 2.5)),
            "plus3.5": float(np.mean(bd + be > 3.5)), "btts": float(np.mean((bd > 0) & (be > 0)))}


def predire_div(div: str, reg: dict, calendrier: list, aujourd_hui: dt.date, publiables=None,
                hist_div=None) -> list[dict]:
    pub = list(reg["publiables"] if publiables is None else publiables)
    a_venir = [c for c in calendrier if c[0] == div and c[1] >= aujourd_hui.isoformat()]
    if not a_venir or not pub:
        return []
    ch = MO.Championnat(CO.charger(div))
    cur = CO.saison_en_cours(aujourd_hui)
    equipes = set(ch.equipes_saison.get(cur, set())) | {c[3] for c in a_venir} | {c[4] for c in a_venir}
    promus = ch.promus(cur, equipes)
    for e in equipes:                                   # équipe jamais vue dans ce championnat : promue
        if e not in ch.idx:
            promus.add(e)
    coupure = aujourd_hui.toordinal()
    priors = priors_autre_division(div, ch, cur, promus)
    if priors:                                          # 956 : Ligue 2, les relégués de Ligue 1
        par = V2.ajuster_v2(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus,
                            a_predire=equipes & set(ch.idx), priors=priors)
    else:
        par = MO.ajuster(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus,
                         a_predire=equipes & set(ch.idx))
    if par is None:
        return []
    n954 = nouveaux_954().get(div, {})
    pub954 = set(n954.get("publiables", []))
    comptes = {}
    for fam, cle in (("corners", "corners"), ("cartons", "jaunes")):   # 954 : corners et cartons jaunes
        if any(x.startswith(cle + "_") for x in pub954) and n954.get(fam):
            cc = NF.Comptes(CO.charger(div), fam)
            comptes[cle] = NF.pronostics_comptes(cc, coupure, [(c[3], c[4]) for c in a_venir], n954[fam])
    par["delta_inconnu"] = reg["delta"]
    nv = naif(ch, coupure)
    joues = {}
    for k in range(len(ch.j)):
        if ch.saison[k] == cur:
            for g in (ch.dom[k], ch.ext[k]):
                joues[ch.equipes[g]] = joues.get(ch.equipes[g], 0) + 1
    marche = principal(pub)
    sortie = []
    for c in a_venir:
        _, date, heure, dom, ext = c
        lam, mu = MO.buts_attendus(par, ch, dom, ext)
        p = RC.recaler({"p": MO.marches(MO.grille(lam, mu, par["rho"]))}, reg["recalage"], reg["recales"])["p"]
        pp = {}
        for m in pub:
            if m == "1n2":
                pp[m] = {"1": round(p["1"], 4), "N": round(p["N"], 4), "2": round(p["2"], 4)}
            elif m == "btts":
                pp[m] = round(p["btts"], 4)
            else:
                pp[m] = round(p["plus"][float(m[4:])], 4)
        m = {"id": f"{div}:{date}:{dom}:{ext}", "div": div, "comp": CO.DIVS[div], "date": date, "heure": heure,
             "debut": debut_utc(date, heure), "dom": dom, "ext": ext, "buts": [round(lam, 2), round(mu, 2)], "p": pp,
             "_nv": nv}
        if "1n2" in pub:
            m["scores"] = p["scores"][:3]
        if pub954:                                         # 954 : les nouveaux pronostics jugés publiables
            g = MO.grille(lam, mu, par["rho"])
            q1 = {k: p[k] for k in "1N2"} if n954.get("double_chance_recalee") else None
            x = NF.depuis_grille(g, q1)
            mt = NF.mi_temps(lam, mu, n954["mi_temps"]["kappa"], n954["mi_temps"].get("rho", 0.0)) if n954.get("mi_temps") else None
            i = a_venir.index(c)
            for k in sorted(pub954):
                if k in x:
                    pp[k] = round(x[k], 4)
                elif k == "mt_1n2" and mt:
                    pp[k] = {r: round(mt[r], 4) for r in "1N2"}
                elif k.startswith("mt_plus") and mt:
                    pp[k] = round(mt["plus"][float(k[7:])], 4)
                else:
                    cle, _, quoi = k.partition("_")
                    lst = comptes.get(cle) or []
                    if i < len(lst):
                        if quoi == "le_plus":
                            pp[k] = {"1": round(lst[i]["dom"], 4), "N": round(lst[i]["egal"], 4), "2": round(lst[i]["ext"], 4)}
                        elif quoi.startswith("plus"):
                            pp[k] = round(lst[i]["plus"][float(quoi[4:])], 4)
            for cle in comptes:
                if i < len(comptes[cle]):
                    m["attendu_" + cle] = round(comptes[cle][i]["attendu"], 1)
        m["rho"] = round(par["rho"], 4)                   # 957 : « Demande à l'algo » recalcule la grille dans la page
        jm, pr = min(joues.get(dom, 0), joues.get(ext, 0)), dom in promus or ext in promus
        n2 = FI.note_v2(div, marche, pp.get(marche), jm, pr) if marche else None   # 960 : la note mesurée, là où retenue
        m["fiab"] = n2 if n2 is not None else note_fiabilite(hist_div, pp, marche, jm, pr)
        sortie.append(m)
    return sortie


# ------------------------------------------------------------------ suivi, bilan, retrait
def calendrier() -> list:
    """Le calendrier de football-data (la semaine), complété (953) par celui d'ESPN (3 semaines) : un match ESPN n'est
    ajouté que si la même affiche n'est pas déjà annoncée à 3 jours près."""
    def lire(nom):
        p = os.path.join(CO.BRUT, nom)
        try:
            return json.load(open(p, encoding="utf-8"))["matchs"] if os.path.exists(p) else []
        except (ValueError, KeyError):
            return []
    cal = lire("calendrier.json")
    for c in lire("calendrier_espn.json"):
        if not any(x[0] == c[0] and x[3] == c[3] and x[4] == c[4] and _jours(x[1], c[1]) <= 3 for x in cal):
            cal.append(c)
    return sorted(cal, key=lambda c: (c[1], c[2], c[0]))


def resultats() -> dict:
    """Les scores connus : football-data, puis (953) les résultats rapides d'ESPN déjà traduits en noms football-data."""
    out = {}
    p = os.path.join(CO.BRUT, "rapides.json")
    if os.path.exists(p):
        try:
            out.update(json.load(open(p, encoding="utf-8")).get("resultats", {}))
        except ValueError:
            pass
    for div in CO.DIVS:
        for s in CO.charger(div)["saisons"].values():
            for r in s:
                out[f"{div}:{r[0]}:{r[2]}:{r[3]}"] = [r[4], r[5]]
    out.update(resultats_coupes())
    return out


def resultats_coupes(doc_coupes: dict | None = None) -> dict:
    """983 : les scores des matchs de coupe terminés (ESPN), sous l'identifiant du site « coupe:date:domicile:extérieur »
    (date de Londres, comme les championnats)."""
    import espn_foot as ES
    if doc_coupes is None:
        try:
            doc_coupes = ES.charger_coupes()
        except (OSError, ValueError, EOFError):
            return {}
    out = {}
    for c in COUPES:
        for m in ((doc_coupes or {}).get("matchs", {}).get(c) or {}).values():
            if len(m) >= 6 and m[5] == "post" and m[3] is not None and m[4] is not None:
                out[f"{c}:{ES.jour_londres(m[0])}:{m[1]}:{m[2]}"] = [int(m[3]), int(m[4])]
    return out


# ------------------------------------------------------------------ 983 : les Coupes d'Europe
def etude_coupes() -> dict:
    """L'étude des coupes v2, seulement si elle a JUGÉ ; sinon {} : rien n'est publié pour les coupes."""
    p = os.path.join(ICI, "etude_coupes_v2_foot.json")
    try:
        doc = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if doc.get("etat") != "juge" or not doc.get("parametres") or not doc.get("parametres_forme"):
        return {}
    return doc


# 986 (Lucas, 14/12/2026 : « publier en rodage, exception ») — étude v2 : Ligue des champions 1N2, gain +0,091 (moitiés
# +0,117 / +0,079), pente 1,10 [0,93 ; 1,27] acceptée, mais ECE 0,0319 pour un seuil de 0,0293 → refusé par la règle.
# Publié quand même, en rodage, comme exception assumée (comme la pente Grand Chelem du tennis) ; la règle de retrait
# par coupe (dès 150 matchs suivis, paliers de 50) reste le juge. Seulement quand l'étude a jugé.
EXCEPTIONS_COUPES = {"CL": ["1n2"]}


def publiables_coupes(etude: dict, retires: dict | None = None) -> dict:
    """{coupe: pronostics publiés} = ceux de l'étude (+ les exceptions de Lucas une fois l'étude jugée), moins les
    retirés ; seules les coupes qui en ont eu au moins un."""
    out = {}
    juge = (etude or {}).get("etat") == "juge"
    for c in COUPES:
        pub = list(((etude or {}).get("coupes", {}).get(c) or {}).get("publiables", []))
        if juge and c in (etude or {}).get("coupes", {}):
            pub = [m for m in ("1n2", "plus2.5", "btts") if m in pub or m in EXCEPTIONS_COUPES.get(c, [])] + \
                  [m for m in pub if m not in ("1n2", "plus2.5", "btts")]
        if pub:
            out[c] = [m for m in pub if m not in (retires or {}).get(c, [])]
    return out


def predire_coupes(etude: dict, doc_coupes: dict, noms: dict, maintenant: str, aujourd_hui: dt.date,
                   publiables: dict, charger=None) -> list[dict]:
    """Les matchs de coupe à venir (21 jours) avec les % du modèle de coupe recalé, pour les pronostics publiés.

    Même chemin que l'étude : chaque équipe prend sa force de championnat du lundi (ou le niveau « inconnu »), sa
    forme de coupe sur les matchs joués depuis l'avant-dernière saison, les paramètres et le recalage gelés."""
    import coupes_foot as CF
    import coupes_v2_foot as C2
    import espn_foot as ES
    import etude_coupes_foot as EC
    import etude_coupes_v2_foot as E2
    actives = [c for c, pub in publiables.items() if pub and c in etude["parametres"]["coupes"]]
    fin = (aujourd_hui + dt.timedelta(days=JOURS_COUPES)).isoformat()
    a_venir = []
    for c in actives:
        for _id, m in sorted(((doc_coupes or {}).get("matchs", {}).get(c) or {}).items()):
            if len(m) < 6 or m[5] != "pre" or not m[1] or not m[2] or not (maintenant < str(m[0])) or str(m[0])[:10] > fin:
                continue
            if any(f in str(n).lower() for n in (m[1], m[2]) for f in FICTIFS):
                continue
            o = MO.jour(str(m[0])[:10])
            a_venir.append({"coupe": c, "o": o, "L": CF.lundi(o), "s": CF.saison_du(str(m[0])[:10]), "dom": m[1],
                            "ext": m[2], "x": None, "y": None, "debut": str(m[0])})
    if not a_venir:
        return []
    charger = charger or CO.charger
    regl = etude.get("reglages_championnats", {})
    championnats = {}
    for d in regl:
        ch = MO.Championnat(charger(d))
        if len(ch.j):
            championnats[d] = ch
    tous = EC.matchs_joues(doc_coupes, [c for c in COUPES if c in etude["parametres_forme"]["coupes"]])
    depuis = C2.annee(CF.saison_du(aujourd_hui.isoformat())) - 2
    passes = [m for m in tous if C2.annee(m["s"]) >= depuis]
    lignes = C2.preparer(passes + a_venir, championnats, regl, noms)
    avec = C2.formes(lignes, etude["parametres_forme"], etude.get("options"), etude.get("k_forme", C2.K_FORME))
    naif = E2.reference_naive(tous, COUPES, E2.NAIF_SECOURS)
    p1 = etude["parametres"]
    sortie = []
    for m, l in zip(a_venir, avec[len(passes):]):
        c = m["coupe"]
        pub = publiables[c]
        lam, mu = C2.attendus(p1, l)
        p = C2.recaler(MO.marches(MO.grille(lam, mu, p1["rho"])), (etude.get("recalage") or {}).get(c))
        pp = {}
        for k in pub:
            if k == "1n2":
                pp[k] = {"1": round(p["1"], 4), "N": round(p["N"], 4), "2": round(p["2"], 4)}
            elif k == "btts":
                pp[k] = round(p["btts"], 4)
            else:
                pp[k] = round(p["plus"][float(k[4:])], 4)
        d = dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00"))
        date, heure = ES.jour_londres(m["debut"]), d.astimezone(LONDRES).strftime("%H:%M")
        nv = naif(c, l["L"]) or {}
        x = {"id": f"{c}:{date}:{m['dom']}:{m['ext']}", "div": c, "comp": COUPES[c], "date": date, "heure": heure,
             "debut": d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "dom": m["dom"], "ext": m["ext"],
             "buts": [round(lam, 2), round(mu, 2)], "p": pp, "rho": round(p1["rho"], 4), "rodage": True,
             "_nv": {("plus2.5" if k == 2.5 else k): v for k, v in nv.items()}}
        if "1n2" in pub:
            x["scores"] = p["scores"][:3]
        sortie.append(x)
    return sortie


def _jours(a: str, b: str) -> int:
    return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days)


def details() -> dict:
    """963 : mi-temps, corners et cartons jaunes de chaque match joué (football-data seulement : ESPN n'en donne pas)."""
    out = {}
    for div in CO.DIVS:
        for s in CO.charger(div)["saisons"].values():
            for r in s:
                d = {k: [r[i], r[i + 1]] for k, i in (("mt", 6), ("corners", 12), ("jaunes", 14))
                     if r[i] is not None and r[i + 1] is not None}
                if d:
                    out[f"{div}:{r[0]}:{r[2]}:{r[3]}"] = d
    return out


def suivre(suivi: dict, matchs: list[dict], maintenant: str, res: dict, det: dict | None = None) -> dict:
    """Le dernier % publié avant le coup d'envoi est figé ; le score est ajouté quand il est connu.
    Revue 949 : un match reporté (même affiche, autre date à 10 jours au plus) remplace l'ancienne entrée tant que
    celle-ci n'a pas de score ; un résultat publié à une autre date que celle prévue (± 7 jours) est quand même relié."""
    for m in matchs:
        if m["debut"] > maintenant:
            for k2 in [k for k, v in suivi.items() if not k.startswith("_") and k != m["id"] and "score" not in v
                       and v.get("div") == m["div"] and v.get("dom") == m["dom"] and v.get("ext") == m["ext"]
                       and _jours(v["date"], m["date"]) <= 10]:
                del suivi[k2]
            suivi[m["id"]] = {k: m[k] for k in ("div", "date", "heure", "debut", "dom", "ext", "p", "buts")}
            suivi[m["id"]]["nv"] = {k: round(v, 4) for k, v in m.get("_nv", {}).items()}
            if m.get("fiab") is not None:
                suivi[m["id"]]["fiab"] = m["fiab"]
    par_affiche: dict = {}
    for k, sc in res.items():
        div, date, dom, ext = k.split(":", 3)
        par_affiche.setdefault((div, dom, ext), []).append((date, sc))
    for k, v in suivi.items():                         # 963 : les détails arrivent parfois après le score (ESPN)
        if not k.startswith("_") and det and "details" not in v:
            cle = k if k in det else (f"{v['div']}:{v['joue_le']}:{v['dom']}:{v['ext']}" if v.get("joue_le") else None)
            if cle in det:
                v["details"] = det[cle]
    for k, v in suivi.items():
        if k.startswith("_") or "score" in v:
            continue
        if k in res:
            v["score"] = res[k]
        elif v["debut"] <= maintenant:
            proches = [(_jours(d, v["date"]), d, sc) for d, sc in par_affiche.get((v["div"], v["dom"], v["ext"]), [])
                       if _jours(d, v["date"]) <= 7]
            if proches:
                _, d, sc = min(proches)
                v["score"], v["joue_le"] = sc, d
        if det and "details" not in v and "score" in v:
            cle = k if k in det else f"{v['div']}:{v.get('joue_le', '')}:{v['dom']}:{v['ext']}"
            if cle in det:
                v["details"] = det[cle]
    return suivi


def migrer(suivi: dict) -> dict:
    """952 : le premier passage (paquet 947/948) a écrit un suivi court {date, p, buts}. On complète ces entrées à partir
    de leur identifiant « div:date:domicile:extérieur » (heure inconnue : midi à Londres), sans toucher au % figé."""
    for k, v in suivi.items():
        if k.startswith("_") or not isinstance(v, dict) or "debut" in v:
            continue
        morceaux = k.split(":", 3)
        if len(morceaux) != 4:
            continue
        div, date, dom, ext = morceaux
        v.setdefault("div", div)
        v.setdefault("date", date)
        v.setdefault("dom", dom)
        v.setdefault("ext", ext)
        v.setdefault("heure", "")
        v.setdefault("nv", {})
        v["debut"] = debut_utc(v["date"], v["heure"])
    return suivi


ISSUES_SCORE = {"btts": lambda x, y: x > 0 and y > 0, "1N": lambda x, y: x >= y, "N2": lambda x, y: x <= y,
                "12": lambda x, y: x != y, "dom_marque": lambda x, y: x > 0, "ext_marque": lambda x, y: y > 0,
                "dom_sans_encaisser": lambda x, y: y == 0, "ext_sans_encaisser": lambda x, y: x == 0}


def issue_suivi(marche: str, v: dict):
    """963 : l'issue d'un pronostic suivi, ou None s'il ne peut pas encore être jugé (détail manquant)."""
    if jugeable(marche):
        return _issue(marche, v["score"])
    d = v.get("details") or {}
    if marche.startswith("mt_") and "mt" in d:
        a, b = d["mt"]
        return ("1" if a > b else "N" if a == b else "2") if marche == "mt_1n2" else a + b > float(marche[7:])
    for cle in ("corners", "jaunes"):
        if marche.startswith(cle + "_") and cle in d:
            a, b = d[cle]
            if marche == cle + "_le_plus":
                return "1" if a > b else "N" if a == b else "2"
            return a + b > float(marche[len(cle) + 5:])
    return None


def jugeable(marche: str) -> bool:
    """Les pronostics que le score final suffit à juger (954 : mi-temps, corners et cartons à part)."""
    return marche == "1n2" or marche in ISSUES_SCORE or (marche.startswith("plus") and marche[4:].replace(".", "").isdigit())


def _issue(marche: str, score) -> bool | str:
    x, y = score
    if marche == "1n2":
        return "1" if x > y else ("N" if x == y else "2")
    if marche in ISSUES_SCORE:
        return ISSUES_SCORE[marche](x, y)
    return x + y > float(marche[4:])


def _ll(marche: str, p, o) -> float:
    if marche == "1n2":
        return -math.log(max(p[o], 1e-9))
    q = min(max(p, 1e-9), 1 - 1e-9)
    return -math.log(q if o else 1 - q)


def bilan_direct(suivi: dict) -> dict:
    """Par championnat : les matchs suivis depuis le lancement (le % figé avant le match contre le résultat)."""
    out = {}
    for k, v in suivi.items():
        if k.startswith("_") or "score" not in v:
            continue
        b = out.setdefault(v["div"], {"n": 0, "n1n2": 0, "favori_ok": 0, "brier": 0.0, "cal": {}, "marches": {}})
        b["n"] += 1
        for marche, p in v["p"].items():
            o = issue_suivi(marche, v)
            if o is None:
                continue
            if isinstance(p, dict) and marche != "1n2":    # 963 : mi-temps, qui obtient le plus de corners
                mm = b["marches"].setdefault(marche, {"n": 0, "ok": 0, "brier": 0.0})
                mm["n"] += 1
                mm["ok"] += max("1N2", key=lambda r: p[r]) == o
                mm["brier"] += sum((p[r] - (r == o)) ** 2 for r in "1N2")
                continue
            if marche == "1n2":
                b["n1n2"] += 1
                b["favori_ok"] += max("1N2", key=lambda r: p[r]) == o
                b["brier"] += sum((p[r] - (r == o)) ** 2 for r in "1N2")
                for r in "1N2":
                    t = min(int(p[r] * 10), 9)
                    c = b["cal"].setdefault(t, [0, 0.0, 0])
                    c[0] += 1
                    c[1] += p[r]
                    c[2] += r == o
            else:
                mm = b["marches"].setdefault(marche, {"n": 0, "ok": 0, "brier": 0.0})
                mm["n"] += 1
                mm["ok"] += (p >= 0.5) == o
                mm["brier"] += (p - o) ** 2
    final = {}
    for div, b in out.items():
        f = {"n": b["n"], "rodage": b["n"] < 30, "n_1n2": b["n1n2"]}
        if b["n1n2"]:
            f["favori_gagne"] = round(100 * b["favori_ok"] / b["n1n2"], 1)
            f["brier_1n2"] = round(b["brier"] / b["n1n2"], 4)
            f["calibration_1n2"] = [{"tranche": f"{10 * t}-{10 * t + 10}", "n": c[0],
                                     "annonce": round(100 * c[1] / c[0], 1), "realise": round(100 * c[2] / c[0], 1)}
                                    for t, c in sorted(b["cal"].items())]
        f["marches"] = {m: {"n": x["n"], "vu_juste": round(100 * x["ok"] / x["n"], 1),
                            "brier": round(x["brier"] / x["n"], 4)} for m, x in b["marches"].items() if x["n"]}
        final[div] = f
    return final


def retraits(suivi: dict, anciens: dict | None = None) -> dict:
    """Règle de retrait (949, revue) : jugée UNE fois par palier de 100 matchs suivis (300, 400, 500…), pas à chaque
    passage ; retrait si la log loss est pire que le naïf de plus de 2 erreurs types. Un retrait reste acquis.
    983 : pour une Coupe d'Europe (publiée en rodage), dès 150 matchs suivis puis par paliers de 50 (150, 200, 250…).
    anciens : {div: [marchés retirés], "_paliers": {"div:marché": dernier palier jugé}}."""
    ecarts: dict = {}
    for k, v in suivi.items():
        if k.startswith("_") or "score" not in v or not v.get("nv"):
            continue
        for marche, p in v["p"].items():
            if not jugeable(marche):
                continue
            o = _issue(marche, v["score"])
            if marche == "1n2":
                if not all(r in v["nv"] for r in "1N2"):
                    continue
                nv = {r: v["nv"][r] for r in "1N2"}
            else:
                nv = v["nv"].get(marche)
                if nv is None:
                    continue
            ecarts.setdefault((v["div"], marche), []).append((v["debut"], _ll(marche, p, o) - _ll(marche, nv, o)))
    anciens = anciens or {}
    out = {d: list(m) for d, m in anciens.items() if not d.startswith("_")}
    paliers = dict(anciens.get("_paliers", {}))
    for (div, marche), e in ecarts.items():
        mini, pas = (RETRAIT_COUPES_MIN, RETRAIT_COUPES_PAS) if div in COUPES else (RETRAIT_MIN, 100)   # 983
        palier = (len(e) // pas) * pas
        cle = f"{div}:{marche}"
        if palier < mini or palier <= paliers.get(cle, 0):
            continue
        x = np.array([d for _, d in sorted(e)[:palier]])
        paliers[cle] = palier
        if x.mean() > RETRAIT_Z * x.std(ddof=1) / math.sqrt(len(x)) and marche not in out.setdefault(div, []):
            out[div].append(marche)
    out = {d: m for d, m in out.items() if m}
    if paliers:
        out["_paliers"] = paliers
    return out


def offerts_du_jour(matchs: list[dict], suivi: dict, jour: str) -> list[str]:
    """Deux matchs offerts par jour (heure de Paris). Un match déjà offert le reste ; tant qu'il en manque (calendrier
    incomplet au premier passage), les passages suivants complètent (revue 949)."""
    off = suivi.setdefault("_offerts", {})
    deja = list(off.get(jour, []))
    if len(deja) < 2:
        du_jour = [m for m in matchs if m["id"] not in deja and dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00"))
                   .astimezone(PARIS).date().isoformat() == jour]
        rang = lambda d: ORDRE_OFFERTS.index(d) if d in ORDRE_OFFERTS else len(ORDRE_OFFERTS)   # 983 : les coupes après
        du_jour.sort(key=lambda m: (rang(m["div"]), m["debut"]))
        deja += [m["id"] for m in du_jour[:2 - len(deja)]]
        if deja:
            off[jour] = deja
    for j in [j for j in off if j < (dt.date.fromisoformat(jour) - dt.timedelta(days=30)).isoformat()]:
        del off[j]
    return deja


def termines(suivi: dict, aujourd_hui: dt.date, maintenant: str = "") -> list[dict]:
    """Les matchs commencés des 14 derniers jours : avec le score (« fini ») ou en attente du résultat."""
    lim = (aujourd_hui - dt.timedelta(days=JOURS_TERMINES)).isoformat()
    out = []
    for k, v in suivi.items():
        if k.startswith("_") or v["date"] < lim or ("score" not in v and v["debut"] > maintenant):
            continue
        m = {"id": k, "comp": CO.DIVS.get(v["div"]) or COUPES.get(v["div"], v["div"]), "fini": "score" in v,
             **{c: v[c] for c in ("div", "date", "heure", "debut", "dom", "ext", "p", "buts") if c in v}}
        if "score" in v:
            m["score"] = v["score"]
        else:
            m["attente"] = True
        if "fiab" in v:
            m["fiab"] = v["fiab"]
        if v["div"] in COUPES:
            m["rodage"] = True
        out.append(m)
    return out


def versions(matchs: list[dict], fini: list[dict], regs: dict, retires: dict, hist: dict, direct: dict,
             offerts: list[str], maj: str, coupes: dict | None = None) -> dict:
    champs = {}
    for d, r in regs.items():
        pub = [m for m in r["publiables"] if m not in retires.get(d, [])]
        h = hist.get(d, {})
        champs[d] = {"nom": CO.DIVS[d], "slug": SLUGS[d], "publiables": pub, "retires": retires.get(d, []),
                     "nouveaux": sorted(nouveaux_954().get(d, {}).get("publiables", [])),   # 954
                     "historique": {k: h[k] for k in ("saisons", "n", "brier_1n2", "brier_1n2_naif", "favori_gagne",
                                                       "calibration_1n2", "marches") if k in h},
                     "direct": direct.get(d, {"n": 0, "rodage": True})}
    for c, v in (coupes or {}).items():                 # 983 : les Coupes d'Europe, comme des championnats « en rodage »
        champs[c] = {"nom": COUPES[c], "slug": SLUGS_COUPES[c], "publiables": list(v.get("publiables", [])),
                     "retires": retires.get(c, []), "nouveaux": [], "historique": v.get("historique", {}),
                     "direct": direct.get(c, {"n": 0, "rodage": True}), "coupe": True, "en_rodage": True}
    base = {"maj": maj, "paquet": 949, "championnats": champs, "offerts": offerts,
            "fiabilite": "note v1 : 100 − 4 × l'écart annoncé / réalisé de la tranche sur 2022-2026, moins les "
                         "matchs manquants (sous 6) et les promus"}
    propres = [{k: v for k, v in m.items() if not k.startswith("_")} for m in matchs]
    plus = {**base, "acces": "plus", "matchs": propres + fini}
    comp, libre = [], []
    for m in propres:
        marche = principal(champs[m["div"]]["publiables"]) if m["div"] in champs else principal(list(m.get("p", {})))
        mc = {k: v for k, v in m.items() if k not in ("p", "buts", "scores", "fiab", "rho", "attendu_corners", "attendu_jaunes")}
        if marche:
            mc["p"] = {marche: m["p"][marche]}
        mc["verrou"] = True
        if m["id"] in offerts:                           # revue 949 : un offert est entier pour tous, compte compris
            comp.append({**m, "offert": True})
            libre.append({**m, "offert": True})
        else:
            comp.append(mc)
            libre.append({k: v for k, v in mc.items() if k != "p"})
    # un match commencé, sans accès Plus : au plus le % principal publié avant le match (règle du tennis, 23/11/2026)
    fini_l = []
    for m in fini:
        marche = principal(list(m.get("p", {})))
        fini_l.append({**{k: v for k, v in m.items() if k not in ("p", "buts", "scores", "fiab", "attendu_corners", "attendu_jaunes")},
                       **({"p": {marche: m["p"][marche]}} if marche else {})})
    return {"plus": plus, "compte": {**base, "acces": "compte", "matchs": comp + fini_l},
            "libre": {**base, "acces": "libre", "matchs": libre + fini_l}}


def main(argv: list[str]) -> int:
    maintenant_dt = dt.datetime.now(dt.timezone.utc)
    maintenant = maintenant_dt.strftime("%Y-%m-%dT%H:%MZ")
    auj = maintenant_dt.astimezone(PARIS).date()
    regs, hist = reglages(), historique()
    cal = calendrier()
    r2 = None
    if os.environ.get("R2_ACCESS_KEY_ID") and ("--local" not in argv or "--r2" in argv):
        import r2_io
        r2 = r2_io.client(quiet=True)

    def lire(cle):
        brut = r2.get(cle) if r2 else None
        if not brut:
            return {}
        try:
            return json.loads(brut)
        except ValueError:                               # revue 949 : jamais réécrire un suivi illisible par du vide
            raise SystemExit(f"{cle} illisible au coffre : arrêt sans rien écrire (à vérifier à la main).")

    suivi, anciens = migrer(lire(CLE_SUIVI)), lire(CLE_RETRAITS)
    retraits_doc = retraits(suivi, anciens)
    retires = {d: m for d, m in retraits_doc.items() if not d.startswith("_")}
    matchs = []
    for div, reg in regs.items():
        pub = [m for m in reg["publiables"] if m not in retires.get(div, [])]
        ms = predire_div(div, reg, cal, auj, pub, hist.get(div))
        print(f"{div} {CO.DIVS[div]} : {len(ms)} matchs · publiés : {', '.join(LIB[x] for x in pub) or 'aucun'}"
              + (f" · retirés : {', '.join(retires[div])}" if retires.get(div) else ""), flush=True)
        matchs += ms
    # 983 : les Coupes d'Europe (jamais bloquant pour les championnats)
    coupes_pub: dict = {}
    etu = etude_coupes()
    if etu:
        try:
            import espn_foot as ES
            pubs = publiables_coupes(etu, retires)
            mc = predire_coupes(etu, ES.charger_coupes(), ES.charger_noms(), maintenant, auj, pubs)
            matchs += mc
            for c, pub in pubs.items():
                coupes_pub[c] = {"publiables": pub, "historique": etu["coupes"][c].get("historique", {})}
                print(f"{c} {COUPES[c]} (en rodage) : {sum(1 for m in mc if m['div'] == c)} matchs · publiés : "
                      f"{', '.join(LIB[x] for x in pub) or 'aucun'}"
                      + (f" · retirés : {', '.join(retires[c])}" if retires.get(c) else ""), flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::Coupes d'Europe : prévisions impossibles ({type(e).__name__} : {e})", flush=True)
    else:
        print("Coupes d'Europe : étude v2 pas encore jugée — rien n'est publié pour les coupes.", flush=True)
    matchs = [m for m in matchs if m["debut"] > maintenant]
    matchs.sort(key=lambda m: (m["debut"], m["div"]))
    suivi = suivre(suivi, matchs, maintenant, resultats(), details())
    offerts = offerts_du_jour(matchs, suivi, auj.isoformat())
    V = versions(matchs, termines(suivi, auj, maintenant), regs, retires, hist, bilan_direct(suivi), offerts, maintenant,
                 coupes=coupes_pub)
    if "--local" in argv:
        dossier = argv[argv.index("--local") + 1]
        os.makedirs(dossier, exist_ok=True)
        for nom, d in V.items():
            with open(os.path.join(dossier, {"plus": "foot.json"}.get(nom, f"foot_{nom}.json")), "w",
                      encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    if r2 is None:
        print("R2 absent : rien d'envoyé.")
        return 0
    T = "application/json; charset=utf-8"
    p_noms = os.path.join(CO.BRUT, "noms_espn.json")      # 953 : la table des noms, pour le direct du worker
    if os.path.exists(p_noms):
        r2.put("site/algo/foot_noms.json", open(p_noms, "rb").read(), content_type=T)
    for nom, cle in CLES.items():
        r2.put(cle, json.dumps(V[nom], ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T)
    r2.put(CLE_SUIVI, json.dumps(suivi, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T)
    r2.put(CLE_RETRAITS, json.dumps(retraits_doc, ensure_ascii=False).encode("utf-8"), content_type=T)
    n_j = sum(1 for k, v in suivi.items() if not k.startswith("_") and "score" in v)
    print(f"✅ {len(matchs)} matchs à venir · offerts : {', '.join(offerts) or 'aucun'} · suivi : {n_j} matchs jugés")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
