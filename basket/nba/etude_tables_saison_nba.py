#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_tables_saison_nba.py — paquet 929 (13/12/2026, Lucas : « fais tout »). Recaler les tables « au moins N »
des joueurs NBA sur la saison en cours. Étude sportive seulement ; complète l'étude 922 (recalage des valeurs centrales).

RÈGLE (écrite ici le 13/12/2026, AVANT les matchs jugés : ils ne sont pas encore joués)
=====================================================================================
Constat (918) : sur 2026-27, les tables « au moins N » v2 (apprises sur 2023-26) s'écartent de 4 à 6 points.
Une seule idée : un DÉCALAGE DE SAISON de la table, par statistique, sur l'échelle logit. Pour un match du jour D :
  p' = logistique(logit(p) + β), p = la table v2 lue au centre affiché (centre v2, ou centre recalé par 922 si 922 retient
  cette statistique), β appris par maximum de vraisemblance sur TOUTES les questions « au moins N » des matchs NBA de la
  saison en cours joués AVANT le jour D (questions de juger_table : N = centre arrondi −3…+3, −6…+6 pour minutes et points
  et les combinaisons), rapproché de 0 quand il y a peu de cas (× q / (q + 20 000), q = nombre de questions).
  Probabilités bornées à [0,5 %, 99,5 %] avant le logit. Aucun autre réglage.
Statistiques : celles de 913 qui ont une table (16) et les 5 combinaisons.
JUGER UNE SEULE FOIS sur les matchs joués du 14/12/2026 au 15/01/2027 (mode --juger, lancé après le 16/01/2027, APRÈS
le jugement de 922 : il lit etude_recalage_saison_nba.json).
RETENU, par statistique, si sur la période jugée (au moins 1 000 joueurs-matchs) :
  (a) la table devient calibrée (tranches de 10 % d'au moins 200 questions à 3 points au plus) alors que celle d'avant ne
  l'était pas ; OU (b) la log loss des questions baisse d'au moins 0,001 ET la pire tranche n'est pas pire.
Retenu : le site applique β (appris sur toute la saison jouée jusqu'à la veille, même formule) aux tables de cette
statistique.
Sortie : basket/nba/etude_tables_saison_nba.json (mode --juger) ; sans --juger : β à ce jour (information).

Usage : python basket/nba/etude_tables_saison_nba.py [--juger]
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
import etude_recalage_saison_nba as R922  # noqa: E402

PAQUET = 929
DU, AU = R922.DU, R922.AU
PRIOR_Q, BORNE = 20000.0, 0.005
SORTIE = os.path.join(ICI, 'etude_tables_saison_nba.json')


def questions(T, centre, y, large):
    """(p, issue) de toutes les questions « au moins N » (comme E.juger_table), avec l'indice de la ligne."""
    k = 6 if large else 3
    base = np.round(centre).astype(int)
    P, Y, L = [], [], []
    idx = np.arange(len(centre))
    for d in range(-k, k + 1):
        N = base + d
        ok = N >= 1
        P.append(E.proba_au_moins(T, centre[ok], N[ok]))
        Y.append((y[ok] >= N[ok]).astype(float))
        L.append(idx[ok])
    return np.concatenate(P), np.concatenate(Y), np.concatenate(L)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), BORNE, 1 - BORNE)
    return np.log(p / (1 - p))


def beta(lo, y, iters=30):
    b = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(lo + b)))
        g, h = float((y - p).sum()), float((p * (1 - p)).sum())
        if h <= 0:
            break
        d = g / h
        b += d
        if abs(d) < 1e-9:
            break
    return b * len(y) / (len(y) + PRIOR_Q)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def cibles(V2):
    out = [(s, [s]) for s in W.NOMS if (V2['stats'].get(s) or {}).get('table')]
    return out + [(k, b['parts']) for k, b in V2['combinaisons'].items() if b.get('table')]


def retenus_922():
    try:
        with open(R922.SORTIE, encoding='utf-8') as f:
            d = json.load(f)
        return {k for k, x in (d.get('stats') or {}).items() if x.get('retenu')} if d.get('juge') else set()
    except (OSError, ValueError):
        return set()


def etude(juger=False, journal=print):
    t0 = time.time()
    C, v2, y, jours, ok, V2 = R922.donnees()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Usage :')[0].rstrip(), 'juge': bool(juger), 'stats': {}}
    r922 = retenus_922()
    centre = v2.copy()
    if r922:                                                          # 922 retenu : le centre affiché est le centre recalé
        resid = (y - v2)[ok]
        D = R922.decalages(jours[ok], resid, jours[ok])
        delta = np.array([D[d] for d in jours[ok]])
        rec = np.maximum(0.0, v2[ok] + delta)
        for s in r922:
            if s in W.IX:
                centre[np.where(ok)[0], W.IX[s]] = rec[:, W.IX[s]]
    res['centres_922'] = sorted(r922)
    J = jours[ok]
    jg = (J >= DU) & (J <= AU)
    for nom, parts in cibles(V2):
        ix = [W.IX[p] for p in parts]
        src = V2['stats'].get(nom) or V2['combinaisons'].get(nom)
        T = src['table']
        large = len(parts) > 1 or nom in E.LARGES
        c, yv = centre[ok][:, ix].sum(1), y[ok][:, ix].sum(1)
        p, qy, li = questions(T, c, yv, large)
        lo, jq = logit(p), J[li]
        b_auj = beta(lo, qy)
        x = {'beta_a_ce_jour': round(b_auj, 4), 'questions_saison': int(len(p))}
        if juger:
            if jg.sum() < W.MIN_CAS:
                x['non_jugeable'] = True
            else:
                sel = (jq >= DU) & (jq <= AU)
                pj = np.empty(int(sel.sum()))
                ordre = np.argsort(jq, kind='stable')
                jt = jq[ordre]
                for d in sorted(set(jq[sel])):
                    k = int(np.searchsorted(jt, d, side='left'))
                    b = beta(lo[ordre[:k]], qy[ordre[:k]]) if k else 0.0
                    m = jq[sel] == d
                    pj[m] = 1 / (1 + np.exp(-(lo[sel][m] + b)))
                p0, yq = p[sel], qy[sel]
                _, cal0, pire0 = E.calibration(p0, yq)
                _, cal1, pire1 = E.calibration(pj, yq)
                g = ll(p0, yq) - ll(pj, yq)
                x.update({'joueurs_matchs': int(jg.sum()), 'questions': int(sel.sum()), 'log_loss_avant': round(ll(p0, yq), 5),
                          'log_loss_apres': round(ll(pj, yq), 5), 'gain': round(g, 5), 'pire_tranche_avant': pire0,
                          'pire_tranche_apres': pire1, 'calibree_avant': cal0, 'calibree_apres': cal1,
                          'retenu': bool((cal1 and not cal0) or (g >= 0.001 and pire1 <= pire0))})
        res['stats'][nom] = x
        journal(f"{nom:14s} β {x['beta_a_ce_jour']:+.3f} ({x['questions_saison']} questions)"
                + (f" · log loss {x['log_loss_avant']} → {x['log_loss_apres']} · pire {x['pire_tranche_avant']} → "
                   f"{x['pire_tranche_apres']} · {'RETENU' if x['retenu'] else '—'}" if 'retenu' in x else ''))
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    res = etude('--juger' in argv)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"{SORTIE} : {'jugé' if res['juge'] else 'état à ce jour (rien de jugé)'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
