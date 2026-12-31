# -*- coding: utf-8 -*-
"""Paquets 945-947 : l'algo foot (résultats sans cotes, modèle qui apprend, études, prévisions privées)."""
import datetime as dt
import json
import os
import re
import sys

import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import collecte_foot as CO  # noqa: E402
import modele_foot as MO  # noqa: E402

CSV = ("﻿Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,HS,AS,HST,AST,HF,AF,HC,AC,HY,AY,HR,AR,"
       "B365H,B365D,B365A,PSH,PSD,PSA\n"
       "F1,15/08/2026,20:45,Lens,Lyon,2,1,H,1,0,H,12,9,5,3,10,11,6,2,1,2,0,0,2.1,3.4,3.5,2.15,3.45,3.6\n"
       "F1,16/08/26,,Nice,Brest,,,,,,,,,,,,,,,,,,,1.9,3.5,4.0,1.95,3.6,4.1\n")


def test_lecture_sans_cotes():
    L = CO.lire_csv(CSV)
    assert len(L) == 1                                  # le match sans score est ignoré
    div, l = L[0]
    assert div == "F1" and l[:4] == ["2026-08-15", "20:45", "Lens", "Lyon"]
    assert l[4:8] == [2, 1, 1, 0] and l[10:12] == [5, 3]
    assert len(l) == 18                                 # aucune colonne de cote gardée
    assert 2.1 not in l and 3.45 not in l


def test_calendrier_et_saison():
    cal = CO.lire_calendrier(CSV.replace("F1,16/08/26", "F1,16/08/2026"))
    assert ["F1", "2026-08-16", "", "Nice", "Brest"] in cal
    assert all(len(c) == 5 for c in cal)
    assert CO.saison_en_cours(dt.date(2026, 12, 13)) == "2627"
    assert CO.saison_en_cours(dt.date(2027, 6, 30)) == "2627"
    assert CO.saison_en_cours(dt.date(2027, 7, 1)) == "2728"


def test_graines_presentes():
    for div in CO.DIVS:
        doc = CO.charger(div)
        assert len(doc["saisons"]) >= 16, div
        assert all(len(m) == 18 for s in doc["saisons"].values() for m in s)


def test_grille_et_marches():
    g = MO.grille(1.6, 1.1, -0.08)
    assert abs(g.sum() - 1) < 1e-9
    m = MO.marches(g)
    assert abs(m["1"] + m["N"] + m["2"] - 1) < 1e-9
    assert m["1"] > m["2"]
    assert 1 > m["plus"][1.5] > m["plus"][2.5] > m["plus"][3.5] > 0
    assert 0 < m["btts"] < 1 and len(m["scores"]) == 6


def _ligue_fictive():
    rng = np.random.default_rng(1)
    forces = {"Fort": 0.5, "Moyen": 0.0, "Faible": -0.5, "Autre": 0.0}
    eq = list(forces)
    ms = {"2425": [], "2526": []}
    j = dt.date(2024, 8, 10)
    for s in ms:
        for k in range(150):
            a, b = rng.choice(eq, 2, replace=False)
            lam = np.exp(0.25 + 0.2 + forces[a] - (-forces[b]) * 0.5)
            mu = np.exp(0.25 + forces[b] - (-forces[a]) * 0.5)
            x, y = int(rng.poisson(lam)), int(rng.poisson(mu))
            ms[s].append([(j + dt.timedelta(days=2 * k + (365 if s == "2526" else 0))).isoformat(), "", a, b,
                          x, y, 0, 0, 10, 10, x + 2, y + 2, 5, 5, 1, 1, 0, 0])
    return MO.Championnat({"div": "XX", "saisons": ms})


