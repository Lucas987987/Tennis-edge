#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/radar_foot.py — paquet 1102 (21/12/2026, Lucas : « Créer un radar foot sur les meilleurs choix à faire, sur
les vainqueurs des matchs mais aussi sur les différents critères où l'on est efficace. Il faut que l'on mette en avant
notre algo. »). LE RADAR FOOT, à deux niveaux, comme le radar basket (paquets 1076 et 1083) :

  A. PUBLIC — « 🎯 Radar de l'algo » (/foot/radar, encart sur /foot) : chaque jour, les matchs à venir du site où
     l'algo est le PLUS SÛR de lui, critère par critère, mais SEULEMENT dans les couples (championnat, critère) où il
     a prouvé son efficacité (foot/radar_foot_efficacite.py, règle écrite avant le code). Chaque carte montre le match,
     le critère, la probabilité de l'algo et sa PREUVE (la tranche du rejeu et du direct où tombe cette probabilité).
     Après le match : ✅ / ❌ et les compteurs du radar lui-même, à partir des cartes FIGÉES avant le coup d'envoi.
     Des probabilités et un bilan, jamais un conseil : aucun prix n'est lu pour la partie publique.
  B. PRIVÉ — « 🎯 Radar foot » de l'administrateur (/lab/radar_foot.html, clé privée, carte dans /compte/admin, message
     sur le Telegram privé) : chaque carte figée face au prix de référence 1 N 2 relevé (prive/foot/cotes/prix.json,
     football-data puis la collecte du paquet 1072 dès le 26/12/2026) : écart entre la probabilité de l'algo et la
     probabilité sans marge au moment de la carte, puis CLV (prix au moment de la carte contre dernier prix relevé
     avant le coup d'envoi). Rien de cela n'arrive sur le site public ni dans le dépôt : coffre privé seulement.

RÈGLE DU RADAR — ÉCRITE LE 21/12/2026 AVANT LE CODE
  1. Couples affichés : ceux qui passent la règle d'efficacité du jour (foot/radar_foot_efficacite.py : critère publié,
     n ≥ 30, Brier nettement meilleur que la référence naïve — intervalle bootstrap à 95 % au-dessus de 0 —,
     calibration ≤ 5 points par tranche de 30 matchs, direct mis en commun dès 30 matchs et jamais pire que la
     référence). La table est recalculée à chaque passage (rejeu 2022-26 + suivi figé) ; sans données brutes, la table
     figée du dépôt (foot/radar_foot_efficacite.json) sert, avec la liste du jour des critères publiés.
  2. Matchs examinés : les matchs du site (document complet du jour) pas encore commencés dont le jour (heure
     d'Europe centrale) est aujourd'hui ou demain, avec le % publié du critère et la référence naïve du moment (suivi).
  3. Une carte est ÉLIGIBLE si la probabilité du côté annoncé (issue la plus probable du 1N2 ; plus/moins ; oui/non)
     est d'au moins 65 %, dépasse d'au moins 10 points la fréquence de base de ce côté dans le championnat (référence
     naïve), et si sa tranche de 10 points a au moins 30 matchs dans la table (sinon pas de preuve, pas de carte).
  4. Une carte par match et par famille (résultat : vainqueur et double chance ; buts : plus/moins ; les deux équipes
     marquent) : dans la famille résultat, le VAINQUEUR s'il est éligible (Lucas : « sur les vainqueurs des matchs »),
     sinon la double chance ; ailleurs, celle qui dépasse le plus la fréquence de base. Puis, par jour et par critère, les 3 plus hautes
     probabilités (égalité : la plus grande avance, puis l'identifiant).
  5. FIGÉE la première fois qu'elle est retenue, avant le coup d'envoi (heure et probabilité notées), jamais modifiée
     ni retirée ensuite ; au plus 3 cartes figées par jour et par critère, une par match et par famille.
  6. Jugement sur le score (à 90 minutes en coupe, foot/reglementaire_foot.py) lu dans le suivi : ✅ si le côté
     annoncé est arrivé, ❌ sinon. Sans résultat 10 jours après le coup d'envoi : « non joué », hors compteurs.
  7. Compteurs du radar : cartes jugées et réussies, au total et par critère ; le % n'est donné qu'à partir de 30
     cartes jugées (avec son intervalle de Wilson à 95 %), avant : « X sur N ».
  8. Gratuit / Plus : sans compte, la première carte du jour (classement : avance sur la fréquence de base) ; compte
     gratuit, les deux premières ; Plus, toutes. Les autres apparaissent verrouillées (match, compétition, heure ; ni
     critère ni %). Le bilan, les preuves, les compteurs et les cartes déjà jugées sont publics. La page publique
     n'écrit jamais un % d'un match à venir dans son HTML : un petit script le demande au site avec les droits du
     visiteur (comme les pages de match, paquet 951).
     DÉCISION DU 21/12/2026 (paquet 1103, Lucas : « Oui pour les trois ») : les cartes DÉJÀ JUGÉES (et celles dont le
     match a commencé) restent visibles EN ENTIER pour tous, sans compte comme avec Plus (libellé, %, preuve, ✅ / ❌,
     score) ; seules les cartes à venir au-delà du décompte gratuit sont verrouillées. Le décompte gratuit compte des
     CARTES, pas des matchs ; mais à l'affichage un match n'apparaît qu'UNE fois : ses cartes visibles (résultat +
     buts…) dans un même bloc, et ses cartes verrouillées en une seule ligne (« 🔒 2 cartes réservées à Plus »).
     Le regroupement est fait à l'affichage (foot/pages_foot.py : groupes_radar et RADAR_JS) ; groupes() ci-dessous
     donne la même règle aux autres usages.
  9. Aucun mot de pari ni de prix dans ce qui est public (MOTS_INTERDITS de basket/post_offerts.py, plus « value ») :
     contrôlé avant d'écrire ; un texte refusé n'est pas publié.
  CLV PRIVÉE (même forme que le radar basket, paquet 1076)
  10. Seulement les critères de la famille résultat (vainqueur, double chance) : le seul prix relevé au foot est le
      1 N 2 de référence. Plus/moins et « les deux marquent » : pas de CLV (dit sur la page).
  11. Prix de la CARTE = le dernier point relevé avant le moment où la carte est figée ; prix de FIN = le dernier
      point relevé avant le coup d'envoi, mesuré seulement si une lecture a eu lieu après la carte (« vu »).
  12. Probabilité sans marge d'un côté = somme des inverses des prix de ses issues / somme des trois inverses ;
      CLV = p sans marge de fin − p sans marge de la carte (points de %) : favorable > 0, défavorable < 0, nulle = 0.
      Écart de la carte = p de l'algo − p sans marge de la carte.
  13. Bilan CLV séparé du bilan de réussite : n mesurés, favorables / défavorables / nulles, part des favorables parmi
      les mouvements (Wilson à 95 %), CLV moyenne (intervalle à 95 %, loi normale). RIEN n'est conclu avant 30 cas ;
      ensuite « favorable » si tout l'intervalle des favorables est au-dessus de 50 %, « défavorable » s'il est
      en dessous, « pas d'écart net » sinon. La CLV est la seule validation ; le radar public n'en dépend pas.

Journal GitHub (public) : des NOMBRES seulement (le workflow le lance en plus sous scripts/discret.py).

Usage : python foot/radar_foot.py [--local DOSSIER_COFFRE] [--docs DOSSIER (foot.json, foot_compte.json, foot_libre.json)]
                                  [--sans-telegram]
"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import re
import sys
import zoneinfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "basket"))
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
import radar_foot_efficacite as EF  # noqa: E402

