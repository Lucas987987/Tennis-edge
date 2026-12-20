# -*- coding: utf-8 -*-
"""Paquet 1097 (20/12/2026, Lucas, sur la 1096 : « Il faut améliorer le K.O. de la fin. C'est mieux pour le son mais ça
ne fait pas assez combat. ») — la vidéo Duel basket :

1. LE FINISH (basket/video_duel.py, règle avant FINISH_1097 ; scène gl : bloc scenegl3) : combo de 3 coups captés (jab,
   droit, coup de pied circulaire) quand le temps le permet, réduit à 2 sinon (le ralenti, le gel et le K.O. restent),
   compteur « COMBO ×2 / ×3 » ; les instants des paniers et le chrono affiché ne bougent pas ; la courbe du temps
   (micro-gels, ralenti extrême, gel de 0,4 s, sortie au ralenti) ; dans node (HORLOGE FIXÉE) : chaque coup touche à son
   instant, le perdant projeté décolle, retombe, rebondit, glisse et reste à terre (jamais sous le parquet), l'image est
   figée pendant le gel, la caméra serre sur l'impact, suit le perdant puis revient sur le gagnant, la victoire captée,
   « K.O. » qui claque (échelle 3 → 1 en 0,15 s) ;
   le son du K.O. : silence tendu avant le coup final, whoosh grave qui monte, impact (sub-grave), stinger (accord +
   taiko + cuivres, rien de tonal aigu), clameur maximale, fanfare de victoire sous la fiche.
2. LES COUPS « PUNCHY » (coup_combat_1097) : couche smack courte (1–4 kHz, < 15 ms), aucun partiel au-dessus de 1 kHz tenu
   plus de 40 ms, attaque plus raide, queue courte, double impact des coups lourds, trois poids distincts, ducking de
   −10 à −12 dB pendant 120 ms.
Pas de réseau, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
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
import test_video_duel_1094 as T94  # noqa: E402  (le match avec tirs manqués)
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes)
import test_mouvements_duel_1090 as T90  # noqa: E402  (harnais node à horloge fixée, mouvements du duel branchés)

NODE = shutil.which("node")
SR = 48000
SONS = ("direct", "crochet", "coude", "pied", "genou", "contre", "3", "dunk", "lf", "ko")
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
    """Les partiels au-dessus de f_min tenus plus de duree s (le détecteur étalonné de 1096)."""
    return V.composantes_tonales_1093(colle(x), SR, n=1024, pas=128, f_min=f_min, duree_max=duree, demi_voisinage=6)


def peigne(x, d=0.1):
    m = np.asarray(x[:int(d * SR)], np.float64)
    c = np.abs(np.fft.irfft(np.log(np.abs(np.fft.rfft(m, 16384)) + 1e-9)))
    q = np.arange(len(c)) / SR
    k = (q > 0.0015) & (q < 0.02)
    return float(c[k].max() / np.median(c[k]))


def coup(f, son, k, p=1.0):
    return f(V._rng_coup(1097, k, SONS.index(son)), SR, son, None, p)


def env(x, ms=0.25):
    return np.sqrt(V._s_moy(np.asarray(x, np.float64) ** 2, max(1, int(ms * 1e-3 * SR))))


def attaque(x):
    """Le temps (s) pour atteindre la moitié de la crête de l'enveloppe (0,25 ms) depuis le début du son."""
    e = env(x)
    return int(np.argmax(e > 0.5 * e.max())) / SR


def bande_15ms(x):
    b = V._s_filtre(np.asarray(x, np.float64), SR, lo=1000, hi=4000)
    return 10 * math.log10((b[:int(0.015 * SR)] ** 2).sum() / ((np.asarray(x) ** 2).sum() + 1e-12))


def rms_db(x, a, b, lo=None, hi=None):
    y = np.asarray(x, np.float64)
    y = y.mean(axis=1) if y.ndim == 2 else y
    y = y[int(a * SR):int(b * SR)]
    if lo or hi:
        y = V._s_filtre(y, SR, lo=lo, hi=hi)
    return 10 * math.log10((y ** 2).mean() + 1e-12)


