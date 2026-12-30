# -*- coding: utf-8 -*-
"""Paquet 1102 (21/12/2026, Lucas : « Créer un radar foot sur les meilleurs choix à faire, sur les vainqueurs des
matchs mais aussi sur les différents critères où l'on est efficace. Il faut que l'on mette en avant notre algo. ») —
la règle d'efficacité (foot/radar_foot_efficacite.py), le radar (foot/radar_foot.py : seuils, cartes figées, ✅ / ❌,
compteurs, n < 30, gratuit / Plus, CLV privée), la page publique (foot/pages_foot.py, /foot/radar), l'encart de
algo/foot.html et le workflow. Données synthétiques (sauf la vérification de la table figée) ; tmp_path ; aucun réseau ;
rien n'est écrit dans le dépôt."""
import datetime as dt
import json
import os
import re
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "foot"))
import radar_foot as RF  # noqa: E402
import radar_foot_efficacite as EF  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 21, 7, 41, tzinfo=UTC)
LIVRES = ("pinnacle", "bet365", "unibet", "winamax", "betclic", "oddspapi", "bookmaker", "football-data")


def _l(b, bn, pc, ok, base=0.45):
    return {"b": b, "bn": bn, "pc": pc, "ok": ok, "base": base}


def _bonnes(n=400, pc=0.75, taux=0.75):
    """Des prévisions meilleures que le naïf et fidèles : pc annoncé, réalisé au même taux."""
    k = round(n * taux)
    return [_l(0.15, 0.25, pc, i < k) for i in range(n)]


# ------------------------------------------------------------------------------------------------ la règle
def test_constantes_de_la_regle():
    assert (EF.N_MIN, EF.TRANCHE_MIN, EF.CAL_MAX, EF.B_TIRAGES, EF.GRAINE) == (30, 30, 5.0, 2000, 1102)
    assert (EF.P_MIN, EF.AVANCE_MIN) == (0.65, 0.10) and (RF.P_MIN, RF.AVANCE_MIN) == (0.65, 0.10)
    assert RF.PAR_CRITERE == 3 and RF.GRATUIT == {"libre": 1, "compte": 2} and RF.CONCLUSION_MIN == 30
    assert EF.CRITERES == ("1n2", "1N", "N2", "12", "plus1.5", "plus2.5", "plus3.5", "btts")
    src = open(os.path.join(R, "foot", "radar_foot_efficacite.py"), encoding="utf-8").read()
    assert "ÉCRITE LE 21/12/2026 AVANT LE CODE" in src
    assert "ÉCRITE LE 21/12/2026 AVANT LE CODE" in open(os.path.join(R, "foot", "radar_foot.py"), encoding="utf-8").read()


def test_un_couple_qui_passe():
    x = EF.juger_couple("F1", "1N", _bonnes(), [], True, tirages=300)
    assert x["passe"] and not x["raisons"] and x["n"] == 400 and x["ic"][0] > 0 and x["cal_max"] <= 5


def test_brier_egal_au_naif_ne_passe_pas():
    L = [_l(0.20 + (0.01 if i % 2 else -0.01), 0.20, 0.75, i % 4 != 0) for i in range(400)]
    x = EF.juger_couple("F1", "1N", L, [], True, tirages=300)
    assert not x["passe"] and any("Brier" in r for r in x["raisons"])


def test_calibration_hors_5_points_ne_passe_pas():
    x = EF.juger_couple("F1", "1N", _bonnes(taux=0.68), [], True, tirages=300)      # 75 % annoncé, 68 % réalisé
    assert not x["passe"] and x["cal_max"] == pytest.approx(7.0) and any("calibration" in r for r in x["raisons"])
    # une tranche de moins de 30 matchs ne juge pas la calibration
    L = _bonnes(400) + [_l(0.15, 0.25, 0.95, False) for _ in range(20)]
    assert EF.juger_couple("F1", "1N", L, [], True, tirages=300)["cal_max"] <= 5


