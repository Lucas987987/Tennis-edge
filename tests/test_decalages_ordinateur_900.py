"""900 (12/12/2026, Lucas : « en mode ordinateur, ce n'est pas facile de trouver les décalages du jour ») — la barre du
bas n'existe que sur téléphone : sur grand écran, un lien « Décalages » dans l'en-tête ; partout, une entrée du menu et
un bouton en haut de page (le nombre de décalages du jour), caché quand il n'y a rien."""
import pathlib

R = pathlib.Path(__file__).resolve().parent.parent
I = (R / 'algo/index.html').read_text(encoding='utf-8')
V = (R / 'workers/algo/ventes.js').read_text(encoding='utf-8')


def test_acces_grand_ecran():
    assert 'class="arena-nav tt-nav dc-haut" href="#decalages" data-dc-aller="haut" data-t="nb_dc"' in I
    assert '@media (max-width:760px){.dc-haut{display:none!important}}' in I
    assert '<a href="#decalages" data-dc-aller="menu" data-t="mn_dc">' in I and '"mn_dc":"🎯 Today’s gaps"' in I
    assert 'id="dc-cta" data-dc-aller="hero" hidden' in I and 'el.innerHTML = h; sec.hidden = false; majDcCta();' in I
    assert "const a_ = ev.target.closest('[data-dc-aller]');" in I
    for k in ('dc_haut', 'dc_menu', 'dc_hero'):
        assert f"'{k}'" in V


def test_bouton_cache_sans_decalage_906():
    """906 (Lucas : « pas de titre à côté de la cible ») : sans décalage, le bouton du haut est vraiment caché."""
    assert '#dc-cta[hidden]{display:none}' in I
