"""651 : post X du résultat en images — texte court et 2 images (le résultat, prévu contre réel), administrateur seulement,
réussite ou erreur dite franchement ; aucune cote."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def _bloc():
    i = S.index('// 03/12/2026 (paquet 651')
    return S[i:S.index('function i18nNom(n){', i)]


def test_fonctions_et_bouton():
    b = _bloc()
    for f in ('function pxResultatDonnees(', 'function postResultatImagesTexte(', 'function pxResultat1(', 'function pxResultat2(',
              'async function imagesResultatX('):
        assert f in b, f
    assert """<button type="button" class="btn" id="b-images-res">📲 Résultat X · en images</button>""" in S
    assert "${ADMIN && utc(m.debut).getTime() <= Date.now() ? '<button type=\"button\" class=\"btn\" id=\"b-post-res\">" in S
    assert "ouvrirPostImages(m, true)" in S and "function pxCadre(T, X, m, k, titre, tot = 4){" in S


def test_erreur_dite_et_regles():
    b = _bloc()
    assert "L'algo s'est trompé" in b and "❌ L'algo donnait" in b
    code = re.sub(r'^\s*//.*$', '', b, flags=re.M).lower()
    for mot in ('value', 'pinnacle', 'marché', 'parier', 'mise'):
        assert not re.search(r'\b' + mot + r'\b', code), mot
