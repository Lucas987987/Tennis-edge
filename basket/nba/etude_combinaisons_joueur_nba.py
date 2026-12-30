#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_combinaisons_joueur_nba.py — paquet 1177 (29/12/2026, Lucas : « fais 1, 2, 3, 4 et 5 »). Les % « au moins
N » des combinaisons NBA (points + rebonds + passes, etc.) à partir des lois propres au joueur. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Combinaisons et seuils jugés : points + rebonds + passes 20, 25, 30, 35, 40 ; points + rebonds 15, 20, 25, 30, 35 ;
points + passes 15, 20, 25, 30, 35 ; rebonds + passes 6, 8, 10, 12, 15 ; contres + interceptions 1, 2, 3, 4.
Tenant : la table commune de la combinaison (décile de la somme des valeurs centrales v2, apprentissage 2016-17 → 2019-20).
Candidat : loi de la combinaison = somme des lois propres au joueur, supposées indépendantes, convolution exacte — points :
2·X2 + 3·X3 + XL (lois figées 1168 et 1170) ; rebonds, passes : lois figées 1168 (base = valeur centrale v2) ; contres,
interceptions : lois figées 1170 — toutes SANS leur recalage ; puis recalage par seuil (logistique, apprentissage), puis
candidats H / M et choix sur 2020-21 exactement comme 1169.
Lignes : au moins 10 minutes. JUGEMENT 1 (2021-22 → 2025-26) : RETENU-1 si gain de log loss moyen ≥ 0,002 ET z > 2 ET pire
tranche pas pire que celle du tenant de plus d'un point. Branché si RETENU-1 ; JUGEMENT 2 (30/12/2026 → 28/02/2027, à
partir du 01/03/2027, au moins 3 000 lignes) ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_combinaisons_joueur_nba.json ; jugement 2 : etude_combinaisons_joueur_suite_nba.json.

Usage : python basket/nba/etude_combinaisons_joueur_nba.py [--juger-suite | --compter-suite]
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
import etude_joueurs_v2_nba as W  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_points_composes_nba as PC  # noqa: E402

PAQUET = 1177
COMBOS = {'pts_reb_pas': ('points', 'rebonds', 'passes'), 'pts_reb': ('points', 'rebonds'), 'pts_pas': ('points', 'passes'),
          'reb_pas': ('rebonds', 'passes'), 'con_int': ('contres', 'interceptions')}
SEUILS = {'pts_reb_pas': (20, 25, 30, 35, 40), 'pts_reb': (15, 20, 25, 30, 35), 'pts_pas': (15, 20, 25, 30, 35),
          'reb_pas': (6, 8, 10, 12, 15), 'con_int': (1, 2, 3, 4)}
