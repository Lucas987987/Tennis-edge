#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/espn_foot.py — paquet 953 : résultats rapides, calendrier long et direct du foot (ESPN, public, gratuit).

    python foot/espn_foot.py --sonde        # lecture seule : ce qu'ESPN renvoie pour chaque championnat et coupe
    python foot/espn_foot.py --noms         # table des noms ESPN → football-data (foot/brut/noms_espn.json)
    python foot/espn_foot.py --rapides      # résultats des 10 derniers jours (foot/brut/rapides.json)
    python foot/espn_foot.py --calendrier   # matchs des 21 prochains jours (foot/brut/calendrier_espn.json)
    python foot/espn_foot.py --championnats-espn   # 987 : résultats des championnats lus sur ESPN seulement (Croatie…)
    python foot/espn_foot.py --details-coupes      # 987 : mi-temps et statistiques des matchs de coupe (par passages)
    python foot/espn_foot.py --joueurs             # 987 : buteurs, passeurs, cartons de la saison (championnats publiés, coupes)
    python foot/espn_foot.py --joueurs-historique  # 988 : les mêmes pour les saisons passées, par tranches (budget par passage)
    python foot/espn_foot.py --qualifs             # 993 : tours préliminaires des Coupes d'Europe depuis 2011 (résultats seuls)

football-data reste LA référence du modèle (mêmes noms depuis 2010, tirs cadrés). ESPN sert à :
  - juger le suivi le soir même (football-data publie parfois les scores un à deux jours après) ;
  - voir plus loin que la semaine du calendrier de football-data ;
  - le direct (le worker relit le tableau ESPN du jour, avec la table des noms publiée au coffre).
Aucune cote n'est lue : seulement les équipes, l'heure, l'état et le score.

Noms : ESPN écrit « Paris Saint-Germain », football-data « Paris SG ». La table est apprise automatiquement : chaque
match de la saison en cours présent des deux côtés (même jour à ±1 jour, même score) donne un couple de noms ; un nom
n'est retenu que s'il est vu au moins deux fois et toujours associé au même nom football-data.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zoneinfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte_foot as CO  # noqa: E402
import reglementaire_foot as RG  # noqa: E402

# 965 : la première sonde (13/12) a reçu 0 match partout en ~0,1 s — refus immédiat de l'adresse avec « &limit=500 ».
# Plus de « limit » ; une plage refusée est relue jour par jour ; la sonde affiche le code HTTP de chaque variante.
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d1}-{d2}"
JOUR = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}"
NU = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
MOIS = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={m}"
DERNIER = {"code": None}
# 972 : la sonde du 14/12 l'a montré — une PLAGE de dates est refusée (HTTP 400) pour le foot, un JOUR passe. On essaie
# donc le MOIS (« dates=AAAAMM ») une fois ; s'il est refusé aussi, jour par jour. Le choix est retenu pour le passage,
# et chaque lecture compte dans un budget de requêtes (REQUETES) pour ne jamais faire tourner un workflow des heures.
FORMAT = {"plage": None, "mois": None}
REQUETES = {"n": 0}
MEMO_MOIS: dict = {}
# 991 (sonde du 14/12 : Suisse, Roumanie, Irlande, Finlande — le code répond, mais le tableau AU MOIS rend 0 match alors
# que football-data en compte des dizaines sur la même période) : ces codes se lisent JOUR PAR JOUR. Si l'appelant
# connaît les jours de match (football-data), seuls ces jours sont lus ; sinon tous les jours de la tranche. Un code
# découvert ainsi (mois vide alors que football-data a des matchs) est retenu dans foot/brut/espn_formats.json.
F_FORMATS = os.path.join(CO.BRUT, "espn_formats.json")
MODE_JOUR_DEFAUT = {"sui.1", "rou.1", "irl.1", "fin.1"}


def _formats() -> set:
    try:
        return set(json.load(open(F_FORMATS, encoding="utf-8")).get("jour", [])) | MODE_JOUR_DEFAUT
    except (OSError, ValueError):
        return set(MODE_JOUR_DEFAUT)


MODE_JOUR = _formats()


def retenir_mode_jour(slug: str) -> None:
    if slug in MODE_JOUR:
        return
    MODE_JOUR.add(slug)
    try:
        os.makedirs(os.path.dirname(F_FORMATS), exist_ok=True)
        with open(F_FORMATS, "w", encoding="utf-8") as f:
            json.dump({"jour": sorted(MODE_JOUR - MODE_JOUR_DEFAUT)}, f)
    except OSError:
        pass                                 # 976 : un mois lu une seule fois par passage (tranches de 30 jours à cheval)
PLAFOND_MOIS = 100                                   # 974 : la sonde du 14/12 — « dates=2026 » rend exactement 100 matchs (plafond)
LIGUES = {"F1": "fra.1", "E0": "eng.1", "D1": "ger.1", "I1": "ita.1", "SP1": "esp.1", "F2": "fra.2", "E1": "eng.2"}
COUPES = {"CL": "uefa.champions", "EL": "uefa.europa", "ECL": "uefa.europa.conf", "CDF": "fra.coupe_de_france"}
# 964 : les championnats « données » (collecte_foot.DIVS_DONNEES), pour relier les noms des équipes des coupes
LIGUES_DONNEES = {"P1": "por.1", "N1": "ned.1", "B1": "bel.1", "SC0": "sco.1", "T1": "tur.1", "G1": "gre.1"}
# 983 : les dix championnats « new leagues » (collecte_foot.DIVS_NOUVEAUX). Leurs codes ESPN sont PROBABLES, pas encore
# vérifiés : chaque code est d'abord essayé sans date (slug_ok) ; un code refusé est écarté pour le passage (aucune
# lecture de plus, et il ne fausse pas le choix plage / mois / jour des autres championnats). « --sonde » les liste.
LIGUES_NOUVELLES = {"AUT": "aut.1", "SWZ": "sui.1", "DNK": "den.1", "NOR": "nor.1", "SWE": "swe.1", "POL": "pol.1",
                    "ROU": "rou.1", "RUS": "rus.1", "IRL": "irl.1", "FIN": "fin.1"}
LIGUES_DONNEES.update(LIGUES_NOUVELLES)
A_CONFIRMER = set(LIGUES_NOUVELLES.values())
SLUGS_VUS: dict = {}


def slug_ok(slug: str, get) -> bool:
    """983 : un code ESPN à confirmer répond-il ? (une lecture sans date, retenue pour le passage). Les codes déjà
    éprouvés ne sont pas testés."""
    if slug not in A_CONFIRMER:
        return True
    if slug not in SLUGS_VUS:
        j = get(NU.format(slug=slug))
        SLUGS_VUS[slug] = isinstance(j, dict) and ("events" in j or "leagues" in j)
        if not SLUGS_VUS[slug]:
            print(f"::warning::ESPN : code {slug} refusé (HTTP {DERNIER['code']}) — championnat écarté pour ce passage", flush=True)
    return SLUGS_VUS[slug]
# ------------------------------------------------------------------ 987 : reconnaissance des équipes
# (a) Codes de rechange : un championnat dont le premier code est refusé essaie les suivants (slug_de) ; la sonde les
#     liste TOUS avec leur code HTTP. La Pologne (pol.1 refusé, HTTP 400, sonde du 14/12/2026) n'a peut-être aucun
#     tableau ESPN : la sonde lit aussi la liste des compétitions d'ESPN (LISTE_LIGUES) et affiche les codes des pays
#     cherchés, ce qui tranche.
ALTERNATIVES = {"POL": ["pol.1", "pol.ekstraklasa", "pol.2", "poland.1"], "SWZ": ["sui.1", "swi.1", "che.1"],
                "ROU": ["rou.1", "rom.1"], "IRL": ["irl.1", "ire.1"], "FIN": ["fin.1", "fin.veikkausliiga"],
                "RUS": ["rus.1"]}
# (b) Championnats lus sur ESPN SEULEMENT (résultats seuls, depuis 2011, tableau au mois) : pays souvent croisés en
#     coupe et absents de football-data. Les noms sont ceux d'ESPN : aucune table de noms n'est nécessaire (la même
#     source écrit les coupes). Données seulement : aucune page, aucun pronostic. Codes à confirmer par la sonde.
LIGUES_ESPN = {"CRO": "cro.1", "SRB": "srb.1", "CZE": "cze.1", "UKR": "ukr.1", "ISR": "isr.1", "CYP": "cyp.1",
               "HUN": "hun.1", "BUL": "bul.1", "SVK": "svk.1", "SVN": "svn.1", "AZE": "aze.1", "KAZ": "kaz.1",
               "BLR": "blr.1", "BIH": "bih.1"}
NOMS_LIGUES_ESPN = {"CRO": "HNL croate", "SRB": "SuperLiga serbe", "CZE": "Première ligue tchèque",
                    "UKR": "Premier League ukrainienne", "ISR": "Premier League israélienne",
                    "CYP": "Première division chypriote", "HUN": "NB I hongroise", "BUL": "Première ligue bulgare",
                    "SVK": "Super Liga slovaque", "SVN": "PrvaLiga slovène", "AZE": "Premier League azerbaïdjanaise",
                    "KAZ": "Premier League kazakhe", "BLR": "Premier League biélorusse", "BIH": "Premier League bosnienne"}
ALTERNATIVES.update({"CZE": ["cze.1", "tch.1"], "SVN": ["svn.1", "slo.1"], "SRB": ["srb.1", "ser.1"],
                     "BUL": ["bul.1", "bgr.1"], "UKR": ["ukr.1"], "CRO": ["cro.1", "hrv.1"]})
ETE = {"NOR", "SWE", "IRL", "FIN", "KAZ", "BLR"}       # championnats joués sur l'année civile (mars → novembre)
A_CONFIRMER |= set(LIGUES_ESPN.values()) | {x for v in ALTERNATIVES.values() for x in v}
SLUG_RETENU: dict = {}
LISTE_LIGUES = "https://sports.core.api.espn.com/v2/sports/soccer/leagues?limit=1000"
RESUME = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={id}"
F_ETAT_ESPN = os.path.join(CO.BRUT, "championnats_espn.json")
F_DETAILS = os.path.join(CO.BRUT, "coupes_details.json.gz")
PAQUETS_LIGUES_ESPN = 150                            # tranches de 30 jours par passage, tous championnats ESPN confondus
PAQUETS_DETAILS = 60                                 # tranches de 30 jours relues par passage pour les détails des coupes
BUDGET_RESUMES = 40                                  # « summary?event= » lus par passage (matchs récents sans mi-temps)
STATS_ESPN = {"possessionPct": "possession", "totalShots": "tirs", "shotsOnTarget": "cadres", "wonCorners": "corners",
              "foulsCommitted": "fautes", "yellowCards": "jaunes", "redCards": "rouges", "offsides": "hors_jeu",
              "saves": "arrets"}


def slug_de(div: str, get):
    """987 : le code ESPN d'un championnat — le premier de ses codes possibles qui répond (retenu pour le passage),
    ou None si tous sont refusés."""
    if div not in SLUG_RETENU:
        principal = {**LIGUES, **LIGUES_DONNEES, **LIGUES_ESPN}.get(div)
        essais = [principal] + [x for x in ALTERNATIVES.get(div, []) if x != principal]
        SLUG_RETENU[div] = next((x for x in essais if x and slug_ok(x, get)), None)
    return SLUG_RETENU[div]


