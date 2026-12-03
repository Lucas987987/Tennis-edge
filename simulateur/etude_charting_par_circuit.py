#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_charting_par_circuit.py — LE MATCH CHARTING (PREMIER COUP, RETOUR, DUEL, ÉCHANGES), REFAIT SUR L'ATP SEUL ET SUR
LA WTA SEULE (03/12/2026, paquet 674, audit « circuits indépendants »).

D'OÙ VIENT LA QUESTION. etude_charting.py (rapport_charting_couverture.json) puis etude_charting_atp_wta.py
(rapport_charting_atp_wta.json) ont appris UNE régression commune (tous circuits + ITF, puis ATP + WTA ensemble) sur
2024 et l'ont jugée globalement sur les matchs couverts de 2025 →, dans un échantillon plafonné à 16 000 matchs.
Chiffres par circuit publiés alors, sans erreur type : ATP +0,00105 (770 matchs), WTA +0,0016 (731), Challenger
−0,0014 (1 041). Défauts relevés par l'audit et corrigés ici : (1) circuits mélangés ; (2) Elo « de recherche » figé
pendant le tournoi ; (3) périodes courtes ; (4) plafond d'échantillon.

CE QUE FAIT L'ÉTUDE.
  VARIABLES : les quatre écarts de etude_charting.VARIABLES (les mêmes que charting_atp_wta.VARIABLES), lus par
  charting.py et construits par pistes_observations.observations — rien n'est recopié. Relevés strictement antérieurs
  à la date du match. « Couvert » = les deux joueurs ont au moins un match relevé avant le match (définition d'origine).
  BASE et TÉMOIN : ceux de etude_evolutions_par_circuit.py (importés) — Elo DE PRODUCTION mis à jour après chaque
  match, pente Grand Chelem du circuit, « changement de surface » et « retour d'absence » de la production ; témoin
  z_T = z_base + γ · (logit simulation service–retour − z_base), γ appris sur les matchs couverts du circuit.
  CANDIDAT : z_T réappris + Σ β_j · x_j (les quatre écarts ; ridge 1,0 sur les β standardisés, comme à l'origine).

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  CHAQUE CIRCUIT SEUL : ATP appris sur ses seuls matchs couverts 2018–2022 et jugé UNE SEULE FOIS sur ses seuls matchs
  couverts 2023 → juin 2026 ; WTA de même. Le Match Charting existe sur toute la période : le découpage habituel tient.
  Le Challenger ('CH') est LAISSÉ DE CÔTÉ, décidé avant tout calcul : il n'est couvert qu'à 29 % (échantillon non
  aléatoire) et l'étude d'origine y était négative ; il n'est ni appris ni jugé ici, seule sa couverture est publiée.
  Mesure : gain de log loss par match couvert du candidat sur le témoin (témoin − candidat), sur TOUS les matchs
  couverts jugés du circuit.
  RETENU sur un circuit seulement si, à la fois : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match ;
  gain de plus de 2 erreurs types ; même sens dans l'autre sens (témoin et candidat réappris sur 2023 → juin 2026,
  appliqués à 2018–2022 : le candidat y gagne aussi).
  ERREUR TYPE retenue pour la règle : la plus grande des deux — par match, et par semaine ISO ; les deux sont publiées.
  Matchs jugés : tableau principal, sans abandon ni forfait, sans compétition par équipes ; AUCUN plafond d'échantillon.
  L'ITF ne sert que de donnée (profils service–retour, Elo), jamais jugé.
  POUR INFORMATION SEULEMENT (ne décide rien) : le même jugement quand le témoin est la base seule (sans la
  simulation) ; la couverture par circuit et par période.
  Un circuit retenu ne vaudrait que pour ses matchs couverts (non aléatoires) et serait proposé à Lucas comme modèle
  fantôme sur ce seul circuit. Rien n'entre dans l'algo par ce paquet.
Aucune cote, aucun nom de joueur : seuls des comptes, des coefficients et des log loss.
CONSTAT DU 03/12/2026, APRÈS LE CALCUL (la règle et le jugement n'ont pas bougé) : le dossier Match Charting fourni
n'avait ni stats-ReturnOutcomes ni stats-Rally. charting.py rend alors 0 pour le retour et les échanges, donc aussi pour
le duel : seul l'écart de premier coup a été réellement testé. Le script le détecte, l'imprime et l'écrit au rapport
(variables_sans_donnee_non_testees) ; l'étude est à relancer telle quelle avec le dossier complet.

Usage : python simulateur/etude_charting_par_circuit.py /tmp/sackmann . --mcp /tmp/mcp [--lignes /tmp/x.pkl]
Sortie : simulateur/rapport_charting_par_circuit.json
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_evolutions_par_circuit as EV  # noqa: E402  (base de production, témoin, ajustement, règle)

PAQUET = 674
CIRCUITS = ('ATP', 'WTA')
LAISSE_DE_COTE = ('CH',)
DEBUT, COUPURE, FIN = EV.DEBUT, EV.COUPURE, EV.FIN
MIN_JUGES, MARGE, ERREURS_TYPES = EV.MIN_JUGES, EV.MARGE, EV.ERREURS_TYPES
SORTIE = os.path.join(ICI, 'rapport_charting_par_circuit.json')
ANCIENS = {'ATP': {'gain': 0.00105, 'matchs_juges': 770}, 'WTA': {'gain': 0.0016, 'matchs_juges': 731},
           'CH': {'gain': -0.0014, 'matchs_juges': 1041}}


def variables():
    """Les quatre écarts de l'étude d'origine (import, pas de copie) ; l'étude ATP/WTA doit avoir les mêmes."""
    import charting_atp_wta as CAW
    import etude_charting as EC
    if list(CAW.VARIABLES) != list(EC.VARIABLES):
        raise ValueError('les deux études d’origine ne portent plus sur les mêmes variables')
    return list(EC.VARIABLES)


def couvert(r):
    return bool(r.get('couvert'))


def couverture(L):
    """{circuit: {période: {matchs, couverts, %}}} — publiée pour les trois circuits, ne décide rien."""
    out = {}
    for c in CIRCUITS + LAISSE_DE_COTE:
        out[c] = {}
        for nom, a, b in (('2018_2022', DEBUT, COUPURE), ('2023_2026', COUPURE, FIN)):
            R = [r for r in L if r['c'] == c and a <= r['d'] < b]
            k = sum(couvert(r) for r in R)
            out[c][nom] = {'matchs': len(R), 'deux_joueurs_couverts': k,
                           'couverture_pct': round(100 * k / len(R), 1) if R else None}
    return out


def fichiers_absents(mcp):
    """Fichiers du Match Charting que charting.py lit et qui manquent dans le dossier (une variable bâtie sur un
    fichier absent vaut 0 partout : elle n'est alors pas testée)."""
    import charting as CH
    return [f'charting-{s}-{n}.csv' for s in ('m', 'w') for n in CH.FICHIERS
            if not os.path.exists(os.path.join(mcp, f'charting-{s}-{n}.csv'))]


def variables_sans_donnee(L, V=None):
    """Variables nulles sur toutes les lignes couvertes des circuits étudiés : non testées."""
    V = V or variables()
    R = [r for r in L if r['c'] in CIRCUITS and couvert(r)]
    return [v for v in V if not any(abs(r['x'][v]) > 1e-12 for r in R)]


def analyser(L, V=None):
    """{circuit: jugement} — ATP et WTA, chacun appris et jugé sur ses seuls matchs couverts."""
    V = V or variables()
    cols = ['x:' + v for v in V]
    out = {}
    for c in CIRCUITS:
        A, J = EV.bloc(L, c, DEBUT, COUPURE, couvert), EV.bloc(L, c, COUPURE, FIN, couvert)
        if A['n'] < 50 or J['n'] < 50:
            out[c] = {'matchs_appris': A['n'], 'matchs_juges': J['n'], 'note': 'trop peu de matchs couverts',
                      'retenu': False, 'raisons': ['trop peu de matchs couverts']}
            continue
        B = EV.juger_lineaire(A, J, cols)
        B['matchs_juges'] = J['n']
        B['log_loss_base_2023_2026'] = round(float(EV.pertes(J['z'], J['y']).mean()), 5)
        s = EV.juger_lineaire(A, J, cols, cols_t=[])
        B['information_temoin_sans_simulation'] = {
            'parametres_appris_2018_2022': s['parametres_appris_2018_2022'],
            **{k: s['jugement_2023_2026'].get(k) for k in ('matchs', 'gain', 'erreur_type')},
            'sens_inverse_gain': s['sens_inverse']['gain_sur_2018_2022'].get('gain'), 'ne_decide_rien': True}
        out[c] = B
    return out


def main(argv):
    if '--mcp' not in argv:
        argv = list(argv) + ['--mcp', '/tmp/mcp']
    V = variables()
    L, meta = EV.lire_ou_construire(argv, tuple(V))
    if not L or 'x' not in L[0]:
        print('::error::aucune ligne avec les variables Match Charting')
        return 1
    R, cv = analyser(L, V), couverture(L)
    absents, nulles = fichiers_absents(argv[argv.index('--mcp') + 1]), variables_sans_donnee(L, V)
    if nulles:
        print(f"ATTENTION : variables sans donnée (nulles partout), non testées : {nulles} ; fichiers absents : {absents}")
    retenus = []
    for c in CIRCUITS:
        B = R[c]
        print(f"== {EV.NOM_CIRCUIT[c]} : couverts appris {B.get('matchs_appris')}, couverts jugés {B.get('matchs_juges')} "
              f"(couverture {cv[c]['2018_2022']['couverture_pct']} % puis {cv[c]['2023_2026']['couverture_pct']} %)")
        if 'jugement_2023_2026' not in B:
            continue
        j, i = B['jugement_2023_2026'], B['sens_inverse']['gain_sur_2018_2022']
        print(f"  match charting : gain {EV.fr(j.get('gain'))} ± {EV.fr(j.get('erreur_type'))} · sens inverse {EV.fr(i.get('gain'))} "
              f"± {EV.fr(i.get('erreur_type'))} · retenu : {B['retenu']} {B['raisons']}")
        s = B['information_temoin_sans_simulation']
        print(f"  (information, témoin sans simulation : {EV.fr(s['gain'])} ± {EV.fr(s['erreur_type'])})")
        if B['retenu']:
            retenus.append(EV.NOM_CIRCUIT[c])
    print(f"== Challenger laissé de côté (couverture {cv['CH']['2018_2022']['couverture_pct']} % puis "
          f"{cv['CH']['2023_2026']['couverture_pct']} %)")
    verdict = (('retenu par la règle sur ses matchs couverts, proposé à Lucas comme modèle fantôme : ' + ', '.join(retenus)) if retenus
               else "rien de retenu : le Match Charting ne passe la règle ni sur l'ATP seul ni sur la WTA seule ; l'algo ne change pas")
    if nulles:
        verdict += (f" — ÉTUDE INCOMPLÈTE : {len(nulles)} variable(s) sur {len(V)} sans donnée dans le dossier fourni "
                    f"({', '.join(nulles)}) ; seules les autres ont été réellement testées, la question reste ouverte pour "
                    "celles-ci")
    print('Verdict :', verdict)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': 'RÈGLE ÉCRITE' + __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].rstrip(),
           'source': ('Match Charting Project, Jeff Sackmann et contributeurs, CC BY-NC-SA 4.0 ; archive Sackmann, même '
                      'licence ; usage non commercial et attribution requis'),
           'periodes': {'appris': [DEBUT.isoformat(), COUPURE.isoformat()], 'juge': [COUPURE.isoformat(), FIN.isoformat()]},
           'base': ("Elo de production (elo.de_production) mis à jour après chaque match, pente Grand Chelem du circuit, "
                    "signaux « changement de surface » et « retour d'absence » de la production"),
           'temoin': 'base + γ · (logit de la simulation service–retour simple − base), γ appris sur les matchs couverts du circuit',
           'variables': V, 'variables_sans_donnee_non_testees': nulles, 'fichiers_match_charting_absents': absents,
           'construction': meta, 'couverture': cv,
           'challenger': ("laissé de côté, décidé avant tout calcul : couverture faible et non aléatoire, étude d'origine "
                          "négative ; ni appris ni jugé"),
           'avertissement': ("Les matchs couverts ne sont pas un échantillon aléatoire : un gain mesuré sur eux ne se "
                             "généralise pas aux autres matchs."),
           'anciens_chiffres_circuits_melanges': ANCIENS, 'circuits': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
