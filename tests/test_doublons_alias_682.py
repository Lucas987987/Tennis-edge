"""682 : un même match publié deux fois (deux écritures d'un joueur, ou deux uid aux côtés inversés) n'est compté
qu'une fois au registre ; les écartés restent listés ; le filtre de publication reconnaît un mot de nom commun."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import elo as E  # noqa: E402
import pronostics_du_jour as P  # noqa: E402


def _r(uid, h, a, g, score, mj, debut='2026-11-22T09:10'):
    return {'uid': uid, 'debut': debut, 'home': h, 'away': a, 'matchs_joues': mj,
            'reel': {'gagnant': g, 'score': score}}


def test_alias_meme_jour_garde_le_mieux_documente():
    alias = {E.cle('Cemil Tugra Duran'): E.cle('Tugra Duran')}
    L = [_r('a', 'Aaron Funk', 'Tugra Duran', 'home', '6-3 6-4', [118, 33]),
         _r('b', 'Aaron Funk', 'Cemil Tugra Duran', 'home', '6-3 6-4', [118, 0])]
    out = P.dedoublonner(L, alias)
    assert [x['uid'] for x in out] == ['a'] and P.DOUBLONS_ECARTES[0]['uid'] == 'b' and P.DOUBLONS_ECARTES[0]['garde'] == 'a'
    assert len(P.dedoublonner(L)) == 2                          # sans les alias : deux joueurs différents


def test_cotes_inverses():
    L = [_r('x', 'Omar Jasika', 'Sebastian Gorzny', 'home', '6-4 7-5', [20, 30], '2026-11-22T01:00'),
         _r('y', 'Sebastian Gorzny', 'Omar Jasika', 'away', '4-6 5-7', [30, 20], '2026-11-22T02:00')]
    assert len(P.dedoublonner(L)) == 1


def test_deux_matchs_differents_restent():
    L = [_r('x', 'A B', 'C D', 'home', '6-4 6-4', [5, 5], '2026-11-01T10:00'),
         _r('y', 'A B', 'C D', 'away', '4-6 4-6', [6, 6], '2026-11-20T10:00')]
    assert len(P.dedoublonner(L)) == 2


def test_filtre_publication_mot_commun():
    t0 = dt.datetime(2026, 11, 29, 16, 10)
    venir = [{'home': 'Matias Olivero', 'away': 'Ezequiel Monferrer', 'debut': t0, 'tournoi': 'ATP Challenger Temuco'},
             {'home': 'Matias Olivero Vidal', 'away': 'Ezequiel Monferrer', 'debut': t0, 'tournoi': 'ATP Challenger Temuco'}]
    gardes, rejets = P.doublons_a_venir(venir, E.cle, {})
    assert len(gardes) == 1 and rejets[0]['raison'] == 'doublon_meme_match'


def test_page_du_doublon():
    sys.path.insert(0, os.path.join(R, 'scripts'))
    import pages_seo as PS
    h = PS.page_doublon({'uid': '2026-11-22_aaron_funk_cemil_tugra_duran', 'garde': '2026-11-22_aaron_funk_tugra_duran',
                         'home': 'Aaron Funk', 'away': 'Cemil Tugra Duran'}, 'fr')
    assert 'noindex' in h and 'href="/match/2026-11-22_aaron_funk_tugra_duran"' in h and 'compté' in h
    s = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert "(doc or {}).get('doublons')" in s
