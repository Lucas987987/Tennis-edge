"""754 : le lien « Basket » du menu ; 761 : basket lancé, lien visible par tous."""
import pathlib

P = (pathlib.Path(__file__).resolve().parents[1] / 'algo/index.html').read_text(encoding='utf-8')


def test_lien_basket_pour_tous_761():
    assert '<a href="/basket" id="mn-basket">🏀 Basket · EuroLeague</a>' in P
    assert 'id="mn-basket" hidden' not in P and "bk.hidden = false" not in P
    assert "if (o.admin) { chargerInterne(); lienAdmin(); }" in P
    assert P.count('le tennis, le tennis de table, le badminton et le basket') == 2