PAQUET = 1102
CLE_SUIVI = "prive/foot/suivi.json"
CLE_JOURNAL = "prive/foot/radar/journal.json"          # les cartes figées (privé : prix de la carte et de fin)
CLE_BILAN = "prive/foot/radar/bilan.json"              # la table du jour, les compteurs et la CLV (privé)
CLE_PRIX = "prive/foot/cotes/prix.json"                # la garde des prix 1 N 2 (foot/prix_direct_foot.py, 1072)
CLE_PAGE = "prive/site/Tennis_Edge_Lab/radar_foot.html"
CLES_DOCS = {"plus": "site/algo/foot.json", "compte": "site/algo/foot_compte.json", "libre": "site/algo/foot_libre.json"}
FICHIERS = {"plus": "foot.json", "compte": "foot_compte.json", "libre": "foot_libre.json"}
P_MIN, AVANCE_MIN = EF.P_MIN, EF.AVANCE_MIN            # règle 3
PAR_CRITERE = 3                                        # règles 4 et 5
JOURS = 2                                              # règle 2 : aujourd'hui et demain
GRATUIT = {"libre": 1, "compte": 2}                    # règle 8
ABANDON_JOURS = 10                                     # règle 6
CONCLUSION_MIN = 30                                    # règles 7 et 13
HISTO_JOURS = 30
PARIS = zoneinfo.ZoneInfo("Europe/Paris")
NOMS = {"F1": "Ligue 1", "E0": "Premier League", "D1": "Bundesliga", "I1": "Serie A", "SP1": "Liga", "F2": "Ligue 2",
        "E1": "Championship", "CL": "Ligue des champions", "EL": "Ligue Europa", "ECL": "Conference League"}
NOMS_EN = {**NOMS, "CL": "Champions League", "EL": "Europa League"}
LIB = {"1n2": "Vainqueur", "1N": "Double chance domicile ou nul", "N2": "Double chance nul ou extérieur",
       "12": "Pas de match nul", "plus1.5": "Plus / moins de 1,5 but", "plus2.5": "Plus / moins de 2,5 buts",
       "plus3.5": "Plus / moins de 3,5 buts", "btts": "Les deux équipes marquent"}
LIB_EN = {"1n2": "Winner", "1N": "Double chance home or draw", "N2": "Double chance draw or away", "12": "No draw",
          "plus1.5": "Over / under 1.5 goals", "plus2.5": "Over / under 2.5 goals", "plus3.5": "Over / under 3.5 goals",
          "btts": "Both teams to score"}
# 9 : les mots interdits du public (ceux de basket/post_offerts.py, plus « value » au singulier comme au pluriel)
_MOTS_SECOURS = ("cote", "cotes", "pari", "parier", "pariez", "marché", "marchés", "marche", "pinnacle", "value", "mise",
                 "mises", "miser", "misez", "bookmaker", "bookmakers")


def mots_interdits() -> tuple:
    try:
        import post_offerts as PO
        mots = tuple(PO.MOTS_INTERDITS)
    except Exception:  # noqa: BLE001 — le dossier du basket peut manquer : la même liste
        mots = _MOTS_SECOURS
    # « Paris » (Paris SG, Paris FC) n'est pas « pari » : mots entiers seulement, et « paris » n'est pas ajouté.
    return tuple(dict.fromkeys(mots + ("value", "values", "closing", "clôture", "oddspapi")))


def interdit(texte: str) -> list:
    """Les mots interdits présents (mots entiers, sans tenir compte de la casse)."""
    rx = re.compile(r"(?<![\wÀ-ÿ])(" + "|".join(re.escape(m) for m in mots_interdits()) + r")(?![\wÀ-ÿ])", re.I)
    return sorted({m.group(1).lower() for m in rx.finditer(texte or "")})


