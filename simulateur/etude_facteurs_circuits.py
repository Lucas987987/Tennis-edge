#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_facteurs_circuits.py — LES FACTEURS DE LA SIMULATION, REJUGÉS CIRCUIT PAR CIRCUIT SUR NOS FEUILLES DEPUIS 2023
(06/12/2026, paquet 721, Lucas : « Oui fais 1 puis 2 puis 3 »).

POURQUOI. simulateur/facteurs.py décale les points de service de la simulation avec 17 groupes de facteurs (forme et
fatigue, vitesse du court, gaucher / taille, points importants, styles, face-à-face, conditions, contexte du tournoi,
pression, durée, densité de l'air, voyage, matchup, dotation, adversaires communs, profil, blessure, charting).
Chaque lundi, chaque groupe est appris sur les feuilles depuis juin 2026 et JUGÉ SUR LES 6 DERNIÈRES SEMAINES
(ATP : environ 300 matchs) avec une règle souple : il entre s'il améliore la vraisemblance des points et ne dégrade pas
le vainqueur de plus de 0,001. Résultat : 15 groupes sur 17 en place. C'est loin de la règle des études (≥ 1 000 cas,
gain ≥ 0,001, > 2 erreurs types, même sens sur deux périodes). Depuis le paquet 493, nos feuilles remontent à 2023
(ATP, WTA) et 2024 (Challenger) : on peut enfin juger chaque groupe sur des milliers de matchs, circuit par circuit.

DONNÉES. Nos feuilles TennisApi : les feuilles anciennes (2023 → mai 2026, paquet 493) + feuilles/ (juin 2026 →), sans
doublon d'identifiant. Base de chaque match = modèle ajusté aux adversaires au 1er du mois (comme la production),
variables point-in-time (facteurs.avec_variables : rien après le match). Avant 2023, l'archive (ATP, WTA ; Challenger
avant 2024) ne sert qu'à l'historique des joueurs (balles de break, face-à-face, abandons).

RÈGLE ÉCRITE LE 06/12/2026, AVANT TOUT RÉSULTAT, POUR CHAQUE CIRCUIT (ATP, WTA, Challenger) ET CHAQUE GROUPE :
  apprentissage : matchs de 2023 et 2024 du circuit (Challenger : 2024 seul) ;
  jugement, UNE SEULE FOIS : matchs du circuit depuis le 01/01/2025 (moitiés : 2025, puis 2026).
  Mesures sur le jugement, contre la simulation sans facteur (base ajustée aux adversaires) :
    V = gain de log loss du VAINQUEUR (simulation pure), par match ;
    P = gain de perte moyenne par point des points touchés par le groupe (service, aces, balles de break), par match.
  GARDÉ « VAINQUEUR » si ≥ 1 000 matchs jugés, V ≥ 0,001, V ≥ 2 erreurs types, V > 0 sur 2025 ET sur 2026 ;
  GARDÉ « SCÉNARIO » sinon, si P ≥ 2 erreurs types, P > 0 sur 2025 ET sur 2026, et V ≥ −0,0005 (le groupe façonne le
    match — aces, jeux — sans abîmer le vainqueur) ;
  NUISIBLE si V ≤ −2 erreurs types ;
  SANS EFFET PROUVÉ sinon.
  (Ajout du 06/12, après le premier passage, sans changer aucun verdict jugé : un groupe dont les variables sont vides
  sur tous les matchs jugés — pression et durée, absentes des feuilles anciennes — est NON JUGEABLE, pas « sans effet ».)
  Aussi publiés : l'ensemble des groupes EN PLACE sur ce circuit (facteurs.json), et l'ensemble des groupes GARDÉS,
  appris sur l'apprentissage, jugés de même.
Rien ne change en production par ce paquet : le rapport propose, Lucas décide (retirer les groupes non gardés sur un
circuit, garder les autres). Le modèle complet (arbres) et la forme des scores ne sont pas rejugés ici.
Limites connues, écrites avant : la pression (point par point) et la météo des lieux n'existent que pour une partie
des matchs anciens (variables à 0 sinon) ; le Match Charting Project couvre surtout le haut du classement.

