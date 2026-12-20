# -*- coding: utf-8 -*-
"""Paquet 1092 (19/12/2026, Lucas : « Fais tout pour améliorer les choses. ») — la vidéo Duel basket, rendu gl :

1. LE 3 POINTS LISIBLE (basket/video_duel.py : fenetres_tir3_1092, phases_tir3_1092, tir3_1090 ; scène gl :
   phasesTir3G, tir3DuelG) : la fenêtre du 3 points est prise sur le plan précédent, sans jamais bouger l'instant du
   CONTACT d'une attaque ni le chrono affiché ; 0,5 s de dribble + 0,35 s de pivot dès que c'est possible ; sinon
   raccourci (1 rebond, ou le tir directement) ; le son (rebonds, crissement du pivot) aux instants de la scène.
2. LA TRANSITION DU K.O. (poseGagnantG) : coup, pose tenue, redressement, regard vers l'adversaire qui tombe, bras
   levés, cri — aucun saut de pose (écart de rotation d'os entre images consécutives borné).
3. L'ÉCRAN GÉANT ET LES ÉTIQUETTES (opaciteEcranG) : aucune étiquette visible sur l'écran géant à plus de 30 %
   d'opacité, dans les deux formats.
4. LA MINIATURE (couvertureG) : le panier décisif, titre « NOM VS NOM », score du duel, accroche, dans la bande 16:9
   centrale et le carré central, lisible à 320 px.
5. LES ARÈNES (S.arene, themeG) : trois thèmes selon la compétition, variation déterministe par match.
6. LES VISAGES : secousse de la tête au coup reçu, tête basse sous une série, bouche ouverte au cri (pas d'os de
   mâchoire ni d'expressions dans le modèle : vérifié).
La 2D et la 3D canvas ne sont pas modifiées. Dans node : HORLOGE FIXÉE (harnais du test 1090). Fichiers dans tmp_path,
aucun fichier du dépôt écrit, pas de réseau, pas de yaml/PIL/sklearn/scipy."""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import urllib.request

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.join(R, "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué)
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes)
import test_mouvements_duel_1090 as T90  # noqa: E402  (harnais node à horloge fixée, mouvements du duel branchés)

NODE = shutil.which("node")
EPS = 1e-6


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def scenarios(tmp):
    """(nom, S avec 1092, S sans la fenêtre 1092) pour le petit match, le match dense et un match très clairsemé."""
    out = []
    mp = pytest.MonkeyPatch()
    try:
        # 1093 (19/12/2026) : chaque match avec ses super tirs, et sans (le montage de 1092 : les fenêtres du 3 points)
        for nom, fab, sup in (("petit", lambda: T84.preparer(tmp)[1], True), ("dense", T86.dense, True),
                              ("petit sans super tir", lambda: T84.preparer(tmp)[1], False), ("dense sans super tir", T86.dense, False)):
            mp.setattr(V, "SUPER_TIR_1093", sup)
            S = fab()
            mp.setattr(V, "fenetres_tir3_1092", lambda att, rounds, ral: att)
            S0 = fab()
            mp.undo()
            out.append((nom, S, S0))
    finally:
        mp.undo()
    return out


