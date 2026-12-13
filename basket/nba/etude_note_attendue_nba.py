#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_note_attendue_nba.py — paquet 938 (13/12/2026). La « note attendue » d'un joueur NBA avant un match.
Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
Idée : la « note attendue » d'un joueur NBA avant un match = la note (basket/notes_perf.py) du game score calculé avec les valeurs centrales v2 de ses statistiques (points, tirs réussis et tentés, lancers francs réussis et tentés, rebonds offensifs et défensifs, passes, interceptions, contres, fautes, balles perdues). Le game score est une somme pondérée : sa valeur centrale n'est pas forcément la somme des valeurs centrales, d'où ce contrôle.
Tenant : la moyenne de son game score sur ses matchs de la saison avant ce match (au moins 3 matchs ; sinon la ligne n'est pas jugée).
JUGÉ UNE SEULE FOIS sur la saison 2026-27 à ce jour (jamais utilisée pour apprendre v2), lignes exploitables (Z['ok']) des joueurs entrés en jeu.
RETENU si (au moins 1 000 cas) : (a) l'erreur absolue moyenne sur le game score baisse d'au moins 1 % ET z > 3 (grappes par match) contre le tenant ; ET (b) le game score réel est au-dessus de la valeur attendue entre 45 % et 55 % des cas (valeur centrale juste) ; ET (c) une fourchette « 8 fois sur 10 » apprise sur 2023-24 → 2025-26 (quantiles 10 % et 90 % de l'écart réel − attendu, ajoutés à la valeur attendue) contient entre 75 % et 85 % des cas jugés.
Retenu : la fiche joueur NBA montre la note attendue (et sa fourchette, converties en notes) avant chaque match.

Précisions de mise en œuvre (écrites avant le calcul, elles ne changent pas la règle) :
  - coefficients v2 figés lus dans etude_joueurs_v2_nba.json (rien n'est réappris ici) ;
  - le game score est linéaire : la moyenne du game score du joueur sur ses matchs de la saison avant ce match est
    exactement le game score de ses moyennes de saison (C['temoin'], avec C['deja'] = nombre de matchs de la saison) ;
  - la fourchette est apprise sur la même population que celle jugée (lignes exploitables, joueur entré en jeu, au
    moins 3 matchs dans la saison), saisons 2023-24 → 2025-26.
Sortie : basket/nba/etude_note_attendue_nba.json.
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
import notes_perf as NP  # noqa: E402

PAQUET = 938
FOURCHETTE = (2023, 2024, 2025)
JUGER = 2026
MIN_MATCHS = 3
SORTIE = os.path.join(ICI, 'etude_note_attendue_nba.json')
# game score (basket/notes_perf.py) : poids sur les 16 statistiques, ordre E.NOMS_STATS
POIDS = {'points': 1.0, 'tirs_reussis': 0.4, 'tirs_tentes': -0.7, 'lf_tentes': -0.4, 'lf_reussis': 0.4, 'rebonds_off': 0.7,
         'rebonds_def': 0.3, 'interceptions': 1.0, 'passes': 0.7, 'contres': 0.7, 'fautes': -0.4, 'pertes': -1.0}


def game_score(V):
    """V : n × 16 (ordre E.NOMS_STATS) → game score (n)."""
    w = np.array([POIDS.get(n, 0.0) for n in E.NOMS_STATS])
    return np.asarray(V, dtype=float) @ w


def etude(journal=print):
    t0 = time.time()
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        coefs = json.load(f)['coefficients']
    seuils = (NP.references().get('N') or {}).get('seuils')
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    v2 = W.predire(Z, coefs)
    y = C['y'].astype(float)
    att, reel, ten = game_score(v2), game_score(y), game_score(C['temoin'].astype(float))
    sa = C['saison']
    base = Z['ok'] & (y[:, 0] > 0) & (C['deja'] >= MIN_MATCHS)
    app, jg = np.isin(sa, FOURCHETTE) & base, (sa == JUGER) & base
    g = W.gain_eam(ten[jg], att[jg], reel[jg], C['match'][jg])
    au_dessus = round(100 * float((reel[jg] > att[jg]).mean()), 1) if jg.any() else None
    q10, q90 = (float(v) for v in np.quantile(reel[app] - att[app], [0.10, 0.90]))
    ej = reel[jg] - att[jg]
    couv = round(100 * float(((ej >= q10) & (ej <= q90)).mean()), 1) if jg.any() else None
    a = bool(g['gain_pct'] >= 1.0 and g['z'] > 3.0)
    b = bool(au_dessus is not None and 45.0 <= au_dessus <= 55.0)
    c = bool(couv is not None and 75.0 <= couv <= 85.0)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Précisions')[0].rstrip(),
           'precisions': 'Précisions' + __doc__.split('Précisions', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'fourchette_apprise': int(app.sum()), 'juges': int(jg.sum()),
                   'ecartes_moins_de_3_matchs_juges': int(((sa == JUGER) & Z['ok'] & (y[:, 0] > 0) & (C['deja'] < MIN_MATCHS)).sum()),
                   'ecartes_pas_entres_en_jeu_juges': int(((sa == JUGER) & Z['ok'] & (y[:, 0] <= 0)).sum())},
           'juge': g, 'au_dessus_pct': au_dessus,
           'fourchette': {'q10': round(q10, 2), 'q90': round(q90, 2), 'couverture_pct': couv},
           'criteres': {'a_gain_et_z': a, 'b_centre_juste': b, 'c_fourchette_bonne': c},
           'info_note_attendue': {'mediane_jugee': NP.note(seuils, float(np.median(att[jg]))) if jg.any() else None,
                                  'note_reelle_moyenne': round(float(np.mean([NP.note(seuils, float(x)) for x in reel[jg]])), 1) if jg.any() else None,
                                  'note_attendue_moyenne': round(float(np.mean([NP.note(seuils, float(x)) for x in att[jg]])), 1) if jg.any() else None},
           'info_fourchette_sur_apprentissage': gain_info(ten[app], att[app], reel[app], C['match'][app]),
           'retenu': bool(g['n'] >= W.MIN_CAS and a and b and c)}
    if res['retenu']:
        res['production'] = {'q10': round(q10, 2), 'q90': round(q90, 2)}
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"note attendue : jugé {g['n']} · EAM game score {g['eam_tenant']} → {g['eam_v2']} ({g['gain_pct']:+.2f} %, z {g['z']}) · "
            f"réel au-dessus {au_dessus} % · fourchette [{q10:+.2f} ; {q90:+.2f}] couverture {couv} % · "
            f"{'RETENU' if res['retenu'] else '—'}")
    return res


def gain_info(ten, att, reel, grappe):
    """Information (ne décide rien) : le même gain sur les saisons où la fourchette est apprise (déjà jugées par 913)."""
    return W.gain_eam(ten, att, reel, grappe) if len(reel) > 50 else None


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
