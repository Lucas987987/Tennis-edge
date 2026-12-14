# -*- coding: utf-8 -*-
"""Paquet 993 : foot — Coupes d'Europe, quatrième étape. Les tours préliminaires lus sur ESPN (résultats seuls), leur
entrée dans la forme de coupe, la correction du modèle des buts (rétrécissement, ρ par coupe, surdispersion), le
candidat 993 du fantôme (décidé sur l'apprentissage seulement), la production et les workflows. Aucun test ne lit le
vrai foot/brut : tout est fabriqué, et les fichiers passent par tmp_path."""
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import calibration_foot as CA  # noqa: E402
import collecte_foot as CO  # noqa: E402
import coupes_v2_foot as C2  # noqa: E402
import coupes_v3_foot as C3  # noqa: E402
import coupes_v4_foot as C4  # noqa: E402
import espn_foot as ES  # noqa: E402
import etude_coupes_foot as EC  # noqa: E402
import etude_coupes_v4_foot as E4  # noqa: E402
import modele_foot as MO  # noqa: E402
import previsions_foot as PV  # noqa: E402
import test_foot_coupes_983 as T  # noqa: E402
import test_foot_coupes_987 as T7  # noqa: E402

INTERDITS = ("cote", "marché", "pinnacle", "value")
NOMS_MONDE = ("alpha 0", "zeta 0", "zéta 0", "lointain", "club ", "petit ")
KW = dict(coupes={"CA": "Coupe A", "CB": "Coupe B"}, herite={"CB": "CA"}, qualifs={"CAQ": "CA", "CBQ": "CB"},
          herite_qualifs={"CBQ": "CAQ", "CAQ": "CBQ"}, apprentissage=T.APP, jugement=T.JUG, plis=T.SAISONS[3:5],
          jour="2026-12-14")
_M: dict = {}


def _qualifs_bruit(tricher=False, graine=993, n=60):
    """Des tours préliminaires entre les huit équipes lointaines du monde du 983, aux scores sans lien avec leur force."""
    rng = np.random.default_rng(graine)
    eq = [f"Lointain {k:02d}" for k in range(8)]
    mm, k = {"CAQ": {}, "CBQ": {}}, 0
    for s in T.SAISONS[1:]:
        a = 2000 + int(s[:2])
        for c in mm:
            for _ in range(n):
                jour = dt.date(a, 6, 22) + dt.timedelta(days=int(rng.integers(0, 65)))
                x, y = rng.choice(8, 2, replace=False)
                sd, se = int(rng.poisson(1.4)), int(rng.poisson(1.1))
                if tricher and s in T.JUG:
                    sd, se = se + 4, 0
                k += 1
                mm[c][f"q{k}"] = [f"{jour.isoformat()}T18:00Z", eq[x], eq[y], sd, se, "post"]
    return {"jusqua": {}, "matchs": mm}


def _v4(cle="base"):
    """L'étude v4 sur le monde fabriqué du 983, avec des tours préliminaires. « triche » : les scores du jugement
    (coupes et qualifications) sont remplacés ; « appr » : coefficients ajustés sur l'apprentissage seul."""
    if cle not in _M:
        triche = cle.startswith("triche")
        out3, etu, chs, reg, table, _c, _d, _det, _j = T7._v3()
        coupes = T7._v3("triche")[5] if triche else T7._v3()[5]
        kw = dict(KW)
        if cle.endswith("appr"):
            kw["ajustement_apprentissage"] = True
        journal = []
        dq = _qualifs_bruit(triche)
        r = E4.etudier(chs, reg, table, coupes, None, dq, etu, {"candidat": out3["candidat"]}, journal=journal.append, **kw)
        _M[cle] = (r, etu, chs, reg, table, coupes, dq, journal, out3)
    return _M[cle]


def _monde_petits(graine=993, n_petits=40, n_coupe=240, n_qualif=400):
    """Un monde où les équipes sans championnat (« Petit ») ont des forces très différentes, peu de matchs de coupe et
    beaucoup de matchs de qualification : les qualifications renseignent vraiment leur forme."""
    if "petits" not in _M:
        docs, _t, _c = T._monde()
        rng = np.random.default_rng(graine)
        connus = ["Club " + e for e in sorted({r[2] for r in docs["E0"]["saisons"]["1112"]})]
        petits = {f"Petit {k:02d}": (rng.normal(-0.3, 0.45), rng.normal(-0.3, 0.45)) for k in range(n_petits)}
        noms = list(petits)
        coupes, quals, k = {"CA": {}, "CB": {}}, {"CAQ": {}, "CBQ": {}}, 0
        for s in T.SAISONS[1:]:
            a = 2000 + int(s[:2])
            for c in ("CA", "CB"):
                for i in range(n_coupe):
                    jour = dt.date(a, 9, 15) + dt.timedelta(days=(i % 30) * 7 + 1)
                    p, e = noms[rng.integers(n_petits)], connus[rng.integers(len(connus))]
                    at, de = petits[p]
                    if rng.random() < 0.5:
                        x, y, dom, ext = rng.poisson(np.exp(0.25 + at)), rng.poisson(np.exp(0.05 - de)), p, e
                    else:
                        x, y, dom, ext = rng.poisson(np.exp(0.25 - de)), rng.poisson(np.exp(0.05 + at)), e, p
                    k += 1
                    coupes[c][str(k)] = [f"{jour.isoformat()}T19:00Z", dom, ext, int(x), int(y), "post"]
                for i in range(n_qualif):
                    jour = dt.date(a, 6, 22) + dt.timedelta(days=int(rng.integers(0, 65)))
                    i1, i2 = rng.choice(n_petits, 2, replace=False)
                    p, q = noms[i1], noms[i2]
                    x = rng.poisson(np.exp(0.2 + petits[p][0] - petits[q][1]))
                    y = rng.poisson(np.exp(0.0 + petits[q][0] - petits[p][1]))
                    k += 1
                    quals[c + "Q"][f"q{k}"] = [f"{jour.isoformat()}T18:00Z", p, q, int(x), int(y), "post"]
        chs = {"E0": MO.Championnat(docs["E0"])}
        reg = {"E0": dict(EC.REGLAGE_DONNEES)}
        table = {"E0": {"Club " + e: e for e in chs["E0"].equipes}}
        journal = []
        r = E4.etudier(chs, reg, table, {"jusqua": {}, "matchs": coupes}, None, {"jusqua": {}, "matchs": quals},
                       {"options": {}}, {"candidat": {"id": "987-x", "options": {}, "nul": {"retenue": False}}},
                       journal=journal.append, **KW)
        _M["petits"] = (r, journal)
    return _M["petits"]


def _lignes_buts(n=6000, gamma=0.4, graine=1):
    """Des lignes de rejeu où le vrai niveau de buts varie moins (γ) que la grille ne le dit."""
    rng = np.random.default_rng(graine)
    L = []
    for i in range(n):
        s, d = rng.normal(0.2, 0.3), rng.normal(0.1, 0.35)
        lam, mu = math.exp(s + d), math.exp(s - d)
        x = int(rng.poisson(math.exp(0.2 + gamma * (s - 0.2) + d)))
        y = int(rng.poisson(math.exp(0.2 + gamma * (s - 0.2) - d)))
        L.append({"coupe": "A" if i % 2 else "B", "s": f"15{i % 5:02d}", "lam": lam, "mu": mu, "x": x, "y": y,
                  "p": MO.marches(MO.grille(lam, mu, 0.0))})
    return L


