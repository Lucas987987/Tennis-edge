# -*- coding: utf-8 -*-
"""Paquets 949-951 : foot — trois versions (Plus, compte, libre), suivi, bilan, fiabilité, retrait, page, pages Google."""
import datetime as dt
import json
import os
import re
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import previsions_foot as PV  # noqa: E402
import pages_foot as PF  # noqa: E402

DEMAIN = (dt.date.today() + dt.timedelta(days=1)).isoformat()
CAL = [["F1", DEMAIN, "20:00", "Paris SG", "Le Mans"], ["F1", DEMAIN, "16:00", "Marseille", "Lyon"],
       ["E0", DEMAIN, "15:00", "Arsenal", "Liverpool"], ["I1", DEMAIN, "19:45", "Inter", "Milan"],
       ["F1", DEMAIN, "18:00", "Lens", "Club Jamais Vu"]]


def _matchs():
    regs, hist = PV.reglages(), PV.historique()
    ms = []
    for d in regs:
        ms += PV.predire_div(d, regs[d], CAL, dt.date.today(), None, hist.get(d))
    return regs, hist, ms


def test_heure_de_londres_en_utc():
    assert PV.debut_utc("2027-01-10", "20:00") == "2027-01-10T20:00Z"      # hiver : Londres = UTC
    assert PV.debut_utc("2027-05-10", "20:00") == "2027-05-10T19:00Z"      # été : Londres = UTC+1
    assert PV.debut_utc("2027-05-10", "") == "2027-05-10T11:00Z"


def test_versions_sans_fuite():
    regs, hist, ms = _matchs()
    assert len(ms) == 5 and all(m["fiab"] is None or 0 <= m["fiab"] <= 100 for m in ms)
    suivi = PV.suivre({}, ms, "2000-01-01T00:00Z", {})
    off = PV.offerts_du_jour(ms, suivi, DEMAIN)
    assert len(off) == 2 and all(o.startswith("F1:") for o in off)            # la Ligue 1 d'abord
    assert PV.offerts_du_jour(list(reversed(ms)), suivi, DEMAIN) == off       # stables dans la journée
    fini = [{"id": "F1:2026-01-01:A:B", "div": "F1", "comp": "Ligue 1", "date": "2026-01-01", "heure": "", "fini": True,
             "debut": "2026-01-01T12:00Z", "dom": "A", "ext": "B", "score": [1, 0], "buts": [1.2, 0.9],
             "p": {"1n2": {"1": .5, "N": .3, "2": .2}, "plus2.5": .5}, "fiab": 80}]
    V = PV.versions(ms, fini, regs, {}, hist, {}, off, "x")
    assert {V[k]["acces"] for k in V} == {"plus", "compte", "libre"}
    for m in V["compte"]["matchs"]:
        if m["id"] not in off:
            assert "buts" not in m and "scores" not in m and "fiab" not in m and len(m.get("p", {})) <= 1, m
    for m in V["libre"]["matchs"]:
        if m.get("fini"):
            assert set(m["p"]) == {"1n2"} and "buts" not in m
        elif m["id"] in off:
            assert m.get("offert") and "buts" in m
        else:
            assert "p" not in m and "buts" not in m
    assert all("_nv" not in m for v in V.values() for m in v["matchs"])
    n954 = PV.nouveaux_954()                                                   # 954 : + les nouveaux pronostics publiables
    assert all(set(m["p"]) <= set(regs[m["div"]]["publiables"]) | set(n954.get(m["div"], {}).get("publiables", []))
               for m in V["plus"]["matchs"] if not m.get("fini"))


def test_suivi_fige_au_coup_d_envoi():
    _, _, ms = _matchs()
    m = ms[0]
    s = PV.suivre({}, [m], "2000-01-01T00:00Z", {})
    assert s[m["id"]]["p"] == m["p"] and s[m["id"]]["nv"]
    m2 = {**m, "p": {"1n2": {"1": .1, "N": .1, "2": .8}}}
    s = PV.suivre(s, [m2], "2999-01-01T00:00Z", {m["id"]: [2, 0]})        # après le coup d'envoi : rien ne bouge
    assert s[m["id"]]["p"] == m["p"] and s[m["id"]]["score"] == [2, 0]


