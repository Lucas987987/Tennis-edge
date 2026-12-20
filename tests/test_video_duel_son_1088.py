# -*- coding: utf-8 -*-
"""Paquet 1088 (19/12/2026, Lucas : « Il faudrait voir pour améliorer la musique et un peu les bruitages. ») — la
bande-son des vidéos duel, refaite (basket/video_duel.py : sections_son, musique, effets_son, foule_son, mixer_son,
bande_son ; basket/video_duel_court.py : son_court).

Vérifié ici, sans réseau ni navigateur (on ne peut pas écouter : on mesure) : le DÉTERMINISME (même scénario = même son,
au bit près) ; les NIVEAUX (−16 à −14 LUFS intégrés, crête ≤ −2 dBFS, crête vraie sous le plafond, pas d'écrêtage) ;
l'énergie de la musique qui MONTE d'un round à l'autre ; le spectre sans trou ni excès de sub ; la STÉRÉO (ni mono, ni
opposition de phase, foule large) ; l'ALIGNEMENT des transitoires sur les instants des coups (< 15 ms, bus des effets et
mélange) ; la structure du morceau calée sur le montage (temps forts aux rounds, gel, ralenti, drop au K.O.) ; la
version courte remixée sans clic aux raccords (fondu enchaîné), au même niveau.
Aucun fichier écrit (tout en mémoire), pas de yaml/PIL/sklearn/scipy."""
import os
import sys

import pytest

np = pytest.importorskip("numpy")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import video_duel_court as VC  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match du test 1084 : 2, 3 points, dunk, contre, lancers, gel, ralenti)

SR = 48000


@pytest.fixture(scope="module")
def duel(tmp_path_factory):
    """Le petit match du test 1084 (fichiers dans tmp_path), sa bande-son calculée DEUX FOIS (la première peut venir du
    cache, déjà calculée par le test 1086 ; cache vidé avant la seconde) et ses pistes."""
    # 1093 (19/12/2026) : ce fichier vérifie la structure de 1088 (ralenti = « break ») : le super tir (qui prend la
    # place du ralenti) est coupé pour ce match ; sa structure (coupure puis drop) est vérifiée par le test 1093
    mp = pytest.MonkeyPatch()
    mp.setattr(V, "SUPER_TIR_1093", False)
    try:
        S = T84.preparer(tmp_path_factory.mktemp("duel_son"))[1]
    finally:
        mp.undo()
    x1 = np.array(V.bande_son(S), copy=True)
    V._PISTES_1088.clear()
    x2 = V.bande_son(S)
    return S, x1, x2, V.pistes_son(S)


def onsets(y, temps, fen=0.04):
    """Les écarts (ms) entre chaque instant et la plus forte montée de l'enveloppe aiguë (> 3 kHz, RMS 2 ms) à ±fen."""
    m = y.mean(axis=1) if y.ndim == 2 else y
    h = V._s_filtre(np.asarray(m, np.float64), SR, lo=3000)
    e = np.sqrt(V._s_moy(h * h, int(0.002 * SR)))
    pas = int(0.0005 * SR)
    env = 20 * np.log10(e[::pas] + 1e-9)
    flux = env - np.r_[np.full(4, env[0]), env[:-4]]
    out = []
    for t in temps:
        i0, i1 = int((t - fen) * SR / pas), int((t + fen) * SR / pas)
        out.append((i0 + int(np.argmax(flux[i0:i1]))) * pas / SR * 1000 - t * 1000)
    return np.array(out)


def lufs_sur(y, morceaux):
    seg = [y[int(a * SR):int(b * SR)] for a, b in morceaux if b - a > 0.05]
    return V.lufs(np.concatenate(seg), SR)


# ------------------------------------------------------------------ 1. déterminisme
def test_meme_entree_meme_son(duel):
    S, x1, x2, P = duel
    assert x1.shape == x2.shape and x1.dtype == x2.dtype and np.array_equal(x1, x2)
    assert V.bande_son(S) is x2                                              # en cache : calculée une fois par match
    # une autre graine (autre match) : d'autres variations
    fx = V.effets_son(dict(S, id="AUTRE_MATCH"), P["n"], SR)
    assert not np.allclose(fx, P["effets"] / P["gains"]["effets"], atol=1e-4)


