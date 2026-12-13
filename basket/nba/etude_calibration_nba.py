#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_calibration_nba.py — paquet 911 (13/12/2026, Lucas : « pourquoi on n'a pas de calibration sur la NBA ?
résultats décevants pour le moment » → « fais les 2 » : l'étude de correction, puis le tableau sur le site).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Constat de départ (études 795 et 797, déjà publiées au coffre) : le % NBA trouve les vainqueurs (≈ 66 %) mais n'est pas
calibré (pire tranche 4 à 5 points) : il surestime l'équipe à domicile et s'emballe sur les gros favoris ; en 2026-27
(jamais jugée), les équipes à domicile gagnent 51,5 % de leurs matchs.

Le % étudié est celui que le site affiche : le rejeu « avec absences » quand le rapport des blessures a servi, sinon
le rejeu « vivant » (fantome_nba.rejouer_tout, chaque % n'utilise que des matchs antérieurs).

Correction unique, pas d'autre essai : p' = logistique(a × logit(p) + b) — a ramène les % vers 50 % (a < 1) ou les
écarte, b corrige le côté domicile. a et b sont appris par maximum de vraisemblance.
  APPRENDRE sur 2021-22 → 2023-24 ; JUGER UNE SEULE FOIS sur 2024-25 → 2025-26 ; 2026-27 (en cours) jamais jugée,
  donnée en information.
  RETENUE si, sur la période jugée : ≥ 1 000 matchs ; log loss corrigé plus bas d'au moins 0,001 que le log loss
  d'origine ; le gain va dans le même sens sur l'apprentissage ; ET calibré : dans chaque tranche de 10 % d'au moins
  200 matchs, |% annoncé moyen − fréquence réelle| ≤ 3 points.
  Si elle est retenue : a et b sont réappris sur 2021-22 → 2025-26 puis FIGÉS ; le site applique la correction au %
  affiché (previsions_nba.calibrer) ; le suivi « depuis le lancement » la juge ensuite comme tout le reste.
  Si elle ne l'est pas : rien ne change sur le site, le tableau de l'étude est publié tel quel (« pas encore calibré »).
Sortie : basket/nba/etude_calibration_nba.json (calibration avant / après, par tranche, pour le bilan du site).
"""
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)

PAQUET = 911
APPRENDRE, JUGER, INFO = (2021, 2022, 2023), (2024, 2025), (2026,)
MIN_MATCHS, MIN_GAIN, MIN_TRANCHE, TOL_PTS = 1000, 0.001, 200, 3.0
SORTIE = os.path.join(ICI, 'etude_calibration_nba.json')


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sig(z):
    return 1 / (1 + math.exp(-z))


def log_loss(P, Y):
    return sum(-(y * math.log(max(p, 1e-12)) + (1 - y) * math.log(max(1 - p, 1e-12))) for p, y in zip(P, Y)) / len(P)


def corriger(p, a, b):
    return sig(a * logit(p) + b)


def apprendre(P, Y, iters=50):
    """a, b par Newton (vraisemblance de la régression logistique sur logit(p))."""
    a, b = 1.0, 0.0
    X = [logit(p) for p in P]
    for _ in range(iters):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in zip(X, Y):
            q = sig(a * x + b)
            r, w = y - q, q * (1 - q)
            ga += r * x
            gb += r
            haa += w * x * x
            hab += w * x
            hbb += w
        det = haa * hbb - hab * hab
        if det <= 0:
            break
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        a, b = a + da, b + db
        if abs(da) + abs(db) < 1e-9:
            break
    return round(a, 5), round(b, 5)


def calibration(P, Y):
    """Tranches de 10 % (du % de l'équipe à domicile) : n, annoncé moyen, réel ; pire écart des tranches ≥ 200."""
    T = [[] for _ in range(10)]
    for p, y in zip(P, Y):
        T[min(int(p * 10), 9)].append((p, y))
    out, pire = [], 0.0
    for k, L in enumerate(T):
        if not L:
            continue
        an = 100 * sum(p for p, _ in L) / len(L)
        re_ = 100 * sum(y for _, y in L) / len(L)
        out.append({'tranche': f'{10 * k}-{10 * k + 10} %', 'n': len(L), 'annonce': round(an, 1), 'reel': round(re_, 1)})
        if len(L) >= MIN_TRANCHE:
            pire = max(pire, abs(an - re_))
    return out, round(pire, 1)


def mesures(P, Y):
    cal, pire = calibration(P, Y)
    return {'n': len(P), 'log_loss': round(log_loss(P, Y), 5),
            'vainqueurs_pct': round(100 * sum((p >= .5) == (y == 1) for p, y in zip(P, Y)) / len(P), 1),
            'pire_ecart_tranche_pts': pire, 'calibre': pire <= TOL_PTS, 'calibration': cal}


def lignes():
    """[(saison, p affiché, 1 si victoire à domicile)] — le rejeu complet (≈ 10 s)."""
    import etude_nba as E
    import fantome_nba as F
    M, _ = E.charger(os.path.join(ICI, 'brut'))
    R = F.charger_rapports(os.path.join(ICI, 'blessures'), M, '2099-01-01')
    X = F.rejouer_tout(M, R)
    (Pv, _), (Pa, _) = X['vivant'], X['absences']
    out = []
    for i, m in enumerate(M):
        if m['pd'] == m['pe']:
            continue
        p = float(Pa['p'][i]) if Pa['rapport'][i] else float(Pv['p'][i])
        out.append((m['saison'], p, 1 if m['pd'] > m['pe'] else 0))
    return out


def etude(L):
    par = lambda S: ([p for s, p, _ in L if s in S], [y for s, _, y in L if s in S])
    Pa_, Ya = par(APPRENDRE)
    Pj, Yj = par(JUGER)
    a, b = apprendre(Pa_, Ya)
    j_avant, j_apres = mesures(Pj, Yj), mesures([corriger(p, a, b) for p in Pj], Yj)
    gain_j = round(j_avant['log_loss'] - j_apres['log_loss'], 5)
    gain_a = round(log_loss(Pa_, Ya) - log_loss([corriger(p, a, b) for p in Pa_], Ya), 5)
    retenue = len(Pj) >= MIN_MATCHS and gain_j >= MIN_GAIN and gain_a > 0 and j_apres['calibre']
    res = {'paquet': PAQUET, 'regle': __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].strip(),
           'apprentissage': {'saisons': list(APPRENDRE), 'n': len(Pa_), 'a': a, 'b': b, 'gain_log_loss': gain_a},
           'juge': {'saisons': list(JUGER), 'avant': j_avant, 'apres': j_apres, 'gain_log_loss': gain_j},
           'verdict': {'retenue': retenue, 'matchs_ok': len(Pj) >= MIN_MATCHS, 'gain_ok': gain_j >= MIN_GAIN,
                       'meme_sens': gain_a > 0, 'calibre_apres': j_apres['calibre']}}
    if retenue:
        Pf, Yf = par(APPRENDRE + JUGER)
        res['figee'] = dict(zip(('a', 'b'), apprendre(Pf, Yf)), saisons=list(APPRENDRE + JUGER))
    Pi, Yi = par(INFO)
    if Pi:
        ab = res.get('figee') or {'a': a, 'b': b}
        res['info_2026_27_jamais_jugee'] = {'avant': mesures(Pi, Yi), 'apres': mesures([corriger(p, ab['a'], ab['b']) for p in Pi], Yi)}
    # pour le bilan du site : toute la période jugée et 2021-22 → 2025-26 en entier (avant / après)
    Pt, Yt = par(APPRENDRE + JUGER)
    ab = res.get('figee') or {'a': a, 'b': b}
    res['site'] = {'saisons': '2021-22 → 2025-26', 'avant': mesures(Pt, Yt),
                   'apres': mesures([corriger(p, ab['a'], ab['b']) for p in Pt], Yt) if retenue else None}
    return res


def main():
    res = etude(lignes())
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    v, j = res['verdict'], res['juge']
    print(f"911 : a={res['apprentissage']['a']} b={res['apprentissage']['b']} · jugé {j['avant']['n']} matchs : log loss "
          f"{j['avant']['log_loss']} → {j['apres']['log_loss']} (gain {j['gain_log_loss']}) · pire tranche "
          f"{j['avant']['pire_ecart_tranche_pts']} → {j['apres']['pire_ecart_tranche_pts']} pts · RETENUE : {v['retenue']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
