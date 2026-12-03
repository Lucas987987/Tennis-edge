"""646 : « Demande à l'algo » — plus de n aces, doubles fautes, breaks COMPTÉS dans les simulations (par joueur et dans
le match), décalés comme la feuille publiée ; durée : approximation affichée comme telle."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import match_simule as MS  # noqa: E402
import vitrine as V  # noqa: E402


def test_survie():
    assert MS.survie([0, 1, 1, 2, 3, 3, 3, 4, 5, 9]) == [0.9, 0.7, 0.6, 0.3, 0.2, 0.1, 0.1, 0.1, 0.1]
    assert MS.survie([]) is None and MS.survie([None]) is None
    assert MS.survie([2] * 10) == [1.0, 1.0]


def test_plus_de_et_match():
    brut = [(None, {'aces': a, 'doubles_fautes': 1, 'breaks': 2}, {'aces': b, 'doubles_fautes': 0, 'breaks': 1}, None, None)
            for a, b in ((1, 3), (2, 2), (5, 0), (0, 0))]
    P = MS.plus_de(brut)
    assert P['aces'][0] == [0.75, 0.5, 0.25, 0.25, 0.25]
    assert P['aces'][2] == [0.75, 0.75, 0.75, 0.75, 0.25]             # totaux 4, 4, 5, 0
    assert P['breaks'][1] == [1.0]


def test_decalage_vers_la_feuille_publiee():
    v = {'match_simule': {'plus_de': {'aces': [[0.9, 0.6, 0.3, 0.1], [0.5, 0.2], [0.95, 0.8, 0.5, 0.2, 0.05]]},
                          'feuille': [{'aces': {'moy': 2.0}}, {'aces': {'moy': 0.7}}]}}
    out = V.stats_plus(v, [{'aces': 2.0}, {'aces': 1.7}])
    assert out['aces']['j'][0] == [0.9, 0.6, 0.3, 0.1]                # δ = 0 : inchangé
    assert out['aces']['j'][1] == [1.0, 0.5, 0.2]                     # δ = +1 : une case plus loin
    assert out['aces']['match'][0] == 1.0 and out['aces']['match'][1] == 0.95
    assert V.stats_plus({}, None) is None


def test_simulation_produit_les_courbes():
    ca = {'f': 0.62, 'a': 0.08, 'd': 0.04, 'w1': 0.72, 'w2j': 0.52}
    cb = {'f': 0.60, 'a': 0.06, 'd': 0.05, 'w1': 0.69, 'w2j': 0.50}
    r = MS.simuler(ca, cb, 0.62, 2, n=400, sigma=0.15, cle='t646')
    moy = r['feuille'][0]['aces']['moy']
    approx = sum(r['plus_de']['aces'][0])                             # E[X] = somme des P(X > n)
    assert abs(approx - moy) < 0.05, (approx, moy)
    assert set(r['plus_de']) == {'aces', 'doubles_fautes', 'breaks'} and len(r['plus_de']['aces']) == 3


def test_page():
    S = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    for x in ("add('n_' + c, 'stats', libJ", "add('nm_' + c, 'stats', libM", "add('duree_plus', 'jeux'",
              "approximation, pas un comptage des simulations"):
        assert x in S, x
    assert "'stats_plus': stats_plus(v, recaler_feuille(" in open(os.path.join(R, 'simulateur', 'vitrine.py'), encoding='utf-8').read()