# ------------------------------------------------------------------ 2. niveaux, écrêtage, spectre, stéréo
def test_niveaux_et_stereo(duel):
    S, _, x, P = duel
    assert x.ndim == 2 and x.shape[1] == 2 and x.shape[0] >= int(S["duree"] * SR) and np.isfinite(x).all()
    assert -16.0 <= V.lufs(x, SR) <= -14.0
    plafond = 10 ** (V.CRETE_DB / 20)
    assert float(np.abs(x).max()) <= plafond + 1e-6
    assert float(V._s_crete_vraie(np.asarray(x, np.float64)).max()) <= plafond                      # crête vraie (×4)
    assert np.mean(np.abs(x) >= plafond * 0.999) < 1e-4                                            # pas d'écrêtage
    # spectre : rien d'écrasant sous 40 Hz, pas de trou de 63 Hz à 8 kHz
    N = V._s_long(len(x))
    X = np.abs(np.fft.rfft(np.asarray(x, np.float64).mean(axis=1), N)) ** 2
    f = np.fft.rfftfreq(N, 1 / SR)
    b = {fc: 10 * np.log10(X[(f >= fc / 2 ** 0.5) & (f < fc * 2 ** 0.5)].sum() + 1e-30) for fc in (31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000)}
    haut = max(b.values())
    assert b[31.5] <= b[63] - 2
    assert all(b[fc] >= haut - 28 for fc in (63, 125, 250, 500, 1000, 2000, 4000, 8000)), b
    assert b[8000] <= haut - 6                                                                     # pas d'aigus agressifs
    # stéréo : ni mono, ni opposition de phase ; la foule est large
    c = np.corrcoef(x[:, 0], x[:, 1])[0, 1]
    assert 0.5 < c < 0.97
    assert abs(np.corrcoef(P["foule"][:, 0], P["foule"][:, 1])[0, 1]) < 0.4
    # chaque bus à sa sonie avant le mélange
    for k, cible in V.NIVEAUX_BUS_1088.items():
        assert abs(V._s_lufs(P[k], SR) - cible) < 0.2, k


def test_l_energie_monte_d_un_round_a_l_autre(duel):
    # quatre couplets de même durée (énergies des rounds 1 à 4) : couches et volume en plus à chaque round
    E = [s["E"] for s in V.sections_son(duel[0]) if s["genre"] == "round"]
    niveaux = sorted(set(E))[:4]
    assert len(niveaux) == 4
    secs = [{"genre": "round", "t0": 3.3 * k, "t1": 3.3 * (k + 1), "ancre": 3.3 * k, "E": e} for k, e in enumerate(niveaux)]
    m = V.musique(secs, int(13.4 * SR), 77, SR)
    mus = [lufs_sur(m, [(3.3 * k + 0.3, 3.3 * (k + 1))]) for k in range(4)]
    assert all(b > a + 0.8 for a, b in zip(mus, mus[1:])), mus
    # dans la vraie bande-son : le 4e round plus fort que le 1er, le ralenti est un break (plus calme), silence tendu
    # avant le K.O. puis le drop
    S, _, x, P = duel
    secs = V.sections_son(S)
    par_round = []
    for r in (S["rounds"][0], S["rounds"][3]):
        M = [(max(s["t0"], r["t_combat"]), s["t1"]) for s in secs
             if s["genre"] in ("round", "montee") and s["t0"] < r["t_fin"] and s["t1"] > r["t_combat"]]
        par_round.append(lufs_sur(P["musique"], M))
    assert par_round[1] > par_round[0] + 2, par_round
    ral = S["ralenti"]
    assert lufs_sur(x, [(ral["t0"], ral["t1"])]) < V.lufs(x, SR) - 1.5
    tf = S["rounds"][-1]["t_fin"]
    F = S.get("finish")
    if F:                                                # 1097 : le drop du combo, le silence tendu, puis le stinger du K.O.
        fort = [(F["coups"][0]["t"] + 0.05, F["silence"][0]), (F["ko_txt"], F["ko_txt"] + 1.0)]
        assert lufs_sur(P["musique"], [(tf + 0.1, F["coups"][0]["t"] - 0.01)]) < lufs_sur(P["musique"], fort) - 10
    else:
        assert lufs_sur(P["musique"], [(tf + 0.1, S["ko"] + 0.3)]) < lufs_sur(P["musique"], [(S["ko"] + 0.35, S["carte"])]) - 10


