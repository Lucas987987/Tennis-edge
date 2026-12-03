"""655 : post X live — bouton administrateur pendant le match, texte court (≤ 280) ou complet, 1 ou 2 images ;
jamais pour l'ITF, aucune cote."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def _bloc():
    i = S.index('// 03/12/2026 (paquet 655')
    return S[i:S.index('function i18nNom(n){', i)]


def test_bouton_et_branchement():
    assert "<button type=\"button\" class=\"btn\" id=\"b-post-live\">🔴 Post X · live</button>" in S
    assert "m.p_home != null && !/ITF/i.test(m.circuit || '') ? '<button type=\"button\" class=\"btn\" id=\"b-post-live\">" in S
    assert "ouvrirPostImages(m, 'live')" in S and "const live = res === 'live';" in S
    assert "montre(live ? 'court' : 'long')" in S and "bascule.parentElement.hidden = img && !live" in S


def test_fonctions_et_regles():
    b = _bloc()
    for f in ('function pxLiveDonnees(', 'function postLive(', 'function pxLive1(', 'function pxLive2(', 'async function imagesLiveX('):
        assert f in b, f
    assert 'pctLive(m, r)' in b and 'pxPoidsX(T.join' in b and '> 280' in b
    code = re.sub(r'^\s*//.*$', '', b, flags=re.M).lower()
    for mot in ('value', 'pinnacle', 'marché', 'parier', 'mise', 'cote', 'cotes'):
        assert not re.search(r'\b' + mot + r'\b', code), mot
