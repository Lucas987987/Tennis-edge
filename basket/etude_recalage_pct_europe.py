#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_recalage_pct_europe.py — paquet 928 (13/12/2026, Lucas : « fais tout »). La calibration du % de l'EuroLeague
(pire tranche de 7,6 points sur 2021-22 → 2025-26, étude 923) : un recalage du % par compétition. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le tenant : le % du site (modèle par possessions 747, pente comprise), vu du domicile.
Recalage : p' = logistique(a + c × logit(p)), a (avantage du terrain résiduel) et c (pente résiduelle) appris par maximum
de vraisemblance, par compétition (EuroLeague, EuroCup À PART), de façon GLISSANTE : pour juger une saison S, (a, c) sont
appris sur les 5 saisons terminées précédentes (2020-21 exclue partout : saison sans public). C'est exactement ce que
ferait le site : au début de chaque saison, (a, c) appris sur les 5 dernières saisons terminées.
JUGÉ UNE SEULE FOIS sur 2021-22 → 2025-26 (chaque saison avec son propre apprentissage) ; 2026-27 en information.
RETENU, par compétition, si sur la période jugée : ≥ 1 000 matchs ; log loss plus bas d'au moins 0,001 ; gain positif sur
chacune des deux moitiés (2021-22 → 2022-23 et 2023-24 → 2025-26) ; pire tranche de 10 % (≥ 200 matchs) pas pire.
Retenu : le site applique (a, c) appris sur 2021-22 → 2025-26 (les 5 dernières saisons terminées) au % des matchs à venir
de la compétition ; le suivi « depuis le lancement » le juge ensuite.
Sortie : basket/etude_recalage_pct_europe.json.
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import etude_absents_europe as AE  # noqa: E402 — logit, sig, ll, calib
import etude_joueurs as EJ  # noqa: E402
import etude_possessions as EP  # noqa: E402

PAQUET = 928
JUGER, EXCLUE, INFO, FENETRE = (2021, 2025), 2020, 2026, 5
MOITIES = ((2021, 2022), (2023, 2025))
SORTIE = os.path.join(ICI, 'etude_recalage_pct_europe.json')
MIN_MATCHS, MIN_GAIN = 1000, 0.001


def apprendre(lo, y, iters=50):
    """(a, c) par Newton sur la log-vraisemblance de logistique(a + c·lo)."""
    a, c = 0.0, 1.0
    X = np.stack([np.ones_like(lo), lo], 1)
    for _ in range(iters):
        p = AE.sig(a + c * lo)
        g = X.T @ (y - p)
        H = (X * (p * (1 - p))[:, None]).T @ X
        try:
            d = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        a, c = a + d[0], c + d[1]
        if abs(d).max() < 1e-9:
            break
    return float(a), float(c)


def saisons_apprentissage(S):
    L, s = [], S - 1
    while len(L) < FENETRE and s > 2000:
        if s != EXCLUE:
            L.append(s)
        s -= 1
    return L


def etude(brut=os.path.join(ICI, 'brut'), journal=print):
    t0 = time.time()
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    M = EJ.charger_joueurs(brut)
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].rstrip(), 'competitions': {}}
    for comp in ('E', 'U'):
        I = [i for i, m in enumerate(M) if m['comp'] == comp and R[i] and not m.get('futur')]
        p = np.array([EP.pente(R[i][0], eq['pente']) for i in I])
        y = np.array([1.0 if M[i]['pd'] > M[i]['pe'] else 0.0 for i in I])
        sa = np.array([M[i]['saison'] for i in I])
        lo = AE.logit(p)
        q = p.copy()
        par_saison = {}
        for S in list(range(JUGER[0], JUGER[1] + 1)) + [INFO]:
            ap = np.isin(sa, saisons_apprentissage(S))
            ici = sa == S
            if not ici.any() or ap.sum() < 300:
                continue
            a, c = apprendre(lo[ap], y[ap])
            q[ici] = AE.sig(a + c * lo[ici])
            par_saison[str(S)] = {'a': round(a, 4), 'c': round(c, 4), 'n': int(ici.sum()),
                                  'avant': round(AE.ll(p[ici], y[ici]), 5), 'apres': round(AE.ll(q[ici], y[ici]), 5)}
        jg = (sa >= JUGER[0]) & (sa <= JUGER[1])
        r = {'par_saison': par_saison,
             'juge': {'n': int(jg.sum()), 'avant': round(AE.ll(p[jg], y[jg]), 5), 'apres': round(AE.ll(q[jg], y[jg]), 5),
                      'pire_tranche_avant': AE.calib(p[jg], y[jg]), 'pire_tranche_apres': AE.calib(q[jg], y[jg]),
                      'vainqueurs_avant_pct': round(100 * float(((p[jg] >= .5) == (y[jg] == 1)).mean()), 1),
                      'vainqueurs_apres_pct': round(100 * float(((q[jg] >= .5) == (y[jg] == 1)).mean()), 1)}}
        r['moities'] = []
        for lo_, hi_ in MOITIES:
            k = (sa >= lo_) & (sa <= hi_)
            r['moities'].append({'saisons': [lo_, hi_], 'n': int(k.sum()), 'gain': round(AE.ll(p[k], y[k]) - AE.ll(q[k], y[k]), 5)})
        inf = sa == INFO
        if inf.any():
            r['info_2026_27'] = {'n': int(inf.sum()), 'avant': round(AE.ll(p[inf], y[inf]), 5), 'apres': round(AE.ll(q[inf], y[inf]), 5),
                                 'pire_tranche_avant': AE.calib(p[inf], y[inf]), 'pire_tranche_apres': AE.calib(q[inf], y[inf])}
        gj = r['juge']['avant'] - r['juge']['apres']
        r['gain_log_loss'] = round(gj, 5)
        r['retenu'] = bool(r['juge']['n'] >= MIN_MATCHS and gj >= MIN_GAIN and all(x['gain'] > 0 for x in r['moities'])
                           and r['juge']['pire_tranche_apres'] <= r['juge']['pire_tranche_avant'])
        prod = np.isin(sa, saisons_apprentissage(INFO))                # les 5 dernières saisons terminées
        a, c = apprendre(lo[prod], y[prod])
        r['production'] = {'a': round(a, 5), 'c': round(c, 5), 'saisons': sorted(saisons_apprentissage(INFO))}
        res['competitions'][comp] = r
        journal(f"{comp} : jugé {r['juge']['n']} · log loss {r['juge']['avant']} → {r['juge']['apres']} (gain {r['gain_log_loss']}) · moitiés "
                f"{[x['gain'] for x in r['moities']]} · pire tranche {r['juge']['pire_tranche_avant']} → {r['juge']['pire_tranche_apres']} · "
                f"production a {r['production']['a']} c {r['production']['c']} · {'RETENU' if r['retenu'] else '—'}")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def recaler(p, comp, regle):
    """Le % recalé (0 à 1) si la compétition est retenue, sinon p tel quel."""
    x = ((regle or {}).get('competitions') or {}).get(comp) or {}
    if not x.get('retenu'):
        return p
    import math
    pp = min(max(p, 1e-6), 1 - 1e-6)
    z = x['production']['a'] + x['production']['c'] * math.log(pp / (1 - pp))
    return 1 / (1 + math.exp(-z))


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
