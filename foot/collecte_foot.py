#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/collecte_foot.py — paquet 945 : les résultats de foot (football-data.co.uk), sans aucune cote.

    python foot/collecte_foot.py --saison 2627            # saison en cours, tous les championnats suivis
    python foot/collecte_foot.py --calendrier             # matchs à venir (fixtures.csv) -> foot/brut/calendrier.json
    python foot/collecte_foot.py --graines F1_1011.csv ...  # import de fichiers déjà téléchargés (amorçage)
    python foot/collecte_foot.py --nouveaux               # 983 : les championnats « new leagues » (un CSV par pays)
    python foot/collecte_foot.py --arbitres-historique    # 1207 : les arbitres des saisons passées (colonne Referee)

1207 (30/12/2026, Lucas : « oui » aux arbitres) : l'ARBITRE de chaque match, quand football-data le donne (colonne
« Referee » : championnats anglais), est gardé À PART dans foot/brut/arbitres.json.gz
    {"maj": "...", "divs": {"E0": {"2526": {"AAAA-MM-JJ|domicile|extérieur": "Nom"}}}}
— le format des fichiers de championnat ne change pas. C'est une donnée connue avant le match (l'arbitre est désigné
quelques jours avant) ; elle servira à une étude des cartons avec sa propre règle. Rien n'entre dans un % de l'algo.

L'algo foot est indépendant des cotes : seules les colonnes de match sont gardées (score, mi-temps, tirs,
tirs cadrés, corners, cartons). Les colonnes de cotes de football-data ne sont jamais écrites.

Fichier par championnat : foot/brut/<DIV>.json.gz
    {"div": "F1", "maj": "...", "saisons": {"2526": [[date, heure, dom, ext, bd, be, mtd, mte,
                                                       tirs_d, tirs_e, cadres_d, cadres_e,
                                                       corners_d, corners_e, jaunes_d, jaunes_e,
                                                       rouges_d, rouges_e], ...]}}
Une valeur absente vaut None. date = AAAA-MM-JJ, heure = HH:MM ou "".
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import json
import os
import sys
import time
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
BRUT = os.path.join(ICI, "brut")

DIVS = {
    "F1": "Ligue 1",
    "E0": "Premier League",
    "D1": "Bundesliga",
    "I1": "Serie A",
    "SP1": "Liga",
    "F2": "Ligue 2",
    "E1": "Championship",
}
# 964 (Lucas : « les Coupes d'Europe ») : six championnats collectés comme DONNÉES seulement (aucune page, aucun
# pronostic publié), pour que l'algo connaisse les équipes portugaises, néerlandaises, belges, écossaises, turques et
# grecques qu'on croise en Ligue des champions et en Ligue Europa.
DIVS_DONNEES = {
    "P1": "Liga Portugal",
    "N1": "Eredivisie",
    "B1": "Pro League",
    "SC0": "Premiership écossaise",
    "T1": "Süper Lig",
    "G1": "Super League grecque",
}
# 1246 (31/12/2026, Lucas : « fais tout… il faut que ça décolle ») : quatre championnats « données » PUBLIÉS EN RODAGE
# (comme la NBA ou l'EuroLeague au lancement) — ceux où les études de production (945 modèle, 946 recalage, 954, 968
# calibration), refaites pour eux avec leurs règles écrites d'avance, laissent au moins un pronostic publiable. L'Écosse
# (SC0) n'en a aucun : elle reste une donnée. Les études de pistes (1213…1241) restent sur les 7 championnats (DIVS).
DIVS_RODAGE = {"N1": "Eredivisie", "P1": "Liga Portugal", "B1": "Pro League belge", "T1": "Süper Lig"}
ETUDIES_1246 = ("N1", "P1", "B1", "T1", "SC0")   # les études de production (945, 946, 954, 968) refaites pour eux


def publies() -> dict:
    """1246 : les championnats publiés sur le site (les 7 + ceux en rodage)."""
    return {**DIVS, **DIVS_RODAGE}


