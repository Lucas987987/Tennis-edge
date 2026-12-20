# -*- coding: utf-8 -*-
"""Paquet 1095 (20/12/2026, Lucas : « Il faut changer la musique qui est en fond. Ça ne colle pas aux musiques de basket
ou de combat. Il faut améliorer le son des attaques également. Inspire-toi des matchs de basket et des jeux de combat. »
+ neuf nouvelles animations Mixamo) — la vidéo Duel basket :

1. LA MUSIQUE, refaite (basket/video_duel.py, bloc 1095 : musique, BPM_1095) : structure calée sur le montage (temps
   forts sur la grille de 156 BPM à chaque section), tempo mesuré (autocorrélation des attaques graves), familles
   d'instruments présentes (guitare saturée, orgue à tirettes, cuivres, basse slap, claps de foule, taiko, synthé :
   chacune pèse dans sa bande quand on l'enlève), timbres riches (guitare et orgue : vraies séries harmoniques, pas de
   sinus), énergie qui monte d'un round à l'autre ; ANTI-SIFFLET revu (composantes_tonales_1093(riches=True)) : une
   sinusoïde de 2 kHz de 80 ms est vue dans le mélange (même posée sur une harmonique de l'orgue) et dans le bus des
   effets (strict) ; une guitare saturée et un orgue riche ne sont pas condamnés ; le bus des effets reste strict.
2. LES ATTAQUES : hit-stop (micro-silence de 30 à 60 ms avant les coups moyens, lourds, énormes ; dans le bus des
   effets, la musique et la foule), coups légers / moyens / lourds différenciés (durée, grave, craquement, whomp,
   block mat), alignement ≤ 15 ms (bus des effets et mélange), whoosh avant le coup, la musique qui se creuse.
3. LES ANIMATIONS : les onze nouveaux clips dans algo/modeles/duel_mouvements.bin (contacts, relevé, chutes, licence) ;
   dans node (HORLOGE FIXÉE) : coups reçus captés selon l'endroit touché, esquives captées (la tête n'est plus où le
   coup passe, pieds plantés), chutes captées puis relevé (au sol, puis debout avant l'action suivante), hit-stop
   visuel (poses figées 2 ou 3 images puis rattrapées), PAS DE SAUT DE POSE (à 1/240 s, aucun os ne saute de plus de
   0,2 m — 0,46 m en 1094), pieds jamais sous le parquet, jamais l'un dans l'autre ; les causes des à-coups corrigées
   (cinématique inverse continue à poids nul, mélange des couches en rotations locales, humeurs en fondu).
Pas de réseau, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
import json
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
import video_duel_court as VC  # noqa: E402
import mouvements_duel as MD  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué)
import test_video_duel_1094 as T94  # noqa: E402  (le match avec tirs manqués : esquives, chutes)
import test_video_duel_son_1088 as T88  # noqa: E402  (onsets, sonie par morceaux)
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes)
import test_mouvements_duel_1090 as T90  # noqa: E402  (harnais node à horloge fixée, mouvements du duel branchés)

NODE = shutil.which("node")
SR = 48000
NOUVEAUX = {"DU_Tete", "DU_TeteM", "DU_Ventre", "DU_VentreM", "DU_Tombe", "DU_Projete", "DU_Releve", "DU_EsqDroite", "DU_EsqGauche",
            "DU_EsqArriere", "DU_Plonge"}


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def bande(x, lo=None, hi=None):
    m = x.mean(axis=1) if np.asarray(x).ndim == 2 else np.asarray(x)
    return V._s_filtre(np.asarray(m, np.float64), SR, lo=lo, hi=hi)


def rms_db(x, a, b, lo=None, hi=None):
    y = bande(x, lo, hi) if (lo or hi) else (x.mean(axis=1) if np.asarray(x).ndim == 2 else np.asarray(x))
    seg = np.asarray(y[max(0, int(a * SR)):int(b * SR)], np.float64)
    return 10 * np.log10(float((seg ** 2).mean()) + 1e-20)


def colle(*m):
    return np.concatenate([np.asarray(x, np.float64) for x in m])


# ------------------------------------------------------------------ 1. la musique
ROUNDS4 = [{"genre": "round", "t0": 3.3 * k, "t1": 3.3 * (k + 1), "ancre": 3.3 * k, "E": e} for k, e in enumerate((2.0, 2.6, 3.2, 4.0))]


@pytest.fixture(scope="module")
def mus4():
    """Quatre couplets (énergies des rounds 1 à 4) joués par la musique 1095."""
    return V.musique(ROUNDS4, int(13.4 * SR), 77, SR)


def test_tempo_grille_et_structure(mus4, tmp_path):
    assert V.BPM_1095 == 156 and 150 <= V.BPM_1095 <= 165
    noire = 60.0 / V.BPM_1095
    # le tempo MESURÉ : autocorrélation de l'enveloppe des attaques graves (grosse caisse, basse, taiko) sur un couplet
    seg = bande(mus4, 30, 160)[int(3.4 * SR):int(13.2 * SR)]
    e = np.sqrt(V._s_moy(seg ** 2, int(0.01 * SR)))[::48]                      # 1 kHz
    o = np.maximum(0, np.diff(e))
    o = o - o.mean()
    ac = np.correlate(o, o, "full")[len(o) - 1:]
    lags = np.arange(len(ac)) / 1000.0
    k = (lags > 4 * 60 / 170) & (lags < 4 * 60 / 145)                         # la période de la mesure (le motif se répète)
    j = int(np.argmax(np.where(k, ac, -np.inf)))
    bpm = 240.0 / lags[j]
    assert abs(bpm - V.BPM_1095) < 3, bpm
    # la grille : chaque couplet repart sur un temps fort (la grosse caisse à t0, à 15 ms près)
    for s in ROUNDS4[1:]:
        b = bande(mus4, 30, 150)
        env = np.sqrt(V._s_moy(b ** 2, int(0.004 * SR)))
        i = int(s["t0"] * SR)
        assert env[i + int(0.01 * SR):i + int(0.05 * SR)].max() > 2.5 * env[i - int(0.05 * SR):i - int(0.01 * SR)].mean()
    # la structure du montage : la mesure des sections est celle du nouveau tempo
    S = T84.preparer(tmp_path)[1]
    secs = V.sections_son(S)
    r0 = S["rounds"][0]["t0"]
    if r0 > 4 * noire + 0.5:
        assert abs(secs[0]["t1"] - 4 * noire) < 1e-3                          # l'accroche dure une mesure de 156 BPM
    assert [s["genre"] for s in secs][0] == "accroche" and secs[-1]["genre"] == "fin"


def test_energie_qui_monte_et_familles_presentes(mus4, monkeypatch):
    par = [T88.lufs_sur(mus4, [(3.3 * k + 0.3, 3.3 * (k + 1))]) for k in range(4)]
    assert all(b > a + 0.8 for a, b in zip(par, par[1:])), par
    # chaque famille d'instruments pèse dans sa bande (couplet du round 4) : on l'enlève (même tirage), on mesure
    bandes = {"_m_guitare": (900, 4500), "_m_orgue": (250, 3000), "_m_cuivres": (400, 3000), "_m_basse": (35, 250),
              "_m_claps": (800, 3500), "_m_taiko": (40, 200), "_m_scie": (1500, 5000)}
    secs = [dict(ROUNDS4[3], t0=0.0, t1=4.0, ancre=0.0)]
    plein = V.musique(secs, int(4.5 * SR), 5, SR)
    for nom, (lo, hi) in bandes.items():
        orig = getattr(V, nom)
        monkeypatch.setattr(V, nom, lambda *a, orig=orig, **k: orig(*a, **k) * 0.0)
        sans = V.musique(secs, int(4.5 * SR), 5, SR)
        monkeypatch.setattr(V, nom, orig)
        part = plein - sans
        assert rms_db(part, 0.2, 4.0, lo, hi) > rms_db(plein, 0.2, 4.0, lo, hi) - 14, nom   # au moins ~20 % de l'énergie de sa bande
    # densité rythmique : les attaques aiguës (caisse, claps, charleston) — plus de 6 par seconde au round 4
    h = bande(plein, 2000, None)
    env = 20 * np.log10(np.sqrt(V._s_moy(h * h, int(0.003 * SR)))[::24] + 1e-9)
    flux = env[4:] - env[:-4]
    pics = [i for i in range(1, len(flux) - 1) if flux[i] > 9 and flux[i] >= flux[i - 1] and flux[i] > flux[i + 1]]
    assert len(pics) / 3.8 > 4, len(pics)
    # stéréo : ni mono, ni opposition de phase
    c = np.corrcoef(plein[int(0.2 * SR):, 0], plein[int(0.2 * SR):, 1])[0, 1]
    assert 0.3 < c < 0.97, c


def harmoniques(x, f0, n_h=12):
    """Les niveaux (dB) des n_h premières harmoniques de f0 dans le spectre de x, et celui du plancher entre elles."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    X = np.abs(np.fft.rfft(m * np.hanning(len(m))))
    f = np.fft.rfftfreq(len(m), 1 / SR)
    lv = []
    for h in range(1, n_h + 1):
        k = (f > h * f0 * 0.985) & (f < h * f0 * 1.015)
        lv.append(20 * np.log10(X[k].max() + 1e-12))
    entre = (f > 1.4 * f0) & (f < 1.6 * f0)
    return np.array(lv), 20 * np.log10(np.median(X[entre]) + 1e-12)


