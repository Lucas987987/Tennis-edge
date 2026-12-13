# -*- coding: utf-8 -*-
"""Paquet 956 : foot — étude pré-enregistrée de trois améliorations (promus, terrain par équipe, repos)."""
import json
import os
import re
import sys

import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import collecte_foot as CO  # noqa: E402
import etude_ameliorations_foot as EA  # noqa: E402
import modele_foot as MO  # noqa: E402
import modele_foot_v2 as V2  # noqa: E402

JSON_P = os.path.join(R, "foot", "etude_ameliorations_foot.json")


def _doc():
    with open(JSON_P, encoding="utf-8") as f:
        return json.load(f)


def test_regle_ecrite_dans_la_docstring():
    d = EA.__doc__
    assert "RÈGLE (écrite le 13/12/2026 AVANT tout calcul" in d
    for bout in ("2011-12 → 2021-22", "2022-23 → 2025-26", "2022-24 et 2024-26", "≥ 0,001", "≥ 1 000",
                 "> 0 dans chaque", "0,005", "NON APPLICABLE", "indépendamment"):
        assert bout in d, bout
    assert (EA.GAIN_MIN, EA.N_MIN, EA.ECE_TOL) == (0.001, 1000, 0.005)
    assert _doc()["regle"] == d.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip()


def test_json_sept_championnats_un_verdict_par_piste():
    doc = _doc()
    assert doc["paquet"] == 956 and set(doc["championnats"]) == set(CO.DIVS)
    for div, v in doc["championnats"].items():
        assert set(v["pistes"]) == {"A", "B", "C"}
        for nom, p in v["pistes"].items():
            assert isinstance(p["retenue"], bool) and isinstance(p["applicable"], bool)
            if not p["applicable"]:
                assert nom == "A" and div in ("D1", "I1", "SP1") and not p["retenue"] and p["motif"]
                continue
            j = p["jugement"]
            attendu = (j["n"] >= 1000 and j["gain"] >= 0.001 and all(x > 0 for x in j["gain_moities"])
                       and j["ece_1n2_piste"] <= j["ece_1n2_production"] + 0.005)
            assert p["retenue"] == attendu, (div, nom)                      # le verdict suit la règle, rien d'autre
            assert len(j["gain_moities"]) == 2 and p["appris"]
        assert v["retenues"] == [n for n in "ABC" if v["pistes"][n]["retenue"]]
        assert v["production"]["ecart_max_rejeu_v2_sans_option"] < 1e-6
    for div in ("F1", "E0", "F2", "E1"):
        assert doc["championnats"][div]["pistes"]["A"]["applicable"]


def test_json_sans_nom_d_equipe_ni_cote():
    doc = _doc()
    txt = json.dumps({k: v for k, v in doc.items() if k != "regle"}, ensure_ascii=False)
    assert "cote" not in txt.lower() and "odds" not in txt.lower()
    for div in CO.DIVS:
        for e in MO.Championnat(CO.charger(div)).equipes:
            assert not re.search(r"(?<!\w)" + re.escape(e) + r"(?!\w)", txt), e


def test_v2_sans_option_egale_modele_de_production():
    ch = MO.Championnat(CO.charger("E0"))
    coupure, promus = MO.jour("2019-02-04"), ch.promus("1819")
    for w in (0.0, 0.5):
        a = MO.ajuster(ch, coupure, 0.0015, 4.0, 0.2, w, promus)
        b = V2.ajuster_v2(ch, coupure, 0.0015, 4.0, 0.2, w, promus)
        c = V2.ajuster_v2(ch, coupure, 0.0015, 4.0, 0.2, w, promus, priors={}, pen_terrain=0,
                          repos=([0.0, 0.0], V2.variables_repos(ch)))
        for v in (b, c):
            assert max(abs(a["att"][g] - v["att"][g]) for g in a["att"]) < 1e-6
            assert max(abs(a["def"][g] - v["def"][g]) for g in a["def"]) < 1e-6
            assert abs(a["c"] - v["c"]) < 1e-6 and abs(a["h"] - v["h"]) < 1e-6 and abs(a["rho"] - v["rho"]) < 1e-6
        dom, ext = ch.equipes[ch.dom[-1]], ch.equipes[ch.ext[-1]]
        la, lb = MO.buts_attendus(a, ch, dom, ext), V2.buts_attendus_v2(c, ch, dom, ext, [1.0, -1.0])
        assert abs(la[0] - lb[0]) < 1e-6 and abs(la[1] - lb[1]) < 1e-6


def test_options_v2():
    ch = MO.Championnat(CO.charger("E0"))
    coupure, promus = MO.jour("2019-02-04"), ch.promus("1819")
    base = V2.ajuster_v2(ch, coupure, 0.0015, 4.0, 0.2, 0.0, promus)
    # B : pénalité énorme → avantage du terrain par équipe nul, on retombe sur le modèle de base
    t = V2.ajuster_v2(ch, coupure, 0.0015, 4.0, 0.2, 0.0, promus, pen_terrain=1e9)
    assert max(abs(x) for x in t["terrain"].values()) < 1e-5 and abs(t["h"] - base["h"]) < 1e-4
    t2 = V2.ajuster_v2(ch, coupure, 0.0015, 4.0, 0.2, 0.0, promus, pen_terrain=25.0)
    assert 1e-4 < max(abs(x) for x in t2["terrain"].values()) < 0.5
    # A : l'a priori d'un promu est celui qu'on lui donne
    e = sorted(promus)[0]
    p = V2.ajuster_v2(ch, coupure, 0.0015, 4.0, 0.2, 0.0, promus, priors={e: (0.1, -0.3)})
    assert p["prior"][ch.idx[e]] == 0.1 and p["prior_def"][ch.idx[e]] == -0.3
    assert V2.priors_autre_division({"x", "y"}, {"x": (0.2, 0.4)}, 0.5, -0.1) == {"x": (0.0, 0.1)}
    # C : variables de repos (court ≤ 4 jours, long 9-30 jours, différence domicile − extérieur)
    x = V2.variables_repos_match(np.array([3.0, 7.0, 10.0, 60.0, np.nan, 3.0]),
                                 np.array([7.0, 3.0, 7.0, 7.0, 7.0, 4.0]))
    assert x.tolist() == [[1, 0], [-1, 0], [0, 1], [0, 0], [0, 0], [0, 0]]
    assert V2.variables_repos(ch).shape == (len(ch.j), 2)
    assert V2.repos_avant(ch, ch.equipes[ch.dom[-1]], int(ch.j[-1]) + 5) == 5.0
    lam, mu = np.full(4000, 1.5), np.full(4000, 1.1)
    xs = np.tile([[1.0, 0.0], [-1.0, 0.0], [0.0, 1.0], [0.0, 0.0]], (1000, 1))
    b = V2.apprendre_repos(lam, mu, lam * np.exp(0.1 * xs[:, 0]), mu * np.exp(-0.1 * xs[:, 0]), xs)
    assert abs(b[0] - 0.1) < 1e-6 and abs(b[1]) < 1e-6
