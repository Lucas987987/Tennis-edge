"""786 : LE % DE VICTOIRE ET LE SCORE ATTENDU EN DIRECT (Lucas : « plus de détail sur le match en live »).

RÈGLE ÉCRITE AVANT DE CALCULER (8 décembre 2026)
------------------------------------------------
Données : les feuilles de match EuroLeague (E) et EuroCup (U), score à la fin de chaque quart-temps (EndOfQuarter),
gardées seulement si le score de fin de 4e quart-temps (ou de prolongation) correspond au résultat officiel. Le %
d'avant-match est celui de l'algo en production (possessions, paquet 747, avec la pente 1,2), calculé avec les seuls
matchs d'avant. Chaque compétition est apprise et jugée à part.

Modèle (une seule famille, mouvement brownien de l'écart, standard en basket) : à la fraction t du temps réglementaire
écoulée, avec l'écart courant c (domicile − extérieur),
    P(domicile gagne) = Φ( (c + μ·(1 − t)) / (σ·(1 − t)^β) ),   μ = σ·Φ⁻¹(p avant-match)
ce qui redonne exactement le % publié à t = 0. Deux réglages par compétition (σ, β), appris par vraisemblance sur les
instantanés de fin de 1er, 2e et 3e quart-temps des saisons 2008-09 à 2019-20 (le huis clos 2020-21 est dans le jugé).
Score attendu en direct : score courant + score attendu avant le match × (1 − t). Candidat : rythme mélangé,
(1 − w)·attendu + w·rythme observé, avec w = t·k, k ∈ {0 ; 0,25 ; 0,5 ; 1}, k choisi sur 2008-2020 (écart absolu moyen
du total final).

Jugé une seule fois sur 2020-21 + 2021-22 à 2025-26. RETENU si, dans chaque compétition, sur ≥ 1000 instantanés :
  1. le log loss est meilleur que le % d'avant-match seul ET que l'écart seul (μ = 0), à plus de 3 erreurs types ;
  2. la calibration tient : dans chacune des 10 tranches de % (0-10, …, 90-100), l'écart entre le taux observé et le %
     annoncé reste sous 3 erreurs types ET sous 5 points de %.
Le score attendu « rythme mélangé » n'est retenu que s'il bat le score d'avant-match à plus de 3 erreurs types.
Le % en direct n'est jamais figé ni compté dans le bilan public : seul le % d'avant-match l'est.

Partie descriptive (pas un modèle, rien à juger) : pour chaque compétition, sur 2008-09 à 2025-26, le taux de victoire
de l'équipe qui mène à la fin du 1er, 2e et 3e quart-temps, par tranche d'avance (1-4, 5-9, 10-14, 15-19, 20 et plus).
C'est ce que la page affiche en direct, comme un repère historique.

VERDICT (jugé le 8 décembre 2026) : % en direct NON RETENU dans les deux compétitions. Il bat largement le % d'avant-match
(EuroLeague +0,125 ± 0,006 de log loss, EuroCup +0,151 ± 0,008) et l'écart seul, mais la calibration casse : EuroLeague
tranches 10-20 % (15,1 annoncé, 20,2 observé) et 30-40 % (35,0 contre 42,4, 3,3 erreurs types) ; EuroCup tranche 50-60 %
(55,0 contre 49,3, plus de 5 points). Défaut noté sans relancer : en EuroLeague σ a buté sur le haut de la grille (18).
Score attendu en direct : rythme mélangé (k = 0,25) retenu en EuroCup (−0,078 ± 0,021 point d'erreur sur le total),
pas en EuroLeague (−0,024 ± 0,015) où reste le score courant + score attendu avant le match × temps restant.

Usage : python basket/etude_direct.py [dossier brut] [sortie json]
"""
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402

