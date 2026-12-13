# -*- coding: utf-8 -*-
"""Paquet 966 : foot — étude des Coupes d'Europe (coupes jugées séparément, niveau par championnat)."""
import datetime as dt
import json
import os
import re
import sys

import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import coupes_foot as CF  # noqa: E402
import etude_coupes_foot as EC  # noqa: E402
import modele_foot as MO  # noqa: E402

SAISONS = ["1011", "1112", "1213", "1314", "1415"]
ECART = 0.5                                             # le championnat ZZ est nettement plus fort que E0


def _monde():
    """Deux championnats fictifs (E0 = référence, ZZ plus fort) et une coupe fictive « CF »."""
    rng = np.random.default_rng(966)
    forces, docs = {}, {}
    for div, pre in (("E0", "Alpha"), ("ZZ", "Zeta")):
        eq = [f"{pre} {k:02d}" for k in range(10)]
        a, d = rng.normal(0, 0.3, 10), rng.normal(0, 0.3, 10)
        a, d = a - a.mean(), d - d.mean()
        forces[div] = {e: (a[k], d[k]) for k, e in enumerate(eq)}
        saisons = {}
        for s in SAISONS:
            j0, lignes, t = dt.date(2000 + int(s[:2]), 8, 14), [], 0
            for i in range(10):
                for j in range(10):
                    if i != j:
                        jour = j0 + dt.timedelta(days=(t % 36) * 7 + 5)
                        t += 1
                        x = rng.poisson(np.exp(0.1 + 0.25 + a[i] - d[j]))
                        y = rng.poisson(np.exp(0.1 + a[j] - d[i]))
                        lignes.append([jour.isoformat(), "", eq[i], eq[j], int(x), int(y)] + [None] * 12)
            saisons[s] = lignes
        docs[div] = {"div": div, "saisons": saisons}
    # coupe : noms « ESPN » (accent, FC, tiret) ; E0 passe par la table des noms, ZZ par le nom normalisé
    espn = {"E0": {e: f"Club {e}" for e in forces["E0"]},
            "ZZ": {e: "FC " + e.replace("Zeta", "Zéta").replace(" ", "-") for e in forces["ZZ"]}}
    table = {"E0": {v: k for k, v in espn["E0"].items()}}
    matchs, n = {}, 0
    for s in SAISONS[1:]:
        j0 = dt.date(2000 + int(s[:2]), 9, 15)
        for k in range(360):
            jour = j0 + dt.timedelta(days=(k % 30) * 7 + 1)
            de, ze = rng.choice(list(forces["E0"])), rng.choice(list(forces["ZZ"]))
            (ae, dde), (az, dz) = forces["E0"][de], forces["ZZ"][ze]
            az, dz = az + ECART, dz + ECART
            if k % 2:
                x, y = rng.poisson(np.exp(0.05 + 0.2 + ae - dz)), rng.poisson(np.exp(0.05 + az - dde))
                dom, ext = espn["E0"][de], espn["ZZ"][ze]
            else:
                x, y = rng.poisson(np.exp(0.05 + 0.2 + az - dde)), rng.poisson(np.exp(0.05 + ae - dz))
                dom, ext = espn["ZZ"][ze], espn["E0"][de]
            n += 1
            matchs[str(n)] = [f"{jour.isoformat()}T19:00Z", dom, ext, int(x), int(y), "post"]
    matchs["a"] = ["2013-10-01T19:00Z", espn["E0"]["Alpha 01"], espn["ZZ"]["Zeta 01"], None, None, "annule"]
    matchs["b"] = ["2013-10-01T19:00Z", espn["E0"]["Alpha 01"], espn["ZZ"]["Zeta 01"], 9, 9, "annule"]
    matchs["c"] = ["2013-10-01T19:00Z", espn["E0"]["Alpha 01"], espn["ZZ"]["Zeta 01"], None, None, "pre"]
    matchs["d"] = ["2014-10-07T19:00Z", espn["E0"]["Alpha 01"], "Inconnu Total", 1, 0, "post"]
    return docs, table, {"jusqua": {}, "matchs": {"CF": matchs}}


_MEMO = {}


def _etude():
    if not _MEMO:
        docs, table, coupes = _monde()
        chs = {d: MO.Championnat(doc) for d, doc in docs.items()}
        reg = {d: dict(EC.REGLAGE_DONNEES) for d in chs}
        _MEMO["r"] = EC.etudier(chs, reg, table, coupes, coupes={"CF": "Coupe fictive"}, herite={"C2": "CF"},
                                apprentissage=SAISONS[1:4], jugement=SAISONS[4:], moities=(["1415"], ["1415"]),
                                n_min=200, naif_secours="CF")
        _MEMO["chs"] = chs
    return _MEMO["r"], _MEMO["chs"]


