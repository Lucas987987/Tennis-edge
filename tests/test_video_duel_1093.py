# -*- coding: utf-8 -*-
"""Paquet 1093 (19/12/2026, Lucas, après écoute : « Le son des sifflets n'est pas bon. Il faut mettre autre chose. Et
pourquoi pas des super-pouvoirs sur une série de points ») — la vidéo Duel basket :

1. PLUS AUCUN SON TONAL AIGU : le détecteur (video_duel.composantes_tonales_1093) est étalonné (une sinusoïde de 100 ms
   ou l'ancien crissement sont vus ; 40 ms, un bruit, un crash, un swish ne le sont pas) ; chaque son refait, SEUL, n'a
   aucune composante tonale soutenue au-dessus de 1,5 kHz ; la bande-son COMPLÈTE et la COURTE non plus (seul le buzzer
   de fin de quart, grave, est permis) ; les cuivres et la mélodie restent sous 1,5 kHz.
2. LE SUPER TIR : la règle du choix des séries (8-0 par joueur, au plus 2, au moins 1 dès 6-0, contres sans effet),
   les instants (charge ≈ 1,2 s, lancer, vol, contact, retour), le temps pris au ralenti, contacts et chrono
   inchangés (ordre, vrai chrono, cumul), la barre d'énergie qui chute du total de la série, l'étiquette, les
   sous-titres, la version courte, la structure du son (la musique coupe, drop au contact ; grondement qui monte,
   explosion, rebonds du ballon géant ; la salle explose) ; dans node (HORLOGE FIXÉE, harnais du test 1090) : la
   scène gl (mains au-dessus de la tête, ballon d'énergie qui grossit et touche, adversaire projeté puis debout, pieds
   jamais sous le parquet, caméra en contre-plongée, flammes, dessin sans erreur), le chrono affiché au contact.
3. GARDE-FOU TEXTE : bandeaux et étiquettes passent le garde-fou ; aucun nom d'œuvre existante dans les scènes ni le
   script ; couleurs des équipes (pas d'aura dorée, pas de rayon bleu et blanc).
1094 (19/12/2026, Lucas : « Il faut changer le buzzer […] que le super pouvoir soit meilleur […] Ça peut être une balle
de feu. ») — adaptations : la CORNE DE SALLE n'a plus rien de tonal au-dessus de 1,5 kHz (l'exception du buzzer n'est
plus nécessaire : la bande-son complète est propre même sans fenêtre exclue) ; le super tir devient la BOULE DE FEU (le
ballon contre la poitrine, puis la passe à deux mains : les mains devant la poitrine, plus au-dessus de la tête ; les
flammes aux couleurs du feu avec un liseré de l'équipe ; plus de rebonds du ballon géant, il a explosé : le crépitement
qui s'éteint à la place ; l'adversaire projeté au sol se relève avant sa prochaine action, test 1094).
Pas de réseau, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request

import pytest

np = pytest.importorskip("numpy")

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.join(R, "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import video_duel_court as VC  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué : une série de 7-0)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué : deux séries de 10 et 12)
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes)
import test_mouvements_duel_1090 as T90  # noqa: E402  (harnais node à horloge fixée, mouvements du duel branchés)

NODE = shutil.which("node")
SR = 48000
EPS = 1e-6


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def petit(tmp, super_tir=True):
    mp = pytest.MonkeyPatch()
    mp.setattr(V, "SUPER_TIR_1093", super_tir)
    try:
        return T84.preparer(tmp)[1]
    finally:
        mp.undo()


def bruit(d, niv=0.05, graine=1):
    return np.random.default_rng(graine).standard_normal(int(d * SR)) * niv


def colle(*morceaux):
    return np.concatenate([np.asarray(m, np.float64) for m in morceaux])


# ------------------------------------------------------------------ 1. plus aucun son tonal aigu
def ancien_crissement(rng):
    """Le crissement de baskets d'avant 1093 (recopié ici pour l'étalonnage) : une sinusoïde de 1,8 à 3,2 kHz."""
    d = rng.uniform(0.08, 0.18)
    t = np.arange(int(d * SR)) / SR
    u = t / d
    f0 = rng.uniform(1800, 3200)
    f = f0 + rng.uniform(-350, 350) * u + f0 * 0.03 * np.sin(2 * np.pi * rng.uniform(40, 70) * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * (0.55 + 0.45 * np.abs(np.sin(2 * np.pi * rng.uniform(70, 110) * t)) ** 2)
    return V._f_norm(V._s_filtre(x, SR, lo=1200, hi=7000) * np.minimum(1, t / 0.01) * np.minimum(1, (d - t) / 0.03))


def test_detecteur_etalonne():
    det = V.composantes_tonales_1093
    for d, vu in ((0.04, False), (0.1, True), (0.25, True)):
        t = np.arange(int(d * SR)) / SR
        x = bruit(1.0)
        x[int(0.4 * SR):int(0.4 * SR) + len(t)] += 0.2 * np.sin(2 * np.pi * 2500 * t)
        L = det(x)
        assert bool(L) == vu, (d, L)
        if vu:
            assert abs(L[0]["f"] - 2500) < 30 and abs(L[0]["duree"] - d) < 0.03
    gl = np.arange(int(0.15 * SR)) / SR                                     # un glissando reste UNE composante
    x = bruit(1.0)
    x[int(0.3 * SR):int(0.3 * SR) + len(gl)] += 0.2 * np.sin(2 * np.pi * np.cumsum(1800 + 8000 * gl) / SR)
    assert len(det(x)) == 1
    # l'ancien crissement : c'était un sifflet (vu presque toujours ; les plus courts, ~80 ms avec leurs fondus, à la limite)
    vus = sum(bool(det(colle(np.zeros(4800), ancien_crissement(np.random.default_rng(g)), np.zeros(9600)))) for g in range(40))
    assert vus >= 34, vus
    # un bruit, un swish, le nouveau métal (crash) ne sont pas tonals ; une fenêtre exclue est ignorée
    assert det(bruit(1.0, 0.3)) == []
    assert det(colle(np.zeros(4800), V._f_swish_1090(V._rng_coup(1, 1), SR, 0.25, gros=True), np.zeros(4800))) == []
    assert det(V._f_crash(V._rng_coup(1, 2), SR).mean(axis=1)) == []
    t = np.arange(int(0.5 * SR)) / SR
    x = colle(bruit(0.3), bruit(0.5) + 0.2 * np.sin(2 * np.pi * 3000 * t), bruit(0.3))
    assert det(x) and det(x, exclure=[(0.29, 0.81)]) == []


def test_chaque_son_refait_sans_note_aigue():
    det = V.composantes_tonales_1093
    r = lambda k: V._rng_coup(1093, k)                                      # noqa: E731
    pad = np.zeros(4800)
    sons = {
        "frottement de semelle": [V._f_crissement(r(k), SR) for k in range(6)],
        "charge du 3 points": [V._f_charge(r(10), SR, 0.6, 220, 880), V._f_charge(r(11), SR, 0.9, 260, 1100)],
        "montées": [V._f_montee_ton(SR, 1.5, V._hz(31 + 36)), V._f_montee_ton(SR, 2.0, 98.0)],
        "charleston, crash": [V._f_metal(r(12), SR, 0.6, 0.22, 6500, 14000), V._f_crash(r(13), SR).mean(axis=1)],
        "mélodie (la note la plus haute, une octave plus bas)": [V._f_pluck(SR, V._degre_midi(11) - 12, 0.6, 1.4).mean(axis=1)],
        "cloches": [V._f_cloche(SR, V._degre_midi(11)), V._f_cloche(SR, 67, 1.2), V._f_cloche(SR, 74, 1.2)],
        "cuivres": [V._f_cuivres(SR, (55, 58, 62), 0.32).mean(axis=1), V._f_cuivres(SR, (55, 58, 62), 1.3).mean(axis=1)],
        "cercle (dunk, K.O.)": [V._f_cercle(r(14), SR), V._f_cercle_1090(r(15), SR)],
        "étincelle du lancer franc": [V._f_coup_1088(r(16), SR, "lf", v, 1.0) for v in ("paume", "pichenette")],
        "super tir": [V._f_grondement_1093(r(17), SR, 1.4), V._f_souffle_ouvert_1093(r(18), SR, 1.2), V._f_explosion_1093(r(19), SR),
                      V._f_ralentir(V._f_rebond_1090(r(20), SR, 1.0), 0.45)],
    }
    for nom, L in sons.items():
        for x in L:
            assert np.isfinite(x).all() and float(np.abs(x).max()) > 0.05, nom
            assert det(colle(pad, x, pad)) == [], nom
    # la mélodie, la cloche et les cuivres : rien au-dessus de 1,5 kHz (harmoniques coupées) ; le buzzer, lui, garde les siennes
    for x in (sons["mélodie (la note la plus haute, une octave plus bas)"][0], sons["cuivres"][0], sons["cloches"][0]):
        X = np.abs(np.fft.rfft(x)) ** 2
        f = np.fft.rfftfreq(len(x), 1 / SR)
        assert X[f > 1500].sum() < 1e-4 * X.sum()
    assert det(colle(pad, V._f_buzzer(SR, 0.85), pad))                      # (l'exception permise, grave)


def fenetres_court(S, plan):
    """Les fenêtres du buzzer, vues dans la version courte."""
    out, o = [], 0.0
    for p in plan["plans"]:
        L = p["n"] / V.IPS
        for a, b in V.fenetres_buzzer_1093(S):
            a2, b2 = max(a, p["t0"]), min(b, p["t0"] + L)
            if b2 > a2:
                out.append((o + a2 - p["t0"] - 0.02, o + b2 - p["t0"] + 0.02))
        o += L
    return out


@pytest.fixture(scope="module")
def sons(tmp_path_factory):
    """Le petit match (son super tir) : la bande-son complète, ses bus, la version courte."""
    S = petit(tmp_path_factory.mktemp("son1093"))
    V._PISTES_1088.clear()
    x = np.array(V.bande_son(S), copy=True)
    P = V.pistes_son(S)
    plan = VC.plan_court(S)
    c = VC.son_court(S, plan, x)
    return S, x, P, plan, c


def test_bande_son_complete_et_courte_sans_composante_tonale_aigue(sons):
    S, x, P, plan, c = sons
    det = V.composantes_tonales_1093
    ex = V.fenetres_buzzer_1093(S)
    # 1095 (20/12/2026, Lucas : « Il faut changer la musique […] ») — adaptation justifiée : la nouvelle musique a des
    # timbres RICHES (guitare saturée, orgue à tirettes, cuivres) dont les harmoniques aiguës appartiennent à une série
    # de fondamentale grave : la musique et les mélanges sont contrôlés avec riches=True (toute sinusoïde ou note isolée
    # aiguë y est toujours vue : test_video_duel_1095) ; la FOULE et le bus des EFFETS restent contrôlés en STRICT
    assert det(x, exclure=ex, riches=True) == []                            # la bande-son complète
    assert det(P["musique"], riches=True) == [] and det(P["foule"]) == [] and det(P["effets"], exclure=ex) == []
    assert det(c, exclure=fenetres_court(S, plan), riches=True) == []       # la version courte
    # 1094 : la corne de salle n'a plus rien de tonal aigu — propre même sans l'exception du buzzer
    assert det(P["effets"]) == [] and det(x, riches=True) == []
    # les niveaux restent ceux du mastering
    assert -16.0 <= V.lufs(x, SR) <= -14.0 and float(np.abs(x).max()) <= 10 ** (V.CRETE_DB / 20) + 1e-6


# ------------------------------------------------------------------ 2. le super tir : la règle
def att_de(*points):
    """Une suite d'attaques fabriquée : (qui, pts) ; pts 0 = un contre."""
    return [{"qui": q, "pts": p, "genre": "contre" if p == 0 else ("3" if p == 3 else "2")} for q, p in points]