Rapport public : simulateur/rapport_facteurs_circuits.json (comptes et moyennes, aucun nom).
Usage : python simulateur/etude_facteurs_circuits.py /tmp/sackmann . /tmp/mcp
"""
import datetime as dt
import json
import math
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

DEBUT_APPR = {'ATP': dt.date(2023, 1, 1), 'WTA': dt.date(2023, 1, 1), 'CH': dt.date(2024, 1, 1)}
COUPURE, MILIEU = dt.date(2025, 1, 1), dt.date(2026, 1, 1)
MIN_JUGES, MARGE, MIN_ET, TOL_SCENARIO = 1000, 0.001, 2.0, -0.0005
CIRCUITS = ('ATP', 'WTA', 'CH')
NOM = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
SORTIE = os.path.join(ICI, 'rapport_facteurs_circuits.json')
PAQUET = 721


def _moy_et(D):
    n = len(D)
    if not n:
        return None, None
    g = sum(D) / n
    et = math.sqrt(sum((v - g) ** 2 for v in D) / max(n - 1, 1)) / math.sqrt(n)
    return g, et


def mesures(paires, jours):
    """paires : {'points': [(jour, perte sans, perte avec)], 'vainqueur': [...]} → V et P (gain, ET, par année)."""
    out = {}
    for cle, nom in (('vainqueur', 'V'), ('points', 'P')):
        L = paires.get(cle) or []
        D = [a - b for _, a, b in L]
        g, et = _moy_et(D)
        an = {}
        for lab, deb, fin in (('2025', COUPURE, MILIEU), ('2026', MILIEU, dt.date(2100, 1, 1))):
            Dy = [a - b for j, a, b in L if deb <= dt.date.fromisoformat(j[:10]) < fin]
            an[lab] = round(sum(Dy) / len(Dy), 6) if Dy else None
        out[nom] = {'matchs': len(D), 'gain': round(g, 6) if g is not None else None,
                    'erreur_type': round(et, 6) if et is not None else None,
                    'erreurs_types': round(g / et, 2) if et else None, 'par_annee': an}
    return out


def verdict(m):
    V, P = m['V'], m['P']
    if not V.get('erreur_type'):
        return 'NON JUGEABLE'          # variables vides sur les matchs jugés (aucune donnée pour ce groupe)
    deux_ans = lambda X: all((X['par_annee'].get(a) or 0) > 0 for a in ('2025', '2026'))  # noqa: E731
    if (V['matchs'] >= MIN_JUGES and (V['gain'] or 0) >= MARGE and (V['erreurs_types'] or 0) >= MIN_ET and deux_ans(V)):
        return 'GARDÉ (vainqueur)'
    if (V['erreurs_types'] or 0) <= -MIN_ET:
        return 'NUISIBLE'
    if (P['matchs'] >= MIN_JUGES and (P['erreurs_types'] or 0) >= MIN_ET and deux_ans(P)
            and (V['gain'] or 0) >= TOL_SCENARIO):
        return 'GARDÉ (scénario)'
    return 'SANS EFFET PROUVÉ'


def juger(F, A, J, groupes):
    """Apprend les groupes ensemble sur A, juge sur J contre la base (aucun facteur)."""
    coefs = F.apprendre(A, groupes)
    _, _, v0 = F._vainqueur(J, {})
    _, ok1, v1 = F._vainqueur(J, coefs)
    zero = {m: {f: 0.0 for f in c} for m, c in coefs.items()}
    m = mesures(F.paires_facteur(J, zero, coefs, v0, v1), None)
    ok0 = 100 * sum(1.0 if p > 0.5 else 0.5 if p == 0.5 else 0.0 for p in v0) / len(v0) if v0 else None
    m['reussite_pct'] = {'base': round(ok0, 1) if ok0 is not None else None, 'avec': ok1}
    m['brier'] = {'base': round(sum((1 - p) ** 2 for p in v0) / len(v0), 5) if v0 else None,
                  'avec': round(sum((1 - p) ** 2 for p in v1) / len(v1), 5) if v1 else None}
    return m


def lignes_feuilles(F, archive, racine, mcp):
    import ajustement as AJ
    import charting as CH
    import donnees
    import elo as E
    import feuilles as FE
    t0 = time.time()
    M = donnees.charger(archive, 2016)
    fiches, vus = [], set()
    for r in FE.lire_archive(racine) + FE.lire(racine):
        if r.get('id') in vus:
            continue
        vus.add(r.get('id'))
        fiches.append(r)
    print(f"{len(fiches)} feuilles lues ({round(time.time() - t0)} s)", flush=True)
    Fr = FE.apres_archive(M, FE.charger(racine), racine)
    tout = sorted(M + Fr, key=lambda m: m['date'])
    try:
        with open(os.path.join(ICI, 'choix_simulation.json'), encoding='utf-8') as f:
            choix = json.load(f)
    except (OSError, ValueError):
        choix = {}
    n0 = float(choix.get('n0') or AJ.N0)
    n0_comp = choix.get('n0_par_composante') or None
    dyn = AJ.lire_dynamique(choix)
    cache = {}

    def adj_pour(jour):
        m0 = jour.replace(day=1)
        if m0 not in cache:
            prec = cache[max(cache)] if cache else None
            cache[m0] = AJ.ajuster_choisi(tout, m0, E.cle, n0=n0, dyn=dyn, depart=prec,
                                          tours=6 if prec is None else 2, n0_par_composante=n0_comp)
            print(f"  base ajustée au {m0} ({round(time.time() - t0)} s)", flush=True)
        return cache[m0]

    lignes = [x for x in F.preparer(fiches, adj_pour) if x['jour'] >= DEBUT_APPR[x['circuit']]]
    avant = [m for m in M if m['date'] < (dt.date(2024, 1, 1) if m['circuit'] == 'CH' else dt.date(2023, 1, 1))]
    F.avec_variables(lignes, F.infos_par_cle(racine, fiches), avant=avant, adj_avant=adj_pour(dt.date(2023, 1, 1)),
                     lieux=F.charger_lieux(racine), charting=CH.Charting(CH.charger(mcp)),
                     abandons=F.abandons_des_fiches(fiches), points=F.charger_points(racine))
    print(f"{len(lignes)} matchs avec variables ({round(time.time() - t0)} s)", flush=True)
    return lignes


def etudier(F, lignes, en_place):
    res = {}
    for c in CIRCUITS:
        T = [x for x in lignes if x['circuit'] == c]
        A = [x for x in T if x['jour'] < COUPURE]
        J = [x for x in T if x['jour'] >= COUPURE]
        R = {'matchs': {'apprentissage': len(A), 'jugement': len(J)}, 'groupes': {}}
        if not A or not J:
            res[c] = R
            continue
        for g in F.GROUPES:
            t = time.time()
            m = juger(F, A, J, [g])
            m['verdict'] = verdict(m)
            m['en_place'] = g in (en_place.get(c) or [])
            R['groupes'][g] = m
            print(f"  {NOM[c]:<10} {g:<20} V {m['V']['gain']} ({m['V']['erreurs_types']} ET) · P {m['P']['gain']} "
                  f"({m['P']['erreurs_types']} ET) → {m['verdict']}{' · en place' if m['en_place'] else ''} "
                  f"({round(time.time() - t)} s)", flush=True)
        gardes = [g for g, m in R['groupes'].items() if m['verdict'].startswith('GARDÉ')]
        ep = [g for g in (en_place.get(c) or []) if g in F.GROUPES]
        R['gardes'] = gardes
        R['en_place'] = ep
        R['ensemble_en_place'] = juger(F, A, J, ep) if ep else None
        R['ensemble_gardes'] = juger(F, A, J, gardes) if gardes else None
        R['a_retirer'] = [g for g in ep if g not in gardes and R['groupes'][g]['verdict'] != 'NON JUGEABLE']
        R['non_jugeables'] = [g for g, m in R['groupes'].items() if m['verdict'] == 'NON JUGEABLE']
        R['a_ajouter'] = [g for g in gardes if g not in ep]
        res[c] = R
    return res


REGLE = ("Par circuit et par groupe : appris sur 2023–2024 (Challenger : 2024), jugé une fois depuis le 01/01/2025. "
         "GARDÉ (vainqueur) : ≥ 1 000 matchs, gain de log loss du vainqueur ≥ 0,001 et ≥ 2 erreurs types, positif en "
         "2025 et en 2026. GARDÉ (scénario) : points mieux prédits à ≥ 2 erreurs types, positif les deux années, vainqueur "
         "pas pire de plus de 0,0005. NUISIBLE : vainqueur pire de 2 erreurs types. Sinon SANS EFFET PROUVÉ. Rien en "
         "production par ce paquet : Lucas décide.")


def main(argv):
    archive = argv[1] if len(argv) > 1 else '/tmp/sackmann'
    racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
    mcp = argv[3] if len(argv) > 3 else '/tmp/mcp'
    os.environ['FE_ARCHIVE'] = '1'
    import facteurs as F
    try:
        with open(os.path.join(ICI, 'facteurs.json'), encoding='utf-8') as f:
            fj = json.load(f)
        en_place = {c: (v or {}).get('adoptes') or [] for c, v in (fj.get('par_circuit') or {}).items()}
    except (OSError, ValueError):
        en_place = {}
    lignes = lignes_feuilles(F, archive, racine, mcp)
    res = etudier(F, lignes, en_place)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET, 'regle': REGLE,
           'circuits': {NOM[c]: v for c, v in res.items()}, 'en_production': False}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for c, v in res.items():
        print(f"== {NOM[c]} : gardés {v.get('gardes')} · à retirer {v.get('a_retirer')} · à ajouter {v.get('a_ajouter')}")
        for k in ('ensemble_en_place', 'ensemble_gardes'):
            e = v.get(k)
            if e:
                print(f"   {k} : V {e['V']['gain']} ({e['V']['erreurs_types']} ET) · Brier {e['brier']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
