#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/fantome_direct_nba.py — paquet 1180 (29/12/2026, Lucas : « oui, mets un fantôme »). LE FANTÔME DU DIRECT NBA.

But : vérifier sur les vrais matchs de la saison ce qu'annonce l'estimation « au moins N » en direct de la page (modèle
1179, basket/nba/etude_direct_nba.py). Ça ne change rien tout seul : un écart net ouvre une étude, avec sa règle écrite
avant. 100 % privé : coffre R2 (prive/nba/…) ; le journal GitHub Actions est PUBLIC et ne reçoit que des nombres
d'ensemble (jamais un joueur, jamais un match).

RÈGLE ÉCRITE AVANT LE CODE (29/12/2026 — elle ne change plus)
=============================================================
  1. REJEU EXACT : le modèle publié (fichier figé de 1179) rejoué sur le jeu par jeu des matchs joués (même reconstruction,
     mêmes 7 instantanés, mêmes questions N = cur + 1… entre 5 et 95 %, 6 au plus). La valeur d'avant-match est celle des
     joueurs v2 (coefficients figés), comme sur la page.
  2. DEUX BILANS par statistique branchée : « depuis le branchement » (matchs du 30/12/2026 et après) et « saison »
     (2026-27 entière, pour information). Tranches de 10 % : % annoncé moyen et fréquence réelle ; pire écart (tranches d'au
     moins 200 questions), au global et à chaque moment (début, milieu, fin).
  3. VERDICT (depuis le branchement seulement) : rien avant 1 000 joueurs jugés ; ensuite « écart net » si une tranche d'au
     moins 200 questions s'écarte de plus de 3 points (critère de 1179), sinon « conforme ».
  4. Au plus une fois par jour (le bilan du coffre a moins de 20 heures : rien n'est refait).
"""
import datetime as dt
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_direct_nba as DN  # noqa: E402

PAQUET = 1180
CLE_BILAN = 'prive/nba/fantome_direct_bilan.json'
DEPUIS = '2026-12-30'
CONCLURE = 1000
HEURES = 20


def bilans(rows, X):
    A = DN.tableaux(rows)
    jours = np.repeat(np.array([x.get('jour', '') for x in rows]), 7)
    P = X['minutes_modele']['P']
    mr = DN.v_minutes_restantes(P, A['m0'], A['mj'], A['r'], A['fautes'], A['ecart'])
    out = {}
    for st, Sm in (X.get('modele') or {}).get('stats', {}).items():
        S = DN.de_stat(A, st)
        mu = DN.v_attendu(Sm['p'], S['s0'], A['m0'], S['cur'], A['mj'], A['r'], mr)
        b = {}
        for nom, masque in (('depuis', (jours >= DEPUIS) & (A['saison'] == 2026)), ('saison', A['saison'] == 2026)):
            p, y, o = DN.questions(A, S, Sm, mu, masque)
            cas = int(len(np.unique(A['ligne'][o])))
            g = DN.fiabilite(p, y)
            mom = {n: DN.fiabilite(p[np.isin(A['k'][o], ks)], y[np.isin(A['k'][o], ks)]) for n, ks in DN.MOMENTS}
            pire = max([g['pire_ecart']] + [x['pire_ecart'] for x in mom.values()])
            b[nom] = {'joueurs': cas, 'questions': g['questions'], 'tranches': g['tranches'], 'pire_ecart': pire,
                      'moments': {n: x['pire_ecart'] for n, x in mom.items()}}
        d = b['depuis']
        d['verdict'] = (f"en cours ({d['joueurs']}/{CONCLURE})" if d['joueurs'] < CONCLURE
                        else ('écart net' if d['pire_ecart'] > DN.SEUIL_ECART else 'conforme'))
        out[st] = b
    return out


def ligne_journal(st, b):
    d, s = b['depuis'], b['saison']
    return (f"Fantôme direct NBA · {st} : depuis le branchement {d['joueurs']} joueurs, {d['questions']} questions, pire écart "
            f"{d['pire_ecart']:.1f} pts · {d['verdict']} · saison {s['joueurs']} joueurs, pire écart {s['pire_ecart']:.1f} pts")


def passage(cf, maintenant=None, journal=print, rows=None):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    try:
        ancien = json.loads(cf.get(CLE_BILAN) or b'{}')
    except Exception:  # noqa: BLE001
        ancien = {}
    if ancien.get('maj'):
        t = dt.datetime.fromisoformat(ancien['maj'])
        if maintenant - t < dt.timedelta(hours=HEURES):
            return 'deja'
    with open(DN.SORTIE, encoding='utf-8') as f:
        X = json.load(f)
    rows = rows if rows is not None else DN.donnees(journal=lambda *_: None)
    B = bilans(rows, X)
    cf.put(CLE_BILAN, json.dumps({'maj': maintenant.isoformat(timespec='seconds'), 'paquet': PAQUET, 'bilan': B},
                                 ensure_ascii=False).encode('utf-8'), content_type='application/json; charset=utf-8')
    for st, b in B.items():
        journal(ligne_journal(st, b))
    return 'ok'