def test_moins_de_30_et_non_publie():
    x = EF.juger_couple("F1", "1N", _bonnes(29), [], True, tirages=100)
    assert not x["passe"] and x["brier"] is None and "moins de 30 matchs jugés" in x["raisons"]
    y = EF.juger_couple("F1", "1N", _bonnes(), [], False, tirages=100)
    assert not y["passe"] and "non publié dans ce championnat" in y["raisons"]


def test_direct_mis_en_commun_seulement_a_30_et_garde_fou():
    mauvais = [_l(0.30, 0.20, 0.75, True) for _ in range(29)]
    x = EF.juger_couple("F1", "1N", _bonnes(), mauvais, True, tirages=200)
    assert x["passe"] and x["n"] == 400 and not x["direct_compte"]                  # 29 matchs : pas encore compté
    y = EF.juger_couple("F1", "1N", _bonnes(), mauvais + mauvais[:1], True, tirages=200)
    assert y["direct_compte"] and y["n"] == 430 and not y["passe"]
    assert any(r.startswith("direct") for r in y["raisons"])


def test_lignes_direct_depuis_le_suivi():
    suivi = {"_offerts": {}, "F1:2026-12-01:A:B": {"div": "F1", "p": {"1n2": {"1": 0.6, "N": 0.25, "2": 0.15}, "plus2.5": 0.4,
                                                                      "1N": 0.85},
                                                  "nv": {"1": 0.45, "N": 0.27, "2": 0.28, "plus2.5": 0.5}, "score": [2, 0]},
             "F1:2026-12-02:C:D": {"div": "F1", "p": {"1n2": {"1": 0.5, "N": 0.3, "2": 0.2}}, "nv": {}}}   # pas de score
    D = EF.lignes_direct(suivi)
    assert set(D["F1"]) == {"1n2", "plus2.5", "1N"}
    l = D["F1"]["1n2"][0]
    assert l["ok"] and l["pc"] == 0.6 and l["base"] == 0.45
    assert l["b"] == pytest.approx(0.4 ** 2 + 0.25 ** 2 + 0.15 ** 2)
    assert D["F1"]["plus2.5"][0]["ok"] and D["F1"]["1N"][0]["base"] == pytest.approx(0.72)   # moins de 2,5 : arrivé


def test_table_figee_du_depot_respecte_la_regle():
    T = json.load(open(os.path.join(R, "foot", "radar_foot_efficacite.json"), encoding="utf-8"))
    assert T["paquet"] == 1102 and len(T["couples"]) == 56
    for x in T["couples"]:
        if x["passe"]:
            # la règle juge la borne basse avant l'arrondi à 4 décimales (une borne de 0,00004 s'écrit 0,0)
            assert x["publie"] and x["n"] >= 30 and x["gain"] > 0 and x["ic"][0] >= 0 and x["cal_max"] <= 5
            assert any(t["n"] >= 30 for t in x["tranches"])
        else:
            assert x["raisons"]
    assert set(T["passent"]) == {f"{x['div']}:{x['critere']}" for x in T["couples"] if x["passe"]}
    assert "F1:1n2" in T["passent"] and "I1:1n2" in T["passent"] and "E0:1n2" not in T["passent"]
    assert not re.search(r"\b(cotes?|pinnacle|odds)\b", json.dumps(T, ensure_ascii=False), re.I)


def test_table_figee_reproductible_ligue_1():
    """Le rejeu de la Ligue 1 redonne exactement la ligne de la table figée (rien n'est écrit)."""
    pytest.importorskip("numpy")
    T = {(x["div"], x["critere"]): x for x in json.load(open(os.path.join(R, "foot", "radar_foot_efficacite.json"), encoding="utf-8"))["couples"]}
    L = EF.lignes_rejeu_div("F1")
    for c in ("1n2", "plus2.5"):
        x = EF.juger_couple("F1", c, L[c], [], True)
        assert (x["n"], x["brier"], x["brier_naif"], x["ic"], x["cal_max"], x["passe"]) == \
               (T[("F1", c)]["n"], T[("F1", c)]["brier"], T[("F1", c)]["brier_naif"], T[("F1", c)]["ic"], T[("F1", c)]["cal_max"], T[("F1", c)]["passe"])


