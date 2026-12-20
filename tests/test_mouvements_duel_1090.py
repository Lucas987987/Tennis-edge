# -*- coding: utf-8 -*-
"""Paquet 1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») — les MOUVEMENTS CAPTÉS du Duel :
scripts/mouvements_duel.py (convertit les .fbx Mixamo téléchargés par Lucas avec le lecteur de
scripts/mouvements_mixamo.py, importé) → algo/modeles/duel_mouvements.bin (fichier SÉPARÉ : joueurs3d.bin et le direct
tennis ne changent pas), lu par la scène WebGL du Duel (basket/video_duel_scene_gl.html).

Vérifié ici : le .bin se lit (en-tête, os du modèle, quaternions unitaires, taille < 1,5 Mo), les clips attendus y
sont, l'instant du CONTACT de chaque coup est dans le clip et c'est bien l'extension maximale de l'effecteur (recalculée
depuis les rotations) après un départ rapide ; les rebonds du dribble, les boucles refermées, les appuis ; AUCUN .fbx
dans le dépôt, aucun geste d'arme (« Stabbing » absent, refusé par le script) ; la licence écrite ; le script importe le
convertisseur de 326 (pas de copie) ; la scène gl branche le fichier (servi par le serveur local, checkout partiel du
workflow) ; dans node (HORLOGE FIXÉE) : les gestes captés jouent sur tout un duel, le coup arrive sur la cible à
l'instant de l'attaque, pieds au sol, le ballon du dribble touche le parquet aux instants où le son pose le rebond,
le K.O. allongé, la victoire ; sans le fichier, les gestes construits de 1089 restent. Si les .fbx de Lucas sont sur
la machine (MIXAMO_DUEL, sinon /tmp/fbx_duel), la conversion est refaite dans tmp_path et comparée au fichier du dépôt.
Fichiers dans tmp_path, aucun fichier du dépôt écrit, pas de réseau, pas de yaml/PIL/sklearn/scipy."""
import http.client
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
sys.path.insert(0, os.path.join(R, "scripts"))
sys.path.insert(0, os.path.join(R, "basket"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mouvements_duel as MD  # noqa: E402
import mouvements_mixamo as MM  # noqa: E402
import video_duel as V  # noqa: E402
import test_video_duel_gl_1089 as T89  # noqa: E402  (codes des scènes, harnais node à horloge fixée)
import test_video_duel_1086 as T86  # noqa: E402  (le match dense fabriqué)

BIN = os.path.join(R, "algo", "modeles", "duel_mouvements.bin")
BIN3D = os.path.join(R, "algo", "modeles", "joueurs3d.bin")
NODE = shutil.which("node")
ATTENDUS = {"DU_Garde", "DU_Sautille", "DU_Direct", "DU_Jab", "DU_Droit", "DU_Coude", "DU_Coude2", "DU_PiedFace", "DU_PiedCirc",
            "DU_Croissant", "DU_Genou", "DU_Dribble", "DU_Pivot", "DU_Vrille", "DU_Contre", "DU_Recu", "DU_Sonne", "DU_Chute"}
# 1095 (20/12/2026) : les neuf nouvelles animations de Lucas ajoutent onze clips (coups reçus et leurs miroirs, chutes,
# relevé, esquives : test_video_duel_1095) — la liste attendue s'agrandit d'autant (adaptation justifiée)
ATTENDUS |= {"DU_Tete", "DU_TeteM", "DU_Ventre", "DU_VentreM", "DU_Tombe", "DU_Projete", "DU_Releve", "DU_EsqDroite", "DU_EsqGauche",
             "DU_EsqArriere", "DU_Plonge"}
COUPS = ("DU_Direct", "DU_Jab", "DU_Droit", "DU_Coude", "DU_Coude2", "DU_PiedFace", "DU_PiedCirc", "DU_Croissant", "DU_Genou", "DU_Vrille")


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    def refus(*a, **k):
        raise OSError("réseau interdit pendant les tests")
    monkeypatch.setattr(urllib.request, "urlopen", refus)


@pytest.fixture(scope="module")
def duel():
    return MD.lire(BIN)


def positions(Q, T):
    """positions des os (repère du corps, mètres), translation au sol comprise — comme le script."""
    O, Wt0, Pt0, _ = MM.cible_repos(BIN3D)
    c = {"O": O, "Wt0": Wt0, "Pt0": Pt0, "Q": Q, "T": T}
    P = np.array([MM.pose_monde(c, f) for f in range(len(Q))])
    P[:, :, 0] += T[:, None, 0]
    P[:, :, 2] += T[:, None, 2]
    return P, O["noms"]


# ------------------------------------------------------------------ 1. le fichier
def test_fichier_lisible_et_clips_attendus(duel):
    J, C = duel
    b = open(BIN, "rb").read()
    assert b[:4] == b"TEJD" and J["version"] == 1 and J["fps"] == 30
    assert len(b) < 1.5e6                                                   # quantifié : bien sous 1,5 Mo
    O = MM.cible_repos(BIN3D)[0]
    assert J["os"] == O["noms"] and len(J["os"]) == 23                     # les os du modèle, dans le même ordre
    assert set(J["clips"]) == ATTENDUS
    for nom, c in J["clips"].items():
        Q, T = C[nom]
        assert Q.shape == (c["nf"], 23, 4) and T.shape == (c["nf"], 3)
        assert abs(c["dur"] - (c["nf"] - 1) / 30) < 1e-3 and c["nf"] >= 10
        assert np.abs(np.linalg.norm(Q, axis=2) - 1).max() < 2e-3, nom    # quaternions unitaires (int16)
        assert np.isfinite(T).all() and np.abs(T).max() < 3.0
        assert c["source"] in MD.FICHIERS and c["genre"] in MD.GENRES      # 1095 : + « releve », « esquive »
        for s in ("l", "r"):                                               # les appuis : des phases ordonnées dans le clip
            ph = c["appuis"][s]
            assert all(0 <= a <= b_ <= c["dur"] + 1e-6 for a, b_ in ph) and all(p[1] < q[0] for p, q in zip(ph, ph[1:]))
    assert "Mixamo" in J["licence"] and "non distribués" in J["licence"]
    # les boucles de garde sont refermées (la dernière image rejoint la première)
    for nom in ("DU_Garde", "DU_Sautille"):
        Q = C[nom][0]
        assert J["clips"][nom]["boucle"] and np.abs(np.abs(np.sum(Q[0] * Q[-1], axis=1)) - 1).max() < 0.02, nom


def test_contact_detecte_dans_le_clip(duel):
    J, C = duel
    for nom in COUPS + ("DU_Contre", "DU_Recu", "DU_Sonne", "DU_Chute"):
        c = J["clips"][nom]
        assert 0 < c["contact"] < c["dur"], nom
    for nom in COUPS:                                                       # l'extension maximale vers l'avant
        c = J["clips"][nom]
        Q, T = C[nom]
        P, noms = positions(Q, T)
        k = noms.index(c["effecteur"])
        z = P[:, k, 2]
        fc = c["contact"] * 30
        f = int(round(fc))
        lo, hi = max(1, f - 6), min(len(z) - 2, f + 6)
        assert z[f] >= z[lo:hi + 1].max() - 0.01, nom                       # le maximum local (± 0,2 s)
        assert abs(f - (lo + int(np.argmax(z[lo:hi + 1])))) <= 1, nom
        v = np.gradient(z) * 30
        assert v[max(0, f - 9):f + 1].max() > 1.5, nom                      # après un départ rapide
        assert abs(v[f]) < 0.6 * v[max(0, f - 9):f + 1].max(), nom          # la vitesse avant s'annule au contact
        assert np.allclose(P[f, k], c["cible"], atol=0.03), nom             # l'effecteur noté au contact
    # le contre : la main la plus haute ; la chute : le bassin arrive en bas
    Q, T = C["DU_Contre"]
    P, noms = positions(Q, T)
    f = int(round(J["clips"]["DU_Contre"]["contact"] * 30))
    hmax = P[:, [noms.index("hand_l"), noms.index("hand_r")], 1].max(axis=1)
    assert hmax[f] >= hmax.max() - 0.03
    Q, T = C["DU_Chute"]
    P, noms = positions(Q, T)
    f = int(round(J["clips"]["DU_Chute"]["contact"] * 30))
    y = P[:, noms.index("pelvis"), 1]
    assert y[f] < y[0] - 0.5 and y[f:].max() < y[0] - 0.4                  # au sol, et il y reste


def test_dribble_rebonds_et_accord_avec_le_son(duel):
    J, _ = duel
    c = J["clips"]["DU_Dribble"]
    assert len(c["sol"]) >= 2 and len(c["lacher"]) == len(c["sol"]) == len(c["reprise"])
    for l, s, r in zip(c["lacher"], c["sol"], c["reprise"]):
        assert 0 <= l < s < r <= c["dur"]
    # le son pose les rebonds aux instants du clip, et la scène joue les mêmes tranches (mêmes constantes)
    assert tuple(round(x, 4) for x in c["sol"][:2]) == V.SOL_DRIBBLE_1090
    code = T89.CODEGL
    # 1092 : les durées du 3 points (TIR3_G de la scène = TIR3_1092 du son ; avant : des fractions, TIR3_1090)
    m = re.search(r"const TIR3_G = (\{[^\n]*?\});", code)
    assert m, "TIR3_G"
    T3g = json.loads(re.sub(r"(\w+):", r'"\1":', m.group(1)))
    assert T3g == {k: (list(v) if isinstance(v, tuple) else v) for k, v in V.TIR3_1092.items()}
    assert "const NOIRE_G = 60 / " + str(V.BPM_1095) + ";" in code         # 1095 : le tempo de la nouvelle musique


def test_aucun_fbx_et_aucune_arme():
    trouves = []
    for d, sous, fs in os.walk(R):
        sous[:] = [x for x in sous if x not in (".git", "node_modules")]
        trouves += [os.path.join(d, f) for f in fs if f.lower().endswith(".fbx") or "stabbing" in f.lower()]
    assert trouves == []                                                    # aucun fichier Mixamo d'origine dans le dépôt
    assert "Stabbing" not in MD.FICHIERS and all(s[0] != "Stabbing" for s in MD.SEGMENTS.values())
    assert "stab" in MD.REFUSES and "couteau" in MD.REFUSES
    J = json.loads(open(BIN, "rb").read()[8:8 + int.from_bytes(open(BIN, "rb").read()[4:8], "little")])
    assert all("stab" not in c["source"].lower() for c in J["clips"].values())
    lic = open(os.path.join(R, "algo", "modeles", "LICENCE.txt"), encoding="utf-8").read()
    assert "1090" in lic and "duel_mouvements.bin" in lic and "Mixamo" in lic and "pas distribués" in lic
    src = open(os.path.join(R, "scripts", "mouvements_duel.py"), encoding="utf-8").read()
    assert "import mouvements_mixamo as MM" in src and "Kaydara" not in src and "def euler_xyz" not in src   # importé, pas copié
    assert "1090" in src


def test_le_script_refuse_une_arme(tmp_path):
    vus = []
    (tmp_path / "Stabbing.fbx").write_bytes(b"x")
    with pytest.raises(FileNotFoundError):                                 # les vrais fichiers manquent ici : il s'arrête
        MD.convertir_tout(str(tmp_path), BIN3D, journal=vus.append)
    assert any("refusé" in v and "Stabbing" in v for v in vus)


def test_scene_et_workflow_branchent_le_fichier():
    code = T89.CODEGL
    assert "fetch('../algo/modeles/duel_mouvements.bin'" in code and "function lireDuelG(" in code and "1090" in code
    for nom in set(re.findall(r"'(DU_[A-Za-z0-9]+)'", code)):
        assert nom in ATTENDUS, nom
    sparse = re.search(r"sparse-checkout: \|\n((?:\s+/.*\n)+)", T89.WF).group(1)
    assert "/algo/modeles/duel_mouvements.bin" in sparse and "/algo/modeles/joueurs3d.bin" in sparse
    import video_basket as VB
    srv = VB.servir(R)
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=20)
        c.request("GET", "/algo/modeles/duel_mouvements.bin")
        r = c.getresponse()
        corps = r.read()
        assert r.status == 200 and corps[:4] == b"TEJD" and len(corps) == os.path.getsize(BIN)
    finally:
        srv.shutdown()


def test_reconversion_si_les_fbx_sont_la(tmp_path):
    src = os.environ.get("MIXAMO_DUEL", "/tmp/fbx_duel")
    if not all(os.path.isfile(os.path.join(src, f + ".fbx")) for f in MD.FICHIERS):
        pytest.skip("fichiers Mixamo absents (ils ne sont jamais dans le dépôt)")
    out = tmp_path / "d.bin"
    noms, bassin, clips = MD.convertir_tout(src, BIN3D, journal=lambda *_: None)
    MD.ecrire(noms, bassin, clips, str(out))
    assert out.read_bytes() == open(BIN, "rb").read()                      # le fichier du dépôt est bien celui du script


# ------------------------------------------------------------------ 2. la scène gl dans node (horloge fixée)
SORTIE = r"""
const out = R(`(() => {
  const O = MODG.os, kp = O.k.pelvis, o = {pret: DUEL_G.pret};
  const monde = (J, k) => scG(versMondeG(J.place, J.F.X[k]), 1 / KG);
  let fini = true, ortho = 0, piedsMin = 9, images = 0;
  for (let i = 0; i < Math.round(S.duree * 30); i += 3) {
    const t = i / 30, ts = tempsScene(t), J = posesDeG(t, ts)(ts.T);
    for (const j of J) {
      for (const R_ of j.F.R) { const c = [0, 3, 6].map(a => [R_[a], R_[a + 1], R_[a + 2]]);
        ortho = Math.max(ortho, Math.abs(dotG(c[0], c[1])), Math.abs(dotG(c[1], c[2])), Math.abs(dotG(c[0], c[2])), ...c.map(v => Math.abs(lenG(v) - 1))); }
      for (const x of j.F.X) if (!x.every(Number.isFinite)) fini = false;
      if (t < S.ko && (j.F2.haut || 0) < 1) for (const n of ['foot_l', 'foot_r']) piedsMin = Math.min(piedsMin, monde(j, O.k[n])[1]);
      images++;
    }
  }
  Object.assign(o, {fini, ortho, piedsMin, images});
  const t1 = S.rounds[0].t_combat + 0.4, a1 = posesDeG(t1, tempsScene(t1))(t1), a2 = posesDeG(t1, tempsScene(t1))(t1);
  o.deterministe = JSON.stringify(a1.map(j => j.F.X)) === JSON.stringify(a2.map(j => j.F.X));
  // chaque panier à 2 points : le geste capté, l'effecteur sur la cible À L'INSTANT de l'attaque, les pieds au sol
  // (1093 : sauf le super tir, qui n'a pas de coup capté : c'est le ballon d'énergie qui touche, test 1093)
  o.coups = [];
  S.attaques.forEach((a, i) => {
    if (a.genre !== '2' || a.super) return;
    const p = planG(i), J = posesDeG(a.t, tempsScene(a.t))(a.t), k = a.qui, d = 1 - k;
    const bout = monde(J[k], O.k[p.eff]), vise = scG(pointAdvG(J[d], p.vise), 1 / KG);
    const avant = posesDeG(a.t - 0.5 * p.pre, tempsScene(a.t))(a.t - 0.5 * p.pre);
    o.coups.push({nom: p.nom, eff: p.eff, ecart: lenG(sbG(bout, vise)), s: p.cale.s(a.t), contact: MODG.clips[p.nom].contact,
                  pieds: ['foot_l', 'foot_r'].map(n => monde(J[k], O.k[n])[1]), yaw: J[k].yaw,
                  approche: Math.abs(J[k].F2.x + (J[k].dx || 0) - J[d].F2.x) / KG, tete0: monde(avant[d], O.k.Head)});
  });
  // le coup reçu : la tête du défenseur part en arrière juste après le direct / jab / droit
  o.recus = [];
  S.attaques.forEach((a, i) => {
    if (a.genre !== '2' || a.super || planG(i).recu !== 'DU_Recu') return;
    const d = 1 - a.qui, x0 = a.t - 0.01, x1 = a.t + 0.08;
    const J0 = posesDeG(x0, tempsScene(x0))(x0)[d], J1 = posesDeG(x1, tempsScene(x1))(x1)[d];
    const rel = J => sbG(monde(J, O.k.Head), monde(J, O.k.pelvis));
    o.recus.push((rel(J1)[0] - rel(J0)[0]) * (a.qui === 0 ? 1 : -1));   // vers l'arrière (loin de l'attaquant) : > 0
  });
  // le dribble des bandeaux : le ballon au parquet sur les temps de la musique (r.t0 + NOIRE_G, + 2 NOIRE_G…)
  o.rebonds = [];
  // 1092 : jusqu'au début du premier 3 points du quart s'il prend la fin du bandeau (même borne que le son)
  const debutG = r => Math.min(r.t_combat, ...S.attaques.filter(a => a.t >= r.t_combat - 1e-6 && a.t0 < r.t_combat && a.t0 >= r.t0).map(a => a.t0));
  for (const r of S.rounds) for (let t = r.t0 + NOIRE_G; t < debutG(r) - 0.12; t += NOIRE_G) {
    const J = posesDeG(t, tempsScene(t))(t), qui = J.findIndex(j => j.ballon === 'local');
    const yb = qui >= 0 ? J[qui].ballonM[1] / KG : 9;
    const avant = posesDeG(t - 0.12, tempsScene(t - 0.12))(t - 0.12).find(j => j.ballon === 'local');
    o.rebonds.push({t, yb, yAvant: avant ? avant.ballonM[1] / KG : 9});
  }
  // le 3 points : le ballon dans la main juste avant le lâcher
  o.ballons = [];
  S.attaques.forEach(a => { if (a.genre !== '3') return; const {vol} = tempsAtt(a), x = a.t - vol - 0.03;
    const J = posesDeG(x, tempsScene(x))(x)[a.qui];
    o.ballons.push(J.ballonM ? lenG(sbG(scG(J.ballonM, 1 / KG), monde(J, O.k.hand_r))) : 99); });
  // le K.O. : le perdant allongé (balayé, Sweep_Fall), le gagnant bras levés (1089)
  // 1097 : avec le finish, la victoire captée vient après le combo et la projection (S.finish.victoire)
  const tk = S.finish ? Math.min(S.carte - 0.05, S.finish.victoire + 0.8) : S.ko + 2.5, K = posesDeG(tk, tempsScene(tk))(tempsScene(tk).T);
  o.ko = K.map(j => ({bassin: monde(j, kp)[1], mains: Math.max(monde(j, O.k.hand_l)[1], monde(j, O.k.hand_r)[1]), tete: monde(j, O.k.Head)[1]}));
  o.gagnant = S.gagnant;
  // la garde captée (Boxing) : pieds au sol, mains hautes
  const tg = S.rounds[1].t_combat - 0.01 > S.rounds[0].t1 ? S.rounds[0].t0 - 0.5 : 1.0, G = posesDeG(tg, tempsScene(tg))(tg);
  o.garde = G.map(j => ({pieds: ['foot_l', 'foot_r'].map(n => monde(j, O.k[n])[1]), mains: ['hand_l', 'hand_r'].map(n => monde(j, O.k[n])[1]), tete: monde(j, O.k.Head)[1]}));
  // un fichier au mauvais squelette est refusé
  try { lireDuelG(__buf2, {noms: O.noms.slice(1)}); o.refus = false; } catch (e) { o.refus = true; }
  return o; })()`);
console.log(JSON.stringify(out));
"""


def harnais():
    h = T89.HARNAIS
    h = h.replace("const [, , f2d, f3d, fgl, fS, fbin] = process.argv;", "const [, , f2d, f3d, fgl, fS, fbin, fduel] = process.argv;")
    h = h.replace("ctx.__S = JSON.parse",
                  "if (fduel) { const b2 = fs.readFileSync(fduel); ctx.__buf2 = b2.buffer.slice(b2.byteOffset, b2.byteOffset + b2.length); }\nctx.__S = JSON.parse")
    h = h.replace("MODG = lireModeleG(__buf);`);", "MODG = lireModeleG(__buf); if (typeof __buf2 !== 'undefined') brancherDuelG(lireDuelG(__buf2, MODG.os));`);")
    assert "fduel" in h and "brancherDuelG" in h and "FIXE" in h                 # l'horloge reste fixée
    return h[:h.index("const out = R(")] + SORTIE


@pytest.fixture(scope="module")
def moteur(tmp_path_factory):
    if NODE is None:
        pytest.skip("node absent")
    d = tmp_path_factory.mktemp("gl1090")
    S = dict(T86.dense(), format="vertical", taille=[1080, 1920])
    (d / "S.json").write_text(json.dumps(S), encoding="utf-8")
    (d / "c2d.js").write_text(T89.CODE2D, encoding="utf-8")
    (d / "c3d.js").write_text(T89.CODE3D, encoding="utf-8")
    (d / "cgl.js").write_text(T89.CODEGL, encoding="utf-8")
    (d / "h.mjs").write_text(harnais(), encoding="utf-8")
    r = subprocess.run([NODE, str(d / "h.mjs"), str(d / "c2d.js"), str(d / "c3d.js"), str(d / "cgl.js"), str(d / "S.json"), BIN3D, BIN],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return S, json.loads(r.stdout.strip().splitlines()[-1])


def test_scene_gestes_captes_sur_tout_le_duel(moteur):
    S, o = moteur
    assert o["pret"] and o["refus"]
    assert o["fini"] and o["ortho"] < 1e-3 and o["deterministe"]
    assert o["images"] >= 2 * int(S["duree"] * 30 / 3)
    assert o["piedsMin"] > -0.05                                            # jamais sous le parquet
    for g in o["garde"]:
        assert all(0.0 < y < 0.2 for y in g["pieds"]), g                   # garde captée : pieds au sol
        assert all(g["tete"] - 0.45 < y < g["tete"] + 0.1 for y in g["mains"]), g


def test_scene_le_coup_touche_a_l_instant_de_l_attaque(moteur):
    _, o = moteur
    assert o["coups"] and len({c["nom"] for c in o["coups"]}) >= 3        # des variantes captées
    for c in o["coups"]:
        assert abs(c["s"] - c["contact"]) < 1e-6, c                        # le contact du clip tombe sur l'instant du coup
        assert c["ecart"] < (0.2 if c["eff"].startswith("hand") else 0.35), c   # il touche la tête / le torse
        assert all(-0.03 < y < 0.25 for y in c["pieds"]) or c["eff"].startswith(("foot", "calf")), c
        assert 0.3 < c["approche"] < 1.6, c                                # distance réglée (ni collés, ni loin)
    assert all(r > 0.0 for r in o["recus"]) and o["recus"], o["recus"]     # la tête part en arrière


def test_scene_dribble_et_ballon(moteur):
    _, o = moteur
    assert o["rebonds"]
    for r in o["rebonds"]:
        assert r["yb"] < 0.2, r                                            # le ballon au parquet à l'instant du rebond
        assert r["yAvant"] > r["yb"] + 0.15, r                             # et il descendait
    assert o["ballons"] and all(e < 0.3 for e in o["ballons"]), o["ballons"]


def test_scene_ko_balaye_et_victoire(moteur):
    _, o = moteur
    g = o["gagnant"]
    for k, j in enumerate(o["ko"]):
        if g is None or k != g:
            assert j["bassin"] < 0.4, j
        else:
            assert j["mains"] > j["tete"], j
