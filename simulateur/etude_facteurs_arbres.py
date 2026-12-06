#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_facteurs_arbres.py — LES ARBRES (« MODÈLE COMPLET ») CONTRE LES FACTEURS GARDÉS, CIRCUIT PAR CIRCUIT
(06/12/2026, paquet 724, Lucas : « Oui fais le paquet pour améliorer l'algo »).

POURQUOI. L'étude 721 a désigné, circuit par circuit, les groupes de facteurs à garder. Mais en production la partie
« service » des facteurs est donnée par le modèle complet (arbres appris sur toutes les variables de tous les groupes,
facteurs.py, adopté le 28/10 sur 6 semaines de matchs) ; les groupes ne règlent plus que les aces et les balles de
break. Avant d'appliquer les listes de 721, il faut savoir, circuit par circuit, si les arbres font mieux qu'elles.

MÊMES DONNÉES, MÊMES LIGNES ET MÊME DÉCOUPAGE QUE L'ÉTUDE 721 (etude_facteurs_circuits.lignes_feuilles) : appris sur
2023–2024 (Challenger : 2024), jugé une seule fois depuis le 01/01/2025. Trois configurations par circuit, les aces et
les balles de break venant toujours des groupes gardés (721) du circuit :
  G  « groupes gardés » : service, aces, balles de break des groupes gardés du circuit (régression logistique) ;
  AC « arbres communs » : service = arbres appris sur les trois circuits (comme la production) ;
  AP « arbres propres » : service = arbres appris sur le seul circuit.
RÈGLE ÉCRITE LE 06/12/2026, AVANT TOUT RÉSULTAT : sur chaque circuit, G est la référence. Des arbres (AC ou AP)
remplacent G sur ce circuit seulement s'ils font mieux sur le vainqueur de la simulation pure d'au moins 0,001 par match
ET de 2 erreurs types, positivement en 2025 et en 2026 ; si les deux passent, celui au plus grand gain. Sinon G.
Le choix part en production par le paquet 724 (décision de Lucas du 06/12), avec la règle de retrait cumulée.
Arbres propres retenus sur un circuit : ré-appris UNE fois sur TOUTES les lignes du circuit (2023 → aujourd'hui), FIGÉS
dans simulateur/facteurs_arbres_circuits.json et lus par les pronostics ; la règle de retrait (facteurs.py, chaque lundi)
les compare aux groupes gardés sur les nouveaux matchs. Les relancer avec ce script (--final) quand on le décide.

Rapport public : simulateur/rapport_facteurs_arbres.json (comptes et moyennes, aucun nom).
Usage : python simulateur/etude_facteurs_arbres.py /tmp/sackmann . /tmp/mcp
"""
import datetime as dt
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import etude_facteurs_circuits as EFC  # noqa: E402

SORTIE = os.path.join(ICI, 'rapport_facteurs_arbres.json')
FIGES = os.path.join(ICI, 'facteurs_arbres_circuits.json')
MARGE, MIN_ET = 0.001, 2.0


def choisir(gains):
    """gains : {'AC': mesures, 'AP': mesures} (V de chaque arbre CONTRE G) → 'G', 'AC' ou 'AP'."""
    ok = []
    for k, m in gains.items():
        V = (m or {}).get('V') or {}
        an = V.get('par_annee') or {}
        if ((V.get('gain') or 0) >= MARGE and (V.get('erreurs_types') or 0) >= MIN_ET
                and all((an.get(a) or 0) > 0 for a in ('2025', '2026'))):
            ok.append((V['gain'], k))
    return max(ok)[1] if ok else 'G'


def comparer(F, J, c_ref, c_test):
    _, _, v0 = F._vainqueur(J, c_ref)
    _, ok1, v1 = F._vainqueur(J, c_test)
    m = EFC.mesures({'vainqueur': [(str(x['jour']), F._ll_v(a), F._ll_v(b)) for x, a, b in zip(J, v0, v1)]}, None)
    m['brier'] = {'reference': round(sum((1 - p) ** 2 for p in v0) / len(v0), 5),
                  'test': round(sum((1 - p) ** 2 for p in v1) / len(v1), 5)}
    return m


def figer(F, lignes):
    """Arbres propres des circuits choisis (rapport_facteurs_arbres.json), appris sur toutes leurs lignes, figés."""
    with open(SORTIE, encoding='utf-8') as f:
        choix = {c: v['choix'] for c, v in json.load(f)['circuits'].items()}
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 724, 'circuits': {}}
    for c in EFC.CIRCUITS:
        if choix.get(EFC.NOM[c]) != 'AP':
            continue
        T = [x for x in lignes if x['circuit'] == c]
        t = time.time()
        m = F.apprendre_complet(T)
        doc['circuits'][c] = {'matchs': len(T), 'du': str(min(x['jour'] for x in T)), 'au': str(max(x['jour'] for x in T)),
                              'modele': {k: m[k] for k in ('pas', 'arbres', 'variables', 'reglages')}}
        print(f"arbres propres {EFC.NOM[c]} figés sur {len(T)} matchs ({round(time.time() - t)} s)", flush=True)
    with open(FIGES, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    return 0


def main(argv):
    archive = argv[1] if len(argv) > 1 else '/tmp/sackmann'
    racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
    mcp = argv[3] if len(argv) > 3 else '/tmp/mcp'
    os.environ['FE_ARCHIVE'] = '1'
    import facteurs as F
    with open(os.path.join(ICI, 'rapport_facteurs_circuits.json'), encoding='utf-8') as f:
        r721 = json.load(f)
    gardes = {c: r721['circuits'][EFC.NOM[c]]['gardes'] for c in EFC.CIRCUITS}
    lignes = EFC.lignes_feuilles(F, archive, racine, mcp)
    if '--final' in argv:
        return figer(F, lignes)
    A_tout = [x for x in lignes if x['jour'] < EFC.COUPURE]
    t = time.time()
    m_commun = F.apprendre_complet(A_tout)
    print(f"arbres communs appris ({round(time.time() - t)} s)", flush=True)
    res = {}
    for c in EFC.CIRCUITS:
        T = [x for x in lignes if x['circuit'] == c]
        A = [x for x in T if x['jour'] < EFC.COUPURE]
        J = [x for x in T if x['jour'] >= EFC.COUPURE]
        cg = F.apprendre(A, gardes[c])
        reste = {k: v for k, v in cg.items() if k != 'service'}
        t = time.time()
        m_propre = F.apprendre_complet(A, m_commun['variables'])
        gains = {'AC': comparer(F, J, cg, dict(reste, _arbres_service=m_commun)),
                 'AP': comparer(F, J, cg, dict(reste, _arbres_service=m_propre))}
        choix = choisir(gains)
        res[EFC.NOM[c]] = {'matchs': {'apprentissage': len(A), 'jugement': len(J)}, 'groupes_gardes': gardes[c],
                           'arbres_communs_contre_groupes': gains['AC'], 'arbres_propres_contre_groupes': gains['AP'],
                           'choix': choix}
        print(f"== {EFC.NOM[c]} : AC {gains['AC']['V']['gain']} ({gains['AC']['V']['erreurs_types']} ET) · "
              f"AP {gains['AP']['V']['gain']} ({gains['AP']['V']['erreurs_types']} ET) → {choix} ({round(time.time() - t)} s)",
              flush=True)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 724,
           'regle': ("Par circuit, référence = groupes gardés (721). Arbres communs ou propres au circuit retenus seulement "
                     "s'ils gagnent ≥ 0,001 et ≥ 2 erreurs types sur le vainqueur, positivement en 2025 et en 2026."),
           'circuits': res}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
