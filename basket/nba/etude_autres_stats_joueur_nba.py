#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_autres_stats_joueur_nba.py — paquet 1170 (29/12/2026, Lucas : « fais tout, on va améliorer tout ça »).
La recette de 1168-1169 (loi propre au joueur, puis mélange avec la table commune seuil par seuil) appliquée aux autres
statistiques NBA de la fiche. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Critères et seuils jugés : lancers francs réussis 2, 4, 6, 8 ; lancers francs tentés 2, 4, 6, 8 ; interceptions 1, 2, 3 ;
contres 1, 2, 3 ; pertes de balle 1, 2, 3, 4 ; rebonds offensifs 1, 2, 3, 4 ; rebonds défensifs 3, 5, 7, 9 ;
fautes 2, 3, 4, 5.
Tenant : la table commune (décile de la valeur centrale v2 sur l'apprentissage), comme 1168.
Loi du joueur : binomiale négative de moyenne c·base^e, dispersion r (grille de 1167), recalage par seuil (logistique),
appris sur 2016-17 → 2019-20 ; base = λL·aL pour les lancers réussis (lancers tentés attendus × adresse aux lancers du
joueur, K = 50, demi-vie 40 matchs), la valeur centrale v2 pour les autres.
Candidats H (hybride) et M (mélange logistique avec la table), choix entre eux sur la saison 2020-21 : exactement 1169.
JUGEMENT 1 (2021-22 → 2025-26, matchs d'au moins 10 minutes) : RETENU-1 si gain de log loss moyen ≥ 0,002 ET z > 2 (grappes
de match) ET pire tranche pas pire que celle du tenant de plus d'un point. Détail des seuils bas / hauts sans effet.
Mise en application (décision de Lucas pour 1168) : RETENU-1 → branché tout de suite. JUGEMENT 2 : matchs de saison
régulière du 30/12/2026 au 28/02/2027, à partir du 01/03/2027, au moins 3 000 lignes, mêmes conditions, modèle figé ;
retiré s'il n'y passe pas.
Sortie : basket/nba/etude_autres_stats_joueur_nba.json ; jugement 2 : etude_autres_stats_joueur_suite_nba.json.

Usage : python basket/nba/etude_autres_stats_joueur_nba.py [--juger-suite | --compter-suite]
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
import etude_tables_joueur_nba as T  # noqa: E402
import etude_seuils_joueur_nba as ES  # noqa: E402

PAQUET = 1170
SEUILS = {'lf_reussis': (2, 4, 6, 8), 'lf_tentes': (2, 4, 6, 8), 'interceptions': (1, 2, 3), 'contres': (1, 2, 3),
          'pertes': (1, 2, 3, 4), 'rebonds_off': (1, 2, 3, 4), 'rebonds_def': (3, 5, 7, 9), 'fautes': (2, 3, 4, 5)}
N_SITE = {'lf_reussis': 16, 'lf_tentes': 18, 'interceptions': 8, 'contres': 8, 'pertes': 10, 'rebonds_off': 10,
          'rebonds_def': 18, 'fautes': 6}
SORTIE = os.path.join(ICI, 'etude_autres_stats_joueur_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_autres_stats_joueur_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)
_DATA = {}


# ------------------------------------------------------------------------------------------------ moteur commun
def preparer(stats):
    """Données de base (comme 1168) + valeurs centrales v2, réels et adresses pour les statistiques demandées."""
    M, P, mu_, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu_), cand)
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, T.APPRENDRE) & Z['ok']
    X0 = W.x_minutes(Z)
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    v2 = {}
    for s in stats:
        k = W.IX[s]
        A_ = W.x_stat(Z, k, p0)
        v2[s] = np.maximum(0.0, A_ @ W.moindres_carres(A_[app], y[app, k]))
    dix = Z['ok'] & (y[:, 0] >= 10)
    return {'M': M, 'C': C, 'Z': Z, 'y': y, 'sa': sa, 'dix': dix, 'ap': app & dix, 'v2': v2}


