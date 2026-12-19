# -*- coding: utf-8 -*-
"""Paquet 1087 (19/12/2026, Lucas : « un réel duel », « que tu puisses choisir par rapport aux stats les bons duels », puis
l'EuroLeague « et le reste des matchs ») — basket/choix_duel.py (le duel de la soirée, choisi d'après les données),
basket/video_duel_court.py (la version courte 15-20 s), l'Europe (PlayByPlay officiel, couleurs des clubs, projections
publiées), le mode auto du workflow basket_duel.yml, le déclenchement par le worker et le choix des joueurs sur la fiche
admin.

Tout est isolé : jeu par jeu fabriqué ici (formes du résumé ESPN et du PlayByPlay officiel), aucun réseau (urlopen
remplacé par une erreur), coffre factice, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de
yaml/PIL/sklearn/scipy, aucun navigateur (le rendu est remplacé) ; harnais node à HORLOGE FIXÉE."""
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import choix_duel as CD  # noqa: E402
import video_duel_court as VC  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match NBA fabriqué du test 1084)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense du test 1086)

NODE = shutil.which("node")
WF = open(os.path.join(R, ".github", "workflows", "basket_duel.yml"), encoding="utf-8").read()
WORKER = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
PAGE = open(os.path.join(R, "algo", "basket.html"), encoding="utf-8").read()
DEPLOY = open(os.path.join(R, ".github", "workflows", "deploy_algo.yml"), encoding="utf-8").read()


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


# ------------------------------------------------------------------ données européennes fabriquées (format officiel)
KAR, PAP, DEL, OKA = "P900001", "P900002", "P900011", "P900012"
NOMS = {KAR: ("KARRAS, NIKOS", "7"), PAP: ("PAPPAS, ARIS", "14"), DEL: ("DELGADO, MARCOS", "10"), OKA: ("OKAFOR, DAVID", "23")}
CAMP = {KAR: "OLY", PAP: "OLY", DEL: "MAD", OKA: "MAD"}
CLES = {1: "FirstQuarter", 2: "SecondQuarter", 3: "ThirdQuarter", 4: "ForthQuarter", 5: "ExtraTime"}
# (q, chrono, joueur, PLAYTYPE, PLAYINFO) — Delgado mène longtemps, Karras finit fort et marque le panier de la victoire
JEU = [(1, "09:30", DEL, "2FGM", "Two Pointer"), (1, "08:40", DEL, "3FGM", "Three Pointer"), (1, "07:10", KAR, "2FGM", "Two Pointer"),
       (1, "05:00", OKA, "DUNK", "Dunk"), (1, "03:00", PAP, "2FGM", "Two Pointer"),
       (2, "09:58", KAR, "AG", "Shot Rejected"), (2, "09:58", DEL, "FV", "Block"), (2, "08:00", DEL, "2FGM", "Dunk"),
       (2, "06:00", OKA, "LAYUPMD", "Layup Made"), (2, "04:00", KAR, "FTM", "Free Throw In"), (2, "04:00", KAR, "FTM", "Free Throw In"),
       (2, "02:00", PAP, "3FGM", "Three Pointer"), (3, "08:00", DEL, "3FGM", "Three Pointer"), (3, "06:30", OKA, "3FGM", "Three Pointer"),
       (3, "05:00", PAP, "3FGM", "Three Pointer"), (3, "02:00", KAR, "2FGM", "Two Pointer"),
       (4, "08:00", KAR, "3FGM", "Three Pointer"), (4, "06:00", OKA, "2FGM", "Two Pointer"), (4, "04:30", KAR, "2FGM", "Dunk"),
       (4, "03:15", DEL, "FTM", "Free Throw In"), (4, "01:12", KAR, "3FGM", "Three Pointer"), (4, "00:40", DEL, "2FGM", "Two Pointer"),
       (4, "00:22", KAR, "2FGM", "Two Pointer"), (4, "00:05", PAP, "FTM", "Free Throw In")]
PTS = {"2FGM": 2, "3FGM": 3, "FTM": 1, "DUNK": 2, "LAYUPMD": 2}


def pbp_officiel(jeu=JEU):
    P, sc = {CLES[q]: [] for q in range(1, 5)}, {"OLY": 0, "MAD": 0}
    for q, c, pid, ty, info in jeu:
        a = b = None
        if ty in PTS:
            sc[CAMP[pid]] += PTS[ty]
            a, b = sc["OLY"], sc["MAD"]
        P[CLES[q]].append({"TYPE": 1, "CODETEAM": CAMP[pid] + "   ", "PLAYER_ID": pid + "   ", "PLAYTYPE": ty, "PLAYER": NOMS[pid][0],
                           "DORSAL": NOMS[pid][1], "MARKERTIME": c, "POINTS_A": a, "POINTS_B": b, "PLAYINFO": info})
    P["ExtraTime"] = []
    return P, sc


def points(pid, jeu=JEU):
    return sum(PTS.get(ty, 0) for _, _, p, ty, _ in jeu if p == pid)


def r18(mn, pts):
    return [mn, pts, 0, 0, 0, 0, 0, 0, 0, 3, 3, 2, 0, 0, 0, 0, 0, 0]


