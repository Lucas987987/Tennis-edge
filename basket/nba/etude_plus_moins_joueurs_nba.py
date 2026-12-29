#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_plus_moins_joueurs_nba.py — paquet 1164 (29/12/2026, Lucas : « Analyse les under ou les plus par joueur
pour détecter de nouvelles choses », après un graphique « 100 $ sur chaque under NBA »). Étude sportive seulement.

Pourquoi pas directement contre les lignes : les lignes joueurs relevées (prive/basket/radar/lignes.json) sont effacées
8 heures après le match ; il n'en reste que celles des signaux du radar. On mesure donc la même idée contre la valeur
centrale de l'algo (une médiane : en moyenne, la moitié des matchs au-dessus, la moitié au-dessous), sur dix saisons.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Question : un joueur qui passe plus souvent AU-DESSUS (ou au-dessous) de la valeur de l'algo sur une moitié de saison
continue-t-il sur l'autre moitié ? Si oui, c'est un défaut corrigeable du modèle (un effet propre au joueur qu'il ne voit
pas) ; si non, les « séries de unders » d'un joueur ne sont que du hasard.
Valeur centrale : la chaîne v2 (minutes puis statistique, 913), apprise sur 2016-17 → 2019-20, figée.
Statistiques : points, rebonds, passes, 3 points réussis. Matchs où il a joué au moins 10 minutes ; réel égal au centre :
compté à part.
Pour chaque joueur-saison avec au moins 20 matchs comptés dans CHAQUE moitié (moitié = avant / après son match du
milieu) : part au-dessus en 1re moitié (A) et en 2e moitié (B).
JUGER UNE SEULE FOIS sur 2021-22 → 2025-26 (jamais vues par l'apprentissage) ; 2026-27 en information (trop tôt).
Mesure : écart de part au-dessus en 2e moitié entre le quintile des joueurs les plus « au-dessus » en 1re moitié et le
quintile le plus « au-dessous » (points de %), et corrélation A–B ; z par rééchantillonnage des joueurs-saisons
(2 000 tirages, graine 1164).
RETENU (par statistique) si : au moins 300 joueurs-saisons ET écart entre quintiles ≥ 4 points ET z > 3. Retenu ne branche
rien : il ouvre une étude de correction propre au joueur, avec sa propre règle.
En plus : le hasard seul. On reproduit la même mesure en tirant au sort l'ordre des matchs de chaque joueur-saison (même
graine) : c'est ce qu'on attend sans aucun effet. Et les 10 « meilleurs » joueurs en 1re moitié (comme le graphique) :
leur part au-dessus en 1re moitié, puis en 2e.
Sortie : basket/nba/etude_plus_moins_joueurs_nba.json (aucun nom de joueur).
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

PAQUET = 1164
APPRENDRE = (2016, 2017, 2018, 2019)
JUGER = (2021, 2022, 2023, 2024, 2025)
INFO = (2026,)
STATS = ('points', 'rebonds', 'passes', 't3_reussis')
MIN_MOITIE, MIN_JS, ECART_MIN, Z_MIN = 20, 300, 4.0, 3.0
SORTIE = os.path.join(ICI, 'etude_plus_moins_joueurs_nba.json')


def moities(pid, ordre, dessus, rng=None):
    """Par joueur-saison : (part au-dessus 1re moitié, 2e moitié) ; rng : ordre tiré au sort (le hasard seul)."""
    out = []
    for cle, idx in pid.items():
        idx = np.array(sorted(idx, key=lambda r: ordre[r]))
        if rng is not None:
            idx = rng.permutation(idx)
        k = len(idx) // 2
        a, b = idx[:k], idx[k:]
        if len(a) >= MIN_MOITIE and len(b) >= MIN_MOITIE:
            out.append((dessus[a].mean(), dessus[b].mean()))
    return np.array(out) if out else np.zeros((0, 2))


def mesure(AB, rng):
    if len(AB) < 10:
        return None
    A, Bv = AB[:, 0], AB[:, 1]
    q1, q4 = np.quantile(A, (0.2, 0.8))
    haut, bas = Bv[A >= q4], Bv[A <= q1]
    ec = 100 * (haut.mean() - bas.mean())
    boot = []
    n = len(AB)
    for _ in range(2000):
        s = AB[rng.integers(0, n, n)]
        a2, b2 = s[:, 0], s[:, 1]
        l1, l4 = np.quantile(a2, (0.2, 0.8))
        boot.append(100 * (b2[a2 >= l4].mean() - b2[a2 <= l1].mean()))
    se = float(np.std(boot))
    top = np.argsort(-A)[:10]
    return {'joueurs_saisons': int(n), 'ecart_quintiles_pts': round(float(ec), 2), 'z': round(float(ec / se), 1) if se > 0 else 0.0,
            'correlation': round(float(np.corrcoef(A, Bv)[0, 1]), 3),
            'quintile_haut': [round(100 * float(A[A >= q4].mean()), 1), round(100 * float(haut.mean()), 1)],
            'quintile_bas': [round(100 * float(A[A <= q1].mean()), 1), round(100 * float(bas.mean()), 1)],
            'top10_1re_puis_2e': [round(100 * float(A[top].mean()), 1), round(100 * float(Bv[top].mean()), 1)]}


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
    ordre = np.arange(len(sa))                                  # les lignes sont dans l'ordre des matchs
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'stats': {}}
    for nom in STATS:
        k = W.IX[nom]
        A = W.x_stat(Z, k, p0)
        c = np.maximum(0.0, A @ W.moindres_carres(A[app], y[app, k]))
        joue = Z['ok'] & (y[:, 0] >= 10) & (y[:, k] != c)
        dessus = (y[:, k] > c).astype(float)
        R = {}
        for lab, saisons in (('juge', JUGER), ('info_2026', INFO)):
            pid = {}
            for r in np.flatnonzero(joue & np.isin(sa, saisons)):
                pid.setdefault((C['pid'][r], int(sa[r])), []).append(r)
            rng = np.random.default_rng(PAQUET)
            AB = moities(pid, ordre, dessus)
            R[lab] = mesure(AB, rng)
            if lab == 'juge':
                R['hasard_seul'] = mesure(moities(pid, ordre, dessus, np.random.default_rng(PAQUET)), np.random.default_rng(PAQUET))
                R['part_au_dessus_globale'] = round(100 * float(dessus[joue & np.isin(sa, saisons)].mean()), 1)
        j = R['juge']
        R['retenu'] = bool(j and j['joueurs_saisons'] >= MIN_JS and j['ecart_quintiles_pts'] >= ECART_MIN and j['z'] > Z_MIN)
        res['stats'][nom] = R
    res['retenus'] = [k for k, v in res['stats'].items() if v['retenu']]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1164 plus / moins par joueur : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


if __name__ == '__main__':
    R = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
