# -*- coding: utf-8 -*-
"""Paquet 987 : foot — Coupes d'Europe, troisième étape (reconnaissance des équipes, candidat du fantôme, nouveaux
pronostics, statistiques descriptives) et le foot « complet » (sélecteur, carte des coupes, classements, joueurs,
chronologie, vues Compétition et Équipe)."""
import copy
import datetime as dt
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import classements_foot as CL  # noqa: E402
import collecte_foot as CO  # noqa: E402
import coupes_v2_foot as C2  # noqa: E402
import coupes_v3_foot as C3  # noqa: E402
import espn_foot as ES  # noqa: E402
import etude_coupes_v3_foot as E3  # noqa: E402
import modele_foot as MO  # noqa: E402
import previsions_foot as PV  # noqa: E402
import stats_coupes_foot as SC  # noqa: E402
import test_foot_coupes_983 as T  # noqa: E402

INTERDITS = ("cote", "marché", "pinnacle", "value")
NOMS_MONDE = ("alpha 0", "zeta 0", "zéta 0", "lointain", "club ")
KW = dict(coupes={"CA": "Coupe A", "CB": "Coupe B"}, herite={"CB": "CA"}, apprentissage=T.APP, jugement=T.JUG,
          moities=(["1516"], ["1617"]), plis=T.SAISONS[3:5], divs_v2=["E0", "ZZ"], naif_secours="CA", tirages=200,
          jour="2026-12-14")
_M: dict = {}


def _details(coupes, graine=5):
    rng = np.random.default_rng(graine)
    return {i: {"mt": [int(rng.binomial(m[3], 0.45)), int(rng.binomial(m[4], 0.45))]}
            for mm in coupes["matchs"].values() for i, m in mm.items() if m[5] == "post"}


def _v3(cle="base"):
    """L'étude v3 sur le monde fabriqué du 983. « triche » : les scores du jugement sont remplacés ; « espn » : les
    équipes lointaines ont un championnat lu sur ESPN ; « appr » : coefficients ajustés sur l'apprentissage seul."""
    if cle not in _M:
        triche = cle.startswith("triche")
        r, chs, reg, table, coupes, docs, _ = T._etude(triche)
        etu = json.loads(json.dumps({"etat": "juge", **T._etude(False)[0]}))
        chs, reg, kw, det = dict(chs), dict(reg), dict(KW), _details(coupes)
        if cle == "espn":
            rng = np.random.default_rng(7)
            eq = [f"Lointain {k:02d}" for k in range(8)]
            saisons = {}
            for s in T.SAISONS:
                j0, L = dt.date(2000 + int(s[:2]), 8, 20), []
                for t, (a, b) in enumerate((a, b) for a in eq for b in eq if a != b):
                    L.append([(j0 + dt.timedelta(days=(t % 30) * 7)).isoformat(), "", a, b, int(rng.poisson(1.3)),
                              int(rng.poisson(1.1))] + [None] * 12)
                saisons[s] = L
            chs["LO"], reg["LO"] = MO.Championnat({"saisons": saisons}), dict(reg["E0"])
            kw["codes_espn"] = ["LO"]
        if cle.endswith("appr"):
            kw["ajustement_apprentissage"] = True
        if cle == "sans_mt":
            det = {}
        journal = []
        out = E3.etudier(chs, reg, table, coupes, det, etu, journal=journal.append, **kw)
        _M[cle] = (out, etu, chs, reg, table, coupes, docs, det, journal)
    return _M[cle]


# ------------------------------------------------------------------ 1. les règles, écrites avant le code
def test_regles_ecrites_avant_le_code():
    for nom, mod in (("coupes_v3_foot.py", C3), ("etude_coupes_v3_foot.py", E3)):
        src = open(os.path.join(R, "foot", nom), encoding="utf-8").read()
        assert src.index('"""') < src.index("ÉTHIQUE DE MESURE") < src.index("from __future__") < src.index("\ndef ")
        assert "AVANT tout calcul" in mod.__doc__ and "non modifiable ensuite" in mod.__doc__
    d = E3.__doc__
    for bout in ("A DÉJÀ SERVI DEUX FOIS", "ELLE NE SERT PAS UNE TROISIÈME FOIS", "n'en\n   calcule AUCUNE mesure sur 2021-26",
                 "se DÉCIDE sur l'apprentissage 2011-12 →", "2015-16 à 2020-21", "ordre fixe",
                 "au moins 0,001 ET de plus de 2 erreurs types", "tempo, forme_champ, debut_saison, fatigue, aller, deplacement",
                 "ajuster n'est pas décider", "JUGÉ QU'EN DIRECT", "150 premiers matchs suivis", "plus de 2 erreurs types",
                 "sinon on garde", "PROMOTION", "jamais jugés en coupe", "jugement UNIQUE 2021-22 → 2025-26",
                 "2021-23 et 2023-26", "n'est JAMAIS rejugé", "en attente", "buts à l'extérieur jusqu'en 2020-21",
                 "tirs au but à 50 / 50", "EN RODAGE", "graine 968", "entre 0,8 et 1,25", "aucun résultat n'est lu",
                 "l'APPRENTISSAGE seulement", "--malgre-absences"):
        assert bout in d, bout
    for bout in ("DEUX fois", "150 matchs jugés, une seule fois", "plus de 2 erreurs types", "sinon on garde",
                 "FACTEUR_PROLONGATION = 1/3", "p_k ∝ p_k^α · exp(d · [k = nul])", "1,5 si un pays est inconnu"):
        assert bout in C3.__doc__, bout
    regle = d.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].lower()
    for mot in INTERDITS:
        assert mot not in regle and mot not in C3.__doc__.lower(), mot
    assert (C3.FANTOME_N, C3.FANTOME_Z, C3.PRONOS_FANTOME) == (150, 2.0, ("1n2", "plus2.5", "btts"))
    assert C3.COVARIABLES == ("tempo", "forme_champ", "debut_saison", "fatigue", "aller", "deplacement")
    assert abs(C3.FACTEUR_PROLONGATION - 1 / 3) < 1e-12 and C3.DERNIERE_SAISON_BUTS_EXTERIEUR == 2020
    assert E3.APPRENTISSAGE[0] == "1112" and E3.APPRENTISSAGE[-1] == "2021" and E3.JUGEMENT == ["2122", "2223", "2324", "2425", "2526"]
    assert not set(E3.PLIS) & set(E3.JUGEMENT) and (E3.MT_APP_MIN, E3.MT_COUVERTURE, E3.QUALIF_MIN) == (300, 0.9, 30)
    assert set(E3.PRONOSTICS).isdisjoint({"1n2", "plus2.5", "btts"}) and len(E3.CLASSES) == 16
    assert "RÈGLE DU CLASSEMENT (écrite avant le code)" in CL.__doc__ and "pénalités de points" in CL.__doc__
    assert "sans prétention prédictive" in SC.__doc__


# ------------------------------------------------------------------ 2. reconnaissance des équipes
def test_codes_de_rechange_et_sonde(capsys):
    assert ES.LIGUES_NOUVELLES["POL"] == "pol.1" and ES.ALTERNATIVES["POL"][0] == "pol.1" and len(ES.ALTERNATIVES["POL"]) >= 3
    assert {"CRO", "SRB", "CZE", "UKR", "ISR", "CYP", "HUN", "BUL", "SVK", "SVN", "AZE", "KAZ"} <= set(ES.LIGUES_ESPN)
    assert set(ES.LIGUES_ESPN).isdisjoint(ES.LIGUES_DONNEES) and set(ES.LIGUES_ESPN) == set(ES.NOMS_LIGUES_ESPN)
    assert set(ES.LIGUES_ESPN) <= set(C3.PAYS) and set(CO.DIVS_NOUVEAUX) <= set(C3.PAYS)
    ES.reinitialiser()
    vus = []

    def get(u):
        vus.append(u)
        return {"events": []} if "pol.2" in u or "cro.1" in u else None
    assert ES.slug_de("POL", get) == "pol.2" and ES.slug_de("POL", get) == "pol.2"       # le premier code qui répond, retenu
    assert sum("pol." in u for u in vus) == 3 and ES.slug_de("SWZ", get) is None and ES.slug_de("CRO", get) == "cro.1"
    assert ES.slug_de("F1", lambda u: 1 / 0) == "fra.1"                                   # un code éprouvé n'est pas testé
    ES.reinitialiser()
    ES.main(["--sonde"], get=lambda u: None if "pol.1" in u else {"events": [], "items": [{"$ref": "http://x/leagues/pol.9?lang=en"}]})
    out = capsys.readouterr().out
    assert re.search(r"^code POL\s+pol\.1\s+HTTP .* REFUSÉ", out, flags=re.M)
    assert re.search(r"^code POL\s+pol\.ekstraklasa\s+HTTP .* répond", out, flags=re.M)
    assert re.search(r"^code CRO\s+cro\.1\s", out, flags=re.M) and "pol.9" in out
    for bout in ("987 a.", "987 b.", "987 c.", "987 d.", "987 e."):
        assert bout in out, bout
    ES.reinitialiser()


def test_relier_par_nom_prudent():
    fd = ["Young Boys", "Basel", "Zurich", "Grasshoppers", "St. Gallen", "Lausanne", "Servette", "Sion"]
    t = ES.relier_par_nom(["BSC Young Boys", "FC Basel 1893", "FC Zürich", "Grasshopper Club Zürich", "St Gallen", "Inconnue FC"], fd)
    assert t["BSC Young Boys"] == "Young Boys" and t["FC Basel 1893"] == "Basel" and t["St Gallen"] == "St. Gallen"
    assert "Inconnue FC" not in t
    assert "FC Zürich" not in t or t["FC Zürich"] == "Zurich"
    # deux noms pour la même équipe : aucun n'est relié ; un nom déjà dans la table n'est jamais touché
    assert ES.relier_par_nom(["Sion", "FC Sion"], ["Sion"]) == {}
    assert ES.relier_par_nom(["Basel"], fd, {"Basel": "Zurich"}) == {}
    assert ES.relier_par_nom(["FC Basel"], fd, {"Autre": "Basel"}) == {}


