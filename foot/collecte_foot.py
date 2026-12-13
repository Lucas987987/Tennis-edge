#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/collecte_foot.py — paquet 945 : les résultats de foot (football-data.co.uk), sans aucune cote.

    python foot/collecte_foot.py --saison 2627            # saison en cours, tous les championnats suivis
    python foot/collecte_foot.py --calendrier             # matchs à venir (fixtures.csv) -> foot/brut/calendrier.json
    python foot/collecte_foot.py --graines F1_1011.csv ...  # import de fichiers déjà téléchargés (amorçage)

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
        cal = lire_calendrier(telecharger(URL_CALENDRIER))
        auj = dt.date.today().isoformat()
        cal = [c for c in cal if c[1] >= auj]
        os.makedirs(BRUT, exist_ok=True)
        with open(os.path.join(BRUT, "calendrier.json"), "w", encoding="utf-8") as f:
            json.dump({"maj": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "matchs": cal}, f,
                      ensure_ascii=False, indent=0)
        print(f"calendrier : {len(cal)} matchs à venir")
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
    saison = argv[argv.index("--saison") + 1] if "--saison" in argv else saison_en_cours()
    ko = 0
    for div in list(DIVS) + list(DIVS_DONNEES):
        try:
            lignes = [l for d, l in lire_csv(telecharger(URL_SAISON.format(s=saison, d=div)))]
            print(f"{div} {saison} : {len(lignes)} matchs", "(nouveau)" if poser(div, saison, lignes) else "")
        except Exception as e:  # noqa: BLE001
            ko += 1
            print(f"::warning::{div} {saison} : {e}")
    return 1 if ko == len(DIVS) + len(DIVS_DONNEES) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
