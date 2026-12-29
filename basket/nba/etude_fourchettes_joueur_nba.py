#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_fourchettes_joueur_nba.py — paquet 1175 (29/12/2026, Lucas : « fais tout »). Les fourchettes « 8 fois sur
10 » et « 5 fois sur 10 » de la fiche NBA tirées de la MÊME loi que le % « au moins N » propre au joueur, pour les critères
où ce % est branché. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Critères : points (1171), tirs à 3 points réussis (1174), tirs à 2 points (1169), rebonds (1169), passes (1169), rebonds
défensifs (1170) — les probabilités P(≥ N) branchées sur le site, rendues décroissantes. Lignes : au moins 10 minutes.
Fourchette d'un joueur pour un niveau q : bas = nombre de N avec P(≥ N) ≥ q, haut = nombre de N avec P(≥ N) > 1 − q.
q80 choisi dans 0,80 → 0,95 (pas de 0,01) et q50 dans 0,60 → 0,85 (pas de 0,01) sur la saison de sélection 2020-21 : la part
des matchs dans la fourchette la plus proche de 80 % (de 50 %).
Tenant : la fourchette affichée aujourd'hui (fourchettes 913, ou 1168 pour le 2 points), sur la valeur centrale.
JUGEMENT 1 (2021-22 → 2025-26), critère par critère : RETENU-1 si la couverture 80 est entre 75 et 85 % ET la couverture 50
entre 45 et 55 % ET (la largeur moyenne de la fourchette 80 n'est pas plus grande que celle du tenant OU la couverture 80
du tenant est hors de 75-85 %).
Branché si RETENU-1 ; JUGEMENT 2 (30/12/2026 → 28/02/2027, à partir du 01/03/2027, au moins 3 000 lignes), mêmes
conditions ; retiré s'il n'y passe pas. Une fourchette ne reste branchée que si le % de son critère l'est.
Sortie : basket/nba/etude_fourchettes_joueur_nba.json ; jugement 2 : etude_fourchettes_joueur_suite_nba.json.

Usage : python basket/nba/etude_fourchettes_joueur_nba.py [--juger-suite | --compter-suite]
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
import etude_tables_joueur_nba as T  # noqa: E402
import etude_seuils_joueur_nba as ES  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_points_composes_nba as PC  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import previsions_nba as PN  # noqa: E402

PAQUET = 1175
CRITERES = ('points', 't3_reussis', 'deux_points', 'rebonds', 'passes', 'rebonds_def')
CLE_SITE = {'points': 'points', 't3_reussis': 't3_reussis', 'deux_points': 't2_reussis', 'rebonds': 'rebonds',
            'passes': 'passes', 'rebonds_def': 'rebonds_def'}
