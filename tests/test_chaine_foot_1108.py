# -*- coding: utf-8 -*-
"""Paquet 1108 (21/12/2026, Lucas : « une seule source de vérité ») — la chaîne de production des championnats
(foot/chaine_foot.py) est lue à la fois par les % publiés (foot/previsions_foot.py) et par le bilan public
(foot/bilan_historique_foot.py), la table du radar (foot/radar_foot_efficacite.py) et la série 1103
(foot/etude_face_a_face_plus25_foot.py). Ces tests échouent si la production et le bilan divergent.
Données synthétiques (CO.charger remplacé) sauf les contrôles des fichiers figés (foot/brut, lecture seule, aucune
cote) ; tmp_path ; aucun réseau ; rien n'est écrit dans le dépôt."""
import datetime as dt
import json
import os
import re
import sys

import pytest

np = pytest.importorskip("numpy")

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "foot"))
import bilan_historique_foot as BH  # noqa: E402
import chaine_foot as CF  # noqa: E402
import collecte_foot as CO  # noqa: E402
import etude_face_a_face_plus25_foot as FA  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import previsions_foot as PV  # noqa: E402
import radar_foot_efficacite as EF  # noqa: E402

FOOT = os.path.join(R, "foot")


def _src(nom):
    return open(os.path.join(FOOT, nom), encoding="utf-8").read()


def _json(nom):
    return json.load(open(os.path.join(FOOT, nom), encoding="utf-8"))


# ------------------------------------------------------------------------------------- données synthétiques
def _jour(debut, n):
    return (dt.date.fromisoformat(debut) + dt.timedelta(days=n)).isoformat()


FORCE = {"A": 0.5, "B": 0.4, "C": 0.3, "D": 0.2, "E": 0.1, "F": 0.0, "G": -0.1, "H": -0.2,      # élite
         "M": 0.6, "N": 0.3, "O": 0.0, "P": -0.1, "Q": -0.2, "S": -0.3, "T": -0.4, "U": -0.5}  # division inférieure


