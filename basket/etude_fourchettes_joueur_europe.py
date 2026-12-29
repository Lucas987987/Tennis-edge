#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_fourchettes_joueur_europe.py — paquet 1176 (29/12/2026, Lucas : « fais 1, 2, 3, 4 et 5 »). Les fourchettes
« 8 fois sur 10 » et « 5 fois sur 10 » de l'EuroLeague et de l'EuroCup tirées de la même loi que le % « au moins N » propre
au joueur (1173, 1174) — la méthode NBA 1175. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Critères : ceux dont le % propre au joueur est branché — EuroLeague points, tirs à 2 points (1173), tirs à 3 points (1174) ;
EuroCup points, tirs à 3 points (1173). Probabilités P(≥ N) rendues décroissantes ; lignes d'au moins 10 minutes.
Fourchette pour un niveau q : bas = nombre de N avec P(≥ N) ≥ q, haut = nombre de N avec P(≥ N) > 1 − q ; q80 dans
0,80 → 0,95 et q50 dans 0,60 → 0,85 (pas de 0,01) choisis sur 2020-21 (couverture la plus proche de 80 %, de 50 %).
Tenant : les fourchettes v2 de 916 sur la valeur centrale v2.
JUGEMENT 1 (2021-22 → 2025-26, au moins 1 000 lignes) : RETENU-1 si couverture 80 entre 75 et 85 % ET couverture 50 entre
45 et 55 % ET (largeur moyenne 80 pas plus grande que celle du tenant OU couverture 80 du tenant hors de 75-85 %).
Branché si RETENU-1 et si le % du critère l'est ; JUGEMENT 2 (30/12/2026 → 28/02/2027, à partir du 01/03/2027, au moins
1 500 lignes par compétition), mêmes conditions ; retiré s'il n'y passe pas.
Sortie : basket/etude_fourchettes_joueur_europe.json ; jugement 2 : etude_fourchettes_joueur_europe_suite.json.

Usage : python basket/etude_fourchettes_joueur_europe.py [--juger-suite | --compter-suite]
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
import etude_seuils_joueur_nba as ES  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_fourchettes_joueur_nba as FN  # noqa: E402

PAQUET = 1176
CRITERES = {'E': ('points', 't2_reussis', 't3_reussis'), 'U': ('points', 't3_reussis')}
SORTIE = os.path.join(ICI, 'etude_fourchettes_joueur_europe.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_fourchettes_joueur_europe_suite.json')
LANCER_LE = dt.date(2027, 3, 1)


def matrices():
    DATA, _ = LE.donnees()
    P73 = json.load(open(LE.SORTIE, encoding='utf-8'))['site']
    Ch74 = json.load(open(RS.SORTIE, encoding='utf-8'))['site']
    V = json.load(open(os.path.join(ICI, 'etude_joueurs_v2_europe.json'), encoding='utf-8'))['competitions']
    out = {}
    for comp, X in DATA.items():
        S = P73[comp]
        B = LE.brut_points(X, S['modele'])
        PL = LE.PL_de(X, S['modele'], S['recalage_points'], B)
        M = {}
        for st in CRITERES[comp]:
            L = []
            for N in range(1, LE.N_SITE[st] + 1):
                pl = PL(st, N)
                if comp == 'E' and st == 't3_reussis':
                    L.append(RS.p_candidat(Ch74['E'], st, N, pl, X['centre'][st])[1])
                    continue
                C = S['choix'][st]
                pt = np.clip(np.array(C['taux'][N - 1])[np.searchsorted(np.array(C['bornes']), X['centre'][st], side='right')], 1e-6, 1 - 1e-6)
                if C['choix'] == 'H':
                    L.append(pl if C['H'].get(str(N)) else pt)
                else:
                    L.append(ES.melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl)
            M[st] = (np.minimum.accumulate(np.array(L), axis=0), X['reel'][st], X['centre'][st], V[comp]['stats'][st]['fourchettes'])
        out[comp] = (X['D'], M)
    return out


