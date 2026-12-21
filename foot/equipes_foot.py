#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/equipes_foot.py — paquet 1009 (Lucas, 14/12/2026) : classements officiels, compositions, absents, effectifs.

    python foot/equipes_foot.py --classements    # le classement officiel de chaque compétition (1 lecture par ligue)
    python foot/equipes_foot.py --effectifs      # l'effectif des équipes des 7 championnats publiés (1 fois par jour au plus)
    python foot/equipes_foot.py --compositions   # onze de départ, système, remplaçants des matchs du jour (résumés ESPN)
    python foot/equipes_foot.py --sonde          # lecture seule : les FORMES que la source renvoie (clés, compteurs)

Source : les tableaux publics d'ESPN (gratuits, sans clé), comme foot/espn_foot.py. Des FAITS descriptifs seulement :
rien ici n'entre dans un % de l'algo ni dans une étude, et aucun prix n'est lu.

RÈGLES (écrites avant le code)
  CLASSEMENT OFFICIEL : affiché à la place du classement calculé (foot/classements_foot.py) seulement s'il est
    valable — relevé depuis MAX_AGE_OFFICIEL jours au plus, au moins deux équipes, des matchs joués, et un total de
    matchs joués au moins égal à la moitié du nôtre (sinon la source montre une autre saison ou une autre phase).
    Sinon le classement calculé reste, avec sa note. La page dit toujours lequel des deux elle montre.
  COMPOSITION : un côté n'est retenu que s'il a exactement onze titulaires ; sinon rien pour ce côté (jamais deviné).
  ABSENTS (blessés, suspendus) : seulement ce que la source écrit. Dans un championnat où la source ne signale aucun
    absent pour aucune équipe, on ne peut pas distinguer « personne n'est absent » de « la source ne suit pas ce
    championnat » : rien n'est affiché. Un relevé de plus de MAX_AGE_EFFECTIF jours n'est pas affiché non plus.
  BUDGET : chaque lecture compte (espn_foot.REQUETES) et chaque famille a son plafond par passage — classements :
    une lecture par ligue ; effectifs : BUDGET_EFFECTIFS, les plus anciens d'abord, jamais deux fois le même jour
    pour une équipe ; compositions : les matchs commencés depuis moins de 6 h ou prévus sous 24 h seulement,
    BUDGET_TABLEAUX tableaux du jour et BUDGET_COMPOSITIONS résumés, les plus proches du coup d'envoi d'abord.
  JAMAIS BLOQUANT : chaque champ est facultatif ; une réponse illisible ne donne rien et ne s'arrête jamais en erreur.

