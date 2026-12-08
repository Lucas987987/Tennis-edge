#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_competitions.py — paquet 771 (08/12/2026, Lucas : « voir si on peut analyser de manière indépendante
l'EuroLeague et l'EuroCup. Peut-être qu'il y a des subtilités. »). Étude privée : rien de public, aucune cote.

Aujourd'hui les deux compétitions partagent les MÊMES réglages (modèle d'équipe du paquet 747, modèle joueurs du
paquet 748). Leurs notes, elles, sont déjà séparées : tout est rangé sous des clés (compétition, club) et
(compétition, joueur). Un club ou un joueur qui change de compétition repart donc de zéro dans la nouvelle (et
retrouve, s'il y revient, ce qu'il y avait laissé).

PARTIE A — DESCRIPTIF (aucun réglage, aucun critère, aucune décision)
  Saisons 2015-16 → 2025-26, 2020-21 laissée de côté (huis clos, et jamais regardée avant la partie B). Par
  compétition, saison par saison et au total : avantage du terrain, rythme, points, tirs à 3, lancers, rebonds
  offensifs, pertes, écarts de niveau, prolongations, rotations, régularité des joueurs, calendrier, passages d'une
  compétition à l'autre, et l'avantage du terrain et la fiabilité de l'algo actuel selon le moment de la saison.
  Le calendrier ne connaît que les matchs européens : les championnats nationaux ne sont pas dans les données.