# ------------------------------------------------------------------ 993 : les tours préliminaires des Coupes d'Europe
# La liste des compétitions d'ESPN (sonde du 14/12/2026) contient uefa.champions_qual, uefa.europa_qual et
# uefa.europa.conf_qual. Leurs RÉSULTATS SEULS sont lus depuis 2011 (foot/brut/coupes_qualifs.json.gz, même format que
# coupes.json.gz) : ils donnent plus de matchs à la FORME DE COUPE des petits clubs (foot/coupes_v4_foot.py — pour le
# CANDIDAT du fantôme seulement, le modèle publié ne les lit pas). Aucune page, aucun pronostic sur ces matchs.
QUALIFS = {"CLQ": "uefa.champions_qual", "ELQ": "uefa.europa_qual", "ECLQ": "uefa.europa.conf_qual"}
PREMIERES_QUALIFS = {"ECLQ": 2021}                   # la Conference League commence en 2021-22
F_QUALIFS = os.path.join(CO.BRUT, "coupes_qualifs.json.gz")
BUDGET_QUALIFS = 300                                 # lectures ESPN par passage (au mois : tout l'historique en un passage)
JOURS_SONDE_QUALIFS = 10                             # une fenêtre vide au mois : ± 10 jours relus au jour autour de son milieu
A_CONFIRMER |= set(QUALIFS.values())
F_COUPES = os.path.join(CO.BRUT, "coupes.json.gz")
DEBUT_COUPES = dt.date(2011, 7, 1)
JOURS_COUPES_AVENIR = 60                             # 987 : la page annonce la prochaine journée de coupe
PAQUETS_COUPES = 40                                  # tranches de 30 jours lues par passage (l'historique se remplit en quelques jours)
BUDGET_REQUETES = 450                                # 972 : au plus ~450 lectures ESPN par passage et par historique
BUDGET_TOUT = 8000                                   # 976 : « --tout » (étude des coupes) : tout l'historique en un passage
TOUT = {"oui": False}
UA = {"User-Agent": "Mozilla/5.0 (GameSetAlgo foot ; lecture seule)", "Accept": "application/json"}
F_NOMS = os.path.join(CO.BRUT, "noms_espn.json")
F_RAPIDES = os.path.join(CO.BRUT, "rapides.json")
F_CAL = os.path.join(CO.BRUT, "calendrier_espn.json")
JOURS_RAPIDES, JOURS_CAL = 10, 21


def http(url: str, essais: int = 3) -> dict | None:
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                DERNIER["code"] = r.status
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            DERNIER["code"] = e.code
            if e.code in (400, 404):
                return None
        except Exception as e:  # noqa: BLE001
            DERNIER["code"] = type(e).__name__
        time.sleep(2 * (i + 1))
    return None


def _d(x):
    return x if isinstance(x, dict) else {}


def _l(x):
    return x if isinstance(x, list) else []


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def lire(j: dict | None) -> list[dict]:
    """Tableau ESPN → [{id, debut (UTC), etat pre/in/post, detail, dom, ext, sd, se}] ; lecture défensive."""
    out = []
    for ev in _l(_d(j).get("events")):
        ev = _d(ev)
        comp = _d((_l(ev.get("competitions")) or [{}])[0])
        st = _d(_d(comp.get("status") or ev.get("status")).get("type"))
        cpt = {_d(c).get("homeAway"): _d(c) for c in _l(comp.get("competitors"))}
        h, a = cpt.get("home"), cpt.get("away")
        if not h or not a or not ev.get("id"):
            continue
        nom = lambda c: str(_d(c.get("team")).get("displayName") or _d(c.get("team")).get("name") or "").strip()
        debut = str(comp.get("date") or ev.get("date") or "")
        try:
            t = dt.datetime.fromisoformat(debut.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
        except ValueError:
            continue
        out.append({"id": str(ev["id"]), "debut": t.strftime("%Y-%m-%dT%H:%MZ"), "etat": str(st.get("state") or ""),
                    "detail": str(st.get("shortDetail") or st.get("detail") or ""), "fini": bool(st.get("completed")),
                    "annule": any(x in str(st.get("name") or "").upper() for x in ("POSTPONED", "CANCEL", "SUSPENDED")),
                    "dom": nom(h), "ext": nom(a), "sd": _int(h.get("score")), "se": _int(a.get("score"))})
        det = detail_evenement(comp, h, a, st)             # 987 : mi-temps, statistiques, prolongation (si ESPN les donne)
        if det:
            out[-1]["det"] = det
    return out


def _minute(d: dict):
    """« 45'+2' » → 45 ; None si l'horloge est illisible."""
    txt = str(_d(d.get("clock")).get("displayValue") or "")
    n = ""
    for c in txt.strip():
        if c.isdigit():
            n += c
        else:
            break
    return int(n) if n else None


def _stats(liste) -> dict:
    out = {}
    for x in _l(liste):
        x = _d(x)
        cle = STATS_ESPN.get(str(x.get("name") or ""))
        if not cle:
            continue
        try:
            v = float(str(x.get("displayValue") if x.get("displayValue") is not None else x.get("value")).replace("%", ""))
        except (TypeError, ValueError):
            continue
        if v == v and abs(v) < 1e4:
            out[cle] = round(v, 1) if cle == "possession" else int(round(v))
    return out


def _mi_temps(buts: list, id_dom, id_ext, sd, se):
    """La mi-temps tirée de la liste des buts [(équipe, minute)] — seulement si elle est COMPLÈTE : autant de buts par
    équipe que le score final (sinon None : on ne devine jamais)."""
    if sd is None or se is None:
        return None
    if sd == 0 and se == 0:
        return [0, 0]
    nd = [m for e, m in buts if e == id_dom]
    ne = [m for e, m in buts if e == id_ext]
    if len(nd) != sd or len(ne) != se or any(m is None for m in nd + ne):
        return None
    return [sum(1 for m in nd if m <= 45), sum(1 for m in ne if m <= 45)]


def evenements_match(details, id_dom: str, id_ext: str) -> list:
    """987 : la chronologie d'un match d'après le tableau `details` d'ESPN (ou `keyEvents` du résumé) →
    [[minute, « 45'+2' », type, côté, joueur, passeur]] ; type = "but", "pen" (penalty marqué), "csc" (contre son
    camp), "jaune", "rouge" ; côté = "dom" / "ext" (l'équipe à qui ESPN attribue l'événement) ou "". Lecture
    tolérante : tout ce qui n'est ni un but ni un carton est ignoré, les tirs au but aussi."""
    out = []
    for x in _l(details):
        x = _d(x)
        if x.get("shootout"):
            continue
        typ = (str(_d(x.get("type")).get("text") or "") + " " + str(_d(x.get("type")).get("type") or "")).lower()
        but = bool(x.get("scoringPlay")) or (("goal" in typ or "penalty - scored" in typ) and "disallow" not in typ
                                             and "no goal" not in typ and "kick" not in typ)
        if but:
            t = "csc" if (x.get("ownGoal") or "own" in typ) else ("pen" if (x.get("penaltyKick") or "penalty" in typ) else "but")
        elif x.get("redCard") or "red card" in typ or "red-card" in typ:
            t = "rouge"
        elif x.get("yellowCard") or "yellow card" in typ or "yellow-card" in typ:
            t = "jaune"
        else:
            continue
        tid = str(_d(x.get("team")).get("id") or "")
        qui = [str(_d(a).get("displayName") or _d(a).get("fullName") or _d(a).get("shortName") or "").strip()
               for a in _l(x.get("athletesInvolved"))]
        qui = [n for n in qui if n] or [str(_d(_d(a).get("athlete")).get("displayName") or "").strip()
                                        for a in _l(x.get("participants")) if _d(_d(a).get("athlete")).get("displayName")]
        out.append([_minute(x), str(_d(x.get("clock")).get("displayValue") or "")[:8], t,
                    "dom" if tid == id_dom else ("ext" if tid == id_ext else ""), qui[0] if qui else "",
                    qui[1] if len(qui) > 1 and t == "but" else ""])
    out.sort(key=lambda e: (e[0] is None, e[0] or 0))
    return out


def detail_evenement(comp: dict, h: dict, a: dict, st: dict) -> dict:
    """987 : ce que le tableau ESPN dit de plus sur un match — {"mt": [dom, ext], "st": {stat: [dom, ext]},
    "fin": "ap" | "tab", "tab": [dom, ext], "qual": "dom" | "ext"} ; chaque clé seulement si elle est sûre.
    988 : + "s90": [dom, ext], le score à 90 minutes d'un match allé en prolongation (foot/reglementaire_foot.py)."""
    out: dict = {}
    sd, se = _int(h.get("score")), _int(a.get("score"))
    id_d, id_e = str(_d(h.get("team")).get("id") or h.get("id") or "d"), str(_d(a.get("team")).get("id") or a.get("id") or "e")
    lin = [[_int(_d(x).get("value") if _d(x).get("value") is not None else _d(x).get("displayValue"))
            for x in _l(c.get("linescores"))] for c in (h, a)]
    if all(len(x) >= 2 and None not in x for x in lin) and sd is not None and sum(lin[0]) == sd and sum(lin[1]) == se \
            and bool(st.get("completed")):
        out["mt"] = [lin[0][0], lin[1][0]]
    else:
        buts = [(str(_d(_d(x).get("team")).get("id") or ""), _minute(_d(x))) for x in _l(comp.get("details"))
                if _d(x).get("scoringPlay") and not _d(x).get("shootout")]
        if _l(comp.get("details")) or (sd == 0 and se == 0 and bool(st.get("completed"))):
            mt = _mi_temps(buts, id_d, id_e, sd, se)
            if mt is not None and bool(st.get("completed")):
                out["mt"] = mt
    sh, sa = _stats(h.get("statistics")), _stats(a.get("statistics"))
    stats = {k: [sh[k], sa[k]] for k in sh if k in sa}
    if stats:
        out["st"] = stats
    nom_etat = str(st.get("name") or "").upper()
    if "PEN" in nom_etat or "SHOOTOUT" in nom_etat:
        out["fin"] = "tab"
    elif "AET" in nom_etat or "EXTRA" in nom_etat:
        out["fin"] = "ap"
    td, te = _int(h.get("shootoutScore")), _int(a.get("shootoutScore"))
    if td is not None and te is not None and td != te:
        out["tab"], out["fin"] = [td, te], "tab"
    if out.get("fin") in RG.PROLONGATION and sd is not None and se is not None and bool(st.get("completed")):
        # 988 : le score à 90 minutes d'un match allé en prolongation (règle : foot/reglementaire_foot.py) — le score
        # par période, sinon la liste complète des buts, sinon rien (jamais deviné ; 0-0 reste 0-0)
        s90 = RG.depuis_periodes(lin, [sd, se])
        if s90 is None:
            buts90 = [("dom" if t == id_d else ("ext" if t == id_e else ""), _minute(_d(x)))
                      for x in _l(comp.get("details")) if _d(x).get("scoringPlay") and not _d(x).get("shootout")
                      for t in [str(_d(_d(x).get("team")).get("id") or "")]]
            s90 = RG.depuis_buts(buts90, [sd, se])
        if s90 is not None:
            out["s90"] = s90
    for c, cote in ((h, "dom"), (a, "ext")):
        if c.get("advance") is True:
            out["qual"] = cote
    ev = evenements_match(comp.get("details"), id_d, id_e)
    if ev:
        out["ev"] = ev
    return out


def lire_resume(j: dict | None) -> dict:
    """987 : le résumé d'un match (« summary?event=ID ») → les mêmes clés que detail_evenement ; {} si rien de sûr."""
    j = _d(j)
    comp = _d((_l(_d(j.get("header")).get("competitions")) or [{}])[0])
    cpt = {_d(c).get("homeAway"): _d(c) for c in _l(comp.get("competitors"))}
    h, a = cpt.get("home"), cpt.get("away")
    if not h or not a:
        return {}
    st = _d(_d(comp.get("status")).get("type"))
    ids = {str(h.get("id") or _d(h.get("team")).get("id") or ""): h, str(a.get("id") or _d(a.get("team")).get("id") or ""): a}
    for t in _l(_d(j.get("boxscore")).get("teams")):
        t = _d(t)
        c = cpt.get(t.get("homeAway")) or ids.get(str(_d(t.get("team")).get("id") or ""))
        if c is not None and not c.get("statistics"):
            c["statistics"] = t.get("statistics")
    if not comp.get("details"):
        comp["details"] = [x for x in _l(j.get("keyEvents")) if _d(x).get("scoringPlay")] if not _l(j.get("keyEvents")) else \
            [x for x in _l(j.get("keyEvents"))
             if _d(x).get("scoringPlay") or any(m in str(_d(_d(x).get("type")).get("text") or "").lower() for m in ("card", "goal"))]
    return detail_evenement(comp, h, a, st)


LONDRES = zoneinfo.ZoneInfo("Europe/London")


def jour_londres(debut: str) -> str:
    t = dt.datetime.fromisoformat(debut.replace("Z", "+00:00"))
    return t.astimezone(LONDRES).date().isoformat()


def reinitialiser() -> None:
    FORMAT["plage"], FORMAT["mois"] = None, None
    MEMO_MOIS.clear()
    SLUGS_VUS.clear()
    SLUG_RETENU.clear()


def _compter(get):
    def g(url):
        REQUETES["n"] += 1
        return get(url)
    return g


def _jours(slug, d, f, get, jours):
    """991 : lecture jour par jour de [d, f] — seulement les jours connus (football-data) s'ils sont donnés."""
    out, x = [], d
    while x <= f:
        if jours is None or x.isoformat() in jours:
            out += lire(get(JOUR.format(slug=slug, d=f"{x:%Y%m%d}")))
        x += dt.timedelta(days=1)
    return out


def evenements(slug: str, d1: dt.date, d2: dt.date, get=http, pas: int = 30, jours=None) -> list[dict]:
    """jours (991) : les dates de match connues ailleurs (football-data, « AAAA-MM-JJ ») — servent à lire jour par jour
    un code dont le tableau au mois est vide, et à le repérer."""
    out, d = [], d1
    get = _compter(get)
    jours = set(jours) if jours is not None else None
    while d <= d2:
        f = min(d2, d + dt.timedelta(days=pas - 1))
        if slug in MODE_JOUR:                                # 991 : ce code ne se lit qu'au jour
            out += _jours(slug, d, f, get, jours)
            d = f + dt.timedelta(days=1)
            continue
        j = None
        if FORMAT["plage"] is not False:
            j = get(BASE.format(slug=slug, d1=f"{d:%Y%m%d}", d2=f"{f:%Y%m%d}"))
            FORMAT["plage"] = j is not None
        if j is not None:
            out += lire(j)
        else:
            mois_ok = False
            if FORMAT["mois"] is not False:                 # 972 : le mois entier en une requête
                m, lus = dt.date(d.year, d.month, 1), []
                mois_ok = True
                while m <= f:
                    u = MOIS.format(slug=slug, m=f"{m:%Y%m}")
                    jm = MEMO_MOIS[u] if u in MEMO_MOIS else get(u)
                    if jm is not None and len(MEMO_MOIS) < 400:
                        MEMO_MOIS[u] = jm
                    if jm is None or not isinstance(jm, dict) or "events" not in jm:
                        mois_ok = False
                        break
                    if len(jm.get("events") or []) >= PLAFOND_MOIS:  # 974 : réponse plafonnée (l'année en rend 100) → ce mois jour par jour
                        fin = min(f, dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1) - dt.timedelta(days=1))
                        x = max(d, m)
                        while x <= fin:
                            lus += lire(get(JOUR.format(slug=slug, d=f"{x:%Y%m%d}")))
                            x += dt.timedelta(days=1)
                    else:
                        lus += lire(jm)
                    m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
                if FORMAT["mois"] is None or mois_ok:       # 987 : un échec isolé après un succès ne bascule plus tout le passage
                    FORMAT["mois"] = mois_ok
                if mois_ok:
                    a, b = d.isoformat(), f.isoformat()
                    dans = [e for e in lus if a <= e["debut"][:10] <= b or a <= jour_londres(e["debut"]) <= b]
                    connus = [x for x in (jours or ()) if a <= x <= b]
                    if not dans and len(connus) >= 3:            # 991 : mois vide alors que football-data a des matchs
                        retenir_mode_jour(slug)
                        print(f"::notice::ESPN : {slug} se lit jour par jour (tableau au mois vide)", flush=True)
                        dans = _jours(slug, d, f, get, jours)
                    out += dans
            if not mois_ok:                                  # 965 : jour par jour
                x = d
                while x <= f:
                    out += lire(get(JOUR.format(slug=slug, d=f"{x:%Y%m%d}")))
                    x += dt.timedelta(days=1)
        d = f + dt.timedelta(days=1)
    vus, uniq = set(), []
    for e in out:
        if e["id"] not in vus:
            vus.add(e["id"])
            uniq.append(e)
    return uniq


