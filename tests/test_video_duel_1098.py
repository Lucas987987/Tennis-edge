# -*- coding: utf-8 -*-
"""Paquet 1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») — la vidéo Duel basket, LA FIN
DE ROUND des quarts 1 à 3 (basket/video_duel.py, règle avant STINGER_1098) :

1. LE STINGER à la place de la corne de quart : roulement de caisse claire qui monte, double frappe de taiko, accord
   orchestral court de MI MINEUR (cordes, cuivres, timbale) et boom SUR LA SIRÈNE (t_fin), la salle qui crie et
   applaudit ; ANTI-SIFFLET STRICT (rien de tonal au-dessus de 1,5 kHz) ; à chaque fin de quart 1 à 3, aux vrais instants.
2. PLUS DE CORNE DE QUART (choix de 1098 : supprimée, elle frottait avec l'accord) ; la CORNE FINALE ne change pas (même
   fonction, même instant, même gain).
3. LA RELANCE sous le bandeau du round suivant : une mesure calée sur l'apparition du bandeau et sur la grille (156 BPM),
   le round repart SUR LE TEMPS (crash à la barre de mesure) et, ensuite, note pour note comme avant ; la musique se tait
   sous le stinger ; INTENSITÉ CROISSANTE Q1→Q2, Q2→Q3, Q3→Q4.
4. LES NIVEAUX (−16 à −14 LUFS, vraie crête ≤ −1 dB), l'anti-sifflet (effets et foule stricts, musique et mélange en mode
   riche), la version courte (stinger entier si le plan montre la sirène, rien sinon).
Pas de réseau, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
import os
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
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué)

SR = 48000
S16 = 60.0 / V.BPM_1095 / 4
MESURE = 16 * S16


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def colle(*m):
    return np.concatenate([np.asarray(x, np.float64) for x in m])


def mono(x):
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def rms_db(x, a, b, lo=None, hi=None):
    m = mono(x)
    if lo or hi:
        m = V._s_filtre(m, SR, lo=lo, hi=hi)
    seg = m[max(0, int(a * SR)):int(b * SR)]
    return 10 * np.log10(float((seg ** 2).mean()) + 1e-20)


@pytest.fixture(scope="module")
def duel(tmp_path_factory):
    """Le petit match de 1084 (4 quarts), sa bande-son et ses pistes."""
    S = T84.preparer(tmp_path_factory.mktemp("duel1098"))[1]
    V._PISTES_1088.clear()
    x = np.array(V.bande_son(S), np.float64)
    return S, x, V.pistes_son(S)


# ------------------------------------------------------------------ 1. le stinger
def test_stinger_roulement_taikos_accord_de_mi_mineur_sans_sifflet():
    x, av = V.stinger_1098(V._rng_coup(1098, 1), SR, 0.8)
    assert x.ndim == 2 and x.shape[1] == 2 and np.isfinite(x).all() and abs(float(np.abs(x).max()) - 1) < 1e-9
    assert abs(av - V.STINGER_1098['avance'] * S16) < 1e-12 and abs(av - 4 * S16) < 1e-12   # l'accord une noire après le début
    # anti-sifflet STRICT (c'est un effet) : rien de tonal au-dessus de 1,5 kHz, ni dans le stinger, ni dans l'accord seul
    pad = np.zeros((4800, 2))
    assert V.composantes_tonales_1093(colle(pad, x, pad)) == []
    acc = V._f_accord_1098(V._rng_coup(1098, 2), SR, 0.8)
    assert V.composantes_tonales_1093(colle(pad, acc, pad)) == []
    # le roulement MONTE : chaque coup (triple croche) plus fort que le précédent (aigu : le timbre de la caisse)
    coups = [rms_db(x, k * S16 / 2, k * S16 / 2 + 0.02, lo=1500) for k in range(V.STINGER_1098['roulement'])]
    assert all(b > a for a, b in zip(coups, coups[1:])), coups
    assert coups[-1] - coups[0] > 6
    # la double frappe de taiko (grave) : une double croche avant la sirène, puis sur la sirène
    for j, st in enumerate(V.STINGER_1098['taikos']):                                   # (la seconde sur la queue de la première)
        t = st * S16
        assert rms_db(x, t, t + 0.04, hi=200) > rms_db(x, t - 0.03, t - 0.002, hi=200) + (6 if j == 0 else 3), st
    # l'accord sur la sirène : le médium (cordes et cuivres, 200–1 450 Hz) éclate à av
    assert rms_db(x, av, av + 0.1, lo=200, hi=1450) > rms_db(x, av - 0.06, av - 0.005, lo=200, hi=1450) + 6
    # MI MINEUR : les notes de l'accord (mi, sol, si) dominent leurs voisines (fa, sol♯, do) dans le spectre de l'accord
    s = mono(acc)[:int(0.5 * SR)]
    X = np.abs(np.fft.rfft(s * np.hanning(len(s))))
    f = np.fft.rfftfreq(len(s), 1 / SR)

    def niv(m):
        h = V._hz2(m)
        return X[(f > h * 0.985) & (f < h * 1.015)].max()
    for note, voisines in ((52, (53,)), (55, (56, 54)), (59, (60,)), (64, (65,)), (47, (48,))):
        assert niv(note) > 2 * max(niv(v) for v in voisines), (note, niv(note), [niv(v) for v in voisines])
    # le tonal sous 1,45 kHz : au-dessus, de l'éclat (bruit) seulement, faible
    assert (X[f > 1600] ** 2).sum() < 0.03 * (X[(f > 60) & (f < 1450)] ** 2).sum()


def test_stinger_a_chaque_fin_de_quart_et_plus_de_corne_de_quart(tmp_path, monkeypatch):
    S = T84.preparer(tmp_path)[1]
    R_ = S["rounds"]
    assert len(R_) >= 4
    cornes, stingers, poses = [], [], []
    vraie_corne, vrai_stinger = V._f_corne_1094, V.stinger_1098

    def espion_corne(rng, sr, finale=False, q=1):
        x = vraie_corne(rng, sr, finale, q)
        cornes.append((q, finale, x))
        return x

    def espion_stinger(rng, sr, d=0.8):
        x, av = vrai_stinger(rng, sr, d)
        stingers.append((x, av, d))
        return x, av
    monkeypatch.setattr(V, "_f_corne_1094", espion_corne)
    monkeypatch.setattr(V, "stinger_1098", espion_stinger)
    poser = V._Piste.poser

    def pose(self, t, x, g=1.0, pan=0.0):
        poses.append((t, x, g))
        return poser(self, t, x, g, pan)
    monkeypatch.setattr(V._Piste, "poser", pose)
    n = int((S["duree"] + 1) * SR)
    V.effets_son(S, n, SR)
    # une seule corne : la FINALE, à la sirène du dernier quart, gain 0,8 (inchangée depuis 1094)
    assert [(q, f) for q, f, _ in cornes] == [(R_[-1]["q"], True)]
    t_c = [(p[0], p[2]) for p in poses if p[1] is cornes[0][2]]
    assert t_c == [(R_[-1]["t_fin"], 0.8)]
    assert abs(len(cornes[0][2]) / SR - V.duree_corne_1094(4, 4)) < 1e-3 and V.duree_corne_1094(4, 4) == 1.8
    # un stinger par fin de quart 1 à 3, l'accord SUR la sirène (posé à t_fin − avance)
    assert len(stingers) == len(R_) - 1
    for (x, av, d), r, r2 in zip(stingers, R_[:-1], R_[1:]):
        t = [p[0] for p in poses if p[1] is x]
        assert len(t) == 1 and abs(t[0] + av - r["t_fin"]) < 1e-9, (t, r)
        assert 0.45 <= d <= 0.9 and abs(d - min(0.9, max(0.45, r2["t0"] - r["t_fin"] + 0.1))) < 1e-9
    # dans le bus des effets : la part des stingers est exactement ce qu'ils ajoutent (linéaire), l'accord claque à t_fin
    monkeypatch.setattr(V._Piste, "poser", poser)
    monkeypatch.setattr(V, "stinger_1098", vrai_stinger)
    st = V.part_stingers_1098(S, n, SR)
    assert st["sirenes"] == [(r["t_fin"], stingers[0][1]) for r in R_[:-1]]
    avec = V.effets_son(S, n, SR)
    monkeypatch.setattr(V, "stinger_1098", lambda rng, sr, d=0.8: (np.zeros((int(1.5 * sr), 2)), 4 * S16))
    seule = avec - V.effets_son(S, n, SR)
    assert np.abs(seule - st["x"]).max() < 1e-9 * max(1.0, float(np.abs(seule).max()))
    for r in R_[:-1]:
        tf = r["t_fin"]
        assert rms_db(seule, tf, tf + 0.1) > rms_db(seule, tf - 0.8, tf - 0.45) + 30          # rien avant le roulement
        assert rms_db(seule, tf, tf + 0.1) > rms_db(seule, tf - 0.38, tf - 0.2) + 3           # l'accent sur la sirène
    assert rms_db(seule, R_[-1]["t_fin"] - 0.5, R_[-1]["t_fin"] + 1.5) < -150                  # rien à la fin du match
    assert V.composantes_tonales_1093(seule) == []


def test_la_salle_applaudit_au_stinger(tmp_path, monkeypatch):
    S = T84.preparer(tmp_path)[1]
    poses = []
    poser = V._Piste.poser
    monkeypatch.setattr(V._Piste, "poser", lambda self, t, x, g=1.0, pan=0.0: (poses.append(t), poser(self, t, x, g, pan))[1])
    V.foule_son(S, int((S["duree"] + 1) * SR), SR)
    R_ = S["rounds"]
    for r in R_[:-1]:
        assert any(abs(t - (r["t_fin"] + 0.03)) < 1e-9 for t in poses) and any(abs(t - (r["t_fin"] + 0.06)) < 1e-9 for t in poses)
    assert not any(abs(t - (R_[-1]["t_fin"] + 0.03)) < 1e-9 or abs(t - (R_[-1]["t_fin"] + 0.06)) < 1e-9 for t in poses)


# ------------------------------------------------------------------ 2. la relance sous le bandeau
def test_relance_calee_sur_le_bandeau_et_la_grille(duel):
    S, _, P = duel
    R_ = S["rounds"]
    secs = V.sections_son(S)
    for j, r in enumerate(R_):
        prem = next(s for s in secs if s["genre"] in ("round", "montee") and abs(s["t0"] - r["t0"]) < 1e-3)
        if j == 0:
            assert "relance" not in prem
            continue
        assert prem["relance"] == min(j, 3) and abs(prem["ancre"] - r["t0"]) < 1e-3       # ancrée à l'apparition du bandeau
        tr = next(s for s in secs if s["genre"] == "transition" and abs(s["t1"] - r["t0"]) < 1e-3)
        assert tr["fin_quart"] == min(j, 3) and abs(tr["t0"] - R_[j - 1]["t_fin"]) < 1e-3
        t_at = V.atterrissage_1098(prem)
        assert abs(V.atterrissage_1098(prem, True) - (r["t0"] + MESURE)) < 1e-6           # une mesure, le round sur le temps
        assert (t_at is None) == (prem["t1"] < r["t0"] + MESURE + V.MARGE_1098)           # (sauf coupé juste après : pas de crash)
    # les motifs : sur la grille (doubles croches, une triple croche au plus fin), dans la mesure, orgue sous 1,5 kHz
    for niv, Rl in V.RELANCE_1098.items():
        pas = list(Rl["kick"]) + list(Rl["caisse"]) + list(Rl["roul"]) + list(Rl["claps"]) + [z[0] for z in Rl["basse"]]
        pas += [z[0] for z in Rl["orgue"]] + [z[0] for z in Rl["guitare"]] + list(Rl["taiko"]) + [z[0] for z in Rl["cuivres"]]
        assert all(0 <= p < 16 and abs(p * 2 - round(p * 2)) < 1e-9 for p in pas), niv
        assert all(-4 <= p < 0 and abs(p * 2 - round(p * 2)) < 1e-9 for p, _ in Rl["prise"]) and all(-4 <= p < 0 for p in Rl["prise_taiko"])
        assert all(V._hz2(min(79, V._degre_1095(d))) < 1500 for _, d, _ in Rl["orgue"])
        assert [V._degre_1095(d) for _, d, _ in Rl["orgue"]][-1] == max(V._degre_1095(d) for _, d, _ in Rl["orgue"])   # le riff MONTE
    # dans la musique : silence sous le stinger, la relance part avec le bandeau, le crash à l'atterrissage
    mus = P["musique"]
    vus = 0
    for j, r in enumerate(R_[1:], 1):
        tf, t0, t_at = R_[j - 1]["t_fin"], r["t0"], r["t0"] + MESURE
        prem = next(s for s in secs if s.get("relance") and abs(s["t0"] - t0) < 1e-3)
        base = rms_db(mus, tf - 0.7, tf - 0.1)
        assert rms_db(mus, tf + V.COUPE_1098 + 0.02, tf + 0.3, lo=150) < base - 20, j       # la musique se tait sous l'accord
        assert rms_db(mus, t0, t0 + 0.12, lo=150) > rms_db(mus, tf + V.COUPE_1098 + 0.02, tf + 0.3, lo=150) + 15, j   # la relance démarre au bandeau
        # (au-dessus de 150 Hz : la queue sub-grave d'un boom du round, s'il y en a un, n'est pas de la musique jouée ici)
        sil = [t for t, d in V.silences_son_1095(S) if t_at - 0.1 < t < t_at + d + 0.1]   # (pas sous un hit-stop)
        if V.atterrissage_1098(prem) is not None and not sil:
            vus += 1
            assert rms_db(mus, t_at, t_at + 0.06, lo=5000) > rms_db(mus, t_at - 0.08, t_at - 0.005, lo=5000) + 3, j   # crash sur le temps
    assert vus >= 1


def test_le_round_repart_note_pour_note(duel, monkeypatch):
    """Après l'atterrissage, le round joue exactement ce qu'il jouait sans relance (mêmes sons, instants, gains)."""
    S = duel[0]
    secs = V.sections_son(S)
    k = next(i for i, s in enumerate(secs) if s.get("relance") and V.atterrissage_1098(s) is not None)
    t_at = V.atterrissage_1098(secs[k])
    sans = [dict(s) for s in secs]
    sans[k].pop("relance")
    poses = []
    poser = V._Piste.poser

    def pose(self, t, x, g=1.0, pan=0.0):
        poses.append((round(t, 9), round(float(g), 9), str(pan), len(x), round(float(np.asarray(x).sum()), 6)))
        return poser(self, t, x, g, pan)
    monkeypatch.setattr(V._Piste, "poser", pose)
    n = int((secs[k]["t1"] + 2) * SR)
    sous = [s for s in secs[:k + 1]]
    V.musique(sous, n, 1098, SR)
    a = [p for p in poses if t_at + 1e-3 < p[0] < secs[k]["t1"]]
    poses.clear()
    V.musique([s for s in sans[:k + 1]], n, 1098, SR)
    b = [p for p in poses if t_at + 1e-3 < p[0] < secs[k]["t1"]]
    assert a and sorted(a) == sorted(b)


def test_intensite_croissante_q1_q3(duel):
    S, _, P = duel
    Rl = V.RELANCE_1098
    nb = {k: sum(len(Rl[k][f]) for f in ("kick", "caisse", "roul", "claps", "basse", "orgue", "guitare", "taiko", "cuivres")) + 16 // Rl[k]["charley"]
          for k in (1, 2, 3)}
    assert nb[1] < nb[2] < nb[3], nb
    fam = {k: {f for f in ("guitare", "taiko", "cuivres") if Rl[k][f]} for k in (1, 2, 3)}
    assert fam[1] < fam[2] < fam[3]
    assert Rl[1]["montee"] < Rl[2]["montee"] < Rl[3]["montee"] and len(Rl[1]["prise"]) < len(Rl[2]["prise"]) < len(Rl[3]["prise"])
    # mesuré dans la musique du petit match : chaque relance plus forte que la précédente
    R_ = S["rounds"]
    lu = [V.lufs(np.asarray(P["musique"][int(r["t0"] * SR):int((r["t0"] + MESURE) * SR)], np.float64), SR) for r in R_[1:4]]
    assert lu[0] < lu[1] < lu[2], lu


# ------------------------------------------------------------------ 3. niveaux, anti-sifflet, version courte
def test_niveaux_et_anti_sifflet(duel):
    S, x, P = duel
    assert -16.0 <= V.lufs(x, SR) <= -14.0
    assert 20 * np.log10(float(V._s_crete_vraie(x).max())) <= -1.0
    det = V.composantes_tonales_1093
    assert det(P["effets"]) == [] and det(P["foule"]) == [] and det(P["stingers"]) == []
    assert det(P["musique"], riches=True) == [] and det(x, riches=True) == []
    # le moment de la fin de round reste au niveau du jeu (ni trou, ni explosion) : à ±6 dB du round qui précède
    for r in S["rounds"][:-1]:
        tf = r["t_fin"]
        assert abs(rms_db(x, tf, tf + 0.5) - rms_db(x, tf - 2.5, tf - 0.4)) < 6, r["q"]


def test_version_courte_stinger_entier_ou_rien(duel):
    S, x, P = duel
    # synthétique : un plan qui montre la sirène garde le stinger entier ; un plan qui s'arrête avant n'en a rien
    n = 10 * SR
    st = np.zeros((n, 2))
    tf, av = 5.0, 4 * S16
    st[int((tf - av) * SR):int((tf + 1.0) * SR)] = 0.1
    Pf = {"stingers": st, "sirenes": [(tf, av)]}
    plans = [{"t0": 3.0, "n": 60}, {"t0": 7.0, "n": 30}]                                      # 3,0–5,0 puis 7,0–8,0
    y = VC.stingers_courts(Pf, plans, 3 * SR, SR)
    o = 2.0                                                                                    # la sirène à 2,0 s (court)
    assert np.abs(y[int((o - av) * SR) + 10:int((o + 0.99) * SR)] - 0.1).max() < 1e-12      # entier, sur le raccord
    assert np.abs(y[:int((o - av) * SR) - 10]).max() == 0
    y2 = VC.stingers_courts(Pf, [{"t0": 3.0, "n": 45}], 2 * SR, SR)                          # 3,0–4,5 : la sirène pas montrée
    assert np.abs(y2).max() == 0
    # la relance seulement si le plan montre l'apparition du bandeau
    r2 = S["rounds"][1]
    plan = {"plans": [{"nom": "accroche", "t0": 0.0, "t1": 1.0, "n": 30},
                      {"nom": "a", "t0": r2["t0"] + 0.5, "t1": r2["t0"] + 2.5, "n": 60},
                      {"nom": "b", "t0": S["rounds"][2]["t0"], "t1": S["rounds"][2]["t0"] + 2.0, "n": 60}]}
    sc = VC.sections_courtes(S, plan)
    rel = [s for s in sc if s.get("relance")]
    assert len(rel) == 1 and rel[0]["relance"] == 2 and abs(rel[0]["t0"] - 3.0) < 1e-3
    # le vrai son court : niveaux et anti-sifflet
    p = VC.plan_court(S)
    c = np.asarray(VC.son_court(S, p, V.bande_son(S)), np.float64)
    assert -16.0 <= V.lufs(c, SR) <= -14.0 and 20 * np.log10(float(V._s_crete_vraie(c).max())) <= -1.0
    assert V.composantes_tonales_1093(c, SR, riches=True) == []


def test_documente_et_original():
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    assert "1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. »)" in src
    for mot in ("STINGER_1098", "RELANCE_1098", "stinger_1098", "atterrissage_1098"):
        assert mot in src
    bloc = src[src.index("STINGER_1098 = "):src.index("def stinger_1098")]
    assert not any(w in bloc.lower() for w in V.INTERDITS_OEUVRES)                          # aucun nom d'œuvre existante