def test_fenetre_noms_championnat_d_ete(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    csv = ("Country,League,Season,Date,Time,Home,Away,HG,AG\nIreland,Premier,2026,20/03/2026,19:45,Bohemians,Derry,1,0\n"
           "Ireland,Premier,2026,02/10/2026,19:45,Derry,Bohemians,2,2\nIreland,Premier,2025,10/10/2025,19:45,Derry,Sligo,1,1\n")
    for s, L in CO.lire_csv_nouveau(csv).items():
        CO.poser("IRL", s, L)
    assert sorted(CO.charger("IRL")["saisons"]) == ["2526", "2627"]            # l'année civile est à cheval sur deux étiquettes
    auj, debut = dt.date(2026, 12, 14), dt.date(2026, 7, 1)
    d0, L = ES.fenetre_noms("IRL", auj, debut)
    assert d0 == dt.date(2025, 12, 14) and [r[0] for r in L] == ["2026-03-20", "2026-10-02"]   # 12 mois : toute la saison 2026
    d1, L1 = ES.fenetre_noms("F1", auj, debut)
    assert d1 == debut and L1 == [] and "IRL" in ES.ETE and "F1" not in ES.ETE


def _ev(ident, jour, dom, ext, sd, se, details=None, etat="post", **plus):
    return {"id": ident, "date": f"{jour}T19:00Z", "competitions": [{
        "date": f"{jour}T19:00Z", "status": {"type": {"state": etat, "completed": etat == "post", "name": plus.get("nom", "STATUS_FULL_TIME")}},
        "details": details or [],
        "competitors": [{"homeAway": "home", "id": "1", "team": {"id": "1", "displayName": dom}, "score": str(sd), **plus.get("h", {})},
                        {"homeAway": "away", "id": "2", "team": {"id": "2", "displayName": ext}, "score": str(se), **plus.get("a", {})}]}]}


def _but(minute, equipe, joueur, **plus):
    return {"type": {"text": "Goal"}, "clock": {"displayValue": minute}, "team": {"id": equipe}, "scoringPlay": True,
            "athletesInvolved": [{"displayName": joueur}], **plus}


def test_championnats_espn_collecte(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    monkeypatch.setattr(ES, "F_ETAT_ESPN", str(tmp_path / "championnats_espn.json"))
    monkeypatch.setattr(ES, "PAQUETS_LIGUES_ESPN", 3)
    vus = []

    def get(u):
        vus.append(u)
        if "cro.1" not in u:
            return None
        if "dates=201108" in u:
            return {"events": [_ev("7", "2011-08-06", "Dinamo Zagreb", "Hajduk Split", 2, 1),
                               _ev("8", "2011-08-07", "Rijeka", "Osijek", 0, 0, etat="pre")]}
        return {"events": []}
    assert ES.championnats_espn(get, dt.date(2026, 12, 14)) == 0
    doc = CO.charger("CRO")
    assert doc["source"] == "espn" and doc["saisons"] == {"1112": [["2011-08-06", "", "Dinamo Zagreb", "Hajduk Split", 2, 1] + [None] * 12]}
    etat = json.load(open(tmp_path / "championnats_espn.json", encoding="utf-8"))
    assert etat["codes"]["CRO"] == "cro.1" and etat["codes"]["SRB"] is None and etat["jusqua"]["CRO"] == "2011-09-29"
    assert len([u for u in vus if "cro.1" in u]) < 20 and not os.path.exists(tmp_path / "SRB.json.gz")   # budget : 3 tranches
    assert "codes refusés" in capsys.readouterr().out
    ch = MO.Championnat(doc)                                                    # lisible tel quel par le modèle
    table = C3.noms_complets({"E0": {"Club X": "X"}}, {"CRO": ch, "E0": MO.Championnat({"saisons": {}})}, ["CRO", "SRB"])
    assert table["CRO"] == {"Dinamo Zagreb": "Dinamo Zagreb", "Hajduk Split": "Hajduk Split"} and table["E0"] == {"Club X": "X"}
    ES.reinitialiser()


def test_un_mois_refuse_apres_un_succes_ne_bascule_plus_tout():
    ES.reinitialiser()
    appels = []

    def get(u):
        appels.append(u)
        if "-" in u.split("dates=")[-1]:
            return None                                                         # la plage est refusée
        return None if "dates=201110" in u else {"events": []}
    ES.evenements("fra.1", dt.date(2011, 9, 1), dt.date(2011, 9, 30), get)
    assert ES.FORMAT["mois"] is True
    ES.evenements("fra.1", dt.date(2011, 10, 1), dt.date(2011, 10, 30), get)   # ce mois échoue : lu jour par jour…
    assert ES.FORMAT["mois"] is True                                            # … sans condamner la suite du passage
    n = len(appels)
    ES.evenements("fra.1", dt.date(2011, 11, 1), dt.date(2011, 11, 30), get)
    assert len(appels) - n == 1
    ES.reinitialiser()


# ------------------------------------------------------------------ 3. lecture des détails ESPN (mi-temps, buteurs, cartons)
def test_details_espn_fabriques():
    D = [_but("12'", "1", "Avant Centre"), _but("45'+2'", "2", "Ailier", penaltyKick=True),
         {"type": {"text": "Yellow Card"}, "clock": {"displayValue": "41'"}, "team": {"id": "2"}, "yellowCard": True,
          "athletesInvolved": [{"displayName": "Rugueux"}]},
         _but("67'", "1", "Malchanceux", ownGoal=True),
         {"type": {"text": "Red Card"}, "clock": {"displayValue": "88'"}, "team": {"id": "1"}, "redCard": True,
          "athletesInvolved": [{"displayName": "Nerveux"}]},
         {"type": {"text": "Substitution"}, "clock": {"displayValue": "70'"}, "team": {"id": "1"}},
         _but("120'", "2", "Tireur", shootout=True)]
    stats = [{"name": "possessionPct", "displayValue": "55.3"}, {"name": "totalShots", "displayValue": "14"},
             {"name": "wonCorners", "displayValue": "6"}, {"name": "inconnue", "displayValue": "9"}, {"name": "yellowCards", "displayValue": "x"}]
    j = {"events": [_ev("1", "2026-12-09", "Paris", "Almaty", 2, 1, D, h={"statistics": stats}, a={"statistics": stats}),
                    _ev("2", "2026-12-09", "A", "B", 3, 1, [_but("10'", "1", "X")]),                # liste incomplète
                    _ev("3", "2026-12-09", "C", "D", 0, 0),
                    _ev("4", "2026-12-09", "E", "F", 1, 1, [], nom="STATUS_FINAL_PEN", h={"shootoutScore": 4, "linescores": [{"value": 0}, {"value": 1}]},
                        a={"shootoutScore": 3, "linescores": [{"value": 1}, {"value": 0}], "advance": False}),
                    _ev("5", "2026-12-09", "G", "H", 0, 0, etat="pre")]}
    L = {e["id"]: e for e in ES.lire(j)}
    d = L["1"]["det"]
    assert d["mt"] == [1, 1] and d["st"] == {"possession": [55.3, 55.3], "tirs": [14, 14], "corners": [6, 6]}
    assert [e[2:] for e in d["ev"]] == [["but", "dom", "Avant Centre", ""], ["jaune", "ext", "Rugueux", ""], ["pen", "ext", "Ailier", ""],
                                        ["csc", "dom", "Malchanceux", ""], ["rouge", "dom", "Nerveux", ""]]
    assert d["ev"][2][:2] == [45, "45'+2'"]
    assert "mt" not in L["2"]["det"] and len(L["2"]["det"]["ev"]) == 1          # jamais deviné : 1 but listé pour un 3-1
    assert L["3"]["det"] == {"mt": [0, 0]}
    assert L["4"]["det"] == {"mt": [0, 1], "fin": "tab", "tab": [4, 3]}
    assert "det" not in L["5"] and set(L["5"]) == {"id", "debut", "etat", "detail", "fini", "annule", "dom", "ext", "sd", "se"}
    # le résumé d'un match : passes décisives, statistiques d'équipe
    resume = {"header": {"competitions": [{"status": {"type": {"completed": True, "name": "STATUS_FULL_TIME"}},
                                           "competitors": [{"homeAway": "home", "id": "1", "score": "1"}, {"homeAway": "away", "id": "2", "score": "0"}]}]},
              "boxscore": {"teams": [{"homeAway": "home", "statistics": stats}, {"homeAway": "away", "statistics": stats}]},
              "keyEvents": [{"type": {"text": "Kickoff"}, "clock": {"displayValue": ""}},
                            {"type": {"text": "Goal", "type": "goal"}, "scoringPlay": True, "clock": {"displayValue": "23'"}, "team": {"id": "1"},
                             "participants": [{"athlete": {"displayName": "Buteur"}}, {"athlete": {"displayName": "Passeur"}}]},
                            {"type": {"text": "Yellow Card"}, "clock": {"displayValue": "60'"}, "team": {"id": "2"},
                             "participants": [{"athlete": {"displayName": "Averti"}}]}]}
    r = ES.lire_resume(resume)
    assert r["mt"] == [1, 0] and r["ev"] == [[23, "23'", "but", "dom", "Buteur", "Passeur"], [60, "60'", "jaune", "ext", "Averti", ""]]
    assert r["st"]["tirs"] == [14, 14]
    assert ES.lire_resume(None) == {} and ES.lire_resume({"header": {}}) == {} and ES.lire({"events": [{"id": "9"}]}) == []


def test_collecte_joueurs_et_details_coupes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ES, "F_JOUEURS", str(tmp_path / "joueurs.json.gz"))
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "coupes_details.json.gz"))
    monkeypatch.setattr(ES, "BUDGET_RESUMES_JOUEURS", 2)
    auj = dt.date(2026, 12, 14)
    resumes = []

    def get(u):
        if "summary?event=" in u:
            resumes.append(u)
            return {"header": {"competitions": [{"status": {"type": {"completed": True}}, "competitors": [
                {"homeAway": "home", "id": "1", "score": "1"}, {"homeAway": "away", "id": "2", "score": "0"}]}]},
                "keyEvents": [{"type": {"text": "Goal"}, "scoringPlay": True, "clock": {"displayValue": "9'"}, "team": {"id": "1"},
                               "participants": [{"athlete": {"displayName": "Buteur"}}, {"athlete": {"displayName": "Passeur"}}]}]}
        if "-" in u.split("dates=")[-1]:
            return None
        if "uefa.champions/" in u and "dates=202612" in u:
            return {"events": [_ev("77", "2026-12-09", "Paris", "Almaty", 1, 0, [_but("9'", "1", "Buteur")])]}
        if "fra.1" in u and "dates=202612" in u:
            return {"events": [_ev("55", "2026-12-12", "Lens FC", "Nice", 1, 0, [_but("9'", "1", "Buteur")]),
                               _ev("56", "2026-12-12", "Lyon", "Brest", 0, 0, etat="pre")]}
        return {"events": []}
    assert ES.joueurs(get, auj) == 0
    doc = ES.charger_joueurs()
    assert doc["saison"] == "2627" and set(doc["matchs"]) == {"F1", "E0", "D1", "I1", "SP1", "F2", "E1", "CL", "EL", "ECL"}
    v = doc["matchs"]["F1"]["55"]
    assert v["d"] == "2026-12-12" and v["s"] == [1, 0] and v["ev"][0][4:] == ["Buteur", "Passeur"] and v["resume"] is True
    assert "56" not in doc["matchs"]["F1"] and len(resumes) == 2                 # budget de résumés par passage
    n = len(resumes)
    assert ES.joueurs(get, auj) == 0 and len(resumes) == n                       # une seule tentative par match
    assert ES.charger_joueurs()["matchs"]["F1"]["55"]["ev"][0][5] == "Passeur"   # la passe n'est pas écrasée par le tableau
    assert ES.details_coupes(get, auj) == 0
    det = ES.charger_details()
    assert det["matchs"]["CL"]["77"] == {"mt": [1, 0]} and "ev" not in det["matchs"]["CL"]["77"]
    assert PV.details_coupes({"matchs": {"CL": {"77": ["2026-12-09T19:00Z", "Paris", "Almaty", 1, 0, "post"]}}}, det) == \
        {"CL:2026-12-09:Paris:Almaty": {"mt": [1, 0]}}
    ES.reinitialiser()


