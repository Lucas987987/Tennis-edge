#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_fourchettes_nba.py — paquet 1155 (29/12/2026, Lucas : « Fais tout »). Les fourchettes « 8 fois sur 10 »
et « 1 fois sur 2 » des joueurs NBA doivent-elles tenir compte de la RÉGULARITÉ du joueur ? Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Valeur centrale : la chaîne v2 (minutes puis statistique, 913) réapprise sur les saisons d'apprentissage ; la même pour
le tenant et le candidat (seules les fourchettes changent).
Tenant (comme 795) : centre + quantiles 10 / 25 / 75 / 90 % des écarts (réel − centre) par décile du centre.
Candidat : centre + s × quantiles 10 / 25 / 75 / 90 % des écarts RÉDUITS (réel − centre) / s, par décile du centre, où s =
la dispersion propre du joueur avant le match = (somme avec oubli des |réel − centre| de ses matchs passés + 10 × m) /
(somme des poids + 10), demi-vie 20 matchs, m = l'écart absolu moyen du décile de son centre (apprentissage).
Bornes : bas = max(0, ·). Statistiques : points, rebonds, passes, 3 points réussis.
APPRENDRE sur 2016-17 → 2025-26 (2020-21 exclue) ; JUGER UNE SEULE FOIS sur la saison en cours 2026-27.
Critère : le score d'intervalle de la fourchette 80 % (largeur + 10 × dépassement sous le bas + 10 × dépassement au-dessus
du haut ; plus bas = mieux), moyenne par ligne, z par grappes de match.
RETENU (par statistique) si : score d'intervalle 80 % plus bas d'au moins 2 % ET z > 2 ; ET la couverture 80 % du candidat
jugée entre 78 et 82 % ; ET sa couverture 50 % entre 47 et 53 %.
Information : couvertures et largeurs moyennes des deux, couverture par tiers de régularité (joueurs réguliers / moyens /
irréguliers selon s rapporté à m).
Retenu : les fourchettes du site prennent la dispersion du joueur (paquet suivant). Non retenu : rien ne change.
Sortie : basket/nba/etude_fourchettes_nba.json.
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

PAQUET = 1155
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025)
JUGER = 2026
STATS = ('points', 'rebonds', 'passes', 't3_reussis')
DEC = 0.5 ** (1 / 20)
K0 = 10.0
QS = (0.10, 0.25, 0.75, 0.90)
SORTIE = os.path.join(ICI, 'etude_fourchettes_nba.json')


def deciles(c, ou):
    bornes = np.quantile(c[ou], np.linspace(0.1, 0.9, 9))
    return bornes, np.searchsorted(bornes, c, side='right')


def score80(b, h, y):
    return (h - b) + 10.0 * np.maximum(0, b - y) + 10.0 * np.maximum(0, y - h)


def dispersion(C, c, y, m_dec):
    """s par ligne, calculé dans l'ordre des lignes (chronologique) avec le passé du joueur seulement."""
    n = len(c)
    s = np.zeros(n)
    etat = {}
    ordre = np.argsort(C['match'], kind='stable')
    for r in ordre:
        pid = C['pid'][r]
        a, w = etat.get(pid, (0.0, 0.0))
        s[r] = (a + K0 * m_dec[r]) / (w + K0)
        etat[pid] = (a * DEC + abs(y[r] - c[r]), w * DEC + 1.0)
    return s


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    y = C['y'].astype(float)
    sa, gr = C['saison'], C['match']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    jg = (sa == JUGER) & Z['ok']
    X0 = W.x_minutes(Z)
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum())}, 'stats': {}}
    for nom in STATS:
        k = W.IX[nom]
        A = W.x_stat(Z, k, p0)
        c = np.maximum(0.0, A @ W.moindres_carres(A[app], y[app, k]))
        yk = y[:, k]
        bornes, dk = deciles(c, app)
        e = yk - c
        def par_decile(v, f):                     # décile vide (centres égaux, ex. 3 points) : valeur de tout l'apprentissage
            return np.array([f(v[app & (dk == d)]) if (app & (dk == d)).any() else f(v[app]) for d in range(10)])
        qt = par_decile(e, lambda v: np.quantile(v, QS))
        m = par_decile(np.abs(e), np.mean)
        s = dispersion(C, c, yk, m[dk])
        zr = e / np.maximum(s, 1e-6)
        qc = par_decile(zr, lambda v: np.quantile(v, QS))
        T = np.maximum(0.0, c[:, None] + qt[dk])
        Cd = np.maximum(0.0, c[:, None] + s[:, None] * qc[dk])
        o = jg
        s0, s1 = score80(T[o, 0], T[o, 3], yk[o]), score80(Cd[o, 0], Cd[o, 3], yk[o])
        g, se, z = E.gain_grappes(s0 - s1, gr[o])
        cov = lambda B, i, j: round(100 * float(((B[o, i] <= yk[o]) & (yk[o] <= B[o, j])).mean()), 1)   # noqa: E731
        reg = s[o] / m[dk[o]]
        tiers = np.quantile(reg, (1 / 3, 2 / 3))
        par = {}
        for nomt, msk in (('reguliers', reg <= tiers[0]), ('moyens', (reg > tiers[0]) & (reg <= tiers[1])),
                          ('irreguliers', reg > tiers[1])):
            yy = yk[o][msk]
            par[nomt] = {'n': int(msk.sum()),
                         'couverture80_tenant': round(100 * float(((T[o][msk, 0] <= yy) & (yy <= T[o][msk, 3])).mean()), 1),
                         'couverture80_candidat': round(100 * float(((Cd[o][msk, 0] <= yy) & (yy <= Cd[o][msk, 3])).mean()), 1)}
        r = {'n': int(o.sum()), 'score80_tenant': round(float(s0.mean()), 3), 'score80_candidat': round(float(s1.mean()), 3),
             'gain_pct': round(100 * g / float(s0.mean()), 2), 'z': round(z, 1),
             'couverture80': [cov(T, 0, 3), cov(Cd, 0, 3)], 'couverture50': [cov(T, 1, 2), cov(Cd, 1, 2)],
             'largeur80': [round(float((T[o, 3] - T[o, 0]).mean()), 2), round(float((Cd[o, 3] - Cd[o, 0]).mean()), 2)],
             'par_regularite': par}
        r['retenu'] = bool(r['gain_pct'] >= 2.0 and z > 2 and 78 <= r['couverture80'][1] <= 82 and 47 <= r['couverture50'][1] <= 53)
        res['stats'][nom] = r
    res['retenus'] = [k for k, v in res['stats'].items() if v['retenu']]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1155 fourchettes : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


if __name__ == '__main__':
    R = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
