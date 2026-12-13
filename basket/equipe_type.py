#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/equipe_type.py — paquet 937 (13/12/2026, Lucas : « équipe type de la semaine », sur le modèle de Sorare).

DESCRIPTIF. Chaque lundi, la semaine écoulée (lundi → dimanche, heure de Paris), par compétition : les cinq joueurs à la
meilleure note de performance MOYENNE sur leurs matchs de la semaine (basket/notes_perf.py), joueurs entrés en jeu au
moins MIN_MINUTES minutes. Quand les postes sont connus (basket/defense_postes.py) : deux meneurs ou arrières, deux
ailiers, un intérieur ; les places qu'un poste ne remplit pas vont aux meilleures notes restantes. À égalité de note
moyenne : le plus de matchs, puis la note la plus haute, puis l'identifiant. En NBA (3 ou 4 matchs par semaine), au moins
2 matchs dans la semaine ; en Europe, 1. Plus le meilleur match de la semaine (tous les joueurs).
Rien de prédit, aucune cote.
"""
import datetime as dt

MIN_MINUTES = 10
MIN_MATCHS = {'N': 2}
COMPO = (('exterieurs', 2), ('ailiers', 2), ('interieurs', 1))


def semaine_ecoulee(auj):
    """(lundi, dimanche) de la dernière semaine complète avant le jour `auj` (date de Paris)."""
    lundi = auj - dt.timedelta(days=auj.weekday() + 7)
    return lundi, lundi + dt.timedelta(days=6)


def calculer(lignes, semaine, poste_de, note_de):
    """lignes : [(comp, jour (date de Paris), id, nom, équipe, 18 valeurs)] ; → {comp: {cinq: [...], meilleur_match: {...}}}."""
    du, au = semaine
    A = {}
    for comp, jour, pid, nom, eq, v in lignes:
        if not (du <= jour <= au):
            continue
        try:
            if v is None or float(v[0] or 0) < MIN_MINUTES:
                continue
        except (TypeError, ValueError):
            continue
        n = note_de(comp, v)
        if n is None:
            continue
        a = A.setdefault(comp, {}).setdefault(pid, {'id': pid, 'nom': nom, 'equipe': eq, 'notes': [], 'pts': 0.0, 'reb': 0.0, 'pas': 0.0,
                                                   'max': (-1, None)})
        a['notes'].append(n)
        a['pts'] += float(v[1] or 0)
        a['reb'] += float(v[10] or 0)
        a['pas'] += float(v[11] or 0)
        if n > a['max'][0]:
            a['max'] = (n, jour.isoformat())
    out = {}
    for comp, J in A.items():
        L = []
        for a in J.values():
            k = len(a['notes'])
            L.append({'id': a['id'], 'nom': a['nom'], 'equipe': a['equipe'], 'note': round(sum(a['notes']) / k), 'matchs': k,
                      'pts': round(a['pts'] / k, 1), 'reb': round(a['reb'] / k, 1), 'pas': round(a['pas'] / k, 1),
                      'poste': poste_de(comp, a['id']), 'max': a['max']})
        tous = list(L)
        L = [x for x in L if x['matchs'] >= MIN_MATCHS.get(comp, 1)]
        L.sort(key=lambda x: (-x['note'], -x['matchs'], -x['max'][0], x['id']))
        cinq, pris = [], set()
        if any(x['poste'] for x in L):
            for g, n in COMPO:
                for x in [y for y in L if y['poste'] == g and y['id'] not in pris][:n]:
                    cinq.append(x)
                    pris.add(x['id'])
        for x in L:
            if len(cinq) >= 5:
                break
            if x['id'] not in pris:
                cinq.append(x)
                pris.add(x['id'])
        cinq.sort(key=lambda x: (-x['note'], x['id']))
        mm = max(tous, key=lambda x: (x['max'][0], x['id'])) if tous else None
        out[comp] = {'cinq': [{k: x[k] for k in ('id', 'nom', 'equipe', 'note', 'matchs', 'pts', 'reb', 'pas', 'poste')} for x in cinq],
                     'meilleur_match': {'id': mm['id'], 'nom': mm['nom'], 'equipe': mm['equipe'], 'note': mm['max'][0], 'jour': mm['max'][1]} if mm else None,
                     'joueurs': len(tous)}
    return out


def enrichir(doc, lignes, auj, poste_de, comps):
    import defense_postes as DP
    import notes_perf as NP
    sem = semaine_ecoulee(auj)
    R = calculer(lignes, sem, lambda c, p: DP.groupe(poste_de(c, p)), NP.note_de)
    doc['equipe_type'] = {'du': sem[0].isoformat(), 'au': sem[1].isoformat(), **{c: R[c] for c in comps if c in R}}
    return doc['equipe_type']