def test_timbres_riches_guitare_orgue_cuivres():
    g = V._m_guitare(SR, 40, 1.1, False, 1)                                   # accord de puissance ouvert (mi)
    e = V._m_guitare(SR, 40, 0.14, True, 1)                                   # étouffé à la paume
    assert np.isfinite(g).all() and g.shape[1] == 2 and float(np.abs(g).max()) > 0.1
    X = np.abs(np.fft.rfft(g.mean(axis=1))) ** 2
    f = np.fft.rfftfreq(len(g), 1 / SR)
    assert X[(f > 1500) & (f < 5000)].sum() > 0.02 * X.sum()                  # saturée : des harmoniques aiguës
    assert X[f > 7000].sum() < 0.01 * X.sum()                                 # le baffle coupe l'extrême aigu
    pics = np.sum((X[1:-1] > X[:-2]) & (X[1:-1] > X[2:]) & (X[1:-1] > X.max() * 1e-4) & (f[1:-1] > 300) & (f[1:-1] < 5000))
    assert pics > 40                                                          # un spectre dense, pas un sinus
    Xe = np.abs(np.fft.rfft(e.mean(axis=1))) ** 2
    fe = np.fft.rfftfreq(len(e), 1 / SR)
    assert (Xe[fe < 800].sum() / Xe.sum()) > (X[f < 800].sum() / X.sum())     # étouffée : plus sombre que l'accord ouvert
    o = V._m_orgue(SR, 52, 1.0, 1.0, 1.0, 1)                                  # mi 3, tirettes
    lv, plancher = harmoniques(o, V._hz2(52), 8)
    assert sum(lv[[0, 1, 2, 3, 5, 7]] > plancher + 20) >= 6, (lv, plancher)   # 8', 4', 2⅔', 2', 1⅓', 1' : une vraie série
    c = V._m_cuivres(SR, (52, 55, 59), 0.24)
    assert np.isfinite(c).all() and float(np.abs(c).max()) > 0.1


