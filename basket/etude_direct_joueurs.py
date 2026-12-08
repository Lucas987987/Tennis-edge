#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_direct_joueurs.py — paquet 807 (08/12/2026, Lucas : vérifier sur des matchs passés l'estimation « au moins
N » EN DIRECT de la « Demande à l'algo », aujourd'hui marquée « estimation en direct · en test », et la corriger si
besoin). Étude privée, aucune cote ; rien de public en dehors des verdicts publiés par basket/previsions.py.

Ce qui est vérifié : la formule de la page (algo/basket.html, blocDemande, branche en direct, et tempsDirect),
reproduite ici à l'identique (p_direct) : cur = ce que le joueur a déjà ; r = part du temps réglementaire qui reste ;
r = 0 s'il a 5 fautes ; pr = valeur attendue d'avant-match affichée × r ; « au moins N » = 100 % si N ≤ cur, sinon la loi
de la page (table d'écarts 758, loi 764, table de la compétition 788) lue avec la valeur attendue pr et le seuil N − cur.
Pas de correction des séries (791) en direct, comme sur la page.

RÈGLE (écrite ici AVANT tout calcul d'estimation ; elle ne bouge plus. Seule chose regardée avant : le format du jeu
par jeu — quels codes d'événement redonnent les totaux de la feuille, sur deux saisons) :
  Données : jeu par jeu 2021-22 → 2026-27 (basket/collecte_pbp.py), feuilles de match (basket/collecte.py).
  Contrôle de cohérence, d'abord : un match n'est gardé que si le jeu par jeu contient les 4 quarts-temps et si, pour
    CHAQUE joueur de la feuille ayant joué, les totaux reconstruits (points, rebonds, passes) sont ceux de la feuille,
    sans joueur inconnu de la feuille qui aurait une statistique. Un match incohérent est écarté (compté dans la sortie).
    Statistique par statistique, sur les matchs gardés : une ligne (joueur, match) dont le total reconstruit n'est pas
    celui de la feuille est écartée pour cette statistique ; une statistique n'est jugée que si au moins 99 % des lignes
    concordent (minutes : à 0,1 minute près, reconstruites depuis les cinq de départ de la feuille et les IN/OUT).
  Instantanés (7 par match) : milieu (05:00 au chrono) de chacun des 4 quarts-temps et fin des quarts 1, 2 et 3. Un
    événement appartient à un instantané si son quart-temps est ≤ celui de l'instantané et si son heure de jeu est ≤
    celle de l'instantané (un événement marqué 05:00 est compté). Pas d'instantané en prolongation. La valeur finale
    jugée est celle de la feuille, prolongation comprise (comme sur la page).
  Statistiques : celles qui ont un % « au moins N » sur la page ET se reconstruisent : points, rebonds, rebonds
    offensifs, rebonds défensifs, passes, tirs à 2 réussis, tirs à 2 tentés, tirs à 3 réussis, tirs à 3 tentés, lancers
    tentés, interceptions, pertes de balle, fautes, fautes provoquées, évaluation, minutes (les deux dernières sous
    réserve du contrôle à 99 %). Lancers réussis et contres n'ont pas de % sur la page : non jugés.
  Joueurs : ceux qui ont joué le match et ont une valeur attendue d'avant-match (ligne de basket/etude_joueurs.py
    rejouer — « s'il joue », comme les études 758/764/788). Valeur attendue = celle que la page affiche (previsions.py
    stats_ligne) : centre de l'étude 783 arrondi au dixième là où 788 l'a branché (EuroLeague tirs à 2 tentés ; EuroCup
    points et tirs à 2 tentés), sinon prévision de l'algo (statistiques retenues par 748) ou moyenne de la saison,
    arrondie au dixième. Table lue : celle de la compétition (788) si la valeur est le centre 783, sinon 758/764.
  Questions : pour chaque (joueur, statistique, instantané), N = cur+1, cur+2, … (N entier ; minutes et évaluation :
    entiers au-dessus de cur) ; on garde les N dont le % estimé est entre 5 % et 95 %, les 6 premiers au plus ; on
    s'arrête dès que le % passe sous 5 %. Un joueur éliminé (5 fautes) a 0 % : aucune question.
  Critère (celui des études 758/764) : % annoncés rangés par tranches de 10 % ; VÉRIFIÉ si, dans chaque tranche d'au
    moins 200 questions, |% annoncé moyen − fréquence réelle| ≤ 3 points, avec au moins 1 000 cas (lignes joueur ×
    match ayant au moins une question). Chaque compétition À PART, statistique par statistique.
  Étape 1 : l'estimation ACTUELLE de la page, jugée UNE SEULE FOIS sur 2021-22 → 2025-26. Si elle passe, « en test »
    est retiré pour cette (compétition, statistique). 2026-27 : pour information, ne décide de rien.
  Étape 2, seulement pour les (compétition, statistique) qui échouent à l'étape 1 : UNE correction, de forme fixée ici,
    3 paramètres (f, w, b) :
        attendu sur le temps restant  pr' = f × r × max(0, s0 + w × (cur − s0 × (1 − r)))
            (s0 = valeur attendue d'avant-match ; cur − s0 × (1 − r) = son avance ou son retard sur ce qu'on attendait
             de lui à cet instant ; f = 1, w = 0 redonne la formule actuelle) ;
        p0 = loi de la page lue avec pr' et N − cur ;  p' = sigmoïde(b × logit(p0)), p0 borné à [0,001 ; 0,999] ;
        N ≤ cur → 100 % ; joueur éliminé ou pr' ≤ 0 → 0 %, inchangés.
    Grilles : f ∈ {0,6 ; 0,7 ; … ; 1,4}, w ∈ {0 ; 0,1 ; … ; 1,0}, b ∈ {0,6 ; 0,7 ; … ; 1,4}.
    APPRISE sur 2021-22 → 2023-24 seulement : questions fixes N = cur+1 … cur+8 pour chaque (joueur, instantané, hors
    joueurs éliminés) ; on choisit (f, w) qui minimise la perte logarithmique avec b = 1, puis b qui la minimise à
    (f, w) fixés (probabilités bornées à [0,001 ; 0,999] dans la perte). Aucun autre essai, aucune autre forme.
    JUGÉE UNE SEULE FOIS sur 2024-25 → 2025-26, avec les questions et le critère ci-dessus appliqués au % corrigé
    (2026-27 pour information). Retenue seulement si elle passe ; sinon la (compétition, statistique) garde « en test »
    et la formule actuelle. Rien n'est rattrapé après coup.
  Branchement : basket/previsions.py publie les (compétition, statistique) vérifiées (direct_ok) et les paramètres des
    corrections retenues (direct_corr). La vérification porte sur les instants de 5 minutes de jeu à 5 minutes de la
    fin du temps réglementaire : hors de cette fenêtre (et en prolongation) la page garde « en test ».
  À savoir (écrit avant) : comme les études 758/764, on ne juge que des joueurs qui ont joué le match ; un joueur de la
    rotation qui n'entre jamais en jeu n'est pas dans l'étude (la page dit « s'il joue » avant le match). Les
    instantanés d'un même match ne sont pas indépendants : le critère par tranche est celui des études précédentes,
    sans test statistique de plus.