# ------------------------------------------------------------------ 4. le candidat : décidé sur l'apprentissage seulement
def test_apprendre_v3_egal_au_983_sans_covariable_et_tempo():
    _out, _etu, chs, reg, table, coupes, _docs, _det, _j = _v3()
    ms = [m for m in E3.matchs_joues(coupes, ["CA", "CB"]) if m["s"] in set(T.APP)]
    L = C3.enrichir(C2.preparer(ms, chs, reg, table), chs)
    a, b = C2.apprendre(L, list(chs), "E0", 4.0, {"etirement": True}), C3.apprendre(L, list(chs), "E0", 4.0, {"etirement": True})
    assert b["cov"] == [] and abs(a["beta"] - b["beta"]) < 1e-4 and abs(a["rho"] - b["rho"]) < 1e-3
    for d in a["decalages"]:
        assert abs(a["decalages"][d]["att"] - b["decalages"][d]["att"]) < 1e-4, d
    l = L[0]
    assert all(abs(x - y) < 1e-3 for x, y in zip(C2.attendus(a, l), C3.attendus(b, l)))
    assert set(l["z"]) == {"fc", "ds", "fat", "al", "dist"} and all(isinstance(v, float) for v in l["z"].values())
    # un monde où le niveau de buts varie moins que l'écart de force ne le dit : le coefficient « tempo » est négatif
    rng = np.random.default_rng(3)
    S = []
    for k in range(4000):
        a_, d_ = rng.normal(0, 0.35, 2), rng.normal(0, 0.35, 2)
        s, t = ((a_[0] - d_[1]) - (a_[1] - d_[0])) / 2, ((a_[0] - d_[1]) + (a_[1] - d_[0])) / 2
        dom, ext = ("E0", a_[0], d_[0]), ("E0", a_[1], d_[1])
        S.append({"coupe": "C", "s": "1516", "x": int(rng.poisson(math.exp(0.2 + s + 0.3 * t))),
                  "y": int(rng.poisson(math.exp(0.0 - s + 0.3 * t))), "dom": dom, "ext": ext, "dom0": dom, "ext0": ext,
                  "z": {"fc": float(rng.normal()), "al": 0.0}})
    p = C3.apprendre(S, ["E0"], "E0", 4.0, {"tempo": True, "forme_champ": True})
    assert len(p["cov"]) == 2 and -0.9 < p["cov"][0] < -0.5 and abs(p["cov"][1]) < 0.05 and p["options"]["tempo"] is True
    l = dict(S[0], dom=("E0", 0.6, -0.4), ext=("E0", 0.6, -0.4))                # deux équipes « ouvertes » : moins de buts qu'au 983
    sans = C3.apprendre(S, ["E0"], "E0", 4.0, {})
    assert sum(C3.attendus(p, l)) < sum(C3.attendus(sans, l))
    assert len(C3.colonnes(l, C3._options({"aller": True, "deplacement": True}))) == 3
    assert C3.distance("F1", "F2") == 0.0 and C3.distance("F1", "INC") == C3.DIST_INCONNUE and 2.0 < C3.distance("P1", "RUS") < 4.5


def test_candidat_decide_sans_le_jugement():
    a, b = _v3("appr")[0]["candidat"], _v3("triche_appr")[0]["candidat"]
    assert a == b and a["ajustement"] == ["1112", "1415"]                      # les scores du jugement n'y changent RIEN
    c, t = _v3()[0]["candidat"], _v3("triche")[0]["candidat"]
    for cle in ("options", "choix", "nul"):
        assert c[cle] == t[cle] == a[cle], cle                                   # les CHOIX ne lisent jamais le jugement
    assert c["ajustement"] == ["1112", "1617"] and c["parametres"] != t["parametres"]   # seuls les coefficients sont ajustés partout
    assert list(c["choix"]["options"]) == list(C3.COVARIABLES) and c["id"].startswith("987-") and c["id"] != a["id"]
    for o, v in c["choix"]["options"].items():
        assert v["retenue"] == (v["gain"] >= 0.001 and v["gain"] > 2 * v["erreur_type"]) == c["options"][o], o
    assert c["nul"]["retenue"] == bool(c["nul"]["gain"] >= 0.001 and c["nul"]["gain"] > 2 * c["nul"]["erreur_type"])
    assert c["fantome"] == {"n": 150, "erreurs_types": 2.0} and set(c["recalage"]) == {"CA", "CB"}
    assert set(c["recalage"]["CA"]["binaires"]) == set(C3.BINAIRES) and c["championnats"] == ["E0", "ZZ"]
    # aucune mesure du candidat sur le jugement n'est écrite ni affichée
    txt = json.dumps(c)
    assert "gain_moities" not in txt and "ece_modele" not in txt and "ll_naif" not in txt
    assert not any("candidat" in l and "moitiés" in l for l in _v3()[8])


def test_recalage_du_nul():
    rng = np.random.default_rng(11)
    L = []
    for k in range(2400):
        q = rng.dirichlet([5, 3, 4])
        v = q ** 1.2 * np.array([1.0, math.exp(0.35), 1.0])
        L.append({"coupe": "C", "s": f"s{k % 4}", "p": {"1": q[0], "N": q[1], "2": q[2], "btts": 0.5, "plus": {1.5: 0.7, 2.5: 0.5, 3.5: 0.3}},
                  "r": "1N2"[rng.choice(3, p=v / v.sum())], "tot": int(rng.integers(0, 6)), "btts": bool(k % 2)})
    a, d = C3.apprendre_nul(L)
    assert 0.9 < a < 1.5 and 0.2 < d < 0.5
    ch = C3.choisir_nul(L, ["C"], None)
    assert ch["retenue"] is True and ch["n"] == 2400 and ch["gain"] > 2 * ch["erreur_type"]
    rc = C3.apprendre_recalage(L, ["C", "D"], {"D": "C"}, nul=True)
    assert rc["D"]["herite_de"] == "C" and abs(rc["C"]["nul"] - round(d, 4)) < 1e-9
    p = {"1": 0.5, "N": 0.3, "2": 0.2, "btts": 0.5, "plus": {0.5: 0.9, 1.5: 0.7, 2.5: 0.5, 3.5: 0.3, 4.5: 0.1}}
    q = C3.recaler(p, rc["C"])
    assert q["N"] > 0.3 and abs(q["1"] + q["N"] + q["2"] - 1) < 1e-9 and p["N"] == 0.3 and C3.recaler(p, None) is p
    assert abs(sum(C3.recaler_1n2(p, 1.0, 0.0).values()) - 1) < 1e-12 and abs(C3.recaler_1n2(p, 1.0)["1"] - 0.5) < 1e-12
    assert C3.choisir_nul(L[:1], ["C"], None)["retenue"] is False


# ------------------------------------------------------------------ 5. le fantôme et la bascule
def _suivi(n, p_pub, p_cand, div="CL", cid="987-x", score=(2, 0), nv=None):
    tri = lambda v: {"1": v, "N": (1 - v) / 2, "2": (1 - v) / 2}                                     # noqa: E731
    out = {}
    for i in range(n):
        sc = list(score) if i % 4 else [0, 1]
        out[f"{div}:{i}"] = {"div": div, "debut": f"2027-01-{1 + i // 60:02d}T{i % 24:02d}:{i % 60:02d}Z", "dom": f"a{i}", "ext": "b",
                             "score": sc, "nv": nv or {"1": 0.45, "N": 0.25, "2": 0.3, "btts": 0.5, "plus2.5": 0.5},
                             "fant": {"id": cid, "pub": {"1n2": tri(p_pub), "plus2.5": 0.5, "btts": 0.5},
                                      "cand": {"1n2": tri(p_cand), "plus2.5": 0.5, "btts": 0.3}}}
    return out


def test_fantome_bascule_a_150_une_seule_fois():
    pub = {"CL": ["1n2", "plus2.5"], "EL": ["1n2"], "ECL": ["1n2"]}
    e = C3.juger_fantome(_suivi(149, 0.5, 0.7), None, "987-x", "2027-02-01", list(PV.COUPES), pub)
    assert e["jugements"] == {} and e["bascules"] == {} and e["suivis"] == 149 and e["journal"] == []     # avant 150 : rien
    e = C3.juger_fantome(_suivi(150, 0.5, 0.7), e, "987-x", "2027-02-02", list(PV.COUPES), pub)
    j = e["jugements"]["1n2"]
    assert j["n"] == 150 and j["mieux"] is True and j["gain"] > 2 * j["erreur_type"] and "1n2" in e["bascules"]
    assert C3.bascules(e, "987-x") == {"1n2"} | ({"btts"} if e["jugements"]["btts"]["mieux"] else set())
    assert abs(e["jugements"]["plus2.5"]["gain"]) < 1e-9 and e["jugements"]["plus2.5"]["mieux"] is False   # égalité : on garde
    assert len(e["journal"]) >= 3 and e["journal"][0]["date"] == "2027-02-02" and "remplace" in e["journal"][0]["fr"]
    for ligne in e["journal"]:
        assert set(ligne) >= {"date", "fr", "en"} and not any(m in (ligne["fr"] + ligne["en"]).lower() for m in INTERDITS)
    # jugé UNE fois : 300 matchs où le candidat est devenu mauvais n'y changent rien
    e2 = C3.juger_fantome(_suivi(300, 0.9, 0.1), copy.deepcopy(e), "987-x", "2027-03-01", list(PV.COUPES), pub)
    assert e2["jugements"] == e["jugements"] and e2["bascules"] == e["bascules"] and len(e2["journal"]) == len(e["journal"])
    # un candidat moins bon : on garde, et c'est écrit
    g = C3.juger_fantome(_suivi(150, 0.7, 0.5), None, "987-x", "2027-02-02", list(PV.COUPES), pub)
    assert g["jugements"]["1n2"]["mieux"] is False and "1n2" not in g["bascules"] and "gardé" in g["journal"][0]["fr"]
    # seuls les 150 PREMIERS matchs comptent ; les matchs d'un autre candidat ne comptent pas
    s = _suivi(150, 0.5, 0.7)
    s.update({k + "z": {**v, "debut": "2028-01-01T00:00Z", "fant": {**v["fant"], "cand": {**v["fant"]["cand"], "1n2": {"1": 0.01, "N": 0.01, "2": 0.98}}}}
              for k, v in _suivi(100, 0.5, 0.7).items()})
    assert C3.juger_fantome(s, None, "987-x", "j", list(PV.COUPES), pub)["jugements"]["1n2"]["gain"] == j["gain"]
    assert C3.juger_fantome(_suivi(200, 0.5, 0.7, cid="autre"), None, "987-x", "j", list(PV.COUPES), pub)["jugements"] == {}
    # un changement de candidat remet tout à zéro (le journal est gardé)
    n = C3.juger_fantome({}, e, "987-y", "2027-04-01", list(PV.COUPES), pub)
    assert n["candidat"] == "987-y" and n["bascules"] == {} and n["journal"] == e["journal"] and C3.bascules(e, "987-y") == set()
    assert C3.bascules(None, "x") == set() and C3.promotions({}, "x") == {}


def test_fantome_promotion_d_un_pronostic_non_publie():
    pub = {"CL": ["1n2", "plus2.5"], "EL": ["1n2", "btts"]}
    nv = {"1": 0.45, "N": 0.25, "2": 0.3, "btts": 0.7, "plus2.5": 0.5}          # le naïf annonce 70 % ; il arrive 0 % des fois
    e = C3.juger_fantome(_suivi(150, 0.5, 0.5, nv=nv), None, "987-x", "2027-02-02", list(PV.COUPES), pub)
    assert e["promotions"]["CL:btts"]["mieux"] is True and C3.promotions(e, "987-x") == {"CL": ["btts"]}
    assert "CL:1n2" not in e["essais"] and "CL:plus2.5" not in e["essais"]       # déjà publiés : pas concernés
    assert "EL:btts" not in e["essais"] and "ECL:btts" not in e["essais"]        # autre coupe : pas assez de matchs
    assert any(l.get("coupe") == "CL" and "publié en rodage" in l["fr"] for l in e["journal"])
    assert PV.publiables_coupes({"etat": "juge", "coupes": {"CL": {"publiables": ["plus2.5"]}}}, None, promus={"CL": ["btts"]}) == \
        {"CL": ["1n2", "plus2.5", "btts"]}
    assert abs(C3.perte("1n2", {"1": 0.5, "N": 0.25, "2": 0.25}, 2, 0) - math.log(2)) < 1e-12
    assert abs(C3.perte("btts", 0.25, 1, 1) - math.log(4)) < 1e-12 and abs(C3.perte("plus2.5", 0.25, 1, 1) + math.log(0.75)) < 1e-12


