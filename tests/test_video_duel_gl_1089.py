# -*- coding: utf-8 -*-
"""Paquet 1089 (19/12/2026, Lucas : « Pour la 3D, est-ce que tu peux passer par quelque chose d'indépendant au lieu de
le construire, comme on avait fait pour le tennis ? ») — le MODE WEBGL de la vidéo duel (basket/video_duel.py
--rendu gl, scène basket/video_duel_scene_gl.html) : le moteur 3D du direct tennis (G3D) et ses vrais modèles riggés
(algo/modeles/joueurs3d.bin, Quaternius CC0) avec leurs mouvements captés.

Vérifié ici, sans réseau : la table PAGES et les arguments de lancement de Chromium (SwiftShader pour gl SEULEMENT, la
2D et la 3D canvas gardent exactement leur page et leur lancement), --rendu gl dans le script complet et la version
courte, le workflow (rendu gl, variable DUEL_RENDU, checkout partiel complet, le serveur local sert bien le fichier des
modèles), le contrat S.* identique à la 2D, le fichier des modèles (squelette de 23 os cohérent, mouvements utilisés
présents) ; dans node (HORLOGE FIXÉE) le moteur de poses de la page tourne sur tout le duel : squelette du repos
retrouvé, rotations orthonormées, pieds au sol en garde, le direct atteint le menton, le perdant est allongé au K.O.
et le gagnant lève les bras, ballon dans la main au tir. Si Chromium et Playwright sont là : une image rendue en WebGL2
(facultatif, comme tests/test_direct_3d_webgl.py). Fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de
yaml/PIL/sklearn/scipy."""
import asyncio
import http.client
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import types
import urllib.request

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.join(R, "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_duel as V  # noqa: E402
import video_duel_court as VC  # noqa: E402
import test_video_duel_1084 as T84  # noqa: E402  (le petit match fabriqué du test 1084)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué du test 1086)

NODE = shutil.which("node")
P2D = os.path.join(R, "basket", "video_duel_scene.html")
P3D = os.path.join(R, "basket", "video_duel_scene3d.html")
PGL = os.path.join(R, "basket", "video_duel_scene_gl.html")
BIN = os.path.join(R, "algo", "modeles", "joueurs3d.bin")
SCENE2D = open(P2D, encoding="utf-8").read()
SCENE3D = open(P3D, encoding="utf-8").read()
SCENEGL = open(PGL, encoding="utf-8").read()
CODE2D = SCENE2D[SCENE2D.index("<script>") + len("<script>"):SCENE2D.rindex("</script>")]
_D = SCENE3D.index('<script id="scene3d" type="text/plain">')
CODE3D = SCENE3D[SCENE3D.index(">", _D) + 1:SCENE3D.index("</script>", _D)]
BLOCS_GL = re.findall(r'<script id="scenegl\d?" type="text/plain">(.*?)</script>', SCENEGL, re.S)
CODEGL = "\n".join(BLOCS_GL)
WF = open(os.path.join(R, ".github", "workflows", "basket_duel.yml"), encoding="utf-8").read()
SWIFTSHADER = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


# ------------------------------------------------------------------ 1. PAGES et arguments de lancement
def test_pages_et_arguments_de_lancement():
    assert V.PAGES == {"2d": "basket/video_duel_scene.html", "3d": "basket/video_duel_scene3d.html", "gl": "basket/video_duel_scene_gl.html"}
    for pg in V.PAGES.values():
        assert os.path.isfile(os.path.join(R, pg)), pg
    # SwiftShader pour la scène WebGL, exactement comme la vidéo tennis du jour (scripts/video_simulation.py)
    assert V.NAV_ARGS_GL == SWIFTSHADER
    sim = open(os.path.join(R, "scripts", "video_simulation.py"), encoding="utf-8").read()
    assert "NAV_ARGS = " + repr(SWIFTSHADER) in sim
    assert V.args_navigateur(V.PAGES["gl"]) == SWIFTSHADER
    # la 2D et la 3D canvas : le lancement d'avant, inchangé
    assert V.args_navigateur(V.PAGES["2d"]) == ["--disable-gpu"] and V.args_navigateur(V.PAGES["3d"]) == ["--disable-gpu"]
    assert V.args_navigateur(V.PAGES["gl"]) is not V.NAV_ARGS_GL                 # une copie (jamais modifiée en place)


class _Faux:
    """Un faux Playwright asynchrone : retient les arguments de lancement, rend une image PNG minuscule."""
    def __init__(self, vus):
        self.vus = vus

    def __call__(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    @property
    def chromium(self):
        return self

    async def launch(self, args=None, **k):
        self.vus.append(list(args or []))
        return self

    async def new_context(self, **k):
        return self

    async def new_page(self):
        return self

    def on(self, *a):
        pass

    async def goto(self, url):
        self.vus.append(url)

    async def wait_for_function(self, *a, **k):
        return True

    async def evaluate(self, code, *a):
        if "window.image" in code or "couverture" in code:
            import base64
            return "data:image/png;base64," + base64.b64encode(T86.png(4, 6)).decode()
        return 38.0

    async def close(self):
        pass


def _faux_playwright(monkeypatch, vus):
    mod = types.ModuleType("playwright.async_api")
    mod.async_playwright = _Faux(vus)
    monkeypatch.setitem(sys.modules, "playwright", types.ModuleType("playwright"))
    monkeypatch.setitem(sys.modules, "playwright.async_api", mod)
    import video_basket as VB

    class Srv:
        server_address = ("127.0.0.1", 9)

        def shutdown(self):
            pass
    monkeypatch.setattr(VB, "servir", lambda racine: Srv())
    monkeypatch.setattr(VB, "ffmpeg_bin", lambda: "ffmpeg")


def test_lancement_du_navigateur_selon_le_rendu(tmp_path, monkeypatch):
    vus = []
    _faux_playwright(monkeypatch, vus)
    S = dict(T86.dense(), format="vertical", taille=[1080, 1920])
    for rendu, attendu in (("2d", ["--disable-gpu"]), ("3d", ["--disable-gpu"]), ("gl", SWIFTSHADER)):
        vus.clear()
        assert V.rendre(S, str(tmp_path / rendu), "d", apercu=[1.0], son=False, page=V.PAGES[rendu]) is None
        assert vus[0] == attendu and vus[1].endswith("/" + V.PAGES[rendu]), (rendu, vus)
        assert os.path.isfile(tmp_path / rendu / "d_01.00.png")
        # la version courte : même lancement que la vidéo complète, page par page
        vus.clear()
        assert asyncio.run(VC._rendre_plans_async(S, "http://127.0.0.1:9/" + V.PAGES[rendu], str(tmp_path / "c"), [], 1, print, V.PAGES[rendu])) == []
        assert vus[0] == attendu, (rendu, vus)


def test_rendu_gl_dans_le_script_et_la_version_courte(tmp_path, monkeypatch):
    m = T84.match(pts_don=14, pts_ball=9)
    (tmp_path / "nba.json").write_text(json.dumps({"matchs": [m]}), encoding="utf-8")
    (tmp_path / "nba_suivi.json").write_text(json.dumps(T84.suivi()), encoding="utf-8")
    (tmp_path / "resume.json").write_text(json.dumps(T84.resume_espn()), encoding="utf-8")
    vus, courts = [], []
    monkeypatch.setattr(V, "rendre", lambda S, sortie, nom, apercu=None, son=True, **k: vus.append((nom, k.get("page"), json.dumps(S, sort_keys=True))) or None)
    monkeypatch.setattr(VC, "rendre_court", lambda S, sortie, nom, son=True, **k: courts.append((nom, k.get("page"))) or (_ for _ in ()).throw(SystemExit(0)))
    base = ["--nba", str(tmp_path / "nba.json"), "--source", str(tmp_path / "x.json"), "--suivi-nba", str(tmp_path / "nba_suivi.json"),
            "--suivi", str(tmp_path / "y.json"), "--pbp", str(tmp_path / "resume.json"), "--hors-ligne"]
    rendus = {}
    for opt in (["--rendu", "2d"], ["--rendu", "3d"], ["--rendu", "gl"]):
        vus.clear()
        assert V.main(base + ["--sortie", str(tmp_path / opt[1])] + opt) == 0
        rendus[opt[1]] = list(vus)
    mid = T84.MID
    assert [(n, p) for n, p, _ in rendus["gl"]] == [(f"duel_{mid}", "basket/video_duel_scene_gl.html"), (f"duel_{mid}_x", "basket/video_duel_scene_gl.html")]
    assert [(n, p) for n, p, _ in rendus["2d"]] == [(f"duel_{mid}", "basket/video_duel_scene.html"), (f"duel_{mid}_x", "basket/video_duel_scene.html")]
    assert [(n, p) for n, p, _ in rendus["3d"]] == [(f"duel_{mid}", "basket/video_duel_scene3d.html"), (f"duel_{mid}_x", "basket/video_duel_scene3d.html")]
    # exactement le même scénario pour les trois scènes
    assert [s for _, _, s in rendus["gl"]] == [s for _, _, s in rendus["2d"]] == [s for _, _, s in rendus["3d"]]
    # la version courte en gl : la page gl
    with pytest.raises(SystemExit):
        V.main(base + ["--sortie", str(tmp_path / "c"), "--rendu", "gl", "--court-seul"])
    assert courts == [(f"duel_{mid}_court", "basket/video_duel_scene_gl.html")]


# ------------------------------------------------------------------ 2. le workflow ; le serveur local sert le modèle
def test_workflow_rendu_gl_et_checkout_partiel():
    for ligne in WF.splitlines():
        mm = re.match(r"\s*(?:-\s+)?name:\s*(.*?)(?:\s+#.*)?$", ligne)
        if mm:
            assert ": " not in mm.group(1), ligne
    # 1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») : entrée vide et variable DUEL_RENDU absente → gl (le
    # nouveau défaut demandé) ; 2d et 3d restent acceptées telles quelles, une valeur inconnue retombe sur gl
    assert 'case "$RENDU" in 2d|3d|gl) ;; *) RENDU=gl ;; esac' in WF
    assert "RENDU: ${{ inputs.rendu || vars.DUEL_RENDU || 'gl' }}" in WF
    assert re.search(r"rendu:\n\s+description: \"[^\"]*\bgl\b", WF)
    sparse = re.search(r"sparse-checkout: \|\n((?:\s+/.*\n)+)", WF).group(1)
    chemins = [x.strip().lstrip("/") for x in sparse.splitlines() if x.strip()]
    # la scène gl lit à l'exécution la scène 2D, la scène 3D canvas, le fichier des modèles et les polices
    for f in ("basket/video_duel_scene_gl.html", "basket/video_duel_scene.html", "basket/video_duel_scene3d.html",
              "algo/modeles/joueurs3d.bin", "algo/polices/", "basket/video_duel.py", "basket/video_duel_court.py", "basket/video_basket.py"):
        assert f in chemins, f
    for f in chemins:
        assert os.path.exists(os.path.join(R, f)), f
    for f in re.findall(r"""fetch\('([^']+)'""", SCENEGL + CODEGL):
        cible = os.path.normpath(os.path.join("basket", f))
        assert any(cible == c.rstrip("/") or cible.startswith(c) for c in chemins), cible
    assert "upload-artifact" not in WF and "GITHUB_OUTPUT" not in WF and "git push" not in WF


def test_le_serveur_local_sert_le_fichier_des_modeles():
    import video_basket as VB
    srv = VB.servir(R)
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=20)
        c.request("GET", "/algo/modeles/joueurs3d.bin")
        r = c.getresponse()
        corps = r.read()
        assert r.status == 200 and corps[:4] == b"TEJ3" and len(corps) == os.path.getsize(BIN)
        c.request("GET", "/basket/video_duel_scene_gl.html")
        r = c.getresponse()
        assert r.status == 200 and b"scenegl" in r.read()
    finally:
        srv.shutdown()


# ------------------------------------------------------------------ 3. le contrat de la page ; la 2D et la 3D inchangées
def test_meme_contrat_et_pages_inchangees():
    # 1097 (20/12/2026, Lucas : « Il faut améliorer le K.O. de la fin. ») — adaptation justifiée : un troisième bloc,
    # scenegl3 (le finish : combo, ralenti, gel, projection, caméra, effets d'impact), lu comme les deux autres
    assert len(BLOCS_GL) == 3
    # comme la 3D canvas : le code 2D lu tel quel, puis le code 3D canvas (caméra, arène, effets), puis le WebGL
    assert "fetch('video_duel_scene.html'" in SCENEGL and "fetch('video_duel_scene3d.html'" in SCENEGL
    assert "'<' + '/script>'" in SCENEGL
    assert "fetch('../algo/modeles/joueurs3d.bin'" in CODEGL
    for f in ("window.charger = ", "window.image = ", "window.couverture = "):
        assert f in CODEGL and f in CODE2D, f
    champs = lambda code: set(re.findall(r"\bS\.([a-z_]+)", code))      # noqa: E731
    # 1092 (19/12/2026, Lucas : « Fais tout pour améliorer les choses. ») : S.arene (thème de l'arène) n'est lu que par
    # la scène gl (le décor WebGL) ; la 2D et la 3D canvas n'en ont pas besoin
    # 1094 (19/12/2026, Lucas : « que les joueurs tombent au sol ou esquivent des coups ») : S.reculs et S.esquives (le
    # recul, les chutes, les esquives) ne sont lus que par la scène gl (la 2D et la 3D canvas restent inchangées)
    # 1095 (20/12/2026) : S.impacts (classe et hit-stop de chaque coup, video_duel.impacts_1095) n'est lu que par la scène gl
    # 1096 (20/12/2026, Lucas : « prendre leurs distances ») — adaptation justifiée : S.neutre et S.tourne (le jeu neutre,
    # video_duel.neutre_1096) ne sont lus que par la scène gl
    assert champs(CODEGL) - {"arene", "reculs", "esquives", "impacts", "neutre", "tourne"} <= champs(CODE2D), champs(CODEGL) - champs(CODE2D)
    decl = lambda code: set(re.findall(r"^(?:const|let|function|async function|class)\s+([A-Za-z_$][\w$]*)", code, re.M))   # noqa: E731
    assert not (decl(CODEGL) & decl(CODE2D)), decl(CODEGL) & decl(CODE2D)
    assert not (decl(CODEGL) & decl(CODE3D)), decl(CODEGL) & decl(CODE3D)
    # les HUD, textes, bandeaux, fiche et fin : ceux de la 2D, appelés tels quels ; la caméra : celle de la 3D canvas
    for f in ("hud(", "intro(t)", "bandeauRound(t)", "bandeauFinRound(t)", "sousTitre(t)", "sceneKO(t)", "carte(t)", "fin(t)",
              "pied(", "annonces(t)", "camera3(t, ts)", "effets3(", "contenuJumbo3(t)", "faireArene3()"):
        assert f in CODEGL, f
    # les vrais modèles du tennis : peau sur la carte graphique, mouvements captés, mains repliées (copiés de G3D)
    for f in ("function lireModeleG(", "function corrigerMainsG(", "function clipQG(", "function poseCapteeG(", "function fkG(",
              "function ik2G(", "uniform mat4 uOs[24]", "texture(uSM", "#version 300 es", "'MX_Victoire'", "'MX_Poing'", "'MX_Joie'",
              "'MX_Saut'", "'MX_Abattu'", "'MX_Decu'", "'MX_Idle'"):
        assert f in CODEGL, f
    # rien d'une œuvre existante, aucune image ni lien extérieur, aucun logo, rien au hasard, aucun %
    low = re.sub(r"(?<!:)//[^\n]*", "", CODEGL).lower()
    for mot in ("<img", "http://", "https://", "logo", "math.random", "three.js") + V.INTERDITS_OEUVRES:
        assert mot not in low, mot
    assert not re.search(r"\d\s*%", re.sub(r"<!--.*?-->", "", SCENEGL, flags=re.S))
    assert "1089" in SCENEGL and "1089" in open(os.path.join(R, "basket", "video_duel.py"), encoding="utf-8").read()
    # la 2D et la 3D canvas ne savent rien du mode WebGL
    for code in (SCENE2D, SCENE3D):
        assert "1089" not in code and "scene_gl" not in code and "getContext('webgl" not in code
    # le moteur du tennis n'est pas touché : la page ne l'appelle pas, elle en copie le code
    sans_commentaires = re.sub(r"(?<!:)//[^\n]*", "", CODEGL)
    assert "index.html" not in sans_commentaires and "G3D." not in sans_commentaires


# ------------------------------------------------------------------ 4. le fichier des modèles et le squelette
def _lire_bin():
    b = open(BIN, "rb").read()
    assert b[:4] == b"TEJ3"
    n = struct.unpack("<I", b[4:8])[0]
    return b, json.loads(b[8:8 + n]), 8 + n


def test_fichier_des_modeles_et_squelette():
    b, J, B = _lire_bin()
    O = J["os"]
    assert len(O["noms"]) == 23 and len(O["parents"]) == 23 and len(O["t"]) == 23 and len(O["q"]) == 23
    for k, p in enumerate(O["parents"]):
        assert (k == 0 and p == -1) or 0 <= p < k, (k, p)                       # un arbre, parents avant enfants
    for q in O["q"]:
        assert abs(sum(x * x for x in q) - 1) < 1e-3                            # rotations de repos unitaires
    assert B + O["ibm"] + 23 * 64 <= len(b)
    # tous les os, mouvements, coiffures et textures que la page demande existent dans le fichier
    for nom in set(re.findall(r"OSG\('([a-z_0-9A-Z]+)'\)", CODEGL)) | set(re.findall(r"OSG\('([a-z]+)_' \+ s\)", CODEGL)):
        assert nom in O["noms"] or any(n.startswith(nom + "_") for n in O["noms"]), nom
    for nom in set(re.findall(r"'((?:MX_[A-Za-z]+)|(?:[A-Z][a-z]+_Loop))'", CODEGL)):
        assert nom in J["clips"], nom
        c = J["clips"][nom]
        assert B + c["q"] + c["nf"] * 23 * 8 <= len(b) and B + c["t"] + c["nf"] * 12 <= len(b)
    assert "ras" in J["cheveux"] and "sourcils_H" in J["cheveux"] and "H" in J["corps"]
    for im in ("peau_H_fonce", "yeux", "cheveux1"):
        assert im in J["images"]
    assert "CC0" in J["licence"]
    lic = open(os.path.join(R, "algo", "modeles", "LICENCE.txt"), encoding="utf-8").read()
    assert "1089" in lic and "duel" in lic.lower()                              # l'usage nouveau est écrit


# ------------------------------------------------------------------ 5. le moteur de poses dans node
HARNAIS = r"""
import fs from 'node:fs';
import vm from 'node:vm';
// horloge FIXÉE (19/12/2026, 12 h à Paris) : le test ne dépend pas de l'heure à laquelle il tourne
const _Date = Date, FIXE = _Date.parse('2026-12-19T11:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const [, , f2d, f3d, fgl, fS, fbin] = process.argv;
function contexte(cv) {
  const o = {canvas: cv, measureText: t => ({width: String(t).length * 10}), createLinearGradient: () => ({addColorStop() {}}),
             createRadialGradient: () => ({addColorStop() {}}), getImageData: (x, y, w, h) => ({data: new Uint8ClampedArray(w * h * 4)})};
  return new Proxy(o, {get(t, k) { return k in t ? t[k] : () => {}; }, set(t, k, v) { t[k] = v; return true; }});
}
function canevas() { const c = {width: 1080, height: 1920, toDataURL: () => 'data:image/png;base64,'}; const k = contexte(c); c.getContext = () => k; return c; }
class Path2D { moveTo() {} lineTo() {} quadraticCurveTo() {} closePath() {} arc() {} ellipse() {} rect() {} }
class FontFace { constructor() {} load() { return Promise.resolve(this); } }
const ctx = {console, TextDecoder, Path2D, FontFace, Date: globalThis.Date,
             document: {getElementById: () => canevas(), createElement: () => canevas(), fonts: {add() {}}, querySelectorAll: () => []}};
ctx.window = ctx;
vm.createContext(ctx);
for (const f of [f2d, f3d, fgl]) vm.runInContext(fs.readFileSync(f, 'utf8'), ctx);
const b = fs.readFileSync(fbin);
ctx.__buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.length);
ctx.__S = JSON.parse(fs.readFileSync(fS, 'utf8'));
const R = code => vm.runInContext(code, ctx);
R(`S = __S; [W, H] = S.taille; miseEnPage(); series(); volumes3(); MODG = lireModeleG(__buf);`);
const out = R(`(() => {
  const O = MODG.os, kp = O.k.pelvis, o = {};
  // 1. le squelette : la cinématique directe du repos retrouve les positions de repos du fichier
  const F0 = fkG({L: O.repos.slice(), bassin: O.rp[kp], corps: null});
  o.repos = Math.max(...F0.X.map((x, k) => lenG(sbG(x, O.rp[k]))));
  // 2. tout le duel, image par image (toutes les 5 images) : nombres finis, rotations orthonormées, déterministe
  let fini = true, ortho = 0, piedsMin = 9, piedsMax = -9, bassinMin = 9, os = 0;
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  for (let i = 0; i < Math.round(S.duree * 30); i += 5) {
    const t = i / 30, ts = tempsScene(t), J = posesDeG(t, ts)(ts.T);
    for (const j of J) {
      for (const R_ of j.F.R) { const c = [0, 3, 6].map(a => [R_[a], R_[a + 1], R_[a + 2]]);
        ortho = Math.max(ortho, Math.abs(dotG(c[0], c[1])), Math.abs(dotG(c[1], c[2])), Math.abs(dotG(c[0], c[2])), ...c.map(v => Math.abs(lenG(v) - 1))); }
      for (const x of j.F.X) if (!x.every(Number.isFinite)) fini = false;
      if (t < S.ko && (j.F2.haut || 0) < 1) { for (const n of ['foot_l', 'foot_r']) { const y = monde(j, O.k[n])[1]; piedsMin = Math.min(piedsMin, y); }
        bassinMin = Math.min(bassinMin, monde(j, kp)[1]); }
      const pz = peauG(j); if (!(pz instanceof Float32Array) || pz.length !== 384 || !Array.from(pz).every(Number.isFinite)) fini = false;
      os++;
    }
  }
  o.fini = fini; o.ortho = ortho; o.piedsMin = piedsMin; o.bassinMin = bassinMin; o.images = os;
  const t1 = S.rounds[0].t0 + 0.3, a1 = posesDeG(t1, tempsScene(t1))(t1), a2 = posesDeG(t1, tempsScene(t1))(t1);
  o.deterministe = JSON.stringify(a1.map(j => j.F.X)) === JSON.stringify(a2.map(j => j.F.X));
  // 3. en garde (aucune action) : pieds au sol, bassin à hauteur d'homme, mains devant le visage
  const tg = S.rounds[0].t0 + 0.2, G = posesDeG(tg, tempsScene(tg))(tg);
  o.garde = G.map(j => ({pieds: ['foot_l', 'foot_r'].map(n => monde(j, O.k[n])[1]), bassin: monde(j, kp)[1],
                         mains: ['hand_l', 'hand_r'].map(n => monde(j, O.k[n])[1]), tete: monde(j, O.k.Head)[1]}));
  // 4. le direct atteint le menton ; le coup de pied atteint le torse
  o.coups = [];
  S.attaques.forEach((a, i) => {
    const v = a.variante || (a.genre === '2' ? variante(i) : null);
    if (a.genre !== '2' || (v !== 'direct' && v !== 'pied')) return;
    const J = posesDeG(a.t, tempsScene(a.t))(a.t), k = a.qui, d = 1 - k;
    const bout = v === 'direct' ? monde(J[k], O.k.hand_l) : monde(J[k], O.k.foot_r);
    const vise = scG(v === 'direct' ? pointAdvG(J[d], 'tete') : pointAdvG(J[d], 'torse'), 1 / KG);
    o.coups.push({v, ecart: lenG(sbG(bout, vise))});
  });
  // 5. le tir à 3 points : le ballon dans la main avant le lâcher
  o.ballons = [];
  S.attaques.forEach(a => { if (a.genre !== '3') return; const {vol} = tempsAtt(a), rel = a.t - vol, x = rel - 0.03;
    const J = posesDeG(x, tempsScene(x))(x)[a.qui], m = monde(J, O.k.hand_r);
    o.ballons.push(J.ballonM ? lenG(sbG(scG(J.ballonM, 1 / KG), m)) : 99); });
  // 6. le K.O. : le perdant allongé au sol, le gagnant bras levés (victoire captée)
  const tk = S.ko + 2.5, K = posesDeG(tk, tempsScene(tk))(tempsScene(tk).T);
  o.ko = K.map(j => ({bassin: monde(j, kp)[1], mains: Math.max(monde(j, O.k.hand_l)[1], monde(j, O.k.hand_r)[1]), tete: monde(j, O.k.Head)[1]}));
  o.gagnant = S.gagnant;
  return o; })()`);
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def moteur(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("gl1089")
    S = dict(T86.dense(), format="vertical", taille=[1080, 1920])
    (d / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (d / "c2d.js").write_text(CODE2D, encoding="utf-8")
    (d / "c3d.js").write_text(CODE3D, encoding="utf-8")
    (d / "cgl.js").write_text(CODEGL, encoding="utf-8")
    (d / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "c2d.js"), str(d / "c3d.js"), str(d / "cgl.js"), str(d / "S.json"), BIN],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return S, json.loads(r.stdout.strip().splitlines()[-1])


def test_moteur_squelette_coherent(moteur):
    S, o = moteur
    assert o["repos"] < 1e-4                                   # le squelette du fichier, retrouvé par la cinématique directe
    assert o["fini"] and o["ortho"] < 1e-4 and o["deterministe"]
    assert o["images"] >= 2 * int(S["duree"] * 30 / 5)
    assert -0.05 < o["piedsMin"] and o["bassinMin"] > 0.45      # jamais sous le parquet ; même accroupi, le bassin reste haut


def test_moteur_garde(moteur):
    _, o = moteur
    for g in o["garde"]:
        assert all(0.0 < y < 0.16 for y in g["pieds"]), g      # pieds au sol (chevilles)
        assert 0.80 < g["bassin"] < 0.98, g                     # genoux fléchis
        assert all(g["tete"] - 0.35 < y < g["tete"] + 0.05 for y in g["mains"]), g   # mains devant le visage


def test_moteur_coups_et_ballon(moteur):
    _, o = moteur
    assert o["coups"], "le match dense a des directs et des coups de pied"
    for c in o["coups"]:
        assert c["ecart"] < (0.25 if c["v"] == "direct" else 0.35), c
    assert o["ballons"] and all(e < 0.25 for e in o["ballons"]), o["ballons"]


def test_moteur_ko(moteur):
    S, o = moteur
    g = o["gagnant"]
    for k, j in enumerate(o["ko"]):
        if g is None or k != g:
            assert j["bassin"] < 0.4, j                            # allongé sur le parquet
        else:
            assert j["mains"] > j["tete"], j                       # bras au ciel (victoire captée)


# ------------------------------------------------------------------ 6. facultatif : une image en WebGL2 dans Chromium
RENDU = r"""
import json, sys, base64, struct, zlib
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
import video_basket as VB
from playwright.sync_api import sync_playwright
S = json.load(open(sys.argv[3], encoding='utf-8'))
srv = VB.servir(sys.argv[4])
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=json.loads(sys.argv[5]))
        pg = b.new_page(viewport={'width': S['taille'][0], 'height': S['taille'][1]})
        err = []
        pg.on('pageerror', lambda e: err.append(str(e)))
        pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/basket/video_duel_scene_gl.html')
        pg.wait_for_function('window.charger !== undefined', timeout=60000)
        d = pg.evaluate('s => window.charger(s)', S)
        img = pg.evaluate("t => window.image(t, 'image/png')", S['rounds'][0]['t0'] + 1.0)
        info = pg.evaluate('() => ({gl: !!GLG, pret: ETATG.pret, w: cv.width, h: cv.height, os: MODG.os.noms.length})')
        brut = base64.b64decode(img.split(',', 1)[1])
        b.close()
