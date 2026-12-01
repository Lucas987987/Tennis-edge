"""605 : bouton « Top 30 % » sur le tableau des scores — mêmes chiffres calculés sur le top 30 % de la période et du
circuit choisis (top_confiance.haut), derniers résultats filtrés au même seuil, courbe masquée, textes sans cote."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_bouton_et_chiffres():
    assert 'id="bilan-top-filtre" aria-pressed="false" hidden' in H
    i = H.index('function rendBilan(){')
    corps = H[i:i + 6000]
    assert "const g = topBilan ? (TB && TB.haut) : (circBilan==='TOUS' ? B.global : C);" in corps
    assert 'Math.max(r.p_home, 1 - r.p_home) * 100 >= TB.seuil_pct' in corps
    assert "const cv = topBilan ? '' :" in corps
    assert "getElementById('bilan-top-filtre').addEventListener('click'" in H


def test_textes():
    assert H.count('tb_note:(p,s)=>') == 2 and H.count('tb_vide:') == 2
    for k in ('tb_note:', 'tb_vide:'):
        for seg in H.split(k)[1:]:
            b = seg[:200].lower()
            assert 'cote' not in b and 'marché' not in b and 'odds' not in b
