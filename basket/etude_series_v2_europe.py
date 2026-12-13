#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_series_v2_europe.py — paquet 921 (13/12/2026, Lucas : « fais tout » — rétablir les séries pour les
statistiques passées en v2). Étude privée, aucune cote.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
La méthode de l'étude 791 (basket/etude_series.py), inchangée, appliquée au % « au moins N » que la page pose
maintenant pour les statistiques passées en v2 (916) : centre v2 et table v2 de la compétition. Seules les (compétition,
statistique) v2 qui ont une table (l'évaluation n'en a pas) sont concernées. EuroLeague et EuroCup TOUJOURS À PART.
  Série : x_L = (k_L − n_L × p) / L sur les L derniers matchs JOUÉS du joueur dans la compétition (saison en cours et
  précédente), tous d'avant le match ; p = % de la table v2, ramené entre 0,5 % et 99,5 %.
  Candidat : logit(p corrigé) = logit(p) + Σ a_L × x_L, sans constante ; trois variantes (L = 5 ; L = 10 ; les deux).
  Questions : N entier autour du centre arrondi, −6 à +6 pour points et minutes, −3 à +3 sinon, N ≥ 1.
  Découpage (791) : variante choisie avec des coefficients appris sur 2010-11 → 2014-15 et mesurés sur 2015-16 →
  2019-20 ; coefficients réappris sur 2010-11 → 2019-20 ; JUGÉS UNE SEULE FOIS sur 2020-21 + 2021-22 → 2025-26.
  RETENU si : (1) ≥ 1 000 lignes ; (2) gain de log loss > 3 erreurs types (la plus grande, par match et par joueur) ;
  (3) gain positif sur la validation ; (4) le % corrigé reste calibré (tranches de 10 % d'au moins 200 questions à
  3 points au plus), dans la compétition. Retenu : la page corrige le % v2 avant le match (jamais en direct).
  À savoir : la table v2 a été apprise sur 2010-11 → 2019-20, comme les coefficients ; le jugement est hors de cette
  période.
