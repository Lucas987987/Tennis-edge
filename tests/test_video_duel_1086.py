# -*- coding: utf-8 -*-
"""Paquet 1086 (19/12/2026, Lucas : « C'est bien, est-ce qu'on peut améliorer encore ? Donne tout ce que tu peux. ») —
la vidéo duel devient une vraie réalisation (caméra, arène vivante, sous-titres, son mixé, miniature), toujours fidèle au
vrai jeu par jeu.

Vérifié ici, sans navigateur ni réseau : les étiquettes (« +2 », « CONTRE ! ») ne se superposent jamais (file d'attente
calculée par le script, puis boîtes réellement dessinées par la scène dans node, avec un faux canevas qui suit les
transformations et une HORLOGE FIXÉE) ; les sous-titres sont tirés du jeu par jeu et passent le garde-fou ; les variantes
des gestes ; le panier décisif (gel) ; les niveaux de la bande-son ; la miniature (PNG) ; les deux formats cadrés (aucun
texte hors de l'image, les athlètes dans le cadre en plan large) ; le workflow envoie la miniature.
Fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
import base64
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import urllib.request
import zlib

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué du test 1084)

NODE = shutil.which("node")
PAGE = os.path.join(R, "basket", "video_duel_scene.html")
SCENE = open(PAGE, encoding="utf-8").read()
CODE = SCENE[SCENE.index("<script>") + len("<script>"):SCENE.rindex("</script>")]
WF = open(os.path.join(R, ".github", "workflows", "basket_duel.yml"), encoding="utf-8").read()
DON, BALL = T84.DON, T84.BALL


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


# ------------------------------------------------------------------ données : le petit match du test 1084, et un match dense
def petit(tmp_path):
    return T84.preparer(tmp_path)[1]


# un match dense fabriqué : lancers francs à la chaîne, contre suivi d'un panier sur le même joueur, séries des deux côtés,
# 3 points, dunks, prolongation (q, chrono, joueur, genre)
DENSE = [(1, "11:40", DON, "2"), (1, "11:20", BALL, "contre"), (1, "11:19", BALL, "2"), (1, "10:50", BALL, "lf"), (1, "10:50", BALL, "lf"),
         (1, "10:50", BALL, "lf"), (1, "9:30", DON, "3"), (1, "9:10", DON, "dunk"), (1, "8:40", DON, "2"), (1, "8:00", DON, "lf"),
         (1, "8:00", DON, "lf"), (1, "7:00", BALL, "3"), (2, "11:00", DON, "contre"), (2, "10:59", DON, "2"), (2, "9:00", BALL, "dunk"),
         (2, "8:30", BALL, "3"), (2, "8:00", BALL, "3"), (2, "7:00", BALL, "2"), (2, "3:00", DON, "3"), (3, "10:00", DON, "2"),
         (3, "9:40", DON, "2"), (3, "9:00", BALL, "lf"), (3, "9:00", BALL, "lf"), (3, "6:00", DON, "dunk"), (3, "2:00", BALL, "3"),
         (4, "11:00", DON, "3"), (4, "9:00", DON, "3"), (4, "8:00", DON, "2"), (4, "7:00", DON, "dunk"), (4, "6:00", DON, "lf"),
         (4, "6:00", DON, "lf"), (4, "2:00", BALL, "2"), (4, "0:40", BALL, "contre"), (4, "0:39", BALL, "3")]
PTS = {"lf": 1, "2": 2, "dunk": 2, "3": 3, "contre": 0}


def dense():
    evs = [{"q": q, "reste": V.secondes(c), "pid": p, "genre": g, "pts": PTS[g]} for q, c, p, g in DENSE]
    pd = sum(PTS[g] for _, _, p, g in DENSE if p == BALL)
    pe = sum(PTS[g] for _, _, p, g in DENSE if p == DON)
    m = T84.match(pts_don=pe, pts_ball=pd)
    a, b = V.choix_defaut(m)
    att = V.attaques(evs, a, b, "N")
    V.verifier_points(att, a, b)
    return V.scenario(m, a, b, att, [24.5, 31.5], V.couleurs_duel(m), {BALL: "1", DON: "77"})


# ------------------------------------------------------------------ 1. étiquettes : file d'attente, jamais superposées
def verifier_etiquettes(S):
    E = S["etiquettes"]
    assert E
    for cote in (0, 1):
        L = sorted((e for e in E if e["cote"] == cote), key=lambda e: e["t0"])
        for x, y in zip(L, L[1:]):
            assert x["t1"] <= y["t0"] + 1e-9, (x, y)                          # une seule par côté à la fois
    for e in E:
        assert e["t0"] < e["t1"] <= S["ko"] + 1e-9
        assert e["cote"] == 1 - e["qui"]                                      # au-dessus de l'athlète touché
        for r in S["rounds"]:
            assert not (e["t0"] < r["t_fin"] < e["t1"])                        # rien sur le bandeau de fin de round
        if S.get("ralenti") and not e.get("ralenti"):
            assert not (S["ralenti"]["t0"] < e["t1"] - 1e-9 and e["t0"] < S["ralenti"]["t1"])   # rien d'autre au ralenti
        assert not V.mots_refuses(e["gros"] + " " + e["sous"])
    return E


def test_etiquettes_file_d_attente(tmp_path):
    for S in (petit(tmp_path), dense()):
        E = verifier_etiquettes(S)
        # le défaut connu : « CONTRE ! » puis « +2 » sur le même athlète — le contre s'efface quand le +2 arrive
        for i, a in enumerate(S["attaques"][:-1]):
            b = S["attaques"][i + 1]
            if a["genre"] == "contre" and b["pts"] > 0 and b["qui"] == a["qui"]:
                ec = next(e for e in E if e["i"] == i and not e.get("ralenti"))
                eb = next(e for e in E if e["i"] == i + 1 and not e.get("ralenti"))
                assert ec["cote"] == eb["cote"] and ec["t1"] <= eb["t0"] + 1e-9
    # les lancers francs d'affilée du même joueur se cumulent : +1, +2, +3 LANCERS FRANCS
    E = dense()["etiquettes"]
    suites = [e for e in E if e["suite"]]
    assert any(e["gros"] == "+3" and e["sous"] == "LANCERS FRANCS" for e in suites)
    assert all(e["genre"] == "lf" for e in suites)


# ------------------------------------------------------------------ 2. sous-titres tirés du jeu par jeu
def test_sous_titres_du_jeu_par_jeu(tmp_path):
    for S in (petit(tmp_path), dense()):
        ST = S["sous_titres"]
        assert ST
        noms = S["noms"]
        for x, y in zip(ST, ST[1:]):
            assert x["t1"] <= y["t0"] + 1e-9                                    # un seul à la fois
        for s in ST:
            assert not V.mots_refuses(s["texte"]) and len(s["texte"]) <= 40, s
            assert any(n in s["texte"] for n in noms) or s["genre"] == "egalite", s
            assert s["t1"] <= S["ko"] + 1e-9
            for r in S["rounds"]:
                assert not (s["t0"] < r["t_fin"] < s["t1"]) and not (r["t0"] <= s["t0"] < r["t_combat"])
        # chaque série annoncée est une vraie série du jeu par jeu (même joueur, mêmes points, au moment du panier)
        for s in ST:
            m = re.fullmatch(r"(Q\d|PROL\.\d?) · (.+) enchaîne (\d+)-0", s["texte"])
            if not m:
                continue
            k = noms.index(m.group(2))
            assert any(abs(a["t"] - s["t0"]) < 1e-6 and V.serie_en_cours(S["attaques"], i) == (k, int(m.group(3)))
                       for i, a in enumerate(S["attaques"])), s
        # le premier panier, le ralenti, le panier décisif ont le leur
        g = {s["genre"] for s in ST}
        assert "ouverture" in g and ("ralenti" in g) == bool(S["ralenti"]) and ("decisif" in g) == bool(S["gel"])
    textes = [s["texte"] for s in dense()["sous_titres"]]
    assert any(re.search(r"enchaîne \d+-0$", t) for t in textes) and any("répond" in t or "stoppe" in t for t in textes)


# ------------------------------------------------------------------ 3. variantes des gestes, plans, panier décisif
def test_variantes_et_plans():
    S = dense()
    vu = {}
    for a in S["attaques"]:
        assert a["variante"] in V.VARIANTES[a["genre"]]
        assert a["plan"] in ("large", "serre", "gros") and a["manga"] == (a["genre"] in ("3", "dunk"))
        vu.setdefault((a["qui"], a["genre"]), []).append(a["variante"])
    for (qui, genre), L in vu.items():
        assert all(x != y for x, y in zip(L, L[1:])), (qui, genre, L)        # jamais deux fois de suite la même
        if len(L) >= len(V.VARIANTES[genre]):
            assert set(L) == set(V.VARIANTES[genre]), (genre, L)              # toutes servent
    assert all(len(v) >= 2 for v in V.VARIANTES.values()) and len(V.VARIANTES["2"]) == 3 and len(V.VARIANTES["3"]) == 3
    assert set(V.VARIANTES["2"]) == {"direct", "crochet", "pied"}            # (le test 1085 les attend)


def test_panier_decisif_et_gel(tmp_path):
    def att(*seq):
        cum, out = [0, 0], []
        for qui, pts in seq:
            cum[qui] += pts
            out.append({"qui": qui, "pts": pts, "cumul": list(cum)})
        return out
    # le gagnant (1) est rejoint à 5-5, puis passe devant pour de bon : le panier décisif est celui-là
    A = att((0, 3), (1, 2), (1, 3), (0, 2), (1, 0), (1, 2), (0, 1), (1, 3))
    assert V.coup_decisif(A, 1) == 5 and V.coup_decisif(A, None) is None
    assert V.coup_decisif(att((1, 2), (0, 1)), 1) == 0
    S = petit(tmp_path)
    G = S["gel"]
    a = S["attaques"][G["i"]]
    # 1093 : plus de ralenti quand il y a un super tir ; le gel n'est jamais sur un super tir
    assert G and a["qui"] == S["gagnant"] and G["i"] != (S["ralenti"] or {}).get("i") and a["gel"] == V.GEL
    assert G["i"] not in {x["i"] for x in S["supers"]}
    assert G["t0"] == a["t"] and abs(G["t1"] - G["t0"] - V.GEL) < 1e-6 and a["t1"] >= G["t1"]
    assert V.DUREE_MIN <= S["duree"] <= V.DUREE_MAX and S["textes"]["decisif"] == "PANIER DÉCISIF"
    assert S["textes"]["decisif_2"] == f"Q{a['q']} · {a['chrono']}"
    # après le panier décisif, le gagnant mène jusqu'au bout
    assert all(x["cumul"][S["gagnant"]] > x["cumul"][1 - S["gagnant"]] for x in S["attaques"][G["i"]:])
    # textes de fin, miniature
    assert S["textes"]["question"] == "QUI GAGNE LA REVANCHE ?" and not V.mots_refuses(S["textes"]["question"])
    # 1092 (19/12/2026, Lucas : « Fais tout pour améliorer les choses. ») : la miniature montre le PANIER DÉCISIF (gelé)
    # d'abord (avant : le coup du ralenti)
    assert S["couverture"]["i"] == V.coup_decisif(S["attaques"], S["gagnant"]) == G["i"]


# ------------------------------------------------------------------ 4. la bande-son : niveaux mesurés
def test_niveaux_audio(tmp_path):
    np = pytest.importorskip("numpy")
    sr = 48000
    t = np.arange(sr * 3) / sr
    x = np.stack([np.sin(2 * np.pi * 1000 * t)] * 2, axis=1) * 10 ** (-20 / 20)
    assert abs(V.lufs(x, sr) - (-20.0)) < 0.3                                # référence BS.1770 : 1 kHz stéréo à −20 dBFS
    y = V.limiteur(np.stack([np.r_[np.zeros(1000), np.ones(50) * 1.5, np.zeros(1000)]] * 2, axis=1), 0.5, sr)
    assert np.abs(y).max() <= 0.5 + 1e-9
    S = petit(tmp_path)
    son = V.bande_son(S)
    assert son.shape[1] == 2 and son.shape[0] >= int(S["duree"] * sr)
    assert float(np.abs(son).max()) <= 10 ** (V.CRETE_DB / 20) + 1e-6
    assert -16.0 <= V.lufs(son, sr) <= -14.0
    # la foule suit la salle (la même règle que les images) : au maximum au K.O.
    ex = V.excitation(S, np.array([V.impact_ko_1097(S) + 0.3, S["rounds"][0]["t0"]]))   # 1097 : au coup final du finish
    assert ex[0] == 1.0 and ex[1] < 0.5


# ------------------------------------------------------------------ 5. la miniature, le rendu en parallèle, le workflow
def png(w, h):
    brut = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    def bloc(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(brut)) + bloc(b"IEND", b"")


def test_miniature_png(tmp_path):
    f = str(tmp_path / "duel_cover.png")
    assert V.ecrire_png("data:image/png;base64," + base64.b64encode(png(36, 64)).decode(), f) == (36, 64)
    assert open(f, "rb").read(8) == b"\x89PNG\r\n\x1a\n" and not os.path.exists(f + ".tmp")
    with pytest.raises(V.ErreurDuel):
        V.ecrire_png("data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff").decode(), str(tmp_path / "x.png"))
    assert 1 <= V.ouvriers_defaut() <= 3
    src = open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    assert "_cover.png" in src and "window.couverture()" in src and "asyncio.gather" in src and "'-preset', 'veryfast'" in src
    assert "'-c', 'copy'" in src and "'-c:v', 'copy'" in src and ".tmp.mp4" in src
    # le workflow envoie la miniature sur le Telegram privé, sans rien montrer du joueur dans le journal
    assert "videos/duel_*_cover.png" in WF and "sendDocument" in WF
    for ligne in WF.splitlines():
        mm = re.match(r"\s*(?:-\s+)?name:\s*(.*?)(?:\s+#.*)?$", ligne)
        if mm:
            assert ": " not in mm.group(1), ligne


def test_scene_originale_1086():
    assert "1086" in SCENE and "1086" in open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    low = re.sub(r"(?<!:)//[^\n]*", "", CODE).lower()
    for mot in ("<img", "http://", "https://", "logo", "math.random") + V.INTERDITS_OEUVRES:
        assert mot not in low, mot
    for f in ("function camera(", "function poseCam(", "function impactFrame(", "function annonces(", "function sousTitre(",
              "function jumbotron(", "function confettis(", "function traineesMembres(", "function sueur(", "function humeurs(",
              "window.couverture = ", "function tamponGel("):
        assert f in CODE, f
    assert not re.search(r"\d\s*%", re.sub(r"<!--.*?-->", "", SCENE, flags=re.S))


# ------------------------------------------------------------------ 6. la scène dans node : boîtes des textes, cadrage, gestes
HARNAIS = r"""
import fs from 'node:fs';
import vm from 'node:vm';
// horloge FIXÉE (19/12/2026, 12 h à Paris) : le test ne dépend pas de l'heure à laquelle il tourne
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const [, , fCode, fS] = process.argv;
const code = fs.readFileSync(fCode, 'utf8'), LISTE = JSON.parse(fs.readFileSync(fS, 'utf8'));
// un faux contexte 2D qui SUIT les transformations (pour savoir où chaque texte tombe à l'écran)
const mul = (m, n) => ({a: m.a * n.a + m.c * n.b, b: m.b * n.a + m.d * n.b, c: m.a * n.c + m.c * n.d, d: m.b * n.c + m.d * n.d, e: m.a * n.e + m.c * n.f + m.e, f: m.b * n.e + m.d * n.f + m.f});
function contexte(cv) {
  let st = {m: {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}, globalAlpha: 1, font: '10px sans-serif'}; const pile = [];
  const o = {canvas: cv,
    save() { pile.push(Object.assign({}, st, {m: Object.assign({}, st.m)})); }, restore() { if (pile.length) st = pile.pop(); },
    setTransform(a, b, c, d, e, f) { st.m = typeof a === 'object' ? Object.assign({}, a) : {a, b, c, d, e, f}; },
    resetTransform() { st.m = {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}; },
    transform(a, b, c, d, e, f) { st.m = mul(st.m, {a, b, c, d, e, f}); },
    translate(x, y) { st.m = mul(st.m, {a: 1, b: 0, c: 0, d: 1, e: x, f: y}); },
    scale(x, y) { st.m = mul(st.m, {a: x, b: 0, c: 0, d: y, e: 0, f: 0}); },
    rotate(r) { const c = Math.cos(r), s = Math.sin(r); st.m = mul(st.m, {a: c, b: s, c: -s, d: c, e: 0, f: 0}); },
    getTransform() { return Object.assign({}, st.m); },
    measureText(t) { const z = parseFloat((/([\d.]+)px/.exec(st.font) || [0, 10])[1]); return {width: String(t).length * z * (/Bungee/.test(st.font) ? 0.62 : 0.45)}; },
    createLinearGradient() { return {addColorStop() {}}; }, createRadialGradient() { return {addColorStop() {}}; },
  };
  return new Proxy(o, {
    get(t, k) { if (k in t) return t[k]; if (k === 'globalAlpha' || k === 'font') return st[k]; return () => {}; },
    set(t, k, v) { if (k === 'globalAlpha' || k === 'font') st[k] = v; else t[k] = v; return true; },
  });
}
function canevas() { const c = {width: 1080, height: 1920, toDataURL: (ty) => 'data:' + (ty || 'image/png') + ';base64,'}; const k = contexte(c); c.getContext = () => k; return c; }
class Path2D { moveTo() {} lineTo() {} quadraticCurveTo() {} closePath() {} arc() {} ellipse() {} rect() {} }
class FontFace { constructor() {} load() { return Promise.resolve(this); } }
const ctx = {console, Math, JSON, Promise, Object, Array, String, Number, Date: globalThis.Date, Path2D, FontFace,
             document: {getElementById: () => canevas(), createElement: () => canevas(), fonts: {add() {}}}};
