#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/absents_foot.py — paquet 1012 (Lucas, 15/12/2026) : les ABSENTS d'un match (blessés, suspendus, incertains),
lus chez un second fournisseur de données de match (AllSportsApi sur RapidAPI), EN COMPLÉMENT d'ESPN qui ne les donne
pas au foot (sonde 1009 du 15/12 : « injuries » toujours vide).

    python foot/absents_foot.py --collecte   # les absents des matchs proches (budget journalier strict)
    python foot/absents_foot.py --sonde      # lecture seule : codes HTTP, noms de champs, compteurs (1 fois par jour)

Des FAITS descriptifs : rien ici n'entre dans un % de l'algo ni dans une étude. Les prix (cotes) du fournisseur ne sont
JAMAIS lus : aucun chemin de prix n'est demandé, et aucun champ de prix n'est gardé.

RÈGLES (écrites avant le code)
  QUOTA PARTAGÉ : après le 26/12/2026 la formule redevient gratuite (100 requêtes par jour), partagée avec le tennis de
    table et le badminton. Le foot a donc un BUDGET JOURNALIER (FOOT_SOFA_BUDGET_JOUR, 30 par défaut), compté dans UN
    seul compteur par jour UTC (foot/brut/sofa_etat.json), tous passages confondus ; FOOT_SOFA_BUDGET_PASSAGE le borne
    aussi par passage (par défaut : le budget du jour). 401, 403, 429 répété ou quota restant sous la réserve du
    client : arrêt propre, plus rien ce jour-là, et la page garde ESPN seul.
  PRIORITÉ ABSOLUE : les absents des matchs des 7 championnats publiés et des Coupes d'Europe qui commencent dans les
    36 h. UNE requête de compositions par match, UNE SEULE FOIS, au plus près du match : un match est lu au dernier
    passage prévu avant son coup d'envoi (FOOT_SOFA_PASSAGES, heures UTC des passages du workflow). Si le budget ne
    suffit pas : Ligue des champions, Ligue 1, Premier League, Liga, Serie A, Bundesliga, Ligue Europa, Conference
    League, Ligue 2, Championship, puis le coup d'envoi le plus proche.
  ANTICIPATION : au dernier passage du jour, si les matchs du lendemain dépassent le budget du lendemain, le budget
    restant du jour lit dès maintenant ceux qui commencent le plus tôt (toujours une seule fois par match).
  RELIER NOS MATCHS AUX LEURS : la liste des matchs d'un jour du fournisseur (1 requête par jour, 2 essais au plus) ;
    un match est relié par l'heure du coup d'envoi (± 3 h) et les noms des deux équipes (normalisation et prudence de
    espn_foot : nom identique, ou tous les mots de l'un dans l'autre, ou ressemblance ≥ 0,85), seulement si UN SEUL
    match du fournisseur convient nettement. Équipes féminines, de jeunes et réserves écartées. Jamais deviné.
  ABSENTS : seulement ce que la réponse écrit (« missingPlayers » : joueur, type, raison). Le motif (blessure ou
    suspension) n'est affiché que s'il est écrit en toutes lettres dans la réponse, ou si le code de raison est dans
    la table FOOT_SOFA_RAISONS (vide par défaut : à remplir quand la sonde aura confirmé les codes) ; sinon le joueur
    est dit « absent » ou « incertain », sans motif. Une réponse sans liste d'absents n'affiche rien.
  STATISTIQUES DE MATCH (xG, tirs dans la surface, passes…) : seulement avec ce qui reste du budget au dernier passage
    du jour, FOOT_SOFA_STATS_JOUR matchs terminés au plus (4 par défaut ; 0 pour couper), jamais de nouvelle liste du
    jour pour elles. Elles complètent les statistiques d'ESPN sans jamais les remplacer.
    1106 (21/12/2026, Lucas : « Je veux les xg ») : 10 matchs par jour au plus (FOOT_SOFA_STATS_JOUR, défaut 10), matchs
    terminés depuis 2 h 30 à 5 JOURS (les matchs du week-end sont lus en semaine, quand le budget est libre), les 7
    championnats publiés d'abord puis les coupes, et dans chaque groupe LE PLUS ANCIEN d'abord (il sortirait de la
    fenêtre). Toujours après les absents des matchs à venir (dernier passage du jour, tous les matchs à servir lus) et
    dans la seule part « foot_absents » du budget partagé (allsports_budget.py : le tennis de table et le badminton
    passent avant, réserve jamais dépensée). UNE requête par match, une seule fois. Les noms des statistiques
    rencontrées sont comptés dans un fichier PRIVÉ du coffre (prive/foot/archive/noms_stats_fournisseur.json) ; les
    statistiques lues vont dans l'archive sans fuite (tampon → archive_donnees_match_foot.py, « après match »).
    Aucun historique payant : rien n'est relu au-delà de 5 jours.
  HÔTE ET CHEMINS CONFIGURABLES : FOOT_SOFA_HOTE, FOOT_SOFA_PREFIXE, FOOT_SOFA_CHEMIN_JOUR, FOOT_SOFA_CHEMIN_COMPOS,
    FOOT_SOFA_CHEMIN_STATS — pour brancher une autre API du même fournisseur (son propre quota) sans toucher au code.
  JAMAIS BLOQUANT : chaque champ est facultatif ; une réponse illisible ne donne rien et ne s'arrête jamais en erreur.
  JOURNAL : des codes HTTP, des noms de champs et des compteurs seulement — jamais un nom de joueur ni d'équipe, jamais
    un prix, jamais la clé.

