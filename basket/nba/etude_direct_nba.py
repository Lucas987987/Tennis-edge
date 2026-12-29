#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_direct_nba.py — paquet 1179 (29/12/2026, Lucas : « le 5, si on a les données, même si ça prend du temps,
il faut qu'on le fasse »). Le % « au moins N » EN DIRECT pour les joueurs NBA, sur le modèle européen 810
(basket/etude_direct_joueurs_810.py), appris et jugé sur le jeu par jeu NBA collecté (paquet 930). Étude privée, aucune
cote ; rien de public en dehors de ce que basket/nba/previsions_nba.py publie.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données. Jeu par jeu ESPN (basket/nba/brut/pbp), saisons 2021-22 → 2026-27, matchs de saison régulière et de play-off
avec feuille. Reconstruction, pour chaque joueur et à chacun des 7 instantanés (Q1 6:00, fin Q1, Q2 6:00, fin Q2, Q3
6:00, fin Q3, Q4 6:00 ; r = 0,875 → 0,125 du temps réglementaire restant) : ce qu'il a déjà en points, rebonds, passes,
tirs à 3 points réussis ; ses minutes jouées (entrées et sorties, titulaires de la feuille) ; ses fautes personnelles
(fautes techniques exclues) ; l'écart au score. Valeur finale = feuille du match. Une statistique n'est étudiée que si au
moins 98,5 % des lignes reconstruites concordent avec la feuille ; les lignes qui ne concordent pas sont écartées pour
cette statistique (comme 810). Minutes : concordance à 1 minute près.
Avant le match : valeur attendue s0 et minutes attendues m0 = les valeurs centrales du site (joueurs v2, coefficients
figés). Le flux NBA en direct ne dit PAS qui est sur le terrain : le terme « sur le terrain » de 810 est supprimé (τ = 0).
Modèle : la forme de 810, avec 48 minutes réglementaires, 6 fautes (6 → 0 minute), variance de l'écart au score par
minute 3,0 (≈ 12 points d'écart type sur 48 minutes), part moyenne 5/12, gêne des fautes à partir de la 3e (au lieu
de la 2e : 6 fautes au lieu de 5) ; paramètres a, k, g, h (moindres carrés), c (par
les moments) ; par statistique f, d, K (moindres carrés pondérés) ; loi du restant = tables de fréquences par groupes
d'attendu, une par instantané (exactement 810).
Périodes : APPRENDRE 2021-22 → 2024-25 ; JUGER UNE SEULE FOIS 2025-26 (jamais regardée par aucun modèle du direct NBA) ;
2026-27 en information.
Critère (810) : questions N = cur + 1, cur + 2, … (% entre 5 et 95 %, 6 au plus) ; tranches de 10 % d'au moins 200
questions : |annoncé − réel| ≤ 3 points, au global ET à chaque moment (début, milieu, fin) ; VÉRIFIÉ si calibré avec au
moins 1 000 joueurs jugés. Seules les statistiques vérifiées sont branchées sur la page (fenêtre de 810 : 5 minutes de jeu
→ 5 minutes de la fin, jamais en prolongation).
Sortie : basket/nba/etude_direct_nba.json.

Usage : python basket/nba/etude_direct_nba.py
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)

PAQUET = 1179
STATS = ('points', 'rebonds', 'passes', 't3_reussis')
L_MATCH, FAUTES_MAX, VAR_MIN, PART_MOY = 48.0, 6, 3.0, 5 / 12
INST_S = (360, 720, 1080, 1440, 1800, 2160, 2520)          # secondes de jeu écoulées aux 7 instantanés
R_INST = [0.875, 0.75, 0.625, 0.5, 0.375, 0.25, 0.125]
NOM_INSTANT = ['Q1 06:00', 'fin Q1', 'Q2 06:00', 'fin Q2', 'Q3 06:00', 'fin Q3', 'Q4 06:00']
MOMENTS = (('début', (0, 1)), ('milieu', (2, 3, 4)), ('fin', (5, 6)))
APPRENDRE, JUGER, INFO = (2021, 2024), (2025, 2025), (2026, 2026)
SEUIL_CONC, SEUIL_CAS, SEUIL_TRANCHE, SEUIL_ECART = 98.5, 1000, 200, 3.0
P_MIN, P_MAX, MAX_Q = 0.05, 0.95, 6
BORNES_GROUPES = (0, 0.04, 0.12, 0.25, 0.40, 0.55, 0.70, 0.82, 0.92, 0.98, 1)
MAX_COL = 40
SORTIE = os.path.join(ICI, 'etude_direct_nba.json')
PBP = os.path.join(ICI, 'brut', 'pbp')


