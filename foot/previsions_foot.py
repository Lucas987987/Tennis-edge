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

COUPES D'EUROPE, TROISIÈME ÉTAPE (987, demande de Lucas du 14/12/2026) — règles dans foot/coupes_v3_foot.py et
foot/etude_coupes_v3_foot.py, écrites avant le code :
  - FANTÔME : si l'étude v3 a livré un candidat, chaque match de coupe reçoit aussi les % du candidat, figés au coup
    d'envoi dans le suivi privé (clé « fant »), jamais écrits dans les documents du site. À 150 matchs suivis, une
    seule fois par pronostic : bascule si le candidat fait mieux de plus de 2 erreurs types, sinon on garde ; état au
    coffre (prive/foot/fantome.json), annonce dans « journal_coupes » des documents.
  - NOUVEAUX PRONOSTICS de coupe (plus de 1,5 / 3,5 buts, double chance, écart, score exact, mi-temps,
    qualification) : seulement ceux que l'étude v3 a jugés publiables, « en rodage ».
  - STATISTIQUES DESCRIPTIVES d'un match (foot/stats_coupes_foot.py), classements, résultats, buteurs, passeurs,
    cartons et chronologie (foot/classements_foot.py) : des faits, jamais un % ; visibles selon la version.

COUPES D'EUROPE, QUATRIÈME ÉTAPE (993) — règle dans foot/coupes_v4_foot.py et foot/etude_coupes_v4_foot.py, écrite
avant le code : si l'étude v4 a livré un candidat (identifiant « 993-… » : tours préliminaires dans la forme de coupe,
correction des deux pronostics de buts, décidés sur l'apprentissage 2011-21 seulement), c'est LUI que le fantôme
suit à la place du candidat du 987. Les règles du fantôme ne changent pas ; comme prévu au 987, le changement de
candidat remet le fantôme à zéro (150 nouveaux matchs à suivre). Le modèle publié ne change pas.

SCORE À 90 MINUTES EN COUPE (988, règle complète dans foot/reglementaire_foot.py) : le score ESPN d'un match de coupe
inclut la prolongation, alors que les pronostics victoire / nul et de buts portent sur le temps réglementaire. Le
suivi juge donc un match de coupe allé en prolongation sur son score à 90 minutes quand il est connu ; sinon le match
est écarté du jugement de ces pronostics, et compté (« prolongation_ecartes » du bilan). La qualification reste jugée
sur le score final. Les études déjà jugées (966, 983, 987) ne sont pas relancées.

LE FOOT « COMPLET », SUITE (988) : classements des championnats ajoutés (« new leagues » et championnats lus sur ESPN,
saisons d'été sur l'année civile), clubs des coupes reliés à leur championnat (clé « clubs » du bloc d'une coupe),
bilan européen des clubs d'une coupe, buteurs / passeurs / cartons des saisons passées, records de la saison. Des
faits seulement, jamais un % de l'algo.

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
import chaine_foot as CF  # noqa: E402  (1108 : la chaîne de production partagée avec le bilan public)
import collecte_foot as CO  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import fiabilite_foot as FI  # noqa: E402
import modele_foot_v2 as V2  # noqa: E402
import nouveaux_foot as NF  # noqa: E402
import reglementaire_foot as RG  # noqa: E402

CLE_SUIVI = "prive/foot/suivi.json"
CLE_RETRAITS = "prive/foot/retraits.json"
CLE_FANTOME = "prive/foot/fantome.json"              # 987 : l'état du fantôme des coupes (candidat, jugements, bascules)
CLE_EQUIPES = "site/algo/foot/equipes.json"          # 1009 : effectifs et absents des équipes (public, lu par la page à la demande)
CLES = {"plus": "site/algo/foot.json", "compte": "site/algo/foot_compte.json", "libre": "site/algo/foot_libre.json"}
LIB = {"1n2": "Victoire / nul", "plus1.5": "Plus de 1,5 but", "plus2.5": "Plus de 2,5 buts",
       "plus3.5": "Plus de 3,5 buts", "btts": "Les deux équipes marquent",
       # 987 : les nouveaux pronostics de coupe
       "1N": "Domicile ou nul", "N2": "Nul ou extérieur", "12": "Pas de nul", "ecart_dom2": "Domicile par 2 buts ou plus",
       "ecart_ext2": "Extérieur par 2 buts ou plus", "score_exact": "Score exact", "mt_1n2": "Mi-temps",
       "mt_plus0.5": "But en 1re mi-temps", "mt_plus1.5": "Plus de 1,5 but en 1re mi-temps", "qualif": "Qualification"}
PRONOS_983 = ("1n2", "plus2.5", "btts")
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
         "F2": "ligue-2", "E1": "championship",
         "N1": "eredivisie", "P1": "liga-portugal", "B1": "pro-league", "T1": "super-lig"}   # 1246 : en rodage


def debut_utc(date: str, heure: str) -> str:
    """football-data donne l'heure de Londres ; sans heure, midi."""
    h, m = (heure.split(":") + ["0"])[:2] if heure else ("12", "0")
    d = dt.datetime.fromisoformat(date).replace(hour=int(h), minute=int(m), tzinfo=LONDRES)
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


# 1108 (21/12/2026, Lucas : « une seule source de vérité ») : la configuration et l'ajustement de production des
# championnats vivent dans foot/chaine_foot.py, lu aussi par le bilan public (foot/bilan_historique_foot.py), la table
# du radar et la série 1103 : ils ne peuvent plus diverger. Les fonctions ci-dessous gardent leur nom et leur résultat.
def calibration_968() -> dict:
    """968 : les listes de pronostics publiables jugées avec le nouveau test de calibration (etude_calibration_foot)."""
    return CF.calibration_968()


def reglages() -> dict:
    return CF.reglages()


def pistes_956() -> dict:
    """956 : les pistes retenues par l'étude des améliorations (aujourd'hui : relégués de Ligue 1 en Ligue 2)."""
    return CF.pistes_956()


def priors_autre_division(div: str, ch: MO.Championnat, cur: str, promus: set) -> dict | None:
    """956 : a priori des équipes venues de l'autre division (force mesurée là-bas la saison passée)."""
    return CF.priors_autre_division(div, ch, cur, promus)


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
    # 956 : Ligue 2, les relégués de Ligue 1 ; 1108 : l'ajustement de production partagé avec le bilan public
    par = CF.ajuster(ch, coupure, reg, promus, priors, a_predire=equipes & set(ch.idx))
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
        enj = None
        if reg.get("fin_1220"):                                 # 1220 : enjeux de fin de saison (classement du jour)
            import etude_fin_saison_foot as FS20
            enj = FS20.enjeu_match(ch, cur, dt.date.fromisoformat(str(date)[:10]), dom, ext)
        lam, mu, p = CF.probas_match(par, ch, dom, ext, reg,     # 1108 : la chaîne partagée avec le bilan public
                                     mois=int(str(date)[5:7]),   # 1219 : buts attendus selon le mois du match
                                     enjeu=enj, heure=heure)     # 1233 : heure du coup d'envoi
        pp = {}
        for m in pub:
            if m == "1n2":
                pp[m] = {"1": round(p["1"], 4), "N": round(p["N"], 4), "2": round(p["2"], 4)}
            elif m == "btts":
                pp[m] = round(p["btts"], 4)
            else:
                pp[m] = round(p["plus"][float(m[4:])], 4)
        m = {"id": f"{div}:{date}:{dom}:{ext}", "div": div, "comp": CO.publies()[div], "date": date, "heure": heure,
             "debut": debut_utc(date, heure), "dom": dom, "ext": ext, "buts": [round(lam, 2), round(mu, 2)], "p": pp,
             "_nv": nv}
        if "1n2" in pub:
            m["scores"] = p["scores"][:3]
        try:                                               # 1263 : le fantôme du profil (privé, jamais publié : clé « _ »)
            import fantome_profil_foot as FP
            pf = FP.calculer(div, p)
            if pf:
                m["_prof"] = pf
        except Exception:  # noqa: BLE001
            pass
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
        pf = profil_1262(div, pp)                         # 1262 : le « déjà vu » du profil (descriptif, ne change aucun %)
        if pf:
            m["profil"] = pf
        sortie.append(m)
    return sortie


