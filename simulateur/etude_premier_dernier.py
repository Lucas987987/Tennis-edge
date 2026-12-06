#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_premier_dernier.py — LE PREMIER PRONOSTIC OU LE DERNIER : LEQUEL TIENT LE MIEUX ? (06/12/2026, paquet 723, Lucas :
« Oui fais 1 puis 2 puis 3 »).

POURQUOI. Chaque match a un PREMIER pronostic (figé dès que le match sort, souvent la veille ou plus tôt) et un DERNIER
(le dernier passage avant le début : Elo mis à jour par les tours d'avant, facteurs du lundi, contexte du jour…). Le
site affiche le dernier ; le bilan juge le premier. On n'a jamais mesuré lequel est le mieux calibré. Si les mises à
jour de dernière minute abîment le %, il faut le savoir ; si elles l'améliorent, le premier pronostic (celui de la
décision la plus précoce) mérite d'être présenté comme provisoire.

DONNÉES : Tennis_Edge_Lab/live/pronostics_resultats.json (matchs terminés, version « combinaison » = le % affiché),
matchs non interrompus ayant les deux pronostics. Mesure par match : log loss du premier − log loss du dernier
(positif = le dernier est meilleur).

RÈGLE ÉCRITE LE 06/12/2026 (un premier regard sur les données au 03/12 l'a précédée : +0,002 en faveur du dernier,
1,5 erreur type, rien de net ; cette règle vaut donc pour les relances, et chaque relance ne lit que des données
complètes) — pour chaque circuit (ATP, WTA, Challenger) :
  « LE DERNIER EST MEILLEUR » si au moins 1 000 matchs et gain ≥ 2 erreurs types ;
  « LE PREMIER EST MEILLEUR » si au moins 1 000 matchs et gain ≤ −2 erreurs types (on cherchera alors ce que les mises à
    jour cassent : délai, ampleur du changement, version du modèle) ;
  sinon « PAS DE DIFFÉRENCE ÉTABLIE ».
Publiés sans décider : la même mesure par délai entre premier pronostic et début (< 12 h, 12–36 h, 36–72 h, ≥ 72 h),
par ampleur du changement (< 2, 2–5, 5–10, ≥ 10 points) et par mois. Rien ne change dans l'algo ni sur le site.

Rapport : simulateur/rapport_premier_dernier.json (comptes et moyennes, aucun nom).
Usage : python simulateur/etude_premier_dernier.py [racine]
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RESULTATS = os.path.join('Tennis_Edge_Lab', 'live', 'pronostics_resultats.json')
SORTIE = os.path.join('simulateur', 'rapport_premier_dernier.json')
MIN_MATCHS, MIN_ET = 1000, 2.0
NOM = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}


def _ll(p):
    return -math.log(min(max(p, 1e-6), 1 - 1e-6))


def paires(matchs):
    """[(match, p du vainqueur au premier, p du vainqueur au dernier)]."""
    out = []
    for m in matchs:
        pr = ((m.get('premier') or {}).get('combinaison') or {}).get('proba_du_vainqueur')
        de = ((m.get('dernier') or {}).get('combinaison') or {}).get('proba_du_vainqueur')
        if pr is None or de is None or (m.get('reel') or {}).get('interrompu'):
            continue
        out.append((m, float(pr), float(de)))
    return out


def bilan(R):
    n = len(R)
    if n < 2:
        return {'matchs': n}
    D = [_ll(a) - _ll(b) for _, a, b in R]
    g = sum(D) / n
    et = math.sqrt(sum((v - g) ** 2 for v in D) / (n - 1)) / math.sqrt(n)
    return {'matchs': n, 'gain_du_dernier': round(g, 5), 'erreur_type': round(et, 5),
            'erreurs_types': round(g / et, 2) if et else None,
            'brier_premier': round(sum((1 - a) ** 2 for _, a, _b in R) / n, 4),
            'brier_dernier': round(sum((1 - b) ** 2 for _, _a, b in R) / n, 4),
            'vainqueurs_premier_pct': round(100 * sum(a > 0.5 for _, a, _b in R) / n, 1),
            'vainqueurs_dernier_pct': round(100 * sum(b > 0.5 for _, _a, b in R) / n, 1)}


def verdict(b):
    if b.get('matchs', 0) < MIN_MATCHS or b.get('erreurs_types') is None:
        return 'PAS DE DIFFÉRENCE ÉTABLIE' + (' (moins de 1 000 matchs)' if b.get('matchs', 0) < MIN_MATCHS else '')
    if b['erreurs_types'] >= MIN_ET:
        return 'LE DERNIER EST MEILLEUR'
    if b['erreurs_types'] <= -MIN_ET:
        return 'LE PREMIER EST MEILLEUR'
    return 'PAS DE DIFFÉRENCE ÉTABLIE'


def _delai_h(m):
    try:
        d = dt.datetime.fromisoformat(str(m['debut'])[:16])
        p = dt.datetime.fromisoformat(str(m['pronostique_le']).replace('Z', '')[:19])
        return (d - p).total_seconds() / 3600
    except (KeyError, ValueError, TypeError):
        return None


def tranche_delai(h):
    return None if h is None else '< 12 h' if h < 12 else '12–36 h' if h < 36 else '36–72 h' if h < 72 else '≥ 72 h'


def tranche_ecart(m):
    a = ((m.get('premier') or {}).get('combinaison') or {}).get('p_home')
    b = ((m.get('dernier') or {}).get('combinaison') or {}).get('p_home')
    if a is None or b is None:
        return None
    e = abs(b - a)
    return '< 2 pts' if e < 0.02 else '2–5 pts' if e < 0.05 else '5–10 pts' if e < 0.10 else '≥ 10 pts'


def etudier(matchs):
    R = paires(matchs)
    doc = {'tous': bilan(R), 'circuits': {}, 'par_delai': {}, 'par_ecart': {}, 'par_mois': {}}
    doc['tous']['verdict'] = verdict(doc['tous'])
    for c, nom in NOM.items():
        b = bilan([t for t in R if t[0].get('circuit') == c])
        b['verdict'] = verdict(b)
        doc['circuits'][nom] = b
    for cle, f in (('par_delai', lambda m: tranche_delai(_delai_h(m))), ('par_ecart', tranche_ecart),
                   ('par_mois', lambda m: str(m.get('debut') or '')[:7] or None)):
        G = collections.defaultdict(list)
        for t in R:
            k = f(t[0])
            if k:
                G[k].append(t)
        doc[cle] = {k: bilan(v) for k, v in sorted(G.items())}
    return doc


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    with open(os.path.join(racine, RESULTATS), encoding='utf-8') as f:
        src = json.load(f)
    doc = etudier(src.get('matchs') or [])
    doc = dict({'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 723,
                'donnees_du': src.get('genere_le'),
                'regle': ("Par circuit : log loss du premier − log loss du dernier (% affiché). Dernier meilleur si ≥ 1 000 "
                          "matchs et ≥ 2 erreurs types ; premier meilleur si ≤ −2 erreurs types ; sinon pas de différence "
                          "établie. Rien ne change dans l'algo ni sur le site.")}, **doc)
    with open(os.path.join(racine, SORTIE), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