def match_europe(faux=None, mid="E2026_999", debut="2026-12-18T19:00:00Z"):
    """Le match du site (feuille finale) ; faux = {joueur: points} pour fabriquer une feuille qui ne colle pas."""
    _, sc = pbp_officiel()
    faux = faux or {}
    J = lambda pid, mn, moy: {"id": "E:" + pid, "nom": NOMS[pid][0], "r": r18(mn, faux.get(pid, points(pid))),  # noqa: E731
                              "s": {"points": [moy, moy * 0.6, moy * 1.4, 1]}}
    return {"id": mid, "comp": "E", "debut": debut, "statut": "termine", "pd": sc["OLY"], "pe": sc["MAD"],
            "dom": {"code": "OLY", "nom": "OLYMPIACOS PIRAEUS", "usuel": "Olympiacos"},
            "ext": {"code": "MAD", "nom": "REAL MADRID", "usuel": "Real Madrid"},
            "joueurs": {"dom": [J(KAR, 34, 20.0), J(PAP, 25, 9.0)], "ext": [J(DEL, 33, 18.0), J(OKA, 27, 10.0)]}}


def suivi_europe(mid="E2026_999"):
    return {mid: {"comp": "E", "debut": "2026-12-18T19:00:00Z", "fige_le": "2026-12-18T18:30:00Z",
                  "joueurs": {"E:" + KAR: {"points": [12.5, 7, 19], "nom": NOMS[KAR][0]}, "E:" + DEL: {"points": [15.0, 9, 22], "nom": NOMS[DEL][0]}}}}


def lire_fixe(P):
    return lambda m: V.reduire_euroleague(P)


# ------------------------------------------------------------------ 1. la note : poids explicites, explication
def faits(**k):
    c = {"pts": [28, 42], "gagnant": 1, "total": 70, "max": 42, "qui_max": 1, "ecarts_proj": [3.5, 10.5], "proj": [24.5, 31.5],
         "ecart_duel": 14, "mene_perdant": 0.0, "serie": {"qui": 1, "pts": 11},
         "decisif_match": {"qui": 1, "q": 4, "reste": 195, "chrono": "3:15"}, "decisif_duel": {"qui": 1, "q": 4, "reste": 195.0, "chrono": "3:15"},
         "ecart_match": 3, "prolongation": False, "moyennes": [20.0, 30.0], "garbage": 0, "part_garbage": 0.0}
    c.update(k)
    return c


def test_note_poids_explicites():
    note, d = CD.noter(faits())
    assert d == {"total": 35.0, "gros": 12.0, "inattendu": 10.5, "serre": 0.0, "renverse": 0.0, "serie": 3.6, "decisif": 10.0,
                 "match": 6.0, "notoriete": 10.0, "sens_unique": 0.0, "garbage": 0.0}
    assert note == 87.1
    # paliers : 50+ points, inattendu plafonné à 15, série plafonnée à 8
    assert CD.noter(faits(max=51, ecarts_proj=[None, 22.0], serie={"qui": 1, "pts": 30}))[1]["gros"] == 18.0
    d2 = CD.noter(faits(ecarts_proj=[None, 22.0], serie={"qui": 1, "pts": 30}))[1]
    assert d2["inattendu"] == 15.0 and d2["serie"] == 8.0
    assert CD.noter(faits(ecarts_proj=[None, None]))[1]["inattendu"] == 0.0                  # sans projection publiée : rien
    assert CD.noter(faits(ecarts_proj=[-6.0, -2.0]))[1]["inattendu"] == 0.0                  # en dessous : rien
    # duel serré OU renversement (le plus fort des deux, jamais les deux)
    d3 = CD.noter(faits(ecart_duel=2, mene_perdant=0.2))[1]
    assert (d3["serre"], d3["renverse"]) == (6.0, 0.0)
    d3b = CD.noter(faits(ecart_duel=2, mene_perdant=0.6))[1]
    assert (d3b["serre"], d3b["renverse"]) == (0.0, 8.0)                                     # 8 > 6 : le renversement
    d4 = CD.noter(faits(ecart_duel=7, mene_perdant=0.6))[1]
    assert (d4["serre"], d4["renverse"]) == (0.0, 8.0)
    assert CD.noter(faits(ecart_duel=12, mene_perdant=0.4))[1]["renverse"] == 4.0
    # décisif : du match au 4e (10), sinon du duel au 4e (6), sinon rien
    assert CD.noter(faits(decisif_match=None))[1]["decisif"] == 6.0
    assert CD.noter(faits(decisif_match=None, decisif_duel={"qui": 1, "q": 3, "reste": 10, "chrono": "0:10"}))[1]["decisif"] == 0.0
    assert CD.noter(faits(decisif_match={"qui": 0, "q": 5, "reste": 40, "chrono": "0:40"}))[1]["decisif"] == 10.0
    # match serré, prolongation ; pénalités : sens unique, garbage time
    assert CD.noter(faits(ecart_match=8, prolongation=True))[1]["match"] == 7.0
    d5 = CD.noter(faits(ecart_match=25, part_garbage=0.5))[1]
    assert d5["match"] == 0.0 and d5["sens_unique"] == -10.0 and d5["garbage"] == -10.0
    assert CD.noter(faits(ecart_match=16))[1]["sens_unique"] == -5.0
    assert CD.POIDS["total"] == 0.5 and CD.POIDS["notoriete"] == 0.2


