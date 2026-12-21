"""Paquet 1012 (Lucas, 15/12/2026) — foot : le classement « riche » (onglets Tout / À domicile / À l'extérieur, zones du
classement officiel, colonnes en plus, lignes surlignées, graphique de l'évolution du rang, classement dans un onglet
du match), la barre des rubriques sous les pastilles de compétition, et les ABSENTS d'un match lus chez un second
fournisseur de données (foot/absents_foot.py) avec un budget journalier strict. Des FAITS : rien n'entre dans un % de
l'algo.

Tout est isolé des vraies données : les formes du fournisseur sont fabriquées ici, foot/brut est remplacé par un
dossier temporaire, aucune lecture réseau, aucun fichier du dépôt écrit."""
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
sys.path.insert(0, os.path.join(R, "scripts"))

import absents_foot as AB  # noqa: E402
import allsports as AS  # noqa: E402
import classements_foot as CL  # noqa: E402
import collecte_foot as CO  # noqa: E402
import equipes_foot as EQ  # noqa: E402

UTC = dt.timezone.utc
PAGE = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
BLOC = PAGE[PAGE.index("/* ------------------------------------------------------------------ 1012 :"):PAGE.index("/* 1012-fin */")]
TABLE = PAGE[PAGE.index("/* 1012 (Lucas, 15/12/2026 : « je voudrais que les classements"):PAGE.index("const lundiDe = j =>")]
INTERDITS = ("marché", "marche", "pinnacle", "value", "bookmaker", "clôture", "closing", "oddspapi")


