# -*- coding: utf-8 -*-
"""Paquet 1090 (19/12/2026, Lucas : « Il faut changer le bruit des coups et des paniers. Il faut retrouver les sons du
basket. ») — les bruitages des vidéos duel SONNENT BASKET d'abord (basket/video_duel.py : sons_basket_1090 et les sons
_f_*_1090, branchés dans effets_son ; la version courte reprend le même bus d'effets).

Vérifié ici, sans réseau ni navigateur (on ne peut pas écouter : on mesure), sur le petit match du test 1084 (2 et
3 points, dunk, contre, lancers) : la part BASKET du bus des effets (effets_son moins effets_son sans les sons basket,
tout le reste est linéaire et identique) — un « swish » qui démarre à l'instant de chaque panier (≤ 15 ms), dans les
aigus, dont le centre GLISSE vers le grave, qui dure 150 à 300 ms ; le CERCLE sur le dunk (partiels inharmoniques de
400 à 2 500 Hz qui résonnent) ; le smack puis le rebond du contre ; les REBONDS du dribble aux instants de la scène
(bandeaux sur le tempo, dribble court du 3 points) avec la résonance du ballon (120–300 Hz) ; les impacts de combat
ATTÉNUÉS d'environ 10 dB (sauf le K.O., inchangé) et sous le basket ; les niveaux du mélange (−16 à −14 LUFS, crête
≤ −2 dBFS, vraie crête ≤ −1 dB) ; le déterminisme. Tout en mémoire, pas de yaml/PIL/sklearn/scipy."""
import os
import sys

import pytest

np = pytest.importorskip("numpy")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402
import test_video_duel_son_1088 as T88  # noqa: E402  (onsets : la montée d'enveloppe la plus forte)

SR = 48000