def test_regle_du_choix_des_series(monkeypatch):
    C = V.choix_supers_1093
    # les deux joueurs ont une série de 8 et plus : deux super tirs, sur le DERNIER panier de chaque série
    A = att_de((0, 2), (1, 3), (1, 3), (1, 3), (0, 2), (0, 3), (0, 3), (0, 2), (0, 2), (1, 2))
    assert [(s["qui"], s["pts"], s["fin"]) for s in C(A)] == [(1, 9, 3), (0, 12, 8)]
    # un joueur à 8, l'autre à 7 : un seul
    A = att_de((0, 3), (0, 3), (0, 2), (1, 3), (1, 2), (1, 2), (0, 1))
    assert [(s["qui"], s["pts"], s["fin"]) for s in C(A)] == [(0, 8, 2)]
    # aucune de 8 mais une de 6 ou 7 : toujours UN super tir, la plus longue (la plus récente à égalité)
    A = att_de((0, 3), (0, 3), (1, 2), (1, 2), (1, 2), (0, 2))
    assert [(s["qui"], s["pts"], s["fin"]) for s in C(A)] == [(1, 6, 4)]
    A = att_de((0, 3), (0, 3), (0, 1), (1, 2), (1, 3), (1, 2), (0, 2))
    assert [(s["qui"], s["pts"]) for s in C(A)] == [(1, 7)]
    # rien sous 6
    assert C(att_de((0, 3), (0, 2), (1, 3), (1, 2), (0, 2))) == []
    # un contre de l'autre ne coupe rien ; deux séries de 8 du même joueur : sa plus longue seulement
    A = att_de((0, 3), (1, 0), (0, 3), (0, 2), (1, 2), (0, 3), (0, 3), (0, 3), (1, 2))
    assert [(s["qui"], s["pts"], s["fin"]) for s in C(A)] == [(0, 9, 7)]
    A = att_de((0, 3), (0, 3), (0, 2), (1, 2), (0, 3), (0, 3), (0, 2), (1, 2))
    assert [(s["qui"], s["pts"], s["fin"]) for s in C(A)] == [(0, 8, 6)]
    assert len(C(att_de(*([(0, 3)] * 4 + [(1, 3)] * 4 + [(0, 3)] * 5 + [(1, 2)] * 6)))) <= V.SUPER_1093["max"] == 2
    monkeypatch.setattr(V, "SUPER_TIR_1093", False)
    assert C(att_de((0, 3), (0, 3), (0, 3))) == []
    assert V.SUPER_1093["serie"] == 8 and V.SUPER_1093["garantie"] == 6


