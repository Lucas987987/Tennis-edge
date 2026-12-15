"""Paquet 1009 (Lucas, 14/12/2026) — page foot : les compétitions en pastilles sur 2 lignes (plus de menu déroulant),
le bouton retour du navigateur qui revient à l'étape d'avant ; classements officiels, compositions, blessés et
suspendus, effectifs et chiffres des équipes (foot/equipes_foot.py). Des FAITS : rien n'entre dans un % de l'algo.

Tout est isolé des vraies données : les formes de la source sont fabriquées ici, foot/brut est remplacé par un dossier
temporaire, aucune lecture réseau, aucun fichier du dépôt écrit."""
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

import collecte_foot as CO  # noqa: E402
import equipes_foot as EQ  # noqa: E402
import espn_foot as ES  # noqa: E402
import previsions_foot as PV  # noqa: E402

AUJ = dt.date(2026, 12, 14)
MAINTENANT = dt.datetime(2026, 12, 14, 18, 41, tzinfo=dt.timezone.utc)
PAGE = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()


# ------------------------------------------------------------------ formes fabriquées de la source
def _stats(j, g, n, p, bp, bc, pts, rang, ded=0):
    return [{"name": k, "value": v, "displayValue": str(v)} for k, v in
            (("gamesPlayed", j), ("wins", g), ("ties", n), ("losses", p), ("pointsFor", bp), ("pointsAgainst", bc),
             ("pointDifferential", bp - bc), ("points", pts), ("rank", rang), ("deductions", ded))]


def _entree(ident, nom, *a, note=None, **k):
    e = {"team": {"id": str(ident), "displayName": nom, "abbreviation": nom[:3].upper()}, "stats": _stats(*a, **k)}
    if note:
        e["note"] = {"description": note, "rank": 1}
    return e


def _classement_brut():
    return {"name": "French Ligue 1", "children": [{"name": "2026-27 Ligue 1", "standings": {"seasonDisplayName": "2026-27", "entries": [
        _entree(2, "Nice", 15, 8, 3, 4, 22, 15, 27, 2),
        _entree(1, "Paris Saint-Germain", 15, 12, 2, 1, 40, 10, 38, 1, note="Champions League"),
        _entree(3, "RC Lens", 15, 7, 3, 5, 20, 18, 21, 3, ded=3),
        {"team": {"displayName": "Sans statistiques"}}, None, "x"]}}]}


def _joueur(nom, poste, numero, age=25, **extra):
    return {"displayName": nom, "jersey": str(numero), "age": age, "citizenship": "France",
            "position": {"abbreviation": poste, "displayName": poste}, "status": {"name": "Active"}, "injuries": [], **extra}


def _effectif_brut():
    return {"team": {"id": "1"}, "athletes": [
        _joueur("Milieu Deux", "M", 8), _joueur("Gardien Un", "G", 1, 31),
        _joueur("Défenseur Blessé", "D", 4, injuries=[{"status": "Out", "details": {"type": "Hamstring", "returnDate": "2027-01-10T00:00Z"}}]),
        _joueur("Attaquant Suspendu", "F", 9, status={"name": "Suspended"}),
        {"displayName": "", "jersey": "99"}, None, 7]}


def _titulaire(k, starter=True, place=None):
    return {"starter": starter, "jersey": str(k), "formationPlace": None if place is None else str(place),
            "athlete": {"displayName": f"Joueur {k}"}, "position": {"abbreviation": "G" if k == 1 else "M"}}


def _resume_brut(n_dom=11, n_ext=11, absents=False):
    j = {"header": {"competitions": [{"competitors": [{"homeAway": "home", "id": "1"}, {"homeAway": "away", "id": "2"}]}]},
         "rosters": [{"homeAway": "home", "formation": "4-3-3", "team": {"id": "1"},
                      "roster": [_titulaire(k, place=n_dom + 1 - k) for k in range(1, n_dom + 1)] + [_titulaire(20, False), _titulaire(21, False)]},
                     {"homeAway": "away", "formation": "pas un système", "team": {"id": "2"},
                      "roster": [_titulaire(k) for k in range(1, n_ext + 1)]}]}
    if absents:
        j["injuries"] = [{"team": {"id": "2"}, "injuries": [{"athlete": {"displayName": "Absent Ext"}, "status": "Doubtful",
                                                             "details": {"type": "Knee"}}, {"athlete": {}}]}]
    return j


# ------------------------------------------------------------------ 1. lecture des formes
def test_lire_classement_formes():
    r = EQ.lire_classement(_classement_brut())
    assert r["saison"] == "2026-27" and len(r["groupes"]) == 1 and r["groupes"][0]["nom"] == "2026-27 Ligue 1"
    L = r["groupes"][0]["lignes"]
    assert [x["e"] for x in L] == ["Paris Saint-Germain", "Nice", "RC Lens"]              # triées par rang ; ligne illisible écartée
    assert L[0] == {"e": "Paris Saint-Germain", "rang": 1, "j": 15, "pts": 38, "id": "1", "g": 12, "n": 2, "p": 1, "bp": 40,
                    "bc": 10, "diff": 30, "note": "Champions League"}
    assert L[2]["ded"] == 3 and "ded" not in L[0]
    # la forme sans « children » (classement à la racine) et une compétition à plusieurs groupes
    racine = {"standings": {"entries": _classement_brut()["children"][0]["standings"]["entries"][:2]}}
    assert len(EQ.lire_classement(racine)["groupes"][0]["lignes"]) == 2
    poules = {"children": [{"name": "Groupe A", "standings": {"entries": [_entree(1, "A", 1, 1, 0, 0, 2, 0, 3, 1), _entree(2, "B", 1, 0, 0, 1, 0, 2, 0, 2)]}},
                           {"name": "Groupe B", "standings": {"entries": [_entree(3, "C", 1, 0, 1, 0, 1, 1, 1, 1)]}}]}
    assert [g["nom"] for g in EQ.lire_classement(poules)["groupes"]] == ["Groupe A", "Groupe B"]
    for brut in (None, {}, [], "x", 3, {"children": "x"}, {"children": [None, {"standings": {"entries": [{}, {"team": {}}]}}]},
                 {"standings": {"entries": [{"team": {"displayName": "X"}, "stats": [{"name": "points", "value": "abc"}]}]}}):
        assert EQ.lire_classement(brut) == {}                                           # absence de champ → rien


def test_lire_effectif_formes():
    r = EQ.lire_effectif(_effectif_brut())
    assert [x[0] for x in r["joueurs"]] == ["Gardien Un", "Défenseur Blessé", "Milieu Deux", "Attaquant Suspendu"]   # G, D, M, A
    assert r["joueurs"][0] == ["Gardien Un", "G", "1", 31, "France"] and r["joueurs"][3][1] == "A"
    assert r["absents"] == [["Défenseur Blessé", "blessure", "Out", "Hamstring", "2027-01-10"],
                            ["Attaquant Suspendu", "suspension", "Suspended", "", ""]]
    groupe = {"athletes": [{"position": "x", "items": [_joueur("A", "G", 1)]}, {"items": [_joueur("B", "D", 2), None]}]}
    assert [x[0] for x in EQ.lire_effectif(groupe)["joueurs"]] == ["A", "B"]
    for brut in (None, {}, [], "x", {"athletes": None}, {"athletes": [None, 3, {}]}):
        assert EQ.lire_effectif(brut) == {"joueurs": [], "absents": []}
    assert EQ.lire_effectif({"athletes": [_joueur("Sans âge", "", 0, age=None)]})["joueurs"] == [["Sans âge", "", "0", None, "France"]]