N_MAX = {'points': 45, 't3_reussis': 10, 'deux_points': 16, 'rebonds': 20, 'passes': 16, 'rebonds_def': 18}
Q80, Q50 = [round(0.80 + 0.01 * i, 2) for i in range(16)], [round(0.60 + 0.01 * i, 2) for i in range(26)]
SORTIE = os.path.join(ICI, 'etude_fourchettes_joueur_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_fourchettes_joueur_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)


def matrices():
    """{critère: (P (N_MAX, lignes) décroissante, réel, centre)} + D."""
    D = PC.donnees()
    S68 = json.load(open(T.SORTIE, encoding='utf-8'))['site']
    S70 = json.load(open(A.SORTIE, encoding='utf-8'))['site']
    S71 = json.load(open(PC.SORTIE, encoding='utf-8'))['site']
    Ch69 = json.load(open(ES.SORTIE, encoding='utf-8'))['site']['choix']
    Ch74 = json.load(open(RS.SORTIE, encoding='utf-8'))['site']['N']
    out = {}
    for st in ('deux_points', 'rebonds', 'passes'):
        bornes, dk = ES.deciles(D, st)
        out[st] = np.array([ES.candidat(D, S68['modele'], Ch69, st, N, dk, len(bornes) + 1)[2] for N in range(1, N_MAX[st] + 1)])
    F = S68['modele']['t3_reussis']['loi']
    mu = F['c'] * np.maximum(D['base']['t3_reussis'], 1e-6) ** F['e']
    L = []
    for N in range(1, N_MAX['t3_reussis'] + 1):
        ab = S68['modele']['t3_reussis']['recalage'].get(str(N))
        q = T.nb_au_moins(N, mu, F['r'])
        L.append(RS.p_candidat(Ch74, 't3_reussis', N, T.recaler(q, *ab) if ab else q, D['centre']['t3_reussis'])[1])
    out['t3_reussis'] = np.array(L)
    D2 = A.preparer(['rebonds_def'])
    base_rd = D2['v2']['rebonds_def']
    Ch70 = S70['choix']['rebonds_def']
    dk = np.searchsorted(np.array(Ch70['bornes']), base_rd, side='right')
    L = []
    for N in range(1, N_MAX['rebonds_def'] + 1):
        pl = A.p_loi(S70['modele'], 'rebonds_def', base_rd, N)
        pt = np.clip(np.array(Ch70['taux'][N - 1])[dk], 1e-6, 1 - 1e-6)
        L.append(ES.melanger(pl, pt, Ch70['M'][str(N)]) if Ch70['choix'] == 'M' and str(N) in Ch70['M'] else
                 (pl if Ch70['choix'] == 'M' or Ch70['H'].get(str(N)) else pt))
    out['rebonds_def'] = np.array(L)
    B = PC.brut(D, S68, S70)
    Ch = S71['choix']['points']
    dk = np.searchsorted(np.array(Ch['bornes']), D['centre']['points'], side='right')
    L = []
    for N in range(1, N_MAX['points'] + 1):
        pl = T.recaler(B[N - 1], *S71['recalage'][str(N)]) if str(N) in S71['recalage'] else B[N - 1]
        pt = np.clip(np.array(Ch['taux'][N - 1])[dk], 1e-6, 1 - 1e-6)
        L.append(ES.melanger(pl, pt, Ch['M'][str(N)]) if Ch['choix'] == 'M' and str(N) in Ch['M'] else
                 (pl if Ch['choix'] == 'M' or Ch['H'].get(str(N)) else pt))
    out['points'] = np.array(L)
    reel = dict(D['reel'], rebonds_def=D2['y'][:, A.W.IX['rebonds_def']])
    centre = dict(D['centre'], rebonds_def=base_rd)
    return D, {st: (np.minimum.accumulate(out[st], axis=0), reel[st], centre[st]) for st in CRITERES}


def fourchette(P, q):
    return (P >= q).sum(axis=0), (P > 1 - q).sum(axis=0)


def couverture(P, y, q):
    b, h = fourchette(P, q)
    return float(np.mean((y >= b) & (y <= h))), float(np.mean(h - b))


def tenant(st, centre, regles):
    """Fourchette affichée aujourd'hui (bas 80, haut 80, bas 50, haut 50), à partir de la valeur centrale."""
    if st == 'deux_points':
        return None
    x = regles['stats'][st]
    L = np.array([PN.ligne_stat(dict(x, affiche_50=True), max(0.0, float(c))) for c in centre])
    return L[:, 1], L[:, 2], L[:, 4], L[:, 5]


def juger(D, MX, choix, sel, regles):
    R = {}
    for st, (P, y, c) in MX.items():
        jg = sel & D['dix']
        if jg.sum() <= 30:
            R[st] = {'n': int(jg.sum())}
            continue
        c80, l80 = couverture(P[:, jg], y[jg], choix[st]['q80'])
        c50, _ = couverture(P[:, jg], y[jg], choix[st]['q50'])
        v = {'n': int(jg.sum()), 'couverture_80': round(c80, 4), 'couverture_50': round(c50, 4), 'largeur_80': round(l80, 2)}
        Tn = tenant(st, c[jg], regles)
        if Tn is not None:
            v['tenant_couverture_80'] = round(float(np.mean((y[jg] >= Tn[0]) & (y[jg] <= Tn[1]))), 4)
            v['tenant_couverture_50'] = round(float(np.mean((y[jg] >= Tn[2]) & (y[jg] <= Tn[3]))), 4)
            v['tenant_largeur_80'] = round(float(np.mean(Tn[1] - Tn[0])), 2)
        R[st] = v
    return R


def passe(v, minimum=0):
    if 'couverture_80' not in v or v['n'] < minimum:
        return False
    ok = 0.75 <= v['couverture_80'] <= 0.85 and 0.45 <= v['couverture_50'] <= 0.55
    if 'tenant_largeur_80' in v:
        ok = ok and (v['largeur_80'] <= v['tenant_largeur_80'] or not 0.75 <= v['tenant_couverture_80'] <= 0.85)
    return bool(ok)


def etude_passee(journal=print):
    t0 = time.time()
    D, MX = matrices()
    sel = np.isin(D['sa'], ES.SELECTION) & D['dix']
    choix = {}
    for st, (P, y, _) in MX.items():
        q80 = min(Q80, key=lambda q: abs(couverture(P[:, sel], y[sel], q)[0] - 0.80))
        q50 = min(Q50, key=lambda q: abs(couverture(P[:, sel], y[sel], q)[0] - 0.50))
        choix[st] = {'q80': q80, 'q50': q50}
    R = juger(D, MX, choix, np.isin(D['sa'], T.JUGER), PN.regles_nba())
    for v in R.values():
        v['passe_1'] = passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']], 'site': {'choix': choix},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1175 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None, chemin_suite=None):
    """{clé de la fiche: (q80, q50)} branchés et pas retirés."""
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
    return {CLE_SITE[k]: (X['site']['choix'][k]['q80'], X['site']['choix'][k]['q50'])
            for k in X.get('passent_1') or [] if ret is None or k in ret}


def ligne_depuis_table(centre, table, q80, q50):
    """[valeur, bas 80, haut 80, 1, bas 50, haut 50] avec bas 80 ≤ bas 50 ≤ haut 50 ≤ haut 80."""
    b8, h8 = sum(1 for p in table if p >= q80), sum(1 for p in table if p > 1 - q80)
    b5, h5 = sum(1 for p in table if p >= q50), sum(1 for p in table if p > 1 - q50)
    b8, h8 = min(b8, h8, math.floor(centre)), max(h8, math.ceil(centre))   # la valeur attendue reste dans la fourchette
    b5 = min(max(b5, b8), h8)
    h5 = min(max(h5, b5), h8)
    return [centre, float(b8), float(h8), 1, float(b5), float(h5)]


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D, MX = matrices()
    sel = A.selection_suite(D)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1175 jugement 2 : {n} lignes à ce jour')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    R = juger(D, MX, p1['site']['choix'], sel, PN.regles_nba())
    for st, v in R.items():
        v['passe_2'] = passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('passent_1', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1175 jugement 2 : retenus {res['retenus'] or 'aucun'}")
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
