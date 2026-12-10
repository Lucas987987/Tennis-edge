#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/modele_nba.py — paquet 797 (08/12/2026). MODULE DE PRODUCTION du modèle NBA « vivant » : des fonctions
pures, sans réseau, sans site, sans workflow. Rien n'est publié par ce module.

À partir des matchs préparés (etude_nba.charger) et, s'il y en a, des rapports officiels de blessures déjà lus
(format de etude_nba.lire_rapport : {'heure', 'lignes', 'non_transmis'}), `rejouer` refait toute l'histoire AU FIL DE
L'EAU : chaque prévision ne voit que les matchs d'avant, et tout ce qui est « vivant » est mis à jour après chaque
match (notes des équipes, avantage du terrain, coefficients de l'écart et du total) ou chaque jour (pente du %).
`prevoir` donne ensuite, pour un match à venir, le % de l'équipe à domicile, l'écart et le total attendus, sans
toucher à l'état. `etat_vivant` résume les paramètres courants.

Architecture (la règle, les grilles et les verdicts sont dans etude_nba_vivant.py ; ici, seulement le calcul) :
  étage 0 — notes : modèle par possessions du paquet 795 (attaque, défense, rythme, avec oubli) et un Elo « à l'écart » ;
            l'avantage du terrain du moteur est fixe ou SUIVI (gain constant) ;
  étage 1 — écart vivant : moindres carrés avec oubli (demi-vie en matchs) de l'écart réel sur des colonnes connues
            avant le match (terrain, force, veille, Elo, repos, voyage, phase de la saison, terrain par équipe,
            absences annoncées) ; le coefficient de la colonne « terrain » EST l'avantage du terrain courant ;
  étage 2 — pente vivante : P(domicile) = logistique(pente × écart attendu), pente réapprise chaque jour sur tous les
            matchs passés, avec oubli ;
  total   — moindres carrés avec oubli sur (1, total du moteur, phases finales).
RÉGLAGES (en bas de ce bloc) : figés par l'étude 797 sur le développement 2015-16 → 2020-21, avant le jugement.

Le lecteur de rapports de production est en réparation (autre tâche) : `charger_rapports` passe pour l'instant par
le lecteur de l'étude 795.

Paquet 801 (08/12/2026) — deux ajouts, sans toucher aux réglages figés :
  - GARDE DES ABSENCES (défaut vu au diagnostic 797 : aux tout premiers rapports les coefficients des absences,
    partis de 0, sont instables — un % annoncé à 0,0) : tant que le modèle a appris sur moins de
    ABSENCES_MIN_RAPPORTS matchs avec rapport, les coefficients des absences sont TENUS À 0 dans la prévision (ils
    continuent d'être appris). L'étude 797 a été jugée AVANT cette garde : ses chiffres « vivant + absences » de
    2021-22 ne seraient plus exactement les mêmes si on la relançait (elle n'est pas relancée : pas de second jugement) ;
  - l'Elo témoin (celui du 795 : K 20, terrain 60, retour 0,6) rejoué ici avec son état final (`elo_temoin`,
    `prevoir_elo`), pour figer son % avant un match à venir (fantôme, basket/nba/fantome_nba.py).
"""
import collections
import datetime as dt
import math

import numpy as np

import etude_nba as E

PAQUET = 797

# ------------------------------------------------------------------------------------------------ constantes
# salle de chaque franchise (latitude, longitude) et conférence ; Toronto a joué 2020-21 à Tampa
LIEUX = {'ATL': (33.757, -84.396, 'E'), 'BKN': (40.683, -73.975, 'E'), 'BOS': (42.366, -71.062, 'E'),
         'CHA': (35.225, -80.839, 'E'), 'CHI': (41.881, -87.674, 'E'), 'CLE': (41.497, -81.688, 'E'),
         'DAL': (32.790, -96.810, 'O'), 'DEN': (39.749, -105.008, 'O'), 'DET': (42.341, -83.055, 'E'),
         'GS': (37.768, -122.388, 'O'), 'HOU': (29.751, -95.362, 'O'), 'IND': (39.764, -86.156, 'E'),
         'LAC': (34.043, -118.267, 'O'), 'LAL': (34.043, -118.267, 'O'), 'MEM': (35.138, -90.051, 'O'),
         'MIA': (25.781, -80.188, 'E'), 'MIL': (43.045, -87.917, 'E'), 'MIN': (44.979, -93.276, 'O'),
         'NO': (29.949, -90.082, 'O'), 'NY': (40.751, -73.994, 'E'), 'OKC': (35.463, -97.515, 'O'),
         'ORL': (28.539, -81.384, 'E'), 'PHI': (39.901, -75.172, 'E'), 'PHX': (33.446, -112.071, 'O'),
         'POR': (45.532, -122.667, 'O'), 'SA': (29.427, -98.437, 'O'), 'SAC': (38.580, -121.500, 'O'),
         'TOR': (43.643, -79.379, 'E'), 'UTAH': (40.768, -111.901, 'O'), 'WSH': (38.898, -77.021, 'E')}
TAMPA = (27.943, -82.452)
MATCHS_PREVUS = {2020: 72}                                    # saison régulière : 82 sinon
POIDS_STATUT = {'Out': 1.0, 'Doubtful': 1.0, 'Questionable': 0.5}   # fixé à l'avance (demande de Lucas)

BASE = ('terrain', 'force', 'veille_dom', 'veille_ext')
ELO = ('elo',)
REPOS = ('repos', 'trois_en_quatre', 'voyage')
PHASE = ('debut', 'terrain_finales', 'force_finales', 'elimine', 'acquis')
TERRAIN_EQUIPE = ('terrain_equipe',)
ABSENCES = {'minutes': ('abs_minutes',), 'production': ('abs_minutes', 'abs_production'),
            'plus_minus': ('abs_minutes', 'abs_production', 'abs_plus_minus')}
COLONNES = BASE + ELO + REPOS + PHASE + TERRAIN_EQUIPE + ABSENCES['plus_minus']
COL_TOTAL = ('constante', 'total_moteur', 'finales')

# réglages du paquet 795 (appris sur 2016-17 → 2019-20), repris tels quels pour l'étage 0 et pour la référence figée
MOTEUR_795 = {'ke': 0.03, 'kt': 0.05, 'r': 0.65, 'kl': 0.01, 'depart': (108.0, 97.0)}
ELO_ECART_795 = {'K': 8, 'H': 60, 'r': 0.6}
FIGE_795 = dict(MOTEUR_795, terrain_moteur=('fixe', 2.5), etage1=None, repos_fixe=(-1.79, 2.33), pente=('fixe', 0.13891),
                total=('fixe', 1.63), absences=None)


def reglages(**k):
    """Réglages complets à partir de ceux du 795 figé, avec les changements demandés."""
    r = dict(FIGE_795)
    r.update(k)
    return r


# RÉGLAGES RETENUS — figés par l'étude 797 à la fin du développement (2015-16 → 2020-21), AVANT le jugement.
# Terrain du moteur suivi (gain 0,002) ; étage 1 de demi-vie 1230 matchs (une saison) sur terrain, force, veille × 2,
# Elo à l'écart et terrain par équipe (gain 0,05) ; pente réapprise chaque jour, demi-vie 615 matchs ; total vivant
# (demi-vie 1230). « Repos et voyages » et « phase de la saison » n'ont pas passé le développement.
REGLAGES = reglages(terrain_moteur=('suivi', 0.002),
                    etage1={'demi_vie': 1230, 'colonnes': list(BASE + ELO + TERRAIN_EQUIPE), 'gain_terrain_equipe': 0.05},
                    pente=('vivante', 615), total=('vivant', 1230))
# Le même, plus les absences annoncées (valeur choisie au développement : minutes, production et plus-minus) ;
# leurs coefficients partent de 0 et s'apprennent au fil de l'eau depuis les premiers rapports (2021-22).
REGLAGES_AVEC_ABSENCES = reglages(terrain_moteur=('suivi', 0.002),
                                  etage1={'demi_vie': 1230, 'colonnes': list(BASE + ELO + TERRAIN_EQUIPE + ABSENCES['plus_minus']),
                                          'gain_terrain_equipe': 0.05},
                                  pente=('vivante', 615), total=('vivant', 1230), absences='rapport')

# FANTÔME NBA (comme le fantôme européen de basket/previsions.py) : les % des DEUX candidats (REGLAGES et
# REGLAGES_AVEC_ABSENCES ; aucun n'a été retenu au jugement 797) sont calculés et figés avant chaque match de 2026-27,
# avec celui de l'Elo figé, jamais affichés. Règle PROPOSÉE (à valider par Lucas avant le premier match suivi) :
# on compte les matchs joués à partir de FANTOME_NBA_DEPUIS ; aucun verdict avant FANTOME_NBA_MIN matchs ; à ce
# moment, le % est publiable si (1) son log loss est meilleur que celui de l'Elo figé d'au moins 2 erreurs types,
# (2) l'erreur de calibration moyenne pondérée est ≤ 3 points, (3) aucune tranche de 10 % d'au moins 200 matchs ne
# s'écarte de plus de 5 points (à 1000 matchs, une tranche de 200 matchs bouge toute seule de ± 3 points : le seuil
# de 3 points par tranche, celui de l'étude, n'a de sens que sur plusieurs milliers de matchs). Sinon on continue.
FANTOME_NBA_DEPUIS = '2026-12-09'
FANTOME_NBA_MIN = 1000

# 801 — GARDE DES ABSENCES. Nombre de matchs AVEC rapport à avoir appris avant que les coefficients des absences
# comptent dans une prévision. Fixé par convention, SANS regarder 2021-2026 : c'est le seuil que ce module et les
# études 795/797 emploient déjà partout pour « assez de matchs pour croire un chiffre » (la pente du % n'est apprise
# qu'à partir de 200 matchs ; une tranche de calibration n'est jugée qu'à partir de 200 matchs), et c'est quatre fois
# l'amorçage de l'étage 1 (50 matchs pour 6 colonnes toujours renseignées), parce que les 3 colonnes d'absences sont
# très liées entre elles et nulles ou presque dans beaucoup de matchs. 200 matchs ≈ un mois de saison régulière.
ABSENCES_MIN_RAPPORTS = 200
ELO_TEMOIN_795 = {'K': 20, 'H': 60, 'r': 0.6}                 # témoin Elo du 795 (référence du fantôme)


# ------------------------------------------------------------------------------------------------ outils
def _km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742.0 * math.asin(min(1.0, math.sqrt(h)))


def terrain_neutre(m):
    """840 (10/12/2026) : pas d'équipe à domicile — bulle d'Orlando, ou terrain neutre annoncé par ESPN (finale de la
    NBA Cup à Indianapolis, matchs délocalisés en Europe ou au Mexique). Même traitement que la bulle : aucun avantage du
    terrain (moteur, colonnes, terrain par équipe, Elo). Le rejeu historique n'a aucun match marqué : inchangé."""
    return bool(m.get('bulle') or m.get('neutre') is True)


def lieu(m):
    """Où se joue le match : la salle de l'équipe à domicile (bulle : Orlando ; Toronto 2020-21 : Tampa)."""
    if m.get('bulle'):
        return LIEUX['ORL'][:2]
    if m['dom'] == 'TOR' and m['saison'] == 2020:
        return TAMPA
    return LIEUX[m['dom']][:2]


def score_de_jeu(j):
    """« Game Score » d'une ligne de feuille : la production d'un joueur en un seul nombre."""
    return (j[4] + 0.4 * j[5] - 0.7 * j[6] - 0.4 * (j[10] - j[9]) + 0.7 * j[11] + 0.3 * j[12] + j[15] + 0.7 * j[14]
            + 0.7 * j[16] - 0.4 * j[18] - j[17])


def pente_ponderee(x, y, w, depart=0.1, iters=4, rappel=1.0):
    """c tel que logistique(c·x) colle à y, chaque match pesant w (Newton à une dimension, rappel léger vers 0,1)."""
    c = float(depart)
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-c * x))
        g = float((w * (y - p) * x).sum()) - rappel * (c - 0.1)
        h = float((w * p * (1 - p) * x * x).sum()) + rappel
        c += g / h
    return min(max(c, 0.01), 1.0)


