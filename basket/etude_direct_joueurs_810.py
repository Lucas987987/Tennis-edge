#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_direct_joueurs_810.py — paquet 810 (08/12/2026, Lucas : « refaire la Demande en direct pour qu'elle soit
juste partout »). Étude privée, aucune cote ; rien de public en dehors de ce que basket/previsions.py publie.

L'étude 807 (basket/etude_direct_joueurs.py) a montré que l'estimation « au moins N » en direct de la page (attendu
restant = valeur d'avant-match × part du temps restant) annonce trop haut presque partout. Ici : un modèle du RESTANT
d'un joueur (ce qu'il ajoutera d'ici la fin), qui tient compte de ses minutes restantes probables, de son rendement
dans le match en cours, et d'une loi du restant apprise.

RÈGLE (écrite ici AVANT tout calcul du paquet 810 ; elle ne bouge plus) :
  Périodes. 2021-22 → 2025-26 a DÉJÀ été regardée par l'étude 807 : elle sert à APPRENDRE (tout : paramètres et lois).
    Le modèle est JUGÉ UNE SEULE FOIS sur 2026-27 (saison en cours ; le modèle 810 n'y a jamais été essayé avant le
    jugement). Validation interne, pour information et pour repérer une erreur de programmation seulement : le même
    modèle appris sur 2021-22 → 2024-25 et regardé sur 2025-26 ; elle ne change ni la forme ni les paramètres publiés
    (réappris ensuite sur 2021-22 → 2025-26).
  Données, contrôle de cohérence, instantanés, valeurs attendues d'avant-match, statistiques : ceux de l'étude 807, par
    son propre code (etude_direct_joueurs.preparer) : 7 instantanés par match (milieu de chaque quart-temps, fin des
    quarts 1, 2, 3), valeur finale = feuille de match, prolongation comprise ; une statistique n'est jugée que si au
    moins 99 % des lignes reconstruites concordent avec la feuille (contrôle de 807, toutes saisons). En plus, lus dans
    le jeu par jeu à chaque instantané : le joueur est-il sur le terrain, l'écart au score (valeur absolue).
    Ce que la page connaît en direct, et rien d'autre : ce qu'a déjà le joueur (cur), ses minutes jouées (mj), ses
    fautes, s'il est sur le terrain, le score, le quart-temps et le chrono ; avant le match : sa valeur attendue (s0)
    et ses minutes attendues (m0). Le flux en direct ne dit pas qui était titulaire : les minutes déjà jouées et
    « sur le terrain » en tiennent lieu (écrit avant ; pas de paramètre « titulaire »).
  FORME DU MODÈLE (fixée ici). r = part du temps réglementaire restante, T = 40 × r, t = 40 − T, e = |écart au score|.
   1. Minutes restantes attendues (6 paramètres par compétition, communs à toutes les statistiques) :
        p_prol = min(1, c / √(T + 1) × exp(−e² / (2 × 3,6 × (T + 1))))         (3,6 = variance de l'écart par minute, fixée)
        Te     = T + 5 × p_prol                                                 (temps restant, prolongation comprise)
        part   = borné[0 ; 1]((k × m0 / 40 + mj) / (k + t))                     (sa part du temps de jeu : attendue, rétrécie vers celle du match)
        G      = borné[0 ; 1]((e / √(3,6 × (T + 1)) − 1) / 2)                   (match plié : 0 = serré, 1 = plié)
        part'  = part + h × G × (5/12 − part)                                   (match plié : tout le monde se rapproche de la part moyenne)
        base   = part' × Te + (sur_terrain − part') × τ × (1 − exp(−Te / τ))    (celui qui est sur le terrain y reste un moment)
        min_restantes = borné[0 ; Te](a × base × exp(−g × max(0, fautes − 1 − 3 × (1 − r))))   (gêné par les fautes ; 5 fautes → 0)
      c : fréquence des prolongations (estimateur des moments : nombre de matchs allés en prolongation / somme du
      noyau, sur les instantanés d'apprentissage) ; a, k, τ, g, h : moindres carrés sur les minutes restantes réelles.
   2. Attendu restant d'une statistique (3 paramètres par statistique et compétition : f, d, K) :
        taux = (K × s0 / max(m0 ; 1) + cur) / (K + mj)                          (rendement par minute d'avant-match, rétréci vers celui du match ; K en minutes)
        mu   = f × (1 + d × (1 − r)) × taux × min_restantes        (minutes : mu = f × (1 + d × (1 − r)) × min_restantes, K sans objet)
        mu borné à ≥ 0 sauf pour l'évaluation (qui peut baisser).
      Moindres carrés pondérés (poids 1 / (0,5 + |s0| × r)) sur le restant réel (final − cur).
   3. Loi du restant, APPRISE (pas de paramètre libre : des fréquences) : pour chaque statistique et chacun des 7
      instantanés, les cas d'apprentissage rangés selon mu en 10 groupes, plus fins aux deux bouts (bornes aux rangs
      0, 4, 12, 25, 40, 55, 70, 82, 92, 98, 100 %) ; dans chaque groupe, la fréquence de « restant ≥ x » pour x = 1, 2,
      3… (minutes : x = 0,05 puis 1, 2, 3…), arrondie au millième. Lecture : interpolation linéaire selon mu entre les
      groupes (hors des groupes : le plus proche), selon x entre deux seuils (minutes), et selon r entre les deux
      instantanés voisins. mu ≤ 0 → 0 % (sauf évaluation).
   4. « Au moins N » : 100 % si N ≤ cur ; 0 % si 5 fautes ; sinon la loi lue avec mu, x = N − cur et r.
      PAS de % hors de la fenêtre des instantanés (de 5 minutes de jeu à 5 minutes de la fin : 0,125 ≤ r ≤ 0,875) ni en
      prolongation : la fenêtre est celle des instantanés jugés, fixée ici, pas choisie après coup.
   Les paramètres et les tables sont arrondis AVANT le jugement : le modèle jugé est exactement le modèle publié.
   Nombre de paramètres : 3 propres à chaque (compétition, statistique) + les 6 du modèle de minutes de la compétition
   (partagés par toutes ses statistiques ; pour la statistique « minutes » : 6 + 2).
  Questions (celles de 807) : pour chaque (joueur, statistique, instantané), N = cur+1, cur+2, … (entiers au-dessus de
    cur) ; on garde les N dont le % estimé est entre 5 % et 95 %, les 6 premiers au plus ; arrêt dès que le % passe
    sous 5 %. Joueur éliminé : aucune question.
  Critère (758/764) : % annoncés par tranches de 10 % ; dans chaque tranche d'au moins 200 questions, |% annoncé moyen
    − fréquence réelle| ≤ 3 points. EN PLUS, le même contrôle (mêmes tranches, même seuil de 200, même tolérance) À
    CHAQUE MOMENT du match : début (Q1 05:00, fin Q1), milieu (Q2 05:00, fin Q2, Q3 05:00), fin (fin Q3, Q4 05:00).
    VÉRIFIÉ = les 4 contrôles passent (global + 3 moments). Chaque compétition À PART, statistique par statistique.
    Moins de 1 000 cas (lignes joueur × match ayant au moins une question) sur 2026-27 : jugé quand même, marqué
    « provisoire », et NON branché.
  Branchement : basket/previsions.py publie, pour les (compétition, statistique) VÉRIFIÉES et non provisoires, les
    paramètres et les tables ; la page affiche alors le % du modèle 810 dans la fenêtre ; ailleurs elle garde le
    comportement du paquet 809. Rien n'est rattrapé après coup : une (compétition, statistique) qui échoue reste sans %.
  AMENDEMENT DU POINT 3, UN SEUL, écrit AVANT le jugement (2026-27 n'avait été ni calculée ni affichée : mise au point
    avec --sans-jugement) : la première écriture du point 3 rangeait les cas en 8 groupes égaux, avec une ligne
    « mu = 0 → 0 % ». Sur la période d'APPRENTISSAGE elle-même (donc sans rien apprendre de 2026-27), elle annonçait
    trop bas aux deux bouts (au-delà du centre du dernier groupe la table ne monte plus ; sous le centre du premier,
    la droite vers 0 est fausse pour un joueur pas encore entré) : défaut de construction de la table. Remplacée par
    les 10 groupes plus fins aux bouts, sans ligne « mu = 0 ». Rien d'autre n'a changé (ni le point 1, ni le point 2,
    ni le critère) et rien ne changera après le jugement.
  À savoir (écrit avant) : une trentaine de (compétition, statistique) sont jugées, chacune sur 4 contrôles et des
    dizaines de tranches ; les instantanés d'un même match ne sont pas indépendants ; 2026-27 n'a que le début de la
    saison (valeurs d'avant-match moins sûres qu'en fin de saison). Un échec de justesse comme une réussite de
    justesse peuvent tenir en partie à la chance ; le critère reste celui écrit ici.

NOTES D'EXÉCUTION (écrites APRÈS le jugement ; la règle ci-dessus n'a pas été touchée) :
  - Données : 2 936 matchs avec jeu par jeu cohérent (EuroLeague 1 840, EuroCup 1 096), aucun écarté. 2026-27 : 150
    matchs EuroLeague (3 277 lignes joueur × match) et 128 matchs EuroCup (2 400 lignes), tous cohérents : plus de 1 000
    cas pour chaque (compétition, statistique), aucun verdict « provisoire ». Minutes d'EuroCup non jugées (98,93 % de
    lignes concordantes, sous les 99 %, comme en 807). Sur le terrain : 10 joueurs exactement dans 20 543 instantanés
    sur 20 552.
  - Mise au point : --sans-jugement jusqu'au jugement (2026-27 ni calculée ni affichée) ; un seul amendement (point 3,
    écrit dans la règle) ; modèle JavaScript de la page comparé au Python avant le jugement (écart 0).
  - Paramètres des minutes restantes (a, k, τ, g, h, c) : EuroLeague 0,9924 ; 198,1 ; 1,417 ; 0,433 ; 0,7957 ; 0,3034 —
    EuroCup 0,988 ; 75,75 ; 1,23 ; 0,3174 ; 0,6874 ; 0,3657. Lecture : les minutes déjà jouées renseignent peu sur la
    suite (k grand : la rotation ramène chacun vers son temps de jeu habituel), « sur le terrain » vaut à peine plus
    d'une minute, une faute de trop coûte 27 à 35 % des minutes restantes, un match plié rapproche chacun de la part
    moyenne (h ≈ 0,7 à 0,8). Erreur absolue moyenne sur les minutes restantes : 3,28 (EuroLeague) et 3,13 (EuroCup),
    contre 3,39 et 3,27 pour « minutes attendues × temps restant » : le gain sur l'ATTENDU est petit (1 à 4 % selon la
    statistique) ; ce qui corrige l'estimation, c'est surtout la LOI du restant apprise instant par instant.
  - JUGEMENT, UNE FOIS, sur 2026-27 (pire écart en points, global / début / milieu / fin ; entre parenthèses la formule
    807 sur la même saison) — 9 VÉRIFIÉES sur 31 :
      EuroLeague : rebonds défensifs 0,62 / 2,22 / 1,48 / 2,19 (5,87) ; passes 2,08 / 2,61 / 1,67 / 2,69 (10,14) ;
        tirs à 2 tentés 1,33 / 1,36 / 1,57 / 2,29 (2,63) ; fautes provoquées 1,69 / 1,21 / 2,01 / 2,63 (6,56).
      EuroCup : points 0,72 / 3,00 / 1,48 / 2,02 (6,58) ; rebonds 1,45 / 1,91 / 2,17 / 1,65 (4,65) ; rebonds offensifs
        1,99 / 1,97 / 1,89 / 1,10 (7,71) ; tirs à 2 tentés 1,51 / 1,46 / 1,90 / 2,54 (2,89) ; évaluation 2,52 / 2,75 /
        2,88 / 1,33 (5,51).
    22 ÉCHOUENT (restent sans % du modèle 810). De peu (pire écart ≤ 4) : EuroLeague rebonds 3,44 (fin), tirs à 2
    réussis 3,24 (fin), rebonds offensifs 3,82, tirs à 3 réussis 3,80, tirs à 3 tentés 3,74, fautes 3,88 ; EuroCup
    tirs à 3 réussis 3,16, pertes 3,44, rebonds défensifs 3,54, tirs à 3 tentés 3,64. Nettement : EuroLeague points
    5,38 (une tranche du début ; 1,16 en global), évaluation 6,77 (début), minutes 4,74, lancers tentés 5,17, pertes
    6,81, interceptions 9,74 ; EuroCup passes 4,01, fautes provoquées 4,64, t2 réussis 5,97, fautes 4,99, lancers
    tentés 5,06, interceptions 4,71.
  - À LIRE AVANT DE S'Y FIER (hors critère, rien n'est rattrapé) :
      · Partout, même là où ça échoue, le modèle est bien plus juste que la formule 807 (EuroLeague points : pire écart
        global 1,16 contre 12,53) et, instant par instant, le % annoncé moyen est à 2 points au plus du réel (sauf
        fautes EuroCup : 3,2 points). Les échecs tiennent à une tranche de 10 % dépassant 3 points, souvent petite.
      · Le critère (4 contrôles, des dizaines de tranches, 150 et 128 matchs) est sévère pour une demi-saison : la
        liste des réussites n'est pas la même que celle de la validation interne (2025-26). Passent les DEUX :
        EuroLeague rebonds défensifs et passes ; EuroCup rebonds et tirs à 2 tentés. Les 5 autres vérifiées avaient
        échoué de peu à la validation interne (3,57 à 4,23) : leur réussite sur 2026-27 tient en partie à la chance.
        Décision possible pour Lucas (une liste dans previsions.py) : ne brancher que les 4 qui passent les deux fois.
      · « Juste partout » n'est donc PAS atteint : 9 (compétition, statistique) sur 31.

