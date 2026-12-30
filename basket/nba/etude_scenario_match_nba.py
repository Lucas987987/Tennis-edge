#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_scenario_match_nba.py — paquet 1197 (30/12/2026, Lucas : « on fait tout et prends le temps qu'il
faut »). Le SCÉNARIO DU MATCH dans les minutes des joueurs NBA. Étude sportive seulement.

LE CONSTAT. Les minutes du jour (1182) sont tirées de 10 scénarios R = minutes réelles / minutes attendues v2, appris
par tranche de minutes attendues seulement. Or un match plié change la forme de ces scénarios : les titulaires sortent
tôt (R bas), les remplaçants finissent le match (R haut). La valeur centrale v2 tient déjà compte de l'écart attendu
(913), pas la dispersion autour. De même, la part des joueurs entrés qui jouent moins de 10 minutes (1190) n'est
apprise que par tranche de minutes.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Cases : tranche de minutes attendues de 1182 (5) × écart attendu du modèle d'équipe en valeur absolue (913 ; moins de
4 points, 4 à 8, 8 et plus) = 15 cases. Tout le reste comme le site d'aujourd'hui :
  • scénarios R (10 déciles médians) appris PAR CASE sur l'apprentissage de 1168 (joueurs à 10 minutes ou plus) ;
    lois sachant les minutes de 1182 (fichier figé) ;
  • statistiques simples (points, 2 points, 3 points, rebonds, passes) comme 1185 et combinaisons (points + rebonds +
    passes, points + rebonds, points + passes, rebonds + passes) comme 1182 : recalage par seuil appris sur
    l'apprentissage, puis H, M, R ou MR choisi sur 2020-21 ;
  • correction « moins de 10 minutes » comme 1190 (q et g), apprise PAR CASE sur 2016-17 → 2019-20.
Tenant : la chaîne du site telle qu'elle est (1185 / 1182, puis 1190 par tranche, décision de Lucas comprise : les
critères que 1190 n'applique pas ne reçoivent pas de correction chez le tenant).
JUGEMENT 1 (2021-22 → 2025-26, tous les joueurs ENTRÉS, comme 1190) : RETENU-1 par critère si gain de log loss ≥ 0,002
ET z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point. Retenu : branché sur le site
pour ce critère à la place de la chaîne actuelle. JUGEMENT 2 : matchs de saison régulière du 30/12/2026 au 28/02/2027,
à partir du 01/03/2027 ; retiré s'il n'y passe pas. Double-double : non étudié ici.
Sortie : basket/nba/etude_scenario_match_nba.json.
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
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_minutes_dabord_nba as MD  # noqa: E402
import etude_minutes_dabord_simples_nba as MS  # noqa: E402
import etude_joueur_moins_10_min_nba as MM  # noqa: E402

PAQUET = 1197
ECARTS = (4.0, 8.0)
SIMPLES, COMBOS = MM.SIMPLES, MM.COMBOS
CRIT = SIMPLES + COMBOS
SORTIE = os.path.join(ICI, 'etude_scenario_match_nba.json')


def case(tr, ecart):
    return np.asarray(tr) * (len(ECARTS) + 1) + np.searchsorted(np.array(ECARTS), np.abs(np.asarray(ecart)), side='right')


def donnees():
    """D (comme 1182, plus 'ecart' et 'case'), bases, réels de tous les critères, lignes entrées, minutes réelles."""
    D, bases, reel_c, _ = MD.CB.donnees()
    D2 = A.preparer(['points'])
    Z, y = D2['Z'], D2['y']
    app = np.isin(D['sa'], T.APPRENDRE) & Z['ok']
    X0 = MD.W.x_minutes(Z)
    m0 = np.maximum(1.0, X0 @ MD.W.moindres_carres(X0[app], y[app, 0]))
    D['m0'], D['R'] = m0, np.clip(y[:, 0] / m0, 0.0, 3.0)
    D['tr'] = np.searchsorted(np.array(MD.TRANCHES_MIN), m0, side='right')
    D['y_all'], D['ecart'] = y, np.nan_to_num(Z['ecart'])
    D['case'] = case(D['tr'], D['ecart'])
    IX = MD.W.IX
    reel = {'points': y[:, IX['points']], 'deux_points': y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']],
            't3_reussis': y[:, IX['t3_reussis']], 'rebonds': y[:, IX['rebonds']], 'passes': y[:, IX['passes']]}
    reel.update({k: reel_c[k] for k in COMBOS})
    entre = Z['ok'] & (y[:, 0] > 0)
    return D, bases, reel, entre, y[:, 0]


def bruts(D, bases, L, S, idx, rows_all):
    """{critère: (N_site, n)} : P(≥ N) brut (moyenne des scénarios de la case de chaque ligne), sur rows_all."""
    n = len(D['dix'])
    B = {k: np.full((MM.N_SITE[k], n), 0.5) for k in CRIT}
    for i in range(0, len(rows_all), 30000):
        rows = rows_all[i:i + 30000]
        acc = {k: np.zeros((MM.N_SITE[k], len(rows))) for k in CRIT}
        Rs = np.array([S[t] for t in idx[rows]])
        for k_ in range(len(MD.QS)):
            P = MS.pmfs_simples(L, bases, rows, Rs[:, k_])
            Pc = MD.pmfs(L, bases, rows, Rs[:, k_])
            for k in SIMPLES:
                acc[k] += MD.CB.au_moins(MS.pmf_de(P, k), MM.N_SITE[k])
            for k in COMBOS:
                parts = MD.CB.COMBOS[k]
                Q = Pc[parts[0]]
                for p in parts[1:]:
                    Q = MD.CB.convoluer(Q, Pc[p])
                acc[k] += MD.CB.au_moins(Q, MM.N_SITE[k])
        for k in CRIT:
            B[k][:, rows] = np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6)
    return B