# ------------------------------------------------------------------ 1. les règles, écrites avant le code
def test_regles_ecrites_avant_le_code_993():
    for nom, mod in (("coupes_v4_foot.py", C4), ("etude_coupes_v4_foot.py", E4)):
        src = open(os.path.join(R, "foot", nom), encoding="utf-8").read()
        assert src.index('"""') < src.index("ÉTHIQUE DE MESURE") < src.index("from __future__") < src.index("\ndef ")
        assert "AVANT tout calcul" in mod.__doc__ and "non modifiable ensuite" in mod.__doc__
        for mot in INTERDITS:
            assert mot not in mod.__doc__.lower(), (nom, mot)
    for bout in ("a DÉJÀ SERVI", "se DÉCIDE sur l'apprentissage 2011-12 → 2020-21 seulement", "2015-16 à\n      2020-21",
                 "ne touche PAS au modèle publié", "150 premiers matchs suivis, plus de 2 erreurs types",
                 "LE CHANGEMENT DE CANDIDAT REMET LE FANTÔME À ZÉRO", "n'est PAS rejugé", "JAMAIS un match d'apprentissage",
                 "1er JUIN", "au moins 0,001 ET de plus de 2 erreurs", "retrecissement", "rho_coupe", "surdispersion",
                 "ordre fixe", "AUTRES saisons du rejeu", "AJUSTER N'EST PAS DÉCIDER", "aucune mesure\n  du candidat sur 2021-26"):
        assert " ".join(bout.split()) in " ".join(C4.__doc__.split()), bout
    for bout in ("CETTE ÉTUDE N'EN CALCULE\n   AUCUNE MESURE", "ne rejuge\n   RIEN", "JUGE EN DIRECT", "dans cet ordre fixe",
                 "sur l'apprentissage seulement", "LE FANTÔME REPART DE ZÉRO", "N'EST PAS REMPLACÉ", "--nouveau-candidat",
                 "--malgre-absences", "90 MINUTES", "aucun nom d'équipe"):
        assert " ".join(bout.split()) in " ".join(E4.__doc__.split()), bout
    assert C4.OPTIONS_BUTS == ("retrecissement", "rho_coupe", "surdispersion") and C4.SEUILS_HISTORIQUE == (1, 3, 6)
    assert C4.QUALIFS == {"CLQ": "CL", "ELQ": "EL", "ECLQ": "ECL"} and set(C4.QUALIFS) == set(ES.QUALIFS)
    assert E4.APPRENTISSAGE[0] == "1112" and E4.APPRENTISSAGE[-1] == "2021" and not set(E4.PLIS) & set(E4.JUGEMENT)
    # les règles du fantôme (987) et le modèle publié (983) ne bougent pas
    assert (C3.FANTOME_N, C3.FANTOME_Z, C3.PRONOS_FANTOME) == (150, 2.0, ("1n2", "plus2.5", "btts"))
    assert C2.OPTIONS == ("etirement", "phase", "retour", "recence", "forme_connus") and C2.K_FORME == 6.0


# ------------------------------------------------------------------ 2. la grille des buts
def test_grille_poisson_identique_et_surdispersion():
    g = C4.grilles([1.4, 0.7], [1.1, 2.0], [-0.05, 0.03])
    assert g.shape == (2, 11, 11)
    assert np.abs(g[0] - MO.grille(1.4, 1.1, -0.05)).max() < 1e-12 and np.abs(g[1] - MO.grille(0.7, 2.0, 0.03)).max() < 1e-12
    presque = C4.grilles([1.4], [1.1], [0.0], 1e-4)[0]                       # φ → 0 : on retombe sur Poisson
    assert np.abs(presque - MO.grille(1.4, 1.1, 0.0)).max() < 1e-4
    nb = C4.grilles([1.4], [1.1], [0.0], 0.3)[0]
    k = np.arange(11)
    tot = k[:, None] + k[None, :]
    m = float((nb * tot).sum())
    v = float((nb * tot ** 2).sum()) - m * m
    assert abs(nb.sum() - 1) < 1e-12 and abs(m - 2.5) < 0.01 and abs(v - (2.5 + 0.3 * 2.5 ** 2)) < 0.05    # variance m + φ m²
    po = MO.grille(1.4, 1.1, 0.0)
    assert nb[0, 0] > po[0, 0] and nb[tot >= 6].sum() > po[tot >= 6].sum()   # plus de 0-0 et plus de gros scores
    pp, pb = C4._buts(g)
    for i, (lam, mu, rho) in enumerate(((1.4, 1.1, -0.05), (0.7, 2.0, 0.03))):
        ref = MO.marches(MO.grille(lam, mu, rho))
        assert abs(pp[i] - ref["plus"][2.5]) < 1e-12 and abs(pb[i] - ref["btts"]) < 1e-12


def test_retrecissement_retrouve_et_retenu():
    L = _lignes_buts()
    gam, cen = C4.apprendre_retrecissement(L, ["A", "B"], {}, 200)
    assert 0.25 < gam[0] < 0.55 and 0.9 < gam[1] < 1.1                      # le niveau compte moins, l'écart autant
    assert set(cen) == {"A", "B", "_"} and all(abs(cen[c]["a"] - 0.2) < 0.05 for c in cen)
    journal = []
    opt, det, ref, cur = C4.choisir_buts(L, ["A", "B"], {}, journal=journal.append)
    assert opt == {"retrecissement": True, "rho_coupe": False, "surdispersion": False}
    assert list(det["options"]) == list(C4.OPTIONS_BUTS) and det["n"] == 6000 and det["arrivee"] < det["depart"]
    for o, v in det["options"].items():
        assert v["retenue"] == bool(v["gain"] >= 0.001 and v["gain"] > 2 * v["erreur_type"]) == opt[o], o
    assert any("retrecissement" in l and "retenue" in l for l in journal)
    # pentes avant / après, saison laissée de côté : le brut exagère, la correction ramène la pente vers 1
    x, y = np.array([l["x"] for l in L]), np.array([l["y"] for l in L])
    brut = CA.pente(np.array([l["p"]["plus"][2.5] for l in L]), x + y > 2.5)["pente"]
    apres = CA.pente(cur[0], x + y > 2.5)["pente"]
    assert brut < 0.8 and abs(apres - 1) < abs(brut - 1) and 0.8 < apres < 1.25
    assert C4.pertes_buts(*cur, L).mean() < C4.pertes_buts(*ref, L).mean()
    # un monde sans défaut : rien n'est retenu
    juste = _lignes_buts(n=3000, gamma=1.0, graine=2)
    assert C4.choisir_buts(juste, ["A", "B"], {})[0] == {o: False for o in C4.OPTIONS_BUTS}
    # trop peu de saisons : aucun choix possible
    une = [{**l, "s": "1501"} for l in L[:300]]
    o1, d1, r1, c1 = C4.choisir_buts(une, ["A", "B"], {})
    assert o1 == {o: False for o in C4.OPTIONS_BUTS} and d1["depart"] is None and len(r1[0]) == 0


def test_correction_des_buts_apprise_et_appliquee():
    L = _lignes_buts()
    # sans option : la grille du candidat et le recalage logistique par coupe — exactement ce que fait le 987
    c0 = C4.apprendre_buts(L, ["A", "B", "C"], {"C": "A"}, {})
    assert c0["gamma"] == [1.0, 1.0] and c0["phi"] == 0.0 and c0["rho"] == {} and set(c0["logistique"]) == {"A", "B", "C", "_"}
    assert c0["logistique"]["C"] == c0["logistique"]["A"] and c0["logistique"]["_"] == {"plus2.5": [0.0, 1.0], "btts": [0.0, 1.0]}
    pred = [{"coupe": l["coupe"], "p": l["p"], "r": "1" if l["x"] > l["y"] else ("N" if l["x"] == l["y"] else "2"),
             "tot": l["x"] + l["y"], "btts": l["x"] > 0 and l["y"] > 0} for l in L]
    r987 = C3.apprendre_recalage(pred, ["A", "B"], {})
    for c in ("A", "B"):
        for k in C4.PRONOS_BUTS:
            assert np.allclose(c0["logistique"][c][k], r987[c]["binaires"][k], atol=2e-4), (c, k)
    l = L[0]
    brut = {"plus2.5": l["p"]["plus"][2.5], "btts": l["p"]["btts"]}
    q987 = C3.recaler(l["p"], r987[l["coupe"]])
    q0 = C4.probas_buts(c0, l["coupe"], l["lam"], l["mu"], brut)
    assert abs(q0["plus2.5"] - q987["plus"][2.5]) < 1e-3 and abs(q0["btts"] - q987["btts"]) < 1e-3
    assert C4.probas_buts(None, "A", 1.0, 1.0, brut) == brut and C4.probas_buts({"options": {}}, "A", 1.0, 1.0, brut) == brut
    # avec le rétrécissement : plus de logistique ; un match très « ouvert » est ramené vers 50 %
    c1 = C4.apprendre_buts(L, ["A", "B", "C"], {"C": "A"}, {"retrecissement": True})
    assert c1["logistique"] is None and 0.25 < c1["gamma"][0] < 0.55 and set(c1["centres"]) == {"A", "B", "C", "_"}
    assert c1["centres"]["C"] == c1["centres"]["A"] and set(c1["rho"]) == {"A", "B", "C", "_"} and len(set(c1["rho"].values())) == 1
    ouvert = MO.marches(MO.grille(2.4, 2.0, 0.0))
    q1 = C4.probas_buts(c1, "A", 2.4, 2.0, {"plus2.5": ouvert["plus"][2.5], "btts": ouvert["btts"]})
    assert 0.5 < q1["plus2.5"] < ouvert["plus"][2.5] - 0.05 and 0.5 < q1["btts"] < ouvert["btts"]
    ferme = MO.marches(MO.grille(0.8, 0.6, 0.0))
    q2 = C4.probas_buts(c1, "D", 0.8, 0.6, {"plus2.5": ferme["plus"][2.5], "btts": ferme["btts"]})   # coupe jamais vue : la moyenne
    assert ferme["plus"][2.5] + 0.03 < q2["plus2.5"] < 0.5
    # ρ par coupe et surdispersion : appris, bornés ; sur un monde de Poisson φ reste presque nul
    c2 = C4.apprendre_buts(L, ["A", "B"], {}, {"rho_coupe": True, "surdispersion": True})
    assert c2["rho"]["A"] != c2["rho"]["B"] and all(-0.25 <= v <= 0.15 for v in c2["rho"].values())
    assert 0.0 <= c2["phi"] < 0.1 and c2["logistique"] is not None and c2["gamma"] == [1.0, 1.0]
    assert C4.apprendre_buts(_lignes_buts(n=3000, gamma=1.0, graine=2), ["A", "B"], {}, {"surdispersion": True})["phi"] < 0.03
    rng = np.random.default_rng(4)
    S = []
    for i in range(4000):                                                    # un facteur commun aux deux équipes : φ = 0,25
        f = rng.gamma(4.0, 0.25)
        S.append({"coupe": "A", "s": f"15{i % 4:02d}", "lam": 1.5, "mu": 1.2, "x": int(rng.poisson(1.5 * f)),
                  "y": int(rng.poisson(1.2 * f)), "p": MO.marches(MO.grille(1.5, 1.2, 0.0))})
    c3 = C4.apprendre_buts(S, ["A"], {}, {"surdispersion": True})
    assert 0.15 < c3["phi"] < 0.35
    json.dumps(c1, allow_nan=False), json.dumps(c2, allow_nan=False)
    assert C4.apprendre_buts([], ["A"], {}, {"retrecissement": True})["centres"] == {}


