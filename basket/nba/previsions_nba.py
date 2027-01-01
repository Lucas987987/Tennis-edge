#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/previsions_nba.py — paquet 801 (08/12/2026). Les PRÉVISIONS NBA, PRÉPARÉES ET NON PUBLIÉES.

Décisions de Lucas (08/12/2026) : la NBA ira sur le site « sous la même forme que l'Europe », avec UN SEUL % de
victoire — l'algo vivant + absences, marqué « en rodage » (l'algo apprend), bilan public depuis le lancement ; accès
comme l'Europe : Plus + 2 matchs offerts par jour. Pour l'instant RIEN n'est publié : tant que PUBLIER_NBA est faux
(ou que LANCEMENT_NBA est vide), ce script n'écrit QUE dans le coffre privé (prive/nba/apercu_nba.json,
apercu_nba_libre.json, apercu_nba_suivi.json), pour tout vérifier. Une fois les deux constantes renseignées :
site/algo/nba.json (complet, accès Plus), site/algo/nba_libre.json (sans accès), site/algo/nba_suivi.json (les %
publiés avant chaque match, figés). Sans les variables R2 : des fichiers locaux, sans échouer.

Le document a la FORME de celui de l'Europe (basket/previsions.py), pour que la page algo/basket.html le fusionne
avec lui sans changement :
  - comp 'N' partout ; joueurs 'N:<id ESPN>' ; équipes 'N:<code>' ; classements['N'] (groupes « Est » et « Ouest ») ;
    bilan['N'] ; bilan_direct['N'] ; reperes['N'] = {'terrain_pts': l'avantage du terrain vivant du jour, …} ;
    811 : reperes['N'].direct = {'historique': {"1": [[avance_min, avance_max, n, victoires du meneur], …], "2": …,
    "3": …}} — le repère historique en direct, même forme que l'Europe (basket/etude_direct.py, historique) : sur les
    saisons TERMINÉES dont les scores par quart-temps sont connus (collecte 811), l'équipe qui mène à la fin du 1er,
    2e, 3e quart-temps a-t-elle gagné ? Descriptif (un décompte, pas un modèle ni un %) ; absent tant que la collecte
    n'a pas les quarts-temps : la page n'affiche alors rien ;
  - stats : EXACTEMENT les 18 statistiques de l'Europe, dans le même ordre. ESPN ne donne ni les fautes provoquées ni
    de quoi calculer l'évaluation : null dans les tableaux (jeux, r, h2h), et absentes de « s ». Les tirs à 2 sont
    déduits (tirs réussis/tentés − tirs à 3) dans les tableaux ; ils n'ont pas de valeur attendue jugée : absents
    de « s ». Les deux statistiques NBA en plus (tirs réussis, tirs tentés, retenues par l'étude 795) sont dans « s »
    sous leurs clés propres et décrites dans stats_nba ;
  - matchs : les matchs à venir (a_venir.json de la collecte) et ceux des JOURS_FINIS derniers jours. Match à venir :
    p_dom = l'algo vivant + absences si le rapport officiel de fin d'après-midi est paru avant le match (et transmis
    par les deux équipes), sinon l'algo vivant ; score attendu ; en_rodage: true ; absents (Out, Doubtful) et
    incertains (Questionable) du dernier rapport officiel : {dom: [[id, nom, statut, raison]], ext: […]} ; pour chaque
    joueur probable (rotation des 5 derniers matchs, hors absents annoncés) : « s » = {stat: [valeur, bas 80, haut 80,
    1 si valeur de l'algo / 0 si moyenne de la saison, bas 50, haut 50]} avec les réglages, fourchettes et tables de
    l'étude 795 (basket/nba/etude_nba.json). Match joué : le % d'avant-match rejoué avec les seules données d'avant ;
  - questions_comp['N'] : les tables « au moins N » de l'étude 795, au format {'loi': 'empirique', 'table': [[centre,
    P(≥1), P(≥2), …]]} que la page lit déjà (pAuMoinsStat) ; pas de table pour les contres (non calibrée).
    questions et questions2 restent vides (ce sont les tables de l'Europe).
Deux matchs offerts par jour : la règle fixe de l'Europe, par le même code (previsions.offerts_stables).
Étude sportive seulement : des résultats, des feuilles de stats et des rapports de blessures, rien d'autre.

Usage : python basket/nba/previsions_nba.py [sortie locale] [--brut DOSSIER] [--blessures DOSSIER]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..'))
sys.path.insert(0, os.path.join(ICI, '..', '..', 'scripts'))
import etude_nba as E  # noqa: E402
import modele_nba as V  # noqa: E402
import fantome_nba as F  # noqa: E402
import etude_joueurs_v2_nba as W  # noqa: E402 — 913 : les joueurs « v2 » (contexte du match), retenus stat par stat
import etude_force_joueurs_nba as G  # noqa: E402
import projections_suivi as PS  # noqa: E402 — 920 : bilan public des projections des joueurs — 914 : le % corrigé par l'écart que donnent les joueurs présents
import previsions as PE  # noqa: E402 — l'Europe : la règle des matchs offerts, la version libre, les libellés
import raisons_absence as RA  # noqa: E402 — 1075 : les raisons d'absence en français dans le fichier public
import score_affiche as SA  # noqa: E402 — 1076 : le score attendu affiché (entiers, jamais d'égalité, sens du %)
import etude_residu_nba as RES  # noqa: E402 — 1251 : l'écart victoires réelles − attendues (verdict de l'étude)
import paliers_basket as PAL  # noqa: E402 — 1110 : les paliers total / écart / points (étude etude_paliers_basket)

PAQUET = 801
# ---- PUBLICATION : désactivée. Pour lancer la NBA sur le site : PUBLIER_NBA = True ET LANCEMENT_NBA = 'AAAA-MM-JJ'.
PUBLIER_NBA = True    # 807 : lancement décidé par Lucas (08/12/2026, « fais tout »)
LANCEMENT_NBA = '2026-12-09'                               # date du lancement public (le bilan « depuis le lancement » part de là)
CLE_R2 = 'site/algo/nba.json'                    # complet (accès Plus)
CLE_LIBRE = 'site/algo/nba_libre.json'           # sans accès (2 matchs offerts par jour)
CLE_SUIVI = 'site/algo/nba_suivi.json'           # les % publiés avant chaque match, figés
CLE_APERCU = 'prive/nba/apercu_nba.json'         # tant que rien n'est publié : coffre privé seulement
CLE_APERCU_LIBRE = 'prive/nba/apercu_nba_libre.json'
CLE_APERCU_SUIVI = 'prive/nba/apercu_nba_suivi.json'
CLE_COMPTE = 'site/algo/nba_compte.json'         # 846 : compte gratuit confirmé — le % de chaque match
CLE_PLUS = 'site/algo/nba_plus.json'             # 942 : le complet sans l'historique des joueurs (servi à l'accès Plus)
CLE_JEUX = 'site/algo/nba_jeux.json'             # 942 : l'historique des joueurs, à part (public)
CLE_APERCU_COMPTE = 'prive/nba/apercu_nba_compte.json'
CLE_FICHE = 'site/algo/nba_fiche.json'           # 1067 : la fiche joueur (basket/fiche_plus.py), accès Plus, chargée à la demande
CLE_FICHE_LIBRE = 'site/algo/nba_fiche_libre.json'   # 1067 : la même, joueurs des seuls matchs ouverts (offerts ou commencés)
COMP = 'N'
JOURS_FINIS = 10                                 # matchs joués gardés dans le document (jours de New York)
ROTATION_N, H2H_N, JEUX_N = 5, 6, 40   # 803 : comme l'Europe (Lucas)
NOMS18 = list(PE.EJ.NOMS)                        # les 18 statistiques de l'Europe, dans l'ordre de la page
# feuille ESPN : [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]
COLONNES18 = {'minutes': 3, 'points': 4, 't2_reussis': (5, 7), 't2_tentes': (6, 8), 't3_reussis': 7, 't3_tentes': 8,
              'lf_reussis': 9, 'lf_tentes': 10, 'rebonds_off': 11, 'rebonds_def': 12, 'rebonds': 13, 'passes': 14,
              'interceptions': 15, 'pertes': 17, 'contres': 16, 'fautes': 18, 'fautes_provoquees': None, 'evaluation': None}
STATS_PLUS = {'tirs_reussis': 'Tirs réussis', 'tirs_tentes': 'Tirs tentés'}      # NBA seulement (étude 795)
NOMS_FRANCHISES = {}
for _nom, _code in E.NOMS_EQUIPES.items():
    NOMS_FRANCHISES.setdefault(_code, _nom)
NOMS_FRANCHISES['LAC'] = 'LA Clippers'
TOURS = {'reguliere': 'RS', 'play_in': 'PI', 'finales': 'PO'}

def quarts_valides(m):
    """891 (Lucas : « il faudrait que l'on garde les informations de chaque quart temps ») : le score de chaque
    quart-temps (champ « quarts » de la collecte, 811), seulement s'il y en a au moins 4 et que leur somme redonne le
    score final ; sinon None (rien plutôt que faux)."""
    try:
        Q = [[int(x[0]), int(x[1])] for x in (m.get('quarts') or [])]
        if len(Q) >= 4 and sum(x[0] for x in Q) == int(m['pd']) and sum(x[1] for x in Q) == int(m['pe']):
            return Q
    except (KeyError, TypeError, ValueError, IndexError):
        pass
    return None

STATUTS_ABSENT, STATUTS_INCERTAIN = ('Out', 'Doubtful'), ('Questionable',)


# ------------------------------------------------------------------------------------------------ outils
def arrondi(x, n=1):
    return round(float(x), n)


def valeurs18(j):
    """Ligne de feuille ESPN → les 18 valeurs dans l'ordre de l'Europe (null si ESPN ne la donne pas)."""
    out = []
    for s in NOMS18:
        c = COLONNES18[s]
        out.append(None if c is None else (j[c[0]] - j[c[1]] if isinstance(c, tuple) else j[c]))
    return out


CLE_DEBUTS = 'prive/nba/debuts.json'           # 894 : les heures de début à venir, pour le passage d'avant-match du worker


def heure_rapport_paris(jour_ny, minutes):
    """894 (Lucas : « on peut afficher l'heure du rapport ») : l'heure d'un rapport des blessures (jour de New York,
    minutes depuis minuit à New York) → « HH:MM », heure française. None si illisible."""
    try:
        from zoneinfo import ZoneInfo
        h, mn = divmod(int(minutes), 60)
        t = dt.datetime.fromisoformat(jour_ny).replace(hour=h, minute=mn, tzinfo=ZoneInfo('America/New_York'))
        return t.astimezone(ZoneInfo('Europe/Paris')).strftime('%H:%M')
    except Exception:  # noqa: BLE001
        return None


def debuts_a_venir(doc, maintenant_iso):
    """894 : les heures de début (UTC, ISO) des matchs NBA pas encore commencés, sans doublon, triées."""
    return sorted({m['debut'] for m in doc.get('matchs') or []
                   if m.get('statut') == 'a_venir' and m.get('debut') and m['debut'] > maintenant_iso})


def paris(debut_iso):
    """« 2026-12-09T00:30Z » → heure de Paris « HH:MM »."""
    try:
        from zoneinfo import ZoneInfo
        t = dt.datetime.fromisoformat(debut_iso.replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Paris'))
    except Exception:  # noqa: BLE001
        t = dt.datetime.fromisoformat(debut_iso.replace('Z', '+00:00')) + dt.timedelta(hours=1)
    return t.strftime('%H:%M')


# ------------------------------------------------------------------------------------------------ étude 795
def regles_nba(chemin=None, chemin_v2=None):
    """Ce que l'étude 795 a figé pour les joueurs : {'reglages', 'stats': {stat: {'algo', 'fourchettes', 'affiche_80',
    'affiche_50', 'table' (ou None), 'couverture_80', 'couverture_50'}}} — centre affiché = celui du verdict.
    913 : si l'étude v2 (etude_joueurs_v2_nba.json) a RETENU une statistique, son centre, ses fourchettes et sa table
    (si calibrée) remplacent ceux de 795 (« v2 »: True) ; 'v2' = ses coefficients ; 'combos' = les combinaisons
    affichées ; 'doubles' = {'dd'|'td': coefficients} pour ceux affichés. chemin_v2=False : 795 seul."""
    with open(chemin or os.path.join(ICI, 'etude_nba.json'), encoding='utf-8') as f:
        J = json.load(f)['joueurs']
    out = {'reglages': J['reglages'], 'stats': {}}
    for s in E.NOMS_STATS:
        b = J['stats'][s]
        c = b.get('centre_a_afficher') or 'temoin'
        fj, tj = (b.get('fourchettes_jugees') or {}).get(c) or {}, (b.get('tables_jugees') or {}).get(c) or {}
        out['stats'][s] = {'algo': c == 'candidat', 'fourchettes': b['fourchettes'][c],
                           'affiche_80': bool(fj.get('bonne_80')), 'affiche_50': bool(fj.get('bonne_50')),
                           'couverture_80': fj.get('couverture_80'), 'couverture_50': fj.get('couverture_50'),
                           'table': b['tables'][c] if tj.get('calibree') else None}
    if chemin_v2 is False:
        return out
    try:
        with open(chemin_v2 or os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
            W2 = json.load(f)
    except (OSError, ValueError):
        return out
    retenues = [s for s in E.NOMS_STATS if (W2.get('stats', {}).get(s) or {}).get('retenu')]
    if not retenues:
        return out
    out['v2'] = {'paquet': W2.get('paquet'), 'coefs': W2['coefficients']}
    for s in retenues:
        b = W2['stats'][s]
        fj, tj = b['fourchettes_jugees'], b['table_jugee']
        out['stats'][s].update(algo=True, v2=True, fourchettes=b['fourchettes'], affiche_80=bool(fj.get('bonne_80')),
                               affiche_50=bool(fj.get('bonne_50')), couverture_80=fj.get('couverture_80'),
                               couverture_50=fj.get('couverture_50'), table=b['table'] if tj.get('calibree') else None)
    out['combos'] = {k: {'parts': b['parts'], 'fourchettes': b['fourchettes'], 'algo': True,
                         'affiche_50': bool(b['fourchettes_jugees'].get('bonne_50')),
                         'couverture_80': b['fourchettes_jugees'].get('couverture_80')}
                     for k, b in (W2.get('combinaisons') or {}).items() if b.get('affichee')}
    out['doubles'] = {k: b['coefficients'] for k, b in (W2.get('doubles') or {}).items() if b.get('affiche')}
    try:                                                    # 1168 : tables « au moins N » propres à chaque joueur
        import etude_tables_joueur_nba as TJ
        TJ_ = TJ.criteres_actifs(os.path.join(os.path.dirname(chemin_v2 or os.path.join(ICI, 'x')), 'etude_tables_joueur_nba.json'),
                                 os.path.join(os.path.dirname(chemin_v2 or os.path.join(ICI, 'x')), 'etude_tables_joueur_suite_nba.json'))
        if TJ_:
            out['tables_1168'] = TJ_
    except Exception:  # noqa: BLE001 — sans l'étude, la table commune reste
        pass
    try:                                                    # 1169 : loi du joueur mêlée à la table commune, seuil par seuil
        import etude_seuils_joueur_nba as ES
        d_ = os.path.dirname(chemin_v2 or os.path.join(ICI, 'x'))
        T69 = ES.pour_site(os.path.join(d_, 'etude_seuils_joueur_nba.json'), os.path.join(d_, 'etude_seuils_joueur_suite_nba.json'),
                           os.path.join(d_, 'etude_tables_joueur_nba.json'))
        if T69:
            out['tables_1169'] = T69
    except Exception:  # noqa: BLE001
        pass
    try:                                                    # 1170 : autres statistiques ; 1171 : points recomposés
        import etude_autres_stats_joueur_nba as A70
        import etude_points_composes_nba as PC71
        d_ = os.path.dirname(chemin_v2 or os.path.join(ICI, 'x'))
        T70 = A70.actifs(os.path.join(d_, 'etude_autres_stats_joueur_nba.json'), os.path.join(d_, 'etude_autres_stats_joueur_suite_nba.json'))
        if T70:
            out['tables_1170'] = T70
        S71 = PC71.actif(os.path.join(d_, 'etude_points_composes_nba.json'), os.path.join(d_, 'etude_points_composes_suite_nba.json'))
        if S71:
            with open(os.path.join(d_, 'etude_tables_joueur_nba.json'), encoding='utf-8') as f:
                S68 = json.load(f)['site']
            with open(os.path.join(d_, 'etude_autres_stats_joueur_nba.json'), encoding='utf-8') as f:
                S70 = json.load(f)['site']
            lois = {'deux_points': dict(S68['modele']['deux_points'], ligue=S68['adresse_ligue']['deux'], K=S68['K']['deux']),
                    't3_reussis': dict(S68['modele']['t3_reussis'], ligue=S68['adresse_ligue']['t3'], K=S68['K']['t3']),
                    'lf_reussis': dict(S70['modele']['lf_reussis'], ligue=S70['adresse_ligue_lf'], K=S70['K_lf'])}
            out['tables_1171'] = {'S': S71, 'lois': lois}
    except Exception:  # noqa: BLE001
        pass
    try:                                                    # 1174 : recalage par tranches ; 1175 : fourchettes de la loi
        import etude_recalage_souple as RS74
        import etude_fourchettes_joueur_nba as FJ75
        d_ = os.path.dirname(chemin_v2 or os.path.join(ICI, 'x'))
        T74 = RS74.actifs(os.path.join(d_, '..', 'etude_recalage_souple.json'), os.path.join(d_, '..', 'etude_recalage_souple_suite.json')).get('N')
        if T74:
            with open(os.path.join(d_, 'etude_tables_joueur_nba.json'), encoding='utf-8') as f:
                S68 = json.load(f)['site']
            out['tables_1174'] = {st: {'choix': Ch, 'A': dict(S68['modele'][st], ligue=S68['adresse_ligue']['t3'], K=S68['K']['t3'])}
                                  for st, Ch in T74.items() if st == 't3_reussis'}
        import etude_combinaisons_joueur_nba as CB77      # 1177 / 1178 : combinaisons
        import etude_combinaisons_recalage_nba as CR78
        C77 = CB77.actifs(os.path.join(d_, 'etude_combinaisons_joueur_nba.json'), os.path.join(d_, 'etude_combinaisons_joueur_suite_nba.json'))
        C78 = CR78.actifs(os.path.join(d_, 'etude_combinaisons_recalage_nba.json'), os.path.join(d_, 'etude_combinaisons_recalage_suite_nba.json'))
        if C77 or C78:
            with open(os.path.join(d_, 'etude_combinaisons_joueur_nba.json'), encoding='utf-8') as f:
                rec77 = json.load(f)['site']['recalage']
            out['combos_1177'] = {'c77': C77, 'c78': C78, 'rec': {k: rec77[k] for k in set(C77) | set(C78)}}
            if not out.get('tables_1171'):                 # les trois adresses servent aussi aux combinaisons
                with open(os.path.join(d_, 'etude_tables_joueur_nba.json'), encoding='utf-8') as f:
                    S68 = json.load(f)['site']
                with open(os.path.join(d_, 'etude_autres_stats_joueur_nba.json'), encoding='utf-8') as f:
                    S70 = json.load(f)['site']
                out['adresses_1177'] = {'deux_points': dict(S68['modele']['deux_points'], ligue=S68['adresse_ligue']['deux'], K=S68['K']['deux']),
                                        't3_reussis': dict(S68['modele']['t3_reussis'], ligue=S68['adresse_ligue']['t3'], K=S68['K']['t3']),
                                        'lf_reussis': dict(S70['modele']['lf_reussis'], ligue=S70['adresse_ligue_lf'], K=S70['K_lf'])}
        import etude_minutes_dabord_nba as MD82             # 1182 : minutes d'abord (combinaisons, double-double)
        S82 = MD82.actifs(os.path.join(d_, 'etude_minutes_dabord_nba.json'))
        if S82:
            out['minutes_1182'] = S82
            if not out.get('adresses_1177') and not out.get('tables_1171'):
                with open(os.path.join(d_, 'etude_tables_joueur_nba.json'), encoding='utf-8') as f:
                    S68 = json.load(f)['site']
                with open(os.path.join(d_, 'etude_autres_stats_joueur_nba.json'), encoding='utf-8') as f:
                    S70 = json.load(f)['site']
                out['adresses_1177'] = {'deux_points': dict(S68['modele']['deux_points'], ligue=S68['adresse_ligue']['deux'], K=S68['K']['deux']),
                                        't3_reussis': dict(S68['modele']['t3_reussis'], ligue=S68['adresse_ligue']['t3'], K=S68['K']['t3']),
                                        'lf_reussis': dict(S70['modele']['lf_reussis'], ligue=S70['adresse_ligue_lf'], K=S70['K_lf'])}
        import etude_minutes_dabord_simples_nba as MS85     # 1185 : minutes d'abord, statistiques simples
        S85 = MS85.actifs(os.path.join(d_, 'etude_minutes_dabord_simples_nba.json'))
        if S85:
            with open(os.path.join(d_, 'etude_minutes_dabord_nba.json'), encoding='utf-8') as f:
                out['simples_1185'] = {'S85': S85, 'S82': json.load(f)['site']}
            if not out.get('adresses_1177') and not out.get('tables_1171'):
                with open(os.path.join(d_, 'etude_tables_joueur_nba.json'), encoding='utf-8') as f:
                    S68 = json.load(f)['site']
                with open(os.path.join(d_, 'etude_autres_stats_joueur_nba.json'), encoding='utf-8') as f:
                    S70 = json.load(f)['site']
                out['adresses_1177'] = {'deux_points': dict(S68['modele']['deux_points'], ligue=S68['adresse_ligue']['deux'], K=S68['K']['deux']),
                                        't3_reussis': dict(S68['modele']['t3_reussis'], ligue=S68['adresse_ligue']['t3'], K=S68['K']['t3']),
                                        'lf_reussis': dict(S70['modele']['lf_reussis'], ligue=S70['adresse_ligue_lf'], K=S70['K_lf'])}
        import etude_nouveaux_equipe_nba as NE06            # 1206 : nouveaux dans leur équipe
        N06 = NE06.actifs(os.path.join(d_, 'etude_nouveaux_equipe_nba.json'))
        if N06:
            out['nouveaux_1206'] = N06
        import etude_joueur_moins_10_min_nba as MM90        # 1190 : moins de 10 minutes jouées
        M90 = MM90.actifs(os.path.join(d_, 'etude_joueur_moins_10_min_nba.json'))
        if M90:
            out['moins_10_1190'] = M90
        import etude_doubles_moins_10_min_nba as DM12       # 1212 : idem pour le double-double / triple-double
        D12 = DM12.actifs(os.path.join(d_, 'etude_doubles_moins_10_min_nba.json'))
        if D12:
            out['doubles_1212'] = D12
        import etude_playoffs_joueur_nba as PO83
        P83 = PO83.actifs(os.path.join(d_, 'etude_playoffs_joueur_nba.json'))
        if P83:
            out['playoffs_1183'] = P83
        F75 = FJ75.actifs(os.path.join(d_, 'etude_fourchettes_joueur_nba.json'), os.path.join(d_, 'etude_fourchettes_joueur_suite_nba.json'))
        if F75:
            out['fourchettes_1175'] = F75
    except Exception:  # noqa: BLE001
        pass
    try:                                                    # 918 : tables décalées et triple-double par les tables
        with open(os.path.join(os.path.dirname(chemin_v2 or os.path.join(ICI, 'x')), 'etude_tables_dd_nba.json'), encoding='utf-8') as f:
            T8 = json.load(f)
        C8 = T8.get('c') or {}
        tab = {k: (T8['tables'][k]['table'] if k in T8['tables'] else W2['stats'][k]['table']) for k in W.CAT_DD}
        out['tables_918'] = {k: (T8['tables'][k]['table'] if k in T8['tables'] else W2['stats'][k]['table'])
                             for k, b in (C8.get('tables') or {}).items()
                             if b.get('affichee') and k in E.NOMS_STATS and not out['stats'][k].get('table')}
        dd8 = {k: b['a_b'] for k, b in (C8.get('doubles') or {}).items() if b.get('affiche')}
        if dd8:
            out['doubles_918'] = {'a_b': dd8, 'tables': tab}
            for k in dd8:
                out['doubles'].pop(k, None)                # la version 918 remplace celle de 913
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return out


def table_page(T):
    """Table « au moins N » de l'étude 795 → format de la page (loi empirique 764) : [[centre, P(≥1), P(≥2), …]]."""
    return [[c] + list(p) for c, p in zip(T['centres'], T['au_moins'])]


def questions_nba(regles):
    """{stat: {'loi': 'empirique', 'table': …}} pour les statistiques dont la table est calibrée (étude 795 ; 913 v2).
    918 : les tables décalées jugées sur 2026-27 (loi « empirique_decalee »)."""
    out = {s: {'loi': 'empirique', 'table': table_page(x['table'])} for s, x in regles['stats'].items() if x['table']}
    for s, T in (regles.get('tables_918') or {}).items():
        out.setdefault(s, {'loi': 'empirique_decalee', 'table': table_page(T)})
    A2 = (regles.get('tables_1168') or {}).get('deux_points') or {}
    if not A2.get('table_commune') and 'deux_points' in (regles.get('tables_1169') or {}):
        import etude_tables_joueur_nba as TJ
        A2 = {'table_commune': (json.load(open(TJ.SORTIE, encoding='utf-8'))['site'].get('tables_communes') or {}).get('deux_points')}
    if A2.get('table_commune'):                             # 1168 : repli quand le joueur n'a pas sa table propre
        out['t2_reussis'] = {'loi': 'empirique', 'table': table_page(A2['table_commune'])}
    return out


def ligne_stat(x, centre):
    """[valeur, bas 80, haut 80, 1 algo / 0 moyenne de la saison (, bas 50, haut 50)] — fourchettes de l'étude 795 :
    quantiles des écarts par décile du centre ; bas arrondi vers le haut, haut vers le bas (au dixième), comme
    l'Europe (789), pour que la fourchette affichée contienne les mêmes valeurs entières que celle jugée."""
    Fq = x['fourchettes']
    q = Fq['quantiles'][int(np.searchsorted(np.array(Fq['bornes']), centre, side='right'))]
    b = [max(0.0, centre + v) for v in q]
    out = [arrondi(centre), PE.arrondi_haut(b[0]), PE.arrondi_bas(b[3]), int(x['algo'])]
    out[1] = min(out[1], out[2])                               # fourchette plus étroite qu'un dixième : bas = haut
    if x['affiche_50']:                                        # toujours bas 80 ≤ bas 50 ≤ haut 50 ≤ haut 80
        b50 = min(max(PE.arrondi_haut(b[1]), out[1]), out[2])
        out += [b50, min(max(PE.arrondi_bas(b[2]), b50), out[2])]
    return out


def centres(regles, cand, temoin, v2=None):
    """913 : les 16 centres affichés — v2 si retenu, sinon le candidat 795 si retenu, sinon la moyenne de la saison."""
    out = np.zeros(len(E.NOMS_STATS))
    for k, nom in enumerate(E.NOMS_STATS):
        x = regles['stats'][nom]
        out[k] = float(v2[k] if (x.get('v2') and v2 is not None) else (cand[k] if x['algo'] else temoin[k]))
    return out


def bases_1168(v2, ad):
    """1168 : {critère: volume × adresse} du joueur (3 points : tirs à 3 tentés ; 2 points : tirs tentés − tirs à 3 tentés)."""
    out = {}
    if v2 is None or not ad:
        return out
    t3t = max(0.0, float(v2[W.IX['t3_tentes']]))
    if ad.get('t3_reussis') is not None:
        out['t3_reussis'] = t3t * float(ad['t3_reussis'])
    if ad.get('deux_points') is not None:
        out['deux_points'] = max(0.0, float(v2[W.IX['tirs_tentes']]) - t3t) * float(ad['deux_points'])
    return out


def direct_nba_1179():
    """1179 : le modèle du direct NBA (statistiques vérifiées sur 2025-26) au format de la page (D.direct_810.N) ; None sinon."""
    try:
        import etude_direct_nba as DN
        return DN.modele_page()
    except Exception:  # noqa: BLE001
        return None


NOUVEAUX_1206 = set()   # (id du match, id du joueur) des joueurs nouveaux dans leur équipe (rempli avec les v2)


def joueur_s_extras(regles, d, type_match=None, nouveau=False):
    """« s » et extras d'un joueur ; 1175 : pour les critères dont la fourchette est branchée, bas/haut 80 et 50 tirés de sa
    table « au moins N » (même loi que le %)."""
    s, ex = stats_joueur(regles, *d), extras_joueur(regles, *d)
    P83 = regles.get('playoffs_1183') or {}
    if P83 and ex.get('t') and type_match in ('finales', 'play_in'):   # 1183 : play-off et play-in
        import etude_playoffs_joueur_nba as PO83
        for k, dlt in P83.items():
            if k in ex['t']:
                ex['t'][k] = PO83.corriger(ex['t'][k], dlt)
    F = regles.get('fourchettes_1175') or {}
    if F and ex.get('t'):
        import etude_fourchettes_joueur_nba as FJ75
        for k, (q80, q50) in F.items():
            if k in s and k in ex['t']:
                s[k] = FJ75.ligne_depuis_table(s[k][0], ex['t'][k], q80, q50)
    M90 = regles.get('moins_10_1190') or {}
    v2 = d[2] if len(d) > 2 else None
    if M90 and ex.get('t') and v2 is not None:               # 1190 : un joueur entré peut jouer moins de 10 minutes
        import etude_joueur_moins_10_min_nba as MM90         # (après les fourchettes, qui restent telles que jugées)
        m0 = float(v2[W.IX['minutes']])
        if math.isfinite(m0):
            tr = int(np.searchsorted(np.array(M90['tranches_min']), m0, side='right'))
            for k, g in M90['g'].items():
                if k in ex['t']:
                    ex['t'][k] = MM90.corriger(ex['t'][k], g[tr], M90['q'][tr])
    D12 = regles.get('doubles_1212') or {}
    if D12 and v2 is not None and math.isfinite(float(v2[W.IX['minutes']])):   # 1212 (décision de Lucas)
        import etude_doubles_moins_10_min_nba as DM12
        for k in D12['g']:
            if isinstance(ex.get(k), (int, float)) and math.isfinite(ex[k]):
                ex[k] = DM12.corriger_pct(ex[k], float(v2[W.IX['minutes']]), D12, k)
    N06 = regles.get('nouveaux_1206') or {}
    if N06 and nouveau and ex.get('t'):                     # 1206 : nouveau dans l'équipe (après 1190, comme l'étude)
        import etude_nouveaux_equipe_nba as NE06
        for k, dlt in N06.items():
            if k in ex['t']:
                ex['t'][k] = NE06.corriger(ex['t'][k], dlt)
    return s, ex


def centres_1169(v2):
    """1169 : valeur centrale v2 de chaque critère (celle qui range la table commune par décile)."""
    I = W.IX
    return {'points': max(0.0, float(v2[I['points']])), 'rebonds': max(0.0, float(v2[I['rebonds']])),
            'passes': max(0.0, float(v2[I['passes']])), 't3_reussis': max(0.0, float(v2[I['t3_reussis']])),
            'deux_points': max(0.0, float(v2[I['tirs_reussis']]) - float(v2[I['t3_reussis']]))}


def stats_joueur(regles, cand, temoin, v2=None, pq=None, ad=None):
    """« s » d'un joueur : les statistiques NBA (clés de l'Europe quand elles existent, plus tirs réussis/tentés).
    1168 (exception de Lucas) : « t2_reussis » = 2 points réussis, centre v2 (tirs réussis − tirs à 3 réussis) et
    fourchette lue dans sa table propre (84 % des matchs 2021-26 dedans)."""
    s = {}
    C = centres(regles, cand, temoin, v2)
    for k, nom in enumerate(E.NOMS_STATS):
        x = regles['stats'][nom]
        c = C[k]
        if x['affiche_80'] and math.isfinite(c):
            s[nom] = ligne_stat(x, max(0.0, c))
    A2 = (regles.get('tables_1168') or {}).get('deux_points') or ((regles.get('tables_1169') or {}).get('deux_points') or {}).get('A')
    b2 = bases_1168(v2, ad).get('deux_points')
    if A2 and b2 is not None and math.isfinite(b2):
        import etude_tables_joueur_nba as TJ
        c2 = max(0.0, float(v2[W.IX['tirs_reussis']]) - float(v2[W.IX['t3_reussis']]))
        bas, haut = TJ.fourchette_80(TJ.table_joueur('deux_points', A2, b2))
        s['t2_reussis'] = [arrondi(c2), float(min(bas, haut)), float(haut), 1]
    return s


def extras_joueur(regles, cand, temoin, v2=None, pq=None, ad=None):
    """913 : {'c': {combinaison: [valeur, bas 80, haut 80, 1 (, bas 50, haut 50)]}, 'td': % de triple-double} pour ce
    que l'étude v2 a jugé affichable (centre = somme des centres affichés ; triple-double : régression logistique).
    1168 : 't' = {critère: [P(≥1), …]} propre au joueur (volume attendu × son adresse), pour les critères branchés."""
    out = {}
    if v2 is None or not regles.get('v2'):
        return out
    T68, T69 = regles.get('tables_1168') or {}, regles.get('tables_1169') or {}
    T70, T71 = regles.get('tables_1170') or {}, regles.get('tables_1171') or {}
    T74, C77, S82 = regles.get('tables_1174') or {}, regles.get('combos_1177') or {}, regles.get('minutes_1182')
    S85 = regles.get('simples_1185')
    if T68 or T69 or T70 or T71 or T74 or C77 or S82 or S85:
        import etude_tables_joueur_nba as TJ
        t, B = {}, bases_1168(v2, ad)
        for st, base in B.items():
            if st in T68 and math.isfinite(base):
                t[TJ.CLE_SITE[st]] = TJ.table_joueur(st, T68[st], base)
        if T69:                                            # 1169 : remplace la loi seule pour les critères qu'il branche
            import etude_seuils_joueur_nba as ES
            ce = centres_1169(v2)
            for st, X in T69.items():
                base = B.get(st) if st in ('t3_reussis', 'deux_points') else ce.get(st)
                if base is not None and math.isfinite(base) and math.isfinite(ce.get(st, float('nan'))):
                    t[TJ.CLE_SITE[st]] = ES.table_site(st, X['A'], X['choix'], base, ce[st])
        if T70:                                            # 1170 : autres statistiques (valeur centrale v2 comme base)
            import etude_autres_stats_joueur_nba as A70
            for st, X in T70.items():
                c_ = max(0.0, float(v2[W.IX[st]]))
                base = c_
                if st == 'lf_reussis':
                    base = max(0.0, float(v2[W.IX['lf_tentes']])) * float((ad or {}).get('lf_reussis', float('nan')))
                if math.isfinite(base):
                    t[st] = A70.table_site(X['A'], X['choix'], base, c_)
        if 't3_reussis' in T74 and B.get('t3_reussis') is not None and math.isfinite(B['t3_reussis']):
            import etude_recalage_souple as RS74             # 1174 : la loi 1168 recalée par tranches
            X = T74['t3_reussis']
            t['t3_reussis'] = RS74.table_site(X['choix'], TJ.table_joueur('t3_reussis', X['A'], B['t3_reussis']),
                                              max(0.0, float(v2[W.IX['t3_reussis']])))
        if C77 and not S82 and ad and all(ad.get(k) is not None for k in ('deux_points', 't3_reussis', 'lf_reussis')):   # 1182 les remplace
            import etude_combinaisons_joueur_nba as CB77      # 1177 / 1178 : combinaisons (somme des lois du joueur)
            import etude_recalage_souple as RS74
            I = W.IX
            b1 = {'deux_points': B.get('deux_points', float('nan')), 't3_reussis': B.get('t3_reussis', float('nan')),
                  'lf_reussis': max(0.0, float(v2[I['lf_tentes']])) * float(ad['lf_reussis'])}
            b1.update({s_: max(0.0, float(v2[I[s_]])) for s_ in ('rebonds', 'passes', 'contres', 'interceptions')})
            c1 = {s_: max(0.0, float(v2[I[s_]])) for s_ in ('points', 'rebonds', 'passes', 'contres', 'interceptions')}
            if all(math.isfinite(x) for x in b1.values()):
                t.update(CB77.tables_site(C77['c77'], b1, c1))
                if C77['c78']:
                    pls = CB77.lois_site({k: C77['rec'][k] for k in C77['c78']}, b1)
                    for k, Ch in C77['c78'].items():
                        t[k] = RS74.table_site(Ch, pls[k], sum(c1[p] for p in CB77.COMBOS[k]))
        if S82 and ad and all(ad.get(k) is not None for k in ('deux_points', 't3_reussis', 'lf_reussis')):
            import etude_minutes_dabord_nba as MD82          # 1182 : minutes d'abord (remplace 1177 / 1178 et le 918)
            I = W.IX
            b1 = {'deux_points': B.get('deux_points', float('nan')), 't3_reussis': B.get('t3_reussis', float('nan')),
                  'lf_reussis': max(0.0, float(v2[I['lf_tentes']])) * float(ad['lf_reussis'])}
            b1.update({s_: max(0.0, float(v2[I[s_]])) for s_ in ('rebonds', 'passes', 'contres', 'interceptions')})
            c1 = {s_: max(0.0, float(v2[I[s_]])) for s_ in ('points', 'rebonds', 'passes', 'contres', 'interceptions')}
            if all(math.isfinite(x) for x in b1.values()):
                t82, dd82 = MD82.site_joueur(S82, b1, c1, max(1.0, float(v2[I['minutes']])))
                t.update(t82)
                if 'dd' in dd82 and math.isfinite(dd82['dd']):
                    out['dd_1182'] = arrondi(100 * dd82['dd'], 1)
        if T71 and not S85 and ad and all(ad.get(k) is not None for k in ('deux_points', 't3_reussis', 'lf_reussis')):
            import etude_points_composes_nba as PC71       # 1171 : points = 2 × 2 points + 3 × 3 points + lancers
            L = T71['lois']
            mu = lambda k, b: L[k]['loi']['c'] * max(b, 1e-6) ** L[k]['loi']['e']  # noqa: E731
            bL = max(0.0, float(v2[W.IX['lf_tentes']])) * float(ad['lf_reussis'])
            if all(math.isfinite(x) for x in (B.get('deux_points', float('nan')), B.get('t3_reussis', float('nan')), bL)):
                t['points'] = PC71.table_site(T71['S'], (L['deux_points']['loi']['r'], L['t3_reussis']['loi']['r'], L['lf_reussis']['loi']['r']),
                                              mu('deux_points', B['deux_points']), mu('t3_reussis', B['t3_reussis']), mu('lf_reussis', bL),
                                              max(0.0, float(v2[W.IX['points']])))
        if S85 and ad and all(ad.get(k) is not None for k in ('deux_points', 't3_reussis', 'lf_reussis')):
            import etude_minutes_dabord_simples_nba as MS85  # 1185 : remplace 1169 / 1171 / 1174 pour ses critères
            I = W.IX
            b1 = {'deux_points': B.get('deux_points', float('nan')), 't3_reussis': B.get('t3_reussis', float('nan')),
                  'lf_reussis': max(0.0, float(v2[I['lf_tentes']])) * float(ad['lf_reussis'])}
            b1.update({s_: max(0.0, float(v2[I[s_]])) for s_ in ('rebonds', 'passes', 'contres', 'interceptions')})
            c1 = centres_1169(v2)
            if all(math.isfinite(x) for x in b1.values()):
                t.update(MS85.site_joueur(S85['S85'], S85['S82'], b1, c1, max(1.0, float(v2[I['minutes']]))))
        if t:
            out['t'] = t
    C = np.maximum(0.0, centres(regles, cand, temoin, v2))
    cb = {}
    for k, x in (regles.get('combos') or {}).items():
        c = float(sum(C[W.IX[p]] for p in x['parts']))
        if math.isfinite(c):
            cb[k] = ligne_stat(x, c)
    if cb:
        out['c'] = cb
    for k, w in (regles.get('doubles') or {}).items():
        p = float(E.sig(W.x_dd(C[None, :]) @ np.array(w))[0])
        if math.isfinite(p):
            out[k] = arrondi(100 * p, 1)
    D8 = regles.get('doubles_918')
    if D8:                                                  # 918 : P(au moins 10) de chaque catégorie, puis recalée
        import etude_tables_dd_nba as G8
        q = np.array([[float(G8.proba_decalee(D8['tables'][c], np.array([C[W.IX[c]]]), np.array([10.0]))[0]) for c in W.CAT_DD]])
        for k, (a, b) in D8['a_b'].items():
            pi = G8.au_moins_k(q, 3 if k == 'td' else 2)
            p = float(E.sig(a * G8.logit(pi) + b)[0])
            if math.isfinite(p):
                out[k] = arrondi(100 * p, 1)
    if 'dd_1182' in out:                                       # 1182 : le double-double « minutes d'abord » remplace le 918
        out['dd'] = out.pop('dd_1182')
    return out


def fiabilite_nba():
    """Les chiffres JUGÉS (795 pour les joueurs, 797 pour les équipes : « vivant + absences », second regard), à la
    forme de la fiabilité de l'Europe. Le % d'équipe n'a pas été retenu comme calibré : d'où « en rodage »."""
    try:
        with open(os.path.join(ICI, 'etude_nba_vivant.json'), encoding='utf-8') as f:
            X = json.load(f)
        x = X['juge']['vivant_absences']
        cal = {t['tranche']: t for t in x['calibration']}
        tr = []
        for de in (50, 60, 70, 80, 90):
            haut, bas = cal.get(f'{de}-{de + 10} %'), cal.get(f'{90 - de}-{100 - de} %')
            n = (haut or {}).get('n', 0) + (bas or {}).get('n', 0)
            if not n:
                continue
            an = ((haut or {}).get('n', 0) * (haut or {}).get('annonce', 0) + (bas or {}).get('n', 0) * (100 - (bas or {}).get('annonce', 0))) / n
            re_ = ((haut or {}).get('n', 0) * (haut or {}).get('reel', 0) + (bas or {}).get('n', 0) * (100 - (bas or {}).get('reel', 0))) / n
            tr.append({'de': de, 'a': de + 10, 'n': n, 'annonce': round(an, 1), 'reel': round(re_, 1)})
        v = X.get('verdict') or {}
        eq = {'n': x['n'], 'vainqueurs_pct': x['vainqueurs_pct'], 'tranches': tr,
              'erreur_calibration_moyenne_pts': x.get('erreur_calibration_moyenne_pts'),
              'pire_ecart_tranche_pts': x.get('pire_ecart_tranche_pts'), 'calibre': bool(x.get('calibre')),
              'gain_sur_elo_erreurs_types': (v.get('J1_vivant_absences') or {}).get('z')}
    except (OSError, ValueError, KeyError, TypeError):
        return None
    out = {'genere_le': X.get('genere_le'), 'periode': '2021-22 → 2025-26', 'en_rodage': True, 'equipes': {COMP: eq},
           'note': "Second regard sur une période déjà vue (étude 797) : l'algo fait mieux que l'Elo témoin mais n'est pas "
                   "encore jugé calibré (une tranche à plus de 3 points). Il est donc affiché « en rodage », avec son "
                   "bilan depuis le lancement."}
    try:                                                          # 911 : la correction des % testée (étude à part)
        with open(os.path.join(ICI, 'etude_calibration_nba.json'), encoding='utf-8') as f:
            K = json.load(f)
        out['correction'] = {'paquet': K.get('paquet'), 'retenue': bool((K.get('verdict') or {}).get('retenue')),
                             'n': ((K.get('juge') or {}).get('avant') or {}).get('n'),
                             'gain_log_loss': (K.get('juge') or {}).get('gain_log_loss')}
    except (OSError, ValueError, AttributeError):
        pass
    try:                                                          # 914 : la correction par les joueurs présents
        with open(os.path.join(ICI, 'etude_force_joueurs_nba.json'), encoding='utf-8') as f:
            G2 = json.load(f)
        out['force_joueurs'] = {'paquet': G2.get('paquet'), 'retenue': bool((G2.get('verdict') or {}).get('retenu')),
                                'n': ((G2.get('juge') or {}).get('avant') or {}).get('n'),
                                'gain_log_loss': (G2.get('juge') or {}).get('gain_log_loss'),
                                'pire_tranche_avant': ((G2.get('juge') or {}).get('avant') or {}).get('pire_ecart_tranche_pts'),
                                'pire_tranche_apres': ((G2.get('juge') or {}).get('apres') or {}).get('pire_ecart_tranche_pts')}
    except (OSError, ValueError, AttributeError):
        pass
    try:
        R = regles_nba()['stats']
        c80 = [x['couverture_80'] for x in R.values() if x['affiche_80'] and x['couverture_80'] is not None]
        c50 = [x['couverture_50'] for x in R.values() if x['affiche_50'] and x['couverture_50'] is not None]
        out['joueurs'] = {'couverture_min': min(c80), 'couverture_max': max(c80), 'couverture_50_min': min(c50),
                          'couverture_50_max': max(c50), 'stats': len(c80),
                          'calibrees': sorted(s for s, x in R.items() if x['table'])}
        RR = regles_nba()
        if RR.get('v2'):                                          # 913 : le modèle joueurs « v2 » (contexte du match)
            out['joueurs'].update(v2=True, periode_v2='2023-24 → 2025-26', combinaisons=sorted(RR.get('combos') or {}),
                                  doubles=sorted(RR.get('doubles') or {}))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return out


# ------------------------------------------------------------------------------------------------ joueurs
def couches(futurs):
    """Range les matchs à venir en couches où chaque équipe ne joue qu'une fois (un joueur n'est prévu qu'avec ses
    matchs réellement joués : jamais avec un match à venir qui le précède)."""
    n, L = collections.Counter(), []
    for f in futurs:
        k = max(n[f['dom']], n[f['ext']])
        n[f['dom']] = n[f['ext']] = k + 1
        while len(L) <= k:
            L.append([])
        L[k].append(f)
    return L


def previsions_joueurs(M, futurs, rotations, recents, regles):
    """Valeurs attendues (candidat de l'étude 795 et moyenne de la saison) pour les joueurs des matchs joués récents
    (indices `recents` de M) et des matchs à venir (rotation donnée). Même calcul que l'étude : etude_nba.passe_joueurs
    et previsions_joueurs, réglages figés. Rend {(id du match, id du joueur): (candidat[16], témoin[16])}."""
    reg_eq = V.MOTEUR_795
    args = (reg_eq['ke'], reg_eq['kt'], reg_eq['r'], ('fixe', 2.5), reg_eq['kl'], reg_eq['depart'])
    PM = E.possessions(M, *args)
    out = {}
    L = couches(futurs) or [[]]
    # 913 : la veille et le match à venir précédent de chaque équipe se lisent sur TOUS les matchs à venir (une couche
    # ne contient pas le match à venir de la veille)
    ordre = sorted(futurs, key=lambda f: (f['date'], f['id']))
    VF = {m['id']: (m['veille_dom'], m['veille_ext']) for m in avec_veille(list(M) + ordre)[len(M):]}
    avant, der = {}, {}
    for f in ordre:
        for code in (f['dom'], f['ext']):
            if code in der:
                avant[(f['id'], code)] = der[code]
            der[code] = f['jour']
    for k, couche in enumerate(L):
        faux = []
        for f in couche:
            J = {c: [[pid, nom] + [0] * 18 for pid, nom in rotations.get((f['id'], c), [])] for c in (f['dom'], f['ext'])}
            vd, ve = VF.get(f['id'], (0, 0))
            faux.append(dict(f, exploitable=True, pd=0, pe=0, poss=100.0, rythme=100.0, minutes_equipe=240.0, joueurs=J, faux=True,
                             veille_dom=vd, veille_ext=ve))
        P = {c: np.concatenate([PM[c], [E.possessions(M + [g], *args)[c][-1] for g in faux]]) for c in PM}
        tout = M + faux
        C = E.passe_joueurs(tout, P)
        veux = set(range(len(M), len(tout))) | (set(recents) if k == 0 else set())
        idx = np.flatnonzero(np.isin(C['match'], np.fromiter(veux, dtype=np.int64, count=len(veux)))) if veux else np.array([], dtype=int)
        if not len(idx):
            continue
        sub = {c: C[c][idx] for c in ('match', 'temoin', 'num', 'den', 'minutes', 'ctx', 'ligue')}
        cand = E.previsions_joueurs(sub, regles['reglages'])
        ad68 = {}
        T68 = dict(regles.get('tables_1168') or {})
        if 'deux_points' in (regles.get('tables_1169') or {}):   # 1169 : le 2 points a besoin de son adresse
            T68.setdefault('deux_points', regles['tables_1169']['deux_points']['A'])
        T68 = {k: v for k, v in T68.items() if k in ('t3_reussis', 'deux_points')}
        for k, v in ((regles.get('tables_1171') or {}).get('lois') or {}).items():   # 1171 : les trois adresses
            T68.setdefault(k, v)
        for k, v in (regles.get('tables_1174') or {}).items():                    # 1174 : adresse à 3 points
            T68.setdefault(k, v['A'])
        for k, v in (regles.get('adresses_1177') or {}).items():                  # 1177 : combinaisons
            T68.setdefault(k, v)
        if 'lf_reussis' in (regles.get('tables_1170') or {}):
            T68.setdefault('lf_reussis', regles['tables_1170']['lf_reussis']['A'])
        if T68:                                                # 1168 : son adresse (3 points, 2 points) avant chaque match
            import etude_tables_joueur_nba as TJ
            yy = np.asarray(C['y'], dtype=float)
            joue = (yy[:, 0] > 0) & np.array([not tout[int(i)].get('faux') for i in C['match']], dtype=bool)
            t3r, t3t = yy[:, W.IX['t3_reussis']], yy[:, W.IX['t3_tentes']]
            vol = {'t3_reussis': (t3r, t3t),
                   'deux_points': (yy[:, W.IX['tirs_reussis']] - t3r, yy[:, W.IX['tirs_tentes']] - t3t),
                   'lf_reussis': (yy[:, W.IX['lf_reussis']], yy[:, W.IX['lf_tentes']])}
            for st, A68 in T68.items():
                ad68[st] = TJ.adresse_par_ligne(C['match'], list(C['pid']), vol[st][0], vol[st][1], joue,
                                                float(A68['ligue']), float(A68['K']))
        v2 = None
        if regles.get('v2'):                                   # 913 : le contexte du match (mêmes calculs que l'étude)
            mu = E.ecart_attendu(P, V.FIGE_795['repos_fixe'], avec_veille(tout))
            Fv = W.passe_v2(tout, P, mu, garder=set(int(i) for i in C['match'][idx]))
            for (i, pid), x in Fv.items():                     # un match à venir APRÈS un autre match à venir de l'équipe
                g = tout[i]
                if g.get('faux'):
                    code = g['dom'] if x['domicile'] else g['ext']
                    d0 = avant.get((g['id'], code))
                    if d0:
                        x['repos'] = min(10, (dt.date.fromisoformat(g['jour']) - dt.date.fromisoformat(d0)).days)
                        x['retour'] = 0
            Z = W.matrices({'match': sub['match'], 'pid': [C['pid'][n] for n in idx], 'temoin': sub['temoin']}, Fv, cand)
            v2 = W.predire(Z, regles['v2']['coefs'])
            for r, n in enumerate(idx):                       # 1206 : joueurs nouveaux dans leur équipe
                if float(Z['nouveau'][r]) > 0.5:
                    NOUVEAUX_1206.add((tout[int(C['match'][n])]['id'], C['pid'][n]))
            futurs_idx = [r for r, n in enumerate(idx) if tout[int(C['match'][n])].get('faux')]
            pq = {}
            if futurs_idx:                                     # 924 : « Pourquoi cette projection ? » (matchs à venir)
                Zf = {k_: (v_[futurs_idx] if hasattr(v_, '__len__') and len(v_) == len(idx) else v_) for k_, v_ in Z.items()}
                for r, d_ in zip(futurs_idx, W.decomposer(Zf, regles['v2']['coefs'])):
                    pq[r] = d_
        for r, n in enumerate(idx):
            out[(tout[int(C['match'][n])]['id'], C['pid'][n])] = (cand[r], sub['temoin'][r].astype(float),
                                                                    None if v2 is None else v2[r],
                                                                    (pq.get(r) if v2 is not None else None),
                                                                    ({st: round(float(a_[n]), 5) for st, a_ in ad68.items()} or None))
    return out


def force_joueurs_b(chemin=None):
    """914 : le coefficient b de la correction par les joueurs si l'étude l'a RETENUE, sinon None."""
    try:
        with open(chemin or os.path.join(ICI, 'etude_force_joueurs_nba.json'), encoding='utf-8') as f:
            X = json.load(f)
        return float(X['b']) if (X.get('verdict') or {}).get('retenu') else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def corriger_par_joueurs(b, p_dom, ecart, f, rots, prev):
    """914 : % domicile corrigé (même calcul que l'étude) — points attendus des présents (v2) ramenés à 240 minutes,
    x = (points dom − points ext) − écart attendu ; p' = logistique(logit(p) + b·x/10). None s'il manque des joueurs."""
    if b is None or p_dom is None or ecart is None:
        return None
    pts = []
    for code in (f['dom'], f['ext']):
        P_, Mi = 0.0, 0.0
        for pid in rots.get(code, {}):
            d = prev.get((f['id'], pid))
            if not d or d[2] is None:
                continue
            P_ += float(d[2][W.IX['points']])
            Mi += float(d[2][W.IX['minutes']])
        if Mi < 100:
            return None
        pts.append(P_ * 240.0 / Mi)
    x = (pts[0] - pts[1]) - float(ecart)
    return arrondi(100 * float(G.corriger(p_dom / 100.0, x, b)))


# ------------------------------------------------------------------------------------------------ 1081 : le worker
# 1081 (18/12/2026, Lucas : « on ne peut pas se fier à GitHub. Il faut passer par le worker. ») — LES ENTRÉES DU %
# RECALÉ PAR LE WORKER. À chaque passage, pour chaque match à venir, ce script écrit au coffre PRIVÉ
# (prive/nba/absents_entrees.json) tout ce qu'il faut pour refaire, en JavaScript et sans Python, le % publié avec
# une autre liste d'absents (workers/algo/worker.js, nbaAbsents, qui lit les blessures ESPN toutes les 10 minutes) :
#   - le modèle « vivant + absences » (modele_nba) : écart attendu sans aucun absent (mu0), pente du jour, les trois
#     coefficients des absences (0 tant que la garde 801 les tient à 0) et, pour chaque joueur des 10 dernières
#     feuilles de l'équipe, sa part [minutes/48, production, plus-minus] — exactement ce que modele_nba._absences
#     additionne (poids 1 pour Out et Doubtful, 0,5 pour Questionable, plafond de 200 minutes par équipe) ;
#   - la correction 914 par les joueurs présents : points et minutes attendus (v2) de chaque joueur de la rotation,
#     tels que ce passage les a calculés (« pts », « mn »), et, pour l'affichage « % d'avant absences » et le cas
#     d'un retour, les mêmes sans retirer aucun absent annoncé (« pts0 », « mn0 ») ; le coefficient b.
# Le calcul est le même que construire (vérifié par tests/test_nba_absents_1081.py) ; le modèle ne change pas.
CLE_ENTREES_1081 = 'prive/nba/absents_entrees.json'
CLE_ABSENTS_1081 = 'site/algo/nba_absents.json'       # la surcouche écrite par le worker (lue pour le % figé)
PLAFOND_ABS_MIN = 200.0 / 48.0                  # modele_nba._absences : au plus 200 minutes perdues par équipe


def contributions_absences(et, m, ids):
    """1081 : pour le match à venir m et l'état « vivant + absences » et : (mu0, pente, [3 coefficients], {pid: [code,
    minutes/48, production, plus-minus]}). Mêmes calculs que modele_nba._voir / _absences / _prevision, SANS rien
    changer à l'état (la pente du jour est remise comme elle était). ids : {code: {clé du nom: pid}}."""
    sauve = (et['pente'], et['jour_pente'])
    mm = dict(m)
    mm.setdefault('type', 'reguliere')
    mm.setdefault('heure_ny', 19 * 60)
    try:
        V._pente_du_jour(et, mm['jour'])
        v = V._voir(et, mm, {mm['dom']: [], mm['ext']: []})
        pr = V._prevision(et, v)
        pente = float(et['pente'])
    finally:
        et['pente'], et['jour_pente'] = sauve
    beta = [0.0, 0.0, 0.0]
    if et['e1'] is not None and et['e1'].n >= 50 and len(et['abs_pos']) == 3 and V.absences_actives(et):
        beta = [float(et['e1'].beta[k]) for k in et['abs_pos']]
    gbar = et['ligue_sj'] / et['ligue_min'] if et['ligue_min'] > 0 else 0.0
    parts = {}
    for code in (mm['dom'], mm['ext']):
        hist = et['feuilles'].get(code, ()) if et['saison_feuilles'].get(code) == mm['saison'] else ()
        moy = collections.defaultdict(float)
        for f_ in hist:
            for k, x in f_.items():
                moy[k] += x / len(hist)
        for cle, mn in moy.items():
            pid = (ids.get(code) or {}).get(cle)
            if mn <= 0 or not pid:
                continue
            j = et['joueurs'].get(cle)
            e = ((j[0] + 200.0 * gbar) / (j[1] + 200.0) - gbar) if j else 0.0
            r = j[2] / (j[1] + 1000.0) if j else 0.0
            parts[str(pid)] = [code, mn / 48.0, mn * e, mn * r]
    return float(pr['mu']), pente, beta, parts


def entrees_match(b, f, info, pv, p_pub, bj, contrib, prev, prev0, rots0, eq=None, d_1251=0.0):
    """1081 : les entrées du worker pour un match à venir (voir l'en-tête du bloc). Rien de public ici : coffre privé."""
    mu0, pente, beta, parts = contrib
    J = {}
    for pid, x in parts.items():
        J[pid] = {'c': 'dom' if x[0] == f['dom'] else 'ext', 'a': [round(x[1], 6), round(x[2], 6), round(x[3], 6)]}
    for camp in ('dom', 'ext'):
        code = f[camp]
        for pid, o in (rots0.get(code) or {}).items():
            e = J.setdefault(str(pid), {'c': camp})
            e['nom'] = o[0]
            d0 = prev0.get((f['id'], pid))
            if d0 and d0[2] is not None:
                e['pts0'] = round(float(d0[2][W.IX['points']]), 4)
                e['mn0'] = round(float(d0[2][W.IX['minutes']]), 4)
        for pid, o in (info['rots'].get(code) or {}).items():
            e = J.setdefault(str(pid), {'c': camp})
            e['nom'] = o[0]
            e['rot'] = 1
            d = prev.get((f['id'], pid))
            if d and d[2] is not None:
                e['pts'] = round(float(d[2][W.IX['points']]), 4)
                e['mn'] = round(float(d[2][W.IX['minutes']]), 4)
            if (eq or {}).get((f['id'], code, pid)) is not None:
                e['eq'] = round(eq[(f['id'], code, pid)], 4)    # points de l'équipe (240 min) s'il manque, recalculés
    ids_de = lambda D: sorted({str(x[0]).split(':', 1)[1] for c in ('dom', 'ext') for x in D.get(c) or [] if x[0]})
    return {'debut': f['date'], 'dom': f['dom'], 'ext': f['ext'], 'p': p_pub, 'avec_absences': bool(pv['rapport_utilise']),
            'absents': ids_de(info['absents']), 'incertains': ids_de(info['incertains']),
            'mu0': round(mu0, 6), 'pente': round(pente, 8), 'beta': [round(x, 8) for x in beta],
            'b914': bj, 'joueurs': J, 'r1251': round(float(d_1251 or 0.0), 6)}


SCENARIOS_1081 = 8                              # les 8 joueurs de chaque rotation qui jouent le plus : absence rejouée


def points_equipe(f, code, L, prev):
    """914 : points attendus de l'équipe ramenés à 240 minutes (même somme que corriger_par_joueurs) ; None si moins
    de 100 minutes attendues."""
    P_, Mi = 0.0, 0.0
    for pid in L:
        d = prev.get((f['id'], pid))
        if not d or d[2] is None:
            continue
        P_ += float(d[2][W.IX['points']])
        Mi += float(d[2][W.IX['minutes']])
    return P_ * 240.0 / Mi if Mi >= 100 else None


def scenarios_1081(M, futurs, infos, rotations, prev, regles, n=SCENARIOS_1081):
    """1081 : pour les n joueurs de chaque rotation qui jouent le plus, l'absence REJOUÉE avec le modèle des joueurs
    (les coéquipiers récupèrent ses minutes : previsions_joueurs sans lui) → {(match, code, pid): points de l'équipe
    ramenés à 240 minutes}. Un appel de previsions_joueurs par rang (le k-ième de chaque équipe, toutes à la fois) :
    le worker additionne ces écarts quand plusieurs joueurs manquent. Rien de publié ; le % de GitHub ne change pas."""
    out = {}
    ordre = {}
    for f in futurs:
        for code in (f['dom'], f['ext']):
            L = [pid for pid in infos[f['id']]['rots'][code]
                 if prev.get((f['id'], pid)) and prev[(f['id'], pid)][2] is not None]
            L.sort(key=lambda pid: -float(prev[(f['id'], pid)][2][W.IX['minutes']]))
            ordre[(f['id'], code)] = L
    for k in range(n):
        rot_k, retire = {}, {}
        for (fid, code), L in ordre.items():
            j = L[k] if len(L) > k else None
            rot_k[(fid, code)] = [(pid, nom) for pid, nom in rotations[(fid, code)] if pid != j]
            if j is not None:
                retire[(fid, code)] = j
        if not retire:
            break
        prev_k = previsions_joueurs(M, futurs, rot_k, [], regles)
        F_ = {f['id']: f for f in futurs}
        for (fid, code), j in retire.items():
            v = points_equipe(F_[fid], code, [pid for pid, _ in rot_k[(fid, code)]], prev_k)
            if v is not None:
                out[(fid, code, j)] = v
    return out


def _rond1(x):
    """1081 : arrondi au dixième « à la JavaScript » (Math.round : moitié vers le haut), comme le worker."""
    return math.floor(x * 10 + 0.5) / 10


def _naif(J, c, sans, kp, km, rot):
    """1081 : points de l'équipe c ramenés à 240 minutes sans les joueurs `sans` (projections telles quelles)."""
    P_, Mi = 0.0, 0.0
    for pid, x in J.items():
        if x['c'] != c or pid in sans or (rot and not x.get('rot')) or x.get(km) is None:
            continue
        P_ += x[kp]
        Mi += x[km]
    return P_ * 240.0 / Mi if Mi >= 100 else None


def points_camp(J, c, A_, base):
    """1081 : points de l'équipe c (240 minutes) avec les absents A_. Sans retrait (base faux) : projections « pts0 »,
    somme directe. Sinon : la rotation du passage GitHub ; chaque absent de plus retire son écart REJOUÉ (« eq ») ou, au-
    delà des 8 premiers, l'écart direct multiplié par la médiane (bornée de 0 à 2) des rapports rejoué / direct de
    l'équipe. Plusieurs absents : l'écart direct de l'ensemble, multiplié par (somme des écarts rejoués) / (somme des
    écarts directs) — mesuré sur rejeu plus juste que la simple somme."""
    if not base:
        return _naif(J, c, A_, 'pts0', 'mn0', False)
    b0 = _naif(J, c, set(), 'pts', 'mn', True)
    if b0 is None:
        return None
    S = sorted(pid for pid, x in J.items() if x['c'] == c and pid in A_ and x.get('rot') and x.get('mn') is not None)
    if not S:
        return b0
    R = []
    for pid, x in sorted(J.items()):
        if x['c'] == c and x.get('rot') and x.get('eq') is not None:
            n_ = _naif(J, c, {pid}, 'pts', 'mn', True)
            if n_ is not None and abs(n_ - b0) > 1e-9:
                R.append(min(2.0, max(0.0, (x['eq'] - b0) / (n_ - b0))))
    R.sort()
    k = 1.0 if not R else (R[len(R) // 2] if len(R) % 2 else (R[len(R) // 2 - 1] + R[len(R) // 2]) / 2)
    v = b0
    ex, na = 0.0, 0.0
    for pid in S:
        x = J[pid]
        n_ = _naif(J, c, {pid}, 'pts', 'mn', True)
        if n_ is None:
            return None
        d_ = (x['eq'] - b0) if x.get('eq') is not None else k * (n_ - b0)
        v += d_
        ex += d_
        na += n_ - b0
    if len(S) > 1 and abs(na) > 1e-9:         # plusieurs absents : forme de l'écart direct, à l'échelle des écarts rejoués
        nS = _naif(J, c, set(S), 'pts', 'mn', True)
        if nS is None:
            return None
        return b0 + (ex / na) * (nS - b0)
    return v


def recaler_1081(e, absents, incertains, raccourci=True):
    """1081 : MIROIR PYTHON du calcul du worker (workers/algo/worker.js, recalerNBA) — % domicile pour ces absents
    (Out, Doubtful : poids 1, retirés de la rotation) et incertains (Questionable : poids 0,5, gardés), à partir des
    entrées e. Rend (% recalé, % sans aucun absent avec les mêmes incertains) ; None si les entrées manquent.
    Absents déjà retirés par le passage GitHub (e['absents']) : toujours comptés (union : un retour attend le passage
    GitHub suivant). Projections du % recalé : celles du passage (« pts », « mn », rotation sans ses absents) ; du %
    sans absent : celles calculées sans rien retirer (« pts0 », « mn0 »). raccourci : mêmes annoncés (absents ET
    incertains) que le passage GitHub qui a lu le rapport → son % tel quel."""
    if not e or e.get('mu0') is None or e.get('pente') is None:
        return None
    A = set(map(str, absents)) | set(map(str, e.get('absents') or []))
    Q = set(map(str, incertains)) - A
    J = e.get('joueurs') or {}
    d1251 = float(e.get('r1251') or 0.0)                      # 1251 : même décalage que le worker

    def un(A_, Q_, base):
        return RES.decaler(un0(A_, Q_, base), d1251)

    def un0(A_, Q_, base):
        pertes = {'dom': [0.0, 0.0, 0.0], 'ext': [0.0, 0.0, 0.0]}
        for pid, x in J.items():
            w = 1.0 if pid in A_ else 0.5 if pid in Q_ else 0.0
            if w and x.get('a'):
                for k in range(3):
                    pertes[x['c']][k] += w * x['a'][k]
        for c in pertes:
            pertes[c][0] = min(pertes[c][0], PLAFOND_ABS_MIN)
        mu = e['mu0'] + sum(e['beta'][k] * (pertes['ext'][k] - pertes['dom'][k]) for k in range(3))
        p = _rond1(100.0 / (1.0 + math.exp(-e['pente'] * mu)))
        ecart = _rond1(mu)
        b = e.get('b914')
        if b is None:
            return p
        pts = {}
        for c in ('dom', 'ext'):
            v = points_camp(J, c, A_, base)
            if v is None:
                return p
            pts[c] = v
        q = min(max(p / 100.0, 1e-6), 1 - 1e-6)
        return _rond1(100.0 / (1.0 + math.exp(-(math.log(q / (1 - q)) + b * ((pts['dom'] - pts['ext']) - ecart) / 10.0))))
    if raccourci and e.get('avec_absences') and A == set(map(str, e.get('absents') or [])) \
            and Q == set(map(str, e.get('incertains') or [])) - A and e.get('p') is not None:
        p = float(e['p'])                       # mêmes annoncés que le passage GitHub : son %, tel quel
    else:
        p = un(A, Q, True)
    return p, un(set(), Q, False)


def avec_veille(L):
    """913 : veille_dom / veille_ext (match la veille, jour de New York) pour les matchs qui ne les ont pas (à venir)."""
    der, out = {}, []
    for m in L:
        j = dt.date.fromisoformat(m['jour'])
        if 'veille_dom' not in m or 'veille_ext' not in m:
            m = dict(m, veille_dom=int(der.get(m['dom']) == j - dt.timedelta(days=1)),
                     veille_ext=int(der.get(m['ext']) == j - dt.timedelta(days=1)))
        der[m['dom']] = der[m['ext']] = j
        out.append(m)
    return out


def saison_des_joueurs(M, saison):
    """Passe sur la saison en cours → (jeux par joueur {pid: [(jour, équipe, adversaire, 'D'|'E', ligne)]}, feuilles
    par équipe {code: [(indice, match)]})."""
    jeux, par_eq = collections.defaultdict(list), collections.defaultdict(list)
    for i, m in enumerate(M):
        if m['saison'] != saison:
            continue
        for code, adv, lieu in ((m['dom'], m['ext'], 'D'), (m['ext'], m['dom'], 'E')):
            par_eq[code].append((i, m))
            if m.get('exploitable'):
                for j in m['joueurs'][code]:
                    jeux[j[0]].append((m['jour'], code, adv, lieu, j))
    return jeux, par_eq


def rotation(par_eq, jeux, code, n=ROTATION_N):
    """Les joueurs de l'équipe sur ses n dernières feuilles exploitables, toujours dans l'équipe (dernier match joué
    sous ce maillot) : {pid: [nom, matchs joués sur n, n, absent des 2 derniers ?]}."""
    vus = [m for _, m in par_eq.get(code, []) if m.get('exploitable')][-n:]
    out = {}
    for k, m in enumerate(vus):
        for j in m['joueurs'][code]:
            o = out.setdefault(j[0], [j[1], 0, len(vus), True])
            o[0] = j[1]
            o[1] += 1
            if k >= len(vus) - 2:
                o[3] = False
    return {pid: o for pid, o in out.items() if jeux[pid] and jeux[pid][-1][1] == code}


def annonces(m, rapport, effectifs):
    """Le rapport officiel pour ce match → ({camp: absents}, {camp: incertains}), chaque joueur [id, nom, statut,
    raison] (id 'N:<id ESPN>' si le joueur est reconnu dans l'effectif de la saison, sinon null)."""
    A, Q = {'dom': [], 'ext': []}, {'dom': [], 'ext': []}
    if not rapport:
        return A, Q
    for camp in ('dom', 'ext'):
        code = m[camp]
        eff = effectifs.get(code) or {}
        for x in rapport.get('lignes') or []:
            if x[0] != m['jour'] or x[1] != code or x[4] not in STATUTS_ABSENT + STATUTS_INCERTAIN:
                continue
            cle = x[3]
            if cle not in eff and cle:                             # même nom de famille, un seul candidat (comme le modèle)
                c = [k for k in eff if k.split()[-1:] == cle.split()[-1:]]
                cle = c[0] if len(c) == 1 else cle
            pid, nom = eff.get(cle, (None, x[2]))
            (A if x[4] in STATUTS_ABSENT else Q)[camp].append([f'{COMP}:{pid}' if pid else None, nom, x[4], x[5]])
    return A, Q


# ------------------------------------------------------------------------------------------------ document
def construire(M, brut_a_venir, rapports, maintenant, rejeux=None, regles=None, rapports_affiches=None, entrees=None):
    """Le document NBA (forme de l'Europe). rapports : {jour: rapport de fin d'après-midi} (celui du %) ;
    rapports_affiches : {jour: dernier rapport paru}, pour la liste des absents (à défaut : rapports).
    1081 : entrees (dict) → rempli, pour chaque match à venir, des entrées du % recalé par le worker (entrees_match)."""
    regles = regles or regles_nba()
    rejeux = rejeux or F.rejouer_tout(M, rapports)
    rapports_affiches = rapports_affiches or rapports
    (Pv, et_v), (Pa, et_a) = rejeux['vivant'], rejeux['absences']
    saison = M[-1]['saison'] if M else None
    futurs = F.preparer_a_venir(brut_a_venir, maintenant, {m['id'] for m in M})
    if futurs:
        saison = max(saison or 0, max(f['saison'] for f in futurs))
    jour_ny = E.new_york(F.iso(maintenant)).date()
    limite = (jour_ny - dt.timedelta(days=JOURS_FINIS)).isoformat()
    recents = [i for i, m in enumerate(M) if m['saison'] == saison and m['jour'] >= limite]
    jeux, par_eq = saison_des_joueurs(M, saison)
    effectifs = collections.defaultdict(dict)                 # {code: {clé du nom: (id, nom)}} — dernier maillot
    for pid, L in jeux.items():
        effectifs[L[-1][1]][E.cle_nom(L[-1][4][1])] = (pid, L[-1][4][1])
    # matchs à venir : rapport, absents, rotation
    infos, rotations = {}, {}
    rotations0, rots0 = {}, {}                                # 1081 : la rotation sans retirer aucun absent annoncé
    for f in futurs:
        r_aff = rapports_affiches.get(f['jour']) or rapports_affiches.get(jour_ny.isoformat())
        A, Q = annonces(f, r_aff, effectifs)
        couvert = bool(r_aff and any(x[0] == f['jour'] for x in r_aff.get('lignes') or []))
        hors = {x[0] for c in ('dom', 'ext') for x in A[c] if x[0]}
        doute = {x[0] for c in ('dom', 'ext') for x in Q[c] if x[0]}
        rots = {}
        for code in (f['dom'], f['ext']):
            R0 = rotation(par_eq, jeux, code)
            R = {pid: o for pid, o in R0.items() if f'{COMP}:{pid}' not in hors}
            rots[code] = R
            rotations[(f['id'], code)] = [(pid, o[0]) for pid, o in R.items()]
            rots0[(f['id'], code)] = R0                         # 1081
            rotations0[(f['id'], code)] = [(pid, o[0]) for pid, o in R0.items()]
        infos[f['id']] = {'absents': A, 'incertains': Q, 'doute': doute, 'rots': rots,
                          'rapport': {'nom': r_aff.get('nom'), 'heure_ny': r_aff.get('heure')} if couvert else None}
    prev = previsions_joueurs(M, futurs, rotations, recents, regles)
    bj = force_joueurs_b() if regles.get('v2') else None      # 914 : la correction suppose les joueurs v2
    prev0 = {}
    if entrees is not None and bj is not None:                # 1081 : projections sans retrait (seulement s'il y en a eu)
        prev0 = prev if rotations0 == rotations else previsions_joueurs(M, futurs, rotations0, [], regles)
    ids_1081 = {code: {cle: pid for cle, (pid, _) in D_.items()} for code, D_ in effectifs.items()}
    eq_1081 = scenarios_1081(M, futurs, infos, rotations, prev, regles) if entrees is not None and bj is not None else {}
    # face-à-face : l'historique complet des seuls joueurs des matchs à venir
    besoin = {pid for L in rotations.values() for pid, _ in L}
    hist = collections.defaultdict(list)
    if besoin:
        for m in M:
            if not m.get('exploitable'):
                continue
            for code, adv, lieu in ((m['dom'], m['ext'], 'D'), (m['ext'], m['dom'], 'E')):
                for j in m['joueurs'][code]:
                    if j[0] in besoin:
                        hist[j[0]].append((m['jour'], adv, lieu, j))
    matchs = []

    def bloc_de(m, fini):
        b = {'id': f"{COMP}{m['saison']}_{m['id']}", 'comp': COMP, 'date': m['jour'], 'heure': paris(m['date']),
             'tour': TOURS.get(m.get('type'), 'RS'), 'statut': 'termine' if fini else 'a_venir',
             'dom': {'code': m['dom'], 'nom': NOMS_FRANCHISES.get(m['dom'], m['dom'])},
             'ext': {'code': m['ext'], 'nom': NOMS_FRANCHISES.get(m['ext'], m['ext'])},
             'debut': m['date'], 'en_rodage': True}
        if m.get('neutre') is True:
            b['neutre'] = True                       # 840 : terrain neutre (ESPN) — aucun avantage du terrain compté
        return b

    for i in recents:
        m = M[i]
        avec = bool(Pa['rapport'][i])
        P = Pa if avec else Pv
        b = bloc_de(m, True)
        sc = SA.score_entier((P['total'][i] + P['mu'][i]) / 2, (P['total'][i] - P['mu'][i]) / 2, P['p'][i])   # 1076
        b.update({'p_dom': arrondi(100 * P['p'][i]), 'score_dom': float(sc[0]),
                  'score_ext': float(sc[1]), 'avec_absences': avec,
                  'pd': m['pd'], 'pe': m['pe']})
        Q = quarts_valides(m)
        if Q:
            b['quarts'] = Q                          # 891 : [[dom, ext]] par quart-temps (et prolongation)
        J = {}
        for camp in ('dom', 'ext'):
            L = []
            for j in (m['joueurs'][m[camp]] if m.get('exploitable') else []):
                d = prev.get((m['id'], j[0]))
                if d is None:
                    continue
                s_, ex_ = joueur_s_extras(regles, d, m.get('type'), nouveau=(m['id'], j[0]) in NOUVEAUX_1206)
                L.append(dict({'id': f'{COMP}:{j[0]}', 'nom': j[1], 's': s_, 'r': valeurs18(j)}, **ex_))
            L.sort(key=lambda x: -(x['s'].get('minutes') or [0])[0])
            J[camp] = L
        b['joueurs'] = J
        matchs.append(b)
    reg_1251 = RES.reglage_retenu()                         # 1251 : None si l'étude n'a rien retenu
    for f in futurs:
        info = infos[f['id']]
        r = F.rapport_utilisable(rapports, f, maintenant, rapports_affiches)   # 895 : matchs avant 18 h 30 (New York)
        pv = V.prevoir(et_a, f, r) if r is not None else None
        if pv is None or not pv['rapport_utilise']:
            pv = V.prevoir(et_v, f)
        b = bloc_de(f, False)
        pj = corriger_par_joueurs(bj, pv['p_dom'], pv.get('ecart'), f, info['rots'], prev)     # 914
        # 1076 (18/12/2026, Lucas : « lorsqu'un % de matchs comme le 53-47, que ça ne fasse pas égalité sur le score
        # proposé ») : scores entiers jamais à égalité et dans le sens du % PUBLIÉ — ici souvent le % corrigé par les
        # joueurs présents (914), qui peut s'écarter du score du modèle (basket/score_affiche.py)
        p_pub = pj if pj is not None else pv['p_dom']
        # 1251 (31/12/2026, Lucas : « Lance l'étude ») : la variante retenue par basket/nba/etude_residu_nba.py — l'écart
        # victoires réelles − attendues des 20 derniers matchs, en décalage du logit ; le worker le rejoue (entrées « r1251 »)
        d_1251 = RES.decalage_courant(M, Pv['p'], f['saison'], f['dom'], f['ext'], reg_1251)
        p_pub = RES.decaler(p_pub, d_1251)
        if entrees is not None:                               # 1081 : ce qu'il faut au worker pour recaler ce %
            try:
                entrees[b['id']] = entrees_match(b, f, info, pv, p_pub, bj, contributions_absences(et_a, f, ids_1081),
                                                 prev, prev0, {c: rots0.get((f['id'], c)) or {} for c in (f['dom'], f['ext'])},
                                                 eq_1081, d_1251)
            except Exception as x:  # noqa: BLE001 — sans entrées, le worker ne touche pas à ce match
                print('1081 : entrées du worker non préparées :', type(x).__name__, flush=True)
        sc = SA.score_entier(pv['score_dom'], pv['score_ext'], p_pub / 100.0)
        b.update({'p_dom': p_pub, 'score_dom': float(sc[0]), 'score_ext': float(sc[1]),
                  'avec_absences': bool(pv['rapport_utilise']), 'rapport': info['rapport'],
                  'rapport_pct': heure_rapport_paris(f['jour'], r.get('heure')) if pv['rapport_utilise'] and r else None,   # 894
                  'absents': RA.listes_publiques(info['absents']), 'incertains': RA.listes_publiques(info['incertains'])})
        pf = profil_1263(p_pub / 100.0, pv['score_dom'] + pv['score_ext'])   # 1263 : le « déjà vu » du profil (descriptif)
        if pf:
            b['profil'] = pf
        # 1110 (21/12/2026, Lucas : « des paliers total, écart et points de chaque équipe, avec le % de l'algo ») :
        # centres = le score attendu du modèle (vivant + absences), écart ancré sur le % PUBLIÉ (p_pub) ;
        # validés par l'étude 1110 (basket/etude_paliers_basket.json) ; retirés des matchs verrouillés (version libre)
        PAL.ajouter(b, COMP, pv['score_dom'], pv['score_ext'], p_pub / 100.0)
        # 1075 (18/12/2026, Lucas : « les raisons d'absence NBA sont en anglais ») : dans le fichier public, chaque
        # annoncé est [id, nom, statut, raison en français, raison en anglais reconstruite] (basket/raisons_absence.py) ;
        # la raison brute du rapport officiel reste dans les calculs (annonces), jamais dans le fichier.
        J = {}
        for camp, adv in (('dom', f['ext']), ('ext', f['dom'])):
            L = []
            for pid, o in info['rots'][f[camp]].items():
                d = prev.get((f['id'], pid))
                if d is None:
                    continue
                s_, ex_ = joueur_s_extras(regles, d, f.get('type'), nouveau=(f['id'], pid) in NOUVEAUX_1206)
                e = dict({'id': f'{COMP}:{pid}', 'nom': o[0], 's': s_, 'presence': [o[1], o[2]]}, **ex_)
                if len(d) > 3 and d[3]:
                    e['pq'] = d[3]                             # 924 : la projection décomposée (Plus)
                try:                                              # 938 : note de performance attendue (étude retenue)
                    import notes_perf as NP
                    na = NP.note_attendue(COMP, e['s'])
                    if na:
                        e['na'] = na
                except Exception:  # noqa: BLE001
                    pass
                if e['id'] in info['doute'] or o[3]:
                    e['incertain'] = 1                          # annoncé « Questionable », ou absent des 2 derniers matchs
                h = [x for x in hist.get(pid, []) if x[1] == adv and x[0] < f['jour']][-H2H_N:][::-1]
                e['h2h'] = [[x[0], x[2]] + valeurs18(x[3]) for x in h]
                L.append(e)
            L.sort(key=lambda x: -(x['s'].get('minutes') or [0])[0])
            J[camp] = L
        b['joueurs'] = J
        matchs.append(b)
    # bilan de la saison : le % d'avant-match rejoué (vivant + absences si rapport, sinon vivant)
    bilan = {}
    for i, m in enumerate(M):
        if m['saison'] != saison:
            continue
        p = (Pa if Pa['rapport'][i] else Pv)['p'][i]
        b = bilan.setdefault(COMP, {'n': 0, 'ok': 0})
        b['n'] += 1
        b['ok'] += int((p >= 0.5) == (m['pd'] > m['pe']))
    # équipes et classements (saison régulière ; les 5 derniers matchs : tous)
    equipes = {}
    for code in sorted(par_eq):
        e = {'nom': NOMS_FRANCHISES.get(code, code), 'v': 0, 'd': 0, 'pour': 0, 'contre': 0, 'n': 0, 'vd': [0, 0], 've': [0, 0], 'der': []}
        for _, m in par_eq[code]:
            dom = code == m['dom']
            pf, pc = (m['pd'], m['pe']) if dom else (m['pe'], m['pd'])
            e['der'].append([m['jour'], m['ext'] if dom else m['dom'], 'D' if dom else 'E', pf, pc])
            if m.get('type', 'reguliere') != 'reguliere':
                continue
            e['n'] += 1
            e['v' if pf > pc else 'd'] += 1
            e['pour'] += pf
            e['contre'] += pc
            e['vd' if dom else 've'][0 if pf > pc else 1] += 1
        e['diff'] = e['pour'] - e['contre']
        if e['n']:
            e['pour'], e['contre'] = arrondi(e['pour'] / e['n']), arrondi(e['contre'] / e['n'])
        e['der'] = e['der'][-5:][::-1]
        equipes[f'{COMP}:{code}'] = e
    groupes = []
    for conf, nom in (('E', 'Est'), ('O', 'Ouest')):
        lignes = [[c, equipes[f'{COMP}:{c}']['v'], equipes[f'{COMP}:{c}']['d'], equipes[f'{COMP}:{c}']['diff']]
                  for c in V.LIEUX if V.LIEUX[c][2] == conf and f'{COMP}:{c}' in equipes]
        lignes.sort(key=lambda x: (-(x[1] / (x[1] + x[2]) if x[1] + x[2] else 0.0), -x[3], x[0]))
        if lignes:
            groupes.append({'phase': 'RS', 'groupe': nom, 'lignes': lignes})
    for e in equipes.values():
        e.pop('diff', None)
    joueurs = {}
    for pid, L in jeux.items():
        code = L[-1][1]
        joueurs[f'{COMP}:{pid}'] = {'nom': L[-1][4][1], 'comp': COMP, 'equipe': code,
                                    'equipe_nom': NOMS_FRANCHISES.get(code, code),
                                    'jeux': [[x[0], x[2], x[3]] + valeurs18(x[4]) for x in L[-JEUX_N:][::-1]]}
    ev = V.etat_vivant(et_v)
    dans_s = {s for s, x in regles['stats'].items() if x['affiche_80']}
    if (regles.get('tables_1168') or {}).get('deux_points') or 'deux_points' in (regles.get('tables_1169') or {}):
        dans_s.add('t2_reussis')                           # 1168 : ligne 2 points (exception de Lucas)
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'saison': saison,
            'en_rodage': True, 'comp': COMP,
            'stats': [{'cle': s, 'libelle': PE.LIBELLES[s], 'retenue': bool((s in regles['stats'] and regles['stats'][s]['algo'])
                                                                             or (s == 't2_reussis' and s in dans_s))}
                      for s in NOMS18],
            'direct_810': direct_nba_1179(),
            'stats_nba': {'absentes_de_s': [s for s in NOMS18 if s not in dans_s],
                          'sans_donnee': [s for s in NOMS18 if COLONNES18[s] is None],
                          'plus': [{'cle': s, 'libelle': lib, 'retenue': bool(regles['stats'][s]['algo'])}
                                   for s, lib in STATS_PLUS.items() if s in dans_s]},
            'matchs': matchs, 'equipes': equipes, 'classements': {COMP: groupes} if groupes else {}, 'bilan': bilan,
            'joueurs': joueurs, 'questions': {}, 'questions2': {}, 'questions_comp': {COMP: questions_nba(regles)},
            'questions_bloquees': {},                # 916 : même clés que l'Europe
            'questions_centre': {COMP: dict({s: int(x['algo']) for s, x in regles['stats'].items() if x['table']},
                                            **{s: 1 for s in (regles.get('tables_918') or {})})},
            'series': {}, 'direct_810': {},   # 810 : le modèle du restant en direct n'est appris et vérifié qu'en Europe
            'fiabilite': fiabilite_nba(),
            'projection': {}, 'force': {},           # 872 : mêmes clés que l'Europe ; 873 : projection posée par main (calendrier)
            'reperes': {COMP: {'terrain_pts': ev['terrain_pts'], 'pente': ev['pente'], 'dernier_jour': ev['dernier_jour']}}}


AVANCES_NBA = ((1, 4), (5, 9), (10, 14), (15, 19), (20, 999))      # 811 : tranches d'avance fixées à l'avance


def historique_quarts(brut, saison_en_cours, avances=AVANCES_NBA):
    """811 : {"1": [[avance_min, avance_max, n, victoires du meneur], …], "2": …, "3": …} sur les saisons terminées
    (avant saison_en_cours) dont les quarts-temps sont connus ; None si aucun match n'en a. Gardés : les matchs entre
    franchises (pas ceux des étoiles), avec un vainqueur, dont les quarts-temps font le score final."""
    C = {q: [[a, b, 0, 0] for a, b in avances] for q in (1, 2, 3)}
    n = 0
    for f in sorted(glob.glob(os.path.join(brut, 'NBA????.json.gz'))):
        try:
            s = int(os.path.basename(f)[3:7])
            if saison_en_cours is None or s >= saison_en_cours:
                continue
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                matchs = (json.load(h) or {}).get('matchs') or {}
        except (OSError, ValueError, EOFError, AttributeError):
            continue
        for m in matchs.values():
            try:
                Q, pd_, pe = m.get('quarts'), int(m['pd']), int(m['pe'])
                if (m.get('etoiles') or m.get('dom') not in E.FRANCHISES or m.get('ext') not in E.FRANCHISES or pd_ == pe
                        or min(pd_, pe) < 50 or not isinstance(Q, list) or len(Q) < 4
                        or sum(int(x[0]) for x in Q) != pd_ or sum(int(x[1]) for x in Q) != pe):
                    continue
                cumul = [sum(int(x[0]) - int(x[1]) for x in Q[:q]) for q in (1, 2, 3)]
            except (KeyError, TypeError, ValueError, IndexError, AttributeError):
                continue
            n += 1
            for q, c in zip((1, 2, 3), cumul):
                for L in C[q]:
                    if L[0] <= abs(c) <= L[1]:
                        L[2] += 1
                        L[3] += int((c > 0) == (pd_ > pe))
    return {str(q): C[q] for q in (1, 2, 3)} if n else None


def suivre(doc, suivi, maintenant_iso, lancement=None, figes=None):
    """Comme l'Europe (previsions.suivre) : fige le % de chaque match à venir (le dernier écrit avant son début,
    jamais modifié ensuite), note le résultat une fois joué, calcule le bilan depuis le lancement. Modifie doc
    (p_publie des matchs joués, bilan_direct) ; rend le suivi.
    1081 : figes = les matchs de la surcouche du worker (site/algo/nba_absents.json) — voir figer_worker."""
    S = dict(suivi or {})
    depuis = lancement or ''
    alertes = [a for a in (S.get('_alertes') or []) if a.get('debut', '') > maintenant_iso]   # 925 : matchs pas commencés
    for m in doc['matchs']:
        if (m['statut'] == 'a_venir' and m.get('p_dom') is not None and m.get('debut') and m['debut'] > maintenant_iso
                and m['debut'][:10] >= depuis):
            alertes = alertes_projections(S.get(m['id']), m, alertes)
            S[m['id']] = {'comp': m['comp'], 'debut': m['debut'], 'p_dom': m['p_dom'], 'fige_le': maintenant_iso,
                          'avec_absences': bool(m.get('avec_absences'))}
            PS.figer(S[m['id']], m, maintenant_iso)       # 920 : les projections des joueurs publiées, figées
    figer_worker(S, figes, maintenant_iso, depuis)          # 1081 : le % figé par le worker fait foi
    for m in doc['matchs']:
        x = S.get(m['id'])
        if x and m['statut'] == 'termine':
            x['pd'], x['pe'] = m['pd'], m['pe']
            m['p_publie'] = x['p_dom']
            SA.aligner(m)                                # 1076 : le score attendu dans le sens du % PUBLIÉ (celui affiché)
    B = {}
    for k, x in S.items():
        if k.startswith('_') or 'pd' not in x or x['pd'] == x['pe']:
            continue
        b = B.setdefault(x['comp'], {'n': 0, 'ok': 0, 'annonce': 0.0})
        b['n'] += 1
        b['ok'] += int((x['p_dom'] >= 50) == (x['pd'] > x['pe']))
        b['annonce'] += max(x['p_dom'], 100 - x['p_dom'])
    for b in B.values():
        b['annonce'] = arrondi(b['annonce'] / b['n'])
    doc['bilan_direct'] = {'depuis': lancement or None, **B}
    doc['bilan_periodes'] = PE.bilan_periodes(S, maintenant_iso)   # 1053 (16/12/2026, Lucas : « 7 derniers jours ») : comme l'Europe
    if alertes:
        S['_alertes'] = alertes[-200:]
    else:
        S.pop('_alertes', None)
    doc['projections_bougent'] = alertes                 # 925 : lu par le worker (favoris, Plus) ; retiré des versions libres
    PS.noter(S, doc)                                     # 920 : projections des joueurs contre le réel
    doc['bilan_joueurs'] = PS.bilan(S)
    doc['fiabilite_joueurs'] = PS.par_joueur(S, set(doc.get('joueurs') or {}))   # 943
    doc['projections_hier'] = PS.hier(S, (dt.date.fromisoformat(maintenant_iso[:10]) - dt.timedelta(days=2)).isoformat())
    return S


def figer_worker(S, figes, maintenant_iso, depuis=''):
    """1081 — RÈGLE DU % FIGÉ (écrite avant le code) : le worker (workers/algo/worker.js, nbaAbsents) fige le % recalé
    avec les absents qu'il a lus au premier passage à 6 minutes ou moins du début (« fige » : {p, le}) et ne le réécrit
    jamais : c'est la PREMIÈRE version figée dans cette fenêtre qui fait foi. Ici, elle remplace le dernier % écrit par
    GitHub avant le début, pour le bilan public, à condition : d'avoir été figée AVANT le début du match ; que le
    match ne soit pas déjà noté (score présent), sauf s'il l'a déjà été avec ce % figé (les bilans passés ne bougent
    jamais) ; d'être un match depuis le lancement. Sans % figé par le worker : la règle d'avant (le dernier % de
    GitHub). Le % de GitHub remplacé est gardé (p_github). → nombre de matchs pris."""
    n = 0
    for mid, x in (figes or {}).items():
        fz = (x or {}).get('fige') if isinstance(x, dict) else None
        if not isinstance(fz, dict) or not isinstance(fz.get('p'), (int, float)) or not isinstance(fz.get('le'), str):
            continue
        if not 0 < float(fz['p']) < 100:
            continue
        s_ = S.get(mid)
        debut = (s_ or {}).get('debut') or x.get('debut')
        if not debut or fz['le'] >= debut or debut[:10] < (depuis or ''):
            continue
        if s_ is None:
            if debut > maintenant_iso:
                continue
            S[mid] = s_ = {'comp': COMP, 'debut': debut, 'p_dom': None, 'fige_le': fz['le'], 'avec_absences': True}
        elif 'pd' in s_ and s_.get('fige_par') != 'worker':
            continue                                    # déjà noté avec le % de GitHub : on n'y touche plus
        if s_.get('fige_par') == 'worker' and s_.get('p_dom') == float(fz['p']):
            continue
        if s_.get('fige_par') != 'worker':
            s_['p_github'] = s_.get('p_dom')
        s_.update(p_dom=float(fz['p']), fige_le=fz['le'], avec_absences=True, fige_par='worker')
        n += 1
    return n


SEUIL_ALERTE_PTS, SEUIL_ALERTE_PART = 2.5, 0.15          # 925


def alertes_projections(ancien, m, alertes):
    """925 : quand le rapport officiel des blessures a servi pour ce match, les joueurs dont les points attendus ont bougé
    d'au moins 2,5 points ET 15 % depuis le passage précédent (projection figée dans le suivi). Une alerte par joueur,
    match et nouvelle valeur (la plus récente remplace l'ancienne)."""
    if not ancien or not ancien.get('joueurs') or not m.get('avec_absences'):
        return alertes
    out = list(alertes)
    for c in ('dom', 'ext'):
        for j in (m.get('joueurs') or {}).get(c) or []:
            a = ((ancien['joueurs'].get(j.get('id')) or {}).get('points') or [None])[0]
            n = ((j.get('s') or {}).get('points') or [None])[0]
            if a is None or n is None:
                continue
            if abs(n - a) >= SEUIL_ALERTE_PTS and abs(n - a) >= SEUIL_ALERTE_PART * max(a, 1.0):
                out = [x for x in out if not (x['match'] == m['id'] and x['id'] == j['id'])]
                out.append({'match': m['id'], 'debut': m['debut'], 'id': j['id'], 'nom': j.get('nom'),
                            'equipe': (m.get(c) or {}).get('nom'), 'avant': round(float(a), 1), 'apres': round(float(n), 1)})
    return out


_PROFIL_1263 = None


def profil_1263(p_dom, total):
    """1263 (01/01/2027, Lucas : « voir les différents % que l'algo estime ») — le « déjà vu » du PROFIL d'un match NBA
    (basket/nba/etude_profil_nba.py → basket/nba/profil_nba.json) : les matchs des saisons rejouées 2022-23 → 2025-26 où
    le favori était annoncé dans la même tranche de 10 points et le total dans la même tranche de 10 points ; ce qu'on
    annonçait et ce qui est arrivé (victoires du favori, total réel, victoires de 10 points ou plus, prolongations).
    Descriptif : ne change aucun %. {"n", "fav_dom", "an": [% favori, total], "re": [4], "t": [tranche %, tranche total]}."""
    global _PROFIL_1263
    if _PROFIL_1263 is None:
        try:
            with open(os.path.join(ICI, 'profil_nba.json'), encoding='utf-8') as f:
                _PROFIL_1263 = json.load(f)
        except (OSError, ValueError):
            _PROFIL_1263 = {}
    if not isinstance(p_dom, (int, float)) or not isinstance(total, (int, float)) or not _PROFIL_1263:
        return None
    pf = p_dom if p_dom >= 0.5 else 1 - p_dom
    t = [min(4, max(0, int((pf - 0.5) * 10))), min(5, max(0, int((total - 200) // 10)))]
    c = (_PROFIL_1263.get('cases') or {}).get(f"{t[0]},{t[1]}")
    if not (isinstance(c, list) and len(c) == 3 and c[0] >= int(_PROFIL_1263.get('n_case') or 30)):
        return None
    return {'n': c[0], 'fav_dom': p_dom >= 0.5, 'an': c[1], 're': c[2], 't': t}


def version_libre(doc, offerts, maintenant_iso):
    """La règle de l'Europe (previsions.version_libre) ; en plus, un match verrouillé ne porte ni absents ni rapport."""
    L = PE.version_libre(doc, offerts, maintenant_iso)
    L.pop('projections_bougent', None)                   # 925 : alertes des favoris, accès Plus seulement
    for m in L['matchs']:
        if m.get('verrou'):
            for k in ('absents', 'incertains', 'rapport', 'avec_absences', 'rapport_pct'):
                m.pop(k, None)
    return L


def version_compte(doc, offerts, maintenant_iso):
    """846 : la version libre, plus le % de chaque match verrouillé (compte gratuit confirmé, comme le tennis) ; ni
    score attendu, ni joueurs, ni absents : accès Plus."""
    L = version_libre(doc, offerts, maintenant_iso)
    P = {m['id']: m.get('p_dom') for m in doc['matchs']}
    EJ_ = {m['id']: m.get('enjeu_proj') for m in doc['matchs']}       # 873 : avec le %, l'enjeu
    for m in L['matchs']:
        if m.get('verrou') and P.get(m['id']) is not None:
            m['p_dom'] = P[m['id']]
            if EJ_.get(m['id']):
                m['enjeu_proj'] = EJ_[m['id']]
    L['acces'] = 'compte'
    return L


def cles(publier=None, lancement=None):
    """(clé du document, de la version libre, du suivi, publié ?). Rien sous site/ tant que PUBLIER_NBA est faux ou
    que la date de lancement manque."""
    publier = PUBLIER_NBA if publier is None else publier
    lancement = LANCEMENT_NBA if lancement is None else lancement
    if publier and lancement:
        return CLE_R2, CLE_LIBRE, CLE_SUIVI, True
    return CLE_APERCU, CLE_APERCU_LIBRE, CLE_APERCU_SUIVI, False


def lire_calendrier(chemin):
    """873 : basket/nba/brut/calendrier.json (collecte_nba.collecter_calendrier) → (matchs, saison) ; ([], None) sans fichier."""
    try:
        with open(chemin, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return [], None
    if not isinstance(d, dict) or not isinstance(d.get('jours'), dict):
        return [], None
    return [m for v in d['jours'].values() if isinstance(v, dict) for m in (v.get('matchs') or []) if isinstance(m, dict)], d.get('saison')


N_SIMS_NBA = 10000


def projection_nba(M, calendrier, saison, et, doc=None, n=N_SIMS_NBA, graine=0):
    """873 (11/12/2026, Lucas : « oui » à la projection NBA) : la projection de fin de saison régulière, conférence
    par conférence, par basket/projection.py (mêmes règles que l'Europe : N saisons simulées, départage victoires,
    puis confrontations directes, puis écart). Matchs restants = le calendrier complet de la collecte (saison régulière,
    ni joués, ni terminés, ni matchs des étoiles, entre deux franchises), y compris ceux contre l'autre conférence ;
    % de chaque match = l'algo vivant (sans absences : on ne les connaît pas à l'avance), EN RODAGE comme son %
    publié. Zones : 1 à 6 playoffs directs, 7 à 10 play-in. Pose l'enjeu ('enjeu_proj') sur les matchs à venir du
    document. Descriptif ; jugé à la fin de la saison. → {'N': [{groupe 'Est' | 'Ouest', …}]} ou {}."""
    import projection as PJ
    if not calendrier or saison is None:
        return {}
    joues = [m for m in M if m['saison'] == saison and m.get('type', 'reguliere') == 'reguliere']
    ids = {m['id'] for m in M}
    bilan = {c: [0, 0, 0] for c in V.LIEUX}
    h2h = {}
    for m in joues:
        for code, adv, pf, pc in ((m['dom'], m['ext'], m['pd'], m['pe']), (m['ext'], m['dom'], m['pe'], m['pd'])):
            b = bilan[code]
            b[0 if pf > pc else 1] += 1
            b[2] += pf - pc
            if pf > pc:
                h2h[(code, adv)] = h2h.get((code, adv), 0) + 1
    rest, vus = [], set()
    for c in sorted(calendrier, key=lambda c: (str(c.get('date')), str(c.get('id')))):
        mid = str(c.get('id') or '')
        if (c.get('type') != 'reguliere' or c.get('etoiles') or c.get('fini') or not mid or mid in ids or mid in vus
                or c.get('dom') not in V.LIEUX or c.get('ext') not in V.LIEUX or c['dom'] == c['ext']):
            continue
        vus.add(mid)
        rest.append(c)
    if not rest:
        return {}
    jp = et.get('jour_pente')
    matchs = []
    for c in rest:
        ny = E.new_york(c['date'])
        m = {'saison': saison, 'jour': ny.date().isoformat(), 'heure_ny': ny.hour * 60 + ny.minute, 'dom': c['dom'],
             'ext': c['ext'], 'type': 'reguliere', 'bulle': False}
        if c.get('neutre') is True:
            m['neutre'] = True
        if jp is not None:
            et['jour_pente'] = m['jour']       # la pente apprise aujourd'hui sert pour tous (l'historique ne change pas)
        matchs.append((c['dom'], c['ext'], V.prevoir(et, m)['p_dom'] / 100.0))
    et['jour_pente'] = jp
    classes = {nom: [c for c in V.LIEUX if V.LIEUX[c][2] == conf] for conf, nom in (('E', 'Est'), ('O', 'Ouest'))}
    av = [b for b in ((doc or {}).get('matchs') or []) if b.get('statut') == 'a_venir' and b.get('tour', 'RS') == 'RS']
    suivis = [(b['dom']['code'], b['ext']['code']) for b in av]
    par, enj = PJ.simuler(sorted(V.LIEUX), bilan, h2h, matchs, [6, 10], n=n, graine=graine, suivis=suivis, classes=classes)
    for b in av:
        e = enj.get((b['dom']['code'], b['ext']['code']))
        if e:
            b['enjeu_proj'] = {'dom': e[b['dom']['code']], 'ext': e[b['ext']['code']]}
    out = []
    for nom, membres in classes.items():
        out.append({'phase': 'RS', 'groupe': nom, 'lignes': [6, 10], 'n_restants': sum(1 for a, b, _ in matchs if a in membres or b in membres),
                    'zones_fr': PJ.noms_zones('N', [6, 10], 'fr'), 'zones_en': PJ.noms_zones('N', [6, 10], 'en'),
                    'en_rodage': True, 'equipes': {c: par[c] for c in membres if c in par}})
    return {COMP: out}


def PJ_avancees(M, saison):
    import projection as PJ
    return PJ.stats_avancees_nba(M, saison, COMP) if saison is not None else {}


def force_nba(et, saison, maintenant):
    """874 : le classement de l'algo NBA — pour chaque franchise, le % moyen de victoire de l'algo vivant contre
    chacune des 29 autres sur terrain NEUTRE (sans absences), et les points marqués / encaissés attendus par match
    (moyennes de ces 29 duels). En rodage, comme le % NBA. → {'N:code': {force, att, def, rang, unite: 'match'}}."""
    import projection as PJ
    if saison is None:
        return {}
    ny = E.new_york(F.iso(maintenant))
    jour = ny.date().isoformat()
    jp = et.get('jour_pente')
    R = {}
    for a in V.LIEUX:
        for b in V.LIEUX:
            if a != b:
                if jp is not None:
                    et['jour_pente'] = jour
                R[(a, b)] = V.prevoir(et, {'saison': saison, 'jour': jour, 'heure_ny': 19 * 60, 'dom': a, 'ext': b,
                                           'type': 'reguliere', 'bulle': False, 'neutre': True})
    et['jour_pente'] = jp

    def notes(comp, a, b):
        r = R[(a, b)]
        return (r['p_dom'] / 100.0, r['score_dom'] / 100.0, r['score_ext'] / 100.0)
    out = PJ.force({COMP: sorted(V.LIEUX)}, notes)
    for x in out.values():
        x['unite'] = 'match'
    return out


EN_COURS_H = 6                                    # 910 : un match NBA commencé reste affiché 6 h au plus (prolongations comprises)


def garder_en_cours(doc, ancien, maintenant, heures=EN_COURS_H):
    """910 (12/12/2026, Lucas : « je n'ai pas le match en direct ») — RÈGLE : un match commencé n'est plus « à venir »
    pour la collecte (ESPN) et pas encore « joué » : il disparaissait de la page jusqu'à la fin, donc pas de direct. On
    garde tel quel, depuis le document déjà publié, chaque match « à venir » commencé depuis moins de `heures` heures
    et absent du nouveau document : son % d'avant-match, figé, et ses joueurs. Rien n'est recalculé. → nombre gardé."""
    deja = {m.get('id') for m in doc.get('matchs') or []}
    n = 0
    for m in (ancien or {}).get('matchs') or []:
        t = F.date_utc(m.get('debut'))
        if (m.get('statut') == 'a_venir' and t is not None and m.get('id') not in deja
                and maintenant - dt.timedelta(hours=heures) < t <= maintenant):
            doc['matchs'].append(m)
            deja.add(m.get('id'))
            n += 1
    if n:
        doc['matchs'].sort(key=lambda m: (str(m.get('debut') or ''), str(m.get('id'))))
    return n


def main(argv=None, maintenant=None):
    locale, brut, blessures = F.arguments(sys.argv[1:] if argv is None else argv, 'nba_apercu.json')
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    t0 = time.time()
    M, _ = E.charger(brut)
    jour_ny = E.new_york(F.iso(maintenant)).date().isoformat()
    rapports = F.charger_rapports(blessures, M, jour_ny)
    affiches = F.charger_rapports(blessures, M, jour_ny, heure_min=0)
    rejeux = F.rejouer_tout(M, rapports)
    # 1081 : les entrées du % recalé par le worker — seulement quand on publie au coffre (c'est là que le worker les lit) :
    # elles coûtent 8 passes des joueurs de plus (absences rejouées), inutiles sans coffre
    publie_ = cles()[3]
    r2_ok = all(os.environ.get(k) for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'))
    entrees = {} if (publie_ and r2_ok) else None
    doc = construire(M, F.lire_a_venir(os.path.join(brut, 'a_venir.json')), rapports, maintenant, rejeux=rejeux, rapports_affiches=affiches,
                     entrees=entrees)
    try:   # 1073 (18/12/2026, Lucas : « le résultat et les stats des joueurs après chaque match ») : la feuille complète
        import feuille_match as FM                                # des matchs terminés (cinq de départ, +/−, joueurs sans
        print('Feuilles complètes (1073) :', FM.completer_nba_doc(doc.get('matchs'), brut), 'matchs', flush=True)   # projection, absents)
    except Exception as x:  # noqa: BLE001 — jamais bloquant : la fiche garde l'affichage d'avant
        print('Feuilles complètes (1073) indisponibles :', type(x).__name__, flush=True)
    try:                                                          # 935 : défense par poste, postes, notes de performance
        import defense_postes as DP
        import gzip as _gz
        with _gz.open(os.path.join(brut, f"NBA{doc.get('saison')}.json.gz"), 'rt', encoding='utf-8') as _f:
            _S = json.load(_f)
        MS = [{'comp': COMP, 'dom': m['dom'], 'ext': m['ext'],
               'J': {c: [(f'{COMP}:{j[0]}', valeurs18(j)) for j in L] for c, L in (m.get('joueurs') or {}).items()}}
              for m in (_S.get('matchs') or {}).values() if m.get('pd') is not None and not m.get('etoiles') and m.get('joueurs')]
        DP.enrichir(doc, DP.poste_lecteur(os.path.join(brut, 'postes.json')), (COMP,), MS)
    except Exception as x:  # noqa: BLE001
        print('935 : défense par poste indisponible :', type(x).__name__, flush=True)
    ZA_1110 = {}                                                  # 1110 : ce que chaque équipe tire par zone (onglet Équipes, Plus)
    try:                                                          # 936 : zones de tir (jeu par jeu ESPN)
        import zones_tir as ZT
        tirs, nm = ZT.depuis_nba(brut, doc.get('saison'))
        if tirs:
            b = ZT.enrichir(doc, COMP, tirs, nm)
            try:                                                  # 1110 : jamais bloquant pour les zones des joueurs
                import fiche_equipes as FE_
                ZA_1110[COMP] = FE_.zones_attaque(COMP, tirs, nm, b)
            except Exception as x_:  # noqa: BLE001
                print('1110 : zones des équipes indisponibles :', type(x_).__name__, flush=True)
            print(f"936 : zones de tir NBA : {len(tirs)} tirs, vérification {b['verif']}", flush=True)
    except Exception as x:  # noqa: BLE001
        print('936 : zones de tir indisponibles :', type(x).__name__, flush=True)
    try:                                                          # 937 : équipe type de la semaine écoulée
        import defense_postes as DP
        import equipe_type as ET
        import gzip as _gz
        from zoneinfo import ZoneInfo as _ZI
        auj_p = maintenant.astimezone(_ZI('America/New_York')).date()   # la semaine NBA : jours de New York (un match du dimanche soir reste dimanche)
        LG = []
        for sa_ in [doc.get('saison')]:
            try:
                with _gz.open(os.path.join(brut, f'NBA{sa_}.json.gz'), 'rt', encoding='utf-8') as _f:
                    _S = json.load(_f).get('matchs') or {}
            except (OSError, ValueError):
                continue
            for m in _S.values():
                if m.get('pd') is None or m.get('etoiles') or not m.get('date'):
                    continue
                jour = dt.datetime.fromisoformat(m['date'].replace('Z', '+00:00')).astimezone(_ZI('America/New_York')).date()
                if (auj_p - jour).days > 16:
                    continue
                LG += [(COMP, jour, f'{COMP}:{j[0]}', j[1], c, valeurs18(j)) for c, L in (m.get('joueurs') or {}).items() for j in L]
        ET.enrichir(doc, LG, auj_p, DP.poste_lecteur(os.path.join(brut, 'postes.json')), (COMP,))
    except Exception as x:  # noqa: BLE001
        print('937 : équipe type indisponible :', type(x).__name__, flush=True)
    try:                                                          # 873 : projection de fin de saison (calendrier complet)
        cal, s_cal = lire_calendrier(os.path.join(brut, 'calendrier.json'))
        doc['projection'] = projection_nba(M, cal, s_cal if s_cal == doc.get('saison') else None, rejeux['vivant'][1], doc,
                                           graine=int(maintenant.strftime('%Y%m%d')))
    except Exception as x:  # noqa: BLE001 — sans projection plutôt que rien
        print('873 : projection NBA indisponible :', type(x).__name__, x, flush=True)
    try:                                                          # 874 : classement de l'algo et statistiques avancées
        doc['force'] = force_nba(rejeux['vivant'][1], doc.get('saison'), maintenant)
        for k, v in PJ_avancees(M, doc.get('saison')).items():
            if k in doc['equipes']:
                doc['equipes'][k]['av'] = v
    except Exception as x:  # noqa: BLE001
        print('874 : classement de l\'algo NBA indisponible :', type(x).__name__, x, flush=True)
    hq = historique_quarts(brut, doc.get('saison'))               # 811 : repère historique en direct (rien sans quarts-temps)
    if hq:
        doc['reperes'].setdefault(COMP, {})['direct'] = {'historique': hq}
    cle, cle_libre, cle_suivi, publie = cles()
    base = re.sub(r'\.json$', '', locale)
    loc = {cle: base + '.json', cle_libre: base + '_libre.json', cle_suivi: base + '_suivi.json'}
    r2 = F.coffre()
    try:                                                          # 910 : les matchs en cours restent affichés (direct)
        g_ = garder_en_cours(doc, F.lire_json(r2, cle, loc[cle]), maintenant)
        if g_:
            print(f'910 : {g_} match(s) en cours gardé(s) pour le direct', flush=True)
    except Exception as x:  # noqa: BLE001
        print('910 : matchs en cours non gardés :', type(x).__name__, flush=True)
    try:   # 1053 (16/12/2026, Lucas : « badges de fatigue NBA ») : faits de calendrier par équipe (veille, 3 en 4, repos, tournée)
        import fatigue_nba as FN
        cal_, s_cal_ = lire_calendrier(os.path.join(brut, 'calendrier.json'))
        try:
            with open(os.path.join(brut, 'calendrier.json'), encoding='utf-8') as f_:
                jours_cal_ = list((json.load(f_).get('jours') or {}).keys())
        except (OSError, ValueError, AttributeError):
            jours_cal_ = []
        try:
            with open(os.path.join(brut, 'a_venir.json'), encoding='utf-8') as f_:
                av_ = json.load(f_)
        except (OSError, ValueError):
            av_ = {}
        n_ = FN.enrichir(doc, M, cal_, s_cal_, jours_cal_, av_ if isinstance(av_, dict) else {}, maintenant, COMP)
        print(f'1053 : badges de calendrier posés sur {n_} match(s)', flush=True)
    except Exception as x:  # noqa: BLE001 — sans badges plutôt que rien
        print('1053 : badges de calendrier indisponibles :', type(x).__name__, flush=True)
    # 1110 (21/12/2026, Lucas : « fais le maximum pour avoir toutes les informations possibles et inimaginables. Que tout
    # soit clair et limpide. ») : l'onglet « Équipes » de la fiche d'un match (basket/fiche_equipes.py). Partie GRATUITE
    # dans le document (bilan, forme 5/10/20, domicile/extérieur, repos, rangs, face-à-face, joueurs clés) ; partie Plus
    # dans la fiche (plus bas). Descriptif : le % ne change pas.
    G_1110 = None
    try:
        import fiche_equipes as FE
        G_1110 = FE.matchs_nba(M)
        print('1110 : onglet Équipes :', FE.enrichir_libre(doc, G_1110, (COMP,)), 'équipes', flush=True)
    except Exception as x:  # noqa: BLE001 — sans onglet enrichi plutôt que rien
        print('1110 : onglet Équipes indisponible :', type(x).__name__, flush=True)
    quand = F.iso(maintenant)
    figes_ = (F.lire_json(r2, CLE_ABSENTS_1081, base + '_absents.json').get('matchs') or {}) if publie else {}   # 1081
    suivi = suivre(doc, F.lire_json(r2, cle_suivi, loc[cle_suivi]), quand, LANCEMENT_NBA if publie else None, figes=figes_)
    try:                                                          # 873 : la projection de la veille
        import projection as PJ
        doc['projection_veille'] = PJ.memoriser(suivi, doc.get('projection'), quand[:10])
    except Exception as x:  # noqa: BLE001
        print('873 : veille de la projection indisponible :', type(x).__name__, flush=True)
    offerts = PE.offerts_stables(doc, suivi, quand)
    for m in doc['matchs']:
        if m['id'] in offerts:
            m['offert'] = True
    if not publie:
        doc['apercu'] = True
    libre = version_libre(doc, offerts, quand)
    fiche_ = fiche_libre_ = None
    try:   # 1067 (17/12/2026, Lucas : « que la fiche joueur basket dépasse celle d'un concurrent ») : occasions de rebond,
        # face-à-face depuis 2015-16, profil de l'adversaire, saison précédente — fichier à part, chargé à la demande
        import fiche_plus as FPL
        fiche_ = FPL.fiche_nba(M, doc, brut, valeurs18, journal=lambda t: print(t, flush=True))
        fiche_libre_ = FPL.version_libre(fiche_, FPL.joueurs_ouverts(libre))
        print(f"1067 : fiche joueur NBA : {len(json.dumps(fiche_, separators=(',', ':'))) // 1024} Ko (libre : "
              f"{len(json.dumps(fiche_libre_, separators=(',', ':'))) // 1024} Ko)", flush=True)
    except Exception as x:  # noqa: BLE001 — sans fiche enrichie plutôt que rien
        print('1067 : fiche joueur indisponible :', type(x).__name__, flush=True)
        fiche_ = None
    try:   # 1110 : la partie Plus de l'onglet Équipes (complète dans la fiche ; version libre : matchs ouverts seulement)
        if G_1110 is not None:
            import fiche_equipes as FE
            eqm_ = FE.plus(doc, G_1110, (COMP,), zones_att=ZA_1110,
                           profils_par_comp={COMP: FE.profils_saison(G_1110, COMP, doc.get('saison'))})
            fiche_, fiche_libre_ = FE.attacher(fiche_, fiche_libre_ if fiche_ is not None else None, eqm_, libre)
            print(f"1110 : onglet Équipes (Plus) : {len(eqm_)} matchs, {len(json.dumps(eqm_, separators=(',', ':'))) // 1024} Ko", flush=True)
    except Exception as x:  # noqa: BLE001
        print('1110 : onglet Équipes (Plus) indisponible :', type(x).__name__, flush=True)
    cle_compte = CLE_COMPTE if publie else CLE_APERCU_COMPTE        # 846
    loc[cle_compte] = base + '_compte.json'
    import alleger as AL                                          # 942 : l'historique des joueurs à part (servi sous /nba_jeux.json)
    plus_, jeux_ = AL.sans_jeux(doc)
    libre_, _ = AL.sans_jeux(libre)
    compte_, _ = AL.sans_jeux(version_compte(doc, offerts, quand))
    vers = [(cle_suivi, suivi), (cle, doc), (cle_libre, libre_), (cle_compte, compte_)]
    if publie:
        loc[CLE_PLUS], loc[CLE_JEUX] = base + '_plus.json', base + '_jeux.json'
        vers += [(CLE_PLUS, plus_), (CLE_JEUX, jeux_)]
        if fiche_ is not None:                                    # 1067
            loc[CLE_FICHE], loc[CLE_FICHE_LIBRE] = base + '_fiche.json', base + '_fiche_libre.json'
            vers += [(CLE_FICHE, fiche_), (CLE_FICHE_LIBRE, fiche_libre_)]
    ou = [F.ecrire_json(r2, k, loc[k], d, prive=not publie) for k, d in vers]
    if publie and r2 is not None:                                 # 927 : la question « Bats la projection » de l'Arena
        try:
            import arena_proj_nba as AP
            AP.envoyer(r2, doc, quand)
        except Exception as x:  # noqa: BLE001
            print('927 : question de l\'Arena non écrite :', type(x).__name__, flush=True)
    try:                                                          # 1081 : les entrées du worker (coffre privé)
        if entrees is None or r2 is None:
            raise LookupError('sans coffre')
        ou.append(F.ecrire_json(r2, CLE_ENTREES_1081, base + '_absents_entrees.json',
                                {'paquet': 1081, 'genere_le': quand, 'doc': doc.get('genere_le'), 'matchs': entrees}))
        print(f'1081 : entrées du worker préparées pour {len(entrees)} match(s) à venir', flush=True)
    except LookupError:
        pass
    except Exception as x:  # noqa: BLE001
        print('1081 : entrées du worker non écrites :', type(x).__name__, flush=True)
    try:                                                          # 894 : pour le passage d'avant-match (worker)
        ou.append(F.ecrire_json(r2, CLE_DEBUTS, base + '_debuts.json', {'maj': quand, 'debuts': debuts_a_venir(doc, quand)}))
    except Exception as x:  # noqa: BLE001
        print('894 : heures de début non écrites :', type(x).__name__, flush=True)
    taille = len(json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')) // 1024
    av = [m for m in doc['matchs'] if m['statut'] == 'a_venir']
    # résumé : AUCUN % de match individuel
    print(f"Prévisions NBA ({'PUBLIÉES' if publie else 'aperçu privé, rien de publié'}) : {len(av)} matchs à venir "
          f"(dont {sum(1 for m in av if m.get('avec_absences'))} avec le rapport des blessures), "
          f"{len(doc['matchs']) - len(av)} joués, {len(doc['joueurs'])} joueurs, {len(offerts)} offerts", flush=True)
    b = doc['bilan'].get(COMP) or {'n': 0, 'ok': 0}
    print(f"Prévisions NBA : bilan de la saison {b['ok']}/{b['n']} vainqueurs ; depuis le lancement : "
          f"{ {k: v for k, v in doc['bilan_direct'].items() if k != 'depuis'} or 'rien encore' } · {taille} Ko · "
          f"{time.time() - t0:.0f} s · écrit : {ou[1]}", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