def test_lire_compositions_formes():
    c = EQ.lire_compositions(_resume_brut())
    assert sorted(c) == ["dom", "ext"] and c["dom"]["sys"] == "4-3-3" and c["ext"]["sys"] == ""      # un système illisible : vide
    assert len(c["dom"]["onze"]) == 11 and c["dom"]["onze"][0] == ["11", "Joueur 11", "M"]            # ordre des places
    assert c["dom"]["banc"] == [["20", "Joueur 20", "M"], ["21", "Joueur 21", "M"]] and c["ext"]["banc"] == []
    assert sorted(EQ.lire_compositions(_resume_brut(n_ext=10))) == ["dom"]                            # dix titulaires : rien pour ce côté
    assert EQ.lire_compositions(_resume_brut(n_dom=12, n_ext=9)) == {}
    avant = {"rosters": [{"homeAway": "home", "roster": [_titulaire(k, False) for k in range(1, 26)]}]}
    assert EQ.lire_compositions(avant) == {}                                                          # avant la publication
    for brut in (None, {}, [], "x", {"rosters": "x"}, {"rosters": [None, {}, {"homeAway": "home", "roster": "x"}]}):
        assert EQ.lire_compositions(brut) == {} and EQ.lire_absents_resume(brut) == {}
    assert EQ.lire_absents_resume(_resume_brut()) == {}                                               # pas de champ « injuries » : rien
    assert EQ.lire_absents_resume(_resume_brut(absents=True)) == {"ext": [["Absent Ext", "blessure", "Doubtful", "Knee", ""]]}


# ------------------------------------------------------------------ 2. le choix officiel / calculé
def _calcule():
    return [{"e": "Paris SG", "j": 15, "pts": 38, "forme": "VVVNV"}, {"e": "Nice", "j": 15, "pts": 27, "forme": "VDNVV"},
            {"e": "Lens", "j": 15, "pts": 24, "forme": "DDVNV"}]


def _off(lu="2026-12-14T06:41Z", **k):
    return {"lu": lu, "slug": "fra.1", **EQ.lire_classement(_classement_brut()), **k}


def test_officiel_ou_calcule():
    assert EQ.officiel_valable(_off(), AUJ, _calcule())
    assert EQ.officiel_valable(_off("2026-12-11T06:41Z"), AUJ) and not EQ.officiel_valable(_off("2026-12-10T06:41Z"), AUJ)   # 3 jours au plus
    for mauvais in (None, {}, {"lu": "x"}, _off(groupes=[]), _off(groupes=[{"nom": "", "lignes": [{"e": "Seule", "j": 3, "pts": 4}]}]),
                    _off(groupes=[{"lignes": [{"e": "A", "j": 0, "pts": 0}, {"e": "B", "j": 0, "pts": 0}]}]),          # aucun match joué
                    _off(groupes=[{"lignes": [{"e": "A", "j": "3", "pts": 4}, {"e": "B", "j": 3, "pts": 1}]}])):
        assert not EQ.officiel_valable(mauvais, AUJ, _calcule()), mauvais
    # la source montre une autre saison ou une autre phase (bien moins de matchs que nos relevés) : le calculé reste
    peu = _off(groupes=[{"lignes": [{"e": "A", "j": 2, "pts": 4}, {"e": "B", "j": 2, "pts": 1}]}])
    assert EQ.officiel_valable(peu, AUJ, []) and not EQ.officiel_valable(peu, AUJ, _calcule())
    assert EQ.classement_officiel(peu, AUJ, _calcule()) is None and EQ.classement_officiel(None, AUJ, _calcule()) is None
    noms = {"F1": {"Paris Saint-Germain": "Paris SG"}}
    o = EQ.classement_officiel(_off(), AUJ, _calcule(), EQ.traducteur("F1", noms, _off(), _calcule()))
    L = o["groupes"][0]["lignes"]
    assert o["maj"] == "2026-12-14" and o["saison"] == "2026-27"
    assert [x["e"] for x in L] == ["Paris SG", "Nice", "Lens"]            # table des noms, puis rapprochement prudent (RC Lens → Lens)
    assert L[0]["forme"] == "VVVNV" and L[2]["pts"] == 21 and L[2]["ded"] == 3 and "id" not in L[0]
    comps = {"F1": {"nom": "Ligue 1", "classement": _calcule()}, "E0": {"nom": "Premier League", "classement": _calcule()}, "X": None}
    assert EQ.enrichir_competitions(comps, {"ligues": {"F1": _off(), "E0": _off("2026-12-01T00:00Z")}}, noms, AUJ) == 1
    assert "officiel" in comps["F1"] and "officiel" not in comps["E0"] and comps["F1"]["classement"] == _calcule()   # le calculé reste
    assert EQ.enrichir_competitions({"F1": {"classement": _calcule()}}, None, None, AUJ) == 0


def test_chiffres_equipes():
    R_ = [["2026-08-10", "Lens", "Nice", 2, 0], ["2026-08-17", "Nice", "Lens", 1, 1], ["2026-08-24", "Lens", "Lyon", 0, 3],
          ["2026-08-30", "Lens", "Brest", None, None], "x", ["court"]]
    c = EQ.chiffres_equipes(R_)
    lens = c["Lens"]
    assert lens["n"] == 3 and lens["bp"] == pytest.approx(1.0, abs=0.011) and lens["bc"] == pytest.approx(1.33, abs=0.011)
    assert lens["sans_encaisser"] == pytest.approx(33.3, abs=0.11) and lens["sans_marquer"] == pytest.approx(33.3, abs=0.11)
    assert lens["plus25"] == pytest.approx(33.3, abs=0.11) and lens["btts"] == pytest.approx(33.3, abs=0.11)
    assert lens["dom"]["n"] == 2 and lens["dom"]["pts"] == pytest.approx(1.5, abs=0.011) and lens["ext"]["pts"] == pytest.approx(1.0, abs=0.011)
    assert "ext" not in c["Lyon"] or c["Lyon"]["ext"]["n"] == 1
    assert "dom" not in c["Lyon"] and EQ.chiffres_equipes([]) == {} and EQ.chiffres_equipes(None) == {}


def _doc_eff(absents_f1=True, lu="2026-12-14"):
    j = [["Gardien Un", "G", "1", 31, "France"]]
    return {"equipes": {
        "F1:1": {"lu": lu, "div": "F1", "nom": "Paris Saint-Germain", "joueurs": j, "absents": [["Défenseur Blessé", "blessure", "Out", "Hamstring", ""]] if absents_f1 else []},
        "F1:3": {"lu": lu, "div": "F1", "nom": "RC Lens", "joueurs": j, "absents": []},
        "E0:9": {"lu": lu, "div": "E0", "nom": "Arsenal", "joueurs": j, "absents": []},
        "E0:8": {"lu": lu, "div": "E0", "nom": "Sans joueur", "joueurs": [], "absents": []}}}


