# -*- coding: utf-8 -*-
"""Paquet 954 : nouveaux pronostics foot (double chance, une équipe marque, mi-temps, corners, cartons)."""
import json
import os
import sys

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOOT = os.path.join(RACINE, "foot")
sys.path.insert(0, FOOT)

import modele_foot as MO  # noqa: E402
import nouveaux_foot as NF  # noqa: E402
import collecte_foot as CO  # noqa: E402

DIVS = ("F1", "E0", "D1", "I1", "SP1", "F2", "E1")


def _json():
    with open(os.path.join(FOOT, "etude_nouveaux_foot.json"), encoding="utf-8") as f:
        return json.load(f)


def test_regle_dans_la_docstring():
    src = open(os.path.join(FOOT, "etude_nouveaux_foot.py"), encoding="utf-8").read()
    doc = src.split('"""', 2)[1]
    assert "RÈGLE (écrite le 13/12/2026 AVANT tout calcul" in doc
    for morceau in ("2011-12 → 2021-22", "2022-23 → 2025-26", "≥ 0,001", "≥ 1 000 matchs", "chaque moitié",
                    "ECE du naïf + 0,01", "3 ans précédant chaque lundi", "exclu"):
        assert morceau in doc, morceau
    assert _json()["regle"].startswith("(écrite le 13/12/2026 AVANT tout calcul")


def test_json_sept_championnats_un_verdict_par_pronostic():
    d = _json()
    assert d["paquet"] == 954
    assert set(d["championnats"]) == set(DIVS) | set(CO.ETUDIES_1246)   # 1246
    pronos = d["pronostics"]
    assert len(pronos) == 18
    for div in DIVS:
        c = d["championnats"][div]
        assert set(c["pronostics"]) == set(pronos)
        for cle, r in c["pronostics"].items():
            assert isinstance(r["publiable"], bool)
            attendu = (r["n"] >= 1000 and r["gain"] >= 0.001 and all(x > 0 for x in r["gain_moities"])
                       and r["ece_modele"] <= r["ece_naif"] + 0.01)
            assert r["publiable"] == attendu, (div, cle)
            assert r["exclus"] >= 0 and len(r["gain_moities"]) == 2
        assert c["publiables"] == [p for p in pronos if c["pronostics"][p]["publiable"]]
        par = c["parametres"]
        assert 0.3 < par["mi_temps"]["kappa"] < 0.6 and -0.25 <= par["mi_temps"]["rho"] <= 0.25
        for fam in ("corners", "cartons"):
            assert par[fam]["xi"] > 0 and par[fam]["pen"] > 0
            assert par[fam]["r"] is None or par[fam]["r"] > 0
        assert set(c["matchs_sans_donnee"]) == {"mi_temps", "corners", "cartons"}


def test_json_sans_equipe_ni_mot_interdit():
    texte = open(os.path.join(FOOT, "etude_nouveaux_foot.json"), encoding="utf-8").read().lower()
    for mot in ("cote", "marché", "pinnacle", "value"):
        assert mot not in texte, mot
    import collecte_foot as CO
    chemin = os.path.join(CO.BRUT, "F1.json.gz")
    if os.path.exists(chemin):
        doc = CO.charger("F1")
        noms = {m[2] for ms in doc["saisons"].values() for m in ms}
        for nom in noms:
            if len(nom) >= 5:
                assert nom.lower() not in texte, nom


def test_depuis_grille_coherent():
    for lam, mu, rho in ((1.6, 1.1, -0.05), (0.7, 2.4, 0.03), (2.9, 0.4, -0.1)):
        g = MO.grille(lam, mu, rho)
        m = MO.marches(g)
        d = NF.depuis_grille(g)
        assert all(0.0 <= v <= 1.0 for v in d.values())
        assert abs(d["1N"] - (m["1"] + m["N"])) < 1e-9
        assert abs(d["N2"] - (m["N"] + m["2"])) < 1e-9
        assert abs(d["12"] - (m["1"] + m["2"])) < 1e-9
        assert abs(d["1N"] + d["N2"] + d["12"] - 2.0) < 1e-9
        assert abs(d["dom_marque"] + d["ext_sans_encaisser"] - 1.0) < 1e-9
        assert abs(d["ext_marque"] + d["dom_sans_encaisser"] - 1.0) < 1e-9
        assert abs(d["plus0.5"] - m["plus"][0.5]) < 1e-9
        assert abs(d["plus0.5"] + d["moins0.5"] - 1.0) < 1e-12
        # les deux marquent = dom marque + ext marque − (au moins un but)
        assert abs(d["dom_marque"] + d["ext_marque"] - d["plus0.5"] - m["btts"]) < 1e-9
    r = NF.depuis_grille(MO.grille(1.5, 1.2, 0.0), {"1": 0.5, "N": 0.3, "2": 0.2})
    assert abs(r["1N"] - 0.8) < 1e-12 and abs(r["N2"] - 0.5) < 1e-12 and abs(r["12"] - 0.7) < 1e-12


