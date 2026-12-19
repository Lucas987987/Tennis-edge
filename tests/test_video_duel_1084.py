# -*- coding: utf-8 -*-
"""Paquet 1084 (19/12/2026, Lucas : « des vidéos verticales DUEL pour attirer l'attention sur X / Shorts / Reels ») —
basket/video_duel.py : le vrai jeu par jeu rejoué en duel de deux joueurs (jeu de combat original).

Tout est isolé : jeu par jeu fabriqué ici (formes du résumé ESPN et du PlayByPlay officiel, et du jeu par jeu réduit
du dépôt), aucun réseau (urlopen remplacé par une erreur), fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de
yaml/PIL/sklearn/scipy, aucun navigateur (le rendu n'est pas lancé)."""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
import video_duel as V  # noqa: E402

NODE = shutil.which("node")
WF = open(os.path.join(R, ".github", "workflows", "basket_duel.yml"), encoding="utf-8").read()
SCENE = open(os.path.join(R, "basket", "video_duel_scene.html"), encoding="utf-8").read()
PAGE = open(os.path.join(R, "algo", "basket.html"), encoding="utf-8").read()
WORKER = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
DON, BALL, MIN_ID, LAL_ID = "3945274", "4432816", "16", "13"
MID = "N2026_401999901"


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


# ------------------------------------------------------------------ données fabriquées
def jeu(q, chrono, eq, ids, texte, pts, tid):
    return {"period": {"number": q}, "clock": {"displayValue": chrono}, "team": {"id": eq},
            "participants": [{"athlete": {"id": i}} for i in ids], "type": {"id": tid, "text": texte},
            "scoringPlay": pts > 0, "scoreValue": pts, "shootingPlay": True}


def resume_espn():
    """Un petit match : Dončić (LAL) 14 points dont un dunk ; Ball (MIN) 9 points ; un contre de Ball sur Dončić ;
    d'autres joueurs marquent aussi (ignorés par le duel)."""
    P = [jeu(1, "11:12", LAL_ID, [DON, "913"], "Driving Layup Shot", 2, "110"),
         jeu(1, "10:45", MIN_ID, [BALL], "Step Back Jump Shot", 3, "95"),
         jeu(1, "9:00", MIN_ID, ["901"], "Jump Shot", 2, "92"),
         jeu(1, "6:05", LAL_ID, [DON], "Free Throw - 1 of 2", 1, "98"),
         jeu(1, "6:05", LAL_ID, [DON], "Free Throw - 2 of 2", 1, "99"),
         jeu(2, "8:10", LAL_ID, [DON, BALL], "Pullup Jump Shot", 0, "92"),            # Ball contre Dončić
         jeu(2, "5:00", MIN_ID, [BALL], "Driving Layup Shot", 2, "110"),
         jeu(3, "7:44", LAL_ID, [DON], "Step Back Jump Shot", 3, "95"),
         jeu(3, "45.2", MIN_ID, [BALL], "Free Throw - 1 of 1", 1, "97"),
         jeu(4, "3:55", LAL_ID, [DON], "Driving Dunk Shot", 2, "116"),
         jeu(4, "3:12", LAL_ID, [DON], "Step Back Jump Shot", 3, "95"),
         jeu(4, "2:20", LAL_ID, [DON], "Pullup Jump Shot", 2, "92"),
         jeu(4, "1:00", MIN_ID, [BALL], "Step Back Jump Shot", 3, "95"),
         jeu(4, "0:30", LAL_ID, [DON], "Pullup Jump Shot", 0, "92")]
    return {"header": {"competitions": [{"competitors": [
        {"homeAway": "home", "team": {"id": MIN_ID, "abbreviation": "MIN", "color": "0C2340", "alternateColor": "78BE20"}},
        {"homeAway": "away", "team": {"id": LAL_ID, "abbreviation": "LAL", "color": "552583", "alternateColor": "FDB927"}}]}]},
        "boxscore": {"players": [{"statistics": [{"athletes": [{"athlete": {"id": BALL, "jersey": "1"}}]}]},
                                 {"statistics": [{"athletes": [{"athlete": {"id": DON, "jersey": "77"}}]}]}]},
        "plays": P}


