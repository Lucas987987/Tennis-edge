#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_calendrier_ch_itf.py — LE CALENDRIER EN CHALLENGER, RECALCULÉ EN COMPTANT LES MATCHS ITF HOMMES
(03/12/2026, paquet 675, suite de etude_pistes_par_circuit.py, paquet 674).

D'OÙ VIENT LA QUESTION. Le paquet 674 n'a retenu qu'une famille sur un circuit seul : le calendrier en Challenger
(gain +0,0015 ± 0,0004 jugé 2023 → juin 2026, sens inverse +0,0026). Doute : ses variables (repos, matchs et minutes
des 7 / 14 derniers jours, durée du dernier match, absences de 30 / 60 / 90 jours…) sont calculées sur l'archive seule,
qui ne contient pas l'ITF hommes ; un joueur qui alterne Futures et Challenger y paraît « au repos ». Le gain par année
baisse à mesure que l'Elo voit l'ITF (2023 +0,0013, 2024 +0,0030, 2025 +0,0012, 2026 −0,0002). Décision de Lucas :
recalculer le calendrier en comptant les matchs ITF puis, si ça tient, le suivre en fantôme.

CE QUE FAIT L'ÉTUDE.
  BASE : exactement celle du paquet 674 (etude_pistes_par_circuit.base_production, importée) : Elo de production lu
  AVANT / mis à jour APRÈS chaque match (archive depuis 2012 + ITF hommes du dépôt), pentes en place, signaux de
  calendrier en production sur le circuit (changement de surface, retour d'absence, âge).
  VARIABLES : les 14 de etude_pistes.FAMILLES['calendrier_fatigue_absence'], calculées par la fonction d'origine
  (variables_pre_match.HistoriquePreMatch.calendrier, importée ; résultats versés au changement de date), en trois
  versions SUR EXACTEMENT LES MÊMES MATCHS :
    'sans_itf_674'  : archive seule, joueurs repérés par l'identifiant de l'archive — le calcul du paquet 674 ;
    'sans_itf'      : archive seule, joueurs repérés par la clé du nom (elo.cle) — contrôle du changement de repérage ;
    'avec_itf'      : archive + résultats ITF hommes du dépôt (etude_depart_itf.matchs), clé du nom — LA VERSION JUGÉE.
  (L'ITF femmes est déjà dans l'archive : les trois versions le comptent.)
  CANDIDAT, ajustement, erreurs types, décision : les fonctions du paquet 674 (ajuster, gain, decider), importées.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  CHALLENGER SEUL. Le calendrier AVEC ITF est appris sur les seuls matchs Challenger 2018–2022 et jugé UNE SEULE FOIS
  sur les seuls matchs Challenger 2023 → juin 2026.
  RETENU seulement si, à la fois : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match (sur TOUS les
  matchs jugés) ; gain de plus de 2 erreurs types — la plus grande des deux : par match, et par semaine ISO ; même sens
  dans l'autre sens (réappris sur 2023 → juin 2026, appliqué à 2018–2022, y gagne aussi).
  PUBLIÉ AUSSI : le gain par année (2023, 2024, 2025, 2026) ; la version SANS ITF sur exactement les mêmes matchs
  (les deux repérages) ; l'écart apparié avec ITF − sans ITF et son erreur type.
  ATP et WTA : mêmes calculs, EN INFORMATION SEULEMENT (aucune décision).
  COMMENT UN MATCH ITF ENTRE DANS LE CALENDRIER (fixé avant le calcul) :
    - DATE : l'archive date chaque match du début de son tournoi (le lundi). Pour rester sur la même échelle, un
      match ITF est daté du lundi de la semaine ISO du jour médian de son tournoi (matchs du même tournoi regroupés ;
      un écart de plus de 4 jours ouvre un autre tournoi). Il devient visible, comme tout résultat, au changement de date.
    - DURÉE : les résultats ITF n'ont pas de durée. Elle est estimée : jeux du match × minutes par jeu médianes des
      matchs Challenger complets 2018–2022 de l'archive. Elle sert aux minutes des 7 / 14 jours et à la durée du
      dernier match. Un match ITF sans score n'a pas de durée (0 minute dans les sommes, durée du dernier match
      neutre = 0), comme un match de l'archive sans durée.
    - TOURNOI : l'identifiant du tournoi ITF (compte dans les tournois des 14 jours et l'enchaînement) ;
      FORMAT : 2 sets gagnants ; SURFACE : celle de la fiche ; abandons comptés (le joueur a joué), forfaits non.
  FAIT CONNU AVANT LE CALCUL ET DIT ICI : le dépôt n'a les résultats ITF hommes QUE DEPUIS JUIN 2024. Sur 2018–2022
  la version avec ITF est donc la même que la version sans ITF (mêmes coefficients appris) ; la différence ne joue que
  sur les matchs jugés depuis juin 2024. La règle est appliquée telle quelle ; pour information seulement, le jugement
  est aussi publié coupé en deux (avant juin 2024 / depuis juin 2024), avec la part des matchs dont une variable change.
  POUR INFORMATION SEULEMENT : la variante « durée ITF inconnue » (aucune estimation : 0 minute dans les sommes, durée
  du dernier match neutre) ; les coefficients réappris sur juin 2024 → juin 2026 (là où l'ITF est vu).
  SI RETENU : les coefficients réappris sur tout le Challenger 2018 → juin 2026 sont publiés pour un futur fantôme.
  Rien n'entre dans l'algo par ce paquet.
Aucune cote, aucun nom de joueur : seuls des comptes, des coefficients et des log loss.

Usage : python simulateur/etude_calendrier_ch_itf.py /tmp/sackmann . [--lignes /tmp/lignes_675.pkl]
Sortie : simulateur/rapport_calendrier_ch_itf.json
"""
import datetime as dt
import json
import os
import pickle
import statistics
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_pistes_par_circuit as EP  # noqa: E402

PAQUET = 675
CIRCUIT_JUGE = 'CH'
CIRCUITS_INFORMATION = ('ATP', 'WTA')
DEBUT, COUPURE, FIN = EP.DEBUT, EP.COUPURE, EP.FIN
DEBUT_ITF = dt.date(2024, 6, 1)                      # premiers résultats ITF hommes du dépôt
FAMILLE = 'calendrier_fatigue_absence'
VERSIONS = ('sans_itf_674', 'sans_itf', 'avec_itf', 'avec_itf_duree_inconnue')
JUGEE = 'avec_itf'
ECART_TOURNOI_J = 4
SORTIE = os.path.join(ICI, 'rapport_calendrier_ch_itf.json')
REFERENCE_674 = {'gain': 0.00154, 'erreur_type': 0.00044, 'sens_inverse': 0.0026,
                 'par_annee': {'2023': 0.00129, '2024': 0.00297, '2025': 0.0012, '2026': -0.00017}}


def variables():
    import etude_pistes as EPI
    return list(EPI.FAMILLES[FAMILLE])


def lundi(jour):
    return jour - dt.timedelta(days=jour.weekday())


# ------------------------------------------------------------------ les matchs ITF mis à l'échelle de l'archive
def debuts_tournois(fiches):
    """{identifiant du match: (lundi de début du tournoi, identifiant du tournoi)} depuis les fiches ITF brutes
    ({'id', 'jour', 'tournoi_id'}). Tournoi = même identifiant, jours séparés de 4 jours au plus."""
    par = {}
    for r in fiches:
        try:
            j = dt.date.fromisoformat(str(r.get('jour')))
        except ValueError:
            continue
        if r.get('id') is None:
            continue
        par.setdefault(r.get('tournoi_id'), []).append((j, r['id']))
    out = {}
    for t, lignes in par.items():
        lignes.sort(key=lambda x: x[0])
        if t is None:                                   # sans tournoi connu : chaque match seul
            for j, i in lignes:
                out[i] = (lundi(j), '')
            continue
        groupe = []
        for x in lignes + [None]:
            if x is None or (groupe and (x[0] - groupe[-1][0]).days > ECART_TOURNOI_J):
                jours = sorted(g[0] for g in groupe)
                d = lundi(jours[(len(jours) - 1) // 2])
                for _, i in groupe:
                    out[i] = (d, f'itf:{t}')
                groupe = []
            if x is not None:
                groupe.append(x)
    return out


def minutes_par_jeu(M):
    """Médiane des minutes par jeu des matchs Challenger complets 2018–2022 de l'archive (pour estimer la durée ITF)."""
    v = []
    for m in M:
        if m['circuit'] == 'CH' and DEBUT <= m['date'] < COUPURE and m.get('complet') and not m.get('abandon') and m.get('minutes'):
            jeux = sum(a + b for a, b in (m.get('sets') or []))
            if jeux >= 12:
                v.append(m['minutes'] / jeux)
    return statistics.median(v) if v else None


def match_itf_a_l_echelle(m, debuts, par_jeu):
    """Copie d'un match ITF pour le calendrier : daté du début de son tournoi, durée estimée par les jeux (None si
    par_jeu est None ou sans score)."""
    d, tournoi = debuts.get(m.get('id'), (lundi(m['date']), ''))
    jeux = sum(a + b for a, b in (m.get('sets') or []) if a is not None and b is not None)
    sets = [(a, b) for a, b in (m.get('sets') or []) if a is not None and b is not None]
    return dict(m, date=d, sets=sets, bo=3, tournoi_base=tournoi, tournoi=tournoi, num=m['date'].toordinal(), tour=0,
                minutes=(int(round(par_jeu * jeux)) if par_jeu and jeux else None))


# ------------------------------------------------------------------ la passe de calendrier (fonction d'origine)
def calendrier(M, choisis, cle, noms_variables):
    """{id du match: {variable: valeur}} pour les matchs de `choisis`, vus du premier identifiant d'archive dans l'ordre
    alphabétique (orientation du paquet 674). M : matchs dans le calendrier ; cle(m) -> (repère du gagnant, repère du
    perdant) ou None (match ignoré). Résultats versés au changement de date, comme pistes_observations.observations."""
    import variables_pre_match as VP
    hist = VP.HistoriquePreMatch()
    veille, jour, out = [], None, {}
    for m in sorted(M, key=lambda x: (x['date'], x.get('tour', 0), x.get('num', 0))):
        k = cle(m)
        if k is None:
            continue
        if jour != m['date']:
            for ancien in veille:
                hist.ajouter(ancien)
            veille, jour = [], m['date']
        kg, kp = k
        if id(m) in choisis:
            kh, ka = (kg, kp) if m['gagnant'] <= m['perdant'] else (kp, kg)
            x = hist.calendrier(m, kh, ka)
            out[id(m)] = {v: float(x[v]) for v in noms_variables}
        veille.append(dict(m, gagnant=kg, perdant=kp))
    return out


def cle_archive(m):
    return (m['gagnant'], m['perdant'])


def cle_nom(m):
    import elo as E
    g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
    return (g, p) if g and p and g != p else None


def construire(archive, racine, journal=print):
    """Lignes {'c', 'd', 'sem', 'y', 'z', 'x': {version: {variable: valeur}}} et les comptes de construction."""
    import etude_age as EA
    import etude_depart_itf as ED
    import pistes_observations as PO
    import styles_joueurs as ST
    sys.path.insert(0, os.path.join(racine, 'scripts'))
    import resultats_itf as RI
    t0 = time.time()
    M, n_itf = ED.matchs(archive, racine)
    betas, tout = EP.signaux_en_place(racine)
    Z = EP.base_production(M, racine, EA.naissances(archive), betas)
    journal(f'base de production : {len(M)} matchs dont {n_itf} ITF hommes ; {len(Z)} à juger ({round(time.time() - t0)} s)')
    sack = [m for m in M if m['circuit'] != 'ITFH']
    itf = [m for m in M if m['circuit'] == 'ITFH']
    vus, doubles = set(), set()
    for m in sack:                                       # comme le paquet 674 : une clé ambiguë n'est pas jugée
        if id(m) in Z:
            u = PO.cle_match(m)
            (doubles if u in vus else vus).add(u)
    choisis = {id(m) for m in sack if id(m) in Z and PO.cle_match(m) not in doubles and m['circuit'] in EP.CIRCUITS}
    debuts = debuts_tournois(RI.lire_tout(racine))
    par_jeu = minutes_par_jeu(sack)
    V = variables()
    X = {'sans_itf_674': calendrier(sack, choisis, cle_archive, V),
         'sans_itf': calendrier(sack, choisis, cle_nom, V),
         'avec_itf': calendrier(sack + [match_itf_a_l_echelle(m, debuts, par_jeu) for m in itf], choisis, cle_nom, V),
         'avec_itf_duree_inconnue': calendrier(sack + [match_itf_a_l_echelle(m, debuts, None) for m in itf], choisis, cle_nom, V)}
    journal(f'calendriers : {len(choisis)} matchs, {len(X)} versions ({round(time.time() - t0)} s)')
    L = []
    for m in sack:
        i = id(m)
        if i not in choisis or any(i not in X[v] for v in X):
            continue
        y = int(m['gagnant'] <= m['perdant'])
        L.append({'c': m['circuit'], 'd': m['date'], 'sem': ST._semaine(m['date']), 'y': y, 'z': Z[i] if y else -Z[i],
                  'x': {v: X[v][i] for v in X}})
    import elo as E
    joueurs_ch = {k for m in sack if m['circuit'] == 'CH' and m['date'] >= DEBUT_ITF for k in (E.cle(m.get('nom_g')), E.cle(m.get('nom_p')))}
    lies = sum((E.cle(m.get('nom_g')) in joueurs_ch) + (E.cle(m.get('nom_p')) in joueurs_ch) for m in itf)
    meta = {'matchs_rejoues': len(M), 'itf_hommes': n_itf, 'lignes': len(L), 'cles_ambigues_ecartees': len(doubles),
            'premier_jour_itf': min((m['date'] for m in itf), default=None), 'dernier_jour_itf': max((m['date'] for m in itf), default=None),
            'fin_de_l_archive': max(m['date'] for m in sack),
            'itf_rattaches_a_un_tournoi': sum(1 for m in itf if debuts.get(m.get('id'), (None, ''))[1]),
            'minutes_par_jeu_challenger_2018_2022': round(par_jeu, 3) if par_jeu else None,
            'participations_itf': 2 * len(itf),
            'participations_itf_d_un_joueur_vu_en_challenger_depuis_juin_2024': lies,
            'betas_calendrier_en_place': betas, 'signaux_en_place_par_circuit': tout,
            'duree_construction_s': round(time.time() - t0)}
    for k in ('premier_jour_itf', 'dernier_jour_itf', 'fin_de_l_archive'):
        meta[k] = meta[k].isoformat() if meta[k] else None
    return L, meta


# ------------------------------------------------------------------ jugement (fonctions du paquet 674)
def lignes_version(L, version):
    """Les lignes au format du paquet 674 pour une version des variables."""
    return [{'c': r['c'], 'd': r['d'], 'sem': r['sem'], 'y': r['y'], 'z': r['z'], 'sim': 0.0, 'x': r['x'][version]} for r in L]


def _court(g):
    return {k: g.get(k) for k in ('matchs', 'gain', 'erreur_type', 'erreurs_types')}


def _sous(B, k):
    return {'z': B['z'][k], 'y': B['y'][k], 'sem': [s for s, ok in zip(B['sem'], k) if ok]}


def juger_version(L, c, version, V):
    """Jugement d'une version sur un circuit : règle du paquet 674, gain par année, coupe avant / depuis juin 2024."""
    Lv = lignes_version(L, version)
    A, J = EP.bloc(Lv, c, DEBUT, COUPURE), EP.bloc(Lv, c, COUPURE, FIN)
    if len(A['y']) < 50 or len(J['y']) < 50:
        return {'matchs_appris': int(len(A['y'])), 'matchs_juges': int(len(J['y'])), 'note': 'trop peu de matchs'}, None
    out = EP.juger_famille(A, J, V, avec_simulation=False, diagnostics=False)
    b = np.array([out_b for out_b in EP.ajuster(A['z'], np.column_stack([A['X'][v] for v in V]), A['y'])[0]])
    z1 = J['z'] + np.column_stack([J['X'][v] for v in V]) @ b
    out['gain_par_annee'] = EP.par_annee(J, z1)
    dates = np.array([r['d'] >= DEBUT_ITF for r in Lv if r['c'] == c and COUPURE <= r['d'] < FIN])
    out['information_coupe_juin_2024'] = {}
    for nom, k in (('avant_juin_2024', ~dates), ('depuis_juin_2024', dates)):
        if k.sum() > 1:
            s = _sous(J, k)
            out['information_coupe_juin_2024'][nom] = _court(EP.gain(s['z'], z1[k], s['y'], s['sem']))
    return out, z1


def comparer(L, c, V, z_sans, z_avec):
    """Écart apparié avec ITF − sans ITF sur les matchs jugés du circuit, et part des matchs dont une variable change."""
    R = [r for r in L if r['c'] == c and COUPURE <= r['d'] < FIN]
    y, sem = np.array([r['y'] for r in R], float), [r['sem'] for r in R]
    change = np.array([any(abs(r['x']['avec_itf'][v] - r['x']['sans_itf'][v]) > 1e-12 for v in V) for r in R])
    depuis = np.array([r['d'] >= DEBUT_ITF for r in R])
    out = {'avec_itf_moins_sans_itf': _court(EP.gain(z_sans, z_avec, y, sem)),
           'matchs_dont_une_variable_change': int(change.sum()), 'part': round(float(change.mean()), 4),
           'part_depuis_juin_2024': round(float(change[depuis].mean()), 4) if depuis.any() else None,
           'part_avant_juin_2024': round(float(change[~depuis].mean()), 4) if (~depuis).any() else None}
    if change.sum() > 1:
        out['sur_les_matchs_qui_changent'] = {
            'avec_itf_moins_sans_itf': _court(EP.gain(z_sans[change], z_avec[change], y[change], [s for s, ok in zip(sem, change) if ok]))}
    return out


def reapprendre(L, c, version, V, debut, fin):
    Lv = lignes_version(L, version)
    B = EP.bloc(Lv, c, debut, fin)
    if len(B['y']) < 50:
        return None
    X = np.column_stack([B['X'][v] for v in V])
    b, sd, ok = EP.ajuster(B['z'], X, B['y'])
    return {'matchs': int(len(B['y'])), 'converge': bool(ok), 'periode': [debut.isoformat(), fin.isoformat()],
            'coefficients': {v: round(float(x), 5) for v, x in zip(V, b)},
            'ecarts_types_des_variables': {v: round(float(s), 5) for v, s in zip(V, sd)},
            'gain_dans_l_apprentissage': EP.gain(B['z'], B['z'] + X @ b, B['y'], B['sem']).get('gain')}


def analyser(L, V=None):
    V = V or variables()
    out = {}
    for c in (CIRCUIT_JUGE,) + CIRCUITS_INFORMATION:
        B, Zs = {}, {}
        for version in VERSIONS:
            B[version], Zs[version] = juger_version(L, c, version, V)
        if Zs.get('sans_itf') is not None and Zs.get(JUGEE) is not None:
            B['comparaison'] = comparer(L, c, V, Zs['sans_itf'], Zs[JUGEE])
        if c != CIRCUIT_JUGE:                              # information : aucune décision
            for version in VERSIONS:
                B[version].pop('retenu', None), B[version].pop('raisons', None)
            B['pour_information'] = 'aucune décision sur ce circuit'
        else:
            B['information_reappris_depuis_juin_2024'] = reapprendre(L, c, JUGEE, V, DEBUT_ITF, FIN)
            if B[JUGEE].get('retenu'):
                B['coefficients_pour_un_fantome_2018_2026'] = reapprendre(L, c, JUGEE, V, DEBUT, FIN)
        out[c] = B
    return out


def controle_674(L, cache):
    """Les variables 'sans_itf_674' et la base redonnent-elles les lignes gardées par le paquet 674 ?"""
    if not cache or not os.path.exists(cache):
        return {'fait': False}
    with open(cache, 'rb') as f:
        L0, _ = pickle.load(f)
    V = variables()
    a = sorted((r['c'], r['d'], r['y'], round(r['z'], 6)) + tuple(round(r['x'][v], 6) for v in V) for r in L0)
    b = sorted((r['c'], r['d'], r['y'], round(r['z'], 6)) + tuple(round(r['x']['sans_itf_674'][v], 6) for v in V) for r in L)
    return {'fait': True, 'lignes_674': len(a), 'lignes_675': len(b), 'identiques': a == b}


def fr(v, signe=True):
    return 'n.d.' if v is None else (f'{v:+.4f}' if signe else f'{v:.4f}').replace('.', ',')


def main(argv):
    cache = argv[argv.index('--lignes') + 1] if '--lignes' in argv else None
    c674 = argv[argv.index('--lignes-674') + 1] if '--lignes-674' in argv else '/tmp/lignes_674.pkl'
    args = [a for a in argv[1:] if not a.startswith('--') and a not in (cache, c674)]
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
    if not L:
        print('::error::aucune ligne')
        return 1
    V = variables()
    R = analyser(L, V)
    ctl = controle_674(L, c674)
    print('contrôle 674 :', ctl)
    for c in (CIRCUIT_JUGE,) + CIRCUITS_INFORMATION:
        print(f'== {EP.NOM_CIRCUIT[c]}' + ('' if c == CIRCUIT_JUGE else ' (information)'))
        for version in VERSIONS:
            v = R[c][version]
            if 'jugement_2023_2026' not in v:
                print(f'  {version:26s} {v}')
                continue
            j, i = v['jugement_2023_2026'], v['sens_inverse']['gain_sur_2018_2022']
            print(f"  {version:26s} gain {fr(j.get('gain'))} ± {fr(j.get('erreur_type'), False)} ({j.get('matchs')} matchs) · sens inverse "
                  f"{fr(i.get('gain'))} ± {fr(i.get('erreur_type'), False)} · par année {{}} · coupe {{}}".format(
                      {a: t['gain'] for a, t in v['gain_par_annee'].items()},
                      {a: t['gain'] for a, t in v['information_coupe_juin_2024'].items()})
                  + (f" · retenu : {v['retenu']} {v['raisons']}" if 'retenu' in v else ''))
        print('  comparaison :', R[c].get('comparaison'))
    ch = R[CIRCUIT_JUGE][JUGEE]
    retenu = bool(ch.get('retenu'))
    verdict = ('RETENU par la règle : le calendrier avec ITF en Challenger, proposé à Lucas comme modèle fantôme' if retenu
               else 'NON RETENU : le calendrier avec ITF ne passe pas la règle en Challenger (' + ' ; '.join(ch.get('raisons') or [ch.get('note', '')]) + ")")
    print('Verdict :', verdict)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': 'RÈGLE ÉCRITE' + __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].rstrip(),
           'source': 'archive Jeff Sackmann, CC BY-NC-SA 4.0, usage non commercial et attribution requis ; résultats ITF hommes du dépôt',
           'periodes': {'appris': [DEBUT.isoformat(), COUPURE.isoformat()], 'juge': [COUPURE.isoformat(), FIN.isoformat()],
                        'itf_hommes_disponible_depuis': DEBUT_ITF.isoformat()},
           'base': ("Elo de production (elo.de_production) mis à jour après chaque match, pentes en place (format du match, "
                    "Grand Chelem), signaux de calendrier en production sur le circuit — la base du paquet 674"),
           'versions': {'sans_itf_674': "archive seule, identifiant de l'archive (calcul du paquet 674)",
                        'sans_itf': 'archive seule, clé du nom (contrôle du repérage)',
                        'avec_itf': 'archive + ITF hommes, clé du nom, durée ITF estimée par les jeux — LA VERSION JUGÉE',
                        'avec_itf_duree_inconnue': 'archive + ITF hommes, durée ITF inconnue (information)'},
           'variables': V, 'construction': meta, 'controle_du_paquet_674': ctl, 'reference_paquet_674_challenger': REFERENCE_674,
           'circuit_juge': CIRCUIT_JUGE, 'circuits': R, 'retenu': retenu, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
