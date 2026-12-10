"""791 : fiche club, enjeu au classement dans « Bon à savoir », repères sur les pages Google des joueurs."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
P = (R / 'basket/previsions.py').read_text(encoding='utf-8')


def test_enjeux_venir():
    import previsions as PV
    g = ('E2026', 'RS', 'Regular Season')
    par = {g: {f'T{i}': [30 - i, 0, 0] for i in range(20)}}
    for v in par[g].values():
        v[1] = 37 - v[0]                                   # 37 matchs joués sur 38
    M = [{'statut': 'a_venir', 'comp': 'E', 'tour': 'RS', 'dom': {'code': 'T0'}, 'ext': {'code': 'T19'}},
         {'statut': 'a_venir', 'comp': 'E', 'tour': 'PO', 'dom': {'code': 'T0'}, 'ext': {'code': 'T5'}},
         {'statut': 'a_venir', 'comp': 'E', 'tour': 'RS', 'dom': {'code': 'T5'}, 'ext': {'code': 'T6'}},
         {'statut': 'termine', 'comp': 'E', 'tour': 'RS', 'dom': {'code': 'T0'}, 'ext': {'code': 'T1'}}]
    PV.enjeux_venir(M, par, 2026)
    assert M[0]['enjeu'] == ['qualifie', 'elimine'] and M[1]['enjeu'] == ['ko', 'ko']
    assert 'enjeu' not in M[2] and 'enjeu' not in M[3]     # 6e contre 7e à une journée de la fin : en course
    # début de saison : personne n'est fixé
    par2 = {g: {f'T{i}': [8 - i % 9, i % 9, 0] for i in range(20)}}
    M2 = [{'statut': 'a_venir', 'comp': 'E', 'tour': 'RS', 'dom': {'code': 'T0'}, 'ext': {'code': 'T1'}}]
    PV.enjeux_venir(M2, par2, 2026)
    assert 'enjeu' not in M2[0]
    # 848 : l'EuroCup 2026-27 en 4 groupes de 8 (les 4 premiers en huitièmes) — format connu désormais
    par3 = {('U2026', 'RS', 'A'): {f'U{i}': [13 - i, i + 1, 0] for i in range(8)}}
    M3 = [{'statut': 'a_venir', 'comp': 'U', 'tour': 'RS', 'dom': {'code': 'U0'}, 'ext': {'code': 'U7'}}]
    PV.enjeux_venir(M3, par3, 2026)
    assert M3[0]['enjeu'] == ['qualifie', 'elimine']
    M4 = [{'statut': 'a_venir', 'comp': 'U', 'tour': 'RS', 'dom': {'code': 'U0'}, 'ext': {'code': 'U7'}}]
    PV.enjeux_venir(M4, par3, 2025)                            # une autre saison en groupes de 8 : format inconnu, rien
    assert 'enjeu' not in M4[0]


def test_reperes_enjeu_et_equipes():
    import previsions as PV
    r = PV.reperes_contexte({})
    for c in ('E', 'U'):
        assert set(r[c]['enjeu']) == {'qualifie', 'elimine', 'ko'} and r[c]['enjeu']['ko'] > 0 > r[c]['enjeu']['qualifie']
    assert "'vd': [0, 0], 've': [0, 0], 'der': []" in P and "e['der'] = e['der'][-5:][::-1]" in P
    assert 'enjeux_venir(matchs, par_g, saison)' in P


def test_page_fiche_club():
    assert 'function vueClub()' in B and "v === 'club' ? vueClub()" in B and '[data-club]' in B
    assert "btnClub(comp, l[0], esc(noms(comp, l[0])))" in B                      # depuis le classement
    assert "tx('⭐ Ses joueurs clés', '⭐ Key players')" in B and "tx('🗓️ Ses 5 derniers matchs', '🗓️ Last 5 matches')" in B
    assert "Match à élimination : dans ces matchs" in B and "Knockout match: in these matches" in B
    assert "est déjà assuré de sa place pour la suite" in B and "has already secured its place" in B
    corps = B[B.index('function vueClub()'):B.index('function vueClassement()')]
    for mot in ('cote', 'pari', 'marché', 'odds', 'bet '):
        assert mot not in corps.lower(), mot


def test_pages_google_reperes():
    import pages_basket as PB
    assert PB.seuils_reperes(16.8) == [10, 15, 20] and PB.seuils_reperes(3.9) == [2, 3, 4]
    v = lambda p, r, a: {'pts': p, 'reb': r, 'pd': a}     # noqa: E731
    L = [(None, None, v(p, 4, 3)) for p in (8, 12, 15, 11, 14, 16, 13, 12, 18, 11, 15, 12)]
    h, phrase = PB.reperes(L, 'fr')
    assert 'Ses repères sur les 10 derniers matchs' in h and 'au moins 10 :  <b>10/10</b>'.replace('  ', ' ') in h
    assert phrase == 'Au moins 10 points dans 10 de ses 10 derniers matchs.'
    h2, phrase2 = PB.reperes(L, 'en')
    assert 'Key markers over his last 10 matches' in h2 and phrase2.startswith('At least 10 points in 10 of his last 10')
    assert PB.reperes(L[:4], 'fr') == ('', '')
    src = (R / 'basket/pages_basket.py').read_text(encoding='utf-8')
    assert 'rep, phrase = reperes(j[\'lignes\'], L)' in src