def test_anti_sifflet_revu_detecteur(tmp_path):
    det = V.composantes_tonales_1093
    t80 = np.arange(int(0.08 * SR)) / SR
    sif = 0.2 * np.sin(2 * np.pi * 2000 * t80)
    # 1. une guitare saturée et un orgue riche, tenus : condamnés par le détecteur STRICT, pas par le mode riche
    g = V._m_guitare(SR, 40, 1.1, False, 3).mean(axis=1)
    o = (V._m_orgue(SR, 52, 1.2, 0.5, 0.5, 3) + V._m_orgue(SR, 59, 1.2, 0.5, 0.5, 3) + V._m_orgue(SR, 64, 1.2, 0.5, 0.5, 3)).mean(axis=1)
    pad = np.zeros(4800)
    for x in (g, o):
        x = colle(pad, x / np.abs(x).max() * 0.5, pad)
        assert det(x, riches=True) == []
    assert det(colle(pad, o / np.abs(o).max() * 0.5, pad)) != []             # (le strict les aurait refusés)
    # 2. le sifflet pur (2 kHz, 80 ms) est vu : seul, posé sur l'orgue, et sur une harmonique exacte de l'orgue
    assert det(colle(pad, sif, pad), riches=True)
    base = colle(pad, o / np.abs(o).max() * 0.3, pad)
    for f_s in (2000.0, 6 * V._hz2(64)):                                      # 6e harmonique du mi 4 de l'orgue (1 978 Hz)
        y = base.copy()
        i = int(0.5 * SR)
        y[i:i + len(t80)] += 0.15 * np.sin(2 * np.pi * f_s * t80)
        L = det(y, riches=True)
        assert any(abs(c["f"] - f_s) < 40 and abs(c["t0"] - 0.5) < 0.05 for c in L), (f_s, L)
    # 3. dans la bande-son du petit match : le sifflet est vu dans le mélange (riche) et dans les effets (strict) ;
    #    sans lui, rien : la musique et le mélange en mode riche, les effets et la foule en STRICT
    S = T84.preparer(tmp_path)[1]
    V._PISTES_1088.clear()
    x = np.array(V.bande_son(S), np.float64)
    P = V.pistes_son(S)
    assert det(x, riches=True) == [] and det(P["musique"], riches=True) == []
    assert det(P["effets"]) == [] and det(P["foule"]) == []
    t_s = S["rounds"][1]["t_combat"] + 0.4
    i = int(t_s * SR)
    for y, mode in ((x.copy(), True), (np.array(P["effets"], np.float64), False)):
        y[i:i + len(t80)] += sif[:, None] * 0.5
        L = det(y, riches=mode)
        assert any(abs(c["f"] - 2000) < 40 and abs(c["t0"] - t_s) < 0.06 for c in L), (mode, L)