# ------------------------------------------------------------------------------------------------ petits outils
def _dt(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _iso(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def jour_local(d: dt.datetime) -> str:
    return d.astimezone(PARIS).date().isoformat()


def wilson(k: int, n: int, z: float = 1.96) -> tuple:
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    c, e = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - e), min(1.0, c + e)


def fr_nb(n: int, L: str = "fr") -> str:
    return f"{n:,}".replace(",", " " if L == "fr" else ",")


def fr_pc(v: float, L: str = "fr", d: int = 0) -> str:
    s = f"{v:.{d}f}"
    return (s.replace(".", ",") + " %") if L == "fr" else (s + "%")


def libelle(crit: str, sens: str, dom: str, ext: str, L: str = "fr") -> str:
    """Ce que dit la carte, en une ligne (« Victoire de Lens », « Moins de 2,5 buts »)."""
    en = L == "en"
    if crit == "1n2" or (crit in ("1N", "N2", "12") and sens == "non"):
        r = sens if crit == "1n2" else {"1N": "2", "N2": "1", "12": "N"}[crit]
        if r == "N":
            return "Draw" if en else "Match nul"
        eq = dom if r == "1" else ext
        return f"{eq} to win" if en else f"Victoire de {eq}"
    if crit == "1N":
        return f"{dom} or draw" if en else f"{dom} ou nul"
    if crit == "N2":
        return f"Draw or {ext}" if en else f"Nul ou {ext}"
    if crit == "12":
        return "No draw" if en else "Pas de match nul"
    if crit == "btts":
        if sens == "oui":
            return "Both teams score" if en else "Les deux équipes marquent"
        return "Not both teams score" if en else "Au moins une équipe ne marque pas"
    s = crit[4:]
    if en:
        return f"{'Over' if sens == 'oui' else 'Under'} {s} goals"
    return f"{'Plus' if sens == 'oui' else 'Moins'} de {s.replace('.', ',')} but{'s' if float(s) >= 2 else ''}"


def nom_comp(div: str, L: str = "fr", doc: dict | None = None) -> str:
    if L == "en":
        return NOMS_EN.get(div, div)
    return NOMS.get(div) or (((doc or {}).get("championnats") or {}).get(div) or {}).get("nom") or div


def phrase_preuve(c: dict, L: str = "fr") -> str:
    """« Sur 1 240 matchs de Ligue 1 où l'algo disait 70–80 %, c'est arrivé 74 % du temps. »"""
    pv = c.get("preuve") or {}
    if not pv:
        return ""
    a, b = pv["tranche"].split("-")
    if L == "en":
        return (f"In {fr_nb(pv['n'], 'en')} {nom_comp(c['div'], 'en')} matches where the algo said {a}–{b}%, "
                f"it happened {fr_pc(pv['realise'], 'en')} of the time.")
    return (f"Sur {fr_nb(pv['n'])} matchs de {nom_comp(c['div'])} où l'algo disait {a}–{b} %, "
            f"c'est arrivé {fr_pc(pv['realise'])} du temps.")


def phrase_taux(c: dict, L: str = "fr") -> str:
    """Le taux du critère au seuil du radar (règle 7 : pas de % avant 30)."""
    t = c.get("taux") or {}
    n, ok = t.get("n") or 0, t.get("ok") or 0
    if not n:
        return ""
    if L == "en":
        s = f"At the radar's threshold, this criterion came true {ok} times out of {n}"
        return s + (f" ({fr_pc(100 * ok / n, 'en')})." if n >= CONCLUSION_MIN else " (no % before 30).")
    s = f"Au seuil du radar, ce critère s'est vérifié {ok} fois sur {n}"
    return s + (f" ({fr_pc(100 * ok / n)})." if n >= CONCLUSION_MIN else " (pas de % avant 30).")


# ------------------------------------------------------------------------------------------------ table du jour
def table_du_jour(publies: dict, suivi: dict, rejeu=None, tirages: int = EF.B_TIRAGES, journal=print) -> dict:
    """Règle 1 : la table d'efficacité recalculée (rejeu + direct) ; sans données brutes, la table figée du dépôt."""
    direct = EF.lignes_direct(suivi)
    try:
        rej = rejeu if rejeu is not None else EF.lignes_rejeu()
        T = EF.table(rej, direct, publies, tirages)
        T["source"] = "recalculée"
        return T
    except Exception as x:  # noqa: BLE001 — la table figée prend le relais (le direct n'y est pas mis en commun)
        journal(f"::warning::radar foot : table recalculée impossible ({type(x).__name__}), table figée du dépôt")
    try:
        T = json.load(open(EF.JSON_SORTIE, encoding="utf-8"))
    except (OSError, ValueError):
        return {"paquet": PAQUET, "couples": [], "passent": [], "source": "aucune"}
    for x in T.get("couples", []):
        pub = x["critere"] in (publies.get(x["div"]) or [])
        R = [r for r in x.get("raisons", []) if r != "non publié dans ce championnat"]
        x["publie"], x["raisons"] = pub, (R if pub else ["non publié dans ce championnat"] + R)
        x["passe"] = not x["raisons"]
    T["passent"] = [f"{x['div']}:{x['critere']}" for x in T.get("couples", []) if x["passe"]]
    T["source"] = "figée"
    return T


# ------------------------------------------------------------------------------------------------ sélection
def _priorite(c: dict) -> tuple:
    """Règle 4 : le vainqueur d'abord dans la famille résultat, puis la plus grande avance, puis la probabilité."""
    return (c["critere"] == "1n2", c["avance"], c["p"])


def candidates(doc: dict, suivi: dict, T: dict, maintenant: dt.datetime) -> list:
    """Règles 2 à 4 : les cartes éligibles des matchs d'aujourd'hui et de demain, triées."""
    couples = {(x["div"], x["critere"]): x for x in T.get("couples", []) if x.get("passe")}
    jours = {(maintenant.astimezone(PARIS).date() + dt.timedelta(days=i)).isoformat() for i in range(JOURS)}
    par_famille: dict = {}
    for m in (doc or {}).get("matchs") or []:
        if not isinstance(m, dict) or not isinstance(m.get("p"), dict) or not m.get("id") or "score" in m:
            continue
        d = _dt(m.get("debut"))
        if d is None or d <= maintenant or jour_local(d) not in jours:
            continue
        nv = ((suivi or {}).get(m["id"]) or {}).get("nv") or {}
        for crit in EF.CRITERES:
            cp = couples.get((m.get("div"), crit))
            if cp is None or crit not in m["p"]:
                continue
            try:
                sens, pc = EF.sens_annonce(crit, m["p"][crit])
            except (KeyError, TypeError, ValueError):
                continue
            base = EF.base_sens(crit, sens, EF.naif_de(crit, nv))
            if base is None or pc < P_MIN - 1e-12 or pc - base < AVANCE_MIN - 1e-12:
                continue
            pv = EF.preuve(cp, pc)
            if pv is None:
                continue
            c = {"id": f"{m['id']}|{crit}", "m": m["id"], "div": m["div"], "date": m.get("date"), "debut": m["debut"],
                 "jour": jour_local(d), "dom": m.get("dom"), "ext": m.get("ext"), "critere": crit, "famille": EF.FAMILLES[crit],
                 "sens": sens, "p": round(pc, 4), "base": round(base, 4), "avance": round(pc - base, 4), "preuve": pv,
                 "taux": dict(cp.get("au_seuil") or {})}
            k = (m["id"], c["famille"])
            if k not in par_famille or _priorite(c) > _priorite(par_famille[k]):
                par_famille[k] = c
    G: dict = {}
    for c in par_famille.values():
        G.setdefault((c["jour"], c["critere"]), []).append(c)
    out = []
    for k in sorted(G):
        out += sorted(G[k], key=lambda c: (-c["p"], -c["avance"], c["id"]))[:PAR_CRITERE]
    return out


def prix_points(e: dict, debut: dt.datetime) -> list:
    """[(t, (p1, pN, p2))] d'une entrée de la garde des prix, d'avant le coup d'envoi, dans l'ordre."""
    L = []
    for x in (e or {}).get("h") or []:
        if not isinstance(x, list) or len(x) != 4:
            continue
        t = _dt(x[0])
        try:
            p = tuple(float(v) for v in x[1:])
        except (TypeError, ValueError):
            continue
        if t is not None and t < debut and all(v > 1.0 for v in p):
            L.append((t, p))
    return sorted(L)


def figer(journal_doc: dict, cands: list, maintenant: dt.datetime, prix: dict | None = None) -> list:
    """Règle 5 : fige les nouvelles cartes (au plus 3 par jour et par critère, une par match et par famille) ; →
    les cartes ajoutées. Le prix de la carte (privé) est noté s'il existe (règle 11)."""
    C = journal_doc.setdefault("cartes", {})
    compte: dict = {}
    familles = set()
    for c in C.values():
        compte[(c.get("jour"), c.get("critere"))] = compte.get((c.get("jour"), c.get("critere")), 0) + 1
        familles.add((c.get("m"), c.get("famille")))
    M = ((prix or {}).get("matchs") or {}) if isinstance(prix, dict) else {}
    nouvelles = []
    for c in cands:
        d = _dt(c["debut"])
        if c["id"] in C or d is None or d <= maintenant or (c["m"], c["famille"]) in familles:
            continue
        k = (c["jour"], c["critere"])
        if compte.get(k, 0) >= PAR_CRITERE:
            continue
        x = dict(c, fige=_iso(maintenant))
        pts = [pt for pt in prix_points(M.get(c["m"]), d) if pt[0] <= maintenant]
        if pts:
            x["prix_carte"], x["prix_carte_t"] = list(pts[-1][1]), _iso(pts[-1][0])
        C[c["id"]] = x
        compte[k] = compte.get(k, 0) + 1
        familles.add((c["m"], c["famille"]))
        nouvelles.append(x)
    return nouvelles


# ------------------------------------------------------------------------------------------------ jugement et CLV
def juger(journal_doc: dict, suivi: dict, maintenant: dt.datetime) -> int:
    """Règle 6 : juge les cartes dont le score est connu ; « non joué » 10 jours après sans résultat. → jugées ici."""
    import reglementaire_foot as RG
    n = 0
    for c in (journal_doc.get("cartes") or {}).values():
        if c.get("resultat"):
            continue
        d = _dt(c.get("debut"))
        if d is None or d > maintenant:
            continue
        v = (suivi or {}).get(c["m"]) or {}
        s = RG.score_juge(v, EF.COUPES) if "score" in v else None
        if s and len(s) >= 2:
            try:
                x, y = int(s[0]), int(s[1])
            except (TypeError, ValueError):
                continue
            o = EF._issue_score(c["critere"], x, y)
            c["resultat"] = "ok" if EF.reussi(c["critere"], c["sens"], o) else "ko"
            c["score"] = [x, y]
            c["juge"] = _iso(maintenant)
            n += 1
        elif maintenant - d > dt.timedelta(days=ABANDON_JOURS):
            c["resultat"] = "non_joue"
            c["juge"] = _iso(maintenant)
    return n


ISSUES_PRIX = {("1n2", "1"): "1", ("1n2", "N"): "N", ("1n2", "2"): "2", ("1N", "oui"): "1N", ("1N", "non"): "2",
               ("N2", "oui"): "N2", ("N2", "non"): "1", ("12", "oui"): "12", ("12", "non"): "N"}


def sans_marge(prix, crit: str, sens: str) -> float | None:
    """Règle 12 : la probabilité sans marge du côté annoncé à partir des prix [1, N, 2] ; None hors famille résultat."""
    cle = ISSUES_PRIX.get((crit, sens))
    if cle is None or not prix or len(prix) != 3:
        return None
    try:
        inv = {r: 1.0 / float(v) for r, v in zip("1N2", prix)}
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    s = sum(inv.values())
    return sum(inv[r] for r in cle) / s if s > 0 else None


def mesurer_clv(journal_doc: dict, prix: dict, maintenant: dt.datetime) -> int:
    """Règles 10 à 12 : mesure la CLV des cartes commencées (une seule fois). → mesurées ici."""
    M = ((prix or {}).get("matchs") or {}) if isinstance(prix, dict) else {}
    n = 0
    for c in (journal_doc.get("cartes") or {}).values():
        if "clv" in c:
            continue
        d, f = _dt(c.get("debut")), _dt(c.get("fige"))
        if d is None or f is None or d > maintenant:
            continue
        if (c["critere"], c["sens"]) not in ISSUES_PRIX:
            c["clv"] = {"etat": "sans_prix_critere"}
            continue
        e = M.get(c["m"])
        if not isinstance(e, dict):
            if maintenant - d > dt.timedelta(days=2):
                c["clv"] = {"etat": "pas_de_prix"}
            continue
        pts = prix_points(e, d)
        vu = _dt(e.get("vu"))
        if not c.get("prix_carte") or not pts:
            c["clv"] = {"etat": "pas_de_prix_carte"}
            continue
        if vu is None or vu >= d or vu <= f:
            c["clv"] = {"etat": "pas_de_lecture_apres"}
            continue
        fin = list(pts[-1][1])
        p0, p1 = sans_marge(c["prix_carte"], c["critere"], c["sens"]), sans_marge(fin, c["critere"], c["sens"])
        if p0 is None or p1 is None:
            c["clv"] = {"etat": "pas_de_prix_carte"}
            continue
        v = round(100 * (p1 - p0), 2)
        c["clv"] = {"etat": "mesuree", "prix_fin": fin, "prix_fin_t": _iso(pts[-1][0]), "p_carte": round(p0, 4),
                    "p_fin": round(p1, 4), "clv": v, "issue": "favorable" if v > 0 else "defavorable" if v < 0 else "nulle"}
        n += 1
    return n


def verdict_clv(fav: int, defav: int, n: int) -> str:
    if n < CONCLUSION_MIN:
        return f"rien n'est conclu (moins de {CONCLUSION_MIN} cas)"
    if not fav + defav:
        return "pas d'écart net"
    bas, haut = wilson(fav, fav + defav)
    return "favorable" if bas > 0.5 else "défavorable" if haut < 0.5 else "pas d'écart net"


def bilan_clv(cartes: list) -> dict:
    """Règle 13 : {mesurees, en_attente, non_mesurees, cases: [{critere, n, favorables, …, verdict}]}."""
    out = {"mesurees": 0, "en_attente": 0, "non_mesurees": 0, "cases": []}
    acc: dict = {}
    for c in cartes:
        k = c.get("clv")
        if k is None:
            out["en_attente"] += 1
            continue
        if k.get("etat") != "mesuree":
            out["non_mesurees"] += 1
            continue
        out["mesurees"] += 1
        for cle in ("toutes", c["critere"]):
            a = acc.setdefault(cle, {"favorable": 0, "defavorable": 0, "nulle": 0, "v": []})
            a[k["issue"]] += 1
            a["v"].append(k["clv"])
    ordre = ["toutes"] + list(EF.CRITERES)
    for cle in sorted(acc, key=lambda x: ordre.index(x) if x in ordre else 99):
        a = acc[cle]
        n, mv = len(a["v"]), a["favorable"] + a["defavorable"]
        bas, haut = wilson(a["favorable"], mv) if mv else (None, None)
        moy = sum(a["v"]) / n
        ic = None
        if n >= 2:
            et = math.sqrt(sum((v - moy) ** 2 for v in a["v"]) / (n - 1))
            ic = [round(moy - 1.96 * et / math.sqrt(n), 2), round(moy + 1.96 * et / math.sqrt(n), 2)]
        out["cases"].append({"critere": cle, "n": n, "favorables": a["favorable"], "defavorables": a["defavorable"],
                             "nulles": a["nulle"], "part_favorables": round(100 * a["favorable"] / mv, 1) if mv else None,
                             "ic": [round(100 * bas, 1), round(100 * haut, 1)] if mv else None,
                             "clv_moy": round(moy, 2), "clv_ic": ic, "verdict": verdict_clv(a["favorable"], a["defavorable"], n)})
    return out


def compteurs(cartes: list) -> dict:
    """Règle 7 : {n, ok, pct (None sous 30), ic, criteres: {critère: {n, ok, pct}}}."""
    J = [c for c in cartes if c.get("resultat") in ("ok", "ko")]

    def un(L):
        n, ok = len(L), sum(1 for c in L if c["resultat"] == "ok")
        d = {"n": n, "ok": ok, "pct": None, "ic": None}
        if n >= CONCLUSION_MIN:
            b, h = wilson(ok, n)
            d.update({"pct": round(100 * ok / n, 1), "ic": [round(100 * b, 1), round(100 * h, 1)]})
        return d
    out = un(J)
    out["criteres"] = {k: un([c for c in J if c["critere"] == k]) for k in EF.CRITERES if any(c["critere"] == k for c in J)}
    out["non_joues"] = sum(1 for c in cartes if c.get("resultat") == "non_joue")
    return out


# ------------------------------------------------------------------------------------------------ le bloc public
CHAMPS_PUBLICS = ("id", "m", "div", "date", "debut", "jour", "dom", "ext", "critere", "sens", "p", "base", "avance",
                  "preuve", "taux", "fige")


def carte_publique(c: dict) -> dict:
    x = {k: c[k] for k in CHAMPS_PUBLICS if k in c}
    x["issue"] = x.pop("sens", None)            # le côté annoncé (« 1 », « N », « 2 », « oui », « non »)
    x["comp"] = {"fr": nom_comp(c["div"], "fr"), "en": nom_comp(c["div"], "en")}
    x["lib"] = {"fr": libelle(c["critere"], c["sens"], c.get("dom") or "", c.get("ext") or "", "fr"),
                "en": libelle(c["critere"], c["sens"], c.get("dom") or "", c.get("ext") or "", "en")}
    x["preuve_txt"] = {"fr": phrase_preuve(c, "fr"), "en": phrase_preuve(c, "en")}
    x["taux_txt"] = {"fr": phrase_taux(c, "fr"), "en": phrase_taux(c, "en")}
    return x


def couple_public(x: dict) -> dict:
    return {"div": x["div"], "critere": x["critere"], "n": x["n"], "n_direct": x.get("n_direct", 0),
            "brier": x.get("brier"), "brier_naif": x.get("brier_naif"), "gain": x.get("gain"), "ic": x.get("ic"),
            "cal_max": x.get("cal_max"), "au_seuil": x.get("au_seuil"),
            "tranches": [t for t in x.get("tranches") or [] if t["n"] >= EF.TRANCHE_MIN]}


def raison_courte(x: dict) -> str:
    R = " ".join(x.get("raisons") or [])
    if "non publié" in R:
        return "publie"
    if "moins de" in R:
        return "n"
    if "Brier" in R:
        return "brier"
    if "calibration" in R or "tranche" in R:
        return "calibration"
    return "direct" if "direct" in R else "autre"


def bloc_public(acces: str, journal_doc: dict, T: dict, maintenant: dt.datetime) -> dict:
    """Le bloc « radar » d'une version du document (règle 8)."""
    C = list((journal_doc.get("cartes") or {}).values())
    venir = sorted([c for c in C if (_dt(c.get("debut")) or maintenant) > maintenant],
                   key=lambda c: (-c["avance"], -c["p"], c["id"]))
    n_libres = None if acces == "plus" else GRATUIT.get(acces, 0)
    cartes = []
    for i, c in enumerate(venir):
        if n_libres is None or i < n_libres:
            cartes.append(dict(carte_publique(c), rang=i + 1))
        else:
            cartes.append({"m": c["m"], "div": c["div"], "debut": c["debut"], "jour": c.get("jour"), "dom": c.get("dom"),
                           "ext": c.get("ext"), "comp": {"fr": nom_comp(c["div"], "fr"), "en": nom_comp(c["div"], "en")},
                           "verrou": True, "rang": i + 1})
    lim = maintenant - dt.timedelta(days=HISTO_JOURS)
    histo = []
    for c in sorted(C, key=lambda c: (c.get("debut") or "", c["id"]), reverse=True):
        d = _dt(c.get("debut"))
        if d is None or d > maintenant or d < lim:
            continue
        x = carte_publique(c)
        x["resultat"] = c.get("resultat") or "attente"
        if c.get("score"):
            x["score"] = c["score"]
        histo.append(x)
    couples = T.get("couples") or []
    return {"paquet": PAQUET, "maj": _iso(maintenant), "acces": acces,
            "seuil": {"p_min": P_MIN, "avance_min": AVANCE_MIN, "par_critere": PAR_CRITERE},
            "gratuit": dict(GRATUIT), "n_cartes": len(venir), "cartes": cartes, "historique": histo[:80],
            "compteurs": compteurs(C),
            "efficaces": [couple_public(x) for x in couples if x.get("passe")],
            "ecartes": [{"div": x["div"], "critere": x["critere"], "raison": raison_courte(x), "n": x["n"]}
                        for x in couples if not x.get("passe")],
            "source_table": T.get("source")}


def groupes(cartes: list) -> list:
    """1103 (21/12/2026, Lucas : « Oui pour les trois ») : les cartes à venir d'un bloc public regroupées par match, dans
    l'ordre de la première carte de chaque match → [{"m", "tete" (la première carte), "visibles": [...], "verrous": n}].
    Un match n'apparaît qu'une fois, quel que soit le nombre de ses cartes (visibles ou verrouillées)."""
    out, ix = [], {}
    for c in cartes or []:
        k = c.get("m") or f"{c.get('dom')}|{c.get('ext')}|{c.get('debut')}"
        if k not in ix:
            ix[k] = len(out)
            out.append({"m": k, "tete": c, "visibles": [], "verrous": 0})
        g = out[ix[k]]
        if c.get("verrou"):
            g["verrous"] += 1
        else:
            g["visibles"].append(c)
    return out


def controler_public(bloc: dict) -> list:
    """Règle 9 : les mots interdits trouvés dans les textes du bloc public (libellés, phrases)."""
    textes = []
    for c in (bloc.get("cartes") or []) + (bloc.get("historique") or []):
        for k in ("lib", "preuve_txt", "taux_txt"):
            textes += list((c.get(k) or {}).values())
    return interdit(" ".join(textes))


# ------------------------------------------------------------------------------------------------ page privée
e = html.escape


def _h(iso) -> str:
    d = _dt(iso)
    return d.astimezone(PARIS).strftime("%d/%m %H:%M") if d else "—"


def _pt(v) -> str:
    return "—" if v is None else f"{'+' if v >= 0 else '−'}{abs(v):.1f} pt".replace(".", ",")


CSS = ("*{box-sizing:border-box}body{font:15px/1.45 system-ui,sans-serif;margin:0;padding:12px;background:#0f1419;color:#e6e9ee;"
       "max-width:860px;margin:auto}h1{font-size:21px;margin:4px 0 6px}h2{font-size:17px;margin:18px 0 8px}"
       "p,li{color:#b9c1cc}.note{font-size:13px}.s{border:1px solid #2a3340;border-radius:12px;padding:10px;margin:10px 0;"
       "background:#151c24}.s header{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.rk{font-size:12px;color:#8b95a3;"
       "margin-left:auto}.ty{font-size:11px;font-weight:700;padding:3px 7px;border-radius:7px;background:#1d2733;color:#7fd4ff}"
       ".tt{font-size:16px;margin:8px 0 2px;color:#fff}.mt{margin:4px 0;font-size:13px}.g{display:grid;grid-template-columns:1fr 1fr;"
       "gap:6px;margin-top:6px}.g div{background:#0f1419;border-radius:8px;padding:6px 8px;min-width:0}.g i{display:block;"
       "font-style:normal;font-size:11px;color:#8b95a3}.g b{font-size:13px;font-weight:600;overflow-wrap:anywhere}.g .lg{grid-column:1/-1}"
       ".ok{color:#7dff9a}.ko{color:#ff8fb8}.w{color:#c9b46a}.v{color:#2ee6ff}ul{padding-left:18px}li{margin:6px 0;font-size:14px}"
       "table{border-collapse:collapse;width:100%;font-size:12.5px}td,th{border-bottom:1px solid #2a3340;padding:5px 4px;text-align:left}"
       "th{color:#8b95a3;font-weight:600}details{margin:12px 0}summary{cursor:pointer;color:#e6e9ee;font-weight:600}"
       ".vide{border:1px dashed #2a3340;border-radius:12px;padding:12px}")


def _etat(c: dict) -> tuple:
    r = c.get("resultat")
    if r == "ok":
        return "✅ arrivé" + (f" · {c['score'][0]}-{c['score'][1]}" if c.get("score") else ""), "ok"
    if r == "ko":
        return "❌ pas arrivé" + (f" · {c['score'][0]}-{c['score'][1]}" if c.get("score") else ""), "ko"
    if r == "non_joue":
        return "➖ non joué (hors compteurs)", "w"
    return "en attente", "w"


def carte_privee(c: dict) -> str:
    p0 = sans_marge(c.get("prix_carte"), c["critere"], c["sens"])
    k = c.get("clv") or {}
    if (c["critere"], c["sens"]) not in ISSUES_PRIX:
        clv_txt = "pas de CLV : aucun prix relevé pour ce critère"
    elif k.get("etat") == "mesuree":
        mot = {"favorable": "▲ favorable", "defavorable": "▼ défavorable", "nulle": "= nulle"}[k["issue"]]
        clv_txt = f"{mot} ({_pt(k['clv'])}) · prix de fin {'/'.join(f'{v:.2f}' for v in k['prix_fin'])} ({_h(k['prix_fin_t'])})"
    elif k:
        clv_txt = {"pas_de_prix": "aucun prix relevé pour ce match", "pas_de_prix_carte": "pas de prix au moment de la carte",
                   "pas_de_lecture_apres": "aucune lecture après la carte", "sans_prix_critere": "aucun prix pour ce critère"}.get(k.get("etat"), "non mesurée")
    else:
        clv_txt = "pas encore mesurée (après le coup d'envoi)"
    cel = [("Algo", fr_pc(100 * c["p"], d=1)), ("Fréquence de base", f"{fr_pc(100 * c['base'], d=1)} (avance {_pt(100 * c['avance'])})"),
           ("Prix de la carte", ("/".join(f"{v:.2f}" for v in c["prix_carte"]) + f" ({_h(c.get('prix_carte_t'))})") if c.get("prix_carte") and (c["critere"], c["sens"]) in ISSUES_PRIX else "—"),
           ("Sans marge à la carte", "—" if p0 is None else f"{fr_pc(100 * p0, d=1)} · écart algo {_pt(100 * (c['p'] - p0))}"),
           ("CLV", clv_txt, True), ("Preuve", phrase_preuve(c), True), ("Seuil", phrase_taux(c) or "—", True)]
    g = "".join(f'<div{" class=lg" if len(x) > 2 else ""}><i>{e(x[0])}</i><b>{e(x[1])}</b></div>' for x in cel)
    etat, cls = _etat(c)
    return (f'<article class="s"><header><span class="ty">{e(LIB.get(c["critere"], c["critere"]))}</span>'
            f'<span class="rk">figée {e(_h(c.get("fige")))}</span></header>'
            f'<h3 class="tt">{e(libelle(c["critere"], c["sens"], c.get("dom") or "", c.get("ext") or ""))}</h3>'
            f'<p class="mt">{e(c.get("dom") or "")} – {e(c.get("ext") or "")} · {e(nom_comp(c["div"]))} · {e(_h(c.get("debut")))}</p>'
            f'<div class="g">{g}</div><p class="mt {cls}">{e(etat)}</p></article>')


def page_privee(journal_doc: dict, T: dict, maintenant: dt.datetime) -> str:
    C = list((journal_doc.get("cartes") or {}).values())
    venir = sorted([c for c in C if (_dt(c.get("debut")) or maintenant) > maintenant], key=lambda c: (c["debut"], c["id"]))
    lim = maintenant - dt.timedelta(days=14)
    recents = sorted([c for c in C if lim <= (_dt(c.get("debut")) or maintenant) <= maintenant],
                     key=lambda c: (c["debut"], c["id"]), reverse=True)
    K, B = compteurs(C), bilan_clv([c for c in C if (_dt(c.get("debut")) or maintenant) <= maintenant])

    def ligne_cpt(nom, x):
        s = f"{x['ok']} sur {x['n']}"
        return f"<li><b>{e(nom)}</b> : {s}" + (f" ({fr_pc(x['pct'], d=1)}, intervalle {fr_pc(x['ic'][0])}–{fr_pc(x['ic'][1])})"
                                                 if x["pct"] is not None else f" · rien n'est conclu avant {CONCLUSION_MIN}") + "</li>"
    cpt = "<ul>" + ligne_cpt("toutes les cartes", K) + "".join(ligne_cpt(LIB.get(k, k), v) for k, v in K["criteres"].items()) + "</ul>"
    L = []
    for x in B["cases"]:
        part = "—" if x["part_favorables"] is None else f"{fr_pc(x['part_favorables'])} des mouvements (intervalle {fr_pc(x['ic'][0])}–{fr_pc(x['ic'][1])})"
        moy = _pt(x["clv_moy"]) + (f" (intervalle {_pt(x['clv_ic'][0])} à {_pt(x['clv_ic'][1])})" if x["clv_ic"] else "")
        L.append(f"<li><b>{e('toutes' if x['critere'] == 'toutes' else LIB.get(x['critere'], x['critere']))}</b> : n = {x['n']} · "
                 f"{x['favorables']} favorables, {x['defavorables']} défavorables, {x['nulles']} nulles · {e(part)} · "
                 f"CLV moyenne {e(moy)} · <span class=\"v\">{e(x['verdict'])}</span></li>")
    clv = (f"<p>{B['mesurees']} mesurée(s) · {B['non_mesurees']} non mesurable(s) · {B['en_attente']} en attente</p>"
           + (f"<ul>{''.join(L)}</ul>" if L else f"<p class=\"v\">Rien n'est conclu avant {CONCLUSION_MIN} cas : aucune CLV mesurée pour l'instant.</p>"))
    rows = []
    for x in T.get("couples") or []:
        rows.append(f"<tr><td>{e(x['div'])}</td><td>{e(LIB.get(x['critere'], x['critere']))}</td><td>{x['n']}"
                    f"{' (+' + str(x.get('n_direct')) + ' direct)' if x.get('direct_compte') else ''}</td>"
                    f"<td>{x.get('brier') if x.get('brier') is not None else '—'}</td><td>{x.get('brier_naif') if x.get('brier_naif') is not None else '—'}</td>"
                    f"<td>{'—' if not x.get('ic') else str(x['ic'][0]) + ' ; ' + str(x['ic'][1])}</td><td>{'—' if x.get('cal_max') is None else x['cal_max']}</td>"
                    f"<td class=\"{'ok' if x['passe'] else 'ko'}\">{'passe' if x['passe'] else e('; '.join(x['raisons']))}</td></tr>")
    tab = ("<table><tr><th>Champ.</th><th>Critère</th><th>n</th><th>Brier</th><th>Naïf</th><th>IC 95 % écart</th><th>Calib. max</th><th>Verdict</th></tr>"
           + "".join(rows) + "</table>")
    quand = maintenant.astimezone(PARIS).strftime("%d/%m/%Y %H:%M")
    return ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>🎯 Radar foot (privé)</title>'
            f'<style>{CSS}</style></head><body><h1>🎯 Radar foot</h1>'
            f'<p class="note">Privé · actualisé le {e(quand)} (heure de Paris) · paquet {PAQUET}. Les cartes du radar public, '
            "figées avant le coup d'envoi, face au prix de référence 1 N 2 relevé. La CLV est la seule validation ; rien "
            f"n'est conclu avant {CONCLUSION_MIN} cas. Plus/moins et « les deux marquent » : aucun prix relevé, pas de CLV.</p>"
            f"<h2>Cartes à venir ({len(venir)})</h2>"
            + ("".join(carte_privee(c) for c in venir) or '<p class="vide">Aucune carte pour les matchs à venir.</p>')
            + f"<h2>Bilan de réussite du radar</h2>{cpt}<h2>CLV des cartes</h2>{clv}"
            + f"<h2>Cartes des 14 derniers jours ({len(recents)})</h2>"
            + ("".join(carte_privee(c) for c in recents[:60]) or '<p class="vide">Aucune.</p>')
            + f"<details><summary>Table d'efficacité du jour ({len(T.get('passent') or [])} couples passent sur "
              f"{len(T.get('couples') or [])}, table {e(str(T.get('source')))})</summary>{tab}</details>"
            + "</body></html>")