def test_absents_seulement_si_fiables():
    comps = {"F1": {"classement": _calcule()}}
    noms = {"F1": {"Paris Saint-Germain": "Paris SG"}}
    d = EQ.document_equipes(_doc_eff(), {"ligues": {"F1": _off()}}, noms, comps, AUJ, "maj")
    assert sorted(d["equipes"]) == ["E0|Arsenal", "F1|Lens", "F1|Paris SG"] and d["maj"] == "maj"
    assert d["equipes"]["F1|Paris SG"]["absents"] == [["Défenseur Blessé", "blessure", "Out", "Hamstring", ""]]
    assert d["equipes"]["F1|Lens"]["absents"] == []                                       # championnat fiable : liste vide connue
    assert "absents" not in d["equipes"]["E0|Arsenal"]                                    # aucun absent signalé dans ce championnat : rien
    assert d["equipes"]["E0|Arsenal"]["effectif"] == [["Gardien Un", "G", "1", 31, "France"]]
    sans = EQ.document_equipes(_doc_eff(absents_f1=False), None, noms, comps, AUJ)
    assert all("absents" not in v for v in sans["equipes"].values())
    vieux = EQ.document_equipes(_doc_eff(lu="2026-12-09"), None, noms, comps, AUJ)        # relevé trop ancien : l'effectif reste, pas les absents
    assert all("absents" not in v for v in vieux["equipes"].values()) and "F1|Paris SG" in vieux["equipes"]
    assert EQ.document_equipes(None, None, None, None, AUJ) == {"maj": "", "equipes": {}}


def test_attacher_matchs():
    compo = EQ.lire_compositions(_resume_brut())
    doc = {"ids": {"F1:2026-12-14:Paris SG:Lens": ["fra.1", "740001", "2026-12-14T20:00Z"], "F1:2026-12-10:Nice:Lens": ["fra.1", "740000", "2026-12-10T20:00Z"]},
           "compos": {"F1:2026-12-14:Paris SG:Lens": {"lu": "2026-12-14T18:41Z", "dom": compo["dom"]},
                      "F1:2026-12-10:Nice:Lens": {"lu": "2026-12-10T18:41Z", **compo, "abs": {"dom": [["X", "blessure", "Out", "", ""]]}}}}
    equipes = EQ.document_equipes(_doc_eff(), None, {"F1": {"Paris Saint-Germain": "Paris SG", "RC Lens": "Lens"}}, {}, AUJ)
    a = {"id": "F1:2026-12-14:Paris SG:Lens", "div": "F1", "dom": "Paris SG", "ext": "Lens"}
    b = {"id": "F1:2026-12-15:Nice:Lyon", "div": "F1", "dom": "Nice", "ext": "Lyon"}
    cl = {"id": "CL:2026-12-16:Paris Saint-Germain:Bayern Munich", "div": "CL", "dom": "Paris Saint-Germain", "ext": "Bayern Munich"}
    f = {"id": "F1:2026-12-10:Nice:Lens", "div": "F1", "dom": "Nice", "ext": "Lens", "fini": True}
    n = EQ.attacher_matchs([a, b, cl], [f], doc, equipes, {"CL": {"clubs": {"Paris Saint-Germain": ["F1", "Paris SG"]}}})
    assert n == 2 and a["espn"] == ["fra.1", "740001"] and sorted(a["compo"]) == ["dom"]
    assert a["absents"] == {"dom": [["Défenseur Blessé", "blessure", "Out", "Hamstring", ""]], "lu": "2026-12-14"}
    assert b == {"id": "F1:2026-12-15:Nice:Lyon", "div": "F1", "dom": "Nice", "ext": "Lyon"}          # rien de connu : rien d'ajouté
    assert cl["absents"]["dom"][0][0] == "Défenseur Blessé" and "espn" not in cl                      # club de coupe relié à son championnat
    assert sorted(f["compo"]) == ["dom", "ext"] and "espn" not in f and "absents" not in f            # match terminé : la composition seule
    assert EQ.attacher_matchs([{"id": "x"}], [None, 3], None, None) == 0                              # entrées abîmées : jamais bloquant


def test_versions_chiffres_reserves_a_plus():
    comps = {"F1": {"nom": "Ligue 1", "classement": _calcule(), "officiel": {"maj": "2026-12-14", "groupes": []},
                    "chiffres": {"Lens": {"n": 3}}}, "X": "abîmé"}
    V = PV.versions([], [], {}, {}, {}, {}, [], "2026-12-14T18:41Z", extras={"competitions": comps})
    assert V["plus"]["competitions"]["F1"]["chiffres"] == {"Lens": {"n": 3}}
    for acces in ("compte", "libre"):
        bloc = V[acces]["competitions"]["F1"]
        assert "chiffres" not in bloc and bloc["classement"] == _calcule() and "officiel" in bloc   # classements : visibles par tous
        assert V[acces]["competitions"]["X"] == "abîmé"
    assert "chiffres" in comps["F1"]                                                     # le document d'origine n'est pas modifié
    assert PV.versions([], [], {}, {}, {}, {}, [], "x")["libre"]["acces"] == "libre"      # sans compétitions : comme avant
    assert PV.CLE_EQUIPES == "site/algo/foot/equipes.json"


# ------------------------------------------------------------------ 3. la collecte : budgets, cache, isolement
@pytest.fixture
def brut(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    for nom, fichier in (("F_NOMS", "noms_espn.json"), ("F_COUPES", "coupes.json.gz"), ("F_ETAT_ESPN", "championnats_espn.json")):
        monkeypatch.setattr(ES, nom, str(tmp_path / fichier))
    monkeypatch.setitem(ES.REQUETES, "n", 0)
    return tmp_path


def _source(appels, resume=None):
    def get(url):
        appels.append(url)
        if "/standings" in url:
            assert "/apis/v2/sports/soccer/" in url and "/apis/site/" not in url           # l'adresse des classements
            return _classement_brut() if "fra.1" in url or "eng.1" in url else None
        if "/roster" in url:
            return _effectif_brut()
        if "/summary" in url:
            return resume if resume is not None else _resume_brut(absents=True)
        if "/scoreboard" in url:
            return {"events": [{"id": "740001", "date": "2026-12-14T20:00Z", "competitions": [{"date": "2026-12-14T20:00Z",
                    "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}}, "competitors": [
                        {"homeAway": "home", "team": {"displayName": "Paris Saint-Germain", "id": "1"}},
                        {"homeAway": "away", "team": {"displayName": "RC Lens", "id": "3"}}]}]}]}
        return None
    return get