Sortie : basket/etude_series_v2_europe.json.
"""
import collections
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
import etude_nba as EN  # noqa: E402

PAQUET = 921
SORTIE = os.path.join(ICI, 'etude_series_v2_europe.json')
CHOIX_APP, CHOIX_VAL, APPRENDRE, JUGER = (2010, 2014), (2015, 2019), (2010, 2019), (2020, 2025)
VARIANTES = {'V5': (0,), 'V10': (1,), 'V5+10': (0, 1)}


def historiques(M):
    """{(indice, pid): [vecteurs des matchs précédents dans la compétition, saison en cours et précédente, 10 au plus]}."""
    H = collections.defaultdict(list)
    out = {}
    for i, m in enumerate(M):
        for code in (m['dom'], m['ext']):
            for pid, v, _ in m['joueurs'].get(code) or []:
                L = [x for s, x in H[(m['comp'], pid)] if s >= m['saison'] - 1][-10:]
                out[(i, pid)] = L
        if not m.get('futur'):
            for code in (m['dom'], m['ext']):
                for pid, v, _ in m['joueurs'].get(code) or []:
                    H[(m['comp'], pid)].append((m['saison'], np.asarray(v, dtype=float)))
                    H[(m['comp'], pid)] = H[(m['comp'], pid)][-12:]
    return out


def matrice_hist(hist, s):
    """(lignes × 10) des valeurs de la statistique s sur ses 10 derniers matchs (le plus récent à droite), NaN si absent."""
    Hm = np.full((len(hist), 10), np.nan)
    for r, h in enumerate(hist):
        if h:
            v = [x[s] for x in h[-10:]]
            Hm[r, 10 - len(v):] = v
    return Hm


def questions(T, c, y, Hm, large, match, joueur):
    """Tableaux des questions : p (table), y (atteint ?), [x5, x10], grappes."""
    k = 6 if large else 3
    P, Y, X, G1, G2 = [], [], [], [], []
    base = np.round(c).astype(int)
    for d in range(-k, k + 1):
        N = base + d
        ok = N >= 1
        p = np.clip(EN.proba_au_moins(T, c[ok], N[ok]), 0.005, 0.995)
        H = Hm[ok]
        cols = []
        for L in (5, 10):
            h = H[:, -L:]
            n_ = np.sum(~np.isnan(h), axis=1)
            kk = np.sum(np.nan_to_num(h, nan=-1e9) >= N[ok][:, None], axis=1)
            cols.append((kk - n_ * p) / L)
        P.append(p)
        Y.append((y[ok] >= N[ok]).astype(float))
        X.append(np.column_stack(cols))
        G1.append(match[ok])
        G2.append(joueur[ok])
    return np.concatenate(P), np.concatenate(Y), np.vstack(X), np.concatenate(G1), np.concatenate(G2)


def apprendre(lo, X, y, iters=30):
    a = np.zeros(X.shape[1])
    for _ in range(iters):
        p = EN.sig(lo + X @ a)
        g = X.T @ (y - p)
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(X.shape[1])
        pas = np.linalg.solve(H, g)
        a += pas
        if np.abs(pas).max() < 1e-9:
            break
    return a


def ll(p, y):
    return EN.log_loss(np.clip(p, 0.005, 0.995), y)


def etude(brut=XV.BRUT, journal=print):
    t0 = time.time()
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    with open(os.path.join(ICI, 'etude_joueurs_v2_europe.json'), encoding='utf-8') as f:
        V2 = json.load(f)
    M = EJ.charger_joueurs(brut)
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    TEN = XV.tenants(M, regle_j)
    F = XV.passe(M, R, XV.titulaires(brut))
    HI = historiques(M)
    journal(f'données prêtes ({time.time() - t0:.0f} s)')
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'stats': {}, 'retenus': {}}
    for comp, C in V2['competitions'].items():
        cles = sorted(k for k in TEN if M[k[0]]['comp'] == comp)
        Z = XV.matrice(cles, TEN, F)
        v2 = XV.predire(Z, C['coefficients'])
        sa = np.array([M[i]['saison'] for i, _ in cles])
        match = np.array([i for i, _ in cles])
        joueur = np.unique([p for _, p in cles], return_inverse=True)[1]
        hist = [HI.get(k, []) for k in cles]
        for s, b in C['stats'].items():
            if s not in XV.IX:
                continue
            if not b.get('retenu') or not b.get('table') or not (b.get('table_jugee') or {}).get('calibree'):
                continue
            j = XV.IX[s]
            T = b['table']
            Hm = matrice_hist(hist, j)

            def lot(periode):
                ou = (sa >= periode[0]) & (sa <= periode[1]) & Z['ok']
                ix = np.flatnonzero(ou)
                p, y, X, g1, g2 = questions(T, v2[ix, j], Z['y'][ix, j], Hm[ix], s in ('points', 'minutes'), match[ix], joueur[ix])
                return p, y, X, g1, g2, len(ix)
            pa, ya, Xa, _, _, _ = lot(CHOIX_APP)
            pv, yv, Xv, _, _, _ = lot(CHOIX_VAL)
            val = {}
            for nom, cols in VARIANTES.items():
                a = apprendre(np.log(pa / (1 - pa)), Xa[:, cols], ya)
                q = EN.sig(np.log(pv / (1 - pv)) + Xv[:, cols] @ a)
                val[nom] = float(ll(pv, yv).mean() - ll(q, yv).mean())
            choix = max(val, key=lambda k: val[k])
            cols = VARIANTES[choix]
            pA, yA, XA, _, _, _ = lot(APPRENDRE)
            a = apprendre(np.log(pA / (1 - pA)), XA[:, cols], yA)
            pj, yj, Xj, g1, g2, nl = lot(JUGER)
            qj = EN.sig(np.log(pj / (1 - pj)) + Xj[:, cols] @ a)
            d = ll(pj, yj) - ll(qj, yj)
            gm, em, _ = EN.gain_grappes(d, g1)
            _, ej, _ = EN.gain_grappes(d, g2)
            e = max(em, ej)
            cal, okc, pire = EN.calibration(qj, yj)
            coef = [0.0, 0.0]
            for c_, v in zip(cols, a):
                coef[c_] = round(float(v), 4)
            r = {'variante': choix, 'validation': {k: round(v, 6) for k, v in val.items()}, 'coefficients_a5_a10': coef,
                 'juge': {'lignes': nl, 'questions': int(len(yj)), 'gain_log_loss': round(gm, 6), 'erreur_type': round(e, 6),
                          'z': round(gm / e, 2) if e else 0.0, 'calibre': okc, 'pire_ecart_tranche_pts': pire}}
            r['retenu'] = bool(nl >= 1000 and e > 0 and gm > 3 * e and val[choix] > 0 and okc)
            res['stats'].setdefault(comp, {})[s] = r
            if r['retenu']:
                res['retenus'].setdefault(comp, {})[s] = coef
            journal(f"{comp} {s:18s} {choix:6s} gain {gm:+.5f} (z {r['juge']['z']}) · calibré {okc} ({pire}) · {'RETENU' if r['retenu'] else '—'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