def modele(D, reel, base, n_site):
    out = {}
    ap = D['ap']
    for st in reel:
        F = T.ajuster(reel[st][ap], base[st][ap])
        mu = F['c'] * np.maximum(base[st], 1e-6) ** F['e']
        rec = {}
        for N in range(1, n_site[st] + 1):
            h = (reel[st][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[str(N)] = [round(v, 5) for v in T.platt(T.nb_au_moins(N, mu[ap], F['r']), h)]
        out[st] = {'loi': F, 'recalage': rec}
    return out


def p_loi(Mo, st, base, N):
    F = Mo[st]['loi']
    mu = F['c'] * np.maximum(base, 1e-6) ** F['e']
    ab = Mo[st]['recalage'].get(str(N))
    q = T.nb_au_moins(N, mu, F['r'])
    return T.recaler(q, *ab) if ab else q


def choisir(D, reel, centre, PL, n_site, seuils):
    """H / M seuil par seuil, choix sur 2020-21 (exactement 1169). PL(st, N) → p de la loi pour toutes les lignes."""
    ap, sel = D['ap'], np.isin(D['sa'], ES.SELECTION) & D['dix']
    out = {}
    for st in reel:
        c, yv = centre[st], reel[st]
        bornes = np.unique(np.quantile(c[ap], np.linspace(0.1, 0.9, 9)))
        dk = np.searchsorted(bornes, c, side='right')
        nq = len(bornes) + 1
        Hc, Mc, taux, LL = {}, {}, [], {'H': [], 'M': []}
        for N in range(1, n_site[st] + 1):
            h = (yv >= N).astype(float)
            tab = np.array([h[ap & (dk == q)].mean() if (ap & (dk == q)).any() else h[ap].mean() for q in range(nq)])
            pt, pl = np.clip(tab[dk], 1e-6, 1 - 1e-6), PL(st, N)
            taux.append([round(float(x), 5) for x in tab])
            if 0.002 < h[ap].mean() < 0.998:
                Mc[str(N)] = ES.logistique3(np.column_stack([T.logit(pl[ap]), T.logit(pt[ap])]), h[ap])
            Hc[str(N)] = int(sel.any() and T.logloss(pl[sel], h[sel]).mean() < T.logloss(pt[sel], h[sel]).mean())
            if N in seuils[st] and sel.any():
                LL['H'].append(T.logloss(pl[sel] if Hc[str(N)] else pt[sel], h[sel]).mean())
                pm = ES.melanger(pl, pt, Mc[str(N)]) if str(N) in Mc else pl
                LL['M'].append(T.logloss(pm[sel], h[sel]).mean())
        lh, lm = float(np.mean(LL['H'])), float(np.mean(LL['M']))
        out[st] = {'choix': 'M' if lm < lh else 'H', 'selection_logloss': {'H': round(lh, 5), 'M': round(lm, 5)},
                   'H': Hc, 'M': Mc, 'bornes': [round(float(b), 5) for b in bornes], 'taux': taux}
    return out


def juger(D, reel, centre, PL, Ch, sel, seuils):
    jg, C = sel & D['dix'], D['C']
    R = {}
    for st, Ns in seuils.items():
        bornes = np.array(Ch[st]['bornes'])
        dk = np.searchsorted(bornes, centre[st], side='right')
        L0, L1, P0, P1, HH = [], [], [], [], []
        for N in Ns:
            h = (reel[st] >= N).astype(float)
            pt = np.clip(np.array(Ch[st]['taux'][N - 1])[dk], 1e-6, 1 - 1e-6)
            pl = PL(st, N)
            if Ch[st]['choix'] == 'H':
                pc = pl if Ch[st]['H'].get(str(N)) else pt
            else:
                pc = ES.melanger(pl, pt, Ch[st]['M'][str(N)]) if str(N) in Ch[st]['M'] else pl
            L0.append(T.logloss(pt[jg], h[jg])), L1.append(T.logloss(pc[jg], h[jg]))
            P0.append(pt[jg]), P1.append(pc[jg]), HH.append(h[jg])
        if jg.sum() <= 30:
            R[st] = {'n': int(jg.sum())}
            continue
        l0, l1 = np.mean(L0, axis=0), np.mean(L1, axis=0)
        g, _, z = E.gain_grappes(l0 - l1, C['match'][jg])
        H = np.concatenate(HH)
        k = max(1, len(Ns) // 2)
        R[st] = {'n': int(jg.sum()), 'choix': Ch[st]['choix'], 'gain': round(float(g), 5), 'z': round(float(z), 1),
                 'pire_tranche_tenant': T.calibration(np.concatenate(P0), H),
                 'pire_tranche_candidat': T.calibration(np.concatenate(P1), H),
                 'gain_seuils_bas': round(float(np.mean([(a - b).mean() for a, b in zip(L0[:k], L1[:k])])), 5),
                 'gain_seuils_hauts': round(float(np.mean([(a - b).mean() for a, b in zip(L0[k:], L1[k:])])), 5),
                 'par_seuil': {str(N): round(float(a.mean() - b.mean()), 5) for N, a, b in zip(Ns, L0, L1)}}
    return R


def selection_suite(D):
    return np.array([T.DU <= D['M'][i]['jour'] <= T.AU and D['M'][i].get('type') == 'reguliere' for i in D['C']['match']],
                    dtype=bool)


# ------------------------------------------------------------------------------------------------ cette étude
def donnees():
    stats = sorted(set(SEUILS) | {'lf_tentes'})
    D = preparer(stats)
    y, IX = D['y'], W.IX
    aL, AL = T.adresses(D['C'], D['Z'], y, IX['lf_reussis'], IX['lf_tentes'], T.K['lf'], D['ap'])
    reel = {st: y[:, IX[st]] for st in SEUILS}
    centre = {st: D['v2'][st] for st in SEUILS}
    base = dict(centre)
    base['lf_reussis'] = D['v2']['lf_tentes'] * aL
    D['ligue_lf'] = round(float(AL), 4)
    return D, reel, centre, base


def etude_passee(journal=print):
    t0 = time.time()
    D, reel, centre, base = donnees()
    Mo = modele(D, reel, base, N_SITE)
    PL = lambda st, N: p_loi(Mo, st, base[st], N)  # noqa: E731
    Ch = choisir(D, reel, centre, PL, N_SITE, SEUILS)
    R = juger(D, reel, centre, PL, Ch, np.isin(D['sa'], T.JUGER), SEUILS)
    for v in R.values():
        v['passe_1'] = T.passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']],
           'site': {'modele': Mo, 'choix': Ch, 'adresse_ligue_lf': D['ligue_lf'], 'K_lf': T.K['lf']},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1170 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def actifs(chemin=None, chemin_suite=None):
    """{critère: {'A': loi figée, 'choix': …}} des critères passés au jugement 1 et pas retirés au jugement 2."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    retires = set()
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            retires = {k for k in X.get('passent_1') or [] if k not in (S.get('retenus') or [])}
    except (OSError, ValueError):
        pass
    out = {}
    for st in X.get('passent_1') or []:
        if st not in retires:
            A = dict(X['site']['modele'][st])
            if st == 'lf_reussis':
                A.update(ligue=X['site']['adresse_ligue_lf'], K=X['site']['K_lf'])
            out[st] = {'A': A, 'choix': X['site']['choix'][st]}
    return out


def table_site(A, Ch, base, centre):
    """[P(≥1), …] du joueur : loi figée (recalée), combinée à la table commune selon le choix figé, décroissante."""
    F = A['loi']
    mu = np.array([F['c'] * max(float(base), 1e-6) ** F['e']])
    q = int(np.searchsorted(np.array(Ch['bornes']), centre, side='right'))
    out, prec = [], 1.0
    for N in range(1, len(Ch['taux']) + 1):
        ab = (A.get('recalage') or {}).get(str(N))
        pl = T.nb_au_moins(N, mu, F['r'])
        pl = float((T.recaler(pl, *ab) if ab else pl)[0])
        pt = min(max(Ch['taux'][N - 1][q], 1e-6), 1 - 1e-6)
        if Ch['choix'] == 'H':
            p = pl if Ch['H'].get(str(N)) else pt
        else:
            abc = Ch['M'].get(str(N))
            p = float(ES.melanger(np.array([pl]), np.array([pt]), abc)[0]) if abc else pl
        prec = min(prec, p)
        out.append(round(prec, 4))
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D, reel, centre, base = donnees()
    sel = selection_suite(D)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1170 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/03/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    Mo, Ch = p1['site']['modele'], p1['site']['choix']
    PL = lambda st, N: p_loi(Mo, st, base[st], N)  # noqa: E731
    R = juger(D, reel, centre, PL, Ch, sel, SEUILS)
    for st, v in R.items():
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('passent_1', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1170 jugement 2 : retenus {res['retenus'] or 'aucun'} · à retirer {res['a_retirer'] or 'aucun'}")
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