def test_mi_temps():
    h = NF.mi_temps(1.6, 1.1, 0.45, -0.04)
    assert abs(h["1"] + h["N"] + h["2"] - 1.0) < 1e-9
    assert 0 < h["plus"][1.5] < h["plus"][0.5] < 1
    assert h["1"] > h["2"]
    complet = MO.marches(MO.grille(1.6, 1.1, -0.04))
    assert h["N"] > complet["N"] and h["plus"][0.5] < complet["plus"][0.5]
    assert abs(h["attendu_dom"] - 0.72) < 1e-9


def test_comptes_proprietes():
    for r, s in ((None, None), (60.0, 15.0)):
        d = NF.predire_comptes(5.8, 4.3, r=r, s=s, seuils=NF.SEUILS_CORNERS)
        assert abs(d["dom"] + d["egal"] + d["ext"] - 1.0) < 1e-9
        assert 1 > d["plus"][8.5] > d["plus"][9.5] > d["plus"][10.5] > 0
        assert d["dom"] > d["ext"]
        haut = NF.predire_comptes(7.0, 4.3, r=r, s=s, seuils=NF.SEUILS_CORNERS)
        assert haut["plus"][9.5] > d["plus"][9.5] and haut["dom"] > d["dom"]
        miroir = NF.predire_comptes(4.3, 5.8, r=r, s=s, seuils=NF.SEUILS_CORNERS)
        assert abs(miroir["ext"] - d["dom"]) < 1e-9
    p = NF.loi_total(4.2)
    assert abs(p.sum() - 1) < 1e-12 and abs((p * np.arange(len(p))).sum() - 4.2) < 1e-6
    q = NF.loi_total(4.2, 20.0)
    k = np.arange(len(q))
    assert abs((q * k).sum() - 4.2) < 1e-6
    assert (q * (k - 4.2) ** 2).sum() > (p * (k - 4.2) ** 2).sum()      # binomiale négative : plus dispersée
    c = NF.predire_comptes(2.2, 2.0, seuils=NF.SEUILS_CARTONS)
    assert set(c["plus"]) == {3.5, 4.5, 5.5}


def test_ajustement_retrouve_les_forces():
    rng = np.random.default_rng(954)
    noms = [f"E{i}" for i in range(8)]
    att = dict(zip(noms, np.linspace(0.4, -0.4, 8)))
    jours, dom, ext, cd, ce = [], [], [], [], []
    j0 = MO.jour("2024-08-01")
    for tour in range(12):
        for a in noms:
            for b in noms:
                if a != b:
                    jours.append(j0 + tour * 7)
                    dom.append(a)
                    ext.append(b)
                    cd.append(rng.poisson(np.exp(1.6 + 0.1 + att[a])))
                    ce.append(rng.poisson(np.exp(1.6 + att[b])))
    cc = NF.Comptes.tableaux(jours, dom, ext, cd, ce)
    par = NF.ajuster_comptes(cc, j0 + 100, 0.0015, 5.0)
    assert par is not None and par["h"] > 0
    assert par["att"][cc.idx["E0"]] > par["att"][cc.idx["E7"]] + 0.4
    lam_fort, _ = NF.taux(par, cc, "E0", "E7")
    lam_faible, _ = NF.taux(par, cc, "E7", "E0")
    assert lam_fort > lam_faible
    assert NF.ajuster_comptes(cc, j0 + 1, 0.0015, 5.0) is None          # historique trop court
    pr = NF.pronostics_comptes(cc, j0 + 100, [("E0", "E7"), ("E7", "Inconnu")], {"xi": 0.0015, "pen": 5.0,
                                                                                 "r": None, "s": None})
    assert len(pr) == 2 and pr[0]["dom"] > pr[0]["ext"]


def test_parametres_geles_lisibles():
    p = NF.parametres("E0")
    assert {"mi_temps", "corners", "cartons", "publiables"} <= set(p)
    assert set(NF.parametres()) == set(DIVS) | set(CO.ETUDIES_1246)   # 1246
