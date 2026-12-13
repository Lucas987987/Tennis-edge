#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_terrain_nba.py — paquet 912 (13/12/2026, Lucas : « fais le » — un avantage du terrain qui suit plus
vite la saison en cours).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Constat (911) : vu de l'équipe à domicile, le % NBA s'écarte de 3,1 points sur une tranche ; en 2026-27 (jamais jugée)
les équipes à domicile ne gagnent que 51,5 % de leurs matchs. Le moteur suit l'avantage du terrain de la ligue avec un
gain de 0,002 par match (réglage 797, choisi sur 2016-2020).

Une seule idée : suivre l'avantage du terrain plus vite. Grille du gain : 0,002 (actuel), 0,004, 0,008, 0,016, 0,032 —
le même gain pour les deux rejeux (« vivant » et « avec absences ») ; rien d'autre ne change.
Le % jugé est celui que le site affiche (avec absences quand le rapport a servi, sinon vivant).
  CHOISIR le gain sur 2021-22 → 2023-24 (le plus petit log loss) ; JUGER UNE SEULE FOIS ce choix contre 0,002 sur
  2024-25 → 2025-26 ; 2026-27 (en cours) jamais jugée, en information.
  RETENU si, sur la période jugée : ≥ 1 000 matchs ; log loss plus bas d'au moins 0,001 ; le gain va dans le même sens
  sur 2021-22 → 2023-24 ; ET la calibration vue du domicile n'est pas pire (pire tranche d'au moins 200 matchs).
  Si le choix est 0,002 lui-même : rien à juger, rien ne change.
  Retenu : modele_nba passe au nouveau gain (les deux rejeux) ; le suivi « depuis le lancement » le juge ensuite.
Sortie : basket/nba/etude_terrain_nba.json.
"""
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_calibration_nba as K  # noqa: E402

PAQUET = 912
GRILLE = (0.002, 0.004, 0.008, 0.016, 0.032)
ACTUEL = 0.002
CHOISIR, JUGER, INFO = (2021, 2022, 2023), (2024, 2025), (2026,)
SORTIE = os.path.join(ICI, 'etude_terrain_nba.json')


def donnees():
    import etude_nba as E
    import fantome_nba as F
    M, _ = E.charger(os.path.join(ICI, 'brut'))
    R = F.charger_rapports(os.path.join(ICI, 'blessures'), M, '2099-01-01')
    return M, R


def rejeu(M, R, gain):
    """[(saison, p affiché, y)] avec le gain donné pour le terrain du moteur (les deux rejeux)."""
    import modele_nba as V
    Pv, _ = V.rejouer(M, None, dict(V.REGLAGES, terrain_moteur=('suivi', gain)))
    Pa, _ = V.rejouer(M, R, dict(V.REGLAGES_AVEC_ABSENCES, terrain_moteur=('suivi', gain)))
    return [(m['saison'], float(Pa['p'][i]) if Pa['rapport'][i] else float(Pv['p'][i]), 1 if m['pd'] > m['pe'] else 0)
            for i, m in enumerate(M) if m['pd'] != m['pe']]


def sous(L, S):
    return [p for s, p, _ in L if s in S], [y for s, _, y in L if s in S]


def etude(M, R):
    L = {g: rejeu(M, R, g) for g in GRILLE}
    choix_ll = {str(g): round(K.log_loss(*sous(L[g], CHOISIR)), 5) for g in GRILLE}
    choix = min(GRILLE, key=lambda g: (choix_ll[str(g)], g))
    res = {'paquet': PAQUET, 'regle': __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].strip(),
           'grille_log_loss_2021_2023': choix_ll, 'choix': choix}
    P0, Y = sous(L[ACTUEL], JUGER)
    P1, _ = sous(L[choix], JUGER)
    a0, a1 = K.mesures(P0, Y), K.mesures(P1, Y)
    gain_j = round(a0['log_loss'] - a1['log_loss'], 5)
    gain_c = round(choix_ll[str(ACTUEL)] - choix_ll[str(choix)], 5)
    retenu = (choix != ACTUEL and len(P0) >= K.MIN_MATCHS and gain_j >= K.MIN_GAIN and gain_c > 0
              and a1['pire_ecart_tranche_pts'] <= a0['pire_ecart_tranche_pts'])
    res['juge'] = {'saisons': list(JUGER), 'actuel': a0, 'choix': a1, 'gain_log_loss': gain_j, 'gain_sur_choix': gain_c}
    res['verdict'] = {'retenu': retenu, 'rien_a_juger': choix == ACTUEL}
    Pi0, Yi = sous(L[ACTUEL], INFO)
    Pi1, _ = sous(L[choix], INFO)
    if Pi0:
        res['info_2026_27_jamais_jugee'] = {'actuel': K.mesures(Pi0, Yi), 'choix': K.mesures(Pi1, Yi),
                                           'domicile_reel_pct': round(100 * sum(Yi) / len(Yi), 1)}
    return res


def main():
    M, R = donnees()
    res = etude(M, R)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    j = res['juge']
    print(f"912 : grille {res['grille_log_loss_2021_2023']} → choix {res['choix']} · jugé {j['actuel']['n']} matchs : "
          f"log loss {j['actuel']['log_loss']} → {j['choix']['log_loss']} (gain {j['gain_log_loss']}) · pire tranche "
          f"{j['actuel']['pire_ecart_tranche_pts']} → {j['choix']['pire_ecart_tranche_pts']} · RETENU : {res['verdict']['retenu']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
