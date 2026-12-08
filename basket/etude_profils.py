#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_profils.py — paquet 782 (08/12/2026, Lucas : « Il faut que l'algo ajuste en fonction du type d'équipe et
de joueurs qui s'affrontent […] un joueur qui marque 15 points en moyenne en marquera peut-être 10 contre certaines
équipes et 20 contre d'autres […] Faire une analyse pour le quantifier sur l'algo lui-même, sur les stats, sur les
chiffres. Il faut que ce soit nickel. »). Étude privée : rien de public, aucune cote, rien n'est branché
(basket/previsions.py n'est pas touché).

RÈGLE (écrite ici AVANT tout calcul de profil, d'effet ou de résultat ; elle ne bouge plus) :
  Seules choses regardées avant d'écrire la règle : les champs des feuilles de match, le nombre de matchs par saison
    et le temps de calcul des modèles existants. Aucun profil, aucun écart, aucune prévision.
  Données et découpage : ceux des paquets 747 et 748. EuroLeague (E) et EuroCup (U), 2007-08 → 2026-27.
    2007-08 = amorçage (jamais jugée) ; apprentissage 2008-09 → 2019-20 ; validation interne 2015-16 → 2019-20
    (réglages choisis en apprenant sur 2008-09 → 2014-15 seulement) ; jugement 2020-21 + 2021-22 → 2025-26 ;
    2026-27 (en cours) jamais jugée, sert seulement aux exemples.
  Ce que la source ne donne pas : les points dans la raquette, les postes, les tirs par zone. « Jeu intérieur » est
    donc mesuré par les tirs et les points À 2 POINTS (écrit partout ainsi), jamais par la raquette.

  PARTIE A — PROFILS (descriptif)
    Sans fuite du futur : à chaque match, le profil d'un joueur ou d'une équipe ne se calcule qu'avec ses matchs
      d'AVANT, et il est standardisé avec la moyenne et l'écart type de la saison PRÉCÉDENTE de la même compétition
      (connus avant le match). Les centres des profils ne sont appris que sur des saisons d'apprentissage.
    Joueurs — 18 caractéristiques : minutes par match ; par 40 minutes : points, tirs à 2 réussis et tentés, tirs à
      3 réussis et tentés, lancers réussis et tentés, rebonds offensifs, rebonds défensifs, passes, interceptions,
      pertes, contres, fautes commises, fautes provoquées ; part des tirs pris à 3 points ; part des tirs de
      l'équipe prise par le joueur quand il est sur le terrain. Cumul de ses matchs dans la compétition (chaque
      nouvelle saison, le passé pèse moitié moins, comme au paquet 748) ; profil connu à partir de 100 minutes
      cumulées, sinon « profil inconnu » (aucun ajustement). Unité d'apprentissage des centres : le joueur-saison
      d'au moins 150 minutes, standardisé par compétition et saison, valeurs bornées à ±3 écarts types.
      Les centres sont COMMUNS aux deux compétitions (même vocabulaire, les joueurs passent de l'une à l'autre ; la
      standardisation, elle, est faite compétition par compétition) ; les effets et le test sont par compétition.
    Équipes — par compétition, deux profils par équipe : style offensif (8 caractéristiques : rythme, part des tirs
      pris à 3, part des points venue des tirs à 2, lancers obtenus par tir, rebond offensif, pertes par
      possession, passes décisives par panier, points par possession) et style défensif (6 : part des tirs à 3
      concédés, points à 2 concédés par possession, lancers concédés par tir, rebonds offensifs concédés, pertes
      provoquées par possession, points concédés par possession). Cumul pondéré de ses matchs (demi-vie 24 matchs,
      moitié à chaque nouvelle saison : les réglages du paquet 747) ; profil connu à partir de 4 matchs de poids.
      Unité d'apprentissage : l'équipe-saison d'au moins 8 matchs.
    Regroupement : k-moyennes (10 départs, graine fixe). Nombre de profils : joueurs k = 5 à 10 ; équipes k = 3 à 6
      (par compétition, attaque et défense séparément). Critère écrit avant : centres appris sur 2007-08 → 2014-15,
      mesurés sur les unités de la validation 2015-16 → 2019-20 ; score(k) = stabilité + silhouette, où
      stabilité = accord moyen (indice de Rand ajusté) entre le classement de la validation par ces centres et son
      classement par les centres de 5 rééchantillonnages de l'apprentissage. On garde le PLUS GRAND k dont le score
      est à moins de 0,03 du meilleur (à qualité égale, plus de profils = plus parlant). Les centres définitifs sont
      réappris avec ce k sur 2007-08 → 2019-20. Les noms sont posés par une règle automatique (signature de chaque
      centre), jamais d'après un résultat.

  PARTIE B — CARTE DES EFFETS (descriptif, apprentissage 2008-09 → 2019-20, rien n'y est retenu)
    Joueurs : écart « réel − prévision actuelle » pour chacune des 18 statistiques. Prévision actuelle = celle de
      basket/previsions.py : prévision de l'algo 748 (ses réglages, effet adversaire général compris quand il est
      retenu) pour les 7 statistiques retenues, moyenne de la saison pour les 11 autres. Par (profil du joueur) ×
      (ce que la défense adverse concède : tiers bas / moyen / haut de chacune de ses 6 caractéristiques défensives
      et de ce qu'elle concède de cette statistique par possession ; et son profil défensif).
    Équipes : écart « réel − modèle 747 » des points d'une équipe et de ses points par possession selon (style
      offensif de l'attaquant) × (style défensif du défenseur) ; écart de points et log loss du match selon (style
      offensif du club à domicile) × (style défensif du visiteur).
    Erreur type partout, calculée par match (les joueurs d'un même match ne sont pas indépendants). Le nombre de
      cases regardées est écrit : sur des milliers de cases, quelques « > 3 erreurs types » arrivent par hasard.

  PARTIE C — LE TEST (une seule fois, compétition par compétition)
    Témoin : la production — modèle 747 (demi-vie 24, réduction 0,5, poids 5, avantage 0,02, pente 1,2) pour les
      équipes ; « prévision actuelle » ci-dessus pour les joueurs.
    Candidat J (joueurs), par statistique et par compétition : prévision actuelle × facteur d'appariement.
      facteur(profil a, catégorie adverse b) = 1 + (r_ab / r_a − 1) × n_ab / (n_ab + K), avec r = Σ réel / Σ prévu
      sur l'apprentissage (r_a : tout le profil a ; r_ab : le profil a face à la catégorie b), n_ab le nombre de
      cas. Le facteur ne garde donc que ce qui dépend de l'ADVERSAIRE (le biais moyen d'un profil est retiré) et il
      est rétréci vers 1. Profil ou adversaire inconnu : facteur 1.
      Deux formes de catégorie adverse : (C) tiers bas / moyen / haut de ce que l'adversaire concède de CETTE
      statistique par possession, rapporté à la compétition (bornes apprises) ; (P) son profil défensif. Pour les
      minutes, seule (P) a un sens. Rétrécissement K = 500, 2 000 ou 8 000 cas. Forme et K choisis par statistique
      et par compétition sur la validation (table apprise sur 2008-09 → 2014-15, mesurée sur 2015-16 → 2019-20 :
      le meilleur gain ; à égalité, le premier dans l'ordre (C, P) × (500, 2 000, 8 000)).
    Candidat E (équipes), par compétition : modèle 747 dont les points par possession de chaque équipe sont
      multipliés par 1 + g(style offensif de l'attaquant, style défensif du défenseur), g borné à ±0,05, appris sur
      l'écart relatif « points par possession réels / attendus − 1 » de l'apprentissage. Deux formes :
      (T) table profil offensif × profil défensif : interaction seule (moyenne de la case moins l'effet moyen de sa
          ligne et de sa colonne), rétrécie par n / (n + K), K = 50, 200 ou 800 observations ;
      (L) linéaire : 5 produits « ce que l'attaque fait × ce que la défense concède » (tirs à 3, points à 2,
          lancers, rebond offensif, pertes), en écarts types, régression ridge de pénalité 100, 1 000 ou 10 000.
      Forme et réglage choisis par compétition sur la validation (appris sur 2008-09 → 2014-15), par le log loss.
      Rien d'autre ne change (rythme, parts de points, avantage du terrain, pente).
    Jugement UNE SEULE FOIS sur 2020-21 + 2021-22 → 2025-26. Honnêteté : cette période a déjà servi à juger les
      études 747, 748, 771 et 772 → on exige plus de 3 erreurs types (au lieu de 2).
    Équipes — RETENU dans une compétition seulement si : au moins 1 000 matchs jugés dans cette compétition (sinon
      elle ne peut PAS être retenue, on l'écrit, on ne baisse pas le seuil), gain de log loss ≥ 0,001, gain > 3
      erreurs types (différences match par match), gain strictement positif sur la validation de cette compétition.
    Joueurs — par statistique et par compétition, mesure = erreur absolue moyenne (EAM), gain = (EAM témoin − EAM
      candidat) / EAM témoin, erreur type par match (comme au paquet 748). RETENU seulement si : au moins 1 000 cas
      jugés, gain > 3 erreurs types, gain strictement positif sur la validation, et gain ≥ 2 % — le seuil du paquet
      748, le plus exigeant des deux seuils possibles (2 % au paquet 748, 0,1 % au paquet 771).
      Second étage, pour information seulement, qui ne branche rien : « EFFET RÉEL MAIS PETIT » = mêmes conditions
      avec un gain ≥ 0,1 % mais < 2 %.
      36 jugements (18 statistiques × 2 compétitions) : le seuil de 3 erreurs types en tient compte.
    Pour information, jamais un critère : le gain d'un facteur « adversaire général » (la même table sans le profil
      du joueur) et ce que le profil ajoute par-dessus ; le gain sur 2020-21 seule et sur 2021-22 → 2025-26 seule.
    Fourchettes « 8 fois sur 10 » : pour toute statistique retenue (ou « effet réel ») dont la fourchette vient de
      l'étude 748, couverture recalculée avec le facteur sur la période jugée ; hors de 79–82 %, on signale qu'il
      faut les réapprendre.
    Grille : volontairement petite (6 réglages par statistique et par compétition côté joueurs, 6 par compétition
      côté équipes) ; le calcul complet prend quelques minutes, rien n'a été réduit après coup.
  Rien n'est intégré par cette étude. Aucune cote, nulle part.

NOTES D'EXÉCUTION (08/12/2026, écrites après coup ; la règle ci-dessus n'a pas été touchée) :
  - Mise au point avec --sans-jugement (la période jugée n'est alors ni calculée ni affichée).
  - Le premier lancement complet s'est arrêté sur une erreur d'indice juste après le verdict « équipes EuroLeague »,
    avant tout verdict joueurs (la table d'une compétition était appliquée aux lignes de l'autre). Corrigé sans rien
    changer à la règle ni aux réglages ; les verdicts relancés sont identiques ligne pour ligne.
  - Ajouts descriptifs faits après le jugement, sans effet sur aucun verdict : le bloc « joueur_a_15_points »
    (l'exemple de Lucas chiffré) et les points dans « ce_que_ca_changerait ».
  - Résultat : rien n'est retenu (ni équipes, ni joueurs). Quatre « effets réels mais petits » (+0,15 à +0,21 % :
    tirs à 2 tentés dans les deux compétitions, passes et contres en EuroLeague), et dans les quatre cas le profil
    du joueur n'ajoute rien à un simple effet « adversaire général ».

Usage : python basket/etude_profils.py [dossier brut] [sortie json] [--sans-jugement]
  --sans-jugement : s'arrête avant la partie C jugée (mise au point du code sans regarder la période jugée) et
    n'écrit pas la sortie.
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_profils.json')
COMPS = ('E', 'U')
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
AMORCE = 2007
APPRENDRE = (2008, 2019)                 # apprentissage des tables (2007-08 : amorçage)
SOUS_APPRENDRE = (2008, 2014)            # apprentissage pendant le choix des réglages
VALIDATION = (2015, 2019)
JUGER = (2020, 2025)
CENTRES_VALIDATION = (2007, 2014)        # saisons des centres pendant le choix de k et des réglages
CENTRES_FINAUX = (2007, 2019)
EXEMPLES = (2025, 2026)
COMMUN_EQUIPE = (24, 0.5, 5, 0.02, 1.2)  # paquet 747
GRAINE = 782

K_JOUEURS = (5, 6, 7, 8, 9, 10)
K_EQUIPES = (3, 4, 5, 6)
MARGE_SCORE = 0.03
MIN_MINUTES_PROFIL = 100.0               # minutes cumulées pour qu'un joueur ait un profil avant un match
MIN_MINUTES_SAISON = 150.0               # joueur-saison utilisé pour apprendre les centres
MIN_POIDS_EQUIPE = 4.0
MIN_MATCHS_SAISON = 8
DEMI_VIE_EQUIPE = 24
BORNE_Z = 3.0

K_J = (500, 2000, 8000)                  # rétrécissement du candidat J (cas)
FORMES_J = ('C', 'P')
K_E = (50, 200, 800)                     # rétrécissement du candidat E, forme table (observations)
RIDGE_E = (100, 1000, 10000)             # pénalité du candidat E, forme linéaire
BORNE_G = 0.05
SEUIL_N = 1000
SEUIL_ET = 3
SEUIL_GAIN_EQUIPE = 0.001
SEUIL_GAIN_JOUEUR = 2.0                  # % d'EAM (paquet 748)
SEUIL_EFFET_REEL = 0.1                   # % d'EAM (paquet 771) : étage « pour information »
COUVERTURE_OK = (79.0, 82.0)

NS, NOMS = EJ.NS, EJ.NOMS
IDX = {s: j for j, s in enumerate(NOMS)}
LIB_STAT = {'minutes': 'minutes', 'points': 'points', 't2_reussis': 'tirs à 2 réussis', 't2_tentes': 'tirs à 2 tentés',
            't3_reussis': 'tirs à 3 réussis', 't3_tentes': 'tirs à 3 tentés', 'lf_reussis': 'lancers réussis',
            'lf_tentes': 'lancers tentés', 'rebonds_off': 'rebonds offensifs', 'rebonds_def': 'rebonds défensifs',
            'rebonds': 'rebonds', 'passes': 'passes', 'interceptions': 'interceptions', 'pertes': 'pertes de balle',
            'contres': 'contres', 'fautes': 'fautes commises', 'fautes_provoquees': 'fautes provoquées',
            'evaluation': 'évaluation'}

# ------------------------------------------------------------------------------------------------- caractéristiques
CAR_J = ['minutes_par_match', 'points_40', 't2_reussis_40', 't2_tentes_40', 't3_reussis_40', 't3_tentes_40',
         'lf_reussis_40', 'lf_tentes_40', 'rebonds_off_40', 'rebonds_def_40', 'passes_40', 'interceptions_40',
         'pertes_40', 'contres_40', 'fautes_40', 'fautes_provoquees_40', 'part_tirs_a_3', 'part_tirs_equipe']
# cumul d'un joueur : [minutes, matchs, les 17 statistiques de EJ.STATS[1:], tirs de l'équipe « à sa portée »]
NA_J = 2 + (NS - 1) + 1
_ST40 = ['points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
         'rebonds_def', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees']

CAR_OFF = ['rythme', 'part_tirs_a_3', 'part_points_a_2', 'lancers_obtenus', 'rebond_offensif', 'pertes',
           'passes_par_panier', 'points_par_possession']
CAR_DEF = ['tirs_a_3_concedes', 'points_a_2_concedes', 'lancers_concedes', 'rebonds_off_concedes',
           'pertes_provoquees', 'points_concedes_par_possession']
LIB_DEF = {'tirs_a_3_concedes': 'de tirs à 3', 'points_a_2_concedes': 'de points à 2', 'lancers_concedes': 'de lancers',
           'rebonds_off_concedes': 'de rebonds offensifs', 'pertes_provoquees': 'de pertes (provoquées)',
           'points_concedes_par_possession': 'de points par possession'}
# produits « attaque × ce que la défense concède » du candidat E, forme linéaire
PAIRES_E = [('part_tirs_a_3', 'tirs_a_3_concedes'), ('part_points_a_2', 'points_a_2_concedes'),
            ('lancers_obtenus', 'lancers_concedes'), ('rebond_offensif', 'rebonds_off_concedes'),
            ('pertes', 'pertes_provoquees')]
# cumul d'une équipe
TOT = ['matchs', 'poss', 'minutes', 'pts', 'm2', 'a2', 'm3', 'a3', 'lfm', 'lfa', 'ro', 'rd', 'pas', 'per',
       'o_pts', 'o_m2', 'o_a2', 'o_m3', 'o_a3', 'o_lfa', 'o_ro', 'o_rd', 'o_per']
IT = {k: i for i, k in enumerate(TOT)}


def caracteristiques_joueur(acc):
    """Les 18 caractéristiques d'un joueur à partir de son cumul (voir NA_J). None sans minute."""
    mn, jeux = float(acc[0]), float(acc[1])
    if mn <= 0 or jeux <= 0:
        return None
    st = acc[2:2 + NS - 1]                                   # ordre de EJ.STATS[1:]
    g = lambda s: float(st[IDX[s] - 1])
    out = [mn / jeux] + [40 * g(s) / mn for s in _ST40]
    tirs = g('t2_tentes') + g('t3_tentes')
    out.append(g('t3_tentes') / tirs if tirs > 0 else 0.0)
    out.append(tirs / acc[-1] if acc[-1] > 0 else 0.0)
    return np.array(out)


def ligne_equipe(a, b, po, mins):
    """Ce qu'un match ajoute au cumul d'une équipe (a : ses totaux, b : ceux de l'adversaire)."""
    return np.array([1.0, po, mins, a['Points'], a['FieldGoalsMade2'], a['FieldGoalsAttempted2'], a['FieldGoalsMade3'],
                     a['FieldGoalsAttempted3'], a['FreeThrowsMade'], a['FreeThrowsAttempted'], a['OffensiveRebounds'],
                     a['DefensiveRebounds'], a.get('Assistances') or 0, a['Turnovers'],
                     b['Points'], b['FieldGoalsMade2'], b['FieldGoalsAttempted2'], b['FieldGoalsMade3'],
                     b['FieldGoalsAttempted3'], b['FreeThrowsAttempted'], b['OffensiveRebounds'], b['DefensiveRebounds'],
                     b['Turnovers']], dtype=float)


def style_equipe(t):
    """(style offensif, style défensif) d'une équipe à partir de son cumul (ordre TOT). None si vide."""
    g = lambda k: float(t[IT[k]])
    if g('poss') <= 0 or g('pts') <= 0 or g('minutes') <= 0:
        return None
    div = lambda x, y: x / y if y > 0 else 0.0
    tirs, o_tirs = g('a2') + g('a3'), g('o_a2') + g('o_a3')
    off = [g('poss') * 40 / g('minutes'), div(g('a3'), tirs), div(2 * g('m2'), g('pts')), div(g('lfa'), tirs),
           div(g('ro'), g('ro') + g('o_rd')), div(g('per'), g('poss')), div(g('pas'), g('m2') + g('m3')),
           div(g('pts'), g('poss'))]
    de = [div(g('o_a3'), o_tirs), div(2 * g('o_m2'), g('poss')), div(g('o_lfa'), o_tirs),
          div(g('o_ro'), g('o_ro') + g('rd')), div(g('o_per'), g('poss')), div(g('o_pts'), g('poss'))]
    return np.array(off), np.array(de)


# ------------------------------------------------------------------------------------------------- parcours
def parcourir(M):
    """Un seul passage dans l'ordre des dates. Rend :
      avant[i] : ce qu'on sait AVANT le match i — {'eq': {code: (off, def, concede)}, 'jo': {pid: (car, code, adv)}}
                 (valeurs brutes ; None si pas assez de passé) ;
      saisons_j : {(comp, saison, pid): [cumul, nom, code]} ; saisons_e : {(comp, saison, code): cumul} ;
      fin : l'état après le dernier match ({'jo': {(comp, pid): (car, saison, nom, code)}, 'eq': {(comp, code): (off, def, concede, saison)}})."""
    lam = 0.5 ** (1 / DEMI_VIE_EQUIPE)
    J, T, C, LC = {}, {}, {}, {}
    vue = {}
    saisons_j, saisons_e = {}, {}
    avant = [None] * len(M)

    def cumul_joueur(k, saison):
        x = J.get(k)
        if x is None:
            return None
        return x[0] * 0.5 ** max(0, saison - x[1])

    def concede(c, code):
        A, L = C.get((c, code)), LC.get(c)
        if A is None or L is None or L[1] <= 0 or A[1] <= 0:
            return None
        la = L[0] / L[1]
        aa = (A[0] + 10 * la) / (A[1] + 10)
        r = np.where(la > 0, aa / np.where(la > 0, la, 1), 1.0)
        r[0] = 1.0
        return r

    def etat_equipe(c, code):
        t = T.get((c, code))
        st = style_equipe(t) if t is not None and t[0] >= MIN_POIDS_EQUIPE else None
        return (st[0] if st else None, st[1] if st else None, concede(c, code))

    for i, m in enumerate(M):
        c = m['comp']
        if vue.get(c) != m['saison']:
            vue[c] = m['saison']
            for (cc, _), t in T.items():
                if cc == c:
                    t *= 0.5
            for (cc, _), x in C.items():
                if cc == c:
                    x[0] *= 0.5
                    x[1] *= 0.5
        st = m.get('stats')
        if not st or not m.get('joueurs'):
            continue
        a = {'eq': {}, 'jo': {}}
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            a['eq'][code] = etat_equipe(c, code)
            for pid, v, nom in m['joueurs'].get(code, []):
                acc = cumul_joueur((c, pid), m['saison'])
                car = caracteristiques_joueur(acc) if acc is not None and acc[0] >= MIN_MINUTES_PROFIL else None
                a['jo'][pid] = (car, code, adv)
        avant[i] = a
        # ---- mises à jour après le match
        po = (EP.possessions(st[0]) + EP.possessions(st[1])) / 2
        if po <= 0:
            continue
        for (code, adv), (own, opp) in zip(((m['dom'], m['ext']), (m['ext'], m['dom'])), ((st[0], st[1]), (st[1], st[0]))):
            mins = max(EP.minutes_de(own.get('Minutes')) / 5, 40.0)
            lig = ligne_equipe(own, opp, po, mins)
            t = T.get((c, code))
            T[(c, code)] = lig if t is None else t * lam + lig
            k = (c, m['saison'], code)
            saisons_e[k] = saisons_e[k] + lig if k in saisons_e else lig.copy()
            tirs_eq = own['FieldGoalsAttempted2'] + own['FieldGoalsAttempted3']
            tot = np.zeros(NS)
            for pid, v, nom in m['joueurs'].get(code, []):
                inc = np.concatenate([[v[0], 1.0], v[1:], [tirs_eq * v[0] / mins]])
                acc = cumul_joueur((c, pid), m['saison'])
                J[(c, pid)] = [inc if acc is None else acc + inc, m['saison'], nom, code]
                s = saisons_j.setdefault((c, m['saison'], pid), [np.zeros(NA_J), nom, code])
                s[0] += inc
                s[1], s[2] = nom, code
                tot += v
            x = C.setdefault((c, adv), [np.zeros(NS), 0.0])          # ce que l'adversaire a concédé
            x[0] = x[0] * lam + tot / po
            x[1] = x[1] * lam + 1.0
            L = LC.setdefault(c, [np.zeros(NS), 0.0])
            L[0] = L[0] * 0.999 + tot / po
            L[1] = L[1] * 0.999 + 1.0
    fin = {'jo': {}, 'eq': {}}
    for (c, pid), (acc, saison, nom, code) in J.items():
        car = caracteristiques_joueur(acc) if acc[0] >= MIN_MINUTES_PROFIL else None
        fin['jo'][(c, pid)] = (car, saison, nom, code)
    for (c, code) in T:
        fin['eq'][(c, code)] = etat_equipe(c, code)
    return avant, saisons_j, saisons_e, fin


# ------------------------------------------------------------------------------------------------- standardisation
def references(unites):
    """unites : {(comp, saison): matrice (lignes = unités)} → {(comp, saison): (moyenne, écart type)}."""
    out = {}
    for k, X in unites.items():
        X = np.asarray(X, float)
        if len(X) >= 5:
            sd = X.std(axis=0)
            out[k] = (X.mean(axis=0), np.where(sd > 1e-9, sd, 1.0))
    return out


def reference_avant(ref, comp, saison):
    """La référence de la saison précédente de la compétition (à défaut, la plus récente d'avant). None sinon."""
    for s in range(saison - 1, AMORCE - 1, -1):
        if (comp, s) in ref:
            return ref[(comp, s)]
    return None


def standardiser(x, ref):
    """Écarts types par rapport à la référence, bornés à ±BORNE_Z. None si x ou ref manque."""
    if x is None or ref is None:
        return None
    return np.clip((np.asarray(x, float) - ref[0]) / ref[1], -BORNE_Z, BORNE_Z)


def unites_saison(saisons_j, saisons_e):
    """Unités d'apprentissage des centres, valeurs brutes : joueurs-saisons ≥ 150 minutes, équipes-saisons ≥ 8 matchs."""
    UJ, UO, UD = {}, {}, {}
    for (c, s, pid), (acc, nom, code) in saisons_j.items():
        if acc[0] >= MIN_MINUTES_SAISON:
            UJ.setdefault((c, s), []).append((pid, nom, code, caracteristiques_joueur(acc), float(acc[0])))
    for (c, s, code), t in saisons_e.items():
        if t[0] >= MIN_MATCHS_SAISON:
            st = style_equipe(t)
            if st:
                UO.setdefault((c, s), []).append((code, st[0]))
                UD.setdefault((c, s), []).append((code, st[1]))
    return UJ, UO, UD


def matrice_z(U, ref, saisons, comps=COMPS):
    """Unités des saisons demandées, standardisées par LEUR compétition et LEUR saison. Rend (Z, étiquettes)."""
    Z, E = [], []
    for (c, s), L in sorted(U.items()):
        if c not in comps or not saisons[0] <= s <= saisons[1] or (c, s) not in ref:
            continue
        for u in L:
            x = u[3] if len(u) > 2 else u[1]
            Z.append(standardiser(x, ref[(c, s)]))
            E.append((c, s) + tuple(u[:3] if len(u) > 2 else u[:1]))
    return (np.array(Z) if Z else np.zeros((0, 0))), E


# ------------------------------------------------------------------------------------------------- regroupement
def _d2(X, C):
    """Carrés des distances entre chaque ligne de X et chaque ligne de C."""
    X, C = np.asarray(X, float), np.asarray(C, float)
    return np.maximum((X ** 2).sum(axis=1)[:, None] + (C ** 2).sum(axis=1)[None, :] - 2 * X @ C.T, 0.0)


def affecter(X, C):
    """Indice du centre le plus proche pour chaque ligne."""
    return _d2(np.atleast_2d(X), C).argmin(axis=1)


def kmoyennes(X, k, graine=GRAINE, departs=10, tours=100):
    """k-moyennes (départs « ++ », algorithme de Lloyd). Rend (centres, inertie). Déterministe pour une graine."""
    X = np.asarray(X, float)
    rng = np.random.default_rng(graine)
    best = None
    for _ in range(departs):
        C = [X[rng.integers(len(X))]]
        for _ in range(1, k):
            d = _d2(X, np.array(C)).min(axis=1)
            p = d / d.sum() if d.sum() > 0 else np.full(len(X), 1 / len(X))
            C.append(X[rng.choice(len(X), p=p)])
        C = np.array(C)
        for _ in range(tours):
            lab = affecter(X, C)
            N = np.array([X[lab == j].mean(axis=0) if (lab == j).any() else C[j] for j in range(k)])
            if np.allclose(N, C, atol=1e-9):
                break
            C = N
        inertie = float(_d2(X, C).min(axis=1).sum())
        if best is None or inertie < best[1] - 1e-9:
            best = (C, inertie)
    # ordre stable des centres (pour qu'un même jeu donne toujours les mêmes numéros)
    C = best[0]
    ordre = np.lexsort(tuple(np.round(C[:, j], 6) for j in range(C.shape[1] - 1, -1, -1)))
    return C[ordre], best[1]


def rand_ajuste(a, b):
    """Indice de Rand ajusté entre deux classements (1 = identiques, 0 = au hasard)."""
    a, b = np.asarray(a), np.asarray(b)
    n = len(a)
    if n < 2:
        return 1.0
    ua, ia = np.unique(a, return_inverse=True)
    ub, ib = np.unique(b, return_inverse=True)
    T = np.zeros((len(ua), len(ub)))
    np.add.at(T, (ia, ib), 1)
    c2 = lambda x: x * (x - 1) / 2
    s = c2(T).sum()
    sa, sb = c2(T.sum(axis=1)).sum(), c2(T.sum(axis=0)).sum()
    att = sa * sb / c2(n)
    mx = (sa + sb) / 2
    return float((s - att) / (mx - att)) if mx != att else 1.0


def silhouette(X, lab, maxi=3000, graine=GRAINE):
    """Silhouette moyenne (−1 à 1). Au-delà de `maxi` points, un échantillon tiré avec une graine fixe."""
    X, lab = np.asarray(X, float), np.asarray(lab)
    if len(X) > maxi:
        idx = np.random.default_rng(graine).choice(len(X), maxi, replace=False)
        X, lab = X[idx], lab[idx]
    gr = np.unique(lab)
    if len(gr) < 2:
        return 0.0
    D = np.sqrt(np.maximum(_d2(X, X), 0))
    S = np.zeros(len(X))
    moy = np.array([D[:, lab == g].sum(axis=1) for g in gr]).T          # somme des distances à chaque groupe
    eff = np.array([(lab == g).sum() for g in gr])
    for t, g in enumerate(gr):
        dans = lab == g
        if eff[t] <= 1:
            continue
        a = moy[dans, t] / (eff[t] - 1)
        autres = np.delete(moy[dans], t, axis=1) / np.delete(eff, t)
        b = autres.min(axis=1)
        S[dans] = (b - a) / np.maximum(np.maximum(a, b), 1e-12)
    return float(S.mean())


def choisir_k(Xfit, Xval, ks, graine=GRAINE, tirages_n=5):
    """Critère écrit dans la règle : score(k) = stabilité + silhouette sur la validation ; on garde le plus grand k à
    moins de MARGE_SCORE du meilleur. Rend (k, détail par k)."""
    rng = np.random.default_rng(graine)
    tirages = [rng.integers(len(Xfit), size=len(Xfit)) for _ in range(tirages_n)]
    det = {}
    for k in ks:
        C, _ = kmoyennes(Xfit, k, graine)
        lab = affecter(Xval, C)
        st = []
        for t in tirages:
            Cb, _ = kmoyennes(Xfit[t], k, graine + 1, departs=5)
            st.append(rand_ajuste(lab, affecter(Xval, Cb)))
        det[k] = {'stabilite': round(float(np.mean(st)), 4), 'silhouette': round(silhouette(Xval, lab), 4)}
        det[k]['score'] = round(det[k]['stabilite'] + det[k]['silhouette'], 4)
    return choix_k(det), det


def choix_k(det):
    best = max(v['score'] for v in det.values())
    return max(k for k, v in det.items() if v['score'] >= best - MARGE_SCORE)


# ------------------------------------------------------------------------------------------------- noms des profils
# Signature de chaque archétype : poids sur les caractéristiques standardisées. Le nom d'un centre = l'archétype qui
# lui ressemble le plus (cosinus), chaque nom ne servant qu'une fois.
ARCH_J = [
    ('meneur passeur', {'passes_40': 3, 'interceptions_40': 1, 'pertes_40': 1.5, 'rebonds_off_40': -1, 'contres_40': -1, 't2_tentes_40': -0.5}),
    ('shooteur à 3 points', {'part_tirs_a_3': 3, 't3_tentes_40': 2.5, 't3_reussis_40': 2, 'lf_tentes_40': -1.5, 't2_tentes_40': -2, 'passes_40': -0.5, 'rebonds_off_40': -1, 'pertes_40': -1}),
    ('arrière scoreur', {'points_40': 2.5, 'part_tirs_equipe': 2, 't3_tentes_40': 1.5, 'lf_tentes_40': 1.5, 'passes_40': 1, 'minutes_par_match': 1.5, 'fautes_provoquees_40': 1.5, 'rebonds_off_40': -1}),
    ('intérieur scoreur qui provoque des fautes', {'points_40': 2, 't2_tentes_40': 2, 't2_reussis_40': 2, 'lf_tentes_40': 3, 'lf_reussis_40': 2.5, 'fautes_provoquees_40': 3, 'part_tirs_a_3': -2, 'rebonds_off_40': 2, 'pertes_40': 1}),
    ('intérieur rebondeur', {'rebonds_off_40': 2.5, 'rebonds_def_40': 2.5, 'part_tirs_a_3': -2, 'passes_40': -1, 'contres_40': 1, 'points_40': -0.5, 'fautes_40': 1}),
    ('pivot contreur', {'contres_40': 3, 'rebonds_off_40': 1.5, 'rebonds_def_40': 1, 'fautes_40': 1.5, 'part_tirs_a_3': -2, 'passes_40': -1.5, 't3_tentes_40': -1.5}),
    ('intérieur qui s’écarte', {'rebonds_def_40': 2, 'part_tirs_a_3': 1, 't3_tentes_40': 1, 'contres_40': 1, 'passes_40': -1, 'rebonds_off_40': 0.5, 'interceptions_40': -0.5}),
    ('ailier polyvalent', {'minutes_par_match': 0.5, 'rebonds_def_40': 1.5, 'rebonds_off_40': 0.5, 'passes_40': -1.5, 'pertes_40': -1.5, 'fautes_40': -1, 'fautes_provoquees_40': -0.5}),
    ('intérieur finisseur à 2 points', {'t2_tentes_40': 3, 't2_reussis_40': 3, 'part_tirs_a_3': -2, 't3_tentes_40': -2, 'rebonds_off_40': 1.5, 'rebonds_def_40': 1.5, 'part_tirs_equipe': 1, 'points_40': 1.5}),
    ('rotation peu utilisée', {'minutes_par_match': -3, 'points_40': -2, 'part_tirs_equipe': -1.5, 'fautes_40': 2, 'lf_tentes_40': -0.5}),
    ('défenseur extérieur', {'interceptions_40': 2.5, 'points_40': -1.5, 'part_tirs_equipe': -1.5, 'fautes_40': 1.5, 'passes_40': 0.5, 'part_tirs_a_3': 1}),
    ('joueur de devoir', {'points_40': -2, 'part_tirs_equipe': -2, 't2_tentes_40': -1, 'lf_tentes_40': -1, 'minutes_par_match': -0.5}),
    ('leader offensif', {'minutes_par_match': 2, 'points_40': 3, 'part_tirs_equipe': 2.5, 'lf_tentes_40': 2, 'fautes_provoquees_40': 2, 'pertes_40': 1, 'fautes_40': -1}),
]
ARCH_OFF = [
    ('attaque à 3 points', {'part_tirs_a_3': 3, 'part_points_a_2': -2.5, 'lancers_obtenus': -1, 'rebond_offensif': -0.5}),
    ('attaque à 2 points (jeu intérieur)', {'part_points_a_2': 3, 'part_tirs_a_3': -2.5, 'rebond_offensif': 1}),
    ('attaque qui provoque des lancers', {'lancers_obtenus': 3, 'part_points_a_2': -1, 'rebond_offensif': 1, 'pertes': 1}),
    ('attaque rapide', {'rythme': 3, 'pertes': 0.5, 'points_par_possession': 0.5}),
    ('attaque collective et efficace', {'points_par_possession': 3, 'passes_par_panier': 2, 'pertes': -1.5}),
    ('attaque lente et appliquée', {'rythme': -3, 'pertes': -1, 'passes_par_panier': 0.5}),
    ('attaque en difficulté', {'points_par_possession': -3, 'pertes': 2, 'passes_par_panier': -1.5}),
    ('attaque de rebond offensif', {'rebond_offensif': 3, 'part_tirs_a_3': -1, 'passes_par_panier': -1}),
]
ARCH_DEF = [
    ('défense verrou', {'points_concedes_par_possession': -3, 'points_a_2_concedes': -1.5, 'rebonds_off_concedes': -1}),
    ('défense perméable', {'points_concedes_par_possession': 3, 'points_a_2_concedes': 1.5, 'pertes_provoquees': -1}),
    ('défense qui ferme l’intérieur et laisse tirer à 3', {'tirs_a_3_concedes': 3, 'points_a_2_concedes': -2.5, 'lancers_concedes': -1}),
    ('défense qui ferme la ligne à 3 points', {'tirs_a_3_concedes': -3, 'points_a_2_concedes': 1, 'rebonds_off_concedes': -1, 'points_concedes_par_possession': -0.5}),
    ('défense passive (laisse tirer à 3, provoque peu de pertes)', {'tirs_a_3_concedes': 2, 'pertes_provoquees': -3, 'lancers_concedes': -1.5, 'rebonds_off_concedes': -1, 'points_concedes_par_possession': 1}),
    ('défense agressive (pertes provoquées, fautes)', {'pertes_provoquees': 3, 'lancers_concedes': 2, 'tirs_a_3_concedes': 0.5}),
    ('défense sans faute', {'lancers_concedes': -3, 'pertes_provoquees': -1.5}),
    ('défense dominée au rebond', {'rebonds_off_concedes': 3, 'points_concedes_par_possession': 1}),
    ('défense maîtresse du rebond', {'rebonds_off_concedes': -3, 'pertes_provoquees': -1, 'tirs_a_3_concedes': 1}),
]


def nommer(centres, noms_car, archetypes):
    """Un nom par centre : la paire (centre, archétype) la plus ressemblante d'abord, chaque nom une seule fois."""
    C = np.asarray(centres, float)
    S = np.zeros((len(C), len(archetypes)))
    for j, (_, sig) in enumerate(archetypes):
        w = np.array([sig.get(n, 0.0) for n in noms_car])
        for i in range(len(C)):
            d = np.linalg.norm(C[i]) * np.linalg.norm(w)
            S[i, j] = float(C[i] @ w / d) if d > 0 else 0.0
    noms = [None] * len(C)
    libres_i, libres_j = set(range(len(C))), set(range(len(archetypes)))
    while libres_i and libres_j:
        i, j = max(((i, j) for i in libres_i for j in libres_j), key=lambda ij: (S[ij], -ij[0], -ij[1]))
        noms[i] = archetypes[j][0]
        libres_i.discard(i)
        libres_j.discard(j)
    for i in libres_i:
        noms[i] = f'profil {i + 1}'
    return noms


def traits(centre, noms_car, n=4):
    """Les n caractéristiques les plus marquées d'un centre : [(nom, écart en écarts types)]."""
    ordre = np.argsort(-np.abs(centre))[:n]
    return [[noms_car[j], round(float(centre[j]), 2)] for j in ordre]


# ------------------------------------------------------------------------------------------------- mesures
def dans(s, periode):
    return periode[0] <= s <= periode[1]


def moyenne_grappes(x, cellule, grappe, nc):
    """Par cellule (0 … nc−1) : effectif, moyenne, erreur type calculée par grappe (match)."""
    x, cellule, grappe = np.asarray(x, float), np.asarray(cellule), np.asarray(grappe)
    n = np.bincount(cellule, minlength=nc).astype(float)
    moy = np.bincount(cellule, weights=x, minlength=nc) / np.maximum(n, 1)
    e = x - moy[cellule]
    cle = grappe.astype(np.int64) * nc + cellule
    u, inv = np.unique(cle, return_inverse=True)
    sg = np.bincount(inv, weights=e)
    var = np.bincount((u % nc).astype(int), weights=sg ** 2, minlength=nc)
    return n, moy, np.sqrt(var) / np.maximum(n, 1)


def gain_eam(v, p0, p1, grappe):
    """Gain relatif d'erreur absolue moyenne de p1 sur p0 (en %), erreur type par grappe (match), comme au 748."""
    v, p0, p1 = np.asarray(v, float), np.asarray(p0, float), np.asarray(p1, float)
    n = len(v)
    if n == 0:
        return {'n': 0}
    a, b = np.abs(v - p0), np.abs(v - p1)
    et = a.sum()
    if et <= 0:
        return {'n': n}
    u, inv = np.unique(np.asarray(grappe), return_inverse=True)
    d = np.bincount(inv, weights=a - b)
    se = d.std(ddof=1) * math.sqrt(len(d)) if len(d) > 1 else float('inf')
    return {'n': int(n), 'eam_temoin': round(float(et / n), 4), 'eam_candidat': round(float(b.sum() / n), 4),
            'gain_pct': round(float(100 * (a - b).sum() / et), 3), 'erreur_type_pct': round(float(100 * se / et), 3)}


def gain_log_loss(y, p0, p1):
    """Gain de log loss de p1 sur p0 (positif : p1 fait mieux), erreur type par les différences match par match."""
    d = np.array([EP.ll(a, t) - EP.ll(b, t) for a, b, t in zip(p0, p1, y)])
    n = len(d)
    if n == 0:
        return {'n': 0}
    g = float(d.mean())
    se = float(d.std(ddof=1) / math.sqrt(n)) if n > 1 else float('inf')
    return {'n': int(n), 'gain': round(g, 5), 'erreur_type': round(se, 5)}


def joueur_a_15_points(reel, prevu, durete, grappe, bas=13.0, haut=17.0):
    """L'exemple de Lucas, chiffré (descriptif, ajouté après le jugement, ne change aucun verdict) : les joueurs
    attendus entre `bas` et `haut` points, rangés selon les points par possession que concède l'adversaire (écarts
    types ; petit = défense dure). Rend, pour les 10 % de défenses les plus dures, le tiers dur, le tiers moyen, le
    tiers tendre et les 10 % les plus tendres : points réels moyens ± erreur type (par match) ; et la dispersion
    d'un match à l'autre."""
    reel, prevu, durete, grappe = (np.asarray(x, float) for x in (reel, prevu, durete, grappe))
    ok = (prevu >= bas) & (prevu <= haut) & ~np.isnan(durete)
    reel, prevu, durete, grappe = reel[ok], prevu[ok], durete[ok], grappe[ok]
    if len(reel) < 50:
        return {'n': int(len(reel))}
    q = np.quantile(durete, [0.1, 1 / 3, 2 / 3, 0.9])
    tranches = [('10 % de défenses les plus dures', durete <= q[0]), ('tiers le plus dur', durete <= q[1]),
                ('tiers moyen', (durete > q[1]) & (durete <= q[2])), ('tiers le plus tendre', durete > q[2]),
                ('10 % de défenses les plus tendres', durete >= q[3])]
    out = {'n': int(len(reel)), 'prevu_moyen': round(float(prevu.mean()), 2), 'reel_moyen': round(float(reel.mean()), 2),
           'ecart_type_d_un_match': round(float((reel - prevu).std()), 2),
           'part_a_10_ou_moins_pct': round(float(100 * (reel <= 10).mean()), 1),
           'part_a_20_ou_plus_pct': round(float(100 * (reel >= 20).mean()), 1), 'selon_la_defense': []}
    for nom, m in tranches:
        n, moy, se = moyenne_grappes(reel[m] - prevu[m], np.zeros(int(m.sum()), dtype=int), grappe[m], 1)
        out['selon_la_defense'].append({'adversaire': nom, 'n': int(n[0]), 'prevu': round(float(prevu[m].mean()), 2),
                                        'reel': round(float(reel[m].mean()), 2), 'ecart': round(float(moy[0]), 2),
                                        'erreur_type': round(float(se[0]), 2),
                                        'part_a_10_ou_moins_pct': round(float(100 * (reel[m] <= 10).mean()), 1),
                                        'part_a_20_ou_plus_pct': round(float(100 * (reel[m] >= 20).mean()), 1)})
    return out


def tiers(x, bornes):
    """0 (bas), 1 (moyen), 2 (haut) selon les deux bornes ; −1 si x manque."""
    x = np.asarray(x, float)
    out = np.where(x <= bornes[0], 0, np.where(x <= bornes[1], 1, 2))
    return np.where(np.isnan(x), -1, out)


def bornes_tiers(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    return [float(np.quantile(x, 1 / 3)), float(np.quantile(x, 2 / 3))] if len(x) else [0.0, 0.0]


# ------------------------------------------------------------------------------------------------- candidat J
def table_appariement(v, p, a, b, ka, kb, K, par_profil=True):
    """Facteur d'appariement appris : F[a][b] = 1 + (r_ab / r_a − 1) × n_ab / (n_ab + K), r = Σ réel / Σ prévu.
    a (profil du joueur) et b (catégorie adverse) valent −1 quand ils sont inconnus (lignes ignorées).
    par_profil=False : la même table sans le profil (« adversaire général »), répétée sur chaque ligne."""
    v, p, a, b = np.asarray(v, float), np.asarray(p, float), np.asarray(a), np.asarray(b)
    ok = (a >= 0) & (b >= 0)
    v, p, a, b = v[ok], p[ok], a[ok], b[ok]
    if not par_profil:
        a = np.zeros(len(a), dtype=int)
    na = ka if par_profil else 1
    cel = a * kb + b
    sv = np.bincount(cel, weights=v, minlength=na * kb).reshape(na, kb)
    sp = np.bincount(cel, weights=p, minlength=na * kb).reshape(na, kb)
    n = np.bincount(cel, minlength=na * kb).reshape(na, kb).astype(float)
    F = np.ones((na, kb))
    for i in range(na):
        if sp[i].sum() <= 0 or sv[i].sum() <= 0:
            continue
        ra = sv[i].sum() / sp[i].sum()
        for j in range(kb):
            if sp[i, j] > 0 and n[i, j] > 0:
                F[i, j] = 1 + (sv[i, j] / sp[i, j] / ra - 1) * n[i, j] / (n[i, j] + K)
    if not par_profil:
        F = np.repeat(F, ka, axis=0)
    return F


def facteur_appariement(table, profil, categorie):
    """LE CODE À BRANCHER : facteur à appliquer à la prévision d'un joueur. table : liste de lignes (une par profil
    de joueur), une colonne par catégorie adverse. Profil ou catégorie inconnus (None ou −1) : 1.0."""
    if table is None or profil is None or categorie is None or profil < 0 or categorie < 0:
        return 1.0
    try:
        return float(table[int(profil)][int(categorie)])
    except (IndexError, TypeError, ValueError):
        return 1.0


def appliquer_table(p, a, b, F):
    a, b = np.asarray(a), np.asarray(b)
    f = np.ones(len(p))
    ok = (a >= 0) & (b >= 0)
    f[ok] = np.asarray(F)[a[ok], b[ok]]
    return np.asarray(p, float) * f


# ------------------------------------------------------------------------------------------------- candidat E
def interaction_centree(y, a, b, ka, kb, tours=50):
    """Interaction d'une table à deux entrées : moyenne de la case − effet de ligne − effet de colonne (ajustés par
    moindres carrés, effectifs inégaux). Rend (interaction ka × kb, effectifs)."""
    y, a, b = np.asarray(y, float), np.asarray(a), np.asarray(b)
    n = np.zeros((ka, kb))
    s = np.zeros((ka, kb))
    np.add.at(n, (a, b), 1)
    np.add.at(s, (a, b), y)
    moy = s / np.maximum(n, 1)
    mu = s.sum() / max(n.sum(), 1)
    li, co = np.zeros(ka), np.zeros(kb)
    for _ in range(tours):
        li = ((moy - mu - co[None, :]) * n).sum(axis=1) / np.maximum(n.sum(axis=1), 1)
        co = ((moy - mu - li[:, None]) * n).sum(axis=0) / np.maximum(n.sum(axis=0), 1)
    inter = np.where(n > 0, moy - mu - li[:, None] - co[None, :], 0.0)
    return inter, n


def table_equipes(y, a, b, ka, kb, K):
    inter, n = interaction_centree(y, a, b, ka, kb)
    return np.clip(inter * n / (n + K), -BORNE_G, BORNE_G)


def ridge(X, y, penalite):
    """Coefficients d'une régression ridge sans constante (les produits sont centrés en moyenne)."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    return np.linalg.solve(X.T @ X + penalite * np.eye(X.shape[1]), X.T @ y)


def produits(zoff, zdef):
    """Les 5 produits « attaque × ce que la défense concède » (écarts types)."""
    return np.array([zoff[CAR_OFF.index(o)] * zdef[CAR_DEF.index(d)] for o, d in PAIRES_E])


def ajustement_equipes(forme, param, a, b, zoff, zdef):
    """LE CODE À BRANCHER côté équipes : g (borné à ±BORNE_G) à appliquer aux points par possession de l'attaquant.
    forme 'T' : param = table (profil offensif × profil défensif) ; forme 'L' : param = les 5 coefficients."""
    if forme == 'T':
        if a is None or b is None or a < 0 or b < 0:
            return 0.0
        return float(np.asarray(param)[int(a)][int(b)])
    if zoff is None or zdef is None:
        return 0.0
    return float(np.clip(produits(zoff, zdef) @ np.asarray(param, float), -BORNE_G, BORNE_G))


def proba_ajustee(r, g_dom, g_ext, pente=COMMUN_EQUIPE[4]):
    """% de victoire à domicile du modèle 747 avec les points par possession ajustés (r : sortie de possessions_simulees)."""
    pa, qa, pb, qb, n = r[3]
    if g_dom == 0 and g_ext == 0:
        return EP.pente(r[0], pente)
    return EP.pente(EP.proba_victoire(pa * (1 + g_dom), qa, pb * (1 + g_ext), qb, n)[0], pente)


# ------------------------------------------------------------------------------------------------- préparation
def production(M, regle_j):
    """La prévision actuelle (celle de previsions.py) pour chaque joueur ayant joué : algo 748 pour les statistiques
    retenues, moyenne de la saison pour les autres. Rend un dict de tableaux alignés (une ligne par joueur × match)."""
    par = {}
    for s, x in regle_j.items():
        par.setdefault((x['reglage']['demi_vie'], x['reglage']['poids_minutes']), []).append(s)
    base = None
    P = None
    for (hv, m0), stats in sorted(par.items()):
        L = EJ.rejouer(M, None, hv, m0)
        if base is None:
            base = L
            P = np.array([l[4] for l in L], dtype=float)             # témoin (moyenne de la saison) partout
        assert len(L) == len(base)
        for s in stats:
            if regle_j[s].get('retenu'):
                j = IDX[s]
                k = 6 if regle_j[s]['reglage']['adversaire'] else 5
                P[:, j] = [l[k][j] for l in L]
    return {'i': np.array([l[0] for l in base]), 'comp': np.array([l[1] for l in base]),
            'saison': np.array([l[2] for l in base]), 'v': np.array([l[3] for l in base], dtype=float), 'p': P,
            'pid': [l[7] for l in base], 'nom': [l[8] for l in base]}


def noms_equipes(dossier, saisons=EXEMPLES):
    out = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        s = int(os.path.basename(f)[1:5])
        if not saisons[0] <= s <= saisons[1]:
            continue
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for r in d.get('resultats') or []:
            for a, b in (('homecode', 'hometeam'), ('awaycode', 'awayteam')):
                if r.get(a) and r.get(b):
                    out[(d['saison'][0], r[a])] = r[b].title()
    return out


def joli_nom(nom):
    if not nom:
        return ''
    if ',' in nom:
        a, b = nom.split(',', 1)
        nom = f'{b.strip()} {a.strip()}'
    return nom.title()


class Profils:
    """Tout ce qu'il faut pour classer joueurs et équipes : références par (compétition, saison) et centres."""

    def __init__(self, UJ, UO, UD, saisons_centres, k_j, k_e):
        self.ref_j = references({k: [u[3] for u in L] for k, L in UJ.items()})
        self.ref_o = references({k: [u[1] for u in L] for k, L in UO.items()})
        self.ref_d = references({k: [u[1] for u in L] for k, L in UD.items()})
        Z, _ = matrice_z(UJ, self.ref_j, saisons_centres)
        self.c_j, _ = kmoyennes(Z, k_j)
        self.c_o, self.c_d = {}, {}
        for c in COMPS:
            Z, _ = matrice_z(UO, self.ref_o, saisons_centres, (c,))
            self.c_o[c], _ = kmoyennes(Z, k_e[c]['attaque'])
            Z, _ = matrice_z(UD, self.ref_d, saisons_centres, (c,))
            self.c_d[c], _ = kmoyennes(Z, k_e[c]['defense'])

    def joueur(self, car, comp, saison):
        z = standardiser(car, reference_avant(self.ref_j, comp, saison))
        return (-1, None) if z is None else (int(affecter(z, self.c_j)[0]), z)

    def equipe(self, off, de, comp, saison):
        zo = standardiser(off, reference_avant(self.ref_o, comp, saison))
        zd = standardiser(de, reference_avant(self.ref_d, comp, saison))
        return (-1 if zo is None else int(affecter(zo, self.c_o[comp])[0]), zo,
                -1 if zd is None else int(affecter(zd, self.c_d[comp])[0]), zd)


def lignes_joueurs(prod, avant, M, PR):
    """Pour chaque ligne de `prod` : profil du joueur, profil défensif et caractéristiques défensives (z) de
    l'adversaire, et ce qu'il concède de chaque statistique (rapport à la compétition)."""
    n = len(prod['i'])
    a = np.full(n, -1)
    bp = np.full(n, -1)
    zd = np.full((n, len(CAR_DEF)), np.nan)
    conc = np.full((n, NS), np.nan)
    cache = {}
    for t in range(n):
        i, pid = int(prod['i'][t]), prod['pid'][t]
        av = avant[i]
        if not av or pid not in av['jo']:
            continue
        car, code, adv = av['jo'][pid]
        c, s = M[i]['comp'], M[i]['saison']
        a[t] = PR.joueur(car, c, s)[0]
        if (i, adv) not in cache:
            off, de, co = av['eq'][adv]
            cache[(i, adv)] = (PR.equipe(off, de, c, s), co)
        (_, _, kd, z), co = cache[(i, adv)]
        bp[t] = kd
        if z is not None:
            zd[t] = z
        if co is not None:
            conc[t] = co
    return {'a': a, 'bp': bp, 'zd': zd, 'conc': conc}


def observations_equipes(M, R, avant, PR):
    """Une observation par (match, attaquant) où le modèle 747 a une prévision et la feuille existe."""
    O = {k: [] for k in ('i', 'comp', 'saison', 'dom', 'a', 'b', 'y', 'pts', 'prev', 'zo', 'zd')}
    for i, (m, r) in enumerate(zip(M, R)):
        av = avant[i]
        st = m.get('stats')
        if r is None or not av or not st:
            continue
        po = (EP.possessions(st[0]) + EP.possessions(st[1])) / 2
        if po <= 0:
            continue
        pa, qa, pb, qb, n = r[3]
        c, s = m['comp'], m['saison']
        E = {code: PR.equipe(av['eq'][code][0], av['eq'][code][1], c, s) for code in (m['dom'], m['ext'])}
        for dom, att, de, ppp, t in ((1, m['dom'], m['ext'], pa, st[0]), (0, m['ext'], m['dom'], pb, st[1])):
            O['i'].append(i)
            O['comp'].append(c)
            O['saison'].append(s)
            O['dom'].append(dom)
            O['a'].append(E[att][0])
            O['b'].append(E[de][2])
            O['y'].append(t['Points'] / po / ppp - 1)
            O['pts'].append(t['Points'])
            O['prev'].append(n * ppp)
            O['zo'].append(E[att][1] if E[att][1] is not None else np.full(len(CAR_OFF), np.nan))
            O['zd'].append(E[de][3] if E[de][3] is not None else np.full(len(CAR_DEF), np.nan))
    return {k: np.array(v) for k, v in O.items()}


def matrice_produits(O):
    X = np.array([O['zo'][:, CAR_OFF.index(o)] * O['zd'][:, CAR_DEF.index(d)] for o, d in PAIRES_E]).T
    return X


def apprendre_E(O, comp, periode, forme, reglage, ka, kb):
    ok = (O['comp'] == comp) & (O['saison'] >= periode[0]) & (O['saison'] <= periode[1])
    if forme == 'T':
        ok &= (O['a'] >= 0) & (O['b'] >= 0)
        return table_equipes(O['y'][ok], O['a'][ok], O['b'][ok], ka, kb, reglage)
    X = matrice_produits(O)
    ok &= ~np.isnan(X).any(axis=1)
    return ridge(X[ok], O['y'][ok] - O['y'][ok].mean(), reglage)


def probas_E(M, R, O, comp, periode, forme, param):
    """(y, % témoin, % candidat) pour les matchs de la compétition et de la période où le modèle 747 a un %."""
    g = {}
    for t in range(len(O['i'])):
        if O['comp'][t] != comp or not dans(O['saison'][t], periode):
            continue
        zo, zd = O['zo'][t], O['zd'][t]
        manque = np.isnan(zo).any() or np.isnan(zd).any()
        g[(int(O['i'][t]), int(O['dom'][t]))] = ajustement_equipes(forme, param, int(O['a'][t]), int(O['b'][t]),
                                                                    None if manque else zo, None if manque else zd)
    y, p0, p1 = [], [], []
    for i, (m, r) in enumerate(zip(M, R)):
        if r is None or m['comp'] != comp or not dans(m['saison'], periode):
            continue
        y.append(m['pd'] > m['pe'])
        p0.append(EP.pente(r[0], COMMUN_EQUIPE[4]))
        p1.append(proba_ajustee(r, g.get((i, 1), 0.0), g.get((i, 0), 0.0)))
    return y, p0, p1


CONFIGS_E = [('T', k) for k in K_E] + [('L', k) for k in RIDGE_E]
CONFIGS_J = [(f, k) for f in FORMES_J for k in K_J]


def categories_J(LJ, j, forme, bornes):
    """Catégorie adverse de chaque ligne pour la statistique j : (C) tiers de ce que l'adversaire concède ; (P) profil défensif."""
    if forme == 'P':
        return LJ['bp']
    return tiers(LJ['conc'][:, j], bornes)


def arr(x, n=4):
    return [arr(v, n) for v in x] if isinstance(x, (list, tuple, np.ndarray)) else round(float(x), n)


# ------------------------------------------------------------------------------------------------- principal
def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    sans_jugement = '--sans-jugement' in argv
    dossier = args[0] if args else os.path.join(ICI, 'brut')
    sortie = args[1] if len(args) > 1 else SORTIE
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    M = EJ.charger_joueurs(dossier)
    print(f'{len(M)} matchs', flush=True)
    avant, saisons_j, saisons_e, fin = parcourir(M)
    UJ, UO, UD = unites_saison(saisons_j, saisons_e)
    ref_j = references({k: [u[3] for u in L] for k, L in UJ.items()})
    ref_o = references({k: [u[1] for u in L] for k, L in UO.items()})
    ref_d = references({k: [u[1] for u in L] for k, L in UD.items()})

    # ================================================================ PARTIE A : nombre de profils (validation)
    Zf, _ = matrice_z(UJ, ref_j, CENTRES_VALIDATION)
    Zv, _ = matrice_z(UJ, ref_j, VALIDATION)
    k_j, det_j = choisir_k(Zf, Zv, K_JOUEURS)
    print(f'Profils de joueurs : k = {k_j} ({len(Zf)} joueurs-saisons d’apprentissage, {len(Zv)} de validation)', det_j, flush=True)
    k_e, det_e = {}, {}
    for c in COMPS:
        k_e[c], det_e[c] = {}, {}
        for cote, U, ref in (('attaque', UO, ref_o), ('defense', UD, ref_d)):
            Zf_, _ = matrice_z(U, ref, CENTRES_VALIDATION, (c,))
            Zv_, _ = matrice_z(U, ref, VALIDATION, (c,))
            k_e[c][cote], det_e[c][cote] = choisir_k(Zf_, Zv_, K_EQUIPES)
            det_e[c][cote]['n_apprentissage'], det_e[c][cote]['n_validation'] = len(Zf_), len(Zv_)
            print(f'Profils d’équipes {NOM_COMP[c]} {cote} : k = {k_e[c][cote]}', det_e[c][cote], flush=True)
    PV = Profils(UJ, UO, UD, CENTRES_VALIDATION, k_j, k_e)       # centres de la phase de réglage
    PF = Profils(UJ, UO, UD, CENTRES_FINAUX, k_j, k_e)           # centres définitifs

    noms_j = nommer(PF.c_j, CAR_J, ARCH_J)
    noms_o = {c: nommer(PF.c_o[c], CAR_OFF, ARCH_OFF) for c in COMPS}
    noms_d = {c: nommer(PF.c_d[c], CAR_DEF, ARCH_DEF) for c in COMPS}
    club = noms_equipes(dossier)

    # ---- description des profils de joueurs
    Zt, Et = matrice_z(UJ, ref_j, CENTRES_FINAUX)
    lab_t = affecter(Zt, PF.c_j)
    brut = {(e[0], e[1], e[2]): u for (c, s), L in UJ.items() for u in L for e in [(c, s, u[0])]}
    profils_j = []
    for q in range(k_j):
        membres = [Et[t] for t in np.where(lab_t == q)[0]]
        X = np.array([brut[(e[0], e[1], e[2])][3] for e in membres])
        d = {'id': q, 'nom': noms_j[q], 'traits': traits(PF.c_j[q], CAR_J, 5), 'centre': arr(PF.c_j[q], 3),
             'moyennes': {n: round(float(x), 2 if n.startswith('part') else 1) for n, x in zip(CAR_J, X.mean(axis=0))},
             'part_pct': {c: round(100 * sum(1 for e in membres if e[0] == c) / max(1, sum(1 for e in Et if e[0] == c)), 1) for c in COMPS},
             'exemples': {}}
        profils_j.append(d)
    for c in COMPS:
        for s in EXEMPLES:
            L = UJ.get((c, s), [])
            if not L or (c, s) not in ref_j:
                continue
            Z = np.array([standardiser(u[3], ref_j[(c, s)]) for u in L])
            lab = affecter(Z, PF.c_j)
            for q in range(k_j):
                top = sorted((L[t] for t in np.where(lab == q)[0]), key=lambda u: -u[4])[:4]
                profils_j[q]['exemples'].setdefault(c, {})[f'{s}-{(s + 1) % 100:02d}'] = [
                    f"{joli_nom(u[1])} ({club.get((c, u[2]), u[2])})" for u in top]
    for d in profils_j:
        print(f"  joueur {d['id']} « {d['nom']} » {d['part_pct']} {d['traits']}", flush=True)

    # ---- description des profils d'équipes
    profils_e = {}
    for c in COMPS:
        profils_e[c] = {}
        for cote, U, ref, C, noms, car in (('attaque', UO, ref_o, PF.c_o[c], noms_o[c], CAR_OFF),
                                           ('defense', UD, ref_d, PF.c_d[c], noms_d[c], CAR_DEF)):
            Z, E = matrice_z(U, ref, CENTRES_FINAUX, (c,))
            lab = affecter(Z, C)
            bruts = {(cc, s, u[0]): u[1] for (cc, s), L in U.items() for u in L}
            P = []
            for q in range(len(C)):
                mem = [E[t] for t in np.where(lab == q)[0]]
                X = np.array([bruts[(e[0], e[1], e[2])] for e in mem])
                P.append({'id': q, 'nom': noms[q], 'traits': traits(C[q], car, 3), 'centre': arr(C[q], 3),
                          'moyennes': {n: round(float(x), 3) for n, x in zip(car, X.mean(axis=0))},
                          'part_pct': round(100 * len(mem) / max(1, len(E)), 1), 'exemples': {}})
            for s in EXEMPLES:
                L = U.get((c, s), [])
                if not L or (c, s) not in ref:
                    continue
                lab_s = affecter(np.array([standardiser(u[1], ref[(c, s)]) for u in L]), C)
                for q in range(len(C)):
                    P[q]['exemples'][f'{s}-{(s + 1) % 100:02d}'] = sorted(club.get((c, L[t][0]), L[t][0]) for t in np.where(lab_s == q)[0])
            profils_e[c][cote] = {'k': len(C), 'selection': det_e[c][cote], 'caracteristiques': car, 'profils': P}
            for d in P:
                print(f"  {NOM_COMP[c]} {cote} {d['id']} « {d['nom']} » {d['part_pct']} % {d['traits']}", flush=True)

    # ================================================================ modèles de production
    prod = production(M, regle_j)
    R = EP.possessions_simulees(M, *COMMUN_EQUIPE[:4])
    LV, LF = lignes_joueurs(prod, avant, M, PV), lignes_joueurs(prod, avant, M, PF)
    OV, OF = observations_equipes(M, R, avant, PV), observations_equipes(M, R, avant, PF)
    sa, cp, gi = prod['saison'], prod['comp'], prod['i']
    m_app = (sa >= APPRENDRE[0]) & (sa <= APPRENDRE[1])
    m_sous = (sa >= SOUS_APPRENDRE[0]) & (sa <= SOUS_APPRENDRE[1])
    m_val = (sa >= VALIDATION[0]) & (sa <= VALIDATION[1])
    m_jug = (sa >= JUGER[0]) & (sa <= JUGER[1])
    print(f"{len(sa)} lignes de joueurs · profil connu : {round(100 * float((LF['a'] >= 0).mean()), 1)} %", flush=True)

    # ================================================================ PARTIE B : carte des effets (apprentissage)
    carte = {'periode': 'apprentissage 2008-09 → 2019-20',
             'lecture': ("joueurs : effet = écart moyen « réel − prévision actuelle » dans la case, une fois retiré le biais moyen du "
                         "profil (lignes = profils de joueurs dans l'ordre de profils_joueurs, colonnes = l'adversaire concède peu / "
                         "moyennement / beaucoup) ; équipes : lignes = styles offensifs, colonnes = styles défensifs"),
             'joueurs': {}, 'equipes': {}, 'plus_nets': {}}
    n_cases = 0
    for c in COMPS:
        mc = m_app & (cp == c) & (LF['a'] >= 0)
        b_def = {n: bornes_tiers(LF['zd'][mc, t]) for t, n in enumerate(CAR_DEF)}
        cj, nets, pts_def = {}, [], {}
        for j, s in enumerate(NOMS):
            res = prod['v'][:, j] - prod['p'][:, j]
            nb, mb, sb = moyenne_grappes(res[mc], LF['a'][mc], gi[mc], k_j)
            _, pb_, _ = moyenne_grappes(prod['p'][mc, j], LF['a'][mc], gi[mc], k_j)
            biais = {'biais_du_profil': arr(mb, 3), 'biais_erreur_type': arr(sb, 3), 'prevision_moyenne_du_profil': arr(pb_, 2)}
            # (1) ce que l'adversaire concède de cette statistique (carte complète)
            bc = bornes_tiers(LF['conc'][mc, j])
            croisements = [] if j == 0 else [('concede_cette_stat', tiers(LF['conc'][:, j], bc), 3)]
            croisements += [(n, tiers(LF['zd'][:, t], b_def[n]), 3) for t, n in enumerate(CAR_DEF)]
            croisements.append(('profil_defensif', LF['bp'], len(PF.c_d[c])))
            for nom_x, b, kb in croisements:
                ok = mc & (b >= 0)
                cel = LF['a'][ok] * kb + b[ok]
                n, moy, se = moyenne_grappes(res[ok], cel, gi[ok], k_j * kb)
                _, pm, _ = moyenne_grappes(prod['p'][ok, j], cel, gi[ok], k_j * kb)
                # on retire le biais moyen du profil : seul compte ce qui dépend de l'adversaire
                nl, ml, _ = moyenne_grappes(res[ok], LF['a'][ok], gi[ok], k_j)
                eff = moy - np.repeat(ml, kb)
                n_cases += int((n > 0).sum())
                if s == 'points' and nom_x in CAR_DEF:               # l'exemple de Lucas : les points selon ce que la défense concède
                    E3, S3, N3 = eff.reshape(k_j, kb), se.reshape(k_j, kb), n.reshape(k_j, kb)
                    pts_def[nom_x] = {'concede_peu': {'effet': arr(E3[:, 0], 2), 'erreur_type': arr(S3[:, 0], 2), 'n': N3[:, 0].astype(int).tolist()},
                                      'concede_beaucoup': {'effet': arr(E3[:, 2], 2), 'erreur_type': arr(S3[:, 2], 2), 'n': N3[:, 2].astype(int).tolist()}}
                if nom_x == 'concede_cette_stat':
                    cj[s] = {'bornes': arr(bc, 3), 'effet': arr(eff.reshape(k_j, kb), 3), 'erreur_type': arr(se.reshape(k_j, kb), 3),
                             'n': n.reshape(k_j, kb).astype(int).tolist()}
                for q in range(k_j):
                    for t in range(kb):
                        x = q * kb + t
                        if n[x] < 300 or se[x] <= 0 or (nom_x != 'profil_defensif' and t == 1):
                            continue
                        if nom_x == 'profil_defensif':
                            lib = f'contre une « {noms_d[c][t]} »'
                        elif nom_x == 'concede_cette_stat':
                            lib = f"contre une défense qui concède {'peu' if t == 0 else 'beaucoup'} de {LIB_STAT[s]}"
                        else:
                            lib = f"contre une défense qui concède {'peu' if t == 0 else 'beaucoup'} {LIB_DEF[nom_x]}"
                        nets.append({'stat': s, 'profil': noms_j[q], 'adversaire': lib, 'effet': round(float(eff[x]), 3),
                                     'erreur_type': round(float(se[x]), 3), 'n': int(n[x]), 'prevision_moyenne': round(float(pm[x]), 2),
                                     'effet_pct': round(float(100 * eff[x] / pm[x]), 1) if pm[x] > 0 else None,
                                     'rapport': round(float(eff[x] / se[x]), 1)})
            cj.setdefault(s, {}).update(biais)
        carte['joueurs'][c] = cj
        ma_c = m_app & (cp == c)
        carte.setdefault('joueur_a_15_points', {})[c] = joueur_a_15_points(
            prod['v'][ma_c, IDX['points']], prod['p'][ma_c, IDX['points']],
            LF['zd'][ma_c, CAR_DEF.index('points_concedes_par_possession')], gi[ma_c])
        carte.setdefault('points_selon_la_defense', {})[c] = pts_def
        nets.sort(key=lambda d: -abs(d['rapport']))
        par_stat = {}
        for d in nets:
            if len(par_stat.setdefault(d['stat'], [])) < 2:
                par_stat[d['stat']].append(d)
        carte.setdefault('plus_nets_par_stat', {})[c] = par_stat
        carte['plus_nets'][c] = {'joueurs': nets[:20], 'cases_regardees': len(nets),
                                 'au_dela_de_3_erreurs_types': sum(1 for d in nets if abs(d['rapport']) > 3),
                                 'attendues_par_hasard': round(0.0027 * len(nets), 1)}
        # ---- équipes
        oc = (OF['comp'] == c) & (OF['saison'] >= APPRENDRE[0]) & (OF['saison'] <= APPRENDRE[1]) & (OF['a'] >= 0) & (OF['b'] >= 0)
        ka, kb = len(PF.c_o[c]), len(PF.c_d[c])
        cel = OF['a'][oc] * kb + OF['b'][oc]
        n, moy, se = moyenne_grappes(OF['pts'][oc] - OF['prev'][oc], cel, OF['i'][oc], ka * kb)
        _, my, sy = moyenne_grappes(100 * OF['y'][oc], cel, OF['i'][oc], ka * kb)
        inter, _ = interaction_centree(OF['y'][oc], OF['a'][oc], OF['b'][oc], ka, kb)
        # match entier : style offensif du club à domicile × style défensif du visiteur
        dm = oc & (OF['dom'] == 1)
        ec, lg, celm, gm = [], [], [], []
        for t in np.where(dm)[0]:
            i = int(OF['i'][t])
            m, r = M[i], R[i]
            ec.append((m['pd'] - m['pe']) - r[1])
            lg.append(EP.ll(EP.pente(r[0], COMMUN_EQUIPE[4]), m['pd'] > m['pe']))
            celm.append(OF['a'][t] * kb + OF['b'][t])
            gm.append(i)
        ne, me, see = moyenne_grappes(ec, np.array(celm, dtype=int), np.array(gm), ka * kb)
        _, ml, sel = moyenne_grappes(lg, np.array(celm, dtype=int), np.array(gm), ka * kb)
        sh = lambda x, nd=2: arr(np.asarray(x).reshape(ka, kb), nd)
        carte['equipes'][c] = {'lignes_styles_offensifs': noms_o[c], 'colonnes_styles_defensifs': noms_d[c],
                               'n': n.reshape(ka, kb).astype(int).tolist(),
                               'points_reel_moins_prevu': sh(moy), 'points_erreur_type': sh(se),
                               'points_par_possession_pct': sh(my), 'points_par_possession_pct_erreur_type': sh(sy),
                               'interaction_pct': sh(100 * inter), 'n_matchs_domicile': ne.reshape(ka, kb).astype(int).tolist(),
                               'ecart_reel_moins_prevu': sh(me), 'ecart_erreur_type': sh(see),
                               'log_loss': sh(ml, 3), 'log_loss_erreur_type': sh(sel, 3),
                               'log_loss_ensemble': round(float(np.mean(lg)), 4)}
        netse = [{'attaque': noms_o[c][q], 'defense': noms_d[c][t], 'points': round(float(moy[q * kb + t]), 2),
                  'erreur_type': round(float(se[q * kb + t]), 2), 'n': int(n[q * kb + t]),
                  'rapport': round(float(moy[q * kb + t] / se[q * kb + t]), 1)}
                 for q in range(ka) for t in range(kb) if n[q * kb + t] >= 30 and se[q * kb + t] > 0]
        netse.sort(key=lambda d: -abs(d['rapport']))
        carte['plus_nets'][c]['equipes'] = netse[:8]
        carte['plus_nets'][c]['equipes_cases'] = len(netse)
        n_cases += len(netse)
        print(f'Carte {NOM_COMP[c]} — joueurs, les plus nets :', flush=True)
        for d in nets[:10]:
            print(f"   {d['stat']:16s} {d['profil']:24s} {d['adversaire']:70s} {d['effet']:+.2f} ± {d['erreur_type']:.2f} "
                  f"(prévu {d['prevision_moyenne']}, n {d['n']}, {d['rapport']:+.1f} e.t.)", flush=True)
        print(f"   {carte['plus_nets'][c]['au_dela_de_3_erreurs_types']} cases au-delà de 3 e.t. sur {len(nets)} "
              f"(hasard seul : {carte['plus_nets'][c]['attendues_par_hasard']})", flush=True)
        for d in netse[:4]:
            print(f"   équipes : {d['attaque']} contre {d['defense']} : {d['points']:+.2f} ± {d['erreur_type']:.2f} points (n {d['n']})", flush=True)
    carte['cases_regardees_total'] = n_cases

    # ================================================================ PARTIE C : réglages sur la validation
    choix_J, choix_E = {}, {}
    for c in COMPS:
        choix_J[c] = {}
        ms, mv = m_sous & (cp == c), m_val & (cp == c)
        for j, s in enumerate(NOMS):
            v, p = prod['v'][:, j], prod['p'][:, j]
            best = None
            for forme, K in CONFIGS_J:
                if j == 0 and forme == 'C':
                    continue
                bornes = bornes_tiers(LV['conc'][ms & (LV['a'] >= 0), j]) if forme == 'C' else None
                b = categories_J(LV, j, forme, bornes)
                kb = 3 if forme == 'C' else len(PV.c_d[c])
                F = table_appariement(v[ms], p[ms], LV['a'][ms], b[ms], k_j, kb, K)
                g = gain_eam(v[mv], p[mv], appliquer_table(p[mv], LV['a'][mv], b[mv], F), gi[mv])
                if best is None or g.get('gain_pct', -999) > best[2].get('gain_pct', -999):
                    best = (forme, K, g)
            choix_J[c][s] = {'forme': best[0], 'K': best[1], 'validation': best[2]}
        ka, kb = len(PV.c_o[c]), len(PV.c_d[c])
        best = None
        for forme, reg in CONFIGS_E:
            par = apprendre_E(OV, c, SOUS_APPRENDRE, forme, reg, ka, kb)
            g = gain_log_loss(*probas_E(M, R, OV, c, VALIDATION, forme, par))
            print(f'  validation équipes {NOM_COMP[c]} forme {forme} réglage {reg} : {g}', flush=True)
            if best is None or g['gain'] > best[2]['gain']:
                best = (forme, reg, g)
        choix_E[c] = {'forme': best[0], 'reglage': best[1], 'validation': best[2]}
        print(f'Validation {NOM_COMP[c]} — équipes : {choix_E[c]}', flush=True)
        print(f'Validation {NOM_COMP[c]} — joueurs : ' + ' · '.join(
            f"{s} {x['forme']}/{x['K']} {x['validation'].get('gain_pct')}±{x['validation'].get('erreur_type_pct')}" for s, x in choix_J[c].items()), flush=True)

    if sans_jugement:
        print('--sans-jugement : arrêt avant la période jugée, rien n’est écrit.', flush=True)
        return 0

    # ================================================================ PARTIE C : jugement unique
    test = {'joueurs': {}, 'equipes': {}}
    tables = {'joueurs': {}, 'equipes': {}}
    for c in COMPS:
        # ---- équipes
        x = choix_E[c]
        ka, kb = len(PF.c_o[c]), len(PF.c_d[c])
        par = apprendre_E(OF, c, APPRENDRE, x['forme'], x['reglage'], ka, kb)
        g = gain_log_loss(*probas_E(M, R, OF, c, JUGER, x['forme'], par))
        ok = bool(g['n'] >= SEUIL_N and g['gain'] >= SEUIL_GAIN_EQUIPE and g['gain'] > SEUIL_ET * g['erreur_type']
                  and x['validation']['gain'] > 0)
        test['equipes'][c] = {'forme': x['forme'], 'reglage': x['reglage'], 'validation': x['validation'], 'juge': g,
                              'assez_de_matchs': bool(g['n'] >= SEUIL_N),
                              'info_2020_21_seule': gain_log_loss(*probas_E(M, R, OF, c, (2020, 2020), x['forme'], par)),
                              'info_2021_26_seule': gain_log_loss(*probas_E(M, R, OF, c, (2021, 2025), x['forme'], par)),
                              'retenu': ok}
        tables['equipes'][c] = {'forme': x['forme'], 'parametre': arr(par, 5),
                                'lecture': ('table : lignes = profils offensifs, colonnes = profils défensifs' if x['forme'] == 'T'
                                            else 'coefficients des produits ' + ', '.join(f'{o}×{d}' for o, d in PAIRES_E))}
        print(f"JUGEMENT équipes {NOM_COMP[c]} : {g} · {'RETENU' if ok else 'non retenu'}", flush=True)
        # ---- joueurs
        test['joueurs'][c], tables['joueurs'][c] = {}, {}
        ma, mj = m_app & (cp == c), m_jug & (cp == c)
        for j, s in enumerate(NOMS):
            x = choix_J[c][s]
            v, p = prod['v'][:, j], prod['p'][:, j]
            bornes = bornes_tiers(LF['conc'][ma & (LF['a'] >= 0), j]) if x['forme'] == 'C' else None
            b = np.where(cp == c, categories_J(LF, j, x['forme'], bornes), -1)    # les autres compétitions : jamais ajustées ici
            kb = 3 if x['forme'] == 'C' else len(PF.c_d[c])
            F = table_appariement(v[ma], p[ma], LF['a'][ma], b[ma], k_j, kb, x['K'])
            G = table_appariement(v[ma], p[ma], LF['a'][ma], b[ma], k_j, kb, x['K'], par_profil=False)
            pJ, pG = appliquer_table(p, LF['a'], b, F), appliquer_table(p, LF['a'], b, G)
            g = gain_eam(v[mj], p[mj], pJ[mj], gi[mj])
            gv = x['validation']
            base = bool(g.get('n', 0) >= SEUIL_N and g.get('gain_pct', -1) > SEUIL_ET * g.get('erreur_type_pct', 1e9)
                        and gv.get('gain_pct', -1) > 0)
            retenu = bool(base and g['gain_pct'] >= SEUIL_GAIN_JOUEUR)
            reel = bool(base and not retenu and g['gain_pct'] >= SEUIL_EFFET_REEL)
            d = {'forme': x['forme'], 'K': x['K'], 'validation': gv, 'juge': g,
                 'prevision_actuelle': 'algo 748' if regle_j[s].get('retenu') else 'moyenne de la saison',
                 'info_adversaire_general': gain_eam(v[mj], p[mj], pG[mj], gi[mj]),
                 'info_profil_au_dela_du_general': gain_eam(v[mj], pG[mj], pJ[mj], gi[mj]),
                 'info_2020_21_seule': gain_eam(v[mj & (sa == 2020)], p[mj & (sa == 2020)], pJ[mj & (sa == 2020)], gi[mj & (sa == 2020)]),
                 'info_2021_26_seule': gain_eam(v[mj & (sa > 2020)], p[mj & (sa > 2020)], pJ[mj & (sa > 2020)], gi[mj & (sa > 2020)]),
                 'part_des_cas_ajustes_pct': round(100 * float(((LF['a'][mj] >= 0) & (b[mj] >= 0)).mean()), 1),
                 'retenu': retenu, 'effet_reel_mais_petit': reel}
            # fourchettes « 8 fois sur 10 » (table de l'étude 748) : couverture sans et avec le facteur
            if regle_j[s].get('retenu'):
                Q = regle_j[s]['fourchettes']
                d['couverture_80_pct'] = {'sans_facteur': couverture(Q, p[mj], v[mj], s == 'evaluation'),
                                          'avec_facteur': couverture(Q, pJ[mj], v[mj], s == 'evaluation')}
                cv = d['couverture_80_pct']['avec_facteur']
                d['fourchettes_a_reapprendre'] = bool(cv is None or not COUVERTURE_OK[0] <= cv <= COUVERTURE_OK[1])
            test['joueurs'][c][s] = d
            tables['joueurs'][c][s] = {'forme': x['forme'], 'bornes_tiers': arr(bornes, 4) if bornes else None,
                                       'table': arr(F, 4), 'retenu': retenu, 'effet_reel_mais_petit': reel}
            print(f"JUGEMENT joueurs {NOM_COMP[c]} {s:18s} {x['forme']}/{x['K']:<5d} gain {g.get('gain_pct')} % ± {g.get('erreur_type_pct')} "
                  f"(n {g.get('n')}) · validation {gv.get('gain_pct')} · général {d['info_adversaire_general'].get('gain_pct')} · "
                  f"profil en plus {d['info_profil_au_dela_du_general'].get('gain_pct')} ± {d['info_profil_au_dela_du_general'].get('erreur_type_pct')} · "
                  f"{'RETENU' if retenu else 'effet réel mais petit' if reel else 'non'}", flush=True)

    # ================================================================ ce que ça changerait (état actuel, 2026-27)
    concret = exemples_concrets(prod, fin, PF, tables, test, noms_j, noms_d, club)

    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 782,
           'regle': ("profils appris sans fuite du futur (k-moyennes, k choisi sur la validation : stabilité + silhouette) ; carte des "
                     "effets sur 2008-09 → 2019-20 (descriptive) ; test jugé une fois sur 2020-21 + 2021-22 → 2025-26, par compétition : "
                     "équipes retenues si ≥ 1000 matchs, gain ≥ 0,001 de log loss, > 3 erreurs types, positif sur la validation ; "
                     "joueurs retenus si ≥ 1000 cas, gain d'EAM ≥ 2 % (seuil du 748), > 3 erreurs types, positif sur la validation ; "
                     "« effet réel mais petit » = pareil avec 0,1 % ≤ gain < 2 % (information, rien n'est branché)"),
           'limites': "la source ne donne ni les points dans la raquette ni les postes : « jeu intérieur » = tirs et points à 2",
           'donnees': {'matchs': len(M), 'lignes_joueurs': int(len(sa)),
                       'lignes_profil_connu_pct': round(100 * float((LF['a'] >= 0).mean()), 1)},
           'profils_joueurs': {'k': k_j, 'selection': det_j, 'caracteristiques': CAR_J, 'profils': profils_j,
                               'n_joueurs_saisons': int(len(Zt))},
           'profils_equipes': profils_e,
           'carte_des_effets': carte,
           'test': test,
           'tables': tables,
           'ce_que_ca_changerait': concret,
           'retenus': {'equipes': [c for c in COMPS if test['equipes'][c]['retenu']],
                       'joueurs': {c: [s for s in NOMS if test['joueurs'][c][s]['retenu']] for c in COMPS},
                       'effets_reels_mais_petits': {c: [s for s in NOMS if test['joueurs'][c][s]['effet_reel_mais_petit']] for c in COMPS}}}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, separators=(',', ':'),
                  default=lambda o: o.tolist() if isinstance(o, np.ndarray) else o.item())
    print(json.dumps(rap['retenus'], ensure_ascii=False), flush=True)
    print(f'Écrit : {sortie} ({os.path.getsize(sortie) // 1024} Ko)', flush=True)
    return 0


def couverture(Q, c, v, negatif=False):
    """Part (en %) des valeurs réelles dans la fourchette « 8 fois sur 10 » de l'étude 748 posée autour de c."""
    c, v = np.asarray(c, float), np.asarray(v, float)
    if not len(c):
        return None
    hauts = np.array([q[1] for q in Q])
    idx = np.minimum(np.searchsorted(hauts, c, side='left'), len(Q) - 1)
    lo = c + np.array([q[2] for q in Q])[idx]
    hi = c + np.array([q[3] for q in Q])[idx]
    if not negatif:
        lo, hi = np.maximum(lo, 0), np.maximum(hi, 0)
    return round(float(100 * ((v >= lo) & (v <= hi)).mean()), 1)


def exemples_concrets(prod, fin, PF, tables, test, noms_j, noms_d, club, par_comp=3):
    """Pour les joueurs les plus utilisés de 2026-27 : leur dernière prévision de points (et des statistiques
    signalées par le test), et ce qu'elle deviendrait contre l'adversaire le plus et le moins favorable d'aujourd'hui."""
    out = {}
    dern = {}
    for t in range(len(prod['i'])):
        if prod['saison'][t] == EXEMPLES[1]:
            dern[(prod['comp'][t], prod['pid'][t])] = t
    for c in COMPS:
        signalees = [s for s in NOMS if test['joueurs'][c][s]['retenu'] or test['joueurs'][c][s]['effet_reel_mais_petit']]
        stats = ['points'] + [s for s in signalees if s != 'points']
        eq = {}
        for (cc, code), (off, de, co) in fin['eq'].items():
            if cc == c and (c, code) in club and any(k[0] == c and v[3] == code and v[1] == EXEMPLES[1] for k, v in fin['jo'].items()):
                eq[code] = (PF.equipe(off, de, c, EXEMPLES[1])[2], co)
        cand = sorted(((k, v) for k, v in fin['jo'].items() if k[0] == c and v[1] == EXEMPLES[1] and v[0] is not None and k in dern),
                      key=lambda kv: -prod['p'][dern[kv[0]], IDX['points']])[:par_comp]
        L = []
        for (cc, pid), (car, saison, nom, code) in cand:
            a = PF.joueur(car, c, EXEMPLES[1])[0]
            d = {'joueur': joli_nom(nom), 'club': club.get((c, code), code), 'profil': noms_j[a] if a >= 0 else None, 'stats': {}}
            for s in stats:
                T = tables['joueurs'][c][s]
                base = float(prod['p'][dern[(c, pid)], IDX[s]])
                vals = []
                for adv, (kd, co) in eq.items():
                    if adv == code:
                        continue
                    if T['forme'] == 'P':
                        b = kd
                    else:
                        b = int(tiers([co[IDX[s]]], T['bornes_tiers'])[0]) if co is not None else -1
                    vals.append((facteur_appariement(T['table'], a, b), club.get((c, adv), adv)))
                if not vals:
                    continue
                lo, hi = min(vals), max(vals)
                d['stats'][s] = {'prevision_actuelle': round(base, 1), 'signalee_par_le_test': s in signalees,
                                 'au_plus_bas': [round(base * lo[0], 1), lo[1]], 'au_plus_haut': [round(base * hi[0], 1), hi[1]]}
            L.append(d)
        out[c] = L
    return out


if __name__ == '__main__':
    sys.exit(main(sys.argv))