def centres(D):
    c = {k: D['centre'][k] for k in SIMPLES}
    c.update({k: sum(D['centre'][p] for p in MD.CB.COMBOS[k]) for k in COMBOS})
    return c


def q_g(D, reel, entre, mins, idx, ncases):
    app = np.isin(D['sa'], T.APPRENDRE) & entre
    q, g = [], {k: [] for k in CRIT}
    for t in range(ncases):
        m = app & (idx == t)
        q.append(round(float((mins[m] >= 10).mean()), 5) if m.any() else 1.0)
        b = m & (mins < 10)
        for k in CRIT:
            g[k].append([round(float((reel[k][b] >= N).mean()), 5) if b.any() else 0.0 for N in range(1, MM.N_SITE[k] + 1)])
    return q, g


def juger(D, reel, rows, P0, P1):
    """{critère: verdict} : P0 (tenant), P1 (candidat) = {critère: (N_site, lignes)}."""
    R = {}
    for k in CRIT:
        L0, L1, A0, A1, H = [], [], [], [], []
        for N in MM.SEUILS[k]:
            p0, p1 = np.clip(P0[k][N - 1], 1e-6, 1 - 1e-6), np.clip(P1[k][N - 1], 1e-6, 1 - 1e-6)
            h = (reel[k][rows] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
        gain, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][rows])
        Hc = np.concatenate(H)
        v = {'n': int(len(rows)), 'gain': round(float(gain), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc),
             'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc)}
        v['passe_1'] = bool(T.passe(v))
        R[k] = v
    return R


def tables_candidat(D, B, rows, site):
    """Tables du candidat sur ces lignes (recalage, H/M/R/MR, puis correction moins de 10 minutes par case)."""
    C = centres(D)
    out = {}
    for k in CRIT:
        out[k] = MM.melange_table(site['choix'][k], site['recalage'][k], [b[rows] for b in B[k]] if isinstance(B[k], list)
                                  else B[k][:, rows], C[k][rows], MM.N_SITE[k])
        q = np.array(site['q'])[D['case'][rows]]
        g = np.array(site['g'][k])[D['case'][rows]]
        out[k] = np.minimum.accumulate(q[None, :] * out[k] + (1 - q[None, :]) * g.T, axis=0)
    return out


def tables_tenant(D, bases, rows):
    """La chaîne du site : 1185 / 1182, puis 1190 (par tranche) sur les critères qu'il corrige."""
    Tb = MM.tables(D, bases, rows)
    X90 = json.load(open(MM.SORTIE, encoding='utf-8'))
    actifs = set(X90.get('retenus') or []) | set((X90.get('decision_lucas') or {}).get('criteres') or [])
    tr = D['tr'][rows]
    for k in CRIT:
        if k in actifs:
            q = np.array(X90['site']['q'])[tr]
            g = np.array(X90['site']['g'][k])[tr]
            Tb[k] = np.minimum.accumulate(q[None, :] * Tb[k] + (1 - q[None, :]) * g.T, axis=0)
    return Tb


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, entre, mins = donnees()
    L = json.load(open(MD.SORTIE, encoding='utf-8'))['site']['lois']
    nc = (len(MD.TRANCHES_MIN) + 1) * (len(ECARTS) + 1)
    ap = D['ap']
    S = [[float(np.quantile(D['R'][ap & (D['case'] == c)], q)) if (ap & (D['case'] == c)).sum() >= 200 else None
          for q in MD.QS] for c in range(nc)]
    for c in range(nc):                                   # case trop petite (< 200 lignes) : scénarios de sa tranche
        if S[c][0] is None:
            t = c // (len(ECARTS) + 1)
            S[c] = [float(np.quantile(D['R'][ap & (D['tr'] == t)], q)) for q in MD.QS]
    journal(f'1197 : scénarios par case prêts ({time.time() - t0:.0f} s)')
    B = bruts(D, bases, L, S, D['case'], np.flatnonzero(D['dix']))
    journal(f'1197 : lois calculées ({time.time() - t0:.0f} s)')
    rec = {}
    for k in CRIT:
        rec[k] = {}
        for N in range(1, MM.N_SITE[k] + 1):
            h = (reel[k][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    C = centres(D)
    ns, se = {k: MM.N_SITE[k] for k in CRIT}, {k: MM.SEUILS[k] for k in CRIT}
    Ch_hm = A.choisir(D, reel, C, PL, ns, se)
    Ch_r = RS.construire(D, reel, C, PL, ns, se)
    choix = {k: ({'famille': 'HM', **Ch_hm[k]} if min(Ch_hm[k]['selection_logloss'].values())
                 <= min(Ch_r[k]['selection_logloss'].values()) else {'famille': 'R', **Ch_r[k]}) for k in CRIT}
    q, g = q_g(D, reel, entre, mins, D['case'], nc)
    site = {'scenarios': S, 'ecarts': list(ECARTS), 'tranches_min': list(MD.TRANCHES_MIN), 'recalage': rec, 'choix': choix,
            'q': q, 'g': g}
    journal(f'1197 : candidat appris ({time.time() - t0:.0f} s)')
    rows = np.flatnonzero(np.isin(D['sa'], T.JUGER) & entre)
    B1 = bruts(D, bases, L, S, D['case'], rows)
    P1 = tables_candidat(D, B1, rows, site)
    P0 = tables_tenant(D, bases, rows)
    R1 = juger(D, reel, rows, P0, P1)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R1, 'retenus': [k for k, v in R1.items() if v['passe_1']], 'site': site,
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1197 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())
