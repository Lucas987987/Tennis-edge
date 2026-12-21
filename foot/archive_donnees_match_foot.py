#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/archive_donnees_match_foot.py — paquet 1105 (21/12/2026, Lucas : « Creuse ces pistes ») : l'ARCHIVE SANS FUITE
des données de match du foot (absents, compositions, statistiques), pour juger plus tard de nouvelles variables.

    python foot/archive_donnees_match_foot.py --depuis-brut [--apres]   # foot_quotidien.yml : ce qui vient d'être lu
    python foot/archive_donnees_match_foot.py --avant                   # foot_compos.yml (lancé par le worker vers H−50)
    python foot/archive_donnees_match_foot.py --apres                   # les feuilles ESPN des matchs finis (XI, stats)
    (--local DOSSIER : un coffre de fichiers hors du dépôt, pour essayer sans R2)

1105 : l'étude 1104 (foot/etude_1n2_diagnostic_foot.py) montre que l'écart 1N2 de l'algo vient surtout d'un manque de
RÉSOLUTION : il manque à l'algo ce qui se sait juste avant le match (compositions, absences, rotation). Ces données
sont des FAITS de match (l'algo reste indépendant des cotes) ; elles ne valent quelque chose que si l'on sait QUAND elles
étaient connues. Avant ce paquet : les absents (foot/brut/absents_sofa.json) et les compositions ESPN
(foot/brut/compositions_espn.json) étaient gardés 15 jours puis purgés, dans le dépôt PUBLIC, avec l'heure du passage
seulement ; la composition probable du second fournisseur était lue (même requête que les absents) puis jetée.

RÈGLE D'HORODATAGE (écrite AVANT le code ; elle ne change plus)
  H1. Chaque relevé porte « lue_a » : l'heure UTC, à la minute ARRONDIE VERS LE HAUT, à laquelle la réponse a été
      reçue. Quand seule l'heure du passage est connue (fichiers foot/brut), lue_a = heure du passage + MARGE_BRUT
      (10 min, plus que la durée maximale de l'étape) : on suppose toujours la lecture la plus tardive possible.
  H2. coup_envoi = le PLUS TÔT des horaires connus du match (calendrier du site, ESPN, second fournisseur).
  H3. Une donnée n'est UTILISABLE pour un match que si lue_a < coup_envoi (strictement). Sinon elle est gardée, mais
      ne sert jamais à prévoir CE match.
  H4. Composition « officielle » : au moins un côté avec 11 titulaires, lue_a < coup_envoi, et une source qui ne publie
      que la feuille de match officielle (« rosters » d'ESPN — à confirmer par la sonde 1105) ou une réponse marquée
      confirmée (second fournisseur, « confirmed » vrai). « probable » : second fournisseur non confirmé, lue_a <
      coup_envoi. Lue au coup d'envoi ou après : « apres_coup » (qui a COMMENCÉ le match : pour l'historique, H6).
  H5. Statistiques de match (xG, tirs…) : marquées « apres_match », gardées seulement si lue_a ≥ coup_envoi + 100 min
      (match fini). Elles ne servent JAMAIS au match lui-même : seulement de variable cible, ou de force des équipes
      pour les matchs dont le coup d'envoi est postérieur à leur lue_a (stats_anterieures).
  H6. Une composition « apres_coup » d'un match passé (rattrapage foot/rattrapage_compositions_foot.py, ou feuille lue
      après le match) n'est admise comme la feuille officielle publiée ~1 h avant (hypothèse H60) que dans une ÉTUDE du
      passé (foot/etude_compositions_foot.py) ; jamais les entrées / sorties en cours de match pour le match lui-même.
  H7. Jamais purgé, jamais dans le dépôt public : coffre privé R2, prive/foot/archive/AAAA-MM/AAAA-MM-JJ.json (jour de
      Londres du match, celui de l'identifiant du site). Taille estimée : ~5 Ko par match (absents ~0,6 Ko, deux
      compositions avec identifiants ~3 Ko, statistiques ~0,5 Ko) → ~15 Mo par an pour les matchs du site (~2 700 matchs
      de championnat + coupes) ; le rattrapage 2022-26 ajoute ~20 Mo. Au plus MAX_RELEVES relevés par type et par match.
  H8. Pas de requête en double : --depuis-brut ne lit RIEN sur le réseau (il reprend foot/brut et le tampon écrit par
      absents_foot.py et equipes_foot.py pendant leurs propres lectures, avec l'heure exacte de réception). Seules
      lectures propres : --avant (résumés ESPN des matchs qui commencent dans 5 à 75 min sans composition officielle,
      BUDGET_AVANT au plus, PAUSE s entre deux) et --apres (résumés ESPN des matchs finis depuis 2 h 30 à 30 h sans
      feuille ESPN archivée, BUDGET_APRES au plus). ESPN est public et gratuit ; aucun quota payant n'est touché.
  H9. Journal : des compteurs seulement — jamais un nom de joueur ni d'équipe. Toujours lancé par scripts/discret.py.

Fichier d'un jour : {"v": 1105, "jour", "matchs": {id du site: {"div", "dom", "ext", "coup_envoi", "espn": [code, id],
  "absents": [{"lue_a", "src", "connu", "dom": [[nom, type, statut, détail, retour]], "ext": […]}],
  "compos": [{"lue_a", "src", "statut", "confirme", "dom": {"sys", "onze": [[id, nom, poste, numéro, place]],
              "banc": [[id, nom, poste, numéro, entré]]}, "ext": {…}}],
  "stats": [{"lue_a", "src", "apres_match": true, "st": {statistique: [dom, ext]}}]}}}
