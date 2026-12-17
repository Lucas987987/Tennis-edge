"""Paquet 1062 (17/12/2026, Lucas : « une accroche dans la première seconde » et « une version au format X ») — la vidéo
foot « L'algo rejoue le match » (foot/video_foot.py, foot/video_foot_scene.html).

A. L'accroche : la règle écrite en tête du module (la première règle qui s'applique, déterministe), ≤ 45 caractères,
   jamais de %, de prix ni de mot de pari, les noms jamais coupés ni recolorés de travers.
B. Les textes publics : la question en tête du titre du Short (≤ 100) et du brouillon X (post ≤ 280), sinon l'ancien
   texte ; la légende Telegram de la version X.
C. Le passage : la verticale part comme avant (Shorts, Reels), la 4:5 part sur le Telegram privé juste avant le
   brouillon X ; un rendu qui ne rend qu'un chemin (l'ancien contrat) donne exactement les anciens envois.
D. La scène : deux dispositions (verticale inchangée, 4:5 1080×1350), window.images, la question mise en lignes sans
   couper un nom (essayé dans node avec une toile simulée). L'intro ne s'allonge que de 0,6 s.
Pas de réseau, pas de navigateur ; rien n'est écrit dans le dépôt (tmp_path). Sans yaml, PIL, sklearn ni scipy."""
import datetime as dt
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
for d in ("foot", "scripts", "basket"):
    if str(R / d) not in sys.path:
        sys.path.insert(0, str(R / d))
import video_foot as VF  # noqa: E402

PO = VF.PF.PO
INTERDITS = re.compile(r"(?<![\wÀ-ÿ])(co" + r"tes?|pa" + r"ri(er|ez|ons)?|mar" + r"ch[ée]s?|pin" + r"nacle|va" + r"lue|mi" + r"ses?|book" + r"makers?|b" + r"ets?)(?![\wÀ-ÿ])", re.I)
APM = dt.datetime(2026, 12, 20, 12, 0, tzinfo=dt.timezone.utc)


def M(dom, ext, q=(0.29, 0.26, 0.45), buts=(1.18, 1.62), div="F1", scores=((1, 1), (1, 2), (0, 1)), **p):
    m = {"id": f"{div}:2026-12-20:{dom}:{ext}", "div": div, "comp": VF.NOMS_COMP.get(div, div), "date": "2026-12-20", "heure": "20:45",
         "debut": "2026-12-20T19:45:00Z", "dom": dom, "ext": ext, "buts": list(buts), "p": dict(p),
         "scores": [list(s) for s in scores]}
    if q:
        m["p"]["1n2"] = dict(zip("1N2", q))
    return m


# ------------------------------------------------------------------ A. l'accroche
def test_regles_dans_l_ordre():
    cas = [
        (M("Lens", "Paris SG", **{"plus2.5": 0.53}), "outsider_domicile", "Lens peut-il faire tomber Paris SG ?"),
        (M("Bayern", "Dortmund", (0.5, 0.22, 0.28), (2.4, 1.5)), "festival", "Bayern – Dortmund : festival de buts ?"),
        (M("Lens", "Lyon", (0.3, 0.25, 0.45), **{"plus2.5": 0.66}), "festival", "Un festival de buts entre Lens et Lyon ?"),
        (M("Nantes", "Brest", (0.33, 0.36, 0.31), (0.9, 0.85)), "nul", "Nantes – Brest : et si personne ne gagnait ?"),
        (M("Paris SG", "Lorient", (0.72, 0.17, 0.11), (2.4, 0.6)), "gros_favori", "Lorient peut-il créer la surprise ?"),
        (M("Metz", "Caen", (0.41, 0.30, 0.29), (1.3, 1.0)), "favori_domicile", "Metz va-t-il tenir son rang ?"),
        (M("Lyon", "Nice", (0.36, 0.30, 0.34), (1.3, 1.1)), "serre", "Lyon – Nice : qui va craquer ?"),
        (M("Roma", "Lyon", None, (1.3, 1.1), **{"btts": 0.57}), "btts", "Roma et Lyon vont-ils tous deux marquer ?"),
        (M("Roma", "Lyon", None, (0.9, 0.8), **{"btts": 0.4}), "ferme", "Roma – Lyon : un match fermé ?"),
        (M("Roma", "Lyon", None, (1.7, 1.4)), "festival", "Un festival de buts entre Roma et Lyon ?"),
    ]
    for m, regle, texte in cas:
        a = VF.accroche(m)
        assert (a["regle"], a["texte"]) == (regle, texte), (m["id"], a)
        assert VF.accroche(dict(m)) == a                                          # déterministe