def test_bilan_et_retrait():
    s = {f"F1:{i}": {"div": "F1", "date": "2026-01-01", "debut": "x", "p": {"plus2.5": .9, "1n2": {"1": .6, "N": .25, "2": .15}},
                     "nv": {"plus2.5": .5, "1": .45, "N": .27, "2": .28}, "score": [1, 0]} for i in range(310)}
    b = PV.bilan_direct(s)["F1"]
    assert b["n"] == 310 and not b["rodage"] and b["favori_gagne"] == 100.0
    r = PV.retraits(s)
    assert r == {"F1": ["plus2.5"], "_paliers": {"F1:plus2.5": 300, "F1:1n2": 300}}   # 0,9 de plus de 2,5, toujours 1-0
    assert PV.retraits({}, r) == r                                           # un retrait reste acquis
    assert PV.retraits({k: v for k, v in list(s.items())[:299]}) == {}       # sous 300 matchs : rien
    # revue 949 : jugé une fois par palier de 100, pas à chaque passage
    sain = {k: {**v, "p": {"plus2.5": .5}, "nv": {"plus2.5": .5}} for k, v in s.items()}
    r2 = PV.retraits(sain)
    assert r2 == {"_paliers": {"F1:plus2.5": 300}}
    assert PV.retraits(s, r2) == {"_paliers": {"F1:plus2.5": 300, "F1:1n2": 300}}   # palier déjà jugé : pas de retrait
    sans_1n2 = {k: {**v, "p": {"btts": .5}} for k, v in s.items()}
    b = PV.bilan_direct(sans_1n2)["F1"]
    assert b["n"] == 310 and not b["rodage"] and b["n_1n2"] == 0 and "favori_gagne" not in b


def test_note_de_fiabilite():
    h = {"fiabilite": {"marche": "1n2", "tranches": [{"tranche": "50-60", "n": 300, "annonce": 55.0, "realise": 52.0}]}}
    p = {"1n2": {"1": .55, "N": .25, "2": .2}}
    assert PV.note_fiabilite(h, p, "1n2", 10, False) == 88
    assert PV.note_fiabilite(h, p, "1n2", 2, True) == 88 - 16 - 5
    assert PV.note_fiabilite(h, {"1n2": {"1": .75, "N": .15, "2": .1}}, "1n2", 10, False) == 68   # tranche absente
    assert PV.note_fiabilite({}, p, "1n2", 10, False) is None


def test_pages_google_sans_pourcentage_a_venir():
    regs, hist, ms = _matchs()
    suivi = PV.suivre({}, ms, "2000-01-01T00:00Z", {})
    off = PV.offerts_du_jour(ms, suivi, DEMAIN)
    V = PV.versions(ms, [], regs, {}, hist, {}, off, "x")
    pages = PF.construire(V["libre"])
    venir = [k for k in pages if k.startswith("foot/match/")]
    assert len(venir) == 5 and "foot/bilan.html" in pages and "sitemap-foot.xml" in pages
    for k in venir:
        t = re.sub(r"<script.*?</script>", "", pages[k], flags=re.S)
        assert "Le % de l'algo" in t and "gratuit avec un compte" in t
        for m in V["plus"]["matchs"]:                                       # aucun % de l'algo dans le HTML
            if PF.chemin_match(m)[1:] + ".html" == k and "1n2" in m["p"]:
                for v in m["p"]["1n2"].values():
                    assert f"{round(100 * v)} % · nul" not in t
        assert "cote" not in t.lower().replace("aucune cote", "")
    worker = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    rx = re.search(r"export const PAGES_FOOT = /(.+)/;", worker).group(1).replace("\\/", "/")
    for k in pages:
        if k.endswith(".html"):
            assert re.fullmatch(rx, "/" + k[:-5]), k


def test_page_foot_et_accueil():
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert "fetch('/foot.json'" in h and "LIBRE()" in h and "blocCompte" in h
    assert "marché" not in h.lower() and "pinnacle" not in h.lower()
    i = open(os.path.join(R, "algo", "index.html"), encoding="utf-8").read()
    assert '<a href="/foot" id="mn-foot"' in i and 'class="hero-carte hc-foot" href="/foot"' in i
    assert i.count("hcb_foot:'Foot'") == 1 and i.count("hcb_foot:'Football'") == 1


