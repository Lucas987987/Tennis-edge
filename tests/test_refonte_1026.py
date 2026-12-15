"""1026 (refonte validée par Lucas, maquette du 15/12/2026, 2/2) — fiche « En bref », la barre du bas commune sur le foot et
le basket (leurs rubriques passent en haut), Plus en un tableau à trois colonnes, le bilan en un chiffre avec la dernière
erreur."""
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]
H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
F = (R / 'algo' / 'foot.html').read_text(encoding='utf-8')
B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_en_bref():
    assert 'function enBref(m)' in H and 'zone.innerHTML = enBref(m) + `<div class="mdj">' in H
    seg = H[H.index('function enBref(m)'):H.index('function porteeTxt(r)')]
    assert "reussiteA('vainqueur', m.circuit, p)" in seg and 'm.verrou' in seg
    for mot in ('cote', 'marché', 'pinnacle', 'parier'):
        assert mot not in seg.lower()


def test_barre_commune_foot_basket():
    for page, actif in ((F, 'foot'), (B, 'basket')):
        nav = page[page.index('<nav class="nav-bas"'):page.index('</nav>', page.index('<nav class="nav-bas"'))]
        for k in ('accueil', 'tennis', 'plus', 'foot', 'basket'):
            assert f'data-nb="{k}"' in nav
        assert f'data-nb="{actif}" aria-current="page"' in nav and 'data-v=' not in nav
        assert '<nav class="vues-haut"' in page and ".vues-haut [data-v]" in page
        assert "'.nav-bas [data-v]'" not in page
    assert 'data-v="comp"' in F and 'data-v="demande"' in B


def test_plus_en_un_tableau():
    assert 'id="plus-3"' in H and 'function rendPlus3()' in H and 'try { rendPlus3(); }' in H
    assert 'id="plus-av-det"' in H and 'id="plus-av"' in H                    # les 18 avantages restent, repliés
    seg = H[H.index('function rendPlus3()'):H.index('function rendPlus()')]
    assert "'Sans compte', 'Compte gratuit', 'Plus'" in seg and "'Foot, basket'" in seg


def test_bilan_en_un_chiffre():
    assert 'id="bilan-un"' in H and 'function rendBilanUn()' in H and 'function derniereErreur()' in H
    seg = H[H.index('function derniereErreur()'):H.index('function rendBilan()')]
    assert 'favori_ok' in seg and 'n1n2' in seg and 'bilan_direct' in seg
    assert "'LA DERNIÈRE ERREUR'" in seg