@pytest.fixture()
def brut(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    import absents_foot as _AB
    monkeypatch.setattr(_AB, "TOURNOIS", {})        # 1013 : ces tests gardent la liste à plat (le calendrier par tournoi a son test)
    return tmp_path


# ------------------------------------------------------------------ 1. classements par lieu, évolution du rang
MS = [("2026-08-10", "A", "B", 2, 0), ("2026-08-10", "C", "D", 1, 1), ("2026-08-17", "B", "C", 3, 1), ("2026-08-17", "D", "A", 0, 1),
      ("2026-08-24", "A", "C", 0, 2), ("2026-08-24", "B", "D", 2, 2)]


def test_classements_par_lieu():
    lx = CL.lieux(MS)
    assert [r[0] for r in lx["dom"]] == ["B", "A", "C", "D"] and [r[0] for r in lx["ext"]] == ["A", "C", "D", "B"]
    assert lx["dom"][0] == ["B", 2, 1, 1, 0, 5, 3, 4, "VN"]                  # [équipe, j, g, n, p, bp, bc, pts, forme]
    assert lx["dom"][1] == ["A", 2, 1, 0, 1, 2, 2, 3, "VD"] and lx["ext"][0] == ["A", 1, 1, 0, 0, 1, 0, 3, "V"]
    # domicile + extérieur redonnent le classement général, pour chaque équipe
    gen = {v["e"]: v for v in CL.classement(MS)}
    for e, v in gen.items():
        d = next(r for r in lx["dom"] if r[0] == e)
        x = next(r for r in lx["ext"] if r[0] == e)
        assert d[1] + x[1] == v["j"] and d[7] + x[7] == v["pts"] and d[5] + x[5] == v["bp"] and d[6] + x[6] == v["bc"]
    assert CL.lieux([]) == {"dom": [], "ext": []}
    assert CL.lieux([("2026-08-10", "A", "B", None, None)]) == {"dom": [], "ext": []}                    # pas encore joué
    seul = CL.lieux([("2026-08-10", "A", "B", 1, 0)])
    assert [r[0] for r in seul["dom"]] == ["A"] and [r[0] for r in seul["ext"]] == ["B"]                  # jamais d'équipe fantôme
    longues = [("2026-08-10", "x", "A", "B", 2, 0), ("2026-08-17", "x", "B", "A", 1, 1)]                  # lignes de collecte_foot
    assert CL.lieux(longues)["dom"][0][:2] == ["A", 1]


def test_evolution_du_rang():
    ev = CL.evolution(MS)
    assert ev["n"] == 3 and sorted(ev["rangs"]) == ["A", "B", "C", "D"]
    # J1 : A 3 pts, C et D 1 pt (ordre alphabétique), B 0 · J2 : A 6, B 3, D 1 (−1), C 1 (−2) · J3 : A 6, B 4 (5 buts), C 4 (4 buts), D 2
    assert ev["rangs"] == {"A": [1, 1, 1], "B": [4, 2, 2], "C": [2, 4, 3], "D": [3, 3, 4]}
    # la dernière journée redonne le classement calculé
    final = [v["e"] for v in CL.classement(MS)]
    assert sorted(ev["rangs"], key=lambda e: ev["rangs"][e][-1]) == final
    for k in range(3):                                                         # chaque journée : une permutation de 1..4
        assert sorted(ev["rangs"][e][k] for e in ev["rangs"]) == [1, 2, 3, 4]
    # un match reporté : la « journée k » compte les k premiers matchs de CHAQUE équipe, la courbe s'arrête au dernier joué
    retard = MS[:4] + [("2026-08-24", "A", "C", 0, 2)]                         # B et D n'ont joué que 2 matchs
    ev2 = CL.evolution(retard)
    assert ev2["n"] == 3 and len(ev2["rangs"]["A"]) == 3 and len(ev2["rangs"]["B"]) == 2 and len(ev2["rangs"]["D"]) == 2
    assert ev2["rangs"]["A"][:2] == ev["rangs"]["A"][:2]                        # les journées déjà complètes ne bougent pas
    assert CL.evolution([]) is None and CL.evolution(MS[:2]) is None            # une seule journée : pas de courbe
    assert CL.evolution([("2026-08-10", "A", "B", None, None)] * 3) is None
    trop = [(f"2026-{1 + k // 28:02d}-{1 + k % 28:02d}", "A", "B", 1, 0) for k in range(CL.EVOLUTION_MAX + 1)]
    assert CL.evolution(trop) is None


def test_competition_porte_lieux_et_evolution():
    auj = dt.date(2026, 12, 15)
    b = CL.competition("F1", "Ligue 1", MS, auj)
    assert b["lieux"] == CL.lieux(MS) and b["evolution"] == CL.evolution(MS)
    assert json.loads(json.dumps(b["evolution"])) == b["evolution"]            # sérialisable tel quel
    sans = CL.competition("F1", "Ligue 1", [], auj)
    assert "lieux" not in sans and "evolution" not in sans and "classement" not in sans
    # une coupe : seulement les matchs de la phase de ligue (les mêmes que le classement)
    coupe = [("2026-09-16", "A", "B", 1, 0), ("2026-10-01", "B", "C", 2, 2), ("2026-10-20", "C", "A", 0, 1), ("2027-02-17", "A", "C", 5, 0)]
    c = CL.competition("CL", "Ligue des champions", coupe, dt.date(2027, 3, 1), coupe=True)
    assert c["lieux"] == CL.lieux(coupe[:3]) and c["evolution"] == CL.evolution(coupe[:3])
    assert sum(r[1] for r in c["lieux"]["dom"]) == 3


# ------------------------------------------------------------------ 2. zones du classement officiel
def _entree(nom, rang, note=None):
    e = {"team": {"id": str(rang), "displayName": nom},
         "stats": [{"name": k, "value": v} for k, v in (("gamesPlayed", 15), ("points", 40 - rang), ("rank", rang), ("rankChange", 2))]}
    if note is not None:
        e["note"] = note
    return e


def test_zones_du_classement_officiel():
    brut_ = {"children": [{"name": "Ligue 1", "standings": {"entries": [
        _entree("Un", 1, {"description": "Champions League", "color": "#81D6AC", "rank": 1}),
        _entree("Deux", 2, {"description": "Europa League", "color": "81d6ac"}),
        _entree("Trois", 3, {"description": "Relegation", "color": "rouge"}), _entree("Quatre", 4, {"color": "#000000"}),
        _entree("Cinq", 5, "texte"), _entree("Six", 6)]}}]}
    L = EQ.lire_classement(brut_)["groupes"][0]["lignes"]
    assert L[0]["note"] == "Champions League" and L[0]["nc"] == "#81d6ac" and L[1]["nc"] == "#81d6ac"
    assert L[2]["note"] == "Relegation" and "nc" not in L[2]                    # couleur illisible : écartée
    for sans in L[3:]:
        assert "note" not in sans and "nc" not in sans                          # sans intitulé : pas de zone, jamais inventée
    assert all("var" not in x for x in L)                                      # le sens de « rankChange » n'est pas confirmé : non publié
    off = {"lu": "2026-12-15T06:41Z", "slug": "fra.1", "groupes": [{"nom": "Ligue 1", "lignes": L}]}
    o = EQ.classement_officiel(off, dt.date(2026, 12, 15), [])
    assert o["groupes"][0]["lignes"][0]["note"] == "Champions League" and o["groupes"][0]["lignes"][0]["nc"] == "#81d6ac"
    assert "note" not in o["groupes"][0]["lignes"][5]


# ------------------------------------------------------------------ 3. le second fournisseur : formes fabriquées
T0 = dt.datetime(2026, 12, 16, 20, 0, tzinfo=UTC)
MAINTENANT = dt.datetime(2026, 12, 16, 12, 41, tzinfo=UTC)
SECRET = "CLE-SECRETE-1012"


def _ev(ident, dom, ext, t=T0, etat="notstarted", tournoi="Ligue 1", **extra):
    return {"id": ident, "startTimestamp": int(t.timestamp()), "status": {"type": etat}, "tournament": {"name": tournoi, "uniqueTournament": {"id": 34, "name": tournoi}},
            "season": {"id": 77}, "homeTeam": {"id": 1, "name": dom, "shortName": dom.split()[0]}, "awayTeam": {"id": 2, "name": ext, "shortName": ext.split()[-1]},
            "homeScore": {"current": 1}, **extra}


def _liste():
    return {"events": [
        _ev(101, "Paris Saint-Germain", "RC Lens"), _ev(102, "Olympique de Marseille", "OGC Nice", T0 + dt.timedelta(hours=1)),
        _ev(103, "Paris Saint-Germain", "RC Lens", tournoi="Division 1 Women"),                     # féminines : écartées par le tournoi
        _ev(104, "Arsenal U21", "Chelsea U21"), {**_ev(105, "Lyon", "Monaco"), "homeTeam": {"name": "Lyon", "gender": "F"}},
        _ev(106, "Lille", "Rennes", T0 + dt.timedelta(hours=9)),                                    # trop loin de notre heure
        {"id": None}, None, "x", {"id": 107, "startTimestamp": "x"}, {"id": 108, "startTimestamp": 1, "homeTeam": {}, "awayTeam": {}}]}


def _nos():
    return [{"id": "F1:2026-12-16:Paris SG:Lens", "div": "F1", "debut": T0, "dom": "Paris SG", "ext": "Lens"},
            {"id": "F1:2026-12-16:Marseille:Nice", "div": "F1", "debut": T0 + dt.timedelta(hours=1), "dom": "Marseille", "ext": "Nice"},
            {"id": "F1:2026-12-16:Lille:Rennes", "div": "F1", "debut": T0, "dom": "Lille", "ext": "Rennes"},
            {"id": "F1:2026-12-16:Brest:Nantes", "div": "F1", "debut": T0, "dom": "Brest", "ext": "Nantes"}]


NOMS = {"F1": {"Paris Saint-Germain": "Paris SG", "RC Lens": "Lens", "Marseille": "Marseille"}}


def _compos(dom=None, ext=None, **k):
    return {"confirmed": False, "home": {"players": [{"player": {"name": f"Titulaire {i}"}} for i in range(11)], "formation": "4-3-3", **({} if dom is None else {"missingPlayers": dom})},
            "away": {"players": [], **({} if ext is None else {"missingPlayers": ext})}, **k}


def _abs(nom, type_="missing", reason=1, **k):
    return {"player": {"name": nom, "id": 5}, "type": type_, "reason": reason, **k}


def test_lire_evenements_et_relier():
    ev = AB.lire_evenements(_liste())
    assert [e["id"] for e in ev] == ["101", "102", "106"]                       # féminines, jeunes, formes abîmées : écartées
    assert ev[0]["t"] == int(T0.timestamp()) and "Paris Saint-Germain" in ev[0]["dom"] and ev[0]["etat"] == "notstarted"
    assert set(ev[0]) == {"id", "t", "dom", "ext", "etat"}                      # rien d'autre n'est gardé (aucun prix, aucun score)
    for mauvais in (None, {}, [], "x", {"events": "x"}, {"events": [None, 3]}):
        assert AB.lire_evenements(mauvais) == []
    r = AB.relier(_nos(), ev, NOMS)
    assert r == {"F1:2026-12-16:Paris SG:Lens": ["101", int(T0.timestamp())],                             # par la table des noms
                 "F1:2026-12-16:Marseille:Nice": ["102", int((T0 + dt.timedelta(hours=1)).timestamp())]}  # par le nom (mots communs)
    assert "F1:2026-12-16:Lille:Rennes" not in r                                # 9 h d'écart : pas le même match
    # deux matchs du fournisseur conviennent autant : rien n'est relié (jamais deviné)
    double = ev + [dict(ev[0], id="999")]
    assert "F1:2026-12-16:Paris SG:Lens" not in AB.relier(_nos(), double, NOMS)
    # un match du fournisseur n'est donné qu'à un seul des nôtres
    jumeaux = [dict(_nos()[0]), dict(_nos()[0], id="F1:2026-12-17:Paris SG:Lens")]
    assert AB.relier(jumeaux, ev, NOMS) == {}
    assert AB.relier([{"id": "x"}, {}], ev, NOMS) == {} and AB.relier(_nos(), [], NOMS) == {}
    # un seul côté ressemble : pas relié
    assert AB.relier([{"id": "z", "div": "F1", "debut": T0, "dom": "Paris SG", "ext": "Toulouse"}], ev, NOMS) == {}


def test_lire_absents_motif_jamais_devine():
    j = _compos([_abs("Milieu Un"), _abs("Ailier Deux", "doubtful", 1), _abs("Défenseur Trois", description="Knee Injury", expectedEndDate=1799000000),
                 _abs("Avant Quatre", reason=3, description="Red card suspension"), {"player": {}}, None, "x"], [])
    a = AB.lire_absents(j, raisons={})
    assert a["connu"] is True and "ext" not in a                               # liste vide : rien pour ce côté
    assert a["dom"][0] == ["Milieu Un", "absent", "", "", ""]                   # code de raison non confirmé : « absent », sans motif
    assert a["dom"][1] == ["Ailier Deux", "absent", "doubtful", "", ""]
    assert a["dom"][2][:4] == ["Défenseur Trois", "blessure", "", "Knee Injury"] and re.fullmatch(r"\d{4}-\d\d-\d\d", a["dom"][2][4])
    assert a["dom"][3][:2] == ["Avant Quatre", "suspension"] and len(a["dom"]) == 4
    # la table des codes, une fois confirmée par la sonde
    b = AB.lire_absents(_compos([_abs("Un", reason=1), _abs("Deux", reason=3), _abs("Trois", reason=9), _abs("Quatre", reason=True)]), raisons={1: "blessure", 3: "suspension"})
    assert [x[1] for x in b["dom"]] == ["blessure", "suspension", "absent", "absent"]
    assert AB.RAISONS == {} or os.environ.get("FOOT_SOFA_RAISONS")              # par défaut : aucune table (rien n'est deviné)
    assert AB._raisons("1:blessure, 3:suspension,4:vacances,x:blessure,") == {1: "blessure", 3: "suspension"}
    for mauvais in (None, {}, [], "x", {"home": "x"}, {"home": {"missingPlayers": "x"}}, _compos()):
        assert AB.lire_absents(mauvais) == {"connu": False}, mauvais            # pas de liste : inconnu, rien d'affiché
    assert AB.lire_absents(_compos([], [])) == {"connu": True}


def test_lire_stats_formes():
    j = {"statistics": [{"period": "1ST", "groups": [{"statisticsItems": [{"key": "expectedGoals", "homeValue": 9, "awayValue": 9}]}]},
                        {"period": "ALL", "groups": [{"groupName": "Match overview", "statisticsItems": [
                            {"name": "Ball possession", "home": "55%", "away": "45%", "key": "ballPossession"},
                            {"key": "expectedGoals", "homeValue": 1.837, "awayValue": 0.9}, {"name": "Big chances", "home": "3", "away": "1"},
                            {"key": "totalShotsOnGoal", "homeValue": 14, "awayValue": 9}, {"key": "inconnue", "homeValue": 1, "awayValue": 2},
                            {"key": "fouls", "homeValue": "x", "awayValue": 2}, {"key": "passes", "homeValue": -1, "awayValue": 2}, None]}, None]}]}
    st = AB.lire_stats(j)
    assert st == {"possession": [55.0, 45.0], "xg": [1.84, 0.9], "occasions": [3, 1], "tirs": [14, 9]}
    assert st["xg"][0] == pytest.approx(1.84)
    for mauvais in (None, {}, [], {"statistics": "x"}, {"statistics": [{"period": "1ST"}]}, {"statistics": [{"period": "ALL", "groups": "x"}]}):
        assert AB.lire_stats(mauvais) == {}


# ------------------------------------------------------------------ 4. le choix des matchs (une seule fois, au plus près)
def _m(ident, div, heures, base=MAINTENANT):
    return {"id": ident, "div": div, "debut": base + dt.timedelta(hours=heures), "dom": "A " + ident, "ext": "B " + ident}


def test_prochain_passage_et_choix():
    P = [(6, 41), (12, 41), (18, 41)]
    assert AB.prochain_passage(MAINTENANT, P) == dt.datetime(2026, 12, 16, 18, 41, tzinfo=UTC)
    assert AB.prochain_passage(dt.datetime(2026, 12, 16, 18, 50, tzinfo=UTC), P) == dt.datetime(2026, 12, 17, 6, 41, tzinfo=UTC)
    assert AB.prochain_passage(dt.datetime(2026, 12, 16, 6, 38, tzinfo=UTC), P) == dt.datetime(2026, 12, 16, 12, 41, tzinfo=UTC)   # moins de 5 min : le suivant
    assert AB._passages("6:41, 12:41,25:00,x") == [(6, 41), (12, 41)] and AB._passages("") == [(6, 41), (12, 41), (18, 41)]
    nos = [_m("tard", "F1", 9), _m("e1", "E1", 2), _m("cl", "CL", 5), _m("f1", "F1", 6.5), _m("passe", "F1", -1), _m("loin", "F1", 40), _m("lu", "F1", 3)]
    file = AB.choisir(nos, {"lu": {}}, MAINTENANT, P, 30)
    # servis à CE passage : seulement ceux qui commencent avant le prochain passage (+ 1 h) — Ligue des champions d'abord
    assert [m["id"] for m in file] == ["cl", "f1", "e1"]
    # « tard » (21 h 41) attend le passage de 18 h 41 : une seule lecture, au plus près du match
    soir = dt.datetime(2026, 12, 16, 18, 41, tzinfo=UTC)
    assert [m["id"] for m in AB.choisir(nos, {"lu": {}, "cl": {}, "f1": {}, "e1": {}}, soir, P, 30)] == ["tard"]
    assert AB.choisir(nos, {m["id"]: {} for m in nos}, MAINTENANT, P, 30) == []
    # anticipation : au dernier passage du jour, ce que le budget du lendemain ne pourra pas servir est lu dès maintenant
    demain = [_m(f"d{k:02d}", "F1", 20 + k * 0.1, soir) for k in range(10)]                      # 14 h 41 → 15 h 35 le lendemain
    assert AB.choisir(demain, {}, soir, P, 30) == []                                             # 10 matchs, budget 30 : chacun attendra son passage
    file = AB.choisir(demain, {}, soir, P, 8)                                                    # budget 8 − 3 de réserve = 5 : 5 en trop
    assert [m["id"] for m in file] == ["d00", "d01", "d02", "d03", "d04"]                        # ceux qui commencent le plus tôt
    assert AB.choisir(demain, {}, MAINTENANT, P, 8) == []                                        # jamais en milieu de journée


# ------------------------------------------------------------------ 5. la collecte : budget du jour, une seule fois, arrêts
class Faux:
    """Un client fabriqué : mêmes attributs que scripts/allsports.Client, réponses par chemin, aucune lecture réseau."""

    def __init__(self, reponses, arret_a=None, restant=500):
        self.reponses, self.arret_a, self.n, self.restant, self.codes, self.chemins = reponses, arret_a, 0, restant, {}, []

    def get(self, chemin):
        if self.arret_a is not None and self.n >= self.arret_a:
            raise AS.Arret("403 : abonnement absent ou clé refusée")
        self.n += 1
        self.chemins.append(chemin)
        for motif, rep in self.reponses.items():
            if motif in chemin:
                code, j = rep(chemin) if callable(rep) else rep
                self.codes[code] = self.codes.get(code, 0) + 1
                return code, j
        self.codes[404] = self.codes.get(404, 0) + 1
        return 404, None


def _reponses():
    return {"/matches/": (200, _liste()), "/match/101/lineups": (200, _compos([_abs("Milieu Un"), _abs("Ailier Deux", "doubtful")], [_abs("Avant Trois", description="Suspended")])),
            "/match/102/lineups": (200, _compos()), "/statistics": (200, {"statistics": [{"period": "ALL", "groups": [{"statisticsItems": [{"key": "expectedGoals", "homeValue": 1.2, "awayValue": 0.4}]}]}]})}


def test_collecte_budget_et_une_seule_fois(brut, monkeypatch):
    monkeypatch.setattr(AB, "BUDGET_JOUR", 30)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 30)
    c = Faux(_reponses())
    apres_midi = dt.datetime(2026, 12, 16, 18, 41, tzinfo=UTC)
    b = AB.collecter(c, apres_midi, nos=_nos(), noms=NOMS)
    assert c.chemins[0] == "/api/matches/16/12/2026" and sorted(c.chemins[1:]) == ["/api/match/101/lineups", "/api/match/102/lineups"]
    assert b["requetes"] == 3 and b["listes"] == 1 and b["relies"] == 2 and b["lus"] == 2 and b["avec_absents"] == 1 and b["sans_liste"] == 1 and b["a_lire"] == 4
    doc, etat = AB.charger_absents(), AB.charger_etat()
    assert etat["jour"] == "2026-12-16" and etat["n"] == 3 and etat["listes"] == {"F1:2026-12-16": 1}   # 1013 : une liste par compétition et par jour
    v = doc["matchs"]["F1:2026-12-16:Paris SG:Lens"]
    assert v["connu"] is True and v["dom"] == [["Milieu Un", "absent", "", "", ""], ["Ailier Deux", "absent", "doubtful", "", ""]]
    assert v["ext"] == [["Avant Trois", "suspension", "", "Suspended", ""]] and v["lu"] == "2026-12-16T18:41Z"
    assert doc["matchs"]["F1:2026-12-16:Marseille:Nice"]["connu"] is False
    assert sorted(os.listdir(brut)) == ["absents_sofa.json", "sofa_etat.json"]                   # rien d'autre n'est écrit
    assert not any(mot in ch for ch in c.chemins for mot in ("odds", "cote", "price"))           # jamais un chemin de prix
    # un second passage le même jour : les matchs lus ne sont JAMAIS relus ; les non reliés redemandent UNE liste (2 au plus)
    c2 = Faux(_reponses())
    b2 = AB.collecter(c2, apres_midi + dt.timedelta(minutes=30), nos=_nos(), noms=NOMS)
    assert c2.chemins == ["/api/matches/16/12/2026"] and b2["lus"] == 0 and AB.charger_etat()["n"] == 4
    c3 = Faux(_reponses())
    AB.collecter(c3, apres_midi + dt.timedelta(minutes=40), nos=_nos(), noms=NOMS)
    assert c3.chemins == [] and AB.charger_etat()["n"] == 4                                      # 2 listes déjà demandées : plus rien
    # le lendemain : le compteur repart de zéro
    # 1106 (Lucas : « Je veux les xg ») : les matchs déjà reliés ont désormais leurs statistiques lues jusqu'à 5 jours,
    # même absents du calendrier ; coupées ici pour ne regarder que le compteur
    monkeypatch.setattr(AB, "STATS_JOUR", 0)
    c4 = Faux(_reponses())
    AB.collecter(c4, apres_midi + dt.timedelta(days=1), nos=[], noms=NOMS)
    assert AB.charger_etat()["jour"] == "2026-12-17" and AB.charger_etat()["n"] == 0


