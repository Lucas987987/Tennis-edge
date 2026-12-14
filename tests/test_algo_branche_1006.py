"""1006 : algo branché sur la cote (privé) — apprentissage hors échantillon, sélection, verdict, alertes en direct ;
et les corrections du Top 30 % (doublons, lettres sans accent décomposable, matchs interrompus). Données fabriquées."""
import datetime as dt
import math
import os
import random
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "simulateur"))
import algo_branche as B  # noqa: E402
import top30_cotes as T  # noqa: E402
import elo as E  # noqa: E402


def _lignes(n=600, a=0.3, b=1.0, graine=7, jours=60):
    g = random.Random(graine)
    L = []
    for i in range(n):
        p_ouv = g.uniform(0.52, 0.9)
        p_algo = min(0.97, max(0.5, p_ouv + g.uniform(-0.1, 0.1)))
        p = B.sig(a * B.logit(p_algo) + b * B.logit(p_ouv))
        jour = (dt.date(2026, 6, 1) + dt.timedelta(days=i * jours // n)).isoformat()
        L.append({"jour": jour, "heure": "10:00", "p_algo": p_algo, "p_ouv": p_ouv, "p_clo": p_ouv,
                  "cote_ouv": 1 / p_ouv * 0.97, "cote_clo": 1 / p_ouv * 0.97, "cote_ouv_adv": 1 / (1 - p_ouv) * 0.97,
                  "cote_clo_adv": 1 / (1 - p_ouv) * 0.97, "gagne": g.random() < p})
    return L


def test_apprendre_retrouve_les_poids():
    L = _lignes(n=4000)
    a, b = B.apprendre([(B.logit(x["p_algo"]), B.logit(x["p_ouv"]), 1 if x["gagne"] else 0) for x in L])
    assert abs(b - 1.0) < 0.35 and abs(a - 0.3) < 0.45


def test_hors_echantillon_ne_regarde_jamais_le_futur():
    L = _lignes()
    H = B.hors_echantillon(B.utilisables(L))
    assert H and all("p_br" in x for x in H)
    premier = min(x["jour"] for x in H)
    assert sum(1 for x in L if x["jour"] < premier) >= B.N_APPRENTISSAGE
    dernier = max(x["jour"] for x in L)
    L2 = [dict(x, gagne=not x["gagne"]) if x["jour"] == dernier else x for x in L]   # changer le dernier jour…
    H2 = B.hors_echantillon(B.utilisables(L2))
    avant = {(x["jour"], x["p_algo"]): x["p_br"] for x in H if x["jour"] < dernier}
    avant2 = {(x["jour"], x["p_algo"]): x["p_br"] for x in H2 if x["jour"] < dernier}
    assert all(abs(avant[k] - avant2[k]) < 1e-12 for k in avant)                      # …ne change rien avant


def test_selection_des_deux_cotes():
    x = {"p_br": 0.80, "p_ouv": 0.75, "p_clo": 0.77, "cote_ouv": 1.30, "cote_ouv_adv": 3.6, "gagne": True}
    s = B.selection(x)
    assert s[0] == "fav" and abs(s[4] - 1.30) < 1e-9
    y = dict(x, p_br=0.70)
    s = B.selection(y)
    assert s is None                                               # l'adversaire à 3.60 dépasse la cote max
    z = dict(x, p_br=0.62, p_ouv=0.66, p_clo=0.64, cote_ouv_adv=2.8, gagne=False)
    s = B.selection(z)
    assert s[0] == "adv" and s[5] is True and abs(s[3] - 0.36) < 1e-9
    assert B.selection({"p_ouv": 0.6}) is None


def test_etude_et_verdict():
    R_ = B.etude(_lignes())
    assert R_["matchs_relies"] == 600 and R_["hors_echantillon"] > 0 and "coefs" in R_
    assert set(R_["logloss"]) == {"algo", "ouverture", "branche", "cloture"}
    assert R_["verdict"].startswith(("rien", "pas de gain", "gain"))
    txt = "\n".join(B.texte(R_, 180))
    assert "PRIVÉ" in txt and "Verdict" in txt and "conseil" in txt
    petit = B.etude(_lignes(n=50))
    assert petit["verdict"].startswith("rien n'est conclu")


def test_verdict_gain_exige_les_deux_moities():
    R_ = {"logloss": {"branche": 0.5, "ouverture": 0.6},
          "selection": {"n": 40, "clv": 0.02, "clv_1": 0.03, "clv_2": -0.001}}
    assert B.verdict(R_).startswith("pas de gain")
    R_["selection"]["clv_2"] = 0.01
    assert B.verdict(R_).startswith("gain réel")
    R_["logloss"]["branche"] = 0.7
    assert B.verdict(R_).startswith("pas de gain")


def test_alertes_en_direct():
    now = dt.datetime(2026, 12, 15, 8, 0)
    debut = now + dt.timedelta(hours=5)
    doc = {"matchs": [
        {"uid": "u1", "home": "Paul Martin", "away": "Luc Bernard", "p_home": 0.85, "circuit": "CH", "tournoi": "T",
         "debut_utc": debut.isoformat() + "+00:00"},
        {"uid": "u2", "home": "Ana Itf", "away": "Bea Itf", "p_home": 0.9, "circuit": "ITF",
         "debut_utc": debut.isoformat() + "+00:00"},
        {"uid": "u3", "home": "Jean Passe", "away": "Marc Passe", "p_home": 0.9, "circuit": "CH",
         "debut_utc": (now - dt.timedelta(hours=1)).isoformat() + "+00:00"}]}
    M = {"m1": {"sport": "tennis", "debut": debut, "noms": {"home": "Luc Bernard", "away": "Paul Martin"}, "cotes": {}},
         "m2": {"sport": "tennis", "debut": debut, "noms": {"home": "Ana Itf", "away": "Bea Itf"}, "cotes": {}}}
    pin = lambda m, t: {"home": (t, 2.6, 0.37), "away": (t, 1.55, 0.63)}  # noqa: E731  (Martin est « away » chez Pinnacle)
    A = B.alertes(doc, M, now, None, pin)
    assert [(x["uid"], x["type"]) for x in A] == [("u1", "desaccord")]
    assert abs(A[0]["p_pin"] - 0.63) < 1e-9 and abs(A[0]["cote_fav"] - 1.55) < 1e-9
    assert B.alertes(doc, M, now, None, pin, deja={("u1", "desaccord")}) == []
    A = B.alertes(doc, M, now, (1.0, 0.0), pin)                    # branché = l'algo seul : 85 % contre 63 %
    br = [x for x in A if x["type"] == "branche"]
    assert br and br[0]["joueur"] == "Paul Martin" and abs(br[0]["cote"] - 1.55) < 1e-9
    assert "EN TEST" in "\n".join(B.texte_alertes(A))


def test_top30_doublons_accents_interrompus():
    doc = {"matchs": [
        {"uid": "a", "debut": "2026-11-29T10:00", "home": "Joshua Charlton", "away": "Adnrei Gorban", "circuit": "CH",
         "p_affiche": 0.79, "pronostique_le": "2026-11-28T10:00", "reel": {"gagnant": "home"}},
        {"uid": "b", "debut": "2026-11-29T10:00", "home": "Joshua Charlton", "away": "GORBAN A.", "circuit": "CH",
         "p_affiche": 0.79, "pronostique_le": "2026-11-28T12:00", "reel": {"gagnant": "home"}},
        {"uid": "c", "debut": "2026-11-29T10:00", "home": "Joshua Smith", "away": "Marc Gorbanov", "circuit": "CH",
         "p_affiche": 0.7, "reel": {"gagnant": "home"}},
        {"uid": "d", "debut": "2026-11-29T10:00", "home": "X Y", "away": "Z W", "circuit": "CH", "p_affiche": 0.7,
         "reel": {"gagnant": "home", "interrompu": "abandon"}}]}
    J = T.matchs_juges(doc, "2026-11-01")
    assert sorted(m["uid"] for m, _, _ in J) == ["b", "c"]
    assert E.cle(T.translit("Branko Đurić")) == E.cle("Branko Djuric")
    m = {"debut": "2026-11-25T10:00", "home": "Kimmer Coppejans", "away": "Branko Đurić", "circuit": "CH", "tournoi": "T"}
    closing = {"x": {"date": "2026-11-25", "home": "Kimmer Coppejans", "away": "Branko Djuric",
                     "history": [{"home": 1.20, "away": 4.5, "mins_before": 300}, {"home": 1.15, "away": 5.5, "mins_before": 3}]}}
    L = T.relier([(m, 0.87, "home")], closing, E.cle)
    assert abs(L[0]["cote_clo"] - 1.15) < 1e-9 and abs(L[0]["cote_ouv_adv"] - 4.5) < 1e-9


def test_workflows_prives():
    w = open(os.path.join(R, ".github", "workflows", "algo_branche.yml"), encoding="utf-8").read()
    assert "--telegram" in w and "--afficher" not in w and "contents: read" in w and "--coffre" in w
    assert ": " not in w.splitlines()[0][len("name: "):]
    c = open(os.path.join(R, ".github", "workflows", "courbes_alertes.yml"), encoding="utf-8").read()
    assert "algo_branche.py --direct tennis --telegram || true" in c
    src = open(os.path.join(R, "simulateur", "algo_branche.py"), encoding="utf-8").read()
    assert "math" in src and not math.isnan(B.logit(0.5))


def test_marches_derives_branche(monkeypatch):
    import etude_marches_derives as EM
    g = random.Random(3)
    D, R_, ev = {}, {}, []
    for i in range(320):
        uid = f"m{i}"
        jour = (dt.date(2026, 10, 22) + dt.timedelta(days=i // 6)).isoformat()
        D[uid] = {"commence_time": jour + "T12:00:00Z", "marches": {}}
        R_[uid] = [(6, 4), (6, 3)] if g.random() < 0.5 else [(6, 4), (3, 6), (6, 2)]
        po = g.uniform(0.3, 0.7)
        mk = {"Over": {"ouverture": round(1 / po * 0.97, 3), "cloture": round(1 / po * 0.97, 3)},
              "Under": {"ouverture": round(1 / (1 - po) * 0.97, 3), "cloture": round(1 / (1 - po) * 0.97, 3)}}
        ev.append((uid, "nombre de sets : 3 sets", g.uniform(0.3, 0.7), mk, "Over", "Under", lambda S: int(len(S) >= 3), None))
    monkeypatch.setattr(EM, "evenements", lambda D_, J, L: ev)
    out = EM.etudier(D, {}, {}, R_)
    b = out["nombre de sets : 3 sets"]["branche"]
    assert b["matchs"] == 320 and b["hors_echantillon"] > 0 and set(b["logloss"]) == {"algo", "ouverture", "branche", "cloture"}
    txt = EM.message({"sources": {"resultats": 320}, "marches": out})
    assert "Algo branché sur l'ouverture" in txt and "poids algo" in txt
