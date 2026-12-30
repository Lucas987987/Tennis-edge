#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_minutes_dabord_europe.py — paquet 1184 (29/12/2026, Lucas : « fais les 3 »). « Minutes d'abord » (1182) sur
l'EuroLeague et l'EuroCup, pour les statistiques simples de la fiche. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Par compétition (E, U). Données, découpage (apprendre 2010-11 → 2019-20, sélection 2020-21, juger 2021-22 → 2025-26),
lignes (≥ 10 minutes), seuils, tenant (table commune) : ceux de 1173.
Minutes du jour : R = minutes réelles / minutes attendues v2 (916), 10 scénarios (déciles médians) par tranche de minutes
attendues (< 12, 12-18, 18-24, 24-29, ≥ 29), appris sur l'apprentissage.
Loi sachant les minutes : binomiale négative de moyenne μ × R (μ = lois figées de 1173 : 2 points, 3 points, lancers,
rebonds, passes) et de dispersion r_cond apprise sur l'apprentissage ; points = 2·X2 + 3·X3 + XL sachant les minutes ;
moyenne des 10 scénarios ; recalage par seuil (logistique) ; puis H, M, R ou MR (1169, 1174), un seul choisi sur la
sélection.
JUGEMENT 1 : RETENU-1 par (compétition, critère) si gain ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du tenant de
plus d'un point ET au moins 1 000 lignes ; un critère déjà branché (1173, 1174) n'est remplacé que si le gain dépasse le
sien. JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins 1 500 lignes) ; retiré s'il n'y
passe pas.
Sortie : basket/etude_minutes_dabord_europe.json.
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
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_points_composes_nba as PC  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_minutes_dabord_nba as MD  # noqa: E402

PAQUET = 1184
TRANCHES_MIN = (12, 18, 24, 29)
COMPOS = ('t2_reussis', 't3_reussis', 'lf_reussis', 'rebonds', 'passes')
KM = {'t2_reussis': 20, 't3_reussis': 12, 'lf_reussis': 20, 'rebonds': 26, 'passes': 22}
SORTIE = os.path.join(ICI, 'etude_minutes_dabord_europe.json')


def preparer(X):
    D = X['D']
    m0 = np.maximum(1.0, X['v2min'])
    D['R'] = np.clip(X['reel_min'] / m0, 0.0, 3.0)
    D['tr'] = np.searchsorted(np.array(TRANCHES_MIN), m0, side='right')
    ap = D['ap']
    S = [[float(np.quantile(D['R'][ap & (D['tr'] == t)], q)) for q in MD.QS] for t in range(len(TRANCHES_MIN) + 1)]
    return S


def lois_cond(X, Mo):
    D, ap = X['D'], X['D']['ap']
    out = {}
    for c in COMPOS:
        F = Mo[c]['loi']
        mu = F['c'] * np.maximum(X['base'][c], 1e-6) ** F['e']
        out[c] = {'c': F['c'], 'e': F['e'], 'r': MD.r_cond(X['reel'][c][ap], (mu * D['R'])[ap])}
    return out


def pmfs(L, base, rows, Rk):
    mu = {c: L[c]['c'] * np.maximum(base[c][rows], 1e-6) ** L[c]['e'] * Rk for c in COMPOS}
    P = {'points': PC.pmf_nb(mu['t2_reussis'], L['t2_reussis']['r'], 1)}   # remplacé ci-dessous
    p2, p3, pL = (PC.pmf_nb(mu[c], L[c]['r'], KM[c]) for c in ('t2_reussis', 't3_reussis', 'lf_reussis'))
    Lg = 2 * (KM['t2_reussis'] - 1) + (KM['lf_reussis'] - 1) + 1
    S = np.zeros((len(rows), Lg))
    for a in range(KM['t2_reussis']):
        S[:, 2 * a:2 * a + KM['lf_reussis']] += p2[:, a:a + 1] * pL
    tot = np.zeros((len(rows), Lg + 3 * (KM['t3_reussis'] - 1)))
    for c in range(KM['t3_reussis']):
        tot[:, 3 * c:3 * c + Lg] += S * p3[:, c:c + 1]
    P['points'] = tot
    for c in COMPOS:
        P[c] = PC.pmf_nb(mu[c], L[c]['r'], KM[c])
    return P


