#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_t3_correction_nba.py — paquet 1166 (29/12/2026, Lucas : « Oui »). Suite de 1165 : une CORRECTION PROPRE
AU JOUEUR des tables « au moins N tirs à 3 points réussis ». Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Tenant : la table de 1165 (part des matchs d'apprentissage du même décile de valeur centrale avec au moins N réussis ;
valeur centrale v2 apprise sur 2016-17 → 2019-20), N = 1, 2, 3.
Candidat : p' = logistique(logit(p) + δ), δ propre au joueur et à N, calculé AVANT le match sur ses matchs passés (toutes
saisons, oubli de demi-vie 40 matchs) : δ = S / (V + 5), S = somme des (1{réel ≥ N} − p), V = somme des p (1 − p) ; δ
borné à [−1,5 ; 1,5]. Aucun coefficient appris en plus.
Matchs comptés : au moins 10 minutes (comme 1165). Mesure : log loss moyenne ; z par grappes (les joueurs d'un match).
DEUX JUGEMENTS, tous deux nécessaires :
  1. Saisons passées 2021-22 → 2025-26 (jamais vues par la table), calculé tout de suite.
  2. Matchs de saison régulière du 30/12/2026 au 31/01/2027 (pas encore joués), mode --juger-suite, lancé à partir du
     01/02/2027 (avant : refus ; sans ce mode, seul le nombre de lignes est écrit).
RETENU (par N) si, dans CHACUN des deux jugements : log loss plus basse d'au moins 0,002 ET z > 2 ; et dans le jugement 1,
pire tranche de 10 points d'au moins 200 cas pas pire de plus d'un point (calibration). Au moins 2 000 lignes dans le
jugement 2.
Retenu : les tables « au moins N » des 3 points de la fiche joueur prennent δ (paquet suivant). Non retenu : rien ne
change, et pas de nouveau jugement sur ces matchs.
Sortie : basket/nba/etude_t3_correction_nba.json.

Usage : python basket/nba/etude_t3_correction_nba.py [--juger-suite]
"""
import datetime as dt
import json
import math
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

PAQUET = 1166
APPRENDRE = (2016, 2017, 2018, 2019)
JUGER = (2021, 2022, 2023, 2024, 2025)
DU, AU = '2026-12-30', '2027-01-31'
LANCER_LE = dt.date(2027, 2, 1)
NS = (1, 2, 3)
DEC, K0, BORNE = 0.5 ** (1 / 40), 5.0, 1.5
GAIN_MIN, Z_MIN, MIN_SUITE = 0.002, 2.0, 2000
SORTIE = os.path.join(ICI, 'etude_t3_correction_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_t3_correction_suite_nba.json')


def logloss(p, h):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(h * np.log(p) + (1 - h) * np.log(1 - p))


def deltas(C, ordre, p, h, compte):
    """δ par ligne, avec le passé du joueur seulement (lignes dans l'ordre des matchs)."""
    d = np.zeros(len(p))
    etat = {}
    for r in ordre:
        pid = C['pid'][r]
        S, V = etat.get(pid, (0.0, 0.0))
        d[r] = max(-BORNE, min(BORNE, S / (V + K0)))
        if compte[r]:
            etat[pid] = (S * DEC + (h[r] - p[r]), V * DEC + p[r] * (1 - p[r]))
    return d


def calibration(p, h):
    out = []
    for t in range(10):
        m = (p >= t / 10) & (p < (t + 1) / 10 if t < 9 else p <= 1)
        if m.sum() >= 200:
            out.append(abs(100 * (h[m].mean() - p[m].mean())))
    return round(max(out), 2) if out else None


def calcul(sel_juge):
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
    ordre = np.argsort(C['match'], kind='stable')
    jg = sel_juge(M, C, sa) & dix
    out = {}
    for N in NS:
        h = (y[:, k] >= N).astype(float)
        tab = np.array([h[ap & (dk == q)].mean() if (ap & (dk == q)).any() else h[ap].mean() for q in range(len(bornes) + 1)])
        p = tab[dk]
        d = deltas(C, ordre, p, h, dix)
        q = 1 / (1 + np.exp(-(np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))) + d)))
        l0, l1 = logloss(p[jg], h[jg]), logloss(q[jg], h[jg])
        g, se, z = E.gain_grappes(l0 - l1, C['match'][jg]) if jg.sum() > 30 else (0.0, 0.0, 0.0)
        out[str(N)] = {'n': int(jg.sum()), 'logloss_tenant': round(float(l0.mean()), 5) if jg.any() else None,
                       'logloss_candidat': round(float(l1.mean()), 5) if jg.any() else None, 'gain': round(float(g), 5),
                       'z': round(float(z), 1), 'pire_tranche_tenant': calibration(p[jg], h[jg]) if jg.any() else None,
                       'pire_tranche_candidat': calibration(q[jg], h[jg]) if jg.any() else None}
    return out


def etude_passee(journal=print):
    t0 = time.time()
    R = calcul(lambda M, C, sa: np.isin(sa, JUGER))
    for v in R.values():
        pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
        v['passe_1'] = bool(v['gain'] >= GAIN_MIN and v['z'] > Z_MIN and (pt is None or pc is None or pc <= pt + 1.0))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'jugement_1': R,
           'passent_1': [n for n, v in R.items() if v['passe_1']], 'jugement_2': 'à partir du 01/02/2027 (etude_t3_correction_suite_nba.json)',
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1166 jugement 1 : passent {res['passent_1'] or 'aucun'}")
    return res


def etude_suite(juger, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')

    def sel(M, C, sa):
        return np.array([DU <= M[i]['jour'] <= AU and M[i].get('type') == 'reguliere' for i in C['match']], dtype=bool)
    if not juger:
        M, P, _, _ = W.charger_tout()
        C = E.passe_joueurs(M, P)
        n = int(sel(M, C, None).sum())
        journal(f'1166 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/02/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    R = calcul(sel)
    for n, v in R.items():
        v['passe_2'] = bool(v['n'] >= MIN_SUITE and v['gain'] >= GAIN_MIN and v['z'] > Z_MIN)
        v['retenu'] = bool(v['passe_2'] and n in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [n for n, v in R.items() if v['retenu']]}
    journal(f"1166 jugement 2 : retenus {res['retenus'] or 'aucun'}")
    return res


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if '--juger-suite' in a:
        res, f = etude_suite(True), SORTIE_SUITE
    elif '--compter-suite' in a:
        res, f = etude_suite(False), SORTIE_SUITE
    else:
        res, f = etude_passee(), SORTIE
    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