def _saison(equipes, debut, n, decal):
    """Aller-retour, 4 matchs par samedi ; scores déterministes tirés de la force des équipes."""
    paires = [(a, b) for a in equipes for b in equipes if a != b]
    L = []
    for i, (a, b) in enumerate(paires):
        d = _jour(debut, 7 * (i // 4))
        bd = int(max(0, round(1.4 + FORCE[a] - FORCE[b] + decal + ((i * 7 + n) % 5 - 2) * 0.6)))
        be = int(max(0, round(1.1 + FORCE[b] - FORCE[a] + decal + ((i * 3 + 2 * n) % 5 - 2) * 0.6)))
        L.append([d, "", a, b, bd, be, 0, 0, 10, 10, bd + 3, be + 3, 5, 5, 1, 1, 0, 0])
    return L


def _docs():
    """Élite « F1 » et division inférieure « F2 » sur trois saisons ; en 2023-24, G et H descendent en F2 (M et N
    montent) : la Ligue 2 synthétique a des relégués, la piste 956 A s'y applique."""
    f1 = {"2122": "ABCDEFGH", "2223": "ABCDEFGH", "2324": "ABCDEFMN"}
    f2 = {"2122": "MNOPQSTU", "2223": "MNOPQSTU", "2324": "GHOPQSTU"}
    debuts = {"2122": "2021-08-07", "2223": "2022-08-06", "2324": "2023-08-05"}
    d1 = {"div": "F1", "maj": "", "saisons": {s: _saison(list(e), debuts[s], k, 0.2) for k, (s, e) in enumerate(f1.items())}}
    d2 = {"div": "F2", "maj": "", "saisons": {s: _saison(list(e), debuts[s], k, 0.0) for k, (s, e) in enumerate(f2.items())}}
    return {"F1": d1, "F2": d2}


@pytest.fixture
def synthetique(monkeypatch):
    docs = _docs()
    monkeypatch.setattr(CO, "charger", lambda div: docs[div])
    monkeypatch.setattr(CF, "pistes_956", lambda: {"F2": {"autre": "F1", "kappa": 0.5, "decalage": 0.1}})
    regs = {"F1": {"xi": 0.0015, "pen": 15.0, "delta": 0.2, "w": 0.0, "recalage": {"alpha": 1.12, "binaires": {}},
                   "recales": {"1n2"}, "publiables": ["1n2", "plus2.5"]},
            "F2": {"xi": 0.0015, "pen": 15.0, "delta": 0.0, "w": 0.25,
                   "recalage": {"alpha": 1.0, "binaires": {"plus1.5": [0.1, 1.05], "plus3.5": [-0.05, 0.95]}},
                   "recales": {"plus1.5", "plus3.5"}, "publiables": ["1n2", "plus3.5", "btts"]}}
    monkeypatch.setattr(CF, "reglages", lambda: regs)
    return docs, regs


# ------------------------------------------------------------------------------------- la configuration partagée
def test_configuration_partagee_lue_par_la_production():
    regs = CF.reglages()
    assert PV.reglages() == regs and PV.pistes_956() == CF.pistes_956()        # la production lit la chaîne
    e5, e6 = _json("etude_modele_foot.json")["championnats"], _json("etude_recalage_foot.json")["championnats"]
    e8 = _json("etude_calibration_foot.json")["championnats"]
    for d, r in regs.items():
        assert (r["xi"], r["pen"], r["delta"]) == (e5[d]["reglages"]["xi"], e5[d]["reglages"]["pen"], e5[d]["reglages"]["delta"])
        assert r["w"] == (e5[d]["reglages"]["w_C"] if e5[d]["modele_retenu"] == "C" else 0.0)
        assert r["recales"] == set(e6[d]["recalage_retenu"]) and r["recalage"]["alpha"] == e6[d]["recalage"]["alpha"]
        assert r["publiables"] == e8[d]["publiables_945_946"]
    conf = CF.configuration()
    # 956 : seule la piste A de la Ligue 2 est retenue ET applicable ; B et C ne sont branchées nulle part
    assert {d for d, c in conf.items() if c["option_A"]} == {"F2"}
    assert conf["F2"]["option_A"] == {"autre": "F1", "kappa": 0.5, "decalage": 0.1}
    assert all(c["option_B"] is None and c["option_C"] is None for c in conf.values())
    assert CF.OPTIONS_BRANCHEES == ("A",)
    a = _json("etude_ameliorations_foot.json")["championnats"]
    assert {d for d, v in a.items() for p, x in v["pistes"].items() if x.get("retenue")} == {"F2"}
    assert [p for p, x in a["F2"]["pistes"].items() if x.get("retenue")] == ["A"]
    # plus2.5 n'est recalé nulle part ; α seulement là où le 1N2 est recalé (Ligue 1, Serie A) ; Liga : recalage glissant (1133)
    assert not any("plus2.5" in c["recales"] for c in conf.values())
    assert {d for d, c in conf.items() if c["alpha"] is not None} == {"F1", "I1", "T1"}   # 1246 : + la Süper Lig (en rodage)
    assert {d for d, c in conf.items() if c["glissant"]} == {"SP1"}


def test_tous_lisent_la_meme_chaine():
    """Plus aucun ajustement ni recalage écrit à part : production, bilan, radar et série 1103 passent par la chaîne."""
    pv = _src("previsions_foot.py")
    corps = pv[pv.index("def predire_div("):pv.index("def calendrier()")]
    assert "CF.ajuster(" in corps and "CF.probas_match(" in corps
    assert "MO.ajuster(" not in corps and "V2.ajuster_v2(" not in corps and "RC.recaler(" not in corps
    for nom in ("reglages", "pistes_956", "priors_autre_division", "calibration_968"):
        f = pv[pv.index(f"def {nom}("):]
        assert f"return CF.{nom}(" in f[:f.index("\ndef ", 1)], nom
    bh = _src("bilan_historique_foot.py")
    assert "CF.rejouer_recale(" in bh and "E5.rejouer(" not in bh and "RC.recaler(" not in bh
    ef = _src("radar_foot_efficacite.py")
    assert "BH.lignes_production(div)" in ef and "E5.rejouer(" not in ef
    fa = _src("etude_face_a_face_plus25_foot.py")
    assert "CF.rejouer(" in fa and "E5.rejouer(" not in fa and "div=div" in fa


# ------------------------------------------------------------------------------------- égalité production / bilan
def _semaine(ch, saison, rang):
    """(lundi, indices des matchs) de la rang-ième semaine jouée de la saison."""
    g = {}
    for k in range(len(ch.j)):
        if ch.saison[k] == saison:
            g.setdefault(CF.lundi(int(ch.j[k])), []).append(k)
    lundi = sorted(g)[rang]
    return lundi, g[lundi]


def _compare_production_rejeu(div, ch, saison, rang, reg, rejeu):
    lundi, ks = _semaine(ch, saison, rang)
    cal = [[div, dt.date.fromordinal(int(ch.j[k])).isoformat(), "15:00", ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]]]
           for k in ks]
    prod = {(m["dom"], m["ext"]): m for m in PV.predire_div(div, reg, cal, dt.date.fromordinal(lundi), ["1n2", "plus2.5", "btts", "plus3.5"])}
    lig = {(l["dom"], l["ext"]): l for l in rejeu if l["k"] in ks}
    assert prod and set(prod) == set(lig)
    ecart = 0.0
    for c, m in prod.items():
        p = lig[c]["p"]
        ecart = max(ecart, max(abs(m["p"]["1n2"][o] - p[o]) for o in "1N2"), abs(m["p"]["plus2.5"] - p["plus"][2.5]),
                    abs(m["p"]["btts"] - p["btts"]), abs(m["p"]["plus3.5"] - p["plus"][3.5]))
    return ecart, prod, lig