def verifier_instants(S):
    att, sup = S["attaques"], S["supers"]
    assert sup and S["ralenti"] is None                                     # le super tir prend le temps du ralenti
    assert S["gel"] is None or S["gel"]["i"] not in {s["i"] for s in sup}
    for su in sup:
        a = att[su["i"]]
        assert a.get("super") and a["manga"] is False and su["victime"] == 1 - su["qui"] == 1 - a["qui"]
        # le DERNIER panier de la série, au vrai instant ; la série : que des paniers de ce joueur
        assert all(b["qui"] == su["qui"] for b in att[su["debut"]:su["i"] + 1] if b["pts"] > 0)
        assert sum(b["pts"] for b in att[su["debut"]:su["i"] + 1] if b["qui"] == su["qui"]) == su["serie"]
        assert su["t"] == a["t"] and su["t0"] == a["t0"] and su["t1"] == a["t1"]
        assert a["t0"] < su["t_charge"] < su["t_lacher"] < a["t"] < a["t1"]
        assert 1.0 <= su["t_charge"] - su["t0"] <= 1.5                       # la charge ≈ 1,2 s
        assert abs(a["t"] - su["t_lacher"] - V.SUPER_1093["vol"]) < 2e-3 and abs(su["t_lacher"] - su["t_charge"] - V.SUPER_1093["lancer"]) < 2e-3
        assert a["t1"] - a["t"] >= V.SUPER_1093["apres"]                     # l'impact et le retour en garde
        assert abs(a["super"]["t0g"] - (a["t0"] + V.SUPER_1093["avant"])) < 2e-3
        assert su["cumul_avant"] == att[su["debut"]]["cumul"][su["qui"]] - att[su["debut"]]["pts"]
        assert su["bandeau"] == f"SUPER SÉRIE {su['serie']}-0" and su["nom"] == S["noms"][su["qui"]].upper()
    for x, y in zip(att, att[1:]):                                          # jamais deux fenêtres l'une sur l'autre
        assert x["t"] < y["t"] and x["t1"] <= y["t0"] + EPS
    assert V.DUREE_MIN <= S["duree"] <= V.DUREE_MAX or S["echelle"] == V.ECHELLE_MIN


