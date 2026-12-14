# -*- coding: utf-8 -*-
"""Paquet 983 : foot — les Coupes d'Europe, version 2 (nouveaux championnats, repli des équipes inconnues, modèle
recalé appris sur l'apprentissage seulement, publication « en rodage », production, page)."""
import copy
import datetime as dt
import gzip
import json
import math
import os
import re
import subprocess
import sys

import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import collecte_foot as CO  # noqa: E402
import coupes_v2_foot as C2  # noqa: E402
import espn_foot as ES  # noqa: E402
import etude_coupes_foot as EC  # noqa: E402
import etude_coupes_v2_foot as E2  # noqa: E402
import modele_foot as MO  # noqa: E402
import previsions_foot as PV  # noqa: E402

SAISONS = ["1011", "1112", "1213", "1314", "1415", "1516", "1617"]
APP, JUG = SAISONS[1:5], SAISONS[5:]
INTERDITS = ("cote", "marché", "pinnacle", "value")


# ------------------------------------------------------------------ 1. le lecteur « new leagues »
CSV_AUT = ("﻿Country,League,Season,Date,Time,Home,Away,HG,AG,Res,PH,PD,PA,MaxH,MaxD,MaxA,AvgH,AvgD,AvgA\n"
           "Austria,Bundesliga,2012/2013,21/07/2012,15:00,Salzburg,Sturm Graz,2,0,H,1.44,4.61,7.77,1.5,4.7,8.1,1.42,4.3,7.1\n"
           "Austria,Bundesliga,2012/2013,22/07/2012,,Rapid Vienna,Wacker Innsbruck,4,0,H,1.39,4.6,8.5,1.4,4.8,9,1.37,4.4,7.9\n"
           "Austria,Bundesliga,2012/2013,22/07/2012,,Rapid Vienna,Wacker Innsbruck,4,0,H,1.39,4.6,8.5,1.4,4.8,9,1.37,4.4,7.9\n"
           "Austria,Bundesliga,2019/2020,01/07/2020,18:30,Salzburg,Rapid Vienna,3,1,H,1.3,5.5,9,1.3,5.6,9.5,1.28,5.4,8.8\n"
           "Austria,Bundesliga,2012/2013,pas une date,15:00,Salzburg,Admira,1,1,D,2,3,4,2,3,4,2,3,4\n"
           "Austria,Bundesliga,2012/2013,29/07/2012,15:00,Salzburg,,1,1,D,2,3,4,2,3,4,2,3,4\n"
           "Austria,Bundesliga,2012/2013,30/07/2012,15:00,Ried,Admira,,,,2.5,3.2,2.9,2.5,3.2,2.9,2.5,3.2,2.9\n")
CSV_NOR = ("Country,League,Season,Date,Time,Home,Away,HG,AG,Res,PH,PD,PA\n"
           "Norway,Eliteserien,2025,30/03/2025,17:00,Bodo Glimt,Molde,3,2,H,1.5,4.4,6.1\n"
           "Norway,Eliteserien,2025,10/08/2025,17:00,Molde,Bodo Glimt,0,1,A,2.9,3.5,2.4\n")
CSV_VARIANTE = "Date,HomeTeam,AwayTeam,FTHG,FTAG,B365H\n05/08/2023,Cluj,Rapid,2,2,1.9\n"       # autres en-têtes, sans Season


def test_lecteur_new_leagues_tolerant_et_sans_cote():
    s = CO.lire_csv_nouveau(CSV_AUT)
    assert sorted(s) == ["1213", "1920"]                              # « 2019/2020 » reste 1920 même joué en juillet
    assert len(s["1213"]) == 2                                        # doublon, date illisible, équipe vide, score vide : écartés
    assert s["1213"][0] == ["2012-07-21", "15:00", "Salzburg", "Sturm Graz", 2, 0] + [None] * 12
    assert s["1213"][1][1] == "" and len(s["1213"][1]) == 18
    plat = json.dumps(s)
    for v in ("1.44", "4.61", "7.77", "8.5", "Austria", '"H"'):
        assert v not in plat, v                                       # aucune cote, aucune colonne en trop
    n = CO.lire_csv_nouveau(CSV_NOR)                                  # année civile : la saison de la date, bascule en juillet
    assert sorted(n) == ["2425", "2526"] and n["2425"][0][2:6] == ["Bodo Glimt", "Molde", 3, 2]
    v = CO.lire_csv_nouveau(CSV_VARIANTE)
    assert v == {"2324": [["2023-08-05", "", "Cluj", "Rapid", 2, 2] + [None] * 12]}
    assert CO.lire_csv_nouveau("") == {} and CO.lire_csv_nouveau("n'importe quoi\n1,2,3\n") == {}
    assert CO.lire_csv_nouveau("Date,Home,Away\n05/08/2023,A,B\n") == {}     # colonnes de score absentes : rien, sans erreur
    # le format écrit est celui des autres championnats : le modèle le lit tel quel
    ch = MO.Championnat({"saisons": s})
    assert ch.equipes_saison["1213"] == {"Salzburg", "Sturm Graz", "Rapid Vienna", "Wacker Innsbruck"}


def test_collecte_des_nouveaux_championnats(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))
    vus = []

    def faux(code):
        vus.append(code)
        if code == "AUT":
            return CSV_AUT
        if code == "NOR":
            return CSV_NOR
        if code == "SWE":
            return "page introuvable"
        raise RuntimeError("hors ligne")
    monkeypatch.setattr(CO, "telecharger_nouveau", faux)
    assert CO.main(["--nouveaux"]) == 0
    assert vus == list(CO.DIVS_NOUVEAUX) and len(CO.DIVS_NOUVEAUX) == 10
    assert "2/10 lus" in capsys.readouterr().out
    assert sorted(os.listdir(tmp_path)) == ["AUT.json.gz", "NOR.json.gz"]
    brut = gzip.open(tmp_path / "AUT.json.gz", "rt", encoding="utf-8").read()
    assert "1.44" not in brut and "PH" not in brut and CO.charger("AUT")["saisons"]["1213"][0][2] == "Salzburg"
    # jamais publiés, et les championnats déjà suivis ne changent pas
    assert set(CO.DIVS_NOUVEAUX).isdisjoint(CO.DIVS) and set(CO.DIVS_NOUVEAUX).isdisjoint(CO.DIVS_DONNEES)
    assert list(CO.DIVS) == ["F1", "E0", "D1", "I1", "SP1", "F2", "E1"] and len(CO.DIVS_DONNEES) == 6
    assert CO.URL_NOUVEAU.format(code="AUT") == "https://www.football-data.co.uk/new/AUT.csv"