class _Carres:
    """Moindres carrés avec oubli (et un rappel léger vers 0) : coefficients remis à jour après chaque match."""

    def __init__(self, d, demi_vie, rappel=1.0):
        self.A, self.b, self.n = np.zeros((d, d)), np.zeros(d), 0
        self.oubli = 1.0 if not demi_vie else 0.5 ** (1.0 / demi_vie)
        self.rappel = rappel * np.eye(d)
        self.beta = np.zeros(d)

    def apprendre(self, x, y):
        self.A = self.oubli * self.A + np.outer(x, x)
        self.b = self.oubli * self.b + x * y
        self.n += 1
        self.beta = np.linalg.solve(self.A + self.rappel, self.b)


# ------------------------------------------------------------------------------------------------ état
def etat_initial(reg=None):
    reg = dict(REGLAGES if reg is None else reg)
    e1 = reg.get('etage1')
    et = {'reg': reg, 'n': 0, 'saison': None, 'jour': None,
          'O': collections.defaultdict(float), 'D': collections.defaultdict(float), 'T': collections.defaultdict(float),
          'Le': reg['depart'][0], 'Lp': reg['depart'][1],
          'HA': reg['terrain_moteur'][1] if reg['terrain_moteur'][0] == 'fixe' else 3.0,
          'elo': {}, 'dernier': {}, 'jours': collections.defaultdict(list), 'joues': collections.defaultdict(int),
          'bilan': collections.defaultdict(lambda: [0, 0]),
          'res_dom': collections.defaultdict(float), 'res_ext': collections.defaultdict(float),
          'feuilles': collections.defaultdict(lambda: collections.deque(maxlen=10)), 'saison_feuilles': {},
          'joueurs': {}, 'ligue_sj': 0.0, 'ligue_min': 0.0, 'n_rapport': 0, 'abs_pos': [],
          'cols': tuple(e1['colonnes']) if e1 else (), 'e1': None, 'tot': None,
          'pente': reg['pente'][1] if reg['pente'][0] == 'fixe' else 0.1, 'jour_pente': None,
          'h_mu': np.zeros(4096), 'h_y': np.zeros(4096)}
    if e1:
        et['idx'] = [COLONNES.index(c) for c in et['cols']]
        et['abs_pos'] = [k for k, c in enumerate(et['cols']) if c in ABSENCES['plus_minus']]     # 801 : garde
        et['e1'] = _Carres(len(et['cols']), e1.get('demi_vie'))
    if reg['total'][0] == 'vivant':
        et['tot'] = _Carres(len(COL_TOTAL), reg['total'][1], rappel=1e-3)
    return et


