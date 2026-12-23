"""617 (maquette validée) : en haut, la preuve du bilan public (vainqueurs trouvés, top 30 %) et « Créer un compte · 3 jours
offerts » ; les autres sports dans un menu ; Arena / Open d'Australie / jeux sous le match du jour ; explications repliées."""
from pathlib import Path

I = (Path(__file__).resolve().parents[1] / 'algo/index.html').read_text(encoding='utf-8')


def test_preuve_en_haut():
    i_p, i_m = I.index('id="pv-cta"'), I.index('<section id="mdj"')
    assert i_p < i_m and I.index('<div class="preuve" id="preuve">') > I.index('id="bilan-h"')   # 1119 : les % de réussite dans le bilan
    seg = I[I.index('function rendPreuve()'):I.index('function rendTout()')]
    assert 'B.global' in seg and 'B.top_confiance' in seg and 'g.n < 30 || h.n < 30' in seg
    assert "cta.hidden = !!(COMPTE && COMPTE.abonne)" in seg and "t(COMPTE ? 'pv_cta_plus' : 'pv_cta_ins')" in seg
    assert 'rendAtouts(); rendPreuve(); rendMdj();' in I and 'rendAtouts(); rendPreuve();\n' in I
    for cle in ('pv_pct_l:', 'pv_top_l:', 'pv_note:', 'pv_lien:', 'pv_cta_ins:', 'pv_cta_plus:', 'mn_btn:', 'hcb_gc:', 'fiab_plus:', 'jouer_plus:'):
        assert I.count(cle) == 2, cle
    assert 'pv_cta_ins:"Créer mon compte gratuit"' in I   # 1119 : l'entrée simple
    assert "'cta_preuve'" in (Path(__file__).resolve().parents[1] / 'workers/algo/ventes.js').read_text(encoding='utf-8')
    seg = I[I.index("pv_pct_l:(n,d)=>`vainqueurs"):I.index("pv_cta_plus:")]
    assert 'cote' not in seg and 'marché' not in seg


def test_menu_et_cartes_bas():
    m = I[I.index('<div class="menu-sp" id="menu-sp" hidden>'):I.index('</div></span>', I.index('id="menu-sp"'))]
    for lien in ('href="/tennis-de-table"', 'href="/badminton"', 'id="b-gc"'):
        assert lien in m, lien
    assert 'href="/jeux"' not in m                                          # 789 : jeux retirés
    assert "ev.key === 'Escape'" in I and "b.setAttribute('aria-expanded'" in I
    c = I.index('<div class="cartes-bas">')
    assert I.index('<section id="mdj"') < c < I.index('class="hero-carte hc-arena"')
    assert '<details class="plus-info"><summary>${esc(t(\'fiab_plus\'))}' in I
    assert '<details class="plus-info"><summary>${esc(t(\'jouer_plus\'))}' in I
