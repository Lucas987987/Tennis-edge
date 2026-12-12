#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_nba.py — paquet 795 (08/12/2026, Lucas : la NBA « avec ses propres analyses, indépendantes de
l'Europe »). PREMIÈRE ÉTUDE NBA : privée, rien n'est branché sur le site, rien n'est publié. Étude sportive seulement :
des résultats de matchs, des feuilles de stats et des rapports de blessures, rien d'autre.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données : basket/nba/brut/NBA2015 … NBA2026 (feuilles ESPN, paquet 769) et basket/nba/blessures/ (rapports officiels
d'avant-match, paquet 778). Rien de l'Europe n'est repris : les méthodes ressemblent (747, 748, 787, 758/764), tous
les réglages sont réappris et rejugés sur la NBA.

Tri des données (constaté au contrôle de qualité, avant tout modèle) :
  - on ne garde que les matchs entre les 30 franchises (All-Star Game, Rising Stars… écartés : codes d'équipe hors liste) ;
  - saison régulière, play-in et phases finales (champ « type » d'ESPN) sont jugés ENSEMBLE, détail donné en information ;
  - le champ « prol » est toujours à 0 dans la collecte : les prolongations sont déduites des minutes de la feuille ;
  - une feuille est « exploitable » si, pour les deux équipes, les minutes font au moins 200 et les points des joueurs
    sont à 3 points au plus du score. Sinon (≈ 13 % des matchs 2015-16 → 2017-18, lignes à zéro chez ESPN) le match
    ne sert que par son score (équipes) et aucun de ses joueurs n'est appris ni jugé ;
  - bulle d'Orlando (saison 2019-20, matchs à partir du 30/07/2020) : terrain neutre, avantage du terrain nul ;
  - 2019-20 (écourtée) reste dans l'apprentissage ; 2020-21 (72 matchs, salles vides) est À PART.

Découpage, le même pour les parties 1 et 2 :
  - APPRENDRE sur 2015-16 → 2019-20 (2015-16 sert d'amorçage : jamais dans une mesure) ; les réglages sont choisis sur
    la VALIDATION INTERNE 2018-19 → 2019-20 (les pentes et tables sont alors apprises sur 2016-17 → 2017-18), puis
    pentes, tables et fourchettes sont réapprises sur 2016-17 → 2019-20 avec ces réglages, et tout est figé ;
  - 2020-21 : jamais jugée, donnée en information ; elle met seulement les notes à jour ;
  - JUGER UNE SEULE FOIS sur 2021-22 → 2025-26 ; 2026-27 (en cours) jamais jugée : exemples seulement.
  Les notes (équipes, joueurs) continuent d'être mises à jour match après match pendant la période jugée, avec les
  réglages figés : chaque prévision n'utilise que des matchs antérieurs.
Seuils communs : au moins 1 000 cas ; un gain compte s'il dépasse 3 erreurs types, l'erreur type étant calculée MATCH
PAR MATCH (les joueurs d'un même match ne sont pas indépendants).

1. ÉQUIPES — P(victoire de l'équipe à domicile), écart et total de points (prolongation comprise).
  Témoin 0 : l'avantage du terrain seul (part de victoires à domicile et écart moyen de l'apprentissage).
  Témoin 1 : un Elo simple (K, avantage du terrain, retour vers la moyenne à chaque saison), réglé sur la validation ;
    son écart attendu = droite apprise sur l'apprentissage ; total attendu des témoins = moyenne des totaux des deux
    équipes cette saison (à défaut, moyenne de la ligue sur les 300 derniers matchs).
  Information seulement : un Elo « à l'écart » (la mise à jour grandit avec l'écart de points), pour savoir si le
    candidat apporte plus que l'écart de points seul. Il ne décide de rien.
  Candidat unique : un modèle par possessions. Chaque équipe a trois notes avec oubli (mise à jour à gain constant) :
    attaque et défense en points pour 100 possessions (écart à la ligue) et rythme (possessions par 48 minutes) ; le
    niveau de la ligue suit lentement ; retour vers la moyenne à chaque saison ; avantage du terrain en points pour
    100 possessions, fixe ou suivi lentement (au choix de la validation) ; possessions = tirs tentés − rebonds
    offensifs + pertes + 0,44 × lancers tentés. P(victoire) = logistique(pente × écart attendu). Le repos (match la
    veille, connu avant le match) est ajouté à l'écart attendu SEULEMENT s'il baisse le log loss de la validation.
  Mesures : log loss, % de vainqueurs trouvés, calibration par tranches de 10 %, erreur absolue moyenne sur l'écart et
    sur le total.
  RETENU si, sur la période jugée : ≥ 1 000 matchs, (log loss Elo − log loss candidat) > 3 erreurs types, ET calibré
    (dans chaque tranche de 10 % d'au moins 200 matchs, |% annoncé moyen − fréquence réelle| ≤ 3 points).

2. JOUEURS — valeur attendue de chaque statistique pour un joueur QUI JOUE (minutes > 0 ; la feuille ne dit pas
  avant le match qui jouera : c'est l'objet de la partie 3).
  Statistiques : minutes, points, rebonds, passes, tirs à 3 réussis, interceptions, contres, pertes de balle, tirs
    réussis, tirs tentés, tirs à 3 tentés, lancers réussis, lancers tentés, rebonds offensifs, rebonds défensifs, fautes.
  Témoin : la moyenne du joueur sur la saison en cours avant le match ; sans match cette saison, sa moyenne de la
    saison précédente ; un joueur sans l'une ni l'autre n'est pas jugé.
  Candidat : minutes attendues (moyenne avec oubli de ses minutes, éventuellement mêlée à sa moyenne de saison) ×
    production par minute (sommes avec oubli, rappelées vers la moyenne de la ligue) × contexte du match donné par le
    modèle d'équipe de la partie 1 (au choix de la validation, stat par stat : rien, le rythme attendu, ou le rythme et
    l'efficacité attendue de son équipe). Réglages choisis stat par stat sur la validation (erreur absolue moyenne).
  RETENU, stat par stat, si sur la période jugée : ≥ 1 000 cas, gain = (EAM témoin − EAM candidat) / EAM témoin ≥ 2 %
    ET gain > 3 erreurs types.
  Fourchettes (à la 787) : centre + quantiles des écarts (réel − centre) par décile du centre, 10-90 % (« 8 fois sur
    10 ») et 25-75 % (« 1 fois sur 2 »), apprises sur 2016-17 → 2019-20, calculées pour les deux centres (témoin et
    candidat : le verdict ci-dessus dit lequel serait affiché). Bonne si la couverture jugée est dans 75-85 % et
    45-55 % ; les deux sont jugées séparément.
  Tables « au moins N » (à la 758/764, loi empirique) : 20 tranches du centre ; par tranche la part observée des
    valeurs réelles ≥ n ; en direct, interpolation selon le centre. Questions jugées : N = centre arrondi + k,
    k de −3 à +3 (−6 à +6 pour les minutes et les points), N ≥ 1. CALIBRÉE si, dans chaque tranche de 10 % d'au moins
    200 questions, |% annoncé moyen − fréquence réelle| ≤ 3 points.

3. ABSENCES — les rapports officiels n'existent dans la collecte que depuis 2021-22 : période adaptée, écrite avant :
  APPRENDRE sur 2021-22 → 2022-23, JUGER UNE FOIS sur 2023-24 → 2025-26. Le rapport retenu est celui de fin
  d'après-midi (heure de New York) ; seuls comptent les matchs qui COMMENCENT APRÈS l'heure du rapport, et les équipes
  qui l'ont transmis. Le lecteur du paquet 778 ne lit pas les textes « un mot par ligne » (à partir de mai 2023) :
  l'étude relit le texte brut conservé avec son propre lecteur, sans toucher à la collecte.
  a) Qui ne joue pas ? Par statut (Out, Doubtful, Questionable, Probable, Available) : part des joueurs annoncés qui
     n'ont pas joué, apprise puis comparée sur la période jugée (fiable si l'écart est ≤ 3 points, statut par statut,
     pour au moins 200 annonces). Repère : les joueurs de la rotation non cités dans le rapport.
  b) Équipes : « minutes perdues » d'une équipe = somme, sur ses joueurs annoncés Out, de leurs minutes moyennes sur
     les 10 derniers matchs de l'équipe (0 quand ils n'ont pas joué : un absent de longue date pèse donc 0, il est
     déjà dans les notes). Candidat = % du modèle par possessions corrigé par une pente (apprise sur 2021-22 → 2022-23)
     × (minutes perdues extérieur − domicile). RETENU si ≥ 1 000 matchs jugés et gain de log loss > 3 erreurs types
     sur le modèle par possessions sans correction. Information : la même chose en pondérant tous les statuts par
     leur part apprise de « ne joue pas ».
  c) Coéquipiers : minutes attendues × (1 + c × minutes perdues / (240 − minutes perdues)), c appris sur
     2021-22 → 2022-23. RETENU si ≥ 1 000 cas, gain d'EAM ≥ 2 % ET > 3 erreurs types sur les minutes du candidat
     sans correction (l'EAM des seuls matchs avec au moins 20 minutes perdues est donnée en information).

JOURNAL (ajouté après coup, sans rien recalculer ni régler de nouveau)
  - Avant le jugement : deux passages « --sans-jugement » (validation interne seule). Le premier choisissait des
    valeurs au bord des grilles ; les grilles ont été élargies une fois, puis figées. Le lecteur des rapports a été
    contrôlé sur le nombre de lignes lues (identique au lecteur 778 là où celui-ci lit) et sur les noms non reconnus.
  - Le jugement a ensuite été lancé une seule fois ; rien n'a été modifié depuis dans les calculs (seul un nom de
    variable a changé). Relancer le script redonne les mêmes chiffres : ce n'est pas un second jugement.