def tenant(Fq, c):
    q = np.array(Fq['quantiles'])[np.searchsorted(np.array(Fq['bornes']), c, side='right')]
    b = np.maximum(0.0, c[:, None] + q)
    b8, h8 = np.ceil(b[:, 0] * 10 - 1e-9) / 10, np.floor(b[:, 3] * 10 + 1e-9) / 10
    return np.minimum(b8, h8), h8


def juger(D, M, choix, sel):
    R = {}
    jg = sel & D['dix']
    for st, (P, y, c, Fq) in M.items():
        if jg.sum() <= 30:
            R[st] = {'n': int(jg.sum())}
            continue
        c80, l80 = FN.couverture(P[:, jg], y[jg], choix[st]['q80'])
        c50, _ = FN.couverture(P[:, jg], y[jg], choix[st]['q50'])
        b8, h8 = tenant(Fq, c[jg])
        R[st] = {'n': int(jg.sum()), 'couverture_80': round(c80, 4), 'couverture_50': round(c50, 4), 'largeur_80': round(l80, 2),
                 'tenant_couverture_80': round(float(np.mean((y[jg] >= b8) & (y[jg] <= h8))), 4),
                 'tenant_largeur_80': round(float(np.mean(h8 - b8)), 2)}
    return R


def passe(v, minimum=LE.MIN_JUGE):
    return bool('couverture_80' in v and v['n'] >= minimum and FN.passe(dict(v, n=v['n']), 0))


def etude_passee(journal=print):
    t0 = time.time()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'passent_1': {}, 'site': {}}
    for comp, (D, M) in matrices().items():
        sel = np.isin(D['sa'], ES.SELECTION) & D['dix']
        choix = {}
        for st, (P, y, _, _) in M.items():
            choix[st] = {'q80': min(FN.Q80, key=lambda q: abs(FN.couverture(P[:, sel], y[sel], q)[0] - 0.80)),
                         'q50': min(FN.Q50, key=lambda q: abs(FN.couverture(P[:, sel], y[sel], q)[0] - 0.50))}
        R = juger(D, M, choix, (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1]))
        for v in R.values():
            v['passe_1'] = passe(v)
        res['jugement_1'][comp] = R
        res['passent_1'][comp] = [k for k, v in R.items() if v['passe_1']]
        res['site'][comp] = choix
        journal(f"1176 {comp} : passent {res['passent_1'][comp] or 'aucun'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def actifs(chemin=None, chemin_suite=None):
    """{comp: {critère: (q80, q50)}} branchés et pas retirés."""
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
            ret = S.get('retenus') or {}
    except (OSError, ValueError):
        pass
    out = {}
    for comp, L in (X.get('passent_1') or {}).items():
        d = {k: (X['site'][comp][k]['q80'], X['site'][comp][k]['q50']) for k in L if ret is None or k in (ret.get(comp) or [])}
        if d:
            out[comp] = d
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    p1 = json.load(open(SORTIE, encoding='utf-8')) if juger_ else None
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': {}, 'a_retirer': {}, 'lignes_a_ce_jour': {}}
    for comp, (D, M) in matrices().items():
        sel = np.array([LE.DU <= (j.date() if hasattr(j, 'date') else j) <= LE.AU for j in D['jours']], dtype=bool)
        if not juger_:
            res['lignes_a_ce_jour'][comp] = int((sel & D['dix']).sum())
            continue
        R = juger(D, M, p1['site'][comp], sel)
        for st, v in R.items():
            v['passe_2'] = passe(v, LE.MIN_SUITE)
            v['retenu'] = bool(v['passe_2'] and st in p1['passent_1'].get(comp, []))
        res['jugement_2'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v.get('retenu')]
        res['a_retirer'][comp] = [k for k in p1['passent_1'].get(comp, []) if not R.get(k, {}).get('retenu')]
    journal(f"1176 jugement 2 : {res['retenus'] if juger_ else res['lignes_a_ce_jour']}")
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