# ------------------------------------------------------------------ 1262 : le profil du match
_PROFIL_1262: dict | None = None


def profil_1262(div: str, pp: dict) -> dict | None:
    """1262 (01/01/2027, Lucas : « voir les différents % que l'algo estime ») — le « déjà vu » du PROFIL du match (foot/
    etude_profil_lignes_foot.py → foot/profil_lignes_foot.json) : sur les saisons rejouées 2022-23 → 2025-26, les matchs
    dont les % « plus de 2,5 buts » et « les deux marquent » annoncés tombaient dans les mêmes tranches de 10 points ; ce
    qu'on avait annoncé et ce qui est arrivé (plus de 1,5 / 2,5 / 3,5, les deux marquent). Dans le championnat s'il y a
    30 matchs au moins dans la case, sinon tous championnats ensemble (« tous »). Descriptif : ne change aucun %.
    {"n", "tous", "an": [4 %], "re": [4 %], "t": [tranche 2,5, tranche btts]} ou None."""
    global _PROFIL_1262
    if _PROFIL_1262 is None:
        try:
            with open(os.path.join(ICI, "profil_lignes_foot.json"), encoding="utf-8") as f:
                _PROFIL_1262 = json.load(f)
        except (OSError, ValueError):
            _PROFIL_1262 = {}
    T = _PROFIL_1262 or {}
    p25, pb = (pp or {}).get("plus2.5"), (pp or {}).get("btts")
    if not isinstance(p25, (int, float)) or not isinstance(pb, (int, float)) or not T:
        return None
    t = [min(9, max(0, int(p25 * 10))), min(9, max(0, int(pb * 10)))]
    k, n_min = f"{t[0]},{t[1]}", int(T.get("n_case") or 30)
    for tous, tab in ((False, (T.get("championnats") or {}).get(div) or {}), (True, T.get("tous") or {})):
        c = tab.get(k)
        if isinstance(c, list) and len(c) == 3 and c[0] >= n_min:
            return {"n": c[0], "tous": tous, "an": c[1], "re": c[2], "t": t}
    return None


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
    for div in CO.publies():                              # 1246 : + les championnats en rodage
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


def etude_v3() -> dict:
    """987 : l'étude v3 (candidat du fantôme, nouveaux pronostics), seulement si elle a tourné jusqu'au bout."""
    p = os.path.join(ICI, "etude_coupes_v3_foot.json")
    try:
        doc = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) and doc.get("etat") == "juge" and isinstance(doc.get("coupes"), dict) else {}


def etude_v4() -> dict:
    """993 : l'étude v4 (le candidat 993 du fantôme : qualifications dans la forme, correction des buts), seulement
    si elle a livré un candidat complet."""
    p = os.path.join(ICI, "etude_coupes_v4_foot.json")
    try:
        doc = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    c = doc.get("candidat") if isinstance(doc, dict) and doc.get("etat") == "juge" else None
    if not isinstance(c, dict) or not c.get("id") or not c.get("parametres") or not c.get("parametres_forme"):
        return {}
    return doc


def avec_candidat_993(v3: dict, v4: dict | None = None) -> dict:
    """993 : l'étude v3 dont le candidat du fantôme est remplacé par celui de l'étude v4 quand elle en a livré un (le
    reste — nouveaux pronostics jugés, paramètres de production — ne change pas). Le candidat change d'identifiant :
    la règle du 987 remet alors le fantôme à zéro (coupes_v3_foot.juger_fantome)."""
    c = (v4 or {}).get("candidat") if isinstance(v4, dict) else None
    if not v3 or not isinstance(c, dict) or not c.get("id"):
        return v3
    return {**v3, "candidat": c}


def publiables_coupes(etude: dict, retires: dict | None = None, v3: dict | None = None, promus: dict | None = None) -> dict:
    """{coupe: pronostics publiés} = ceux de l'étude (+ les exceptions de Lucas une fois l'étude jugée), moins les
    retirés ; seules les coupes qui en ont eu au moins un. 987 : + les pronostics promus en direct par la règle du
    fantôme (promus = {coupe: [pronostics]}) et les nouveaux pronostics jugés publiables par l'étude v3."""
    out = {}
    juge = (etude or {}).get("etat") == "juge"
    for c in COUPES:
        pub = list(((etude or {}).get("coupes", {}).get(c) or {}).get("publiables", []))
        if juge and c in (etude or {}).get("coupes", {}):
            pub = [m for m in ("1n2", "plus2.5", "btts") if m in pub or m in EXCEPTIONS_COUPES.get(c, [])
                   or m in (promus or {}).get(c, [])] + [m for m in pub if m not in ("1n2", "plus2.5", "btts")]
            v = ((v3 or {}).get("coupes") or {}).get(c) or {}
            pub += [m for m in v.get("publiables", []) if m not in pub and (v.get("pronostics", {}).get(m) or {}).get("juge")]
        if pub:
            out[c] = [m for m in pub if m not in (retires or {}).get(c, [])]
    return out


def _rond(v):
    return {k: round(float(x), 4) for k, x in v.items()} if isinstance(v, dict) else round(float(v), 4)


def passes_candidat(cand: dict, passes: list, sources: dict | None) -> list:
    """993 : les matchs passés que lit le candidat pour la forme de coupe, par le chemin de l'étude v4 — le score à 90
    minutes (« score_90 ») et les tours préliminaires (« qualifs ») ; pour un candidat du 987 : `passes`, inchangé.
    sources = {"coupes", "details", "qualifs" (les documents de foot/brut), "depuis" (année de la première saison lue)}."""
    if not sources or not (cand.get("score_90") or cand.get("qualifs")):
        return passes
    import coupes_v2_foot as C2
    import coupes_v4_foot as C4
    depuis = sources.get("depuis")
    garde = lambda m: depuis is None or C2.annee(m["s"]) >= depuis                      # noqa: E731
    forme = cand["parametres_forme"]["coupes"]
    out = list(passes)
    if cand.get("score_90") and sources.get("coupes") is not None:
        out, _ = RG.matchs_joues_90(sources["coupes"], sources.get("details"), [c for c in COUPES if c in forme])
        out = [m for m in out if garde(m)]
    if cand.get("qualifs"):
        codes = {q: c for q, c in (cand.get("codes_qualifs") or {}).items() if q in forme}
        out += [m for m in C4.matchs_qualifs(sources.get("qualifs"), codes) if garde(m)]
    out.sort(key=lambda m: (m["o"], m["coupe"]))
    return out


