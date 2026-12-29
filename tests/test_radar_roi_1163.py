"""1163 : résultat « à la cote relevée » des signaux NBA sur vraie ligne (information seulement), sur tout l'historique."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket'))
import radar_joueurs as RJ  # noqa: E402


def rep(i, sens='plus', stat='points', seuil=20.5, source='ligne'):
    return {'type': 'repere', 'id': f'm|{i}|{stat}', 'sens': sens, 'stat': stat, 'seuil': seuil, 'ligne': seuil if source == 'ligne' else None,
            'source_seuil': source}


def test_1163_bilan_roi():
    L = [rep(1), rep(2), rep(3, sens='moins'), rep(4), rep(5, source='moyenne'), rep(6), rep(7)]
    L += [{'type': 'jugement', 'id': 'm|1|points', 'issue': 'reussi'}, {'type': 'jugement', 'id': 'm|2|points', 'issue': 'manque'},
          {'type': 'jugement', 'id': 'm|3|points', 'issue': 'reussi'}, {'type': 'jugement', 'id': 'm|5|points', 'issue': 'reussi'},
          {'type': 'jugement', 'id': 'm|6|points', 'issue': 'ecarte'}, {'type': 'jugement', 'id': 'm|7|points', 'issue': 'reussi'}]
    F = [{'type': 'ligne_fin', 'id': 'm|1|points', 'ligne_det': 20.5, 'prix_det': [1.9, 1.9]},
         {'type': 'ligne_fin', 'id': 'm|2|points', 'ligne_det': 20.5, 'prix_det': [2.0, 1.8]},
         {'type': 'ligne_fin', 'id': 'm|3|points', 'ligne_det': 20.5, 'prix_det': [1.7, 2.1]},
         {'type': 'ligne_fin', 'id': 'm|7|points', 'ligne_det': 21.5, 'prix_det': [1.9, 1.9]}]     # autre ligne : pas compté
    B = RJ.bilan_roi(L, F)
    assert (B['avec_ligne'], B['comptes'], B['en_attente'], B['sans_prix']) == (6, 3, 1, 2)
    tous = next(c for c in B['cases'] if c['sens'] == 'tous')
    assert tous['n'] == 3 and tous['gagnes'] == 2 and tous['net_unites'] == round(0.9 - 1 + 1.1, 2)
    assert tous['roi_pct'] == round(100 * 1.0 / 3, 1) and tous['verdict'].startswith("rien n'est conclu")
    plus = next(c for c in B['cases'] if c['sens'] == 'plus' and c['stat'] == 'toutes')
    assert plus['n'] == 2 and plus['net_unites'] == -0.1
    h = RJ.bloc_roi(B, RJ.LIB_NBA)
    assert 'Information seulement, jamais un conseil' in h and 'ROI +33,3 %' in h