# ------------------------------------------------------------------------------------------------ reconstruction
def secondes(per, chrono):
    try:
        m, s = str(chrono).split(':') if ':' in str(chrono) else ('0', chrono)
        reste = int(m) * 60 + float(s)
    except (TypeError, ValueError):
        return None
    if per <= 4:
        return (per - 1) * 720 + 720 - reste
    return 2880 + (per - 5) * 300 + 300 - reste


def est_tir(t, e):
    return 'Free Throw' in t or (len(e) > 10 and e[10] in (2, 3)) or any(w in t for w in ('Shot', 'Layup', 'Dunk', 'Tip'))


def reconstruire(pm, T, box):
    """{pid: {'inst': [[min, fautes, points, rebonds, passes, t3] × 7], 'fin': [...]}, 'ecart': [7]} ou None."""
    equipe = {x[0]: c for c, L in box.items() for x in L}
    titulaires = {x[0] for L in box.values() for x in L if x[2] == 1}
    ev = pm.get('j') or []
    for e in ev:
        e.append(secondes(e[0], e[1]))
    ev = [e for e in ev if e[-1] is not None]
    if not ev:
        return None
    # minutes : intervalles sur le terrain ; au début de chaque période, les joueurs sur le terrain sont déduits
    inter = collections.defaultdict(list)
    for per in sorted({e[0] for e in ev}):
        E = [e for e in ev if e[0] == per]
        t0 = (per - 1) * 720 if per <= 4 else 2880 + (per - 5) * 300
        t1 = t0 + (720 if per <= 4 else 300)
        if per == 1:
            on = set(titulaires)
        else:
            first = {}
            for e in E:
                t = T.get(str(e[4]), '')
                for k, pid in enumerate(e[3] or []):
                    if pid in first or pid not in equipe:
                        continue
                    first[pid] = ('in' if k == 0 else 'out') if t == 'Substitution' else 'act'
            on = {p for p, v in first.items() if v in ('out', 'act')}
        debut = {p: t0 for p in on}
        for e in E:
            if T.get(str(e[4]), '') == 'Substitution' and len(e[3] or []) >= 2:
                a, b = e[3][0], e[3][1]
                if b in debut:
                    inter[b].append((debut.pop(b), e[-1]))
                debut[a] = e[-1]
        for p, s0 in debut.items():
            inter[p].append((s0, t1))
    # événements comptés
    cpt = collections.defaultdict(list)                     # pid -> [(seconde, champ, valeur)]
    score = []
    for e in ev:
        t, ids = T.get(str(e[4]), ''), e[3] or []
        score.append((e[-1], (e[6] or 0) - (e[7] or 0)))
        if not ids:
            continue
        if est_tir(t, e) and (e[5] or 0) > 0:
            cpt[ids[0]].append((e[-1], 2, e[5]))
            if e[5] == 3:
                cpt[ids[0]].append((e[-1], 5, 1))
            if len(ids) > 1 and 'Free Throw' not in t:
                cpt[ids[1]].append((e[-1], 4, 1))
        if 'Rebound' in t and 'Team' not in t:
            cpt[ids[0]].append((e[-1], 3, 1))
        if 'Foul' in t and 'Turnover' not in t and 'Technical' not in t:
            cpt[ids[0]].append((e[-1], 1, 1))
    out = {}
    for pid in equipe:
        L = []
        for s in INST_S + (10 ** 9,):
            v = [sum(min(b, s) - a for a, b in inter.get(pid, []) if a < s) / 60.0, 0, 0, 0, 0, 0]
            for (t, j, x) in cpt.get(pid, []):
                if t <= s:
                    v[j] += x
            L.append(v)
        out[pid] = {'inst': L[:7], 'fin': L[7]}
    ec = []
    for s in INST_S:
        d = 0
        for t, x in score:
            if t <= s:
                d = x
            else:
                break
        ec.append(abs(d))
    return out, ec