def test_explication_en_une_phrase():
    c = faits()
    note, d = CD.noter(c)
    p = CD.pourquoi(c, d, ["Ball", "Dončić"])
    assert p == "Pourquoi ce duel : 42 points de Dončić, 10,5 au-dessus de sa projection, décisif à 3:15 du 4e."
    assert V.mots_refuses(p) == [] and "%" not in p
    # le panier de la victoire n'est pas celui du duel : « panier de la victoire » ; un autre joueur est nommé
    c2 = faits(decisif_match={"qui": 0, "q": 4, "reste": 22, "chrono": "0:22"}, max=31, pts=[31, 27], qui_max=0, total=58,
               ecarts_proj=[6.5, 5.0], ecart_duel=4, mene_perdant=0.7, gagnant=0, serie={"qui": 1, "pts": 7})
    p2 = CD.pourquoi(c2, CD.noter(c2)[1], ["Karras", "Delgado"])
    assert p2.startswith("Pourquoi ce duel : ") and p2.endswith(".")
    assert "panier de la victoire" in p2 and "Karras" in p2 and "décisif à" not in p2
    # prolongation : « de la prolongation »
    c3 = faits(decisif_match={"qui": 1, "q": 5, "reste": 62, "chrono": "1:02"}, decisif_duel={"qui": 1, "q": 5, "reste": 62.0, "chrono": "1:02"})
    assert "décisif à 1:02 de la prolongation" in CD.pourquoi(c3, CD.noter(c3)[1], ["Ball", "Dončić"])
    # au plus 3 morceaux
    assert CD.pourquoi(c, d, ["Ball", "Dončić"]).count(", ") == 2


# ------------------------------------------------------------------ 2. le choix réel, le garde-fou
def test_choix_nba_et_criteres(tmp_path):
    f = tmp_path / "resume.json"
    f.write_text(json.dumps(T84.resume_espn()), encoding="utf-8")
    m = T84.match()
    docs = [{}, {"matchs": [m]}]
    lire = lambda x: V.lire_pbp(x, str(f), False)                                          # noqa: E731
    choix, n, ecartes = CD.choisir(docs, {"N": T84.suivi()}, "nba", "2026-12-19", lire_pbp=lire)
    assert (choix["joueur1"], choix["joueur2"]) == ("N:" + T84.BALL, "N:" + T84.DON)
    assert n == 1 and ecartes == 3                                                          # les autres feuilles ne collent pas au jeu par jeu
    c = choix["criteres"]
    assert c["pts"] == [9, 14] and c["proj"] == [24.5, 31.5] and c["serie"] == {"qui": 1, "pts": 7}
    assert choix["pourquoi"].startswith("Pourquoi ce duel : ") and V.mots_refuses(choix["pourquoi"]) == []
    assert choix["zone"] == "nba" and choix["soiree"] == "2026-12-19" and choix["classement"][0]["note"] == choix["note"]
    # un seul match (fiche admin), avec un joueur imposé : ses duels seulement
    ch2, _, _ = CD.choisir(docs, {"N": T84.suivi()}, mid=T84.MID, j1="ball", lire_pbp=lire)
    assert ch2["joueur1"] == "N:" + T84.BALL and ch2["zone"] is None
    with pytest.raises(CD.ErreurChoix):
        CD.choisir(docs, {"N": {}}, "nba", "2026-12-18", lire_pbp=lire)                     # pas de match cette soirée


def test_garde_fou_duel_suivant():
    P, _ = pbp_officiel()
    # la feuille de Karras ne colle pas au jeu par jeu : ses duels sont écartés, on passe au suivant
    m = match_europe(faux={KAR: points(KAR) + 2})
    choix, n, ecartes = CD.choisir([{"matchs": [m]}, {}], {"E": suivi_europe()}, "europe", "2026-12-18", lire_pbp=lire_fixe(P))
    assert ecartes == 2 and n == 2
    assert "E:" + KAR not in (choix["joueur1"], choix["joueur2"]) and choix["joueur1"] == "E:" + PAP
    for x in choix["classement"]:
        assert "E:" + KAR not in (x["joueur1"], x["joueur2"])
    # aucune feuille juste : aucun duel (message sans nom ni chiffre)
    m2 = match_europe(faux={KAR: 1, PAP: 1})
    with pytest.raises(CD.ErreurChoix) as e:
        CD.choisir([{"matchs": [m2]}, {}], {}, "europe", "2026-12-18", lire_pbp=lire_fixe(P))
    assert not re.search(r"\d|Karras|Pappas", str(e.value))
    # pas de jeu par jeu : aucun duel
    with pytest.raises(CD.ErreurChoix):
        CD.choisir([{"matchs": [match_europe()]}, {}], {}, "europe", "2026-12-18", lire_pbp=lambda x: None)


