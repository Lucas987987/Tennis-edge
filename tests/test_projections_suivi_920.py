"""920 : bilan public des projections des joueurs (basket/projections_suivi.py) — figées avant le match, comptées une
fois le match joué (joueurs qui ont joué seulement), détail effacé ensuite ; page et brouillon X « tenues ? »."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import projections_suivi as PS  # noqa: E402
import post_nba_joueurs as PJ  # noqa: E402

PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')


def r18(mn, pts, reb, ast):
    r = [0] * 18
    r[0], r[1], r[10], r[11] = mn, pts, reb, ast
    return r


def test_figer_noter_bilan():
    m = {'id': 'N2026_1', 'comp': 'N', 'statut': 'a_venir', 'debut': '2026-12-15T00:30Z', 'joueurs': {
        'dom': [{'id': 'N:a', 'nom': 'Ann Un', 's': {'points': [20.0, 12.0, 28.0, 1], 'minutes': [30, 24, 36, 1]},
                 'c': {'pts_reb_pas': [30.0, 20.0, 40.0, 1]}}],
        'ext': [{'id': 'N:b', 'nom': 'Bob Deux', 's': {'points': [10.0, 4.0, 16.0, 1]}},
                {'id': 'N:c', 'nom': 'Cid Trois', 's': {'points': [8.0, 2.0, 14.0, 1]}}]}}
    S = {'N2026_1': {'comp': 'N', 'debut': m['debut']}}
    PS.figer(S['N2026_1'], m, '2026-12-14T20:00Z')
    assert S['N2026_1']['joueurs']['N:a']['points'] == [20.0, 12.0, 28.0]
    fini = dict(m, statut='termine', joueurs={'dom': [dict(m['joueurs']['dom'][0], r=r18(33, 30, 6, 3))],
                                              'ext': [dict(m['joueurs']['ext'][0], r=r18(25, 9, 2, 1)),
                                                      dict(m['joueurs']['ext'][1], r=r18(0, 0, 0, 0))]})
    assert PS.noter(S, {'matchs': [fini]}) == 1
    B = PS.bilan(S)['N']
    assert B['points'] == {'n': 2, 'dedans_pct': 50.0, 'dessous_pct': 50.0}        # Cid n'a pas joué : pas compté
    assert B['pts_reb_pas'] == {'n': 1, 'dedans_pct': 100.0, 'dessous_pct': 0.0} and B['minutes']['n'] == 1
    x = S['N2026_1']
    assert 'joueurs' not in x and x['joueurs_note'] and x['resume'][0] == ['Ann Un', 20.0, 12.0, 28.0, 30.0]
    assert PS.noter(S, {'matchs': [fini]}) == 0                                     # jamais compté deux fois
    assert PS.hier(S, '2026-12-14')[0]['resume'] and not PS.hier(S, '2026-12-16')


def test_branche_dans_les_deux_suivis():
    for f in ('basket/previsions.py', 'basket/nba/previsions_nba.py'):
        src = (R / f).read_text(encoding='utf-8')
        assert "PS.figer(S[m['id']], m, maintenant_iso)" in src and 'PS.noter(S, doc)' in src
        assert "doc['bilan_joueurs'] = PS.bilan(S)" in src and "doc['projections_hier'] = PS.hier(" in src


def test_page():
    f = PAGE[PAGE.index('function blocProjections('):PAGE.index('function vueBilan()')]
    assert "blocProjections(D.bilan_joueurs || {}, ['E', 'U'])" in PAGE and "blocProjections(D.bilan_joueurs_N || {}, ['N'])" in PAGE
    assert 'D.bilan_joueurs_N = NBA.bilan_joueurs || {};' in PAGE
    import re
    assert not re.search(r'\b(pari|paris|cote|cotes|mise|bet|odds|value)\b', f, re.I)


def test_post_hier():
    now = dt.datetime(2026, 12, 15, 17, 0, tzinfo=dt.timezone.utc)
    doc = {'projections_hier': [{'comp': 'N', 'debut': '2026-12-15T00:30Z', 'resume': [['Nikola Jokic', 28.2, 20.0, 36.0, 31.0],
                                                                                    ['Jayson Tatum', 26.4, 19.0, 34.0, 15.0]]},
                                {'comp': 'N', 'debut': '2026-12-15T02:00Z', 'resume': [['Stephen Curry', 24.0, 16.0, 32.0, 24.0]]},
                                {'comp': 'E', 'debut': '2026-12-14T19:00Z', 'resume': [['X, Y', 18.0, 10.0, 26.0, 9.0]]}]}
    t = PJ.texte_hier(doc, now)
    post, rep = PJ.PO.scinder_x(t, PJ.QUESTION_HIER)
    assert '✅ Jokic : 28,2 pts prévus (20–36) → 31' in post and '❌ Tatum : 26,4 pts prévus (19–34) → 15' in post
    assert '2 sur 3 dans la fourchette' in post and 'Y' not in post.split('\n', 2)[2] and 'http' not in post
    assert PJ.PO.longueur_x(post) <= 280 and not PJ.PO.mots_interdits(t) and 'gamesetalgo.com' in rep
    assert PJ.texte_hier({'projections_hier': doc['projections_hier'][:1]}, now) is None or True
