#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_combinaisons_europe.py — paquet 1198 (30/12/2026, Lucas : « on fait tout »). Les COMBINAISONS de joueurs en
EuroLeague (E) et en EuroCup (U) : points + rebonds + passes, points + rebonds, points + passes, rebonds + passes. Elles
n'existent aujourd'hui qu'en NBA (913, 1177, 1178, 1182) ; en Europe, rien n'est affiché. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Par compétition. Données et découpage de 1173 (apprendre 2010-11 → 2019-20, sélection 2020-21, juger 2021-22 →
2025-26). Candidat « minutes d'abord » comme 1182 en NBA : scénarios de minutes et lois sachant les minutes de 1184
(fichier figé ; points = 2·X2 + 3·X3 + XL), indépendance sachant les minutes, combinaison par convolution, moyenne des
10 scénarios ; recalage par seuil (logistique, apprentissage, joueurs à 10 minutes ou plus) ; puis H, M, R ou MR choisi
sur 2020-21 ; puis la correction « moins de 10 minutes » de 1191 (q de 1191 par tranche ; g de chaque combinaison appris
sur l'apprentissage).
Tenant : la table commune par décile de la valeur centrale (somme des valeurs centrales v2), apprise sur l'apprentissage
avec tous les joueurs entrés.
Seuils jugés : points + rebonds + passes 10, 15, 20, 25 ; points + rebonds 8, 12, 16, 20 ; points + passes 8, 12, 16, 20 ;
rebonds + passes 4, 6, 8, 10.
Fourchettes : comme 1175 (bas = nombre de N avec P(≥ N) ≥ q, haut = nombre de N avec P(≥ N) > 1 − q ; q80 dans
0,80 → 0,95 et q50 dans 0,60 → 0,85 au pas de 0,01, choisis sur 2020-21).
JUGEMENT 1 (2021-22 → 2025-26, tous les joueurs ENTRÉS) : AFFICHÉE par (compétition, combinaison) si au moins 1 000
lignes ET gain de log loss ≥ 0,002 contre le tenant ET z > 2 (grappes de match) ET pire tranche du candidat à 3 points au
plus ET couverture de la fourchette 80 entre 75 et 85 % ET celle de la fourchette 50 entre 45 et 55 %.
JUGEMENT 2 : matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027 (au moins 1 500 lignes), mêmes conditions ;
retirée si elle n'y passe pas.
Sortie : basket/etude_combinaisons_europe.json.

DÉCISION DE LUCAS APRÈS LE JUGEMENT 1 (30/12/2026, hors règle, écrite ici et non dans la règle) : « on les applique » —
toutes les combinaisons passaient le gain, le z et les fourchettes, et ne manquaient que la pire tranche (3,1 à 4,4 points
pour 3). Affichées comme exception assumée (clé « decision_lucas » du JSON), SAUF rebonds + passes en EuroCup (gain 0,0007,
z 1,5 : pas distinguable de zéro). Le jugement 2 s'applique à elles comme aux autres.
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
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_recalage_souple as RS  # noqa: E402
import etude_combinaisons_joueur_nba as CB  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_minutes_dabord_europe as MDE  # noqa: E402
import etude_joueur_moins_10_min_europe as M91  # noqa: E402
import etude_joueur_moins_10_min_nba as MM  # noqa: E402

PAQUET = 1198
COMBOS = {'pts_reb_pas': ('points', 'rebonds', 'passes'), 'pts_reb': ('points', 'rebonds'), 'pts_pas': ('points', 'passes'),
          'reb_pas': ('rebonds', 'passes')}
SEUILS = {'pts_reb_pas': (10, 15, 20, 25), 'pts_reb': (8, 12, 16, 20), 'pts_pas': (8, 12, 16, 20), 'reb_pas': (4, 6, 8, 10)}
N_SITE = {'pts_reb_pas': 50, 'pts_reb': 40, 'pts_pas': 40, 'reb_pas': 22}
Q80, Q50 = [round(0.80 + 0.01 * i, 2) for i in range(16)], [round(0.60 + 0.01 * i, 2) for i in range(26)]
MIN_JUGE, MIN_SUITE = 1000, 1500
SORTIE = os.path.join(ICI, 'etude_combinaisons_europe.json')


def bruts(X, L, S, rows_all):
    D = X['D']
    n = len(D['sa'])
    B = {k: np.full((N_SITE[k], n), 0.5) for k in COMBOS}
    for i in range(0, len(rows_all), 20000):
        rows = rows_all[i:i + 20000]
        acc = {k: np.zeros((N_SITE[k], len(rows))) for k in COMBOS}
        Rs = np.array([S[t] for t in D['tr'][rows]])
        for k_ in range(len(Rs[0]) if len(rows) else 0):
            P = MDE.pmfs(L, X['base'], rows, Rs[:, k_])
            for k, parts in COMBOS.items():
                Q = P[parts[0]]
                for p in parts[1:]:
                    Q = CB.convoluer(Q, P[p])
                acc[k] += CB.au_moins(Q, N_SITE[k])
        for k in COMBOS:
            B[k][:, rows] = np.clip(acc[k] / max(1, len(S[0])), 1e-6, 1 - 1e-6)
    return B


def fourchette(T_, centre, q8, q5):
    """Bornes 80 et 50 de chaque ligne à partir des tables (N_site, lignes) : (b8, h8, b5, h5)."""
    b8, h8 = (T_ >= q8).sum(axis=0), (T_ > 1 - q8).sum(axis=0)
    b5, h5 = (T_ >= q5).sum(axis=0), (T_ > 1 - q5).sum(axis=0)
    b8, h8 = np.minimum(np.minimum(b8, h8), np.floor(centre)), np.maximum(h8, np.ceil(centre))
    b5 = np.minimum(np.maximum(b5, b8), h8)
    h5 = np.minimum(np.maximum(h5, b5), h8)
    return b8, h8, b5, h5


def couverture(y, b, h):
    return float(((y >= b) & (y <= h)).mean()) if len(y) else float('nan')


def tables(X, B, rows, site_k, centre, q, g, tr):
    Tb = MM.melange_table(site_k['choix'], site_k['recalage'], B[:, rows], centre[rows], B.shape[0])
    qa, ga = np.array(q)[tr[rows]], np.array(g)[tr[rows]]
    return np.minimum.accumulate(qa[None, :] * Tb + (1 - qa[None, :]) * ga.T, axis=0)


def etude(journal=print, suite=None):
    """suite = le JSON du jugement 1 : jugement 2 (modèle figé, matchs du 30/12/2026 au 28/02/2027)."""
    t0 = time.time()
    DATA, _ = LE.donnees()
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    J91 = json.load(open(M91.SORTIE, encoding='utf-8'))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'affichees': {}, 'site': {}}
    for comp, X in DATA.items():
        if comp not in J84['site'] or comp not in J91['site']:
            continue
        if suite is not None and comp not in (suite.get('site') or {}):
            continue
        S84 = suite['site'][comp] if suite is not None else J84['site'][comp]
        MDE.preparer(X)
        D = X['D']
        mins = X['reel_min']
        entre = (mins > 0) & np.isfinite(X['v2min'])
        app_e = entre & (D['sa'] >= LE.APPRENDRE[0]) & (D['sa'] <= LE.APPRENDRE[1])
        sel_e = entre & np.isin(D['sa'], LE.SELECTION)
        jg_e = entre & (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1])
        if suite is not None:
            jg_e = entre & np.array([LE.DU <= (j.date() if hasattr(j, 'date') else j) <= LE.AU for j in D['jours']], dtype=bool)
        reel = {k: sum(X['reel'][p] for p in parts) for k, parts in COMBOS.items()}
        centre = {k: sum(X['centre'][p] for p in parts) for k, parts in COMBOS.items()}
        B = bruts(X, S84['lois'], S84['scenarios'], np.flatnonzero((D['dix'] | entre) if suite is None else (jg_e | sel_e)))
        ap = D['ap']
        rec = {}
        for k in (COMBOS if suite is None else ()):
            rec[k] = {}
            for N in range(1, N_SITE[k] + 1):
                h = (reel[k][ap] >= N).astype(float)
                if 0.002 < h.mean() < 0.998:
                    rec[k][str(N)] = [round(v, 5) for v in T.platt(B[k][N - 1][ap], h)]
        PL = (lambda B_, rec_: (lambda k, N: T.recaler(B_[k][N - 1], *rec_[k][str(N)]) if str(N) in rec_[k] else B_[k][N - 1]))(B, rec)
        if suite is None:
            Ch_hm = A.choisir(D, reel, centre, PL, N_SITE, SEUILS)
            Ch_r = RS.construire(D, reel, centre, PL, N_SITE, SEUILS)
        q91, tr = (suite['site'][comp]['q'] if suite is not None else J91['site'][comp]['q']), D['tr']
        R1, site = {}, {'scenarios': S84['scenarios'], 'tranches_min': S84['tranches_min'], 'lois': S84['lois'], 'q': q91,
                        'combos': {}}
        for k in COMBOS:
            if suite is not None:
                if k not in suite['site'][comp]['combos']:
                    continue
                sk = suite['site'][comp]['combos'][k]
                g, c8, c5 = sk['g'], sk['q80'], sk['q50']
            choix = None if suite is not None else ({'famille': 'HM', **Ch_hm[k]} if min(Ch_hm[k]['selection_logloss'].values())
                     <= min(Ch_r[k]['selection_logloss'].values()) else {'famille': 'R', **Ch_r[k]})
            nt = len(q91)
            g = g if suite is not None else [[round(float((reel[k][app_e & (tr == t) & (mins < 10)] >= N).mean()), 5)
                  if (app_e & (tr == t) & (mins < 10)).any() else 0.0 for N in range(1, N_SITE[k] + 1)] for t in range(nt)]
            if suite is None:
                sk = {'choix': choix, 'recalage': rec[k], 'g': g}
            # tenant : table commune par décile du centre, tous les joueurs entrés de l'apprentissage
            bornes = np.unique(np.quantile(centre[k][app_e], np.linspace(0.1, 0.9, 9)))
            dk = np.searchsorted(bornes, centre[k], side='right')
            qs = [i for i in range(len(bornes) + 1) if (app_e & (dk == i)).any()]
            tab = {i: [float((reel[k][app_e & (dk == i)] >= N).mean()) for N in range(1, N_SITE[k] + 1)] for i in qs}
            # fourchettes : q80 / q50 choisis sur 2020-21
            if suite is None:
                rs = np.flatnonzero(sel_e)
                Ts = tables(X, B[k], rs, sk, centre[k], q91, g, tr)
                ys = reel[k][rs]
                c8 = min(Q80, key=lambda q: abs(couverture(ys, *fourchette(Ts, centre[k][rs], q, 0.7)[:2]) - 0.80))
                c5 = min(Q50, key=lambda q: abs(couverture(ys, *fourchette(Ts, centre[k][rs], c8, q)[2:]) - 0.50))
                sk.update({'q80': c8, 'q50': c5})
            # jugement
            rj = np.flatnonzero(jg_e)
            if len(rj) == 0:                                 # jugement 2 avant les matchs : rien à juger
                R1[k] = {'n': 0, 'affichee': False}
                site['combos'][k] = sk
                continue
            P1 = tables(X, B[k], rj, sk, centre[k], q91, g, tr)
            dj = np.array([d if d in tab else min(tab, key=lambda i: abs(i - d)) for d in dk[rj]])
            P0 = np.array([tab[d] for d in dj]).T
            L0, L1, A0, A1, H = [], [], [], [], []
            for N in SEUILS[k]:
                p0, p1 = np.clip(P0[N - 1], 1e-6, 1 - 1e-6), np.clip(P1[N - 1], 1e-6, 1 - 1e-6)
                h = (reel[k][rj] >= N).astype(float)
                L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
            gain, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][rj])
            Hc = np.concatenate(H)
            b8, h8, b5, h5 = fourchette(P1, centre[k][rj], c8, c5)
            v = {'n': int(len(rj)), 'gain': round(float(gain), 5), 'z': round(float(z), 1),
                 'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc),
                 'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc),
                 'couverture_80': round(couverture(reel[k][rj], b8, h8), 4), 'couverture_50': round(couverture(reel[k][rj], b5, h5), 4),
                 'largeur_80': round(float(np.mean(h8 - b8)), 2), 'q80': c8, 'q50': c5}
            v['affichee'] = bool(v['n'] >= (MIN_SUITE if suite is not None else MIN_JUGE) and v['gain'] >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= 3.0
                                 and 0.75 <= v['couverture_80'] <= 0.85 and 0.45 <= v['couverture_50'] <= 0.55)
            R1[k] = v
            site['combos'][k] = sk
        res['jugement_1'][comp] = R1
        res['affichees'][comp] = [k for k, v in R1.items() if v['affichee']]
        res['site'][comp] = site
        journal(f"1198 {comp} : affichées {res['affichees'][comp] or 'aucune'} ({time.time() - t0:.0f} s)")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def actifs(chemin=None, avec_suite=True):
    """{comp: site avec seulement les combinaisons affichées (règle ou décision de Lucas)} ; {} sinon."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    ret = None
    try:
        if not avec_suite:
            raise OSError
        with open((chemin or SORTIE).replace('.json', '_suite.json'), encoding='utf-8') as f:
            Sx = json.load(f)
        if Sx.get('juge'):
            ret = Sx.get('retenus') or {}
    except (OSError, ValueError):
        pass
    out = {}
    dl = (X.get('decision_lucas') or {}).get('combos') or {}
    for comp in sorted(set(X.get('affichees') or {}) | set(dl)):
        L = list((X.get('affichees') or {}).get(comp) or []) + [k for k in dl.get(comp, []) if k not in ((X.get('affichees') or {}).get(comp) or [])]
        L = [k for k in L if ret is None or k in (ret.get(comp) or [])]
        if L:
            S = X['site'][comp]
            out[comp] = dict(S, combos={k: S['combos'][k] for k in L})
    return out


def site_joueur(Si, v2, ad):
    """({combinaison: [P(≥1), …]}, {combinaison: [valeur, bas 80, haut 80, 1, bas 50, haut 50]}) d'un joueur européen."""
    import math
    v = lambda s: max(0.0, float(v2[LE.IXE[s]]))  # noqa: E731
    base = {'t3_reussis': v('t3_tentes') * ad['t3'], 't2_reussis': v('t2_tentes') * ad['t2'],
            'lf_reussis': v('lf_tentes') * ad['lf'], 'rebonds': v('rebonds'), 'passes': v('passes')}
    b = {k: np.array([x]) for k, x in base.items()}
    m0 = max(1.0, v('minutes'))
    t = int(np.searchsorted(np.array(Si['tranches_min']), m0, side='right'))
    acc = {k: np.zeros(N_SITE[k]) for k in Si['combos']}
    for Rk in Si['scenarios'][t]:
        P = MDE.pmfs(Si['lois'], b, np.array([0]), np.array([Rk]))
        for k in acc:
            Q = P[COMBOS[k][0]]
            for p in COMBOS[k][1:]:
                Q = CB.convoluer(Q, P[p])
            acc[k] += CB.au_moins(Q, N_SITE[k])[:, 0]
    tabs, lignes = {}, {}
    for k, a in acc.items():
        sk = Si['combos'][k]
        Bk = np.clip(a / len(Si['scenarios'][t]), 1e-6, 1 - 1e-6)[:, None]
        c = sum(v(p) for p in COMBOS[k])
        Tb = MM.melange_table(sk['choix'], sk['recalage'], Bk, np.array([c]), N_SITE[k])[:, 0]
        q, g = Si['q'][t], sk['g'][t]
        tab, prec = [], 1.0
        for N, p in enumerate(Tb, 1):
            prec = min(prec, q * float(p) + (1 - q) * g[N - 1])
            tab.append(round(prec, 4))
        tabs[k] = tab
        b8 = sum(1 for p in tab if p >= sk['q80'])
        h8 = sum(1 for p in tab if p > 1 - sk['q80'])
        b5 = sum(1 for p in tab if p >= sk['q50'])
        h5 = sum(1 for p in tab if p > 1 - sk['q50'])
        b8, h8 = min(b8, h8, math.floor(c)), max(h8, math.ceil(c))
        b5 = min(max(b5, b8), h8)
        h5 = min(max(h5, b5), h8)
        lignes[k] = [round(c, 1), float(b8), float(h8), 1, float(b5), float(h5)]
    return tabs, lignes


