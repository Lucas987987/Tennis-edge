"""1020 (Lucas, 15/12/2026) — accueil simplifié : sur téléphone une rubrique à la fois (Accueil, Matchs, Plus, Bilan),
et en haut les deux matchs offerts du jour de chaque sport (tennis, foot, basket), puis les rubriques en tuiles."""
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
H = (RACINE / 'algo' / 'index.html').read_text(encoding='utf-8')
B = (RACINE / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_bloc_offerts_et_tuiles_dans_main_avant_les_matchs():
    i_oj, i_tu, i_band = H.index('id="offerts-jour"'), H.index('id="tuiles-acc"'), H.index('id="atouts-band"')
    assert i_oj < i_tu < i_band
    for k in ('matchs', 'surs', 'arena', 'bilan'):   # 1025 : Arena à la place de Plus (Plus est au centre de la barre)
        assert f'data-tuile="{k}"' in H


def test_trois_sports_et_deux_matchs_par_sport():
    assert "ojTennis()" in H and "ojFoot()" in H and "ojBasket(OJ_BASKET)" in H and "ojBasket(OJ_NBA)" in H
    assert H.count('.slice(0, 2)') >= 2                      # foot et basket : deux au plus
    assert "match_offert" in H and "match_du_jour" in H     # tennis : match du jour + second offert
    assert "'/foot.json'" in H and "'/basket.json'" in H and "'/nba.json'" in H


def test_seuls_les_matchs_deja_offerts():
    assert re.search(r"m\.offert \|\| ids\.has\(m\.id\)", H)
    assert "m.offert && typeof m.p_dom" in H
    assert "!x.verrou" in H


def test_rubriques_telephone():
    assert "matchMedia('(max-width:760px)')" in H and "jamais bloquant" in H
    assert "let r = 'accueil'" in H
    assert "body[data-rub=\"accueil\"] main>[data-rub]:not([data-rub=\"accueil\"])" in H
    assert "history.pushState({ rub: r" in H and "addEventListener('popstate'" in H
    assert "Element.prototype.scrollIntoView = function" in H   # jamais d'arrivée dans une rubrique cachée


def test_textes_fr_en():
    for k in ('oj_titre', 'oj_sous', 'tu_matchs', 'tu_surs', 'tu_plus', 'tu_bilan', 'hp_m', 'hp_e', 'hp_j', 'hp_b', 'ap_titre'):
        assert H.count(k + ':') >= 2, k                      # dictionnaires FR et EN
        assert f'"{k}":' in H, k                             # pré-affichage anglais


def test_nba_en_rodage_dite():
    assert "'/basket?comp=N'" in H and "en rodage" in H


def test_lien_direct_basket():
    assert "get('m')" in B and "E.vue = 'match'" in B
    assert B.count("matchURL();") == 2                      # Europe au chargement, NBA après sa fusion


def test_vocabulaire_public():
    bloc = H[H.index('// 1020 (Lucas, 15/12/2026 : « mets'):H.index("  const c = e.target.closest && e.target.closest('[data-oj-t]")]
    for mot in ('marché', 'pinnacle', 'value', 'clôture', 'parier'):
        assert mot not in bloc.lower()


def test_noms_basket_objets():
    # 1022 : dans basket.json et nba.json, m.dom vaut {code, nom}
    assert "x && typeof x === 'object' ? (x.nom || x.code)" in H


def test_seulement_les_matchs_actuels_1024():
    # 1024 : un match offert déjà joué (offert reste posé quelques jours) ne s'affiche plus ; les deux % font 100
    assert 'function ojActuel(m)' in H
    assert H.count('ojActuel(m))') == 2
    assert "ojPc(100 - Math.round(m.p_dom))" in H and "ojPc(100 - Math.round(m.p_home * 100))" in H
