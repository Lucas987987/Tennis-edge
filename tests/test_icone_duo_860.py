"""860 : l'icône du site et de l'appli, moitié balle de tennis, moitié ballon de basket (comme la photo de profil).

Règle : la tête d'Algo coupée au centre de la balle (x = 200) ; icône, icône Android « maskable » et icône d'iPhone ;
les fichiers servis sont ceux que le générateur produit ; le cache des appareils est renouvelé (v=860, gsa-v5)."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import mascotte as M  # noqa: E402


def test_tete_moitie_moitie():
    t = M.tete_duo_brute()
    assert '<rect x="200" y="-400" width="600" height="1200"/>' in t and M.BALLON_BASKET in t and M.BALLE_TENNIS[0] in t
    for nom in ('icone', 'masquable', 'carre'):
        s = M.svg(nom)
        assert 'clip-path="url(#moitie-d)"' in s, nom
        assert open(os.path.join(R, 'algo', 'mascotte', nom + '.svg'), encoding='utf-8').read() == s, nom


def test_cache_renouvele():
    lire = lambda *c: open(os.path.join(R, *c), encoding='utf-8').read()  # noqa: E731
    assert 'apple-touch-icon.png?v=860' in lire('algo', 'index.html') and 'icone-192.png?v=860' in lire('algo', 'index.html')
    assert "const CACHE = 'gsa-v5';" in lire('algo', 'sw.js')