def message_prive(nouvelles: list, K: dict, B: dict) -> str:
    L = [f"🎯 Radar foot (privé) — {len(nouvelles)} nouvelle(s) carte(s) figée(s)", ""]
    for c in nouvelles[:8]:
        p0 = sans_marge(c.get("prix_carte"), c["critere"], c["sens"])
        L.append(f"• {c.get('dom')} – {c.get('ext')} ({nom_comp(c['div'])}, {_h(c['debut'])}) : "
                 f"{libelle(c['critere'], c['sens'], c.get('dom') or '', c.get('ext') or '')} · algo {fr_pc(100 * c['p'])}"
                 + (f" · sans marge {fr_pc(100 * p0)} ({_pt(100 * (c['p'] - p0))})" if p0 is not None else ""))
    if len(nouvelles) > 8:
        L.append(f"… et {len(nouvelles) - 8} autre(s)")
    L += ["", f"Radar : {K['ok']} sur {K['n']} jugées" + (f" ({fr_pc(K['pct'])})" if K["pct"] is not None else f" (rien n'est conclu avant {CONCLUSION_MIN})"),
          f"CLV : {B['mesurees']} mesurée(s) — la page : /lab/radar_foot.html"]
    return "\n".join(L)


# ------------------------------------------------------------------------------------------------ passage
def _lire_json(cf, cle, defaut):
    try:
        b = cf.get(cle)
        d = json.loads(b) if b else defaut
        return d if isinstance(d, type(defaut)) else defaut
    except (ValueError, TypeError):
        return defaut


