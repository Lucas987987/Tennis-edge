#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_calibration_stats.py — paquet 764 (08/12/2026, Lucas : les % « au moins N » doivent devenir fiables pour
les 8 statistiques que l'étude 758 n'a pas pu calibrer). Étude privée, aucune cote.

CONSTAT de départ (lu dans basket/etude_questions.json, paquet 758) — pourquoi ces 8 statistiques ratent :
  - contres, interceptions, rebonds offensifs, tirs à 3 réussis, lancers : tout va bien dans les tranches basses, et
    ça casse dans les tranches hautes (annoncé 87–96 %, réel 55–80 %). La table 758 est un décalage continu
    (réel − attendu) partagé par tout un décile ; dans le dernier décile (attendu de 0,7 à 5 contres par exemple),
    un joueur attendu à 2 hérite des écarts de ceux attendus à 0,8 : « au moins 1 » est annoncé quasi certain.
    Un petit nombre entier (0, 1, 2) ne se décrit pas par un décalage : sa dispersion grandit avec sa moyenne ;
  - minutes : annoncé 2 à 4 points trop haut dans presque toutes les tranches. La table 758 compte « au moins N »
    à partir de N − 0,5 (correction pour nombres entiers) alors que les minutes ne sont pas entières et que le
    jugement se fait à N ;
  - pertes de balle : une seule tranche hors critère (95 % annoncé, 92 % réel), même cause que les petits nombres.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Statistiques concernées : minutes, t3_reussis, lf_reussis, lf_tentes, rebonds_off, contres, pertes, interceptions
    (les 10 autres restent sur les tables du paquet 758, on n'y touche pas).
  Valeur attendue : exactement celle du paquet 758 (prévision de l'algo pour les statistiques retenues par l'étude
    748, moyenne de la saison pour les autres ; mêmes réglages).
  Deux candidats, dans cet ordre :
    (A) LOI EMPIRIQUE ENTIÈRE. Les lignes de la validation sont rangées par valeur attendue et coupées en 20 tranches
        de même taille (les tranches de même moyenne attendue sont fusionnées). Pour chaque tranche : la moyenne de
        la valeur attendue et la part observée des valeurs RÉELLES ≥ n, pour chaque entier n ≥ 1. En direct :
        P(au moins n) = interpolation linéaire, selon la valeur attendue, entre les deux tranches voisines (au-delà
        des tranches extrêmes : la tranche extrême). Aucune interpolation sur n, aucune hypothèse de forme.
    (B) BINOMIALE NÉGATIVE. Mêmes 20 tranches. Pour chaque tranche : la moyenne attendue, la moyenne RÉELLE et la
        dispersion φ = Σ (réel − moyenne corrigée)² / Σ moyenne corrigée (φ ≤ 1 → loi de Poisson). En direct : la
        moyenne corrigée μ et φ sont interpolées selon la valeur attendue ; P(au moins n) = 1 − Σ_{k<n} P(X = k)
        pour une binomiale négative de moyenne μ et de variance φ·μ.
    Pas de troisième candidat « ne joue pas / joue » pour les minutes : l'étude ne juge que des joueurs qui ont joué
    (règle du paquet 748), il n'y a donc aucun « ne joue pas » dans les données ; la question reste « s'il joue ».
  Apprentissage des tables sur la validation 2015-16 → 2019-20 UNIQUEMENT (2020-21 jamais utilisée).
  Jugement UNE SEULE FOIS sur 2021-22 → 2025-26, avec le critère et la grille du paquet 758, inchangés :
    - pour chaque joueur, des questions « au moins N », N entier autour de la valeur attendue arrondie (de −6 à +6
      pour les minutes, de −3 à +3 pour les 7 autres, comme le fait le code du paquet 758), N ≥ 1 ;
    - probabilités annoncées rangées par tranches de 10 %, comparées à la fréquence réelle ;
    - CALIBRÉE si, dans chaque tranche d'au moins 200 questions, |% annoncé moyen − fréquence réelle| ≤ 3 points ;
    - les tables jugées sont celles qui sont écrites dans la sortie (arrondies à 4 décimales), pas des versions
      plus précises.
  Choix, statistique par statistique : (A) s'il est calibré, sinon (B) s'il l'est, sinon AUCUN — la statistique
    reste non calibrée, on l'écrit, et elle n'entre pas dans la « Demande à l'algo ».
  Le critère s'applique à l'ensemble EuroLeague + EuroCup. Chaque circuit est aussi jugé à part, pour information :
    si un circuit seul sort du critère, la sortie le signale (« circuits_en_echec »), sans changer le choix.
  La fiabilité sur la validation est écrite aussi (pour comprendre un échec) ; elle ne décide de rien.

Usage : python basket/etude_calibration_stats.py [dossier brut] [sortie json]
"""
import datetime as dt
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_joueurs as EJ  # noqa: E402
import etude_questions as EQ  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_calibration_stats.json')
VALIDATION, JUGER = EQ.VALIDATION, EQ.JUGER
STATS = ['minutes', 't3_reussis', 'lf_reussis', 'lf_tentes', 'rebonds_off', 'contres', 'pertes', 'interceptions']
ORDRE = ['A', 'B']                                               # ordre du choix, fixé par la règle
LOIS = {'A': 'empirique', 'B': 'binomiale_negative'}
TRANCHES = 20
CIRCUITS = {'E': 'euroleague', 'U': 'eurocup'}


def largeur(stat):
    """Grille de questions du paquet 758 : ±6 pour les minutes, ±3 pour les autres statistiques d'ici."""
    return 6 if stat == 'minutes' else 3


# ------------------------------------------------------------------------------------------------- lecture en direct
def interp(T, att, col):
    """Colonne `col` de la table, interpolée selon la valeur attendue (colonne 0, croissante) ; extrêmes : à plat.
    Une ligne plus courte que `col` vaut 0 (personne n'a atteint ce nombre dans la tranche)."""
    def v(t):
        return t[col] if col < len(t) else 0.0
    if att <= T[0][0]:
        return v(T[0])
    for a, b in zip(T, T[1:]):
        if att <= b[0]:
            return v(a) + (v(b) - v(a)) * (att - a[0]) / (b[0] - a[0])
    return v(T[-1])


def p_au_moins(loi, T, att, n):
    """P(réel ≥ n) pour une valeur attendue `att`. loi 'empirique' : lignes [attendu, P(≥1), P(≥2), …] ;
    loi 'binomiale_negative' : lignes [attendu, moyenne réelle, dispersion φ]."""
    n = math.ceil(n)
    if n <= 0:
        return 1.0
    if loi == 'empirique':
        return min(1.0, max(0.0, interp(T, att, n)))
    mu, phi = interp(T, att, 1), interp(T, att, 2)
    if mu <= 0:
        return 0.0
    if phi <= 1.001:                                             # Poisson
        p, ratio = math.exp(-mu), lambda k: mu / (k + 1)
    else:
        r, q = mu / (phi - 1), 1 - 1 / phi
        p, ratio = phi ** (-r), lambda k: (k + r) / (k + 1) * q
    cumul = 0.0
    for k in range(n):
        cumul += p
        p *= ratio(k)
    return min(1.0, max(0.0, 1 - cumul))


# ------------------------------------------------------------------------------------------------- apprentissage
def decoupe(att):
    """Indices des lignes par tranche (20 tranches de même taille selon la valeur attendue ; les tranches de même
    moyenne attendue — beaucoup de joueurs à 0 de moyenne — sont fusionnées)."""
    att = np.asarray(att, float)
    ordre = np.argsort(att, kind='stable')
    G = []
    for g in np.array_split(ordre, TRANCHES):
        if not len(g):
            continue
        if G and float(att[g].mean()) - float(att[G[-1]].mean()) < 1e-4:
            G[-1] = np.concatenate([G[-1], g])
        else:
            G.append(g)
    return G


def table_empirique(att, reel):
    """(A) par tranche : [moyenne attendue, P(réel ≥ 1), P(réel ≥ 2), …] (les zéros de fin sont coupés)."""
    att, reel = np.asarray(att, float), np.asarray(reel, float)
    T = []
    for g in decoupe(att):
        y = reel[g]
        ligne = [round(float(att[g].mean()), 4)]
        for n in range(1, int(math.floor(y.max())) + 1):
            ligne.append(round(float((y >= n).mean()), 4))
        while len(ligne) > 1 and ligne[-1] == 0:
            ligne.pop()
        T.append(ligne)
    return T


def table_binomiale(att, reel):
    """(B) par tranche : [moyenne attendue, moyenne réelle, dispersion φ] (φ mesurée autour de la moyenne corrigée)."""
    att, reel = np.asarray(att, float), np.asarray(reel, float)
    G = decoupe(att)
    T = [[round(float(att[g].mean()), 4), round(float(reel[g].mean()), 4), 1.0] for g in G]
    xs, ms = [t[0] for t in T], [t[1] for t in T]
    for t, g in zip(T, G):
        mu = np.interp(att[g], xs, ms)
        t[2] = round(max(1.0, float(((reel[g] - mu) ** 2).sum() / max(1e-9, mu.sum()))), 4)
    return T


def questions(lignes, loi, T, stat):
    """Les questions « au moins N » de la grille 758 : [(p annoncé, arrivé 0/1)] pour des lignes (attendu, réel)."""
    larg, paires, memo = largeur(stat), [], {}
    for a, y in lignes:
        base = int(round(a))
        for d in range(-larg, larg + 1):
            n = base + d
            if n < 1:
                continue
            cle = (round(a, 3), n)
            if cle not in memo:
                memo[cle] = p_au_moins(loi, T, cle[0], n)
            paires.append((memo[cle], int(y >= n)))
    return paires


def juger(L, att, j, stat, loi, T):
    """Fiabilité sur la période jugée (ensemble, puis chaque circuit à part) et, pour information, sur la validation."""
    def lignes(periode, comp=None):
        return [(att(r), r[3][j]) for r in L if EQ.dans(r[2], periode) and (comp is None or r[1] == comp)]
    fb = EQ.fiabilite(questions(lignes(JUGER), loi, T, stat))
    par = {nom: EQ.fiabilite(questions(lignes(JUGER, c), loi, T, stat)) for c, nom in CIRCUITS.items()}
    return {'loi': loi, 'fiabilite': fb, 'par_circuit': par,
            'circuits_en_echec': [nom for nom, f in par.items() if not f['calibree']],
            'validation': EQ.fiabilite(questions(lignes(VALIDATION), loi, T, stat)), 'table': T}


def pire_ecart(fb):
    """Plus grand |annoncé − réel| parmi les tranches d'au moins 200 questions (en points)."""
    e = [abs(t['annonce'] - t['reel']) for t in fb['tranches'] if t['n'] >= 200]
    return round(max(e), 1) if e else None


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        RJ = json.load(f)['stats']
    M = EJ.charger_joueurs(dossier)
    out = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 764,
           'regle': "8 statistiques non calibrées par l'étude 758 ; candidats dans l'ordre (A) loi empirique entière par "
                    "tranche de la valeur attendue, (B) binomiale négative ; tables apprises sur 2015-16 → 2019-20, jugées "
                    "une seule fois sur 2021-22 → 2025-26 ; calibrée si, dans chaque tranche de 10 % d'au moins 200 "
                    "questions, l'écart annoncé − réel est au plus de 3 points ; le premier candidat calibré est retenu, "
                    "sinon aucun",
           'lecture': {'empirique': "lignes [valeur attendue, P(≥1), P(≥2), …] ; interpoler selon la valeur attendue",
                       'binomiale_negative': "lignes [valeur attendue, moyenne réelle, dispersion φ] ; interpoler puis "
                                             "binomiale négative de moyenne μ et de variance φ·μ (Poisson si φ ≤ 1)"},
           'stats': {}}
    par_reglage = {}
    for s in STATS:
        x = RJ[s]['reglage']
        par_reglage.setdefault((x['demi_vie'], x['poids_minutes']), []).append(s)
    for (hv, m0), stats in par_reglage.items():
        L = EJ.rejouer(M, None, hv, m0)
        for s in stats:
            j = EJ.NOMS.index(s)
            algo = bool(RJ[s].get('retenu'))
            adv = RJ[s]['reglage']['adversaire']
            att = lambda r: float((r[6] if adv else r[5])[j]) if algo else float(r[4][j])  # noqa: E731 — comme le 758
            V = [r for r in L if EQ.dans(r[2], VALIDATION)]
            av, yv = [att(r) for r in V], [r[3][j] for r in V]
            C = {'A': juger(L, att, j, s, LOIS['A'], table_empirique(av, yv)),
                 'B': juger(L, att, j, s, LOIS['B'], table_binomiale(av, yv))}
            choix = next((c for c in ORDRE if C[c]['fiabilite']['calibree']), None)
            out['stats'][s] = {'source': 'algo' if algo else 'moyenne_saison', 'lignes_validation': len(V),
                               'retenu': choix, 'loi': LOIS[choix] if choix else None,
                               'calibree': bool(choix), 'table': C[choix]['table'] if choix else None,
                               'fiabilite': C[choix]['fiabilite'] if choix else None,
                               'circuits_en_echec': C[choix]['circuits_en_echec'] if choix else None,
                               'candidats': C}
            for c in ORDRE:
                fb = C[c]['fiabilite']
                print(f"{s:14s} ({c}) {'calibrée' if fb['calibree'] else 'NON     '} · pire écart {pire_ecart(fb)} · "
                      f"{fb['questions']} questions · circuits en échec : {C[c]['circuits_en_echec'] or 'aucun'} · "
                      + ' '.join(f"{t['annonce']:.0f}/{t['reel']:.0f}" for t in fb['tranches']), flush=True)
            print(f"{s:14s} → {choix or 'AUCUN (reste non calibrée)'}", flush=True)
    out['calibrees'] = [s for s in STATS if out['stats'][s]['calibree']]
    out['non_calibrees'] = [s for s in STATS if not out['stats'][s]['calibree']]
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
