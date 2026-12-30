#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_joueur_moins_10_min_nba.py — paquet 1190 (30/12/2026). Les % « au moins N » propres au joueur
(1168-1185) ont été appris et jugés sur les joueurs qui ont joué AU MOINS 10 MINUTES. Sur le site, on ne le sait pas
d'avance : un joueur peut se blesser tôt, être sorti d'un match plié ou rester sur le banc après être entré. Contrôle
1189 (2023-26, joueurs attendus à 15 minutes et plus) : 3,6 % jouent moins de 10 minutes, et leurs % annoncés (59 % pour
les points) se réalisent 6 % du temps. Étude sportive seulement.

RÈGLE (écrite ici AVANT le calcul de la correction ; le constat ci-dessus a été vu avant, aveu écrit ici)
=========================================================
Population jugée : tous les joueurs qui sont ENTRÉS en jeu (les feuilles NBA ne gardent que ceux-là ; un joueur qui ne
joue pas du tout est un pari annulé), saisons de jugement 2021-22 → 2025-26, quelles que soient leurs minutes.
Correction : p' = q × p + (1 − q) × g(N), avec q = P(au moins 10 minutes | entré, tranche de minutes attendues — les 5
tranches de 1182) et g(N) = P(statistique ≥ N | entré, moins de 10 minutes, même tranche), appris sur 2016-17 → 2019-20 ;
p = la table du site (points, 2 points, 3 points, rebonds, passes : 1185 ; combinaisons : 1182), sans rien d'autre.
Seuils jugés : ceux des études de chaque critère.
JUGEMENT 1 : RETENU-1 par critère si gain de log loss ≥ 0,002 ET z > 2 (grappes de match) ET pire tranche pas pire que
sans correction de plus d'un point. Retenu : appliqué sur le site à ce critère (et à la bankroll, qui lit les mêmes
tables). JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_joueur_moins_10_min_nba.json.

DÉCISION DE LUCAS APRÈS LE JUGEMENT 1 (30/12/2026, hors règle, écrite ici et non dans la règle) : « on applique quand
même points et passes » — gains 0,00138 et 0,00152 sous le seuil de 0,002, mais z 15,6 et 13,8, biais ramené de −0,74 à
+0,02 point (points) et de −1,04 à −0,09 (passes), pire tranche de 2,63 à 0,92 et de 3,81 à 1,57. Branchés comme
exception assumée (clé « decision_lucas » du JSON) ; le jugement 2 s'applique à eux comme aux autres.
SECONDE DÉCISION DE LUCAS (30/12/2026, « on les applique ») : les quatre combinaisons aussi — points + rebonds + passes
(gain 0,0008, z 12,3, pire tranche 2,33 → 1,80), points + rebonds (0,00117, 12,9, 2,40 → 1,57), points + passes (0,00072,
11,6, 1,95 → 1,58), rebonds + passes (0,0019, 12,8, 3,48 → 1,63). Même statut : exception, jugement 2 comme les autres.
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
import etude_seuils_joueur_nba as ES  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_minutes_dabord_nba as MD  # noqa: E402
import etude_minutes_dabord_simples_nba as MS  # noqa: E402

PAQUET = 1190
SIMPLES = ('points', 'deux_points', 't3_reussis', 'rebonds', 'passes')
COMBOS = ('pts_reb_pas', 'pts_reb', 'pts_pas', 'reb_pas')
SEUILS = dict({k: T.SEUILS[k] for k in SIMPLES}, **{k: MD.CB.SEUILS[k] for k in COMBOS})
N_SITE = dict({k: T.N_SITE[k] for k in SIMPLES}, **{k: MD.CB.N_SITE[k] for k in COMBOS})
CLE = dict({k: T.CLE_SITE[k] for k in SIMPLES}, **{k: k for k in COMBOS})
SORTIE = os.path.join(ICI, 'etude_joueur_moins_10_min_nba.json')


