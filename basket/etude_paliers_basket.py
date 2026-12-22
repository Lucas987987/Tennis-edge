#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_paliers_basket.py — paquet 1110 (21/12/2026, Lucas : « des paliers total du match, écart et points de
chaque équipe, comme MatchUP NBA “chaque palier et sa cote” : 205 pts 77 %, 210 pts 69 %… mais avec le % de l'algo et
sa cote juste, pour la NBA, l'EuroLeague et l'EuroCup ; rien ne s'affiche tant qu'une étude n'a pas validé »).
Étude sportive seulement : résultats et scores attendus de l'algo, aucune cote nulle part.

RÈGLE ÉCRITE AVANT LE CODE (21 décembre 2026) — elle ne bouge plus
==================================================================
Données (celles du dépôt) :
  - EuroLeague (E) et EuroCup (U) : basket/brut/[EU]2007 → 2026 (paquet 739). Score attendu = modèle par possessions
    de l'étude 747 avec les réglages publiés (basket/etude_possessions.json, pente comprise), rejoué au fil de l'eau
    depuis 2007-08 (chaque prévision n'utilise que des matchs antérieurs) ;
  - NBA (N) : basket/nba/brut/NBA2015 → NBA2026, soit 2015-16 → 2026-27 (en cours) ; score attendu = l'algo « vivant »
    (basket/nba/modele_nba.py), avec les absences du rapport officiel quand il existe (basket/nba/blessures, depuis
    2021-22), exactement comme les matchs joués du fichier NBA (previsions_nba.construire) ; 2015-16 sert d'amorçage.
Découpage (comme les études 747 / 748 / 787 / 795) :
  - APPRENDRE : Europe 2015-16 → 2019-20 ; NBA 2016-17 → 2019-20 ;
  - 2020-21 À PART (salles vides) : jamais apprise ni jugée ;
  - JUGER UNE SEULE FOIS : 2021-22 → 2025-26 (les trois compétitions) ;
  - 2026-27 (en cours) : en information seulement (hors de tout apprentissage, jamais un critère).
  Le site n'a aucune archive des scores attendus figés avant match (le suivi du coffre ne fige que le %) : pas de
  contrôle prospectif possible aujourd'hui ; la saison 2026-27 rejouée en tient lieu, en information.
Loi (basket/paliers_basket.py, le même code que le site) :
  - par compétition, trois tranches de total attendu (terciles de l'apprentissage) ; dans chaque tranche, la loi
    empirique des résidus (réel − attendu) gardée en 101 quantiles, pour 4 familles : total, écart (domicile −
    extérieur), points du domicile, points de l'extérieur ;
  - P(valeur ≥ s) = P(centre + résidu ≥ s − 0,5) (scores entiers : correction de continuité d'un demi-point) ;
  - total : centre = total attendu de l'algo ; points : centre = score attendu de chaque équipe (avant arrondi) ;
  - écart : la loi des résidus est ANCRÉE sur le % de victoire : centre δ tel que P(écart ≥ 1) = % du domicile (le
    palier « le domicile gagne » dit exactement le %) ;
  Pourquoi cette loi et pas une normale ou une Skellam : les résidus du basket ont des queues et une asymétrie propres
  à chaque compétition (prolongations, fins de match à fautes) ; une loi apprise par quantiles les reprend sans
  hypothèse ; les tranches de total attendu laissent la dispersion grandir avec le rythme. Une Skellam suppose des
  points indépendants et une variance égale à la moyenne (faux au basket : surdispersion) ; une normale ignore
  l'asymétrie. Aucune autre loi n'est essayée (pas de choix a posteriori).
Seuils jugés : ceux que le site afficherait — multiples d'un pas fixe (total : 4 en Europe, 5 en NBA ; écart : 3 ;
  points d'une équipe : 3 ; environ un quart d'écart type), les 9 plus proches de la ligne de l'algo (le score attendu
  AFFICHÉ, basket/score_affiche.py) dont le % affiché reste entre 3 et 97 % ; pour l'écart, 0 devient 1.
  Le % jugé est le % AFFICHÉ (entier).
Référence naïve (« la fréquence historique de la compétition au même seuil relatif ») : P(valeur ≥ s) =
  fréquence, sur l'apprentissage, de (valeur − repère) ≥ (s − repère), le repère étant la moyenne des 200 derniers
  matchs de la compétition joués AVANT le jour du match (total, écart, points du domicile, points de l'extérieur) : elle
  connaît la compétition et son époque, rien du match.
VALIDÉ, par compétition et par famille (total / écart / points d'équipe, domicile et extérieur ensemble), si sur la
période jugée :
  1. au moins 30 matchs jugés (sinon rien n'est conclu) ;
  2. calibration par tranches de 10 points du % affiché : |% moyen annoncé − fréquence observée| ≤ 3 points sur TOUTES
     les tranches qui ont au moins 30 paires (match, seuil) ;
  3. Brier meilleur que la référence naïve : gain (Brier naïf − Brier de l'algo) > 0 ET intervalle de confiance à 95 %
     (bootstrap PAR MATCH, 1 000 tirages, graine 1110) entièrement au-dessus de 0 ;
  4. cohérence : % affiché décroissant (au sens large) avec le seuil sur chaque match ; total et points : fréquence
     observée de (valeur ≥ ligne de l'algo) entre 45 et 55 % et à 3 points au plus du % moyen annoncé pour ce seuil ;
     écart : P(écart ≥ 1) à 1 point au plus du % de victoire sur chaque match.
  Un bloc qui échoue → valide: false (la page n'affiche rien pour cette famille dans cette compétition).
Rien n'est un conseil. Sortie : basket/etude_paliers_basket.json (lu par basket/paliers_basket.py).

Usage : python basket/etude_paliers_basket.py [sortie json] [--brut DOSSIER] [--brut-nba DOSSIER] [--blessures DOSSIER]
"""
import collections
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for _d in (ICI, os.path.join(ICI, 'nba'), os.path.join(ICI, '..', 'scripts')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import paliers_basket as PB  # noqa: E402
import score_affiche as SA  # noqa: E402

PAQUET = 1110
SORTIE = os.path.join(ICI, 'etude_paliers_basket.json')
APPRENDRE = {'E': (2015, 2019), 'U': (2015, 2019), 'N': (2016, 2019)}
A_PART = 2020
JUGER = (2021, 2025)
INFO = 2026
FENETRE_NAIF = 200
B_BOOT, GRAINE = 1000, 1110
MIN_MATCHS, MIN_PAIRES_TRANCHE, TOL_CALIB = 30, 30, 3.0
LIGNE_50 = (45.0, 55.0)
TOL_ANCRE = 1.0
FAMS = ('total', 'ecart', 'pts')


# ------------------------------------------------------------------------------------------------ données
def ligne_match(comp, saison, date, p, cd, ce, pd_, pe):
    """Un match pour l'étude : centres avant arrondi, % (0-1), score affiché (1076), résultat."""
    sc = SA.score_entier(cd, ce, p)
    return {'comp': comp, 'saison': int(saison), 'date': str(date), 'p': float(p), 'cd': float(cd), 'ce': float(ce),
            'sd': int(sc[0]), 'se': int(sc[1]), 'pd': int(pd_), 'pe': int(pe)}


def matchs_europe(brut):
    """Les matchs EuroLeague / EuroCup rejoués avec les réglages publiés (étude 747)."""
    import etude_possessions as EP
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    M = EP.charger(brut)
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    out = []
    for m, r in zip(M, R):
        if not r:
            continue
        p = EP.pente(r[0], eq['pente'])
        out.append(ligne_match(m['comp'], m['saison'], m['date'].isoformat(), p, (r[2] + r[1]) / 2, (r[2] - r[1]) / 2,
                               m['pd'], m['pe']))
    return out


def matchs_nba(brut, blessures):
    """Les matchs NBA rejoués (algo vivant ; avec absences quand le rapport existe), comme previsions_nba.construire."""
    import etude_nba as E
    import fantome_nba as F
    M, _ = E.charger(brut)
    rap = F.charger_rapports(blessures, M, '2099-01-01')
    rj = F.rejouer_tout(M, rap)
    (Pv, _), (Pa, _) = rj['vivant'], rj['absences']
    out = []
    for i, m in enumerate(M):
        P = Pa if Pa['rapport'][i] else Pv
        tot, mu, p = float(P['total'][i]), float(P['mu'][i]), float(P['p'][i])
        if not (np.isfinite(tot) and np.isfinite(mu) and 0 < p < 1) or m.get('pd') is None:
            continue
        out.append(ligne_match('N', m['saison'], m['jour'], p, (tot + mu) / 2, (tot - mu) / 2, m['pd'], m['pe']))
    return out


def reperes_naifs(L):
    """Pour chaque match : la moyenne des FENETRE_NAIF derniers matchs de la compétition joués AVANT son jour
    (total, écart, points domicile, points extérieur) ; None tant qu'il n'y a pas 30 matchs avant."""
    par = collections.defaultdict(list)
    for k, m in enumerate(L):
        par[m['comp']].append(k)
    rep = [None] * len(L)
    for comp, idx in par.items():
        idx.sort(key=lambda k: L[k]['date'])
        fen = collections.deque(maxlen=FENETRE_NAIF)
        j = 0
        while j < len(idx):
            jour = L[idx[j]]['date']
            bloc = [k for k in idx[j:] if L[k]['date'] == jour]
            if len(fen) >= 30:
                a = np.mean(np.array(fen), axis=0)
                for k in bloc:
                    rep[k] = tuple(float(x) for x in a)
            for k in bloc:
                m = L[k]
                fen.append((m['pd'] + m['pe'], m['pd'] - m['pe'], m['pd'], m['pe']))
            j += len(bloc)
    return rep


# ------------------------------------------------------------------------------------------------ apprentissage
def apprendre(A):
    """Tables de la compétition sur les matchs d'apprentissage A : bornes des terciles du total attendu et 3 tables
    de 101 quantiles par famille."""
    tot = np.array([m['cd'] + m['ce'] for m in A])
    bornes = [round(float(x), 2) for x in np.quantile(tot, [1 / 3, 2 / 3])]
    tables = {f: [] for f in PB.FAMILLES}
    for i in range(3):
        S = [m for m in A if PB.tranche(bornes, m['cd'] + m['ce']) == i]
        tables['total'].append(PB.apprendre_quantiles([m['pd'] + m['pe'] - m['cd'] - m['ce'] for m in S]))
        tables['ecart'].append(PB.apprendre_quantiles([m['pd'] - m['pe'] - (m['cd'] - m['ce']) for m in S]))
        tables['pts_dom'].append(PB.apprendre_quantiles([m['pd'] - m['cd'] for m in S]))
        tables['pts_ext'].append(PB.apprendre_quantiles([m['pe'] - m['ce'] for m in S]))
    return {'bornes_total': bornes, 'tables': tables}


def apprendre_naif(A, rep):
    """Tables naïves (une par famille, sans tranche) : résidus (valeur − repère) de l'apprentissage."""
    v = {'total': [], 'ecart': [], 'pts_dom': [], 'pts_ext': []}
    for m, r in zip(A, rep):
        if r is None:
            continue
        v['total'].append(m['pd'] + m['pe'] - r[0])
        v['ecart'].append(m['pd'] - m['pe'] - r[1])
        v['pts_dom'].append(m['pd'] - r[2])
        v['pts_ext'].append(m['pe'] - r[3])
    return {f: PB.apprendre_quantiles(x) for f, x in v.items()}


# ------------------------------------------------------------------------------------------------ jugement
def paires(T, N, J, rep, comp):
    """Les paires (match, seuil) affichées pour chaque famille : {fam: dict de tableaux} + contrôles de cohérence."""
    pas = PB.PAS[comp]
    out = {f: {'j': [], 'p': [], 'pn': [], 'y': []} for f in FAMS}
    ligne50 = {f: {'pred': [], 'obs': []} for f in ('total', 'pts')}
    viol, ancre = {f: 0 for f in FAMS}, []
    for j, (m, r) in enumerate(zip(J, rep)):
        C = PB.centres(T, m['cd'], m['ce'], m['p'])
        if C is None or r is None:
            continue
        reels = {'total': m['pd'] + m['pe'], 'ecart': m['pd'] - m['pe'], 'pts_dom': m['pd'], 'pts_ext': m['pe']}
        lignes = {'total': m['sd'] + m['se'], 'ecart': m['sd'] - m['se'], 'pts_dom': m['sd'], 'pts_ext': m['se']}
        naif_c = {'total': r[0], 'ecart': r[1], 'pts_dom': r[2], 'pts_ext': r[3]}
        for f in PB.FAMILLES:
            fam = 'pts' if f.startswith('pts') else f
            Q, c = C[f]
            S = PB.seuils(Q, c, lignes[f], pas[fam], ecart=(f == 'ecart'))
            ps = [x['p'] for x in S]
            if any(a < b for a, b in zip(ps, ps[1:])):
                viol[fam] += 1
            for x in S:
                out[fam]['j'].append(j)
                out[fam]['p'].append(x['p'] / 100.0)
                out[fam]['pn'].append(float(PB.p_au_moins(N[f], naif_c[f], x['s'])))
                out[fam]['y'].append(1.0 if reels[f] >= x['s'] else 0.0)
            if fam != 'ecart':
                ligne50[fam]['pred'].append(float(PB.p_au_moins(Q, c, lignes[f])))
                ligne50[fam]['obs'].append(1.0 if reels[f] >= lignes[f] else 0.0)
        Qe, d = C['ecart']
        ancre.append(abs(float(PB.p_au_moins(Qe, d, 1)) - m['p']) * 100)
    return ({f: {k: np.array(v) for k, v in D.items()} for f, D in out.items()}, ligne50, viol, ancre)


def tranche10(p):
    return np.minimum((np.asarray(p) * 10).astype(int), 9)


def mesurer(D, n_matchs, rng):
    """Calibration par tranche de 10 points, Brier de l'algo et du naïf, gain et IC95 bootstrap par match."""
    j, p, pn, y = D['j'], D['p'], D['pn'], D['y']
    if not len(p):
        return {'n_matchs': 0, 'n_paires': 0}
    ids, jj = np.unique(j, return_inverse=True)
    n = len(ids)
    sq, sqn, cnt = (np.bincount(jj, w, n) for w in ((p - y) ** 2, (pn - y) ** 2, np.ones_like(p)))
    t = tranche10(p)
    cn = np.zeros((n, 10)); sp = np.zeros((n, 10)); sy = np.zeros((n, 10))
    np.add.at(cn, (jj, t), 1.0)
    np.add.at(sp, (jj, t), p)
    np.add.at(sy, (jj, t), y)
    W = np.zeros((B_BOOT, n))
    tir = rng.integers(0, n, size=(B_BOOT, n))
    for b in range(B_BOOT):
        W[b] = np.bincount(tir[b], minlength=n)
    bm, bn, bc = W @ sq, W @ sqn, W @ cnt
    gain_b = (bn - bm) / bc
    bcn, bsp, bsy = W @ cn, W @ sp, W @ sy
    calib = []
    for k in range(10):
        nk = float(cn[:, k].sum())
        if not nk:
            continue
        a, o = 100 * sp[:, k].sum() / nk, 100 * sy[:, k].sum() / nk
        with np.errstate(invalid='ignore', divide='ignore'):
            g = 100 * (bsp[:, k] - bsy[:, k]) / bcn[:, k]
        g = g[np.isfinite(g)]
        calib.append({'tranche': f'{10 * k}-{10 * k + 10} %', 'n': int(nk), 'annonce': round(float(a), 1), 'observe': round(float(o), 1),
                      'ecart': round(float(a - o), 1),
                      'ic95_ecart': [round(float(np.percentile(g, 2.5)), 1), round(float(np.percentile(g, 97.5)), 1)] if len(g) else None})
    bm_, bn_ = float(sq.sum() / cnt.sum()), float(sqn.sum() / cnt.sum())
    return {'n_matchs': int(n_matchs if n_matchs is not None else n), 'n_matchs_avec_seuils': int(n), 'n_paires': int(len(p)),
            'calibration': calib,
            'pire_ecart_tranche': max((abs(c['ecart']) for c in calib if c['n'] >= MIN_PAIRES_TRANCHE), default=None),
            'brier_algo': round(bm_, 5), 'brier_naif': round(bn_, 5), 'gain_brier': round(bn_ - bm_, 5),
            'ic95_gain_brier': [round(float(np.percentile(gain_b, 2.5)), 5), round(float(np.percentile(gain_b, 97.5)), 5)],
            'ic95_brier_algo': [round(float(np.percentile(bm / bc, 2.5)), 5), round(float(np.percentile(bm / bc, 97.5)), 5)],
            'ic95_brier_naif': [round(float(np.percentile(bn / bc, 2.5)), 5), round(float(np.percentile(bn / bc, 97.5)), 5)]}


def verdict(fam, mes, ligne50, viol, ancre):
    """(valide, raison) selon les 4 critères écrits avant."""
    if mes.get('n_matchs', 0) < MIN_MATCHS:
        return False, f"moins de {MIN_MATCHS} matchs jugés : rien n'est conclu"
    mauvaises = [c['tranche'] for c in mes['calibration'] if c['n'] >= MIN_PAIRES_TRANCHE and abs(c['ecart']) > TOL_CALIB]
    if mauvaises:
        return False, 'calibration : écart > 3 points sur ' + ', '.join(mauvaises)
    if not (mes['gain_brier'] > 0 and mes['ic95_gain_brier'][0] > 0):
        return False, 'Brier pas meilleur que la référence naïve (IC95 du gain touche 0)'
    if viol:
        return False, f'% non décroissant sur {viol} matchs'
    if fam == 'ecart':
        if ancre and max(ancre) > TOL_ANCRE:
            return False, f'P(écart ≥ 1) s\'écarte du % de {max(ancre):.1f} points'
    else:
        o, a = ligne50['obs'], ligne50['pred']
        if not (LIGNE_50[0] <= o <= LIGNE_50[1]) or abs(a - o) > TOL_CALIB:
            return False, f'ligne de l\'algo : observé {o:.1f} %, annoncé {a:.1f} %'
    return True, 'validé'


def juger(T, N, J, rep, comp, rng):
    P, L50, viol, ancre = paires(T, N, J, rep, comp)
    out = {}
    for fam in FAMS:
        mes = mesurer(P[fam], len(J), rng)
        l50 = None
        if fam != 'ecart' and L50[fam]['obs']:
            l50 = {'obs': round(100 * float(np.mean(L50[fam]['obs'])), 1), 'pred': round(100 * float(np.mean(L50[fam]['pred'])), 1),
                   'n': len(L50[fam]['obs'])}
            mes['ligne_algo'] = {'observe_pct': l50['obs'], 'annonce_pct': l50['pred'], 'n': l50['n']}
        if fam == 'ecart' and ancre:
            mes['ancrage_max_ecart_pts'] = round(max(ancre), 2)
        mes['non_decroissant'] = viol[fam]
        ok, raison = verdict(fam, mes, l50, viol[fam], ancre) if mes.get('n_paires') else (False, 'aucun match')
        mes['valide'], mes['raison'] = ok, raison
        out[fam] = mes
    return out


# ------------------------------------------------------------------------------------------------ étude
def etude(L, rng=None):
    """L : tous les matchs (ligne_match), toutes compétitions ; rend le document de l'étude."""
    rng = rng or np.random.default_rng(GRAINE)
    rep = reperes_naifs(L)
    comps = {}
    for comp in sorted({m['comp'] for m in L}, key=lambda c: 'EUN'.index(c) if c in 'EUN' else 9):
        a0, a1 = APPRENDRE.get(comp, APPRENDRE['E'])
        idx = [k for k, m in enumerate(L) if m['comp'] == comp]
        A = [L[k] for k in idx if a0 <= L[k]['saison'] <= a1]
        Aj = [rep[k] for k in idx if a0 <= L[k]['saison'] <= a1]
        if len(A) < 90:
            continue
        T = apprendre(A)
        N = apprendre_naif(A, Aj)
        Jk = [k for k in idx if JUGER[0] <= L[k]['saison'] <= JUGER[1] and L[k]['saison'] != A_PART]
        Ik = [k for k in idx if L[k]['saison'] == INFO]
        juge = juger(T, N, [L[k] for k in Jk], [rep[k] for k in Jk], comp, rng)
        info = juger(T, N, [L[k] for k in Ik], [rep[k] for k in Ik], comp, rng) if Ik else {}
        par_saison = {}
        for s in range(JUGER[0], JUGER[1] + 1):
            Sk = [k for k in Jk if L[k]['saison'] == s]
            if Sk:
                r = juger(T, N, [L[k] for k in Sk], [rep[k] for k in Sk], comp, rng)
                par_saison[str(s)] = {f: {'n_matchs': x.get('n_matchs'), 'gain_brier': x.get('gain_brier'),
                                          'pire_ecart_tranche': x.get('pire_ecart_tranche')} for f, x in r.items()}
        comps[comp] = dict(T, valide={f: bool(juge[f]['valide']) for f in FAMS},
                           raisons={f: juge[f]['raison'] for f in FAMS},
                           n_apprentissage=len(A), juge=juge, par_saison_info=par_saison,
                           info_2026_27={f: {k: x.get(k) for k in ('n_matchs', 'gain_brier', 'pire_ecart_tranche', 'calibration', 'ligne_algo')}
                                         for f, x in info.items()})
    return comps


def arguments(argv):
    sortie, brut, brut_nba, bless = SORTIE, os.path.join(ICI, 'brut'), os.path.join(ICI, 'nba', 'brut'), os.path.join(ICI, 'nba', 'blessures')
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--brut':
            brut, i = argv[i + 1], i + 2
        elif a == '--brut-nba':
            brut_nba, i = argv[i + 1], i + 2
        elif a == '--blessures':
            bless, i = argv[i + 1], i + 2
        else:
            sortie, i = a, i + 1
    return sortie, brut, brut_nba, bless


def main(argv=None):
    sortie, brut, brut_nba, bless = arguments(sys.argv[1:] if argv is None else argv)
    t0 = time.time()
    L = matchs_europe(brut) + matchs_nba(brut_nba, bless)
    comps = etude(L)
    doc = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle_id': PB.REGLE, 'regle': __doc__.split('RÈGLE ÉCRITE AVANT')[1].split('Usage :')[0].strip(),
           'decoupage': {'apprendre': {c: list(v) for c, v in APPRENDRE.items()}, 'a_part': A_PART, 'juger': list(JUGER),
                         'information': INFO},
           'donnees': {'E': 'basket/brut E2007 → E2026', 'U': 'basket/brut U2007 → U2026',
                       'N': 'basket/nba/brut NBA2015 → NBA2026 (2015-16 → 2026-27), rapports basket/nba/blessures 2021-22 →'},
           'controle_prospectif': "aucune archive de scores attendus figés avant match (le suivi ne fige que le %) : "
                                  "2026-27 rejouée, en information",
           'pas': PB.PAS, 'competitions': comps, 'temps_s': round(time.time() - t0, 1)}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for c, x in comps.items():
        print(c, 'valide :', x['valide'], '·', {f: x['raisons'][f] for f in FAMS}, flush=True)
    print(f'{time.time() - t0:.0f} s → {sortie}', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