# ------------------------------------------------------------------ 1. le finish : la règle
def test_finish_complet_ou_reduit_selon_le_temps():
    assert V.finish_1097(25.0, None) == (None, V.KO, V.CARTE, V.FIN)            # double K.O. : le K.O. d'avant
    F, dko, dc, df = V.finish_1097(20.0, 1)
    assert F["n"] == 3 and (dc, df) == (V.CARTE, V.FIN) and dko == V._duree_ko_1097(3)
    assert [c["geste"] for c in F["coups"]] == ["DU_Jab", "DU_Droit"] and [c["son"] for c in F["coups"]] == ["direct", "crochet"]
    assert F["final"]["geste"] == "DU_PiedCirc" and F["final"]["son"] == "ko" and F["final"]["compte"] == 3
    assert [c["compte"] for c in F["coups"]] == [1, 2]
    vus = set()
    for ko in np.arange(15.0, 33.0, 0.05):
        F, dko, dc, df = V.finish_1097(float(ko), 0)
        vus.add(F["n"])
        assert F["n"] in (2, 3) and len(F["coups"]) == F["n"] - 1
        assert dc >= V.CARTE_MIN_1097 - 1e-9 and df >= V.FIN_MIN_1097 - 1e-9 and dc <= V.CARTE and df <= V.FIN
        if ko + V._duree_ko_1097(2) + V.CARTE_MIN_1097 + V.FIN_MIN_1097 <= V.DUREE_MAX_1097:
            assert ko + dko + dc + df <= V.DUREE_MAX_1097 + 1e-6              # la vidéo reste sous 38 s
        if ko + V._duree_ko_1097(3) + V.CARTE_MIN_1097 + V.FIN_MIN_1097 <= V.DUREE_MAX_1097 + 1e-9:
            assert F["n"] == 3                                                 # le combo complet dès que le temps le permet
        else:
            assert F["n"] == 2                                                 # sinon réduit : un coup rapide + le coup final
        # le ralenti, le gel et le K.O. restent toujours
        assert abs(F["gel"][1] - F["gel"][0] - V.FINISH_1097["gel"]) < 1e-9 and F["ko_txt"] == F["gel"][1]
        assert F["tc"] - F["arme"] == pytest.approx(V.FINISH_1097["normal"] + V.FINISH_1097["ralenti"])
        assert F["sol"] < F["rebond"] < F["repos"] < F["retour"][1] <= F["fin"] and F["gagne"] < F["fin"]
    assert vus == {2, 3}


@pytest.fixture(scope="module")
def scenarios(tmp_path_factory):
    d = tmp_path_factory.mktemp("fin1097")
    return [T84.preparer(d)[1], T86.dense(), T94.avec_manques(d)]


def test_instants_des_paniers_et_chrono_inchanges(scenarios, tmp_path, monkeypatch):
    monkeypatch.setattr(V, "finish_1097", lambda ko, g, graine_=0: (None, V.KO, V.CARTE, V.FIN))   # le montage de 1096
    avant = [T84.preparer(tmp_path)[1], T86.dense(), T94.avec_manques(tmp_path)]
    monkeypatch.undo()
    for S, S0 in zip(scenarios, avant):
        assert S["finish"] and S0["finish"] is None
        for a, b in zip(S["attaques"], S0["attaques"]):
            assert {k: a[k] for k in ("t0", "t", "t1", "chrono", "cumul", "pts", "qui", "genre", "q")} == \
                   {k: b[k] for k in ("t0", "t", "t1", "chrono", "cumul", "pts", "qui", "genre", "q")}
        for k in ("rounds", "ko", "ralenti", "gel", "esquives", "supers", "echelle", "impacts", "neutre", "tourne", "reculs", "etiquettes"):
            assert S[k] == S0[k], k
        F = S["finish"]
        assert S["carte"] == F["fin"] and S["carte"] == pytest.approx(S["ko"] + V._duree_ko_1097(F["n"]))
        assert 30.0 <= S["duree"] <= V.DUREE_MAX_1097 + 1e-6
        assert F["coups"][0]["t"] > S["rounds"][-1]["t_fin"]                  # après la sirène finale
        assert F["chute"] in V.CHUTE_FINALE_1097
    # le combo réduit dans une vidéo du même match quand le temps manque (ici : un plafond abaissé)
    S = scenarios[0]
    monkeypatch.setattr(V, "DUREE_MAX_1097", S["ko"] + V._duree_ko_1097(3) + V.CARTE_MIN_1097 + V.FIN_MIN_1097 - 0.05)
    Sr = T84.preparer(tmp_path)[1]
    assert Sr["finish"]["n"] == 2 and len(Sr["finish"]["coups"]) == 1 and Sr["duree"] <= V.DUREE_MAX_1097 + 1e-6
    assert [a["t"] for a in Sr["attaques"]] == [a["t"] for a in S["attaques"]] and Sr["ko"] == S["ko"]