def test_instants_du_super_tir(tmp_path):
    for S in (petit(tmp_path), T86.dense()):
        verifier_instants(S)
    assert [(s["qui"], s["serie"]) for s in T86.dense()["supers"]] == [(0, 10), (1, 12)]


def test_contacts_et_chrono_inchanges(tmp_path, monkeypatch):
    # le petit match : un seul super tir, sur la série du ralenti (le dernier panier juste après le coup rejoué) :
    # TOUS les contacts restent à leur instant, sauf celui du super tir (RALENTI − avant plus tôt) ; mêmes rounds, K.O.,
    # fin, durée, échelle ; même ordre, même vrai chrono, mêmes scores
    S, S0 = petit(tmp_path), petit(tmp_path, False)
    i = S["supers"][0]["i"]
    assert S0["ralenti"]["i"] == i - 1
    for k, (a, b) in enumerate(zip(S["attaques"], S0["attaques"])):
        assert (a["chrono"], a["q"], a["cumul"], a["qui"], a["genre"]) == (b["chrono"], b["q"], b["cumul"], b["qui"], b["genre"])
        if k == i:
            assert abs(a["t"] - (b["t"] - (V.RALENTI - V.SUPER_1093["avant"]))) < 2e-3
        else:
            assert a["t"] == b["t"], k
    for k in ("rounds", "ko", "carte", "fin", "duree", "echelle", "gel"):
        assert S[k] == S0[k], k
    # le match dense (deux super tirs) : ordre, chrono, scores, quarts identiques ; le contact de chaque attaque reste
    # dans son quart et la vidéo dans ses bornes
    D = T86.dense()
    monkeypatch.setattr(V, "SUPER_TIR_1093", False)
    D0 = T86.dense()
    assert [(a["chrono"], a["q"], a["cumul"]) for a in D["attaques"]] == [(a["chrono"], a["q"], a["cumul"]) for a in D0["attaques"]]
    for a in D["attaques"]:
        r = next(x for x in D["rounds"] if x["q"] == a["q"])
        assert r["t_combat"] - 1.0 <= a["t0"] and a["t"] < r["t_fin"]


