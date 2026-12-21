# -*- coding: utf-8 -*-
"""Paquet 1104 (21/12/2026, Lucas : « améliorer le 1N2 ») : foot/etude_1n2_diagnostic_foot.py — décomposition du Brier
par issue, bootstrap apparié, absence de fuite, réglages choisis sur l'apprentissage seulement, règle de retenue.

Données synthétiques uniquement (aucun réseau) ; rien n'est écrit dans le dépôt (tmp_path)."""
import copy
import datetime as dt
import inspect
import json
import os
import re
import sys

import numpy as np
import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

import etude_1n2_diagnostic_foot as M  # noqa: E402
import etude_face_a_face_plus25_foot as FF  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402

EQUIPES = [f"Club{i}" for i in range(10)]


def _doc_synthetique(graine=1104, saisons=None):
    """Un championnat de 10 équipes, aller-retour (90 matchs par saison), buts de Poisson selon des forces fixes ;
    une journée sur quatre en semaine (mercredi)."""
    rng = np.random.default_rng(graine)
    force = rng.normal(0, 0.3, len(EQUIPES))
    saisons = saisons or [f"{a:02d}{a + 1:02d}" for a in range(14, 26)]
    doc = {"div": "E0", "saisons": {}}
    n = len(EQUIPES)
    for s in saisons:
        debut = dt.date(2000 + int(s[:2]), 8, 9)
        tours = []
        ordre = list(range(n))
        for t in range(n - 1):                           # méthode du cercle
            tours.append([(ordre[i], ordre[n - 1 - i]) for i in range(n // 2)])
            ordre = [ordre[0]] + [ordre[-1]] + ordre[1:-1]
        tours += [[(b, a) for a, b in t] for t in tours]
        lignes = []
        for j, t in enumerate(tours):
            jour = debut + dt.timedelta(days=7 * j + (4 if j % 4 == 3 else 0))
            for a, b in t:
                lam = np.exp(0.25 + 0.3 + force[a] - force[b])
                mu = np.exp(0.25 + force[b] - force[a])
                x, y = int(rng.poisson(lam)), int(rng.poisson(mu))
                cx, cy = x + int(rng.poisson(2)), y + int(rng.poisson(2))
                lignes.append([jour.isoformat(), "15:00", EQUIPES[a], EQUIPES[b], x, y, 0, 0, cx + 5, cy + 5, cx, cy,
                               5, 5, 1, 1, 0, 0])
        doc["saisons"][s] = lignes
    return doc


def _csv_clotures(doc, s):
    """Un « fichier » Football-Data de la saison s : clôtures 1N2 du grand book (mesure seulement)."""
    L = ["Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,B365CH,B365CD,B365CA,PSCH,PSCD,PSCA"]
    for m in doc["saisons"][s]:
        y, mo, j = m[0].split("-")
        L.append(f"E0,{j}/{mo}/{y},{m[2]},{m[3]},{m[4]},{m[5]},2.3,3.3,3.2,2.35,3.35,3.25")
    return "\n".join(L) + "\n"


# ─────────────────────────────────────────────────────────── règle écrite avant le code
def test_regle_ecrite_avant_le_code():
    d = M.__doc__
    assert "RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)" in d
    for bout in ("INDÉPENDANT DES COTES", "2016-17 → 2021-22 SEULEMENT", "2022-23 → 2025-26", "2 000 tirages",
                 "graine 1104", "ENTIÈREMENT < 0", "au moins 5 des 7", "+0,0002", "P1 nuls", "P7 début de saison",
                 "NON refait", "956 B", "956 A", "956 C", "946", "xG", "absences", "Rien n'est branché en production"):
        assert bout in d, bout
    assert M.APPRENTISSAGE == ["1617", "1718", "1819", "1920", "2021", "2122"]
    assert M.EVALUATION == ["2223", "2324", "2425", "2526"] and M.RECENT == ["2425", "2526"]
    assert (M.N_BOOT, M.GRAINE, M.MIN_CHAMPIONNATS, M.TOL_PLUS25) == (2000, 1104, 5, 0.0002)
    assert set(M.CHAMPIONNATS) == {"E0", "F1", "D1", "I1", "SP1", "F2", "E1"}
    assert not set(M.APPRENTISSAGE) & set(M.EVALUATION)                 # aucune saison commune


def test_sans_scipy_sklearn_et_pistes_sans_cote():
    src = open(os.path.join(R, "foot", "etude_1n2_diagnostic_foot.py"), encoding="utf-8").read()
    assert not re.search(r"^\s*(from|import) (scipy|sklearn|yaml|PIL)", src, re.M)
    # l'algo reste indépendant des cotes : ni le rejeu ni aucune piste ne lit la clôture
    for f in (M.rejouer_detail, M.probas_grille, M.recaler_tableaux, M.piste_P1, M.piste_P2, M.piste_P3, M.piste_P4,
              M.piste_P5, M.piste_P6, M.piste_P7, M.ajuster_softmax, M.ajuster_isotonique, M.choisir_grille):
        code = inspect.getsource(f)
        assert '"clo"' not in code and "B365" not in code and "PSC" not in code, f.__name__


# ─────────────────────────────────────────────────────────── décomposition du Brier par issue
def test_composantes_du_brier_par_issue():
    P = np.array([[0.5, 0.3, 0.2], [0.2, 0.3, 0.5], [0.4, 0.4, 0.2]])
    r = np.array([0, 1, 2])
    C = M.composantes_1n2(P, r)
    assert np.allclose(C[0], [0.25, 0.09, 0.04]) and np.allclose(C[1], [0.04, 0.49, 0.25])
    assert np.allclose(C[2], [0.16, 0.16, 0.64])
    assert np.allclose(C.sum(axis=1), FF.brier_1n2_match(P, r))         # les trois composantes font le Brier


def _lignes_diag(n=600, graine=3):
    """Matchs synthétiques avec toutes les variables du diagnostic."""
    rng = np.random.default_rng(graine)
    Pa = rng.dirichlet([4, 2.5, 3], n)
    clo = 0.6 * Pa + 0.4 * rng.dirichlet([4, 2.5, 3], n)
    r = np.array([rng.choice(3, p=p) for p in clo])
    return {"div": np.array(rng.choice(["E0", "F1"], n)), "s": np.array(["2425"] * n), "r": r, "Pa": Pa, "clo": clo,
            "src": np.array(["B365C"] * n, dtype=object), "lam": rng.uniform(0.6, 2.5, n), "mu": rng.uniform(0.5, 2, n),
            "journee": rng.integers(1, 39, n), "fin": rng.random(n) < 0.15, "court": rng.random(n) < 0.2,
            "semaine": rng.random(n) < 0.1, "mois": rng.choice([8, 9, 10, 11, 12, 1, 2, 3, 4, 5], n),
            "promu": rng.random(n) < 0.25, "descendu": np.zeros(n, bool), "bas": rng.random(n) < 0.3,
            "euro": rng.random(n) < 0.3, "terrain": np.where(rng.random(n) < 0.1, np.nan, rng.normal(0.4, 0.3, n))}


def test_diagnostic_additif_par_issue_et_par_case():
    D = _lignes_diag()
    d = M.diagnostiquer(D)
    tot = d["ecart"]["diff"]
    assert abs(sum(v["ecart"]["diff"] for v in d["par_issue"].values()) - tot) < 5e-5
    assert abs(sum(v["part_ecart_pct"] for v in d["par_issue"].values()) - 100) < 0.2
    attendu = np.mean(FF.brier_1n2_match(D["Pa"], D["r"]) - FF.brier_1n2_match(D["clo"], D["r"]))
    assert abs(tot - attendu) < 1e-5
    for nom, cases in d["segments"].items():                     # chaque match dans une seule case par segment
        assert sum(c["n"] for c in cases.values()) == len(D["r"]), nom
        assert abs(sum(c["part_ecart_pct"] for c in cases.values()) - 100) < 0.5, nom
        for c in cases.values():
            assert c["concentre"] == bool(c["part_ecart_pct"] - c["part_matchs_pct"] >= 10 and c["ic95"][0] > 0)
    for v in d["par_issue"].values():
        assert set(v["murphy_algo"]) == {"rel", "res", "inc"}
    assert set(d["par_championnat"]) == {"E0", "F1"}


def test_murphy_reconstruit_le_brier():
    rng = np.random.default_rng(5)
    p = (np.floor(rng.uniform(0, 1, 5000) * 10) + 0.5) / 10   # un seul % par tranche : la décomposition est exacte
    o = (rng.random(5000) < p).astype(float)
    m = M.murphy(p, o)
    assert abs(m["rel"] - m["res"] + m["inc"] - np.mean((p - o) ** 2)) < 1e-4


# ─────────────────────────────────────────────────────────── bootstrap apparié
def test_bootstrap_apparie():
    rng = np.random.default_rng(1)
    bruit = rng.normal(0, 0.5, 2000)
    a, b = bruit + 0.01, bruit                           # même bruit sur les deux sources (les mêmes matchs)
    r = M.bootstrap(a - b)
    assert r["diff"] == 0.01 and r["ic95"] == [0.01, 0.01] and r["n"] == 2000
    d = rng.normal(0.003, 0.05, 3000)
    r1, r2 = M.bootstrap(d), M.bootstrap(d)
    assert r1 == r2                                      # graine fixe : reproductible
    assert r1["ic95"][0] < r1["diff"] < r1["ic95"][1]
    assert abs(r1["ic95"][1] - r1["ic95"][0] - 2 * 1.96 * 0.05 / np.sqrt(3000)) < 0.001
    assert M.bootstrap([])["n"] == 0


# ─────────────────────────────────────────────────────────── chemin du modèle (identique au bilan public)
def test_grille_vectorisee_et_recalage_identiques():
    rng = np.random.default_rng(2)
    lam, mu, rho = rng.uniform(0.4, 3, 50), rng.uniform(0.3, 2.5, 50), rng.uniform(-0.2, 0.05, 50)
    P, q = M.probas_grille(lam, mu, rho)
    rc = {"alpha": 1.2, "binaires": {"plus2.5": [0.1, 1.1]}}
    lignes = []
    for i in range(50):
        mk = MO.marches(MO.grille(lam[i], mu[i], rho[i]))
        assert np.allclose(P[i], [mk["1"], mk["N"], mk["2"]], atol=1e-12) and abs(q[i] - mk["plus"][2.5]) < 1e-12
        lignes.append({"p": mk})
    Pr, qr = M.recaler_tableaux(P, q, rc, {"1n2", "plus2.5"})
    for i, l in enumerate(lignes):
        x = RC.recaler(l, rc, {"1n2", "plus2.5"})
        assert np.allclose(Pr[i], [x["p"][o] for o in "1N2"], atol=1e-12)
        assert abs(qr[i] - x["p"]["plus"][2.5]) < 1e-12
    P1, _ = M.probas_grille(lam, mu, rho, theta=0.2)     # P1 : plus de nuls, toujours des probabilités
    assert np.all(P1[:, 1] > P[:, 1]) and np.allclose(P1.sum(axis=1), 1)


def test_rejeu_identique_a_etude_modele_et_sans_fuite():
    doc = _doc_synthetique()
    ch = MO.Championnat(doc)
    reg = {"xi": 0.0015, "pen": 4.0, "delta": 0.2, "w": 0.5}
    L = M.rejouer_detail(ch, ["2324"], **reg)
    ref = E5.rejouer(ch, ["2324"], 0.0015, 4.0, 0.2, 0.5)
    assert len(L) == len(ref) == 90
    assert all(abs(a["p"][o] - b["p"][o]) < 1e-12 for a, b in zip(L, ref) for o in "1N2")
    # aucune fuite : changer les résultats des matchs postérieurs ne change aucune prévision antérieure
    dates = sorted({m[0] for m in doc["saisons"]["2324"]})
    coupe = dates[len(dates) // 2]
    doc2 = copy.deepcopy(doc)
    for s, ms in doc2["saisons"].items():
        for m in ms:
            if m[0] > coupe:
                m[4], m[5], m[10], m[11] = 7, 0, 9, 0
    ch2 = MO.Championnat(doc2)
    L2 = M.rejouer_detail(ch2, ["2324"], **reg)
    jour = {l["k"]: dt.date.fromordinal(int(ch.j[l["k"]])).isoformat() for l in L}
    for a, b in zip(L, L2):
        assert a["k"] == b["k"]
        if jour[a["k"]] <= coupe:
            assert a["lam"] == b["lam"] and a["mu"] == b["mu"] and a["p"]["N"] == b["p"]["N"]
    assert any(a["lam"] != b["lam"] for a, b in zip(L, L2) if jour[a["k"]] > coupe)


# ─────────────────────────────────────────────────────────── calibrations et choix sur l'apprentissage seulement
def _faux_ctx(graine=7, n_app=1500, n_ev=800):
    rng = np.random.default_rng(graine)

    def partie(n, decal):
        lam, mu = rng.uniform(0.6, 2.4, n), rng.uniform(0.5, 1.9, n)
        rho = np.full(n, -0.08)
        Pb, p25b = M.probas_grille(lam, mu, rho)
        vrai, _ = M.probas_grille(lam, mu, np.full(n, -0.15), theta=0.1)
        r = np.array([rng.choice(3, p=p) for p in vrai])
        return {"k": np.arange(n) + decal, "s": np.array(["1920" if decal == 0 else "2425"] * n), "r": r,
                "plus": (rng.random(n) < p25b).astype(float), "lam": lam, "mu": mu, "rho": rho, "Pb": Pb,
                "p25b": p25b, "Pa": Pb.copy(), "p25a": p25b.copy(), "journee": rng.integers(1, 39, n),
                "fin": rng.random(n) < 0.15, "clo": vrai, "src": np.array(["B365C"] * n, dtype=object)}

    return {"div": "E0", "rc": {"alpha": 1.0, "binaires": {}}, "retenus": set(), "app": partie(n_app, 0),
            "ev": partie(n_ev, 10_000)}


def test_ajuster_softmax_retrouve_les_parametres():
    rng = np.random.default_rng(11)
    P = rng.dirichlet([3, 2, 2.5], 20000)
    vrai = [1.3, 0.2, -0.1]
    Q = M.appliquer_softmax(P, vrai)
    r = np.array([rng.choice(3, p=q) for q in Q])
    th = M.ajuster_softmax(P, r)
    assert np.allclose(th, vrai, atol=0.06)
    th2 = M.ajuster_softmax(P, r, actifs=(True, False, False))
    assert th2[1] == 0.0 and th2[2] == 0.0             # les paramètres non appris restent fixes


def test_pav_monotone():
    x = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
    y = np.array([0, 1, 0, 0, 1, 1], float)
    bx, by = M.pav(x, y)
    assert np.all(np.diff(by) >= 0) and abs(np.average(by, weights=None) - by.mean()) < 1e-12
    iso = M.ajuster_isotonique(np.column_stack([x, 1 - x, np.full(6, 0.2)]) / 1.2, (1 - y).astype(int))
    Q = M.appliquer_isotonique(np.array([[0.4, 0.3, 0.3]]), iso)
    assert np.allclose(Q.sum(axis=1), 1) and np.all(Q >= M.ISO_BORNES[0] / 1.01)


@pytest.mark.parametrize("piste", ["P1", "P2", "P3", "P4", "P6", "P7"])
def test_reglage_choisi_sur_l_apprentissage_et_sans_fuite(piste):
    """Le réglage et les prévisions de l'évaluation ne dépendent pas des issues de l'évaluation."""
    f = getattr(M, f"piste_{piste}")
    ctx = _faux_ctx()
    a = f(ctx)
    ctx2 = copy.deepcopy(ctx)
    ctx2["ev"]["r"] = (ctx2["ev"]["r"] + 1) % 3             # on change toutes les issues de l'évaluation
    ctx2["ev"]["plus"] = 1 - ctx2["ev"]["plus"]
    b = f(ctx2)
    assert a["reglage"] == b["reglage"]
    assert np.array_equal(a["ev"][0], b["ev"][0]) and np.array_equal(a["ev"][1], b["ev"][1])
    ctx3 = copy.deepcopy(ctx)                            # les issues de l'apprentissage, elles, décident
    ctx3["app"]["r"] = np.where(ctx3["app"]["r"] == 1, 0, ctx3["app"]["r"])
    assert f(ctx3)["reglage"] != a["reglage"] or piste == "P4"


def test_choisir_grille_ne_voit_que_l_apprentissage():
    vus = []

    def critere(v):
        vus.append(v)
        return (v - 0.1) ** 2

    v, grille = M.choisir_grille(M.GRILLE_THETA, critere)
    assert v == 0.1 and vus == list(M.GRILLE_THETA) and len(grille) == len(M.GRILLE_THETA)
    assert list(inspect.signature(M.choisir_grille).parameters) == ["grille", "critere_apprentissage"]
    ctx = _faux_ctx()
    assert M.piste_P1(ctx)["reglage"]["theta"] == 0.1    # retrouve l'inflation des nuls simulée (θ = 0,10)


# ─────────────────────────────────────────────────────────── règle de retenue
def _ev(diff=-0.001, ic=(-0.002, -0.0001), ameliores=6, p25=0.0, ic25=(-0.0001, 0.0001)):
    return {"ecart_brier": {"diff": diff, "ic95": list(ic)}, "championnats_ameliores": ameliores,
            "ecart_plus25": {"diff": p25, "ic95": list(ic25)}}


def test_regle_de_retenue():
    assert M.retenir(_ev())["retenue"]
    assert M.retenir(_ev(ameliores=5))["retenue"]
    r = M.retenir(_ev(ic=(-0.002, 0.0001)))
    assert not r["retenue"] and not r["a_ic95_favorable"] and r["motifs"]
    assert not M.retenir(_ev(ameliores=4))["retenue"]
    assert not M.retenir(_ev(p25=0.0003, ic25=(-0.0001, 0.0007)))["retenue"]
    assert not M.retenir(_ev(p25=0.0001, ic25=(0.00001, 0.0002)))["retenue"]    # plus25 sûrement pire
    assert M.retenir(_ev(p25=0.0002, ic25=(-0.0001, 0.0005)))["retenue"]


def test_evaluer_compte_les_championnats_et_l_ecart_restant():
    ctxs = []
    for d, g in (("E0", 1), ("F1", 2)):
        c = _faux_ctx(g, n_app=50, n_ev=400)
        c["div"] = d
        ctxs.append(c)
    preds = {"E0": (ctxs[0]["ev"]["clo"], ctxs[0]["ev"]["p25a"]), "F1": (ctxs[1]["ev"]["Pa"], ctxs[1]["ev"]["p25a"])}
    ev = M.evaluer(ctxs, preds)
    assert ev["par_championnat"]["F1"]["ecart_brier"]["diff"] == 0.0
    assert ev["par_championnat"]["E0"]["reste_cloture_2024_26"]["piste"]["diff"] == 0.0
    assert ev["championnats_ameliores"] == int(ev["par_championnat"]["E0"]["ecart_brier"]["diff"] < 0)
    assert ev["n"] == 800 and set(ev["decision"]) >= {"retenue", "motifs"}


# ─────────────────────────────────────────────────────────── de bout en bout (synthétique, tmp_path)
def test_etude_de_bout_en_bout(monkeypatch, tmp_path):
    doc = _doc_synthetique()
    monkeypatch.setattr(M.CO, "charger", lambda div: copy.deepcopy(doc))
    csvs = tmp_path / "csv"
    csvs.mkdir()
    for s in M.HISTORIQUE + M.RECENT:
        (csvs / f"E0_{s}.csv").write_text(_csv_clotures(doc, s), encoding="utf-8")
    sortie = tmp_path / "sortie"
    avant = sorted(os.listdir(os.path.join(R, "foot")))
    assert M.main(["--sortie", str(sortie), "--csv", str(csvs), "E0"]) == 0
    assert sorted(os.listdir(os.path.join(R, "foot"))) == avant          # rien d'écrit dans le dépôt
    d = json.load(open(sortie / "etude_1n2_foot.json", encoding="utf-8"))
    assert d["paquet"] == 1104 and d["championnats"] == ["E0"]
    assert d["regle"] == M.__doc__.split("RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)", 1)[1].split("Usage :", 1)[0].strip()
    assert d["diagnostic"]["recent"]["n"] == 180 and d["diagnostic"]["historique"]["n"] == 720
    assert set(d["pistes"]) == {"P1", "P2", "P3", "P4", "P5", "P6", "P7"}
    for v in d["pistes"].values():
        assert v["decision"]["retenue"] == M.retenir(v)["retenue"]
    assert d["retenues"] == [n for n, v in d["pistes"].items() if v["decision"]["retenue"]]
    assert (d["combinaison"] is None) == (not d["retenues"])
    assert d["controles"]["E0"]["ecart_max_grille_vectorisee"] < 1e-12
    t = (sortie / "etude_1n2_foot.txt").read_text(encoding="utf-8")
    assert "DIAGNOSTIC 2024-25 + 2025-26" in t and "DÉJÀ TESTÉ" in t and "NON TESTABLE" in t


def test_sortie_dans_le_depot_refusee():
    with pytest.raises(SystemExit):
        M.main(["--sortie", os.path.join(R, "foot", "rapport_1104")])
    with pytest.raises(SystemExit):
        M.main([])
    assert not os.path.exists(os.path.join(R, "foot", "rapport_1104"))
