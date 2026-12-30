#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_tranches_minutes_europe.py — paquet 1210 (30/12/2026, Lucas : « continue le travail »). EuroLeague (E) et
EuroCup (U) : un recalage des % « au moins N » des joueurs PAR TRANCHE DE MINUTES ATTENDUES. L'audit 1209 (descriptif,
aveu : vu avant cette règle) : les joueurs à gros temps de jeu sont sous-estimés (points : +2,2 à +6,1 points de réel au-
dessus de l'annoncé selon la tranche et la compétition), les petits temps de jeu surestimés aux passes (−2,6 à −3,4) ;
le recalage du site (1184) est commun à toutes les tranches. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Par compétition, critères dont la table du site vient de 1184. Tenant : la table du site (1184, puis 1191 pour les
critères qu'il corrige). Candidat : logit(p') = logit(p) + δ(tranche, critère), un δ par tranche de minutes attendues (les
5 de 1184) et par critère, appris sur l'apprentissage de 1173 (2010-11 → 2019-20, joueurs entrés).
JUGEMENT 1 sur 2021-22 → 2025-26 (joueurs entrés), par (compétition, critère) : RETENU-1 si au moins 1 000 lignes ET gain
de log loss ≥ 0,002 ET z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point. Retenu :
appliqué sur le site (après 1191). JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins
1 500 lignes), mêmes conditions ; retiré s'il n'y passe pas.
Sortie : basket/etude_tranches_minutes_europe.json.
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
import etude_nba as E  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_minutes_dabord_europe as MDE  # noqa: E402
import etude_joueur_moins_10_min_europe as M91  # noqa: E402
import etude_statut_rapport_nba as INC  # noqa: E402

PAQUET = 1210
SORTIE = os.path.join(ICI, 'etude_tranches_minutes_europe.json')


def tables_site(X, Si, A, k, B, rows):
    D = X['D']
    Tb = M91.table_site(Si['choix'][k], Si['recalage'][k], [b[rows] for b in B[k]], X['centre'][k][rows])
    if k in (A.get('g') or {}):
        tr = D['tr'][rows]
        q, g = np.array(A['q'])[tr], np.array(A['g'][k])[tr]
        Tb = np.minimum.accumulate(q[None, :] * Tb + (1 - q[None, :]) * g.T, axis=0)
    return Tb


def decaler(p, d):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-(np.log(p / (1 - p)) + d)))


def evaluer(X, Si, A, crit, masque, delta=None, min_n=1000):
    """delta None : apprendre sur l'apprentissage puis juger sur masque ; sinon juger avec ce delta figé."""
    D = X['D']
    mins = X['reel_min']
    entre = (mins > 0) & np.isfinite(X['v2min'])
    app = entre & (D['sa'] >= LE.APPRENDRE[0]) & (D['sa'] <= LE.APPRENDRE[1])
    D['dix'] = (app if delta is None else np.zeros(len(app), bool)) | masque
    B = MDE.bruts(X, Si['lois'], Si['scenarios'])
    nt = len(MDE.TRANCHES_MIN) + 1
    R, dl_out = {}, {}
    for k in crit:
        if delta is None:
            ra = np.flatnonzero(app)
            Ta = tables_site(X, Si, A, k, B, ra)
            dl = {}
            for t in range(nt):
                m = D['tr'][ra] == t
                pa = np.concatenate([Ta[N - 1][m] for N in LE.SEUILS[k]])
                ha = np.concatenate([(X['reel'][k][ra][m] >= N).astype(float) for N in LE.SEUILS[k]])
                dl[str(t)] = round(INC.apprendre_delta(pa, ha), 4) if len(pa) >= 500 else 0.0
        else:
            dl = delta[k]
        dl_out[k] = dl
        rj = np.flatnonzero(masque)
        if len(rj) == 0:
            R[k] = {'n': 0, 'passe': False}
            continue
        Tj = tables_site(X, Si, A, k, B, rj)
        dj = np.array([dl[str(t)] for t in D['tr'][rj]])
        L0, L1, A0, A1, H = [], [], [], [], []
        for N in LE.SEUILS[k]:
            p0 = np.clip(Tj[N - 1], 1e-6, 1 - 1e-6)
            p1 = np.clip(decaler(p0, dj), 1e-6, 1 - 1e-6)
            h = (X['reel'][k][rj] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
        g, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][rj])
        Hc = np.concatenate(H)
        v = {'n': int(len(rj)), 'gain': round(float(g), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc),
             'ecart_tenant_pts': round(100 * float(Hc.mean() - np.concatenate(A0).mean()), 2),
             'ecart_candidat_pts': round(100 * float(Hc.mean() - np.concatenate(A1).mean()), 2), 'delta': dl}
        v['passe'] = bool(v['n'] >= min_n and T.passe(v))
        R[k] = v
    return R, dl_out


