# -*- coding: utf-8 -*-
"""Paquet 1088 (19/12/2026, Lucas : « Il faut voir si on peut améliorer les personnages en eux-mêmes ; pour le reste tout
est parfait. ») — des athlètes plus beaux et plus vivants dans les vidéos duel (surtout en 3D :
basket/video_duel_scene3d.html ; et la 2D : basket/video_duel_scene.html).

Vérifié ici, sans navigateur ni réseau : le code (muscles en volumes, mains en trois volumes, baskets montantes, tête
avec mâchoire, nez, arcades, oreilles, visage expressif, numéro plaqué sur la courbure du torse, contour lissé plus épais
côté ombre) ; dans node (faux canevas, HORLOGE FIXÉE) : le MÊME gabarit pour les deux athlètes (mêmes volumes, même
nombre de sommets, l'un est le miroir de l'autre), aucune valeur non finie, les semelles posées au sol en garde,
proportions de basketteur (≈ 7 têtes), la main qui se ferme en poing, l'ordre de dessin (un muscle du côté caché est
dessiné avant son os), les expressions aux mêmes instants que les gestes (douleur après le coup, cri après un 3 points
ou un dunk, K.O.), les numéros précalculés, toute la vidéo qui se dessine (2D et 3D, deux formats). Fichiers dans
tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy, rien au hasard."""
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
SCENE2D = open(os.path.join(R, "basket", "video_duel_scene.html"), encoding="utf-8").read()
SCENE3D = open(os.path.join(R, "basket", "video_duel_scene3d.html"), encoding="utf-8").read()
CODE2D = SCENE2D[SCENE2D.index("<script>") + len("<script>"):SCENE2D.rindex("</script>")]
_D = SCENE3D.index('<script id="scene3d" type="text/plain">')
CODE3D = SCENE3D[SCENE3D.index(">", _D) + 1:SCENE3D.index("</script>", _D)]
sans_commentaires = lambda c: re.sub(r"(?<!:)//[^\n]*", "", c)          # noqa: E731


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def corps(code, nom):
    i = code.index(f"function {nom}(")
    j = code.find("\nfunction ", i + 10)
    return code[i:j if j > 0 else len(code)]


# ------------------------------------------------------------------ 1. le code
def test_code_des_personnages_1088():
    assert "1088" in SCENE3D and "1088" in SCENE2D
    for f in ("function rayon3(", "function perp3(", "function cheminLisse3(", "function triTex3(", "function texNumero3(",
              "function numero3(", "function plis3(", "function lacets3(", "function oreille3(", "function visage3(",
              "function corps3(", "function profondeurs3(", "function silhouette3(", "function dessinePart3("):
        assert f in CODE3D, f
    c3 = corps(CODE3D, "corps3")
    for vol in ("'deltoide'", "'biceps'", "'triceps'", "'avantMuscle'", "'pectoral'", "'quadriceps'", "'mollet'", "'rotule'",
                "'paume'", "'doigts'", "'pouce'", "'semelle'", "'chaussure'", "'col'", "'machoire'", "'menton'", "'arcade'",
                "'nez'", "'oreille'", "'cheveux'", "'numero'", "'visage'", "'shortJambe'"):
        assert vol in c3, vol
    # un seul gabarit : le corps ne lit ni nom, ni équipe, ni stats ; seulement les couleurs (par k) et le numéro (texte)
    for interdit in ("S.noms", "S.equipes", "S.stats", "S.points", "S.id"):
        assert interdit not in c3 and interdit not in corps(CODE3D, "visage3"), interdit
    # les expressions : une seule règle, dans la 2D, reprise par la 3D (mêmes instants que les gestes)
    assert "function expressions(" in CODE2D and "expressions(t, ts)" in CODE3D and "function expressions3(" not in CODE3D
    # la 2D : main qui s'ouvre et se ferme en continu, reflet de sueur, contour plus épais côté ombre, visage expressif
    for f in ("const MAIN_OUV", "const MAIN_POI", "function sueurPeau(", "EXPR = expressions(t, ts)", "F.regard"):
        assert f in CODE2D, f
    assert "-LUM[0] * lw * 0.5" in corps(CODE2D, "cel")
    # aucun logo, aucune image externe, aucun lien, rien au hasard, aucune œuvre existante
    for code in (CODE2D, CODE3D):
        low = sans_commentaires(code).lower()
        for mot in ("<img", "http://", "https://", "logo", "swoosh", "math.random", "webgl") + V.INTERDITS_OEUVRES:
            assert mot not in low, mot
    # la 2D ne sait toujours rien de la 3D ; la 3D n'écrase aucun nom de la 2D
    assert "scene3d" not in SCENE2D and "1087" not in SCENE2D
    decl = lambda code: set(re.findall(r"^(?:const|let|function|async function)\s+([A-Za-z_$][\w$]*)", code, re.M))   # noqa: E731
    assert not (decl(CODE3D) & decl(CODE2D))