Usage : python basket/etude_direct_joueurs_810.py [dossier brut] [sortie json] [--cache DOSSIER] [--sans-jugement] [--notes]
(--sans-jugement : mise au point, validation interne seulement ; 2026-27 n'est ni calculée ni affichée, rien n'est écrit ; --notes : recopie la règle et les notes dans la sortie, sans rien recalculer)
"""
import datetime as dt
import gzip
import json
import math
import os
import pickle
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_direct_joueurs as E7  # noqa: E402

EJ = E7.EJ
SORTIE = os.path.join(ICI, 'etude_direct_joueurs_810.json')
COMPS = E7.COMPS
NOM_COMP = E7.NOM_COMP
STATS_PAGE = E7.STATS_PAGE
IDX = E7.IDX
INSTANTS = E7.INSTANTS
NOM_INSTANT = E7.NOM_INSTANT
R_INST = [0.875, 0.75, 0.625, 0.5, 0.375, 0.25, 0.125]
APPRENDRE = (2021, 2025)
JUGER = 2026
VALID_APPRENDRE = (2021, 2024)
VALID_REGARDER = 2025
FENETRE = (0.125, 0.875)
MOMENTS = (('début', (0, 1)), ('milieu', (2, 3, 4)), ('fin', (5, 6)))
SEUIL_CAS, SEUIL_TRANCHE, SEUIL_ECART, SEUIL_CONCORDANCE = 1000, 200, 3.0, 99.0
P_MIN, P_MAX, MAX_Q = 0.05, 0.95, 6
VAR_MIN = 3.6            # variance de l'écart au score par minute de jeu (≈ 12 points d'écart type sur 40 minutes)
PART_MOY = 5 / 12        # part moyenne du temps de jeu (5 sur le terrain, 12 sur la feuille)
FAUTES_MAX = 5
BORNES_GROUPES = (0, 0.04, 0.12, 0.25, 0.40, 0.55, 0.70, 0.82, 0.92, 0.98, 1)
MAX_COL = 40
SEUIL0_MINUTES = 0.05


# ------------------------------------------------------------------------------------------------- le modèle (scalaire)
def minutes_restantes(P, m0, mj, r, fautes, terrain, ecart):
    """Minutes restantes attendues du joueur (règle, point 1). P = [a, k, tau, g, h, c]. C'est la référence : la
    fonction JavaScript de la page (minRestantes810) est testée égale à celle-ci."""
    a, k, tau, g, h, c = P
    if fautes >= FAUTES_MAX or r <= 0:
        return 0.0
    T = 40.0 * r
    t = 40.0 - T
    e = abs(ecart)
    p_prol = min(1.0, c / math.sqrt(T + 1) * math.exp(-e * e / (2 * VAR_MIN * (T + 1))))
    Te = T + 5 * p_prol
    part = min(1.0, max(0.0, (k * m0 / 40 + mj) / (k + t)))
    G = min(1.0, max(0.0, (e / math.sqrt(VAR_MIN * (T + 1)) - 1) / 2))
    part = part + h * G * (PART_MOY - part)
    base = part * Te + ((1 if terrain else 0) - part) * tau * (1 - math.exp(-Te / tau))
    return min(Te, max(0.0, a * base * math.exp(-g * max(0.0, fautes - 1 - 3 * (1 - r)))))


def attendu_restant(Pm, Ps, stat, s0, m0, cur, mj, r, fautes, terrain, ecart):
    """Attendu restant mu d'une statistique (règle, point 2). Ps = [f, d, K]."""
    f, d, K = Ps
    mr = minutes_restantes(Pm, m0, mj, r, fautes, terrain, ecart)
    if stat == 'minutes':
        return f * (1 + d * (1 - r)) * mr
    mu = f * (1 + d * (1 - r)) * (K * s0 / max(m0, 1.0) + cur) / (K + mj) * mr
    return mu if stat == 'evaluation' else max(0.0, mu)