def test_collecte_budget_epuise_et_arrets(brut, monkeypatch):
    monkeypatch.setattr(AB, "BUDGET_JOUR", 2)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 2)
    soir = dt.datetime(2026, 12, 16, 18, 41, tzinfo=UTC)
    c = Faux(_reponses())
    b = AB.collecter(c, soir, nos=_nos(), noms=NOMS)
    assert c.n == 2 and b["budget"] == 2 and b["lus"] == 1                                       # 1 liste + 1 match : budget du jour atteint
    c = Faux(_reponses())
    b = AB.collecter(c, soir + dt.timedelta(minutes=5), nos=_nos(), noms=NOMS)
    assert c.n == 0 and b["budget"] == 0 and AB.charger_etat()["n"] == 2                         # plus rien ce jour-là
    # un budget par passage plus petit que le budget du jour
    monkeypatch.setattr(AB, "BUDGET_JOUR", 30)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 1)
    c = Faux(_reponses())
    AB.collecter(c, soir + dt.timedelta(minutes=10), nos=_nos(), noms=NOMS)
    assert c.n == 1
    # 403 (formule gratuite épuisée, abonnement arrêté) : arrêt propre, fichiers écrits, plus rien ce jour-là
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 30)
    for f in os.listdir(brut):
        os.remove(os.path.join(brut, f))
    c = Faux(_reponses(), arret_a=1)
    b = AB.collecter(c, soir, nos=_nos(), noms=NOMS)
    assert "403" in b["arret"] and c.n == 1 and AB.charger_etat()["bloque"] == "2026-12-16" and AB.charger_etat()["n"] == 1
    c = Faux(_reponses())
    b = AB.collecter(c, soir + dt.timedelta(minutes=5), nos=_nos(), noms=NOMS)
    assert c.n == 0 and "arrêt" in b["arret"]
    c = Faux(_reponses())
    AB.collecter(c, soir + dt.timedelta(days=1), nos=[_m("x", "F1", 1, soir + dt.timedelta(days=1))], noms=NOMS)
    assert "bloque" not in AB.charger_etat()                                                     # le lendemain : on réessaie


def test_collecte_compositions_absentes_et_stats(brut, monkeypatch):
    monkeypatch.setattr(AB, "BUDGET_JOUR", 30)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 30)
    monkeypatch.setattr(AB, "STATS_JOUR", 4)
    soir = dt.datetime(2026, 12, 16, 18, 41, tzinfo=UTC)
    rep = _reponses()
    rep["/match/101/lineups"] = (404, None)
    AB.collecter(Faux(rep), soir, nos=_nos()[:1], noms=NOMS)
    assert AB.charger_absents()["matchs"] == {} and AB.charger_etat()["essais"] == {"F1:2026-12-16:Paris SG:Lens": 1}     # pas encore créées : un second essai
    AB.collecter(Faux(rep), soir + dt.timedelta(minutes=30), nos=_nos()[:1], noms=NOMS)
    v = AB.charger_absents()["matchs"]["F1:2026-12-16:Paris SG:Lens"]
    assert v["connu"] is False and AB.charger_etat()["essais"] == {}                             # second 404 : classé, jamais redemandé
    c = Faux(rep)
    AB.collecter(c, soir + dt.timedelta(minutes=45), nos=_nos()[:1], noms=NOMS)
    assert c.n == 0
    # le lendemain soir, plus aucun match à servir : les statistiques des matchs terminés déjà reliés (jamais de liste pour elles)
    lendemain = dt.datetime(2026, 12, 17, 18, 41, tzinfo=UTC)
    c = Faux(_reponses())
    b = AB.collecter(c, lendemain, nos=_nos()[:2], noms=NOMS)
    assert c.chemins == ["/api/match/101/statistics"] and b["stats"] == 1
    assert AB.charger_absents()["stats"]["F1:2026-12-16:Paris SG:Lens"]["st"] == {"xg": [1.2, 0.4]}
    c = Faux(_reponses())
    AB.collecter(c, lendemain.replace(hour=12), nos=_nos()[:2], noms=NOMS)
    assert c.n == 0                                                                              # pas au passage de midi ; et jamais deux fois
    monkeypatch.setattr(AB, "STATS_JOUR", 0)
    assert AB.termines(_nos()[:2], AB.charger_etat()["ids"], {}, lendemain)[0]["id"] == "F1:2026-12-16:Paris SG:Lens"


