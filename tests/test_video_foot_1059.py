"""Paquet 1059 (17/12/2026, Lucas : « On doit travailler sur les vidéos foot pour les partages ») — les vidéos foot.

A. « L'algo rejoue le match » au foot (foot/video_foot.py, scène foot/video_foot_scene.html) : le match type fidèle aux
   pronostics publiés (le favori gagne, le score le plus probable du document, plus de 2,5 buts), minutes des buts
   déterministes, % publié à la fin, garde-fou des mots interdits.
B. L'affiche du jour tous championnats (foot/post_foot.affiche_jour) et la vidéo automatique (envois).
C. Le bouton 🎬 de algo/foot.html (administrateur) et le workflow foot_video.yml.
Pas de réseau, pas de navigateur : documents fabriqués, coffre en mémoire, rendu remplacé ; rien n'est écrit dans le
dépôt (tmp_path). Sans yaml, PIL, sklearn ni scipy."""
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
import post_foot as PF  # noqa: E402
import video_foot as VF  # noqa: E402
import publier_instagram as PI  # noqa: E402

UTC = dt.timezone.utc
JOUR = "2026-12-20"
APM = dt.datetime(2026, 12, 20, 13, 37, tzinfo=UTC)                       # 14 h 37 à Paris
INTERDITS = re.compile(r"(?<![\wÀ-ÿ])(co" + r"tes?|pa" + r"ri(er|ez)?|mar" + r"ch[ée]s?|pin" + r"nacle|va" + r"lue|mi" + r"ses?|book" + r"makers?|b" + r"ets?)(?![\wÀ-ÿ])", re.I)


def M(div, dom, ext, heure="20:45", jour=JOUR, q=(0.29, 0.26, 0.45), buts=(1.18, 1.62), scores=((1, 1), (1, 2), (0, 1)), **x):
    h, mn = (int(v) for v in heure.split(":"))
    debut = (dt.datetime.fromisoformat(jour + "T00:00:00+01:00") + dt.timedelta(hours=h, minutes=mn)).astimezone(UTC)
    m = {"id": f"{div}:{jour}:{dom}:{ext}", "div": div, "comp": VF.NOMS_COMP.get(div, div), "date": jour, "heure": heure,
         "debut": debut.strftime("%Y-%m-%dT%H:%M:%SZ"), "dom": dom, "ext": ext, "buts": list(buts), "p": {}}
    if q:
        m["p"]["1n2"] = {"1": q[0], "N": q[1], "2": q[2]}
        m["scores"] = [[a, b, 0.1] for a, b in scores]
    if div in PF.COUPES:
        m["rodage"] = True
    m.update(x)
    return m


def doc(ms, clubs=None):
    return {"matchs": ms, "competitions": {"CL": {"clubs": clubs or {}}}}


class Coffre:
    def __init__(self, d=None):
        self.d = dict(d or {})

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, **_):
        self.d[k] = v


