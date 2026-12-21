# -*- coding: utf-8 -*-
"""1102 (21/12/2026, Lucas : « le face-à-face sur les MÊMES matchs ») : étude face-à-face « plus de 2,5 buts »
(foot/etude_face_a_face_plus25_foot.py). Données synthétiques seulement : pas de réseau, rien d'écrit dans le dépôt."""
import datetime as dt
import math
import os
import sys

import pytest

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import etude_face_a_face_plus25_foot as FA  # noqa: E402
import modele_foot as MO  # noqa: E402


def _j(base: str, plus: int) -> str:
    return (dt.date.fromisoformat(base) + dt.timedelta(days=plus)).isoformat()


# ─────────────────────────────────────────────────────────── modèle naïf 10 + 10 sur un petit calendrier
def _calendrier():
    """Saison 2324 : X reçoit 12 fois (buts 0,1,2,3,4,… en boucle), Y se déplace 12 fois ; saison 2425 : X reçoit
    encore 2 fois avant le match cible, Y joue une fois à l'extérieur LE JOUR MÊME (exclu) ; puis X–Y."""
    M = []
    for i in range(12):
        M.append({"s": "2324", "date": _j("2023-08-12", 7 * i), "dom": "X", "ext": f"A{i}", "tot": i % 5})
        M.append({"s": "2324", "date": _j("2023-08-13", 7 * i), "dom": f"B{i}", "ext": "Y", "tot": (i * 2) % 7})
    M.append({"s": "2223", "date": "2023-04-01", "dom": "X", "ext": "Z", "tot": 9})        # deux saisons avant : hors
    M.append({"s": "2425", "date": "2024-08-17", "dom": "X", "ext": "C1", "tot": 6})
    M.append({"s": "2425", "date": "2024-08-24", "dom": "X", "ext": "C2", "tot": 0})
    M.append({"s": "2425", "date": "2024-09-01", "dom": "D1", "ext": "Y", "tot": 8})       # même jour : exclu
    M.append({"s": "2425", "date": "2024-09-01", "dom": "X", "ext": "Y", "tot": 3})
    return sorted(M, key=lambda x: (x["date"], x["dom"]))


def test_naif_exact_sur_petit_calendrier():
    M = _calendrier()
    p = FA.naif_dcracks(M, saisons=("2425",))
    # X : ses 10 derniers à domicile = 2324 i = 4..11 (8 matchs) + les deux de 2425 (6 et 0 buts)
    dom = [i % 5 for i in range(4, 12)] + [6, 0]
    # Y : ses 10 derniers à l'extérieur = 2324 i = 2..11 (le match du même jour en 2425 est exclu)
    ext = [(i * 2) % 7 for i in range(2, 12)]
    attendu = sum(t >= 3 for t in dom + ext) / 20
    assert p[("2425", "X", "Y")] == attendu
    # les premiers matchs de 2425 : X a déjà 12 matchs à domicile, mais C1 / C2 n'ont aucun match à l'extérieur
    assert p[("2425", "X", "C1")] is None and p[("2425", "X", "C2")] is None


def test_naif_omis_sous_dix_matchs():
    M = [m for m in _calendrier() if not (m["s"] == "2324" and m["ext"] == "Y" and m["date"] < "2023-09-01")]
    assert sum(1 for m in M if m["ext"] == "Y" and m["date"] < "2024-09-01") == 9
    assert FA.naif_dcracks(M, saisons=("2425",))[("2425", "X", "Y")] is None


def test_naif_sans_fuite():
    M = _calendrier()
    avant = FA.naif_dcracks(M, saisons=("2425",))[("2425", "X", "Y")]
    M2 = [dict(m) for m in M]
    for m in M2:
        if m["date"] >= "2024-09-01":          # le jour du match lui-même (et donc son propre score) et après
            m["tot"] = 11 - m["tot"]
    M2.append({"s": "2425", "date": "2024-09-08", "dom": "X", "ext": "E1", "tot": 7})
    assert FA.naif_dcracks(M2, saisons=("2425",))[("2425", "X", "Y")] == avant


