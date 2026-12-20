# -*- coding: utf-8 -*-
"""Paquet 1094 (19/12/2026, Lucas : « Il faut changer le buzzer à chaque fin de quart-temps et à la fin du match. Que les
joueurs tombent au sol ou esquivent des coups, et que le super pouvoir soit meilleur. […] Ça peut être une balle de feu.
Les joueurs peuvent reculer quand ils prennent un coup. ») — la vidéo Duel basket :

1. LA CORNE DE SALLE : une corne à chaque fin de quart (≈ 0,9 s, variée d'un quart à l'autre), une corne FINALE plus
   grave et plus longue (≈ 1,8 s) suivie de la clameur ; aux vrais instants (la sirène de chaque round) ; aucune
   composante tonale soutenue au-dessus de 1,5 kHz (détecteur de 1093), attaque nette.
2. LES ESQUIVES : les tirs manqués du jeu par jeu (NBA et Europe ; ni lancers francs, ni tirs contrés), la règle (au
   plus une entre deux actions, la plus importante, au plus 4, 2 par quart, 2 d'ouverture, rien si le rythme est au
   plancher, l'échelle des paniers jamais écrasée de plus de 12 %), paniers et chrono inchangés, rien sans tirs manqués.
3. LE RECUL ET LES CHUTES : la règle (distance selon le coup, chute sur le dunk / le plus gros 3 points / la boule de feu
   quand le temps le permet, relevé avant la prochaine action, suivi de l'attaquant) ; dans node (HORLOGE FIXÉE, harnais
   du test 1090) : le recul réel de la scène gl est celui de la règle, pas de saut de pose dans les chutes, le corps
   jamais sous le parquet, les pieds posés ne glissent pas (pas), le petit saut décolle les pieds, debout avant la
   prochaine action, esquives qui évitent vraiment le coup.
4. LA BOULE DE FEU : même règle et mêmes instants que le super tir 1093, l'étiquette « +2 · BOULE DE FEU ! », le son
   (feu qui gronde, crépitements, explosion sub-grave, crépitement qui s'éteint ; rien de tonal aigu), dans node : le
   ballon contre la poitrine puis la passe à deux mains, flammes aux couleurs du feu avec un liseré de l'équipe, la
   caméra qui fait le tour, les marques de brûlé, le dessin sans erreur ; garde-fou (aucun nom d'œuvre existante).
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
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué)
import test_video_duel_1093 as T93  # noqa: E402  (vérification des instants du super tir)
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes)
import test_mouvements_duel_1090 as T90  # noqa: E402  (harnais node à horloge fixée)

NODE = shutil.which("node")
SR = 48000
EPS = 1e-6


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


# ------------------------------------------------------------------ les données : le petit match de 1084 + des tirs manqués
def tir_manque(q, chrono, eq, pid, trois=False):
    p = T84.jeu(q, chrono, eq, [pid], "Step Back Jump Shot" if trois else "Pullup Jump Shot", 0, "95" if trois else "92")
    if trois:
        p.update(coordinate={"x": 5, "y": 20}, pointsAttempted=3)
    return p


def resume_avec_manques():
    """Le petit match (Dončić 14, Ball 9) et des tirs manqués : avant le premier panier du Q1 (ouverture), deux dans le
    même intervalle du Q4 (un 3 points : le plus important), d'autres entre deux paniers ; un lancer franc manqué (ignoré)."""
    r = T84.resume_espn()
    r["plays"] += [tir_manque(1, "11:30", T84.MIN_ID, T84.BALL), tir_manque(1, "8:00", T84.MIN_ID, T84.BALL),
                   T84.jeu(1, "6:05", T84.LAL_ID, [T84.DON], "Free Throw - 2 of 2", 0, "99"),
                   tir_manque(2, "6:00", T84.LAL_ID, T84.DON), tir_manque(3, "9:00", T84.LAL_ID, T84.DON, trois=True),
                   tir_manque(4, "3:30", T84.MIN_ID, T84.BALL), tir_manque(4, "3:40", T84.MIN_ID, T84.BALL, trois=True)]
    r["plays"].sort(key=lambda p: (p["period"]["number"], -V.secondes(p["clock"]["displayValue"])))
    return r


def avec_manques(tmp_path):
    f = tmp_path / "resume_manques.json"
    f.write_text(json.dumps(resume_avec_manques()), encoding="utf-8")
    return V.preparer([{}, {"matchs": [T84.match()]}], {"N": T84.suivi()}, "", pbp=str(f), reseau=False)[1]


def petit(tmp_path):
    return T84.preparer(tmp_path)[1]


def colle(*m):
    return np.concatenate([np.asarray(x, np.float64) for x in m])


def rms_db(x, a, b, lo=None, hi=None):
    m = x.mean(axis=1) if np.asarray(x).ndim == 2 else np.asarray(x)
    if lo or hi:
        m = V._s_filtre(np.asarray(m, np.float64), SR, lo=lo, hi=hi)
    seg = np.asarray(m[int(a * SR):int(b * SR)], np.float64)
    return 10 * np.log10(float((seg ** 2).mean()) + 1e-20)