# ------------------------------------------------------------------ 3. les qualifications dans la forme de coupe
def test_saison_et_matchs_de_qualification():
    assert C4.saison_qualif("2017-06-27") == "1718" and C4.saison_qualif("2017-05-31") == "1617"
    assert C4.saison_qualif("2020-09-30") == "2021" and EC.COUPES.keys() >= set(C4.QUALIFS.values())
    doc = {"matchs": {"CLQ": {"1": ["2017-06-27T18:00Z", "A", "B", 2, 1, "post"],
                              "2": ["2017-07-04T18:00Z", "B", "A", 3, 2, "post", "ap", [2, 2]],       # prolongation : score à 90 minutes
                              "3": ["2017-07-05T18:00Z", "C", "D", 1, 0, "post", "tab", None],        # 90 minutes inconnues : écarté
                              "4": ["2017-07-11T18:00Z", "C", "A", None, None, "pre"],
                              "5": ["2017-07-12T18:00Z", "C", "B", 4, 4, "annule"]},
                      "ELQ": {"6": ["2017-08-24T18:00Z", "E", "F", 0, 0, "post"]},
                      "CL": {"7": ["2017-09-12T18:00Z", "A", "E", 1, 1, "post"]}}}
    ms = C4.matchs_qualifs(doc)
    assert [(m["coupe"], m["dom"], m["x"], m["y"], m["s"]) for m in ms] == [
        ("CLQ", "A", 2, 1, "1718"), ("CLQ", "B", 2, 2, "1718"), ("ELQ", "E", 0, 0, "1718")]
    assert ms[0]["L"] == dt.date(2017, 6, 26).toordinal() and C4.matchs_qualifs(None) == [] and C4.matchs_qualifs({}) == []
    assert [m["coupe"] for m in C4.matchs_qualifs(doc, {"ELQ": "EL"})] == ["ELQ"]
    assert C4.est_qualif({"coupe": "ECLQ"}) and not C4.est_qualif({"coupe": "CL"})


def _ligne(coupe, o, s, dom, ext, x, y):
    return {"coupe": coupe, "s": s, "L": o - dt.date.fromordinal(o).weekday(), "o": o, "x": x, "y": y,
            "dom0": dom[1], "ext0": ext[1], "dom": dom[1], "ext": ext[1], "idd": dom[0], "ide": ext[0], "ko": False,
            "retour": False, "connus": 0, "avant": False}


def test_niveaux_des_qualifications_et_forme():
    INC = (C2.INCONNU, 0.0, 0.0)
    p0 = {"coupes": {"CL": {"c": 0.1, "h": 0.2}, "EL": {"c": 0.0, "h": 0.3}},
          "decalages": {C2.INCONNU: {"att": -0.3, "def": -0.2}}, "rho": 0.0}
    j = dt.date(2019, 7, 9).toordinal()
    P, Q, E = ((C2.INCONNU, "Petit"), INC), ((C2.INCONNU, "Autre"), INC), (("E0", "Club"), ("E0", 0.2, 0.1))
    Lq = [_ligne("CLQ", j + i, "1920", P, Q, 3, 1) for i in range(120)]
    niv = C4.niveaux_qualifs(p0, Lq, n_min=100)
    k = niv["CLQ"]
    nu = {**p0, "coupes": {**p0["coupes"], "CLQ": k}}
    lam, mu = C2.attendus(nu, Lq[0], base=True)
    assert abs(lam - 3) < 1e-3 and abs(mu - 1) < 1e-3 and k["n"] == 120 and k["h_ko"] == 0.0     # en moyenne, attendu = marqué
    assert niv["ELQ"] == {**k, "n": 0, "herite_de": "CLQ"}                                         # l'autre tour préliminaire
    assert niv["ECLQ"] == {**k, "n": 0, "herite_de": "CLQ"}                                        # ELQ n'est pas appris : le plus fourni
    peu = C4.niveaux_qualifs(p0, Lq[:50], n_min=100)                                               # trop peu : la coupe elle-même
    assert peu["CLQ"] == {"c": 0.1, "h": 0.2, "h_ko": 0.0, "n": 0, "herite_de": "CL"} and peu["ELQ"]["herite_de"] == "EL"
    assert "ECLQ" not in peu                                                                       # ni tour ni coupe connus
    # la forme : les matchs de qualification comptent dès que p0 connaît leur niveau, jamais avant le lundi du match
    o = dt.date(2019, 9, 17).toordinal()
    quali = [_ligne("CLQ", j, "1920", P, Q, 4, 0), _ligne("CLQ", j + 7, "1920", Q, P, 0, 3)]
    coupe = _ligne("CL", o, "1920", P, E, None, None)
    sans = C2.formes(quali + [coupe], p0)[-1]
    avec = C2.formes(quali + [coupe], {**p0, "coupes": {**p0["coupes"], **peu}})[-1]
    assert sans["dom"] == INC and avec["dom"][1] > 0.25 and avec["dom"][2] > 0.05 and avec["ext"] == E[1]
    tot = C2.formes(quali + [_ligne("CL", j + 8, "1920", P, E, None, None)], {**p0, "coupes": {**p0["coupes"], **peu}})[-1]
    assert 0 < tot["dom"][1] < avec["dom"][1]                              # même semaine que le retour : seul l'aller compte


