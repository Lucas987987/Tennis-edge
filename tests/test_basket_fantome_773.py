"""773 : fantôme « avantage du terrain par compétition » (figé, jamais publié) et bouton Basket en haut du site."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import previsions as P  # noqa: E402
import etude_possessions as EP  # noqa: E402


def M(i, comp, debut, p, pf, statut='a_venir', **kw):
    return {'id': i, 'comp': comp, 'debut': debut, 'p_dom': p, 'p_fantome': pf, 'statut': statut,
            'dom': {'code': 'A', 'nom': 'A'}, 'ext': {'code': 'B', 'nom': 'B'}, 'joueurs': {'dom': [], 'ext': []}, **kw}


def test_regle_et_reglages():
    assert P.FANTOME_TERRAIN == {'E': 0.025, 'U': 0.02} and P.FANTOME_DEPUIS == '2026-12-09'
    s = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert 'RÈGLE fixée le\n# 08/12/2026' in s and 'premier verdict à 300 matchs' in s


def test_fige_jamais_publie_et_bilan():
    d = {'matchs': [M('E1', 'E', '2026-12-10T19:00Z', 60.0, 62.0), M('U1', 'U', '2026-12-10T17:00Z', 55.0, 55.0)], 'equipes': {}}
    S = P.suivre(d, {}, '2026-12-10T08:00Z')
    assert S['E1']['p_fantome'] == 62.0 and all('p_fantome' not in m for m in d['matchs'])
    d2 = {'matchs': [M('E1', 'E', '2026-12-10T19:00Z', 60.0, 62.0, statut='termine', pd=80, pe=70)], 'equipes': {}}
    S2 = P.suivre(d2, S, '2026-12-11T08:00Z')
    b = S2['_fantome_terrain']['E']
    assert b['n'] == 1 and b['gain'] > 0 and b['verdict'].startswith('en cours')
    assert all('p_fantome' not in m for m in d2['matchs'])
    assert P.version_libre(d2, [])['matchs'][0].get('p_fantome') is None


def test_h_par_competition_identique_par_defaut():
    # un dict {comp: h} donne exactement la même chose qu'un nombre quand toutes les valeurs sont égales
    import json
    import os
    brut = '/home/claude/basket_src/basket/brut'
    if not os.path.isdir(brut):
        return
    M_ = EP.charger(brut)[-400:]
    a = EP.possessions_simulees(M_, 24, 0.5, 5, 0.02)
    b = EP.possessions_simulees(M_, 24, 0.5, 5, {'E': 0.02, 'U': 0.02})
    assert json.dumps([x[:3] if x else None for x in a]) == json.dumps([x[:3] if x else None for x in b])


def test_bouton_basket_en_haut():
    h = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert '<a class="arena-nav basket-nav" id="b-basket" href="/basket" data-t="basket_btn">🏀 Basket</a>' in h
    assert "basket_btn:'🏀 Basket'" in h and "basket_btn:'🏀 Basketball'" in h and '"basket_btn":"🏀 Basketball"' in h


def test_marque_tennis_basket_774():
    h = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert 'Game Set Algo <small data-t="marque">tennis · basket · foot</small>' in h   # 968 : + foot
    assert "marque:'tennis · basket · foot'" in h and "marque:'tennis · basketball · football'" in h and '"marque":"tennis · basketball · football"' in h
