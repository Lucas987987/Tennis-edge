#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_joueur_moins_10_min_europe.py — paquet 1191 (30/12/2026). Même question que 1190 pour l'EuroLeague (E) et
l'EuroCup (U) : les tables « au moins N » du joueur (1173, 1174, 1184) ont été apprises et jugées sur les joueurs qui ont
joué au moins 10 minutes, alors que sur le site on ne le sait pas d'avance. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul européen ; le constat NBA de 1189-1190 a été vu avant, aveu écrit ici)
=========================================================
Par compétition. Critères étudiés : ceux dont la table du site vient de 1184 (« minutes d'abord ») ; les autres ne sont
pas étudiés ici. Population jugée : tous les joueurs ENTRÉS en jeu (minutes > 0), saisons 2021-22 → 2025-26, quelles
que soient leurs minutes. Correction : p' = q × p + (1 − q) × g(N), q = P(au moins 10 minutes | entré, tranche de
minutes attendues de 1184), g(N) = P(statistique ≥ N | entré, moins de 10 minutes, même tranche), appris sur 2010-11 →
2019-20 ; p = la table 1184 du site, sans rien d'autre. Seuils jugés : ceux de 1173.
JUGEMENT 1 : RETENU-1 par (compétition, critère) si gain de log loss ≥ 0,002 ET z > 2 (grappes de match) ET pire
tranche pas pire que sans correction de plus d'un point ET au moins 1 000 lignes. Retenu : appliqué sur le site à ce
critère. JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 ; retiré s'il n'y passe pas.
Sortie : basket/etude_joueur_moins_10_min_europe.json.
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
import etude_seuils_joueur_nba as ES  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_minutes_dabord_europe as MDE  # noqa: E402

PAQUET = 1191
SORTIE = os.path.join(ICI, 'etude_joueur_moins_10_min_europe.json')


def table_site(C, rec, Bk, centre):
    """Table 1184 du site, vectorisée : (N_site, lignes), décroissante."""
    q = np.searchsorted(np.array(C['bornes']), centre, side='right')
    L = []
    for N in range(1, len(Bk) + 1):
        pl = np.clip(T.recaler(Bk[N - 1], *rec[str(N)]) if str(N) in rec else Bk[N - 1], 1e-6, 1 - 1e-6)
        pt = np.clip(np.array(C['taux'][N - 1])[q], 1e-6, 1 - 1e-6)
        if C['famille'] == 'R' and C['choix'] == 'R':
            p = RS.recaler_tranches(pl, C['tranches_R'].get(str(N)))
        elif C['famille'] == 'R':
            pm = ES.melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl
            p = RS.recaler_tranches(pm, C['tranches_MR'].get(str(N)))
        elif C['choix'] == 'H':
            p = pl if C['H'].get(str(N)) else pt
        else:
            p = ES.melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl
        L.append(p)
    return np.minimum.accumulate(np.array(L), axis=0)


def juger_comp(X, Si, masque, q, g, crit, min_n):
    """{critère: verdict} d'une compétition sur les lignes du masque, correction figée (q, g)."""
    D = X['D']
    D['dix'] = masque                                   # bruts() calcule les lignes marquées
    B = MDE.bruts(X, Si['lois'], Si['scenarios'])
    rows = np.flatnonzero(masque)
    qa = np.array(q)[D['tr'][rows]]
    R = {}
    for k in crit:
        Tb = table_site(Si['choix'][k], Si['recalage'][k], [b[rows] for b in B[k]], X['centre'][k][rows])
        ga = np.array(g[k])[D['tr'][rows]]
        L0, L1, P0, P1, H = [], [], [], [], []
        for N in LE.SEUILS[k]:
            p0 = np.clip(Tb[N - 1], 1e-6, 1 - 1e-6)
            p1 = np.clip(qa * p0 + (1 - qa) * ga[:, N - 1], 1e-6, 1 - 1e-6)
            h = (X['reel'][k][rows] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), P0.append(p0), P1.append(p1), H.append(h)
        gain, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][rows])
        Hc = np.concatenate(H)
        v = {'n': int(len(rows)), 'gain': round(float(gain), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(P0), Hc),
             'pire_tranche_candidat': T.calibration(np.concatenate(P1), Hc),
             'biais_avant_pts': round(100 * float(Hc.mean() - np.concatenate(P0).mean()), 2),
             'biais_apres_pts': round(100 * float(Hc.mean() - np.concatenate(P1).mean()), 2)}
        v['passe_1'] = bool(T.passe(v) and v['n'] >= min_n)
        R[k] = v
    return R


