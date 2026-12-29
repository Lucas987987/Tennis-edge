#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_points_composes_nba.py — paquet 1171 (29/12/2026, Lucas : « fais tout »). Les points d'un joueur NBA
recomposés à partir de leurs trois sources (2 points, 3 points, lancers francs), chacune avec sa loi propre au joueur.
Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
En 1168, une seule loi pour les points échoue (calibration). Ici : points = 2·X2 + 3·X3 + XL, où X2, X3, XL suivent les
lois binomiales négatives propres au joueur déjà figées (2 points et 3 points : 1168 ; lancers réussis : 1170), supposées
indépendantes ; P(points ≥ N) par convolution exacte. Puis recalage par seuil (logistique, appris sur 2016-17 → 2019-20),
puis candidats H / M et choix sur 2020-21 exactement comme 1169, contre la table commune des points (décile de la valeur
centrale v2 des points).
Seuils jugés : 10, 15, 20, 25, 30 (site : 1 à 45). Matchs d'au moins 10 minutes.
JUGEMENT 1 (2021-22 → 2025-26) : RETENU-1 si gain de log loss moyen ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du
tenant de plus d'un point. Branché si RETENU-1 (décision de Lucas pour 1168). JUGEMENT 2 : matchs de saison régulière du
30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins 3 000 lignes), modèle figé ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_points_composes_nba.json ; jugement 2 : etude_points_composes_suite_nba.json.

Usage : python basket/nba/etude_points_composes_nba.py [--juger-suite | --compter-suite]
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
import etude_joueurs_v2_nba as W  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402

