#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_tables_dd_nba.py — paquet 918 (13/12/2026, Lucas : « fais tout »). Deux réparations des joueurs NBA v2
(913), sur les mêmes données et le même découpage. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Centres : ceux du site (joueurs v2, coefficients figés du paquet 913). Découpage de 913 : apprendre sur 2016-17 →
2019-20 et 2021-22 → 2022-23 ; JUGER UNE SEULE FOIS sur 2023-24 → 2025-26 ; erreur type match par match.

A. TABLES « AU MOINS N » LARGES. Constat 913 : les tables de points + rebonds + passes, points + rebonds, points + passes
   et tirs tentés échouent sur leurs plus gros centres : la table s'arrête au 99,9e centile des valeurs apprises, et
   toute question au-delà reçoit 0 %. Une seule idée : la même loi empirique (20 tranches du centre), mais une table
   qui va jusqu'à la plus grande valeur apprise (150 au plus). Questions jugées comme 913 (centre arrondi ± 6 pour les
   combinaisons, les minutes et les points ; ± 3 sinon). Statistiques concernées : toutes celles dont la table 913
   n'est pas calibrée (tirs tentés, contres) et les cinq combinaisons. AFFICHÉE si calibrée (tranches de 10 % d'au
   moins 200 questions à 3 points au plus).