NOTES D'EXÉCUTION (08/12/2026, écrites APRÈS le jugement ; la règle ci-dessus n'a pas été touchée, rien n'a été rejugé) :
  - Formule : reproduite à l'identique (2 560 cas comparés au JavaScript de la page avec node : écart 0).
  - Contrôle de cohérence : 2 936 matchs avec feuille et jeu par jeu (EuroLeague 1 840, EuroCup 1 096), AUCUN écarté :
    points, rebonds et passes reconstruits = feuille pour tous les joueurs. Fautes commises = CM + OF + CMU + CMT + CMD
    + CMTI. Lignes concordantes : 100 % partout, sauf fautes et évaluation (99,45 % EuroLeague, 99,14 % EuroCup) et
    minutes (99,12 % EuroLeague ; 98,93 % EuroCup, sous les 99 % : minutes d'EuroCup NON JUGÉES, restent « en test »).
  - Valeur attendue : celle de la page pour toutes les statistiques (aucune approximation ; centres 783 recalculés
    pour les 81 834 valeurs branchées par 788).
  - Étape 1 (formule actuelle, 2021-22 → 2025-26) : PASSE pour les tirs à 2 tentés en EuroLeague (pire écart 2,58
    points) et en EuroCup (2,63) — les deux lus dans la table de leur compétition (788). ÉCHOUE pour les 29 autres :
    l'estimation actuelle annonce trop (exemples EuroLeague : points 45 % annoncés → 33 % réels ; passes 35 → 23 ;
    interceptions 28 → 14 ; minutes 47 → 21).
  - Étape 2 (correction apprise sur 2021-22 → 2023-24, jugée une fois sur 2024-25 → 2025-26) : RETENUE pour les rebonds
    en EuroLeague (f = 0,9 ; w = 0,3 ; b = 1,1 ; pire écart 2,67) et les tirs à 3 réussis en EuroCup (0,8 ; 0,3 ; 1,1 ;
    pire écart 2,25). Non retenue pour les 27 autres, qui gardent « en test » et la formule actuelle (plusieurs de
    peu : tirs à 3 tentés EuroCup 3,14 ; lancers tentés EuroCup 3,35 ; rebonds EuroCup 3,56 ; rebonds défensifs
    EuroLeague 3,61 ; fautes EuroLeague 3,66 ; fautes provoquées EuroLeague 3,67).
  - À LIRE AVANT DE S'Y FIER (pour information, hors critère) : 29 corrections ont été jugées, 2 passent — sur autant
    d'essais, une réussite de justesse peut tenir en partie à la chance (2026-27, pour information, va dans le même
    sens : 2,29 et 2,86). Et le critère par tranche mélange les instants : PAR INSTANT, même les 4 couples retenus
    annoncent trop en fin de match (au milieu du 4e quart : 19 % annoncés → 14 % réels pour les tirs à 2 tentés ; 20 → 13
    pour les rebonds corrigés ; 15 → 10 pour les tirs à 3 corrigés) et les deux corrections annoncent trop peu au 1er
    quart (41 → 45 ; 29 → 33).
  - DÉCISION PRUDENTE PRISE APRÈS COUP (plus stricte que la règle, à valider ou défaire par Lucas : une constante,
    FENETRE_PAGE) : la pastille « vérifié » n'est affichée que de 5 minutes de jeu jusqu'au milieu du 3e quart-temps
    (part du temps restant entre 0,375 et 0,875). Ensuite, et en prolongation, la page garde « en test ».

