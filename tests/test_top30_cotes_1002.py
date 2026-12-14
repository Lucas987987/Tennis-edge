"""1002 : détail privé des cotes du Top 30 % et comparaison algo / simulation / clôture (données fabriquées)."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "simulateur"))
import top30_cotes as T  # noqa: E402
import elo as E  # noqa: E402


NOMS = ["Alonso", "Bianchi", "Costa", "Dubois", "Evans", "Fischer", "Garcia", "Horvat", "Ivanov", "Jansen"]


def _doc():
    M = []
    for i in range(10):
        p = 0.55 + 0.04 * i
        M.append({"uid": f"u{i}", "debut": f"2026-12-1{i % 3}T10:00", "home": f"Paul {NOMS[i]}", "away": f"Marc {NOMS[i]}son",
                  "circuit": "ATP", "tournoi": "T", "p_affiche": p if i % 2 else 1 - p, "p_simulation": 0.6 if i % 2 else 0.4,
                  "reel": {"gagnant": "home" if i % 3 else "away"}})
    M.append({"uid": "itf", "debut": "2026-12-10T10:00", "home": "A", "away": "B", "circuit": "ITF", "p_affiche": 0.99,
              "reel": {"gagnant": "home"}})
    return {"matchs": M}


def test_top_relier_resume():
    L = T.matchs_juges(_doc(), "2026-12-01")
    assert len(L) == 10                                          # ITF jamais
    top = T.top(L)
    assert len(top) == 3 and min(max(p, 1 - p) for _, p, _ in top) >= 0.83 - 1e-9
    m = top[0][0]
    closing = {"x": {"date": m["debut"][:10], "home": m["away"], "away": m["home"],      # ordre inversé chez Pinnacle
                     "history": [{"home": 3.0, "away": 1.40, "mins_before": 600}, {"home": 3.5, "away": 1.30, "mins_before": 5},
                                 {"home": 9.0, "away": 1.01, "mins_before": -30}]}}
    lignes = T.relier(top, closing, E.cle)
    x = [l for l in lignes if l.get("cote_clo")]
    assert len(x) == 1
    fav_home = top[0][1] >= 0.5
    assert abs(x[0]["cote_clo"] - (1.30 if fav_home else 3.5)) < 1e-9          # dernier relevé AVANT le début
    assert abs(x[0]["cote_ouv"] - (1.40 if fav_home else 3.0)) < 1e-9
    Rs = T.resume(lignes)
    assert Rs["tous"]["n"] == 3 and Rs["tous"]["avec_cote"] == 1 and sum(1 for b in Rs["ecarts"].values() if b) == 1
    txt = "\n".join(T.texte(lignes, Rs, 30))
    assert "PRIVÉ" in txt and "Algo contre clôture" in txt and "pas de ligne Pinnacle" in txt


def test_workflow_prive():
    w = open(os.path.join(R, ".github", "workflows", "top30_cotes.yml"), encoding="utf-8").read()
    assert "--telegram" in w and "--afficher" not in w and "contents: read" in w


def test_1003_grille_deux_moities():
    L = []
    for i in range(80):
        j = f"2026-11-{1 + i % 28:02d}"
        L.append({"jour": j, "cote_clo": 1.40, "p_clo": 0.70, "p_algo": 0.78, "gagne": i % 4 != 0})
    G = T.grille(L)
    c = G[("1.30-1.50", "algo +5 pts ou +")]
    assert c["n"] == 80 and abs(c["reel"] - 0.75) < 1e-9 and abs(c["rend"] - (0.75 * 0.4 - 0.25)) < 1e-9
    assert c["n_1"] + c["n_2"] == 80
    assert G[("1.00-1.15", "toutes")] == {"n": 0}
    txt = "\\n".join(T.texte_grille(G, 180, 80))
    assert "Cote 1.30-1.50" in txt and "deux moitiés".upper() not in txt
