"""Paquet 995 (14/12/2026, Lucas : « la Ligue des champions sur X, en vidéo, et dans les alertes des équipes suivies »).

1. X : les soirs de coupe, le brouillon du matin met en tête l'affiche de Ligue des champions (règle fixe de
   foot/post_foot.py), avec le % publié et le score le plus probable ; les autres coupes en une ligne ; lien en réponse.
2. Vidéo : foot/video_cl.py réutilise la vidéo question (scripts/video_question.py) ; jours de CL seulement ; une fois.
3. Alertes : branchements (worker, page) — le détail des alertes est testé dans workers/algo/test_foot_995.mjs.
Sans yaml, sans PIL ; rien n'est lu dans foot/brut ni au coffre réel (documents fabriqués, coffre en mémoire)."""
import datetime as dt
import json
import os
import pathlib
import re
import sys

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
for d in ("foot", "scripts", "basket"):
    if str(R / d) not in sys.path:
        sys.path.insert(0, str(R / d))
import post_foot as PF  # noqa: E402
import video_cl as VC  # noqa: E402
import video_question as VQ  # noqa: E402
import publier_instagram as PI  # noqa: E402

UTC = dt.timezone.utc
JOUR, HIER = "2026-12-09", "2026-12-08"
MATIN = dt.datetime(2026, 12, 9, 8, 23, tzinfo=UTC)


def M(div, dom, ext, h="20:00", date=JOUR, p=None, scores=None, **x):
    m = {"id": f"{div}:{date}:{dom}:{ext}", "div": div, "comp": PF.COUPES.get(div, div), "date": date,
         "debut": f"{date}T{h}Z", "dom": dom, "ext": ext, "p": {"1n2": {"1": .46, "N": .27, "2": .27}} if p is None else p,
         "rodage": True, **x}
    if scores:
        m["scores"] = scores
    return m


CLUBS = {"Real Madrid": ["SP1", "Real Madrid"], "Arsenal": ["E0", "Arsenal"], "Bayern Munich": ["D1", "Bayern Munich"],
         "Internazionale": ["I1", "Inter"], "Paris Saint-Germain": ["F1", "Paris SG"], "AS Monaco": ["F1", "Monaco"],
         "Lyon": ["F1", "Lyon"], "Benfica": ["P1", "Benfica"]}
EUROPE = {"Real Madrid": {"n": 180}, "Arsenal": {"n": 120}, "Bayern Munich": {"n": 175}, "Internazionale": {"n": 110},
          "Paris Saint-Germain": {"n": 130}, "AS Monaco": {"n": 60}, "Benfica": {"n": 140}, "Celtic": {"n": 90},
          "Club Brugge": {"n": 95}, "Lyon": {"n": 100}, "FC Porto": {"n": 135}}


def doc(matchs, offerts=()):
    return {"matchs": matchs, "offerts": list(offerts),
            "competitions": {"CL": {"clubs": CLUBS, "europe": EUROPE}, "EL": {"clubs": {"Lyon": ["F1", "Lyon"]}, "europe": {}}}}


# ------------------------------------------------------------------ 1. la règle de l'affiche
def test_affiche_regle_fixe():
    a = M("CL", "Benfica", "Celtic")                                   # aucun club des cinq grands championnats
    b = M("CL", "Arsenal", "Club Brugge")                              # un
    c = M("CL", "Internazionale", "AS Monaco")                         # deux, vécu 170
    d = M("CL", "Real Madrid", "Bayern Munich")                        # deux, vécu 355
    assert PF.affiche(doc([a, b, c, d]), JOUR)["id"] == d["id"]        # 1 puis 2 : grands championnats, puis vécu européen
    assert PF.affiche(doc([a, b, c]), JOUR)["id"] == c["id"]
    assert PF.affiche(doc([a, b]), JOUR)["id"] == b["id"]
    # 3 : à égalité de clubs et de vécu, le match le plus serré (écart 1 − 2 du 1N2 publié) ; sans 1N2 : après
    e = M("CL", "Real Madrid", "Arsenal", p={"1n2": {"1": .60, "N": .22, "2": .18}})
    f = M("CL", "Arsenal", "Real Madrid", p={"1n2": {"1": .38, "N": .27, "2": .35}})
    g = M("CL", "Real Madrid", "Arsenal", h="17:45", p={"plus2.5": .58})
    assert PF.affiche(doc([e, f]), JOUR)["id"] == f["id"] and PF.affiche(doc([g, e]), JOUR)["id"] == e["id"]
    # 4 : tout égal, le coup d'envoi le plus tardif, puis l'identifiant
    t1, t2 = M("CL", "Benfica", "Celtic", h="17:45"), M("CL", "Celtic", "Benfica", h="20:00")
    assert PF.affiche(doc([t1, t2]), JOUR)["id"] == t2["id"]
    assert PF.rang_affiche(d, CLUBS, EUROPE)[:2] == (-2, -355)
    assert PF.rang_affiche(e, CLUBS, EUROPE)[2] == pytest.approx(0.42, abs=1e-6)
    assert PF.rang_affiche(M("CL", "X", "Y"), {}, {})[:2] == (0, 0)    # clubs inconnus : rien ne casse


