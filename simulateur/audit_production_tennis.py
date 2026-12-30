#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_production_tennis.py — paquet 1216 (30/12/2026, Lucas : « continue les études »). AUDIT PAR TRANCHES du % de
victoire DE PRODUCTION au tennis. L'audit 1211 ne regardait que l'Elo (sans les réglages en place : qualifiés, invités,
classement…), d'où des écarts déjà corrigés en production. Celui-ci regarde le % final de l'algo, hors échantillon
(pronostics_hors_echantillon.jsonl.gz : l'entraînement progressif rejoue chaque semaine en n'apprenant que sur le passé).
Descriptif : rien ne change ; un écart net ouvre une étude avec sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs : ceux du fichier hors échantillon avec un % de l'algo (p_algo), joints à leur feuille (même identifiant) ; vu du
FAVORI de l'algo. Tranches (connues avant le match) : circuit × surface (dur extérieur, dur intérieur, terre) ; catégorie
(ATP, WTA, WTA 125, Challenger) ; tour (qualifications, premiers tours jusqu'aux 32es, 8es et quarts, demies et finale) ;
force du favori (50-60, 60-70, 70-80, 80-100 %) ; moment (août-septembre, octobre, novembre-décembre) ; heure de début à
Paris (avant 12 h, 12-18 h, 18 h et plus) ; désaccord simulation / Elo (|p_sim − p_elo| < 5 points, 5-10, 10 et plus).
Mesure par tranche (et par circuit) : matchs, % annoncé moyen, % réel, écart en points, z ; même mesure, à titre
d'information, pour le % de la simulation seule et de l'Elo seul. ÉCART NET si au moins 300 matchs ET |écart| ≥ 3 points
ET |z| ≥ 3 ET un écart de même signe dans chacune des deux moitiés (avant / après le 15/10/2026).
Sortie : simulateur/audit_production_tennis.json.
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 1216
SORTIE = os.path.join(ICI, 'audit_production_tennis.json')
EXPORT = os.path.join(ICI, 'pronostics_hors_echantillon.jsonl.gz')
MOITIE = '2026-10-15'
PARIS = dt.timezone(dt.timedelta(hours=1))      # heure d'hiver ; l'heure d'été décale d'une heure, sans effet sur 3 classes larges


def tranches(e, f):
    p = e['p_algo']
    pf = max(p, 1 - p)
    s = str(f.get('surface') or '').lower()
    surf = 'terre' if 'clay' in s else ('dur_interieur' if 'indoor' in s else ('dur_exterieur' if s else None))
    tr = str(f.get('tour') or '').lower()
    tour = ('qualifications' if 'qualif' in tr else 'demies_finale' if tr in ('semifinals', 'final') else
            '8es_quarts' if tr in ('round of 16', 'quarterfinals') else 'premiers_tours' if tr.startswith('round of') else None)
    m = int(e['jour'][5:7])
    moment = 'aout_sept' if m in (8, 9) else ('octobre' if m == 10 else ('nov_dec' if m in (11, 12) else None))
    try:
        h = dt.datetime.fromtimestamp(int(f.get('debut') or e['t']), PARIS).hour
    except (TypeError, ValueError, OSError):
        h = None
    heure = None if h is None else ('matin' if h < 12 else ('apres_midi' if h < 18 else 'soir'))
    d = abs(e['p_sim'] - e['p_elo']) if e.get('p_sim') is not None and e.get('p_elo') is not None else None
    desac = None if d is None else ('moins_5' if d < 0.05 else ('5_10' if d < 0.10 else '10_et_plus'))
    force = '50-60' if pf < 0.6 else ('60-70' if pf < 0.7 else ('70-80' if pf < 0.8 else '80-100'))
    c = e['circuit']
    return {'circuit_surface': f'{c}_{surf}' if surf else None, 'categorie': f.get('categorie'), 'tour': tour,
            'force_favori': f'{c}_{force}', 'moment': moment, 'heure': heure, 'desaccord': desac,
            'circuit': c}


def mesurer(P):
    n = len(P)
    if not n:
        return None
    a, y = sum(p for p, _ in P), sum(v for _, v in P)
    var = sum(p * (1 - p) for p, _ in P)
    return {'matchs': n, 'annonce_pct': round(100 * a / n, 2), 'reel_pct': round(100 * y / n, 2),
            'ecart_pts': round(100 * (y - a) / n, 2), 'z': round((y - a) / math.sqrt(var), 1) if var > 0 else 0.0}


def lignes(racine):
    import feuilles as FE
    E = [json.loads(l) for l in gzip.open(EXPORT, 'rt', encoding='utf-8') if l.strip()]
    E = [e for e in E if e.get('p_algo') is not None and e.get('gagnant') in ('home', 'away')]
    F = {str(f.get('id')): f for f in FE.lire(racine, depuis=min(e['jour'] for e in E))} if E else {}
    out = []
    for e in E:
        f = F.get(str(e['id']))
        if f is None:
            continue
        fav_home = e['p_algo'] >= 0.5
        y = int((e['gagnant'] == 'home') == fav_home)
        sens = (lambda q: q if fav_home else 1 - q)  # noqa: E731
        out.append({'jour': e['jour'], 'T': tranches(e, f), 'y': y, 'p': sens(e['p_algo']),
                    'p_sim': sens(e['p_sim']) if e.get('p_sim') is not None else None,
                    'p_elo': sens(e['p_elo']) if e.get('p_elo') is not None else None})
    return out


def audit(R):
    G = {}
    for r in R:
        for fam, v in r['T'].items():
            if v is None:
                continue
            G.setdefault((fam, v), []).append(r)
            if fam not in ('circuit', 'circuit_surface', 'force_favori', 'categorie'):
                G.setdefault((fam, f"{r['T']['circuit']}_{v}"), []).append(r)
    res = {'tranches': {}, 'ecarts_nets': []}
    for (fam, v), L in sorted(G.items()):
        x = mesurer([(r['p'], r['y']) for r in L])
        x['avant'] = mesurer([(r['p'], r['y']) for r in L if r['jour'] < MOITIE])
        x['apres'] = mesurer([(r['p'], r['y']) for r in L if r['jour'] >= MOITIE])
        for k in ('p_sim', 'p_elo'):
            m = mesurer([(r[k], r['y']) for r in L if r[k] is not None])
            x['ecart_' + k[2:] + '_pts'] = m['ecart_pts'] if m else None
        meme = bool(x['avant'] and x['apres'] and x['avant']['ecart_pts'] * x['ecart_pts'] > 0
                    and x['apres']['ecart_pts'] * x['ecart_pts'] > 0)
        x['ecart_net'] = bool(x['matchs'] >= 300 and abs(x['ecart_pts']) >= 3 and abs(x['z']) >= 3 and meme)
        res['tranches'].setdefault(fam, {})[v] = x
        if x['ecart_net']:
            res['ecarts_nets'].append({'tranche': fam, 'valeur': v, **{k: x[k] for k in ('matchs', 'annonce_pct', 'reel_pct',
                                                                                        'ecart_pts', 'z', 'ecart_sim_pts', 'ecart_elo_pts')}})
    return res


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.dirname(ICI)
    R = lignes(racine)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'matchs': len(R),
           'ensemble': mesurer([(r['p'], r['y']) for r in R]), **audit(R)}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"1216 : {len(R)} matchs, {len(res['ecarts_nets'])} écarts nets")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