def predire_candidat(cand: dict, passes: list, a_venir: list, noms: dict, charger, sources: dict | None = None) -> list:
    """987 : les % du CANDIDAT (1N2, plus de 2,5 buts, les deux marquent) pour les matchs à venir, par le chemin de
    l'étude v3 (tous les championnats du candidat, covariables, recalage) ; None là où il ne peut pas prévoir.
    993 : pour un candidat de l'étude v4, les matchs passés sont ceux de passes_candidat (score à 90 minutes, tours
    préliminaires dans la forme) et les deux pronostics de buts passent par sa correction des buts."""
    import coupes_v2_foot as C2
    import coupes_v3_foot as C3
    passes = passes_candidat(cand, passes, sources)
    regl = cand["reglages_championnats"]
    championnats = {}
    for d in regl:
        ch = MO.Championnat(charger(d))
        if len(ch.j):
            championnats[d] = ch
    noms2 = C3.noms_complets(noms, championnats, cand.get("codes_espn", []))
    lignes = C3.enrichir(C2.preparer(passes + a_venir, championnats, regl, noms2), championnats)
    avec = C2.formes(lignes, cand["parametres_forme"], cand.get("options"), cand.get("k_forme", C2.K_FORME))
    out = []
    for l in avec[len(passes):]:
        if l["coupe"] not in cand["parametres"]["coupes"]:
            out.append(None)
            continue
        lam, mu = C3.attendus(cand["parametres"], l)
        brut = MO.marches(MO.grille(lam, mu, cand["parametres"]["rho"]))
        q = C3.recaler(brut, (cand.get("recalage") or {}).get(l["coupe"]))
        r = {"1n2": {k: q[k] for k in "1N2"}, "plus2.5": q["plus"][2.5], "btts": q["btts"]}
        buts = cand.get("buts")
        if isinstance(buts, dict) and any((buts.get("options") or {}).values()):      # 993 : la correction des buts
            import coupes_v4_foot as C4
            r.update(C4.probas_buts(buts, l["coupe"], lam, mu, {"plus2.5": brut["plus"][2.5], "btts": brut["btts"]}))
        out.append(r)
    return out