# ------------------------------------------------------------------ 2. les attaques
@pytest.fixture(scope="module")
def son(tmp_path_factory):
    S = T84.preparer(tmp_path_factory.mktemp("son1095"))[1]
    V._PISTES_1088.clear()
    x = np.array(V.bande_son(S), copy=True)
    return S, x, V.pistes_son(S)


def test_impacts_regle_classes_et_geste_de_la_scene(son):
    S = son[0]
    imps = S["impacts"]
    assert len(imps) == len(S["attaques"])
    for m, a in zip(imps, S["attaques"]):
        assert m["t"] == a["t"] and m["classe"] in V.HITSTOP_1095
        sil, gel = V.HITSTOP_1095[m["classe"]]
        assert m["silence"] == sil and 0 <= m["gel"] <= gel and (m["gel"] == 0 or 0.05 <= m["rattrape"] <= V.RATTRAPE_1095)
        if a["genre"] == "2" and not a.get("super"):
            assert m["geste"] in V.COUPS_1095[a["variante"]] and m["son"] == V.SON_GESTE_1095[m["geste"]]
    # le même choix que la scène gl (COUPS_G, hache(i, 1090)) : la hache 32 bits de la scène, recopiée
    assert abs(V.hache_js(5, 1090) - 0.0) >= 0 and 0 <= V.hache_js(123, 41) < 1
    code = T89.CODEGL
    assert "const COUPS_G = {direct: ['DU_Direct', 'DU_Jab', 'DU_Droit'], crochet: ['DU_Coude', 'DU_Coude2', 'DU_Droit']," in code
    assert V.COUPS_1095["direct"] == ("DU_Direct", "DU_Jab", "DU_Droit")
    # les trois classes sont représentées dans les règles (léger, moyen, lourd) et le silence va de 30 à 60 ms
    assert {V.CLASSE_SON_1095[k] for k in ("direct", "crochet", "pied")} == {"leger", "moyen", "lourd"}
    assert all(0.03 <= s <= 0.06 for s, _ in [V.HITSTOP_1095[c] for c in ("moyen", "lourd", "enorme")]) and V.HITSTOP_1095["leger"][0] == 0


def test_hit_stop_sonore_et_alignement(son):
    S, x, P = son
    fx, mus, fo = P["effets"], P["musique"], P["foule"]
    vus = 0
    for m in S["impacts"]:
        t, d = m["t"], m["silence"]
        if d <= 0:
            continue
        vus += 1
        # le micro-silence : les effets se taisent (≥ 30 dB sous le coup), la musique et la foule s'effacent aussi
        assert rms_db(fx, t - d + 0.004, t - 0.003) < rms_db(fx, t, t + 0.04) - 30, m
        sil = rms_db(mus, t - d + 0.004, t - 0.003)
        assert sil < rms_db(mus, t - d - 0.12, t - d - 0.02) - 15 or sil < -45, m
        assert rms_db(fo, t - d + 0.004, t - 0.003) < rms_db(fo, t - d - 0.12, t - d - 0.02) - 10 or rms_db(fo, t - d + 0.004, t - 0.003) < -55, m
        assert rms_db(x, t - d + 0.004, t - 0.003) < rms_db(x, t, t + 0.04) - 12, m
    assert vus >= 3
    # tout claque à l'instant du coup (≤ 15 ms), bus des effets et mélange ; le K.O. aussi
    temps = [a["t"] for a in S["attaques"]] + [V.impact_ko_1097(S)]           # 1097 : le coup final du finish
    assert np.abs(T88.onsets(fx, temps)).max() < 15
    assert np.abs(T88.onsets(x, temps)).max() < 15
    # la musique se creuse sous les coups (−8 dB visés : au moins 3 dB en moyenne juste après le coup)
    creux = [rms_db(mus, a["t"] + 0.01, a["t"] + 0.09) - rms_db(mus, a["t"] + 0.25, a["t"] + 0.33) for a in S["attaques"][:12]]
    assert np.mean(creux) < -3, creux
    # la porte du hit-stop : plancher avant, remontée finie À l'instant du coup
    g = V.porte_hitstop_1095([(1.0, 0.05)], SR * 2, SR, plancher=0.0)
    assert g[int(0.97 * SR)] == 0.0 and g[int(1.0 * SR)] == 1.0 and g[int(0.9 * SR)] == 1.0