# ------------------------------------------------------------------ 1. le 3 points lisible
def test_fenetre_du_3_points_et_contacts_inchanges(tmp_path):
    complets = 0
    for nom, S, S0 in scenarios(tmp_path):
        A, A0 = S["attaques"], S0["attaques"]
        assert len(A) == len(A0)
        # jamais l'instant du CONTACT, ni le chrono affiché, ni le reste du montage
        assert [a["t"] for a in A] == [a["t"] for a in A0], nom
        assert [a["chrono"] for a in A] == [a["chrono"] for a in A0]
        for k in ("rounds", "ralenti", "gel", "ko", "carte", "fin", "duree", "echelle"):
            assert S[k] == S0[k], (nom, k)
        assert [(e["t0"], e["gros"], e["sous"]) for e in S["etiquettes"]] == [(e["t0"], e["gros"], e["sous"]) for e in S0["etiquettes"]]
        for i, (a, a0) in enumerate(zip(A, A0)):
            assert a["t0"] <= a0["t0"] + EPS and a["t1"] <= a0["t1"] + EPS, (nom, i)
            if a["genre"] != "3":
                assert a["t0"] == a0["t0"], (nom, i)                        # seul un 3 points commence plus tôt
            if a["t1"] != a0["t1"]:                                         # le plan précédent raccourcit sa fin
                b = A[i + 1]
                assert b["genre"] == "3" and abs(b["t0"] - a["t1"]) < EPS, (nom, i)
                gel = a.get("gel") or 0.0
                assert a["t1"] - a["t"] - gel >= min(V.POST_MIN_1092, a0["t1"] - a0["t"] - gel) - EPS, (nom, i)
            if a["genre"] != "3":
                continue
            # la place disponible avant le 1092, et ce qu'on en fait
            j = i - 1
            # 1093 : rien n'est pris sur un super tir qui précède (l'adversaire projeté) : la place est celle d'avant
            if (j >= 0 and A0[j]["q"] == a["q"] and abs(A0[j]["t1"] - a0["t0"]) < EPS and not (S["ralenti"] and S["ralenti"]["i"] == j)
                    and not A0[j].get("super")):
                p0 = A0[j]
                gel = p0.get("gel") or 0.0
                dispo = a["t"] - (p0["t"] + gel + min(p0["t1"] - p0["t"] - gel, V.POST_MIN_1092))
            else:
                r = next(x for x in S["rounds"] if x["q"] == a["q"])
                dispo = a["t"] - (r["t0"] + V.BANDEAU_LIBRE_1092) if abs(a0["t0"] - r["t_combat"]) < EPS else a0["t"] - a0["t0"]
            assert abs((a["t"] - a["t0"]) - max(a0["t"] - a0["t0"], min(V.PRE_TIR3_1092, dispo))) < 2e-3, (nom, i)
            Ad, B, Cp, rel, deux = V.phases_tir3_1092(a)
            assert Ad <= B <= Cp <= rel < a["t"]
            if a["t"] - a["t0"] >= V.PRE_TIR3_1092 - 2e-3:                  # c'est possible : c'est garanti
                assert B - Ad >= 0.5 - 1e-3 and Cp - B >= 0.35 - 1e-3, (nom, i)
                complets += 1
            else:                                                           # raccourci proprement
                assert B - Ad == 0.0 or B - Ad >= V.TIR3_1092["min"] - EPS, (nom, i)
                assert (B - Ad == 0.0) == (Cp - B == 0.0)
                assert not deux
    assert complets >= 2                                                    # le cas « possible » existe dans les essais


def test_phases_raccourcies_et_un_rebond():
    base = {"genre": "3", "t": 10.0}
    vus = []
    for pre in (0.2, 0.3, 0.5, 0.66, 0.9, 1.1, 1.3, 1.6, 2.2):
        a = dict(base, t0=10.0 - pre)
        A, B, Cp, rel, deux = V.phases_tir3_1092(a)
        reb, tp = V.tir3_1090(a)
        d = B - A
        assert abs(rel - (10.0 - V.vol_1090(a))) < EPS and abs(A - a["t0"]) < EPS
        if d == 0:
            assert reb == [] and Cp == B                                    # le tir directement : ni rebond ni pivot
        else:
            assert d >= V.TIR3_1092["min"] - EPS
            assert len(reb) == (2 if d >= V.TIR3_1092["seuil"] else 1)      # 1 rebond quand c'est court
            assert all(A < t < B for t in reb) and abs(tp - B) < EPS
            tr = V.tranche_dribble_1092(d)
            assert (tr[1] - tr[0]) / d <= 2.3                               # jamais plus de 2,3 fois le geste capté
        vus.append(d)
    assert vus == sorted(vus) and vus[0] == 0 and vus[-1] > 0.5             # plus de place, plus de dribble