def test_production_egale_rejeu_du_bilan_synthetique(synthetique, monkeypatch):
    docs, regs = synthetique
    monkeypatch.setattr(PV, "nouveaux_954", lambda: {})                 # hors sujet ici (autres modèles)
    ch = MO.Championnat(docs["F2"])
    rejeu = CF.rejouer_recale("F2", ["2324"], regs["F2"], ch)
    assert rejeu and all(l["a_priori"] for l in rejeu)                  # G et H, relégués : a priori 956 A
    for rang in (0, 3, 8):
        ecart, prod, _ = _compare_production_rejeu("F2", ch, "2324", rang, regs["F2"], rejeu)
        assert ecart < 2e-4, (rang, ecart)                              # % publiés arrondis à 4 décimales
    # contrôle négatif : l'ancien rejeu du bilan (sans a priori) s'écarte de la production pour les relégués
    ancien = [RC.recaler(l, regs["F2"]["recalage"], regs["F2"]["recales"])
              for l in E5.rejouer(ch, ["2324"], 0.0015, 15.0, 0.0, 0.25)]
    for l, a in zip(rejeu, ancien):
        a["k"], a["dom"], a["ext"] = l["k"], l["dom"], l["ext"]
    ecart, _, _ = _compare_production_rejeu("F2", ch, "2324", 0, regs["F2"], ancien)
    assert ecart > 1e-3


def test_hors_ligue_2_le_rejeu_est_celui_d_avant(synthetique):
    docs, regs = synthetique
    ch = MO.Championnat(docs["F1"])
    L = CF.rejouer("F1", ch, ["2324"], regs["F1"])
    ref = E5.rejouer(ch, ["2324"], 0.0015, 15.0, 0.2, 0.0)
    assert len(L) == len(ref) == 56 and not any(l["a_priori"] for l in L)
    for a, b in zip(L, ref):
        assert a["p"]["1"] == b["p"]["1"] and a["p"]["plus"][2.5] == b["p"]["plus"][2.5] and a["nv"] == b["nv"]
        assert (a["r"], a["tot"], a["btts"]) == (b["r"], b["tot"], b["btts"])


def test_rejeu_sans_fuite(synthetique):
    docs, regs = synthetique
    L = CF.rejouer("F2", MO.Championnat(docs["F2"]), ["2324"], regs["F2"])
    coupe = "2023-10-14"
    docs["F2"]["saisons"]["2324"] = [m[:4] + [6, 0] + m[6:] if m[0] >= coupe else m for m in docs["F2"]["saisons"]["2324"]]
    L2 = CF.rejouer("F2", MO.Championnat(docs["F2"]), ["2324"], regs["F2"])
    ch = MO.Championnat(docs["F2"])
    for a, b in zip(L, L2):
        if dt.date.fromordinal(int(ch.j[a["k"]])).isoformat() <= coupe:
            assert a["p"] == b["p"]
    assert any(a["p"] != b["p"] for a, b in zip(L, L2))


