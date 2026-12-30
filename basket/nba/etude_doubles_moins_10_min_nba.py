#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_doubles_moins_10_min_nba.py — paquet 1212 (30/12/2026, Lucas : « lance tout »). Le DOUBLE-DOUBLE (et le
triple-double) NBA et les joueurs qui jouent moins de 10 minutes. La correction 1190 s'applique aux tables « au moins N »,
pas au % de double-double (1182), appris lui aussi sur les joueurs à 10 minutes ou plus. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Tenant : le % du site (1182 : loi « minutes d'abord » des catégories, puis logistique a, b de 1182). Candidat :
p' = q × p + (1 − q) × g, avec q de 1190 (part des joueurs entrés qui jouent au moins 10 minutes, par tranche de minutes
attendues) et g = part de double-doubles (triple-doubles) chez les joueurs entrés à moins de 10 minutes de la même
tranche, appris sur 2016-17 → 2019-20.
JUGEMENT 1 sur 2021-22 → 2025-26, tous les joueurs ENTRÉS : RETENU-1 (double-double et triple-double séparément) si gain de
log loss ≥ 0,002 ET z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point ; information :
le gain relatif (gain / log loss du tenant), le double-double étant rare. Retenu : appliqué sur le site après 1182.
JUGEMENT 2 : matchs de saison régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_doubles_moins_10_min_nba.json.

DÉCISION DE LUCAS (30/12/2026, hors règle, signalée comme telle) : double-double et triple-double appliqués malgré le
gain sous 0,002 (biais du double-double divisé par deux, z 21,4, pire tranche dans la marge). Jugement 2 inchangé.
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
import etude_minutes_dabord_nba as MD  # noqa: E402
import etude_scenario_match_nba as S  # noqa: E402
import etude_joueur_moins_10_min_nba as MM  # noqa: E402

PAQUET = 1212
SORTIE = os.path.join(ICI, 'etude_doubles_moins_10_min_nba.json')


def proba_dd(D, bases, rows):
    """P(double-double), P(triple-double) du site (1182) pour ces lignes."""
    S82 = json.load(open(MD.SORTIE, encoding='utf-8'))['site']
    L, Sc, ab = S82['lois'], S82['scenarios'], S82['a_b']
    out = {'dd': np.zeros(len(rows)), 'td': np.zeros(len(rows))}
    for i in range(0, len(rows), 30000):
        r = rows[i:i + 30000]
        add = {'dd': np.zeros(len(r)), 'td': np.zeros(len(r))}
        Rs = np.array([Sc[t] for t in D['tr'][r]])
        for k_ in range(len(MD.QS)):
            P = MD.pmfs(L, bases, r, Rs[:, k_])
            q10 = np.column_stack([MD.CB.au_moins(P[c], 10)[9] if P[c].shape[1] >= 10 else np.full(len(r), 1e-6)
                                   for c in MD.W.CAT_DD])
            add['dd'] += MD.G8.au_moins_k(q10, 2)
            add['td'] += MD.G8.au_moins_k(q10, 3)
        for q in add:
            p = np.clip(add[q] / len(MD.QS), 1e-6, 1 - 1e-6)
            out[q][i:i + len(r)] = E.sig(ab[q][0] * MD.G8.logit(p) + ab[q][1])
    return out