Usage : python basket/etude_direct_joueurs.py [dossier brut] [sortie json] [--cache DOSSIER]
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
import etude_joueurs as EJ  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_direct_joueurs.json')
NOMS = EJ.NOMS
IDX = {s: j for j, s in enumerate(NOMS)}
COMPS = ('E', 'U')
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
SAISONS_PBP = (2021, 2026)
ETAPE1 = (2021, 2025)
APPRENDRE = (2021, 2023)
JUGER2 = (2024, 2025)
INFO = 2026
SEUIL_CAS = 1000
SEUIL_TRANCHE = 200
SEUIL_ECART = 3.0
SEUIL_CONCORDANCE = 99.0
P_MIN, P_MAX, MAX_Q = 0.05, 0.95, 6
K_APPRENDRE = 8
GRILLE_F = [round(0.6 + 0.1 * k, 1) for k in range(9)]
GRILLE_W = [round(0.1 * k, 1) for k in range(11)]
GRILLE_B = [round(0.6 + 0.1 * k, 1) for k in range(9)]
FENETRE = (0.125, 0.875)          # part du temps restant couverte par les instantanés (5 min jouées → 5 min de la fin)
FENETRE_PAGE = (0.375, 0.875)     # où la page affiche « vérifié » (décision prudente après coup : voir les notes d'exécution)
QS = [round(0.02 * k, 2) for k in range(1, 50)]
# (quart, secondes restantes au chrono) des 7 instantanés, dans l'ordre du temps
INSTANTS = [(1, 300), (1, 0), (2, 300), (2, 0), (3, 300), (3, 0), (4, 300)]
NOM_INSTANT = ['Q1 05:00', 'fin Q1', 'Q2 05:00', 'fin Q2', 'Q3 05:00', 'fin Q3', 'Q4 05:00']
FAUTES = ('CM', 'OF', 'CMU', 'CMT', 'CMD', 'CMTI')          # fautes comptées au joueur par la feuille
STATS_PAGE = ['points', 'rebonds', 'rebonds_off', 'rebonds_def', 'passes', 't2_reussis', 't2_tentes', 't3_reussis',
              't3_tentes', 'lf_tentes', 'interceptions', 'pertes', 'fautes', 'fautes_provoquees', 'evaluation', 'minutes']
CLE_FEUILLE = dict(EJ.STATS)


# ------------------------------------------------------------------------------------------------- la formule de la page
def temps_direct(q, t):
    """tempsDirect de la page : [quarts terminés, part du temps réglementaire restante] pour d = {q, t: 'mm:ss'}."""
    q = q or 1
    x = []
    for v in str(t or '').split(':'):
        try:
            x.append(float(v))
        except ValueError:
            pass
    r = x[-2] + x[-1] / 60 if len(x) >= 2 else (5 if q > 4 else 10)
    fini = q if r <= 0.01 else q - 1
    return [fini, max(0, r) / 40 if q > 4 else max(0, ((4 - q) * 10 + min(10, r)) / 40)]


def p_au_moins(T, pred, n):
    """pAuMoins de la page (table d'écarts 758 : lignes [borne basse, borne haute, quantiles 2 % → 98 %])."""
    ligne = T[-1]
    for t in T:
        if pred <= t[1]:
            ligne = t
            break
    q = ligne[2:]
    x, z = n - 0.5 - pred, len(q) - 1
    if x <= q[0]:
        return 1 - QS[0] * max(0, 1 - (q[0] - x) / (abs(q[0]) + 1))
    if x >= q[z]:
        return (1 - QS[z]) * max(0, 1 - (x - q[z]) / (abs(q[z]) + 1))
    i = 0
    while i < z - 1 and q[i + 1] <= x:
        i += 1
    f = 1 if q[i + 1] == q[i] else (x - q[i]) / (q[i + 1] - q[i])
    return 1 - (QS[i] + f * (QS[i + 1] - QS[i]))


def p_au_moins_stat(loi, T, att, n):
    """pAuMoinsStat de la page (lois 764 : empirique entière ou binomiale négative)."""
    n = math.ceil(n)
    if n <= 0:
        return 1.0

    def lire(c):
        def v(t):
            return t[c] if c < len(t) else 0
        if att <= T[0][0]:
            return v(T[0])
        for a, b in zip(T, T[1:]):
            if att <= b[0]:
                return v(a) + (v(b) - v(a)) * (att - a[0]) / (b[0] - a[0])
        return v(T[-1])
    if loi == 'empirique':
        return min(1, max(0, lire(n)))
    mu, phi = lire(1), lire(2)
    if mu <= 0:
        return 0.0
    poisson = phi <= 1.001
    r, q = (0, 0) if poisson else (mu / (phi - 1), 1 - 1 / phi)
    p, cumul = (math.exp(-mu) if poisson else phi ** (-r)), 0.0
    for k in range(n):
        cumul += p
        p *= mu / (k + 1) if poisson else (k + r) / (k + 1) * q
    return min(1, max(0, 1 - cumul))


def lire_loi(Q, pr, reste):
    return p_au_moins(Q, pr, reste) if isinstance(Q, list) else p_au_moins_stat(Q['loi'], Q['table'], pr, reste)


def attendu_restant(s0, cur, r, corr=None):
    """Valeur attendue sur le temps restant : s0 × r (page actuelle) ou la correction de l'étape 2 (f, w)."""
    if not corr:
        return s0 * r
    return corr[0] * r * max(0.0, s0 + corr[1] * (cur - s0 * (1 - r)))


def p_direct(Q, s0, cur, n, r, fautes=0, corr=None):
    """L'estimation « au moins n » en direct de la page (branche `if (jl)` de blocDemande). Q : la table rendue par
    tableQ (liste = écarts 758/788, dict = loi 764) ; None → pas de %. corr = [f, w, b] (étape 2) ou None."""
    rr = 0 if fautes >= 5 else r
    reste = n - cur
    if reste <= 0:
        return 1
    if not Q:
        return None
    pr = attendu_restant(s0, cur, rr, corr)
    if pr <= 0:
        return 0
    p = lire_loi(Q, pr, reste)
    if corr and corr[2] != 1:
        q = min(0.999, max(0.001, p))
        p = 1 / (1 + math.exp(-corr[2] * math.log(q / (1 - q))))
    return p


def table_q(tables, comp, stat, algo):
    """tableQ de la page : table de la compétition (788) si la valeur du joueur est une prévision de l'algo (s[3] = 1)."""
    c = ((tables.get('questions_comp') or {}).get(comp) or {}).get(stat)
    return (c if c and algo else None) or (tables.get('questions') or {}).get(stat) or (tables.get('questions2') or {}).get(stat)