def lire_table(T, seuils, mu, x):
    """Fréquence de « restant ≥ x » dans une table [[mu, p(seuil 1), p(seuil 2), …], …] : interpolation linéaire selon
    x entre deux seuils (≤ premier seuil : première colonne ; > dernier : 0) puis selon mu entre deux lignes."""
    def col(L):
        n = len(L) - 1
        if x <= seuils[0]:
            return L[1]
        if x > seuils[n - 1]:
            return 0.0
        j = 1
        while seuils[j] < x:
            j += 1
        return L[j] + (L[j + 1] - L[j]) * (x - seuils[j - 1]) / (seuils[j] - seuils[j - 1])
    if mu <= T[0][0] or len(T) == 1:
        return col(T[0])
    for A, B in zip(T, T[1:]):
        if mu <= B[0]:
            va, vb = col(A), col(B)
            return va + (vb - va) * (mu - A[0]) / (B[0] - A[0])
    return col(T[-1])


def p_table(S, mu, x, r):
    """La loi du restant (règle, point 3) : S = {'s': seuils, 't': [7 tables]} ; interpolation selon r entre les deux
    instantanés voisins. r doit être dans la fenêtre."""
    i = min(len(R_INST) - 2, max(0, int(math.floor((R_INST[0] - r) / 0.125 + 1e-9))))
    w = min(1.0, max(0.0, (R_INST[i] - r) / 0.125))
    a = lire_table(S['t'][i], S['s'], mu, x)
    if w <= 0:
        return a
    return a + (lire_table(S['t'][i + 1], S['s'], mu, x) - a) * w