def test_bilan_radar_et_serie_1103_par_la_chaine(synthetique, monkeypatch):
    docs, regs = synthetique
    monkeypatch.setattr(E5, "JUGEMENT", ["2324"])
    b = BH.bilan_div("F2", regs["F2"])
    F = CF.rejouer_recale("F2", ["2324"], regs["F2"])
    assert b["n"] == len(F) == 56 and b["a_priori_956"] is True and b["publiables"] == ["1n2", "plus3.5", "btts"]
    assert b["brier_1n2"] == round(float(np.mean([sum((l["p"][o] - (l["r"] == o)) ** 2 for o in "1N2") for l in F])), 4)
    assert set(b["marches"]) == {"plus3.5", "btts"}
    R_ = EF.lignes_rejeu_div("F2")
    assert len(R_["1n2"]) == 56
    # la série 1103 : mêmes % que le bilan (ligne à ligne), a priori compris
    P, L = FA.algo_previsions(docs["F2"], {"xi": 0.0015, "pen": 15.0, "delta": 0.0, "w_C": 0.25}, "C",
                              regs["F2"]["recalage"], regs["F2"]["recales"], ["2324"], div="F2")
    assert [l["p"] for l in L] == [l["p"] for l in F]
    assert set(P) == {(l["s"], l["dom"], l["ext"]) for l in F}


# ------------------------------------------------------------------------------------- fichiers figés (données réelles)
def test_production_egale_rejeu_du_bilan_ligue_2_reelle(monkeypatch):
    """Données réelles (foot/brut, aucune cote) : la production lancée un lundi de 2025-26 redonne les % du rejeu du
    bilan public pour la semaine, a priori des relégués de Ligue 1 compris."""
    monkeypatch.setattr(PV, "nouveaux_954", lambda: {})
    reg = CF.reglages()["F2"]
    ch = MO.Championnat(CO.charger("F2"))
    rejeu = CF.rejouer_recale("F2", ["2526"], reg, ch)
    assert rejeu and all(l["a_priori"] for l in rejeu)
    for rang in (1, 20):
        ecart, prod, lig = _compare_production_rejeu("F2", ch, "2526", rang, reg, rejeu)
        assert ecart < 2e-4, (rang, ecart)


def test_bilan_fige_reproductible():
    """Le bilan public du dépôt est exactement celui de la chaîne de production (les 7 championnats)."""
    doc = _json("bilan_historique_foot.json")
    assert doc["paquet"] == 949 and doc["chaine"] == 1108
    regs = CF.reglages()
    for d in CO.DIVS:
        assert BH.bilan_div(d, regs[d]) == doc["championnats"][d], d
    f2 = doc["championnats"]["F2"]
    assert f2["a_priori_956"] is True and not any(doc["championnats"][d]["a_priori_956"] for d in CO.DIVS if d != "F2")
    # 1219 : buts attendus de fin de saison en Ligue 2 (0,643 → 0,6428 ; plus de 3,5 0,188 → 0,1874 ; les deux marquent 0,2491 → 0,2482)
    # (1220, enjeux de fin de saison en Ligue 2, remplacée par 1221 où rien n'est retenu : rien ne change ici)
    assert (f2["n"], f2["brier_1n2"], f2["brier_1n2_naif"], f2["favori_gagne"]) == (1370, 0.6428, 0.6544, 44.5)
    assert (f2["marches"]["plus3.5"]["brier"], f2["marches"]["btts"]["brier"]) == (0.1874, 0.2482)
    assert not re.search(r"\b(cotes?|pinnacle|odds)\b", json.dumps(doc, ensure_ascii=False), re.I)


def test_table_radar_alignee():
    T = _json("radar_foot_efficacite.json")
    assert T["paquet"] == 1102 and T["chaine"] == 1108 and len(T["couples"]) == 56
    # 1215 / 1219 (nul de Serie A, buts attendus) : 18 → 21 couples (Bundesliga 1N2 et plus de 3,5, Championship plus de 1,5)
    # 1222 (ρ fixe en Serie A et en Liga) : 21 → 22 couples (Liga plus de 1,5)
    assert "F2:1N" in T["passent"] and "F2:N2" in T["passent"] and len(T["passent"]) == 22 and "SP1:plus1.5" in T["passent"]
    assert {"D1:1n2", "D1:plus3.5", "E1:plus1.5"} <= set(T["passent"])
    c = {(x["div"], x["critere"]): x for x in T["couples"]}
    assert c[("F2", "1n2")]["brier"] == 0.6428 and not c[("F2", "1n2")]["passe"]
    L = EF.lignes_rejeu_div("F2")                                     # la table relit bien le rejeu aligné
    for crit in ("1n2", "1N"):
        x = EF.juger_couple("F2", crit, L[crit], [], True)
        assert (x["n"], x["brier"], x["brier_naif"], x["ic"], x["cal_max"], x["passe"]) == \
               (c[("F2", crit)]["n"], c[("F2", crit)]["brier"], c[("F2", crit)]["brier_naif"], c[("F2", crit)]["ic"],
                c[("F2", crit)]["cal_max"], c[("F2", crit)]["passe"])