# ------------------------------------------------------------------------------------------------- lois, en vecteurs
class Loi:
    """La même loi que lire_loi, pour des tableaux numpy (pr, reste) : résultat identique à 1e-9 près (testé)."""

    def __init__(self, Q):
        self.ecarts = isinstance(Q, list)
        self.Q = Q
        if self.ecarts:
            self.b1 = np.array([t[1] for t in Q], float)
            self.q = np.array([t[2:] for t in Q], float)
        elif Q['loi'] == 'empirique':
            T = Q['table']
            w = max(len(t) for t in T)
            self.att = np.array([t[0] for t in T], float)
            self.M = np.zeros((len(T), w))
            for i, t in enumerate(T):
                self.M[i, :len(t)] = t

    def p(self, pr, reste):
        pr, reste = np.asarray(pr, float), np.asarray(reste, float)
        out = np.zeros(len(pr))
        if self.ecarts:
            li = np.minimum(np.searchsorted(self.b1, pr, side='left'), len(self.b1) - 1)
            x = reste - 0.5 - pr
            qs = np.array(QS)
            for k in range(len(self.b1)):
                m = li == k
                if not m.any():
                    continue
                q, xx = self.q[k], x[m]
                z = len(q) - 1
                i = np.clip(np.searchsorted(q, xx, side='right') - 1, 0, z - 1)
                d = q[i + 1] - q[i]
                f = np.where(d == 0, 1.0, (xx - q[i]) / np.where(d == 0, 1.0, d))
                v = 1 - (qs[i] + f * (qs[i + 1] - qs[i]))
                bas, haut = xx <= q[0], xx >= q[z]
                v = np.where(haut, (1 - QS[z]) * np.maximum(0, 1 - (xx - q[z]) / (abs(q[z]) + 1)), v)
                v = np.where(bas, 1 - QS[0] * np.maximum(0, 1 - (q[0] - xx) / (abs(q[0]) + 1)), v)
                out[m] = v
        elif self.Q['loi'] == 'empirique':
            n = np.ceil(reste).astype(int)
            w = self.M.shape[1]
            col = np.clip(n, 0, w - 1)
            b = np.clip(np.searchsorted(self.att, pr, side='left'), 1, len(self.att) - 1)
            a = b - 1
            va, vb = self.M[a, col], self.M[b, col]
            v = va + (vb - va) * (pr - self.att[a]) / (self.att[b] - self.att[a])
            v = np.where(pr <= self.att[0], self.M[0, col], v)
            v = np.where(pr > self.att[-1], self.M[-1, col], v)
            v = np.where(n >= w, 0.0, v)
            out = np.clip(v, 0, 1)
        else:
            out = np.array([p_au_moins_stat(self.Q['loi'], self.Q['table'], a, b) for a, b in zip(pr, reste)])
        out = np.where(reste <= 0, 1.0, np.where(pr <= 0, 0.0, out))
        return out


def p_vecteur(loi, s0, cur, n, r_eff, corr=None):
    """p_direct pour des tableaux (r_eff = 0 pour un joueur éliminé)."""
    reste = n - cur
    if corr:
        pr = corr[0] * r_eff * np.maximum(0.0, s0 + corr[1] * (cur - s0 * (1 - r_eff)))
    else:
        pr = s0 * r_eff
    p = loi.p(pr, reste)
    if corr and corr[2] != 1:
        q = np.clip(p, 0.001, 0.999)
        pc = 1 / (1 + np.exp(-corr[2] * np.log(q / (1 - q))))
        p = np.where((reste <= 0) | (pr <= 0), p, pc)
    return p


# ------------------------------------------------------------------------------------------------- jeu par jeu
def secondes(chrono):
    try:
        m, s = str(chrono).split(':')
        return int(m) * 60 + int(s)
    except (ValueError, AttributeError):
        return None


def increments(typ):
    """Ce qu'un événement ajoute au joueur : [(indice de la statistique, valeur)] ; 18 = contres subis (pour l'évaluation)."""
    I = IDX
    return {
        '2FGM': [(I['points'], 2), (I['t2_reussis'], 1), (I['t2_tentes'], 1)], '2FGA': [(I['t2_tentes'], 1)],
        '3FGM': [(I['points'], 3), (I['t3_reussis'], 1), (I['t3_tentes'], 1)], '3FGA': [(I['t3_tentes'], 1)],
        'FTM': [(I['points'], 1), (I['lf_reussis'], 1), (I['lf_tentes'], 1)], 'FTA': [(I['lf_tentes'], 1)],
        'O': [(I['rebonds_off'], 1), (I['rebonds'], 1)], 'D': [(I['rebonds_def'], 1), (I['rebonds'], 1)],
        'AS': [(I['passes'], 1)], 'ST': [(I['interceptions'], 1)], 'TO': [(I['pertes'], 1)], 'FV': [(I['contres'], 1)],
        'AG': [(18, 1)], 'RV': [(I['fautes_provoquees'], 1)], **{k: [(I['fautes'], 1)] for k in FAUTES}}.get(typ)


_INC = {}


def evaluation(v):
    """PIR depuis le vecteur reconstruit (19 cases : les 18 statistiques + contres subis)."""
    I = IDX
    return (v[I['points']] + v[I['rebonds']] + v[I['passes']] + v[I['interceptions']] + v[I['contres']] + v[I['fautes_provoquees']]
            - (v[I['t2_tentes']] - v[I['t2_reussis']]) - (v[I['t3_tentes']] - v[I['t3_reussis']])
            - (v[I['lf_tentes']] - v[I['lf_reussis']]) - v[I['pertes']] - v[18] - v[I['fautes']])


