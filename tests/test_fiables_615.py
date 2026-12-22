"""615 : « Pourquoi nos % sont fiables » — page méthode : graphique de calibration, score de Brier expliqué avec ses
repères, top 30 % contre le reste, détail par circuit ; tout relu du bilan public, tranches de moins de 30 matchs
cachées ; liens depuis les Bilans et l'encadré Plus. Jamais de cote, de « marché » ni de conseil de pari."""
import re
from pathlib import Path

R = Path(__file__).resolve().parents[1]
M = (R / 'algo/methode.html').read_text(encoding='utf-8')
I = (R / 'algo/index.html').read_text(encoding='utf-8')


def test_section_fiables_fr_en():
    assert '<h3 id="fiables">' in M
    for cle in ('fiab_t:', ' g_t:', ' b_t:', ' t_t:', ' c_t:', 'g_ecart:', ' reg:'):
        assert M.count(cle) == 2, cle                                  # FR + EN
    assert 'Pourquoi nos % sont fiables' in M and 'Why our % can be trusted' in M
    assert "pile ou face" in M and "coin flip" in M


def test_relu_du_bilan_seuil_30():
    seg = M[M.index('function grapheCalib'):M.index('const cle = Math.floor')]
    assert seg.count('c.n >= 30') >= 2 and 'th.n >= 30 && tr.n >= 30' in seg and 'b.par_circuit[c].n >= 30' in seg
    assert 'b.top_confiance' in seg and 'b.calibration' in seg and 'g.brier' in seg
    assert 'stroke-dasharray' in seg                                     # la diagonale « parfait »
    assert "location.hash === '#fiables'" in seg
    assert "lire('site_plus.json').catch(() => lire('donnees.json'))" in M


def test_mots_interdits():
    for mot in ('marché', 'Pinnacle', 'cote', 'market', 'odds', 'value', 'pari conseill'):
        assert mot not in M, mot
    seg = I[I.index("fiab_lien:'Pourquoi"):I.index("fiab_lien:'Pourquoi") + 120]
    assert 'cote' not in seg and 'marché' not in seg


def test_liens_bilans_et_plus():
    assert I.count('<a href="methode.html#fiables" data-t="fiab_lien" class="lien-fiables">') == 2
    i_b, i_p = I.index('id="bilan-facts"'), I.index('id="plus-preuve"')
    assert I.index('class="lien-fiables"', i_b) < I.index('id="bilan-top"')
    assert I.index('class="lien-fiables"', i_p) < I.index('id="plus-comp"')
    assert I.count('fiab_lien:') == 2
    assert "a.href = '/en/methode#fiables'" in I                       # 1112 : COMPORTEMENT VOULU CHANGÉ — l'adresse anglaise propre
    assert I.count('href="methode.html"') == 2                          # les deux liens d'origine ne changent pas