def p_direct_810(Pm, S, stat, n, s0, m0, cur, mj, fautes, terrain, ecart, r, q=1):
    """« Au moins n » en direct, modèle 810 (règle, point 4). S = {'p': [f, d, K], 's': seuils, 't': tables}.
    None = pas de % (hors fenêtre, prolongation, pas de modèle)."""
    reste = n - cur
    if reste <= 0:
        return 1.0
    if not S or not Pm or q > 4 or r < FENETRE[0] - 1e-9 or r > FENETRE[1] + 1e-9:
        return None
    if fautes >= FAUTES_MAX:
        return 0.0
    mu = attendu_restant(Pm, S['p'], stat, s0, m0, cur, mj, r, fautes, terrain, ecart)
    if mu <= 0 and stat != 'evaluation':
        return 0.0
    return min(1.0, max(0.0, p_table(S, mu, reste, min(FENETRE[1], max(FENETRE[0], r)))))


# ------------------------------------------------------------------------------------------------- le modèle (vecteurs)
def v_minutes_restantes(P, m0, mj, r, fautes, terrain, ecart):
    a, k, tau, g, h, c = P
    T = 40.0 * r
    t = 40.0 - T
    e = np.abs(ecart)
    p_prol = np.minimum(1.0, c / np.sqrt(T + 1) * np.exp(-e * e / (2 * VAR_MIN * (T + 1))))
    Te = T + 5 * p_prol
    part = np.clip((k * m0 / 40 + mj) / (k + t), 0.0, 1.0)
    G = np.clip((e / np.sqrt(VAR_MIN * (T + 1)) - 1) / 2, 0.0, 1.0)
    part = part + h * G * (PART_MOY - part)
    base = part * Te + (terrain - part) * tau * (1 - np.exp(-Te / tau))
    v = np.minimum(Te, np.maximum(0.0, a * base * np.exp(-g * np.maximum(0.0, fautes - 1 - 3 * (1 - r)))))
    return np.where((fautes >= FAUTES_MAX) | (r <= 0), 0.0, v)


def v_attendu(Ps, stat, s0, m0, cur, mj, r, mr):
    f, d, K = Ps
    if stat == 'minutes':
        return f * (1 + d * (1 - r)) * mr
    mu = f * (1 + d * (1 - r)) * (K * s0 / np.maximum(m0, 1.0) + cur) / (K + mj) * mr
    return mu if stat == 'evaluation' else np.maximum(0.0, mu)


def v_lire_table(T, seuils, mu, x):
    M = np.array([L[1:] for L in T], float)
    mus = np.array([L[0] for L in T], float)
    s = np.array(seuils[:M.shape[1]], float)
    V = np.empty((len(T), len(mu)))
    for i in range(len(T)):
        V[i] = np.where(x <= s[0], M[i, 0], np.where(x > s[-1], 0.0, np.interp(x, s, M[i])))
    if len(T) == 1:
        return V[0]
    b = np.clip(np.searchsorted(mus, mu, side='left'), 1, len(T) - 1)
    a = b - 1
    w = np.clip((mu - mus[a]) / (mus[b] - mus[a]), 0.0, 1.0)
    j = np.arange(len(mu))
    return V[a, j] + (V[b, j] - V[a, j]) * w