src : « f » (second fournisseur), « espn » (feuille lue en direct), « espn_hist » (rattrapage), « espn_brut » (copie
de foot/brut/compositions_espn.json, sans identifiants de joueurs).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, "scripts"))
import collecte_foot as CO  # noqa: E402
import equipes_foot as EQ  # noqa: E402
import espn_foot as ES  # noqa: E402

UTC = dt.timezone.utc
PAQUET = 1105
PREFIXE = "prive/foot/archive/"
CLE_DEBUTS = PREFIXE + "debuts.json"          # lu par le worker (footComposAvant) : coups d'envoi des 36 h
MARGE_BRUT = dt.timedelta(minutes=10)         # H1
APRES_MATCH = dt.timedelta(minutes=100)       # H5
MAX_RELEVES = 12                              # H7
BUDGET_AVANT, BUDGET_APRES = 40, 30           # H8 : résumés ESPN par passage
AVANT_MIN, AVANT_MAX = dt.timedelta(minutes=5), dt.timedelta(minutes=75)
APRES_MIN, APRES_MAX = dt.timedelta(hours=2, minutes=30), dt.timedelta(hours=30)
HEURES_DEBUTS = 36
PAUSE = 1.0                                   # secondes entre deux lectures ESPN (rythme raisonnable)
BANC_MAX = 15
RE_SYS = re.compile(r"\d(-\d){1,4}")
RE_JOUR = re.compile(r"\d{4}-\d\d-\d\d")
# statistiques d'équipe ESPN (boxscore) → nos clés ; toute statistique dont le nom évoque des buts attendus → « xg »
STATS_ESPN = {**ES.STATS_ESPN, "accuratePasses": "passes_reussies", "totalPasses": "passes", "blockedShots": "tirs_contres",
              "effectiveTackles": "tacles_reussis", "interceptions": "interceptions", "totalCrosses": "centres",
              "shotsOnGoal": "cadres"}
RE_XG = re.compile(r"expected|^xg$|xgoals", re.I)
# 1106 (21/12/2026, Lucas : « Je veux les xg ») : la clé « xg » n'est donnée qu'aux seuls BUTS ATTENDUS du match
# (« expectedGoals », « Expected goals (xG) », « xG »…) ; RE_XG, plus large, sert seulement à lister les noms vus
# (sonde) — « expectedAssists » ou « expectedGoalsOnTarget » ne deviennent jamais « xg ».
RE_XG_CLE = re.compile(r"^\s*(expected[\s_-]*goals|xgoals|xg)(\s*\(xg\))?\s*$", re.I)
_d, _l, _int, _txt = ES._d, ES._l, ES._int, EQ._txt


class PreconditionFailed(Exception):
    """Même nom que r2_io.PreconditionFailed : l'objet a changé entre la lecture et l'écriture."""


