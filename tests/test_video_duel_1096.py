# -*- coding: utf-8 -*-
"""Paquet 1096 (20/12/2026, Lucas, après écoute de la 1095 : « Le son pour les coups ne fonctionne pas. Trop métallique.
Il faut vraiment que ça fasse combat. À voir si les personnes peuvent plus reculer par moment, comme prendre leurs
distances. Inspire-toi des jeux de combat. ») — la vidéo Duel basket :

1. LES COUPS SANS RÉSONANCE MÉTALLIQUE (basket/video_duel.py, bloc 1096 : coup_combat_1096) : détecteurs étalonnés
   (un partiel de 2 kHz tenu 60 ms est vu, un bruit non ; un peigne est vu) ; dans chaque son de coup, aucun partiel
   au-dessus de 1 kHz tenu plus de 40 ms, aucun partiel 250 Hz–1 kHz tenu plus de 100 ms, aucun peigne, l'énergie sous
   3 kHz, une attaque de moins de 2 ms ; dans la bande-son, la piste des coups n'a aucune composante tonale au-dessus
   de 1 kHz tenue plus de 40 ms ; le CERCLE seulement sur le panier du dunk ; TROIS POIDS nettement distincts ;
   variation déterministe d'un coup à l'autre ; les couches basket derrière le coup.
2. PRENDRE SES DISTANCES (neutre_1096 : la règle) : retrait rapide, avancée (prudente ou rapide), recul en dribblant,
   recul du tireur avant un 3 points, recul plus long après un gros coup, tournoiement, présents quand le temps le
   permet et absents sinon ; contacts, chrono et score inchangés ; déplacement et angle nuls aux contacts ; continu ;
   jamais en avant. Dans node (HORLOGE FIXÉE) : distance de frappe identique aux contacts, les joueurs reculent pour de
   vrai, la paire tourne (et la caméra suit), les deux pieds décollent pendant un saut, les pieds posés ne glissent pas.
Pas de réseau, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
import inspect
import json
import math
import os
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
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué)
import test_video_duel_1094 as T94  # noqa: E402  (le match avec tirs manqués ; verifier_reculs)
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes)
import test_mouvements_duel_1090 as T90  # noqa: E402  (harnais node à horloge fixée, mouvements du duel branchés)

NODE = shutil.which("node")
SR = 48000
SONS = ("direct", "crochet", "coude", "pied", "genou", "contre", "3", "dunk", "lf", "ko", "feu")
PAR_POIDS = {"leger": ("direct", "lf"), "moyen": ("crochet", "coude", "contre", "3"), "lourd": ("pied", "genou", "dunk")}


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def colle(x):
    pad = np.zeros(4800)
    return np.concatenate([pad, np.asarray(x, np.float64), pad])


def partiels(x, f_min=1000.0, duree=0.04):
    """Les partiels au-dessus de f_min tenus plus de duree s (saillants de 10 dB sur ±280 Hz ; fenêtre 21 ms, pas 2,7 ms)."""
    return V.composantes_tonales_1093(colle(x), SR, n=1024, pas=128, f_min=f_min, duree_max=duree, demi_voisinage=6)


def partiels_graves(x):
    """Les partiels de 250 Hz à 1 kHz tenus plus de 100 ms (fenêtre 4 096 : 11,7 Hz)."""
    return V.composantes_tonales_1093(colle(x), SR, n=4096, pas=256, f_min=250.0, f_max=1000.0, duree_max=0.1, demi_voisinage=10)


def peigne(x, d=0.1):
    """Le pic du cepstre (quéfrences 1,5–20 ms) rapporté à sa médiane : un peigne (copie retardée de quelques ms) donne
    un pic net ; un bruit, non."""
    m = np.asarray(x[:int(d * SR)], np.float64)
    c = np.abs(np.fft.irfft(np.log(np.abs(np.fft.rfft(m, 16384)) + 1e-9)))
    q = np.arange(len(c)) / SR
    k = (q > 0.0015) & (q < 0.02)
    return float(c[k].max() / np.median(c[k]))


def part_sous(x, f0):
    X = np.abs(np.fft.rfft(np.asarray(x, np.float64))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return float(X[f < f0].sum() / X.sum())


def duree_db(x, seuil=-30.0):
    e = np.sqrt(V._s_moy(np.asarray(x, np.float64) ** 2, int(0.005 * SR)))
    p = int(np.argmax(e))
    s = np.nonzero(e[p:] < e[p] * 10 ** (seuil / 20))[0]
    return (s[0] if len(s) else len(e) - p) / SR


def coup(son, k, p=1.0):
    return V.coup_combat_1096(V._rng_coup(1096, k, SONS.index(son)), SR, son, None, p)


# ------------------------------------------------------------------ 1. les coups : détecteurs étalonnés
def test_detecteurs_etalonnes():
    t = np.arange(int(0.06 * SR)) / SR
    assert partiels(0.3 * np.sin(2 * np.pi * 2000 * t))                       # un partiel de 2 kHz tenu 60 ms : vu
    assert partiels(np.concatenate([0.3 * np.sin(2 * np.pi * 1200 * t[:int(0.05 * SR)]), np.zeros(2400)]))   # 1,2 kHz, 50 ms : vu
    assert not partiels(0.3 * np.sin(2 * np.pi * 2000 * t[:int(0.02 * SR)]))   # un « tic » de 20 ms : non
    rng = np.random.default_rng(5)
    tt = np.arange(int(0.08 * SR)) / SR
    bruit = V._s_filtre(rng.standard_normal(len(tt)), SR, lo=400, hi=3000) * np.exp(-tt / 0.003)
    assert not partiels(bruit) and peigne(bruit) < 32                         # une claque de bruit : ni note ni peigne
    pg = bruit.copy()
    pg[int(0.004 * SR):] += 0.6 * bruit[:-int(0.004 * SR)]
    assert peigne(pg) > 60                                                     # une copie retardée de 4 ms : un peigne
    # les sons métalliques d'avant sont vus : le cercle (dans le dunk et le K.O. de 1095) et l'ancien coup de dunk
    assert partiels(V._f_cercle_1090(V._rng_coup(1, 2), SR))
    assert partiels(V._f_coup_1095_ancien(V._rng_coup(1, 3), SR, "dunk", None, 1.0))
    assert partiels_graves(V._f_coup_1088(V._rng_coup(1, 4), SR, "dunk", "marteau", 0.85))   # le cercle grave du K.O. de 1095


def test_coups_sans_resonance_metallique():
    for son in SONS:
        for k in range(4):
            p = 2 ** ((k - 1.5) / 12)
            x = coup(son, k, p)
            assert np.isfinite(x).all() and abs(float(np.abs(x).max()) - 1) < 1e-9, son
            assert partiels(x) == [], (son, k, partiels(x))                    # rien de tonal > 1 kHz tenu > 40 ms
            assert partiels_graves(x) == [], (son, k)                          # ni cercle grave, ni corps qui « boïngue »
            assert peigne(x) < 32, (son, k, peigne(x))                         # aucun peigne (un peigne : > 60, étalonné)
            assert part_sous(x, 3000) > 0.97 and part_sous(x, 6000) > 0.995, son   # l'énergie sous 3 kHz
            assert V.composantes_tonales_1093(colle(x)) == [], son            # (et le détecteur strict de 1093)
    # la claque : attaque de moins de 2 ms, éteinte (−60 dB) en 20 à 60 ms, sans résonance ; pour chaque poids
    for k in range(4):
        for cl in ("leger", "moyen", "lourd"):
            lo, hi, d60, _ = V.POIDS_1096[cl]["claque"]
            c = V._f_claque_1096(V._rng_coup(7, k), SR, lo, hi, d60)
            e = np.abs(c)
            assert int(np.argmax(e > 0.5 * e.max())) < 0.002 * SR
            assert 0.02 <= d60 <= 0.06 and duree_db(c, -30) <= 0.04 and duree_db(c, -50) <= 0.07, (cl, duree_db(c, -50))
            assert not partiels(c) and peigne(c) < 32
    # le whoosh : il monte (centroïde de la fin au-dessus du début), aucune note, sous 3 kHz pour l'essentiel
    for cl in ("leger", "moyen", "lourd"):
        w = V.whoosh_1096(V._rng_coup(8, 1), SR, cl, 0.2)
        cen = lambda y: float((np.abs(np.fft.rfft(y)) ** 2 * np.fft.rfftfreq(len(y), 1 / SR)).sum() / (np.abs(np.fft.rfft(y)) ** 2).sum())  # noqa: E731
        assert cen(w[-len(w) // 3:]) > cen(w[:len(w) // 3]) and not partiels(w) and part_sous(w, 4000) > 0.85, cl
    # la recette : ni cercle, ni FM, ni débris dans un coup
    src = inspect.getsource(V.coup_combat_1096) + inspect.getsource(V._f_corps_1096) + inspect.getsource(V._f_claque_1096)
    assert "_f_cercle" not in src and "_f_fm" not in src and "_f_coup_1088" not in src and "_f_transitoire" not in src


@pytest.fixture(scope="module")
def bus(tmp_path_factory):
    """Le petit match : le bus des effets, sans les coups de combat (même tirage), et les appels au cercle."""
    S = T84.preparer(tmp_path_factory.mktemp("son1096"))[1]
    n = -(-(int(S["duree"] * SR) + SR // 2) // 4800) * 4800
    mp = pytest.MonkeyPatch()
    vus = {"cercle": [], "cercle1088": 0, "genre": None}
    try:
        orig_b, orig_c, orig_c88, orig_sig = V.sons_basket_1090, V._f_cercle_1090, V._f_cercle, V.signature_1090

        def basket(B, S_, i, a, *r, **k):
            vus["genre"] = a["genre"]
            return orig_b(B, S_, i, a, *r, **k)

        def sig(rc, sr, a):
            vus["genre"] = a["genre"]
            return orig_sig(rc, sr, a)

        def cercle(*a, **k):
            vus["cercle"].append(vus["genre"])
            return orig_c(*a, **k)

        def cercle88(*a, **k):
            vus["cercle1088"] += 1
            return orig_c88(*a, **k)
        mp.setattr(V, "sons_basket_1090", basket)
        mp.setattr(V, "signature_1090", sig)
        mp.setattr(V, "_f_cercle_1090", cercle)
        mp.setattr(V, "_f_cercle", cercle88)
        fx = V.effets_son(S, n, SR)
        mp.undo()
        orig = V.coup_combat_1096
        mp.setattr(V, "coup_combat_1096", lambda *a, **k: orig(*a, **k) * 0.0)
        sans = V.effets_son(S, n, SR)
    finally:
        mp.undo()
    return S, fx, fx - sans, vus


def test_bande_son_coups_sans_partiel_et_cercle_sur_le_dunk(bus):
    S, fx, coups, vus = bus
    # la piste des coups de toute la vidéo (coups, « VS », reprise du gel, ralenti, K.O., boule de feu) : rien de tonal
    # au-dessus de 1 kHz tenu plus de 40 ms
    assert np.abs(coups).max() > 0.05
    assert partiels(coups.mean(axis=1)) == []
    # le cercle : uniquement sur le panier du dunk (jamais dans un coup, ni au K.O.) ; le cercle de 1088 n'est plus posé
    dunks = sum(1 for a in S["attaques"] if a["genre"] == "dunk")
    ral = S.get("ralenti")
    attendu = dunks + (1 if ral and S["attaques"][ral["i"]]["genre"] == "dunk" else 0)
    assert dunks >= 1 and vus["cercle"] and set(vus["cercle"]) == {"dunk"} and len(vus["cercle"]) == attendu, vus
    assert vus["cercle1088"] == 0
    # les couches basket restent sur les paniers, derrière le coup (−4 dB) ; le coup claque à son instant
    assert abs(20 * math.log10(V.BASKET_1096) + 4) < 1e-9


def test_trois_poids_nettement_distincts():
    assert V.SON_POIDS_1096 == V.CLASSE_SON_1095
    # la durée efficace (90 % de l'énergie) : léger vif et court, moyen plus de corps, lourd bien plus long — sans recouvrement
    def e90(x):
        c = np.cumsum(np.asarray(x, np.float64) ** 2)
        return np.searchsorted(c / c[-1], 0.9) / SR
    d = {c: [e90(coup(s, k)) for s in L for k in range(6)] for c, L in PAR_POIDS.items()}
    assert max(d["leger"]) < min(d["moyen"]) and max(d["moyen"]) * 1.3 < min(d["lourd"]), d
    assert max(d["leger"]) < 0.045 and min(d["lourd"]) > 0.09
    # le grave (corps sous 150 Hz, énergie intégrée rapportée au pic) : léger < moyen < lourd
    def grave(x):
        b = V._s_filtre(x, SR, hi=150)
        return float((b ** 2).sum() / SR / (np.abs(b).max() ** 2 + 1e-12))
    g = {c: np.mean([grave(coup(s, k)) for s in L for k in range(5)]) for c, L in PAR_POIDS.items()}
    assert g["leger"] * 1.3 < g["moyen"] and g["moyen"] * 1.3 < g["lourd"], g
    # le corps « charnu » : sa hauteur CHUTE (fréquence instantanée du signal analytique), entre 40 et 160 Hz
    for son in ("direct", "crochet", "pied"):
        f0, f1, dd, tau = V.POIDS_1096[V.SON_POIDS_1096[son]]["corps"]
        c = V._f_corps_1096(V._rng_coup(3, 1), SR, f0, f1, dd, tau)
        X = np.fft.fft(c, 8 * len(c))
        X[len(X) // 2 + 1:] = 0
        X[1:len(X) // 2] *= 2
        z = np.fft.ifft(X)[:len(c)]
        fi = np.diff(np.unwrap(np.angle(z))) * SR / (2 * np.pi)
        deb, fin = np.median(fi[int(0.002 * SR):int(0.008 * SR)]), np.median(fi[int(0.5 * dd * SR):int(0.8 * dd * SR)])
        assert deb > fin * 1.25 and 40 < fin < deb < 170, (son, deb, fin)
    # crunch et mini-écho : seulement les gros coups (et le craquement du coude au poids moyen)
    P = V.POIDS_1096
    assert P["leger"]["crunch"] == 0 and P["lourd"]["crunch"] > P["moyen"]["crunch"] and P["leger"]["echo"] == 0 == P["moyen"]["echo"]
    assert P["lourd"]["echo"] > 0 and P["enorme"]["echo"] >= P["lourd"]["echo"]
    # variation déterministe : le même tirage donne le même coup, deux coups différents diffèrent
    a, b, c = coup("crochet", 1), coup("crochet", 1), coup("crochet", 2)
    assert np.array_equal(a, b)
    n = min(len(a), len(c))
    assert abs(float(np.corrcoef(a[:n], c[:n])[0, 1])) < 0.995


# ------------------------------------------------------------------ 2. la règle de distance
@pytest.fixture(scope="module")
def scenarios(tmp_path_factory):
    d = tmp_path_factory.mktemp("neutre1096")
    return [T84.preparer(d)[1], T86.dense(), T94.avec_manques(d)]


def test_regle_de_distance_presente_quand_le_temps_le_permet(scenarios):
    vus = set()
    for S in scenarios:
        assert V.verifier_neutre_1096(S) == [], V.verifier_neutre_1096(S)   # nul aux contacts et sur l'occupé, jamais en avant
        lib = V.libres_1096(S, [{"qui": m["qui"], "t0": m["t0"], "t1": m["t1"]} for m in S["neutre"] if m["type"] in ("recul_tir3", "retour")])
        for m in S["neutre"]:
            vus.add(m["type"])
            assert m["t1"] > m["t0"] and min(m["d0"], m["d1"]) >= 0
            dur, D = m["t1"] - m["t0"], abs(m["d1"] - m["d0"])
            if m["type"] == "backdash":
                assert 0.6 - 1e-6 <= D <= 1.2 + 1e-6 and 0.24 - 1e-6 <= dur <= 0.32 + 1e-6 and m["saut"] and m["h"] > 0.05
            elif m["type"] == "dash":
                assert m["saut"] and 0.2 - 1e-6 <= dur <= 0.26 + 1e-6 and m["d1"] == 0
            elif m["type"] == "avance":
                assert not m["saut"] and D / dur <= V.NEUTRE_1096["avance"] + 1e-6 and m["d1"] == 0
            elif m["type"] == "recul_dribble":
                assert not m["saut"] and D / dur <= V.NEUTRE_1096["dribble"]["v"] + 1e-6 and D <= 0.8 + 1e-6
            elif m["type"] == "recul_tir3":
                a = next(a for a in S["attaques"] if a["qui"] == m["qui"] and a["genre"] == "3" and a["t0"] - 1e-6 <= m["t0"] <= a["t"])
                A, B, _, _, _ = V.phases_tir3_1092(a)
                assert A <= m["t0"] and m["t1"] <= B + 1e-6 and D <= 0.7 + 1e-6 and D / dur <= 1.5 + 1e-6   # pendant le dribble
            if m["type"] == "backdash":                                       # seulement dans une fenêtre libre assez longue
                w = [x for x in lib[m["qui"]] if x[0] - 1e-6 <= m["t0"] and m["t1"] <= x[1] + 1e-6]
                assert w and w[0][1] - w[0][0] >= V.NEUTRE_1096["min"] - 1e-6, m
        # continu, jamais en avant, revenu à zéro
        for k in (0, 1):
            x = np.arange(S["rounds"][0]["t0"], S["ko"], 0.002)
            r = np.array([V.offset_neutre_1096(S, k, v) for v in x])
            assert r.min() >= 0 and np.abs(np.diff(r)).max() < 0.03 and r[-1] == 0
        th = np.array([V.angle_tourne_1096(S, v) for v in np.arange(S["rounds"][0]["t0"], S["ko"], 0.002)])
        assert np.abs(np.diff(th)).max() < 0.01 and np.abs(th).max() <= math.radians(26) + 1e-9
        for w in S["tourne"]:
            demi = V.DEMI_ECART_1096 + 0.5 * max(V.offset_neutre_1096(S, 0, v) + V.offset_neutre_1096(S, 1, v) for v in np.linspace(w["t0"], w["t1"], 9))
            assert abs(w["angle"]) * demi <= V.NEUTRE_1096["tourne"]["depl"] + 0.02 and w["t1"] - w["t0"] >= 0.45
        assert len({w["angle"] > 0 for w in S["tourne"]}) == (2 if len(S["tourne"]) > 1 else len(S["tourne"]))   # le sens alterne
        T94.verifier_reculs(S)                                              # le recul plus long reste avant l'action suivante
        assert V.neutre_1096(S) == (S["neutre"], S["tourne"])               # déterministe
    assert {"backdash", "avance", "dash", "recul_dribble", "recul_tir3"} <= vus, vus
    assert any(S["tourne"] for S in scenarios)
    assert any(ev.get("long", 0) > 0.1 for S in scenarios for ev in S["reculs"] if ev["genre"] in ("3", "dunk", "super") or ev["type"] in ("sol", "genou", "roulade"))
    # le rythme serré (fenêtres courtes) : rien entre deux coups qui s'enchaînent ; seulement là où le temps le permet
    Dn = scenarios[1]
    for m in Dn["neutre"]:
        assert not any(a["t0"] < m["t0"] < a["t1"] and a["qui"] != m["qui"] and a["t"] - m["t0"] < V.NEUTRE_1096["garde"] for a in Dn["attaques"])


def test_contacts_chrono_et_score_inchanges(tmp_path, monkeypatch):
    S1 = T94.avec_manques(tmp_path)
    monkeypatch.setattr(V, "neutre_1096", lambda S: ([], []))
    monkeypatch.setattr(V, "RECUL_LONG_1096", dict(V.RECUL_LONG_1096, genres=(), tenue=0.0, marche=99.0))
    S0 = T94.avec_manques(tmp_path)
    monkeypatch.undo()
    assert S1["duree"] == S0["duree"] and S1["ko"] == S0["ko"] and S1["rounds"] == S0["rounds"]
    for a, b in zip(S1["attaques"], S0["attaques"]):
        assert {k: a[k] for k in ("t0", "t", "t1", "chrono", "cumul", "pts", "qui", "genre")} == {k: b[k] for k in ("t0", "t", "t1", "chrono", "cumul", "pts", "qui", "genre")}
    assert S1["esquives"] == S0["esquives"] and S1["impacts"] == S0["impacts"] and S1["supers"] == S0["supers"]
    for a, b in zip(S1["reculs"], S0["reculs"]):                         # seul le retour d'un gros coup peut s'allonger
        assert {k: v for k, v in a.items() if k not in ("tR0", "tR1", "long")} == {k: v for k, v in b.items() if k not in ("tR0", "tR1", "long")}
        assert a["tR1"] >= b["tR1"] - 1e-9
    assert S0["neutre"] == [] and S1["neutre"]


def test_score_du_duel_et_fin_de_fenetre(monkeypatch, tmp_path):
    """Mène de 4 points ou plus : il garde ses distances (D plus grand) ; mené : D plus court et il relance par un dash."""
    S = T84.preparer(tmp_path)[1]
    out = {}
    for e in (0, 6, -6):
        monkeypatch.setattr(V, "_ecart_duel_1096", lambda S_, k, t, e=e: e)
        mv, _ = V.neutre_1096(S)
        b = [m for m in mv if m["type"] == "backdash"]
        out[e] = (b[0]["d1"], [m for m in mv if m["qui"] == b[0]["qui"] and m["t0"] > b[0]["t0"]][0]["type"])
    monkeypatch.undo()
    assert out[6][0] >= out[0][0] >= out[-6][0] and out[-6][1] == "dash", out


def test_regle_documentee():
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    i = src.index("# 1096 (20/12/2026, Lucas, après écoute de la 1095 : « À voir si les personnes peuvent plus reculer")
    bloc = src[i:src.index("NEUTRE_1096 = {")]
    for mot in ("RETRAIT RAPIDE", "AVANCÉE RAPIDE", "AVANCÉE PRUDENTE", "TOURNOIEMENT", "APRÈS UN GROS COUP", "AVANT UN 3 POINTS",
                "INVARIANTS", "score", "temps"):
        assert mot in bloc, mot
    j = src.index("# 1096 (20/12/2026, Lucas, après écoute de la 1095 : « Le son pour les coups ne fonctionne pas.")
    bs = src[j:src.index("POIDS_1096 = {")]
    for mot in ("CE QUI SONNAIT MÉTALLIQUE", "CERCLE", "SATURÉ", "débris", "LA RECETTE", "TROIS POIDS", "HIT-STOP", "aucun échantillon"):
        assert mot in bs, mot
    gl = T89.CODEGL
    assert "function neutreMG(" in gl and "function angleTourneG(" in gl and "camera3 = cameraNeutreG;" in gl and "1096" in gl
    for code in (T89.SCENE2D, T89.SCENE3D):                                 # 2D et 3D canvas : inchangées
        assert "1096" not in code


# ------------------------------------------------------------------ 2 bis. dans node : la scène gl
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, o = {pret: DUEL_G.pret, err: null};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  // (le temps de la SCÈNE : les mouvements de la règle y sont posés ; un gel fige la vidéo, pas la scène)
  const tsDe = T => ({T, hud: T, ral: false, u: 0});
  const posesV = T => posesDeG(T, tsDe(T))(T);
  const ecart = J => { const a = monde(J[0], O.k.pelvis), b = monde(J[1], O.k.pelvis); return [Math.hypot(a[0] - b[0], a[2] - b[2]), Math.atan2(-(b[2] - a[2]), b[0] - a[0])]; };
  const reinit = () => { C1094_G = {cle: ''}; DUEL_G.plans = {}; };
  try {
    const NEU = S.neutre, TOU = S.tourne;
    const instants = [...S.attaques.map(a => a.t), ...(S.esquives || []).map(e => e.t)];
    // A. la distance de frappe à chaque contact, avec et sans le jeu neutre
    const victime = t => { const a = S.attaques.find(a_ => Math.abs(a_.t - t) < 1e-9), e = (S.esquives || []).find(e_ => Math.abs(e_.t - t) < 1e-9);
      return a ? 1 - a.qui : e.victime; };
    const tir3 = t => !!S.attaques.find(a_ => Math.abs(a_.t - t) < 1e-9 && a_.genre === '3');
    const etat = t => { const J = posesV(t), v = victime(t); return {e: ecart(J)[0], v: monde(J[v], O.k.pelvis)}; };
    const avec = instants.map(etat);
    const tests = [];
    for (const m of NEU) tests.push((m.t0 + m.t1) / 2, m.t1 + 0.01);
    for (const w of TOU) tests.push((w.t0 + w.t1) / 2);
    const Ja = tests.map(t => { const J = posesV(t); return {e: ecart(J), n: [neutreMG(0, t), neutreMG(1, t)], th: angleTourneG(t)}; });
    const camA = TOU.map(w => { const t = (w.t0 + w.t1) / 2, C = camera3(t, tsDe(t)); return {p: C.p, piv: pivotG(t)}; });
    // B. les sauts : les deux pieds décollent (au milieu du saut) ; les pas
    o.sauts = NEU.filter(m => m.saut).map(m => { let T = (m.t0 + m.t1) / 2; const J = posesV(T)[m.qui];
      return {type: m.type, pieds: Math.min(...['ball_l', 'ball_r', 'foot_l', 'foot_r'].map(n => monde(J, O.k[n])[1] - (n.startsWith('ball') ? 0 : 0.07)))}; });
    // C. les pieds posés ne glissent pas : (1) la simulation au sol — la place d'un pied posé ne bouge pas (monde) ;
    //    (2) l'image : la cheville d'un pied posé (hors pas, hors saut) bouge peu, contre beaucoup sans les pas
    const nominal = {l: [0.12, 0], r: [-0.12, 0]};
    const placeSim = (k, t, pp, s) => { const B = corpsSolG(k, t), q = pp[s], a = q[3] || 0, n = nominal[s], c = Math.cos(a), sn = Math.sin(a);
      const lx = q[2] + c * n[0] + sn * n[1], lz = q[0] - sn * n[0] + c * n[1], C = Math.cos(B.psi), Sn = Math.sin(B.psi);
      return [B.X + C * lx + Sn * lz, B.Z - Sn * lx + C * lz]; };
    let glisseSim = 0, glisseImg = 0, glisseSans = 0, posesVues = 0, enLair = false;
    const dt = 1 / 240;
    const mesure = (avecPas) => {
      let g = 0;
      for (const k of [0, 1]) for (const sg of segmentsG(k)) {
        if (!NEU.some(m => m.qui === k && m.t0 < sg[1] && m.t1 > sg[0]) && !TOU.some(w => w.t0 < sg[1] && w.t1 > sg[0])) continue;
        let prev = null;
        for (let T = sg[0] + 0.12; T < sg[1] - 0.12; T += dt) {
          const pp = piedsPasG(k, T);
          // (hors de toute action où il est pris — son attaque, le coup qu'il reçoit, une esquive : le geste capté y bouge
          // les pieds lui-même — et hors des sauts)
          const actif = NEU.some(m => m.qui === k && T > m.t0 && T < m.t1 + 0.15) || TOU.some(w => T > w.t0 && T < w.t1);
          if (!pp || !actif || !libreSolG(k, T) || libreG(k, T) < 0.999 || hitStopG(T) !== T) { prev = null; continue; }
          const J = posesV(T)[k], cur = {};
          for (const s of ['l', 'r']) cur[s] = {lev: pp[s][1], sim: placeSim(k, T, pp, s), img: monde(J, O.k['foot_' + s]), sol: monde(J, O.k['ball_' + s])[1]};
          if (avecPas && pp.l[1] > 1e-6 && pp.r[1] > 1e-6) enLair = true;
          if (prev) for (const s of ['l', 'r']) if (cur[s].lev < 1e-6 && prev[s].lev < 1e-6 && Math.min(pp.w, prev.w) > 0.999) {
            if (avecPas) { glisseSim = Math.max(glisseSim, Math.hypot(cur[s].sim[0] - prev[s].sim[0], cur[s].sim[1] - prev[s].sim[1])); posesVues++; }
            // (à l'image : seulement quand la pointe du pied touche le parquet — le geste capté, lui, soulève parfois le pied)
            if (Math.max(cur[s].sol, prev[s].sol) > 0.035) continue;
            const v_ = Math.hypot(cur[s].img[0] - prev[s].img[0], cur[s].img[2] - prev[s].img[2]) / dt;
            if (v_ > g) { g = v_; if (avecPas) o.pire = {T, k, s, v: v_, drib: !!dribbleBandeauG(k, T), saut: !!sautNeutreG(k, T), lev: [pp.l[1], pp.r[1]]}; }
          }
          prev = Object.assign(cur, {w: pp.w});
        }
      }
      return g;
    };
    glisseImg = mesure(true);
    const pp0 = piedsPasG;
    piedsPasG = (k, x) => { const r = pp0(k, x); if (!r) return r; return {l: [0, r.l[1], 0, 0], r: [0, r.r[1], 0, 0], w: r.w}; };
    glisseSans = mesure(false);
    piedsPasG = pp0;
    Object.assign(o, {glisseSim, glisseImg, glisseSans, posesVues, enLair});
    // D. sans le jeu neutre : les mêmes instants
    S.neutre = []; S.tourne = []; reinit();
    const sans = instants.map(etat);
    const Js = tests.map(t => ecart(posesV(t)));
    const camS = TOU.map(w => { const t = (w.t0 + w.t1) / 2, C = camera3(t, tsDe(t)); return {p: C.p}; });
    S.neutre = NEU; S.tourne = TOU; reinit();
    o.contacts = avec.map((v, j) => ({t: instants[j], tir3: tir3(instants[j]), ecart: Math.abs(v.e - sans[j].e), victime: lenG(sbG(v.v, sans[j].v))}));
    o.recul = Ja.map((a, j) => ({ecart: a.e[0] - Js[j][0], attendu: a.n[0] + a.n[1], angle: a.e[1] - Js[j][1], th: a.th}));
    o.cam = camA.map((c, j) => { const a = Math.atan2(c.p[0] - c.piv, c.p[2]), b = Math.atan2(camS[j].p[0] - c.piv, camS[j].p[2]); return {d: a - b, th: TOU[j].angle}; });
    let gmin = 9;
    for (let t = S.rounds[0].t0; t < S.ko; t += 1 / 60) gmin = Math.min(gmin, ecart(posesV(t))[0]);
    o.gmin = gmin;
  } catch (x) { o.err = String(x.stack || x); }
  return o; })()`);
console.log(JSON.stringify(out));
"""