def test_etiquettes_sous_titres_textes(tmp_path):
    for S in (petit(tmp_path), T86.dense()):
        for su in S["supers"]:
            e = [x for x in S["etiquettes"] if x["i"] == su["i"]]
            assert len(e) == 1 and e[0]["sous"] == V.ETIQUETTE_SUPER_1093 and e[0].get("super") and e[0]["t0"] == su["t"]
            assert e[0]["gros"] == f"+{S['attaques'][su['i']]['pts']}"
            # aucune autre étiquette sur le bandeau de la charge
            assert not any(x["t0"] < su["t"] and x["t1"] > su["t0"] + EPS for x in S["etiquettes"] if not x.get("super"))
            # aucun sous-titre pendant la charge (le bandeau parle) ; celui de la série arrive au contact
            assert not any(su["t0"] - EPS <= s["t0"] < su["t"] for s in S["sous_titres"])
            assert not any(s["t0"] < su["t0"] < s["t1"] - EPS for s in S["sous_titres"])
        V.garde_fou([su["bandeau"] + " " + su["nom"] for su in S["supers"]] + [V.ETIQUETTE_SUPER_1093, S["textes"]["super_tir"]])


def test_version_courte(tmp_path):
    for S in (petit(tmp_path), T86.dense()):
        plan = VC.plan_court(S)
        su = max(S["supers"], key=lambda x: (x["serie"], x["i"]))
        assert su["i"] in [i for i, _ in plan["coups"]] and len(plan["coups"]) <= 3
        dedans = lambda t: any(p["t0"] <= t <= p["t1"] for p in plan["plans"])  # noqa: E731
        assert all(dedans(t) for t in (su["t0"] + 0.01, su["t_charge"], su["t"], su["t"] + 0.5))   # tout le super tir
        assert VC.COURT_MIN <= plan["duree"] <= VC.COURT_MAX
        for p in plan["plans"]:                                             # jamais un BOUT d'un autre super tir : tout ou rien
            for x in S["supers"]:
                entier = p["t0"] <= x["t0"] + EPS and x["t1"] <= p["t1"] + EPS
                assert entier or p["t1"] <= x["t0"] + EPS or p["t0"] >= x["t1"] - EPS, (p, x)


def rms_db(x, a, b, lo=None, hi=None):
    m = x.mean(axis=1) if x.ndim == 2 else x
    if lo or hi:
        m = V._s_filtre(np.asarray(m, np.float64), SR, lo=lo, hi=hi)
    seg = np.asarray(m[int(a * SR):int(b * SR)], np.float64)
    return 10 * np.log10(float((seg ** 2).mean()) + 1e-20)