def test_son_pose_rebonds_et_crissement_aux_instants_de_la_scene(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    S = T84.preparer(tmp_path)[1]
    poses, garde = [], []                                                   # garde : les sons restent vivants (id uniques)
    reb_ids, cri_ids = set(), set()
    o_reb, o_cri, o_poser = V._f_rebond_1090, V._f_crissement, V._Piste.poser

    def reb(*a, **k):
        x = o_reb(*a, **k)
        garde.append(x)
        reb_ids.add(id(x))
        return x

    def cri(*a, **k):
        x = o_cri(*a, **k)
        garde.append(x)
        cri_ids.add(id(x))
        return x

    def poser(self, t, s, gain=1.0, pan=0.0):
        poses.append((round(float(t), 6), "reb" if id(s) in reb_ids else "cri" if id(s) in cri_ids else ""))
        garde.append(s)
        return o_poser(self, t, s, gain, pan)
    monkeypatch.setattr(V, "_f_rebond_1090", reb)
    monkeypatch.setattr(V, "_f_crissement", cri)
    monkeypatch.setattr(V._Piste, "poser", poser)
    V.effets_son(S, int((S["duree"] + 1) * 48000), 48000)
    rebonds = [t for t, q in poses if q == "reb"]
    cris = [t for t, q in poses if q == "cri"]
    n3 = 0
    for a in S["attaques"]:
        if a["genre"] != "3":
            continue
        A, B, Cp, rel, _ = V.phases_tir3_1092(a)
        for t in V.tir3_1090(a)[0]:
            assert any(abs(t - x) < 1e-5 for x in rebonds), t               # chaque rebond du dribble capté
            n3 += 1
        avec = any(abs(B - x) < 1e-5 for x in cris)
        assert avec == (Cp > B), a                                          # le crissement du pivot, seulement s'il y a un pivot
        assert not any(A - 1e-6 < x < rel and all(abs(x - y) > 1e-5 for y in V.tir3_1090(a)[0]) for x in rebonds), a
    assert n3 >= 2
    tous3 = [y for a in S["attaques"] if a["genre"] == "3" for y in V.tir3_1090(a)[0]]
    pris = 0
    for r in S["rounds"]:                                                   # un 3 points qui a pris la fin du bandeau :
        deb = V.debut_combat_1092(S, r)                                     # plus de dribble du bandeau ni de « ballon lâché »
        if deb >= r["t_combat"] - 1e-6:
            continue
        pris += 1
        assert not any(deb - 0.12 <= x < r["t_combat"] + 0.6 and all(abs(x - y) > 1e-5 for y in tous3) for x in rebonds), r
    assert pris >= 1


# ------------------------------------------------------------------ node : la scène gl (horloge fixée)
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, o = {};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  const ang = (A, B) => { let s = 0; for (let i = 0; i < 9; i++) s += A[i] * B[i]; return Math.acos(Math.max(-1, Math.min(1, (s - 1) / 2))); };
  const poses = t => { const ts = tempsScene(t); return posesDeG(t, ts)(ts.T); };
  // 1. les phases du 3 points (scène) ; le ballon du dribble au parquet aux rebonds du son ; le pivot capté
  o.tirs = [];
  S.attaques.forEach((a, i) => {
    if (a.genre !== '3') return;
    const p = planG(i), ph = phasesTir3G(p), mi = (ph.B + ph.Cp) / 2, t3 = tir3DuelG(p, mi);
    o.tirs.push({i, A: ph.A, B: ph.B, Cp: ph.Cp, rel: ph.rel, nul: tir3DuelG(p, ph.A + 0.01) === null, wP: t3 ? t3.wP : 0,
                 ballon: __reb[i] ? __reb[i].map(t => { const J = poses(t)[a.qui], Jav = poses(t - 0.08)[a.qui];
                   return [J.ballon, J.ballonM ? J.ballonM[1] / KG : 9, Jav.ballonM ? Jav.ballonM[1] / KG : 9]; }) : []});
  });
  // 2. la transition du K.O. : écart de rotation d'os entre images consécutives (gagnant et perdant)
  // 1097 : (adaptation) le K.O. de 1092 reste la voie SANS finish (S.finish absent : double K.O., scénarios d'avant) ;
  // il est vérifié ici tel quel, le finish (combo, ralenti, projection) a son propre test (test_video_duel_1097.py)
  const FIN_1097 = S.finish; S.finish = null;
  const gk = S.gagnant, d = 1 - gk;
  let prev = null; o.ko = {max: [0, 0], cle: ['', '']};
  for (let i = -9; i < 108; i++) {
    const J = poses(S.ko + i / 30);
    if (prev) for (const k of [gk, d]) for (let b = 1; b < O.noms.length; b++) {
      const e = ang(prev[k].F.R[b], J[k].F.R[b]), m = k === gk ? 0 : 1;
      if (e > o.ko.max[m]) { o.ko.max[m] = e; o.ko.cle[m] = O.noms[b] + '@' + (i / 30).toFixed(2); } }
    prev = J;
  }
  const regard = u => { const J = poses(S.ko + u)[gk]; return m3vG(J.F.R[O.k.Head], [0, 0, 1])[1]; };
  const etat = u => { const J = poses(S.ko + u); return {mains: Math.max(monde(J[gk], O.k.hand_l)[1], monde(J[gk], O.k.hand_r)[1]), tete: monde(J[gk], O.k.Head)[1],
    bouche: J[gk].bouche || 0, poing: monde(J[gk], O.k[MODG.clips[KO_G.coup].effecteur]), teteP: monde(J[d], O.k.Head), x: J[gk].F2.x + (J[gk].dx || 0)}; };
  o.koEtats = {coup: etat(KO_G.contact), tenu: etat(0.55), neutre: etat(1.1), cri: etat(2.85), u25: etat(2.5)};
  o.regard = {neutre: regard(1.0), chute: regard(1.8)};
  o.koG = KO_G;
  S.finish = FIN_1097;
  // 3. l'écran géant et les étiquettes (chaque image du combat)
  o.ecran = {images: 0, croise: 0, max: 0, attenue: 0, loin: 0, loinMax: 1};
  for (let i = Math.round(S.rounds[0].t0 * 30); i < Math.round(S.ko * 30); i++) {
    const t = i / 30, ts = tempsScene(t); PS3 = posesA3De(t, ts)(ts.T); const C = camera3(t, ts);
    const Re = rectEcranG(C), op = opaciteEcranG(t, C);
    o.ecran.images++; if (op < 0.999) o.ecran.attenue++;
    let vis = false;
    for (const e of S.etiquettes) { if (t < e.t0 - 0.3 || t >= e.t1 + 0.3) continue; vis = true;
      if (t >= e.t0 && t < e.t1 && croiseG(Re, boiteEtiquetteG(e))) { o.ecran.croise++; o.ecran.max = Math.max(o.ecran.max, op); } }
    if (!vis) { o.ecran.loin++; o.ecran.loinMax = Math.min(o.ecran.loinMax, op); }
  }
  // 4. la miniature : la mise en page (le monde WebGL remplacé par un bouchon : node n'a pas de WebGL) ; le contexte 2D
  // bouchon suit ici les transformations (translate, rotate…) pour que les boîtes des textes soient vraies
  (() => { let m = [1, 0, 0, 1, 0, 0], a = 1; const pile = [];
    const mul = (p, q) => [p[0] * q[0] + p[2] * q[1], p[1] * q[0] + p[3] * q[1], p[0] * q[2] + p[2] * q[3], p[1] * q[2] + p[3] * q[3], p[0] * q[4] + p[2] * q[5] + p[4], p[1] * q[4] + p[3] * q[5] + p[5]];
    g.globalAlpha = 1;
    g.save = () => pile.push([m.slice(), g.globalAlpha]); g.restore = () => { const x = pile.pop(); if (x) { m = x[0]; g.globalAlpha = x[1]; } };
    g.translate = (x, y) => { m = mul(m, [1, 0, 0, 1, x, y]); }; g.rotate = r => { const c = Math.cos(r), s = Math.sin(r); m = mul(m, [c, s, -s, c, 0, 0]); };
    g.scale = (x, y) => { m = mul(m, [x, 0, 0, y, 0, 0]); }; g.setTransform = (p, q, r, s, e, f) => { m = [p, q, r, s, e, f]; };
    g.getTransform = () => ({a: m[0], b: m[1], c: m[2], d: m[3], e: m[4], f: m[5]}); })();
  dessineMondeG = (t, ts, C, J) => [pointsG(J[0]), pointsG(J[1])]; cibleG = () => {}; CVG = document.createElement('canvas');
  window.__trace = true; window.__boites = [];
  couvertureG();
  o.couv = {boites: window.__boites.filter(b => b.zone === 'cover'), zones: zonesCouvG(), W, H};
  window.__trace = false;
  // 5. les thèmes
  const ar0 = S.arene;
  o.themes = {};
  for (const [th, gr] of [['nba', 1], ['nba', 2], ['euroleague', 1], ['eurocup', 1]]) { S.arene = {theme: th, graine: gr}; o.themes[th + gr] = themeG(); }
  S.arene = ar0; o.themes.match = themeG(); o.themes.encore = themeG(); delete S.arene; o.themes.sans = themeG(); S.arene = ar0;
  o.lames = Object.fromEntries(Object.entries(THEMES_G).map(([k, v]) => [k, v.lames[0][0] + v.lames[0][1] + v.lames[0][2]]));
  // 6. les visages : la secousse (avec et sans), la tête basse (avec et sans), la bouche au coup reçu
  o.secousses = [];
  S.attaques.forEach((a, i) => {
    if (a.genre !== '2' || o.secousses.length >= 4) return;
    // 1095 : le hit-stop fige les poses sur le contact (2 ou 3 images) : la secousse commence après — on prend l'instant
    // de la vidéo dont le temps des poses est a.t + 0,05 (adaptation justifiée)
    let x = a.t + 0.05; while (typeof hitStopG === 'function' && hitStopG(x) < a.t + 0.05 - 1e-9 && x < a.t + 0.6) x += 1 / 2400;
    const k = 1 - a.qui, J1 = poses(x)[k];
    const sv = SECOUSSE_G['2']; SECOUSSE_G['2'] = 0; DUEL_G.plans = {}; const J0 = poses(x)[k]; SECOUSSE_G['2'] = sv; DUEL_G.plans = {};
    o.secousses.push({ecart: ang(J1.F.R[O.k.Head], J0.F.R[O.k.Head]), bouche: J1.bouche || 0, avant: poses(a.t - 0.02)[k].bouche || 0});
  });
  o.tetes = [];
  for (let i = Math.round(S.rounds[0].t_combat * 30); i < Math.round(S.ko * 30) && o.tetes.length < 3; i += 3) {
    const t = i / 30, ts = tempsScene(t);
    for (const k of [0, 1]) {
      if (actionDe(ts.T) >= 0 || abattuLisseG(k, ts.hud) < 0.3) continue;
      const J1 = poses(t)[k], f = abattuLisseG; abattuLisseG = () => 0; const J0 = poses(t)[k]; abattuLisseG = f;
      o.tetes.push({t, bas: m3vG(J1.F.R[O.k.Head], [0, 0, 1])[1] - m3vG(J0.F.R[O.k.Head], [0, 0, 1])[1]});
    }
  }
  return o; })()`);
console.log(JSON.stringify(out));
"""


def harnais_1092(reb):
    h = T90.harnais()
    h = h[:h.index("const out = R(")]
    h = h.replace("ctx.__S = JSON.parse", "ctx.__reb = " + json.dumps(reb) + ";\nctx.__S = JSON.parse")
    assert "FIXE" in h and "brancherDuelG" in h                            # l'horloge reste fixée, les gestes captés branchés
    return h + SORTIE


def _moteur(tmp, S):
    d = tmp
    reb = {str(i): V.tir3_1090(a)[0] for i, a in enumerate(S["attaques"]) if a["genre"] == "3"}
    (d / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (d / "c2d.js").write_text(T89.CODE2D, encoding="utf-8")
    (d / "c3d.js").write_text(T89.CODE3D, encoding="utf-8")
    (d / "cgl.js").write_text(T89.CODEGL, encoding="utf-8")
    (d / "h.mjs").write_text(harnais_1092(reb), encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "c2d.js"), str(d / "c3d.js"), str(d / "cgl.js"), str(d / "S.json"), T90.BIN3D, T90.BIN],
                       capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def moteur(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    S = dict(T86.dense(), format="vertical", taille=[1080, 1920])
    return S, _moteur(tmp_path_factory.mktemp("gl1092"), S)


@pytest.fixture(scope="module")
def moteur_x(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    S = dict(T84.preparer(tmp_path_factory.mktemp("p1092"))[1], format="x", taille=[1080, 1350])
    return S, _moteur(tmp_path_factory.mktemp("gl1092x"), S)


def test_scene_et_son_memes_instants_du_3_points(moteur, moteur_x):
    for S, o in (moteur, moteur_x):
        assert o["tirs"]
        for t in o["tirs"]:
            a = S["attaques"][t["i"]]
            A, B, Cp, rel, _ = V.phases_tir3_1092(a)
            assert max(abs(A - t["A"]), abs(B - t["B"]), abs(Cp - t["Cp"]), abs(rel - t["rel"])) < 1e-9, t   # mêmes phases
            if B - A < 1e-9:
                assert t["nul"]                                             # le tir directement
                continue
            assert t["wP"] > 0.5, t                                         # au milieu du pivot : le pivot capté
            assert t["ballon"], t
            for quoi, yb, yav in t["ballon"]:
                assert quoi == "local" and yb < 0.2 and yav > yb + 0.1, t   # le ballon touche le parquet au rebond du son


def test_transition_ko_sans_saut_de_pose(moteur):
    _, o = moteur
    K = o["koG"]
    # des fondus d'au moins 0,3 s entre chaque phase
    assert K["neutre"][1] - K["neutre"][0] >= 0.3 and K["regard"][1] - K["regard"][0] >= 0.3 and K["regard"][3] - K["regard"][2] >= 0.3
    assert K["poing"][1] - K["poing"][0] >= 0.3 and K["bras"][1] - K["bras"][0] >= 0.3 and K["cri"][1] - K["cri"][0] >= 0.3
    assert K["contact"] == 0.35 and K["garde"][1] - K["garde"][0] >= 0.25                   # la pose de frappe tenue
    # aucun saut : l'écart de rotation d'un os entre deux images (1/30 s) reste borné (23° au plus)
    assert o["ko"]["max"][0] < 0.5, o["ko"]                                  # (le coup du K.O. lui-même : 26° par image au plus)
    assert o["ko"]["max"][1] < 1.0, o["ko"]                                  # le perdant : la chute captée (Sweep_Fall), les mains battent vite
    E = o["koEtats"]
    import math
    assert math.dist(E["coup"]["poing"], E["coup"]["teteP"]) < 0.45, E["coup"]   # le coup arrive sur l'adversaire
    assert math.dist(E["coup"]["poing"], E["tenu"]["poing"]) < 0.15          # puis la pose est tenue
    assert E["neutre"]["mains"] < E["neutre"]["tete"] - 0.3                  # redressé, bras le long du corps
    assert E["u25"]["mains"] > E["u25"]["tete"] and E["cri"]["bouche"] > 0.6  # les bras levés, le cri
    assert o["regard"]["chute"] < o["regard"]["neutre"] - 0.05               # il regarde l'adversaire tomber (vers le bas)


def test_ecran_geant_jamais_sous_une_etiquette(moteur, moteur_x):
    for S, o in (moteur, moteur_x):
        e = o["ecran"]
        assert e["images"] > 300
        assert e["max"] <= 0.30, e                                           # jamais visible à plus de 30 % sous une étiquette
        assert e["loinMax"] == 1                                             # loin des étiquettes : l'écran normal
        assert e["attenue"] < e["images"]
    assert moteur[1]["ecran"]["croise"] + moteur_x[1]["ecran"]["croise"] > 0     # le cas se présente bien dans les essais
    code = T89.CODEGL
    assert "opaciteEcranG(t, C)" in code and "{fantomes: fant, opaEcran}" in code
    assert "gl.uniform1f(ps.U.uOpa, opE); dessin(GEOG.ecran, 1);" in code and "* uOpa, 1.0)" in code
    assert "ECRAN_G = {opa: 0.22" in code


def test_miniature_mise_en_page_sure_et_lisible(moteur, tmp_path):
    S, o = moteur
    c = o["couv"]
    Z, W, H = c["zones"], c["W"], c["H"]
    lo, hi = Z["bande"]
    assert abs((hi - lo) - W * 9 / 16) < 1 and abs((lo + hi) / 2 - H / 2) < 1   # la bande 16:9 centrale
    g = S["gagnant"]
    noms = [S["noms"][g].upper(), S["noms"][1 - g].upper()]
    pts = [str(S["stats"][g]["pts"]), str(S["stats"][1 - g]["pts"])]
    B = {b["texte"].strip(): b for b in c["boites"]}
    for t in noms + pts + ["VS"]:
        b = B[t]
        assert lo <= b["y0"] and b["y1"] <= hi, (t, b)                       # titre et score : dans la bande 16:9
        assert 0 <= b["x0"] and b["x1"] <= W
    acc = B["QUI A GAGNÉ LE DUEL ?"]
    carre = (H / 2 - W / 2, H / 2 + W / 2)
    assert carre[0] <= acc["y0"] and acc["y1"] <= carre[1]                   # l'accroche : dans le carré central (Reels)
    # lisible à 320 px : hauteur des lettres une fois réduite
    k = 320 / W
    assert min(B[t]["y1"] - B[t]["y0"] for t in noms) * k >= 28
    assert min(B[t]["y1"] - B[t]["y0"] for t in pts) * k >= 45
    assert (acc["y1"] - acc["y0"]) * k >= 18
    # rien d'essentiel dans le quart du bas (boutons des Reels)
    assert all(b["y1"] < H * 0.75 for t, b in B.items() if t in noms + pts + ["QUI A GAGNÉ LE DUEL ?"])
    # le script : le panier décisif, le score dans l'ordre du titre, l'accroche
    assert S["couverture"]["i"] == V.coup_decisif(S["attaques"], g) and S["couverture"].get("decisif")
    assert S["textes"]["cover_score"] == f"{S['points'][g]} – {S['points'][1 - g]}"
    assert S["textes"]["accroche_1"] == f"{noms[0]} VS {noms[1]}"
    assert S["textes"]["cover_accroche"] == "QUI A GAGNÉ LE DUEL ?"
    code = T89.CODEGL
    assert "COUV_G = {k: 1.5}" in code and "cibleG(COUV_G.k)" in code and "cibleG(kRes)" in code   # haute qualité, puis rétabli


def test_themes_d_arene_deterministes(moteur):
    _, o = moteur
    T = o["themes"]
    assert T["nba1"]["nom"] == "nba" and T["euroleague1"]["nom"] == "euroleague" and T["eurocup1"]["nom"] == "eurocup"
    assert T["nba1"]["accents"] != T["euroleague1"]["accents"] != T["eurocup1"]["accents"]
    assert T["nba1"]["brume"] != T["euroleague1"]["brume"] and T["nba1"]["fond"] != T["euroleague1"]["fond"]
    assert T["nba1"]["phase"] != T["nba2"]["phase"] or T["nba1"]["accents"] != T["nba2"]["accents"]   # variation par match
    assert T["match"] == T["encore"]                                         # déterministe
    assert T["sans"]["nom"] == "nba"                                         # sans S.arene : d'après la durée des quarts (12 min)
    L = o["lames"]
    assert L["nba"] > L["eurocup"] > L["euroleague"]                         # parquet clair (NBA), plus sombre (EuroLeague)
    # le script : la compétition donne le thème, la graine le match
    vus = {}
    for mid, comp, th in (("N2026_401", "N", "nba"), ("E2026_150", "E", "euroleague"), ("U2026_12", "U", "eurocup")):
        a = V.arene_1092({"id": mid, "comp": comp})
        assert a["theme"] == th and a == V.arene_1092({"id": mid, "comp": comp})
        vus[mid] = a["graine"]
    assert len(set(vus.values())) == 3
    code = T89.CODEGL
    # l'arène prend le thème ; les couleurs d'équipe restent sur les joueurs
    assert "THEME_G.accents[(a[0] + b[0]) < 0 ? 0 : 1]" in code and "Th.peinture" in code and "hexG(THEME_G.mur)" in code
    assert "gl.uniform3fv(pp.U.uMaillot, hexG(co.aplat))" in code


def test_visages_secousse_tete_basse_bouche(moteur):
    _, o = moteur
    assert o["secousses"]
    for s in o["secousses"]:
        assert s["ecart"] > 0.04 and s["bouche"] > 0.15 and s["avant"] < 0.01, s   # la tête secouée, la bouche s'ouvre au coup
    assert o["tetes"], "le match dense a une série"
    assert all(t["bas"] < -0.05 for t in o["tetes"]), o["tetes"]              # tête basse sous la série
    # le modèle : 23 os, aucun os de mâchoire, aucune cible de morphose → la bouche par les sommets (vertex shader)
    b = open(T90.BIN3D, "rb").read()
    n = struct.unpack("<I", b[4:8])[0]
    J = json.loads(b[8:8 + n])
    assert len(J["os"]["noms"]) == 23 and not any("jaw" in x.lower() or "mach" in x.lower() for x in J["os"]["noms"])
    assert not re.search(r"morph|target|blend", json.dumps(J["corps"]), re.I)
    code = T89.CODEGL
    assert "uniform float uBouche;" in code and "gl.uniform1f(pp.U.uBouche" in code


def test_scenes_2d_et_3d_canvas_inchangees():
    for code in (T89.SCENE2D, T89.SCENE3D):
        assert "1092" not in code and "arene_1092" not in code and "THEME_G" not in code and "uBouche" not in code
    assert "1092" in T89.SCENEGL and "1092" in open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
