# -*- coding: utf-8 -*-
"""Paquets 721 (facteurs par circuit), 722 (point par point ITF), 723 (premier contre dernier) — mécanique sans archive."""
import datetime as dt
import os
import random
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))

import etude_facteurs_circuits as EFC  # noqa: E402
import etude_itf_points as EIP  # noqa: E402
import etude_premier_dernier as EPD  # noqa: E402


# ------------------------------------------------------------------ 721
def _paires(gv, gp, n=3000, bruit=0.01, seed=1):
    rnd = random.Random(seed)
    V, P = [], []
    for i in range(n):
        j = str(dt.date(2025, 1, 1) + dt.timedelta(days=i * 600 // n))
        V.append((j, 0.6, 0.6 - gv + rnd.gauss(0, bruit)))
        P.append((j, 0.65, 0.65 - gp + rnd.gauss(0, bruit)))
    return {'vainqueur': V, 'points': P}


def test_verdicts_721():
    m = EFC.mesures(_paires(0.002, 0.0), None)
    assert m['V']['matchs'] == 3000 and m['V']['par_annee']['2025'] and m['V']['par_annee']['2026']
    assert EFC.verdict(m) == 'GARDÉ (vainqueur)'
    assert EFC.verdict(EFC.mesures(_paires(0.0, 0.001), None)) == 'GARDÉ (scénario)'
    assert EFC.verdict(EFC.mesures(_paires(-0.002, 0.001), None)) == 'NUISIBLE'
    assert EFC.verdict(EFC.mesures(_paires(0.0, 0.0), None)) == 'SANS EFFET PROUVÉ'
    assert EFC.verdict(EFC.mesures(_paires(0.002, 0.0, n=500), None)) != 'GARDÉ (vainqueur)'   # moins de 1 000 matchs


def test_regle_721_ecrite_et_rien_en_production():
    t = open(os.path.join(R, 'simulateur', 'etude_facteurs_circuits.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 06/12/2026, AVANT TOUT RÉSULTAT' in t and "'en_production': False" in t
    assert EFC.DEBUT_APPR['CH'] == dt.date(2024, 1, 1) and EFC.COUPURE == dt.date(2025, 1, 1)


# ------------------------------------------------------------------ 722
def test_parts_itf():
    r = {'service': {'home': [40, 79], 'away': [38, 65]}}
    part, tot = EIP.parts(r)
    assert tot == 144 and abs(part - (40 + 27) / 144) < 1e-12
    assert EIP.parts({'service': {'home': [None, 10], 'away': [3, 5]}}) is None


def test_domination_et_fenetre():
    D = EIP.Domination()
    j0 = dt.date(2025, 1, 1)
    for i in range(5):
        D.ajouter(j0 + dt.timedelta(days=i), 'a', 'x%d' % i, 0.5, 0.62, 100)
    i_a = D.indice('a', j0 + dt.timedelta(days=10))
    assert i_a is not None and 0.05 < i_a < 0.12                  # 0,12 d'écart, rapproché de 0 (500 / 800)
    assert D.indice('x1', j0 + dt.timedelta(days=10)) is None      # un seul match ITF
    assert D.indice('a', j0 + dt.timedelta(days=500)) is None      # sorti de la fenêtre de 365 jours


def test_juger_722():
    rnd = random.Random(3)
    rows = []
    for i in range(8000):
        d = dt.date(2026, 1, 1) + dt.timedelta(days=i * 540 // 8000)
        z0, x = rnd.gauss(0, 1), rnd.gauss(0, 0.05)
        gagne = rnd.random() < 1 / (1 + 2.718281828 ** (-(z0 + 6 * x)))
        rows.append({'d': d, 'z': z0 if gagne else -z0, 'x': x if gagne else -x, 'n_min': 20 if i % 2 else 80})
    v = EIP.juger(rows, 'V1_tous')
    assert v['retenu'] and v['beta_appris_2026'] > 3
    assert EIP.juger(rows, 'V2_peu_connus')['2026 (apprentissage)']['matchs'] < v['2026 (apprentissage)']['matchs']


# ------------------------------------------------------------------ 723
def _m(c, pr, de, debut='2026-11-10T15:00', le='2026-11-09T20:00:00Z'):
    return {'circuit': c, 'debut': debut, 'pronostique_le': le, 'reel': {'gagnant': 'home'},
            'premier': {'combinaison': {'p_home': pr, 'proba_du_vainqueur': pr}},
            'dernier': {'combinaison': {'p_home': de, 'proba_du_vainqueur': de}}}


def test_premier_dernier():
    M = [_m('CH', 0.6, 0.62) for _ in range(600)] + [_m('CH', 0.6, 0.58) for _ in range(500)] + [_m('ATP', 0.7, 0.7)] * 5
    M.append(dict(_m('CH', 0.5, 0.9), reel={'interrompu': True}))                  # écarté
    d = EPD.etudier(M)
    assert d['tous']['matchs'] == 1105 and d['circuits']['Challenger']['matchs'] == 1100
    assert d['circuits']['ATP']['verdict'].startswith('PAS DE DIFFÉRENCE') and '1 000' in d['circuits']['ATP']['verdict']
    assert list(d['par_delai']) == ['12–36 h'] and set(d['par_ecart']) == {'< 2 pts', '2–5 pts'}
    b = {'matchs': 2000, 'erreurs_types': 2.5}
    assert EPD.verdict(b) == 'LE DERNIER EST MEILLEUR' and EPD.verdict(dict(b, erreurs_types=-2.1)) == 'LE PREMIER EST MEILLEUR'


def test_workflows():
    for n in ('etude_facteurs_circuits', 'etude_itf_points', 'etude_premier_dernier'):
        s = open(os.path.join(R, '.github', 'workflows', n + '.yml'), encoding='utf-8').read()
        assert f'simulateur/{n}.py' in s and 'workflow_dispatch' in s and 'schedule' not in s
