#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_absences_adverses_nba.py — paquet 1181 (29/12/2026, Lucas : « fais ça » : un pivot défensif absent ne
change pas la prévision des joueurs d'en face). Les absences de l'ADVERSAIRE dans la prévision des joueurs NBA.
Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Tenant : les modèles v2 (913) des minutes et des statistiques, réappris sur les mêmes saisons que le candidat.
Absences de l'adversaire : exactement les mesures de 913 pour une équipe, prises chez l'ADVERSAIRE du joueur (absents =
joueurs suivis de l'adversaire qui ne jouent pas ; part perdue = la part de chaque statistique de l'adversaire que
faisaient ses absents, équipe avec oubli).
Candidat, pour chaque statistique (points, rebonds, passes, tirs à 3 points réussis), deux termes en plus dans son modèle :
t × part perdue adverse des MINUTES (talent absent en général) et t × part perdue adverse d'une statistique défensive liée
— points : contres ; rebonds : rebonds ; passes : interceptions ; 3 points : interceptions (t = la valeur du tenant).
Minutes : un terme en plus, la part perdue adverse des minutes × l'écart attendu absolu / 10 (match plus déséquilibré).
APPRENDRE 2016-17 → 2022-23 (2020-21 exclue) ; JUGER UNE SEULE FOIS 2023-24 → 2025-26 (jamais jugé pour cette idée) ;
2026-27 en information. EAM, z par grappes (les joueurs d'un match). Cas « absence adverse » : au moins 15 % des minutes
de l'adversaire absentes.
RETENU (par statistique) si, sur les cas « absence adverse » jugés (≥ 300) : EAM plus basse d'au moins 1 % ET z > 2 ; ET sur
toutes les lignes jugées : gain ≥ 0 %. Retenu : branchement dans un paquet suivant (toute la chaîne des tables par joueur
1168-1179 dépend des valeurs centrales : réapprise et rejugée avec elles). Non retenu : rien ne change.
Sortie : basket/nba/etude_absences_adverses_nba.json.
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

PAQUET = 1181
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022)
JUGER = (2023, 2024, 2025)
INFO = (2026,)
STATS = ('points', 'rebonds', 'passes', 't3_reussis')
LIEE = {'points': 'contres', 'rebonds': 'rebonds', 'passes': 'interceptions', 't3_reussis': 'interceptions'}
SEUIL_CAS = 0.15
SORTIE = os.path.join(ICI, 'etude_absences_adverses_nba.json')


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    y = C['y'].astype(float)
    sa, gr, camp = C['saison'], C['match'], C['camp']
    # absences de l'adversaire : la part perdue de l'équipe adverse (identique pour tous ses joueurs du match)
    equipe = {}
    for r in np.flatnonzero(Z['ok']):
        equipe.setdefault((int(gr[r]), int(camp[r])), Z['part_perdue'][r])
    vide = np.zeros(Z['part_perdue'].shape[1])
    opp = np.array([equipe.get((int(gr[r]), 1 - int(camp[r])), vide) for r in range(len(gr))])
    trouve = np.array([(int(gr[r]), 1 - int(camp[r])) in equipe for r in range(len(gr))])
    app = np.isin(sa, APPRENDRE) & Z['ok'] & trouve
    jg = np.isin(sa, JUGER) & Z['ok'] & trouve
    inf = np.isin(sa, INFO) & Z['ok'] & trouve
    pm = opp[:, W.IX['minutes']]
    cas = pm >= SEUIL_CAS

    def juge(q0, q1, s, ou):
        return W.gain_eam(q0[ou], q1[ou], y[ou, s], gr[ou]) if ou.sum() > 30 else None

    X0 = W.x_minutes(Z)
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    X1 = np.column_stack([X0, pm * np.abs(Z['ecart']) / 10.0])
    p1 = np.maximum(0.0, X1 @ W.moindres_carres(X1[app], y[app, 0]))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum()), 'juges_absence_adverse': int((jg & cas).sum()),
                   'part_minutes_adverses_absentes_moyenne': round(float(pm[jg].mean()), 3)}, 'stats': {}}
    h, tout = juge(p0, p1, 0, jg & cas), juge(p0, p1, 0, jg)
    res['stats']['minutes'] = {'absence_adverse': h, 'tout': tout,
                               'retenu': bool(h and h['n'] >= 300 and h['gain_pct'] >= 1.0 and h['z'] > 2 and tout['gain_pct'] >= 0)}
    for nom in STATS:
        s = W.IX[nom]
        t = Z['tenant'][:, s]
        A0 = W.x_stat(Z, s, p0)
        q0 = np.maximum(0.0, A0 @ W.moindres_carres(A0[app], y[app, s]))
        A1 = np.column_stack([W.x_stat(Z, s, p1), t * pm, t * opp[:, W.IX[LIEE[nom]]]])
        c1 = W.moindres_carres(A1[app], y[app, s])
        q1 = np.maximum(0.0, A1 @ c1)
        h, tout, info = juge(q0, q1, s, jg & cas), juge(q0, q1, s, jg), juge(q0, q1, s, inf & cas)
        res['stats'][nom] = {'absence_adverse': h, 'tout': tout, 'info_2026_27_absence_adverse': info,
                             'coefficients_termes': [round(float(v), 4) for v in c1[-2:]],
                             'retenu': bool(h and h['n'] >= 300 and h['gain_pct'] >= 1.0 and h['z'] > 2 and tout['gain_pct'] >= 0)}
    res['retenus'] = [k for k, v in res['stats'].items() if v['retenu']]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1181 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
