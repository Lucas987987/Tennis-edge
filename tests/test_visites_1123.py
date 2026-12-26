# -*- coding: utf-8 -*-
"""Paquet 1123 (26/12/2026, Lucas : « fais le 3. Et surtout travaille pour faire des visites ») — le brouillon X du matin
dans la forme du bouton du site (comparé signe pour signe avec algo/foot.html, exécuté par node), la page « Pronostics foot
aujourd'hui », la nuit NBA et les liens de l'accueil. Données synthétiques, aucun réseau, rien d'écrit dans le dépôt."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("foot", "basket"):
    sys.path.insert(0, os.path.join(R, d))
import pages_foot as PG  # noqa: E402
import post_foot as PF  # noqa: E402
import post_offerts as PO  # noqa: E402

JOUR, HIER = "2026-12-26", "2026-12-25"
MAINTENANT = dt.datetime(2026, 12, 26, 8, 23, tzinfo=dt.timezone.utc)


def m(div, comp, debut, dom, ext, p, **k):
    return {"id": f"{div}:{debut[:10]}:{dom}:{ext}", "div": div, "comp": comp, "date": debut[:10], "debut": debut, "dom": dom,
            "ext": ext, "p": p, "buts": [1.6, 1.15], **k}


def q(a, n, b):
    return {"1n2": {"1": a, "N": n, "2": b}}


def doc():
    return {"offerts": [], "championnats": {}, "matchs": [
        m("E1", "Championship", "2026-12-26T12:30:00Z", "Bolton", "Burnley", {"plus1.5": 0.745}, buts=[2, 1.45]),
        m("E0", "Premier League", "2026-12-26T12:30:00Z", "Aston Villa", "Leeds", q(0.555, 0.24, 0.205), scores=[[2, 1, 0.1]], offert=True),
        m("E0", "Premier League", "2026-12-26T20:00:00Z", "Newcastle", "Man City", q(0.36, 0.26, 0.38), scores=[[1, 1, 0.1]]),
        m("CL", "Champions", "2026-12-26T20:00:00Z", "Lens", "FC Porto", q(0.335, 0.33, 0.335)),
        m("E0", "Premier League", "2026-12-26T08:00:00Z", "Commence", "Deja", q(0.5, 0.3, 0.2)),
        m("E0", "Premier League", "2026-12-27T14:00:00Z", "Demain", "Apres", q(0.5, 0.25, 0.25)),
        m("F1", "Ligue 1", "2026-12-25T20:00:00Z", "Lens", "Nice", q(0.6, 0.2, 0.2), fini=True, score=[2, 0]),
        m("F1", "Ligue 1", "2026-12-25T18:00:00Z", "Lyon", "Metz", q(0.6, 0.2, 0.2), fini=True, score=[0, 0]),
        m("F2", "Ligue 2", "2026-12-25T18:00:00Z", "Caen", "Pau", {"btts": 0.45}, fini=True, score=[1, 0])]}


def texte_du_site(matchs):
    js = """const fs=require('fs'),vm=require('vm');const H=fs.readFileSync(process.argv[1],'utf8'),M=JSON.parse(fs.readFileSync(0,'utf8'));