def r18(mn, pts, reb, pas):
    return [mn, pts, 0, 0, 0, 0, 0, 0, 0, reb, reb, pas, 0, 0, 0, 0, 0, 0]


def match(pts_don=14, pts_ball=9):
    return {"id": MID, "comp": "N", "debut": "2026-12-19T01:00:00Z", "statut": "termine", "pd": 114, "pe": 121, "p_dom": 41,
            "dom": {"code": "MIN", "nom": "Minnesota Timberwolves"}, "ext": {"code": "LAL", "nom": "Los Angeles Lakers"},
            "joueurs": {"dom": [{"id": "N:901", "nom": "Joueur Deux", "r": r18(30, 9, 4, 2)},
                                {"id": "N:" + BALL, "nom": "LaMelo Ball", "r": r18(36, pts_ball, 6, 8)}],
                        "ext": [{"id": "N:913", "nom": "Joueur Trois", "r": r18(30, 11, 3, 3)},
                                {"id": "N:" + DON, "nom": "Luka Dončić", "r": r18(38, pts_don, 9, 11)}]}}


def suivi(apres_debut=False, resume=False):
    x = {"comp": "N", "debut": "2026-12-19T01:00:00Z", "p_dom": 41,
         "fige_le": "2026-12-19T01:30:00Z" if apres_debut else "2026-12-19T00:40:00Z"}
    if resume:
        x["resume"] = [["Luka Dončić", 31.5, 24, 39, 42], ["LaMelo Ball", 24.5, 17, 32, 28]]
    else:
        x["joueurs"] = {"N:" + DON: {"points": [31.5, 24, 39], "nom": "Luka Dončić"}, "N:" + BALL: {"points": [24.5, 17, 32], "nom": "LaMelo Ball"}}
    return {MID: x}


def preparer(tmp_path, m=None, su=None):
    f = tmp_path / "resume.json"
    f.write_text(json.dumps(resume_espn()), encoding="utf-8")
    return V.preparer([{}, {"matchs": [m or match()]}], {"N": su if su is not None else suivi()}, "", pbp=str(f), reseau=False)


# ------------------------------------------------------------------ 1. jeu par jeu → attaques
def test_nba_jeu_par_jeu_vers_attaques():
    P = V.reduire_espn(resume_espn())
    assert P["genre"] == "nba" and P["numeros"] == {BALL: "1", DON: "77"} and P["couleurs"]["ext"] == ["#552583", "#FDB927"]
    ev = V.evenements(P)
    m = match()
    a, b = V.choix_defaut(m)
    att = V.attaques(ev, a, b, "N")
    assert [(x["qui"], x["genre"], x["pts"]) for x in att] == [
        (1, "2", 2), (0, "3", 3), (1, "lf", 1), (1, "lf", 1), (0, "contre", 0), (0, "2", 2), (1, "3", 3), (0, "lf", 1),
        (1, "dunk", 2), (1, "3", 3), (1, "2", 2), (0, "3", 3)]
    assert att[-1]["cumul"] == [9, 14] and att[7]["chrono"] == "0:46" and att[0]["chrono"] == "11:12"
    assert att[0]["ecoule"] == 48 and att[8]["ecoule"] == 3 * 720 + 720 - 235
    # le tireur raté sans contreur, et les autres joueurs : aucune attaque
    assert sum(1 for x in att if x["genre"] == "contre") == 1