def apprendre_noms(ev: list[dict], lignes_fd: list) -> dict:
    """Couples de noms ESPN → football-data, appris sur les matchs joués présents des deux côtés."""
    votes = votes_noms(ev, lignes_fd)
    table = {}
    for n, c in votes.items():
        (fd, k), = c.most_common(1)
        if k >= 2 and k == sum(c.values()):
            table[n] = fd
    # un nom football-data ne doit venir que d'un seul nom ESPN
    inverse = collections.Counter(table.values())
    return {n: fd for n, fd in table.items() if inverse[fd] == 1}


def votes_noms(ev: list[dict], lignes_fd: list) -> dict:
    """{nom ESPN: Counter(nom football-data)} : un vote par match présent des deux côtés (même jour ±1, même score)."""
    index = collections.defaultdict(list)
    for r in lignes_fd:
        index[(r[0], r[4], r[5])].append(r)
    votes = collections.defaultdict(collections.Counter)
    for e in ev:
        if not e["fini"] or e["sd"] is None or e["se"] is None:
            continue
        j = dt.date.fromisoformat(jour_londres(e["debut"]))
        cands = []
        for dj in (0, -1, 1):
            cands += index.get(((j + dt.timedelta(days=dj)).isoformat(), e["sd"], e["se"]), [])
        if len(cands) == 1:
            votes[e["dom"]][cands[0][2]] += 1
            votes[e["ext"]][cands[0][3]] += 1
    return votes


def table_historique(votes: dict) -> dict:
    """967 : table tirée des votes accumulés sur l'historique — au moins 3 votes, 90 % pour le même nom, et un nom
    football-data qui ne vient que d'un seul nom ESPN."""
    t = {}
    for n, c in votes.items():
        if not c:
            continue
        fd, k = max(c.items(), key=lambda x: x[1])
        if k >= 3 and k >= 0.9 * sum(c.values()):
            t[n] = fd
    inverse = collections.Counter(t.values())
    return {n: fd for n, fd in t.items() if inverse[fd] == 1}


F_NOMS_HIST = os.path.join(CO.BRUT, "noms_historique.json")
NOMS_PAQUETS = 120                                   # tranches de 30 jours par passage (tous championnats confondus)


def noms_historique(get, auj: dt.date) -> int:
    """967 (Coupes d'Europe) : les noms des équipes des saisons passées — Man United, Ath Madrid… ne se devinent pas.
    Les tableaux ESPN de chaque championnat depuis juillet 2011 sont lus par tranches (NOMS_PAQUETS par passage, état
    dans foot/brut/noms_historique.json), les votes s'accumulent, puis la table des noms est complétée (la table de la
    saison en cours garde la priorité)."""
    etat = json.load(open(F_NOMS_HIST, encoding="utf-8")) if os.path.exists(F_NOMS_HIST) else {"jusqua": {}, "votes": {}}
    budget = 10 ** 6 if TOUT["oui"] else NOMS_PAQUETS
    reinitialiser()
    depart = REQUETES["n"]
    deja_relies = charger_noms()
    ordre = sorted({**LIGUES, **LIGUES_DONNEES}, key=lambda d: bool(deja_relies.get(d)))   # 987 : les championnats sans nom d'abord
    vus_h = etat.setdefault("vus", {})
    for div in ordre:
        lignes = [r for s in CO.charger(div)["saisons"].values() for r in s]
        slug = slug_de(div, get) if lignes else None      # 983 : code refusé → rien n'est lu ; 987 : codes de rechange
        if not lignes or not slug:
            continue
        d = dt.date.fromisoformat(etat["jusqua"].get(div) or "2011-07-01")
        vd = {n: collections.Counter(c) for n, c in etat["votes"].get(div, {}).items()}
        vus_d = set(vus_h.get(div, []))
        while d < auj - dt.timedelta(days=1) and budget > 0 and REQUETES["n"] - depart < (BUDGET_TOUT if TOUT["oui"] else BUDGET_REQUETES):
            f = min(d + dt.timedelta(days=29), auj - dt.timedelta(days=1))
            proches = [r for r in lignes if (d - dt.timedelta(days=1)).isoformat() <= r[0] <= (f + dt.timedelta(days=1)).isoformat()]
            if proches:
                ev = evenements(slug, d, f, get, jours={r[0] for r in proches})   # 991 : jours connus
                vus_d.update(n for e in ev for n in (e["dom"], e["ext"]) if n)
                for n, c in votes_noms(ev, proches).items():
                    vd.setdefault(n, collections.Counter()).update(c)
            d = f + dt.timedelta(days=1)
            budget -= 1
        etat["jusqua"][div] = d.isoformat()
        etat["votes"][div] = {n: dict(c) for n, c in vd.items()}
        vus_h[div] = sorted(vus_d)
    ecrire(F_NOMS_HIST, etat)
    noms = charger_noms()
    for div, v in etat["votes"].items():
        t = table_historique({n: collections.Counter(c) for n, c in v.items()})
        actuel = noms.get(div, {})
        deja = set(actuel.values())
        noms[div] = {**{n: fd for n, fd in t.items() if fd not in deja}, **actuel}
    for div, vus in vus_h.items():                        # 987 : les noms sans vote, reliés par le nom dans LEUR championnat
        fd = {x for s in CO.charger(div)["saisons"].values() for r in s for x in (r[2], r[3])}
        noms[div] = {**relier_par_nom(vus, fd, noms.get(div, {})), **noms.get(div, {})}
    ecrire(F_NOMS, noms)
    fini = sum(1 for div in {**LIGUES, **LIGUES_DONNEES} if etat["jusqua"].get(div, "") >= (auj - dt.timedelta(days=1)).isoformat())
    print(f"noms historiques : {fini}/{len(LIGUES) + len(LIGUES_DONNEES)} championnats lus jusqu'à hier ; "
          f"{sum(len(v) for v in noms.values())} noms dans la table")
    return 0