# ------------------------------------------------------------------------------------------------- données
def contexte(ev, titulaires=()):
    """Jeu par jeu d'un match → (sur le terrain : {(équipe, joueur): [7 × 0/1]}, |écart au score| aux 7 instantanés,
    prolongation 0/1). Même appartenance d'un événement à un instantané que etude_direct_joueurs.reconstruire."""
    nb = len(INSTANTS)
    bornes = [(q, (q - 1) * 600 + 600 - s) for q, s in INSTANTS]
    sur = set(titulaires)
    vus = set(sur)
    a = b = 0
    t_cour, ptr = 0.0, 0
    terrain, ecarts = {}, []

    def figer():
        for cle in vus:
            terrain.setdefault(cle, [0] * nb)[len(ecarts)] = 1 if cle in sur else 0
        ecarts.append(abs(a - b))
    for e in ev:
        q, s, typ = e[0], E7.secondes(e[1]), e[4]
        if q <= 4:
            if s is not None:
                t_cour = (q - 1) * 600 + 600 - min(600, s)
            else:
                t_cour = max(t_cour, (q - 1) * 600) if typ != 'EP' else q * 600
        else:
            t_cour = 2400.0
        k = nb
        for i, (bq, bt) in enumerate(bornes):
            if q <= bq and t_cour <= bt:
                k = i
                break
        while ptr < min(k, nb):
            figer()
            ptr += 1
        if e[3] and typ in ('IN', 'OUT'):
            cle = (e[2], e[3])
            vus.add(cle)
            (sur.add if typ == 'IN' else sur.discard)(cle)
        if len(e) > 5 and e[5] is not None:
            a = e[5]
        if len(e) > 6 and e[6] is not None:
            b = e[6]
    while ptr < nb:
        figer()
        ptr += 1
    return terrain, ecarts, int(any(e[0] > 4 for e in ev))


def preparer(dossier, cache='', journal=print):
    """Les lignes de l'étude 807 (son code, son contrôle de cohérence) + sur le terrain, écart au score, prolongation."""
    f7 = os.path.join(cache, 'lignes_807.pkl') if cache else ''
    charge = {}
    orig = EJ.charger_joueurs

    def memo(d):
        if 'M' not in charge:
            charge['M'] = orig(d)
        return charge['M']
    EJ.charger_joueurs = memo
    try:
        if f7 and os.path.exists(f7):
            with open(f7, 'rb') as f:
                X, ctl, info = pickle.load(f)
        else:
            X, ctl, info = E7.preparer(dossier, journal)
            if f7:
                os.makedirs(cache, exist_ok=True)
                with open(f7, 'wb') as f:
                    pickle.dump((X, ctl, info), f, protocol=4)
        M = EJ.charger_joueurs(dossier)
    finally:
        EJ.charger_joueurs = orig
    par_match = {}
    for x in X:
        par_match.setdefault(x['i'], []).append(x)
    pbp, feuilles, cs_cour = {}, {}, None
    n_inst, n_dix = 0, 0
    matchs = {c: {} for c in COMPS}
    for i in sorted(par_match):
        m = M[i]
        cs = f"{m['comp']}{m['saison']}"
        if cs != cs_cour:
            cs_cour = cs
            with gzip.open(os.path.join(dossier, f'pbp_{cs}.json.gz'), 'rt', encoding='utf-8') as f:
                pbp = json.load(f).get('matchs') or {}
            with gzip.open(os.path.join(dossier, f'{cs}.json.gz'), 'rt', encoding='utf-8') as f:
                feuilles = json.load(f).get('feuilles') or {}
        terrain, ecarts, prol = contexte(pbp[str(m['num'])], E7.titulaires_de(feuilles[str(m['num'])]))
        for k in range(len(INSTANTS)):
            n_inst += 1
            n_dix += int(sum(v[k] for v in terrain.values()) == 10)
        eq_de = {pid: code for code in (m['dom'], m['ext']) for pid, _, _ in m['joueurs'].get(code, [])}
        d = matchs[m['comp']].setdefault(m['saison'], [0, 0])
        d[0] += 1
        d[1] += prol
        for x in par_match[i]:
            x['terrain'] = np.array(terrain.get((eq_de.get(x['pid']), x['pid']), [0] * len(INSTANTS)), np.int8)
            x['ecart'] = np.array(ecarts, np.float32)
            x['prol'] = prol
    info = dict(info, instantanes=n_inst, instantanes_avec_10_sur_le_terrain=n_dix,
                matchs_gardes_par_saison={c: {str(s): v[0] for s, v in sorted(matchs[c].items())} for c in COMPS},
                prolongations_par_saison={c: {str(s): v[1] for s, v in sorted(matchs[c].items())} for c in COMPS})
    return X, ctl, info


def tableaux(Xc):
    """Tableaux (ligne × instantané) d'une compétition, communs à toutes les statistiques."""
    n, ni = len(Xc), len(INSTANTS)
    inst = np.array([x['inst'] for x in Xc], float)                 # n × 7 × 18
    km = STATS_PAGE.index('minutes')
    return {'n': n, 'inst': inst, 'r': np.tile(np.array(R_INST), n), 'k': np.tile(np.arange(ni), n),
            'mj': inst[:, :, 0].ravel(), 'fautes': inst[:, :, IDX['fautes']].ravel(),
            'terrain': np.array([x['terrain'] for x in Xc], float).ravel(), 'ecart': np.array([x['ecart'] for x in Xc], float).ravel(),
            'm0': np.repeat(np.array([x['s0'][km] for x in Xc], float), ni), 'saison': np.repeat(np.array([x['saison'] for x in Xc]), ni),
            'ligne': np.repeat(np.arange(n), ni), 'match': np.repeat(np.array([x['i'] for x in Xc]), ni),
            'prol': np.repeat(np.array([x['prol'] for x in Xc], float), ni),
            's0': np.array([x['s0'] for x in Xc], float), 'reel': np.array([x['reel'] for x in Xc], float),
            'conc': np.array([x['conc'] for x in Xc], bool)}


def de_stat(A, stat):
    ni, j = len(INSTANTS), IDX[stat]
    return {'s0': np.repeat(A['s0'][:, STATS_PAGE.index(stat)], ni), 'cur': A['inst'][:, :, j].ravel(),
            'reel': np.repeat(A['reel'][:, j], ni), 'conc': np.repeat(A['conc'][:, j], ni)}