def test_espn_codes_a_confirmer(monkeypatch, capsys):
    assert set(ES.LIGUES_NOUVELLES) == set(CO.DIVS_NOUVEAUX)
    assert all(ES.LIGUES_DONNEES[d] == s for d, s in ES.LIGUES_NOUVELLES.items())
    assert ES.LIGUES_NOUVELLES["AUT"] == "aut.1" and ES.LIGUES_NOUVELLES["NOR"] == "nor.1"
    assert ES.LIGUES == {"F1": "fra.1", "E0": "eng.1", "D1": "ger.1", "I1": "ita.1", "SP1": "esp.1", "F2": "fra.2", "E1": "eng.2"}
    # un code refusé : une seule lecture, et le choix plage / mois / jour des autres n'est pas faussé
    ES.reinitialiser()
    vus = []
    assert ES.slug_ok("pol.1", lambda u: vus.append(u) or None) is False
    assert ES.slug_ok("pol.1", lambda u: vus.append(u) or None) is False and len(vus) == 1
    assert ES.FORMAT == {"plage": None, "mois": None}
    assert ES.slug_ok("nor.1", lambda u: {"events": []}) is True and ES.slug_ok("fra.1", lambda u: 1 / 0) is True
    # la sonde liste les nouveaux codes, refusés compris
    ES.reinitialiser()
    ES.main(["--sonde"], get=lambda u: None if ("swe.1" in u or "rou.1" in u) else {"events": []})
    out = capsys.readouterr().out
    for d, s in ES.LIGUES_NOUVELLES.items():
        assert re.search(rf"^{d}\s+{re.escape(s)}\s", out, flags=re.M), d
    assert re.search(r"^SWE\s+swe\.1\s+CODE REFUSÉ", out, flags=re.M) and re.search(r"^AUT\s+aut\.1\s+0 matchs", out, flags=re.M)
    ES.reinitialiser()


# ------------------------------------------------------------------ un monde fabriqué
def _monde(tricher: bool = False):
    """Deux championnats connus (E0 = référence, ZZ plus fort), huit équipes sans championnat (plus faibles), deux
    coupes fictives. tricher = True : les scores des saisons de JUGEMENT sont remplacés (ils ne doivent rien changer à
    ce qui est appris)."""
    rng = np.random.default_rng(983)
    forces, docs = {}, {}
    for div, pre in (("E0", "Alpha"), ("ZZ", "Zeta")):
        eq = [f"{pre} {k:02d}" for k in range(10)]
        a, d = rng.normal(0, 0.3, 10), rng.normal(0, 0.3, 10)
        a, d = a - a.mean(), d - d.mean()
        forces[div] = {e: (a[k], d[k]) for k, e in enumerate(eq)}
        saisons = {}
        for s in SAISONS:
            j0, lignes, t = dt.date(2000 + int(s[:2]), 8, 14), [], 0
            for i in range(10):
                for j in range(10):
                    if i != j:
                        jour = j0 + dt.timedelta(days=(t % 36) * 7 + 5)
                        t += 1
                        x, y = rng.poisson(np.exp(0.35 + a[i] - d[j])), rng.poisson(np.exp(0.1 + a[j] - d[i]))
                        lignes.append([jour.isoformat(), "", eq[i], eq[j], int(x), int(y)] + [None] * 12)
            saisons[s] = lignes
        docs[div] = {"div": div, "saisons": saisons}
    loin = {f"Lointain {k:02d}": (-0.4 + rng.normal(0, 0.25), -0.4 + rng.normal(0, 0.25)) for k in range(8)}
    niveau = {"E0": 0.0, "ZZ": 0.4}
    pool = [("E0", e) for e in forces["E0"]] + [("ZZ", e) for e in forces["ZZ"]] + [(None, e) for e in loin]

    def force(t):
        if t[0] is None:
            return loin[t[1]]
        a, d = forces[t[0]][t[1]]
        return a + niveau[t[0]], d + niveau[t[0]]

    def espn(t):
        return t[1] if t[0] is None else ("Club " + t[1] if t[0] == "E0" else "FC " + t[1].replace("Zeta", "Zéta"))
    table = {"E0": {"Club " + e: e for e in forces["E0"]}}
    matchs, n = {"CA": {}, "CB": {}}, 0
    for s in SAISONS[1:]:
        j0 = dt.date(2000 + int(s[:2]), 9, 15)
        for c in ("CA", "CB"):
            for k in range(240):
                jour = j0 + dt.timedelta(days=(k % 34) * 7 + 1)
                i, j = rng.choice(len(pool), 2, replace=False)
                (aa, da), (ab, db) = force(pool[i]), force(pool[j])
                x, y = rng.poisson(np.exp(0.25 + aa - db)), rng.poisson(np.exp(0.05 + ab - da))
                if tricher and s in JUG:
                    x, y = y + 3, 0
                n += 1
                matchs[c][str(n)] = [f"{jour.isoformat()}T19:00Z", espn(pool[i]), espn(pool[j]), int(x), int(y), "post"]
    matchs["CA"]["annule"] = ["2015-10-06T19:00Z", "Lointain 01", "Lointain 02", 5, 5, "annule"]
    return docs, table, {"jusqua": {}, "matchs": matchs}


_MEMO: dict = {}


def _etude(tricher: bool = False):
    if tricher not in _MEMO:
        docs, table, coupes = _monde(tricher)
        chs = {d: MO.Championnat(doc) for d, doc in docs.items()}
        reg = {d: dict(EC.REGLAGE_DONNEES) for d in chs}
        journal = []
        r = E2.etudier(chs, reg, table, coupes, coupes={"CA": "Coupe A", "CB": "Coupe B"}, herite={"CB": "CA"},
                       apprentissage=APP, jugement=JUG, moities=(["1516"], ["1617"]), plis=SAISONS[3:5],
                       divs_avant=["E0", "ZZ"], naif_secours="CA", journal=journal.append)
        _MEMO[tricher] = (r, chs, reg, table, coupes, docs, journal)
    return _MEMO[tricher]


