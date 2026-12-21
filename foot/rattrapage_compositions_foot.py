#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/rattrapage_compositions_foot.py — paquet 1105 (21/12/2026, Lucas : « Creuse ces pistes ») : L'HISTORIQUE DES
COMPOSITIONS des 7 championnats publiés, d'après les résumés ESPN des matchs terminés, au coffre privé.

    python foot/rattrapage_compositions_foot.py --sonde [--rapport F]        # À LANCER EN PREMIER (lecture seule)
    python foot/rattrapage_compositions_foot.py --lot 1500 [--depuis 2022]   # un lot (reprise automatique)
    (--local DOSSIER : coffre de fichiers hors du dépôt ; --bilan F : les compteurs du lot, des nombres seulement)

Pourquoi : une composition officielle est connue ~1 h avant le match. Si ESPN garde les feuilles des saisons passées,
on peut construire DÈS MAINTENANT un historique sans fuite (hypothèse H60 de foot/archive_donnees_match_foot.py) et juger
la piste « force de l'équipe alignée » (foot/force_alignee_foot.py, foot/etude_compositions_foot.py) sur 2022-26 sans
attendre un an. CE QUI N'EST PAS VÉRIFIABLE D'ICI (pas de réseau) : le format exact des « rosters » des saisons passées,
la présence des identifiants des joueurs, et la PROFONDEUR de l'historique d'ESPN. D'où la sonde, obligatoire.