Fichiers (foot/brut, écrits seulement s'ils changent) :
  sofa_etat.json     {jour, n (requêtes du jour), bloque, sonde, n_sonde, ids: {id du site: [id fournisseur, début]},
                      listes: {jour: essais}, essais: {id du site: essais de compositions}}
  absents_sofa.json  {matchs: {id du site: {lu, debut, connu, dom: [[nom, type, statut, détail, retour]], ext: […]}},
                      stats: {id du site: {lu, st: {statistique: [dom, ext]}}}}
"""
from __future__ import annotations

import collections
import datetime as dt
import difflib
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
import collecte_foot as CO  # noqa: E402
import equipes_foot as EQ  # noqa: E402
import espn_foot as ES  # noqa: E402

_d, _l, _int, _txt = ES._d, ES._l, ES._int, EQ._txt
UTC = dt.timezone.utc


def _env_int(nom: str, defaut: int) -> int:
    try:
        return max(0, int(os.environ.get(nom, "") or defaut))
    except ValueError:
        return defaut


def _raisons(texte: str) -> dict:
    """« 1:blessure,3:suspension » → {1: "blessure", 3: "suspension"} ; tout le reste est ignoré."""
    out = {}
    for bout in str(texte or "").split(","):
        code, _, motif = bout.partition(":")
        if code.strip().lstrip("-").isdigit() and motif.strip() in ("blessure", "suspension"):
            out[int(code)] = motif.strip()
    return out


def _passages(texte: str) -> list:
    out = []
    for bout in str(texte or "").split(","):
        h, _, m = bout.strip().partition(":")
        if h.isdigit() and int(h) < 24 and (not m or (m.isdigit() and int(m) < 60)):
            out.append((int(h), int(m or 0)))
    return sorted(set(out)) or [(6, 41), (12, 41), (18, 41)]


HOTE = os.environ.get("FOOT_SOFA_HOTE") or "allsportsapi2.p.rapidapi.com"
PREFIXE = (os.environ.get("FOOT_SOFA_PREFIXE") if os.environ.get("FOOT_SOFA_PREFIXE") is not None else "/api").rstrip("/")
CHEMIN_JOUR = os.environ.get("FOOT_SOFA_CHEMIN_JOUR") or "/matches/{j}/{m}/{a}"      # le foot n'a pas de nom de sport
CHEMIN_COMPOS = os.environ.get("FOOT_SOFA_CHEMIN_COMPOS") or "/match/{id}/lineups"
# 1013 (sonde du 15/12 : /matches/{j}/{m}/{a}, /events/… et /football/matches/… répondent 404 ; la notice du fournisseur
# dit la liste à plat « en cours de retrait » et donne pour le foot le calendrier d'UN tournoi par date ISO) : on lit le
# calendrier du tournoi de chaque compétition. Identifiants des tournois : ceux du fournisseur (même numérotation que
# les grands sites de scores), modifiables par FOOT_SOFA_TOURNOIS (« E0:17,SP1:8,… ») ; la sonde vérifie le premier.
CHEMIN_TOURNOI = os.environ.get("FOOT_SOFA_CHEMIN_TOURNOI") or "/tournament/{t}/scheduled-events/{iso}"
TOURNOIS_DEFAUT = {"E0": 17, "SP1": 8, "D1": 35, "I1": 23, "F1": 34, "F2": 182, "E1": 18, "CL": 7, "EL": 679, "ECL": 17015}


def _tournois(texte: str) -> dict:
    out = dict(TOURNOIS_DEFAUT)
    for bout in (texte or "").split(","):
        k, _, v = bout.partition(":")
        if k.strip() and v.strip().isdigit():
            out[k.strip()] = int(v.strip())
    return out


TOURNOIS = _tournois(os.environ.get("FOOT_SOFA_TOURNOIS", ""))
CHEMIN_STATS = os.environ.get("FOOT_SOFA_CHEMIN_STATS") or "/match/{id}/statistics"
BUDGET_JOUR = _env_int("FOOT_SOFA_BUDGET_JOUR", 30)
BUDGET_PASSAGE = _env_int("FOOT_SOFA_BUDGET_PASSAGE", BUDGET_JOUR)
STATS_JOUR = _env_int("FOOT_SOFA_STATS_JOUR", 10)   # 1106 (Lucas : « Je veux les xg ») : 4 → 10 par jour au plus
PASSAGES = _passages(os.environ.get("FOOT_SOFA_PASSAGES", ""))
RAISONS = _raisons(os.environ.get("FOOT_SOFA_RAISONS", ""))
SONDE_FIN = os.environ.get("FOOT_SOFA_SONDE_FIN") or "2026-12-25"     # la sonde s'arrête avant le retour à la formule gratuite
BUDGET_SONDE = 25
HEURES = 36                      # fenêtre des matchs à servir
MARGE_PASSAGE = 1.0              # heures : un passage peut partir en retard
RESERVE_LISTES = 3               # requêtes gardées chaque jour pour les listes du jour
ESSAIS_LISTE = 2                 # listes d'un même jour demandées au plus
ESSAIS_COMPOS = 2                # un 404 (compositions pas encore créées) laisse UN second essai
ECART_HEURES = 3.0               # tolérance sur l'heure du coup d'envoi
MAX_AGE_ABSENTS = 3              # jours : au-delà, les absents relevés ne sont plus affichés
JOURS_GARDES = 15
STATS_APRES_H, STATS_AVANT_H = 2.5, 5 * 24.0     # 1106 : un match terminé, commencé depuis 2 h 30 à 5 jours (30 h avant)
CLE_NOMS_STATS = "prive/foot/archive/noms_stats_fournisseur.json"   # 1106 : noms des statistiques vues (privé)
ORDRE = ["CL", "F1", "E0", "SP1", "I1", "D1", "EL", "ECL", "F2", "E1"]
COUPES = ("CL", "EL", "ECL")
EXCLUS = re.compile(r"\b(women|woman|femin|féminin|frauen|femenin|u1[5-9]|u2[0-3]|youth|reserve|réserve|primavera|"
                    r"juvenil|amateur)\b|\(w\)| ii$| b$", re.I)
# statistiques de match : identifiant du fournisseur (ou libellé, en minuscules) → notre clé ; valeurs [dom, ext]
STATS = {"expectedgoals": "xg", "expected goals": "xg", "ballpossession": "possession", "ball possession": "possession",
         "totalshotsongoal": "tirs", "total shots": "tirs", "shotsongoal": "cadres", "shots on target": "cadres",
         "cornerkicks": "corners", "corner kicks": "corners", "fouls": "fautes", "yellowcards": "jaunes",
         "yellow cards": "jaunes", "redcards": "rouges", "red cards": "rouges", "offsides": "hors_jeu",
         "goalkeepersaves": "arrets", "goalkeeper saves": "arrets", "bigchancecreated": "occasions",
         "big chances": "occasions", "totalshotsinsidebox": "tirs_surface", "shots inside box": "tirs_surface",
         "hitwoodwork": "poteaux", "hit woodwork": "poteaux", "passes": "passes", "accuratepasses": "passes_reussies",
         "accurate passes": "passes_reussies", "touchesinoppbox": "ballons_surface", "touches in penalty area": "ballons_surface"}


def f_etat() -> str:
    return os.path.join(CO.BRUT, "sofa_etat.json")


def f_absents() -> str:
    return os.path.join(CO.BRUT, "absents_sofa.json")


def charger_etat() -> dict:
    e = EQ._lire(f_etat(), {"jour": "", "n": 0, "ids": {}, "listes": {}, "essais": {}})
    for k in ("ids", "listes", "essais"):
        e[k] = e[k] if isinstance(e.get(k), dict) else {}
    e["n"] = e["n"] if isinstance(e.get("n"), int) and e["n"] >= 0 else 0
    return e


def charger_absents() -> dict:
    d = EQ._lire(f_absents(), {"matchs": {}, "stats": {}})
    for k in ("matchs", "stats"):
        d[k] = d[k] if isinstance(d.get(k), dict) else {}
    return d


def chemin(modele: str, **k) -> str:
    return PREFIXE + modele.format(**k)


def chemin_jour(jour: dt.date, div: str | None = None) -> str:
    """1013 : le calendrier du tournoi de la compétition `div` ce jour-là ; sans tournoi connu, la liste à plat."""
    t = TOURNOIS.get(div) if div else None
    if t:
        return chemin(CHEMIN_TOURNOI, t=t, iso=jour.isoformat())
    return chemin(CHEMIN_JOUR, j=jour.day, m=jour.month, a=jour.year)


# ------------------------------------------------------------------ lecture des formes du fournisseur (fonctions pures)
def lire_evenements(j) -> list:
    """La liste des matchs d'un jour → [{"id", "t" (horodatage UTC), "dom": [noms], "ext": [noms], "etat"}]. Les
    équipes féminines, de jeunes et les réserves sont écartées ; un match sans identifiant, heure ou nom aussi."""
    out = []
    for e in _l(_d(j).get("events")):
        e = _d(e)
        ident, t = e.get("id"), e.get("startTimestamp")
        if isinstance(ident, bool) or not isinstance(ident, (int, str)) or not ident or isinstance(t, bool) \
                or not isinstance(t, (int, float)) or t <= 0:
            continue
        tournoi = _d(e.get("tournament"))
        contexte = " ".join(_txt(x, 80) for x in (tournoi.get("name"), _d(tournoi.get("uniqueTournament")).get("name")))
        cotes = []
        for cle in ("homeTeam", "awayTeam"):
            eq = _d(e.get(cle))
            noms = [n for n in (_txt(eq.get("name"), 60), _txt(eq.get("shortName"), 60)) if n]
            if not noms or eq.get("gender") == "F" or eq.get("national") is True or any(EXCLUS.search(n) for n in noms):
                noms = []
            cotes.append(sorted(set(noms)))
        if not cotes[0] or not cotes[1] or EXCLUS.search(contexte):
            continue
        out.append({"id": str(ident), "t": int(t), "dom": cotes[0], "ext": cotes[1],
                    "etat": _txt(_d(e.get("status")).get("type"), 20)})
    return out


def _ressemble(a: str, b: str) -> float:
    a, b = ES._norm(a), ES._norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ma, mb = set(a.split()), set(b.split())
    return 0.95 if (ma <= mb or mb <= ma) else difflib.SequenceMatcher(None, a, b).ratio()


def _note(alias, noms) -> float:
    return max((_ressemble(a, n) for a in alias for n in noms), default=0.0)


def alias(div: str, nom: str, noms: dict | None) -> list:
    """Les écritures connues d'une équipe du site : son nom, et les noms ESPN que la table des noms lui associe."""
    t = _d(_d(noms).get(div))
    return sorted({nom} | {espn for espn, fd in t.items() if fd == nom and isinstance(espn, str)})


def relier(nos: list, evenements: list, noms: dict | None = None, seuil: float = 0.85, avance: float = 0.1) -> dict:
    """{id du site: [id fournisseur, horodatage]} — règle « RELIER » de la docstring. nos = [{"id", "div", "debut"
    (datetime UTC), "dom", "ext"}]. Un match du fournisseur n'est donné qu'à un seul des nôtres."""
    choix = {}
    for m in nos:
        try:
            t0 = m["debut"].timestamp()
            ad, ax = alias(m["div"], m["dom"], noms), alias(m["div"], m["ext"], noms)
        except (AttributeError, KeyError, TypeError):
            continue
        notes = []
        for e in evenements:
            ecart = abs(e["t"] - t0) / 3600.0
            if ecart > ECART_HEURES:
                continue
            d, x = _note(ad, e["dom"]), _note(ax, e["ext"])
            bas, haut = min(d, x), max(d, x)
            if bas >= seuil or (haut >= 0.95 and bas >= 0.55 and ecart <= 0.25):
                notes.append((bas + haut, -ecart, e))
        notes.sort(key=lambda n: (-n[0], -n[1], n[2]["id"]))
        if notes and (len(notes) == 1 or notes[0][0] - notes[1][0] >= avance):
            choix[m["id"]] = notes[0][2]
    pris = collections.Counter(e["id"] for e in choix.values())
    return {k: [e["id"], e["t"]] for k, e in choix.items() if pris[e["id"]] == 1}


def _date_iso(x) -> str:
    if isinstance(x, bool):
        return ""
    if isinstance(x, (int, float)) and 1e9 < x < 4e9:
        return dt.datetime.fromtimestamp(x, UTC).date().isoformat()
    t = _txt(x, 10)
    return t if re.fullmatch(r"\d{4}-\d\d-\d\d", t) else ""


def _absent(x, raisons: dict | None = None) -> list | None:
    """Un élément de « missingPlayers » → [nom, type, statut, détail, retour] ; type = "blessure", "suspension" ou
    "absent" (motif non écrit), statut = "doubtful" (incertain) ou ""."""
    x = _d(x)
    j = _d(x.get("player"))
    nom = _txt(j.get("name") or j.get("shortName"))
    if not nom:
        return None
    raisons = RAISONS if raisons is None else raisons
    textes = [_txt(x.get(k), 60) for k in ("description", "reasonText", "reasonDescription", "externalType", "comment")
              if isinstance(x.get(k), str)]
    tout = " ".join(textes).lower()
    genre = "absent"
    if re.search(r"suspen|red card|yellow card|carton", tout):
        genre = "suspension"
    elif re.search(r"injur|bless|illness|ill\b|surgery|knock|strain|muscle|knee|ankle|hamstring", tout):
        genre = "blessure"
    elif isinstance(x.get("reason"), int) and not isinstance(x.get("reason"), bool) and x["reason"] in raisons:
        genre = raisons[x["reason"]]
    statut = "doubtful" if "doubt" in _txt(x.get("type"), 20).lower() else ""
    detail = next((t[:30] for t in textes if t and not t.isdigit()), "")
    return [nom, genre, statut, detail, _date_iso(x.get("expectedEndDate") or x.get("returnDate"))]


def lire_absents(j, raisons: dict | None = None) -> dict:
    """La réponse des compositions d'un match → {"connu": la réponse porte une liste d'absents, "dom": [[…]], "ext":
    [[…]]}. Un côté sans liste : rien pour ce côté ; une réponse illisible : {"connu": False}."""
    j = _d(j)
    out: dict = {"connu": False}
    for cle, cote in (("home", "dom"), ("away", "ext")):
        L = _d(j.get(cle)).get("missingPlayers")
        if not isinstance(L, list):
            continue
        out["connu"] = True
        lignes = [a for a in (_absent(x, raisons) for x in L) if a]
        if lignes:
            out[cote] = lignes[:25]
    return out


def _nombre(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return x if x == x and abs(x) < 1e6 else None
    m = re.match(r"\s*(-?\d+(?:[.,]\d+)?)", str(x or ""))
    return float(m.group(1).replace(",", ".")) if m else None


# 1106 (21/12/2026, Lucas : « Je veux les xg ») : LECTEUR DÉFENSIF des buts attendus — le nom exact du champ n'est pas
# vérifiable d'ici (pas de réseau) : « expectedGoals », « Expected goals », « Expected goals (xG) », « xG »… deviennent
# « xg » ; « expectedGoalsOnTarget », « xGOT » deviennent « xgot » ; tout autre « expected… » (passes décisives
# attendues, buts évités…) n'est JAMAIS pris pour des xG.
def _norm_stat(x) -> str:
    return re.sub(r"[^a-z0-9]", "", str(x or "").lower())


def cle_stat(key, name) -> str | None:
    """Notre clé pour une statistique du fournisseur (identifiant `key`, libellé `name`), ou None."""
    c = STATS.get(str(key or "").lower()) or STATS.get(str(name or "").lower())
    if c:
        return c
    for n in (_norm_stat(key), _norm_stat(name)):
        if n in ("expectedgoals", "expectedgoalsxg", "xg", "xgoals"):
            return "xg"
        if n in ("expectedgoalsontarget", "expectedgoalsontargetxgot", "xgot"):
            return "xgot"
    return None


def noms_stats(j) -> list:
    """1106 : les identifiants (sinon libellés) des statistiques de la période « ALL », tels que la réponse les écrit
    (des noms de champs, jamais un nom de joueur ni d'équipe)."""
    periodes = [_d(p) for p in _l(_d(j).get("statistics"))]
    tout = next((p for p in periodes if str(p.get("period")).upper() == "ALL"), None)
    if tout is None:
        return []
    return sorted({_txt(_d(it).get("key") or _d(it).get("name"), 40) for g in _l(tout.get("groups"))
                   for it in _l(_d(g).get("statisticsItems")) if _d(it).get("key") or _d(it).get("name")})


def lire_stats(j) -> dict:
    """La réponse des statistiques d'un match → {clé: [dom, ext]} pour la période « ALL » (le match entier), seulement
    les statistiques de la table STATS (1106 : et les buts attendus, voir cle_stat) et bien formées."""
    out: dict = {}
    periodes = [_d(p) for p in _l(_d(j).get("statistics"))]
    tout = next((p for p in periodes if str(p.get("period")).upper() == "ALL"), None)
    if tout is None:
        return out
    for g in _l(tout.get("groups")):
        for it in _l(_d(g).get("statisticsItems")):
            it = _d(it)
            cle = cle_stat(it.get("key"), it.get("name"))
            if not cle or cle in out:
                continue
            a = _nombre(it.get("homeValue") if it.get("homeValue") is not None else it.get("home"))
            b = _nombre(it.get("awayValue") if it.get("awayValue") is not None else it.get("away"))
            if a is None or b is None or a < 0 or b < 0:
                continue
            dec = 2 if cle in ("xg", "xgot") else (1 if cle == "possession" else 0)
            out[cle] = [round(a, dec) if dec else int(round(a)), round(b, dec) if dec else int(round(b))]
    return out


# ------------------------------------------------------------------ nos matchs, le budget, le choix (fonctions pures)
def _quand(debut) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(str(debut).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def nos_matchs(calendrier: list, coupes: dict | None) -> list:
    """Nos matchs connus, avec l'identifiant du site : championnats publiés (calendrier [div, date, heure de Londres,
    dom, ext] — la première annonce d'une affiche l'emporte, comme previsions_foot.calendrier) et Coupes d'Europe."""
    out, vus = [], []
    for c in calendrier or []:
        if not isinstance(c, list) or len(c) < 5 or c[0] not in ES.LIGUES:
            continue
        try:
            jour = dt.date.fromisoformat(str(c[1]))
            h, m = (str(c[2]).split(":") + ["0"])[:2] if c[2] else ("12", "0")
            debut = dt.datetime(jour.year, jour.month, jour.day, int(h), int(m), tzinfo=ES.LONDRES).astimezone(UTC)
        except (ValueError, TypeError):
            continue
        if any(v[0] == c[0] and v[1] == c[3] and v[2] == c[4] and abs((v[3] - jour).days) <= 3 for v in vus):
            continue
        vus.append((c[0], c[3], c[4], jour))
        out.append({"id": f"{c[0]}:{c[1]}:{c[3]}:{c[4]}", "div": c[0], "debut": debut, "dom": c[3], "ext": c[4]})
    for c, mm in _d(_d(coupes).get("matchs")).items():
        if c not in COUPES:
            continue
        for m in _d(mm).values():
            if not isinstance(m, list) or len(m) < 6 or not m[1] or not m[2]:
                continue
            debut = _quand(m[0])
            if debut is not None:
                out.append({"id": f"{c}:{ES.jour_londres(str(m[0]))}:{m[1]}:{m[2]}", "div": c, "debut": debut,
                            "dom": m[1], "ext": m[2]})
    return out


def prochain_passage(maintenant: dt.datetime, passages: list | None = None) -> dt.datetime:
    """Le prochain passage prévu du workflow (au moins 5 minutes plus tard)."""
    passages = passages or PASSAGES
    base = maintenant.astimezone(UTC).replace(second=0, microsecond=0)
    for j in range(0, 3):
        for h, m in passages:
            t = (base + dt.timedelta(days=j)).replace(hour=h, minute=m)
            if t > maintenant + dt.timedelta(minutes=5):
                return t
    return maintenant + dt.timedelta(hours=24)


def _cle_ordre(m: dict):
    return (ORDRE.index(m["div"]) if m["div"] in ORDRE else len(ORDRE), m["debut"], m["id"])


def choisir(nos: list, lus, maintenant: dt.datetime, passages: list | None = None, budget_jour: int | None = None) -> list:
    """Les matchs à lire à CE passage, dans l'ordre de priorité (règles « PRIORITÉ ABSOLUE » et « ANTICIPATION »)."""
    budget_jour = BUDGET_JOUR if budget_jour is None else budget_jour
    fin = maintenant + dt.timedelta(hours=HEURES)
    a_lire = [m for m in nos if m["id"] not in lus and maintenant < m["debut"] <= fin]
    prochain = prochain_passage(maintenant, passages)
    limite = prochain + dt.timedelta(hours=MARGE_PASSAGE)
    urgents = sorted((m for m in a_lire if m["debut"] <= limite), key=_cle_ordre)
    anticipes = []
    if prochain.date() > maintenant.astimezone(UTC).date():           # dernier passage du jour
        demain = sorted((m for m in a_lire if m["debut"] > limite and m["debut"].date() == prochain.date()),
                        key=lambda m: (m["debut"], _cle_ordre(m)))
        surplus = len(demain) - max(0, budget_jour - RESERVE_LISTES)
        if surplus > 0:
            anticipes = demain[:surplus]
    return urgents + anticipes


def termines(nos: list, ids: dict, deja, maintenant: dt.datetime) -> list:
    """Les matchs terminés dont les statistiques peuvent être lues : déjà reliés, sans statistiques lues, commencés
    depuis 2 h 30 à 5 jours (1106). Ordre (1106) : les 7 championnats publiés, puis les coupes ; le plus ancien d'abord."""
    L = [m for m in nos if m["id"] in ids and m["id"] not in deja
         and dt.timedelta(hours=STATS_APRES_H) <= maintenant - m["debut"] <= dt.timedelta(hours=STATS_AVANT_H)]
    return sorted(L, key=lambda m: (m["div"] in COUPES, m["debut"], m["id"]))


def avec_relies(nos: list, ids: dict) -> list:
    """1106 : nos matchs PLUS les matchs déjà reliés que le calendrier ne contient plus. Le calendrier du site (foot/brut
    calendrier*.json) ne garde que les matchs d'aujourd'hui et à venir : sans cela, un match du week-end disparaîtrait
    avant d'être lu en semaine. L'heure est celle du fournisseur (gardée à la liaison) ; le championnat, celui de
    l'identifiant du site. Seuls les matchs reliés peuvent avoir des statistiques : aucune liste n'est redemandée."""
    vus = {m["id"] for m in nos}
    out = list(nos)
    for ident, ref in (ids or {}).items():
        if ident in vus or not isinstance(ref, list) or len(ref) < 2 or not isinstance(ref[1], (int, float)) or isinstance(ref[1], bool):
            continue
        div = str(ident).split(":", 1)[0]
        if div not in ORDRE:
            continue
        out.append({"id": ident, "div": div, "debut": dt.datetime.fromtimestamp(ref[1], UTC), "dom": "", "ext": ""})
    return out


def noter_noms_stats(noms: collections.Counter, maintenant: dt.datetime, store=None) -> bool:
    """1106 : ajoute les noms des statistiques vus à ce passage au fichier PRIVÉ du coffre (CLE_NOMS_STATS : {nom:
    [fois, dernier jour]}). Seulement avec le coffre (secrets R2 du workflow) ; jamais bloquant."""
    if not noms:
        return False
    try:
        if store is None:
            if not (os.environ.get("R2_ACCESS_KEY_ID") and os.environ.get("R2_SECRET_ACCESS_KEY") and os.environ.get("R2_ENDPOINT")):
                return False
            import r2_io
            store = r2_io.client(quiet=True)
        brut = store.get(CLE_NOMS_STATS)
        doc = json.loads(brut) if brut else {}
        doc = doc if isinstance(doc, dict) else {}
        vus = doc.get("noms") if isinstance(doc.get("noms"), dict) else {}
        jour = maintenant.astimezone(UTC).date().isoformat()
        for n, k in noms.items():
            v = vus.get(n) if isinstance(vus.get(n), list) and len(vus.get(n)) == 2 else [0, ""]
            vus[n] = [int(v[0]) + int(k), jour]
        doc.update({"v": 1106, "maj": maintenant.strftime("%Y-%m-%dT%H:%MZ"), "noms": vus,
                    "xg": sorted(n for n in vus if cle_stat(n, None) in ("xg", "xgot"))})
        store.put(CLE_NOMS_STATS, json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8"),
                  content_type="application/json; charset=utf-8")
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------ ce que la page reçoit
def attacher(matchs: list, fini: list, doc: dict | None, maintenant: dt.datetime) -> tuple:
    """Pose sur chaque match à venir ses absents relevés (clé « absents » : {"dom", "ext", "lu", "src": "f"} — elle
    remplace celle d'ESPN, vide au foot) et complète les statistiques d'un match terminé (clé « chrono.st ») sans
    jamais remplacer une valeur déjà là. Renvoie (matchs avec absents, matchs avec statistiques ajoutées)."""
    doc = _d(doc)
    rel, sts = _d(doc.get("matchs")), _d(doc.get("stats"))
    auj = maintenant.astimezone(UTC).date() if isinstance(maintenant, dt.datetime) else maintenant
    n_abs = n_st = 0
    for m in matchs or []:
        try:
            v = _d(rel.get(m.get("id")))
            age = EQ._age_jours(v.get("lu"), auj)
            cotes = {k: [list(r)[:5] for r in _l(v.get(k)) if isinstance(r, list) and len(r) >= 5 and r[0]]
                     for k in ("dom", "ext")}
            cotes = {k: L for k, L in cotes.items() if L}
            if cotes and age is not None and -1 <= age <= MAX_AGE_ABSENTS:
                m["absents"] = {**cotes, "lu": str(v.get("lu"))[:10], "src": "f"}
                n_abs += 1
        except Exception:  # noqa: BLE001 — un match sans ces faits reste un match
            continue
    for m in fini or []:
        try:
            st = _d(_d(sts.get(m.get("id"))).get("st"))
            ajout = {k: [x[0], x[1]] for k, x in st.items() if isinstance(x, list) and len(x) == 2
                     and all(isinstance(y, (int, float)) and not isinstance(y, bool) for y in x)}
            if not ajout or not m.get("fini"):
                continue
            chrono = m.get("chrono") if isinstance(m.get("chrono"), dict) else {}
            base = chrono.get("st") if isinstance(chrono.get("st"), dict) else {}
            neuf = {k: v for k, v in ajout.items() if k not in base}
            if neuf:
                m["chrono"] = {**chrono, "st": {**base, **neuf}}
                n_st += 1
        except Exception:  # noqa: BLE001
            continue
    return n_abs, n_st


# ------------------------------------------------------------------ collecte (budget strict)
def _calendrier() -> list:
    return EQ._calendrier()


def _nos(maintenant: dt.datetime) -> list:
    try:
        coupes = ES.charger_coupes()
    except Exception:  # noqa: BLE001
        coupes = {}
    return nos_matchs(_calendrier(), coupes)


def _nouveau_jour(etat: dict, auj: str) -> None:
    if etat.get("jour") != auj:
        etat["jour"], etat["n"], etat["n_sonde"] = auj, 0, 0
        etat.pop("bloque", None)


def _archiver(fabrique) -> None:
    """1105 (21/12/2026, Lucas : « Creuse ces pistes ») : la réponse déjà lue (compositions : absents ET composition
    probable / officielle ; statistiques) part aussi dans le tampon de l'archive sans fuite
    (foot/archive_donnees_match_foot.py, qui la range au coffre privé avec l'heure exacte de réception). AUCUNE requête
    de plus. Rien sans la variable FOOT_ARCHIVE_TAMPON (posée par le workflow) ; jamais bloquant."""
    dossier = os.environ.get("FOOT_ARCHIVE_TAMPON")
    if not dossier:
        return
    try:
        import archive_donnees_match_foot as AR
        AR.tampon_ajouter(dossier, fabrique(AR))
    except Exception:  # noqa: BLE001
        pass


def collecter(client, maintenant: dt.datetime, nos: list | None = None, noms: dict | None = None) -> dict:
    """Un passage de collecte. Renvoie des compteurs (jamais un nom). Les fichiers sont écrits même après un arrêt."""
    import allsports as AS
    etat, doc = charger_etat(), charger_absents()
    auj = maintenant.astimezone(UTC).date().isoformat()
    _nouveau_jour(etat, auj)
    bilan = {"budget": 0, "requetes": 0, "listes": 0, "relies": 0, "lus": 0, "avec_absents": 0, "sans_liste": 0,
             "a_lire": 0, "stats": 0, "avec_xg": 0, "arret": "", "noms_stats": collections.Counter()}   # 1106 : + xG, noms vus
    if etat.get("bloque") == auj:
        bilan["arret"] = "arrêt déjà constaté aujourd'hui"
        return bilan
    budget = max(0, min(BUDGET_PASSAGE, BUDGET_JOUR - etat["n"]))
    bilan["budget"] = budget
    nos = _nos(maintenant) if nos is None else nos
    noms = ES.charger_noms() if noms is None else noms
    ids, lus = etat["ids"], doc["matchs"]
    file = choisir(nos, lus, maintenant)
    bilan["a_lire"] = len(file)
    depart = client.n

    def reste() -> int:
        return budget - (client.n - depart)

    def lu_iso() -> str:
        return maintenant.strftime("%Y-%m-%dT%H:%MZ")

    try:
        # 1. relier : la liste d'un jour du fournisseur, seulement pour les jours où un match choisi n'est pas relié
        # 1013 : une liste par (jour, compétition) — le calendrier du tournoi
        jours = sorted({(m["debut"].date(), m["div"]) for m in file if m["id"] not in ids})
        for jour, div in jours:
            cle = f"{div}:{jour.isoformat()}"
            if reste() <= 1 or etat["listes"].get(cle, 0) >= ESSAIS_LISTE:
                continue
            etat["listes"][cle] = etat["listes"].get(cle, 0) + 1
            code, j = client.get(chemin_jour(jour, div))
            bilan["listes"] += 1
            if code != 200:
                continue
            du_jour = [m for m in nos if m["id"] not in ids and m["div"] == div and abs((m["debut"].date() - jour).days) <= 1]
            trouves = relier(du_jour, lire_evenements(j), noms)
            ids.update(trouves)
            bilan["relies"] += len(trouves)
        # 2. les compositions (absents) : une requête par match, une seule fois
        for m in file:
            if reste() <= 0:
                break
            ref = ids.get(m["id"])
            if not isinstance(ref, list) or not ref:
                continue
            code, j = client.get(chemin(CHEMIN_COMPOS, id=ref[0]))
            essais = etat["essais"].get(m["id"], 0) + 1
            if code != 200 and essais < ESSAIS_COMPOS:
                etat["essais"][m["id"]] = essais                  # pas encore créées : un second essai, plus tard
                continue
            etat["essais"].pop(m["id"], None)
            a = lire_absents(j) if code == 200 else {"connu": False}
            lus[m["id"]] = {"lu": lu_iso(), "debut": m["debut"].strftime("%Y-%m-%dT%H:%MZ"), **a}
            if code == 200:                                       # 1105 : même réponse, gardée pour l'archive
                _archiver(lambda AR, m=m, ref=ref, j=j, a=a: {
                    "t": "f", "id": m["id"], "lue_a": AR.iso_haut(dt.datetime.now(UTC)), "f": str(ref[0]),
                    "debut": m["debut"].strftime("%Y-%m-%dT%H:%MZ"), "compo": AR.lire_compos_fournisseur(j), "abs": a})
            bilan["lus"] += 1
            bilan["avec_absents"] += bool(a.get("dom") or a.get("ext"))
            bilan["sans_liste"] += not a.get("connu")
        # 3. ce qui reste, au dernier passage du jour seulement : les statistiques de quelques matchs terminés
        dernier = prochain_passage(maintenant).date() > maintenant.astimezone(UTC).date()
        if dernier and STATS_JOUR and all(m["id"] in lus for m in file):
            for m in termines(avec_relies(nos, ids), ids, doc["stats"], maintenant)[:STATS_JOUR]:   # 1106 : + reliés hors calendrier
                if reste() <= 0:
                    break
                code, j = client.get(chemin(CHEMIN_STATS, id=ids[m["id"]][0]))
                st = lire_stats(j) if code == 200 else {}
                if code == 200:
                    bilan["noms_stats"].update(noms_stats(j))           # 1106 : les noms rencontrés (résumé privé)
                bilan["avec_xg"] += "xg" in st
                doc["stats"][m["id"]] = {"lu": lu_iso(), "debut": m["debut"].strftime("%Y-%m-%dT%H:%MZ"), "st": st}
                if st:                                            # 1105 : statistiques d'après match, pour l'archive
                    _archiver(lambda AR, m=m, st=st: {
                        "t": "stats_f", "id": m["id"], "lue_a": AR.iso_haut(dt.datetime.now(UTC)),
                        "debut": m["debut"].strftime("%Y-%m-%dT%H:%MZ"), "st": st})
                bilan["stats"] += bool(st)
    except AS.Arret as e:
        bilan["arret"] = str(e)[:80]
        if "temps" not in str(e):
            etat["bloque"] = auj                                   # abonnement absent ou quota : plus rien aujourd'hui
    finally:
        bilan["requetes"] = client.n - depart
        etat["n"] += bilan["requetes"]
        limite = (maintenant - dt.timedelta(days=JOURS_GARDES)).strftime("%Y-%m-%dT%H:%MZ")
        for k in [k for k, v in lus.items() if str(_d(v).get("debut") or "") < limite]:
            lus.pop(k, None)
        for k in [k for k, v in doc["stats"].items() if str(_d(v).get("debut") or "") < limite]:
            doc["stats"].pop(k, None)
        t_limite = (maintenant - dt.timedelta(days=JOURS_GARDES)).timestamp()
        for k in [k for k, v in ids.items() if not isinstance(v, list) or len(v) < 2 or not isinstance(v[1], (int, float)) or v[1] < t_limite]:
            ids.pop(k, None)
        jour_limite = (maintenant - dt.timedelta(days=JOURS_GARDES)).date().isoformat()
        for k in [k for k in etat["listes"] if k < jour_limite]:
            etat["listes"].pop(k, None)
        for k in [k for k in etat["essais"] if k not in ids]:
            etat["essais"].pop(k, None)
        EQ._ecrire(f_absents(), doc)
        EQ._ecrire(f_etat(), etat)
        noter_noms_stats(bilan["noms_stats"], maintenant)              # 1106 : fichier privé du coffre
    return bilan


# ------------------------------------------------------------------ la sonde : des formes et des compteurs seulement
def _cles(x, n: int = 30) -> list:
    return sorted(str(k) for k in _d(x))[:n]


def _forme(x) -> str:
    return f"liste de {len(x)}" if isinstance(x, list) else (f"objet {_cles(x, 12)}" if isinstance(x, dict) else type(x).__name__)


def sonde(client, maintenant: dt.datetime, nos: list | None = None, noms: dict | None = None, ecrire=print) -> int:
    """1012 : ce que le fournisseur renvoie vraiment pour le foot (lecture seule, BUDGET_SONDE requêtes au plus).
    N'imprime QUE des codes HTTP, des noms de champs et des compteurs. Renvoie le nombre de requêtes."""
    depart = client.n

    def essai(*modeles, **k):
        """Le premier chemin qui répond 200 parmi les modèles ; (chemin modèle, json) ou (None, None)."""
        for modele in modeles:
            if client.n - depart >= BUDGET_SONDE:
                ecrire("sonde : budget de la sonde atteint")
                return None, None
            code, j = client.get(chemin(modele, **k))
            ecrire(f"sonde {PREFIXE}{modele} : HTTP {code} · {_forme(j)}")
            if code == 200 and j:
                return modele, j
        return None, None

    jour = maintenant.astimezone(UTC).date()
    # 1013 : les trois listes à plat répondent 404 ; on essaie le calendrier d'un tournoi (la compétition de nos matchs
    # la plus proche, sinon la Premier League), puis le calendrier d'une catégorie (pays) par date
    nos0 = _nos(maintenant) if nos is None else nos
    proches = sorted((m for m in nos0 if m["div"] in TOURNOIS and m["debut"] >= maintenant - dt.timedelta(hours=3)), key=lambda m: m["debut"])
    div0 = proches[0]["div"] if proches else "E0"
    jour_t = proches[0]["debut"].date() if proches else jour
    modele, j = essai(CHEMIN_TOURNOI, t=TOURNOIS.get(div0) or TOURNOIS_DEFAUT["E0"], iso=jour_t.isoformat())
    if not modele:
        modele, j = essai("/category/1/events/{j}/{m}/{a}", "/category/1/matches/{j}/{m}/{a}", j=jour_t.day, m=jour_t.month, a=jour_t.year)
    jour = jour_t
    bruts = [_d(e) for e in _l(_d(j).get("events"))]
    ev = lire_evenements(j)
    etats = collections.Counter(_txt(_d(e.get("status")).get("type"), 20) for e in bruts)
    ecrire(f"   liste du jour : {len(bruts)} matchs · gardés {len(ev)} · états {dict(etats)} · clés d'un match {_cles(bruts[0] if bruts else {}, 40)}")
    ecrire(f"   équipe : clés {_cles(_d((bruts[0] if bruts else {}).get('homeTeam')))} · tournoi : clés {_cles(_d((bruts[0] if bruts else {}).get('tournament')))}"
           f" · avec tournoi unique {sum(1 for e in bruts if _d(_d(e.get('tournament')).get('uniqueTournament')).get('id'))}"
           f" · avec saison {sum(1 for e in bruts if _d(e.get('season')).get('id'))}")
    nos = _nos(maintenant) if nos is None else nos
    noms = ES.charger_noms() if noms is None else noms
    du_jour = [m for m in nos if abs((m["debut"].date() - jour).days) <= 1 and abs((m["debut"] - maintenant).total_seconds()) <= 36 * 3600]
    trouves = relier(du_jour, ev, noms)
    ecrire(f"   nos matchs à ± 36 h : {len(du_jour)} · reliés à la liste du jour : {len(trouves)}")
    essai("/matches/live")
    # deux matchs : un des nôtres relié (à venir de préférence), sinon un terminé et un à venir de la liste
    a_venir = [e for e in ev if e["etat"] == "notstarted"]
    finis = [e for e in ev if e["etat"] == "finished"]
    relies = {v[0] for v in trouves.values()}
    choisis = ([e for e in a_venir if e["id"] in relies] + a_venir)[:1] + ([e for e in finis if e["id"] in relies] + finis)[:1]
    brut_de = {str(e.get("id")): e for e in bruts}
    for e in choisis:
        ecrire(f"-- match {'à venir' if e['etat'] == 'notstarted' else 'terminé'}{' (un des nôtres)' if e['id'] in relies else ''}")
        _, j = essai("/match/{id}/lineups", "/event/{id}/lineups", id=e["id"])
        j = _d(j)
        for cote in ("home", "away"):
            c = _d(j.get(cote))
            mp = c.get("missingPlayers")
            L = [_d(x) for x in _l(mp)]
            ecrire(f"   {cote} : clés {_cles(c)} · joueurs {len(_l(c.get('players')))} · système présent {bool(c.get('formation'))}"
                   f" · « missingPlayers » {'liste de ' + str(len(L)) if isinstance(mp, list) else 'absent'}"
                   f" · clés d'un absent {_cles(L[0] if L else {})} · (type, raison) {dict(collections.Counter((_txt(x.get('type'), 20), x.get('reason') if isinstance(x.get('reason'), int) else None) for x in L))}"
                   f" · champs en toutes lettres {sorted({k for x in L for k, v in x.items() if isinstance(v, str) and k != 'type'})}")
        a = lire_absents(j)
        ecrire(f"   lu : liste connue {a['connu']} · confirmé {j.get('confirmed') if isinstance(j.get('confirmed'), bool) else '?'}"
               f" · absents lus {[len(a.get(k, [])) for k in ('dom', 'ext')]} · motifs {dict(collections.Counter(r[1] for k in ('dom', 'ext') for r in a.get(k, [])))}")
        _, j = essai("/match/{id}/statistics", "/event/{id}/statistics", id=e["id"])
        per = [_d(p) for p in _l(_d(j).get("statistics"))]
        items = [_d(i) for p in per if str(p.get("period")).upper() == "ALL" for g in _l(p.get("groups")) for i in _l(_d(g).get("statisticsItems"))]
        ecrire(f"   statistiques : périodes {[_txt(p.get('period'), 8) for p in per]} · {len(items)} lignes · clés d'une ligne {_cles(items[0] if items else {})}"
               f" · identifiants {[_txt(i.get('key') or i.get('name'), 30) for i in items][:45]} · lues {sorted(lire_stats(j))}")
    # tournoi et saison d'un match de la liste (un des nôtres de préférence) : saisons, classement, meilleurs joueurs
    cible = next((brut_de[e["id"]] for e in choisis if e["id"] in brut_de and _d(_d(brut_de[e["id"]].get("tournament")).get("uniqueTournament")).get("id")), None) \
        or next((e for e in bruts if _d(_d(e.get("tournament")).get("uniqueTournament")).get("id") and _d(e.get("season")).get("id")), {})
    tid, sid = _d(_d(cible.get("tournament")).get("uniqueTournament")).get("id"), _d(cible.get("season")).get("id")
    if tid:
        _, j = essai("/tournament/{t}/seasons", "/unique-tournament/{t}/seasons", t=tid)
        ecrire(f"   saisons : {len(_l(_d(j).get('seasons')))} · clés d'une saison {_cles((_l(_d(j).get('seasons')) or [{}])[0])}")
    if tid and sid:
        _, j = essai("/tournament/{t}/season/{s}/standings/total", "/unique-tournament/{t}/season/{s}/standings/total", t=tid, s=sid)
        tables = [_d(x) for x in _l(_d(j).get("standings"))]
        lignes = [_d(r) for x in tables for r in _l(x.get("rows"))]
        ecrire(f"   classement : {len(tables)} tableau(x) · {len(lignes)} lignes · clés d'une ligne {_cles(lignes[0] if lignes else {})}"
               f" · avec promotion/zone {sum(1 for r in lignes if r.get('promotion'))}")
        _, j = essai("/tournament/{t}/season/{s}/best-players", "/tournament/{t}/season/{s}/top-players/overall",
                     "/unique-tournament/{t}/season/{s}/top-players/overall", t=tid, s=sid)
        tp = _d(_d(j).get("topPlayers")) or _d(j)
        ecrire(f"   meilleurs joueurs : catégories {_cles(tp, 40)} · clés d'une ligne {_cles((_l(next(iter(tp.values()), [])) or [{}])[0]) if tp else []}")
    eid = _d(cible.get("homeTeam")).get("id")
    if eid:
        _, j = essai("/team/{e}/players", e=eid)
        ecrire(f"   effectif : clés {_cles(j)} · joueurs {len(_l(_d(j).get('players')))}")
        _, j = essai("/team/{e}/matches/next/0", "/team/{e}/events/next/0", e=eid)
        ecrire(f"   prochains matchs d'une équipe : {len(_l(_d(j).get('events')))}")
    _, j = essai("/search/{q}", q="paris")
    res = [_d(x) for x in _l(_d(j).get("results"))]
    ecrire(f"   recherche : {len(res)} résultats · types {dict(collections.Counter(_txt(x.get('type'), 20) for x in res))} · clés {_cles(res[0] if res else {})}")
    n = client.n - depart
    ecrire(f"sonde 1012 : {n} requêtes · quota restant {client.restant}")
    return n


def lancer_sonde(client, maintenant: dt.datetime, **k) -> int:
    """La sonde, une fois par jour au plus et jamais après FOOT_SOFA_SONDE_FIN. Son compteur est à part (n_sonde) :
    elle ne prend rien au budget des absents."""
    import allsports as AS
    etat = charger_etat()
    auj = maintenant.astimezone(UTC).date().isoformat()
    _nouveau_jour(etat, auj)
    if auj > SONDE_FIN:
        print(f"sonde 1012 : terminée depuis le {SONDE_FIN} (formule gratuite : le quota est partagé)", flush=True)
        return 0
    if etat.get("sonde") == auj:
        print("sonde 1012 : déjà faite aujourd'hui", flush=True)
        return 0
    if etat.get("bloque") == auj:
        print("sonde 1012 : arrêt du fournisseur déjà constaté aujourd'hui", flush=True)
        return 0
    etat["sonde"] = auj
    depart = client.n
    try:
        sonde(client, maintenant, **k)
    except AS.Arret as e:
        print(f"sonde 1012 : arrêt du client ({str(e)[:80]})", flush=True)
    except Exception as e:  # noqa: BLE001 — une forme inattendue n'arrête rien
        print(f"sonde 1012 : forme inattendue ({type(e).__name__})", flush=True)
    etat["n_sonde"] = int(etat.get("n_sonde") or 0) + client.n - depart
    EQ._ecrire(f_etat(), etat)
    return client.n - depart


def main(argv: list[str], client=None) -> int:
    maintenant = dt.datetime.now(UTC)
    if client is None:
        cle = os.environ.get("RAPIDAPI_KEY")
        if not cle:
            print("absents 1012 : RAPIDAPI_KEY absente — rien n'est lu, la page garde ESPN seul.", flush=True)
            return 0
        import allsports as AS
        # 1071 : en formule gratuite, la collecte prend la part « foot_absents » du budget du jour (allsports_budget.py,
        # 30 sur 100, après le tennis de table et le badminton) ; la sonde seule est rangée avec les sondes (arrêtée)
        client = AS.Client(cle, minutes=4, hote=HOTE,
                           consommateur="foot_absents" if "--collecte" in argv else "historique")
    try:
        if "--collecte" in argv:
            b = collecter(client, maintenant)
            # 1106 : les noms des statistiques rencontrés (des noms de champs) — avant les 3 dernières lignes, seules
            # montrées dans le journal public (« | tail -n 3 ») ; gardés aussi au coffre privé (noter_noms_stats)
            if b["noms_stats"]:
                print(f"statistiques 1106 : noms rencontrés {sorted(b['noms_stats'])[:60]}", flush=True)
            print(f"absents 1012 : budget du passage {b['budget']} (jour : {BUDGET_JOUR}) · {b['requetes']} requêtes · "
                  f"{b['a_lire']} matchs à lire · {b['listes']} liste(s) du jour · {b['relies']} matchs reliés · {b['lus']} lus · "
                  f"{b['avec_absents']} avec absents · {b['sans_liste']} sans liste · {b['stats']} statistiques ({b['avec_xg']} avec xG)"
                  + (f" · arrêt : {b['arret']}" if b["arret"] else ""), flush=True)
        if "--sonde" in argv:
            lancer_sonde(client, maintenant)
        if hasattr(client, "codes"):
            print(f"absents 1012 : codes {dict(sorted((str(k), v) for k, v in client.codes.items()))} · quota restant {client.restant}", flush=True)
        if getattr(client, "budget", None) is not None:
            print(client.budget.fin(), flush=True)                       # 1071 : des comptes seulement
    except Exception as e:  # noqa: BLE001 — jamais bloquant pour le reste du foot
        print(f"::warning::absents 1012 interrompus ({type(e).__name__})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
