#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_playoffs_joueur_nba.py — paquet 1183 (29/12/2026, Lucas : « fais les 3 »). Les % « au moins N » propres
au joueur pendant les PLAY-OFF NBA. Étude sportive seulement.

RÈGLE (écrite ici AVANT le calcul de la correction ; un contrôle a été regardé avant : sur les play-off 2021-26, les %
par joueur annoncent 0,3 à 2,4 points de trop selon la statistique — d'où cette étude, aveu écrit ici)
=========================================================
Critères : ceux branchés sur le site (points, 3 points, 2 points, rebonds, passes, rebonds défensifs) ; probabilités P(≥ N)
du site (celles de basket/nba/etude_fourchettes_joueur_nba.matrices) ; lignes d'au moins 10 minutes ; matchs de play-off
(« finales ») et de play-in.
Correction : logit(p') = logit(p) + δ, un δ par statistique, appris sur les play-off et play-in des saisons
d'apprentissage 2016-17 → 2019-20 (seuils jugés de chaque critère, vraisemblance).
JUGEMENT 1 UNE SEULE FOIS sur les play-off et play-in 2021-22 → 2025-26 : RETENU-1 si gain de log loss ≥ 0,002 ET z > 2
(grappes de match) ET pire tranche pas pire que sans correction de plus d'un point.
Retenu : appliqué sur le site aux seuls matchs de play-off et de play-in. JUGEMENT 2 sur les play-off 2027 (au moins
3 000 lignes), à partir du 01/07/2027 ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_playoffs_joueur_nba.json.
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_nba as E  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_fourchettes_joueur_nba as FN  # noqa: E402

PAQUET = 1183
TYPES = ('finales', 'play_in')
SEUILS = {'points': (10, 15, 20, 25, 30), 't3_reussis': (1, 2, 3, 4), 'deux_points': (2, 4, 6, 8),
          'rebonds': (4, 6, 8, 10, 12), 'passes': (2, 4, 6, 8, 10), 'rebonds_def': (3, 5, 7, 9)}
SORTIE = os.path.join(ICI, 'etude_playoffs_joueur_nba.json')


def delta(ps, hs):
    x = T.logit(ps)
    d = 0.0
    for _ in range(30):
        q = 1 / (1 + np.exp(-(x + d)))
        g, H = np.sum(hs - q), np.sum(q * (1 - q)) + 1e-9
        d += g / H
        if abs(g / H) < 1e-9:
            break
    return float(d)


def etude(journal=print):
    t0 = time.time()
    D, MX = FN.matrices()
    typ = np.array([D['M'][int(i)].get('type') for i in D['C']['match']])
    po = np.isin(typ, TYPES) & D['dix']
    ap, jg = po & np.isin(D['sa'], T.APPRENDRE), po & np.isin(D['sa'], T.JUGER)
    R, dl = {}, {}
    for st, (P, y, _) in MX.items():
        Ns = SEUILS[st]
        ps = np.concatenate([P[N - 1][ap] for N in Ns])
        hs = np.concatenate([(y[ap] >= N).astype(float) for N in Ns])
        d = delta(ps, hs)
        dl[st] = round(d, 4)
        L0, L1, P0, P1, H = [], [], [], [], []
        for N in Ns:
            p0 = np.clip(P[N - 1][jg], 1e-6, 1 - 1e-6)
            p1 = 1 / (1 + np.exp(-(T.logit(p0) + d)))
            h = (y[jg] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), P0.append(p0), P1.append(p1), H.append(h)
        g, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][jg])
        Hc = np.concatenate(H)
        v = {'n_apprentissage': int(ap.sum()), 'n': int(jg.sum()), 'delta': dl[st], 'gain': round(float(g), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(P0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(P1), Hc),
             'biais_avant_pts': round(100 * float(Hc.mean() - np.concatenate(P0).mean()), 2),
             'biais_apres_pts': round(100 * float(Hc.mean() - np.concatenate(P1).mean()), 2)}
        v['passe_1'] = T.passe(v)
        R[st] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'retenus': [k for k, v in R.items() if v['passe_1']], 'site': {'delta': dl},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1183 : retenus {res['retenus'] or 'aucun'}")
    return res


def actifs(chemin=None):
    """{clé de la fiche: δ} des statistiques retenues (appliqué aux play-off et play-in)."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    return {FN.CLE_SITE[k]: X['site']['delta'][k] for k in X.get('retenus') or []}


def corriger(table, d):
    out, prec = [], 1.0
    for p in table:
        q = min(max(float(p), 1e-6), 1 - 1e-6)
        prec = min(prec, 1 / (1 + np.exp(-(np.log(q / (1 - q)) + d))))
        out.append(round(float(prec), 4))
    return out


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