# ------------------------------------------------------------------------------------------------ modèle (vecteurs, 48 min)
def v_minutes_restantes(P, m0, mj, r, fautes, ecart):
    a, k, g, h, c = P
    T = L_MATCH * r
    t = L_MATCH - T
    e = np.abs(ecart)
    p_prol = np.minimum(1.0, c / np.sqrt(T + 1) * np.exp(-e * e / (2 * VAR_MIN * (T + 1))))
    Te = T + 5 * p_prol
    part = np.clip((k * m0 / L_MATCH + mj) / (k + t), 0.0, 1.0)
    G = np.clip((e / np.sqrt(VAR_MIN * (T + 1)) - 1) / 2, 0.0, 1.0)
    part = part + h * G * (PART_MOY - part)
    v = np.minimum(Te, np.maximum(0.0, a * part * Te * np.exp(-g * np.maximum(0.0, fautes - 2 - 3 * (1 - r)))))
    return np.where((fautes >= FAUTES_MAX) | (r <= 0), 0.0, v)


def v_attendu(Ps, s0, m0, cur, mj, r, mr):
    f, d, K = Ps
    return np.maximum(0.0, f * (1 + d * (1 - r)) * (K * s0 / np.maximum(m0, 1.0) + cur) / (K + mj) * mr)


def arr(v, chiffres=4):
    v = float(v)
    return 0.0 if v == 0 else round(v, chiffres - 1 - int(math.floor(math.log10(abs(v)))))


def donnees(journal=print):
    import etude_joueurs_v2_nba as W
    import etude_autres_stats_joueur_nba as A
    t0 = time.time()
    D = A.preparer(['points'])
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        V2 = json.load(f)
    v2 = W.predire(D['Z'], V2['coefficients'])
    M, C = D['M'], D['C']
    att = {(M[int(i)]['id'], C['pid'][r]): r for r, i in enumerate(C['match'])}
    rows = []
    MI = {str(x['id']): x for x in M}
    for f in sorted(glob.glob(os.path.join(PBP, 'NBA*_*.json.gz'))):
        P = json.load(gzip.open(f, 'rt'))
        T = P.get('types') or {}
        for mid, pm in (P.get('matchs') or {}).items():
            m = MI.get(str(mid))
            if not m or not m.get('joueurs'):
                continue
            box = {c: [[x[0], x[1], x[2]] for x in L] for c, L in m['joueurs'].items()}
            rr = reconstruire(pm, T, box)
            if not rr:
                continue
            rec, ec = rr
            for c, L in m['joueurs'].items():
                for x in L:
                    r = att.get((m['id'], x[0]))
                    if r is None or not x[3] or x[3] < 1:
                        continue
                    R = rec.get(x[0])
                    if not R:
                        continue
                    fin = R['fin']
                    yv = C['y'][r]
                    reel = [float(yv[W.IX['minutes']]), float(yv[W.IX['fautes']]), float(yv[W.IX['points']]),
                            float(yv[W.IX['rebonds']]), float(yv[W.IX['passes']]), float(yv[W.IX['t3_reussis']])]
                    conc = [abs(fin[0] - reel[0]) <= 1.0] + [abs(fin[j] - reel[j]) < 1e-9 for j in range(1, 6)]
                    rows.append({'saison': int(m['saison']), 'jour': str(m.get('jour') or ''), 'i': mid, 'prol': int(bool(m.get('prol'))), 'inst': R['inst'], 'ecart': ec,
                                 's0': [float(v2[r, W.IX['minutes']]), float(v2[r, W.IX['points']]), float(v2[r, W.IX['rebonds']]),
                                        float(v2[r, W.IX['passes']]), float(v2[r, W.IX['t3_reussis']])],
                                 'reel': reel, 'conc': conc})
    journal(f'{len(rows)} lignes joueur-match en {time.time() - t0:.0f} s')
    return rows


