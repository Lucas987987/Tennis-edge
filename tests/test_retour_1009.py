"""1009 : le bouton retour revient à l'écran d'avant (basket, tennis de table, badminton) au lieu de quitter la page."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _lire(p):
    with open(os.path.join(R, p), encoding="utf-8") as f:
        return f.read()


def test_basket_historique():
    s = _lire("algo/basket.html")
    assert "histoire();   // 1009" in s and "addEventListener('popstate'" in s
    pop = s[s.index("addEventListener('popstate'"):]
    pop = pop[:pop.index("});") + 3]
    assert "pushState" not in pop and "HIST_RESTAURE = true" in pop        # restaurer ne crée jamais d'étape
    vol = re.search(r"HIST_VOLATILS = new Set\(\[([^\]]*)\]\)", s).group(1)
    for k in ("'q'", "'qj'", "'qd'", "'seuil'"):
        assert k in vol                                                   # les saisies et seuils ne créent pas d'étape


def test_tennis_de_table_et_badminton():
    for p in ("algo/tennis-de-table.html", "algo/badminton.html"):
        s = _lire(p)
        assert "history.pushState" in s and "addEventListener('popstate'" in s, p
        pop = s[s.index("addEventListener('popstate'"):]
        assert "pushState" not in pop[:pop.index("// 1009")], p
