# -*- coding: utf-8 -*-
"""1103 (21/12/2026, Lucas : « l'algo face aux cotes de clôture, championnat par championnat ») : généralisation de
foot/etude_face_a_face_plus25_foot.py (championnats, critères, 1N2, titres automatiques des images).
Données synthétiques seulement : pas de réseau, rien d'écrit dans le dépôt, pas de matplotlib (images non rendues ici)."""
import datetime as dt
import inspect
import math
import os
import re
import sys

import numpy as np
import pytest

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import etude_face_a_face_plus25_foot as FA  # noqa: E402
import modele_foot as MO  # noqa: E402

LIVRES = re.compile(r"365|pinnacle|\bPSC|\bPC_|betfair|bwin|winamax|unibet", re.I)


def _j(base: str, plus: int) -> str:
    return (dt.date.fromisoformat(base) + dt.timedelta(days=plus)).isoformat()


# ─────────────────────────────────────────────────────────── retrait de la marge à trois issues
def test_marge_proportionnelle_trois_issues():
    p = FA.sans_marge_prop_n((2.0, 3.4, 4.0))
    q = [1 / 2.0, 1 / 3.4, 1 / 4.0]
    assert p == pytest.approx([x / sum(q) for x in q]) and sum(p) == pytest.approx(1)
    assert FA.sans_marge_prop_n((1.5, 2.6))[0] == pytest.approx(FA.sans_marge_prop(1.5, 2.6))


def test_marge_shin_trois_issues():
    cotes = (1.6, 4.0, 5.5)
    p, z = FA.sans_marge_shin_n(cotes)
    q = [1 / o for o in cotes]
    s = sum(q)
    pi = [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]
    assert 0 < z < 0.2 and sum(pi) == pytest.approx(1, abs=1e-9)       # z résout bien Σ p = 1
    assert p == pytest.approx(pi, abs=1e-9) and sum(p) == pytest.approx(1)
    prop = FA.sans_marge_prop_n(cotes)
    assert p[0] > prop[0] and p[2] < prop[2]                           # Shin charge davantage l'outsider
    # à deux issues : exactement la fonction 1102
    p2, z2 = FA.sans_marge_shin_n((1.5, 2.6))
    assert (p2[0], z2) == pytest.approx(FA.sans_marge_shin(1.5, 2.6))
    # sans marge : proportionnelle, z = 0
    p0, z0 = FA.sans_marge_shin_n((2.0, 4.0, 4.0))
    assert z0 == 0.0 and p0 == pytest.approx([0.5, 0.25, 0.25])


# ─────────────────────────────────────────────────────────── mesures 1N2
def test_brier_multiclasse_et_log_loss():
    P = [(0.5, 0.3, 0.2), (0.2, 0.3, 0.5), (1 / 3, 1 / 3, 1 / 3)]
    r = [0, 1, 2]
    b = FA.brier_1n2_match(P, r)
    assert b[0] == pytest.approx(0.25 + 0.09 + 0.04)                   # Σ sur 1 / N / 2
    assert b[1] == pytest.approx(0.04 + 0.49 + 0.25)
    assert b[2] == pytest.approx(2 * (1 / 9) + (2 / 3) ** 2)
    assert FA.brier_1n2(P, r) == pytest.approx(float(np.mean(b)))
    assert FA.log_loss_1n2(P, r) == pytest.approx(-(math.log(0.5) + math.log(0.3) + math.log(1 / 3)) / 3)


def test_taux_de_reussite():
    P = [(0.5, 0.3, 0.2), (0.2, 0.3, 0.5), (0.4, 0.4, 0.2), (0.3, 0.25, 0.45)]
    r = [0, 1, 1, 2]
    # 1 → juste ; 2 annoncé, N réel → faux ; égalité 1 / N → 1 retenu, N réel → faux ; 2 → juste
    assert list(FA.reussite_1n2(P, r)) == [1.0, 0.0, 0.0, 1.0]