def test_comptage_des_matchs_connus_avant_apres():
    INC = (C2.INCONNU, 0.0, 0.0)
    P, Q, E = ((C2.INCONNU, "Petit"), INC), ((C2.INCONNU, "Autre"), INC), (("E0", "Club"), ("E0", 0.2, 0.1))
    j = dt.date(2019, 7, 9).toordinal()
    o = dt.date(2019, 9, 17).toordinal()
    L = [_ligne("CLQ", j, "1920", P, Q, 1, 0), _ligne("CLQ", j + 7, "1920", Q, P, 1, 1), _ligne("CLQ", j + 14, "1920", P, E, 2, 0),
         _ligne("CL", o, "1920", P, E, 1, 1), _ligne("CL", o + 14, "1920", E, P, 2, 0), _ligne("EL", o + 15, "1920", Q, E, None, None),
         _ligne("CL", o + 3 * 365, "2223", P, E, 0, 0)]
    h = C4.compter_historique(L, ["CL", "EL"])
    assert h["CL"]["equipes"] == 3 and h["EL"]["equipes"] == 1 and h["toutes"]["equipes"] == 4
    assert h["CL"]["avant"] == {"1": 0.3333, "3": 0.0, "6": 0.0} and h["CL"]["apres"] == {"1": 0.6667, "3": 0.6667, "6": 0.0}
    assert h["CL"]["moyenne_avant"] == 0.33 and h["CL"]["moyenne_apres"] == 2.33     # 0 → 3, 1 → 4, puis oublié trois saisons après
    assert h["EL"]["avant"]["1"] == 0.0 and h["EL"]["apres"] == {"1": 1.0, "3": 0.0, "6": 0.0}
    assert C4.compter_historique(L, ["CL"], saisons=["2223"])["CL"] == {
        "equipes": 1, "avant": {"1": 0.0, "3": 0.0, "6": 0.0}, "apres": {"1": 0.0, "3": 0.0, "6": 0.0},
        "moyenne_avant": 0.0, "moyenne_apres": 0.0}
    vide = C4.compter_historique([], ["CL"])
    assert vide["CL"]["equipes"] == 0 and vide["CL"]["avant"]["1"] is None and vide["toutes"]["moyenne_apres"] is None


def test_modele_sans_qualification_egal_au_987():
    _r, etu, chs, reg, table, coupes, dq, _j, _o = _v4()
    import etude_coupes_v3_foot as E3
    ms = [m for m in E3.matchs_joues(coupes, ["CA", "CB"]) if m["s"] in set(T.APP)]
    L = C3.enrichir(C2.preparer(ms, chs, reg, table), chs)
    a = C3.modele(L, L, list(chs), "E0", 4.0, {}, {"CB": "CA"})
    b = C4.modele(L, L, list(chs), "E0", 4.0, {}, {"CB": "CA"}, KW["qualifs"], KW["herite_qualifs"])
    assert a[0] == b[0] and a[1] == b[1] and [l["dom"] for l in a[2]] == [l["dom"] for l in b[2]]
    r3 = C3.rejouer(L, list(chs), "E0", 4.0, {}, T.APP, T.SAISONS[3:5], {"CB": "CA"})
    r4 = C4.rejouer(L, list(chs), "E0", 4.0, {}, T.APP, T.SAISONS[3:5], {"CB": "CA"}, KW["qualifs"], KW["herite_qualifs"])
    assert len(r3) == len(r4) > 400 and all(abs(x["p"]["1"] - y["p"]["1"]) < 1e-12 for x, y in zip(r3, r4))
    assert all(y["lam"] > 0 and y["mu"] > 0 for y in r4) and C4.comparer(r3, r4)["gain"] == 0.0 and not C4.comparer(r3, r4)["retenue"]
    assert C4.comparer(r3, r4[:-1]) == {"n": len(r3), "gain": None, "retenue": False}
    # avec des qualifications : jamais apprises ni prédites, seulement dans la forme
    mq = [m for m in C4.matchs_qualifs(dq, KW["qualifs"]) if m["s"] in set(T.APP)]
    tous = sorted(ms + mq, key=lambda m: (m["o"], m["coupe"]))
    Lq = C3.enrichir(C2.preparer(tous, chs, reg, table), chs)
    p0, p1, avec = C4.modele(Lq, Lq, list(chs), "E0", 4.0, {}, {"CB": "CA"}, KW["qualifs"], KW["herite_qualifs"])
    assert set(p1["coupes"]) == {"CA", "CB"} and set(p0["coupes"]) == {"CA", "CB", "CAQ", "CBQ"} and p1["n"] == a[1]["n"]
    assert {k: v for k, v in p0["coupes"].items() if k in ("CA", "CB")} == a[0]["coupes"] and p0["decalages"] == a[0]["decalages"]
    rq = C4.rejouer(Lq, list(chs), "E0", 4.0, {}, T.APP, T.SAISONS[3:5], {"CB": "CA"}, KW["qualifs"], KW["herite_qualifs"])
    assert len(rq) == len(r4) and {l["coupe"] for l in rq} == {"CA", "CB"}
    assert any(abs(x["p"]["1"] - y["p"]["1"]) > 1e-6 for x, y in zip(rq, r4))               # la forme a changé


# ------------------------------------------------------------------ 4. l'étude v4 : décidée sur l'apprentissage seulement
def test_candidat_993_decide_sans_le_jugement():
    a, b = _v4("appr")[0], _v4("triche_appr")[0]
    assert a["candidat"] == b["candidat"] and a["buts"] == b["buts"]             # les scores du jugement n'y changent RIEN
    assert a["qualifications"]["choix"] == b["qualifications"]["choix"] and a["candidat"]["ajustement"] == ["1112", "1415"]
    r, t = _v4()[0], _v4("triche")[0]
    c, ct = r["candidat"], t["candidat"]
    for cle in ("options", "choix_qualifs", "choix_buts", "qualifs", "nul"):
        assert c[cle] == ct[cle] == a["candidat"][cle], cle                       # les CHOIX ne lisent jamais le jugement
    assert r["buts"] == t["buts"] == a["buts"]                                    # ni les pentes imprimées
    assert c["buts"]["options"] == ct["buts"]["options"] and c["ajustement"] == ["1112", "1617"]
    assert c["parametres"] != ct["parametres"] and c["id"] != ct["id"] != a["candidat"]["id"]   # seuls les coefficients sont ajustés partout
    out3 = _v4()[8]
    assert c["id"].startswith("993-") and len(c["id"]) == 14 and c["succede_a"] == out3["candidat"]["id"] and c["score_90"] is True
    assert c["options"] == out3["candidat"]["options"] and c["nul"] == out3["candidat"]["nul"]   # relus du 987, pas rejugés
    assert c["championnats"] == ["E0", "ZZ"] and c["fantome"] == {"n": 150, "erreurs_types": 2.0}
    q = c["choix_qualifs"]
    assert q["retenue"] == bool(q["gain"] >= 0.001 and q["gain"] > 2 * q["erreur_type"]) == c["qualifs"] is False   # du bruit : écartées
    assert c["codes_qualifs"] == {} and set(c["parametres_forme"]["coupes"]) == {"CA", "CB"}
    for o, v in c["choix_buts"]["options"].items():
        assert v["retenue"] == bool(v["gain"] >= 0.001 and v["gain"] > 2 * v["erreur_type"]) == c["buts"]["options"][o], o
    assert list(c["choix_buts"]["options"]) == list(C4.OPTIONS_BUTS) and set(c["recalage"]) == {"CA", "CB"}
    # aucune mesure sur le jugement n'est écrite ni affichée ; les pentes sont celles du rejeu de l'apprentissage
    txt = json.dumps(r)
    for mot in ("gain_moities", "ece_modele", "ll_naif", "seuil_q95", "publiable"):
        assert mot not in txt, mot
    n_app = len(C4.rejouer([], [], "E0", 4.0, {}, [], [], {})) + r["buts"]["choix"]["n"]
    assert set(r["buts"]["pentes"]) == {"brut", "reference", "corrige"} and r["buts"]["pentes"]["brut"]["toutes"]["n"] == n_app == 960
    for nom in ("brut", "reference", "corrige"):
        d = r["buts"]["pentes"][nom]["toutes"]
        assert d["plus2.5"]["pente"] is not None and len(d["btts"]["tiers"]) == 3, nom
    journal = "\n".join(_v4()[7])
    for bout in ("qualifications dans la forme : gain", "correction retrecissement", "correction rho_coupe",
                 "correction surdispersion", "pentes (avant : grille brute du candidat, apprentissage)",
                 "pentes (avant : avec le recalage logistique du 987, apprentissage)",
                 "pentes (après : corrections retenues, apprentissage)", "candidat 993-", "part avec au moins 1 :"):
        assert bout in journal, bout
    assert "moitiés" not in journal and "jugement" not in journal
    # le comptage : avant / après, croissant avec les qualifications
    h = r["qualifications"]["historique"]["toutes_saisons"]["toutes"]
    assert r["qualifications"]["matchs"] == {"CAQ": 360, "CBQ": 360} and r["qualifications"]["seuils"] == [1, 3, 6]
    assert h["equipes"] > 1000 and h["moyenne_apres"] > h["moyenne_avant"] and all(h["apres"][s] >= h["avant"][s] for s in h["avant"])
    assert r["prolongations"] == {"prolongations": 0, "ecartes": 0}