PARTIE B — ÉTUDE « réglages séparés » contre « réglages communs »
RÈGLE (proposée par Lucas le 08/12/2026, écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Données et découpage : ceux du paquet 747. Notes construites depuis 2007-08 ; réglages choisis sur la validation
    2015-16 → 2019-20.
  Référence (« commun ») : les réglages actuels, les mêmes pour les deux compétitions —
    modèle d'équipe : demi-vie 24, réduction 0,5, poids de la moyenne 5, avantage 0,02, pente 1,2 (paquet 747) ;
    modèle joueurs : par statistique, les réglages écrits dans basket/etude_joueurs.json (paquet 748).
  Candidat S (« séparé ») : pour CHAQUE compétition, les réglages qui font le mieux sur les matchs de CETTE
    compétition pendant la validation 2015-16 → 2019-20, pris dans exactement la même grille que l'étude d'origine :
    modèle d'équipe : demi-vie 8, 12, 16, 24, 40 × réduction 0,5, 0,75 × poids 2, 5 × avantage 0,01, 0,02, 0,03,
      0,04 × pente 0,8, 0,9, 1,0, 1,1, 1,2 (400 réglages, grille du paquet 747, NON réduite : le calcul complet
      prend quelques minutes) ; le meilleur = le plus petit log loss ; à égalité, le premier dans l'ordre de la grille ;
    modèle joueurs : pour chacune des 18 statistiques, demi-vie 5, 10, 20, 40 × poids 20, 60, 150 × effet adversaire
      oui / non (grille du paquet 748, non réduite) ; le meilleur = la plus petite erreur absolue moyenne.
    Comme les notes sont déjà séparées par compétition, changer les réglages d'une compétition ne change rien aux
    prévisions de l'autre.
  Période jugée — honnêteté : 2021-22 → 2025-26 a DÉJÀ servi une fois, à juger le modèle commun (pas à le régler).
    On juge donc sur 2020-21 + 2021-22 → 2025-26 (2020-21 n'a jamais été regardée), UNE SEULE FOIS, et, puisque
    l'essentiel de la période a déjà été vu une fois, on exige plus de 3 erreurs types au lieu de 2.
    La saison en cours (2026-27) n'est pas jugée.
  Mesure, compétition par compétition, S contre « commun » (PAS contre le témoin) :
    modèle d'équipe : log loss de P(victoire à domicile) ; gain = log loss commun − log loss séparé ; erreur type par
      les différences match par match ;
    modèle joueurs : erreur absolue moyenne (EAM) ; gain = (EAM commun − EAM séparé) / EAM commun ; erreur type
      calculée match par match (les joueurs d'un même match ne sont pas indépendants), comme au paquet 748.
  S est RETENU pour une compétition (et, côté joueurs, pour une statistique) seulement si, dans cette compétition :
    - ses réglages diffèrent des réglages communs (sinon il n'y a rien à juger : « identique ») ;
    - modèle d'équipe : au moins 1 000 matchs jugés ; modèle joueurs : au moins 1 000 cas (joueur × match) jugés.
      Si une compétition n'atteint pas le seuil, elle ne peut PAS être retenue : on l'écrit, on ne baisse pas le seuil ;
    - gain ≥ 0,001 (modèle d'équipe : 0,001 de log loss ; modèle joueurs : 0,001 en relatif, soit 0,1 % d'EAM) ;
    - gain > 3 erreurs types ;
    - gain strictement positif aussi sur la validation de cette compétition (même sens).
  Chaque compétition est décidée séparément : on peut retenir « séparé » pour l'une et garder « commun » pour l'autre.
  Modèle joueurs : 18 statistiques × 2 compétitions = 36 jugements ; le seuil de 3 erreurs types tient compte de ce
    nombre (moins d'un faux positif attendu sur vingt séries de 36). Pour les statistiques que l'étude 748 n'a PAS
    retenues (le site y affiche la moyenne de la saison, pas le candidat), le verdict est donné pour information : il
    ne changerait rien au site.
  Écrits pour information seulement, jamais un critère : le gain sur 2020-21 seule et sur 2021-22 → 2025-26 seule.
  Rien n'est intégré par cette étude : basket/previsions.py n'est pas touché. Aucune cote, nulle part.

Usage : python basket/etude_competitions.py [dossier brut] [sortie json]
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_competitions.json')
COMPS = ('E', 'U')
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}

# --- partie A
DESCRIPTIF = tuple(s for s in range(2015, 2026) if s != 2020)
GROUPES = {'RS', 'TS', 'L32'}                 # saison régulière et phases de groupes ; tout le reste = phases finales
PHASES = ('debut', 'milieu', 'fin', 'finales')

# --- partie B (voir la règle en tête)
VALIDATION = EP.VALIDATION                     # 2015-16 → 2019-20
JUGER_B = (2020, 2025)                         # 2020-21 + 2021-22 → 2025-26
COMMUN_EQUIPE = (24, 0.5, 5, 0.02, 1.2)        # demi-vie, réduction, poids de la moyenne, avantage, pente (paquet 747)
GRILLE_EQUIPE = [(hv, red, m0, h) for hv in (8, 12, 16, 24, 40) for red in (0.5, 0.75) for m0 in (2, 5)
                 for h in (0.01, 0.02, 0.03, 0.04)]
PENTES = (0.8, 0.9, 1.0, 1.1, 1.2)
GRILLE_JOUEURS = [(hv, m0) for hv in (5, 10, 20, 40) for m0 in (20, 60, 150)]
SEUIL_N = 1000
SEUIL_GAIN = 0.001
SEUIL_ERREURS_TYPES = 3


# ------------------------------------------------------------------------------------------------- données
def charger(dossier):
    """Matchs du paquet 748 (EJ.charger_joueurs) + prolongation et affluence lues dans les feuilles."""
    M = EJ.charger_joueurs(dossier)
    plus = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for num, fe in (d.get('feuilles') or {}).items():
            if not fe:
                continue
            extra = any((q.get(k) or 0) > 0 for q in (fe.get('ByQuarter') or []) for k in q if str(k).startswith('Extra'))
            try:
                aff = int(str(fe.get('Attendance')).replace(' ', ''))
            except (TypeError, ValueError):
                aff = None
            try:
                plus[(d['saison'], int(num))] = (extra, aff)
            except ValueError:
                continue
    for m in M:
        extra, aff = plus.get((m['comp'] + str(m['saison']), m['num']), (False, None))
        mn = EP.minutes_de(m['stats'][0].get('Minutes')) if m.get('stats') else 200.0
        m['prol'] = bool(extra or mn > 212)
        m['affluence'] = aff if aff and aff > 0 else None
    return M


# ------------------------------------------------------------------------------------------------- partie A : outils
def resume(v):
    """[moyenne, erreur type, n] d'une liste de valeurs."""
    v = [float(x) for x in v]
    n = len(v)
    if not n:
        return [None, None, 0]
    moy = sum(v) / n
    et = (sum((x - moy) ** 2 for x in v) / (n - 1)) ** 0.5 / n ** 0.5 if n > 1 else None
    return [round(moy, 3), None if et is None else round(et, 3), n]


def mesures(m):
    """Les mesures d'un match (dict nom -> valeur) ; les % valent 0 ou 100 match par match."""
    d = {}
    e = m['pd'] - m['pe']
    if m['tour'] not in EP.NEUTRE:
        d['victoire_domicile_pct'] = 100.0 * (e > 0)
        d['ecart_domicile'] = e
    d['points_match'] = m['pd'] + m['pe']
    d['ecart_absolu'] = abs(e)
    d['plus_de_15_points_pct'] = 100.0 * (abs(e) > 15)
    d['prolongation_pct'] = 100.0 * bool(m.get('prol'))
    st = m.get('stats')
    if st:
        a, b = st
        po = (EP.possessions(a) + EP.possessions(b)) / 2
        if po > 0:
            mins = EP.minutes_de(a.get('Minutes')) / 5
            s = lambda k: a[k] + b[k]                                      # noqa: E731
            tirs = s('FieldGoalsAttempted2') + s('FieldGoalsAttempted3')
            d['possessions_40min'] = po * 40 / max(mins, 40)
            d['points_100_possessions'] = 100 * s('Points') / (2 * po)
            d['pertes_100_possessions'] = 100 * s('Turnovers') / (2 * po)
            d['lancers_tentes_match'] = s('FreeThrowsAttempted')
            d['fautes_match'] = s('FoulsCommited')
            if tirs:
                d['part_tirs_3_pct'] = 100 * s('FieldGoalsAttempted3') / tirs
                d['lancers_par_tir_pct'] = 100 * s('FreeThrowsAttempted') / tirs
            if s('FieldGoalsAttempted3'):
                d['reussite_3_pct'] = 100 * s('FieldGoalsMade3') / s('FieldGoalsAttempted3')
            if s('FieldGoalsAttempted2'):
                d['reussite_2_pct'] = 100 * s('FieldGoalsMade2') / s('FieldGoalsAttempted2')
            if s('FreeThrowsAttempted'):
                d['reussite_lancers_pct'] = 100 * s('FreeThrowsMade') / s('FreeThrowsAttempted')
            reb = s('OffensiveRebounds') + s('DefensiveRebounds')
            if reb:
                d['rebonds_offensifs_pct'] = 100 * s('OffensiveRebounds') / reb
    J = m.get('joueurs') or {}
    if m['dom'] in J and m['ext'] in J:
        d['rotation_plus_10min'] = sum(sum(1 for _, v, _ in J[c] if v[0] > 10) for c in (m['dom'], m['ext'])) / 2
    if m.get('affluence'):
        d['affluence'] = m['affluence']
    return d


def tableau(matchs):
    """Mesures agrégées d'une liste de matchs : nom -> [moyenne, erreur type, n], + l'écart-type des écarts."""
    cols = {}
    for m in matchs:
        for k, x in mesures(m).items():
            cols.setdefault(k, []).append(x)
    out = {k: resume(v) for k, v in sorted(cols.items())}
    ec = [m['pd'] - m['pe'] for m in matchs]
    if len(ec) > 2:
        sd = float(np.std(ec, ddof=1))
        out['ecart_type_des_ecarts'] = [round(sd, 3), round(sd / math.sqrt(2 * (len(ec) - 1)), 3), len(ec)]
    return out


def comparer_tableaux(a, b):
    """Différence EuroLeague − EuroCup de chaque mesure, et son z (différence / erreur type de la différence)."""
    out = {}
    for k in a:
        if k in b and a[k][1] and b[k][1]:
            d = a[k][0] - b[k][0]
            out[k] = {'E': a[k][0], 'U': b[k][0], 'difference': round(d, 3),
                      'z': round(d / math.hypot(a[k][1], b[k][1]), 1)}
    return out


def decrire(M, saisons=DESCRIPTIF):
    out = {}
    for c in COMPS:
        mc = [m for m in M if m['comp'] == c and m['saison'] in saisons]
        out[c] = {'total': tableau(mc),
                  'par_saison': {str(s): tableau([m for m in mc if m['saison'] == s]) for s in saisons
                                 if any(m['saison'] == s for m in mc)}}
    out['difference_E_moins_U'] = comparer_tableaux(out['E']['total'], out['U']['total'])
    return out


def regularite(M, saisons=DESCRIPTIF, min_matchs=10, min_minutes=10.0):
    """Régularité des joueurs : pour chaque joueur × saison (au moins `min_matchs` matchs joués, au moins
    `min_minutes` minutes de moyenne), l'écart-type de ses minutes, de ses points et de ses points par 40 minutes
    d'un match à l'autre ; moyenne de ces écarts-types sur les joueurs."""
    out = {}
    for c in COMPS:
        par = {}
        for m in M:
            if m['comp'] != c or m['saison'] not in saisons:
                continue
            for lignes in (m.get('joueurs') or {}).values():
                for pid, v, _ in lignes:
                    par.setdefault((m['saison'], pid), []).append((float(v[0]), float(v[1])))
        cols = {}
        for (s, _), L in par.items():
            mn, pts = np.array([x[0] for x in L]), np.array([x[1] for x in L])
            if len(L) < min_matchs or mn.mean() < min_minutes:
                continue
            d = {'ecart_type_minutes': mn.std(ddof=1), 'ecart_type_points': pts.std(ddof=1),
                 'minutes_moyennes': mn.mean(), 'points_moyens': pts.mean()}
            if pts.mean() > 0:
                d['variation_points_pct'] = 100 * pts.std(ddof=1) / pts.mean()
            d['variation_minutes_pct'] = 100 * mn.std(ddof=1) / mn.mean()
            for k, x in d.items():
                cols.setdefault(k, {}).setdefault(s, []).append(x)
        out[c] = {'total': {k: resume([x for v in par_s.values() for x in v]) for k, par_s in sorted(cols.items())},
                  'par_saison': {str(s): {k: resume(cols[k].get(s, [])) for k in sorted(cols)} for s in saisons
                                 if any(s in cols[k] for k in cols)}}
    if all(out[c]['total'] for c in COMPS):
        out['difference_E_moins_U'] = comparer_tableaux(out['E']['total'], out['U']['total'])
    return out


def repos(M):
    """Pour chaque match : (jours depuis le match précédent du club à domicile, idem extérieur) dans la MÊME
    compétition et la même saison ; None pour le premier match. Les championnats nationaux ne sont pas connus."""
    dernier = {}
    out = []
    for m in M:
        r = []
        for code in (m['dom'], m['ext']):
            k = (m['comp'], m['saison'], code)
            r.append((m['date'] - dernier[k]).days if k in dernier else None)
            dernier[k] = m['date']
        out.append(tuple(r))
    return out


def calendrier(M, saisons=DESCRIPTIF):
    """Poids du calendrier : repos entre deux matchs européens, part des matchs joués moins de 3 jours après le
    précédent, et résultat du club à domicile selon qui enchaîne."""
    R = repos(M)
    out = {}
    for c in COMPS:
        jours, court, par_s, cas = [], [], {}, {}
        for m, (rd, re_) in zip(M, R):
            if m['comp'] != c or m['saison'] not in saisons:
                continue
            for r in (rd, re_):
                if r is not None:
                    jours.append(r)
                    court.append(100.0 * (r < 3))
                    par_s.setdefault(m['saison'], []).append(100.0 * (r < 3))
            if rd is None or re_ is None or m['tour'] in EP.NEUTRE:
                continue
            k = ('les_deux_enchainent' if rd < 3 and re_ < 3 else 'domicile_seul_enchaine' if rd < 3
                 else 'exterieur_seul_enchaine' if re_ < 3 else 'aucun_n_enchaine')
            cas.setdefault(k, []).append(m['pd'] - m['pe'])
        out[c] = {'jours_entre_deux_matchs': resume(jours),
                  'jours_mediane': float(np.median(jours)) if jours else None,
                  'moins_de_3_jours_pct': resume(court),
                  'moins_de_3_jours_pct_par_saison': {str(s): resume(v)[0] for s, v in sorted(par_s.items())},
                  'resultat_domicile_selon_enchainement': {
                      k: {'victoire_domicile_pct': resume([100.0 * (e > 0) for e in v]), 'ecart_domicile': resume(v)}
                      for k, v in sorted(cas.items())}}
    return out


def phases(M):
    """Moment de la saison de chaque match : 'debut' / 'milieu' / 'fin' (tiers, par date, des matchs de saison
    régulière et de groupes de la compétition × saison) ou 'finales' (tout le reste)."""
    rangs = {}
    for i, m in enumerate(M):
        if m['tour'] in GROUPES:
            rangs.setdefault((m['comp'], m['saison']), []).append(i)
    out = ['finales'] * len(M)
    for L in rangs.values():
        n = len(L)
        for r, i in enumerate(L):                                         # M est trié par date
            out[i] = PHASES[min(2, 3 * r // n)]
    return out


def fiabilite(M, P, masque):
    """Fiabilité d'un jeu de % sur les matchs choisis : log loss, vainqueurs trouvés, % moyen annoncé et réel."""
    ll_, ok, pm, ym = [], [], [], []
    for m, p, g in zip(M, P, masque):
        if not g or p is None:
            continue
        y = m['pd'] > m['pe']
        ll_.append(EP.ll(p, y))
        ok.append(100.0 * ((p >= 0.5) == y))
        pm.append(100.0 * p)
        ym.append(100.0 * y)
    return {'log_loss': resume(ll_), 'vainqueurs_trouves_pct': resume(ok)[:2],
            'domicile_annonce_pct': resume(pm)[0], 'domicile_reel_pct': resume(ym)[0]}


def au_fil_de_la_saison(M, P, saisons=DESCRIPTIF, juge=EP.JUGER):
    """Avantage du terrain (toutes les saisons du descriptif) et fiabilité de l'algo actuel (période qu'il n'a pas
    servi à régler : `juge`), selon le moment de la saison."""
    PH = phases(M)
    out = {}
    for c in COMPS:
        out[c] = {}
        for ph in PHASES:
            sel = [m for m, x in zip(M, PH) if x == ph and m['comp'] == c and m['saison'] in saisons]
            t = tableau(sel)
            g = [x == ph and m['comp'] == c and juge[0] <= m['saison'] <= juge[1] and m['saison'] in saisons
                 for m, x in zip(M, PH)]
            out[c][ph] = {'matchs': len(sel),
                          'victoire_domicile_pct': t.get('victoire_domicile_pct'),
                          'ecart_domicile': t.get('ecart_domicile'),
                          'ecart_type_des_ecarts': t.get('ecart_type_des_ecarts'),
                          'plus_de_15_points_pct': t.get('plus_de_15_points_pct'),
                          'algo_actuel': fiabilite(M, P, g)}
        g = [m['comp'] == c and juge[0] <= m['saison'] <= juge[1] and m['saison'] in saisons for m in M]
        out[c]['ensemble'] = {'algo_actuel': fiabilite(M, P, g)}
    return out


def passages(M, P, saisons=DESCRIPTIF, juge=EP.JUGER):
    """Clubs et joueurs qui arrivent dans une compétition (absents la saison d'avant) — l'algo les fait repartir de
    zéro, les notes étant rangées par (compétition, club) et (compétition, joueur) — et fiabilité de l'algo sur
    les matchs où joue un club arrivant."""
    clubs, joueurs = {}, {}
    for m in M:
        k = (m['comp'], m['saison'])
        clubs.setdefault(k, set()).update((m['dom'], m['ext']))
        for lignes in (m.get('joueurs') or {}).values():
            joueurs.setdefault(k, set()).update(pid for pid, _, _ in lignes)
    out = {}
    for c in COMPS:
        autre = 'U' if c == 'E' else 'E'
        n = arr = venus = 0
        jn = jarr = jvenus = 0
        arrivants = {}
        for s in saisons:
            ici, avant, ailleurs = clubs.get((c, s), set()), clubs.get((c, s - 1), set()), clubs.get((autre, s - 1), set())
            arrivants[s] = ici - avant
            n += len(ici)
            arr += len(ici - avant)
            venus += len((ici - avant) & ailleurs)
            ici, avant, ailleurs = joueurs.get((c, s), set()), joueurs.get((c, s - 1), set()), joueurs.get((autre, s - 1), set())
            jn += len(ici)
            jarr += len(ici - avant)
            jvenus += len((ici - avant) & ailleurs)
        avec = [m['comp'] == c and juge[0] <= m['saison'] <= juge[1] and m['saison'] in saisons
                and bool({m['dom'], m['ext']} & arrivants.get(m['saison'], set())) for m in M]
        sans = [m['comp'] == c and juge[0] <= m['saison'] <= juge[1] and m['saison'] in saisons
                and not ({m['dom'], m['ext']} & arrivants.get(m['saison'], set())) for m in M]
        pct = lambda a, b: round(100 * a / b, 1) if b else None                 # noqa: E731
        out[c] = {'clubs_saisons': n, 'clubs_arrivants_pct': pct(arr, n), 'clubs_venus_de_l_autre_competition_pct': pct(venus, n),
                  'joueurs_saisons': jn, 'joueurs_arrivants_pct': pct(jarr, jn),
                  'joueurs_venus_de_l_autre_competition_pct': pct(jvenus, jn),
                  'algo_actuel_avec_un_club_arrivant': fiabilite(M, P, avec),
                  'algo_actuel_sans_club_arrivant': fiabilite(M, P, sans)}
    return out


def partie_a(M, P):
    return {'saisons': [f'{s}-{str(s + 1)[2:]}' for s in DESCRIPTIF],
            'lecture': "chaque mesure = [moyenne, erreur type, nombre de matchs] ; z = différence EuroLeague − EuroCup "
                       "divisée par son erreur type (au-delà de 3 en valeur absolue : différence nette)",
            'matchs': decrire(M), 'regularite_joueurs': regularite(M), 'calendrier': calendrier(M),
            'au_fil_de_la_saison': au_fil_de_la_saison(M, P), 'passages': passages(M, P)}


# ------------------------------------------------------------------------------------------------- partie B : outils
def gain_paires(d):
    """Gain moyen et erreur type d'une série de différences (commun − séparé) match par match."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if not n:
        return {'n': 0}
    se = float(d.std(ddof=1) / math.sqrt(n)) if n > 1 else float('inf')
    return {'n': int(n), 'gain': round(float(d.mean()), 5), 'erreur_type': round(se, 5)}


def verdict(identique, juge, validation, cle='gain', cle_et='erreur_type'):
    """La règle écrite en tête, appliquée à une compétition : (retenu, raison)."""
    if identique:
        return False, 'identique : la validation de cette compétition choisit les réglages communs'
    if juge.get('n', 0) < SEUIL_N:
        return False, f"moins de {SEUIL_N} cas jugés ({juge.get('n', 0)}) : ne peut pas être retenu"
    if validation.get(cle, -1) <= 0:
        return False, 'gain non positif sur la validation'
    if juge[cle] < SEUIL_GAIN:
        return False, f'gain inférieur à {SEUIL_GAIN}'
    if not juge[cle] > SEUIL_ERREURS_TYPES * juge[cle_et]:
        return False, f'gain inférieur à {SEUIL_ERREURS_TYPES} erreurs types'
    return True, 'tous les critères passent'


def dans(s, periode):
    return periode[0] <= s <= periode[1]


def etude_equipe(M, journal=print):
    """Réglages du modèle d'équipe choisis par compétition sur la validation, puis jugés une fois contre les communs."""
    y = np.array([m['pd'] > m['pe'] for m in M])
    comp = np.array([m['comp'] for m in M])
    sais = np.array([m['saison'] for m in M])
    LL = {}                                                   # (demi-vie, réduction, poids, avantage, pente) -> log loss par match
    P_commun = None
    for g in GRILLE_EQUIPE:
        R = EP.possessions_simulees(M, *g)
        for a in PENTES:
            P = [None if x is None else EP.pente(x[0], a) for x in R]
            LL[g + (a,)] = np.array([np.nan if p is None else EP.ll(p, bool(t)) for p, t in zip(P, y)], dtype=np.float64)
            if g + (a,) == COMMUN_EQUIPE:
                P_commun = P
        journal(f'  équipe {g} fait', flush=True)
    prevu = ~np.isnan(LL[COMMUN_EQUIPE])
    val = prevu & (sais >= VALIDATION[0]) & (sais <= VALIDATION[1])
    jug = prevu & (sais >= JUGER_B[0]) & (sais <= JUGER_B[1])
    noms = ('demi_vie', 'reduction', 'poids_moyenne', 'avantage', 'pente')
    out = {'commun': dict(zip(noms, COMMUN_EQUIPE)), 'par_competition': {}}
    for c in COMPS:
        mv, mj = val & (comp == c), jug & (comp == c)
        best = None
        for k, v in LL.items():                               # ordre de la grille ; à égalité le premier gagne
            l_ = float(v[mv].mean())
            if best is None or l_ < best[0]:
                best = (l_, k)
        k = best[1]
        dv = gain_paires((LL[COMMUN_EQUIPE] - LL[k])[mv])
        dj = gain_paires((LL[COMMUN_EQUIPE] - LL[k])[mj])
        ok, raison = verdict(k == COMMUN_EQUIPE, dj, dv)
        out['par_competition'][c] = {
            'competition': NOM_COMP[c], 'separe': dict(zip(noms, k)), 'identique_au_commun': k == COMMUN_EQUIPE,
            'validation': dict(dv, log_loss_commun=round(float(LL[COMMUN_EQUIPE][mv].mean()), 5), log_loss_separe=round(best[0], 5)),
            'juge': dict(dj, log_loss_commun=round(float(LL[COMMUN_EQUIPE][mj].mean()), 5), log_loss_separe=round(float(LL[k][mj].mean()), 5)),
            'pour_information': {
                '2020-21_seule': gain_paires((LL[COMMUN_EQUIPE] - LL[k])[mj & (sais == 2020)]),
                '2021-22_a_2025-26': gain_paires((LL[COMMUN_EQUIPE] - LL[k])[mj & (sais >= 2021)])},
            'retenu': ok, 'raison': raison}
    return out, P_commun


def gain_eam(ec, es, idx):
    """Gain relatif d'EAM (commun − séparé) / commun, erreur type par match (comme au paquet 748), en %."""
    n = len(ec)
    tot = float(ec.sum())
    if not n or tot == 0:
        return {'n': int(n)}
    _, inv = np.unique(idx, return_inverse=True)
    diffs = np.bincount(inv, weights=(ec - es).astype(float))
    se_tot = float(diffs.std(ddof=1) * math.sqrt(len(diffs))) if len(diffs) > 1 else float('inf')
    return {'n': int(n), 'matchs': int(len(diffs)), 'eam_commun': round(tot / n, 4), 'eam_separe': round(float(es.sum()) / n, 4),
            'gain_pct': round(100 * (tot - float(es.sum())) / tot, 3), 'erreur_type_pct': round(100 * se_tot / tot, 3)}


def verdict_joueurs(identique, juge, validation):
    """La même règle pour une statistique de joueur : gain relatif (en %) ≥ 0,1 %, > 3 erreurs types, ≥ 1000 cas."""
    j = dict(juge, gain=juge.get('gain_pct', -100) / 100, erreur_type=juge.get('erreur_type_pct', 0) / 100)
    v = dict(validation, gain=validation.get('gain_pct', -100) / 100)
    return verdict(identique, j, v)


def etude_joueurs(M, commun, journal=print):
    """Réglages du modèle joueurs choisis par statistique ET par compétition, jugés une fois contre les communs.
    `commun` : {statistique: {'demi_vie', 'poids_minutes', 'adversaire', 'retenu_748'}}."""
    idx = comp = sais = None
    ERR = {}                                                  # (demi-vie, poids, adversaire) -> |réel − prévu| (lignes × 18)
    for hv, m0 in GRILLE_JOUEURS:
        L = EJ.rejouer(M, None, hv, m0)
        if idx is None:
            idx = np.array([x[0] for x in L])
            comp = np.array([x[1] for x in L])
            sais = np.array([x[2] for x in L])
        assert len(L) == len(idx)
        V = np.array([x[3] for x in L])
        ERR[(hv, m0, False)] = np.abs(V - np.array([x[5] for x in L])).astype(np.float32)
        ERR[(hv, m0, True)] = np.abs(V - np.array([x[6] for x in L])).astype(np.float32)
        del L, V
        journal(f'  joueurs demi-vie {hv}, poids {m0} fait ({len(idx)} lignes)', flush=True)
    val = (sais >= VALIDATION[0]) & (sais <= VALIDATION[1])
    jug = (sais >= JUGER_B[0]) & (sais <= JUGER_B[1])
    out = {}
    for j, s in enumerate(EJ.NOMS):
        cm = commun[s]
        kc = (cm['demi_vie'], cm['poids_minutes'], bool(cm['adversaire']))
        out[s] = {'commun': {'demi_vie': kc[0], 'poids_minutes': kc[1], 'adversaire': kc[2]},
                  'utilise_par_le_site': bool(cm.get('retenu_748')), 'par_competition': {}}
        for c in COMPS:
            mv, mj = val & (comp == c), jug & (comp == c)
            best = None
            for k, E in ERR.items():
                if j == 0 and k[2]:                            # minutes : pas d'effet adversaire (comme au paquet 748)
                    continue
                e = float(E[mv, j].astype(np.float64).mean())
                if best is None or e < best[0]:
                    best = (e, k)
            k = best[1]
            dv = gain_eam(ERR[kc][mv, j], ERR[k][mv, j], idx[mv])
            dj = gain_eam(ERR[kc][mj, j], ERR[k][mj, j], idx[mj])
            ok, raison = verdict_joueurs(k == kc, dj, dv)
            out[s]['par_competition'][c] = {
                'separe': {'demi_vie': k[0], 'poids_minutes': k[1], 'adversaire': k[2]}, 'identique_au_commun': k == kc,
                'validation': dv, 'juge': dj, 'retenu': ok, 'raison': raison}
    return out


def reglages_communs_joueurs(chemin=None):
    """Les réglages communs actuels du modèle joueurs, lus dans basket/etude_joueurs.json (paquet 748)."""
    with open(chemin or os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        r = json.load(f)
    return {s: dict(x['reglage'], retenu_748=x['retenu']) for s, x in r['stats'].items()}


def ecrire(rap, sortie):
    """JSON lisible et petit : les triplets [moyenne, erreur type, n] tiennent sur une ligne."""
    s = json.dumps(rap, ensure_ascii=False, indent=1)
    s = re.sub(r'\[\s+([^\[\]{}]*?)\s+\]', lambda m: '[' + re.sub(r'\s*\n\s*', ' ', m.group(1)) + ']', s)
    with open(sortie, 'w', encoding='utf-8') as f:
        f.write(s + '\n')


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    M = charger(dossier)
    print(f'{len(M)} matchs', flush=True)
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        c747 = json.load(f)['candidat']
    assert (c747['demi_vie'], c747['reduction'], c747['poids_moyenne'], c747['avantage'], c747['pente']) == COMMUN_EQUIPE

    # partie A : descriptif (l'algo actuel = réglages communs)
    R = EP.possessions_simulees(M, *COMMUN_EQUIPE[:4])
    P = [None if x is None else EP.pente(x[0], COMMUN_EQUIPE[4]) for x in R]
    A = partie_a(M, P)
    print('Partie A (descriptif) faite', flush=True)
    for k, x in sorted(A['matchs']['difference_E_moins_U'].items(), key=lambda kv: -abs(kv[1]['z'])):
        print(f"  {k:28s} EuroLeague {x['E']:>9} · EuroCup {x['U']:>9} · z {x['z']}", flush=True)

    # partie B : étude, jugée une seule fois
    eq, _ = etude_equipe(M)
    jo = etude_joueurs(M, reglages_communs_joueurs())
    for c in COMPS:
        x = eq['par_competition'][c]
        print(f"ÉQUIPE {NOM_COMP[c]} : séparé {x['separe']} · validation {x['validation']} · jugé {x['juge']} · "
              f"{'RETENU' if x['retenu'] else 'non retenu'} ({x['raison']})", flush=True)
    for s, x in jo.items():
        for c in COMPS:
            y = x['par_competition'][c]
            print(f"JOUEURS {s:18s} {NOM_COMP[c]:10s} séparé {y['separe']} · val {y['validation'].get('gain_pct')} % · "
                  f"jugé {y['juge'].get('gain_pct')} % ± {y['juge'].get('erreur_type_pct')} (n {y['juge'].get('n')}) · "
                  f"{'RETENU' if y['retenu'] else 'non'} ({y['raison']})", flush=True)
    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'paquet': 769,
           'regle': "S = réglages choisis séparément pour chaque compétition sur la validation 2015-16 → 2019-20 (grilles des "
                    "paquets 747 et 748, non réduites) ; jugé UNE fois contre les réglages communs sur 2020-21 + 2021-22 → "
                    "2025-26 ; retenu, compétition par compétition, si réglages différents, ≥ 1000 matchs (équipe) ou cas "
                    "(joueurs), gain ≥ 0,001 (log loss ; 0,1 % d'EAM pour les joueurs), gain > 3 erreurs types, et gain "
                    "positif sur la validation ; rien n'est intégré",
           'descriptif': A,
           'etude': {'modele_equipe': eq, 'modele_joueurs': jo,
                     'retenus': {'modele_equipe': [c for c in COMPS if eq['par_competition'][c]['retenu']],
                                 'modele_joueurs': [{'statistique': s, 'competition': c,
                                                     'utilise_par_le_site': jo[s]['utilise_par_le_site'],
                                                     'reglage': jo[s]['par_competition'][c]['separe']}
                                                    for s in jo for c in COMPS if jo[s]['par_competition'][c]['retenu']]}}}
    ecrire(rap, sortie)
    print(json.dumps(rap['etude']['retenus'], ensure_ascii=False), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