def test_bootstrap_ecarts_meme_coeur_que_1102():
    o = [1, 0, 1, 1, 0, 0, 1, 0] * 10
    pa = [0.6, 0.4, 0.55, 0.7, 0.3, 0.45, 0.65, 0.35] * 10
    pb = [0.5] * 80
    d = (np.array(pa) - o) ** 2 - (np.array(pb) - o) ** 2
    assert FA.bootstrap_ecarts(d, n=300, graine=7) == FA.bootstrap_apparie(pa, pb, o, n=300, graine=7)


def test_ecart_calibration():
    cal = [{"n": 10, "prevu": 50.0, "observe": 60.0}, {"n": 30, "prevu": 62.0, "observe": 60.0}]
    assert FA.ecart_calibration(cal) == pytest.approx((10 * 10 + 30 * 2) / 40)
    assert FA.ecart_calibration([]) is None


# ─────────────────────────────────────────────────────────── règle du titre (honnête et automatique)
def test_regle_du_titre():
    assert FA.verdict([-0.004, -0.0001]) == "meilleur"                # IC entièrement en faveur de l'algo
    assert FA.verdict([0.0001, 0.004]) == "dessous"                   # entièrement contre : on le dit
    assert FA.verdict([-0.002, 0.003]) == "niveau"
    assert FA.verdict([0.0, 0.003]) == "niveau" and FA.verdict([-0.003, 0.0]) == "niveau"   # 0 dans l'IC
    assert FA.VERDICTS["niveau"] == "au niveau des cotes de clôture"
    assert FA.titre_image("Ligue 1", ["dessous", "dessous"]) == "Ligue 1 : l'algo en dessous des cotes de clôture"
    assert FA.titre_image("Liga", ["niveau", "dessous"]) == "Liga : l'algo face aux cotes de clôture"
    assert "meilleur" not in FA.titre_image("Liga", ["niveau", "dessous"])


def test_images_sans_nom_de_book():
    assert FA.NOM_CLOT == "Cotes de clôture (sans marge)"
    for f in (FA.image_championnat, FA.image_synthese, FA.phrase_ecart, FA.titre_image, FA._pied):
        assert not LIVRES.search(inspect.getsource(f)), f.__name__
    t = FA.phrase_ecart({"diff": -0.0012, "ic95": [-0.003, 0.0009]}, 500)
    assert t == "Écart algo − clôture : −0,0012 (IC95 −0,0030 à +0,0009) · 500 matchs" and not LIVRES.search(t)


# ─────────────────────────────────────────────────────────── lecture des clôtures
def test_lecture_des_clotures_1n2():
    t = ("\ufeffDiv,Date,HomeTeam,AwayTeam,FTHG,FTAG,B365H,B365D,B365A,B365CH,B365CD,B365CA,PSCH,PSCD,PSCA\n"
         "E0,16/08/2024,X,Y,1,0,2.0,3.5,3.8,2.1,3.4,3.6,,,\n")
    c = FA.lire_clotures(t, "1n2")
    assert c == {("2024-08-16", "X", "Y"): {"B365C": (2.1, 3.4, 3.6)}}      # l'avant-match n'est jamais lu
    assert FA.colonnes_presentes(t, "1n2") == ["B365CH", "B365CD", "B365CA", "PSCH", "PSCD", "PSCA"]
    # plus15 / plus35 / btts : football-data n'a pas ces clôtures → rien n'est lu (le rapport dira « aucune »)
    for crit in ("plus15", "plus35", "btts"):
        assert FA.lire_clotures(t, crit) == {("2024-08-16", "X", "Y"): {}}
        assert FA.colonnes_presentes(t, crit) == []
    assert FA.lire_clotures(t) == {("2024-08-16", "X", "Y"): {}}            # défaut 1102 : 2,5 buts seulement


# ─────────────────────────────────────────────────────────── l'étude 1N2 sur un petit jeu
def _matchs():
    M = []
    for i in range(40):
        bd, be = (2, 0) if i % 4 in (0, 1) else ((1, 1) if i % 4 == 2 else (0, 1))
        M.append({"s": "2425", "date": _j("2024-08-10", 7 * i), "dom": f"D{i}", "ext": f"X{i}",
                  "tot": bd + be, "bd": bd, "be": be})
    return M


