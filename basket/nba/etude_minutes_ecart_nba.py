#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_minutes_ecart_nba.py — paquet 934 (13/12/2026, Lucas : « fais tout »). Les minutes des joueurs NBA quand
le match risque d'être plié. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le tenant : le modèle des minutes v2 (913), qui tient déjà compte de l'écart attendu en ligne droite (|écart|, et
|écart| × part de titularisations). Idée : l'effet d'un match plié n'est pas linéaire, il n'arrive qu'au-delà d'un
certain écart (les titulaires sortent au 4e quart-temps). Candidat = les 19 caractéristiques v2 des minutes, plus deux :
h = max(0, |écart attendu| − 10) / 10 et h × part de titularisations. Même méthode (régression médiane, mêmes saisons
d'apprentissage) ; le tenant est réappris sur les MÊMES saisons pour une comparaison juste.
APPRENDRE sur 2016-17 → 2025-26 (2020-21 exclue) ; JUGER UNE SEULE FOIS sur la saison en cours 2026-27 (jamais utilisée
pour apprendre v2), sur toutes les lignes exploitables jouées à ce jour.
RETENU si sur les minutes jugées (≥ 1 000 cas) : erreur absolue moyenne plus basse d'au moins 1 % ET z > 3 (grappes par
match). Information (ne décide rien) : le même gain sur les titulaires des matchs à |écart attendu| ≥ 10.
Retenu : le modèle des minutes du site prend les deux caractéristiques (coefficients réappris sur 2016-17 → 2025-26),
toutes les statistiques qui en dépendent sont réapprises (paquet suivant).
Sortie : basket/nba/etude_minutes_ecart_nba.json.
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
import etude_nba as E  # noqa: E402
import etude_joueurs_v2_nba as W  # noqa: E402

PAQUET = 934
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025)
JUGER = 2026
SEUIL_ECART = 10.0
SORTIE = os.path.join(ICI, 'etude_minutes_ecart_nba.json')


def x_candidat(Z):
    X = W.x_minutes(Z)
    h = np.maximum(0.0, np.abs(Z['ecart']) - SEUIL_ECART) / 10.0
    return np.column_stack([X, h, h * Z['part_tit']])


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    y = C['y'][:, 0].astype(float)
    sa = C['saison']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    jg = (sa == JUGER) & Z['ok']
    X0, X1 = W.x_minutes(Z), x_candidat(Z)
    b0, b1 = W.moindres_carres(X0[app], y[app]), W.moindres_carres(X1[app], y[app])
    m0, m1 = np.maximum(0.0, X0 @ b0), np.maximum(0.0, X1 @ b1)
    g = W.gain_eam(m0[jg], m1[jg], y[jg], C['match'][jg])
    sub = jg & (Z['part_tit'] >= 0.5) & (np.abs(Z['ecart']) >= SEUIL_ECART)
    gi = W.gain_eam(m0[sub], m1[sub], y[sub], C['match'][sub]) if sub.sum() > 50 else None
    ga = W.gain_eam(m0[app], m1[app], y[app], C['match'][app])
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum()), 'titulaires_gros_ecart_juges': int(sub.sum())},
           'coefficients_nouveaux': [round(float(v), 4) for v in b1[-2:]], 'juge': g, 'info_titulaires_gros_ecart': gi,
           'info_apprentissage': ga,
           'retenu': bool(g['n'] >= W.MIN_CAS and g['gain_pct'] >= 1.0 and g['z'] > 3.0)}
    if res['retenu']:
        res['coefficients_minutes'] = [round(float(v), 6) for v in b1]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"minutes : jugé {g['n']} · EAM {g['eam_tenant']} → {g['eam_v2']} ({g['gain_pct']:+.2f} %, z {g['z']}) · titulaires, gros écart : "
            f"{gi and gi['gain_pct']} % ({res['cas']['titulaires_gros_ecart_juges']}) · coefficients h {res['coefficients_nouveaux']} · "
            f"{'RETENU' if res['retenu'] else '—'}")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