def test_soiree_heure_de_paris():
    import datetime as dt
    u = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))                     # noqa: E731
    assert CD.soiree_courante("nba", u("2026-12-19T07:31:00Z")) == "2026-12-19"
    assert CD.soiree_courante("europe", u("2026-12-18T22:31:00Z")) == "2026-12-18"
    assert CD.soiree_courante("europe", u("2026-12-19T00:31:00Z")) == "2026-12-18"           # 1 h 31 : encore la soirée du 18
    assert CD.heure_paris(u("2026-07-01T10:00:00Z")).hour == 12 and CD.heure_paris(u("2026-12-01T10:00:00Z")).hour == 11
    assert CD.heure_paris(u("2026-03-29T00:59:00Z")).hour == 1 and CD.heure_paris(u("2026-03-29T01:00:00Z")).hour == 3
    nba = {"comp": "N", "debut": "2026-12-19T01:00:00Z"}
    assert CD.de_la_soiree(nba, "nba", "2026-12-19") and not CD.de_la_soiree(nba, "nba", "2026-12-18")
    assert not CD.de_la_soiree(nba, "europe", "2026-12-19")
    eu = {"comp": "U", "debut": "2026-12-18T19:00:00Z"}
    assert CD.de_la_soiree(eu, "europe", "2026-12-18") and not CD.de_la_soiree(eu, "nba", "2026-12-19")
    assert not CD.de_la_soiree({"comp": "L", "debut": "2026-12-18T19:00:00Z"}, "europe", "2026-12-18")


# ------------------------------------------------------------------ 3. une fois par soirée et par compétition
class Coffre:
    def __init__(self, d=None):
        self.d = dict(d or {})

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v):
        self.d[k] = v


def test_une_fois_par_soiree(tmp_path, monkeypatch, capsys):
    P, _ = pbp_officiel()
    (tmp_path / "E2026_999.json").write_text(json.dumps(P), encoding="utf-8")
    cf = Coffre()
    monkeypatch.setattr(CD, "_coffre", lambda: cf)
    monkeypatch.setattr(V, "lire_coffre", lambda: {"site/algo/basket.json": {"matchs": [match_europe()]}, "site/algo/nba.json": {},
                                                   "site/algo/basket_suivi.json": suivi_europe(), "site/algo/nba_suivi.json": {}})
    sortie = tmp_path / "videos"
    arg = ["--coffre", "--auto", "europe", "--maintenant", "2026-12-18T22:31:00Z", "--pbp-dossier", str(tmp_path), "--sortie", str(sortie)]
    assert CD.main(arg) == 0
    f = sortie / "duel_choix.json"
    choix = json.loads(f.read_text(encoding="utf-8"))
    assert choix["zone"] == "europe" and choix["soiree"] == "2026-12-18" and choix["match"] == "E2026_999"
    out = capsys.readouterr().out
    assert "Duel choisi : match E2026_999" in out and not re.search(r"Karras|Delgado|Pappas|Okafor|KARRAS|DELGADO", out)
    assert not re.search(r"\b(1[0-9]|2[0-9]|3[0-9])\b", out.replace("E2026_999", ""))     # aucun total de joueur
    # après l'envoi : la soirée est notée ; une seconde demande ne choisit rien
    assert CD.main(["--coffre", "--marquer", str(f)]) == 0
    assert json.loads(cf.d[CD.ETAT_ENVOYE])["europe"] == {"soiree": "2026-12-18", "match": "E2026_999"}
    f.unlink()
    capsys.readouterr()
    assert CD.main(arg) == 0 and not f.exists()
    assert "déjà envoyé" in capsys.readouterr().out
    # la NBA a son propre état ; un autre soir européen repart
    assert not CD.deja_envoye(json.loads(cf.d[CD.ETAT_ENVOYE]), "nba", "2026-12-19")
    assert not CD.deja_envoye(json.loads(cf.d[CD.ETAT_ENVOYE]), "europe", "2026-12-19")
    # un duel manuel (sans zone) ne note rien
    (tmp_path / "manuel.json").write_text(json.dumps({"match": "E2026_999", "zone": None}), encoding="utf-8")
    avant = dict(cf.d)
    assert CD.main(["--coffre", "--marquer", str(tmp_path / "manuel.json")]) == 0 and cf.d == avant
    # aucune soirée : un avertissement, pas d'erreur, pas de fichier
    assert CD.main(arg[:4] + ["2026-12-20T22:31:00Z"] + arg[5:]) == 0 and not f.exists()