def test_affiche_seulement_le_jour_de_paris_et_les_pronostics_publies():
    d = M("CL", "Real Madrid", "Bayern Munich")
    assert PF.affiche(doc([M("CL", "Real Madrid", "Bayern Munich", date="2026-12-10")]), JOUR) is None      # demain
    assert PF.affiche(doc([M("CL", "Real Madrid", "Bayern Munich", p={})]), JOUR) is None                   # rien de publié pour la coupe
    assert PF.affiche(doc([{**d, "fini": True, "score": [2, 1]}]), JOUR) is None                            # déjà joué
    assert PF.affiche(doc([M("EL", "Lyon", "FC Porto")]), JOUR) is None                                     # autre coupe
    assert PF.affiche(doc([M("EL", "Lyon", "FC Porto")]), JOUR, "EL")["dom"] == "Lyon"
    tard = M("CL", "Arsenal", "Benfica", h="23:30", date=HIER)          # 0 h 30 le 9 à Paris : c'est « aujourd'hui »
    assert PF.affiche(doc([tard]), JOUR)["id"] == tard["id"] and PF.affiche(doc([tard]), HIER) is None
    assert PF.affiche({"matchs": [d, d, {"div": "CL"}, None]}, JOUR)["id"] == d["id"]                       # sans bloc « competitions », doublon, déchets


# ------------------------------------------------------------------ 1. le brouillon X
def _soir():
    cl = M("CL", "Real Madrid", "Bayern Munich", scores=[[1, 1, .121], [2, 1, .098], [1, 0, .09]])
    cl2 = M("CL", "Benfica", "Celtic", h="17:45")
    el = M("EL", "Lyon", "FC Porto", h="17:45", p={"1n2": {"1": .52, "N": .25, "2": .23}, "plus2.5": .5})
    el2 = M("EL", "AS Roma", "Rangers", p={"plus2.5": .55})
    ecl = M("ECL", "Fiorentina", "Legia", p={"btts": .58})
    l1 = {"id": "F1:2026-12-09:Lens:Nice", "div": "F1", "comp": "Ligue 1", "date": JOUR, "debut": f"{JOUR}T18:00Z", "dom": "Lens",
          "ext": "Nice", "p": {"1n2": {"1": .55, "N": .25, "2": .20}}}
    hier = {"id": "F1:2026-12-08:Brest:Metz", "div": "F1", "comp": "Ligue 1", "date": HIER, "debut": f"{HIER}T20:00Z", "dom": "Brest",
            "ext": "Metz", "p": {"1n2": {"1": .5, "N": .3, "2": .2}}, "fini": True, "score": [2, 0]}
    return doc([cl2, el2, l1, ecl, el, cl, hier], offerts=[l1["id"], cl["id"]])


