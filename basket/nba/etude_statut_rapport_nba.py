#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_statut_rapport_nba.py — paquet 1204 (30/12/2026, Lucas : « lance tout »). Les joueurs NBA « INCERTAINS » au
rapport officiel des blessures. Les % « au moins N » supposent qu'un joueur qui joue joue normalement ; un joueur annoncé
Probable, Questionable ou Doubtful qui finit par jouer est souvent diminué ou limité en minutes. Étude sportive seulement.
(Différente de 919, etude_incertains_nba.py, qui traitait les « Questionable » dans le % d'équipe.)

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Statut : celui du dernier rapport officiel paru AVANT le coup d'envoi (étude 795 : rapports depuis 2021-22), classé en
« probable » (Probable) et « incertain » (Questionable ou Doubtful) ; les autres joueurs : « non cité ».
Population : joueurs ENTRÉS (comme 1190) des matchs dont le rapport précède le coup d'envoi. Tenant : la chaîne du site
(1185 / 1182, puis 1190 avec les décisions de Lucas). Candidat : logit(p') = logit(p) + δ(classe, critère), un δ par
classe (probable, incertain) et par critère, appris sur 2021-22 → 2022-23 (non cités : δ = 0).
JUGEMENT 1 sur 2023-24 → 2025-26, par critère (points, 2 points, 3 points, rebonds, passes, et les quatre combinaisons),
sur les joueurs CONCERNÉS (probables et incertains) : RETENU-1 si au moins 1 000 lignes ET gain de log loss ≥ 0,002 ET
z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point. Retenu : appliqué sur le site au
statut du dernier rapport lu (le worker relit déjà les rapports, paquet 1081). JUGEMENT 2 : matchs de saison régulière du
30/12/2026 au 28/02/2027, à partir du 01/03/2027 ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_statut_rapport_nba.json.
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

PAQUET = 1204
APPRENDRE, JUGER = (2021, 2022), (2023, 2024, 2025)
CLASSES = {'Probable': 1, 'Questionable': 2, 'Doubtful': 2}
SORTIE = os.path.join(ICI, 'etude_statut_rapport_nba.json')


def statuts(M, C):
    """classe de chaque ligne : 0 non cité, 1 probable, 2 incertain ; -1 sans rapport avant le match."""
    R, _ = E.charger_rapports(os.path.join(ICI, 'blessures'), M)
    out = np.full(len(C['match']), -1, dtype=np.int8)
    cache = {}
    for n, (i, camp) in enumerate(zip(C['match'], C['camp'])):
        m = M[int(i)]
        if m['saison'] < 2021:
            continue
        r = R.get(m['jour'])
        if r is None or r['heure'] is None or not r['lignes'] or m['heure_ny'] < r['heure']:
            continue
        code = m['dom'] if int(camp) == 0 else m['ext']
        if [m['jour'], code] in r['non_transmis']:
            continue
        cle = (m['jour'], code)
        if cle not in cache:
            cache[cle] = {x[3]: x[4] for x in r['lignes'] if x[0] == m['jour'] and x[1] == code}
        st = cache[cle].get(E.cle_nom(C['nom'][n]))
        out[n] = CLASSES.get(st, 0)
    return out


def apprendre_delta(p, h):
    """δ (logit) qui minimise la log loss de σ(logit p + δ) : Newton à une dimension, borné."""
    x = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    d = 0.0
    for _ in range(50):
        q = 1 / (1 + np.exp(-(x + d)))
        g, H = float(np.sum(q - h)), float(np.sum(q * (1 - q))) + 1e-9
        step = max(min(g / H, 1.0), -1.0)
        d -= step
        if abs(step) < 1e-9:
            break
    return float(max(min(d, 3.0), -3.0))


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, entre, mins = S.donnees()
    D2 = A.preparer(['points'])
    cl = statuts(D2['M'], D2['C'])
    journal(f'1204 : statuts lus ({time.time() - t0:.0f} s) · probables {int((cl == 1).sum())}, incertains {int((cl == 2).sum())}')
    ok = entre & (cl >= 0)
    rows = np.flatnonzero(ok & np.isin(D['sa'], APPRENDRE + JUGER))
    P = S.tables_tenant(D, bases, rows)
    sa, c_r = D['sa'][rows], cl[rows]
    app, jg = np.isin(sa, APPRENDRE), np.isin(sa, JUGER)
    match = D['C']['match'][rows]
    R1, delta = {}, {}
    for k in S.CRIT:
        delta[k] = {}
        P1 = {N: P[k][N - 1].copy() for N in MM.SEUILS[k]}
        for c in (1, 2):
            pa = np.concatenate([P[k][N - 1][app & (c_r == c)] for N in MM.SEUILS[k]])
            ha = np.concatenate([(reel[k][rows][app & (c_r == c)] >= N).astype(float) for N in MM.SEUILS[k]])
            dl = apprendre_delta(pa, ha) if len(pa) >= 200 else 0.0
            delta[k][str(c)] = round(dl, 4)
            for N in MM.SEUILS[k]:
                m = c_r == c
                x = np.log(np.clip(P1[N][m], 1e-6, 1 - 1e-6) / (1 - np.clip(P1[N][m], 1e-6, 1 - 1e-6)))
                P1[N][m] = 1 / (1 + np.exp(-(x + dl)))
        cc = jg & (c_r > 0)
        L0, L1, A0, A1, H = [], [], [], [], []
        for N in MM.SEUILS[k]:
            p0, p1 = np.clip(P[k][N - 1][cc], 1e-6, 1 - 1e-6), np.clip(P1[N][cc], 1e-6, 1 - 1e-6)
            h = (reel[k][rows][cc] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
        gain, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), match[cc])
        Hc = np.concatenate(H)
        v = {'n': int(cc.sum()), 'gain': round(float(gain), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc),
             'ecart_tenant_pts': round(100 * float(Hc.mean() - np.concatenate(A0).mean()), 2),
             'delta_probable': delta[k]['1'], 'delta_incertain': delta[k]['2']}
        v['passe_1'] = bool(v['n'] >= 1000 and T.passe(v))
        R1[k] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'lignes': {'probables': int(((cl == 1) & ok).sum()), 'incertains': int(((cl == 2) & ok).sum()), 'avec_rapport': int(ok.sum())},
           'jugement_1': R1, 'retenus': [k for k, v in R1.items() if v['passe_1']], 'site': {'delta': delta},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1204 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