# ------------------------------------------------------------------ 2. le repli des équipes inconnues
def test_repli_inconnus_couverture_avant_apres():
    r, _chs, _reg, _table, _coupes, _docs, journal = _etude()
    for c in ("CA", "CB"):
        cj = r["coupes"][c]["couverture_jugement"]
        assert cj["joues"] == 480 and cj["juges"] == 480 and cj["taux"] == 1.0            # après : tous les matchs
        assert 150 < cj["juges_avant"] < 330 and cj["taux_avant"] < 0.7                   # avant : deux équipes connues seulement
        un = r["coupes"][c]["pronostics"]["1n2"]
        assert un["n"] == 480 and un["gain"] > 0.05 and un["avec_equipe_inconnue"]["n"] == 480 - cj["juges_avant"]
        assert un["avec_equipe_inconnue"]["gain"] > 0.02                                  # prévisibles, et mieux que le naïf
        assert un["perimetre_966"]["n"] == cj["juges_avant"]
    assert r["coupes"]["CA"]["couverture"]["1516"]["joues"] == 240                        # le match annulé est exclu
    inc = r["parametres"]["decalages"][C2.INCONNU]
    assert inc["att"] < -0.15 and inc["def"] < -0.1 and inc["n"] > 500                    # niveau « inconnu » appris, plus faible
    assert 0.2 < r["parametres"]["decalages"]["ZZ"]["att"] < 0.6 and r["parametres"]["decalages"]["E0"]["att"] == 0.0
    assert r["parametres_forme"]["decalages"][C2.INCONNU]["att"] < 0 and r["k_forme"] == 6.0
    txt = "\n".join(journal)
    assert "v2 recalé" in txt and "v2 brut" in txt and "avant, critère du 966" in txt and "« inconnue »" in txt


def test_forme_de_coupe_fort_retrecissement():
    assert C2.forme([]) == (0.0, 0.0)
    a, d = C2.forme([(3, 0, 1.0, 1.0)])                                # un 3-0 là où 1-1 était attendu
    assert 0 < a < math.log(3) / 2 and 0 < d < 0.2                     # dans le bon sens, très rétréci
    assert abs(a - math.log(9 / 7)) < 1e-12 and abs(d + math.log(6 / 7)) < 1e-12
    gros = C2.forme([(3, 0, 1.0, 1.0)] * 40)
    assert gros[0] > 0.9 and gros[1] > 1.2                             # beaucoup de matchs : la forme s'exprime
    p0 = {"coupes": {"C": {"c": 0.0, "h": 0.2}}, "decalages": {C2.INCONNU: {"att": -0.3, "def": -0.3}}, "rho": 0.0}

    def ligne(o, s, dom, ext, x, y):
        return {"coupe": "C", "s": s, "L": o - dt.date.fromordinal(o).weekday(), "o": o, "x": x, "y": y,
                "dom0": (C2.INCONNU, 0.0, 0.0), "ext0": ("E0", 0.1, 0.1), "dom": (C2.INCONNU, 0.0, 0.0),
                "ext": ("E0", 0.1, 0.1), "idd": (C2.INCONNU, dom), "ide": ("E0", ext), "ko": False, "retour": False,
                "connus": 1, "avant": False}
    j = dt.date(2020, 9, 15).toordinal()
    L = [ligne(j, "2021", "Loin", "Club", 4, 0), ligne(j + 1, "2021", "Loin", "Club", 4, 0),      # même semaine
         ligne(j + 14, "2021", "Loin", "Club", 1, 1), ligne(j + 14, "2021", "Autre", "Club", 1, 1),
         ligne(j + 3 * 365, "2324", "Loin", "Club", None, None), ligne(j + 365, "2122", "Loin", "Club", None, None)]
    F = C2.formes(L, p0)
    assert F[0]["dom"] == (C2.INCONNU, 0.0, 0.0) and F[1]["dom"] == (C2.INCONNU, 0.0, 0.0)   # rien avant le lundi du match
    assert F[2]["dom"][1] > 0.3 and F[2]["dom"][2] > 0.02                                    # ses deux 4-0 comptent
    assert F[3]["dom"] == (C2.INCONNU, 0.0, 0.0)                                             # une autre équipe : pas d'historique
    assert F[2]["ext"] == ("E0", 0.1, 0.1)                                                   # équipe connue : inchangée (option non retenue)
    assert F[5]["dom"][1] > 0.3                                                              # saison suivante : encore dans la fenêtre
    assert F[4]["dom"] == (C2.INCONNU, 0.0, 0.0)                                             # trois saisons plus tard : oublié
    G = C2.formes(L, p0, {"forme_connus": True})
    assert G[2]["ext"][2] < 0.1                                                              # option : la défense de « Club » a pris 8 buts
    assert all(l["dom0"] == (C2.INCONNU, 0.0, 0.0) for l in G)


def test_preparer_tous_les_matchs_gardes():
    _r, chs, reg, table, coupes, _docs, _j = _etude()
    ms = [m for m in EC.matchs_joues(coupes, ["CA"]) if m["s"] == "1516"][:60]
    ms.append({**ms[0], "dom": ms[0]["ext"], "ext": ms[0]["dom"], "o": ms[0]["o"] + 14, "L": ms[0]["L"] + 14})
    L = C2.preparer(ms, chs, reg, table, divs_avant=["E0"])
    assert len(L) == 61 and {l["connus"] for l in L} == {0, 1, 2}
    for l in L:
        for cle, ident in (("dom0", l["idd"]), ("ext0", l["ide"])):
            assert (l[cle][0] == C2.INCONNU) == (ident[0] == C2.INCONNU)
            if ident[0] == C2.INCONNU:
                assert l[cle] == (C2.INCONNU, 0.0, 0.0) and ident[1].startswith("Lointain")
        assert l["avant"] == (l["dom0"][0] == "E0" and l["ext0"][0] == "E0")
    assert L[-1]["retour"] is True and not any(l["retour"] for l in L[:1])
    assert C2.phase_finale(dt.date(2026, 2, 1).toordinal()) and C2.phase_finale(dt.date(2026, 6, 30).toordinal())
    assert not C2.phase_finale(dt.date(2026, 1, 31).toordinal()) and not C2.phase_finale(dt.date(2026, 9, 16).toordinal())
    # une équipe d'un championnat connu mais sans historique suffisant : la moyenne de son championnat
    tot = MO.Championnat({"saisons": {"1516": [["2015-08-08", "", "Alpha 00", "Alpha 01", 1, 0] + [None] * 12]}})
    L2 = C2.preparer(ms[:5], {"E0": tot}, reg, table)
    assert all(l[k] in ((C2.INCONNU, 0.0, 0.0), ("E0", 0.0, 0.0)) for l in L2 for k in ("dom0", "ext0"))