def test_worker_foot():
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    assert "'/foot': 'foot.html'" in w and "'/foot.json': 'foot.json'" in w
    assert "'/foot.json': 'foot_libre.json'" in w and "'/foot.json': 'foot_compte.json'" in w
    assert "sitemap-foot.xml" in w


def test_workflow_pages_foot():
    y = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    assert "previsions_foot.py --local /tmp/foot --r2" in y and "pages_foot.py /tmp/foot" in y
    assert "/basket/pages_basket.py" in y and "/scripts/indexnow.py" in y


def test_revue_949_offerts_compte_reports():
    regs, hist, ms = _matchs()
    suivi = {}
    off1 = PV.offerts_du_jour(ms[:1], suivi, DEMAIN)                          # calendrier incomplet au 1er passage
    assert len(off1) == 1
    off2 = PV.offerts_du_jour(ms, suivi, DEMAIN)
    assert len(off2) == 2 and off2[0] == off1[0]                              # complété, le premier gardé
    assert PV.offerts_du_jour([], {}, DEMAIN) == [] and "_offerts" not in {} # rien de figé à vide
    V = PV.versions(ms, [], regs, {}, hist, {}, off2, "x")
    for m in V["compte"]["matchs"]:
        if m["id"] in off2:
            assert m.get("offert") and "buts" in m and not m.get("verrou")   # un offert est entier, compte compris
    # match reporté : la nouvelle date remplace l'ancienne entrée ; un résultat décalé est relié
    m = ms[0]
    s = PV.suivre({}, [m], "2000-01-01T00:00Z", {})
    lendemain = (dt.date.fromisoformat(m["date"]) + dt.timedelta(days=1)).isoformat()
    m2 = {**m, "id": f"{m['div']}:{lendemain}:{m['dom']}:{m['ext']}", "date": lendemain}
    s = PV.suivre(s, [m2], "2000-01-01T00:00Z", {})
    assert m["id"] not in s and m2["id"] in s
    s = PV.suivre(s, [], "2999-01-01T00:00Z", {f"{m['div']}:{m['date']}:{m['dom']}:{m['ext']}": [3, 1]})
    assert s[m2["id"]]["score"] == [3, 1]


def test_revue_949_coffre_illisible():
    src = open(os.path.join(R, "foot", "previsions_foot.py"), encoding="utf-8").read()
    assert "illisible au coffre : arrêt sans rien écrire" in src


def test_952_suivi_du_premier_passage():
    """Le premier passage (947/948) a écrit {date, p, buts} : le 949 ne doit pas planter dessus."""
    ancien = {"F1:2026-12-14:Paris SG:Le Mans": {"date": "2026-12-14", "p": {"1n2": {"1": .7, "N": .2, "2": .1}}, "buts": [2.1, .8]}}
    s = PV.migrer(ancien)
    v = s["F1:2026-12-14:Paris SG:Le Mans"]
    assert v["div"] == "F1" and v["dom"] == "Paris SG" and v["ext"] == "Le Mans" and v["debut"] == "2026-12-14T12:00Z"
    s = PV.suivre(s, [], "2026-12-15T00:00Z", {"F1:2026-12-14:Paris SG:Le Mans": [2, 0]})
    assert s["F1:2026-12-14:Paris SG:Le Mans"]["score"] == [2, 0]
    assert PV.bilan_direct(s)["F1"]["n"] == 1 and PV.retraits(s) == {}
    assert len(PV.termines(s, dt.date(2026, 12, 15), "2026-12-15T00:00Z")) == 1


def test_968_page_foot_publiee_et_haut_de_page():
    """968 : foot.html était absent de la liste des fichiers publiés par « Deploy Pages » (page « indisponible »)."""
    y = open(os.path.join(R, ".github", "workflows", "pages.yml"), encoding="utf-8").read()
    assert "cp algo/foot.html _site/algo/" in y
    i = open(os.path.join(R, "algo", "index.html"), encoding="utf-8").read()
    assert '<a class="arena-nav foot-nav" id="b-foot" href="/foot" data-t="foot_btn">⚽ Foot</a>' in i
    assert '<a href="/foot" data-t="lg_foot">Foot</a>' in i