def fenetre_noms(div: str, auj: dt.date, debut: dt.date) -> tuple[dt.date, list]:
    """987 : la fenêtre de « --noms ». Un championnat d'hiver : depuis le 1er juillet (la saison en cours). Un championnat
    d'été (ETE : Norvège, Suède, Irlande, Finlande… hors saison de décembre à mars) : les 12 derniers mois, pour que la
    saison qui vient de finir relie ses noms. Les lignes football-data sont prises par DATE (et non par étiquette de
    saison : un championnat d'été est rangé à cheval sur deux saisons « juillet → juin »)."""
    d0 = auj - dt.timedelta(days=365) if div in ETE else debut
    a = (d0 - dt.timedelta(days=1)).isoformat()
    return d0, [r for s in CO.charger(div)["saisons"].values() for r in s if r[0] >= a]


MOTS_VIDES = {"fc", "afc", "sc", "cf", "ac", "as", "ss", "ssc", "us", "rc", "cd", "ud", "sv", "fk", "sk", "kv", "krc", "rsc",
              "bsc", "if", "bk", "ff", "ik", "il", "nk", "hnk", "gnk", "cs", "csm", "fcs", "afk", "tsv", "vfb", "de", "the", "club"}


def _norm(nom: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(nom or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower().replace(".", "")
    mots = "".join(c if c.isalnum() else " " for c in t).split()
    utiles = [m for m in mots if m not in MOTS_VIDES and not m.isdigit()]
    return " ".join(utiles or mots)


def relier_par_nom(noms_espn, equipes_fd, table: dict | None = None, ratio_min: float = 0.85, avance: float = 0.1) -> dict:
    """987 : relier les noms ESPN d'UN championnat aux équipes football-data du MÊME championnat par le nom seul, quand
    aucun match commun n'a pu voter (dates décalées, score corrigé, saison non lue). Prudent : un nom est relié si une
    seule équipe lui ressemble nettement (nom normalisé identique, ou tous les mots de l'un dans l'autre, ou difflib
    ratio ≥ 0,85 avec 0,1 d'avance), ET si cette équipe n'est réclamée par aucun autre nom. Les noms déjà dans `table`
    (et leurs équipes) ne sont jamais touchés."""
    import difflib
    table = table or {}
    prises = set(table.values())
    libres = [e for e in sorted(set(equipes_fd)) if e and e not in prises]
    choix: dict = {}
    for n in sorted(set(noms_espn)):
        if not n or n in table:
            continue
        a, ma = _norm(n), set(_norm(n).split())
        notes = []
        for e in libres:
            b, mb = _norm(e), set(_norm(e).split())
            if not a or not b:
                continue
            r = 1.0 if a == b else (0.95 if (ma <= mb or mb <= ma) else difflib.SequenceMatcher(None, a, b).ratio())
            notes.append((r, e))
        notes.sort(key=lambda x: (-x[0], x[1]))
        if notes and notes[0][0] >= ratio_min and (len(notes) == 1 or notes[0][0] - notes[1][0] >= (0.04 if notes[0][0] == 1.0 else avance)):
            choix[n] = notes[0][1]
    compte = collections.Counter(choix.values())
    return {n: e for n, e in choix.items() if compte[e] == 1}


def championnats_espn(get, auj: dt.date) -> int:
    """987 : les RÉSULTATS des championnats lus sur ESPN seulement (LIGUES_ESPN), depuis juillet 2011, tableau au mois,
    par tranches de 30 jours (PAQUETS_LIGUES_ESPN par passage, état dans foot/brut/championnats_espn.json ; « --tout » :
    tout l'historique). Fichier par championnat au format des autres (foot/brut/<CODE>.json.gz : date de Londres, noms
    ESPN, score ; aucune statistique, aucune cote). Les 30 derniers jours sont relus à chaque passage."""
    try:
        etat = json.load(open(F_ETAT_ESPN, encoding="utf-8")) if os.path.exists(F_ETAT_ESPN) else {}
    except ValueError:
        etat = {}
    etat.setdefault("jusqua", {})
    etat.setdefault("codes", {})
    budget = 10 ** 6 if TOUT["oui"] else PAQUETS_LIGUES_ESPN
    plafond = BUDGET_TOUT if TOUT["oui"] else BUDGET_REQUETES
    reinitialiser()
    depart = REQUETES["n"]
    ordre = sorted(LIGUES_ESPN, key=lambda d: etat["jusqua"].get(d) or "")     # les moins avancés d'abord
    for div in ordre:
        slug = slug_de(div, get)
        etat["codes"][div] = slug
        if not slug:
            continue
        d = dt.date.fromisoformat(etat["jusqua"].get(div) or DEBUT_COUPES.isoformat())
        tranches = []
        while d < auj - dt.timedelta(days=30) and budget > 0 and REQUETES["n"] - depart + 2 * len(tranches) < plafond:
            f = d + dt.timedelta(days=29)
            tranches.append((d, f))
            d = f + dt.timedelta(days=1)
            budget -= 1
        tranches.append((max(d, auj - dt.timedelta(days=30)), auj))
        doc = CO.charger(div)
        connus = {(r[0], r[2], r[3]): r for sn in doc["saisons"].values() for r in sn}
        n0 = len(connus)
        for d1, d2 in tranches:
            for e in evenements(slug, d1, d2, get):
                if e["fini"] and not e["annule"] and e["sd"] is not None and e["se"] is not None and e["dom"] and e["ext"]:
                    jour = jour_londres(e["debut"])
                    connus[(jour, e["dom"], e["ext"])] = [jour, "", e["dom"], e["ext"], e["sd"], e["se"]] + [None] * 12
        if len(connus) != n0 or not doc["saisons"]:
            saisons: dict = {}
            for r in connus.values():
                saisons.setdefault(CO._saison_juillet(r[0]), []).append(r)
            if saisons:
                doc["saisons"] = saisons
                doc["source"] = "espn"
                doc["maj"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
                CO.ecrire(doc)
        etat["jusqua"][div] = min(d, auj - dt.timedelta(days=30)).isoformat()
        print(f"{div} {slug} : {len(connus)} matchs connus (historique lu jusqu'au {etat['jusqua'][div]})", flush=True)
    ecrire(F_ETAT_ESPN, etat)
    faits = sum(1 for d in LIGUES_ESPN if (etat["jusqua"].get(d) or "") >= (auj - dt.timedelta(days=31)).isoformat())
    print(f"championnats ESPN : {faits}/{len(LIGUES_ESPN)} lus jusqu'à ce mois ; codes refusés : "
          f"{', '.join(d for d in LIGUES_ESPN if not etat['codes'].get(d)) or 'aucun'}")
    return 0


def charger_details() -> dict:
    import gzip
    if not os.path.exists(F_DETAILS):
        return {"jusqua": {}, "matchs": {}, "resumes": {}}
    try:
        with gzip.open(F_DETAILS, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError, EOFError):
        return {"jusqua": {}, "matchs": {}, "resumes": {}}
    for k in ("jusqua", "matchs", "resumes"):
        doc.setdefault(k, {})
    return doc


def details_coupes(get, auj: dt.date) -> int:
    """987 : mi-temps et statistiques des matchs de coupe (foot/brut/coupes_details.json.gz : {matchs: {coupe: {id:
    {"mt", "st", "fin", "tab", "qual"}}}}).
      1. le tableau ESPN au mois est relu depuis juillet 2011 par tranches (PAQUETS_DETAILS par passage ; « --tout » :
         tout) : quand il porte la liste des buts ou le score par période, la mi-temps en est tirée — seulement si elle
         est complète (autant de buts que le score final) ; les 30 derniers jours sont relus à chaque passage ;
      2. pour les matchs terminés des 30 derniers jours encore sans mi-temps : le résumé du match (« summary?event= »),
         au plus BUDGET_RESUMES par passage, une seule tentative par match."""
    import gzip
    doc = charger_details()
    if doc.get("v", 0) < 988:                         # 988 : relire l'historique une fois, pour le score à 90 minutes (« s90 »)
        doc["jusqua"], doc["v"] = {}, 988
    budget = 10 ** 6 if TOUT["oui"] else PAQUETS_DETAILS
    plafond = BUDGET_TOUT if TOUT["oui"] else BUDGET_REQUETES
    reinitialiser()
    depart = REQUETES["n"]
    recents = []
    for code, slug in COUPES.items():
        if code == "CDF":
            continue
        mm = doc["matchs"].setdefault(code, {})
        d = dt.date.fromisoformat(doc["jusqua"].get(code) or DEBUT_COUPES.isoformat())
        tranches = []
        while d < auj - dt.timedelta(days=30) and budget > 0 and REQUETES["n"] - depart + 2 * len(tranches) < plafond:
            f = d + dt.timedelta(days=29)
            tranches.append((d, f))
            d = f + dt.timedelta(days=1)
            budget -= 1
        tranches.append((max(d, auj - dt.timedelta(days=30)), auj))
        for d1, d2 in tranches:
            for e in evenements(slug, d1, d2, get):
                if e.get("det") and e["fini"]:
                    mm[e["id"]] = {**mm.get(e["id"], {}), **{k: v for k, v in e["det"].items() if k != "ev"}}
                if e["fini"] and not e["annule"] and e["debut"][:10] >= (auj - dt.timedelta(days=30)).isoformat():
                    recents.append((code, slug, e["id"]))
        doc["jusqua"][code] = min(d, auj - dt.timedelta(days=30)).isoformat()
        print(f"{code} : {sum(1 for v in mm.values() if 'mt' in v)} mi-temps, {sum(1 for v in mm.values() if 'st' in v)} "
              f"matchs avec statistiques (tableaux relus jusqu'au {doc['jusqua'][code]})", flush=True)
    lus = 0
    g = _compter(get)
    for code, slug, ident in recents:
        v = doc["matchs"][code].get(ident, {})
        if ("mt" in v and "st" in v) or ident in doc["resumes"] or lus >= (10 ** 6 if TOUT["oui"] else BUDGET_RESUMES):
            continue
        doc["resumes"][ident] = auj.isoformat()
        lus += 1
        r = {k: x for k, x in lire_resume(g(RESUME.format(slug=slug, id=ident))).items() if k != "ev"}
        if r:
            doc["matchs"][code][ident] = {**r, **v}
    print(f"résumés lus : {lus}")
    tmp = F_DETAILS + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, F_DETAILS)
    return 0


F_JOUEURS = os.path.join(CO.BRUT, "joueurs.json.gz")
PAQUETS_JOUEURS = 40                                 # tranches de 30 jours par passage (saison en cours seulement)
BUDGET_RESUMES_JOUEURS = 60                          # résumés de match lus par passage (passes décisives)


def charger_joueurs() -> dict:
    import gzip
    vide = {"saison": None, "jusqua": {}, "resumes": {}, "matchs": {}}
    if not os.path.exists(F_JOUEURS):
        return vide
    try:
        with gzip.open(F_JOUEURS, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError, EOFError):
        return vide
    return {**vide, **doc}


def joueurs(get, auj: dt.date) -> int:
    """987 (Lucas : « buteurs, passeurs, cartons, tout ce qu'on peut trouver ») : la chronologie de chaque match
    terminé de la SAISON EN COURS, pour les 7 championnats publiés et les 3 coupes (foot/brut/joueurs.json.gz :
    {saison, matchs: {compétition: {id: {"d", "dom", "ext", "s", "ev", "st", "mt"}}}}, noms d'ESPN).
      1. le tableau ESPN au mois depuis le 1er juillet, par tranches (PAQUETS_JOUEURS par passage), puis les 10
         derniers jours à chaque passage : buts (joueur, minute, penalty, contre son camp) et cartons ;
      2. le résumé du match (« summary?event= ») pour les passes décisives et les statistiques d'équipe : au plus
         BUDGET_RESUMES_JOUEURS par passage, les matchs les plus récents d'abord, une seule tentative par match.
    Des faits descriptifs : rien ici n'entre dans une étude ni dans un % de l'algo."""
    import gzip
    doc = charger_joueurs()
    cur = CO.saison_en_cours(auj)
    if doc.get("saison") != cur:
        doc = {"saison": cur, "jusqua": {}, "resumes": {}, "matchs": {}}
    debut = dt.date(2000 + int(cur[:2]), 7, 1)
    budget = 10 ** 6 if TOUT["oui"] else PAQUETS_JOUEURS
    reinitialiser()
    depart = REQUETES["n"]
    comps = {**LIGUES, **{c: s for c, s in COUPES.items() if c != "CDF"}}
    for code in sorted(comps, key=lambda c: doc["jusqua"].get(c) or ""):
        slug = comps[code]
        mm = doc["matchs"].setdefault(code, {})
        d = max(debut, dt.date.fromisoformat(doc["jusqua"].get(code) or debut.isoformat()))
        tranches = []
        while d < auj - dt.timedelta(days=10) and budget > 0 and REQUETES["n"] - depart + 2 * len(tranches) < BUDGET_REQUETES:
            f = min(d + dt.timedelta(days=29), auj - dt.timedelta(days=11))
            tranches.append((d, f))
            d = f + dt.timedelta(days=1)
            budget -= 1
        tranches.append((max(d, auj - dt.timedelta(days=10)), auj))
        for d1, d2 in tranches:
            for e in evenements(slug, d1, d2, get):
                if not e["fini"] or e["annule"] or e["sd"] is None or e["se"] is None:
                    continue
                det = e.get("det") or {}
                ancien = mm.get(e["id"], {})
                v = {"d": jour_londres(e["debut"]), "dom": e["dom"], "ext": e["ext"], "s": [e["sd"], e["se"]]}
                for k in ("ev", "st", "mt"):
                    if ancien.get(k) and (k != "ev" or ancien.get("resume")):
                        v[k] = ancien[k]                      # ce que le résumé a donné (passes décisives) n'est pas écrasé
                    elif det.get(k):
                        v[k] = det[k]
                if ancien.get("resume"):
                    v["resume"] = True
                mm[e["id"]] = v
        doc["jusqua"][code] = min(d, auj - dt.timedelta(days=10)).isoformat()
    g, lus = _compter(get), 0
    file = sorted(((v["d"], code, ident) for code, mm in doc["matchs"].items() for ident, v in mm.items()
                   if ident not in doc["resumes"]), reverse=True)
    for _jour, code, ident in file:
        if lus >= (10 ** 6 if TOUT["oui"] else BUDGET_RESUMES_JOUEURS):
            break
        doc["resumes"][ident] = auj.isoformat()
        lus += 1
        r = lire_resume(g(RESUME.format(slug=comps[code], id=ident)))
        v = doc["matchs"][code][ident]
        if r.get("ev") and len(r["ev"]) >= len(v.get("ev") or []):
            v["ev"], v["resume"] = r["ev"], True
        for k in ("st", "mt"):
            if r.get(k) and not v.get(k):
                v[k] = r[k]
    tmp = F_JOUEURS + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, F_JOUEURS)
    n = sum(len(mm) for mm in doc["matchs"].values())
    print(f"joueurs : {n} matchs de la saison, {sum(1 for mm in doc['matchs'].values() for v in mm.values() if v.get('ev'))} avec "
          f"chronologie, {sum(1 for mm in doc['matchs'].values() for v in mm.values() if v.get('resume'))} avec résumé ({lus} résumés lus)")
    return 0


# ------------------------------------------------------------------ 988 : joueurs des saisons passées
F_JOUEURS_HIST = os.path.join(CO.BRUT, "joueurs_historique.json.gz")
PAQUETS_JOUEURS_HIST = 40                            # tranches de 30 jours par passage, toutes compétitions confondues
BUDGET_RESUMES_HIST = 30                             # résumés de match lus par passage (passes décisives des saisons passées)
SAISONS_RESUMES = 3                                  # les résumés ne sont lus que pour les 3 dernières saisons terminées
PREMIERE_SAISON_JOUEURS = 2011                       # 2011-12, comme les coupes
PREMIERES = {"ECL": 2021}                            # la Conference League commence en 2021-22
SEP = "\t"                                           # clé d'un joueur : « nom<TAB>équipe ESPN »


def charger_joueurs_historique() -> dict:
    import gzip
    vide = {"v": 988, "jusqua": {}, "saisons": {}, "attente": {}}
    if not os.path.exists(F_JOUEURS_HIST):
        return vide
    try:
        with gzip.open(F_JOUEURS_HIST, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError, EOFError):
        return vide
    return {**vide, **doc} if isinstance(doc, dict) else vide


def compter_match(t: dict, e: dict) -> bool:
    """988 : ajoute un match terminé (événement de `lire`) aux totaux d'une saison t = {"m", "n", "pm", "buts":
    {clé: [buts, dont penalties]}, "passes": {clé: n}, "jaunes": {…}, "rouges": {…}} ; même règle que
    classements_foot.joueurs (un but contre son camp n'est crédité à personne). Renvoie True si le match a des buts
    « ordinaires » sans aucune passe décisive connue (le résumé du match peut alors les donner)."""
    t["m"] = t.get("m", 0) + 1
    ev = [x for x in (_d(e.get("det")).get("ev") or []) if isinstance(x, (list, tuple)) and len(x) >= 6]
    if not ev:
        return False
    t["n"] = t.get("n", 0) + 1
    passes = buts = 0
    for x in ev:
        if not x[4] or x[3] not in ("dom", "ext"):
            continue
        eq = e["dom"] if x[3] == "dom" else e["ext"]
        cle = f"{x[4]}{SEP}{eq}"
        if x[2] in ("but", "pen"):
            v = t.setdefault("buts", {}).setdefault(cle, [0, 0])
            v[0] += 1
            if x[2] == "pen":
                v[1] += 1
            else:
                buts += 1
            if x[5]:
                passes += 1
                c2 = f"{x[5]}{SEP}{eq}"
                t.setdefault("passes", {})[c2] = t.setdefault("passes", {}).get(c2, 0) + 1
        elif x[2] in ("jaune", "rouge"):
            d = t.setdefault("jaunes" if x[2] == "jaune" else "rouges", {})
            d[cle] = d.get(cle, 0) + 1
    if passes:
        t["pm"] = t.get("pm", 0) + 1
    return bool(buts) and not passes


def saisons_passees(auj: dt.date) -> list[str]:
    """Les saisons terminées, de la plus récente à 2011-12 : « 2526 », « 2425 »…"""
    a = (auj.year if auj.month >= 7 else auj.year - 1) - 1
    return [f"{x % 100:02d}{(x + 1) % 100:02d}" for x in range(a, PREMIERE_SAISON_JOUEURS - 1, -1)]


def joueurs_historique(get, auj: dt.date) -> int:
    """988 (Lucas : « le plus complet possible ») : buteurs, passeurs et cartons des SAISONS PASSÉES, pour les 7
    championnats publiés et les 3 coupes, saison par saison (foot/brut/joueurs_historique.json.gz : {jusqua:
    {compétition: {saison: date}}, saisons: {compétition: {saison: totaux de compter_match}}, attente: {compétition:
    {saison: [[id, domicile, extérieur]]}}}). Seuls des TOTAUX par joueur sont gardés (pas la chronologie de chaque
    match : le fichier reste petit).
      1. le tableau ESPN au mois, par tranches de 30 jours (PAQUETS_JOUEURS_HIST par passage, budget de requêtes
         commun), la saison la plus récente d'abord pour toutes les compétitions, puis la précédente… jusqu'à
         2011-12. Un match est compté une seule fois : dans la tranche de son jour de Londres. Une saison n'est
         publiée que lue en entier (jusqu'au 30 juin) ;
      2. les passes décisives : quand le tableau ne les donne pas, le résumé du match (« summary?event= »), au plus
         BUDGET_RESUMES_HIST par passage, pour les SAISONS_RESUMES dernières saisons seulement, une tentative par
         match. La page dit pour combien de matchs les passes sont connues.
    Des faits descriptifs : rien ici n'entre dans une étude ni dans un % de l'algo."""
    import gzip
    doc = charger_joueurs_historique()
    budget = 10 ** 6 if TOUT["oui"] else PAQUETS_JOUEURS_HIST
    plafond = BUDGET_TOUT if TOUT["oui"] else BUDGET_REQUETES
    reinitialiser()
    depart = REQUETES["n"]
    comps = {**LIGUES, **{c: s for c, s in COUPES.items() if c != "CDF"}}
    saisons = saisons_passees(auj)
    for rang, sn in enumerate(saisons):
        a = 2000 + int(sn[:2])
        debut, fin = dt.date(a, 7, 1), dt.date(a + 1, 6, 30)
        for code, slug in comps.items():
            d = dt.date.fromisoformat((doc["jusqua"].setdefault(code, {}).get(sn)) or debut.isoformat())
            if code in PREMIERES and a < PREMIERES[code]:   # une coupe qui n'existait pas encore : rien à lire
                doc["jusqua"][code][sn] = (fin + dt.timedelta(days=1)).isoformat()
                continue
            if d > fin:
                continue
            t = doc["saisons"].setdefault(code, {}).setdefault(sn, {"m": 0, "n": 0, "pm": 0})
            while d <= fin and budget > 0 and REQUETES["n"] - depart < plafond:
                f = min(d + dt.timedelta(days=29), fin)
                for e in evenements(slug, d, f, get):
                    if not e["fini"] or e["annule"] or e["sd"] is None or e["se"] is None or not e["dom"] or not e["ext"]:
                        continue
                    if not (d.isoformat() <= jour_londres(e["debut"]) <= f.isoformat()):
                        continue                              # compté dans la tranche de son jour de Londres, une seule fois
                    if compter_match(t, e) and rang < SAISONS_RESUMES:
                        doc["attente"].setdefault(code, {}).setdefault(sn, []).append([e["id"], e["dom"], e["ext"]])
                d = f + dt.timedelta(days=1)
                budget -= 1
            doc["jusqua"][code][sn] = d.isoformat()
        if budget <= 0 or REQUETES["n"] - depart >= plafond:
            break
    g, lus = _compter(get), 0
    for sn in saisons[:SAISONS_RESUMES]:                    # 2. les passes décisives, les saisons récentes d'abord
        for code, slug in comps.items():
            file = (doc["attente"].get(code) or {}).get(sn) or []
            t = (doc["saisons"].get(code) or {}).get(sn)
            while file and t is not None and lus < (10 ** 6 if TOUT["oui"] else BUDGET_RESUMES_HIST):
                ident, dom, ext = file.pop()
                lus += 1
                r = lire_resume(g(RESUME.format(slug=slug, id=ident)))
                trouve = 0
                for x in r.get("ev") or []:
                    if x[2] == "but" and x[5] and x[3] in ("dom", "ext"):
                        cle = f"{x[5]}{SEP}{dom if x[3] == 'dom' else ext}"
                        t.setdefault("passes", {})[cle] = t.setdefault("passes", {}).get(cle, 0) + 1
                        trouve += 1
                if trouve:
                    t["pm"] = t.get("pm", 0) + 1
            if not file and sn in (doc["attente"].get(code) or {}):
                del doc["attente"][code][sn]
    for code in list(doc["attente"]):                       # une saison sortie de la fenêtre des résumés n'attend plus
        doc["attente"][code] = {sn: v for sn, v in doc["attente"][code].items() if sn in saisons[:SAISONS_RESUMES] and v}
    tmp = F_JOUEURS_HIST + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, F_JOUEURS_HIST)
    finies = sum(1 for code in comps for sn in saisons if (doc["jusqua"].get(code, {}).get(sn) or "") > f"{2001 + int(sn[:2])}-06-30")
    print(f"joueurs des saisons passées : {finies}/{len(comps) * len(saisons)} saisons lues en entier · "
          f"{sum(t.get('n', 0) for c in doc['saisons'].values() for t in c.values())} matchs avec chronologie · {lus} résumés lus · "
          f"{sum(len(v) for c in doc['attente'].values() for v in c.values())} résumés en attente")
    return 0


