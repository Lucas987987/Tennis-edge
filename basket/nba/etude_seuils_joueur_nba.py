#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_seuils_joueur_nba.py — paquet 1169 (29/12/2026, Lucas : « fais-le [les passes], et en même temps revérifie
les seuils bas et hauts sur tous les autres critères »). Suite de 1168 : la loi propre au joueur (volume × adresse) est
meilleure aux seuils hauts et moins bonne aux seuils bas pour les points, les rebonds et les passes. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Mêmes données, mêmes critères, mêmes seuils jugés, même tenant (table commune par décile de valeur centrale), même loi
propre au joueur que 1168 (basket/nba/etude_tables_joueur_nba.py, loi et recalage appris sur 2016-17 → 2019-20, figés).
Deux candidats, pour chacun des 5 critères (points, 2 points, 3 points, rebonds, passes), et pour CHAQUE seuil N de 1 au
maximum du site :
  H « hybride » : la loi du joueur au seuil N si elle bat la table commune à ce seuil sur la saison de sélection, sinon la
     table commune.
  M « mélange » : régression logistique p = logistique(a_N + b_N logit(p loi) + c_N logit(p table)), apprise sur
     2016-17 → 2019-20 (les deux probabilités ensemble ; au seuil N sans assez de cas des deux côtés : la loi recalée).
