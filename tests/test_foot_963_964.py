# -*- coding: utf-8 -*-
"""Paquets 963-964 : foot — bilan en direct de la mi-temps, des corners et des cartons ; championnats « données »
et historique des Coupes d'Europe (ESPN)."""
import datetime as dt
import gzip
import json
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import collecte_foot as CO  # noqa: E402
import espn_foot as ES  # noqa: E402
import previsions_foot as PV  # noqa: E402


def test_bilan_direct_details():
    v = {"div": "E0", "date": "2026-12-14", "debut": "2026-12-14T15:00Z", "dom": "A", "ext": "B",
         "p": {"1n2": {"1": .5, "N": .3, "2": .2}, "mt_1n2": {"1": .4, "N": .4, "2": .2}, "mt_plus0.5": .7,
               "corners_plus9.5": .6, "corners_le_plus": {"1": .6, "N": .1, "2": .3}, "jaunes_plus3.5": .4, "12": .7}}
    s = PV.suivre({"E0:2026-12-14:A:B": dict(v)}, [], "2026-12-15T00:00Z", {"E0:2026-12-14:A:B": [2, 1]}, {})
    b = PV.bilan_direct(s)["E0"]
    assert set(b["marches"]) == {"12"}                                   # sans détails : seulement ce que le score juge
    det = {"E0:2026-12-14:A:B": {"mt": [1, 0], "corners": [7, 4], "jaunes": [1, 2]}}
    s = PV.suivre(s, [], "2026-12-15T00:00Z", {"E0:2026-12-14:A:B": [2, 1]}, det)
    assert s["E0:2026-12-14:A:B"]["details"] == det["E0:2026-12-14:A:B"]
    b = PV.bilan_direct(s)["E0"]["marches"]
    assert b["mt_1n2"]["vu_juste"] == 100.0 and b["mt_plus0.5"]["vu_juste"] == 100.0     # MT 1-0, favori MT « 1 » (égalité 1/N : le 1)
    assert b["corners_plus9.5"]["vu_juste"] == 100.0 and b["corners_le_plus"]["vu_juste"] == 100.0
    assert b["jaunes_plus3.5"]["vu_juste"] == 100.0                      # 3 jaunes, 40 % de plus de 3,5 : vu juste
    assert PV.issue_suivi("corners_plus10.5", {"score": [0, 0]}) is None


def test_details_lus_dans_football_data():
    d = PV.details()
    k = next(iter(d))
    assert set(d[k]) <= {"mt", "corners", "jaunes"} and all(len(x) == 2 for x in d[k].values())


def test_historique_des_championnats_donnees(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    monkeypatch.setattr(CO, "saison_en_cours", lambda jour=None: "1112")
    vus = []
    csv = ("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,HTHG,HTAG,HS,AS,HST,AST,HC,AC,HY,AY,HR,AR,B365H\n"
           "P1,14/08/2011,Benfica,Porto,1,1,0,0,10,9,4,3,5,6,2,2,0,0,2.1\n")
    monkeypatch.setattr(CO, "telecharger", lambda url: vus.append(url) or csv)
    assert CO.main(["--historique"]) == 0
    assert len(vus) == 2 * len(CO.DIVS_DONNEES)                          # 1011 et 1112, pour chaque championnat
    assert CO.charger("P1")["saisons"]["1011"][0][2:6] == ["Benfica", "Porto", 1, 1]
    vus.clear()
    CO.main(["--historique"])
    assert len(vus) == len(CO.DIVS_DONNEES)                              # ensuite : seulement la saison en cours
    assert set(CO.DIVS_DONNEES).isdisjoint(CO.DIVS)                      # jamais publiés


def test_coupes_d_europe_espn(tmp_path, monkeypatch):
    monkeypatch.setattr(ES, "F_COUPES", str(tmp_path / "coupes.json.gz"))
    tab = {"events": [{"id": "9", "competitions": [{"date": "2012-02-14T19:45Z", "status": {"type": {"state": "post", "completed": True}},
            "competitors": [{"homeAway": "home", "score": "2", "team": {"displayName": "Benfica"}},
                            {"homeAway": "away", "score": "1", "team": {"displayName": "Paris Saint-Germain"}}]}]}]}
    urls = []
    get = lambda u: urls.append(u) or tab
    auj = dt.date(2013, 1, 1)
    assert ES.coupes(get, auj, "x") == 0
    doc = ES.charger_coupes()
    assert doc["matchs"]["CL"]["9"] == ["2012-02-14T19:45Z", "Benfica", "Paris Saint-Germain", 2, 1, "post"]
    assert all("fra.coupe_de_france" not in u for u in urls)
    n1 = len(urls)
    assert n1 <= 3 * (ES.PAQUETS_COUPES + 1)                             # par tranches, budget borné
    ES.coupes(get, auj, "x")
    assert len(urls) - n1 <= n1                                          # la reprise continue où elle s'était arrêtée


def test_noms_manquants(tmp_path, monkeypatch):
    monkeypatch.setattr(ES, "F_NOMS", str(tmp_path / "noms.json"))
    json.dump({div: {"x": "x"} for div in ES.LIGUES}, open(tmp_path / "noms.json", "w"))
    vus = []
    ES.main(["--noms", "--manquants"], get=lambda u: vus.append(u) or None)
    # 989 : sur le serveur, foot/brut contient aussi les championnats ajoutés (983, 987) : ils sont « manquants » eux aussi
    ok = set(ES.LIGUES_DONNEES.values()) | set(getattr(ES, "LIGUES_NOUVELLES", {}).values()) | set(getattr(ES, "LIGUES_ESPN", {}).values())
    ok |= {x for v in getattr(ES, "ALTERNATIVES", {}).values() for x in v}
    assert vus and all(any(f"/soccer/{s}/" in u for s in ok) for u in vus)
    assert not any(f"/soccer/{s}/" in u for s in ES.LIGUES.values() for u in vus)          # les 7 publiés ont déjà leurs noms


def test_workflow_964():
    y = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    assert "collecte_foot.py --historique" in y and "espn_foot.py --coupes" in y and "--noms --manquants" in y
    assert y.index("--coupes") < y.index("name: Publier les résultats")