# ─────────────────────────────────────────────────────────── retrait de la marge
def test_marge_proportionnelle():
    assert FA.sans_marge_prop(1.9, 1.9) == pytest.approx(0.5)
    a, b = 1 / 1.5, 1 / 2.6
    assert FA.sans_marge_prop(1.5, 2.6) == pytest.approx(a / (a + b))


def test_marge_shin():
    p, z = FA.sans_marge_shin(1.9, 1.9)
    assert p == pytest.approx(0.5) and z > 0
    p, z = FA.sans_marge_shin(1.5, 2.6)
    q = (1 / 1.5, 1 / 2.6)
    s = sum(q)
    pi = [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]
    assert sum(pi) == pytest.approx(1, abs=1e-9)                  # z résout bien Σ p = 1
    assert p == pytest.approx(pi[0], abs=1e-9)
    assert p > FA.sans_marge_prop(1.5, 2.6)                       # Shin charge davantage l'outsider
    assert FA.sans_marge_shin(2.0, 2.1) == (pytest.approx((1 / 2) / (1 / 2 + 1 / 2.1)), 0.0)   # sans marge


def test_lecture_des_clotures():
    t = ("\ufeffDiv,Date,HomeTeam,AwayTeam,FTHG,FTAG,B365>2.5,B365<2.5,B365C>2.5,B365C<2.5,PC>2.5,PC<2.5\n"
         "E0,16/08/2024,X,Y,1,0,1.5,2.5,1.62,2.3,,\n")
    c = FA.lire_clotures(t)
    assert c == {("2024-08-16", "X", "Y"): {"B365C": (1.62, 2.3)}}          # l'avant-match n'est jamais lu
    assert FA.colonnes_presentes(t) == ["B365C>2.5", "B365C<2.5", "PC>2.5", "PC<2.5"]


# ─────────────────────────────────────────────────────────── mesures
def test_brier_log_loss():
    assert FA.brier([0.6, 0.3], [1, 0]) == pytest.approx((0.16 + 0.09) / 2)
    assert FA.log_loss([0.5, 0.5], [1, 0]) == pytest.approx(math.log(2))


def test_bootstrap_apparie():
    o = [1, 0, 1, 1, 0, 0, 1, 0] * 10
    p = [0.6, 0.4, 0.55, 0.7, 0.3, 0.45, 0.65, 0.35] * 10
    r = FA.bootstrap_apparie(p, p, o, n=200)
    assert r["diff"] == 0 and r["ic95"] == [0, 0]
    meilleur = [0.9 if y else 0.1 for y in o]
    r = FA.bootstrap_apparie(meilleur, p, o, n=500, graine=3)
    assert r["diff"] < 0 and r["ic95"][1] < 0 and r["part_tirages_a_pire"] == 0
    assert FA.bootstrap_apparie(meilleur, p, o, n=500, graine=3) == r      # graine fixe : même résultat


def test_calibration_et_simulation():
    c = FA.calibration([0.55, 0.58, 0.62], [1, 0, 1])
    assert c == [{"tranche": "50-60", "n": 2, "prevu": 56.5, "observe": 50.0},
                 {"tranche": "60-70", "n": 1, "prevu": 62.0, "observe": 100.0}]
    s = FA.simulation([0.6, 0.6, 0.4], [1.8, 1.5, 1.9], [2.0, 2.4, 1.8], [True, False, False])
    # 0,6 × 1,8 > 1 → plus, gagné (+0,8) ; 0,6 × 1,5 < 1 et 0,4 × 2,4 < 1 → rien ; 0,6 × 1,8 > 1 → moins, gagné (+0,8)
    assert s["plus"] == {"signaux": 1, "reussites": 1, "solde": 0.8, "roi_pct": 80.0}
    assert s["moins"]["signaux"] == 1 and s["moins"]["solde"] == 0.8 and s["total"]["signaux"] == 2