# ------------------------------------------------------------------ 3. tout s'apprend sans le jugement
def test_options_niveaux_et_recalage_appris_sans_le_jugement():
    a, b = _etude()[0], _etude(tricher=True)[0]
    for cle in ("options", "choix_options", "recalage", "parametres", "parametres_forme"):
        assert a[cle] == b[cle], cle                                   # les scores du jugement n'y changent RIEN
    assert a["coupes"]["CA"]["pronostics"]["1n2"]["gain"] != b["coupes"]["CA"]["pronostics"]["1n2"]["gain"]
    assert set(a["options"]) == set(C2.OPTIONS) and list(a["choix_options"]["options"]) == list(C2.OPTIONS)
    for o, v in a["choix_options"]["options"].items():
        assert v["retenue"] == (v["gain"] >= 0.001 and v["gain"] > 2 * v["erreur_type"]) and a["options"][o] == v["retenue"]
    assert a["choix_options"]["n"] == 2 * 2 * 240                      # le rejeu glissant : 2 saisons × 2 coupes
    for c in ("CA", "CB"):
        rc = a["recalage"][c]
        assert rc["n"] == 480 and 0.5 <= rc["alpha"] <= 2.5 and set(rc["binaires"]) == {"plus2.5", "btts"}
    assert E2.PLIS == ["1516", "1617", "1718", "1819", "1920", "2021"] and set(E2.PLIS) <= set(E2.APPRENTISSAGE)
    assert not set(E2.PLIS) & set(E2.JUGEMENT) and not set(E2.APPRENTISSAGE) & set(E2.JUGEMENT)


def test_rejeu_glissant_ne_lit_que_le_passe():
    _r, chs, reg, table, coupes, _docs, _j = _etude()
    ms = [m for m in EC.matchs_joues(coupes, ["CA", "CB"]) if m["s"] in set(APP)]
    L = C2.preparer(ms, chs, reg, table)
    pred = C2.rejouer(L, list(chs), "E0", 4.0, {}, APP, ["1415"], {"CB": "CA"})
    assert {l["s"] for l in pred} == {"1415"} and len(pred) == 480
    futur = [dict(l, x=9, y=0) if l["s"] == "1415" else l for l in L]            # les scores de la saison prédite
    pred2 = C2.rejouer(futur, list(chs), "E0", 4.0, {}, APP, ["1415"], {"CB": "CA"})
    lundi1 = min(l["L"] for l in pred)
    for u, v in zip(pred, pred2):
        if u["L"] == lundi1:                                                     # première semaine : rien de la saison n'est connu
            assert u["p"] == v["p"]
    assert C2.rejouer(L, list(chs), "E0", 4.0, {}, APP, ["1112"], None) == []    # aucune saison avant : rien


def test_apprendre_options_et_recalage():
    rng = np.random.default_rng(1)
    L = []
    for k in range(3000):
        a, d = rng.normal(0, 0.3, 2), rng.normal(0, 0.3, 2)
        ko, ret = bool(k % 3 == 0), bool(k % 5 == 0)
        lam = math.exp(0.1 + 0.3 - 0.2 * ko + 0.1 * ret + 1.5 * (a[0] - d[1]))
        mu = math.exp(0.1 + 0.1 * ret + 1.5 * (a[1] - d[0]))
        dom, ext = ("E0", a[0], d[0]), ("ZZ", a[1], d[1])
        L.append({"coupe": "C", "s": "1516", "x": int(rng.poisson(lam)), "y": int(rng.poisson(mu)), "dom": dom, "ext": ext,
                  "dom0": dom, "ext0": ext, "ko": ko, "retour": ret})
    p = C2.apprendre(L, ["E0", "ZZ"], "E0", 4.0, {"etirement": True, "phase": True, "retour": True})
    assert 0.3 < p["beta"] < 0.7 and -0.3 < p["coupes"]["C"]["h_ko"] < -0.1 and 0.15 < p["coupes"]["C"]["h"] < 0.45
    assert 0.0 < p["retour"]["c"] < 0.2 and abs(p["retour"]["h"]) < 0.12
    nu = C2.apprendre(L, ["E0", "ZZ"], "E0", 4.0, {})
    assert nu["beta"] == 0.0 and nu["coupes"]["C"]["h_ko"] == 0.0 and nu["retour"] == {"c": 0.0, "h": 0.0}
    l = dict(L[0], dom=("E0", 0.3, 0.0), ext=("ZZ", 0.0, 0.0), ko=False, retour=False)
    assert C2.attendus(p, l)[0] > C2.attendus(nu, l)[0]                # β étire l'écart de force
    assert C2.attendus(p, dict(l, ko=True))[0] < C2.attendus(p, l)[0]
    h = C2.heriter(copy.deepcopy(p), {"D": "C"})
    assert h["coupes"]["D"]["herite_de"] == "C" and h["coupes"]["D"]["h_ko"] == p["coupes"]["C"]["h_ko"]
    # recalage : un modèle trop prudent est étiré (α > 1) ; trop peu de lignes : hérité ou neutre
    pred = []
    for k in range(1200):
        q = rng.dirichlet([4, 2, 3])
        juste = q ** 1.6 / (q ** 1.6).sum()
        r = "1N2"[rng.choice(3, p=juste)]
        pred.append({"coupe": "C" if k < 1001 else "P", "p": {"1": q[0], "N": q[1], "2": q[2], "btts": 0.5,
                     "plus": {1.5: 0.7, 2.5: 0.5, 3.5: 0.3}}, "r": r, "tot": int(rng.integers(0, 6)), "btts": bool(k % 2)})
    rc = C2.apprendre_recalage(pred, ["C", "P", "Q", "Z"], {"Q": "C"})
    assert 1.3 < rc["C"]["alpha"] < 1.9 and rc["C"]["n"] == 1001
    assert rc["Q"]["herite_de"] == "C" and rc["Q"]["alpha"] == rc["C"]["alpha"]
    assert rc["P"] == {"alpha": 1.0, "binaires": {"plus2.5": [0.0, 1.0], "btts": [0.0, 1.0]}, "n": 0} == rc["Z"]
    brut = {"1": 0.5, "N": 0.3, "2": 0.2, "btts": 0.5, "plus": {0.5: 0.9, 1.5: 0.7, 2.5: 0.5, 3.5: 0.3, 4.5: 0.1}, "scores": []}
    q = C2.recaler(brut, rc["C"])
    assert q["1"] > 0.5 and abs(q["1"] + q["N"] + q["2"] - 1) < 1e-12 and q["plus"][3.5] == 0.3 and brut["1"] == 0.5
    assert C2.recaler(brut, rc["P"])["1"] == 0.5 and C2.recaler(brut, None) is brut