# ------------------------------------------------------------------ 2. dans node (faux canevas, horloge fixée)
HARNAIS = r"""
import fs from 'node:fs';
import vm from 'node:vm';
// horloge FIXÉE (19/12/2026, 12 h à Paris) : le test ne dépend pas de l'heure à laquelle il tourne
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const [, , f2d, f3d, fS] = process.argv;
const LISTE = JSON.parse(fs.readFileSync(fS, 'utf8'));
function contexte(cv) {                         // un faux contexte 2D : tout est accepté, rien n'est dessiné
  const o = {canvas: cv, measureText: t => ({width: String(t).length * 30}),
             createLinearGradient: () => ({addColorStop() {}}), createRadialGradient: () => ({addColorStop() {}})};
  return new Proxy(o, {get(t, k) { if (k in t) return t[k]; return () => {}; }, set(t, k, v) { t[k] = v; return true; }});
}
function canevas() { const c = {width: 1080, height: 1920, toDataURL: (ty) => 'data:' + (ty || 'image/png') + ';base64,'}; const k = contexte(c); c.getContext = () => k; return c; }
class Path2D { moveTo() {} lineTo() {} quadraticCurveTo() {} closePath() {} arc() {} ellipse() {} rect() {} }
class FontFace { constructor() {} load() { return Promise.resolve(this); } }
const sortie = {};
for (const mode of ['2d', '3d']) {
  const ctx = {console, Math, JSON, Promise, Object, Array, String, Number, Date: globalThis.Date, Path2D, FontFace,
               document: {getElementById: () => canevas(), createElement: () => canevas(), fonts: {add() {}}}};
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(f2d, 'utf8'), ctx);
  if (mode === '3d') vm.runInContext(fs.readFileSync(f3d, 'utf8'), ctx);
  const R = code => vm.runInContext(code, ctx);
  const res = [];
  for (const S0 of LISTE) for (const fm of ['vertical', 'x']) {
    const taille = fm === 'x' ? [1080, 1350] : [1080, 1920];
    await ctx.charger(Object.assign({}, S0, {format: fm, taille}));
    let images = 0;
    for (let t = 0; t < S0.duree; t += 0.25) { ctx.image(t); images++; }
    ctx.couverture();
    const r = {fm, images};
    // les expressions aux instants du jeu (mêmes règles en 2D et en 3D)
    r.expr = R(`(() => {
      const o = {coups: []};
      S.attaques.forEach((a, i) => {
        const k = a.qui, d = 1 - k, {post} = tempsAtt(a), T = a.t + Math.min(0.05, post * 0.3), ts = {T, hud: T, ral: false, u: 0};
        const e = expressions(T, ts), e0 = expressions(a.t0 + 1e-4, {T: a.t0 + 1e-4, hud: a.t0 + 1e-4, ral: false, u: 0});
        o.coups.push({genre: a.genre, dou: e[d].dou, cri: e[k].cri, eff: e[k].eff, avant: e0[d].dou});
      });
      // 1097 : le K.O. 2D d'avant attend le coup final du finish (koDecal)
      const g_ = S.gagnant, tko = S.ko + koDecal() + 1.6, ko = expressions(tko, {T: tko, hud: S.ko, ral: false, u: 0});
      o.ko = g_ === null || g_ === undefined ? null : [ko[1 - g_].dou, ko[g_].cri];
      o.meme = JSON.stringify(expressions(12.3, tempsScene(12.3))) === JSON.stringify(expressions(12.3, tempsScene(12.3)));
      return o; })()`);
    if (mode === '3d' && fm === 'vertical') {
      r.gab = R(`(() => {
        const o = {};
        const gardeF = k => ({x: k ? 250 : -250, P: POSES.garde, haut: 0, flash: 0, cible: null, ballon: null});
        // le même gabarit : mêmes volumes, mêmes sommets ; l'athlète de droite est le miroir de celui de gauche
        TEMPS3 = 3.3; EXPR3 = [{dou: 0, cri: 0, eff: 0.3}, {dou: 0, cri: 0, eff: 0.3}];
        const A = corps3(0, gardeF(0)).items, B = corps3(1, gardeF(1)).items;
        o.noms = [A.map(x => x.nom), B.map(x => x.nom)];
        o.sommets = [A.map(x => x.part.P.length), B.map(x => x.part.P.length)];
        // (au centre de chaque volume : la respiration et l'ondulation du short ont une phase propre à chaque athlète)
        let miroir = 0, fini = true;
        A.forEach((x, i) => { const p = x.part.c, q = B[i].part.c; miroir = Math.max(miroir, Math.abs(p[0] + q[0]), Math.abs(p[1] - q[1]), Math.abs(p[2] - q[2]));
          for (const v of x.part.P) if (!isFinite(v[0] + v[1] + v[2])) fini = false; });
        o.miroir = miroir; o.fini = fini;
        // les semelles posées au sol en garde ; ≈ 7 têtes
        const ys = nom => A.filter(x => x.nom === nom).flatMap(x => x.part.P.map(p => p[1]));
        o.semelle_min = Math.min(...ys('semelle'));
        const D = corps3(0, Object.assign(gardeF(0), {P: POSES.victoire})).items, yd = nom => D.filter(x => x.nom === nom).flatMap(x => x.part.P.map(p => p[1]));
        const haut = Math.max(...yd('cheveux'), ...yd('tete')), basTete = Math.min(...yd('menton'), ...yd('machoire'));
        o.tetes = (haut - Math.min(...yd('semelle'))) / (haut - basTete);      // debout (la pose de la victoire)
        // la main se ferme : le bout des doigts revient vers le poignet
        const doigts = F => { const I = corps3(0, F).items, P = I.filter(x => x.nom === 'doigts')[0].part.P, c = I.filter(x => x.nom === 'paume')[0].part.c, b = P[P.length - 1]; return Math.hypot(b[0] - c[0], b[1] - c[1], b[2] - c[2]); };
        o.main = [doigts(Object.assign(gardeF(0), {P: Object.assign({}, POSES.garde, {mA: 0})})), doigts(Object.assign(gardeF(0), {P: Object.assign({}, POSES.garde, {mA: 1})}))];
        // toutes les poses : rien de non fini
        for (const nom in POSES) for (const it of corps3(0, Object.assign(gardeF(0), {P: POSES[nom]})).items) for (const p of it.part.P) if (!isFinite(p[0] + p[1] + p[2])) o.fini = false;
        // l'ordre de dessin : un muscle du côté caché passe avant son os, celui du côté vu après ; la tête après le cou
        const C = faireCam3([600, 500, 1500], [0, 330, 0], 0, 1600, 540, 960);
        const P = persos3([gardeF(0), gardeF(1)], C, null, 3.3).items;
        o.ordre_ok = P.every(it => !(it.sur && it.tri) || ((it.z0 > it.sur.z0) === (it.z > it.sur.z)));
        o.tete_apres_cou = P.filter(it => it.nom === 'tete').every(it => it.z < it.apres[0].z);
        o.num = [NUM3.length, NUM3[0] ? NUM3[0].length : 0];
        return o; })()`);
    }
    res.push(r);
  }
  sortie[mode] = res;
}
console.log(JSON.stringify(sortie));
"""


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("duel1088")
    p = d / "petit"
    p.mkdir()
    L = [T84.preparer(p)[1], T86.dense()]
    (d / "S.json").write_text(json.dumps(L), encoding="utf-8")
    (d / "s2d.js").write_text(CODE2D, encoding="utf-8")
    (d / "s3d.js").write_text(CODE3D, encoding="utf-8")
    (d / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "s2d.js"), str(d / "s3d.js"), str(d / "S.json")], capture_output=True, text=True, timeout=560)
    assert r.returncode == 0, r.stderr[-3000:]
    return L, json.loads(r.stdout.strip().splitlines()[-1])