Usage : python basket/nba/etude_nba.py [--sans-jugement] [dossier brut] [dossier blessures] [sortie json]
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
import unicodedata

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
BRUT = os.path.join(ICI, 'brut')
BLESSURES = os.path.join(ICI, 'blessures')
SORTIE = os.path.join(ICI, 'etude_nba.json')
PAQUET = 795

FRANCHISES = ('ATL', 'BKN', 'BOS', 'CHA', 'CHI', 'CLE', 'DAL', 'DEN', 'DET', 'GS', 'HOU', 'IND', 'LAC', 'LAL', 'MEM',
              'MIA', 'MIL', 'MIN', 'NO', 'NY', 'OKC', 'ORL', 'PHI', 'PHX', 'POR', 'SA', 'SAC', 'TOR', 'UTAH', 'WSH')
NOMS_EQUIPES = {'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA',
                'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN',
                'Detroit Pistons': 'DET', 'Golden State Warriors': 'GS', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
                'LA Clippers': 'LAC', 'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM',
                'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NO',
                'New York Knicks': 'NY', 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI',
                'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SA',
                'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTAH', 'Washington Wizards': 'WSH'}
STATUTS = ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available')

# découpage (année de DÉBUT de saison)
AMORCAGE = 2015
APPRENTISSAGE = (2016, 2017, 2018, 2019)
AVANT_VALIDATION = (2016, 2017)
VALIDATION = (2018, 2019)
A_PART = (2020,)
JUGEMENT = (2021, 2022, 2023, 2024, 2025)
EN_COURS = 2026
ABS_APPRENTISSAGE = (2021, 2022)
ABS_JUGEMENT = (2023, 2024, 2025)
MIN_CAS = 1000
SEUIL_Z = 3.0
BULLE_DEPUIS = '2020-07-30'

# feuille ESPN : [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]
STATS = (('minutes', 3), ('points', 4), ('rebonds', 13), ('passes', 14), ('t3_reussis', 7), ('interceptions', 15),
         ('contres', 16), ('pertes', 17), ('tirs_reussis', 5), ('tirs_tentes', 6), ('t3_tentes', 8), ('lf_reussis', 9),
         ('lf_tentes', 10), ('rebonds_off', 11), ('rebonds_def', 12), ('fautes', 18))
NOMS_STATS = tuple(n for n, _ in STATS)
COL_STATS = [c for _, c in STATS]
S = len(STATS)
LARGES = ('minutes', 'points')                       # questions « au moins N » de −6 à +6

# grilles (toutes parcourues sur la validation interne seulement ; élargies une fois, AVANT tout jugement, parce que
# le premier passage de validation choisissait des valeurs au bord : ke, kt, K de l'Elo à l'écart, poids de la ligue,
# demi-vies)
GRILLE_ELO = {'K': (4, 6, 8, 12, 16, 20, 24, 28), 'H': (40, 60, 80, 100, 120), 'r': (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)}
GRILLE_POSS = {'ke': (0.015, 0.02, 0.025, 0.03, 0.04, 0.05, 0.06, 0.08), 'r': (0.5, 0.65, 0.8, 0.9),
               'terrain': (('fixe', 2.0), ('fixe', 2.5), ('fixe', 3.0), ('fixe', 3.5), ('suivi', 0.002), ('suivi', 0.005),
                           ('suivi', 0.01)),
               'kt': (0.02, 0.03, 0.05, 0.10, 0.15)}
DEMI_VIES_TAUX = (15, 30, 60, 120)                        # matchs joués
POIDS_LIGUE = (0, 30, 100, 300)                             # minutes de « moyenne de la ligue » ajoutées
DEMI_VIES_MIN = (2, 4, 8, 16)
MELANGES_MIN = (1.0, 0.75, 0.5, 0.25)                      # part de la moyenne avec oubli (le reste : moyenne de saison)
CONTEXTES = ('rien', 'rythme', 'rythme_efficacite')


# ================================================================================================ outils
def sig(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, dtype=float)))


def log_loss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def gain_z(d):
    """Différences match par match → (moyenne, erreur type, z)."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n < 2:
        return 0.0, 0.0, 0.0
    m, e = float(d.mean()), float(d.std(ddof=1) / math.sqrt(n))
    return m, e, (m / e if e > 0 else 0.0)


def gain_grappes(d, grappe):
    """Gain moyen PAR CAS et son erreur type quand les cas vont par grappes (les joueurs d'un match)."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n < 2:
        return 0.0, 0.0, 0.0
    _, inv, nb = np.unique(grappe, return_inverse=True, return_counts=True)
    som = np.bincount(inv, weights=d)
    m = d.sum() / n
    G = len(som)
    if G < 2:
        return float(m), 0.0, 0.0
    e = math.sqrt(G / (G - 1) * float(((som - nb * m) ** 2).sum())) / n
    return float(m), float(e), (float(m / e) if e > 0 else 0.0)


def calibration(p, y, pas=0.1, mini=200, tol=0.03):
    """Tranches de 10 % du % annoncé → (tranches, calibré ?, pire écart parmi les tranches assez fournies)."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    k = np.minimum((p / pas).astype(int), int(round(1 / pas)) - 1)
    out, pire, ok = [], 0.0, True
    for b in range(int(round(1 / pas))):
        s = k == b
        n = int(s.sum())
        if not n:
            continue
        a, f = float(p[s].mean()), float(y[s].mean())
        out.append({'tranche': f'{int(b * pas * 100)}-{int((b + 1) * pas * 100)} %', 'n': n, 'annonce': round(100 * a, 1),
                    'reel': round(100 * f, 1)})
        if n >= mini:
            pire = max(pire, abs(a - f))
            ok = ok and abs(a - f) <= tol
    return out, bool(ok), round(100 * pire, 1)


def pente_logistique(x, y, iters=30):
    """c tel que sigmoïde(c·x) colle à y (Newton à une dimension)."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    c = 0.1
    for _ in range(iters):
        p = sig(c * x)
        g = float(((y - p) * x).sum())
        h = float((p * (1 - p) * x * x).sum())
        if h <= 0:
            break
        c += g / h
    return float(c)


def pente_decalage(base, x, y, iters=30):
    """b tel que sigmoïde(logit(base) + b·x) colle à y."""
    base = np.clip(np.asarray(base, dtype=float), 1e-6, 1 - 1e-6)
    lo = np.log(base / (1 - base))
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    b = 0.0
    for _ in range(iters):
        p = sig(lo + b * x)
        g = float(((y - p) * x).sum())
        h = float((p * (1 - p) * x * x).sum())
        if h <= 0:
            break
        b += g / h
    return float(b)


def cle_nom(nom):
    """Nom de joueur → clé de rapprochement (sans accents, ponctuation, ni Jr./III)."""
    x = unicodedata.normalize('NFKD', str(nom)).encode('ascii', 'ignore').decode().lower()
    x = re.sub(r"[^a-z ]", '', x.replace('-', ' '))
    mots = [m for m in x.split() if m not in ('jr', 'sr', 'ii', 'iii', 'iv', 'v')]
    return ' '.join(mots)


def new_york(date_utc):
    """« 2025-12-05T00:30Z » → datetime à New York (heure d'été gérée par zoneinfo, sinon par la règle américaine)."""
    t = dt.datetime.fromisoformat(str(date_utc).replace('Z', '+00:00'))
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo('America/New_York'))
    except Exception:  # noqa: BLE001 — pas de base de fuseaux : 2e dimanche de mars → 1er dimanche de novembre
        u = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
        mars = dt.datetime(u.year, 3, 8, 7)
        mars += dt.timedelta(days=(6 - mars.weekday()) % 7)
        nov = dt.datetime(u.year, 11, 1, 6)
        nov += dt.timedelta(days=(6 - nov.weekday()) % 7)
        return u - dt.timedelta(hours=4 if mars <= u < nov else 5)