def test_collecte_budgets_et_cache(brut, capsys):
    appels = []
    get = _source(appels)
    EQ.classements(get, MAINTENANT)
    n_ligues = len(EQ.ligues())
    assert len(appels) == n_ligues <= EQ.BUDGET_CLASSEMENTS and len(set(appels)) == len(appels)      # une lecture par ligue
    off = EQ.charger_officiel()
    assert sorted(off["ligues"]) == ["E0", "F1"] and off["ligues"]["F1"]["slug"] == "fra.1" and off["ligues"]["F1"]["lu"] == "2026-12-14T18:41Z"
    # effectifs : seulement les championnats publiés, une équipe au plus une fois par jour, budget par passage
    del appels[:]
    EQ.effectifs(get, MAINTENANT)
    assert len(appels) == 6 and all("/teams/" in u and u.endswith("/roster") for u in appels)
    eff = EQ.charger_effectifs()
    assert sorted(eff["equipes"]) == ["E0:1", "E0:2", "E0:3", "F1:1", "F1:2", "F1:3"] and eff["equipes"]["F1:1"]["lu"] == "2026-12-14"
    assert len(eff["equipes"]["F1:1"]["joueurs"]) == 4 and len(eff["equipes"]["F1:1"]["absents"]) == 2
    del appels[:]
    EQ.effectifs(get, MAINTENANT + dt.timedelta(hours=4))                                             # le même jour : aucune lecture
    assert appels == []
    EQ.effectifs(get, MAINTENANT + dt.timedelta(days=1))                                              # le lendemain : relus
    assert len(appels) == 6
    del appels[:]
    import unittest.mock as um
    with um.patch.object(EQ, "BUDGET_EFFECTIFS", 2):
        EQ.effectifs(get, MAINTENANT + dt.timedelta(days=2))
    assert len(appels) == 2                                                                           # le plafond par passage
    # une réponse illisible ne détruit pas l'ancien relevé, et n'est pas retentée le même jour
    del appels[:]
    vide = lambda url: appels.append(url)                                                             # noqa: E731
    EQ.effectifs(vide, MAINTENANT + dt.timedelta(days=5))
    apres = EQ.charger_effectifs()["equipes"]["F1:1"]
    assert len(appels) == 6 and len(apres["joueurs"]) == 4 and apres["lu"] < "2026-12-19" and apres["essai"] == "2026-12-19"
    del appels[:]
    EQ.effectifs(vide, MAINTENANT + dt.timedelta(days=5, hours=3))
    assert appels == []
    sortie = capsys.readouterr().out
    assert "classements officiels : 2 compétitions lues" in sortie and "effectifs F1" in sortie
    for nom in ("Gardien Un", "Défenseur Blessé", "Paris Saint-Germain"):                             # des compteurs, jamais des données
        assert nom not in sortie
    assert sorted(os.listdir(brut)) == ["effectifs_espn.json.gz", "officiel_espn.json"]


def test_compositions_fenetre_et_budget(brut, capsys):
    (brut / "noms_espn.json").write_text(json.dumps({"F1": {"Paris Saint-Germain": "Paris SG", "RC Lens": "Lens"}}), encoding="utf-8")
    (brut / "calendrier.json").write_text(json.dumps({"matchs": [["F1", "2026-12-14", "20:00", "Paris SG", "Lens"],
                                                                 ["E0", "2026-12-20", "15:00", "Arsenal", "Chelsea"]]}), encoding="utf-8")
    import gzip
    with gzip.open(brut / "coupes.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"matchs": {"CL": {"900": ["2026-12-15T17:45Z", "Arsenal", "Bayern Munich", None, None, "pre"],
                                     "901": ["2026-12-30T20:00Z", "Inter", "Porto", None, None, "pre"]}}}, f)
    appels = []
    EQ.compositions(_source(appels), MAINTENANT)
    tableaux = [u for u in appels if "/scoreboard" in u]
    resumes = [u for u in appels if "/summary" in u]
    assert tableaux == [ES.JOUR.format(slug="fra.1", d="20261214")]                # seulement la ligue et le jour annoncés par le calendrier
    assert sorted(resumes) == sorted([ES.RESUME.format(slug="fra.1", id="740001"), ES.RESUME.format(slug="uefa.champions", id="900")])
    doc = EQ.charger_compositions()
    assert doc["ids"]["F1:2026-12-14:Paris SG:Lens"] == ["fra.1", "740001", "2026-12-14T20:00Z"]
    assert "CL:2026-12-15:Arsenal:Bayern Munich" in doc["ids"] and not any("Inter" in k for k in doc["ids"])     # hors des 24 h : rien
    c = doc["compos"]["F1:2026-12-14:Paris SG:Lens"]
    assert len(c["dom"]["onze"]) == 11 and len(c["ext"]["onze"]) == 11 and c["abs"]["ext"][0][0] == "Absent Ext"
    del appels[:]
    EQ.compositions(_source(appels), MAINTENANT + dt.timedelta(minutes=30))
    assert [u for u in appels if "/summary" in u] == []                            # compositions complètes : plus aucun résumé relu
    # avant la publication : rien n'est écrit pour le match, et le plafond de résumés tient
    import unittest.mock as um
    (brut / "compositions_espn.json").unlink()
    del appels[:]
    with um.patch.object(EQ, "BUDGET_COMPOSITIONS", 1):
        EQ.compositions(_source(appels, resume={"rosters": []}), MAINTENANT)
    assert len([u for u in appels if "/summary" in u]) == 1 and EQ.charger_compositions()["compos"] == {}
    assert "Joueur" not in capsys.readouterr().out
    assert EQ.dans_fenetre("2026-12-14T13:00Z", MAINTENANT) and not EQ.dans_fenetre("2026-12-14T12:00Z", MAINTENANT)
    assert EQ.dans_fenetre("2026-12-15T18:41Z", MAINTENANT) and not EQ.dans_fenetre("2026-12-15T19:00Z", MAINTENANT)
    assert not EQ.dans_fenetre("pas une date", MAINTENANT)


def test_sonde_formes_seulement(brut, capsys):
    appels = []
    EQ.sonde(_source(appels), MAINTENANT)
    sortie = capsys.readouterr().out
    assert 0 < len(appels) <= EQ.BUDGET_SONDE and "sonde classement" in sortie and "sonde effectif" in sortie and "sonde résumé" in sortie
    for donnee in ("Gardien Un", "Milieu Deux", "Défenseur Blessé", "Paris Saint-Germain", "RC Lens", "Joueur 1", "Absent Ext", "Hamstring"):
        assert donnee not in sortie, donnee                                        # des formes et des compteurs, jamais une donnée
    assert "displayName" in sortie and "gamesPlayed" in sortie and len(sortie) < 12000
    assert os.listdir(brut) == []                                                  # lecture seule
    # jamais bloquant : une source en panne ou farfelue ne lève rien
    for get in (lambda u: None, lambda u: "x", lambda u: {"children": 3, "athletes": 4, "rosters": 5, "events": 6}):
        for drapeau in ("--sonde", "--classements", "--effectifs", "--compositions"):
            assert EQ.main([drapeau], get) == 0

    def casse(url):
        raise RuntimeError("panne")
    assert EQ.main(["--classements", "--effectifs", "--compositions", "--sonde"], casse) == 0
    assert "::warning::" in capsys.readouterr().out


