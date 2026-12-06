# -*- coding: utf-8 -*-
"""Paquet 718 : étude de la forme par critère (corrigée des adversaires) — mécanique, sans archive."""
import datetime as dt
import json
import os
import random
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))

import etude_forme_criteres as EF  # noqa: E402


def _det(w, l):
    # (svpt, in1, w1, w2, ace, df, bpf, bps, sg)
    return {'w': w, 'l': l}


def test_compter_et_total():
    det = _det((80, 50, 38, 16, 6, 3, 5, 3, 12), (70, 40, 26, 14, 2, 4, 8, 4, 11))
    c = EF.compter(det, True)
    assert c['pr'] == (50, 80) and c['p1'] == (38, 50) and c['p2'] == (16, 30)
    assert c['r1'] == (14, 40) and c['r2'] == (16, 30)
    assert c['tot'] == (38 + 16 + 14 + 16, 150)
    assert c['bs'] == (3, 5)
    c2 = EF.compter(det, False)
    assert c2['tot'][0] + c['tot'][0] == 150          # tous les points sont gagnés par l'un ou l'autre


def test_fenetres_glissantes():
    f = EF.Fenetre(10)
    j0 = dt.date(2020, 1, 1)
    f.pousser(j0, {'pr': (5, 10)})
    f.pousser(j0 + dt.timedelta(days=5), {'pr': (6, 10)})
    assert f.s['pr'] == [11.0, 20.0] and f.nb == 2
    sortis = f.avancer(j0 + dt.timedelta(days=12))
    assert len(sortis) == 1 and f.s['pr'] == [6.0, 10.0] and f.nb == 1


def test_forme_detecte_un_progres_et_rien_avant_le_match():
    fo = EF.Forme()
    j0 = dt.date(2020, 1, 1)
    # un circuit assez fourni pour avoir des moyennes ; A progresse au service dans les 42 derniers jours
    for i in range(40):
        jour = j0 + dt.timedelta(days=5 * i)
        recent = (jour - j0).days > 200 - 42
        wA = (80, 50, 42 if recent else 33, 16, 5, 3, 4, 2, 12)
        fo.jouer('A', 'X%d' % (i % 5), jour, 'ATP', 'Hard', _det(wA, (80, 50, 34, 15, 4, 3, 5, 3, 12)))
        fo.jouer('B', 'Y%d' % (i % 5), jour, 'ATP', 'Hard', _det((80, 50, 34, 15, 4, 3, 5, 3, 12),
                                                                 (80, 50, 34, 15, 4, 3, 5, 3, 12)))
    jour = j0 + dt.timedelta(days=200)
    e = fo.ecarts('A', 'B', jour)
    assert e['p1'] > 0.03                     # A sert mieux depuis six semaines
    assert abs(e['pr']) < 1e-9                # 1res balles inchangées
    assert fo.forme('inconnu', 'p1', jour) is None


def test_juger_retient_un_vrai_signal_et_rejette_le_bruit():
    rnd = random.Random(7)
    rows = []
    for i in range(12000):
        d = dt.date(2018, 1, 1) + dt.timedelta(days=i * 3000 // 12000)
        z0 = rnd.gauss(0, 1)
        xs, xb = rnd.gauss(0, 0.05), rnd.gauss(0, 0.05)
        p = 1 / (1 + 2.718281828 ** (-(z0 + 8 * xs)))
        a_gagne = rnd.random() < p
        z, x, xn = (z0, xs, xb) if a_gagne else (-z0, -xs, -xb)
        rows.append({'c': 'ATP', 'd': d, 'zb': z, 'x': {'p1': x, 'pr': xn}})
    v = EF.juger(rows, 'ATP', 'p1')
    assert v['retenu'] and v['beta_appris_2018_2022'] > 4, v
    w = EF.juger(rows, 'ATP', 'pr')
    assert not w['retenu']
    assert w['couverture_jugee_pct'] == 100.0


def test_journal_et_gabarit(tmp_path):
    with open(os.path.join(RACINE, 'simulateur', 'journal_ajouts', 'paquet_718.json'), encoding='utf-8') as f:
        g = json.load(f)
    vide = {'2018–2022': {'matchs': 0}, '2023 → juin 2026': {'matchs': 0, 'gain': -1}, 'retenu': False,
            'raisons': ['x'], 'critere': 'c'}
    res = {c: {k: dict(vide, critere=EF.NOMS[k]) for k in EF.CRITERES} for c in EF.CIRCUITS}
    e = EF.entree_journal(res, g)
    assert e['paquet'] == 718 and 'Aucun critère retenu' in e['quoi']
    texte = json.dumps(e, ensure_ascii=False).lower()
    for mot in ('cote', 'marché', 'pinnacle', 'pari'):
        assert mot not in texte
    p = tmp_path / 'j.json'
    p.write_text(json.dumps({'changements': [{'paquet': 718, 'quoi': 'ancien'}]}), encoding='utf-8')
    EF.ajouter_au_journal(str(p), e)
    L = json.loads(p.read_text(encoding='utf-8'))['changements']
    assert len(L) == 1 and L[0]['quoi'] != 'ancien'


def test_workflow_branche():
    with open(os.path.join(RACINE, '.github', 'workflows', 'etude_forme_criteres.yml'), encoding='utf-8') as f:
        s = f.read()
    assert 'etude_forme_criteres.py' in s and 'rapport_forme_criteres.json' in s and '289' not in s