Fichiers (foot/brut, écrits seulement s'ils changent) :
  officiel_espn.json       {ligues: {code: {lu, slug, saison, groupes: [{nom, lignes: [{e, id, rang, j, pts…}]}]}}}
  effectifs_espn.json.gz   {equipes: {« code:id »: {lu, div, nom, joueurs: [[nom, poste, numéro, âge, pays]],
                                                    absents: [[nom, type, statut, détail, retour]]}}}
  compositions_espn.json   {ids: {id du site: [code ESPN, id ESPN, début]}, compos: {id du site: {lu, dom, ext, abs}}}
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import espn_foot as ES  # noqa: E402

CLASSEMENT = "https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"          # attention : /apis/v2
EFFECTIF = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{id}/roster"
BLESSURES = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{id}/injuries"   # sonde seulement
BUDGET_CLASSEMENTS = 45          # une lecture par ligue et par passage (40 ligues aujourd'hui)
BUDGET_EFFECTIFS = 50            # effectifs lus par passage (3 passages par jour : ~140 équipes en un jour)
BUDGET_TABLEAUX = 16             # tableaux du jour lus par passage pour relier les matchs à leur identifiant ESPN
BUDGET_COMPOSITIONS = 40         # résumés de match lus par passage
BUDGET_SONDE = 30
MAX_AGE_OFFICIEL = 3             # jours : au-delà, le classement calculé reprend la main
MAX_AGE_EFFECTIF = 3             # jours : au-delà, les absents ne sont plus affichés
JOURS_GARDES = 15                # compositions gardées (la page montre les matchs joués des 14 derniers jours)
HEURES_AVANT, HEURES_APRES = 24, 6
BANC_MAX = 15
POSTES = {"g": "G", "d": "D", "m": "M", "f": "A", "a": "A", "s": "A"}
MOTS_ABSENT = ("injur", "suspen", "doubt", "question", "day-to-day", "out")
_d, _l, _int = ES._d, ES._l, ES._int


def f_officiel() -> str:
    return os.path.join(CO.BRUT, "officiel_espn.json")


def f_effectifs() -> str:
    return os.path.join(CO.BRUT, "effectifs_espn.json.gz")


def f_compositions() -> str:
    return os.path.join(CO.BRUT, "compositions_espn.json")


def _txt(x, n: int = 60) -> str:
    return str(x).strip()[:n] if isinstance(x, (str, int, float)) and not isinstance(x, bool) else ""


# ------------------------------------------------------------------ lecture des formes ESPN (fonctions pures)
def _stat(stats, *noms):
    for s in _l(stats):
        s = _d(s)
        if s.get("name") in noms or s.get("type") in noms:
            v = _int(s.get("value"))
            return v if v is not None else _int(s.get("displayValue"))
    return None


def _ligne(entree, position: int) -> dict | None:
    """Une ligne de classement, ou None si elle n'a ni nom, ni points, ni matchs joués lisibles."""
    e = _d(entree)
    eq = _d(e.get("team"))
    nom = _txt(eq.get("displayName") or eq.get("name") or eq.get("shortDisplayName"))
    st = e.get("stats")
    j, pts = _stat(st, "gamesPlayed"), _stat(st, "points")
    if not nom or j is None or pts is None or j < 0:
        return None
    out = {"e": nom, "rang": _stat(st, "rank") or position, "j": j, "pts": pts}
    if _txt(eq.get("id"), 12):
        out["id"] = _txt(eq.get("id"), 12)
    for cle, noms in (("g", ("wins",)), ("n", ("ties", "draws")), ("p", ("losses",)), ("bp", ("pointsFor",)),
                      ("bc", ("pointsAgainst",))):
        v = _stat(st, *noms)
        if v is not None:
            out[cle] = v
    diff = _stat(st, "pointDifferential")
    if diff is None and "bp" in out and "bc" in out:
        diff = out["bp"] - out["bc"]
    if diff is not None:
        out["diff"] = diff
    ded = _stat(st, "deductions")
    if ded:
        out["ded"] = abs(ded)
    note = _txt(_d(e.get("note")).get("description"), 40)
    if note:
        out["note"] = note                                # 1012 : la zone (qualification, relégation…), telle qu'écrite
        coul = _txt(_d(e.get("note")).get("color"), 9)
        if re.fullmatch(r"#?[0-9A-Fa-f]{6}", coul):
            out["nc"] = "#" + coul.lstrip("#").lower()    # sa couleur chez la source (repli quand la zone est inconnue de la page)
    return out


def lire_classement(j) -> dict:
    """La réponse « standings » → {"saison": texte, "groupes": [{"nom", "lignes": [ligne]}]} ; {} si rien de lisible.
    Un championnat : un groupe ; une compétition à poules ou à phases : plusieurs (la forme porte des « children »)."""
    blocs: list = []
    saison = {"v": ""}

    def visiter(n: dict, prof: int) -> None:
        st = _d(n.get("standings"))
        lignes = [x for k, e in enumerate(_l(st.get("entries"))) for x in [_ligne(e, k + 1)] if x]
        if lignes:
            if all(isinstance(x.get("rang"), int) for x in lignes):
                lignes.sort(key=lambda x: x["rang"])
            blocs.append({"nom": _txt(n.get("name") or n.get("abbreviation"), 50), "lignes": lignes})
            saison["v"] = saison["v"] or _txt(st.get("seasonDisplayName") or st.get("season"), 20)
        if prof < 3:
            for c in _l(n.get("children")):
                visiter(_d(c), prof + 1)

    visiter(_d(j), 0)
    if not blocs:
        return {}
    return {"saison": saison["v"], "groupes": blocs}


def _poste(a: dict) -> str:
    p = _d(a.get("position"))
    t = _txt(p.get("abbreviation") or p.get("name") or p.get("displayName"), 20).lower()
    return POSTES.get(t[:1], "") if t else ""


def _absent(nom: str, source: dict, statut_joueur: str = "") -> list | None:
    """[nom, type, statut, détail, retour] d'après une fiche « injury » ; type = "suspension" ou "blessure"."""
    s = _d(source)
    det = _d(s.get("details"))
    statut = _txt(s.get("status") or _d(s.get("type")).get("description") or statut_joueur, 30)
    detail = _txt(det.get("type") or det.get("detail") or _d(s.get("type")).get("name"), 30)
    retour = _txt(det.get("returnDate") or s.get("returnDate"), 10)
    if not nom or not (statut or detail):
        return None
    tout = f"{statut} {detail} {_txt(s.get('shortComment'), 80)}".lower()
    return [nom, "suspension" if "suspen" in tout else "blessure", statut, detail,
            retour if re.fullmatch(r"\d{4}-\d\d-\d\d", retour) else ""]


# 1016 (Lucas, 15/12/2026 : « manque le classement des passeurs en foot ») — les passes décisives venaient seulement des
# résumés de match (60 par passage : 26 matchs sur 1 398 au 15/12). Les effectifs ESPN portent, joueur par joueur, ses
# statistiques de la saison (« statistics » chez 24 à 27 joueurs par équipe, sonde 1009) : on en tire buts, passes
# décisives et matchs joués, par une lecture tolérante (toute entrée {name, value} à n'importe quelle profondeur).
NOMS_STATS = {"b": ("totalGoals", "goals"), "pd": ("goalAssists", "assists"), "m": ("appearances", "gamesPlayed")}


def stats_saison(st) -> dict:
    """La statistique de saison d'un joueur d'effectif ESPN → {"b", "pd", "m"} (seulement ce qui est lu, entiers ≥ 0)."""
    trouve: dict = {}

    def voir(x, prof=0):
        if prof > 8:
            return
        if isinstance(x, dict):
            n = x.get("name")
            if isinstance(n, str):
                for k, noms in NOMS_STATS.items():
                    if n in noms and k not in trouve:
                        v = _int(x.get("value")) if x.get("value") is not None else _int(x.get("displayValue"))
                        if v is not None and 0 <= v <= 200:
                            trouve[k] = v
            for v in x.values():
                if isinstance(v, (dict, list)):
                    voir(v, prof + 1)
        elif isinstance(x, list):
            for v in x:
                voir(v, prof + 1)
    voir(st)
    return trouve


def meilleurs_saison(doc_eff: dict | None, div: str, traduire=lambda n: n, top: int = 20) -> dict:
    """1016 : {"buteurs": [[joueur, équipe du site, buts]], "passeurs": [[joueur, équipe, passes]], "equipes": n}
    d'après les statistiques de saison des effectifs ESPN d'UN championnat (relevés de 10 jours au plus)."""
    buts, passes, n_eq = [], [], 0
    for v in _d(_d(doc_eff).get("equipes")).values():
        v = _d(v)
        if v.get("div") != div or not v.get("nom"):
            continue
        avec = False
        for r in _l(v.get("joueurs")):
            if not isinstance(r, list) or len(r) < 6 or not isinstance(r[5], dict) or not r[0]:
                continue
            avec = True
            eq = traduire(v["nom"])
            if r[5].get("b"):
                buts.append([r[0], eq, r[5]["b"]])
            if r[5].get("pd"):
                passes.append([r[0], eq, r[5]["pd"]])
        n_eq += avec
    tri = lambda L: sorted(L, key=lambda x: (-x[2], x[0]))[:top]  # noqa: E731
    return {"buteurs": tri(buts), "passeurs": tri(passes), "equipes": n_eq}


def lire_effectif(j) -> dict:
    """La réponse « teams/ID/roster » → {"joueurs": [[nom, poste, numéro, âge, pays]], "absents": [[…]]} ; poste =
    G, D, M, A ou "". La liste des joueurs est plate au foot, groupée (« items ») dans d'autres sports : les deux."""
    brut = []
    for a in _l(_d(j).get("athletes")):
        a = _d(a)
        brut += [_d(x) for x in _l(a.get("items"))] if isinstance(a.get("items"), list) else [a]
    joueurs, absents = [], []
    for a in brut:
        nom = _txt(a.get("displayName") or a.get("fullName") or a.get("shortName"))
        if not nom:
            continue
        age = _int(a.get("age"))
        joueurs.append([nom, _poste(a), _txt(a.get("jersey"), 3), age if age is not None and 14 <= age <= 50 else None,
                        _txt(a.get("citizenship") or _d(a.get("birthPlace")).get("country"), 30)])
        st = stats_saison(a.get("statistics"))           # 1016 : buts, passes décisives, matchs de la saison
        if st:
            joueurs[-1].append(st)
        st = _d(a.get("status"))
        statut = _txt(st.get("name") or st.get("type") or st.get("abbreviation"), 30)
        fiches = [x for x in _l(a.get("injuries")) if isinstance(x, dict)]
        if fiches:
            x = _absent(nom, fiches[0], statut)
            if x:
                absents.append(x)
        elif statut and any(m in statut.lower() for m in MOTS_ABSENT):
            absents.append([nom, "suspension" if "suspen" in statut.lower() else "blessure", statut, "", ""])
    ordre = {"G": 0, "D": 1, "M": 2, "A": 3, "": 4}
    joueurs.sort(key=lambda r: (ordre.get(r[1], 4), _int(r[2]) if _int(r[2]) is not None else 999, r[0]))
    return {"joueurs": joueurs, "absents": absents}


def _cote(x: dict, ids: dict) -> str:
    c = {"home": "dom", "away": "ext"}.get(str(x.get("homeAway") or ""))
    return c or ids.get(str(_d(x.get("team")).get("id") or ""), "")


def _ids_resume(j: dict) -> dict:
    comp = _d((_l(_d(j.get("header")).get("competitions")) or [{}])[0])
    out = {}
    for c in _l(comp.get("competitors")):
        c = _d(c)
        cote = {"home": "dom", "away": "ext"}.get(str(c.get("homeAway") or ""))
        ident = str(c.get("id") or _d(c.get("team")).get("id") or "")
        if cote and ident:
            out[ident] = cote
    return out


def lire_compositions(j) -> dict:
    """Le résumé d'un match (« summary?event= ») → {"dom": {"sys": « 4-3-3 », "onze": [[numéro, nom, poste]], "banc":
    [[…]]}, "ext": {…}} ; un côté seulement s'il a exactement onze titulaires ; {} avant la publication."""
    j = _d(j)
    ids = _ids_resume(j)
    out = {}
    for r in _l(j.get("rosters")):
        r = _d(r)
        cote = _cote(r, ids)
        if not cote or cote in out:
            continue
        onze, banc = [], []
        for x in _l(r.get("roster")):
            x = _d(x)
            nom = _txt(_d(x.get("athlete")).get("displayName") or _d(x.get("athlete")).get("fullName")
                       or _d(x.get("athlete")).get("shortName"))
            if not nom:
                continue
            ligne = [_txt(x.get("jersey"), 3), nom, _txt(_d(x.get("position")).get("abbreviation"), 4)]
            if x.get("starter") is True:
                onze.append((_int(x.get("formationPlace")), ligne))
            elif x.get("starter") is False and len(banc) < BANC_MAX:
                banc.append(ligne)
        if len(onze) != 11:
            continue
        if all(p is not None for p, _ in onze):
            onze.sort(key=lambda t: t[0])
        sys_ = _txt(r.get("formation"), 12)
        out[cote] = {"sys": sys_ if re.fullmatch(r"\d(-\d){1,4}", sys_) else "", "onze": [x for _, x in onze], "banc": banc}
    return out


def lire_absents_resume(j) -> dict:
    """Le champ « injuries » du résumé d'un match, s'il existe → {"dom": [[nom, type, statut, détail, retour]], "ext":
    […]} ; {} sinon."""
    j = _d(j)
    ids = _ids_resume(j)
    out: dict = {}
    for bloc in _l(j.get("injuries")):
        bloc = _d(bloc)
        cote = _cote(bloc, ids)
        if not cote:
            continue
        for x in _l(bloc.get("injuries")):
            x = _d(x)
            a = _absent(_txt(_d(x.get("athlete")).get("displayName") or _d(x.get("athlete")).get("fullName")), x)
            if a:
                out.setdefault(cote, []).append(a)
    return out


# ------------------------------------------------------------------ choix officiel / calculé (fonctions pures)
def _age_jours(lu, auj: dt.date) -> int | None:
    try:
        return (auj - dt.date.fromisoformat(str(lu)[:10])).days
    except ValueError:
        return None


def officiel_valable(off, auj: dt.date, calcule=None) -> bool:
    """La règle du classement officiel (docstring du module)."""
    off = _d(off)
    age = _age_jours(off.get("lu"), auj)
    if age is None or age < -1 or age > MAX_AGE_OFFICIEL:
        return False
    lignes = [x for g in _l(off.get("groupes")) for x in _l(_d(g).get("lignes"))]
    if len(lignes) < 2 or not all(isinstance(x, dict) and isinstance(x.get("j"), int) and isinstance(x.get("pts"), int)
                                  and x.get("e") for x in lignes):
        return False
    joues = sum(x["j"] for x in lignes)
    if joues <= 0:
        return False
    notres = sum(int(v.get("j") or 0) for v in (calcule or []) if isinstance(v, dict))
    return joues * 2 >= notres


def classement_officiel(off, auj: dt.date, calcule=None, equipe=lambda n: n) -> dict | None:
    """Le bloc « officiel » d'une compétition pour les documents du site, ou None (le classement calculé reste).
    equipe : traduit le nom de la source en nom du site ; la forme (5 derniers matchs) vient du classement calculé."""
    if not officiel_valable(off, auj, calcule):
        return None
    formes = {v["e"]: v.get("forme") for v in (calcule or []) if isinstance(v, dict) and v.get("e")}
    groupes = []
    for g in _l(off.get("groupes")):
        lignes = []
        for x in _l(_d(g).get("lignes")):
            nom = str(equipe(x["e"]) or x["e"])
            r = {"e": nom, **{k: x[k] for k in ("rang", "j", "g", "n", "p", "bp", "bc", "diff", "pts", "ded", "note", "nc")
                              if x.get(k) is not None}}
            if formes.get(nom):
                r["forme"] = formes[nom]
            lignes.append(r)
        if lignes:
            groupes.append({"nom": _txt(_d(g).get("nom"), 50), "lignes": lignes})
    if not groupes:
        return None
    out = {"maj": str(off.get("lu"))[:10], "groupes": groupes}
    if _txt(off.get("saison"), 20):
        out["saison"] = _txt(off.get("saison"), 20)
    return out


def traducteur(div: str, noms: dict | None, off, calcule):
    """Le nom de la source → le nom du site, pour UNE compétition : la table des noms (espn_foot), puis, pour les
    noms restants, le rapprochement prudent par le nom avec les équipes du classement calculé."""
    t = dict((noms or {}).get(div) or {})
    vus = [x.get("e") for g in _l(_d(off).get("groupes")) for x in _l(_d(g).get("lignes")) if isinstance(x, dict)]
    site = {v["e"] for v in (calcule or []) if isinstance(v, dict) and v.get("e")}
    restants = [n for n in vus if n and n not in t and n not in site]
    if restants and site:
        try:
            t.update(ES.relier_par_nom(restants, site, t))
        except Exception:  # noqa: BLE001 — un nom non relié reste tel quel
            pass
    return lambda n: t.get(n, n)


def enrichir_competitions(comps: dict, doc_off: dict | None, noms: dict | None, auj: dt.date) -> int:
    """Ajoute la clé « officiel » aux blocs des compétitions dont le classement officiel est valable ; renvoie leur
    nombre. Le classement calculé (« classement ») n'est jamais retiré."""
    n = 0
    for div, bloc in (comps or {}).items():
        off = _d(_d(_d(doc_off).get("ligues")).get(div))
        if not off or not isinstance(bloc, dict):
            continue
        cal = bloc.get("classement") if isinstance(bloc.get("classement"), list) else []
        o = classement_officiel(off, auj, cal, traducteur(div, noms, off, cal))
        if o:
            bloc["officiel"] = o
            n += 1
    return n


def _pc(k: int, n: int) -> float:
    return round(100.0 * k / n, 1) if n else 0.0


def chiffres_equipes(resultats: list) -> dict:
    """resultats = [[date, domicile, extérieur, buts dom, buts ext]] d'une saison → {équipe: {"n", "bp", "bc" (par
    match), "sans_encaisser", "sans_marquer", "plus25", "btts" (% de ses matchs), "dom": {"n", "pts", "bp", "bc"},
    "ext": {…} (par match)}}. Des faits comptés sur les matchs joués : jamais un % de l'algo."""
    par: dict = {}
    for r in resultats or []:
        if not isinstance(r, (list, tuple)) or len(r) < 5 or r[3] is None or r[4] is None:
            continue
        x, y = int(r[3]), int(r[4])
        par.setdefault(r[1], []).append(("dom", x, y))
        par.setdefault(r[2], []).append(("ext", y, x))
    out = {}
    for e, L in par.items():
        n = len(L)
        bloc = {"n": n, "bp": round(sum(a for _, a, _b in L) / n + 1e-9, 2), "bc": round(sum(b for _, _a, b in L) / n + 1e-9, 2),
                "sans_encaisser": _pc(sum(b == 0 for _, _a, b in L), n), "sans_marquer": _pc(sum(a == 0 for _, a, _b in L), n),
                "plus25": _pc(sum(a + b > 2.5 for _, a, b in L), n), "btts": _pc(sum(a > 0 and b > 0 for _, a, b in L), n)}
        for lieu in ("dom", "ext"):
            S = [(a, b) for c, a, b in L if c == lieu]
            if S:
                k = len(S)
                bloc[lieu] = {"n": k, "pts": round(sum(3 if a > b else (1 if a == b else 0) for a, b in S) / k + 1e-9, 2),
                              "bp": round(sum(a for a, _ in S) / k + 1e-9, 2), "bc": round(sum(b for _, b in S) / k + 1e-9, 2)}
        out[e] = bloc
    return out


def ligues_fiables(doc_eff: dict | None, auj: dt.date) -> set:
    """Les championnats où la source signale au moins un absent dans un relevé récent (règle des absents)."""
    out = set()
    for v in _d(_d(doc_eff).get("equipes")).values():
        v = _d(v)
        age = _age_jours(v.get("lu"), auj)
        if v.get("div") and _l(v.get("absents")) and age is not None and -1 <= age <= MAX_AGE_EFFECTIF:
            out.add(v["div"])
    return out


def document_equipes(doc_eff: dict | None, doc_off: dict | None, noms: dict | None, comps: dict | None, auj: dt.date,
                     maj: str = "") -> dict:
    """Le document public des équipes (site/algo/foot/equipes.json) : {"maj", "equipes": {« code|nom du site »:
    {"lu", "effectif": [[nom, poste, numéro, âge, pays]], "absents": [[…]]}}}. « absents » seulement dans un
    championnat fiable et pour un relevé récent."""
    fiables = ligues_fiables(doc_eff, auj)
    trad: dict = {}
    out = {}
    for v in _d(_d(doc_eff).get("equipes")).values():
        v = _d(v)
        div, nom = v.get("div"), v.get("nom")
        if not div or not nom or not _l(v.get("joueurs")):
            continue
        if div not in trad:
            cal = _d(_d(comps).get(div)).get("classement")
            trad[div] = traducteur(div, noms, _d(_d(_d(doc_off).get("ligues")).get(div)), cal if isinstance(cal, list) else [])
        bloc = {"lu": str(v.get("lu") or "")[:10], "effectif": [list(r)[:5] for r in v["joueurs"] if isinstance(r, list) and r]}
        age = _age_jours(v.get("lu"), auj)
        if div in fiables and age is not None and -1 <= age <= MAX_AGE_EFFECTIF:
            bloc["absents"] = [list(r)[:5] for r in _l(v.get("absents")) if isinstance(r, list) and len(r) >= 5]
        out[f"{div}|{trad[div](nom)}"] = bloc
    return {"maj": maj, "equipes": out}


def attacher_matchs(matchs: list, fini: list, doc_compo: dict | None, equipes: dict | None, comps: dict | None = None,
                    coupes=("CL", "EL", "ECL")) -> int:
    """Chaque match reçoit, quand ils sont connus : « espn » ([code, identifiant] — le worker relit la composition en
    direct), « compo » (la composition relevée au dernier passage) et, pour un match à venir, « absents » ({"dom":
    […], "ext": […], "lu"}). Rien n'est ajouté quand la donnée manque. Renvoie le nombre de matchs avec composition."""
    ids, compos = _d(_d(doc_compo).get("ids")), _d(_d(doc_compo).get("compos"))
    eq = _d(_d(equipes).get("equipes"))
    n = 0

    def fiche(div, nom):
        if div in coupes:                                 # un club de coupe : son identité de championnat, si connue
            for c in coupes:
                v = _d(_d(_d(comps).get(c)).get("clubs")).get(nom)
                if isinstance(v, list) and len(v) == 2:
                    return _d(eq.get(f"{v[0]}|{v[1]}"))
            return {}
        return _d(eq.get(f"{div}|{nom}"))

    for m, a_venir in [(m, True) for m in matchs or []] + [(m, False) for m in fini or []]:
        try:
            ident = m.get("id")
            ref = ids.get(ident)
            if isinstance(ref, list) and len(ref) >= 2 and not m.get("fini"):
                m["espn"] = [str(ref[0]), str(ref[1])]
            c = _d(compos.get(ident))
            compo = {k: c[k] for k in ("dom", "ext") if isinstance(c.get(k), dict) and len(_l(c[k].get("onze"))) == 11}
            if compo:
                m["compo"] = compo
                n += 1
            if not a_venir:
                continue
            absents = {k: v for k, v in _d(c.get("abs")).items() if k in ("dom", "ext") and _l(v)}
            lu = str(c.get("lu") or "")[:10]
            if not absents:
                for cote in ("dom", "ext"):
                    f = fiche(m.get("div"), m.get(cote))
                    if _l(f.get("absents")):
                        absents[cote] = f["absents"]
                        lu = max(lu, str(f.get("lu") or ""))
            if absents:
                m["absents"] = {**absents, "lu": lu}
        except Exception:  # noqa: BLE001 — un match sans ces faits reste un match
            continue
    return n


# ------------------------------------------------------------------ fichiers
def _lire(chemin: str, vide: dict) -> dict:
    try:
        if chemin.endswith(".gz"):
            with gzip.open(chemin, "rt", encoding="utf-8") as f:
                doc = json.load(f)
        else:
            with open(chemin, encoding="utf-8") as f:
                doc = json.load(f)
    except (OSError, ValueError, EOFError):
        return dict(vide)
    return {**vide, **doc} if isinstance(doc, dict) else dict(vide)


def charger_officiel() -> dict:
    return _lire(f_officiel(), {"ligues": {}})


def charger_effectifs() -> dict:
    return _lire(f_effectifs(), {"equipes": {}})


def charger_compositions() -> dict:
    return _lire(f_compositions(), {"ids": {}, "compos": {}})


def _ecrire(chemin: str, doc: dict) -> bool:
    """Écrit seulement si le contenu change (le dépôt ne bouge pas pour rien)."""
    texte = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    ancien = _lire(chemin, {})
    if ancien and json.dumps(ancien, ensure_ascii=False, separators=(",", ":"), sort_keys=True) == texte:
        return False
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    if chemin.endswith(".gz"):
        with gzip.GzipFile(tmp, "wb", mtime=0) as f:
            f.write(texte.encode("utf-8"))
    else:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texte)
    os.replace(tmp, chemin)
    return True