def sonde_988(get, auj: dt.date) -> None:
    """988 : ce qu'il faut vérifier sur le serveur (lecture seule).
      a. le score à 90 minutes : pour chaque coupe, les matchs des 16 derniers mois qu'ESPN marque « prolongation » ou
         « tirs au but », avec le nom de l'état, le score par période brut (`linescores`), le nombre de buts listés et
         le score à 90 minutes qu'on en tire (ou « inconnu ») ;
      b. les joueurs des saisons passées : pour la Ligue 1, un mois de 2012, 2016, 2020 et 2024 — matchs, matchs avec
         chronologie, buts avec buteur, passes décisives, cartons (le tableau ancien porte-t-il les `details` ?) ;
      c. le nombre de matchs d'un mois chargé de Championship (le plafond de 100 par réponse oblige-t-il au jour par
         jour ?) ;
      d. les championnats d'été et « new leagues » : dernier match connu de football-data pour chacun (le classement
         de l'onglet Classements en dépend)."""
    print("--- 988 a. score à 90 minutes des matchs allés en prolongation", flush=True)
    for code in ("CL", "EL", "ECL"):
        slug = COUPES[code]
        ev = [e for e in evenements(slug, auj - dt.timedelta(days=480), auj, get) if e["fini"] and _d(e.get("det")).get("fin")]
        connus = sum(1 for e in ev if "s90" in e["det"])
        print(f"prolongation {code:3} : {len(ev)} matchs marqués prolongation ou tirs au but sur 16 mois · score à 90 minutes connu : {connus}", flush=True)
        for e in ev[-4:]:
            brut = get(JOUR.format(slug=slug, d=e["debut"][:10].replace("-", "")))
            for x in _l(_d(brut).get("events")):
                if str(_d(x).get("id")) != e["id"]:
                    continue
                comp = _d((_l(_d(x).get("competitions")) or [{}])[0])
                st = _d(_d(comp.get("status") or _d(x).get("status")).get("type"))
                lin = [[_d(y).get("value") if _d(y).get("value") is not None else _d(y).get("displayValue") for y in _l(_d(c).get("linescores"))]
                       for c in _l(comp.get("competitors"))]
                buts = [str(_d(_d(y).get("clock")).get("displayValue") or "") for y in _l(comp.get("details")) if _d(y).get("scoringPlay")]
                print(f"     {e['debut'][:10]} {e['dom']} {e['sd']}-{e['se']} {e['ext']} · état {st.get('name')} · linescores {lin} · "
                      f"buts listés {buts} · fin {e['det'].get('fin')} · à 90 min : {e['det'].get('s90', 'inconnu')} · tab {e['det'].get('tab')}", flush=True)
    print("--- 988 b. joueurs des saisons passées (Ligue 1, octobre)", flush=True)
    for annee in (2012, 2016, 2020, 2024):
        t: dict = {}
        ev = [e for e in evenements(LIGUES["F1"], dt.date(annee, 10, 1), dt.date(annee, 10, 31), get) if e["fini"] and e["sd"] is not None]
        sans_passe = sum(1 for e in ev if compter_match(t, e))
        print(f"joueurs F1 {annee}-10 : {len(ev)} matchs · avec chronologie {t.get('n', 0)} · buteurs {sum(v[0] for v in t.get('buts', {}).values())} buts "
              f"pour {sum((e['sd'] or 0) + (e['se'] or 0) for e in ev)} marqués · passes {sum(t.get('passes', {}).values())} · jaunes "
              f"{sum(t.get('jaunes', {}).values())} · rouges {sum(t.get('rouges', {}).values())} · matchs à buts sans passe connue {sans_passe}", flush=True)
    print("--- 988 c. plafond d'un mois chargé", flush=True)
    j = get(MOIS.format(slug=LIGUES["E1"], m=f"{auj.year - 1}12"))
    print(f"plafond E1 {auj.year - 1}-12 : HTTP {DERNIER['code']} · {len(_l(_d(j).get('events')))} matchs dans la réponse (100 = plafond → jour par jour)", flush=True)
    print("--- 988 d. championnats ajoutés : dernier match connu", flush=True)
    for div in list(CO.DIVS_NOUVEAUX) + list(LIGUES_ESPN):
        dates = [r[0] for sn in CO.charger(div)["saisons"].values() for r in sn]
        print(f"classement {div:4} {'été' if div in ETE else 'hiver':5} : {len(dates)} matchs connus · dernier {max(dates) if dates else '-'}", flush=True)


