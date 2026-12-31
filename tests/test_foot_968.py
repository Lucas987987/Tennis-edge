# -*- coding: utf-8 -*-
"""Paquet 968 : foot — test de calibration « compatible avec un modèle bien calibré » et étude qui l'applique."""
import json
import os
import sys

import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import calibration_foot as CA  # noqa: E402
import etude_calibration_foot as EK  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_nouveaux_foot as NV  # noqa: E402
import collecte_foot as CO  # noqa: E402

DIVS = ["F1", "E0", "D1", "I1", "SP1", "F2", "E1"]


def _binaire(n=1500, graine=1):
    rng = np.random.default_rng(graine)
    p = rng.beta(4, 4, n)
    return p, rng.random(n) < p


def _trois(n=1500, graine=2):
    rng = np.random.default_rng(graine)
    p = rng.dirichlet([4, 2.5, 3], n)
    u = rng.random(n)
    return p, (u >= p[:, 0]).astype(int) + (u >= p[:, 0] + p[:, 1])


def _pousser(p, k):
    """% poussés vers 0 / 1 (modèle trop sûr de lui si k > 1, trop prudent si k < 1)."""
    if p.ndim == 1:
        return p ** k / (p ** k + (1 - p) ** k)
    q = p ** k
    return q / q.sum(axis=1, keepdims=True)


def test_modele_bien_calibre_passe():
    for p, o in (_binaire(), _trois()):
        t = CA.tester(p, o)
        assert t["ok"] and t["ece_ok"] and t["pente_ok"], t
        assert t["ece"] <= t["seuil_q95"] and 0.01 < t["seuil_q95"] < 0.05     # le bruit seul donne 0,01-0,02 d'ECE
        assert t["pente_ic95"][0] <= 1 <= t["pente_ic95"][1] and 0.8 < t["pente"] < 1.25
    # taux de refus à tort proche de 5 %, pas davantage
    refus = sum(not CA.tester(*_binaire(800, g), tirages=400)["ok"] for g in range(100, 220))
    assert refus <= 16, refus


def test_modele_trop_sur_de_lui_refuse():
    for p, o in (_binaire(), _trois()):
        t = CA.tester(_pousser(p, 2.0), o)
        assert not t["ok"] and not t["ece_ok"] and not t["pente_ok"], t
        assert t["pente"] < 0.8 and t["pente_ic95"][1] < 1 and t["ece"] > t["seuil_q95"]
        prudent = CA.tester(_pousser(p, 0.5), o)                               # trop prudent : refusé aussi
        assert not prudent["ok"] and prudent["pente"] > 1.25
    # l'ancien contrôle, lui, aurait refusé un modèle bien calibré : naïf constant → ECE quasi nulle
    p, o = _binaire()
    assert CA.ece(np.full(len(p), o.mean()), o) < 1e-9 < CA.ece(p, o)


def test_fonctions_pures_et_identiques_aux_etudes():
    p, o = _binaire()
    p3, o3 = _trois()
    assert abs(CA.ece(p, o) - NV.ece(p, o)) < 1e-12 and abs(CA.ece(p3, o3) - NV.ece(p3, o3)) < 1e-12
    lignes = [{"s": "2223", "p": {"1": a, "N": b, "2": c, "btts": x, "plus": {2.5: 1 - x}},
               "nv": {"1": 0.45, "N": 0.25, "2": 0.3, "btts": 0.5, 2.5: 0.5},
               "r": "1N2"[k], "tot": 3 if y else 2, "btts": bool(y)}
              for (a, b, c), k, x, y in zip(p3.tolist(), o3.tolist(), p.tolist(), o.tolist())]
    for cle in ("1n2", "btts", "plus2.5"):
        assert abs(CA.ece(*CA.depuis_lignes(lignes, cle)) - E5.ece(lignes, cle)) < 1e-12
        assert abs(CA.ece(*CA.depuis_lignes(lignes, cle, naif=True)) - E5.ece(lignes, cle, naif=True)) < 1e-12
    assert CA.tester(p, o) == CA.tester(p, o)                                  # graine fixe : même résultat
    sim = CA.ece_simulees(p3)
    assert sim.shape == (CA.B_TIRAGES,) and abs(float(np.quantile(sim, 0.95)) - CA.test_ece(p3, o3)["seuil_q95"]) < 1e-12
    assert CA.B_TIRAGES == 2000 and CA.GRAINE == 968 and CA.QUANTILE == 0.95
    assert CA.PENTE_MIN == 0.8 and CA.PENTE_MAX == 1.25
    cst = CA.pente(np.full(50, 0.4), np.arange(50) % 2 == 0)
    assert cst["pente"] is None and cst["ok"]