def test_post_soir_de_coupe():
    t = PF.post(_soir(), JOUR, HIER)
    L = t.split("\n")
    assert L[0] == "⭐ Ligue des champions, l'affiche du soir : Real Madrid – Bayern Munich (21 h 00)"
    assert L[1] == "L'algo, calculé sans aucune cote : Real Madrid 46 %, nul 27 %, Bayern Munich 27 %."
    assert L[2] == "Score le plus probable : Real Madrid 1-1 Bayern Munich."
    assert L[3] == "Et 1 autre match de Ligue des champions ce soir."
    assert L[4] == "🏆 Ligue Europa : Lyon – FC Porto (18 h 45), Lyon à 52 % (+ 1 autre match)"       # une ligne par autre coupe
    assert L[5] == "🏆 Conference League : Fiorentina – Legia (21 h 00), les deux équipes marquent à 58 %"
    assert "en rodage" in L[6]
    assert t.count("Real Madrid – Bayern Munich") == 1 and "⚽ Lens – Nice" in t                       # l'offert déjà cité n'est pas redit
    assert "📊 Hier : favori de l'algo vu juste sur 1 des 1 matchs jugés." in t
    assert t.rstrip().endswith("https://gamesetalgo.com/foot/ligue-des-champions")
    # les garde-fous de l'existant : aucun mot de pari ; « cote » seulement dans « sans aucune cote »
    assert PF.PO.mots_interdits(t.replace("sans aucune cote", "")) == []
    assert t.count("cote") == t.count("sans aucune cote") == 1
    assert not re.search(r"march[ée]|pin[n]acle|\bva[l]ue\b|pari(er|ez)?\b|mise", t, re.I)
    post, _, rep = PF.PO.brouillon_x(t, "Et vous, vous voyez quoi ce soir ?").partition("↪️")
    assert "http" not in post and "gamesetalgo.com/foot/ligue-des-champions" in rep                   # le lien en réponse


def test_post_sans_cl_et_jour_ordinaire():
    d = _soir()
    d["matchs"] = [m for m in d["matchs"] if m["div"] != "CL"]
    t = PF.post(d, JOUR, HIER)                                          # jeudi : pas de CL, les autres coupes en tête
    assert t.startswith("🏆 Ligue Europa : Lyon – FC Porto") and "⭐" not in t and t.rstrip().endswith("https://gamesetalgo.com/foot")
    # coupe sans pronostic publié : pas de ligne ; soir de coupe sans match offert : un post quand même
    seul = doc([M("CL", "Arsenal", "Benfica", p={"plus2.5": .61}), M("EL", "Lyon", "FC Porto", p={})])
    t = PF.post(seul, JOUR, HIER)
    assert "L'algo, calculé sans aucune cote : plus de 2,5 buts à 61 %." in t and "Ligue Europa" not in t and "Score le plus probable" not in t
    # un jour sans coupe : le post du 958, inchangé
    d = _soir()
    d["matchs"] = [m for m in d["matchs"] if m["div"] == "F1"]
    t = PF.post(d, JOUR, HIER)
    assert t.startswith("⚽ L'algo foot du jour, calculé sans aucune cote, seulement là où il a fait ses preuves :\n\n⚽ Lens – Nice")
    assert PF.post({"matchs": [], "offerts": []}, JOUR, HIER) is None


# ------------------------------------------------------------------ 2. la vidéo
def test_video_question_de_l_affiche():
    q = VC.question(_soir(), MATIN)
    assert q["question"] == "Qui gagne Real Madrid – Bayern Munich ?" and q["reponse"] == "Real Madrid 46 %"
    assert q["lignes"][0] == "Score le plus probable : Real Madrid 1-1 Bayern Munich." and "21 h 00" in q["lignes"][-1] and "rodage" in q["lignes"][-1]
    assert q["etiquette"] == "★ Ligue des champions" and q["id"].startswith("CL:") and len(q["lignes"]) <= 3
    # l'affiche a commencé : la suivante encore à venir ; plus rien à venir : pas de vidéo
    assert VC.question(_soir(), dt.datetime(2026, 12, 9, 17, 0, tzinfo=UTC))["affiche"] == "Real Madrid – Bayern Munich"
    d = _soir()
    d["matchs"] = [m for m in d["matchs"] if m["dom"] != "Real Madrid"]
    assert VC.question(d, MATIN)["affiche"] == "Benfica – Celtic" and VC.question(d, dt.datetime(2026, 12, 9, 18, 0, tzinfo=UTC)) is None
    # jour sans CL (les autres coupes ne comptent pas) ; 1N2 non publié : le pronostic principal publié
    assert VC.question(doc([M("EL", "Lyon", "FC Porto")]), MATIN) is None
    q2 = VC.question(doc([M("CL", "Arsenal", "Benfica", p={"plus2.5": .385})]), MATIN)
    assert q2["question"] == "Plus de 2,5 buts dans Arsenal – Benfica ?" and q2["reponse"] == "Non 62 %"
    nul = VC.question(doc([M("CL", "Arsenal", "Benfica", p={"1n2": {"1": .3, "N": .4, "2": .3}})]), MATIN)
    assert nul["reponse"] == "Match nul 40 %"


