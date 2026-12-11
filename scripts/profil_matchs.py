#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
profil_matchs.py — paquet 882 (11/12/2026, Lucas : « 1-2-3-4 »). LE PROFIL DES MATCHS D'UN JOUEUR, page publique.

Des RÉSULTATS seulement (scripts/joueurs_tous.py : tous ses matchs connus) : aucun prix, aucun %, de l'algo ni d'ailleurs.
Descriptif : rien ne change dans le % de l'algo.

RÈGLE ÉCRITE AVANT LE CODE
  - Fenêtre : ses matchs des 24 derniers mois (jusqu'à son dernier match connu), tous niveaux ; abandons écartés (le
    score ne dit pas comment le match aurait fini), forfaits déjà absents.
  - Cinq lignes :
      · 1er set gagné → match gagné : sur les matchs où il a gagné le 1er set, la part qu'il a gagnée ;
      · 1er set perdu → match renversé : sur les matchs où il a perdu le 1er set, la part qu'il a gagnée ;
      · tie-breaks : sets finis 7-6 gagnés sur tous ses sets finis 7-6 ou 6-7 ;
      · set décisif : matchs allés au dernier set (3e en 2 sets gagnants, 5e en 3) gagnés ;
      · le lendemain d'un match allé au set décisif : son bilan dans le match joué le jour suivant, à côté de son
        bilan sur toute la fenêtre.
  - Une ligne de moins de MIN (10) cas n'est pas montrée.
"""
import datetime as dt
import re

MIN = 10
FENETRE_JOURS = 730


def sets_du(sc):
    """« 6-4 3-6 7-6 » vu du joueur → [(ses jeux, jeux adverses)] ; None pour un abandon ou un score sans set."""
    s = str(sc or '')
    if not s or re.search(r'(?i)ab\.|ret|w/o|def', s):
        return None
    sets = [(int(a), int(b)) for a, b in re.findall(r'(\d+)-(\d+)', s)]
    return sets or None


def decisif(sets):
    """Le match est allé au dernier set : 3 sets (2-1) ou 5 sets (3-2)."""
    g = sum(1 for a, b in sets if a > b)
    p = len(sets) - g
    return abs(g - p) == 1 and len(sets) in (3, 5) and max(g, p) == (len(sets) + 1) // 2


def profil(H):
    """H : ses matchs (jour, niveau, tournoi, tour, surface, adversaire, clé, gagné, score), du plus récent au plus ancien.
    → {'n', 'depuis', 'p1': [n, v], 'r1': [n, v], 'tb': [n, v], 'dec': [n, v], 'lend': [n, v], 'tout': [n, v]} (une
    ligne sous MIN absente) ; None sans match."""
    if not H:
        return None
    fin = dt.date.fromisoformat(max(x[0] for x in H))
    d0 = (fin - dt.timedelta(days=FENETRE_JOURS)).isoformat()
    M = sorted(((x[0], int(x[7]), s) for x in H if x[0] >= d0 for s in [sets_du(x[8])] if s), key=lambda t: t[0])
    if not M:
        return None
    p1, r1, tb, dec, lend = [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]
    veilles = {j for j, _, s in M if decisif(s)}
    for j, g, s in M:
        a, b = s[0]
        if a != b:
            c = p1 if a > b else r1
            c[0] += 1
            c[1] += g
        for x, y in s:
            if (x, y) in ((7, 6), (6, 7)):
                tb[0] += 1
                tb[1] += x == 7
        if decisif(s):
            dec[0] += 1
            dec[1] += g
        if (dt.date.fromisoformat(j) - dt.timedelta(days=1)).isoformat() in veilles:
            lend[0] += 1
            lend[1] += g
    out = {'n': len(M), 'depuis': M[0][0], 'tout': [len(M), sum(g for _, g, _ in M)]}
    for k, c in (('p1', p1), ('r1', r1), ('tb', tb), ('dec', dec), ('lend', lend)):
        if c[0] >= MIN:
            out[k] = c
    return out if len(out) > 3 else None