def test_seuils_exacts():
    # écart de 8 points pile : outsider à domicile ; juste en dessous : match serré
    assert VF.accroche(M("A", "B", (0.30, 0.32, 0.38), (1.2, 1.2)))["regle"] == "outsider_domicile"
    assert VF.accroche(M("A", "B", (0.31, 0.32, 0.37), (1.2, 1.2)))["regle"] == "serre"
    # gros favori à domicile dès 60 % ; plus de 2,5 buts à 62 % passe avant tout le reste
    assert VF.accroche(M("A", "B", (0.60, 0.22, 0.18), (1.2, 1.0)))["regle"] == "gros_favori"
    assert VF.accroche(M("A", "B", (0.60, 0.22, 0.18), (1.2, 1.0), **{"plus2.5": 0.62}))["regle"] == "festival"
    assert VF.accroche(M("A", "B", (0.60, 0.22, 0.18), (1.2, 1.0), **{"plus2.5": 0.6199}))["regle"] == "gros_favori"


def test_longueur_noms_et_garde_fou():
    longs = M("Club Atlético de Madrid Femenino B", "Borussia Mönchengladbach II", (0.2, 0.25, 0.55))
    a = VF.accroche(longs)
    assert a["texte"] == "L'exploit à domicile ?" and a["seg"] == [["L'exploit à domicile ?", None]]
    rng_noms = ["Lens", "Paris SG", "Nott'm Forest", "Bodø/Glimt", "FC København", "Real Madrid", "Man United", "Paris FC"]
    for i, d in enumerate(rng_noms):
        for e in rng_noms[i + 1:]:
            for q in ((0.2, 0.25, 0.55), (0.7, 0.18, 0.12), (0.45, 0.27, 0.28), (0.33, 0.36, 0.31), (0.35, 0.3, 0.35), None):
                for p in ({}, {"btts": 0.6}, {"plus2.5": 0.7}, {"btts": 0.3}):
                    a = VF.accroche(M(d, e, q, **p))
                    t = a["texte"]
                    assert len(t) <= VF.ACCROCHE_MAX and t.endswith("?") and not INTERDITS.search(t), t
                    assert not re.search(r"\d|%|€", t), t                            # ni %, ni chiffre, ni prix
                    assert "".join(s for s, _ in a["seg"]) == t
                    for s, c in a["seg"]:
                        assert c is None or s == (d, e)[c]                            # un nom entier, à la couleur de son équipe
    # « Paris FC » contient « Paris » ? Non, mais un nom peut en contenir un autre : le plus long gagne
    a = VF.accroche(M("Paris", "Paris FC", (0.3, 0.25, 0.45), (1.2, 1.2)))
    assert a["texte"] == "Paris peut-il faire tomber Paris FC ?" and ["Paris FC", 1] in a["seg"] and ["Paris", 0] in a["seg"]


def test_question_dans_le_scenario_et_le_garde_fou(monkeypatch):
    S = VF.scenario(M("Lens", "Paris SG", **{"plus2.5": 0.53, "btts": 0.55}))
    assert S["accroche"]["texte"] == "Lens peut-il faire tomber Paris SG ?" and S["decale_intro"] == VF.DECALE_INTRO
    assert S["accroche"]["texte"] in VF.textes(S)
    # une question qui contiendrait un mot interdit : rien n'est rendu
    monkeypatch.setattr(VF, "accroche", lambda m: {"texte": "Une mi" + "se ?", "regle": "x", "seg": [["Une mi" + "se ?", None]]})
    with pytest.raises(ValueError):
        VF.scenario(M("Lens", "Paris SG"))


