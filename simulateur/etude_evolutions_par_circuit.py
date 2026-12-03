#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_evolutions_par_circuit.py — LES ÉVOLUTIONS SERVICE–RETOUR (HIÉRARCHIE, INCERTITUDE, NON LINÉAIRE), REFAITES
CIRCUIT PAR CIRCUIT (03/12/2026, paquet 674, audit « circuits indépendants »).

D'OÙ VIENT LA QUESTION. etude_evolutions.py (rapport_evolutions_algorithmes.json) a été décidée avec les circuits
mélangés : une régression apprise sur 2024 tous circuits + ITF, jugée globalement sur 2025 →, sur un échantillon
plafonné à 16 000 matchs (815 matchs ATP et 834 WTA jugés seulement). Chiffres par circuit publiés alors, sans erreur
type : hiérarchie service–retour WTA +0,0031, ATP +0,0001, Challenger −0,0001 ; non linéaire ATP +0,0005, Challenger
+0,0005, WTA −0,0017. La WTA de la hiérarchie est la piste à vérifier.
Défauts relevés par l'audit et corrigés ici : (1) circuits mélangés ; (2) Elo « de recherche » figé pendant le
tournoi ; (3) périodes courtes ; (4) plafond d'échantillon qui prive l'ATP et la WTA de matchs jugés.