def test_qualifications_retenues_quand_elles_renseignent():
    r, journal = _monde_petits()
    c = r["candidat"]
    q = c["choix_qualifs"]
    assert q["retenue"] is True and q["gain"] > 0.005 and q["gain"] > 2 * q["erreur_type"] and c["qualifs"] is True
    assert c["codes_qualifs"] == {"CAQ": "CA", "CBQ": "CB"} and set(c["parametres_forme"]["coupes"]) == {"CA", "CB", "CAQ", "CBQ"}
    assert set(c["parametres"]["coupes"]) == {"CA", "CB"} and c["parametres_forme"]["coupes"]["CAQ"]["n"] > 1000
    h = r["qualifications"]["historique"]["apprentissage"]["toutes"]
    assert h["moyenne_apres"] > 3 * h["moyenne_avant"] and h["apres"]["6"] > h["avant"]["6"]
    assert any("retenues" in l for l in journal)


def test_json_d_etude_v4_sans_nom_ni_mot_interdit():
    for doc in (_v4()[0], _monde_petits()[0]):
        txt = json.dumps(doc, ensure_ascii=False, allow_nan=False).lower()
        for mot in INTERDITS + NOMS_MONDE:
            assert mot not in txt, mot


def test_etude_v4_refus_et_candidat_garde(tmp_path, monkeypatch, capsys):
    auj = dt.date.today()
    assert len(E4.manques_qualifs(None, auj)) == 3 and len(E4.manques_qualifs({"jusqua": {"CLQ": 2012}}, auj)) == 3
    assert E4.manques_qualifs({"jusqua": {q: auj.year + 1 for q in ES.QUALIFS}}, auj) == []
    # main : tout est isolé dans tmp_path (ni le vrai foot/brut, ni les vraies études)
    monkeypatch.setattr(CO, "BRUT", str(tmp_path / "brut"))
    for nom in ("F_COUPES", "F_QUALIFS", "F_DETAILS", "F_NOMS"):
        monkeypatch.setattr(ES, nom, str(tmp_path / "brut" / os.path.basename(getattr(ES, nom))))
    for nom in ("SORTIE", "SORTIE_V2", "SORTIE_V3"):
        monkeypatch.setattr(E4, nom, str(tmp_path / os.path.basename(getattr(E4, nom))))
    assert E4.main([]) == 0
    doc = json.load(open(tmp_path / "etude_coupes_v4_foot.json", encoding="utf-8"))
    assert doc["etat"] == "donnees_incompletes" and "candidat" not in doc and doc["paquet"] == 993
    assert any("987" in m for m in doc["manques"]) and any("qualifications CLQ" in m for m in doc["manques"])
    assert "aucun candidat livré" in capsys.readouterr().out
    # un candidat déjà livré n'est jamais effacé par un refus
    json.dump({"etat": "juge", "candidat": {"id": "993-deja"}}, open(tmp_path / "etude_coupes_v4_foot.json", "w", encoding="utf-8"))
    assert E4.main(["--malgre-absences"]) == 0
    doc = json.load(open(tmp_path / "etude_coupes_v4_foot.json", encoding="utf-8"))
    assert doc["etat"] == "juge" and doc["candidat"] == {"id": "993-deja"} and "dernier_refus" in doc
    # quel candidat écrire : déjà livré → gardé ; rien de retenu → aucun (le 987 reste suivi) ; sinon le nouveau
    rien, retenu = _v4()[0], _monde_petits()[0]
    assert not rien["candidat"]["qualifs"] and not any(rien["candidat"]["buts"]["options"].values())
    a, phrase = E4.livrer(rien, None)
    assert a["candidat"] is None and a["candidat_non_livre"] == rien["candidat"]["id"] and "AUCUN candidat" in phrase
    assert a["buts"] == rien["buts"] and a["qualifications"] == rien["qualifications"]            # les diagnostics restent écrits
    b, phrase = E4.livrer(retenu, None)
    assert b is retenu and "NOUVEAU CANDIDAT 993-" in phrase and "repart de zéro" in phrase
    c, phrase = E4.livrer(retenu, {"id": "993-deja"})
    assert c["candidat"] == {"id": "993-deja"} and c["candidat_non_livre"] == retenu["candidat"]["id"] and "GARDÉ" in phrase
    for r_ in (rien, retenu):
        d, phrase = E4.livrer(r_, {"id": "993-deja"}, force=True)
        assert d is r_ and "repart" in phrase
    # un résultat sans candidat n'est pas lu par la production : le candidat du 987 reste suivi
    monkeypatch.setattr(PV, "ICI", str(tmp_path))
    json.dump({"etat": "juge", **a}, open(tmp_path / "etude_coupes_v4_foot.json", "w", encoding="utf-8"))
    assert PV.etude_v4() == {}
    assert "AUCUN CANDIDAT N'EST LIVRÉ" in E4.__doc__ and 'livrer(r, ancien, "--nouveau-candidat" in argv)' in open(
        os.path.join(R, "foot", "etude_coupes_v4_foot.py"), encoding="utf-8").read()


# ------------------------------------------------------------------ 5. ESPN : la collecte des tours préliminaires
def _ev(i, jour, dom="A", ext="B", sd=1, se=0, etat="post", **plus):
    return T7._ev(str(i), jour, dom, ext, sd, se, etat=etat, **plus)


def _isoler(tmp_path, monkeypatch):
    monkeypatch.setattr(ES, "F_QUALIFS", str(tmp_path / "coupes_qualifs.json.gz"))
    monkeypatch.setattr(ES, "F_FORMATS", str(tmp_path / "espn_formats.json"))
    monkeypatch.setattr(ES, "MODE_JOUR", set(ES.MODE_JOUR_DEFAUT))
    monkeypatch.setitem(ES.TOUT, "oui", False)
    ES.reinitialiser()


def test_qualifs_collecte_au_mois(tmp_path, monkeypatch, capsys):
    _isoler(tmp_path, monkeypatch)
    assert ES.QUALIFS == {"CLQ": "uefa.champions_qual", "ELQ": "uefa.europa_qual", "ECLQ": "uefa.europa.conf_qual"}
    assert set(ES.QUALIFS.values()) <= ES.A_CONFIRMER and set(ES.QUALIFS).isdisjoint(ES.COUPES) and ES.BUDGET_QUALIFS == 300
    assert ES.fenetre_qualifs(2019) == (dt.date(2019, 6, 20), dt.date(2019, 8, 31))
    assert ES.fenetre_qualifs(2020) == (dt.date(2020, 8, 1), dt.date(2020, 10, 5))
    assert ES.charger_qualifs() == {"maj": None, "jusqua": {}, "vides": {}, "matchs": {}}
    vus = []

    def get(u):
        vus.append(u)
        q = u.split("dates=")[-1] if "dates=" in u else ""
        if "-" in q or "europa_qual" in u:                     # la plage est refusée ; la Ligue Europa ne répond pas
            return None
        if not q:
            return {"events": [], "leagues": [{"name": "x"}]}
        mois = "09" if q[:4] == "2020" else "07"               # 2020 : l'été décalé
        if len(q) == 6 and q[4:] == mois and "champions_qual" in u:
            ev = [_ev(q + "1", f"{q[:4]}-{mois}-12", "Petit Club", "Autre Club", 2, 1),
                  _ev(q + "2", f"{q[:4]}-{mois}-19", "Autre Club", "Petit Club", 0, 0, etat="pre")]
            if q[:4] == "2015":                                # allé en prolongation : fin et score à 90 minutes gardés
                ev.append(_ev(q + "3", "2015-07-21", "A", "B", 2, 1, nom="STATUS_FINAL_AET",
                              h={"linescores": [{"value": 1}, {"value": 0}, {"value": 1}]},
                              a={"linescores": [{"value": 0}, {"value": 1}, {"value": 0}]}))
            return {"events": ev}
        if len(q) == 6 and "conf_qual" in u and q == "202208":
            return {"events": [_ev("c1", "2022-08-04", "C", "D", 3, 3)]}
        return {"events": []}
    assert ES.qualifs(get, dt.date(2026, 12, 14), "2026-12-14T10:00Z") == 0
    doc = ES.charger_qualifs()
    assert doc["v"] == 993 and doc["maj"] == "2026-12-14T10:00Z" and doc["jusqua"] == {"CLQ": 2027, "ECLQ": 2027}
    cl = doc["matchs"]["CLQ"]
    assert len(cl) == 16 * 2 + 1 and cl["2012071"] == ["2012-07-12T19:00Z", "Petit Club", "Autre Club", 2, 1, "post"]
    assert cl["2012072"][5] == "pre" and cl["2015073"][3:] == [2, 1, "post", "ap", [1, 1]]
    assert doc["matchs"]["ELQ"] == {} and "ELQ" not in doc["jusqua"]                 # code refusé : écarté, à relire plus tard
    assert doc["matchs"]["ECLQ"] == {"c1": ["2022-08-04T19:00Z", "C", "D", 3, 3, "post"]}
    assert doc["vides"]["CLQ"] == [] and doc["vides"]["ECLQ"] == [2021, 2023, 2024, 2025, 2026]
    assert not any("conf_qual" in u and "dates=2019" in u for u in vus)             # la Conference League commence en 2021
    assert sum("europa_qual" in u for u in vus) == 1                                 # une seule lecture pour un code refusé
    # au mois : trois requêtes par été ; une fenêtre vide ne coûte que les jours de sonde (21) ; rien hors de l'été
    assert sum("champions_qual" in u for u in vus) <= 2 + 3 * 16
    assert sum("conf_qual" in u for u in vus) <= 2 + 3 * 6 + 21 * 5
    assert not any(re.search(r"dates=\d{4}(01|02|03|04|05|09|10|11|12)", u) for u in vus if "dates=2020" not in u)
    assert "uefa.champions_qual" not in ES.MODE_JOUR and not os.path.exists(tmp_path / "espn_formats.json")
    out = capsys.readouterr().out
    assert "CLQ : 33 matchs de qualification connus" in out and "ELQ : code uefa.europa_qual refusé" in out
    # les matchs se lisent comme des matchs de coupe, au score des 90 minutes
    ms = C4.matchs_qualifs(doc)
    assert len(ms) == 16 + 1 + 1 and {m["coupe"] for m in ms} == {"CLQ", "ECLQ"}
    assert [(m["x"], m["y"]) for m in ms if m["dom"] == "A"] == [(1, 1)]
    # second passage : à jour → plus aucune lecture pour les codes lus (le code refusé est réessayé une fois)
    vus.clear()
    assert ES.qualifs(get, dt.date(2026, 12, 15), "x") == 0 and len(vus) == 1 and "europa_qual" in vus[0]
    assert ES.charger_qualifs()["matchs"]["CLQ"] == cl
    ES.reinitialiser()