# ------------------------------------------------------------------ 4. la version courte : les bons coups, 15-20 s
def verifier_court(S):
    att = S["attaques"]
    plan = VC.plan_court(S)
    coups = plan["coups"]
    assert 1 <= len(coups) <= 3 and len({i for i, _ in coups}) == len(coups)
    assert [i for i, _ in coups] == sorted(i for i, _ in coups)                              # dans l'ordre du match
    roles = dict((r, i) for i, r in coups)
    dec = V.coup_decisif(att, S["gagnant"])
    if dec is not None:
        assert roles["decisif"] == dec                                                     # le panier décisif
    gros = [i for i, a in enumerate(att) if a["genre"] in ("3", "dunk") and i != dec]
    sup = S.get("supers") or []
    if sup:                                                     # 1093 : le plus gros super tir prend la place 2
        su = max(sup, key=lambda x: (x["serie"], x["i"]))
        assert su["i"] in [i for i, _ in coups] and (roles.get("super") == su["i"] or roles.get("decisif") == su["i"])
    elif gros:
        assert att[roles["gros"]]["genre"] in ("3", "dunk")                                  # le plus gros 3 points ou dunk
        if S.get("ralenti") and S["ralenti"]["i"] in gros:
            assert roles["gros"] == S["ralenti"]["i"]
    P = plan["plans"]
    assert VC.COURT_MIN <= plan["duree"] <= VC.COURT_MAX
    assert P[0]["t0"] == 0.0 and P[0]["nom"].startswith("accroche")
    for x, y in zip(P, P[1:]):
        assert x["t1"] < y["t0"]                                                            # des plans séparés, dans l'ordre
    for p in P:
        assert 0 <= p["t0"] < p["t1"] <= S["duree"] + 1e-9 and p["n"] == round((p["t1"] - p["t0"]) * V.IPS)
    dedans = lambda t: any(p["t0"] <= t <= p["t1"] for p in P)                              # noqa: E731
    for i, _ in coups:
        assert dedans(att[i]["t"]), i                                                       # chaque coup est à l'image
    if S.get("gel") and S["gel"]["i"] == dec:
        assert dedans(S["gel"]["t1"] - 0.01)                                                # avec son gel d'image
    assert dedans(S["ko"] + 0.35) and dedans(S["ko"] + V.KO - 0.05)                         # le K.O.
    assert dedans(S["fin"] + 0.5) and P[-1]["t1"] <= S["fin"] + VC.FIN_ECLAIR + 1e-9          # la fin éclair
    return plan


def test_version_courte_les_bons_coups(tmp_path):
    petit = T84.preparer(tmp_path)[1]
    plan = verifier_court(petit)
    assert {r for _, r in plan["coups"]} == {"decisif", "super", "coup"}           # 1093 : le super tir (série 7-0) à la place 2
    dense = T86.dense()
    p2 = verifier_court(dense)
    att = dense["attaques"]
    assert len(p2["coups"]) == 3 and {att[i]["qui"] for i, _ in p2["coups"]} == {0, 1}        # les deux joueurs à l'image
    # une égalité : pas de panier décisif, les 3 plus gros coups quand même
    egal = dict(petit, gagnant=None, gel=None)
    assert all(r != "decisif" for _, r in VC.coups_courts(egal))


def test_son_de_la_version_courte(tmp_path):
    import numpy as np
    S = T84.preparer(tmp_path)[1]
    plan = VC.plan_court(S)
    sr = 48000
    t = np.arange(int(S["duree"] * sr)) / sr
    complet = np.stack([np.sin(2 * np.pi * 220 * t), np.sin(2 * np.pi * 330 * t)], axis=1).astype(np.float32) * 0.3
    y = VC.son_court(S, plan, complet)
    assert y.shape == (sum(int(round(p["n"] * sr / V.IPS)) for p in plan["plans"]), 2)
    assert abs(V.lufs(y, sr) - V.LUFS_CIBLE) < 1.0 and float(np.abs(y).max()) <= 10 ** (V.CRETE_DB / 20) + 1e-6


def test_main_choix_et_version_courte(tmp_path, monkeypatch, capsys):
    m = T84.match(pts_don=14, pts_ball=9)
    (tmp_path / "nba.json").write_text(json.dumps({"matchs": [m]}), encoding="utf-8")
    (tmp_path / "nba_suivi.json").write_text(json.dumps(T84.suivi()), encoding="utf-8")
    (tmp_path / "resume.json").write_text(json.dumps(T84.resume_espn()), encoding="utf-8")
    (tmp_path / "choix.json").write_text(json.dumps({"match": T84.MID, "joueur1": "N:" + T84.BALL, "joueur2": "N:" + T84.DON, "zone": "nba",
                                                     "pourquoi": "Pourquoi ce duel : 14 points de Dončić, série de 7-0."}), encoding="utf-8")
    vus, courts = [], []
    monkeypatch.setattr(V, "rendre", lambda S, sortie, nom, apercu=None, son=True, **k: vus.append(nom) or None)
    monkeypatch.setattr(VC, "rendre_court", lambda S, sortie, nom, son=True, **k: (courts.append((nom, S["id"])), (str(tmp_path / "c.mp4"), {"duree": 16.0}))[1])
    (tmp_path / "c.mp4").write_bytes(b"0" * 10)
    sortie = tmp_path / "videos"
    code = V.main(["--nba", str(tmp_path / "nba.json"), "--source", str(tmp_path / "x.json"), "--suivi-nba", str(tmp_path / "nba_suivi.json"),
                   "--suivi", str(tmp_path / "y.json"), "--pbp", str(tmp_path / "resume.json"), "--hors-ligne", "--choix", str(tmp_path / "choix.json"),
                   "--court", "--sortie", str(sortie)])
    out = capsys.readouterr().out
    assert code == 0 and vus == [f"duel_{T84.MID}", f"duel_{T84.MID}_x"] and courts == [(f"duel_{T84.MID}_court", T84.MID)]
    assert not re.search(r"Don|Ball|Lakers|Timberwolves|31,5|24,5", out), out
    b = json.loads((sortie / f"duel_{T84.MID}_brouillon.json").read_text(encoding="utf-8"))
    assert b["pourquoi"].startswith("Pourquoi ce duel") and b["post"].startswith("🥊 Dončić 14 – 9 Ball.")
    # sans --court : pas de version courte ; une phrase refusée par le garde-fou n'est pas reprise
    (tmp_path / "choix.json").write_text(json.dumps({"match": T84.MID, "pourquoi": "Dončić à 62 %"}), encoding="utf-8")
    courts.clear()
    assert V.main(["--nba", str(tmp_path / "nba.json"), "--suivi-nba", str(tmp_path / "nba_suivi.json"), "--pbp", str(tmp_path / "resume.json"),
                   "--hors-ligne", "--choix", str(tmp_path / "choix.json"), "--sans-x", "--sortie", str(sortie)]) == 0
    assert courts == [] and "pourquoi" not in json.loads((sortie / f"duel_{T84.MID}_brouillon.json").read_text(encoding="utf-8"))


