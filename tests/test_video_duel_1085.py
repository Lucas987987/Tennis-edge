# -*- coding: utf-8 -*-
"""Paquet 1085 (19/12/2026, Lucas : « Il faut améliorer les personnages, qu'ils soient plus humains. ») — la vidéo duel
(basket/video_duel_scene.html) dessine deux ATHLÈTES HUMAINS STYLISÉS animés par un squelette articulé, tirés d'un seul
gabarit générique (seules les couleurs d'équipe, le numéro et le nom changent).

Le test 1084 garde la règle, le montage, les textes, le workflow, le bouton et le worker. Ici : la scène elle-même, sans
navigateur : son script tourne dans node (module vm) avec un faux canevas et une HORLOGE FIXÉE ; on vérifie le squelette
(longueurs des os conservées, pieds au sol, genoux vers l'avant), les gestes (le direct touche le menton, le tir lance le
ballon, le dunk décolle, le K.O. finit au sol, le vainqueur lève le bras), le gabarit unique et le rendu de toutes les
images sans erreur. Aucun réseau, fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de yaml/PIL/sklearn/scipy."""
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
import test_video_duel_1084 as T84  # noqa: E402  (le jeu par jeu fabriqué du test 1084)

NODE = shutil.which("node")
PAGE = os.path.join(R, "basket", "video_duel_scene.html")
SCENE = open(PAGE, encoding="utf-8").read()
CODE = SCENE[SCENE.index("<script>") + len("<script>"):SCENE.rindex("</script>")]


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


def corps(nom):
    """Le texte d'une fonction de la scène (jusqu'à la fonction suivante)."""
    i = CODE.index(f"function {nom}(")
    j = CODE.find("\nfunction ", i + 10)
    return CODE[i:j if j > 0 else len(CODE)]


# ------------------------------------------------------------------ 1. le code : plus de robots, un gabarit humain
def test_athletes_a_la_place_des_robots():
    for vieux in ("function combattant(", "function gant(", "function botte(", "visière", "visiere", "casque"):
        assert vieux not in CODE, vieux
    for f in ("function athlete(", "function squelette(", "function ik2(", "function cel(", "function brasDessin(",
              "function jambeDessin(", "function chaussure(", "function shortTube(", "function balle(", "function poses(",
              "function scenePosesKO("):
        assert f in CODE, f
    for p in ("garde", "gardeBas", "arme", "direct", "crochet", "pied", "pichenette", "tir0", "tir1", "accroupi", "saut",
              "frappe", "contre1", "touche", "ecrase", "danger", "agenou", "couche", "victoire"):
        assert re.search(r"\n  %s:\s+pose\(" % p, CODE), p
    assert "1085" in SCENE and "1085" in open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()


def test_un_seul_gabarit_generique():
    # le dessin d'un athlète ne lit ni le nom, ni l'équipe, ni les stats : seulement ses couleurs et son numéro
    a = corps("athlete") + corps("couleursAthlete")
    for interdit in ("S.noms", "S.equipes", "S.stats", "S.points", "noms_complets", "S.id"):
        assert interdit not in a, interdit
    assert a.count("S.couleurs[k]") == 1 and a.count("S.numeros[k]") == 1
    # une seule teinte de peau, la même pour les deux, écrite en dur (jamais tirée du joueur)
    assert len(re.findall(r"const peau = '#[0-9A-Fa-f]{6}'", CODE)) == 1
    # aucun logo, aucune image, aucune police ou ressource externe ; aucun tirage au sort
    low = re.sub(r"(?<!:)//[^\n]*", "", CODE).lower()                              # le code, sans les commentaires
    for mot in ("<img", "drawimage(img", "http://", "https://", "logo", "swoosh", "math.random") + V.INTERDITS_OEUVRES:
        assert mot not in low, mot


