"""736 : les liens X, YouTube et Instagram en haut de l'accueil, à gauche du bouton Arena."""
import os
R = os.path.join(os.path.dirname(__file__), '..')


def test_reseaux_en_haut():
    s = open(os.path.join(R, 'algo/index.html'), encoding='utf-8').read()
    i = s.index('<span class="arena-w"><span class="rs-haut">')
    bloc = s[i:s.index('id="b-arena"', i)]
    for u in ('https://x.com/GameSetAlgo', 'https://www.youtube.com/@GameSetAlgo', 'https://www.instagram.com/gamesetalgo/'):
        assert u in bloc
    assert bloc.count('class="rs-h"') == 3 and bloc.count('rel="noopener me"') == 3
    assert '.rs-h{' in s and '<p class="reseaux">' in s          # le pied de page garde aussi ses liens