def predire_coupes(etude: dict, doc_coupes: dict, noms: dict, maintenant: str, aujourd_hui: dt.date,
                   publiables: dict, charger=None, v3: dict | None = None, fantome: dict | None = None,
                   details: dict | None = None, sources_candidat: dict | None = None) -> list[dict]:
    """Les matchs de coupe à venir (21 jours) avec les % du modèle de coupe recalé, pour les pronostics publiés.
    993 : sources_candidat = {"details", "qualifs"} — les documents de foot/brut que lit un candidat de l'étude v4
    (à défaut, ils sont chargés seulement si le candidat en a besoin ; le modèle publié ne les lit jamais).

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
    # 987 : le score de l'aller d'un match retour (pour la qualification et l'affichage) ; jamais bloquant
    C3 = E3 = None
    try:
        import coupes_v3_foot as C3
        import etude_coupes_v3_foot as E3
        lignes = C3.enrichir(lignes, championnats)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::Coupes d'Europe : covariables indisponibles ({type(e).__name__} : {e})", flush=True)
    avec = C2.formes(lignes, etude["parametres_forme"], etude.get("options"), etude.get("k_forme", C2.K_FORME))
    naif = E2.reference_naive(tous, COUPES, E2.NAIF_SECOURS)
    p1 = etude["parametres"]
    # 987 : nouveaux pronostics (étude v3), candidat du fantôme, bascules et promotions
    v3c = (v3 or {}).get("coupes") or {}
    nouveaux = {c: [k for k in publiables.get(c, []) if k not in PRONOS_983] for c in actives}
    naif3 = None
    if E3 is not None and any(nouveaux.values()):
        try:
            naif3 = E3.Naif([{**l, "id": None} for l in avec[:len(passes)]], {}, COUPES, E2.NAIF_SECOURS, {})
        except Exception as e:  # noqa: BLE001
            print(f"::warning::Coupes d'Europe : référence naïve des nouveaux pronostics indisponible ({e})", flush=True)
    cand = (v3 or {}).get("candidat") if C3 is not None else None
    q_cand = [None] * len(a_venir)
    if cand and cand.get("id") and cand.get("parametres"):
        try:
            src = None
            if cand.get("score_90") or cand.get("qualifs"):                     # 993 : le candidat de l'étude v4
                src = {"coupes": doc_coupes, "depuis": depuis, **(sources_candidat or {})}
                if "details" not in src:
                    src["details"] = ES.charger_details()
                if cand.get("qualifs") and "qualifs" not in src:
                    src["qualifs"] = ES.charger_qualifs()
            q_cand = predire_candidat(cand, passes, a_venir, noms, charger, src)
        except Exception as e:  # noqa: BLE001 — le fantôme ne bloque jamais ce qui est publié
            print(f"::warning::Coupes d'Europe : candidat du fantôme indisponible ({type(e).__name__} : {e})", flush=True)
    bascule = C3.bascules(fantome, cand.get("id")) if cand and C3 is not None else set()
    promus = C3.promotions(fantome, cand.get("id")) if cand and C3 is not None else {}
    sortie = []
    for i, (m, l) in enumerate(zip(a_venir, avec[len(passes):])):
        c = m["coupe"]
        pub = publiables[c]
        lam, mu = C2.attendus(p1, l)
        p = C2.recaler(MO.marches(MO.grille(lam, mu, p1["rho"])), (etude.get("recalage") or {}).get(c))
        publie = {"1n2": {r: p[r] for r in "1N2"}, "plus2.5": p["plus"][2.5], "btts": p["btts"]}
        qc = q_cand[i]
        x3 = {}
        if nouveaux.get(c) and E3 is not None:
            try:
                nv3 = (v3 or {}).get("nouveaux") or {}
                x3 = E3.probabilites(l, p1, (etude.get("recalage") or {}).get(c), (nv3.get("binaires") or {}).get(c),
                                     nv3.get("mi_temps"))
            except Exception as e:  # noqa: BLE001
                print(f"::warning::Coupes d'Europe : nouveaux pronostics indisponibles ({type(e).__name__} : {e})", flush=True)
        pp = {}
        for k in pub:
            if k in PRONOS_983:
                src = qc if (qc and (k in bascule or k in promus.get(c, []))) else publie
                if k in promus.get(c, []) and not qc:
                    continue                                    # promu par le candidat : sans candidat, rien à publier
                pp[k] = _rond(src[k])
            elif k in x3:
                pp[k] = _rond(x3[k])
            elif k.startswith("plus") and k not in v3c.get(c, {}).get("pronostics", {}):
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
        if l.get("aller"):                                  # 987 : [buts de l'équipe qui reçoit, buts de l'autre] à l'aller
            x["aller"] = [int(l["aller"][0]), int(l["aller"][1])]
        if naif3 is not None:
            n3 = naif3.score(c, l["L"]) or {}
            x["_nv"].update({k: n3[k] for k in nouveaux.get(c, []) if isinstance(n3.get(k), float)})
        if qc and cand:                                     # le fantôme : jamais dans les documents du site (clé « _ »)
            x["_fant"] = {"id": cand["id"], "pub": {k: _rond(v) for k, v in publie.items()},
                          "cand": {k: _rond(v) for k, v in qc.items()}}
        sortie.append(x)
    return sortie


def _jours(a: str, b: str) -> int:
    return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days)


def details() -> dict:
    """963 : mi-temps, corners et cartons jaunes de chaque match joué (football-data seulement : ESPN n'en donne pas)."""
    out = {}
    for div in CO.publies():                              # 1246
        for s in CO.charger(div)["saisons"].values():
            for r in s:
                d = {k: [r[i], r[i + 1]] for k, i in (("mt", 6), ("corners", 12), ("jaunes", 14))
                     if r[i] is not None and r[i + 1] is not None}
                if d:
                    out[f"{div}:{r[0]}:{r[2]}:{r[3]}"] = d
    out.update(details_coupes())
    return out


def details_coupes(doc_coupes: dict | None = None, doc_details: dict | None = None) -> dict:
    """987 : mi-temps, tirs au but et qualifié des matchs de coupe (ESPN, foot/brut/coupes_details.json.gz), sous
    l'identifiant du site « coupe:date:domicile:extérieur ». 988 : + « fin » ("ap" / "tab") et « s90 » (le score à 90
    minutes) d'un match allé en prolongation, d'après les deux fichiers de la collecte (reglementaire_foot)."""
    import espn_foot as ES
    try:
        doc_coupes = ES.charger_coupes() if doc_coupes is None else doc_coupes
        doc_details = ES.charger_details() if doc_details is None else doc_details
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    prol = RG.prolongations(doc_coupes, doc_details, COUPES)
    for c in COUPES:
        dd = (doc_details or {}).get("matchs", {}).get(c) or {}
        for ident, m in ((doc_coupes or {}).get("matchs", {}).get(c) or {}).items():
            v = dd.get(ident)
            v = v if isinstance(v, dict) else {}
            if len(m) < 6 or m[5] != "post":
                continue
            d = {k: v[k] for k in ("mt", "tab", "qual") if k in v}
            d.update(prol.get((c, str(ident)), {}))             # 988 : prolongation, score à 90 minutes
            if d:
                out[f"{c}:{ES.jour_londres(m[0])}:{m[1]}:{m[2]}"] = d
    return out


def suivre(suivi: dict, matchs: list[dict], maintenant: str, res: dict, det: dict | None = None) -> dict:
    """Le dernier % publié avant le coup d'envoi est figé ; le score est ajouté quand il est connu.
    Revue 949 : un match reporté (même affiche, autre date à 10 jours au plus) remplace l'ancienne entrée tant que
    celle-ci n'a pas de score ; un résultat publié à une autre date que celle prévue (± 7 jours) est quand même relié.
    988 — COUPES : « score » reste le score final d'ESPN, PROLONGATION COMPRISE (c'est lui qu'on affiche). Les détails
    du match portent « fin » ("ap" / "tab") et, quand il est connu, « s90 », le score à 90 minutes : c'est ce score-là
    qui juge victoire / nul et les pronostics de buts (issue_suivi, bilan_direct, retraits, fantôme) ; un match allé
    en prolongation sans score à 90 minutes connu est écarté de ce jugement et compté. Règle complète :
    foot/reglementaire_foot.py."""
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
            if m.get("_fant"):                             # 987 : les % du modèle publié et du candidat, privés
                suivi[m["id"]]["fant"] = m["_fant"]
            if m.get("_prof"):                             # 1263 : le fantôme du profil du match, privé
                suivi[m["id"]]["prof_1262"] = m["_prof"]
            if m.get("aller"):
                suivi[m["id"]]["aller"] = m["aller"]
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
    if det:                                            # 988 : un match de coupe complète ses détails tant que la collecte en
        for k, v in suivi.items():                     # apporte (prolongation, score à 90 minutes, tirs au but, qualifié)
            if k.startswith("_") or v.get("div") not in COUPES or "score" not in v:
                continue
            cle = k if k in det else f"{v['div']}:{v.get('joue_le', '')}:{v['dom']}:{v['ext']}"
            plus = {a: b for a, b in (det.get(cle) or {}).items() if (v.get("details") or {}).get(a) is None and b is not None}
            if plus:
                v["details"] = {**(v.get("details") or {}), **plus}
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
                "dom_sans_encaisser": lambda x, y: y == 0, "ext_sans_encaisser": lambda x, y: x == 0,
                "ecart_dom2": lambda x, y: x - y >= 2, "ecart_ext2": lambda x, y: y - x >= 2}      # 987
SCORES_EXACTS = ("0-0", "1-0", "0-1", "1-1", "2-0", "0-2", "2-1", "1-2", "2-2", "3-0", "0-3", "3-1", "1-3", "3-2", "2-3")


def issue_suivi(marche: str, v: dict):
    """963 : l'issue d'un pronostic suivi, ou None s'il ne peut pas encore être jugé (détail manquant).
    988 : un match de coupe est jugé sur son score à 90 MINUTES (reglementaire_foot.score_juge) pour tout ce qui
    porte sur le temps réglementaire ; allé en prolongation sans score à 90 minutes connu → None (écarté, compté).
    La qualification garde le score final (prolongation et tirs au but compris), la mi-temps ne change pas."""
    if jugeable(marche):                                # 988 : en coupe, le score à 90 minutes (None : écarté du jugement)
        s = RG.score_juge(v, COUPES)
        return None if s is None else _issue(marche, s)
    d = v.get("details") or {}
    if marche == "score_exact":                         # 987 : la classe du score (15 scores, sinon « autre »)
        s = RG.score_juge(v, COUPES)                    # 988 : à 90 minutes
        if s is None:
            return None
        k = f"{s[0]}-{s[1]}"
        return k if k in SCORES_EXACTS else "autre"
    if marche == "qualif":                              # 987 : l'équipe qui reçoit au retour s'est-elle qualifiée ?
        if d.get("qual") in ("dom", "ext"):
            return d["qual"] == "dom"
        al = v.get("aller")
        if not al:
            return None
        a, b = v["score"][0] + al[0], v["score"][1] + al[1]
        if a != b:
            return a > b
        tab = d.get("tab")
        return tab[0] > tab[1] if tab and tab[0] != tab[1] else None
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
        b = out.setdefault(v["div"], {"n": 0, "n1n2": 0, "favori_ok": 0, "brier": 0.0, "cal": {}, "marches": {}, "prol": 0})
        b["n"] += 1
        b["prol"] += RG.ecarte(v, COUPES)               # 988 : prolongation sans score à 90 minutes — compté, pas jugé
        for marche, p in v["p"].items():
            o = issue_suivi(marche, v)
            if o is None:
                continue
            if marche == "score_exact":                    # 987 : 16 issues
                if not isinstance(p, dict) or not p:
                    continue
                mm = b["marches"].setdefault(marche, {"n": 0, "ok": 0, "brier": 0.0})
                mm["n"] += 1
                mm["ok"] += max(p, key=lambda r: p[r]) == o
                mm["brier"] += sum((q - (r == o)) ** 2 for r, q in p.items())
                continue
            if isinstance(p, dict) and marche != "1n2":    # 963 : mi-temps, qui obtient le plus de corners
                if not all(r in p for r in "1N2"):
                    continue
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
        if b["prol"]:
            f["prolongation_ecartes"] = int(b["prol"])
        if b["n1n2"]:
            f["favori_gagne"] = round(100 * b["favori_ok"] / b["n1n2"], 1)
            f["favori_ok"] = int(b["favori_ok"])          # 1053 (16/12/2026, Lucas) : le compte exact (« X sur N » sous 30 matchs)
            f["brier_1n2"] = round(b["brier"] / b["n1n2"], 4)
            f["calibration_1n2"] = [{"tranche": f"{10 * t}-{10 * t + 10}", "n": c[0],
                                     "annonce": round(100 * c[1] / c[0], 1), "realise": round(100 * c[2] / c[0], 1)}
                                    for t, c in sorted(b["cal"].items())]
        f["marches"] = {m: {"n": x["n"], "vu_juste": round(100 * x["ok"] / x["n"], 1),
                            "brier": round(x["brier"] / x["n"], 4)} for m, x in b["marches"].items() if x["n"]}
        final[div] = f
    return final