def reconstruire(ev, titulaires=()):
    """Jeu par jeu d'un match → {(équipe, joueur): tableau [8 × 18]} : les 7 instantanés puis le total final (les 18
    statistiques dans l'ordre de la page ; minutes depuis les cinq de départ et les IN/OUT). None si un quart manque."""
    if not ev or {e[0] for e in ev} & {1, 2, 3, 4} != {1, 2, 3, 4}:
        return None
    nb = len(INSTANTS)
    bornes = [(q, (q - 1) * 600 + 600 - s) for q, s in INSTANTS]
    acc, mouv = {}, []
    prol, dernier = 0, None                       # prolongations : le chrono repart à 05:00
    t_cour = 0.0
    for e in ev:
        q, s, typ = e[0], secondes(e[1]), e[4]
        if q <= 4:
            if s is not None:
                t_cour = (q - 1) * 600 + 600 - min(600, s)
            else:
                t_cour = max(t_cour, (q - 1) * 600) if typ != 'EP' else q * 600
        else:
            if s is not None:
                if dernier is not None and s > dernier + 120:
                    prol += 1
                dernier = s
                t_cour = 2400 + prol * 300 + 300 - min(300, s)
            else:
                t_cour = max(t_cour, 2400)
        if not e[3]:
            continue
        cle = (e[2], e[3])
        if typ in ('IN', 'OUT'):
            mouv.append((t_cour, len(mouv), cle, typ))
            continue
        if typ not in _INC:
            _INC[typ] = increments(typ)
        inc = _INC[typ]
        if not inc:
            continue
        k = nb
        for i, (bq, bt) in enumerate(bornes):
            if q <= bq and t_cour <= bt:
                k = i
                break
        a = acc.get(cle)
        if a is None:
            a = acc[cle] = np.zeros((nb + 1, 19))
        for j, x in inc:
            a[k, j] += x
    fin = 2400 + (prol + 1) * 300 if any(e[0] > 4 for e in ev) else 2400
    # minutes : intervalles sur le terrain
    debut, inter = {c: 0.0 for c in titulaires}, {}
    for t, _, cle, typ in sorted(mouv):
        if typ == 'IN':
            debut.setdefault(cle, t)
        elif cle in debut:
            inter.setdefault(cle, []).append((debut.pop(cle), t))
    for cle, t in debut.items():
        inter.setdefault(cle, []).append((t, fin))
    out = {}
    for cle in set(acc) | set(inter):
        a = np.cumsum(acc.get(cle, np.zeros((nb + 1, 19))), axis=0)
        for k in range(nb + 1):
            T = bornes[k][1] if k < nb else fin
            a[k, 0] = sum(max(0.0, min(y, T) - min(x, T)) for x, y in inter.get(cle, [])) / 60
            a[k, IDX['evaluation']] = evaluation(a[k])
        out[cle] = a[:, :18]
    return out


def ligne_feuille(p):
    return np.array([EJ.minutes(p.get('Minutes'))] + [float(p.get(k) or 0) for _, k in EJ.STATS[1:]])


def controler(rec, feuille):
    """Cohérence d'un match : (ok, {(équipe, joueur): concordance par statistique [18 booléens]}). ok = points, rebonds
    et passes reconstruits identiques à la feuille pour chaque joueur ayant joué, et aucun joueur inconnu avec une stat."""
    conc, vus, ok = {}, set(), True
    B = [IDX['points'], IDX['rebonds'], IDX['passes']]
    for eq in feuille.get('Stats') or []:
        for p in eq.get('PlayersStats') or []:
            pid = str(p.get('Player_ID') or '').strip()
            v = ligne_feuille(p)
            if not pid:
                continue
            cle = (p.get('Team'), pid)
            vus.add(cle)
            r = rec.get(cle)
            if r is None:
                if v[0] > 0 and any(v[b] for b in B):
                    ok = False
                continue
            c = np.abs(r[-1] - v) < 1e-9
            c[0] = abs(r[-1][0] - v[0]) <= 0.1 + 1e-9
            conc[cle] = c
            if not all(c[b] for b in B):
                ok = False
    for cle, r in rec.items():
        if cle not in vus and any(r[-1][b] for b in B):
            ok = False
    return ok, conc


def titulaires_de(feuille):
    return [(p.get('Team'), str(p.get('Player_ID') or '').strip()) for eq in feuille.get('Stats') or []
            for p in eq.get('PlayersStats') or [] if p.get('IsStarter') == 1]


# ------------------------------------------------------------------------------------------------- valeur attendue
def valeur_affichee(regle_j, stat, temoin, pred, pred_adv, c783=None):
    """(valeur attendue affichée par la page, 1 si prévision de l'algo) — previsions.py stats_ligne, sans les fourchettes.
    c783 : la ligne [valeur, …, 1 si nouveau centre] de prevoir_783 quand la statistique est branchée (788)."""
    if c783 is not None and c783[6] == 1:
        return round(float(c783[0]), 1), 1
    x = regle_j[stat]
    j = IDX[stat]
    if x.get('retenu'):
        return round(float((pred_adv if x['reglage']['adversaire'] else pred)[j]), 1), 1
    return round(float(temoin[j]), 1), 0


def tables_page():
    """Les tables « au moins N » telles que previsions.py les publie (questions, questions2, questions_comp)."""
    import previsions as PV
    return {'questions': PV.questions_calibrees(), 'questions2': PV.questions_calibrees_764(),
            'questions_comp': PV.questions_par_competition(), 'branche': {c: sorted(S) for c, S in PV.branchement_788().items()}}


