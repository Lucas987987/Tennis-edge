"""645 : post X en images — un texte court (moins de 280 signes comptés comme X) et 4 images 1080×1350 dessinées dans
la page, réservées à l'administrateur ; aucune cote, jamais « value »."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def _bloc():
    i = S.index('// 03/12/2026 (paquet 645')
    return S[i:S.index('function i18nNom(n){', i)]


def test_quatre_images_et_texte_court():
    b = _bloc()
    for f in ('function pxImage1(', 'function pxImage2(', 'function pxImage3(', 'function pxImage4(', 'async function imagesPostX(',
              'function postImagesTexte(', 'function pxPoidsX(', 'async function ouvrirPostImages('):
        assert f in b, f
    assert 'const PX_W = 1080, PX_H = 1350;' in b
    assert 'while (pxPoidsX(T.join' in b and '> 280' in b
    assert "navigator.share({ files: F" in b


def test_admin_seulement_et_regles():
    assert """<button type="button" class="btn" id="b-images-x">📲 Post X · en images</button>' : ''}""" in S
    assert "${ADMIN ? '<button type=\"button\" class=\"btn\" id=\"b-post\">" in S
    b = re.sub(r'^\s*//.*$', '', _bloc(), flags=re.M).lower()        # sans les commentaires
    for mot in ('value', 'pinnacle', 'marché', 'parier', 'mise'):
        assert not re.search(r'\b' + mot + r'\b', b), mot
    assert 'indépendant des cotes' in b and 'gamesetalgo.com' in b


def test_case_nombre_modifiable():
    """645 (Lucas : « ça reste bloqué avec le nombre 21 ») : pas de remise à la valeur par défaut pendant la saisie."""
    assert "if (!(v >= x.n[0] && v <= x.n[1]) || n.dataset.q !== x.id) n.value = x.n[2];" not in S
    assert "if (n.dataset.q !== x.id) { n.value = x.n[2]; n.dataset.q = x.id; }" in S
    assert "n.addEventListener('change', () => { const x = par[q.value]; if (!x || !x.n) return;" in S
    assert 'id="qa-n" type="number" inputmode="numeric"' in S