def test_verdict_ancien_et_nouveau():
    p, o = _binaire(2400)
    sais = ["2223", "2324", "2425", "2526"] * 600
    naif = np.full(len(p), 0.5)
    r = EK.juger(p, naif, o, sais)
    assert r["log_loss_ok"] and r["calibration_ok"] and r["publiable"] and r["refus"] == []
    assert r["publiable_ancien"] == (r["ece_modele"] <= r["ece_naif"] + 0.01)
    s = EK.juger(_pousser(p, 2.0), naif, o, sais)
    assert not s["publiable"] and "pente" in s["refus"] and "ECE au-dessus du seuil" in s["refus"]
    court = EK.juger(p[:800], naif[:800], o[:800], sais[:800])                 # moins de 1 000 matchs : log loss refusée
    assert not court["log_loss_ok"] and not court["publiable"] and "log loss" in court["refus"]


def test_regle_dans_la_docstring():
    d = EK.__doc__
    for bout in ("RÈGLE", "14/12/2026", "AVANT tout calcul", "TRANSPARENCE",
                 "APRÈS avoir vu les verdicts des études 945, 946 et 954", "le critère de log loss ne change pas",
                 "sans aucune\nexception", "2022-23 → 2025-26", "gain ≥ 0,001 sur le naïf, sur ≥ 1 000 matchs jugés",
                 "gain > 0 dans chaque\n   moitié", "REMPLACÉ", "2 000 fois", "graine\n      fixe 968",
                 "quantile 95 %", "0,8 ≤ pente ≤ 1,25", "TOUS les pronostics de l'étude 954",
                 "publiables_945_946", "publiables_954"):
        assert bout in d, bout
    c = CA.__doc__
    for bout in ("14/12/2026", "AVANT tout calcul", "B = 2 000", "graine fixe 968", "quantile 95 %",
                 "0,8 ≤ b ≤ 1,25", "A ET B"):
        assert bout in c, bout
    for doc in (d, c):
        for mot in ("cote", "marché", "pinnacle", "value"):
            assert mot not in doc.lower(), mot


def test_json_de_l_etude():
    def lire(nom):
        with open(os.path.join(R, "foot", nom), encoding="utf-8") as f:
            return json.load(f)

    doc = lire("etude_calibration_foot.json")
    assert doc["paquet"] == 968 and list(doc["championnats"]) == DIVS + list(CO.ETUDIES_1246)   # 1246 : + les 5 étudiés pour le rodage
    assert "14/12/2026" in doc["regle"] and "APRÈS avoir vu" in doc["transparence"]
    e946, e954 = lire("etude_recalage_foot.json")["championnats"], lire("etude_nouveaux_foot.json")["championnats"]
    for div in DIVS:
        v = doc["championnats"][div]
        assert set(v["pronostics_945_946"]) == set(E5.MARCHES) and set(v["pronostics_954"]) == set(NV.PRONOSTICS)
        assert v["ancien_verdict_conforme"] == {"946": True, "954": True}      # l'ancien verdict est bien retrouvé
        assert v["anciens_publiables_945_946"] == e946[div]["publiables"]
        assert v["anciens_publiables_954"] == e954[div]["publiables"]
        for groupe, liste, ordre in (("pronostics_945_946", "publiables_945_946", E5.MARCHES),
                                     ("pronostics_954", "publiables_954", NV.PRONOSTICS)):
            assert v[liste] == [c for c in ordre if v[groupe][c]["publiable"]]
            assert doc[liste][div] == v[liste]
            for c, r in v[groupe].items():
                for k in ("publiable_ancien", "publiable", "gain", "gain_moities", "ece_modele", "seuil_q95",
                          "pente", "pente_ic95", "refus"):
                    assert k in r, (div, c, k)
                ll = r["n"] >= 1000 and r["gain"] >= 0.001 and all(g > 0 for g in r["gain_moities"])
                assert r["log_loss_ok"] == ll and r["publiable"] == (ll and r["ece_ok"] and r["pente_ok"])
                ancien = (e946 if groupe == "pronostics_945_946" else e954)[div]
                source = ancien["publication"][c] if groupe == "pronostics_945_946" else ancien["pronostics"][c]
                # log loss inchangée (à l'arrondi près des paramètres de recalage écrits dans le résultat 946)
                assert abs(r["gain"] - source["gain"]) <= 2e-5 and abs(r["ece_modele"] - source["ece_modele"]) <= 6e-4
    assert "1n2" in doc["publiables_945_946"]["I1"]                            # l'exemple de la règle : Serie A 1N2
    txt = json.dumps(doc, ensure_ascii=False).lower()
    for mot in ("cote", "marché", "pinnacle", "value"):
        assert mot not in txt, mot