def _repos(et, code, jour, ici, saison):
    """(jours depuis le dernier match plafonnés à 4, veille ?, 3e match en 4 soirs ?, milliers de km depuis le dernier)."""
    d = et['dernier'].get(code)
    if d is None or d[2] != saison:
        return 4, 0, 0, 0.0
    ecart = (jour - d[0]).days
    recents = sum(1 for j in et['jours'][code][-2:] if 0 < (jour - j).days <= 3)
    return min(max(ecart, 0), 4), int(ecart == 1), int(recents >= 2), min(_km(d[1], ici) / 1000.0, 4.0)


def _enjeu(et, m):
    """Fin de saison régulière : (éliminée ?, rang acquis ?) pour (domicile, extérieur), d'après les seules victoires
    (sans les règles de départage). Avant 60 % de la saison, rien."""
    out = [[0, 0], [0, 0]]
    if m.get('type', 'reguliere') != 'reguliere' or m.get('bulle'):
        return out
    prevus = MATCHS_PREVUS.get(m['saison'], 82)
    places = 10 if m['saison'] >= 2020 else 8
    for k, code in enumerate((m['dom'], m['ext'])):
        v, n = et['bilan'][code]
        if n < 0.6 * prevus:
            continue
        reste = max(prevus - n, 0)
        autres = [(et['bilan'][c][0], max(prevus - et['bilan'][c][1], 0)) for c in LIEUX
                  if c != code and LIEUX[c][2] == LIEUX[code][2]]
        devant_sur = sum(1 for w, r in autres if w > v + reste)            # ne peuvent plus être rattrapées
        peuvent = sum(1 for w, r in autres if w + r >= v)                    # peuvent finir à sa hauteur ou devant
        fige = all((w > v + reste) or (w + r < v) for w, r in autres)
        out[k][0] = int(devant_sur >= places)
        out[k][1] = int(fige and peuvent < places)
    return out