def test_faits_1009_dans_les_documents(brut, monkeypatch):
    appels = []
    EQ.classements(_source(appels), MAINTENANT)
    EQ.effectifs(_source(appels), MAINTENANT)
    resultats = [["2026-12-05", "Paris SG", "Nice", 2, 1], ["2026-12-06", "Lens", "Nice", 0, 0]]
    extras = {"competitions": {"F1": {"nom": "Ligue 1", "classement": _calcule(), "resultats": resultats}}}
    m = {"id": "F1:2026-12-14:Paris SG:Lens", "div": "F1", "dom": "Paris SG", "ext": "Lens"}
    d = PV.faits_1009(extras, [m], [], {"F1": {"Paris Saint-Germain": "Paris SG"}}, AUJ, "2026-12-14T18:41Z")
    f1 = extras["competitions"]["F1"]
    assert [x["e"] for x in f1["officiel"]["groupes"][0]["lignes"]] == ["Paris SG", "Nice", "Lens"]
    assert f1["chiffres"]["Nice"]["n"] == 2 and "F1|Paris SG" in d["equipes"] and len(m["absents"]["dom"]) == 2
    # sans aucun fichier : rien n'est ajouté, rien ne casse
    monkeypatch.setattr(CO, "BRUT", str(brut / "vide"))
    extras2 = {"competitions": {"F1": {"nom": "Ligue 1", "classement": _calcule()}}}
    m2 = dict(id="x", div="F1", dom="A", ext="B")
    assert PV.faits_1009(extras2, [m2], [], {}, AUJ, "x") == {"maj": "x", "equipes": {}}
    assert extras2 == {"competitions": {"F1": {"nom": "Ligue 1", "classement": _calcule()}}} and m2 == dict(id="x", div="F1", dom="A", ext="B")
    assert PV.faits_1009({}, [], [], {}, AUJ, "x")["equipes"] == {}


# ------------------------------------------------------------------ 4. la page
def _docs_page():
    compo = EQ.lire_compositions(_resume_brut(n_ext=10))
    a_venir = "2099-01-01T20:00Z"
    officiel = EQ.classement_officiel(_off(), AUJ, _calcule(), lambda n: {"Paris Saint-Germain": "Paris SG", "RC Lens": "Lens"}.get(n, n))
    resultats = [["2026-12-05", "Paris SG", "Nice", 2, 1], ["2026-12-06", "Lens", "Nice", 0, 0], ["2026-12-09", "Lens", "Paris SG", 1, 3]]
    comps = {"F1": {"nom": "Ligue 1", "saison": "2026-27", "classement": _calcule(), "officiel": officiel, "resultats": resultats,
                    "stats": {"n": 3, "buts": 2.33, "dom": 33.3, "nul": 33.3, "ext": 33.3, "plus25": 66.7, "btts": 66.7},
                    "chiffres": EQ.chiffres_equipes(resultats)},
             "NOR": {"nom": "Eliteserien", "saison": "2026", "ete": True, "classement": [{"e": "Bodo", "j": 30, "g": 20, "n": 5, "p": 5, "bp": 60, "bc": 30, "diff": 30, "pts": 65, "forme": "VVVVV"}],
                     "stats": {"n": 240}},
             "E0": {"nom": "Premier League", "classement": _calcule(), "stats": {"n": 3},
                    "officiel": {"maj": "2026-12-14", "groupes": [{"nom": "Groupe A", "lignes": [{"e": "A", "rang": 1, "j": 3, "pts": 9}]},
                                                                   {"nom": "Groupe B", "lignes": [{"e": "B", "rang": 1, "j": 3, "pts": 7}]}]}},
             "ABI": {"nom": "Abîmé", "classement": [{"e": "Z"}], "officiel": {"groupes": [None, {"lignes": "x"}, {"lignes": [None]}]}, "chiffres": "x"}}
    champs = {"F1": {"nom": "Ligue 1", "slug": "ligue-1", "publiables": ["1n2"]}, "E0": {"nom": "Premier League", "slug": "premier-league", "publiables": ["1n2"]},
              "CL": {"nom": "Ligue des champions", "coupe": True, "publiables": []}}
    m = {"id": "F1:2099-01-01:Paris SG:Lens", "div": "F1", "comp": "Ligue 1", "date": "2099-01-01", "heure": "20:00", "debut": a_venir,
         "dom": "Paris SG", "ext": "Lens", "p": {"1n2": {"1": 0.6, "N": 0.25, "2": 0.15}}, "espn": ["fra.1", "740001"], "compo": compo,
         "absents": {"dom": [["Défenseur Blessé", "blessure", "Out", "Hamstring", "2027-01-10"]], "ext": [["Attaquant Suspendu", "suspension", "Suspended", "", ""]], "lu": "2026-12-14"}}
    nu = {"id": "F1:2099-01-02:Nice:Lens", "div": "F1", "comp": "Ligue 1", "date": "2099-01-02", "heure": "20:00", "debut": "2099-01-02T20:00Z",
          "dom": "Nice", "ext": "Lens", "p": {"1n2": {"1": 0.4, "N": 0.3, "2": 0.3}}}
    abime = {"id": "F1:2099-01-03:Nice:Paris SG", "div": "F1", "comp": "Ligue 1", "date": "2099-01-03", "heure": "20:00", "debut": "2099-01-03T20:00Z",
             "dom": "Nice", "ext": "Paris SG", "espn": "x", "compo": {"dom": {"onze": [None] * 11, "banc": "x", "sys": 3}, "ext": None},
             "absents": {"dom": [None, [None], ["Seul"]], "ext": "x", "lu": None}}
    base = {"championnats": champs, "matchs": [m, nu, abime], "competitions": comps}
    libre = json.loads(json.dumps(base))
    for v in libre["competitions"].values():
        v.pop("chiffres", None)
    equipes = {"F1|Paris SG": {"lu": "2026-12-14", "effectif": EQ.lire_effectif(_effectif_brut())["joueurs"] + [["Sans poste", "", "", None, ""], None, []],
                               "absents": EQ.lire_effectif(_effectif_brut())["absents"]},
               "F1|Lens": {"effectif": "x", "absents": None}, "F1|Nice": None}
    return {"plus": {**base, "acces": "plus"}, "libre": {**libre, "acces": "libre"}, "vide": {"acces": "libre", "championnats": {}, "matchs": []}}, equipes


