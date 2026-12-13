"""914 : le % NBA corrigé par l'écart que donnent les joueurs présents (basket/nba/etude_force_joueurs_nba.py) — règle
écrite avant, verdict appliqué à la lettre, même calcul sur le site que dans l'étude, présents « comme sur le site »."""
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'tests'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import etude_force_joueurs_nba as G  # noqa: E402
import etude_joueurs_v2_nba as W  # noqa: E402
import previsions_nba as N  # noqa: E402

J = json.loads((R / 'basket' / 'nba' / 'etude_force_joueurs_nba.json').read_text(encoding='utf-8'))


def test_regle_et_verdict():
    assert J['paquet'] == 914 and J['regle'].startswith('RÈGLE') and 'AVANT tout calcul' in J['regle']
    j = J['juge']
    attendu = (j['avant']['n'] >= 1000 and j['gain_log_loss'] >= 0.001 and J['apprentissage']['gain_log_loss'] > 0
               and j['apres']['pire_ecart_tranche_pts'] <= j['avant']['pire_ecart_tranche_pts'])
    assert J['verdict']['retenu'] == attendu and j['saisons'] == [2023, 2024, 2025]
    assert N.force_joueurs_b() == (J['b'] if attendu else None)
    assert N.force_joueurs_b(str(R / 'n_existe_pas.json')) is None


def test_correction_logistique():
    p = np.array([0.2, 0.5, 0.8])
    assert np.allclose(G.corriger(p, np.zeros(3), 0.15), p)
    q = G.corriger(p, np.full(3, 10.0), 0.15)
    assert np.all(q > p) and np.all(G.corriger(p, np.full(3, -10.0), 0.15) < p)


def test_presents_comme_le_site():
    noms = {'a1': 'Ann Un', 'a2': 'Bob Deux', 'a3': 'Cid Trois', 'b1': 'Dan Quatre'}

    def ligne(pid, mn=30):
        x = [pid, noms[pid], 1] + [0] * 17
        x[3] = mn
        return x
    M = []
    for k in range(7):
        M.append({'jour': f'2025-11-{10 + k:02d}', 'dom': 'AAA', 'ext': 'BBB', 'exploitable': True,
                  'joueurs': {'AAA': [ligne('a1'), ligne('a2')] + ([ligne('a3')] if k == 0 else []), 'BBB': [ligne('b1')]}})
    Rp = {'2025-11-16': {'lignes': [['2025-11-16', 'AAA', 'Bob Deux', G.E.cle_nom('Bob Deux'), 'Out', 'blessure'],
                                    ['2025-11-16', 'AAA', 'Ann Un', G.E.cle_nom('Ann Un'), 'Questionable', '']]}}
    P = G.presents_comme_le_site(M, Rp)
    assert P[(0, 'AAA')] == []                                  # aucune feuille antérieure
    assert P[(5, 'AAA')] == ['a1', 'a2', 'a3']                  # les 5 feuilles précédentes (0 à 4)
    assert P[(6, 'AAA')] == ['a1']           # a3 : plus dans les 5 dernières ; a2 « Out » au rapport ; a1 incertain reste


def test_meme_calcul_sur_le_site():
    f = {'id': '1', 'dom': 'AAA', 'ext': 'BBB'}
    v = np.zeros(16)
    rots, prev = {'AAA': {}, 'BBB': {}}, {}
    for code, pts in (('AAA', 20.0), ('BBB', 15.0)):
        for k in range(5):
            pid = f'{code}{k}'
            rots[code][pid] = ['x']
            x = v.copy()
            x[W.IX['minutes']], x[W.IX['points']] = 48.0, pts
            prev[('1', pid)] = (None, None, x)
    # points ramenés à 240 minutes : 100 contre 75 → x = 25 − écart attendu (5) = 20
    q = N.corriger_par_joueurs(0.1, 60.0, 5.0, f, rots, prev)
    assert q == N.arrondi(100 * float(G.corriger(0.6, 20.0, 0.1)))
    assert N.corriger_par_joueurs(None, 60.0, 5.0, f, rots, prev) is None
    prev2 = {k: v_ for k, v_ in prev.items() if not k[1].startswith('BBB')}
    assert N.corriger_par_joueurs(0.1, 60.0, 5.0, f, rots, prev2) is None       # pas assez de minutes côté BBB


def test_document_applique_la_correction():
    import test_basket_nba_previsions_801 as T
    c = T.monde()
    base = {m['id']: m['p_dom'] for m in c['doc']['matchs'] if m['statut'] == 'a_venir'}
    doc = N.construire(c['M'], c['A'], c['R'], c['maintenant'])
    corr = {m['id']: m['p_dom'] for m in doc['matchs'] if m['statut'] == 'a_venir'}
    assert set(base) == set(corr)
    b = N.force_joueurs_b()
    if b is None:
        assert base == corr
    else:
        assert any(abs(corr[k] - base[k]) >= 0.1 for k in base) and all(0 < v < 100 for v in corr.values())
    finis = {m['id']: m['p_dom'] for m in doc['matchs'] if m['statut'] == 'termine'}
    assert finis == {m['id']: m['p_dom'] for m in c['doc']['matchs'] if m['statut'] == 'termine'}   # rejeu inchangé
    assert doc['fiabilite']['force_joueurs']['retenue'] == bool(J['verdict']['retenu'])