def _absences(et, m, lignes, mode):
    """Valeur perdue par chaque équipe d'après le rapport d'avant-match (mode « rapport ») ou, pour le développement
    seulement, d'après les joueurs de la rotation qui n'ont pas joué (mode « oracle », connu APRÈS le match).
    Rend (ok, [minutes/48, production, plus-minus] extérieur − domicile, détail par équipe)."""
    pertes, detail = [], {}
    gbar = et['ligue_sj'] / et['ligue_min'] if et['ligue_min'] > 0 else 0.0
    for code in (m['dom'], m['ext']):
        hist = et['feuilles'][code] if et['saison_feuilles'].get(code) == m['saison'] else ()
        moy = collections.defaultdict(float)
        for f in hist:
            for k, v in f.items():
                moy[k] += v / len(hist)
        if mode == 'oracle':
            if not m.get('exploitable'):
                return False, [0.0, 0.0, 0.0], {}
            joue = {E.cle_nom(j[1]) for j in m['joueurs'][code]}
            cites = [(k, 1.0) for k in moy if k not in joue]
        else:
            L = lignes.get(code) if lignes else None
            if L is None:
                return False, [0.0, 0.0, 0.0], {}
            cites = []
            for x in L:
                w = POIDS_STATUT.get(x[4], 0.0)
                if not w:
                    continue
                cle = x[3]
                if cle not in moy and cle:                         # « Alexandre Sarr » pour « Alex Sarr » : même nom de famille
                    fam = cle.split()[-1]
                    c = [k for k in moy if k.split()[-1:] == [fam]]
                    cle = c[0] if len(c) == 1 else cle
                cites.append((cle, w))
        p, det = [0.0, 0.0, 0.0], []
        for cle, w in cites:
            mn = moy.get(cle, 0.0)
            if mn <= 0:
                continue
            j = et['joueurs'].get(cle)
            e = ((j[0] + 200.0 * gbar) / (j[1] + 200.0) - gbar) if j else 0.0
            r = j[2] / (j[1] + 1000.0) if j else 0.0
            p[0] += w * mn / 48.0
            p[1] += w * mn * e
            p[2] += w * mn * r
            det.append((cle, w, round(mn, 1)))
        p[0] = min(p[0], 200.0 / 48.0)
        pertes.append(p)
        detail[code] = det
    return True, [pertes[1][k] - pertes[0][k] for k in range(3)], detail