@pytest.fixture(scope="module")
def bus(tmp_path_factory):
    """Le bus des effets du petit match : normal, sans les sons basket, sans les coups, coups à plein niveau (1088)."""
    S = T84.preparer(tmp_path_factory.mktemp("son1090"))[1]
    n = -(-(int(S["duree"] * SR) + SR // 2) // 4800) * 4800
    mp = pytest.MonkeyPatch()
    try:
        fx = V.effets_son(S, n, SR)
        mp.setattr(V, "sons_basket_1090", lambda *a, **k: None)
        sans_basket = V.effets_son(S, n, SR)
        mp.undo()
        # 1095 : les coups de combat passent par _f_coup_1095 (qui reprend _f_coup_1088 pour le 3 points, le dunk et le
        # lancer franc) : c'est lui qu'on coupe pour isoler les coups
        orig = V._f_coup_1095
        mp.setattr(V, "_f_coup_1095", lambda *a, **k: orig(*a, **k) * 0.0)          # même tirage aléatoire, son nul
        # 1097 : les coups de la bande-son sont maintenant coup_combat_1097 (« punchy ») : coupé de la même façon
        orig97 = V.coup_combat_1097
        mp.setattr(V, "coup_combat_1097", lambda *a, **k: orig97(*a, **k) * 0.0)
        sans_coups = V.effets_son(S, n, SR)
        mp.undo()
        mp.setattr(V, "IMPACT_COMBAT_1090", 1.0)
        coups_pleins = V.effets_son(S, n, SR)
        mp.undo()
        orig_r = V._f_rebond_1090
        mp.setattr(V, "_f_rebond_1090", lambda *a, **k: orig_r(*a, **k) * 0.0)
        sans_rebonds = V.effets_son(S, n, SR)
    finally:
        mp.undo()
    return S, fx, fx - sans_basket, fx - sans_coups, coups_pleins - sans_coups, fx - sans_rebonds


def bande(x, lo, hi):
    m = x.mean(axis=1) if x.ndim == 2 else x
    return V._s_filtre(np.asarray(m, np.float64), SR, lo=lo, hi=hi)


def energie(x, a, b):
    seg = x[int(a * SR):int(b * SR)]
    return float((np.asarray(seg, np.float64) ** 2).mean()) + 1e-20


def centroide(x, a, b, lo=1500, hi=12000):
    m = x.mean(axis=1) if x.ndim == 2 else x
    seg = m[int(a * SR):int(b * SR)] * np.hanning(int(b * SR) - int(a * SR))
    X = np.abs(np.fft.rfft(seg)) ** 2
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    k = (f >= lo) & (f <= hi)
    return float((X[k] * f[k]).sum() / X[k].sum())


def onset_bas(x, t, fen=0.04):
    """l'écart (ms) entre t et la plus forte montée de l'enveloppe GRAVE (80–400 Hz) à ±fen."""
    e = np.sqrt(V._s_moy(bande(x, 80, 400) ** 2, int(0.003 * SR)))
    pas = int(0.0005 * SR)
    env = 20 * np.log10(e[::pas] + 1e-3 * e.max() + 1e-12)                  # plancher : −60 dB sous le plus fort
    flux = env - np.r_[np.full(6, env[0]), env[:-6]]
    i0, i1 = int((t - fen) * SR / pas), int((t + fen) * SR / pas)
    return (i0 + int(np.argmax(flux[i0:i1]))) * pas / SR * 1000 - t * 1000


# ------------------------------------------------------------------ 1. le swish après chaque panier
def test_swish_a_chaque_panier(bus):
    S, fx, basket, _, _, _ = bus
    paniers = [a for a in S["attaques"] if a["pts"] > 0 and a["genre"] in ("2", "3", "lf")]
    assert paniers
    ecarts = T88.onsets(basket, [a["t"] for a in paniers])
    assert np.abs(ecarts).max() < 15, ecarts                                   # le swish démarre au panier
    assert np.abs(T88.onsets(fx, [a["t"] for a in paniers])).max() < 15       # et c'est lui qu'on entend d'abord
    for a in paniers:
        t = a["t"]
        aigu = bande(basket, 2000, 9000)
        assert energie(aigu, t, t + 0.12) > 10 * energie(aigu, t - 0.05, t - 0.005), a        # le swish arrive au panier
        assert centroide(basket, t + 0.005, t + 0.06) > centroide(basket, t + 0.09, t + 0.16) + 250, a   # il glisse vers le grave
        e = np.sqrt(V._s_moy(aigu ** 2, int(0.01 * SR)))
        pic = e[int(t * SR):int((t + 0.06) * SR)].max()
        fin = int(t * SR) + int(np.argmax(e[int(t * SR):int((t + 0.5) * SR)] < pic * 10 ** (-24 / 20)))
        assert 0.12 <= fin / SR - t <= 0.32, (a, fin / SR - t)                  # 150 à 250 ms environ (−24 dB)


def test_trois_points_plus_long_et_plus_gros(bus):
    S, _, basket, _, _, _ = bus
    a3 = [a for a in S["attaques"] if a["genre"] == "3" and a["pts"] > 0]
    a2 = [a for a in S["attaques"] if a["genre"] == "2" and a["pts"] > 0]
    assert a3 and a2
    aigu = bande(basket, 1500, 9000)
    e3 = np.mean([energie(aigu, a["t"], a["t"] + 0.25) for a in a3])
    e2 = np.mean([energie(aigu, a["t"], a["t"] + 0.25) for a in a2])
    assert e3 > e2                                                             # gros swish
    for a in a3:                                                               # le ballon qui vole avant le panier
        vol = V.vol_1090(a)
        assert energie(bande(basket, 500, 2500), a["t"] - vol * 0.6, a["t"] - 0.015) > 1e-4 * energie(aigu, a["t"], a["t"] + 0.1)


# ------------------------------------------------------------------ 2. le cercle, le contre, les rebonds
def test_cercle_metallique_sur_le_dunk(bus):
    S, fx, basket, _, _, reb = bus
    # 1092 : le dribble du 3 points suivant (fenêtre prise sur le plan précédent) peut tomber dans la résonance du
    # cercle : on la mesure sans les rebonds de ballon (mesurés à part, test des rebonds)
    basket = basket - reb
    dunks = [a for a in S["attaques"] if a["genre"] == "dunk"]
    assert dunks
    for a in dunks:
        t = a["t"]
        assert abs(T88.onsets(basket, [t])[0]) < 15
        m = basket.mean(axis=1)[int((t + 0.06) * SR):int((t + 0.56) * SR)]
        X = np.abs(np.fft.rfft(m * np.hanning(len(m))))
        f = np.fft.rfftfreq(len(m), 1 / SR)
        dans = X[(f >= 380) & (f <= 2600)] ** 2
        assert dans.sum() > 0.6 * (X[(f >= 80) & (f <= 9000)] ** 2).sum()    # la résonance est dans 400–2 500 Hz
        # les partiels : plusieurs pics nets, pas une série harmonique
        bande_ = (f >= 380) & (f <= 2600)
        fb, xb = f[bande_], X[bande_]
        pics = []
        for i in np.argsort(xb)[::-1]:
            if all(abs(fb[i] - p) > 60 for p in pics):
                pics.append(fb[i])
            if len(pics) == 5:
                break
        pics = sorted(pics)
        assert pics[-1] - pics[0] > 900
        rapports = [p / pics[0] for p in pics[1:]]
        assert any(abs(r - round(r)) > 0.08 for r in rapports), pics           # inharmonique
        # elle résonne (amortie) : encore présente 0,3 s après, plus faible qu'au début
        bb = bande(basket, 380, 2600)
        assert energie(bb, t + 0.02, t + 0.1) > energie(bb, t + 0.3, t + 0.4) > energie(bb, t + 0.02, t + 0.1) * 1e-3


def test_contre_smack_puis_rebond(bus):
    S, _, basket, _, _, _ = bus
    contres = [a for a in S["attaques"] if a["genre"] == "contre"]
    assert contres
    for a in contres:
        t = a["t"]
        assert abs(T88.onsets(basket, [t])[0]) < 15                            # le smack, sec, à l'instant
        bas = bande(basket, 100, 350)
        assert energie(bas, t + 0.24, t + 0.42) > 4 * energie(bas, t + 0.12, t + 0.22)   # le ballon retombe et rebondit


def test_rebonds_du_dribble_aux_instants_de_la_scene(bus):
    S, fx, basket, _, _, rebonds = bus
    # 1095 (20/12/2026) : la nouvelle musique est à 156 BPM (BPM_1095) — les dribbles des bandeaux suivent son tempo
    noire = 60.0 / V.BPM_1095
    temps = []
    for r in S["rounds"]:                                                      # les bandeaux : sur le tempo
        t = r["t0"] + noire
        # 1092 : un 3 points peut prendre la fin du bandeau (fenetres_tir3_1092) : les dribbles du bandeau s'arrêtent là
        while t < min(r["t_combat"], V.debut_combat_1092(S, r)) - 0.12:
            temps.append(t)
            t += noire
    t3 = [t for a in S["attaques"] if a["genre"] == "3" for t in V.tir3_1090(a)[0]]
    assert temps and t3
    for t in temps:
        assert abs(onset_bas(rebonds, t)) < 15, t
        assert energie(bande(rebonds, 80, 400), t, t + 0.06) > 20 * energie(bande(rebonds, 80, 400), t - 0.05, t - 0.005)
        x = rebonds.mean(axis=1)[int(t * SR):int((t + 0.08) * SR)]
        X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
        f = np.fft.rfftfreq(len(x), 1 / SR)
        assert X[(f >= 110) & (f <= 320)].sum() > X[(f >= 320) & (f <= 1000)].sum()   # la résonance du ballon gonflé
    for t in t3:                                                               # le dribble court avant le 3 points
        assert abs(onset_bas(rebonds, t)) < 15, t
    # les instants du 3 points : les fractions de la scène (TIR3_1090), dans la fenêtre d'avant le lâcher
    for a in S["attaques"]:
        if a["genre"] == "3":
            reb, tp = V.tir3_1090(a)
            assert all(a["t0"] <= t < tp <= a["t"] - V.vol_1090(a) for t in reb)


# ------------------------------------------------------------------ 3. le combat (1095 : à plein niveau), le K.O.
def test_impacts_de_combat_attenues_sauf_ko(bus):
    """1095 (20/12/2026, Lucas : « Il faut améliorer le son des attaques […] Inspire-toi des matchs de basket et des jeux
    de combat. ») — adaptation justifiée : en 1090 les coups de combat étaient un accent discret (−10 dB) ; Lucas veut
    maintenant qu'ils CLAQUENT comme dans un jeu de combat (IMPACT_COMBAT_1095 = 1, plus d'atténuation), la couche basket
    restant PAR-DESSUS pour les paniers. Vérifié : IMPACT_COMBAT_1090 ne s'applique plus aux coups ; sur chaque panier
    à 2 points, le coup domine le grave-médium (80–1 000 Hz : le « thump ») et le basket reste bien présent dans l'aigu
    (2–9 kHz : le swish, au moins un quart de l'énergie du coup) ; le K.O. est sur la piste des coups (plein niveau)."""
    S, fx, basket, coups, coups_pleins, _ = bus
    assert V.IMPACT_COMBAT_1095 == 1.0
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    assert "* IMPACT_COMBAT_1095" in src and "_f_coup_1088(rc, sr, g_, v_, p) * IMPACT_COMBAT_1090" not in src
    for a in S["attaques"]:
        if a["genre"] == "2" and a["pts"] > 0 and not a.get("super"):         # (la boule de feu a son propre son)
            t = a["t"]
            assert energie(bande(coups, 80, 1000), t, t + 0.2) > energie(bande(basket, 80, 1000), t, t + 0.2), a
            assert energie(bande(basket, 2000, 9000), t, t + 0.2) > 0.25 * energie(bande(coups, 2000, 9000), t, t + 0.2), a
    ko = V.impact_ko_1097(S)                                                # 1097 : le coup final du finish
    assert abs(T88.onsets(fx, [ko])[0]) < 15                                # le K.O. claque à son instant


# ------------------------------------------------------------------ 4. niveaux, déterminisme, version courte
def test_niveaux_et_determinisme(bus):
    S, fx, _, _, _, _ = bus
    V._PISTES_1088.clear()
    x = V.bande_son(S)
    assert -16.0 <= V.lufs(x, SR) <= -14.0
    assert float(np.abs(x).max()) <= 10 ** (V.CRETE_DB / 20) + 1e-6
    assert 20 * np.log10(float(V._s_crete_vraie(np.asarray(x, np.float64)).max())) <= -1.0
    assert np.array_equal(V.effets_son(S, len(fx), SR), fx)                   # même scénario = même son
    sons = (V._f_swish_1090(V._rng_coup(7, 1), SR, 0.2), V._f_cercle_1090(V._rng_coup(7, 2), SR), V._f_rebond_1090(V._rng_coup(7, 3), SR),
            V._f_smack_1090(V._rng_coup(7, 4), SR), V._f_panneau_1090(V._rng_coup(7, 5), SR), V._f_lacher_1090(V._rng_coup(7, 6), SR))
    for s in sons:
        assert np.isfinite(s).all() and 0.5 <= float(np.abs(s).max()) <= 1.0 + 1e-9
    assert np.array_equal(V._f_swish_1090(V._rng_coup(7, 1), SR, 0.2), sons[0])


def test_regle_documentee_et_synthese_seule():
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    i = src.index("# 1090 (19/12/2026, Lucas : « Il faut changer le bruit des coups et des paniers.")
    bloc = src[i:src.index("def effets_son(S, n, sr=48000):")]
    for mot in ("SWISH", "CERCLE", "PANNEAU", "SMACK", "DRIBBLES", "COMBAT", "−10 dB", "aucun échantillon"):
        assert mot in bloc, mot
    assert "open(" not in bloc and "wave" not in bloc and "urlopen" not in bloc
    assert "sons_basket_1090(B, S, i, a, rc, pan, sr)" in src and "IMPACT_COMBAT_1090" in src