B. DOUBLE-DOUBLE (et triple-double). Constat 913 : la régression logistique sur les centres surestime les gros
   favoris (80-100 %). Une seule idée : partir des tables « au moins 10 » de chaque catégorie (points, rebonds,
   passes, interceptions, contres ; tables v2 calibrées, sinon table large de A) : q_k = P(catégorie k ≥ 10) ; si les
   cinq étaient indépendantes, P(au moins 2 sur 5) (au moins 3 pour le triple-double) se calcule exactement ; puis
   p = logistique(a × logit(p indépendance) + b), a et b appris sur l'apprentissage. Témoin : la part du joueur cette
   saison avant le match, lissée vers la ligue (comme 913). AFFICHÉ si, sur la période jugée : ≥ 1 000 cas, calibré
   (tranches de 10 % d'au moins 200 cas à 3 points au plus) ET log loss plus bas que le témoin de plus de 3 erreurs
   types.
C. (ajouté APRÈS avoir vu A et B, écrit avant de calculer C) — A et B ont échoué pour la même cause, lisible dans la
   tranche fautive : au-delà du centre de la dernière tranche (≈ 39 points + rebonds + passes, alors que les meilleurs
   joueurs sont attendus à 50 et plus), la table relit la dernière ligne telle quelle, comme si le joueur valait 39.
   Une seule idée : au-delà du dernier centre, la dernière ligne est DÉCALÉE de l'écart (P(≥ N) = ligne(N − (centre −
   dernier centre)), interpolée entre deux entiers) ; en deçà, rien ne change. Appliquée aux tables de A (et aux tables
   v2 du 913 pour le double-double). Comme 2023-24 → 2025-26 a déjà servi à juger A et B, C est jugé UNE SEULE FOIS sur
   2026-27 (en cours, jamais jugée nulle part). Mêmes critères : table AFFICHÉE si calibrée ; double-double et
   triple-double par les tables décalées (même méthode que B, a et b appris sur l'apprentissage) AFFICHÉS si calibrés et
   meilleurs que le témoin de plus de 3 erreurs types — avec au moins 1 000 cas (sinon : non jugeable, rien ne change).

Sortie : basket/nba/etude_tables_dd_nba.json.

Usage : python basket/nba/etude_tables_dd_nba.py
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

PAQUET = 918
SORTIE = os.path.join(ICI, 'etude_tables_dd_nba.json')
NMAX = 150
LARGES_COMBOS = True


def table_large(centre, y, tranches=20, nmax=NMAX):
    """Comme etude_nba.apprendre_table, sans plafond au 99,9e centile : jusqu'à la plus grande valeur apprise."""
    ordre = np.argsort(centre, kind='stable')
    hauteur = int(min(nmax, max(1, np.max(y))))
    moy, parts = [], []
    for bloc in np.array_split(ordre, tranches):
        if not len(bloc):
            continue
        c = float(centre[bloc].mean())
        p = [float((y[bloc] >= n).mean()) for n in range(1, hauteur + 1)]
        if moy and c <= moy[-1] + 1e-9:
            continue
        moy.append(c)
        parts.append(p)
    return {'centres': [round(c, 3) for c in moy], 'au_moins': [[round(v, 4) for v in p] for p in parts]}


def proba_decalee(T, centre, N):
    """C : comme etude_nba.proba_au_moins, mais au-delà du dernier centre, la dernière ligne décalée de l'écart."""
    centre = np.asarray(centre, dtype=float)
    N = np.asarray(N, dtype=float)
    base = E.proba_au_moins(T, centre, np.ceil(N).astype(int))
    c_der = T['centres'][-1]
    A = np.array(T['au_moins'][-1])
    haut = centre > c_der
    if not haut.any():
        return base
    x = N[haut] - (centre[haut] - c_der)                       # seuil équivalent sur la dernière ligne
    S = lambda t: np.where(t <= 0, 1.0, np.where(t > len(A), 0.0, A[np.clip(t, 1, len(A)).astype(int) - 1]))  # noqa: E731
    lo = np.ceil(x - 1)                                         # P(≥ x) entre P(≥ ceil) et P(≥ ceil − 1)
    f = np.clip(np.ceil(x) - x, 0, 1)
    out = base.copy()
    out[haut] = S(np.ceil(x)) * (1 - f) + S(lo) * f
    return np.where(N <= 0, 1.0, out)


def juger_decalee(T, centre, y, large):
    k = 6 if large else 3
    ps, ys = [], []
    b = np.round(centre).astype(int)
    for d in range(-k, k + 1):
        N = b + d
        ok = N >= 1
        ps.append(proba_decalee(T, centre[ok], N[ok]))
        ys.append((y[ok] >= N[ok]).astype(float))
    p, yy = np.concatenate(ps), np.concatenate(ys)
    cal, ok, pire = E.calibration(p, yy)
    return {'questions': int(len(p)), 'calibree': ok, 'pire_ecart_tranche_pts': pire, 'calibration': cal}


def au_moins_k(q, k):
    """P(au moins k succès) pour des événements indépendants de probabilités q (n × 5)."""
    n, m = q.shape
    D = np.zeros((n, m + 1))
    D[:, 0] = 1.0
    for j in range(m):
        qj = q[:, j][:, None]
        D[:, 1:] = D[:, 1:] * (1 - qj) + D[:, :-1] * qj
        D[:, 0] = D[:, 0] * (1 - q[:, j])
    return D[:, k:].sum(axis=1)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    F = W.passe_v2(M, P, mu)
    Z = W.matrices(C, F, cand)
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        V2 = json.load(f)
    v2 = W.predire(Z, V2['coefficients'])
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, W.APPRENDRE) & Z['ok']
    jg = np.isin(sa, W.JUGER) & Z['ok']
    journal(f'{len(y)} cas, centres v2 en {time.time() - t0:.0f} s')
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Usage :')[0].rstrip(), 'tables': {}, 'doubles': {}}
    # A. tables larges
    cibles = {s: ([s], s in E.LARGES) for s, b in V2['stats'].items() if not b['table_jugee']['calibree']}
    for k, b in V2['combinaisons'].items():
        cibles[k] = (b['parts'], True)
    tables_ok = {}
    for k, (parts, large) in cibles.items():
        ix = [W.IX[p] for p in parts]
        c, yy = v2[:, ix].sum(axis=1), y[:, ix].sum(axis=1)
        T = table_large(c[app], yy[app])
        tj = E.juger_table(T, c[jg], yy[jg], large)
        res['tables'][k] = {'parts': parts, 'table': T, 'table_jugee': tj, 'affichee': bool(tj['calibree'])}
        if tj['calibree']:
            tables_ok[k] = T
        journal(f"table {k:14s} {'CALIBRÉE' if tj['calibree'] else 'non'} (pire tranche {tj['pire_ecart_tranche_pts']} pts, "
                f"{tj['questions']} questions)")
    # B. double-double / triple-double par les tables « au moins 10 »
    Q = np.zeros((len(y), len(W.CAT_DD)))
    sources = {}
    for j, cat in enumerate(W.CAT_DD):
        b = V2['stats'][cat]
        T = b['table'] if b['table_jugee']['calibree'] else tables_ok.get(cat) or b['table']
        sources[cat] = 'v2' if b['table_jugee']['calibree'] else ('large_918' if cat in tables_ok else 'v2_non_calibree')
        Q[:, j] = E.proba_au_moins(T, v2[:, W.IX[cat]], np.full(len(y), 10))
    res['doubles_sources'] = sources
    c10 = sum((y[:, W.IX[k]] >= 10).astype(int) for k in W.CAT_DD)
    for quoi, seuil in (('dd', 2), ('td', 3)):
        yy = (c10 >= seuil).astype(float)
        pi = au_moins_k(Q, seuil)
        X = np.column_stack([logit(pi), np.ones(len(y))])
        w = W.regression_logistique(X[app], yy[app])
        p = E.sig(X @ w)
        base = float(yy[app].mean())
        tm = W.temoin_dd(Z, quoi, base)
        d = E.log_loss(tm[jg], yy[jg]) - E.log_loss(p[jg], yy[jg])
        g, e, z = E.gain_grappes(d, C['match'][jg])
        jm, jt = W.juge_proba(p[jg], yy[jg], C['match'][jg]), W.juge_proba(tm[jg], yy[jg], C['match'][jg])
        ji = W.juge_proba(pi[jg], yy[jg], C['match'][jg])
        b = {'a_b': [round(float(v), 6) for v in w], 'juge_modele': jm, 'juge_temoin': jt, 'info_independance_seule': ji,
             'gain_log_loss': round(g, 6), 'z': round(z, 1),
             'affiche': bool(jm['n'] >= W.MIN_CAS and jm['calibre'] and z > W.SEUIL_Z)}
        res['doubles'][quoi] = b
        journal(f"{quoi} : log loss témoin {jt['log_loss']} → {jm['log_loss']} (z {b['z']}) · calibré {jm['calibre']} "
                f"({jm['pire_ecart_tranche_pts']}) · {'AFFICHÉ' if b['affiche'] else '—'}")
    # C. tables décalées, jugées sur 2026-27 seulement
    enc = (sa == W.EN_COURS) & Z['ok']
    res['c'] = {'cas_2026_27': int(enc.sum()), 'tables': {}, 'doubles': {}}
    for k, (parts, large) in list(cibles.items()) + [(s, ([s], s in E.LARGES)) for s in W.CAT_DD]:
        if k in res['c']['tables']:
            continue
        ix = [W.IX[p] for p in parts]
        c, yy = v2[:, ix].sum(axis=1), y[:, ix].sum(axis=1)
        T = res['tables'][k]['table'] if k in res['tables'] else V2['stats'][k]['table']
        tj = juger_decalee(T, c[enc], yy[enc], large)
        res['c']['tables'][k] = {'table_jugee_2026_27': tj, 'affichee': bool(tj['calibree'] and enc.sum() >= W.MIN_CAS),
                                 'source': 'large_918' if k in res['tables'] else 'v2_913'}
        journal(f"C table {k:14s} {'CALIBRÉE' if tj['calibree'] else 'non'} (pire {tj['pire_ecart_tranche_pts']} pts, {tj['questions']} q.)")
    Qd = np.zeros((len(y), len(W.CAT_DD)))
    for j, cat in enumerate(W.CAT_DD):
        T = res['tables'][cat]['table'] if cat in res['tables'] else V2['stats'][cat]['table']
        Qd[:, j] = proba_decalee(T, v2[:, W.IX[cat]], np.full(len(y), 10.0))
    for quoi, seuil in (('dd', 2), ('td', 3)):
        yy = (c10 >= seuil).astype(float)
        X = np.column_stack([logit(au_moins_k(Qd, seuil)), np.ones(len(y))])
        w = W.regression_logistique(X[app], yy[app])
        p = E.sig(X @ w)
        tm = W.temoin_dd(Z, quoi, float(yy[app].mean()))
        d = E.log_loss(tm[enc], yy[enc]) - E.log_loss(p[enc], yy[enc])
        g, e, z = E.gain_grappes(d, C['match'][enc])
        jm, jt = W.juge_proba(p[enc], yy[enc], C['match'][enc]), W.juge_proba(tm[enc], yy[enc], C['match'][enc])
        b = {'a_b': [round(float(v), 6) for v in w], 'juge_2026_27': jm, 'temoin_2026_27': jt, 'gain_log_loss': round(g, 6),
             'z': round(z, 3), 'affiche': bool(jm['n'] >= W.MIN_CAS and jm['calibre'] and z > W.SEUIL_Z)}
        res['c']['doubles'][quoi] = b
        journal(f"C {quoi} : log loss témoin {jt['log_loss']} → {jm['log_loss']} (z {b['z']}) · calibré {jm['calibre']} "
                f"({jm['pire_ecart_tranche_pts']}) · {'AFFICHÉ' if b['affiche'] else '—'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{SORTIE} : {os.path.getsize(SORTIE) // 1024} Ko, {res["temps_s"]} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