def _voir(et, m, lignes=None):
    """Tout ce que le modèle sait AVANT le match m (ne modifie pas l'état)."""
    reg = et['reg']
    h, a = m['dom'], m['ext']
    r = reg['r'] if (et['saison'] is not None and m['saison'] != et['saison']) else 1.0     # retour vers la moyenne
    relo = ELO_ECART_795['r'] if r != 1.0 else 1.0
    bulle = terrain_neutre(m)
    Oh, Oa, Dh, Da, Th, Ta = (r * et[k][c] for k, c in (('O', h), ('O', a), ('D', h), ('D', a), ('T', h), ('T', a)))
    ha = 0.0 if bulle else et['HA']
    ry = et['Lp'] + Th + Ta
    eh, ea = et['Le'] + Oh + Da + ha / 2, et['Le'] + Oa + Dh - ha / 2
    force = ry * (Oh + Da - Oa - Dh) / 100.0
    Rh, Ra = (1500 + relo * (et['elo'].get(c, 1500.0) - 1500) for c in (h, a))
    jour = dt.date.fromisoformat(m['jour'])
    ici = lieu(m)
    rh, ra = _repos(et, h, jour, ici, m['saison']), _repos(et, a, jour, ici, m['saison'])
    nh, na = ((et['joues'][c] if m['saison'] == et['saison'] else 0) for c in (h, a))
    finales = int(m.get('type', 'reguliere') != 'reguliere')
    terrain = 0.0 if bulle else 1.0
    x = np.zeros(len(COLONNES))
    x[0], x[1], x[2], x[3] = terrain, force, rh[1], ra[1]
    x[4] = (Rh - Ra) / 25.0
    x[5], x[6], x[7] = rh[0] - ra[0], ra[2] - rh[2], ra[3] - rh[3]
    if m.get('neutre') is True and not m.get('bulle'):
        x[7] = 0.0                     # 840 : salle neutre inconnue des données → pas de différence de voyage
    x[8] = force * max(0.0, 1.0 - min(nh, na) / 20.0)
    x[9], x[10] = terrain * finales, force * finales
    if 'elimine' in et['cols']:
        en = _enjeu(et, m) if m['saison'] == et['saison'] else [[0, 0], [0, 0]]
        x[11], x[12] = en[1][0] - en[0][0], en[1][1] - en[0][1]
    x[13] = terrain * ((et['res_dom'][h] - et['res_ext'][h]) + (et['res_dom'][a] - et['res_ext'][a])) / 2.0
    v = {'x': x, 'ry': ry, 'eh': eh, 'ea': ea, 'ha': ha, 'r': r, 'relo': relo, 'Rh': Rh, 'Ra': Ra, 'finales': finales,
         'jour': jour, 'ici': ici, 'rapport': False, 'absents': {}}
    if reg.get('absences'):
        ok, p, det = _absences(et, m, lignes, 'oracle' if reg['absences'] == 'oracle' else 'rapport')
        x[14], x[15], x[16] = p
        v['rapport'], v['absents'] = ok, det
    return v


def _prevision(et, v):
    """% domicile, écart et total attendus, à partir de ce qui a été vu (ne modifie pas l'état)."""
    reg = et['reg']
    x = v['x']
    if et['e1'] is None:
        mu = v['ry'] * (v['eh'] - v['ea']) / 100.0 + reg['repos_fixe'][0] * x[2] + reg['repos_fixe'][1] * x[3]
        terrain = v['ry'] * et['HA'] / 100.0
    elif et['e1'].n < 50:                                       # amorçage : les notes seules
        mu, terrain = x[1] + 2.5 * x[0], 2.5
    else:
        xs = x[et['idx']]
        beta = et['e1'].beta
        if et['abs_pos'] and not absences_actives(et):         # 801 : coefficients des absences tenus à 0
            beta = beta.copy()
            beta[et['abs_pos']] = 0.0
        mu = float(xs @ beta)
        terrain = float(et['e1'].beta[0])
    tm = v['ry'] * (v['eh'] + v['ea']) / 100.0
    if et['tot'] is None:
        total = tm + reg['total'][1]
    elif et['tot'].n < 50:
        total = tm
    else:
        total = float(np.array([1.0, tm, v['finales']]) @ et['tot'].beta)
    p = 1.0 / (1.0 + math.exp(-et['pente'] * mu))
    return {'p': p, 'mu': mu, 'total': total, 'total_moteur': tm, 'terrain_pts': terrain, 'pente': et['pente']}


