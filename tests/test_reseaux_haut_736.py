"""736 : les liens X, YouTube et Instagram sur l'accueil (968 : dans le menu, plus en haut de la page)."""
import os
R = os.path.join(os.path.dirname(__file__), '..')


def test_reseaux_en_haut():
    s = open(os.path.join(R, 'algo/index.html'), encoding='utf-8').read()
    # 968 (Lucas : « déplacer les icônes des réseaux ») : les réseaux passent du haut de la page au menu
    i = s.index('<div class="mn-rs"><span class="rs-haut rs-menu">')
    bloc = s[i:s.index('</div>', i)]
    assert '<span class="arena-w"><span class="rs-haut">' not in s
    for u in ('https://x.com/GameSetAlgo', 'https://www.youtube.com/@GameSetAlgo', 'https://www.instagram.com/gamesetalgo/', 'https://t.me/VestiaireAlgo'):
        assert u in bloc
    assert bloc.count('class="rs-h"') == 4 and bloc.count('rel="noopener me"') == 4      # 1136 : + Telegram
    assert '.rs-h{' in s and '<p class="reseaux">' in s          # le pied de page garde aussi ses liens