# ------------------------------------------------------------------------------------------------- apprentissage
def arr(v, chiffres=4):
    """Arrondi à `chiffres` chiffres significatifs (les paramètres publiés)."""
    v = float(v)
    return 0.0 if v == 0 else round(v, chiffres - 1 - int(math.floor(math.log10(abs(v)))))


def apprendre_minutes(A, saisons):
    """[a, k, tau, g, h, c] : c par les moments (prolongations), le reste par moindres carrés."""
    from scipy.optimize import least_squares
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1]) & (A['fautes'] < FAUTES_MAX)
    S = de_stat(A, 'minutes')
    m &= S['conc']
    # c : une valeur par (match, instantané)
    _, u = np.unique(A['match'][m] * 10 + A['k'][m], return_index=True)
    T = 40 * A['r'][m][u]
    noyau = np.exp(-A['ecart'][m][u] ** 2 / (2 * VAR_MIN * (T + 1))) / np.sqrt(T + 1)
    c = arr(A['prol'][m][u].sum() / noyau.sum())
    y = (S['reel'] - A['mj'])[m]
    arg = [A[k][m] for k in ('m0', 'mj', 'r', 'fautes', 'terrain', 'ecart')]
    res = least_squares(lambda p: v_minutes_restantes(list(p) + [c], *arg) - y, [1.0, 20.0, 4.0, 0.3, 0.5],
                        bounds=([0.5, 1.0, 0.5, 0.0, 0.0], [1.5, 200.0, 20.0, 3.0, 1.5]), x_scale=[1, 20, 4, 0.3, 0.5])
    P = [arr(v) for v in res.x] + [c]
    e = v_minutes_restantes(P, *arg) - y
    return P, {'cas': int(m.sum()), 'erreur_absolue_moyenne': round(float(np.abs(e).mean()), 3),
               'erreur_absolue_moyenne_formule_simple': round(float(np.abs(A['m0'][m] * A['r'][m] - y).mean()), 3),
               'biais': round(float(e.mean()), 3)}


def apprendre_stat(A, S, stat, mr, saisons):
    """[f, d, K] par moindres carrés pondérés sur le restant réel."""
    from scipy.optimize import least_squares
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1]) & (A['fautes'] < FAUTES_MAX) & S['conc']
    y = (S['reel'] - S['cur'])[m]
    w = np.sqrt(1 / (0.5 + np.abs(S['s0'][m]) * A['r'][m]))
    arg = (S['s0'][m], A['m0'][m], S['cur'][m], A['mj'][m], A['r'][m], mr[m])
    if stat == 'minutes':
        res = least_squares(lambda p: w * (v_attendu([p[0], p[1], 1.0], stat, *arg) - y), [1.0, 0.0], bounds=([0.3, -0.9], [2.0, 2.0]))
        P = [arr(res.x[0]), arr(res.x[1]), 0.0]
    else:
        res = least_squares(lambda p: w * (v_attendu([p[0], p[1], math.exp(p[2])], stat, *arg) - y), [1.0, 0.0, math.log(30.0)],
                            bounds=([0.3, -0.9, 0.0], [2.0, 2.0, math.log(2000.0)]))
        P = [arr(res.x[0]), arr(res.x[1]), arr(math.exp(res.x[2]))]
    mu = v_attendu(P, stat, *arg)
    return P, {'cas': int(m.sum()), 'erreur_absolue_moyenne': round(float(np.abs(mu - y).mean()), 3),
               'erreur_absolue_moyenne_formule_simple': round(float(np.abs(S['s0'][m] * A['r'][m] - y).mean()), 3),
               'biais': round(float((mu - y).mean()), 3)}


def apprendre_loi(A, S, stat, mu, saisons):
    """La loi du restant : {'s': seuils, 't': [7 tables [[mu, p…], …]]} (règle, point 3)."""
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1]) & (A['fautes'] < FAUTES_MAX) & S['conc']
    reste = S['reel'] - S['cur']
    seuils = ([SEUIL0_MINUTES] if stat == 'minutes' else []) + [float(x) for x in range(1, MAX_COL + 1)]
    seuils = seuils[:MAX_COL]
    tables, nmax = [], 1
    for k in range(len(INSTANTS)):
        s = m & (A['k'] == k)
        o = np.argsort(mu[s], kind='stable')
        x, y = mu[s][o], reste[s][o]
        T = []
        coupes = [int(round(q * len(x))) for q in BORNES_GROUPES]
        for g0, g1 in zip(coupes, coupes[1:]):
            if g1 <= g0:
                continue
            c = round(float(x[g0:g1].mean()), 3)
            if T and c <= T[-1][0] + 1e-6:
                continue                          # même attendu que le groupe précédent (statistiques rares) : on garde le premier
            T.append([c] + [round(float((y[g0:g1] >= t - 1e-9).mean()), 3) for t in seuils])
        nmax = max(nmax, max((max([j for j in range(1, MAX_COL + 1) if L[j] > 0] or [1]) for L in T), default=1))
        tables.append(T)
    return {'s': seuils[:nmax], 't': [[L[:nmax + 1] for L in T] for T in tables]}


# ------------------------------------------------------------------------------------------------- jugement
def v_p(Sm, stat, mu, x, k):
    """% « restant ≥ x » aux instantanés (k = indice de l'instantané de chaque cas : pas d'interpolation selon r)."""
    p = np.zeros(len(mu))
    for i in range(len(INSTANTS)):
        s = k == i
        if s.any():
            p[s] = v_lire_table(Sm['t'][i], Sm['s'], mu[s], x[s])
    if stat != 'evaluation':
        p = np.where(mu <= 0, 0.0, p)
    return np.clip(p, 0.0, 1.0)