def juger(D, bases, yy, rows, q, g, journal=print, t0=None, mini=None):
    """Tenant (1182) contre candidat (p' = q p + (1 − q) g) sur ces lignes : {'dd'|'td': verdict}."""
    q = np.asarray(q)
    P = proba_dd(D, bases, rows)
    if t0 is not None:
        journal(f'1212 : % du site recalculés ({time.time() - t0:.0f} s) · {len(rows)} lignes')
    qa = q[D['tr'][rows]]
    match = D['C']['match'][rows]
    R1 = {}
    for k in ('dd', 'td'):
        p0 = np.clip(P[k], 1e-6, 1 - 1e-6)
        p1 = np.clip(qa * p0 + (1 - qa) * np.array(g[k])[D['tr'][rows]], 1e-6, 1 - 1e-6)
        h = yy[k][rows].astype(float)
        l0, l1 = T.logloss(p0, h), T.logloss(p1, h)
        gain, _, z = E.gain_grappes(l0 - l1, match)
        v = {'n': int(len(rows)), 'gain': round(float(gain), 6), 'z': round(float(z), 1),
             'gain_relatif_pct': round(100 * float(gain) / max(float(l0.mean()), 1e-9), 2),
             'pire_tranche_tenant': T.calibration(p0, h), 'pire_tranche_candidat': T.calibration(p1, h),
             'annonce_tenant_pct': round(100 * float(p0.mean()), 2), 'annonce_candidat_pct': round(100 * float(p1.mean()), 2),
             'reel_pct': round(100 * float(h.mean()), 2)}
        v['passe_1'] = bool(T.passe(v) and (mini is None or v['n'] >= mini))
        R1[k] = v
    return R1


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, entre, mins = S.donnees()
    Dd = MD.DD.donnees()
    yy = Dd['yy']
    X90 = json.load(open(MM.SORTIE, encoding='utf-8'))
    q = np.array(X90['site']['q'])
    app = np.isin(D['sa'], T.APPRENDRE) & entre
    nt = len(q)
    g = {k: [float(yy[k][app & (D['tr'] == t) & (mins < 10)].mean()) if (app & (D['tr'] == t) & (mins < 10)).any() else 0.0
             for t in range(nt)] for k in ('dd', 'td')}
    rows = np.flatnonzero(np.isin(D['sa'], T.JUGER) & entre)
    R1 = juger(D, bases, yy, rows, q, g, journal, t0)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R1, 'retenus': [k for k, v in R1.items() if v['passe_1']],
           'site': {'q': X90['site']['q'], 'g': g, 'tranches_min': X90['site']['tranches_min']}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1212 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


DECISION_LUCAS = {'date': '2026-12-30', 'criteres': ['dd', 'td'],
                  'motif': "Lucas : « C'est une bonne amélioration, il faut le prendre en compte » — double-double : biais "
                           "ramené de +0,62 à +0,31 point, z 21,4, pire tranche dans la marge ; seul le gain (0,0015) est "
                           "sous 0,002. Hors règle, signalé comme tel ; repasse par le jugement 2 comme le reste."}


def criteres(X):
    ret = list(X.get('retenus') or [])
    return ret + [k for k in (X.get('decision_lucas') or {}).get('criteres', []) if k not in ret]


def actifs(chemin=None):
    """{'tranches_min', 'q', 'g': {'dd'|'td': g par tranche}} des critères appliqués (règle ou décision de Lucas, puis
    jugement 2 s'il a eu lieu) ; {} sinon."""
    chemin = chemin or SORTIE
    try:
        with open(chemin, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = criteres(X)
    try:
        with open(chemin.replace('.json', '_suite.json'), encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            ret = [k for k in ret if k in (Sx.get('retenus') or [])]
    except (OSError, ValueError):
        pass
    S_ = X['site']
    return {'tranches_min': S_['tranches_min'], 'q': S_['q'], 'g': {k: S_['g'][k] for k in ret}} if ret else {}


def corriger_pct(p_pct, minutes, A, k):
    """Le % du site (0-100) `k` ('dd' ou 'td') d'un joueur aux minutes attendues `minutes`, corrigé : q p + (1 − q) g de
    sa tranche (mêmes tranches que 1190)."""
    tr = int(np.searchsorted(np.array(A['tranches_min']), minutes, side='right'))
    return round(100 * (A['q'][tr] * p_pct / 100 + (1 - A['q'][tr]) * A['g'][k][tr]), 1)


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : correction figée, matchs de saison régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < T.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    D, bases, reel, entre, mins = S.donnees()
    sel = MD.A.selection_suite(D) & entre
    if not juger_:
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': int(sel.sum())}
    X = json.load(open(SORTIE, encoding='utf-8'))
    yy = MD.DD.donnees()['yy']
    R = juger(D, bases, yy, np.flatnonzero(sel), X['site']['q'], X['site']['g'], journal, mini=T.MIN_SUITE)
    R = {k: v for k, v in R.items() if k in criteres(X)}
    for v in R.values():
        v['passe_2'] = v.pop('passe_1')
        v['retenu'] = v['passe_2']
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v['retenu']]}
    journal(f"1212 jugement 2 : retenus {res['retenus'] or 'aucun'}")
    return res


def main():
    res = etude()
    res['decision_lucas'] = DECISION_LUCAS                 # décision de Lucas, hors règle, gardée si l'étude est relancée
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
