#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_moment_saison_nba.py — paquet 1205 (30/12/2026, Lucas : « lance tout »). Le MOMENT DE LA SAISON dans les
% « au moins N » des joueurs NBA. L'audit 1203 (descriptif, aveu : vu avant cette règle) : en octobre-novembre les %
annoncés sont trop hauts (environ −1,3 point pour les points, −1,6 pour les combinaisons), en mars-avril trop bas (+1,3
pour les points). Cause probable : les valeurs des joueurs s'appuient sur des moyennes avec oubli qui portent encore la
saison passée en début de saison et suivent la montée en charge de fin de saison avec retard. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Phases (saison régulière seulement ; play-off et play-in : rien, 1183 s'en occupe) : octobre-novembre, décembre-février,
mars-avril. Tenant : la chaîne du site (1185 / 1182, puis 1190 avec les décisions de Lucas). Candidat :
logit(p') = logit(p) + δ(phase, critère), appris sur 2016-17 → 2019-20 (joueurs entrés). Critères : points, 2 points,
3 points, rebonds, passes et les quatre combinaisons.
JUGEMENT 1 sur 2021-22 → 2025-26 (saison régulière, joueurs entrés), par critère : RETENU-1 si gain de log loss ≥ 0,002
ET z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point ; information : le gain dans
chaque phase. Retenu : appliqué sur le site selon la date du match. JUGEMENT 2 : matchs de saison régulière du 30/12/2026
au 28/02/2027 (phase décembre-février seulement), puis un second contrôle sur mars-avril 2027 à partir du 01/05/2027 ;
retiré s'il échoue à l'un des deux.
Sortie : basket/nba/etude_moment_saison_nba.json.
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

PAQUET = 1205
PHASES = {10: 0, 11: 0, 12: 1, 1: 1, 2: 1, 3: 2, 4: 2}
NOMS = ('oct-nov', 'dec-fev', 'mars-avril')
APPRENDRE = (2016, 2017, 2018, 2019)
SORTIE = os.path.join(ICI, 'etude_moment_saison_nba.json')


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
    Mm = D2['M']
    mids = D['C']['match']
    mois = np.array([int(str(m['jour'])[5:7]) for m in Mm])[mids]
    reg = np.array([(m.get('type') or 'reguliere') == 'reguliere' for m in Mm])[mids]
    ph = np.array([phase_du_mois(x) for x in mois])
    ok = entre & reg & (ph >= 0)
    rows = np.flatnonzero(ok & np.isin(D['sa'], APPRENDRE + T.JUGER))
    P = tables_par_morceaux(D, bases, rows)
    journal(f'1205 : tables du site prêtes ({time.time() - t0:.0f} s) · {len(rows)} lignes')
    sa, p_r = D['sa'][rows], ph[rows]
    app, jg = np.isin(sa, APPRENDRE), np.isin(sa, T.JUGER)
    match = mids[rows]
    R1, delta = {}, {}
    for k in S.CRIT:
        delta[k] = {}
        P1 = {N: P[k][N - 1].copy() for N in MM.SEUILS[k]}
        for f in range(3):
            pa = np.concatenate([P[k][N - 1][app & (p_r == f)] for N in MM.SEUILS[k]])
            ha = np.concatenate([(reel[k][rows][app & (p_r == f)] >= N).astype(float) for N in MM.SEUILS[k]])
            dl = INC.apprendre_delta(pa, ha) if len(pa) >= 1000 else 0.0
            delta[k][NOMS[f]] = round(dl, 4)
            m = p_r == f
            for N in MM.SEUILS[k]:
                x = np.log(np.clip(P1[N][m], 1e-6, 1 - 1e-6) / (1 - np.clip(P1[N][m], 1e-6, 1 - 1e-6)))
                P1[N][m] = 1 / (1 + np.exp(-(x + dl)))

        def mesure(masque):
            L0, L1, A0, A1, H = [], [], [], [], []
            for N in MM.SEUILS[k]:
                p0, p1 = np.clip(P[k][N - 1][masque], 1e-6, 1 - 1e-6), np.clip(P1[N][masque], 1e-6, 1 - 1e-6)
                h = (reel[k][rows][masque] >= N).astype(float)
                L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
            g, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), match[masque])
            Hc = np.concatenate(H)
            return {'n': int(masque.sum()), 'gain': round(float(g), 5), 'z': round(float(z), 1),
                    'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc),
                    'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc),
                    'ecart_tenant_pts': round(100 * float(Hc.mean() - np.concatenate(A0).mean()), 2),
                    'ecart_candidat_pts': round(100 * float(Hc.mean() - np.concatenate(A1).mean()), 2)}
        v = mesure(jg)
        v['par_phase'] = {NOMS[f]: mesure(jg & (p_r == f)) for f in range(3)}
        v['delta'] = delta[k]
        v['passe_1'] = bool(T.passe(v))
        R1[k] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R1, 'retenus': [k for k, v in R1.items() if v['passe_1']], 'site': {'delta': delta, 'phases': PHASES},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1205 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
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


if __name__ == '__main__':
    sys.exit(main())