# ------------------------------------------------------------------ heures (H1, H2, H3)
def _t(x) -> dt.datetime | None:
    if isinstance(x, dt.datetime):
        return x.astimezone(UTC) if x.tzinfo else x.replace(tzinfo=UTC)
    try:
        t = dt.datetime.fromisoformat(str(x or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)


def iso_haut(t) -> str:
    """H1 : l'heure UTC à la minute, arrondie VERS LE HAUT (12:41:05 → 12:42) ; "" si illisible."""
    t = _t(t)
    if t is None:
        return ""
    if t.second or t.microsecond:
        t = t.replace(second=0, microsecond=0) + dt.timedelta(minutes=1)
    return t.strftime("%Y-%m-%dT%H:%MZ")


def lue_brut(lu) -> str:
    """H1 : un relevé de foot/brut ne porte que l'heure du passage → la lecture la plus tardive possible."""
    t = _t(lu)
    return iso_haut(t + MARGE_BRUT) if t is not None else ""


def plus_tot(*heures) -> str:
    """H2 : le plus tôt des horaires lisibles (« AAAA-MM-JJTHH:MMZ ») ; "" si aucun."""
    ts = [t for t in (_t(h) for h in heures if h) if t is not None]
    return min(ts).strftime("%Y-%m-%dT%H:%MZ") if ts else ""


def utilisable(releve, coup_envoi) -> bool:
    """H3 : lue_a < coup_envoi, strictement ; faux dès que l'une des deux heures manque ou est illisible."""
    a, b = _t(_d(releve).get("lue_a")), _t(coup_envoi)
    return a is not None and b is not None and a < b


def _complet(cote) -> bool:
    return len(_l(_d(cote).get("onze"))) == 11


def statut_compo(releve, coup_envoi) -> str:
    """H4 : « officielle », « probable » ou « apres_coup » (ou « incomplete » : aucun côté avec 11 titulaires)."""
    r = _d(releve)
    if not (_complet(r.get("dom")) or _complet(r.get("ext"))):
        return "incomplete"
    if not utilisable(r, coup_envoi):
        return "apres_coup"
    if r.get("src") == "f":
        return "officielle" if r.get("confirme") is True else "probable"
    if r.get("src") in ("espn", "espn_brut"):
        return "officielle"
    return "apres_coup"                           # espn_hist : toujours lu après le match


def stats_valable(releve, coup_envoi) -> bool:
    """H5 : des statistiques ne sont gardées que lues au moins 100 min après le coup d'envoi."""
    a, b = _t(_d(releve).get("lue_a")), _t(coup_envoi)
    return a is not None and b is not None and a >= b + APRES_MATCH and bool(_d(_d(releve).get("st")))


# ------------------------------------------------------------------ ce qui peut servir (fonctions pures)
def avant_match(m) -> dict:
    """Ce qu'on savait AVANT le coup d'envoi d'un match archivé : {"absents": dernier relevé utilisable ou None,
    "compo": la dernière composition officielle utilisable, sinon la dernière probable, sinon None}. Jamais de
    statistiques (H5) : elles sont d'après le match."""
    m = _d(m)
    ko = m.get("coup_envoi")
    absents = [r for r in _l(m.get("absents")) if utilisable(r, ko)]
    compos = [r for r in _l(m.get("compos")) if utilisable(r, ko)]
    off = [r for r in compos if statut_compo(r, ko) == "officielle"]
    prob = [r for r in compos if statut_compo(r, ko) == "probable"]
    par_heure = lambda L: sorted(L, key=lambda r: _t(r["lue_a"]))  # noqa: E731
    return {"absents": (par_heure(absents) or [None])[-1], "compo": (par_heure(off) or par_heure(prob) or [None])[-1]}


def stats_anterieures(matchs: dict, equipe: str, coup_envoi_cible) -> list:
    """H5 : les statistiques d'une équipe utilisables pour un match à `coup_envoi_cible` : seulement celles de ses
    matchs commencés AVANT et lues AVANT ce coup d'envoi → [[coup_envoi, côté, st]], du plus ancien au plus récent.
    Le match cible lui-même n'y est jamais (son coup d'envoi n'est pas antérieur au sien)."""
    cible = _t(coup_envoi_cible)
    out = []
    if cible is None:
        return out
    for m in _d(matchs).values():
        m = _d(m)
        ko = _t(m.get("coup_envoi"))
        cote = "dom" if m.get("dom") == equipe else ("ext" if m.get("ext") == equipe else "")
        if not cote or ko is None or ko >= cible:
            continue
        ok = [r for r in _l(m.get("stats")) if stats_valable(r, m.get("coup_envoi")) and _t(r.get("lue_a")) < cible]
        if ok:
            r = sorted(ok, key=lambda r: _t(r["lue_a"]))[-1]
            out.append([m["coup_envoi"], cote, r["st"]])
    return sorted(out, key=lambda x: _t(x[0]))


# ------------------------------------------------------------------ lecteurs défensifs (fonctions pures)
def _ligne_espn(x: dict, titulaire: bool) -> list | None:
    a = _d(x.get("athlete"))
    nom = _txt(a.get("displayName") or a.get("fullName") or a.get("shortName"))
    if not nom:
        return None
    ident = _txt(a.get("id") or x.get("id"), 14)
    poste = _txt(_d(x.get("position")).get("abbreviation") or _d(a.get("position")).get("abbreviation"), 4)
    num = _txt(x.get("jersey") or a.get("jersey"), 3)
    if titulaire:
        return [ident, nom, poste, num, _int(x.get("formationPlace"))]
    return [ident, nom, poste, num, bool(x.get("subbedIn"))]


def lire_compos_espn(j) -> dict:
    """Le résumé ESPN d'un match (« summary?event= ») → {"dom": {"sys", "onze": [[id, nom, poste, numéro, place]],
    "banc": [[id, nom, poste, numéro, entré]]}, "ext": {…}}. Champs lus (formes de foot/equipes_foot.py, sonde 1009,
    test 1077) : rosters[].homeAway / team.id, formation, roster[].starter, athlete.{id, displayName}, jersey,
    position.abbreviation, formationPlace, subbedIn. Un côté seulement s'il a EXACTEMENT 11 titulaires ; {} si rien de
    sûr. Toute forme inattendue ne donne rien (jamais d'erreur)."""
    try:
        j = _d(j)
        ids = EQ._ids_resume(j)
        out: dict = {}
        for r in _l(j.get("rosters")):
            r = _d(r)
            cote = EQ._cote(r, ids)
            if not cote or cote in out:
                continue
            onze, banc = [], []
            for x in _l(r.get("roster")):
                x = _d(x)
                if x.get("starter") is True:
                    ligne = _ligne_espn(x, True)
                    if ligne:
                        onze.append(ligne)
                elif x.get("starter") is False and len(banc) < BANC_MAX:
                    ligne = _ligne_espn(x, False)
                    if ligne:
                        banc.append(ligne)
            if len(onze) != 11:
                continue
            if all(isinstance(l[4], int) for l in onze):
                onze.sort(key=lambda l: l[4])
            sys_ = _txt(r.get("formation"), 12)
            out[cote] = {"sys": sys_ if RE_SYS.fullmatch(sys_) else "", "onze": onze, "banc": banc}
        return out
    except Exception:  # noqa: BLE001 — jamais bloquant
        return {}


def _fini_espn(j) -> bool:
    comp = _d((_l(_d(_d(j).get("header")).get("competitions")) or [{}])[0])
    return bool(_d(_d(comp.get("status")).get("type")).get("completed"))


def lire_stats_espn(j) -> dict:
    """Les statistiques d'équipe d'un match FINI d'après le résumé ESPN (boxscore.teams[].statistics[] {name,
    displayValue}) → {clé: [dom, ext]} ; {} si le match n'est pas fini ou si rien n'est lisible. Une statistique dont le
    nom évoque des buts attendus (« expected… », « xG ») devient « xg » — la sonde 1105 dira si ESPN en donne."""
    try:
        j = _d(j)
        if not _fini_espn(j):
            return {}
        ids = EQ._ids_resume(j)
        par: dict = {}
        for t in _l(_d(j.get("boxscore")).get("teams")):
            t = _d(t)
            cote = EQ._cote(t, ids)
            if not cote or cote in par:
                continue
            v = {}
            for s in _l(t.get("statistics")):
                s = _d(s)
                nom = str(s.get("name") or "")
                cle = "xg" if RE_XG_CLE.search(nom) else STATS_ESPN.get(nom)   # 1106 : xG au sens strict
                if not cle or cle in v:
                    continue
                brut = s.get("displayValue") if s.get("displayValue") is not None else s.get("value")
                try:
                    x = float(str(brut).replace("%", "").replace(",", "."))
                except (TypeError, ValueError):
                    continue
                if x == x and 0 <= x < 1e4:
                    v[cle] = round(x, 2) if cle in ("xg", "possession") else int(round(x))
            par[cote] = v
        dom, ext = par.get("dom", {}), par.get("ext", {})
        return {k: [dom[k], ext[k]] for k in dom if k in ext}
    except Exception:  # noqa: BLE001
        return {}


def lire_compos_fournisseur(j) -> dict:
    """La réponse « lineups » du second fournisseur (celle qu'absents_foot lit déjà pour les absents) → {"confirme":
    bool | None, "dom": {"sys", "onze": [[id, nom, poste, numéro, None]], "banc": [[…, False]]}, "ext": {…}}. Champs :
    confirmed, home/away.formation, players[].player.{id, name, shortName, position}, players[].substitute,
    shirtNumber / jerseyNumber. Un côté seulement avec EXACTEMENT 11 titulaires ; {} si rien de sûr."""
    try:
        j = _d(j)
        out: dict = {}
        for cle, cote in (("home", "dom"), ("away", "ext")):
            c = _d(j.get(cle))
            onze, banc = [], []
            for x in _l(c.get("players")):
                x = _d(x)
                p = _d(x.get("player"))
                nom = _txt(p.get("name") or p.get("shortName"))
                if not nom:
                    continue
                ligne = [_txt(p.get("id"), 14), nom, _txt(x.get("position") or p.get("position"), 4),
                         _txt(x.get("shirtNumber") or x.get("jerseyNumber"), 3)]
                if x.get("substitute") is True:
                    if len(banc) < BANC_MAX:
                        banc.append(ligne + [False])
                elif x.get("substitute") is False or "substitute" not in x:
                    onze.append(ligne + [None])
            if len(onze) == 11:
                sys_ = _txt(c.get("formation"), 12)
                out[cote] = {"sys": sys_ if RE_SYS.fullmatch(sys_) else "", "onze": onze, "banc": banc}
        if out:
            out["confirme"] = j.get("confirmed") if isinstance(j.get("confirmed"), bool) else None
        return out
    except Exception:  # noqa: BLE001
        return {}


# ------------------------------------------------------------------ fusion (fonctions pures)
def _empreinte(r: dict) -> str:
    return hashlib.sha1(json.dumps({k: v for k, v in r.items() if k not in ("lue_a", "statut")}, sort_keys=True,
                                   ensure_ascii=False).encode("utf-8")).hexdigest()


def _unir(anciens, nouveaux) -> list:
    """Union des relevés : un contenu identique (même source) n'est gardé qu'une fois, avec la lue_a la plus TÔT (on
    le savait dès cette heure-là). Triés par lue_a ; au plus MAX_RELEVES (le premier et les plus récents)."""
    par: dict = {}
    for r in list(_l(anciens)) + list(_l(nouveaux)):
        if not isinstance(r, dict) or _t(r.get("lue_a")) is None:
            continue
        e = _empreinte(r)
        if e not in par or _t(r["lue_a"]) < _t(par[e]["lue_a"]):
            par[e] = dict(r)
    L = sorted(par.values(), key=lambda r: (_t(r["lue_a"]), str(r.get("src"))))
    return L if len(L) <= MAX_RELEVES else [L[0]] + L[-(MAX_RELEVES - 1):]


def fusionner(ancien, nouveau) -> dict:
    """Un match de l'archive + de nouveaux relevés → le match fusionné (idempotent : fusionner deux fois ne change
    rien). coup_envoi = le plus tôt connu (H2) ; statuts recalculés (H4) ; statistiques non valables écartées (H5)."""
    a, n = _d(ancien), _d(nouveau)
    m = {k: a.get(k) if a.get(k) not in (None, "", []) else n.get(k)
         for k in ("div", "dom", "ext", "dom_espn", "ext_espn", "espn", "f", "score") if a.get(k) or n.get(k)}
    m["coup_envoi"] = plus_tot(a.get("coup_envoi"), n.get("coup_envoi"))
    for k in ("absents", "compos", "stats"):
        L = _unir(a.get(k), n.get(k))
        if k == "compos":
            for r in L:
                r["statut"] = statut_compo(r, m["coup_envoi"])
            L = [r for r in L if r["statut"] != "incomplete"]
            # la copie de foot/brut (sans identifiants, heure du passage + 10 min) ne sert plus dès qu'une lecture ESPN
            # exacte (tampon, --avant, --apres) existe à une heure antérieure ou égale : même feuille, mieux décrite
            t_espn = [_t(r["lue_a"]) for r in L if r.get("src") == "espn"]
            if t_espn:
                L = [r for r in L if r.get("src") != "espn_brut" or _t(r["lue_a"]) < min(t_espn)]
        elif k == "stats":
            L = [dict(r, apres_match=True) for r in L if stats_valable(r, m["coup_envoi"])]
        if L:
            m[k] = L
    return m


def jour_de(ident: str, coup_envoi: str = "") -> str:
    """Le jour du fichier : celui de l'identifiant du site (« div:AAAA-MM-JJ:dom:ext », jour de Londres), sinon le
    jour de Londres du coup d'envoi."""
    p = str(ident or "").split(":")
    if len(p) >= 2 and RE_JOUR.fullmatch(p[1]):
        return p[1]
    t = _t(coup_envoi)
    return t.astimezone(ES.LONDRES).date().isoformat() if t is not None else ""


def cle_jour(jour: str) -> str:
    return f"{PREFIXE}{jour[:7]}/{jour}.json"


def depuis_id(ident: str) -> dict:
    """« F1:2026-12-21:Paris SG:Lens » → {"div", "dom", "ext"} (les noms du site)."""
    p = str(ident or "").split(":", 3)
    return {"div": p[0], "dom": p[2], "ext": p[3]} if len(p) == 4 and p[2] and p[3] else {}


# ------------------------------------------------------------------ coffre
class CoffreLocal:
    """Un coffre de fichiers (essais, tests) : mêmes appels que r2_io.R2 (get_with_etag, put, list). Refusé dans le
    dépôt (H7 : jamais dans le dépôt public)."""

    def __init__(self, racine: str):
        r = os.path.realpath(racine)
        if r == os.path.realpath(RACINE) or r.startswith(os.path.realpath(RACINE) + os.sep):
            raise ValueError("coffre local refusé : il doit être hors du dépôt")
        self.racine = r

    def _f(self, cle: str) -> str:
        return os.path.join(self.racine, *cle.split("/"))

    def get_with_etag(self, cle):
        try:
            with open(self._f(cle), "rb") as f:
                b = f.read()
        except OSError:
            return None
        return b, hashlib.md5(b).hexdigest()

    def get(self, cle):
        g = self.get_with_etag(cle)
        return None if g is None else g[0]

    def put(self, cle, data: bytes, create_only=False, if_match=None, content_type=None):
        g = self.get_with_etag(cle)
        if (create_only and g is not None) or (if_match and (g is None or g[1] != if_match)):
            raise PreconditionFailed(cle)
        os.makedirs(os.path.dirname(self._f(cle)), exist_ok=True)
        with open(self._f(cle), "wb") as f:
            f.write(bytes(data))
        return hashlib.md5(bytes(data)).hexdigest()

    def list(self, prefixe):
        out = []
        base = self._f(prefixe.rstrip("/"))
        for d, _, fs in os.walk(base):
            for n in fs:
                p = os.path.join(d, n)
                out.append((os.path.relpath(p, self.racine).replace(os.sep, "/"), os.path.getsize(p)))
        return sorted(out)


def _json(b, defaut):
    try:
        return json.loads(b.decode("utf-8") if isinstance(b, (bytes, bytearray)) else b)
    except (ValueError, AttributeError, UnicodeDecodeError):
        return defaut


def lire_jour(cf, jour: str) -> dict:
    g = cf.get_with_etag(cle_jour(jour))
    doc = _json(g[0], None) if g else None
    return doc if isinstance(doc, dict) and isinstance(doc.get("matchs"), dict) else {"v": PAQUET, "jour": jour, "matchs": {}}


def ecrire_jours(cf, ajouts: dict, essais: int = 5) -> dict:
    """ajouts = {jour: {id: match}} → chaque fichier du jour relu, fusionné, réécrit SI son contenu change, avec
    contrôle de version (if_match / create_only) : deux passages en même temps ne s'écrasent pas. Un fichier présent
    mais illisible n'est JAMAIS réécrit. Renvoie {"ecrits", "inchanges", "illisibles", "conflits"}."""
    bilan = {"ecrits": 0, "inchanges": 0, "illisibles": 0, "conflits": 0}
    for jour, mm in sorted(ajouts.items()):
        if not jour or not mm:
            continue
        cle = cle_jour(jour)
        for _ in range(essais):
            g = cf.get_with_etag(cle)
            doc = _json(g[0], None) if g else {"v": PAQUET, "jour": jour, "matchs": {}}
            if not isinstance(doc, dict) or not isinstance(doc.get("matchs"), dict):
                bilan["illisibles"] += 1
                print("::warning::archive foot : un fichier du jour est illisible au coffre, il n'est pas réécrit", flush=True)
                break
            avant = json.dumps(doc, sort_keys=True, ensure_ascii=False)
            for ident, m in mm.items():
                doc["matchs"][ident] = fusionner(doc["matchs"].get(ident), m)
            texte = json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            if g and json.dumps(json.loads(texte), sort_keys=True, ensure_ascii=False) == avant:
                bilan["inchanges"] += 1
                break
            try:
                cf.put(cle, texte.encode("utf-8"), create_only=g is None, if_match=g[1] if g else None,
                       content_type="application/json; charset=utf-8")
                bilan["ecrits"] += 1
                break
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ != "PreconditionFailed":
                    raise
                bilan["conflits"] += 1
    return bilan


# ------------------------------------------------------------------ 1106 : l'avancement du rattrapage (lu par le worker)
# 1106 (21/12/2026, Lucas : « oui active la sonde » — sans avoir à cliquer) : un PETIT fichier au coffre privé, écrit par
# la sonde, chaque lot et l'étude (foot/rattrapage_compositions_foot.py, foot/etude_compositions_foot.py), lu par le
# worker (rattrapageComposAuto, workers/algo/worker.js) qui enchaîne lots et étude et prévient Lucas sur le Telegram
# privé. Sections : « sonde », « lot », « etude » ; chacune porte « fin » (heure UTC de fin, à la minute) et « message »
# (le texte du Telegram privé, des champs et des compteurs). Contrôle de version : jamais deux écritures croisées.
CLE_AVANCEMENT = PREFIXE + "rattrapage_avancement.json"


def ecrire_avancement(cf, section: str, valeurs: dict, essais: int = 5) -> bool:
    """Remplace la section `section` du fichier d'avancement (les autres sections sont gardées). Jamais bloquant."""
    for _ in range(essais):
        try:
            g = cf.get_with_etag(CLE_AVANCEMENT)
            doc = _json(g[0], None) if g else None
            doc = doc if isinstance(doc, dict) else {}
            doc[section] = valeurs
            doc["v"], doc["maj"] = 1106, dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ")
            cf.put(CLE_AVANCEMENT, json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                   create_only=g is None, if_match=g[1] if g else None, content_type="application/json; charset=utf-8")
            return True
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ != "PreconditionFailed":
                print(f"::warning::avancement 1106 non écrit ({type(e).__name__})", flush=True)
                return False
    return False


def lire_avancement(cf) -> dict:
    try:
        d = _json(cf.get(CLE_AVANCEMENT) or b"", None)
    except Exception:  # noqa: BLE001
        d = None
    return d if isinstance(d, dict) else {}


def couverture_xg(cf, maintenant: dt.datetime, jours: int = 7) -> dict:
    """1106 (Lucas : « Je veux les xg ») : sur les `jours` derniers jours (jour de Londres, aujourd'hui compris), les
    matchs DU SITE (identifiant « div:date:dom:ext ») présents dans l'archive et terminés (coup d'envoi + 2 h 30 passé),
    et ceux dont un relevé de statistiques porte « xg » (par source : f = second fournisseur, espn, espn_hist).
    Des compteurs seulement."""
    out = {"jours": jours, "termines": 0, "avec_xg": 0, "par_src": {}}
    auj = maintenant.astimezone(ES.LONDRES).date()
    for k in range(jours):
        jour = (auj - dt.timedelta(days=k)).isoformat()
        try:
            doc = lire_jour(cf, jour)
        except Exception:  # noqa: BLE001
            continue
        for ident, m in _d(doc.get("matchs")).items():
            m = _d(m)
            t = _t(m.get("coup_envoi"))
            if not depuis_id(ident) or t is None or maintenant - t < dt.timedelta(hours=2, minutes=30):
                continue
            out["termines"] += 1
            srcs = sorted({str(r.get("src")) for r in _l(m.get("stats")) if "xg" in _d(_d(r).get("st"))})
            if srcs:
                out["avec_xg"] += 1
                for s_ in srcs:
                    out["par_src"][s_] = out["par_src"].get(s_, 0) + 1
    return out


def _ajouter(ajouts: dict, ident: str, m: dict) -> None:
    jour = jour_de(ident, m.get("coup_envoi", ""))
    if jour:
        bloc = ajouts.setdefault(jour, {})
        bloc[ident] = fusionner(bloc.get(ident), m)


# ------------------------------------------------------------------ tampon (écrit par absents_foot / equipes_foot)
F_TAMPON = "releves_1105.jsonl"


def tampon_ajouter(dossier: str, rec: dict) -> bool:
    """Ajoute un relevé au tampon du passage (une ligne JSON). Jamais bloquant ; rien sans dossier."""
    if not dossier or not isinstance(rec, dict):
        return False
    try:
        os.makedirs(dossier, exist_ok=True)
        with open(os.path.join(dossier, F_TAMPON), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
        return True
    except (OSError, TypeError, ValueError):
        return False


def tampon_lire(dossier: str) -> list:
    out = []
    try:
        with open(os.path.join(dossier, F_TAMPON), encoding="utf-8") as f:
            for l in f:
                x = _json(l, None)
                if isinstance(x, dict) and x.get("id"):
                    out.append(x)
    except (OSError, TypeError):
        pass
    return out


def rec_compo_espn(ident: str, lue_a, debut: str, espn, j) -> dict:
    """Le relevé de tampon d'un résumé ESPN lu (equipes_foot --compositions, --avant, --apres)."""
    return {"t": "espn", "id": ident, "lue_a": iso_haut(lue_a), "debut": str(debut or ""), "espn": list(espn or []),
            "compo": lire_compos_espn(j), "abs": EQ.lire_absents_resume(j), "st": lire_stats_espn(j)}


def match_depuis_rec(rec: dict, src: str = "espn") -> dict:
    """Un relevé de tampon → un match de l'archive (sans fusion)."""
    r = _d(rec)
    lue = iso_haut(r.get("lue_a"))
    m = {**depuis_id(r.get("id")), "coup_envoi": plus_tot(r.get("debut"))}
    if r.get("espn"):
        m["espn"] = list(r["espn"])[:2]
    if r.get("f"):
        m["f"] = str(r["f"])
    c = _d(r.get("compo"))
    cotes = {k: c[k] for k in ("dom", "ext") if _complet(c.get(k))}
    if cotes:
        m["compos"] = [{"lue_a": lue, "src": src, **({"confirme": c.get("confirme")} if src == "f" else {}), **cotes}]
    a = _d(r.get("abs"))
    if a.get("connu") or a.get("dom") or a.get("ext"):
        m["absents"] = [{"lue_a": lue, "src": src, "connu": bool(a.get("connu", True)),
                         **{k: a[k] for k in ("dom", "ext") if _l(a.get(k))}}]
    if _d(r.get("st")):
        m["stats"] = [{"lue_a": lue, "src": src, "apres_match": True, "st": r["st"]}]
    return m


# ------------------------------------------------------------------ --depuis-brut (aucune lecture réseau, H8)
def depuis_brut(brut: str, tampon: str | None = None) -> tuple[dict, dict]:
    """(ajouts {jour: {id: match}}, compteurs) d'après foot/brut (absents_sofa.json, compositions_espn.json) et le
    tampon du passage. Les relevés du tampon ont l'heure exacte de réception ; ceux de foot/brut, l'heure du passage
    + MARGE_BRUT (H1). La fusion garde, pour un même contenu, la lecture la plus tôt."""
    ajouts: dict = {}
    n = {"absents": 0, "compos": 0, "stats": 0, "tampon": 0}
    ab = EQ._lire(os.path.join(brut, "absents_sofa.json"), {"matchs": {}, "stats": {}})
    for ident, v in _d(ab.get("matchs")).items():
        v = _d(v)
        lue = lue_brut(v.get("lu"))
        if not lue or not depuis_id(ident):
            continue
        rel = {"lue_a": lue, "src": "f", "connu": bool(v.get("connu")),
               **{k: v[k] for k in ("dom", "ext") if _l(v.get(k))}}
        _ajouter(ajouts, ident, {**depuis_id(ident), "coup_envoi": plus_tot(v.get("debut")), "absents": [rel]})
        n["absents"] += 1
    for ident, v in _d(ab.get("stats")).items():
        v = _d(v)
        lue = lue_brut(v.get("lu"))
        if not lue or not depuis_id(ident) or not _d(v.get("st")):
            continue
        _ajouter(ajouts, ident, {**depuis_id(ident), "coup_envoi": plus_tot(v.get("debut")),
                                 "stats": [{"lue_a": lue, "src": "f", "apres_match": True, "st": v["st"]}]})
        n["stats"] += 1
    co = EQ._lire(os.path.join(brut, "compositions_espn.json"), {"ids": {}, "compos": {}})
    ids = _d(co.get("ids"))
    for ident, ref in ids.items():
        if isinstance(ref, list) and len(ref) >= 3 and depuis_id(ident):
            _ajouter(ajouts, ident, {**depuis_id(ident), "coup_envoi": plus_tot(ref[2]), "espn": [str(ref[0]), str(ref[1])]})
    for ident, v in _d(co.get("compos")).items():
        v = _d(v)
        lue = lue_brut(v.get("lu"))
        if not lue or not depuis_id(ident):
            continue
        cotes = {}
        for k in ("dom", "ext"):
            c = _d(v.get(k))
            if len(_l(c.get("onze"))) == 11:                  # [numéro, nom, poste] → [id, nom, poste, numéro, place]
                cotes[k] = {"sys": _txt(c.get("sys"), 12),
                            "onze": [["", _txt(x[1]), _txt(x[2], 4), _txt(x[0], 3), None] for x in _l(c.get("onze"))
                                     if isinstance(x, list) and len(x) >= 3],
                            "banc": [["", _txt(x[1]), _txt(x[2], 4), _txt(x[0], 3), False] for x in _l(c.get("banc"))
                                     if isinstance(x, list) and len(x) >= 3]}
        ref = ids.get(ident) if isinstance(ids.get(ident), list) else []
        m = {**depuis_id(ident), "coup_envoi": plus_tot(ref[2] if len(ref) >= 3 else "")}
        if cotes:
            m["compos"] = [{"lue_a": lue, "src": "espn_brut", **cotes}]
            n["compos"] += 1
        a = _d(v.get("abs"))
        if a:
            m["absents"] = [{"lue_a": lue, "src": "espn", "connu": True, **{k: a[k] for k in ("dom", "ext") if _l(a.get(k))}}]
        _ajouter(ajouts, ident, m)
    for rec in tampon_lire(tampon) if tampon else []:
        src = "f" if rec.get("t") in ("f", "stats_f") else "espn"
        m = match_depuis_rec(rec, src)
        if not m.get("div"):
            continue
        _ajouter(ajouts, rec["id"], m)
        n["tampon"] += 1
    return ajouts, n


def debuts(brut: str, maintenant: dt.datetime) -> dict:
    """Le fichier lu par le worker : les coups d'envoi des HEURES_DEBUTS prochaines heures des matchs reliés à ESPN,
    et, pour --avant / --apres, leurs références ESPN (y compris les matchs commencés depuis 30 h au plus)."""
    co = EQ._lire(os.path.join(brut, "compositions_espn.json"), {"ids": {}, "compos": {}})
    matchs, deb = {}, set()
    for ident, ref in _d(co.get("ids")).items():
        if not (isinstance(ref, list) and len(ref) >= 3 and depuis_id(ident)):
            continue
        t = _t(ref[2])
        if t is None or not (maintenant - APRES_MAX <= t <= maintenant + dt.timedelta(hours=HEURES_DEBUTS)):
            continue
        matchs[ident] = [str(ref[0]), str(ref[1]), t.strftime("%Y-%m-%dT%H:%MZ")]
        if t > maintenant:
            deb.add(t.strftime("%Y-%m-%dT%H:%M:00Z"))
    return {"v": PAQUET, "maj": maintenant.strftime("%Y-%m-%dT%H:%MZ"), "debuts": sorted(deb), "matchs": matchs}


# ------------------------------------------------------------------ --avant / --apres (résumés ESPN, H8)
def _lire_resumes(cf, get, refs: dict, choisir, budget: int, horloge, dormir, src: str = "espn") -> dict:
    """Lit le résumé ESPN des matchs retenus par `choisir(id, ref, match archivé)`, les plus proches d'abord ;
    lue_a = l'heure de RÉCEPTION de chaque réponse (H1). Renvoie des compteurs."""
    n = {"candidats": 0, "lus": 0, "officielles": 0, "apres_coup": 0, "stats": 0, "vides": 0}
    jours: dict = {}
    file = []
    for ident, ref in refs.items():
        jour = jour_de(ident, ref[2])
        if jour not in jours:
            jours[jour] = lire_jour(cf, jour)["matchs"]
        if choisir(ident, ref, _d(jours[jour].get(ident))):
            file.append((abs((_t(ref[2]) - horloge()).total_seconds()), ident, ref))
    file.sort()
    n["candidats"] = len(file)
    ajouts: dict = {}
    for _, ident, ref in file[:budget]:
        if n["lus"]:
            dormir(PAUSE)
        j = get(ES.RESUME.format(slug=ref[0], id=ref[1]))
        recu = horloge()
        n["lus"] += 1
        if not isinstance(j, dict):
            n["vides"] += 1
            continue
        m = match_depuis_rec(rec_compo_espn(ident, recu, ref[2], ref[:2], j), src)
        st = [statut_compo(r, m.get("coup_envoi")) for r in m.get("compos", [])]
        n["officielles"] += st.count("officielle")
        n["apres_coup"] += st.count("apres_coup")
        n["stats"] += bool(m.get("stats"))
        n["vides"] += not (m.get("compos") or m.get("stats"))
        _ajouter(ajouts, ident, m)
    n.update({f"fichiers_{k}": v for k, v in ecrire_jours(cf, ajouts).items()})
    return n


def avant(cf, get, maintenant=None, horloge=None, dormir=time.sleep, budget: int = BUDGET_AVANT) -> dict:
    """--avant : les matchs qui commencent dans 5 à 75 minutes sans composition officielle ESPN archivée."""
    horloge = horloge or (lambda: dt.datetime.now(UTC))
    maintenant = maintenant or horloge()
    refs = _d(_json(cf.get(CLE_DEBUTS) or b"", {}).get("matchs")) if cf.get(CLE_DEBUTS) else {}
    refs = {k: v for k, v in refs.items() if isinstance(v, list) and len(v) >= 3 and _t(v[2]) is not None}

    def choisir(ident, ref, m):
        t = _t(ref[2])
        if not (maintenant + AVANT_MIN <= t <= maintenant + AVANT_MAX):
            return False
        return not any(r.get("src") == "espn" and statut_compo(r, m.get("coup_envoi") or ref[2]) == "officielle"
                       for r in _l(m.get("compos")))
    return _lire_resumes(cf, get, refs, choisir, budget, horloge, dormir)


def apres(cf, get, maintenant=None, horloge=None, dormir=time.sleep, budget: int = BUDGET_APRES) -> dict:
    """--apres : les matchs finis depuis 2 h 30 à 30 h sans feuille ESPN archivée (statistiques ESPN) — ils donnent les
    XI de l'historique (force alignée des matchs suivants) et les statistiques d'après match."""
    horloge = horloge or (lambda: dt.datetime.now(UTC))
    maintenant = maintenant or horloge()
    refs = _d(_json(cf.get(CLE_DEBUTS) or b"", {}).get("matchs")) if cf.get(CLE_DEBUTS) else {}
    refs = {k: v for k, v in refs.items() if isinstance(v, list) and len(v) >= 3 and _t(v[2]) is not None}

    def choisir(ident, ref, m):
        t = _t(ref[2])
        if not (maintenant - APRES_MAX <= t <= maintenant - APRES_MIN):
            return False
        return not any(r.get("src") == "espn" for r in _l(m.get("stats")))
    return _lire_resumes(cf, get, refs, choisir, budget, horloge, dormir)


# ------------------------------------------------------------------ lancement
def _coffre(args: list):
    if "--local" in args:
        i = args.index("--local")
        return CoffreLocal(args[i + 1])
    import r2_io
    return r2_io.client(quiet=True)


def main(argv=None, get=None, cf=None, maintenant=None, horloge=None, dormir=time.sleep) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    horloge = horloge or (lambda: dt.datetime.now(UTC))
    maintenant = maintenant or horloge()
    get = get or ES.http
    try:
        cf = cf or _coffre(args)
    except (ValueError, IndexError) as e:
        print(f"::warning::archive foot 1105 : {e}", flush=True)
        return 0
    if cf is None:
        print("::warning::archive foot 1105 : coffre indisponible, rien d'archivé", flush=True)
        return 0
    try:
        if "--depuis-brut" in args:
            tampon = os.environ.get("FOOT_ARCHIVE_TAMPON") or None
            ajouts, n = depuis_brut(CO.BRUT, tampon)
            b = ecrire_jours(cf, ajouts)
            doc = debuts(CO.BRUT, maintenant)
            cf.put(CLE_DEBUTS, json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                   content_type="application/json; charset=utf-8")
            print(f"archive 1105 : {sum(len(v) for v in ajouts.values())} matchs · {n['absents']} relevés d'absents · "
                  f"{n['compos']} compositions · {n['stats']} statistiques · {n['tampon']} relevés du tampon · "
                  f"{b['ecrits']} fichiers écrits, {b['inchanges']} inchangés, {b['conflits']} conflits · "
                  f"{len(doc['debuts'])} coups d'envoi à venir", flush=True)
        for drapeau, f in (("--avant", avant), ("--apres", apres)):
            if drapeau in args:
                n = f(cf, get, maintenant=maintenant, horloge=horloge, dormir=dormir)
                print(f"archive 1105 {drapeau[2:]} : {n['candidats']} matchs candidats · {n['lus']} résumés lus · "
                      f"{n['officielles']} compositions officielles · {n['apres_coup']} après coup · {n['stats']} feuilles "
                      f"de statistiques · {n['vides']} vides · {n['fichiers_ecrits']} fichiers écrits", flush=True)
    except Exception as e:  # noqa: BLE001 — jamais bloquant pour le reste du foot
        print(f"::warning::archive foot 1105 interrompue ({type(e).__name__})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
