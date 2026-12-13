# -*- coding: utf-8 -*-
"""Paquets 953-958 : foot — ESPN (noms, résultats rapides, calendrier long, direct), pages par équipe et en anglais,
« Demande à l'algo », brouillon X du matin."""
import datetime as dt
import json
import os
import re
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import collecte_foot as CO  # noqa: E402
import espn_foot as ES  # noqa: E402
import pages_foot as PF  # noqa: E402
import previsions_foot as PV  # noqa: E402

TABLEAU = {"events": [
    {"id": "1", "competitions": [{"date": "2026-12-06T20:00Z", "status": {"type": {"state": "post", "completed": True, "shortDetail": "FT"}},
                                  "competitors": [{"homeAway": "home", "score": "2", "team": {"displayName": "Paris Saint-Germain"}},
                                                  {"homeAway": "away", "score": "1", "team": {"displayName": "Lyon"}}]}]},
    {"id": "2", "competitions": [{"date": "2026-12-13T16:00Z", "status": {"type": {"state": "post", "completed": True}},
                                  "competitors": [{"homeAway": "home", "score": "0", "team": {"displayName": "Lyon"}},
                                                  {"homeAway": "away", "score": "3", "team": {"displayName": "Paris Saint-Germain"}}]}]},
    {"id": "3", "competitions": [{"date": "2026-12-20T20:00Z", "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}},
                                  "competitors": [{"homeAway": "home", "team": {"displayName": "Paris Saint-Germain"}},
                                                  {"homeAway": "away", "team": {"displayName": "Lyon"}}]}]},
    {"id": "4", "competitions": [{"status": {"type": {}}, "competitors": []}]}]}


def test_lecture_espn_et_noms():
    ev = ES.lire(TABLEAU)
    assert [e["id"] for e in ev] == ["1", "2", "3"]
    assert ev[0]["fini"] and ev[0]["sd"] == 2 and ev[2]["etat"] == "pre" and ev[2]["sd"] is None
    fd = [["2026-12-06", "", "Paris SG", "Lyon", 2, 1], ["2026-12-13", "", "Lyon", "Paris SG", 0, 3]]
    t = ES.apprendre_noms(ev, fd)
    assert t == {"Paris Saint-Germain": "Paris SG", "Lyon": "Lyon"}
    assert ES.apprendre_noms(ev[:1], fd) == {}                               # vu une seule fois : pas retenu
    x = ES.traduire(ev[2], "F1", {"F1": t})
    assert x["dom_fd"] == "Paris SG" and x["date_fd"] == "2026-12-20"
    assert ES.traduire(ev[2], "F1", {"F1": {"Lyon": "Lyon"}}) is None
    assert ES.jour_londres("2026-07-14T23:30Z") == "2026-07-15"


