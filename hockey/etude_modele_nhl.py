#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hockey/etude_modele_nhl.py — paquet 1265 (01/01/2027, Lucas : « prépare tout en attendant »). ÉTAPE 2 du hockey :
LE MODÈLE FAIT-IL MIEUX QU'UNE RÉFÉRENCE NAÏVE ? Étude seule : rien n'est publié par ce paquet, aucune cote.

Données : hockey/brut/NHL<année>.json.gz (hockey/collecte_nhl.py), saisons régulières et phases finales, matchs entre
franchises avec score ; 2015-16 → 2025-26. Modèle : hockey/modele_nhl.py (buts attendus au fil de l'eau, gardien
titulaire, veille, nuls, prolongation). Arizona devenu Utah (2024) : la même équipe pour le modèle (ARI → UTA).

RÈGLE (écrite ici AVANT tout calcul, avant même que les données existent ; elle ne bouge plus)
==================================================================================================
Périodes (année de début de saison) : CHAUFFE 2015-16 → 2019-20 (le modèle apprend, rien n'est mesuré) ; VALIDATION
2020-21 et 2021-22 (choix des réglages) ; JUGEMENT UNIQUE 2022-23 → 2025-26. Le modèle rejoue tout au fil de l'eau :
chaque match est prédit AVANT d'être appris.
Critère : la log loss moyenne, pronostic par pronostic (1n2 en 60 minutes, victoire prolongation comprise, plus de 5,5 buts,
plus de 6,5 buts, domicile gagnant de 2 buts ou plus), et leur moyenne (« critère global »).
RÉGLAGES, choisis sur la VALIDATION seulement, par étapes et dans cet ordre :
  1. base : k ∈ {0,01 ; 0,02 ; 0,04}, r ∈ {0,5 ; 0,75}, δ ∈ {0 ; 0,05 ; 0,10} — le meilleur critère global ;
  2. gardien titulaire : γ ∈ {0,5 ; 1}, K ∈ {500 ; 2000} tirs — gardé seulement si le critère global gagne ≥ 0,001 ;
  3. veille : β ∈ {0,03 ; 0,06 ; 0,10} — gardé seulement si le critère global gagne encore ≥ 0,001.
  Prolongation : a et b appris (régression logistique) sur les nuls en 60 minutes de la chauffe et de la validation.
RÉFÉRENCE NAÏVE : pour chaque match, les fréquences de chaque issue sur les 3 saisons précédentes (régulières et
finales confondues) — « ce qui arrive d'habitude ».
JUGEMENT UNIQUE (2022-23 → 2025-26), pronostic par pronostic : PUBLIABLE si au moins 1 000 matchs ; log loss du modèle plus
basse que la référence d'au moins 0,002 ; plus basse dans chaque moitié (2022-23 + 2023-24, 2024-25 + 2025-26) ; et
calibration : écart moyen annoncé / réalisé par tranche de 10 points (tranches d'au moins 100 matchs) sous 3 points.
L'étude attend des données complètes : au moins 800 matchs dans chaque saison de validation et de jugement, et la
feuille de match (gardiens) pour au moins 95 % de leurs matchs. Le PREMIER lancement sur des données complètes rend le
verdict ; il est FIGÉ dans la sortie et n'est plus jamais recalculé (les lancements suivants le relisent).
Un pronostic publiable sera proposé à Lucas pour une mise en ligne « en rodage » (paquet suivant) ; un pronostic non
publiable ne l'est pas. Données incomplètes : l'étude s'arrête et le dit, sans verdict.
Sortie : hockey/etude_modele_nhl.json. Le journal (public) : des chiffres seulement, aucune équipe, aucun joueur.
Usage : python hockey/etude_modele_nhl.py [racine]
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import modele_nhl as MN  # noqa: E402

PAQUET = 1265
SORTIE = os.path.join(ICI, 'etude_modele_nhl.json')
CHAUFFE, VALIDATION, JUGEMENT = tuple(range(2015, 2020)), (2020, 2021), (2022, 2023, 2024, 2025)
MOITIES = ((2022, 2023), (2024, 2025))
ALIAS = {'ARI': 'UTA'}
MIN_SAISON, N_MIN, GAIN_MIN, SEUIL_GARDE, ECE_MAX, PART_FEUILLES = 800, 1000, 0.002, 0.001, 0.03, 0.95
GRILLE_BASE = [dict(k=k, r=r, delta=d) for k in (0.01, 0.02, 0.04) for r in (0.5, 0.75) for d in (0.0, 0.05, 0.10)]
GRILLE_GARDIEN = [dict(gamma=g, K=K) for g in (0.5, 1.0) for K in (500.0, 2000.0)]
GRILLE_VEILLE = [dict(beta=b) for b in (0.03, 0.06, 0.10)]


def charger(racine, annees=range(2015, 2026)):
    """Les matchs joués des saisons données (l'étude : 2015-16 → 2025-26 ; la production y ajoute la saison en cours)."""
    M = []
    for a in annees:
        try:
            with gzip.open(os.path.join(racine, 'hockey', 'brut', f'NHL{a}.json.gz'), 'rt', encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        for k, m in (d.get('matchs') or {}).items():
            if not isinstance(m, dict) or m.get('bd') is None or m.get('be') is None or m['bd'] == m['be']:
                continue
            M.append({**m, 'id': k, 'saison': a, 'dom': ALIAS.get(m.get('dom'), m.get('dom')), 'ext': ALIAS.get(m.get('ext'), m.get('ext'))})
    M.sort(key=lambda m: (m.get('debut') or m.get('date') or '', m['id']))
    return M


def rejouer(M, reglage):
    """[(saison, λ_dom, λ_ext, issues)] au fil de l'eau : chaque match prédit avant d'être appris."""
    mo = MN.Modele(**reglage)
    out = []
    for m in M:
        mo.nouvelle_saison(m['saison'])
        td, te = MN.titulaire(m, 'dom'), MN.titulaire(m, 'ext')
        lam = mo.lambdas(m, td[0] if td else None, te[0] if te else None)
        out.append((m['saison'], lam[0], lam[1], MN.issues(m)))
        mo.apprendre(m, lam)
    return out


def apprendre_ot(R, saisons):
    """(a, b) : la prolongation, régression logistique sur les nuls en 60 minutes des saisons données."""
    X, y = [], []
    for s, ld, le, iss in R:
        if s in saisons and iss['1n2'] == 'N':
            X.append(math.log(ld) - math.log(le))
            y.append(iss['victoire'])
    if len(X) < 50:
        return (0.0, 0.0)
    X, y = np.column_stack([np.ones(len(X)), X]), np.array(y, float)
    w = np.zeros(2)
    for _ in range(50):
        q = 1 / (1 + np.exp(-X @ w))
        w -= np.linalg.solve((X * (q * (1 - q))[:, None]).T @ X + 1e-6 * np.eye(2), X.T @ (q - y))
    return (float(w[0]), float(w[1]))


def pertes_modele(R, saisons, delta, ot):
    """{pronostic: [pertes]} du modèle sur les saisons données."""
    P = {k: [] for k in MN.MARCHES}
    for s, ld, le, iss in R:
        if s not in saisons:
            continue
        p = MN.marches(ld, le, delta, ot)
        for k in MN.MARCHES:
            P[k].append(MN.perte(k, p[k], iss[k]))
    return P


def critere(P):
    return float(np.mean([np.mean(v) for v in P.values()])) if all(P.values()) else float('inf')


def naif(R):
    """Pour chaque match, les fréquences des 3 saisons précédentes : [(saison, {pronostic: %})]."""
    par_saison = {}
    for s, _, _, iss in R:
        par_saison.setdefault(s, []).append(iss)
    out = []
    for s, _, _, _ in R:
        L = [i for a in (s - 3, s - 2, s - 1) for i in par_saison.get(a, [])]
        if not L:
            out.append(None)
            continue
        n = len(L)
        out.append({'1n2': {r: sum(i['1n2'] == r for i in L) / n for r in '1N2'},
                    **{k: sum(i[k] for i in L) / n for k in MN.MARCHES if k != '1n2'}})
    return out


def calibration(paires):
    """Écart moyen annoncé / réalisé (points de %) par tranche de 10 points, tranches d'au moins 100 matchs."""
    T = {}
    for p, y in paires:
        T.setdefault(min(9, int(p * 10)), []).append((p, y))
    e = [abs(np.mean([p for p, _ in v]) - np.mean([y for _, y in v])) * len(v) for v in T.values() if len(v) >= 100]
    n = sum(len(v) for v in T.values() if len(v) >= 100)
    return round(100 * sum(e) / n, 2) if n else None


def juger(R, delta, ot):
    N = naif(R)
    out = {}
    for k in MN.MARCHES:
        g, moit, paires = [], {0: [], 1: []}, []
        for (s, ld, le, iss), nv in zip(R, N):
            if s not in JUGEMENT or nv is None:
                continue
            p = MN.marches(ld, le, delta, ot)
            d = MN.perte(k, nv[k], iss[k]) - MN.perte(k, p[k], iss[k])
            g.append(d)
            moit[0 if s in MOITIES[0] else 1].append(d)
            if k == '1n2':
                paires += [(p['1n2'][r], int(iss['1n2'] == r)) for r in '1N2']
            else:
                paires.append((p[k], iss[k]))
        v = {'n': len(g), 'gain': round(float(np.mean(g)), 5) if g else None,
             'gain_moities': [round(float(np.mean(moit[i])), 5) if moit[i] else None for i in (0, 1)],
             'calibration_points': calibration(paires)}
        v['publiable'] = bool(v['n'] >= N_MIN and v['gain'] is not None and v['gain'] >= GAIN_MIN
                              and all(x is not None and x > 0 for x in v['gain_moities'])
                              and v['calibration_points'] is not None and v['calibration_points'] < 100 * ECE_MAX)
        out[k] = v
    return out


def etude(M, journal=print):
    comptes = {}
    for m in M:
        comptes[m['saison']] = comptes.get(m['saison'], 0) + 1
    feuilles = {}
    for m in M:
        feuilles[m['saison']] = feuilles.get(m['saison'], 0) + bool(m.get('gardiens'))
    manque = [a for a in VALIDATION + JUGEMENT if comptes.get(a, 0) < MIN_SAISON or feuilles.get(a, 0) < PART_FEUILLES * comptes.get(a, 1)]
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'matchs_par_saison': {f'{a}-{a + 1}': [comptes.get(a, 0), feuilles.get(a, 0)] for a in range(2015, 2026)}}
    if manque:
        res['statut'] = 'données incomplètes : ' + ', '.join(f'{a}-{a + 1}' for a in manque) + ' — aucun verdict'
        journal('1265 NHL : ' + res['statut'])
        return res
    journal(f'1265 NHL : {len(M)} matchs')
    cache = {}

    def mesure(reg):
        cle = json.dumps(reg, sort_keys=True)
        if cle not in cache:
            R = rejouer(M, reg)
            ot = apprendre_ot(R, CHAUFFE + VALIDATION)
            cache[cle] = (R, ot, critere(pertes_modele(R, VALIDATION, reg.get('delta', 0.0), ot)))
        return cache[cle]

    base = min(GRILLE_BASE, key=lambda r: mesure(r)[2])
    etapes = {'base': {'reglage': base, 'critere_validation': round(mesure(base)[2], 5)}}
    reg = dict(base)
    for nom, grille in (('gardien', GRILLE_GARDIEN), ('veille', GRILLE_VEILLE)):
        meilleur = min(grille, key=lambda x: mesure({**reg, **x})[2])
        avant, apres = mesure(reg)[2], mesure({**reg, **meilleur})[2]
        garde = avant - apres >= SEUIL_GARDE
        etapes[nom] = {'reglage': meilleur, 'gain_validation': round(avant - apres, 5), 'garde': garde}
        if garde:
            reg = {**reg, **meilleur}
        journal(f"1265 NHL {nom} : gain de validation {round(avant - apres, 5)} · {'gardé' if garde else 'non gardé'}")
    R, ot, _ = mesure(reg)
    res.update({'etapes': etapes, 'reglage_final': reg, 'prolongation_a_b': [round(ot[0], 4), round(ot[1], 4)],
                'jugement': juger(R, reg.get('delta', 0.0), ot)})
    pub = [k for k, v in res['jugement'].items() if v['publiable']]
    res['publiables'] = pub
    res['statut'] = ('PUBLIABLE (en rodage, à proposer à Lucas) : ' + ', '.join(pub)) if pub else 'AUCUN pronostic ne bat la référence naïve selon la règle'
    for k, v in res['jugement'].items():
        journal(f"1265 NHL {k} : n {v['n']} · gain {v['gain']} · moitiés {v['gain_moities']} · calibration {v['calibration_points']} pts · "
                f"{'publiable' if v['publiable'] else 'non'}")
    journal('Verdict : ' + res['statut'])
    return res


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.dirname(ICI)
    try:
        with open(SORTIE, encoding='utf-8') as f:
            ancien = json.load(f)
    except (OSError, ValueError):
        ancien = {}
    if ancien.get('jugement'):                              # le verdict est figé : jamais recalculé
        print('1265 NHL : verdict déjà rendu le ' + str(ancien.get('genere_le'))[:10] + ' — ' + str(ancien.get('statut')))
        return 0
    res = etude(charger(racine))
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