def melange_table(C, rec, B, c, N_site):
    """Table du site (recalage + mélange H/M ou R/MR), toutes lignes, décroissante : (N_site, lignes)."""
    q = np.searchsorted(np.array(C['bornes']), c, side='right')
    L = []
    for N in range(1, N_site + 1):
        pl = T.recaler(B[N - 1], *rec[str(N)]) if str(N) in rec else B[N - 1]
        pt = np.clip(np.array(C['taux'][N - 1])[q], 1e-6, 1 - 1e-6)
        if C['famille'] == 'R' and C['choix'] == 'R':
            L.append(RS.recaler_tranches(pl, C['tranches_R'].get(str(N))))
        elif C['famille'] == 'R':
            pm = ES.melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl
            L.append(RS.recaler_tranches(pm, C['tranches_MR'].get(str(N))))
        elif C['choix'] == 'H':
            L.append(pl if C['H'].get(str(N)) else pt)
        else:
            L.append(ES.melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl)
    return np.minimum.accumulate(np.array(L), axis=0)


def tables(D, bases, rows):
    """{critère: (N_site, lignes)} : les tables du site pour ces lignes."""
    S82 = json.load(open(MD.SORTIE, encoding='utf-8'))['site']
    S85 = json.load(open(MS.SORTIE, encoding='utf-8'))['site']
    n = len(rows)
    acc = {k: np.zeros((N_SITE[k], n)) for k in SIMPLES + COMBOS}
    Rs = np.array([S82['scenarios'][t] for t in D['tr'][rows]])
    for k_ in range(len(MD.QS)):
        P = MS.pmfs_simples(S82['lois'], bases, rows, Rs[:, k_])
        Pc = MD.pmfs(S82['lois'], bases, rows, Rs[:, k_])
        for k in SIMPLES:
            acc[k] += MD.CB.au_moins(MS.pmf_de(P, k), N_SITE[k])
        for k in COMBOS:
            parts = MD.CB.COMBOS[k]
            Q = Pc[parts[0]]
            for p in parts[1:]:
                Q = MD.CB.convoluer(Q, Pc[p])
            acc[k] += MD.CB.au_moins(Q, N_SITE[k])
    out = {}
    for k in SIMPLES:
        out[k] = melange_table(S85['choix'][k], S85['recalage'][k], np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6),
                               D['centre'][k][rows], N_SITE[k])
    for k in COMBOS:
        c = sum(D['centre'][p][rows] for p in MD.CB.COMBOS[k])
        out[k] = melange_table(S82['choix'][k], S82['recalage'][k], np.clip(acc[k] / len(MD.QS), 1e-6, 1 - 1e-6), c, N_SITE[k])
    return out


def preparer_donnees():
    D, bases, reel_c, _ = MD.donnees()
    y, IX = D['y_all'], MD.W.IX
    reel = {'points': y[:, IX['points']], 'deux_points': y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']],
            't3_reussis': y[:, IX['t3_reussis']], 'rebonds': y[:, IX['rebonds']], 'passes': y[:, IX['passes']]}
    reel.update({k: reel_c[k] for k in COMBOS})
    D2 = MD.A.preparer(['points'])
    ok = D2['Z']['ok'] & (y[:, 0] > 0)
    return D, bases, reel, ok, y[:, 0]