CE QUE FAIT L'ÉTUDE.
  VARIABLES : celles de l'étude d'origine, construites par ses propres fonctions (pistes_observations.observations
  avec evolutions=True : simulation service–retour, hiérarchie service–retour, incertitude dynamique ; champs lus par
  etude_evolutions.CHAMPS), sur toute l'archive depuis 2012 ; rien n'est recopié. Elles restent calculées comme à
  l'origine (résultats versés à la fin du tournoi).
  BASE : l'Elo DE PRODUCTION (elo.de_production), rejoué comme etude_grosses_erreurs.py sur l'archive depuis 2012 +
  résultats ITF hommes du dépôt, lu AVANT chaque match et mis à jour APRÈS chaque match, multiplié par la pente Grand
  Chelem du circuit (grand_chelem.json), plus les signaux « changement de surface » et « retour d'absence » avec les β
  de la production pour le circuit. z_base n'est jamais réappris.
  TÉMOIN (par circuit) : z_T = z_base + γ · (logit simulation − z_base), γ appris sur le circuit. La simulation
  service–retour simple est DANS le témoin : sinon la hiérarchie serait créditée de ce que la simulation apporte déjà.
  CANDIDATS (par circuit, appris sur le circuit ; ridge 1,0 sur les coefficients standardisés, comme à l'origine ; pas
  de constante : orientation alphabétique) :
    - hierarchie_service_retour : z_T réappris + β · (logit hiérarchie − z_base) ;
    - incertitude_dynamique     : z_T réappris + β · (logit incertitude dynamique − z_base) ;
    - hierarchie_et_incertitude : les trois champs de l'étude d'origine ensemble ;
    - non_lineaire_parcimonieux : arbres.py, réglages gelés de l'origine (60 arbres, profondeur 2, feuilles ≥ 80),
      départ = z_T, variables de l'origine (logit base, logit simulation, désaccord, documentation, surface, format)
      moins les indicatrices de circuit, sans objet sur un circuit seul.
  Les indicatrices sans signe du contrôle d'origine (surface, circuit, documentation en effet principal) ne sont pas
  reprises dans les candidats linéaires : avec une orientation alphabétique elles ne disent rien du vainqueur.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  CHAQUE CIRCUIT SEUL (ATP, WTA, Challenger 'CH'), appris sur ses seuls matchs 2018–2022, jugé UNE SEULE FOIS sur ses
  seuls matchs 2023 → juin 2026. Mesure : gain de log loss par match du candidat sur le témoin (témoin − candidat),
  sur TOUS les matchs jugés du circuit.
  RETENU sur un circuit seulement si, à la fois : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match ;
  gain de plus de 2 erreurs types ; même sens dans l'autre sens (témoin et candidat réappris sur 2023 → juin 2026,
  appliqués à 2018–2022 : le candidat y gagne aussi).
  ERREUR TYPE retenue pour la règle : la plus grande des deux — par match, et par semaine ISO (les matchs d'une même
  semaine partagent tournois et joueurs) ; les deux sont publiées.
  Matchs jugés : tous ceux du circuit sur la période, tableau principal (comme etude_grosses_erreurs.py), sans abandon
  ni forfait, sans compétition par équipes ; AUCUN plafond d'échantillon, et pas de condition sur les statistiques du
  match lui-même (l'étude d'origine l'exigeait ; c'est une information d'après match). L'ITF (femmes de l'archive,
  hommes du dépôt) ne sert que de donnée, jamais jugé.
  Priorité : hierarchie_service_retour. Les trois autres candidats sont jugés avec la même règle.
  POUR INFORMATION SEULEMENT (ne décide rien) : ce que la simulation simple apporte à la base (z_base → z_T).
  Rien n'entre dans l'algo par ce paquet. Un candidat retenu serait proposé à Lucas comme modèle fantôme sur son seul
  circuit.
Aucune cote, aucun nom de joueur : seuls des comptes, des coefficients et des log loss.

Usage : python simulateur/etude_evolutions_par_circuit.py /tmp/sackmann . [--lignes /tmp/x.pkl] [--mcp /tmp/mcp]
        (--lignes : garde les lignes construites, sans aucun résultat de jugement, pour ne pas refaire le rejeu ;
         --mcp : ajoute aux lignes les variables Match Charting, pour etude_charting_par_circuit.py)
Sortie : simulateur/rapport_evolutions_par_circuit.json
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
TOUR_TABLEAU = 4                                   # tableau principal, comme etude_grosses_erreurs.py
SIMULATION = 'service_retour'                      # champ de la simulation simple (dans le témoin)
SURFACES_NL = ('Clay', 'Grass')
ANTI_NL = (0, 1, 2)                                # variables « écart » du non linéaire (changent de signe avec le côté)
SORTIE = os.path.join(ICI, 'rapport_evolutions_par_circuit.json')
# Chiffres publiés par l'étude d'origine (circuits mélangés, Elo de recherche, échantillon plafonné), pour mémoire.
ANCIENS = {'hierarchie_service_retour': {'ATP': 0.0001, 'WTA': 0.0031, 'CH': -0.0001, 'matchs_juges_wta': 834},
           'non_lineaire_parcimonieux': {'ATP': 0.0005, 'WTA': -0.0017, 'CH': 0.0005}}


def candidats():
    """{candidat linéaire: [champs ajoutés au témoin]} — champs lus dans l'étude d'origine (import, pas de copie)."""
    import etude_evolutions as EV
    return {'hierarchie_service_retour': [EV.CHAMPS['hierarchie_service_retour']],
            'incertitude_dynamique': [EV.CHAMPS['incertitude_dynamique']],
            'hierarchie_et_incertitude': [EV.CHAMPS[c] for c in EV.CHAMPS]}


def _lg(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


# ------------------------------------------------------------------ ajustement et jugement
def pertes(z, y):
    """Log loss de chaque match pour le logit z du joueur « h » et l'issue y (1 si h gagne)."""
    z = np.clip(np.asarray(z, float), -40, 40)
    return np.logaddexp(0.0, -(2 * np.asarray(y, float) - 1) * z)


def ajuster(z, X, y, ridge=RIDGE, iterations=80):
    """β (unités de X) de z' = z + X·β : logistique à décalage fixe z, ridge sur les β standardisés par l'écart type
    (sans centrage ni constante). Renvoie (β, écarts types, convergé)."""
    X = np.asarray(X, float)
    z, y = np.asarray(z, float), np.asarray(y, float)
    if X.ndim != 2 or X.shape[1] == 0:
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
    z0, z1, y = np.asarray(z0, float), np.asarray(z1, float), np.asarray(y, float)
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
    return {'matchs': int(n), 'gain': round(g, 5), 'erreur_type': round(et, 5) if et is not None else None,
            'erreur_type_par_match': round(et_m, 5) if et_m is not None else None,
            'erreur_type_par_semaine': round(et_s, 5) if et_s is not None else None, 'semaines': w,
            'erreurs_types': round(g / et, 2) if et else None,
            'log_loss_temoin': round(float(pertes(z0, y).mean()), 5), 'log_loss': round(float(pertes(z1, y).mean()), 5),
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


def bloc(L, c, debut, fin, filtre=None):
    """Le bloc numpy d'un circuit et d'une période. Colonnes 'e:<champ>' = logit du champ − z_base."""
    R = [r for r in L if r['c'] == c and debut <= r['d'] < fin and (filtre is None or filtre(r))]
    B = {'n': len(R), 'z': np.array([r['z'] for r in R], float), 'y': np.array([r['y'] for r in R], float),
         'sem': [r['sem'] for r in R], 'lignes': R}
    for k in (sorted(R[0]['lg']) if R else []):
        B['e:' + k] = np.array([r['lg'][k] for r in R], float) - B['z']
    for k in (sorted(R[0].get('x') or {}) if R else []):
        B['x:' + k] = np.array([r['x'][k] for r in R], float)
    return B


def _X(B, colonnes):
    return np.column_stack([B[k] for k in colonnes]) if colonnes else np.zeros((B['n'], 0))


def temoin(A, cols_t=None):
    """Coefficients du témoin appris sur A, et la fonction qui donne son logit sur un bloc."""
    cols_t = ['e:' + SIMULATION] if cols_t is None else cols_t
    b, _, ok = ajuster(A['z'], _X(A, cols_t), A['y'])
    return b, ok, (lambda B: B['z'] + _X(B, cols_t) @ b)


def juger_lineaire(A, J, ajouts, cols_t=None):
    """A, J : blocs du circuit (appris, jugé). Témoin = base + cols_t ; candidat = base + cols_t + ajouts."""
    cols_t = ['e:' + SIMULATION] if cols_t is None else cols_t
    cols = cols_t + list(ajouts)
    noms = [k.split(':', 1)[1] for k in cols]

    def un_sens(X, Y):
        bt, okt, zt = temoin(X, cols_t)
        b, sd, ok = ajuster(X['z'], _X(X, cols), X['y'])
        zc = lambda B: B['z'] + _X(B, cols) @ b
        return {'bt': bt, 'b': b, 'sd': sd, 'ok': bool(ok and okt), 'dedans': gain(zt(X), zc(X), X['y'], X['sem']),
                'dehors': gain(zt(Y), zc(Y), Y['y'], Y['sem'])}

    s, i = un_sens(A, J), un_sens(J, A)
    retenu, raisons = decider(s['dehors'], i['dehors'])
    return {'variables_ajoutees_au_temoin': [k.split(':', 1)[1] for k in ajouts],
            'temoin_appris_2018_2022': {n: round(float(v), 4) for n, v in zip(noms, s['bt'])},
            'parametres_appris_2018_2022': {n: round(float(v), 4) for n, v in zip(noms, s['b'])},
            'parametres_standardises': {n: round(float(v * e), 4) for n, v, e in zip(noms, s['b'], s['sd'])},
            'converge': s['ok'], 'matchs_appris': int(A['n']), 'gain_dans_l_apprentissage': s['dedans'].get('gain'),
            'jugement_2023_2026': s['dehors'],
            'sens_inverse': {'parametres_appris_2023_2026': {n: round(float(v), 4) for n, v in zip(noms, i['b'])},
                             'converge': i['ok'], 'gain_sur_2018_2022': i['dehors']},
            'retenu': retenu, 'raisons': raisons}


# ------------------------------------------------------------------ non linéaire (arbres.py, réglages gelés)
def x_non_lineaire(r):
    """Variables de l'origine (etude_evolutions._x_non_lineaire) sans les indicatrices de circuit ; l'Elo de recherche
    y est remplacé par la base de production."""
    ze, zs = r['z'], r['lg'][SIMULATION]
    return [ze, zs, ze - zs, math.log1p(max(0.0, r['balles'])), math.log1p(max(0.0, r['matchs'])),
            float(r['surface'] == SURFACES_NL[0]), float(r['surface'] == SURFACES_NL[1]), float(r['bo'] == 5)]


def juger_non_lineaire(A, J):
    import arbres as AR

    def un_sens(X, Y):
        _, _, zt = temoin(X)
        ox, oy = zt(X), zt(Y)
        lignes = [(x_non_lineaire(r) if r['y'] else [-v if j in ANTI_NL else v for j, v in enumerate(x_non_lineaire(r))],
                   float(o if r['y'] else -o), ANTI_NL) for r, o in zip(X['lignes'], ox)]
        modele = AR.apprendre(*AR.symetriser(lignes))

        def z(B, off):
            return np.array([_lg(AR.predire_symetrique(modele, x_non_lineaire(r), float(o), ANTI_NL))
                             for r, o in zip(B['lignes'], off)])
        return {'dedans': gain(ox, z(X, ox), X['y'], X['sem']), 'dehors': gain(oy, z(Y, oy), Y['y'], Y['sem'])}

    s, i = un_sens(A, J), un_sens(J, A)
    retenu, raisons = decider(s['dehors'], i['dehors'])
    return {'parametres': {'profondeur': AR.PROFONDEUR, 'tours': AR.TOURS, 'pas': AR.PAS, 'feuille_min': AR.FEUILLE_MIN,
                           'seuils': AR.N_SEUILS, 'depart': 'témoin du circuit'},
            'variables': ['logit_base', 'logit_service_retour', 'desaccord_signe', 'documentation_balles',
                          'documentation_matchs', 'terre', 'gazon', 'format'],
            'matchs_appris': int(A['n']), 'gain_dans_l_apprentissage': s['dedans'].get('gain'),
            'jugement_2023_2026': s['dehors'], 'sens_inverse': {'gain_sur_2018_2022': i['dehors']},
            'retenu': retenu, 'raisons': raisons}


def analyser(L, C=None, non_lineaire=True, journal=None):
    """{circuit: {'candidats': {candidat: jugement}, …}} — chaque circuit seul."""
    C = C or candidats()
    out = {}
    for c in CIRCUITS:
        A, J = bloc(L, c, DEBUT, COUPURE), bloc(L, c, COUPURE, FIN)
        B = {'matchs_appris': A['n'], 'matchs_juges': J['n']}
        out[c] = B
        if A['n'] < 50 or J['n'] < 50:
            B['note'] = 'trop peu de matchs'
            continue
        bt, _, zt = temoin(A)
        B['log_loss_base_2023_2026'] = round(float(pertes(J['z'], J['y']).mean()), 5)
        B['log_loss_temoin_2023_2026'] = round(float(pertes(zt(J), J['y']).mean()), 5)
        i = gain(J['z'], zt(J), J['y'], J['sem'])
        B['information_simulation_dans_le_temoin'] = {'gamma_appris_2018_2022': round(float(bt[0]), 4), 'gain_sur_la_base': i['gain'],
                                                      'erreur_type': i['erreur_type'], 'ne_decide_rien': True}
        B['candidats'] = {nom: juger_lineaire(A, J, ['e:' + k for k in champs]) for nom, champs in C.items()}
        if non_lineaire:
            t0 = time.time()
            B['candidats']['non_lineaire_parcimonieux'] = juger_non_lineaire(A, J)
            if journal:
                journal(f'  non linéaire {c} : {round(time.time() - t0)} s')
    return out


# ------------------------------------------------------------------ rejeu : base de production + variables d'origine
def reglages_en_place(racine):
    """({circuit: pente Grand Chelem}, {circuit: β changement de surface}, {circuit: (β retour court, β retour long)})."""
    import etude_signaux_reappris as ESR
    import pronostics_du_jour as PJ
    _, gc = ESR.pentes_en_place(racine)
    return ({c: gc.get(c) for c in CIRCUITS if gc.get(c)}, {c: float(PJ.BETA_CHANGEMENT_SURFACE[c]) for c in CIRCUITS},
            {c: tuple(float(v) for v in PJ.BETA_RETOUR_ABSENCE[c]) for c in CIRCUITS})


def base_production(M, racine, reglages):
    """{id du match: z_base vu du vainqueur} pour les matchs jugés. Elo de production lu avant le match (comme
    etude_grosses_erreurs.rejeu), mis à jour après chaque match ; pente Grand Chelem, changement de surface, retour
    d'absence ajoutés."""
    import backtest_pronostic as BP
    import elo as E
    import etude_changement_surface as ECS
    import etude_poids_surface_experience as EPS
    import etude_retour_absence as ERA
    gc, b_cs, b_ra = reglages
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
        if (c in CIRCUITS and DEBUT <= d < FIN and not m.get('abandon') and m.get('niveau') != 'D'
                and int(m.get('tour') or 0) >= TOUR_TABLEAU):
            ln = EPS.ligne_depuis_elo(el, c, d, g, p, s)
            z = _lg(EPS.p_ligne(ln, el.poids_surface, 0))
            if m.get('niveau') == 'G' and c in gc:
                z *= gc[c]
            xa = ERA.variables(rt.etat(g, d), rt.etat(p, d))
            z += b_cs[c] * (su.nouveau(g, d, s) - su.nouveau(p, d, s)) + b_ra[c][0] * xa[0] + b_ra[c][1] * xa[1]
            out[id(m)] = z
        su.jouer(g, d, s)
        su.jouer(p, d, s)
        rt.jouer(g, d)
        rt.jouer(p, d)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return out


def ligne(row, z_vainqueur, champs, variables_mcp=()):
    """Ligne compacte orientée comme l'étude d'origine (h = premier identifiant dans l'ordre alphabétique)."""
    y = int(row['y'])
    out = {'c': row['circuit'], 'd': row['date'], 'sem': row['semaine'], 'y': y, 'z': z_vainqueur if y else -z_vainqueur,
           'lg': {k: _lg(row[k]) for k in champs}, 'balles': float(row['documentation_balles']),
           'matchs': float(row['documentation_matchs']), 'surface': row['surface'], 'bo': row['bo']}
    if variables_mcp:
        out['x'] = {k: float(row[k]) for k in variables_mcp}
        out['couvert'] = bool(row['mcp_deux_joueurs_couverts'])
    return out


def construire(archive, racine, mcp=None, variables_mcp=(), journal=print):
    """Lignes de l'étude : base de production (rejeu complet) + variables de l'étude d'origine (une passe). Avec mcp
    (dossier du Match Charting Project), les lignes portent aussi variables_mcp et la couverture des deux joueurs."""
    import etude_depart_itf as ED
    import pistes_observations as PO
    t0 = time.time()
    M, n_itf = ED.matchs(archive, racine)
    reglages = reglages_en_place(racine)
    Z = base_production(M, racine, reglages)
    journal(f'rejeu de production : {len(M)} matchs dont {n_itf} ITF hommes ; {len(Z)} à juger ({round(time.time() - t0)} s)')
    sack = [m for m in M if m['circuit'] != 'ITFH']             # les variables d'origine ne connaissent que l'archive
    charting, n_chartes = None, 0
    if mcp:
        import charting as CH
        donnees_mcp = CH.charger(mcp)
        if not donnees_mcp:
            raise SystemExit('Aucune donnée Match Charting lisible : aucune évaluation et aucune imputation.')
        charting, n_chartes = CH.Charting(donnees_mcp), len(donnees_mcp)
    rows = PO.observations(sack, set(Z), evolutions=True, charting=charting)
    ordre = sorted((m for m in sack if id(m) in Z), key=lambda x: (x['date'], x.get('tour', 0), x.get('num', 0)))
    if len(ordre) != len(rows) or any(PO.cle_match(m) != r['uid'] for m, r in zip(ordre, rows)):
        raise SystemExit('::error::les observations ne sont pas alignées sur le rejeu de production')
    champs = sorted({SIMULATION} | {k for v in candidats().values() for k in v})
    L = [ligne(r, Z[id(m)], champs, variables_mcp if mcp else ()) for m, r in zip(ordre, rows)]
    journal(f"variables d'origine : {len(L)} lignes ({round(time.time() - t0)} s)")
    meta = {'matchs_rejoues': len(M), 'itf_hommes_dans_le_rejeu': n_itf, 'lignes': len(L),
            'pente_grand_chelem': reglages[0], 'beta_changement_surface': reglages[1],
            'beta_retour_absence_court_long': {c: list(v) for c, v in reglages[2].items()},
            'joueurs_chartes': n_chartes, 'duree_construction_s': round(time.time() - t0)}
    return L, meta


def lire_ou_construire(argv, variables_mcp=()):
    """(lignes, meta) : relues dans le fichier --lignes s'il existe, sinon construites (et gardées si --lignes)."""
    opt = {k: argv[argv.index(k) + 1] for k in ('--lignes', '--mcp') if k in argv}
    args = [a for a in argv[1:] if not a.startswith('--') and a not in opt.values()]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    cache = opt.get('--lignes')
    if cache and os.path.exists(cache):
        with open(cache, 'rb') as f:
            L, meta = pickle.load(f)
        if not variables_mcp or (L and 'x' in L[0]):
            return L, meta
    L, meta = construire(archive, racine, opt.get('--mcp'), variables_mcp)
    if cache:
        with open(cache, 'wb') as f:
            pickle.dump((L, meta), f)
    return L, meta


def fr(v):
    return 'n.d.' if v is None else f'{v:+.4f}'.replace('.', ',')


def main(argv):
    vm = ()
    if '--mcp' in argv:
        import etude_charting as EC
        vm = tuple(EC.VARIABLES)
    L, meta = lire_ou_construire(argv, vm)
    if '--construire-seulement' in argv:
        return 0
    if not L:
        print('::error::aucune ligne')
        return 1
    R = analyser(L, non_lineaire='--sans-non-lineaire' not in argv, journal=print)
    retenus = []
    for c in CIRCUITS:
        B = R[c]
        print(f"== {NOM_CIRCUIT[c]} : appris {B.get('matchs_appris')}, jugés {B.get('matchs_juges')}")
        for nom, v in (B.get('candidats') or {}).items():
            j, i = v['jugement_2023_2026'], v['sens_inverse']['gain_sur_2018_2022']
            print(f"  {nom:28s} gain {fr(j.get('gain'))} ± {fr(j.get('erreur_type'))} · sens inverse {fr(i.get('gain'))} "
                  f"± {fr(i.get('erreur_type'))} · retenu : {v['retenu']} {v['raisons']}")
            if v['retenu']:
                retenus.append(f'{nom} ({NOM_CIRCUIT[c]})')
    verdict = (('retenu par la règle, proposé à Lucas comme modèle fantôme sur le circuit seul : ' + ', '.join(retenus)) if retenus
               else "rien de retenu : aucun candidat ne passe la règle sur un circuit seul ; l'algo ne change pas")
    print('Verdict :', verdict)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': 'RÈGLE ÉCRITE' + __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].rstrip(),
           'source': 'archive Jeff Sackmann, CC BY-NC-SA 4.0, usage non commercial et attribution requis',
           'periodes': {'appris': [DEBUT.isoformat(), COUPURE.isoformat()], 'juge': [COUPURE.isoformat(), FIN.isoformat()]},
           'base': ("Elo de production (elo.de_production) mis à jour après chaque match, pente Grand Chelem du circuit, "
                    "signaux « changement de surface » et « retour d'absence » de la production"),
           'temoin': 'base + γ · (logit de la simulation service–retour simple − base), γ appris sur le circuit',
           'construction': {k: v for k, v in meta.items() if k != 'joueurs_chartes'},
           'candidats': {**candidats(), 'non_lineaire_parcimonieux': 'arbres.py, réglages gelés'},
           'anciens_chiffres_circuits_melanges': ANCIENS, 'circuits': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