# ------------------------------------------------------------------ B. l'affiche du jour, tous championnats
def test_affiche_du_jour_regle_fixe():
    l1 = M("F1", "Lens", "Paris SG", q=(0.29, 0.26, 0.45))
    l1_serre = M("F1", "Lyon", "Monaco", heure="17:00", q=(0.36, 0.28, 0.36))
    pl = M("E0", "Arsenal", "Chelsea", heure="18:30", q=(0.38, 0.27, 0.35))
    l2 = M("F2", "Metz", "Caen", q=(0.34, 0.32, 0.34))
    d = doc([l1, l1_serre, pl, l2])
    # 1. deux clubs des cinq grands championnats partout sauf la Ligue 2 ; 2. même rang de compétition ; 3. le plus serré
    assert PF.affiche_jour(d, JOUR, APM, 30)["id"] == l1_serre["id"]
    # la Ligue des champions passe devant à égalité de grands clubs
    cl = M("CL", "Real Madrid", "Arsenal", heure="21:00", q=(0.5, 0.25, 0.25))
    clubs = {"Real Madrid": ["SP1"], "Arsenal": ["E0"], "PSV Eindhoven": ["N1"]}
    assert PF.affiche_jour(doc([l1, l1_serre, pl, cl], clubs), JOUR, APM, 30)["id"] == cl["id"]
    # … mais un match de Ligue des champions avec un seul grand club passe derrière un match de deux grands clubs
    cl1 = M("CL", "Real Madrid", "PSV Eindhoven", heure="21:00")
    assert PF.affiche_jour(doc([l1, cl1], clubs), JOUR, APM, 30)["id"] == l1["id"]
    # sans 1N2 publié : après les matchs qui l'ont ; à défaut, il reste candidat
    sans = M("E0", "Everton", "Fulham", q=None, **{"p": {"plus2.5": 0.55}})
    assert PF.affiche_jour(doc([sans, l1]), JOUR, APM, 30)["id"] == l1["id"]
    assert PF.affiche_jour(doc([sans]), JOUR, APM, 30)["id"] == sans["id"]
    # à égalité parfaite : le coup d'envoi le plus tardif
    a, b = M("I1", "Inter", "Milan", heure="18:00"), M("D1", "Bayern Munich", "Dortmund", heure="20:30")
    assert PF.affiche_jour(doc([a, b]), JOUR, APM, 30)["id"] == b["id"]
    # la règle ne dépend pas de l'ordre du document
    assert PF.affiche_jour(doc([l2, pl, l1_serre, l1]), JOUR, APM, 30)["id"] == l1_serre["id"]


def test_affiche_du_jour_seulement_a_venir_et_publie():
    tot = M("F1", "Lens", "Paris SG", heure="14:50")               # commence 13 min après 14 h 37
    fini = M("E0", "Arsenal", "Chelsea", fini=True, score=[1, 0])
    attente = M("SP1", "Betis", "Sevilla", attente=True)
    sans_p = {**M("I1", "Inter", "Milan"), "p": {}}
    sans_buts = {**M("D1", "Bayern Munich", "Dortmund"), "buts": None}
    demain = M("F1", "Nice", "Rennes", jour="2026-12-21")
    assert PF.affiche_jour(doc([tot, fini, attente, sans_p, sans_buts, demain]), JOUR, APM, 30) is None
    assert PF.affiche_jour(doc([tot]), JOUR, APM, 0)["id"] == tot["id"]   # sans marge, il est encore à venir
    ok = M("F1", "Brest", "Nantes", heure="15:15")
    assert PF.affiche_jour(doc([tot, fini, ok]), JOUR, APM, 30)["id"] == ok["id"]
    # la règle du 995 (une coupe) ne change pas
    cl = M("CL", "Real Madrid", "Arsenal")
    assert PF.affiche(doc([cl, ok]), JOUR, "CL")["id"] == cl["id"] and PF.affiche(doc([ok]), JOUR, "CL") is None