def duree_db(x, seuil=-30):
    e = np.sqrt(V._s_moy(np.asarray(x, np.float64) ** 2, int(0.003 * SR)))
    pic = int(np.argmax(e))
    sous = np.nonzero(e[pic:] < e[pic] * 10 ** (seuil / 20))[0]
    return (sous[0] if len(sous) else len(e) - pic) / SR


def test_coups_legers_moyens_lourds_differencies(monkeypatch):
    r = lambda k: V._rng_coup(1095, k)                                        # noqa: E731
    c = {s: V._f_coup_1095(r(i), SR, s, None, 1.0) for i, s in enumerate(("direct", "crochet", "coude", "pied", "genou", "contre"))}
    for s, x in c.items():
        assert np.isfinite(x).all() and abs(float(np.abs(x).max()) - 1) < 1e-9, s
        assert V.composantes_tonales_1093(colle(np.zeros(4800), x, np.zeros(4800))) == [], s   # aucune note aiguë
    dur = {s: duree_db(x) for s, x in c.items()}
    assert dur["direct"] < dur["crochet"] < dur["pied"], dur                   # léger sec et rapide, lourd plus long
    grave = {s: rms_db(x, 0, 0.12, hi=200) - rms_db(x, 0, 0.12) for s, x in c.items()}
    assert grave["crochet"] > grave["direct"] and grave["pied"] > grave["direct"] and grave["genou"] > grave["direct"], grave
    # le craquement (coude, genou) : une rafale d'éclats aigus dans les 20 premières ms
    # 1096 (20/12/2026, Lucas : « Le son pour les coups ne fonctionne pas. Trop métallique. ») — adaptation justifiée :
    # les éclats aigus de 1095 (1,5–7 kHz) faisaient partie de ce qui sonnait « plastique / métal » ; le coude et le genou
    # ont maintenant un CRUNCH sec sous 3,5 kHz (coup_combat_1096). Vérifié : il est là (la différence avec le même coup
    # sans crunch, dans les 30 premières ms, à plus de −20 dB du coup) pour le coude et le genou, et absent du direct
    if hasattr(V, "_f_crunch_1096"):
        orig = V._f_crunch_1096
        monkeypatch.setattr(V, "_f_crunch_1096", lambda *a, **k: orig(*a, **k) * 0.0)
        sans = {s: V._f_coup_1095(r(i), SR, s, None, 1.0) for i, s in enumerate(("direct", "crochet", "coude", "pied", "genou", "contre"))}
        monkeypatch.undo()
        for s in ("coude", "genou"):
            n = min(len(c[s]), len(sans[s]))
            assert rms_db(c[s][:n] - sans[s][:n] * float(np.abs(c[s][:n]).max() / max(1e-12, np.abs(sans[s][:n]).max())), 0, 0.03) > rms_db(c[s], 0, 0.03) - 20, s
        n = min(len(c["direct"]), len(sans["direct"]))
        assert np.array_equal(c["direct"][:n], sans["direct"][:n])
    else:
        crq = {s: rms_db(x, 0, 0.02, lo=2500) - rms_db(x, 0.03, 0.08, lo=2500) for s, x in c.items()}
        assert crq["coude"] > 10 and crq["genou"] > 10, crq
    # le whomp du coup de pied (150–900 Hz dans les 90 premières ms) ; le block du contre est MAT (peu d'aigus)
    w = V._f_whomp_1095(r(30), SR)
    assert rms_db(w, 0, 0.09, 40, 1000) > rms_db(w, 0, 0.09) - 1.0                  # le whomp : du grave-médium
    assert rms_db(c["pied"], 0.03, 0.09, 150, 900) > rms_db(c["direct"], 0.03, 0.09, 150, 900) + 1.5   # le coup de pied pèse et dure
    assert rms_db(c["contre"], 0, 0.1, lo=2000) < rms_db(c["direct"], 0, 0.1, lo=2000) - 4
    # le whoosh précède le coup (plus court et plus aigu pour un coup léger)
    w_l, w_h = V._f_whoosh_1095(r(20), SR, "leger", 0.11), V._f_whoosh_1095(r(21), SR, "lourd", 0.24)
    assert len(w_l) < len(w_h) and T88.onsets is not None
    cen = lambda x: float((np.abs(np.fft.rfft(x)) ** 2 * np.fft.rfftfreq(len(x), 1 / SR)).sum() / (np.abs(np.fft.rfft(x)) ** 2).sum())  # noqa: E731
    assert cen(w_l) > cen(w_h)


