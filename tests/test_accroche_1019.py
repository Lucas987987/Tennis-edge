"""1019, réécrit au 1119 (maquette validée par Lucas) : l'accueil dit d'abord, en une phrase, ce que fait le site."""
import os
import re

S = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "algo", "index.html"), encoding="utf-8").read()


def test_accroche_fr_en_et_prerendu():
    assert '<h1 class="accroche" data-t="accroche">Pronostics tennis, foot et basket : notre algo joue le match' in S
    assert S.count("accroche:\"") == 2 and '"accroche":"Tennis, football and basketball predictions' in S
    i = S.index('<h1 class="accroche"')
    assert i < S.index('<p class="lede"')                                      # l'accroche avant le texte de méthode
    a = re.search(r'data-t="accroche">([^<]*)<', S).group(1).lower()
    for mot in ("pari", "cote", "bookmaker", "marché"):
        assert mot not in a


def test_bouton():
    assert 'id="pv-cta">Créer mon compte gratuit</button>' in S
    assert "pv_cta_plus:'Tout sur mes favoris avec Plus'" in S and '"pv_cta_ins":"Create my free account"' in S