def test_qualifs_budget_et_reprise(tmp_path, monkeypatch):
    _isoler(tmp_path, monkeypatch)
    monkeypatch.setattr(ES, "BUDGET_QUALIFS", 12)
    monkeypatch.setattr(ES, "QUALIFS", {"CLQ": "uefa.champions_qual"})
    vus = []

    def get(u):
        vus.append(u)
        q = u.split("dates=")[-1] if "dates=" in u else ""
        if "-" in q:
            return None
        mois = "09" if q[:4] == "2020" else "07"
        if len(q) == 6 and q[4:] == mois:
            return {"events": [_ev(q, f"{q[:4]}-{mois}-10")]}
        return {"events": []}
    auj = dt.date(2026, 12, 14)
    assert ES.qualifs(get, auj, "a") == 0
    d1 = ES.charger_qualifs()
    assert 2012 < d1["jusqua"]["CLQ"] < 2020 and len(vus) <= 12 + 4                  # le budget arrête le passage
    n1 = len(d1["matchs"]["CLQ"])
    for _ in range(6):
        ES.qualifs(get, auj, "b")
    d2 = ES.charger_qualifs()
    assert d2["jusqua"]["CLQ"] == 2027 and len(d2["matchs"]["CLQ"]) == 16 > n1       # repris là où il s'était arrêté
    monkeypatch.setitem(ES.TOUT, "oui", True)                                         # « --tout » : tout en un passage
    os.remove(tmp_path / "coupes_qualifs.json.gz")
    assert ES.qualifs(get, auj, "c") == 0 and ES.charger_qualifs()["jusqua"]["CLQ"] == 2027
    ES.reinitialiser()


def test_qualifs_mois_vide_passe_au_jour(tmp_path, monkeypatch, capsys):
    _isoler(tmp_path, monkeypatch)
    monkeypatch.setattr(ES, "QUALIFS", {"CLQ": "uefa.champions_qual"})
    monkeypatch.setattr(ES, "BUDGET_QUALIFS", 150)
    vus = []

    def get(u):
        vus.append(u)
        q = u.split("dates=")[-1] if "dates=" in u else ""
        if "-" in q:
            return None
        if len(q) == 8 and q[4:] in ("0712", "0726", "0802") and q[:4] != "2011":   # le tableau au JOUR a les matchs
            return {"events": [_ev(q, f"{q[:4]}-{q[4:6]}-{q[6:]}")]}
        return {"events": []}                                                        # le tableau au MOIS est vide
    assert ES.qualifs(get, dt.date(2026, 12, 14), "a") == 0
    doc = ES.charger_qualifs()
    assert "uefa.champions_qual" in ES.MODE_JOUR                                      # retenu pour les passages suivants
    assert json.load(open(tmp_path / "espn_formats.json", encoding="utf-8"))["jour"] == ["uefa.champions_qual"]
    assert doc["vides"]["CLQ"] == [2011]                                             # été vraiment vide : noté, jamais relu
    assert {k[:4] for k in doc["matchs"]["CLQ"]} == {"2012", "2013"} and len(doc["matchs"]["CLQ"]) == 6
    assert doc["jusqua"]["CLQ"] == 2014 and len(vus) <= 150 + 73                     # au jour : un été coûte 73 lectures
    assert "se lit jour par jour" in capsys.readouterr().out
    ES.reinitialiser()