def test_etudier_1n2(monkeypatch):
    monkeypatch.setattr(FA, "SAISONS", ("2425",))
    M = _matchs()
    juste = {(m["s"], m["dom"], m["ext"]): ((0.8, 0.1, 0.1) if m["bd"] > m["be"] else
                                            ((0.1, 0.8, 0.1) if m["bd"] == m["be"] else (0.1, 0.1, 0.8))) for m in M}
    cl = {(m["date"], m["dom"], m["ext"]): {"B365C": (2.6, 3.2, 3.0)} for m in M}
    cl[(M[0]["date"], M[0]["dom"], M[0]["ext"])]["PC"] = (2.5, 3.3, 3.1)
    d = FA.etudier(M, juste, {}, cl, critere="1n2", div="F1")
    assert d["critere"] == "1n2" and d["championnat"] == "F1" and d["n_matchs"] == 40
    b = d["B_tous"]
    assert b["n"] == 40 and b["issues_pct"] == {"1": 50.0, "N": 25.0, "2": 25.0}
    assert b["toujours_domicile_pct"] == 50.0
    assert b["sources"]["algo"]["reussite_pct"] == 100.0 and b["sources"]["B365C_prop"]["reussite_pct"] == 50.0
    diff = b["differences"]["algo - B365C_prop"]
    assert diff["diff"] < 0 and diff["ic95"][1] < 0 and FA.verdict(diff["ic95"]) == "meilleur"
    assert b["reussite"]["algo - domicile"]["diff"] == pytest.approx(0.5)
    assert d["B_pinnacle"]["n"] == 1 and "PC_prop" in d["B_pinnacle"]["sources"]
    assert d["manques"] == {"algo": 0, "B365C": 0, "PC": 39}
    row = FA.ligne_recap(d, "1n2", True)
    assert row["verdict"] == "meilleur" and row["reussite_pct"]["domicile"] == 50.0 and row["n"] == 40
    t = FA.texte_recap({"date": "2026-12-21", "lignes": [row], "non_publies": []})
    assert "F1" in t and "meilleur que les cotes de clôture" in t


def test_etudier_critere_sans_cloture(monkeypatch):
    monkeypatch.setattr(FA, "SAISONS", ("2425",))
    M = _matchs()
    algo = {(m["s"], m["dom"], m["ext"]): 0.7 for m in M}
    d = FA.etudier(M, algo, {}, {}, critere="plus15", div="D1")
    assert d["B_tous"]["n"] == 0 and "A_son_echantillon" not in d and "simulation" not in d
    assert d["algo_seul"]["n"] == 40 and "controle_compte_x" not in d
    d["critere"] = "plus15"
    t = FA.texte(d, {"colonnes": [], "brier_rejeu_complet": 0.2, "n_rejeu_complet": 40, "cle_bilan": "plus1.5",
                     "brier_bilan": 0.2})
    assert "AUCUNE" in t and "plus de 1,5 but" in t
    row = FA.ligne_recap(d, "plus15", True)
    assert row["sans_cloture"] and row["algo_seul"]["n"] == 40


