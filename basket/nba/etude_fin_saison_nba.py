#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_fin_saison_nba.py — paquet 1155 (29/12/2026, Lucas : « Fais tout »). Les 10 derniers matchs de saison
régulière NBA (repos des titulaires, équipes éliminées, places assurées) : le modèle des joueurs se fait-il surprendre ?
Étude sportive seulement, préparée avant avril.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs restants d'une équipe = ses matchs de saison régulière de la saison qui suivent celui-ci (calendrier connu
d'avance). fin = (11 − restants) / 10 si restants ≤ 10, sinon 0 (0,1 à 10 matchs de la fin, 1 au dernier).
Tenant : la chaîne v2 (minutes puis statistiques, 913). Candidat : minutes v2 + fin, fin × minutes du tenant,
fin × part de titularisations ; statistiques v2 calculées avec les minutes du candidat (chaîne complète).
Saisons : 2019-20 (bulle) et 2020-21 (72 matchs) écartées. APPRENDRE sur 2015-16 → 2018-19 et 2021-22 → 2023-24 ;
JUGER UNE SEULE FOIS sur 2024-25 et 2025-26 (saisons complètes, jamais vues par cet apprentissage), saison régulière.
Cas « fin de saison » : restants ≤ 10.
RETENU si : sur les cas « fin de saison » jugés (≥ 2 000) : EAM des minutes plus basse d'au moins 2 % ET z > 2 (grappes par
match) ; ET sur toutes les lignes jugées : EAM des minutes pas plus haute. Information : points, rebonds, passes sur les cas
« fin de saison » ; biais du tenant sur ces cas, titulaires et remplaçants à part.
Retenu : le modèle des minutes du site prend la fin de saison (paquet suivant, avant avril). Non retenu : rien ne change.
Sortie : basket/nba/etude_fin_saison_nba.json.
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

PAQUET = 1155
APPRENDRE = (2015, 2016, 2017, 2018, 2021, 2022, 2023)
JUGER = (2024, 2025)
SORTIE = os.path.join(ICI, 'etude_fin_saison_nba.json')


def restants(M):
    """{(indice du match, équipe): matchs de saison régulière restants après celui-ci}."""
    par = collections.defaultdict(list)
    for i, m in enumerate(M):
        if m.get('type') == 'reguliere':
            for c in (m['dom'], m['ext']):
                par[(m['saison'], c)].append(i)
    out = {}
    for (s, c), L in par.items():
        L.sort(key=lambda i: (M[i]['jour'], i))
        for k, i in enumerate(L):
            out[(i, c)] = len(L) - 1 - k
    return out


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    Rr = restants(M)
    n = len(C['match'])
    rest = np.full(n, 99)
    reg = np.zeros(n, dtype=bool)
    for r in range(n):
        i = int(C['match'][r])
        m = M[i]
        reg[r] = m.get('type') == 'reguliere'
        code = m['dom'] if int(C['camp'][r]) == 0 else m['ext']
        rest[r] = Rr.get((i, code), 99)
    fin = np.where(rest <= 10, (11 - rest) / 10.0, 0.0)
    y = C['y'].astype(float)
    sa, gr = C['saison'], C['match']
    app = np.isin(sa, APPRENDRE) & Z['ok'] & reg
    jg = np.isin(sa, JUGER) & Z['ok'] & reg
    X0 = W.x_minutes(Z)
    X1 = np.column_stack([X0, fin, fin * Z['tenant'][:, 0], fin * Z['part_tit']])
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    b1 = W.moindres_carres(X1[app], y[app, 0])
    p1 = np.maximum(0.0, X1 @ b1)
    cas = jg & (rest <= 10)
    g = lambda a, b, s, o: W.gain_eam(a[o], b[o], y[o, s], gr[o])   # noqa: E731
    hm, tm = g(p0, p1, 0, cas), g(p0, p1, 0, jg)
    tit = Z['part_tit'] >= 0.5
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum()), 'fin_de_saison_juges': int(cas.sum())},
           'minutes_fin_de_saison': hm, 'minutes_tout': tm,
           'biais_tenant_minutes': {'titulaires': round(float((p0 - y[:, 0])[cas & tit].mean()), 3),
                                    'remplacants': round(float((p0 - y[:, 0])[cas & ~tit].mean()), 3),
                                    'titulaires_hors_fin': round(float((p0 - y[:, 0])[jg & (rest > 10) & tit].mean()), 3)},
           'coefficients_fin': [round(float(v), 4) for v in b1[-3:]], 'stats_fin_de_saison': {}}
    for nom in ('points', 'rebonds', 'passes'):
        s = W.IX[nom]
        A0, A1 = W.x_stat(Z, s, p0), W.x_stat(Z, s, p1)
        q0 = np.maximum(0.0, A0 @ W.moindres_carres(A0[app], y[app, s]))
        q1 = np.maximum(0.0, A1 @ W.moindres_carres(A1[app], y[app, s]))
        res['stats_fin_de_saison'][nom] = g(q0, q1, s, cas)
    res['retenu'] = bool(hm['n'] >= 2000 and hm['gain_pct'] >= 2.0 and hm['z'] > 2 and tm['gain_pct'] >= 0.0)
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1155 fin de saison : minutes {hm['eam_tenant']} → {hm['eam_v2']} ({hm['gain_pct']} %, z {hm['z']}) · "
            f"{'RETENU' if res['retenu'] else 'non retenu'}")
    return res


if __name__ == '__main__':
    R = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
