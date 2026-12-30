#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_minutes_dabord_simples_nba.py — paquet 1185 (29/12/2026, après 1182 et 1184). « Minutes d'abord » pour les
statistiques SIMPLES NBA de la fiche. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Lignes, découpage, seuils, tenant (table commune) : ceux de 1168. Scénarios de minutes, lois sachant les minutes (μ
figés 1168 / 1170, dispersions r_cond) : exactement ceux de 1182 (fichier figé). Critères : points (2·X2 + 3·X3 + XL), tirs
à 2 points, tirs à 3 points, rebonds, passes. Recalage par seuil (logistique, apprentissage), puis H, M, R ou MR, un seul
choisi sur 2020-21.
JUGEMENT 1 (2021-22 → 2025-26) : RETENU-1 si gain ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du tenant de plus
d'un point ; ne remplace la version branchée (1169, 1171, 1174) que si son gain dépasse le sien. JUGEMENT 2 : matchs du
30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins 3 000 lignes) ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_minutes_dabord_simples_nba.json.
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
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_minutes_dabord_nba as MD  # noqa: E402

PAQUET = 1185
CRIT = ('points', 'deux_points', 't3_reussis', 'rebonds', 'passes')
CLE_P = {'points': 'points', 'deux_points': 'deux_points', 't3_reussis': 't3_reussis', 'rebonds': 'rebonds', 'passes': 'passes'}
SORTIE = os.path.join(ICI, 'etude_minutes_dabord_simples_nba.json')


def pmf_de(P, k):
    return P['points'] if k == 'points' else P[k]


def pmfs_simples(L, bases, rows, Rk):
    mu = {c: L[c]['c'] * np.maximum(bases[c][rows], 1e-6) ** L[c]['e'] * Rk for c in MD.COMPOS}
    P = {'points': MD.CB.pmf_points(mu['deux_points'], L['deux_points']['r'], mu['t3_reussis'], L['t3_reussis']['r'],
                                    mu['lf_reussis'], L['lf_reussis']['r'])}
    for c, K in (('deux_points', 30), ('t3_reussis', 16), ('rebonds', 32), ('passes', 26)):
        P[c] = MD.PC.pmf_nb(mu[c], L[c]['r'], K)
    return P