def _jour_paris_foot(debut: str, defaut: str = "") -> str:
    """1053 : le jour de Paris d'un coup d'envoi ISO (UTC) ; à défaut, la date du suivi."""
    try:
        return dt.datetime.fromisoformat(str(debut).replace("Z", "+00:00")).astimezone(PARIS).date().isoformat()
    except (ValueError, TypeError):
        return str(defaut or debut or "")[:10]


def bilan_periodes(suivi: dict, maintenant: str, periodes=(7, 30)) -> dict:
    """1053 (16/12/2026, Lucas : « 7 derniers jours » et « même choix de période pour tous les sports ») — l'issue la
    plus probable du 1N2 (même jugement que bilan_direct : % figé avant le match, score à 90 minutes en coupe), toutes
    compétitions, sur les k derniers jours aujourd'hui compris (jours de Paris) : {'7': {'depuis', 'n', 'ok'}, '30': …}.
    Des comptes seulement ; la page n'affiche un % qu'à partir de 30 matchs."""
    auj = dt.date.fromisoformat(_jour_paris_foot(maintenant, maintenant))
    out = {}
    for k in periodes:
        depuis = (auj - dt.timedelta(days=k - 1)).isoformat()
        n = ok = 0
        for cle, v in (suivi or {}).items():
            if cle.startswith("_") or not isinstance(v, dict) or "score" not in v:
                continue
            p = (v.get("p") or {}).get("1n2")
            if not isinstance(p, dict) or not all(r in p for r in "1N2"):
                continue
            if _jour_paris_foot(v.get("debut"), v.get("date")) < depuis:
                continue
            o = issue_suivi("1n2", v)
            if o is None:
                continue
            n += 1
            ok += max("1N2", key=lambda r: p[r]) == o
        out[str(k)] = {"depuis": depuis, "n": n, "ok": int(ok)}
    return out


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
            s90 = RG.score_juge(v, COUPES)              # 988 : en coupe, le score à 90 minutes
            if s90 is None:
                continue
            o = _issue(marche, s90)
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
        m = {"id": k, "comp": CO.publies().get(v["div"]) or COUPES.get(v["div"], v["div"]), "fini": "score" in v,
             **{c: v[c] for c in ("div", "date", "heure", "debut", "dom", "ext", "p", "buts", "aller") if c in v}}
        if "score" in v:
            m["score"] = v["score"]
        else:
            m["attente"] = True
        if "fiab" in v:
            m["fiab"] = v["fiab"]
        if v["div"] in COUPES:
            m["rodage"] = True
            d = v.get("details") if isinstance(v.get("details"), dict) else {}
            if "score" in v and d.get("fin") in RG.PROLONGATION:    # 988 : « a.p. » / « t.a.b. », et le score à 90 minutes qui juge
                m["prol"] = d["fin"]
                s90 = RG.score_juge(v, COUPES)
                if s90 is not None:
                    m["s90"] = s90
                if isinstance(d.get("tab"), list) and len(d["tab"]) == 2:
                    m["tab"] = d["tab"]
        out.append(m)
    return out


def _avec_stats(liste: list, stats: dict | None, acces: str) -> list:
    """987 : chaque match reçoit sa part des statistiques descriptives (un match offert : tout)."""
    if not stats:
        return liste
    import stats_coupes_foot as SC
    out = []
    for m in liste:
        st = stats.get(m.get("id"))
        if st:
            st = st if (m.get("div") not in COUPES) else SC.version(st, "plus" if m.get("offert") else acces)
        out.append({**m, "stats": st} if st else m)
    return out


def versions(matchs: list[dict], fini: list[dict], regs: dict, retires: dict, hist: dict, direct: dict,
             offerts: list[str], maj: str, coupes: dict | None = None, extras: dict | None = None,
             stats: dict | None = None) -> dict:
    champs = {}
    for d, r in regs.items():
        pub = [m for m in r["publiables"] if m not in retires.get(d, [])]
        h = hist.get(d, {})
        champs[d] = {"nom": CO.publies()[d], "slug": SLUGS[d], **({"rodage_1246": True} if d in CO.DIVS_RODAGE else {}), "publiables": pub, "retires": retires.get(d, []),
                     "nouveaux": sorted(nouveaux_954().get(d, {}).get("publiables", [])),   # 954
                     "historique": {k: h[k] for k in ("saisons", "n", "brier_1n2", "brier_1n2_naif", "favori_gagne",
                                                       "calibration_1n2", "marches") if k in h},
                     "direct": direct.get(d, {"n": 0, "rodage": True})}
    for c, v in (coupes or {}).items():                 # 983 : les Coupes d'Europe, comme des championnats « en rodage »
        champs[c] = {"nom": COUPES[c], "slug": SLUGS_COUPES[c], "publiables": list(v.get("publiables", [])),
                     "retires": retires.get(c, []), "nouveaux": [k for k in v.get("publiables", []) if k not in PRONOS_983],
                     "historique": v.get("historique", {}),
                     "direct": direct.get(c, {"n": 0, "rodage": True}), "coupe": True, "en_rodage": True}
    base = {"maj": maj, "paquet": 949, "championnats": champs, "offerts": offerts,
            "fiabilite": "note v1 : 100 − 4 × l'écart annoncé / réalisé de la tranche sur 2022-2026, moins les "
                         "matchs manquants (sous 6) et les promus", **(extras or {})}
    propres = [{k: v for k, v in m.items() if not k.startswith("_")} for m in matchs]
    plus = {**base, "acces": "plus", "matchs": propres + fini}
    comp, libre = [], []
    for m in propres:
        marche = principal(champs[m["div"]]["publiables"]) if m["div"] in champs else principal(list(m.get("p", {})))
        mc = {k: v for k, v in m.items() if k not in ("p", "buts", "scores", "fiab", "rho", "attendu_corners", "attendu_jaunes", "profil")}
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
        fini_l.append({**{k: v for k, v in m.items() if k not in ("p", "buts", "scores", "fiab", "attendu_corners", "attendu_jaunes", "profil")},
                       **({"p": {marche: m["p"][marche]}} if marche else {})})
    plus["matchs"] = _avec_stats(plus["matchs"], stats, "plus")
    sans = _sans_chiffres(base)                           # 1009 : les chiffres détaillés d'une équipe restent à l'accès Plus
    return {"plus": plus, "compte": {**sans, "acces": "compte", "matchs": _avec_stats(comp + fini_l, stats, "compte")},
            "libre": {**sans, "acces": "libre", "matchs": _avec_stats(libre + fini_l, stats, "libre")}}