# ------------------------------------------------------------------ 4. la règle, écrite avant le code
def test_regle_ecrite_avant_le_code():
    src = open(os.path.join(R, "foot", "etude_coupes_v2_foot.py"), encoding="utf-8").read()
    assert src.index('"""') < src.index("RÈGLE") < src.index("from __future__") < src.index("def etudier")
    d = E2.__doc__
    for bout in ("RÈGLE (écrite le 14/12/2026 AVANT tout calcul", "non modifiable ensuite",
                 "doit avoir absolument les Coupes d'Europe", "A DÉJÀ SERVI UNE FOIS", "jugée DE NOUVEAU",
                 "ce n'est plus un jugement vierge", "541 matchs jugés sur 753", "pente de calibration 1,405",
                 "SÉPARÉMENT", "new leagues", "TOUS les matchs joués sont jugés", "championnat inconnu", "K = 6 buts",
                 "ordre fixe", "au moins 0,001 ET de plus de 2 erreurs types", "etirement", "phase", "retour", "recence",
                 "forme_connus", "2015-16 à 2020-21", "Aucun match de 2021-26 n'y entre", "puis GELÉ", "p_k ∝ p_k^α",
                 "logit(p') = a + b·logit(p)", "moins de 200 matchs", "ECL ← EL", "2011-12 → 2020-21",
                 "2021-22 → 2025-26", "2021-23 et 2023-26", "EN RODAGE", "comme la NBA du basket",
                 "> 0 sur l'ensemble ET dans chaque moitié", "foot/calibration_foot.py", "quantile 95 %", "graine fixe 968",
                 "entre 0,8 et 1,25", "n'est PLUS bloquant", "dès 150 matchs suivis", "paliers de 50",
                 "previsions_foot.retraits", "--malgre-absences", "prolongation"):
        assert bout in d, bout
    regle = d.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].lower()
    for mot in INTERDITS:
        assert mot not in regle, mot
    # les constantes du code disent la même chose que la règle
    assert E2.APPRENTISSAGE == EC.APPRENTISSAGE and E2.JUGEMENT == EC.JUGEMENT and E2.MOITIES == EC.MOITIES
    assert E2.HERITE == {"ECL": "EL"} and E2.PEN_NIVEAU == 4.0 and E2.REFERENCE == "E0" and set(E2.COUPES) == {"CL", "EL", "ECL"}
    assert (E2.RETRAIT_MIN, E2.RETRAIT_PAS) == (150, 50) == (PV.RETRAIT_COUPES_MIN, PV.RETRAIT_COUPES_PAS)
    assert (C2.K_FORME, C2.RECENCE, C2.RETOUR_JOURS, C2.SEUIL_OPTION, C2.Z_OPTION, C2.RECALAGE_MIN) == (6.0, 0.85, 40, 0.001, 2.0, 200)
    assert C2.OPTIONS == ("etirement", "phase", "retour", "recence", "forme_connus") and C2.RECALES == ("1n2", "plus2.5", "btts")
    reg = E2.reglages_geles(json.load(open(os.path.join(R, "foot", "etude_modele_foot.json"), encoding="utf-8")))
    assert set(reg) == set(CO.DIVS) | set(CO.DIVS_DONNEES) | set(CO.DIVS_NOUVEAUX) and len(reg) == 23
    assert reg["NOR"] == {"xi": 0.0015, "pen": 4.0, "delta": 0.2, "w": 0.0} == reg["P1"]
    for cle in ("K = 6 buts", "INC", "0,85"):
        assert cle in C2.__doc__, cle


def test_publication_en_rodage_sans_seuil_de_matchs():
    r = _etude()[0]
    for c in ("CA", "CB"):
        pr = r["coupes"][c]["pronostics"]
        assert r["coupes"][c]["en_rodage"] is True and set(pr) == {"1n2", "plus2.5", "btts"}
        for k, v in pr.items():
            assert v["publiable"] == bool(v["gain"] > 0 and all(g is not None and g > 0 for g in v["gain_moities"])
                                          and v["calibration_ok"]), (c, k)
            assert v["calibration_ok"] == (v["ece_ok"] and v["pente_ok"]) and v["n"] == 480 and v["n_moities"] == [240, 240]
            assert set(v["brut"]) >= {"gain", "pente", "calibration_ok"}
        assert r["coupes"][c]["publiables"] == [k for k in E2.PRONOSTICS if pr[k]["publiable"]]
        assert "1n2" in r["coupes"][c]["publiables"]                    # 480 matchs suffisent : plus de seuil de nombre
        h = r["coupes"][c]["historique"]
        assert h["n"] == 480 and h["saisons"] == "2015-16 → 2016-17" and h["brier_1n2"] < h["brier_1n2_naif"]
        assert 30 < h["favori_gagne"] < 100 and h["calibration_1n2"] and set(h["calibration_1n2"][0]) == {"tranche", "n", "annonce", "realise"}
    # une moitié perdante suffit à refuser, quel que soit le nombre de matchs
    jug = [{"s": "A" if i % 2 else "B", "p": {"1": 0.5, "N": 0.25, "2": 0.25}, "nv": {"1": 0.4, "N": 0.3, "2": 0.3},
            "r": "1" if i % 2 else "2"} for i in range(400)]
    m = E2._mesure(jug, "1n2", (["A"], ["B"]))
    assert m["gain"] > 0 and m["gain_moities"][0] > 0 > m["gain_moities"][1] and m["publiable"] is False


def test_json_de_l_etude_sans_nom_ni_cote():
    r = _etude()[0]
    txt = json.dumps(r, ensure_ascii=False).lower()
    for mot in INTERDITS + ("alpha 0", "zeta 0", "zéta 0", "lointain", "club "):
        assert mot not in txt, mot
    json.loads(json.dumps(r))                                           # tout est sérialisable (aucune clé non texte)


