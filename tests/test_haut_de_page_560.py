"""560 : le haut de page sur toute la largeur (texte + cartes Arena et Open d'Australie) et le bouton Open d'Australie."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I = open(os.path.join(R, 'algo/index.html'), encoding='utf-8').read()


def test_haut_de_page():
    assert '<div class="hero">' in I and '<div class="hero-cartes">' in I
    assert '@media (min-width:760px){.hero{grid-template-columns:minmax(0,1.5fr) minmax(260px,1fr)}.hero .titre-seo{max-width:none}}' in I
    assert 'class="hero-carte hc-arena" href="/arena"' in I and 'class="hero-carte hc-gc" href="/grand-chelem/open-australie-2027"' in I
    assert 'id="b-gc" href="/grand-chelem/open-australie-2027" data-t="gc_btn" hidden' in I
    assert I.count('gc_btn:') == 2 and I.count('hc_arena_t:') == 2 and I.count('hc_gc_s:') == 2