def _brut_details(j: dict | None, ident: str) -> str:
    """Pour la sonde : les champs bruts des deux premiers événements `details` d'un match du tableau."""
    for ev in _l(_d(j).get("events")):
        if str(_d(ev).get("id")) == str(ident):
            comp = _d((_l(_d(ev).get("competitions")) or [{}])[0])
            return json.dumps([{k: (v if not isinstance(v, (dict, list)) else (sorted(v) if isinstance(v, dict) else
                                    [sorted(_d(a)) for a in v][:1])) for k, v in _d(x).items()}
                               for x in _l(comp.get("details"))[:2]], ensure_ascii=False)[:500]
    return "[]"


def sonde_987(get, auj: dt.date) -> None:
    """987 : la sonde de la reconnaissance des équipes et des détails (lecture seule).
      a. tous les codes possibles (ALTERNATIVES, LIGUES_ESPN) avec leur code HTTP ;
      b. la liste des compétitions d'ESPN : les codes des pays cherchés ;
      c. pour chaque championnat « new leagues » : ce qu'ESPN et football-data ont en commun sur les 120 derniers
         jours de résultats football-data (matchs reliés par date et score, noms reliables par le nom) ;
      d. ce que le tableau et le résumé d'un match de coupe donnent (mi-temps, statistiques)."""
    print("--- 987 a. codes possibles (HTTP)", flush=True)
    for div in list(ALTERNATIVES) + [d for d in LIGUES_ESPN if d not in ALTERNATIVES]:
        principal = {**LIGUES_DONNEES, **LIGUES_ESPN}.get(div)
        for slug in [principal] + [x for x in ALTERNATIVES.get(div, []) if x != principal]:
            j = get(NU.format(slug=slug))
            ok = isinstance(j, dict) and ("events" in j or "leagues" in j)
            nom = str(_d((_l(_d(j).get("leagues")) or [{}])[0]).get("name") or "")
            print(f"code {div:4} {slug:20} HTTP {DERNIER['code']} · {'répond' if ok else 'REFUSÉ'} · {len(lire(j))} matchs · {nom}", flush=True)
    print("--- 987 b. compétitions d'ESPN (codes des pays cherchés)", flush=True)
    j = get(LISTE_LIGUES)
    refs = [str(_d(x).get("$ref") or "") for x in _l(_d(j).get("items"))]
    codes = sorted({r.split("/leagues/", 1)[1].split("?")[0].strip("/") for r in refs if "/leagues/" in r})
    prefixes = ("pol", "sui", "swi", "che", "rou", "rom", "irl", "ire", "fin", "rus", "cro", "hrv", "srb", "ser", "cze", "tch",
                "ukr", "isr", "cyp", "hun", "bul", "bgr", "svk", "svn", "slo", "aze", "kaz", "blr", "bih", "uefa")
    if codes:
        print(f"liste : HTTP {DERNIER['code']} · {len(codes)} compétitions · " + ", ".join(c for c in codes if c.startswith(prefixes)), flush=True)
    else:
        print(f"liste : HTTP {DERNIER['code']} · indisponible", flush=True)
    print("--- 987 c. noms : ESPN contre football-data", flush=True)
    noms = charger_noms()
    for div in LIGUES_NOUVELLES:
        lignes = [r for s in CO.charger(div)["saisons"].values() for r in s]
        slug = slug_de(div, get)
        if not lignes or not slug:
            print(f"noms {div:4} : {'aucune donnée football-data' if not lignes else 'aucun code ESPN ne répond'}", flush=True)
            continue
        fin = min(dt.date.fromisoformat(max(r[0] for r in lignes)), auj)
        d0 = fin - dt.timedelta(days=120)
        proches = [r for r in lignes if d0.isoformat() <= r[0] <= fin.isoformat()]
        ev = [e for e in evenements(slug, d0, fin, get) if e["fini"] and e["sd"] is not None]
        votes = votes_noms(ev, proches)
        scores_fd = collections.Counter((r[4], r[5]) for r in proches)
        meme = sum(1 for e in ev if scores_fd.get((e["sd"], e["se"])))
        vus = {n for e in ev for n in (e["dom"], e["ext"])}
        eq = {x for r in proches for x in (r[2], r[3])}
        par_nom = relier_par_nom(vus, eq, {})
        saisons = sorted(CO.charger(div)["saisons"])
        print(f"noms {div:4} {slug:8} {d0} → {fin} : football-data {len(proches)} matchs ({len(eq)} équipes, saisons "
              f"{saisons[0] if saisons else '-'}…{saisons[-1] if saisons else '-'}) · ESPN {len(ev)} matchs finis ({len(vus)} noms) · "
              f"reliés par date et score : {sum(sum(c.values()) for c in votes.values()) // 2} · même score sans la date : {meme} · "
              f"reliables par le nom : {len(par_nom)} · déjà dans la table : {len(noms.get(div, {}))}", flush=True)
        print(f"     ESPN : {sorted(vus)[:4]} {[e['debut'] for e in ev[:2]]} · football-data : {sorted(eq)[:4]} {[r[0] for r in proches[:2]]}", flush=True)
    print("--- 991. lecture jour par jour (codes dont le tableau au mois est vide)", flush=True)
    for div in ("SWZ", "ROU", "IRL", "FIN"):
        slug = {**LIGUES_DONNEES}.get(div)
        lignes = sorted(r[0] for s_ in CO.charger(div)["saisons"].values() for r in s_)
        if not slug or not lignes:
            print(f"jour {div} : pas de résultats football-data", flush=True)
            continue
        dj = dt.date.fromisoformat(lignes[-1])
        jm = get(MOIS.format(slug=slug, m=f"{dj:%Y%m}"))
        jj = get(JOUR.format(slug=slug, d=f"{dj:%Y%m%d}"))
        n_fd = sum(1 for x in lignes if x == lignes[-1])
        print(f"jour {div} {slug} {dj} : football-data {n_fd} matchs · ESPN au mois {len(lire(jm))} · ESPN ce jour {len(lire(jj))}"
              f" · {'mode jour retenu' if slug in MODE_JOUR else 'au mois'}", flush=True)
    print("--- 987 d. détails d'un match de coupe (mi-temps, statistiques)", flush=True)
    for code in ("CL", "EL", "ECL"):
        ev = [e for e in evenements(COUPES[code], auj - dt.timedelta(days=45), auj, get) if e["fini"]]
        avec_mt, avec_st = sum(1 for e in ev if "mt" in e.get("det", {})), sum(1 for e in ev if "st" in e.get("det", {}))
        ligne = f"détails {code:3} tableau : {len(ev)} matchs finis · mi-temps {avec_mt} · statistiques {avec_st}"
        if ev:
            r = lire_resume(get(RESUME.format(slug=COUPES[code], id=ev[-1]["id"])))
            ligne += f" · résumé du match {ev[-1]['id']} : HTTP {DERNIER['code']} · {json.dumps(r, ensure_ascii=False)[:160]}"
        print(ligne, flush=True)
    print("--- 987 e. joueurs : buteurs, passeurs, cartons (un match récent par compétition)", flush=True)
    for code, slug in (("F1", LIGUES["F1"]), ("E0", LIGUES["E0"]), ("CL", COUPES["CL"])):
        ev = [e for e in evenements(slug, auj - dt.timedelta(days=21), auj, get) if e["fini"]]
        if not ev:
            print(f"joueurs {code:3} : aucun match fini sur 21 jours", flush=True)
            continue
        e = max(ev, key=lambda x: (x["sd"] or 0) + (x["se"] or 0))
        jr = get(RESUME.format(slug=slug, id=e["id"]))
        r = lire_resume(jr)
        cles = sorted(_d(jr))[:14]
        k0 = [{k: (v if not isinstance(v, (dict, list)) else "…") for k, v in _d(x).items()} for x in _l(_d(jr).get("keyEvents"))[:1]]
        print(f"joueurs {code:3} match {e['id']} {e['sd']}-{e['se']} · tableau : {len(e.get('det', {}).get('ev', []))} événements "
              f"{json.dumps(e.get('det', {}).get('ev', [])[:3], ensure_ascii=False)} · résumé HTTP {DERNIER['code']} : "
              f"{len(r.get('ev', []))} événements, {sum(1 for x in r.get('ev', []) if x[5])} passes "
              f"{json.dumps(r.get('ev', [])[:3], ensure_ascii=False)} · statistiques {sorted(r.get('st', {}))}", flush=True)
        print(f"     clés du résumé : {cles} · premier keyEvent : {json.dumps(k0, ensure_ascii=False)[:300]}", flush=True)
        brut = get(JOUR.format(slug=slug, d=e["debut"][:10].replace("-", "")))
        print(f"     details bruts du tableau : {_brut_details(brut, e['id'])}", flush=True)
    anciens = [e for e in evenements(COUPES["CL"], dt.date(2012, 10, 1), dt.date(2012, 10, 31), get) if e["fini"]]
    print(f"détails CL octobre 2012 : {len(anciens)} matchs · mi-temps {sum(1 for e in anciens if 'mt' in e.get('det', {}))} · "
          f"statistiques {sum(1 for e in anciens if 'st' in e.get('det', {}))}", flush=True)


