#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
simulateur/video_tableau.py — paquet 855 (10/12/2026, Lucas : « le tableau simulé de l'Open d'Australie en vidéo »).

Vidéo verticale 1080×1920 (~27 s, son) du TABLEAU SIMULÉ d'un tournoi (simulateur/tableau_tournoi.py : Open
d'Australie, Grands Chelems, 1000), un circuit à la fois (ATP ou WTA) :
  1. l'affiche (tournoi, circuit, « 128 joueurs, chaque match possible calculé ») ;
  2. les 8 quarts de finale les plus probables (dans chaque huitième du tableau, le joueur qui a le plus de chances
     d'atteindre les quarts) ;
  3. le tableau se remplit : demi-finales, finale, vainqueur (à chaque rencontre, celui des deux qui a le plus de
     chances d'atteindre le tour suivant) ;
  4. le favori de l'algo et le TOP 3 des chances de titre — les seuls chiffres montrés : ce sont ceux de la version
     publique (tableau_*_libre.json). Les chances de chaque joueur à chaque tour restent réservées à Plus.

RÈGLE : rien n'est recalculé ici, tout vient du fichier complet du tableau (au coffre : site/algo/<fichier>.json) ; une
vidéo n'est faite que si le circuit est calculé (statut « pret » ou « partiel ») ; aucun mot interdit (même garde-fou
que les vidéos basket) ; l'adresse du site à la fin. --demo : un tableau inventé, marqué « DÉMO » sur chaque image
(pour voir la vidéo avant que le vrai tableau ne sorte) — jamais à publier.

Usage : python simulateur/video_tableau.py [--tournoi ao-2027] [--circuit ATP|WTA] [--lang fr|en] [--source fichier.json]
                                           [--coffre] [--demo] [--sortie videos] [--apercu 2,10,20]
Sortie : <sortie>/tableau_<tournoi>_<circuit>_<lang>.mp4
"""
import argparse
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import tableau_tournoi as TT  # noqa: E402
import video_basket as VB  # noqa: E402

TXT = {
    'fr': {'titre': "LE TABLEAU SIMULÉ PAR L'ALGO", 'circuit': {'ATP': 'SIMPLE MESSIEURS · ATP', 'WTA': 'SIMPLE DAMES · WTA'},
           'sous': '{n} joueurs · chaque match possible calculé', 'qf': 'LES QUARTS DE FINALE LES PLUS PROBABLES',
           'qf_sous': 'dans chaque huitième du tableau', 'tours': ['QUARTS', 'DEMIES', 'FINALE'], 'vainqueur': 'VAINQUEUR',
           'favori': "LE FAVORI DE L'ALGO", 'chances': 'de chances de gagner le tournoi', 'top': 'LE TOP 3 DES CHANCES DE TITRE',
           'fin': 'Le tableau complet, tour par tour', 'plus': 'Les chances de chaque joueur à chaque tour : Plus', 'demo': 'DÉMO'},
    'en': {'titre': 'THE DRAW SIMULATED BY THE ALGO', 'circuit': {'ATP': "MEN'S SINGLES · ATP", 'WTA': "WOMEN'S SINGLES · WTA"},
           'sous': '{n} players · every possible match computed', 'qf': 'THE MOST LIKELY QUARTER-FINALS',
           'qf_sous': 'in each eighth of the draw', 'tours': ['QUARTERS', 'SEMIS', 'FINAL'], 'vainqueur': 'WINNER',
           'favori': "THE ALGO'S FAVOURITE", 'chances': 'chance of winning the tournament', 'top': 'TOP 3 TITLE CHANCES',
           'fin': 'The full draw, round by round', 'plus': "Every player's chances in every round: Plus", 'demo': 'DEMO'},
}


def tournoi_conf(cle):
    t = next((x for x in TT.TOURNOIS if x['cle'] == cle), None)
    if t is None:
        raise SystemExit(f'tournoi inconnu : {cle}')
    return t


def chemin_probable(bloc):
    """Les 8 quarts (le plus probable de chaque huitième), puis les vainqueurs de chaque rencontre jusqu'au titre."""
    J = [j for j in bloc.get('joueurs') or [] if isinstance(j.get('i'), int) and j.get('p')]
    if len(J) < 8:
        return None
    N = TT.places(bloc.get('taille') or 128)
    R = len(J[0]['p'])                                            # p[-1] titre, p[-2] finale, p[-3] demies, p[-4] quarts
    huit = N // 8
    qf = []
    for k in range(8):
        S = [j for j in J if j['i'] // huit == k]
        if not S:
            return None
        qf.append(max(S, key=lambda j: (j['p'][R - 4], j['p'][-1], j['n'])))
    tours = [qf]
    for niveau in (3, 2, 1):                                      # p[R-3] demies, p[R-2] finale, p[R-1] titre
        prec = tours[-1]
        tours.append([max(prec[2 * m], prec[2 * m + 1], key=lambda j: (j['p'][R - niveau], j['p'][-1])) for m in range(len(prec) // 2)])
    return tours                                                  # [8 quarts, 4 demies, 2 finalistes, [vainqueur]]


def scenario(doc, circuit, lang='fr', demo=False):
    T = TXT[lang]
    bloc = (doc.get('circuits') or {}).get(circuit) or {}
    if bloc.get('statut') not in ('pret', 'partiel'):
        return None
    ch = chemin_probable(bloc)
    if not ch:
        return None
    J = bloc['joueurs']
    top = sorted(J, key=lambda j: -j['p'][-1])[:3]
    nom = (doc.get('nom') or {}).get(lang) or doc.get('tournoi') or ''

    def j_(x):
        return {'n': x['n'], 't': x.get('t')}
    S = {'mode': 'tableau', 'id': f"{doc.get('tournoi', 'tableau')}_{circuit}", 'lang': lang, 'demo': bool(demo),
         'tournoi': nom.upper(), 'circuit': T['circuit'].get(circuit, circuit), 'n': len([j for j in J]),
         'tours': [[j_(x) for x in t] for t in ch], 'favori': {**j_(ch[3][0]), 'titre': round(ch[3][0]['p'][-1])},
         'top': [{**j_(x), 'titre': round(x['p'][-1], 1)} for x in top], 'txt': T}
    t, parts = 0.0, []
    for nom_, d in (('intro', 3.6), ('quarts', 5.4), ('tableau', 9.0), ('favori', 5.0), ('fin', 3.4)):
        parts.append([nom_, round(t, 3), round(t + d, 3)])
        t += d
    S['parts'], S['duree'] = parts, round(t, 3)
    for x in textes(S):
        if VB.MOTS_INTERDITS.search(x):
            raise ValueError(f'mot interdit dans un texte de la vidéo : {x!r}')
    return S


def textes(S):
    L = [S['tournoi'], S['circuit']] + [v if isinstance(v, str) else ' '.join(v) if isinstance(v, list) else ' '.join(v.values())
                                        for v in S['txt'].values()]
    L += [x['n'] for t in S['tours'] for x in t] + [x['n'] for x in S['top']]
    return L


def bande_son(S):
    """Fond de stade, un souffle à chaque partie, une note à chaque joueur qui avance, la clameur pour le vainqueur."""
    B = VB.Sons(S['duree'], VB.graine(S['id']) + 7)
    import numpy as np
    tt = np.arange(B.n) / VB.SR
    B.fond(0.25 + 0.07 * np.sin(2 * np.pi * 0.25 * tt))
    B.poser(0.2, B.souffle(0.5), 0.7)
    B.poser(0.6, B.coup(), 1.0)
    P = {n: (a, b) for n, a, b in S['parts']}
    for k in range(8):
        B.poser(P['quarts'][0] + 0.6 + 0.35 * k, B.tic(), 0.5)
    t0 = P['tableau'][0]
    for k, t in enumerate(temps_tableau()):
        B.poser(t0 + t, B.ding() * (0.7 if k < 6 else 1.0), 0.45)
    B.poser(t0 + temps_tableau()[-1] + 0.05, B.clameur(2.5, 1.6), 0.8)
    B.poser(P['favori'][0], B.souffle(0.4), 0.6)
    B.poser(P['fin'][0], B.souffle(0.4), 0.5)
    return B.fini()


def temps_tableau():
    """Instants (dans la partie « tableau ») où un joueur avance : 4 demi-finalistes, 2 finalistes, le vainqueur."""
    return [0.9, 1.45, 2.0, 2.55, 3.6, 4.4, 5.6]                  # les mêmes que TEMPS dans video_tableau.html


def doc_demo(circuit='ATP'):
    """Un tableau inventé de 128 places (forces décroissantes, têtes de série placées comme un vrai tableau), calculé
    exactement par tableau_tournoi.calculer : pour voir la vidéo avant le vrai tableau."""
    noms = [f'Joueur {k + 1}' if circuit == 'ATP' else f'Joueuse {k + 1}' for k in range(128)]
    ordre = [0, 127, 64, 63, 32, 95, 96, 31, 16, 111, 80, 47, 48, 79, 112, 15]     # têtes 1 à 16, places classiques
    place = {}
    for k, i in enumerate(ordre):
        place[i] = k
    autres = iter(range(16, 128))
    force = [0.0] * 128
    for i in range(128):
        k = place[i] if i in place else next(autres)
        force[i] = 3.2 * math.exp(-k / 9) + (0.15 if k < 32 else 0)
        noms[i] = (f'Joueur {k + 1}' if circuit == 'ATP' else f'Joueuse {k + 1}')
    P = TT.calculer(128, lambda a, b: 1 / (1 + math.exp(-(force[a] - force[b]))))
    J = [{'n': noms[i], 't': (place[i] + 1) if i in place else None, 'p': [round(100 * P[i][r], 1) for r in range(1, 8)], 'e': False, 'i': i}
         for i in range(128)]
    return {'tournoi': 'ao-2027', 'nom': {'fr': "Open d'Australie 2027", 'en': 'Australian Open 2027'},
            'circuits': {circuit: {'statut': 'pret', 'taille': 128, 'joueurs': J}}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tournoi', default='ao-2027')
    ap.add_argument('--circuit', default='ATP', choices=['ATP', 'WTA'])
    ap.add_argument('--lang', default='fr', choices=['fr', 'en'])
    ap.add_argument('--source', default='')
    ap.add_argument('--coffre', action='store_true')
    ap.add_argument('--demo', action='store_true')
    ap.add_argument('--sortie', default='videos')
    ap.add_argument('--apercu', default='')
    ap.add_argument('--sans-son', action='store_true')
    a = ap.parse_args(argv)
    if a.demo:
        doc = doc_demo(a.circuit)
    elif a.coffre:
        sys.path.insert(0, os.path.join(RACINE, 'scripts'))
        import r2_io
        cf = r2_io.client(quiet=True)
        if cf is None:
            raise SystemExit('coffre R2 indisponible')
        doc = json.loads(cf.get(f"site/algo/{tournoi_conf(a.tournoi)['fichier']}.json") or b'{}')
    else:
        with open(a.source or os.path.join(RACINE, 'site', 'algo', tournoi_conf(a.tournoi)['fichier'] + '.json'), encoding='utf-8') as f:
            doc = json.load(f)
    S = scenario(doc, a.circuit, a.lang, demo=a.demo)
    if not S:
        print(f'{a.tournoi} {a.circuit} : tableau pas encore calculé, pas de vidéo.')
        return 0
    print(f"Tableau : {S['tournoi']} · {a.circuit} · favori {S['favori']['n']} · {S['duree']:.1f} s")
    f = VB.rendre(S, a.sortie, [float(x) for x in a.apercu.split(',') if x.strip()] or None, son=not a.sans_son,
                  page='simulateur/video_tableau.html', son_fn=bande_son, nom=f"tableau_{S['id']}_{a.lang}")
    if f:
        print('Vidéo :', f, f'{os.path.getsize(f) / 1e6:.1f} Mo')
    return 0


if __name__ == '__main__':
    sys.exit(main())
