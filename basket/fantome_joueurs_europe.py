#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/fantome_joueurs_europe.py — paquet 1200 (30/12/2026, Lucas : « on fait tout »). LE FANTÔME DES JOUEURS EUROLEAGUE
ET EUROCUP : le même contrôle de bout en bout que le fantôme NBA (1154/1176), pour l'Europe, dont les tables « au moins N »
ont beaucoup changé (1173, 1174, 1184, 1191). Il vérifie sur les VRAIS matchs ce que la fiche joueur annonce, telle que la
page la lit (fourchettes, % « au moins N » propres au joueur). Ça ne change pas l'algo. 100 % privé (coffre R2
prive/europe/…) ; le journal GitHub Actions (public) ne reçoit que des NOMBRES d'ensemble.

RÈGLE ÉCRITE AVANT LE CODE (30/12/2026 — elle ne change plus), comme 1154 sauf :
  1. MOMENT : chaque match EuroLeague ou EuroCup à venir est figé UNE SEULE FOIS, au premier passage des prévisions
     européennes où le document a moins de 3 heures et où le match commence dans les 4 h 30 (la règle du radar Europe,
     1076 ; l'Europe n'a pas de rapport officiel des blessures).
  2. CE QUI EST FIGÉ : points, rebonds, passes, tirs à 3 points réussis, tirs à 2 points réussis — comme 1154 (valeur
     centrale, fourchettes, table « au moins N » pour N = arrondi(centre) − 2 … + 2, lue comme la page, source notée).
  3. JUGÉ sur la feuille du match (joueurs ayant joué au moins 1 minute), écarté sans feuille 12 jours après.
  4. BILAN par compétition et par statistique, saison en cours (septembre → juin) : mêmes chiffres et même règle de
     conclusion que 1154 (rien avant 300 joueurs jugés ; « écart net » à 2 erreurs types ; un écart net ouvre une étude).
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, 'nba')):
    if d not in sys.path:
        sys.path.insert(0, d)
import fantome_joueurs_nba as FN  # noqa: E402 — figer, juger, bilan : les outils du fantôme NBA (lus, jamais modifiés)
import radar_reperes_europe as RE  # noqa: E402 — moment et feuilles de l'Europe
import radar_reperes_nba as R  # noqa: E402

PAQUET = 1200
STATS = ('points', 'rebonds', 'passes', 't3_reussis', 't2_reussis')
PREFIXE = 'prive/europe/fantome_joueurs/'
CLE_BILAN = 'prive/europe/fantome_joueurs_bilan.json'
NOMS = {'E': 'EuroLeague', 'U': 'EuroCup'}


def mois_de_saison(maintenant):
    a = maintenant.year if maintenant.month >= 8 else maintenant.year - 1
    return [f'{a}-{m:02d}' for m in (9, 10, 11, 12)] + [f'{a + 1}-{m:02d}' for m in range(1, 7)]


def questions(doc, comp):
    return (doc.get('questions_comp') or {}).get(comp) or {}


def figer(m, Q, quand):
    J = {}
    for camp in ('dom', 'ext'):
        for j in (m.get('joueurs') or {}).get(camp) or []:
            if not j.get('id'):
                continue
            L = {s: v for s in STATS if (v := FN.ligne_du_joueur(j, Q, s)) is not None}
            if L:
                J[j['id']] = L
    return {'debut': m['debut'], 'fige': quand, 'comp': m.get('comp'), 'j': J}


def ligne_journal(comp, s, b):
    t = FN.ligne_journal(s, b)
    return t.replace('Fantôme joueurs NBA', f'Fantôme joueurs {NOMS.get(comp, comp)}', 1)


def passage(cf, maintenant=None, journal=print):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    quand = maintenant.isoformat(timespec='seconds')
    doc = R._json(cf, RE.CLE_DOC)
    if not doc.get('matchs'):
        journal('Fantôme joueurs Europe : prévisions absentes du coffre, rien fait')
        return 'attente'
    mois = mois_de_saison(maintenant)
    docs = {m: FN.lire(cf, f'{PREFIXE}{m}.json') for m in mois}
    deja = {mid for D in docs.values() for mid in D}
    reels = RE.reels(doc)
    change, nj = set(), 0
    for m, D in docs.items():
        k = FN.juger(D, reels, maintenant)
        if k:
            nj += k
            change.add(m)
    nf = 0
    for m in RE.a_examiner(doc, maintenant, deja):
        f = figer(m, questions(doc, m.get('comp')), quand)
        if not f['j']:
            continue
        mo = str(m['debut'])[:7]
        docs.setdefault(mo, {})[m['id']] = f
        change.add(mo)
        nf += 1
    for mo in sorted(change):
        cf.put(f'{PREFIXE}{mo}.json', json.dumps(docs[mo], ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
               content_type='application/json; charset=utf-8')
    tous = [f for D in docs.values() for f in D.values()]
    sauve, FN.STATS = FN.STATS, STATS                        # le bilan NBA, sur les statistiques de l'Europe
    try:
        B = {c: FN.bilan([f for f in tous if f.get('comp') == c]) for c in RE.COMPS}
    finally:
        FN.STATS = sauve
    cf.put(CLE_BILAN, json.dumps({'maj': quand, 'paquet': PAQUET, 'bilan': B}, ensure_ascii=False).encode('utf-8'),
           content_type='application/json; charset=utf-8')
    journal(f"Fantôme joueurs Europe : {len(tous)} matchs figés (dont {nf} à ce passage), "
            f"{sum(1 for f in tous if f.get('juge'))} jugés, {sum(1 for f in tous if f.get('ecarte'))} écartés ; "
            f"jugés à ce passage : {nj}")
    for c in RE.COMPS:
        for s in STATS:
            journal(ligne_journal(c, s, B[c][s]))
    return 'ok'


def main(argv):
    args = argv[1:]
    cf = R.Dossier(args[args.index('--local') + 1]) if '--local' in args else R.PO._coffre()
    if cf is None:
        print('::warning::fantôme des joueurs Europe : coffre R2 indisponible, rien fait')
        return 0
    try:
        passage(cf)
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement
        print(f'::warning::fantôme des joueurs Europe : erreur {type(x).__name__}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