# ================================================================================================ données
def lire_saison(dossier, saison):
    with gzip.open(os.path.join(dossier, f'NBA{saison}.json.gz'), 'rt', encoding='utf-8') as f:
        return json.load(f)


def preparer_match(mid, m, saison):
    """Match brut → match prêt (ou None s'il n'oppose pas deux franchises). Voir la règle pour « exploitable »."""
    dom, ext = m.get('dom'), m.get('ext')
    if dom not in FRANCHISES or ext not in FRANCHISES:
        return None
    ny = new_york(m['date'])
    r = {'id': str(mid), 'saison': saison, 'date': m['date'], 'jour': ny.date().isoformat(),
         'heure_ny': ny.hour * 60 + ny.minute, 'type': m.get('type') or 'reguliere', 'dom': dom, 'ext': ext,
         'pd': int(m['pd']), 'pe': int(m['pe'])}
    r['bulle'] = bool(saison == 2019 and r['jour'] >= BULLE_DEPUIS)
    if m.get('quarts'):
        r['quarts'] = m['quarts']                 # 891 : le score de chaque quart-temps, pour la carte du match fini
    ok, eq, mins = True, [], []
    for code, score in ((dom, r['pd']), (ext, r['pe'])):
        J = (m.get('joueurs') or {}).get(code) or []
        mn = sum(j[3] for j in J)
        pts = sum(j[4] for j in J)
        if mn < 200 or abs(pts - score) > 3:
            ok = False
        fga, fta, oreb, to = (sum(j[c] for j in J) for c in (6, 10, 11, 17))
        eq.append(fga - oreb + to + 0.44 * fta)
        mins.append(mn)
    r['exploitable'] = ok
    if ok:
        r['minutes_equipe'] = (mins[0] + mins[1]) / 2.0
        r['prol'] = max(0, int(round((r['minutes_equipe'] - 240) / 25.0)))
        r['poss'] = (eq[0] + eq[1]) / 2.0
        r['rythme'] = r['poss'] * 240.0 / max(r['minutes_equipe'], 235.0)
        r['joueurs'] = {code: [j for j in ((m.get('joueurs') or {}).get(code) or []) if j[3] > 0] for code in (dom, ext)}
    return r


def charger(dossier=BRUT, saisons=None):
    """Tous les matchs entre franchises, du plus ancien au plus récent, et le bilan de qualité par saison."""
    saisons = saisons or sorted(int(os.path.basename(f)[3:7]) for f in glob.glob(os.path.join(dossier, 'NBA????.json.gz')))
    M, qualite = [], {}
    for s in saisons:
        doc = lire_saison(dossier, s)
        q = collections.Counter()
        for mid, m in doc['matchs'].items():
            q['matchs_collectes'] += 1
            r = preparer_match(mid, m, s)
            if r is None:
                q['hors_franchises'] += 1
                continue
            if r['pd'] == r['pe'] or min(r['pd'], r['pe']) < 50:
                q['score_impossible'] += 1
                continue
            q['gardes'] += 1
            q[r['type']] += 1
            q['bulle'] += r['bulle']
            if not r['exploitable']:
                q['feuille_inexploitable'] += 1
                J = m.get('joueurs') or {}
                if any(sum(j[3] for j in J.get(c) or []) == 0 for c in (r['dom'], r['ext'])):
                    q['dont_lignes_a_zero'] += 1
            else:
                q['prolongations'] += r['prol'] > 0
                if any(sum(j[4] for j in (m['joueurs'].get(c) or [])) != sc for c, sc in ((r['dom'], r['pd']), (r['ext'], r['pe']))):
                    q['points_joueurs_a_1_3_du_score'] += 1
            if m.get('prol'):
                q['champ_prol_renseigne'] += 1
            M.append(r)
        jours = sorted(r['jour'] for r in M if r['saison'] == s)
        q = dict(q)
        q['premier_jour'], q['dernier_jour'] = (jours[0], jours[-1]) if jours else ('', '')
        qualite[str(s)] = q
    M.sort(key=lambda r: (r['date'], r['id']))
    veille = {}
    for r in M:                                               # repos : match la veille (jour de New York)
        j = dt.date.fromisoformat(r['jour'])
        for camp, code in (('veille_dom', r['dom']), ('veille_ext', r['ext'])):
            r[camp] = int(veille.get(code) == j - dt.timedelta(days=1))
            veille[code] = j
    return M, qualite


# ================================================================================================ 1. équipes
def elo(M, K, H, r, a_l_ecart=False):
    """Elo simple → P(domicile) et différence de notes (terrain compris) avant chaque match."""
    R, saison = {}, None
    p, dif = np.zeros(len(M)), np.zeros(len(M))
    for i, m in enumerate(M):
        if m['saison'] != saison:
            saison = m['saison']
            for k in R:
                R[k] = 1500 + r * (R[k] - 1500)
        a, b = R.get(m['dom'], 1500.0), R.get(m['ext'], 1500.0)
        d = a - b + (0 if m['bulle'] else H)
        pi = 1.0 / (1.0 + 10 ** (-d / 400.0))
        p[i], dif[i] = pi, d
        y = 1.0 if m['pd'] > m['pe'] else 0.0
        k = K
        if a_l_ecart:
            dg = d if y else -d
            k = K * math.log(abs(m['pd'] - m['pe']) + 1) * 2.2 / (0.001 * dg + 2.2)
        R[m['dom']], R[m['ext']] = a + k * (y - pi), b - k * (y - pi)
    return p, dif


def possessions(M, ke, kt, r, terrain, kl=0.01, depart=(108.0, 97.0)):
    """Modèle par possessions → pour chaque match, AVANT le match : rythme attendu, efficacité attendue de chaque
    équipe (points pour 100 possessions, terrain compris), efficacité habituelle de chaque attaque, niveau de la ligue."""
    mode, val = terrain
    HA = val if mode == 'fixe' else 3.0
    Le, Lp = depart
    O, D, T = collections.defaultdict(float), collections.defaultdict(float), collections.defaultdict(float)
    n = len(M)
    out = {k: np.zeros(n) for k in ('rythme', 'eff_dom', 'eff_ext', 'hab_dom', 'hab_ext', 'ligue', 'terrain')}
    saison = None
    for i, m in enumerate(M):
        if m['saison'] != saison:
            saison = m['saison']
            for dico in (O, D, T):
                for k in dico:
                    dico[k] *= r
        h, a = m['dom'], m['ext']
        ha = 0.0 if m['bulle'] else HA
        ry = Lp + T[h] + T[a]
        eh = Le + O[h] + D[a] + ha / 2
        ea = Le + O[a] + D[h] - ha / 2
        out['rythme'][i], out['eff_dom'][i], out['eff_ext'][i] = ry, eh, ea
        out['hab_dom'][i], out['hab_ext'][i], out['ligue'][i], out['terrain'][i] = Le + O[h], Le + O[a], Le, ha
        if m['exploitable']:
            poss = m['poss']
            et = m['rythme'] - ry
            T[h] += kt * et
            T[a] += kt * et
            Lp += kl * et
        else:
            poss = ry                                           # feuille vide : le score seul, au rythme attendu
        rh, ra = 100.0 * m['pd'] / poss - eh, 100.0 * m['pe'] / poss - ea
        O[h] += ke * rh
        D[a] += ke * rh
        O[a] += ke * ra
        D[h] += ke * ra
        Le += kl * (rh + ra) / 2
        if mode == 'suivi' and not m['bulle']:
            HA += val * (rh - ra) / 2
    return out


def ecart_attendu(P, repos=None, M=None):
    mu = P['rythme'] * (P['eff_dom'] - P['eff_ext']) / 100.0
    if repos is not None:
        mu = mu + repos[0] * np.array([m['veille_dom'] for m in M]) + repos[1] * np.array([m['veille_ext'] for m in M])
    return mu


def total_temoin(M, fenetre=300):
    """Total attendu des témoins : moyenne des totaux des deux équipes cette saison ; à défaut la ligue récente."""
    out = np.zeros(len(M))
    som, nb, saison = collections.defaultdict(float), collections.defaultdict(int), None
    recents = collections.deque(maxlen=fenetre)
    for i, m in enumerate(M):
        if m['saison'] != saison:
            saison = m['saison']
            som.clear()
            nb.clear()
        ligue = sum(recents) / len(recents) if recents else 205.0
        v = [(som[c] / nb[c]) if nb[c] else ligue for c in (m['dom'], m['ext'])]
        out[i] = (v[0] + v[1]) / 2
        t = m['pd'] + m['pe']
        for c in (m['dom'], m['ext']):
            som[c] += t
            nb[c] += 1
        recents.append(t)
    return out