def test_video_textes_et_page_sans_logo():
    q = VC.question(_soir(), MATIN)
    T = VC.textes(q)
    assert VC.interdits(T) == [] and len(T["titre"]) <= 100 and T["titre"].endswith("#Shorts")
    assert not re.search(r"cote|march[ée]|pin[n]acle|\bva[l]ue\b|pari(er|ez)?\b", T["titre"] + T["description"], re.I)
    assert T["x"].count("cote") == 1 and "sans aucune cote" in T["x"]
    post, _, rep = PF.PO.brouillon_x(T["x"], "Et vous ?").partition("↪️")
    assert "http" not in post and "source=x" in rep
    long = {**q, "question": "Qui gagne " + "Borussia Mönchengladbach – Internazionale Milano" * 2 + " ?", "affiche": "A – B"}
    assert len(VC.textes(long)["titre"]) <= 100
    h = VQ.page(q, str(R))
    assert "L’AFFICHE<b>DU SOIR</b>" in h and "★ Ligue des champions" in h and "UNE QUESTION" not in h
    assert not re.search(r"uefa|<img|<svg|background-image", h, re.I)                 # du texte et une étoile, aucun logo
    assert "UNE QUESTION<b>PAR JOUR</b>" in VQ.page({"etiquette": "x", "question": "q", "reponse": "r", "lignes": []}, str(R))   # 909 inchangé
    lg = PI.legende_foot(q["affiche"], "gamesetalgo.com/foot/ligue-des-champions", "cl-" + JOUR)
    assert not PI.MOTS_INTERDITS.search(lg) and "Real Madrid – Bayern Munich" in lg and "uefa" not in lg.lower()


class Coffre:
    def __init__(self, d=None):
        self.d = dict(d or {})

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, **_):
        self.d[k] = v


def test_video_passage_une_fois_les_jours_de_cl(tmp_path, monkeypatch):
    for k in ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID", "YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "IG_TOKEN", "IG_USER_ID"):
        monkeypatch.delenv(k, raising=False)
    rendus = []

    def rendre(q, racine, sortie):
        rendus.append(q["affiche"])
        pathlib.Path(sortie).write_bytes(b"mp4")

    cf = Coffre({VC.CLE_DOC: json.dumps(_soir()).encode()})
    apres = dt.datetime(2026, 12, 9, 14, 7, tzinfo=UTC)                 # 15 h 07 à Paris
    assert VC.passage(str(tmp_path), cf, apres, essai=True, journal=lambda *_: None, rendre=rendre) == "essai"
    assert VC.CLE_ETAT not in cf.d and (tmp_path / "videos" / "foot_cl.mp4").exists()         # un essai ne note rien
    assert VC.passage(str(tmp_path), cf, apres, journal=lambda *_: None, rendre=rendre) == "envoye"
    assert json.loads(cf.d[VC.CLE_ETAT])["jour"] == JOUR and json.loads(cf.d[VC.CLE_ETAT])["id"].startswith("CL:")
    assert VC.passage(str(tmp_path), cf, apres + dt.timedelta(hours=1), journal=lambda *_: None, rendre=rendre) == "deja"
    assert rendus == ["Real Madrid – Bayern Munich"] * 2
    # un jour sans Ligue des champions : ni vidéo ni état
    cf2 = Coffre({VC.CLE_DOC: json.dumps(doc([M("EL", "Lyon", "FC Porto")])).encode()})
    assert VC.passage(str(tmp_path), cf2, apres, journal=lambda *_: None, rendre=rendre) == "rien" and VC.CLE_ETAT not in cf2.d
    assert VC.passage(str(tmp_path), Coffre(), apres, journal=lambda *_: None, rendre=rendre) == "rien"
    # un mot interdit dans un nom : rien ne part, rien n'est rendu
    cf3 = Coffre({VC.CLE_DOC: json.dumps(doc([M("CL", "Va" + "lue", "Arsenal")])).encode()})
    assert VC.passage(str(tmp_path), cf3, apres, journal=lambda *_: None, rendre=rendre) == "interdit" and len(rendus) == 2


