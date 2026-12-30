#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_nouveaux_equipe_nba.py — paquet 1206 (30/12/2026, Lucas : « oui »). Les joueurs NBA NOUVEAUX DANS LEUR
ÉQUIPE (transfert, signature en cours de saison). L'audit 1203 (descriptif, aveu : vu avant cette règle) : leurs % « au
moins N » sont trop bas (réel au-dessus de l'annoncé de 1,6 à 2,3 points pour les rebonds et les combinaisons), sur peu de
lignes. Cause probable : leur passé récent vient d'un autre rôle, dans une autre équipe. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
« Nouveau » : la caractéristique « nouveau dans l'équipe » de 913 (connue avant le match). Tenant : la chaîne du site
(1185 / 1182, puis 1190 avec les décisions de Lucas). Candidat : logit(p') = logit(p) + δ(critère) pour les nouveaux
(les autres : rien), δ appris sur 2016-17 → 2019-20 (joueurs entrés). Critères : points, 2 points, 3 points, rebonds,
passes et les quatre combinaisons.
JUGEMENT 1 sur 2021-22 → 2025-26 (joueurs entrés), par critère, sur les NOUVEAUX : RETENU-1 si au moins 1 000 lignes ET
gain de log loss ≥ 0,002 ET z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point.
Retenu : appliqué sur le site aux joueurs nouveaux dans leur équipe. JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à
partir du 01/03/2027 (au moins 500 lignes de nouveaux), mêmes conditions ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_nouveaux_equipe_nba.json.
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
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_scenario_match_nba as S  # noqa: E402
import etude_joueur_moins_10_min_nba as MM  # noqa: E402
import etude_statut_rapport_nba as INC  # noqa: E402

PAQUET = 1206
PHASES = {10: 0, 11: 0, 12: 1, 1: 1, 2: 1, 3: 2, 4: 2}
NOMS = ('oct-nov', 'dec-fev', 'mars-avril')
APPRENDRE = (2016, 2017, 2018, 2019)
SORTIE = os.path.join(ICI, 'etude_nouveaux_equipe_nba.json')


def phase_du_mois(mois):
    return PHASES.get(int(mois), -1)


def tables_par_morceaux(D, bases, rows, pas=40000):
    """La chaîne du site, par morceaux de lignes (mémoire) : {critère: {N - 1: P(≥ N)}} aux seuils jugés seulement."""
    out = {k: {N - 1: [] for N in MM.SEUILS[k]} for k in S.CRIT}
    for i in range(0, len(rows), pas):
        Tb = S.tables_tenant(D, bases, rows[i:i + pas])
        for k in S.CRIT:
            for N in MM.SEUILS[k]:
                out[k][N - 1].append(np.asarray(Tb[k][N - 1]))
        del Tb
    return {k: {n: np.concatenate(v) for n, v in d.items()} for k, d in out.items()}


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, entre, mins = S.donnees()
    D2 = A.preparer(['points'])
    nouv = np.asarray(D2['Z']['nouveau']) > 0.5
    rows = np.flatnonzero(entre & nouv & np.isin(D['sa'], APPRENDRE + T.JUGER))
    P = tables_par_morceaux(D, bases, rows)
    journal(f'1206 : tables du site prêtes ({time.time() - t0:.0f} s) · {len(rows)} lignes de nouveaux')
    sa = D['sa'][rows]
    app, jg = np.isin(sa, APPRENDRE), np.isin(sa, T.JUGER)
    match = D['C']['match'][rows]
    R1, delta = {}, {}
    for k in S.CRIT:
        pa = np.concatenate([P[k][N - 1][app] for N in MM.SEUILS[k]])
        ha = np.concatenate([(reel[k][rows][app] >= N).astype(float) for N in MM.SEUILS[k]])
        dl = INC.apprendre_delta(pa, ha) if len(pa) >= 500 else 0.0
        delta[k] = round(dl, 4)
        L0, L1, A0, A1, H = [], [], [], [], []
        for N in MM.SEUILS[k]:
            p0 = np.clip(P[k][N - 1][jg], 1e-6, 1 - 1e-6)
            p1 = np.clip(1 / (1 + np.exp(-(np.log(p0 / (1 - p0)) + dl))), 1e-6, 1 - 1e-6)
            h = (reel[k][rows][jg] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
        g, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), match[jg])
        Hc = np.concatenate(H)
        v = {'n': int(jg.sum()), 'gain': round(float(g), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc),
             'ecart_tenant_pts': round(100 * float(Hc.mean() - np.concatenate(A0).mean()), 2),
             'ecart_candidat_pts': round(100 * float(Hc.mean() - np.concatenate(A1).mean()), 2), 'delta': delta[k]}
        v['passe_1'] = bool(v['n'] >= 1000 and T.passe(v))
        R1[k] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R1, 'retenus': [k for k, v in R1.items() if v['passe_1']], 'site': {'delta': delta},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1206 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None):
    """{clé de la fiche: {phase: δ}} des critères retenus (jugement 2 compris) ; {} sinon."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = list(X.get('retenus') or [])
    try:
        with open((chemin or SORTIE).replace('.json', '_suite.json'), encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            ret = [k for k in ret if k in (Sx.get('retenus') or [])]
    except (OSError, ValueError):
        pass
    return {MM.CLE[k]: X['site']['delta'][k] for k in ret}


def corriger(table, d):
    """σ(logit p + δ), décroissant."""
    out, prec = [], 1.0
    for p in table:
        q = min(max(float(p), 1e-6), 1 - 1e-6)
        prec = min(prec, 1 / (1 + np.exp(-(np.log(q / (1 - q)) + d))))
        out.append(round(float(prec), 4))
    return out


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : δ figé, matchs du 30/12/2026 au 28/02/2027 (saison régulière), à partir du 01/03/2027."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < T.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    D, bases, reel, entre, mins = S.donnees()
    D2 = A.preparer(['points'])
    nouv = np.asarray(D2['Z']['nouveau']) > 0.5
    sel = A.selection_suite(D2) & entre & nouv if hasattr(A, 'selection_suite') else entre & nouv
    rows = np.flatnonzero(sel)
    if not juger_:
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': int(len(rows))}
    X0 = json.load(open(SORTIE, encoding='utf-8'))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': {}, 'retenus': []}
    if len(rows) == 0:
        return res
    P = tables_par_morceaux(D, bases, rows)
    match = D['C']['match'][rows]
    for k in X0.get('retenus') or []:
        dl = X0['site']['delta'][k]
        L0, L1, A0, A1, H = [], [], [], [], []
        for N in MM.SEUILS[k]:
            p0 = np.clip(P[k][N - 1], 1e-6, 1 - 1e-6)
            p1 = np.clip(1 / (1 + np.exp(-(np.log(p0 / (1 - p0)) + dl))), 1e-6, 1 - 1e-6)
            h = (reel[k][rows] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
        g, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), match)
        Hc = np.concatenate(H)
        v = {'n': int(len(rows)), 'gain': round(float(g), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc)}
        v['retenu'] = bool(v['n'] >= 500 and T.passe(v))
        res['jugement_2'][k] = v
        if v['retenu']:
            res['retenus'].append(k)
    journal(f"1206 jugement 2 : retenus {res['retenus'] or 'aucun'}")
    return res


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())

if '--juger-suite' in sys.argv[1:] and __name__ == '__main__':
    _r = etude_suite(True)
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
    sys.exit(0)