def test_hote_prefixe_et_chemins_configurables(monkeypatch):
    assert AB.HOTE == (os.environ.get("FOOT_SOFA_HOTE") or "allsportsapi2.p.rapidapi.com")
    assert AB.chemin_jour(dt.date(2026, 12, 6)) == AB.PREFIXE + AB.CHEMIN_JOUR.format(j=6, m=12, a=2026)
    monkeypatch.setattr(AB, "PREFIXE", "/api/v1")
    monkeypatch.setattr(AB, "CHEMIN_COMPOS", "/event/{id}/lineups")
    assert AB.chemin(AB.CHEMIN_COMPOS, id=7) == "/api/v1/event/7/lineups" and AB.chemin_jour(dt.date(2026, 1, 2)).startswith("/api/v1/")
    # le client : l'hôte passé remplace l'hôte par défaut, dans l'adresse ET dans l'en-tête ; la clé n'apparaît nulle part ailleurs
    vus = []

    class Rep:
        status, headers = 200, {"X-RateLimit-Requests-Remaining": "77"}

        def read(self):
            return b'{"events": []}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def ouvrir(req, timeout=0):
        vus.append((req.full_url, dict(req.header_items())))
        return Rep()

    c = AS.Client(SECRET, ouvrir=ouvrir, pause=0, hote="autre-api.exemple.test")
    assert c.get("/api/matches/1/1/2027") == (200, {"events": []}) and c.restant == 77
    assert vus[0][0] == "https://autre-api.exemple.test/api/matches/1/1/2027" and vus[0][1]["X-rapidapi-host"] == "autre-api.exemple.test"
    assert SECRET not in c.bilan() and SECRET not in vus[0][0]
    d = AS.Client(SECRET, ouvrir=ouvrir, pause=0)
    d.get("/x")
    assert vus[1][0] == f"https://{AS.HOTE}/x"                                                    # sans hôte : inchangé pour les autres collectes
    # sans clé : rien n'est lu, rien ne plante
    monkeypatch.delenv("RAPIDAPI_KEY", raising=False)
    assert AB.main(["--collecte", "--sonde"]) == 0


# ------------------------------------------------------------------ 6. ce que la page reçoit
def test_attacher_absents_et_stats():
    auj = dt.date(2026, 12, 16)
    doc = {"matchs": {"m1": {"lu": "2026-12-16T12:41Z", "connu": True, "dom": [["Milieu Un", "absent", "", "", ""]], "ext": [["Abîmé"], None, "x"]},
                      "vieux": {"lu": "2026-12-10T12:41Z", "connu": True, "dom": [["Ancien", "absent", "", "", ""]]},
                      "vide": {"lu": "2026-12-16T12:41Z", "connu": True}, "inconnu": {"lu": "2026-12-16T12:41Z", "connu": False}},
           "stats": {"f1": {"st": {"xg": [1.84, 0.97], "tirs": [99, 99], "abime": "x", "bool": [True, False]}}, "f2": {"st": {"xg": [1.0, 2.0]}}}}
    matchs = [{"id": "m1", "absents": {"dom": [["Espn", "blessure", "Out", "", ""]], "lu": "2026-12-15"}}, {"id": "vieux"}, {"id": "vide"}, {"id": "inconnu"}, {"id": "ailleurs"}, {}]
    fini = [{"id": "f1", "fini": True, "chrono": {"mt": [1, 0], "st": {"tirs": [14, 9]}}}, {"id": "f2", "fini": True}, {"id": "f2"}, {"id": "rien", "fini": True}]
    n_abs, n_st = AB.attacher(matchs, fini, doc, auj)
    assert (n_abs, n_st) == (1, 2)
    assert matchs[0]["absents"] == {"dom": [["Milieu Un", "absent", "", "", ""]], "lu": "2026-12-16", "src": "f"}        # remplace celle d'ESPN ; ligne abîmée écartée
    for m in matchs[1:]:
        assert "absents" not in m                                                                # trop ancien, vide, inconnu : rien d'affiché
    assert fini[0]["chrono"] == {"mt": [1, 0], "st": {"tirs": [14, 9], "xg": [1.84, 0.97]}}      # complète sans jamais remplacer
    assert fini[1]["chrono"] == {"st": {"xg": [1.0, 2.0]}} and "chrono" not in fini[2] and "chrono" not in fini[3]
    assert AB.attacher(None, None, None, auj) == (0, 0) and AB.attacher([{"id": "m1"}], [], {"matchs": "x"}, auj) == (0, 0)


def test_nos_matchs_identifiants_du_site():
    cal = [["F1", "2026-12-16", "20:00", "Paris SG", "Lens"], ["F1", "2026-12-17", "20:00", "Paris SG", "Lens"],          # la même affiche annoncée deux fois
           ["E0", "2026-12-19", "", "Arsenal", "Chelsea"], ["P1", "2026-12-19", "15:00", "Porto", "Benfica"], ["F1", "x", "20:00", "A", "B"], None, ["F1"]]
    coupes = {"matchs": {"CL": {"900": ["2026-12-16T20:00Z", "Arsenal", "Bayern Munich", None, None, "pre"], "901": ["x", "A", "B", None, None, "pre"], "902": ["2026-12-16T20:00Z", "", "B", None, None, "pre"]},
                         "CDF": {"1": ["2026-12-16T20:00Z", "Lens", "Nice", None, None, "pre"]}}}
    L = AB.nos_matchs(cal, coupes)
    assert [m["id"] for m in L] == ["F1:2026-12-16:Paris SG:Lens", "E0:2026-12-19:Arsenal:Chelsea", "CL:2026-12-16:Arsenal:Bayern Munich"]
    assert L[0]["debut"] == dt.datetime(2026, 12, 16, 20, 0, tzinfo=UTC) and L[1]["debut"].hour == 12                    # heure de Londres ; sans heure, midi
    assert AB.nos_matchs(None, None) == [] and AB.nos_matchs([], {"matchs": "x"}) == []


# ------------------------------------------------------------------ 7. la sonde : des formes seulement, une fois par jour
def _reponses_sonde():
    liste = {"events": [_ev(101, "Paris Saint-Germain", "RC Lens"), _ev(201, "Olympique de Marseille", "OGC Nice", T0 - dt.timedelta(hours=30), "finished")]}
    cl = {"standings": [{"rows": [{"team": {"name": "Paris Saint-Germain"}, "position": 1, "points": 40, "promotion": {"text": "Champions League"}}]}]}
    tp = {"topPlayers": {"goals": [{"player": {"name": "Buteur Secret"}, "team": {"name": "RC Lens"}, "statistics": {"goals": 12}}]}}
    return {"/matches/live": (200, {"events": []}), "/matches/": (200, liste), "/lineups": (200, _compos([_abs("Joueur Secret", description="Knee Injury")], [])),
            "/statistics": (200, {"statistics": [{"period": "ALL", "groups": [{"statisticsItems": [{"key": "expectedGoals", "name": "Expected goals", "homeValue": 1.2, "awayValue": 0.4, "home": "1.20"}]}]}]}),
            "/seasons": (200, {"seasons": [{"id": 77, "name": "Ligue 1 26/27", "year": "26/27"}]}), "/standings/total": (200, cl), "/best-players": (200, tp),
            "/players": (200, {"players": [{"player": {"name": "Joueur Secret"}}]}), "/next/0": (200, {"events": []}),
            "/search/": (200, {"results": [{"type": "team", "entity": {"name": "Paris Saint-Germain"}}]})}


def test_sonde_formes_seulement(brut, monkeypatch, capsys):
    monkeypatch.setattr(AB, "SONDE_FIN", "2026-12-25")
    lignes = []
    c = Faux(_reponses_sonde())
    n = AB.sonde(c, MAINTENANT, nos=_nos(), noms=NOMS, ecrire=lignes.append)
    texte = "\n".join(lignes)
    assert 5 <= n <= AB.BUDGET_SONDE <= 25 and n == c.n
    for nom in ("Paris", "Lens", "Marseille", "Nice", "Joueur Secret", "Buteur Secret", "Knee", "Titulaire", "Ligue 1", SECRET):
        assert nom not in texte, nom                                                              # jamais un nom de joueur, d'équipe ou de compétition
    assert not any(mot in texte.lower() for mot in ("odds", "cote")) and not any(mot in ch for ch in c.chemins for mot in ("odds", "cote", "price"))
    for attendu in ("HTTP 200", "missingPlayers", "liste de 1", "('missing', 1): 1", "description", "expectedGoals", "reliés à la liste du jour : 1", "catégories ['goals']", "sonde 1012 :"):
        assert attendu in texte, attendu
    # jamais plus de 25 requêtes, même si tout répond 404 (tous les chemins de repli sont essayés)
    c = Faux({})
    assert AB.sonde(c, MAINTENANT, nos=[], noms={}, ecrire=lambda t: None) <= 25
    # une fois par jour au plus ; son compteur est à part du budget des absents ; arrêtée après la date de fin
    c = Faux(_reponses_sonde())
    assert AB.lancer_sonde(c, MAINTENANT, nos=_nos(), noms=NOMS, ecrire=lambda t: None) > 0
    e = AB.charger_etat()
    assert e["sonde"] == "2026-12-16" and e["n_sonde"] == c.n and e["n"] == 0
    c2 = Faux(_reponses_sonde())
    assert AB.lancer_sonde(c2, MAINTENANT + dt.timedelta(hours=6), nos=_nos(), noms=NOMS) == 0 and c2.n == 0
    c3 = Faux(_reponses_sonde())
    assert AB.lancer_sonde(c3, dt.datetime(2026, 12, 26, 6, 41, tzinfo=UTC), nos=_nos(), noms=NOMS) == 0 and c3.n == 0
    sortie = capsys.readouterr().out
    assert "déjà faite" in sortie and "terminée" in sortie and "Secret" not in sortie
    # une forme inattendue ou un arrêt du client : jamais d'erreur
    c4 = Faux({"/matches/": (200, {"events": "x"})}, arret_a=2)
    for f in os.listdir(brut):
        os.remove(os.path.join(brut, f))
    assert AB.lancer_sonde(c4, MAINTENANT, nos=[], noms={}, ecrire=lambda t: None) == 2


