#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
outils_tennis.py — paquets 1234 et 1236 (31/12/2026, Lucas : « TennisStack, +1 000 souscriptions gratuites en 15 jours…
qu'est-ce que l'on loupe ? » ; « un bouton qui fait le récap rapide de la fiche du joueur »).

Des outils GRATUITS, sans compte, qui servent tous les jours (comme TennisStack) — des faits, jamais un pronostic :
  • classements_officiels(racine) : la dernière photo des classements ATP et WTA (feuilles/classements/AAAA-MM-JJ.json,
    prise chaque jour par scripts/classements_tennisapi.py) ;
  • calendrier(a_venir, jour) : les tournois des prochains jours (ceux dont des matchs sont au programme du site), triés par
    date, avec circuit, dates, nombre de matchs ;
  • saison(H, annee, rangs) : le bilan d'une saison d'un joueur (pour le récap et la carte « Saison » à partager) :
    victoires-défaites, salle / extérieur, après avoir gagné / perdu le 1er set, sets décisifs, contre les tranches du
    classement ACTUEL de l'adversaire, titres ;
  • recap(nom, H, adn, rangs, prochain, L) : 4 à 5 phrases simples pour le bouton « Récap en 30 secondes ».
Aucune cote, aucun % de l'algo (le % d'un match à venir demande un compte gratuit : le récap renvoie vers la fiche).
Une ligne d'historique H : (jour, niveau A|C|I, tournoi, tour, surface d|i|t|g|c, adversaire, clé adversaire, gagné 0|1,
score vu par lui), du plus récent au plus ancien (scripts/joueurs_tous.py).
"""
import glob
import json
import os
import re

EQUIPES = re.compile(r'united cup|davis|billie jean|laver|hopman|atp cup', re.I)
TRANCHES = ((1, 10), (11, 50), (51, 100), (101, 10 ** 6))


def classements_officiels(racine):
    """→ {'jour': 'AAAA-MM-JJ', 'ATP': [(rang, nom, points)], 'WTA': [...]} de la dernière photo, ou None."""
    F = sorted(glob.glob(os.path.join(racine, 'feuilles', 'classements', '20??-??-??.json')))
    for f in reversed(F):
        try:
            d = json.load(open(f, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        out = {'jour': os.path.basename(f)[:10]}
        for c in ('ATP', 'WTA'):
            L = [(int(v[0]), str(v[2]), int(v[1] or 0)) for v in (d.get(c) or {}).values()
                 if isinstance(v, (list, tuple)) and len(v) >= 3 and str(v[0]).isdigit()]
            out[c] = sorted(L)
        if out['ATP'] or out['WTA']:
            return out
    return None


def rangs_de(C, cle):
    """{clé du nom: rang} des deux classements (cle = fonction nom → clé, celle des pages joueurs)."""
    R = {}
    for c in ('ATP', 'WTA'):
        for r, n, _ in (C or {}).get(c) or []:
            k = cle(n)
            if k and k not in R:
                R[k] = r
    return R


def calendrier(a_venir, jour, jours=10):
    """Les tournois des matchs au programme, du jour à jour + `jours` : [{'tournoi', 'circuit', 'du', 'au', 'n'}]."""
    import datetime as dt
    fin = (dt.date.fromisoformat(str(jour)[:10]) + dt.timedelta(days=jours)).isoformat()
    T = {}
    for m in a_venir or []:
        d = str(m.get('debut') or '')[:10]
        if not d or d < str(jour)[:10] or d > fin:
            continue
        t = T.setdefault((m.get('tournoi') or '?', m.get('circuit') or ''), {'tournoi': m.get('tournoi') or '?',
                                                                            'circuit': m.get('circuit') or '', 'du': d, 'au': d, 'n': 0})
        t['du'], t['au'], t['n'] = min(t['du'], d), max(t['au'], d), t['n'] + 1
    return sorted(T.values(), key=lambda t: (t['du'], {'ATP': 0, 'WTA': 1, 'CH': 2}.get(t['circuit'], 3), t['tournoi']))


def _sets(score):
    """« 6-4 3-6 7-6(5) » → [(6, 4), (3, 6), (7, 6)] (sets complets lisibles seulement)."""
    out = []
    for s in str(score or '').split():
        m = re.match(r'^(\d+)-(\d+)', s)
        if m:
            out.append((int(m.group(1)), int(m.group(2))))
    return out


def saison(H, annee, rangs=None):
    """Le bilan d'une saison (lignes d'historique H de l'année `annee`, simples, hors compétitions par équipes)."""
    L = [x for x in H or [] if str(x[0]).startswith(str(annee)) and not EQUIPES.search(str(x[2] or ''))]
    vd = lambda X: [sum(1 for x in X if x[7]), sum(1 for x in X if not x[7])]  # noqa: E731
    s1g, s1p, dec = [], [], []
    for x in L:
        S = _sets(x[8])
        if not S or 'ab' in str(x[8]).lower():
            continue
        (s1g if S[0][0] > S[0][1] else s1p).append(x)
        if len(S) >= 3 and (len(S) in (3, 5)) and sum(1 for a, b in S if a > b) == sum(1 for a, b in S if b > a) + (1 if x[7] else -1):
            dec.append(x)
    rangs = rangs or {}
    tr = {}
    for lo, hi in TRANCHES:
        X = [x for x in L if lo <= rangs.get(x[6], 10 ** 7) <= hi]
        tr[f'{lo}-{hi}' if hi < 10 ** 6 else f'{lo}+'] = vd(X)
    v, d = vd(L)
    return {'annee': str(annee), 'v': v, 'd': d, 'pct': round(100 * v / (v + d)) if v + d else None,
            'salle': vd([x for x in L if x[4] == 'i']), 'exterieur': vd([x for x in L if x[4] in ('d', 't', 'g')]),
            'apres_set1_gagne': vd(s1g), 'apres_set1_perdu': vd(s1p), 'sets_decisifs': vd(dec), 'contre': tr,
            'titres': sum(1 for x in L if x[7] and x[3] == 'F'),
            'tournois_gagnes': [x[2] for x in L if x[7] and x[3] == 'F']}