COLS = {'minutes': 0, 'fautes': 1, 'points': 2, 'rebonds': 3, 'passes': 4, 't3_reussis': 5}
S0 = {'points': 1, 'rebonds': 2, 'passes': 3, 't3_reussis': 4}


def tableaux(rows):
    n, ni = len(rows), 7
    inst = np.array([x['inst'] for x in rows], float)
    return {'n': n, 'inst': inst, 'r': np.tile(np.array(R_INST), n), 'k': np.tile(np.arange(ni), n),
            'mj': inst[:, :, 0].ravel(), 'fautes': inst[:, :, 1].ravel(), 'ecart': np.array([x['ecart'] for x in rows], float).ravel(),
            'm0': np.repeat(np.array([x['s0'][0] for x in rows]), ni), 'saison': np.repeat(np.array([x['saison'] for x in rows]), ni),
            'ligne': np.repeat(np.arange(n), ni), 'match': np.repeat(np.array([int(x['i']) for x in rows]), ni),
            'prol': np.repeat(np.array([x['prol'] for x in rows], float), ni),
            's0': np.array([x['s0'] for x in rows], float), 'reel': np.array([x['reel'] for x in rows], float),
            'conc': np.array([x['conc'] for x in rows], bool)}


def de_stat(A, stat):
    j = COLS[stat]
    return {'s0': np.repeat(A['s0'][:, S0[stat]], 7) if stat in S0 else None, 'cur': A['inst'][:, :, j].ravel(),
            'reel': np.repeat(A['reel'][:, j], 7), 'conc': np.repeat(A['conc'][:, j], 7) & np.repeat(A['conc'][:, 0], 7)}


def apprendre_minutes(A, saisons):
    from scipy.optimize import least_squares
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1]) & (A['fautes'] < FAUTES_MAX) & np.repeat(A['conc'][:, 0], 7)
    _, u = np.unique(A['match'][m] * 10 + A['k'][m], return_index=True)
    T = L_MATCH * A['r'][m][u]
    noyau = np.exp(-A['ecart'][m][u] ** 2 / (2 * VAR_MIN * (T + 1))) / np.sqrt(T + 1)
    c = arr(A['prol'][m][u].sum() / noyau.sum())
    y = (np.repeat(A['reel'][:, 0], 7) - A['mj'])[m]
    arg = [A[k][m] for k in ('m0', 'mj', 'r', 'fautes', 'ecart')]
    res = least_squares(lambda p: v_minutes_restantes(list(p) + [c], *arg) - y, [1.0, 20.0, 0.3, 0.5],
                        bounds=([0.5, 1.0, 0.0, 0.0], [1.5, 200.0, 3.0, 1.5]), x_scale=[1, 20, 0.3, 0.5])
    P = [arr(v) for v in res.x] + [c]
    e = v_minutes_restantes(P, *arg) - y
    return P, {'cas': int(m.sum()), 'erreur_absolue_moyenne': round(float(np.abs(e).mean()), 3),
               'erreur_absolue_moyenne_formule_simple': round(float(np.abs(A['m0'][m] * A['r'][m] - y).mean()), 3)}


