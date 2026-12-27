#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_combines_foot.py — paquet 1141 (27/12/2026, Lucas : « fais le foot »). LES COMBINÉS D'UN MÊME MATCH DE
FOOT (« Créer son pari ») : la grille des scores de l'algo donne-t-elle la bonne probabilité d'un combiné ?

Au foot, l'algo calcule déjà la probabilité de chaque score exact (grille λ, μ, ρ). La probabilité d'un combiné est la
somme des scores qui le réalisent : « victoire du domicile + plus de 2,5 buts » = somme des cases 3-0, 2-1, 3-1… Les
liens entre éléments sont donc dans la grille. Cette étude vérifie, sur des saisons rejouées comme en production, que
cette somme fait mieux que le simple produit des % (indépendance) et qu'elle est calibrée. PRIVÉ : rien n'est affiché
sur le site, aucune cote ici ; l'outil privé /compte/admin/combines s'en sert.

RÈGLE ÉCRITE AVANT LE CALCUL (27/12/2026)
  - Rejeu de production (foot/chaine_foot.py, réajusté chaque lundi sur les seuls matchs joués) des 7 championnats,
    saisons 2022-23 → 2025-26. Période 1 : 2022-23 et 2023-24 ; période 2 : 2024-25 et 2025-26.
  - Probabilités tirées de la grille BRUTE (avant recalage) : la même pour le combiné et pour chaque élément.
  - Huit types : F1 domicile gagne + plus de 2,5 buts ; F2 extérieur gagne + plus de 2,5 ; F3 domicile gagne + les deux
    marquent ; F4 match nul + moins de 2,5 ; F5 les deux marquent + plus de 2,5 ; F6 favori de l'algo gagne + plus de
    1,5 ; F7 domicile gagne + domicile marque au moins 2 buts ; F8 domicile gagne sans encaisser.
  - Un type est RETENU si la grille fait mieux que l'indépendance en log loss d'au moins 0,001 par combiné, sur au moins
    1 000 combinés, dans le même sens sur les deux périodes, ET si sa calibration est bonne (tranches de 10 % d'au
    moins 100 combinés : écart annoncé / réalisé ≤ 4 points).

Écrit foot/etude_combines_foot.json (verdicts, effet du lien). Aucun nom d'équipe, aucune cote.
Usage : python3 foot/etude_combines_foot.py [sortie.json]
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import chaine_foot as CF  # noqa: E402
import collecte_foot as CO  # noqa: E402
import etude_modele_foot as E5  # noqa: E402
import modele_foot as MO  # noqa: E402

PAQUET = 1141
SORTIE = os.path.join(ICI, 'etude_combines_foot.json')
PERIODES = {'periode_1': ('2223', '2324'), 'periode_2': ('2425', '2526')}
GAIN_MIN, N_MIN, CAL_TOL, CAL_MIN = 0.001, 1000, 4.0, 100

# un élément = une condition sur le score (x buts du domicile, y de l'extérieur)
ELEMENTS = {
    '1': lambda x, y: x > y, 'N': lambda x, y: x == y, '2': lambda x, y: x < y,
    'plus1.5': lambda x, y: x + y > 1.5, 'plus2.5': lambda x, y: x + y > 2.5, 'moins2.5': lambda x, y: x + y < 2.5,
    'btts': lambda x, y: x > 0 and y > 0, 'dom2': lambda x, y: x >= 2, 'ext0': lambda x, y: y == 0,
}
TYPES = {'F1': ('1', 'plus2.5'), 'F2': ('2', 'plus2.5'), 'F3': ('1', 'btts'), 'F4': ('N', 'moins2.5'),
         'F5': ('btts', 'plus2.5'), 'F6': ('fav', 'plus1.5'), 'F7': ('1', 'dom2'), 'F8': ('1', 'ext0')}
LIBELLES = {'F1': 'domicile gagne + plus de 2,5 buts', 'F2': 'extérieur gagne + plus de 2,5 buts',
            'F3': 'domicile gagne + les deux marquent', 'F4': 'match nul + moins de 2,5 buts',
            'F5': 'les deux marquent + plus de 2,5 buts', 'F6': "favori de l'algo gagne + plus de 1,5 but",
            'F7': 'domicile gagne + au moins 2 buts du domicile', 'F8': 'domicile gagne sans encaisser'}


def masque(g, cle):
    k = np.arange(g.shape[0])
    X, Y = np.meshgrid(k, k, indexing='ij')
    return np.vectorize(ELEMENTS[cle])(X, Y)


_MASQUES = {}