# ------------------------------------------------------------------------------------------------ le radar
def _table(*couples):
    """Une table où les couples donnés passent, avec une tranche de preuve de 60 à 100 %."""
    tr = [{"tranche": f"{k}-{k + 10}", "n": 200, "annonce": k + 5.0, "realise": k + 4.0, "ecart": -1.0} for k in (60, 70, 80, 90)]
    return {"couples": [{"div": d, "critere": c, "passe": True, "tranches": tr, "au_seuil": {"n": 146, "ok": 104}, "n": 1300,
                         "raisons": [], "brier": 0.2, "brier_naif": 0.22, "gain": 0.02, "ic": [0.01, 0.03], "cal_max": 1.0}
                        for d, c in couples], "passent": [f"{d}:{c}" for d, c in couples], "source": "essai"}


NV = {"1": 0.45, "N": 0.27, "2": 0.28, "plus1.5": 0.75, "plus2.5": 0.52, "plus3.5": 0.27, "btts": 0.5}


def _match(i, debut, p, div="F1", dom=None, ext=None):
    return {"id": f"{div}:{debut[:10]}:Dom{i}:Ext{i}", "div": div, "date": debut[:10], "debut": debut,
            "dom": dom or f"Dom{i}", "ext": ext or f"Ext{i}", "p": p}


def test_seuils_preuve_et_famille():
    T = _table(("F1", "1n2"), ("F1", "1N"), ("F1", "plus2.5"))
    ms = [_match(1, "2026-12-21T19:00Z", {"1n2": {"1": 0.70, "N": 0.18, "2": 0.12}, "1N": 0.88, "plus2.5": 0.66}),
          _match(2, "2026-12-21T19:00Z", {"1n2": {"1": 0.64, "N": 0.2, "2": 0.16}, "1N": 0.84}),          # 64 % : non ; 1N oui
          _match(3, "2026-12-21T19:00Z", {"plus2.5": 0.60}),                                              # sous 65 %
          _match(4, "2026-12-21T19:00Z", {"1N": 0.79}),                                                    # 79 − 72 = 7 pts : non
          _match(5, "2026-12-21T05:00Z", {"1n2": {"1": 0.9, "N": 0.05, "2": 0.05}}),                     # commencé
          _match(6, "2026-12-24T19:00Z", {"1n2": {"1": 0.9, "N": 0.05, "2": 0.05}})]                     # après-demain
    suivi = {m["id"]: {"nv": NV} for m in ms}
    C = RF.candidates({"matchs": ms}, suivi, T, T0)
    vus = {(c["m"].split(":")[2], c["critere"], c["sens"]) for c in C}
    assert vus == {("Dom1", "1n2", "1"), ("Dom1", "plus2.5", "oui"), ("Dom2", "1N", "oui")}   # vainqueur d'abord (règle 4)
    c = next(c for c in C if c["critere"] == "1n2")
    assert c["preuve"]["tranche"] == "70-80" and c["avance"] == pytest.approx(0.25)
    # sans tranche de 30 matchs : pas de preuve, pas de carte
    T2 = _table(("F1", "1n2"))
    T2["couples"][0]["tranches"] = [{"tranche": "70-80", "n": 29, "annonce": 75, "realise": 74, "ecart": -1}]
    assert RF.candidates({"matchs": ms[:1]}, suivi, T2, T0) == []
    # un couple qui ne passe pas ne sort jamais
    assert RF.candidates({"matchs": ms}, suivi, _table(("E0", "1n2")), T0) == []