def preparer(dossier, journal=print):
    """Toutes les lignes (joueur, match) 2021-22 → 2026-27 avec jeu par jeu cohérent : valeurs attendues affichées,
    instantanés, réel. Rend (lignes, controle). Lourd (quelques minutes) : mis en cache par main."""
    t0 = time.time()
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        regle_eq = json.load(f)['candidat']
    M = EJ.charger_joueurs(dossier)
    journal(f'{len(M)} matchs chargés · {time.time() - t0:.0f} s')
    # valeurs d'avant-match : un passage de rejouer par réglage utile (statistiques retenues par 748) + le témoin
    regl = sorted({(x['reglage']['demi_vie'], x['reglage']['poids_minutes']) for s, x in regle_j.items()
                   if x.get('retenu') and s in STATS_PAGE})
    att = {}                                   # (i, pid) -> {'temoin', stat: (valeur, algo)}
    for hv, m0 in regl:
        for (i, cp, sa, v, t, p, pa, pid, nom) in EJ.rejouer(M, None, hv, m0):
            if not SAISONS_PBP[0] <= sa <= SAISONS_PBP[1]:
                continue
            d = att.setdefault((i, pid), {'v': v, 'temoin': t, 's': {}})
            for s in STATS_PAGE:
                x = regle_j[s]
                if x.get('retenu') and (x['reglage']['demi_vie'], x['reglage']['poids_minutes']) == (hv, m0):
                    d['s'][s] = valeur_affichee(regle_j, s, t, p, pa)
        journal(f'  rejouer demi-vie {hv}, poids {m0} : {len(att)} lignes · {time.time() - t0:.0f} s')
    for d in att.values():
        for s in STATS_PAGE:
            if s not in d['s']:
                d['s'][s] = valeur_affichee(regle_j, s, d['temoin'], None, None)
    # 788 : centres de l'étude 783 là où ils sont branchés
    T = tables_page()
    n783, manque783 = 0, 0
    if any(T['branche'].values()):
        import etude_precision as EPR
        p783 = EPR.prevoir_783(M, regle_j, regle_eq, EPR.complements(dossier), EPR.charger_sortie())
        for (i, pid), d in att.items():
            for s in T['branche'].get(M[i]['comp']) or []:
                x = (p783.get((i, pid)) or {}).get(s)
                if x is not None and x[6] == 1 and np.isfinite(x[0]):
                    d['s'][s] = valeur_affichee(regle_j, s, None, None, None, x)
                    n783 += 1
                else:
                    manque783 += 1
        del p783
        journal(f'  centres 783 : {n783} valeurs branchées, {manque783} sans centre (valeur et table communes) · {time.time() - t0:.0f} s')
    # jeu par jeu
    par_match = {}
    for (i, pid) in att:
        par_match.setdefault(i, []).append(pid)
    ctl = {c: {'matchs_feuille': 0, 'sans_jeu_par_jeu': 0, 'illisibles': 0, 'incoherents': 0, 'gardes': 0,
               'lignes': 0, 'concordance': {s: 0 for s in NOMS}} for c in COMPS}
    lignes = []
    feuilles, pbp = {}, {}
    for i in sorted(par_match):
        m = M[i]
        cs = f"{m['comp']}{m['saison']}"
        if cs not in pbp:
            feuilles.clear()
            pbp.clear()
            try:
                with gzip.open(os.path.join(dossier, f'pbp_{cs}.json.gz'), 'rt', encoding='utf-8') as f:
                    pbp[cs] = json.load(f).get('matchs') or {}
            except (OSError, ValueError):
                pbp[cs] = {}
            with gzip.open(os.path.join(dossier, f'{cs}.json.gz'), 'rt', encoding='utf-8') as f:
                feuilles[cs] = json.load(f).get('feuilles') or {}
        C = ctl[m['comp']]
        C['matchs_feuille'] += 1
        ev, fe = pbp[cs].get(str(m['num'])), feuilles[cs].get(str(m['num']))
        if not ev or not fe:
            C['sans_jeu_par_jeu'] += 1
            continue
        rec = reconstruire(ev, titulaires_de(fe))
        if rec is None:
            C['illisibles'] += 1
            continue
        ok, conc = controler(rec, fe)
        if not ok:
            C['incoherents'] += 1
            continue
        C['gardes'] += 1
        eq_de = {pid: code for code in (m['dom'], m['ext']) for pid, _, _ in m['joueurs'].get(code, [])}
        for pid in par_match[i]:
            cle = (eq_de.get(pid), pid)
            if cle not in rec or cle not in conc:
                continue
            d = att[(i, pid)]
            C['lignes'] += 1
            for j, s in enumerate(NOMS):
                C['concordance'][s] += int(conc[cle][j])
            lignes.append({'i': i, 'comp': m['comp'], 'saison': m['saison'], 'pid': pid,
                           's0': np.array([d['s'][s][0] for s in STATS_PAGE]), 'algo': np.array([d['s'][s][1] for s in STATS_PAGE]),
                           'inst': rec[cle][:len(INSTANTS)].astype(np.float32), 'reel': d['v'].astype(np.float32),
                           'conc': conc[cle].copy()})
    journal(f'{len(lignes)} lignes joueur × match · {time.time() - t0:.0f} s')
    return lignes, ctl, {'centres_783': n783, 'sans_centre_783': manque783}


# ------------------------------------------------------------------------------------------------- jugement
def fiabilite(p, y):
    """Tranches de 10 % : n, % annoncé moyen, % réel ; verdict du critère 758/764 (non arrondi)."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    k = np.minimum(9, (p * 10).astype(int))
    lignes, ok, pire = [], True, 0.0
    for t in range(10):
        m = k == t
        n = int(m.sum())
        if not n:
            continue
        a, r = 100 * float(p[m].mean()), 100 * float(y[m].mean())
        lignes.append({'tranche': f'{10 * t}-{10 * t + 10} %', 'n': n, 'annonce': round(a, 1), 'reel': round(r, 1)})
        if n >= SEUIL_TRANCHE:
            pire = max(pire, abs(a - r))
            if abs(a - r) > SEUIL_ECART:
                ok = False
    return {'calibree': ok, 'pire_ecart': round(pire, 2), 'tranches': lignes, 'questions': int(len(p))}


def bloc(X, stat):
    """Tableaux (ligne × instantané) d'une statistique pour une liste de lignes : s0, cur, r effectif, réel, etc."""
    k = STATS_PAGE.index(stat)
    j = IDX[stat]
    L = [x for x in X if x['conc'][j]]
    n, ni = len(L), len(INSTANTS)
    if not n:
        return None
    r = np.array([temps_direct(q, f'{s // 60:02d}:{s % 60:02d}')[1] for q, s in INSTANTS])
    cur = np.array([x['inst'][:, j] for x in L], float)
    fautes = np.array([x['inst'][:, IDX['fautes']] for x in L], float)
    return {'s0': np.repeat(np.array([x['s0'][k] for x in L]), ni), 'algo': np.repeat(np.array([x['algo'][k] for x in L]), ni),
            'cur': cur.ravel(), 'r': np.where(fautes.ravel() >= 5, 0.0, np.tile(r, n)), 'inst': np.tile(np.arange(ni), n),
            'reel': np.repeat(np.array([x['reel'][j] for x in L], float), ni),
            'saison': np.repeat(np.array([x['saison'] for x in L]), ni), 'ligne': np.repeat(np.arange(n), ni),
            'entre': (np.array([x['inst'][:, 0] for x in L], float).ravel() > 0), 'n_lignes': n}