def test_europe_jeu_par_jeu_vers_attaques():
    L = [[1, "09:34", "PAR", "P011981", "2FGM", 2, 0], [1, "09:00", "BAS", "P012080", "3FGM", 2, 3],
         [1, "06:25", "PAR", "P011981", "AG", None, None], [1, "06:24", "BAS", "P012080", "FV", None, None],
         [2, "05:10", "PAR", "P011981", "FTM", 3, 3], [2, "05:10", "PAR", "P099999", "2FGM", 5, 3],
         [3, "01:00", "BAS", "P012080", "2FGM", 5, 5, "Dunk"], [5, "04:00", "PAR", "P011981", "3FGM", 8, 5]]
    ev = V.evenements({"genre": "europe", "L": L})
    contre = [e for e in ev if e["genre"] == "contre"][0]
    assert contre["pid"] == "P012080" and contre["victime"] == "P011981"
    a = {"id": "E:P011981", "pts": 6}
    b = {"id": "E:P012080", "pts": 5}
    att = V.attaques(ev, a, b, "E")
    assert [(x["qui"], x["genre"], x["pts"], x["q"]) for x in att] == [(0, "2", 2, 1), (1, "3", 3, 1), (1, "contre", 0, 1), (0, "lf", 1, 2), (1, "dunk", 2, 3), (0, "3", 3, 5)]
    assert att[-1]["ecoule"] == 4 * 600 + 60                                 # prolongation de 5 minutes
    assert V.verifier_points(att, a, b) == [6, 5]
    # le PlayByPlay brut : prolongations comptées, numéros de maillot lus
    brut = {"FirstQuarter": [{"MARKERTIME": "09:34", "CODETEAM": "PAR", "PLAYER_ID": "P011981 ", "PLAYTYPE": "2FGM", "POINTS_A": 2, "POINTS_B": 0, "DORSAL": "7"}],
            "ExtraTime": [{"MARKERTIME": "04:00", "CODETEAM": "PAR", "PLAYER_ID": "P011981", "PLAYTYPE": "3FGM", "DORSAL": "7"},
                          {"MARKERTIME": "00:00", "PLAYTYPE": "EP"}, {"MARKERTIME": "03:00", "CODETEAM": "PAR", "PLAYER_ID": "P011981", "PLAYTYPE": "FTM"}]}
    P = V.reduire_euroleague(brut)
    assert P["numeros"] == {"P011981": "7"} and [e[0] for e in P["L"]] == [1, 5, 5, 6]


def test_somme_des_points_egale_la_feuille_finale(tmp_path):
    m, S = preparer(tmp_path)
    for k in (0, 1):
        assert sum(a["pts"] for a in S["attaques"] if a["qui"] == k) == S["stats"][k]["pts"] == S["points"][k]
    assert S["attaques"][-1]["cumul"] == S["points"] == [9, 14]
    # un jeu par jeu incomplet : pas de duel (et le message ne cite ni nom ni chiffre de joueur)
    with pytest.raises(V.ErreurDuel) as e:
        preparer(tmp_path, m=match(pts_don=16))
    assert "incomplet" in str(e.value) and not re.search(r"\d|Don|Ball", str(e.value))


# ------------------------------------------------------------------ 2. choix des joueurs, projection publiée
def test_choix_par_defaut_et_demandes():
    m = match()
    a, b = V.choix_defaut(m)
    assert (a["id"], b["id"]) == ("N:" + BALL, "N:" + DON)                     # 9 points chacun à domicile : 36 min contre 30
    assert V.choix_defaut(match(pts_ball=8))[0]["id"] == "N:901"                # le meilleur marqueur d'abord
    # égalité de points : le plus de minutes
    m3 = match(pts_don=11)
    assert V.choix_defaut(m3)[1]["id"] == "N:" + DON                          # 11 points chacun, 38 min contre 30
    assert V.choisir_joueurs(m, "N:" + BALL, "")[0]["id"] == "N:" + BALL
    assert V.choisir_joueurs(m, "doncic")[1]["id"] == "N:" + DON              # sans accent ni casse
    assert V.choisir_joueurs(m, DON, BALL)[0]["id"] == "N:" + BALL            # gauche = domicile
    with pytest.raises(V.ErreurDuel):
        V.choisir_joueurs(m, "N:" + DON, "N:913")                              # deux joueurs de la même équipe
    with pytest.raises(V.ErreurDuel):
        V.choisir_joueurs(m, "N:000")
    assert V.cle_joueur("E:P003469") == V.cle_joueur("P003469") == V.cle_joueur("003469") == "3469"


def test_projection_publiee():
    m = match()
    don = {"id": "N:" + DON, "nom": "Luka Dončić"}
    assert V.projection_publiee(suivi(), m, don) == 31.5
    assert V.projection_publiee(suivi(resume=True), m, don) == 31.5
    assert V.projection_publiee(suivi(apres_debut=True), m, don) is None       # figée après le début : rien
    assert V.projection_publiee({}, m, don) is None
    assert V.projection_publiee(suivi(), m, {"id": "N:913", "nom": "Joueur Trois"}) is None