def test_trois_par_jour_et_par_critere_et_cartes_figees():
    T = _table(("F1", "1n2"))
    ms = [_match(i, "2026-12-21T19:00Z", {"1n2": {"1": 0.70 + i / 100, "N": 0.15, "2": 0.15 - i / 100}}) for i in range(5)]
    suivi = {m["id"]: {"nv": NV} for m in ms}
    C = RF.candidates({"matchs": ms}, suivi, T, T0)
    assert [c["m"].split(":")[2] for c in C] == ["Dom4", "Dom3", "Dom2"]
    J = {"cartes": {}}
    N = RF.figer(J, C, T0)
    assert len(N) == 3 and all(x["fige"] == "2026-12-21T07:41:00Z" for x in N)
    # au passage suivant les % ont changé : rien n'est modifié, rien n'est ajouté (3 déjà figées ce jour-là)
    ms2 = [dict(m, p={"1n2": {"1": 0.9, "N": 0.05, "2": 0.05}}) for m in ms]
    avant = json.dumps(J, sort_keys=True)
    assert RF.figer(J, RF.candidates({"matchs": ms2}, suivi, T, T0 + dt.timedelta(hours=6)), T0 + dt.timedelta(hours=6)) == []
    assert json.dumps(J, sort_keys=True) == avant
    # jamais après le coup d'envoi
    J2 = {"cartes": {}}
    assert RF.figer(J2, C, dt.datetime(2026, 12, 21, 19, 0, tzinfo=UTC)) == []


def test_jugement_ok_ko_non_joue_et_coupe_a_90_minutes():
    J = {"cartes": {}}
    base = {"div": "F1", "date": "2026-12-20", "debut": "2026-12-20T19:00Z", "jour": "2026-12-20", "famille": "resultat",
            "p": 0.7, "base": 0.45, "avance": 0.25, "fige": "2026-12-20T07:41:00Z"}
    J["cartes"]["a|1n2"] = dict(base, id="a|1n2", m="a", critere="1n2", sens="1")
    J["cartes"]["b|plus2.5"] = dict(base, id="b|plus2.5", m="b", critere="plus2.5", sens="non", famille="buts")
    J["cartes"]["c|1n2"] = dict(base, id="c|1n2", m="c", critere="1n2", sens="1", debut="2026-12-05T19:00Z")
    J["cartes"]["d|1n2"] = dict(base, id="d|1n2", m="d", critere="1n2", sens="1", div="CL")
    suivi = {"a": {"div": "F1", "score": [2, 1]}, "b": {"div": "F1", "score": [2, 1]},
             "d": {"div": "CL", "score": [2, 1], "details": {"fin": "ap", "s90": [1, 1]}}}
    assert RF.juger(J, suivi, T0) == 3
    C = J["cartes"]
    assert (C["a|1n2"]["resultat"], C["b|plus2.5"]["resultat"], C["c|1n2"]["resultat"], C["d|1n2"]["resultat"]) == ("ok", "ko", "non_joue", "ko")
    K = RF.compteurs(list(C.values()))
    assert (K["n"], K["ok"], K["pct"], K["non_joues"]) == (3, 1, None, 1)


def test_compteurs_pas_de_pourcentage_avant_30():
    C = [{"critere": "1n2", "resultat": "ok" if i < 20 else "ko"} for i in range(29)]
    K = RF.compteurs(C)
    assert K["pct"] is None and K["ic"] is None and (K["n"], K["ok"]) == (29, 20)
    K = RF.compteurs(C + [{"critere": "1n2", "resultat": "ok"}])
    assert K["pct"] == 70.0 and K["ic"][0] < 70 < K["ic"][1] and K["criteres"]["1n2"]["pct"] == 70.0
    assert "pas de %" in RF.phrase_taux({"taux": {"n": 12, "ok": 9}}) and "(75 %)" in RF.phrase_taux({"taux": {"n": 40, "ok": 30}})