def lancer(S, d):
    if NODE is None:
        pytest.skip("node absent")
    (d / "S.json").write_text(json.dumps(dict(S, format="vertical", taille=[1080, 1920])), encoding="utf-8")
    (d / "c2d.js").write_text(T89.CODE2D, encoding="utf-8")
    (d / "c3d.js").write_text(T89.CODE3D, encoding="utf-8")
    (d / "cgl.js").write_text(T89.CODEGL, encoding="utf-8")
    h = T90.harnais()
    assert "FIXE" in h and "static now() { return FIXE; }" in h            # l'horloge est fixée
    (d / "h.mjs").write_text(h[:h.index("const out = R(")] + SORTIE, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "c2d.js"), str(d / "c3d.js"), str(d / "cgl.js"), str(d / "S.json"), T90.BIN3D, T90.BIN],
                       capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def scenes(tmp_path_factory):
    d1, d2 = tmp_path_factory.mktemp("gl1096a"), tmp_path_factory.mktemp("gl1096b")
    S1 = T94.avec_manques(d1)
    S2 = T86.dense()
    return [(S1, lancer(S1, d1)), (S2, lancer(S2, d2))]


def test_scene_distance_aux_contacts_et_recul_reel(scenes):
    for S, o in scenes:
        assert o["pret"] and o["err"] is None, o["err"]
        for c in o["contacts"]:                                              # le touché exactement à sa place, à chaque contact
            assert c["victime"] < 1e-6, c
            if not c["tir3"]:
                assert c["ecart"] < 1e-6, c                                  # la distance de frappe : exactement celle d'avant
            else:                                                            # (le tireur d'un 3 points : de son recul de tir, au plus)
                assert c["ecart"] <= V.NEUTRE_1096["tir3"]["max"] + 1e-6, c
        for r in o["recul"]:                                                 # ils reculent pour de vrai (le déplacement de la règle)
            assert abs(r["ecart"] - r["attendu"]) < 0.06, r
            assert abs(r["angle"] - r["th"]) < math.radians(2.5) or abs(abs(r["angle"] - r["th"]) - 2 * math.pi) < 0.05, r
        assert any(r["attendu"] > 0.5 for r in o["recul"])
        assert o["gmin"] > 0.3                                               # jamais l'un dans l'autre