def _apprendre(et, m, v, prev):
    """Met tout à jour avec le résultat du match m (après sa prévision)."""
    reg = et['reg']
    h, a = m['dom'], m['ext']
    if v['r'] != 1.0:                                           # nouvelle saison : retour vers la moyenne, pour tous
        for dico in (et['O'], et['D'], et['T']):
            for k in dico:
                dico[k] *= v['r']
        for k in et['elo']:
            et['elo'][k] = 1500 + v['relo'] * (et['elo'][k] - 1500)
    if m['saison'] != et['saison']:
        et['saison'] = m['saison']
        et['joues'].clear()
        et['bilan'].clear()
    y = 1.0 if m['pd'] > m['pe'] else 0.0
    ecart = float(m['pd'] - m['pe'])
    # étage 0 — possessions (comme au 795)
    ke, kt, kl = reg['ke'], reg['kt'], reg['kl']
    if m.get('exploitable'):
        poss = m['poss']
        e = m['rythme'] - v['ry']
        et['T'][h] += kt * e
        et['T'][a] += kt * e
        et['Lp'] += kl * e
    else:
        poss = v['ry']
    rh, ra = 100.0 * m['pd'] / poss - v['eh'], 100.0 * m['pe'] / poss - v['ea']
    et['O'][h] += ke * rh
    et['D'][a] += ke * rh
    et['O'][a] += ke * ra
    et['D'][h] += ke * ra
    et['Le'] += kl * (rh + ra) / 2
    if reg['terrain_moteur'][0] == 'suivi' and not terrain_neutre(m):
        et['HA'] += reg['terrain_moteur'][1] * (rh - ra) / 2
    # étage 0 — Elo à l'écart
    d = v['Rh'] - v['Ra'] + (0 if terrain_neutre(m) else ELO_ECART_795['H'])
    pe = 1.0 / (1.0 + 10 ** (-d / 400.0))
    k = ELO_ECART_795['K'] * math.log(abs(ecart) + 1) * 2.2 / (0.001 * (d if y else -d) + 2.2)
    et['elo'][h], et['elo'][a] = v['Rh'] + k * (y - pe), v['Ra'] - k * (y - pe)
    # terrain par équipe : écart réel − écart attendu SANS cette colonne, en moyenne avec oubli, à domicile et dehors
    if 'terrain_equipe' in et['cols'] and et['e1'].n >= 50 and not terrain_neutre(m):
        g = reg['etage1'].get('gain_terrain_equipe', 0.05)
        j = et['cols'].index('terrain_equipe')
        res = ecart - (prev['mu'] - et['e1'].beta[j] * v['x'][13])
        et['res_dom'][h] += g * (res - et['res_dom'][h])
        et['res_ext'][a] += g * (-res - et['res_ext'][a])
    # étages 1 et 2, total
    if et['e1'] is not None:
        et['e1'].apprendre(v['x'][et['idx']], ecart)
    if v.get('rapport') and reg.get('absences') == 'rapport':
        et['n_rapport'] += 1                                    # 801 : matchs appris AVEC un rapport d'avant-match
    if et['tot'] is not None:
        et['tot'].apprendre(np.array([1.0, prev['total_moteur'], v['finales']]), float(m['pd'] + m['pe']))
    n = et['n']
    if n >= len(et['h_mu']):
        et['h_mu'] = np.concatenate([et['h_mu'], np.zeros(len(et['h_mu']))])
        et['h_y'] = np.concatenate([et['h_y'], np.zeros(len(et['h_y']))])
    et['h_mu'][n], et['h_y'][n] = prev['mu'], y
    et['n'] = n + 1
    # calendrier
    for code in (h, a):
        et['dernier'][code] = (v['jour'], v['ici'], m['saison'])
        et['jours'][code] = (et['jours'][code] + [v['jour']])[-3:]
        et['joues'][code] += 1
    if m.get('type', 'reguliere') == 'reguliere' and not m.get('bulle'):
        et['bilan'][h][0] += int(y)
        et['bilan'][a][0] += int(1 - y)
        et['bilan'][h][1] += 1
        et['bilan'][a][1] += 1
    et['jour'] = m['jour']
    # joueurs (seulement si les absences servent)
    if reg.get('absences') and m.get('exploitable'):
        dec = 0.5 ** (1.0 / 40.0)
        duree = max(m['minutes_equipe'] / 5.0, 40.0)
        for code, marge in ((h, ecart), (a, -ecart)):
            if et['saison_feuilles'].get(code) != m['saison']:
                et['saison_feuilles'][code] = m['saison']
                et['feuilles'][code].clear()
            f = {}
            for j in m['joueurs'][code]:
                cle = E.cle_nom(j[1])
                f[cle] = j[3]
                s = et['joueurs'].get(cle)
                if s is None:
                    s = et['joueurs'][cle] = [0.0, 0.0, 0.0]
                sj = score_de_jeu(j)
                s[0] = s[0] * dec + sj
                s[1] = s[1] * dec + j[3]
                s[2] = s[2] * dec + (j[19] - marge * j[3] / duree)
                et['ligue_sj'] += sj
                et['ligue_min'] += j[3]
            et['feuilles'][code].append(f)
        et['ligue_sj'] *= 0.999
        et['ligue_min'] *= 0.999


