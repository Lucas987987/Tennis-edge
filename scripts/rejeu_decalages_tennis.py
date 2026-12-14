#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rejeu_decalages_tennis.py — paquet 982 (14/12/2026). LES DÉCALAGES DU TENNIS TIENNENT-ILS ? Rejeu historique.

La demande (Lucas, 14/12/2026, « oui fais-le ») : après le rejeu du foot (paquet 977 : 2 074 décalages signalés sur
2023-2026, l'écart ne se retrouve pas ensuite ; rubrique retirée du site, paquet 981), le même contrôle pour les
décalages du jour du TENNIS (scripts/decalages.py, paquet 898), en ligne depuis le 12/12/2026.

RÈGLE ÉCRITE AVANT TOUT CALCUL (elle ne change plus)
  - Données : historique/tennis_data.csv.gz (tennis-data.co.uk, ATP et WTA, circuit principal, depuis 2010, cote de
    clôture de la référence des deux joueurs). % annoncé d'un joueur = (1/c) / (1/c + 1/c_adv) (marge retirée).
  - Situations rejouées : celles du VAINQUEUR du tennis, avec les mêmes définitions que bilan_cotes.py / decalages.py :
      tr  sa tranche de cote (bilan_cotes.TRANCHES) : ses matchs passés dans la même tranche ;
      sf  favori (p ≥ 50 %) / outsider sur la surface du match (dur, terre, gazon) ;
      gc  favori / outsider en Grand Chelem (bilan_cotes.est_gc), seulement pour un match de Grand Chelem.
    Les situations de sets et de jeux (2-0, 0-2, 3 sets, jeux, handicap, 1er set) ne sont PAS rejouées : leurs prix
    ne sont relevés que depuis juin 2026 (bilan_derives), trop peu pour un rejeu.
  - Historique d'un joueur : TOUS ses matchs de la source depuis 2010, strictement avant le jour du match (comme le
    bilan affiché, qui couvre toute la carrière). Case : n matchs, v victoires, a = % annoncé moyen.
  - Décalage (comme en direct) : n ≥ 30 et |z| ≥ 2, z = (v − n·a) / √(n·a·(1 − a)) ; au plus 2 par joueur et par
    match, les plus nets. Sens « plus souvent » si z > 0, « moins souvent » sinon.
  - Jugement : l'issue du match (le joueur gagne) contre son % annoncé de clôture de CE match. Par sens, par situation,
    par sens × situation, par circuit, par année : n, % annoncé moyen, % réel, écart en points, z de l'écart
    (z = (gagnés − Σ p) / √Σ p(1 − p)).
  - Période jugée : du 1er janvier 2015 (cinq ans d'historique avant) à la fin des données. Verdict lu sur le z dans
    le sens signalé (z « plus souvent » tel quel, z « moins souvent » inversé) : « tient » si n ≥ 30 et z ≥ 2 ;
    « inverse » si z ≤ −2 ; « pas d'écart net » sinon ; « peu de cas » sous 30.
  - Réserve écrite d'avance : un même match peut compter deux fois (les deux joueurs) et plusieurs situations d'un même
    joueur se recouvrent : le z est un peu optimiste. Aucun prix, aucun nom dans la sortie : seulement des agrégats.

    python scripts/rejeu_decalages_tennis.py      # écrit simulateur/rejeu_decalages_tennis.json et l'imprime
"""
import collections
import csv
import datetime as dt
import gzip
import io
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bilan_cotes as BCM  # noqa: E402

PAQUET = 982
SOURCE = os.path.join(ICI, '..', 'historique', 'tennis_data.csv.gz')
SORTIE = os.path.join(ICI, '..', 'simulateur', 'rejeu_decalages_tennis.json')
DEBUT_JUGEMENT = '2015-01-01'
MIN_N, MIN_Z, PAR_JOUEUR = 30, 2.0, 2
SURF = ('Hard', 'Clay', 'Grass')
NOMS = {'tr': 'Selon sa tranche de cote', 'sf': 'Favori ou outsider, sur la surface', 'gc': 'Favori ou outsider, en Grand Chelem'}


def lire(chemin=SOURCE):
    """[(date, circuit, vainqueur, perdant, cote V, cote P, tournoi, surface)] triés par date, cotes lisibles seulement."""
    out = []
    with gzip.open(chemin, 'rt', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            try:
                cw, cl = float(r['psw']), float(r['psl'])
            except (TypeError, ValueError):
                continue
            if cw <= 1 or cl <= 1 or not r.get('vainqueur') or not r.get('perdant'):
                continue
            out.append((r['date'], r.get('circuit') or '', r['vainqueur'], r['perdant'], cw, cl, r.get('tournoi') or '',
                        r.get('surface') or ''))
    out.sort(key=lambda x: x[0])
    return out


def z_cas(n, v, a):
    a = min(max(a, 0.01), 0.99)
    return (v - n * a) / math.sqrt(n * a * (1 - a))


class Agr:
    def __init__(self):
        self.n = self.v = 0
        self.sp = self.var = 0.0

    def ajoute(self, gagne, p):
        self.n += 1
        self.v += gagne
        self.sp += p
        self.var += p * (1 - p)

    def vue(self, sens=None):
        if not self.n:
            return {'n': 0}
        z = (self.v - self.sp) / math.sqrt(self.var) if self.var > 0 else 0.0
        zs = z if sens != '-' else -z
        verdict = 'peu' if self.n < MIN_N else 'tient' if zs >= MIN_Z else 'inverse' if zs <= -MIN_Z else 'pas_net'
        return {'n': self.n, 'ann': round(100 * self.sp / self.n, 1), 'reel': round(100 * self.v / self.n, 1),
                'pts': round(100 * (self.v - self.sp) / self.n, 1), 'z': round(z, 2), 'verdict': verdict if sens else None}


def rejouer(M, debut=DEBUT_JUGEMENT):
    """Le rejeu (voir la règle). M : lire()."""
    hist = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0.0]))   # joueur → case → [n, v, Σa]
    A = collections.defaultdict(Agr)
    matchs_juges = 0
    i = 0
    while i < len(M):
        jour = M[i][0]
        j = i
        while j < len(M) and M[j][0] == jour:
            j += 1
        bloc = M[i:j]
        if jour >= debut:                                     # signaler et juger avec l'historique d'AVANT ce jour
            for d, circ, w, l, cw, cl, tournoi, surf in bloc:
                pw = (1 / cw) / (1 / cw + 1 / cl)
                matchs_juges += 1
                for joueur, p, c, gagne in ((w, pw, cw, 1), (l, 1 - pw, cl, 0)):
                    H = hist.get(joueur)
                    if not H:
                        continue
                    role = 'favori' if p >= 0.5 else 'outsider'
                    cases = [('tr', ('tr', BCM.tranche(c)))]
                    if surf in SURF:
                        cases.append(('sf', ('sf', role, surf)))
                    if BCM.est_gc(tournoi):
                        cases.append(('gc', ('gc', role)))
                    P = []
                    for t, k in cases:
                        n, v, sa = H.get(k, (0, 0, 0.0))
                        if n < MIN_N:
                            continue
                        z = z_cas(n, v, sa / n)
                        if abs(z) >= MIN_Z:
                            P.append((abs(z), t, '+' if z > 0 else '-'))
                    P.sort(reverse=True)
                    for _, t, s in P[:PAR_JOUEUR]:
                        for cle_ in (('sens', s), ('type', t, s), ('circuit', circ, s), ('annee', d[:4], s)):
                            A[cle_].ajoute(gagne, p)
        for d, circ, w, l, cw, cl, tournoi, surf in bloc:          # puis le jour entre dans l'historique
            pw = (1 / cw) / (1 / cw + 1 / cl)
            for joueur, p, c, gagne in ((w, pw, cw, 1), (l, 1 - pw, cl, 0)):
                role = 'favori' if p >= 0.5 else 'outsider'
                ks = [('tr', BCM.tranche(c))]
                if surf in SURF:
                    ks.append(('sf', role, surf))
                if BCM.est_gc(tournoi):
                    ks.append(('gc', role))
                for k in ks:
                    x = hist[joueur][k]
                    x[0] += 1
                    x[1] += gagne
                    x[2] += p
        i = j
    sens = [('+', 'plus souvent'), ('-', 'moins souvent')]
    return {
        'paquet': PAQUET, 'source': 'tennis-data (ATP, WTA, circuit principal)', 'juge_depuis': debut,
        'jusqua': M[-1][0] if M else None, 'matchs': matchs_juges,
        'decalages': sum(A[('sens', s)].n for s, _ in sens),
        'sens': {s: {'lib': lib, **A[('sens', s)].vue(s)} for s, lib in sens},
        'situations': [{'type': t, 'sens': s, 'lib': f'{NOMS[t]} · {lib}', **A[('type', t, s)].vue(s)} for t in NOMS for s, lib in sens],
        'circuits': [{'circuit': c, 'sens': s, **A[('circuit', c, s)].vue(s)} for c in ('ATP', 'WTA') for s, _ in sens],
        'annees': [{'annee': a, 'sens': s, **A[('annee', a, s)].vue(s)} for a in sorted({k[1] for k in A if k[0] == 'annee'}) for s, _ in sens],
        'note': "Un match peut compter pour ses deux joueurs et plusieurs situations se recouvrent : z un peu optimiste.",
    }


def imprimer(R):
    V = {'tient': 'TIENT', 'inverse': 'INVERSE', 'pas_net': "pas d'écart net", 'peu': 'peu de cas', None: ''}
    def l(titre, x):
        if not x.get('n'):
            return f'  {titre:<58} n=0'
        return (f"  {titre:<58} n={x['n']:>6}  annoncé {x['ann']:5.1f} %  réel {x['reel']:5.1f} %  "
                f"({x['pts']:+.1f} pts, z={x['z']:+.2f})  {V[x.get('verdict')]}")
    print(f"Rejeu historique des décalages du tennis (paquet {PAQUET}) — {R['source']}, jugé du {R['juge_depuis']} "
          f"au {R['jusqua']}")
    print(f"{R['matchs']} matchs jugés, {R['decalages']} décalages signalés avec les seules données antérieures.")
    for s in ('+', '-'):
        print(l('Signalés « ' + R['sens'][s]['lib'] + ' »', R['sens'][s]))
    print('Par situation :')
    for x in R['situations']:
        print(l(x['lib'], x))
    print('Par circuit :')
    for x in R['circuits']:
        print(l(f"{x['circuit']} · {'plus' if x['sens'] == '+' else 'moins'} souvent", x))
    print('Par année :')
    for x in R['annees']:
        print(l(f"{x['annee']} · {'plus' if x['sens'] == '+' else 'moins'} souvent", x))


def main():
    R = rejouer(lire())
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    imprimer(R)
    return 0


if __name__ == '__main__':
    sys.exit(main())