def charger_noms() -> dict:
    return json.load(open(F_NOMS, encoding="utf-8")) if os.path.exists(F_NOMS) else {}


def traduire(e: dict, div: str, noms: dict) -> dict | None:
    t = noms.get(div, {})
    dom, ext = t.get(e["dom"]), t.get(e["ext"])
    if not dom or not ext:
        return None
    return {**e, "div": div, "dom_fd": dom, "ext_fd": ext, "date_fd": jour_londres(e["debut"])}


def ecrire(chemin: str, doc) -> None:
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=0, sort_keys=True)
    os.replace(tmp, chemin)


def charger_coupes() -> dict:
    import gzip
    if not os.path.exists(F_COUPES):
        return {"maj": None, "jusqua": {}, "matchs": {}}
    with gzip.open(F_COUPES, "rt", encoding="utf-8") as f:
        return json.load(f)


def coupes(get, auj: dt.date, maj: str) -> int:
    """964 : l'historique des Coupes d'Europe (Ligue des champions, Ligue Europa, Conference League) depuis 2011-12,
    rempli par tranches de 30 jours (PAQUETS_COUPES par passage), puis les 30 derniers jours et les 21 prochains à
    chaque passage. Fichier : foot/brut/coupes.json.gz {jusqua: {coupe: date}, matchs: {coupe: {id: [début UTC,
    domicile ESPN, extérieur ESPN, buts dom, buts ext, état]}}}. Les noms restent ceux d'ESPN (table des noms à part).
    988 : le score ESPN inclut la prolongation ; un match allé en prolongation porte deux valeurs de plus, [..., "ap" ou
    "tab", score à 90 minutes ou None] (règle : foot/reglementaire_foot.py). Les 30 derniers jours étant relus à chaque
    passage, les matchs suivis en direct les reçoivent en même temps que leur score."""
    import gzip
    doc = charger_coupes()
    if doc.get("v", 0) < 976:                         # 976 : l'historique lu avant ce paquet était vide (plage refusée) → tout relire
        doc["jusqua"], doc["v"] = {}, 976
    budget = 10 ** 6 if TOUT["oui"] else PAQUETS_COUPES
    reinitialiser()
    depart = REQUETES["n"]
    for code, slug in COUPES.items():
        if code == "CDF":
            continue
        mm = doc["matchs"].setdefault(code, {})
        d = dt.date.fromisoformat(doc["jusqua"].get(code) or DEBUT_COUPES.isoformat())
        fins = []
        while d < auj - dt.timedelta(days=30) and budget > 0 and REQUETES["n"] - depart < (BUDGET_TOUT if TOUT["oui"] else BUDGET_REQUETES):
            f = d + dt.timedelta(days=29)
            fins.append((d, f))
            d = f + dt.timedelta(days=1)
            budget -= 1
        fins.append((max(d, auj - dt.timedelta(days=30)), auj + dt.timedelta(days=JOURS_COUPES_AVENIR)))   # 987 : 60 jours (prochaine journée)
        for d1, d2 in fins:
            for e in evenements(slug, d1, d2, get):           # 976 : la plage seule était refusée (HTTP 400) → rien n'était lu
                mm[e["id"]] = [e["debut"], e["dom"], e["ext"], e["sd"], e["se"], "annule" if e["annule"] else e["etat"]]
                det = e.get("det") or {}
                if e["fini"] and det.get("fin") in RG.PROLONGATION:    # 988 : prolongation → [.., fin, score à 90 min ou None]
                    mm[e["id"]] += [det["fin"], det.get("s90")]
        doc["jusqua"][code] = min(d, auj - dt.timedelta(days=30)).isoformat()
        print(f"{code} : {len(mm)} matchs connus (historique lu jusqu'au {doc['jusqua'][code]})", flush=True)
    doc["maj"] = maj
    tmp = F_COUPES + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, F_COUPES)
    return 0


def charger_qualifs() -> dict:
    import gzip
    vide = {"maj": None, "jusqua": {}, "vides": {}, "matchs": {}}
    if not os.path.exists(F_QUALIFS):
        return vide
    try:
        with gzip.open(F_QUALIFS, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError, EOFError):
        return vide
    if not isinstance(doc, dict):
        return vide
    for k in ("jusqua", "vides", "matchs"):
        if not isinstance(doc.get(k), dict):
            doc[k] = {}
    return doc


def fenetre_qualifs(annee: int) -> tuple[dt.date, dt.date]:
    """Les jours où se jouent les tours préliminaires de l'été `annee` : du 20 juin au 31 août (2020, année décalée :
    du 1er août au 5 octobre)."""
    if annee == 2020:
        return dt.date(2020, 8, 1), dt.date(2020, 10, 5)
    return dt.date(annee, 6, 20), dt.date(annee, 8, 31)


def _poser_coupe(mm: dict, e: dict) -> None:
    """Un match au format de coupes.json.gz (988 : la fin et le score à 90 minutes d'un match allé en prolongation)."""
    mm[e["id"]] = [e["debut"], e["dom"], e["ext"], e["sd"], e["se"], "annule" if e["annule"] else e["etat"]]
    det = e.get("det") or {}
    if e["fini"] and det.get("fin") in RG.PROLONGATION:
        mm[e["id"]] += [det["fin"], det.get("s90")]


