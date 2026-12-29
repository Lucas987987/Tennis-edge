#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_doubles_joueur_nba.py — paquet 1172 (29/12/2026, Lucas : « fais tout »). Double-double et triple-double
NBA à partir des nouvelles tables « au moins N » propres au joueur. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Tenant : la méthode du site (918 C) — q_k = P(catégorie k ≥ 10) par les tables décalées sur les centres v2 du site,
k ∈ {points, rebonds, passes, interceptions, contres} ; p_ind = P(au moins 2 sur 5) (3 pour le triple-double) si
indépendantes ; p = logistique(a·logit(p_ind) + b) avec a, b figés de 918.
Candidat : la même chose, mais q_points, q_rebonds, q_passes = P(≥ 10) des lois propres au joueur figées (points : 1171 ;
rebonds et passes : 1169) ; interceptions et contres inchangés ; a, b réappris sur 2016-17 → 2019-20.
Lignes : matchs d'au moins 10 minutes. JUGEMENT 1 (2021-22 → 2025-26), séparément pour le double-double et le triple-double :
RETENU-1 si log loss plus bas que le tenant avec z > 3 (grappes de match) ET calibré (tranches de 10 points d'au moins 200
cas, 3 points d'écart au plus) ET pire tranche pas pire que celle du tenant de plus d'un point.
Branché si RETENU-1 (décision de Lucas pour 1168), seulement si les lois dont il dépend sont branchées. JUGEMENT 2 : matchs
de saison régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins 3 000 lignes), mêmes conditions ; retiré
s'il n'y passe pas.
Sortie : basket/nba/etude_doubles_joueur_nba.json ; jugement 2 : etude_doubles_joueur_suite_nba.json.

Usage : python basket/nba/etude_doubles_joueur_nba.py [--juger-suite | --compter-suite]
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
import etude_joueurs_v2_nba as W  # noqa: E402
import etude_tables_dd_nba as G8  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_seuils_joueur_nba as ES  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_points_composes_nba as PC  # noqa: E402

PAQUET = 1172
SORTIE = os.path.join(ICI, 'etude_doubles_joueur_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_doubles_joueur_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)
SEUIL_Z, MAX_TRANCHE = 3.0, 3.0


def donnees():
    D = PC.donnees()                                        # bases et centres des lois (comme 1168-1171)
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        V2 = json.load(f)
    D['v2_site'] = W.predire(D['Z'], V2['coefficients'])
    with open(G8.SORTIE, encoding='utf-8') as f:
        G = json.load(f)
    tabs = {c: (G['tables'][c]['table'] if c in G['tables'] else V2['stats'][c]['table']) for c in W.CAT_DD}
    D['q_tenant'] = np.column_stack([G8.proba_decalee(tabs[c], D['v2_site'][:, W.IX[c]], np.full(len(D['dix']), 10.0))
                                     for c in W.CAT_DD])
    D['ab_918'] = {k: b['a_b'] for k, b in G['c']['doubles'].items()}
    c10 = sum((D['y'][:, W.IX[k]] >= 10).astype(int) for k in W.CAT_DD)
    D['yy'] = {'dd': (c10 >= 2).astype(float), 'td': (c10 >= 3).astype(float)}
    return D


def q_candidat(D):
    """P(≥ 10) des lois propres au joueur pour points (1171), rebonds et passes (1169) ; le reste comme le tenant."""
    Q = D['q_tenant'].copy()
    p68 = json.load(open(T.SORTIE, encoding='utf-8'))['site']['modele']
    Ch69 = json.load(open(ES.SORTIE, encoding='utf-8'))['site']['choix']
    for st in ('rebonds', 'passes'):
        bornes, dk = ES.deciles(D, st)
        _, _, pc, _ = ES.candidat(D, p68, Ch69, st, 10, dk, len(bornes) + 1)
        Q[:, W.CAT_DD.index(st)] = pc
    S71 = json.load(open(PC.SORTIE, encoding='utf-8'))['site']
    B = PC.brut(D, json.load(open(T.SORTIE, encoding='utf-8'))['site'], json.load(open(A.SORTIE, encoding='utf-8'))['site'])
    pl = T.recaler(B[9], *S71['recalage']['10'])
    Ch = S71['choix']['points']
    pt = np.clip(np.array(Ch['taux'][9])[np.searchsorted(np.array(Ch['bornes']), D['centre']['points'], side='right')], 1e-6, 1 - 1e-6)
    Q[:, 0] = (pl if Ch['H'].get('10') else pt) if Ch['choix'] == 'H' else ES.melanger(pl, pt, Ch['M']['10'])
    return Q


def proba(Q, k, ab):
    return E.sig(np.column_stack([G8.logit(G8.au_moins_k(Q, k)), np.ones(len(Q))]) @ np.array(ab))


def juger(D, Qc, ab_c, sel):
    jg = sel & D['dix']
    R = {}
    for quoi, k in (('dd', 2), ('td', 3)):
        yy = D['yy'][quoi]
        p0, p1 = proba(D['q_tenant'], k, D['ab_918'][quoi]), proba(Qc, k, ab_c[quoi])
        if jg.sum() <= 30:
            R[quoi] = {'n': int(jg.sum())}
            continue
        d = E.log_loss(p0[jg], yy[jg]) - E.log_loss(p1[jg], yy[jg])
        g, _, z = E.gain_grappes(d, D['C']['match'][jg])
        c0, c1 = T.calibration(p0[jg], yy[jg]), T.calibration(p1[jg], yy[jg])
        R[quoi] = {'n': int(jg.sum()), 'taux_reel': round(float(yy[jg].mean()), 4), 'gain': round(float(g), 6),
                   'z': round(float(z), 1), 'pire_tranche_tenant': c0, 'pire_tranche_candidat': c1}
    return R


def passe(v, minimum=0):
    if 'gain' not in v:
        return False
    c0, c1 = v['pire_tranche_tenant'], v['pire_tranche_candidat']
    return bool(v['n'] >= minimum and v['gain'] > 0 and v['z'] > SEUIL_Z and (c1 is None or c1 <= MAX_TRANCHE)
                and (c0 is None or c1 is None or c1 <= c0 + 1.0))


def etude_passee(journal=print):
    t0 = time.time()
    D = donnees()
    Qc = q_candidat(D)
    ap = D['ap']
    ab_c = {}
    for quoi, k in (('dd', 2), ('td', 3)):
        X = np.column_stack([G8.logit(G8.au_moins_k(Qc, k)), np.ones(len(Qc))])
        ab_c[quoi] = [round(float(v), 6) for v in W.regression_logistique(X[ap], D['yy'][quoi][ap])]
    R = juger(D, Qc, ab_c, np.isin(D['sa'], T.JUGER))
    for v in R.values():
        v['passe_1'] = passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']], 'site': {'a_b': ab_c},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1172 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None, chemin_suite=None):
    """{'dd'|'td': [a, b]} branchés et pas retirés."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    retires = set()
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            retires = {k for k in X.get('passent_1') or [] if k not in (S.get('retenus') or [])}
    except (OSError, ValueError):
        pass
    return {k: X['site']['a_b'][k] for k in X.get('passent_1') or [] if k not in retires}


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D = donnees()
    sel = A.selection_suite(D)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1172 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/03/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    R = juger(D, q_candidat(D), p1['site']['a_b'], sel)
    for st, v in R.items():
        v['passe_2'] = passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('passent_1', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1172 jugement 2 : retenus {res['retenus'] or 'aucun'} · à retirer {res['a_retirer'] or 'aucun'}")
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
