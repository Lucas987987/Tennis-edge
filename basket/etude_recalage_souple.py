#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_recalage_souple.py — paquet 1174 (29/12/2026, Lucas : « fais tout »). Les critères où la loi propre au joueur
gagne nettement mais dont le % est mal calé (pire tranche trop haute) : un recalage plus souple. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Critères (ceux qui ont échoué SUR LA CALIBRATION avec un gain ≥ 0,002 ou proche) : NBA tirs à 3 points réussis (loi 1168),
NBA lancers francs réussis (loi 1170) ; EuroLeague tirs à 3 points réussis, EuroLeague passes, EuroCup tirs à 2 points
réussis, EuroCup passes (lois 1173). Mêmes données, seuils jugés, tenant (table commune), lignes (≥ 10 minutes) et
découpages que leurs études.
Recalage « par tranches » d'une probabilité p, appris sur l'apprentissage, seuil par seuil : 15 tranches de p (quantiles),
fréquence observée par tranche rendue croissante (regroupement des voisins qui se contredisent), interpolation linéaire
entre les centres des tranches, plate au-delà.
Deux candidats : R = loi figée (déjà recalée par la logistique) puis recalage par tranches ; MR = mélange 1169 (logistique
loi + table, appris sur l'apprentissage) puis recalage par tranches. Choix entre R et MR sur la saison de sélection
2020-21 (log loss moyenne sur les seuils jugés).
JUGEMENT 1 (NBA 2021-22 → 2025-26 ; Europe 2021-22 → 2025-26) : RETENU-1 si gain ≥ 0,002 ET z > 2 ET pire tranche pas pire
que celle du tenant de plus d'un point (Europe : au moins 1 000 lignes). NBA 3 points (déjà branché par 1168) : remplace
la loi 1168 seulement si son gain dépasse celui de 1168 sur les mêmes lignes.
Branché si RETENU-1 ; JUGEMENT 2 sur les matchs du 30/12/2026 au 28/02/2027 à partir du 01/03/2027 (NBA au moins 3 000 lignes,
Europe 1 500 par compétition), modèle figé ; retiré s'il n'y passe pas.
Sortie : basket/etude_recalage_souple.json ; jugement 2 : etude_recalage_souple_suite.json.

Usage : python basket/etude_recalage_souple.py [--juger-suite | --compter-suite]
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, 'nba')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_nba as E  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_seuils_joueur_nba as ES  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402

PAQUET = 1174
TRANCHES = 15
CIBLES = {'N': ['t3_reussis', 'lf_reussis'], 'E': ['t3_reussis', 'passes'], 'U': ['t2_reussis', 'passes']}
SORTIE = os.path.join(ICI, 'etude_recalage_souple.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_recalage_souple_suite.json')
LANCER_LE = dt.date(2027, 3, 1)