COMMUN_EQUIPE = (24, 0.5, 5, 0.02, 1.2)       # production (paquet 747)
APPRENDRE = (2008, 2019)
JUGER = (2020, 2025)
SEUIL_N, SEUIL_ET, SEUIL_CALIB = 1000, 3, 0.05
KS = (0.0, 0.25, 0.5, 1.0)
QT = ('Quarter1', 'Quarter2', 'Quarter3')


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def phi_inv(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    lo, hi = -10.0, 10.0
    for _ in range(80):
        m = (lo + hi) / 2
        if phi(m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def p_direct(p0, c, t, sigma, beta):
    """% du domicile en direct (fraction t ∈ [0, 1] du temps réglementaire écoulée, écart courant c)."""
    r = max(1 - t, 1e-3)
    mu = sigma * phi_inv(p0)
    return phi((c + mu * r) / (sigma * r ** beta))


def fins_de_quart(fe, pd, pe):
    """[(c1, c2, c3) écarts domicile − extérieur à la fin des 3 premiers quarts, (d1, d2, d3) totaux], ou None."""
    eq = fe.get('EndOfQuarter') or []
    if len(eq) != 2:
        return None
    try:
        fin = [max(int(x.get(k) or 0) for k in x if k.startswith('Quarter') or k.startswith('Extra')) for x in eq]
    except (TypeError, ValueError):
        return None
    if fin == [pd, pe]:
        a, b = eq
    elif fin == [pe, pd]:
        b, a = eq
    else:
        return None
    try:
        sa = [int(a[q]) for q in QT]
        sb = [int(b[q]) for q in QT]
    except (KeyError, TypeError, ValueError):
        return None
    return sa, sb


def preparer(dossier):
    M = EP.charger(dossier)
    R = EP.possessions_simulees(M, *COMMUN_EQUIPE[:4])
    feuilles = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for k, fe in (d.get('feuilles') or {}).items():
            feuilles[(d['saison'], int(k))] = fe
    X = []                                   # comp, saison, t, c, p0, y, total_courant, total_attendu, total_final
    for m, r in zip(M, R):
        if r is None:
            continue
        fe = feuilles.get((m['comp'] + str(m['saison']), m['num']))
        q = fins_de_quart(fe, m['pd'], m['pe']) if fe else None
        if not q:
            continue
        p0 = EP.pente(r[0], COMMUN_EQUIPE[4])
        y = float(m['pd'] > m['pe'])
        for i, (a, b) in enumerate(zip(*q)):
            X.append((m['comp'], m['saison'], (i + 1) / 4, a - b, p0, y, a + b, r[2], m['pd'] + m['pe']))
    return X


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def predire(L, sigma, beta, mu_nul=False):
    return np.array([p_direct(0.5 if mu_nul else x[4], x[3], x[2], sigma, beta) for x in L])


def apprendre(L):
    y = np.array([x[5] for x in L])
    best = None
    for sigma in np.arange(8.0, 18.01, 0.25):
        for beta in (0.4, 0.45, 0.5, 0.55, 0.6, 0.65):
            v = ll(predire(L, sigma, beta), y).mean()
            if best is None or v < best[0]:
                best = (v, float(sigma), beta)
    return best[1], best[2]


def total_direct(x, k):
    t, cour, att = x[2], x[6], x[7]
    reste_att = att * (1 - t)
    rythme = cour / t * (1 - t)
    w = t * k
    return cour + (1 - w) * reste_att + w * rythme


def calibration(p, y):
    out = []
    for i in range(10):
        msk = (p >= i / 10) & (p < (i + 1) / 10 if i < 9 else p <= 1)
        n = int(msk.sum())
        if n == 0:
            out.append({'tranche': f'{10 * i}-{10 * i + 10}', 'n': 0})
            continue
        pa, ob = float(p[msk].mean()), float(y[msk].mean())
        se = math.sqrt(max(pa * (1 - pa), 1e-4) / n)
        out.append({'tranche': f'{10 * i}-{10 * i + 10}', 'n': n, 'annonce': round(pa, 4), 'observe': round(ob, 4),
                    'ecart_et': round((ob - pa) / se, 2), 'ok': bool(abs(ob - pa) <= SEUIL_ET * se and abs(ob - pa) <= SEUIL_CALIB)})
    return out


AVANCES = ((1, 4), (5, 9), (10, 14), (15, 19), (20, 999))


def historique(X, comp):
    """{quart: [[avance_min, avance_max, n, victoires du meneur], …]} sur toutes les saisons connues jusqu'en 2025-26."""
    out = {}
    for t in (0.25, 0.5, 0.75):
        L = []
        for a, b in AVANCES:
            sel = [x for x in X if x[0] == comp and x[1] <= JUGER[1] and x[2] == t and a <= abs(x[3]) <= b]
            v = sum(1 for x in sel if (x[3] > 0) == (x[5] == 1))
            L.append([a, b, len(sel), v])
        out[str(int(t * 4))] = L
    return out


def gain(a, b):
    d = a - b
    return float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))