def test_ajustement_apprend_les_forces():
    ch = _ligue_fictive()
    par = MO.ajuster(ch, dt.date(2026, 1, 1).toordinal(), 0.003, 1.0, 0.2, 0.0, set())
    a = {ch.equipes[g]: v for g, v in par["att"].items()}
    assert a["Fort"] > a["Moyen"] > a["Faible"]
    assert -0.25 <= par["rho"] <= 0.15
    lam, mu = MO.buts_attendus(par, ch, "Fort", "Faible")
    assert lam > mu
    parC = MO.ajuster(ch, dt.date(2026, 1, 1).toordinal(), 0.003, 1.0, 0.2, 0.5, set())
    assert parC["conv"] is not None and 0 < parC["conv"] < 1


def test_promus():
    ch = _ligue_fictive()
    assert ch.promus("2526") == set()
    assert ch.promus("2526", {"Fort", "Nouveau"}) == {"Nouveau"}


def test_etudes_regle_et_resultats():
    for nom, paquet in (("etude_modele_foot", 945), ("etude_recalage_foot", 946)):
        src = open(os.path.join(R, "foot", nom + ".py"), encoding="utf-8").read()
        assert "RÈGLE (écrite le 13/12/2026 AVANT" in src
        d = json.load(open(os.path.join(R, "foot", nom + ".json"), encoding="utf-8"))
        # 1246 : + les 5 championnats étudiés pour la publication en rodage (COMPORTEMENT VOULU CHANGÉ)
        assert d["paquet"] == paquet and set(d["championnats"]) == set(CO.DIVS) | set(CO.ETUDIES_1246)
        txt = json.dumps(d, ensure_ascii=False).lower()
        for mot in ("pinnacle", "b365", "psh", "avgh"):
            assert mot not in txt, (nom, mot)
    d = json.load(open(os.path.join(R, "foot", "etude_recalage_foot.json"), encoding="utf-8"))
    for div, v in d["championnats"].items():
        for c in v["publiables"]:
            r = v["publication"][c]
            assert r["n"] >= 1000 and r["gain"] >= 0.001 and all(x > 0 for x in r["gain_moities"])


def test_previsions_seulement_les_marches_publiables():
    import previsions_foot as PV
    regs = PV.reglages()
    cal = [["F1", "2099-01-02", "21:00", "Lens", "Lyon"], ["I1", "2099-01-02", "20:45", "Inter", "Milan"]]
    for div in ("F1", "I1"):
        for m in PV.predire_div(div, regs[div], cal, dt.date(2098, 12, 30)):
            assert set(m["p"]) == set(regs[div]["publiables"])
            assert ("scores" in m) == ("1n2" in regs[div]["publiables"])
    src = open(os.path.join(R, "foot", "previsions_foot.py"), encoding="utf-8").read()
    assert "prive/foot/suivi.json" in src and "site/algo/foot.json" in src   # 949 : publié (Plus, compte, libre)


def test_aucune_cote_lue_par_le_modele():
    for f in ("modele_foot.py", "previsions_foot.py", "collecte_foot.py"):
        src = open(os.path.join(R, "foot", f), encoding="utf-8").read()
        assert not re.search(r"B365|PSH|Pinnacle|MaxH|AvgH", src), f


def test_workflow_foot():
    y = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    assert "foot/collecte_foot.py --calendrier" in y and "foot/previsions_foot.py" in y
    assert "pip install --quiet numpy" in y and "scipy" not in y.split("Dépendances")[1].split("\n")[1] and "exit 1" in y
    for l in y.splitlines():
        m = re.match(r"^\s*(?:-\s+)?name:\s+(.*)$", l)
        if m:
            assert ": " not in m.group(1).split(" #")[0], l


def test_948_sans_scipy():
    """948 : le test « Appliquer un paquet » n'installe pas scipy — l'algo foot n'utilise que numpy."""
    for f in os.listdir(os.path.join(R, "foot")):
        if f.endswith(".py"):
            src = open(os.path.join(R, "foot", f), encoding="utf-8").read()
            assert not re.search(r"^\s*(from|import) scipy", src, re.M), f
