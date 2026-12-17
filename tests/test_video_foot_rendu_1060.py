"""Paquet 1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo » puis « Reprend pour finir ») — le rendu de la vidéo
foot « L'algo rejoue le match » (foot/video_foot.py, foot/video_foot_scene.html).

A. Le film calculé par le script (22 joueurs, ballon, caméra) : déterministe, fidèle au match type (minutes et équipes des
   buts inchangées), une vraie action avant chaque but (passes puis frappe), le ballon qui franchit la ligne entre les
   poteaux à l'instant du but, le gardien qui plonge du mauvais côté, des tirs sans but qui ne changent pas le score,
   une caméra douce (zoom borné, sans à-coup hors des volets).
B. L'écran de fin : exactement les valeurs du document (la cause de « 1,1 – 1,5 » et « 31 % » : les chiffres comptaient
   depuis 0, une image prise pendant le compte montrait d'autres nombres ; les tuiles n'affichent plus que la valeur
   publiée), arrondi des buts prévus identique à la page foot (toFixed).
C. La scène : aucun mot interdit (même dans le code), aucun logo, rien de tiré au sort, pas de réseau.
Pas de réseau, pas de navigateur ; rien n'est écrit dans le dépôt. Sans yaml, PIL, sklearn ni scipy."""
import math
import pathlib
import random
import re
import sys

R = pathlib.Path(__file__).resolve().parent.parent
for d in ("foot", "scripts", "basket"):
    if str(R / d) not in sys.path:
        sys.path.insert(0, str(R / d))
import video_foot as VF  # noqa: E402

INTERDITS = re.compile(r"(?<![\wÀ-ÿ])(co" + r"tes?|pa" + r"ri(er|ez)?|mar" + r"ch[ée]s?|pin" + r"nacle|va" + r"lue|mi" + r"ses?|book" + r"makers?|b" + r"ets?)(?![\wÀ-ÿ])", re.I)


def lens_psg():
    return {"id": "F1:2026-12-20:Lens:Paris SG", "div": "F1", "comp": "Ligue 1", "date": "2026-12-20", "heure": "20:45",
            "debut": "2026-12-20T19:45:00Z", "dom": "Lens", "ext": "Paris SG", "buts": [1.18, 1.62],
            "p": {"1n2": {"1": 0.2903, "N": 0.2611, "2": 0.4486}, "plus2.5": 0.5312, "btts": 0.5521},
            "scores": [[1, 1, 0.1182], [1, 2, 0.0931], [0, 1, 0.0884]]}


def matchs(n=12):
    """Des matchs fabriqués (graine fixe), de 0 à beaucoup de buts."""
    rng = random.Random(1060)
    out = [lens_psg()]
    for k in range(n):
        a, b = rng.uniform(0.5, 2.8), rng.uniform(0.4, 2.3)
        q1 = 0.22 + 0.5 * a / (a + b)
        out.append({"id": f"F1:2026-12-20:Club{k}:Autre{k}", "div": "F1", "comp": "Ligue 1", "date": "2026-12-20", "heure": "21:00",
                    "debut": "2026-12-20T20:00:00Z", "dom": f"Club{k}", "ext": f"Autre{k}", "buts": [a, b],
                    "p": {"1n2": {"1": q1 * 0.74, "N": 0.26, "2": 0.74 - q1 * 0.74}}, "scores": []})
    return out


# ------------------------------------------------------------------ A. le film
def test_film_deterministe_et_complet():
    m = lens_psg()
    S1, S2 = VF.scenario(m), VF.scenario(dict(m))
    assert S1["film"] == S2["film"]                                       # graine = id du match : la même vidéo à chaque fois
    F = S1["film"]
    n = int(math.ceil(S1["duree"] * VF.IPS))
    assert len(F["j"]) == len(F["b"]) == len(F["cam"]) == n
    assert all(len(x) == 44 for x in F["j"]) and all(len(x) == 4 for x in F["b"]) and all(len(x) == 3 for x in F["cam"])
    autre = dict(m, id="F1:2026-12-20:Lens:Nice", ext="Nice")
    assert VF.scenario(autre)["film"]["j"] != F["j"]


def test_fidele_au_match_type():
    for m in matchs():
        a, b, _ = VF.score_type(m)
        S = VF.scenario(m)
        assert [(v["g"], v["e"]) for v in S["ev"]] == VF.minutes_buts(m["id"], a, b)   # minutes et équipes inchangées
        assert S["final"] == [a, b] and (not S["ev"] or S["ev"][-1]["s"] == [a, b])
        assert S["duree"] <= 40