def test_instagram_foot_pose_la_video(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x" * 8)
    cf, envois = Coffre(), []
    code = PI.main(["", str(v), "foot", "cl-" + JOUR, "Real Madrid – Arsenal", "gamesetalgo.com/foot/ligue-des-champions"],
                   environ={"IG_TOKEN": "j", "IG_USER_ID": "1"}, cf=cf, maintenant=MATIN, poster=lambda u, l: envois.append((u, l)) or "R1")
    assert code == 0 and cf.d["site/algo/reels/foot.mp4"] == b"x" * 8 and "/reels/foot.mp4" in envois[0][0]
    assert json.loads(cf.d["prive/video/instagram_foot.json"])["jour"] == JOUR


# ------------------------------------------------------------------ branchements
def test_branchements_995():
    w = (R / ".github/workflows/video_question.yml").read_text(encoding="utf-8")
    assert w.splitlines()[0] == "name: Vidéo - question du jour (paquet 909)"
    for x in ("/foot/video_cl.py", "/foot/post_foot.py", "/simulateur/telegram_envoi.py", "/basket/post_offerts.py", "/scripts/video_question.py",
              "options: ['question', 'cl']", "SUJET: ${{ inputs.sujet }}", "foot/video_cl.py"):
        assert x in w, x
    for x in ("YT_REFRESH_TOKEN", "IG_TOKEN", "TELEGRAM_TOKEN", "R2_ENDPOINT"):
        assert f"{x}: ${{{{ secrets.{x} }}}}" in w                     # les mêmes secrets, jamais en clair
    for f in (".github/workflows/video_question.yml", ".github/workflows/foot_post_matin.yml"):
        for l in (R / f).read_text(encoding="utf-8").splitlines():
            if l.strip().startswith(("name:", "- name:")):
                assert ": " not in l.split("name:", 1)[1].strip(), l    # aucun « : » suivi d'un espace dans un nom
    k = (R / "workers/algo/worker.js").read_text(encoding="utf-8")
    # 1059 : la vidéo du soir de Ligue des champions n'est plus lancée par le cron, remplacée par la vidéo foot du jour
    assert "videoFootCL(env).catch(() => null)" not in k and "videoFootJour(env, (event && event.scheduledTime) || Date.now()).catch(() => null)" in k
    assert "export async function videoFootCL(" in k and "videoQuestion(env).catch(() => null)]));" in k
    assert "inputs: { essai: 'false', sujet: 'cl' }" in k and "notifsButsFoot(env, (divs) => footDirectCoupes(divs))" in k
    rx = re.search(r"export const REELS = /(.+?)/;", k).group(1).replace("\\/", "/")
    assert re.match(rx, "/reels/foot.mp4") and re.match(rx, "/reels/tennis.mp4") and not re.match(rx, "/reels/../x.mp4")
    n = (R / "workers/algo/notifs.js").read_text(encoding="utf-8")
    assert "export function liensCoupes(doc)" in n and "export async function notifsButsFoot(" in n
    h = (R / "algo/foot.html").read_text(encoding="utf-8")
    assert "function cleSuivi(m, c)" in h and "FAV.cles.has(cleSuivi(m, c)) ? '⭐ ' : ''" in h and "const k = cleSuivi(m, c)" in h and "const champ = `ft:eq:${v[0]}:${v[1]}`;" in h and "cp[k].clubs" in h
    for f in ("foot/video_cl.py", "foot/post_foot.py"):
        src = (R / f).read_text(encoding="utf-8")
        assert not re.search(r"march[ée]|pin[n]acle|\bva[l]ue\b", src, re.I), f
        assert not re.search(r"^\s*(import|from)\s+(yaml|PIL|sklearn|scipy)", src, re.M), f