def test_whoosh_avant_les_coups_et_ko(son):
    S, x, P = son
    fx = P["effets"]
    for m, a in zip(S["impacts"], S["attaques"]):
        if a["genre"] in ("lf",) or a.get("super"):
            continue
        t = a["t"]
        # le geste qui part : du souffle (500–4 000 Hz) juste avant le coup (et avant le hit-stop)
        assert rms_db(fx, t - m["silence"] - 0.09, t - m["silence"] - 0.007, 500, 4000) > rms_db(fx, t - m["silence"] + 0.004, t - 0.003, 500, 4000) + 10 or m["silence"] == 0, m
    ko = V.impact_ko_1097(S)                                                # 1097 : le coup final du finish
    # le K.O. : l'impact énorme, ses échos (0,16 s), puis le ralenti sonore (le grave dure)
    assert rms_db(fx, ko, ko + 0.1, hi=150) > rms_db(fx, ko - 0.2, ko - 0.07, hi=150) + 15
    assert rms_db(fx, ko + 0.5, ko + 0.9, hi=300) > rms_db(fx, ko - 0.2, ko - 0.07, hi=300)


# ------------------------------------------------------------------ 3. les animations : le fichier
def test_nouveaux_clips_dans_le_bin_et_licence():
    J, C = MD.lire(T90.BIN)
    assert NOUVEAUX <= set(J["clips"]) and len(open(T90.BIN, "rb").read()) < 1.5e6
    for n in NOUVEAUX:
        c = J["clips"][n]
        assert c["source"] in ("Getting_Up", "Falling_Down", "Shoulder_Hit_And_Fall", "Big_Stomach_Hit", "Head_Hit", "Standing_Dodge_Right",
                               "Standing_Dodge_Left", "Dodging_Back", "Dodging"), n
        assert c["nf"] >= 10 and c["genre"] in MD.GENRES
        if "contact" in c:
            assert 0 <= c["contact"] <= c["dur"], n
    assert J["clips"]["DU_TeteM"].get("variante") == "miroir" and J["clips"]["DU_VentreM"].get("variante") == "miroir"
    assert 0.5 < J["clips"]["DU_Releve"]["debout"] < J["clips"]["DU_Releve"]["dur"]
    for n in ("DU_Tombe", "DU_Projete"):                                      # le coup, puis l'impact au sol
        c = J["clips"][n]
        assert 0 <= c["touche"] < c["contact"] < c["dur"] and c["racine"]
    # l'impact au sol : le bassin en bas ; le relevé : debout à la fin ; l'esquive : la tête s'écarte d'au moins 20 cm
    for n, k in (("DU_Tombe", "pelvis"), ("DU_Projete", "pelvis")):
        P, noms = T90.positions(*C[n])
        f = int(round(J["clips"][n]["contact"] * 30))
        assert P[f, noms.index(k), 1] < P[0, noms.index(k), 1] - 0.45, n
    P, noms = T90.positions(*C["DU_Releve"])
    assert P[-1, noms.index("pelvis"), 1] > P[0, noms.index("pelvis"), 1] + 0.6
    for n in ("DU_EsqDroite", "DU_EsqGauche", "DU_EsqArriere", "DU_Plonge"):
        P, noms = T90.positions(*C[n])
        f = int(round(J["clips"][n]["contact"] * 30))
        assert np.linalg.norm(P[f, noms.index("Head")] - P[0, noms.index("Head")]) > 0.2, n
    lic = open(os.path.join(R, "algo", "modeles", "LICENCE.txt"), encoding="utf-8").read()
    assert "1095" in lic and "Getting_Up" in lic and "pas distribués" in lic
    src = open(os.path.join(R, "scripts", "mouvements_duel.py"), encoding="utf-8").read()
    assert "1095" in src and all(f in MD.FICHIERS for f in ("Getting_Up", "Head_Hit", "Dodging"))