# ------------------------------------------------------------------ 6. les nouveaux pronostics
def test_nouveaux_pronostics_juges_une_fois():
    out, etu = _v3()[0], _v3()[1]
    for c in ("CA", "CB"):
        v = out["coupes"][c]
        assert set(v["pronostics"]) == set(E3.PRONOSTICS) and v["en_rodage"] is True
        for k, r in v["pronostics"].items():
            if not r["juge"]:
                assert k == "qualif" and r["publiable"] is False and "en attente" in r["raison"]
                continue
            assert r["n"] == 480 and r["n_moities"] == [240, 240] and r["juge_le"] == "2026-12-14"
            assert r["publiable"] == bool(r["gain"] > 0 and all(g > 0 for g in r["gain_moities"]) and r["calibration_ok"]), (c, k)
            assert r["calibration_ok"] == (r["ece_ok"] and r["pente_ok"])
        assert v["publiables"] == [k for k in E3.PRONOSTICS if v["pronostics"][k].get("juge") and v["pronostics"][k]["publiable"]]
        assert v["en_attente"] == ["qualif"] and "score_exact" in v["publiables"]
    assert out["nouveaux"]["mi_temps"]["n"] == 4 * 480 and 0.35 < out["nouveaux"]["mi_temps"]["kappa"] < 0.55
    assert abs(out["nouveaux"]["prolongation"] - 1 / 3) < 1e-12 and set(out["nouveaux"]["binaires"]["CA"]) == {"plus1.5", "plus3.5"}
    # jugement UNIQUE : relancée avec d'autres scores, l'étude relit les verdicts déjà rendus
    _r, chs, reg, table, coupes_t, _d, _ = T._etude(True)
    encore = E3.etudier(chs, reg, table, coupes_t, _details(coupes_t), etu, deja=out, **{**KW, "jour": "2027-01-01"})
    for c in ("CA", "CB"):
        for k in E3.PRONOSTICS:
            if out["coupes"][c]["pronostics"][k]["juge"]:
                assert encore["coupes"][c]["pronostics"][k] == out["coupes"][c]["pronostics"][k], (c, k)
    # sans mi-temps connue : les trois pronostics de mi-temps restent en attente, les autres sont jugés
    sans = _v3("sans_mt")[0]
    assert sans["nouveaux"]["mi_temps"] is None and set(E3.MI_TEMPS) <= set(sans["coupes"]["CA"]["en_attente"])
    assert sans["coupes"]["CA"]["pronostics"]["plus1.5"] == out["coupes"]["CA"]["pronostics"]["plus1.5"]


def test_json_d_etude_sans_nom_ni_mot_interdit():
    for cle in ("base", "espn"):
        txt = json.dumps(_v3(cle)[0], ensure_ascii=False, allow_nan=False).lower()
        for mot in INTERDITS + NOMS_MONDE:
            assert mot not in txt, (cle, mot)


def test_reconnaissance_avant_apres():
    base, espn = _v3()[0]["reconnaissance"], _v3("espn")[0]["reconnaissance"]
    assert base["avant"] == base["apres"] and base["championnats_avant"] == base["championnats_apres"] == 2
    assert espn["championnats_apres"] == 3 and espn["avant"] == base["avant"]
    for c in ("CA", "CB"):
        assert espn["avant"][c]["avec_inconnue"] > 500 and espn["apres"][c]["avec_inconnue"] == 0          # tout le monde est reconnu
        assert espn["apres"][c]["part"] == 0.0 and 0.3 < espn["avant"][c]["part"] < 0.7
        assert espn["avant_jugement"][c]["matchs"] == 480
    c = _v3("espn")[0]["candidat"]
    assert c["championnats"] == ["E0", "LO", "ZZ"] and c["codes_espn"] == ["LO"] and "LO" in c["parametres"]["decalages"]
    # le modèle PUBLIÉ ne voit pas le nouveau championnat : les nouveaux pronostics sont les mêmes
    assert _v3("espn")[0]["coupes"]["CA"]["pronostics"]["1N"]["gain"] == _v3()[0]["coupes"]["CA"]["pronostics"]["1N"]["gain"]


def test_qualification_et_grille():
    q = lambda al, ext=False, lam=1.5, mu=1.1: C3.qualification(lam, mu, 0.0, al, ext)               # noqa: E731
    assert q((3, 0)) > 0.93 and q((0, 3)) < 0.1 and q((0, 3)) < q((1, 1)) < q((3, 0))
    assert abs(q((1, 1), lam=1.3, mu=1.3) - 0.5) < 1e-9                                               # tout est symétrique : 50 / 50
    assert q((1, 1), ext=True) > q((1, 1)) and q((0, 0), ext=True) < q((0, 0))                        # buts à l'extérieur
    assert C3.buts_exterieur("2021") and not C3.buts_exterieur("2122")
    g = MO.grille(1.6, 1.0, -0.05)
    d = C3.depuis_grille(g, {"1": 0.5, "N": 0.25, "2": 0.25})
    assert abs(d["1N"] - 0.75) < 1e-12 and abs(d["12"] - 0.75) < 1e-12 and abs(sum(d["score_exact"].values()) - 1) < 1e-9
    assert len(d["score_exact"]) == 16 and d["ecart_dom2"] > d["ecart_ext2"] > 0 and C3.classe_score(4, 4) == "autre"
    l = {"s": "2223", "x": 1, "y": 0, "aller": (0, 1), "retour": True, "o": dt.date(2023, 3, 8).toordinal()}
    assert C3.aller_retour(l) and not C3.aller_retour({**l, "o": dt.date(2022, 10, 5).toordinal()})  # un « retour » de groupes n'en est pas un
    assert C3.qui_passe(l, {}) is None and C3.qui_passe(l, {"tab": [4, 5]}) == "ext" and C3.qui_passe(l, {"qual": "dom"}) == "dom"
    assert C3.qui_passe(l, {}, (True, False)) == "dom" and C3.qui_passe({**l, "x": 2}, {}) == "dom"
    assert C3.qui_passe({**l, "s": "1920", "x": 2, "y": 1, "aller": (0, 1)}, {}) == "ext"            # 2-2 au cumul, 1 but à l'extérieur
    mt = C3.apprendre_mi_temps([(1.5, 1.0, 1, 0)] * 40 + [(1.5, 1.0, 0, 1)] * 20 + [(1.5, 1.0, 0, 0)] * 40)
    assert abs(mt["kappa"] - 60 / 250) < 1e-4 and -0.25 <= mt["rho"] <= 0.25 and C3.apprendre_mi_temps([]) is None
    m = C3.mi_temps(1.5, 1.0, mt)
    assert abs(sum(m["mt_1n2"].values()) - 1) < 1e-9 and m["mt_plus0.5"] > m["mt_plus1.5"] > 0


def test_mesure_a_k_issues():
    rng = np.random.default_rng(2)
    P = rng.dirichlet(np.ones(16) * 2, size=600)
    o = np.array([rng.choice(16, p=p) for p in P])
    nv = np.tile(np.full(16, 1 / 16), (600, 1))
    r = C3.mesurer(P, o, nv, ["a" if i % 2 else "b" for i in range(600)], (["a"], ["b"]), tirages=200)
    assert r["n"] == 600 and r["gain"] > 0.2 and r["calibration_ok"] is True and r["publiable"] is True and r["n_moities"] == [300, 300]
    faux = C3.mesurer(P ** 3 / (P ** 3).sum(axis=1, keepdims=True), o, nv, ["a"] * 600, (["a"], ["b"]), tirages=200)
    assert faux["calibration_ok"] is False and faux["publiable"] is False and faux["gain_moities"][1] is None
    b = C3.mesurer(np.full(400, 0.6), np.arange(400) % 5 < 3, np.full(400, 0.5), ["a", "b"] * 200, (["a"], ["b"]), tirages=200)
    assert b["gain"] > 0 and b["pente"] is None and C3.mesurer([], [], [], [], (["a"], ["b"])) == {"n": 0, "publiable": False}


# ------------------------------------------------------------------ 7. la production
def _prod():
    out, _etu, _chs, _reg, _table, _coupes, _docs, _det, _j = _v3()
    etu, doc, table, docs = T._etude_prod()
    etu["coupes"] = {"CL": {**etu["coupes"]["CA"], "publiables": ["1n2", "btts"]}, "EL": {**etu["coupes"]["CB"], "publiables": ["1n2"]}}
    for bloc in ("parametres", "parametres_forme"):
        etu[bloc]["coupes"] = {"CL": etu[bloc]["coupes"]["CA"], "EL": etu[bloc]["coupes"]["CB"]}
    etu["recalage"] = {"CL": etu["recalage"]["CA"], "EL": etu["recalage"]["CB"]}
    doc["matchs"] = {"CL": doc["matchs"]["CA"], "EL": doc["matchs"]["CB"]}
    v3 = json.loads(json.dumps(out))
    v3["etat"] = "juge"
    v3["coupes"] = {"CL": v3["coupes"]["CA"], "EL": v3["coupes"]["CB"]}
    v3["nouveaux"]["binaires"] = {"CL": v3["nouveaux"]["binaires"]["CA"], "EL": v3["nouveaux"]["binaires"]["CB"]}
    c = v3["candidat"]
    for bloc in ("parametres", "parametres_forme"):
        c[bloc]["coupes"] = {"CL": c[bloc]["coupes"]["CA"], "EL": c[bloc]["coupes"]["CB"]}
    c["recalage"] = {"CL": {**c["recalage"]["CA"], "alpha": 1.7}, "EL": c["recalage"]["CB"]}     # un candidat nettement différent
    return etu, doc, table, docs, v3