def test_action_frappe_filet_et_gardien():
    for m in matchs():
        S = VF.scenario(m)
        F = S["film"]
        for v in S["ev"]:
            k = round(v["t"] * VF.IPS)
            bx, by, bz, _ = F["b"][k]
            ligne = 0.0 if v["e"] == 0 else VF.PL
            # le ballon franchit la ligne entre les poteaux, sous la barre, à l'instant du but
            assert abs(by - ligne) <= 1.2 and abs(bx - 34) < 3.66 and bz < 2.44, (m["id"], v, F["b"][k])
            # avant : une vraie action de l'équipe qui marque (au moins 2 passes, puis la frappe ou la tête)
            t_eq = [x for x in F["touches"] if x[1] // 11 == v["e"] and v["t"] - 4.5 < x[0] <= v["t"]]
            assert len(t_eq) >= 3 and t_eq[-1][2] == "t", (m["id"], v["g"], t_eq)
            # le gardien plonge, du mauvais côté
            gk = 11 * (1 - v["e"])
            pl = [p for p in F["poses"] if p[0] == gk and p[3] == "plongeon" and p[1] <= v["t"]]
            assert pl and pl[-1][4] * (bx - 34) < 0, (m["id"], v["g"], pl, bx)
        # les tirs sans but : chacun a son action jouée, le score ne bouge pas (seuls les buts de S["ev"] comptent)
        for t, e, issue in F["tirs"]:
            assert issue in ("arret", "hors") and t < S["fin_jeu"]
            assert not any(abs(v["t"] - t) < 0.3 for v in S["ev"])
        non_buts = [a for a in F["actions"] if a[3] != "but"]
        assert len(non_buts) == len(F["tirs"])                           # la foule ne monte que pour un tir réellement joué
        assert len([a for a in F["actions"] if a[3] == "but"]) == len(S["ev"])


def test_quelques_tirs_entre_les_buts():
    tirs = sum(len(VF.scenario(m)["film"]["tirs"]) for m in matchs(20))
    assert tirs >= 12                                                     # en moyenne au moins un tir sans but par vidéo, environ
    assert len(VF.scenario(lens_psg())["film"]["tirs"]) >= 1


def test_camera_douce():
    for m in matchs(6):
        S = VF.scenario(m)
        F = S["film"]
        C = F["cam"]
        coupes = F["coupes"] + [S["t_mt"] + 0.3]
        z = [c[2] for i, c in enumerate(C) if i / VF.IPS >= S["intro"]]
        assert 0.95 <= min(z) and max(z) <= 2.1                            # zoom borné (à l'écran ≈ 1,15–1,4× avec la perspective)
        for k in range(2, len(C)):
            t = k / VF.IPS
            if any(abs(t - c) < 0.12 for c in coupes):
                continue                                                  # sous un volet, la caméra peut sauter
            for i in range(3):
                assert abs(C[k][i] - C[k - 1][i]) < 2.0                   # pas de saut d'une image à l'autre
                assert abs(C[k][i] - 2 * C[k - 1][i] + C[k - 2][i]) < 0.25  # pas d'à-coup
        # le ralenti sur chaque but : la caméra serre
        for v in S["ev"]:
            assert C[round(v["t"] * VF.IPS)][2] >= 1.25


# ------------------------------------------------------------------ B. l'écran de fin
def test_ecran_de_fin_valeurs_exactes_du_document():
    S = VF.scenario(lens_psg())
    assert S["tuiles"] == [["probable", "1-1"], ["prevus", "1,2 – 1,6"], ["btts", "55 %"], ["plus25", "53 %"]]
    assert S["pub"] == {"1": 29, "N": 26, "2": 45} and S["fav"] == "2"
    assert S["txt"]["publie"] == "Le % est publié avant le match, puis comparé au résultat."
    assert S["txt"]["adresse"] == "gamesetalgo.com/foot"
    # l'arrondi des buts prévus est celui de la page foot (toFixed(1)) : 1,25 → 1,3
    assert [VF.nb(x) for x in (1.18, 1.62, 1.25, 1.15, 0.75, 2.25, 3)] == ["1,2", "1,6", "1,3", "1,1", "0,8", "2,3", "3,0"]
    m = dict(lens_psg(), buts=[1.25, 2.25])
    assert ["prevus", "1,3 – 2,3"] in VF.scenario(m)["tuiles"]


def test_tuiles_sans_compte_trompeur():
    h = (R / "foot" / "video_foot_scene.html").read_text(encoding="utf-8")
    corps = h[h.index("function tuile("):h.index("function carte(")]
    # la tuile affiche le texte du document tel quel : aucun calcul de nombre (ni compte depuis 0, ni arrondi)
    assert not re.search(r"Math\.round|toFixed|parseFloat|parseInt|\* *k\b", corps)
    assert "txt(val," in corps and "[[m[1], C.p[0]], [sep, C.ink], [m[3], C.p[1]]]" in corps
    # la barre sans 1N2 reprend le texte de la tuile « buts prévus »
    barre = h[h.index("function barre("):h.index("function bandeau(")]
    assert "x[0] === 'prevus'" in barre


# ------------------------------------------------------------------ C. la scène
def test_scene_propre():
    h = (R / "foot" / "video_foot_scene.html").read_text(encoding="utf-8")
    assert not INTERDITS.search(h)
    assert not re.search(r"Math\.random|https?://|<img|\.png|\.svg|\.mp3|\.wav|fetch\(|XMLHttpRequest", h, re.I)
    assert re.findall(r"url\(([^)]*)\)", h) == ["../algo/polices/${n}.woff2"]
    assert "GSA" not in h                                                  # le filigrane a été retiré
    src = (R / "foot" / "video_foot.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(yaml|PIL|sklearn|scipy)", src, re.M)
    assert "'-preset', 'veryfast'" in (R / "basket" / "video_basket.py").read_text(encoding="utf-8")   # H.264 rapide (runner 2 cœurs)