# ------------------------------------------------------------------------------------------------ CLV privée
def test_sans_marge_et_clv():
    assert RF.sans_marge([2.0, 4.0, 4.0], "1n2", "1") == pytest.approx(0.5)
    assert RF.sans_marge([2.0, 4.0, 4.0], "1N", "oui") == pytest.approx(0.75)
    assert RF.sans_marge([2.0, 4.0, 4.0], "plus2.5", "oui") is None
    J = {"cartes": {}}
    c = {"div": "F1", "debut": "2026-12-21T19:00Z", "fige": "2026-12-21T07:41:00Z", "p": 0.7}
    for k, s in (("x", "1"), ("y", "2"), ("z", "1")):
        J["cartes"][k] = dict(c, id=k, m=k, critere="1n2", sens=s, prix_carte=[2.0, 3.5, 4.0])
    J["cartes"]["g"] = dict(c, id="g", m="g", critere="plus2.5", sens="oui")
    prix = {"matchs": {
        "x": {"h": [["2026-12-21T05:00:00Z", 2.0, 3.5, 4.0], ["2026-12-21T12:00:00Z", 1.8, 3.6, 4.6]], "vu": "2026-12-21T18:00:00Z"},
        "y": {"h": [["2026-12-21T05:00:00Z", 2.0, 3.5, 4.0], ["2026-12-21T12:00:00Z", 1.8, 3.6, 4.6]], "vu": "2026-12-21T18:00:00Z"},
        "z": {"h": [["2026-12-21T05:00:00Z", 2.0, 3.5, 4.0]], "vu": "2026-12-21T06:00:00Z"}}}
    assert RF.mesurer_clv(J, prix, dt.datetime(2026, 12, 21, 18, tzinfo=UTC)) == 0          # pas commencé
    assert RF.mesurer_clv(J, prix, dt.datetime(2026, 12, 21, 21, tzinfo=UTC)) == 2
    C = J["cartes"]
    assert C["x"]["clv"]["issue"] == "favorable" and C["y"]["clv"]["issue"] == "defavorable"
    assert C["z"]["clv"]["etat"] == "pas_de_lecture_apres" and C["g"]["clv"]["etat"] == "sans_prix_critere"
    B = RF.bilan_clv(list(C.values()))
    assert B["mesurees"] == 2 and B["cases"][0]["verdict"].startswith("rien n'est conclu")
    assert RF.verdict_clv(25, 5, 30) == "favorable" and RF.verdict_clv(15, 15, 30) == "pas d'écart net"


# ------------------------------------------------------------------------------------------------ bout en bout
def _monde(tmp_path):
    cf = RF.Dossier(str(tmp_path / "coffre"))
    docs = tmp_path / "docs"
    docs.mkdir()
    ms = [_match(i, f"2026-12-21T{15 + i}:00Z", {"1n2": {"1": 0.70 + i / 100, "N": 0.18, "2": 0.12 - i / 100}, "plus2.5": 0.4},
                 dom=f"Club{i}", ext=f"Rival{i}") for i in range(4)]
    champs = {"F1": {"nom": "Ligue 1", "publiables": ["1n2", "plus2.5"], "nouveaux": [], "retires": []}}
    plus = {"maj": "x", "acces": "plus", "championnats": champs, "matchs": ms}
    for k, d in (("plus", plus), ("compte", dict(plus, acces="compte", matchs=[])), ("libre", dict(plus, acces="libre", matchs=[]))):
        (docs / RF.FICHIERS[k]).write_text(json.dumps(d), encoding="utf-8")
    suivi = {m["id"]: {"div": "F1", "nv": NV, "p": m["p"], "debut": m["debut"]} for m in ms}
    cf.put(RF.CLE_SUIVI, json.dumps(suivi).encode())
    prix = {"matchs": {m["id"]: {"h": [["2026-12-21T05:00:00Z", 1.5, 4.0, 6.5]], "vu": "2026-12-21T06:00:00Z"} for m in ms}}
    cf.put(RF.CLE_PRIX, json.dumps(prix).encode())
    return cf, docs, ms


