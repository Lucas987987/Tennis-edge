# -*- coding: utf-8 -*-
"""Paquet 719 : fantôme « forme dans le jeu » (forme_criteres.py) — branchements et mécanique, sans archive."""
import datetime as dt
import os
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))

import forme_criteres as FCR  # noqa: E402


def _m(g, p, jour, svw, c='ATP'):
    # vainqueur : svpt 80, in1 50, w1 = svw, w2 15 ; perdant identique à 34/15
    return {'date': jour, 'circuit': c, 'surface': 'Hard', 'nom_g': g, 'nom_p': p,
            'detail': {'w': (80, 50, svw, 15, 4, 3, 5, 3, 12), 'l': (80, 50, 34, 15, 4, 3, 5, 3, 12)}}


def _historique():
    j0, M = dt.date(2026, 1, 1), []
    for i in range(60):
        jour = j0 + dt.timedelta(days=5 * i)
        recent = i >= 52
        M.append(_m('A', 'X%d' % (i % 6), jour, 44 if recent else 34))
        M.append(_m('B', 'Y%d' % (i % 6), jour, 34))
    return M, j0 + dt.timedelta(days=300)


def test_controle_atp_wta_seulement_et_sens():
    M, jour = _historique()
    F = FCR.FormeCriteres(M, lambda n: n, jour)
    x = F.ecart('A', 'B')
    assert x is not None and x > 0
    ctl = F.controle(0.5, 'ATP', 'A', 'B')
    assert ctl and ctl['p_home'] > 0.5 and abs(ctl['decalage'] - FCR.BETA['ATP'] * ctl['x']) < 1e-3
    assert F.controle(0.5, 'CH', 'A', 'B') is None             # Challenger : rien retenu par l'étude
    assert F.controle(0.5, 'ATP', 'A', 'inconnu') is None
    assert FCR.BETA == {'ATP': 5.408, 'WTA': 3.881}


def test_rejouer_forme_connue_la_veille():
    M, jour = _historique()
    M.append(_m('A', 'B', jour, 40))                            # A contre B, le jour suivant leurs derniers matchs
    for i, m in enumerate(M):
        m['id'] = i
    dernier = M[-1]
    cibles = {dernier['id']: {'circuit': 'ATP', 'p_algo': 0.6, 'gagnant': 'home'}}
    L = FCR.rejouer(M, lambda n: n, cibles)
    assert len(L) == 1 and L[0][0] == 'ATP' and L[0][2] is not None and L[0][2] > 0
    F = FCR.FormeCriteres(M, lambda n: n, jour - dt.timedelta(days=1))
    assert abs(F.ecart('A', 'B') - L[0][2]) < 1e-12          # même forme que la production la veille
    res = FCR.juger_2026(L * 1)
    assert res['ATP']['avec_forme'] == 1 and res['CH']['verdict'].startswith('non suivi')


def test_branchements():
    lire = lambda f: open(os.path.join(RACINE, 'simulateur', f), encoding='utf-8').read()
    pj = lire('pronostics_du_jour.py')
    assert 'import forme_criteres as FCR' in pj and "fcr_ctl=_forme_criteres_sur(p_base, c, h, a)" in pj
    assert "'forme_criteres', None if 'forme_criteres' in adoptes_ici else" in pj
    am = lire('apres_match.py')
    assert "E['fantome_forme_criteres']" in am and "'fantome_forme_criteres'" in am.split('FMD_SUIVIS):')[0][-400:]
    import fantomes_circuits as FC
    assert 'forme_criteres' in FC.SIGNAUX
    fc = lire('forme_criteres.py')
    assert 'archive=True' not in fc and 'lire_archive' not in fc  # l'algo ne lit pas les feuilles anciennes


def test_signaux_du_match_prend_le_decalage_seulement_si_adopte():
    import pronostics_du_jour as PD
    ancien = dict(PD.SIGNAUX_CIRCUIT)
    try:
        PD.SIGNAUX_CIRCUIT.clear()
        PD.SIGNAUX_CIRCUIT.update({'forme_criteres': ['WTA']})
        f = {'p_home': 0.6, 'decalage': 0.2}
        assert PD.signaux_du_match('WTA', 0.55, None, None, None, None, fcr_ctl=f) == {'forme_criteres': 0.2}
        assert PD.signaux_du_match('ATP', 0.55, None, None, None, None, fcr_ctl=f) == {}
    finally:
        PD.SIGNAUX_CIRCUIT.clear()
        PD.SIGNAUX_CIRCUIT.update(ancien)
