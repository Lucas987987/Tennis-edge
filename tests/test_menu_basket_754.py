"""754 : le lien « Basket » du menu ; 761 : basket lancé, lien visible par tous."""
import pathlib

P = (pathlib.Path(__file__).resolve().parents[1] / 'algo/index.html').read_text(encoding='utf-8')


def test_lien_basket_pour_tous_761():
    assert '<a href="/basket" id="mn-basket" data-t="mn_basket">🏀 Basket · EuroLeague, EuroCup, NBA</a>' in P
    assert 'id="mn-basket" hidden' not in P and "bk.hidden = false" not in P
    assert "if (o.admin) { chargerInterne(); lienAdmin(); }" in P
    assert 'basket (EuroLeague, EuroCup, NBA' in P and 'basketball (EuroLeague, EuroCup, NBA' in P   # 905 : « Quatre sports » de Plus


def test_carte_basket_accueil_768():
    assert '<a class="hero-carte hc-basket" href="/basket">' in P and 'data-t="hcb_basket"' in P
    assert P.count("hcb_basket:'Basket'") == 1 and P.count("hcb_basket:'Basketball'") == 1
    assert '<a href="/basket" data-t="lg_basket">Basket</a>' in P
