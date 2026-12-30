#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/audit_tranches_europe.py — paquet 1209 (30/12/2026, Lucas : « continue le travail »). AUDIT PAR TRANCHES des %
« au moins N » des joueurs EuroLeague (E) et EuroCup (U), tels que le site les calcule (1184, puis 1191). Même méthode que
l'audit NBA 1203. Descriptif : rien ne change ; un écart net ouvre une étude avec sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Par compétition, critères dont la table du site vient de 1184. Population : joueurs ENTRÉS, saisons 2021-22 → 2025-26.
Tranches (connues avant le match) : minutes attendues (5 tranches de 1184) ; moment de la saison (septembre-novembre,
décembre-février, mars-mai). Mesure par (critère, tranche) : questions, % annoncé moyen, % réel, écart en points, z
(grappes de match). ÉCART NET si au moins 1 500 questions ET |écart| ≥ 1,5 point ET |z| ≥ 3.
Sortie : basket/audit_tranches_europe.json.
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, 'nba')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_minutes_dabord_europe as MDE  # noqa: E402
import etude_joueur_moins_10_min_europe as M91  # noqa: E402

PAQUET = 1209
SORTIE = os.path.join(ICI, 'audit_tranches_europe.json')
MIN_Q, ECART, ZMIN = 1500, 1.5, 3.0


def mesure(p, h, g):
    d = h - p
    u, inv = np.unique(g, return_inverse=True)
    sm = np.bincount(inv, weights=d)
    nq, moy = len(d), float(d.mean())
    se = float(np.sqrt(np.sum((sm - np.bincount(inv) * moy) ** 2)) / nq) if nq else 0.0
    x = {'questions': int(nq), 'annonce_pct': round(100 * float(p.mean()), 2), 'reel_pct': round(100 * float(h.mean()), 2),
         'ecart_pts': round(100 * moy, 2), 'z': round(moy / se, 1) if se > 0 else 0.0}
    x['ecart_net'] = bool(nq >= MIN_Q and abs(x['ecart_pts']) >= ECART and abs(x['z']) >= ZMIN)
    return x


def audit(journal=print):
    t0 = time.time()
    DATA, _ = LE.donnees()
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    A91 = M91.actifs()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'competitions': {}, 'ecarts_nets': []}
    for comp, X in DATA.items():
        crit = J84['branches'].get(comp) or []
        if not crit:
            continue
        Si = J84['site'][comp]
        MDE.preparer(X)
        D = X['D']
        mins = X['reel_min']
        entre = (mins > 0) & np.isfinite(X['v2min'])
        jg = entre & (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1])
        D['dix'] = jg
        B = MDE.bruts(X, Si['lois'], Si['scenarios'])
        rows = np.flatnonzero(jg)
        mois = np.array([(j.month if hasattr(j, 'month') else int(str(j)[5:7])) for j in D['jours'][rows]])
        tr = D['tr'][rows]
        T = {'minutes_attendues': {f't{t}': tr == t for t in range(len(MDE.TRANCHES_MIN) + 1)},
             'moment_de_saison': {'sep-nov': np.isin(mois, (9, 10, 11)), 'dec-fev': np.isin(mois, (12, 1, 2)),
                                  'mars-mai': np.isin(mois, (3, 4, 5))}}
        A = A91.get(comp) or {}
        out = {}
        for k in crit:
            Tb = M91.table_site(Si['choix'][k], Si['recalage'][k], [b[rows] for b in B[k]], X['centre'][k][rows])
            if k in (A.get('g') or {}):
                q = np.array(A['q'])[tr]
                g = np.array(A['g'][k])[tr]
                Tb = np.minimum.accumulate(q[None, :] * Tb + (1 - q[None, :]) * g.T, axis=0)
            out[k] = {}
            for nom, vals in T.items():
                out[k][nom] = {}
                for v, m in vals.items():
                    if not m.any():
                        continue
                    p = np.concatenate([Tb[N - 1][m] for N in LE.SEUILS[k]])
                    h = np.concatenate([(X['reel'][k][rows][m] >= N).astype(float) for N in LE.SEUILS[k]])
                    gg = np.concatenate([D['C']['match'][rows][m] for _ in LE.SEUILS[k]])
                    x = mesure(p, h, gg)
                    out[k][nom][v] = x
                    if x['ecart_net']:
                        res['ecarts_nets'].append({'competition': comp, 'critere': k, 'tranche': nom, 'valeur': v, **x})
        res['competitions'][comp] = out
        journal(f'1209 {comp} : fait ({time.time() - t0:.0f} s)')
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1209 : {len(res['ecarts_nets'])} écarts nets")
    return res


def main():
    res = audit()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