def test_niveau_retrouve_dans_le_bon_sens():
    r, _ = _etude()
    p = r["parametres"]
    assert p["decalages"]["E0"] == {"att": 0.0, "def": 0.0, "n": p["decalages"]["E0"]["n"]}     # référence = 0
    z = p["decalages"]["ZZ"]
    assert 0.25 < z["att"] < 0.75 and 0.25 < z["def"] < 0.75, z       # ZZ nettement plus fort (vrai écart 0,5)
    assert p["coupes"]["CF"]["h"] > 0.05 and -0.25 <= p["rho"] <= 0.15
    assert p["coupes"]["C2"]["herite_de"] == "CF" and p["coupes"]["C2"]["c"] == p["coupes"]["CF"]["c"]
    assert p["n"] == 3 * 360                                          # apprentissage : 3 saisons, annulés exclus


def test_jugement_couverture_et_json_propre():
    r, _ = _etude()
    c = r["coupes"]["CF"]
    cv = c["couverture"]["1415"]
    assert cv == {"joues": 361, "reconnus": 360, "juges": 360, "taux": round(360 / 361, 4)}   # « Inconnu Total » écarté
    assert c["couverture_jugement"]["juges"] == 360 and c["sans_reference_naive"] == 0
    assert set(c["pronostics"]) == {"1n2", "plus2.5", "btts"}
    un = c["pronostics"]["1n2"]
    assert un["n"] == 360 and un["gain"] > 0.02 and "1n2" in c["publiables"]       # le modèle bat nettement le naïf
    assert c["publiables"] == [k for k in EC.PRONOSTICS if c["pronostics"][k]["publiable"]]
    txt = json.dumps(r, ensure_ascii=False).lower()
    for mot in ("cote", "marché", "pinnacle", "value", "alpha", "zeta", "zéta"):
        assert mot not in txt, mot
    # seuil : avec 500 matchs exigés, 360 ne suffisent pas
    assert EC.N_MIN == 500 and EC.GAIN_MIN == 0.001 and not hasattr(EC, "ECE_MARGE")
    # 968 : la calibration est jugée par le test de calibration_foot, plus par « ECE ≤ naïf + 0,01 »
    for k in ("seuil_q95", "ece_ok", "pente", "pente_ic95", "pente_ok", "calibration_ok"):
        assert k in un, k
    assert un["ece_ok"] == (un["ece_modele"] <= un["seuil_q95"]) or abs(un["ece_modele"] - un["seuil_q95"]) < 1e-4
    for k in EC.PRONOSTICS:
        pr = c["pronostics"][k]
        assert pr["publiable"] == bool(pr["n"] >= 200 and pr["gain"] >= 0.001
                                       and all(g > 0 for g in pr["gain_moities"]) and pr["calibration_ok"])


def test_prediction_production():
    r, chs = _etude()
    p = r["parametres"]
    f, par = CF.forces_centrees(chs["E0"], MO.jour("2014-10-06"), EC.REGLAGE_DONNEES, "1415")
    g, _ = CF.forces_centrees(chs["ZZ"], MO.jour("2014-10-06"), EC.REGLAGE_DONNEES, "1415", init=None)
    assert len(f) == 10 and abs(sum(v[0] for v in f.values())) < 1e-9 and abs(sum(v[1] for v in f.values())) < 1e-9
    moyen_e, moyen_z = ("E0", 0.0, 0.0), ("ZZ", 0.0, 0.0)
    a = CF.predire(p, "CF", moyen_z, moyen_e)
    b = CF.predire(p, "CF", moyen_e, moyen_z)
    assert abs(a["1"] + a["N"] + a["2"] - 1) < 1e-9
    assert a["1"] > 0.6 and b["2"] > b["1"]                 # l'équipe moyenne du championnat fort est favorite partout
    assert CF.forces_centrees(chs["E0"], MO.jour("2010-08-20"), EC.REGLAGE_DONNEES, "1011") == (None, None)
    assert CF.saison_du("2026-06-30") == "2526" and CF.saison_du("2026-07-01") == "2627"