const bloc=H.slice(H.indexOf('const PXJ = {'),H.indexOf('/* 1122-fin */')),vu=H.slice(H.indexOf('function vuJuste(m) {'),H.indexOf('function carte(m) {'));
const T='2026-12-26T08:23:00Z';class F extends Date{constructor(...a){super(...(a.length?a:[T]));}static now(){return Date.parse(T);}}
const c=vm.createContext({Date:F,D:{matchs:M},E:{comp:''},ADMIN_V:true,document:{addEventListener(){}},$:()=>null,rend(){},debut:m=>new F(m.debut),esc:String,tx:f=>f,
principal:m=>m.p?(m.p['1n2']?'1n2':Object.keys(m.p)[0]):null,encodeURIComponent});vm.runInContext(vu+bloc+';globalThis.T=pxjTexte(false);',c);process.stdout.write(c.T);"""
    return subprocess.run(["node", "-e", js, os.path.join(R, "algo", "foot.html")], input=json.dumps(matchs), capture_output=True, text=True, check=True).stdout


@pytest.mark.skipif(not shutil.which("node"), reason="node absent")
def test_meme_texte_que_le_bouton_du_site():
    assert PF.post_jour(doc(), JOUR, HIER, MAINTENANT) == texte_du_site(doc()["matchs"])


def test_forme_du_post():
    t = PF.post_jour(doc(), JOUR, HIER, MAINTENANT)
    assert t.startswith("⚽ FOOT AUJOURD'HUI : 4 MATCHS PASSÉS À L'ALGO\n\n💪 Le plus net : Aston Villa à 56 % contre Leeds\n")
    assert "🔥 Le plus de buts : Bolton – Burnley, 3,5 attendus" in t and "🏟️ Ligue des champions (en rodage) (heure de Paris)" in t
    assert "🕗 13h30 · Aston Villa 🆚 Leeds\n   🎯 56 % – nul 23 % – 21 % · 2,8 buts attendus" in t
    assert "📋 Hier : 2 pronostics justes sur 3" in t and "foot?source=x&p=foot-1226" in t
    assert "Commence" not in t and "Demain" not in t and not PO.mots_interdits(t)
    assert PF.post_jour({"matchs": []}, JOUR, HIER, MAINTENANT) is None


def test_un_seul_message_les_grands_samedis():
    d = doc()
    d["matchs"] += [m("F2", "Ligue 2", "2026-12-26T19:00:00Z", f"Domicile {i}", f"Exterieur {i}", q(0.5, 0.3, 0.2)) for i in range(60)]
    t = PF.post_jour(d, JOUR, HIER, MAINTENANT)
    assert len(t) <= PF.LONG_TG and "60 autres matchs sur le site" in t and "Aston Villa 🆚 Leeds" in t and "Domicile 3 " not in t


def test_deux_brouillons_le_post_puis_le_radar():
    d = doc()
    assert [x[0][:18] for x in PF.brouillons_du_matin(d, JOUR, HIER, MAINTENANT)] == ["🐦 Post X du matin "]
    d["radar"] = {"cartes": [{"id": "a", "m": "a", "debut": "2026-12-26T20:00Z", "dom": "Lens", "ext": "FC Porto", "p": 0.8, "lib": {"fr": "Plus de 1,5 but"}}]}
    B = PF.brouillons_du_matin(d, JOUR, HIER, MAINTENANT)
    assert len(B) == 2 and "Radar" in B[1][1] and "Radar" not in B[0][1]
    assert PF.brouillons_du_matin({"matchs": [], "offerts": []}, JOUR, HIER, MAINTENANT) == []


def test_page_du_jour(monkeypatch):
    monkeypatch.setattr(PG, "lignes_saison", lambda *a: [])
    for L in ("fr", "en"):
        c, h = PG.page_du_jour(doc()["matchs"], "2627", dt.date(2026, 12, 26), L)
        assert c == "/foot/pronostics-aujourd-hui"
        titre = re.search(r"<title>(.*?)</title>", h).group(1)
        assert ("Pronostics foot aujourd" if L == "fr" else "Football predictions today") in titre and len(titre) < 110
        assert "Aston Villa 56" in h                                         # offert : ouvert à tous
        assert "Newcastle 36" not in h and "38 %" not in h and "38%" not in h      # les autres : jamais le % avant le match
        assert ("Pronostics justes : 2 sur 3" if L == "fr" else "Right predictions: 2 out of 3") in h
        assert not re.search(r"\b(cotes? de|parier|bookmaker|march[ée]s?)\b", h.split("<footer>")[0], re.I)
    c, h = PG.page_du_jour(doc()["matchs"], "2627", dt.date(2026, 12, 24), "fr")
    assert "Pas de match aujourd" in h and "Pronostics foot du samedi 26" in h and "aujourd&#x27;hui (" not in h
    assert "Pas de match annoncé" in PG.page_du_jour([], "2627", dt.date(2026, 12, 24), "fr")[1]


def test_route_liens_et_plan():
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    assert "pronostics-aujourd-hui|radar)$/" in w and "${SITE_OFFICIEL}/foot/pronostics-aujourd-hui" in w
    i = open(os.path.join(R, "algo", "index.html"), encoding="utf-8").read()
    for k, u in (("lg_jt", "/tennis-predictions-today"), ("lg_jf", "/foot/pronostics-aujourd-hui"), ("lg_jn", "/nba/matchs")):
        assert f'<a href="{u}" data-t="{k}">' in i and len(re.findall(rf"(?<![\w\"]){k}:\"", i)) == 2 and f'"{k}":"' in i
    f = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert f.count('href="/foot/pronostics-aujourd-hui"') == 2 and "gsa_origine" in f


def test_nba_cette_nuit(monkeypatch):
    sys.path.insert(0, os.path.join(R, "basket", "nba"))
    import pages_nba as N
    monkeypatch.setattr(N, "ligne_venir", lambda x, L="fr": f"<li>{x['id']}</li>")
    V = [{"id": "soir", "date": "2026-12-26", "heure": "21:00"}, {"id": "nuit", "date": "2026-12-27", "heure": "01:30"},
         {"id": "apres", "date": "2026-12-27", "heure": "21:00"}]
    h = N.index_matchs([], V, 2026, "2026-12-26")
    a, b = h.index("Cette nuit en NBA"), h.index("À venir</h2>")
    assert a < h.index("<li>soir") < h.index("<li>nuit") < b < h.index("<li>apres") and h.count("<li>nuit") == 1
    assert "cette nuit" in re.search(r"<title>(.*?)</title>", h).group(1)