def _pente_du_jour(et, jour):
    """Étage 2 : au premier match d'un nouveau jour, la pente est réapprise sur tous les matchs passés (avec oubli)."""
    reg = et['reg']
    if reg['pente'][0] != 'vivante' or et['jour_pente'] == jour:
        return
    et['jour_pente'] = jour
    n = et['n']
    if n < 200:
        return
    H = reg['pente'][1]
    w = np.ones(n) if not H else 0.5 ** ((n - 1 - np.arange(n)) / float(H))
    et['pente'] = pente_ponderee(et['h_mu'][:n], et['h_y'][:n], w, depart=et['pente'])


def absences_actives(et):
    """801 : les coefficients des absences comptent-ils déjà ? (assez de matchs appris avec rapport ; le mode
    « oracle » du développement n'est pas concerné)."""
    if et['reg'].get('absences') != 'rapport':
        return bool(et['reg'].get('absences'))
    return et['n_rapport'] >= et['reg'].get('absences_min_rapports', ABSENCES_MIN_RAPPORTS)


# ------------------------------------------------------------------------------------------------ Elo témoin (801)
def elo_temoin(M, K=None, H=None, r=None):
    """L'Elo témoin du 795 (etude_nba.elo, même calcul) rejoué sur M → (P(domicile) avant chaque match, état final
    {'notes', 'saison', 'H', 'r'}) : l'état sert à `prevoir_elo` pour un match à venir."""
    K, H, r = (ELO_TEMOIN_795[k] if v is None else v for k, v in (('K', K), ('H', H), ('r', r)))
    R, saison = {}, None
    p = np.zeros(len(M))
    for i, m in enumerate(M):
        if m['saison'] != saison:
            saison = m['saison']
            for k in R:
                R[k] = 1500 + r * (R[k] - 1500)
        a, b = R.get(m['dom'], 1500.0), R.get(m['ext'], 1500.0)
        pi = 1.0 / (1.0 + 10 ** (-(a - b + (0 if terrain_neutre(m) else H)) / 400.0))
        p[i] = pi
        y = 1.0 if m['pd'] > m['pe'] else 0.0
        R[m['dom']], R[m['ext']] = a + K * (y - pi), b - K * (y - pi)
    return p, {'notes': R, 'saison': saison, 'H': H, 'r': r}


def prevoir_elo(etat, m):
    """% de l'équipe à domicile selon l'Elo témoin pour un match à venir (ne modifie pas l'état)."""
    f = etat['r'] if (etat['saison'] is not None and m['saison'] != etat['saison']) else 1.0
    a, b = (1500 + f * (etat['notes'].get(c, 1500.0) - 1500) for c in (m['dom'], m['ext']))
    return round(100.0 / (1.0 + 10 ** (-(a - b + (0 if terrain_neutre(m) else etat['H'])) / 400.0)), 1)


# ------------------------------------------------------------------------------------------------ interface
def lignes_du_match(m, rapport):
    """Rapport du jour → {équipe: lignes} si le rapport précède le coup d'envoi et si les DEUX équipes l'ont transmis,
    sinon None (pas de correction d'absences pour ce match)."""
    if not rapport or rapport.get('heure') is None or not rapport.get('lignes') or m['heure_ny'] < rapport['heure']:
        return None
    non = rapport.get('non_transmis') or []
    if any([m['jour'], c] in non or (m['jour'], c) in non for c in (m['dom'], m['ext'])):
        return None
    out = {m['dom']: [], m['ext']: []}
    for x in rapport['lignes']:
        if x[0] == m['jour'] and x[1] in out:
            out[x[1]].append(x)
    return out


def rejouer(M, rapports=None, reg=None):
    """Rejoue tous les matchs de M (triés du plus ancien au plus récent) au fil de l'eau.
    Rend (prévisions : tableaux alignés sur M, état vivant après le dernier match)."""
    et = etat_initial(reg)
    n = len(M)
    P = {k: np.zeros(n) for k in ('p', 'mu', 'total', 'terrain_pts', 'pente')}
    P['rapport'] = np.zeros(n, dtype=bool)
    avec = bool(et['reg'].get('absences') == 'rapport' and rapports)
    for i, m in enumerate(M):
        _pente_du_jour(et, m['jour'])
        v = _voir(et, m, lignes_du_match(m, rapports.get(m['jour'])) if avec else None)
        prev = _prevision(et, v)
        for k in ('p', 'mu', 'total', 'terrain_pts', 'pente'):
            P[k][i] = prev[k]
        P['rapport'][i] = v['rapport']
        _apprendre(et, m, v, prev)
    return P, et


