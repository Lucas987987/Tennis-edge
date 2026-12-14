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
MEMO_MOIS: dict = {}                                 # 976 : un mois lu une seule fois par passage (tranches de 30 jours à cheval)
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
F_COUPES = os.path.join(CO.BRUT, "coupes.json.gz")
DEBUT_COUPES = dt.date(2011, 7, 1)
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
    return out


LONDRES = zoneinfo.ZoneInfo("Europe/London")


def jour_londres(debut: str) -> str:
    t = dt.datetime.fromisoformat(debut.replace("Z", "+00:00"))
    return t.astimezone(LONDRES).date().isoformat()


def reinitialiser() -> None:
    FORMAT["plage"], FORMAT["mois"] = None, None
    MEMO_MOIS.clear()
    SLUGS_VUS.clear()


def _compter(get):
    def g(url):
        REQUETES["n"] += 1
        return get(url)
    return g


def evenements(slug: str, d1: dt.date, d2: dt.date, get=http, pas: int = 30) -> list[dict]:
    out, d = [], d1
    get = _compter(get)
    while d <= d2:
        f = min(d2, d + dt.timedelta(days=pas - 1))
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
                FORMAT["mois"] = mois_ok
                if mois_ok:
                    a, b = d.isoformat(), f.isoformat()
                    out += [e for e in lus if a <= e["debut"][:10] <= b or a <= jour_londres(e["debut"]) <= b]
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
    for div, slug in {**LIGUES, **LIGUES_DONNEES}.items():
        lignes = [r for s in CO.charger(div)["saisons"].values() for r in s]
        if not lignes or not slug_ok(slug, get):          # 983 : code ESPN à confirmer refusé → rien n'est lu
            continue
        d = dt.date.fromisoformat(etat["jusqua"].get(div) or "2011-07-01")
        vd = {n: collections.Counter(c) for n, c in etat["votes"].get(div, {}).items()}
        while d < auj - dt.timedelta(days=1) and budget > 0 and REQUETES["n"] - depart < (BUDGET_TOUT if TOUT["oui"] else BUDGET_REQUETES):
            f = min(d + dt.timedelta(days=29), auj - dt.timedelta(days=1))
            proches = [r for r in lignes if (d - dt.timedelta(days=1)).isoformat() <= r[0] <= (f + dt.timedelta(days=1)).isoformat()]
            if proches:
                for n, c in votes_noms(evenements(slug, d, f, get), proches).items():
                    vd.setdefault(n, collections.Counter()).update(c)
            d = f + dt.timedelta(days=1)
            budget -= 1
        etat["jusqua"][div] = d.isoformat()
        etat["votes"][div] = {n: dict(c) for n, c in vd.items()}
    ecrire(F_NOMS_HIST, etat)
    noms = charger_noms()
    for div, v in etat["votes"].items():
        t = table_historique({n: collections.Counter(c) for n, c in v.items()})
        actuel = noms.get(div, {})
        deja = set(actuel.values())
        noms[div] = {**{n: fd for n, fd in t.items() if fd not in deja}, **actuel}
    ecrire(F_NOMS, noms)
    fini = sum(1 for div in {**LIGUES, **LIGUES_DONNEES} if etat["jusqua"].get(div, "") >= (auj - dt.timedelta(days=1)).isoformat())
    print(f"noms historiques : {fini}/{len(LIGUES) + len(LIGUES_DONNEES)} championnats lus jusqu'à hier ; "
          f"{sum(len(v) for v in noms.values())} noms dans la table")
    return 0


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
    domicile ESPN, extérieur ESPN, buts dom, buts ext, état]}}}. Les noms restent ceux d'ESPN (table des noms à part)."""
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
        fins.append((max(d, auj - dt.timedelta(days=30)), auj + dt.timedelta(days=21)))
        for d1, d2 in fins:
            for e in evenements(slug, d1, d2, get):           # 976 : la plage seule était refusée (HTTP 400) → rien n'était lu
                mm[e["id"]] = [e["debut"], e["dom"], e["ext"], e["sd"], e["se"], "annule" if e["annule"] else e["etat"]]
        doc["jusqua"][code] = min(d, auj - dt.timedelta(days=30)).isoformat()
        print(f"{code} : {len(mm)} matchs connus (historique lu jusqu'au {doc['jusqua'][code]})", flush=True)
    doc["maj"] = maj
    tmp = F_COUPES + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, F_COUPES)
    return 0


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
            if not slug_ok(slug, get):
                continue
            lignes = CO.charger(div)["saisons"].get(cur, [])
            ev = evenements(slug, debut, auj, get)
            t = apprendre_noms(ev, lignes)
            if len(t) >= len(noms.get(div, {})) or not noms.get(div):
                noms[div] = {**noms.get(div, {}), **t}
            equipes = {r[2] for r in lignes} | {r[3] for r in lignes}
            print(f"{div} : {len(t)} noms appris ({len(set(t.values()) & equipes)}/{len(equipes)} équipes)", flush=True)
        ecrire(F_NOMS, noms)
        return 0
    if "--coupes" in argv:
        return coupes(get, auj, maj)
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