# ------------------------------------------------------------------ 3. textes, garde-fou, brouillon X
def test_garde_fou_des_textes():
    for t in ("La cote de Dončić", "62 % pour Ball", "Une value", "Mise 10 €", "Le kamehameha de Ball", "Aura Super Saiyan",
              "Ouvre un pari", "Le marché"):
        assert V.mots_refuses(t), t
    assert V.mots_refuses("Dončić 42 – 28 Ball. L'algo attendait 31,5 et 24,5. Qui t'a le plus impressionné ?") == []
    with pytest.raises(V.ErreurDuel):
        V.garde_fou(["ok", "50 %"])


def test_scenario_textes_et_brouillon(tmp_path):
    m, S = preparer(tmp_path, m=match(pts_don=14, pts_ball=9))
    S2 = dict(S)
    S2.update({"noms": ["Ball", "Dončić"], "points": [28, 42], "attendu": [24.5, 31.5], "gagnant": 1})
    post, rep = V.brouillon_x(S2)
    assert post == "🥊 Dončić 42 – 28 Ball. L'algo attendait 31,5 et 24,5. Qui t'a le plus impressionné ?"
    assert "https://gamesetalgo.com/" in rep and "http" not in post
    S2["attendu"] = [None, 31.5]
    assert "L'algo attendait 31,5 pour Dončić." in V.brouillon_x(S2)[0]
    S2["attendu"] = [None, None]
    assert "attendait" not in V.brouillon_x(S2)[0]
    # le scénario : accroche, K.O., stats, projections ; aucun mot refusé
    assert S["accroche"] == "Dončić vs Ball : qui a gagné le duel ?" and S["gagnant"] == 1
    T = S["textes"]
    assert T["ko"] == "K.O." and T["gagne"] == "DONČIĆ REMPORTE LE DUEL" and T["stats_1"] == "14 PTS · 9 REB · 11 PASSES"
    assert T["attendu_1"] == "L'algo attendait 31,5 pts" and T["attendu_0"] == "L'algo attendait 24,5 pts"
    assert T["fin_1"] == "gamesetalgo.com"
    assert all(not V.mots_refuses(t) for t in list(T.values()) + S["brouillon"])
    assert S["numeros"] == ["1", "77"] and S["equipes"] == ["Timberwolves", "Lakers"]
    # sans projection publiée (figée après le début) : rien d'affiché
    m, S3 = preparer(tmp_path, su=suivi(apres_debut=True))
    assert S3["attendu"] == [None, None] and S3["textes"]["attendu_0"] == "" and "attendait" not in S3["brouillon"][0]


def test_egalite_double_ko(tmp_path):
    P = V.reduire_espn(resume_espn())
    m = match()
    a, b = V.choix_defaut(m)
    att = V.attaques(V.evenements(P), a, b, "N")
    S = V.scenario(m, dict(a, pts=10), dict(b, pts=10), att, [None, None], V.couleurs_duel(m))
    assert S["gagnant"] is None and S["textes"]["ko"] == "DOUBLE K.O." and S["textes"]["gagne"] == "ÉGALITÉ PARFAITE"