def _sans_chiffres(base: dict) -> dict:
    """1009 : le document sans la clé « chiffres » des compétitions (chiffres détaillés par équipe : accès Plus). Le
    reste — classements officiels ou calculés, résultats, joueurs — est le même pour tous."""
    comps = base.get("competitions")
    if not isinstance(comps, dict):
        return base
    return {**base, "competitions": {k: ({x: y for x, y in v.items() if x != "chiffres"} if isinstance(v, dict) else v)
                                     for k, v in comps.items()}}


def faits_1009(extras: dict, matchs: list, fini: list, noms: dict, auj: dt.date, maj: str) -> dict:
    """1009 (Lucas, 14/12/2026) : classements officiels, compositions, absents, effectifs — des FAITS relevés par
    foot/equipes_foot.py (règles dans sa docstring), jamais un % de l'algo. Ajoute « officiel » et « chiffres » aux
    compétitions, « espn » / « compo » / « absents » aux matchs, et renvoie le document public des équipes
    (site/algo/foot/equipes.json). Chaque partie est facultative : une source absente ne change rien au reste."""
    import equipes_foot as EQ
    comps = extras.get("competitions") if isinstance(extras.get("competitions"), dict) else {}
    doc_off, doc_eff = EQ.charger_officiel(), EQ.charger_effectifs()
    n_off = EQ.enrichir_competitions(comps, doc_off, noms, auj)
    for div in CO.publies():                              # chiffres détaillés par équipe (Plus) : championnats publiés (1246 : + rodage)
        bloc = comps.get(div)
        if isinstance(bloc, dict) and bloc.get("resultats"):
            bloc["chiffres"] = EQ.chiffres_equipes(bloc["resultats"])
    equipes = EQ.document_equipes(doc_eff, doc_off, noms, comps, auj, maj)
    for div in CO.publies():                              # 1016 : buteurs et passeurs de la saison selon ESPN (1246 : + rodage)
        bloc = comps.get(div)
        if not isinstance(bloc, dict):
            continue
        try:
            cal = bloc.get("classement")
            tr = EQ.traducteur(div, noms, ((doc_off or {}).get("ligues") or {}).get(div) or {}, cal if isinstance(cal, list) else [])
            off = EQ.meilleurs_saison(doc_eff, div, tr)
            if off["buteurs"] or off["passeurs"]:
                bloc["joueurs_off"] = off
        except Exception:  # noqa: BLE001 — jamais bloquant
            pass
    n_compo = EQ.attacher_matchs(matchs, fini, EQ.charger_compositions(), equipes, comps, tuple(COUPES))
    try:                                                 # 1012 : les absents et les statistiques du second fournisseur
        import absents_foot as AB
        n_abs, n_st = AB.attacher(matchs, fini, AB.charger_absents(), auj)
        print(f"Faits 1012 : {n_abs} matchs avec absents relevés · {n_st} matchs avec statistiques complétées", flush=True)
    except Exception as e:  # noqa: BLE001 — jamais bloquant : la page garde ESPN seul
        print(f"::warning::faits 1012 indisponibles ({type(e).__name__})", flush=True)
    print(f"Faits 1009 : {n_off} classements officiels · {len(equipes['equipes'])} effectifs · "
          f"{sum(1 for v in equipes['equipes'].values() if v.get('absents'))} équipes avec absents · {n_compo} compositions · "
          f"{sum(1 for m in matchs if m.get('absents'))} matchs avec absents", flush=True)
    return equipes


# ------------------------------------------------------------------ 987 : compétitions, statistiques, chronologie
def _fictif(nom) -> bool:
    return any(f in str(nom).lower() for f in FICTIFS)


def contexte_stats(doc_coupes: dict, noms: dict, etude: dict | None = None, charger=None):
    """Le contexte des statistiques descriptives : championnats du 983 et championnats lus sur ESPN (identité des noms)."""
    import espn_foot as ES
    import stats_coupes_foot as SC
    charger = charger or CO.charger
    docs, table = {}, {d: dict(t) for d, t in (noms or {}).items() if isinstance(t, dict)}
    for d in list(CO.DIVS) + list(CO.DIVS_DONNEES) + list(CO.DIVS_NOUVEAUX) + list(ES.LIGUES_ESPN):
        doc = charger(d)
        if doc.get("saisons"):
            docs[d] = doc
            if d in ES.LIGUES_ESPN:
                table[d] = {e: e for s in doc["saisons"].values() for r in s for e in (r[2], r[3])}
    det = {str(i): v for c in (ES.charger_details().get("matchs") or {}).values() for i, v in c.items() if isinstance(v, dict)}
    noms_champ = {**CO.DIVS, **CO.DIVS_DONNEES, **CO.DIVS_NOUVEAUX, **ES.NOMS_LIGUES_ESPN}
    return SC.Contexte(docs, table, doc_coupes, det, ((etude or {}).get("parametres") or {}).get("decalages"), noms_champ,
                       COUPES, ES.ETE)


def clubs_des_coupes(ctx, doc_coupes: dict, auj: dt.date) -> dict:
    """988 : {coupe: {"clubs": {nom ESPN: [championnat, nom du championnat]}, "europe": {nom ESPN: bilan européen}}}
    pour les clubs de la saison en cours de chaque coupe (matchs joués ou annoncés). « clubs » relie le nom ESPN d'un
    club de coupe à son nom dans SON championnat (table des noms, toutes divisions : la reconnaissance du modèle de
    coupe, coupes_foot.reconnaitre) : la vue Équipe d'un club de championnat montre ainsi ses matchs de coupe. Un club
    connu seulement par les coupes n'y est pas : sa vue Équipe se limite à ses matchs de coupe et à son bilan
    européen (depuis 2011, les trois coupes, matchs joués avant aujourd'hui)."""
    import classements_foot as CL
    import coupes_foot as CF
    import stats_coupes_foot as SC
    debut, jour = CL.debut_saison(auj), auj.isoformat()
    out = {}
    for c in COUPES:
        noms_c = set()
        for m in ((doc_coupes or {}).get("matchs", {}).get(c) or {}).values():
            if len(m) >= 6 and m[5] in ("post", "pre", "in") and str(m[0])[:10] >= debut:
                noms_c.update(n for n in (m[1], m[2]) if n and not _fictif(n))
        clubs, europe = {}, {}
        for n in sorted(noms_c):
            try:
                ident = ctx.identite(n, jour)
            except Exception:  # noqa: BLE001 — un nom non reconnu ne bloque rien
                ident = None
            if ident:
                clubs[n] = [ident[0], ident[1]]
            cup = [m for m in ctx.par_equipe.get(n, ()) if m[0] < jour]
            if cup:
                europe[n] = {**SC._bilan([(m[4], m[5]) if m[2] == n else (m[5], m[4]) for m in cup]),
                             "saisons": len({CF.saison_du(m[0]) for m in cup})}
        out[c] = {"clubs": clubs, "europe": europe}
    return out


