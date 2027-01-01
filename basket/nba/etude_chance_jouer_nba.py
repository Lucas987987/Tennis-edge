#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_chance_jouer_nba.py — paquet 1254 (31/12/2026, Lucas : « On fait tout » ; piste née de l'étude 1252 : les minutes
« en trop » sont celles des remplaçants qui ne rentreront peut-être pas).

QUESTION : peut-on afficher, pour chaque joueur montré sur le site, une « chance de jouer » juste ?

RÈGLES ÉCRITES AVANT LE CALCUL (ne changent pas après) :
  • Joueurs montrés « comme sur le site » : ceux des 5 dernières feuilles de l'équipe, moins les Out et Doubtful du
    rapport officiel du jour. Matchs avec rapport seulement.
  • Joue = il est sur la feuille du match avec au moins 1 minute.
  • Caractéristiques connues avant le match : part des 5 derniers matchs de l'équipe où il a joué, a joué le dernier
    match, minutes moyennes sur ses matchs joués parmi les 5 derniers, « Questionable » au rapport du jour.
  • Modèle : régression logistique [1, part5, dernier, minutes/48, questionable, questionable × part5], apprise sur les
    saisons 2021 et 2022. Témoin : la part des 5 derniers matchs (part5), bornée à [0,02 ; 0,98].
  • Jugement sur P1 = 2023 et P2 = 2024 et 2025. AFFICHÉE si, sur P1 ET sur P2 : log loss plus bas que le témoin ET
    calibrée (chaque tranche de 10 % d'au moins 200 cas à 3 points au plus de la réalité).
  • Saison en cours (2026) jamais jugée.

Écrit basket/nba/etude_chance_jouer_nba.json. Des nombres seulement dans le journal.
"""
import collections
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..'))
sys.path.insert(0, os.path.join(ICI, '..', '..', 'scripts'))

APPRENDRE = (2021, 2022)
P1, P2 = (2023,), (2024, 2025)
MIN_TRANCHE, ECART_MAX = 200, 3.0
SORTIE = os.path.join(ICI, 'etude_chance_jouer_nba.json')


def x_de(part5, dernier, mn, q):
    return np.array([1.0, part5, float(dernier), mn / 48.0, float(q), float(q) * part5])


def cas(M, R, cle_nom):
    """[(saison, x (6), joue, part5)] pour les joueurs montrés des matchs avec rapport."""
    derniers = collections.defaultdict(list)    # code -> [{pid: minutes}]
    cle = {}
    out = []
    for m in M:
        if not m.get('exploitable'):
            continue
        rap = R.get(m['jour'])
        for code in (m['dom'], m['ext']):
            hist = derniers[code][-5:]
            if rap and hist:
                lig = [x for x in rap.get('lignes') or [] if x[0] == m['jour'] and x[1] == code]
                if lig:
                    hors = {cle.get((code, x[3])) for x in lig if x[4] in ('Out', 'Doubtful')}
                    quest = {cle.get((code, x[3])) for x in lig if x[4] == 'Questionable'}
                    feuille = {j[0] for j in m['joueurs'][code] if (j[3] or 0) >= 1}
                    for pid in {p for H in hist for p in H} - hors:
                        mins = [H[pid] for H in hist if pid in H]
                        part5 = len(mins) / 5.0
                        out.append((m['saison'], x_de(part5, pid in hist[-1], float(np.mean(mins)), pid in quest),
                                    1.0 if pid in feuille else 0.0, part5))
            derniers[code].append({j[0]: float(j[3] or 0) for j in m['joueurs'][code] if (j[3] or 0) >= 1})
            for j in m['joueurs'][code]:
                cle[(code, cle_nom(j[1]))] = j[0]
    return out


def logistique(X, y, iters=60, l2=1e-4):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (p - y) + l2 * w
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        w -= np.linalg.solve(H, g)
    return w


def log_loss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def calibration(p, y):
    T = []
    for k in range(10):
        s = (p >= k / 10) & (p < (k + 1) / 10 if k < 9 else p <= 1.0)
        if s.sum() >= MIN_TRANCHE:
            T.append({'tranche': f'{10 * k}-{10 * k + 10}', 'n': int(s.sum()), 'annonce': round(100 * float(p[s].mean()), 1),
                      'reel': round(100 * float(y[s].mean()), 1)})
    pire = max((abs(t['annonce'] - t['reel']) for t in T), default=0.0)
    return {'tranches': T, 'pire_ecart_pts': round(pire, 1), 'calibree': bool(T) and pire <= ECART_MAX}


def etude(C):
    sa = np.array([c[0] for c in C])
    X = np.array([c[1] for c in C])
    y = np.array([c[2] for c in C])
    tem = np.clip(np.array([c[3] for c in C]), 0.02, 0.98)
    app = np.isin(sa, APPRENDRE)
    w = logistique(X[app], y[app])
    p = 1 / (1 + np.exp(-(X @ w)))
    res = {'regles': {'apprendre': APPRENDRE, 'p1': P1, 'p2': P2, 'min_tranche': MIN_TRANCHE, 'ecart_max_pts': ECART_MAX},
           'coefficients': [round(float(v), 6) for v in w], 'cas': {'apprentissage': int(app.sum())}, 'periodes': {}}
    ok = True
    for nom, per in (('p1', P1), ('p2', P2)):
        s = np.isin(sa, per)
        b = {'n': int(s.sum()), 'joue_pct': round(100 * float(y[s].mean()), 1), 'log_loss': round(log_loss(p[s], y[s]), 5),
             'log_loss_temoin': round(log_loss(tem[s], y[s]), 5), 'calibration': calibration(p[s], y[s])}
        b['bat_le_temoin'] = b['log_loss'] < b['log_loss_temoin']
        ok = ok and b['bat_le_temoin'] and b['calibration']['calibree']
        res['periodes'][nom] = b
    res['verdict'] = {'affichee': bool(ok), 'texte': 'chance de jouer affichée' if ok else "rien n'est affiché"}
    return res


def chance(coefs, part5, dernier, mn, q):
    """Production : la chance de jouer (0-1) d'un joueur montré."""
    return float(1 / (1 + np.exp(-(x_de(part5, dernier, mn, q) @ np.array(coefs)))))


def main(argv):
    import etude_nba as E
    import fantome_nba as F
    M, _ = E.charger(argv[1] if len(argv) > 1 else E.BRUT)
    R = F.charger_rapports(E.BLESSURES, M, '2099-01-01')
    C = [c for c in cas(M, R, E.cle_nom) if c[0] <= P2[-1]]
    res = etude(C)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('Chance de jouer (NBA) :', json.dumps({'cas': res['cas'], 'verdict': res['verdict'],
          'p': {k: [v['n'], v['log_loss'], v['log_loss_temoin'], v['calibration']['pire_ecart_pts']] for k, v in res['periodes'].items()}}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
