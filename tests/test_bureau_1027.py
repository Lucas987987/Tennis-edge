"""1027 (refonte validée par Lucas, maquette du 15/12/2026, écran ordinateur) — un menu en haut sur ordinateur (la barre
du bas reste au téléphone), les matchs offerts sur 4 colonnes, les tuiles en ligne."""
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]
H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_menu_du_haut():
    i = H.index('<nav class="nav-haut" id="nav-haut"')
    nav = H[i:H.index('</nav>', i)]
    for k in ('accueil', 'tennis', 'foot', 'basket', 'arena', 'bilan', 'plus'):
        assert f'data-nh="{k}"' in nav and f"'nh_{k}'" in V
    assert '.nav-haut{display:none}' in H and '@media (min-width:761px){\n  .nav-haut{display:flex' in H


def test_quatre_colonnes_et_tuiles():
    assert '#oj-g{grid-template-columns:repeat(4,minmax(0,1fr))' in H
    assert '#tuiles-acc{grid-template-columns:repeat(3,minmax(0,1fr))}' in H   # 1119 : Arena, Les plus sûrs, Comment ça marche
    assert 'nh_bilan:"Bilan"' in H and 'nh_bilan:"Record"' in H and '"nh_bilan":"Record"' in H
