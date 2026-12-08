#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_questions.py — paquet 758 (08/12/2026, Lucas : « il faut que l'on ajoute une demande à l'algo en reprenant
toutes les statistiques possibles et imaginables »). Étude privée, aucune cote.

Une « Demande à l'algo » répond par une probabilité (« X marque au moins 20 points : 34 % »). Une probabilité ne
s'affiche que si elle est CALIBRÉE : quand l'algo dit 30 %, ça doit arriver environ 3 fois sur 10. Cette étude le vérifie.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Lois utilisées :
    - équipes (écart de points, total de points, points d'une équipe) : deux candidats —
        (M) la loi du modèle par possessions (paquet 747), prolongation comprise ;
        (R) la valeur attendue du modèle + les écarts réels observés sur la validation 2015-16 → 2019-20
            (quantiles 2 % → 98 %, par décile de la valeur attendue) ;
    - joueurs (les 18 statistiques) : la valeur attendue (prévision de l'algo pour les 7 statistiques retenues par
      l'étude 748, moyenne de la saison pour les 11 autres) + les écarts réels observés sur la validation (mêmes
      quantiles, par décile de la valeur attendue) ;
    - prolongation : la probabilité d'égalité à la fin du temps réglementaire, selon le modèle (M).
  Jugement UNE SEULE FOIS sur 2021-22 → 2025-26 (2020-21 jamais jugée) :
    - pour chaque quantité et chaque match (chaque joueur), on pose des questions « au moins N » avec N entier autour de
      la valeur attendue (de −6 à +6 pour les équipes et les points, de −3 à +3 pour les autres statistiques), on range
      les probabilités annoncées par tranches de 10 %, et on compare à la fréquence réelle ;
    - CALIBRÉE si, dans chaque tranche d'au moins 200 questions, l'écart entre le % annoncé moyen et la fréquence
      réelle est au plus de 3 points ; pour les équipes, on retient (M) s'il est calibré, sinon (R) s'il l'est ;
    - prolongation : calibrée si la fréquence réelle est à moins de 2 erreurs types du % moyen annoncé.
  Seules les questions calibrées entrent dans la « Demande à l'algo » ; les autres sont listées, pas affichées.

Usage : python basket/etude_questions.py [dossier brut] [sortie json]
"""
import datetime as dt
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_questions.json')
VALIDATION, JUGER, EXCLUE = EP.VALIDATION, EP.JUGER, EP.EXCLUE
QS = [round(0.02 * k, 2) for k in range(1, 50)]                  # 2 % → 98 %


def dans(s, p):
    return p[0] <= s <= p[1] and s != EXCLUE


# ------------------------------------------------------------------------------------------------- lois
def table_ecarts(pred, reel):
    """Par décile de la valeur attendue : bornes et quantiles 2 % → 98 % de (réel − attendu)."""
    pred, reel = np.asarray(pred, float), np.asarray(reel, float)
    bornes = np.quantile(pred, np.linspace(0, 1, 11))
    T = []
    for b0, b1 in zip(bornes[:-1], bornes[1:]):
        e = (reel - pred)[(pred >= b0) & (pred <= b1)]
        T.append([float(b0), float(b1)] + [float(x) for x in np.quantile(e, QS)] if len(e) else [float(b0), float(b1)] + [0.0] * len(QS))
    return T


def p_au_moins(T, pred, n, entier=True):
    """P(réel ≥ n) d'après la table des écarts (interpolation des quantiles ; n entier : seuil n − 0,5)."""
    ligne = T[-1]
    for t in T:
        if pred <= t[1]:
            ligne = t
            break
    q = np.array(ligne[2:])
    x = (n - 0.5 if entier else n) - pred
    if x <= q[0]:
        return 1 - QS[0] * max(0.0, 1 - (q[0] - x) / (abs(q[0]) + 1))         # queue : au-delà de 98 %, on reste prudent
    if x >= q[-1]:
        return (1 - QS[-1]) * max(0.0, 1 - (x - q[-1]) / (abs(q[-1]) + 1))
    return float(1 - np.interp(x, q, QS))


def lois_match(params):
    """Lois du modèle (M), prolongation comprise : (P(écart = k), P(total = t), loi dom, loi ext, P(égalité au temps réglementaire))."""
    pa, qa, pb, qb, n = params
    da, db = EP.loi_points(pa, qa, n), EP.loi_points(pb, qb, n)
    oa, ob = EP.loi_points(pa, qa, max(1.0, n / 8)), EP.loi_points(pb, qb, max(1.0, n / 8))
    J, O = np.outer(da, db), np.outer(oa, ob)                     # J[a, b] : dom a, ext b
    na, nb = J.shape
    m = min(na, nb)
    egal_t = np.array([J[t, t] for t in range(m)])               # égalité à t partout
    egal = float(egal_t.sum())
    ecart = {}
    for o in range(-(na - 1), nb):                              # diagonale b − a = o → écart −o
        if o == 0:
            continue
        v = float(np.trace(J, offset=o))
        if v > 1e-10:
            ecart[-o] = v
    # prolongation : son écart (une égalité de plus : un point à pile ou face)
    oe = {}
    for o in range(-(O.shape[0] - 1), O.shape[1]):
        v = float(np.trace(O, offset=o))
        if v > 1e-12:
            oe[-o] = oe.get(-o, 0) + v
    e0 = oe.pop(0, 0.0)
    oe[1] = oe.get(1, 0) + e0 / 2
    oe[-1] = oe.get(-1, 0) + e0 / 2
    for k, v in oe.items():
        ecart[k] = ecart.get(k, 0) + egal * v
    Jf = J[:, ::-1]                                              # anti-diagonales : a + b = t
    total = {}
    for o in range(-(na - 1), nb):
        t_ = nb - 1 - o
        v = float(np.trace(Jf, offset=o))
        if t_ % 2 == 0 and t_ // 2 < m:
            v -= float(J[t_ // 2, t_ // 2])                     # l'égalité part en prolongation
        if v > 1e-10:
            total[t_] = total.get(t_, 0) + v
    ot = np.convolve(oa, ob)
    for t in range(m):
        if egal_t[t] < 1e-10:
            continue
        for u in np.nonzero(ot > 1e-8)[0]:
            total[2 * t + int(u)] = total.get(2 * t + int(u), 0) + float(egal_t[t] * ot[u])
    return ecart, total, da, db, egal


def p_dict(d, n):
    return sum(v for k, v in d.items() if k >= n) / max(1e-12, sum(d.values()))


# ------------------------------------------------------------------------------------------------- calibration
def fiabilite(paires):
    """paires : [(p annoncé, arrivé 0/1)] → tranches de 10 % : n, % annoncé moyen, % réel ; et le verdict."""
    tr = {}
    for p, y in paires:
        k = min(9, int(p * 10))
        t = tr.setdefault(k, [0, 0.0, 0])
        t[0] += 1
        t[1] += p
        t[2] += y
    lignes, ok = [], True
    for k in sorted(tr):
        n, sp, sy = tr[k]
        a, r = 100 * sp / n, 100 * sy / n
        lignes.append({'tranche': f'{10 * k}-{10 * k + 10} %', 'n': n, 'annonce': round(a, 1), 'reel': round(r, 1)})
        if n >= 200 and abs(a - r) > 3:
            ok = False
    return {'calibree': ok, 'tranches': lignes, 'questions': len(paires)}


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        rc = json.load(f)['candidat']
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        RJ = json.load(f)['stats']
    M = EJ.charger_joueurs(dossier)
    R = EP.possessions_simulees(M, rc['demi_vie'], rc['reduction'], rc['poids_moyenne'], rc['avantage'])
    out = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'equipes': {}, 'joueurs': {}}
    # ---------------- équipes
    Q = {'ecart': [], 'total': [], 'points_dom': [], 'points_ext': []}        # (saison, attendu, réel, lois)
    ot = {'val': [], 'jug': []}
    for m, r in zip(M, R):
        if r is None or len(r) < 4 or not (dans(m['saison'], VALIDATION) or dans(m['saison'], JUGER)):
            continue
        ec, to, da, db, egal = lois_match(r[3])
        mins = EP.minutes_de(m['stats'][0].get('Minutes')) / 5 if m.get('stats') else 200 / 5
        prol = mins > 40.5
        (ot['val'] if dans(m['saison'], VALIDATION) else ot['jug']).append((egal, prol))
        att_d, att_e = r[3][0] * r[3][4], r[3][2] * r[3][4]
        Q['ecart'].append((m['saison'], r[1], m['pd'] - m['pe'], ec))
        Q['total'].append((m['saison'], r[2], m['pd'] + m['pe'], to))
        Q['points_dom'].append((m['saison'], att_d, m['pd'], {k: v for k, v in enumerate(da)}))
        Q['points_ext'].append((m['saison'], att_e, m['pe'], {k: v for k, v in enumerate(db)}))
    for q, L in Q.items():
        V = [x for x in L if dans(x[0], VALIDATION)]
        T = table_ecarts([x[1] for x in V], [x[2] for x in V])
        pm, pr = [], []
        for s, att, y, loi in L:
            if not dans(s, JUGER):
                continue
            for d in range(-6, 7):
                n = int(round(att)) + d
                pm.append((p_dict(loi, n), int(y >= n)))
                pr.append((p_au_moins(T, att, n), int(y >= n)))
        fm, fr = fiabilite(pm), fiabilite(pr)
        choix = 'M' if fm['calibree'] else 'R' if fr['calibree'] else None
        out['equipes'][q] = {'modele': fm, 'ecarts_observes': fr, 'retenu': choix, 'table': [[round(x, 2) for x in t] for t in T]}
        print(f"{q:11s} modèle {'calibré' if fm['calibree'] else 'non'} · écarts observés {'calibrés' if fr['calibree'] else 'non'} → {choix}", flush=True)
    for k in ('val', 'jug'):
        L = ot[k]
        pa = sum(p for p, _ in L) / len(L)
        fr_ = sum(y for _, y in L) / len(L)
        se = math.sqrt(pa * (1 - pa) / len(L))
        out['equipes'][f'prolongation_{k}'] = {'n': len(L), 'annonce_pct': round(100 * pa, 2), 'reel_pct': round(100 * fr_, 2),
                                               'calibree': bool(abs(fr_ - pa) <= 2 * se)}
    print('Prolongation :', out['equipes']['prolongation_jug'], flush=True)
    # ---------------- joueurs
    par_reglage = {}
    for s, x in RJ.items():
        par_reglage.setdefault((x['reglage']['demi_vie'], x['reglage']['poids_minutes']), []).append(s)
    for (hv, m0), stats in par_reglage.items():
        L = EJ.rejouer(M, None, hv, m0)
        for s in stats:
            j = EJ.NOMS.index(s)
            algo = bool(RJ[s].get('retenu'))
            adv = RJ[s]['reglage']['adversaire']
            att = lambda r: float((r[6] if adv else r[5])[j]) if algo else float(r[4][j])  # noqa: E731
            V = [r for r in L if dans(r[2], VALIDATION)]
            T = table_ecarts([att(r) for r in V], [r[3][j] for r in V])
            larg = 6 if s in ('points', 'minutes', 'evaluation') else 3
            paires = []
            for r in L:
                if not dans(r[2], JUGER):
                    continue
                a, y = att(r), r[3][j]
                base = int(round(a))
                for d in range(-larg, larg + 1):
                    n = base + d
                    if n < 1 and s != 'evaluation':
                        continue
                    paires.append((p_au_moins(T, a, n), int(y >= n)))
            fb = fiabilite(paires)
            out['joueurs'][s] = {'source': 'algo' if algo else 'moyenne_saison', 'fiabilite': fb,
                                 'table': [[round(x, 2) for x in t] for t in T]}
            print(f"{s:18s} {'calibrée' if fb['calibree'] else 'NON'} · {fb['questions']} questions · "
                  + ' '.join(f"{t['annonce']:.0f}/{t['reel']:.0f}" for t in fb['tranches']), flush=True)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
