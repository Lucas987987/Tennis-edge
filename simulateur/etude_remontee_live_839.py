#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
simulateur/etude_remontee_live_839.py — paquet 839 (10/12/2026, Lucas : « Fais la prochaine étape »). Suite du 838 :
la mesure « remontée » (bilan de remontée de celui qui a perdu le 1er set face au bilan de conclusion de celui qui l'a
gagné) était retenue sur ATP et Challenger, mais contre un calcul simple (sets indépendants tirés de l'Elo). Ici, on la
rejuge contre le VRAI % en direct du site. Étude privée : aucune cote, rien n'est branché.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Matchs : ceux de etude_live_reevaluation.py (feuilles point par point TennisApi, juin 2026 → dernière feuille du
    dépôt, ATP / WTA / Challenger terminés, déroulé qui redonne le score final), avec son % d'avant-match point-in-time
    (combinaison Elo / simulation, base au service ajustée au 1er du mois).
  Moment jugé : UN seul par match, le début du 2e set (1er set fini, 0-0, serveur connu).
  % du site à ce moment : p_live avec la forme du jour lue dans les points déjà joués et le σ EN PLACE par circuit
    (live_reevaluation.json, sinon SIGMA_EN_PLACE) — exactement ce que la page affiche.
  Mesure (identique au 838) : s1p / s1g de chaque joueur = Σ (gagné − attendu) sur ses matchs ATP / WTA / Challenger
    des 3 années d'avant le jour du match (jour même exclu), attendu tiré de l'Elo de production (E.de_production,
    mis à jour après chaque match) avec des sets indépendants, / (n + 10). Historique : archive Sackmann + résultats
    ITF + feuilles du dépôt après la fin de l'archive.
    x = s1p(perdant du 1er set) − s1g(gagnant du 1er set), vu du joueur A (signe inversé si A a gagné le 1er set).
  % corrigé = sigmoïde(logit(% du site) + β·x). Circuit par circuit (ATP, WTA, Challenger séparés).
  β appris (log loss) sur juin → août 2026 ; jugé UNE SEULE FOIS sur septembre 2026 → dernière feuille.
  RETENUE seulement si, sur ce circuit : ≥ 1 000 matchs jugés (sinon « en attente », on ne baisse pas le seuil) ;
    gain de log loss ≥ 0,001 ; gain > 3 erreurs types (différences match par match) ; β réappris sur la période jugée
    du même signe.
  Pour information, jamais un critère : β du 838 (appris 2018–2022 contre le calcul simple) appliqué tel quel sur
    toute la période juin → décembre ; et les trois circuits ensemble.
  Retenue → candidate pour le % en direct de la page (après le 1er set), avec la règle de retrait de chaque semaine ;
    sinon le bilan reste une description sur la fiche.

