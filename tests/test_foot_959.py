# -*- coding: utf-8 -*-
"""Paquet 959 : foot — diagnostic Ligue 2 (tirs cadrés manquants et cible du modèle C). Rapport seulement."""
import datetime
import json
import os
import sys

import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import diagnostic_f2_foot as DG  # noqa: E402
import modele_foot as MO  # noqa: E402

JSON_P = os.path.join(R, "foot", "diagnostic_f2_foot.json")
INTERDITS = ("cote", "marché", "pinnacle", "value")


def _doc():
    with open(JSON_P, encoding="utf-8") as f:
        return json.load(f)


def _championnat(avec_cadres: bool, n_saisons: int = 2) -> MO.Championnat:
    """Petit championnat inventé : 6 équipes, allers-retours ; tirs cadrés présents ou absents partout."""
    rng = np.random.default_rng(1)
    eq = [f"E{i}" for i in range(6)]
    saisons = {}
    for k in range(n_saisons):
        ms, jour = [], 0
        for a in eq:
            for b in eq:
                if a != b:
                    jour += 1
                    d = (datetime.date(2020 + k, 8, 1) + datetime.timedelta(days=7 * jour)).isoformat()
                    bd, be = int(rng.poisson(1.5)), int(rng.poisson(1.1))
                    cd, ce = (bd + int(rng.poisson(3)), be + int(rng.poisson(3))) if avec_cadres else (None, None)
                    ms.append([str(d), "", a, b, bd, be, 0, 0, 10, 10, cd, ce, 5, 5, 1, 1, 0, 0])
        saisons[f"{20 + k}{21 + k}"] = ms
    return MO.Championnat({"saisons": saisons})


def test_conclusion_dans_le_json():
    doc = _doc()
    assert doc["paquet"] == 959
    c = doc["conclusion"]
    assert c["type"] in ("bug de code", "bug de données", "effet réel")
    assert c["type"] == "bug de code" and c["correction_appliquee"] is False
    assert "np.where(okc" in c["correction_proposee"] and "modele_foot_v2" in c["correction_proposee"]
    assert isinstance(c["rejouer_945_F2"], bool) and c["rejouer_946_F2"] is True
    for cle in ("donnees", "code", "preuve", "a_rejouer", "effet_sur_le_jugement_945", "etudes_en_aval_F2"):
        assert c[cle]


def test_couverture_saison_par_saison():
    ch = _doc()["championnats"]
    assert set(ch) == {"F2", "E1", "F1"}
    f2 = {x["saison"]: x for x in ch["F2"]["couverture"]}
    assert all(f2[s]["part_avec_cadres"] == 0 for s in ("1011", "1112", "1213", "1314", "1415", "1516", "1617"))
    assert all(f2[s]["part_avec_cadres"] > 0.99 for s in ("1718", "1819", "1920", "2021", "2122", "2223", "2526"))
    for d in ("E1", "F1"):
        assert all(x["part_avec_cadres"] > 0.99 for x in ch[d]["couverture"])
    assert all(x["absurdes"] == 0 for d in ch for x in ch[d]["couverture"])


def test_criteres_apprentissage():
    ch = _doc()["championnats"]
    a = ch["F2"]["apprentissage"]
    assert abs(a["critere_B"] - 2.43506) < 1e-4 and abs(a["critere_C_code_actuel"] - 2.50529) < 1e-4
    assert a["critere_C_code_actuel"] - a["critere_B"] > 0.05          # le symptôme
    assert abs(a["critere_C_cible_corrigee"] - a["critere_B"]) < 0.005  # il disparaît avec la cible corrigée
    assert len(a["par_saison"]) == 11
    s1112 = a["par_saison"][0]
    assert s1112["C_cible_corrigee"] == s1112["B"]                      # aucune donnée de tirs cadrés : C = B
    assert s1112["plus2.5_annonce_C_code_actuel"] < s1112["plus2.5_annonce_B"] - 10
    for d in ("E1", "F1"):                                              # ailleurs le défaut ne change rien
        x = ch[d]["apprentissage"]
        assert abs(x["critere_C_code_actuel"] - x["critere_C_cible_corrigee"]) < 1e-4
    assert ch["F2"]["jugement_sans_resultats"]["ecart_max_de_pourcentage"] < 1.0


def test_defaut_reproduit_et_cible_corrigee():
    """Sans aucun tir cadré, le code actuel rabote les buts de w (c baisse de log(1 − w)) ; la correction non."""
    ch = _championnat(avec_cadres=False)
    coupure = int(ch.j.max()) + 1
    b = MO.ajuster(ch, coupure, 0.0015, 4.0, 0.2, 0.0, set())
    c = MO.ajuster(ch, coupure, 0.0015, 4.0, 0.2, 0.25, set())
    cc = DG.ajuster_corrige(ch, coupure, 0.0015, 4.0, 0.2, 0.25, set())
    assert abs(cc["c"] - b["c"]) < 1e-9 and abs(cc["h"] - b["h"]) < 1e-9
    if abs(c["c"] - b["c"]) > 1e-6:                    # défaut encore présent dans modele_foot.ajuster
        assert abs((c["c"] - b["c"]) - np.log(0.75)) < 0.02
    assert MO.ajuster is DG._AJUSTER_ACTUEL             # rien n'est resté remplacé en mémoire


def test_cible_corrigee_sans_effet_quand_tout_est_renseigne():
    ch = _championnat(avec_cadres=True)
    coupure = int(ch.j.max()) + 1
    c = MO.ajuster(ch, coupure, 0.0015, 4.0, 0.2, 0.25, set())
    cc = DG.ajuster_corrige(ch, coupure, 0.0015, 4.0, 0.2, 0.25, set())
    assert c["c"] == cc["c"] and c["att"] == cc["att"]


def test_cible_corrigee_mixte():
    """Moitié des matchs sans tirs cadrés : la correction équivaut à leur donner buts / conv comme tirs cadrés."""
    ch = _championnat(avec_cadres=True)
    ch.cadres_ok = ch.cadres_ok.copy()
    ch.cadres_ok[: len(ch.j) // 2] = False
    ch.cd = np.where(ch.cadres_ok, ch.cd, ch.bd)
    ch.ce = np.where(ch.cadres_ok, ch.ce, ch.be)
    coupure = int(ch.j.max()) + 1
    b = MO.ajuster(ch, coupure, 0.0015, 4.0, 0.2, 0.0, set())
    c = MO.ajuster(ch, coupure, 0.0015, 4.0, 0.2, 0.25, set())
    cc = DG.ajuster_corrige(ch, coupure, 0.0015, 4.0, 0.2, 0.25, set())
    assert abs(cc["c"] - b["c"]) < abs(c["c"] - b["c"]) or abs(c["c"] - cc["c"]) < 1e-6
    assert abs(cc["c"] - b["c"]) < 0.03                 # le niveau de buts reste celui des vrais buts


def test_textes_sans_mot_interdit_ni_nom_d_equipe():
    import collecte_foot as CO
    brut = open(JSON_P, encoding="utf-8").read()
    for m in INTERDITS:
        assert m not in brut.lower(), m
    noms = {e for d in ("F2", "E1", "F1") for s in CO.charger(d)["saisons"].values() for r in s for e in (r[2], r[3])}
    for e in noms:
        assert f'"{e}"' not in brut, e
    src = open(os.path.join(R, "foot", "diagnostic_f2_foot.py"), encoding="utf-8").read().lower()
    for m in INTERDITS:
        assert m not in src, m
