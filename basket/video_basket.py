#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/video_basket.py — paquet 850 (10/12/2026, Lucas : « des animations pour annoncer les matchs […] que l'on
partagerait aussi sur les autres réseaux »). L'équivalent basket de la vidéo 3D du tennis : « L'ALGO REJOUE LE MATCH ».

Vidéo verticale 1080×1920 (Shorts, Reels, TikTok, X), ~30 s, MP4 H.264 + son :
  1. l'affiche (les deux noms qui se percutent, compétition, heure de Paris) ;
  2. le MATCH TYPE de l'algo rejoué en accéléré sur un terrain vu de dessus : chaque panier s'allume à l'endroit du tir
     (la carte des tirs se construit), tableau d'affichage, fin de chaque quart-temps, séries (« 10-0 »), et la barre
     du % de l'algo qui bouge à chaque panier ; la dernière minute et demie au ralenti, ballon visible ;
  3. la carte de fin : le % PUBLIÉ de l'algo (celui du site), le score attendu, les joueurs à suivre, l'adresse.

RÈGLE (écrite avant tout calcul ; rien ici ne touche au % ni au score attendu publiés) :
  - Le match type sort du modèle par possessions de l'algo (étude 747) avec les chiffres PUBLIÉS du match : chaque
    équipe joue N possessions (72 en Europe, 99 en NBA) ; ses points par possession = score attendu / N ; la part de
    ses points venue des tirs à 3, à 2 et des lancers francs = celle de ses joueurs attendus (sinon 30/50/20).
  - 20 000 matchs sont tirés (graine fixée par le match : la même vidéo à chaque lancement). Parmi ceux que gagne le
    favori de l'algo, sans égalité, le match type est le plus proche du SCORE ATTENDU publié, à la fin de chaque
    quart-temps (un quart du score attendu par quart-temps) : la vidéo raconte le match que l'algo attend, gagné par
    son favori (comme le tennis : le match représentatif des victoires du favori).
  - Le % affiché à la fin est TOUJOURS le % publié sur le site (p_dom), jamais un % recalculé ici. La barre du % pendant
    le match part de ce % publié et suit le score du match type (loi normale des possessions restantes).
  - Les marqueurs du match type sont tirés au sort parmi les joueurs attendus, au prorata de leurs paniers attendus
    (tirs à 3, à 2, lancers) : c'est un match TYPE, la vidéo le dit en toutes lettres.
  - Aucun prix, aucun conseil : les textes passent le même garde-fou que les posts X (MOTS_INTERDITS).