# ------------------------------------------------------------------ 4. montage : rounds, ralenti, durée, scènes
def test_montage(tmp_path, monkeypatch):
    m, S = preparer(tmp_path)
    # 1093 (19/12/2026, Lucas : « des super-pouvoirs sur une série de points ») : la plus grosse série (7-0, aucune de 8)
    # a son SUPER TIR sur son dernier panier, qui prend le temps du ralenti (plus de ralenti) ; le ralenti de 1084 est
    # vérifié ensuite, super tir coupé (V.SUPER_TIR_1093)
    assert S["ralenti"] is None and [(x["qui"], x["serie"]) for x in S["supers"]] == [(1, 7)]
    su = S["supers"][0]
    assert all(a["qui"] == 1 for a in S["attaques"][su["debut"]:su["i"] + 1] if a["pts"] > 0) and S["attaques"][su["i"]].get("super")
    monkeypatch.setattr(V, "SUPER_TIR_1093", False)
    m, S = preparer(tmp_path)
    assert [r["q"] for r in S["rounds"]] == [1, 2, 3, 4]
    assert V.DUREE_MIN <= S["duree"] <= V.DUREE_MAX
    t = [a["t"] for a in S["attaques"]]
    assert t == sorted(t) and all(r["t0"] < r["t_combat"] <= r["t_fin"] < r["t1"] for r in S["rounds"])
    # la plus grosse série : Dončić, dunk + 3 + 2 au 4e quart-temps (7-0) ; le ralenti rejoue son 3 points
    ral = S["ralenti"]
    assert ral["serie"] == 7 and ral["qui"] == 1 and S["attaques"][ral["i"]]["genre"] == "3" and S["textes"]["serie"] == "SÉRIE 7-0 · DONČIĆ"
    assert all(not (ral["t0"] < a["t"] < ral["t1"]) for a in S["attaques"])     # rien ne se joue pendant le ralenti
    # le score de chaque round = cumul réel à la fin du quart-temps
    assert [r["score"] for r in S["rounds"]] == [[3, 4], [5, 4], [6, 7], [9, 14]]
    # les scènes encodées : contiguës, toute la durée, 30 images/s
    sc = V.scenes(S)
    assert sc[0][1] == 0 and sc[-1][2] == round(S["duree"] * 30) and all(x[2] == y[1] for x, y in zip(sc, sc[1:]))
    assert [x[0] for x in sc] == ["intro", "round1", "round2", "round3", "round4", "ko", "carte", "fin"]
    # prolongation : un 5e round
    att = [dict(S["attaques"][0], q=5, reste=100.0)]
    M = V.montage(att, 5, 1)
    assert len(M["rounds"]) == 5 and M["rounds"][4]["q"] == 5


def test_couleurs_aplat_et_neon():
    C = V.couleurs_duel(match(), V.reduire_espn(resume_espn()))
    assert C[0]["aplat"] == "#0C2340" and C[1]["aplat"] == "#552583"
    assert all(re.fullmatch(r"#[0-9A-F]{6}", c[k]) for c in C for k in ("aplat", "neon", "accent"))
    E = V.couleurs_duel({"comp": "E", "dom": {"code": "PAR"}, "ext": {"code": "BAS"}})
    assert E[0]["neon"] != E[1]["neon"]


# ------------------------------------------------------------------ 5. hors ligne, journal sans nom ni chiffre
def test_hors_ligne_et_journal(tmp_path, monkeypatch, capsys):
    m = match(pts_don=14, pts_ball=9)
    (tmp_path / "nba.json").write_text(json.dumps({"matchs": [m]}), encoding="utf-8")
    (tmp_path / "nba_suivi.json").write_text(json.dumps(suivi()), encoding="utf-8")
    (tmp_path / "resume.json").write_text(json.dumps(resume_espn()), encoding="utf-8")
    vus = []
    monkeypatch.setattr(V, "rendre", lambda S, sortie, nom, apercu=None, son=True, **k: vus.append((nom, S["taille"])) or None)
    sortie = tmp_path / "videos"
    code = V.main(["--nba", str(tmp_path / "nba.json"), "--source", str(tmp_path / "x.json"), "--suivi-nba", str(tmp_path / "nba_suivi.json"),
                   "--suivi", str(tmp_path / "y.json"), "--pbp", str(tmp_path / "resume.json"), "--hors-ligne", "--sortie", str(sortie)])
    out = capsys.readouterr().out
    assert code == 0 and vus == [(f"duel_{MID}", [1080, 1920]), (f"duel_{MID}_x", [1080, 1350])]
    assert not re.search(r"Don|Ball|Lakers|Timberwolves|31,5|24,5|14 – 9", out), out
    b = json.loads((sortie / f"duel_{MID}_brouillon.json").read_text(encoding="utf-8"))
    assert b["post"].startswith("🥊 Dončić 14 – 9 Ball.")
    vus.clear()
    assert V.main(["--nba", str(tmp_path / "nba.json"), "--pbp", str(tmp_path / "resume.json"), "--hors-ligne", "--sortie", str(sortie), "--sans-x",
                   "--suivi-nba", str(tmp_path / "nba_suivi.json")]) == 0
    assert [v[0] for v in vus] == [f"duel_{MID}"]
    # sans jeu par jeu (ni fichier, ni réseau, ni dépôt pour ce match) : erreur sans nom
    code = V.main(["--nba", str(tmp_path / "nba.json"), "--match", MID, "--sortie", str(sortie), "--source", str(tmp_path / "x.json")])
    out = capsys.readouterr().out
    assert code == 1 and "::error::duel impossible" in out and not re.search(r"Don|Ball", out)
    # un match pas terminé : pas de duel
    m2 = dict(m, statut="a_venir")
    (tmp_path / "nba2.json").write_text(json.dumps({"matchs": [m2]}), encoding="utf-8")
    assert V.main(["--nba", str(tmp_path / "nba2.json"), "--match", MID, "--pbp", str(tmp_path / "resume.json"), "--sortie", str(sortie)]) == 1


