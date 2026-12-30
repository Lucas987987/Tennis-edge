#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_lois_joueur_europe.py — paquet 1173 (29/12/2026, Lucas : « fais tout »). La recette NBA 1168-1171 (loi propre au
joueur — volume attendu × adresse —, recalage par seuil, mélange avec la table commune seuil par seuil) sur l'EuroLeague
et l'EuroCup. Étude sportive seulement : feuilles de match officielles.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Par compétition (E, U), séparément. Valeurs centrales : celles des joueurs v2 Europe (916, coefficients figés), calculées
pour toutes les statistiques. Découpage de 916 : apprendre 2010-11 → 2019-20 ; sélection 2020-21 (saison exclue de 916,
jamais jugée) ; JUGER 2021-22 → 2025-26. Lignes : au moins 10 minutes.
Critères et seuils jugés : points 5, 10, 15, 20 ; rebonds 3, 5, 7 ; passes 2, 4, 6 ; tirs à 3 points réussis 1, 2, 3 ;
tirs à 2 points réussis 2, 3, 4, 5.
Tenant : la table commune (décile de la valeur centrale v2 sur l'apprentissage).
Lois du joueur (binomiale négative c·base^e, dispersion r sur la grille de 1167, recalage par seuil ; appris sur
l'apprentissage) : 3 points base = tirs à 3 tentés v2 × adresse à 3 points ; 2 points base = tirs à 2 tentés v2 × adresse à
2 points ; rebonds, passes : base = valeur centrale v2 ; points = 2·X2 + 3·X3 + XL (lancers réussis : lancers tentés v2 ×
adresse aux lancers), convolution exacte, puis recalage par seuil. Adresses : avant le match, demi-vie 40 matchs, dans la
compétition, rétrécies vers l'adresse de la compétition (K = 100 à 3 points, 150 à 2 points, 50 aux lancers).
Candidats H et M, choix sur la sélection, exactement comme 1169.
JUGEMENT 1 : RETENU-1 par (compétition, critère) si gain de log loss moyen ≥ 0,002 ET z > 2 (grappes de match) ET pire
tranche pas pire que celle du tenant de plus d'un point ET au moins 1 000 lignes jugées.
Branché si RETENU-1 (décision de Lucas pour 1168). JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027,
au moins 1 500 lignes par compétition, mêmes conditions, modèle figé ; retiré s'il n'y passe pas.
Sortie : basket/etude_lois_joueur_europe.json ; jugement 2 : etude_lois_joueur_europe_suite.json.

Usage : python basket/etude_lois_joueur_europe.py [--juger-suite | --compter-suite]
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
import etude_joueurs as EJ  # noqa: E402
import etude_possessions as EP  # noqa: E402
import etude_joueurs_v2_europe as XV  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_points_composes_nba as PC  # noqa: E402

PAQUET = 1173
SEUILS = {'points': (5, 10, 15, 20), 'rebonds': (3, 5, 7), 'passes': (2, 4, 6), 't3_reussis': (1, 2, 3),
          't2_reussis': (2, 3, 4, 5)}
N_SITE = {'points': 35, 'rebonds': 15, 'passes': 12, 't3_reussis': 8, 't2_reussis': 12}
K = {'t3': 100.0, 't2': 150.0, 'lf': 50.0}
DEC = 0.5 ** (1 / 40)
TIRS = {'t3': ('t3_reussis', 't3_tentes'), 't2': ('t2_reussis', 't2_tentes'), 'lf': ('lf_reussis', 'lf_tentes')}
APPRENDRE, SELECTION, JUGER = (2010, 2019), (2020,), (2021, 2025)
DU, AU, LANCER_LE = dt.date(2026, 12, 30), dt.date(2027, 2, 28), dt.date(2027, 3, 1)
MIN_JUGE, MIN_SUITE = 1000, 1500
SORTIE = os.path.join(ICI, 'etude_lois_joueur_europe.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_lois_joueur_europe_suite.json')
IXE = {n: k for k, n in enumerate(EJ.NOMS)}


def adresses_europe(M, ligue):
    """{(indice, pid): {'t3': a, 't2': a, 'lf': a}} AVANT chaque match (matchs joués et à venir), par (compétition, joueur) ;
    ligue = {comp: {'t3': adresse, …}}. Mise à jour après les matchs joués seulement."""
    etat, out = {}, {}
    for i, m in enumerate(M):
        c = m['comp']
        if c not in ligue:
            continue
        joue = bool(m.get('stats')) and not m.get('futur')
        for code in (m['dom'], m['ext']):
            for pid, v, _ in (m.get('joueurs') or {}).get(code, []):
                e = etat.setdefault((c, pid), {k: [0.0, 0.0] for k in TIRS})
                out[(i, pid)] = {k: (e[k][0] + K[k] * ligue[c][k]) / (e[k][1] + K[k]) for k in TIRS}
                if joue and v is not None and float(v[0] or 0) > 0:
                    for k, (r_, t_) in TIRS.items():
                        e[k][0] = e[k][0] * DEC + float(v[IXE[r_]] or 0)
                        e[k][1] = e[k][1] * DEC + float(v[IXE[t_]] or 0)
    return out


def adresse_ligue(M):
    S = {}
    for m in M:
        if not m.get('stats') or m.get('futur') or not (APPRENDRE[0] <= m['saison'] <= APPRENDRE[1]):
            continue
        s = S.setdefault(m['comp'], {k: [0.0, 0.0] for k in TIRS})
        for code in (m['dom'], m['ext']):
            for _, v, _ in (m.get('joueurs') or {}).get(code, []):
                if v is not None and float(v[0] or 0) >= 10:
                    for k, (r_, t_) in TIRS.items():
                        s[k][0] += float(v[IXE[r_]] or 0)
                        s[k][1] += float(v[IXE[t_]] or 0)
    return {c: {k: round(a / max(b, 1.0), 4) for k, (a, b) in s.items()} for c, s in S.items()}


def donnees():
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    with open(os.path.join(ICI, 'etude_joueurs_v2_europe.json'), encoding='utf-8') as f:
        V = json.load(f)['competitions']
    M = EJ.charger_joueurs(XV.BRUT)
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    TEN = XV.tenants(M, regle_j)
    F = XV.passe(M, R, XV.titulaires(XV.BRUT))
    lig = adresse_ligue(M)
    AD = adresses_europe(M, lig)
    out = {}
    for comp in ('E', 'U'):
        cles = sorted(k for k in TEN if M[k[0]]['comp'] == comp)
        Z = XV.matrice(cles, TEN, F)
        v2 = XV.predire(Z, V[comp]['coefficients'])
        y = Z['y']
        sa = np.array([M[i]['saison'] for i, _ in cles])
        dix = Z['ok'] & (y[:, 0] >= 10)
        ad = {k: np.array([AD.get(c, {}).get(k, lig[comp][k]) for c in cles]) for k in TIRS}
        v = lambda s: v2[:, IXE[s]]  # noqa: E731
        base = {'t3_reussis': v('t3_tentes') * ad['t3'], 't2_reussis': v('t2_tentes') * ad['t2'],
                'lf_reussis': v('lf_tentes') * ad['lf'], 'rebonds': v('rebonds'), 'passes': v('passes')}
        reel = {s: y[:, IXE[s]] for s in ('points', 'rebonds', 'passes', 't3_reussis', 't2_reussis', 'lf_reussis')}
        centre = {s: v(s) for s in SEUILS}
        jours = np.array([M[i]['date'] for i, _ in cles])
        app = (sa >= APPRENDRE[0]) & (sa <= APPRENDRE[1])
        out[comp] = {'D': {'sa': sa, 'dix': dix, 'ap': app & dix, 'C': {'match': np.array([i for i, _ in cles])},
                           'jours': jours}, 'base': base, 'reel': reel, 'centre': centre,
                       'v2min': v('minutes'), 'reel_min': y[:, IXE['minutes']]}
    return out, lig


def lois_comp(X):
    """Lois figées d'une compétition (apprentissage) : 2 points, 3 points, lancers, rebonds, passes ; et recalage des points."""
    D = X['D']
    base, reel = X['base'], X['reel']
    n_site = dict(N_SITE, lf_reussis=16)
    Mo = A.modele(D, {s: reel[s] for s in ('t3_reussis', 't2_reussis', 'lf_reussis', 'rebonds', 'passes')}, base, n_site)
    return Mo


def brut_points(X, Mo, rows=None):
    f = lambda s: Mo[s]['loi']['c'] * np.maximum(X['base'][s], 1e-6) ** Mo[s]['loi']['e']  # noqa: E731
    n = len(X['D']['dix'])
    rows = np.flatnonzero(X['D']['dix']) if rows is None else rows
    out = np.full((N_SITE['points'], n), 0.5)
    m2, m3, mL = f('t2_reussis'), f('t3_reussis'), f('lf_reussis')
    for i in range(0, len(rows), 50000):
        r = rows[i:i + 50000]
        out[:, r] = PC.au_moins_points(m2[r], Mo['t2_reussis']['loi']['r'], m3[r], Mo['t3_reussis']['loi']['r'],
                                       mL[r], Mo['lf_reussis']['loi']['r'], N_SITE['points'])
    return out


def PL_de(X, Mo, rec_pts, B):
    def PL(st, N):
        if st == 'points':
            return T.recaler(B[N - 1], *rec_pts[str(N)]) if str(N) in rec_pts else B[N - 1]
        return A.p_loi(Mo, st, X['base'][st], N)
    return PL


def avec_selection(D):
    """A.choisir lit la sélection 2020 dans D['sa'] avec ES.SELECTION : c'est la même saison (2020-21)."""
    return D


def etude_passee(journal=print):
    t0 = time.time()
    DATA, lig = donnees()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'passent_1': {}, 'site': {'adresse_ligue': lig, 'K': K, 'demi_vie': 40}}
    for comp, X in DATA.items():
        D = X['D']
        Mo = lois_comp(X)
        B = brut_points(X, Mo)
        ap, y = D['ap'], X['reel']['points']
        rec = {}
        for N in range(1, N_SITE['points'] + 1):
            h = (y[ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[str(N)] = [round(v, 5) for v in T.platt(B[N - 1][ap], h)]
        PL = PL_de(X, Mo, rec, B)
        reel = {s: X['reel'][s] for s in SEUILS}
        Ch = A.choisir(avec_selection(D), reel, X['centre'], PL, N_SITE, SEUILS)
        jug = (D['sa'] >= JUGER[0]) & (D['sa'] <= JUGER[1])
        R = A.juger(D, reel, X['centre'], PL, Ch, jug, SEUILS)
        for v in R.values():
            v['passe_1'] = bool(T.passe(v) and v.get('n', 0) >= MIN_JUGE)
        res['jugement_1'][comp] = R
        res['passent_1'][comp] = [k for k, v in R.items() if v['passe_1']]
        res['site'][comp] = {'modele': Mo, 'recalage_points': rec, 'choix': Ch}
        journal(f"1173 {comp} : passent {res['passent_1'][comp] or 'aucun'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


# ------------------------------------------------------------------------------------------------ pour le site
def actifs(chemin=None, chemin_suite=None):
    """{comp: [critères]} branchés et pas retirés, avec le fichier figé ; ({}, None) sans fichier."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}, None
    ret = {}
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            ret = {c: set(L) for c, L in (S.get('retenus') or {}).items()}
            ret = {c: ret.get(c, set()) for c in X.get('passent_1') or {}}
    except (OSError, ValueError):
        pass
    out = {c: [k for k in L if (c not in ret or k in ret[c])] for c, L in (X.get('passent_1') or {}).items()}
    return {c: L for c, L in out.items() if L}, X


def tables_joueur(X, comp, stats, v2, ad, souple=None):
    """{critère: [P(≥1), …]} d'un joueur (v2 = ses 18 valeurs centrales v2, ad = ses adresses avant le match).
    souple = {critère: choix figé de 1174} : la loi recalée par tranches (basket/etude_recalage_souple.py)."""
    S = X['site'][comp]
    souple = souple or {}
    stats = list(stats) + [k for k in souple if k not in stats]
    Mo, Ch = S['modele'], S['choix']
    v = lambda s: max(0.0, float(v2[IXE[s]]))  # noqa: E731
    base = {'t3_reussis': v('t3_tentes') * ad['t3'], 't2_reussis': v('t2_tentes') * ad['t2'],
            'lf_reussis': v('lf_tentes') * ad['lf'], 'rebonds': v('rebonds'), 'passes': v('passes')}
    out = {}
    for st in stats:
        if st == 'points':
            f = lambda s: Mo[s]['loi']['c'] * max(base[s], 1e-6) ** Mo[s]['loi']['e']  # noqa: E731
            B = PC.au_moins_points(np.array([f('t2_reussis')]), Mo['t2_reussis']['loi']['r'], np.array([f('t3_reussis')]),
                                   Mo['t3_reussis']['loi']['r'], np.array([f('lf_reussis')]), Mo['lf_reussis']['loi']['r'],
                                   N_SITE['points'])[:, 0]
            pls = [float(T.recaler(np.array([B[N - 1]]), *S['recalage_points'][str(N)])[0]) if str(N) in S['recalage_points']
                   else float(B[N - 1]) for N in range(1, N_SITE['points'] + 1)]
        else:
            pls = [float(A.p_loi(Mo, st, np.array([base[st]]), N)[0]) for N in range(1, N_SITE[st] + 1)]
        if st in souple:
            import etude_recalage_souple as RS
            out[st] = RS.table_site(souple[st], pls, v(st))
            continue
        C = Ch[st]
        q = int(np.searchsorted(np.array(C['bornes']), v(st), side='right'))
        L, prec = [], 1.0
        for N, pl in enumerate(pls, 1):
            pl = min(max(pl, 1e-6), 1 - 1e-6)
            pt = min(max(C['taux'][N - 1][q], 1e-6), 1 - 1e-6)
            if C['choix'] == 'H':
                p = pl if C['H'].get(str(N)) else pt
            else:
                abc = C['M'].get(str(N))
                p = float(A.ES.melanger(np.array([pl]), np.array([pt]), abc)[0]) if abc else pl
            prec = min(prec, p)
            L.append(round(prec, 4))
        out[st] = L
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    DATA, _ = donnees()
    sels = {c: np.array([DU <= (j.date() if hasattr(j, 'date') else j) <= AU for j in X['D']['jours']], dtype=bool)
            for c, X in DATA.items()}
    if not juger_:
        n = {c: int((s & DATA[c]['D']['dix']).sum()) for c, s in sels.items()}
        journal(f'1173 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/03/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': {}, 'retenus': {}, 'a_retirer': {}}
    for comp, X in DATA.items():
        S = p1['site'][comp]
        B = brut_points(X, S['modele'])
        PL = PL_de(X, S['modele'], S['recalage_points'], B)
        R = A.juger(X['D'], {s: X['reel'][s] for s in SEUILS}, X['centre'], PL, S['choix'], sels[comp], SEUILS)
        for st, v in R.items():
            v['passe_2'] = T.passe(v, MIN_SUITE)
            v['retenu'] = bool(v['passe_2'] and st in p1['passent_1'].get(comp, []))
        res['jugement_2'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v.get('retenu')]
        res['a_retirer'][comp] = [k for k in p1['passent_1'].get(comp, []) if not R.get(k, {}).get('retenu')]
    journal(f"1173 jugement 2 : retenus {res['retenus']} · à retirer {res['a_retirer']}")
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