def m_(g, cle):
    if (g.shape, cle) not in _MASQUES:
        _MASQUES[(g.shape, cle)] = masque(g, cle)
    return _MASQUES[(g.shape, cle)]


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def calibration(p, y):
    p, y = np.asarray(p), np.asarray(y, float)
    out, pire = [], 0.0
    for lo in range(0, 100, 10):
        m = (p * 100 >= lo) & (p * 100 < lo + 10)
        if m.sum() >= CAL_MIN:
            a, r = 100 * p[m].mean(), 100 * y[m].mean()
            out.append({'tranche': f'{lo}-{lo + 10}', 'n': int(m.sum()), 'annonce': round(a, 1), 'realise': round(r, 1)})
            pire = max(pire, abs(a - r))
    return out, round(pire, 1)


def lignes():
    out = []
    for div in CO.DIVS:
        ch = MO.Championnat(CO.charger(div))
        for l in CF.rejouer(div, ch, E5.JUGEMENT, CF.reglages()[div]):
            out.append({'div': div, 's': l['s'], 'lam': l['lam'], 'mu': l['mu'], 'rho': l['rho'],
                        'x': int(ch.bd[l['k']]), 'y': int(ch.be[l['k']])})
    return out


def etude(L):
    res = {t: {p: [] for p in PERIODES} for t in TYPES}
    for l in L:
        per = next((p for p, ss in PERIODES.items() if l['s'] in ss), None)
        if per is None:
            continue
        g = MO.grille(l['lam'], l['mu'], l['rho'])
        p1, p2 = float(g[m_(g, '1')].sum()), float(g[m_(g, '2')].sum())
        fav = '1' if p1 >= p2 else '2'
        for t, (a, b) in TYPES.items():
            a = fav if a == 'fav' else a
            ma, mb = m_(g, a), m_(g, b)
            pa, pb, pj = float(g[ma].sum()), float(g[mb].sum()), float(g[ma & mb].sum())
            y = ELEMENTS[a](l['x'], l['y']) and ELEMENTS[b](l['x'], l['y'])
            res[t][per].append((pj, pa * pb, y))
    out = {}
    for t, d in res.items():
        r = {'periodes': {}}
        for per, Lp in d.items():
            A = np.array(Lp, float)
            g = ll(A[:, 1], A[:, 2]) - ll(A[:, 0], A[:, 2])
            r['periodes'][per] = {'n': len(Lp), 'gain_ll': round(float(g.mean()), 5),
                                  'erreur_type': round(float(g.std(ddof=1) / math.sqrt(len(g))), 5)}
        A = np.array(d['periode_1'] + d['periode_2'], float)
        g = ll(A[:, 1], A[:, 2]) - ll(A[:, 0], A[:, 2])
        cal, pire = calibration(A[:, 0], A[:, 2])
        cal_i, pire_i = calibration(A[:, 1], A[:, 2])
        sens = all(x['gain_ll'] > 0 for x in r['periodes'].values())
        r.update(n=len(A), gain_ll=round(float(g.mean()), 5), meme_sens=sens, realise=round(100 * float(A[:, 2].mean()), 1),
                 annonce_grille=round(100 * float(A[:, 0].mean()), 1), annonce_independance=round(100 * float(A[:, 1].mean()), 1),
                 effet_du_lien=round(float(A[:, 0].mean() / A[:, 1].mean()), 3), calibration_grille=cal, pire_ecart_grille=pire,
                 calibration_independance=cal_i, pire_ecart_independance=pire_i)
        r['retenu'] = bool(r['gain_ll'] >= GAIN_MIN and r['n'] >= N_MIN and sens and pire <= CAL_TOL)
        out[t] = r
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    sortie = argv[0] if argv else SORTIE
    t0 = time.time()
    L = lignes()
    types = etude(L)
    doc = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': __doc__.split('RÈGLE ÉCRITE AVANT LE CALCUL')[1].split('Écrit foot')[0].strip(),
           'periodes': {k: list(v) for k, v in PERIODES.items()}, 'n_matchs': len(L), 'libelles': LIBELLES,
           'types': types, 'retenus': sorted(k for k, v in types.items() if v['retenu']), 'temps_s': round(time.time() - t0, 1)}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for k, v in types.items():
        print(k, LIBELLES[k], '| n', v['n'], '| gain', v['gain_ll'], '| lien ×', v['effet_du_lien'], '| réel', v['realise'],
              'grille', v['annonce_grille'], 'indép.', v['annonce_independance'], '| pire', v['pire_ecart_grille'],
              '| retenu', v['retenu'], flush=True)
    print(f'{time.time() - t0:.0f} s → {sortie}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