def masque(M, saisons):
    return np.array([m['saison'] in saisons for m in M])


def regler_elo(M, y, a_l_ecart=False):
    val = masque(M, VALIDATION)
    meilleur = None
    for K in GRILLE_ELO['K']:
        for H in GRILLE_ELO['H']:
            for r in GRILLE_ELO['r']:
                p, _ = elo(M, K, H, r, a_l_ecart)
                ll = float(log_loss(p[val], y[val]).mean())
                if meilleur is None or ll < meilleur[0]:
                    meilleur = (ll, {'K': K, 'H': H, 'r': r})
    return meilleur[1], round(meilleur[0], 5)


def regler_possessions(M, y):
    """Réglages du candidat sur la validation interne (pente apprise sur 2016-17 → 2017-18)."""
    val, avant = masque(M, VALIDATION), masque(M, AVANT_VALIDATION)
    ecart = np.array([m['pd'] - m['pe'] for m in M], dtype=float)
    total = np.array([m['pd'] + m['pe'] for m in M], dtype=float)
    meilleur = None
    for ke in GRILLE_POSS['ke']:
        for r in GRILLE_POSS['r']:
            for terrain in GRILLE_POSS['terrain']:
                P = possessions(M, ke, 0.10, r, terrain)
                mu = ecart_attendu(P)
                c = pente_logistique(mu[avant], y[avant])
                ll = float(log_loss(sig(c * mu[val]), y[val]).mean())
                if meilleur is None or ll < meilleur[0]:
                    meilleur = (ll, {'ke': ke, 'r': r, 'terrain': list(terrain)})
    reg = meilleur[1]
    mt = None
    for kt in GRILLE_POSS['kt']:                               # le rythme : jugé sur l'erreur du total
        P = possessions(M, reg['ke'], kt, reg['r'], tuple(reg['terrain']))
        e = float(np.abs(P['rythme'][val] * (P['eff_dom'][val] + P['eff_ext'][val]) / 100.0 - total[val]).mean())
        if mt is None or e < mt[0]:
            mt = (e, kt)
    reg['kt'] = mt[1]
    # repos : appris sur 2016-17 → 2017-18, gardé seulement s'il baisse le log loss de la validation
    P = possessions(M, reg['ke'], reg['kt'], reg['r'], tuple(reg['terrain']))
    mu = ecart_attendu(P)
    c = pente_logistique(mu[avant], y[avant])
    sans = float(log_loss(sig(c * mu[val]), y[val]).mean())
    rep = coefs_repos(M, mu, ecart, avant)
    mu2 = ecart_attendu(P, rep, M)
    c2 = pente_logistique(mu2[avant], y[avant])
    avec = float(log_loss(sig(c2 * mu2[val]), y[val]).mean())
    reg['repos'] = bool(avec < sans)
    return reg, {'log_loss_validation_sans_repos': round(sans, 5), 'log_loss_validation_avec_repos': round(avec, 5),
                 'repos_appris_avant_validation': [round(x, 2) for x in rep]}


def coefs_repos(M, mu, ecart, ou):
    """Effet (en points d'écart) d'un match la veille pour l'équipe à domicile et pour l'équipe à l'extérieur."""
    X = np.array([[m['veille_dom'], m['veille_ext']] for m in M], dtype=float)[ou]
    res = (ecart - mu)[ou]
    X = np.column_stack([X, np.ones(len(X))])
    b = np.linalg.lstsq(X, res, rcond=None)[0]
    return float(b[0]), float(b[1])


def mesures_equipes(p, mu, tot, y, ecart, total):
    cal, ok, pire = calibration(p, y)
    return {'n': int(len(y)), 'log_loss': round(float(log_loss(p, y).mean()), 5),
            'vainqueurs_pct': round(100 * float(((p > 0.5) == (y > 0.5)).mean()), 1),
            'ecart_eam': round(float(np.abs(mu - ecart).mean()), 2), 'ecart_biais': round(float((mu - ecart).mean()), 2),
            'total_eam': round(float(np.abs(tot - total).mean()), 2), 'total_biais': round(float((tot - total).mean()), 2),
            'calibre': ok, 'pire_ecart_tranche_pts': pire, 'calibration': cal}


def etude_equipes(M, juger=True):
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    ecart = np.array([m['pd'] - m['pe'] for m in M], dtype=float)
    total = np.array([m['pd'] + m['pe'] for m in M], dtype=float)
    app, val = masque(M, APPRENTISSAGE), masque(M, VALIDATION)
    sans_bulle = np.array([not m['bulle'] for m in M])
    # témoin 0
    p0 = float(y[app & sans_bulle].mean())
    e0 = float(ecart[app & sans_bulle].mean())
    tt = total_temoin(M)
    # Elo
    reg_elo, ll_elo_val = regler_elo(M, y)
    pe, de = elo(M, **reg_elo)
    A = np.column_stack([de[app], np.ones(int(app.sum()))])
    droite = np.linalg.lstsq(A, ecart[app], rcond=None)[0]
    mue = droite[0] * de + droite[1]
    reg_elo2, ll_elo2_val = regler_elo(M, y, True)
    pe2, de2 = elo(M, a_l_ecart=True, **reg_elo2)
    c_e2 = np.linalg.lstsq(np.column_stack([de2[app], np.ones(int(app.sum()))]), ecart[app], rcond=None)[0]
    # candidat
    reg, info = regler_possessions(M, y)
    P = possessions(M, reg['ke'], reg['kt'], reg['r'], tuple(reg['terrain']))
    mu = ecart_attendu(P)
    rep = None
    if reg['repos']:
        rep = coefs_repos(M, mu, ecart, app)
        mu = ecart_attendu(P, rep, M)
    pente = pente_logistique(mu[app], y[app])
    exp = np.array([m['exploitable'] for m in M])
    f_prol = float(np.mean([m['prol'] > 0 for m, a in zip(M, app) if a and m['exploitable']]))
    tot_reg = P['rythme'] * (P['eff_dom'] + P['eff_ext']) / 100.0
    corr_total = float((total[app & exp] - tot_reg[app & exp]).mean())      # prolongations et biais : appris
    tot = tot_reg + corr_total
    pc = sig(pente * mu)
    reg_c = dict(reg, pente=round(pente, 5), correction_total=round(corr_total, 2),
                 repos_points=[round(x, 2) for x in rep] if rep else None, part_prolongations_apprentissage=round(f_prol, 4))
    res = {'temoin_terrain': {'p_domicile': round(p0, 4), 'ecart': round(e0, 2)},
           'temoin_elo': {'reglages': reg_elo, 'droite_ecart': [round(float(x), 5) for x in droite], 'log_loss_validation': ll_elo_val},
           'info_elo_a_l_ecart': {'reglages': reg_elo2, 'log_loss_validation': ll_elo2_val},
           'candidat': {'reglages': reg_c, **info}}
    pz = np.where(sans_bulle, p0, 0.5)
    ez = np.where(sans_bulle, e0, 0.0)

    def bloc(s):
        b = {'terrain_seul': mesures_equipes(pz[s], ez[s], tt[s], y[s], ecart[s], total[s]),
             'elo': mesures_equipes(pe[s], mue[s], tt[s], y[s], ecart[s], total[s]),
             'elo_a_l_ecart_info': mesures_equipes(pe2[s], c_e2[0] * de2[s] + c_e2[1], tt[s], y[s], ecart[s], total[s]),
             'candidat': mesures_equipes(pc[s], mu[s], tot[s], y[s], ecart[s], total[s])}
        for k in ('terrain_seul', 'elo_a_l_ecart_info'):
            b[k].pop('calibration')
        for nom, ref in (('gain_sur_elo', pe), ('gain_sur_terrain_seul', pz), ('gain_sur_elo_a_l_ecart_info', pe2)):
            g, e, z = gain_z(log_loss(ref[s], y[s]) - log_loss(pc[s], y[s]))
            b[nom] = {'gain': round(g, 5), 'erreur_type': round(e, 5), 'z': round(z, 2)}
        g, e, z = gain_z(np.abs(mue[s] - ecart[s]) - np.abs(mu[s] - ecart[s]))
        b['gain_ecart_eam_sur_elo'] = {'gain': round(g, 3), 'erreur_type': round(e, 3), 'z': round(z, 2)}
        g, e, z = gain_z(np.abs(tt[s] - total[s]) - np.abs(tot[s] - total[s]))
        b['gain_total_eam_sur_temoin'] = {'gain': round(g, 3), 'erreur_type': round(e, 3), 'z': round(z, 2)}
        return b

    res['validation'] = bloc(val)
    if juger:
        jg = masque(M, JUGEMENT)
        res['juge'] = bloc(jg)
        typ = np.array([m['type'] for m in M])
        res['juge_par_type_info'] = {}
        for nom, s in (('saison_reguliere', jg & (typ == 'reguliere')), ('play_in_et_finales', jg & (typ != 'reguliere'))):
            b = bloc(s)
            res['juge_par_type_info'][nom] = {k: ({kk: vv for kk, vv in v.items() if kk != 'calibration'} if isinstance(v, dict) else v)
                                              for k, v in b.items()}
        res['juge_par_saison_info'] = {}
        for sa in JUGEMENT:
            s = masque(M, (sa,))
            g, e, z = gain_z(log_loss(pe[s], y[s]) - log_loss(pc[s], y[s]))
            res['juge_par_saison_info'][str(sa)] = {'n': int(s.sum()), 'log_loss_elo': round(float(log_loss(pe[s], y[s]).mean()), 4),
                                                    'log_loss_candidat': round(float(log_loss(pc[s], y[s]).mean()), 4),
                                                    'gain': round(g, 4), 'z': round(z, 2)}
        b = bloc(masque(M, A_PART))
        res['a_part_2020_21_info'] = {k: ({kk: vv for kk, vv in v.items() if kk != 'calibration'} if isinstance(v, dict) else v)
                                      for k, v in b.items()}
        j = res['juge']
        res['verdict'] = {'n': j['candidat']['n'], 'gain_log_loss_sur_elo': j['gain_sur_elo']['gain'], 'z': j['gain_sur_elo']['z'],
                          'calibre': j['candidat']['calibre'],
                          'retenu': bool(j['candidat']['n'] >= MIN_CAS and j['gain_sur_elo']['z'] > SEUIL_Z and j['candidat']['calibre'])}
    return res, {'P': P, 'p': pc, 'mu': mu, 'total': tot, 'p_elo': pe, 'y': y}