Choix entre H et M, critère par critère, AVANT le jugement : la plus petite log loss moyenne sur les seuils jugés, sur la
saison de sélection 2020-21 (saison à part, jamais apprise ni jugée).
JUGEMENT 1 du candidat choisi, saisons 2021-22 → 2025-26, contre la table commune, mesures et conditions de 1168 (log loss
moyenne sur les seuils jugés du critère, z par grappes de match, pire tranche de 10 points d'au moins 200 cas) :
RETENU-1 si gain ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du tenant de plus d'un point.
Détail affiché pour Lucas (sans effet sur le verdict) : le gain sur les seuils bas (première moitié des seuils jugés) et
hauts (seconde moitié).
Mise en application (même décision que 1168) : un critère RETENU-1 est branché sur le site tout de suite ; pour le 3 points
et le 2 points, déjà branchés par 1168, le candidat 1169 ne remplace la loi 1168 que si son gain au jugement 1 dépasse
celui de la loi 1168 sur les mêmes lignes. JUGEMENT 2 : matchs de saison régulière du 30/12/2026 au 28/02/2027, à partir du
01/03/2027 (au moins 3 000 lignes), mêmes conditions, modèle figé ; un critère qui n'y passe pas est retiré (retour à la
loi 1168 s'il l'avait remplacée et qu'elle tient au jugement 2 de 1168, sinon à la table commune).
Sortie : basket/nba/etude_seuils_joueur_nba.json ; jugement 2 : etude_seuils_joueur_suite_nba.json.

Usage : python basket/nba/etude_seuils_joueur_nba.py [--juger-suite | --compter-suite]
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
import etude_tables_joueur_nba as T  # noqa: E402

PAQUET = 1169
SELECTION = (2020,)
SORTIE = os.path.join(ICI, 'etude_seuils_joueur_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_seuils_joueur_suite_nba.json')
LANCER_LE = dt.date(2027, 3, 1)


def logistique3(X, h, tours=30):
    """Coefficients (a, b, c) de la régression logistique h ~ 1 + X[:,0] + X[:,1] (Newton, petite pénalité)."""
    A = np.column_stack([np.ones(len(h)), X])
    w = np.array([0.0, 0.5, 0.5])
    for _ in range(tours):
        q = 1 / (1 + np.exp(-(A @ w)))
        g = A.T @ (h - q) - 1e-6 * w
        H = (A * np.maximum(q * (1 - q), 1e-9)[:, None]).T @ A + 1e-6 * np.eye(3)
        try:
            d = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w = w + d
        if np.max(np.abs(d)) < 1e-8:
            break
    return [round(float(v), 5) for v in w]


def melanger(pl, pt, abc):
    a, b, c = abc
    return np.clip(1 / (1 + np.exp(-(a + b * T.logit(pl) + c * T.logit(pt)))), 1e-6, 1 - 1e-6)


def deciles(D, st):
    c, ap = D['centre'][st], D['ap']
    bornes = np.unique(np.quantile(c[ap], np.linspace(0.1, 0.9, 9)))
    return bornes, np.searchsorted(bornes, c, side='right')


def probas(D, Mo, st, N, dk, nq):
    """(p table commune, p loi recalée) au seuil N pour toutes les lignes."""
    ap, yv = D['ap'], D['reel'][st]
    h = (yv >= N).astype(float)
    tab = np.array([h[ap & (dk == q)].mean() if (ap & (dk == q)).any() else h[ap].mean() for q in range(nq)])
    pt = np.clip(tab[dk], 1e-6, 1 - 1e-6)
    F = Mo[st]['loi']
    mu = F['c'] * np.maximum(D['base'][st], 1e-6) ** F['e']
    ab = Mo[st]['recalage'].get(str(N))
    pl = T.recaler(T.nb_au_moins(N, mu, F['r']), *ab) if ab else T.nb_au_moins(N, mu, F['r'])
    return pt, pl, h, tab


def construire(D, Mo):
    """Ce qui est appris (2016-19) et choisi (2020-21), critère par critère : {'choix', 'H': {N: 0/1}, 'M': {N: [a,b,c]},
    'bornes', 'taux'}."""
    ap, dix = D['ap'], D['dix']
    sel = np.isin(D['sa'], SELECTION) & dix
    out = {}
    for st in T.SEUILS:
        bornes, dk = deciles(D, st)
        nq = len(bornes) + 1
        Hc, Mc, taux, LL = {}, {}, [], {'H': [], 'M': []}
        for N in range(1, T.N_SITE[st] + 1):
            pt, pl, h, tab = probas(D, Mo, st, N, dk, nq)
            taux.append([round(float(x), 5) for x in tab])
            if 0.002 < h[ap].mean() < 0.998:
                Mc[str(N)] = logistique3(np.column_stack([T.logit(pl[ap]), T.logit(pt[ap])]), h[ap])
            Hc[str(N)] = int(sel.any() and T.logloss(pl[sel], h[sel]).mean() < T.logloss(pt[sel], h[sel]).mean())
            if N in T.SEUILS[st] and sel.any():
                LL['H'].append(T.logloss(pl[sel] if Hc[str(N)] else pt[sel], h[sel]).mean())
                pm = melanger(pl, pt, Mc[str(N)]) if str(N) in Mc else pl
                LL['M'].append(T.logloss(pm[sel], h[sel]).mean())
        lh, lm = float(np.mean(LL['H'])), float(np.mean(LL['M']))
        out[st] = {'choix': 'M' if lm < lh else 'H', 'selection_logloss': {'H': round(lh, 5), 'M': round(lm, 5)},
                   'H': Hc, 'M': Mc, 'bornes': [round(float(b), 5) for b in bornes], 'taux': taux}
    return out


def candidat(D, Mo, Ch, st, N, dk, nq):
    pt, pl, h, _ = probas(D, Mo, st, N, dk, nq)
    C = Ch[st]
    if C['choix'] == 'H':
        pc = pl if C['H'].get(str(N)) else pt
    else:
        pc = melanger(pl, pt, C['M'][str(N)]) if str(N) in C['M'] else pl
    return pt, pl, pc, h


def juger(D, Mo, Ch, sel):
    jg, C = sel & D['dix'], D['C']
    R = {}
    for st, Ns in T.SEUILS.items():
        bornes, dk = deciles(D, st)
        nq = len(bornes) + 1
        L0, L1, L68, P0, P1, HH = [], [], [], [], [], []
        for N in Ns:
            pt, pl, pc, h = candidat(D, Mo, Ch, st, N, dk, nq)
            L0.append(T.logloss(pt[jg], h[jg]))
            L1.append(T.logloss(pc[jg], h[jg]))
            L68.append(T.logloss(pl[jg], h[jg]))
            P0.append(pt[jg]), P1.append(pc[jg]), HH.append(h[jg])
        if jg.sum() <= 30:
            R[st] = {'n': int(jg.sum())}
            continue
        l0, l1, l68 = np.mean(L0, axis=0), np.mean(L1, axis=0), np.mean(L68, axis=0)
        g, _, z = E.gain_grappes(l0 - l1, C['match'][jg])
        H = np.concatenate(HH)
        k = len(Ns) // 2
        R[st] = {'n': int(jg.sum()), 'choix': Ch[st]['choix'], 'gain': round(float(g), 5), 'z': round(float(z), 1),
                 'pire_tranche_tenant': T.calibration(np.concatenate(P0), H),
                 'pire_tranche_candidat': T.calibration(np.concatenate(P1), H),
                 'gain_loi_1168': round(float((l0 - l68).mean()), 5),
                 'gain_seuils_bas': round(float(np.mean([(a - b).mean() for a, b in zip(L0[:k], L1[:k])])), 5),
                 'gain_seuils_hauts': round(float(np.mean([(a - b).mean() for a, b in zip(L0[k:], L1[k:])])), 5),
                 'par_seuil': {str(N): round(float(a.mean() - b.mean()), 5) for N, a, b in zip(Ns, L0, L1)}}
    return R


def remplace_1168(st, v, passent_1168):
    """3 points / 2 points déjà branchés par 1168 : 1169 ne les remplace que s'il fait mieux que la loi 1168."""
    return v.get('passe_1') and (st not in ('t3_reussis', 'deux_points') or v['gain'] > v['gain_loi_1168'])


def etude_passee(journal=print):
    t0 = time.time()
    D = T.preparer()
    Mo = T.modele(D)
    Ch = construire(D, Mo)
    R = juger(D, Mo, Ch, np.isin(D['sa'], T.JUGER))
    for st, v in R.items():
        v['passe_1'] = T.passe(v)
        v['branche'] = bool(remplace_1168(st, v, None))
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']],
           'branches': [k for k, v in R.items() if v['branche']],
           'site': {'choix': Ch}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1169 jugement 1 : passent {res['passent_1'] or 'aucun'} · branchés {res['branches'] or 'aucun'} · {res['temps_s']} s")
    return res


# ------------------------------------------------------------------------------------------------ pour le site
def actifs(chemin=None, chemin_suite=None):
    """{critère: choix figé} des critères branchés par 1169 et pas retirés par son jugement 2. {} sans fichier."""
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
            retires = {k for k in X.get('branches') or [] if k not in (S.get('retenus') or [])}
    except (OSError, ValueError):
        pass
    return {k: X['site']['choix'][k] for k in X.get('branches') or [] if k not in retires}


def pour_site(chemin=None, chemin_suite=None, chemin_1168=None):
    """{critère: {'choix': …, 'A': loi 1168 figée (+ adresse de la ligue et K pour le 2 points)}} prêt pour le site."""
    Ac = actifs(chemin, chemin_suite)
    if not Ac:
        return {}
    try:
        with open(chemin_1168 or T.SORTIE, encoding='utf-8') as f:
            S68 = json.load(f)['site']
    except (OSError, ValueError, KeyError):
        return {}
    out = {}
    for st, Ch in Ac.items():
        A = dict(S68['modele'][st])
        if st in T.ADRESSE:
            A.update(ligue=S68['adresse_ligue'][T.ADRESSE[st]], K=S68['K'][T.ADRESSE[st]])
        out[st] = {'choix': Ch, 'A': A}
    return out


def table_site(st, A68, Ch, base, centre):
    """[P(≥1), …] du joueur au site : la loi 1168 (A68) combinée à la table commune selon le choix figé de 1169."""
    loi = T.table_joueur(st, A68, base)                      # déjà recalée et décroissante
    q = int(np.searchsorted(np.array(Ch['bornes']), centre, side='right'))
    out, prec = [], 1.0
    for N in range(1, len(loi) + 1):
        pt = min(max(Ch['taux'][N - 1][q], 1e-6), 1 - 1e-6)
        pl = min(max(loi[N - 1], 1e-6), 1 - 1e-6)
        if Ch['choix'] == 'H':
            p = pl if Ch['H'].get(str(N)) else pt
        else:
            abc = Ch['M'].get(str(N))
            p = float(melanger(np.array([pl]), np.array([pt]), abc)[0]) if abc else pl
        prec = min(prec, p)
        out.append(round(prec, 4))
    return out


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D = T.preparer()
    sel = np.array([T.DU <= D['M'][i]['jour'] <= T.AU and D['M'][i].get('type') == 'reguliere' for i in D['C']['match']], dtype=bool)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1169 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/03/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    p68 = json.load(open(T.SORTIE, encoding='utf-8'))
    R = juger(D, p68['site']['modele'], p1['site']['choix'], sel)        # modèles FIGÉS
    for st, v in R.items():
        v['passe_2'] = T.passe(v, T.MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and st in p1.get('branches', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in p1.get('branches', []) if not R.get(k, {}).get('retenu')]}
    journal(f"1169 jugement 2 : retenus {res['retenus'] or 'aucun'} · à retirer {res['a_retirer'] or 'aucun'}")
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