def competitions(auj: dt.date, noms: dict, doc_coupes: dict, doc_joueurs: dict, ctx=None, charger=None,
                 doc_hist: dict | None = None) -> dict:
    """{code: bloc de classements_foot.competition} : les 7 championnats publiés (classement, résultats de la saison,
    statistiques, joueurs, historique, bilan européen, records), les championnats « données » (classement et
    statistiques) et les 3 coupes (phase de ligue, résultats, joueurs, date de la prochaine journée).
    988 : + les dix championnats « new leagues » et les championnats lus sur ESPN (classement et statistiques ; un
    championnat d'été est classé sur l'année civile, classements_foot.saison_affichee) ; pour une coupe, les clubs
    reliés à leur championnat et leur bilan européen (clubs_des_coupes) ; les joueurs des saisons passées
    (doc_hist = foot/brut/joueurs_historique.json.gz) pour les championnats publiés et les coupes."""
    import classements_foot as CL
    import espn_foot as ES
    charger = charger or CO.charger
    cur = CO.saison_en_cours(auj)
    out = {}
    mj = (doc_joueurs or {}).get("matchs") or {}
    hist_t, hist_j = (doc_hist or {}).get("saisons") or {}, (doc_hist or {}).get("jusqua") or {}
    for div, nom in {**CO.DIVS, **CO.DIVS_DONNEES, **CO.DIVS_NOUVEAUX, **ES.NOMS_LIGUES_ESPN}.items():
        doc = charger(div)
        ete = div in ES.ETE
        lignes, etiquette = CL.saison_affichee(doc, auj, ete)
        if not lignes:
            continue
        publie = div in CO.publies()                     # 1246
        table = (noms or {}).get(div) or {}
        europe = {}
        if publie and ctx is not None:
            import stats_coupes_foot as SC
            for espn, fd in table.items():
                cup = [m for m in ctx.par_equipe.get(espn, ()) if m[0] < auj.isoformat()]
                if cup and fd in {r[2] for r in lignes}:
                    europe[fd] = SC._bilan([(m[4], m[5]) if m[2] == espn else (m[5], m[4]) for m in cup])
        out[div] = CL.competition(div, nom, lignes, auj, doc=doc if publie else None, saison=cur,
                                  matchs_joueurs=list(mj.get(div, {}).values()) if publie else None,
                                  equipe=lambda n, t=table: t.get(n, n), resultats=publie, europe=europe or None,
                                  etiquette=etiquette, ete=ete)
        if publie and hist_t.get(div):
            sp = CL.saisons_passees(hist_t[div], hist_j.get(div), lambda n, t=table: t.get(n, n),
                                    {r[2] for r in lignes} | {r[3] for r in lignes})
            if sp:
                out[div]["saisons_joueurs"] = sp
    debut = CL.debut_saison(auj)
    liens = {}
    if ctx is not None:
        try:
            liens = clubs_des_coupes(ctx, doc_coupes, auj)
        except Exception as e:  # noqa: BLE001 — jamais bloquant
            print(f"::warning::clubs des coupes indisponibles ({type(e).__name__} : {e})", flush=True)
    for c, nom in COUPES.items():
        tous = ((doc_coupes or {}).get("matchs", {}).get(c) or {}).values()
        ms = [(ES.jour_londres(m[0]), m[1], m[2], int(m[3]), int(m[4])) for m in tous
              if len(m) >= 6 and m[5] == "post" and m[3] is not None and m[4] is not None and str(m[0])[:10] >= debut]
        bloc = CL.competition(c, nom, ms, auj, matchs_joueurs=list(mj.get(c, {}).values()), coupe=True,
                              etiquette=CL.etiquette_saison(int(debut[:4])))
        avenir = sorted(str(m[0]) for m in tous if len(m) >= 6 and m[5] == "pre" and str(m[0])[:10] >= auj.isoformat())
        if avenir:
            bloc["prochain"] = avenir[0]
        for k in ("clubs", "europe"):                       # 988
            if (liens.get(c) or {}).get(k):
                bloc[k] = liens[c][k]
        if hist_t.get(c):
            sp = CL.saisons_passees(hist_t[c], hist_j.get(c))
            if sp:
                bloc["saisons_joueurs"] = sp
        if ms or avenir:
            out[c] = bloc
    return out


def chronologies(fini: list[dict], noms: dict, doc_joueurs: dict) -> None:
    """Ajoute à chaque match terminé sa chronologie (buts, passes, cartons), ses statistiques d'équipe et sa mi-temps
    quand ESPN les a données (clé « chrono »). Les matchs de championnat sont reliés par la table des noms."""
    import classements_foot as CL
    index: dict = {}
    for code, mm in ((doc_joueurs or {}).get("matchs") or {}).items():
        t = (noms or {}).get(code) or {}
        for v in mm.values():
            if isinstance(v, dict) and v.get("dom") and v.get("ext") and v.get("d"):
                index.setdefault((code, t.get(v["dom"], v["dom"]), t.get(v["ext"], v["ext"])), []).append(v)
    for m in fini:
        if not m.get("fini"):
            continue
        cands = [v for v in index.get((m.get("div"), m.get("dom"), m.get("ext")), ()) if _jours(v["d"], m["date"]) <= 1
                 and list(v.get("s") or []) == list(m.get("score") or [])]
        if cands:
            c = CL.chrono(cands[0])
            if c:
                m["chrono"] = c