# ------------------------------------------------------------------ collecte (chaque famille a son budget)
def ligues() -> dict:
    """{code du site: code ESPN} des compétitions qui ont un classement sur la page. Les championnats lus sur ESPN
    seulement reprennent le code retenu par espn_foot (championnats_espn.json), sans lecture de plus."""
    out = {**ES.LIGUES, **ES.LIGUES_DONNEES, **ES.LIGUES_ESPN, **{c: s for c, s in ES.COUPES.items() if c != "CDF"}}
    try:
        codes = json.load(open(ES.F_ETAT_ESPN, encoding="utf-8")).get("codes") or {}
        out.update({d: s for d, s in codes.items() if d in out and isinstance(s, str) and s})
    except (OSError, ValueError, AttributeError):
        pass
    return out


def classements(get, maintenant: dt.datetime) -> int:
    doc = charger_officiel()
    g, depart = ES._compter(get), ES.REQUETES["n"]
    lu = maintenant.strftime("%Y-%m-%dT%H:%MZ")
    ok = 0
    for div, slug in ligues().items():
        if ES.REQUETES["n"] - depart >= BUDGET_CLASSEMENTS:
            break
        try:
            r = lire_classement(g(CLASSEMENT.format(slug=slug)))
        except Exception as e:  # noqa: BLE001
            print(f"classement {div:4} {slug:18} illisible ({type(e).__name__})", flush=True)
            continue
        n = sum(len(x["lignes"]) for x in r.get("groupes", []))
        print(f"classement {div:4} {slug:18} HTTP {ES.DERNIER['code']} · {len(r.get('groupes', []))} groupe(s) · {n} équipes"
              f" · avec identifiant {sum(1 for x in r.get('groupes', []) for y in x['lignes'] if y.get('id'))}", flush=True)
        if n >= 2:
            doc["ligues"][div] = {"lu": lu, "slug": slug, **r}
            ok += 1
    _ecrire(f_officiel(), doc)
    print(f"classements officiels : {ok} compétitions lues · {ES.REQUETES['n'] - depart} lectures", flush=True)
    return 0


