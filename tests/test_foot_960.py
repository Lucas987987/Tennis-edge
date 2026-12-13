# -*- coding: utf-8 -*-
"""Paquet 960 : foot — note de fiabilité mesurée (v2), étude pré-enregistrée et fonction de production."""
import json
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import collecte_foot as CO  # noqa: E402
import etude_fiabilite_foot as EF  # noqa: E402
import fiabilite_foot as FI  # noqa: E402

JSON_P = os.path.join(R, "foot", "etude_fiabilite_foot.json")
INTERDITS = ("cote", "marché", "pinnacle", "value")


def _doc():
    with open(JSON_P, encoding="utf-8") as f:
        return json.load(f)


def _faux_params(retenue=True):
    lignes = []
    for i in range(600):                       # favoris à 65 % qui gagnent 75 % du temps : écart de 10 points
        lignes.append({"v": 0.65, "sens": "1", "ok": i % 4 != 0, "joues_min": 10, "promu": False})
    for i in range(600):                       # favoris à 45 % qui gagnent 45 % du temps : aucun écart
        lignes.append({"v": 0.45, "sens": "1", "ok": i % 20 < 9, "joues_min": 10, "promu": False})
    return {"gel": {"pente": 4.0}, "championnats": {"XX": {"retenue": retenue, "principal": "1n2",
                                                            "table": FI.construire_table(lignes)}}}


def test_regle_ecrite_avant_calcul():
    d = EF.__doc__
    assert "RÈGLE (écrite le 13/12/2026 AVANT tout calcul" in d
    for bout in ("2011-12 → 2021-22", "2022-23 → 2025-26", "2022-24 et 2024-26", "K = 250", "1 000", "300 par tiers",
                 "≥ 1,0 point", "+ 1,0 point", "> 0 dans chaque moitié", "indépendamment", "ARMES ÉGALES", "960"):
        assert bout in d, bout
    assert (EF.N_MIN, EF.N_TIERS_MIN, EF.SEP_MIN, EF.AVANCE_MIN, EF.GRAINE) == (1000, 300, 1.0, 1.0, 960)
    assert (FI.K_LISSAGE, FI.PENTE, FI.JOUES_DEBUT, FI.BORNES_TRANCHES) == (250.0, 4.0, 6, (40, 50, 60, 70))
    doc = _doc()
    assert doc["regle"] == d.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip()
    assert doc["gel"] == {"k_lissage": 250.0, "pente": 4.0, "bornes_tranches": [40, 50, 60, 70], "joues_debut": 6}


def test_json_sept_championnats_verdict_coherent():
    doc = _doc()
    assert doc["paquet"] == 960 and set(doc["championnats"]) == set(CO.DIVS)
    for div, c in doc["championnats"].items():
        j = c["jugement"]
        v2, v1 = j["v2"], j["v1_armes_egales"]
        assert c["n_jugement"] >= 1000 and v2["n_tiers"] == c["n_jugement"] // 3
        attendu = (c["n_jugement"] >= 1000 and v2["n_tiers"] >= 300 and v2["separation"] >= 1.0
                   and v2["separation"] >= v1["separation"] + 1.0 and all(x > 0 for x in v2["separation_moities"]))
        assert c["retenue"] is bool(attendu), div
        assert c["retenue"] is all(c["conditions"][k] for k in c["conditions"])
        assert abs(v2["separation"] - (v2["ecart_tiers_bas"] - v2["ecart_tiers_haut"])) < 0.02
        assert len(v2["separation_moities"]) == 2
        assert j["v1_publiee_pour_information"] is not None
        assert c["table"]["n"] == c["n_apprentissage"] > 3000
        for cle, (n, e) in c["table"]["cases"].items():
            assert n >= 1 and abs(e) < 0.2, (div, cle)          # lissé : jamais d'écart de petite case
    assert doc["retenues"] == [d for d, c in doc["championnats"].items() if c["retenue"]]
    assert doc["championnats"]["I1"]["principal"] == "plus1.5"
    assert all(c["principal"] == "1n2" for d, c in doc["championnats"].items() if d != "I1")


def test_lissage_pas_de_petite_case():
    base = [{"v": 0.55, "sens": "1", "ok": i % 20 < 11, "joues_min": 10, "promu": False} for i in range(1000)]
    rares = [{"v": 0.55, "sens": "2", "ok": False, "joues_min": 2, "promu": True} for _ in range(5)]
    t = FI.construire_table(base + rares)
    brut = -0.55                                                  # 5 échecs sur 5 : écart brut de 55 points
    fin = t["cases"]["50-60|2|debut+promu"]
    assert fin[0] == 5 and abs(fin[1]) < 0.03 and abs(fin[1]) < abs(brut) / 10
    assert FI.note_depuis_table(t, 0.55, "2", 2, True) >= 88
    # case jamais vue : on retombe sur la case plus large
    assert FI.erreur_lissee(t, 0.55, "1", 2, True) == t["cases"]["50-60|1"][1]
    assert FI.erreur_lissee(t, 0.95, "N", 0, False) == t["championnat"]


