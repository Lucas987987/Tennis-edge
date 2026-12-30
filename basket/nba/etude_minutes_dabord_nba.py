#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_minutes_dabord_nba.py — paquet 1182 (29/12/2026, Lucas : « fais les 3 »). « Minutes d'abord » : les
statistiques d'un joueur montent et baissent ensemble avec ses minutes du jour ; les combinaisons et le double-double
supposaient jusqu'ici ses statistiques indépendantes. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Lignes, découpage, seuils, tenants : ceux de 1177 (combinaisons) et de 1172 (double-double, triple-double).
Minutes du jour : R = minutes réelles / minutes attendues (v2, réappris sur l'apprentissage), loi apprise sur
l'apprentissage par tranche de minutes attendues (< 15, 15-22, 22-28, 28-33, ≥ 33) : 10 scénarios (déciles médians, 5 %,
15 % … 95 %), même poids.
Loi d'une statistique SACHANT les minutes : binomiale négative de moyenne μ × R (μ = loi figée du joueur, 1168 / 1170,
sans recalage) et de dispersion r_cond apprise sur l'apprentissage (vraisemblance avec les minutes réelles, grille de 1167).
Sachant les minutes, les statistiques sont indépendantes ; la loi d'une combinaison = moyenne sur les 10 scénarios de la
convolution (points = 2·X2 + 3·X3 + XL, comme 1171). Double-double / triple-double : dans chaque scénario, P(catégorie ≥ 10)
pour points, rebonds, passes, interceptions, contres, puis P(au moins 2 / 3 sur 5), moyenne des scénarios.
Combinaisons : recalage par seuil (logistique, apprentissage), puis quatre façons de mêler à la table commune — H et M
(1169), R et MR (1174) — dont une seule, choisie sur 2020-21 (log loss sur les seuils jugés). Double-double /
triple-double : logistique(a · logit(p) + b), a et b sur l'apprentissage.
JUGEMENT 1 (2021-22 → 2025-26) : combinaisons — RETENU-1 si gain ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du
tenant de plus d'un point ; une combinaison déjà branchée (1177 / 1178) n'est remplacée que si le gain dépasse le sien.
Double-double / triple-double — critères de 1172 (gain > 0, z > 3, calibré à 3 points, pas pire que le tenant + 1).
Branché si RETENU-1 ; JUGEMENT 2 (30/12/2026 → 28/02/2027, à partir du 01/03/2027, au moins 3 000 lignes) ; retiré s'il n'y
passe pas.
Sortie : basket/nba/etude_minutes_dabord_nba.json.

Usage : python basket/nba/etude_minutes_dabord_nba.py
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
import etude_nba as E  # noqa: E402
import etude_joueurs_v2_nba as W  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_points_composes_nba as PC  # noqa: E402
import etude_combinaisons_joueur_nba as CB  # noqa: E402
import etude_doubles_joueur_nba as DD  # noqa: E402
import etude_tables_dd_nba as G8  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402

PAQUET = 1182
TRANCHES_MIN = (15, 22, 28, 33)
QS = [0.05 + 0.1 * i for i in range(10)]
COMPOS = ('deux_points', 't3_reussis', 'lf_reussis', 'rebonds', 'passes', 'contres', 'interceptions')
COMBOS = ('pts_reb_pas', 'pts_reb', 'pts_pas', 'reb_pas')
GR_R = (1, 1.5, 2, 3, 4, 6, 9, 15, 30, 100)
SORTIE = os.path.join(ICI, 'etude_minutes_dabord_nba.json')
LANCER_LE = dt.date(2027, 3, 1)


def r_cond(y, mu):
    yi = np.minimum(np.maximum(y, 0), 80).astype(int)
    lg1 = np.array([math.lgamma(v + 1) for v in range(81)])[yi]
    best = None
    for r in GR_R:
        lgr = np.array([math.lgamma(v + r) for v in range(81)])[yi] - math.lgamma(r)
        m = np.maximum(mu, 1e-6)
        ll = float(np.mean(lgr - lg1 + r * np.log(r / (r + m)) + yi * np.log(m / (r + m))))
        if best is None or ll > best[0]:
            best = (ll, r)
    return best[1]