def test_production_fantome_et_nouveaux_pronostics():
    etu, doc, table, docs, v3 = _prod()
    auj, maintenant, ch = dt.date(2017, 3, 1), "2017-03-01T08:00Z", (lambda d: docs[d])
    pubs = PV.publiables_coupes(etu, None, v3=v3)
    nouveaux = v3["coupes"]["CL"]["publiables"]
    assert pubs["CL"] == ["1n2", "btts"] + nouveaux and "qualif" not in pubs["CL"] and pubs["EL"][0] == "1n2"
    ms = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3)
    avant = PV.predire_coupes(etu, doc, table, maintenant, auj, {"CL": ["1n2", "btts"], "EL": ["1n2"]}, charger=ch)
    assert [m["id"] for m in ms] == [m["id"] for m in avant] and len(ms) == 4
    for m, a in zip(ms, avant):
        assert m["p"]["1n2"] == a["p"]["1n2"] and m["buts"] == a["buts"]         # ce qui est publié ne change PAS
        assert "_fant" not in a
        f = m["_fant"]
        assert f["id"] == v3["candidat"]["id"] and set(f["pub"]) == set(f["cand"]) == {"1n2", "plus2.5", "btts"}
        assert f["pub"]["1n2"] == m["p"]["1n2"] and f["cand"]["1n2"] != f["pub"]["1n2"]
        assert abs(sum(f["cand"]["1n2"].values()) - 1) < 3e-4
    cl = [m for m in ms if m["div"] == "CL"]
    for m in cl:
        assert set(m["p"]) == {"1n2", "btts"} | set(nouveaux), m["p"].keys()     # seulement les pronostics jugés publiables
        assert abs(sum(m["p"]["score_exact"].values()) - 1) < 2e-3 and len(m["p"]["score_exact"]) == 16
        assert abs(m["p"]["N2"] - (m["p"]["1n2"]["N"] + m["p"]["1n2"]["2"])) < 2e-4
        assert set(m["_nv"]) >= {"1", "N", "2", "btts", "plus2.5"} | {k for k in nouveaux if k in ("plus1.5", "N2", "12", "ecart_dom2", "ecart_ext2")}
    # le suivi fige les % des deux modèles ; aucun document du site ne les contient
    suivi = PV.suivre({}, ms, maintenant, {})
    assert suivi[ms[0]["id"]]["fant"] == ms[0]["_fant"]
    V = PV.versions(ms, PV.termines(suivi, auj, "2017-03-20T00:00Z"), {}, {}, {}, {}, [ms[0]["id"]], maintenant,
                    coupes={"CL": {"publiables": pubs["CL"], "historique": {}}}, extras={"journal_coupes": [{"date": "2027-02-02", "fr": "x", "en": "y"}]})
    for nom, v in V.items():
        txt = json.dumps(v)
        assert "fant" not in txt and '"cand"' not in txt and "_nv" not in txt, nom
        assert v["journal_coupes"][0]["fr"] == "x"
    assert V["plus"]["championnats"]["CL"]["nouveaux"] == nouveaux
    # bascule : le candidat remplace le modèle publié pour ce pronostic seulement
    etat = {"candidat": v3["candidat"]["id"], "bascules": {"1n2": {"n": 150}}, "promotions": {"EL:btts": {"n": 150}}}
    pubs2 = PV.publiables_coupes(etu, None, v3=v3, promus=C3.promotions(etat, v3["candidat"]["id"]))
    assert pubs2["EL"][:2] == ["1n2", "btts"]
    bs = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs2, charger=ch, v3=v3, fantome=etat)
    for m, b in zip(ms, bs):
        assert b["p"]["1n2"] == m["_fant"]["cand"]["1n2"] and b["_fant"]["pub"] == m["_fant"]["pub"]
        if m["div"] == "CL":
            assert b["p"]["btts"] == m["p"]["btts"]                              # pas basculé : toujours le modèle publié
        else:
            assert b["p"]["btts"] == m["_fant"]["cand"]["btts"]                  # promu : les % du candidat
    # un autre candidat que celui de l'état : aucune bascule
    autre = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3, fantome={**etat, "candidat": "987-autre"})
    assert autre[0]["p"]["1n2"] == ms[0]["p"]["1n2"]
    # un candidat cassé ne bloque jamais ce qui est publié
    casse = copy.deepcopy(v3)
    casse["candidat"]["parametres"] = {"coupes": {}}
    sans = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=casse)
    assert [m["p"]["1n2"] for m in sans] == [m["p"]["1n2"] for m in ms] and all("_fant" not in m for m in sans)


def test_production_etude_v3_absente_ou_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(PV, "ICI", str(tmp_path))
    assert PV.etude_v3() == {}
    for contenu in ("pas du json", json.dumps({"etat": "donnees_incompletes", "coupes": {}}), json.dumps([1])):
        open(tmp_path / "etude_coupes_v3_foot.json", "w", encoding="utf-8").write(contenu)
        assert PV.etude_v3() == {}, contenu
    etu = {"etat": "juge", "coupes": {"CL": {"publiables": ["plus2.5"]}}}
    assert PV.publiables_coupes(etu, None, v3={}) == {"CL": ["1n2", "plus2.5"]}                 # sans v3 : comme avant
    v3 = {"coupes": {"CL": {"publiables": ["1N", "qualif"], "pronostics": {"1N": {"juge": True}, "qualif": {"juge": False}}}}}
    assert PV.publiables_coupes(etu, {"CL": ["1N"]}, v3=v3) == {"CL": ["1n2", "plus2.5"]}      # retiré, ou pas encore jugé
    assert PV.publiables_coupes(etu, None, v3=v3) == {"CL": ["1n2", "plus2.5", "1N"]}


