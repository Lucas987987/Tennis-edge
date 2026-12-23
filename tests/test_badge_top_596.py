"""596 : badge « TOP 30 % » sur les matchs du top 30 % de confiance (seuil du bilan public), seulement là où le % est
déjà affiché ; le chiffre du top 30 % dans le bandeau ; la liste se redessine quand le bilan arrive."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_badge_et_seuil_du_bilan():
    assert 'function badgeTop(p)' in H and 'function topConf()' in H
    assert 'D.bilan.top_confiance' in H and 'T.seuil_pct' in H
    assert "${p == null ? '' : badgeTop(p)}" in H                     # liste : seulement si le % est affiché
    assert '${badgeTop(r.p_home)}' in H                                # résultats du bilan
    assert H.count("tc_badge:p=>") == 2 and H.count('tc_badge_note:') == 2 and H.count('at_top:') == 2


def test_liste_redessinee_apres_le_bilan_et_bandeau():
    i = H.index('function chargerPlus(){')
    assert 'rendListe();' in H[i:i + 900]
    j = H.index('function rendAtouts(){')
    assert "t('at_top'" not in H[j:j + 2500]                         # 1119 (Lucas) : plus de % de réussite dans le bandeau d'accueil, il est dans le bilan


def test_jamais_de_cote_dans_les_textes_du_badge():
    for k in ('tc_badge_titre', 'tc_badge_note', 'at_top'):
        for seg in H.split(k + ':')[1:]:
            bout = seg[:200].lower()
            assert 'cote' not in bout and 'marché' not in bout and 'odds' not in bout