# ─────────────────────────────────────────────────────────── l'algo 1N2 : chemin du bilan, aucune fuite
def _doc_synthetique(changer_apres=None):
    eq = ["E1", "E2", "E3", "E4", "E5", "E6"]
    paires = [(a, b) for a in eq for b in eq if a != b]
    saisons = {}
    for n, (s, debut) in enumerate((("2122", "2021-08-14"), ("2223", "2022-08-13"), ("2324", "2023-08-12"))):
        L = []
        for i, (a, b) in enumerate(paires):
            d = _j(debut, 7 * (i // 3))
            bd, be = (i * 7 + n) % 4, (i * 5 + 2 * n) % 3
            if changer_apres and d >= changer_apres:
                bd, be = 5, 0
            L.append([d, "", a, b, bd, be, 0, 0, 10, 10, bd + 2, be + 2, 5, 5, 1, 1, 0, 0])
        saisons[s] = L
    return {"div": "E0", "maj": "", "saisons": saisons}


REG = {"xi": 0.0015, "pen": 4.0, "delta": 0.2, "w_C": 0.5}


def test_algo_1n2_sans_fuite():
    orig = MO.buts_attendus
    P, _ = FA.algo_previsions(_doc_synthetique(), REG, "C", saisons_rejeu=["2324"])
    assert MO.buts_attendus is orig
    p = {k: FA.proba_algo(l, "1n2") for k, l in P.items()}
    assert len(p) == 30 and all(sum(v) == pytest.approx(1, abs=1e-6) for v in p.values())
    coupe = "2023-09-16"
    P2, _ = FA.algo_previsions(_doc_synthetique(coupe), REG, "C", saisons_rejeu=["2324"])
    p2 = {k: FA.proba_algo(l, "1n2") for k, l in P2.items()}
    dates = {("2324", m[2], m[3]): m[0] for m in _doc_synthetique()["saisons"]["2324"]}
    for k in p:
        if dates[k] <= coupe:                                          # le jour même : son propre score n'entre pas
            assert p2[k] == p[k], k
    assert any(p2[k] != p[k] for k in p if dates[k] > coupe)          # le rejeu apprend bien des matchs passés
    # l'ancienne interface 1102 rend la même chose que la nouvelle
    p25, _ = FA.algo_plus25(_doc_synthetique(), REG, "C", saisons_rejeu=["2324"])
    assert p25 == {k: FA.proba_algo(l, "plus25") for k, l in P.items()}


def test_analyser_de_bout_en_bout(monkeypatch):
    """Contexte construit à la main (aucun fichier du dépôt lu), clôtures dans un « fichier » football-data en mémoire."""
    monkeypatch.setattr(FA, "SAISONS", ("2324",))
    doc = _doc_synthetique()
    P, L = FA.algo_previsions(doc, REG, "C", saisons_rejeu=["2324"])
    ctx = {"div": "E0", "e5": {"modele_retenu": "C", "reglages": REG}, "e6": {"recalage_retenu": []},
           "bilan": {"brier_1n2": 0.6}, "P": P, "L": L, "matchs": FA.matchs_du_doc(doc), "publiables": ["1n2"]}
    lignes = ["Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,B365CH,B365CD,B365CA"]
    for m in doc["saisons"]["2324"]:
        y, mo, j = m[0].split("-")
        lignes.append(f"E0,{j}/{mo}/{y},{m[2]},{m[3]},{m[4]},{m[5]},2.4,3.3,3.1")
    d, ent = FA.analyser(ctx, "1n2", {"2324": "\n".join(lignes) + "\n"})
    assert d["paquet"] == FA.PAQUET_SERIE and d["critere"] == "1n2" and d["B_tous"]["n"] == 30
    assert ent["colonnes"] == ["B365CA", "B365CD", "B365CH"] and d["controle_algo"]["brier_bilan_public"] == 0.6
    assert "RÈGLE 1103" in d["regle"]
    t = FA.texte(d, ent)
    assert "victoire, nul, défaite" in t and "toujours domicile" in t
    row = FA.ligne_recap(d, "1n2", True)
    assert row["verdict"] in ("meilleur", "niveau", "dessous") and "sharp" not in row


# ─────────────────────────────────────────────────────────── garde-fous de lancement et workflow
def test_options_refusees(tmp_path):
    with pytest.raises(SystemExit):
        FA.main(["--sortie", str(tmp_path), "--championnat", "XX"])
    with pytest.raises(SystemExit):
        FA.main(["--sortie", str(tmp_path), "--critere", "corners"])
    with pytest.raises(SystemExit):
        FA.main(["--sortie", str(tmp_path), "--serie", "--images", os.path.join(R, "foot")])
    assert set(FA.CHAMPIONNATS) == {"E0", "F1", "D1", "I1", "SP1", "F2", "E1"}


def test_workflow_serie():
    y = open(os.path.join(R, ".github", "workflows", "foot_etude_face_a_face.yml"), encoding="utf-8").read()
    assert "serie:" in y and "type: boolean" in y and "pip install --quiet numpy matplotlib" in y
    assert "--serie --images /tmp/face_a_face/images --coffre" in y
    assert "python scripts/discret.py -- python foot/etude_face_a_face_plus25_foot.py --sortie /tmp/face_a_face --coffre" in y
    assert "schedule" not in y and "git push" not in y
