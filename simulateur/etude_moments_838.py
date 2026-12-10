#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
simulateur/etude_moments_838.py — paquet 838 (09/12/2026, Lucas : « Est-ce que l'on peut faire une étude pour analyser
si toutes ces choses améliorent l'algo avant-match mais aussi en live ? »). « Ces choses » = les bilans affichés au
837 : après le 1er set perdu, après le 1er set gagné, contre le top 20/50/100. Étude privée : aucune cote, rien n'est
branché (simulateur/facteurs.json et la page ne sont pas touchés).

DÉJÀ JUGÉ AILLEURS (pas refait ici) : bilan au set décisif (rapport_set_decisif.json : non retenu sur ATP, WTA, CH) ;
face-à-face (groupe face_a_face de facteurs.json) ; pression / rebond / pour le set (groupe pression).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Données : archive Sackmann 2015 → juin 2026 (comme etude_set_decisif.py), matchs complets sans abandon.
  Attendu = Elo de production en point-in-time (E.de_production, mis à jour après chaque match, sans fuite du futur) ;
    q = P(set) tirée de l'Elo (q_set), sets supposés indépendants. Joueurs à ≥ 10 matchs Elo chacun.
  Mesures par joueur, au jour du match, sur ses matchs ATP / WTA / Challenger des 3 années d'avant, rétrécies vers 0
    (n + 10 au dénominateur) et toujours « au-delà de l'attendu » (le bilan brut suit surtout le niveau) :
    s1p  = Σ (gagné − attendu) sur les matchs où il a PERDU le 1er set, attendu = P(gagner | 1er set perdu, q) ;
    s1g  = Σ (gagné − attendu) sur les matchs où il a GAGNÉ le 1er set, attendu = P(gagner | 1er set gagné, q) ;
    fort = Σ (gagné − p) sur les matchs où il était nettement moins fort (p Elo < 0,40) — c'est le « contre le top »
           du site sans dépendre du classement (absent de l'archive) : contre plus fort que soi.
  AVANT-MATCH (lignes : tous les matchs 2018 → juin 2026, vus du joueur a = le plus petit des deux identifiants) :
    s1p        x = s1p(a) − s1p(b)
    s1g        x = s1g(a) − s1g(b)
    fort       x = fort(a) si a est l'outsider Elo, sinon − fort(b)
  EN DIRECT, APRÈS LE 1er SET (lignes : mêmes matchs, % en direct = P(gagner | score du 1er set, q)) :
    remontee   x = s1p(a) − s1g(b) si a a perdu le 1er set, sinon s1g(a) − s1p(b)
    fort_live  x = fort(a) si a est l'outsider Elo, sinon − fort(b) (ajouté au % en direct)
  Chaque mesure : UN coefficient β, % corrigé = sigmoïde(logit(% Elo) + β·x), β appris (log loss) sur 2018–2022.
  Jugé UNE SEULE FOIS sur 2023 → juin 2026, circuit par circuit (ATP, WTA, Challenger séparés).
  RETENUE seulement si, sur ce circuit : ≥ 1 000 matchs jugés ; gain de log loss ≥ 0,001 ; gain > 3 erreurs types
    (différences match par match) ; β réappris sur 2023 → juin 2026 du même signe. 5 mesures × 3 circuits = 15 jugements.
  Retenue → candidate pour un groupe de facteurs.json (qui la rejugerait chaque semaine) ; non retenue → le bilan reste
    une description sur la fiche, sans valeur de prévision.
  Limite connue, écrite avant : l'attendu est l'Elo seul, pas l'algo complet (Elo + facteurs). Une mesure qui n'apporte
    rien à l'Elo n'a aucune raison d'apporter quelque chose à l'algo complet.

NOTE D'EXÉCUTION (09/12/2026, honnêteté) : une première exécution a été faite par erreur sur un Elo sans réglage
  (classement neuf non réglé, refusé par tests/test_parite_elo.py). Relancée UNE fois, règle inchangée, sur l'Elo de production avec les
  bilans mis à jour après chaque match comme lui : seuls ces chiffres-là comptent (la période jugée a donc été vue
  deux fois ; les deux exécutions sont données dans le rapport, la seconde fait foi).

CONTRÔLE AJOUTÉ APRÈS LE JUGEMENT (09/12/2026 ; n'est PAS un critère, la règle et les verdicts ci-dessus ne bougent
  pas) : fort et remontee pourraient seulement repérer les joueurs que l'Elo sous-estime en général. Mesure témoin
  glob = Σ (gagné − p Elo) sur TOUS ses matchs des 3 années d'avant, / (n + 10), x = glob(a) − glob(b). On apprend
  d'abord β_glob sur 2018–2022, puis la mesure par-dessus ; on donne le gain jugé du témoin seul et celui de la
  mesure en plus du témoin. Si ce dernier tombe près de 0, la mesure ne dit rien de plus qu'« Elo en retard ».

Usage : python simulateur/etude_moments_838.py /tmp/sackmann [racine du dépôt]
"""
import collections
import datetime as dt
import functools
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

DEBUT, COUPURE, FIN = dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1)
FENETRE_J, K_RAPPEL, SEUIL_FORT = 3 * 365, 10.0, 0.40
MIN_JUGES, MARGE, SEUIL_ET = 1000, 0.001, 3.0
CIRCUITS = ('ATP', 'WTA', 'CH')
AVANT = ('s1p', 's1g', 'fort')
DIRECT = ('remontee', 'fort_live')
SORTIE = os.path.join(ICI, 'rapport_moments_838.json')


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-z))


@functools.lru_cache(maxsize=None)
def _reste(q, a, b):
    """P(gagner) quand il faut encore a sets (soi) contre b sets (l'autre)."""
    if a == 0:
        return 1.0
    if b == 0:
        return 0.0
    return q * _reste(q, a - 1, b) + (1 - q) * _reste(q, a, b - 1)


def p_match(q, bo):
    n = 3 if bo == 5 else 2
    return _reste(round(q, 6), n, n)


def q_set(p, bo):
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if p_match(mid, bo) < p else (lo, mid)
    return (lo + hi) / 2


def apres_s1(q, bo, gagne):
    n = 3 if bo == 5 else 2
    return _reste(round(q, 6), n - 1, n) if gagne else _reste(round(q, 6), n, n - 1)


class Bilans:
    def __init__(self):
        self.h = collections.defaultdict(list)      # joueur → [(date, sorte, gagné, attendu)]

    def ajouter(self, j, d, sorte, y, e):
        self.h[j].append((d, sorte, y, e))

    def mesures(self, j, d):
        s = {'s1p': [0.0, 0], 's1g': [0.0, 0], 'fort': [0.0, 0], 'glob': [0.0, 0]}
        for dd, sorte, y, e in reversed(self.h.get(j, ())):
            if (d - dd).days > FENETRE_J:
                break
            s[sorte][0] += y - e
            s[sorte][1] += 1
        return {k: v[0] / (v[1] + K_RAPPEL) for k, v in s.items()}


def lignes(archive, racine):
    import backtest_pronostic as BP
    import elo as E
    import etude_depart_itf as ED
    M, _ = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    B, rows = Bilans(), []
    for m in M:
        d = m['date']
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m.get('surface')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        sets = m.get('sets') or []
        if (c in CIRCUITS and m.get('complet') and not m.get('abandon') and len(sets) >= 2
                and m.get('niveau') != 'D' and d < FIN):
            bo = 5 if m.get('bo') == 5 else 3
            pg = min(max(el.proba(g, p, s), 0.01), 0.99)
            qg = q_set(pg, bo)
            g1 = sets[0][0] > sets[0][1]                      # le vainqueur du match a-t-il gagné le 1er set ?
            eg = apres_s1(qg, bo, g1)
            ep = apres_s1(1 - qg, bo, not g1)
            if DEBUT <= d and el.matchs(g) >= 10 and el.matchs(p) >= 10:
                if g < p:
                    a, b, pa, y, a1, ea = g, p, pg, 1, g1, eg
                else:
                    a, b, pa, y, a1, ea = p, g, 1 - pg, 0, not g1, ep
                ma, mb = B.mesures(a, d), B.mesures(b, d)
                fort = ma['fort'] if pa < 0.5 else -mb['fort']
                rows.append({'d': d, 'c': c, 'p': pa, 'pl': ea, 'y': y,
                             's1p': ma['s1p'] - mb['s1p'], 's1g': ma['s1g'] - mb['s1g'], 'fort': fort,
                             'remontee': (ma['s1g'] - mb['s1p']) if a1 else (ma['s1p'] - mb['s1g']),
                             'fort_live': fort, 'glob': ma['glob'] - mb['glob']})
            # bilans mis à jour juste après le match, comme l'Elo (les tours d'avant du même tournoi comptent)
            B.ajouter(g, d, 's1g' if g1 else 's1p', 1, eg)
            B.ajouter(p, d, 's1p' if g1 else 's1g', 0, ep)
            B.ajouter(g, d, 'glob', 1, pg)
            B.ajouter(p, d, 'glob', 0, 1 - pg)
            if pg < SEUIL_FORT:
                B.ajouter(g, d, 'fort', 1, pg)
            if 1 - pg < SEUIL_FORT:
                B.ajouter(p, d, 'fort', 0, 1 - pg)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(sets) if m.get('complet') and sets else None)
    return rows


def _ll1(pr, y):
    return -math.log(max(pr if y else 1 - pr, 1e-9))


def apprendre(R, base, x):
    b = 0.0
    for _ in range(40):
        g = h = 0.0
        for r in R:
            pr = _sg(_lg(r[base]) + b * r[x])
            g += (r['y'] - pr) * r[x]
            h += pr * (1 - pr) * r[x] ** 2
        if h <= 0:
            break
        pas = g / (h + 1e-9)
        b += pas
        if abs(pas) < 1e-9:
            break
    return b


def gain(R, base, x, b):
    d = [_ll1(r[base], r['y']) - _ll1(_sg(_lg(r[base]) + b * r[x]), r['y']) for r in R]
    n = len(d)
    if n < 2:
        return 0.0, 0.0
    m = sum(d) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in d) / (n - 1))
    return m, sd / math.sqrt(n)