# 983 (Lucas, 14/12/2026 : « On doit avoir absolument les Coupes d'Europe ») : dix championnats de plus, toujours comme
# DONNÉES seulement (aucune page, aucun pronostic), tirés de la page « new leagues » de football-data : UN fichier par
# pays, toutes saisons confondues (https://www.football-data.co.uk/new/<CODE>.csv ; colonnes Country, League, Season,
# Date, Time, Home, Away, HG, AG, Res, puis des cotes qui ne sont JAMAIS lues ni écrites). Les championnats déjà suivis
# ne changent pas.
DIVS_NOUVEAUX = {
    "AUT": "Bundesliga autrichienne",
    "SWZ": "Super League suisse",
    "DNK": "Superliga danoise",
    "NOR": "Eliteserien",
    "SWE": "Allsvenskan",
    "POL": "Ekstraklasa",
    "ROU": "Liga 1 roumaine",
    "RUS": "Premier League russe",
    "IRL": "Premier Division irlandaise",
    "FIN": "Veikkausliiga",
}
URL_NOUVEAU = "https://www.football-data.co.uk/new/{code}.csv"
PREMIERE_SAISON = "1011"
URL_SAISON = "https://www.football-data.co.uk/mmz4281/{s}/{d}.csv"
URL_CALENDRIER = "https://www.football-data.co.uk/fixtures.csv"
COLS = ["FTHG", "FTAG", "HTHG", "HTAG", "HS", "AS", "HST", "AST", "HC", "AC", "HY", "AY", "HR", "AR"]


def saison_en_cours(jour: dt.date | None = None) -> str:
    """Saison football-data « 2627 » : elle bascule au 1er juillet."""
    j = jour or dt.date.today()
    a = j.year if j.month >= 7 else j.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"


def date_iso(txt: str) -> str | None:
    txt = (txt or "").strip()
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(txt, f).date().isoformat()
        except ValueError:
            pass
    return None


def _ent(v):
    v = (v or "").strip()
    if v == "":
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


def lire_csv(texte: str) -> list[tuple[str, list]]:
    """[(div, ligne)] — seulement les matchs joués (score connu). Aucune colonne de cote."""
    texte = texte.lstrip("﻿")
    sortie = []
    for r in csv.DictReader(io.StringIO(texte)):
        d = date_iso(r.get("Date", ""))
        dom, ext = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        vals = [_ent(r.get(c)) for c in COLS]
        if not d or not dom or not ext or vals[0] is None or vals[1] is None:
            continue
        sortie.append(((r.get("Div") or "").strip(), [d, (r.get("Time") or "").strip(), dom, ext] + vals))
    return sortie


ARBITRES = os.path.join(BRUT, "arbitres.json.gz")
DIVS_ARBITRES = ("E0", "E1")   # 1207 : football-data ne donne l'arbitre que pour les championnats anglais


def lire_arbitres(texte: str) -> dict:
    """{"date|domicile|extérieur": arbitre} des matchs joués qui ont un arbitre (colonne Referee)."""
    texte = texte.lstrip("\ufeff")
    out = {}
    for r in csv.DictReader(io.StringIO(texte)):
        d = date_iso(r.get("Date", ""))
        dom, ext = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        ref = " ".join((r.get("Referee") or "").split())
        if d and dom and ext and ref:
            out[f"{d}|{dom}|{ext}"] = ref
    return out


def charger_arbitres() -> dict:
    if not os.path.exists(ARBITRES):
        return {"maj": None, "divs": {}}
    with gzip.open(ARBITRES, "rt", encoding="utf-8") as f:
        return json.load(f)


def poser_arbitres(div: str, saison: str, A: dict) -> bool:
    """Ajoute les arbitres d'une saison (jamais d'effacement) ; True si quelque chose a changé."""
    if not A:
        return False
    doc = charger_arbitres()
    S = doc["divs"].setdefault(div, {}).setdefault(saison, {})
    avant = dict(S)
    S.update(A)
    if S == avant:
        return False
    doc["maj"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    os.makedirs(BRUT, exist_ok=True)
    tmp = ARBITRES + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, ARBITRES)
    return True


def _saison_juillet(iso: str) -> str:
    j = dt.date.fromisoformat(iso)
    a = j.year if j.month >= 7 else j.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"


def _col(r: dict, *noms):
    """La première colonne présente parmi plusieurs écritures possibles (lecture tolérante)."""
    for n in noms:
        v = r.get(n)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return ""