def stats_des_matchs(matchs: list[dict], fini: list[dict], ctx, charger=None) -> dict:
    """{identifiant: statistiques descriptives} — coupe : stats_coupes_foot ; championnat : le face-à-face connu."""
    import classements_foot as CL
    charger = charger or CO.charger
    docs: dict = {}
    out = {}
    for m, termine in [(m, False) for m in matchs] + [(m, True) for m in fini]:
        try:
            if m["div"] in COUPES:
                if ctx is not None:
                    out[m["id"]] = ctx.match(m["div"], m["date"], m["dom"], m["ext"], termine=termine and bool(m.get("fini")))
            elif m["div"] in CO.publies():                 # 1246
                if m["div"] not in docs:
                    docs[m["div"]] = charger(m["div"])
                f = CL.face_a_face(docs[m["div"]], m["dom"], m["ext"], m["date"])
                if f:
                    out[m["id"]] = {"face": f}
        except Exception as e:  # noqa: BLE001 — une statistique manquante ne bloque jamais un match
            print(f"::warning::statistiques de {m.get('id')} indisponibles ({type(e).__name__} : {e})", flush=True)
    return out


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
        print(f"{div} {CO.publies()[div]} : {len(ms)} matchs · publiés : {', '.join(LIB.get(x, x) for x in pub) or 'aucun'}"
              + (f" · retirés : {', '.join(retires[div])}" if retires.get(div) else ""), flush=True)
        matchs += ms
    # 983 : les Coupes d'Europe (jamais bloquant pour les championnats)
    coupes_pub: dict = {}
    etu = etude_coupes()
    fantome = lire(CLE_FANTOME)
    fantome_change = False
    if etu:
        try:
            import espn_foot as ES
            v3 = avec_candidat_993(etude_v3(), etude_v4())      # 993 : le candidat de l'étude v4, s'il est livré
            cand = v3.get("candidat") or {}
            promus = {}
            if cand.get("id"):                              # 987 : la règle du fantôme (bascule, promotion), puis l'état au coffre
                import coupes_v3_foot as C3
                avant = json.dumps(fantome, sort_keys=True)
                fantome = C3.juger_fantome(RG.suivi_90(suivi, COUPES), fantome, cand["id"], auj.isoformat(), list(COUPES),
                                           publiables_coupes(etu, None))        # 988 : jugé sur le score à 90 minutes
                fantome_change = json.dumps(fantome, sort_keys=True) != avant
                promus = C3.promotions(fantome, cand["id"])
                print(f"Fantôme des coupes : candidat {cand['id']} · {fantome.get('suivis', 0)} matchs suivis sur "
                      f"{C3.FANTOME_N} · bascules : {', '.join(sorted(C3.bascules(fantome, cand['id']))) or 'aucune'} · "
                      f"promotions : {', '.join(sorted(fantome.get('promotions', {}))) or 'aucune'}", flush=True)
            pubs = publiables_coupes(etu, retires, v3=v3, promus=promus)
            mc = predire_coupes(etu, ES.charger_coupes(), ES.charger_noms(), maintenant, auj, pubs, v3=v3, fantome=fantome)
            matchs += mc
            for c, pub in pubs.items():
                coupes_pub[c] = {"publiables": pub, "historique": etu["coupes"][c].get("historique", {})}
                print(f"{c} {COUPES[c]} (en rodage) : {sum(1 for m in mc if m['div'] == c)} matchs · publiés : "
                      f"{', '.join(LIB.get(x, x) for x in pub) or 'aucun'}"
                      + (f" · retirés : {', '.join(retires[c])}" if retires.get(c) else ""), flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::Coupes d'Europe : prévisions impossibles ({type(e).__name__} : {e})", flush=True)
    else:
        print("Coupes d'Europe : étude v2 pas encore jugée — rien n'est publié pour les coupes.", flush=True)
    matchs = [m for m in matchs if m["debut"] > maintenant]
    matchs.sort(key=lambda m: (m["debut"], m["div"]))
    suivi = suivre(suivi, matchs, maintenant, resultats(), details())
    try:                                                   # 1263 : l'état du fantôme du profil (chiffres seulement)
        import fantome_profil_foot as FP
        fp = FP.juger(suivi, auj.isoformat())
        print(f"Fantôme du profil (1263) : {fp['statut']} · " + (" · ".join(f"{k} {v}" for k, v in fp["lignes"].items()) or "aucun match suivi"), flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::Fantôme du profil : {type(e).__name__}", flush=True)
    offerts = offerts_du_jour(matchs, suivi, auj.isoformat())
    fini = termines(suivi, auj, maintenant)
    # 987 : classements, résultats, joueurs, chronologies et statistiques descriptives (des faits ; jamais bloquant)
    extras, stats = {}, {}
    try:
        import espn_foot as ES
        doc_c, noms_e, doc_j = ES.charger_coupes(), ES.charger_noms(), ES.charger_joueurs()
        ctx = contexte_stats(doc_c, noms_e, etu)
        extras["competitions"] = competitions(auj, noms_e, doc_c, doc_j, ctx, doc_hist=ES.charger_joueurs_historique())
        chronologies(fini, noms_e, doc_j)
        stats = stats_des_matchs(matchs, fini, ctx)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::classements et statistiques indisponibles ({type(e).__name__} : {e})", flush=True)
    doc_equipes = None
    try:                                                 # 1009 : classements officiels, compositions, absents, effectifs
        import espn_foot as ES
        doc_equipes = faits_1009(extras, matchs, fini, ES.charger_noms(), auj, maintenant)
    except Exception as e:  # noqa: BLE001 — jamais bloquant
        print(f"::warning::faits 1009 indisponibles ({type(e).__name__} : {e})", flush=True)
    if isinstance(fantome, dict) and fantome.get("journal"):
        extras["journal_coupes"] = fantome["journal"][-10:]
    V = versions(matchs, fini, regs, retires, hist, bilan_direct(suivi), offerts, maintenant, coupes=coupes_pub,
                 extras=extras, stats=stats)
    try:                                                 # 1053 (16/12/2026, Lucas : « 7 derniers jours ») : tableau des scores
        bp = bilan_periodes(suivi, maintenant)
        for x in V.values():
            x["bilan_periodes"] = bp
    except Exception as e:  # noqa: BLE001 — jamais bloquant
        print(f"::warning::bilan par période indisponible ({type(e).__name__})", flush=True)
    if "--local" in argv:
        dossier = argv[argv.index("--local") + 1]
        os.makedirs(dossier, exist_ok=True)
        for nom, d in V.items():
            with open(os.path.join(dossier, {"plus": "foot.json"}.get(nom, f"foot_{nom}.json")), "w",
                      encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        if doc_equipes and doc_equipes.get("equipes"):
            with open(os.path.join(dossier, "foot_equipes.json"), "w", encoding="utf-8") as f:
                json.dump(doc_equipes, f, ensure_ascii=False, separators=(",", ":"))
    if r2 is None:
        print("R2 absent : rien d'envoyé.")
        return 0
    T = "application/json; charset=utf-8"
    p_noms = os.path.join(CO.BRUT, "noms_espn.json")      # 953 : la table des noms, pour le direct du worker
    if os.path.exists(p_noms):
        r2.put("site/algo/foot_noms.json", open(p_noms, "rb").read(), content_type=T)
    for nom, cle in CLES.items():
        r2.put(cle, json.dumps(V[nom], ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T)
    if doc_equipes and doc_equipes.get("equipes"):       # 1009 : effectifs et absents (public : des faits)
        r2.put(CLE_EQUIPES, json.dumps(doc_equipes, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T)
    r2.put(CLE_SUIVI, json.dumps(suivi, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T)
    r2.put(CLE_RETRAITS, json.dumps(retraits_doc, ensure_ascii=False).encode("utf-8"), content_type=T)
    if fantome_change:                                   # 987 : l'état du fantôme (privé)
        r2.put(CLE_FANTOME, json.dumps(fantome, ensure_ascii=False).encode("utf-8"), content_type=T)
    n_j = sum(1 for k, v in suivi.items() if not k.startswith("_") and "score" in v)
    print(f"✅ {len(matchs)} matchs à venir · offerts : {', '.join(offerts) or 'aucun'} · suivi : {n_j} matchs jugés")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