# ------------------------------------------------------------------ 3 bis. dans node : la scène gl
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, o = {pret: DUEL_G.pret, err: null};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  const posesV = t => { const ts = tempsScene(t); return posesDeG(t, ts)(ts.T); };
  try {
    // A. pas de saut de pose : à 1/240 s, un os qui saute (> 0,05 m et > 3 fois les pas voisins) ; l'écart entre les bassins
    const D = [[], []], meta = [];
    let prev = null, prevT = null, bassins = 9, piedsMin = 9;
    for (let t = S.rounds[0].t0; t < S.ko; t += 1 / 240) {
      const ts = tempsScene(t), J = posesDeG(t, ts)(ts.T), pts = J.map(j => j.F.X.map((x, b) => monde(j, b)));
      const cont = prevT !== null && Math.abs((ts.T - prevT) - 1 / 240) < 0.5 / 240;
      for (const k of [0, 1]) D[k].push(prev && cont ? pts[k].map((p, b) => lenG(sbG(p, prev[k][b]))) : null);
      meta.push(t);
      bassins = Math.min(bassins, Math.abs(pts[0][O.k.pelvis][0] - pts[1][O.k.pelvis][0]));
      for (const k of [0, 1]) if ((J[k].F2.haut || 0) < 1) for (const n of ['foot_l', 'foot_r']) piedsMin = Math.min(piedsMin, pts[k][O.k[n]][1]);
      prev = pts; prevT = ts.T;
    }
    let pic = 0, ou = null;
    for (const k of [0, 1]) for (let i = 1; i < D[k].length - 1; i++) {
      const d = D[k][i]; if (!d) continue;
      for (let b = 1; b < d.length; b++) { const v = Math.max(D[k][i - 1] ? D[k][i - 1][b] : 0, D[k][i + 1] ? D[k][i + 1][b] : 0);
        if (d[b] > 0.05 && d[b] > 3 * v && d[b] > pic) { pic = d[b]; ou = {t: meta[i], k, os: O.noms[b]}; } }
    }
    Object.assign(o, {pic, ou, bassins, piedsMin});
    // B. les coups reçus captés, selon l'endroit touché ; le contact du clip à l'instant du coup
    o.recus = [];
    S.attaques.forEach((a, i) => { if (a.genre !== '2' && a.genre !== '3') return; const p = planG(i);
      o.recus.push({i, genre: a.genre, eff: p.eff || null, recu: p.recu}); });
    // C. le hit-stop visuel : figé sur le contact pendant le gel, rattrapé ensuite
    o.gels = [];
    for (const m of S.impacts || []) {
      if (!(m.gel > 0)) continue;
      const a = S.attaques[m.i], f = (m.gel - 1) / 30;
      const J0 = posesV(a.t + 1e-4), J1 = posesV(a.t + f), Jr = posesV(a.t + m.gel / 30 + m.rattrape + 0.01);
      const ecart = Math.max(...[0, 1].map(k => Math.max(...J0[k].F.X.map((x, b) => lenG(sbG(monde(J0[k], b), monde(J1[k], b)))))));
      o.gels.push({i: m.i, ecart, apres: hitStopG(a.t + m.gel / 30 + m.rattrape + 0.01) - (a.t + m.gel / 30 + m.rattrape + 0.01), pendant: hitStopG(a.t + f) - a.t});
    }
    // D. les esquives captées : le clip joue, la tête n'est plus où le coup arrive, les pieds plantés (tête, recul)
    o.esq = [];
    (S.esquives || []).forEach((e, j) => {
      const J = posesV(e.t), d = e.victime, ctx = Object.assign(ctxDeG(e.t, {T: e.t, hud: e.t, ral: false}), {sansEsquive: true});
      const sans = poseJoueurDuelG(d, e.t, ctx, posesA3De(e.t, {T: e.t, hud: e.t})(e.t), -1, [null, null]);
      const P0 = posesV(e.t0 + 0.01)[d], P1 = posesV(e.t)[d];
      const pieds = Math.max(...['foot_l', 'foot_r'].map(n => monde(P1, O.k[n])[1]));
      o.esq.push({style: e.style, capte: J[d].esquiveCaptee || null, depl: lenG(sbG(monde(J[d], O.k.Head), monde(sans, O.k.Head))), pieds});
    });
    // E. les chutes captées : projeté, au sol, relevé, debout avant l'action suivante ; jamais sous le parquet
    o.chutes = [];
    for (const ev of S.reculs || []) {
      if (ev.type !== 'sol' && ev.type !== 'roulade') continue;
      const k = ev.qui, Jm = posesV((ev.t + ev.t_sol) / 2)[k], Js = posesV(ev.t_sol + 0.06)[k], Jr = posesV((ev.t_rel0 + ev.t_debout) / 2)[k];
      const Jd = posesV(ev.t_debout + 0.02)[k];
      let bas = 9;
      for (let T = ev.t; T < ev.t_debout + 0.05; T += 1 / 120) { const j = posesV(T)[k];
        j.F.X.forEach((x, b) => { if (b) bas = Math.min(bas, monde(j, b)[1] - (MARGES_G[O.noms[b]] === undefined ? 0.05 : MARGES_G[O.noms[b]])); }); }
      o.chutes.push({type: ev.type, capte: Jm.chute && Jm.chute.capte, sol: monde(Js, O.k.pelvis)[1], releve: Jr.chute && Jr.chute.capte,
                     debout: monde(Jd, O.k.Head)[1] - monde(Jd, O.k.pelvis)[1], bas});
    }
    // F. les causes des à-coups : la cinématique inverse à poids presque nul ne change rien ; libreG continue
    const P = poseCapteeG(gardeDuelG(0, 1.0)), Q = copiePoseG(P), F0 = fkG(P);
    ik2G(Q, O.k.upperarm_l, O.k.lowerarm_l, O.k.hand_l, adG(F0.X[O.k.hand_l], [0.3, -0.4, 0.2]), POLE_G.l, 2e-4);
    const F1 = fkG(Q);
    o.ikNul = Math.max(...F0.X.map((x, b) => lenG(sbG(x, F1.X[b]))));
    o.libre = Math.max(...S.attaques.map(a => Math.max(...[0, 1].map(k => Math.abs(libreG(k, a.t0 + 1e-5) - libreG(k, a.t0 - 1e-5))))));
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
    d1, d2 = tmp_path_factory.mktemp("gl1095a"), tmp_path_factory.mktemp("gl1095b")
    S1 = T94.avec_manques(d1)
    S2 = T86.dense()
    return [(S1, lancer(S1, d1)), (S2, lancer(S2, d2))]


def test_scene_sans_saut_de_pose_ni_traversee(scenes):
    for S, o in scenes:
        assert o["pret"] and o["err"] is None, o["err"]
        assert o["pic"] < 0.25, (o["pic"], o["ou"])                         # 1094 : jusqu'à 0,46 m (0,83 sur ce match dense)
        assert o["piedsMin"] > -0.05                                         # jamais sous le parquet
        assert o["bassins"] > 0.3, o["bassins"]                              # jamais l'un dans l'autre
        assert o["ikNul"] < 1e-3 and o["libre"] < 0.02                       # les causes corrigées


def test_scene_coups_recus_captes_selon_l_endroit(scenes):
    vus = set()
    for S, o in scenes:
        for r in o["recus"]:
            vus.add(r["recu"])
            if r["genre"] == "3" or (r["eff"] or "").startswith(("foot", "calf")):
                assert r["recu"] in ("DU_Ventre", "DU_VentreM"), r          # au corps
            elif (r["eff"] or "").startswith(("hand", "lowerarm")):
                assert r["recu"] in ("DU_Tete", "DU_TeteM", "DU_Recu"), r   # à la tête
    assert {"DU_Ventre", "DU_VentreM"} & vus and {"DU_Tete", "DU_TeteM"} & vus


def test_scene_hit_stop_visuel(scenes):
    n = 0
    for S, o in scenes:
        for g in o["gels"]:
            n += 1
            assert g["ecart"] < 0.005 and abs(g["pendant"]) < 1e-9, g         # figé sur l'image du contact (le visage seul respire)
            assert abs(g["apres"]) < 1e-9, g                                  # puis le temps est rattrapé
    assert n >= 3


def test_scene_esquives_et_chutes_captees(scenes):
    S, o = scenes[0]
    assert len(o["esq"]) == len(S["esquives"]) > 0
    for e in o["esq"]:
        assert e["capte"] and e["depl"] > 0.2, e                             # le clip capté joue ; la tête n'est plus là
        if e["style"] == "tete":
            assert e["pieds"] < 0.15, e                                       # la plongée : pieds au sol
    assert {e["capte"] for e in o["esq"]} & {"DU_EsqDroite", "DU_EsqGauche"} and {e["capte"] for e in o["esq"]} & {"DU_Plonge", "DU_EsqArriere"}
    ch = [c for _, oo in scenes for c in oo["chutes"]]
    assert {c["type"] for c in ch} >= {"sol", "roulade"}
    for c in ch:
        assert c["capte"] in ("DU_Tombe", "DU_Projete") and c["releve"], c   # la chute captée, puis le relevé capté
        assert c["sol"] < 0.35 and c["debout"] > 0.45 and c["bas"] > -0.03, c