# ------------------------------------------------------------------ 2. la scène dans node (faux canevas, horloge fixée)
HARNAIS = r"""
import fs from 'node:fs';
import vm from 'node:vm';
// horloge FIXÉE (19/12/2026, 12 h à Paris) : le test ne dépend pas de l'heure à laquelle il tourne
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const [, , fCode, fS] = process.argv;
const code = fs.readFileSync(fCode, 'utf8'), S0 = JSON.parse(fs.readFileSync(fS, 'utf8'));
let n = {clip: 0, fill: 0, stroke: 0, texte: 0};
function contexte() {                           // un faux contexte 2D : tout est accepté, rien n'est dessiné
  const etat = {};
  return new Proxy(etat, {
    get(o, k) {
      if (k in o) return o[k];
      if (k === 'measureText') return t => ({width: String(t).length * 10});
      if (k === 'createLinearGradient' || k === 'createRadialGradient') return () => ({addColorStop() {}});
      if (k === 'clip') return () => { n.clip++; };
      if (k === 'fill' || k === 'fillRect') return () => { n.fill++; };
      if (k === 'stroke') return () => { n.stroke++; };
      if (k === 'fillText' || k === 'strokeText') return () => { n.texte++; };
      return () => {};
    },
    set(o, k, v) { o[k] = v; return true; },
  });
}
function canevas() { const c = {width: 1080, height: 1920, getContext: () => contexte(), toDataURL: () => 'data:image/jpeg;base64,'}; return c; }
class Path2D { moveTo() {} lineTo() {} quadraticCurveTo() {} closePath() {} arc() {} ellipse() {} rect() {} }
class FontFace { constructor() {} load() { return Promise.resolve(this); } }
const ctx = {console, Math, JSON, Promise, Object, Array, String, Number, Date: globalThis.Date, Path2D, FontFace,
             document: {getElementById: () => canevas(), createElement: () => canevas(), fonts: {add() {}}}};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(code, ctx);
const sortie = {};
for (const fm of ['vertical', 'x']) {
  const taille = fm === 'x' ? [1080, 1350] : [1080, 1920];
  await ctx.charger(Object.assign({}, S0, {format: fm, taille}));
  ctx.S0 = S0;
  sortie[fm] = vm.runInContext(`(() => {
    const r = {};
    const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
    const E = (k, F) => { const J = squelette(F.P, F.cible || null), dir = k === 0 ? 1 : -1;
      const X = p => [F.x + p[0] * L.E * dir, L.sol - (F.haut || 0) - p[1] * L.E]; return {J, X}; };
    // les os gardent leur longueur, les pieds au sol, les genoux vers l'avant, dans toutes les poses debout
    r.os = []; r.sol = {}; r.genou = {};
    for (const nom in POSES) {
      const J = squelette(POSES[nom], null);
      r.os.push(Math.abs(dist(J.hA, J.geA) - LG.cuisse), Math.abs(dist(J.geA, J.chA) - LG.tibia), Math.abs(dist(J.hB, J.geB) - LG.cuisse),
                Math.abs(dist(J.geB, J.chB) - LG.tibia), Math.abs(dist(J.A.ep, J.A.c) - LG.bras), Math.abs(dist(J.A.c, J.A.m) - LG.avant),
                Math.abs(dist(J.B.ep, J.B.c) - LG.bras), Math.abs(dist(J.B.c, J.B.m) - LG.avant));
      r.sol[nom] = [J.chA[1] - LG.cheville - POSES[nom].fAy, J.chB[1] - LG.cheville - POSES[nom].fBy];
      const cr = (h, g_, c) => (c[0] - h[0]) * (g_[1] - h[1]) - (c[1] - h[1]) * (g_[0] - h[0]);
      r.genou[nom] = [cr(J.hA, J.geA, J.chA), cr(J.hB, J.geB, J.chB)];
    }
    // les gestes du vrai jeu par jeu
    r.gestes = [];
    S.attaques.forEach((a, i) => {
      const k = a.qui, d = 1 - k, PS = poses(a.t + 1e-4, a.t + 1e-4), at = E(k, PS[k]), df = E(d, PS[d]);
      const o = {i, genre: a.genre, variante: a.genre === '2' ? variante(i) : null};
      if (o.variante === 'direct') { const PS0 = poses(a.t - 1e-4, a.t - 1e-4), A = E(k, PS0[k]), D = E(d, PS0[d]); o.poing_menton = dist(A.X(A.J.A.m), D.X(D.J.tete)) / L.E; }
      if (a.genre === '3') { const {vol} = tempsAtt(a), F = poses(a.t - vol - 0.02, a.t)[k]; o.ballon_en_main = F.ballon; o.en_lair = F.haut > 0;
        o.apres = poses(a.t - vol + 0.02, a.t)[k].ballon; }
      if (a.genre === 'dunk') { const {pre} = tempsAtt(a); o.haut_max = Math.max(...[0.5, 0.6, 0.7, 0.8].map(u => poses(a.t - pre + pre * u, a.t)[k].haut)) / L.E;
        o.ballon = poses(a.t - pre * 0.5, a.t)[k].ballon; }
      if (a.genre === 'contre') { o.victime_ballon = poses(a.t - 0.02, a.t)[d].ballon; o.main_haute = at.X(at.J.A.m)[1] < at.X(at.J.tete)[1]; }
      const apres = poses(a.t + 0.05, a.t + 0.05)[d].P;
      o.recul = apres.pen < 0 && apres.tete < 0;                                  // tête et buste partent en arrière
      o.ecrase = apres.hy < 280;                                                  // sous le dunk : écrasé, genoux pliés
      o.flash = PS[d].flash;
      r.gestes.push(o);
    });
    // le K.O. : le perdant au sol, le vainqueur bras levé ; les deux restent à l'image
    // 1097 : le K.O. 2D d'avant attend le coup final du finish (koDecal : le décalage du coup du K.O.)
    const fin = scenePosesKO(S.ko + koDecal() + 2.6), g_ = S.gagnant, p_ = 1 - g_;
    const P = E(p_, fin[p_]), G = E(g_, fin[g_]);
    r.ko_bassin = fin[p_].P.hy; r.ko_tete_y = P.X(P.J.tete)[1]; r.sol_y = L.sol;
    r.vainqueur_main_y = G.X(G.J.A.m)[1]; r.vainqueur_tete_y = G.X(G.J.tete)[1];
    r.ko_x = [P.X(P.J.tete)[0], P.X(P.J.chA)[0], G.X(G.J.chA)[0]]; r.W = W;
    const mi = scenePosesKO(S.ko + koDecal() + 1.05)[p_].P; r.genou_a_terre = [mi.hy, mi.fBy];
    // le même gabarit : seules les couleurs d'équipe changent
    const c0 = couleursAthlete(0, 0), c1 = couleursAthlete(1, 0);
    r.peau = [c0.peau, c1.peau]; r.cheveux = [c0.cheveux, c1.cheveux]; r.maillot = [c0.maillot[0], c1.maillot[0]];
    // déterminisme : la même image deux fois
    r.meme = JSON.stringify(poses(12.34, 12.34)) === JSON.stringify(poses(12.34, 12.34));
    return r; })()`, ctx);
  // toutes les images (une tous les dixièmes de seconde) se dessinent sans erreur, athlètes compris
  n = {clip: 0, fill: 0, stroke: 0, texte: 0};
  let images = 0;
  for (let t = 0; t < S0.duree; t += 0.1) { ctx.image(t); images++; }
  sortie[fm].images = images; sortie[fm].n = n;
}
console.log(JSON.stringify(sortie));
"""


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("duel1085")
    f = d / "resume.json"
    f.write_text(json.dumps(T84.resume_espn()), encoding="utf-8")
    m, S = V.preparer([{}, {"matchs": [T84.match()]}], {"N": T84.suivi()}, "", pbp=str(f), reseau=False)
    (d / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (d / "scene.js").write_text(CODE, encoding="utf-8")
    (d / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "scene.js"), str(d / "S.json")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    return S, json.loads(r.stdout.strip().splitlines()[-1])


def test_squelette_humain(scene):
    S, o = scene
    for fm in ("vertical", "x"):
        r = o[fm]
        assert max(r["os"]) < 0.01                                                    # aucun membre étiré ou tordu
        for nom, (a, b) in r["sol"].items():
            if nom != "couche":
                assert abs(a) < 0.5 and abs(b) < 0.5, nom                            # le pied est où la pose le pose
        assert all(abs(v) < 0.5 for v in r["sol"]["garde"])                           # en garde : les deux pieds au sol
        for nom, (a, b) in r["genou"].items():
            assert a >= -1e-6 and b >= -1e-6, nom                                     # genoux pliés vers l'avant
        assert r["meme"]


def test_gestes_du_jeu_par_jeu(scene):
    S, o = scene
    G = o["vertical"]["gestes"]
    assert [x["genre"] for x in G] == [a["genre"] for a in S["attaques"]]
    for x in G:
        assert x["flash"] > 0.9, x                                                  # le touché : l'éclair
        assert x["ecrase"] if x["genre"] == "dunk" else x["recul"], x                # écrasé (dunk) ou tête et buste en arrière
        if x["variante"] == "direct":
            assert x["poing_menton"] < 70, x                                          # le poing arrive au menton
        if x["genre"] == "3":
            assert x["ballon_en_main"] == "A" and x["en_lair"] and x["apres"] is None, x   # tir en suspension, le ballon part
        if x["genre"] == "dunk":
            assert x["haut_max"] > 250 and x["ballon"] == "deux", x                   # saut, ballon au-dessus de la tête
        if x["genre"] == "contre":
            assert x["victime_ballon"] == "A" and x["main_haute"], x                  # il armait un tir ; bras levé
    # les trois variantes du panier à 2 points sont présentes dans ce match (direct, crochet, coup de pied)
    assert {x["variante"] for x in G if x["genre"] == "2"} <= {"direct", "crochet", "pied"}


def test_ko_et_celebration(scene):
    S, o = scene
    for fm in ("vertical", "x"):
        r = o[fm]
        assert r["genou_a_terre"][0] < 200                                           # d'abord un genou à terre
        assert r["ko_bassin"] < 60 and r["sol_y"] - r["ko_tete_y"] < 120             # puis au sol
        assert r["vainqueur_main_y"] < r["vainqueur_tete_y"] - 100                    # le bras levé du vainqueur
        assert all(0 < x < r["W"] for x in r["ko_x"])                                 # les deux restent à l'image
        assert r["ko_x"][1] < r["ko_x"][2]                                            # sans se marcher dessus


def test_meme_gabarit_couleurs_d_equipe(scene):
    S, o = scene
    r = o["vertical"]
    # (le liseré prend la lumière du projecteur de son équipe ; la base et l'ombre sont les mêmes)
    assert r["peau"][0][:2] == r["peau"][1][:2] and r["cheveux"][0][:2] == r["cheveux"][1][:2]
    assert r["maillot"][0] != r["maillot"][1]


def test_toutes_les_images_se_dessinent(scene):
    S, o = scene
    for fm in ("vertical", "x"):
        r = o[fm]
        assert r["images"] >= int(S["duree"] * 10)
        assert r["n"]["clip"] > 40 * r["images"]                                    # l'ombrage des athlètes à chaque image
        assert r["n"]["texte"] > r["images"]