def test_intro_courte_et_regles_1059_1060():
    assert abs(VF.INTRO - 3.2 - VF.ACCROCHE_EN_PLUS) < 1e-9 and VF.ACCROCHE_EN_PLUS <= 1.0
    m = M("Lens", "Paris SG", **{"plus2.5": 0.5312, "btts": 0.5521})
    S = VF.scenario(m)
    assert S["intro"] == VF.INTRO and S["duree"] <= 35                          # la règle 1059 (25–35 s) tient encore
    a, b, _ = VF.score_type(m)
    assert S["final"] == [a, b] == [1, 2]                                      # le match type ne change pas
    assert [(v["g"], v["e"]) for v in S["ev"]] == VF.minutes_buts(m["id"], a, b)
    assert S["pub"] == {"1": 29, "N": 26, "2": 45} and ["btts", "55 %"] in S["tuiles"]   # mêmes chiffres à la fin
    c = VF.scenario(M("Real Madrid", "Arsenal", div="CL"))
    assert c["rodage"] and VF.accroche(M("Real Madrid", "Arsenal", div="CL"))["texte"] == c["accroche"]["texte"]


# ------------------------------------------------------------------ B. textes publics
def test_titre_et_brouillon_x():
    m = M("Lens", "Paris SG", **{"plus2.5": 0.53, "btts": 0.55})
    T = VF.textes_publics(m, VF.scenario(m))
    assert T["titre"] == "Lens peut-il faire tomber Paris SG ? L'algo rejoue le match ⚽ #Shorts"
    assert T["x"].split("\n")[0] == "Lens peut-il faire tomber Paris SG ?" and T["x"].split("\n")[1] == "⚽ Lens – Paris SG · Ligue 1"
    post, rep = PO.scinder_x(T["x"])
    assert PO.longueur_x(post) <= 280 and "https://" not in post and "source=x" in rep
    assert T["description"].startswith("Lens peut-il faire tomber Paris SG ?\n")
    assert "version X (4:5)" in T["telegram_x"] and "Shorts" in T["telegram"] and "X," not in T["telegram"]
    assert VF.interdits(T) == [] and not any(INTERDITS.search(v) for v in T.values())
    # une question sans les deux noms : le titre garde l'affiche devant
    p = M("Paris SG", "Lorient", (0.72, 0.17, 0.11), (2.4, 0.6))
    assert VF.textes_publics(p, VF.scenario(p))["titre"] == "Paris SG – Lorient · Lorient peut-il créer la surprise ? ⚽ #Shorts"
    # des noms très longs, en coupe : titre ≤ 100, post ≤ 280 (phrase courte, ou l'ancien texte)
    for x in (M("Club Atlético de Madrid Femenino B", "Borussia Mönchengladbach II", (0.2, 0.25, 0.55), div="CL"),
              M("Wolverhampton Wanderers Football Club", "Brighton and Hove Albion Football Club", (0.33, 0.36, 0.31), div="E0")):
        T = VF.textes_publics(x, VF.scenario(x))
        assert len(T["titre"]) <= 100 and T["titre"].endswith("#Shorts")
        assert PO.longueur_x(PO.scinder_x(T["x"])[0]) <= 280 or T["x"].startswith("⚽ ")
        assert VF.interdits(T) == []


# ------------------------------------------------------------------ C. le passage
class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, **_):
        self.d[k] = v


def _envois(journal):
    def tg(chemin, legende):
        journal.append(("telegram", os.path.basename(chemin), legende))
        return True
    return {"telegram_video": tg, "telegram_texte": lambda t: journal.append(("brouillon", t)) or True,
            "youtube": lambda c: journal.append(("youtube", os.path.basename(c))) or "YT1",
            "instagram": lambda c, m, T: journal.append(("instagram", os.path.basename(c))),
            "environ": {"YT_CLIENT_ID": "a", "YT_CLIENT_SECRET": "b", "YT_REFRESH_TOKEN": "c"}}