def test_son_du_super_tir(sons, monkeypatch):
    S, x, P, plan, c = sons
    su = S["supers"][0]
    n = len(P["effets"])
    avec = V.effets_son(S, n, SR)
    monkeypatch.setattr(V, "sons_feu_1094", lambda *a, **k: None)           # 1094 : le son de la boule de feu
    seul = avec - V.effets_son(S, n, SR)                                    # le son du super tir, seul
    monkeypatch.undo()
    secs = V.sections_son(S)
    ss = [s for s in secs if s["genre"] == "super"]
    assert len(ss) == 1 and abs(ss[0]["t0"] - su["t0"]) < 1e-3 and abs(ss[0]["t1"] - su["t"]) < 1e-3
    apres = next(s for s in secs if abs(s["t0"] - su["t"]) < 1e-3)
    assert apres["genre"] == "round" and apres.get("boom") and apres.get("crash")          # le drop au contact
    mus, fo = P["musique"], P["foule"]
    # la musique se tait pendant la charge
    assert rms_db(mus, su["t0"] + 0.1, su["t_charge"]) < rms_db(mus, S["rounds"][0]["t_combat"], S["rounds"][-1]["t_fin"]) - 12
    # le grondement grave monte, le souffle s'ouvre, l'explosion sub-grave au contact, les rebonds du ballon géant
    assert rms_db(seul, su["t_charge"] - 0.3, su["t_charge"], hi=150) > rms_db(seul, su["t0"], su["t0"] + 0.3, hi=150) + 10
    assert rms_db(seul, su["t_charge"] - 0.3, su["t_charge"], lo=2000) > rms_db(seul, su["t0"] + 0.05, su["t0"] + 0.35, lo=2000) + 10
    assert rms_db(seul, su["t"], su["t"] + 0.15, hi=120) > rms_db(seul, su["t"] - 0.25, su["t"] - 0.05, hi=120) + 3
    assert rms_db(seul, su["t"], su["t"] + 0.1) > rms_db(seul, su["t0"], su["t_charge"]) + 6
    # 1094 : plus de rebonds du ballon géant (il a explosé) : le crépitement du feu qui s'éteint (bruit aigu qui décroît)
    assert rms_db(seul, su["t"] + 0.3, su["t"] + 0.6, lo=2000) > rms_db(seul, su["t"] + 1.3, su["t"] + 1.6, lo=2000) + 4
    assert V.composantes_tonales_1093(seul) == []                            # rien de tonal au-dessus de 1,5 kHz
    # la salle : elle monte pendant la charge et explose au contact
    assert rms_db(fo, su["t"], su["t"] + 0.6) > rms_db(fo, su["t0"], su["t0"] + 0.3) + 3
    assert rms_db(fo, su["t_charge"] - 0.3, su["t_charge"]) > rms_db(fo, su["t0"], su["t0"] + 0.3)
    # l'excitation (règle partagée avec la scène) : la salle se lève pendant la charge
    e = V.excitation(S, np.array([su["t0"] + 0.02, su["t"] - 0.02, su["t"] + 0.05]))
    assert e[1] >= max(e[0], 0.9) and e[2] >= 0.95