def lire_csv_nouveau(texte: str) -> dict:
    """983 : un fichier « new leagues » (toutes les saisons d'un pays) → {saison: [lignes au format de lire_csv]}.

    Lecture tolérante : colonnes reconnues sans tenir compte de la casse ni des espaces (Home / HomeTeam, Away /
    AwayTeam, HG / FTHG, AG / FTAG) ; toute autre colonne — les cotes en particulier — est ignorée ; une ligne sans
    date lisible, sans équipe ou sans score est écartée. Saison : la colonne Season quand elle s'écrit « 2012/2013 »
    (→ « 1213 ») ; pour un championnat joué sur l'année civile (« 2012 » : Norvège, Suède, Finlande, Irlande) ou sans
    colonne Season, la saison de la DATE du match, bascule au 1er juillet comme partout ailleurs dans l'algo foot.
    Les statistiques de match (tirs, corners, cartons) n'existent pas dans ces fichiers : elles valent None."""
    texte = (texte or "").lstrip("\ufeff")
    saisons: dict = {}
    vus = set()
    for brut in csv.DictReader(io.StringIO(texte)):
        r = {str(k).strip().lower(): v for k, v in brut.items() if k is not None}
        d = date_iso(_col(r, "date"))
        dom, ext = _col(r, "home", "hometeam"), _col(r, "away", "awayteam")
        x, y = _ent(_col(r, "hg", "fthg")), _ent(_col(r, "ag", "ftag"))
        if not d or not dom or not ext or x is None or y is None or x < 0 or y < 0:
            continue
        s = _col(r, "season").replace("-", "/")
        if "/" in s and len(s.split("/")[0]) == 4 and s.split("/")[0].isdigit():
            a = int(s.split("/")[0])
            saison = f"{a % 100:02d}{(a + 1) % 100:02d}"
        else:
            saison = _saison_juillet(d)
        if (d, dom, ext) in vus:
            continue
        vus.add((d, dom, ext))
        heure = _col(r, "time")
        saisons.setdefault(saison, []).append([d, heure if ":" in heure else "", dom, ext, x, y] + [None] * 12)
    return saisons


def collecter_nouveaux(codes=None, journal=print) -> int:
    """983 : télécharge chaque fichier « new leagues » et range ses saisons dans foot/brut/<CODE>.json.gz (résultats
    seuls). Renvoie le nombre de championnats lus ; un fichier absent ou illisible n'arrête rien."""
    lus = 0
    for code in (codes or DIVS_NOUVEAUX):
        try:
            saisons = lire_csv_nouveau(telecharger_nouveau(code))
        except Exception as e:  # noqa: BLE001
            journal(f"::warning::{code} (new leagues) : {e}")
            continue
        if not saisons:
            journal(f"::warning::{code} (new leagues) : aucun match lisible (colonnes changées ?)")
            continue
        n = sum(1 for s, lignes in sorted(saisons.items()) if poser(code, s, lignes))
        lus += 1
        journal(f"{code} {DIVS_NOUVEAUX.get(code, '')} : {sum(len(v) for v in saisons.values())} matchs, "
                f"{len(saisons)} saisons ({n} écrites)")
    return lus


def telecharger_nouveau(code: str) -> str:
    return telecharger(URL_NOUVEAU.format(code=code))


def lire_calendrier(texte: str, divs=DIVS) -> list[list]:
    """[div, date, heure, dom, ext] des matchs à venir des championnats suivis (sans cotes)."""
    texte = texte.lstrip("﻿")
    out = []
    for r in csv.DictReader(io.StringIO(texte)):
        div = (r.get("Div") or "").strip()
        d = date_iso(r.get("Date", ""))
        dom, ext = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        if div in divs and d and dom and ext:
            out.append([div, d, (r.get("Time") or "").strip(), dom, ext])
    out.sort(key=lambda x: (x[1], x[2], x[0]))
    return out


def chemin(div: str) -> str:
    return os.path.join(BRUT, f"{div}.json.gz")


def charger(div: str) -> dict:
    p = chemin(div)
    if not os.path.exists(p):
        return {"div": div, "maj": None, "saisons": {}}
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def ecrire(doc: dict) -> None:
    os.makedirs(BRUT, exist_ok=True)
    doc["saisons"] = {s: sorted(v, key=lambda x: (x[0], x[1], x[2])) for s, v in sorted(doc["saisons"].items())}
    tmp = chemin(doc["div"]) + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, chemin(doc["div"]))


def poser(div: str, saison: str, lignes: list[list]) -> bool:
    """Remplace une saison ; refuse de remplacer par moins de matchs (fichier tronqué)."""
    doc = charger(div)
    avant = doc["saisons"].get(saison, [])
    if len(lignes) < len(avant):
        print(f"  {div} {saison} : {len(lignes)} < {len(avant)} déjà connus — ignoré")
        return False
    if lignes == avant:
        return False
    doc["saisons"][saison] = lignes
    doc["maj"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(doc)
    return True


def telecharger(url: str, essais: int = 3) -> str:
    err = None
    for i in range(essais):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (gamesetalgo)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8-sig", errors="replace")
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url} : {err}")