TXT = {
    'fr': {'forme': '{nom} reste sur {v} victoire{sv} en {n} matchs.', 'serie_v': ' Il est sur une série de {k} victoires.',
           'serie_d': ' Il reste sur {k} défaites de suite.', 'saison': 'Saison {a} : {v} victoire{sv} pour {d} défaite{sd} ({p} %){t}.',
           'titres': ', {k} titre{s} ({l})', 'arme': 'Son arme : {x}.', 'coince': 'Là où ça coince : {x}.',
           'surf': 'Sa meilleure surface sur 12 mois : {s} ({v}–{d}).', 'set1': 'Quand il perd le 1er set, il gagne quand même {v} fois sur {n}.',
           'prochain': 'Prochain match : contre {adv} ({tournoi}). Le % de l’algo est sur la fiche du match.',
           'surfaces': {'d': 'dur', 'i': 'dur en salle', 't': 'terre battue', 'g': 'gazon', 'c': 'moquette'}},
    'en': {'forme': '{nom} has won {v} of his last {n} matches.', 'serie_v': ' He is on a {k}-match winning streak.',
           'serie_d': ' He has lost his last {k} matches.', 'saison': '{a} season: {v} win{sv}, {d} loss{sd} ({p}%){t}.',
           'titres': ', {k} title{s} ({l})', 'arme': 'His weapon: {x}.', 'coince': 'Where it gets tough: {x}.',
           'surf': 'Best surface over 12 months: {s} ({v}–{d}).', 'set1': 'After losing the first set, he still wins {v} times out of {n}.',
           'prochain': 'Next match: against {adv} ({tournoi}). The algo’s % is on the match page.',
           'surfaces': {'d': 'hard', 'i': 'indoor hard', 't': 'clay', 'g': 'grass', 'c': 'carpet'}},
}


def recap(nom, H, adn=None, prochain=None, L='fr', annee=None):
    """4 à 5 phrases pour le bouton « Récap en 30 secondes » (rien si l'historique est vide)."""
    T = TXT[L]
    H = [x for x in H or [] if not EQUIPES.search(str(x[2] or ''))]
    if not H:
        return []
    out = []
    der = H[:10]
    v = sum(1 for x in der if x[7])
    p = T['forme'].format(nom=nom, v=v, sv='s' if v > 1 and L == 'fr' else '', n=len(der))
    k, g = 0, bool(H[0][7])
    for x in H:
        if bool(x[7]) != g:
            break
        k += 1
    if k >= 3:
        p += (T['serie_v'] if g else T['serie_d']).format(k=k)
    out.append(p)
    a = str(annee or H[0][0][:4])
    S = saison(H, a)
    if S['v'] + S['d'] >= 5:
        t = ''
        if S['titres']:
            t = T['titres'].format(k=S['titres'], s='s' if S['titres'] > 1 else '', l=', '.join(S['tournois_gagnes'][:3]))
        out.append(T['saison'].format(a=a, v=S['v'], sv='s' if S['v'] > 1 and L == 'fr' else ('s' if S['v'] != 1 and L == 'en' else ''),
                                      d=S['d'], sd=('s' if S['d'] > 1 else '') if L == 'fr' else ('es' if S['d'] != 1 else ''), p=S['pct'], t=t))
    A = adn or {}
    if A.get('armes'):
        out.append(T['arme'].format(x=_ligne_adn(A['armes'][0])))
    if A.get('coince'):
        out.append(T['coince'].format(x=_ligne_adn(A['coince'][0])))
    if len(out) < 4:
        import datetime as dt
        lim = (dt.date.fromisoformat(H[0][0][:10]) - dt.timedelta(days=365)).isoformat()
        su = {}
        for x in H:
            if x[0] >= lim and x[4] in T['surfaces']:
                su.setdefault(x[4], [0, 0])[0 if x[7] else 1] += 1
        su = {s: b for s, b in su.items() if sum(b) >= 8}
        if len(su) >= 2:
            s, b = max(su.items(), key=lambda kv: kv[1][0] / sum(kv[1]))
            out.append(T['surf'].format(s=T['surfaces'][s], v=b[0], d=b[1]))
    if len(out) < 4:
        s1 = saison(H, a)['apres_set1_perdu']
        if sum(s1) >= 5:
            out.append(T['set1'].format(v=s1[0], n=sum(s1)))
    if prochain:
        out.append(T['prochain'].format(adv=prochain.get('adv', '?'), tournoi=prochain.get('tournoi', '')))
    return out[:5]


def _ligne_adn(r):
    """Une ligne de l'ADN (adn_joueur.donnees : [titre, détail, note]) → « titre — détail »."""
    if isinstance(r, (list, tuple)) and r:
        return f'{r[0]} — {r[1]}' if len(r) > 1 and r[1] not in (None, '') else str(r[0])
    return str(r)