def test_brouillon_pourquoi_sans_jeton(tmp_path, monkeypatch, capsys):
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"post": "🥊 Dončić 42 – 28 Ball.", "reponse": "lien", "pourquoi": "Pourquoi ce duel : 42 points de Dončić."}), encoding="utf-8")
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert V.main(["--envoyer-brouillon", str(f)]) == 1
    out = capsys.readouterr().out
    assert "Dončić" not in out and "42" not in out
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    assert "d.get('pourquoi')" in src and "🧠" in src


# ------------------------------------------------------------------ 5. l'Europe : PlayByPlay officiel, codes, couleurs, projections
def test_europe_playbyplay_officiel():
    P, sc = pbp_officiel()
    R_ = V.reduire_euroleague(P)
    assert R_["genre"] == "europe" and R_["numeros"][KAR] == "7"                             # PLAYER_ID « P900001   » nettoyé
    ev = V.evenements(R_)
    g = {(e["pid"], e["q"], e["genre"]) for e in ev}
    assert (OKA, 1, "dunk") in g                                                            # PLAYTYPE DUNK : coup puissant, 2 points
    assert (OKA, 2, "2") in g                                                               # LAYUPMD : 2 points
    assert (DEL, 2, "dunk") in g and (KAR, 4, "dunk") in g                                   # 2FGM + PLAYINFO « Dunk »
    contre = [e for e in ev if e["genre"] == "contre"]
    assert len(contre) == 1 and contre[0]["pid"] == DEL and contre[0]["victime"] == KAR      # FV (le contreur), AG (le contré)
    # correspondance des joueurs : « E:P900001 » (site) = « P900001   » (PlayByPlay) ; somme = feuille
    m = match_europe()
    a, b = V.choisir_joueurs(m, "E:" + KAR, "E:" + DEL)
    att = V.attaques(ev, a, b, "E")
    assert V.verifier_points(att, a, b) == [points(KAR), points(DEL)]
    assert att[-1]["ecoule"] == 3 * 600 + 600 - 22                                           # quarts de 10 minutes
    # le score du match lu dans POINTS_A / POINTS_B, et le panier de la victoire (Karras à 0:22 du 4e)
    ch = CD.chronologie(R_, "E")
    assert (ch[-1][1], ch[-1][2]) == (sc["OLY"], sc["MAD"]) == (m["pd"], m["pe"])
    assert CD.panier_decisif_match(ch, m) == (KAR, 4, 22)
    # la projection publiée européenne (suivi figé du site)
    assert V.projection_publiee(suivi_europe(), m, a) == 12.5 and V.projection_publiee(suivi_europe(), m, b) == 15.0


def test_europe_choix_de_la_soiree(tmp_path):
    P, _ = pbp_officiel()
    m = match_europe()
    m_autre = dict(match_europe(mid="U2026_5"), comp="U")                                     # même jeu par jeu, EuroCup : notée aussi
    m_veille = match_europe(mid="E2026_1", debut="2026-12-17T19:00:00Z")
    choix, n, e = CD.choisir([{"matchs": [m, m_autre, m_veille]}, {}], {"E": suivi_europe()}, "europe", "2026-12-18", lire_pbp=lire_fixe(P))
    assert n == 8 and e == 0                                                                 # 4 duels par match, 2 matchs de la soirée
    assert choix["match"] == "E2026_999" and (choix["joueur1"], choix["joueur2"]) == ("E:" + KAR, "E:" + DEL)
    c = choix["criteres"]
    assert c["decisif_match"]["qui"] == 0 and c["decisif_match"]["chrono"] == "0:22"
    assert c["ecarts_proj"] == [points(KAR) - 12.5, points(DEL) - 15.0] and c["moyennes"] == [20.0, 18.0]
    assert c["mene_perdant"] > 0.5                                                           # Delgado a mené longtemps
    assert "Karras" in choix["pourquoi"] and V.mots_refuses(choix["pourquoi"]) == []