def test_qualifs_ete_en_cours(tmp_path, monkeypatch):
    _isoler(tmp_path, monkeypatch)
    monkeypatch.setattr(ES, "QUALIFS", {"CLQ": "uefa.champions_qual"})
    with gzip.open(tmp_path / "coupes_qualifs.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"jusqua": {"CLQ": 2027}, "matchs": {"CLQ": {"vieux": ["2026-07-08T18:00Z", "A", "B", 1, 0, "post"]}}}, f)
    vus = []

    def get(u):
        vus.append(u)
        q = u.split("dates=")[-1] if "dates=" in u else ""
        if "-" in q:
            return None
        if q == "202707":
            return {"events": [_ev("n1", "2027-07-13", "C", "D", 2, 2), _ev("n2", "2027-07-20", "D", "C", 0, 0, etat="pre")]}
        return {"events": []}
    assert ES.qualifs(get, dt.date(2027, 3, 1), "a") == 0 and vus == []               # avant l'été : aucune lecture
    assert ES.qualifs(get, dt.date(2027, 7, 15), "b") == 0
    doc = ES.charger_qualifs()
    assert set(doc["matchs"]["CLQ"]) == {"vieux", "n1", "n2"} and doc["jusqua"]["CLQ"] == 2027   # l'été reste ouvert
    assert doc["vides"] == {"CLQ": []} and 0 < len(vus) <= 5
    vus.clear()
    assert ES.qualifs(get, dt.date(2027, 10, 15), "c") == 0                           # 30 jours après la fin : relu en entier, clos
    assert ES.charger_qualifs()["jusqua"]["CLQ"] == 2028 and any("dates=202706" in u for u in vus)
    # un fichier abîmé ne bloque pas
    open(tmp_path / "coupes_qualifs.json.gz", "wb").write(b"pas du gzip")
    assert ES.charger_qualifs()["matchs"] == {}
    ES.reinitialiser()


def test_sonde_993_ne_s_arrete_jamais(tmp_path, monkeypatch, capsys):
    _isoler(tmp_path, monkeypatch)
    monkeypatch.setattr(CO, "BRUT", str(tmp_path))

    def get(u):
        q = u.split("dates=")[-1] if "dates=" in u else ""
        if "europa_qual" in u:
            return None
        if q == "202607":
            return {"events": []}
        if q == "20260722":
            return {"events": [_ev("1", "2026-07-22"), _ev("2", "2026-07-22")]}
        if q == "201607":
            return {"events": [_ev("3", "2016-07-12")]}
        return {"events": [], "leagues": [{"name": "Tours préliminaires"}]}
    ES.sonde_993(get, dt.date(2026, 12, 14))
    out = capsys.readouterr().out
    assert "--- 993." in out and re.search(r"^qualifs CLQ\s+uefa\.champions_qual\s+HTTP .* répond", out, flags=re.M)
    assert re.search(r"^qualifs ELQ\s+uefa\.europa_qual\s+HTTP .* REFUSÉ", out, flags=re.M)
    assert "juillet 2026 au mois : 0 matchs" in out and "juillet 2016 au mois : 1 matchs (1 avec score" in out
    assert "au jour, 22-24 juillet 2026 : [2, 0, 0]" in out and "fichier : 0 matchs" in out
    ligne = [l for l in out.splitlines() if l.startswith("qualifs ECLQ")][0]
    assert "juillet 2016" not in ligne and "juillet 2012" not in ligne                # pas avant sa première saison
    ES.sonde_993(lambda u: None, dt.date(2026, 6, 1))                                  # ESPN muet : la sonde va au bout
    assert "juillet 2025" not in capsys.readouterr().out
    ES.reinitialiser()
    ES.main(["--sonde"], get=lambda u: {"events": [], "items": []})
    assert "--- 993." in capsys.readouterr().out
    src = open(os.path.join(R, "foot", "espn_foot.py"), encoding="utf-8").read()
    assert "sonde_993(get, auj)" in src and "sonde 993 interrompue" in src and 'if "--qualifs" in argv:' in src
    ES.reinitialiser()


# ------------------------------------------------------------------ 6. la production : le candidat 993 dans le fantôme
def _renommer(d: dict) -> dict:
    noms = {"CA": "CL", "CB": "EL", "CAQ": "CLQ", "CBQ": "ELQ"}
    return {noms.get(k, k): v for k, v in d.items()}


def _prod():
    """La production du 987 (monde fabriqué, coupes renommées CL / EL) et un candidat 993 : celui de l'étude v4, avec
    les qualifications dans la forme et une correction des buts imposées (pour éprouver le chemin de production)."""
    etu, doc, table, docs, v3 = T7._prod()
    r = _v4()[0]
    c = json.loads(json.dumps(r["candidat"]))
    p0 = c["parametres_forme"]["coupes"]
    c["parametres_forme"]["coupes"] = _renommer({**p0, "CAQ": {"c": 0.3, "h": 0.2, "h_ko": 0.0, "n": 300},
                                                "CBQ": {"c": 0.3, "h": 0.2, "h_ko": 0.0, "n": 0, "herite_de": "CAQ"}})
    c["parametres"]["coupes"] = _renommer(c["parametres"]["coupes"])
    c["recalage"] = _renommer(c["recalage"])
    c["qualifs"], c["codes_qualifs"] = True, {"CLQ": "CL", "ELQ": "EL"}
    c["buts"] = {"options": {"retrecissement": True, "rho_coupe": False, "surdispersion": False}, "gamma": [0.4, 1.0],
                 "centres": {"_": {"a": 0.2, "e": 0.1, "m": 0.2, "n": 0.1}}, "rho": {"_": 0.0}, "phi": 0.0,
                 "logistique": None, "n": 0}
    c["id"] = "993-fabrique01"
    dq = {"matchs": {"CLQ": {f"q{i}": [f"2016-07-{12 + i:02d}T18:00Z", "Lointain 03", "Lointain 05", 5, 0, "post"] for i in range(6)},
                     "ELQ": {"vieux": ["2012-07-10T18:00Z", "Lointain 03", "Lointain 05", 0, 9, "post"]}}}
    return etu, doc, table, docs, v3, c, dq


def test_production_candidat_993(tmp_path, monkeypatch):
    etu, doc, table, docs, v3, c, dq = _prod()
    auj, maintenant, ch = dt.date(2017, 3, 1), "2017-03-01T08:00Z", (lambda d: docs[d])
    pubs = PV.publiables_coupes(etu, None, v3=v3)
    v4 = {"etat": "juge", "candidat": c}
    v3b = PV.avec_candidat_993(v3, v4)
    assert v3b["candidat"]["id"] == "993-fabrique01" and v3b["coupes"] == v3["coupes"] and v3["candidat"]["id"].startswith("987-")
    assert PV.avec_candidat_993(v3, {}) is v3 and PV.avec_candidat_993(v3, None) is v3 and PV.avec_candidat_993({}, v4) == {}
    avant = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3)
    src = {"details": {}, "qualifs": dq}
    ms = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3b, sources_candidat=src)
    sans_q = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3b, sources_candidat={"details": {}, "qualifs": {}})
    assert [m["id"] for m in ms] == [m["id"] for m in avant] and len(ms) == 4
    for m, a in zip(ms, avant):
        assert m["p"] == a["p"] and m["buts"] == a["buts"] and m.get("scores") == a.get("scores")    # le PUBLIÉ ne change pas
        assert m["_fant"]["id"] == "993-fabrique01" and m["_fant"]["pub"] == a["_fant"]["pub"]
        assert set(m["_fant"]["cand"]) == {"1n2", "plus2.5", "btts"} and abs(sum(m["_fant"]["cand"]["1n2"].values()) - 1) < 3e-4
        assert all(0 < m["_fant"]["cand"][k] < 1 for k in ("plus2.5", "btts"))
    # les qualifications changent la forme des équipes « inconnues » du candidat, et d'elles seulement
    par = {m["id"].split(":", 2)[2]: (m, s) for m, s in zip(ms, sans_q)}
    m, s = par["Lointain 03:Club Alpha 04"]
    assert m["_fant"]["cand"]["1n2"]["1"] > s["_fant"]["cand"]["1n2"]["1"] + 0.02            # six 5-0 en qualification : plus forte
    m, s = par["Jamais Vue:Lointain 05"]
    assert m["_fant"]["cand"]["1n2"]["1"] > s["_fant"]["cand"]["1n2"]["1"] + 0.02            # son adversaire en a pris six
    m, s = par["Club Alpha 01:FC Zéta 02"]
    assert m["_fant"]["cand"] == s["_fant"]["cand"]                                          # deux équipes connues : inchangé
    # la correction des buts : seulement les deux pronostics de buts du candidat ; le chemin est celui de l'étude
    sans_b = copy.deepcopy(c)
    sans_b["buts"] = {"options": {o: False for o in C4.OPTIONS_BUTS}}
    nb = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3={**v3, "candidat": sans_b}, sources_candidat=src)
    for m, n in zip(ms, nb):
        assert m["_fant"]["cand"]["1n2"] == n["_fant"]["cand"]["1n2"]
        assert m["_fant"]["cand"]["plus2.5"] != n["_fant"]["cand"]["plus2.5"] and m["_fant"]["cand"]["btts"] != n["_fant"]["cand"]["btts"]
    import etude_coupes_foot as EC_
    passes = [x for x in EC_.matchs_joues(doc, ["CL", "EL"]) if C2.annee(x["s"]) >= 2014]
    pc = PV.passes_candidat(c, passes, {"coupes": doc, "details": {}, "qualifs": dq, "depuis": 2014})
    assert len(pc) == len(passes) + 6 and sum(1 for x in pc if x["coupe"] == "CLQ") == 6     # le match de 2012 est hors fenêtre
    assert PV.passes_candidat(v3["candidat"], passes, {"coupes": doc}) is passes and PV.passes_candidat(c, passes, None) is passes
    # sans sources données : les documents de foot/brut sont chargés (ici : un dossier fabriqué), seulement pour ce candidat
    monkeypatch.setattr(ES, "F_QUALIFS", str(tmp_path / "coupes_qualifs.json.gz"))
    monkeypatch.setattr(ES, "F_DETAILS", str(tmp_path / "coupes_details.json.gz"))
    with gzip.open(tmp_path / "coupes_qualifs.json.gz", "wt", encoding="utf-8") as f:
        json.dump(dq, f)
    disque = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3b)
    assert [m["_fant"] for m in disque] == [m["_fant"] for m in ms]
    os.remove(tmp_path / "coupes_qualifs.json.gz")
    absent = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3b)   # fichier absent : sans qualifications
    assert [m["_fant"] for m in absent] == [m["_fant"] for m in sans_q]
    monkeypatch.setattr(ES, "charger_qualifs", lambda: 1 / 0)                                 # le candidat du 987 ne lit rien de plus
    assert [m["_fant"] for m in PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3)] == [a["_fant"] for a in avant]
    casse = PV.predire_coupes(etu, doc, table, maintenant, auj, pubs, charger=ch, v3=v3b)     # candidat en panne : le publié passe
    assert [m["p"] for m in casse] == [a["p"] for a in avant] and all("_fant" not in m for m in casse)
    # le suivi fige les % ; aucun document du site ne contient le fantôme
    suivi = PV.suivre({}, ms, maintenant, {})
    assert suivi[ms[0]["id"]]["fant"]["id"] == "993-fabrique01"
    V = PV.versions(ms, PV.termines(suivi, auj, "2017-03-20T00:00Z"), {}, {}, {}, {}, [ms[0]["id"]], maintenant,
                    coupes={"CL": {"publiables": pubs["CL"], "historique": {}}})
    for nom, v in V.items():
        txt = json.dumps(v)
        assert "fant" not in txt and '"cand"' not in txt and "993-" not in txt, nom


