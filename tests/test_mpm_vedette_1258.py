# 1258 (01/01/2027, Lucas : « il faut que ça soit mieux mis en avant ») — carte tennis 📈 Match par match : le résultat
# « plus de X : n fois sur 10 » passe en vedette juste sous la ligne (gros n/10, une pastille par match), avec le % de
# l'algo juste dessous, puis le graphique ; les filtres de niveau et de style viennent après.
from pathlib import Path

I = (Path(__file__).resolve().parent.parent / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_vedette_avant_graphique_et_filtres():
    i = I.index('function mpmCarte(m, doc) {'); bloc = I[i:I.index('function rendMpm(m) {', i)]
    assert 'class="mpm-v ' in bloc and 'class="mpm-vn"' in bloc and 'class="mpm-pip"' in bloc
    r = bloc[bloc.index('  return chJ + chS'):]
    assert r.index('vedette + algo') < r.index('<svg class="mpm-g"') < r.index('chN + styBox + resume')
    assert r.count('algo') >= 1 and '+ algo + `<div class="mpm-t">' not in r


def test_style_et_regles_du_site():
    assert '<style id="mpm-1258">' in I and '.mpm-pip i.ok' in I
    assert 'capture' not in I and I.count('href="methode.html"') == 2 and 'onclick="' not in I


def test_en_haut_de_la_fiche_et_ouverte_pour_plus():
    i = I.index('<div class="panel duelx">'); j = I.index('${rendMpm(m)}')
    assert i < j < I.index('<div class="panel cles-app"') < I.index('${rendPourquoi(m)}')
    k = I.index('function rendMpm(m) {'); bloc = I[k:I.index('function majMpm(uid) {', k)]
    assert bloc.index('if (!mpmPlus() && !off) return') < bloc.index('if (MPM.o[uid] == null) MPM.o[uid] = true;')   # 1259 : + la vitrine des matchs offerts