# ------------------------------------------------------------------ 8. la page rendue (node, données fabriquées)
def _docs_page():
    eq = ["Paris SG", "Nice", "Lens", "Lyon", "Brest", "Nantes"]
    ms = []
    for j in range(5):
        for a, b in ((0, 1), (2, 3), (4, 5)):
            x, y = eq[(a + j) % 6], eq[(b + j * 2) % 6]
            if x != y:
                ms.append((f"2026-{8 + j // 3:02d}-{10 + 7 * (j % 3):02d}", x, y, (a + j) % 3, (b + j) % 2))
    f1 = CL.competition("F1", "Ligue 1", ms, dt.date(2026, 12, 15), etiquette="2026-27")
    zones = {0: ("Champions League", "#81d6ac"), 1: ("Champions League", "#81d6ac"), 2: ("Zone inconnue de la page", "#123abc"), 4: ("Relegation playoff", ""), 5: ("Relegation", "pas-une-couleur")}
    lignes = []
    for i, r in enumerate(f1["classement"]):
        x = {**r, "rang": i + 1}
        if i in zones:
            x["note"] = zones[i][0]
            if zones[i][1]:
                x["nc"] = zones[i][1]
        if i == 3:
            x["ded"] = 3
        lignes.append(x)
    f1["officiel"] = {"maj": "2026-12-15", "groupes": [{"nom": "Ligue 1", "lignes": lignes}]}
    f1["joueurs"] = {"n": 12, "buteurs": [["Buteur Un", "Lens", 9, 2]], "passeurs": [["Passeur Un", "Nice", 5]], "jaunes": [["Averti Un", "Lyon", 4]], "rouges": [["Exclu Un", "Brest", 1]]}
    nor = CL.competition("NOR", "Eliteserien", ms, dt.date(2026, 12, 15), resultats=False)        # calculé seulement, sans résultats publiés
    nu = {"nom": "Sans rien", "stats": {"n": 0}, "classement": [{"e": "X", "j": 1, "pts": 3}, {"e": "Y", "j": 1, "pts": 0}]}   # ni lieux ni évolution
    abime = {**json.loads(json.dumps(nor)), "nom": "Abîmé", "lieux": {"dom": "x", "ext": [None, ["Z"], 3]}, "evolution": {"n": "x", "rangs": {"A": [1]}}}
    champs = {"F1": {"nom": "Ligue 1", "publiables": ["1n2"], "historique": {}, "direct": {}}}
    compo = {"dom": {"sys": "4-3-3", "onze": [[str(i), f"Joueur {i}", "M"] for i in range(1, 12)], "banc": []}}
    m = {"id": "F1:2099-01-01:Paris SG:Lens", "div": "F1", "comp": "Ligue 1", "date": "2099-01-01", "heure": "20:00", "debut": "2099-01-01T20:00Z", "dom": "Paris SG", "ext": "Lens",
         "p": {"1n2": {"1": 0.6, "N": 0.25, "2": 0.15}}, "compo": compo,
         "absents": {"dom": [["Milieu Absent", "absent", "", "", ""], ["Ailier Incertain", "absent", "doubtful", "", ""], ["Défenseur Blessé", "blessure", "", "Knee Injury", "2027-01-10"]],
                     "ext": [["Avant Suspendu", "suspension", "", "", ""]], "lu": "2026-12-15", "src": "f"}}
    nu_m = {"id": "F1:2099-01-02:Nice:Lyon", "div": "F1", "comp": "Ligue 1", "date": "2099-01-02", "heure": "20:00", "debut": "2099-01-02T20:00Z", "dom": "Nice", "ext": "Lyon", "p": {"1n2": {"1": 0.4, "N": 0.3, "2": 0.3}}}
    fini = {"id": "F1:2026-12-13:Brest:Nantes", "div": "F1", "comp": "Ligue 1", "date": "2026-12-13", "heure": "17:00", "debut": "2026-12-13T17:00Z", "dom": "Brest", "ext": "Nantes", "fini": True, "score": [2, 1],
            "p": {"1n2": {"1": 0.4, "N": 0.3, "2": 0.3}}, "chrono": {"st": {"possession": [54.2, 45.8], "xg": [1.84, 0.97], "occasions": [3, 1], "inconnue": [1, 2], "passes": ["x", 2]}}}
    return {"acces": "plus", "championnats": champs, "matchs": [m, nu_m, fini], "competitions": {"F1": f1, "NOR": nor, "NU": nu, "ABI": abime}}


HARNAIS = r"""
import fs from 'node:fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const doc = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const el = () => ({ innerHTML: '', remove() {}, setAttribute() {}, dataset: {}, parentNode: { dataset: {} }, textContent: '' });
const mem = {}, ecoute = {}, hist = [], posees = {};
const env = { document: { documentElement: { lang: process.argv[4] || 'fr', getAttribute: () => 'dark', setAttribute() {} },
    querySelector: s => { const e = el(); posees[s] = e; return e; }, querySelectorAll: () => [],
    addEventListener(t, f) { (ecoute['doc:' + t] = ecoute['doc:' + t] || []).push(f); } },
  fetch: () => new Promise(() => {}), localStorage: { getItem: k => mem[k] || null, setItem: (k, v) => { mem[k] = v; } }, navigator: {}, window: {},
  location: { hash: '', search: process.argv[5] || '', pathname: '/foot' }, setInterval() {}, scrollTo() {}, atob: s => s, Notification: {},
  history: { pushState(e, t, u) { hist.push(['push', JSON.parse(JSON.stringify(e)), u]); }, replaceState(e, t, u) { hist.push(['replace', JSON.parse(JSON.stringify(e)), u]); } },
  addEventListener(t, f) { (ecoute[t] = ecoute[t] || []).push(f); } };
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; EQ = {}; EQ_CHARGE = true; }, E, vueMatchs, vueMatch, vueComp, vueEquipe, rend, urlNav, lireUrlNav, zoneDe, rubriques, lireGraph, gr: () => GR };`);
const P = f(...Object.values(env));
const clic = (attr, val) => { const t = { dataset: { [attr]: val }, classList: { contains: () => false }, matches: () => false, disabled: false, id: '' };
  for (const g of ecoute['doc:click'] || []) g({ target: { closest: s => s.includes('[data-' + attr.replace(/[A-Z]/g, c => '-' + c.toLowerCase()) + ']') ? t : null }, preventDefault() {} }); };
const base = () => Object.assign(P.E, { vue: 'matchs', filtre: 'avenir', comp: '', match: null, onglet: 'classement', sem: null, equipe: null, rech: '', sj: '', lieu: '', graph: false, surl: '', mo: 'tout', gsel: null });
const out = {};
P.set(doc);
const comp = (k, plus) => { base(); Object.assign(P.E, { vue: 'comp', comp: k }, plus || {}); return P.vueComp(); };
out.tout = comp('F1'); out.dom = comp('F1', { lieu: 'dom' }); out.ext = comp('F1', { lieu: 'ext' }); out.surl = comp('F1', { surl: 'F1|Lens' });
out.surl_autre = comp('F1', { surl: 'NOR|Lens' });
out.graph = comp('F1', { graph: true, surl: 'F1|Brest' }); out.gsel = JSON.parse(JSON.stringify(P.E.gsel)); out.gr = JSON.parse(JSON.stringify(P.gr()));
out.nor = comp('NOR'); out.nor_graph = comp('NOR', { graph: true }); out.nu = comp('NU', { lieu: 'dom', graph: true }); out.abi = comp('ABI', { lieu: 'ext', graph: true });
out.rubs = {}; for (const o of ['classement', 'resultats', 'buteurs', 'passeurs', 'cartons', 'equipes', 'stats', 'joueurs', 'matchs', 'x']) out.rubs[o] = comp('F1', { onglet: o });
out.rubs_nor = comp('NOR', { onglet: 'buteurs' });
base(); out.matchs = P.vueMatchs(); P.E.comp = 'F1'; out.matchs_f1 = P.vueMatchs();
out.match = {}; for (const mo of ['tout', 'prono', 'compo', 'stats', 'classement', 'x']) { base(); Object.assign(P.E, { vue: 'match', match: doc.matchs[0].id, mo }); out.match[mo] = P.vueMatch(); }
base(); Object.assign(P.E, { vue: 'match', match: doc.matchs[1].id, mo: 'compo' }); out.match_nu = P.vueMatch();
base(); Object.assign(P.E, { vue: 'match', match: doc.matchs[2].id, mo: 'stats' }); out.match_fini = P.vueMatch();
base(); Object.assign(P.E, { vue: 'match', match: doc.matchs[0].id, mo: 'classement', graph: true }); out.match_graph = P.vueMatch(); out.gsel_match = JSON.parse(JSON.stringify(P.E.gsel));
base(); Object.assign(P.E, { vue: 'equipe', equipe: { div: 'F1', nom: 'Lens' } }); out.equipe = P.vueEquipe();
out.zones = ['Champions League', 'Champions League qualifying', 'Europa League', 'Conference League qualification', 'Relegation', 'Relegation playoff', 'Promotion', 'Promotion playoffs', 'Round of 16', 'Knockout round playoffs', 'Texte libre'].map(z => P.zoneDe(z, '#123abc'));
out.zone_sans_couleur = P.zoneDe('Texte libre', 'javascript:x');
// --- l'historique : chaque rubrique, type de classement, graphique, onglet du match = une étape ; le choix des équipes du graphique : aucune
base(); const H = {};
P.rend(); H.arrivee = hist.length;
clic('rub', 'classement'); H.rub = hist.slice(); H.apres_rub = { vue: P.E.vue, comp: P.E.comp, onglet: P.E.onglet };
clic('rub', 'buteurs'); H.rub2 = hist[hist.length - 1];
clic('rub', 'classement'); clic('lieu', 'dom'); H.lieu = hist[hist.length - 1];
clic('graph', '1'); H.graph = hist[hist.length - 1]; H.lieu_apres_graph = P.E.lieu;
const n1 = hist.length; clic('gsel', 'Nantes'); clic('gsel', 'Nantes'); H.gsel_pousse = hist.length - n1;
clic('lieu', ''); H.tout = [hist[hist.length - 1][2], P.E.graph];
clic('match', doc.matchs[0].id); H.match = [hist[hist.length - 1][2], P.E.mo, P.E.lieu];
clic('mo', 'classement'); H.mo = hist[hist.length - 1];
clic('clt', 'F1|Lens'); H.clt = hist[hist.length - 1]; H.apres_clt = { vue: P.E.vue, comp: P.E.comp, surl: P.E.surl, onglet: P.E.onglet };
clic('pc', 'NOR'); H.pastille = { surl: P.E.surl, lieu: P.E.lieu, graph: P.E.graph };
clic('rub', 'matchs'); H.rub_matchs = { vue: P.E.vue, url: hist[hist.length - 1][2] };
const n2 = hist.length;
for (const g of ecoute.popstate || []) g({ state: H.mo[1] });
H.retour = { vue: P.E.vue, mo: P.E.mo, match: P.E.match, pousse: hist.length - n2 };
for (const g of ecoute.popstate || []) g({ state: H.graph[1] });
H.retour2 = { vue: P.E.vue, graph: P.E.graph, lieu: P.E.lieu, onglet: P.E.onglet, pousse: hist.length - n2 };
H.total = hist.length;
base(); P.lireUrlNav(doc); H.url_lue = { vue: P.E.vue, mo: P.E.mo, lieu: P.E.lieu, graph: P.E.graph, surl: P.E.surl, onglet: P.E.onglet, match: P.E.match };
// --- la lecture au doigt du graphique
comp('F1', { graph: true });
posees['#gr-lect'] = null;
for (const g of ecoute['doc:pointerdown'] || []) g({ clientX: 30, target: { closest: s => s === '[data-gr]' ? { getBoundingClientRect: () => ({ left: 10, width: 340 }) } : null } });
H.lecture = posees['#gr-lect'] ? posees['#gr-lect'].innerHTML : '';
for (const g of ecoute['doc:pointermove'] || []) { g({ clientX: 30, target: { closest: () => null } }); g({}); g({ clientX: 5, target: { closest: () => ({ getBoundingClientRect: () => ({ left: 0, width: 0 }) }) } }); }
H.ecoutes = Object.keys(ecoute);
out.H = H;
console.log(JSON.stringify(out));
"""