def apprendre_stat(A, S, mr, saisons):
    from scipy.optimize import least_squares
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1]) & (A['fautes'] < FAUTES_MAX) & S['conc']
    y = (S['reel'] - S['cur'])[m]
    w = np.sqrt(1 / (0.5 + np.abs(S['s0'][m]) * A['r'][m]))
    arg = (S['s0'][m], A['m0'][m], S['cur'][m], A['mj'][m], A['r'][m], mr[m])
    res = least_squares(lambda p: w * (v_attendu([p[0], p[1], math.exp(p[2])], *arg) - y), [1.0, 0.0, math.log(30.0)],
                        bounds=([0.3, -0.9, 0.0], [2.0, 2.0, math.log(2000.0)]))
    P = [arr(res.x[0]), arr(res.x[1]), arr(math.exp(res.x[2]))]
    mu = v_attendu(P, *arg)
    return P, {'cas': int(m.sum()), 'erreur_absolue_moyenne': round(float(np.abs(mu - y).mean()), 3),
               'erreur_absolue_moyenne_formule_simple': round(float(np.abs(S['s0'][m] * A['r'][m] - y).mean()), 3)}


def apprendre_loi(A, S, mu, saisons):
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1]) & (A['fautes'] < FAUTES_MAX) & S['conc']
    reste = S['reel'] - S['cur']
    seuils = [float(x) for x in range(1, MAX_COL + 1)]
    tables, nmax = [], 1
    for k in range(7):
        s = m & (A['k'] == k)
        o = np.argsort(mu[s], kind='stable')
        x, y = mu[s][o], reste[s][o]
        Tb = []
        coupes = [int(round(q * len(x))) for q in BORNES_GROUPES]
        for g0, g1 in zip(coupes, coupes[1:]):
            if g1 <= g0:
                continue
            c = round(float(x[g0:g1].mean()), 3)
            if Tb and c <= Tb[-1][0] + 1e-6:
                continue
            Tb.append([c] + [round(float((y[g0:g1] >= t - 1e-9).mean()), 3) for t in seuils])
        nmax = max(nmax, max((max([j for j in range(1, MAX_COL + 1) if L[j] > 0] or [1]) for L in Tb), default=1))
        tables.append(Tb)
    return {'s': seuils[:nmax], 't': [[L[:nmax + 1] for L in Tb] for Tb in tables]}


def v_lire_table(Tb, seuils, mu, x):
    Mx = np.array([L[1:] for L in Tb], float)
    mus = np.array([L[0] for L in Tb], float)
    s = np.array(seuils[:Mx.shape[1]], float)
    V = np.empty((len(Tb), len(mu)))
    for i in range(len(Tb)):
        V[i] = np.where(x <= s[0], Mx[i, 0], np.where(x > s[-1], 0.0, np.interp(x, s, Mx[i])))
    if len(Tb) == 1:
        return V[0]
    b = np.clip(np.searchsorted(mus, mu, side='left'), 1, len(Tb) - 1)
    a = b - 1
    w = np.clip((mu - mus[a]) / (mus[b] - mus[a]), 0.0, 1.0)
    j = np.arange(len(mu))
    return V[a, j] + (V[b, j] - V[a, j]) * w


def v_p(Sm, mu, x, k):
    p = np.zeros(len(mu))
    for i in range(7):
        s = k == i
        if s.any():
            p[s] = v_lire_table(Sm['t'][i], Sm['s'], mu[s], x[s])
    return np.clip(np.where(mu <= 0, 0.0, p), 0.0, 1.0)


def questions(A, S, Sm, mu, masque):
    idx = np.where(masque & (A['fautes'] < FAUTES_MAX) & S['conc'])[0]
    pris = np.zeros(len(mu), int)
    P, Y, O = [], [], []
    j = 0
    while len(idx) and j < 80:
        j += 1
        n = np.floor(S['cur'][idx]) + j
        p = v_p(Sm, mu[idx], n - S['cur'][idx], A['k'][idx])
        garde = (p >= P_MIN) & (p <= P_MAX)
        P.append(p[garde]), Y.append((S['reel'][idx][garde] >= n[garde]).astype(float)), O.append(idx[garde])
        pris[idx[garde]] += 1
        idx = idx[(p >= P_MIN) & (pris[idx] < MAX_Q)]
    if not P:
        return np.zeros(0), np.zeros(0), np.zeros(0, int)
    return np.concatenate(P), np.concatenate(Y), np.concatenate(O)