def test_refus_si_donnees_incompletes(tmp_path, monkeypatch, capsys):
    vide = {d: MO.Championnat({"saisons": {}}) for d in E2.DIVS_966}
    b, a, n = E2.manques(vide, {}, {"jusqua": {"CL": "2026-11-13", "EL": "2020-01-01"}})
    assert len(b) == 2 + 1 + 13 and len(a) == 10 and n == []            # EL, ECL, noms, 13 championnats ; 10 nouveaux absents
    plein = MO.Championnat({"saisons": {s: [[f"20{s[:2]}-09-01", "", "A", "B", 1, 0] + [None] * 12]
                                        for s in [CO.PREMIERE_SAISON] + E2.APPRENTISSAGE + E2.JUGEMENT}})
    tout = {d: plein for d in E2.DIVS_966 + list(CO.DIVS_NOUVEAUX)}
    ok = {"jusqua": {c: "2026-11-14" for c in E2.COUPES}}
    b, a, n = E2.manques(tout, {"E0": {"x": "y"}}, ok)
    assert b == [] and a == [] and len(n) == 10                         # noms ESPN non reliés : une note, jamais bloquant
    # main : rien n'est jugé, le fichier le dit, la production ne publie rien
    monkeypatch.setattr(E2, "SORTIE", str(tmp_path / "v2.json"))
    monkeypatch.setattr(ES, "F_COUPES", str(tmp_path / "absent.json.gz"))
    assert E2.main([]) == 0
    doc = json.load(open(tmp_path / "v2.json", encoding="utf-8"))
    assert doc["etat"] == "donnees_incompletes" and doc["paquet"] == 983 and doc["regle"].startswith("(écrite le 14/12/2026")
    assert all(v["publiables"] == [] for v in doc["coupes"].values()) and doc["retrait"] == {"des": 150, "pas": 50}
    assert "Jugement refusé" in capsys.readouterr().out
    monkeypatch.setattr(PV, "ICI", str(tmp_path))
    os.replace(tmp_path / "v2.json", tmp_path / "etude_coupes_v2_foot.json")
    assert PV.etude_coupes() == {}


# ------------------------------------------------------------------ 5. la production
def _etude_prod():
    r, _chs, reg, table, coupes, docs, _j = _etude()
    etu = json.loads(json.dumps({"paquet": 983, "etat": "juge", "reglages_championnats": reg, **r}))   # comme relue du fichier
    doc = copy.deepcopy(coupes)
    doc["matchs"]["CA"].update({
        "v1": ["2017-03-08T19:45Z", "Club Alpha 01", "FC Zéta 02", None, None, "pre"],
        "v2": ["2017-03-08T19:45Z", "Lointain 03", "Club Alpha 04", None, None, "pre"],
        "v3": ["2017-03-09T19:45Z", "Jamais Vue", "Lointain 05", None, None, "pre"],
        "v4": ["2017-03-09T19:45Z", "Winner QF1", "Club Alpha 05", None, None, "pre"],       # affiche pas encore connue
        "v5": ["2017-05-30T19:45Z", "Club Alpha 06", "Club Alpha 07", None, None, "pre"],    # au-delà de 21 jours
        "v6": ["2017-02-20T19:45Z", "Club Alpha 08", "Club Alpha 09", None, None, "pre"]})   # déjà commencé
    doc["matchs"]["CB"]["w1"] = ["2017-03-08T17:00Z", "FC Zéta 03", "Club Alpha 02", None, None, "pre"]
    return etu, doc, table, docs


def test_production_rien_tant_que_l_etude_n_a_pas_juge(tmp_path, monkeypatch):
    monkeypatch.setattr(PV, "ICI", str(tmp_path))
    assert PV.etude_coupes() == {}                                      # fichier absent
    for contenu in ("pas du json", json.dumps({"etat": "donnees_incompletes", "coupes": {}}),
                    json.dumps({"etat": "juge"}), json.dumps({"etat": "juge", "parametres": {"x": 1}})):
        open(tmp_path / "etude_coupes_v2_foot.json", "w", encoding="utf-8").write(contenu)
        assert PV.etude_coupes() == {}, contenu
    assert PV.publiables_coupes({}) == {} and PV.publiables_coupes({"coupes": {"CL": {"publiables": []}}}) == {}
    V = PV.versions([], [], {}, {}, {}, {}, [], "2026-12-14T10:00Z")    # sans coupes : la sortie d'avant, inchangée
    assert V["plus"]["championnats"] == {} and V["libre"]["matchs"] == []
    etu, doc, table, docs = _etude_prod()
    open(tmp_path / "etude_coupes_v2_foot.json", "w", encoding="utf-8").write(json.dumps(etu))
    assert PV.etude_coupes()["etat"] == "juge"


def test_production_previsions_des_coupes():
    etu, doc, table, docs = _etude_prod()
    etu["coupes"] = {"CL": {**etu["coupes"]["CA"], "publiables": ["1n2", "btts"]},
                     "EL": {**etu["coupes"]["CB"], "publiables": []}}
    for bloc in ("parametres", "parametres_forme"):
        etu[bloc]["coupes"] = {"CL": etu[bloc]["coupes"]["CA"], "EL": etu[bloc]["coupes"]["CB"]}
    etu["recalage"] = {"CL": etu["recalage"]["CA"], "EL": etu["recalage"]["CB"]}
    doc["matchs"] = {"CL": doc["matchs"]["CA"], "EL": doc["matchs"]["CB"]}
    pubs = PV.publiables_coupes(etu, {"CL": ["btts"]})
    assert pubs == {"CL": ["1n2"]}                                      # EL : rien de publiable → absente ; btts retiré
    auj, maintenant = dt.date(2017, 3, 1), "2017-03-01T08:00Z"
    ms = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=lambda d: docs[d])
    assert [m["id"] for m in ms] == ["CL:2017-03-08:Club Alpha 01:FC Zéta 02", "CL:2017-03-08:Lointain 03:Club Alpha 04",
                                     "CL:2017-03-09:Jamais Vue:Lointain 05"]
    for m in ms:
        assert m["div"] == "CL" and m["comp"] == "Ligue des champions" and m["rodage"] is True and m["heure"] == "19:45"
        assert set(m["p"]) == {"1n2"} and abs(sum(m["p"]["1n2"].values()) - 1) < 2e-4      # seulement le publiable
        assert len(m["scores"]) == 3 and len(m["buts"]) == 2 and m["debut"].endswith("T19:45Z")
        assert set(m["_nv"]) == {"1", "N", "2", "btts", "plus2.5"} and "fiab" not in m
    assert ms[1]["p"]["1n2"]["2"] > ms[1]["p"]["1n2"]["1"]              # l'équipe « inconnue » (plus faible) n'est pas favorite
    assert 0.2 < ms[2]["p"]["1n2"]["1"] < 0.7                           # deux inconnues, dont une jamais vue : prévu quand même
    # le recalage gelé est bien appliqué : sans lui, les % changent (sauf α = 1)
    etu2 = copy.deepcopy(etu)
    etu2["recalage"]["CL"]["alpha"] = 2.0
    ms2 = PV.predire_coupes(etu2, doc, table, maintenant, auj, pubs, charger=lambda d: docs[d])
    assert max(ms2[0]["p"]["1n2"].values()) > max(ms[0]["p"]["1n2"].values()) and ms2[0]["buts"] == ms[0]["buts"]
    assert PV.predire_coupes(etu, doc, table, "2017-06-30T00:00Z", dt.date(2017, 6, 30), pubs, charger=lambda d: docs[d]) == []
    assert PV.predire_coupes(etu, doc, table, maintenant, auj, {"CL": []}, charger=lambda d: docs[d]) == []
    # versions Plus / compte / libre, comme un championnat, avec la mention « en rodage »
    cp = {"CL": {"publiables": pubs["CL"], "historique": etu["coupes"]["CL"]["historique"]}}
    V = PV.versions(ms, [], {}, {"CL": ["btts"]}, {}, {}, [ms[0]["id"]], maintenant, coupes=cp)
    c = V["plus"]["championnats"]["CL"]
    assert c["nom"] == "Ligue des champions" and c["coupe"] is True and c["en_rodage"] is True and c["slug"] == "ligue-des-champions"
    assert c["publiables"] == ["1n2"] and c["retires"] == ["btts"] and c["historique"]["n"] == 480 and c["direct"] == {"n": 0, "rodage": True}
    assert all("_nv" not in m for v in V.values() for m in v["matchs"])
    assert "buts" in V["plus"]["matchs"][1] and V["compte"]["matchs"][1]["verrou"] and set(V["compte"]["matchs"][1]["p"]) == {"1n2"}
    assert "buts" not in V["compte"]["matchs"][1] and "p" not in V["libre"]["matchs"][1]
    assert V["libre"]["matchs"][0]["offert"] is True and "p" in V["libre"]["matchs"][0]