# ------------------------------------------------------------------ 3. alignement des coups
def test_transitoires_sur_les_coups(duel):
    S, _, x, P = duel
    temps = [a["t"] for a in S["attaques"]]
    e_fx = onsets(P["effets"], temps)
    e_mix = onsets(x, temps)
    assert np.abs(e_fx).max() < 15, e_fx
    assert np.abs(e_mix).max() < 15, e_mix
    # le coup tombe du côté du joueur touché (côté 0 à gauche)
    for a in S["attaques"]:
        if a["genre"] in ("2", "dunk"):
            i = int(a["t"] * SR)
            seg = P["effets"][i:i + int(0.03 * SR)].astype(np.float64)
            g, d = np.sqrt((seg[:, 0] ** 2).mean()), np.sqrt((seg[:, 1] ** 2).mean())
            assert (d > g) if a["qui"] == 0 else (g > d), a


# ------------------------------------------------------------------ 4. la structure calée sur le montage
def test_structure_du_morceau(duel):
    S = duel[0]
    secs = V.sections_son(S)
    assert secs[0]["t0"] == 0 and secs[0]["genre"] == "accroche" and secs[0].get("boom")          # drop immédiat
    for a, b in zip(secs, secs[1:]):
        assert abs(a["t1"] - b["t0"]) < 1e-3                                                      # sans trou ni chevauchement
    assert all(s["ancre"] <= s["t0"] + 1e-6 for s in secs)
    par_t0 = {round(s["t0"], 3): s for s in secs}
    for r in S["rounds"]:
        s = par_t0[round(r["t0"], 3)]
        assert s["genre"] == "round" and s["ancre"] == s["t0"] and s.get("crash")                 # chaque round sur un temps fort
    E = [par_t0[round(r["t0"], 3)]["E"] for r in S["rounds"][:4]]
    assert E == sorted(E) and E[0] < E[-1]
    g, ral = S["gel"], S["ralenti"]
    assert par_t0[round(g["t0"], 3)]["genre"] == "pause" and par_t0[round(g["t1"], 3)].get("boom")   # gel, puis drop
    assert par_t0[round(ral["t0"], 3)]["genre"] == "break"
    F = S.get("finish")
    if F:                                                # 1097 : le drop au premier coup du combo, silence tendu, stinger
        d = par_t0[round(F["coups"][0]["t"], 3)]
        assert d["genre"] == "drop" and d.get("crash") and d["prog"] == "epique"
        assert par_t0[round(F["silence"][0], 3)]["genre"] == "tension" and par_t0[round(F["tc"], 3)]["stinger"] == F["ko_txt"]
    else:
        d = par_t0[round(S["ko"] + 0.35, 3)]
        assert d["genre"] == "drop" and d.get("boom") and d["prog"] == "epique"
    assert any(s["genre"] == "montee" and abs(s["t1"] - S["rounds"][-1]["t_fin"]) < 1e-3 for s in secs)
    assert secs[-1]["genre"] == "fin" and secs[-1]["t0"] == S["fin"]


def test_musique_temps_forts_et_grille():
    # une petite structure : un round, une transition, un drop ; la grosse caisse tombe sur chaque temps fort
    secs = [{"genre": "round", "t0": 0.5, "t1": 2.6, "ancre": 0.5, "E": 3.0, "crash": True},
            {"genre": "transition", "t0": 2.6, "t1": 3.4, "ancre": 2.6, "E": 3.0},
            {"genre": "drop", "t0": 3.4, "t1": 5.5, "ancre": 3.4, "E": 4.5, "crash": True, "boom": True, "prog": "epique"}]
    n = 6 * SR
    m1 = V.musique(secs, n, 1234, SR)
    assert m1.shape == (n, 2) and np.isfinite(m1).all()
    bas = V._s_filtre(m1.mean(axis=1), SR, lo=30, hi=150)
    e = np.sqrt(V._s_moy(bas ** 2, int(0.004 * SR)))
    for t in (0.5, 3.4):
        i = int(t * SR)
        avant, apres = e[i - int(0.06 * SR):i - int(0.01 * SR)].mean(), e[i + int(0.01 * SR):i + int(0.05 * SR)].max()
        assert apres > 3 * avant, t                                                               # le temps fort, à l'instant dit
    assert abs(onsets(m1, [3.4])[0]) < 15