# ------------------------------------------------------------------ A. le match type
def test_match_type_fidele_aux_pronostics():
    m = M("F1", "Lens", "Paris SG", q=(0.29, 0.26, 0.45), scores=((1, 1), (1, 2), (0, 1)), **{"p": {"1n2": {"1": 0.29, "N": 0.26, "2": 0.45}, "plus2.5": 0.53, "btts": 0.55}})
    assert VF.score_type(m)[:2] == (1, 2)                     # le 1er score du document où le favori gagne, ≥ 3 buts, les deux marquent
    m["p"]["plus2.5"] = 0.40
    m["p"]["btts"] = 0.40
    assert VF.score_type(m)[:2] == (0, 1)                     # au plus 2 buts, pas les deux : 0-1
    del m["p"]["btts"]
    m["p"]["plus2.5"] = 0.60
    assert VF.score_type(m)[:2] == (1, 2)
    # le nul publié en tête : le match type est un nul
    n = M("I1", "Torino", "Genoa", q=(0.33, 0.36, 0.31), scores=((1, 1), (0, 0), (1, 0)), **{"p": {"1n2": {"1": 0.33, "N": 0.36, "2": 0.31}, "plus2.5": 0.38}})
    assert VF.score_type(n)[:2] == (1, 1)
    # aucun score du document ne convient : la grille des buts prévus
    g = M("E0", "Man City", "Luton", q=(0.8, 0.12, 0.08), buts=(3.1, 0.6), scores=((1, 0), (2, 0), (1, 1)), **{"p": {"1n2": {"1": 0.8, "N": 0.12, "2": 0.08}, "plus2.5": 0.7}})
    a, b, _ = VF.score_type(g)
    assert a > b and a + b >= 3
    # impossible de tout respecter (nul + plus de 2,5 + pas les deux) : on lâche d'abord « les deux équipes marquent »
    imp = M("F1", "A", "B", q=(0.3, 0.4, 0.3), buts=(1.5, 1.5), scores=((0, 0),), **{"p": {"1n2": {"1": 0.3, "N": 0.4, "2": 0.3}, "plus2.5": 0.6, "btts": 0.3}})
    a, b, tenues = VF.score_type(imp)
    assert a == b and a + b >= 3 and "btts" not in tenues and "1n2" in tenues
    # sans 1N2 publié : plus de 2,5 buts (publié) est respecté
    s = M("E0", "Everton", "Fulham", q=None, **{"p": {"plus2.5": 0.58}})
    assert sum(VF.score_type(s)[:2]) >= 3
    # le favori gagne toujours, sur beaucoup de matchs différents
    for k in range(60):
        p1 = 0.2 + 0.01 * k
        x = M("F1", f"Equipe{k}", "Autre", q=(p1, 0.25, 0.75 - p1), buts=(0.6 + 0.04 * k, 2.4 - 0.03 * k), scores=((1, 1), (0, 1), (1, 0)))
        a, b, _ = VF.score_type(x)
        assert VF.issue(a, b) == VF.favori(x)


def test_minutes_des_buts_deterministes_et_realistes():
    L = VF.minutes_buts("F1:2026-12-20:Lens:Paris SG", 1, 2)
    assert L == VF.minutes_buts("F1:2026-12-20:Lens:Paris SG", 1, 2)     # même graine, même vidéo
    assert sorted(e for _, e in L) == [0, 1, 1] and [g for g, _ in L] == sorted(g for g, _ in L)
    assert L != VF.minutes_buts("F1:2026-12-20:Lens:Nice", 1, 2)
    deuxieme = total = 0
    for k in range(400):
        mins = [g for g, _ in VF.minutes_buts(f"id{k}", 2, 2)]
        assert all(1 <= g <= 89 and g != 45 for g in mins) and len(set(mins)) == 4
        assert all(b - a >= VF.ECART_BUTS for a, b in zip(mins, mins[1:]))
        deuxieme += sum(1 for g in mins if g > 45)
        total += len(mins)
    assert 0.52 <= deuxieme / total <= 0.64                              # plus de buts en 2e période
    assert len(VF.minutes_buts("x", 9, 9)) == 18                           # beaucoup de buts : l'écart se relâche, rien ne manque


