"""1010 : recalage du panier NBA d'après les tirs (le contrôle des tirs à 3 points tombait à 83,6 %)."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "basket"))
import zones_tir as Z  # noqa: E402


def _tirs(hy_vrai, n=3000, graine=5):
    g = random.Random(graine)
    T = []
    for i in range(n):
        if g.random() < 0.4:                                            # 3 points : arc ou corner
            if g.random() < 0.25:
                x, y = (25 + g.choice((-1, 1)) * g.uniform(22.2, 23.5)), hy_vrai + g.uniform(-4, 8)
            else:
                a = g.uniform(0.45, 2.7)
                r = g.uniform(23.9, 27)
                x, y = 25 + r * math.cos(a), hy_vrai + r * math.sin(a)
            v = 3
        else:
            a, r = g.uniform(0.1, 3.0), g.uniform(0, 21)
            x, y, v = 25 + r * math.cos(a), hy_vrai + abs(r * math.sin(a)), 2
        T.append({"equipe": "A", "adv": "B", "joueur": "j", "x": round(x), "y": round(y), "valeur": v, "reussi": i % 2 == 0})
    return T


def test_panier_au_bon_endroit_rien_ne_change():
    b, _ = Z.agreger("N", _tirs(5.25), {"A": 10, "B": 10})
    assert b["ok"] and "calage" not in b["verif"]
    assert Z._CALAGE == {}


def test_panier_decale_est_recale():
    T = _tirs(0.0)
    avant = Z.verifier("N", [(t["x"], t["y"], t["valeur"]) for t in T])
    assert not avant["ok"]                                              # le défaut d'origine : les tirs de l'arc raccourcis
    b, J = Z.agreger("N", T, {"A": 10, "B": 10})
    assert b["ok"] and b["verif"]["calage"]["hy"] < 3.0           # rapproché du vrai panier (0)
    assert b["verif"]["trois_ok_pct"] >= 95 and b["verif"]["distances_trois"]["p50"] > 22
    assert Z._CALAGE == {}                                              # le recalage ne déborde pas sur l'appel suivant
    assert Z.geo("N")["hy"] == 5.25


def test_bruit_pur_pas_de_calage():
    g = random.Random(1)
    T = [{"x": g.uniform(0, 50), "y": g.uniform(0, 40), "valeur": g.choice((2, 3)), "equipe": "A", "adv": "B", "joueur": None,
          "reussi": False} for _ in range(2000)]
    b, _ = Z.agreger("N", T, {})
    assert not b["ok"]