def fiabilite(p, y):
    k = np.minimum(9, (p * 10).astype(int))
    L, ok, pire = [], True, 0.0
    for t in range(10):
        m = k == t
        n = int(m.sum())
        if not n:
            continue
        a, r = 100 * float(p[m].mean()), 100 * float(y[m].mean())
        L.append([10 * t, n, round(a, 1), round(r, 1)])
        if n >= SEUIL_TRANCHE:
            pire = max(pire, abs(a - r))
            ok = ok and abs(a - r) <= SEUIL_ECART
    return {'ok': bool(ok and len(p) > 0), 'pire_ecart': round(pire, 2), 'questions': int(len(p)), 'tranches': L}


def juger(A, S, Sm, mu, saisons):
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1])
    p, y, o = questions(A, S, Sm, mu, m)
    cas = int(len(np.unique(A['ligne'][o])))
    g = fiabilite(p, y)
    out = {'cas': cas, 'questions': g['questions'], 'global': g, 'moments': {}}
    ok = g['ok']
    for nom, ks in MOMENTS:
        s = np.isin(A['k'][o], ks)
        out['moments'][nom] = fiabilite(p[s], y[s])
        ok = ok and out['moments'][nom]['ok']
    out['pire_ecart'] = max([g['pire_ecart']] + [x['pire_ecart'] for x in out['moments'].values()])
    out['calibree'] = bool(ok)
    out['verifie'] = bool(ok and cas >= SEUIL_CAS)
    return out


def etude(journal=print):
    t0 = time.time()
    rows = donnees(journal)
    A = tableaux(rows)
    conc = {s: round(100 * float(A['conc'][:, COLS[s]].mean()), 2) for s in COLS}
    journal(f'concordance : {conc}')
    Pm, dm = apprendre_minutes(A, APPRENDRE)
    mr = v_minutes_restantes(Pm, A['m0'], A['mj'], A['r'], A['fautes'], A['ecart'])
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'lignes': len(rows), 'concordance_pct': conc, 'minutes_modele': {'P': Pm, 'detail': dm}, 'stats': {}, 'verifie': [],
           'modele': {'min': [Pm[0], Pm[1], 0.0, Pm[2], Pm[3], Pm[4], L_MATCH, FAUTES_MAX, VAR_MIN, 2], 'stats': {}}}
    for st in STATS:
        if conc[st] < SEUIL_CONC:
            res['stats'][st] = {'etudiee': False, 'raison': f'concordance {conc[st]} % < {SEUIL_CONC} %'}
            continue
        S = de_stat(A, st)
        Ps, ds = apprendre_stat(A, S, mr, APPRENDRE)
        mu = v_attendu(Ps, S['s0'], A['m0'], S['cur'], A['mj'], A['r'], mr)
        Sm = dict(p=Ps, **apprendre_loi(A, S, mu, APPRENDRE))
        j = juger(A, S, Sm, mu, JUGER)
        info = juger(A, S, Sm, mu, INFO)
        res['stats'][st] = {'etudiee': True, 'parametres': Ps, 'detail': ds, 'jugement': j, 'info_2026_27': {k: info[k] for k in ('cas', 'pire_ecart', 'calibree')}}
        if j['verifie']:
            res['verifie'].append(st)
            res['modele']['stats'][st] = Sm
        journal(f"{st} : {'VÉRIFIÉ' if j['verifie'] else 'non'} · pire écart {j['pire_ecart']} · {j['cas']} joueurs")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def modele_page(chemin=None):
    """Ce que la page lit (D.direct_810.N) : {min: [a, k, tau, g, h, c, L, fautes max, variance, décalage fautes], stats}
    pour les statistiques vérifiées ; None sans étude ou sans statistique vérifiée."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return None
    M = X.get('modele') or {}
    return M if M.get('stats') else None


def main(argv=None):
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
