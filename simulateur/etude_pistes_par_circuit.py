#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_pistes_par_circuit.py — LES PISTES D'AMÉLIORATION ET LA PRESSION V2, REFAITES CIRCUIT PAR CIRCUIT
(03/12/2026, paquet 674, audit « circuits indépendants »).

D'OÙ VIENT LA QUESTION. Deux études ont été décidées avec les circuits mélangés :
  - etude_pistes.py (rapport_pistes_amelioration.json) : une régression apprise sur tous les circuits + ITF, jugée
    globalement, sur un échantillon plafonné (environ 815 matchs ATP et 834 WTA jugés seulement) ;
  - etude_pression_v2.py : la même famille de lignes, mêmes défauts.
Défauts relevés par l'audit et corrigés ici : (1) circuits mélangés ; (2) Elo « de recherche » figé pendant tout le
tournoi (biais de 0,002 à 0,004) ; (3) périodes courtes (appris 2024, jugé 2025 →) ; (4) plafond d'échantillon qui prive
l'ATP et la WTA de matchs ; (5) signaux de calendrier DÉJÀ en production absents de la base, donc redécouverts.

CE QUE FAIT L'ÉTUDE.
  VARIABLES : celles des études d'origine, construites par leurs propres fonctions (pistes_observations.observations,
  familles de etude_pistes.FAMILLES, variables de pression_v2.VARIABLES), sur toute l'archive depuis 2012 ; aucune
  n'est recopiée. Elles restent calculées comme à l'origine (résultats versés au changement de date).
  BASE : l'Elo DE PRODUCTION (elo.de_production), rejoué sur l'archive depuis 2012 + résultats ITF hommes du dépôt, lu
  AVANT chaque match et mis à jour APRÈS chaque match, corrigé des pentes en place (format du match, Grand Chelem),
  plus les signaux de calendrier DÉJÀ en production sur le circuit du match (fantomes_circuits.directs : changement de
  surface, retour d'absence, âge), avec les β de la production (pronostics_du_jour.charger_betas_combines, sinon BETA_*).
  CANDIDAT : z' = z_base + Σ β_j · x_j / σ_j (σ_j : écart type de x_j sur la période apprise ; ridge 1,0 sur les β
  standardisés, comme les études d'origine ; z_base n'est pas réappris ; pas de constante : orientation alphabétique).

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  CHAQUE CIRCUIT SEUL (ATP, WTA, Challenger 'CH'), appris sur ses seuls matchs 2018–2022, jugé UNE SEULE FOIS sur ses
  seuls matchs 2023 → juin 2026. Chaque famille de pistes testée seule puis, pour information, la combinaison (toutes
  les familles ensemble ; elle ne décide rien). Familles : calendrier_fatigue_absence, conditions_tournoi,
  gauchers_et_h2h, matchs_serres_pression (étude 1) ; pression_v2 (étude 2).
  RETENU sur un circuit seulement si, à la fois : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match
  (sur TOUS les matchs jugés du circuit) ; gain de plus de 2 erreurs types ; même sens dans l'autre sens (réappris sur
  2023 → juin 2026, appliqué à 2018–2022, y gagne aussi).
  ERREUR TYPE retenue pour la règle : la plus grande des deux — par match, et par semaine ISO (les matchs d'une même
  semaine partagent tournois et joueurs) ; les deux sont publiées.
  Matchs jugés : tous ceux du circuit sur la période, sans abandon ni forfait, sans compétition par équipes ; AUCUN
  plafond d'échantillon. L'ITF (femmes de l'archive, hommes du dépôt) ne sert que de donnée, jamais jugée.
  POUR INFORMATION SEULEMENT (ne décide rien) : le même jugement quand la base contient aussi la simulation
  service–retour des études d'origine (un poids γ appris sur 2018–2022) ; et, pour la pression V2, l'écart à la
  pression V1 (matchs_serres_pression).
  La variante « Elo dynamique » de l'étude d'origine n'est pas refaite : elle comparait des réglages de l'Elo de
  recherche, que l'Elo de production remplace ici.
  Rien n'entre dans l'algo par ce paquet. Une famille retenue serait proposée à Lucas comme modèle fantôme sur son
  seul circuit.
  DIAGNOSTICS AJOUTÉS LE 03/12/2026 APRÈS LE JUGEMENT (dits comme tels ; ils ne décident rien et ne changent aucun
  verdict de la règle) : (a) quand une variable d'une famille est non nulle sur moins de 1 % des matchs appris, son β
  n'est pas tenu par le ridge standardisé (vu en ATP : main_donnee_manquante, β = 6,15 appris sur presque aucun match) ;
  le gain de la famille SANS ces variables rares est publié à côté ; (b) pour une famille retenue, le gain jugé année
  par année.
Aucune cote, aucun nom de joueur : seuls des comptes, des coefficients et des log loss.

Usage : python simulateur/etude_pistes_par_circuit.py /tmp/sackmann . [--lignes /tmp/lignes_674.pkl]
        (--lignes : garde les lignes construites, sans résultat de jugement, pour ne pas refaire le rejeu)
Sortie : simulateur/rapport_pistes_par_circuit.json
"""
import datetime as dt
import json
import math
import os
import pickle
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 674
CIRCUITS = ('ATP', 'WTA', 'CH')
NOM_CIRCUIT = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
DEBUT, COUPURE, FIN = dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1)
MIN_JUGES, MARGE, ERREURS_TYPES, RIDGE = 1000, 0.001, 2.0, 1.0
SIGNAUX_CALENDRIER = ('changement_surface', 'retour_absence', 'age')
BETAS_DU_SIGNAL = {'changement_surface': ('changement_surface',), 'retour_absence': ('retour_absence_court', 'retour_absence_long'),
                   'age': ('age_vieux', 'age_jeune')}
ETUDE_PISTES, ETUDE_PRESSION = 'pistes', 'pression_v2'
SORTIE = os.path.join(ICI, 'rapport_pistes_par_circuit.json')
# Chiffres publiés par les études d'origine (circuits mélangés, Elo de recherche, échantillon plafonné), pour mémoire.
ANCIENS = {'ATP': {'matchs_juges': 815, 'calendrier_fatigue_absence': 0.0039, 'conditions_tournoi': 0.0035,
                   'gauchers_et_h2h': 0.0016, 'combinaison': 0.0095, 'pression_v2': 0.0019},
           'WTA': {'matchs_juges': 834, 'lecture': 'négatif', 'pression_v2': -0.0007},
           'CH': {'matchs_juges': 3630, 'matchs_serres_pression': 0.0021, 'pression_v2': -0.0004}}


def familles():
    """{étude: {famille: [variables]}} — les listes viennent des études d'origine (import, pas de copie)."""
    import etude_pistes as EPI
    import etude_pression_v2 as EPV
    return {ETUDE_PISTES: {n: list(v) for n, v in EPI.FAMILLES.items()},
            ETUDE_PRESSION: {'pression_v2': list(EPV.PV2.VARIABLES)}}


def _lg(p):
    p = min(max(float(p), 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


# ------------------------------------------------------------------ ajustement et jugement (numpy, sans résultat lu ailleurs)
def pertes(z, y):
    """Log loss de chaque match pour le logit z du joueur « h » et l'issue y (1 si h gagne)."""
    z = np.clip(np.asarray(z, float), -40, 40)
    return np.logaddexp(0.0, -(2 * np.asarray(y, float) - 1) * z)


def ajuster(z, X, y, ridge=RIDGE, iterations=60):
    """β (unités de X) de z' = z + X·β : logistique à décalage fixe z, ridge sur les β standardisés par l'écart type
    (sans centrage ni constante). Renvoie (β, écarts types, convergé)."""
    X = np.asarray(X, float)
    z, y = np.asarray(z, float), np.asarray(y, float)
    if X.size == 0 or X.shape[1] == 0:
        return np.zeros(0), np.ones(0), True
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    S = X / sd
    b = np.zeros(S.shape[1])
    ok = False

    def objectif(v):
        return float(pertes(z + S @ v, y).sum() + 0.5 * ridge * v @ v)

    for _ in range(iterations):
        p = 1 / (1 + np.exp(-np.clip(z + S @ b, -40, 40)))
        g = S.T @ (p - y) + ridge * b
        H = (S * (p * (1 - p))[:, None]).T @ S + ridge * np.eye(len(b))
        d = np.linalg.solve(H, g)
        if np.max(np.abs(d)) < 1e-8:
            ok = True
            break
        pas, f0 = 1.0, objectif(b)
        while pas > 1e-6 and objectif(b - pas * d) > f0 + 1e-12:
            pas *= 0.5
        b = b - pas * d
    return b / sd, sd, ok


def gain(z0, z1, y, semaines):
    """Gain par match (log loss de z0 − log loss de z1) ; erreur type par match, par semaine ISO, et la retenue."""
    n = len(y)
    if not n:
        return {'matchs': 0}
    d = pertes(z0, y) - pertes(z1, y)
    g = float(d.mean())
    et_m = float(d.std(ddof=1) / math.sqrt(n)) if n > 1 else None
    S, N = {}, {}
    for s, v in zip(semaines, d):
        S[s] = S.get(s, 0.0) + float(v)
        N[s] = N.get(s, 0) + 1
    w = len(S)
    et_s = (math.sqrt(w / (w - 1) * sum((S[s] - g * N[s]) ** 2 for s in S)) / n) if w > 1 else None
    et = max([e for e in (et_m, et_s) if e is not None], default=None)
    p0, p1 = 1 / (1 + np.exp(-np.clip(z0, -40, 40))), 1 / (1 + np.exp(-np.clip(z1, -40, 40)))
    return {'matchs': n, 'gain': round(g, 5), 'erreur_type': round(et, 5) if et is not None else None,
            'erreur_type_par_match': round(et_m, 5) if et_m is not None else None,
            'erreur_type_par_semaine': round(et_s, 5) if et_s is not None else None, 'semaines': w,
            'erreurs_types': round(g / et, 2) if et else None,
            'log_loss_base': round(float(pertes(z0, y).mean()), 5), 'log_loss': round(float(pertes(z1, y).mean()), 5),
            'gain_brier': round(float(((p0 - y) ** 2 - (p1 - y) ** 2).mean()), 6)}


def decider(juge, inverse):
    """(retenu, raisons) d'après la règle écrite : juge = gain sur 2023 →, inverse = gain du sens inverse sur 2018–2022."""
    raisons = []
    n = juge.get('matchs', 0)
    if n < MIN_JUGES:
        raisons.append(f"moins de {MIN_JUGES} matchs jugés ({n})")
    if juge.get('gain') is None or juge['gain'] < MARGE:
        raisons.append('gain jugé sous 0,001')
    if not juge.get('erreur_type') or juge.get('gain', 0) <= ERREURS_TYPES * juge['erreur_type']:
        raisons.append('gain jugé à 2 erreurs types ou moins')
    if inverse.get('gain') is None or inverse['gain'] <= 0:
        raisons.append("pas de gain dans l'autre sens")
    return (not raisons), raisons


SEUIL_RARE = 0.01


def rares(A, variables):
    """Variables non nulles sur moins de 1 % des matchs appris (diagnostic ajouté après le jugement)."""
    return [v for v in variables if len(A['y']) and float(np.mean(A['X'][v] != 0)) < SEUIL_RARE]


def par_annee(J, z1):
    """Gain jugé année par année (diagnostic ajouté après le jugement) ; J['an'] : année de chaque match."""
    out = {}
    for an in sorted(set(J.get('an', []))):
        k = np.array([a == an for a in J['an']])
        g = gain(J['z'][k], z1[k], J['y'][k], [s for s, ok in zip(J['sem'], k) if ok])
        out[str(an)] = {x: g[x] for x in ('matchs', 'gain', 'erreur_type')}
    return out


def juger_famille(A, J, variables, avec_simulation=True, diagnostics=True):
    """A, J : blocs {'z', 'y', 'sem', 'sim', 'X': {variable: colonne}} du circuit (appris 2018–2022, jugé 2023 →)."""
    XA = np.column_stack([A['X'][v] for v in variables])
    XJ = np.column_stack([J['X'][v] for v in variables])
    b, sd, ok = ajuster(A['z'], XA, A['y'])
    juge = gain(J['z'], J['z'] + XJ @ b, J['y'], J['sem'])
    appris = gain(A['z'], A['z'] + XA @ b, A['y'], A['sem'])
    bi, _, oki = ajuster(J['z'], XJ, J['y'])
    inverse = gain(A['z'], A['z'] + XA @ bi, A['y'], A['sem'])
    retenu, raisons = decider(juge, inverse)
    out = {'variables': list(variables),
           'parametres_appris_2018_2022': {v: round(float(x), 5) for v, x in zip(variables, b)},
           'parametres_standardises': {v: round(float(x * s), 5) for v, x, s in zip(variables, b, sd)},
           'converge': bool(ok), 'matchs_appris': int(len(A['y'])), 'gain_dans_l_apprentissage': appris.get('gain'),
           'jugement_2023_2026': juge,
           'sens_inverse': {'parametres_appris_2023_2026': {v: round(float(x), 5) for v, x in zip(variables, bi)},
                            'converge': bool(oki), 'gain_sur_2018_2022': inverse},
           'retenu': retenu, 'raisons': raisons}
    if avec_simulation:                                   # information : la simulation service–retour dans la base
        g0, _, _ = ajuster(A['z'], A['sim'][:, None], A['y'])
        b2, _, _ = ajuster(A['z'], np.column_stack([A['sim'], XA]), A['y'])
        base2 = J['z'] + J['sim'] * g0[0]
        cand2 = J['z'] + np.column_stack([J['sim'], XJ]) @ b2
        i = gain(base2, cand2, J['y'], J['sem'])
        out['information_base_avec_simulation'] = {'gamma_base': round(float(g0[0]), 4), 'matchs': i['matchs'], 'gain': i['gain'],
                                                   'erreur_type': i['erreur_type'], 'ne_decide_rien': True}
    if diagnostics:                                       # ajoutés après le jugement : ne décident rien
        rr = rares(A, variables)
        reste = [v for v in variables if v not in rr]
        if rr and reste:
            d = juger_famille(A, J, reste, avec_simulation=False, diagnostics=False)
            out['diagnostic_sans_variables_rares'] = {
                'variables_rares': rr, 'jugement_2023_2026': {k: d['jugement_2023_2026'][k] for k in ('matchs', 'gain', 'erreur_type')},
                'sens_inverse_gain_sur_2018_2022': d['sens_inverse']['gain_sur_2018_2022'].get('gain'),
                'passerait_la_regle': d['retenu'], 'ajoute_apres_le_jugement': True, 'ne_decide_rien': True}
        if retenu:
            out['diagnostic_gain_par_annee'] = par_annee(J, J['z'] + XJ @ b)
    return out


def bloc(L, c, debut, fin):
    """Le bloc numpy d'un circuit et d'une période, depuis les lignes {'c', 'd', 'sem', 'y', 'z', 'sim', 'x': {...}}."""
    R = [r for r in L if r['c'] == c and debut <= r['d'] < fin]
    noms = sorted(R[0]['x']) if R else []
    return {'z': np.array([r['z'] for r in R], float), 'y': np.array([r['y'] for r in R], float),
            'sem': [r['sem'] for r in R], 'an': [r['d'].year for r in R], 'sim': np.array([r['sim'] for r in R], float),
            'X': {v: np.array([r['x'][v] for r in R], float) for v in noms}}


def analyser(L, F=None):
    """{étude: {circuit: {famille: jugement, …, 'combinaison_pour_information': …}}}."""
    F = F or familles()
    out = {e: {} for e in F}
    for c in CIRCUITS:
        A, J = bloc(L, c, DEBUT, COUPURE), bloc(L, c, COUPURE, FIN)
        if len(A['y']) < 50 or len(J['y']) < 50:
            for e in F:
                out[e][c] = {'matchs_appris': int(len(A['y'])), 'matchs_juges': int(len(J['y'])), 'note': 'trop peu de matchs'}
            continue
        for e, fam in F.items():
            B = {'matchs_appris': int(len(A['y'])), 'matchs_juges': int(len(J['y'])),
                 'log_loss_base_2023_2026': round(float(pertes(J['z'], J['y']).mean()), 5), 'familles': {}}
            for nom, variables in fam.items():
                B['familles'][nom] = juger_famille(A, J, variables)
            if len(fam) > 1:
                tout = [v for variables in fam.values() for v in variables]
                comb = juger_famille(A, J, tout)
                comb['pour_information'] = 'toutes les familles ensemble ; ne décide rien'
                comb.pop('retenu'), comb.pop('raisons'), comb.pop('diagnostic_gain_par_annee', None)
                (comb.get('diagnostic_sans_variables_rares') or {}).pop('passerait_la_regle', None)
                B['combinaison_pour_information'] = comb
            out[e][c] = B
        v1, v2 = F[ETUDE_PISTES].get('matchs_serres_pression'), F[ETUDE_PRESSION].get('pression_v2')
        if v1 and v2:                                     # information : V2 contre V1, chacune apprise sur 2018–2022
            b1, _, _ = ajuster(A['z'], np.column_stack([A['X'][v] for v in v1]), A['y'])
            b2, _, _ = ajuster(A['z'], np.column_stack([A['X'][v] for v in v2]), A['y'])
            g = gain(J['z'] + np.column_stack([J['X'][v] for v in v1]) @ b1,
                     J['z'] + np.column_stack([J['X'][v] for v in v2]) @ b2, J['y'], J['sem'])
            out[ETUDE_PRESSION][c]['information_v2_moins_v1'] = {k: g[k] for k in ('matchs', 'gain', 'erreur_type')}
    return out


# ------------------------------------------------------------------ rejeu : base de production + variables d'origine
def signaux_en_place(racine):
    """{circuit: {nom de β: β}} des signaux de calendrier en production (appliqués), et la liste de tout ce qui est en
    place par circuit (pour le rapport)."""
    import fantomes_circuits as FC
    import pronostics_du_jour as PJ
    directs = FC.directs(racine)
    comb = PJ.charger_betas_combines(racine)
    separes = {'changement_surface': PJ.BETA_CHANGEMENT_SURFACE, 'retour_absence': PJ.BETA_RETOUR_ABSENCE, 'age': PJ.BETA_AGE}
    betas, tout = {}, {}
    for c in CIRCUITS:
        betas[c] = {}
        tout[c] = sorted(s for s, cc in directs if cc == c)
        for s in SIGNAUX_CALENDRIER:
            if (s, c) not in directs:
                continue
            sep = separes[s].get(c)
            sep = sep if isinstance(sep, tuple) else (sep,)
            for nom, repli in zip(BETAS_DU_SIGNAL[s], sep):
                v = (comb.get(c) or {}).get(nom)
                betas[c][nom] = float(v if v is not None else repli)
    return betas, tout


def decalage_signaux(b, xs, xa, xg):
    """Σ β·x des signaux de calendrier en place (vue du vainqueur). xs : changement de surface ; xa : (court, long) ;
    xg : (vieux, jeune) ou None."""
    d = b.get('changement_surface', 0.0) * xs
    d += b.get('retour_absence_court', 0.0) * xa[0] + b.get('retour_absence_long', 0.0) * xa[1]
    if xg:
        d += b.get('age_vieux', 0.0) * xg[0] + b.get('age_jeune', 0.0) * xg[1]
    return d


def base_production(M, racine, naiss, betas):
    """{id du match: z_base vu du vainqueur} pour les matchs jugés (CIRCUITS, DEBUT → FIN, sans abandon ni équipes).
    Elo de production lu avant le match, mis à jour après chaque match ; signaux de calendrier en place ajoutés."""
    import backtest_pronostic as BP
    import elo as E
    import etude_age as EA
    import etude_changement_surface as ECS
    import etude_retour_absence as ERA
    import etude_signaux_reappris as ESR
    fmt, gc = ESR.pentes_en_place(racine)
    el, bas = E.de_production(racine)
    su, rt = ECS.Suivi(), ERA.Retours()
    out = {}
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m.get('surface'), m['date']
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if c in CIRCUITS and DEBUT <= d < FIN and not m.get('abandon') and m.get('niveau') != 'D':
            z = ESR.pente_du_match(m, fmt, gc) * _lg(el.proba(g, p, s))
            xg = EA.variables(EA.age_au(naiss, g, d), EA.age_au(naiss, p, d)) if naiss is not None else None
            z += decalage_signaux(betas.get(c) or {}, su.nouveau(g, d, s) - su.nouveau(p, d, s),
                                  ERA.variables(rt.etat(g, d), rt.etat(p, d)), xg)
            out[id(m)] = z
        su.jouer(g, d, s)
        su.jouer(p, d, s)
        rt.jouer(g, d)
        rt.jouer(p, d)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return out


def ligne(row, z_vainqueur, variables):
    """Ligne compacte orientée comme l'étude d'origine (h = premier identifiant dans l'ordre alphabétique)."""
    y = int(row['y'])
    z = z_vainqueur if y else -z_vainqueur
    return {'c': row['circuit'], 'd': row['date'], 'sem': row['semaine'], 'y': y, 'z': z,
            'sim': _lg(row['service_retour']) - z, 'x': {v: float(row[v]) for v in variables}}


def construire(archive, racine, journal=print):
    """Lignes de l'étude : base de production (rejeu complet) + variables des études d'origine (une passe)."""
    import etude_age as EA
    import etude_depart_itf as ED
    import pistes_observations as PO
    t0 = time.time()
    M, n_itf = ED.matchs(archive, racine)
    betas, tout = signaux_en_place(racine)
    naiss = EA.naissances(archive)
    Z = base_production(M, racine, naiss, betas)
    journal(f'rejeu de production : {len(M)} matchs dont {n_itf} ITF hommes ; {len(Z)} à juger ({round(time.time() - t0)} s)')
    sack = [m for m in M if m['circuit'] != 'ITFH']             # les variables d'origine ne connaissent que l'archive
    cle, doubles = {}, set()
    for m in sack:
        if id(m) in Z:
            u = PO.cle_match(m)
            if u in cle:
                doubles.add(u)                                   # clé ambiguë : le match n'est pas jugé
            cle[u] = id(m)
    for u in doubles:
        del cle[u]
    rows = PO.observations(sack, set(Z), avec_pression_v2=True)
    variables = sorted({v for fam in familles().values() for vs in fam.values() for v in vs})
    L = [ligne(r, Z[cle[r['uid']]], variables) for r in rows if r['uid'] in cle and r['circuit'] in CIRCUITS]
    journal(f'variables d\'origine : {len(rows)} observations, {len(L)} lignes ({round(time.time() - t0)} s)')
    meta = {'matchs_rejoues': len(M), 'itf_hommes_dans_le_rejeu': n_itf, 'matchs_a_juger': len(Z), 'lignes': len(L),
            'cles_ambigues_ecartees': len(doubles), 'betas_calendrier_en_place': betas, 'signaux_en_place_par_circuit': tout, 'duree_construction_s': round(time.time() - t0)}
    return L, meta


def fr(v, signe=True):
    return 'n.d.' if v is None else (f'{v:+.4f}' if signe else f'{v:.4f}').replace('.', ',')


def main(argv):
    cache = argv[argv.index('--lignes') + 1] if '--lignes' in argv else None
    args = [a for a in argv[1:] if not a.startswith('--') and a != cache]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    if cache and os.path.exists(cache):
        with open(cache, 'rb') as f:
            L, meta = pickle.load(f)
    else:
        L, meta = construire(archive, racine)
        if cache:
            with open(cache, 'wb') as f:
                pickle.dump((L, meta), f)
    if '--construire-seulement' in argv:
        return 0
    if not L:
        print('::error::aucune ligne')
        return 1
    F = familles()
    R = analyser(L, F)
    retenus = []
    for e in F:
        print(f'===== {e}')
        for c in CIRCUITS:
            B = R[e][c]
            print(f"== {NOM_CIRCUIT[c]} : appris {B.get('matchs_appris')}, jugés {B.get('matchs_juges')}")
            for nom, v in (B.get('familles') or {}).items():
                j, i = v['jugement_2023_2026'], v['sens_inverse']['gain_sur_2018_2022']
                print(f"  {nom:28s} gain {fr(j.get('gain'))} ± {fr(j.get('erreur_type'), False)} · sens inverse {fr(i.get('gain'))} "
                      f"± {fr(i.get('erreur_type'), False)} · retenu : {v['retenu']} {v['raisons']}")
                x = v.get('diagnostic_sans_variables_rares')
                if x:
                    print(f"      diagnostic (après jugement) sans {x['variables_rares']} : gain {fr(x['jugement_2023_2026']['gain'])} "
                          f"± {fr(x['jugement_2023_2026']['erreur_type'], False)} · passerait la règle : {x['passerait_la_regle']}")
                if v.get('diagnostic_gain_par_annee'):
                    print('      diagnostic (après jugement) par année :', {a: t['gain'] for a, t in v['diagnostic_gain_par_annee'].items()})
                if v['retenu']:
                    retenus.append(f'{nom} ({NOM_CIRCUIT[c]})')
            k = B.get('combinaison_pour_information')
            if k:
                j = k['jugement_2023_2026']
                print(f"  {'combinaison (information)':28s} gain {fr(j.get('gain'))} ± {fr(j.get('erreur_type'), False)}")
                x = k.get('diagnostic_sans_variables_rares')
                if x:
                    print(f"      diagnostic (après jugement) sans {x['variables_rares']} : gain {fr(x['jugement_2023_2026']['gain'])} "
                          f"± {fr(x['jugement_2023_2026']['erreur_type'], False)}")
    verdict = (('retenu par la règle, proposé à Lucas comme modèle fantôme sur le circuit seul : ' + ', '.join(retenus)) if retenus
               else "rien de retenu : aucune piste ne passe la règle sur un circuit seul ; l'algo ne change pas")
    print('Verdict :', verdict)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': 'RÈGLE ÉCRITE' + __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].rstrip(),
           'source': 'archive Jeff Sackmann, CC BY-NC-SA 4.0, usage non commercial et attribution requis',
           'periodes': {'appris': [DEBUT.isoformat(), COUPURE.isoformat()], 'juge': [COUPURE.isoformat(), FIN.isoformat()]},
           'base': ("Elo de production (elo.de_production) mis à jour après chaque match, pentes en place (format du match, "
                    "Grand Chelem), signaux de calendrier en production sur le circuit"),
           'en_place_hors_base': ("les autres signaux en place (liste par circuit ci-dessous) ne sont pas du calendrier et ne sont "
                                  "pas dans la base ; la simulation service–retour n'y est que pour information"),
           'construction': meta, 'familles': F, 'anciens_chiffres_circuits_melanges': ANCIENS,
           'etudes': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
