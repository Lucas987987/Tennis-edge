#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_t3_tables_joueurs_nba.py — paquet 1165 (29/12/2026, Lucas : « Fais-le »). Suite de 1164 : les 3 points
réussis montraient une « persistance » par joueur contre la valeur centrale, sans doute due au découpage d'un petit
nombre entier. Ici on juge ce que la fiche affiche vraiment : les probabilités « au moins N ». Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Valeur centrale : la chaîne v2 (minutes puis 3 points réussis, 913), apprise sur 2016-17 → 2019-20, figée.
Probabilité annoncée p_N = part des matchs d'apprentissage (au moins 10 minutes) du même décile de valeur centrale où le
joueur a réussi AU MOINS N tirs à 3 points (la table de 918 en version simple), pour N = 1, 2, 3.
Écart d'un match : 1{réel ≥ N} − p_N (positif : plus souvent qu'annoncé). Matchs à 10 minutes ou plus.
Pour chaque joueur-saison avec au moins 20 matchs dans CHAQUE moitié (avant / après son match du milieu) : écart moyen en
1re moitié (A) et en 2e moitié (B).
JUGER UNE SEULE FOIS sur 2021-22 → 2025-26 ; 2026-27 en information.
Mesure (par N) : écart moyen en 2e moitié du quintile des joueurs les plus « au-dessus » en 1re moitié, moins celui du
quintile le plus « au-dessous » (points de %) ; z par rééchantillonnage des joueurs-saisons (2 000 tirages, graine 1165).
Témoin du vrai zéro : les mêmes écarts redistribués au hasard entre les joueurs de la même saison (graine 1165) — sans
effet du joueur, la mesure doit y être nulle.
RETENU (par N) si : au moins 300 joueurs-saisons, écart entre quintiles ≥ 4 points, z > 3, et le témoin sous 1 point.
Retenu : une étude de correction des tables propre au joueur (règle à écrire), rien n'est branché ici.
Sortie : basket/nba/etude_t3_tables_joueurs_nba.json (aucun nom de joueur).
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

PAQUET = 1165
APPRENDRE = (2016, 2017, 2018, 2019)
JUGER = (2021, 2022, 2023, 2024, 2025)
INFO = (2026,)
NS = (1, 2, 3)
MIN_MOITIE, MIN_JS, ECART_MIN, Z_MIN, TEMOIN_MAX = 20, 300, 4.0, 3.0, 1.0
SORTIE = os.path.join(ICI, 'etude_t3_tables_joueurs_nba.json')


def halves(groupes, v):
    out = []
    for idx in groupes.values():
        idx = np.array(sorted(idx))
        k = len(idx) // 2
        if k >= MIN_MOITIE and len(idx) - k >= MIN_MOITIE:
            out.append((v[idx[:k]].mean(), v[idx[k:]].mean()))
    return np.array(out) if out else np.zeros((0, 2))


def mesure(AB, graine):
    if len(AB) < 10:
        return None
    rng = np.random.default_rng(graine)

    def ec(x):
        a, b = x[:, 0], x[:, 1]
        q1, q4 = np.quantile(a, (0.2, 0.8))
        return 100 * (b[a >= q4].mean() - b[a <= q1].mean())
    e0 = ec(AB)
    se = float(np.std([ec(AB[rng.integers(0, len(AB), len(AB))]) for _ in range(2000)]))
    return {'joueurs_saisons': int(len(AB)), 'ecart_quintiles_pts': round(float(e0), 2), 'z': round(float(e0 / se), 1) if se > 0 else 0.0,
            'correlation': round(float(np.corrcoef(AB[:, 0], AB[:, 1])[0, 1]), 3)}


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    X0 = W.x_minutes(Z)
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    k = W.IX['t3_reussis']
    A = W.x_stat(Z, k, p0)
    c = np.maximum(0.0, A @ W.moindres_carres(A[app], y[app, k]))
    dix = Z['ok'] & (y[:, 0] >= 10)
    ap = app & dix
    bornes = np.unique(np.quantile(c[ap], np.linspace(0.1, 0.9, 9)))
    dk = np.searchsorted(bornes, c, side='right')
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'N': {}}
    for N in NS:
        hit = (y[:, k] >= N).astype(float)
        tab = np.array([hit[ap & (dk == q)].mean() if (ap & (dk == q)).any() else hit[ap].mean() for q in range(len(bornes) + 1)])
        e = hit - tab[dk]
        R = {}
        for lab, saisons in (('juge', JUGER), ('info_2026', INFO)):
            sel = dix & np.isin(sa, saisons)
            g = {}
            for r in np.flatnonzero(sel):
                g.setdefault((C['pid'][r], int(sa[r])), []).append(r)
            R[lab] = mesure(halves(g, e), PAQUET)
            if lab == 'juge':
                rng = np.random.default_rng(PAQUET)
                e2 = e.copy()
                for s in saisons:                                     # le vrai zéro : écarts mélangés entre joueurs d'une saison
                    i = np.flatnonzero(sel & (sa == s))
                    e2[i] = e[rng.permutation(i)]
                R['temoin_zero'] = mesure(halves(g, e2), PAQUET)
                R['annonce_moyen_pct'] = round(100 * float(tab[dk][sel].mean()), 1)
                R['reel_pct'] = round(100 * float(hit[sel].mean()), 1)
        j, t = R['juge'], R['temoin_zero']
        R['retenu'] = bool(j and t and j['joueurs_saisons'] >= MIN_JS and j['ecart_quintiles_pts'] >= ECART_MIN and j['z'] > Z_MIN
                           and abs(t['ecart_quintiles_pts']) < TEMOIN_MAX)
        res['N'][str(N)] = R
    res['retenus'] = [n for n, v in res['N'].items() if v['retenu']]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1165 3 points, tables par joueur : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


if __name__ == '__main__':
    R = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