HARNAIS = r"""
import fs from 'node:fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const { docs, equipes } = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const el = () => ({ innerHTML: '', remove() {}, setAttribute() {}, dataset: {}, parentNode: { dataset: {} }, textContent: '' });
const mem = {}, ecoute = {}, hist = [], demandes = [];
const env = { document: { documentElement: { lang: process.argv[4] || 'fr', getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [],
    addEventListener(t, f) { (ecoute['doc:' + t] = ecoute['doc:' + t] || []).push(f); } },
  fetch: u => { demandes.push(String(u)); return new Promise(() => {}); }, localStorage: { getItem: k => mem[k] || null, setItem: (k, v) => { mem[k] = v; } }, navigator: {}, window: {},
  location: { hash: '', search: process.argv[5] || '', pathname: '/foot' }, setInterval() {}, scrollTo() {}, atob: s => s, Notification: {},
  history: { pushState(e, t, u) { hist.push(['push', JSON.parse(JSON.stringify(e)), u]); }, replaceState(e, t, u) { hist.push(['replace', JSON.parse(JSON.stringify(e)), u]); } },
  addEventListener(t, f) { (ecoute[t] = ecoute[t] || []).push(f); } };
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; }, eq(x) { EQ = x; EQ_CHARGE = true; }, E, vueMatchs, vueMatch, vueComp, vueEquipe, selecteur, rend, urlNav, lireUrlNav };`);
const P = f(...Object.values(env));
const clic = (attr, val) => { const t = { dataset: { [attr]: val }, classList: { contains: () => false }, matches: () => false, disabled: false, id: '' };
  for (const g of ecoute['doc:click'] || []) g({ target: { closest: s => s.includes('[data-' + attr.replace(/[A-Z]/g, c => '-' + c.toLowerCase()) + ']') ? t : null }, preventDefault() {} }); };
const out = {};
P.set(docs.plus); P.E.equipe = { div: 'F1', nom: 'Lens' }; P.E.vue = 'equipe'; P.vueEquipe();   // la 1re page d'équipe demande le document public
const base = () => Object.assign(P.E, { vue: 'matchs', filtre: 'avenir', comp: '', match: null, onglet: 'classement', sem: null, equipe: null, rech: '', sj: '' });
for (const [nom, d] of Object.entries(docs)) {
  P.set(d); P.eq(equipes);
  const r = {};
  base(); r.matchs = P.vueMatchs(); r.sel_matchs = P.selecteur(true, false);
  P.E.comp = 'F1'; r.sel_comp = P.selecteur(false, true); r.sel_matchs_f1 = P.selecteur(true, false);
  r.match = (d.matchs || []).map(m => { P.E.match = m.id; P.E.vue = 'match'; return P.vueMatch(); });
  r.comp = {};
  for (const k of Object.keys(d.competitions || {})) { P.E.comp = k; P.E.onglet = 'classement'; P.E.vue = 'comp'; r.comp[k] = P.vueComp(); }
  r.equipe = {};
  for (const n of ['Paris SG', 'Lens', 'Nice']) { P.E.equipe = { div: 'F1', nom: n }; P.E.vue = 'equipe'; r.equipe[n] = P.vueEquipe(); }
  P.eq(undefined); P.E.equipe = { div: 'F1', nom: 'Paris SG' }; P.E.vue = 'equipe'; r.equipe_sans_document = P.vueEquipe();
  out[nom] = r;
}
// --- l'historique du navigateur
P.set(docs.plus); P.eq(equipes); base();
const H = {};
P.rend(); H.arrivee = hist.slice();
P.rend(); H.sans_changement = hist.length;
clic('pc', 'F1'); H.apres_pastille = hist.slice(); H.comp = P.E.comp; H.memoire = mem.ft_comp;
clic('match', 'F1:2099-01-01:Paris SG:Lens'); H.apres_match = hist.slice();
P.E.mol = 4; P.E.rech = 'len'; P.E.dq = { t: 'total', n: 3 }; P.rend(); H.apres_molette = hist.length;
clic('eq', 'F1|Lens'); H.apres_equipe = hist.slice();
const avant = hist.length;
for (const g of ecoute.popstate || []) g({ state: hist[hist.length - 2][1] });
H.retour = { vue: P.E.vue, match: P.E.match, pousse: hist.length - avant };
for (const g of ecoute.popstate || []) g({ state: H.arrivee[0][1] });
H.retour2 = { vue: P.E.vue, comp: P.E.comp, match: P.E.match, pousse: hist.length - avant };
for (const g of ecoute.popstate || []) { g({ state: null }); g({ state: { autre: 1 } }); g({}); }
H.retour_inconnu = { vue: P.E.vue, pousse: hist.length - avant };
clic('v', 'comp'); H.apres_retour_puis_clic = hist.slice(avant);
H.ecoutes = Object.keys(ecoute);
base(); P.lireUrlNav(docs.plus); H.url_lue = { vue: P.E.vue, match: P.E.match, equipe: P.E.equipe, onglet: P.E.onglet, filtre: P.E.filtre };
H.demandes = demandes;
out.historique = H;
console.log(JSON.stringify(out));
"""