def juger(rows):
    out = {}
    for c in CIRCUITS:
        R = [r for r in rows if r['c'] == c]
        av, ju = [r for r in R if r['d'] < COUPURE], [r for r in R if r['d'] >= COUPURE]
        bloc = {'matchs': {'2018–2022': len(av), '2023 → juin 2026': len(ju)},
                'log_loss_juge': {'avant_match_elo': round(sum(_ll1(r['p'], r['y']) for r in ju) / max(1, len(ju)), 4),
                                  'apres_1er_set': round(sum(_ll1(r['pl'], r['y']) for r in ju) / max(1, len(ju)), 4)}}
        for moment, base, X in (('avant_match', 'p', AVANT), ('direct_apres_1er_set', 'pl', DIRECT)):
            bloc[moment] = {}
            for x in X:
                b1 = apprendre(av, base, x)
                b2 = apprendre(ju, base, x)
                g, se = gain(ju, base, x, b1)
                bloc[moment][x] = {'beta_2018_2022': round(b1, 3), 'beta_2023_2026': round(b2, 3),
                                   'gain_log_loss_juge': round(g, 5), 'erreur_type': round(se, 5),
                                   'retenue': bool(len(ju) >= MIN_JUGES and g >= MARGE and g > SEUIL_ET * se and b1 * b2 > 0)}
        bloc['controle_apres_coup'] = controle(av, ju)
        out[c] = bloc
    return out


