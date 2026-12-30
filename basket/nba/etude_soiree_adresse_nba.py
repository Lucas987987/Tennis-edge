#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_soiree_adresse_nba.py — paquet 1188 (30/12/2026, Lucas : « lance tous les points »). La « soirée
d'adresse » : un joueur chaud l'est souvent à 2 points ET à 3 points le même soir. « Minutes d'abord » (1182, 1185)
suppose ses tirs réussis indépendants une fois les minutes connues. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Lignes, découpage, seuils, tenant (table commune), scénarios de minutes : ceux de 1182 / 1185.
Facteur d'adresse du soir F, commun aux tirs à 2 et à 3 points réussis (pas aux lancers) : log F ~ N(−τ²/2, τ²), 5 nœuds
de Gauss-Hermite, indépendant des minutes. τ² mesuré sur l'apprentissage SANS regarder la cible : covariance des écarts
relatifs (réussis − attendus) / attendus des tirs à 2 et à 3 points, les attendus étant les tirs TENTÉS du match × l'adresse
du joueur avant le match (1168), pondérée par les attendus. Dispersions sachant minutes et adresse : r2, r3 réappris sur
l'apprentissage avec le mélange sur F (vraisemblance, grille de 1167) ; les autres lois de 1182 inchangées.
Candidats (recalage par seuil, puis H, M, R ou MR choisi sur 2020-21, comme 1185) : points (2·X2 + 3·X3 + XL) ;
points + rebonds + passes, points + rebonds, points + passes (convolution sachant minutes ET adresse).
JUGEMENT 1 (2021-22 → 2025-26) : RETENU-1 si gain ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du tenant de plus
d'un point ; ne remplace la version branchée (1185 pour les points, 1182 pour les combinaisons) que si son gain dépasse
le sien. JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins 3 000 lignes) ; retiré s'il n'y
passe pas.
Sortie : basket/nba/etude_soiree_adresse_nba.json.
"""
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_minutes_dabord_nba as MD  # noqa: E402

PAQUET = 1188
CRIT = ('points', 'pts_reb_pas', 'pts_reb', 'pts_pas')
_ZF = (-2.856970013872806, -1.355626179974266, 0.0, 1.355626179974266, 2.856970013872806)
_WF = (0.011257411327720691, 0.22207592200561266, 0.5333333333333333, 0.22207592200561266, 0.011257411327720691)
N_SITE = {'points': T.N_SITE['points'], 'pts_reb_pas': MD.CB.N_SITE['pts_reb_pas'], 'pts_reb': MD.CB.N_SITE['pts_reb'],
          'pts_pas': MD.CB.N_SITE['pts_pas']}
SEUILS = {'points': T.SEUILS['points'], 'pts_reb_pas': MD.CB.SEUILS['pts_reb_pas'], 'pts_reb': MD.CB.SEUILS['pts_reb'],
          'pts_pas': MD.CB.SEUILS['pts_pas']}
SORTIE = os.path.join(ICI, 'etude_soiree_adresse_nba.json')


def facteurs(tau):
    return [(math.exp(tau * z - tau * tau / 2), w) for z, w in zip(_ZF, _WF)]


def r_melange(y, mu, Fs):
    yi = np.minimum(np.maximum(y, 0), 80).astype(int)
    lg1 = np.array([math.lgamma(v + 1) for v in range(81)])[yi]
    best = None
    for r in MD.GR_R:
        lgr = np.array([math.lgamma(v + r) for v in range(81)])[yi] - math.lgamma(r)
        lik = np.zeros(len(y))
        for f, w in Fs:
            m = np.maximum(mu * f, 1e-6)
            lik += w * np.exp(lgr - lg1 + r * np.log(r / (r + m)) + yi * np.log(m / (r + m)))
        ll = float(np.mean(np.log(np.maximum(lik, 1e-300))))
        if best is None or ll > best[0]:
            best = (ll, r)
    return best[1]


def donnees():
    D, bases, reel, centre = MD.donnees()
    y, IX = D['y_all'], MD.W.IX
    D2 = A.preparer(['points'])
    ap = D['ap']
    m2, t2 = y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']], y[:, IX['tirs_tentes']] - y[:, IX['t3_tentes']]
    m3, t3 = y[:, IX['t3_reussis']], y[:, IX['t3_tentes']]
    y2 = y.copy()
    y2[:, IX['tirs_reussis']], y2[:, IX['tirs_tentes']] = m2, t2
    a3, _ = T.adresses(D2['C'], D2['Z'], y, IX['t3_reussis'], IX['t3_tentes'], T.K['t3'], ap)
    a2, _ = T.adresses(D2['C'], D2['Z'], y2, IX['tirs_reussis'], IX['tirs_tentes'], T.K['deux'], ap)
    e2, e3 = t2 * a2, t3 * a3
    m = ap & (e2 > 0.5) & (e3 > 0.5)
    tau2 = float(np.sum((m2[m] - e2[m]) * (m3[m] - e3[m])) / np.sum(e2[m] * e3[m]))
    reel['points'] = y[:, IX['points']]
    centre['points'] = D['centre']['points']
    return D, bases, reel, centre, max(tau2, 0.0)


def pmfs(L, bases, rows, Rk, Fk):
    mu = {c: L[c]['c'] * np.maximum(bases[c][rows], 1e-6) ** L[c]['e'] * Rk for c in MD.COMPOS}
    mu['deux_points'] = mu['deux_points'] * Fk
    mu['t3_reussis'] = mu['t3_reussis'] * Fk
    P = {'points': MD.CB.pmf_points(mu['deux_points'], L['deux_points']['r'], mu['t3_reussis'], L['t3_reussis']['r'],
                                    mu['lf_reussis'], L['lf_reussis']['r'])}
    for c in ('rebonds', 'passes'):
        P[c] = MD.PC.pmf_nb(mu[c], L[c]['r'], MD.CB.KM[c])
    return P


def bruts(D, bases, L, S, Fs, rows_all=None):
    rows_all = np.flatnonzero(D['dix']) if rows_all is None else rows_all
    n = len(D['dix'])
    out = {k: np.full((N_SITE[k], n), 0.5) for k in CRIT}
    for i in range(0, len(rows_all), 30000):
        rows = rows_all[i:i + 30000]
        acc = {k: np.zeros((N_SITE[k], len(rows))) for k in CRIT}
        Rs = np.array([S[t] for t in D['tr'][rows]])
        for k_ in range(len(MD.QS)):
            for f, w in Fs:
                P = pmfs(L, bases, rows, Rs[:, k_], f)
                for k in CRIT:
                    parts = ('points',) if k == 'points' else MD.CB.COMBOS[k]
                    Q = P[parts[0]]
                    for p in parts[1:]:
                        Q = MD.CB.convoluer(Q, P[p])
                    acc[k] += w * MD.CB.au_moins(Q, N_SITE[k])
        for k in CRIT:
            out[k][:, rows] = np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6)
    return out


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, centre, tau2 = donnees()
    tau = math.sqrt(tau2)
    Fs = facteurs(tau)
    S82 = json.load(open(MD.SORTIE, encoding='utf-8'))['site']
    L = {c: dict(v) for c, v in S82['lois'].items()}
    ap = D['ap']
    y, IX = D['y_all'], MD.W.IX
    reel_c = {'deux_points': y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']], 't3_reussis': y[:, IX['t3_reussis']]}
    for c in ('deux_points', 't3_reussis'):
        mu = L[c]['c'] * np.maximum(bases[c], 1e-6) ** L[c]['e'] * D['R']
        L[c]['r'] = r_melange(reel_c[c][ap], mu[ap], Fs)
    journal(f'1188 : τ = {tau:.3f} · r2 {L["deux_points"]["r"]} · r3 {L["t3_reussis"]["r"]}')
    B = bruts(D, bases, L, S82['scenarios'], Fs)
    rec = {}
    for k in CRIT:
        rec[k] = {}
        for N in range(1, N_SITE[k] + 1):
            h = (reel[k][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    rl, cl = {k: reel[k] for k in CRIT}, {k: centre[k] for k in CRIT}
    Ch_hm = A.choisir(D, rl, cl, PL, N_SITE, SEUILS)
    Ch_r = RS.construire(D, rl, cl, PL, N_SITE, SEUILS)
    jg = np.isin(D['sa'], T.JUGER)
    avant = {'points': json.load(open(os.path.join(ICI, 'etude_minutes_dabord_simples_nba.json')))['jugement_1']['points']['gain']}
    J82 = json.load(open(MD.SORTIE, encoding='utf-8'))['jugement_1']['combinaisons']
    for k in ('pts_reb_pas', 'pts_reb', 'pts_pas'):
        avant[k] = J82[k]['gain']
    R1, choix = {}, {}
    for k in CRIT:
        hm = min(Ch_hm[k]['selection_logloss'].values()) <= min(Ch_r[k]['selection_logloss'].values())
        choix[k] = {'famille': 'HM', **Ch_hm[k]} if hm else {'famille': 'R', **Ch_r[k]}
        v = (A.juger(D, {k: rl[k]}, {k: cl[k]}, PL, {k: Ch_hm[k]}, jg, {k: SEUILS[k]}) if hm else
             RS.juger(D, {k: rl[k]}, {k: cl[k]}, PL, {k: Ch_r[k]}, jg, {k: SEUILS[k]}))[k]
        v['famille'] = choix[k]['famille']
        v['passe_1'] = T.passe(v)
        v['gain_branche_avant'] = avant[k]
        v['branche'] = bool(v['passe_1'] and v['gain'] > avant[k])
        R1[k] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'tau': round(tau, 4),
           'jugement_1': R1, 'branches': [k for k, v in R1.items() if v['branche']],
           'site': {'tau': round(tau, 5), 'lois': L, 'recalage': rec, 'choix': choix}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1188 : branchés {res['branches'] or 'aucun'} · {res['temps_s']} s")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())
