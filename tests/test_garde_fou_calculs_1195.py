"""1195 (30/12/2026, Lucas : « on fait tout ») — garde-fou des calculs. Le bug du 30/12 (ajustements logistiques à 1e8,
« passes au moins 1 » annoncé 99,9 % pour 70 %) n'aurait pas dû passer inaperçu : ce test bloque tout paquet qui
remet un calcul hors des clous.
  1. Toutes les études (etude_*.json, rapport_*.json) se lisent en JSON strict : ni NaN ni Infinity.
  2. Dans ce que lit le site (« site »), aucun nombre décimal au-delà de 1 000 en valeur absolue (un coefficient qui
     diverge saute là).
  3. Toute table « au moins N » (clés au_moins, taux) : des probabilités entre 0 et 1, qui ne remontent jamais.
  4. Les tables « au moins N » des joueurs, telles que le site NBA les calcule, sur une grille de profils de joueurs
     (petits et gros volumes, minutes de 8 à 38) : finies, entre 0 et 1, décroissantes, et sans saturation absurde
     (« au moins 1 » à 99,9 % pour un joueur à moins de 2 en moyenne).
"""
import glob
import json
import math
import os
import sys

import numpy as np
import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('basket', 'basket/nba'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))

MOTIFS = ('basket/**/etude_*.json', 'simulateur/**/etude_*.json', 'simulateur/rapport_*.json', 'foot/**/etude_*.json',
          'tennis_de_table/**/etude_*.json', 'badminton/**/etude_*.json')


def _fichiers():
    fs = set()
    for m in MOTIFS:
        fs.update(glob.glob(os.path.join(R, m), recursive=True))
    return sorted(fs)


def _strict(c):
    raise ValueError(f'constante interdite {c}')


def _parcours(o, chemin=''):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _parcours(v, f'{chemin}/{k}')
    elif isinstance(o, list):
        for v in o:
            yield from _parcours(v, chemin + '[]')
    else:
        yield chemin, o


def _tables(o, chemin=''):
    """(chemin, table) pour chaque liste de nombres rangée sous une clé au_moins ou taux (listes de listes comprises)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ('au_moins', 'taux') and isinstance(v, list):
                lignes = v if v and isinstance(v[0], list) else [v]
                if k == 'taux' and v and isinstance(v[0], list):      # taux[N - 1][tranche] : on lit par tranche
                    lignes = [list(c) for c in zip(*v)]
                for t in lignes:
                    if t and all(isinstance(x, (int, float)) for x in t):
                        yield f'{chemin}/{k}', t
            else:
                yield from _tables(v, f'{chemin}/{k}')
    elif isinstance(o, list):
        for v in o:
            yield from _tables(v, chemin + '[]')


def test_etudes_json_strict_et_bornees():
    fs = _fichiers()
    assert len(fs) > 100
    erreurs = []
    for f in fs:
        try:
            X = json.load(open(f, encoding='utf-8'), parse_constant=_strict)
        except ValueError as x:
            erreurs.append(f'{os.path.relpath(f, R)} : {x}')
            continue
        for ch, v in _parcours(X.get('site') if isinstance(X, dict) else None, '/site'):
            if isinstance(v, float) and abs(v) > 1000:
                erreurs.append(f'{os.path.relpath(f, R)} {ch} = {v}')
        for ch, t in _tables(X):
            if any(not (-1e-9 <= x <= 1 + 1e-9) for x in t):
                erreurs.append(f'{os.path.relpath(f, R)} {ch} hors de [0, 1]')
            elif any(b > a + 1e-9 for a, b in zip(t, t[1:])):
                erreurs.append(f'{os.path.relpath(f, R)} {ch} remonte')
    assert not erreurs, '\n'.join(erreurs[:30])


@pytest.fixture(scope='module')
def regles():
    import previsions_nba as PN
    return PN.regles_nba()


def _profils():
    import etude_joueurs_v2_nba as W
    for m in (8, 14, 22, 30, 38):
        for v in (0.15, 0.5, 1.0, 1.8):                      # volume relatif (petits rôles → stars)
            v2 = np.zeros(len(W.IX))
            x = dict(minutes=m, t3_tentes=6 * v * m / 30, tirs_tentes=15 * v * m / 30, tirs_reussis=7 * v * m / 30,
                     t3_reussis=2.2 * v * m / 30, rebonds=7 * v * m / 30, passes=5 * v * m / 30, points=18 * v * m / 30,
                     lf_tentes=3.5 * v * m / 30, lf_reussis=2.8 * v * m / 30, contres=0.8 * v * m / 30,
                     interceptions=1.0 * v * m / 30, pertes=1.6 * v * m / 30, rebonds_off=1.5 * v * m / 30,
                     rebonds_def=5.5 * v * m / 30)
            for k, val in x.items():
                if k in W.IX:
                    v2[W.IX[k]] = val
            yield v2, x


def test_tables_joueurs_nba_saines(regles):
    import previsions_nba as PN
    ad = {'deux_points': 0.53, 't3_reussis': 0.36, 'lf_reussis': 0.78}
    vus = 0
    for v2, x in _profils():
        for tm in (None, 'finales'):
            _, ex = PN.joueur_s_extras(regles, (v2, v2, v2, None, ad), tm)
            for k, t in (ex.get('t') or {}).items():
                vus += 1
                assert all(math.isfinite(p) and 0 <= p <= 1 for p in t), (k, x['minutes'], t[:5])
                assert all(b <= a + 1e-9 for a, b in zip(t, t[1:])), (k, x['minutes'], t[:8])
            if x['passes'] < 2 and 'passes' in (ex.get('t') or {}):
                assert ex['t']['passes'][0] < 0.97, ('passes « au moins 1 » saturé', x['passes'], ex['t']['passes'][:3])
    assert vus > 100