def qualifs(get, auj: dt.date, maj: str) -> int:
    """993 : les tours préliminaires des Coupes d'Europe depuis l'été 2011 — RÉSULTATS SEULS (équipes, date, score ;
    aucune cote). Fichier : foot/brut/coupes_qualifs.json.gz {jusqua: {code: prochaine année à lire}, vides: {code:
    [années sans match chez ESPN]}, matchs: {code: {id: [début UTC, domicile, extérieur, buts dom, buts ext, état(,
    fin, score à 90 minutes)]}}}.
      - un été par (code, année) : fenetre_qualifs, lu AU MOIS (une requête par mois) ;
      - MOIS VIDE : si la fenêtre d'une année passée ne rend aucun match, ± JOURS_SONDE_QUALIFS jours autour de son
        milieu sont relus JOUR PAR JOUR ; s'il y a des matchs, le code passe en MODE_JOUR (retenu dans
        foot/brut/espn_formats.json) et l'été est relu au jour ; sinon l'année est notée « vide » et n'est plus relue ;
      - budget : BUDGET_QUALIFS lectures par passage (« --tout » : BUDGET_TOUT) ; l'historique reprend au passage
        suivant là où il s'est arrêté ;
      - l'été en cours : seulement les 30 derniers et les 30 prochains jours (au jour : 10 derniers, 3 prochains),
        jusqu'à 30 jours après la fin de la fenêtre, où l'été est relu en entier une dernière fois ;
      - un code refusé par ESPN est écarté pour le passage (une lecture)."""
    import gzip
    doc = charger_qualifs()
    plafond = BUDGET_TOUT if TOUT["oui"] else BUDGET_QUALIFS
    reinitialiser()
    depart = REQUETES["n"]
    compte = _compter(get)
    for code, slug in QUALIFS.items():
        mm = doc["matchs"].setdefault(code, {})
        vides = doc["vides"].setdefault(code, [])
        debut = max(DEBUT_COUPES.year, PREMIERES_QUALIFS.get(code, 0))
        annee = max(int(doc["jusqua"].get(code) or debut), debut)
        if annee > auj.year or (annee == auj.year and auj < fenetre_qualifs(annee)[0] - dt.timedelta(days=30)):
            print(f"{code} : {len(mm)} matchs de qualification connus (à jour)", flush=True)
            continue
        if not slug_ok(slug, compte):
            print(f"{code} : code {slug} refusé — {len(mm)} matchs de qualification connus", flush=True)
            continue
        while annee <= auj.year and REQUETES["n"] - depart < plafond:
            d1, d2 = fenetre_qualifs(annee)
            if auj < d1 - dt.timedelta(days=30):
                break
            fini = auj > d2 + dt.timedelta(days=30)
            if not fini:                                        # l'été en cours : une fenêtre courte, à chaque passage
                au_jour = slug in MODE_JOUR
                d1 = max(d1, auj - dt.timedelta(days=10 if au_jour else 30))
                d2 = min(d2, auj + dt.timedelta(days=3 if au_jour else 30))
            ev = evenements(slug, d1, d2, get) if d1 <= d2 else []
            if fini and not ev and slug not in MODE_JOUR:       # mois vide : quelques jours relus au jour
                milieu = d1 + (d2 - d1) / 2
                essai = _jours(slug, milieu - dt.timedelta(days=JOURS_SONDE_QUALIFS),
                               milieu + dt.timedelta(days=JOURS_SONDE_QUALIFS), compte, None)
                if essai:
                    retenir_mode_jour(slug)
                    print(f"::notice::ESPN : {slug} se lit jour par jour (tableau au mois vide)", flush=True)
                    ev = evenements(slug, d1, d2, get)
            for e in ev:
                _poser_coupe(mm, e)
            if not fini:
                break
            if not ev and annee not in vides:
                vides.append(annee)
            annee += 1
        doc["jusqua"][code] = annee
        print(f"{code} : {len(mm)} matchs de qualification connus (étés lus jusqu'à {annee - 1}"
              + (f" ; sans match : {', '.join(str(a) for a in sorted(vides))}" if vides else "") + ")", flush=True)
    doc["maj"], doc["v"] = maj, 993
    os.makedirs(os.path.dirname(F_QUALIFS), exist_ok=True)
    tmp = F_QUALIFS + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, F_QUALIFS)
    return 0


def sonde_993(get, auj: dt.date) -> None:
    """993 : la sonde des tours préliminaires (lecture seule). Pour chaque code : répond-il ? combien de matchs le
    tableau AU MOIS rend-il en juillet du dernier été terminé, en juillet 2012 et en juillet 2016, et combien un JOUR
    de fin juillet ? (mois vide et jour plein → le code se lira jour par jour) ; ce que le fichier connaît déjà."""
    print("--- 993. tours préliminaires des Coupes d'Europe", flush=True)
    doc = charger_qualifs()
    dernier = auj.year if auj > fenetre_qualifs(auj.year)[1] else auj.year - 1
    for code, slug in QUALIFS.items():
        j = get(NU.format(slug=slug))
        ok = isinstance(j, dict) and ("events" in j or "leagues" in j)
        nom = str(_d((_l(_d(j).get("leagues")) or [{}])[0]).get("name") or "")
        ligne = f"qualifs {code:4} {slug:22} HTTP {DERNIER['code']} · {'répond' if ok else 'REFUSÉ'} · {nom}"
        if ok:
            for annee in sorted({dernier, 2016, 2012}, reverse=True):
                if annee < PREMIERES_QUALIFS.get(code, 0):
                    continue
                jm = get(MOIS.format(slug=slug, m=f"{annee}07"))
                ev = lire(jm)
                finis = [e for e in ev if e["fini"] and e["sd"] is not None]
                ligne += f" · juillet {annee} au mois : {len(ev)} matchs ({len(finis)} avec score, HTTP {DERNIER['code']})"
            jours = [len(lire(get(JOUR.format(slug=slug, d=f"{dernier}07{q:02d}")))) for q in (22, 23, 24)]
            ligne += f" · au jour, 22-24 juillet {dernier} : {jours} · {'mode jour retenu' if slug in MODE_JOUR else 'au mois'}"
        mm = (doc.get("matchs") or {}).get(code) or {}
        ligne += f" · fichier : {len(mm)} matchs, prochain été à lire {(doc.get('jusqua') or {}).get(code, '-')}"
        print(ligne, flush=True)


def main(argv: list[str], get=http) -> int:
    reinitialiser()
    TOUT["oui"] = "--tout" in argv
    auj = dt.date.today()
    maj = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    if "--sonde" in argv:
        for nom, url in (("plage", BASE.format(slug="fra.1", d1=f"{auj - dt.timedelta(days=7):%Y%m%d}", d2=f"{auj:%Y%m%d}")),
                         ("jour", JOUR.format(slug="fra.1", d=f"{auj - dt.timedelta(days=1):%Y%m%d}")),
                         ("mois", MOIS.format(slug="fra.1", m=f"{auj:%Y%m}")),
                         ("année", MOIS.format(slug="fra.1", m=f"{auj:%Y}")),
                         ("sans date", NU.format(slug="fra.1"))):
            j = get(url)
            print(f"variante {nom:9} : HTTP {DERNIER['code']} · {len(lire(j))} matchs · {url}", flush=True)
        for code, slug in {**LIGUES, **LIGUES_DONNEES, **COUPES}.items():
            if not slug_ok(slug, get):                         # 983 : les codes « new leagues » à confirmer
                print(f"{code:4} {slug:22} CODE REFUSÉ (HTTP {DERNIER['code']}) : à corriger dans LIGUES_NOUVELLES", flush=True)
                continue
            ev = evenements(slug, auj - dt.timedelta(days=7), auj + dt.timedelta(days=14), get)
            etats = collections.Counter(e["etat"] for e in ev)
            ex = ev[0] if ev else {}
            print(f"{code:4} {slug:22} {len(ev):3} matchs {dict(etats)} ex. {ex.get('dom')} – {ex.get('ext')} "
                  f"{ex.get('debut')} {ex.get('sd')}-{ex.get('se')}", flush=True)
        try:
            sonde_987(get, auj)                                # 987 : codes de rechange, noms, détails des coupes
        except Exception as e:  # noqa: BLE001 — la sonde ne doit jamais s'arrêter en erreur
            print(f"::warning::sonde 987 interrompue ({type(e).__name__} : {e})", flush=True)
        try:
            sonde_988(get, auj)                                # 988 : score à 90 minutes, joueurs des saisons passées, plafond
        except Exception as e:  # noqa: BLE001
            print(f"::warning::sonde 988 interrompue ({type(e).__name__} : {e})", flush=True)
        try:
            sonde_993(get, auj)                                # 993 : les tours préliminaires des Coupes d'Europe
        except Exception as e:  # noqa: BLE001
            print(f"::warning::sonde 993 interrompue ({type(e).__name__} : {e})", flush=True)
        return 0
    if "--noms" in argv:
        noms = charger_noms()
        cur = CO.saison_en_cours(auj)
        debut = dt.date(2000 + int(cur[:2]), 7, 1)
        for div, slug in {**LIGUES, **LIGUES_DONNEES}.items():
            if "--manquants" in argv and noms.get(div):        # 964 : seulement les championnats pas encore reliés
                continue
            if div in LIGUES_NOUVELLES and not CO.charger(div)["saisons"]:   # 983 : pas encore de résultats → rien à relier
                continue
            slug = slug_de(div, get)                           # 987 : codes de rechange
            if not slug:
                continue
            d0, lignes = fenetre_noms(div, auj, debut)         # 987 : un championnat d'été se relie sur 12 mois
            ev = evenements(slug, d0, auj, get, jours={r[0] for r in lignes})   # 991 : jours connus (football-data)
            t = apprendre_noms(ev, lignes)
            if len(t) >= len(noms.get(div, {})) or not noms.get(div):
                noms[div] = {**noms.get(div, {}), **t}
            equipes = {r[2] for r in lignes} | {r[3] for r in lignes}
            par_nom = relier_par_nom({n for e in ev for n in (e["dom"], e["ext"])}, equipes, noms.get(div, {}))
            if par_nom:                                        # 987 : les noms sans vote, reliés par le nom
                noms[div] = {**par_nom, **noms.get(div, {})}
                print(f"{div} : {len(par_nom)} noms reliés par le nom (sans vote)", flush=True)
            print(f"{div} : {len(t)} noms appris ({len(set(t.values()) & equipes)}/{len(equipes)} équipes)", flush=True)
        ecrire(F_NOMS, noms)
        return 0
    if "--coupes" in argv:
        return coupes(get, auj, maj)
    if "--qualifs" in argv:                                # 993 : tours préliminaires (résultats seuls)
        return qualifs(get, auj, maj)
    if "--championnats-espn" in argv:
        return championnats_espn(get, auj)
    if "--details-coupes" in argv:
        return details_coupes(get, auj)
    if "--joueurs-historique" in argv:                     # 988 : les saisons passées, par tranches
        return joueurs_historique(get, auj)
    if "--joueurs" in argv:
        return joueurs(get, auj)
    if "--noms-historique" in argv:
        return noms_historique(get, auj)
    noms = charger_noms()
    if not noms:
        print("::warning::table des noms absente : lancer d'abord --noms")
        return 0
    if "--rapides" in argv:
        res = {}
        for div, slug in LIGUES.items():
            for e in evenements(slug, auj - dt.timedelta(days=JOURS_RAPIDES), auj, get):
                x = traduire(e, div, noms)
                if x and x["fini"] and x["sd"] is not None and x["se"] is not None:
                    res[f"{div}:{x['date_fd']}:{x['dom_fd']}:{x['ext_fd']}"] = [x["sd"], x["se"]]
        ecrire(F_RAPIDES, {"maj": maj, "resultats": res})
        print(f"rapides : {len(res)} résultats des {JOURS_RAPIDES} derniers jours")
        return 0
    if "--calendrier" in argv:
        cal, perdus = [], 0
        for div, slug in LIGUES.items():
            for e in evenements(slug, auj, auj + dt.timedelta(days=JOURS_CAL), get):
                if e["fini"] or e["annule"] or e["etat"] not in ("pre", ""):
                    continue
                x = traduire(e, div, noms)
                if not x:
                    perdus += 1
                    continue
                h = dt.datetime.fromisoformat(x["debut"].replace("Z", "+00:00")).astimezone(LONDRES).strftime("%H:%M")
                cal.append([div, x["date_fd"], h, x["dom_fd"], x["ext_fd"]])
        cal.sort(key=lambda c: (c[1], c[2], c[0]))
        ecrire(F_CAL, {"maj": maj, "matchs": cal})
        print(f"calendrier ESPN : {len(cal)} matchs sur {JOURS_CAL} jours ({perdus} sans nom reconnu)")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