def prevoir(et, m, rapport=None):
    """Prévision d'un match À VENIR : m = {'saison', 'jour' (New York), 'heure_ny', 'dom', 'ext', 'type'}.
    Ne modifie pas l'état (à un détail près : la pente du jour est réapprise si la date a changé)."""
    m = dict(m)
    m.setdefault('type', 'reguliere')
    m.setdefault('heure_ny', 19 * 60)
    _pente_du_jour(et, m['jour'])
    v = _voir(et, m, lignes_du_match(m, rapport) if et['reg'].get('absences') == 'rapport' else None)
    p = _prevision(et, v)
    return {'dom': m['dom'], 'ext': m['ext'], 'jour': m['jour'], 'p_dom': round(100 * p['p'], 1), 'ecart': round(p['mu'], 1),
            'total': round(p['total'], 1), 'score_dom': round((p['total'] + p['mu']) / 2, 1),
            'score_ext': round((p['total'] - p['mu']) / 2, 1), 'rapport_utilise': bool(v['rapport']),
            'absences_actives': bool(et['abs_pos'] and absences_actives(et)), 'terrain_pts': round(p['terrain_pts'], 2),
            'absents_comptes': {c: [list(t) for t in L] for c, L in v['absents'].items()}}


def etat_vivant(et):
    """Résumé lisible des paramètres courants."""
    net = {c: et['O'][c] - et['D'][c] for c in set(et['O']) | set(et['D'])}
    out = {'matchs_vus': et['n'], 'dernier_jour': et['jour'], 'saison': et['saison'], 'pente': round(float(et['pente']), 5),
           'terrain_moteur_pts_pour_100': round(float(et['HA']), 2), 'ligue_efficacite': round(float(et['Le']), 1),
           'ligue_rythme': round(float(et['Lp']), 1),
           'forces_pts_pour_100': {c: round(v, 1) for c, v in sorted(net.items(), key=lambda t: -t[1])}}
    if et['e1'] is not None:
        out['ecart_coefficients'] = {c: round(float(b), 3) for c, b in zip(et['cols'], et['e1'].beta)}
        out['terrain_pts'] = round(float(et['e1'].beta[0]), 2)
    else:
        out['terrain_pts'] = round(float(et['HA'] * et['Lp'] / 100.0), 2)
    if et['abs_pos']:                                           # 801
        out['matchs_avec_rapport'] = et['n_rapport']
        out['absences_actives'] = bool(absences_actives(et))
    if et['tot'] is not None:
        out['total_coefficients'] = {c: round(float(b), 3) for c, b in zip(COL_TOTAL, et['tot'].beta)}
    return out


def charger_rapports(dossier, M):
    """Rapports lus, {jour: rapport} — pour l'instant par le lecteur de l'étude 795 (celui de production est en réparation)."""
    return E.charger_rapports(dossier, M)[0]


def bilan_fantome_nba(suivi, quoi='p_vivant'):
    """Bilan du fantôme NBA. suivi = {id: {'debut': 'AAAA-MM-JJ…', 'p_vivant': %, 'p_vivant_absences': %, 'p_elo': %,
    'pd': …, 'pe': …}} (les % figés avant le match) ; `quoi` : le % à juger. Rend {n, log loss des deux, gain, erreur
    type, calibration, verdict} selon la règle écrite en tête de ce module."""
    L = [(x[quoi] / 100.0, x['p_elo'] / 100.0, 1.0 if x['pd'] > x['pe'] else 0.0) for k, x in sorted(suivi.items())
         if not str(k).startswith('_') and x.get('pd') is not None and x.get(quoi) is not None
         and x.get('p_elo') is not None and x['pd'] != x['pe'] and str(x.get('debut', ''))[:10] >= FANTOME_NBA_DEPUIS]
    n = len(L)
    if not n:
        return {'n': 0, 'verdict': f'en cours (0/{FANTOME_NBA_MIN} matchs)'}
    p, q, y = (np.array(c) for c in zip(*L))
    g, se, z = E.gain_z(E.log_loss(q, y) - E.log_loss(p, y))
    cal, _, pire = E.calibration(p, y)
    ecm = sum(t['n'] * abs(t['annonce'] - t['reel']) for t in cal) / n
    pire5 = max([abs(t['annonce'] - t['reel']) for t in cal if t['n'] >= 200] or [0.0])
    if n < FANTOME_NBA_MIN:
        verdict = f'en cours ({n}/{FANTOME_NBA_MIN} matchs)'
    elif z > 2 and ecm <= 3.0 and pire5 <= 5.0:
        verdict = 'PUBLIABLE (règle 797 : > 2 erreurs types sur l\'Elo, calibration moyenne ≤ 3 points, aucune tranche > 5)'
    else:
        verdict = f'en cours ({n} matchs, pas encore concluant)'
    return {'n': n, 'log_loss_vivant': round(float(E.log_loss(p, y).mean()), 5), 'log_loss_elo': round(float(E.log_loss(q, y).mean()), 5),
            'gain': round(g, 5), 'erreur_type': round(se, 5), 'z': round(z, 2),
            'vainqueurs_pct': round(100 * float(((p > 0.5) == (y > 0.5)).mean()), 1),
            'erreur_calibration_moyenne_pts': round(ecm, 2), 'pire_tranche_200_pts': round(pire5, 1), 'calibration': cal,
            'verdict': verdict}