Usage :
  python basket/video_basket.py [--match ID] [--source basket.json] [--nba nba.json] [--lang fr|en]
                                [--sortie dossier] [--apercu 1.0,8.5,…] [--sans-son] [--coffre]
  --match : E2026_150, N2026_401937107… (vide : le premier match offert du jour, EuroLeague d'abord, puis la NBA)
  --joueur : E:P003469, N:3157465… (paquet 851) : la CARTE JOUEUR animée (~19 s) au lieu du match
  --coffre : lit site/algo/basket.json et site/algo/nba.json au coffre R2 (le workflow) ; sinon --source / --nba.
  --apercu : quelques images PNG aux instants donnés (secondes), sans vidéo — pour vérifier.
Sortie : <sortie>/basket_<id>_<lang>.mp4 (et rien d'autre). Navigateur : Playwright (Chromium) ; ffmpeg ; numpy.

1063 (17/12/2026, Lucas : « le même niveau de rendu que la nouvelle vidéo foot ») — NOUVEAU RENDU DU MATCH :
  - une salle de basket vue en 3/4 (parquet à lames avec reflets, raquettes, ligne à 3 points, tribunes sombres,
    projecteurs, panneaux sans texte), 10 petits joueurs stylisés (5 contre 5, couleurs de la charte : cyan pour
    l'équipe à domicile, rose pour l'équipe à l'extérieur ; aucun logo, aucun écusson, aucune marque, aucun vrai
    maillot), des paniers dont le filet bouge, une caméra qui suit le ballon ; le film (joueurs, ballon, caméra) est
    calculé par basket/film_basket.py, qui dit aussi QUELLES possessions on voit jouer (sa règle de montage) ;
  - un tableau d'affichage « télé » (quart-temps, chrono), des bandeaux inclinés (FIN DU 1er QT, MI-TEMPS, TERMINÉ),
    des ralentis, des sons synthétisés ici (aucun fichier téléchargé) ;
  - l'écran de fin garde exactement les mêmes informations et les mêmes chiffres, affichés directement (aucun compteur) ;
  - une ACCROCHE dès la première image (règle plus bas, fonction accroche) ;
  - deux formats : la verticale 1080×1920 (Shorts, Reels) et 1080×1350 (4:5) pour X (--format).
Le match type, sa règle, ses scores, ses marqueurs et la barre du % ne changent pas.

RÈGLE DE L'ACCROCHE (1063, écrite avant le code) : une grosse question courte, la même à chaque lancement, tirée
du pronostic PUBLIÉ (le % de victoire du site et ses deux équipes, rien d'autre). Le favori est l'équipe à 50 % ou plus
(comme le match type) ; son % est arrondi comme sur l'écran de fin.
  - favori à 70 % ou plus : « Qui peut arrêter {favori} ? » (sinon « Qui peut arrêter le favori ? ») ;
  - favori entre 58 et 70 % : « {%} % pour {favori} : ça tient ? » (sinon « {%} % pour le favori : ça tient ? ») ;
  - sous 58 % : « {domicile} ou {extérieur} : qui craque ? » (sinon « Qui craque dans le dernier quart ? »).
  En anglais : « Can anyone stop {fav}? », « {%}% for {fav}: will it hold? », « {A} or {B}: who blinks first? »
  (mêmes replis). On prend la première forme qui tient en 45 caractères et passe le garde-fou des mots interdits ;
  jamais de prix, jamais de mot de pari, aucun conseil. Elle sert aussi de première ligne au brouillon X et ouvre le
  titre du Short (si le titre tient en 100 caractères).
"""
import argparse
import base64
import datetime as dt
import functools
import hashlib
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)

IPS = 30
N_SIM = 20000
N_POSS = {'E': 72, 'U': 72, 'N': 99}                    # possessions par équipe (rythme moyen de chaque ligue)
PARTS = {'E': (0.30, 0.50, 0.20), 'U': (0.30, 0.50, 0.20), 'N': (0.36, 0.46, 0.18)}
PERIODE = {'E': 600, 'U': 600, 'N': 720}                # secondes par quart-temps
COMPS = {'E': 'EuroLeague', 'U': 'EuroCup', 'N': 'NBA'}
PERTE = 0.13                                            # part des possessions sans tir (perte de balle) parmi les 0 point
# 1063 (17/12/2026, Lucas : « le même niveau de rendu que la vidéo foot ») : la chronologie du match vient du montage de
# basket/film_basket.py (temps forts, volets, ralentis) ; les deux formats de la vidéo
FORMATS = {'vertical': (1080, 1920), 'x': (1080, 1350)}
ACCROCHE_MAX = 45
PARIS = dt.timezone(dt.timedelta(hours=1))
try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo('Europe/Paris')
except Exception:  # noqa: BLE001
    pass
# le garde-fou des textes publics (mots coupés : ce fichier ne contient pas les mots eux-mêmes)
MOTS_INTERDITS = re.compile(r'(?<![\wÀ-ÿ])(' + '|'.join(['co' + 'tes?', 'pa' + 'ri', 'pa' + 'rier', 'pa' + 'riez', 'mar' + 'ch[ée]s?',
                                                           'pin' + 'nacle', 'va' + 'lue', 'mi' + 'ses?', 'book' + 'makers?', 'b' + 'ets?']) + r')(?![\wÀ-ÿ])', re.I)

TXT = {
    'fr': {'rejoue': "L'ALGO REJOUE LE MATCH", 'sous': 'le match type parmi {n} simulations', 'qt': 'QT ', 'prol': 'PROL.',
           'fin_qt': ['FIN DU 1er QT', 'MI-TEMPS', 'FIN DU 3e QT'], 'termine': 'TERMINÉ', 'serie': 'SÉRIE',
           'barre': "Le % de l'algo pendant le match type", 'ralenti': 'RALENTI',
           # 1063 (17/12/2026, Lucas : « même niveau de rendu que la vidéo foot ») : les étiquettes du nouveau rendu
           'temps_forts': 'MATCH TYPE · TEMPS FORTS', 'contre': 'CONTRE !', 'score_final': 'SCORE FINAL', 'a3': 'À 3 POINTS',
           'interception': 'INTERCEPTION', 'fin_match': 'LA FIN DU MATCH',
           'decisif': 'LE PANIER QUI FAIT BASCULER LE MATCH', 'match_type': 'Le match type', 'avant': "AVANT LE MATCH, L'ALGO DONNE",
           'attendu': 'Score attendu', 'suivre': 'À SUIVRE · POINTS ATTENDUS', 'rodage': "NBA en rodage : l'algo apprend encore",
           'publie': 'Le % est publié avant le match, puis comparé au résultat.', 'paris': '(heure de Paris)', 'pts': 'pts', 'lf': 'lancer franc'},
    'en': {'rejoue': 'THE ALGO REPLAYS THE GAME', 'sous': 'the typical game out of {n} simulations', 'qt': 'Q', 'prol': 'OT',
           'fin_qt': ['END OF Q1', 'HALFTIME', 'END OF Q3'], 'termine': 'FINAL', 'serie': 'RUN',
           'barre': "The algo's % during the typical game", 'ralenti': 'REPLAY',
           'temps_forts': 'TYPICAL GAME · HIGHLIGHTS', 'contre': 'BLOCKED!', 'score_final': 'FINAL SCORE', 'a3': 'FROM DOWNTOWN',
           'interception': 'STEAL', 'fin_match': 'CRUNCH TIME',
           'decisif': 'THE BASKET THAT TURNS THE GAME', 'match_type': 'Typical game', 'avant': 'BEFORE THE GAME, THE ALGO GIVES',
           'attendu': 'Expected score', 'suivre': 'PLAYERS TO WATCH · EXPECTED POINTS', 'rodage': 'NBA in its learning phase',
           'publie': 'The % is published before the game, then checked against the result.', 'paris': '(Paris time)', 'pts': 'pts', 'lf': 'free throw'},
}
JOURS = {'fr': ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'],
         'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
MOIS = {'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
        'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}


# ------------------------------------------------------------------------------------------------- noms
EN = {'Valence': 'Valencia', 'Barcelone': 'Barcelona', 'Virtus Bologne': 'Virtus Bologna', 'Venise': 'Venice',
      'Hapoel Jérusalem': 'Hapoel Jerusalem', 'Francfort': 'Frankfurt', 'Naples': 'Napoli', 'Partizan Belgrade': 'Partizan Belgrade'}


def nom_equipe(eq, comp, lang='fr'):
    """Le nom usuel (paquet 849) : « Fenerbahçe » ; la NBA garde le nom ESPN (« LA Clippers »). En anglais, les villes
    en anglais (« Valencia »)."""
    n = str((eq or {}).get('nom') or (eq or {}).get('code') or '')
    if comp == 'N' or re.search(r'[a-z]', n):
        return n
    import pages_basket as PB
    u = PB.nom_usuel(n)
    return EN.get(u, u) if lang == 'en' else u


def nom_joueur(n):
    """« VEZENKOV, SASHA » → « Sasha Vezenkov » (la règle des pages Google) ; la NBA est déjà bien écrite."""
    n = str(n or '').strip()
    if ',' not in n:
        return n
    import pages_basket as PB
    return PB.nom_joueur(n)


def nom_court_joueur(n):
    """« VEZENKOV, SASHA » → « Vezenkov » ; « Victor Wembanyama » → « Wembanyama » ; « Tyty Washington Jr. » → « Washington »."""
    p = [w for w in nom_joueur(n).split() if not re.fullmatch(r'(Jr|Sr)\.?|I{2,3}|IV', w)]
    return ' '.join(p[1:]) if len(p) > 1 else (p[0] if p else '')


# ------------------------------------------------------------------------------------------------- le match type
def _v(j, k):
    s = (j.get('s') or {}).get(k)
    return float(s[0]) if isinstance(s, (list, tuple)) and s and isinstance(s[0], (int, float)) else 0.0


def joueurs_attendus(m, cote):
    """[(nom, t3, t2, lf, pts)] des joueurs attendus (les absents annoncés n'y sont pas)."""
    out = []
    for j in (m.get('joueurs') or {}).get(cote) or []:
        if not j.get('s') or j.get('absent'):
            continue
        t3, lf = _v(j, 't3_reussis'), _v(j, 'lf_reussis')
        t2 = _v(j, 't2_reussis') or max(0.0, _v(j, 'tirs_reussis') - t3)
        out.append((str(j.get('nom') or ''), t3, t2, lf, _v(j, 'points'), _v(j, 't3_tentes'), _v(j, 't2_tentes') or max(0.0, _v(j, 'tirs_tentes') - _v(j, 't3_tentes'))))
    return out


def parts_equipe(J, comp):
    """Part des points venue des tirs à 3, à 2, des lancers (celle des joueurs attendus) et part des tirs à 3 tentés."""
    p3, p2, p1 = sum(3 * x[1] for x in J), sum(2 * x[2] for x in J), sum(x[3] for x in J)
    t = p3 + p2 + p1
    a3, a2 = sum(x[5] for x in J), sum(x[6] for x in J)
    parts = (p3 / t, p2 / t, p1 / t) if t > 20 else PARTS[comp]
    return parts, (a3 / (a3 + a2) if a3 + a2 > 10 else 0.38)


def loi_possession(ppp, parts):
    """P(0), P(1), P(2), P(3) points sur une possession (comme etude_possessions.loi_points)."""
    p3, p2, p1 = ppp * parts[0] / 3, ppp * parts[1] / 2, ppp * parts[2]
    v = np.array([max(1e-9, 1 - p3 - p2 - p1), p1, p2, p3])
    return v / v.sum()


def graine(mid):
    return int(hashlib.sha256(str(mid).encode()).hexdigest()[:8], 16)


def score_affiche(m):
    """1076 (18/12/2026, Lucas : « lorsqu'un % de matchs comme le 53-47, que ça ne fasse pas égalité sur le score
    proposé ») : le score attendu de l'écran de fin, [domicile, extérieur] en entiers, jamais à égalité, dans le sens
    du % (basket/score_affiche.py, la règle du site). Le match type, lui, part toujours des scores du fichier."""
    if ICI not in sys.path:
        sys.path.insert(0, ICI)
    try:
        import score_affiche as SA
    except ImportError:                         # checkout partiel sans le module : l'arrondi simple d'avant, jamais d'échec
        return [round(float(m['score_dom'])), round(float(m['score_ext']))]
    return list(SA.score_match(m))


def match_type(m, n_sim=N_SIM):
    """Le scénario du match type : liste des possessions [(équipe 0/1, points)], quart-temps, réglages."""
    comp = m.get('comp') if m.get('comp') in COMPS else 'E'
    N = N_POSS[comp]
    sd, se = float(m['score_dom']), float(m['score_ext'])
    Jd, Je = joueurs_attendus(m, 'dom'), joueurs_attendus(m, 'ext')
    (qd, a3d), (qe, a3e) = parts_equipe(Jd, comp), parts_equipe(Je, comp)
    vd, ve = loi_possession(sd / N, qd), loi_possession(se / N, qe)
    rng = np.random.default_rng(graine(m['id']))
    D = rng.choice(4, size=(n_sim, N), p=vd).astype(np.int16)
    E = rng.choice(4, size=(n_sim, N), p=ve).astype(np.int16)
    fin = [round(N * k / 4) for k in (1, 2, 3, 4)]
    cd = np.stack([D[:, :f].sum(1) for f in fin], 1)
    ce = np.stack([E[:, :f].sum(1) for f in fin], 1)
    fav_dom = float(m['p_dom']) >= 50
    ok = (cd[:, 3] > ce[:, 3]) if fav_dom else (ce[:, 3] > cd[:, 3])
    X = np.concatenate([cd, ce], 1).astype(float)[ok]
    moy = np.array([sd * q / 4 for q in (1, 2, 3, 4)] + [se * q / 4 for q in (1, 2, 3, 4)])
    k = int(np.flatnonzero(ok)[int(np.argmin(((X - moy) ** 2).sum(1)))])
    return {'comp': comp, 'N': N, 'dom': D[k].tolist(), 'ext': E[k].tolist(), 'lois': (vd, ve), 'a3': (a3d, a3e),
            'joueurs': (Jd, Je), 'fav_dom': fav_dom, 'n_sim': n_sim, 'moyenne': moy.tolist()}


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def phi_inv(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if phi(mid) < p else (lo, mid)
    return (lo + hi) / 2


# ------------------------------------------------------------------------------------------------- l'accroche
def pct_affiche(p):
    """Le % entier affiché (écran de fin, accroche) : arrondi au plus proche, ,5 vers le haut (comme Math.round)."""
    return int(math.floor(float(p) + 0.5))


def accroche(m, lang='fr', noms=None):
    """1063 : la grosse question de la première seconde (règle en tête du module). Chaîne vide si rien ne passe."""
    comp = m.get('comp') if m.get('comp') in COMPS else 'E'
    noms = noms or [nom_equipe(m.get('dom'), comp, lang), nom_equipe(m.get('ext'), comp, lang)]
    p = float(m['p_dom'])
    fav = 0 if p >= 50 else 1
    pf = p if fav == 0 else 100 - p
    v, F = pct_affiche(pf), noms[fav]
    nb = '\u00a0'
    if lang == 'fr':
        if pf >= 70:
            L = [f'Qui peut arrêter {F}{nb}?', f'Qui peut arrêter le favori{nb}?']
        elif pf >= 58:
            L = [f'{v}{nb}% pour {F}{nb}: ça tient{nb}?', f'{v}{nb}% pour le favori{nb}: ça tient{nb}?']
        else:
            L = [f'{noms[0]} ou {noms[1]}{nb}: qui craque{nb}?', f'Qui craque dans le dernier quart{nb}?']
    else:
        if pf >= 70:
            L = [f'Can anyone stop {F}?', 'Can anyone stop the favorite?']
        elif pf >= 58:
            L = [f'{v}% for {F}: will it hold?', f'{v}% for the favorite: will it hold?']
        else:
            L = [f'{noms[0]} or {noms[1]}: who blinks first?', 'Who blinks in the fourth quarter?']
    return next((x for x in L if len(x) <= ACCROCHE_MAX and not MOTS_INTERDITS.search(x)), '')


# ------------------------------------------------------------------------------------------------- le scénario
def endroit(rng, pts, attaque_haut, comp):
    """Où le tir est pris (mètres : x de 0 à 15, y de 0 à 28 ; panier du haut en (7.5, 1.575))."""
    by = 1.575
    if pts == 1:
        x, y = 7.5 + rng.uniform(-0.5, 0.5), 5.8 + rng.uniform(-0.2, 0.2)
    elif pts == 3:
        r = (7.24 if comp == 'N' else 6.75) + rng.uniform(0.25, 1.3)
        a = rng.uniform(-1.45, 1.45)
        x, y = 7.5 + r * math.sin(a), by + r * math.cos(a)
        x = min(max(x, 0.45), 14.55)
        if abs(x - 7.5) > 6.4:
            y = min(y, rng.uniform(1.0, 2.6))
    else:
        r = 0.6 + 5.0 * rng.random() ** 1.6
        a = rng.uniform(-1.4, 1.4)
        x, y = 7.5 + r * math.sin(a), max(0.6, by + r * math.cos(a))
    return (x, y) if attaque_haut else (15 - x, 28 - y)


NUMEROS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 20, 21, 22, 23, 24, 25, 30, 31, 32, 33, 34, 41, 44, 55]


def scenario(m, lang='fr', n_sim=N_SIM, film_on=True):
    """Tout ce que la scène dessine : rien n'est tiré au sort dans le navigateur (même vidéo à chaque lancement).
    1063 : le match type et le tableau sont calculés comme avant ; le montage, le film et les sons viennent de
    film_basket (film_on=False : sans le film, pour des essais rapides)."""
    import film_basket as FB
    import random
    T = TXT[lang]
    mt = match_type(m, n_sim)
    comp, N = mt['comp'], mt['N']
    P_, G_ = PERIODE[comp], 4 * PERIODE[comp]
    rng = np.random.default_rng(graine(m['id']) + 1)
    vd, ve = mt['lois']
    mu = [float((v * np.arange(4)).sum()) for v in (vd, ve)]
    var = [float((v * np.arange(4) ** 2).sum()) - x * x for v, x in zip((vd, ve), mu)]
    p0 = float(m['p_dom']) / 100
    sd0 = math.sqrt(N * (var[0] + var[1]))
    k_pts = phi_inv(p0) * sd0 - N * (mu[0] - mu[1])          # le % de départ = le % publié
    noms = [nom_equipe(m.get('dom'), comp, lang), nom_equipe(m.get('ext'), comp, lang)]
    J = mt['joueurs']
    # 1063 : les cinq joueurs dessinés de chaque équipe = ses cinq meilleurs marqueurs attendus (place 0 = le meneur) ;
    # un panier va au joueur dessiné qui porte le nom du marqueur, un tir manqué à un joueur tiré au sort (graine du match)
    places = [[nom_court_joueur(x[0]) for x in sorted(Jc, key=lambda y: -y[4])[:5]] for Jc in J]
    rs = random.Random(graine(m['id']) + 5)
    ev, sc = [], [0, 0]
    for i in range(2 * N):
        e, kk = i % 2, i // 2
        pts = (mt['dom'] if e == 0 else mt['ext'])[kk]
        g = (i + 0.5 + rng.uniform(-0.3, 0.3)) * G_ / (2 * N)
        rate = pts == 0
        if rate and rng.random() < PERTE:
            typ, xy = 'perte', None
        else:
            typ = ('3' if rng.random() < mt['a3'][e] else '2') if rate else {1: 'lf', 2: '2', 3: '3'}[pts]
            xy = endroit(rng, {'lf': 1, '2': 2, '3': 3}[typ], e == 0, comp)
        sc[e] += pts
        qui = None
        if pts and J[e]:
            col = {3: 1, 2: 2, 1: 3}[pts]
            w = np.array([max(1e-6, x[col]) for x in J[e]])
            qui = nom_court_joueur(J[e][int(rng.choice(len(w), p=w / w.sum()))][0])
        reste = max(0.0, 1 - (i + 1) / (2 * N))
        z = (sc[0] - sc[1] + reste * N * (mu[0] - mu[1]) + k_pts * reste) / max(1e-6, math.sqrt(max(reste, 1e-4) * N * (var[0] + var[1])))
        p = phi(z) if reste > 1e-9 else (1.0 if sc[0] > sc[1] else 0.0)
        slot = places[e].index(qui) if qui in places[e] else ([0, 1, 2, 1, 2][rs.randrange(5)] if typ == '3' else rs.randrange(5))
        ev.append({'g': round(g, 2), 'e': e, 'pts': int(pts), 'type': typ,
                   'x': None if xy is None else round(xy[0], 2), 'y': None if xy is None else round(xy[1], 2),
                   'qui': qui, 's': [sc[0], sc[1]], 'p': round(100 * p, 1), 'slot': slot})
    # les séries (au moins 8 points de suite)
    series, cur = [], None
    for i, x in enumerate(ev):
        if not x['pts']:
            continue
        if cur and cur['e'] == x['e']:
            cur['pts'] += x['pts']
            cur['fin'] = i
        else:
            if cur and cur['pts'] >= 8:
                series.append(cur)
            cur = {'e': x['e'], 'pts': x['pts'], 'debut': i, 'fin': i}
    if cur and cur['pts'] >= 8:
        series.append(cur)
    M = FB.montage(ev, P_, G_, series)                        # remplit ev[i]['t'] et ev[i]['lent']
    for s_ in series:
        s_['t0'] = ev[s_['debut']]['t']
        s_['t1'] = ev[s_['fin']]['t'] + 1.2
    # le panier qui fait basculer : celui après lequel le vainqueur mène jusqu'au bout
    gagnant = 0 if sc[0] > sc[1] else 1
    decisif = None
    for i in range(len(ev) - 1, -1, -1):
        d = ev[i]['s'][gagnant] - ev[i]['s'][1 - gagnant]
        if d <= 0:
            break
        if ev[i]['pts'] and ev[i]['e'] == gagnant:
            decisif = i
    if decisif is not None and not ev[decisif]['lent']:
        decisif = None
    quarts = []
    for q in (1, 2, 3, 4):
        avant = [x for x in ev if x['g'] < q * P_]
        quarts.append(avant[-1]['s'] if avant else [0, 0])
    top = []
    for c, Jc in enumerate(J):
        L = sorted(((nom_joueur(x[0]), x[4]) for x in Jc if x[4] > 0), key=lambda y: -y[1])[:2]
        top.append([[n, round(v, 1)] for n, v in L])
    d = None
    try:
        d = dt.datetime.fromisoformat(str(m.get('debut')).replace('Z', '+00:00')).astimezone(PARIS)
    except ValueError:
        pass
    quand = ''
    if d:
        quand = (f"{JOURS[lang][d.weekday()]} {d.day} {MOIS[lang][d.month - 1]} · {d.hour:02d}h{d.minute:02d} {T['paris']}" if lang == 'fr'
                 else f"{JOURS[lang][d.weekday()]}, {MOIS[lang][d.month - 1]} {d.day} · {d.strftime('%I:%M %p').lstrip('0')} {T['paris']}")
    P = float(m['p_dom'])
    fav = 0 if P >= 50 else 1
    rh = random.Random(graine(m['id']) + 7)
    S = {'id': m['id'], 'lang': lang, 'comp': comp, 'comp_nom': COMPS[comp], 'quand': quand, 'rodage': comp == 'N',
         'noms': noms, 'p_dom': P, 'score_attendu': score_affiche(m),
         'final': sc, 'quarts': quarts, 'ev': ev, 'series': series, 'decisif': decisif, 'top': top, 'n_sim': mt['n_sim'],
         'periode': P_, 'G': G_, 'intro': FB.INTRO, 'fin_jeu': M['fin_jeu'], 'duree': M['duree'],
         'pauses': M['pauses'], 'lent_debut': M['lent_debut'], 'fin_match': FB.FIN_MATCH, 'segs': M['segs'], 'txt': T,
         # 1063 : l'accroche, le % entier de l'écran de fin (le même partout), le montage, les numéros (inventés) des maillots
         'accroche': accroche(m, lang, noms), 'fav': fav, 'pct_fav': pct_affiche(P if fav == 0 else 100 - P),
         'volets': [[p_['t0'], p_['t1']] for p_ in M['plans'] if p_['k'] == 'volet'], 'ralentis': M['ralentis'],
         'extraits': [{'t0': p_['t0'], 't1': p_['t1'], 'role': p_['role'], 'ev': p_['ev'],
                       'serie': None if not p_['serie'] else {'e': p_['serie']['e'], 'pts': p_['serie']['pts'], 'fin': p_['serie']['fin']}}
                      for p_ in M['plans'] if p_['k'] == 'extrait'],
         'numeros': [rh.sample(NUMEROS, 5), rh.sample(NUMEROS, 5)], 'ips': IPS, 'gagnant': gagnant,
         'format': 'vertical', 'taille': list(FORMATS['vertical'])}
    if film_on:
        n_img = int(math.ceil(S['duree'] * IPS))
        F = FB.film(graine(m['id']), ev, M, n_img, gagnant)
        S['sons'] = FB.sons_video(F, n_img)
        S['film'] = {k: F[k] for k in ('j', 'b', 'cam', 'sig', 'rate', 'poses', 'filets', 'cercles')}
    for t in textes(S):
        if MOTS_INTERDITS.search(t):
            raise ValueError(f'mot interdit dans un texte de la vidéo : {t!r}')
    return S


def textes(S):
    """Tous les textes que la vidéo peut afficher (pour le garde-fou)."""
    L = [x for v in S['txt'].values() for x in (v if isinstance(v, list) else [v])] + S['noms'] + [S['quand'], S['comp_nom']]
    L += [x['qui'] or '' for x in S['ev']] + [n for c in S['top'] for n, _ in c] + [S.get('accroche') or '']
    return [str(t) for t in L]


# ------------------------------------------------------------------------------------------------- la carte joueur
# 851 (10/12/2026, Lucas : « créer aussi la carte joueur ») : ~15 s, rien que des chiffres réels de la saison (moyennes,
# rang dans la compétition, 10 derniers matchs, adresse au tir) et, s'il a un match à venir, ce que l'algo attend de lui
# (sa fourchette 8 fois sur 10, celle du site). Rang : parmi les joueurs de la même compétition qui ont joué au moins
# 40 % des matchs du plus assidu (et au moins 3) — un rang n'est montré que s'il est dans les 10 premiers.
TXT_J = {
    'fr': {'titre': 'CARTE JOUEUR', 'saison': 'SA SAISON EN {c}', 'pts': 'POINTS', 'reb': 'REBONDS', 'pas': 'PASSES', 'min': 'MINUTES',
           'par': 'par match', 'rang': '{r} {c}', 'rang1': '1er {c}', 'der': 'SES {n} DERNIERS MATCHS · POINTS', 'moy': 'moyenne',
           'adresse': 'ADRESSE AU TIR', 't2': 'À 2 POINTS', 't3': 'À 3 POINTS', 'lf': 'LANCERS', 'prochain': 'PROCHAIN MATCH',
           'contre': 'contre {a}', 'attend': "L'ALGO ATTEND", 'points_att': 'points', 'fourchette': 'entre {a} et {b} points 8 fois sur 10',
           'fin': 'Toutes ses stats, match par match', 'matchs': '{n} matchs', 'profil': 'PROFIL'},
    'en': {'titre': 'PLAYER CARD', 'saison': 'HIS {c} SEASON', 'pts': 'POINTS', 'reb': 'REBOUNDS', 'pas': 'ASSISTS', 'min': 'MINUTES',
           'par': 'per game', 'rang': '{r} {c}', 'rang1': '1st {c}', 'der': 'LAST {n} GAMES · POINTS', 'moy': 'average',
           'adresse': 'SHOOTING', 't2': '2-POINTERS', 't3': '3-POINTERS', 'lf': 'FREE THROWS', 'prochain': 'NEXT GAME',
           'contre': 'vs {a}', 'attend': 'THE ALGO EXPECTS', 'points_att': 'points', 'fourchette': 'between {a} and {b} points 8 times out of 10',
           'fin': 'All his stats, game by game', 'matchs': '{n} games', 'profil': 'PROFILE'},
}


def profils_en():
    """La traduction des profils, celle du site (algo/basket.html, PROFILS_EN) : une seule source."""
    try:
        h = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()
        bloc = h[h.index('const PROFILS_EN = {'):]
        bloc = bloc[:bloc.index('};')]
        return dict(re.findall(r"'([^']+)':\s*'([^']+)'", bloc))
    except (OSError, ValueError):
        return {}


def ordinal(r, lang):
    if lang == 'fr':
        return '1er' if r == 1 else f'{r}e'
    return f"{r}{'th' if 10 <= r % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')}"


def moyennes(j, stats, comp):
    """{cle: moyenne} sur les matchs de la saison (jeux) ; évaluation NBA calculée comme le site (EFF)."""
    ix = {k: 3 + i for i, k in enumerate(stats)}
    J = j.get('jeux') or []

    def m(k):
        v = [g[ix[k]] for g in J if k in ix and len(g) > ix[k] and isinstance(g[ix[k]], (int, float))]
        return sum(v) / len(v) if v else None
    out = {k: m(k) for k in stats}
    if comp == 'N':
        ks = ['points', 'rebonds', 'passes', 'interceptions', 'contres', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'pertes']
        if all(out.get(k) is not None for k in ks):
            o = out
            out['evaluation'] = (o['points'] + o['rebonds'] + o['passes'] + o['interceptions'] + o['contres'] - (o['t2_tentes'] + o['t3_tentes'] - o['t2_reussis'] - o['t3_reussis'])
                                 - (o['lf_tentes'] - o['lf_reussis']) - o['pertes'])
    return out


def scenario_joueur(docs, pid, lang='fr', maintenant=None):
    T, TJ = TXT[lang], TXT_J[lang]
    doc = next((d for d in docs if pid in (d.get('joueurs') or {})), None)
    if doc is None:
        return None
    j = doc['joueurs'][pid]
    comp = j.get('comp') if j.get('comp') in COMPS else ('N' if pid.startswith('N:') else 'E')
    stats = [x['cle'] for x in doc.get('stats') or []]
    if not stats or not j.get('jeux'):
        return None
    moy = moyennes(j, stats, comp)
    # le rang dans la compétition
    pairs = [(k, x) for k, x in doc['joueurs'].items() if x.get('comp', comp) == comp and x.get('jeux')]
    mini = max(3, 0.4 * max(len(x['jeux']) for _, x in pairs))
    pool = {k: moyennes(x, stats, comp) for k, x in pairs if len(x['jeux']) >= mini}
    rangs = {}
    for cle in ('points', 'rebonds', 'passes', 'evaluation'):
        if pid in pool and pool[pid].get(cle) is not None:
            v = sorted((y[cle] for y in pool.values() if y.get(cle) is not None), reverse=True)
            r = 1 + sum(1 for x in v if x > pool[pid][cle] + 1e-9)
            if r <= 10:
                de = ({'E': "de l'EuroLeague", 'U': "de l'EuroCup", 'N': 'de la NBA'} if lang == 'fr' else {'E': 'in the EuroLeague', 'U': 'in the EuroCup', 'N': 'in the NBA'})[comp]
                rangs[cle] = TJ['rang1' if r == 1 else 'rang'].format(r=ordinal(r, lang), c=de)
    ix = {k: 3 + i for i, k in enumerate(stats)}
    der = [[g[0], str(g[1]), g[2], g[ix['points']]] for g in (j['jeux'] or [])[:10] if isinstance(g[ix['points']], (int, float))][::-1]

    def pct(r, t):
        a, b = moy.get(r), moy.get(t)
        return round(100 * a / b) if a is not None and b and b >= 0.8 else None      # moins d'un essai par match : pas de %
    adresse = [[TJ['t2'], pct('t2_reussis', 't2_tentes'), moy.get('t2_reussis'), moy.get('t2_tentes')],
               [TJ['t3'], pct('t3_reussis', 't3_tentes'), moy.get('t3_reussis'), moy.get('t3_tentes')],
               [TJ['lf'], pct('lf_reussis', 'lf_tentes'), moy.get('lf_reussis'), moy.get('lf_tentes')]]
    # le prochain match, et ce que l'algo attend (fourchette 8 fois sur 10 du site)
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    prochain = None
    for m in sorted(doc.get('matchs') or [], key=lambda m: str(m.get('debut'))):
        if m.get('statut') != 'a_venir':
            continue
        for c in ('dom', 'ext'):
            x = next((y for y in (m.get('joueurs') or {}).get(c) or [] if y.get('id') == pid), None)
            sp = (x or {}).get('s', {}).get('points') if x else None
            if isinstance(sp, (list, tuple)) and len(sp) >= 3 and all(isinstance(v, (int, float)) for v in sp[:3]):
                adv = m['ext' if c == 'dom' else 'dom']
                try:
                    d = dt.datetime.fromisoformat(str(m.get('debut')).replace('Z', '+00:00')).astimezone(PARIS)
                except ValueError:
                    d = None
                if d is not None and d < maintenant:
                    continue
                quand = '' if d is None else (f"{JOURS[lang][d.weekday()]} {d.day} {MOIS[lang][d.month - 1]} · {d.hour:02d}h{d.minute:02d}" if lang == 'fr'
                                              else f"{JOURS[lang][d.weekday()]}, {MOIS[lang][d.month - 1]} {d.day} · {d.strftime('%I:%M %p').lstrip('0')}")
                prochain = {'adv': nom_equipe(adv, comp, lang), 'lieu': c, 'quand': quand, 'moy': round(sp[0], 1), 'bas': round(sp[1], 1), 'haut': round(sp[2], 1),
                            'incertain': bool(x.get('incertain'))}
                break
        if prochain:
            break
    prof = j.get('profil') or ''
    if prof and lang == 'en':
        prof = profils_en().get(prof, prof)
    elif prof:
        prof = prof[0].upper() + prof[1:]
    S = {'mode': 'joueur', 'id': 'joueur_' + re.sub(r'[^A-Za-z0-9]', '_', pid), 'lang': lang, 'comp': comp, 'comp_nom': COMPS[comp], 'rodage': comp == 'N',
         'nom': nom_joueur(j.get('nom')), 'equipe': nom_equipe({'nom': j.get('equipe_nom') or j.get('equipe')}, comp, lang), 'profil': prof,
         'n': len(j['jeux']), 'moy': {k: (None if moy.get(k) is None else round(moy[k], 1)) for k in ('points', 'rebonds', 'passes', 'minutes', 'evaluation')},
         'lab_eval': ('ÉVAL' if lang == 'fr' else 'EFF') if comp == 'N' else 'PIR', 'rangs': rangs, 'der': der, 'adresse': adresse,
         'prochain': prochain, 'txt': T, 'txtj': TJ}
    # chronologie : intro, saison, 10 derniers, adresse, (prochain match), fin
    t, parts = 0.0, []
    for nom_, d_ in (('intro', 1.8), ('saison', 3.8), ('der', 3.6), ('adresse', 3.0)) + ((('prochain', 3.8),) if prochain else ()) + (('fin', 3.0),):
        parts.append([nom_, round(t, 3), round(t + d_, 3)])
        t += d_
    S['parts'], S['duree'] = parts, round(t, 3)
    for x in textes_joueur(S):
        if MOTS_INTERDITS.search(x):
            raise ValueError(f'mot interdit dans un texte de la vidéo : {x!r}')
    return S


def textes_joueur(S):
    L = list(S['txt'].values()) + list(S['txtj'].values()) + [S['nom'], S['equipe'], S['profil'], S['comp_nom']] + list(S['rangs'].values())
    L += [x[1] for x in S['der']] + [x[0] for x in S['adresse']]
    if S['prochain']:
        L += [S['prochain']['adv'], S['prochain']['quand']]
    return [str(x) for x in L]


def joueur_du_match(docs, m):
    """857 : le joueur le plus attendu aux points d'un match (les incertains écartés s'il y a mieux), qui a déjà joué
    cette saison (sa carte a besoin de ses matchs) — « VEZENKOV, SASHA » → « E:P003469 »."""
    connus = {k for d in docs for k, j in (d.get('joueurs') or {}).items() if j.get('jeux')}
    L = [(j, c) for c in ('dom', 'ext') for j in ((m.get('joueurs') or {}).get(c) or []) if j.get('id') in connus and _v(j, 'points') > 0]
    if not L:
        return None
    sur = [x for x in L if not x[0].get('incertain')] or L
    return max(sur, key=lambda x: _v(x[0], 'points'))[0]['id']


def joueur_de_match(docs, mid, cote, rang=0):
    """Le meilleur marqueur attendu d'un côté d'un match (pour un essai)."""
    m = choisir(docs, mid)
    L = sorted(((m.get('joueurs') or {}).get(cote) or []), key=lambda x: -_v(x, 'points'))
    return L[rang]['id'] if len(L) > rang else None


# ------------------------------------------------------------------------------------------------- choix du match
def charger(source):
    try:
        with open(source, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def choisir(docs, mid=None, maintenant=None):
    """Le match demandé ; sinon le premier match offert du jour (EuroLeague, EuroCup, puis NBA), sinon le prochain.
    852 : « du jour » = qui commence dans les 20 heures (la nuit NBA de Paris compte pour le jour qui commence)."""
    M = [m for d in docs for m in (d.get('matchs') or [])]
    if mid:
        return next((m for m in M if str(m.get('id')) == mid), None)
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    jour = maintenant.astimezone(PARIS).date().isoformat()

    def ok(m):
        return (m.get('statut') == 'a_venir' and isinstance(m.get('p_dom'), (int, float)) and isinstance(m.get('score_dom'), (int, float))
                and isinstance(m.get('score_ext'), (int, float)))

    def quand(m):
        try:
            return dt.datetime.fromisoformat(str(m.get('debut')).replace('Z', '+00:00'))
        except ValueError:
            return None
    rang = {'E': 0, 'U': 1, 'N': 2}
    C = [m for m in M if ok(m) and quand(m) and quand(m) > maintenant]
    du_jour = [m for m in C if quand(m).astimezone(PARIS).date().isoformat() == jour or quand(m) - maintenant <= dt.timedelta(hours=20)]
    for L in ([m for m in du_jour if m.get('offert')], du_jour, C):
        if L:
            return sorted(L, key=lambda m: (rang.get(m.get('comp'), 3), quand(m)))[0]
    return None


# ------------------------------------------------------------------------------------------------- le son
SR = 48000


class Sons:
    """Les bruits de salle, tirés avec la graine du scénario (la même bande-son à chaque lancement)."""

    def __init__(self, duree, graine_):
        self.rng = np.random.default_rng(graine_)
        self.n = int(duree * SR) + SR // 2
        self.out = np.zeros((self.n, 2), np.float32)

    def bruit_rose(self, k):
        b = np.cumsum(self.rng.standard_normal(k + 8).astype(np.float32)) * 0.02
        return (b - np.convolve(b, np.ones(400) / 400, 'same'))[:k]       # coupe les très basses

    def poser(self, t, s, gain=1.0, pan=0.0):
        i = int(t * SR)
        if i >= self.n or i < 0:
            return
        s = np.asarray(s[:self.n - i], np.float32)
        self.out[i:i + len(s), 0] += s * gain * (1 - max(0, pan))
        self.out[i:i + len(s), 1] += s * gain * (1 + min(0, pan))

    def fond(self, env):
        f = np.convolve(self.bruit_rose(self.n), np.ones(6) / 6, 'same')
        self.out[:, 0] += f * env
        self.out[:, 1] += np.roll(f, 997) * env

    def clameur(self, d=1.2, f=1.0):
        k = int(d * SR)
        b = np.convolve(self.bruit_rose(k), np.ones(4) / 4, 'same')
        return b * np.minimum(1, np.arange(k) / (0.12 * SR)) * np.exp(-np.arange(k) / (d * SR / 3)) * f

    @staticmethod
    def sirene(d=0.8):
        k = int(d * SR)
        x = np.arange(k) / SR
        s = np.sign(np.sin(2 * np.pi * 233 * x)) * 0.5 + np.sign(np.sin(2 * np.pi * 349 * x)) * 0.35
        s = np.convolve(s, np.ones(12) / 12, 'same')
        return s * np.minimum(1, np.arange(k) / 400) * np.minimum(1, (k - np.arange(k)) / 1200)

    @staticmethod
    def rebond():
        x = np.arange(int(0.09 * SR)) / SR
        return np.sin(2 * np.pi * (140 - 500 * x) * x) * np.exp(-x / 0.025)

    def filet(self):
        k = int(0.28 * SR)
        b = self.rng.standard_normal(k)
        return (b - np.convolve(b, np.ones(6) / 6, 'same')) * np.exp(-np.arange(k) / (0.07 * SR)) * 0.5

    @staticmethod
    def cercle():
        x = np.arange(int(0.35 * SR)) / SR
        return sum(np.sin(2 * np.pi * f * x) * a for f, a in ((523, .5), (1270, .3), (2210, .2))) * np.exp(-x / 0.08)

    def souffle(self, d=0.45):
        k = int(d * SR)
        b = np.convolve(self.rng.standard_normal(k), np.ones(24) / 24, 'same') * 4
        return b * np.sin(np.linspace(0, np.pi, k)) * 0.8

    @staticmethod
    def coup(d=0.5):
        x = np.arange(int(d * SR)) / SR
        return np.sin(2 * np.pi * (70 - 40 * x) * x) * np.exp(-x / 0.18)

    @staticmethod
    def tic():
        x = np.arange(int(0.03 * SR)) / SR
        return np.sin(2 * np.pi * 1800 * x) * np.exp(-x / 0.006) * 0.5

    @staticmethod
    def ding():
        x = np.arange(int(0.8 * SR)) / SR
        return (np.sin(2 * np.pi * 880 * x) + 0.4 * np.sin(2 * np.pi * 1320 * x)) * np.exp(-x / 0.25) * 0.5

    def fini(self):
        """Mise à niveau (≈ −16 LUFS des réseaux : RMS ≈ −18 dBFS), crête à 0,95."""
        out = self.out
        rms = float(np.sqrt((out ** 2).mean())) or 1.0
        out *= 10 ** (-18 / 20) / rms
        pk = float(np.abs(out).max()) or 1.0
        if pk > 0.95:
            out = np.tanh(out / pk * 1.4) * 0.95 / np.tanh(1.4)
        return out


def bande_son(S, rng=None):
    """Bande-son stéréo de salle, calée sur le film. 1063 (17/12/2026, Lucas : « le même niveau de rendu que la vidéo
    foot ») : tout est synthétisé ici (aucun fichier son) : le public (qui monte pendant la fin du match), les rebonds du
    ballon (chaque dribble), les passes, le filet, le cercle, les contres, le sifflet des lancers, les crissements de
    chaussures, la sirène de chaque fin de quart-temps, la clameur des gros paniers, un souffle à chaque volet ; au
    ralenti, les sons du geste reviennent plus graves."""
    if S.get('mode') == 'joueur':
        return bande_son_joueur(S)
    B = Sons(S['duree'], graine(S['id']) + 2)
    tt = np.arange(B.n) / SR
    env = 0.32 + 0.1 * np.sin(2 * np.pi * 0.23 * tt) + 0.06 * np.sin(2 * np.pi * 0.61 * tt + 1)
    env[tt < S['intro']] *= np.clip(tt[tt < S['intro']] / S['intro'], 0.25, 1)
    m = (tt >= S['lent_debut']) & (tt < S['fin_jeu'])                  # la fin du match : le public monte
    env[m] *= 1.0 + 0.6 * ((tt[m] - S['lent_debut']) / max(0.1, S['fin_jeu'] - S['lent_debut']))
    for a_, b_, _ in S.get('ralentis', []):                              # au ralenti : la salle s'éloigne
        env[(tt >= a_) & (tt < b_)] *= 0.55
    fin = S['fin_jeu'] + S['fin_match']
    env[tt >= fin] *= np.exp(-(tt[tt >= fin] - fin) / 2.5)
    B.fond(env)
    rs = np.random.default_rng(graine(S['id']) + 11)

    def lent(x, k=0.62):
        """Le même son, plus lent et plus grave (rejoué au ralenti)."""
        n = int(len(x) / k)
        return np.interp(np.arange(n) * k, np.arange(len(x)), x)

    def boum():                                    # le ballon sur le parquet : un coup sourd et un claquement
        x = np.arange(int(0.12 * SR)) / SR
        return (np.sin(2 * np.pi * (118 - 260 * x) * x) * np.exp(-x / 0.028) * 0.9
                + rs.standard_normal(len(x)) * np.exp(-x / 0.004) * 0.35)

    def claque():                                  # une passe reçue
        k = int(0.05 * SR)
        b = rs.standard_normal(k)
        return np.convolve(b, np.ones(3) / 3, 'same') * np.exp(-np.arange(k) / (0.008 * SR)) * 0.6

    def swish():                                   # le filet : un souffle aigu
        k = int(0.32 * SR)
        b = rs.standard_normal(k)
        b = b - np.convolve(b, np.ones(5) / 5, 'same')
        e = np.minimum(1, np.arange(k) / (0.02 * SR)) * np.exp(-np.arange(k) / (0.09 * SR))
        return b * e * 0.75

    def crisse():                                  # une chaussure qui crisse
        x = np.arange(int(0.08 * SR)) / SR
        f = 2600 + 1500 * x / 0.08
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.3 * np.sin(4 * np.pi * np.cumsum(f) / SR)) * np.sin(np.pi * x / 0.08) * 0.35

    def sifflet(d=0.4):
        k = int(d * SR)
        x = np.arange(k) / SR
        s_ = np.sin(2 * np.pi * 2950 * x + 0.8 * np.sin(2 * np.pi * 27 * x)) * (0.65 + 0.35 * np.sin(2 * np.pi * 27 * x))
        return s_ * np.minimum(1, np.arange(k) / 300) * np.minimum(1, (k - np.arange(k)) / 900) * 0.6

    def buzzer(d=0.9):                             # la sirène de la salle (dents de scie, deux notes)
        k = int(d * SR)
        x = np.arange(k) / SR
        s_ = ((x * 220) % 1 - 0.5) * 0.6 + ((x * 330) % 1 - 0.5) * 0.45
        s_ = np.convolve(s_, np.ones(8) / 8, 'same')
        return s_ * np.minimum(1, np.arange(k) / 300) * np.minimum(1, (k - np.arange(k)) / 1500) * 1.4
    gains = {'rebond': 0.75, 'passe': 0.5, 'tir': 0.3, 'filet': 1.0, 'cercle': 0.6, 'contre': 0.9, 'sifflet': 0.45}
    for t_, quoi, x, gain, est_lent in S.get('sons', []):
        pan = max(-0.7, min(0.7, (x - 7.5) / 9))
        f = {'rebond': boum, 'passe': claque, 'tir': lambda: B.souffle(0.22), 'filet': swish, 'cercle': B.cercle,
             'contre': lambda: claque() * 1.6, 'sifflet': sifflet}.get(quoi)
        if f is None:
            continue
        son = f()
        B.poser(t_, lent(son) if est_lent else son, gains[quoi] * gain * (0.8 if est_lent else 1.0), pan)
        if quoi == 'contre' and not est_lent:
            B.poser(t_ + 0.05, B.clameur(1.2, 1.0), 0.5, pan)
    # les paniers joués : la clameur (plus forte pour un 3 points, la fin du match, une série)
    joues = {i for x in S.get('extraits', []) for i in x['ev']}
    serie = {x['serie']['fin'] for x in S.get('extraits', []) if x.get('serie')}
    for i in sorted(joues):
        if i >= len(S['ev']):                      # un scénario raccourci (essai) : rien à poser
            continue
        x = S['ev'][i]
        if x['pts']:
            pan = -0.3 if x['e'] == 0 else 0.3
            f = 1.0 + 0.5 * (x['pts'] == 3) + 0.4 * x.get('lent', False) + 0.5 * (i in serie)
            B.poser(x['t'] + 0.04, B.clameur(2.0 + 0.6 * f, 1.0 + 0.5 * f), 0.6, pan)
    # les crissements de chaussures pendant les extraits (hors ralenti), la même place à chaque lancement
    for x in S.get('extraits', []):
        t = x['t0'] + 0.3
        while t < x['t1'] - 0.2:
            if not any(a_ - 0.1 <= t < b_ + 0.1 for a_, b_, _ in S.get('ralentis', [])):
                B.poser(t, crisse(), 0.22 + 0.15 * rs.random(), float(rs.uniform(-0.6, 0.6)))
            t += float(rs.uniform(0.45, 1.1))
    # les volets et les ralentis : un souffle ; les fins de quart-temps et du match : la sirène
    for a_, b_ in S.get('volets', []):
        B.poser(a_, B.souffle(0.45), 0.45, 0.4)
    for a_, b_, _ in S.get('ralentis', []):
        B.poser(max(0.0, a_ - 0.15), lent(B.souffle(0.4), 0.5), 0.55)
        B.poser(max(0.0, b_ - 0.15), B.souffle(0.35), 0.4)
    for (t0, d_, _) in S['pauses']:
        B.poser(t0, buzzer(0.85), 0.36)
    B.poser(S['fin_jeu'], buzzer(1.2), 0.45)
    B.poser(S['fin_jeu'] + 0.1, B.clameur(3.2, 1.9), 0.85)
    # l'intro : les deux noms, le ballon ; l'écran de fin : une note claire quand le % paraît
    B.poser(0.15, B.souffle(), 0.5, -0.6)
    B.poser(0.38, B.souffle(), 0.5, 0.6)
    B.poser(0.62, B.coup(), 0.9)
    B.poser(fin + 0.3 + 0.45, B.ding(), 0.5)
    return B.fini()


def bande_son_joueur(S):
    """La carte joueur : un fond de salle plus discret, un coup sourd à l'apparition de la carte, un souffle à chaque
    partie, des tics pendant que les chiffres montent, une note claire sur ce que l'algo attend."""
    B = Sons(S['duree'], graine(S['id']) + 3)
    tt = np.arange(B.n) / SR
    B.fond(0.22 + 0.06 * np.sin(2 * np.pi * 0.3 * tt))
    B.poser(0.2, B.souffle(0.5), 0.7)
    B.poser(0.55, B.coup(), 1.0)
    for nom, t0, t1 in S['parts'][1:]:
        B.poser(max(0.0, t0 - 0.15), B.souffle(0.4), 0.55)
        if nom == 'saison':
            for k in range(4):
                for r in range(8):
                    B.poser(t0 + 0.35 + 0.18 * k + r * 0.1, B.tic(), 0.35)
        if nom == 'der':
            for k in range(len(S['der'])):
                B.poser(t0 + 0.4 + 0.12 * k, B.rebond(), 0.45)
        if nom == 'prochain':
            B.poser(t0 + 1.2, B.ding(), 0.6)
        if nom == 'fin':
            B.poser(t0 + 0.1, B.clameur(2.5, 1.2), 0.6)
    return B.fini()


def ecrire_wav(chemin, a):
    import wave
    x = (np.clip(a, -1, 1) * 32767).astype('<i2')
    with wave.open(chemin, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(x.tobytes())


# ------------------------------------------------------------------------------------------------- le rendu
def servir(dossier):
    class Silencieux(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Silencieux, directory=dossier)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def ffmpeg_bin():
    f = shutil.which('ffmpeg')
    if f:
        return f
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        raise SystemExit('ffmpeg introuvable')


def rendre(S, sortie, apercu=None, son=True, journal=print, page='basket/video_scene.html', son_fn=None, nom=None):
    from playwright.sync_api import sync_playwright
    os.makedirs(sortie, exist_ok=True)
    srv = servir(RACINE)
    url = f'http://127.0.0.1:{srv.server_address[1]}/{page}'          # 855 : une autre scène possible (tableau simulé)
    base = os.path.join(sortie, nom or f"basket_{S['id']}_{S['lang']}")
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--disable-gpu'])
        lw, lh = (S.get('taille') or (1080, 1920)) if S.get('mode') != 'joueur' else (1080, 1920)   # 1063 : 1080×1350 pour X
        pg = b.new_page(viewport={'width': int(lw), 'height': int(lh)}, device_scale_factor=1)
        erreurs = []
        pg.on('pageerror', lambda e: erreurs.append(str(e)))
        pg.goto(url)
        pg.wait_for_function('window.charger !== undefined')
        duree = pg.evaluate('s => window.charger(s)', S)
        if erreurs:
            raise SystemExit('scène : ' + erreurs[0])
        if apercu:
            for t in apercu:
                data = pg.evaluate("t => window.image(t, 'image/png')", float(t))
                with open(f'{base}_{float(t):05.1f}.png', 'wb') as f:
                    f.write(base64.b64decode(data.split(',', 1)[1]))
            b.close()
            srv.shutdown()
            return None
        wav = base + '.wav'
        if son:
            ecrire_wav(wav, (son_fn or bande_son)(S))
        mp4, tmp = base + '.mp4', base + '.tmp.mp4'
        cmd = [ffmpeg_bin(), '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(IPS), '-c:v', 'mjpeg', '-i', '-']
        if son:
            cmd += ['-i', wav, '-c:a', 'aac', '-b:a', '160k', '-shortest']
        cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n = int(math.ceil(duree * IPS))
        for k in range(n):
            data = pg.evaluate('t => window.image(t)', k / IPS)
            ff.stdin.write(base64.b64decode(data.split(',', 1)[1]))
            if k % 150 == 0:
                journal(f'  image {k}/{n}')
        ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit('ffmpeg a échoué')
        b.close()
    srv.shutdown()
    if erreurs:
        raise SystemExit('scène : ' + erreurs[0])
    os.replace(tmp, mp4)
    if son and os.path.exists(wav):
        os.remove(wav)
    return mp4


def lire_coffre():
    sys.path.insert(0, os.path.join(RACINE, 'scripts'))
    import r2_io
    cf = r2_io.client(quiet=True)
    if cf is None:
        raise SystemExit('coffre R2 indisponible')
    out = []
    for cle in ('site/algo/basket.json', 'site/algo/nba.json'):
        try:
            out.append(json.loads(cf.get(cle) or b'{}'))
        except (ValueError, TypeError):
            out.append({})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--match', default='')
    ap.add_argument('--joueur', default='', help='851 : la carte joueur (E:P003469, N:3157465…) au lieu du match')
    ap.add_argument('--source', default=os.path.join(RACINE, 'site', 'algo', 'basket.json'))
    ap.add_argument('--nba', default=os.path.join(RACINE, 'site', 'algo', 'nba.json'))
    ap.add_argument('--lang', default='fr', choices=['fr', 'en'])
    ap.add_argument('--sortie', default='videos')
    ap.add_argument('--apercu', default='')
    ap.add_argument('--sans-son', action='store_true')
    ap.add_argument('--coffre', action='store_true')
    ap.add_argument('--sortie-github', default=os.environ.get('GITHUB_OUTPUT', ''))
    ap.add_argument('--format', default='les deux', choices=['les deux', 'vertical', 'x'],
                    help="1063 : la verticale 1080×1920 (Shorts, Reels), 1080×1350 pour X, ou les deux")
    a = ap.parse_args(argv)
    docs = lire_coffre() if a.coffre else [charger(a.source), charger(a.nba)]
    if a.joueur.strip():
        pid = a.joueur.strip()
        if pid == 'auto':                                            # 857 : le joueur le plus attendu du match du jour
            m = choisir(docs, a.match.strip() or None)
            pid = joueur_du_match(docs, m) if m else None
            if not pid:
                print('Aucun joueur attendu pour le match du jour : pas de carte joueur.')
                return 0
        S = scenario_joueur(docs, pid, a.lang)
        if not S:
            raise SystemExit(f'{pid} : joueur introuvable ou sans match cette saison')
        print(f"Joueur : {S['nom']} · {S['equipe']} · {S['duree']:.1f} s")
        f = rendre(S, a.sortie, [float(x) for x in a.apercu.split(',') if x.strip()] or None, son=not a.sans_son)
        if f:
            print('Vidéo :', f, f'{os.path.getsize(f) / 1e6:.1f} Mo')
            if a.sortie_github and a.lang == 'fr':                     # 857 : pour le Reel Instagram
                with open(a.sortie_github, 'a', encoding='utf-8') as g:
                    g.write(f"joueur_fichier={f}\njoueur_id={pid}\njoueur_titre={S['nom']} ({S['equipe']})\njoueur_comp={S['comp_nom']}\n")
        return 0
    m = choisir(docs, a.match.strip() or None)
    if not m:
        print('Aucun match à annoncer (ni demandé, ni à venir).')
        return 0
    if not all(isinstance(m.get(k), (int, float)) for k in ('p_dom', 'score_dom', 'score_ext')):
        raise SystemExit(f"{m.get('id')} : pas de % ou de score attendu de l'algo")
    S = scenario(m, a.lang)
    print(f"Match : {m['id']} · {S['noms'][0]} – {S['noms'][1]} · match type {S['final'][0]}-{S['final'][1]} · {S['duree']:.1f} s")
    # 1063 : la verticale (Shorts, Reels, TikTok) et la version 4:5 pour X (même film, mise en page à part)
    formats = {'les deux': ['vertical', 'x'], 'vertical': ['vertical'], 'x': ['x']}[a.format]
    apercu = [float(x) for x in a.apercu.split(',') if x.strip()] or None
    fichiers = {}
    for fm in formats:
        import time
        t0 = time.time()
        S2 = dict(S, format=fm, taille=list(FORMATS[fm]))
        nom = f"basket_{S['id']}_{S['lang']}" + ('_x' if fm == 'x' else '')
        f = rendre(S2, a.sortie, apercu, son=not a.sans_son, nom=nom)
        if f:
            fichiers[fm] = f
            print(f'Vidéo ({fm}) :', f, f'{os.path.getsize(f) / 1e6:.1f} Mo', f'· rendue en {time.time() - t0:.0f} s')
    if fichiers and a.sortie_github and a.lang == 'fr':                # 852 : le Short YouTube est la version française
        with open(a.sortie_github, 'a', encoding='utf-8') as g:
            g.write(f"fichier={fichiers.get('vertical', '')}\nfichier_x={fichiers.get('x', '')}\ntitre={S['noms'][0]} – {S['noms'][1]}\n"
                    f"comp={S['comp_nom']}\nid={S['id']}\naccroche={S['accroche']}\n")
    return 0


if __name__ == '__main__':
    sys.exit(main())