def test_production_suivi_bilan_retrait_par_coupe():
    etu, doc, table, docs = _etude_prod()
    res = PV.resultats_coupes({"matchs": {"CL": {"1": ["2026-12-09T20:00Z", "Paris Saint-Germain", "Almaty", 3, 1, "post"],
                                                 "2": ["2026-12-09T20:00Z", "A", "B", None, None, "pre"],
                                                 "3": ["2026-12-09T20:00Z", "C", "D", 1, 1, "annule"]},
                                          "CDF": {"9": ["2026-12-09T20:00Z", "E", "F", 1, 0, "post"]}}})
    assert res == {"CL:2026-12-09:Paris Saint-Germain:Almaty": [3, 1]}
    m = {"id": "CL:2026-12-09:Paris Saint-Germain:Almaty", "div": "CL", "date": "2026-12-09", "heure": "20:00",
         "debut": "2026-12-09T20:00Z", "dom": "Paris Saint-Germain", "ext": "Almaty", "buts": [2.1, 0.8],
         "p": {"1n2": {"1": 0.7, "N": 0.18, "2": 0.12}}, "_nv": {"1": 0.5, "N": 0.25, "2": 0.25}}
    suivi = PV.suivre({}, [m], "2026-12-09T08:00Z", {})
    suivi = PV.suivre(suivi, [], "2026-12-10T08:00Z", res)
    assert suivi[m["id"]]["score"] == [3, 1] and suivi[m["id"]]["nv"]["1"] == 0.5
    b = PV.bilan_direct(suivi)
    assert b["CL"]["n"] == 1 and b["CL"]["favori_gagne"] == 100.0 and b["CL"]["rodage"] is True
    t = PV.termines(suivi, dt.date(2026, 12, 12), "2026-12-12T08:00Z")
    assert t[0]["comp"] == "Ligue des champions" and t[0]["rodage"] is True and t[0]["fini"]

    def suivis(div, n, p1):
        return {f"{div}:{i}": {"div": div, "date": "2026-12-01", "debut": f"2026-12-01T{i // 60:02d}:{i % 60:02d}Z", "dom": "a",
                               "ext": "b", "score": [0, 1], "p": {"1n2": {"1": p1, "N": (1 - p1) / 2, "2": (1 - p1) / 2}},
                               "nv": {"1": 0.4, "N": 0.3, "2": 0.3}} for i in range(n)}
    assert PV.retraits(suivis("CL", 149, 0.9)) == {}                                   # avant 150 : rien n'est jugé
    r = PV.retraits(suivis("CL", 150, 0.9))
    assert r["CL"] == ["1n2"] and r["_paliers"] == {"CL:1n2": 150}                     # dès 150 matchs suivis
    assert PV.retraits(suivis("F1", 299, 0.9)) == {}                                   # les championnats : toujours 300
    assert PV.retraits(suivis("F1", 300, 0.9))["_paliers"] == {"F1:1n2": 300}
    bon = PV.retraits(suivis("EL", 199, 0.1))
    assert "EL" not in bon and bon["_paliers"] == {"EL:1n2": 150}
    assert PV.retraits(suivis("EL", 210, 0.1), bon)["_paliers"] == {"EL:1n2": 200}      # puis par paliers de 50
    # les matchs offerts : les championnats d'abord, une coupe ensuite, sans erreur
    ms = [{"id": "x", "div": "CL", "debut": "2026-12-09T20:00Z"}, {"id": "y", "div": "E1", "debut": "2026-12-09T21:00Z"},
          {"id": "z", "div": "ECL", "debut": "2026-12-09T18:00Z"}]
    assert PV.offerts_du_jour(ms, {}, "2026-12-09") == ["y", "z"]