def test_brouillon_telegram_sans_jeton(tmp_path, monkeypatch, capsys):
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"post": "🥊 Dončić 42 – 28 Ball.", "reponse": "lien"}), encoding="utf-8")
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert V.main(["--envoyer-brouillon", str(f)]) == 1
    out = capsys.readouterr().out
    assert "Dončić" not in out and "42" not in out                               # jamais le texte dans le journal
    f.write_text(json.dumps({"post": "Dončić à 62 %", "reponse": "x"}), encoding="utf-8")
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "c")
    assert V.main(["--envoyer-brouillon", str(f)]) == 1 and "garde-fou" in capsys.readouterr().out


# ------------------------------------------------------------------ 6. scène, workflow, worker, page
def test_scene_originale():
    low = SCENE.lower()
    for mot in V.INTERDITS_OEUVRES + ("<img", "http://", "https://", "nba.com", "espn", "super sai"):
        assert mot not in low, mot
    assert "window.charger = async" in SCENE and "window.image = (t" in SCENE
    assert "url(../algo/polices/" in SCENE and "Math.random" not in SCENE        # aucun tirage au sort
    assert not re.search(r"\d\s*%", re.sub(r"<!--.*?-->", "", SCENE, flags=re.S))
    for p in ("basket/video_duel.py", "basket/video_duel_scene.html"):
        assert "1084" in open(os.path.join(R, p), encoding="utf-8").read()


def test_workflow():
    assert re.search(r"^name: [^\n]*$", WF, re.M)
    for ligne in WF.splitlines():
        mm = re.match(r"\s*(?:-\s+)?name:\s*(.*?)(?:\s+#.*)?$", ligne)
        if mm:
            assert ": " not in mm.group(1), ligne
    for k in ("match:", "joueur1:", "joueur2:", "workflow_dispatch:"):
        assert k in WF
    assert "python scripts/discret.py -- python basket/video_duel.py --coffre" in WF
    assert "python basket/video_duel.py --envoyer-brouillon" in WF and "-o /dev/null" in WF
    assert "upload-artifact" not in WF and "GITHUB_OUTPUT" not in WF and "git push" not in WF
    assert not re.search(r"echo[^\n]*\$(J1|J2|MATCH)", WF)                       # rien du joueur dans le journal
    sparse = re.search(r"sparse-checkout: \|\n((?:\s+/.*\n)+)", WF).group(1)
    for f in ("basket/video_duel.py", "basket/video_duel_scene.html", "basket/video_basket.py", "basket/post_offerts.py",
              "basket/nba/collecte_pbp_nba.py", "basket/nba/collecte_nba.py", "basket/collecte_pbp.py", "basket/collecte.py",
              "basket/pages_basket.py", "scripts/seo_qualite.py", "scripts/discret.py", "scripts/r2_io.py", "scripts/textes_x_video.py",
              "scripts/installer_video.sh", "algo/polices/"):
        assert "/" + f in sparse, f
        assert os.path.exists(os.path.join(R, f)), f
    for s in ("TELEGRAM_TOKEN", "R2_ACCESS_KEY_ID"):
        assert "${{ secrets." + s + " }}" in WF


