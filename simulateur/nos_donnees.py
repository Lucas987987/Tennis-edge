#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nos_donnees.py — NOS FEUILLES à la place de l'archive Sackmann depuis 2023 (30/11/2026, paquet 585).

Décision : l'étude du paquet 531 (simulateur/etude_nos_donnees_2023.py, règle écrite le 28/11/2026 avant tout calcul,
rapport simulateur/rapport_nos_donnees_2023.json) a rendu le 30/11/2026 « remplacer Sackmann par nos feuilles depuis
2023 » : sur 33 657 matchs jugés, nos feuilles ne sont jamais pires de plus de 0,001 de log loss (Elo résultats et Elo
service / retour, ATP, WTA, Challenger, apprentissage et jugement), avec un gain sur l'Elo résultats ATP. Lucas : « Oui ».

L'historique mis en production est EXACTEMENT l'historique B de l'étude, construit avec ses propres fonctions :
  • Sackmann AVANT le 01/01/2023 (Challenger : avant le 01/01/2024), et l'ITF (que nos feuilles ne couvrent pas) ;
  • une ligne Sackmann retrouvée dans nos feuilles (même paire, feuille datée du début du tournoi à +16 jours) est
    remplacée par la feuille (date réelle du match) ;
  • une ligne Sackmann ATP / WTA depuis 2023 (Challenger depuis 2024) NON retrouvée n'entre plus ;
  • nos feuilles (anciennes : historique/archive_feuilles/, et du jour : feuilles/) ATP / WTA depuis 2023, Challenger
    depuis 2024, jusqu'à la fin de l'archive ; après elle, rien ne change (les feuilles y entraient déjà).
Concerne les deux composantes jugées : l'Elo résultats (backtest_pronostic.py) et l'Elo service / retour
(elo_service_retour.py). Les autres lecteurs de l'archive (profils, styles…) ne changent pas : pas étudiés.

RETOUR ARRIÈRE : variable NOS_DONNEES=0 (ou variable de dépôt du même nom passée au workflow) → l'archive seule, comme
avant. Si les feuilles anciennes manquent (checkout sans historique/archive_feuilles/), l'archive seule aussi.
Aucune cote.
"""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import elo as E  # noqa: E402

COMPTES = {}            # dernier historique construit (pour le rapport du classement)


def actif(environ=None):
    environ = os.environ if environ is None else environ
    return str(environ.get('NOS_DONNEES', '1')).strip() != '0'


def _ligne_feuille(f):
    """Match de feuille (feuilles.en_match) complété des champs de l'archive que les lecteurs utilisent."""
    m = dict(f)
    m['niveau'] = 'G' if f.get('gc') else ''
    m.setdefault('abandon', not f.get('complet', True))
    m.setdefault('fin', f['date'])
    m.setdefault('num', 0)
    for k, v in (('tournoi_id', ''), ('tournoi_base', ''), ('main_g', 'U'), ('main_p', 'U'), ('minutes', None),
                 ('entree_g', ''), ('entree_p', '')):
        m.setdefault(k, v)
    m['edition'] = f['date'].year
    return m


def historique(S, racine, marge_jours=0):
    """S : matchs de l'archive (donnees.charger). Renvoie l'historique B de l'étude, au même format, trié par jour.
    marge_jours : les feuilles jusqu'à « fin de l'archive + marge » (le classement Elo ne lit les feuilles qu'après
    fin + 3 jours : sans marge, celles des 3 jours d'entre-deux manqueraient — 95 matchs, surtout des Challenger)."""
    COMPTES.clear()
    if not actif() or not S:
        COMPTES.update({'actif': False, 'raison': 'NOS_DONNEES=0' if not actif() else 'archive vide'})
        return S
    import etude_nos_donnees_2023 as EN
    faits, attendus = EN.collecte_finie(racine)
    if faits < attendus:
        COMPTES.update({'actif': False, 'raison': f'feuilles anciennes incomplètes ({faits}/{attendus} jours)'})
        print(f"::warning::nos feuilles depuis 2023 : feuilles anciennes incomplètes ({faits}/{attendus}) — archive seule")
        return S
    F = EN.feuilles_toutes(racine)
    alias = EN.alias_communs(racine, S, F)
    cle = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    lien = EN.apparier(S, F, cle)
    fin = max(s['date'] for s in S)
    vers_feuille = set(lien.values())
    out, n_s, n_rempl, n_ecart = [], 0, 0, 0
    for i, s in enumerate(S):
        if s['date'] < EN.DEBUT_2023:
            out.append(s)
            n_s += 1
        elif i in lien:
            n_rempl += 1                                 # la feuille prend sa place (ajoutée plus bas)
        elif EN.DEBUT_B.get(s['circuit']) is None or s['date'] < EN.DEBUT_B[s['circuit']]:
            out.append(s)                                # ITF, Challenger 2023 : nos feuilles n'y sont pas
            n_s += 1
        else:
            n_ecart += 1
    n_f = 0
    for j, f in enumerate(F):
        if f['date'] > fin + dt.timedelta(days=marge_jours):
            continue                                     # après l'archive (+ marge) : déjà lues par les lecteurs
        debut = EN.DEBUT_B.get(f['circuit'])
        if (debut is not None and f['date'] >= debut) or j in vers_feuille:
            out.append(_ligne_feuille(f))
            n_f += 1
    out.sort(key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    COMPTES.update({'actif': True, 'archive_gardee': n_s, 'archive_remplacee_par_feuille': n_rempl,
                    'archive_retiree_non_retrouvee': n_ecart, 'feuilles': n_f, 'total': len(out),
                    'regle': "Sackmann avant 2023 (Challenger 2024) et ITF ; nos feuilles ensuite (étude du paquet 531)"})
    print(f"Nos feuilles depuis 2023 : {n_f} feuilles · archive gardée {n_s} · remplacée {n_rempl} · retirée {n_ecart}",
          flush=True)
    return out


def avec_feuilles_apres(S, racine):
    """30/11/2026 (paquet 591) — historique des PROFILS DE SERVICE et des STYLES : l'historique B (ci-dessus) puis nos
    feuilles d'après la fin de l'archive, exactement comme l'étude du paquet 588 (simulateur/etude_profils_nos_donnees.py,
    verdict du 30/11/2026 : « profils de service sur nos feuilles depuis 2023 »). Retour arrière (NOS_DONNEES=0) ou
    feuilles anciennes incomplètes : l'archive puis nos feuilles d'après sans les doublons de fin d'archive (paquet 587),
    comme avant. Renvoie (historique, source)."""
    import feuilles as FE
    fin = max(m['date'] for m in S)
    F = FE.charger(racine)
    M = historique(S, racine)
    if COMPTES.get('actif'):
        return M + [f for f in F if f['date'] > fin], 'nos_feuilles_depuis_2023'
    return S + FE.apres_archive(S, F, racine), 'archive'


def noms_feuilles(M):
    """Noms venus des feuilles dans l'historique (à relier aux noms de l'archive, comme les feuilles d'après)."""
    return {n for m in M if m.get('source') == 'tennisapi' for n in (m.get('nom_g'), m.get('nom_p')) if n}