def juger(D, bases, reel, rows, q, g, criteres, min_n=0):
    """{critère: verdict} sur ces lignes, correction figée (q, g)."""
    Tb = tables(D, bases, rows)
    qa = np.array(q)[D['tr'][rows]]
    R = {}
    for k in criteres:
        L0, L1, P0, P1, H = [], [], [], [], []
        ga = np.array(g[k])[D['tr'][rows]]                     # (lignes, N_site)
        for N in SEUILS[k]:
            p0 = np.clip(Tb[k][N - 1], 1e-6, 1 - 1e-6)
            p1 = np.clip(qa * p0 + (1 - qa) * ga[:, N - 1], 1e-6, 1 - 1e-6)
            h = (reel[k][rows] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), P0.append(p0), P1.append(p1), H.append(h)
        gain, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][rows])
        Hc = np.concatenate(H)
        v = {'n': int(len(rows)), 'gain': round(float(gain), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(P0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(P1), Hc),
             'biais_avant_pts': round(100 * float(Hc.mean() - np.concatenate(P0).mean()), 2),
             'biais_apres_pts': round(100 * float(Hc.mean() - np.concatenate(P1).mean()), 2)}
        v['passe_1'] = bool(T.passe(v) and v['n'] >= min_n)
        R[k] = v
    return R


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, ok, mins = preparer_donnees()
    app = np.isin(D['sa'], T.APPRENDRE) & ok
    q, g = [], {k: [] for k in SEUILS}
    for t in range(len(MD.TRANCHES_MIN) + 1):
        m = app & (D['tr'] == t)
        q.append(round(float((mins[m] >= 10).mean()), 5))
        b = m & (mins < 10)
        for k in SEUILS:
            g[k].append([round(float((reel[k][b] >= N).mean()), 5) for N in range(1, N_SITE[k] + 1)])
    rows = np.flatnonzero(np.isin(D['sa'], T.JUGER) & ok)
    R = juger(D, bases, reel, rows, q, g, SEUILS)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'part_moins_10_min_juges': round(float((mins[rows] < 10).mean()), 4), 'jugement_1': R,
           'retenus': [k for k, v in R.items() if v['passe_1']],
           'site': {'q': q, 'g': g, 'tranches_min': list(MD.TRANCHES_MIN)}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1190 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : correction figée, matchs de saison régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < T.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    D, bases, reel, ok, _ = preparer_donnees()
    sel = MD.A.selection_suite(D) & ok
    if not juger_:
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': int(sel.sum())}
    X = json.load(open(SORTIE, encoding='utf-8'))
    crit = list(X['retenus']) + [k for k in (X.get('decision_lucas') or {}).get('criteres', []) if k not in X['retenus']]
    R = juger(D, bases, reel, np.flatnonzero(sel), X['site']['q'], X['site']['g'], crit, T.MIN_SUITE)
    for v in R.values():
        v['passe_2'] = v.pop('passe_1')
        v['retenu'] = v['passe_2']
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v['retenu']]}
    journal(f"1190 jugement 2 : retenus {res['retenus'] or 'aucun'}")
    return res


def actifs(chemin=None):
    """{clé du site: (q par tranche, g par tranche)} des critères retenus ; {} sinon."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = list(X.get('retenus') or []) + [k for k in (X.get('decision_lucas') or {}).get('criteres', [])
                                          if k not in (X.get('retenus') or [])]
    try:
        with open(SORTIE.replace('.json', '_suite.json') if chemin is None else chemin.replace('.json', '_suite.json'),
                  encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            ret = [k for k in ret if k in (Sx.get('retenus') or [])]
    except (OSError, ValueError):
        pass
    S = X['site']
    return {'tranches_min': S['tranches_min'], 'q': S['q'], 'g': {CLE[k]: S['g'][k] for k in ret}} if ret else {}


def corriger(table, g_tranche, q):
    """p' = q p + (1 − q) g, décroissant."""
    out, prec = [], 1.0
    for N, p in enumerate(table, 1):
        gn = g_tranche[N - 1] if N <= len(g_tranche) else 0.0
        prec = min(prec, q * float(p) + (1 - q) * gn)
        out.append(round(prec, 4))
    return out


def main():
    res = etude()
    try:                                                  # la décision de Lucas est gardée si l'étude est relancée
        res['decision_lucas'] = json.load(open(SORTIE, encoding='utf-8'))['decision_lucas']
    except (OSError, ValueError, KeyError):
        pass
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