def _rendre(tmp_path, langue, recherche=""):
    docs, equipes = _docs_page()
    (tmp_path / "harnais.mjs").write_text(HARNAIS, encoding="utf-8")
    (tmp_path / "docs.json").write_text(json.dumps({"docs": docs, "equipes": equipes}, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "harnais.mjs"), os.path.join(R, "algo", "foot.html"), str(tmp_path / "docs.json"), langue, recherche],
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
def test_page_rendue_1009(tmp_path):
    for langue in ("fr", "en"):
        fr = langue == "fr"
        out = _rendre(tmp_path, langue)
        for nom in ("plus", "libre", "vide"):
            for t in _textes(out[nom]):
                for mauvais in ("undefined", "NaN", "null", "[object", "Invalid Date"):
                    assert mauvais not in t, (langue, nom, mauvais, t[max(0, t.find(mauvais) - 200):t.find(mauvais) + 80])
        p, lib = out["plus"], out["libre"]
        # --- les pastilles : une par compétition, plus de menu déroulant, la choisie en surbrillance
        s = p["sel_matchs"]
        assert s.startswith('<div class="comps" role="group"') and "<select" not in s and s.count("<button") == 3     # Tous, Ligue 1, Premier League
        assert ("Choisir une compétition" if fr else "Choose a competition") in s and (">Tous<" if fr else ">All<") in s
        assert 'class="comp-p actif" data-pc="" aria-pressed="true"' in s and s.count('aria-pressed="true"') == 1 and s.count('aria-pressed="false"') == 2
        assert 'class="comp-p actif" data-pc="F1" aria-pressed="true"' in p["sel_matchs_f1"] and 'data-pc="" aria-pressed="false"' in p["sel_matchs_f1"]
        c = p["sel_comp"]                                                                # vue Classements : coupes et autres championnats compris
        codes = re.findall(r'data-pc="([^"]*)"', c)
        assert sorted(codes) == ["ABI", "CL", "E0", "F1", "NOR"] and len(set(codes)) == 5 and ("en rodage" if fr else "learning") in c
        attendu = ["CL", "F1", "E0", "NOR", "ABI"]                                       # 1re moitié sur la ligne du haut, 2de en bas (colonne par colonne)
        assert codes == [attendu[0], attendu[3], attendu[1], attendu[4], attendu[2]]
        assert p["matchs"].index('class="coupes-e"') < p["matchs"].index('class="comps"') < p["matchs"].index('class="seg"')
        assert 'class="comps"' in out["vide"]["sel_matchs"] and out["vide"]["sel_matchs"].count("<button") == 1
        # --- le classement : officiel quand il existe, sinon le calculé, et la page dit lequel
        f1 = p["comp"]["F1"]
        assert ("Classement officiel" if fr else "Official table") in f1 and ("calculé par nos soins" if fr else "computed by us") not in f1
        assert f1.index("Paris SG") < f1.index("Nice") < f1.index(">Lens<") and '<b>21</b><sup class="ded"' in f1 and "−3</sup>" in f1   # 1012 : les points retirés, en petit après les points
        assert ("points retirés par la ligue" if fr else "points deducted by the league") in f1 and 'data-eq="F1|Lens"' in f1
        assert ("14 déc." if fr else "14 Dec") in f1 and 'class="pf v"' in f1                                    # la date du relevé ; la forme vient du calculé
        nor = p["comp"]["NOR"]
        assert ("Classement calculé par nos soins." if fr else "Table computed by us.") in nor and ("Départage" if fr else "Tie-break") in nor
        assert ("Classement officiel" if fr else "Official table") not in nor
        e0 = p["comp"]["E0"]
        assert "Groupe A" in e0 and "Groupe B" in e0 and e0.count('<table class="cl-t">') == 2
        abi = p["comp"]["ABI"]                                                                                   # officiel abîmé : le calculé reprend
        assert ("calculé par nos soins" if fr else "computed by us") in abi
        assert lib["comp"]["F1"] == f1                                                                           # classements : les mêmes pour tous
        # --- le détail d'un match : compositions, absents ; rien quand la source ne donne rien
        m = p["match"][0]
        assert ("Compositions" if fr else "Line-ups") in m and '<span class="sys">4-3-3</span>' in m and m.count("<ol>") == 1
        assert m.count("<li><i>") == 11 and "Joueur 11" in m and ("Remplaçants" if fr else "Substitutes") in m and "Joueur 20, Joueur 21" in m
        assert ("Composition pas encore publiée." if fr else "Line-up not published yet.") in m                  # l'autre côté : dix titulaires → rien
        assert ("Blessés et suspendus" if fr else "Injured and suspended") in m and "Défenseur Blessé" in m and "🟥" in m and "🩹" in m
        assert ("blessé · absent · Hamstring · retour prévu le 10 janv." if fr else "injured · out · Hamstring · expected back 10 Jan") in m
        assert ("La liste peut être incomplète." if fr else "The list may be incomplete.") in m
        assert lib["match"][0].count("Joueur 11") == 1 and "Défenseur Blessé" in lib["match"][0]                 # des faits : visibles sans compte
        nu = p["match"][1]
        for absent in ("Compositions", "Line-ups", "Blessés", "Injured", "🧩", "🩹"):
            assert absent not in nu, absent
        assert 'data-eq="F1|Nice"' in nu and 'data-eq="F1|Lens"' in nu                                            # chaque match mène à ses deux équipes
        ab = p["match"][2]
        assert "🧩" not in ab and "Seul" in ab                                                                   # composition abîmée : rien ; absents : ce qui est lisible
        # --- la page d'une équipe : absents, chiffres détaillés (Plus), effectif
        eq = p["equipe"]["Paris SG"]
        for bout in (("Effectif", "Gardiens · 1", "Défenseurs · 1", "Milieux · 1", "Attaquants · 1", "Autres · 1", "31 ans · France", "Blessés et suspendus",
                      "Chiffres détaillés de l'équipe", "buts marqués par match", "matchs sans encaisser", "points par match · domicile", "Derniers résultats")
                     if fr else ("Squad", "Goalkeepers · 1", "Defenders · 1", "Midfielders · 1", "Forwards · 1", "Others · 1", "31 y/o · France", "Injured and suspended",
                                 "Detailed team numbers", "goals scored per match", "clean sheets", "points per match · home", "Latest results")):
            assert bout in eq, bout
        assert "Gardien Un" in eq and "Attaquant Suspendu" in eq and "2,50" in eq if fr else "2.50" in eq
        eql = lib["equipe"]["Paris SG"]
        assert "Gardien Un" in eql and ("Blessés et suspendus" if fr else "Injured and suspended") in eql        # effectif et absents : pour tous
        assert "🔒" in eql and ("buts marqués par match" if fr else "goals scored per match") not in eql          # chiffres détaillés : Plus
        assert "🔒" not in eq
        lens = p["equipe"]["Lens"]                                                                               # effectif abîmé : rien, le reste de la page tient
        assert ("Effectif" if fr else "Squad") not in lens and ("Derniers résultats" if fr else "Latest results") in lens
        sans = p["equipe_sans_document"]
        assert ("Effectif" if fr else "Squad") not in sans and ("Derniers résultats" if fr else "Latest results") in sans
        # --- le bouton retour : une entrée par changement, rien pour la molette ni la recherche, retour sans repousser
        H = out["historique"]
        assert [x[0] for x in H["arrivee"]] == ["replace"] and H["arrivee"][0][1]["foot"]["vue"] == "matchs" and H["sans_changement"] == 1
        assert H["arrivee"][0][2] == ("/foot?f=avenir" if fr else "/foot?f=avenir")
        assert [x[0] for x in H["apres_pastille"]] == ["replace", "push"] and H["comp"] == "F1" and H["memoire"] == "F1"
        assert H["apres_pastille"][1][2] == "/foot?c=F1&f=avenir" and H["apres_pastille"][1][1]["foot"]["comp"] == "F1"
        assert len(H["apres_match"]) == 3 and H["apres_match"][2][2] == "/foot?m=F1%3A2099-01-01%3AParis+SG%3ALens"
        assert H["apres_molette"] == 3                                                   # molette des buts, recherche, demande : aucune entrée
        assert len(H["apres_equipe"]) == 4 and H["apres_equipe"][3][2] == "/foot?eq=F1%7CLens" and H["apres_equipe"][3][1]["foot"]["equipe"] == {"div": "F1", "nom": "Lens"}
        assert H["retour"] == {"vue": "match", "match": "F1:2099-01-01:Paris SG:Lens", "pousse": 0}
        assert H["retour2"] == {"vue": "matchs", "comp": "", "match": None, "pousse": 0}
        assert H["retour_inconnu"] == {"vue": "matchs", "pousse": 0}                    # un état qui n'est pas le nôtre : ignoré
        assert [x[0] for x in H["apres_retour_puis_clic"]] == ["push"] and H["apres_retour_puis_clic"][0][2] == "/foot?v=comp&c=F1"   # la vue Classements choisit le 1er championnat
        assert "popstate" in H["ecoutes"]
        assert "/foot/equipes.json" in H["demandes"] and not any("compo.json" in u for u in H["demandes"])     # match dans longtemps : pas de lecture en direct


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_lien_partage_et_langue(tmp_path):
    H = _rendre(tmp_path, "en", "?lang=en&m=" + "F1%3A2099-01-01%3AParis+SG%3ALens")["historique"]
    assert H["url_lue"]["vue"] == "match" and H["url_lue"]["match"] == "F1:2099-01-01:Paris SG:Lens"
    assert all("lang=en" in x[2] for x in H["apres_equipe"])                             # « lang » est gardé dans chaque adresse
    H = _rendre(tmp_path, "fr", "?eq=F1%7CLens&o=joueurs&f=fini&m=inconnu")["historique"]
    assert H["url_lue"] == {"vue": "equipe", "match": None, "equipe": {"div": "F1", "nom": "Lens"}, "onglet": "joueurs", "filtre": "fini"}
    H = _rendre(tmp_path, "fr", "?v=bilan&o=<script>&f=x&s=abc")["historique"]
    assert H["url_lue"] == {"vue": "bilan", "match": None, "equipe": None, "onglet": "classement", "filtre": "avenir"}