def main():
    res = etude()
    try:
        res['decision_lucas'] = json.load(open(SORTIE, encoding='utf-8'))['decision_lucas']
    except (OSError, ValueError, KeyError):
        pass
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__' and '--juger-suite' not in sys.argv[1:]:
    sys.exit(main())


def etude_suite(juger_, aujourdhui=None, journal=print):
    """Jugement 2 (règle) : modèle figé, matchs du 30/12/2026 au 28/02/2027, à partir du 01/03/2027, mêmes conditions.
    Les combinaisons de la décision de Lucas y sont jugées comme les autres (« retenus » : celles qui passent)."""
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LE.LANCER_LE:
        raise SystemExit('jugement prévu à partir du 2027-03-01 : rien n\'est calculé avant')
    X0 = json.load(open(SORTIE, encoding='utf-8'))
    actives = actifs(SORTIE, avec_suite=False)
    X0 = dict(X0, site={c: dict(X0['site'][c], combos={k: X0['site'][c]['combos'][k] for k in S['combos']})
                       for c, S in actives.items()})
    r = etude(journal, suite=X0)
    out = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': r['jugement_1'],
           'retenus': {c: L for c, L in r['affichees'].items()}}
    journal(f"1198 jugement 2 : {out['retenus']}")
    return out


if '--juger-suite' in sys.argv[1:] and __name__ == '__main__':
    _r = etude_suite(True)
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
    sys.exit(0)
