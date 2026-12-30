#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_conditions_du_jour.py — les « conditions du jour » au tennis (paquet 1187, 30/12/2026, Lucas : « lance tous les
points en faisant parfaitement le job »).

LE CONSTAT. La forme du jour du moteur (σ, sigma_circuit.py) est un écart OPPOSÉ entre les deux joueurs : quand l'un sert
mieux que prévu, l'autre sert moins bien (+dz pour A, −dz pour B). Rien ne fait servir LES DEUX mieux (ou moins bien) le
même jour : balles, vent, chaleur, vitesse du court au-delà de la surface et du tournoi. Au basket, la cause commune
« minutes » a beaucoup apporté (1182-1185) ; ici la cause commune serait le niveau de service des deux joueurs à la fois,
qui change surtout le nombre de jeux et les tie-breaks.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs, profils, niveau ancré, découpage : exactement l'étude 243 (etude_sigma_archive.entrees : archive Sackmann, au
meilleur des 3 sets, score complet, sans abandon, niveau 'D' exclu, deux joueurs à au moins 10 matchs d'Elo, un match sur
PAS[circuit] ; apprentissage 2019–2022, jugement 2023 → juin 2026).
Distribution exacte ancrée sur le % du vainqueur (le vainqueur ne dépend pas de ce qui suit), forme du jour opposée σ EN
PLACE (ATP 0,15, WTA 0,15, Challenger 0,22 — sigma_circuit.DECISION), et EN PLUS un écart COMMUN c ~ N(0, σc²) ajouté au
logit du point de service des deux joueurs, 5 nœuds de Gauss-Hermite (indépendant de la forme opposée) ; ancrage refait
avec tous les nœuds. σc dans la grille 0 ; 0,05 ; 0,10 ; 0,15 ; 0,20 ; 0,25, choisi par circuit sur l'apprentissage.
Mesures (− log de la probabilité de ce qui s'est passé, vu du vainqueur) : FORME = total de jeux exact × au moins un
tie-break (oui / non) ; ÉCART = écart de jeux exact ; SETS = 2-0 ou 2-1.
σc choisi = la FORME la plus basse sur l'apprentissage. RETENU pour un circuit si, sur le jugement (au moins 1 000 matchs),
la FORME gagne au moins 0,005 contre σc = 0 ET ni l'ÉCART ni les SETS ne perdent plus de 0,002. Un σc retenu au bord de la
grille (0,25) est signalé « à surveiller » ; la grille n'est pas élargie après coup.
Retenu : le moteur reçoit σc pour ce circuit (distribution exacte et simulation, forme du match seulement) ; jugement 2 sur
les matchs suivis du 01/01/2027 au 31/03/2027 (sigma_circuit.py, mêmes mesures) ; retiré s'il n'y passe pas.
Rien ne change le % de victoire.
Sortie : simulateur/rapport_conditions_du_jour.json.

Usage : python simulateur/etude_conditions_du_jour.py /tmp/sackmann . [--entrees cache.pkl.gz] [--processus 2]
"""
import datetime as dt
import gzip
import json
import math
import os
import pickle
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_sigma_archive as ESA  # noqa: E402

PAQUET = 1187
GRILLE_C = (0.0, 0.05, 0.10, 0.15, 0.20, 0.25)
SIGMA = {'ATP': 0.15, 'WTA': 0.15, 'CH': 0.22}
GAIN_MIN, PERTE_MAX, MIN_JUGE = 0.005, 0.002, 1000
SORTIE = os.path.join(ICI, 'rapport_conditions_du_jour.json')
# 5 nœuds de Gauss-Hermite (loi normale centrée réduite)
_ZC = (-2.856970013872806, -1.355626179974266, 0.0, 1.355626179974266, 2.856970013872806)
_WC = (0.011257411327720691, 0.22207592200561266, 0.5333333333333333, 0.22207592200561266, 0.011257411327720691)


def noeuds(sigma, sigma_c):
    """[(écart opposé dz pour A, écart commun dc, poids)]."""
    import modele as M
    N = []
    for z, w in zip(M._Z, M._W):
        for zc, wc in (zip(_ZC, _WC) if sigma_c > 0 else ((0.0, 1.0),)):
            N.append((sigma * z, sigma_c * zc, w * wc))
    return N


def ancrage(f, lo=-6.0, hi=6.0, tol=1e-12):
    """Racine de f croissante sur [lo, hi] (Illinois : fausse position encadrée), à la place de 40 dichotomies : même
    racine (écart < 1e-9 sur le décalage), environ cinq fois moins d'évaluations. Calcul seulement, la règle ne change pas."""
    flo, fhi = f(lo), f(hi)
    if flo >= 0:
        return lo
    if fhi <= 0:
        return hi
    cote = 0
    for _ in range(100):
        x = (lo * fhi - hi * flo) / (fhi - flo)
        fx = f(x)
        if abs(fx) < tol or hi - lo < 1e-12:
            return x
        if fx < 0:
            lo, flo = x, fx
            if cote == -1:
                fhi /= 2
            cote = -1
        else:
            hi, fhi = x, fx
            if cote == 1:
                flo /= 2
            cote = 1
    return (lo + hi) / 2


def distribution(cA, cB, p_victoire, sigma, sigma_c):
    """{score set par set vu de A : probabilité}, au meilleur des 3, ancré sur p_victoire avec tous les nœuds."""
    import distribution_exacte as DE
    import match_simule as MS
    N = noeuds(sigma, sigma_c)
    la, lb = MS._lg(MS.p_service(cA)), MS._lg(MS.p_service(cB))
    dA, dB = cA.get('bp', 0.0), cB.get('bp', 0.0)
    f = lambda dd: sum(w * MS.victoire(MS._sg(la + dd + dz + dc), MS._sg(lb - dd - dz + dc), 2, None, dA, dB)  # noqa: E731
                       for dz, dc, w in N) - p_victoire
    dd = ancrage(f)
    a, b = MS._sg(la + dd), MS._sg(lb - dd)
    out = {}
    for dz, dc, w in N:
        ca, cb = MS.ajuster(cA, MS._sg(MS._lg(a) + dz + dc)), MS.ajuster(cB, MS._sg(MS._lg(b) - dz + dc))
        for score, pr in DE.distribution_match(MS.p_service(ca), MS.p_service(cb), 2, None, ca.get('bp', 0.0),
                                               cb.get('bp', 0.0)).items():
            out[score] = out.get(score, 0.0) + w * pr
    return out


def mesures(dist, sets):
    """(FORME, ÉCART, SETS) : − log P de ce qui s'est passé."""
    jeux = sum(a + b for a, b in sets)
    tb = any(max(a, b) == 7 and min(a, b) == 6 for a, b in sets)
    pf = sum(p for s, p in dist.items() if sum(a + b for a, b in s) == jeux
             and any(max(a, b) == 7 and min(a, b) == 6 for a, b in s) == tb)
    pe, ps = ESA.mesures(dist, sets)
    return -math.log(max(pf, 1e-12)), pe, ps


def _calcul(e):
    _, c, cG, cP, pg, sets = e
    return {f"{sc}": mesures(distribution(cG, cP, pg, SIGMA[c], sc), sets) for sc in GRILLE_C}


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    archive, racine = argv[1], argv[2]
    cache = argv[argv.index('--entrees') + 1] if '--entrees' in argv else None
    proc = int(argv[argv.index('--processus') + 1]) if '--processus' in argv else 2
    if cache and os.path.exists(cache):
        E = pickle.load(gzip.open(cache, 'rb'))
    else:
        E = ESA.entrees(archive, racine)
        if cache:
            pickle.dump(E, gzip.open(cache, 'wb'))
    print(f'{len(E)} matchs rejoués', flush=True)
    from multiprocessing import Pool
    parts = argv[argv.index('--parts') + 1] if '--parts' in argv else None
    R = []
    with Pool(proc) as pool:
        for i in range(0, len(E), 400):                 # par morceaux, repris si le calcul est interrompu
            f = os.path.join(parts, f'part_{i:06d}.pkl') if parts else None
            if f and os.path.exists(f):
                R += pickle.load(open(f, 'rb'))
                continue
            r = pool.map(_calcul, E[i:i + 400], chunksize=10)
            if f:
                os.makedirs(parts, exist_ok=True)
                pickle.dump(r, open(f + '.tmp', 'wb'))
                os.replace(f + '.tmp', f)
            R += r
            print(f'{min(i + 400, len(E))}/{len(E)}', flush=True)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'sigma_oppose': SIGMA,
           'grille': list(GRILLE_C), 'circuits': {}, 'retenus': {}}
    coupure = ESA.COUPURE.isoformat()
    for c in ('ATP', 'WTA', 'CH'):
        ia = [i for i, e in enumerate(E) if e[1] == c and e[0] < coupure]
        ij = [i for i, e in enumerate(E) if e[1] == c and e[0] >= coupure]
        if not ia or not ij:
            continue
        moy = lambda I, sc, k: sum(R[i][f'{sc}'][k] for i in I) / len(I)  # noqa: E731
        ga = {f'{sc}': round(moy(ia, sc, 0), 5) for sc in GRILLE_C}
        choisi = min(GRILLE_C, key=lambda sc: ga[f'{sc}'])
        j0 = [moy(ij, 0.0, k) for k in range(3)]
        j1 = [moy(ij, choisi, k) for k in range(3)]
        gains = [round(a - b, 5) for a, b in zip(j0, j1)]
        # erreur type de la FORME (gain par match)
        d = [R[i]['0.0'][0] - R[i][f'{choisi}'][0] for i in ij]
        m_ = sum(d) / len(d)
        se = math.sqrt(sum((x - m_) ** 2 for x in d) / max(len(d) - 1, 1) / len(d)) if len(d) > 1 else 0.0
        ok = len(ij) >= MIN_JUGE and gains[0] >= GAIN_MIN and gains[1] >= -PERTE_MAX and gains[2] >= -PERTE_MAX
        res['circuits'][c] = {'matchs_apprentissage': len(ia), 'matchs_jugement': len(ij), 'forme_apprentissage': ga,
                              'sigma_c_choisi': choisi,
                              'jugement_forme_ecart_sets': {'sigma_c_0': [round(x, 5) for x in j0],
                                                            'choisi': [round(x, 5) for x in j1]},
                              'gains_forme_ecart_sets': gains, 'z_forme': round(m_ / se, 1) if se > 0 else None,
                              'grille_jugement_forme': {f'{sc}': round(moy(ij, sc, 0), 5) for sc in GRILLE_C},
                              'retenu': bool(ok), 'a_surveiller': bool(ok and choisi == GRILLE_C[-1])}
        if ok:
            res['retenus'][c] = choisi
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({c: (v['sigma_c_choisi'], v['gains_forme_ecart_sets'], v['retenu']) for c, v in res['circuits'].items()}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
