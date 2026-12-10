#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_clubs_838.py — paquet 838 (09/12/2026, Lucas : « Est-ce que l'on peut faire une étude pour analyser si
toutes ces choses améliorent l'algo avant-match mais aussi en live ? »). « Ces choses » = ce que la page basket montre
depuis les paquets 835 et 836 : face-à-face, bilan des matchs serrés, remontées et avances perdues, profil par
quart-temps, quand le club mène / est mené. Étude privée : aucune cote, rien n'est branché (basket/previsions.py n'est
pas touché).

DÉJÀ JUGÉ AILLEURS (pas refait ici) : séries et forme récente (etude_contexte.py, paquet 784 : rien de retenu) ;
le % en direct lui-même (etude_direct.py, paquet 786 : non retenu, calibration).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Données : feuilles EuroLeague (E) et EuroCup (U) du dossier brut ; score à la fin de chaque quart-temps gardé
    seulement si la fin du match colle au résultat officiel. E et U TOUJOURS séparées. Apprentissage 2008-09 →
    2019-20, jugement UNE SEULE FOIS sur 2020-21 → 2025-26 ; 2026-27 (en cours) jamais jugée.
  « Ce que l'algo annonce » : avant le match = % de production (possessions, paquet 747, pente 1,2), écart attendu du
    même modèle ; en direct = p_direct de etude_direct.py avec ses (σ, β) déjà appris sur 2008-2019 (lus dans
    etude_direct.json), à la fin des 1er, 2e et 3e quart-temps. Tout est calculé avec les seuls matchs d'avant.
  Mesures d'un club, au jour du match, sur ses matchs de la même compétition de la saison en cours et des deux
    précédentes, rétrécies (n + 10 au dénominateur, n + 5 pour le face-à-face), toujours « au-delà de l'attendu » :
    serres    Σ (gagné − % avant-match) sur ses matchs finis à ≤ 5 points ou en prolongation ;
    resil     Σ (gagné − % en direct) sur les fins de quart-temps où il était MENÉ ;
    ferm      Σ (gagné − % en direct) sur les fins de quart-temps où il MENAIT ;
    profil[j] Σ (écart du quart-temps j − écart attendu / 4), vu du club, pour j = 1 … 4 (points).
    Face-à-face (toutes saisons d'avant, 10 dernières rencontres de la compétition entre les deux clubs) :
    ff_bilan  (victoires − défaites) / (n + 5) ; ff_residu Σ (écart réel − écart attendu) / (n + 5) / 10.
  AVANT-MATCH, un coefficient b par famille, % corrigé = sigmoïde(logit(% production) + b·x), x vu du club à domicile :
    ff_bilan, ff_residu, serres (x = dom − ext), caractere (x = (resil + ferm)/2 dom − ext).
  EN DIRECT (fins des quarts 1, 2, 3), % corrigé = sigmoïde(logit(% en direct) + b·x) :
    profil_quarts x = Σ sur les quarts restants (profil dom − profil ext) / 10 ;
    remontee      x = ferm(dom) − resil(ext) si le domicile mène, resil(dom) − ferm(ext) s'il est mené, 0 à égalité.
  b appris par vraisemblance sur l'apprentissage, compétition par compétition.
  RETENU seulement si, dans la compétition : ≥ 1 000 matchs jugés ; gain de log loss ≥ 0,001 ; gain > 3 erreurs types
    (différences par MATCH : les 3 instantanés d'un même match ne sont pas indépendants) ; b réappris sur la période
    jugée du même signe. 6 familles × 2 compétitions = 12 jugements. Cette période a déjà servi à d'autres études :
    d'où les 3 erreurs types.
  Rien n'est intégré par cette étude.

Usage : python basket/etude_clubs_838.py [dossier brut] [sortie json]
"""
import collections
import glob
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP        # noqa: E402
from etude_direct import p_direct     # noqa: E402

COMMUN_EQUIPE = (24, 0.5, 5, 0.02, 1.2)
APPRENDRE, JUGER = (2008, 2019), (2020, 2025)
SEUIL_N, SEUIL_GAIN, SEUIL_ET = 1000, 0.001, 3.0
K, K_FF, FF_DERNIERS, SAISONS = 10.0, 5.0, 10, 3
AVANT = ('ff_bilan', 'ff_residu', 'serres', 'caractere')
DIRECT = ('profil_quarts', 'remontee')
QS = ('Quarter1', 'Quarter2', 'Quarter3', 'Quarter4')


def quarts(fe, pd, pe):
    """Scores cumulés (dom, ext) à la fin des 4 quarts réglementaires, ou None."""
    eq = (fe or {}).get('EndOfQuarter') or []
    if len(eq) != 2:
        return None
    try:
        fin = [max(int(x.get(k) or 0) for k in x if k.startswith('Quarter') or k.startswith('Extra')) for x in eq]
        a, b = eq
        if fin == [pe, pd]:
            a, b = b, a
        elif fin != [pd, pe]:
            return None
        sa, sb = [int(a[q]) for q in QS], [int(b[q]) for q in QS]
    except (KeyError, TypeError, ValueError):
        return None
    if sa[3] != sb[3] and (sa[3], sb[3]) != (pd, pe):
        return None
    return sa, sb


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-z))


class Club:
    def __init__(self):
        self.ev = []        # (saison, sorte, valeur) ; sorte ∈ serres, resil, ferm, q1..q4

    def mesures(self, saison):
        s, n = collections.defaultdict(float), collections.defaultdict(int)
        for sa, so, v in reversed(self.ev):
            if sa <= saison - SAISONS:
                break
            s[so] += v
            n[so] += 1
        return {so: s[so] / (n[so] + K) for so in ('serres', 'resil', 'ferm', 'q1', 'q2', 'q3', 'q4')}


def lignes(dossier):
    sig = json.load(open(os.path.join(ICI, 'etude_direct.json'), encoding='utf-8'))['competitions']
    SB = {c: (sig[c]['sigma'], sig[c]['beta']) for c in ('E', 'U')}
    M = EP.charger(dossier)
    R = EP.possessions_simulees(M, *COMMUN_EQUIPE[:4])
    feuilles = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for k, fe in (d.get('feuilles') or {}).items():
            feuilles[(d['saison'], int(k))] = fe
    clubs = collections.defaultdict(Club)
    ff = collections.defaultdict(list)          # (comp, a, b) trié → [(dom, gagnant, résidu vu du dom)]
    rows = []
    for m, r in zip(M, R):
        if r is None:
            continue
        c, S, h, a = m['comp'], m['saison'], m['dom'], m['ext']
        p0, e0 = EP.pente(r[0], COMMUN_EQUIPE[4]), r[1]
        y = 1 if m['pd'] > m['pe'] else 0
        q = quarts(feuilles.get((c + str(S), m['num'])), m['pd'], m['pe'])
        H, A = clubs[(c, h)], clubs[(c, a)]
        cle = (c,) + tuple(sorted((h, a)))
        L = ff[cle][-FF_DERNIERS:]
        n = len(L)
        fb = sum((1 if g == h else -1) for _, g, _ in L) / (n + K_FF)
        fr = sum((v if dd == h else -v) for dd, _, v in L) / (n + K_FF) / 10
        if APPRENDRE[0] <= S <= JUGER[1]:
            mh, ma = H.mesures(S), A.mesures(S)
            row = {'c': c, 's': S, 'p': p0, 'y': y, 'ff_bilan': fb, 'ff_residu': fr,
                   'serres': mh['serres'] - ma['serres'],
                   'caractere': (mh['resil'] + mh['ferm']) / 2 - (ma['resil'] + ma['ferm']) / 2, 'live': []}
            if q:
                sa, sb = q
                for i in range(3):
                    cc = sa[i] - sb[i]
                    pl = p_direct(p0, cc, (i + 1) / 4, *SB[c])
                    prof = sum(mh[f'q{j + 1}'] - ma[f'q{j + 1}'] for j in range(i + 1, 4)) / 10
                    rem = (mh['ferm'] - ma['resil']) if cc > 0 else (mh['resil'] - ma['ferm']) if cc < 0 else 0.0
                    row['live'].append({'pl': pl, 'profil_quarts': prof, 'remontee': rem})
            rows.append(row)
        # mises à jour (après le match)
        ecart = m['pd'] - m['pe']
        prol = bool(q) and q[0][3] == q[1][3]
        if abs(ecart) <= 5 or prol:
            H.ev.append((S, 'serres', y - p0))
            A.ev.append((S, 'serres', (1 - y) - (1 - p0)))
        if q:
            sa, sb = q
            prec = (0, 0)
            for j in range(4):
                dq = (sa[j] - prec[0]) - (sb[j] - prec[1])
                H.ev.append((S, f'q{j + 1}', dq - e0 / 4))
                A.ev.append((S, f'q{j + 1}', -dq + e0 / 4))
                prec = (sa[j], sb[j])
            for i in range(3):
                cc = sa[i] - sb[i]
                if cc == 0:
                    continue
                pl = p_direct(p0, cc, (i + 1) / 4, *SB[c])
                if cc > 0:
                    H.ev.append((S, 'ferm', y - pl))
                    A.ev.append((S, 'resil', (1 - y) - (1 - pl)))
                else:
                    H.ev.append((S, 'resil', y - pl))
                    A.ev.append((S, 'ferm', (1 - y) - (1 - pl)))
        ff[cle].append((h, h if y else a, ecart - e0))
    return rows


def _ll(p, y):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -math.log(p if y else 1 - p)


def instants(R, live):
    """[(id du match, base, x-dict, y)]."""
    out = []
    for i, r in enumerate(R):
        if live:
            for s in r['live']:
                out.append((i, s['pl'], s, r['y']))
        else:
            out.append((i, r['p'], r, r['y']))
    return out


def apprendre(I, x):
    b = 0.0
    for _ in range(50):
        g = h = 0.0
        for _, base, X, y in I:
            pr = _sg(_lg(base) + b * X[x])
            g += (y - pr) * X[x]
            h += pr * (1 - pr) * X[x] ** 2
        if h <= 0:
            break
        pas = g / (h + 1e-9)
        b += pas
        if abs(pas) < 1e-9:
            break
    return b


def gain(I, x, b):
    par = collections.defaultdict(float)
    for i, base, X, y in I:
        par[i] += _ll(base, y) - _ll(_sg(_lg(base) + b * X[x]), y)
    v = list(par.values())
    n, ni = len(v), len(I)
    if n < 2:
        return 0.0, 0.0, n
    m = sum(v) / n
    sd = math.sqrt(sum((t - m) ** 2 for t in v) / (n - 1))
    f = n / ni                                     # gain par instantané
    return m * f, sd / math.sqrt(n) * f, n


def juger(rows):
    out = {}
    for c in ('E', 'U'):
        A = [r for r in rows if r['c'] == c and APPRENDRE[0] <= r['s'] <= APPRENDRE[1]]
        J = [r for r in rows if r['c'] == c and JUGER[0] <= r['s'] <= JUGER[1]]
        bloc = {'matchs': {'appris': len(A), 'juges': len(J), 'juges_avec_quarts': sum(1 for r in J if r['live'])}}
        for moment, live, X in (('avant_match', False, AVANT), ('direct', True, DIRECT)):
            IA, IJ = instants(A, live), instants(J, live)
            bloc[moment] = {'log_loss_juge': round(sum(_ll(b, y) for _, b, _, y in IJ) / max(1, len(IJ)), 4)}
            for x in X:
                b1, b2 = apprendre(IA, x), apprendre(IJ, x)
                g, se, n = gain(IJ, x, b1)
                bloc[moment][x] = {'b_appris': round(b1, 3), 'b_juge': round(b2, 3), 'gain_log_loss_juge': round(g, 5),
                                   'erreur_type': round(se, 5), 'matchs': n,
                                   'retenu': bool(n >= SEUIL_N and g >= SEUIL_GAIN and g > SEUIL_ET * se and b1 * b2 > 0)}
        out[c] = bloc
    return out


def main():
    dossier = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, 'brut')
    sortie = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ICI, 'etude_clubs_838.json')
    res = {'regle': ("par compétition et par famille : b appris 2008-09 → 2019-20 ; retenu si −0,001 de log loss et plus "
                     "de 3 erreurs types (par match) sur ≥ 1 000 matchs 2020-21 → 2025-26, b de même signe"),
           'deja_juge': {'series_forme': 'etude_contexte.json (784, rien de retenu)',
                         'pct_en_direct': 'etude_direct.json (786, non retenu)'},
           'competitions': juger(lignes(dossier))}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