def etude(journal=print):
    t0 = time.time()
    D, bases, reel_c, centre_c = MD.donnees()
    S82 = json.load(open(MD.SORTIE, encoding='utf-8'))['site']
    S, L = S82['scenarios'], S82['lois']
    y = D['y_all']
    IX = MD.W.IX
    reel = {'points': y[:, IX['points']], 'deux_points': y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']],
            't3_reussis': y[:, IX['t3_reussis']], 'rebonds': y[:, IX['rebonds']], 'passes': y[:, IX['passes']]}
    centre = {k: D['centre'][k] for k in CRIT}
    rows_all = np.flatnonzero(D['dix'])
    n = len(D['dix'])
    B = {k: np.full((T.N_SITE[k], n), 0.5) for k in CRIT}
    for i in range(0, len(rows_all), 40000):
        rows = rows_all[i:i + 40000]
        acc = {k: np.zeros((T.N_SITE[k], len(rows))) for k in CRIT}
        Rs = np.array([S[t] for t in D['tr'][rows]])
        for k_ in range(len(MD.QS)):
            P = pmfs_simples(L, bases, rows, Rs[:, k_])
            for k in CRIT:
                acc[k] += MD.CB.au_moins(pmf_de(P, k), T.N_SITE[k])
        for k in CRIT:
            B[k][:, rows] = np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6)
    ap = D['ap']
    rec = {}
    for k in CRIT:
        rec[k] = {}
        for N in range(1, T.N_SITE[k] + 1):
            h = (reel[k][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    ns, se = {k: T.N_SITE[k] for k in CRIT}, {k: T.SEUILS[k] for k in CRIT}
    Ch_hm = A.choisir(D, reel, centre, PL, ns, se)
    Ch_r = RS.construire(D, reel, centre, PL, ns, se)
    jg = np.isin(D['sa'], T.JUGER)
    avant = {'points': json.load(open(os.path.join(ICI, 'etude_points_composes_nba.json')))['jugement_1']['points']['gain'],
             't3_reussis': json.load(open(RS.SORTIE))['jugement_1']['N']['t3_reussis']['gain']}
    J69 = json.load(open(os.path.join(ICI, 'etude_seuils_joueur_nba.json')))['jugement_1']
    for k in ('deux_points', 'rebonds', 'passes'):
        avant[k] = J69[k]['gain']
    R1, choix = {}, {}
    for k in CRIT:
        hm = min(Ch_hm[k]['selection_logloss'].values()) <= min(Ch_r[k]['selection_logloss'].values())
        choix[k] = {'famille': 'HM', **Ch_hm[k]} if hm else {'famille': 'R', **Ch_r[k]}
        v = (A.juger(D, {k: reel[k]}, {k: centre[k]}, PL, {k: Ch_hm[k]}, jg, {k: se[k]}) if hm else
             RS.juger(D, {k: reel[k]}, {k: centre[k]}, PL, {k: Ch_r[k]}, jg, {k: se[k]}))[k]
        v['famille'] = choix[k]['famille']
        v['passe_1'] = T.passe(v)
        v['gain_branche_avant'] = avant[k]
        v['branche'] = bool(v['passe_1'] and v['gain'] > avant[k])
        R1[k] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R1, 'branches': [k for k, v in R1.items() if v['branche']],
           'site': {'recalage': rec, 'choix': choix}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1185 : branchés {res['branches'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None, chemin_suite=None):
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return None
    br = list(X.get('branches') or [])
    try:
        with open(chemin_suite or SORTIE.replace('.json', '_suite.json'), encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            br = [k for k in br if k in (Sx.get('retenus') or [])]
    except (OSError, ValueError):
        pass
    return dict(X['site'], branches=br) if br else None


def site_joueur(S85, S82, bases1, centres1, m0):
    """{clé de la fiche: [P(≥1), …]} des critères branchés (même calcul que l'étude)."""
    import etude_seuils_joueur_nba as ES
    b = {k: np.array([float(v)]) for k, v in bases1.items()}
    t = int(np.searchsorted(np.array(S82['tranches_min']), float(m0), side='right'))
    acc = {k: np.zeros(T.N_SITE[k]) for k in S85['branches']}
    for Rk in S82['scenarios'][t]:
        P = pmfs_simples(S82['lois'], b, np.array([0]), np.array([Rk]))
        for k in acc:
            acc[k] += MD.CB.au_moins(pmf_de(P, k), T.N_SITE[k])[:, 0]
    n = len(S82['scenarios'][t])
    out = {}
    for k, a in acc.items():
        Bk = np.clip(a / n, 1e-6, 1 - 1e-6)
        rec, C = S85['recalage'][k], S85['choix'][k]
        pls = [float(T.recaler(np.array([Bk[N - 1]]), *rec[str(N)])[0]) if str(N) in rec else float(Bk[N - 1])
               for N in range(1, T.N_SITE[k] + 1)]
        c = float(centres1[k])
        if C['famille'] == 'R':
            out[T.CLE_SITE[k]] = RS.table_site(C, pls, c)
            continue
        q = int(np.searchsorted(np.array(C['bornes']), c, side='right'))
        L, prec = [], 1.0
        for N, pl in enumerate(pls, 1):
            pl = min(max(pl, 1e-6), 1 - 1e-6)
            pt = min(max(C['taux'][N - 1][q], 1e-6), 1 - 1e-6)
            if C['choix'] == 'H':
                p = pl if C['H'].get(str(N)) else pt
            else:
                abc = C['M'].get(str(N))
                p = float(ES.melanger(np.array([pl]), np.array([pt]), abc)[0]) if abc else pl
            prec = min(prec, p)
            L.append(round(prec, 4))
        out[T.CLE_SITE[k]] = L
    return out


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : modèle figé, matchs de saison régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < dt.date(2027, 3, 1):
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    D, bases, _, _ = MD.donnees()
    sel = A.selection_suite(D)
    if not juger_:
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': int((sel & D['dix']).sum())}
    X = json.load(open(SORTIE, encoding='utf-8'))
    S82 = json.load(open(MD.SORTIE, encoding='utf-8'))['site']
    y, IX = D['y_all'], MD.W.IX
    reel = {'points': y[:, IX['points']], 'deux_points': y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']],
            't3_reussis': y[:, IX['t3_reussis']], 'rebonds': y[:, IX['rebonds']], 'passes': y[:, IX['passes']]}
    rows = np.flatnonzero(sel & D['dix'])
    n = len(D['dix'])
    B = {k: np.full((T.N_SITE[k], n), 0.5) for k in CRIT}
    acc = {k: np.zeros((T.N_SITE[k], len(rows))) for k in CRIT}
    Rs = np.array([S82['scenarios'][t] for t in D['tr'][rows]])
    for k_ in range(len(MD.QS)):
        P = pmfs_simples(S82['lois'], bases, rows, Rs[:, k_])
        for k in CRIT:
            acc[k] += MD.CB.au_moins(pmf_de(P, k), T.N_SITE[k])
    for k in CRIT:
        B[k][:, rows] = np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6)
    rec = X['site']['recalage']
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    R = {}
    for k in CRIT:
        C = X['site']['choix'][k]
        f = A.juger if C['famille'] == 'HM' else RS.juger
        v = f(D, {k: reel[k]}, {k: D['centre'][k]}, PL, {k: C}, sel, {k: T.SEUILS[k]})[k]
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and k in X['branches'])
        R[k] = v
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v['retenu']]}
    journal(f"1185 jugement 2 : retenus {res['retenus'] or 'aucun'}")
    return res


if '--juger-suite' in sys.argv[1:] and __name__ == '__main__':
    _r = etude_suite(True)
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
    sys.exit(0)