RÈGLES (écrites AVANT le code ; elles ne changent plus)
  R1. SONDE D'ABORD : --sonde lit, pour 5 cibles (Premier League 2025-26, Ligue 1 2023-24, Championship 2022-23,
      Bundesliga 2019-20, Liga 2016-17), le tableau ESPN d'une semaine puis le résumé du premier match terminé :
      lecture seule, BUDGET_SONDE requêtes au plus. Le rapport ne contient QUE des noms de champs et des compteurs
      (clés du résumé, nombre de « rosters », clés d'une ligne, titulaires, identifiants, système, remplaçants, entrées,
      noms des statistiques d'équipe et présence d'une statistique « expected… »). Le verdict (saisons où une
      composition complète est lue) est gardé dans l'état ; un lot REFUSE de démarrer tant qu'aucune sonde n'a lu une
      composition complète pour une saison ≥ --depuis.
  R2. LOTS : au plus --lot résumés (1 500 par défaut) et --minutes minutes (50) par passage, PAUSE s (1,5) avant chaque
      requête (rythme lent, ESPN public et gratuit). État au coffre (prive/foot/archive/rattrapage_etat.json) écrit
      tous les SAUVE résumés et en fin de lot, APRÈS les fichiers de l'archive : un lot coupé reprend où il s'est arrêté,
      un match lu n'est jamais relu (un résumé illisible : ESSAIS lectures au plus, puis abandonné).
  R3. ORDRE : la saison la plus récente d'abord (la saison en cours jusqu'à hier comprise), championnats E0, F1, SP1,
      I1, D1, E1, F2 ; d'abord la liste des matchs d'une saison (tableaux ESPN par tranches de 30 jours,
      espn_foot.evenements), puis ses résumés.
  R4. PROFONDEUR : une saison dont les PROFONDEUR_N premiers résumés lus ne donnent AUCUNE composition complète est
      marquée « sans compositions » et abandonnée (aucune requête perdue sur une saison vide).
  R5. ARCHIVE : chaque match va dans le fichier de son jour (même format que l'archive), relevé src « espn_hist »,
      statut « apres_coup » (lu après le match) ; seulement les TITULAIRES servent ensuite (hypothèse H60), dans une
      étude du passé. Identifiant du site (div:date:dom:ext) quand la table des noms relie les équipes, sinon
      « div:date:espnID » avec les noms ESPN. Le score ESPN est gardé pour vérifier les jointures. Statistiques d'équipe
      d'après match gardées aussi (H5).
  R6. ESTIMATION : ~2 700 matchs par saison pour les 7 championnats → 2022-23 à 2025-26 ≈ 10 800 résumés, + la saison
      en cours (~1 300 à fin décembre), + ~400 à 1 200 tableaux (au mois, ou au jour quand le mois est plafonné à 100
      matchs). ~2 s par lecture (pause 1,5 s + réponse) → ~7 h 30, soit 9 lots de 1 500 (~50 min chacun). Avec
      --depuis 2016 : ~16 000 résumés de plus (~9 h, 11 lots). Taille : ~1,5 Ko par match → ~20 Mo pour 2022-26.
  R7. JOURNAL : des nombres seulement (jamais un nom de joueur ou d'équipe). Toujours lancé par scripts/discret.py.
  R8. (1106, 21/12/2026, Lucas : « oui active la sonde » — sans avoir à cliquer) ENCHAÎNEMENT PAR LE WORKER : la sonde,
      chaque lot et l'étude écrivent au coffre un PETIT fichier d'avancement (archive_donnees_match_foot.CLE_AVANCEMENT :
      sonde_ok, saisons disponibles, xG ESPN, reste à lire, lot terminé ou non, couverture xG des 7 derniers jours, et le
      texte du Telegram privé). Le worker (rattrapageComposAuto) le lit pour lancer les lots un par un, puis l'étude, et
      prévenir Lucas. --auto (entrée « auto » du workflow) marque seulement un lancement automatique. Les xG d'ESPN, s'ils
      existent, viennent du MÊME résumé (lire_stats_espn) : aucune requête de plus.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(os.path.dirname(ICI), "scripts"))
import archive_donnees_match_foot as AR  # noqa: E402
import collecte_foot as CO  # noqa: E402
import espn_foot as ES  # noqa: E402

UTC = dt.timezone.utc
CLE_ETAT = AR.PREFIXE + "rattrapage_etat.json"
ORDRE = ("E0", "F1", "SP1", "I1", "D1", "E1", "F2")
LOT, MINUTES, PAUSE = 1500, 50, 1.5
SAUVE, ESSAIS, PROFONDEUR_N = 100, 2, 40
DEPUIS = 2022
BUDGET_SONDE = 25
CIBLES_SONDE = (("E0", "2025-11-29"), ("F1", "2023-10-21"), ("E1", "2022-10-22"), ("D1", "2019-11-23"), ("SP1", "2016-11-19"))


def saison_de(jour: dt.date) -> str:
    return CO.saison_en_cours(jour)


def saisons(depuis: int, auj: dt.date) -> list:
    """Les saisons à rattraper, de la plus récente (en cours) à celle qui commence en juillet `depuis`."""
    a = auj.year if auj.month >= 7 else auj.year - 1
    return [f"{x % 100:02d}{(x + 1) % 100:02d}" for x in range(a, depuis - 1, -1)]


def bornes(sn: str, auj: dt.date) -> tuple[dt.date, dt.date]:
    a = 2000 + int(sn[:2])
    return dt.date(a, 7, 1), min(dt.date(a + 1, 6, 30), auj - dt.timedelta(days=1))


def charger_etat(cf) -> dict:
    e = AR._json(cf.get(CLE_ETAT) or b"", None) if cf.get(CLE_ETAT) else None
    e = e if isinstance(e, dict) else {}
    e.setdefault("v", AR.PAQUET)
    e["saisons"] = e.get("saisons") if isinstance(e.get("saisons"), dict) else {}
    e["sonde"] = e.get("sonde") if isinstance(e.get("sonde"), dict) else {}
    return e


def sauver_etat(cf, etat: dict) -> None:
    cf.put(CLE_ETAT, json.dumps(etat, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
           content_type="application/json; charset=utf-8")


# ------------------------------------------------------------------ R5 : un match de l'archive (fonction pure)
def match_historique(div: str, slug: str, e: dict, j, lue_a, noms: dict | None) -> tuple[str, dict]:
    """(identifiant, match de l'archive) d'après l'événement ESPN `e` (espn_foot.lire) et son résumé `j`."""
    x = ES.traduire(e, div, noms or {}) if noms else None
    jour = ES.jour_londres(e["debut"])
    ident = f"{div}:{x['date_fd']}:{x['dom_fd']}:{x['ext_fd']}" if x else f"{div}:{jour}:espn{e['id']}"
    m = {"div": div, "coup_envoi": AR.plus_tot(e["debut"]), "espn": [slug, str(e["id"])],
         "dom_espn": e.get("dom") or "", "ext_espn": e.get("ext") or ""}
    if x:
        m["dom"], m["ext"] = x["dom_fd"], x["ext_fd"]
    if e.get("sd") is not None and e.get("se") is not None:
        m["score"] = [e["sd"], e["se"]]
    lue = AR.iso_haut(lue_a)
    c = AR.lire_compos_espn(j)
    if c:
        m["compos"] = [{"lue_a": lue, "src": "espn_hist", **c}]
    st = AR.lire_stats_espn(j)
    if st:
        m["stats"] = [{"lue_a": lue, "src": "espn_hist", "apres_match": True, "st": st}]
    return ident, m


# ------------------------------------------------------------------ R2-R4 : un lot
def lot(cf, get, auj: dt.date, n_max: int = LOT, minutes: float = MINUTES, depuis: int = DEPUIS, noms: dict | None = None,
        horloge=None, dormir=time.sleep, pause: float = PAUSE) -> dict:
    """Un lot de rattrapage. Renvoie des compteurs (jamais un nom)."""
    horloge = horloge or (lambda: dt.datetime.now(UTC))
    t0 = horloge()
    etat = charger_etat(cf)
    b = {"tableaux": 0, "resumes": 0, "avec_compo": 0, "sans_compo": 0, "illisibles": 0, "abandonnees": 0,
         "matchs_listes": 0, "fichiers_ecrits": 0, "refus": "", "avec_xg": 0}   # 1106 : + matchs avec xG ESPN
    ok = [s for s in etat["sonde"].get("saisons_ok", []) if isinstance(s, str) and len(s) == 4]
    if not any(2000 + int(s[:2]) >= depuis for s in ok):
        b["refus"] = "sonde"
        return b
    ES.reinitialiser()
    req = {"n": 0}

    def lent(u):
        if req["n"]:
            dormir(pause)
        req["n"] += 1
        return get(u)

    def temps_ok():
        return (horloge() - t0).total_seconds() < minutes * 60 and b["resumes"] < n_max

    ajouts: dict = {}

    def vider():
        if ajouts:
            b["fichiers_ecrits"] += AR.ecrire_jours(cf, ajouts)["ecrits"]
            ajouts.clear()
        etat["maj"] = horloge().strftime("%Y-%m-%dT%H:%MZ")
        sauver_etat(cf, etat)

    depuis_sauve = 0
    for sn in saisons(depuis, auj):
        for div in ORDRE:
            if not temps_ok():
                break
            slug = ES.LIGUES[div]
            S = etat["saisons"].setdefault(f"{div}:{sn}", {"jusqua": "", "a_lire": [], "lus": 0, "avec": 0, "sans": 0,
                                                          "illisibles": 0, "echecs": {}, "abandon": False})
            if S.get("abandon"):
                continue
            d0, fin = bornes(sn, auj)
            d = dt.date.fromisoformat(S["jusqua"]) if S.get("jusqua") else d0
            vus = {x[0] for x in S["a_lire"]}
            while d <= fin and temps_ok():                       # R3 : la liste, par tranches de 30 jours
                f = min(d + dt.timedelta(days=29), fin)
                n0 = req["n"]
                try:
                    ev = ES.evenements(slug, d, f, lent)
                except Exception:  # noqa: BLE001 — une tranche illisible sera relue au lot suivant
                    break
                b["tableaux"] += req["n"] - n0
                for e in ev:
                    if not e.get("fini") or e.get("annule") or e["id"] in vus:
                        continue
                    if not (d.isoformat() <= ES.jour_londres(e["debut"]) <= f.isoformat()):
                        continue
                    vus.add(e["id"])
                    S["a_lire"].append([e["id"], e["debut"], e.get("dom") or "", e.get("ext") or "", e.get("sd"), e.get("se")])
                    b["matchs_listes"] += 1
                d = f + dt.timedelta(days=1)
                S["jusqua"] = d.isoformat()
            while S["a_lire"] and temps_ok():                    # R2 : les résumés
                eid, debut, dom, ext, sd, se = S["a_lire"][0]
                j = lent(ES.RESUME.format(slug=slug, id=eid))
                recu = horloge()
                b["resumes"] += 1
                depuis_sauve += 1
                if not isinstance(j, dict):
                    n = S["echecs"].get(eid, 0) + 1
                    S["a_lire"].pop(0)
                    if n < ESSAIS:
                        S["echecs"][eid] = n
                        S["a_lire"].append([eid, debut, dom, ext, sd, se])   # un second essai, en fin de file
                    else:
                        S["echecs"].pop(eid, None)
                        S["illisibles"] += 1
                        b["illisibles"] += 1
                    continue
                S["a_lire"].pop(0)
                S["echecs"].pop(eid, None)
                e = {"id": eid, "debut": debut, "dom": dom, "ext": ext, "sd": sd, "se": se}
                ident, m = match_historique(div, slug, e, j, recu, noms)
                S["lus"] += 1
                if m.get("compos"):
                    S["avec"] += 1
                    b["avec_compo"] += 1
                else:
                    S["sans"] += 1
                    b["sans_compo"] += 1
                b["avec_xg"] += any("xg" in _d_(r.get("st")) for r in m.get("stats") or [])   # 1106 : même résumé
                AR._ajouter(ajouts, ident, m)
                if S["lus"] >= PROFONDEUR_N and S["avec"] == 0:   # R4 : saison sans compositions chez ESPN
                    S["abandon"], S["a_lire"] = True, []
                    b["abandonnees"] += 1
                if depuis_sauve >= SAUVE:
                    vider()
                    depuis_sauve = 0
        if not temps_ok():
            break
    vider()
    b["reste_a_lire"] = sum(len(S["a_lire"]) for S in etat["saisons"].values())
    b["requetes"] = req["n"]
    return b


# ------------------------------------------------------------------ R1 : la sonde (noms de champs et compteurs)
def _cles(x, n: int = 40) -> list:
    return sorted(str(k) for k in AR._d(x))[:n]


def sonde(cf, get, ecrire=print, dormir=time.sleep, pause: float = PAUSE, auto: bool = False) -> dict:
    """R1 : lecture seule. Écrit (ecrire) des noms de champs et des compteurs ; garde le verdict dans l'état."""
    ES.reinitialiser()
    req = {"n": 0}

    def lent(u):
        if req["n"] >= BUDGET_SONDE:
            return None
        if req["n"]:
            dormir(pause)
        req["n"] += 1
        return get(u)

    verdict = {"faite": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ"), "saisons_ok": [], "cibles": 0, "xg": False,
               "identifiants": False}
    champs, xg_noms, systeme = set(), set(), False             # 1106 : pour le message de la sonde (noms de champs)
    for div, jour in CIBLES_SONDE:
        d = dt.date.fromisoformat(jour)
        sn = saison_de(d)
        try:
            ev = [e for e in ES.evenements(ES.LIGUES[div], d, d + dt.timedelta(days=6), lent, pas=7) if e.get("fini")]
        except Exception:  # noqa: BLE001
            ev = []
        ecrire(f"cible {div} saison {sn} : tableau d'une semaine {len(ev)} matchs terminés · HTTP {ES.DERNIER['code']}")
        if not ev:
            continue
        j = lent(ES.RESUME.format(slug=ES.LIGUES[div], id=ev[0]["id"]))
        verdict["cibles"] += 1
        j = AR._d(j)
        ros = [AR._d(r) for r in AR._l(j.get("rosters"))]
        lignes = [[AR._d(x) for x in AR._l(r.get("roster"))] for r in ros]
        x0 = (lignes[0] or [{}])[0] if lignes else {}
        tit = [sum(1 for x in L if x.get("starter") is True) for L in lignes]
        ident = [sum(1 for x in L if x.get("starter") is True and AR._d(x.get("athlete")).get("id")) for L in lignes]
        stats = sorted({str(AR._d(s).get("name")) for t in AR._l(AR._d(j.get("boxscore")).get("teams"))
                        for s in AR._l(AR._d(t).get("statistics"))})
        xg = [s for s in stats if AR.RE_XG.search(s)]
        c = AR.lire_compos_espn(j)
        ecrire(f"   résumé : HTTP {ES.DERNIER['code']} · clés {_cles(j)}")
        ecrire(f"   « rosters » {len(ros)} · clés d'un côté {_cles(ros[0] if ros else {})} · clés d'une ligne {_cles(x0)}"
               f" · clés de « athlete » {_cles(x0.get('athlete'))}")
        ecrire(f"   titulaires {tit} · titulaires avec identifiant {ident} · système présent {[bool(r.get('formation')) for r in ros]}"
               f" · remplaçants {[sum(1 for x in L if x.get('starter') is False) for L in lignes]}"
               f" · entrés en jeu {[sum(1 for x in L if x.get('subbedIn')) for L in lignes]}"
               f" · avec « formationPlace » {[sum(1 for x in L if x.get('formationPlace') is not None) for L in lignes]}")
        ecrire(f"   statistiques d'équipe ({len(stats)}) : {stats[:40]} · « expected… » {xg} · lues {sorted(AR.lire_stats_espn(j))}")
        ecrire(f"   « keyEvents » {len(AR._l(j.get('keyEvents')))} · « injuries » présent {'injuries' in j}"
               f" · composition complète lue {sorted(k for k in c if k in ('dom', 'ext'))}")
        if len([k for k in c if k in ("dom", "ext")]) == 2:
            verdict["saisons_ok"].append(sn)
            champs.update(k for k in ("starter", "subbedIn", "formationPlace", "jersey", "position") if k in x0)
            champs.update(["athlete.id"] if any(n == 11 for n in ident) else [])
            systeme = systeme or any(bool(r.get("formation")) for r in ros)
        # 1106 : « xg » seulement pour les buts attendus au sens strict (pas « expectedAssists ») ; les noms vus sont gardés
        xg_noms.update(xg)
        verdict["xg"] = verdict["xg"] or any(AR.RE_XG_CLE.search(s_) for s_ in xg)
        verdict["identifiants"] = verdict["identifiants"] or any(n == 11 for n in ident)
    verdict["saisons_ok"] = sorted(set(verdict["saisons_ok"]), reverse=True)
    verdict["requetes"] = req["n"]
    ecrire(f"sonde 1105 : {req['n']} requêtes · {verdict['cibles']} résumés · compositions complètes pour les saisons "
           f"{verdict['saisons_ok']} · identifiants des joueurs {verdict['identifiants']} · xG chez ESPN {verdict['xg']}")
    plus_ancienne = min((2000 + int(s[:2]) for s in verdict["saisons_ok"]), default=None)
    ecrire("   conseil : " + ("aucune composition lue — ne pas lancer le rattrapage" if plus_ancienne is None else
                              f"rattrapage possible avec --depuis {max(plus_ancienne, 2016)} (vérifier les saisons intermédiaires)"))
    etat = charger_etat(cf)
    etat["sonde"] = verdict
    sauver_etat(cf, etat)
    verdict["champs"], verdict["xg_noms"], verdict["systeme"] = sorted(champs), sorted(xg_noms)[:8], systeme
    AR.ecrire_avancement(cf, "sonde", noter_sonde(verdict, auto=auto))
    return verdict


# ------------------------------------------------------------------ R8 (1106) : l'avancement lu par le worker
def _sn(x: str) -> str:
    return f"20{x[:2]}-{x[2:]}" if isinstance(x, str) and len(x) == 4 else str(x)


def sonde_ok(saisons_ok: list, depuis: int = DEPUIS) -> bool:
    """Le rattrapage automatique peut partir : une composition complète lue pour une saison ≥ depuis (règle R1)."""
    return any(isinstance(s_, str) and len(s_) == 4 and 2000 + int(s_[:2]) >= depuis for s_ in saisons_ok or [])


def noter_sonde(v: dict, auto: bool = False) -> dict:
    """La section « sonde » de l'avancement et le texte du Telegram privé (champs et compteurs, jamais un nom)."""
    ok = sonde_ok(v.get("saisons_ok"))
    so = v.get("saisons_ok") or []
    if ok:
        xg = ("oui (" + ", ".join(v.get("xg_noms") or []) + ") — gardés aussi par le rattrapage, sans requête de plus"
              if v.get("xg") else "non (aucune statistique de buts attendus dans les résumés)")
        texte = (f"⚽ Foot · sonde des compositions : compositions complètes pour {len(so)}/{v.get('cibles', 0)} saisons testées "
                 f"({', '.join(_sn(x) for x in so)}).\nChamps : rosters, {', '.join(v.get('champs') or []) or '—'} · système de jeu "
                 f"{'oui' if v.get('systeme') else 'non'} · identifiants des joueurs {'oui' if v.get('identifiants') else 'non'}.\n"
                 f"Profondeur : jusqu'à {_sn(min(so))} au moins (la plus ancienne saison testée : 2016-17).\nxG chez ESPN : {xg}.\n"
                 f"Suite automatique : lots de nuit (saisons {DEPUIS}-{(DEPUIS + 1) % 100:02d} → hier), un à la fois, puis l'étude.")
    else:
        texte = (f"⚽ Foot · sonde des compositions : AUCUNE composition complète lue pour une saison depuis {DEPUIS}-"
                 f"{(DEPUIS + 1) % 100:02d} ({v.get('cibles', 0)} résumés lus, {v.get('requetes', 0)} requêtes). Rien d'autre "
                 f"ne part : ni rattrapage ni étude. Détail des champs : résumé de l'exécution du workflow.")
    return {"fin": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ"), "auto": bool(auto), "ok": ok, "saisons_ok": so,
            "cibles": v.get("cibles", 0), "requetes": v.get("requetes", 0), "xg": bool(v.get("xg")),
            "identifiants": bool(v.get("identifiants")), "message": texte}


def fini(etat: dict, depuis: int, auj: dt.date) -> bool:
    """Plus rien à lister ni à lire pour les saisons ≥ depuis (jusqu'à hier) : chaque championnat de chaque saison est
    abandonné (R4) ou listé jusqu'au bout sans résumé en attente."""
    for sn in saisons(depuis, auj):
        for div in ORDRE:
            S = etat["saisons"].get(f"{div}:{sn}")
            if not isinstance(S, dict):
                return False
            if S.get("abandon"):
                continue
            d0, f = bornes(sn, auj)
            if S.get("a_lire"):
                return False
            if d0 <= f and (not S.get("jusqua") or dt.date.fromisoformat(S["jusqua"]) <= f):
                return False
    return True


def noter_lot(cf, b: dict, auj: dt.date, depuis: int, auto: bool = False, maintenant: dt.datetime | None = None) -> dict:
    """La section « lot » de l'avancement : compteurs du lot, cumul, terminé ou non, couverture xG des 7 derniers jours."""
    maintenant = maintenant or dt.datetime.now(UTC)
    etat = charger_etat(cf)
    S = [x for x in etat["saisons"].values() if isinstance(x, dict)]
    avant = _d_(AR.lire_avancement(cf).get("lot"))
    try:
        couv = AR.couverture_xg(cf, maintenant)
    except Exception:  # noqa: BLE001
        couv = {}
    try:                                   # noms du champ xG vus chez le second fournisseur (foot/absents_foot.py, privé)
        noms = AR._json(cf.get(AR.PREFIXE + "noms_stats_fournisseur.json") or b"", {})
        couv["xg_noms_f"] = [str(x)[:40] for x in _d_(noms).get("xg") or []][:4]
    except Exception:  # noqa: BLE001
        pass
    sec = {"fin": maintenant.strftime("%Y-%m-%dT%H:%MZ"), "auto": bool(auto), "depuis": depuis,
           "n": int(avant.get("n") or 0) + (0 if b.get("refus") else 1), "refus": b.get("refus") or "",
           **{k: int(b.get(k) or 0) for k in ("resumes", "avec_compo", "avec_xg", "sans_compo", "illisibles", "abandonnees",
                                               "matchs_listes", "tableaux", "requetes", "reste_a_lire")},
           "termine": (not b.get("refus")) and fini(etat, depuis, auj),
           "cumul": {"lus": sum(int(x.get("lus") or 0) for x in S), "avec": sum(int(x.get("avec") or 0) for x in S),
                     "abandons": sum(1 for x in S if x.get("abandon"))},
           "couverture_xg_7j": couv}
    AR.ecrire_avancement(cf, "lot", sec)
    return sec


def _d_(x) -> dict:
    return x if isinstance(x, dict) else {}


def main(argv=None, get=None, cf=None, auj=None, horloge=None, dormir=time.sleep) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    def option(nom, defaut):
        if nom in args:
            i = args.index(nom)
            return args[i + 1] if i + 1 < len(args) else defaut
        return defaut
    get = get or ES.http
    try:
        cf = cf or AR._coffre(args)
    except (ValueError, IndexError) as e:
        print(f"::warning::rattrapage 1105 : {e}", flush=True)
        return 0
    if cf is None:
        print("::warning::rattrapage 1105 : coffre indisponible", flush=True)
        return 0
    auj = auj or dt.date.today()
    if "--sonde" in args:
        lignes = []
        v = sonde(cf, get, ecrire=lambda t: (lignes.append(t), print(t, flush=True)), dormir=dormir, auto="--auto" in args)
        rapport = option("--rapport", None)
        if rapport:
            with open(rapport, "w", encoding="utf-8") as f:
                f.write("\n".join(lignes) + "\n")
        return 0 if v else 1
    if "--lot" in args:
        try:
            n_max, depuis, minutes = int(option("--lot", LOT)), int(option("--depuis", DEPUIS)), float(option("--minutes", MINUTES))
        except ValueError:
            print("::warning::rattrapage 1105 : --lot, --depuis et --minutes attendent des nombres", flush=True)
            return 0
        b = lot(cf, get, auj, n_max=n_max, minutes=minutes, depuis=max(2010, depuis), noms=ES.charger_noms(),
                horloge=horloge, dormir=dormir)
        if b["refus"]:
            print("::warning::rattrapage 1105 : lancer d'abord la sonde (mode sonde) — aucune composition complète "
                  "confirmée pour ces saisons", flush=True)
        texte = (f"rattrapage 1105 : {b.get('requetes', 0)} requêtes · {b['tableaux']} tableaux · "
                 f"{b['matchs_listes']} matchs listés · {b['resumes']} résumés · {b['avec_compo']} avec composition · "
                 f"{b['sans_compo']} sans · {b['illisibles']} illisibles · {b['abandonnees']} saisons sans compositions · "
                 f"{b.get('reste_a_lire', 0)} matchs encore à lire · {b['fichiers_ecrits']} fichiers écrits")
        print(texte, flush=True)
        f = option("--bilan", None)
        if f:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(texte + "\n")
        noter_lot(cf, b, auj, max(2010, depuis), auto="--auto" in args)     # 1106 : l'avancement lu par le worker
    return 0


if __name__ == "__main__":
    sys.exit(main())
