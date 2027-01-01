# 1255 (01/01/2027, Lucas) : les paliers de l'algo au tennis et le post X des matchs du jour (administrateur)
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
S = (RACINE / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_paliers():
    assert 'function rendPaliersTennis(m){' in S and '${rendPaliersTennis(m)}' in S
    a = S.index('function rendPaliersTennis(m){'); b = S.index('function rendMarches(k,m){')
    f = S[a:b]
    assert 'm.stats_plus' in f and 'm.feuille_fourchette' in f and 'm.lignes_algo' in f
    assert "t('cote_juste')" in f and 'odds(1 / x[1])' in f
    assert not re.search(r'onclick=', f)


def test_post_x_tennis_admin():
    assert '<div id="px-tennis"></div>' in S and 'rendPxTennis();' in S
    a = S.index('function pxtMatchs(){'); b = S.index('/* 1255-fin */')
    f = S[a:b]
    assert "['ATP', 'WTA', 'CH'].includes(m.circuit)" in f                     # jamais d'ITF
    assert "if (!ADMIN) { z.innerHTML = ''; return; }" in f and "if (!b || !ADMIN) return;" in f
    assert 'onclick=' not in f
    # les mots interdits sont coupés en deux dans la page : aucun n'apparaît en clair dans le texte du post
    assert not re.search(r'\b(cotes?|pari|marchés?|pinnacle|bookmakers?)\b', f.replace("'co' + 'tes?'", '').replace("'pa' + 'ri'", ''), re.I)
