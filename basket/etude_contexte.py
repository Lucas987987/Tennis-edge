#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_contexte.py — paquet 784 (08/12/2026, Lucas : « Étudier l'historique des équipes : telle équipe est
favorite depuis 5 ans ; peut-être qu'elle gère ses matchs autrement qu'une petite équipe […] La petite équipe contre
le gros : est-ce qu'elle joue le coup à fond, ou pas à 100 % pour ne pas fatiguer son équipe ? Sur les matchs serrés,
les stats sont-elles plus fiables ? Sur les matchs pas serrés ? Prends toutes les données, tous les angles. »).
Étude privée : rien de public, aucune cote, rien n'est branché (basket/previsions.py n'est pas touché).

RÈGLE (écrite ici AVANT tout calcul de statut, d'effet ou de résultat ; elle ne bouge plus) :
  Seules choses regardées avant d'écrire la règle : les champs des fichiers bruts (titulaires, scores par quart-temps,
    heure, affluence, entraîneur : présents sur toutes les saisons), le nombre de matchs par saison, la liste des
    clubs (pour la table des pays) et le temps de calcul des modèles existants (quelques secondes : AUCUNE grille
    n'a besoin d'être réduite). Aucun statut, aucun écart, aucune prévision.
  Données et découpage : ceux des paquets 747 et 748. EuroLeague (E) et EuroCup (U) TOUJOURS séparées.
    2007-08 = amorçage (jamais jugée) ; apprentissage 2008-09 → 2019-20 ; validation interne 2015-16 → 2019-20
    (coefficients alors appris sur 2008-09 → 2014-15 seulement) ; jugement 2020-21 + 2021-22 → 2025-26 ;
    2026-27 (en cours) jamais jugée.
  « Ce que l'algo annonce » = la production : modèle d'équipe 747 (demi-vie 24, réduction 0,5, poids 5, avantage
    0,02, pente 1,2 ; écart attendu = celui du modèle, en points) ; minutes des joueurs = algo 748 (demi-vie 5,
    poids 20), fourchettes « 8 fois sur 10 » de basket/etude_joueurs.json. Tout est calculé avec les seuls matchs
    d'AVANT (sans fuite du futur). Un joueur n'est prévu que s'il a joué (comme au 748).

  PARTIE A — DESCRIPTIF (aucun critère, aucune décision ; chaque chiffre avec son erreur type et son nombre de cas ;
    une case de moins de 30 cas ne donne que son effectif). Trois lectures : 2008-09 → 2019-20 (apprentissage),
    2021-22 → 2025-26 (récent, hors huis clos), et les deux ensemble.
    Définitions, toutes connues AVANT le match sauf mention « constaté » :
    - STATUT d'un club pour une saison, fixé avant son premier match : bilan des 5 saisons précédentes (au moins 3
      saisons d'historique dans les données, donc à partir de 2010-11). Note = victoires en EuroLeague sur ces 5
      saisons (EuroLeague) ; 2 × victoires en EuroLeague + victoires en EuroCup (EuroCup). Les clubs de la saison
      sont rangés par note : « gros » = le tiers du haut (note > 0), « petit » = le tiers du bas ou note nulle,
      « moyen » = le reste. (Les budgets ne sont pas dans les données : le bilan passé en tient lieu.)
    - ÉCART ATTENDU (valeur absolue, points) : serré < 3 ; 3 à 6 ; 6 à 10 ; déséquilibré ≥ 10. Favori = écart
      attendu > 0 pour son équipe.
    - RANG d'un joueur (comme au 749) d'après ses minutes PRÉVUES : clé ≥ 24, rotation 12 à 24, banc < 12.
      « Titulaires du jour » (constaté) = les 5 joueurs du cinq de départ de la feuille ; leurs minutes sont
      ramenées à un match de 40 minutes et comparées à la moyenne de l'équipe sur ses matchs précédents de la
      saison (au moins 3). Joueurs utilisés = entrés en jeu ; rotation = au moins 10 minutes.
    - REPOS = jours depuis le match européen précédent du club dans la saison (les championnats nationaux ne sont
      pas dans les données) ; double journée = repos ≤ 2 jours ; VOYAGE = distance entre les points de référence
      des PAYS des deux clubs (approximation ; Canaries à part) : long ≥ 2 000 km ; derby = même pays.
    - ENJEU : celui du 749 (élimination / en course / plus d'enjeu), « plus d'enjeu » étant ici séparé en
      « qualifié » (encore au-dessus d'au moins une ligne quoi qu'il arrive) et « éliminé » (sous toutes).
      Revanche = le club a perdu sa dernière rencontre de la saison contre cet adversaire.
    - Après prolongation (match précédent, ≤ 4 jours) ; après grosse défaite / victoire (≥ 15 points) ; série
      (≥ 3 victoires ou défaites de suite dans la saison) ; pause (≥ 10 jours sans match européen) ; nouvel
      entraîneur (3 premiers matchs après un changement en cours de saison) ; heure (heure du calendrier) ; jour.
    Mesures côté équipe : victoires réelles contre % annoncé, écart réel contre écart attendu. Côté joueurs :
      minutes réelles / prévues, part des valeurs dans la fourchette, points réels / moyenne de la saison (ce que le
      site affiche pour les points) ; erreurs types calculées par match (les joueurs d'un même match ne sont pas
      indépendants).

  PARTIE B — LE TEST (une seule fois, compétition par compétition). Tout est mécanique, pour que le choix des
    candidats soit fait AVANT de regarder la période jugée :
    Équipes — 9 familles, chacune UN SEUL coefficient b : % corrigé = sigmoïde(logit(% actuel) + b × x), x vu du club
      à domicile et connu avant le match :
        statut      x = statut domicile − statut extérieur (gros +1, moyen 0, petit −1 ; inconnu : 0) ;
        desequilibre x = logit(% actuel) si l'écart attendu ≥ 6 points en valeur absolue, sinon 0 ;
        voyage      x = 1 si le visiteur vient de ≥ 2 000 km, sinon 0 ;
        repos       x = repos domicile − repos extérieur, en jours, chacun borné entre 1 et 7 (premier match : 7) ;
        forme       x = (écart réel − attendu moyen des 3 derniers matchs de la saison, domicile − extérieur) / 10 ;
        terrain     x = avantage du terrain propre au club recevant sur ses 3 saisons précédentes dans la
                    compétition ((résidu d'écart à domicile − à l'extérieur) / 2, rétréci par n / (n + 40)) / 10 ;
        revanche    x = +1 si le club à domicile a perdu sa dernière rencontre de la saison contre ce visiteur,
                    −1 s'il l'a gagnée, 0 sinon ;
        derby       x = 1 si même pays (hors terrain neutre), sinon 0 ;
        grosse_defaite x = (le club à domicile sort d'une défaite de ≥ 15 points) − (le visiteur aussi).
      (La « charge ≤ 2 jours » et l'enjeu au classement ont déjà été jugés au 749 : pas refaits.)
      Par compétition : b appris sur 2008-09 → 2014-15 (maximum de vraisemblance), gain mesuré sur la validation
      2015-16 → 2019-20 ; on garde AU PLUS LES 3 familles au plus grand gain de validation, à condition qu'il soit
      strictement positif ; b est alors réappris sur 2008-09 → 2019-20 et la famille est jugée.
    Minutes des joueurs — 2 candidats, par compétition, minutes prévues (748) × facteur selon l'écart attendu :
        tranches  facteur(rang, favori/outsider, tranche d'écart attendu) = 1 + (f_case / f_rang − 1) × n / (n + K),
                  f = le multiplicateur qui minimise l'erreur absolue de la case (médiane pondérée de réel / prévu) ;
                  le biais moyen du rang est donc retiré, seul l'effet de l'écart attendu reste ; K = 500 ou 2 000,
                  choisi par compétition sur la validation (à égalité : 500) ;
        continu   facteur = 1 + a(rang, favori/outsider) × min(|écart attendu|, 20) / 10, a cherché de −0,15 à
                  +0,15 par pas de 0,005 (le plus petit total d'erreurs absolues ; à égalité, le plus proche de 0).
      Écart attendu inconnu : facteur 1. Appris sur 2008-09 → 2014-15 pour la validation, réappris sur
      2008-09 → 2019-20 pour le jugement. Les deux sont jugés.
    Jugement UNE SEULE FOIS sur 2020-21 + 2021-22 → 2025-26. Honnêteté : cette période a déjà servi aux études 747,
      748, 749, 771, 772 et 782 → on exige plus de 3 erreurs types.
    Équipes — RETENU dans une compétition seulement si : au moins 1 000 matchs jugés (sinon elle ne peut PAS être
      retenue, on ne baisse pas le seuil), gain de log loss ≥ 0,001, gain > 3 erreurs types (différences match par
      match), gain strictement positif sur la validation de cette compétition.
    Minutes — RETENU seulement si : au moins 1 000 cas jugés, gain relatif d'erreur absolue moyenne ≥ 0,5 %,
      gain > 3 erreurs types (par match), gain strictement positif sur la validation.
    Au plus 3 + 2 jugements par compétition : le seuil de 3 erreurs types en tient compte.
    Pour information, jamais un critère : 2020-21 seule et 2021-22 → 2025-26 seule.
  Rien n'est intégré par cette étude. Aucune cote, nulle part.

NOTES D'EXÉCUTION (08/12/2026, écrites après coup ; la règle ci-dessus n'a pas été touchée) :
  - Mise au point avec --sans-jugement (la période jugée n'est alors ni calculée ni affichée).
  - Seule correction faite pendant la mise au point, avant tout jugement : l'entraîneur est reconnu par son nom de
    famille (les feuilles écrivent le même entraîneur de plusieurs façons, ce qui créait de faux changements).
    Descriptif seulement ; aucune famille du test n'en dépend.
  - Jugement lancé une fois. Résultat : RIEN n'est retenu (aucune des 5 familles d'équipe jugées, aucun des 4
    ajustements de minutes). Le programme a ensuite été relancé à l'identique pour alléger la sortie (arrondis, grands
    tableaux joueurs gardés pour la seule lecture d'ensemble) : mêmes candidats, mêmes chiffres, mêmes verdicts.

Usage : python basket/etude_contexte.py [dossier brut] [sortie json] [--sans-jugement]
  --sans-jugement : descriptif de l'apprentissage et choix des candidats seulement (mise au point du code sans
    regarder la période jugée) ; n'écrit pas la sortie.
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402
import etude_enjeu as EE  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_contexte.json')
COMPS = ('E', 'U')
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}

APPRENDRE = (2008, 2019)
SOUS_APPRENDRE = (2008, 2014)
VALIDATION = (2015, 2019)
JUGER = (2020, 2025)
RECENT = (2021, 2025)
COMMUN_EQUIPE = (24, 0.5, 5, 0.02, 1.2)        # production (paquet 747)
MINUTES_748 = (5, 20)                          # production (paquet 748)
POINTS_748 = (10, 20)
SEUIL_N = 1000
SEUIL_ET = 3
SEUIL_GAIN_EQUIPE = 0.001
SEUIL_GAIN_MINUTES = 0.5                       # % d'erreur absolue moyenne
MAX_FAMILLES = 3
FAMILLES = ('statut', 'desequilibre', 'voyage', 'repos', 'forme', 'terrain', 'revanche', 'derby', 'grosse_defaite')
K_TRANCHES = (500, 2000)
GRILLE_A = tuple(round(-0.15 + 0.005 * k, 3) for k in range(61))
TRANCHES = (3.0, 6.0, 10.0)                    # bornes de l'écart attendu absolu
NOMS_TRANCHES = ('serre_moins_de_3', '3_a_6', '6_a_10', 'desequilibre_10_et_plus')
FINALES = (5, 10, 15, 20)                      # bornes de l'écart final absolu
NOMS_FINALES = ('1_a_5', '6_a_10', '11_a_15', '16_a_20', '21_et_plus')
RANGS = ('cle', 'rotation', 'banc')
VOYAGE_LONG = 2000.0
MIN_CASE = 30

# --- pays des clubs (pour les derbys et les voyages : approximation par pays, écrite dans la règle)
PAYS = {
    'ES': 'ANR BAR BAS BGS BIL CAI EST FUE GIR JOV MAD MAL MAN MUR PAM SEV', 'IC': 'CAN TNF',
    'FR': 'ASV BOU CHL CHO DIJ GRA HAV LEM LMG MCO NAN NTR ORL PAI PAU PRS ROA STR',
    'IT': 'AVE BCR BDS BIE BRE CAS CTU FOR MIL MRO NAP REG ROM SAS SIE TER TOR TRE TRN TRT VAR VIR VNC',
    'DE': 'ART BAM BER BON COL FRA GOE HAM LUD MUN NIN OLD RTK ULM WUE',
    'GR': 'AEK ARI MAR NIO OLY PAN PAO PAT PLL', 'TR': 'AYK BAH BAN BBU BES BUR DAR GAL IST KSK TRB TTK ULK',
    'RU': 'CSK DYN DYR KHI KRA NOV OKT SAR SSP TIV UNK', 'IL': 'BNE ELY HTA JER MHB RIS TEL',
    'LT': 'KLA LIE LKB RUD SIA WOL ZAL', 'RS': 'PAR RDN RED VRS ZEL', 'HR': 'CED CIB ZAD ZAG', 'SI': 'LJU MES',
    'ME': 'BUD MBA', 'BA': 'ALE BOS', 'MK': 'SKO', 'BG': 'BLK SOF', 'RO': 'BUC CLU PLO', 'UA': 'AZO DON KYI NIK PMT YUZ',
    'PL': 'GSS SOP TSO WLO WRO ZGO', 'CZ': 'NYM', 'LV': 'ASK BAO RIG VEF VEN', 'EE': 'KAL', 'BE': 'ANT CHA HAI OOS',
    'NL': 'DEN GRO', 'GB': 'GUI LLI', 'AT': 'GMU', 'CH': 'FRI', 'PT': 'OVA', 'HU': 'SZO VSZ', 'FI': 'LOI', 'AE': 'DUB'}
PAYS_DE = {code: p for p, codes in PAYS.items() for code in codes.split()}
POINT = {'ES': (40.4, -3.7), 'IC': (28.1, -15.4), 'FR': (48.9, 2.3), 'IT': (45.5, 9.2), 'DE': (50.1, 8.7), 'GR': (38.0, 23.7),
         'TR': (41.0, 29.0), 'RU': (55.75, 37.6), 'IL': (32.1, 34.8), 'LT': (54.9, 23.9), 'RS': (44.8, 20.5),
         'HR': (45.8, 16.0), 'SI': (46.05, 14.5), 'ME': (42.4, 19.3), 'BA': (43.85, 18.4), 'MK': (42.0, 21.4),
         'BG': (42.7, 23.3), 'RO': (44.4, 26.1), 'UA': (50.45, 30.5), 'PL': (52.2, 21.0), 'CZ': (50.1, 14.4),
         'LV': (56.95, 24.1), 'EE': (59.4, 24.75), 'BE': (50.85, 4.35), 'NL': (52.4, 4.9), 'GB': (51.5, -0.1),
         'AT': (48.2, 16.4), 'CH': (46.95, 7.45), 'PT': (41.15, -8.6), 'HU': (47.5, 19.05), 'FI': (60.2, 24.9),
         'AE': (25.2, 55.3)}
MEME_CHAMPIONNAT = {'IC': 'ES'}               # les Canaries jouent le championnat d'Espagne : derby, mais voyage long


# ------------------------------------------------------------------------------------------------- fonctions pures
def pays(code):
    return PAYS_DE.get(code)


def derby(a, b):
    """Même pays (même championnat national) ; inconnu : False."""
    pa, pb = pays(a), pays(b)
    return bool(pa and pb and MEME_CHAMPIONNAT.get(pa, pa) == MEME_CHAMPIONNAT.get(pb, pb))


def distance_km(a, b):
    """Distance à vol d'oiseau entre les points de référence des pays de deux clubs (None si un pays est inconnu)."""
    pa, pb = pays(a), pays(b)
    if not pa or not pb:
        return None
    if pa == pb:
        return 0.0
    (la1, lo1), (la2, lo2) = POINT[pa], POINT[pb]
    f1, f2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    h = math.sin((f2 - f1) / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def cle_entraineur(nom):
    """Nom de famille en majuscules (les feuilles écrivent le même entraîneur de plusieurs façons) ; None si absent."""
    mots = [x for x in str(nom or '').replace(',', ' ').upper().split() if x]
    return mots[0] if mots else None


def tranche_ecart(e):
    """Indice de la tranche d'écart attendu absolu (0 serré … 3 déséquilibré)."""
    e = abs(e)
    return sum(1 for b in TRANCHES if e >= b)


def tranche_finale(e):
    e = abs(e)
    return sum(1 for b in FINALES if e > b)


def rang_rotation(mn):
    return EE.rang_rotation(mn)


def statuts(notes):
    """{club: note} → {club: 'gros' | 'moyen' | 'petit'} : tiers du haut (note > 0), tiers du bas ou note nulle, reste."""
    clubs = sorted(notes, key=lambda c: (-notes[c], c))
    n = len(clubs)
    tiers = int(math.ceil(n / 3))
    out = {}
    for r, c in enumerate(clubs):
        if notes[c] <= 0 or r >= n - tiers:
            out[c] = 'petit'
        elif r < tiers:
            out[c] = 'gros'
        else:
            out[c] = 'moyen'
    return out


def statuts_saison(victoires, clubs, comp, saison):
    """Statuts des clubs d'une saison d'après les 5 saisons précédentes. victoires : {(comp, saison, club): n}.
    None s'il y a moins de 3 saisons d'historique dans les données."""
    if saison - 3 < EP.AMORCE:
        return None
    notes = {}
    for c in clubs:
        e = sum(victoires.get(('E', s, c), 0) for s in range(saison - 5, saison))
        u = sum(victoires.get(('U', s, c), 0) for s in range(saison - 5, saison))
        notes[c] = e if comp == 'E' else 2 * e + u
    return statuts(notes)


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def ajuster_proba(p, x, b):
    """% corrigé = sigmoïde(logit(p) + b × x). x = 0 ou b = 0 : p inchangé."""
    if not x or not b:
        return p
    return 1 / (1 + math.exp(-(logit(p) + b * x)))


def facteur_minutes_tranches(table, rang, favori, ecart_attendu):
    """Candidat « tranches » : table[(rang, favori, tranche)] → facteur ; écart inconnu ou case absente : 1."""
    if ecart_attendu is None:
        return 1.0
    return float(table.get((rang, bool(favori), tranche_ecart(ecart_attendu)), 1.0))


def facteur_minutes_continu(pentes, rang, favori, ecart_attendu):
    """Candidat « continu » : 1 + a(rang, favori) × min(|écart attendu|, 20) / 10 ; écart inconnu : 1."""
    if ecart_attendu is None:
        return 1.0
    return 1.0 + float(pentes.get((rang, bool(favori)), 0.0)) * min(abs(ecart_attendu), 20.0) / 10.0


def mediane_ponderee(valeurs, poids):
    """Le f qui minimise Σ poids × |valeur − f| (médiane pondérée) ; 1 si vide."""
    v, w = np.asarray(valeurs, dtype=float), np.asarray(poids, dtype=float)
    if not len(v) or w.sum() <= 0:
        return 1.0
    o = np.argsort(v, kind='mergesort')
    c = np.cumsum(w[o])
    return float(v[o][np.searchsorted(c, c[-1] / 2.0)])


def coefficient(x, z, y):
    """Maximum de vraisemblance de b dans sigmoïde(z + b x) (Newton, une dimension, borné à ±5)."""
    x, z, y = np.asarray(x, dtype=float), np.asarray(z, dtype=float), np.asarray(y, dtype=float)
    if not len(x) or not np.any(x != 0):
        return 0.0
    b = 0.0
    for _ in range(50):
        q = 1 / (1 + np.exp(-(z + b * x)))
        g = float(np.sum((y - q) * x))
        h = float(np.sum(q * (1 - q) * x * x))
        if h <= 1e-12:
            break
        pas = g / h
        b = min(5.0, max(-5.0, b + pas))
        if abs(pas) < 1e-9:
            break
    return b


def dans(s, periode):
    return periode[0] <= s <= periode[1]


# ------------------------------------------------------------------------------------------------- données
def charger_plus(dossier):
    """Par (saison, numéro) : titulaires, score à la mi-temps et après 3 quarts, entraîneur (par code), heure, affluence,
    prolongation."""
    plus = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        heures = {}
        for r in d.get('resultats') or []:
            try:
                heures[int(r.get('gamenumber') or 0)] = r.get('time')
            except ValueError:
                pass
        for num, fe in (d.get('feuilles') or {}).items():
            if not fe:
                continue
            try:
                num = int(num)
            except ValueError:
                continue
            o = {'tit': {}, 'mt': {}, 'q3': {}, 'coach': {}, 'heure': heures.get(num), 'aff': None, 'prol': False}
            fin = {str(q.get('Team')): q for q in fe.get('EndOfQuarter') or []}
            o['prol'] = any((q.get(k) or 0) > 0 for q in (fe.get('ByQuarter') or []) for k in q if str(k).startswith('Extra'))
            try:
                a = int(str(fe.get('Attendance')).replace(' ', ''))
                o['aff'] = a if a > 0 else None
            except (TypeError, ValueError):
                pass
            for eq in fe.get('Stats') or []:
                c = collections.Counter(p.get('Team') for p in eq.get('PlayersStats') or [])
                if not c:
                    continue
                code = c.most_common(1)[0][0]
                o['tit'][code] = {str(p.get('Player_ID') or '').strip() for p in eq['PlayersStats'] if p.get('IsStarter') == 1}
                o['coach'][code] = (eq.get('Coach') or '').strip() or None
                q = fin.get(str(eq.get('Team')))
                if q and (q.get('Quarter2') or 0) > 0:
                    o['mt'][code] = q['Quarter2']
                    if (q.get('Quarter3') or 0) > 0:
                        o['q3'][code] = q['Quarter3']
            plus[(d['saison'], num)] = o
    return plus


def enjeu(M, dossier):
    """Comme EE.importance (749), « plus d'enjeu » étant séparé : pose m['enj_dom'], m['enj_ext'] dans
    ('ko', 'course', 'qualifie', 'elimine')."""
    cle_de, taille, matchs = EE.groupes(dossier)
    total = {g: collections.Counter() for g in matchs}
    for g, R in matchs.items():
        for r in R:
            total[g][r.get('homecode')] += 1
            total[g][r.get('awaycode')] += 1
    joues = collections.defaultdict(collections.Counter)
    gagnes = collections.defaultdict(collections.Counter)
    for m in M:
        g = cle_de.get((m['comp'] + str(m['saison']), m['num']))
        n = taille.get(g, 2)
        for cote, eq in (('dom', m['dom']), ('ext', m['ext'])):
            if n <= 2:
                m['enj_' + cote] = 'ko'
                continue
            W, J_, T = gagnes[g], joues[g], total[g]
            w, reste = W[eq], T[eq] - J_[eq]
            autres = [o for o in T if o != eq]
            meilleur = 1 + sum(1 for o in autres if W[o] > w + reste)
            pire = 1 + sum(1 for o in autres if W[o] + (T[o] - J_[o]) >= w)
            lignes = EE.lignes_de(m['comp'], m['saison'], n)
            if any(meilleur <= L < pire for L in lignes):
                m['enj_' + cote] = 'course'
            else:
                m['enj_' + cote] = 'elimine' if meilleur > max(lignes) else 'qualifie'
        if g is not None and n > 2:
            joues[g][m['dom']] += 1
            joues[g][m['ext']] += 1
            gagnes[g][m['dom'] if m['pd'] > m['pe'] else m['ext']] += 1


def preparer(dossier):
    """Charge tout et pose, pour chaque match et chaque équipe, ce qui est connu AVANT le match (et ce qui est constaté).
    Renvoie M, T (tableaux par équipe-match, indice 2 × i + côté), J (tableaux par joueur-match), X (familles du test)."""
    M = EJ.charger_joueurs(dossier)
    plus = charger_plus(dossier)
    enjeu(M, dossier)
    R = EP.possessions_simulees(M, *COMMUN_EQUIPE[:4])
    n = len(M)

    # statuts : victoires par (compétition, saison, club), puis rang dans la saison
    vic, clubs = collections.Counter(), collections.defaultdict(set)
    for m in M:
        vic[(m['comp'], m['saison'], m['dom'] if m['pd'] > m['pe'] else m['ext'])] += 1
        clubs[(m['comp'], m['saison'])].update((m['dom'], m['ext']))
    stat = {k: statuts_saison(vic, c, k[0], k[1]) for k, c in clubs.items()}
    NUM = {'gros': 1, 'moyen': 0, 'petit': -1}

    cles = ('comp', 'saison', 'cote', 'gagne', 'marge', 'p', 'E', 'statut', 'statut_adv', 'repos', 'repos_adv', 'premier',
            'prol_prec', 'marge_prec', 'ext_prec', 'serie', 'enj', 'enj_adv', 'derby', 'km', 'rev', 'neutre', 'ko',
            'dtit', 'dnb', 'dnb10', 'tit', 'nb', 'mt', 'q3', 'heure', 'jour', 'mois', 'aff', 'prol', 'forme', 'terrain',
            'suivant_jours', 'suivant_gros', 'coach_neuf', 'club')
    T = {k: np.full(2 * n, np.nan) for k in cles}
    ENJ = {'ko': 0, 'course': 1, 'qualifie': 2, 'elimine': 3}
    etat = {}                                         # (comp, saison, club) -> état courant de la saison
    face = {}                                         # (comp, saison, club, adversaire) -> +1 gagné / −1 perdu (dernière fois)
    terr = collections.defaultdict(lambda: [0.0, 0, 0.0, 0])   # (comp, saison, club) -> résidus domicile (Σ, n), extérieur (Σ, n)
    codes = sorted({c for m in M for c in (m['dom'], m['ext'])})
    ind_club = {c: k for k, c in enumerate(codes)}
    for i, m in enumerate(M):
        c, s = m['comp'], m['saison']
        x = R[i]
        o = plus.get((c + str(s), m['num']), {})
        neutre = m['tour'] in EP.NEUTRE
        pdom = EP.pente(x[0], COMMUN_EQUIPE[4]) if x is not None else None
        st = stat.get((c, s)) or {}
        mins_eq = EP.minutes_de(m['stats'][0].get('Minutes')) if m.get('stats') else 200.0
        prol = bool(o.get('prol') or mins_eq > 212)
        fact = 200.0 / max(200.0, mins_eq)
        km = distance_km(m['dom'], m['ext'])
        for cote, (eq, adv) in enumerate(((m['dom'], m['ext']), (m['ext'], m['dom']))):
            k = 2 * i + cote
            sg = 1 if cote == 0 else -1
            e = etat.setdefault((c, s, eq), {'date': None, 'marge': None, 'prol': False, 'ext': False, 'serie': 0, 'n': 0,
                                             'tit': 0.0, 'nb': 0.0, 'nb10': 0.0, 'nf': 0, 'res': [], 'coach': None, 'neuf': 0})
            T['comp'][k], T['saison'][k], T['cote'][k] = COMPS.index(c), s, cote
            T['club'][k] = ind_club[eq]
            T['gagne'][k] = float((m['pd'] > m['pe']) == (cote == 0))
            T['marge'][k] = sg * (m['pd'] - m['pe'])
            if x is not None:
                T['p'][k] = pdom if cote == 0 else 1 - pdom
                T['E'][k] = sg * x[1]
            if eq in st and adv in st:
                T['statut'][k], T['statut_adv'][k] = NUM[st[eq]], NUM[st[adv]]
            T['premier'][k] = float(e['date'] is None)
            if e['date'] is not None:
                T['repos'][k] = (m['date'] - e['date']).days
                T['prol_prec'][k] = float(e['prol'])
                T['marge_prec'][k] = e['marge']
                T['ext_prec'][k] = float(e['ext'])
            T['serie'][k] = e['serie']
            T['enj'][k] = ENJ[m['enj_dom' if cote == 0 else 'enj_ext']]
            T['enj_adv'][k] = ENJ[m['enj_ext' if cote == 0 else 'enj_dom']]
            T['ko'][k] = float(T['enj'][k] == 0)
            T['derby'][k] = float(derby(eq, adv) and not neutre)
            T['km'][k] = np.nan if km is None else km
            T['rev'][k] = -face.get((c, s, eq, adv), 0)            # +1 : a perdu la dernière rencontre
            T['neutre'][k] = float(neutre)
            T['prol'][k] = float(prol)
            T['jour'][k] = m['date'].weekday()
            T['mois'][k] = m['date'].month
            T['aff'][k] = o.get('aff') or np.nan
            try:
                hh, mi = (int(v) for v in str(o.get('heure')).split(':')[:2])
                T['heure'][k] = hh + mi / 60
            except ValueError:
                pass
            if len(e['res']) >= 3:
                T['forme'][k] = sum(e['res'][-3:]) / 3
            # avantage du terrain propre au club : 3 saisons précédentes dans la compétition
            a = [terr.get((c, s2, eq)) for s2 in (s - 3, s - 2, s - 1)]
            a = [v for v in a if v]
            hd, nd = sum(v[0] for v in a), sum(v[1] for v in a)
            he, ne = sum(v[2] for v in a), sum(v[3] for v in a)
            if nd and ne:
                nn = min(nd, ne)
                T['terrain'][k] = (hd / nd - he / ne) / 2 * nn / (nn + 40)
            else:
                T['terrain'][k] = 0.0
            # rotation constatée : titulaires du jour (minutes ramenées à 40), joueurs utilisés, rotation ≥ 10 min
            lignes = m['joueurs'].get(eq) or []
            tits = o.get('tit', {}).get(eq) or set()
            if lignes and len(tits) == 5:
                tit = sum(v[0] for pid, v, _ in lignes if pid in tits) * fact
                nb = len(lignes)
                nb10 = sum(1 for _, v, _ in lignes if v[0] * fact >= 10)
                T['tit'][k], T['nb'][k] = tit, nb
                if e['nf'] >= 3:
                    T['dtit'][k] = tit - e['tit'] / e['nf']
                    T['dnb'][k] = nb - e['nb'] / e['nf']
                    T['dnb10'][k] = nb10 - e['nb10'] / e['nf']
            mt = o.get('mt', {})
            if eq in mt and adv in mt:
                T['mt'][k] = mt[eq] - mt[adv]
            q3 = o.get('q3', {})
            if eq in q3 and adv in q3:
                T['q3'][k] = q3[eq] - q3[adv]
            coach = cle_entraineur(o.get('coach', {}).get(eq))
            if coach and e['coach'] and coach != e['coach']:
                e['neuf'] = 3                                      # changement en cours de saison : 3 matchs marqués
            if coach:
                e['coach'] = coach
            T['coach_neuf'][k] = float(e['neuf'] > 0)
            m.setdefault('_maj', []).append((eq, adv, cote, coach, lignes, tits, fact))
        # --- mises à jour APRÈS le match
        for eq, adv, cote, coach, lignes, tits, fact in m.pop('_maj'):
            k = 2 * i + cote
            e = etat[(c, s, eq)]
            g = T['gagne'][k] > 0
            e['date'], e['marge'], e['prol'], e['ext'] = m['date'], T['marge'][k], prol, cote == 1
            e['serie'] = (e['serie'] + 1 if e['serie'] > 0 else 1) if g else (e['serie'] - 1 if e['serie'] < 0 else -1)
            e['n'] += 1
            if lignes and len(tits) == 5:
                e['tit'] += T['tit'][k]
                e['nb'] += T['nb'][k]
                e['nb10'] += sum(1 for _, v, _ in lignes if v[0] * fact >= 10)
                e['nf'] += 1
            if not np.isnan(T['E'][k]):
                r = T['marge'][k] - T['E'][k]
                e['res'].append(r)
                if not neutre:
                    t = terr[(c, s, eq)]
                    t[0 if cote == 0 else 2] += r
                    t[1 if cote == 0 else 3] += 1
            if e['neuf'] > 0:
                e['neuf'] -= 1
            face[(c, s, eq, adv)] = 1 if g else -1
    T['repos_adv'] = T['repos'].reshape(-1, 2)[:, ::-1].reshape(-1).copy()
    # match suivant du club dans la saison (le calendrier est connu d'avance)
    dernier = {}
    for i in range(n - 1, -1, -1):
        m = M[i]
        for cote, (eq, adv) in enumerate(((m['dom'], m['ext']), (m['ext'], m['dom']))):
            k = 2 * i + cote
            nx = dernier.get((m['comp'], m['saison'], eq))
            if nx is not None:
                T['suivant_jours'][k] = (nx[0] - m['date']).days
                T['suivant_gros'][k] = float(nx[1] == 1)
            dernier[(m['comp'], m['saison'], eq)] = (m['date'], T['statut_adv'][k])

    # --- joueurs : minutes (748) et points
    Lm = EJ.rejouer(M, None, *MINUTES_748)
    Lp = EJ.rejouer(M, None, *POINTS_748)
    assert len(Lm) == len(Lp)
    cote_de = {}
    for i, m in enumerate(M):
        for cote, code in enumerate((m['dom'], m['ext'])):
            for pid, _, _ in m['joueurs'].get(code, []):
                cote_de[(i, pid)] = cote
    nj = len(Lm)
    J = {k: np.zeros(nj) for k in ('i', 'k', 'y', 'p', 'pts', 'pts_saison', 'pts_748', 'tit')}
    for a, (r, r2) in enumerate(zip(Lm, Lp)):
        i, pid = r[0], r[7]
        cote = cote_de[(i, pid)]
        m = M[i]
        J['i'][a], J['k'][a] = i, 2 * i + cote
        J['y'][a], J['p'][a] = r[3][0], r[5][0]
        J['pts'][a], J['pts_saison'][a], J['pts_748'][a] = r[3][1], r[4][1], r2[5][1]
        tits = plus.get((m['comp'] + str(m['saison']), m['num']), {}).get('tit', {}).get(m['dom'] if cote == 0 else m['ext']) or set()
        J['tit'][a] = float(pid in tits) if len(tits) == 5 else np.nan
    J['i'], J['k'] = J['i'].astype(int), J['k'].astype(int)
    J['rang'] = np.where(J['p'] >= 24, 0, np.where(J['p'] >= 12, 1, 2))
    for cle in ('comp', 'saison', 'E', 'marge'):
        J[cle] = T[cle][J['k']]

    # --- familles du test (vu du club à domicile)
    D, Ex = slice(0, None, 2), slice(1, None, 2)
    z = np.array([logit(v) if not np.isnan(v) else np.nan for v in T['p'][D]])
    f0 = lambda v: np.where(np.isnan(v), 0.0, v)  # noqa: E731
    rep = lambda v, prem: np.where(prem > 0, 7.0, np.clip(f0(v), 1, 7))  # noqa: E731
    X = {'z': z, 'y': T['gagne'][D].copy(), 'comp': T['comp'][D].copy(), 'saison': T['saison'][D].copy(),
         'statut': f0(T['statut'][D]) - f0(T['statut'][Ex]),
         'desequilibre': np.where(np.abs(f0(T['E'][D])) >= 6, f0(z), 0.0),
         'voyage': (f0(T['km'][D]) >= VOYAGE_LONG).astype(float) * (1 - T['neutre'][D]),
         'repos': rep(T['repos'][D], T['premier'][D]) - rep(T['repos'][Ex], T['premier'][Ex]),
         'forme': (f0(T['forme'][D]) - f0(T['forme'][Ex])) / 10,
         'terrain': f0(T['terrain'][D]) / 10 * (1 - T['neutre'][D]),
         'revanche': f0(T['rev'][D]),
         'derby': T['derby'][D].copy(),
         'grosse_defaite': (f0(T['marge_prec'][D]) <= -15).astype(float) - (f0(T['marge_prec'][Ex]) <= -15).astype(float)}
    return M, T, J, X, {'statuts': stat, 'codes': codes}


# ------------------------------------------------------------------------------------------------- outils du descriptif
def a3(x):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), 3 if abs(x) < 2 else 2)             # rapports au millième, le reste au centième


def moy(v):
    """[moyenne, erreur type, n] ; moins de 30 cas : [None, None, n]."""
    v = np.asarray(v, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < MIN_CASE:
        return [None, None, n]
    return [a3(v.mean()), a3(v.std(ddof=1) / math.sqrt(n)), n]


def case_equipe(T, masque):
    """Victoires réelles contre % annoncé, écart réel contre attendu, pour les équipes-matchs du masque."""
    m = masque & ~np.isnan(T['p'])
    n = int(m.sum())
    if n < MIN_CASE:
        return {'n': n}
    g, p = T['gagne'][m], T['p'][m]
    d = g - p
    r = T['marge'][m] - T['E'][m]
    return {'n': n, 'vic': a3(100 * g.mean()), 'ann': a3(100 * p.mean()),
            'diff': a3(100 * d.mean()), 'diff_et': a3(100 * d.std(ddof=1) / math.sqrt(n)),
            'ecart': a3(r.mean()), 'ecart_et': a3(r.std(ddof=1) / math.sqrt(n))}


def grappe(J, masque, num, den):
    """Rapport Σ num / Σ den sur les joueurs du masque, erreur type par match (linéarisation). → [rapport, et, n]."""
    n = int(masque.sum())
    if n < MIN_CASE:
        return [None, None, n]
    i = J['i'][masque]
    a, b = num[masque], den[masque]
    r = a.sum() / b.sum()
    _, inv = np.unique(i, return_inverse=True)
    d = np.bincount(inv, weights=a - r * b)
    g = len(d)
    et = math.sqrt(g / (g - 1) * float(np.sum(d * d))) / b.sum() if g > 1 else None
    return [a3(r), a3(et), n]


def case_joueurs(J, masque, Q):
    """Minutes réelles / prévues, biais en minutes, part dans la fourchette ; points réels / moyenne de la saison."""
    un = np.ones(len(J['y']))
    out = {'minutes_reel_sur_prevu': grappe(J, masque, J['y'], J['p']),
           'minutes_biais': grappe(J, masque, J['y'] - J['p'], un),
           'minutes_erreur_absolue': grappe(J, masque, np.abs(J['y'] - J['p']), un),
           'minutes_dans_fourchette_pct': grappe(J, masque, 100.0 * Q['dans_min'], un),
           'points_reel_sur_moyenne_saison': grappe(J, masque, J['pts'], J['pts_saison']),
           'points_dans_fourchette_748_pct': grappe(J, masque, 100.0 * Q['dans_pts'], un)}
    return out


def dans_fourchette(Qf, prevu, reel):
    """1 si la valeur réelle est dans la fourchette (mêmes règles que basket/previsions.fourchette)."""
    out = np.zeros(len(prevu))
    bornes = np.array([q[1] for q in Qf])
    idx = np.minimum(np.searchsorted(bornes, prevu, side='left'), len(Qf) - 1)
    lo = np.array([q[2] for q in Qf])[idx]
    hi = np.array([q[3] for q in Qf])[idx]
    out[(reel >= np.maximum(0.0, prevu + lo)) & (reel <= np.maximum(0.0, prevu + hi))] = 1.0
    return out


def rotation(T, masque):
    return {'titulaires_minutes_vs_habitude': moy(T['dtit'][masque]), 'joueurs_utilises_vs_habitude': moy(T['dnb'][masque]),
            'rotation_10min_vs_habitude': moy(T['dnb10'][masque])}


# ------------------------------------------------------------------------------------------------- partie A
def descriptif(T, J, Q, comp, periode_masque_T, periode_masque_J, detail_joueurs=True):
    """Le descriptif d'une compétition sur une lecture (masques de période déjà faits).
    detail_joueurs=False : les deux grands tableaux joueurs (par écart attendu, par écart final) ne sont pas sortis
    (ils ne sont gardés que pour la lecture d'ensemble, pour que la sortie reste petite)."""
    ic = COMPS.index(comp)
    bT = periode_masque_T & (T['comp'] == ic)
    bJ = periode_masque_J & (J['comp'] == ic)
    Tk = lambda cle: T[cle][J['k']]  # noqa: E731  (valeur de l'équipe-match du joueur)
    S = {1: 'gros', 0: 'moyen', -1: 'petit'}
    out = {}

    # ---- 1. statut des clubs
    d = {}
    ff = {}
    for a in (1, 0, -1):
        for b in (1, 0, -1):
            for cote, lieu in ((0, 'a_domicile'), (1, 'a_l_exterieur')):
                m = bT & (T['statut'] == a) & (T['statut_adv'] == b) & (T['cote'] == cote) & (T['neutre'] == 0)
                ff[f'{S[a]}_contre_{S[b]}_{lieu}'] = case_equipe(T, m)
    d['face_a_face'] = ff
    gp = bT & (T['statut'] == 1) & (T['statut_adv'] == -1)
    d['gros_contre_petit_tous_lieux'] = case_equipe(T, gp)
    d['gros_contre_moyen_tous_lieux'] = case_equipe(T, bT & (T['statut'] == 1) & (T['statut_adv'] == 0))
    d['moyen_contre_petit_tous_lieux'] = case_equipe(T, bT & (T['statut'] == 0) & (T['statut_adv'] == -1))
    # le mené « lâche »-t-il ? seconde période réelle contre attendue (écart attendu / 2), équipe menée de 10+ à la pause
    lache = {}
    r2 = (T['marge'] - T['mt']) - T['E'] / 2
    r4 = (T['marge'] - T['q3']) - T['E'] / 4
    for nom, m in (('petit_mene_par_gros', (T['statut'] == -1) & (T['statut_adv'] == 1)),
                   ('petit_mene', T['statut'] == -1), ('moyen_mene', T['statut'] == 0), ('gros_mene', T['statut'] == 1),
                   ('outsider_net_mene', T['E'] <= -6), ('favori_net_mene', T['E'] >= 6), ('tous', np.ones(len(T['E']), dtype=bool))):
        mm = bT & m & ~np.isnan(T['E'])
        lache[nom] = {'mene_de_10_a_la_pause__2e_periode_vs_attendu': moy(r2[mm & (T['mt'] <= -10)]),
                      'mene_de_10_apres_3_quarts__dernier_quart_vs_attendu': moy(r4[mm & (T['q3'] <= -10)]),
                      'mene_de_10_a_la_pause__titulaires_vs_habitude': moy(T['dtit'][mm & (T['mt'] <= -10)]),
                      'mene_de_10_a_la_pause__victoires_pct': moy(100 * T['gagne'][mm & (T['mt'] <= -10)])}
    d['le_mene_lache_t_il'] = lache
    rot = {}
    for a in (1, 0, -1):
        for b in (1, 0, -1):
            rot[f'{S[a]}_contre_{S[b]}'] = rotation(T, bT & (T['statut'] == a) & (T['statut_adv'] == b))
    d['rotation_selon_statut'] = rot
    cle = bJ & (J['rang'] == 0)
    d['minutes_joueurs_cles'] = {
        f'{S[a]}_contre_{S[b]}': grappe(J, cle & (Tk('statut') == a) & (Tk('statut_adv') == b), J['y'], J['p'])
        for a in (1, -1) for b in (1, 0, -1)}
    av = bT & (T['statut'] == 1) & (T['statut_adv'] < 1)
    avant = av & (T['suivant_jours'] <= 4) & (T['suivant_gros'] == 1)
    d['gros_avant_un_gros_match'] = {
        'prochain_match_contre_un_gros_dans_4_jours': dict(case_equipe(T, avant), **rotation(T, avant)),
        'sinon': dict(case_equipe(T, av & ~avant), **rotation(T, av & ~avant))}
    for nom, st in (('gros', 1), ('moyen', 0), ('petit', -1)):
        q = bT & (T['statut'] == st) & (T['enj'] == 2)
        d[f'{nom}_deja_qualifie'] = dict(case_equipe(T, q), **rotation(T, q),
                                         minutes_joueurs_cles=grappe(J, cle & (Tk('statut') == st) & (Tk('enj') == 2), J['y'], J['p']))
    out['1_statut_des_clubs'] = d

    # ---- 2. écart attendu et scénario
    d = {}
    tr = np.array([tranche_ecart(e) if not np.isnan(e) else -1 for e in T['E']])
    fin = np.array([tranche_finale(e) for e in T['marge']])
    fav = bT & (T['E'] > 0)
    cal = {}
    for t, nom in enumerate(NOMS_TRANCHES):
        m = fav & (tr == t)
        c = case_equipe(T, m)
        if c['n'] >= MIN_CASE:
            p, g = np.clip(T['p'][m], 1e-6, 1 - 1e-6), T['gagne'][m]
            am = np.abs(T['marge'][m])
            c.update(log_loss=a3(float(np.mean(-np.log(np.where(g > 0, p, 1 - p))))),
                     ecart_erreur_absolue=moy(np.abs(T['marge'][m] - T['E'][m]))[:2],
                     ecart_final_moyen=a3(am.mean()),
                     fini_a_5_points_ou_moins_pct=moy(100.0 * (am <= 5))[:2],
                     fini_a_16_points_ou_plus_pct=moy(100.0 * (am >= 16))[:2],
                     fini_a_21_points_ou_plus_pct=moy(100.0 * (am >= 21))[:2],
                     prolongation_pct=moy(100.0 * T['prol'][m])[:2])
        cal[nom] = c
    d['fiabilite_du_pourcentage_selon_ecart_attendu'] = cal
    pr = {}
    for lo, hi in ((0.5, 0.55), (0.55, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.01)):
        pr[f'favori_annonce_{int(lo * 100)}_{min(100, int(hi * 100))}'] = case_equipe(T, bT & (T['p'] >= lo) & (T['p'] < hi) & (T['p'] > 0.5))
    d['fiabilite_par_pourcentage_annonce'] = pr
    ok = fav
    if ok.sum() > 50:
        r = float(np.corrcoef(np.abs(T['E'][ok]), np.abs(T['marge'][ok]))[0, 1])
        d['previsibilite_du_gros_ecart'] = {'correlation_ecart_attendu_ecart_final_absolus': a3(r), 'n': int(ok.sum())}
    trJ, finJ = tr[J['k']], fin[J['k']]
    jj = {}
    for t, nom in enumerate(NOMS_TRANCHES):
        for f_, cote in ((True, 'favori'), (False, 'outsider')):
            mk = bJ & (trJ == t) & ((J['E'] > 0) == f_)
            for rg, nr in enumerate(RANGS):
                jj[f'{nom}/{cote}/{nr}'] = case_joueurs(J, mk & (J['rang'] == rg), Q)
            jj[f'{nom}/{cote}/titulaires_du_jour_minutes'] = grappe(J, mk & (J['tit'] == 1), J['y'], np.ones(len(J['y'])))
            jj[f'{nom}/{cote}/remplacants_du_jour_minutes'] = grappe(J, mk & (J['tit'] == 0), J['y'], np.ones(len(J['y'])))
            mt_ = bT & (tr == t) & ((T['E'] > 0) == f_)
            jj[f'{nom}/{cote}/equipe'] = rotation(T, mt_)
        jj[f'{nom}/tous'] = case_joueurs(J, bJ & (trJ == t), Q)
    d['stats_joueurs_selon_ecart_attendu'] = jj if detail_joueurs else {k: v for k, v in jj.items() if k.endswith('/tous')}
    gt = {}
    for t, nom in enumerate(NOMS_FINALES):
        for g_, cote in ((1, 'vainqueur'), (0, 'perdant')):
            mk = bJ & (finJ == t) & (Tk('gagne') == g_)
            x = {nr: {'minutes_reel_sur_prevu': grappe(J, mk & (J['rang'] == rg), J['y'], J['p']),
                      'points_reel_sur_moyenne_saison': grappe(J, mk & (J['rang'] == rg), J['pts'], J['pts_saison']),
                      'minutes_dans_fourchette_pct': grappe(J, mk & (J['rang'] == rg), 100.0 * Q['dans_min'], np.ones(len(J['y'])))}
                 for rg, nr in enumerate(RANGS)}
            x['titulaires_du_jour_minutes'] = grappe(J, mk & (J['tit'] == 1), J['y'], np.ones(len(J['y'])))
            x['remplacants_du_jour_minutes'] = grappe(J, mk & (J['tit'] == 0), J['y'], np.ones(len(J['y'])))
            x['equipe'] = rotation(T, bT & (fin == t) & (T['gagne'] == g_))
            gt[f'ecart_final_{nom}/{cote}'] = x
    if detail_joueurs:
        d['garbage_time_selon_ecart_final_constate'] = gt
    out['2_ecart_attendu_et_scenario'] = d

    # ---- 3. calendrier et fatigue
    def bloc(m):
        return dict(case_equipe(T, bT & m), titulaires_minutes_vs_habitude=moy(T['dtit'][bT & m]),
                    minutes_joueurs_cles=grappe(J, cle & m[J['k']], J['y'], J['p']))
    rp, ra = T['repos'], T['repos_adv']
    d = {'repos_2_jours_ou_moins': bloc(rp <= 2), 'repos_3_jours': bloc(rp == 3), 'repos_4_a_6_jours': bloc((rp >= 4) & (rp <= 6)),
         'repos_7_a_9_jours': bloc((rp >= 7) & (rp <= 9)),
         'fatigue_contre_repose__2j_ou_moins_contre_4j_ou_plus': bloc((rp <= 2) & (ra >= 4)),
         'repose_contre_fatigue__4j_ou_plus_contre_2j_ou_moins': bloc((rp >= 4) & (ra <= 2)),
         'premier_match_d_une_double_journee': bloc(T['suivant_jours'] <= 2),
         'deuxieme_match_double_journee_a_l_exterieur': bloc((rp <= 2) & (T['cote'] == 1)),
         'deuxieme_match_double_journee_a_domicile': bloc((rp <= 2) & (T['cote'] == 0)),
         'deux_deplacements_de_suite_en_3_jours': bloc((rp <= 3) & (T['cote'] == 1) & (T['ext_prec'] == 1)),
         'visiteur_voyage_moins_de_800_km': bloc((T['cote'] == 1) & (T['km'] < 800) & (T['neutre'] == 0)),
         'visiteur_voyage_800_a_2000_km': bloc((T['cote'] == 1) & (T['km'] >= 800) & (T['km'] < VOYAGE_LONG) & (T['neutre'] == 0)),
         'visiteur_voyage_2000_km_et_plus': bloc((T['cote'] == 1) & (T['km'] >= VOYAGE_LONG) & (T['neutre'] == 0)),
         'visiteur_voyage_long_et_repos_2j_ou_moins': bloc((T['cote'] == 1) & (T['km'] >= VOYAGE_LONG) & (rp <= 2) & (T['neutre'] == 0)),
         'apres_prolongation_4_jours_ou_moins': bloc((T['prol_prec'] == 1) & (rp <= 4)),
         'apres_grosse_defaite_15_et_plus': bloc(T['marge_prec'] <= -15),
         'apres_grosse_victoire_15_et_plus': bloc(T['marge_prec'] >= 15),
         'apres_defaite_serree_3_ou_moins': bloc((T['marge_prec'] < 0) & (T['marge_prec'] >= -3))}
    out['3_calendrier_et_fatigue'] = d

    # ---- 4. enjeu (complément du 749)
    E_ = {0: 'elimination', 1: 'en_course', 2: 'qualifie', 3: 'elimine'}
    d = {}
    for a in (1, 2, 3):
        for b in (1, 2, 3):
            if a == b == 1:
                continue
            d[f'{E_[a]}_contre_{E_[b]}'] = bloc((T['enj'] == a) & (T['enj_adv'] == b))
    d['qualifie_tous_adversaires'] = bloc(T['enj'] == 2)
    d['elimine_tous_adversaires'] = bloc(T['enj'] == 3)
    d['derby_club_a_domicile'] = bloc((T['derby'] == 1) & (T['cote'] == 0))
    d['hors_derby_club_a_domicile'] = bloc((T['derby'] == 0) & (T['cote'] == 0) & (T['neutre'] == 0))
    d['revanche_apres_defaite_hors_elimination'] = bloc((T['rev'] == 1) & (T['ko'] == 0))
    d['revanche_apres_defaite_a_domicile_hors_elimination'] = bloc((T['rev'] == 1) & (T['ko'] == 0) & (T['cote'] == 0))
    d['revanche_apres_defaite_a_l_exterieur_hors_elimination'] = bloc((T['rev'] == 1) & (T['ko'] == 0) & (T['cote'] == 1))
    d['elimination_club_a_domicile'] = bloc((T['ko'] == 1) & (T['cote'] == 0) & (T['neutre'] == 0))
    d['elimination_favori'] = bloc((T['ko'] == 1) & (T['E'] > 0))
    d['elimination_apres_defaite_dans_la_serie'] = bloc((T['ko'] == 1) & (T['rev'] == 1))
    d['elimination_gros_contre_non_gros'] = bloc((T['ko'] == 1) & (T['statut'] == 1) & (T['statut_adv'] < 1))
    out['4_enjeu'] = d

    # ---- 5. domicile
    dom = (T['cote'] == 0) & (T['neutre'] == 0)
    d = {'ensemble': case_equipe(T, bT & dom), 'ecart_reel_moyen_a_domicile': moy(T['marge'][bT & dom])}
    aff = {}
    for lo, hi, nom in ((0, 3000, 'moins_de_3000'), (3000, 7000, '3000_a_7000'), (7000, 12000, '7000_a_12000'), (12000, 1e9, '12000_et_plus')):
        aff[nom] = case_equipe(T, bT & dom & (T['aff'] >= lo) & (T['aff'] < hi))
    d['selon_affluence_constatee'] = aff
    for nom, st in (('gros', 1), ('moyen', 0), ('petit', -1)):
        d[f'{nom}_a_domicile'] = case_equipe(T, bT & dom & (T['statut'] == st))
    out['5_domicile'] = d

    # ---- 6. autres angles
    d = {}
    hr = T['heure']
    d['heure_club_a_domicile'] = {nom: case_equipe(T, bT & dom & (hr >= lo) & (hr < hi)) for lo, hi, nom in
                                  ((0, 18.5, 'avant_18h30'), (18.5, 20, '18h30_a_20h'), (20, 20.75, '20h_a_20h45'), (20.75, 25, '20h45_et_apres'))}
    jours = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
    d['jour_club_a_domicile'] = {jours[k]: case_equipe(T, bT & dom & (T['jour'] == k)) for k in range(7)}
    d['mois_club_a_domicile'] = {nom: case_equipe(T, bT & dom & np.isin(T['mois'], ms)) for nom, ms in
                                 (('sept_oct_nov', (9, 10, 11)), ('dec_janv', (12, 1)), ('fev_mars', (2, 3)), ('avril_et_apres', (4, 5, 6, 7)))}
    d['serie_3_victoires_et_plus'] = bloc(T['serie'] >= 3)
    d['serie_5_victoires_et_plus'] = bloc(T['serie'] >= 5)
    d['serie_3_defaites_et_plus'] = bloc(T['serie'] <= -3)
    d['serie_5_defaites_et_plus'] = bloc(T['serie'] <= -5)
    d['retour_apres_pause_10_jours_et_plus'] = bloc(rp >= 10)
    d['retour_apres_pause_contre_equipe_en_rythme'] = bloc((rp >= 10) & (ra < 10))
    d['premier_match_de_la_saison'] = bloc(T['premier'] == 1)
    d['nouvel_entraineur_3_premiers_matchs'] = bloc(T['coach_neuf'] == 1)
    out['6_autres_angles'] = d
    return out


def domicile_long(T, comp, saisons_max, codes, noms):
    """Avantage du terrain par bloc de saisons (dont le huis clos 2020-21), par saison récente, et par club."""
    ic = COMPS.index(comp)
    dom = (T['comp'] == ic) & (T['cote'] == 0) & (T['neutre'] == 0)
    ext = (T['comp'] == ic) & (T['cote'] == 1) & (T['neutre'] == 0)
    blocs = {}
    for lo, hi, nom in ((2008, 2011, '2008-09_a_2011-12'), (2012, 2015, '2012-13_a_2015-16'), (2016, 2019, '2016-17_a_2019-20'),
                        (2020, 2020, '2020-21_huis_clos'), (2021, 2023, '2021-22_a_2023-24'), (2024, 2025, '2024-25_a_2025-26'),
                        (2021, 2021, '2021-22'), (2022, 2022, '2022-23'), (2023, 2023, '2023-24'), (2024, 2024, '2024-25'),
                        (2025, 2025, '2025-26')):
        if hi > saisons_max:
            continue
        m = dom & (T['saison'] >= lo) & (T['saison'] <= hi)
        c = case_equipe(T, m)
        c['ecart_reel_moyen'] = moy(T['marge'][m])[:2]
        blocs[nom] = c
    # par club : (résidu d'écart à domicile − à l'extérieur) / 2, clubs d'au moins 40 matchs à domicile
    r = T['marge'] - T['E']
    per = (T['saison'] >= 2008) & (T['saison'] <= saisons_max) & (T['saison'] != EP.EXCLUE) & ~np.isnan(r)
    clubs = []
    for k, code in enumerate(codes):
        a, b = r[dom & per & (T['club'] == k)], r[ext & per & (T['club'] == k)]
        if len(a) >= 40 and len(b) >= 40:
            et = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) / 2
            g = T['gagne'][dom & per & (T['club'] == k)]
            clubs.append({'club': noms.get(code, code), 'matchs_a_domicile': len(a), 'victoires_a_domicile_pct': a3(100 * g.mean()),
                          'avantage_propre_points': a3((a.mean() - b.mean()) / 2), 'et': a3(et)})
    clubs.sort(key=lambda x: -x['avantage_propre_points'])
    # persistance : l'avantage propre des 3 saisons d'avant annonce-t-il celui de la saison ?
    xs, ys = [], []
    for k in range(len(codes)):
        for s in range(2011, saisons_max + 1):
            if s == EP.EXCLUE:
                continue
            cur_d, cur_e = r[dom & (T['club'] == k) & (T['saison'] == s)], r[ext & (T['club'] == k) & (T['saison'] == s)]
            cur_d, cur_e = cur_d[~np.isnan(cur_d)], cur_e[~np.isnan(cur_e)]
            av = (T['club'] == k) & (T['saison'] >= s - 3) & (T['saison'] < s) & ~np.isnan(r)
            pd_, pe_ = r[dom & av], r[ext & av]
            if len(cur_d) >= 8 and len(cur_e) >= 8 and len(pd_) >= 15 and len(pe_) >= 15:
                xs.append((pd_.mean() - pe_.mean()) / 2)
                ys.append((cur_d.mean() - cur_e.mean()) / 2)
    pers = {'clubs_saisons': len(xs)}
    if len(xs) >= MIN_CASE:
        c = float(np.corrcoef(xs, ys)[0, 1])
        pers.update(correlation=a3(c), et=a3((1 - c * c) / math.sqrt(len(xs) - 1)))
    return {'par_periode': blocs, 'clubs_avantage_propre_le_plus_fort': clubs[:6], 'clubs_avantage_propre_le_plus_faible': clubs[-6:],
            'clubs_mesures': len(clubs), 'persistance_3_saisons_precedentes_vers_saison': pers}


# ------------------------------------------------------------------------------------------------- partie B : équipes
def ll_vec(q, y):
    q = np.clip(q, 1e-6, 1 - 1e-6)
    return -np.log(np.where(y > 0, q, 1 - q))


def gain_equipe(X, fam, comp, apprendre, mesurer, exclure=()):
    """b appris sur `apprendre`, gain de log loss (actuel − corrigé) mesuré sur `mesurer`, pour une compétition."""
    ic = COMPS.index(comp)
    base = (X['comp'] == ic) & ~np.isnan(X['z'])
    a = base & (X['saison'] >= apprendre[0]) & (X['saison'] <= apprendre[1])
    b = coefficient(X[fam][a], X['z'][a], X['y'][a])
    m = base & (X['saison'] >= mesurer[0]) & (X['saison'] <= mesurer[1])
    for s in exclure:
        m &= X['saison'] != s
    n = int(m.sum())
    if n < 2:
        return {'n': n, 'b': round(b, 4)}
    z, y, x = X['z'][m], X['y'][m], X[fam][m]
    d = ll_vec(1 / (1 + np.exp(-z)), y) - ll_vec(1 / (1 + np.exp(-(z + b * x))), y)
    return {'n': n, 'b': round(b, 4), 'gain': round(float(d.mean()), 5), 'erreur_type': round(float(d.std(ddof=1) / math.sqrt(n)), 5),
            'matchs_touches': int(np.sum(x != 0))}


def choisir_familles(X, comp):
    """Gain de validation de chaque famille (b appris sur 2008-09 → 2014-15) ; au plus 3, gain strictement positif."""
    val = {f: gain_equipe(X, f, comp, SOUS_APPRENDRE, VALIDATION) for f in FAMILLES}
    ordre = sorted(FAMILLES, key=lambda f: (-val[f].get('gain', -9), FAMILLES.index(f)))
    return val, [f for f in ordre if val[f].get('gain', -9) > 0][:MAX_FAMILLES]


def verdict_equipe(val, juge):
    return bool(juge.get('n', 0) >= SEUIL_N and juge.get('gain', -9) >= SEUIL_GAIN_EQUIPE
                and juge['gain'] > SEUIL_ET * juge['erreur_type'] and val.get('gain', -9) > 0)


# ------------------------------------------------------------------------------------------------- partie B : minutes
def cases_minutes(J):
    """Indice de case (rang × favori × tranche) de chaque joueur-match ; −1 si l'écart attendu est inconnu."""
    connu = ~np.isnan(J['E'])
    tr = np.array([tranche_ecart(e) if c else 0 for e, c in zip(J['E'], connu)])
    fav = (J['E'] > 0).astype(int)
    return np.where(connu, J['rang'] * 8 + fav * 4 + tr, -1), connu


def apprendre_tranches(J, masque, K):
    """Table {(rang, favori, tranche): facteur} apprise sur les joueurs-matchs du masque."""
    case, connu = cases_minutes(J)
    table = {}
    rap = np.where(J['p'] > 0, J['y'] / np.where(J['p'] > 0, J['p'], 1), 1.0)
    for rg in range(3):
        mr = masque & connu & (J['rang'] == rg)
        fr = mediane_ponderee(rap[mr], J['p'][mr])
        for fav in (0, 1):
            for t in range(4):
                mc = mr & (case == rg * 8 + fav * 4 + t)
                n = int(mc.sum())
                if not n or fr <= 0:
                    continue
                fc = mediane_ponderee(rap[mc], J['p'][mc])
                table[(RANGS[rg], bool(fav), t)] = 1 + (fc / fr - 1) * n / (n + K)
    return table


def apprendre_continu(J, masque):
    """Pentes {(rang, favori): a} : le a de la grille au plus petit total d'erreurs absolues (égalité : le plus proche de 0)."""
    connu = ~np.isnan(J['E'])
    g = np.minimum(np.abs(np.where(connu, J['E'], 0.0)), 20.0) / 10.0
    pentes = {}
    grille = sorted(GRILLE_A, key=lambda a: (abs(a), a))
    for rg in range(3):
        for fav in (0, 1):
            m = masque & connu & (J['rang'] == rg) & ((J['E'] > 0) == bool(fav))
            if not m.any():
                continue
            y, p, gg = J['y'][m], J['p'][m], g[m]
            best = None
            for a in grille:
                e = float(np.abs(y - p * (1 + a * gg)).sum())
                if best is None or e < best[0] - 1e-9:
                    best = (e, a)
            pentes[(RANGS[rg], bool(fav))] = best[1]
    return pentes


def facteurs(J, forme, modele):
    """Facteur de chaque joueur-match (vecteur) pour un modèle appris."""
    connu = ~np.isnan(J['E'])
    f = np.ones(len(J['y']))
    for a in np.nonzero(connu)[0]:
        rg, fav, e = RANGS[J['rang'][a]], J['E'][a] > 0, J['E'][a]
        f[a] = facteur_minutes_tranches(modele, rg, fav, e) if forme == 'tranches' else facteur_minutes_continu(modele, rg, fav, e)
    return f


def gain_minutes(J, f, masque):
    """Gain relatif d'erreur absolue moyenne (%), erreur type par match."""
    n = int(masque.sum())
    if n < 2:
        return {'n': n}
    a = np.abs(J['y'][masque] - J['p'][masque])
    b = np.abs(J['y'][masque] - J['p'][masque] * f[masque])
    _, inv = np.unique(J['i'][masque], return_inverse=True)
    d = np.bincount(inv, weights=a - b)
    et = d.std(ddof=1) * math.sqrt(len(d))
    return {'n': n, 'eam_actuelle': round(float(a.mean()), 4), 'eam_candidat': round(float(b.mean()), 4),
            'gain_pct': round(100 * float((a.sum() - b.sum()) / a.sum()), 3), 'erreur_type_pct': round(100 * float(et / a.sum()), 3)}


def verdict_minutes(val, juge):
    return bool(juge.get('n', 0) >= SEUIL_N and juge.get('gain_pct', -9) >= SEUIL_GAIN_MINUTES
                and juge['gain_pct'] > SEUIL_ET * juge['erreur_type_pct'] and val.get('gain_pct', -9) > 0)


def test_minutes_comp(J, comp, juger):
    ic = COMPS.index(comp)
    c = J['comp'] == ic
    per = lambda p: c & (J['saison'] >= p[0]) & (J['saison'] <= p[1])  # noqa: E731
    out = {}
    # tranches : K choisi sur la validation
    vals = {}
    for K in K_TRANCHES:
        vals[K] = gain_minutes(J, facteurs(J, 'tranches', apprendre_tranches(J, per(SOUS_APPRENDRE), K)), per(VALIDATION))
    K = max(K_TRANCHES, key=lambda k: (vals[k].get('gain_pct', -9), -k))
    out['tranches'] = {'K': K, 'validation': vals[K], 'validation_par_K': {str(k): v.get('gain_pct') for k, v in vals.items()}}
    pv = apprendre_continu(J, per(SOUS_APPRENDRE))
    out['continu'] = {'validation': gain_minutes(J, facteurs(J, 'continu', pv), per(VALIDATION))}
    if not juger:
        return out
    for forme in ('tranches', 'continu'):
        modele = apprendre_tranches(J, per(APPRENDRE), out[forme]['K']) if forme == 'tranches' else apprendre_continu(J, per(APPRENDRE))
        f = facteurs(J, forme, modele)
        o = out[forme]
        o['modele'] = {'/'.join(map(str, k)): round(float(v), 4) for k, v in sorted(modele.items())}
        o['juge'] = gain_minutes(J, f, per(JUGER))
        o['retenu'] = verdict_minutes(o['validation'], o['juge'])
        o['pour_information'] = {'2020-21_seule': gain_minutes(J, f, per((2020, 2020))), '2021-22_a_2025-26': gain_minutes(J, f, per(RECENT))}
    return out


# ------------------------------------------------------------------------------------------------- programme
def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    juger = '--sans-jugement' not in argv
    dossier = args[0] if args else os.path.join(ICI, 'brut')
    sortie = args[1] if len(args) > 1 else SORTIE
    M, T, J, X, info = preparer(dossier)
    print(f'{len(M)} matchs, {len(J["y"])} lignes de joueurs', flush=True)
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        RJ = json.load(f)['stats']
    Q = {'dans_min': dans_fourchette(RJ['minutes']['fourchettes'], J['p'], J['y']),
         'dans_pts': dans_fourchette(RJ['points']['fourchettes'], J['pts_748'], J['pts'])}
    noms = {}
    try:                                               # noms lisibles des clubs (dernier nom connu)
        for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
            for r in d.get('resultats') or []:
                noms[r.get('homecode')] = (r.get('hometeam') or '').title()
                noms[r.get('awaycode')] = (r.get('awayteam') or '').title()
    except (OSError, ValueError):
        pass

    lectures = {'apprentissage_2008-09_a_2019-20': APPRENDRE}
    if juger:
        lectures['recent_2021-22_a_2025-26'] = RECENT
        lectures['ensemble_hors_2020-21'] = (APPRENDRE[0], RECENT[1])
    A = {}
    for c in COMPS:
        A[c] = {}
        for nom, per in lectures.items():
            mT = (T['saison'] >= per[0]) & (T['saison'] <= per[1]) & (T['saison'] != EP.EXCLUE)
            mJ = (J['saison'] >= per[0]) & (J['saison'] <= per[1]) & (J['saison'] != EP.EXCLUE)
            A[c][nom] = descriptif(T, J, Q, c, mT, mJ, detail_joueurs=(nom == list(lectures)[-1]))
        A[c]['domicile_dans_le_temps'] = domicile_long(T, c, RECENT[1] if juger else APPRENDRE[1], info['codes'], noms)
        st = info['statuts'].get((c, 2026)) or {}
        A[c]['statuts_2026-27'] = {s: sorted(noms.get(k, k) for k, v in st.items() if v == s) for s in ('gros', 'moyen', 'petit')}
        nb = collections.Counter(v for (cc, s), d in info['statuts'].items() if cc == c and d and 2010 <= s <= 2025 for v in d.values())
        A[c]['clubs_saisons_par_statut_2010-11_a_2025-26'] = dict(nb)

    # ---- partie B
    B = {}
    for c in COMPS:
        val, choisies = choisir_familles(X, c)
        eq = {'validation_des_9_familles': val, 'familles_jugees': choisies, 'jugements': {}}
        print(f'{NOM_COMP[c]} — validation des familles :', {f: v.get('gain') for f, v in val.items()}, '→ jugées :', choisies, flush=True)
        if juger:
            for f in choisies:
                j = gain_equipe(X, f, c, APPRENDRE, JUGER)
                eq['jugements'][f] = {'validation': val[f], 'juge': j, 'retenu': verdict_equipe(val[f], j),
                                      'pour_information': {'2020-21_seule': gain_equipe(X, f, c, APPRENDRE, (2020, 2020)),
                                                           '2021-22_a_2025-26': gain_equipe(X, f, c, APPRENDRE, RECENT)}}
                print(f'  {f} : {j} → {"RETENU" if eq["jugements"][f]["retenu"] else "non retenu"}', flush=True)
        mi = test_minutes_comp(J, c, juger)
        for forme, o in mi.items():
            print(f'  minutes {forme} : validation {o["validation"].get("gain_pct")} % ± {o["validation"].get("erreur_type_pct")}'
                  + (f' ; jugé {o["juge"].get("gain_pct")} % ± {o["juge"].get("erreur_type_pct")} (n = {o["juge"].get("n")}) → '
                     f'{"RETENU" if o["retenu"] else "non retenu"}' if juger else ''), flush=True)
        B[c] = {'equipes': eq, 'minutes': mi}
    if not juger:
        print(json.dumps({c: A[c]['apprentissage_2008-09_a_2019-20'] for c in COMPS}, ensure_ascii=False)[:200])
        return A, B
    retenus = [f'{NOM_COMP[c]} : {f}' for c in COMPS for f, o in B[c]['equipes']['jugements'].items() if o['retenu']] + \
              [f'{NOM_COMP[c]} : minutes {f}' for c in COMPS for f, o in B[c]['minutes'].items() if o.get('retenu')]
    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 784,
           'regle': "descriptif (statut des clubs sur les 5 saisons précédentes, écart attendu, calendrier, enjeu, domicile, "
                    "autres angles), EuroLeague et EuroCup séparées, sans fuite du futur ; test : 9 familles d'ajustement du % "
                    "(un coefficient chacune), au plus 3 jugées par compétition (les meilleures sur la validation 2015-16 → "
                    "2019-20, gain > 0), et 2 ajustements des minutes selon l'écart attendu ; jugé UNE fois sur 2020-21 + "
                    "2021-22 → 2025-26 ; équipes retenues si ≥ 1000 matchs, gain ≥ 0,001 de log loss, > 3 erreurs types, "
                    "positif sur la validation ; minutes retenues si ≥ 1000 cas, gain d'EAM ≥ 0,5 %, > 3 erreurs types, "
                    "positif sur la validation ; rien n'est branché",
           'lecture': "cases équipe : n = matchs, vic = victoires réelles (%), ann = % annoncé par l'algo, diff = vic − ann "
                      "(points de %), diff_et = son erreur type, ecart = écart réel − écart attendu (points), ecart_et = "
                      "son erreur type ; listes [valeur, erreur type, n] ; une case de moins de 30 cas ne donne que n ; "
                      "« vs habitude » = écart à la moyenne de l'équipe sur ses matchs précédents de la saison ; les grands "
                      "tableaux joueurs ne sont donnés que pour la lecture d'ensemble",
           'limites': "championnats nationaux absents (repos et voyages = matchs européens seulement) ; voyages approchés par "
                      "pays (depuis 2023-24 les clubs israéliens reçoivent à l'étranger : leurs voyages sont faux) ; budgets "
                      "absents (statut = bilan des 5 saisons précédentes) ; les minutes ne sont prévues que pour les joueurs "
                      "qui ont joué ; affluence, titulaires et écart final sont constatés, pas connus avant le match",
           'notes': "mise au point avec --sans-jugement (période jugée ni calculée ni affichée) ; les candidats du test sont "
                    "choisis mécaniquement sur la validation, avant tout calcul sur la période jugée",
           'donnees': {'matchs': len(M), 'lignes_joueurs': int(len(J['y']))},
           'descriptif': {NOM_COMP[c]: A[c] for c in COMPS},
           'test': {NOM_COMP[c]: B[c] for c in COMPS},
           'retenus': retenus}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, separators=(',', ':'))
    print('retenus :', retenus or 'rien', '·', os.path.getsize(sortie), 'octets', flush=True)
    return 0


if __name__ == '__main__':
    r = main(sys.argv)
    sys.exit(0 if not isinstance(r, int) else r)
