"""754 : le lien « Basket (privé) » du menu, visible pour l'administrateur seul."""
import pathlib

P = (pathlib.Path(__file__).resolve().parents[1] / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_lien_admin_seul():
    assert '<a href="/basket" id="mn-basket" hidden>🏀 Basket (privé)</a>' in P
    assert "if (o.admin) { const bk = document.getElementById('mn-basket'); if (bk) bk.hidden = false; }" in P
    assert 'if (o.admin) { chargerInterne(); lienAdmin(); }' in P            # le test de surveillance du site y tient