def donnees():
    D, bases, reel, centre = CB.donnees()
    D2 = A.preparer(['points'])
    Z, y = D2['Z'], D2['y']
    app = np.isin(D['sa'], T.APPRENDRE) & Z['ok']
    X0 = W.x_minutes(Z)
    m0 = np.maximum(1.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    D['m0'] = m0
    D['R'] = np.clip(y[:, 0] / m0, 0.0, 3.0)
    D['tr'] = np.searchsorted(np.array(TRANCHES_MIN), m0, side='right')
    D['y_all'] = y
    return D, bases, reel, centre


def scenarios(D):
    ap = D['ap']
    return [[float(np.quantile(D['R'][ap & (D['tr'] == t)], q)) for q in QS] for t in range(len(TRANCHES_MIN) + 1)]


def lois_cond(D, bases):
    """{composante: (c, e, r_cond)} — μ figé (1168 / 1170) et dispersion sachant les minutes."""
    Lo = CB.lois()
    y, ap = D['y_all'], D['ap']
    reel = {'deux_points': y[:, W.IX['tirs_reussis']] - y[:, W.IX['t3_reussis']], 't3_reussis': y[:, W.IX['t3_reussis']],
            'lf_reussis': y[:, W.IX['lf_reussis']], 'rebonds': y[:, W.IX['rebonds']], 'passes': y[:, W.IX['passes']],
            'contres': y[:, W.IX['contres']], 'interceptions': y[:, W.IX['interceptions']]}
    out = {}
    for c in COMPOS:
        F = Lo[c]
        mu = F['c'] * np.maximum(bases[c], 1e-6) ** F['e']
        out[c] = {'c': F['c'], 'e': F['e'], 'r': r_cond(reel[c][ap], (mu * D['R'])[ap])}
    return out


def pmfs(L, bases, rows, Rk):
    mu = {c: L[c]['c'] * np.maximum(bases[c][rows], 1e-6) ** L[c]['e'] * Rk for c in COMPOS}
    P = {'points': CB.pmf_points(mu['deux_points'], L['deux_points']['r'], mu['t3_reussis'], L['t3_reussis']['r'],
                                 mu['lf_reussis'], L['lf_reussis']['r'])}
    for c, K in CB.KM.items():
        P[c] = PC.pmf_nb(mu[c], L[c]['r'], K)
    return P


def bruts(D, bases, L, S):
    """P(combinaison ≥ N) et P(catégorie ≥ 10) moyennés sur les scénarios, pour les lignes d'au moins 10 minutes."""
    rows_all = np.flatnonzero(D['dix'])
    n = len(D['dix'])
    out = {k: np.full((CB.N_SITE[k], n), 0.5) for k in COMBOS}
    pdd = {'dd': np.full(n, 0.5), 'td': np.full(n, 0.05)}
    for i in range(0, len(rows_all), 30000):
        rows = rows_all[i:i + 30000]
        acc = {k: np.zeros((CB.N_SITE[k], len(rows))) for k in COMBOS}
        add = {'dd': np.zeros(len(rows)), 'td': np.zeros(len(rows))}
        Rs = np.array([S[t] for t in D['tr'][rows]])           # (lignes, 10)
        for k_ in range(len(QS)):
            P = pmfs(L, bases, rows, Rs[:, k_])
            for k in COMBOS:
                parts = CB.COMBOS[k]
                Q = P[parts[0]]
                for p in parts[1:]:
                    Q = CB.convoluer(Q, P[p])
                acc[k] += CB.au_moins(Q, CB.N_SITE[k])
            q10 = np.column_stack([CB.au_moins(P[c], 10)[9] if P[c].shape[1] >= 10 else np.full(len(rows), 1e-6) for c in W.CAT_DD])
            add['dd'] += G8.au_moins_k(q10, 2)
            add['td'] += G8.au_moins_k(q10, 3)
        for k in COMBOS:
            out[k][:, rows] = np.clip(acc[k] / len(QS), 1e-6, 1 - 1e-6)
        for q in add:
            pdd[q][rows] = np.clip(add[q] / len(QS), 1e-6, 1 - 1e-6)
    return out, pdd


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, centre = donnees()
    S = scenarios(D)
    L = lois_cond(D, bases)
    journal(f'1182 : scénarios et lois prêts · r sachant les minutes {dict((c, L[c]["r"]) for c in COMPOS)}')
    B, pdd = bruts(D, bases, L, S)
    journal(f'1182 : lois calculées en {time.time() - t0:.0f} s')
    ap = D['ap']
    rec = {}
    for k in COMBOS:
        rec[k] = {}
        for N in range(1, CB.N_SITE[k] + 1):
            h = (reel[k][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    rl, cl = {k: reel[k] for k in COMBOS}, {k: centre[k] for k in COMBOS}
    ns, se = {k: CB.N_SITE[k] for k in COMBOS}, {k: CB.SEUILS[k] for k in COMBOS}
    Ch_hm = A.choisir(D, rl, cl, PL, ns, se)
    Ch_r = RS.construire(D, rl, cl, PL, ns, se)
    choix = {k: ('HM' if min(Ch_hm[k]['selection_logloss'].values()) <= min(Ch_r[k]['selection_logloss'].values()) else 'R')
             for k in COMBOS}
    jg = np.isin(D['sa'], T.JUGER)
    R1 = {}
    for k in COMBOS:
        if choix[k] == 'HM':
            R1[k] = A.juger(D, {k: rl[k]}, {k: cl[k]}, PL, {k: Ch_hm[k]}, jg, {k: se[k]})[k]
        else:
            R1[k] = RS.juger(D, {k: rl[k]}, {k: cl[k]}, PL, {k: Ch_r[k]}, jg, {k: se[k]})[k]
    deja = {}
    for f_, cles in ((CB.SORTIE, ('pts_reb', 'reb_pas')), (os.path.join(ICI, 'etude_combinaisons_recalage_nba.json'), ('pts_reb_pas',))):
        J = json.load(open(f_, encoding='utf-8'))['jugement_1']
        for c in cles:
            deja[c] = J[c]['gain']
    for k, v in R1.items():
        v['famille'] = choix[k]
        v['passe_1'] = T.passe(v)
        v['gain_branche_avant'] = deja.get(k)
        v['branche'] = bool(v['passe_1'] and (k not in deja or v['gain'] > deja[k]))
    # double-double / triple-double
    Dd = DD.donnees()
    Rdd = {}
    ab = {}
    for quoi, kk in (('dd', 2), ('td', 3)):
        X = np.column_stack([G8.logit(pdd[quoi]), np.ones(len(pdd[quoi]))])
        w = W.regression_logistique(X[ap], Dd['yy'][quoi][ap])
        ab[quoi] = [round(float(v), 6) for v in w]
        p1 = E.sig(X @ np.array(ab[quoi]))
        p0 = DD.proba(Dd['q_tenant'], kk, Dd['ab_918'][quoi])
        m = jg & D['dix']
        dlt = E.log_loss(p0[m], Dd['yy'][quoi][m]) - E.log_loss(p1[m], Dd['yy'][quoi][m])
        g, _, z = E.gain_grappes(dlt, D['C']['match'][m])
        v = {'n': int(m.sum()), 'gain': round(float(g), 6), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(p0[m], Dd['yy'][quoi][m]), 'pire_tranche_candidat': T.calibration(p1[m], Dd['yy'][quoi][m])}
        v['passe_1'] = DD.passe(v)
        Rdd[quoi] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {'combinaisons': R1, 'doubles': Rdd},
           'branches': [k for k, v in R1.items() if v['branche']] + [k for k, v in Rdd.items() if v['passe_1']],
           'site': {'scenarios': S, 'tranches_min': TRANCHES_MIN, 'lois': L, 'recalage': rec,
                    'choix': {k: ({'famille': 'HM', **Ch_hm[k]} if choix[k] == 'HM' else {'famille': 'R', **Ch_r[k]}) for k in COMBOS},
                    'a_b': ab}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1182 : branchés {res['branches'] or 'aucun'} · {res['temps_s']} s")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())


# ------------------------------------------------------------------------------------------------ pour le site
def actifs(chemin=None, chemin_suite=None):
    """Le fichier figé si quelque chose est branché (et pas retiré par le jugement 2), sinon None."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return None
    br = list(X.get('branches') or [])
    try:
        with open(chemin_suite or SORTIE.replace('.json', '_suite.json'), encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            br = [k for k in br if k in (S.get('retenus') or [])]
    except (OSError, ValueError):
        pass
    if not br:
        return None
    return dict(X['site'], branches=br)


def site_joueur(Si, bases1, centres1, m0):
    """({combinaison: [P(≥1), …]}, {'dd': p}) d'un joueur : même calcul que l'étude, pour une ligne."""
    import etude_seuils_joueur_nba as ES
    b = {k: np.array([float(v)]) for k, v in bases1.items()}
    t = int(np.searchsorted(np.array(Si['tranches_min']), float(m0), side='right'))
    acc = {k: np.zeros(CB.N_SITE[k]) for k in COMBOS if k in Si['branches']}
    pdd = 0.0
    for Rk in Si['scenarios'][t]:
        P = pmfs(Si['lois'], b, np.array([0]), np.array([Rk]))
        for k in acc:
            parts = CB.COMBOS[k]
            Q = P[parts[0]]
            for p in parts[1:]:
                Q = CB.convoluer(Q, P[p])
            acc[k] += CB.au_moins(Q, CB.N_SITE[k])[:, 0]
        q10 = np.column_stack([CB.au_moins(P[c], 10)[9] for c in W.CAT_DD])
        pdd += float(G8.au_moins_k(q10, 2)[0])
    n = len(Si['scenarios'][t])
    out = {}
    for k, a in acc.items():
        Bk = np.clip(a / n, 1e-6, 1 - 1e-6)
        rec, C = Si['recalage'][k], Si['choix'][k]
        pls = [float(T.recaler(np.array([Bk[N - 1]]), *rec[str(N)])[0]) if str(N) in rec else float(Bk[N - 1])
               for N in range(1, CB.N_SITE[k] + 1)]
        c = sum(float(centres1[p]) for p in CB.COMBOS[k])
        if C['famille'] == 'R':
            out[k] = RS.table_site(C, pls, c)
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
        out[k] = L
    dd = {}
    if 'dd' in Si['branches']:
        a, b_ = Si['a_b']['dd']
        dd['dd'] = float(E.sig(np.array([a * G8.logit(np.array([min(max(pdd / n, 1e-6), 1 - 1e-6)]))[0] + b_]))[0])
    return out, dd


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : modèle figé, matchs de saison régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    D, bases, reel, centre = donnees()
    sel = A.selection_suite(D)
    if not juger_:
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': int((sel & D['dix']).sum())}
    X = json.load(open(SORTIE, encoding='utf-8'))
    Si = X['site']
    D2 = dict(D, dix=D['dix'] & sel)
    B, pdd = bruts(D2, bases, Si['lois'], Si['scenarios'])
    rec = Si['recalage']
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    R = {}
    for k in COMBOS:
        C = Si['choix'][k]
        f = A.juger if C['famille'] == 'HM' else RS.juger
        v = f(D, {k: reel[k]}, {k: centre[k]}, PL, {k: C}, sel, {k: CB.SEUILS[k]})[k]
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and k in X['branches'])
        R[k] = v
    Dd = DD.donnees()
    m = sel & D['dix']
    for quoi, kk in (('dd', 2),):
        p1 = E.sig(np.column_stack([G8.logit(pdd[quoi]), np.ones(len(pdd[quoi]))]) @ np.array(Si['a_b'][quoi]))
        p0 = DD.proba(Dd['q_tenant'], kk, Dd['ab_918'][quoi])
        dlt = E.log_loss(p0[m], Dd['yy'][quoi][m]) - E.log_loss(p1[m], Dd['yy'][quoi][m])
        g, _, z = E.gain_grappes(dlt, D['C']['match'][m])
        v = {'n': int(m.sum()), 'gain': round(float(g), 6), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(p0[m], Dd['yy'][quoi][m]), 'pire_tranche_candidat': T.calibration(p1[m], Dd['yy'][quoi][m])}
        v['retenu'] = bool(DD.passe(v, T.MIN_SUITE) and quoi in X['branches'])
        R[quoi] = v
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v['retenu']]}
    journal(f"1182 jugement 2 : retenus {res['retenus'] or 'aucun'}")
    return res


if '--juger-suite' in sys.argv[1:] and __name__ == '__main__':
    _r = etude_suite(True)
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
