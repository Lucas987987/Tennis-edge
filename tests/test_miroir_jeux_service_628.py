"""628 (Lucas, 02/12/2026) : jeux de service joués réinversés côté Python quand le point par point ne concorde pas.
Validation sur 7 339 feuilles avec point par point : la règle rapproche de la vérité dans 7 283 cas, éloigne dans 20."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'simulateur'))
import feuilles as F  # noqa: E402


def it(k, h, ht, a, at):
    return k, [h, ht, a, at]


# Ivanovski-Faurel (02/12) : 9 et 13 jeux de service gagnés, 5 et 2 breaks subis, total TennisApi 15 / 14 (à l'envers)
ST = dict([it('firstServeAccuracy', 58, 93, 70, 100), it('firstServePointsAccuracy', 38, None, 47, None),
           it('secondServePointsAccuracy', 17, None, 19, None), it('aces', 8, None, 1, None),
           it('doubleFaults', 2, None, 0, None), it('breakPointsSaved', 4, 9, 5, 7),
           it('serviceGamesTotal', 15, None, 14, None), it('serviceGamesWon', 9, None, 13, None)])


def test_reinverse_quand_les_breaks_le_disent():
    dh, da = F.miroir_jeux_service(ST, F.detail(ST, 0), F.detail(ST, 2))
    assert (dh[8], da[8]) == (14, 15)


def test_laisse_une_repartition_juste_ou_sans_jeux_gagnes():
    st = dict(ST, serviceGamesTotal=[14, None, 15, None])
    dh, da = F.detail(st, 0), F.detail(st, 2)
    assert F.miroir_jeux_service(st, dh, da) == (dh, da)
    st2 = {k: v for k, v in ST.items() if k != 'serviceGamesWon'}
    dh, da = F.detail(st2, 0), F.detail(st2, 2)
    assert F.miroir_jeux_service(st2, dh, da) == (dh, da)


def test_feuille_reelle_affiche_64_et_87():
    r = {'stats': {'ALL': ST}, 'score_home': {'sets': [5, 7, 1]}, 'score_away': {'sets': [5, 6, 6]}}
    out, _ = F.feuille_reelle(r)
    assert round(out[0]['jeux_service_gagnes_pct']) == 64 and round(out[1]['jeux_service_gagnes_pct']) == 87


def test_en_match_aussi():
    r = {'vainqueur': 2, 'jour': '2026-12-02', 'stats': {'ALL': ST}, 'home': {'nom': 'Kalin Ivanovski'},
         'away': {'nom': 'Thomas Faurel'}, 'score_home': {'sets': [4, 7, 1]}, 'score_away': {'sets': [6, 6, 6]}}
    m = F.en_match(r)
    assert (m['detail']['w'][8], m['detail']['l'][8]) == (15, 14)    # gagnant Faurel 15, perdant Ivanovski 14
