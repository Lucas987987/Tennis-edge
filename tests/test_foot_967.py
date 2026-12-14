# -*- coding: utf-8 -*-
"""Paquet 967 : la table des noms ESPN → football-data apprise aussi sur l'historique (Coupes d'Europe)."""
import collections
import datetime as dt
import json
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))
import collecte_foot as CO  # noqa: E402
import espn_foot as ES  # noqa: E402


def test_table_historique():
    v = {"Manchester United": collections.Counter({"Man United": 9, "Man City": 1}),
         "Rare FC": collections.Counter({"Rare": 2}), "A": collections.Counter({"X": 5}), "B": collections.Counter({"X": 4})}
    assert ES.table_historique(v) == {"Manchester United": "Man United"}       # ≥ 3 votes, 90 %, nom unique


def test_noms_historique_par_tranches(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    monkeypatch.setattr(ES, "F_NOMS", str(tmp_path / "noms.json"))
    monkeypatch.setattr(ES, "F_NOMS_HIST", str(tmp_path / "hist.json"))
    monkeypatch.setattr(ES, "LIGUES", {"E0": "eng.1"})
    monkeypatch.setattr(ES, "LIGUES_DONNEES", {})
    monkeypatch.setattr(ES, "NOMS_PAQUETS", 2)
    lignes = [[f"2011-07-{j:02d}", "", "Man United", "Chelsea", 1, 0] + [None] * 12 for j in (5, 12, 19)]
    CO.ecrire({"div": "E0", "maj": None, "saisons": {"1112": lignes}})

    def get(url):
        evs = [{"id": str(j), "competitions": [{"date": f"2011-07-{j:02d}T15:00Z", "status": {"type": {"state": "post", "completed": True}},
                "competitors": [{"homeAway": "home", "score": "1", "team": {"displayName": "Manchester United"}},
                                {"homeAway": "away", "score": "0", "team": {"displayName": "Chelsea"}}]}]} for j in (5, 12, 19)]
        return {"events": evs} if "20110701" in url else {"events": []}
    json.dump({"E0": {"Chelsea": "Chelsea"}}, open(tmp_path / "noms.json", "w"))
    ES.noms_historique(get, dt.date(2011, 12, 1))
    etat = json.load(open(tmp_path / "hist.json"))
    assert etat["jusqua"]["E0"] == "2011-08-30"                                    # 2 tranches de 30 jours par passage
    noms = json.load(open(tmp_path / "noms.json"))
    assert noms["E0"] == {"Manchester United": "Man United", "Chelsea": "Chelsea"}  # complétée, l'actuelle gardée


def test_workflow_967():
    y = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    assert "espn_foot.py --noms-historique" in y


def test_972_plage_refusee_puis_mois_puis_jour():
    """972 : la sonde a montré qu'une plage de dates est refusée (400) ; on essaie le mois, puis jour par jour."""
    ev = lambda j: {"events": [{"id": str(j), "competitions": [{"date": f"2026-12-{j:02d}T20:00Z", "status": {"type": {"state": "post", "completed": True}},
                    "competitors": [{"homeAway": "home", "score": "1", "team": {"displayName": "A"}}, {"homeAway": "away", "score": "0", "team": {"displayName": "B"}}]}]}]}
    # 1. le mois passe : une requête par mois, filtrée sur les dates demandées
    vus = []
    def get_mois(u):
        vus.append(u)
        if "-" in u.split("dates=")[-1]:
            return None
        return {"events": ev(3)["events"] + ev(20)["events"]} if u.endswith("202612") else None
    ES.reinitialiser()
    r = ES.evenements("fra.1", dt.date(2026, 12, 1), dt.date(2026, 12, 10), get_mois)
    assert [e["id"] for e in r] == ["3"] and ES.FORMAT == {"plage": False, "mois": True} and len(vus) == 2
    r = ES.evenements("fra.1", dt.date(2026, 12, 11), dt.date(2026, 12, 25), get_mois)
    assert [e["id"] for e in r] == ["20"] and len(vus) == 2                # ni la plage ni le mois déjà lu (976 : mémoire)
    # 2. le mois est refusé aussi : jour par jour
    vus.clear()
    def get_jour(u):
        vus.append(u)
        q = u.split("dates=")[-1]
        return ev(int(q[-2:])) if len(q) == 8 else None
    ES.reinitialiser()
    r = ES.evenements("fra.1", dt.date(2026, 12, 1), dt.date(2026, 12, 3), get_jour)
    assert [e["id"] for e in r] == ["1", "2", "3"] and ES.FORMAT == {"plage": False, "mois": False}
    assert len(vus) == 2 + 3


def test_974_mois_plafonne_jour_par_jour():
    """974 : une réponse au mois de 100 matchs ou plus est sans doute coupée → ce mois est relu jour par jour."""
    def ev(i, j):
        return {"id": str(i), "competitions": [{"date": f"2026-12-{j:02d}T20:00Z", "status": {"type": {"state": "post", "completed": True}},
                "competitors": [{"homeAway": "home", "score": "1", "team": {"displayName": "A"}}, {"homeAway": "away", "score": "0", "team": {"displayName": "B"}}]}]}
    vus = []
    def get(u):
        vus.append(u)
        q = u.split("dates=")[-1]
        if "-" in q:
            return None
        if len(q) == 6:
            return {"events": [ev(i, 1 + i % 28) for i in range(100)]}
        return {"events": [ev(1000 + int(q[-2:]), int(q[-2:]))]}
    ES.reinitialiser()
    r = ES.evenements("eng.2", dt.date(2026, 12, 1), dt.date(2026, 12, 3), get)
    assert sorted(e["id"] for e in r) == ["1001", "1002", "1003"] and ES.FORMAT["mois"] is True
    assert sum(len(u.split("dates=")[-1]) == 8 for u in vus) == 3


def test_976_coupes_lues_au_mois_et_reprise(tmp_path, monkeypatch):
    """976 : coupes() demandait une plage de dates, refusée par ESPN (400) → l'historique restait vide alors que la date
    de reprise avançait. Il passe maintenant par evenements() (mois, sinon jour) et un ancien fichier est relu en entier."""
    import gzip
    monkeypatch.setattr(ES, "F_COUPES", str(tmp_path / "coupes.json.gz"))
    with gzip.open(ES.F_COUPES, "wt", encoding="utf-8") as f:            # état laissé par 964-975 : tout « lu », rien dedans
        json.dump({"maj": None, "jusqua": {"CL": "2026-11-10", "EL": "2026-11-10", "ECL": "2026-11-10"}, "matchs": {}}, f)
    def ev(i, jour):
        return {"id": str(i), "competitions": [{"date": f"{jour}T19:45Z", "status": {"type": {"state": "post", "completed": True}},
                "competitors": [{"homeAway": "home", "score": "2", "team": {"displayName": "A"}}, {"homeAway": "away", "score": "1", "team": {"displayName": "B"}}]}]}
    urls = []
    def get(u):
        urls.append(u)
        q = u.split("dates=")[-1] if "dates=" in u else ""
        if "-" in q or len(q) != 6:
            return None
        return {"events": [ev(int(q), f"{q[:4]}-{q[4:]}-15")]} if "uefa.champions" in u else {"events": []}
    monkeypatch.setattr(ES, "TOUT", {"oui": True})
    assert ES.coupes(get, dt.date(2013, 1, 1), "x") == 0
    doc = ES.charger_coupes()
    assert doc["v"] == 976 and "201202" in doc["matchs"]["CL"] and "201111" in doc["matchs"]["CL"]
    mois = [u for u in urls if len(u.split("dates=")[-1]) == 6]
    assert len(mois) == len(set(mois))                                    # chaque mois lu une seule fois
    assert doc["jusqua"]["CL"] >= "2012-12-01"


def test_976_etude_coupes_complete_l_historique():
    y = open(os.path.join(R, ".github", "workflows", "foot_etude_coupes.yml"), encoding="utf-8").read()
    assert "espn_foot.py --coupes --tout" in y and "espn_foot.py --noms-historique --tout" in y
    assert "collecte_foot.py --historique" in y and "group: foot-quotidien" in y
    assert "git add -- foot/etude_coupes_foot.json foot/brut" in y and "if: always()" in y
    assert y.index("--coupes --tout") < y.index("etude_coupes_foot.py $OPTION")
