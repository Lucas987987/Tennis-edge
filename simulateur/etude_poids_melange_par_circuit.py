#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_poids_melange_par_circuit.py — LES POIDS DU MÉLANGE ELO / SIMULATION, CIRCUIT PAR CIRCUIT (03/12/2026, paquet 668,
audit « circuits indépendants », point 2).

Les poids communs (choix_simulation.json → combinaison) ont été appris sur ATP + WTA ENSEMBLE (backtest_match_simule.py,
2024, jugés 2025 →). Rejoué ici sur les mêmes pronostics d'avant-match (Tennis_Edge_Lab/live/explorateur_pronostics.json.gz :
Elo et simulation retenue, tous les matchs ATP / WTA 2024 → 01/2026) : poids appris sur 2024 de CHAQUE CIRCUIT SEUL,
jugés sur 2025 → de ce circuit, contre les poids communs.
RÈGLE (celle du projet) : les poids propres d'un circuit sont préférables s'ils gagnent ≥ 0,001 par match sur ≥ 1 000
matchs jugés, avec plus de 2 erreurs types. Le Challenger n'est pas dans ces pronostics : il est jugé chaque semaine sur nos
pronostics (entrainement_progressif.poids_circuit, règle cumulée). Aucune cote, aucun nom.

Usage : python simulateur/etude_poids_melange_par_circuit.py [racine]
Sortie : simulateur/rapport_poids_melange_par_circuit.json
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
PAQUET = 668
SORTIE = os.path.join(ICI, 'rapport_poids_melange_par_circuit.json')


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _ll(ps):
    return -sum(math.log(min(max(p, 1e-6), 1 - 1e-6)) for p in ps) / len(ps)


def analyser(L, coupure):
    import backtest_match_simule as B
    mel = lambda w, x: 1 / (1 + math.exp(-(w[0] * _lg(x['elo']) + w[1] * _lg(x['sim']))))   # noqa: E731
    wc = B.ajuster_poids([[_lg(x['elo']), _lg(x['sim'])] for x in L if x['date'] < coupure])
    out = {'poids_communs_appris_2024': [round(v, 4) for v in wc]}
    for c in ('ATP', 'WTA'):
        R = [x for x in L if x['circuit'] == c]
        A, J = [x for x in R if x['date'] < coupure], [x for x in R if x['date'] >= coupure]
        w = B.ajuster_poids([[_lg(x['elo']), _lg(x['sim'])] for x in A])
        v = [math.log(mel(w, x)) - math.log(mel(wc, x)) for x in J]
        n = len(v)
        g = sum(v) / n
        et = (sum((a - g) ** 2 for a in v) / max(n - 1, 1)) ** .5 / n ** .5
        ok = n >= 1000 and g >= 0.001 and g > 2 * et
        out[c] = {'appris': len(A), 'juges': n, 'poids_propres': [round(t, 4) for t in w],
                  'll_propres': round(_ll([mel(w, x) for x in J]), 5), 'll_communs': round(_ll([mel(wc, x) for x in J]), 5),
                  'll_elo_seul': round(_ll([x['elo'] for x in J]), 5),
                  'gain_propres_sur_communs': round(g, 5), 'erreur_type': round(et, 5), 'propres_preferables': ok}
    return out


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    d = json.load(gzip.open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'explorateur_pronostics.json.gz'), 'rt', encoding='utf-8'))
    I = {c: i for i, c in enumerate(d['colonnes'])}
    L = [{'date': dt.date.fromisoformat(r[I['date']]), 'circuit': r[I['circuit']], 'elo': r[I['elo']], 'sim': r[I['simulation']]}
         for r in d['lignes']]
    out = analyser(L, dt.date.fromisoformat(d['debut_jugement']))
    for c in ('ATP', 'WTA'):
        x = out[c]
        print(f"{c} : propres {x['poids_propres']} · jugés {x['juges']} · log loss propres {x['ll_propres']} / communs "
              f"{x['ll_communs']} / Elo seul {x['ll_elo_seul']} · gain {x['gain_propres_sur_communs']} ± {x['erreur_type']} · "
              f"{'poids propres préférables' if x['propres_preferables'] else 'poids communs gardés'}")
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': 'étude seule', 'resultats': out}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