# ------------------------------------------------------------------ 2 bis. dans node : la scène gl, la barre, le chrono
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, o = {pret: DUEL_G.pret, sup: []};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  const P = x => posesDeG(x, tempsScene(x))(tempsScene(x).T);
  const Q = x => { const J = P(x); return [pointsG(J[0]), pointsG(J[1])]; };
  o.chronos = S.attaques.every(a => chronoDe(a.t) === a.chrono);
  for (const su of S.supers) {
    const k = su.qui, d = 1 - k, r = {i: su.i}, dir = k === 0 ? 1 : -1;
    const Jc = P(su.t_charge - 0.02);
    r.mains = ['hand_l', 'hand_r'].map(n => monde(Jc[k], O.k[n])[1]); r.tete = monde(Jc[k], O.k.Head)[1]; r.bassin = monde(Jc[k], O.k.pelvis)[1];
    let pm = 9, fini = true;
    for (let x = su.t0; x < su.t1; x += 1 / 30) { const J = P(x);
      for (const j of J) { for (const X of j.F.X) if (!X.every(Number.isFinite)) fini = false;
        if ((j.F2.haut || 0) < 1) for (const n of ['foot_l', 'foot_r']) pm = Math.min(pm, monde(j, O.k[n])[1]); } }
    r.piedsMin = pm; r.fini = fini;
    const b0 = balleSuperG(su, su.t0 + 0.2, Q(su.t0 + 0.2)), b1 = balleSuperG(su, su.t_charge, Q(su.t_charge)), bt = balleSuperG(su, su.t - 1e-3, Q(su.t - 1e-3));
    r.rayons = [b0.r / KG, b1.r / KG, bt.r / KG]; r.contact = lenG(sbG(bt.p, trajetSuperG(su).cible)) / KG;
    r.finie = balleSuperG(su, su.t + 0.01, Q(su.t + 0.01)) === null;
    const pv_ = x => { const J = P(x); return {v: monde(J[d], O.k.pelvis), t: monde(J[d], O.k.Head)}; };
    // 1094 : projeté (en l'air à +0,12 s), couché à +0,25 s, debout à la fin de sa chute (S.reculs : t_debout)
    const ch = S.reculs.find(e => e.i === su.i), v0 = pv_(su.t - 0.02), vA = pv_(su.t + 0.12), v1 = pv_(su.t + 0.25), v2 = pv_(ch.t_debout + 0.05);
    r.recul = (v1.v[0] - v0.v[0]) * dir; r.monte = vA.v[1] - v0.v[1]; r.debout = v2.t[1] - v2.v[1]; r.couche = v1.t[1] - v1.v[1];
    const Cc = camera3(su.t_charge - 0.3, tempsScene(su.t_charge - 0.3)), Ci = camera3(su.t + 0.1, tempsScene(su.t + 0.1));
    r.camCharge = [Cc.p[1], Cc.cible[1]]; r.camImpact = Ci.cible[0] * dir;
    let n = 0, cols = []; spritesSuperG(su.t_charge - 0.2, Q(su.t_charge - 0.2), (p, s, c, a) => { n++; cols.push(c); });
    r.flammes = n; r.teintes = [hexG(S.couleurs[k].neon), hexG(S.couleurs[k].accent || S.couleurs[k].neon)];
    r.equipe = cols.filter(c => r.teintes.some(t => t.every((v, i) => Math.abs(v - c[i]) < 1e-6))).length;
    r.feu = cols.filter(c => Object.values(FEU_RGB_G).some(t => t.every((v, i) => Math.abs(v - c[i]) < 1e-6))).length;
    r.dessin = true;
    for (const x of [su.t0 + 0.4, su.t_charge, su.t_lacher + 0.1, su.t + 0.02, su.t + 0.4]) { try { dessineSuperG(x, x, camera3(x, tempsScene(x)), Q(x)); bandeauSuper(x); } catch (e) { r.dessin = String(e); } }
    // la barre (2D) : la part de la série reste « en attente » puis tombe d'un coup à l'impact
    const v = h => pv(etatHud(h).cum[k]);
    r.chip = [chipSuper(d, su.t_debut - 0.05, v(su.t_debut - 0.05)), chipSuper(d, (su.t_debut + su.t) / 2, v((su.t_debut + su.t) / 2)),
              chipSuper(d, su.t - 0.01, v(su.t - 0.01)), chipSuper(d, su.t + 0.2, v(su.t + 0.2)), chipSuper(d, su.t + 0.6, v(su.t + 0.6))];
    r.v = [v(su.t_debut - 0.05), v((su.t_debut + su.t) / 2), v(su.t - 0.01), v(su.t + 0.01)]; r.base = pv(su.cumul_avant); r.pmax = S.pmax;
    r.exc = [excitation(su.t0 + 0.02), excitation(su.t - 0.02)];
    o.sup.push(r);
  }
  return o; })()`);
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("gl1093")
    S = dict(T86.dense(), format="vertical", taille=[1080, 1920])
    (d / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (d / "c2d.js").write_text(T89.CODE2D, encoding="utf-8")
    (d / "c3d.js").write_text(T89.CODE3D, encoding="utf-8")
    (d / "cgl.js").write_text(T89.CODEGL, encoding="utf-8")
    h = T90.harnais()
    assert "FIXE" in h and "static now() { return FIXE; }" in h            # l'horloge est fixée
    (d / "h.mjs").write_text(h[:h.index("const out = R(")] + SORTIE, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "c2d.js"), str(d / "c3d.js"), str(d / "cgl.js"), str(d / "S.json"), T90.BIN3D, T90.BIN],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return S, json.loads(r.stdout.strip().splitlines()[-1])


def test_scene_gl_du_super_tir(scene):
    S, o = scene
    assert o["pret"] and o["chronos"]                                       # le HUD passe par le vrai chrono à chaque contact
    assert len(o["sup"]) == 2
    for r in o["sup"]:
        assert r["fini"] and r["piedsMin"] > -0.05, r                       # jamais sous le parquet
        # 1094 : le ballon (la boule de feu) à deux mains DEVANT LA POITRINE (entre le bassin et la tête), plus au-dessus
        assert r["bassin"] < min(r["mains"]) and max(r["mains"]) < r["tete"], r
        assert r["rayons"][0] < r["rayons"][1] < r["rayons"][2] and r["rayons"][2] >= 0.4   # le ballon d'énergie grossit
        assert r["contact"] < 0.05 and r["finie"]                           # il touche le torse au contact, puis disparaît
        assert r["recul"] > 0.5 and r["monte"] > 0.1 and r["couche"] < r["debout"], r   # projeté en arrière, en l'air
        assert r["debout"] > 0.45                                           # 1094 : debout à la fin de sa chute
        assert r["camCharge"][0] < 200 and r["camCharge"][1] > r["camCharge"][0] + 250   # contre-plongée au ras du sol
        assert r["camImpact"] > 0                                           # l'impact : côté de l'adversaire
        assert r["flammes"] > 50 and r["dessin"] is True, r
        # 1094 : des flammes aux couleurs du FEU, avec un liseré aux couleurs de SON équipe
        assert r["feu"] > 0.6 * r["flammes"] and r["equipe"] >= 5, r
        c, v = r["chip"], r["v"]
        assert c[0] == 0 and c[4] == 0                                      # rien avant la série, plus rien après la chute
        assert abs(c[1] - r["base"]) < 1e-9 and abs(c[2] - r["base"]) < 1e-9 and c[1] >= v[1]   # la série « en attente »
        assert v[3] < c[3] < r["base"]                                      # elle tombe
        sup = next(s for s in S["supers"] if s["i"] == r["i"])
        assert abs((r["base"] - v[3]) - sup["serie"] / r["pmax"]) < 1e-9 or v[3] == 0   # la barre chute du total de la série
        assert r["exc"][1] >= max(r["exc"][0], 0.9)                         # la salle se lève (au maximum avant l'impact)


# ------------------------------------------------------------------ 3. garde-fou texte, originalité, 2D / 3D simplifiées
def sans_commentaires(code):
    return re.sub(r"(?<!:)//[^\n]*", "", code)


def test_garde_fou_et_originalite():
    for mot in ("kamehameha", "kame hame", "genki dama", "spirit bomb", "final flash", "galick", "super sai"):
        assert mot in V.INTERDITS_OEUVRES
        with pytest.raises(V.ErreurDuel):
            V.garde_fou([f"SUPER SÉRIE 11-0 · {mot.upper()}"])
    assert not V.mots_refuses("SUPER SÉRIE 11-0") and not V.mots_refuses(V.ETIQUETTE_SUPER_1093)
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    src = src[:src.index("INTERDITS_OEUVRES = (")] + src[src.index("class ErreurDuel"):]
    for code in (T89.SCENE2D, T89.SCENE3D, T89.SCENEGL, src, open(os.path.join(R, "basket", "video_duel_court.py"), encoding="utf-8").read()):
        low = code.lower()
        for mot in V.INTERDITS_OEUVRES:
            assert mot not in low, mot
    # le pouvoir : un ballon de basket orange et les couleurs des équipes (ni aura dorée, ni rayon bleu et blanc)
    gl = T89.CODEGL
    bloc = gl[gl.index("const SUPER_G = {"):gl.index("camera3 = cameraSuperG;")]
    for interdit in ("#FFD700", "gold", "doré", "#00BFFF", "#87CEFA", "#E0FFFF"):
        assert interdit.lower() not in sans_commentaires(bloc).lower(), interdit
    assert "S.couleurs[k].neon" in bloc and "S.couleurs[k].accent" in bloc and "couturesSphereG" in bloc
    # la pose : 1094 — le ballon tenu DEVANT LA POITRINE à deux mains (hauteur des mains 1,30 m visée), puis poussé
    # vers l'avant (la passe à deux mains du basket) ; jamais sur le côté de la hanche
    i = bloc.index("function superTireurG")
    assert "poitrine = {l: [ex, 1.30, cz], r: [-ex, 1.30, cz]}" in bloc[i:i + 2500] and "avant = {l: [" in bloc[i:i + 2500]
    # 2D et 3D canvas : version simplifiée (bandeau, barre) ; le spectacle complet dans la scène gl
    for code in (T89.CODE2D, T89.CODE3D, T89.CODEGL):
        assert "bandeauSuper(t)" in code
    assert "function chipSuper(" in T89.CODE2D and "chuteSuper(k, h, x0, by, bw, bh, v)" in T89.CODE2D
    for f in ("function dessineSuperG(", "function superTireurG(", "function superVictimeG(", "function cameraSuperG(",
              "function spritesSuperG(", "function brulesG(", "effets3(T, C, Q, PS, ts.ral ? S.ralenti.i : -1, SAUF_SUPER_G)"):
        assert f in T89.CODEGL, f
    for code in (T89.SCENE2D, T89.SCENE3D, T89.SCENEGL, src):
        assert "1093" in code
    assert not re.search(r"\d\s*%", re.sub(r"<!--.*?-->", "", T89.SCENEGL, flags=re.S))
