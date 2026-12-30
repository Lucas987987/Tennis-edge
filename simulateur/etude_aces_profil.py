#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_aces_profil.py — paquet 1214 (30/12/2026, Lucas : « lance tout »). Les JOURS À ACES (1199) selon le PROFIL DES
SERVEURS : un jour de court rapide pèse-t-il plus quand deux gros serveurs s'affrontent ?

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs, loi des aces, découpage, questions et jugement : ceux de 1199 (mêmes calculs, mêmes fichiers intermédiaires).
Profil du match : taux d'aces attendu des deux serveurs réunis (1re balle × taux d'aces sur 1re balle, somme des deux),
classé en tiers (bas, moyen, haut) aux seuils de l'apprentissage, par circuit.
Tenant : le site après 1199 (κ et σ de 1199 pour WTA et Challenger ; rien en ATP). Candidat : κ du tenant, σ propre à
chaque tiers, choisi sur l'apprentissage dans la grille 0 → 0,50 (pas de 0,05).
JUGEMENT 1 (2023 → juin 2026), par circuit : RETENU-1 si gain de log loss par question ≥ 0,002 ET z > 2 (grappes de
match) ET pire tranche pas pire que celle du tenant de plus d'un point. Retenu : la simulation reçoit σ selon le tiers du
match. JUGEMENT 2 avec celui de 1199 (01/01 → 31/03/2027).
Sortie : simulateur/rapport_aces_profil.json.
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import pickle
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_aces_jour as A  # noqa: E402
import etude_sigma_archive as ESA  # noqa: E402

PAQUET = 1214
SORTIE = os.path.join(ICI, 'rapport_aces_profil.json')


def taux(e):
    _, c, cG, cP, *_ = e
    return cG['f'] * cG['a'] + cP['f'] * cP['a']


def questions(E, R, idx, kap, sig_de, P0):
    """Comme A._questions, mais σ par match : sig_de(i)."""
    L0, L1, A0, A1, H, G = [], [], [], [], [], []
    Ns = np.arange(1, A.N_MAX + 1)
    for i in idx:
        W, Lm = R[i]
        p0 = P0[i]
        m = (p0 >= 0.05) & (p0 <= 0.95)
        if not m.any():
            continue
        p1 = A.probas(W, Lm, kap, sig_de(i))[m]
        q0 = A.probas(W, Lm, *TEN[i])[m]
        h = (E[i][6] >= Ns[m]).astype(float)
        L0.append(-(h * np.log(q0) + (1 - h) * np.log(1 - q0)))
        L1.append(-(h * np.log(p1) + (1 - h) * np.log(1 - p1)))
        A0.append(q0), A1.append(p1), H.append(h), G.append(np.full(len(h), i))
    c = lambda L: np.concatenate(L) if L else np.array([])  # noqa: E731
    return c(L0), c(L1), c(A0), c(A1), c(H), c(G)


TEN = {}


def main(argv):
    cache, parts = argv[1], argv[2]
    E = [e for e in pickle.load(gzip.open(cache, 'rb')) if e[6] is not None]
    R = []
    for f in sorted(glob.glob(os.path.join(parts, 'part_*.pkl'))):
        R += pickle.load(open(f, 'rb'))
    assert len(R) == len(E), (len(R), len(E))
    R = [A.compresser(W, Lm) for W, Lm in R]
    X99 = json.load(open(A.SORTIE, encoding='utf-8'))
    ret = X99.get('retenus') or {}
    P0 = {i: A.probas(R[i][0], R[i][1], 1.0, 0.0) for i in range(len(E))}     # pour choisir les questions (comme 1199)
    coupure = ESA.COUPURE.isoformat()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'circuits': {}, 'retenus': {}}
    for c in ('ATP', 'WTA', 'CH'):
        kap, sig0 = (ret[c]['kappa'], ret[c]['sigma_f']) if c in ret else (1.0, 0.0)
        ia = [i for i, e in enumerate(E) if e[1] == c and e[0] < coupure]
        ij = [i for i, e in enumerate(E) if e[1] == c and e[0] >= coupure]
        for i in ia + ij:
            TEN[i] = (kap, sig0)
        ta = sorted(taux(E[i]) for i in ia)
        s1, s2 = ta[len(ta) // 3], ta[2 * len(ta) // 3]
        tiers = lambda i: 0 if taux(E[i]) < s1 else (1 if taux(E[i]) < s2 else 2)  # noqa: E731
        choix = []
        for t in range(3):
            it = [i for i in ia if tiers(i) == t]
            best = min(A.SIG_F, key=lambda sg: float(A._questions(E, R, it, kap, sg, P0)[1].mean()))
            choix.append(best)
        l0, l1, a0, a1, h, g = questions(E, R, ij, kap, lambda i: choix[tiers(i)], P0)
        d = l0 - l1
        par = {}
        for x, gi in zip(d, g):
            par[gi] = par.get(gi, 0.0) + x
        sm = np.array(list(par.values()))
        gain = float(d.mean())
        se = float(np.sqrt(len(sm) * np.var(sm, ddof=1)) / len(d))
        v = {'kappa': kap, 'sigma_tenant': sig0, 'seuils_tiers': [round(s1, 5), round(s2, 5)], 'sigma_par_tiers': choix,
             'questions': int(len(d)), 'gain': round(gain, 5), 'z': round(gain / se, 1) if se > 0 else 0.0,
             'pire_tranche_tenant': A.pire_tranche(a0, h), 'pire_tranche_candidat': A.pire_tranche(a1, h)}
        v['retenu'] = bool(gain >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1)
        res['circuits'][c] = v
        if v['retenu']:
            res['retenus'][c] = {'kappa': kap, 'seuils': v['seuils_tiers'], 'sigma': choix}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({c: (v['sigma_par_tiers'], v['gain'], v['z'], v['retenu']) for c, v in res['circuits'].items()}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