def questions(A, S, Sm, stat, mu, masque):
    """La grille de la règle. Rend (p, arrivé 0/1, indice de la case)."""
    idx = np.where(masque & (A['fautes'] < FAUTES_MAX) & S['conc'])[0]
    pris = np.zeros(len(mu), int)
    P, Y, O = [], [], []
    j = 0
    while len(idx) and j < 80:
        j += 1
        n = np.floor(S['cur'][idx]) + j
        p = v_p(Sm, stat, mu[idx], n - S['cur'][idx], A['k'][idx])
        garde = (p >= P_MIN) & (p <= P_MAX)
        P.append(p[garde])
        Y.append((S['reel'][idx][garde] >= n[garde]).astype(float))
        O.append(idx[garde])
        pris[idx[garde]] += 1
        idx = idx[(p >= P_MIN) & (pris[idx] < MAX_Q)]
    if not P:
        return np.zeros(0), np.zeros(0), np.zeros(0, int)
    return np.concatenate(P), np.concatenate(Y), np.concatenate(O)


def fiabilite(p, y):
    """Tranches de 10 % : [tranche, n, % annoncé, % réel] ; verdict du critère (non arrondi)."""
    k = np.minimum(9, (p * 10).astype(int))
    L, ok, pire = [], True, 0.0
    for t in range(10):
        m = k == t
        n = int(m.sum())
        if not n:
            continue
        a, r = 100 * float(p[m].mean()), 100 * float(y[m].mean())
        L.append([10 * t, n, round(a, 1), round(r, 1)])
        if n >= SEUIL_TRANCHE:
            pire = max(pire, abs(a - r))
            ok = ok and abs(a - r) <= SEUIL_ECART
    return {'ok': bool(ok and len(p) > 0), 'pire_ecart': round(pire, 2), 'questions': int(len(p)), 'tranches': L}


def juger(A, S, Sm, stat, mu, saisons):
    m = (A['saison'] >= saisons[0]) & (A['saison'] <= saisons[1])
    p, y, o = questions(A, S, Sm, stat, mu, m)
    cas = int(len(np.unique(A['ligne'][o])))
    g = fiabilite(p, y)
    out = {'cas': cas, 'matchs': int(len(np.unique(A['match'][o]))), 'questions': g['questions'], 'global': g, 'moments': {}, 'par_instant': []}
    ok = g['ok']
    for nom, ks in MOMENTS:
        s = np.isin(A['k'][o], ks)
        out['moments'][nom] = fiabilite(p[s], y[s])
        ok = ok and out['moments'][nom]['ok']
    for t in range(len(INSTANTS)):
        s = A['k'][o] == t
        if s.any():
            out['par_instant'].append([NOM_INSTANT[t], int(s.sum()), round(100 * float(p[s].mean()), 1), round(100 * float(y[s].mean()), 1)])
    out['pire_ecart'] = max([g['pire_ecart']] + [x['pire_ecart'] for x in out['moments'].values()])
    out['calibree'] = bool(ok)
    out['provisoire'] = cas < SEUIL_CAS
    out['verifie'] = bool(ok and cas >= SEUIL_CAS)
    return out


def modele(A, saisons, stats, journal=None):
    """Apprend tout le modèle d'une compétition sur des saisons : (Pm, détail minutes, {stat: (Sm, détail, mu, S)})."""
    Pm, dm = apprendre_minutes(A, saisons)
    mr = v_minutes_restantes(Pm, A['m0'], A['mj'], A['r'], A['fautes'], A['terrain'], A['ecart'])
    out = {}
    for stat in stats:
        S = de_stat(A, stat)
        Ps, ds = apprendre_stat(A, S, stat, mr, saisons)
        mu = v_attendu(Ps, stat, S['s0'], A['m0'], S['cur'], A['mj'], A['r'], mr)
        Sm = dict(p=Ps, **apprendre_loi(A, S, stat, mu, saisons))
        out[stat] = (Sm, ds, mu, S)
        if journal:
            journal(f'    {stat:18s} f, d, K = {Ps} · EAM {ds["erreur_absolue_moyenne"]} (formule simple {ds["erreur_absolue_moyenne_formule_simple"]})')
    return Pm, dm, out


def ecrire(doc, sortie):
    tmp = sortie + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, sortie)