def test_passage_deux_formats(tmp_path):
    m = M("Lens", "Paris SG", **{"plus2.5": 0.53, "btts": 0.55})
    doc = {"matchs": [m]}

    def deux(S, d):
        p = pathlib.Path(d)
        p.mkdir(parents=True, exist_ok=True)
        (p / (S["nom"] + ".mp4")).write_bytes(b"v")
        (p / (S["nom"] + "_x.mp4")).write_bytes(b"x")
        return {"vertical": str(p / (S["nom"] + ".mp4")), "x": str(p / (S["nom"] + "_x.mp4"))}

    def un(S, d):
        p = pathlib.Path(d)
        p.mkdir(parents=True, exist_ok=True)
        (p / (S["nom"] + ".mp4")).write_bytes(b"v")
        return str(p / (S["nom"] + ".mp4"))
    lignes, envoye = [], []
    kw = dict(journal=lignes.append, sortie=str(tmp_path / "v"))
    # le passage automatique : verticale, puis 4:5, puis le brouillon X ; YouTube et Instagram reçoivent la verticale
    assert VF.passage(str(tmp_path), Coffre(), doc, "", True, APM, rendre_fn=deux, envois=_envois(envoye), **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "telegram", "brouillon", "youtube", "instagram"]
    nom = VF.scenario(m)["nom"]
    assert envoye[0][1] == nom + ".mp4" and envoye[1][1] == nom + "_x.mp4" and "version X" in envoye[1][2]
    assert envoye[2][1].startswith("📝 Brouillon pour X (vidéo foot) — à poster avec la vidéo\n\nLens peut-il faire tomber Paris SG ?\n")
    assert envoye[3][1] == envoye[4][1] == nom + ".mp4"
    assert any("version X oui" in l for l in lignes) and not any("Brouillon" in l or "peut-il" in l for l in lignes)
    # l'ancien contrat (un seul chemin) : exactement les anciens envois
    envoye.clear()
    assert VF.passage(str(tmp_path), Coffre(), doc, m["id"], False, APM, rendre_fn=un, envois=_envois(envoye), **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "brouillon"]
    # la 4:5 annoncée mais absente du disque : la verticale part seule
    envoye.clear()
    assert VF.passage(str(tmp_path), Coffre(), doc, m["id"], False, APM, envois=_envois(envoye),
                      rendre_fn=lambda S, d: {"vertical": un(S, d), "x": str(tmp_path / "absent.mp4")}, **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "brouillon"]
    assert VF.chemins_rendus("a.mp4") == ("a.mp4", None) and VF.chemins_rendus({"vertical": "a", "x": "b"}) == ("a", "b")
    # essai : rien n'est envoyé
    envoye.clear()
    assert VF.passage(str(tmp_path), Coffre(), doc, m["id"], False, APM, essai=True, rendre_fn=deux, envois=_envois(envoye), **kw) == "essai"
    assert envoye == []