def effectifs(get, maintenant: dt.datetime) -> int:
    off, doc = charger_officiel(), charger_effectifs()
    auj = maintenant.date().isoformat()
    eq = doc["equipes"]
    voulues = {}
    for div in ES.LIGUES:                                   # les 7 championnats publiés
        o = _d(off["ligues"].get(div))
        for grp in _l(o.get("groupes")):
            for x in _l(_d(grp).get("lignes")):
                if isinstance(x, dict) and x.get("id") and x.get("e") and o.get("slug"):
                    voulues[f"{div}:{x['id']}"] = (div, o["slug"], x["id"], x["e"])
    g, depart = ES._compter(get), ES.REQUETES["n"]
    file = sorted((k for k in voulues if max(str(_d(eq.get(k)).get("lu") or ""), str(_d(eq.get(k)).get("essai") or "")) < auj), key=lambda k: (str(_d(eq.get(k)).get("lu") or ""), k))
    lus = 0
    for k in file:
        if ES.REQUETES["n"] - depart >= BUDGET_EFFECTIFS:
            break
        div, slug, ident, nom = voulues[k]
        try:
            r = lire_effectif(g(EFFECTIF.format(slug=slug, id=ident)))
        except Exception:  # noqa: BLE001
            r = {"joueurs": [], "absents": []}
        ancien = _d(eq.get(k))
        if r["joueurs"]:
            eq[k] = {"lu": auj, "div": div, "nom": nom, "joueurs": r["joueurs"], "absents": r["absents"]}
            lus += 1
        else:                                               # rien de lisible : l'ancien relevé garde SA date
            eq[k] = {**ancien, "div": div, "nom": nom, "lu": ancien.get("lu") or "", "essai": auj,
                     "joueurs": _l(ancien.get("joueurs")), "absents": _l(ancien.get("absents"))}
    limite = (maintenant.date() - dt.timedelta(days=45)).isoformat()
    for k in [k for k, v in eq.items() if k not in voulues and str(_d(v).get("lu") or "") < limite]:
        del eq[k]                                           # une équipe sortie des 7 championnats
    _ecrire(f_effectifs(), doc)
    for div in ES.LIGUES:
        L = [v for v in eq.values() if _d(v).get("div") == div]
        print(f"effectifs {div:4} : {sum(1 for v in L if v.get('joueurs'))}/{sum(1 for k in voulues if k.startswith(div + ':'))} équipes"
              f" · {sum(len(v.get('joueurs') or []) for v in L)} joueurs · {sum(len(v.get('absents') or []) for v in L)} absents signalés"
              f" · stats de saison {sum(1 for v in L for r in (v.get('joueurs') or []) if isinstance(r, list) and len(r) > 5)}"   # 1016
              f" (dont passes {sum(1 for v in L for r in (v.get('joueurs') or []) if isinstance(r, list) and len(r) > 5 and isinstance(r[5], dict) and 'pd' in r[5])})",
              flush=True)
    print(f"effectifs : {lus} relevés ce passage · {ES.REQUETES['n'] - depart} lectures · {len(file)} équipes à relire aujourd'hui",
          flush=True)
    return 0


