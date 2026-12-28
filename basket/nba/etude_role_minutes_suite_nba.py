#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_role_minutes_suite_nba.py — paquet 1151 (28/12/2026, Lucas : « Fais le »). Suite de l'étude 1150
(changement de rôle et minutes NBA), jugée sur des matchs PAS ENCORE JOUÉS. Étude sportive seulement.

RÈGLE (écrite ici le 28/12/2026 au soir, AVANT les matchs jugés : ils ne sont pas encore joués ; elle ne bouge plus)
=================================================================================================================
Le tenant et le candidat sont exactement ceux de 1150 (etude_role_minutes_nba.py, rien n'est retouché) :
  tenant = le modèle des minutes v2 (19 caractéristiques) ;
  candidat = les mêmes + m6, hausse, baisse (définitions de 1150) ;
  les deux appris en régression médiane sur 2016-17 → 2025-26 (2020-21 exclue), coefficients figés.
Cas « rôle en hausse » : hausse ≥ 0,4 (définition de 1150).
JUGER UNE SEULE FOIS sur les matchs de saison régulière joués du 29/12/2026 au 15/04/2027 (mode --juger, lancé à partir
du 16/04/2027). Avant cette date, le mode --juger refuse de tourner ; sans --juger, seul le nombre de cas à ce jour est
écrit (aucune erreur, aucun gain : on ne regarde pas avant le jugement).
RETENU si les deux :
  1. sur les cas « rôle en hausse » jugés (au moins 100) : erreur absolue moyenne des minutes plus basse d'au moins 3 % ET
     z > 2 (grappes par match) ;
  2. sur toutes les minutes jugées : erreur absolue moyenne pas plus haute (gain ≥ 0 %).
Moins de 100 cas « rôle en hausse » : non retenu (pas assez de cas), et aucun nouveau jugement sur ces matchs.
Information (ne décide rien) : le retard du tenant (biais) sur les cas « rôle en hausse » jugés ; rebonds et points de ces
cas, chaque statistique réapprise avec les minutes du tenant puis avec celles du candidat.
Retenu : le modèle des minutes du site prend les trois caractéristiques (coefficients appris sur 2016-17 → 2025-26),
toutes les statistiques qui en dépendent sont réapprises (paquet suivant).
Sortie : basket/nba/etude_role_minutes_suite_nba.json.

Usage : python basket/nba/etude_role_minutes_suite_nba.py [--juger]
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
import etude_joueurs_v2_nba as W  # noqa: E402
import etude_role_minutes_nba as R  # noqa: E402

PAQUET = 1151
DU, AU = '2026-12-29', '2027-04-15'
LANCER_LE = dt.date(2027, 4, 16)
MIN_ROLE = 100
SORTIE = os.path.join(ICI, 'etude_role_minutes_suite_nba.json')


def periode(M, C):
    """Lignes des matchs de saison régulière joués dans la période jugée."""
    return np.array([DU <= M[i]['jour'] <= AU and M[i].get('type', 'reguliere') == 'reguliere' for i in C['match']], dtype=bool)


def etude(juger, aujourdhui=None, journal=print):
    t0 = time.time()
    aujourdhui = aujourdhui or dt.date.today()
    if juger and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    m6, hausse, baisse = R.role(C, Z, M)
    jg = periode(M, C) & Z['ok']
    up = hausse >= R.SEUIL_ROLE
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'cas_a_ce_jour': {'juges': int(jg.sum()), 'role_hausse': int((jg & up).sum())}, 'juge': False}
    if juger:
        y = C['y'].astype(float)
        app = np.isin(C['saison'], R.APPRENDRE) & Z['ok']
        X0 = W.x_minutes(Z)
        X1 = np.column_stack([X0, m6, hausse, baisse])
        b0, b1 = W.moindres_carres(X0[app], y[app, 0]), W.moindres_carres(X1[app], y[app, 0])
        p0, p1 = np.maximum(0.0, X0 @ b0), np.maximum(0.0, X1 @ b1)
        gr = C['match']

        def g(ou):
            if ou.sum() <= 30:
                return None
            r = W.gain_eam(p0[ou], p1[ou], y[ou, 0], gr[ou])
            r['biais_tenant'] = round(float((p0[ou] - y[ou, 0]).mean()), 3)
            return r

        hj, tout = g(jg & up), g(jg)
        stats = {}
        for nom in ('rebonds', 'points'):
            s = W.IX[nom]
            A0, A1 = W.x_stat(Z, s, p0), W.x_stat(Z, s, p1)
            c0, c1 = W.moindres_carres(A0[app], y[app, s]), W.moindres_carres(A1[app], y[app, s])
            q0, q1 = np.maximum(0.0, A0 @ c0), np.maximum(0.0, A1 @ c1)
            ou = jg & up
            stats[nom] = W.gain_eam(q0[ou], q1[ou], y[ou, s], gr[ou]) if ou.sum() > 30 else None
        res.update(juge=True, juge_role_hausse=hj, juge_tout=tout, info_stats_role_hausse=stats,
                   retenu=bool(hj is not None and hj['n'] >= MIN_ROLE and hj['gain_pct'] >= R.GAIN_ROLE_PCT
                               and hj['z'] > R.Z_ROLE and tout is not None and tout['gain_pct'] >= 0.0))
        if res['retenu']:
            res['coefficients_minutes'] = [round(float(v), 6) for v in b1]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"suite 1150 : {res['cas_a_ce_jour']['role_hausse']} cas « rôle en hausse » à ce jour"
            + (f" · {'RETENU' if res.get('retenu') else 'non retenu'}" if juger else ' · jugement à partir du 16/04/2027'))
    return res


def main(argv=None):
    juger = '--juger' in (argv if argv is not None else sys.argv[1:])
    res = etude(juger)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