def test_construire_bout_en_bout(tmp_path):
    cf, docs, ms = _monde(tmp_path)
    rej = {"F1": {"1n2": _bonnes(), "plus2.5": _bonnes(pc=0.7, taux=0.7)}}
    msgs, lignes = [], []
    R1 = RF.construire(cf, str(docs), T0, rejeu=rej, envoyer=msgs.append, journal=lignes.append, tirages=200)
    assert R1["fait"] and len(R1["nouvelles"]) == 3 and len(msgs) == 1                # 3 par jour et par critère
    assert "sans marge" in msgs[0]
    for l in lignes:                                                                     # journal public : des nombres
        assert not re.search(r"Club|Rival|sans marge|prix", l), l
    D = {k: json.loads((docs / f).read_text(encoding="utf-8")) for k, f in RF.FICHIERS.items()}
    assert [bool(c.get("verrou")) for c in D["libre"]["radar"]["cartes"]] == [False, True, True]
    assert [bool(c.get("verrou")) for c in D["compte"]["radar"]["cartes"]] == [False, False, True]
    assert not any(c.get("verrou") for c in D["plus"]["radar"]["cartes"])
    for c in D["libre"]["radar"]["cartes"][1:]:
        assert not {"p", "critere", "lib", "issue", "preuve"} & set(c)                    # verrouillée : ni critère ni %
    # le coffre a reçu les mêmes versions, la page et le bilan privés
    assert json.loads(cf.get(RF.CLES_DOCS["libre"]))["radar"]["n_cartes"] == 3
    page = cf.get(RF.CLE_PAGE).decode("utf-8")
    assert "🎯 Radar foot" in page and "Sans marge à la carte" in page and "noindex" in page
    for k in ("plus", "compte", "libre"):                                                # aucun prix ni book dans le public
        txt = json.dumps(D[k]["radar"], ensure_ascii=False)
        assert not re.search(r"prix|clv|sans marge|\bcotes?\b|value", txt, re.I), k
        assert not any(b in txt.lower() for b in LIVRES), k
        assert not RF.controler_public(D[k]["radar"])
    # après le match : ✅ / ❌ et compteurs, à partir des cartes figées
    suivi = json.loads(cf.get(RF.CLE_SUIVI))
    for i, m in enumerate(ms):
        suivi[m["id"]]["score"] = [2, 0] if i % 2 else [0, 1]
    cf.put(RF.CLE_SUIVI, json.dumps(suivi).encode())
    R2 = RF.construire(cf, str(docs), dt.datetime(2026, 12, 22, 7, 41, tzinfo=UTC), rejeu=rej, envoyer=msgs.append,
                       journal=lignes.append, tirages=200)
    H = json.loads((docs / "foot_libre.json").read_text(encoding="utf-8"))["radar"]["historique"]
    assert sorted(h["resultat"] for h in H) == ["ko", "ok", "ok"]
    assert R2["compteurs"]["n"] == 3 and R2["compteurs"]["pct"] is None
    assert len(msgs) == 1                                                                # rien de nouveau : pas de message


def test_journal_illisible_rien_n_est_ecrit(tmp_path):
    cf, docs, _ = _monde(tmp_path)
    cf.put(RF.CLE_JOURNAL, b"{abime")
    out = []
    assert RF.construire(cf, str(docs), T0, rejeu={}, journal=out.append, tirages=50) == {"fait": False}
    assert cf.get(RF.CLE_JOURNAL) == b"{abime" and cf.get(RF.CLE_PAGE) is None


def test_mot_interdit_rien_de_public(tmp_path):
    cf, docs, ms = _monde(tmp_path)
    p = docs / "foot.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["matchs"][3]["dom"] = "Value FC"                  # la plus haute probabilité : carte retenue
    p.write_text(json.dumps(d), encoding="utf-8")
    out = []
    R = RF.construire(cf, str(docs), T0, rejeu={"F1": {"1n2": _bonnes()}}, journal=out.append, tirages=50)
    assert not R["fait"] and "radar" not in json.loads(p.read_text(encoding="utf-8"))
    assert any("mot(s) interdit(s)" in l for l in out)


# ------------------------------------------------------------------------------------------------ page publique
def _bloc_libre(tmp_path):
    cf, docs, ms = _monde(tmp_path)
    RF.construire(cf, str(docs), T0, rejeu={"F1": {"1n2": _bonnes(), "plus2.5": _bonnes()}}, journal=lambda *_: None, tirages=50)
    return json.loads((docs / "foot_libre.json").read_text(encoding="utf-8"))


