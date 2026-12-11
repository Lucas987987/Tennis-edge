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
  - 885 (Lucas : « 2-5 ») : contre les gauchers et contre les droitiers — ses matchs contre un adversaire dont la main
    est connue (archive Sackmann : R / L), gagnés.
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


def profil(H, mains=None):
    """H : ses matchs (jour, niveau, tournoi, tour, surface, adversaire, clé, gagné, score), du plus récent au plus ancien.
    → {'n', 'depuis', 'p1': [n, v], 'r1': [n, v], 'tb': [n, v], 'dec': [n, v], 'lend': [n, v], 'g': [n, v] (contre les
    gauchers), 'd': [n, v] (contre les droitiers), 'tout': [n, v]} (une ligne sous MIN absente) ; None sans match.
    mains : {clé de l'adversaire: 'R' | 'L'} (885)."""
    if not H:
        return None
    fin = dt.date.fromisoformat(max(x[0] for x in H))
    d0 = (fin - dt.timedelta(days=FENETRE_JOURS)).isoformat()
    M = sorted(((x[0], int(x[7]), s, (mains or {}).get(x[6])) for x in H if x[0] >= d0 for s in [sets_du(x[8])] if s), key=lambda t: t[0])
    if not M:
        return None
    p1, r1, tb, dec, lend, cg, cd = [0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]
    veilles = {j for j, _, s, _ in M if decisif(s)}
    for j, g, s, ma in M:
        if ma in ('L', 'R'):                                # 885 : contre un gaucher, contre un droitier
            c = cg if ma == 'L' else cd
            c[0] += 1
            c[1] += g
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
    out = {'n': len(M), 'depuis': M[0][0], 'tout': [len(M), sum(g for _, g, _, _ in M)]}
    for k, c in (('p1', p1), ('r1', r1), ('tb', tb), ('dec', dec), ('lend', lend), ('g', cg), ('d', cd)):
        if c[0] >= MIN:
            out[k] = c
    return out if len(out) > 3 else None


# 886 (Lucas : « 1-4-5 », la page de l'Open d'Australie) — SON GRAND CHELEM EN CHIFFRES, des résultats seulement :
#   · en Grand Chelem (tableau final, qualifications exclues), sur les 24 derniers mois : victoires et défaites ;
#   · le set décisif en Grand Chelem (3e set chez les femmes, 5e chez les hommes), 24 derniers mois ;
#   · dans UN tournoi (l'Open d'Australie pour la page de Melbourne), tous ses matchs connus (depuis 2018) : victoires,
#     défaites et meilleur résultat (le tour de son dernier match de l'édition ; « W » s'il a gagné la finale).
RANG = {'R128': 2, 'R64': 3, 'R32': 4, 'R16': 5, 'QF': 6, 'SF': 7, 'F': 8, 'W': 9}


def profil_gc(H, tournoi='australianopen'):
    """tournoi : un nom normalisé ou un tuple de noms (Roland-Garros : « frenchopen » et « rolandgarros »). → {'gc': [n, v], 'dec': [n, v], 't': [n, v], 'best': code, 'best_an': année} (clés absentes sans match)."""
    import bilan_cotes as BCM
    if not H:
        return {}
    fin = dt.date.fromisoformat(max(x[0] for x in H))
    d0 = (fin - dt.timedelta(days=FENETRE_JOURS)).isoformat()
    gc, dec, t = [0, 0], [0, 0], [0, 0]
    editions = {}
    for x in H:
        if not BCM.est_gc(x[2], x[3]) or re.search(r'(?i)ab\.|ret|w/o', str(x[8] or '')):
            continue
        g = int(x[7])
        if x[0] >= d0:
            gc[0] += 1
            gc[1] += g
            s = sets_du(x[8])
            if s and decisif(s):
                dec[0] += 1
                dec[1] += g
        if BCM._norm(x[2]) in ((tournoi,) if isinstance(tournoi, str) else tuple(tournoi)):
            t[0] += 1
            t[1] += g
            r = 'W' if x[3] == 'F' and g else x[3]
            if r in RANG:
                an = x[0][:4]
                editions[an] = max(editions.get(an, r), r, key=lambda c: RANG[c])
    out = {}
    if gc[0]:
        out['gc'] = gc
    if dec[0]:
        out['dec'] = dec
    if t[0]:
        out['t'] = t
    if editions:
        an, r = max(editions.items(), key=lambda kv: (RANG[kv[1]], kv[0]))
        out['best'], out['best_an'] = r, an
    return out


# 887 (Lucas : « 3-4 ») : les quatre Grands Chelems, pour la fiche d'un match de Grand Chelem dans l'appli
CHELEMS = {'ao': ('australianopen',), 'rg': ('frenchopen', 'rolandgarros'), 'wb': ('wimbledon',), 'uo': ('usopen',)}


def profil_chelems(H):
    """→ {'gc': [n, v], 'dec': [n, v], 'ao' | 'rg' | 'wb' | 'uo': [n, v, meilleur, année]} (vide sans Grand Chelem)."""
    out = {}
    for c, noms in CHELEMS.items():
        x = profil_gc(H, noms)
        for k in ('gc', 'dec'):
            if k in x:
                out[k] = x[k]
        if 't' in x:
            out[c] = x['t'] + [x.get('best', ''), x.get('best_an', '')]
    return out