def test_europe_couleurs_des_clubs():
    C = V.couleurs_duel({"comp": "E", "dom": {"code": "OLY"}, "ext": {"code": "MAD"}})
    assert C[0]["aplat"] == "#E2001A"                                                       # Olympiacos : rouge
    assert C[1]["aplat"] == "#3F2A7A"                                                       # Real Madrid : le blanc est trop clair, la plus sombre
    assert C[0]["neon"] != C[1]["neon"]
    U = V.couleurs_duel({"comp": "U", "dom": {"code": "ARI"}, "ext": {"code": "XYZ"}})
    assert U[0]["aplat"] == "#111111" or U[0]["aplat"] == "#FFD400"
    assert U[1]["aplat"] == V.CHARTE[1][0]                                                  # club inconnu : la charte (rose)
    I = V.couleurs_duel({"comp": "E", "dom": {"code": "???"}, "ext": {"code": "???"}})
    assert (I[0]["aplat"], I[1]["aplat"]) == (V.CHARTE[0][0], V.CHARTE[1][0])                # repli cyan / rose
    for code, L in V.COULEURS_EUROPE_1087.items():
        assert re.fullmatch(r"[A-Z]{3}", code) and all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in L)
    assert V.PLAYTYPE_PANIERS_1087 == ("DUNK", "LAYUPMD")


# ------------------------------------------------------------------ 6. le workflow, le worker, la fiche admin
def test_workflow_mode_auto():
    for ligne in WF.splitlines():
        mm = re.match(r"\s*(?:-\s+)?name:\s*(.*?)(?:\s+#.*)?$", ligne)
        if mm:
            assert ": " not in mm.group(1), ligne
    for k in ("auto:", "soiree:", "match:", "joueur1:", "joueur2:"):
        assert "      " + k in WF, k
    assert 'python scripts/discret.py -- python basket/choix_duel.py --coffre --auto "$AUTO" --soiree "$SOIREE" --sortie videos' in WF
    assert 'python scripts/discret.py -- python basket/video_duel.py --coffre --choix videos/duel_choix.json --court --rendu "$RENDU" --sortie videos' in WF   # 1087 : + choix 2d/3d
    assert "--marquer videos/duel_choix.json" in WF and "success() && inputs.auto != ''" in WF
    assert "*_court)" in WF and "version courte" in WF
    sparse = re.search(r"sparse-checkout: \|\n((?:\s+/.*\n)+)", WF).group(1)
    for f in ("basket/choix_duel.py", "basket/video_duel_court.py", "basket/video_duel.py"):
        assert "/" + f in sparse and os.path.exists(os.path.join(R, f)), f
    assert not re.search(r"echo[^\n]*\$(J1|J2|MATCH|AUTO|SOIREE)", WF)                       # rien du joueur dans le journal
    assert "GITHUB_OUTPUT" not in WF and "upload-artifact" not in WF and "git push" not in WF