N_SITE = {'pts_reb_pas': 70, 'pts_reb': 60, 'pts_pas': 60, 'reb_pas': 30, 'con_int': 10}
KM = {'rebonds': 32, 'passes': 26, 'contres': 12, 'interceptions': 10}
SORTIE = os.path.join(ICI, 'etude_combinaisons_joueur_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_combinaisons_joueur_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)


def pmf_points(mu2, r2, mu3, r3, muL, rL):
    p2, p3, pL = PC.pmf_nb(mu2, r2, PC.KMAX['deux']), PC.pmf_nb(mu3, r3, PC.KMAX['t3']), PC.pmf_nb(muL, rL, PC.KMAX['lf'])
    L = 2 * (PC.KMAX['deux'] - 1) + (PC.KMAX['lf'] - 1) + 1
    S = np.zeros((len(p2), L))
    for a in range(PC.KMAX['deux']):
        S[:, 2 * a:2 * a + PC.KMAX['lf']] += p2[:, a:a + 1] * pL
    tot = np.zeros((len(p2), L + 3 * (PC.KMAX['t3'] - 1)))
    for c in range(PC.KMAX['t3']):
        tot[:, 3 * c:3 * c + L] += S * p3[:, c:c + 1]
    return tot


def convoluer(P, Q):
    out = np.zeros((P.shape[0], P.shape[1] + Q.shape[1] - 1))
    for k in range(Q.shape[1]):
        out[:, k:k + P.shape[1]] += P * Q[:, k:k + 1]
    return out


def au_moins(pmf, n_max):
    queue = 1 - np.cumsum(pmf, axis=1)
    return np.clip(np.stack([queue[:, N - 1] if N - 1 < queue.shape[1] else np.zeros(len(pmf)) for N in range(1, n_max + 1)]),
                   1e-6, 1 - 1e-6)


_LOIS = []


def lois():
    if _LOIS:
        return _LOIS[0]
    S68 = json.load(open(T.SORTIE, encoding='utf-8'))['site']['modele']
    S70 = json.load(open(A.SORTIE, encoding='utf-8'))['site']['modele']
    _LOIS.append({'deux_points': S68['deux_points']['loi'], 't3_reussis': S68['t3_reussis']['loi'], 'lf_reussis': S70['lf_reussis']['loi'],
            'rebonds': S68['rebonds']['loi'], 'passes': S68['passes']['loi'], 'contres': S70['contres']['loi'],
            'interceptions': S70['interceptions']['loi']})
    return _LOIS[0]


def mu(F, b):
    return F['c'] * np.maximum(b, 1e-6) ** F['e']


def composantes(Lo, bases, r):
    """{composante: pmf (lignes r)} ; bases = {deux_points, t3_reussis, lf_reussis, rebonds, passes, contres, interceptions}."""
    out = {'points': pmf_points(mu(Lo['deux_points'], bases['deux_points'][r]), Lo['deux_points']['r'],
                                mu(Lo['t3_reussis'], bases['t3_reussis'][r]), Lo['t3_reussis']['r'],
                                mu(Lo['lf_reussis'], bases['lf_reussis'][r]), Lo['lf_reussis']['r'])}
    for s, K in KM.items():
        out[s] = PC.pmf_nb(mu(Lo[s], bases[s][r]), Lo[s]['r'], K)
    return out


def donnees():
    D = PC.donnees()
    D2 = A.preparer(['contres', 'interceptions', 'rebonds', 'passes', 'points'])
    bases = {'deux_points': D['base']['deux_points'], 't3_reussis': D['base']['t3_reussis'], 'lf_reussis': D['base_lf'],
             'rebonds': D['base']['rebonds'], 'passes': D['base']['passes'],
             'contres': D2['v2']['contres'], 'interceptions': D2['v2']['interceptions']}
    y = D2['y']
    cv = {'points': D['centre']['points'], 'rebonds': D['centre']['rebonds'], 'passes': D['centre']['passes'],
          'contres': D2['v2']['contres'], 'interceptions': D2['v2']['interceptions']}
    reel = {k: sum(y[:, W.IX[p]] for p in parts) for k, parts in COMBOS.items()}
    centre = {k: sum(cv[p] for p in parts) for k, parts in COMBOS.items()}
    return D, bases, reel, centre


def bruts(D, bases):
    Lo = lois()
    rows = np.flatnonzero(D['dix'])
    out = {k: np.full((N_SITE[k], len(D['dix'])), 0.5) for k in COMBOS}
    for i in range(0, len(rows), 40000):
        r = rows[i:i + 40000]
        Cp = composantes(Lo, bases, r)
        for k, parts in COMBOS.items():
            P = Cp[parts[0]]
            for p in parts[1:]:
                P = convoluer(P, Cp[p])
            out[k][:, r] = au_moins(P, N_SITE[k])
    return out


def etude_passee(journal=print):
    t0 = time.time()
    D, bases, reel, centre = donnees()
    B = bruts(D, bases)
    ap = D['ap']
    rec = {}
    for k in COMBOS:
        rec[k] = {}
        for N in range(1, N_SITE[k] + 1):
            h = (reel[k][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    Ch = A.choisir(D, reel, centre, PL, N_SITE, SEUILS)
    R = A.juger(D, reel, centre, PL, Ch, np.isin(D['sa'], T.JUGER), SEUILS)
    for v in R.values():
        v['passe_1'] = T.passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']], 'site': {'recalage': rec, 'choix': Ch},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1177 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None, chemin_suite=None):
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = None
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            ret = set(S.get('retenus') or [])
    except (OSError, ValueError):
        pass
    return {k: {'recalage': X['site']['recalage'][k], 'choix': X['site']['choix'][k]}
            for k in X.get('passent_1') or [] if ret is None or k in ret}


def lois_site(recalages, bases1):
    """{combinaison: [P(≥N) de la loi du joueur recalée (logistique), N = 1..]} pour les combinaisons de « recalages »."""
    Lo = lois()
    b = {k: np.array([float(v)]) for k, v in bases1.items()}
    Cp = composantes(Lo, b, np.array([0]))
    out = {}
    for k, rec in recalages.items():
        parts = COMBOS[k]
        P = Cp[parts[0]]
        for p in parts[1:]:
            P = convoluer(P, Cp[p])
        Bk = au_moins(P, N_SITE[k])[:, 0]
        out[k] = [float(T.recaler(np.array([Bk[N - 1]]), *rec[str(N)])[0]) if str(N) in rec else float(Bk[N - 1])
                  for N in range(1, N_SITE[k] + 1)]
    return out


def tables_site(Ac, bases1, centres1):
    """{combinaison: [P(≥1), …]} d'un joueur ; bases1 / centres1 = ses bases et valeurs centrales (scalaires)."""
    Lo = lois()
    b = {k: np.array([float(v)]) for k, v in bases1.items()}
    Cp = composantes(Lo, b, np.array([0]))
    out = {}
    for k, X in Ac.items():
        parts = COMBOS[k]
        P = Cp[parts[0]]
        for p in parts[1:]:
            P = convoluer(P, Cp[p])
        Bk = au_moins(P, N_SITE[k])[:, 0]
        C = X['choix']
        c = sum(float(centres1[p]) for p in parts)
        q = int(np.searchsorted(np.array(C['bornes']), c, side='right'))
        L, prec = [], 1.0
        for N in range(1, N_SITE[k] + 1):
            ab = X['recalage'].get(str(N))
            pl = float(T.recaler(np.array([Bk[N - 1]]), *ab)[0]) if ab else float(Bk[N - 1])
            pt = min(max(C['taux'][N - 1][q], 1e-6), 1 - 1e-6)
            if C['choix'] == 'H':
                p = pl if C['H'].get(str(N)) else pt
            else:
                abc = C['M'].get(str(N))
                p = float(A.ES.melanger(np.array([pl]), np.array([pt]), abc)[0]) if abc else pl
            prec = min(prec, p)
            L.append(round(prec, 4))
        out[k] = L
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D, bases, reel, centre = donnees()
    sel = A.selection_suite(D)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1177 jugement 2 : {n} lignes à ce jour')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    B = bruts(D, bases)
    rec = p1['site']['recalage']
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    R = A.juger(D, reel, centre, PL, p1['site']['choix'], sel, SEUILS)
    for st, v in R.items():
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('passent_1', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1177 jugement 2 : retenus {res['retenus'] or 'aucun'}")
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