def test_changement_de_candidat_remet_le_fantome_a_zero():
    pub = {"CL": ["1n2"], "EL": ["1n2"], "ECL": []}
    s987 = T7._suivi(150, 0.5, 0.7, cid="987-ancien")
    e = C3.juger_fantome(s987, None, "987-ancien", "2027-02-02", list(PV.COUPES), pub)
    assert e["suivis"] == 150 and "1n2" in e["jugements"] and e["journal"]
    n = C3.juger_fantome(s987, copy.deepcopy(e), "993-nouveau", "2027-03-01", list(PV.COUPES), pub)
    assert n["candidat"] == "993-nouveau" and n["depuis"] == "2027-03-01" and n["suivis"] == 0      # les anciens matchs ne comptent plus
    assert n["jugements"] == {} and n["bascules"] == {} and n["promotions"] == {} and n["journal"] == e["journal"]
    assert C3.bascules(e, "993-nouveau") == set() and C3.promotions(e, "993-nouveau") == {}
    s993 = T7._suivi(150, 0.5, 0.7, cid="993-nouveau")
    n2 = C3.juger_fantome({**s987, **{k + "b": v for k, v in s993.items()}}, n, "993-nouveau", "2027-06-01", list(PV.COUPES), pub)
    assert n2["suivis"] == 150 and n2["jugements"]["1n2"]["n"] == 150                               # mêmes règles : 150 matchs, une fois


def test_production_etude_v4_absente_ou_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(PV, "ICI", str(tmp_path))
    assert PV.etude_v4() == {}
    complet = {"id": "993-x", "parametres": {"coupes": {}}, "parametres_forme": {"coupes": {}}}
    for contenu in ("pas du json", json.dumps([1]), json.dumps({"etat": "donnees_incompletes", "candidat": complet}),
                    json.dumps({"etat": "juge"}), json.dumps({"etat": "juge", "candidat": {"id": "993-x"}}),
                    json.dumps({"etat": "juge", "candidat": {**complet, "id": ""}})):
        open(tmp_path / "etude_coupes_v4_foot.json", "w", encoding="utf-8").write(contenu)
        assert PV.etude_v4() == {}, contenu
    open(tmp_path / "etude_coupes_v4_foot.json", "w", encoding="utf-8").write(json.dumps({"etat": "juge", "candidat": complet}))
    assert PV.etude_v4()["candidat"]["id"] == "993-x"
    v3 = {"etat": "juge", "coupes": {"CL": {}}, "candidat": {"id": "987-y"}}
    assert PV.avec_candidat_993(v3, PV.etude_v4())["candidat"]["id"] == "993-x" and v3["candidat"]["id"] == "987-y"
    src = open(os.path.join(R, "foot", "previsions_foot.py"), encoding="utf-8").read()
    assert "v3 = avec_candidat_993(etude_v3(), etude_v4())" in src


# ------------------------------------------------------------------ 7. workflows et contraintes
def test_workflows_993():
    W = os.path.join(R, ".github", "workflows")
    v4 = open(os.path.join(W, "foot_etude_coupes_v4.yml"), encoding="utf-8").read()
    q = open(os.path.join(W, "foot_quotidien.yml"), encoding="utf-8").read()
    s = open(os.path.join(W, "foot_espn_sonde.yml"), encoding="utf-8").read()
    for txt in (v4, q, s):
        for ligne in txt.splitlines():
            m = re.match(r"\s*-?\s*name:\s*(.*)$", ligne)
            if m:
                assert ": " not in m.group(1), ligne
        assert "secrets." not in txt or "R2_" in txt
        assert "\t" not in txt
    assert v4.startswith("name: Foot - étude des Coupes d'Europe v4 (paquet 993)\n") and "workflow_dispatch:" in v4
    assert "schedule" not in v4 and "secrets." not in v4 and "group: foot-quotidien" in v4
    assert "python foot/etude_coupes_v4_foot.py $OPTIONS" in v4 and "--qualifs --tout" in v4 and "--nouveau-candidat" in v4
    assert "git add -- foot/brut" in v4 and "foot/etude_coupes_v4_foot.json" in v4 and "continue-on-error: true" in v4
    etape = q[q.index("- name: Qualifications des Coupes d'Europe (993)"):q.index("- name: Publier les résultats")]
    assert "continue-on-error: true" in etape and "timeout-minutes: 8" in etape and "python foot/espn_foot.py --qualifs " in etape
    assert q.index("(988)") < q.index("(993)") < q.index("- name: Publier les résultats") < q.index("- name: Prévisions (coffre R2)")
    assert "python foot/espn_foot.py --sonde" in s and "993" in s and "secrets." not in s


def test_contraintes_du_paquet_993():
    for nom in ("coupes_v4_foot.py", "etude_coupes_v4_foot.py", "espn_foot.py", "previsions_foot.py"):
        chemin = os.path.join(R, "foot", nom)
        src = open(chemin, encoding="utf-8").read()
        for mod in ("scipy", "sklearn", "pandas", "yaml", "PIL", "requests"):
            assert not re.search(rf"^\s*(import|from)\s+{mod}\b", src, flags=re.M), (nom, mod)
        if os.path.exists("/usr/bin/python3.11"):
            r = subprocess.run(["/usr/bin/python3.11", "-m", "py_compile", chemin], capture_output=True, text=True,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPYCACHEPREFIX": "/tmp/pyc993"})
            assert r.returncode == 0, r.stderr
    # le modèle publié ne lit ni les qualifications ni la correction des buts : les briques du 983 / 987 ne les connaissent pas
    for nom in ("coupes_foot.py", "coupes_v2_foot.py", "coupes_v3_foot.py", "etude_coupes_v2_foot.py", "etude_coupes_v3_foot.py"):
        src = open(os.path.join(R, "foot", nom), encoding="utf-8").read()
        assert "coupes_v4_foot" not in src and "qualifs" not in src.lower().replace("qualif_", "").replace("qualification", ""), nom
    assert PV.CLE_FANTOME == "prive/foot/fantome.json" and PV.EXCEPTIONS_COUPES == {"CL": ["1n2"]}
    assert ES.COUPES == {"CL": "uefa.champions", "EL": "uefa.europa", "ECL": "uefa.europa.conf", "CDF": "fra.coupe_de_france"}


def test_998_qualifs_imposees_par_lucas():
    """998 : --qualifs-imposees met les qualifications dans le candidat même si la règle A les écarte (décision de
    Lucas, règle 5 écrite comme telle) ; le choix de A reste imprimé tel quel ; le candidat est alors livré."""
    src = open(os.path.join(R, "foot", "etude_coupes_v4_foot.py"), encoding="utf-8").read()
    assert "5. AJOUT DU 14/12/2026 (paquet 998)" in E4.__doc__ and "--qualifs-imposees" in src
    out3, etu, chs, reg, table, _c, _d, _det, _j = T7._v3()
    coupes = T7._v3()[5]
    journal = []
    r = E4.etudier(chs, reg, table, coupes, None, _qualifs_bruit(), etu, {"candidat": out3["candidat"]},
                   journal=journal.append, qualifs_imposees=True, **KW)
    c = r["candidat"]
    assert c["qualifs"] is True and c["codes_qualifs"]
    assert c["qualifs_imposees"] is (not r["qualifications"]["choix"]["retenue"])
    r2, phrase = E4.livrer(r, None)
    assert r2["candidat"]["id"] == c["id"] and "NOUVEAU CANDIDAT" in phrase
    w = open(os.path.join(R, ".github", "workflows", "foot_etude_coupes_v4.yml"), encoding="utf-8").read()
    assert "qualifs_imposees:" in w and '--qualifs-imposees' in w