def etude(journal=print):
    t0 = time.time()
    DATA, _ = LE.donnees()
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'retenus': {}, 'site': {}, 'part_moins_10_min_juges': {}}
    for comp, X in DATA.items():
        crit = J84['branches'].get(comp) or []
        if not crit:
            continue
        Si = J84['site'][comp]
        MDE.preparer(X)
        D = X['D']
        mins = X['reel_min']
        entre = (mins > 0) & np.isfinite(X['v2min'])
        app = entre & (D['sa'] >= LE.APPRENDRE[0]) & (D['sa'] <= LE.APPRENDRE[1])
        jg = entre & (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1])
        nt = len(MDE.TRANCHES_MIN) + 1
        q = [round(float((mins[app & (D['tr'] == t)] >= 10).mean()), 5) for t in range(nt)]
        g = {k: [[round(float((X['reel'][k][app & (D['tr'] == t) & (mins < 10)] >= N).mean()), 5)
                  for N in range(1, LE.N_SITE[k] + 1)] for t in range(nt)] for k in crit}
        R = juger_comp(X, Si, jg, q, g, crit, LE.MIN_JUGE)
        res['jugement_1'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v['passe_1']]
        res['part_moins_10_min_juges'][comp] = round(float((mins[jg] < 10).mean()), 4)
        res['site'][comp] = {'q': q, 'g': g, 'tranches_min': list(MDE.TRANCHES_MIN)}
        journal(f"1191 {comp} : retenus {res['retenus'][comp] or 'aucun'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : correction figée, matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LE.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    DATA, _ = LE.donnees()
    X0 = json.load(open(SORTIE, encoding='utf-8')) if juger_ else None
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': {}, 'lignes_a_ce_jour': {}}
    for comp, X in DATA.items():
        D = X['D']
        sel = np.array([LE.DU <= (j.date() if hasattr(j, 'date') else j) <= LE.AU for j in D['jours']], dtype=bool)
        sel &= (X['reel_min'] > 0) & np.isfinite(X['v2min'])
        if not juger_:
            res['lignes_a_ce_jour'][comp] = int(sel.sum())
            continue
        crit = (X0['retenus'].get(comp) or [])
        if not crit:
            continue
        MDE.preparer(X)
        S = X0['site'][comp]
        R = juger_comp(X, J84['site'][comp], sel, S['q'], S['g'], crit, LE.MIN_SUITE)
        for v in R.values():
            v['passe_2'] = v.pop('passe_1')
            v['retenu'] = v['passe_2']
        res['jugement_2'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v['retenu']]
    journal(f"1191 jugement 2 : {res['retenus'] if juger_ else res['lignes_a_ce_jour']}")
    return res


def actifs(chemin=None):
    """{comp: {'tranches_min', 'q', 'g': {critère: g}}} des critères retenus ; {} sinon."""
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
            S = X['site'][comp]
            out[comp] = {'tranches_min': S['tranches_min'], 'q': S['q'], 'g': {k: S['g'][k] for k in L}}
    return out


def corriger_joueur(A, v2min, t):
    """Applique 1191 à la table « t » d'un joueur (A = actifs()[comp]) ; t modifié en place."""
    import etude_joueur_moins_10_min_nba as MM90
    if not A or not t or v2min is None or not np.isfinite(v2min):
        return t
    tr = int(np.searchsorted(np.array(A['tranches_min']), max(1.0, float(v2min)), side='right'))
    for k, g in A['g'].items():
        if k in t:
            t[k] = MM90.corriger(t[k], g[tr], A['q'][tr])
    return t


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
