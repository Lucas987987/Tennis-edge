#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pression.py — LE PROFIL PRESSION (05/12/2026, paquet 710, Lucas : « On va se différencier et les gens vont venir pour
ça »). Ce que presque personne ne publie, tiré de nos matchs suivis POINT PAR POINT (feuilles_points/, et
historique/feuilles_points/ pour le début de saison) et des feuilles de match (score) :

  press    points gagnés à 30-30 et à égalité SUR SON SERVICE, comparés à son service habituel (en points de %) :
           « nerfs ». Classé avec un rappel vers 0 (K_PRESS points ajoutés à l'écart nul) : 4 points d'écart sur 450
           points ne valent qu'environ 2 erreurs types, l'estimation affichée en tient compte.
  pour_set servir pour gagner le set (le jeu gagné conclut le set) : jeux tenus / joués
  rester   servir pour rester dans le set (le jeu perdu conclut le set pour l'adversaire) : tenus / joués
  debreak  jeu de retour joué juste après avoir été breaké : breaks / jeux
  apres1   matchs gagnés après avoir perdu le 1er set (score de la feuille)
  sd       sets décisifs gagnés (3e set au meilleur des 3, 5e au meilleur des 5 ; score de la feuille)
  serie    plus longue série de points gagnés d'affilée dans un match

INFORMATION DESCRIPTIVE : rien n'entre dans le % de l'algo (l'algo a ses propres facteurs « pression » et « points
importants », simulateur/facteurs.py), aucune cote, aucun pari. Tableaux principaux ATP, WTA et Challenger, matchs
terminés normalement, comme les tops (scripts/tops.py appelle ce module).
"""
import collections
import glob
import gzip
import json
import os

K_PRESS = 150              # points ajoutés à l'écart nul (rappel vers 0) pour classer les « nerfs »
MIN = {'press': 150, 'pour_set': 20, 'rester': 20, 'debreak': 30, 'apres1': 10, 'sd': 10}
MIN_TOP_PRESS = 250        # top « nerfs » : points à 30-30 et à égalité au service
COMPTEURS = ('m', 'srv_n', 'srv_w', 'press_n', 'press_w', 'pour_set_n', 'pour_set_w', 'rester_n', 'rester_w',
             'debreak_n', 'debreak_w', 'apres1_n', 'apres1_w', 'sd_n', 'sd_w', 'serie')


def charger_points(racine, annee):
    """{id du match: jeux} de l'année : feuilles_points/ puis l'archive historique/feuilles_points/."""
    out = {}
    for d in (os.path.join(racine, 'historique', 'feuilles_points'), os.path.join(racine, 'feuilles_points')):
        for p in sorted(glob.glob(os.path.join(d, f'{annee}-*.jsonl.gz'))):
            try:
                with gzip.open(p, 'rt', encoding='utf-8') as f:
                    for l in f:
                        if l.strip():
                            x = json.loads(l)
                            if x.get('jeux'):
                                out[x.get('id')] = x['jeux']
            except (OSError, ValueError, EOFError):
                continue
    return out


def _fin_set(a, b):
    return (a >= 6 and a - b >= 2) or a == 7


def analyser(jeux):
    """Compteurs du point par point pour home (0) et away (1). Le numéro de set du flux fait foi : un jeu manquant ne
    décale pas la suite (paquet 707)."""
    c = [collections.Counter(), collections.Counter()]
    jx, cur = [0, 0], None
    run, best = [None, 0], [0, 0]
    breake = [False, False]                                  # breaké au jeu précédent
    for g in sorted(jeux, key=lambda g: (g[0], g[1])):
        st, srv, seq = g[0], g[2], g[3] if len(g) > 3 else ''
        if srv not in (1, 2) or not seq:
            continue
        if cur is not None and st != cur:
            jx, breake = [0, 0], [False, False]
        cur = st
        s = 0 if srv == 1 else 1
        pts = [0 if ch == 'H' else 1 for ch in seq if ch in 'HA']
        for x in pts:
            run = [x, run[1] + 1] if run[0] == x else [x, 1]
            best[x] = max(best[x], run[1])
        if jx == [6, 6]:                                     # jeu décisif : séries seulement
            w = 0 if pts.count(0) > pts.count(1) else 1
            jx[w] += 1
            breake = [False, False]
            continue
        k = [0, 0]
        for x in pts:
            c[s]['srv_n'] += 1
            c[s]['srv_w'] += x == s
            if k[0] >= 2 and k[0] == k[1]:                   # 30-30, égalité (et 40-40 qui suivent)
                c[s]['press_n'] += 1
                c[s]['press_w'] += x == s
            k[x] += 1
        if max(k) < 4 or abs(k[0] - k[1]) < 2:
            break                                            # jeu incomplet : la suite n'est pas fiable
        w = 0 if k[0] > k[1] else 1
        if _fin_set(jx[s] + 1, jx[1 - s]):
            c[s]['pour_set_n'] += 1
            c[s]['pour_set_w'] += w == s
        if _fin_set(jx[1 - s] + 1, jx[s]):
            c[s]['rester_n'] += 1
            c[s]['rester_w'] += w == s
        r = 1 - s
        if breake[r]:
            c[r]['debreak_n'] += 1
            c[r]['debreak_w'] += w == r
        breake = [False, False]
        if w != s:
            breake[s] = True
        jx[w] += 1
        if _fin_set(jx[w], jx[1 - w]):
            jx, breake = [0, 0], [False, False]
    for i in (0, 1):
        c[i]['serie'] = best[i]
    return c


def accumuler(R, P, circuits, principal):
    """{circuit: {id du joueur: Counter}} et les noms. R : feuilles de la saison ; P : point par point."""
    J, noms = {}, {}
    for r in R:
        cir = circuits.get(r.get('categorie'))
        if not cir or not principal(r) or r.get('vainqueur') not in (1, 2):
            continue
        if str((r.get('statut') or {}).get('texte') or '').lower() not in ('ended', 'finished', 'terminé'):
            continue
        jeux = P.get(r.get('id'))
        c = analyser(jeux) if jeux else None
        a_, b_ = (r.get('score_home') or {}).get('sets') or [], (r.get('score_away') or {}).get('sets') or []
        sets = [(x, y) for x, y in zip(a_, b_) if isinstance(x, int) and isinstance(y, int) and (x or y)]
        v = r['vainqueur'] - 1
        for i, cote in enumerate(('home', 'away')):
            j = r.get(cote) or {}
            if j.get('id') is None:
                continue
            noms[j['id']] = j.get('nom') or ''
            a = J.setdefault(cir, {}).setdefault(j['id'], collections.Counter())
            if sets:
                g1 = 0 if sets[0][0] > sets[0][1] else 1
                if g1 != i:
                    a['apres1_n'] += 1
                    a['apres1_w'] += v == i
                gagnes = [sum(1 for x, y in sets if x > y), sum(1 for x, y in sets if y > x)]
                if max(gagnes) >= 2 and abs(gagnes[0] - gagnes[1]) == 1 and min(gagnes) >= 1 and len(sets) in (3, 5):
                    a['sd_n'] += 1
                    a['sd_w'] += v == i
            if c is None:
                continue
            a['m'] += 1
            for k, x in c[i].items():
                if k == 'serie':
                    a['serie'] = max(a['serie'], x)
                else:
                    a[k] += x
    return J, noms


def ecart_press(a, k=K_PRESS):
    """(écart brut, écart rappelé vers 0) en points de % : 30-30 / égalité contre son service habituel."""
    if not a.get('press_n') or not a.get('srv_n'):
        return None, None
    base = a['srv_w'] / a['srv_n']
    d = a['press_w'] - a['press_n'] * base
    return 100 * d / a['press_n'], 100 * d / (a['press_n'] + k)


def moyennes(Jc):
    """Taux de tout le circuit (référence « moyenne de tous les joueurs »)."""
    T = collections.Counter()
    for a in Jc.values():
        T.update({k: v for k, v in a.items() if k != 'serie'})
    return {k: round(100 * T[k + '_w'] / T[k + '_n'], 1) for k in ('srv', 'press', 'pour_set', 'rester', 'debreak',
                                                                    'apres1', 'sd') if T[k + '_n']}


def top_nerfs(Jc, noms, pays=None, n=15):
    """Top « nerfs » d'un circuit : écart rappelé vers 0, au moins MIN_TOP_PRESS points sous pression."""
    L = []
    for i, a in Jc.items():
        if a['press_n'] < MIN_TOP_PRESS:
            continue
        brut, val = ecart_press(a)
        L.append({'nom': noms.get(i, ''), 'pays': (pays or {}).get(i, ''), 'val': round(val, 1), 'brut': round(brut, 1),
                  'press': round(100 * a['press_w'] / a['press_n'], 1), 'srv': round(100 * a['srv_w'] / a['srv_n'], 1),
                  'n': a['press_n'], 'm': a['m']})
    L.sort(key=lambda x: (-x['val'], -x['n'], x['nom']))
    return L, L[:n]


def par_joueur(J, noms, cle):
    """{clé du nom: {'c': circuit principal, compteurs additionnés…}} — pour les pages (tous circuits additionnés).
    Un nom porté par deux joueurs d'un même circuit est écarté."""
    out, doublons = {}, set()
    for c, Jc in J.items():
        vus = collections.Counter(cle(noms.get(i, '')) for i in Jc)
        doublons |= {k for k, n in vus.items() if n > 1}
        for i, a in Jc.items():
            k = cle(noms.get(i, ''))
            if not k:
                continue
            x = out.setdefault(k, {'par': collections.Counter(), 'c': collections.Counter()})
            x['c'][c] += a['m'] + a['apres1_n']
            for kk, v in a.items():
                x['par'][kk] = max(x['par'][kk], v) if kk == 'serie' else x['par'][kk] + v
    res = {}
    for k, x in out.items():
        if k in doublons or not x['par']:
            continue
        res[k] = dict({kk: x['par'][kk] for kk in COMPTEURS if x['par'][kk]}, c=x['c'].most_common(1)[0][0])
    return res