def main():
    dossier = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, 'brut')
    sortie = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ICI, 'etude_direct.json')
    X = preparer(dossier)
    res = {'regle': __doc__.split('Usage')[0].strip(), 'competitions': {}}
    for comp in ('E', 'U'):
        A = [x for x in X if x[0] == comp and APPRENDRE[0] <= x[1] <= APPRENDRE[1]]
        J = [x for x in X if x[0] == comp and JUGER[0] <= x[1] <= JUGER[1]]
        sigma, beta = apprendre(A)
        y = np.array([x[5] for x in J])
        p = predire(J, sigma, beta)
        p0 = np.array([x[4] for x in J])
        pc = predire(J, sigma, beta, mu_nul=True)
        g0, e0 = gain(ll(p0, y), ll(p, y))
        gc, ec = gain(ll(pc, y), ll(p, y))
        cal = calibration(p, y)
        par_quart = {}
        for t in (0.25, 0.5, 0.75):
            msk = np.array([x[2] == t for x in J])
            par_quart[str(t)] = {'n': int(msk.sum()), 'll_direct': round(float(ll(p[msk], y[msk]).mean()), 4),
                                 'll_avant': round(float(ll(p0[msk], y[msk]).mean()), 4),
                                 'bons_vainqueurs': round(float(((p[msk] >= 0.5) == (y[msk] == 1)).mean()), 4)}
        # score : k choisi sur la période apprise
        err = {k: np.array([abs(total_direct(x, k) - x[8]) for x in A]).mean() for k in KS}
        k = min(err, key=err.get)
        e_att = np.array([abs(total_direct(x, 0.0) - x[8]) for x in J])
        e_k = np.array([abs(total_direct(x, k) - x[8]) for x in J])
        gs, es = gain(e_att, e_k)
        ok = (len(J) >= SEUIL_N and g0 > SEUIL_ET * e0 and gc > SEUIL_ET * ec and all(c.get('ok', True) for c in cal if c['n']))
        res['competitions'][comp] = {
            'sigma': sigma, 'beta': beta, 'n_appris': len(A), 'n_juge': len(J),
            'gain_ll_sur_avant_match': [round(g0, 4), round(e0, 4)], 'gain_ll_sur_ecart_seul': [round(gc, 4), round(ec, 4)],
            'calibration': cal, 'par_quart': par_quart, 'retenu': bool(ok),
            'score': {'k_appris': k, 'erreur_total_appris': {str(a): round(float(b), 3) for a, b in err.items()},
                      'gain_ecart_absolu': [round(gs, 3), round(es, 3)], 'retenu': bool(k > 0 and gs > SEUIL_ET * es),
                      'erreur_total_juge': round(float(e_k.mean()), 2)}}
        res['competitions'][comp]['historique'] = historique(X, comp)
        print(comp, json.dumps(res['competitions'][comp], ensure_ascii=False)[:1500])
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