def test_meme_gabarit_et_proportions(scene):
    L, o = scene
    g = o["3d"][0]["gab"]
    assert g["noms"][0] == g["noms"][1] and g["sommets"][0] == g["sommets"][1]   # mêmes volumes pour les deux
    assert g["miroir"] < 6                                                        # l'un est le miroir de l'autre (à la respiration près)
    assert g["fini"]
    assert -3 < g["semelle_min"] < 2                                              # la semelle posée sur le parquet
    assert 6.5 < g["tetes"] < 8                                                   # une silhouette de basketteur (≈ 7 têtes)
    assert g["main"][0] < g["main"][1] * 0.6                                      # le poing : le bout des doigts revient sur la paume
    assert g["ordre_ok"] and g["tete_apres_cou"]
    assert g["num"] == [2, 2]                                                     # les numéros, éclairés et à l'ombre


def test_expressions_aux_instants_du_jeu(scene):
    L, o = scene
    for mode in ("2d", "3d"):
        for r in o[mode]:
            assert r["images"] > 50
            e = r["expr"]
            assert e["meme"]
            for c in e["coups"]:
                assert c["dou"] > 0.5 or c["genre"] == "lf", c                    # le coup reçu : la douleur
                if c["genre"] in ("3", "dunk", "contre"):
                    assert c["cri"] > 0.5, c                                     # le cri après un gros coup
            if e["ko"] is not None:
                assert e["ko"][0] == 1 and e["ko"][1] > 0.5                       # K.O. : douleur ; le vainqueur crie
    # la 2D et la 3D lisent la même règle
    assert [r["expr"] for r in o["2d"]] == [r["expr"] for r in o["3d"]]
