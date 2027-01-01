#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_profil_nba.py — paquet 1263 (01/01/2027, Lucas : « voir les différents % que l'algo estime », « oui »,
basket). LE PROFIL DU MATCH NBA : le % de victoire et le total de points annoncés lus ENSEMBLE. Étude sportive seulement
(aucune cote) ; ne change rien au % publié.

LA QUESTION. Un favori à 70 % dans un match annoncé à 240 points et un favori à 70 % dans un match à 215 points sont-ils
aussi sûrs l'un que l'autre ? Plus il y a de possessions, plus l'écart de niveau a le temps de s'exprimer ; le modèle en
tient-il déjà compte ?

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données : le rejeu de production du modèle NBA (modele_nba.rejouer, réglages REGLAGES, sans les absences annoncées :
le même pour tout l'historique), matchs entre franchises, saison régulière, play-in et phase finale.
Ligne jugée : la victoire de l'équipe à domicile (p = % du rejeu). Forme du profil : t = total annoncé − sa moyenne
d'apprentissage.
  TENANT : logit(p') = a + b · logit(p) ;   PROFIL : logit(p') = a + b · logit(p) + c · t · logit(p)
  (c · t · logit(p) : le total annoncé rend le favori plus ou moins sûr, sans changer qui est favori).
Tous deux appris sur les saisons 2015-16 → 2021-22, jugés UNE fois sur 2022-23 → 2025-26 : gain = log loss du TENANT −
log loss du PROFIL. RETENU si : au moins 1 000 matchs jugés ; gain ≥ 0,001 ; gain > 0 dans chaque moitié (2022-23 +
2023-24, 2024-25 + 2025-26) ; gain > 2 erreurs types. Retenu : proposé à Lucas en fantôme sur la saison en cours ;
rien n'entre dans l'algo par ce paquet.

LE « DÉJÀ VU » DU PROFIL (descriptif, publié sur le site, ne change aucun %) : les matchs des saisons jugées rangés par
tranche de 10 points du % du favori (50–60 … 90–100) et par tranche de 10 points du total annoncé (moins de 210, 210–220,
…, 250 et plus) ; par case : nombre de matchs, % annoncé moyen du favori, total annoncé moyen, et ce qui est arrivé :
% de victoires du favori, total réel moyen, % de matchs gagnés de 10 points ou plus par le favori, % de prolongations.
Une case n'est montrée qu'avec 30 matchs au moins.
Sortie : basket/nba/etude_profil_nba.json (l'étude) et basket/nba/profil_nba.json (le déjà vu, lu par previsions_nba).
"""
import datetime as dt
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.dirname(ICI))

PAQUET = 1263
SORTIE = os.path.join(ICI, 'etude_profil_nba.json')
SORTIE_SITE = os.path.join(ICI, 'profil_nba.json')
APPRENTISSAGE = tuple(range(2015, 2022))
JUGEMENT = (2022, 2023, 2024, 2025)
MOITIES = ((2022, 2023), (2024, 2025))
N_MIN, GAIN_MIN, ERREURS_TYPES, RIDGE, N_CASE = 1000, 0.001, 2.0, 1e-3, 30
EPS = 1e-6


def lg(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def ajuster(X, y, it=60):
    w = np.zeros(X.shape[1])
    w[1] = 1.0
    Rg = RIDGE * np.eye(X.shape[1])
    Rg[0, 0] = 0.0
    for _ in range(it):
        q = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        pas = np.linalg.solve((X * (q * (1 - q))[:, None]).T @ X + Rg, X.T @ (q - y) + Rg @ w)
        w -= pas
        if np.max(np.abs(pas)) < 1e-10:
            break
    return w


def pertes(z, y):
    return np.logaddexp(0, -(2 * y - 1) * np.clip(z, -30, 30))


def lignes(M, P):
    """[{'s', 'p', 'total', 'pd', 'pe', 'prol'}] : matchs joués avec un % du rejeu."""
    out = []
    for i, m in enumerate(M):
        p, t = P['p'][i], P['total'][i]
        if m.get('pd') is None or m.get('pe') is None or p is None or t is None or not np.isfinite(p) or not np.isfinite(t):
            continue
        out.append({'s': int(m['saison']), 'p': float(p), 'total': float(t), 'pd': int(m['pd']), 'pe': int(m['pe']),
                    'prol': bool(m.get('prol'))})
    return out


def matrices(L, centre):
    z = lg([l['p'] for l in L])
    t = np.array([l['total'] for l in L]) - centre
    un = np.ones(len(L))
    return np.column_stack([un, z]), np.column_stack([un, z, t * z]), np.array([int(l['pd'] > l['pe']) for l in L], float)


def juger(L):
    A = [l for l in L if l['s'] in APPRENTISSAGE]
    J = [l for l in L if l['s'] in JUGEMENT]
    centre = float(np.mean([l['total'] for l in A]))
    XtA, XpA, yA = matrices(A, centre)
    XtJ, XpJ, yJ = matrices(J, centre)
    wt, wp = ajuster(XtA, yA), ajuster(XpA, yA)
    g = pertes(XtJ @ wt, yJ) - pertes(XpJ @ wp, yJ)
    et = float(g.std(ddof=1) / math.sqrt(len(g)))
    mo = [np.array([l['s'] in m for l in J]) for m in MOITIES]
    v = {'matchs_appris': len(A), 'n': len(g), 'gain': round(float(g.mean()), 5), 'erreur_type': round(et, 5),
         'gain_moities': [round(float(g[k].mean()), 5) for k in mo], 'centre_total': round(centre, 3),
         'tenant_ab': [round(float(x), 6) for x in wt], 'profil_abc': [round(float(x), 6) for x in wp],
         'recalage_seul_face_au_rejeu': round(float((pertes(XtJ[:, 1], yJ) - pertes(XtJ @ wt, yJ)).mean()), 5)}
    v['retenu'] = bool(v['n'] >= N_MIN and v['gain'] >= GAIN_MIN and all(x > 0 for x in v['gain_moities'])
                       and v['gain'] > ERREURS_TYPES * et)
    return v


def case(p_fav, total):
    return f"{min(4, max(0, int((p_fav - 0.5) * 10)))},{min(5, max(0, int((total - 200) // 10)))}"


def deja_vu(L):
    C = {}
    for l in L:
        fav_dom = l['p'] >= 0.5
        pf = l['p'] if fav_dom else 1 - l['p']
        ecart = (l['pd'] - l['pe']) if fav_dom else (l['pe'] - l['pd'])
        c = C.setdefault(case(pf, l['total']), [0, [0.0, 0.0], [0, 0, 0, 0]])
        c[0] += 1
        c[1][0] += pf
        c[1][1] += l['total']
        c[2][0] += int(ecart > 0)
        c[2][1] += l['pd'] + l['pe']
        c[2][2] += int(ecart >= 10)
        c[2][3] += int(l['prol'])
    return {k: [n, [round(100 * a[0] / n, 1), round(a[1] / n, 1)],
                [round(100 * r[0] / n, 1), round(r[1] / n, 1), round(100 * r[2] / n, 1), round(100 * r[3] / n, 1)]]
            for k, (n, a, r) in C.items() if n >= N_CASE}


def etude(journal=print):
    import etude_nba as E
    import modele_nba as V
    M, _ = E.charger()
    P, _ = V.rejouer(M, None, V.REGLAGES)
    L = lignes(M, P)
    v = juger(L)
    verdict = ('RETENU : le total annoncé change la confiance dans le favori — proposé à Lucas en fantôme' if v['retenu']
               else "NON RETENU : le total annoncé n'ajoute rien au % de victoire")
    journal(f"1263 NBA : n {v['n']} · gain {v['gain']} ± {v['erreur_type']} · moitiés {v['gain_moities']} · c {v['profil_abc'][2]} · {verdict}")
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('LE « DÉJÀ VU »')[0].rstrip(), 'victoire_domicile': v, 'verdict': verdict}
    site = {'paquet': PAQUET, 'genere_le': res['genere_le'], 'n_case': N_CASE, 'saisons': ['2022-23', '2025-26'],
            'cases': deja_vu([l for l in L if l['s'] in JUGEMENT])}
    return res, site


def main(argv):
    res, site = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    with open(SORTIE_SITE, 'w', encoding='utf-8') as f:
        json.dump(site, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
