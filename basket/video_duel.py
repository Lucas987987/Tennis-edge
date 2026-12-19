#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/video_duel.py — 1084 (19/12/2026, Lucas : « des vidéos verticales DUEL pour attirer l'attention sur X / Shorts /
Reels », exemple : « Ball vs Dončić : 28 points contre 42 »). LE DUEL DE DEUX JOUEURS, REJOUÉ À PARTIR DU VRAI MATCH.

Vidéo verticale 1080×1920 (Shorts, Reels, TikTok) et 1080×1350 (4:5, pour X), 30 images/s, ~30-40 s, son synthétisé.
Un jeu de combat stylisé ORIGINAL : deux athlètes inventés, une arène inventée, un HUD (barres d'énergie, ROUND, K.O.),
des impacts, de la poussière, des ondes de choc, des ralentis, des secousses de caméra.
1085 (19/12/2026, Lucas : « Il faut améliorer les personnages, qu'ils soient plus humains. ») : les combattants sont deux
ATHLÈTES HUMAINS STYLISÉS (dessin vectoriel en aplats ombrés, squelette articulé : garde, direct, crochet, coup de pied,
tir à 3 points en projectile, dunk, contre, touché, K.O. genou à terre puis au sol, bras levé du vainqueur), tirés d'UN
SEUL GABARIT GÉNÉRIQUE : mêmes corps, peau, coupe et visage simplifié pour les deux ; seuls changent les couleurs
d'équipe (maillot et short unis, bandeau, poignets), le numéro de maillot s'il est connu et le nom (texte). Tout le
dessin est dans basket/video_duel_scene.html ; ce module ne change pas (règle, montage, textes, son, rendu).
1086 (19/12/2026, Lucas : « C'est bien, est-ce qu'on peut améliorer encore ? Donne tout ce que tu peux. ») : une vraie
RÉALISATION, toujours fidèle au vrai jeu par jeu (la règle ci-dessous ne change pas) :
  - ce module calcule en plus, pour la scène : la VARIANTE de chaque geste (2 ou 3 par type d'attaque, jamais deux fois
    de suite la même pour le même joueur), le PLAN de caméra de chaque attaque (large, serré, gros plan + « impact frame »
    sur les 3 points et les dunks), le PANIER DÉCISIF (celui après lequel le gagnant n'est plus jamais rejoint : gel
    d'image + zoom de 0,8 s), les ÉTIQUETTES (« +2 », « CONTRE ! ») en file d'attente (jamais deux l'une sur l'autre :
    une seule par côté à la fois, les lancers francs d'affilée se cumulent « +2 LANCERS FRANCS »), les SOUS-TITRES courts
    tirés du jeu par jeu (« Q3 · Dončić enchaîne 11-0 », « Ball répond à 3 points »), un par un, passés au garde-fou ;
  - le son : impacts graves différents par type et par variante, souffles sur les gestes, foule qui gronde et rugit
    sur les séries, sirène de fin de quart, rythme original calé sur les rounds, montée avant le K.O. ; niveaux
    mesurés ici (BS.1770, ≈ −15 LUFS intégrés, crête ≤ −2 dBFS avant l'AAC, ≤ −1 dB vraie crête après) ;
  - le rendu : les scènes sont rendues en parallèle (2 ou 3 pages du navigateur, un fichier par scène, concat sans
    réencodage) ; une MINIATURE 1080×1920 (<sortie>/duel_<id>_cover.png) avec la verticale ;
  - fin : la fiche des stats animée, puis « QUI GAGNE LA REVANCHE ? » et gamesetalgo.com.
Le dessin (caméra, arène vivante, foule, écran géant, personnages plus vivants) est dans basket/video_duel_scene.html.
1087 (19/12/2026, Lucas : « peut-être que la caméra peut bouger autour des joueurs. Il y a moyen de faire mieux. ») :
--rendu 3d choisit la scène 3D basket/video_duel_scene3d.html (même scénario, mêmes textes, même son, mêmes formats ;
la caméra tourne autour de deux athlètes en volume) ; --rendu 2d (défaut) garde la scène 2D, inchangée.

LIMITES (Lucas, non négociables) : aucun personnage, costume, décor, effet signature ou nom d'une œuvre existante ;
aucune ressemblance avec un vrai joueur (ni photo, ni visage, ni silhouette imitée) ; aucun logo d'équipe ou de ligue,
aucune marque. Les noms des joueurs et les statistiques sont des FAITS (texte) ; les couleurs d'équipe sont en aplat.

RÈGLE DU DUEL (écrite avant le code ; c'est ce qui rend la vidéo honnête) :
  - Entrée : l'identifiant du match du site (NBA « N2026_… », Europe « E2026_… » / « U2026_… ») et deux joueurs (un de
    chaque équipe ; par défaut le MEILLEUR MARQUEUR de chaque équipe d'après la feuille finale du site, à égalité celui
    qui a joué le plus de minutes). Le match doit être TERMINÉ (statut « termine » et feuille finale présente).
  - Le duel REJOUE LE VRAI JEU PAR JEU, dans l'ordre : chaque panier d'un des deux joueurs est une attaque sur l'autre :
      lancer franc réussi → petite étincelle (1 pt) ; panier à 2 points → coup (2 pts) ; panier à 3 points → projectile
      d'énergie (3 pts) ; dunk (si le jeu par jeu le dit) → coup puissant (2 pts) ; contre d'un des deux joueurs (si le
      jeu par jeu le dit) → coup puissant, 0 point.
    Le compteur de points de chacun monte à chaque panier ; sa barre d'énergie baisse des points marqués par l'autre
    (barre = 1 − points de l'adversaire / plus gros total des deux) : celle du perdant est vide au dernier panier du
    gagnant ; le K.O. tombe à la sirène finale (DOUBLE K.O. en cas d'égalité).
  - La SOMME DES POINTS DU JEU PAR JEU DOIT ÉGALER LES POINTS DE LA FEUILLE FINALE pour chacun des deux joueurs, sinon
    pas de vidéo (jeu par jeu incomplet : on ne montre pas un duel faux).
  - Chaque quart-temps est un ROUND (prolongation : ROUND 5 « PROLONGATION »), en accéléré ; le chrono du HUD passe
    exactement par le vrai chrono de chaque panier.
  - LE RALENTI : la plus grosse série d'un des deux joueurs (le plus de points d'affilée sans panier de l'autre, la plus
    récente à égalité), si elle fait au moins 6 points : son plus gros coup (le dernier panier à 3 points ou dunk de la
    série, sinon son dernier panier) est rejoué au ralenti, avec le bandeau « SÉRIE 9-0 ».
    Sinon, le dernier panier à 3 points ou dunk du gagnant, au ralenti sans bandeau de série. Sinon, pas de ralenti.
  - Fin : « K.O. » pour celui qui a le plus marqué, puis la ligne de stats de chacun (points, rebonds, passes de la
    feuille finale) et ce que l'algo ATTENDAIT pour chacun (« l'algo attendait 31,5 pts ») : la projection de points
    PUBLIÉE AVANT LE MATCH, lue dans le suivi figé du site (site/algo/nba_suivi.json, site/algo/basket_suivi.json :
    basket/projections_suivi.py), jamais recalculée ici ; sans projection publiée et figée avant le début : rien.
  - Accroche dès la première image : « {gagnant} vs {perdant} : qui a gagné le duel ? ». Écran de fin gamesetalgo.com.
  - Aucun %, aucun prix, aucun conseil : chaque texte passe le garde-fou des posts (basket/post_offerts.MOTS_INTERDITS)
    et le refus du signe %.
  - 1086 : LE PANIER DÉCISIF (si le duel a un gagnant) : le premier panier du gagnant après lequel il mène jusqu'au
    bout (il n'est plus jamais rejoint) ; s'il est déjà rejoué au ralenti, pas de gel. Gel d'image de 0,8 s à l'impact.
  - Durée : intro 2,6 s, rounds, ralenti 2,3 s, gel 0,8 s, K.O. 3 s, stats 4,6 s, fin 2,6 s ; les durées des attaques sont mises à
    l'échelle (entre ×0,55 et ×1,5) pour que la vidéo dure entre 30 et 38 s (au-delà seulement si le match a
    énormément de paniers des deux joueurs : l'échelle ne descend pas sous ×0,55).

Données : la feuille finale et les projections du site (site/algo/nba.json ou basket.json, et leur suivi, au coffre
R2 avec --coffre) ; le jeu par jeu : NBA = résumé ESPN du match (« plays », comme basket/nba/collecte_pbp_nba.py), à
défaut le jeu par jeu déjà collecté (basket/nba/brut/pbp/) ; Europe = PlayByPlay officiel (comme basket/collecte_pbp.py),
à défaut basket/brut/pbp_<saison>.json.gz. --pbp FICHIER : un résumé ESPN ou un PlayByPlay déjà téléchargé (essai).

Journal (public) : jamais de nom ni de chiffre de joueur ; le brouillon X va dans un fichier, envoyé sur le Telegram
privé par --envoyer-brouillon.

Usage :
  python basket/video_duel.py --match N2026_401… [--joueur1 N:…] [--joueur2 N:…] [--coffre | --source … --nba …
         --suivi … --suivi-nba …] [--pbp FICHIER] [--sortie videos] [--sans-x] [--sans-son] [--apercu 1.0,8.5]
         [--rendu 2d|3d]
  python basket/video_duel.py --envoyer-brouillon videos/duel_<id>_brouillon.json
Sorties : <sortie>/duel_<id>.mp4, <sortie>/duel_<id>_x.mp4, <sortie>/duel_<id>_cover.png (1086), <sortie>/duel_<id>_brouillon.json.
"""
import argparse
import asyncio
import base64
import glob
import gzip
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(ICI, 'nba'), os.path.join(RACINE, 'scripts')):
    if _d not in sys.path:
        sys.path.insert(0, _d)

PAQUET = 1086
IPS = 30
FORMATS = {'vertical': (1080, 1920), 'x': (1080, 1350)}
PERIODE = {'N': 720, 'E': 600, 'U': 600}
PROLONGATION = 300
SITE = 'https://gamesetalgo.com'
UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo duel basket ; lecture seule)', 'Accept': 'application/json'}
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={}'
EUROLEAGUE = 'https://live.euroleague.net/api/PlayByPlay?gamecode={g}&seasoncode={s}'
# montage (secondes de vidéo) — voir la règle en tête du module
INTRO, BANNIERE, FIN_ROUND, RALENTI, KO, CARTE, FIN = 2.6, 1.05, 0.8, 2.3, 3.0, 4.6, 2.6
SLOT = {'lf': 0.34, '2': 0.62, '3': 0.82, 'dunk': 0.92, 'contre': 0.78}
IMPACT = {'lf': 0.17, '2': 0.30, '3': 0.50, 'dunk': 0.52, 'contre': 0.34}    # instant du coup dans son créneau
ROUND_VIDE = 1.0
DUREE_MIN, DUREE_MAX = 30.0, 38.0
ECHELLE_MIN, ECHELLE_MAX = 0.55, 1.5
SERIE_MIN = 6
RALENTI_AVANT, RALENTI_APRES = 0.45, 0.45                                 # le geste rejoué autour du coup
# 1086 (19/12/2026, Lucas : « Donne tout ce que tu peux. ») : variantes des gestes, plans, gel, étiquettes, sous-titres
GEL = 0.8                                                                  # gel d'image sur le panier décisif
VARIANTES = {'2': ('direct', 'crochet', 'pied'), '3': ('tir', 'recul', 'suspension'), 'dunk': ('marteau', 'moulin', 'envol'),
             'lf': ('pichenette', 'paume'), 'contre': ('gifle', 'deux_mains')}
PLANS = {'lf': 'large', '2': 'serre', '3': 'gros', 'dunk': 'gros', 'contre': 'serre'}
ETIQUETTE = {'lf': 'LANCER FRANC', '2': '2 POINTS', '3': '3 POINTS', 'dunk': 'DUNK !', 'contre': 'CONTRE !'}
DUREE_ETIQUETTE = 0.62
ST_MIN, ST_MAX = 0.9, 2.2                                                  # durée d'un sous-titre (s)
LUFS_CIBLE, CRETE_DB = -15.0, -2.0                                         # niveaux (crête −2 dBFS : l'AAC la fait remonter d'environ 1 dB)
# couleurs d'équipe en aplat (faits publics ; aucun logo) — NBA : (principale, secondaire[, autre]) ; le résumé ESPN du
# match, quand il est lu, donne les siennes et passe avant
COULEURS_NBA = {
    'ATL': ('#E03A3E', '#C1D32F'), 'BKN': ('#111111', '#FFFFFF'), 'BOS': ('#007A33', '#BA9653'), 'CHA': ('#1D1160', '#00788C'),
    'CHI': ('#CE1141', '#111111'), 'CLE': ('#860038', '#FDBB30'), 'DAL': ('#00538C', '#B8C4CA'), 'DEN': ('#0E2240', '#FEC524'),
    'DET': ('#C8102E', '#1D42BA'), 'GS': ('#1D428A', '#FFC72C'), 'HOU': ('#CE1141', '#C4CED4'), 'IND': ('#002D62', '#FDBB30'),
    'LAC': ('#C8102E', '#1D428A'), 'LAL': ('#552583', '#FDB927'), 'MEM': ('#5D76A9', '#F5B112'), 'MIA': ('#98002E', '#F9A01B'),
    'MIL': ('#00471B', '#EEE1C6'), 'MIN': ('#0C2340', '#78BE20', '#236192'), 'NO': ('#0C2340', '#C8102E', '#85714D'),
    'NY': ('#006BB6', '#F58426'), 'OKC': ('#007AC1', '#EF3B24'), 'ORL': ('#0077C0', '#C4CED4'), 'PHI': ('#006BB6', '#ED174C'),
    'PHX': ('#1D1160', '#E56020'), 'POR': ('#E03A3E', '#111111'), 'SA': ('#C4CED4', '#111111'), 'SAC': ('#5A2D81', '#63727A'),
    'TOR': ('#CE1141', '#111111'), 'UTAH': ('#4B2E83', '#FFFFFF'), 'WSH': ('#002B5C', '#E31837')}
CHARTE = (('#0E3A55', '#2EE6FF'), ('#4A1033', '#FF4FAE'))               # Europe, ou sans couleur connue : la charte du site
# 1087 (19/12/2026, Lucas : « la caméra peut bouger autour des joueurs ») : la page de la scène selon le rendu choisi
PAGES = {'2d': 'basket/video_duel_scene.html', '3d': 'basket/video_duel_scene3d.html'}
INTERDITS_OEUVRES = ('dragon ball', 'kamehameha', 'saiyan', 'goku', 'vegeta', 'street fighter', 'mortal kombat', 'tekken',
                     'hadouken', 'naruto', 'one piece')
# 1087 (19/12/2026, Lucas : l'EuroLeague « et le reste des matchs ») — EUROPE. Le PlayByPlay officiel donne les paniers
# en 2FGM / 3FGM / FTM, les contres en FV (le contreur) et AG (le tir rejeté) ; certaines saisons de l'API distinguent
# aussi le dunk (DUNK) et le lay-up réussi (LAYUPMD) : ce sont des paniers à 2 points (DUNK = coup puissant).
PLAYTYPE_PANIERS_1087 = ('DUNK', 'LAYUPMD')
# Couleurs principales des clubs d'EuroLeague et d'EuroCup 2026-27 (codes du PlayByPlay et du site), des faits publics
# rendus en APLATS seulement (aucun logo, aucun motif) ; un club absent de la table prend la charte du site (cyan/rose).
COULEURS_EUROPE_1087 = {
    # EuroLeague
    'ASV': ('#00843D', '#111111'), 'BAR': ('#A50044', '#004D98'), 'BAS': ('#004B93', '#C8102E'), 'BES': ('#111111', '#FFFFFF'),
    'HTA': ('#E30613', '#FFFFFF'), 'IST': ('#003A70', '#E4002B'), 'MAD': ('#FFFFFF', '#3F2A7A', '#FEBE10'),
    'MIL': ('#E2001A', '#FFFFFF'), 'MUN': ('#DC052D', '#0066B2'), 'OLY': ('#E2001A', '#FFFFFF'), 'PAM': ('#F28C00', '#111111'),
    'PAN': ('#007A3D', '#FFFFFF'), 'PAR': ('#111111', '#FFFFFF'), 'PRS': ('#111111', '#FFFFFF'), 'RED': ('#D50032', '#FFFFFF'),
    'TEL': ('#FFD200', '#0038A8'), 'ULK': ('#FFED00', '#002D72'), 'VIR': ('#111111', '#FFFFFF'), 'ZAL': ('#006A44', '#FFFFFF'),
    # EuroCup (les clubs dont la couleur principale est sûre ; les autres : la charte)
    'ARI': ('#FFD400', '#111111'), 'PAO': ('#111111', '#FFFFFF'), 'BUD': ('#0057A8', '#FFFFFF'), 'BUR': ('#005BAC', '#FFFFFF'),
    'JER': ('#E30613', '#FFFFFF'), 'VNC': ('#7A1F2B', '#F2A900'), 'ULM': ('#F39200', '#00205B'), 'WRO': ('#00843D', '#FFFFFF'),
    'LJU': ('#00843D', '#FFFFFF'), 'NAP': ('#0073CF', '#FFFFFF')}


class ErreurDuel(Exception):
    """Un duel impossible : le message ne contient ni nom ni chiffre de joueur (il peut aller au journal public)."""


# ------------------------------------------------------------------------------------------------- petits outils
def graine(mid):
    return int(hashlib.sha256(str(mid).encode()).hexdigest()[:8], 16)


def cle_joueur(pid):
    """« N:3945274 », « 3945274 », « E:P003469 », « P003469 », « 003469 » → une clé comparable."""
    s = str(pid or '').strip().upper().split(':')[-1].strip()
    s = s[1:] if s.startswith('P') and s[1:].isdigit() else s
    return s.lstrip('0') or ('0' if s else '')


def sans_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s or '')) if unicodedata.category(c) != 'Mn').lower()


def secondes(chrono):
    """Chrono restant de la période : « 7:42 », « 07:42 », « 45.2 » (ESPN sous la minute) → secondes ; None si vide."""
    s = str(chrono or '').strip()
    m = re.fullmatch(r'(\d{1,2}):(\d{2})(?:\.\d+)?', s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.fullmatch(r'(\d{1,2})(?:\.(\d+))?', s)
    if m:
        return float(s)
    return None


def chrono_txt(sec):
    sec = max(0, int(math.ceil(float(sec) - 1e-9)))
    return f'{sec // 60}:{sec % 60:02d}'


def virgule(x):
    """31.5 → « 31,5 » ; 24.0 → « 24 »."""
    v = round(float(x), 1)
    return (f'{v:.0f}' if abs(v - round(v)) < 1e-9 else f'{v:.1f}').replace('.', ',')


def duree_periode(comp, q):
    return PERIODE.get(comp, 600) if q <= 4 else PROLONGATION


def ecoule(comp, q, reste):
    """Secondes de jeu écoulées depuis le début du match."""
    avant = sum(duree_periode(comp, k) for k in range(1, q))
    return avant + duree_periode(comp, q) - (reste or 0)


# ------------------------------------------------------------------------------------------------- garde-fou des textes
def mots_refuses(texte):
    """Les mots refusés d'un texte : ceux des posts (basket/post_offerts.MOTS_INTERDITS), le signe %, un prix, une
    œuvre existante. Liste vide = le texte peut partir."""
    import post_offerts as PO
    t = str(texte or '')
    out = list(PO.mots_interdits(t))
    if '%' in t:
        out.append('%')
    if re.search(r'[€$£]|\b\d+(?:[.,]\d+)?\s*(?:euros?|dollars?)\b', t, re.I):
        out.append('prix')
    low = sans_accents(t)
    out += [w for w in INTERDITS_OEUVRES if w in low]
    return out


def garde_fou(textes):
    """Lève ErreurDuel si un des textes contient un mot refusé (le message ne cite pas le texte)."""
    for t in textes:
        if mots_refuses(t):
            raise ErreurDuel('texte refusé par le garde-fou (mot interdit, %, prix ou œuvre existante)')


# ------------------------------------------------------------------------------------------------- le match et les joueurs
def charger_json(chemin):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return {}


def matchs(docs):
    return [m for d in docs for m in ((d or {}).get('matchs') or []) if isinstance(m, dict)]


def termine(m):
    return (m.get('statut') == 'termine' and isinstance(m.get('pd'), (int, float)) and isinstance(m.get('pe'), (int, float))
            and any(isinstance(j.get('r'), list) and len(j['r']) > 1 for c in ('dom', 'ext') for j in (m.get('joueurs') or {}).get(c) or []))


def trouver_match(docs, mid=''):
    """Le match demandé ; vide : le dernier match terminé (début le plus récent ; la NBA d'abord à égalité)."""
    M = matchs(docs)
    if mid:
        return next((m for m in M if str(m.get('id')) == mid), None)
    T = [m for m in M if termine(m)]
    return max(T, key=lambda m: (str(m.get('debut') or ''), m.get('comp') == 'N'), default=None)


def _n(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def joueurs(m):
    """[{camp, id, nom, pts, reb, pas, min}] des joueurs de la feuille finale du site (r : les 18 valeurs de l'Europe)."""
    out = []
    for camp in ('dom', 'ext'):
        for k, j in enumerate((m.get('joueurs') or {}).get(camp) or []):
            r = j.get('r') if isinstance(j.get('r'), list) else []
            if len(r) < 12 or not j.get('id'):
                continue
            out.append({'camp': camp, 'id': str(j['id']), 'nom': str(j.get('nom') or ''), 'min': _n(r[0]) or 0.0,
                        'pts': int(_n(r[1]) or 0), 'reb': None if _n(r[10]) is None else int(r[10]),
                        'pas': None if _n(r[11]) is None else int(r[11]), 'rang': k})
    return out


def choix_defaut(m):
    """Le meilleur marqueur de chaque équipe (feuille finale) ; à égalité, le plus de minutes, puis l'ordre du site."""
    J = joueurs(m)
    out = []
    for camp in ('dom', 'ext'):
        L = [j for j in J if j['camp'] == camp]
        if not L:
            raise ErreurDuel('feuille finale incomplète : un joueur manque pour une des deux équipes')
        out.append(sorted(L, key=lambda j: (-j['pts'], -j['min'], j['rang']))[0])
    return out


def resoudre(m, demande):
    """Un joueur du match : identifiant (« N:3945274 », « 3945274 ») ou morceau de nom (sans accents ni casse)."""
    J = joueurs(m)
    d = str(demande or '').strip()
    if not d:
        return None
    k = cle_joueur(d)
    x = next((j for j in J if cle_joueur(j['id']) == k), None)
    if x:
        return x
    s = sans_accents(d)
    L = [j for j in J if s and s in sans_accents(j['nom'])]
    if len(L) == 1:
        return L[0]
    raise ErreurDuel('joueur demandé introuvable (ou ambigu) dans la feuille du match')


def choisir_joueurs(m, j1='', j2=''):
    """(joueur de gauche, joueur de droite) : un de chaque équipe, gauche = domicile ; par défaut les meilleurs marqueurs."""
    d = choix_defaut(m)
    a, b = resoudre(m, j1), resoudre(m, j2)
    for x in (a, b):
        if x:
            d[0 if x['camp'] == 'dom' else 1] = x
    if a and b and a['camp'] == b['camp']:
        raise ErreurDuel('les deux joueurs du duel doivent être dans deux équipes différentes')
    return d


def projection_publiee(suivi, m, j):
    """La projection de points PUBLIÉE avant le match (suivi figé : basket/projections_suivi.py), ou None.
    Avant la notation : suivi[id]['joueurs'][id joueur]['points'][0] ; après : le résumé [[nom, valeur, bas, haut, réel]]
    des 3 plus attendus (lu par le nom). Rien si la projection a été figée après le début du match."""
    x = (suivi or {}).get(str(m.get('id'))) if isinstance(suivi, dict) else None
    if not isinstance(x, dict):
        return None
    debut = str(x.get('debut') or m.get('debut') or '')
    for cle_fige in ('joueurs_fige_le', 'fige_le'):
        fige = str(x.get(cle_fige) or '')
        if fige and debut and fige >= debut:
            return None
    P = x.get('joueurs') if isinstance(x.get('joueurs'), dict) else {}
    for pid, p in P.items():
        if cle_joueur(pid) == cle_joueur(j['id']) and isinstance(p, dict):
            v = p.get('points')
            if isinstance(v, list) and v and _n(v[0]) is not None:
                return round(float(v[0]), 1)
    for z in x.get('resume') or []:
        if isinstance(z, list) and len(z) >= 2 and _n(z[1]) is not None and sans_accents(z[0]) == sans_accents(j['nom']):
            return round(float(z[1]), 1)
    return None


# ------------------------------------------------------------------------------------------------- le jeu par jeu
def reduire_espn(j):
    """Résumé ESPN → {'nba', L (format de basket/nba/collecte_pbp_nba.reduire), types, numeros, couleurs} ou None."""
    import collecte_pbp_nba as CP
    types = {}
    r = CP.reduire(j, types)
    if not r:
        return None
    num, coul = {}, {}
    for eq in ((j.get('boxscore') or {}).get('players') or []):
        for bloc in (eq or {}).get('statistics') or []:
            for a in (bloc or {}).get('athletes') or []:
                at = (a or {}).get('athlete') or {}
                if at.get('id') is not None and str(at.get('jersey') or '').strip().isdigit():
                    num[str(at['id'])] = str(at['jersey']).strip()
    try:
        for c in ((j.get('header') or {}).get('competitions') or [{}])[0].get('competitors') or []:
            t = (c or {}).get('team') or {}
            cote = {'home': 'dom', 'away': 'ext'}.get((c or {}).get('homeAway'))
            L = [('#' + str(t.get(k)).strip('#')) for k in ('color', 'alternateColor') if re.fullmatch(r'#?[0-9A-Fa-f]{6}', str(t.get(k) or ''))]
            if cote and L:
                coul[cote] = L
    except (AttributeError, IndexError, TypeError):
        pass
    return {'genre': 'nba', 'L': r['j'], 'types': types, 'numeros': num, 'couleurs': coul}


def reduire_euroleague(j):
    """PlayByPlay officiel → {'europe', L : [[quart, chrono, équipe, joueur, type, points A, points B, info]], numeros}."""
    if not isinstance(j, dict):
        return None
    import collecte_pbp as CPE
    out, num = [], {}
    q_ot = 5                                    # plusieurs prolongations dans le même tableau : une de plus après chaque EP
    for cle, q in CPE.QUARTS:
        for e in j.get(cle) or []:
            if not isinstance(e, dict):
                continue
            qq = q_ot if q == 5 else q
            pid = str(e.get('PLAYER_ID') or '').strip()
            out.append([qq, str(e.get('MARKERTIME') or '').strip(), str(e.get('CODETEAM') or '').strip(), pid,
                        str(e.get('PLAYTYPE') or '').strip(), e.get('POINTS_A'), e.get('POINTS_B'), str(e.get('PLAYINFO') or '')[:40]])
            if pid and str(e.get('DORSAL') or '').strip().isdigit():
                num[pid] = str(e['DORSAL']).strip()
            if q == 5 and str(e.get('PLAYTYPE') or '').strip() == 'EP':
                q_ot += 1
    return {'genre': 'europe', 'L': out, 'numeros': num, 'couleurs': {}} if out else None


def _get(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def pbp_stocke(m):
    """Le jeu par jeu déjà collecté dans le dépôt (NBA : basket/nba/brut/pbp/ ; Europe : basket/brut/pbp_<saison>)."""
    mid = str(m.get('id') or '')
    x = re.fullmatch(r'([EUN])(20\d\d)_(\d+)', mid)
    if not x:
        return None
    if x.group(1) == 'N':
        for f in sorted(glob.glob(os.path.join(ICI, 'nba', 'brut', 'pbp', f'NBA{x.group(2)}_*.json.gz')), reverse=True):
            try:
                with gzip.open(f, 'rt', encoding='utf-8') as fh:
                    d = json.load(fh)
            except (OSError, ValueError):
                continue
            g = (d.get('matchs') or {}).get(x.group(3))
            if g and g.get('j'):
                return {'genre': 'nba', 'L': g['j'], 'types': d.get('types') or {}, 'numeros': {}, 'couleurs': {}}
        return None
    try:
        with gzip.open(os.path.join(ICI, 'brut', f'pbp_{x.group(1)}{x.group(2)}.json.gz'), 'rt', encoding='utf-8') as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    L = (d.get('matchs') or {}).get(x.group(3))
    return {'genre': 'europe', 'L': L, 'numeros': {}, 'couleurs': {}} if L else None


def lire_pbp(m, fichier='', reseau=True):
    """Le jeu par jeu du match : fichier donné, sinon la source publique (réseau), sinon celui du dépôt."""
    mid = str(m.get('id') or '')
    if fichier:
        j = charger_json(fichier)
        return reduire_espn(j) if (isinstance(j, dict) and 'plays' in j) else reduire_euroleague(j)
    x = re.fullmatch(r'([EUN])(20\d\d)_(\d+)', mid)
    if reseau and x:
        try:
            if x.group(1) == 'N':
                r = reduire_espn(_get(ESPN.format(x.group(3))))
            else:
                r = reduire_euroleague(_get(EUROLEAGUE.format(g=x.group(3), s=x.group(1) + x.group(2))))
            if r:
                return r
        except Exception as e:  # noqa: BLE001 — repli sur le jeu par jeu du dépôt
            print('::warning::jeu par jeu en ligne illisible :', type(e).__name__)
    return pbp_stocke(m)


TIRS_ESPN = re.compile(r'shot|layup|dunk|jumper|hook|tip|fadeaway|finger roll|alley oop|bank', re.I)


def evenements(P):
    """Jeu par jeu réduit → [{q, reste, pid, genre ('lf','2','3','dunk','contre'), pts, victime}] (paniers et contres)."""
    out = []
    if not P or not P.get('L'):
        return out
    if P['genre'] == 'nba':
        types = P.get('types') or {}
        dernier = None
        for e in P['L']:
            if not isinstance(e, list) or len(e) < 6:
                continue
            q = int(e[0] or 0)
            if q < 1:
                continue
            reste = secondes(e[1])
            reste = dernier if reste is None else reste
            dernier = reste
            ids = [str(i) for i in (e[3] or [])]
            texte = str(types.get(str(e[4])) or '')
            pts = int(e[5] or 0)
            if pts > 0 and ids:
                g = 'lf' if pts == 1 or 'free throw' in texte.lower() else ('3' if pts == 3 else ('dunk' if 'dunk' in texte.lower() else '2'))
                out.append({'q': q, 'reste': reste, 'pid': ids[0], 'genre': g, 'pts': pts})
            elif pts == 0 and len(ids) >= 2 and TIRS_ESPN.search(texte) and 'free throw' not in texte.lower():
                out.append({'q': q, 'reste': reste, 'pid': ids[1], 'genre': 'contre', 'pts': 0, 'victime': ids[0]})   # [tireur, contreur]
        return out
    L = [e for e in P['L'] if isinstance(e, list) and len(e) >= 5]
    dernier = None
    rejets = []
    for e in L:
        q = int(e[0] or 0)
        if q < 1:
            continue
        reste = secondes(e[1])
        reste = dernier if reste is None else reste
        dernier = reste
        ty, pid = str(e[4]).strip(), str(e[3] or '').strip()
        info = str(e[7] if len(e) > 7 else '').lower()
        if not pid:
            continue
        if ty in PLAYTYPE_PANIERS_1087:              # 1087 : DUNK / LAYUPMD (2 points) quand l'API les distingue
            info = 'dunk' if ty == 'DUNK' else info
            ty = '2FGM'
        if ty in ('2FGM', '3FGM', 'FTM'):
            g = {'2FGM': '2', '3FGM': '3', 'FTM': 'lf'}[ty]
            if g == '2' and 'dunk' in info:
                g = 'dunk'
            out.append({'q': q, 'reste': reste, 'pid': pid, 'genre': g, 'pts': {'2': 2, 'dunk': 2, '3': 3, 'lf': 1}[g]})
        elif ty == 'FV':
            out.append({'q': q, 'reste': reste, 'pid': pid, 'genre': 'contre', 'pts': 0, 'victime': None})
        elif ty == 'AG':
            rejets.append((q, reste, pid))
    for x in out:                                   # le contré : le « tir rejeté » (AG) du même quart, à 3 s au plus
        if x['genre'] == 'contre':
            c = [r for r in rejets if r[0] == x['q'] and r[1] is not None and x['reste'] is not None and abs(r[1] - x['reste']) <= 3]
            if c:
                x['victime'] = c[0][2]
    return out


def attaques(evs, j1, j2, comp='N'):
    """Les attaques du duel, dans l'ordre du match : [{qui (0 gauche, 1 droite), genre, pts, q, reste, chrono, cumul}]."""
    k = [cle_joueur(j1['id']), cle_joueur(j2['id'])]
    L = []
    for i, e in enumerate(evs):
        c = cle_joueur(e['pid'])
        if c not in k:
            continue
        L.append(dict(e, qui=k.index(c), i=i))
    L.sort(key=lambda a: (a['q'], -(a['reste'] if a['reste'] is not None else 0), a['i']))
    cum = [0, 0]
    out = []
    for a in L:
        cum[a['qui']] += a['pts']
        x = {'qui': a['qui'], 'genre': a['genre'], 'pts': a['pts'], 'q': a['q'],
             'reste': float(a['reste'] if a['reste'] is not None else 0), 'cumul': list(cum)}
        x['chrono'] = chrono_txt(x['reste'])
        x['ecoule'] = ecoule(comp, a['q'], x['reste'])
        out.append(x)
    return out


def verifier_points(att, j1, j2):
    """La somme des points du jeu par jeu = les points de la feuille finale, pour chacun ; sinon ErreurDuel."""
    s = [sum(a['pts'] for a in att if a['qui'] == k) for k in (0, 1)]
    if s != [j1['pts'], j2['pts']]:
        raise ErreurDuel('jeu par jeu incomplet : ses points ne font pas ceux de la feuille finale (pas de duel faux)')
    return s


# ------------------------------------------------------------------------------------------------- le montage
def series(att):
    """Les séries : paniers d'affilée d'un même joueur sans panier de l'autre (les contres ne coupent rien)."""
    out, cur = [], None
    for i, a in enumerate(att):
        if a['pts'] <= 0:
            continue
        if cur and cur['qui'] == a['qui']:
            cur['pts'] += a['pts']
            cur['fin'] = i
        else:
            cur = {'qui': a['qui'], 'pts': a['pts'], 'debut': i, 'fin': i}
            out.append(cur)
    return out


def choix_ralenti(att, gagnant):
    """(indice de l'attaque rejouée au ralenti, série ou None) — règle en tête du module."""
    S = series(att)
    if S:
        b = max(S, key=lambda s: (s['pts'], s['fin']))
        if b['pts'] >= SERIE_MIN:
            gros = [i for i in range(b['debut'], b['fin'] + 1) if att[i]['qui'] == b['qui'] and att[i]['genre'] in ('3', 'dunk')]
            return (gros[-1] if gros else b['fin']), b
    if gagnant is not None:
        L = [i for i, a in enumerate(att) if a['qui'] == gagnant and a['genre'] in ('3', 'dunk')]
        if L:
            return L[-1], None
    return None, None


def coup_decisif(att, gagnant):
    """1086 : l'indice du PANIER DÉCISIF — le premier panier du gagnant après lequel il mène jusqu'au bout (il n'est plus
    jamais rejoint) ; None sans gagnant."""
    if gagnant is None or not att:
        return None
    p = 1 - gagnant
    dernier_pas_devant = -1                              # le dernier instant où le gagnant ne menait pas (0-0 au départ)
    for i, a in enumerate(att):
        if a['cumul'][gagnant] <= a['cumul'][p]:
            dernier_pas_devant = i
    for i in range(dernier_pas_devant + 1, len(att)):
        if att[i]['qui'] == gagnant and att[i]['pts'] > 0:
            return i
    return None


def variantes(att, mid):
    """1086 : la variante de chaque geste (VARIANTES) : chaque joueur parcourt les variantes d'un type dans un ordre fixé
    par le match (graine), jamais deux fois de suite la même pour le même joueur et le même type."""
    compte = {}
    for a in att:
        L = VARIANTES[a['genre']]
        cle = (a['qui'], a['genre'])
        k = compte.get(cle, 0)
        compte[cle] = k + 1
        depart = graine(f"{mid}|{a['qui']}|{a['genre']}") % len(L)
        a['variante'] = L[(depart + k) % len(L)]
    return att


def plans(att):
    """1086 : le plan de caméra de chaque attaque (large, serré, gros plan) ; « manga » : l'impact frame (3 points, dunk).
    Deux plans serrés d'affilée très courts : le second passe en large (pas de va-et-vient de la caméra)."""
    for i, a in enumerate(att):
        p = PLANS[a['genre']]
        if p == 'serre' and i and att[i - 1].get('plan') == 'serre' and a['q'] == att[i - 1]['q'] and i % 2:
            p = 'large'
        a['plan'] = p
        a['manga'] = a['genre'] in ('3', 'dunk')
    return att


def montage(att, n_periodes, gagnant):
    """Les instants (vidéo) de chaque attaque, des rounds, du ralenti, du gel (1086), du K.O. et de la fin."""
    ir, serie = choix_ralenti(att, gagnant)
    igel = coup_decisif(att, gagnant)
    if igel is not None and igel == ir:                  # déjà rejoué au ralenti : pas de gel
        igel = None
    par_q = {q: [i for i, a in enumerate(att) if a['q'] == q] for q in range(1, n_periodes + 1)}
    fixe = INTRO + KO + CARTE + FIN + (RALENTI if ir is not None else 0.0) + (GEL if igel is not None else 0.0)
    for q in range(1, n_periodes + 1):
        fixe += BANNIERE + FIN_ROUND + (0 if par_q[q] else ROUND_VIDE)
    var = sum(SLOT[a['genre']] for a in att)
    f = 1.0
    if var > 0:
        if fixe + var > DUREE_MAX:
            f = (DUREE_MAX - fixe) / var
        elif fixe + var < DUREE_MIN:
            f = (DUREE_MIN - fixe) / var
    f = min(ECHELLE_MAX, max(ECHELLE_MIN, f))
    t = INTRO
    rounds, ral, gel = [], None, None
    for q in range(1, n_periodes + 1):
        r = {'q': q, 't0': round(t, 3)}
        t += BANNIERE
        r['t_combat'] = round(t, 3)
        for i in par_q[q]:
            a = att[i]
            a['t0'] = round(t, 3)
            a['t'] = round(t + IMPACT[a['genre']] * f, 3)
            t += SLOT[a['genre']] * f
            a.pop('gel', None)
            if i == igel:                                # 1086 : le temps s'arrête à l'impact (la scène le sait)
                a['gel'] = GEL
                gel = {'t0': a['t'], 't1': round(a['t'] + GEL, 3), 'i': i, 'qui': a['qui']}
                t += GEL
            a['t1'] = round(t, 3)
            if i == ir:
                ral = {'t0': round(t, 3), 't1': round(t + RALENTI, 3), 'i': i, 'serie': serie['pts'] if serie else None,
                       'qui': a['qui'], 'impact': a['t']}
                t += RALENTI
        if not par_q[q]:
            t += ROUND_VIDE
        r['t_fin'] = round(t, 3)
        t += FIN_ROUND
        r['t1'] = round(t, 3)
        cum0 = [0, 0] if q == 1 else list(rounds[-1]['score'])
        for i in par_q[q]:
            cum0 = list(att[i]['cumul'])
        r['score'] = cum0
        rounds.append(r)
    ko = round(t, 3)
    return {'rounds': rounds, 'ralenti': ral, 'gel': gel, 'ko': ko, 'carte': round(ko + KO, 3), 'fin': round(ko + KO + CARTE, 3),
            'duree': round(ko + KO + CARTE + FIN, 3), 'echelle': round(f, 3)}


# ------------------------------------------------------------------------------------------------- 1086 : étiquettes, sous-titres
def t_ralenti_impact(ral):
    """L'instant (vidéo) où le coup rejoué au ralenti touche (la scène rejoue impact − 0,45 → impact + 0,45)."""
    return round(ral['t0'] + (ral['t1'] - ral['t0']) * RALENTI_AVANT / (RALENTI_AVANT + RALENTI_APRES), 3)


def etiquettes(S):
    """1086 (défaut connu : « CONTRE ! » chevauchait « +2 ») : les étiquettes des coups, en FILE D'ATTENTE. Chacune est
    dessinée au-dessus de l'athlète touché (côté 0 : à gauche, 1 : à droite) ; UNE SEULE PAR CÔTÉ À LA FOIS (la suivante
    coupe la précédente) ; les lancers francs d'affilée du même joueur se cumulent (« +2 LANCERS FRANCS ») ; rien pendant
    le ralenti sauf le coup rejoué, rien après le K.O. → [{t0, t1, cote, qui, genre, gros, sous, suite, i}]."""
    att, ral, gel = S['attaques'], S.get('ralenti'), S.get('gel')
    out = []
    for i, a in enumerate(att):
        cote = 1 - a['qui']
        gros = f"+{a['pts']}" if a['pts'] > 0 else ''
        sous, suite = ETIQUETTE[a['genre']], False
        t0 = a['t']
        t1 = t0 + DUREE_ETIQUETTE + (a.get('gel') or 0.0)
        prec = next((e for e in reversed(out) if e['cote'] == cote), None)
        if (a['genre'] == 'lf' and prec and prec['genre'] == 'lf' and prec['qui'] == a['qui'] and prec['t1'] >= t0 - 0.05
                and not prec.get('ralenti')):
            n = prec['n'] + 1
            gros, sous, suite = f'+{n}', 'LANCERS FRANCS', True
        else:
            n = a['pts']
        out.append({'i': i, 'qui': a['qui'], 'cote': cote, 'genre': a['genre'], 'gros': gros, 'sous': sous, 'suite': suite,
                    'n': n, 't0': round(t0, 3), 't1': round(t1, 3)})
    if ral:
        a = att[ral['i']]
        tc = t_ralenti_impact(ral)
        out.append({'i': ral['i'], 'qui': a['qui'], 'cote': 1 - a['qui'], 'genre': a['genre'], 'ralenti': True,
                    'gros': f"+{a['pts']}" if a['pts'] > 0 else '', 'sous': ETIQUETTE[a['genre']], 'suite': False, 'n': a['pts'],
                    't0': tc, 't1': round(ral['t1'] - 0.12, 3)})
    out.sort(key=lambda e: (e['t0'], e['i']))
    for e in out:                                    # rien ne déborde dans le ralenti, sur le bandeau de fin de round, après le K.O.
        if ral and not e.get('ralenti') and e['t0'] < ral['t0'] < e['t1']:
            e['t1'] = ral['t0']
        for r in S['rounds']:
            if e['t0'] < r['t_fin'] < e['t1']:
                e['t1'] = r['t_fin']
        e['t1'] = min(e['t1'], S['ko'])
    for cote in (0, 1):                              # la file d'attente : la suivante coupe la précédente, même côté
        L = [e for e in out if e['cote'] == cote]
        for x, y in zip(L, L[1:]):
            if y['t0'] < x['t1']:
                x['t1'] = y['t0']
    return [e for e in out if e['t1'] - e['t0'] > 1e-3]


def serie_en_cours(att, i):
    """(joueur, points) de la série en cours juste après l'attaque i (les contres ne coupent rien)."""
    qui, pts = None, 0
    for a in reversed(att[:i + 1]):
        if a['pts'] <= 0:
            continue
        if qui is None:
            qui = a['qui']
        if a['qui'] != qui:
            break
        pts += a['pts']
    return qui, pts


def sous_titres(S):
    """1086 : les sous-titres courts du bas, tirés du jeu par jeu (un seul à la fois, lisibles sur téléphone) :
    série (« Q3 · Dončić enchaîne 11-0 », mise à jour à chaque panier de la série), réponse (« Ball répond à 3 points »,
    « Ball stoppe la série »), panier décisif, dunk, contre, changement de meneur, 3 points, premier panier. Chaque
    candidat a une priorité ; un sous-titre reste au moins ST_MIN s sauf s'il est remplacé par plus important (ou par
    la mise à jour de la même série) ; aucun pendant les bandeaux de round, ni après le K.O. ; le ralenti a le sien.
    → [{t0, t1, texte, genre}] ; chaque texte passe le garde-fou (scenario)."""
    att, N = S['attaques'], S['noms']
    cand = []
    meneur = None
    for i, a in enumerate(att):
        n, o, q = N[a['qui']], N[1 - a['qui']], a['q']
        tq = f"Q{q}" if q <= 4 else ('PROL.' if q == 5 else f'PROL.{q - 4}')
        qui_s, pts_s = serie_en_cours(att, i)
        avant = serie_en_cours(att, i - 1) if i else (None, 0)
        c = None
        if S.get('gel') and S['gel']['i'] == i:
            c = (6, 'decisif', f"{n} passe devant pour de bon")
        elif a['pts'] > 0 and qui_s == a['qui'] and pts_s >= SERIE_MIN:
            c = (5, 'serie', f"{tq} · {n} enchaîne {pts_s}-0")
        elif a['pts'] > 0 and avant[0] is not None and avant[0] != a['qui'] and avant[1] >= SERIE_MIN:
            c = (5.5, 'reponse', f"{n} répond à 3 points" if a['genre'] == '3' else f"{n} stoppe la série")   # coupe la série
        elif a['genre'] == 'dunk':
            c = (3, 'dunk', f"{n} écrase un dunk")
        elif a['genre'] == 'contre':
            c = (3, 'contre', f"Contre de {n} !")
        elif i == 0 or all(b['pts'] <= 0 for b in att[:i]):
            c = (2, 'ouverture', f"{tq} · {n} ouvre le score" + (" à 3 points" if a['genre'] == '3' else ''))
        cum = a['cumul']
        nouveau = None if cum[0] == cum[1] else (0 if cum[0] > cum[1] else 1)
        if c is None and a['pts'] > 0 and nouveau is not None and meneur is not None and nouveau != meneur:
            c = (2, 'meneur', f"{n} passe devant · {max(cum)}-{min(cum)}")
        elif c is None and a['pts'] > 0 and cum[0] == cum[1] and cum[0] > 0:
            c = (2, 'egalite', f"Égalité parfaite · {cum[0]}-{cum[1]}")
        elif c is None and a['genre'] == '3':
            c = (1, 'trois', f"{n} à 3 points")
        if nouveau is not None:
            meneur = nouveau
        if c:
            cand.append({'t0': a['t'], 'prio': c[0], 'genre': c[1], 'texte': c[2], 'qui': a['qui'], 'q': q})
    ral = S.get('ralenti')
    if ral:
        a = att[ral['i']]
        quoi = {'3': 'à 3 points', 'dunk': 'au dunk', 'lf': 'aux lancers', 'contre': 'au contre'}.get(a['genre'], 'au panier')
        cand.append({'t0': ral['t0'] + 0.15, 'prio': 9, 'genre': 'ralenti', 'texte': f"Au ralenti · {N[a['qui']]} {quoi}",
                     'qui': a['qui'], 'q': a['q'], 't1': ral['t1'] - 0.1})
    cand.sort(key=lambda c: c['t0'])
    out = []
    for c in cand:
        d = out[-1] if out else None
        if d and c['t0'] < d['t0'] + ST_MIN:
            meme_serie = c['genre'] == d['genre'] == 'serie' and c['qui'] == d['qui']
            if c['prio'] > d['prio'] or meme_serie:
                d['t1'] = c['t0']
                if d['t1'] - d['t0'] < 0.3 and not meme_serie:
                    out.pop()
            else:
                continue
        elif d:
            d['t1'] = min(d['t1'], c['t0'])
        out.append(dict(c, t1=c.get('t1', c['t0'] + ST_MAX)))
    # pas de sous-titre sur les bandeaux de round, ni pendant le ralenti (sauf le sien), ni après le K.O.
    for s in out:
        for r in S['rounds']:
            if s['t0'] < r['t_fin'] < s['t1']:
                s['t1'] = r['t_fin']
        if ral and s['genre'] != 'ralenti' and s['t0'] < ral['t0'] < s['t1']:
            s['t1'] = ral['t0']
        s['t1'] = min(s['t1'], S['ko'])
    return [{'t0': round(s['t0'], 3), 't1': round(s['t1'], 3), 'texte': s['texte'], 'genre': s['genre']}
            for s in out if s['t1'] - s['t0'] > (0.05 if s['genre'] == 'serie' else 0.25)]


# ------------------------------------------------------------------------------------------------- couleurs
def _rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(r, g, b):
    return '#' + ''.join(f'{max(0, min(255, round(v * 255))):02X}' for v in (r, g, b))


def _hls(h):
    import colorsys
    return colorsys.rgb_to_hls(*_rgb(h))


def neon(h, l_min=0.58, s_min=0.55):
    """La même teinte, assez claire et vive pour un trait lumineux sur fond sombre."""
    import colorsys
    hh, ll, ss = _hls(h)
    if ss < 0.12:                                       # noir, blanc, gris : un blanc bleuté
        return '#E8F0FF'
    return _hex(*colorsys.hls_to_rgb(hh, max(ll, l_min), max(ss, s_min)))


def couleurs_duel(m, P=None):
    """[(aplat, néon, accent)] pour (domicile, extérieur) : couleurs ESPN du match, sinon la table NBA, sinon la charte.
    Les deux néons sont choisis pour être le plus loin possible l'un de l'autre (teinte)."""
    comp = m.get('comp')
    cand = []
    for k, camp in enumerate(('dom', 'ext')):
        L = list(((P or {}).get('couleurs') or {}).get(camp) or [])
        code = str(((m.get(camp) or {}).get('code')) or '')
        if comp == 'N' and code in COULEURS_NBA:
            L += [c for c in COULEURS_NBA[code] if c not in L]
        elif comp in ('E', 'U') and code in COULEURS_EUROPE_1087:          # 1087 : aplats des clubs européens
            L += [c for c in COULEURS_EUROPE_1087[code] if c not in L]
        if not L:
            L = list(CHARTE[k])
        cand.append(L)

    def teinte(h):
        hh, ll, ss = _hls(h)
        return hh if ss >= 0.12 else None

    def vif(h):
        hh, ll, ss = _hls(h)
        return ss >= 0.25 and 0.12 <= ll <= 0.9
    best, score = None, -1
    for a in cand[0]:
        for b in cand[1]:
            ta, tb = teinte(neon(a)), teinte(neon(b))
            d = 0.5 if ta is None or tb is None else min(abs(ta - tb), 1 - abs(ta - tb))
            s = d + 0.08 * vif(a) + 0.08 * vif(b) - 0.02 * (cand[0].index(a) + cand[1].index(b))
            if s > score:
                best, score = (a, b), s
    out = []
    for k in (0, 1):
        n = neon(best[k])
        aplat = cand[k][0]
        hh, ll, ss = _hls(aplat)
        if ll > 0.55 or ss < 0.12:                         # un aplat clair ou gris : la couleur la plus sombre de l'équipe
            aplat = min(cand[k], key=lambda h: _hls(h)[1])
        accent = next((c for c in cand[k] if c not in (aplat, best[k])), best[k])
        out.append({'aplat': aplat, 'neon': n, 'accent': neon(accent, 0.5, 0.4)})
    return out


# ------------------------------------------------------------------------------------------------- les textes
def nom_court(n):
    import video_basket as VB
    return VB.nom_court_joueur(n) or str(n or '')


def nom_equipe_court(eq, comp):
    import video_basket as VB
    n = VB.nom_equipe(eq, comp)
    if comp == 'N':
        p = n.split()
        return ' '.join(p[-2:]) if len(p) > 2 and p[-1] == 'Blazers' else (p[-1] if p else n)
    return n


def date_fr(m):
    d = str(m.get('date') or m.get('debut') or '')[:10]
    try:
        import datetime as dt
        x = dt.datetime.fromisoformat(str(m.get('debut')).replace('Z', '+00:00')).astimezone(dt.timezone(dt.timedelta(hours=1)))
        return x.strftime('%d/%m')
    except (ValueError, TypeError):
        return f'{d[8:10]}/{d[5:7]}' if len(d) == 10 else ''


def lien(mid):
    try:
        import textes_x_video as TX
        return TX.lien_basket(mid)
    except ImportError:
        return f'{SITE}/basket?source=x'


def brouillon_x(S):
    """Le brouillon du post X (sans lien) et la réponse (le lien). Gagnant d'abord ; projections publiées s'il y en a."""
    g = S['gagnant'] if S['gagnant'] is not None else 0
    p = 1 - g
    N, P, A = S['noms'], S['points'], S['attendu']
    l1 = f"{N[g]} {P[g]} – {P[p]} {N[p]}."
    if A[g] is not None and A[p] is not None:
        l2 = f" L'algo attendait {virgule(A[g])} et {virgule(A[p])}."
    elif A[g] is not None or A[p] is not None:
        k = g if A[g] is not None else p
        l2 = f" L'algo attendait {virgule(A[k])} pour {N[k]}."
    else:
        l2 = ''
    post = f"🥊 {l1}{l2} Qui t'a le plus impressionné ?"
    rep = f"Le duel rejoue le vrai jeu par jeu du match. Les projections de l'algo, publiées avant chaque match : {lien(S['id'])}"
    return post, rep


def scenario(m, j1, j2, att, proj, couleurs, numeros=None, lang='fr'):
    """Tout ce que la scène dessine (rien n'est tiré au hasard dans la page)."""
    comp = m.get('comp') if m.get('comp') in PERIODE else 'E'
    pts = [j1['pts'], j2['pts']]
    gagnant = None if pts[0] == pts[1] else (0 if pts[0] > pts[1] else 1)
    n_per = max([4] + [a['q'] for a in att])
    variantes(att, m.get('id'))                          # 1086 : variantes des gestes, plans de caméra
    plans(att)
    M = montage(att, n_per, gagnant)
    noms = [nom_court(j1['nom']), nom_court(j2['nom'])]
    numeros = numeros or {}
    num = [numeros.get(str(j1['id']).split(':')[-1]) or numeros.get(cle_joueur(j1['id'])),
           numeros.get(str(j2['id']).split(':')[-1]) or numeros.get(cle_joueur(j2['id']))]
    eq = [nom_equipe_court(m.get('dom'), comp), nom_equipe_court(m.get('ext'), comp)]
    pmax = max(1, max(pts))
    if gagnant is None:
        acc = f"{noms[0]} vs {noms[1]} : qui a gagné le duel ?"
    else:
        acc = f"{noms[gagnant]} vs {noms[1 - gagnant]} : qui a gagné le duel ?"
    S = {'id': str(m['id']), 'comp': comp, 'lang': lang, 'noms': noms, 'noms_complets': [j1['nom'], j2['nom']],
         'equipes': eq, 'numeros': num, 'couleurs': couleurs, 'points': pts, 'pmax': pmax, 'gagnant': gagnant,
         'stats': [{'pts': j['pts'], 'reb': j['reb'], 'pas': j['pas']} for j in (j1, j2)], 'attendu': list(proj),
         'score_match': [int(m['pd']), int(m['pe'])], 'date': date_fr(m), 'accroche': acc,
         'attaques': att, 'periode': PERIODE.get(comp, 600), 'prolongation': PROLONGATION, **M}
    S['textes'] = textes(S)
    S['brouillon'] = list(brouillon_x(S))
    # 1086 : étiquettes en file d'attente, sous-titres du jeu par jeu, miniature (le plus gros coup)
    S['etiquettes'] = etiquettes(S)
    S['sous_titres'] = sous_titres(S)
    S['couverture'] = couverture(S)
    garde_fou(list(S['textes'].values()) + S['brouillon'] + [acc] + [s['texte'] for s in S['sous_titres']]
              + [e['gros'] + ' ' + e['sous'] for e in S['etiquettes']])
    return S


def couverture(S):
    """1086 : la miniature (cover) montre l'instant juste après l'impact du coup du ralenti, sinon du dernier 3 points ou
    dunk, sinon du dernier panier : {i, T} (T : temps de la scène)."""
    att = S['attaques']
    if not att:
        return None
    if S.get('ralenti'):
        i = S['ralenti']['i']
    else:
        L = [k for k, a in enumerate(att) if a['genre'] in ('3', 'dunk')] or [k for k, a in enumerate(att) if a['pts'] > 0] or [len(att) - 1]
        i = L[-1]
    return {'i': i, 'T': round(att[i]['t'] + 0.035, 3)}


def textes(S):
    """Les textes de la scène (français)."""
    g = S['gagnant']
    T = {'accroche_1': f"{S['noms'][g if g is not None else 0]} vs {S['noms'][1 - g if g is not None else 1]}".upper(),
         'accroche_2': 'QUI A GAGNÉ LE DUEL ?',
         'sous_titre': f"{S['equipes'][0]} – {S['equipes'][1]} · {S['date']}",
         'vrai': 'LE VRAI JEU PAR JEU, REJOUÉ',
         'ko': 'K.O.' if g is not None else 'DOUBLE K.O.',
         'gagne': f"{S['noms'][g]} remporte le duel".upper() if g is not None else 'ÉGALITÉ PARFAITE',
         'fin_1': 'gamesetalgo.com',
         'fin_2': 'Les projections des joueurs, publiées avant chaque match',
         'fin_3': 'Ce duel rejoue le vrai jeu par jeu',
         'question': 'QUI GAGNE LA REVANCHE ?',                     # 1086 : la question qui fait commenter
         'commente': 'DIS-LE EN COMMENTAIRE',
         'decisif': 'PANIER DÉCISIF',
         'cover_1': 'LE VRAI MATCH, REJOUÉ EN DUEL',
         'ralenti': 'RALENTI',
         'score': f"{S['equipes'][0]} {S['score_match'][0]} – {S['score_match'][1]} {S['equipes'][1]}"}
    for k in (0, 1):
        st = S['stats'][k]
        bouts = [f"{st['pts']} PTS"] + ([f"{st['reb']} REB"] if st['reb'] is not None else []) + ([f"{st['pas']} PASSE{'S' if st['pas'] > 1 else ''}"] if st['pas'] is not None else [])
        T[f'stats_{k}'] = ' · '.join(bouts)
        T[f'attendu_{k}'] = f"L'algo attendait {virgule(S['attendu'][k])} pts" if S['attendu'][k] is not None else ''
    if S.get('ralenti') and S['ralenti'].get('serie'):
        T['serie'] = f"SÉRIE {S['ralenti']['serie']}-0 · {S['noms'][S['ralenti']['qui']].upper()}"
    if S.get('gel'):                                                   # 1086 : le vrai chrono du panier décisif
        a = S['attaques'][S['gel']['i']]
        T['decisif_2'] = (f"Q{a['q']}" if a['q'] <= 4 else 'PROL.') + f" · {a['chrono']}"
    return T


# ------------------------------------------------------------------------------------------------- le son
# 1086 (19/12/2026, Lucas : « Donne tout ce que tu peux. ») : les niveaux de la bande-son, MESURÉS ici (sans scipy) —
# sonie intégrée BS.1770 (pondération K appliquée dans le domaine fréquentiel, blocs de 400 ms, portes absolue et
# relative) et limiteur à anticipation (minimum glissant puis lissage : le gain ne dépasse jamais celui qu'il faut).
_K1 = ((1.53512485958697, -2.69169618940638, 1.19839281085285), (1.0, -1.69065929318241, 0.73248077421585))
_K2 = ((1.0, -2.0, 1.0), (1.0, -1.99004745483398, 0.99007225036621))


def _ponderation_k(n, sr):
    import numpy as np
    f = np.fft.rfftfreq(n, 1.0 / sr)
    z = np.exp(-2j * np.pi * f / sr)
    h = np.ones_like(z)
    for b, a in (_K1, _K2):
        h = h * (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return np.abs(h)


def lufs(x, sr=48000):
    """Sonie intégrée (LUFS, BS.1770-4) d'un signal (n,) ou (n, canaux) échantillonné à 48 kHz ; -70 si silence."""
    import numpy as np
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = x[:, None]
    n = len(x)
    blk, pas = int(0.4 * sr), int(0.1 * sr)
    if n < blk:
        return -70.0
    y = np.fft.irfft(np.fft.rfft(x, axis=0) * _ponderation_k(n, sr)[:, None], n=n, axis=0)
    c = np.concatenate([np.zeros((1, y.shape[1])), np.cumsum(y * y, axis=0)])
    d = np.arange(0, n - blk + 1, pas)
    zs = ((c[d + blk] - c[d]) / blk).sum(axis=1)
    lb = -0.691 + 10 * np.log10(np.maximum(zs, 1e-15))
    g1 = zs[lb > -70]
    if not len(g1):
        return -70.0
    rel = -0.691 + 10 * np.log10(g1.mean()) - 10
    g2 = zs[(lb > -70) & (lb > rel)]
    return float(-0.691 + 10 * np.log10(g2.mean()))


def min_glissant(v, w):
    """Minimum de v sur [i − w, i + w] pour chaque i (algorithme de van Herk / Gil-Werman, vectorisé)."""
    import numpy as np
    v = np.asarray(v, np.float64)
    L = 2 * w + 1
    p = np.concatenate([np.full(w, np.inf), v, np.full(w + L, np.inf)])
    p = np.concatenate([p, np.full((-len(p)) % L, np.inf)])
    B = p.reshape(-1, L)
    pre = np.minimum.accumulate(B, axis=1).ravel()
    suf = np.minimum.accumulate(B[:, ::-1], axis=1)[:, ::-1].ravel()
    i = np.arange(len(v))
    return np.minimum(suf[i], pre[i + L - 1])


def limiteur(x, plafond, sr=48000, avance=0.003):
    """Limiteur à anticipation : gain = minimum glissant (±avance) du gain nécessaire, lissé sur une fenêtre plus courte
    (donc jamais au-dessus du gain nécessaire) ; puis écrêtage de sûreté au plafond."""
    import numpy as np
    x = np.asarray(x, np.float64)
    a = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    besoin = np.minimum(1.0, plafond / np.maximum(a, 1e-12))
    w = max(2, int(avance * sr))
    m = min_glissant(besoin, w)
    s = np.convolve(m, np.ones(w) / w, 'same')
    y = x * (s[:, None] if x.ndim == 2 else s)
    return np.clip(y, -plafond, plafond)


def mastering(x, sr=48000, cible=None, crete_db=None):
    """→ (signal, sonie intégrée) : gain vers la cible (−15 LUFS) et limiteur (crête −2 dBFS), quatre passes au plus."""
    import numpy as np
    cible = LUFS_CIBLE if cible is None else cible
    plafond = 10 ** ((CRETE_DB if crete_db is None else crete_db) / 20)
    x = np.asarray(x, np.float64)
    for _ in range(4):
        l = lufs(x, sr)
        if l <= -69:
            break
        x = limiteur(x * 10 ** ((cible - l) / 20), plafond, sr)
    return x.astype(np.float32), lufs(x, sr)


def excitation(S, t):
    """L'excitation de la salle (0 à 1) aux instants t (tableau) — la même règle que la scène (foule debout, flashs) :
    chaque coup l'allume (dunk 1, 3 points 0,8, contre 0,6, 2 points 0,25, lancer 0,05), une série de 6 points et plus
    la pousse encore, elle retombe en 1,3 s ; au K.O. elle est au maximum."""
    import numpy as np
    t = np.asarray(t, np.float64)
    e = np.full(t.shape, 0.12)
    att = S['attaques']
    for k, a in enumerate(att):
        amp = {'lf': 0.05, '2': 0.25, '3': 0.8, 'dunk': 1.0, 'contre': 0.6}[a['genre']]
        if a['pts'] > 0:
            qui, run = serie_en_cours(att, k)
            if run >= SERIE_MIN:
                amp += 0.12 * (run - SERIE_MIN + 1)
        dt = t - a['t']
        m = dt >= 0
        e[m] += amp * np.exp(-dt[m] / 1.3)
    e[t >= S['ko'] + 0.35] += 1.0
    return np.minimum(1.0, e)


def bande_son(S):
    """1086 : la bande-son, toute synthétisée ici (aucun fichier, aucun son ni jingle existant) :
      - un rythme ORIGINAL (grosse caisse, claps, charleston, basse en dents de scie filtrée) qui REPART À CHAQUE ROUND
        (calé sur le montage), coupé au gel, étouffé au ralenti, une montée (roulement, souffle qui monte) avant la
        sirène finale, puis un groove plus lent après le K.O. et un accord tenu à la fin ;
      - les coups, différents par type ET par variante (direct sec, crochet plus grave, coup de pied claquant ; 3 points :
        charge, projectile qui traverse l'image en stéréo, explosion ; dunk : grondement très grave, craquement, éclats ;
        lancer franc : tintement ; contre : choc métallique), un souffle sur chaque geste, un craquement sur chaque
        « impact frame » ;
      - la foule : un fond qui suit l'excitation de la salle (la même règle que les images), des rugissements sur les
        gros coups et les séries, une ovation au K.O., des applaudissements sur la fiche ;
      - la sirène de chaque fin de quart, le gong de chaque round, le gel (anneau aigu, souffle inversé), le ralenti
        (battements de cœur, coup rejoué grave) ;
      - les niveaux : sonie intégrée mesurée (BS.1770) ramenée vers −15 LUFS, crête ≤ −2 dBFS (limiteur)."""
    import numpy as np
    import video_basket as VB
    SR = VB.SR
    dur = S['duree']
    B = VB.Sons(dur, graine(S['id']) + 84)               # les effets
    Bm = VB.Sons(dur, graine(S['id']) + 86)              # la musique
    Bf = VB.Sons(dur, graine(S['id']) + 87)              # la foule
    rs = np.random.default_rng(graine(S['id']) + 85)
    n = B.n
    tt = np.arange(n) / SR

    def env(k, tau):
        return np.exp(-np.arange(k) / (tau * SR))

    def bruit(k):
        return rs.standard_normal(k)

    def bande(x, lo, hi):                                # filtre passe-bande idéal (domaine fréquentiel)
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        X[(f < lo) | (f > hi)] = 0
        return np.fft.irfft(X, n=len(x))

    def pb(x, w=8):
        return np.convolve(x, np.ones(w) / w, 'same')

    def ph(x, w=4):
        return x - pb(x, w)

    def sweep(f0, f1, d, tau, forme=1.0):
        k = int(d * SR)
        u = np.arange(k) / k
        f = f0 + (f1 - f0) * u ** forme
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(k, tau)

    def crack(d=0.05, gain=1.0):                         # le craquement de l'impact frame
        k = int(d * SR)
        return (ph(bruit(k), 2) * env(k, 0.006) * 1.2 + np.sin(2 * np.pi * 3100 * np.arange(k) / SR) * env(k, 0.01) * 0.4) * gain

    def boum(f0=58, d=1.2):                              # grondement très grave
        k = int(d * SR)
        return sweep(f0, 24, d, d / 3.2, 0.6) * 1.2 + pb(bruit(k), 30) * env(k, d / 6) * 1.4

    def coup(f0=120, f1=40, d=0.24, tau=0.07, claque=0.9):
        x = sweep(f0, f1, d, tau) * 1.1
        k = int(0.06 * SR)
        x[:k] += ph(bruit(k), 3) * env(k, 0.01) * claque
        return x

    def claque(d=0.08):                                  # coup de pied : claquement médium
        k = int(d * SR)
        return bande(bruit(k), 900, 3200) * env(k, 0.018) * 2.2

    def souffle(d=0.3, monte=True, lo=300, hi=3000):     # whoosh : bruit filtré qui s'éclaircit
        k = max(32, int(d * SR))
        b = bruit(k)
        grave, aigu = bande(b, lo * 0.4, lo * 2), bande(b, lo * 2, hi)
        u = np.linspace(0, 1, k)
        mix_ = (grave * (1 - u) + aigu * u) if monte else (aigu * (1 - u) + grave * u)
        e_ = np.sin(np.pi * u) ** 2 if not monte else np.sin(np.pi * np.minimum(1, u * 1.15) / 2) ** 3 * np.minimum(1, (1 - u) * 12)
        return mix_ * e_ * 2.4

    def explosion(d=0.8, f0=72):
        k = int(d * SR)
        return sweep(f0, 26, d, d / 4) * 1.1 + pb(bruit(k), 6) * env(k, d / 5) * 0.9

    def tinte(f=2350):
        x = np.arange(int(0.25 * SR)) / SR
        return (np.sin(2 * np.pi * f * x) + 0.5 * np.sin(2 * np.pi * f * 1.5 * x)) * np.exp(-x / 0.05) * 0.4

    def clang():
        x = np.arange(int(0.7 * SR)) / SR
        return sum(np.sin(2 * np.pi * f * x) * a for f, a in ((523, .5), (1187, .4), (1873, .3), (2659, .25))) * np.exp(-x / 0.16) * 0.6

    def gong(d=2.2):
        x = np.arange(int(d * SR)) / SR
        s = sum(np.sin(2 * np.pi * f * x + 0.3 * np.sin(2 * np.pi * 3 * x)) * a for f, a in ((196, .5), (293.7, .35), (415, .25), (587, .18)))
        return s * np.exp(-x / 0.7) * np.minimum(1, x / 0.004) * 0.7

    def sirene(d=0.8):                                   # la sirène de fin de quart (deux carrés désaccordés)
        x = np.arange(int(d * SR)) / SR
        s = np.sign(np.sin(2 * np.pi * 196 * x)) * 0.5 + np.sign(np.sin(2 * np.pi * 247 * x)) * 0.4
        return pb(s, 10) * np.minimum(1, x / 0.008) * np.minimum(1, (d - x) / 0.05) * 0.55

    def coeur():
        return sweep(70, 40, 0.16, 0.05) * 0.9

    def lent(x, k=0.5):
        m_ = int(len(x) / k)
        return np.interp(np.arange(m_) * k, np.arange(len(x)), x)

    def kick():
        return sweep(150, 42, 0.32, 0.12) + ph(bruit(int(0.32 * SR))) * env(int(0.32 * SR), 0.004) * 0.3

    def clap():
        k = int(0.2 * SR)
        e_ = np.zeros(k)
        for d0 in (0, 0.011, 0.022):
            i = int(d0 * SR)
            e_[i:] += env(k - i, 0.03)
        return ph(bruit(k), 3) * e_ * 0.5 + sweep(220, 180, 0.2, 0.05) * 0.2

    def hat(ouvert=False):
        k = int((0.12 if ouvert else 0.04) * SR)
        return ph(bruit(k), 2) * env(k, 0.04 if ouvert else 0.008) * 0.25

    def caisse():                                        # caisse claire (le roulement de la montée)
        k = int(0.14 * SR)
        return bande(bruit(k), 1500, 7000) * env(k, 0.04) * 0.9 + sweep(210, 170, 0.14, 0.03) * 0.3

    def crash(d=1.6):
        k = int(d * SR)
        return bande(bruit(k), 4000, 14000) * env(k, d / 4) * 0.9

    def basse(f, d):
        k = int(d * SR)
        x = np.arange(k) / SR
        s = ((x * f) % 1 - 0.5) * 2
        return pb(s, 30) * np.minimum(1, np.arange(k) / 300) * np.exp(-x / (d * 0.9)) * 0.5

    def nappe(fs, d):                                    # accord tenu (fin)
        k = int(d * SR)
        x = np.arange(k) / SR
        s = sum(pb(((x * f * (1 + 0.003 * j)) % 1 - 0.5), 40) for f in fs for j in (-1, 1))
        return s * np.minimum(1, x / 0.3) * np.minimum(1, (d - x) / 0.6) * 0.35

    att = S['attaques']
    ral, gel, ko = S.get('ralenti'), S.get('gel'), S['ko']
    t_fin_match = S['rounds'][-1]['t_fin']
    # ---- la musique : 140 battements/min ; chaque round repart sur le temps fort
    noire = 60.0 / 140
    gammes = [55.0, 55.0, 65.41, 49.0]
    for j, r in enumerate(S['rounds']):
        t, fin_r, k = r['t0'] + 0.02, (S['rounds'][j + 1]['t0'] if j + 1 < len(S['rounds']) else t_fin_match), 0
        Bm.poser(r['t0'], crash(1.4), 0.5)
        while t < fin_r - 0.05:
            Bm.poser(t, kick(), 0.9)
            if k % 2 == 1:
                Bm.poser(t, clap(), 0.5)
            Bm.poser(t + noire / 2, hat(), 0.5)
            Bm.poser(t, hat(), 0.28)
            if k % 8 == 7:
                Bm.poser(t + noire / 2, hat(True), 0.4)
            Bm.poser(t + noire / 2, basse(gammes[(k // 4) % 4], noire * 0.45), 0.8)
            t += noire
            k += 1
    # l'intro : charleston seul, puis la montée vers le ROUND 1
    t = noire
    while t < INTRO - 0.1:
        Bm.poser(t, hat(), 0.35)
        t += noire / 2
    Bm.poser(INTRO - 1.2, souffle(1.2, True, 200, 6000), 0.9)
    xg = np.arange(int((INTRO - 0.25) * SR)) / SR                    # un grave tenu qui gonfle jusqu'au ROUND 1
    Bm.poser(0.25, (np.sin(2 * np.pi * 55 * xg) + 0.35 * np.sin(2 * np.pi * 110 * xg)) * np.minimum(1, xg / 0.3) * (0.5 + 0.5 * xg / xg[-1]) * 0.5, 0.9)
    for j, tk in enumerate((0.95, 1.05, 1.6, 1.8, 2.0, 2.2, 2.3, 2.4, 2.5)):   # des frappes qui accélèrent vers le ROUND 1
        Bm.poser(tk, kick(), 0.55 + 0.04 * j)
    # la montée avant la sirène finale : roulement qui accélère, souffle qui monte
    m0 = max(S['rounds'][-1]['t_combat'], t_fin_match - 2.6)
    t, pas_ = m0, noire / 2
    while t < t_fin_match - 0.03:
        Bm.poser(t, caisse(), 0.35 + 0.5 * (t - m0) / max(0.1, t_fin_match - m0))
        t += pas_
        pas_ = max(noire / 8, pas_ * 0.86)
    Bm.poser(m0, souffle(t_fin_match - m0, True, 150, 8000), 0.55)
    # après le K.O. : un groove plus lent, puis l'accord tenu de la fin
    t, k = ko + 0.35, 0
    while t < S['fin'] - 0.1:
        Bm.poser(t, kick(), 1.0 if k % 4 == 0 else 0.6)
        if k % 4 == 2:
            Bm.poser(t, clap(), 0.5)
        Bm.poser(t + noire / 2, hat(), 0.4)
        Bm.poser(t, basse(gammes[(k // 8) % 4], noire * 0.9), 0.9)
        t += noire
        k += 1
    Bm.poser(S['fin'], nappe((110, 138.6, 164.8), S['duree'] - S['fin'] + 0.3), 0.7)
    Bm.poser(S['fin'], crash(2.0), 0.4)
    mus = Bm.out
    duck = np.ones(n)
    if ral:
        duck[(tt >= ral['t0']) & (tt < ral['t1'])] = 0.25
        Lr = int((ral['t1'] - ral['t0']) * SR)
        i0 = int(ral['t0'] * SR)
        for c in (0, 1):                                 # étouffée (passe-bas) pendant le ralenti
            mus[i0:i0 + Lr, c] = pb(mus[i0:i0 + Lr, c], 60)
    if gel:
        duck[(tt >= gel['t0'] + 0.04) & (tt < gel['t1'])] = 0.06
    duck[(tt >= t_fin_match) & (tt < ko + 0.35)] = 0.0   # silence de tension entre la sirène finale et le K.O.
    for a in att:                                        # la musique se creuse sous chaque coup
        i0, k_ = int(a['t'] * SR), int(0.18 * SR)
        if i0 < n:
            duck[i0:i0 + k_] *= np.linspace(0.45, 1, min(k_, n - i0))
    duck = pb(duck, 480)
    mus *= duck[:, None]
    # ---- la foule : un fond qui suit l'excitation, des rugissements
    ex = excitation(S, tt)
    fond = bande(B.bruit_rose(n), 180, 2600) * 3.0
    voix = bande(bruit(n), 400, 1400) * 0.25 * (1 + 0.35 * np.sin(2 * np.pi * 0.7 * tt) * np.sin(2 * np.pi * 0.23 * tt + 1))
    niveau = 0.22 + 0.9 * ex
    if gel:
        niveau[(tt >= gel['t0'] + 0.04) & (tt < gel['t1'])] *= 0.2
    Bf.out[:, 0] += (fond + voix) * niveau
    Bf.out[:, 1] += (np.roll(fond, 1931) + np.roll(voix, 977)) * niveau

    def rugir(t, d, gain):
        k = int(d * SR)
        x = bande(B.bruit_rose(k), 250, 3500) * 3.2
        e_ = np.minimum(1, np.arange(k) / (0.15 * SR)) * np.exp(-np.arange(k) / (d * SR / 2.5))
        Bf.poser(t, x * e_, gain, float(rs.uniform(-0.2, 0.2)))

    def applaudir(t, d, gain, densite=260):
        k = int(d * SR)
        imp = np.zeros(k)
        m_ = int(densite * d)
        pos = rs.integers(0, k, m_)
        imp[pos] = rs.uniform(0.3, 1.0, m_) * np.exp(-pos / (d * SR / 1.6))
        noyau = bande(bruit(480), 800, 6000) * env(480, 0.004)
        Bf.poser(t, np.convolve(imp, noyau)[:k] * 1.6, gain, float(rs.uniform(-0.3, 0.3)))

    rugir(0.0, 2.8, 1.0)
    rugir(0.95, 1.6, 0.6)
    for i, a in enumerate(att):
        g_ = a['genre']
        run = serie_en_cours(att, i)[1] if a['pts'] > 0 else 0
        if g_ in ('3', 'dunk', 'contre') or run >= SERIE_MIN:
            rugir(a['t'] + 0.04, 1.6 if g_ == 'dunk' else 1.2, min(1.1, 0.45 + 0.25 * (g_ == 'dunk') + 0.06 * max(0, run - SERIE_MIN)))
    rugir(ko + 0.4, 3.6, 1.1)
    applaudir(ko + 0.6, 3.5, 0.6)
    applaudir(S['carte'] + 0.2, 4.0, 0.5)
    # ---- les effets
    B.poser(0.0, boum(64, 1.4), 1.0)                     # l'accroche : ça claque dès la première image
    B.poser(0.0, crack(0.06), 0.8)
    B.poser(0.0, crash(1.8), 0.5)
    B.poser(0.02, souffle(0.5, False, 300, 5000), 0.6)
    B.poser(0.95, coup(150, 50, 0.22), 0.5)              # « VS »
    for r in S['rounds']:
        B.poser(r['t0'] + 0.02, souffle(0.3, True, 400, 7000), 0.7)     # le balayage
        B.poser(r['t0'] + 0.12, gong(), 0.5)
        B.poser(r['t0'] + 0.12, coup(140, 45, 0.25), 0.6)
        B.poser(r['t_fin'], sirene(0.75 if r['q'] < len(S['rounds']) else 1.2), 0.75)
    for a in att:
        pan = -0.35 if a['qui'] == 1 else 0.35           # le coup tombe sur l'autre
        g_, v_ = a['genre'], a.get('variante')
        pre = max(0.06, a['t'] - a['t0'])
        if g_ != 'lf':                                   # le souffle du geste
            B.poser(a['t0'] + pre * 0.3, souffle(pre * 0.7, True, 350 if g_ != 'dunk' else 200, 4000), 0.55, -pan * 0.6)
        if g_ == 'lf':
            B.poser(a['t'], tinte(2350 if v_ != 'paume' else 1760), 0.7, pan)
            B.poser(a['t'], coup(120, 60, 0.16, 0.05, 0.4) * 0.5, 0.5, pan)
        elif g_ == '2':
            if v_ == 'crochet':
                B.poser(a['t'], coup(95, 34, 0.3, 0.09, 0.7), 1.1, pan)
            elif v_ == 'pied':
                B.poser(a['t'], coup(105, 36, 0.28, 0.08, 0.5), 1.0, pan)
                B.poser(a['t'], claque(), 0.8, pan)
            else:
                B.poser(a['t'], coup(140, 46, 0.2, 0.06, 1.0), 1.0, pan)
        elif g_ == '3':
            vol = min(0.3, max(0.1, pre * 0.45))
            k = int(vol * SR)
            B.poser(a['t0'], sweep(300, 900, max(0.05, pre - vol), 10, 1) * 0.12, 0.6, -pan)   # la charge
            proj = souffle(vol + 0.05, True, 500, 6000)
            for j, p_ in enumerate(np.linspace(-pan, pan, 4)):                                 # le projectile traverse
                B.poser(a['t'] - vol + j * vol / 4, proj[j * k // 4:(j + 1) * k // 4 + 400], 0.6, float(p_))
            B.poser(a['t'], explosion(0.7, 75), 0.9, pan)
            B.poser(a['t'], coup(), 0.7, pan)
            B.poser(a['t'], crack(), 0.7, pan)
        elif g_ == 'dunk':
            B.poser(a['t'] - pre * 0.6, souffle(pre * 0.6, True, 150, 3000), 0.6)
            B.poser(a['t'], boum(55, 1.5), 1.2, pan)
            B.poser(a['t'], coup(130, 40, 0.3), 1.0, pan)
            B.poser(a['t'], crack(0.07), 0.9, pan)
            for j in range(8):
                B.poser(a['t'] + 0.08 + 0.05 * j + 0.03 * rs.random(), tinte(1800 + 400 * rs.random()) * 0.25, 0.5, float(rs.uniform(-0.6, 0.6)))
        else:
            B.poser(a['t'] - 0.1, souffle(0.12, True), 0.5)
            B.poser(a['t'], clang(), 0.75, pan)
            B.poser(a['t'], coup(), 0.6, pan)
            if v_ == 'deux_mains':
                B.poser(a['t'] + 0.03, clang() * 0.5, 0.5, -pan)
        for j in range(min(a['pts'], 3)):                # le compteur qui monte
            B.poser(a['t'] + 0.08 + 0.06 * j, VB.Sons.tic(), 0.5)
    if gel:                                              # le gel : anneau aigu, puis souffle inversé jusqu'à la reprise
        x = np.arange(int((gel['t1'] - gel['t0']) * SR)) / SR
        B.poser(gel['t0'] + 0.03, (np.sin(2 * np.pi * 2217 * x) + 0.4 * np.sin(2 * np.pi * 3326 * x)) * np.exp(-x / 0.35) * 0.18, 0.7)
        B.poser(gel['t0'] + 0.2, souffle(gel['t1'] - gel['t0'] - 0.2, True, 200, 8000), 0.5)
        B.poser(gel['t1'], coup(110, 40, 0.3), 0.7)
        B.poser(gel['t1'], crash(1.2), 0.35)
    if ral:                                              # le ralenti : aspiration, cœur, le coup rejoué grave
        a = att[ral['i']]
        B.poser(ral['t0'], lent(souffle(0.6, True), 0.5), 0.6)
        for j in range(3):
            B.poser(ral['t0'] + 0.25 + 0.62 * j, coeur(), 0.8)
        tc = t_ralenti_impact(ral)
        B.poser(tc, lent(explosion(0.9, 70), 0.45), 1.0)
        B.poser(tc, lent(coup(), 0.45), 0.9)
        B.poser(tc, crack(0.08), 0.6)
        B.poser(ral['t1'] - 0.1, souffle(0.3, False), 0.5)
    # le K.O. : silence tendu après la sirène, puis l'impact, la chute, les confettis
    B.poser(ko + 0.35, boum(52, 1.8), 1.3)
    B.poser(ko + 0.35, coup(160, 40, 0.4), 1.0)
    B.poser(ko + 0.35, crack(0.08), 0.9)
    B.poser(ko + 0.35, crash(2.4), 0.6)
    B.poser(ko + 0.8, coup(80, 30, 0.3, 0.1, 0.3), 0.7)   # le genou à terre
    B.poser(ko + 1.85, coup(70, 28, 0.4, 0.12, 0.4), 0.8)  # au sol
    for j in range(10):                                  # les canons à confettis
        B.poser(ko + 0.95 + 0.04 * j, crack(0.03) * 0.4, 0.4, float(rs.uniform(-0.8, 0.8)))
    # la fiche, la fin
    B.poser(S['carte'] + 0.1, souffle(0.4, False), 0.5)
    B.poser(S['carte'] + 0.3, coup(), 0.6)
    B.poser(S['carte'] + 0.65, coup(), 0.5)
    B.poser(S['fin'] + 0.15, VB.Sons.ding(), 0.6)
    B.poser(S['fin'] + 0.15, gong(2.0), 0.3)
    out = B.out + mus * 0.5 + Bf.out * 0.32
    x, _ = mastering(out, SR)
    return x


# ------------------------------------------------------------------------------------------------- le rendu
def scenes(S):
    """Les scènes encodées une à une : [(nom, image de début, image de fin exclue)]."""
    bornes = [('intro', 0.0)] + [(f"round{r['q']}", r['t0']) for r in S['rounds']] + [('ko', S['ko']), ('carte', S['carte']), ('fin', S['fin'])]
    n = int(round(S['duree'] * IPS))
    out = []
    for k, (nom, t0) in enumerate(bornes):
        i0 = int(round(t0 * IPS))
        i1 = int(round(bornes[k + 1][1] * IPS)) if k + 1 < len(bornes) else n
        if i1 > i0:
            out.append((nom, i0, i1))
    return out


def _ffmpeg(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise ErreurDuel('ffmpeg a échoué : ' + (r.stderr or '')[-300:].replace('\n', ' '))


def ouvriers_defaut():
    """1086 : le nombre de pages du navigateur qui rendent des scènes en même temps (2 à 3 selon les cœurs)."""
    return max(1, min(3, (os.cpu_count() or 2) - (1 if (os.cpu_count() or 2) > 3 else 0)))


def ecrire_png(data_url, chemin):
    """Une image « data:image/png;base64,… » → fichier (nom temporaire renommé au succès) ; → (largeur, hauteur)."""
    brut = base64.b64decode(data_url.split(',', 1)[1])
    if brut[:8] != b'\x89PNG\r\n\x1a\n':
        raise ErreurDuel('miniature : pas une image PNG')
    tmp = chemin + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(brut)
    os.replace(tmp, chemin)
    return int.from_bytes(brut[16:20], 'big'), int.from_bytes(brut[20:24], 'big')


async def _rendre_async(S, url, base, apercu, n_ouvriers, journal, couverture_):
    """Les scènes, rendues par plusieurs pages en parallèle (une page = un contexte = un processus de rendu) : chaque
    page prend la plus longue scène restante, la pousse image par image dans son ffmpeg (fichier temporaire .mp4
    renommé au succès). → [fichiers des scènes dans l'ordre]."""
    from playwright.async_api import async_playwright
    ff = __import__('video_basket').ffmpeg_bin()
    lw, lh = S.get('taille') or FORMATS['vertical']
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--disable-gpu'])
        try:
            async def page_prete():
                ctx = await b.new_context(viewport={'width': int(lw), 'height': int(lh)}, device_scale_factor=1)
                pg = await ctx.new_page()
                erreurs = []
                pg.on('pageerror', lambda e: erreurs.append(str(e)))
                await pg.goto(url)
                await pg.wait_for_function('window.charger !== undefined')
                await pg.evaluate('s => window.charger(s)', S)
                if erreurs:
                    raise ErreurDuel('scène : ' + erreurs[0][:200])
                return pg, erreurs
            if apercu or couverture_:
                pg, erreurs = await page_prete()
                if couverture_:
                    ecrire_png(await pg.evaluate('() => window.couverture()'), couverture_)
                    journal('  miniature : ' + os.path.basename(couverture_))
                for t in apercu or []:
                    ecrire_png(await pg.evaluate("t => window.image(t, 'image/png')", float(t)), f'{base}_{float(t):05.2f}.png')
                if erreurs:
                    raise ErreurDuel('scène : ' + erreurs[0][:200])
                if apercu:
                    return []
            file = sorted(scenes(S), key=lambda x: -(x[2] - x[1]))
            fait = {}
            LOT = 6

            async def ouvrier():
                pg, erreurs = await page_prete()
                while file:
                    nom_s, i0, i1 = file.pop(0)
                    final, tmp = f'{base}.{nom_s}.mp4', f'{base}.{nom_s}.tmp.mp4'
                    pr = await asyncio.create_subprocess_exec(
                        ff, '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(IPS), '-c:v', 'mjpeg', '-i', '-',
                        # 1086 : débit plafonné (une vidéo de 38 s reste sous les 50 Mo qu'accepte Telegram)
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-maxrate', '7M', '-bufsize', '14M',
                        '-pix_fmt', 'yuv420p', '-r', str(IPS), tmp,
                        stdin=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                    for k in range(i0, i1, LOT):
                        lot = await pg.evaluate('([a, b, ips]) => { const o = []; for (let k = a; k < b; k++) o.push(window.image(k / ips)); return o; }',
                                                [k, min(i1, k + LOT), IPS])
                        for data in lot:
                            pr.stdin.write(base64.b64decode(data.split(',', 1)[1]))
                        await pr.stdin.drain()
                    pr.stdin.close()
                    err = (await pr.stderr.read()).decode('utf-8', 'replace')
                    if await pr.wait() != 0:
                        raise ErreurDuel('ffmpeg a échoué (scène) : ' + err[-300:].replace('\n', ' '))
                    os.replace(tmp, final)
                    fait[nom_s] = final
                    journal(f'  scène {nom_s} : {i1 - i0} images')
                if erreurs:
                    raise ErreurDuel('scène : ' + erreurs[0][:200])
            await asyncio.gather(*[ouvrier() for _ in range(max(1, n_ouvriers))])
            return [fait[nom_s] for nom_s, _, _ in scenes(S)]
        finally:
            await b.close()


_SONS = {}


def rendre(S, sortie, nom, apercu=None, son=True, journal=print, page='basket/video_duel_scene.html', ouvriers=None):
    """Une vidéo : une scène = un fichier encodé (nom temporaire en .mp4, renommé si ffmpeg réussit), puis concat sans
    réencodage, puis le son (-c:v copy). 1086 : les scènes sont rendues en parallèle (ouvriers_defaut()) ; avec la
    verticale, la miniature <nom>_cover.png (1080×1920)."""
    import video_basket as VB
    os.makedirs(sortie, exist_ok=True)
    srv = VB.servir(RACINE)
    url = f'http://127.0.0.1:{srv.server_address[1]}/{page}'
    base = os.path.join(sortie, nom)
    ff = VB.ffmpeg_bin()
    cover = base + '_cover.png' if S.get('format', 'vertical') == 'vertical' else None
    try:
        morceaux = asyncio.run(_rendre_async(S, url, base, apercu, ouvriers or ouvriers_defaut(), journal, cover))
    finally:
        srv.shutdown()
    if apercu:
        return None
    liste = base + '.liste.txt'
    with open(liste, 'w', encoding='utf-8') as f:
        for mo in morceaux:
            f.write(f"file '{os.path.abspath(mo)}'\n")
    muet, muet_tmp = base + '.muet.mp4', base + '.muet.tmp.mp4'
    _ffmpeg([ff, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', liste, '-c', 'copy', muet_tmp])
    os.replace(muet_tmp, muet)
    mp4, tmp = base + '.mp4', base + '.tmp.mp4'
    if son:
        wav = base + '.wav'
        cle = (S['id'], S['duree'])                      # 1086 : la même bande-son pour les deux formats (calculée une fois)
        if cle not in _SONS:
            _SONS.clear()
            _SONS[cle] = bande_son(S)
        VB.ecrire_wav(wav, _SONS[cle])
        _ffmpeg([ff, '-y', '-loglevel', 'error', '-i', muet, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                 '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', tmp])
        os.remove(wav)
    else:
        _ffmpeg([ff, '-y', '-loglevel', 'error', '-i', muet, '-c', 'copy', '-movflags', '+faststart', tmp])
    os.replace(tmp, mp4)
    for f in morceaux + [liste, muet]:
        try:
            os.remove(f)
        except OSError:
            pass
    return mp4


# ------------------------------------------------------------------------------------------------- Telegram (brouillon)
def envoyer_brouillon(chemin):
    """Le brouillon X sur le Telegram PRIVÉ ; n'écrit jamais le texte dans le journal (public)."""
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    d = charger_json(chemin)
    post, rep = d.get('post') or '', d.get('reponse') or ''
    pq = d.get('pourquoi') or ''                     # 1087 : la phrase du choix automatique (basket/choix_duel.py)
    if pq and mots_refuses(pq):
        pq = ''
    if not post:
        print('Pas de brouillon.')
        return 0
    if mots_refuses(post) or mots_refuses(rep):
        print('::warning::brouillon refusé par le garde-fou : non envoyé')
        return 1
    if not tok or not chat:
        print('::warning::Telegram non configuré : brouillon non envoyé')
        return 1
    import html
    texte = ('🐦 Pour X — publie la vidéo 4:5 ci-dessus avec ce texte (touche-le pour le copier) :\n\n'
             f'<code>{html.escape(post, quote=False)}</code>\n\n↪️ Puis en réponse sous ton post :\n\n<code>{html.escape(rep, quote=False)}</code>')
    if pq:                                           # 1087 : pourquoi ce duel (à ajouter au post si tu veux)
        texte = f'🧠 <code>{html.escape(pq, quote=False)}</code>\n\n' + texte
    corps = urllib.parse.urlencode({'chat_id': chat, 'text': texte, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true'}).encode()
    try:
        with urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=corps, timeout=20) as r:
            ok = r.status == 200 and json.loads(r.read().decode()).get('ok', False)
    except Exception as x:  # noqa: BLE001
        print('::warning::brouillon X non envoyé :', type(x).__name__)
        return 1
    print('Brouillon X envoyé.' if ok else '::warning::brouillon X refusé par Telegram')
    return 0 if ok else 1


# ------------------------------------------------------------------------------------------------- entrée
def lire_coffre():
    import r2_io
    cf = r2_io.client(quiet=True)
    if cf is None:
        raise ErreurDuel('coffre R2 indisponible')
    out = {}
    for cle in ('site/algo/basket.json', 'site/algo/nba.json', 'site/algo/basket_suivi.json', 'site/algo/nba_suivi.json'):
        try:
            out[cle] = json.loads(cf.get(cle) or b'{}')
        except (ValueError, TypeError):
            out[cle] = {}
    return out


def preparer(docs, suivis, mid='', j1='', j2='', pbp='', reseau=True):
    """(match, scénario) — ErreurDuel si le duel n'est pas possible."""
    m = trouver_match(docs, mid)
    if not m:
        raise ErreurDuel('match introuvable dans les fichiers du site')
    if not termine(m):
        raise ErreurDuel("match pas terminé (ou feuille finale absente) : pas de duel")
    a, b = choisir_joueurs(m, j1, j2)
    P = lire_pbp(m, pbp, reseau)
    if not P:
        raise ErreurDuel('jeu par jeu introuvable pour ce match')
    comp = m.get('comp') if m.get('comp') in PERIODE else 'E'
    att = attaques(evenements(P), a, b, comp)
    verifier_points(att, a, b)
    suivi = suivis.get('N' if comp == 'N' else 'E') or {}
    proj = [projection_publiee(suivi, m, a), projection_publiee(suivi, m, b)]
    S = scenario(m, a, b, att, proj, couleurs_duel(m, P), P.get('numeros') or {})
    return m, S


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--match', default='')
    ap.add_argument('--joueur1', default='')
    ap.add_argument('--joueur2', default='')
    ap.add_argument('--source', default=os.path.join(RACINE, 'site', 'algo', 'basket.json'))
    ap.add_argument('--nba', default=os.path.join(RACINE, 'site', 'algo', 'nba.json'))
    ap.add_argument('--suivi', default=os.path.join(RACINE, 'site', 'algo', 'basket_suivi.json'))
    ap.add_argument('--suivi-nba', default=os.path.join(RACINE, 'site', 'algo', 'nba_suivi.json'))
    ap.add_argument('--coffre', action='store_true')
    ap.add_argument('--pbp', default='', help='un résumé ESPN ou un PlayByPlay déjà téléchargé (essai, sans réseau)')
    ap.add_argument('--hors-ligne', action='store_true', help='jamais de réseau (jeu par jeu du dépôt ou --pbp)')
    ap.add_argument('--sortie', default='videos')
    ap.add_argument('--sans-x', action='store_true', help='la verticale seule (sans la version X 4:5)')
    ap.add_argument('--sans-son', action='store_true')
    ap.add_argument('--apercu', default='')
    ap.add_argument('--envoyer-brouillon', default='')
    # 1087 (19/12/2026, Lucas : « un réel duel ») : le duel choisi par basket/choix_duel.py, la version courte
    ap.add_argument('--choix', default='', help='fichier du choix (basket/choix_duel.py) : match, joueurs, pourquoi')
    ap.add_argument('--court', action='store_true', help='aussi la version courte 15-20 s (duel_<id>_court.mp4)')
    ap.add_argument('--court-seul', action='store_true', help='la version courte seulement (essai)')
    ap.add_argument('--rendu', choices=tuple(PAGES), default='2d', help='1087 : 2d (défaut) ou 3d (la caméra tourne autour des joueurs)')
    a = ap.parse_args(argv)
    if a.envoyer_brouillon:
        return envoyer_brouillon(a.envoyer_brouillon)
    pourquoi_1087 = ''
    if a.choix:                                          # 1087 : le choix automatique passe avant --match / --joueur*
        ch = charger_json(a.choix)
        a.match, a.joueur1, a.joueur2 = str(ch.get('match') or ''), str(ch.get('joueur1') or ''), str(ch.get('joueur2') or '')
        pourquoi_1087 = '' if mots_refuses(ch.get('pourquoi') or '') else str(ch.get('pourquoi') or '')
    try:
        if a.coffre:
            C = lire_coffre()
            docs = [C['site/algo/basket.json'], C['site/algo/nba.json']]
            suivis = {'E': C['site/algo/basket_suivi.json'], 'N': C['site/algo/nba_suivi.json']}
        else:
            docs = [charger_json(a.source), charger_json(a.nba)]
            suivis = {'E': charger_json(a.suivi), 'N': charger_json(a.suivi_nba)}
        m, S = preparer(docs, suivis, a.match.strip(), a.joueur1.strip(), a.joueur2.strip(), a.pbp, not a.hors_ligne)
    except ErreurDuel as e:
        print(f'::error::duel impossible : {e}')
        return 1
    print(f"Duel : {S['id']} · {len(S['attaques'])} actions · {S['duree']:.1f} s")   # ni nom ni chiffre de joueur
    os.makedirs(a.sortie, exist_ok=True)
    nom = f"duel_{S['id']}"
    with open(os.path.join(a.sortie, nom + '_brouillon.json'), 'w', encoding='utf-8') as f:
        json.dump({'post': S['brouillon'][0], 'reponse': S['brouillon'][1], **({'pourquoi': pourquoi_1087} if pourquoi_1087 else {})},
                  f, ensure_ascii=False)
    apercu = [float(x) for x in a.apercu.split(',') if x.strip()] or None
    for fm in (() if a.court_seul else ('vertical',) if a.sans_x else ('vertical', 'x')):
        t0 = time.time()
        S2 = dict(S, format=fm, taille=list(FORMATS[fm]))
        f = rendre(S2, a.sortie, nom + ('_x' if fm == 'x' else ''), apercu, son=not a.sans_son, page=PAGES[a.rendu])
        if f:
            print(f'Vidéo ({fm}) : {f} · {os.path.getsize(f) / 1e6:.1f} Mo · rendue en {time.time() - t0:.0f} s')
    if (a.court or a.court_seul) and not apercu:         # 1087 : la version courte (montage des mêmes scènes, même son)
        import video_duel_court as VC
        t0 = time.time()
        f, plan = VC.rendre_court(S, a.sortie, nom + '_court', son=not a.sans_son, page=PAGES[a.rendu])
        print(f"Vidéo (courte) : {f} · {plan['duree']:.1f} s · {os.path.getsize(f) / 1e6:.1f} Mo · rendue en {time.time() - t0:.0f} s")
    return 0


if __name__ == '__main__':
    sys.exit(main())
