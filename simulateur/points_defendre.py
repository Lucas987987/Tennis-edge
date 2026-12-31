#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
points_defendre.py — paquet 1250 (31/12/2026, Lucas : « analyse tout ça et on va encore améliorer gamesetalgo » ;
le manque relevé face aux concurrents : les POINTS À DÉFENDRE).

Pour chaque joueur ATP et WTA : les points gagnés l'an dernier dans les tournois des prochaines semaines (même
semaine, un an plus tôt). Ce sont ces points qui sortent du classement si le joueur ne fait pas mieux cette année.

Source : nos feuilles de match (historique/feuilles/AAAA-MM-JJ.jsonl.gz : circuit, catégorie du tournoi en points,
tour, vainqueur). Barèmes officiels ATP et WTA du tableau final (2026). Hors qualifications, hors Finales et
compétitions par équipes, hors bonus : une ESTIMATION, dite comme telle sur le site. Descriptif : l'algo n'utilise pas
ce chiffre.

Écrit simulateur/points_defendre.json :
  {"jour": "AAAA-MM-JJ", "fenetre_j": 35, "joueurs": {clé: [[fin_an_dernier, tournoi, tour, points], ...]}}
clé = profils_saison.cle(nom) (celle des pages joueurs et des classements).

Usage : python simulateur/points_defendre.py [racine] [--jour AAAA-MM-JJ]
"""
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys
import unicodedata

FENETRE_J = 35
TOURS = {'round of 128': 'R128', 'round of 64': 'R64', 'round of 32': 'R32', 'round of 16': 'R16',
         'quarterfinals': 'QF', 'quarterfinal': 'QF', 'semifinals': 'SF', 'semifinal': 'SF', 'final': 'F'}
ORDRE = ['R128', 'R64', 'R32', 'R16', 'QF', 'SF', 'F', 'W']
# barèmes du tableau final (vainqueur, finale, demie, quart, 8e, R32, R64, R128) ; None = tour inexistant
BAREMES = {
    ('ATP', 2000): {'W': 2000, 'F': 1300, 'SF': 800, 'QF': 400, 'R16': 200, 'R32': 100, 'R64': 50, 'R128': 10},
    ('ATP', 1000): {'W': 1000, 'F': 650, 'SF': 400, 'QF': 200, 'R16': 100, 'R32': 50, 'R64': 30, 'R128': 10},
    ('ATP', 500): {'W': 500, 'F': 330, 'SF': 200, 'QF': 100, 'R16': 50, 'R32': 25, 'R64': 0},
    ('ATP', 250): {'W': 250, 'F': 165, 'SF': 100, 'QF': 50, 'R16': 25, 'R32': 13, 'R64': 0},
    ('WTA', 2000): {'W': 2000, 'F': 1300, 'SF': 780, 'QF': 430, 'R16': 240, 'R32': 130, 'R64': 70, 'R128': 10},
    ('WTA', 1000): {'W': 1000, 'F': 650, 'SF': 390, 'QF': 215, 'R16': 120, 'R32': 65, 'R64': 35, 'R128': 10},
    ('WTA', 500): {'W': 500, 'F': 325, 'SF': 195, 'QF': 108, 'R16': 60, 'R32': 1, 'R64': 1},
    ('WTA', 250): {'W': 250, 'F': 163, 'SF': 98, 'QF': 54, 'R16': 30, 'R32': 1, 'R64': 1},
}
# premier tour du tableau : 10 points en Masters 1000 et Grand Chelem quand le tableau commence au 2e niveau (56 ou 96
# joueurs, têtes de série exemptées) ; 0 point (ATP) ou 1 point (WTA) au premier tour d'un 500 ou d'un 250
PREMIER_TOUR = {('ATP', 2000): 10, ('ATP', 1000): 10, ('ATP', 500): 0, ('ATP', 250): 0,
                ('WTA', 2000): 10, ('WTA', 1000): 10, ('WTA', 500): 1, ('WTA', 250): 1}


def cle(nom):
    n = unicodedata.normalize('NFD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z]+', n))


def nom_tournoi(t):
    """« Australian Open, Melbourne, Australia » → « Australian Open » ; « Adelaide, Australia » → « Adelaide »."""
    t = str(t or '').strip()
    return t.split(',')[0].strip() if t else ''


def lire_feuilles(racine, du, au):
    """Les matchs de tableau final ATP/WTA terminés entre du et au (dates incluses)."""
    out = []
    for f in sorted(glob.glob(os.path.join(racine, 'historique', 'feuilles', '20??-??-??.jsonl.gz'))):
        j = os.path.basename(f)[:10]
        if j < du or j > au:
            continue
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as fh:
                for ligne in fh:
                    try:
                        x = json.loads(ligne)
                    except ValueError:
                        continue
                    out.append(x)
        except (OSError, EOFError):
            continue
    return out


def editions(matchs):
    """{(circuit, tournoi_unique ou nom, année): {'nom', 'cat', 'circuit', 'fin', 'premier', 'joueurs': {clé: (tour, nom)}}}."""
    E = {}
    for x in matchs:
        c, cat = x.get('categorie'), x.get('points_tournoi')
        tour = TOURS.get(str(x.get('tour') or '').strip().lower())
        if (c, cat) not in BAREMES or not tour or 'qualif' in str(x.get('tournoi') or '').lower():
            continue
        v = x.get('vainqueur')
        if v not in (1, 2):
            continue
        j = str(x.get('jour') or '')[:10]
        k = (c, x.get('tournoi_unique') or nom_tournoi(x.get('tournoi')), j[:4])
        e = E.setdefault(k, {'nom': nom_tournoi(x.get('tournoi')), 'cat': cat, 'circuit': c, 'fin': j, 'tours': set(), 'joueurs': {}})
        e['fin'] = max(e['fin'], j)
        e['tours'].add(tour)
        g, p = (x.get('home'), x.get('away')) if v == 1 else (x.get('away'), x.get('home'))
        for qui, t in ((g, 'W' if tour == 'F' else ORDRE[ORDRE.index(tour) + 1]), (p, tour)):
            n = (qui or {}).get('nom')
            kk = cle(n)
            if not kk:
                continue
            avant = e['joueurs'].get(kk)
            if avant is None or ORDRE.index(t) > ORDRE.index(avant[0]):
                e['joueurs'][kk] = (t, n)
    return E


def points(e, tour):
    b = BAREMES[(e['circuit'], e['cat'])]
    premier = min((ORDRE.index(t) for t in e['tours']), default=0)
    if ORDRE.index(tour) == premier and tour != 'W' and len(e['tours']) >= 4:
        return PREMIER_TOUR[(e['circuit'], e['cat'])]
    return b.get(tour, 0)


def calculer(racine, jour, fenetre=FENETRE_J):
    j0 = dt.date.fromisoformat(jour)
    du, au = (j0 - dt.timedelta(days=364)).isoformat(), (j0 - dt.timedelta(days=364 - fenetre)).isoformat()
    # on lit une semaine de plus de chaque côté : une édition qui chevauche la fenêtre est entière
    M = lire_feuilles(racine, (j0 - dt.timedelta(days=371)).isoformat(), (j0 - dt.timedelta(days=364 - fenetre - 7)).isoformat())
    J = {}
    for e in editions(M).values():
        if not (du <= e['fin'] <= au):
            continue
        for k, (t, _n) in e['joueurs'].items():
            p = points(e, t)
            if p > 0:
                J.setdefault(k, []).append([e['fin'], e['nom'], t, p])
    for k in J:
        J[k].sort()
    return {'jour': jour, 'fenetre_j': fenetre, 'joueurs': J}


def main(argv):
    args = list(argv[1:])
    jour = dt.date.today().isoformat()
    if '--jour' in args:
        i = args.index('--jour')
        jour = args[i + 1]
        del args[i:i + 2]
    racine = args[0] if args else '.'
    doc = calculer(racine, jour)
    with open(os.path.join(racine, 'simulateur', 'points_defendre.json'), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    print(f"points_defendre : {len(doc['joueurs'])} joueurs, fenêtre {doc['fenetre_j']} j")   # des nombres seulement
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