finally:
    srv.shutdown()
print(json.dumps({'erreurs': err, 'duree': d, 'info': info, 'taille': [int.from_bytes(brut[16:20], 'big'), int.from_bytes(brut[20:24], 'big')], 'octets': len(brut)}))
"""


def test_image_webgl_facultative(tmp_path):
    try:
        import playwright  # noqa: F401
    except ImportError:
        pytest.skip("playwright absent")
    S = dict(T86.dense(), format="x", taille=[1080, 1350])
    (tmp_path / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (tmp_path / "r.py").write_text(RENDU, encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, str(tmp_path / "r.py"), os.path.join(R, "basket"), os.path.join(R, "scripts"), str(tmp_path / "S.json"), R,
                            json.dumps(V.args_navigateur(V.PAGES["gl"]))], capture_output=True, text=True, timeout=240,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except subprocess.TimeoutExpired:
        pytest.skip("navigateur trop lent")
    if r.returncode != 0:
        if "WebGL2 indisponible" in r.stderr:
            pytest.skip("WebGL 2 indisponible dans ce navigateur")
        pytest.skip("navigateur indisponible : " + r.stderr[-200:])
    o = json.loads(r.stdout.strip().splitlines()[-1])
    assert o["erreurs"] == []
    assert o["info"] == {"gl": True, "pret": True, "w": 1080, "h": 1350, "os": 23}
    assert o["taille"] == [1080, 1350] and o["octets"] > 200000           # une vraie image (pas un aplat)
    assert abs(o["duree"] - S["duree"]) < 1e-6