# ------------------------------------------------------------------ 1. la corne de salle
def test_cornes_sans_note_aigue_attaque_nette_et_variees():
    det = V.composantes_tonales_1093
    pad = np.zeros(4800)
    cornes = {q: V._f_corne_1094(V._rng_coup(1094, q), SR, False, q) for q in (1, 2, 3, 4)}
    finale = V._f_corne_1094(V._rng_coup(1094, 9), SR, True, 4)
    for x in list(cornes.values()) + [finale]:
        assert np.isfinite(x).all() and 0.5 < float(np.abs(x).max()) <= 1.0 + 1e-9
        assert det(colle(pad, x, pad)) == []                                # aucune note aiguë soutenue (> 1,5 kHz)
        env = np.abs(x)
        assert env[:int(0.03 * SR)].max() > 0.7 * env.max()                 # l'attaque nette (moins de 30 ms)
        X = np.abs(np.fft.rfft(x)) ** 2
        f = np.fft.rfftfreq(len(x), 1 / SR)
        assert X[(f > 150) & (f < 1450)].sum() > 0.97 * X.sum()             # une corne grave et riche (150 Hz – 1,45 kHz)
    durees = [len(cornes[q]) / SR for q in (1, 2, 3, 4)]
    assert all(0.85 <= d <= 0.95 for d in durees) and len(set(round(d, 3) for d in durees)) > 1   # ≈ 0,9 s, variées
    assert abs(len(finale) / SR - 1.8) < 1e-3                               # la finale : 1,8 s
    centre = lambda x: float((np.abs(np.fft.rfft(x)) ** 2 * np.fft.rfftfreq(len(x), 1 / SR)).sum() / (np.abs(np.fft.rfft(x)) ** 2).sum())  # noqa: E731
    assert centre(finale) < min(centre(cornes[q]) for q in (1, 2, 3, 4))   # plus grave
    assert not np.allclose(cornes[1][:20000], cornes[2][:20000])            # d'un quart à l'autre, la corne change un peu
    assert V.duree_corne_1094(4, 4) == 1.8 and V.duree_corne_1094(1, 4) == 0.9


def test_cornes_aux_instants_des_rounds_puis_la_clameur(tmp_path, monkeypatch):
    S = petit(tmp_path)
    appels, poses = [], []
    vrai = V._f_corne_1094

    def espion(rng, sr, finale=False, q=1):
        x = vrai(rng, sr, finale, q)
        appels.append((q, finale, x))                                       # (la corne gardée : comparée par identité)
        return x
    monkeypatch.setattr(V, "_f_corne_1094", espion)
    poser = V._Piste.poser

    def pose(self, t, x, g=1.0, pan=0.0):
        poses.append((t, x, g))
        return poser(self, t, x, g, pan)
    monkeypatch.setattr(V._Piste, "poser", pose)
    n = int((S["duree"] + 1) * SR)
    V.effets_son(S, n, SR)
    R_ = S["rounds"]
    # 1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») — adaptation justifiée : plus de
    # corne aux fins des quarts 1 à 3 (le stinger de fin de round la remplace, vérifié par le test 1098) ; la corne
    # FINALE reste, à la sirène du dernier quart, sans décalage
    R_ = R_[-1:]
    assert [(q, f) for q, f, _ in appels] == [(r["q"], True) for r in R_]   # la finale au dernier quart, seule
    for (q, f, i), r in zip(appels, R_):
        t = [p[0] for p in poses if p[1] is i]
        assert len(t) == 1 and abs(t[0] - r["t_fin"]) < 1e-9                  # à la sirène du round (t_fin), sans décalage
    # la corne finale est suivie de la clameur de la salle (avant le K.O.)
    poses.clear()
    V.foule_son(S, n, SR)
    tf = R_[-1]["t_fin"]
    assert any(abs(t - (tf + 0.22)) < 1e-9 for t, _, _ in poses)
    # dans la bande-son : la corne seule (les effets avec et sans) commence à t_fin et dure ce qu'elle doit durer
    monkeypatch.setattr(V, "_f_corne_1094", vrai)
    monkeypatch.setattr(V._Piste, "poser", poser)
    avec = V.effets_son(S, n, SR)
    monkeypatch.setattr(V, "_f_corne_1094", lambda rng, sr, finale=False, q=1: np.zeros(int(V.duree_corne_1094(99 if finale else q, 99 if finale else q + 1) * sr)))
    seule = avec - V.effets_son(S, n, SR)
    for r in R_:
        d = V.duree_corne_1094(r["q"], r["q"])
        assert rms_db(seule, r["t_fin"] + 0.02, r["t_fin"] + d - 0.1) > rms_db(seule, r["t_fin"] - 0.3, r["t_fin"] - 0.02) + 30
    assert V.composantes_tonales_1093(seule) == []


