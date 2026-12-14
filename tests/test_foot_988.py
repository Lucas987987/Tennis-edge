# -*- coding: utf-8 -*-
"""Paquet 988 : la suite du foot « le plus complet possible » — score à 90 minutes en coupe (honnêteté des bilans),
pages Google des matchs de coupe et des clubs connus par les coupes, vue Équipe avec les matchs de coupe, classements
des championnats ajoutés (saisons d'été), joueurs des saisons passées, records de la saison."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import classements_foot as CL  # noqa: E402
import collecte_foot as CO  # noqa: E402
import espn_foot as ES  # noqa: E402
import pages_foot as PG  # noqa: E402
import previsions_foot as PV  # noqa: E402
import reglementaire_foot as RG  # noqa: E402
import test_foot_coupes_987 as T7  # noqa: E402

INTERDITS = ("marché", "pinnacle", "value", "à parier", "bet on")
COUPES = PV.COUPES


def _proche(a, b, tol=1e-9):
    return abs(float(a) - float(b)) <= tol


# ------------------------------------------------------------------ 1. le score à 90 minutes : la règle
def test_regle_ecrite_avant_le_code():
    doc = RG.__doc__
    for bout in ("RÈGLE (écrite avant le code", "TEMPS RÉGLEMENTAIRE", "inclut la prolongation", "linescores", "minute ≤ 90",
                 "ÉCARTÉ DU JUGEMENT", "COMPTÉ", "On ne devine jamais", "QUALIFICATION", "ne sont PAS relancées", "Impact attendu"):
        assert bout in doc, bout
    assert doc.index("RÈGLE (écrite avant le code") < doc.index("Fonctions pures")
    for d in (PV.__doc__, PV.suivre.__doc__, PV.issue_suivi.__doc__):
        assert "90" in d and "prolongation" in d
    assert "reglementaire_foot" in PV.suivre.__doc__ and "écarté" in PV.suivre.__doc__
    assert RG.PROLONGATION == ("ap", "tab")


def test_score_a_90_minutes_fonctions_pures():
    # (a) le score par période : au moins trois périodes dont la somme redonne le score final
    assert RG.depuis_periodes([[1, 0, 1, 0], [0, 1, 0, 0]], [2, 1]) == [1, 1]
    assert RG.depuis_periodes([[1, 0, 1], [0, 1, 0]], [2, 1]) == [1, 1]
    assert RG.depuis_periodes([[1, 1], [0, 1]], [2, 1]) is None                      # deux périodes : la prolongation est peut-être fondue
    assert RG.depuis_periodes([[1, 0, 0], [0, 1, 0]], [2, 1]) is None                # la somme ne redonne pas le score
    assert RG.depuis_periodes([[1, None, 1], [0, 1, 0]], [2, 1]) is None and RG.depuis_periodes(None, [2, 1]) is None
    assert RG.depuis_periodes([[1, 0, 1], [0, 1, 0]], None) is None
    # (b) la liste complète des buts
    buts = [("dom", 12), ("ext", 90), ("dom", 105), ("dom", 119)]
    assert RG.depuis_buts(buts, [3, 1]) == [1, 1]
    assert RG.depuis_buts(buts[:3], [3, 1]) is None and RG.depuis_buts(buts + [("", 30)], [3, 1]) is None
    assert RG.depuis_buts([("dom", None), ("dom", 3), ("dom", 4), ("ext", 5)], [3, 1]) is None
    assert RG.depuis_buts([], [0, 0]) == [0, 0] and RG.depuis_buts([], [1, 1]) is None
    # la règle : sans prolongation le score final ; avec, le score relevé ; sinon écarté (0-0 reste 0-0)
    assert RG.score_90([2, 1]) == ([2, 1], False) and RG.score_90([2, 1], None, [1, 1]) == ([2, 1], False)
    assert RG.score_90([2, 1], "ap", [1, 1]) == ([1, 1], True) and RG.score_90([2, 1], "tab", [1, 1]) == ([1, 1], True)
    assert RG.score_90([2, 1], "ap") == (None, True) and RG.score_90([0, 0], "tab") == ([0, 0], True)
    assert RG.score_90([2, 1], "ap", [3, 1]) == (None, True)                         # un score à 90 min au-dessus du final : refusé
    assert RG.score_90([2, 1], "ap", ["a", 1]) == (None, True) and RG.score_90(None, "ap") == (None, True)
    assert RG.score_90("x") == (None, False)


def test_espn_score_a_90_minutes():
    ev, but = T7._ev, T7._but
    lin = lambda *v: {"linescores": [{"value": x} for x in v]}                                       # noqa: E731
    j = {"events": [
        ev("1", "2027-03-10", "A", "B", 2, 1, [], nom="STATUS_FINAL_AET", h=lin(1, 0, 0, 1), a=lin(0, 1, 0, 0)),          # périodes
        ev("2", "2027-03-10", "C", "D", 3, 1, [but("12'", "1", "X"), but("90'+4'", "2", "Y"), but("105'+1'", "1", "X"),
                                               but("119'", "1", "Z")], nom="STATUS_FINAL_AET"),                            # liste des buts
        ev("3", "2027-03-10", "E", "F", 2, 2, [but("10'", "1", "X")], nom="STATUS_FINAL_PEN", h={"shootoutScore": 5}, a={"shootoutScore": 4}),
        ev("4", "2027-03-10", "G", "H", 0, 0, [], nom="STATUS_FINAL_PEN", h={"shootoutScore": 3}, a={"shootoutScore": 4}),
        ev("5", "2027-03-10", "I", "J", 2, 1, [but("12'", "1", "X"), but("50'", "2", "Y"), but("88'", "1", "X")]),         # sans prolongation
        ev("6", "2027-03-10", "K", "L", 1, 1, [but("12'", "1", "X"), but("80'", "2", "Y"), but("120'", "1", "T", shootout=True)],
           nom="STATUS_FINAL_PEN", h={"shootoutScore": 4}, a={"shootoutScore": 2}),
        ev("7", "2027-03-10", "M", "N", 1, 0, [but("100'", "1", "X")], nom="STATUS_FINAL_AET", etat="in")]}
    L = {e["id"]: e.get("det", {}) for e in ES.lire(j)}
    assert L["1"]["fin"] == "ap" and L["1"]["s90"] == [1, 1]
    assert L["2"]["fin"] == "ap" and L["2"]["s90"] == [1, 1] and len(L["2"]["ev"]) == 4
    assert L["3"]["fin"] == "tab" and "s90" not in L["3"] and L["3"]["tab"] == [5, 4]     # liste incomplète : jamais deviné
    assert L["4"]["fin"] == "tab" and L["4"]["s90"] == [0, 0]
    assert "fin" not in L["5"] and "s90" not in L["5"]
    assert L["6"]["s90"] == [1, 1] and L["6"]["tab"] == [4, 2]                             # les tirs au but ne sont pas des buts
    assert "s90" not in L["7"]                                                             # match pas terminé


def _doc_coupes():
    """Trois matchs de coupe : sans prolongation, prolongation au score à 90 min connu, prolongation sans score connu."""
    return {"matchs": {"CL": {"10": ["2027-03-09T20:00Z", "Alpha", "Bravo", 2, 0, "post"],
                              "11": ["2027-03-10T20:00Z", "Charlie", "Delta", 2, 1, "post", "ap", [1, 1]],
                              "12": ["2027-03-10T20:00Z", "Echo", "Fox", 1, 2, "post", "tab", None],
                              "13": ["2027-03-11T20:00Z", "Golf", "Hotel", 0, 0, "post", "tab", None],
                              "14": ["2027-03-17T20:00Z", "India", "Juliet", None, None, "pre"]},
                       "EL": {"20": ["2027-03-11T20:00Z", "Kilo", "Lima", 3, 3, "post"]}}}


def test_collecte_et_sources_de_la_prolongation(tmp_path, monkeypatch):
    monkeypatch.setattr(ES, "F_COUPES", str(tmp_path / "coupes.json.gz"))
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "coupes_details.json.gz"))
    monkeypatch.setattr(ES, "PAQUETS_COUPES", 0)
    monkeypatch.setattr(ES, "PAQUETS_DETAILS", 0)
    ev, but = T7._ev, T7._but
    auj = dt.date(2027, 3, 14)

    def get(u):
        if "-" in u.split("dates=")[-1]:
            return None
        if "uefa.champions/" in u and "dates=202703" in u:
            return {"events": [ev("11", "2027-03-10", "Charlie", "Delta", 2, 1, [but("30'", "1", "X"), but("70'", "2", "Y"), but("101'", "1", "X")],
                                  nom="STATUS_FINAL_AET"),
                               ev("12", "2027-03-10", "Echo", "Fox", 1, 2, [], nom="STATUS_FINAL_PEN", h={"shootoutScore": 2}, a={"shootoutScore": 4}),
                               ev("10", "2027-03-09", "Alpha", "Bravo", 2, 0, [])]}
        return {"events": []}
    assert ES.coupes(get, auj, "2027-03-14T10:00Z") == 0
    mm = ES.charger_coupes()["matchs"]["CL"]
    assert mm["11"] == ["2027-03-10T19:00Z", "Charlie", "Delta", 2, 1, "post", "ap", [1, 1]]         # prolongation + score à 90 minutes
    assert mm["12"][6:] == ["tab", None] and len(mm["10"]) == 6                                      # sans prolongation : rien de plus
    assert ES.details_coupes(get, auj) == 0
    det = ES.charger_details()
    assert det["v"] == 988 and det["matchs"]["CL"]["11"]["s90"] == [1, 1] and det["matchs"]["CL"]["11"]["fin"] == "ap"
    ES.reinitialiser()
    # un fichier de détails d'avant le 988 est relu une fois (pour « s90 »)
    import gzip
    with gzip.open(ES.F_DETAILS, "wt", encoding="utf-8") as f:
        json.dump({"jusqua": {"CL": "2027-02-01"}, "matchs": {"CL": {"1": {"mt": [0, 0]}}}, "resumes": {}}, f)
    monkeypatch.setattr(ES, "PAQUETS_DETAILS", 1)
    assert ES.details_coupes(get, auj) == 0
    d2 = ES.charger_details()
    assert d2["v"] == 988 and d2["jusqua"]["CL"] == "2011-07-31" and d2["matchs"]["CL"]["1"] == {"mt": [0, 0]}
    ES.reinitialiser()
    # les deux sources : la 7e et la 8e valeur du match, sinon le fichier des détails
    doc = _doc_coupes()
    P = RG.prolongations(doc, {"matchs": {"CL": {"12": {"fin": "tab", "s90": [1, 1]}, "10": {"mt": [1, 0]}}, "EL": {"20": {"fin": "ap"}}}}, COUPES)
    assert P == {("CL", "11"): {"fin": "ap", "s90": [1, 1]}, ("CL", "12"): {"fin": "tab", "s90": [1, 1]}, ("CL", "13"): {"fin": "tab"},
                 ("EL", "20"): {"fin": "ap"}}
    D = PV.details_coupes(doc, {"matchs": {"CL": {"10": {"mt": [1, 0]}, "12": {"tab": [2, 4], "qual": "ext"}}}})
    assert D == {"CL:2027-03-09:Alpha:Bravo": {"mt": [1, 0]}, "CL:2027-03-10:Charlie:Delta": {"fin": "ap", "s90": [1, 1]},
                 "CL:2027-03-10:Echo:Fox": {"tab": [2, 4], "qual": "ext", "fin": "tab"}, "CL:2027-03-11:Golf:Hotel": {"fin": "tab"}}
    # pour les études à venir : les matchs au score à 90 minutes, les matchs sans score connu écartés et comptés
    ms, compte = RG.matchs_joues_90(doc, None, COUPES)
    assert compte == {"prolongations": 3, "ecartes": 1} and len(ms) == 4
    par = {(m["dom"], m["ext"]): m for m in ms}
    assert (par[("Charlie", "Delta")]["x"], par[("Charlie", "Delta")]["y"]) == (1, 1) and par[("Charlie", "Delta")]["final"] == [2, 1]
    assert par[("Charlie", "Delta")]["prol"] == "ap" and ("Echo", "Fox") not in par and "final" not in par[("Alpha", "Bravo")]
    assert (par[("Golf", "Hotel")]["x"], par[("Golf", "Hotel")]["y"]) == (0, 0)
    import etude_coupes_foot as EC
    anciens = EC.matchs_joues(doc, COUPES)                                                # l'étude déjà jugée n'est pas touchée
    assert len(anciens) == 5 and set(anciens[0]) == set(par[("Alpha", "Bravo")]) == {"coupe", "o", "L", "s", "dom", "ext", "x", "y"}


# ------------------------------------------------------------------ 2. le suivi juge sur le score à 90 minutes
def _suivi():
    p = {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}, "plus2.5": 0.6, "btts": 0.55, "score_exact": {"1-1": 0.2, "2-1": 0.1, "autre": 0.7},
         "qualif": 0.6, "mt_1n2": {"1": 0.4, "N": 0.4, "2": 0.2}}
    nv = {"1": 0.45, "N": 0.27, "2": 0.28, "plus2.5": 0.5, "btts": 0.5}
    base = lambda dom, ext, date: {"div": "CL", "date": date, "heure": "20:00", "debut": f"{date}T20:00Z", "dom": dom, "ext": ext,   # noqa: E731
                                   "p": json.loads(json.dumps(p)), "buts": [1.5, 1.0], "nv": dict(nv)}
    return {"CL:2027-03-09:Alpha:Bravo": base("Alpha", "Bravo", "2027-03-09"), "CL:2027-03-10:Charlie:Delta": {**base("Charlie", "Delta", "2027-03-10"), "aller": [0, 0]},
            "CL:2027-03-10:Echo:Fox": base("Echo", "Fox", "2027-03-10"), "CL:2027-03-11:Golf:Hotel": base("Golf", "Hotel", "2027-03-11"),
            "F1:2027-03-10:Lens:Nice": {**base("Lens", "Nice", "2027-03-10"), "div": "F1"}}


def test_suivi_juge_sur_le_score_a_90_minutes():
    doc = _doc_coupes()
    res = {**PV.resultats_coupes(doc), "F1:2027-03-10:Lens:Nice": [2, 1]}
    assert res["CL:2027-03-10:Charlie:Delta"] == [2, 1]                                   # le score affiché reste le score final
    det = PV.details_coupes(doc, {"matchs": {"CL": {"12": {"tab": [2, 4]}}}})
    suivi = PV.suivre(_suivi(), [], "2027-03-14T10:00Z", res, det)
    cd, ef, gh, ab, f1 = (suivi[k] for k in ("CL:2027-03-10:Charlie:Delta", "CL:2027-03-10:Echo:Fox", "CL:2027-03-11:Golf:Hotel",
                                             "CL:2027-03-09:Alpha:Bravo", "F1:2027-03-10:Lens:Nice"))
    assert cd["score"] == [2, 1] and cd["details"] == {"fin": "ap", "s90": [1, 1]} and "details" not in ab and "details" not in f1
    # prolongation, score à 90 min connu (1-1) : nul, pas plus de 2,5 buts, score exact 1-1 ; la qualification garde le score final
    assert PV.issue_suivi("1n2", cd) == "N" and PV.issue_suivi("plus2.5", cd) is False and PV.issue_suivi("btts", cd) is True
    assert PV.issue_suivi("score_exact", cd) == "1-1" and PV.issue_suivi("qualif", cd) is True          # cumul sur le score FINAL : 2-1 + aller 0-0
    assert RG.score_juge(cd, COUPES) == [1, 1] and not RG.ecarte(cd, COUPES)
    # prolongation sans score à 90 min connu : écarté du jugement, compté
    assert PV.issue_suivi("1n2", ef) is None and PV.issue_suivi("plus2.5", ef) is None and PV.issue_suivi("score_exact", ef) is None
    assert RG.ecarte(ef, COUPES) and ef["details"]["tab"] == [2, 4]
    assert PV.issue_suivi("1n2", gh) == "N" and not RG.ecarte(gh, COUPES)                  # 0-0 après prolongation : 0-0 à 90 minutes
    # sans prolongation, et en championnat : comme avant
    assert PV.issue_suivi("1n2", ab) == "1" and PV.issue_suivi("1n2", f1) == "1" and PV.issue_suivi("plus2.5", f1) is True
    assert RG.score_juge({**f1, "details": {"fin": "ap"}}, COUPES) == [2, 1]              # la règle ne touche que les coupes
    b = PV.bilan_direct(suivi)
    cl = b["CL"]
    assert cl["n"] == 4 and cl["n_1n2"] == 3 and cl["prolongation_ecartes"] == 1 and "prolongation_ecartes" not in b["F1"]
    assert _proche(cl["favori_gagne"], 33.3, 0.05)                                         # Alpha gagne ; deux nuls à 90 minutes
    assert cl["marches"]["plus2.5"]["n"] == 3 and _proche(cl["marches"]["plus2.5"]["vu_juste"], 0.0)
    assert cl["marches"]["qualif"]["n"] >= 1 and cl["marches"]["score_exact"]["n"] == 3
    json.dumps(b, allow_nan=False)
    # la vue du fantôme et de la règle de retrait : le score à 90 minutes, sans le match écarté
    vue = RG.suivi_90(suivi, COUPES)
    assert vue["CL:2027-03-10:Charlie:Delta"]["score"] == [1, 1] and "CL:2027-03-10:Echo:Fox" not in vue
    assert vue["F1:2027-03-10:Lens:Nice"] is f1 and suivi["CL:2027-03-10:Charlie:Delta"]["score"] == [2, 1]   # le suivi n'est pas modifié
    assert PV.retraits(suivi) == {}
    gros = {f"CL:{i}": {**cd, "debut": f"2027-03-10T20:{i % 60:02d}Z", "p": {"1n2": {"1": 0.98, "N": 0.01, "2": 0.01}}} for i in range(150)}
    assert PV.retraits(gros) == {"CL": ["1n2"], "_paliers": {"CL:1n2": 150}}               # nul à 90 min : le « 1 » annoncé est faux
    gros_ef = {f"CL:{i}": {**ef, "debut": f"2027-03-10T20:{i % 60:02d}Z"} for i in range(150)}
    assert PV.retraits(gros_ef) == {}                                                      # écartés : jamais jugés
    # ce que la page reçoit : le score final, « prol », le score à 90 minutes, les tirs au but
    fini = {m["id"]: m for m in PV.termines(suivi, dt.date(2027, 3, 14), "2027-03-14T10:00Z")}
    assert fini["CL:2027-03-10:Charlie:Delta"]["prol"] == "ap" and fini["CL:2027-03-10:Charlie:Delta"]["s90"] == [1, 1]
    assert fini["CL:2027-03-10:Echo:Fox"]["prol"] == "tab" and "s90" not in fini["CL:2027-03-10:Echo:Fox"] and fini["CL:2027-03-10:Echo:Fox"]["tab"] == [2, 4]
    assert "prol" not in fini["CL:2027-03-09:Alpha:Bravo"] and "prol" not in fini["F1:2027-03-10:Lens:Nice"]
    # les détails d'un match de coupe se complètent quand la collecte en apporte (le score à 90 minutes arrive après)
    s2 = PV.suivre(suivi, [], "2027-03-15T10:00Z", res, {**det, "CL:2027-03-10:Echo:Fox": {"fin": "tab", "s90": [1, 1], "tab": [9, 9]}})
    assert s2["CL:2027-03-10:Echo:Fox"]["details"] == {"tab": [2, 4], "fin": "tab", "s90": [1, 1]} and PV.issue_suivi("1n2", s2["CL:2027-03-10:Echo:Fox"]) == "N"


# ------------------------------------------------------------------ 3. classements des championnats ajoutés, clubs, records
def _ligue(equipes, debut, n=None, pas=7):
    L = []
    for t, (a, b) in enumerate((a, b) for a in equipes for b in equipes if a != b):
        if n is not None and t >= n:
            break
        L.append([(debut + dt.timedelta(days=t * pas)).isoformat(), "", a, b, (t * 3 + 1) % 4, (t * 5) % 3] + [None] * 12)
    return L


def test_saison_d_ete_et_championnats_ajoutes(tmp_path, monkeypatch):
    nor = {"div": "NOR", "saisons": {"2526": _ligue(["Bodo", "Brann", "Molde", "Viking"], dt.date(2026, 3, 15), 6),
                                     "2627": _ligue(["Bodo", "Brann", "Molde", "Viking"], dt.date(2026, 7, 5), 12),
                                     "2425": _ligue(["Bodo", "Brann", "Molde", "Viking"], dt.date(2025, 4, 1), 12)}}
    aut = {"div": "AUT", "saisons": {"2627": _ligue(["Salzbourg", "Graz", "Vienne", "Linz"], dt.date(2026, 8, 1), 12)}}
    cro = {"div": "CRO", "source": "espn", "saisons": {"2627": _ligue(["Zagreb", "Split", "Rijeka", "Osijek"], dt.date(2026, 8, 2), 10)}}
    # la saison affichée : année civile pour un championnat d'été, avec repli sur l'année précédente tant que rien n'est joué
    L, et = CL.saison_affichee(nor, dt.date(2026, 12, 14), True)
    assert et == "2026" and len(L) == 18 and all(r[0][:4] == "2026" for r in L)                      # à cheval sur deux étiquettes football-data
    L2, et2 = CL.saison_affichee(nor, dt.date(2027, 2, 1), True)
    assert et2 == "2026" and L2 == L                                                                 # pas encore de match en 2027 : le classement final 2026
    assert CL.saison_affichee(nor, dt.date(2028, 2, 1), True) == ([], "2028")                        # jamais plus ancien que l'année précédente
    L3, et3 = CL.saison_affichee(nor, dt.date(2026, 5, 1), True)
    assert et3 == "2026" and 0 < len(L3) < 18 and max(r[0] for r in L3) <= "2026-05-01"
    assert CL.saison_affichee(aut, dt.date(2026, 12, 14))[1] == "2026-27" and CL.etiquette_saison(1999) == "1999-00"
    # les blocs du site : « new leagues » et championnats lus sur ESPN, classement et statistiques seulement
    docs, doc_c, noms, dj = T7._monde_site(tmp_path)
    docs.update({"NOR": nor, "AUT": aut, "CRO": cro})
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "absent.json.gz"))
    monkeypatch.setattr(CO, "DIVS_DONNEES", {"P1": "Liga Portugal"})
    charger = lambda d: docs.get(d, {"div": d, "saisons": {}})                                       # noqa: E731
    ctx = PV.contexte_stats(doc_c, noms, {"parametres": {"decalages": {"F1": {"att": 0.0, "def": 0.0}}}}, charger=charger)
    P = PV.competitions(dt.date(2026, 12, 14), noms, doc_c, dj, ctx, charger=charger)
    assert set(P) == {"F1", "NOR", "AUT", "CRO", "CL", "EL"}
    assert P["NOR"]["saison"] == "2026" and P["NOR"]["ete"] is True and len(P["NOR"]["classement"]) == 4 and P["NOR"]["stats"]["n"] == 18
    assert P["NOR"]["nom"] == "Eliteserien" and P["CRO"]["nom"] == "HNL croate" and P["AUT"]["saison"] == "2026-27" and "ete" not in P["AUT"]
    for k in ("NOR", "AUT", "CRO"):
        assert "resultats" not in P[k] and "joueurs" not in P[k] and "records" not in P[k] and sum(r["j"] for r in P[k]["classement"]) == 2 * P[k]["stats"]["n"]
    assert P["F1"]["saison"] == "2026-27" and P["CL"]["saison"] == "2026-27"
    P2 = PV.competitions(dt.date(2027, 2, 1), noms, doc_c, dj, ctx, charger=charger)
    assert P2["NOR"]["saison"] == "2026" and P2["NOR"]["classement"] == P["NOR"]["classement"]
    json.dumps(P, allow_nan=False)
    # clubs des coupes reliés à leur championnat, bilan européen des clubs de la coupe
    cl = P["CL"]
    assert cl["clubs"] == {"Paris Saint-Germain": ["F1", "Paris SG"]} and "clubs" not in P["EL"]
    assert set(cl["europe"]) >= {"Almaty", "Paris Saint-Germain", "Club 0"} and cl["europe"]["Almaty"]["n"] == cl["europe"]["Paris Saint-Germain"]["n"]
    eu = cl["europe"]["Almaty"]
    assert eu["n"] == eu["v"] + eu["nuls"] + eu["d"] and eu["saisons"] == 2
    assert P["F1"]["europe"]["Paris SG"]["n"] == cl["europe"]["Paris Saint-Germain"]["n"]
    # sans contexte : aucun lien, sans erreur
    assert "clubs" not in PV.competitions(dt.date(2026, 12, 14), noms, doc_c, dj, None, charger=charger)["CL"]


def test_records_de_la_saison():
    ms = [("2026-08-01", "A", "B", 1, 0), ("2026-08-08", "A", "C", 2, 0), ("2026-08-15", "D", "A", 0, 3), ("2026-08-22", "A", "B", 1, 1),
          ("2026-08-29", "C", "D", 5, 4), ("2026-09-05", "B", "D", 4, 1), ("2026-09-12", "C", "B", 0, 3), ("2026-09-19", "D", "C", 0, 0)]
    r = CL.records(ms)
    assert r["ecart"] == ["2026-09-05", "B", "D", 4, 1]                    # écart de 3 : trois matchs, celui qui a le plus de buts (4-1)
    assert r["buts"] == ["2026-08-29", "C", "D", 5, 4]
    assert r["series"]["victoires"] == ["A", 3, "2026-08-01", "2026-08-15"] and r["series"]["invaincu"] == ["A", 4, "2026-08-01", "2026-08-22"]
    assert r["series"]["sans_victoire"][0] == "D" and r["series"]["sans_victoire"][1] == 4
    assert CL.records([]) == {} and CL.records([("2026-08-01", "A", "B", None, 0)]) == {}
    assert "series" not in CL.records([("2026-08-01", "A", "B", 1, 0)]) and CL.SERIE_MIN == 2
    json.dumps(r, allow_nan=False)


def test_records_departage_de_la_plus_large_victoire():
    r = CL.records([("2026-08-01", "A", "B", 3, 0), ("2026-08-02", "C", "D", 1, 4), ("2026-08-03", "E", "F", 4, 1)])
    assert r["ecart"] == ["2026-08-02", "C", "D", 1, 4]                    # même écart : le plus de buts, puis le plus ancien


# ------------------------------------------------------------------ 4. joueurs des saisons passées
def test_joueurs_des_saisons_passees(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ES, "F_JOUEURS_HIST", str(tmp_path / "joueurs_historique.json.gz"))
    monkeypatch.setattr(ES, "LIGUES", {"F1": "fra.1"})
    monkeypatch.setattr(ES, "COUPES", {"CL": "uefa.champions", "CDF": "fra.coupe_de_france"})
    monkeypatch.setattr(ES, "PREMIERE_SAISON_JOUEURS", 2024)
    monkeypatch.setattr(ES, "PAQUETS_JOUEURS_HIST", 13)
    monkeypatch.setattr(ES, "BUDGET_RESUMES_HIST", 1)
    ev, but = T7._ev, T7._but
    auj = dt.date(2026, 12, 14)
    assert ES.saisons_passees(auj) == ["2526", "2425"] and ES.saisons_passees(dt.date(2026, 6, 30)) == ["2425"]
    vus, resumes = [], []

    def get(u):
        vus.append(u)
        if "summary?event=" in u:
            resumes.append(u)
            return {"header": {"competitions": [{"status": {"type": {"completed": True}}, "competitors": [
                {"homeAway": "home", "id": "1", "score": "2"}, {"homeAway": "away", "id": "2", "score": "1"}]}]},
                "keyEvents": [{"type": {"text": "Goal"}, "scoringPlay": True, "clock": {"displayValue": "9'"}, "team": {"id": "1"},
                               "participants": [{"athlete": {"displayName": "Buteur"}}, {"athlete": {"displayName": "Passeur"}}]}]}
        if "-" in u.split("dates=")[-1]:
            return None
        if "fra.1" in u and "dates=202510" in u:
            return {"events": [ev("55", "2025-10-04", "Lens FC", "Nice", 2, 1, [but("9'", "1", "Buteur"), but("30'", "1", "Buteur", penaltyKick=True),
                                                                                 but("50'", "2", "Niçois"),
                                                                                 {"type": {"text": "Yellow Card"}, "clock": {"displayValue": "61'"}, "team": {"id": "2"},
                                                                                  "yellowCard": True, "athletesInvolved": [{"displayName": "Rugueux"}]}]),
                               ev("56", "2025-10-05", "Lyon", "Brest", 0, 0, []),
                               ev("57", "2025-10-05", "Nantes", "Lens FC", 0, 1, [but("77'", "2", "Buteur", ownGoal=True)]),
                               ev("58", "2025-10-06", "Paris", "Lille", 1, 0, [], etat="pre")]}
        if "fra.1" in u and "dates=202511" in u:
            return {"events": [ev("60", "2025-11-01", "Nice", "Lens FC", 0, 1, [but("12'", "2", "Buteur")])]}
        return {"events": []}
    assert ES.joueurs_historique(get, auj) == 0                      # 13 tranches : toute la saison 2025-26 de la Ligue 1
    doc = ES.charger_joueurs_historique()
    assert doc["jusqua"]["F1"]["2526"] == "2026-07-01" and "2526" not in doc["jusqua"].get("CL", {}) or doc["jusqua"]["CL"].get("2526", "") < "2026-07-01"
    t = doc["saisons"]["F1"]["2526"]
    assert t["m"] == 4 and t["n"] == 3 and t["buts"] == {"Buteur\tLens FC": [3, 1], "Niçois\tNice": [1, 0]}      # contre son camp : à personne
    assert t["jaunes"] == {"Rugueux\tNice": 1} and "rouges" not in t
    assert t["pm"] == 1 and t["passes"] == {"Passeur\tNice": 1} and len(resumes) == 1             # un résumé par passage (budget), le plus récent d'abord
    assert sum(len(v) for v in doc["attente"]["F1"].values()) == 1                                # l'autre match à buts attend son tour
    assert "CDF" not in doc["saisons"] and not any("coupe_de_france" in u for u in vus)
    n0 = len(vus)
    assert ES.joueurs_historique(get, auj) == 0                      # deuxième passage : la Ligue des champions 2025-26, puis la suite
    doc = ES.charger_joueurs_historique()
    assert doc["saisons"]["F1"]["2526"]["m"] == 4 and doc["saisons"]["F1"]["2526"]["buts"]["Buteur\tLens FC"] == [3, 1]   # rien n'est compté deux fois
    assert doc["jusqua"]["CL"]["2526"] == "2026-07-01" and len(vus) > n0 and not any("fra.1" in u and "summary" not in u for u in vus[n0:])
    assert doc["saisons"]["F1"]["2526"]["pm"] == 2 and not doc["attente"].get("F1")
    for _ in range(3):
        ES.joueurs_historique(get, auj)
    doc = ES.charger_joueurs_historique()
    assert all(doc["jusqua"][c][s] > f"20{s[2:]}-06-30" for c in ("F1", "CL") for s in ("2526", "2425"))
    n1 = len(vus)
    assert ES.joueurs_historique(get, auj) == 0 and len(vus) == n1   # tout est lu : plus aucune requête
    assert "saisons lues en entier" in capsys.readouterr().out
    ES.reinitialiser()
    # ce que le site publie : seulement les saisons lues en entier, les meilleurs par saison, le palmarès des équipes
    table = {"Lens FC": "Lens"}
    sp = CL.saisons_passees(doc["saisons"]["F1"], doc["jusqua"]["F1"], lambda n: table.get(n, n), {"Lens", "Nice"})
    assert list(sp) == ["2526"]                                      # 2024-25 : aucun match avec chronologie → pas publiée
    b = sp["2526"]
    assert b["buteurs"] == [["Buteur", "Lens", 3, 1], ["Niçois", "Nice", 1, 0]] and b["passeurs"] == [["Passeur", "Lens", 1], ["Passeur", "Nice", 1]]
    assert b["jaunes"] == [["Rugueux", "Nice", 1]] and b["rouges"] == [] and (b["m"], b["n"], b["pm"]) == (4, 3, 2)
    assert b["equipes"] == {"Lens": [["Buteur", 3, 1]], "Nice": [["Niçois", 1, 0]]}
    assert CL.saisons_passees(doc["saisons"]["F1"], {"2526": "2026-03-01"}) == {}                 # saison pas lue en entier : rien
    assert CL.saisons_passees({}, {}) == {} and CL.saisons_passees(None, None) == {} and CL.saisons_passees({"x": 1, "2526": "abîmé"}, {"2526": "2026-07-01"}) == {}
    gros = {f"{a % 100:02d}{(a + 1) % 100:02d}": {"m": 1, "n": 1, "buts": {f"J{i}\tE": [i + 1, 0] for i in range(30)}} for a in range(2011, 2026)}
    spg = CL.saisons_passees(gros, {s: f"20{s[2:]}-07-01" for s in gros}, equipes={"E"})
    assert list(spg) == ["2526", "2425", "2324", "2223", "2122", "2021", "1920", "1819", "1718", "1617"] and len(spg["2526"]["buteurs"]) == 10
    assert sum(1 for b in spg.values() if "equipes" in b) == 5 and spg["2526"]["equipes"]["E"] == [["J29", 30, 0], ["J28", 29, 0], ["J27", 28, 0]]
    # dans les blocs du site
    docs, doc_c, noms, dj = T7._monde_site(tmp_path)
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "absent.json.gz"))
    monkeypatch.setattr(CO, "DIVS_DONNEES", {})
    P = PV.competitions(auj, noms, doc_c, dj, None, charger=lambda d: docs.get(d, {"div": d, "saisons": {}}), doc_hist=doc)
    assert P["F1"]["saisons_joueurs"]["2526"]["equipes"]["Lens"] == [["Buteur", 3, 1]] and "saisons_joueurs" not in P["CL"]
    json.dumps(P, allow_nan=False)


def test_sonde_988_ne_s_arrete_jamais(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    ev, but = T7._ev, T7._but

    def get(u):
        if "-" in u.split("dates=")[-1]:
            return None
        if "uefa.champions/" in u and ("dates=202611" in u or "dates=20261104" in u):
            return {"events": [ev("9", "2026-11-04", "A", "B", 2, 1, [but("10'", "1", "X"), but("80'", "2", "Y"), but("100'", "1", "X")],
                                  nom="STATUS_FINAL_AET", h={"linescores": [{"value": 1}, {"value": 0}, {"value": 1}]},
                                  a={"linescores": [{"value": 0}, {"value": 1}, {"value": 0}]})]}
        return {"events": []}
    ES.reinitialiser()
    ES.sonde_988(get, dt.date(2026, 12, 14))
    out = capsys.readouterr().out
    assert "988 a." in out and "prolongation CL  : 1 matchs marqués" in out and "score à 90 minutes connu : 1" in out
    assert "état STATUS_FINAL_AET" in out and "linescores [[1, 0, 1], [0, 1, 0]]" in out and "à 90 min : [1, 1]" in out
    assert "988 b." in out and "joueurs F1 2012-10" in out and "988 c." in out and "988 d." in out and "classement NOR  été" in out
    ES.sonde_988(lambda u: None, dt.date(2026, 12, 14))               # ESPN muet : la sonde va au bout
    ES.reinitialiser()
    src = open(os.path.join(R, "foot", "espn_foot.py"), encoding="utf-8").read()
    assert "sonde_988(get, auj)" in src and "sonde 988 interrompue" in src


# ------------------------------------------------------------------ 5. les pages Google des coupes
def _doc_pages(tmp_path, monkeypatch):
    docs, V = T7._docs_page(tmp_path, monkeypatch)
    doc = json.loads(json.dumps(V["libre"]))
    assert all("p" not in m or m.get("fini") for m in doc["matchs"] if not m.get("offert"))          # la version libre : aucun % à venir
    doc["matchs"] += [
        {"id": "CL:2026-12-08:Club 1:Almaty", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-08", "heure": "20:00", "debut": "2026-12-08T20:00Z",
         "dom": "Club 1", "ext": "Almaty", "fini": True, "score": [2, 1], "rodage": True, "prol": "ap", "s90": [1, 1], "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}},
        {"id": "CL:2026-12-08:Club 2:Club 5", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-08", "heure": "20:00", "debut": "2026-12-08T20:00Z",
         "dom": "Club 2", "ext": "Club 5", "fini": True, "score": [1, 1], "rodage": True, "prol": "tab", "tab": [4, 3], "p": {"plus2.5": 0.6}},
        {"id": "CL:2026-12-20:Winner QF1:Club 5", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-20", "heure": "20:00", "debut": "2026-12-20T20:00Z",
         "dom": "Winner QF1", "ext": "Club 5", "rodage": True}]
    monkeypatch.setattr(PG, "lignes_saison", lambda div, saison: [r for r in T7._monde_site(tmp_path)[0]["F1"]["saisons"]["2627"]] if div == "F1" else [])
    return doc


def test_pages_google_des_coupes(tmp_path, monkeypatch):
    doc = _doc_pages(tmp_path, monkeypatch)
    pages = PG.construire(doc, dt.date(2026, 12, 14))
    venir_m = next(m for m in doc["matchs"] if m["div"] == "CL" and not m.get("fini") and "Winner" not in m["dom"])
    for L, P in (("fr", ""), ("en", "en/")):
        # la page de la coupe
        cp = pages[P + "foot/ligue-des-champions.html"]
        for bout in (("Pronostics Ligue des champions par algorithme", "Matchs à venir", "Derniers résultats", "Phase de ligue", "en rodage", "temps réglementaire")
                     if L == "fr" else ("Champions League predictions by algorithm", "Upcoming matches", "Latest results", "League phase", "still learning", "regular time")):
            assert bout in cp, bout
        assert "Européen" in cp and ("Records de la saison" if L == "fr" else "Season records") in cp
        assert f'href="/{P}foot/equipe/ligue-1-paris-sg"' in cp or f'href="/{P}foot/equipe/europe-club-' in cp
        # un match à venir : l'affiche, des faits, AUCUN % de l'algo dans le HTML
        cle = P + PG.chemin_match(venir_m)[1:] + ".html"
        assert cle.startswith(P + "foot/match/ligue-des-champions-") and "paris-saint-germain-almaty" in cle
        v = pages[cle]
        html_seul = v.split("<script>")[0]
        # les seuls « % » du HTML sont des faits de la saison (part des matchs à plus de 2,5 buts, où les deux marquent)
        faits = r"(Plus de 2,5 buts : \d+ % de ses matchs · les deux équipes marquent : \d+ %|Over 2\.5 goals: \d+% of its matches · both teams scored: \d+%)"
        assert len(re.findall(faits, html_seul)) == 2
        reste = re.sub(faits, "", html_seul)
        assert not re.search(r"\d\s?%", reste), re.findall(r".{30}\d\s?%.{10}", reste)[:3]
        for nombre in ("0.7", "0.62", "0.9", "0.12"):
            assert nombre not in html_seul
        assert 'class="panel prono-f"' in v and "fetch('/foot.json'" in v and ("Pronostic" if L == "fr" else "Prediction:") in v
        assert f'href="/{P}foot/equipe/ligue-1-paris-sg"' in v and f'href="/{P}foot/equipe/europe-almaty"' in v
        assert ("Coupes d&#x27;Europe depuis 2011" if L == "fr" else "European cups since 2011") in v
        assert ("dans cette coupe cette saison" if L == "fr" else "in this cup this season") in v and '"@type": "SportsEvent"' in v
        assert f'<link rel="canonical" href="https://gamesetalgo.com/{cle[:-5]}"' in v
        # un match terminé : le résultat, le % publié avant le match (déjà public), la chronologie
        f = pages[P + "foot/match/ligue-des-champions-2026-12-09-club-4-club-0.html"]
        assert "Club 4 1-0 Club 0" in f and "⚽ 3&#x27;" in f and "Européen" in f and ("Le film du match" if L == "fr" else "Match timeline") in f
        assert ("Domicile ou nul" if L == "fr" else "home or draw") in f or "Double chance" in f
        assert ("✓ vu juste" if L == "fr" else "✓ right") in f
        # prolongation : « a.p. », jugé sur le score à 90 minutes (1-1 : le favori « 1 » a tort, alors que le score final 2-1 lui donnerait raison)
        ap = pages[P + "foot/match/ligue-des-champions-2026-12-08-club-1-almaty.html"]
        assert ("a.p." if L == "fr" else "a.e.t.") in ap and ("✗ raté" if L == "fr" else "✗ missed") in ap and "(1-1)" in ap
        assert ("score à 90 minutes" if L == "fr" else "after 90 minutes") in ap and "2 – 1" in ap
        # tirs au but, score à 90 minutes inconnu : le pronostic n'est pas jugé
        tab = pages[P + "foot/match/ligue-des-champions-2026-12-08-club-2-club-5.html"]
        assert ("t.a.b. 4-3" if L == "fr" else "pens 4-3") in tab and "✓" not in tab and "✗" not in tab
        assert ("pas jugé" if L == "fr" else "not judged") in tab
        # un club connu seulement par les coupes : vue minimale ; un club relié garde sa page de championnat, avec ses matchs de coupe
        al = pages[P + "foot/equipe/europe-almaty.html"]
        for bout in (("matchs de Coupe d&#x27;Europe et bilan", "Coupes d&#x27;Europe cette saison", "Coupes d&#x27;Europe depuis 2011", "À venir", "Résultats", "aucun des championnats publiés")
                     if L == "fr" else ("European cup matches and record", "European cups this season", "European cups since 2011", "Upcoming", "Results", "none of the leagues published")):
            assert bout in al, bout
        assert f'href="/{P}{cle[len(P):-5]}"' in al and not re.search(r"\d\s?%", al.split("<footer")[0].split("<style>")[0] + al.split("</style>")[1].split("<footer")[0])
        assert P + "foot/equipe/europe-paris-saint-germain.html" not in pages
        psg = pages[P + "foot/equipe/ligue-1-paris-sg.html"]
        assert ("Coupes d&#x27;Europe cette saison" if L == "fr" else "European cups this season") in psg and "Almaty" in psg
        assert f'href="/{P}{cle[len(P):-5]}"' in psg
        assert ("Records de la saison" if L == "fr" else "Season records") in pages[P + "foot/ligue-1.html"]
        # le pied de page mène aux coupes
        assert f'<a href="/{P}foot/ligue-des-champions">' in pages[P + "foot/bilan.html"]
    # une affiche pas encore connue n'a pas de page ; le plan du site contient les nouvelles pages
    assert not any("winner" in k for k in pages)
    plan = pages[PG.SITEMAP]
    for chemin in ("/foot/ligue-des-champions", "/en/foot/ligue-des-champions", "/foot/equipe/europe-almaty", "/foot/match/ligue-des-champions-2026-12-09-club-4-club-0"):
        assert f"<loc>https://gamesetalgo.com{chemin}</loc>" in plan, chemin
    # toutes les adresses passent la règle du worker ; rien d'abîmé ; aucun mot interdit
    regle = re.search(r"export const PAGES_FOOT = /(.+?)/;", open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()).group(1)
    regle = re.compile(regle.replace("\\/", "/"))
    for k, v in pages.items():
        if not k.endswith(".html"):
            continue
        assert regle.match("/" + k[:-5]), k
        assert "undefined" not in v and "NaN" not in v and ">None" not in v and " None" not in v and "[object" not in v, k
        bas = v.lower()
        for mot in INTERDITS + ("uefa",):
            assert mot not in bas, (k, mot)
    # sans les blocs « competitions » : les pages de coupe existent encore (matchs et coupe), sans erreur
    sans = PG.construire({**doc, "competitions": None}, dt.date(2026, 12, 14))
    assert "foot/ligue-des-champions.html" in sans and "foot/match/ligue-des-champions-2026-12-09-club-4-club-0.html" in sans
    assert "foot/equipe/europe-paris-saint-germain.html" in sans                                    # aucun lien connu : page « europe »
    # document abîmé : jamais d'erreur
    abime = {"championnats": {"CL": {"nom": "x", "coupe": True}}, "competitions": {"CL": {"resultats": [["2026-12-01", "A", "B", "x", 1], None, ["2026-12-02", "A", "B", 1, 0]],
             "classement": [{"e": "A"}, None, {}], "clubs": {"A": "abîmé", "B": ["F1"]}, "europe": {"A": {"n": None}, "B": None}, "records": {"ecart": [1], "series": {"victoires": ["A"]}},
             "saisons_joueurs": {"2526": None, "x": {}, "2425": {"buteurs": [["J"]], "equipes": {"A": [["J"]]}}}}},
             "matchs": [{"id": "CL:2026-12-16:A:B", "div": "CL", "comp": "x", "date": "2026-12-16", "heure": "", "debut": "2026-12-16T20:00Z", "dom": "A", "ext": "B", "aller": [None, 1]},
                        {"id": "CL:2026-12-02:A:B", "div": "CL", "comp": "x", "date": "2026-12-02", "heure": "", "debut": "2026-12-02T20:00Z", "dom": "A", "ext": "B", "fini": True,
                         "score": [1, 0], "prol": "tab", "tab": "x", "s90": None, "p": {"score_exact": {}}, "chrono": {"ev": [None]}}]}
    pa = PG.construire(abime, dt.date(2026, 12, 14))
    assert "foot/equipe/europe-a.html" in pa and "foot/match/ligue-des-champions-2026-12-16-a-b.html" in pa
    for k, v in pa.items():
        assert "undefined" not in v and "NaN" not in v and ">None" not in v and " None" not in v, k


def test_bilan_dit_la_regle_des_90_minutes():
    hist = {"saisons": "2021-22 → 2025-26", "n": 748, "favori_gagne": 55.1, "brier_1n2": 0.58, "brier_1n2_naif": 0.64, "calibration_1n2": []}
    champs = {"CL": {"nom": "Ligue des champions", "coupe": True, "publiables": ["1n2"], "historique": hist,
                     "direct": {"n": 40, "rodage": False, "n_1n2": 38, "favori_gagne": 50.0, "brier_1n2": 0.6, "marches": {}, "prolongation_ecartes": 2}},
              "F1": {"nom": "Ligue 1", "publiables": ["1n2"], "historique": hist, "direct": {"n": 0, "rodage": True}}}
    fr, en = PG.page_bilan(champs, "fr")[1], PG.page_bilan(champs, "en")[1]
    assert fr.count("jugés sur le score à 90 minutes") == 1 and "2 matchs allés en prolongation sans score à 90 minutes connu : comptés, non jugés" in fr
    assert en.count("judged on the 90-minute score") == 1 and "2 matches that went to extra time" in en
    champs["CL"]["direct"]["prolongation_ecartes"] = 1
    assert "1 match allé en prolongation sans score à 90 minutes connu : compté, non jugé" in PG.page_bilan(champs, "fr")[1]
    del champs["CL"]["direct"]["prolongation_ecartes"]
    assert "allé en prolongation" not in PG.page_bilan(champs, "fr")[1]
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert "di.prolongation_ecartes" in h and "jugés sur le score à 90 minutes, pas sur le score après prolongation." in h


def test_pages_morceaux_des_coupes():
    PG.COMPETITIONS.clear()
    m = {"dom": "A", "ext": "B", "score": [2, 1], "fini": True, "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}}
    assert "✓" in PG.panneau_avant_match(m) and PG.score_juge(m) == [2, 1] and PG.mention_fin(m) == ""
    assert "✗" in PG.panneau_avant_match({**m, "prol": "ap", "s90": [1, 1]}) and PG.mention_fin({"prol": "ap"}, "en") == "a.e.t."
    sans = PG.panneau_avant_match({**m, "prol": "ap"})
    assert "✓" not in sans and "✗" not in sans and "n&#x27;est donc pas jugé" in sans and PG.score_juge({**m, "prol": "ap"}) is None
    for k, v, sc, ok in (("plus2.5", 0.6, [2, 1], True), ("plus2.5", 0.6, [1, 1], False), ("btts", 0.4, [1, 0], True), ("1N", 0.7, [0, 1], False),
                         ("N2", 0.7, [0, 1], True), ("12", 0.3, [1, 1], True), ("ecart_dom2", 0.6, [3, 1], True), ("ecart_ext2", 0.6, [3, 1], False)):
        h = PG.panneau_avant_match({"dom": "A", "ext": "B", "score": sc, "fini": True, "p": {k: v}})
        assert ("✓" in h) == ok and ("✗" in h) == (not ok), (k, sc)
    assert PG.panneau_avant_match({"dom": "A", "ext": "B", "score": [1, 0], "p": {"qualif": 0.6}}) == ""       # pas jugé par le score seul
    assert PG.panneau_avant_match({"dom": "A", "ext": "B", "score": [1, 0], "p": {}}) == "" and PG.panneau_records("F1") == ""
    assert PG.chemin_club("Almaty") == "/foot/equipe/europe-almaty" and PG.club_relie("Almaty") is None
    PG.COMPETITIONS["EL"] = {"clubs": {"Olympique Lyonnais": ["F1", "Lyon"], "Porto": ["P1", "Porto"]}}
    assert PG.chemin_club("Olympique Lyonnais") == "/foot/equipe/ligue-1-lyon" and PG.chemin_club("Porto") == "/foot/equipe/europe-porto"
    assert PG.noms_espn_de("F1", "Lyon") == {"Olympique Lyonnais"} and PG.noms_espn_de("F1", "Lens") == set()
    assert PG.chemin_match({"div": "ECL", "date": "2026-12-17", "dom": "Škoda Plzeň", "ext": "FC Bâle"}) == "/foot/match/conference-league-2026-12-17-skoda-plzen-fc-bale"
    assert PG.chemin_match({"div": "F1", "date": "2026-12-17", "dom": "Paris SG", "ext": "Lens"}) == "/foot/match/ligue-1-2026-12-17-paris-sg-lens"
    assert PG.SLUGS_COUPES == PV.SLUGS_COUPES == {"CL": "ligue-des-champions", "EL": "ligue-europa", "ECL": "conference-league"}
    PG.COMPETITIONS.clear()


def test_image_de_partage_d_un_match_de_coupe():
    import cartes_foot as CF
    m = {"dom": "A", "ext": "B", "score": [2, 1], "fini": True, "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}}
    assert CF.bas_resultat(m, "fr") == "A a gagné 2-1 · l'algo avait vu juste"
    assert CF.bas_resultat({**m, "prol": "ap", "s90": [1, 1]}, "fr") == "A a gagné 2-1 (a.p.) · surprise"          # jugé à 90 minutes
    assert CF.bas_resultat({**m, "prol": "tab"}, "en") == "A won 2-1 (pens)"                                       # pas jugé
    q = lambda m, L: "le 16"                                                                                       # noqa: E731
    S = CF.specs([{"div": "CL", "comp": "Ligue des champions", "date": "2026-12-16", "dom": "Paris Saint-Germain", "ext": "Almaty", "debut": "2026-12-16T20:00Z"}],
                 PG.chemin_match, q, dt.date(2026, 12, 14), langues=("fr",))
    x = S[("fr", "/foot/match/ligue-des-champions-2026-12-16-paris-saint-germain-almaty")]
    assert x["chemin"] == "partage/foot/ligue-des-champions-2026-12-16-paris-saint-germain-almaty.png" and x["bas"] is None


# ------------------------------------------------------------------ 6. l'appli : saisons, records, vue Équipe avec les coupes
HARNAIS = r"""
import fs from 'node:fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const docs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const el = () => ({ innerHTML: '', remove() {}, setAttribute() {}, dataset: {}, parentNode: { dataset: {} }, textContent: '' });
const mem = {};
const env = { document: { documentElement: { lang: process.argv[4] || 'fr', getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [], addEventListener() {} },
  fetch: () => new Promise(() => {}), localStorage: { getItem: k => mem[k] || null, setItem: (k, v) => { mem[k] = v; } }, navigator: {}, window: {},
  location: { hash: '', search: '' }, setInterval() {}, scrollTo() {}, atob: s => s, Notification: {} };
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; }, E, vueMatchs, vueMatch, vueComp, vueEquipe, vuJuste, recordsHtml, coupesClub, lienClub, aliasCoupe, aFiche };`);
const P = f(...Object.values(env));
const out = {};
for (const [nom, d] of Object.entries(docs)) {
  P.set(d);
  const r = {};
  Object.assign(P.E, { vue: 'matchs', filtre: 'fini', comp: '', match: null, onglet: 'classement', sem: null, equipe: null, rech: '', sj: '' });
  r.joues = P.vueMatchs();
  r.match = {};
  for (const m of d.matchs || []) { P.E.match = m.id; P.E.vue = 'match'; r.match[m.id] = P.vueMatch(); }
  r.juste = {};
  for (const m of d.matchs || []) if (m.fini) r.juste[m.id] = P.vuJuste(m);
  r.comp = {};
  for (const k of Object.keys(d.competitions || {})) for (const o of ['classement', 'joueurs', 'stats']) for (const sj of ['', '2526', '1011']) {
    Object.assign(P.E, { comp: k, onglet: o, sj }); r.comp[k + ':' + o + ':' + sj] = P.vueComp(); }
  P.E.sj = '';
  r.equipes = {};
  for (const q of d.essais || []) { P.E.equipe = { div: q[0], nom: q[1] }; P.E.vue = 'equipe'; r.equipes[q.join('|')] = P.vueEquipe(); }
  P.E.onglet = 'classement'; P.E.rech = 'al'; P.E.comp = 'F1'; r.rech = P.vueComp(); P.E.rech = '';
  out[nom] = r;
}
console.log(JSON.stringify(out));
"""


def _docs_appli(tmp_path, monkeypatch):
    docs, V = T7._docs_page(tmp_path, monkeypatch)
    out = {}
    for acces in ("plus", "libre"):
        d = json.loads(json.dumps(V[acces]))
        d["matchs"] += [
            {"id": "CL:2026-12-08:Club 1:Almaty", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-08", "heure": "20:00", "debut": "2026-12-08T20:00Z",
             "dom": "Club 1", "ext": "Almaty", "fini": True, "score": [2, 1], "rodage": True, "prol": "ap", "s90": [1, 1], "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}},
            {"id": "CL:2026-12-08:Club 2:Club 5", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-08", "heure": "20:00", "debut": "2026-12-08T20:00Z",
             "dom": "Club 2", "ext": "Club 5", "fini": True, "score": [1, 1], "rodage": True, "prol": "tab", "tab": [4, 3], "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}}]
        C = d["competitions"]
        sj = {"2526": {"m": 380, "n": 300, "pm": 120, "buteurs": [["Ancien Buteur", "Lens", 21, 4]], "passeurs": [["Ancien Passeur", "Nice", 11]],
                       "jaunes": [["Ancien Averti", "Lyon", 12]], "rouges": [], "equipes": {"Lens": [["Ancien Buteur", 21, 4], ["Second", 9, 0]]}},
              "2425": {"m": 380, "n": 10, "pm": 0, "buteurs": [["Plus Ancien", "Brest", 17, 0]], "passeurs": [], "jaunes": [], "rouges": [],
                       "equipes": {"Lens": [["Plus Ancien Lensois", 8, 1]]}}}
        C["F1"]["saisons_joueurs"] = sj
        C["NOR"] = {"nom": "Eliteserien", "saison": "2026", "ete": True, "stats": {"n": 2, "buts": 2.5, "dom": 50.0, "nul": 0.0, "ext": 50.0, "plus25": 50.0, "btts": 50.0},
                    "classement": CL.classement([("2026-04-01", "Bodo", "Molde", 3, 1), ("2026-04-08", "Molde", "Bodo", 0, 1)])}
        C["KAZ"] = {"nom": "Premier League kazakhe", "saison": "2026", "ete": True, "stats": {"n": 1},
                    "classement": CL.classement([("2026-04-01", "Almaty", "Astana", 2, 0)])}
        C["CL"]["clubs"] = {**C["CL"].get("clubs", {}), "Almaty": ["KAZ", "Almaty"]}
        d["essais"] = [["F1", "Paris SG"], ["CL", "Paris Saint-Germain"], ["CL", "Almaty"], ["CL", "Club 4"], ["F1", "Lens"], ["CL", "Inconnu"], ["NOR", "Bodo"]]
        out[acces] = d
    out["abime"] = {"acces": "plus", "championnats": {"F1": {"nom": "Ligue 1", "publiables": ["1n2"]}, "CL": {"nom": "x", "coupe": True}},
                    "matchs": [{"id": "CL:x", "div": "CL", "comp": "x", "date": "2026-12-02", "heure": "", "debut": "2026-12-02T20:00Z", "dom": "A", "ext": "B", "fini": True,
                                "score": [1, 0], "prol": "tab", "tab": "x", "s90": "x", "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}}],
                    "competitions": {"F1": {"nom": "Ligue 1", "saison": 7, "classement": [{"e": "Lens"}], "resultats": [["2026-12-05", "Lens", "Nice", 2, 1]], "stats": {"n": 1},
                                            "records": {"ecart": [1], "buts": None, "series": {"victoires": ["A"], "invaincu": None}},
                                            "saisons_joueurs": {"2526": None, "1011": {"buteurs": "x", "equipes": {"Lens": [None, ["J"]]}}}},
                                     "CL": {"nom": "x", "coupe": True, "stats": {}, "clubs": {"A": "x", "B": ["F1"], "C": ["F1", "Lens"]}, "europe": {"A": {}, "B": None},
                                            "resultats": [["2026-12-02", "A", "B", 1, 0], None]}},
                    "essais": [["CL", "A"], ["CL", "B"], ["CL", "C"], ["F1", "Lens"]]}
    return out


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_appli_rendue_988(tmp_path, monkeypatch):
    docs = _docs_appli(tmp_path, monkeypatch)
    (tmp_path / "harnais.mjs").write_text(HARNAIS, encoding="utf-8")
    (tmp_path / "docs.json").write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
    for langue in ("fr", "en"):
        r = subprocess.run(["node", str(tmp_path / "harnais.mjs"), os.path.join(R, "algo", "foot.html"), str(tmp_path / "docs.json"), langue],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-3000:]
        out = json.loads(r.stdout)
        for nom, x in out.items():
            for t in T7._textes(x):
                for mauvais in ("undefined", "NaN", "null", "[object", "Invalid Date"):
                    assert mauvais not in t, (langue, nom, mauvais, t[max(0, t.find(mauvais) - 200):t.find(mauvais) + 80])
        p = out["plus"]
        # score à 90 minutes : « a.p. », jugé sur 1-1 (raté), alors que le score final 2-1 donnerait « vu juste »
        ap, tab = "CL:2026-12-08:Club 1:Almaty", "CL:2026-12-08:Club 2:Club 5"
        assert ("✗ raté" if langue == "fr" else "✗ missed") in p["juste"][ap] and "✓" not in p["juste"][ap]
        assert ("a.p." if langue == "fr" else "a.e.t.") in p["match"][ap] and "(1-1)" in p["match"][ap]
        assert ("temps réglementaire" if langue == "fr" else "regular time") in p["match"][ap]
        assert ("non jugé" if langue == "fr" else "not judged") in p["juste"][tab] and "✓" not in p["juste"][tab] and "✗" not in p["juste"][tab]
        assert ("t.a.b. 4-3" if langue == "fr" else "pens 4-3") in p["match"][tab] and ("a.p." if langue == "fr" else "a.e.t.") in p["joues"]
        assert ("✓ vu juste" if langue == "fr" else "✓ right") in p["juste"]["F1:2026-12-05:Lens:Nice"]             # championnat : comme avant
        # l'onglet Joueurs : le sélecteur de saison, la saison passée choisie
        c = p["comp"]
        cur, passe = c["F1:joueurs:"], c["F1:joueurs:2526"]
        assert "data-sj" in cur and 'value="2526"' in cur and "2025-26" in cur and "2024-25" in cur and "Buteur" in cur and "Ancien Buteur" not in cur
        assert ("Saison en cours · 2026-27" if langue == "fr" else "Current season · 2026-27") in cur
        assert "Ancien Buteur" in passe and "(4 pen.)" in passe and "Ancien Passeur" in passe and 'value="2526" selected' in passe
        assert ("300 matchs sur 380" if langue == "fr" else "300 of 380 matches") in passe and "120" in passe
        assert c["F1:joueurs:1011"] == cur                                                                          # saison inconnue : la saison en cours
        assert "data-sj" not in c["CL:joueurs:"] and "Européen" in c["CL:joueurs:2526"]
        # Chiffres : les records de la saison ; l'étiquette de saison ; les championnats ajoutés (été : année civile)
        assert ("Records de la saison" if langue == "fr" else "Season records") in c["F1:stats:"] and ("Plus large victoire" if langue == "fr" else "Biggest win") in c["F1:stats:"]
        assert ("Plus longue série" if langue == "fr" else "Longest run") in c["F1:stats:"] and ("Records" not in c["NOR:stats:"])
        assert "2026-27</small>" in c["F1:classement:"] and ">2026</small>" in c["NOR:classement:"] and "Bodo" in c["NOR:classement:"]
        assert 'data-pc="NOR"' in c["F1:classement:"] and "Eliteserien" in c["F1:classement:"]   # 1009 : une pastille
        # la vue Équipe d'un club de championnat : ses matchs de coupe (nom relié), ses buteurs par saison
        e = p["equipes"]
        psg = e["F1|Paris SG"]
        assert ("Coupes d'Europe cette saison" if langue == "fr" else "European cups this season") in psg and "Almaty" in psg
        assert 'data-match="CL:' in psg and ("phase de ligue" if langue == "fr" else "league phase") in psg
        assert e["CL|Paris Saint-Germain"] == psg                                                                   # depuis la coupe : la même fiche
        lens = e["F1|Lens"]
        assert ("Meilleurs buteurs par saison" if langue == "fr" else "Top scorers by season") in lens and "Ancien Buteur" in lens and "Plus Ancien Lensois" in lens
        assert lens.index("2025-26") < lens.index("2024-25") and ("Coupes d'Europe cette saison" if langue == "fr" else "European cups this season") not in lens
        # un club connu seulement par les coupes : vue minimale (matchs de coupe, bilan européen, son championnat s'il est collecté)
        al = e["CL|Almaty"]
        for bout in (("Coupes d'Europe cette saison", "Bilan européen depuis 2011", "Prochains matchs", "aucun des championnats publiés", "Championnat")
                     if langue == "fr" else ("European cups this season", "European record since 2011", "Next matches", "none of the leagues published", "League")):
            assert bout in al, bout
        assert "Premier League kazakhe" in al and "Saison par saison" not in al and "Season by season" not in al
        c4 = e["CL|Club 4"]
        assert ("Coupes d'Europe cette saison" if langue == "fr" else "European cups this season") in c4 and "Championnat :" not in c4 and "League :" not in c4
        assert "<h2>🏆" in e["CL|Inconnu"] and "<h2>🏆" in e["NOR|Bodo"]                                             # sans fiche : retour à la compétition
        assert 'data-eq="CL|Almaty"' in p["rech"]                                                                   # la recherche trouve un club de coupe
        # des faits : visibles par tous
        assert out["libre"]["equipes"]["CL|Almaty"] == al and out["libre"]["comp"]["F1:joueurs:2526"] == passe


def test_page_source_988():
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    bloc = h[h.index("/* ------------------------------------------------------------------ 988 :"):h.index("/* 988-fin */")]
    for bout in ("function selSaison(", "function buteursSaisons(", "function recordsHtml(", "function coupesClub(", "function vueClubCoupe(", "data-sj",
                 "const lienClub", "const aliasCoupe"):
        assert bout in bloc, bout
    assert h.index("/* 987-fin */") < h.index("/* 988-fin */") and "const sj = m.prol ? m.s90 : m.score;" in h and "sj: ''" in h
    bas = re.sub(r"\bvalue=|\.value\b", "", bloc.lower())
    for mot in ("marché", "pinnacle", "value", "cote", "à parier", "bet on", "uefa", "conseil"):
        assert mot not in bas, mot


# ------------------------------------------------------------------ 7. worker, workflows, contraintes
def test_worker_pages_des_coupes():
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    ligne = next(l for l in w.splitlines() if l.startswith("export const PAGES_FOOT = "))
    for bout in ("ligue-des-champions", "ligue-europa", "conference-league", "europe)-", "(?:\\/statistiques)?", "bilan"):
        assert bout in ligne, bout
    assert w.count("export const PAGES_FOOT = ") == 1 and "sitemap-foot.xml" in w
    # 988 (scores en direct des coupes, déjà en place) : intact
    assert "CL: 'uefa.champions', EL: 'uefa.europa', ECL: 'uefa.europa.conf'" in w and "export const COUPES_FOOT = new Set(['CL', 'EL', 'ECL']);" in w
    assert "const dom = coupe ? nom(cpt.home) : t[nom(cpt.home)]" in w
    for nom in ("test_foot_pages_988.mjs", "test_foot_direct_988.mjs"):
        assert os.path.exists(os.path.join(R, "workers", "algo", nom)), nom


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_worker_mjs_988():
    for nom in ("test_foot_pages_988.mjs", "test_foot_direct_988.mjs", "test_foot_953.mjs"):
        r = subprocess.run(["node", os.path.join(R, "workers", "algo", nom)], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, (nom, r.stdout[-1500:], r.stderr[-1500:])


def test_workflows_988():
    W = os.path.join(R, ".github", "workflows")
    q = open(os.path.join(W, "foot_quotidien.yml"), encoding="utf-8").read()
    s = open(os.path.join(W, "foot_espn_sonde.yml"), encoding="utf-8").read()
    for txt in (q, s):
        for ligne in txt.splitlines():
            m = re.match(r"\s*-?\s*name:\s*(.*)$", ligne)
            if m:
                assert ": " not in m.group(1), ligne
        assert "secrets." not in txt or "R2_" in txt
        assert "\t" not in txt
    etape = q[q.index("- name: Joueurs des saisons passées (988)"):q.index("- name: Publier les résultats")]
    assert "continue-on-error: true" in etape and "timeout-minutes: 8" in etape and "python foot/espn_foot.py --joueurs-historique " in etape
    assert q.index("(987)") < q.index("(988)") < q.index("- name: Publier les résultats") < q.index("- name: Prévisions (coffre R2)")
    assert "python foot/espn_foot.py --sonde" in s and "988" in s and "secrets." not in s
    assert (ES.PAQUETS_JOUEURS_HIST, ES.BUDGET_RESUMES_HIST, ES.SAISONS_RESUMES, ES.PREMIERE_SAISON_JOUEURS) == (40, 30, 3, 2011)
    assert (CL.SAISONS_PUBLIEES, CL.TOP_SAISON, CL.TOP_CARTONS, CL.SAISONS_EQUIPE, CL.TOP_EQUIPE) == (10, 10, 5, 5, 3)


def test_contraintes_du_paquet_988():
    for nom in ("reglementaire_foot.py", "classements_foot.py", "espn_foot.py", "previsions_foot.py", "pages_foot.py", "cartes_foot.py"):
        chemin = os.path.join(R, "foot", nom)
        src = open(chemin, encoding="utf-8").read()
        for mod in ("scipy", "sklearn", "pandas", "yaml", "PIL", "requests"):
            assert not re.search(rf"^\s*(import|from)\s+{mod}\b", src, flags=re.M), (nom, mod)
        if os.path.exists("/usr/bin/python3.11"):
            r = subprocess.run(["/usr/bin/python3.11", "-m", "py_compile", chemin], capture_output=True, text=True,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPYCACHEPREFIX": "/tmp/pyc988"})
            assert r.returncode == 0, r.stderr
    for nom in ("reglementaire_foot.py", "classements_foot.py"):
        assert "numpy" not in open(os.path.join(R, "foot", nom), encoding="utf-8").read().split('"""', 2)[2]
    # les études déjà jugées ne sont pas touchées par le paquet : leurs lecteurs gardent le score final
    for nom in ("etude_coupes_foot.py", "etude_coupes_v2_foot.py", "etude_coupes_v3_foot.py", "coupes_foot.py", "coupes_v2_foot.py", "coupes_v3_foot.py"):
        src = open(os.path.join(R, "foot", nom), encoding="utf-8").read()
        assert "reglementaire_foot" not in src and "s90" not in src, nom
    assert PV.EXCEPTIONS_COUPES == {"CL": ["1n2"]} and PV.RETRAIT_COUPES_MIN == 150