# ------------------------------------------------------------------------------------------------ recalage par tranches
def pav(y, w):
    """Régression isotone croissante (regroupement des voisins qui se contredisent)."""
    v, ww, n = list(map(float, y)), list(map(float, w)), [1] * len(y)
    i = 0
    while i < len(v) - 1:
        if v[i] > v[i + 1] + 1e-12:
            t = ww[i] + ww[i + 1]
            v[i] = (v[i] * ww[i] + v[i + 1] * ww[i + 1]) / t
            ww[i], n[i] = t, n[i] + n[i + 1]
            del v[i + 1], ww[i + 1], n[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    return [x for x, k in zip(v, n) for _ in range(k)]


def apprendre_tranches(p, h, k=TRANCHES):
    bords = np.unique(np.quantile(p, np.linspace(0, 1, k + 1)))
    if len(bords) < 3:
        return None
    q = np.clip(np.searchsorted(bords, p, side='right') - 1, 0, len(bords) - 2)
    xs, ys, ns = [], [], []
    for b in range(len(bords) - 1):
        m = q == b
        if m.sum() >= 30:
            xs.append(float(p[m].mean())), ys.append(float(h[m].mean())), ns.append(int(m.sum()))
    if len(xs) < 2:
        return None
    return [[round(x, 6) for x in xs], [round(y, 6) for y in pav(ys, ns)]]


def recaler_tranches(p, R):
    if not R:
        return p
    return np.clip(np.interp(p, R[0], R[1]), 1e-5, 1 - 1e-5)


# ------------------------------------------------------------------------------------------------ données par critère
def jeux():
    """[(comp, D, reel, centre, PL, n_site, seuils, gain_branche)] — PL(st, N) = p de la loi figée pour toutes les lignes."""
    out = []
    D, reel, centre, base = A.donnees()                       # NBA (lancers : loi 1170)
    S70 = json.load(open(A.SORTIE, encoding='utf-8'))['site']['modele']
    D68 = T.preparer()
    S68 = json.load(open(T.SORTIE, encoding='utf-8'))['site']['modele']
    J68 = json.load(open(T.SORTIE, encoding='utf-8'))['jugement_1']
    def PLn(st, N):
        if st == 'lf_reussis':
            return A.p_loi(S70, st, base[st], N)
        F = S68[st]['loi']
        mu = F['c'] * np.maximum(D68['base'][st], 1e-6) ** F['e']
        ab = S68[st]['recalage'].get(str(N))
        q = T.nb_au_moins(N, mu, F['r'])
        return T.recaler(q, *ab) if ab else q
    reelN = {'lf_reussis': reel['lf_reussis'], 't3_reussis': D68['reel']['t3_reussis']}
    centreN = {'lf_reussis': centre['lf_reussis'], 't3_reussis': D68['centre']['t3_reussis']}
    seuilsN = {'t3_reussis': T.SEUILS['t3_reussis'], 'lf_reussis': A.SEUILS['lf_reussis']}
    nsN = {'t3_reussis': T.N_SITE['t3_reussis'], 'lf_reussis': A.N_SITE['lf_reussis']}
    jgN = np.isin(D68['sa'], T.JUGER)
    out.append(('N', D68, reelN, centreN, PLn, nsN, seuilsN, {'t3_reussis': J68['t3_reussis']['gain']}, jgN))
    DATA, _ = LE.donnees()
    P73 = json.load(open(LE.SORTIE, encoding='utf-8'))['site']
    for comp, X in DATA.items():
        Mo = P73[comp]['modele']
        PL = (lambda X_, Mo_: (lambda st, N: A.p_loi(Mo_, st, X_['base'][st], N)))(X, Mo)
        st_ = CIBLES[comp]
        jg = (X['D']['sa'] >= LE.JUGER[0]) & (X['D']['sa'] <= LE.JUGER[1])
        out.append((comp, X['D'], {s: X['reel'][s] for s in st_}, {s: X['centre'][s] for s in st_}, PL,
                    {s: LE.N_SITE[s] for s in st_}, {s: LE.SEUILS[s] for s in st_}, {}, jg))
    return out


def construire(D, reel, centre, PL, n_site, seuils):
    """Pour chaque critère : table commune, mélange (1169), recalages par tranches de R et MR, choix sur 2020-21."""
    ap, sel = D['ap'], np.isin(D['sa'], ES.SELECTION) & D['dix']
    out = {}
    for st in reel:
        c, yv = centre[st], reel[st]
        bornes = np.unique(np.quantile(c[ap], np.linspace(0.1, 0.9, 9)))
        dk = np.searchsorted(bornes, c, side='right')
        nq = len(bornes) + 1
        taux, Mc, RR, RM, LL = [], {}, {}, {}, {'R': [], 'MR': []}
        for N in range(1, n_site[st] + 1):
            h = (yv >= N).astype(float)
            tab = np.array([h[ap & (dk == q)].mean() if (ap & (dk == q)).any() else h[ap].mean() for q in range(nq)])
            taux.append([round(float(x), 5) for x in tab])
            pt, pl = np.clip(tab[dk], 1e-6, 1 - 1e-6), PL(st, N)
            if not 0.002 < h[ap].mean() < 0.998:
                continue
            Mc[str(N)] = ES.logistique3(np.column_stack([T.logit(pl[ap]), T.logit(pt[ap])]), h[ap])
            pm = ES.melanger(pl, pt, Mc[str(N)])
            RR[str(N)], RM[str(N)] = apprendre_tranches(pl[ap], h[ap]), apprendre_tranches(pm[ap], h[ap])
            if N in seuils[st] and sel.any():
                LL['R'].append(T.logloss(recaler_tranches(pl, RR[str(N)])[sel], h[sel]).mean())
                LL['MR'].append(T.logloss(recaler_tranches(pm, RM[str(N)])[sel], h[sel]).mean())
        lr, lm = float(np.mean(LL['R'])), float(np.mean(LL['MR']))
        out[st] = {'choix': 'MR' if lm < lr else 'R', 'selection_logloss': {'R': round(lr, 5), 'MR': round(lm, 5)},
                   'M': Mc, 'tranches_R': RR, 'tranches_MR': RM, 'bornes': [round(float(b), 5) for b in bornes], 'taux': taux}
    return out


def p_candidat(Ch, st, N, pl, centre):
    C = Ch[st]
    pt = np.clip(np.array(C['taux'][N - 1])[np.searchsorted(np.array(C['bornes']), centre, side='right')], 1e-6, 1 - 1e-6)
    if C['choix'] == 'R':
        return pt, recaler_tranches(pl, C['tranches_R'].get(str(N)))
    pm = ES.melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl
    return pt, recaler_tranches(pm, C['tranches_MR'].get(str(N)))


def juger(D, reel, centre, PL, Ch, sel, seuils):
    jg = sel & D['dix']
    R = {}
    for st, Ns in seuils.items():
        L0, L1, P0, P1, HH = [], [], [], [], []
        for N in Ns:
            h = (reel[st] >= N).astype(float)
            pt, pc = p_candidat(Ch, st, N, PL(st, N), centre[st])
            L0.append(T.logloss(pt[jg], h[jg])), L1.append(T.logloss(pc[jg], h[jg]))
            P0.append(pt[jg]), P1.append(pc[jg]), HH.append(h[jg])
        if jg.sum() <= 30:
            R[st] = {'n': int(jg.sum())}
            continue
        l0, l1 = np.mean(L0, axis=0), np.mean(L1, axis=0)
        g, _, z = E.gain_grappes(l0 - l1, D['C']['match'][jg])
        H = np.concatenate(HH)
        R[st] = {'n': int(jg.sum()), 'choix': Ch[st]['choix'], 'gain': round(float(g), 5), 'z': round(float(z), 1),
                 'pire_tranche_tenant': T.calibration(np.concatenate(P0), H),
                 'pire_tranche_candidat': T.calibration(np.concatenate(P1), H),
                 'par_seuil': {str(N): round(float(a.mean() - b.mean()), 5) for N, a, b in zip(Ns, L0, L1)}}
    return R


def etude_passee(journal=print):
    t0 = time.time()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'branches': {}, 'site': {}}
    for comp, D, reel, centre, PL, ns, seuils, g_branche, jg in jeux():
        Ch = construire(D, reel, centre, PL, ns, seuils)
        R = juger(D, reel, centre, PL, Ch, jg, seuils)
        for st, v in R.items():
            v['passe_1'] = bool(T.passe(v) and (comp == 'N' or v['n'] >= LE.MIN_JUGE))
            v['branche'] = bool(v['passe_1'] and (st not in g_branche or v['gain'] > g_branche[st]))
        res['jugement_1'][comp] = R
        res['branches'][comp] = [k for k, v in R.items() if v['branche']]
        res['site'][comp] = Ch
        journal(f"1174 {comp} : branchés {res['branches'][comp] or 'aucun'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


# ------------------------------------------------------------------------------------------------ pour le site
def actifs(chemin=None, chemin_suite=None):
    """{comp: {critère: choix figé}} branchés et pas retirés."""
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
            ret = S.get('retenus') or {}
    except (OSError, ValueError):
        pass
    out = {}
    for comp, L in (X.get('branches') or {}).items():
        L = [k for k in L if ret is None or k in (ret.get(comp) or [])]
        if L:
            out[comp] = {k: X['site'][comp][k] for k in L}
    return out


def table_site(Ch, pls, centre):
    """[P(≥1), …] : pls = probabilités de la loi figée (recalée logistique) aux seuils 1..n ; décroissante."""
    q = int(np.searchsorted(np.array(Ch['bornes']), centre, side='right'))
    out, prec = [], 1.0
    for N, pl in enumerate(pls, 1):
        pl = min(max(float(pl), 1e-6), 1 - 1e-6)
        pt = min(max(Ch['taux'][N - 1][q], 1e-6), 1 - 1e-6)
        if Ch['choix'] == 'R':
            p = float(recaler_tranches(np.array([pl]), Ch['tranches_R'].get(str(N)))[0])
        else:
            pm = float(ES.melanger(np.array([pl]), np.array([pt]), Ch['M'][str(N)])[0]) if str(N) in Ch['M'] else pl
            p = float(recaler_tranches(np.array([pm]), Ch['tranches_MR'].get(str(N)))[0])
        prec = min(prec, p)
        out.append(round(prec, 4))
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    p1 = json.load(open(SORTIE, encoding='utf-8')) if juger_ else None
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': {}, 'a_retirer': {}, 'lignes_a_ce_jour': {}}
    for comp, D, reel, centre, PL, ns, seuils, _, _ in jeux():
        if comp == 'N':
            sel = A.selection_suite(D)
        else:
            sel = np.array([LE.DU <= (j.date() if hasattr(j, 'date') else j) <= LE.AU for j in D['jours']], dtype=bool)
        if not juger_:
            res['lignes_a_ce_jour'][comp] = int((sel & D['dix']).sum())
            continue
        R = juger(D, reel, centre, PL, p1['site'][comp], sel, seuils)
        mini = T.MIN_SUITE if comp == 'N' else LE.MIN_SUITE
        for st, v in R.items():
            v['passe_2'] = T.passe(v, mini)
            v['retenu'] = bool(v['passe_2'] and st in p1['branches'].get(comp, []))
        res['jugement_2'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v.get('retenu')]
        res['a_retirer'][comp] = [k for k in p1['branches'].get(comp, []) if not R.get(k, {}).get('retenu')]
    journal(f"1174 jugement 2 : {res['retenus'] if juger_ else res['lignes_a_ce_jour']}")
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