# ------------------------------------------------------------------ 2. les esquives : les tirs manqués du jeu par jeu
def test_tirs_manques_nba_et_europe():
    j1, j2 = {"id": "N:" + T84.BALL}, {"id": "N:" + T84.DON}
    P = V.reduire_espn(resume_avec_manques())
    L = V.tirs_manques_1094(P, j1, j2)
    # Ball : 11:30, 8:00, 3:40 (3 points), 3:30 ; Dončić : 6:00, 9:00 (3 points), 0:30 — jamais le lancer franc manqué
    # ni le tir contré (deux participants : c'est un contre)
    vus = [(x["q"], V.chrono_txt(x["reste"]), x["qui"], x["valeur"]) for x in L]
    assert (1, "11:30", 0, 2) in vus and (4, "3:40", 0, 3) in vus and (3, "9:00", 1, 3) in vus and (4, "0:30", 1, 2) in vus
    assert not any(q == 2 and c == "8:10" for q, c, _, _ in vus) and not any(q == 1 and c == "6:05" for q, c, _, _ in vus)
    assert len(L) == 7
    assert V.tirs_manques_1094(V.reduire_espn(T84.resume_espn()), j1, j2) == [{"q": 4, "reste": 30.0, "qui": 1, "valeur": 2}]
    assert V.tirs_manques_1094(None, j1, j2) == [] and V.tirs_manques_1094({"genre": "nba", "L": []}, j1, j2) == []
    # Europe : 2FGA / 3FGA ; le tir rejeté par un contre (AG du même joueur, 3 s) n'est pas une esquive ; FTA jamais
    E = {"genre": "europe", "L": [[1, "09:00", "PAN", "P1", "2FGA", 0, 0, ""], [1, "08:00", "PAN", "P1", "3FGA", 0, 0, ""],
                                  [1, "07:00", "PAN", "P1", "2FGA", 0, 0, ""], [1, "07:01", "OLY", "P2", "FV", 0, 0, ""],
                                  [1, "07:00", "PAN", "P1", "AG", 0, 0, ""], [2, "05:00", "OLY", "P2", "FTA", 0, 0, ""],
                                  [2, "04:00", "OLY", "P9", "2FGA", 0, 0, ""], [2, "03:00", "OLY", "P2", "3FGA", 0, 0, ""]]}
    L = V.tirs_manques_1094(E, {"id": "E:P1"}, {"id": "E:P2"})
    assert [(x["q"], x["reste"], x["qui"], x["valeur"]) for x in L] == [(1, 540.0, 0, 2), (1, 480.0, 0, 3), (2, 180.0, 1, 3)]


def test_regle_des_esquives_fidele_et_plafonnee(tmp_path):
    S, S0 = avec_manques(tmp_path), petit(tmp_path)
    E, att = S["esquives"], S["attaques"]
    assert E and S0["esquives"] == []                                       # sans tirs manqués : aucune esquive
    assert len(E) <= V.ESQ_1094["max"] == 4 and sum(e["bandeau"] for e in E) <= V.ESQ_1094["ouverture"] == 2
    for q in {e["q"] for e in E}:
        assert sum(1 for e in E if e["q"] == q and not e["bandeau"]) <= V.ESQ_1094["par_quart"] == 2
    rates = V.tirs_manques_1094(V.reduire_espn(resume_avec_manques()), {"id": "N:" + T84.BALL}, {"id": "N:" + T84.DON})
    for e in E:
        # un vrai tir manqué du jeu par jeu, du tireur (qui), esquivé par l'autre (victime)
        assert any(r["q"] == e["q"] and r["reste"] == e["reste"] and r["qui"] == e["qui"] and r["valeur"] == e["valeur"] for r in rates)
        assert e["victime"] == 1 - e["qui"] and e["chrono"] == V.chrono_txt(e["reste"]) and e["etiquette"] == "ESQUIVE !"
        a = att[e["avant"]]                                                 # l'action qui la suit au jeu par jeu
        assert a["q"] == e["q"] and a["reste"] < e["reste"]
        prec = [b for b in att if b["q"] == e["q"] and b["reste"] > e["reste"]]
        assert bool(prec) != e["bandeau"]                                   # l'ouverture : avant la première action du quart
        r = next(x for x in S["rounds"] if x["q"] == e["q"])
        assert e["t0"] < e["t"] < e["t1"] <= a["t0"] + EPS
        if e["bandeau"]:                                                    # dans la fin du bandeau, sans rien décaler
            assert r["t0"] < e["t0"] and abs(e["t1"] - (r["t_combat"] - V.ESQ_1094["marge_bandeau"])) < 1e-3
        else:
            assert prec[-1]["t1"] <= e["t0"] + EPS and abs((e["t1"] - e["t0"]) - V.ESQ_1094["slot"] * S["echelle"]) < 2e-3
    # au plus UNE par intervalle entre deux actions : le plus important (le 3 points manqué du Q4, 3:40, pas le 3:30)
    assert len({(e["q"], e["avant"]) for e in E}) == len(E)
    assert any(e["q"] == 4 and e["chrono"] == "3:40" for e in E) and not any(e["chrono"] == "3:30" for e in E)
    # jamais après la dernière action d'un quart (le tir manqué de 0:30 au Q4)
    assert not any(e["chrono"] == "0:30" for e in E)
    # les styles : jamais deux fois de suite le même pour le même joueur
    for k in (0, 1):
        st = [e["style"] for e in E if e["victime"] == k]
        assert all(a_ != b for a_, b in zip(st, st[1:])) and set(st) <= set(V.ESQ_1094["styles"])
    V.garde_fou([e["etiquette"] for e in E] + [V.ETIQUETTE_ESQUIVE_1094])