def main(argv):
    cache = argv[argv.index('--cache') + 1] if '--cache' in argv else ''
    sans_jugement = '--sans-jugement' in argv
    args = [a for a in argv[1:] if not a.startswith('--') and a != cache]
    dossier = args[0] if args else os.path.join(ICI, 'brut')
    sortie = args[1] if len(args) > 1 else SORTIE
    if '--notes' in argv:                 # ne recalcule rien : recopie la règle et les notes d'exécution dans la sortie
        with open(sortie, encoding='utf-8') as f:
            doc = json.load(f)
        doc['regle'] = __doc__.split('RÈGLE', 1)[1].split("NOTES D'EXÉCUTION")[0].strip()
        doc['notes_d_execution'] = __doc__.split("NOTES D'EXÉCUTION", 1)[1].split('Usage :')[0].strip()
        ecrire(doc, sortie)
        return 0
    t0 = time.time()
    fc = os.path.join(cache, 'lignes_810.pkl') if cache else ''
    if fc and os.path.exists(fc):
        with open(fc, 'rb') as f:
            X, ctl, info = pickle.load(f)
    else:
        X, ctl, info = preparer(dossier, cache, lambda t: print(t, flush=True))
        if fc:
            with open(fc, 'wb') as f:
                pickle.dump((X, ctl, info), f, protocol=4)
    print(f'{len(X)} lignes · {time.time() - t0:.0f} s', flush=True)
    D = __doc__
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 810,
           'regle': D.split('RÈGLE', 1)[1].split("NOTES D'EXÉCUTION")[0].strip(),
           'notes_d_execution': D.split("NOTES D'EXÉCUTION", 1)[1].split('Usage :')[0].strip(),
           'periodes': {'apprise': '2021-22 → 2025-26', 'jugee': '2026-27', 'validation_interne': 'apprise 2021-22 → 2024-25, regardée 2025-26'},
           'fenetre': list(FENETRE), 'instants_r': R_INST, 'instantanes': NOM_INSTANT, 'moments': {n: [NOM_INSTANT[k] for k in ks] for n, ks in MOMENTS},
           'lecture': "tranches : [borne basse de la tranche en %, questions, % annoncé moyen, % réel] ; par_instant : [instantané, questions, % annoncé, % réel]",
           'donnees': info, 'controle': {}, 'minutes_modele': {}, 'stats': {c: {} for c in COMPS}, 'verifie': {c: [] for c in COMPS},
           'provisoire': {c: [] for c in COMPS}, 'non_juge': {c: {} for c in COMPS}, 'modele': {c: {} for c in COMPS}, 'etat': 'en cours'}
    with open(os.path.join(ICI, 'etude_direct_joueurs.json'), encoding='utf-8') as f:
        R7 = json.load(f)
    for c in COMPS:
        C = ctl[c]
        pct = {s: round(100 * C['concordance'][s] / max(1, C['lignes']), 2) for s in STATS_PAGE}
        Xc = [x for x in X if x['comp'] == c]
        doc['controle'][c] = {**{k: v for k, v in C.items() if k != 'concordance'}, 'concordance_pct': pct,
                              'matchs_2026_27_coherents': info['matchs_gardes_par_saison'][c].get(str(JUGER), 0),
                              'lignes_2026_27': sum(1 for x in Xc if x['saison'] == JUGER)}
        print(f"{NOM_COMP[c]} : {C['gardes']} matchs gardés ({C['incoherents']} incohérents, {C['sans_jeu_par_jeu']} sans jeu par jeu) · "
              f"2026-27 : {doc['controle'][c]['matchs_2026_27_coherents']} matchs cohérents, {doc['controle'][c]['lignes_2026_27']} lignes", flush=True)
        stats = []
        for s in STATS_PAGE:
            if pct[s] < SEUIL_CONCORDANCE:
                doc['non_juge'][c][s] = f'non reconstructible proprement ({pct[s]} % de lignes concordantes, seuil 99 %)'
            else:
                stats.append(s)
        A = tableaux(Xc)
        # validation interne (information) : appris 2021-24, regardé 2025
        print('  validation interne (appris 2021-22 → 2024-25, regardé 2025-26)', flush=True)
        _, _, V = modele(A, VALID_APPRENDRE, stats)
        valid = {s: juger(A, V[s][3], V[s][0], s, V[s][2], (VALID_REGARDER, VALID_REGARDER)) for s in stats}
        del V
        if sans_jugement:                 # mise au point : 2026-27 ni calculée ni affichée
            for s in stats:
                v = valid[s]
                print(f"    {s:18s} {'ok    ' if v['calibree'] else 'échoue'} · {v['cas']} cas · global {v['global']['pire_ecart']} · "
                      + ' · '.join(f"{k} {x['pire_ecart']}" for k, x in v['moments'].items()), flush=True)
            continue
        # modèle publié : appris 2021-25, jugé UNE fois sur 2026
        print('  modèle (appris 2021-22 → 2025-26)', flush=True)
        Pm, dm, Mo = modele(A, APPRENDRE, stats, lambda t: print(t, flush=True))
        doc['minutes_modele'][c] = {'parametres': dict(zip(('a', 'k', 'tau', 'g', 'h', 'c'), Pm)), 'apprentissage': dm}
        doc['modele'][c]['min'] = Pm
        doc['modele'][c]['stats'] = {}
        print(f'  minutes restantes : a, k, tau, g, h, c = {Pm} · {dm}', flush=True)
        for s in stats:
            Sm, ds, mu, S = Mo[s]
            J = juger(A, S, Sm, s, mu, (JUGER, JUGER))
            app = juger(A, S, Sm, s, mu, APPRENDRE)
            i7 = ((R7.get('stats') or {}).get(c) or {}).get(s) or {}
            doc['stats'][c][s] = {'parametres': dict(zip(('f', 'd', 'K'), Sm['p'])), 'apprentissage': ds,
                                  'sur_l_apprentissage': {k: app[k] for k in ('cas', 'questions', 'pire_ecart', 'calibree')},
                                  'validation_interne': {'cas': valid[s]['cas'], 'questions': valid[s]['questions'], 'pire_ecart': valid[s]['pire_ecart'],
                                                         'global': valid[s]['global']['pire_ecart'], 'calibree': valid[s]['calibree'],
                                                         'moments': {k: v['pire_ecart'] for k, v in valid[s]['moments'].items()}},
                                  'jugement_2026_27': J,
                                  'formule_807_sur_2026_27_pire_ecart': (i7.get('etape_1_information_2026') or {}).get('pire_ecart')}
            if J['verifie']:
                doc['verifie'][c].append(s)
                doc['modele'][c]['stats'][s] = Sm
            elif J['calibree']:
                doc['provisoire'][c].append(s)
            print(f"{NOM_COMP[c]:10s} {s:18s} {'VÉRIFIÉ ' if J['verifie'] else 'provisoire' if J['calibree'] else 'échoue  '} · {J['cas']} cas, {J['questions']} q · "
                  f"global {J['global']['pire_ecart']} · " + ' · '.join(f"{k} {v['pire_ecart']}" for k, v in J['moments'].items())
                  + f" · validation interne {valid[s]['pire_ecart']} · 807 : {doc['stats'][c][s]['formule_807_sur_2026_27_pire_ecart']}", flush=True)
            ecrire(doc, sortie)
    if sans_jugement:
        return 0
    doc['etat'] = 'terminé'
    ecrire(doc, sortie)
    print('Vérifié :', doc['verifie'], '· provisoire :', doc['provisoire'], f'· {os.path.getsize(sortie)} octets · {time.time() - t0:.0f} s', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
