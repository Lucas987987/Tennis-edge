#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_sans_sackmann_td.py — paquet 612 (01/12/2026, Lucas : « fais le 1 »). Suite de l'étude 592 (verdict : « garder
l'archive », C pire en Elo résultats ATP, WTA et Challenger, et en Elo service / retour WTA et Challenger).

IDÉE : le trou de C vient surtout de l'historique d'avant 2023. Les résultats tennis-data (historique/tennis_data.csv.gz,
ATP depuis 2010, WTA depuis 2018 ; vainqueur, perdant, surface, tournoi) peuvent remplir ce trou pour l'ATP et la WTA,
sans l'archive Sackmann. Ils n'ont NI statistiques de service NI Challenger : ils ne peuvent aider que l'Elo RÉSULTATS
de l'ATP et de la WTA. (L'Elo service / retour attendra le rattrapage TennisApi ATP/WTA 2018 → 2024 en cours.)

RÈGLE ÉCRITE LE 01/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  B (en place) et C (sans l'archive) : exactement ceux de l'étude 592 (etude_sans_sackmann.historiques).
  C' (candidat) : C + les résultats tennis-data ATP et WTA d'AVANT le 01/01/2023 (après, nos feuilles y sont déjà).
    Noms tennis-data (« Nadal R. ») reliés aux joueurs connus de nos feuilles et de nos résultats ITF par la règle de
    production (backtest_pronostic.lire_tennis_data, homonymes de l'autre circuit écartés) ; un nom inconnu devient un
    joueur à part (backtest_pronostic.cle_nouveau) ; un nom ambigu ou illisible fait écarter le match. Surface et grand
    chelem lus dans tennis-data ; pas de part des jeux ni de statistiques.
  Matchs jugés, périodes (P1 01/01–31/08/2025, P2 01/09/2025–31/05/2026), filtre sur B seulement : ceux de l'étude 592.
  Mesure : log loss du vainqueur, Elo RÉSULTATS seulement (Elo de production, elo.de_production).
  Décision, circuit par circuit (au moins 1 000 matchs jugés dans CHAQUE période) : C' « pas pire » que B si son écart
  ne dépasse pas 0,001 sur P1 ET sur P2. Verdict :
    • ATP et WTA pas pires → « tennis-data remplace l'archive pour l'Elo résultats ATP/WTA » ;
    • sinon → « garder l'archive » (le rapport dit où C' perd).
  Le Challenger est mesuré pour information : tennis-data ne le couvre pas, C' n'y change que par ricochet.
Aucune cote (les colonnes de prix de tennis-data ne sont pas lues). Seuls des comptes et des log loss sont affichés.

Usage : python simulateur/etude_sans_sackmann_td.py /tmp/sackmann [racine]
Sortie : simulateur/rapport_sans_sackmann_td.json
"""
import csv
import datetime as dt
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import donnees  # noqa: E402
import elo as E  # noqa: E402
import etude_nos_donnees_2023 as EN  # noqa: E402
import etude_sans_sackmann as ES  # noqa: E402

FIN_TD = dt.date(2023, 1, 1)
CIRCUITS_TD = ('ATP', 'WTA')
GRAND_CHELEM = re.compile(r'australian open|french open|roland garros|wimbledon|us open', re.I)
SORTIE = os.path.join(ICI, 'rapport_sans_sackmann_td.json')


def lire_td(chemin, fin=FIN_TD):
    """[{date, circuit, vainqueur, perdant, surface, gc}] tennis-data ATP/WTA d'avant `fin` (sans les colonnes de prix)."""
    out = []
    try:
        with gzip.open(chemin, 'rt', encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                try:
                    d = dt.date.fromisoformat(r['date'])
                except (KeyError, ValueError):
                    continue
                if d >= fin or r.get('circuit') not in CIRCUITS_TD or not r.get('vainqueur') or not r.get('perdant'):
                    continue
                out.append({'date': d, 'circuit': r['circuit'], 'vainqueur': r['vainqueur'], 'perdant': r['perdant'],
                            'surface': donnees.SURFACES.get(str(r.get('surface') or '').lower(), 'Hard'),
                            'gc': bool(GRAND_CHELEM.search(r.get('tournoi') or ''))})
    except OSError:
        pass
    return out


def evenements_td(td, F, itf, cle):
    """(événements, comptes) : les résultats tennis-data reliés aux clés de nos joueurs (règle de production)."""
    import backtest_pronostic as BP
    noms, sexe = {}, {}
    for m in list(F) + list(itf):
        for n in (m.get('nom_g'), m.get('nom_p')):
            k = cle(n)
            if k:
                noms.setdefault(k, n)
                sexe.setdefault(k, BP.sexe_de_circuit(m.get('circuit')))
    idx = BP.index_td(noms, sexe)
    ev, cpt = [], {'relie': 0, 'nouveau': 0, 'ambigu': 0, 'illisible': 0, 'ecartes': 0}
    for i, r in enumerate(td):
        ks = []
        for nm in (r['vainqueur'], r['perdant']):
            k, etat = BP.lire_tennis_data(idx, nm, r['circuit'])
            if k is None and etat == 'absent':
                k, etat = BP.cle_nouveau(nm, r['circuit']), 'nouveau'
            cpt[etat] = cpt.get(etat, 0) + 1
            ks.append(k)
        g, p = ks
        if not g or not p or g == p:
            cpt['ecartes'] += 1
            continue
        ev.append((r['date'], (0, i), g, p, r['circuit'], r['surface'], r['gc'], None, None))
    return ev, cpt


def decider(cp):
    detail, perd, assez = {}, [], []
    for c in EN.CIRCUITS:
        a, b = (cp.get('P1') or {}).get(c), (cp.get('P2') or {}).get(c)
        if not a or not b or a['n'] < ES.N_MIN or b['n'] < ES.N_MIN:
            detail[c] = 'pas assez de matchs jugés'
            continue
        pire = a['ecart'] > ES.SEUIL or b['ecart'] > ES.SEUIL
        detail[c] = "C' pire" if pire else "C' pas pire"
        if c in CIRCUITS_TD:
            assez.append(c)
            if pire:
                perd.append(c)
    if len(assez) < len(CIRCUITS_TD):
        return 'pas assez de matchs : rien ne change', detail
    if perd:
        return "garder l'archive (C' pire : " + ', '.join(perd) + ')', detail
    return "tennis-data remplace l'archive pour l'Elo résultats ATP/WTA", detail


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    S = donnees.charger(archive, 2016)
    F = EN.feuilles_toutes(racine)
    if not S or not F:
        print('::error::archive ou feuilles absentes')
        return 1
    import backtest_pronostic as BP
    itf = BP.resultats_itf(racine, {f.get('id') for f in F if f.get('id')})
    alias = EN.alias_communs(racine, S, F)
    cle = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    lien = EN.apparier(S, F, cle)
    Q, _ = EN.requetes(S, F, lien, cle)
    Q = ES.juges(Q)
    B, C = ES.historiques(S, F, itf, lien, cle)
    td = lire_td(os.path.join(racine, 'historique', 'tennis_data.csv.gz'))
    T, cpt = evenements_td(td, F, itf, cle)
    C2 = sorted(C + T, key=lambda e: (e[0], e[1]))
    print(f"Historique B : {len(B)} · C : {len(C)} · C' : {len(C2)} (tennis-data : {len(T)} matchs ajoutés sur {len(td)} ; "
          f"noms reliés {cpt['relie']}, nouveaux {cpt['nouveau']}, ambigus {cpt['ambigu']}, illisibles {cpt['illisible']}) "
          f"· matchs jugés : {len(Q)}", flush=True)
    rb = EN.rejouer_elo(B, Q, racine)
    comp = {"C (592)": ES.comparer(Q, rb, EN.rejouer_elo(C, Q, racine)),
            "C' (C + tennis-data)": ES.comparer(Q, rb, EN.rejouer_elo(C2, Q, racine))}
    verdict, detail = decider(comp["C' (C + tennis-data)"])
    for nom, cp in comp.items():
        print(f'— Elo résultats, {nom} (log loss B → candidat, écart candidat − B)')
        for per in ('P1', 'P2'):
            for c, v in (cp.get(per) or {}).items():
                print(f"  {per} {c:3s} n={v['n']:6d}  {v['ll_B']:.4f} → {v['ll_C']:.4f}  ({v['ecart']:+.4f} ± {v['erreur_type']})")
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 612,
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(), 'matchs_juges': len(Q),
           'historique_B': len(B), 'historique_C': len(C), 'historique_C_td': len(C2), 'tennis_data': cpt,
           'comparaison': comp, 'verdict': verdict, 'detail': detail}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