def test_paniers_et_chrono_inchanges_par_les_esquives(tmp_path):
    S, S0 = avec_manques(tmp_path), petit(tmp_path)
    A, A0 = S["attaques"], S0["attaques"]
    assert [(a["qui"], a["genre"], a["pts"], a["q"], a["chrono"], a["cumul"]) for a in A] == \
           [(a["qui"], a["genre"], a["pts"], a["q"], a["chrono"], a["cumul"]) for a in A0]   # ordre, vrai chrono, score
    for x, y in zip(A, A[1:]):
        assert x["t"] < y["t"] and x["t1"] <= y["t0"] + EPS
    for e in S["esquives"]:                                                 # jamais une esquive sur une attaque
        assert not any(a["t0"] < e["t1"] - EPS and e["t0"] < a["t1"] - EPS for a in A)
    payees = [e for e in S["esquives"] if not e["bandeau"]]
    # les paniers ne sont jamais écrasés de plus de 12 % ; la vidéo reste dans 30–38 s
    assert S["echelle"] >= max(V.ECHELLE_MIN, V.ESQ_1094["ecrase"] * S0["echelle"]) - 1e-3
    assert V.DUREE_MIN <= S["duree"] <= V.DUREE_MAX
    assert payees and abs(S["duree"] - S0["duree"] - len(payees) * V.ESQ_1094["slot"] * S["echelle"]) < 0.02 or S["echelle"] != S0["echelle"]
    # des tirs manqués qui ne donnent aucune esquive (après la dernière action de chaque quart) : montage identique à 1093
    m = T84.match()
    a_, b_ = V.choix_defaut(m)
    P = V.reduire_espn(T84.resume_espn())
    att0 = V.attaques(V.evenements(P), a_, b_, "N")
    S1 = V.scenario(m, a_, b_, json.loads(json.dumps(att0)), [None, None], V.couleurs_duel(m), {}, rates=[{"q": 4, "reste": 1.0, "qui": 0, "valeur": 3}])
    S2 = V.scenario(m, a_, b_, json.loads(json.dumps(att0)), [None, None], V.couleurs_duel(m), {})
    assert S1["esquives"] == [] and S1["duree"] == S2["duree"]
    assert [(a["t0"], a["t"], a["t1"]) for a in S1["attaques"]] == [(a["t0"], a["t"], a["t1"]) for a in S2["attaques"]]


def test_rythme_serre_pas_d_esquive_payante(monkeypatch):
    # le match dense mis au plancher de l'échelle (plancher relevé à 0,6 pour l'essai) : des tirs manqués entre deux
    # paniers ne donnent AUCUNE esquive payante, et le montage ne bouge pas
    monkeypatch.setattr(V, "ECHELLE_MIN", 0.6)
    D0 = T86.dense()
    assert D0["echelle"] == V.ECHELLE_MIN
    att = D0["attaques"]
    rates = []
    for x, y in zip(att, att[1:]):
        if x["q"] == y["q"] and x["reste"] - y["reste"] > 2:
            rates.append({"q": x["q"], "reste": (x["reste"] + y["reste"]) / 2, "qui": x["qui"], "valeur": 2})
    m = T84.match(pts_don=sum(a["pts"] for a in att if a["qui"] == 1), pts_ball=sum(a["pts"] for a in att if a["qui"] == 0))
    a_, b_ = V.choix_defaut(m)
    evs = [{"q": q, "reste": V.secondes(c), "pid": p, "genre": g, "pts": T86.PTS[g]} for q, c, p, g in T86.DENSE]
    att2 = V.attaques(evs, a_, b_, "N")
    D = V.scenario(m, a_, b_, att2, [24.5, 31.5], V.couleurs_duel(m), {}, rates=rates)
    assert rates and not [e for e in D["esquives"] if not e["bandeau"]]
    assert [(a["t0"], a["t"], a["t1"]) for a in D["attaques"]] == [(a["t0"], a["t"], a["t1"]) for a in D0["attaques"]]


# ------------------------------------------------------------------ 3. le recul et les chutes : la règle
def prochaine(S, t):
    L = sorted([(a["t"], a["t0"], a["qui"], "a") for a in S["attaques"]] + [(e["t"], e["t0"], e["qui"], "e") for e in S["esquives"]])
    return next((x for x in L if x[0] > t + 1e-6), None)


def verifier_reculs(S):
    att = S["attaques"]
    evs = S["reculs"]
    assert [e["i"] for e in evs] == sorted(e["i"] for e in evs)
    for ev in evs:
        a = att[ev["i"]]
        assert a["pts"] > 0 or a["genre"] == "contre"
        assert ev["qui"] == 1 - a["qui"] and ev["par"] == a["qui"] and ev["t"] == a["t"]
        assert 0 < ev["D"] <= V.RECUL_1094[ev["genre"]] + 1e-9
        assert ev["t"] < ev["t_out"] <= ev["t_sol"] <= ev["t_rel0"] <= ev["t_debout"] < ev["tR0"] < ev["tR1"]
        if ev["genre"] == "super":
            assert ev["type"] == "roulade" and ev["D2"] > 0.5 and ev["t_roule0"] < ev["t_roule1"]   # projeté loin, roulade
        elif ev["type"] in ("sol", "genou"):
            assert ev["genre"] == "dunk" or ev["i"] == V.plus_gros_3_1094(att)
        else:
            assert ev["type"] in ("saut", "pas") and (ev["type"] == "saut") == (ev["D"] >= 0.12)
        nx = prochaine(S, ev["t"])
        if nx is not None:
            # debout avant la prochaine action (attaquant : au début de son geste)
            lim = nx[0] - V.CHUTE_1094["marge"] if nx[2] != ev["qui"] else min(nx[0] - V.CHUTE_1094["marge"], nx[1] + 0.1)
            assert ev["t_debout"] <= lim + 1e-3 or ev["type"] == "roulade" and ev["t_debout"] <= nx[0], (ev, nx)
            if ev["suivi"] is None:
                assert ev["tR1"] <= lim + 1e-3 or ev["type"] in ("sol", "genou", "roulade")
            else:                                                           # l'attaquant comble l'écart avant l'action suivante
                s = ev["suivi"]
                assert s["qui"] == a["qui"] and s["t1"] <= nx[0] and abs(V.offset_recul_1094(ev, s["t1"]) - V.offset_suivi_1094(ev, s["t1"])) < 0.6   # (le reste : la distance de frappe)
        if a.get("gel"):
            assert ev["tR1"] <= a["t1"] - a["gel"] + 1e-3
        # continu : aucun saut de position (échantillons de 2 ms) ; le suivi jamais plus loin que le recul
        x = np.arange(ev["t"] - 0.05, ev["tR1"] + 0.05, 0.002)
        r = np.array([V.offset_recul_1094(ev, v) for v in x])
        s_ = np.array([V.offset_suivi_1094(ev, v) for v in x])
        assert np.abs(np.diff(r)).max() < 0.03 and r[0] == 0 and r[-1] == 0 and (s_ <= r + 1e-9).all()