def test_scenario_complet():
    m = M("F1", "Lens", "Paris SG", **{"p": {"1n2": {"1": 0.29, "N": 0.26, "2": 0.45}, "plus2.5": 0.53, "btts": 0.55}})
    S = VF.scenario(m)
    assert S["final"] == [1, 2] and S["ev"][-1]["s"] == [1, 2] and len(S["ev"]) == 3
    assert 25 <= S["duree"] <= 35 and S["pub"] == {"1": 29, "N": 26, "2": 45} and S["fav"] == "2"
    assert S["probable"] == [1, 1] and ["prevus", "1,2 – 1,6"] in S["tuiles"] and ["btts", "55 %"] in S["tuiles"] and ["plus25", "53 %"] in S["tuiles"]
    assert not S["rodage"] and "dimanche 20 décembre · 20h45" in S["quand"]
    # la barre part du % publié et finit à 100 % pour le vainqueur du match type
    assert S["courbe"][0] == [29.0, 26.0, 45.0] and S["courbe"][-1] == [0.0, 0.0, 100.0]
    assert all(abs(sum(x) - 100) < 0.5 for x in S["courbe"])
    assert len(S["courbe"]) == int(-(-S["duree"] * VF.IPS // 1))
    # la chronologie : chrono 0 → 90, arrêt à chaque but et à la mi-temps
    assert S["segs"][0][2] == 0.0 and S["segs"][-1][3] == 90.0
    for v in S["ev"]:
        assert any(g0 == g1 == v["g"] for _, _, g0, g1 in S["segs"])
    assert any(g0 == g1 == 45.0 for _, _, g0, g1 in S["segs"])
    assert S["mt"] == [sum(1 for v in S["ev"] if v["g"] < 45 and v["e"] == e) for e in (0, 1)]
    # aucun mot interdit, aucune marque : du texte
    assert not any(INTERDITS.search(t) for t in VF.textes(S))
    # une coupe : « en rodage » ; sans 1N2 publié : pas de barre (aucun % non publié), le pronostic principal à la fin
    c = VF.scenario(M("CL", "Real Madrid", "Arsenal"))
    assert c["rodage"] and c["comp_nom"] == "Ligue des champions"
    s = VF.scenario(M("EL", "Roma", "Lyon", q=None, **{"p": {"btts": 0.57, "plus2.5": 0.51}}))
    assert s["courbe"] is None and s["pub"] is None and s["principal"] == {"cle": "btts", "v": 57}
    assert ["plus25", "51 %"] in s["tuiles"] and not any(k == "btts" for k, _ in s["tuiles"]) and s["probable"] is None
    # beaucoup de buts : la vidéo reste sous 40 s
    gros = VF.scenario(M("E0", "Man City", "Luton", q=(0.85, 0.1, 0.05), buts=(4.5, 1.2), scores=((5, 2),)))
    assert sum(gros["final"]) == 7 and gros["duree"] <= 40
    # un mot interdit dans un nom : rien n'est rendu
    with pytest.raises(ValueError):
        VF.scenario(M("F1", "Va" + "lue FC", "Lens"))


def test_textes_publics_sans_mot_interdit():
    m = M("F1", "Lens", "Paris SG", **{"p": {"1n2": {"1": 0.29, "N": 0.26, "2": 0.45}, "btts": 0.55}})
    S = VF.scenario(m)
    T = VF.textes_publics(m, S)
    assert VF.interdits(T) == [] and len(T["titre"]) <= 100 and T["titre"].endswith("#Shorts")
    assert T["lien"] == "https://gamesetalgo.com/foot/match/ligue-1-2026-12-20-lens-paris-sg"
    import pages_foot as PG
    for x in (m, M("CL", "Bodø/Glimt", "FC København"), M("E0", "Nott'm Forest", "Man United")):
        assert VF.chemin_match(x) == PG.chemin_match(x)
    for t in T.values():
        assert not INTERDITS.search(t) and not re.search(r"cote juste|uefa", t, re.I)
    assert "https://" not in PF.PO.scinder_x(T["x"])[0]                     # le lien part en réponse sous le post X
    long = M("CL", "Club Atlético de Madrid Femenino B", "Borussia Mönchengladbach II")
    assert len(VF.textes_publics(long, VF.scenario(long))["titre"]) <= 100
    # la légende Instagram de la vidéo foot ; celle de l'ancienne vidéo de Ligue des champions ne change pas
    lg = PI.legende_foot("Lens – Paris SG", "gamesetalgo.com/foot/match/ligue-1-2026-12-20-lens-paris-sg", m["id"])
    assert "Ligue 1" in lg and "rejoue le match" in lg and not PI.MOTS_INTERDITS.search(lg)
    assert "Ligue des champions" in PI.legende_foot("Real Madrid – Arsenal", "", "cl-2026-12-09")


# ------------------------------------------------------------------ envois (rendu remplacé, rien sur le réseau)
def _envois(journal):
    def tg(chemin, legende):
        journal.append(("telegram", legende))
        return True
    return {"telegram_video": tg, "telegram_texte": lambda t: journal.append(("brouillon", t)) or True,
            "youtube": lambda c: journal.append(("youtube", c)) or "YT1", "instagram": lambda c, m, T: journal.append(("instagram", m["id"])),
            "environ": {"YT_CLIENT_ID": "a", "YT_CLIENT_SECRET": "b", "YT_REFRESH_TOKEN": "c"}}


def test_passage_bouton_et_affiche_du_jour(tmp_path):
    lignes, envoye, rendus = [], [], []

    def rendre(S, d):
        rendus.append(S["id"])
        p = pathlib.Path(d) / (S["nom"] + ".mp4")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"mp4")
        return str(p)
    l1, pl = M("F1", "Lens", "Paris SG"), M("E0", "Arsenal", "Chelsea", heure="18:30", q=(0.4, 0.3, 0.3))
    d = doc([l1, pl])
    cf = Coffre()
    kw = dict(journal=lignes.append, rendre_fn=rendre, sortie=str(tmp_path / "v"))
    # le bouton : Telegram (vidéo + brouillon X), pas de YouTube ni d'Instagram sans le demander
    assert VF.passage(str(tmp_path), cf, d, l1["id"], False, APM, envois=_envois(envoye), **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "brouillon"] and rendus == [l1["id"]]
    assert "Brouillon pour X" in envoye[1][1] and "↪️" in envoye[1][1]
    # le bouton avec YouTube : le Short part, une fois par match ; jamais d'Instagram à la demande
    envoye.clear()
    assert VF.passage(str(tmp_path), cf, d, l1["id"], True, APM, envois=_envois(envoye), **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "brouillon", "youtube"]
    envoye.clear()
    assert VF.passage(str(tmp_path), cf, d, l1["id"], True, APM, envois=_envois(envoye), **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "brouillon"]                # déjà publié pour ce match
    # le passage automatique : l'affiche du jour (Arsenal – Chelsea, plus serré), YouTube et Instagram, une fois par jour
    envoye.clear()
    assert VF.passage(str(tmp_path), cf, d, "", True, APM, envois=_envois(envoye), **kw) == "envoye"
    assert [e[0] for e in envoye] == ["telegram", "brouillon", "youtube", "instagram"] and rendus[-1] == pl["id"]
    etat = json.loads(cf.d[VF.CLE_YT])
    assert etat["jour_auto"] == JOUR and pl["id"] in etat["ids"]
    envoye.clear()
    assert VF.passage(str(tmp_path), cf, d, "", True, APM + dt.timedelta(hours=1), envois=_envois(envoye), **kw) == "envoye"
    assert "youtube" not in [e[0] for e in envoye]                               # un seul Short automatique par jour
    # essai : rendu, rien n'est envoyé ni noté
    envoye.clear()
    cf2 = Coffre()
    assert VF.passage(str(tmp_path), cf2, d, "", True, APM, essai=True, envois=_envois(envoye), **kw) == "essai" and envoye == [] and cf2.d == {}
    # pas de match à venir aujourd'hui, match inconnu, mot interdit : rien n'est rendu ni envoyé
    n = len(rendus)
    assert VF.passage(str(tmp_path), cf, d, "", True, APM + dt.timedelta(hours=8), envois=_envois(envoye), **kw) == "rien"
    assert VF.passage(str(tmp_path), cf, d, "F1:2026-12-20:X:Y", False, APM, envois=_envois(envoye), **kw) == "rien"
    mal = M("F1", "Lens", "Bet" + "s United")
    assert VF.passage(str(tmp_path), cf, doc([mal]), mal["id"], False, APM, envois=_envois(envoye), **kw) == "interdit"
    assert len(rendus) == n and envoye == []
    # le journal (public) : des identifiants, des comptes et des oui/non, jamais un jeton ni une légende
    texte = "\n".join(lignes)
    assert "YT_" not in texte and "Brouillon" not in texte
    assert any(l.startswith("vidéo foot : F1:2026-12-20:Lens:Paris SG · 3 buts") for l in lignes)


def test_youtube_sans_secrets_ni_coffre(tmp_path):
    p = tmp_path / "v.mp4"
    p.write_bytes(b"x")
    T = {"titre": "t", "description": "d"}
    assert VF.youtube(str(p), T, "id", Coffre(), True, APM, environ={}, journal=lambda *_: None) is None
    assert VF.youtube(str(p), T, "id", None, True, APM, environ={"YT_CLIENT_ID": "a", "YT_CLIENT_SECRET": "b", "YT_REFRESH_TOKEN": "c"},
                      journal=lambda *_: None) is None


# ------------------------------------------------------------------ C. la page, la scène, le workflow
def test_scene_sans_logo_ni_mot_interdit():
    h = (R / "foot" / "video_foot_scene.html").read_text(encoding="utf-8")
    assert "window.charger = async sc =>" in h and "window.image = (t" in h
    assert not re.search(r"<img|background-image|\.png|\.svg|uefa|https?://", h, re.I)
    assert re.findall(r"url\(([^)]*)\)", h) == ["../algo/polices/${n}.woff2"]   # seulement nos polices locales
    assert not INTERDITS.search(h) and not re.search(r"Math\.random", h)          # rien de tiré au sort dans le navigateur
    for f in ("barlow-condensed-600", "barlow-condensed-700", "barlow-400", "barlow-600"):
        assert (R / "algo" / "polices" / f"{f}.woff2").exists()


def test_page_foot_bouton_admin():
    h = (R / "algo" / "foot.html").read_text(encoding="utf-8")
    bloc = h[h.index("/* ------------------------------------------------------------------ 1059 :"):h.index("/* 1059-fin */")]
    assert "fetch('/video/foot'" in bloc and "if (!ADMIN_V" in bloc and "JSON.stringify({ id, youtube: yt })" in bloc
    assert "ADMIN_V = !!(o && o.admin);" in h and "h += vidFoot(m);" in h and "h += favBoutons(m) + '</div>';" in h
    assert not INTERDITS.search(bloc) and not re.search(r"march[ée]|pinnacle|conseil", bloc, re.I)


HARNAIS = r"""
import fs from 'node:fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const el = () => ({ innerHTML: '', remove() {}, setAttribute() {}, dataset: {}, parentNode: { dataset: {} }, textContent: '' });
const ecoute = {}, demandes = [];
const env = { document: { documentElement: { lang: 'fr', getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [],
    addEventListener(t, f) { (ecoute['doc:' + t] = ecoute['doc:' + t] || []).push(f); } },
  fetch: (u, o) => { demandes.push([String(u), o && o.body]); return new Promise(() => {}); }, localStorage: { getItem: () => null, setItem() {} }, navigator: {}, window: {},
  location: { hash: '', search: '', pathname: '/foot' }, setInterval() {}, scrollTo() {}, atob: s => s, Notification: {}, confirm: () => true,
  history: { pushState() {}, replaceState() {} }, addEventListener() {} };
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; }, admin(v) { ADMIN_V = v; }, vidFoot, E, vueMatch };`);
const P = f(...Object.values(env));
const m = JSON.parse(process.argv[3]);
P.set({ matchs: [m], championnats: { F1: { nom: 'Ligue 1' } } });
const out = { visiteur: P.vidFoot(m) };
P.admin(true); out.admin = P.vidFoot(m); out.sans_p = P.vidFoot({ ...m, p: null });
P.E.match = m.id; P.E.vue = 'match'; out.page = P.vueMatch();
const t = { dataset: { vidf: m.id, vidfYt: '1' } };
for (const g of ecoute['doc:click'] || []) { try { g({ target: { closest: s => s === '[data-vidf]' ? t : null }, preventDefault() {} }); } catch (e) { /* les autres écouteurs */ } }
out.demande = demandes.find(d => d[0] === '/video/foot') || null;
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_page_foot_bouton_dans_les_bouchons_node(tmp_path):
    (tmp_path / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    m = M("F1", "Nott'm Forest", "Lens")
    r = subprocess.run(["node", str(tmp_path / "h.mjs"), str(R / "algo" / "foot.html"), json.dumps(m)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout)
    assert o["visiteur"] == "" and o["sans_p"] == ""
    assert 'data-vidf="F1:2026-12-20:Nott&#39;m Forest:Lens"' in o["admin"] and "🎬 + Short YouTube" in o["admin"]
    assert "🎬 Vidéo · l'algo rejoue le match" in o["page"]
    assert o["demande"] and json.loads(o["demande"][1]) == {"id": m["id"], "youtube": True}


def test_workflow_foot_video():
    w = (R / ".github" / "workflows" / "foot_video.yml").read_text(encoding="utf-8")
    assert w.splitlines()[0] == "name: Foot - vidéo du match rejoué (paquet 1059)"
    for l in w.splitlines():
        if l.strip().startswith(("name:", "- name:")):
            assert ": " not in l.split("name:", 1)[1].strip(), l
    assert "workflow_dispatch:" in w and "      match:" in w and "      youtube:" in w and "type: boolean" in w
    assert "schedule" not in w and "upload-artifact" not in w and "git push" not in w and "git commit" not in w
    for x in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT", "TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID", "YT_CLIENT_ID",
              "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "IG_TOKEN", "IG_USER_ID"):
        assert f"{x}: ${{{{ secrets.{x} }}}}" in w.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', '')
    run = w[w.index("- name: Vidéo et envois"):]
    run = run[run.index("run: |"):]
    assert "${{" not in run                                                     # les entrées passent par l'environnement
    assert 'python foot/video_foot.py --coffre --match "$MATCH"' in run
    for f in ("/foot/video_foot.py", "/foot/video_foot_scene.html", "/foot/post_foot.py", "/basket/video_basket.py", "/basket/post_offerts.py",
              "/simulateur/telegram_envoi.py", "/scripts/video_question.py", "/scripts/publier_youtube.py", "/scripts/publier_instagram.py",
              "/algo/polices/", "/scripts/r2_io.py", "/scripts/installer_video.sh"):
        assert f in w, f
        assert (R / f.strip("/")).exists(), f
    d = (R / ".github" / "workflows" / "deploy_algo.yml").read_text(encoding="utf-8")
    assert "workers/algo/test_video_foot_1059.mjs" in d


def test_sources_propres():
    for f in ("foot/video_foot.py", "foot/post_foot.py", "foot/video_foot_scene.html", "workers/algo/test_video_foot_1059.mjs"):
        src = (R / f).read_text(encoding="utf-8")
        assert not re.search(r"march[ée]|pin[n]acle|\bva[l]ue\b|odds[a]pi", src, re.I), f
        assert not re.search(r"^\s*(import|from)\s+(yaml|PIL|sklearn|scipy)", src, re.M), f
        assert "1059" in src
    src = (R / "foot" / "video_foot.py").read_text(encoding="utf-8")
    assert "print(T" not in src and "journal(T" not in src                     # jamais un texte public dans le journal
    assert os.path.basename(__file__).endswith("_1059.py")
