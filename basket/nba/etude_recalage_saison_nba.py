#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_recalage_saison_nba.py — paquet 922 (13/12/2026, Lucas : « on fait tout »). Recaler les projections des
joueurs NBA v2 sur la saison en cours. Étude sportive seulement.

RÈGLE (écrite ici le 13/12/2026, AVANT les matchs jugés : ils ne sont pas encore joués)
=====================================================================================
Constat (918, sur 2026-27 jusqu'au 11/12) : les tables « au moins N » v2 de points, rebonds et passes, calibrées sur
2023-26, s'écartent de 4 à 6 points cette saison ; les minutes v2 sont trop hautes d'environ 0,9 ; les fourchettes
restent justes (79-81 %).
Une seule idée : un DÉCALAGE DE SAISON par statistique. Pour un match du jour D : δ = médiane de (réel − valeur v2) sur
tous les joueurs ayant joué un match NBA de la saison en cours AVANT le jour D, rapprochée de 0 quand il y a peu de cas
(× n / (n + 2 000)). Valeur recalée = max(0, valeur v2 + δ) ; fourchettes v2 et tables v2 lues autour de la valeur
recalée. Aucun autre réglage.
Statistiques : les 16 de 913 et les 5 combinaisons (décalage de la combinaison = somme des décalages de ses parties).
JUGER UNE SEULE FOIS sur les matchs joués du 14/12/2026 au 15/01/2027 (mode --juger, lancé après le 16/01/2027).
RETENU, par statistique, si sur la période jugée (au moins 1 000 cas) :
  (a) l'erreur absolue moyenne baisse d'au moins 1 % ET de plus de 3 erreurs types (match par match) ;
  OU (b) la table « au moins N » devient calibrée (tranches de 10 % d'au moins 200 questions à 3 points au plus) alors
  que celle d'avant ne l'était pas, sans que l'erreur absolue moyenne monte de plus de 0,5 % ;
  ET dans les deux cas la fourchette « 8 fois sur 10 » recalée reste bonne (75-85 %).
Sortie : basket/nba/etude_recalage_saison_nba.json (mode --juger) ; sans --juger : l'état des décalages à ce jour
(information, rien n'est jugé).

Usage : python basket/nba/etude_recalage_saison_nba.py [--juger]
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

PAQUET = 922
SAISON = 2026
DU, AU = '2026-12-14', '2027-01-15'
PRIOR = 2000.0
SORTIE = os.path.join(ICI, 'etude_recalage_saison_nba.json')


def decalages(jours, resid, jours_cibles, prior=PRIOR):
    """Pour chaque jour cible : (médiane des résidus des jours < cible) × n / (n + prior). resid : (n × S)."""
    ordre = np.argsort(jours, kind='stable')
    J, Rz = np.asarray(jours)[ordre], resid[ordre]
    out = {}
    for d in sorted(set(jours_cibles)):
        k = int(np.searchsorted(J, d, side='left'))
        out[d] = np.zeros(resid.shape[1]) if k == 0 else np.median(Rz[:k], axis=0) * k / (k + prior)
    return out


def donnees():
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        V2 = json.load(f)
    v2 = W.predire(Z, V2['coefficients'])
    jours = np.array([M[i]['jour'] for i in C['match']])
    ok = (C['saison'] == SAISON) & Z['ok']
    return C, v2, C['y'].astype(float), jours, ok, V2


def etude(juger=False, journal=print):
    t0 = time.time()
    C, v2, y, jours, ok, V2 = donnees()
    resid = (y - v2)[ok]
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Usage :')[0].rstrip(), 'juge': bool(juger)}
    dern = max(jours[ok]) if ok.any() else None
    if dern:
        dd = decalages(jours[ok], resid, [dern + 'z'])[dern + 'z']
        res['decalages_a_ce_jour'] = {'jusqu_au': dern, 'cas': int(ok.sum()),
                                      'delta': {s: round(float(dd[k]), 3) for k, s in enumerate(W.NOMS)}}
    if not juger:
        res['temps_s'] = round(time.time() - t0, 1)
        return res
    jg = ok & (jours >= DU) & (jours <= AU)
    if jg.sum() < W.MIN_CAS:
        res['verdict'] = {'non_jugeable': True, 'cas': int(jg.sum())}
        return res
    D = decalages(jours[ok], resid, jours[jg])
    delta = np.array([D[d] for d in jours[jg]])
    rec = np.maximum(0.0, v2[jg] + delta)
    base, yy, grp = v2[jg], y[jg], C['match'][jg]
    res['stats'] = {}
    cibles = [(s, [s]) for s in W.NOMS] + [(k, b['parts']) for k, b in V2['combinaisons'].items()]
    for nom, parts in cibles:
        ix = [W.IX[p] for p in parts]
        c0, c1, yv = base[:, ix].sum(1), rec[:, ix].sum(1), yy[:, ix].sum(1)
        g = W.gain_eam(c0, c1, yv, grp)
        src = V2['stats'].get(nom) or V2['combinaisons'].get(nom)
        T = src.get('table')
        large = len(parts) > 1 or nom in E.LARGES
        t0j = E.juger_table(T, c0, yv, large) if T else None
        t1j = E.juger_table(T, c1, yv, large) if T else None
        Fq = src['fourchettes']
        f1 = E.couverture(Fq, c1, yv)
        a = g['n'] >= W.MIN_CAS and g['gain_pct'] >= 1.0 and g['z'] > 3.0
        b = bool(T and t1j['calibree'] and not t0j['calibree'] and g['gain_pct'] >= -0.5)
        res['stats'][nom] = {'eam': g, 'table_avant': t0j and {k: t0j[k] for k in ('calibree', 'pire_ecart_tranche_pts')},
                             'table_apres': t1j and {k: t1j[k] for k in ('calibree', 'pire_ecart_tranche_pts')},
                             'fourchette_recalee': f1, 'retenu': bool((a or b) and f1['bonne_80'])}
        journal(f"{nom:14s} EAM {g['eam_tenant']} → {g['eam_v2']} ({g['gain_pct']:+.2f} %, z {g['z']}) · table "
                f"{t0j and t0j['pire_ecart_tranche_pts']} → {t1j and t1j['pire_ecart_tranche_pts']} · couv. {f1['couverture_80']} · "
                f"{'RETENU' if res['stats'][nom]['retenu'] else '—'}")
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