def test_regle_du_recul_et_des_chutes(tmp_path):
    for S in (avec_manques(tmp_path), petit(tmp_path), T86.dense()):
        verifier_reculs(S)
    S = avec_manques(tmp_path)
    types = {ev["type"] for ev in S["reculs"]}
    assert {"saut", "sol", "roulade"} <= types                              # le petit match a le temps de tomber
    RC = V.RECUL_1094                                                       # proportionnel à la puissance du coup
    assert RC["lf"] < RC["2"] == RC["contre"] < RC["3"] < RC["dunk"] < RC["super"]
    assert max(ev["D"] for ev in S["reculs"] if ev["genre"] == "3") > max(ev["D"] for ev in S["reculs"] if ev["genre"] == "lf")
    # le dense (rythme serré) : une roulade par boule de feu ; une chute « sol » seulement avec 1,3 s devant elle
    Dn = T86.dense()
    assert sum(ev["type"] == "roulade" for ev in Dn["reculs"]) == len(Dn["supers"])
    for ev in Dn["reculs"]:
        nx = prochaine(Dn, ev["t"])
        if ev["type"] == "sol" and nx is not None:
            assert nx[0] - ev["t"] >= V.CHUTE_1094["sol"]


# ------------------------------------------------------------------ 4. la boule de feu : règle, étiquette, son
def test_boule_de_feu_meme_regle_et_etiquette(tmp_path):
    for S in (petit(tmp_path), T86.dense()):
        T93.verifier_instants(S)
        for su in S["supers"]:
            e = next(x for x in S["etiquettes"] if x["i"] == su["i"])
            assert e["sous"] == "BOULE DE FEU !" and e["gros"] == f"+{S['attaques'][su['i']]['pts']}"
    assert V.ETIQUETTE_SUPER_1093 == "BOULE DE FEU !" and V.SUPER_1093["serie"] == 8
    assert petit(tmp_path)["textes"]["super_tir"] == "BOULE DE FEU"
    V.garde_fou(["+2 · BOULE DE FEU !", "PASSE DE FEU !"])


def test_son_de_la_boule_de_feu(tmp_path, monkeypatch):
    S = petit(tmp_path)
    su = S["supers"][0]
    n = int((S["duree"] + 1) * SR)
    avec = V.effets_son(S, n, SR)
    monkeypatch.setattr(V, "sons_feu_1094", lambda *a, **k: None)
    seul = avec - V.effets_son(S, n, SR)
    monkeypatch.undo()
    assert V.composantes_tonales_1093(seul) == []                           # aucune note aiguë
    ti = su["t0"] + V.FEU_1094["embrase"] * (su["t_charge"] - su["t0"])
    # le feu qui gronde (bruit grave) monte ; les crépitements après l'embrasement ; l'explosion sub-grave au contact
    assert rms_db(seul, su["t_charge"] - 0.3, su["t_charge"], lo=150, hi=1000) > rms_db(seul, su["t0"], ti - 0.08, lo=150, hi=1000) + 10
    assert rms_db(seul, ti + 0.2, su["t_lacher"], lo=2500) > rms_db(seul, su["t0"], ti - 0.08, lo=2500) + 10
    assert rms_db(seul, su["t"], su["t"] + 0.15, hi=120) > rms_db(seul, su["t"] - 0.25, su["t"] - 0.05, hi=120) + 3
    # le crépitement qui s'éteint (1,6 s)
    assert rms_db(seul, su["t"] + 0.3, su["t"] + 0.6, lo=2500) > rms_db(seul, su["t"] + 1.4, su["t"] + 1.7, lo=2500) + 4
    c = V._f_crepitement_1094(V._rng_coup(1, 1), SR, 1.0)
    assert V.composantes_tonales_1093(colle(np.zeros(4800), c, np.zeros(4800))) == []


def test_esquives_et_chutes_dans_la_bande_son(tmp_path, monkeypatch):
    S = avec_manques(tmp_path)
    n = int((S["duree"] + 1) * SR)
    avec = V.effets_son(S, n, SR)
    monkeypatch.setattr(V, "sons_esquives_1094", lambda *a, **k: None)
    seul = avec - V.effets_son(S, n, SR)
    monkeypatch.undo()
    for e in S["esquives"]:                                                 # le souffle du coup qui passe, aucun choc grave
        assert rms_db(seul, e["t"] - 0.15, e["t"] + 0.05, lo=500) > rms_db(seul, e["t0"] - 0.4, e["t0"] - 0.2, lo=500) + 20
        assert rms_db(seul, e["t"] - 0.05, e["t"] + 0.1, hi=150) < rms_db(seul, e["t"] - 0.05, e["t"] + 0.1, lo=500) - 6
    assert V.composantes_tonales_1093(seul) == []
    monkeypatch.setattr(V, "sons_chutes_1094", lambda *a, **k: None)
    chutes = avec - V.effets_son(S, n, SR)
    for ev in S["reculs"]:
        if ev["type"] == "sol":                                             # le corps qui frappe le parquet
            assert rms_db(chutes, ev["t_sol"], ev["t_sol"] + 0.15, hi=200) > rms_db(chutes, ev["t_sol"] - 0.25, ev["t_sol"] - 0.05, hi=200) + 10