def estimer(B, lois, n, corr=None, masque=None):
    """% estimé pour le seuil n (tableau) ; lois = (loi commune, loi de la compétition ou None)."""
    m = np.ones(len(B['s0']), bool) if masque is None else masque
    p = np.zeros(int(m.sum()))
    alg = B['algo'][m] == 1
    for loi, sel in ((lois[1], alg), (lois[0], ~alg)) if lois[1] is not None else ((lois[0], np.ones(len(p), bool)),):
        if sel.any():
            p[sel] = p_vecteur(loi, B['s0'][m][sel], B['cur'][m][sel], n[sel], B['r'][m][sel], corr)
    return p


def questions(B, lois, corr=None, masque=None):
    """La grille de la règle : pour chaque (ligne, instantané), les 6 premiers N > cur dont le % est entre 5 et 95 %.
    Rend (p, arrivé 0/1, indice de la case d'origine)."""
    idx = np.arange(len(B['s0'])) if masque is None else np.where(masque)[0]
    idx = idx[B['r'][idx] > 0]
    pris = np.zeros(len(B['s0']), int)
    P, Y, O = [], [], []
    k = 0
    while len(idx) and k < 80:
        k += 1
        m = np.zeros(len(B['s0']), bool)
        m[idx] = True
        n = np.floor(B['cur'][idx]) + k
        p = estimer(B, lois, n, corr, m)
        garde = (p >= P_MIN) & (p <= P_MAX)
        P.append(p[garde])
        Y.append((B['reel'][idx][garde] >= n[garde]).astype(float))
        O.append(idx[garde])
        pris[idx[garde]] += 1
        idx = idx[(p >= P_MIN) & (pris[idx] < MAX_Q)]
    if not P:
        return np.zeros(0), np.zeros(0), np.zeros(0, int)
    return np.concatenate(P), np.concatenate(Y), np.concatenate(O)


def juger(B, lois, saisons, corr=None):
    """Verdict de la règle sur une période (saisons incluses)."""
    m = (B['saison'] >= saisons[0]) & (B['saison'] <= saisons[1])
    p, y, o = questions(B, lois, corr, m)
    fb = fiabilite(p, y) if len(p) else {'calibree': False, 'pire_ecart': None, 'tranches': [], 'questions': 0}
    cas = int(len(np.unique(B['ligne'][o])))
    par_inst = []
    for t in range(len(INSTANTS)):
        s = B['inst'][o] == t
        if s.any():
            par_inst.append({'instant': NOM_INSTANT[t], 'n': int(s.sum()), 'annonce': round(100 * float(p[s].mean()), 1),
                             'reel': round(100 * float(y[s].mean()), 1)})
    e = B['entre'][o]
    entree = [{'cas': nom, 'n': int(s.sum()), 'annonce': round(100 * float(p[s].mean()), 1), 'reel': round(100 * float(y[s].mean()), 1)}
              for nom, s in (('déjà entré en jeu', e), ('pas encore entré en jeu', ~e)) if s.any()]
    return {'cas': cas, 'questions': fb['questions'], 'assez_de_cas': cas >= SEUIL_CAS, 'calibree': fb['calibree'],
            'passe': bool(fb['calibree'] and cas >= SEUIL_CAS and fb['questions'] > 0), 'pire_ecart': fb['pire_ecart'],
            'tranches': fb['tranches'], 'par_instant': par_inst, 'selon_entree_en_jeu': entree}


def perte(B, lois, m, corr):
    """Perte logarithmique moyenne sur les questions fixes N = cur+1 … cur+K_APPRENDRE (cases du masque m)."""
    tot, n = 0.0, 0
    for k in range(1, K_APPRENDRE + 1):
        N = np.floor(B['cur'][m]) + k
        p = np.clip(estimer(B, lois, N, corr, m), 0.001, 0.999)
        y = B['reel'][m] >= N
        tot += float(-(np.where(y, np.log(p), np.log(1 - p))).sum())
        n += len(p)
    return tot / max(1, n)


def apprendre(B, lois, saisons=APPRENDRE):
    """Étape 2 : (f, w) puis b, par perte logarithmique sur les saisons d'apprentissage. Rend ([f, w, b], détail)."""
    m = (B['saison'] >= saisons[0]) & (B['saison'] <= saisons[1]) & (B['r'] > 0)
    if not m.any():
        return None, {}
    base = perte(B, lois, m, None)
    mieux = (base, 1.0, 0.0)
    for f in GRILLE_F:
        for w in GRILLE_W:
            v = perte(B, lois, m, [f, w, 1.0])
            if v < mieux[0] - 1e-12:
                mieux = (v, f, w)
    _, f, w = mieux
    mb = (mieux[0], 1.0)
    for b in GRILLE_B:
        v = perte(B, lois, m, [f, w, b])
        if v < mb[0] - 1e-12:
            mb = (v, b)
    return [f, w, mb[1]], {'perte_actuelle': round(base, 5), 'perte_corrigee': round(mb[0], 5), 'cases': int(m.sum())}