def test_page_publique_du_radar(tmp_path):
    import pages_foot as PF
    doc = _bloc_libre(tmp_path)
    doc["radar"]["historique"] = [dict(doc["radar"]["cartes"][0], resultat="ok", score=[2, 0], date="2026-12-20"),
                                  dict(doc["radar"]["cartes"][0], resultat="ko", score=[0, 1], date="2026-12-19")]
    doc["radar"]["compteurs"] = {"n": 2, "ok": 1, "pct": None, "ic": None, "criteres": {"1n2": {"n": 2, "ok": 1, "pct": None}}}
    try:
        pages = PF.construire(doc, dt.date(2026, 12, 21))
        fr, en = pages["foot/radar.html"], pages["en/foot/radar.html"]
        assert "Le radar de l&#x27;algo foot" in fr or "Le radar de l'algo foot" in fr
        assert "radar" in en.lower() and "/foot/radar" in pages["sitemap-foot.xml"]
        assert "✅" in fr and "❌" in fr and "pas de % avant 30" in fr
        assert '/foot/radar">' in pages["foot/bilan.html"]                                # lien du pied
        p0 = doc["radar"]["cartes"][0]["p"]
        corps = fr.split("<div class=\"panel radar-f\"")[1].split("</div></div>")[0]
        assert f"{round(100 * p0)} %" not in corps                                       # aucun % d'un match à venir
        sans_pied = re.sub(r"<footer>.*?</footer>", "", fr, flags=re.S)
        for page in (sans_pied, re.sub(r"<footer>.*?</footer>", "", en, flags=re.S), PF.RADAR_JS):
            texte = re.sub(r"<[^>]+>", " ", page)
            assert not RF.interdit(texte), RF.interdit(texte)
            assert not re.search(r"\b(parier|miser|cotes?|value|bookmakers?)\b", texte, re.I)
            assert not any(b in texte.lower() for b in LIVRES if b != "football-data")
    finally:
        PF.RADAR_PAGE[:] = []
        PF.COMPETITIONS.clear()


def test_encart_de_la_page_foot():
    h = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert "function radarEncart()" in h and "${radarEncart()}" in h and 'href="/foot/radar"' in h
    assert '<a href="/foot/radar">Le radar de l\'algo</a>' in h and "'/en/foot/radar'" in h
    f = h[h.index("function radarEncart()"):h.index("/* 954 : les nouveaux pronostics")]
    assert not re.search(r"\b(parier|miser|cotes?|value|pinnacle)\b", f, re.I)


# ------------------------------------------------------------------------------------------------ branchements
def test_workflow_et_lanceur_discret():
    w = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    for l in w.splitlines():
        m = re.match(r"\s*(?:- )?name: (.*)$", l)
        if m:
            assert ":" not in m.group(1), l
    a = w.index("- name: Radar foot (1102)")
    etape = w[a:w.index("- name:", a + 5)]
    assert w.index("- name: Prévisions (coffre R2)") < w.index("- name: Prix en direct du foot (1064)") < a < w.index("- name: Pages Google du foot")
    assert "run: python scripts/discret.py -- python foot/radar_foot.py --docs /tmp/foot" in etape
    assert "continue-on-error: true" in etape and "timeout-minutes:" in etape and "git " not in etape
    for f in ("/basket/post_offerts.py", "/simulateur/telegram_envoi.py", "/foot/", "/scripts/discret.py", "/scripts/r2_io.py"):
        assert f"            {f}\n" in w, f
    assert "foot/radar_foot.py" in open(os.path.join(R, "scripts", "discret_scripts.txt"), encoding="utf-8").read().split()
    d = open(os.path.join(R, ".github", "workflows", "deploy_algo.yml"), encoding="utf-8").read()
    assert "workers/algo/test_radar_foot_1102.mjs" in d


def test_contraintes_des_fichiers():
    for f in ("foot/radar_foot.py", "foot/radar_foot_efficacite.py", "tests/test_radar_foot_1102.py"):
        src = open(os.path.join(R, f), encoding="utf-8").read()
        for lib in ("yaml", "PIL", "sklearn", "scipy"):
            assert not re.search(rf"^\s*(?:import|from)\s+{lib}\b", src, flags=re.M), (f, lib)
        assert "1102" in src