VERDICT (jugé une fois le 10/12/2026, feuilles jusqu'au 09/12/2026) : NON RETENUE. Challenger : gain −0,00004
  (β appris négatif) ; WTA : +0,0001, sous le seuil ; ATP : 666 matchs jugés, en attente, mais gain −0,0014. Le β du 838
  appliqué tel quel dégrade le % du site sur les trois circuits (Challenger −0,0048 ± 0,0010). Le % en direct du site,
  qui lit déjà les points joués au 1er set, contient ce que la mesure apportait au calcul simple.

Usage : python simulateur/etude_remontee_live_839.py /tmp/sackmann [racine du dépôt]
"""
import collections
import datetime as dt
import json
import math
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_live_reevaluation as ELR   # noqa: E402
import etude_moments_838 as MO          # noqa: E402

COUPURE = dt.date(2026, 9, 1)
FENETRE_J, K_RAPPEL = 3 * 365, 10.0
MIN_JUGES, MARGE, SEUIL_ET = 1000, 0.001, 3.0
CIRCUITS = ('ATP', 'WTA', 'CH')
BETA_838 = {'ATP': 2.311, 'WTA': 1.756, 'CH': 2.362}
SORTIE = os.path.join(ICI, 'rapport_remontee_live_839.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-z))


def mesures(h, j, d):
    """s1p, s1g du joueur j au jour d (jour même exclu), fenêtre de 3 ans, rétrécies."""
    s = {'s1p': [0.0, 0], 's1g': [0.0, 0]}
    for dd, sorte, y, e in reversed(h.get(j, ())):
        if dd >= d:
            continue
        if (d - dd).days > FENETRE_J:
            break
        if sorte in s:
            s[sorte][0] += y - e
            s[sorte][1] += 1
    return {k: v[0] / (v[1] + K_RAPPEL) for k, v in s.items()}


def historique(archive, racine):
    """joueur → [(date, 's1p' | 's1g', gagné, attendu)], dans l'ordre des matchs."""
    import backtest_pronostic as BP
    import elo as E
    import etude_depart_itf as ED
    import feuilles as FE
    M, _ = ED.matchs(archive, racine)
    fin = max(m['date'] for m in M)
    F = [m for m in FE.charger(racine) if m['date'] > fin]
    tout = sorted(M + F, key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    el, bas = E.de_production(racine)
    h = collections.defaultdict(list)
    for m in tout:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m.get('surface')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        sets = m.get('sets') or []
        if c in CIRCUITS and m.get('complet') and not m.get('abandon') and len(sets) >= 2 and m.get('niveau') != 'D':
            bo = 5 if m.get('bo') == 5 else 3
            pg = min(max(el.proba(g, p, s), 0.01), 0.99)
            qg = MO.q_set(pg, bo)
            g1 = sets[0][0] > sets[0][1]
            h[g].append((m['date'], 's1g' if g1 else 's1p', 1, MO.apres_s1(qg, bo, g1)))
            h[p].append((m['date'], 's1p' if g1 else 's1g', 0, MO.apres_s1(1 - qg, bo, not g1)))
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(sets) if m.get('complet') and sets else None)
    return h


def sigma_en_place():
    try:
        with open(ELR.ETAT, encoding='utf-8') as f:
            et = json.load(f)
        return {c: (et['sigma'][c] if et.get('en_place', {}).get(c, True) else 0.0) for c in CIRCUITS}
    except (OSError, ValueError, KeyError):
        return dict(ELR.SIGMA_EN_PLACE)


def debut_set2(mom):
    for m in mom:
        if m[0] + m[1] == 1 and m[2] == 0 and m[3] == 0:
            return m
    return None


def pct_site(t):
    """% du site au début du 2e set (A vu par la page)."""
    c, a0, b0, p_elo, w_elo, w_sim, n, tbf, sigma, m = t
    p_sim = sum(w * ELR.Etat(_sg(_lg(a0) + z), _sg(_lg(b0) - z), n, tbf).avant_match() for z, w in ELR.noeuds(0.15))
    p = _sg(w_elo * _lg(p_elo) + w_sim * _lg(p_sim))
    a, b = ELR.ancrer(a0, b0, p, n, tbf, sigma)
    return min(max(ELR.p_live(a, b, n, tbf, sigma, m), 1e-6), 1 - 1e-6)


def lignes(archive, racine):
    import multiprocessing as mp
    L, P, scores, w_elo, w_sim = ELR._charger(archive, racine)
    S = sigma_en_place()
    taches, meta, rejets = [], [], collections.Counter()
    for x in L:
        if x.get('circuit') not in CIRCUITS:
            continue
        jeux = P.get(x['id'])
        if not jeux:
            rejets['sans point par point'] += 1
            continue
        n = 3 if x['bo'] == 5 else 2
        tbf = 10 if any(g in str(x.get('nom_tournoi') or '').lower() for g in ELR.GRANDS) else 7
        sh_, sa_ = scores.get(x['id'], ([], []))
        mom = ELR.deroule(jeux, sh_, sa_, n, tbf)
        m = debut_set2(mom) if mom else None
        if not m:
            rejets['déroulé incohérent avec le score'] += 1
            continue
        c = x['circuit']
        taches.append((c, x['srv'][0]['p'], x['srv'][1]['p'], x['p_elo'], w_elo, w_sim, n, tbf, S[c], m))
        meta.append({'c': c, 'jour': x['jour'], 'a': x['a'], 'b': x['b'], 'a1': m[0] == 1,
                     'y': 1 if x['vainqueur'] == 0 else 0})
    with mp.Pool(max(1, os.cpu_count() or 1)) as pool:
        P2 = pool.map(pct_site, taches, chunksize=50)
    h = historique(archive, racine)
    rows = []
    for r, p in zip(meta, P2):
        ma, mb = mesures(h, r['a'], r['jour']), mesures(h, r['b'], r['jour'])
        r['p'] = p
        r['x'] = (ma['s1g'] - mb['s1p']) if r['a1'] else (ma['s1p'] - mb['s1g'])
        rows.append(r)
    return rows, dict(rejets), S


def _ll(p, y):
    return -math.log(max(p if y else 1 - p, 1e-12))


def apprendre(R):
    b = 0.0
    for _ in range(50):
        g = hh = 0.0
        for r in R:
            pr = _sg(_lg(r['p']) + b * r['x'])
            g += (r['y'] - pr) * r['x']
            hh += pr * (1 - pr) * r['x'] ** 2
        if hh <= 0:
            break
        pas = g / (hh + 1e-12)
        b += pas
        if abs(pas) < 1e-9:
            break
    return b


def gain(R, b):
    d = [_ll(r['p'], r['y']) - _ll(_sg(_lg(r['p']) + b * r['x']), r['y']) for r in R]
    n = len(d)
    if n < 2:
        return 0.0, 0.0
    m = sum(d) / n
    return m, math.sqrt(sum((v - m) ** 2 for v in d) / (n - 1)) / math.sqrt(n)


def juger(rows):
    out = {}
    for c in CIRCUITS + ('tous',):
        R = [r for r in rows if c == 'tous' or r['c'] == c]
        ap, ju = [r for r in R if r['jour'] < COUPURE], [r for r in R if r['jour'] >= COUPURE]
        b1, b2 = apprendre(ap), apprendre(ju)
        g, se = gain(ju, b1)
        bloc = {'matchs': {'juin → août': len(ap), 'septembre →': len(ju)},
                'log_loss_juge_site': round(sum(_ll(r['p'], r['y']) for r in ju) / max(1, len(ju)), 5),
                'beta_juin_aout': round(b1, 3), 'beta_septembre': round(b2, 3),
                'gain_log_loss_juge': round(g, 5), 'erreur_type': round(se, 5)}
        if c in BETA_838:
            g8, se8 = gain(R, BETA_838[c])
            bloc['info_beta_838_sur_juin_decembre'] = {'beta': BETA_838[c], 'matchs': len(R),
                                                       'gain': round(g8, 5), 'erreur_type': round(se8, 5)}
            ok = g >= MARGE and g > SEUIL_ET * se and b1 * b2 > 0
            bloc['verdict'] = ('en attente (moins de 1 000 matchs jugés)' if len(ju) < MIN_JUGES
                               else 'RETENUE' if ok else 'non retenue')
            bloc['tendance_si_seuil_atteint'] = 'favorable' if ok else 'défavorable'
        else:
            bloc['verdict'] = 'information'
        out[c] = bloc
    return out


def main(argv):
    t0 = time.time()
    racine = argv[2] if len(argv) > 2 else os.path.dirname(ICI)
    rows, rejets, S = lignes(argv[1], racine)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': ("par circuit, au début du 2e set : β appris juin → août 2026 sur le % en direct du site ; retenue si "
                     "−0,001 de log loss et plus de 3 erreurs types sur ≥ 1 000 matchs de septembre → dernière feuille, "
                     "β de même signe"),
           'sigma_en_place': S, 'rejets': rejets,
           'derniere_feuille': str(max((r['jour'] for r in rows), default='')),
           'circuits': juger(rows)}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps(doc, ensure_ascii=False, indent=1, default=str))
    print(f"{round(time.time() - t0)} s", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