def etude(journal=print):
    t0 = time.time()
    DATA, _ = LE.donnees()
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    A91 = M91.actifs()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'retenus': {}, 'site': {}}
    for comp, X in DATA.items():
        crit = J84['branches'].get(comp) or []
        if not crit:
            continue
        MDE.preparer(X)
        D = X['D']
        mins = X['reel_min']
        entre = (mins > 0) & np.isfinite(X['v2min'])
        jg = entre & (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1])
        R, dl = evaluer(X, J84['site'][comp], A91.get(comp) or {}, crit, jg)
        for v in R.values():
            v['passe_1'] = v.pop('passe')
        res['jugement_1'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v['passe_1']]
        res['site'][comp] = {'delta': dl, 'tranches_min': list(MDE.TRANCHES_MIN)}
        journal(f"1210 {comp} : retenus {res['retenus'][comp] or 'aucun'} ({time.time() - t0:.0f} s)")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def actifs(chemin=None):
    """{comp: {'tranches_min', 'delta': {critère: {tranche: δ}}}} des critères retenus (jugement 2 compris)."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = None
    try:
        with open((chemin or SORTIE).replace('.json', '_suite.json'), encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            ret = Sx.get('retenus') or {}
    except (OSError, ValueError):
        pass
    out = {}
    for comp, L in (X.get('retenus') or {}).items():
        L = [k for k in L if ret is None or k in (ret.get(comp) or [])]
        if L:
            out[comp] = {'tranches_min': X['site'][comp]['tranches_min'], 'delta': {k: X['site'][comp]['delta'][k] for k in L}}
    return out


def corriger_joueur(A, v2min, t):
    """Applique 1210 à la table « t » d'un joueur européen (A = actifs()[comp]) ; t modifié en place."""
    if not A or not t or v2min is None or not np.isfinite(v2min):
        return t
    tr = str(int(np.searchsorted(np.array(A['tranches_min']), max(1.0, float(v2min)), side='right')))
    for k, dl in A['delta'].items():
        if k in t:
            out, prec = [], 1.0
            for p in t[k]:
                prec = min(prec, float(decaler(np.array([p]), dl[tr])[0]))
                out.append(round(prec, 4))
            t[k] = out
    return t


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : δ figés, matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LE.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    DATA, _ = LE.donnees()
    X0 = json.load(open(SORTIE, encoding='utf-8'))
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    A91 = M91.actifs()
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': {}}
    for comp, X in DATA.items():
        crit = (X0.get('retenus') or {}).get(comp) or []
        if not crit:
            continue
        MDE.preparer(X)
        D = X['D']
        sel = np.array([LE.DU <= (j.date() if hasattr(j, 'date') else j) <= LE.AU for j in D['jours']], dtype=bool)
        sel &= (X['reel_min'] > 0) & np.isfinite(X['v2min'])
        R, _ = evaluer(X, J84['site'][comp], A91.get(comp) or {}, crit, sel, delta=X0['site'][comp]['delta'], min_n=LE.MIN_SUITE)
        res['jugement_2'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v.get('passe')]
    journal(f"1210 jugement 2 : {res['retenus']}")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())

if '--juger-suite' in sys.argv[1:] and __name__ == '__main__':
    _r = etude_suite(True)
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
    sys.exit(0)
