"""603 : bouton « Top 30 % » dans la liste — même seuil que le badge et le tableau (bilan public), seulement les matchs
dont le % est affiché, message pour les visiteurs sans Plus ; le bouton « Afficher 0 matchs de plus » reste caché."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_bouton_et_filtre():
    assert 'id="top-filtre" aria-pressed="false" hidden' in H
    assert 'function estTop(p)' in H and 'function majBoutonTop()' in H
    assert "(!filtreTop || estTop(m.p_home))" in H
    i = H.index('function rendListe(){')
    assert 'majBoutonTop();' in H[i:i + 200]
    assert H.count('top_filtre:p=>') == 2 and H.count('top_plus:') == 2 and H.count('top_vide:') == 2


def test_textes_sans_vocabulaire_des_paris():
    for k in ('top_filtre_titre:', 'top_plus:', 'top_vide:'):
        for seg in H.split(k)[1:]:
            bout = seg[:220].lower()
            assert 'cote' not in bout and 'marché' not in bout and 'pari' not in bout and 'odds' not in bout


def test_plus_de_bouton_vide():
    assert '.more[hidden]{display:none}' in H
