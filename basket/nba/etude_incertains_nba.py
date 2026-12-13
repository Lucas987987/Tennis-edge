#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_incertains_nba.py — paquet 919 (13/12/2026, Lucas : « fais tout »). Les joueurs « Questionable » dans la
correction du % par les joueurs présents (914). Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le tenant : le % du site (914) — l'écart que donnent les joueurs présents (rotation moins Out / Doubtful), où un joueur
annoncé « Questionable » compte comme s'il jouait sûrement.
Une seule idée : un « Questionable » ne compte que pour sa chance de jouer. D'après l'étude 795 (apprentissage
2021-22 → 2022-23, joueurs de la rotation à 10 minutes et plus), un Questionable ne joue pas 44,0 % du temps, un joueur
de la rotation non cité 4,8 % : son poids relatif est (1 − 0,440) / (1 − 0,048) = 0,588 (fixé ici, pas réappris). Points
de l'équipe = Σ poids × points attendus × 240 / Σ poids × minutes attendues (les autres joueurs : poids 1). Puis la même
correction que 914, p' = logistique(logit(p) + b' × x' / 10), b' appris sur 2021-22 → 2022-23.
JUGER UNE SEULE FOIS sur 2023-24 → 2025-26 contre le % du site (914). RETENU si : ≥ 1 000 matchs ; log loss plus bas d'au
moins 0,001 ; gain dans le même sens sur l'apprentissage ; calibration vue du domicile pas pire (pire tranche d'au moins
200 matchs). Matchs sans Questionable : rien ne change (x' = x).
Sortie : basket/nba/etude_incertains_nba.json.
"""
import collections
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
import etude_calibration_nba as K  # noqa: E402
import etude_force_joueurs_nba as G  # noqa: E402

PAQUET = 919
POIDS_Q = round((1 - 0.440) / (1 - 0.048), 3)
SORTIE = os.path.join(ICI, 'etude_incertains_nba.json')


def incertains(M, R):
    """{(indice, équipe): {pid}} des Questionable du rapport du jour (clé de nom → id d'après les feuilles antérieures)."""
    cle, out = {}, {}
    for i, m in enumerate(M):
        if m.get('exploitable'):
            for code in (m['dom'], m['ext']):
                lig = [x for x in ((R.get(m['jour']) or {}).get('lignes') or []) if x[0] == m['jour'] and x[1] == code]
                q = {cle.get((code, x[3])) for x in lig if x[4] == 'Questionable'} - {None}
                if q:
                    out[(i, code)] = q
            for code in (m['dom'], m['ext']):
                for j in m['joueurs'][code]:
                    cle[(code, E.cle_nom(j[1]))] = j[0]
    return out


def points_ponderes(M, C, v2, Q, poids=POIDS_Q):
    som = collections.defaultdict(lambda: np.zeros(2))
    ip, im = W.IX['points'], W.IX['minutes']
    for r in range(len(C['match'])):
        i, camp = int(C['match'][r]), int(C['camp'][r])
        code = M[i]['dom'] if camp == 0 else M[i]['ext']
        w = poids if C['pid'][r] in Q.get((i, code), ()) else 1.0
        som[(i, camp)] += (w * v2[r, ip], w * v2[r, im])
    out = {}
    for i in {k[0] for k in som}:
        a, b = som.get((i, 0)), som.get((i, 1))
        if a is None or b is None or a[1] < 100 or b[1] < 100:
            continue
        out[i] = (a[0] * 240.0 / a[1], b[0] * 240.0 / b[1])
    return out


def etude(journal=print):
    import fantome_nba as F
    t0 = time.time()
    M, P, _, J795 = W.charger_tout()
    R = F.charger_rapports(E.BLESSURES, M, '2099-01-01')
    X = F.rejouer_tout(M, R)
    (Pv, _), (Pa, _) = X['vivant'], X['absences']
    p0 = np.where(Pa['rapport'], Pa['p'], Pv['p'])
    mu_model = np.where(Pa['rapport'], Pa['mu'], Pv['mu'])
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        coefs = json.load(f)['coefficients']
    with open(os.path.join(ICI, 'etude_force_joueurs_nba.json'), encoding='utf-8') as f:
        b914 = json.load(f)['b']
    pres = G.presents_comme_le_site(M, R)
    C = G.passe_presents(M, P, pres)
    cand = E.previsions_joueurs(C, J795['reglages'])
    mu795 = E.ecart_attendu(P, G.J795_repos(), M)
    Fv = W.passe_v2(M, P, mu795, presents=lambda i, code: pres.get((i, code)))
    v2 = W.predire(W.matrices(C, Fv, cand), coefs)
    Q = incertains(M, R)
    x, xq = np.zeros(len(M)), np.zeros(len(M))
    for i, (a, b) in G.points_equipes(M, C, v2).items():
        x[i] = (a - b) - mu_model[i]
    for i, (a, b) in points_ponderes(M, C, v2, Q).items():
        xq[i] = (a - b) - mu_model[i]
    journal(f'signaux calculés ({time.time() - t0:.0f} s) ; matchs avec un Questionable : {len({k[0] for k in Q})}')
    p914 = G.corriger(p0, x, b914)
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    sa = np.array([m['saison'] for m in M])
    ok = np.array([m['pd'] != m['pe'] for m in M])
    app, jg = ok & np.isin(sa, G.APPRENDRE), ok & np.isin(sa, G.JUGER)
    b = E.pente_decalage(p0[app], xq[app] / 10.0, y[app])
    pq = G.corriger(p0, xq, b)

    def m_(ou, pp):
        return K.mesures([float(v) for v in pp[ou]], [int(v) for v in y[ou]])
    a0, a1, j0, j1 = m_(app, p914), m_(app, pq), m_(jg, p914), m_(jg, pq)
    g_j, g_a = round(j0['log_loss'] - j1['log_loss'], 5), round(a0['log_loss'] - a1['log_loss'], 5)
    touches = int(np.sum(jg & (np.abs(xq - x) > 1e-9)))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].rstrip(), 'poids_questionable': POIDS_Q, 'b': round(b, 5),
           'b_914': b914, 'matchs_juges_touches': touches,
           'apprentissage': {'tenant': a0, 'candidat': a1, 'gain_log_loss': g_a},
           'juge': {'saisons': list(G.JUGER), 'tenant': j0, 'candidat': j1, 'gain_log_loss': g_j},
           'verdict': {'retenu': bool(j0['n'] >= K.MIN_MATCHS and g_j >= K.MIN_GAIN and g_a > 0
                                      and j1['pire_ecart_tranche_pts'] <= j0['pire_ecart_tranche_pts'])},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"919 : b' {res['b']} · jugé {j0['n']} matchs ({touches} touchés) : log loss {j0['log_loss']} → {j1['log_loss']} "
            f"(gain {g_j}) · apprentissage {g_a} · pire tranche {j0['pire_ecart_tranche_pts']} → {j1['pire_ecart_tranche_pts']} · "
            f"RETENU : {res['verdict']['retenu']}")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