def test_garde_fou_oeuvres_et_code():
    for mot in ("hadoken", "shoryuken", "yoga fire", "big bang attack", "katon", "fire fist", "kamehameha", "kame hame"):
        assert mot in V.INTERDITS_OEUVRES
        with pytest.raises(V.ErreurDuel):
            V.garde_fou([f"+2 · {mot.upper()} !"])
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    src = src[:src.index("INTERDITS_OEUVRES = (")] + src[src.index("class ErreurDuel"):]
    for code in (T89.SCENEGL, src, open(os.path.join(R, "basket", "video_duel_court.py"), encoding="utf-8").read()):
        low = V.sans_accents(code)
        for mot in V.INTERDITS_OEUVRES:
            assert mot not in low, mot
    gl = T89.CODEGL
    bloc = gl[gl.index("const SUPER_G = {"):gl.index("camera3 = cameraSuperG;")]
    sans_comm = re.sub(r"(?<!:)//[^\n]*", "", bloc)
    for interdit in ("#FFD700", "gold", "#00BFFF", "#87CEFA", "#E0FFFF"):   # ni aura dorée, ni rayon bleu-blanc
        assert interdit.lower() not in sans_comm.lower(), interdit
    assert "1094" in T89.SCENEGL and "uBrule" in T89.SCENEGL and "function reculDuelG(" in T89.CODEGL
    assert not re.search(r"\d\s*%", re.sub(r"<!--.*?-->", "", T89.SCENEGL, flags=re.S))             # aucun %
    for code in (T89.SCENE2D, T89.SCENE3D):                                 # 2D et 3D canvas : inchangées
        assert "1094" not in code