def _rendre(tmp_path, langue, recherche=""):
    (tmp_path / "harnais.mjs").write_text(HARNAIS, encoding="utf-8")
    (tmp_path / "doc.json").write_text(json.dumps(_docs_page(), ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "harnais.mjs"), os.path.join(R, "algo", "foot.html"), str(tmp_path / "doc.json"), langue, recherche],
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


def _lignes(html):
    """Les lignes d'équipes d'un tableau de classement : [(classes, cellules en texte)]."""
    out = []
    for cls, corps in re.findall(r"<tr( class=\"[^\"]*\")?(?: style=\"[^\"]*\")?>(<td>.*?)</tr>", html):
        out.append((cls, [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", corps)]))
    return out


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_page_rendue_1012(tmp_path):
    for langue in ("fr", "en"):
        fr = langue == "fr"
        out = _rendre(tmp_path, langue, "?m=F1%3A2099-01-01%3AParis+SG%3ALens&mo=classement&l=ext&g=1&hl=Lens&c=F1&o=cartons")
        for t in _textes({k: v for k, v in out.items() if k not in ("H", "gsel", "gr", "gsel_match")}):
            for mauvais in ("undefined", "NaN", "null", "[object", "Invalid Date"):
                assert mauvais not in t, (langue, mauvais, t[max(0, t.find(mauvais) - 200):t.find(mauvais) + 80])
        t = out["tout"]
        doc = _docs_page()
        # --- les onglets en pastilles : Tout / À domicile / À l'extérieur (+ Graphique)
        for lib in (("Tout", "À domicile", "À l'extérieur", "Graphique") if fr else ("All", "Home", "Away", "Chart")):
            assert f">{lib}</button>" in t or f" {lib}</button>" in t, lib
        assert 'data-lieu="" aria-pressed="true"' in t and 'data-lieu="dom" aria-pressed="false"' in t and 'data-graph="1" aria-pressed="false"' in t
        assert 'data-lieu="dom" aria-pressed="true"' in out["dom"] and 'data-lieu="" aria-pressed="false"' in out["dom"]
        # --- colonnes : rang, équipe, J, G, N, P, buts « pour:contre », Pts — puis les colonnes en plus
        tete = re.findall(r"<th[^>]*>(?:<abbr[^>]*>)?([^<]*)", t[t.index('<table class="cl-t">'):t.index("</tr>")])
        assert tete == (["#", "Équipe", "J", "G", "N", "P", "Buts", "Pts", "Diff", "Forme", "Pts/m", "B/m", "E/m", "Dom", "Ext"] if fr
                        else ["#", "Team", "P", "W", "D", "L", "Goals", "Pts", "GD", "Form", "Pts/g", "GF/g", "GA/g", "Home", "Away"])
        L = _lignes(t)
        off = doc["competitions"]["F1"]["officiel"]["groupes"][0]["lignes"]
        assert len(L) == 6 and [c[1] for _, c in L] == [r["e"] for r in off]
        for (_, c), r in zip(L, off):
            assert len(c) == 15 and c[2:6] == [str(r[k]) for k in ("j", "g", "n", "p")] and c[6] == f"{r['bp']}:{r['bc']}"
            assert c[7].startswith(str(r["pts"])) and c[10] == f"{r['pts'] / r['j']:.2f}".replace(".", "," if fr else ".")       # points par match
            dom = next((x[7] for x in doc["competitions"]["F1"]["lieux"]["dom"] if x[0] == r["e"]), None)
            assert c[13] == ("–" if dom is None else str(dom))                                                                    # points pris à domicile
        assert '<sup class="ded"' in t and "−3</sup>" in t and ("points retirés par la ligue" if fr else "points deducted by the league") in t
        assert 'class="pf v"' in t or 'class="pf d"' in t or 'class="pf n"' in t                                                 # la forme en pastilles
        # --- les zones : seulement celles du classement officiel, un intitulé par groupe, un liseré par ligne
        titres = re.findall(r'<tr class="zn-t"><td colspan="15"><span style="--zc:([^"]*)">([^<]*)</span>', t)
        assert [x[1] for x in titres] == (["Ligue des champions", "Zone inconnue de la page", "Barrage de relégation", "Relégation"] if fr
                                          else ["Champions League", "Zone inconnue de la page", "Relegation playoff", "Relegation"])
        assert [x[0] for x in titres] == ["var(--z1)", "#123abc", "var(--nul)", "var(--ko)"]                # zone inconnue : la couleur de la source ; couleur abîmée : la nôtre
        assert [("zn" in cls.split('"')[1].split()) if cls else False for cls, _ in L] == [True, True, True, False, True, True]
        assert L[3][0] == ' class="zn-0"'                                                                    # la ligne sans zone, séparée de la zone d'avant
        assert ("telles que publiées avec le classement officiel" if fr else "as published with the official table") in t
        for sans_zone in (out["dom"], out["ext"], out["nor"], out["nu"]):                                    # calculé ou par lieu : jamais de zone inventée
            assert "zn-t" not in sans_zone and 'class="zn' not in sans_zone and "--zc" not in sans_zone
        # --- à domicile / à l'extérieur : calculés depuis nos résultats, dits comme tels
        Ld = _lignes(out["dom"])
        assert [c[1] for _, c in Ld] == [r[0] for r in doc["competitions"]["F1"]["lieux"]["dom"]] and [c[0] for _, c in Ld] == [str(i + 1) for i in range(len(Ld))]
        assert all(len(c) == 13 for _, c in Ld) and Ld[0][1][7] == str(doc["competitions"]["F1"]["lieux"]["dom"][0][7])
        assert ("Classement à domicile, calculé par nos soins." if fr else "Home table, computed by us.") in out["dom"]
        assert ("Classement à l'extérieur, calculé par nos soins." if fr else "Away table, computed by us.") in out["ext"]
        assert ("Classement officiel" if fr else "Official table") in t and ("Classement officiel" if fr else "Official table") not in out["dom"]
        assert ("Classement calculé par nos soins." if fr else "Table computed by us.") in out["nor"]
        # --- la surbrillance : l'équipe d'où l'on vient, seulement dans SA compétition
        assert [c[1] for cls, c in _lignes(out["surl"]) if cls and "moi" in cls] == ["Lens"]
        assert not any(cls and "moi" in cls for cls, _ in L) and not any(cls and "moi" in cls for cls, _ in _lignes(out["surl_autre"]))
        # --- sans les données : ni onglets ni graphique, le tableau reste ; données abîmées : pareil, rien ne plante
        assert "data-lieu" not in out["nu"] and "data-graph" not in out["nu"] and "<svg" not in out["nu"] and '<table class="cl-t">' in out["nu"]
        assert "<svg" not in out["abi"] and '<table class="cl-t">' in out["abi"] and "data-graph" not in out["abi"]
        # --- le graphique : SVG léger, l'équipe surlignée et le podium par défaut, 6 équipes au plus
        g = out["graph"]
        ev = doc["competitions"]["F1"]["evolution"]
        podium = sorted(ev["rangs"], key=lambda e: (ev["rangs"][e][-1], e))[:3]
        assert out["gsel"]["L"] == list(dict.fromkeys(["Brest"] + podium)) and len(set(out["gsel"]["c"].values())) == len(out["gsel"]["L"])
        assert g.count("<svg") == 1 and 'role="img"' in g and g.count("<polyline") == len(out["gsel"]["L"]) and g.count("<circle") == len(out["gsel"]["L"])
        assert "<script" not in g and "<image" not in g and "http" not in g.replace("http://www.w3.org", "") and len(g) < 12000
        assert 'data-graph="1" aria-pressed="true"' in g and 'data-lieu="" aria-pressed="false"' in g and '<table class="cl-t">' not in g
        assert g.count('data-gsel="') == len(ev["rangs"]) and g.count('aria-pressed="true"') == 2 + len(out["gsel"]["L"])   # la pastille de la compétition, « Graphique », les équipes choisies
        assert out["gr"]["n"] == ev["n"] and [s["r"] for s in out["gr"]["series"]] == [ev["rangs"][e] for e in out["gsel"]["L"]]
        for e in out["gsel"]["L"]:                                                                           # le rang final écrit au bout de chaque courbe
            assert f'class="gr-f">{ev["rangs"][e][-1]}</text>' in g
        assert ("Journée" if fr else "Matchday") + f" {ev['n']}" in g and ("calculé par nos soins" if fr else "computed by us") in g
        assert "<polyline" in out["nor_graph"] and "<svg" in out["match_graph"]
        assert out["gsel_match"]["L"][:2] == ["Paris SG", "Lens"]                                            # depuis un match : ses deux équipes d'abord
        # --- la barre des rubriques sous les pastilles ; la rubrique active en surbrillance
        for vue in (t, out["matchs"], out["matchs_f1"]):
            assert vue.index('class="comps"') < vue.index('<nav class="rubs"')
        rub = re.findall(r'data-rub="(\w+)" aria-current="(\w+)"', t)
        assert [x[0] for x in rub] == ["matchs", "classement", "resultats", "buteurs", "passeurs", "cartons", "equipes", "stats"]
        assert [x[0] for x in rub if x[1] == "true"] == ["classement"]
        assert [x[0] for x in re.findall(r'data-rub="(\w+)" aria-current="(\w+)"', out["matchs_f1"]) if x[1] == "true"] == ["matchs"]
        assert re.findall(r'data-rub="(\w+)"', out["rubs_nor"]) == ["classement", "equipes", "stats"]       # seulement ce qui existe pour cette compétition
        assert 'data-rub="classement" aria-current="true"' in out["rubs_nor"]                                # rubrique absente : le classement
        for lib in (("Matchs", "Classement", "Résultats", "Buteurs", "Passeurs", "Cartons", "Équipes", "Chiffres") if fr
                    else ("Matches", "Table", "Results", "Scorers", "Assists", "Cards", "Teams", "Numbers")):
            assert f"<span>{lib}</span></button>" in t, lib
        assert t.count('class="i" aria-hidden="true"') == 8 and "<img" not in t                              # des émojis : aucun logo téléchargé
        rb = out["rubs"]
        assert "Buteur Un" in rb["buteurs"] and "Passeur Un" not in rb["buteurs"] and "Averti Un" not in rb["buteurs"]
        assert "Passeur Un" in rb["passeurs"] and "Buteur Un" not in rb["passeurs"]
        assert "Averti Un" in rb["cartons"] and "Exclu Un" in rb["cartons"] and "Buteur Un" not in rb["cartons"]
        assert all(x in rb["joueurs"] for x in ("Buteur Un", "Passeur Un", "Averti Un")) and 'data-rub="buteurs" aria-current="true"' in rb["joueurs"]   # un ancien lien « o=joueurs » : tout, comme avant
        assert rb["equipes"].count("data-rech-r") == 1 and rb["equipes"].count('data-eq="F1|') == 6
        assert t.count("data-rech-r") == 1 and t.index('<table class="cl-t">') < t.index("data-rech-r")     # ailleurs : la recherche passe SOUS le contenu
        assert ("buts par match" if fr else "goals per match") in rb["stats"] and 'class="sem"' in rb["resultats"]
        assert '<table class="cl-t">' in rb["x"] and '<table class="cl-t">' in rb["matchs"]                 # valeur inconnue : le classement
        assert "seg4" not in t                                                                               # les 4 anciens onglets ont laissé la place
        # --- le détail d'un match : des onglets ; « Classement » avec les deux équipes surlignées
        M = out["match"]
        ong = re.findall(r'data-mo="(\w+)" aria-pressed="(\w+)"', M["tout"])
        assert ong == [("tout", "true"), ("prono", "false"), ("compo", "false"), ("stats", "false"), ("classement", "false")]
        assert M["x"] == M["tout"]
        compo, absents, lien = ("Compositions" if fr else "Line-ups"), "Milieu Absent", 'data-eq="F1|Lens"'
        assert compo in M["tout"] and absents in M["tout"] and lien in M["tout"] and '<table class="cl-t">' not in M["tout"]
        assert "Joueur 11" in M["compo"] and absents in M["compo"] and lien not in M["compo"] and 'class="gros"' in M["compo"]   # l'en-tête du match reste
        assert lien in M["stats"] and "Joueur 11" not in M["stats"] and "Joueur 11" not in M["prono"] and absents not in M["prono"]
        assert ("Publié pour ce championnat" if fr else "Published for this league") in M["prono"] and ("Publié pour ce championnat" if fr else "Published for this league") not in M["compo"]
        cl = M["classement"]
        assert cl.index("Paris SG – Lens") < cl.index('class="puces m-o"') < cl.index('<table class="cl-t">')
        assert sorted(c[1] for cls, c in _lignes(cl) if cls and "moi" in cls) == ["Lens", "Paris SG"] and "Joueur 11" not in cl
        assert 'data-mo="classement" aria-pressed="true"' in cl and "zn-t" in cl
        assert re.findall(r'data-mo="(\w+)"', out["match_nu"]) == ["tout", "prono", "stats", "classement"]   # rien à montrer : pas d'onglet Compos
        assert 'data-mo="tout" aria-pressed="true"' in out["match_nu"]
        # --- les absents du second fournisseur : un motif seulement s'il est écrit
        a = M["compo"]
        assert ("Absents et incertains" if fr else "Out and doubtful") in a and ("notre fournisseur de données de match" if fr else "our match-data provider") in a
        assert f"🚫 <b>Milieu Absent</b> <small>{'absent' if fr else 'out'}</small>" in a and f"❔ <b>Ailier Incertain</b> <small>{'incertain' if fr else 'doubtful'}</small>" in a
        assert f"🩹 <b>Défenseur Blessé</b> <small>{'blessé · Knee Injury · retour prévu le 10 janv.' if fr else 'injured · Knee Injury · expected back 10 Jan'}" in a
        assert f"🟥 <b>Avant Suspendu</b> <small>{'suspendu' if fr else 'suspended'}</small>" in a
        # --- les statistiques de match complétées (xG…) ; une valeur abîmée ou inconnue n'est pas affichée
        s = out["match_fini"]
        assert ("xG (qualité des tirs)" if fr else "xG (shot quality)") in s and ("1,84" if fr else "1.84") in s and ("Grosses occasions" if fr else "Big chances") in s
        assert "inconnue" not in s and ">Passes<" not in s
        # --- la page d'une équipe mène au classement, sa ligne surlignée
        assert 'data-clt="F1|Lens"' in out["equipe"] and ("Voir au classement" if fr else "See in the table") in out["equipe"]
        # --- l'intitulé des zones
        Z = out["zones"]
        assert [z["lib"] for z in Z] == (["Ligue des champions", "Ligue des champions (qualifications)", "Ligue Europa", "Conference League (qualifications)", "Relégation",
                                           "Barrage de relégation", "Promotion", "Barrage de promotion", "Huitièmes de finale", "Barrages", "Texte libre"] if fr else
                                          ["Champions League", "Champions League qualifying", "Europa League", "Conference League qualification", "Relegation", "Relegation playoff",
                                           "Promotion", "Promotion playoffs", "Round of 16", "Knockout round playoffs", "Texte libre"])
        assert Z[-1]["c"] == "#123abc" and out["zone_sans_couleur"] == {"lib": "Texte libre", "c": "var(--dim)"}        # jamais une couleur non vérifiée dans la page
        # --- l'historique
        H = out["H"]
        assert H["arrivee"] == 1 and H["apres_rub"] == {"vue": "comp", "comp": "F1", "onglet": "classement"} and H["rub"][-1][0] == "push"
        assert H["rub"][-1][2] == "/foot?v=comp&c=F1" and H["rub2"][2] == "/foot?v=comp&c=F1&o=buteurs"
        assert H["lieu"][2] == "/foot?v=comp&c=F1&l=dom" and H["lieu"][1]["foot"]["lieu"] == "dom"
        assert H["graph"][2] == "/foot?v=comp&c=F1&l=dom&g=1" and H["graph"][1]["foot"]["graph"] is True
        assert H["gsel_pousse"] == 0                                                                        # choisir les équipes du graphique : aucune étape
        assert H["tout"] == ["/foot?v=comp&c=F1", False]
        assert H["match"] == ["/foot?m=F1%3A2099-01-01%3AParis+SG%3ALens", "tout", ""]
        assert H["mo"][2] == "/foot?m=F1%3A2099-01-01%3AParis+SG%3ALens&mo=classement" and H["mo"][1]["foot"]["mo"] == "classement"
        assert H["clt"][2] == "/foot?v=comp&c=F1&hl=Lens" and H["apres_clt"] == {"vue": "comp", "comp": "F1", "surl": "F1|Lens", "onglet": "classement"}
        assert H["pastille"] == {"surl": "", "lieu": "", "graph": False}                                    # changer de compétition : on repart de zéro
        assert H["rub_matchs"]["vue"] == "matchs"
        assert H["retour"] == {"vue": "match", "mo": "classement", "match": "F1:2099-01-01:Paris SG:Lens", "pousse": 0}
        assert H["retour2"] == {"vue": "comp", "graph": True, "lieu": "dom", "onglet": "classement", "pousse": 0}
        assert H["total"] == 12                                                                             # 1 arrivée + 11 étapes, pas une de plus
        assert H["url_lue"] == {"vue": "match", "mo": "classement", "lieu": "ext", "graph": True, "surl": "F1|Lens", "onglet": "cartons", "match": "F1:2099-01-01:Paris SG:Lens"}
        assert ("Journée 1" if fr else "Matchday 1") in H["lecture"] and "gr-d" in H["lecture"]              # la lecture au doigt
        assert "doc:pointerdown" in H["ecoutes"] and "doc:pointermove" in H["ecoutes"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_lien_partage_abime(tmp_path):
    H = _rendre(tmp_path, "fr", "?mo=<script>&l=nord&g=2&hl=" + "x" * 200 + "&c=F1&v=comp")["H"]
    assert H["url_lue"] == {"vue": "comp", "mo": "tout", "lieu": "", "graph": False, "surl": "", "onglet": "classement", "match": None}


# ------------------------------------------------------------------ 9. sources : page, workflow, journal
def test_page_source_1012():
    assert "function tableClassement(k, surl)" in PAGE and "function graphRang(k, EV, S)" in BLOC and "function rubriques()" in BLOC
    assert PAGE.count("pushState(") == 1 and PAGE.count("replaceState(") == 1                               # une seule porte vers l'historique (1009)
    assert "'lieu', 'graph', 'surl', 'mo'" in PAGE and "apresRendu1012();" in PAGE
    for texte in (BLOC, TABLE):                                                                              # bilingue, et rien d'interdit
        assert not re.search(r"\b(marché|marche|pinnacle|value|bookmaker|cote)\b", texte, flags=re.I), texte[:80]
        assert "Match Momentum" not in texte and "momentum" not in texte.lower()
    assert BLOC.count("tx(") >= 18 and TABLE.count("tx(") >= 30
    assert "<script src" not in PAGE and "cdn" not in BLOC.lower() and "import(" not in BLOC                # aucune bibliothèque externe
    # CSS : le tableau défile dans sa boîte, rang et équipe restent en place, la ligne surlignée et les zones ont leur style
    assert ".tab-x{overflow-x:auto" in PAGE and "position:sticky;left:0" in PAGE and "position:sticky;left:28px" in PAGE
    for regle in (".cl-t tr.moi td{background:var(--surl)}", ".cl-t tr.zn td:nth-child(1){box-shadow:inset 4px 0 0 var(--zc)}", ".rub[aria-current=\"true\"]{", ".gr-l{fill:none;stroke-width:2"):
        assert regle in PAGE, regle
    for theme in (re.search(r":root\{[^}]*\}", PAGE).group(0), re.search(r'html\[data-theme="light"\]\{[^}]*\}', PAGE).group(0)):
        for var in ("--s1:", "--s2:", "--s3:", "--s4:", "--s5:", "--s6:", "--z1:", "--z2:", "--z3:", "--surl:"):
            assert var in theme, var                                                                         # la palette existe dans les deux thèmes
    assert re.search(r"\.rubs\{[^}]*overflow-x:auto", PAGE) and "min-height:54px" in re.search(r"\.rub\{[^}]*\}", PAGE).group(0)


def test_sources_python_et_workflow():
    src = open(os.path.join(R, "foot", "absents_foot.py"), encoding="utf-8").read()
    code = src[src.index('"""', 10) + 3:]                                                                    # après la docstring
    for mot in ("/odds", "odds/", "featured", "winning"):
        assert mot not in code, mot                                                                          # aucun chemin de prix
    assert "RAPIDAPI_KEY" in src and "print(cle" not in src and "self.cle" not in src
    for var in ("FOOT_SOFA_HOTE", "FOOT_SOFA_PREFIXE", "FOOT_SOFA_BUDGET_JOUR", "FOOT_SOFA_BUDGET_PASSAGE", "FOOT_SOFA_RAISONS", "FOOT_SOFA_SONDE_FIN", "FOOT_SOFA_PASSAGES"):
        assert var in src, var
    assert AB.BUDGET_SONDE <= 25 and AB.HEURES == 36 and AB.ORDRE[:2] == ["CL", "F1"] and set(AB.ORDRE) == set(AB.ES.LIGUES) | set(AB.COUPES)
    if not os.environ.get("FOOT_SOFA_BUDGET_JOUR"):
        assert AB.BUDGET_JOUR == 30
    wf = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    assert "/scripts/allsports.py" in wf and "python foot/absents_foot.py --collecte" in wf and "python foot/absents_foot.py --sonde" in wf
    assert wf.index("absents_foot.py --collecte") < wf.index("absents_foot.py --sonde") < wf.index("- name: Publier les résultats") < wf.index("python foot/previsions_foot.py")
    assert "FOOT_SOFA_BUDGET_JOUR: '30'" in wf and "FOOT_SOFA_HOTE: 'allsportsapi2.p.rapidapi.com'" in wf and "FOOT_SOFA_PREFIXE: '/api'" in wf
    assert wf.count("RAPIDAPI_KEY: ${{ secrets.RAPIDAPI_KEY }}") == 2 and "echo $RAPIDAPI_KEY" not in wf
    heures = re.search(r"cron: '(\d+) ([\d,]+) \* \* \*'", wf)
    assert "FOOT_SOFA_PASSAGES: '" + ",".join(f"{h}:{heures.group(1)}" for h in heures.group(2).split(",")) + "'" in wf   # les passages déclarés = le cron
    for ligne in wf.splitlines():
        m = re.match(r"\s*(?:- )?name: (.*)$", ligne)
        if m:
            assert ":" not in m.group(1), ligne                                                              # un « name » sans deux-points
    bloc = wf[wf.index("- name: Absents des matchs proches (1012)"):wf.index("- name: Publier les résultats")]
    assert bloc.count("continue-on-error: true") == 2 and bloc.count("timeout-minutes") == 2                # jamais bloquant
    prev = open(os.path.join(R, "foot", "previsions_foot.py"), encoding="utf-8").read()
    assert "AB.attacher(matchs, fini, AB.charger_absents(), auj)" in prev
    assert prev.index("EQ.attacher_matchs(") < prev.index("AB.attacher(")                                    # après ESPN : nos absents relevés l'emportent


def test_journal_et_tableau():
    assert open(os.path.join(R, "algo", "tableau_journal.json"), encoding="utf-8").read().strip() == "{}"
    chemin = os.path.join(R, "simulateur", "journal_changements.json")
    brut_ = open(chemin, encoding="utf-8").read()
    J = json.loads(brut_)
    assert brut_.rstrip("\n") == json.dumps(J, indent=1, ensure_ascii=False)
    entrees = [e for e in J["changements"] if isinstance(e, dict) and e.get("paquet") == "1012"]
    assert len(entrees) == 1
    e = entrees[0]
    assert e["date"] == "2026-12-15" and e["statut"] == "site" and len(e["quoi"]) > 40
    assert not any(mot in e["quoi"].lower() for mot in INTERDITS + ("cote",))


def test_calendrier_par_tournoi_1013(monkeypatch):
    """1013 : la liste à plat répond 404 ; le calendrier du tournoi de la compétition, par date ISO."""
    import absents_foot as AB
    assert AB.chemin_jour(dt.date(2026, 12, 16), "F1") == AB.PREFIXE + "/tournament/34/scheduled-events/2026-12-16"
    assert AB.chemin_jour(dt.date(2026, 12, 16), "CL").endswith("/tournament/7/scheduled-events/2026-12-16")
    assert AB.chemin_jour(dt.date(2026, 12, 16), "XX") == AB.PREFIXE + AB.CHEMIN_JOUR.format(j=16, m=12, a=2026)
    t = AB._tournois("F1:99, E0:abc ,ZZ:5")
    assert t["F1"] == 99 and t["E0"] == 17 and t["ZZ"] == 5