# ================================================================================================ 2. joueurs
def passe_joueurs(M, P):
    """Une passe chronologique sur les feuilles exploitables. Pour chaque joueur qui joue et qui a un passé : le témoin,
    et de quoi calculer le candidat sous tous les réglages (sommes avec oubli AVANT le match)."""
    H, Hm = len(DEMI_VIES_TAUX), len(DEMI_VIES_MIN)
    dec = np.array([0.5 ** (1.0 / h) for h in DEMI_VIES_TAUX])
    decm = np.array([0.5 ** (1.0 / h) for h in DEMI_VIES_MIN])
    N = sum(len(J) for m in M if m['exploitable'] for J in m['joueurs'].values())
    C = {'match': np.zeros(N, dtype=np.int32), 'camp': np.zeros(N, dtype=np.int8), 'y': np.zeros((N, S), dtype=np.float32),
         'temoin': np.zeros((N, S), dtype=np.float32), 'num': np.zeros((N, H, S), dtype=np.float32),
         'den': np.zeros((N, H, 3), dtype=np.float32), 'minutes': np.zeros((N, Hm), dtype=np.float32),
         'ctx': np.ones((N, 3), dtype=np.float32), 'ligue': np.zeros((N, 3, S), dtype=np.float32),
         'deja': np.zeros(N, dtype=np.int16)}
    noms, pids = [], []
    E = {}
    Lnum, Lden = np.zeros(S), np.zeros(3)
    n = 0
    for i, m in enumerate(M):
        if not m['exploitable']:
            continue
        ry_att, ry = P['rythme'][i] / 100.0, m['rythme'] / 100.0
        lig = P['ligue'][i]
        prior = (Lnum[None, :] / Lden[:, None]) if Lden[0] > 0 else None
        maj = []
        for camp, code, score in ((0, m['dom'], m['pd']), (1, m['ext'], m['pe'])):
            eff_att = (P['eff_dom'][i] if camp == 0 else P['eff_ext'][i]) / lig
            eff = (100.0 * score / m['poss']) / lig
            fac_att = (1.0, ry_att, ry_att * eff_att)
            fac = np.array((1.0, ry, ry * eff))
            for j in m['joueurs'][code]:
                x = np.array([j[c] for c in COL_STATS], dtype=float)
                e = E.get(j[0])
                if e is not None and e['saison'] != m['saison']:
                    e['prec'] = e['som'] / e['n'] if (e['n'] and e['saison'] == m['saison'] - 1) else None
                    e['saison'], e['n'], e['som'] = m['saison'], 0, np.zeros(S)
                if e is not None and (e['n'] or e['prec'] is not None) and prior is not None:
                    C['match'][n], C['camp'][n], C['y'][n] = i, camp, x
                    C['temoin'][n] = e['som'] / e['n'] if e['n'] else e['prec']
                    C['num'][n], C['den'][n] = e['num'], e['den']
                    C['minutes'][n] = e['mn'] / e['mw']
                    C['ctx'][n], C['ligue'][n], C['deja'][n] = fac_att, prior, e['n']
                    noms.append(j[1])
                    pids.append(j[0])
                    n += 1
                maj.append((j[0], x, fac))
                Lnum += x
                Lden += x[0] * fac
        for pid, x, fac in maj:                                  # mises à jour APRÈS toutes les prévisions du match
            e = E.get(pid)
            if e is None:
                e = E[pid] = {'saison': m['saison'], 'n': 0, 'som': np.zeros(S), 'prec': None, 'num': np.zeros((H, S)),
                              'den': np.zeros((H, 3)), 'mn': np.zeros(Hm), 'mw': np.zeros(Hm)}
            e['n'] += 1
            e['som'] = e['som'] + x
            e['num'] = e['num'] * dec[:, None] + x[None, :]
            e['den'] = e['den'] * dec[:, None] + (x[0] * fac)[None, :]
            e['mn'] = e['mn'] * decm + x[0]
            e['mw'] = e['mw'] * decm + 1.0
        Lnum *= 0.999
        Lden *= 0.999
    for k in C:
        C[k] = C[k][:n]
    C['nom'], C['pid'] = noms, pids
    C['saison'] = np.array([M[i]['saison'] for i in C['match']], dtype=np.int16)
    return C


def minutes_candidat(C, h, w):
    return w * C['minutes'][:, h].astype(float) + (1 - w) * C['temoin'][:, 0].astype(float)


def stat_candidat(C, s, h, m0, t, minutes):
    taux = (C['num'][:, h, s].astype(float) + m0 * C['ligue'][:, t, s]) / np.maximum(C['den'][:, h, t].astype(float) + m0, 1e-6)
    return taux * minutes * C['ctx'][:, t]


def regler_joueurs(C):
    """Réglages stat par stat, sur la validation interne seulement (erreur absolue moyenne)."""
    val = np.isin(C['saison'], VALIDATION)
    y = C['y'].astype(float)
    reg = {}
    m = None
    for h in range(len(DEMI_VIES_MIN)):
        for w in MELANGES_MIN:
            e = float(np.abs(minutes_candidat(C, h, w)[val] - y[val, 0]).mean())
            if m is None or e < m[0]:
                m = (e, h, w)
    reg['minutes'] = {'demi_vie': DEMI_VIES_MIN[m[1]], 'melange': m[2]}
    mins = minutes_candidat(C, m[1], m[2])
    for s in range(1, S):
        b = None
        for h in range(len(DEMI_VIES_TAUX)):
            for m0 in POIDS_LIGUE:
                for t in range(3):
                    e = float(np.abs(stat_candidat(C, s, h, m0, t, mins)[val] - y[val, s]).mean())
                    if b is None or e < b[0]:
                        b = (e, h, m0, t)
        reg[NOMS_STATS[s]] = {'demi_vie': DEMI_VIES_TAUX[b[1]], 'poids_ligue': b[2], 'contexte': CONTEXTES[b[3]]}
    return reg


def previsions_joueurs(C, reg):
    """Matrice des valeurs attendues du candidat (une colonne par statistique) avec les réglages figés."""
    out = np.zeros((len(C['match']), S))
    r = reg['minutes']
    out[:, 0] = minutes_candidat(C, DEMI_VIES_MIN.index(r['demi_vie']), r['melange'])
    for s in range(1, S):
        r = reg[NOMS_STATS[s]]
        out[:, s] = stat_candidat(C, s, DEMI_VIES_TAUX.index(r['demi_vie']), r['poids_ligue'], CONTEXTES.index(r['contexte']), out[:, 0])
    return out


def apprendre_fourchettes(centre, y):
    """Quantiles 10/25/75/90 des écarts (réel − centre) par décile du centre."""
    bornes = np.quantile(centre, np.linspace(0.1, 0.9, 9))
    k = np.searchsorted(bornes, centre, side='right')
    q = np.zeros((10, 4))
    for d in range(10):
        e = (y - centre)[k == d]
        q[d] = np.quantile(e, (0.10, 0.25, 0.75, 0.90)) if len(e) else 0.0
    return {'bornes': [round(float(b), 3) for b in bornes], 'quantiles': [[round(float(v), 2) for v in l] for l in q]}