def test_note_v2_fonction_pure():
    p = _faux_params()
    haut = FI.note_v2("XX", "1n2", {"1": 0.45, "N": 0.30, "2": 0.25}, 10, False, params=p)
    bas = FI.note_v2("XX", "1n2", {"1": 0.65, "N": 0.20, "2": 0.15}, 10, False, params=p)
    assert isinstance(haut, int) and isinstance(bas, int) and 0 <= bas < haut <= 100
    assert haut >= 95 and 55 <= bas <= 70                         # écart lissé d'environ 10 points × 4
    assert FI.note_v2("XX", "1n2", {"1": 0.65, "N": 0.20, "2": 0.15}, 10, False, params=p) == bas
    assert FI.note_v2("XX", "plus2.5", 0.6, 10, False, params=p) is None        # pronostic principal différent
    assert FI.note_v2("YY", "1n2", {"1": 0.5, "N": 0.3, "2": 0.2}, 10, False, params=p) is None
    assert FI.note_v2("XX", "1n2", None, 10, False, params=p) is None
    assert FI.note_v2("XX", "1n2", {"1": 0.5, "N": 0.3, "2": 0.2}, 10, False, params=_faux_params(False)) is None
    assert FI.note_v2("XX", "1n2", {"1": 0.5, "N": 0.3, "2": 0.2}, 10, False, params={}) is None


def test_favori_tranche_contexte():
    assert FI.favori({"1": 0.2, "N": 0.3, "2": 0.5}) == (0.5, "2")
    assert FI.favori(0.7) == (0.7, "oui")
    v, s = FI.favori(0.3)
    assert abs(v - 0.7) < 1e-12 and s == "non"
    assert [FI.tranche(x) for x in (0.35, 0.4, 0.499, 0.55, 0.65, 0.7, 0.99)] == \
        ["0-40", "40-50", "40-50", "50-60", "60-70", "70-100", "70-100"]
    assert FI.contexte(5, False) == "debut" and FI.contexte(6, True) == "lance+promu"
    assert FI.cles(0.55, "1", 0, True) == ("50-60", "50-60|1", "50-60|1|debut+promu")


def test_note_v2_lit_le_json_gele():
    doc = _doc()
    assert FI.parametres(JSON_P) == doc
    for div, c in doc["championnats"].items():
        p = {"1": 0.5, "N": 0.3, "2": 0.2} if c["principal"] == "1n2" else 0.75
        n = FI.note_v2(div, c["principal"], p, 12, False)
        if c["retenue"]:
            assert isinstance(n, int) and 0 <= n <= 100
            assert n == FI.note_depuis_table(c["table"], *FI.favori(p), 12, False, doc["gel"]["pente"])
        else:
            assert n is None                                      # v1 gardée dans ce championnat
        forcee = FI.note_v2(div, c["principal"], p, 12, False, params={**doc, "championnats": {div: {**c, "retenue": True}}})
        assert isinstance(forcee, int) and 0 <= forcee <= 100
    assert FI.parametres(os.path.join(R, "foot", "absent_960.json")) == {}


def test_separation_classe_bien_une_note_juste():
    import numpy as np
    lignes = ([{"s": "2223", "v": 0.65, "ok": i % 4 != 0, "ll": 0.5} for i in range(300)]        # écart 10 points
              + [{"s": "2425", "v": 0.45, "ok": i % 20 < 9, "ll": 1.0} for i in range(300)])     # écart 0
    alea = np.random.default_rng(EF.GRAINE).random(len(lignes))
    bonne = EF.separation(lignes, [60] * 300 + [100] * 300, alea)
    inverse = EF.separation(lignes, [100] * 300 + [60] * 300, alea)
    assert bonne["separation"] > 5 and inverse["separation"] < -5
    assert bonne["n_tiers"] == 200
    v = EF.verdict(1200, {"n_tiers": 400, "separation": 2.5, "separation_moities": [0.4, 1.0]}, {"separation": 1.4})
    assert v["retenue"] is True
    assert EF.verdict(1200, {"n_tiers": 400, "separation": 2.5, "separation_moities": [0.4, 1.0]},
                      {"separation": 1.6})["retenue"] is False
    assert EF.verdict(1200, {"n_tiers": 400, "separation": 2.5, "separation_moities": [-0.1, 3.0]},
                      {"separation": 0.0})["retenue"] is False
    assert EF.verdict(800, {"n_tiers": 266, "separation": 9.0, "separation_moities": [1, 1]},
                      {"separation": 0.0})["retenue"] is False


def test_textes_sans_mot_interdit_ni_nom_d_equipe():
    brut = open(JSON_P, encoding="utf-8").read()
    for m in INTERDITS:
        assert m not in brut.lower(), m
    noms = {e for d in CO.DIVS for s in CO.charger(d)["saisons"].values() for r in s for e in (r[2], r[3])}
    for e in noms:
        assert f'"{e}"' not in brut, e
    for f in ("fiabilite_foot.py", "etude_fiabilite_foot.py"):
        src = open(os.path.join(R, "foot", f), encoding="utf-8").read().lower()
        for m in INTERDITS:
            assert m not in src, (f, m)
    src = open(os.path.join(R, "foot", "fiabilite_foot.py"), encoding="utf-8").read()
    assert "scipy" not in src.replace("pas de scipy", "") and "import numpy" not in src