def bruts(X, L, S):
    D = X['D']
    rows_all = np.flatnonzero(D['dix'])
    n = len(D['dix'])
    out = {k: np.full((LE.N_SITE[k], n), 0.5) for k in LE.SEUILS}
    for i in range(0, len(rows_all), 30000):
        rows = rows_all[i:i + 30000]
        acc = {k: np.zeros((LE.N_SITE[k], len(rows))) for k in LE.SEUILS}
        Rs = np.array([S[t] for t in D['tr'][rows]])
        for k_ in range(len(MD.QS)):
            P = pmfs(L, X['base'], rows, Rs[:, k_])
            for k in LE.SEUILS:
                acc[k] += MD.CB.au_moins(P[k], LE.N_SITE[k])
        for k in LE.SEUILS:
            out[k][:, rows] = np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6)
    return out


def etude(journal=print):
    t0 = time.time()
    DATA, _ = LE.donnees()
    P73 = json.load(open(LE.SORTIE, encoding='utf-8'))
    J74 = json.load(open(RS.SORTIE, encoding='utf-8'))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'branches': {}, 'site': {}}
    for comp, X in DATA.items():
        S = preparer(X)
        L = lois_cond(X, P73['site'][comp]['modele'])
        B = bruts(X, L, S)
        D, ap = X['D'], X['D']['ap']
        rec = {}
        for k in LE.SEUILS:
            rec[k] = {}
            for N in range(1, LE.N_SITE[k] + 1):
                h = (X['reel'][k][ap] >= N).astype(float)
                if 0.002 < h.mean() < 0.998:
                    rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
        PL = (lambda B_, rec_: (lambda k, N: T.recaler(B_[k][N - 1], *rec_[k][str(N)]) if str(N) in rec_[k] else B_[k][N - 1]))(B, rec)
        rl = {k: X['reel'][k] for k in LE.SEUILS}
        Ch_hm = A.choisir(D, rl, X['centre'], PL, LE.N_SITE, LE.SEUILS)
        Ch_r = RS.construire(D, rl, X['centre'], PL, LE.N_SITE, LE.SEUILS)
        jg = (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1])
        R1, choix = {}, {}
        for k in LE.SEUILS:
            hm = min(Ch_hm[k]['selection_logloss'].values()) <= min(Ch_r[k]['selection_logloss'].values())
            choix[k] = {'famille': 'HM', **Ch_hm[k]} if hm else {'famille': 'R', **Ch_r[k]}
            v = (A.juger(D, {k: rl[k]}, {k: X['centre'][k]}, PL, {k: Ch_hm[k]}, jg, {k: LE.SEUILS[k]}) if hm else
                 RS.juger(D, {k: rl[k]}, {k: X['centre'][k]}, PL, {k: Ch_r[k]}, jg, {k: LE.SEUILS[k]}))[k]
            v['famille'] = choix[k]['famille']
            v['passe_1'] = bool(T.passe(v) and v['n'] >= LE.MIN_JUGE)
            avant = None
            if k in (J74['branches'].get(comp) or []):
                avant = J74['jugement_1'][comp][k]['gain']
            elif k in (P73['passent_1'].get(comp) or []):
                avant = P73['jugement_1'][comp][k]['gain']
            v['gain_branche_avant'] = avant
            v['branche'] = bool(v['passe_1'] and (avant is None or v['gain'] > avant))
            R1[k] = v
        res['jugement_1'][comp] = R1
        res['branches'][comp] = [k for k, v in R1.items() if v['branche']]
        res['site'][comp] = {'scenarios': S, 'tranches_min': TRANCHES_MIN, 'lois': L, 'recalage': rec, 'choix': choix}
        journal(f"1184 {comp} : branchés {res['branches'][comp] or 'aucun'}")
    res['temps_s'] = round(time.time() - t0, 1)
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
    """{comp: site figé + 'branches'} branchés et pas retirés ; {} sans fichier."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = None
    try:
        with open(chemin_suite or SORTIE.replace('.json', '_suite.json'), encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            ret = Sx.get('retenus') or {}
    except (OSError, ValueError):
        pass
    out = {}
    for comp, L in (X.get('branches') or {}).items():
        L = [k for k in L if ret is None or k in (ret.get(comp) or [])]
        if L:
            out[comp] = dict(X['site'][comp], branches=L)
    return out


def site_joueur(Si, v2, ad):
    """{critère: [P(≥1), …]} d'un joueur européen (v2 = ses 18 valeurs v2, ad = ses adresses)."""
    import etude_seuils_joueur_nba as ES
    v = lambda s: max(0.0, float(v2[LE.IXE[s]]))  # noqa: E731
    base = {'t3_reussis': v('t3_tentes') * ad['t3'], 't2_reussis': v('t2_tentes') * ad['t2'],
            'lf_reussis': v('lf_tentes') * ad['lf'], 'rebonds': v('rebonds'), 'passes': v('passes')}
    b = {k: np.array([x]) for k, x in base.items()}
    t = int(np.searchsorted(np.array(Si['tranches_min']), max(1.0, v('minutes')), side='right'))
    acc = {k: np.zeros(LE.N_SITE[k]) for k in Si['branches']}
    for Rk in Si['scenarios'][t]:
        P = pmfs(Si['lois'], b, np.array([0]), np.array([Rk]))
        for k in acc:
            acc[k] += MD.CB.au_moins(P[k], LE.N_SITE[k])[:, 0]
    out = {}
    n = len(Si['scenarios'][t])
    for k, a in acc.items():
        Bk = np.clip(a / n, 1e-6, 1 - 1e-6)
        rec, C = Si['recalage'][k], Si['choix'][k]
        pls = [float(T.recaler(np.array([Bk[N - 1]]), *rec[str(N)])[0]) if str(N) in rec else float(Bk[N - 1])
               for N in range(1, LE.N_SITE[k] + 1)]
        if C['famille'] == 'R':
            out[k] = RS.table_site(C, pls, v(k))
            continue
        q = int(np.searchsorted(np.array(C['bornes']), v(k), side='right'))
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
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : modèle figé, matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LE.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    DATA, _ = LE.donnees()
    X0 = json.load(open(SORTIE, encoding='utf-8')) if juger_ else None
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': {}, 'lignes_a_ce_jour': {}}
    for comp, X in DATA.items():
        D = X['D']
        sel = np.array([LE.DU <= (j.date() if hasattr(j, 'date') else j) <= LE.AU for j in D['jours']], dtype=bool)
        if not juger_:
            res['lignes_a_ce_jour'][comp] = int((sel & D['dix']).sum())
            continue
        Si = X0['site'][comp]
        preparer(X)
        D['dix'] = D['dix'] & sel
        B = bruts(X, Si['lois'], Si['scenarios'])
        rec = Si['recalage']
        PL = (lambda B_, rec_: (lambda k, N: T.recaler(B_[k][N - 1], *rec_[k][str(N)]) if str(N) in rec_[k] else B_[k][N - 1]))(B, rec)
        R = {}
        for k in LE.SEUILS:
            C = Si['choix'][k]
            f = A.juger if C['famille'] == 'HM' else RS.juger
            v = f(D, {k: X['reel'][k]}, {k: X['centre'][k]}, PL, {k: C}, sel, {k: LE.SEUILS[k]})[k]
            v['passe_2'] = T.passe(v, LE.MIN_SUITE)
            v['retenu'] = bool(v['passe_2'] and k in (X0['branches'].get(comp) or []))
            R[k] = v
        res['jugement_2'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v['retenu']]
    journal(f"1184 jugement 2 : {res['retenus'] if juger_ else res['lignes_a_ce_jour']}")
    return res


if '--juger-suite' in sys.argv[1:] and __name__ == '__main__':
    _r = etude_suite(True)
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
