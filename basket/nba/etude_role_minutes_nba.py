#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_role_minutes_nba.py — paquet 1150 (28/12/2026, Lucas : « Oui lance l'étude »). Quand le rôle d'un joueur
NBA change d'un coup (il passe de 15 à 28 minutes pendant plusieurs matchs), le modèle des minutes suit-il assez vite ?
Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le tenant : le modèle des minutes v2 (913), dont la forme récente tient en deux caractéristiques (les 3 derniers matchs
avec oubli, le dernier match). Idée : un changement de rôle se voit sur plusieurs matchs d'affilée, pas sur un seul.
Candidat = les 19 caractéristiques v2 des minutes, plus trois, calculées sur ses matchs de la SAISON EN COURS joués avant
le match :
  m6     = moyenne simple de ses minutes sur ses 6 derniers matchs (moins de 6 matchs : ceux joués ; aucun : recent3) ;
  hausse = max(0, plus petit total de minutes de ses 5 derniers matchs − sa moyenne de la saison) / 10 (0 si < 5 matchs) ;
  baisse = max(0, sa moyenne de la saison − plus grand total de minutes de ses 5 derniers matchs) / 10 (0 si < 5 matchs).
Même méthode (régression médiane) ; le tenant est réappris sur les MÊMES saisons pour une comparaison juste.
APPRENDRE sur 2016-17 → 2025-26 (2020-21 exclue) ; JUGER UNE SEULE FOIS sur la saison en cours 2026-27, sur toutes les
lignes exploitables jouées à ce jour.
Cas « rôle en hausse » : hausse ≥ 0,4 (ses 5 derniers matchs tous au moins 4 minutes au-dessus de sa moyenne).
RETENU si les deux :
  1. sur les cas « rôle en hausse » jugés (≥ 150 cas) : erreur absolue moyenne des minutes plus basse d'au moins 3 % ET
     z > 2 (grappes par match) ;
  2. sur toutes les minutes jugées : erreur absolue moyenne pas plus haute (gain ≥ 0 %).
Information (ne décide rien) : les cas « rôle en baisse » (baisse ≥ 0,4) ; le retard du tenant (biais) sur les cas
« rôle en hausse » des saisons d'apprentissage ; rebonds et points des cas « rôle en hausse » jugés, chaque statistique
réapprise avec les minutes du tenant puis avec celles du candidat.
Retenu : le modèle des minutes du site prend les trois caractéristiques (coefficients réappris sur 2016-17 → 2025-26),
toutes les statistiques qui en dépendent sont réapprises (paquet suivant).
Sortie : basket/nba/etude_role_minutes_nba.json.
"""
import collections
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

PAQUET = 1150
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025)
JUGER = 2026
SEUIL_ROLE = 0.4
MIN_ROLE, GAIN_ROLE_PCT, Z_ROLE = 150, 3.0, 2.0
COL_MIN = E.COL_STATS[0]
SORTIE = os.path.join(ICI, 'etude_role_minutes_nba.json')


def historiques(M):
    """{(indice du match, pid): liste des minutes de ses matchs exploitables de la saison, AVANT ce match (6 au plus)}."""
    H = {}
    vu = {}                                       # pid → (saison, deque des minutes)
    for i, m in enumerate(M):
        if not m.get('exploitable'):
            continue
        maj = []
        for code in (m['dom'], m['ext']):
            for j in m['joueurs'][code]:
                s, q = vu.get(j[0], (None, None))
                H[(i, j[0])] = list(q) if s == m['saison'] else []
                maj.append((j[0], float(j[COL_MIN])))
        for pid, mn in maj:
            s, q = vu.get(pid, (None, None))
            if s != m['saison']:
                q = collections.deque(maxlen=6)
                vu[pid] = (m['saison'], q)
            q.append(mn)
    return H


def role(C, Z, M):
    H = historiques(M)
    n = len(C['match'])
    m6, hausse, baisse = np.zeros(n), np.zeros(n), np.zeros(n)
    moy = Z['temoin'][:, 0]
    for r in range(n):
        h = H.get((int(C['match'][r]), C['pid'][r]), [])
        m6[r] = float(np.mean(h)) if h else Z['recent3'][r, 0]
        if len(h) >= 5:
            d5 = h[-5:]
            hausse[r] = max(0.0, min(d5) - moy[r]) / 10.0
            baisse[r] = max(0.0, moy[r] - max(d5)) / 10.0
    return m6, hausse, baisse


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    m6, hausse, baisse = role(C, Z, M)
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    jg = (sa == JUGER) & Z['ok']
    X0 = W.x_minutes(Z)
    X1 = np.column_stack([X0, m6, hausse, baisse])
    b0, b1 = W.moindres_carres(X0[app], y[app, 0]), W.moindres_carres(X1[app], y[app, 0])
    p0, p1 = np.maximum(0.0, X0 @ b0), np.maximum(0.0, X1 @ b1)
    gr = C['match']
    up, down = hausse >= SEUIL_ROLE, baisse >= SEUIL_ROLE

    def g(ou):
        if ou.sum() <= 30:
            return None
        r = W.gain_eam(p0[ou], p1[ou], y[ou, 0], gr[ou])
        r['biais_tenant'] = round(float((p0[ou] - y[ou, 0]).mean()), 3)    # < 0 : le tenant prévoit trop peu
        return r

    tout, hj = g(jg), g(jg & up)
    stats = {}
    for nom in ('rebonds', 'points'):
        s = W.IX[nom]
        A0, A1 = W.x_stat(Z, s, p0), W.x_stat(Z, s, p1)
        c0, c1 = W.moindres_carres(A0[app], y[app, s]), W.moindres_carres(A1[app], y[app, s])
        q0, q1 = np.maximum(0.0, A0 @ c0), np.maximum(0.0, A1 @ c1)
        ou = jg & up
        stats[nom] = W.gain_eam(q0[ou], q1[ou], y[ou, s], gr[ou]) if ou.sum() > 30 else None
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum()), 'role_hausse_juges': int((jg & up).sum()),
                   'role_baisse_juges': int((jg & down).sum()), 'role_hausse_apprentissage': int((app & up).sum())},
           'coefficients_nouveaux': {'m6': round(float(b1[-3]), 4), 'hausse': round(float(b1[-2]), 4),
                                     'baisse': round(float(b1[-1]), 4)},
           'juge_role_hausse': hj, 'juge_tout': tout,
           'info_role_baisse': g(jg & down), 'info_apprentissage_role_hausse': g(app & up),
           'info_stats_role_hausse': stats}
    res['retenu'] = bool(hj is not None and hj['n'] >= MIN_ROLE and hj['gain_pct'] >= GAIN_ROLE_PCT and hj['z'] > Z_ROLE
                         and tout['gain_pct'] >= 0.0)
    if res['retenu']:
        res['coefficients_minutes'] = [round(float(v), 6) for v in b1]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"rôle en hausse : jugé {hj and hj['n']} · EAM {hj and hj['eam_tenant']} → {hj and hj['eam_v2']} "
            f"({hj and hj['gain_pct']} %, z {hj and hj['z']}) · tout : {tout['gain_pct']:+.2f} % · "
            f"{'RETENU' if res['retenu'] else '—'}")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