def test_etudier_echantillons():
    M = _calendrier()
    naif = FA.naif_dcracks(M, saisons=("2425",))
    algo = {(m["s"], m["dom"], m["ext"]): 0.55 for m in M}
    cl = {(m["date"], m["dom"], m["ext"]): {"B365C": (1.8, 2.0)} for m in M if m["s"] == "2425"}
    vieux = FA.SAISONS
    FA.SAISONS = ("2425",)
    try:
        d = FA.etudier(M, algo, naif, cl)
    finally:
        FA.SAISONS = vieux
    assert d["n_matchs"] == 4 and d["naif_sans_historique"] == 3
    assert d["A_son_echantillon"]["n"] == 1 and d["B_tous"]["n"] == 4 and d["A_pinnacle"]["n"] == 0
    assert "naif" not in d["B_tous"]["sources"] and "algo - B365C_prop" in d["B_tous"]["differences"]


# ─────────────────────────────────────────────────────────── l'algo : chemin du bilan, aucune fuite
def _doc_synthetique(changer_apres=None):
    """6 équipes, aller-retour, 3 saisons, une journée par semaine (le samedi). Scores déterministes."""
    eq = ["E1", "E2", "E3", "E4", "E5", "E6"]
    paires = [(a, b) for a in eq for b in eq if a != b]
    saisons = {}
    for n, (s, debut) in enumerate((("2122", "2021-08-14"), ("2223", "2022-08-13"), ("2324", "2023-08-12"))):
        L = []
        for i, (a, b) in enumerate(paires):
            d = _j(debut, 7 * (i // 3))
            bd, be = (i * 7 + n) % 4, (i * 5 + 2 * n) % 3
            if changer_apres and d >= changer_apres:
                bd, be = 5, 5
            L.append([d, "", a, b, bd, be, 0, 0, 10, 10, bd + 2, be + 2, 5, 5, 1, 1, 0, 0])
        saisons[s] = L
    return {"div": "E0", "maj": "", "saisons": saisons}


def test_algo_sans_fuite_et_espion_rendu():
    reg = {"xi": 0.0015, "pen": 4.0, "delta": 0.2, "w_C": 0.5}
    orig = MO.buts_attendus
    p, L = FA.algo_plus25(_doc_synthetique(), reg, "C", saisons_rejeu=["2324"])
    assert MO.buts_attendus is orig                                  # l'enveloppe est retirée
    assert len(p) == 30 and all(0 < v < 1 for v in p.values())
    coupe = "2023-09-16"                                             # ce samedi et après : scores changés
    p2, _ = FA.algo_plus25(_doc_synthetique(coupe), reg, "C", saisons_rejeu=["2324"])
    doc = _doc_synthetique()
    dates = {("2324", m[2], m[3]): m[0] for m in doc["saisons"]["2324"]}
    avant = [k for k in p if dates[k] < coupe]
    apres = [k for k in p if dates[k] >= coupe]
    assert avant and apres
    for k in avant + [k for k in apres if dates[k] == coupe]:      # le jour même : son propre score n'entre pas
        assert p2[k] == p[k], k
    assert any(p2[k] != p[k] for k in apres if dates[k] > coupe)    # le rejeu apprend bien des matchs passés


def test_sortie_jamais_dans_le_depot(tmp_path):
    with pytest.raises(SystemExit):
        FA.main(["--sortie", os.path.join(R, "foot")])
    with pytest.raises(SystemExit):
        FA.main([])
    assert FA._hors_depot(str(tmp_path))


def test_workflow_discret_et_coffre():
    y = open(os.path.join(R, ".github", "workflows", "foot_etude_face_a_face.yml"), encoding="utf-8").read()
    assert "workflow_dispatch" in y and "schedule" not in y
    assert "python scripts/discret.py -- python foot/etude_face_a_face_plus25_foot.py" in y and "--coffre" in y
    assert "git add" not in y and "git push" not in y and "contents: read" in y
    liste = open(os.path.join(R, "scripts", "discret_scripts.txt"), encoding="utf-8").read().split()
    assert "foot/etude_face_a_face_plus25_foot.py" in liste
    assert FA.CLE_COFFRE == "prive/etudes/face_a_face_plus25.json"