def test_pages_google_sans_coupe_et_bilan_avec():
    import pages_foot as PG
    champs = {"CL": {"nom": "Ligue des champions", "coupe": True, "publiables": ["1n2"], "direct": {"n": 0, "rodage": True},
                     "historique": {"saisons": "2021-22 → 2025-26", "n": 748, "favori_gagne": 55.1, "brier_1n2": 0.58,
                                    "brier_1n2_naif": 0.64, "calibration_1n2": []}}}
    for L in ("fr", "en"):
        chemin, html = PG.page_bilan(champs, L)
        assert chemin == "/foot/bilan" and "Ligue des champions" in html and "748" in html
        assert ("en rodage" in html) if L == "fr" else ("learning" in html)
    doc = {"matchs": [{"id": "CL:2026-12-09:A:B", "div": "CL", "comp": "Ligue des champions", "date": "2026-12-09", "heure": "20:00",
                       "debut": "2026-12-09T20:00Z", "dom": "A", "ext": "B"}], "championnats": champs}
    pages = PG.construire(doc, dt.date(2026, 12, 8))                    # 988 : un match de coupe a maintenant sa page (à venir : sans %)
    assert "foot/match/ligue-des-champions-2026-12-09-a-b.html" in pages and "foot/bilan.html" in pages
    assert not re.search(r"\d\s?%", pages["foot/match/ligue-des-champions-2026-12-09-a-b.html"].split("<script>")[0].split("</style>")[1])
    src = open(os.path.join(R, "foot", "pages_foot.py"), encoding="utf-8").read()
    assert 'if m.get("div") in SLUGS or (m.get("div") in SLUGS_COUPES' in src


# ------------------------------------------------------------------ 6. la page, les workflows, les contraintes
def test_page_foot_coupes_en_rodage():
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert "const COUPES = { CL: tx('Ligue des champions', 'Champions League'), EL: tx('Ligue Europa', 'Europa League'), ECL: 'Conference League' };" in h
    assert "const RODAGE = `<span class=\"rodage\">${tx('en rodage', 'learning')}</span>`;" in h and ".rodage{" in h
    assert "function selecteur(" in h and "ORDRE_COUPES.includes(k) ? ' ' + RODAGE : ''" in h   # 987 : les puces sont devenues un sélecteur ; 1009 : des pastilles sur 2 lignes
    assert "esc(nomComp(m.div, m.comp))" in h and "estCoupe(m.div) ? ' ' + RODAGE : ''" in h      # les cartes
    assert "tx('Publié pour cette coupe (en rodage)', 'Published for this cup (learning)')" in h
    assert "Coupe d'Europe en rodage :" in h and "European cup, still learning:" in h and "retiré automatiquement" in h
    assert "esc(nomComp(k, c.nom))" in h                                                          # le bilan
    for ligne in h.splitlines():
        if "coupe" in ligne.lower() or "RODAGE" in ligne:
            bas = ligne.lower()
            for mot in ("marché", "pinnacle", "value bet", "valeur sûre", "à parier", "bet on"):
                assert mot not in bas, mot
            assert not re.search(r"(?<![.\w])value(?![\w=])", bas.replace("t.value", "")), ligne[:80]
    assert "Ce site ne donne pas de conseil de pari" in h


def test_workflows_983():
    W = os.path.join(R, ".github", "workflows")
    t = open(os.path.join(W, "foot_etude_coupes_v2.yml"), encoding="utf-8").read()
    noms = re.findall(r"^\s*(?:- )?name:(.*)$", t, flags=re.M)
    assert len(noms) >= 4 and noms[0].strip() == "Foot - étude des Coupes d'Europe v2 (paquet 983)"
    for n in noms:
        assert ": " not in n.strip() and not n.strip().endswith(":"), n
    assert "workflow_dispatch" in t and "schedule" not in t and "cron" not in t and "push:" not in t
    assert "contents: write" in t and "/foot/" in t and "python-version: '3.11'" in t and "group: foot-quotidien" in t
    assert "pip install --quiet numpy" in t and "secrets." not in t
    ordre = ["collecte_foot.py --historique", "collecte_foot.py --nouveaux", "espn_foot.py --coupes --tout",
             "espn_foot.py --noms-historique --tout", "python foot/etude_coupes_v2_foot.py", "git add -- foot/etude_coupes_v2_foot.json foot/brut"]
    pos = [t.index(x) for x in ordre]
    assert pos == sorted(pos)                                           # l'historique d'abord, puis le jugement, puis la publication
    assert "GITHUB_STEP_SUMMARY" in t and "for i in 1 2 3 4 5 6; do" in t and "git push origin HEAD:main" in t
    assert "etude_coupes_foot.json" not in t                            # le fichier du 966 n'est pas réécrit
    q = open(os.path.join(W, "foot_quotidien.yml"), encoding="utf-8").read()
    assert "collecte_foot.py --nouveaux" in q and q.index("--nouveaux") < q.index("name: Publier les résultats")
    for n in re.findall(r"^\s*(?:- )?name:(.*)$", q, flags=re.M):
        assert ": " not in n.strip(), n


def test_contraintes_des_fichiers():
    fichiers = ["foot/collecte_foot.py", "foot/espn_foot.py", "foot/coupes_v2_foot.py", "foot/etude_coupes_v2_foot.py",
                "foot/previsions_foot.py", "foot/pages_foot.py", "tests/test_foot_coupes_983.py"]
    for f in fichiers:
        src = open(os.path.join(R, f), encoding="utf-8").read()
        for lib in ("yaml", "PIL", "sklearn", "scipy"):
            assert not re.search(rf"^\s*(?:import|from)\s+{lib}\b", src, flags=re.M), (f, lib)
    if os.path.exists("/usr/bin/python3.11"):
        r = subprocess.run(["/usr/bin/python3.11", "-c",
                            "import sys\nfor f in sys.argv[1:]:\n    compile(open(f, encoding='utf-8').read(), f, 'exec')"]
                           + [os.path.join(R, f) for f in fichiers], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-600:]
    for f in ("foot/coupes_v2_foot.py", "foot/etude_coupes_v2_foot.py"):   # ni cote ni nom de book dans les nouveaux modules
        bas = open(os.path.join(R, f), encoding="utf-8").read().lower()
        for mot in ("pinnacle", "bet365", "b365", "marché"):
            assert mot not in bas, (f, mot)


def test_986_exception_ligue_des_champions():
    """986 : la Ligue des champions 1N2 publiée en rodage par décision de Lucas (ECE juste au-dessus du seuil), une fois
    l'étude jugée seulement ; le retrait reste possible."""
    assert PV.EXCEPTIONS_COUPES == {"CL": ["1n2"]}
    etu = {"etat": "juge", "coupes": {"CL": {"publiables": ["plus2.5"]}, "EL": {"publiables": ["1n2"]}}}
    assert PV.publiables_coupes(etu) == {"CL": ["1n2", "plus2.5"], "EL": ["1n2"]}
    assert PV.publiables_coupes(etu, {"CL": ["1n2"]}) == {"CL": ["plus2.5"], "EL": ["1n2"]}
    assert PV.publiables_coupes({"coupes": {"CL": {"publiables": []}}}) == {}          # pas jugée : pas d'exception
