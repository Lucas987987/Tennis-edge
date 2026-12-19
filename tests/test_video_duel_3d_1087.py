# -*- coding: utf-8 -*-
"""Paquet 1087 (19/12/2026, Lucas : « peut-être que tu peux améliorer la 3D, peut-être que la caméra peut bouger autour
des joueurs. Il y a moyen de faire mieux. Utilise tout ce que tu peux. ») — le MODE 3D de la vidéo duel
(basket/video_duel.py --rendu 3d, scène basket/video_duel_scene3d.html).

Vérifié ici, sans navigateur ni réseau : l'option --rendu (2d par défaut : la scène 2D et son chemin de rendu sont
inchangés) ; la page 3D lit le code de la scène 2D tel quel et reçoit exactement le même scénario (mêmes champs S.*) ;
dans node (faux canevas qui suit les transformations, HORLOGE FIXÉE) la scène 3D rend toute la vidéo dans les deux
formats : projection cohérente, squelette 3D aux os de longueur constante, pieds au sol en garde, caméra qui tourne
autour des joueurs (tour de 180° au ralenti) sans jamais passer à travers ni changer de côté, textes et athlètes
cadrés, miniature. Fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué du test 1084)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué du test 1086)

NODE = shutil.which("node")
P2D = os.path.join(R, "basket", "video_duel_scene.html")
P3D = os.path.join(R, "basket", "video_duel_scene3d.html")
SCENE2D = open(P2D, encoding="utf-8").read()
SCENE3D = open(P3D, encoding="utf-8").read()
CODE2D = SCENE2D[SCENE2D.index("<script>") + len("<script>"):SCENE2D.rindex("</script>")]
_D = SCENE3D.index('<script id="scene3d" type="text/plain">')
CODE3D = SCENE3D[SCENE3D.index(">", _D) + 1:SCENE3D.index("</script>", _D)]


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


# ------------------------------------------------------------------ 1. l'option --rendu ; la 2D inchangée
def test_option_rendu_et_2d_inchangee(tmp_path, monkeypatch):
    # 1089 : une troisième scène (gl, WebGL) s'ajoute ; la 2D et la 3D canvas gardent exactement leurs pages
    assert {k: V.PAGES[k] for k in ("2d", "3d")} == {"2d": "basket/video_duel_scene.html", "3d": "basket/video_duel_scene3d.html"}
    assert set(V.PAGES) <= {"2d", "3d", "gl"}
    assert inspect.signature(V.rendre).parameters["page"].default == "basket/video_duel_scene.html"
    for pg in V.PAGES.values():
        assert os.path.isfile(os.path.join(R, pg))
    m = T84.match(pts_don=14, pts_ball=9)
    (tmp_path / "nba.json").write_text(json.dumps({"matchs": [m]}), encoding="utf-8")
    (tmp_path / "nba_suivi.json").write_text(json.dumps(T84.suivi()), encoding="utf-8")
    (tmp_path / "resume.json").write_text(json.dumps(T84.resume_espn()), encoding="utf-8")
    vus = []
    monkeypatch.setattr(V, "rendre", lambda S, sortie, nom, apercu=None, son=True, **k: vus.append((nom, k.get("page"), json.dumps(S, sort_keys=True))) or None)
    base = ["--nba", str(tmp_path / "nba.json"), "--source", str(tmp_path / "x.json"), "--suivi-nba", str(tmp_path / "nba_suivi.json"),
            "--suivi", str(tmp_path / "y.json"), "--pbp", str(tmp_path / "resume.json"), "--hors-ligne"]
    rendus = {}
    for opt in ([], ["--rendu", "2d"], ["--rendu", "3d"]):
        vus.clear()
        assert V.main(base + ["--sortie", str(tmp_path / ("v" + "".join(opt)))] + opt) == 0
        rendus[tuple(opt)] = list(vus)
    mid = T84.MID
    # 1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») : SANS option, le rendu par défaut est désormais gl (la
    # page WebGL) — c'est la demande ; la 2D reste disponible et inchangée avec --rendu 2d (exactement l'appel d'avant :
    # la page 2D, les deux formats), le même scénario dans tous les cas.
    assert V.RENDU_DEFAUT == "gl"
    assert [(n, p) for n, p, _ in rendus[()]] == [(f"duel_{mid}", "basket/video_duel_scene_gl.html"), (f"duel_{mid}_x", "basket/video_duel_scene_gl.html")]
    assert [(n, p) for n, p, _ in rendus[("--rendu", "2d")]] == [(f"duel_{mid}", "basket/video_duel_scene.html"), (f"duel_{mid}_x", "basket/video_duel_scene.html")]
    assert [s for _, _, s in rendus[()]] == [s for _, _, s in rendus[("--rendu", "2d")]]
    # --rendu 3d : la page 3D, le MÊME scénario (mêmes champs, mêmes valeurs), les mêmes noms de fichiers
    assert [(n, p) for n, p, _ in rendus[("--rendu", "3d")]] == [(f"duel_{mid}", "basket/video_duel_scene3d.html"), (f"duel_{mid}_x", "basket/video_duel_scene3d.html")]
    assert [s for _, _, s in rendus[("--rendu", "3d")]] == [s for _, _, s in rendus[()]]
    with pytest.raises(SystemExit):
        V.main(base + ["--rendu", "4d"])
    # la scène 2D ne sait rien de la 3D
    assert "scene3d" not in SCENE2D and "1087" not in SCENE2D


# ------------------------------------------------------------------ 2. même contrat de données que la 2D, page originale
def test_meme_contrat_que_la_2d():
    # la page 3D lit le code de la scène 2D tel quel (une seule source pour le HUD, les textes, la chorégraphie)
    assert "fetch('video_duel_scene.html'" in SCENE3D
    assert "'<' + '/script>'" in SCENE3D                                  # jamais de balise fermante dans le script
    for f in ("window.charger = ", "window.image = ", "window.couverture = "):
        assert f in CODE3D and f in CODE2D, f
    # chaque champ du scénario lu par la 3D est un champ que la 2D lit aussi (même contrat, rien de plus)
    champs = lambda code: set(re.findall(r"\bS\.([a-z_]+)", code))      # noqa: E731
    assert champs(CODE3D) <= champs(CODE2D), champs(CODE3D) - champs(CODE2D)
    # les noms de la 3D ne recouvrent aucun nom global de la 2D (sinon la page ne se chargerait pas)
    decl = lambda code: set(re.findall(r"^(?:const|let|function|async function)\s+([A-Za-z_$][\w$]*)", code, re.M))   # noqa: E731
    assert not (decl(CODE3D) & decl(CODE2D)), decl(CODE3D) & decl(CODE2D)
    # aucun élément d'une œuvre existante, aucune image, aucun lien, aucun logo, rien au hasard, aucun %
    low = re.sub(r"(?<!:)//[^\n]*", "", CODE3D).lower()
    for mot in ("<img", "http://", "https://", "logo", "math.random", "three.js", "webgl") + V.INTERDITS_OEUVRES:
        assert mot not in low, mot
    assert not re.search(r"\d\s*%", re.sub(r"<!--.*?-->", "", SCENE3D, flags=re.S))
    assert "1087" in SCENE3D and "1087" in open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    for f in ("function proj3(", "function squelette3(", "function ik3(", "function camera3(", "function repousse3(",
              "function corps3(", "function dessinePart3(", "function parquet3(", "function foule3(", "function jumbo3(",
              "function confettis3(", "function couverture3("):
        assert f in CODE3D, f


# ------------------------------------------------------------------ 3. la scène 3D dans node
HARNAIS = r"""
import fs from 'node:fs';
import vm from 'node:vm';
// horloge FIXÉE (19/12/2026, 12 h à Paris) : le test ne dépend pas de l'heure à laquelle il tourne
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const [, , f2d, f3d, fS] = process.argv;
const LISTE = JSON.parse(fs.readFileSync(fS, 'utf8'));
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
// comme la page : le code de la scène 2D tel quel, puis le code 3D par-dessus
vm.runInContext(fs.readFileSync(f2d, 'utf8'), ctx);
vm.runInContext(fs.readFileSync(f3d, 'utf8'), ctx);
const R = (code) => vm.runInContext(code, ctx);
const inter = (p, q) => p.x0 < q.x1 - 0.5 && q.x0 < p.x1 - 0.5 && p.y0 < q.y1 - 0.5 && q.y0 < p.y1 - 0.5;
// la projection : la cible de la caméra tombe au point principal ; plus loin = plus petit ; derrière = profondeur < 0
const C0 = R(`faireCam3([300, 500, 1600], [0, 300, 0], 0.1, 1600, 540, 1170)`);
const projo = R(`(() => { const C = faireCam3([300, 500, 1600], [0, 300, 0], 0.1, 1600, 540, 1170);
  const c = proj3(C, [0, 300, 0]), pres = echelle3(C, [0, 300, 0]), loin = echelle3(C, [0, 300, -3000]), der = proj3(C, [600, 700, 3200]);
  const ortho = [dt3(C.r, C.u), dt3(C.r, C.w), dt3(C.u, C.w), ln3(C.r), ln3(C.u), ln3(C.w)];
  return {c, pres, loin, der: der[2], ortho}; })()`);
