#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/audit_tranches_nba.py — paquet 1203 (30/12/2026, Lucas : « lance tout »). AUDIT PAR TRANCHES des % « au moins
N » des joueurs NBA, tels que le site les calcule aujourd'hui (1185 / 1182, puis 1190 avec les décisions de Lucas). C'est
la méthode qui a trouvé les joueurs à moins de 10 minutes : un % juste EN MOYENNE peut être faux pour une partie des
joueurs. Descriptif : rien ne change ; chaque écart net ouvre une étude, avec sa propre règle écrite avant.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Population : tous les joueurs ENTRÉS, saisons 2021-22 → 2025-26 (comme 1190). Questions : les seuils jugés de chaque critère
(points, 2 points, 3 points, rebonds, passes, et les quatre combinaisons).
Tranches (connues AVANT le match) : titulaire au dernier match ou non ; domicile ou extérieur ; deuxième match en deux
soirs ; retour après des matchs manqués (au moins un) ; nouveau dans l'équipe ; mois de la saison (octobre-novembre,
décembre-février, mars-avril, play-off et play-in) ; tranche de minutes attendues (5, celles de 1182) ; écart attendu du
match en valeur absolue (moins de 4, 4 à 8, 8 et plus) ; minutes de coéquipiers absents (aucune, jusqu'à 30, plus de 30).
Mesure par (critère, tranche) : questions, % annoncé moyen, % réel, écart réel − annoncé en points, z (erreur type par
grappes de match). ÉCART NET si au moins 2 000 questions ET |écart| ≥ 1,5 point ET |z| ≥ 3.
Sortie : basket/nba/audit_tranches_nba.json (privé de fait : des moyennes, aucun joueur).
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_tables_joueur_nba as T  # noqa: E402
import etude_autres_stats_joueur_nba as A  # noqa: E402
import etude_scenario_match_nba as S  # noqa: E402
import etude_joueur_moins_10_min_nba as MM  # noqa: E402

PAQUET = 1203
SORTIE = os.path.join(ICI, 'audit_tranches_nba.json')
MIN_Q, ECART, ZMIN = 2000, 1.5, 3.0


def tranches(D, Z, M, rows):
    """{nom de la tranche: {valeur: masque sur rows}}."""
    out = {}
    z = lambda k: np.asarray(Z[k])[rows]  # noqa: E731
    out['titulaire_dernier_match'] = {'oui': z('tit_dernier') > 0.5, 'non': z('tit_dernier') <= 0.5}
    out['domicile'] = {'domicile': z('domicile') > 0.5, 'exterieur': z('domicile') <= 0.5}
    out['deux_soirs_de_suite'] = {'oui': z('veille') > 0.5, 'non': z('veille') <= 0.5}
    out['retour_apres_absence'] = {'oui': z('retour') > 0, 'non': z('retour') <= 0}
    out['nouveau_dans_equipe'] = {'oui': z('nouveau') > 0.5, 'non': z('nouveau') <= 0.5}
    tr = D['tr'][rows]
    out['minutes_attendues'] = {f't{t}': tr == t for t in range(5)}
    e = np.abs(z('ecart'))
    out['ecart_attendu'] = {'<4': e < 4, '4-8': (e >= 4) & (e < 8), '>=8': e >= 8}
    mp = z('min_perdues')
    out['minutes_coequipiers_absents'] = {'0': mp <= 0.5, '<=30': (mp > 0.5) & (mp <= 30), '>30': mp > 30}
    mois = D['mois'][rows]
    typ = D['type'][rows]
    out['moment_de_saison'] = {'oct-nov': np.isin(mois, (10, 11)) & (typ == 'reguliere'),
                               'dec-fev': np.isin(mois, (12, 1, 2)) & (typ == 'reguliere'),
                               'mars-avril': np.isin(mois, (3, 4)) & (typ == 'reguliere'),
                               'playoff_playin': typ != 'reguliere'}
    return out


def audit(journal=print):
    t0 = time.time()
    D, bases, reel, entre, mins = S.donnees()
    D2 = A.preparer(['points'])
    Z = D2['Z']
    Mm = D2['M']
    # mois et type de match de chaque ligne (via le match de la ligne)
    mids = D['C']['match']                                 # indice du match dans M
    mois_m = np.array([int(str(m['jour'])[5:7]) for m in Mm])
    type_m = np.array([m.get('type') or 'reguliere' for m in Mm])
    D['mois'], D['type'] = mois_m[mids], type_m[mids]
    rows = np.flatnonzero(np.isin(D['sa'], T.JUGER) & entre)
    journal(f'1203 : données prêtes ({time.time() - t0:.0f} s) · {len(rows)} lignes')
    P = S.tables_tenant(D, bases, rows)
    TR = tranches(D, Z, Mm, rows)
    match = D['C']['match'][rows]
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'lignes': int(len(rows)),
           'tranches': {}, 'ecarts_nets': []}
    for k in S.CRIT:
        res['tranches'][k] = {}
        for nom, vals in TR.items():
            res['tranches'][k][nom] = {}
            for v, m in vals.items():
                if not m.any():
                    continue
                pa, hh, gg = [], [], []
                for N in MM.SEUILS[k]:
                    pa.append(P[k][N - 1][m]), hh.append((reel[k][rows][m] >= N).astype(float)), gg.append(match[m])
                pa, hh, gg = np.concatenate(pa), np.concatenate(hh), np.concatenate(gg)
                d = hh - pa
                u, inv = np.unique(gg, return_inverse=True)
                sm = np.bincount(inv, weights=d)
                nq = len(d)
                moy = float(d.mean())
                se = float(np.sqrt(np.sum((sm - np.bincount(inv) * moy) ** 2)) / nq) if nq else 0.0
                x = {'questions': int(nq), 'annonce_pct': round(100 * float(pa.mean()), 2), 'reel_pct': round(100 * float(hh.mean()), 2),
                     'ecart_pts': round(100 * moy, 2), 'z': round(moy / se, 1) if se > 0 else 0.0}
                x['ecart_net'] = bool(nq >= MIN_Q and abs(x['ecart_pts']) >= ECART and abs(x['z']) >= ZMIN)
                res['tranches'][k][nom][v] = x
                if x['ecart_net']:
                    res['ecarts_nets'].append({'critere': k, 'tranche': nom, 'valeur': v, **x})
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1203 : {len(res['ecarts_nets'])} écarts nets · {res['temps_s']} s")
    return res


def main():
    res = audit()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