# ------------------------------------------------------------------ 3 bis et 4 bis. dans node : la scène gl
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, o = {pret: DUEL_G.pret, err: null, ev: [], esq: [], sup: [], pas: null};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  const posesT = T => posesDeG(T, {T, hud: T, ral: false, u: 0})(T);
  const marge = b => MARGES_G[O.noms[b]] === undefined ? 0.05 : MARGES_G[O.noms[b]];
  try {
    // le recul de la scène = celui de la règle (basket/video_duel.offset_recul_1094, valeurs fournies)
    o.ecartRegle = Math.max(0, ...S.__controle.map(c => Math.abs(reculMG(c.k, c.x) - c.r)));
    for (const ev of S.reculs) {
      const k = ev.qui, r = {i: ev.i, type: ev.type, saut: 0, bas: 9, piedsAir: 9};
      if (ev.type === 'sol' || ev.type === 'roulade' || ev.type === 'genou') {
        let prev = null;
        for (let T = ev.t; T < ev.t_debout + 0.05; T += 1 / 240) {
          const j = posesT(T)[k], pts = j.F.X.map((x, b) => monde(j, b));
          if (prev) pts.forEach((p, b) => { if (b) r.saut = Math.max(r.saut, lenG(sbG(p, prev[b]))); });
          prev = pts;
          pts.forEach((p, b) => { if (b) r.bas = Math.min(r.bas, p[1] - marge(b)); });
        }
        const js = posesT((ev.t_sol + (ev.t_roule0 || ev.t_rel0)) / 2)[k];
        r.auSol = monde(js, O.k.pelvis)[1];
      }
      if (ev.type === 'saut') {                                       // le petit saut : les deux pieds décollent
        // 1095 : le hit-stop fige les poses 2 ou 3 images sur le contact puis rattrape le temps (hitStopG) — on prend
        // l'instant de la vidéo dont le temps des poses est le milieu du saut (adaptation justifiée)
        let T = (ev.t + ev.t_out) / 2; const y = T; while (typeof hitStopG === 'function' && hitStopG(T) < y - 1e-9 && T < y + 0.5) T += 1 / 2400;
        const j = posesT(T)[k];
        r.piedsAir = Math.min(monde(j, O.k.ball_l)[1], monde(j, O.k.ball_r)[1]);
      }
      const nx = [...S.attaques.map(a => a.t), ...(S.esquives || []).map(e => e.t)].filter(t => t > ev.t + 1e-6).sort((a, b) => a - b)[0];
      if (nx !== undefined) {
        const j = posesT(nx - 0.12)[k];
        r.debout = monde(j, O.k.Head)[1] - monde(j, O.k.pelvis)[1];
        const Jc = posesT(nx);
        r.ecart = Math.abs(monde(Jc[0], O.k.pelvis)[0] - monde(Jc[1], O.k.pelvis)[0]);
      }
      o.ev.push(r);
    }
    // les pas : un pied posé ne bouge jamais (sa place au sol : recul − avance locale), jamais les deux en l'air
    let glisse = 0, deuxEnLair = false, pasVus = 0;
    for (const k of [0, 1]) for (const sg of segmentsG(k)) {
      let prev = null;
      for (let T = sg[0]; T < sg[1]; T += 1 / 240) {
        const pp = piedsPasG(k, T);
        if (!pp) { prev = null; continue; }
        if (pp.l[1] > 1e-6 && pp.r[1] > 1e-6) deuxEnLair = true;
        // 1096 (20/12/2026, Lucas : « prendre leurs distances ») — adaptation justifiée : les pas sont simulés AU SOL (monde,
        // 2D : le jeu neutre, le tournoiement, la dérive de la chorégraphie) ; la place d'un pied posé est mesurée au sol
        // (corpsSolG + la place du pied dans le repère du joueur), et non plus en « recul − avance » (1D)
        const sol = s => { if (typeof corpsSolG !== 'function') return [reculMG(k, T) - pp[s][0], 0];
          const B = corpsSolG(k, T), q = pp[s], a = q[3] || 0, n = s === 'l' ? [0.12, 0] : [-0.12, 0], c = Math.cos(a), sn = Math.sin(a);
          const lx = q[2] + c * n[0] + sn * n[1], lz = q[0] - sn * n[0] + c * n[1], C = Math.cos(B.psi), Sn = Math.sin(B.psi);
          return [B.X + C * lx + Sn * lz, B.Z - Sn * lx + C * lz]; };
        const place = {l: sol('l'), r: sol('r')};
        if (prev && libreSolG(k, T) && libreSolG(k, T - 1 / 240)) for (const s of ['l', 'r']) {
          if (pp[s][1] < 1e-6 && prev.lev[s] < 1e-6) glisse = Math.max(glisse, Math.hypot(place[s][0] - prev.place[s][0], place[s][1] - prev.place[s][1]));
          else pasVus++;
        }
        prev = {place, lev: {l: pp.l[1], r: pp.r[1]}};
      }
    }
    o.pas = {glisse, deuxEnLair, pasVus};
    // les esquives : le coup passe là où était la tête, elle n'y est plus
    S.esquives.forEach((e, j) => {
      const J = posesT(e.t), p = planEsqG(j), d = e.victime;
      const ctx = Object.assign(ctxDeG(e.t, {T: e.t, hud: e.t, ral: false}), {sansEsquive: true});
      const sans = poseJoueurDuelG(d, e.t, ctx, posesA3De(e.t, {T: e.t, hud: e.t})(e.t), -1, [null, null]);
      const tete = monde(J[d], O.k.Head), tete0 = monde(sans, O.k.Head), eff = monde(J[e.qui], O.k[p.eff]);
      let dessin = true;
      try { for (const x of [e.t0 + 0.05, e.t, e.t + 0.1]) { const Q = J.map(pointsG); etiquetteEsquiveG(x, camera3(x, tempsScene(x)), Q); fantomesEsquiveG(x); } } catch (z) { dessin = String(z); }
      o.esq.push({style: e.style, depl: lenG(sbG(tete, tete0)), manque: lenG(sbG(eff, tete)), w: poidsEsquiveG(e, e.t), dessin, nom: p.nom});
    });
    // la boule de feu
    for (const su of S.supers) {
      const k = su.qui, dir = k === 0 ? 1 : -1, r = {i: su.i};
      const loc = (j, n) => versJoueurG(k, Object.assign({}, j.F2, {x: j.F2.x + (j.dx || 0)}), versMondeG(j.place, j.F.X[O.k[n]]));
      const Jc = posesT(su.t0 + 0.6 * (su.t_charge - su.t0))[k];
      r.charge = {mains: ['hand_l', 'hand_r'].map(n => monde(Jc, O.k[n])[1]), tete: monde(Jc, O.k.Head)[1], bassin: monde(Jc, O.k.pelvis)[1],
                  avant: Math.min(...['hand_l', 'hand_r'].map(n => loc(Jc, n)[2]))};
      const Jp = posesT(su.t_lacher)[k];
      r.passe = Math.min(...['hand_l', 'hand_r'].map(n => loc(Jp, n)[2]));
      const Q = T => { const J = posesT(T); return [pointsG(J[0]), pointsG(J[1])]; };
      r.rayons = [su.t0 + 0.1, su.t_charge, su.t - 0.01].map(T => balleSuperG(su, T, Q(T)).r / KG);
      r.feuAvant = balleSuperG(su, su.t0 + 0.1, Q(su.t0 + 0.1)).feu; r.feuApres = balleSuperG(su, su.t_charge, Q(su.t_charge)).feu;
      let n = 0, nf = 0, ne = 0;
      const te = [hexG(S.couleurs[k].neon), hexG(S.couleurs[k].accent || S.couleurs[k].neon)], meme = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 1e-6);
      spritesSuperG(su.t_charge - 0.1, Q(su.t_charge - 0.1), (p, s, c) => { n++; if (Object.values(FEU_RGB_G).some(f => meme(f, c))) nf++; if (te.some(t => meme(t, c))) ne++; });
      r.flammes = [n, nf, ne];
      const az = T => { const C = camera3(T, tempsScene(T)), h = Q(T)[k].hanche; return Math.atan2(C.p[2] - h[2], (C.p[0] - h[0]) * dir) / Math.PI * 180; };
      r.tour = Math.abs(az(su.t0 + 0.05) - az(su.t_charge - 0.05));
      r.elan = [rElanG(su, su.t_charge), rElanG(su, su.t + 0.5)];
      const b1 = brulesG(su.t + 0.5), b2 = brulesG(su.t + V_BRULE + 0.3);
      r.brules = [b1[3], b1[7], b2[3] + b2[7]];
      r.dessin = true;
      for (const x of [su.t0 + 0.1, su.t0 + 0.5, su.t_charge, su.t_lacher + 0.1, su.t - 0.01, su.t + 0.02, su.t + 0.4, su.t + 1.2]) {
        try { const C = camera3(x, tempsScene(x)); dessineSuperG(x, x, C, Q(x)); poussiereChutesG(x, C, Q(x)); flashBarreG(x, x); } catch (z) { r.dessin = String(z); }
      }
      o.sup.push(r);
    }
  } catch (x) { o.err = String(x.stack || x); }
  return o; })()`);
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("gl1094")
    S = dict(avec_manques(d), format="vertical", taille=[1080, 1920])
    ctrl = []
    for ev in S["reculs"]:
        for x in np.linspace(ev["t"], ev["tR1"], 9):
            k = ev["qui"]
            r = sum(V.offset_recul_1094(e, x) for e in S["reculs"] if e["qui"] == k) \
                - sum(V.offset_suivi_1094(e, x) for e in S["reculs"] if e.get("suivi") and e["suivi"]["qui"] == k)
            if not any(e["t0"] < x < e["t1"] and e["victime"] == k and e["style"] == "recul" for e in S["esquives"]) \
                    and not any(su["t0"] < x < su["t"] + 0.5 and su["qui"] == k for su in S["supers"]):   # (l'élan : à part)
                ctrl.append({"k": k, "x": float(x), "r": float(r)})
    S["__controle"] = ctrl
    (d / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (d / "c2d.js").write_text(T89.CODE2D, encoding="utf-8")
    (d / "c3d.js").write_text(T89.CODE3D, encoding="utf-8")
    (d / "cgl.js").write_text(T89.CODEGL, encoding="utf-8")
    h = T90.harnais()
    assert "FIXE" in h and "static now() { return FIXE; }" in h            # l'horloge est fixée
    sortie = SORTIE.replace("V_BRULE", "FEU_G.brule")
    (d / "h.mjs").write_text(h[:h.index("const out = R(")] + sortie, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "c2d.js"), str(d / "c3d.js"), str(d / "cgl.js"), str(d / "S.json"), T90.BIN3D, T90.BIN],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return S, json.loads(r.stdout.strip().splitlines()[-1])


def test_scene_gl_recul_et_chutes(scene):
    S, o = scene
    assert o["pret"] and o["err"] is None, o["err"]
    assert o["ecartRegle"] < 1e-6                                           # le recul de la scène est celui de la règle
    for r in o["ev"]:
        if r["type"] in ("sol", "roulade", "genou"):
            assert r["saut"] < 0.12, r                                      # pas de saut de pose (< 29 m/s sur 1/240 s)
            assert r["bas"] > -0.03, r                                      # jamais sous le parquet (chair comprise)
            if r["type"] != "genou":
                assert r["auSol"] < 0.3, r                                  # au sol : le bassin à moins de 30 cm
        if r["type"] == "saut":
            assert r["piedsAir"] > 0.02, r                                  # les deux pieds décollent : rien ne glisse
        if r.get("debout") is not None:
            assert r["debout"] > 0.45, r                                    # debout avant la prochaine action
            # 1096 (20/12/2026, Lucas : « prendre leurs distances ») — adaptation justifiée : avant un 3 points, le tireur
            # recule en dribblant pour prendre la distance de tir (video_duel.neutre_1096) : au contact de SON projectile,
            # l'écart compte ce recul (le touché, lui, est à sa place : la règle de 1096 le vérifie)
            ev = next(e for e in S["reculs"] if e["i"] == r["i"])
            nx = min([a["t"] for a in S["attaques"] if a["t"] > ev["t"] + 1e-6] + [e["t"] for e in S["esquives"] if e["t"] > ev["t"] + 1e-6])
            tir = next((a for a in S["attaques"] if abs(a["t"] - nx) < 1e-9 and a["genre"] == "3"), None)
            plus = V.offset_neutre_1096(S, tir["qui"], nx) if tir and hasattr(V, "offset_neutre_1096") else 0.0
            assert 0.45 < r["ecart"] < 2.4 + plus, (r, plus)                # la distance entre eux reste cohérente
    assert {r["type"] for r in o["ev"]} >= {"sol", "roulade", "saut"}
    p = o["pas"]
    assert p["pasVus"] > 0 and p["glisse"] < 1e-6 and not p["deuxEnLair"], p   # un pied posé ne glisse jamais


def test_scene_gl_esquives(scene):
    S, o = scene
    assert len(o["esq"]) == len(S["esquives"]) > 0
    for e in o["esq"]:
        assert e["dessin"] is True and e["w"] > 0.95 and e["nom"], e
        assert e["depl"] > 0.2, e                                           # la tête n'est plus où le coup arrive
        assert e["manque"] > 0.18, e                                        # le coup passe à côté


def test_scene_gl_boule_de_feu(scene):
    S, o = scene
    assert len(o["sup"]) == len(S["supers"]) > 0
    for r in o["sup"]:
        c = r["charge"]
        assert c["bassin"] < min(c["mains"]) and max(c["mains"]) < c["tete"], r   # le ballon contre la poitrine
        assert c["avant"] > 0.1 and r["passe"] > c["avant"] + 0.2, r        # puis poussé vers l'avant (passe à deux mains)
        assert r["rayons"][0] < r["rayons"][1] < r["rayons"][2] and r["rayons"][2] >= 0.4, r   # la boule grossit
        assert r["feuAvant"] < 0.05 and r["feuApres"] > 0.95, r             # le ballon s'embrase pendant la charge
        n, nf, ne = r["flammes"]
        assert n > 80 and nf > 0.6 * n and ne >= 5, r                       # le feu, avec un liseré de l'équipe
        assert r["tour"] > 60, r                                            # la caméra fait le tour du tireur
        assert r["elan"][0] > 0.45 and r["elan"][1] == 0, r                  # l'élan : deux pas en arrière, revenu après l'impact
        assert r["brules"][0] > 0.5 and r["brules"][1] > 1.0 and r["brules"][2] == 0, r   # brûlé, chaud, puis éteint
        assert r["dessin"] is True, r
