"""669 : audit « circuits indépendants » — arbres de l'entraînement hebdomadaire appris aussi sur chaque circuit seul,
comparés aux arbres communs sur les 6 dernières semaines de ce circuit (descriptif, rien ne change)."""
import os
import random
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import entrainement_progressif as EP  # noqa: E402


def test_arbres_par_circuit_seul():
    random.seed(3)
    av, ju = [], []
    for c in ('ATP', 'WTA', 'CH'):
        n = 400 if c != 'ATP' else 200
        for i in range(n):
            pe, ps = random.uniform(.3, .9), random.uniform(.3, .9)
            v = EP.variables_match(pe, ps, 40, 40, (0, 0), (0, 0), c, 'Hard', 3, None)
            (av if i < n - 60 else ju).append((v, ({'circuit': c}, ps, pe)))
    off = lambda P, h: EP._lg(EP.S.melange(P, h[2], h[1]))      # noqa: E731
    P = {'elo': 0.78, 'simulation': 0.24}
    out = EP.arbres_par_circuit_seul(av, ju, P, off, [0.6] * len(ju), [0.62] * len(ju))
    assert set(out) == {'ATP', 'WTA', 'CH'}
    assert 'raison' in out['ATP'] and out['ATP']['n_avant'] == 140            # sous 300 matchs : pas appris
    for c in ('WTA', 'CH'):
        assert out[c]['n_juge'] == 60 and 'gain_du_circuit_sur_communs' in out[c]


def test_branche():
    s = open(os.path.join(R, 'simulateur', 'entrainement_progressif.py'), encoding='utf-8').read()
    assert "'par_circuit_seul': seul" in s and s.count('arbres_par_circuit_seul(') >= 3
