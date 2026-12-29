#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_force_joueurs_europe.py — paquet 1155 (29/12/2026, Lucas : « Fais tout »). Transposition à l'Europe de l'étude
NBA 914 (retenue en NBA) : l'écart que donnent les JOUEURS présents, pour corriger le % du vainqueur. Étude sportive
seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le tenant : le % du site sans recalage (modèle par possessions 747, pente comprise), comme l'étude 923.
Présents « comme sur le site » (pas de rapport de blessures en Europe) : les joueurs des 5 dernières feuilles de l'équipe
dans la saison, moins les incertains (aucun des 2 derniers matchs de l'équipe). Pour chaque présent ayant au moins 3 matchs
dans la saison avant ce match : points attendus = ses points par minute × ses minutes moyennes, sur la saison avant ce
match. Points de l'équipe = somme des présents ramenée à 200 minutes (× 200 / somme des minutes attendues). Moins de 5
présents comptés : x = 0. Signal x = (points dom − points ext) − écart attendu par le modèle (avant pente).
Correction : p' = logistique(logit(p) + b × x / 10), b appris par compétition (EuroLeague, EuroCup À PART).
APPRENDRE sur 2010-11 → 2019-20 ; JUGER UNE SEULE FOIS sur 2021-22 → 2025-26 (2020-21 exclue) ; 2026-27 en information.
RETENU, par compétition, si sur la période jugée : ≥ 1 000 matchs ; log loss plus bas d'au moins 0,001 ; gain dans le
même sens sur l'apprentissage ; calibration vue du domicile pas pire (pire tranche de 10 % d'au moins 200 matchs).
Retenu : le site applique la correction aux matchs à venir (paquet suivant). Non retenu : rien ne change.
Sortie : basket/etude_force_joueurs_europe.json.
"""
import collections
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import etude_joueurs as EJ  # noqa: E402
import etude_possessions as EP  # noqa: E402

PAQUET = 1155
APPRENDRE, JUGER, EXCLUE, INFO = (2010, 2019), (2021, 2025), 2020, 2026
SORTIE = os.path.join(ICI, 'etude_force_joueurs_europe.json')
IPTS = EJ.NOMS.index('points')
MIN_MATCHS, MIN_GAIN, TOL = 1000, 0.001, 3.0


def forces(M):
    """{indice: (points attendus dom, points attendus ext) ou None} — présents comme sur le site, saison avant le match."""
    feuilles = collections.defaultdict(list)
    cumul = collections.defaultdict(lambda: [0.0, 0.0, 0])     # (comp, saison, pid) → [minutes, points, matchs]
    out = {}
    for i, m in enumerate(M):
        c, s = m['comp'], m['saison']
        P = []
        for code in (m['dom'], m['ext']):
            F = feuilles[(c, s, code)]
            if len(F) < 2:
                P.append(None)
                continue
            pres = F[-1] | F[-2]                    # rotation des 5 dernières feuilles moins les incertains
            mins = pts = 0.0
            k = 0
            for pid in pres:
                mn, pt, n = cumul[(c, s, pid)]
                if n >= 3 and mn > 0:
                    mins += mn / n
                    pts += (pt / mn) * (mn / n)
                    k += 1
            P.append(pts * 200.0 / mins if k >= 5 and mins > 0 else None)
        out[i] = tuple(P) if None not in P else None
        if not m.get('futur'):
            for code in (m['dom'], m['ext']):
                J = m['joueurs'].get(code) or []
                if J:
                    feuilles[(c, s, code)].append({pid for pid, _, _ in J})
                for pid, v, _ in J:
                    x = cumul[(c, s, pid)]
                    x[0] += float(v[0])
                    x[1] += float(v[IPTS])
                    x[2] += 1
    return out


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.asarray(z, dtype=float)))


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def calib(p, y):
    pire = 0.0
    for b in range(10):
        s = (np.minimum((p * 10).astype(int), 9) == b)
        if s.sum() >= 200:
            pire = max(pire, abs(float(p[s].mean()) - float(y[s].mean())))
    return round(100 * pire, 1)


def pente_b(lo, x, y, iters=40):
    b = 0.0
    for _ in range(iters):
        p = sig(lo + b * x)
        g, h = float(((y - p) * x).sum()), float((p * (1 - p) * x * x).sum())
        if h <= 0:
            break
        b += g / h
    return b


def etude(brut=os.path.join(ICI, 'brut'), journal=print):
    t0 = time.time()
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    M = EJ.charger_joueurs(brut)
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    FO = forces(M)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].rstrip(), 'competitions': {}}
    for comp in ('E', 'U'):
        I = [i for i, m in enumerate(M) if m['comp'] == comp and R[i] and not m.get('futur')]
        p = np.array([EP.pente(R[i][0], eq['pente']) for i in I])
        y = np.array([1.0 if M[i]['pd'] > M[i]['pe'] else 0.0 for i in I])
        x = np.array([((FO[i][0] - FO[i][1]) - R[i][1]) / 10.0 if FO.get(i) else 0.0 for i in I])
        sa = np.array([M[i]['saison'] for i in I])
        app = (sa >= APPRENDRE[0]) & (sa <= APPRENDRE[1])
        jg = (sa >= JUGER[0]) & (sa <= JUGER[1])
        inf = sa == INFO
        b = pente_b(logit(p[app]), x[app], y[app])
        q = sig(logit(p) + b * x)
        r = {'b': round(b, 5), 'matchs_avec_signal_juges_pct': round(100 * float((x[jg] != 0).mean()), 1),
             'apprentissage': {'n': int(app.sum()), 'avant': round(ll(p[app], y[app]), 5), 'apres': round(ll(q[app], y[app]), 5)},
             'juge': {'n': int(jg.sum()), 'avant': round(ll(p[jg], y[jg]), 5), 'apres': round(ll(q[jg], y[jg]), 5),
                      'pire_tranche_avant': calib(p[jg], y[jg]), 'pire_tranche_apres': calib(q[jg], y[jg]),
                      'vainqueurs_avant_pct': round(100 * float(((p[jg] >= .5) == (y[jg] == 1)).mean()), 1),
                      'vainqueurs_apres_pct': round(100 * float(((q[jg] >= .5) == (y[jg] == 1)).mean()), 1)}}
        if inf.any():
            r['info_2026_27'] = {'n': int(inf.sum()), 'avant': round(ll(p[inf], y[inf]), 5), 'apres': round(ll(q[inf], y[inf]), 5)}
        gj = r['juge']['avant'] - r['juge']['apres']
        ga = r['apprentissage']['avant'] - r['apprentissage']['apres']
        r['gain_log_loss'] = round(gj, 5)
        r['retenu'] = bool(r['juge']['n'] >= MIN_MATCHS and gj >= MIN_GAIN and ga > 0
                           and r['juge']['pire_tranche_apres'] <= r['juge']['pire_tranche_avant'])
        res['competitions'][comp] = r
        journal(f"{comp} : b {r['b']} · jugé {r['juge']['n']} matchs ({r['matchs_avec_signal_juges_pct']} % touchés) · log loss "
                f"{r['juge']['avant']} → {r['juge']['apres']} (gain {r['gain_log_loss']}) · apprentissage {round(ga, 5)} · pire tranche "
                f"{r['juge']['pire_tranche_avant']} → {r['juge']['pire_tranche_apres']} · {'RETENU' if r['retenu'] else '—'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