def couverture(F, centre, y):
    k = np.searchsorted(np.array(F['bornes']), centre, side='right')
    q = np.array(F['quantiles'])[k]
    e = y - centre
    d80 = (e >= q[:, 0]) & (e <= q[:, 3])
    d50 = (e >= q[:, 1]) & (e <= q[:, 2])
    par = [[round(100 * float(d80[k == d].mean()), 1), round(100 * float(d50[k == d].mean()), 1)] for d in range(10) if (k == d).any()]
    c80, c50 = 100 * float(d80.mean()), 100 * float(d50.mean())
    return {'n': int(len(y)), 'couverture_80': round(c80, 1), 'couverture_50': round(c50, 1), 'bonne_80': bool(75 <= c80 <= 85),
            'bonne_50': bool(45 <= c50 <= 55), 'deciles_80_dans_75_85': int(sum(75 <= a <= 85 for a, _ in par)),
            'deciles_50_dans_45_55': int(sum(45 <= b <= 55 for _, b in par)), 'largeur_80_moyenne': round(float((q[:, 3] - q[:, 0]).mean()), 2),
            'largeur_50_moyenne': round(float((q[:, 2] - q[:, 1]).mean()), 2)}


def apprendre_table(centre, y, tranches=20):
    """Loi empirique : par tranche du centre, la part des valeurs réelles ≥ n (n = 1, 2, …)."""
    ordre = np.argsort(centre, kind='stable')
    nmax = int(min(80, max(1, np.quantile(y, 0.999))))
    moy, parts = [], []
    for bloc in np.array_split(ordre, tranches):
        if not len(bloc):
            continue
        c = float(centre[bloc].mean())
        p = [float((y[bloc] >= n).mean()) for n in range(1, nmax + 1)]
        if moy and c <= moy[-1] + 1e-9:
            continue
        moy.append(c)
        parts.append(p)
    return {'centres': [round(c, 3) for c in moy], 'au_moins': [[round(v, 4) for v in p] for p in parts]}


def proba_au_moins(T, centre, N):
    """P(réel ≥ N) pour des vecteurs centre / N : interpolation linéaire selon le centre entre tranches voisines."""
    c = np.array(T['centres'])
    A = np.array(T['au_moins'])
    N = np.asarray(N, dtype=int)
    centre = np.asarray(centre, dtype=float)
    j = np.clip(np.searchsorted(c, centre) - 1, 0, max(len(c) - 2, 0))
    j2 = np.minimum(j + 1, len(c) - 1)
    w = np.clip((centre - c[j]) / np.maximum(c[j2] - c[j], 1e-9), 0, 1)
    col = np.clip(N - 1, 0, A.shape[1] - 1)
    p = (1 - w) * A[j, col] + w * A[j2, col]
    p = np.where(N > A.shape[1], 0.0, p)
    return np.where(N <= 0, 1.0, p)


def juger_table(T, centre, y, large):
    k = 6 if large else 3
    ps, ys = [], []
    base = np.round(centre).astype(int)
    for d in range(-k, k + 1):
        N = base + d
        ok = N >= 1
        ps.append(proba_au_moins(T, centre[ok], N[ok]))
        ys.append((y[ok] >= N[ok]).astype(float))
    p, yy = np.concatenate(ps), np.concatenate(ys)
    cal, ok, pire = calibration(p, yy)
    return {'questions': int(len(p)), 'calibree': ok, 'pire_ecart_tranche_pts': pire, 'calibration': cal}


def etude_joueurs(M, C, juger=True):
    y = C['y'].astype(float)
    reg = regler_joueurs(C)
    cand = previsions_joueurs(C, reg)
    tem = C['temoin'].astype(float)
    app, val = np.isin(C['saison'], APPRENTISSAGE), np.isin(C['saison'], VALIDATION)
    res = {'reglages': reg, 'cas': {'apprentissage': int(app.sum()), 'validation': int(val.sum())}, 'stats': {}}

    def gain(s, ou):
        et, ec = np.abs(tem[ou, s] - y[ou, s]), np.abs(cand[ou, s] - y[ou, s])
        g, e, z = gain_grappes(et - ec, C['match'][ou])
        mt = float(et.mean())
        return {'n': int(ou.sum()), 'eam_temoin': round(mt, 3), 'eam_candidat': round(float(ec.mean()), 3),
                'gain_pct': round(100 * g / mt, 2), 'z': round(z, 1), 'biais_candidat': round(float((cand[ou, s] - y[ou, s]).mean()), 3)}

    jg = np.isin(C['saison'], JUGEMENT)
    ap = np.isin(C['saison'], A_PART)
    typ = np.array([m['type'] != 'reguliere' for m in M])[C['match']]
    for s, nom in enumerate(NOMS_STATS):
        b = {'validation': gain(s, val)}
        F = {'temoin': apprendre_fourchettes(tem[app, s], y[app, s]), 'candidat': apprendre_fourchettes(cand[app, s], y[app, s])}
        T = {'temoin': apprendre_table(tem[app, s], y[app, s]), 'candidat': apprendre_table(cand[app, s], y[app, s])}
        b['fourchettes'], b['tables'] = F, T
        if juger:
            b['juge'] = gain(s, jg)
            b['juge']['retenu'] = bool(b['juge']['n'] >= MIN_CAS and b['juge']['gain_pct'] >= 2.0 and b['juge']['z'] > SEUIL_Z)
            b['juge_finales_info'] = gain(s, jg & typ)
            b['a_part_2020_21_info'] = gain(s, ap)
            b['fourchettes_jugees'] = {'temoin': couverture(F['temoin'], tem[jg, s], y[jg, s]),
                                       'candidat': couverture(F['candidat'], cand[jg, s], y[jg, s])}
            b['tables_jugees'] = {'temoin': juger_table(T['temoin'], tem[jg, s], y[jg, s], nom in LARGES),
                                  'candidat': juger_table(T['candidat'], cand[jg, s], y[jg, s], nom in LARGES)}
            b['centre_a_afficher'] = 'candidat' if b['juge']['retenu'] else 'temoin'
        res['stats'][nom] = b
    if juger:
        res['cas']['juges'] = int(jg.sum())
    return res, cand


# ================================================================================================ 3. absences
MOTS_EQUIPES = {tuple(k.split()): v for k, v in NOMS_EQUIPES.items()}
SUFFIXES = ('jr.,', 'sr.,', 'ii,', 'iii,', 'iv,', 'v,')
RE_DATE = re.compile(r'^\d{2}/\d{2}/\d{4}$')
RE_HEURE = re.compile(r'^\d{2}:\d{2}$')
RE_RENCONTRE = re.compile(r'^[A-Z]{2,4}@[A-Z]{2,4}$')