def ecrire(doc, sortie):
    tmp = sortie + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, sortie)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    dossier = args[0] if args else os.path.join(ICI, 'brut')
    sortie = args[1] if len(args) > 1 else SORTIE
    cache = argv[argv.index('--cache') + 1] if '--cache' in argv else ''
    if cache:
        args = [a for a in args if a != cache]
        dossier = args[0] if args else os.path.join(ICI, 'brut')
        sortie = args[1] if len(args) > 1 else SORTIE
    fc = os.path.join(cache, 'lignes_807.pkl') if cache else ''
    if fc and os.path.exists(fc):
        with open(fc, 'rb') as f:
            X, ctl, info = pickle.load(f)
        print(f'cache relu : {len(X)} lignes', flush=True)
    else:
        X, ctl, info = preparer(dossier, lambda t: print(t, flush=True))
        if fc:
            os.makedirs(cache, exist_ok=True)
            with open(fc, 'wb') as f:
                pickle.dump((X, ctl, info), f, protocol=4)
    T = tables_page()
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 807,
           'regle': __doc__.split('RÈGLE', 1)[1].split("NOTES D'EXÉCUTION")[0].split('Usage :')[0].strip(),
           'notes_d_execution': (__doc__.split("NOTES D'EXÉCUTION", 1)[1].split('Usage :')[0].strip() if "NOTES D'EXÉCUTION" in __doc__ else ''),
           'periodes': {'etape_1': '2021-22 → 2025-26', 'etape_2_apprise': '2021-22 → 2023-24', 'etape_2_jugee': '2024-25 → 2025-26',
                        'information': '2026-27'},
           'fenetre_jugee': list(FENETRE), 'fenetre_page': list(FENETRE_PAGE), 'instantanes': NOM_INSTANT, 'valeurs_attendues': info,
           'controle': {}, 'stats': {c: {} for c in COMPS}, 'verifie': {c: [] for c in COMPS},
           'corrections': {c: {} for c in COMPS}, 'en_test': {c: {} for c in COMPS}, 'etat': 'en cours'}
    for c in COMPS:
        C = ctl[c]
        doc['controle'][c] = {**{k: v for k, v in C.items() if k != 'concordance'},
                              'concordance_pct': {s: round(100 * C['concordance'][s] / max(1, C['lignes']), 2) for s in STATS_PAGE}}
        print(f"{NOM_COMP[c]} : {C['matchs_feuille']} matchs, {C['sans_jeu_par_jeu']} sans jeu par jeu, {C['illisibles']} illisibles, "
              f"{C['incoherents']} incohérents écartés, {C['gardes']} gardés, {C['lignes']} lignes · concordance "
              + ' '.join(f"{s}={doc['controle'][c]['concordance_pct'][s]}" for s in STATS_PAGE), flush=True)
    ecrire(doc, sortie)
    for c in COMPS:
        Xc = [x for x in X if x['comp'] == c]
        for s in STATS_PAGE:
            Qc = ((T['questions_comp'].get(c) or {}).get(s))
            Q0 = T['questions'].get(s) or T['questions2'].get(s)
            if not Q0:
                doc['en_test'][c][s] = 'pas de % « au moins N » sur la page'
                continue
            if doc['controle'][c]['concordance_pct'][s] < SEUIL_CONCORDANCE:
                doc['en_test'][c][s] = f"non reconstructible proprement ({doc['controle'][c]['concordance_pct'][s]} % de lignes concordantes)"
                print(f'{NOM_COMP[c]:10s} {s:18s} non jugée : {doc["en_test"][c][s]}', flush=True)
                continue
            B = bloc(Xc, s)
            lois = (Loi(Q0), Loi(Qc) if Qc else None)
            e1 = juger(B, lois, ETAPE1)
            r = {'table': 'compétition (788)' if Qc else ('758' if s in T['questions'] else '764'), 'etape_1': e1,
                 'etape_1_information_2026': juger(B, lois, (INFO, INFO))}
            txt = ' '.join(f"{t['annonce']:.0f}/{t['reel']:.0f}" for t in e1['tranches'])
            print(f"{NOM_COMP[c]:10s} {s:18s} étape 1 {'PASSE ' if e1['passe'] else 'échoue'} · {e1['cas']} cas, {e1['questions']} questions · "
                  f"pire écart {e1['pire_ecart']} · {txt}", flush=True)
            if e1['passe']:
                doc['verifie'][c].append(s)
            elif not e1['assez_de_cas']:
                doc['en_test'][c][s] = f"moins de {SEUIL_CAS} cas"
            else:
                corr, det = apprendre(B, lois)
                e2 = juger(B, lois, JUGER2, corr)
                r['etape_2'] = {'correction': corr, 'apprentissage': det, 'jugement': e2,
                                'actuelle_sur_la_meme_periode': juger(B, lois, JUGER2),
                                'information_2026': juger(B, lois, (INFO, INFO), corr), 'retenue': e2['passe']}
                txt = ' '.join(f"{t['annonce']:.0f}/{t['reel']:.0f}" for t in e2['tranches'])
                print(f"{'':10s} {'':18s} étape 2 {'RETENUE' if e2['passe'] else 'non    '} · f, w, b = {corr} · {e2['cas']} cas, "
                      f"{e2['questions']} questions · pire écart {e2['pire_ecart']} · {txt}", flush=True)
                if e2['passe']:
                    doc['verifie'][c].append(s)
                    doc['corrections'][c][s] = corr
                else:
                    doc['en_test'][c][s] = (f"étape 1 : pire écart {e1['pire_ecart']} points ; correction non retenue "
                                            f"(pire écart {e2['pire_ecart']} points sur 2024-25 → 2025-26)")
            doc['stats'][c][s] = r
            ecrire(doc, sortie)
    doc['etat'] = 'terminé'
    ecrire(doc, sortie)
    print('Vérifié :', doc['verifie'], '· corrections :', doc['corrections'], flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