def lire_docs(cf, dossier: str | None) -> dict:
    out = {}
    for k, nom in FICHIERS.items():
        d = None
        if dossier and os.path.exists(os.path.join(dossier, nom)):
            try:
                d = json.load(open(os.path.join(dossier, nom), encoding="utf-8"))
            except ValueError:
                d = None
        if d is None:
            d = _lire_json(cf, CLES_DOCS[k], {})
        out[k] = d if isinstance(d, dict) else {}
    return out


def construire(cf, dossier: str | None = None, maintenant: dt.datetime | None = None, rejeu=None, envoyer=None,
               journal=print, tirages: int = EF.B_TIRAGES) -> dict:
    """Un passage : table du jour, sélection, cartes figées, jugement, CLV, bloc public dans les trois versions du
    document, page et bilan privés. `journal` : des NOMBRES seulement."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    docs = lire_docs(cf, dossier)
    if not docs["plus"].get("matchs") and not docs["plus"].get("championnats"):
        journal("::warning::radar foot : document du jour absent, rien fait")
        return {"fait": False}
    raw_suivi = cf.get(CLE_SUIVI)
    try:
        suivi = json.loads(raw_suivi) if raw_suivi else {}
    except ValueError:
        journal("::warning::radar foot : suivi illisible, rien fait")
        return {"fait": False}
    raw_j = cf.get(CLE_JOURNAL)
    try:
        jdoc = json.loads(raw_j) if raw_j else {"paquet": PAQUET, "cartes": {}}
    except ValueError:                                     # jamais réécrire un journal figé illisible par du vide
        journal("::warning::radar foot : journal des cartes illisible, rien fait")
        return {"fait": False}
    prix = _lire_json(cf, CLE_PRIX, {})
    T = table_du_jour(EF.publies_du_doc(docs["plus"]), suivi, rejeu=rejeu, tirages=tirages, journal=journal)
    cands = candidates(docs["plus"], suivi, T, maintenant)
    nouvelles = figer(jdoc, cands, maintenant, prix)
    n_j = juger(jdoc, suivi, maintenant)
    n_clv = mesurer_clv(jdoc, prix, maintenant)
    jdoc["paquet"], jdoc["maj"] = PAQUET, _iso(maintenant)
    T_ = "application/json; charset=utf-8"
    cf.put(CLE_JOURNAL, json.dumps(jdoc, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T_)
    blocs = {k: bloc_public(k, jdoc, T, maintenant) for k in FICHIERS}
    refus = sorted(set(sum((controler_public(b) for b in blocs.values()), [])))
    if refus:                                              # règle 9 : rien de public avec un mot interdit
        journal(f"::warning::radar foot : {len(refus)} mot(s) interdit(s) dans le bloc public, rien de publié")
    else:
        for k, d in docs.items():
            if not d:
                continue
            d["radar"] = blocs[k]
            corps = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            if dossier:
                os.makedirs(dossier, exist_ok=True)
                with open(os.path.join(dossier, FICHIERS[k]), "w", encoding="utf-8") as f:
                    f.write(corps)
            cf.put(CLES_DOCS[k], corps.encode("utf-8"), content_type=T_)
    C = list(jdoc["cartes"].values())
    K = compteurs(C)
    B = bilan_clv([c for c in C if (_dt(c.get("debut")) or maintenant) <= maintenant])
    cf.put(CLE_BILAN, json.dumps({"paquet": PAQUET, "maj": _iso(maintenant), "table": T, "compteurs": K, "clv": B},
                                 ensure_ascii=False).encode("utf-8"), content_type=T_)
    cf.put(CLE_PAGE, page_privee(jdoc, T, maintenant).encode("utf-8"), content_type="text/html; charset=utf-8")
    if nouvelles and envoyer:
        try:
            envoyer(message_prive(nouvelles, K, B))
        except Exception:  # noqa: BLE001 — les cartes sont figées ; le message n'est qu'une alerte
            journal("::warning::radar foot : message privé impossible (les cartes sont figées, voir la page privée)")
    journal(f"radar foot : {len(T.get('passent') or [])} couples efficaces sur {len(T.get('couples') or [])} · "
            f"{len(cands)} cartes éligibles · {len(nouvelles)} nouvelle(s) figée(s) · {n_j} jugée(s) · "
            f"{K['n']} jugées au total · CLV {n_clv} mesurée(s)")
    return {"fait": not refus, "table": T, "nouvelles": nouvelles, "compteurs": K, "clv": B, "blocs": blocs}


class Dossier:
    """Un dossier à la place du coffre R2 (essais, --local) : get, put, list."""

    def __init__(self, racine):
        self.racine = racine

    def _p(self, cle):
        return os.path.join(self.racine, *cle.split("/"))

    def get(self, cle):
        try:
            with open(self._p(cle), "rb") as f:
                return f.read()
        except OSError:
            return None

    def put(self, cle, data, **_):
        os.makedirs(os.path.dirname(self._p(cle)), exist_ok=True)
        with open(self._p(cle), "wb") as f:
            f.write(data if isinstance(data, bytes) else str(data).encode("utf-8"))

    def list(self, prefixe):
        return []


def _coffre():
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def _telegram(texte):
    try:
        import post_offerts as PO
        return PO.envoyer_telegram(texte)
    except Exception:  # noqa: BLE001
        return False


def main(argv: list[str]) -> int:
    args = argv[1:]
    cf = Dossier(args[args.index("--local") + 1]) if "--local" in args else _coffre()
    if cf is None:
        print("::warning::radar foot : coffre R2 indisponible, rien fait")
        return 0
    dossier = args[args.index("--docs") + 1] if "--docs" in args else None
    try:
        construire(cf, dossier, envoyer=None if "--sans-telegram" in args else _telegram)
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement
        print(f"::warning::radar foot : erreur {type(x).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
