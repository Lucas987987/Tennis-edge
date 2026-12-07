#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
histoire_grand_chelem.py — paquet 742 (07/12/2026, Lucas : « des actus avant le début du tournoi pour créer du trafic »).

Vingt éditions d'un Grand Chelem en chiffres, tirées de l'archive publique de Jeff Sackmann (tableau final, hommes et
femmes) : palmarès, le mieux classé gagne-t-il (par tour), têtes de série des vainqueurs, parcours des qualifiés,
matchs en 5 sets (3 chez les femmes), remontées, durées, tie-breaks, abandons. DES FAITS SEULEMENT : aucune donnée de
l'algorithme, aucune cote. Sert aux actus d'avant tournoi (scripts/actus_gc.py).

Usage : python simulateur/histoire_grand_chelem.py <archive_sackmann> [--tournoi ao] [--de 2007] [--a 2026]
Écrit algo/actus/<tournoi>_histoire.json.
"""
import argparse
import collections
import csv
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
TOURNOIS = {'ao': re.compile(r'australian open', re.I), 'rg': re.compile(r'roland garros|french open', re.I),
            'wimbledon': re.compile(r'wimbledon', re.I), 'us': re.compile(r'us open', re.I)}
TOURS = ('R128', 'R64', 'R32', 'R16', 'QF', 'SF', 'F')
SET = re.compile(r'^(\d+)-(\d+)(?:\((\d+)(?:-\d+)?\))?$')


def fichier(archive, circ, an):
    for p in (os.path.join(archive, circ, f'{circ}_matches_{an}.csv'), os.path.join(archive, f'{circ}_matches_{an}.csv')):
        if os.path.exists(p):
            return p
    return None


def lire(archive, circ, an, motif):
    p = fichier(archive, circ, an)
    if not p:
        return []
    with open(p, encoding='utf-8', errors='replace') as f:
        return [r for r in csv.DictReader(f) if r.get('tourney_level') == 'G' and motif.search(r.get('tourney_name') or '')]


def sets(score):
    """[(jeux du vainqueur, jeux du perdant, tie-break ?)] ; None si abandon, forfait ou score illisible."""
    s = str(score or '').strip()
    if not s or re.search(r'RET|W/O|DEF|ABD|ABN|unfinished', s, re.I):
        return None
    out = []
    for x in s.split():
        m = SET.match(x.strip('[]'))
        if not m:
            return None
        a, b = int(m.group(1)), int(m.group(2))
        out.append((a, b, (a, b) in ((7, 6), (6, 7)) or m.group(3) is not None))
    return out or None


def entier(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def un_circuit(archive, circ, motif, de, a):
    bo = 5 if circ == 'atp' else 3
    champions, titres = [], collections.Counter()
    fav = {t: [0, 0] for t in TOURS}
    tetes = collections.Counter()
    qualif = []                                      # (rang du tour atteint, an, nom)
    n_complets = decisifs = remontees = tb_matchs = tb_total = abandons = 0
    durees, plus_long = [], None
    editions = 0
    for an in range(de, a + 1):
        R = lire(archive, circ, an, motif)
        if not R:
            continue
        editions += 1
        for r in R:
            sc = sets(r.get('score'))
            if sc is None and re.search(r'RET|DEF', str(r.get('score') or ''), re.I):
                abandons += 1
            rw, rl = entier(r.get('winner_rank')), entier(r.get('loser_rank'))
            if r.get('round') in fav and sc and rw and rl and rw != rl:
                fav[r['round']][0] += 1
                fav[r['round']][1] += rw < rl
            if sc:
                n_complets += 1
                nb_tb = sum(1 for s in sc if s[2])
                tb_total += nb_tb
                tb_matchs += nb_tb > 0
                if len(sc) == bo:
                    decisifs += 1
                perdus = [s[0] < s[1] for s in sc]
                if bo == 5 and perdus[:2] == [True, True]:
                    remontees += 1
                if bo == 3 and perdus[:1] == [True]:
                    remontees += 1
                mn = entier(r.get('minutes'))
                if mn and 30 <= mn <= (420 if bo == 5 else 300):
                    durees.append(mn)
                    if plus_long is None or mn > plus_long['minutes']:
                        plus_long = {'minutes': mn, 'an': an, 'tour': r.get('round'), 'vainqueur': r.get('winner_name'),
                                     'perdant': r.get('loser_name'), 'score': r.get('score')}
            for cote in ('winner', 'loser'):
                if (r.get(f'{cote}_entry') or '').upper() == 'Q':
                    tour = r.get('round')
                    rang = TOURS.index(tour) + (1 if cote == 'winner' else 0) if tour in TOURS else -1
                    qualif.append((rang, an, r.get(f'{cote}_name')))
            if r.get('round') == 'F':
                tv = entier(r.get('winner_seed'))
                champions.append({'an': an, 'vainqueur': r.get('winner_name'), 'finaliste': r.get('loser_name'),
                                  'score': r.get('score'), 'tete': tv, 'rang': rw})
                titres[r.get('winner_name')] += 1
                tetes['1' if tv == 1 else '2' if tv == 2 else '3-4' if tv in (3, 4) else '5-8' if tv and tv <= 8
                      else '9+' if tv else 'non classé'] += 1
    meilleur_q = max(qualif, default=None)
    q_par_an = collections.defaultdict(int)
    for rang, an, _ in qualif:
        q_par_an[an] = max(q_par_an[an], rang)
    sans_tete = [c for c in champions if not c['tete']]
    plus_basse = max((c for c in champions if c['tete']), key=lambda c: c['tete'], default=None)
    return {
        'circuit': circ.upper(), 'editions': editions, 'meilleur_de': bo,
        'champions': sorted(champions, key=lambda c: c['an'], reverse=True),
        'titres': titres.most_common(6),
        'favori_gagne': {t: {'n': v[0], 'pct': round(100 * v[1] / v[0], 1) if v[0] else None} for t, v in fav.items()},
        'favori_gagne_tout': round(100 * sum(v[1] for v in fav.values()) / max(1, sum(v[0] for v in fav.values())), 1),
        'matchs_juges': sum(v[0] for v in fav.values()),
        'tetes_des_vainqueurs': dict(tetes),
        'plus_basse_tete_titree': plus_basse and {k: plus_basse[k] for k in ('an', 'vainqueur', 'tete')},
        'vainqueurs_non_classes': [{k: c[k] for k in ('an', 'vainqueur')} for c in sans_tete],
        'qualifie_le_plus_loin': meilleur_q and {'tour': TOURS[meilleur_q[0]] if 0 <= meilleur_q[0] < len(TOURS) else 'titre',
                                                 'an': meilleur_q[1], 'nom': meilleur_q[2]},
        'qualifies_par_tour_atteint': dict(collections.Counter(TOURS[q] if 0 <= q < len(TOURS) else 'titre'
                                                               for q in q_par_an.values())),
        'matchs_complets': n_complets,
        'manche_decisive_pct': round(100 * decisifs / n_complets, 1) if n_complets else None,
        'remontees': remontees, 'remontees_pct': round(100 * remontees / n_complets, 2) if n_complets else None,
        'tie_breaks_par_match': round(tb_total / n_complets, 2) if n_complets else None,
        'matchs_avec_tie_break_pct': round(100 * tb_matchs / n_complets, 1) if n_complets else None,
        'abandons_par_edition': round(abandons / editions, 1) if editions else None,
        'duree_moyenne_min': round(sum(durees) / len(durees)) if durees else None,
        'duree_matchs': len(durees),
        'plus_long': plus_long,
    }


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('archive')
    a.add_argument('--tournoi', default='ao', choices=sorted(TOURNOIS))
    a.add_argument('--de', type=int, default=2007)
    a.add_argument('--a', type=int, default=2026)
    a.add_argument('--sortie', default=None)
    o = a.parse_args(argv)
    doc = {'tournoi': o.tournoi, 'de': o.de, 'a': o.a, 'source': 'Jeff Sackmann, tennis_atp et tennis_wta (CC BY-NC-SA 4.0)',
           'circuits': {c.upper(): un_circuit(o.archive, c, TOURNOIS[o.tournoi], o.de, o.a) for c in ('atp', 'wta')}}
    sortie = o.sortie or os.path.join(ICI, '..', 'algo', 'actus', f'{o.tournoi}_histoire.json')
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for c, b in doc['circuits'].items():
        print(f"{c} : {b['editions']} éditions · le mieux classé gagne {b['favori_gagne_tout']} % ({b['matchs_juges']} matchs) · "
              f"manche décisive {b['manche_decisive_pct']} % · remontées {b['remontees']} · durée moyenne {b['duree_moyenne_min']} min")
    return 0


if __name__ == '__main__':
    sys.exit(main())