def _calendrier() -> list:
    out = []
    for nom in ("calendrier.json", "calendrier_espn.json"):
        try:
            out += [c for c in json.load(open(os.path.join(CO.BRUT, nom), encoding="utf-8")).get("matchs", [])
                    if isinstance(c, list) and len(c) >= 5]
        except (OSError, ValueError, AttributeError):
            pass
    return out


def _quand(debut: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(str(debut).replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    except ValueError:
        return None


def dans_fenetre(debut: str, maintenant: dt.datetime) -> bool:
    """Un match commencé depuis moins de HEURES_APRES heures ou prévu sous HEURES_AVANT heures."""
    t = _quand(debut)
    return t is not None and maintenant - dt.timedelta(hours=HEURES_APRES) <= t <= maintenant + dt.timedelta(hours=HEURES_AVANT)


def _archiver(ident: str, ref, j) -> None:
    """1105 (21/12/2026, Lucas : « Creuse ces pistes ») : le résumé ESPN déjà lu part aussi dans le tampon de l'archive
    sans fuite (foot/archive_donnees_match_foot.py : composition avec identifiants des joueurs, heure exacte de
    réception, statistiques si le match est fini). Rien sans FOOT_ARCHIVE_TAMPON ; jamais bloquant."""
    dossier = os.environ.get("FOOT_ARCHIVE_TAMPON")
    if not dossier or not isinstance(j, dict):
        return
    try:
        import archive_donnees_match_foot as AR
        AR.tampon_ajouter(dossier, AR.rec_compo_espn(ident, dt.datetime.now(dt.timezone.utc), ref[2], ref[:2], j))
    except Exception:  # noqa: BLE001
        pass


def compositions(get, maintenant: dt.datetime) -> int:
    doc = charger_compositions()
    ids, compos = doc["ids"], doc["compos"]
    g, depart = ES._compter(get), ES.REQUETES["n"]
    noms = ES.charger_noms()
    # 1. relier les matchs de la fenêtre à leur identifiant ESPN — championnats : le tableau du jour (seulement les
    #    jours où le calendrier annonce un match) ; coupes : foot/brut/coupes.json.gz porte déjà l'identifiant
    jours = {(maintenant + dt.timedelta(hours=h)).astimezone(ES.LONDRES).date() for h in (-HEURES_APRES, 0, HEURES_AVANT)}
    annonces = {(c[0], c[1]) for c in _calendrier()}
    tableaux = 0
    for div, slug in ES.LIGUES.items():
        for jour in sorted(jours):
            if (div, jour.isoformat()) not in annonces or tableaux >= BUDGET_TABLEAUX:
                continue
            tableaux += 1
            try:
                for e in ES.lire(g(ES.JOUR.format(slug=slug, d=f"{jour:%Y%m%d}"))):
                    t = ES.traduire(e, div, noms)
                    if t and not e["annule"] and dans_fenetre(e["debut"], maintenant):
                        ids[f"{div}:{t['date_fd']}:{t['dom_fd']}:{t['ext_fd']}"] = [slug, e["id"], e["debut"]]
            except Exception:  # noqa: BLE001
                continue
    try:
        for c, mm in (_d(ES.charger_coupes().get("matchs"))).items():
            slug = ES.COUPES.get(c)
            for ident, m in _d(mm).items():
                if slug and c != "CDF" and isinstance(m, list) and len(m) >= 6 and m[1] and m[2] and dans_fenetre(str(m[0]), maintenant):
                    ids[f"{c}:{ES.jour_londres(str(m[0]))}:{m[1]}:{m[2]}"] = [slug, str(ident), str(m[0])]
    except Exception:  # noqa: BLE001
        pass
    # 2. les résumés des matchs de la fenêtre encore sans composition complète, les plus proches du coup d'envoi d'abord
    def complet(k):
        c = _d(compos.get(k))
        return all(len(_l(_d(c.get(x)).get("onze"))) == 11 for x in ("dom", "ext"))
    file = sorted((k for k, v in ids.items() if dans_fenetre(v[2], maintenant) and not complet(k)),
                  key=lambda k: abs((_quand(ids[k][2]) - maintenant).total_seconds()))
    lus = trouves = 0
    for k in file:
        if lus >= BUDGET_COMPOSITIONS:
            break
        lus += 1
        try:
            j = g(ES.RESUME.format(slug=ids[k][0], id=ids[k][1]))
            c, a = lire_compositions(j), lire_absents_resume(j)
        except Exception:  # noqa: BLE001
            continue
        _archiver(k, ids[k], j)                       # 1105 : la même réponse, pour l'archive sans fuite (0 requête de plus)
        if c or a:
            compos[k] = {**_d(compos.get(k)), **c, "lu": maintenant.strftime("%Y-%m-%dT%H:%MZ"), **({"abs": a} if a else {})}
            trouves += bool(c)
    limite = (maintenant - dt.timedelta(days=JOURS_GARDES)).strftime("%Y-%m-%dT%H:%MZ")
    for k in [k for k, v in ids.items() if str(v[2]) < limite]:
        ids.pop(k, None)
        compos.pop(k, None)
    _ecrire(f_compositions(), doc)
    print(f"compositions : {len(file)} matchs dans la fenêtre sans composition complète · {tableaux} tableaux et {lus} résumés lus · "
          f"{trouves} avec au moins un onze · {sum(1 for v in compos.values() if v.get('abs'))} avec absents · "
          f"{ES.REQUETES['n'] - depart} lectures", flush=True)
    return 0


# ------------------------------------------------------------------ la sonde : des formes et des compteurs seulement
def _cles(x, n: int = 16) -> list:
    return sorted(str(k) for k in _d(x))[:n]


def sonde(get, maintenant: dt.datetime) -> None:
    """1009 : ce que la source renvoie vraiment (lecture seule). N'imprime QUE des noms de champs, des codes HTTP et
    des compteurs — jamais un nom de joueur ni une donnée en masse. Au plus BUDGET_SONDE lectures."""
    import collections
    g, depart = ES._compter(get), ES.REQUETES["n"]
    reste = lambda: BUDGET_SONDE - (ES.REQUETES["n"] - depart)                    # noqa: E731
    for div, slug in (("F1", "fra.1"), ("E0", "eng.1"), ("F2", "fra.2"), ("NOR", "nor.1"), ("CL", "uefa.champions")):
        if reste() < 5:
            break
        j = g(CLASSEMENT.format(slug=slug))
        r = lire_classement(j)
        ent = _l(_d(_d((_l(_d(j).get("children")) or [{}])[0]).get("standings")).get("entries")) or _l(_d(_d(j).get("standings")).get("entries"))
        print(f"sonde classement {div:3} {slug:15} HTTP {ES.DERNIER['code']} · clés {_cles(j)} · enfants {len(_l(_d(j).get('children')))}"
              f" · groupes lus {len(r.get('groupes', []))} · équipes lues {sum(len(x['lignes']) for x in r.get('groupes', []))}"
              f" · saison « {r.get('saison', '')} »", flush=True)
        print(f"     ligne : clés {_cles(ent[0] if ent else {})} · statistiques {[str(_d(s).get('name')) for s in _l(_d(ent[0] if ent else {}).get('stats'))][:20]}"
              f" · notes {sum(1 for e in ent if _d(e).get('note'))} · pénalités {sum(1 for x in r.get('groupes', []) for y in x['lignes'] if y.get('ded'))}", flush=True)
        ident = next((y["id"] for x in r.get("groupes", []) for y in x["lignes"] if y.get("id")), None)
        if not ident or div in ("NOR", "F2"):
            continue
        j = g(EFFECTIF.format(slug=slug, id=ident))
        e = lire_effectif(j)
        ath = _l(_d(j).get("athletes"))
        a0 = _d(ath[0]) if ath else {}
        a0 = _d((_l(a0.get("items")) or [a0])[0]) if isinstance(a0.get("items"), list) else a0
        statuts = collections.Counter(_txt(_d(_d(x).get("status")).get("name") or _d(_d(x).get("status")).get("type"), 20) for x in ath)
        print(f"sonde effectif   {div:3} HTTP {ES.DERNIER['code']} · clés {_cles(j)} · liste {'groupée' if ath and isinstance(_d(ath[0]).get('items'), list) else 'plate'}"
              f" · {len(e['joueurs'])} joueurs lus · postes {dict(collections.Counter(x[1] for x in e['joueurs']))}"
              f" · avec numéro {sum(1 for x in e['joueurs'] if x[2])} · avec âge {sum(1 for x in e['joueurs'] if x[3])}"
              f" · absents lus {len(e['absents'])} ({dict(collections.Counter(x[1] for x in e['absents']))})", flush=True)
        print(f"     joueur : clés {_cles(a0, 40)} · statuts {dict(statuts)} · avec « injuries » non vide {sum(1 for x in ath if _l(_d(x).get('injuries')))}"
              f" · clés d'une fiche {_cles(next((_l(_d(x).get('injuries'))[0] for x in ath if _l(_d(x).get('injuries'))), {}))}"
              f" · avec « statistics » {sum(1 for x in ath if _d(x).get('statistics'))}", flush=True)
        j = g(BLESSURES.format(slug=slug, id=ident))
        print(f"sonde blessures  {div:3} (teams/ID/injuries) HTTP {ES.DERNIER['code']} · clés {_cles(j)} · "
              f"éléments {len(_l(_d(j).get('injuries')) or _l(_d(j).get('items')))}", flush=True)
        ev = []
        for dj in (0, -1, -2, -3, 1):
            if reste() < 2 or ev:
                break
            ev = ES.lire(g(ES.JOUR.format(slug=slug, d=f"{maintenant.date() + dt.timedelta(days=dj):%Y%m%d}")))
        if not ev:
            print(f"sonde résumé     {div:3} : aucun match sur 4 jours", flush=True)
            continue
        choisi = next((x for x in ev if x["etat"] in ("in", "post")), ev[0])
        j = g(ES.RESUME.format(slug=slug, id=choisi["id"]))
        c, a = lire_compositions(j), lire_absents_resume(j)
        ros = _l(_d(j).get("rosters"))
        r0 = _d(ros[0]) if ros else {}
        p0 = _d((_l(r0.get("roster")) or [{}])[0])
        print(f"sonde résumé     {div:3} état {choisi['etat']} HTTP {ES.DERNIER['code']} · clés {_cles(j, 30)} · « rosters » {len(ros)}"
              f" · clés {_cles(r0)} · système présent {sum(1 for x in ros if _d(x).get('formation'))} · joueurs listés "
              f"{[len(_l(_d(x).get('roster'))) for x in ros]} · titulaires {[sum(1 for y in _l(_d(x).get('roster')) if _d(y).get('starter') is True) for x in ros]}", flush=True)
        print(f"     joueur du résumé : clés {_cles(p0, 30)} · onze lus {sorted(c)} · systèmes lus {sum(1 for v in c.values() if v.get('sys'))}"
              f" · banc {[len(v.get('banc', [])) for v in c.values()]} · « injuries » présent {'injuries' in _d(j)} "
              f"({len(_l(_d(j).get('injuries')))} blocs, {sum(len(v) for v in a.values())} absents lus)", flush=True)
    print(f"sonde 1009 : {ES.REQUETES['n'] - depart} lectures", flush=True)


def main(argv: list[str], get=ES.http) -> int:
    maintenant = dt.datetime.now(dt.timezone.utc)
    for drapeau, fonction in (("--sonde", sonde), ("--classements", classements), ("--effectifs", effectifs),
                              ("--compositions", compositions)):
        if drapeau in argv:
            try:
                fonction(get, maintenant)
            except Exception as e:  # noqa: BLE001 — jamais bloquant pour le reste du foot
                print(f"::warning::{drapeau[2:]} (1009) interrompu ({type(e).__name__} : {e})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