const sortie = {projo, formats: []};
for (const S0 of LISTE) {
  for (const fm of ['vertical', 'x']) {
    const taille = fm === 'x' ? [1080, 1350] : [1080, 1920], [W, H] = taille;
    await ctx.charger(Object.assign({}, S0, {format: fm, taille}));
    const r = {fm, chevauche: [], hors: [], max_etiq: 0, images: 0, os_max: 0, pieds: [], pieds_n: 0, sous_sol: [], cam_min: 1e9, cam_y: 1e9,
               cam_z: 1e9, az: [], az_ral: [], hors_large: [], impact_hors: [], nan: []};
    const fixes = new Set(['etiq', 'st', 'hud', 'tampon', 'pied']);
    for (let t = 0; t < S0.duree; t += 1 / 15) {
      ctx.__boites = []; ctx.image(t); r.images++;
      const B = ctx.__boites, E = B.filter(b => b.zone === 'etiq');
      const groupes = [];
      for (const b of E) { const cx = (b.x0 + b.x1) / 2; let g = groupes.find(g => Math.abs(g.cx - cx) < W * 0.2); if (!g) { g = {cx, b: []}; groupes.push(g); } g.b.push(b); }
      r.max_etiq = Math.max(r.max_etiq, groupes.length);
      for (let i = 0; i < groupes.length; i++) for (let j = i + 1; j < groupes.length; j++)
        for (const p of groupes[i].b) for (const q of groupes[j].b) if (inter(p, q)) r.chevauche.push([t, p.texte, q.texte]);
      for (const b of B) if (fixes.has(b.zone) && (b.x0 < -1 || b.x1 > W + 1 || b.y0 < -1 || b.y1 > H + 1)) r.hors.push([t, b.zone, b.texte]);
      // le squelette, la caméra et le cadrage de cette image (les variables de l'image : CAM3, PS3)
      const o = R(`(() => {
        const t = ${t}, ts = tempsScene(t), C = CAM3, PS = PS3, out = {os: 0, pieds: [], sous: [], cam: [], az: 0, pts: [], imp: null, i: -1, nan: false};
        const combat = t >= S.rounds[0].t0 && t < S.ko, i = combat && !ts.ral && !ts.gel ? actionDe(ts.T) : -2;
        for (const k of [0, 1]) {
          const F = PS[k], J = squelette3(F.P, F.cible || null);
          for (const [a, b, l] of [[J.hipA, J.geA, LG.cuisse], [J.geA, J.chA, LG.tibia], [J.hipB, J.geB, LG.cuisse], [J.geB, J.chB, LG.tibia],
                                   [J.A.ep, J.A.c, LG.bras], [J.A.c, J.A.m, LG.avant], [J.B.ep, J.B.c, LG.bras], [J.B.c, J.B.m, LG.avant]])
            out.os = Math.max(out.os, Math.abs(ln3(sb3(b, a)) - l));
          const ya = (F.haut || 0) + J.chA[1], yb = (F.haut || 0) + J.chB[1];
          if (i === -1 && !(F.haut > 0)) out.pieds.push(ya - LG.cheville, yb - LG.cheville);
          if (ya < LG.cheville - 3 || yb < LG.cheville - 3) out.sous.push([k, ya, yb]);
          out.cam.push(Math.hypot(C.p[0] - F.x, C.p[2]));
          if (combat && !ts.ral) { const W_ = q => proj3(C, versMonde3(F, k, q)); out.pts.push(W_(J.tete), W_(J.chA), W_(J.chB)); }
          for (const v of [J.tete, J.chA, J.A.m]) if (!isFinite(v[0] + v[1] + v[2])) out.nan = true;
        }
        out.i = i; out.ral = !!ts.ral; out.p = C.p; out.az = Math.atan2(C.p[0] - C.cible[0], C.p[2] - C.cible[2]) * 180 / Math.PI;
        if (i >= 0) { const a = S.attaques[i]; out.imp = proj3(C, Q3[1 - a.qui].torse); }
        return out; })()`);
      r.os_max = Math.max(r.os_max, o.os);
      for (const d of o.pieds) { r.pieds_n++; if (Math.abs(d) > 1.5) r.pieds.push([t, d]); }
      if (o.sous.length) r.sous_sol.push([t, o.sous]);
      r.cam_min = Math.min(r.cam_min, ...o.cam); r.cam_y = Math.min(r.cam_y, o.p[1]); r.cam_z = Math.min(r.cam_z, o.p[2]);
      r.az.push(o.az); if (o.ral) r.az_ral.push(o.az);
      if (o.nan) r.nan.push(t);
      if (o.i === -1) for (const p of o.pts) if (p[0] < 0 || p[0] > W || p[1] < 0 || p[1] > H || p[2] <= 0) r.hors_large.push([t, p.map(Math.round)]);
      if (o.imp && (o.imp[0] < 0 || o.imp[0] > W || o.imp[1] < 0 || o.imp[1] > H || o.imp[2] <= 0)) r.impact_hors.push([t, o.imp.map(Math.round)]);
    }
    // la caméra, plus finement, sans dessiner : jamais à travers un joueur (repoussée hors de son cylindre)
    r.cam_fin = R(`(() => { let m = 1e9, zmin = 1e9; for (let t = 0; t < S.duree; t += 1 / 60) { const ts = tempsScene(t); PS3 = posesA3De(t, ts)(ts.T);
      const C = camera3(t, ts); for (const F of PS3) m = Math.min(m, Math.hypot(C.p[0] - F.x, C.p[2])); zmin = Math.min(zmin, C.p[2]); } return [m, zmin, D3.rmin]; })()`);
    r.poses_hors = [];
    for (const t of [1.9, S0.ko + 2.6, S0.carte + 3.5, S0.fin + 2.2]) {
      ctx.__boites = []; ctx.image(t);
      for (const b of ctx.__boites) if (b.x0 < -1 || b.x1 > W + 1 || b.y0 < -1 || b.y1 > H + 1) r.poses_hors.push([t, b.zone, b.texte]);
    }
    if (fm === 'vertical') { ctx.__boites = []; r.cover = ctx.couverture().slice(0, 15); r.cover_boites = ctx.__boites.filter(b => b.zone === 'cover').map(b => [b.texte, Math.round(b.y0), Math.round(b.y1), Math.round(b.x0), Math.round(b.x1)]); }
    r.contrat = R(`[window.rendu3d === true, typeof window.image, typeof window.couverture, POSES.direct.tw > 0, POSES.crochet.abA > 45]`);
    sortie.formats.push(r);
  }
}
console.log(JSON.stringify(sortie));
"""


@pytest.fixture(scope="module")
def scene3d(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("duel1087")
    p = d / "petit"
    p.mkdir()
    # 1093 (19/12/2026) : le tour de 180° du RALENTI (quand il n'y a pas de super tir) : super tir coupé ici ; la 3D
    # canvas avec super tir (bandeau, barre) : test 1093
    mp = pytest.MonkeyPatch()
    mp.setattr(V, "SUPER_TIR_1093", False)
    try:
        L = [T84.preparer(p)[1], T86.dense()]
    finally:
        mp.undo()
    (d / "S.json").write_text(json.dumps(L), encoding="utf-8")
    (d / "s2d.js").write_text(CODE2D, encoding="utf-8")
    (d / "s3d.js").write_text(CODE3D, encoding="utf-8")
    (d / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "s2d.js"), str(d / "s3d.js"), str(d / "S.json")], capture_output=True, text=True, timeout=560)
    assert r.returncode == 0, r.stderr[-3000:]
    return L, json.loads(r.stdout.strip().splitlines()[-1])


def test_projection_coherente(scene3d):
    L, o = scene3d
    p = o["projo"]
    assert abs(p["c"][0] - 540) < 1e-6 and abs(p["c"][1] - 1170) < 1e-6 and p["c"][2] > 0     # la cible au point principal
    assert p["pres"] > p["loin"] > 0                                                           # plus loin = plus petit
    assert p["der"] < 0                                                                        # derrière la caméra : écarté
    assert all(abs(x) < 1e-9 for x in p["ortho"][:3]) and all(abs(x - 1) < 1e-9 for x in p["ortho"][3:])


def test_squelette_3d_coherent(scene3d):
    L, o = scene3d
    for r in o["formats"]:
        assert r["images"] > 400 and r["nan"] == []
        assert r["os_max"] < 1e-6, r["os_max"]                                   # les os gardent leur longueur, à chaque image
        assert r["pieds_n"] > 100 and r["pieds"] == [], r["pieds"][:5]           # en garde, les deux pieds posés au sol
        assert r["sous_sol"] == [], r["sous_sol"][:5]                            # jamais un pied sous le parquet
        assert r["contrat"] == [True, "function", "function", True, True]


def test_camera_orbite_sans_traverser(scene3d):
    L, o = scene3d
    for r in o["formats"]:
        m, zmin, rmin = r["cam_fin"]
        assert m >= rmin - 1e-6 and r["cam_min"] >= rmin - 1e-6                  # jamais à travers un joueur
        assert zmin > 0 and r["cam_z"] > 0 and r["cam_y"] > 0                    # du même côté (gauche reste à gauche), au-dessus du sol
        az = r["az"]
        assert max(az) - min(az) > 150 and max(abs(a) for a in az) <= 90.5       # elle tourne vraiment autour d'eux
        if r["az_ral"]:
            assert max(r["az_ral"]) - min(r["az_ral"]) > 170                     # le tour de 180° du ralenti
    assert any(r["az_ral"] for r in o["formats"])


def test_deux_formats_cadres_3d(scene3d):
    L, o = scene3d
    assert {r["fm"] for r in o["formats"]} == {"vertical", "x"}
    for r in o["formats"]:
        assert r["chevauche"] == [], (r["fm"], r["chevauche"][:5])               # les étiquettes jamais l'une sur l'autre
        assert 1 <= r["max_etiq"] <= 2
        assert r["hors"] == [], (r["fm"], r["hors"][:5])                         # HUD, étiquettes, sous-titres, pied dans l'image
        assert r["poses_hors"] == [], (r["fm"], r["poses_hors"][:5])
        assert r["hors_large"] == [], (r["fm"], r["hors_large"][:5])             # entre les attaques, les deux athlètes entiers
        assert r["impact_hors"] == [], (r["fm"], r["impact_hors"][:5])           # le coup toujours dans l'image


def test_miniature_3d(scene3d):
    L, o = scene3d
    for r in o["formats"]:
        if r["fm"] != "vertical":
            continue
        assert r["cover"].startswith("data:image/png")
        textes = [b[0] for b in r["cover_boites"]]
        assert "QUI A GAGNÉ LE DUEL ?" in textes and "gamesetalgo.com" in textes and "VS" in textes
        for t, y0, y1, x0, x1 in r["cover_boites"]:
            assert 0 <= x0 and x1 <= 1080 and 0 <= y0 and y1 <= 1920, t