def test_worker_route_et_deploiement():
    assert "if (url.pathname === VIDEO_DUEL) return videoDuel(req, env);" in WORKER
    sec = WORKER[WORKER.index("export async function videoDuel("):WORKER.index("// 18/12/2026 (paquet 1073")]
    for bout in ("memeOrigine(req)", "accesAdmin(req, env)", "env.GH_TOKEN", "basket_duel.yml/dispatches", "VIDEO_BASKET_MATCH.test(id)", "ECART_VIDEO_DUEL_MS"):
        assert bout in sec, bout
    dep = open(os.path.join(R, ".github", "workflows", "deploy_algo.yml"), encoding="utf-8").read()
    assert "workers/algo/test_video_duel_1084.mjs" in dep
    mjs = open(os.path.join(R, "workers", "algo", "test_video_duel_1084.mjs"), encoding="utf-8").read()
    assert "from './worker.js'" in mjs and "readFileSync" not in mjs and "new URL(" not in mjs


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_worker_mjs():
    r = subprocess.run([NODE, "--test", os.path.join(R, "workers", "algo", "test_video_duel_1084.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


HARNAIS = r"""
import fs from 'node:fs';
// horloge FIXÉE (19/12/2026, 12 h à Paris) : le test ne dépend pas de l'heure à laquelle il tourne
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const [, , page] = process.argv;
const html = fs.readFileSync(page, 'utf8');
const bloc = html.slice(html.indexOf('/* 1084 : le bouton'), html.indexOf('/* 1084-fin */'));
const ecoute = [];
const document = { addEventListener: (t, f) => ecoute.push([t, f]) };
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const demandes = [];
const fetch = (u, o) => { demandes.push([u, o && o.body]); return Promise.resolve({ json: () => Promise.resolve({ ok: true, message: 'Duel lancé.' }) }); };
let rendus = 0; const rend = () => { rendus++; };
const sortie = {};
for (const ADMIN of [true, false]) {
  const f = new Function('ADMIN', 'document', 'esc', 'fetch', 'rend', bloc + '; return {duelBouton1084, DUEL};');
  const o = f(ADMIN, document, esc, fetch, rend);
  sortie[ADMIN ? 'admin' : 'public'] = {
    fini: o.duelBouton1084({ id: 'N2026_401999901', statut: 'termine' }),
    avenir: o.duelBouton1084({ id: 'N2026_401999902', statut: 'a_venir' }),
  };
}
// le clic (administrateur) : POST /video/duel avec l'identifiant
const [, clic] = ecoute[0];
clic({ target: { closest: () => ({ dataset: { duel: 'N2026_401999901' } }) } });
await new Promise(r => setTimeout(r, 10));
sortie.demandes = demandes; sortie.rendus = rendus;
// un non-admin qui clique (bouton forgé) : rien ne part
const [, clic2] = ecoute[1];
clic2({ target: { closest: () => ({ dataset: { duel: 'N2026_401999901' } }) } });
await new Promise(r => setTimeout(r, 10));
sortie.n_apres_public = demandes.length;
console.log(JSON.stringify(sortie));
"""


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_bouton_duel_admin_seulement(tmp_path):
    assert "${vidBouton('match', m.id)}${duelBouton1084(m)}</div>" in PAGE
    (tmp_path / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(tmp_path / "h.mjs"), os.path.join(R, "algo", "basket.html")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout.strip().splitlines()[-1])
    assert 'data-duel="N2026_401999901"' in o["admin"]["fini"] and "🥊 Duel" in o["admin"]["fini"]
    assert o["admin"]["avenir"] == "" and o["public"]["fini"] == "" and o["public"]["avenir"] == ""
    assert o["demandes"] == [["/video/duel", json.dumps({"id": "N2026_401999901"}, separators=(",", ":"))]] and o["rendus"] >= 2
    assert o["n_apres_public"] == 1
    bloc = PAGE[PAGE.index("/* 1084 : le bouton"):PAGE.index("/* 1084-fin */")]
    for motif in (r"\bcotes?\b", r"\bodds\b", r"\bvalue\b", r"pinnacle", r"march[ée]", r"\bparis?\b", r"\bbet"):
        assert not re.search(motif, bloc, re.I), motif