def test_courbe_du_temps_ralenti_gel(scenarios):
    for S in scenarios:
        F = S["finish"]
        T = np.array(F["temps"])
        assert (np.diff(T[:, 0]) > 0).all() and (np.diff(T[:, 1]) >= -1e-9).all()   # continue et croissante
        assert V.temps_ko_1097(F, S["ko"]) == S["ko"]
        pente = lambda a, b: (V.temps_ko_1097(F, b) - V.temps_ko_1097(F, a)) / (b - a)   # noqa: E731
        for c in F["coups"]:                                                   # le micro-gel de chaque coup du combo
            assert pente(c["t"] + 0.005, c["t"] + V.FINISH_1097["micro_gel"] - 0.005) == pytest.approx(0, abs=1e-9)
        w0, tc, g1, s1 = F["arme"], F["tc"], F["gel"][1], F["sortie"][1]
        assert pente(w0 + 0.01, w0 + 0.14) == pytest.approx(1)                  # l'armé commence à vitesse normale
        assert pente(w0 + 0.16, tc - 0.01) < 0.3                                # puis le RALENTI EXTRÊME
        assert V.temps_ko_1097(F, tc) == pytest.approx(F["sc"])
        assert g1 - tc == pytest.approx(0.4) and pente(tc + 0.01, g1 - 0.01) == pytest.approx(0, abs=1e-9)   # le GEL
        assert pente(g1 + 0.01, s1 - 0.01) == pytest.approx(0.5)                 # la sortie au ralenti
        assert pente(s1 + 0.01, S["carte"] - 0.01) == pytest.approx(1)
        # la chute, le rebond, la glissade : aux instants de scène de la règle
        assert V.temps_ko_1097(F, F["sol"]) == pytest.approx(F["sc"] + F["vol"], abs=2e-3)
        assert V.temps_ko_1097(F, F["rebond"]) == pytest.approx(F["sc"] + F["vol"] + F["rebond_d"], abs=2e-3)
        assert V.impact_ko_1097(S) == tc and F["silence"] == [pytest.approx(tc - 0.3), tc]


# ------------------------------------------------------------------ 1 bis. le son du K.O.
@pytest.fixture(scope="module")
def son_ko(scenarios):
    S = scenarios[0]
    P = V.pistes_son(S)
    return S, P


