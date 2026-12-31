#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_residu_nba.py — paquet 1251 (31/12/2026, Lucas : « si on sait que telle ou telle équipe réussit mieux ou non, on
peut l'utiliser dans l'algo non ? » … « Lance l'étude »).

QUESTION : l'écart d'une équipe entre ses victoires réelles et ses victoires attendues (la somme des % d'avant-match de
l'algo NBA) sur ses derniers matchs améliore-t-il le % du match suivant ? (dans un sens ou dans l'autre : suivre la
série, ou au contraire s'attendre à un retour à la normale)

RÈGLES ÉCRITES AVANT LE CALCUL (ne changent pas après) :
  • Base : le % vivant de l'algo NBA (modele_nba.rejouer, réglages de production, sans rapport d'absences), rejoué au
    fil de l'eau sur les saisons 2015 à 2025, saison régulière seulement.
  • Écart d'une équipe avant un match = moyenne, sur ses N derniers matchs de la même saison régulière, de
    (victoire − % que l'algo lui donnait). Moins de 5 matchs joués : écart 0.
  • Trois variantes, fixées ici : A = N 10, tous les matchs ; B = N 20, tous les matchs ; C = N 10, seulement les
    matchs serrés (5 points d'écart ou moins, ou prolongation ; somme divisée par N, les autres matchs comptent 0).
  • % corrigé : logit(p') = logit(p) + β · (écart domicile − écart extérieur). β appris sur 2015 à 2020 seulement
    (grille de −3 à 3, pas 0,01, plus petite log loss).
  • Jugement sur deux périodes jamais vues : P1 = saisons 2021 à 2023, P2 = 2024 et 2025.
  • Une variante est RETENUE seulement si sa log loss ET son Brier sont meilleurs que la base sur P1 ET sur P2. Si
    plusieurs le sont : la plus forte baisse de log loss sur P1. Sinon : rien n'est retenu, la production ne change pas.
  • La saison en cours (2026) n'entre pas dans l'étude.

Écrit basket/nba/etude_residu_nba.json. Des nombres seulement dans le journal.
"""
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..'))
sys.path.insert(0, os.path.join(ICI, '..', '..', 'scripts'))

APPRENTISSAGE = (2015, 2020)
P1, P2 = (2021, 2023), (2024, 2025)
VARIANTES = {'A': {'n': 10, 'serres': False}, 'B': {'n': 20, 'serres': False}, 'C': {'n': 10, 'serres': True}}
MIN_MATCHS = 5
GRILLE = [round(-3 + 0.01 * k, 2) for k in range(601)]


def ecarts(M, p, n, serres):
    """Pour chaque match i : (écart domicile, écart extérieur), d'après les seuls matchs d'avant de la même saison."""
    hist = {}
    out = np.zeros((len(M), 2))
    for i, m in enumerate(M):
        for k, c in enumerate((m['dom'], m['ext'])):
            L = hist.get((m['saison'], c), [])[-n:]
            out[i, k] = (sum(L) / n) if len(L) >= MIN_MATCHS else 0.0
        v = 1.0 if m['pd'] > m['pe'] else 0.0
        serre = abs(m['pd'] - m['pe']) <= 5 or bool(m.get('prol'))
        for c, r in ((m['dom'], v - p[i]), (m['ext'], (1 - v) - (1 - p[i]))):
            hist.setdefault((m['saison'], c), []).append(r if (serre or not serres) else 0.0)
    return out


def logit(x):
    x = np.clip(x, 1e-6, 1 - 1e-6)
    return np.log(x / (1 - x))


def mesures(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), float(np.mean((p - y) ** 2))


def etudier(M, p):
    """M : matchs de saison régulière (triés) ; p : % domicile de la base, aligné."""
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    s = np.array([m['saison'] for m in M])
    masque = {k: (s >= a) & (s <= b) for k, (a, b) in (('appr', APPRENTISSAGE), ('p1', P1), ('p2', P2))}
    lp = logit(np.asarray(p))
    base = {k: mesures(np.asarray(p)[masque[k]], y[masque[k]]) for k in ('p1', 'p2')}
    res = {'regles': {'apprentissage': APPRENTISSAGE, 'p1': P1, 'p2': P2, 'variantes': VARIANTES, 'min_matchs': MIN_MATCHS},
           'n': {k: int(masque[k].sum()) for k in masque},
           'base': {k: {'log_loss': round(v[0], 5), 'brier': round(v[1], 5)} for k, v in base.items()}, 'variantes': {}}
    candidats = []
    for nom, r in VARIANTES.items():
        E = ecarts(M, p, r['n'], r['serres'])
        x = E[:, 0] - E[:, 1]
        a = masque['appr']
        beta = min(GRILLE, key=lambda b: mesures(1 / (1 + np.exp(-(lp[a] + b * x[a]))), y[a])[0])
        q = 1 / (1 + np.exp(-(lp + beta * x)))
        V = {k: mesures(q[masque[k]], y[masque[k]]) for k in ('p1', 'p2')}
        ok = all(V[k][0] < base[k][0] and V[k][1] < base[k][1] for k in ('p1', 'p2'))
        res['variantes'][nom] = {'beta': beta, 'retenue_possible': ok,
                                 **{k: {'log_loss': round(V[k][0], 5), 'brier': round(V[k][1], 5),
                                        'gain_log_loss': round(base[k][0] - V[k][0], 5), 'gain_brier': round(base[k][1] - V[k][1], 5)}
                                    for k in ('p1', 'p2')}}
        if ok:
            candidats.append((base['p1'][0] - V['p1'][0], nom))
    res['verdict'] = {'retenue': max(candidats)[1] if candidats else None,
                      'texte': (f"variante {max(candidats)[1]} retenue" if candidats else
                                "rien n'est retenu : l'écart victoires réelles − attendues n'améliore pas le % sur les deux périodes")}
    return res


def reglage_retenu(racine=None):
    """Production : (n, serrés, β) de la variante retenue par le verdict, ou None (rien de retenu, fichier absent)."""
    try:
        with open(os.path.join(racine or os.path.join(ICI, '..', '..'), 'basket', 'nba', 'etude_residu_nba.json'), encoding='utf-8') as f:
            d = json.load(f)
        k = (d.get('verdict') or {}).get('retenue')
        return (VARIANTES[k]['n'], VARIANTES[k]['serres'], float(d['variantes'][k]['beta'])) if k in VARIANTES else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def decalage_courant(M, pv, saison, dom, ext, reglage):
    """Production : le décalage du logit (β · (écart domicile − écart extérieur)) pour un match à venir de la saison
    `saison`, d'après ses matchs de saison régulière déjà joués (M triés, pv = % vivant alignés sur M). 0 sans réglage."""
    if not reglage:
        return 0.0
    n, serres, beta = reglage
    H = {dom: [], ext: []}
    for i, m in enumerate(M):
        if m['saison'] != saison or m.get('type', 'reguliere') != 'reguliere':
            continue
        v = 1.0 if m['pd'] > m['pe'] else 0.0
        serre = abs(m['pd'] - m['pe']) <= 5 or bool(m.get('prol'))
        for c, r in ((m['dom'], v - float(pv[i])), (m['ext'], (1 - v) - (1 - float(pv[i])))):
            if c in H:
                H[c].append(r if (serre or not serres) else 0.0)
    e = {c: (sum(L[-n:]) / n if len(L) >= MIN_MATCHS else 0.0) for c, L in H.items()}
    return beta * (e[dom] - e[ext])


def decaler(p_pct, d):
    """% (0-100) décalé de d sur l'échelle logit, arrondi au dixième."""
    if not d or p_pct is None:
        return p_pct
    q = min(max(p_pct / 100.0, 1e-6), 1 - 1e-6)
    return round(100.0 / (1.0 + math.exp(-(math.log(q / (1 - q)) + d))), 1)


def main(argv):
    import etude_nba as E
    import modele_nba as V
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..', '..')
    M, _ = E.charger(os.path.join(racine, 'basket', 'nba', 'brut'))
    P, _ = V.rejouer(M, None, V.REGLAGES)
    garde = [i for i, m in enumerate(M) if m.get('type', 'reguliere') == 'reguliere' and APPRENTISSAGE[0] <= m['saison'] <= P2[1]]
    res = etudier([M[i] for i in garde], [float(P['p'][i]) for i in garde])
    with open(os.path.join(racine, 'basket', 'nba', 'etude_residu_nba.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('Écart réel − attendu (NBA) :', json.dumps({'n': res['n'], 'verdict': res['verdict']['retenue'],
          'variantes': {k: [v['beta'], v['p1']['gain_log_loss'], v['p2']['gain_log_loss']] for k, v in res['variantes'].items()}}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