def test_worker_et_deploiement():
    assert "videoDuelAuto(env, (event && event.scheduledTime) || Date.now()).catch(() => null)" in WORKER
    sec = WORKER[WORKER.index("export async function videoDuelAuto("):WORKER.index("// 10/12/2026 (paquet 842")]
    for bout in ("env.GH_TOKEN", "basket_duel.yml/dispatches", "DUEL_AUTO", "r.status !== 204", "auto: z.zone"):
        assert bout in sec, bout
    assert "workers/algo/test_duel_auto_1087.mjs" in DEPLOY
    mjs = open(os.path.join(R, "workers", "algo", "test_duel_auto_1087.mjs"), encoding="utf-8").read()
    assert "from './worker.js'" in mjs and "readFileSync" not in mjs and "new URL(" not in mjs and "static now()" in mjs


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_worker_mjs():
    r = subprocess.run([NODE, "--test", os.path.join(R, "workers", "algo", "test_duel_auto_1087.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


HARNAIS = r"""
import fs from 'node:fs';
// horloge FIXÉE (19/12/2026, 12 h à Paris)
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const html = fs.readFileSync(process.argv[2], 'utf8');
const bloc = html.slice(html.indexOf('/* 1084 : le bouton'), html.indexOf('/* 1084-fin */'))
  + html.slice(html.indexOf('/* 1087 : le choix'), html.indexOf('/* 1087-fin */'));
const ecoute = [];
const document = { addEventListener: (t, f) => ecoute.push([t, f]) };
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const titre = s => String(s || '').toLowerCase().replace(/(^|[\s\-'])\S/g, x => x.toUpperCase());
const nomJ = n => { const p = String(n || '').split(','); return p.length > 1 ? titre(p[1].trim()) + ' ' + titre(p[0].trim()) : titre(p[0]); };
const demandes = [];
const fetch = (u, o) => { demandes.push([u, o && o.body]); return Promise.resolve({ json: () => Promise.resolve({ ok: true, message: 'Duel lancé.' }) }); };
const rend = () => {};
const r = (p) => [30, p, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0];
const m = { id: 'E2026_999', statut: 'termine', joueurs: {
  dom: [{ id: 'E:P900002', nom: 'PAPPAS, ARIS', r: r(12) }, { id: 'E:P900001', nom: 'KARRAS, NIKOS', r: r(31) }],
  ext: [{ id: 'E:P900011', nom: 'DELGADO, MARCOS', r: r(27) }, { id: 'E:P900012', nom: 'OKAFOR, DAVID', r: r(8) }, { id: '', nom: 'X', r: r(1) }] } };
const sortie = {};
for (const ADMIN of [true, false]) {
  const f = new Function('ADMIN', 'document', 'esc', 'fetch', 'rend', 'nomJ', bloc + '; return {duelBouton1084, duelListes1087, DUEL_CHOIX};');
  const o = f(ADMIN, document, esc, fetch, rend, nomJ);
  sortie[ADMIN ? 'admin' : 'public'] = { fini: o.duelBouton1084(m), avenir: o.duelBouton1084(Object.assign({}, m, { statut: 'a_venir' })) };
  if (ADMIN) sortie.o = o;
}
const clics = ecoute.filter(x => x[0] === 'click'), changes = ecoute.filter(x => x[0] === 'change');
// 1) sans choix : la proposition de l'algo (joueurs vides)
clics[0][1]({ target: { closest: () => ({ dataset: { duel: 'E2026_999' } }) } });
await new Promise(r => setTimeout(r, 5));
// 2) on choisit Pappas (domicile) et Delgado (extérieur)
changes[0][1]({ target: { closest: () => ({ dataset: { duelJ: '1', duelM: 'E2026_999' }, selectedIndex: 0, options: [{ dataset: { j: 'E:P900002' } }] }) } });
changes[0][1]({ target: { closest: () => ({ dataset: { duelJ: '2', duelM: 'E2026_999' }, selectedIndex: 0, options: [{ dataset: { j: 'E:P900011' } }] }) } });
sortie.rendu_choisi = sortie.o.duelBouton1084(m);
clics[0][1]({ target: { closest: () => ({ dataset: { duel: 'E2026_999' } }) } });
await new Promise(r => setTimeout(r, 5));
// 3) retour à la proposition de l'algo pour le joueur 1
changes[0][1]({ target: { closest: () => ({ dataset: { duelJ: '1', duelM: 'E2026_999' }, selectedIndex: 0, options: [{ dataset: { j: '' } }] }) } });
clics[0][1]({ target: { closest: () => ({ dataset: { duel: 'E2026_999' } }) } });
await new Promise(r => setTimeout(r, 5));
// un non-admin : ni liste, ni envoi
changes[1][1]({ target: { closest: () => ({ dataset: { duelJ: '1', duelM: 'E2026_999' }, selectedIndex: 0, options: [{ dataset: { j: 'E:P900001' } }] }) } });
clics[1][1]({ target: { closest: () => ({ dataset: { duel: 'E2026_999' } }) } });
await new Promise(r => setTimeout(r, 5));
sortie.demandes = demandes;
delete sortie.o;
console.log(JSON.stringify(sortie));
"""


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_fiche_admin_choix_des_joueurs(tmp_path):
    (tmp_path / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(tmp_path / "h.mjs"), os.path.join(R, "algo", "basket.html")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout.strip().splitlines()[-1])
    fini = o["admin"]["fini"]
    assert fini.count("<select") == 2 and fini.count("🤖 Proposition de l'algo") == 2 and "🥊 Duel" in fini
    assert fini.index("Nikos Karras · 31 pts") < fini.index("Aris Pappas · 12 pts")           # du meilleur marqueur au moins bon
    assert fini.index("Marcos Delgado · 27 pts") < fini.index("David Okafor · 8 pts") and ">X ·" not in fini
    assert o["admin"]["avenir"] == "" and o["public"]["fini"] == "" and o["public"]["avenir"] == ""
    assert 'data-j="E:P900002" selected' in o["rendu_choisi"] and 'data-j="E:P900011" selected' in o["rendu_choisi"]
    corps = [json.loads(b) for u, b in o["demandes"]]
    assert all(u == "/video/duel" for u, b in o["demandes"])
    assert corps == [{"id": "E2026_999"}, {"id": "E2026_999", "joueur1": "E:P900002", "joueur2": "E:P900011"},
                     {"id": "E2026_999", "joueur2": "E:P900011"}]                              # rien du non-admin
    bloc = PAGE[PAGE.index("/* 1087 : le choix"):PAGE.index("/* 1087-fin */")]
    for motif in (r"\bcotes?\b", r"\bodds\b", r"\bvalue\b", r"pinnacle", r"march[ée]", r"\bparis?\b", r"\bbet"):
        assert not re.search(motif, bloc, re.I), motif


# ------------------------------------------------------------------ 7. la règle écrite avant le code, aucun texte interdit
def test_regle_en_tete_et_textes():
    src = open(os.path.join(R, "basket", "choix_duel.py"), encoding="utf-8").read()
    tete = src[:src.index("import argparse")]
    for k in ("RÈGLE DU CHOIX", "GARDE-FOU", "A. total", "B. gros total", "C. inattendu", "D. serré OU renversé", "E. série",
              "F. décisif tardif", "G. match serré", "H. notoriété", "P1. sens unique", "P2. garbage time", "UNE FOIS PAR SOIRÉE", "1087"):
        assert k in tete, k
    court = open(os.path.join(R, "basket", "video_duel_court.py"), encoding="utf-8").read()
    assert "RÈGLE DU MONTAGE" in court and "1087" in court
    for t in (src, court):
        assert "rapidapi" not in t.lower() and not re.search(r"\bcotes?\b|pinnacle|bookmaker", t, re.I)