PAQUET = 1171
SEUILS = {'points': (10, 15, 20, 25, 30)}
N_SITE = {'points': 45}
KMAX = {'deux': 30, 't3': 16, 'lf': 26}
SORTIE = os.path.join(ICI, 'etude_points_composes_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_points_composes_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)


def pmf_nb(mu, r, K):
    """P(X = k), k = 0..K-1 (la dernière case reçoit la queue), pour chaque ligne : tableau (lignes, K)."""
    mu = np.maximum(np.asarray(mu, dtype=float), 1e-9)
    f = mu / (r + mu)
    P = np.zeros((len(mu), K), dtype=np.float64)
    P[:, 0] = (r / (r + mu)) ** r
    for k in range(1, K):
        P[:, k] = P[:, k - 1] * (k - 1 + r) / k * f
    P[:, K - 1] += np.maximum(0.0, 1 - P.sum(axis=1))
    return P


def au_moins_points(mu2, r2, mu3, r3, muL, rL, n_max):
    """[P(points ≥ N) pour N = 1..n_max], tableau (n_max, lignes), convolution de 2·X2 + 3·X3 + XL."""
    p2, p3, pL = pmf_nb(mu2, r2, KMAX['deux']), pmf_nb(mu3, r3, KMAX['t3']), pmf_nb(muL, rL, KMAX['lf'])
    L = 2 * (KMAX['deux'] - 1) + (KMAX['lf'] - 1) + 1
    S = np.zeros((len(p2), L))
    for a in range(KMAX['deux']):
        S[:, 2 * a:2 * a + KMAX['lf']] += p2[:, a:a + 1] * pL
    tot = np.zeros((len(p2), L + 3 * (KMAX['t3'] - 1)))
    for c in range(KMAX['t3']):
        tot[:, 3 * c:3 * c + L] += S * p3[:, c:c + 1]
    queue = 1 - np.cumsum(tot, axis=1)                      # P(points > k) = P(points ≥ k+1)
    return np.clip(np.stack([queue[:, N - 1] for N in range(1, n_max + 1)]), 1e-6, 1 - 1e-6)


def mus(D, p68, p70):
    M2, M3, ML = p68['modele']['deux_points']['loi'], p68['modele']['t3_reussis']['loi'], p70['modele']['lf_reussis']['loi']
    f = lambda F, b: F['c'] * np.maximum(b, 1e-6) ** F['e']  # noqa: E731
    return (f(M2, D['base']['deux_points']), M2['r'], f(M3, D['base']['t3_reussis']), M3['r'],
            f(ML, D['base_lf']), ML['r'])


def donnees():
    D = T.preparer()
    D2 = A.preparer(['lf_tentes'])
    aL, _ = T.adresses(D2['C'], D2['Z'], D2['y'], W.IX['lf_reussis'], W.IX['lf_tentes'], T.K['lf'], D2['ap'])
    D['base_lf'] = D2['v2']['lf_tentes'] * aL
    D['Z'], D['y'] = D2['Z'], D2['y']
    return D


def brut(D, p68, p70):
    """P(points ≥ N) avant recalage, N = 1..45, seulement pour les lignes d'au moins 10 minutes (ailleurs : 0,5)."""
    rows = np.flatnonzero(D['dix'])
    m = mus(D, p68, p70)
    out = np.full((N_SITE['points'], len(D['dix'])), 0.5)
    for i in range(0, len(rows), 50000):
        r = rows[i:i + 50000]
        out[:, r] = au_moins_points(m[0][r], m[1], m[2][r], m[3], m[4][r], m[5], N_SITE['points'])
    return out


def etude_passee(journal=print):
    t0 = time.time()
    D = donnees()
    p68 = json.load(open(T.SORTIE, encoding='utf-8'))['site']
    p70 = json.load(open(A.SORTIE, encoding='utf-8'))['site']
    B = brut(D, p68, p70)
    ap, y = D['ap'], D['reel']['points']
    rec = {}
    for N in range(1, N_SITE['points'] + 1):
        h = (y[ap] >= N).astype(float)
        if 0.002 < h.mean() < 0.998:
            rec[str(N)] = [round(v, 5) for v in T.platt(B[N - 1][ap], h)]
    PL = lambda st, N: T.recaler(B[N - 1], *rec[str(N)]) if str(N) in rec else B[N - 1]  # noqa: E731
    reel, centre = {'points': y}, {'points': D['centre']['points']}
    Ch = A.choisir(D, reel, centre, PL, N_SITE, SEUILS)
    R = A.juger(D, reel, centre, PL, Ch, np.isin(D['sa'], T.JUGER), SEUILS)
    for v in R.values():
        v['passe_1'] = T.passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']],
           'site': {'recalage': rec, 'choix': Ch}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1171 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def actif(chemin=None, chemin_suite=None):
    """Le modèle figé des points si branché et pas retiré, sinon None."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return None
    if 'points' not in (X.get('passent_1') or []):
        return None
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge') and 'points' not in (S.get('retenus') or []):
            return None
    except (OSError, ValueError):
        pass
    return X['site']


def table_site(S, lois, mu2, mu3, muL, centre):
    """[P(points ≥ 1..45)] du joueur. lois = (r2, r3, rL)."""
    B = au_moins_points(np.array([mu2]), lois[0], np.array([mu3]), lois[1], np.array([muL]), lois[2], N_SITE['points'])[:, 0]
    Ch = S['choix']['points']
    q = int(np.searchsorted(np.array(Ch['bornes']), centre, side='right'))
    out, prec = [], 1.0
    for N in range(1, N_SITE['points'] + 1):
        ab = S['recalage'].get(str(N))
        pl = float(T.recaler(np.array([B[N - 1]]), *ab)[0]) if ab else float(B[N - 1])
        pt = min(max(Ch['taux'][N - 1][q], 1e-6), 1 - 1e-6)
        if Ch['choix'] == 'H':
            p = pl if Ch['H'].get(str(N)) else pt
        else:
            abc = Ch['M'].get(str(N))
            p = float(A.ES.melanger(np.array([pl]), np.array([pt]), abc)[0]) if abc else pl
        prec = min(prec, p)
        out.append(round(prec, 4))
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D = donnees()
    sel = A.selection_suite(D)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1171 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/03/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    B = brut(D, json.load(open(T.SORTIE, encoding='utf-8'))['site'], json.load(open(A.SORTIE, encoding='utf-8'))['site'])
    rec = p1['site']['recalage']
    PL = lambda st, N: T.recaler(B[N - 1], *rec[str(N)]) if str(N) in rec else B[N - 1]  # noqa: E731
    R = A.juger(D, {'points': D['reel']['points']}, {'points': D['centre']['points']}, PL, p1['site']['choix'], sel, SEUILS)
    for st, v in R.items():
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('passent_1', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1171 jugement 2 : retenus {res['retenus'] or 'aucun'} · à retirer {res['a_retirer'] or 'aucun'}")
    return res


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if '--juger-suite' in a:
        res, f = etude_suite(True), SORTIE_SUITE
    elif '--compter-suite' in a:
        res, f = etude_suite(False), SORTIE_SUITE
    else:
        res, f = etude_passee(), SORTIE
    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