# ------------------------------------------------------------------ 5. la version courte : remixée, sans clic
def test_version_courte_sans_clic(duel):
    S, _, x, P = duel
    plan = VC.plan_court(S)
    y = VC.son_court(S, plan, x)
    L = [int(round(p["n"] * SR / V.IPS)) for p in plan["plans"]]
    assert y.shape == (sum(L), 2) and np.isfinite(y).all()
    assert abs(V.lufs(y, SR) - V.LUFS_CIBLE) < 0.6 and float(np.abs(y).max()) <= 10 ** (V.CRETE_DB / 20) + 1e-6
    # aucun saut aux raccords : la plus grande marche d'un échantillon au suivant à ±1 ms du raccord n'est pas plus
    # grande que dans les 24 ms autour (le crash et le temps fort du raccord ont des attaques de 1,5 à 2 ms)
    d1 = np.abs(np.diff(np.asarray(y, np.float64), axis=0)).max(axis=1)
    o = 0
    for n_ in L[:-1]:
        o += n_
        ici = d1[o - 48:o + 48].max()
        autour = max(d1[o - 1200:o - 48].max(), d1[o + 48:o + 1200].max())
        assert ici <= 1.5 * autour + 1e-6, (o / SR, ici, autour)
    # les tranches : fondu enchaîné (même un signal continu qui saute d'un plan à l'autre ne claque pas)
    t = np.arange(int(S["duree"] * SR) + SR // 2) / SR
    pl = plan["plans"]
    coupe = (pl[0]["t1"] + pl[1]["t0"]) / 2                                           # entre deux plans : le saut tombe au raccord
    marche = np.stack([np.where(t < coupe, 0.5, -0.5)] * 2, axis=1)
    z = VC._tranches(marche, plan["plans"], SR, int(VC.FONDU_SON * SR))
    assert np.abs(np.diff(z, axis=0)).max() < 0.01 and 0.005 <= VC.FONDU_SON <= 0.010
    assert z[0, 0] == 0.5 and z[-1, 0] == -0.5
    # la musique repart sur un temps fort à chaque raccord (masqué), le drop du K.O. reste sur l'image
    secs = VC.sections_courtes(S, plan)
    debuts = np.cumsum([0] + L[:-1]) / SR
    for k, o_ in enumerate(debuts[1:], 1):
        s = next(s for s in secs if abs(s["t0"] - o_) < 1e-3)
        assert abs(s["ancre"] - o_) < 1e-3 and (s.get("coupe") or s.get("crash")), s
    t_drop = S["finish"]["coups"][0]["t"] if S.get("finish") else S["ko"] + 0.35   # 1097 : le drop du combo du finish
    ko = next((o_ + t_drop - p["t0"]) for o_, p in zip(debuts, plan["plans"]) if p["t0"] <= t_drop < p["t1"])
    assert any(s["genre"] == "drop" and abs(s["t0"] - ko) < 1e-3 and (s.get("boom") or S.get("finish") and s.get("crash")) for s in secs)
    # les coups de la version courte sont à leur place
    att = [o_ + a["t"] - p["t0"] for o_, p in zip(debuts, plan["plans"]) for a in S["attaques"] if p["t0"] <= a["t"] < p["t1"] - 0.05]
    assert set(np.round(att, 3)) <= set(np.round(VC.impacts_courts(S, plan), 3))
    assert att and np.abs(onsets(y, att)).max() < 15
    # un autre son (essai) : simplement découpé et remis au niveau
    autre = np.stack([np.sin(2 * np.pi * 220 * t), np.sin(2 * np.pi * 330 * t)], axis=1).astype(np.float32) * 0.3
    w = VC.son_court(S, plan, autre)
    assert w.shape == y.shape and abs(V.lufs(w, SR) - V.LUFS_CIBLE) < 1.0


def test_bande_son_originale_et_documentee():
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    bloc = src[src.index("# 1088 (19/12/2026"):src.index("def scenes(S):")]
    assert "BPM_1088 = 145" in bloc and "aucun échantillon" in bloc and "wave.open" not in bloc and "urlopen" not in bloc
    assert ".wav'" not in bloc and "open(" not in bloc                                    # rien n'est lu : tout est synthétisé
    court = open(os.path.join(R, "basket", "video_duel_court.py"), encoding="utf-8").read()
    assert "1088" in court and "sections_courtes" in court