def test_scene_tournoiement_et_camera(scenes):
    vus = 0
    for S, o in scenes:
        assert len(o["cam"]) == len(S["tourne"])
        for c in o["cam"]:
            vus += 1
            assert abs(abs(c["d"]) - 0.7 * abs(c["th"])) < math.radians(3) and c["d"] * c["th"] > 0, c   # la caméra suit (70 %)
    assert vus >= 2


def test_scene_sauts_et_pieds_sans_glissade(scenes):
    for S, o in scenes:
        assert o["sauts"]
        for s in o["sauts"]:
            assert s["pieds"] > 0.03, s                                      # les deux pieds ont quitté le parquet
        assert not o["enLair"]                                               # jamais deux pieds en l'air en marchant
        assert o["posesVues"] > 100
        assert o["glisseSim"] < 1e-4, o["glisseSim"]                         # un pied posé garde sa place au sol (simulation)
        # à l'image : la cheville d'un pied posé au parquet bouge peu (le geste capté respire) — sans les pas, elle glisse
        # (ce qui reste vient du geste capté lui-même, qui déplace un peu ses pieds : la garde qui sautille, le dribble —
        # 1,3 m/s au plus ici ; le déplacement du corps, lui, est entièrement compensé : sans les pas, 2 à 3 fois plus)
        assert o["glisseImg"] < 1.5 and o["glisseSans"] > 2 * o["glisseImg"], (o["glisseImg"], o["glisseSans"], o.get("pire"))