def lire_rapport(texte, connus=()):
    """Texte brut d'un rapport officiel (une ligne par joueur OU un mot par ligne : on lit mot à mot) →
    {'heure': minutes depuis minuit à New York (ou None), 'lignes': [[jour AAAA-MM-JJ, équipe (code ESPN), nom du
    rapport, clé du joueur, statut, raison]], 'non_transmis': [[jour, équipe]]}. `connus` : clés de noms des feuilles
    ESPN, pour couper juste entre la fin d'une raison et un nom de famille en plusieurs mots."""
    tok = (texte or '').split()
    n = len(tok)
    heure, jour, equipe = None, None, None
    blocs, non = [], []                                         # blocs : (jour, équipe, [mots])
    i = 0
    while i < n:
        t = tok[i]
        if t == 'Injury' and i + 4 < n and tok[i + 1] == 'Report:':
            if heure is None and RE_HEURE.match(tok[i + 3]):
                hh, mm = int(tok[i + 3][:2]), int(tok[i + 3][3:])
                heure = (hh % 12 + (12 if tok[i + 4].upper() == 'PM' else 0)) * 60 + mm
            i += 5
            continue
        if t == 'Page' and i + 3 < n and tok[i + 2] == 'of' and tok[i + 1].isdigit():
            i += 4
            continue
        if t == 'Game' and tok[i:i + 11] == ['Game', 'Date', 'Game', 'Time', 'Matchup', 'Team', 'Player', 'Name', 'Current', 'Status', 'Reason']:
            i += 11
            continue
        if RE_DATE.match(t):
            jour, equipe = f'{t[6:]}-{t[:2]}-{t[3:5]}', None
            i += 1
            continue
        if RE_HEURE.match(t) and i + 1 < n and tok[i + 1] == '(ET)':
            equipe = None
            i += 2
            continue
        if RE_RENCONTRE.match(t):
            equipe = None
            i += 1
            continue
        code = None
        for L in (3, 2):
            code = MOTS_EQUIPES.get(tuple(tok[i:i + L]))
            if code:
                i += L
                break
        if code:
            equipe = code
            blocs.append((jour, equipe, []))
            continue
        if t == 'NOT' and tok[i:i + 3] == ['NOT', 'YET', 'SUBMITTED']:
            non.append([jour, equipe])
            i += 3
            continue
        if blocs and equipe:
            blocs[-1][2].append(t)
        i += 1
    lignes = []
    for jr, eq, mots in blocs:
        pos = []                                                # (début du nom, virgule, statut)
        for j, t in enumerate(mots):
            if t not in STATUTS:
                continue
            v = next((c for c in (j - 2, j - 3, j - 1) if c >= 0 and mots[c].endswith(',') and len(mots[c]) > 1), None)
            if v is None or v == j - 1:
                continue
            d = v
            if mots[v].lower() in SUFFIXES and v > 0:
                d = v - 1
            prenom = ' '.join(mots[v + 1:j])
            limite = pos[-1][2] + 1 if pos else 0
            if not pos:
                d = 0 if v <= 3 else d                          # première ligne du bloc : tout ce qui précède est le nom
            elif d - 1 >= limite and cle_nom(prenom + ' ' + ' '.join(mots[d - 1:v + 1])) in connus \
                    and cle_nom(prenom + ' ' + ' '.join(mots[d:v + 1])) not in connus:
                d -= 1
            pos.append((d, v, j))
        for k, (d, v, j) in enumerate(pos):
            fin = pos[k + 1][0] if k + 1 < len(pos) else len(mots)
            famille = ' '.join(mots[d:v + 1]).rstrip(',')
            nom = f"{' '.join(mots[v + 1:j])} {famille}".strip()
            lignes.append([jr, eq, nom, cle_nom(nom), mots[j], ' '.join(mots[j + 1:fin])])
    return {'heure': heure, 'lignes': lignes, 'non_transmis': non}


def charger_rapports(dossier, M):
    """{jour: rapport lu} pour les jours de match, à partir du texte brut conservé par la collecte (paquet 778)."""
    connus = set()
    for m in M:
        if m['exploitable'] and m['saison'] >= 2021:
            for J in m['joueurs'].values():
                connus.update(cle_nom(j[1]) for j in J)
    R, bilan = {}, {}
    for f in sorted(glob.glob(os.path.join(dossier, 'NBA????_blessures.json.gz'))):
        s = os.path.basename(f)[3:7]
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            doc = json.load(h)
        q = collections.Counter()
        for jour, v in (doc.get('jours') or {}).items():
            hst = v.get('historique') or {}
            q['jours'] += 1
            if not hst.get('texte'):
                q['sans_texte'] += 1
                continue
            r = lire_rapport(hst['texte'], connus)
            q['lignes_lecteur_778'] += len(hst.get('lignes') or [])
            q['lignes_relues_795'] += len(r['lignes'])
            if not r['lignes']:
                q['jours_sans_ligne'] += 1
            R[jour] = r
        q['introuvables'] = len(doc.get('introuvables') or [])
        bilan[s] = dict(q)
    return R, bilan


def passe_absences(M, R, C, minutes_cand, p_cand):
    """Pour chaque match depuis 2021-22 dont le rapport précède le coup d'envoi : annonces et issue (a joué ou non),
    minutes perdues par équipe, et repères. Tout est construit avec des matchs antérieurs."""
    recents = collections.defaultdict(lambda: collections.deque(maxlen=10))   # équipe → 10 dernières feuilles {clé: minutes}
    saison_de = {}
    connus = {cle_nom(j[1]) for m in M if m['exploitable'] and m['saison'] >= 2021 for J in m['joueurs'].values() for j in J}

    def resoudre(cle, bassin):
        """Nom du rapport inconnu des feuilles (« Alexandre Sarr » pour « Alex Sarr ») : le seul joueur de l'équipe au
        même nom de famille."""
        if cle in bassin or cle in connus or not cle:
            return cle
        fam = cle.split()[-1]
        c = [k for k in bassin if k.split()[-1:] == [fam]]
        return c[0] if len(c) == 1 else cle
    cas_de = collections.defaultdict(list)
    for k in range(len(C['match'])):
        cas_de[(int(C['match'][k]), int(C['camp'][k]))].append(k)
    annonces, equipes, matchs = [], [], []
    bilan = collections.Counter()
    for i, m in enumerate(M):
        if m['saison'] < 2021 or not m['exploitable']:
            continue
        r = R.get(m['jour'])
        avant = r is not None and r['heure'] is not None and bool(r['lignes']) and m['heure_ny'] >= r['heure']
        bilan['matchs'] += 1
        if r is None or not r['lignes']:
            bilan['sans_rapport_lisible'] += 1
        elif not avant:
            bilan['commence_avant_le_rapport'] += 1
        perdu = {}
        for camp, code in ((0, m['dom']), (1, m['ext'])):
            joue = {cle_nom(j[1]): j[3] for j in m['joueurs'][code]}
            hist = recents[code]
            if saison_de.get(code) != m['saison']:                # nouvelle saison : l'effectif a changé, on repart de zéro
                saison_de[code] = m['saison']
                hist.clear()
            if avant and [m['jour'], code] not in r['non_transmis']:
                moy = collections.defaultdict(float)
                for f in hist:
                    for k, v in f.items():
                        moy[k] += v / len(hist)
                L = [x for x in r['lignes'] if x[0] == m['jour'] and x[1] == code]
                cites = set()
                out, det = 0.0, []
                bassin = set(moy) | set(joue)
                for x in L:
                    cle = resoudre(x[3], bassin)
                    cites.add(cle)
                    gl = x[5].startswith('G League')
                    annonces.append((m['saison'], x[4], int(cle not in joue), int(gl), float(moy.get(cle, 0.0)), i))
                    det.append((x[4], float(moy.get(cle, 0.0))))
                    if x[4] == 'Out':
                        out += moy.get(cle, 0.0)
                rot = [(k, v) for k, v in moy.items() if v >= 10 and k not in cites]
                for k, v in rot:
                    annonces.append((m['saison'], 'non_cite_rotation', int(k not in joue), 0, float(v), i))
                perdu[camp] = (min(out, 200.0), det)
            elif avant:
                bilan['equipes_non_transmises'] += 1
            hist.append(joue)
        if len(perdu) == 2:
            bilan['matchs_utilisables'] += 1
            matchs.append((i, m['saison'], perdu[0][0], perdu[1][0], perdu[0][1], perdu[1][1]))
            for camp in (0, 1):
                for k in cas_de.get((i, camp), ()):
                    equipes.append((k, m['saison'], perdu[camp][0], i))
    return annonces, matchs, equipes, dict(bilan)