def test_suivi_des_nouveaux_pronostics():
    v = {"div": "CL", "score": [2, 0], "aller": [0, 1], "details": {"mt": [1, 0]}}
    assert PV.issue_suivi("score_exact", v) == "2-0" and PV.issue_suivi("score_exact", {**v, "score": [5, 4]}) == "autre"
    assert PV.issue_suivi("ecart_dom2", v) is True and PV.issue_suivi("ecart_ext2", v) is False and PV.jugeable("ecart_dom2")
    assert PV.issue_suivi("qualif", v) is True and PV.issue_suivi("qualif", {**v, "score": [1, 0]}) is None       # 1-1 au cumul
    assert PV.issue_suivi("qualif", {**v, "score": [1, 0], "details": {"tab": [3, 4]}}) is False
    assert PV.issue_suivi("qualif", {**v, "details": {"qual": "ext"}}) is False and PV.issue_suivi("qualif", {"score": [1, 0]}) is None
    assert PV.issue_suivi("mt_1n2", v) == "1" and PV.issue_suivi("mt_plus0.5", v) is True and not PV.jugeable("qualif")
    suivi = {f"CL:{i}": {"div": "CL", "date": "2027-01-01", "debut": "2027-01-01T20:00Z", "dom": "a", "ext": "b", "score": [2, 0],
                         "aller": [0, 1], "details": {"mt": [1, 0]},
                         "p": {"1n2": {"1": 0.6, "N": 0.2, "2": 0.2}, "score_exact": {"2-0": 0.3, "1-0": 0.2, "autre": 0.5},
                               "qualif": 0.7, "ecart_dom2": 0.4, "mt_1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}} for i in range(3)}
    b = PV.bilan_direct(suivi)["CL"]
    assert b["n"] == 3 and b["marches"]["score_exact"] == {"n": 3, "vu_juste": 0.0, "brier": round(0.49 + 0.04 + 0.25, 4)}
    assert b["marches"]["qualif"]["vu_juste"] == 100.0 and b["marches"]["ecart_dom2"]["vu_juste"] == 0.0
    assert b["marches"]["mt_1n2"]["vu_juste"] == 100.0
    json.dumps(b, allow_nan=False)


# ------------------------------------------------------------------ 8. classements, joueurs, chronologie
def test_classement_et_departage():
    M = [("2026-08-10", "A", "B", 2, 0), ("2026-08-11", "C", "D", 1, 0), ("2026-08-17", "B", "C", 3, 1),
         ("2026-08-18", "D", "A", 1, 1), ("2026-08-24", "A", "C", 0, 1), ("2026-08-25", "B", "D", 2, 2),
         ("2026-08-30", "E", "F", 4, 0), ("2026-09-02", "F", "E", 4, 0), ("2026-09-05", "X", "Y", None, None)]
    cl = CL.classement(M)
    assert [r["e"] for r in cl] == ["C", "A", "B", "E", "F", "D"]
    # C 6 pts ; A et B 4 pts, diff +1 chacun, A a marqué 3 buts et B 5… → B devant ? non : vérifié à la main ci-dessous
    a, b = next(r for r in cl if r["e"] == "A"), next(r for r in cl if r["e"] == "B")
    assert (a["pts"], a["diff"], a["bp"]) == (4, 1, 3) and (b["pts"], b["diff"], b["bp"]) == (4, 0, 5)   # la différence de buts d'abord
    e, f = next(r for r in cl if r["e"] == "E"), next(r for r in cl if r["e"] == "F")
    assert (e["pts"], e["diff"], e["bp"]) == (f["pts"], f["diff"], f["bp"]) == (3, 0, 4)                 # égalité complète : ordre alphabétique
    assert a == {"e": "A", "j": 3, "g": 1, "n": 1, "p": 1, "bp": 3, "bc": 2, "diff": 1, "pts": 4, "forme": "VND"}
    lignes = [[m[0], "", m[1], m[2], m[3], m[4]] + [None] * 12 for m in M if m[3] is not None]
    assert CL.classement(lignes) == cl                                           # mêmes résultats avec les lignes de collecte_foot
    s = CL.stats_competition(lignes)
    assert s["n"] == 8 and abs(s["buts"] - 22 / 8) < 0.006 and abs(s["dom"] + s["nul"] + s["ext"] - 100) < 0.2
    assert abs(s["plus25"] - 50.0) < 1e-9 and abs(s["btts"] - 37.5) < 1e-9 and CL.stats_competition([]) == {"n": 0}
    doc = {"saisons": {"2526": lignes, "2627": [["2026-08-09", "", "A", "B", 1, 0] + [None] * 12,
                                                ["2026-06-01", "", "A", "B", 9, 9] + [None] * 12]}}
    assert [r[0] for r in CL.lignes_saison(doc, dt.date(2026, 12, 14))] == ["2026-08-09", "2026-08-10", "2026-08-11", "2026-08-17",
                                                                            "2026-08-18", "2026-08-24", "2026-08-25", "2026-08-30", "2026-09-02"]
    assert CL.lignes_saison(doc, dt.date(2026, 12, 14), ete=True)[0][0] == "2026-06-01" and CL.debut_saison(dt.date(2027, 3, 1)) == "2026-07-01"
    h = CL.historique(doc, {"A", "Z"}, "2627")
    assert h == {"A": [["2526", 2, 4, 3]]}
    f2 = CL.face_a_face(doc, "B", "A", "2026-12-14")
    assert f2["n"] == 3 and (f2["v"], f2["nuls"], f2["d"]) == (0, 1, 2) and f2["matchs"][-1]["d"] == "2026-08-10"
    assert CL.face_a_face(doc, "A", "Z", "2026-12-14") is None
    # coupes : la phase de ligue seulement depuis 2024-25, sur les matchs de septembre à janvier
    cm = [("2026-09-16", "A", "B", 1, 0), ("2026-10-21", "B", "C", 2, 2), ("2027-02-17", "A", "C", 5, 0), ("2026-08-12", "Q", "R", 1, 0)]
    pl = CL.phase_de_ligue(cm, dt.date(2027, 3, 1))
    assert [r["e"] for r in pl] == ["A", "C", "B"] and pl[0]["j"] == 1
    assert CL.phase_de_ligue(cm, dt.date(2022, 3, 1)) is None and CL.phase_de_ligue([], dt.date(2027, 3, 1)) is None
    for L in ("fr", "en"):
        assert not any(m in CL.NOTE_CLASSEMENT[L].lower() for m in INTERDITS)


def test_joueurs_et_chronologie():
    ms = [{"dom": "Lens FC", "ext": "Nice", "ev": [[9, "9'", "but", "dom", "Buteur", "Passeur"], [30, "30'", "pen", "dom", "Buteur", ""],
                                                    [50, "50'", "csc", "ext", "Malchanceux", ""], [60, "60'", "jaune", "ext", "Rugueux", ""],
                                                    [61, "61'", "rouge", "ext", "Rugueux", ""], [70, "70'", "but", "", "Fantôme", ""], "abîmé"]},
          {"dom": "Nice", "ext": "Lens FC", "ev": [[5, "5'", "but", "ext", "Buteur", "Passeur"], [7, "7'", "but", "dom", "Niçois", ""]]},
          {"dom": "Lyon", "ext": "Brest", "ev": []}]
    j = CL.joueurs(ms, {"Lens FC": "Lens"}.get)
    assert j["n"] == 2 and j["buteurs"] == [["Buteur", "Lens", 3, 1], ["Niçois", None, 1, 0]] or j["buteurs"][0] == ["Buteur", "Lens", 3, 1]
    j = CL.joueurs(ms, lambda n: {"Lens FC": "Lens"}.get(n, n))
    assert j["buteurs"] == [["Buteur", "Lens", 3, 1], ["Niçois", "Nice", 1, 0]]                 # le contre son camp n'est crédité à personne
    assert j["passeurs"] == [["Passeur", "Lens", 2]] and j["jaunes"] == [["Rugueux", "Nice", 1]] == j["rouges"]
    c = CL.chrono({"ev": ms[0]["ev"], "st": {"tirs": [14, 9], "possession": [55.3, 44.7], "cassé": ["x", 1], "seul": [1]}, "mt": [2, 0]})
    assert c["ev"][0] == ["9'", "but", "dom", "Buteur", "Passeur"] and len(c["ev"]) == 6 and c["mt"] == [2, 0]
    assert c["st"] == {"tirs": [14, 9], "possession": [55.3, 44.7]} and CL.chrono({}) == {} and CL.chrono({"mt": ["a", 1]}) == {}
    fini = [{"id": "F1:2026-12-12:Lens:Nice", "div": "F1", "date": "2026-12-12", "dom": "Lens", "ext": "Nice", "fini": True, "score": [3, 0]},
            {"id": "F1:2026-12-12:Lyon:Brest", "div": "F1", "date": "2026-12-12", "dom": "Lyon", "ext": "Brest", "fini": True, "score": [0, 0]},
            {"id": "CL:2026-12-09:Paris:Almaty", "div": "CL", "date": "2026-12-09", "dom": "Paris", "ext": "Almaty", "fini": True, "score": [1, 0]}]
    dj = {"matchs": {"F1": {"55": {"d": "2026-12-12", "dom": "Lens FC", "ext": "Nice", "s": [3, 0], "ev": ms[0]["ev"][:2]},
                            "56": {"d": "2026-12-12", "dom": "Lyon", "ext": "Brest", "s": [1, 1], "ev": ms[1]["ev"]}},     # autre score : pas relié
                     "CL": {"77": {"d": "2026-12-10", "dom": "Paris", "ext": "Almaty", "s": [1, 0], "ev": ms[1]["ev"][:1], "mt": [1, 0]}}}}
    PV.chronologies(fini, {"F1": {"Lens FC": "Lens"}}, dj)
    assert fini[0]["chrono"]["ev"][1][1] == "pen" and "chrono" not in fini[1] and fini[2]["chrono"]["mt"] == [1, 0]


def _monde_site(tmp_path):
    """Un petit monde de site : la Ligue 1 (6 équipes), une coupe, des joueurs."""
    eq = ["Lens", "Nice", "Lyon", "Brest", "Paris SG", "Nantes"]
    rng = np.random.default_rng(9)
    saisons = {}
    for s, a in (("2425", 2024), ("2526", 2025), ("2627", 2026)):
        L = []
        for t, (i, j) in enumerate((i, j) for i in range(6) for j in range(6) if i != j):
            jour = dt.date(a, 8, 15) + dt.timedelta(days=(t % 15) * 7 + t // 15)
            if s == "2627" and jour > dt.date(2026, 12, 10):
                continue
            L.append([jour.isoformat(), "20:00", eq[i], eq[j], int(rng.poisson(1.5)), int(rng.poisson(1.1)), 0, 0, 10, 8, 4, 3,
                      int(rng.poisson(5)), int(rng.poisson(4)), int(rng.poisson(2)), int(rng.poisson(2)), 0, 0])
        saisons[s] = L
    docs = {"F1": {"div": "F1", "saisons": saisons}}
    coupe = {}
    for k in range(44):
        jour = dt.date(2025, 9, 16) + dt.timedelta(days=k * 11)
        dom, ext = (("Paris Saint-Germain", "Almaty") if k % 2 else ("Almaty", "Paris Saint-Germain")) if k % 3 == 0 else (f"Club {k % 7}", f"Club {(k + 3) % 7}")
        fini = jour < dt.date(2026, 12, 12)
        coupe[str(k)] = [f"{jour.isoformat()}T20:00Z", dom, ext, int(rng.poisson(1.6)) if fini else None, int(rng.poisson(1.0)) if fini else None,
                         "post" if fini else "pre"]
    doc_c = {"matchs": {"CL": coupe, "EL": {"e1": ["2027-01-21T20:00Z", "Lyonnais", "Porto", None, None, "pre"]}}}
    noms = {"F1": {"Paris Saint-Germain": "Paris SG", "Lens FC": "Lens"}}
    dj = {"matchs": {"F1": {"1": {"d": "2026-12-05", "dom": "Lens FC", "ext": "Nice", "s": [2, 1],
                                  "ev": [[9, "9'", "but", "dom", "Buteur", "Passeur"], [30, "30'", "pen", "dom", "Buteur", ""],
                                         [50, "50'", "but", "ext", "Niçois", ""], [61, "61'", "jaune", "ext", "Rugueux", ""]]}},
                     "CL": {"39": {"d": "2026-12-09", "dom": "Club 4", "ext": "Club 0", "s": [1, 0], "ev": [[3, "3'", "but", "dom", "Européen", ""]]}}}}
    return docs, doc_c, noms, dj


def test_statistiques_descriptives_et_competitions(tmp_path, monkeypatch):
    docs, doc_c, noms, dj = _monde_site(tmp_path)
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "absent.json.gz"))
    charger = lambda d: docs.get(d, {"div": d, "saisons": {}})                                       # noqa: E731
    ctx = PV.contexte_stats(doc_c, noms, {"parametres": {"decalages": {"F1": {"att": -0.1, "def": -0.2}, "INC": {"att": -0.5, "def": -0.5}}}}, charger=charger)
    ctx.details["3"] = {"mt": [1, 0], "st": {"tirs": [12, 7], "abîmé": "x"}, "fin": "ap"}
    st = ctx.match("CL", "2026-12-16", "Paris Saint-Germain", "Almaty")
    d, e = st["dom"], st["ext"]
    assert d["champ"] == {"code": "F1", "nom": "Ligue 1", "niveau": -0.3, "rang": 1, "sur": 1} and e["champ"] == {"code": "INC"}
    assert len(d["forme"]) == 5 and {f["c"] for f in d["forme"]} <= {"F1", "CL"} and all(f["r"] in "VND" and f["d"] < "2026-12-16" for f in d["forme"])
    assert d["forme"] == sorted(d["forme"], key=lambda f: f["d"]) and set(d["saison"]) == {"n", "bp", "bc", "dom", "ext"}
    assert d["saison"]["n"] == d["saison"]["dom"]["n"] + d["saison"]["ext"]["n"] and 1 <= d["classement"]["rang"] <= 6 == d["classement"]["sur"]
    assert set(d["moyennes"]) == {"corners", "jaunes"} and d["moyennes"]["corners"]["n"] >= 5
    eu = d["europe"]
    assert eu["n"] == eu["v"] + eu["nuls"] + eu["d"] == e["europe"]["n"] and eu["bp"] == e["europe"]["bc"] and eu["depuis"] == 2011
    assert d["parcours"]["n"] == len(d["parcours"]["matchs"]) and "saison" not in e and "classement" not in e
    assert st["face"]["n"] == eu["n"] and (st["face"]["v"], st["face"]["d"]) == (eu["v"], eu["d"]) and len(st["face"]["matchs"]) <= SC.FACE_MAX
    # rien du jour du match ni d'après n'est compté ; un match terminé porte ses statistiques de match
    tot = ctx.match("CL", "2025-09-16", "Almaty", "Paris Saint-Germain", ident="0", termine=True)
    assert "face" not in tot and "europe" not in tot["dom"] and tot["dom"]["forme"] == [] and "match" not in tot
    fin = ctx.match("CL", "2025-10-19", "Paris Saint-Germain", "Almaty", termine=True)
    assert fin["match"] == {"mt": [1, 0], "fin": "ap", "st": {"tirs": [12, 7]}} and fin["aller"]["d"] == "2025-09-16"
    # versions : Plus = tout ; compte = une partie ; sans compte = la forme
    assert SC.version(st, "plus") is st and SC.version(None, "plus") is None
    c, l = SC.version(st, "compte"), SC.version(st, "libre")
    assert set(c["dom"]) == {"forme", "parcours", "europe", "champ"} and "face" in c and "saison" not in c["dom"]
    assert set(l) == {"dom", "ext"} and set(l["dom"]) == {"forme"} == set(l["ext"])
    for x in (st, c, l, tot, fin):
        txt = json.dumps(x, allow_nan=False, ensure_ascii=False)
        assert "NaN" not in txt and not any(m in txt.lower() for m in INTERDITS)
    # compétitions : classement, résultats, joueurs, historique, bilan européen, prochaine journée de coupe
    monkeypatch.setattr(CO, "DIVS_DONNEES", {"P1": "Liga Portugal"})
    auj = dt.date(2026, 12, 14)
    P = PV.competitions(auj, noms, doc_c, dj, ctx, charger=charger)
    assert set(P) == {"F1", "CL", "EL"}                                         # P1 sans résultat : absent, sans erreur
    f1 = P["F1"]
    assert len(f1["classement"]) == 6 and f1["classement"] == CL.classement(CL.lignes_saison(docs["F1"], auj))
    assert len(f1["resultats"]) == f1["stats"]["n"] == sum(r["j"] for r in f1["classement"]) // 2
    assert f1["joueurs"]["buteurs"][0] == ["Buteur", "Lens", 2, 1] and f1["joueurs"]["n"] == 1
    assert f1["historique"]["Lens"][0][0] == "2526" and len(f1["historique"]["Lens"]) == 2 and f1["europe"]["Paris SG"]["n"] == eu["n"] + 0
    assert P["CL"]["coupe"] is True and P["CL"]["classement"][0]["j"] >= 1 and P["CL"]["prochain"] == "2026-12-22T20:00Z"
    assert P["EL"]["prochain"] == "2027-01-21T20:00Z" and "classement" not in P["EL"] and P["EL"]["stats"] == {"n": 0}
    json.dumps(P, allow_nan=False)
    # les statistiques des matchs du jour : coupe (selon la version) et championnat (face-à-face pour tous)
    ms = [{"id": "CL:2026-12-16:Paris Saint-Germain:Almaty", "div": "CL", "date": "2026-12-16", "dom": "Paris Saint-Germain", "ext": "Almaty",
           "debut": "2026-12-16T20:00Z", "p": {"1n2": {"1": 0.7, "N": 0.2, "2": 0.1}}, "buts": [2.0, 0.7]},
          {"id": "F1:2026-12-19:Lens:Nice", "div": "F1", "date": "2026-12-19", "dom": "Lens", "ext": "Nice", "debut": "2026-12-19T20:00Z",
           "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}, "buts": [1.5, 1.1]}]
    S = PV.stats_des_matchs(ms, [], ctx, charger=charger)
    assert S[ms[0]["id"]]["dom"]["europe"] == eu and S[ms[1]["id"]]["face"]["n"] >= 4
    regs = {"F1": {"publiables": ["1n2"]}}
    V = PV.versions(ms, [], regs, {}, {}, {}, [], "2026-12-14T10:00Z", coupes={"CL": {"publiables": ["1n2"], "historique": {}}},
                    extras={"competitions": P}, stats=S)
    assert "saison" in V["plus"]["matchs"][0]["stats"]["dom"] and "saison" not in V["compte"]["matchs"][0]["stats"]["dom"]
    assert set(V["libre"]["matchs"][0]["stats"]["dom"]) == {"forme"} and "face" not in V["libre"]["matchs"][0]["stats"]
    assert V["libre"]["matchs"][1]["stats"] == V["plus"]["matchs"][1]["stats"] == {"face": S[ms[1]["id"]]["face"]}
    assert V["libre"]["competitions"] == P and "p" not in V["libre"]["matchs"][0]                # les faits pour tous, pas les %
    V2 = PV.versions(ms, [], regs, {}, {}, {}, [ms[0]["id"]], "2026-12-14T10:00Z", coupes={"CL": {"publiables": ["1n2"], "historique": {}}}, stats=S)
    assert "saison" in V2["libre"]["matchs"][0]["stats"]["dom"]                                  # un match offert est entier
    assert PV.versions(ms, [], regs, {}, {}, {}, [], "x")["plus"]["matchs"][0].get("stats") is None


# ------------------------------------------------------------------ 9. la page
def _docs_page(tmp_path, monkeypatch):
    docs, doc_c, noms, dj = _monde_site(tmp_path)
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "absent.json.gz"))
    monkeypatch.setattr(CO, "DIVS_DONNEES", {})
    charger = lambda d: docs.get(d, {"div": d, "saisons": {}})                                       # noqa: E731
    ctx = PV.contexte_stats(doc_c, noms, {"parametres": {"decalages": {"F1": {"att": 0.0, "def": 0.0}}}}, charger=charger)
    auj = dt.date(2026, 12, 14)
    P = PV.competitions(auj, noms, doc_c, dj, ctx, charger=charger)
    loin = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%MZ")
    jour = loin[:10]
    ms = [{"id": f"F1:{jour}:Lens:Nice", "div": "F1", "comp": "Ligue 1", "date": jour, "heure": "20:00", "debut": loin, "dom": "Lens", "ext": "Nice",
           "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}, "plus2.5": 0.55}, "buts": [1.5, 1.1], "rho": -0.05, "scores": [[1, 1, 0.12]], "fiab": 80},
          {"id": f"CL:{jour}:Paris Saint-Germain:Almaty", "div": "CL", "comp": "Ligue des champions", "date": jour, "heure": "21:00",
           "debut": loin[:11] + "23:30Z", "dom": "Paris Saint-Germain", "ext": "Almaty", "rodage": True, "aller": [1, 2],
           "p": {"1n2": {"1": 0.7, "N": 0.2, "2": 0.1}, "plus1.5": 0.8, "1N": 0.9, "ecart_dom2": 0.4, "qualif": 0.62, "mt_plus0.5": 0.7,
                 "mt_1n2": {"1": 0.4, "N": 0.4, "2": 0.2}, "score_exact": {"1-0": 0.12, "2-0": 0.11, "autre": 0.2}}, "buts": [2.0, 0.7], "rho": -0.05}]
    fini = [{"id": "F1:2026-12-05:Lens:Nice", "div": "F1", "comp": "Ligue 1", "date": "2026-12-05", "heure": "20:00", "debut": "2026-12-05T20:00Z",
             "dom": "Lens", "ext": "Nice", "fini": True, "score": [2, 1], "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}, "buts": [1.5, 1.1]},
            {"id": "CL:2026-12-09:Club 4:Club 0", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-09", "heure": "20:00",
             "debut": "2026-12-09T20:00Z", "dom": "Club 4", "ext": "Club 0", "fini": True, "score": [1, 0], "rodage": True,
             "p": {"1N": 0.8}, "buts": [1.2, 1.0]}]
    PV.chronologies(fini, noms, dj)
    fini[0]["chrono"]["st"] = {"tirs": [14, 9], "possession": [55.3, 44.7]}
    S = PV.stats_des_matchs(ms, fini, ctx, charger=charger)
    hist = {"saisons": "2021-22 → 2025-26", "n": 748, "favori_gagne": 55.1, "brier_1n2": 0.58, "brier_1n2_naif": 0.64, "calibration_1n2": []}
    V = PV.versions(ms, fini, {"F1": {"publiables": ["1n2", "plus2.5"]}}, {}, {"F1": hist}, {}, [], "2026-12-14T10:00Z",
                    coupes={"CL": {"publiables": list(ms[1]["p"]), "historique": hist}},
                    extras={"competitions": P, "journal_coupes": [{"date": "2027-02-02", "fr": "Le nouveau modèle remplace l'ancien.", "en": "The new model replaces the old one."}]},
                    stats=S)
    sans_coupe_a_venir = copy.deepcopy(V["plus"])
    sans_coupe_a_venir["matchs"] = [m for m in sans_coupe_a_venir["matchs"] if m["div"] != "CL"]
    sans_coupe_a_venir["competitions"]["CL"].pop("prochain", None)
    abime = {"acces": "plus", "championnats": {"F1": {"nom": "Ligue 1", "publiables": ["1n2"]}, "CL": {"nom": "x", "coupe": True}},
             "matchs": [{**ms[1], "stats": {"dom": {"forme": [{"d": "x"}], "champ": {}, "saison": {}, "classement": {}, "moyennes": {"corners": {}},
                                                    "parcours": {"matchs": [{}]}, "europe": {}}, "ext": None, "face": {"matchs": [{}]}, "aller": {"s": None}},
                         "chrono": {"ev": [["", "but", "", "", ""]], "st": {"tirs": [None, 3]}, "mt": None}, "p": {"qualif": 0.5, "score_exact": {}}}],
             "competitions": {"F1": {"nom": "Ligue 1", "classement": [{"e": "Lens"}], "resultats": [["2026-12-05", "Lens", "Nice", 2, 1]], "stats": {"n": 1},
                                     "joueurs": {"buteurs": [["X", "Lens"]], "n": None}, "historique": {"Lens": [["2526"]]}},
                              "CL": {"nom": "x", "coupe": True, "stats": {}, "prochain": "pas une date"}}, "journal_coupes": [{"date": None}, None]}
    return {"plus": V["plus"], "compte": V["compte"], "libre": V["libre"], "sans_coupe": sans_coupe_a_venir, "abime": abime,
            "vide": {"acces": "libre", "championnats": {}, "matchs": []}}, V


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
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; }, E, vueMatchs, vueMatch, vueComp, vueEquipe, vueBilan, selecteur, carteCoupes, memComp, lireComp };`);
const P = f(...Object.values(env));
const out = {};
for (const [nom, d] of Object.entries(docs)) {
  P.set(d);
  const r = {};
  Object.assign(P.E, { vue: 'matchs', filtre: 'avenir', comp: '', match: null, onglet: 'classement', sem: null, equipe: null, rech: '' });
  r.matchs = P.vueMatchs();
  P.E.filtre = 'fini'; r.joues = P.vueMatchs();
  r.match = (d.matchs || []).map(m => { P.E.match = m.id; P.E.vue = 'match'; return P.vueMatch(); });
  r.comp = {};
  for (const k of Object.keys(d.competitions || { x: 1 })) for (const o of ['classement', 'resultats', 'joueurs', 'stats']) { P.E.comp = k; P.E.onglet = o; P.E.sem = null; r.comp[k + ':' + o] = P.vueComp(); }
  P.E.sem = 0; P.E.onglet = 'resultats'; P.E.comp = 'F1'; r.semaine0 = P.vueComp(); P.E.sem = null; P.E.onglet = 'classement';
  P.E.rech = 'le'; r.rech = P.vueComp(); P.E.rech = '';
  r.equipes = [];
  for (const k of Object.keys(d.competitions || {})) for (const l of (d.competitions[k].classement || []).slice(0, 3)) { P.E.equipe = { div: k, nom: l.e }; P.E.vue = 'equipe'; r.equipes.push(P.vueEquipe()); }
  P.E.equipe = { div: 'ZZ', nom: 'inconnue' }; P.E.vue = 'equipe'; r.equipe_inconnue = P.vueEquipe();
  r.bilan = P.vueBilan();
  P.E.comp = ''; r.selecteur = P.selecteur(true, false); r.selecteur2 = P.selecteur(false, true); r.carte = P.carteCoupes();
  P.memComp('CL'); r.memoire = P.lireComp();
  out[nom] = r;
}
console.log(JSON.stringify(out));
"""


def _rendre(tmp_path, docs, langue):
    (tmp_path / "harnais.mjs").write_text(HARNAIS, encoding="utf-8")
    (tmp_path / "docs.json").write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "harnais.mjs"), os.path.join(R, "algo", "foot.html"), str(tmp_path / "docs.json"), langue],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


def _textes(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _textes(v)
    elif isinstance(x, list):
        for v in x:
            yield from _textes(v)


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_page_rendue_sans_undefined_ni_nan(tmp_path, monkeypatch):
    docs, _V = _docs_page(tmp_path, monkeypatch)
    for langue in ("fr", "en"):
        out = _rendre(tmp_path, docs, langue)
        for nom, r in out.items():
            for t in _textes(r):
                for mauvais in ("undefined", "NaN", "null", "[object", "Invalid Date"):
                    assert mauvais not in t, (langue, nom, mauvais, t[max(0, t.find(mauvais) - 200):t.find(mauvais) + 80])
        p = out["plus"]
        # la carte des Coupes d'Europe, Ligue des champions en tête, en haut de la vue Matchs
        m = p["matchs"]
        assert m.index('class="coupes-e"') < m.index('class="comps"') < m.index('class="seg"') and 'class="coupe-c cl actif" data-coupe="CL"' in m
        assert m.index('data-coupe="CL"') < m.index('data-coupe="EL"') and "⭐" in p["carte"]
        assert ("Prochain match" if langue == "fr" else "Next match") in p["carte"]
        assert ("Prochaine journée" if langue == "fr" else "Next matchday") in p["carte"]            # Ligue Europa : la date annoncée
        assert ("en rodage" if langue == "fr" else "learning") in p["carte"]
        s = out["sans_coupe"]["carte"]                                                               # jamais vide : la carte reste
        assert 'data-coupe="CL"' in s and ("date à venir" if langue == "fr" else "date to come") in s
        assert out["vide"]["carte"] == "" and 'class="comps"' in out["vide"]["selecteur"] and "<select" not in out["vide"]["selecteur"]
        # 1009 : le sélecteur n'est plus un menu déroulant mais des pastilles (une par compétition) ; vue Matchs : « Tous »
        # puis les championnats (les coupes ont leurs cartes au-dessus) ; vue Classements : les coupes d'abord
        sel, sel2 = p["selecteur"], p["selecteur2"]
        assert "<select" not in sel + sel2 and "<optgroup" not in sel + sel2 and 'class="puce" data-c=' not in m
        assert sel.index('data-pc=""') < sel.index('data-pc="F1"') and 'data-pc="CL"' not in sel
        assert 'data-pc="CL"' in sel2 and 'data-pc="F1"' in sel2 and 'data-pc=""' not in sel2
        assert ("Tous les championnats" if langue == "fr" else "All competitions") in sel
        assert 'class="comp-p actif" data-pc="" aria-pressed="true"' in sel and sel.count('aria-pressed="true"') == 1
        assert ("en rodage" if langue == "fr" else "learning") in sel2
        assert p["memoire"] == "CL"                                                                  # le choix est gardé
        # « Tous » : la Ligue des champions remonte en tête du jour, avec son badge
        assert m.index("Paris Saint-Germain") < m.index('data-match="F1:') and 'class="b-cl"' in m
        # détail d'un match de coupe : nouveaux pronostics, statistiques ; selon la version
        mc = p["match"][1]
        for bout in (("Qualification", "Score exact", "Écart de buts", "Face-à-face", "Bilan européen depuis 2011", "Statistiques", "Parcours dans cette coupe")
                     if langue == "fr" else ("To qualify", "Exact score", "Winning margin", "Head-to-head", "European record since 2011", "Statistics", "Run in this cup")):
            assert bout in mc, bout
        assert "62" in mc and ("aller" if langue == "fr" else "first leg") in mc
        lib, cpt = out["libre"]["match"][1], out["compte"]["match"][1]
        assert ("Bilan européen depuis 2011" if langue == "fr" else "European record since 2011") not in lib and ("Forme" if langue == "fr" else "Form") in lib
        assert ("Bilan européen depuis 2011" if langue == "fr" else "European record since 2011") in cpt and ("Buts marqués – encaissés" if langue == "fr" else "Goals for – against") not in cpt
        assert "62" not in lib                                                                       # sans compte : aucun % de coupe
        # match de championnat terminé : la chronologie et les statistiques d'équipe
        mf = p["match"][2]
        assert "⚽ 9&#39;" in mf and "Buteur" in mf and "Passeur" in mf and "🟨" in mf and "(penalty)" in mf or "(pen.)" in mf
        assert ("Tirs" if langue == "fr" else "Shots") in mf and ("Possession" in mf)
        assert out["libre"]["match"][2].count("Buteur") == mf.count("Buteur")                        # des faits : visibles par tous
        # la vue Compétition et la vue Équipe
        c = p["comp"]
        assert "<table" in c["F1:classement"] and c["F1:classement"].count("<tr>") == 7 and "data-eq=\"F1|Lens\"" in c["F1:classement"]
        assert ("Départage" if langue == "fr" else "Tie-break") in c["F1:classement"] and ("pénalités de points" if langue == "fr" else "points deductions") in c["F1:classement"]
        assert "data-sem=" in c["F1:resultats"] and "Buteur" in c["F1:joueurs"] and "(1 pen.)" in c["F1:joueurs"]
        assert ("buts par match" if langue == "fr" else "goals per match") in c["F1:stats"]
        assert ("Phase de ligue" if langue == "fr" else "League phase") in c["CL:classement"] and "Européen" in c["CL:joueurs"]
        assert p["semaine0"] != c["F1:resultats"] and 'data-rech' in p["rech"] and 'data-eq="F1|Lens"' in p["rech"]
        eq = p["equipes"][0]
        for bout in (("Derniers résultats", "Saison par saison", "À domicile", "Classement") if langue == "fr"
                     else ("Latest results", "Season by season", "Home", "Table")):
            assert bout in eq, bout
        assert out["libre"]["comp"]["F1:classement"] == c["F1:classement"]                           # le classement est visible par tous
        assert ("Journal du modèle" if langue == "fr" else "model log") in p["bilan"]
        assert "<h2>" in out["plus"]["equipe_inconnue"]                                              # équipe inconnue : retour à la compétition


def test_page_source_987():
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    bloc = h[h.index("/* ------------------------------------------------------------------ 987 :"):h.index("/* 987-fin */")]
    for bout in ("function selecteur(", "function carteCoupes(", "function vueComp(", "function vueEquipe(", "function statsMatch(",
                 "function chronoHtml(", "function nouveauxCoupe(", "try { localStorage.setItem('ft_comp'", "new URLSearchParams(location.search).get('c')",
                 "pastillesComp(", "data-coupe", "tx(\"Coupes d'Europe\", 'European cups')"):
        assert bout in bloc, bout
    assert h.index("${carteCoupes()}${selecteur(true, false)}") > 0 and '<div class="puces">' not in h
    assert "<optgroup" not in h and "data-sel " not in h and "tx('Tous les championnats', 'All competitions')" in h   # 1009 : des pastilles
    assert 'data-v="comp"' in h and ".coupe-c.actif{" in h and ".sel{" in h and "min-height:48px" in h
    assert "E.vue === 'comp' ? vueComp() : E.vue === 'equipe' ? vueEquipe()" in h
    bas = re.sub(r"\bvalue=|\.value\b", "", bloc.lower())                      # l'attribut HTML « value » n'est pas un texte du site
    for mot in ("marché", "pinnacle", "value", "cote", "à parier", "bet on", "uefa", "conseil"):
        assert mot not in bas, mot
    assert "itf" not in re.sub(r"[a-z]itf|itf[a-z]", "", bas)
    assert "tx('en rodage', 'learning')" in h and "RODAGE" in bloc and "Ils n'entrent pas dans le % de l'algo." in bloc   # 1009 : le badge (RODAGE) remplace le texte du menu


def test_pages_google_enrichies(tmp_path, monkeypatch):
    import pages_foot as PG
    docs, V = _docs_page(tmp_path, monkeypatch)
    doc = V["plus"]
    monkeypatch.setattr(PG, "lignes_saison", lambda div, saison: [r for r in _monde_site(tmp_path)[0]["F1"]["saisons"]["2627"]] if div == "F1" else [])
    pages = PG.construire(doc, dt.date(2026, 12, 14))
    for L, P in (("fr", ""), ("en", "en/")):
        ch = pages[P + "foot/ligue-1.html"]
        for bout in (("Les chiffres de la saison", "Buteurs, passeurs et cartons", "buts par match") if L == "fr"
                     else ("The season in numbers", "Scorers, assists and cards", "goals per match")):
            assert bout in ch, bout
        assert "Buteur" in ch and "(1 pen.)" in ch
        eq = next(v for k, v in pages.items() if k.startswith(P + "foot/equipe/") and "lens" in k)
        for bout in (("Saison par saison", "Joueurs de l&#x27;équipe") if L == "fr" else ("Season by season", "Team players")):
            assert bout in eq, bout
        psg = next(v for k, v in pages.items() if k.startswith(P + "foot/equipe/") and "paris" in k)
        assert ("Coupes d&#x27;Europe depuis 2011" if L == "fr" else "European cups since 2011") in psg
        joue = next(v for k, v in pages.items() if k.startswith(P + "foot/match/") and "2026-12-05" in k)
        assert ("Le film du match" if L == "fr" else "Match timeline") in joue and "⚽ 9&#x27;" in joue and "Passeur" in joue
    for k, v in pages.items():
        if k.endswith(".html"):
            assert "undefined" not in v and "NaN" not in v and ">None" not in v and " None" not in v, k
    # aucun % de l'algo dans le HTML d'un match à venir (règle existante) ; 988 : les coupes ont maintenant leurs pages
    venir = next(v for k, v in pages.items() if k.startswith("foot/match/ligue-1-") and "2026-12-05" not in k)
    assert "50 %" not in venir.split("<script")[0] and any(k.startswith("foot/match/ligue-des-champions-") for k in pages)
    # sans les blocs « competitions » : les pages d'avant, sans erreur (988 : sauf les pages des clubs connus par les coupes,
    # qui dépendent du lien club → championnat porté par ces blocs, et la page d'une coupe connue seulement par eux)
    sans = PG.construire({**doc, "competitions": None}, dt.date(2026, 12, 14))
    hors_clubs = lambda P: {k for k in P if "/equipe/europe-" not in k and "ligue-europa" not in k}  # noqa: E731 — la Ligue Europa n'est connue que par ces blocs
    assert "Les chiffres de la saison" not in sans["foot/ligue-1.html"] and hors_clubs(sans) == hors_clubs(pages)
    assert PG.panneau_chrono({"fini": True, "dom": "A", "ext": "B", "chrono": {"ev": [["x"], None], "st": {"tirs": [None, 2]}}}) .count("–") == 1
    assert PG.panneau_chrono({"fini": False, "chrono": {"ev": [["9'", "but", "dom", "X", ""]]}}) == "" and PG._series([(1, 0), (0, 0), (2, 0)])[0] == ("invaincu", 3)


# ------------------------------------------------------------------ 10. workflows et contraintes
def test_workflows_987():
    W = os.path.join(R, ".github", "workflows")
    v3 = open(os.path.join(W, "foot_etude_coupes_v3.yml"), encoding="utf-8").read()
    q = open(os.path.join(W, "foot_quotidien.yml"), encoding="utf-8").read()
    s = open(os.path.join(W, "foot_espn_sonde.yml"), encoding="utf-8").read()
    for txt in (v3, q, s):
        for ligne in txt.splitlines():
            m = re.match(r"\s*-?\s*name:\s*(.*)$", ligne)
            if m:
                assert ": " not in m.group(1), ligne
        assert "secrets." not in txt or "R2_" in txt
    assert v3.startswith("name: Foot - étude des Coupes d'Europe v3 (paquet 987)\n") and "workflow_dispatch:" in v3 and "schedule" not in v3
    assert "group: foot-quotidien" in v3 and "secrets." not in v3 and "python foot/etude_coupes_v3_foot.py $OPTIONS" in v3
    for cmd in ("--championnats-espn --tout", "--details-coupes --tout", "--noms-historique --tout", "--coupes --tout"):
        assert cmd in v3, cmd
    assert "git add -- foot/brut" in v3 and "foot/etude_coupes_v3_foot.json" in v3
    etape = q[q.index("- name: Championnats ESPN, détails des coupes et joueurs (987)"):q.index("- name: Publier les résultats")]
    assert "continue-on-error: true" in etape and "timeout-minutes: 12" in etape
    for cmd in ("--championnats-espn", "--details-coupes", "--joueurs"):
        assert f"python foot/espn_foot.py {cmd} " in etape, cmd
    assert q.index("(987)") < q.index("- name: Publier les résultats") < q.index("- name: Prévisions (coffre R2)")
    assert "python foot/espn_foot.py --sonde" in s and "987" in s
    assert (ES.PAQUETS_LIGUES_ESPN, ES.PAQUETS_DETAILS, ES.BUDGET_RESUMES, ES.PAQUETS_JOUEURS, ES.BUDGET_RESUMES_JOUEURS) == (150, 60, 40, 40, 60)


def test_contraintes_du_paquet():
    for nom in ("coupes_v3_foot.py", "etude_coupes_v3_foot.py", "stats_coupes_foot.py", "classements_foot.py", "espn_foot.py",
                "previsions_foot.py"):
        chemin = os.path.join(R, "foot", nom)
        src = open(chemin, encoding="utf-8").read()
        for mod in ("scipy", "sklearn", "pandas", "yaml", "PIL", "requests"):
            assert not re.search(rf"^\s*(import|from)\s+{mod}\b", src, flags=re.M), (nom, mod)
        if os.path.exists("/usr/bin/python3.11"):
            r = subprocess.run(["/usr/bin/python3.11", "-m", "py_compile", chemin], capture_output=True, text=True,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPYCACHEPREFIX": "/tmp/pyc987"})
            assert r.returncode == 0, r.stderr
    for nom in ("stats_coupes_foot.py", "classements_foot.py"):
        assert "numpy" not in open(os.path.join(R, "foot", nom), encoding="utf-8").read().split('"""', 2)[2]
    # la règle du 983 et ses constantes ne bougent pas : le modèle publié est calculé à l'identique
    assert C2.OPTIONS == ("etirement", "phase", "retour", "recence", "forme_connus") and PV.EXCEPTIONS_COUPES == {"CL": ["1n2"]}
    assert PV.CLE_FANTOME == "prive/foot/fantome.json" and PV.CLE_FANTOME.startswith("prive/")
    assert set(PV.SCORES_EXACTS) == set(C3.SCORES) and PV.PRONOS_983 == C3.PRONOS_FANTOME
    for k in E3.PRONOSTICS:
        assert k in PV.LIB, k
