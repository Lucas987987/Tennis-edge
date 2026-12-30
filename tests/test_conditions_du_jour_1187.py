"""1187 : « conditions du jour » au tennis (écart commun aux deux services) — règle et verdict."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))


def test_1187_verdict_suit_la_regle():
    import etude_conditions_du_jour as C
    X = json.load(open(C.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1187 and X['regle'].startswith('RÈGLE') and X['grille'] == list(C.GRILLE_C)
    for c, v in X['circuits'].items():
        ga = v['forme_apprentissage']
        assert v['sigma_c_choisi'] == min(C.GRILLE_C, key=lambda s: ga[f'{s}'])
        g = v['gains_forme_ecart_sets']
        ok = v['matchs_jugement'] >= C.MIN_JUGE and g[0] >= C.GAIN_MIN and g[1] >= -C.PERTE_MAX and g[2] >= -C.PERTE_MAX
        assert v['retenu'] is ok, c
        assert (c in X['retenus']) is ok


def test_1187_ancrage_meme_racine_que_la_dichotomie():
    import etude_conditions_du_jour as C
    f = lambda d: 1 / (1 + 2.718281828 ** (-(1.3 * d - 0.4))) - 0.62  # noqa: E731
    lo, hi = -6.0, 6.0
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) < 0 else (lo, m)
    assert abs(C.ancrage(f) - (lo + hi) / 2) < 1e-9


def test_1187_distribution_sans_effet_commun_et_somme_1():
    import etude_conditions_du_jour as C
    import match_simule as MS
    c = {'f': 0.62, 'a': 0.07, 'w1': 0.72, 'd': 0.04, 'w2j': 0.52, 'bp': 0.0}
    for sc in (0.0, 0.15):
        d = C.distribution(dict(c), dict(c, w1=0.68), 0.6, 0.15, sc)
        assert abs(sum(d.values()) - 1) < 1e-9
        pv = sum(p for s, p in d.items() if sum(a > b for a, b in s) == 2)
        assert abs(pv - 0.6) < 1e-6
    assert MS is not None