def test_page_source_1009():
    bloc = PAGE[PAGE.index("/* ------------------------------------------------------------------ 1009 :"):PAGE.index("/* 1009-fin */")]
    # le menu déroulant des compétitions a disparu ; la molette des buts (973) et le choix de la saison (988) restent
    assert "data-sel " not in PAGE and "<optgroup" not in PAGE and 'class="sel" data-sel' not in PAGE
    assert '<input type="range" min="0" max="5" step="1" value="${x}" data-mol' in PAGE and "closest('[data-mol]')" in PAGE
    assert 'class="sel" data-sj' in PAGE and "closest('[data-sj]')" in PAGE and "closest('[data-pc]')" in PAGE
    css = re.search(r"\.comps\{[^}]*\}", PAGE).group(0)
    for regle in ("grid-auto-flow:column", "grid-template-rows:repeat(2,auto)", "overflow-x:auto", "scroll-snap-type:x"):
        assert regle in css, regle
    assert "scroll-snap-align:start" in re.search(r"\.comp-p\{[^}]*\}", PAGE).group(0) and "min-height:44px" in PAGE
    assert ".comp-p.actif{border:2px solid var(--ball)" in PAGE and ".coupe-c.actif{" in PAGE
    assert "scrollIntoView({ inline: 'nearest', block: 'nearest' })" in bloc and 'aria-pressed="${E.comp === k}"' in bloc
    assert ".compo{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)" in PAGE              # deux colonnes qui ne débordent pas
    # l'historique : pushState et popstate présents, jamais de pushState dans le gestionnaire popstate
    assert "history.pushState({ foot: e }, '', urlNav())" in bloc and "history.replaceState({ foot: e }, '', urlNav())" in bloc
    assert "addEventListener('popstate'" in bloc and PAGE.count("pushState(") == 1 and PAGE.count("replaceState(") == 1
    retour = bloc[bloc.index("addEventListener('popstate'"):]
    retour = retour[:retour.index("});") + 3]
    restaure = bloc[bloc.index("function restaurerNav("):bloc.index("if (typeof addEventListener")]
    for corps in (retour, restaure):
        assert "pushState" not in corps and "replaceState" not in corps
    assert "restaurerNav(e)" in retour and "NAV_RETOUR = true" in restaure and "if (NAV_RETOUR) return;" in bloc
    assert bloc.index("if (NAV_RETOUR) return;") < bloc.index("history.pushState(")
    assert "const NAV = ['vue', 'filtre', 'comp', 'match', 'onglet', 'sem', 'equipe', 'sj', 'lieu', 'graph', 'surl', 'mo'];" in bloc   # 1012 : + type de classement, graphique, surlignage, onglet du match ;     # ni « rech », ni « mol », ni « dq »
    assert "apresRendu(defile);" in PAGE and "lireUrlNav(d);" in PAGE and "if (l) q.set('lang', l);" in bloc
    # les deux langues, et les mots interdits du site
    assert bloc.count("tx(") >= 40
    bas = re.sub(r"\bvalue=|\.value\b", "", bloc.lower())
    for mot in ("marché", "pinnacle", "value", "cote", "à parier", "bet on", "bookmaker", "conseil"):
        assert mot not in bas, mot
    assert "il n'entre pas dans le % de l'algo" in bloc and "ils n'entrent pas dans le % de l'algo" in bloc
    assert "h += faitsMatch(m);" in PAGE and "h += faitsEquipe(k, n);" in PAGE and "function tableClassement(k, surl)" in PAGE
    assert "tx('Classement officiel', 'Official table')" in PAGE and "tx('Classement calculé par nos soins.', 'Table computed by us.')" in PAGE
    for script in re.findall(r"<script>(.*?)</script>", PAGE, flags=re.S):                               # aucune balise oubliée dans le script
        assert "</script" not in script


# ------------------------------------------------------------------ 5. workflow, worker, journal, contraintes
def test_workflow_1009():
    w = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    for ligne in w.splitlines():
        if re.match(r"\s*(- )?name:", ligne):
            assert ": " not in ligne.split("name:", 1)[1].strip(), ligne
    a = w.index("- name: Classements officiels, effectifs et compositions (1009)")
    b = w.index("- name: Sonde des classements, effectifs et compositions (1009, formes seulement)")
    assert w.index("- name: Qualifications des Coupes d'Europe (993)") < a < b < w.index("- name: Absents des matchs proches (1012)") < w.index("- name: Publier les résultats") < w.index("- name: Prévisions (coffre R2)")
    etape, sonde = w[a:b], w[b:w.index("- name: Absents des matchs proches (1012)")]   # 1012 : deux étapes suivent la sonde 1009 (elles ont leurs tests)
    for e in (etape, sonde):
        assert "continue-on-error: true" in e and "timeout-minutes:" in e and "secrets." not in e and "|| true" in e
    for drapeau in ("--classements", "--effectifs", "--compositions"):
        assert f"python foot/equipes_foot.py {drapeau}" in etape
    assert "python foot/equipes_foot.py --sonde" in sonde and "/foot/" in w                # foot/ est bien dans le sparse-checkout


def test_worker_et_modules_1009():
    wk = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    assert "export const FOOT_EQUIPES = '/foot/equipes.json', FOOT_COMPO = '/foot/compo.json';" in wk
    assert "if (url.pathname === FOOT_COMPO) return footCompo(env, url);" in wk and "'site/algo/foot/equipes.json'" in wk
    assert os.path.exists(os.path.join(R, "workers", "algo", "test_foot_1009.mjs"))
    src = open(os.path.join(R, "foot", "equipes_foot.py"), encoding="utf-8").read()
    assert '"https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"' in src and "/teams/{id}/roster" in src
    assert EQ.BUDGET_CLASSEMENTS <= 60 and EQ.BUDGET_EFFECTIFS <= 60 and EQ.BUDGET_COMPOSITIONS <= 60 and EQ.BUDGET_SONDE <= 40
    assert EQ.BUDGET_CLASSEMENTS + EQ.BUDGET_EFFECTIFS + EQ.BUDGET_TABLEAUX + EQ.BUDGET_COMPOSITIONS + EQ.BUDGET_SONDE < ES.BUDGET_REQUETES
    for texte in (src, PAGE[PAGE.index("1009 : pastilles"):PAGE.index("/* 1009-fin */")]):
        for mot in ("pinnacle", "oddspapi", "rapidapi", "api_key", "apikey", "token"):
            assert mot not in texte.lower(), mot
    for module in ("numpy", "yaml", "PIL", "sklearn", "scipy", "requests"):
        assert f"import {module}" not in src
    pv = open(os.path.join(R, "foot", "previsions_foot.py"), encoding="utf-8").read()
    assert "doc_equipes = faits_1009(extras, matchs, fini, ES.charger_noms(), auj, maintenant)" in pv and "sans = _sans_chiffres(base)" in pv


def test_journal_et_tableau_1009():
    j = json.load(open(os.path.join(R, "simulateur", "journal_changements.json"), encoding="utf-8"))
    L = j.get("entrees") or j.get("changements") or []
    e = [x for x in L if str(x.get("paquet")) == "1009"]
    assert len(e) == 1 and e[0]["date"] == "2026-12-14" and e[0]["statut"] == "site" and len(e[0]["quoi"]) > 40
    bas = e[0]["quoi"].lower()
    for mot in ("cote", "marché", "marche", "pinnacle", "value", "clôture", "closing", "oddspapi"):
        assert mot not in bas, mot
    assert open(os.path.join(R, "algo", "tableau_journal.json"), encoding="utf-8").read().strip() == "{}"
