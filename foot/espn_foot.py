#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/espn_foot.py — paquet 953 : résultats rapides, calendrier long et direct du foot (ESPN, public, gratuit).

    python foot/espn_foot.py --sonde        # lecture seule : ce qu'ESPN renvoie pour chaque championnat et coupe
    python foot/espn_foot.py --noms         # table des noms ESPN → football-data (foot/brut/noms_espn.json)
    python foot/espn_foot.py --rapides      # résultats des 10 derniers jours (foot/brut/rapides.json)
    python foot/espn_foot.py --calendrier   # matchs des 21 prochains jours (foot/brut/calendrier_espn.json)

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

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d1}-{d2}&limit=500"
LIGUES = {"F1": "fra.1", "E0": "eng.1", "D1": "ger.1", "I1": "ita.1", "SP1": "esp.1", "F2": "fra.2", "E1": "eng.2"}
COUPES = {"CL": "uefa.champions", "EL": "uefa.europa", "CDF": "fra.coupe_de_france"}   # sonde seulement (paquet 953)
UA = {"User-Agent": "Mozilla/5.0 (GameSetAlgo foot ; lecture seule)", "Accept": "application/json"}
F_NOMS = os.path.join(CO.BRUT, "noms_espn.json")
F_RAPIDES = os.path.join(CO.BRUT, "rapides.json")
F_CAL = os.path.join(CO.BRUT, "calendrier_espn.json")
JOURS_RAPIDES, JOURS_CAL = 10, 21


def http(url: str, essais: int = 3) -> dict | None:
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
        except Exception:  # noqa: BLE001
            pass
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
    return out


LONDRES = zoneinfo.ZoneInfo("Europe/London")


def jour_londres(debut: str) -> str:
    t = dt.datetime.fromisoformat(debut.replace("Z", "+00:00"))
    return t.astimezone(LONDRES).date().isoformat()


def evenements(slug: str, d1: dt.date, d2: dt.date, get=http, pas: int = 30) -> list[dict]:
    out, d = [], d1
    while d <= d2:
        f = min(d2, d + dt.timedelta(days=pas - 1))
        out += lire(get(BASE.format(slug=slug, d1=f"{d:%Y%m%d}", d2=f"{f:%Y%m%d}")))
        d = f + dt.timedelta(days=1)
    vus, uniq = set(), []
    for e in out:
        if e["id"] not in vus:
            vus.add(e["id"])
            uniq.append(e)
    return uniq


def apprendre_noms(ev: list[dict], lignes_fd: list) -> dict:
    """Couples de noms ESPN → football-data, appris sur les matchs joués présents des deux côtés."""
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
    table = {}
    for n, c in votes.items():
        (fd, k), = c.most_common(1)
        if k >= 2 and k == sum(c.values()):
            table[n] = fd
    # un nom football-data ne doit venir que d'un seul nom ESPN
    inverse = collections.Counter(table.values())
    return {n: fd for n, fd in table.items() if inverse[fd] == 1}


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


def main(argv: list[str], get=http) -> int:
    auj = dt.date.today()
    maj = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    if "--sonde" in argv:
        for code, slug in {**LIGUES, **COUPES}.items():
            ev = evenements(slug, auj - dt.timedelta(days=7), auj + dt.timedelta(days=14), get)
            etats = collections.Counter(e["etat"] for e in ev)
            ex = ev[0] if ev else {}
            print(f"{code:4} {slug:22} {len(ev):3} matchs {dict(etats)} ex. {ex.get('dom')} – {ex.get('ext')} "
                  f"{ex.get('debut')} {ex.get('sd')}-{ex.get('se')}", flush=True)
        return 0
    if "--noms" in argv:
        noms = charger_noms()
        cur = CO.saison_en_cours(auj)
        debut = dt.date(2000 + int(cur[:2]), 7, 1)
        for div, slug in LIGUES.items():
            lignes = CO.charger(div)["saisons"].get(cur, [])
            ev = evenements(slug, debut, auj, get)
            t = apprendre_noms(ev, lignes)
            if len(t) >= len(noms.get(div, {})) or not noms.get(div):
                noms[div] = {**noms.get(div, {}), **t}
            equipes = {r[2] for r in lignes} | {r[3] for r in lignes}
            print(f"{div} : {len(t)} noms appris ({len(set(t.values()) & equipes)}/{len(equipes)} équipes)", flush=True)
        ecrire(F_NOMS, noms)
        return 0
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