def test_son_du_ko_silence_impact_stinger_fanfare(son_ko):
    S, P = son_ko
    F = S["finish"]
    mus, fx, fo = (P[k].astype(np.float64) for k in ("musique", "effets", "foule"))
    tc, tk = F["tc"], F["ko_txt"]
    g = {s["genre"]: s for s in P["sections"]}
    assert g["tension"]["t0"] == pytest.approx(tc - 0.3) and g["tension"]["t1"] == pytest.approx(tc)
    assert g["finish"]["stinger"] == tk and g["fanfare"]["t0"] == pytest.approx(S["carte"])
    # le silence tendu : la musique coupe net 0,3 s avant le coup final
    assert rms_db(mus, tc - 0.27, tc - 0.01) < rms_db(mus, tc - 0.62, tc - 0.32) - 20
    # le whoosh grave qui monte pendant l'armé (centroïde de la fin au-dessus du début, niveau qui monte) — mesuré après
    # la fin de la corne finale de salle (1,8 s depuis la sirène), qui couvre le début de l'armé
    w = fx[int(max(F["arme"], S["rounds"][-1]["t_fin"] + 1.85) * SR):int((tc - 0.07) * SR)].mean(axis=1)
    assert len(w) > 0.2 * SR
    cen = lambda y: float((np.abs(np.fft.rfft(y)) ** 2 * np.fft.rfftfreq(len(y), 1 / SR)).sum() / (np.abs(np.fft.rfft(y)) ** 2).sum())  # noqa: E731
    assert cen(w[-len(w) // 3:]) > cen(w[:len(w) // 3]) and rms_db(w, 0, 0.0001 + len(w) / SR / 3) < rms_db(w, 2 * len(w) / SR / 3, len(w) / SR)
    # le hit-stop avant l'impact, puis l'impact énorme : sub-grave, écho long qui décroît
    assert rms_db(fx, tc - 0.05, tc - 0.005) < rms_db(fx, tc, tc + 0.15) - 25
    assert rms_db(fx, tc, tc + 0.5, hi=100) > rms_db(fx, tc, tc + 0.5) - 8           # le sub-grave porte l'impact
    assert rms_db(fx, tc, tc + 0.15) > rms_db(fx, tc + 1.0, tc + 1.6) > rms_db(fx, tc - 0.05, tc - 0.005)   # écho qui sonne encore
    # aucun métal : rien de tonal au-dessus de 1 kHz tenu plus de 40 ms dans les effets du finish
    assert partiels(fx[int((F["coups"][0]["t"] - 0.2) * SR):int(F["fin"] * SR)].mean(axis=1)) == []
    # le stinger quand « K.O. » claque : un coup franc dans la musique, du grave (taiko, timbale), rien de tonal aigu
    assert rms_db(mus, tk, tk + 0.4) > rms_db(mus, tc - 0.27, tc - 0.01) + 25
    assert rms_db(mus, tk, tk + 0.4, hi=200) > rms_db(mus, tk, tk + 0.4) - 12
    assert V.composantes_tonales_1093(mus[int(tk * SR):int((tk + 1.2) * SR)], SR, riches=True) == []
    # la fanfare sous la fiche : la musique repart (originale, sous 1,5 kHz pour ses fondamentales), sans note aiguë pure
    assert rms_db(mus, S["carte"] + 0.05, S["carte"] + 2.0) > rms_db(mus, tc - 0.27, tc - 0.01) + 20
    assert max(m for _, m, _ in V.FANFARE_1097["phrase"]) <= 76 and 440 * 2 ** ((76 - 69) / 12) < 1500
    assert V.composantes_tonales_1093(mus[int(S["carte"] * SR):int((S["carte"] + 2.3) * SR)], SR, riches=True) == []
    # la foule : retenue au silence tendu, clameur maximale au K.O.
    assert rms_db(fo, tk + 0.1, tk + 1.0) > rms_db(fo, tc - 0.28, tc) + 15


def test_stinger_et_fanfare_ecrits_ici():
    st = V.finish_musique_1097(SR, 1.0, 3.0, 7)
    assert {p for p, _, _ in st} >= {"perc", "taiko", "cuivres"}                # accord orchestral + taiko + cuivres
    fa = V.fanfare_1097(SR, 0.0, 2.4, 7)
    assert {p for p, _, _ in fa} >= {"cuivres", "taiko"} and len(V.FANFARE_1097["accords"]) == 3
    # (pas de triolet d'appel ni de phrase connue : trois accords qui montent do, ré, mi majeur et une phrase si-sol♯-si-mi)
    assert [a[1][0] for a in V.FANFARE_1097["accords"]] == [48, 50, 52]


# ------------------------------------------------------------------ 2. les coups « punchy »
def test_couche_smack_courte_sans_resonance():
    for k in range(5):
        s_ = V._f_smack_1097(V._rng_coup(11, k), SR, 0.009 + 0.001 * k)
        assert len(s_) <= int(0.015 * SR) and np.isfinite(s_).all()            # moins de 15 ms
        b = V._s_filtre(s_, SR, lo=1000, hi=4000)
        assert (b ** 2).sum() > 0.45 * (s_ ** 2).sum()                          # large bande 1–4 kHz
        assert attaque(s_) < 0.0005 and partiels(s_) == []                     # attaque < 0,5 ms, aucune note
        # aucune résonance : un spectre sans pic étroit dans 1–4 kHz (lissé sur 200 Hz, le plus haut à moins de 8 dB de la médiane)
        X = np.abs(np.fft.rfft(s_, 8192)) ** 2
        f = np.fft.rfftfreq(8192, 1 / SR)
        lis = np.convolve(X, np.ones(34) / 34, mode="same")[(f > 1100) & (f < 3900)]
        assert 10 * math.log10(lis.max() / np.median(lis)) < 8


def test_coups_punchy_sans_resonance():
    for son in SONS:
        a0, a1, b0, b1 = [], [], [], []
        for k in range(4):
            p = 2 ** ((k - 1.5) / 12)
            x, x0 = coup(V.coup_combat_1097, son, k, p), coup(V.coup_combat_1096, son, k, p)
            assert np.isfinite(x).all() and abs(float(np.abs(x).max()) - 1) < 1e-9
            assert partiels(x) == [], (son, k, partiels(x))                    # aucun partiel > 1 kHz tenu > 40 ms
            assert V.composantes_tonales_1093(colle(x)) == [], son            # (le détecteur strict de 1093)
            assert peigne(x) < 32, (son, k, peigne(x))                         # aucun peigne
            W = V.POIDS_1097[V.SON_POIDS_1096[son]]
            q = max(W["queue"], W["double"][0] * 1.15 + 0.12) if W["double"] else W["queue"]
            assert len(x) <= int((q + 0.04) * SR) + 1, son                     # la queue très courte
            a0.append(attaque(x0)); a1.append(attaque(x)); b0.append(bande_15ms(x0)); b1.append(bande_15ms(x))
        assert np.mean(a1) < np.mean(a0) and max(a1) < 0.001, son               # l'attaque plus raide (moitié de la crête < 1 ms)
        assert np.mean(b1) > np.mean(b0) + 3, son                                # le smack : +3 dB de 1–4 kHz dans les 15 ms


def test_double_impact_des_coups_lourds(monkeypatch):
    for son in ("pied", "genou", "dunk", "ko"):
        cl_ = V.SON_POIDS_1096[son]
        for k in range(3):
            a = coup(V.coup_combat_1097, son, k)
            monkeypatch.setitem(V.POIDS_1097[cl_], "double", None)
            b = coup(V.coup_combat_1097, son, k)
            monkeypatch.undo()
            n = min(len(a), len(b))
            d = a[:n] - b[:n]
            e = env(d, 1.0)
            debut = int(np.argmax(e > 0.2 * e.max())) / SR                  # (le filtre à phase nulle étale un peu le début)
            assert 0.037 <= debut <= 0.065, (son, k, debut)                    # l'écrasement 40 à 60 ms après le contact
            assert 10 * math.log10((d ** 2).sum() / (a ** 2).sum()) > -12, son  # et il s'entend
    for son in ("direct", "crochet", "lf", "3"):
        assert V.POIDS_1097[V.SON_POIDS_1096[son]]["double"] is None           # un seul impact pour les légers et moyens


def test_trois_poids_distincts():
    def e90(x):
        c = np.cumsum(np.asarray(x, np.float64) ** 2)
        return np.searchsorted(c / c[-1], 0.9) / SR
    d = {c: [e90(coup(V.coup_combat_1097, s, k)) for s in L for k in range(5)] for c, L in PAR_POIDS.items()}
    assert max(d["leger"]) < min(d["moyen"]) and max(d["moyen"]) * 1.3 < min(d["lourd"]), d

    def grave(x):
        b = V._s_filtre(x, SR, hi=150)
        return float((b ** 2).sum() / SR / (np.abs(b).max() ** 2 + 1e-12))
    g = {c: np.mean([grave(coup(V.coup_combat_1097, s, k)) for s in L for k in range(4)]) for c, L in PAR_POIDS.items()}
    assert g["leger"] * 1.3 < g["moyen"] and g["moyen"] * 1.3 < g["lourd"], g
    a, b = coup(V.coup_combat_1097, "crochet", 1), coup(V.coup_combat_1097, "crochet", 1)
    assert np.array_equal(a, b)                                                # déterministe


def test_ducking_plus_marque():
    secs = [{"genre": "round", "t0": 0.0, "t1": 4.0, "ancre": 0.0, "E": 3.2, "crash": False, "boom": False}]
    n = 4 * SR
    sans = V.musique(secs, n, 7, SR, impacts=(), silences=())
    avec = V.musique(secs, n, 7, SR, impacts=(2.0,), silences=())
    d = lambda a, b: rms_db(avec, a, b) - rms_db(sans, a, b)                   # noqa: E731
    assert -12.5 <= d(2.0, 2.06) <= -10 and -12.5 <= d(2.06, 2.118) <= -10    # −10 à −12 dB pendant 120 ms
    assert d(2.2, 2.3) > -2.5                                                  # puis la musique revient
    x = np.zeros((SR, 2))
    x[1000:1200, 0] = 0.5 * np.sin(np.arange(200) / 7)
    y = V.bus_coups_1097(x, SR)                                                # le bus des coups : fini, même crête
    assert np.isfinite(y).all() and abs(np.abs(y).max() - 0.5) < 1e-6


# ------------------------------------------------------------------ 1 ter. dans node : la scène gl du finish
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, o = {pret: DUEL_G.pret, err: null};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  try {
    const F = S.finish, gk = S.gagnant, l = 1 - gk;
    const posesV = t => posesDeG(t, tempsScene(t))(tempsScene(t).T);
    const bas = J => Math.min(...J.F.X.map(x => versMondeG(J.place, x)[1] / KG));
    // A. chaque coup touche à son instant (vidéo) : le temps du clip = son contact, l'effecteur sur la cible
    o.coups = plansFinG().map(p => { const J = posesV(p.tv), eff = {hand_l: 'hand_l', hand_r: 'hand_r', foot_l: 'foot_l', foot_r: 'foot_r', lowerarm_r: 'lowerarm_r'}[p.eff] || p.eff;
      const bout = monde(J[gk], O.k[eff]), vise = scG(pointAdvG(J[l], p.vise), 1 / KG);
      return {nom: p.nom, eff: p.eff, ecart: lenG(sbG(bout, vise)), s: p.K.s(p.ti), contact: p.c.contact, final: p.final}; });
    // B. le perdant : en l'air pendant le vol, au sol à la chute, le rebond, la glissade, à terre ensuite
    const xl0 = monde(posesV(S.ko + 0.02)[l], O.k.pelvis);
    const etat = t => { const J = posesV(t)[l], p = monde(J, O.k.pelvis); return {y: p[1], d: Math.abs(p[0] - xl0[0]), bas: bas(J), tete: monde(J, O.k.Head)}; };
    const vol = []; for (let t = F.sortie[0]; t < F.sol; t += 1 / 60) vol.push(etat(t).y);
    o.volMax = Math.max(...vol);
    o.sol = etat(F.sol + 0.01); o.rebond = etat((F.sol + F.rebond) / 2); o.repos = etat(F.repos + 0.05); o.fin = etat(S.carte - 0.02);
    let basMin = 9, sautMax = 0, prev = null, t_ = S.ko + 0.3;
    for (; t_ < S.carte; t_ += 1 / 60) { const J = posesV(t_); for (const j of J) { const b_ = bas(j); if (b_ < basMin) { basMin = b_; o.basOu = {t: t_ - S.ko, k: j.k, gagnant: j.k === gk}; } }
      const X = J.map(j => j.F.X.map(x => versMondeG(j.place, x)));
      if (prev) for (let k = 0; k < 2; k++) for (let b = 0; b < X[k].length; b++) { const v_ = lenG(sbG(X[k][b], prev[k][b])) / KG;
        if (v_ > sautMax) { sautMax = v_; o.sautOu = {t: t_ - S.ko, k, os: O.noms[b], gagnant: k === gk}; } }
      prev = X; }
    o.basMin = basMin; o.sautMax = sautMax;
    // l'écart de rotation de chaque os d'une image (1/30 s) à la suivante : aucun saut (comme le test 1092)
    const ang = (A, B) => { let s_ = 0; for (let i = 0; i < 9; i++) s_ += A[i] * B[i]; return Math.acos(Math.max(-1, Math.min(1, (s_ - 1) / 2))); };
    o.rot = [0, 0]; let pj = null;
    for (let i = -9; i < Math.round((S.carte - S.ko) * 30); i++) { const J = posesV(S.ko + i / 30);
      if (pj) for (const k of [0, 1]) for (let b = 1; b < O.noms.length; b++) { const m = k === gk ? 0 : 1; o.rot[m] = Math.max(o.rot[m], ang(pj[k].F.R[b], J[k].F.R[b])); }
      pj = J; }
    // la respiration au sol : la tête bouge un peu (pas figée, pas agitée)
    const tetes = []; for (let t = F.repos + 0.4; t < Math.min(S.carte, F.repos + 1.4); t += 1 / 30) tetes.push(etat(t).tete);
    o.respire = Math.max(...tetes.map(p => lenG(sbG(p, tetes[0]))));
    // C. le gel : l'image figée (les deux joueurs)
    const A = posesV(F.tc + 0.02), B = posesV(F.gel[1] - 0.02);
    o.gel = Math.max(...[0, 1].map(k => Math.max(...A[k].F.X.map((x, b) => lenG(sbG(versMondeG(A[k].place, x), versMondeG(B[k].place, B[k].F.X[b]))) / KG))));
    // D. la caméra : zoom serré à l'impact, elle suit le perdant, revient sur le gagnant
    const cam = t => { const ts = tempsScene(t); posesDeG(t, ts); return camera3(t, ts); };
    const xW = t => monde(posesV(t)[gk], O.k.pelvis)[0] * KG, xL = t => monde(posesV(t)[l], O.k.pelvis)[0] * KG;
    o.camImpact = cam(F.tc).f / D3.f; o.camCombo = cam(F.coups[0].t - 0.05).f / D3.f;
    const tm = (F.sol + F.repos) / 2, cs = cam(tm);
    o.camSuit = Math.abs(cs.cible[0] - xL(tm)) / Math.abs(xL(tm) - xW(tm));
    const tr = F.retour[1] + 0.1, cr = cam(tr);
    o.camRetour = Math.abs(cr.cible[0] - xW(tr)) / KG;
    // E. la victoire captée : les mains au-dessus de la tête, la bouche ouverte
    const V_ = posesV(Math.min(S.carte - 0.05, F.victoire + 0.8))[gk];
    o.victoire = {mains: Math.max(monde(V_, O.k.hand_l)[1], monde(V_, O.k.hand_r)[1]), tete: monde(V_, O.k.Head)[1], bouche: V_.bouche || 0};
    // F. les textes : « COMBO ×2/×3 », « K.O. » qui claque (échelle), « … REMPORTE LE DUEL »
    let SC = 1; const TX = [];
    const PILE = []; g.scale = (a) => { SC *= a; }; g.save = () => { PILE.push(SC); }; g.restore = () => { SC = PILE.length ? PILE.pop() : 1; };
    txt = (t, x, y, f, col, al, a) => { TX.push({t: String(t), s: SC, a: a === undefined ? 1 : a}); };
    const textes = t => { TX.length = 0; SC = 1; sceneKO(t); return TX.slice(); };
    const T2 = F.coups.length > 1 ? textes(F.coups[1].t + 0.05) : [];
    o.combo2 = T2.filter(x => x.t.startsWith('×')).map(x => x.t);
    o.combo3 = textes(F.tc + 0.05).filter(x => x.t.startsWith('×')).map(x => x.t);
    o.ko0 = textes(F.ko_txt + 0.001).filter(x => x.t === S.textes.ko).map(x => x.s);
    o.ko1 = textes(F.ko_txt + 0.2).filter(x => x.t === S.textes.ko).map(x => x.s);
    o.avantKo = textes(F.ko_txt - 0.05).filter(x => x.t === S.textes.ko).length;
    o.gagne = textes(F.gagne + 0.4).filter(x => x.t === S.textes.gagne).length;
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
def scenes_fin(tmp_path_factory, scenarios):
    d1, d2 = tmp_path_factory.mktemp("gl1097a"), tmp_path_factory.mktemp("gl1097b")
    S1 = scenarios[0]
    mp = pytest.MonkeyPatch()
    try:                                                                       # le même match, combo réduit
        mp.setattr(V, "DUREE_MAX_1097", S1["ko"] + V._duree_ko_1097(3) + V.CARTE_MIN_1097 + V.FIN_MIN_1097 - 0.05)
        S2 = T84.preparer(d2)[1]
    finally:
        mp.undo()
    assert S1["finish"]["n"] == 3 and S2["finish"]["n"] == 2
    return [(S1, lancer(S1, d1)), (S2, lancer(S2, d2))]


def test_scene_combo_coups_qui_touchent(scenes_fin):
    for S, o in scenes_fin:
        assert o["pret"] and o["err"] is None, o["err"]
        assert len(o["coups"]) == S["finish"]["n"] and o["coups"][-1]["final"] and o["coups"][-1]["nom"] == "DU_PiedCirc"
        for c in o["coups"]:
            assert abs(c["s"] - c["contact"]) < 1e-6, c                        # le contact du clip sur l'instant du coup
            assert c["ecart"] < (0.25 if c["eff"].startswith("hand") else 0.4), c   # il touche (tête, torse)


def test_scene_perdant_projete_rebond_glisse_reste_a_terre(scenes_fin):
    for S, o in scenes_fin:
        assert o["volMax"] > 0.45                                              # il décolle (bassin à plus de 45 cm)
        assert o["sol"]["y"] < 0.4 and o["repos"]["y"] < 0.35 and o["fin"]["y"] < 0.35   # au sol, et il y reste
        assert o["rebond"]["y"] > o["sol"]["y"] + 0.05 and o["rebond"]["y"] > o["repos"]["y"] + 0.05   # un rebond
        assert o["repos"]["d"] > o["sol"]["d"] + 0.4 and o["repos"]["d"] > 2.0  # projeté puis la glissade : plus de 2 m
        assert abs(o["fin"]["d"] - o["repos"]["d"]) < 0.05                     # il ne bouge plus
        assert o["basMin"] > -0.03, o.get("basOu")                             # jamais sous le parquet
        assert 0.003 < o["respire"] < 0.08                                     # il respire
        assert o["gel"] < 1e-9                                                 # l'image figée pendant le gel
        assert o["sautMax"] < 0.5, o.get("sautOu")                             # aucun saut de pose d'une image à l'autre
        assert o["rot"][0] < 1.15 and o["rot"][1] < 1.0, o["rot"]              # (les coups rapides du combo : vifs, sans saut)


def test_scene_camera_et_victoire(scenes_fin):
    for S, o in scenes_fin:
        assert o["camImpact"] > 1.3 and o["camImpact"] > o["camCombo"] * 1.2      # le zoom serré sur l'impact
        assert o["camSuit"] < 0.35                                             # elle suit le perdant projeté
        assert o["camRetour"] < 0.3                                            # puis revient sur le gagnant
        v = o["victoire"]
        assert v["mains"] > v["tete"] + 0.1 and v["bouche"] > 0.3             # bras levés, il crie


def test_scene_textes_combo_et_ko_qui_claque(scenes_fin):
    for S, o in scenes_fin:
        F = S["finish"]
        if F["n"] == 3:
            assert o["combo2"] == ["×2"] and o["combo3"] == ["×3"]
        else:
            assert o["combo2"] == [] and o["combo3"] == ["×2"]
        assert o["avantKo"] == 0                                               # « K.O. » à la fin du gel seulement
        assert o["ko0"] and all(abs(s - 3.0) < 0.05 for s in o["ko0"])           # il arrive à l'échelle 3…
        assert o["ko1"] and all(abs(s - 1.0) < 0.06 for s in o["ko1"])           # … et claque à 1 en 0,15 s
        assert o["gagne"] >= 1                                                 # « [NOM] REMPORTE LE DUEL »


def test_regle_et_code_documentes():
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    i = src.index("# 1097 (20/12/2026, Lucas, après la 1096 : « Il faut améliorer le K.O. de la fin.")
    bloc = src[i:src.index("FINISH_1097 = {")]
    for mot in ("RIEN NE BOUGE AVANT", "COMBO", "RALENTI EXTRÊME", "GEL", "PROJETÉ", "REBONDIT", "CLAQUE", "LA DURÉE",
                "LE COMBO SE RÉDUIT", "DOUBLE K.O."):
        assert mot in bloc, mot
    j = src.index("# 1097 (20/12/2026, Lucas, sur la 1096 : « C'est mieux pour le son mais ça ne fait pas assez combat. »)")
    bc = src[j:src.index("POIDS_1097 = {")]
    for mot in ("SMACK", "THUD", "TRANSITOIRE", "QUEUE TRÈS COURTE", "DOUBLE IMPACT", "WHOOMP", "BUS DES COUPS", "TROIS POIDS"):
        assert mot in bc, mot
    gl = T89.CODEGL
    for nom in ("function tempsKOG(", "function poseFinPerdantG(", "function poseFinGagnantG(", "function cameraFinG(",
                "function effetsFinG(", "function effetsCoupsG(", "camera3 = cameraFinG;"):
        assert nom in gl, nom
    for code in (T89.CODE2D, ):                                                # les textes du K.O. : dans la 2D (les trois scènes)
        assert "function comboFinish(" in code and "KO_TXT_1097" in code and "function koImpact()" in code
    for mot in V.INTERDITS_OEUVRES:                                            # aucune œuvre existante citée
        assert mot not in T89.BLOCS_GL[-1].lower()