def test_reconnaissance_des_noms():
    assert CF.normaliser("Atlético-Nord F.C.") == "atletico nord"
    assert CF.normaliser("AFC Rivière") == "riviere" and CF.normaliser("SC Mont-Blanc") == "mont blanc"
    eq = {"A1": {"Atletico Nord", "Riviere", "Olympique Val", "Olympique Vau"}, "B1": {"Mont Blanc", "Port Sud"}}
    assert CF.reconnaitre("Atlético Nord", {}, eq) == ("A1", "Atletico Nord")            # accent
    assert CF.reconnaitre("FC Rivière", {}, eq) == ("A1", "Riviere")                     # « FC »
    assert CF.reconnaitre("SC Mont-Blanc", {}, eq) == ("B1", "Mont Blanc")               # tiret, autre championnat
    assert CF.reconnaitre("Olympique Vat", {}, eq) is None                               # deux candidats proches : refus
    assert CF.reconnaitre("Olympique", {}, eq) is None and CF.reconnaitre("Tout Autre", {}, eq) is None
    assert CF.reconnaitre("", {}, eq) is None
    table = {"Z9": {"Les Portuaires": "Port Sud", "Vieux Club": "Disparu"}}
    assert CF.reconnaitre("Les Portuaires", table, eq) == ("B1", "Port Sud")             # la table d'abord, tous championnats
    assert CF.reconnaitre("Vieux Club", table, eq) is None                               # connu mais absent cette saison


def test_matchs_exclus_et_reglages():
    _, _, coupes = _monde()
    ms = EC.matchs_joues(coupes, ["CF"])
    assert len(ms) == 4 * 360 + 1 and all(m["x"] is not None for m in ms)                # annulés / sans score exclus
    reg = EC.reglages_geles(json.load(open(os.path.join(R, "foot", "etude_modele_foot.json"), encoding="utf-8")))
    assert set(reg) == set(EC.CO.DIVS) | set(EC.CO.DIVS_DONNEES)
    assert reg["P1"] == {"xi": 0.0015, "pen": 4.0, "delta": 0.2, "w": 0.0} and reg["E0"]["w"] == 0.5 and reg["F1"]["w"] == 0.0
    assert EC.APPRENTISSAGE[0] == "1112" and EC.APPRENTISSAGE[-1] == "2021"
    assert EC.JUGEMENT == ["2122", "2223", "2324", "2425", "2526"]
    assert EC.MOITIES == (["2122", "2223"], ["2324", "2425", "2526"]) and EC.HERITE == {"ECL": "EL"}
    vide = {d: MO.Championnat({"saisons": {}}) for d in ("E0", "P1")}
    bloquants, _ = EC.manques(vide, {}, {"jusqua": {"CL": "2026-11-13", "EL": "2020-01-01"}})
    assert len(bloquants) == 5                                                           # EL, ECL, noms, 2 championnats


def test_regle_dans_la_docstring():
    d = EC.__doc__
    for bout in ("RÈGLE", "13/12/2026", "le niveau des coupes est différent, on doit les séparer ; on baisse le seuil",
                 "SÉPARÉMENT", "Ligue des champions (CL)", "Ligue Europa (EL)", "Conference League (ECL)",
                 "ξ = 0,0015, pen = 4", "δ = 0,2, w = 0", "référence Premier League = 0",
                 "elle prend les c et h de la Ligue Europa", "2011-12 → 2020-21", "Jugement UNIQUE : 2021-22 → 2025-26",
                 "2021-23 et 2023-26", "3 ans précédant chaque lundi", "≥ 0,001 sur ≥ 500 matchs jugés",
                 "gain > 0 dans chaque moitié", "taux de couverture", "foot/calibration_foot.py",
                 "quantile 95 %", "2 000 tirages", "graine fixe 968", "entre 0,8 et 1,25",
                 "modifié le 14/12/2026", "AVANT tout calcul sur données réelles",
                 "difflib ratio ≥ 0,85 et 0,1 d'avance sur la deuxième", "annule"):
        assert bout in d, bout
    regle = d.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].lower()
    for mot in ("cote", "marché", "pinnacle", "value"):
        assert mot not in regle, mot
    assert "ratio ≥ 0,85" in CF.__doc__ and "0,1 d'avance" in CF.__doc__


def test_workflow():
    p = os.path.join(R, ".github", "workflows", "foot_etude_coupes.yml")
    t = open(p, encoding="utf-8").read()
    noms = re.findall(r"^\s*(?:- )?name:(.*)$", t, flags=re.M)
    assert len(noms) >= 4 and noms[0].strip().startswith("Foot - ")
    for n in noms:
        assert ": " not in n.strip() and not n.strip().endswith(":"), n
    assert "workflow_dispatch" in t and "schedule" not in t and "cron" not in t and "push:" not in t
    assert "contents: write" in t and "/foot/" in t and "python-version: '3.11'" in t
    assert "pip install --quiet numpy" in t and "python foot/etude_coupes_foot.py" in t
    assert "GITHUB_STEP_SUMMARY" in t and "git add -- foot/etude_coupes_foot.json" in t
    assert "for i in 1 2 3 4 5 6; do" in t and "git push origin HEAD:main" in t and "git reset -q --hard origin/main" in t
