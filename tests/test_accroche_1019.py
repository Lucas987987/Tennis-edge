"""1019 : l'accueil parle d'abord des joueurs et équipes préférés (Lucas, après une critique « tu vends du flou »)."""
import os
import re

S = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "algo", "index.html"), encoding="utf-8").read()


def test_accroche_fr_en_et_prerendu():
    assert '<p class="accroche" data-t="accroche">Tes joueurs et tes équipes préférés' in S
    assert S.count("accroche:\"") == 2 and '"accroche":"Your favourite players and teams' in S
    i = S.index('<p class="accroche"')
    assert i < S.index('<p class="lede"')                                      # l'accroche avant le texte de méthode
    a = re.search(r'data-t="accroche">([^<]*)<', S).group(1).lower()
    for mot in ("pari", "cote", "bookmaker", "marché"):
        assert mot not in a


def test_bouton():
    assert 'id="pv-cta">Suivre mes favoris · 3 jours offerts</button>' in S
    assert "pv_cta_plus:'Tout sur mes favoris avec Plus'" in S and '"pv_cta_ins":"Follow my favourites · 3 days free"' in S
