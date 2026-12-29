#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_combinaisons_recalage_nba.py — paquet 1178 (29/12/2026, après 1177). Les combinaisons NBA qui ont échoué en
1177 SUR LA CALIBRATION seulement (points + rebonds + passes, points + passes), avec le recalage par tranches de 1174.
Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Mêmes données, seuils, tenant, lignes et découpage que 1177 ; loi figée de 1177 (somme des lois du joueur + recalage
logistique). Candidats R et MR, recalage par tranches (15 tranches, isotone), choix sur 2020-21 : exactement 1174
(basket/etude_recalage_souple.py). JUGEMENT 1 (2021-22 → 2025-26) : RETENU-1 si gain ≥ 0,002 ET z > 2 ET pire tranche pas
pire que celle du tenant de plus d'un point. Branché si RETENU-1 ; JUGEMENT 2 (30/12/2026 → 28/02/2027, à partir du
01/03/2027, au moins 3 000 lignes) ; retiré s'il n'y passe pas.
Sortie : basket/nba/etude_combinaisons_recalage_nba.json ; jugement 2 : etude_combinaisons_recalage_suite_nba.json.

Usage : python basket/nba/etude_combinaisons_recalage_nba.py [--juger-suite | --compter-suite]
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
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_combinaisons_joueur_nba as CB  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402

PAQUET = 1178
CIBLES = ('pts_reb_pas', 'pts_pas')
SORTIE = os.path.join(ICI, 'etude_combinaisons_recalage_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_combinaisons_recalage_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)


def preparer():
    D, bases, reel, centre = CB.donnees()
    B = CB.bruts(D, bases)
    rec = json.load(open(CB.SORTIE, encoding='utf-8'))['site']['recalage']
    PL = lambda k, N: T.recaler(B[k][N - 1], *rec[k][str(N)]) if str(N) in rec[k] else B[k][N - 1]  # noqa: E731
    return D, {k: reel[k] for k in CIBLES}, {k: centre[k] for k in CIBLES}, PL


def etude_passee(journal=print):
    t0 = time.time()
    D, reel, centre, PL = preparer()
    ns, se = {k: CB.N_SITE[k] for k in CIBLES}, {k: CB.SEUILS[k] for k in CIBLES}
    Ch = RS.construire(D, reel, centre, PL, ns, se)
    R = RS.juger(D, reel, centre, PL, Ch, np.isin(D['sa'], T.JUGER), se)
    for v in R.values():
        v['passe_1'] = T.passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']], 'site': {'choix': Ch},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1178 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None, chemin_suite=None):
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = None
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            ret = set(S.get('retenus') or [])
    except (OSError, ValueError):
        pass
    return {k: X['site']['choix'][k] for k in X.get('passent_1') or [] if ret is None or k in ret}


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D, reel, centre, PL = preparer()
    sel = A.selection_suite(D)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1178 jugement 2 : {n} lignes à ce jour')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    R = RS.juger(D, reel, centre, PL, p1['site']['choix'], sel, {k: CB.SEUILS[k] for k in CIBLES})
    for st, v in R.items():
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('passent_1', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1178 jugement 2 : retenus {res['retenus'] or 'aucun'}")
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
