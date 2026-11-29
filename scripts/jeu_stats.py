#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
jeu_stats.py — LES JOUEURS DU JEU « PLUS OU MOINS ? » (29/11/2026, paquet 568, Lucas : « un jeu avec notre mascotte
pour la rendre utile et faire venir les gens sur le site », puis « je veux les 2 »).

INFORMATION DESCRIPTIVE : un jeu, il ne change pas le % de l'algo (aucun script de l'algo ne lit ce fichier).
Source : historique/stats_annee/ (la même que le profil de la saison, scripts/profils_saison.py).

Pour chaque joueur et joueuse classé(e) dans les TOP_RANG du classement ATP ou WTA : la saison en cours, ou la
précédente si elle a moins de MIN_MATCHS matchs ; les statistiques toutes surfaces (m, v, ps, p1, p2, pr, ac, df, bs,
bc, tb comme le profil de la saison) et le nombre de tournois gagnés (ti). Un nom porté par deux joueurs : écarté.

Sortie : python scripts/jeu_stats.py sortie.json [racine]
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import profils_saison as PS  # noqa: E402

TOP_RANG = 150
MIN_MATCHS = 10
CIRCUIT = {5: 'ATP', 6: 'WTA'}          # type du classement « team » du fournisseur


def _classement(L):
    for c in L or []:
        if c.get('rankingClass') == 'team' and c.get('ranking') and c.get('type') in CIRCUIT:
            return CIRCUIT[c['type']], int(c['ranking'])
    return None, None


def joueurs(racine='.', annees=None):
    d = os.path.join(racine, PS.DOSSIER)
    fichiers = sorted((int(f[:4]) for f in os.listdir(d) if re.fullmatch(r'\d{4}\.jsonl\.gz', f)), reverse=True) if os.path.isdir(d) else []
    annees = annees or fichiers[:2]
    par_id = {}
    for an in annees:
        for r in PS._lire(os.path.join(d, f'{an}.jsonl.gz')):
            par_id.setdefault(r['id'], {'nom': r.get('nom'), 'ans': []})['ans'].append((an, r))
    cls = {r['id']: r.get('classements') for r in PS._lire(os.path.join(d, 'classements.jsonl.gz'))}
    out, vus = [], {}
    for i, x in par_id.items():
        c, rang = _classement(cls.get(i))
        if not c or rang > TOP_RANG or not x['nom']:
            continue
        for an, r in sorted(x['ans'], key=lambda y: -y[0]):
            S = r.get('stats') or []
            if sum(s.get('matches', 0) for s in S) < MIN_MATCHS:
                continue
            b = PS.bloc(S)
            if not b:
                break
            j = {'n': x['nom'], 'c': c, 'r': rang, 'an': an, **b, 'ti': sum(s.get('tournamentsWon', 0) for s in S)}
            out.append(j)
            k = (PS.cle(x['nom']), c)
            vus[k] = vus.get(k, 0) + 1
            break
    out = [j for j in out if vus[(PS.cle(j['n']), j['c'])] == 1]
    out.sort(key=lambda j: (j['c'], j['r'], j['n']))
    return out


def main(argv):
    if len(argv) < 2:
        print('usage : jeu_stats.py sortie.json [racine]')
        return 1
    J = joueurs(argv[2] if len(argv) > 2 else '.')
    with open(argv[1], 'w', encoding='utf-8') as f:
        json.dump({'descriptif_seulement': True, 'joueurs': J}, f, ensure_ascii=False, separators=(',', ':'))
    print(f"jeu « Plus ou moins » : {len(J)} joueurs ({sum(1 for j in J if j['c'] == 'ATP')} ATP, {sum(1 for j in J if j['c'] == 'WTA')} WTA)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