ctx.window = ctx; ctx.__trace = true; ctx.__boites = [];
vm.createContext(ctx);
vm.runInContext(code, ctx);
const inter = (p, q) => p.x0 < q.x1 - 0.5 && q.x0 < p.x1 - 0.5 && p.y0 < q.y1 - 0.5 && q.y0 < p.y1 - 0.5;
const sortie = [];
for (const S0 of LISTE) {
  for (const fm of ['vertical', 'x']) {
    const taille = fm === 'x' ? [1080, 1350] : [1080, 1920], [W, H] = taille;
    await ctx.charger(Object.assign({}, S0, {format: fm, taille}));
    const r = {fm, chevauche: [], hors: [], st_sur_etiq: [], max_etiq: 0, images: 0, hors_large: [], impact_hors: []};
    const fixes = new Set(['etiq', 'st', 'hud', 'tampon', 'pied']);
    for (let t = 0; t < S0.duree; t += 1 / 15) {
      ctx.__boites = []; ctx.image(t); r.images++;
      const B = ctx.__boites, E = B.filter(b => b.zone === 'etiq'), ST = B.filter(b => b.zone === 'st');
      // les étiquettes : le gros chiffre et son mot vont ensemble ; deux étiquettes différentes ne se touchent jamais
      const groupes = [];
      for (const b of E) { const cx = (b.x0 + b.x1) / 2; let g = groupes.find(g => Math.abs(g.cx - cx) < W * 0.2); if (!g) { g = {cx, b: []}; groupes.push(g); } g.b.push(b); }
      r.max_etiq = Math.max(r.max_etiq, groupes.length);
      for (let i = 0; i < groupes.length; i++) for (let j = i + 1; j < groupes.length; j++)
        for (const p of groupes[i].b) for (const q of groupes[j].b) if (inter(p, q)) r.chevauche.push([t, p.texte, q.texte]);
      for (const s of ST) for (const e of E) if (inter(s, e)) r.st_sur_etiq.push([t, s.texte, e.texte]);
      if (ST.length > 1) r.chevauche.push([t, 'deux sous-titres']);
      for (const b of B) if (fixes.has(b.zone) && (b.x0 < -1 || b.x1 > W + 1 || b.y0 < -1 || b.y1 > H + 1)) r.hors.push([t, b.zone, b.texte, Math.round(b.x0), Math.round(b.x1), Math.round(b.y0), Math.round(b.y1)]);
      // cadrage des athlètes : en plan large (aucune action), les deux têtes et les quatre pieds dans l'image ;
      // pendant les attaques, le point d'impact dans l'image
      const ts = vm.runInContext(`tempsScene(${t})`, ctx);
      if (t >= S0.rounds[0].t0 && t < S0.ko && !ts.ral) {
        const o = vm.runInContext(`(() => { const ts = tempsScene(${t}), C = camera(${t}, ts), PS = poses(ts.T, ts.hud), i = actionDe(ts.T);
          const pts = []; for (const k of [0, 1]) { const J = squelette(PS[k].P, PS[k].cible), dir = k ? -1 : 1, X = p => versEcran(C, [PS[k].x + p[0] * L.E * dir, L.sol - PS[k].haut - p[1] * L.E]); pts.push(X(J.tete), X(J.chA), X(J.chB)); }
          return {i, pts, imp: i >= 0 ? versEcran(C, geoAtt(i).impact) : null}; })()`, ctx);
        if (o.i < 0) for (const p of o.pts) if (p[0] < 0 || p[0] > W || p[1] < 0 || p[1] > H) r.hors_large.push([t, p]);
        if (o.imp && (o.imp[0] < 0 || o.imp[0] > W || o.imp[1] < 0 || o.imp[1] > H)) r.impact_hors.push([t, o.imp]);
      }
    }
    // les écrans posés (accroche, fiche, fin, K.O., miniature) : tout le texte dans l'image
    r.poses_hors = [];
    for (const t of [1.9, S0.ko + 2.6, S0.carte + 3.5, S0.fin + 2.2]) {
      ctx.__boites = []; ctx.image(t);
      for (const b of ctx.__boites) if (b.x0 < -1 || b.x1 > W + 1 || b.y0 < -1 || b.y1 > H + 1) r.poses_hors.push([t, b.zone, b.texte]);
    }
    if (fm === 'vertical') { ctx.__boites = []; r.cover = ctx.couverture().slice(0, 15); r.cover_boites = ctx.__boites.filter(b => b.zone === 'cover').map(b => [b.texte, Math.round(b.y0), Math.round(b.y1), Math.round(b.x0), Math.round(b.x1)]); }
    // les variantes de chaque geste : chacune garde les règles du geste, et elles se voient (poses différentes)
    r.variantes = vm.runInContext(`(() => {
      const V = {'2': ['direct', 'crochet', 'pied'], '3': ['tir', 'recul', 'suspension'], dunk: ['marteau', 'moulin', 'envol'], lf: ['pichenette', 'paume'], contre: ['gifle', 'deux_mains']};
      const out = [];
      S.attaques.forEach((a, i) => {
        const v0 = a.variante, k = a.qui, d = 1 - k, {pre, vol} = tempsAtt(a), vus = new Set();
        for (const v of V[a.genre]) {
          a.variante = v;
          const o = {i, genre: a.genre, v};
          if (a.genre === '3') { const F = poses(a.t - vol - 0.02, a.t)[k]; o.ok = F.ballon === 'A' && F.haut > 0 && poses(a.t - vol + 0.02, a.t)[k].ballon === null; }
          else if (a.genre === 'dunk') { const hm = Math.max(...[0.5, 0.6, 0.7, 0.8].map(u => poses(a.t - pre + pre * u, a.t)[k].haut)) / L.E; o.ok = hm > 250 && poses(a.t - pre * 0.5, a.t)[k].ballon === 'deux'; }
          else if (a.genre === 'contre') { const F = poses(a.t + 1e-4, a.t + 1e-4)[k], J = squelette(F.P, null); o.ok = J.A.m[1] > J.tete[1] && poses(a.t - 0.02, a.t)[d].ballon === 'A'; }
          else o.ok = true;
          const ap = poses(a.t + 0.05, a.t + 0.05)[d].P; o.ok = o.ok && (a.genre === 'dunk' ? ap.hy < 280 : (ap.pen < 0 && ap.tete < 0)) && poses(a.t + 1e-4, a.t + 1e-4)[d].flash > 0.9;
          vus.add(JSON.stringify([0.3, 0.6, 0.85].map(u => { const F = poses(a.t - pre * (1 - u), a.t)[k]; return [Math.round(F.x), Math.round(F.haut), Math.round(F.P.brA), Math.round(F.P.hy), Math.round(F.P.pen)]; })));
          out.push(o);
        }
        out.push({i, genre: a.genre, distinctes: vus.size, n: V[a.genre].length});
        a.variante = v0;
      });
      return out; })()`, ctx);
    sortie.push(r);
  }
}
console.log(JSON.stringify(sortie));
"""


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("duel1086")
    p = d / "petit"
    p.mkdir()
    L = [petit(p), dense()]
    (d / "S.json").write_text(json.dumps(L), encoding="utf-8")
    (d / "scene.js").write_text(CODE, encoding="utf-8")
    (d / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "scene.js"), str(d / "S.json")], capture_output=True, text=True, timeout=500)
    assert r.returncode == 0, r.stderr[-3000:]
    return L, json.loads(r.stdout.strip().splitlines()[-1])


def test_etiquettes_jamais_superposees_a_l_ecran(scene):
    L, o = scene
    for r in o:
        assert r["images"] > 400
        assert r["chevauche"] == [], (r["fm"], r["chevauche"][:5])               # jamais deux textes l'un sur l'autre
        assert r["st_sur_etiq"] == [], (r["fm"], r["st_sur_etiq"][:5])
        assert 1 <= r["max_etiq"] <= 2                                           # au plus une par côté


def test_deux_formats_cadres(scene):
    L, o = scene
    assert {r["fm"] for r in o} == {"vertical", "x"}
    for r in o:
        assert r["hors"] == [], (r["fm"], r["hors"][:5])                         # HUD, étiquettes, sous-titres, pied : dans l'image
        assert r["poses_hors"] == [], (r["fm"], r["poses_hors"][:5])             # accroche, K.O., fiche, fin : dans l'image
        assert r["hors_large"] == [], (r["fm"], r["hors_large"][:5])             # en plan large, les athlètes entiers
        assert r["impact_hors"] == [], (r["fm"], r["impact_hors"][:5])           # le coup toujours dans l'image


def test_miniature_dessinee(scene):
    L, o = scene
    for r in o:
        if r["fm"] != "vertical":
            continue
        assert r["cover"].startswith("data:image/png")
        textes = [b[0] for b in r["cover_boites"]]
        assert "QUI A GAGNÉ LE DUEL ?" in textes and "gamesetalgo.com" in textes and "VS" in textes
        for t, y0, y1, x0, x1 in r["cover_boites"]:
            assert 0 <= x0 and x1 <= 1080 and 0 <= y0 and y1 <= 1920, t
            if t != "gamesetalgo.com":
                assert 285 <= y0 and y1 <= 1635, t                                 # le titre et la question dans la zone 4:5 centrale


def test_variantes_dans_la_scene(scene):
    L, o = scene
    for r in o:
        V_ = [x for x in r["variantes"] if "v" in x]
        assert V_ and all(x["ok"] for x in V_), [x for x in V_ if not x["ok"]][:5]
        for x in r["variantes"]:
            if "distinctes" in x:
                assert x["distinctes"] == x["n"], x                              # chaque variante se voit