def test_espn_main_sans_reseau(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    monkeypatch.setattr(ES, "F_NOMS", str(tmp_path / "noms_espn.json"))
    monkeypatch.setattr(ES, "F_RAPIDES", str(tmp_path / "rapides.json"))
    monkeypatch.setattr(ES, "F_CAL", str(tmp_path / "calendrier_espn.json"))
    assert ES.main(["--rapides"], get=lambda u: TABLEAU) == 0 and not (tmp_path / "rapides.json").exists()   # sans table
    json.dump({"F1": {"Paris Saint-Germain": "Paris SG", "Lyon": "Lyon"}}, open(tmp_path / "noms_espn.json", "w"))
    vu = []
    ES.main(["--rapides"], get=lambda u: vu.append(u) or (TABLEAU if "fra.1" in u else None))
    r = json.load(open(tmp_path / "rapides.json"))["resultats"]
    assert r == {"F1:2026-12-06:Paris SG:Lyon": [2, 1], "F1:2026-12-13:Lyon:Paris SG": [0, 3]}
    assert any("soccer/fra.1/scoreboard" in u for u in vu)


def test_calendrier_et_resultats_fusionnes(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    json.dump({"matchs": [["F1", "2026-12-20", "20:00", "Paris SG", "Lyon"]]}, open(tmp_path / "calendrier.json", "w"))
    json.dump({"matchs": [["F1", "2026-12-21", "20:00", "Paris SG", "Lyon"], ["F1", "2027-01-04", "15:00", "Lens", "Nice"]]},
              open(tmp_path / "calendrier_espn.json", "w"))
    cal = PV.calendrier()
    assert cal == [["F1", "2026-12-20", "20:00", "Paris SG", "Lyon"], ["F1", "2027-01-04", "15:00", "Lens", "Nice"]]
    json.dump({"resultats": {"F1:2026-12-20:Paris SG:Lyon": [1, 1]}}, open(tmp_path / "rapides.json", "w"))
    assert PV.resultats()["F1:2026-12-20:Paris SG:Lyon"] == [1, 1]


def _doc():
    demain = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    cal = [["F1", demain, "20:00", "Paris SG", "Le Mans"], ["F1", demain, "16:00", "Marseille", "Lyon"]]
    regs, hist = PV.reglages(), PV.historique()
    ms = PV.predire_div("F1", regs["F1"], cal, dt.date.today(), None, hist.get("F1"))
    off = PV.offerts_du_jour(ms, {}, demain)
    return ms, PV.versions(ms, [], regs, {}, hist, {}, off, "x"), off


def test_rho_reserve_au_detail():
    ms, V, off = _doc()
    assert all("rho" in m for m in V["plus"]["matchs"])
    assert all("rho" not in m for m in V["compte"]["matchs"] if m["id"] not in off)


def test_pages_equipes_et_anglais():
    _, V, _ = _doc()
    pages = PF.construire(V["libre"])
    assert any(k.startswith("foot/equipe/ligue-1-") for k in pages)
    assert "en/foot/bilan.html" in pages and "en/foot/ligue-1.html" in pages
    en = [k for k in pages if k.startswith("en/foot/match/")]
    assert en and all('<html lang="en">' in pages[k] for k in en)
    for k in en:                                                                  # aucun % de l'algo dans le HTML
        t = re.sub(r"<script.*?</script>", "", pages[k], flags=re.S)
        assert "free with an account" in t and "% · draw" not in t
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    rx = re.search(r"export const PAGES_FOOT = /(.+)/;", w).group(1).replace("\\/", "/")
    assert all(re.fullmatch(rx, "/" + k[:-5]) for k in pages if k.endswith(".html"))
    plan = pages["sitemap-foot.xml"]
    assert "https://gamesetalgo.com/en/foot/bilan" in plan and "/foot/equipe/" in plan


def test_page_direct_et_demande():
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert "fetch('/foot/direct.json'" in h and "function demande(m)" in h and "function grille(l, u, r)" in h


def test_brouillon_x_du_matin():
    import post_foot as PO
    ms, V, off = _doc()
    d = {**V["plus"], "offerts": off}
    t = PO.post(d, "", "")
    assert t and "Paris SG" in t and "https://gamesetalgo.com/foot" in t
    assert PO.PO.mots_interdits(t.replace("sans aucune cote", "")) == []
    b = PO.PO.brouillon_x(t, "Et vous, vous voyez quoi ce soir ?")
    post, reponse = b.split("↪️")
    assert "gamesetalgo.com" not in post and "gamesetalgo.com/foot" in reponse   # le lien dans la réponse
    assert PO.post({"matchs": [], "offerts": []}, "", "") is None


def test_workflows_953_958():
    W = os.path.join(R, ".github", "workflows")
    q = open(os.path.join(W, "foot_quotidien.yml"), encoding="utf-8").read()
    assert "espn_foot.py --noms" in q and "espn_foot.py --rapides" in q and "espn_foot.py --calendrier" in q
    assert q.index("espn_foot.py --rapides") < q.index("name: Publier les résultats")
    s = open(os.path.join(W, "foot_espn_sonde.yml"), encoding="utf-8").read()
    assert "espn_foot.py --sonde" in s and "workflow_dispatch" in s
    p = open(os.path.join(W, "foot_post_matin.yml"), encoding="utf-8").read()
    assert "foot/post_foot.py" in p and "/basket/post_offerts.py" in p and "/simulateur/telegram_envoi.py" in p