def controle(av, ju):
    res = {}
    for moment, base, X in (('avant_match', 'p', ('fort',)), ('direct_apres_1er_set', 'pl', ('remontee', 'fort_live'))):
        bg = apprendre(av, base, 'glob')
        g0, se0 = gain(ju, base, 'glob', bg)
        nb = base + '_g'
        for R in (av, ju):
            for r in R:
                r[nb] = _sg(_lg(r[base]) + bg * r['glob'])
        res[moment] = {'temoin_glob': {'beta': round(bg, 3), 'gain_juge': round(g0, 5), 'erreur_type': round(se0, 5)}}
        for x in X:
            b = apprendre(av, nb, x)
            g, se = gain(ju, nb, x, b)
            res[moment][x + '_en_plus_du_temoin'] = {'beta': round(b, 3), 'gain_juge': round(g, 5), 'erreur_type': round(se, 5)}
    return res


def main(argv):
    rows = lignes(argv[1], argv[2] if len(argv) > 2 else os.path.dirname(ICI))
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': ("par circuit et par mesure : β appris 2018–2022 ; retenue si −0,001 de log loss et plus de 3 erreurs "
                     "types sur ≥ 1 000 matchs 2023 → juin 2026, β de même signe sur les deux périodes"),
           'deja_juge': {'set_decisif': 'rapport_set_decisif.json (non retenu)', 'face_a_face': 'facteurs.json',
                         'pression_rebond': 'facteurs.json'},
           'circuits': juger(rows)}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