# ------------------------------------------------------------------ D. la scène
def test_scene_deux_dispositions():
    h = (R / "foot" / "video_foot_scene.html").read_text(encoding="utf-8")
    assert "window.images = (t" in h and "window.image = (t" in h and "cx.width = 1080; cx.height = 1350;" in h
    assert not INTERDITS.search(h) and not re.search(r"Math\.random|https?://|<img|\.png|\.svg|fetch\(", h, re.I)
    # la verticale garde ses hauteurs d'avant (bandeaux, étiquettes, intro, écran de fin)
    v = h[h.index("  v: {h: 1920"):h.index("  x: {h: 1350")]
    for x in ("bb: 1330", "bh: 420", "clip: 312", "ye: 1500", "yeh: 340", "volet: 1010", "n0: 720", "vs: 945", "n1: 1160", "rejoue: 1440",
              "sous: 1540", "tete: 150, comp: 212, mt: 286, ligne: 326, avant: 420, titre: 560, titreT: 124, pct: 790, pctT: 236, barre: 846, lab: 918",
              "y0: 994, gap: 24, fin: 36, pub: [40, 82], adr: 190, adrMax: 1690", "dyMonde: 0", "barre: 0"):
        assert x in v, x
    # la 4:5 : la barre finit au bas de l'image (1850 − 528 = 1322 < 1350), le bandeau du bas reste au-dessus de la barre
    x = h[h.index("  x: {h: 1350"):h.index("let LY = DISPO.v;")]
    assert "barre: -528" in x and "bb: 860" in x
    assert 860 + 246 < 1676 - 528                                               # bandeau (avec son ombre) < texte de la barre
    # le terrain est dessiné une fois et recopié (pas de second calcul du stade ni des joueurs)
    d = h[h.index("function dessine(t, avecX = false) {"):h.index("// ---------------------------------------------------------------- l'interface")]
    assert d.count("monde(") == 1 and "gx.drawImage(cv, 0, -DISPO.x.dy)" in d
    src = (R / "foot" / "video_foot.py").read_text(encoding="utf-8")
    assert '"-preset", "veryfast"' in src and "window.images(t)" in src


HARNAIS = r"""
import fs from 'node:fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
// une toile simulée : un caractère vaut 0,5 × la taille de la police (Barlow Condensed est étroite, c'est prudent)
const ctx = () => { const c = { font: '10px x', measureText(t) { const s = parseFloat(/(\d+)px/.exec(this.font)[1]); return { width: String(t).length * s * 0.5 }; } };
  return new Proxy(c, { get: (o, k) => (k in o ? o[k] : () => ({ addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } }); };
const toile = () => ({ width: 0, height: 0, getContext: ctx });
const env = { document: { getElementById: toile, createElement: toile }, window: {}, FontFace: function () {}, Path2D: function () {} };
const f = new Function(...Object.keys(env), js + `;return { set(s) { S = s; }, disposer, activer, haut: () => H, LY: () => LY };`);
const P = f(...Object.values(env));
const out = {};
for (const [cle, seg] of JSON.parse(process.argv[3])) {
  P.set({ accroche: { seg } });
  const [s, L] = P.disposer(980, 3, 176, 84);
  out[cle] = { s, L: L.map(l => l.map(j => j.map(p => p[0]).join(''))), cols: L.map(l => l.map(j => j.map(p => p[1]))) };
}
P.activer('x'); out.hx = P.haut(); out.barre = P.LY().barre; P.activer('v'); out.hv = P.haut();
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_question_en_lignes_sans_couper_un_nom(tmp_path):
    (tmp_path / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    cas = {k: VF.accroche(m)["seg"] for k, m in {
        "lens": M("Lens", "Paris SG"), "long": M("Nott'm Forest", "Brighton & Hove", (0.3, 0.25, 0.45)),
        "nul": M("Nantes", "Brest", (0.33, 0.36, 0.31), (0.9, 0.85))}.items()}
    r = subprocess.run(["node", str(tmp_path / "h.mjs"), str(R / "foot" / "video_foot_scene.html"), json.dumps(list(cas.items()))],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout)
    assert o["hx"] == 1350 and o["hv"] == 1920 and o["barre"] == -528
    assert o["lens"]["L"] == [["LENS", "PEUT-IL"], ["FAIRE", "TOMBER"], ["PARIS SG ?"]]       # « ? » collé au nom, le nom entier
    assert o["lens"]["cols"][2] == [[1, "q"]] and o["lens"]["cols"][0][0] == [0]
    for k in cas:
        assert 1 <= len(o[k]["L"]) <= 3 and o[k]["s"] >= 84
        assert all(len(" ".join(l)) * o[k]["s"] * 0.5 <= 980 + 1 for l in o[k]["L"])
    assert any("NOTT'M FOREST" in j for l in o["long"]["L"] for j in l)