def etude_absences(M, R, C, minutes_cand, p_cand, y, juger=True):
    annonces, matchs, equipes, bilan = passe_absences(M, R, C, minutes_cand, p_cand)
    res = {'bilan': bilan}
    A = np.array([(a[0], STATUTS.index(a[1]) if a[1] in STATUTS else 9, a[2], a[3], a[4]) for a in annonces], dtype=float)
    app, jg = np.isin(A[:, 0], ABS_APPRENTISSAGE), np.isin(A[:, 0], ABS_JUGEMENT)
    part, part_rot = {}, {}
    tab = {}
    for k, nom in list(enumerate(STATUTS)) + [(9, 'non_cite_rotation')]:
        for lib, filtre in ((nom, A[:, 1] == k), (nom + '_hors_g_league', (A[:, 1] == k) & (A[:, 3] == 0)),
                            (nom + '_rotation_10_min', (A[:, 1] == k) & (A[:, 4] >= 10))):
            if k == 9 and lib != nom:
                continue
            a = filtre & app
            b = {'apprentissage': {'n': int(a.sum()), 'ne_joue_pas_pct': round(100 * float(A[a, 2].mean()), 1) if a.any() else None}}
            if lib == nom:
                part[k] = float(A[a, 2].mean()) if a.any() else 0.0
            if lib.endswith('_rotation_10_min'):
                part_rot[nom] = float(A[a, 2].mean()) if a.any() else 0.0
            if juger:
                j = filtre & jg
                b['juge'] = {'n': int(j.sum()), 'ne_joue_pas_pct': round(100 * float(A[j, 2].mean()), 1) if j.any() else None}
                if a.any() and j.any():
                    ec = abs(float(A[a, 2].mean()) - float(A[j, 2].mean()))
                    b['ecart_pts'] = round(100 * ec, 1)
                    b['fiable'] = bool(j.sum() >= 200 and ec <= 0.03)
            tab[lib] = b
    res['qui_ne_joue_pas'] = tab
    # b) équipes
    idx = np.array([t[0] for t in matchs])
    sais = np.array([t[1] for t in matchs])
    dif = np.array([t[3] - t[2] for t in matchs]) / 48.0        # minutes perdues extérieur − domicile, en « titulaires »
    pond = np.array([sum(part_rot.get(st, 0.0) * mn for st, mn in t[5]) - sum(part_rot.get(st, 0.0) * mn for st, mn in t[4])
                     for t in matchs]) / 48.0                   # information : tous les statuts, pondérés
    a, j = np.isin(sais, ABS_APPRENTISSAGE), np.isin(sais, ABS_JUGEMENT)
    b = pente_decalage(p_cand[idx][a], dif[a], y[idx][a])
    base = np.clip(p_cand[idx], 1e-6, 1 - 1e-6)
    pc = sig(np.log(base / (1 - base)) + b * dif)
    eq = {'pente_par_titulaire_perdu': round(b, 4), 'apprentissage': {'n': int(a.sum()),
          'log_loss_sans': round(float(log_loss(base[a], y[idx][a]).mean()), 5), 'log_loss_avec': round(float(log_loss(pc[a], y[idx][a]).mean()), 5)},
          'minutes_perdues_moyennes_par_equipe': round(float(np.mean([t[2] for t in matchs] + [t[3] for t in matchs])), 1)}
    if juger:
        g, e, z = gain_z(log_loss(base[j], y[idx][j]) - log_loss(pc[j], y[idx][j]))
        cal, ok, pire = calibration(pc[j], y[idx][j])
        eq['juge'] = {'n': int(j.sum()), 'log_loss_sans': round(float(log_loss(base[j], y[idx][j]).mean()), 5),
                      'log_loss_avec': round(float(log_loss(pc[j], y[idx][j]).mean()), 5), 'gain': round(g, 5), 'erreur_type': round(e, 5),
                      'z': round(z, 2), 'vainqueurs_sans_pct': round(100 * float(((base[j] > .5) == (y[idx][j] > .5)).mean()), 1),
                      'vainqueurs_avec_pct': round(100 * float(((pc[j] > .5) == (y[idx][j] > .5)).mean()), 1),
                      'calibre': ok, 'pire_ecart_tranche_pts': pire, 'calibration': cal,
                      'retenu': bool(j.sum() >= MIN_CAS and z > SEUIL_Z)}
    b2 = pente_decalage(p_cand[idx][a], pond[a], y[idx][a])
    pc2 = sig(np.log(base / (1 - base)) + b2 * pond)
    eq['info_tous_statuts_ponderes'] = {'pente': round(b2, 4), 'parts_apprises_rotation': {k: round(v, 3) for k, v in part_rot.items()}}
    if juger:
        g, e, z = gain_z(log_loss(base[j], y[idx][j]) - log_loss(pc2[j], y[idx][j]))
        eq['info_tous_statuts_ponderes']['juge'] = {'n': int(j.sum()), 'log_loss_avec': round(float(log_loss(pc2[j], y[idx][j]).mean()), 5),
                                                    'gain': round(g, 5), 'erreur_type': round(e, 5), 'z': round(z, 2)}
    res['equipes'] = eq
    # c) coéquipiers
    E = np.array([(t[0], t[1], t[2], t[3]) for t in equipes], dtype=float)
    k = E[:, 0].astype(int)
    yy, base_m, perdu = C['y'][k, 0].astype(float), minutes_cand[k], E[:, 2]
    x = base_m * perdu / (240.0 - perdu)
    a, j = np.isin(E[:, 1], ABS_APPRENTISSAGE), np.isin(E[:, 1], ABS_JUGEMENT)
    c = float((x[a] * (yy[a] - base_m[a])).sum() / max((x[a] ** 2).sum(), 1e-9))
    c = min(max(c, 0.0), 1.5)
    corr = base_m + c * x
    co = {'c': round(c, 3), 'apprentissage': {'n': int(a.sum()), 'eam_sans': round(float(np.abs(base_m[a] - yy[a]).mean()), 3),
                                              'eam_avec': round(float(np.abs(corr[a] - yy[a]).mean()), 3)}}
    if juger:
        def bloc(s):
            d = np.abs(base_m[s] - yy[s]) - np.abs(corr[s] - yy[s])
            g, e, z = gain_grappes(d, E[s, 3])
            ms = float(np.abs(base_m[s] - yy[s]).mean())
            return {'n': int(s.sum()), 'eam_sans': round(ms, 3), 'eam_avec': round(float(np.abs(corr[s] - yy[s]).mean()), 3),
                    'gain_pct': round(100 * g / ms, 2), 'z': round(z, 1)}
        co['juge'] = bloc(j)
        co['juge']['retenu'] = bool(co['juge']['n'] >= MIN_CAS and co['juge']['gain_pct'] >= 2.0 and co['juge']['z'] > SEUIL_Z)
        co['juge_au_moins_20_minutes_perdues_info'] = bloc(j & (perdu >= 20))
    res['coequipiers'] = co
    return res


# ================================================================================================ exemples, sortie
def exemples(M, eq, C, cand, combien=3):
    """Quelques prévisions de la saison en cours (jamais jugée), telles qu'elles auraient été faites avant le match."""
    out = []
    ids = [i for i, m in enumerate(M) if m['saison'] == EN_COURS and m['exploitable']][-combien:]
    for i in ids:
        m = M[i]
        e = {'jour': m['jour'], 'domicile': m['dom'], 'exterieur': m['ext'], 'p_domicile_pct': round(100 * float(eq['p'][i]), 1),
             'ecart_attendu': round(float(eq['mu'][i]), 1), 'total_attendu': round(float(eq['total'][i]), 1),
             'score_reel': f"{m['pd']}-{m['pe']}", 'joueurs': []}
        ks = [k for k in np.nonzero(C['match'] == i)[0]]
        ks.sort(key=lambda k: -cand[k, 0])
        for k in ks[:4]:
            e['joueurs'].append({'nom': C['nom'][k], 'attendu': {n: round(float(cand[k, s]), 1) for s, n in enumerate(NOMS_STATS[:5])},
                                 'reel': {n: int(C['y'][k, s]) for s, n in enumerate(NOMS_STATS[:5])}})
        out.append(e)
    return out


def etude(brut=BRUT, blessures=BLESSURES, juger=True, journal=print):
    t0 = time.time()
    temps = {}
    M, qualite = charger(brut)
    temps['chargement_s'] = round(time.time() - t0, 1)
    journal(f'{len(M)} matchs entre franchises chargés ({temps["chargement_s"]} s)')
    t = time.time()
    equipes, eq = etude_equipes(M, juger)
    temps['equipes_s'] = round(time.time() - t, 1)
    journal(f'équipes : {temps["equipes_s"]} s')
    t = time.time()
    C = passe_joueurs(M, eq['P'])
    joueurs, cand = etude_joueurs(M, C, juger)
    temps['joueurs_s'] = round(time.time() - t, 1)
    journal(f'joueurs : {len(C["match"])} cas, {temps["joueurs_s"]} s')
    t = time.time()
    R, bilan_rapports = charger_rapports(blessures, M)
    absences = etude_absences(M, R, C, cand[:, 0], eq['p'], eq['y'], juger)
    absences['rapports'] = bilan_rapports
    temps['absences_s'] = round(time.time() - t, 1)
    temps['total_s'] = round(time.time() - t0, 1)
    doc = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('JOURNAL')[0].rstrip(),
           'journal': 'JOURNAL' + __doc__.split('JOURNAL', 1)[1].split('Usage :')[0].rstrip(), 'juge': bool(juger),
           'decoupage': {'amorcage': AMORCAGE, 'apprentissage': list(APPRENTISSAGE), 'validation_interne': list(VALIDATION),
                         'a_part': list(A_PART), 'jugement': list(JUGEMENT), 'en_cours_jamais_jugee': EN_COURS,
                         'absences_apprentissage': list(ABS_APPRENTISSAGE), 'absences_jugement': list(ABS_JUGEMENT)},
           'qualite': qualite, 'equipes': equipes, 'joueurs': joueurs, 'absences': absences, 'temps_de_calcul': temps}
    if juger:
        doc['exemples_2026_27_non_juges'] = exemples(M, eq, C, cand)
    return doc


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    juger = '--sans-jugement' not in argv
    argv = [a for a in argv if a != '--sans-jugement']
    brut = argv[0] if len(argv) > 0 else BRUT
    blessures = argv[1] if len(argv) > 1 else BLESSURES
    sortie = argv[2] if len(argv) > 2 else SORTIE
    doc = etude(brut, blessures, juger)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{sortie} : {os.path.getsize(sortie) // 1024} Ko, {doc["temps_de_calcul"]["total_s"]} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