def main(argv: list[str]) -> int:
    if "--graines" in argv:
        fichiers = argv[argv.index("--graines") + 1:]
        for f in fichiers:
            base = os.path.basename(f).split(".")[0]
            div, saison = base.split("_")[0], base.split("_")[1][:4]
            op = gzip.open if f.endswith(".gz") else open
            with op(f, "rt", encoding="utf-8-sig", errors="replace") as h:
                lignes = [l for d, l in lire_csv(h.read())]
            print(f"{div} {saison} : {len(lignes)} matchs", "(écrit)" if poser(div, saison, lignes) else "")
        return 0
    if "--calendrier" in argv:
        cal = lire_calendrier(telecharger(URL_CALENDRIER), publies())   # 1246 : + les championnats en rodage
        auj = dt.date.today().isoformat()
        cal = [c for c in cal if c[1] >= auj]
        os.makedirs(BRUT, exist_ok=True)
        with open(os.path.join(BRUT, "calendrier.json"), "w", encoding="utf-8") as f:
            json.dump({"maj": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "matchs": cal}, f,
                      ensure_ascii=False, indent=0)
        print(f"calendrier : {len(cal)} matchs à venir")
        return 0
    if "--nouveaux" in argv:                            # 983 : un fichier par pays, toutes saisons (historique et en cours)
        lus = collecter_nouveaux()
        print(f"championnats « new leagues » : {lus}/{len(DIVS_NOUVEAUX)} lus")
        if "--historique" not in argv:
            return 0
    if "--historique" in argv:                          # 964 : les saisons manquantes des championnats « données »
        cur, n = saison_en_cours(), 0
        a = int(PREMIERE_SAISON[:2])
        saisons = []
        while True:
            sn = f"{a % 100:02d}{(a + 1) % 100:02d}"
            saisons.append(sn)
            if sn == cur:
                break
            a += 1
        for div in DIVS_DONNEES:
            deja = charger(div)["saisons"]
            for sn in saisons:
                if sn in deja and sn != cur:
                    continue
                try:
                    lignes = [l for d, l in lire_csv(telecharger(URL_SAISON.format(s=sn, d=div)))]
                    if lignes and poser(div, sn, lignes):
                        n += 1
                except Exception as e:  # noqa: BLE001
                    print(f"::warning::{div} {sn} : {e}")
        print(f"historique des championnats « données » : {n} saisons ajoutées")
        return 0
    if "--arbitres-historique" in argv:                 # 1207 : les arbitres des saisons passées, une fois
        cur, n, a = saison_en_cours(), 0, int(PREMIERE_SAISON[:2])
        deja = charger_arbitres()["divs"]
        while True:
            sn = f"{a % 100:02d}{(a + 1) % 100:02d}"
            for div in DIVS_ARBITRES:
                if sn in (deja.get(div) or {}) and sn != cur:
                    continue
                try:
                    if poser_arbitres(div, sn, lire_arbitres(telecharger(URL_SAISON.format(s=sn, d=div)))):
                        n += 1
                except Exception as e:  # noqa: BLE001
                    print(f"::warning::arbitres {div} {sn} : {e}")
            if sn == cur:
                break
            a += 1
        print(f"arbitres : {n} saisons ajoutées ou complétées")
        return 0
    saison = argv[argv.index("--saison") + 1] if "--saison" in argv else saison_en_cours()
    ko = 0
    for div in list(DIVS) + list(DIVS_DONNEES):
        try:
            texte = telecharger(URL_SAISON.format(s=saison, d=div))
            lignes = [l for d, l in lire_csv(texte)]
            print(f"{div} {saison} : {len(lignes)} matchs", "(nouveau)" if poser(div, saison, lignes) else "")
            if div in DIVS_ARBITRES:                    # 1207 : l'arbitre, à part (jamais bloquant)
                try:
                    poser_arbitres(div, saison, lire_arbitres(texte))
                except Exception as e:  # noqa: BLE001
                    print(f"::warning::arbitres {div} : {type(e).__name__}")
        except Exception as e:  # noqa: BLE001
            ko += 1
            print(f"::warning::{div} {saison} : {e}")
    return 1 if ko == len(DIVS) + len(DIVS_DONNEES) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
