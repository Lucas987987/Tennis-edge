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
1089 (19/12/2026, Lucas : « Pour la 3D, est-ce que tu peux passer par quelque chose d'indépendant au lieu de le
construire, comme on avait fait pour le tennis ? ») : --rendu gl choisit la scène WebGL basket/video_duel_scene_gl.html :
le moteur 3D du tennis (algo/index.html, G3D) et ses VRAIS modèles riggés (algo/modeles/joueurs3d.bin, Quaternius CC0)
avec leurs mouvements captés, rendus en WebGL2 dans Chromium sans écran par SwiftShader (arguments NAV_ARGS_GL,
comme scripts/video_simulation.py, pour ce mode seulement) ; même scénario, mêmes textes, même son, mêmes formats.
1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») : gl devient le rendu PAR DÉFAUT (sans --rendu) ; la
scène WebGL lit aussi les mouvements captés du duel (algo/modeles/duel_mouvements.bin, scripts/mouvements_duel.py :
garde de boxe qui sautille, directs, coudes, coups de pied, genou, dribble, pivot, vrille, blocage, coup reçu, chute).
--rendu 2d et --rendu 3d restent disponibles, inchangés. La bande-son SONNE BASKET d'abord (bruitages refaits, règle
dans le bloc 1090 de la bande-son) : filet, ballon, cercle, panneau, rebonds, baskets, buzzer, sifflet ; les impacts
de combat deviennent un accent discret (sauf le K.O.).
1092 (19/12/2026, Lucas : « Fais tout pour améliorer les choses. ») : le 3 POINTS LISIBLE (fenetres_tir3_1092 : 0,5 s
de dribble et 0,35 s de pivot dès que c'est possible, pris sur le plan précédent, jamais un contact déplacé ; le son
suit phases_tir3_1092) ; S.arene (thème d'arène NBA / EuroLeague / EuroCup et graine du match, rendu gl) ; la miniature
montre le PANIER DÉCISIF avec le score du duel (textes cover_score, cover_accroche). Dans la scène gl : transition du
K.O. captée, écran géant atténué sous les étiquettes, mouvements de tête et bouche qui s'ouvre.
1093 (19/12/2026, Lucas, après écoute : « Le son des sifflets n'est pas bon. Il faut mettre autre chose. Et pourquoi pas
des super-pouvoirs sur une série de points ») : PLUS AUCUN SON TONAL AIGU (bloc 1093 de la bande-son : chaque source
mesurée, composantes_tonales_1093 ; crissements → frottements de semelle bruités, charge → grondement grave et souffle,
montées → bruit filtré, mélodie, cloche et cuivres sous 1,5 kHz, charleston et crash en bruit ; seul le buzzer de fin de
quart garde ses harmoniques) ; et LE SUPER TIR (règle avant choix_supers_1093) : la plus longue série de chaque joueur
(8 points et plus ; sinon la plus longue du match si elle fait 6) se conclut par un ballon de basket d'énergie géant,
chargé au-dessus de la tête puis lancé en comète sur l'adversaire (scène gl) ; il prend le temps du ralenti.
1094 (19/12/2026, Lucas : « Il faut changer le buzzer à chaque fin de quart-temps et à la fin du match. Que les joueurs
tombent au sol ou esquivent des coups, et que le super pouvoir soit meilleur […] Ça peut être une balle de feu. Les
joueurs peuvent reculer quand ils prennent un coup. ») : LA CORNE DE SALLE (_f_corne_1094 : fin de quart 0,9 s variée,
corne finale grave de 1,8 s suivie de la clameur ; rien de tonal au-dessus de 1,5 kHz) ; LES ESQUIVES fidèles aux TIRS
MANQUÉS du jeu par jeu (règle avant ESQ_1094 : tirs_manques_1094, choix_esquives_1094) ; LE RECUL RÉEL ET LES CHUTES
(règle avant RECUL_1094 : reculs_1094) ; LA BOULE DE FEU (la « passe de feu », même règle que le super tir : FEU_1094,
sons_feu_1094 ; le spectacle dans la scène gl) ; étiquette « +2 · BOULE DE FEU ! ».
1095 (20/12/2026, Lucas : « Il faut changer la musique qui est en fond. Ça ne colle pas aux musiques de basket ou de
combat. Il faut améliorer le son des attaques également. Inspire-toi des matchs de basket et des jeux de combat. » + neuf
nouvelles animations Mixamo) : LA MUSIQUE refaite (bloc 1095 avant musique : « salle de basket + jeu de combat arcade »,
156 BPM, mi mineur — groove funk / hip-hop, claps de foule, orgue à tirettes, cuivres en stabs, basse slap, guitare
saturée, synthé, taiko, hit orchestral ; break au gel et à la charge de la boule de feu, drop au super pouvoir et au
K.O.) ; le détecteur anti-sifflet reconnaît les timbres riches (composantes_tonales_1093(riches=True)) et reste strict
pour les effets ; LES SONS DES ATTAQUES façon jeu de combat (bloc 1095 avant effets_son : impact en couches, coups
légers / moyens / lourds selon le geste capté joué par la scène, whoosh, block mat, HIT-STOP sonore en phase avec le
micro-gel d'images de la scène gl : règle avant HITSTOP_1095, impacts_1095) ; LES CHUTES CAPTÉES (CHUTE_1095) ; dans la
scène gl : coups reçus, esquives, chutes et relevé captés, et la correction des à-coups de pose.
1097 (20/12/2026, Lucas : « Il faut améliorer le K.O. de la fin. C'est mieux pour le son mais ça ne fait pas assez
combat. ») : LE FINISH, façon jeu de combat (règle avant FINISH_1097, S['finish'] ; scène gl : bloc scenegl3) — combo de
coups captés (jab, droit, coup de pied circulaire ; réduit à 2 coups si le temps manque), coup final au RALENTI extrême,
gel de 0,4 s (flash, négatif, onde de choc), perdant PROJETÉ qui rebondit, glisse et reste à terre, « K.O. » qui claque,
victoire captée ; le son du finish (silence tendu, whoosh grave, impact énorme sans métal, écho long, ralenti sonore,
stinger, fanfare de victoire sous la fiche) ; LES COUPS « PUNCHY » (coup_combat_1097 : smack 1–4 kHz < 15 ms, thud
médium, transitoire, queue courte, double impact des coups lourds, bus des coups, ducking −11 dB pendant 120 ms) ; les
instants des paniers et le chrono ne bougent pas ; la fiche et la fin raccourcissent si besoin (vidéo ≤ 38 s).
1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») : LA FIN DE ROUND (quarts 1 à 3) refaite
(règle avant STINGER_1098) — à la sirène, un STINGER de fin de round (roulement de caisse claire qui monte, double frappe
de taiko, accord orchestral court de mi mineur, timbale, boom grave ; la salle applaudit) à la place de la corne de quart
(supprimée ; la corne FINALE ne change pas) ; la musique se tait sous le stinger ; pendant le bandeau du round suivant,
une RELANCE d'une mesure (batterie et basse qui reprennent, riff d'orgue de stade montant, guitare saturée en montée,
crash et départ du round sur le temps), de plus en plus intense de Q1→Q2 à Q3→Q4 (RELANCE_1098).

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
         [--rendu 2d|3d|gl]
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
ETIQUETTE_SUPER_1093, DUREE_ETIQUETTE_SUPER_1093 = 'BOULE DE FEU !', 0.95  # 1093 : l'étiquette du super tir (1094 : la boule de feu, « +2 · BOULE DE FEU ! »)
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
# 1089 (19/12/2026, Lucas : « passer par quelque chose d'indépendant au lieu de le construire ») : la scène WebGL (vrais
# modèles 3D du tennis) ; WebGL sans carte graphique (SwiftShader), comme scripts/video_simulation.py, pour ce mode SEUL
PAGES['gl'] = 'basket/video_duel_scene_gl.html'
NAV_ARGS_GL = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
# 1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») : le rendu par défaut du Duel (script et workflow)
RENDU_DEFAUT = 'gl'


def args_navigateur(page):
    """1089 : les arguments de lancement de Chromium pour une page de scène — SwiftShader (WebGL2) pour la scène gl,
    sinon exactement ceux d'avant (2D et 3D canvas inchangées)."""
    return list(NAV_ARGS_GL) if page == PAGES['gl'] else ['--disable-gpu']
INTERDITS_OEUVRES = ('dragon ball', 'kamehameha', 'saiyan', 'goku', 'vegeta', 'street fighter', 'mortal kombat', 'tekken',
                     'hadouken', 'naruto', 'one piece',
                     # 1093 (19/12/2026, le super tir) : aucun nom d'attaque ou de pouvoir d'une œuvre existante
                     'kame hame', 'genki dama', 'spirit bomb', 'final flash', 'galick', 'masenko', 'rasengan', 'chidori',
                     'getsuga', 'super sai',
                     # 1094 (19/12/2026, la boule de feu) : ni nom d'attaque de feu ni personnage d'une œuvre existante
                     'hadoken', 'shoryuken', 'yoga fire', 'sonic boom', 'big bang attack', 'katon', 'goukakyu', 'hiken',
                     'fire fist', 'mera mera', 'portgas', 'pyrokinesis', 'fireball jutsu')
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


def montage(att, n_periodes, gagnant, rates=None):
    """Les instants (vidéo) de chaque attaque, des rounds, du ralenti, du gel (1086), du K.O. et de la fin.
    1094 : rates — les tirs manqués des deux joueurs (tirs_manques_1094) → les esquives (S['esquives'])."""
    ir, serie = choix_ralenti(att, gagnant)
    choix_sup = choix_supers_1093(att)                   # 1093 : les super tirs prennent le temps du ralenti
    sup = {s['fin'] for s in choix_sup}
    if sup:
        ir, serie = None, None
    igel = coup_decisif(att, gagnant)
    if igel is not None and (igel == ir or igel in sup):  # déjà rejoué au ralenti (1093 : ou super tir) : pas de gel
        igel = None
    par_q = {q: [i for i, a in enumerate(att) if a['q'] == q] for q in range(1, n_periodes + 1)}
    fixe = INTRO + KO + CARTE + FIN + (RALENTI if ir is not None else 0.0) + (GEL if igel is not None else 0.0)
    fixe += len(sup) * (SUPER_1093['avant'] + SUPER_1093['apres'])
    for q in range(1, n_periodes + 1):
        fixe += BANNIERE + FIN_ROUND + (0 if par_q[q] else ROUND_VIDE)
    var = sum(SLOT[a['genre']] for a in att)
    f = echelle_1094(fixe, var)
    # 1094 (19/12/2026, Lucas : « que les joueurs esquivent des coups ») : les esquives (tirs manqués), règle avant
    # choix_esquives_1094 ; sans tirs manqués, ou si la règle n'en garde aucune, le montage est EXACTEMENT celui de 1093
    choix_e = choix_esquives_1094(att, rates or [], par_q, fixe, var, f)
    payees = {e['avant']: e for e in choix_e if not e['bandeau']}
    f = echelle_1094(fixe, var + len(payees) * ESQ_1094['slot'])
    t = INTRO
    rounds, ral, gel = [], None, None
    esq = []
    for q in range(1, n_periodes + 1):
        r = {'q': q, 't0': round(t, 3)}
        t += BANNIERE
        r['t_combat'] = round(t, 3)
        for i in par_q[q]:
            a = att[i]
            if i in payees:                              # 1094 : l'esquive juste avant l'action qui la suit au jeu par jeu
                e = payees[i]
                d = ESQ_1094['slot'] * f
                esq.append(dict(e, t0=round(t, 3), t=round(t + ESQ_1094['coup'] * d, 3), t1=round(t + d, 3)))
                t += d
            a['t0'] = round(t, 3)
            a.pop('super', None)
            if i in sup:                                 # 1093 : la charge, le lancer et le vol avant le contact
                t += SUPER_1093['avant']
                a['super'] = {'t0g': round(t, 3)}        # (2D et 3D canvas : le geste normal commence ici)
                a['manga'] = False                       # (la scène gl dessine son propre impact)
            a['t'] = round(t + IMPACT[a['genre']] * f, 3)
            t += SLOT[a['genre']] * f
            if i in sup:                                 # 1093 : l'impact, l'adversaire projeté, le retour en garde
                t += SUPER_1093['apres']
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
    fenetres_tir3_1092(att, rounds, ral)                 # 1092 : le 3 points lisible (dribble + pivot avant le tir)
    for e in choix_e:                                    # 1094 : les esquives d'ouverture, dans la fin du bandeau (gratuites)
        if not e['bandeau']:
            continue
        r = next(x for x in rounds if x['q'] == e['q'])
        a = att[e['avant']]
        if a['t0'] < r['t_combat'] - 1e-6:               # un 3 points a pris la fin du bandeau : pas d'esquive
            continue
        t1e = r['t_combat'] - ESQ_1094['marge_bandeau']
        t0e = t1e - ESQ_1094['bandeau']
        esq.append(dict(e, t0=round(t0e, 3), t=round(t0e + ESQ_1094['coup'] * ESQ_1094['bandeau'], 3), t1=round(t1e, 3)))
    esq.sort(key=lambda e: e['t0'])
    ko = round(t, 3)
    # 1097 (20/12/2026, Lucas : « Il faut améliorer le K.O. de la fin. ») : le FINISH (règle avant FINISH_1097) — rien ne
    # bouge avant ko (l'échelle ci-dessus garde l'ancien budget KO + CARTE + FIN) ; seuls le K.O., la fiche et la fin
    # prennent leurs nouvelles durées
    fz, d_ko, d_carte, d_fin = finish_1097(ko, gagnant)
    return {'rounds': rounds, 'ralenti': ral, 'gel': gel, 'ko': ko, 'carte': round(ko + d_ko, 3), 'fin': round(ko + d_ko + d_carte, 3),
            'duree': round(ko + d_ko + d_carte + d_fin, 3), 'echelle': round(f, 3), 'supers': supers_1093(att, choix_sup),
            'esquives': esq, 'finish': fz}


# 1097 (20/12/2026, Lucas, après la 1096 : « Il faut améliorer le K.O. de la fin. C'est mieux pour le son mais ça ne
# fait pas assez combat. ») — LE K.O. FINAL, FAÇON « FINISH » DE JEU DE COMBAT. Règle (écrite avant le code) :
#   - RIEN NE BOUGE AVANT S['ko'] : ni les instants des paniers, ni le chrono affiché, ni l'échelle du montage (calculée
#     avec l'ancien budget KO + CARTE + FIN) ; seuls le K.O., la fiche et la fin changent de durée ;
#   - L'ENCHAÎNEMENT FINAL : le dernier panier du gagnant a vidé la barre du perdant ; à la sirène, le gagnant enchaîne
#     des COUPS CAPTÉS RAPIDES (COMBO) : un direct (jab capté), un crochet (droit capté), puis le COUP FINAL puissant (coup
#     de pied circulaire capté) ; compteur « COMBO ×2 », « COMBO ×3 » ; chaque coup rapide a son micro-gel (hit-stop) ;
#   - LE COUP FINAL AU RALENTI EXTRÊME : l'armé joué 0,15 s à vitesse normale, puis 0,55 s de vidéo pour 0,15 s de geste
#     (×0,27), la caméra plonge en zoom serré sur l'impact ; GEL D'IMAGE de 0,4 s au contact (flash blanc puis négatif,
#     onde de choc, éclats, poussière, secousse forte) ;
#   - LE PERDANT PROJETÉ en arrière (chute captée : Shoulder_Hit_And_Fall ou Falling_Down), au ralenti (0,5 s de vidéo
#     pour 0,25 s) puis à vitesse normale : il touche le sol, REBONDIT une fois, GLISSE et reste à terre (il respire) ; la
#     caméra le suit puis revient sur le gagnant ;
#   - « K.O. » CLAQUE à la fin du gel (grandes lettres épaisses, échelle 3 → 1 en 0,15 s, tremblement, contour lumineux
#     aux couleurs du gagnant, éclats), puis « [NOM] REMPORTE LE DUEL » et la victoire captée (poing serré, bras levés),
#     foule debout, confettis ;
#   - LE TEMPS : une courbe vidéo → scène continue et croissante (paliers : micro-gels du combo, ralenti, gel), écrite ici
#     (S['finish']['temps']) et lue par la scène (poses, caméra) et par le son (chute, rebond, glissade) ;
#   - LA DURÉE (la vidéo reste dans 30–38 s) : si le K.O. complet (4,4 s) ne tient pas avec la fiche et la fin d'avant,
#     la fiche et la fin raccourcissent (jusqu'à CARTE_MIN_1097 et FIN_MIN_1097, au prorata de leur marge) ; si ça ne
#     tient toujours pas, LE COMBO SE RÉDUIT (un coup rapide + le coup final : 4,16 s) — le ralenti, le gel et le K.O.
#     restent toujours ; au-delà (match énorme), comme avant, la vidéo dépasse un peu ;
#   - DOUBLE K.O. (égalité) : pas de vainqueur, pas de combo : le K.O. d'avant (KO, CARTE, FIN), S['finish'] = None.
FINISH_1097 = {'premier': 0.30, 'ecart': 0.24, 'arme': 0.12, 'micro_gel': 0.05, 'rattrape': 0.05,
               'normal': 0.15, 'ralenti': 0.55, 'arme_scene': 0.30, 'gel': 0.40, 'sortie': 0.50, 'sortie_scene': 0.25,
               'vol': 0.38, 'rebond': 0.24, 'glisse': 0.46, 'apres': 3.04,
               'retour': (1.75, 2.15), 'gagne': 1.85, 'poing': 1.5, 'victoire': 1.95}
COMBO_1097 = {3: (('DU_Jab', 'direct'), ('DU_Droit', 'crochet')), 2: (('DU_Droit', 'crochet'),)}
COUP_FINAL_1097 = ('DU_PiedCirc', 'ko')                  # le coup de pied circulaire capté (Roundhouse_Kick)
CHUTE_FINALE_1097 = ('DU_Projete', 'DU_Tombe')           # Shoulder_Hit_And_Fall, Falling_Down (selon le match)
DUREE_MAX_1097 = 38.0
CARTE_MIN_1097, FIN_MIN_1097 = 3.5, 2.0


def _duree_ko_1097(n):
    """La durée du K.O. pour un combo de n coups (n − 1 coups rapides + le coup final)."""
    F = FINISH_1097
    tc = F['premier'] + (n - 2) * F['ecart'] + F['arme'] + F['normal'] + F['ralenti']
    return round(tc + F['apres'], 3)


def _fiche_fin_1097(reste):
    """(fiche, fin) qui tiennent dans reste secondes : celles d'avant si possible, sinon raccourcies au prorata de leur
    marge (jamais sous CARTE_MIN_1097 / FIN_MIN_1097)."""
    if reste >= CARTE + FIN:
        return CARTE, FIN
    mc, mf = CARTE - CARTE_MIN_1097, FIN - FIN_MIN_1097
    coupe = min(mc + mf, CARTE + FIN - reste)
    return round(CARTE - coupe * mc / (mc + mf), 3), round(FIN - coupe * mf / (mc + mf), 3)


def finish_1097(ko, gagnant, graine_=0):
    """(S['finish'] ou None, durée du K.O., durée de la fiche, durée de la fin) — règle ci-dessus."""
    if gagnant is None:
        return None, KO, CARTE, FIN
    budget = DUREE_MAX_1097 - ko
    n = 3
    if _duree_ko_1097(3) + CARTE_MIN_1097 + FIN_MIN_1097 > budget + 1e-9:
        n = 2
    d_ko = _duree_ko_1097(n)
    d_carte, d_fin = _fiche_fin_1097(max(budget - d_ko, CARTE_MIN_1097 + FIN_MIN_1097))
    F = FINISH_1097
    coups = []
    for j, (geste, son) in enumerate(COMBO_1097[n]):
        coups.append({'t': round(ko + F['premier'] + j * F['ecart'], 3), 'geste': geste, 'son': son, 'classe': CLASSE_SON_1095[son],
                      'compte': j + 1})
    w0 = round(coups[-1]['t'] + F['arme'], 3)             # l'armé du coup final
    tc = round(w0 + F['normal'] + F['ralenti'], 3)        # son contact (vidéo)
    sc = round(w0 + F['arme_scene'], 3)                   # son contact (scène)
    g1 = round(tc + F['gel'], 3)
    s1 = round(g1 + F['sortie'], 3)
    temps = [[ko, ko]]
    for c in coups:                                       # les micro-gels du combo (puis le temps rattrapé)
        temps += [[c['t'], c['t']], [round(c['t'] + F['micro_gel'], 3), c['t']],
                  [round(c['t'] + F['micro_gel'] + F['rattrape'], 3), round(c['t'] + F['micro_gel'] + F['rattrape'], 3)]]
    temps += [[w0, w0], [round(w0 + F['normal'], 3), round(w0 + F['normal'], 3)], [tc, sc], [g1, sc], [s1, round(sc + F['sortie_scene'], 3)]]
    decal = round(s1 - (sc + F['sortie_scene']), 3)        # ensuite : scène = vidéo − decal
    temps.append([round(ko + d_ko + 1.0, 3), round(ko + d_ko + 1.0 - decal, 3)])
    v = lambda s: round(s + decal, 3)                     # noqa: E731  (vidéo d'un instant de scène après la sortie)
    s_sol = sc + F['vol']
    fz = {'n': n, 'coups': coups, 'final': {'t': tc, 'geste': COUP_FINAL_1097[0], 'son': COUP_FINAL_1097[1], 'classe': 'enorme',
                                            'compte': n},
          'chute': CHUTE_FINALE_1097[graine_ % 2], 'arme': w0, 'tc': tc, 'sc': sc, 'gel': [tc, g1], 'sortie': [g1, s1],
          'silence': [round(tc - 0.3, 3), tc], 'ko_txt': g1, 'temps': temps, 'decal': decal,
          'vol': F['vol'], 'rebond_d': F['rebond'], 'glisse_d': F['glisse'],
          'sol': v(s_sol), 'rebond': v(s_sol + F['rebond']), 'repos': v(s_sol + F['rebond'] + F['glisse']),
          'retour': [round(tc + F['retour'][0], 3), round(tc + F['retour'][1], 3)], 'gagne': round(tc + F['gagne'], 3),
          'poing': round(tc + F['poing'], 3), 'victoire': round(tc + F['victoire'], 3), 'confettis': round(tc + F['gagne'], 3),
          'fin': round(ko + d_ko, 3)}
    return fz, d_ko, d_carte, d_fin


def temps_ko_1097(fz, t):
    """Le temps de la scène à l'instant t (vidéo) pendant le K.O. (courbe de S['finish']['temps'], continue, croissante)."""
    import numpy as np
    T = np.asarray(fz['temps'], np.float64)
    return np.interp(t, T[:, 0], T[:, 1])


def impact_ko_1097(S):
    """L'instant (vidéo) du coup qui met K.O. : le contact du coup final (1097), sinon S['ko'] + 0,35 (double K.O.)."""
    fz = S.get('finish')
    return fz['tc'] if fz else round(S['ko'] + 0.35, 3)


# 1092 (19/12/2026, Lucas : « Fais tout pour améliorer les choses. ») — LE 3 POINTS LISIBLE. Quand les paniers
# s'enchaînent, la fenêtre d'un 3 points ne laissait que ~0,05 s de dribble et ~0,1 s de pivot. Règle :
#   - la fenêtre visée avant le contact : dribble TIR3_1092['dribble'] (0,5 s) + pivot TIR3_1092['pivot'] (0,35 s) +
#     armé du tir (0,15 s au moins ; le geste du tir continue pendant le vol) + vol du ballon (0,3 s au plus) = PRE_TIR3_1092 ;
#   - le temps est pris sur le PLAN PRÉCÉDENT : l'attaque d'avant (même quart) raccourcit sa fin (sa garde de retour)
#     jusqu'à POST_MIN_1092 après son contact (jamais plus courte qu'avant, gel compris intact) ; le premier 3 points
#     d'un quart prend la fin du bandeau (il commence au plus tôt BANDEAU_LIBRE_1092 après le début du bandeau, après le
#     balayage : le dribble du bandeau devient le sien) ; jamais à travers un ralenti ;
#   - JAMAIS l'instant du CONTACT d'une attaque ne bouge (ni donc le chrono affiché de chaque panier : le HUD passe par
#     le vrai chrono à l'instant du contact) ; seuls le début du 3 points et la fin de l'attaque d'avant bougent ;
#   - si c'est impossible (deux paniers trop proches), on raccourcit proprement : 15 % de la fenêtre à l'armé du tir, le
#     reste au dribble (60 %, 1 rebond, joué serré autour du rebond capté si le dribble dure moins de 0,45 s) et au pivot ;
#     si même ce rebond tiendrait en moins de TIR3_1092['min'] (0,16 s : plus vite que 2 fois le geste capté, il
#     ressemble à un saut d'image), ni dribble ni pivot : le tireur arme directement son tir (phases_tir3_1092 : mêmes
#     instants pour la scène gl et pour le son) ;
#   - la tranche du pivot capté jouée : TIR3_1092['pv'] (le moment où le corps tourne vraiment, 0,22 à 0,95 s du clip).
TIR3_1092 = {'dribble': 0.50, 'pivot': 0.35, 'tir': 0.15, 'un': (0.75, 1.40), 'deux': (0.05, 1.40), 'court': (1.05, 1.40),
             'seuil': 0.80, 'serre': 0.45, 'pv': (0.22, 0.95), 'min': 0.16}
PRE_TIR3_1092 = TIR3_1092['dribble'] + TIR3_1092['pivot'] + TIR3_1092['tir'] + 0.30
POST_MIN_1092 = 0.16
BANDEAU_LIBRE_1092 = 0.05


def fenetres_tir3_1092(att, rounds, ral):
    """1092 : agrandit (si possible) la fenêtre de chaque 3 points en raccourcissant le plan précédent (règle ci-dessus).
    Modifie att en place : a['t0'] du 3 points et a['t1'] de l'attaque d'avant ; jamais un a['t']."""
    for i, a in enumerate(att):
        if a['genre'] != '3' or 't0' not in a:
            continue
        pre = a['t'] - a['t0']
        if pre >= PRE_TIR3_1092 - 1e-6:
            continue
        j = i - 1
        if j >= 0 and att[j]['q'] == a['q'] and abs(att[j].get('t1', -1) - a['t0']) < 1e-6:
            if ral and ral['i'] == j:                    # un ralenti entre les deux : rien à prendre
                continue
            if att[j].get('super'):                      # 1093 : la fin d'un super tir (l'adversaire projeté) reste entière
                continue
            p = att[j]
            gel_p = p.get('gel') or 0.0
            post = p['t1'] - p['t'] - gel_p
            borne = p['t'] + gel_p + min(post, POST_MIN_1092)
        else:
            r = next((x for x in rounds if x['q'] == a['q']), None)
            if r is None or abs(a['t0'] - r['t_combat']) > 1e-6:
                continue
            p, borne = None, r['t0'] + BANDEAU_LIBRE_1092
        t0 = round(min(a['t0'], max(a['t'] - PRE_TIR3_1092, borne)), 3)
        if t0 < a['t0']:
            a['t0'] = t0
            if p is not None:
                p['t1'] = t0
    return att


def phases_tir3_1092(a):
    """1092 : les phases d'un 3 points (scène gl : tir3DuelG ; son : tir3_1090) → (A début, B fin du dribble, Cp fin du
    pivot, rel lâcher, deux rebonds ?). Fenêtre assez longue : 0,5 s de dribble, 0,35 s de pivot, le reste à l'armé du
    tir (le surplus partagé) ; sinon raccourci (règle ci-dessus)."""
    pre = max(0.08, a['t'] - a['t0'])
    A = a['t'] - pre
    rel = a['t'] - vol_1090(a)
    if a.get('super'):                                   # 1093 : un super tir n'a ni dribble ni pivot (la charge à la place)
        return A, A, A, rel, False
    L = max(0.05, rel - A)
    D, P, Tt = TIR3_1092['dribble'], TIR3_1092['pivot'], TIR3_1092['tir']
    if L >= D + P + Tt:                                  # assez de place : 0,5 + 0,35 s (le surplus partagé)
        ex = L - (D + P + Tt)
        d, pv = D + 0.4 * ex, P + 0.2 * ex
    else:                                                # raccourci : 15 % à l'armé du tir, le reste dribble (60 %) puis pivot
        reste = (D + P) / (D + P + Tt) * L
        d = min(D, 0.6 * reste)
        pv = min(P, reste - d)
        if d < TIR3_1092['min']:                           # trop court même pour un rebond : le tir directement
            d = pv = 0.0
    B = A + d
    return A, B, B + pv, rel, d >= TIR3_1092['seuil']


def tranche_dribble_1092(d):
    """1092 : la tranche du dribble capté jouée pour un dribble de d secondes : deux rebonds, un rebond, ou un rebond serré."""
    return TIR3_1092['deux'] if d >= TIR3_1092['seuil'] else TIR3_1092['un'] if d >= TIR3_1092['serre'] else TIR3_1092['court']


# 1093 (19/12/2026, Lucas : « Et pourquoi pas des super-pouvoirs sur une série de points ») — LE SUPER TIR. Un pouvoir
# ORIGINAL (rien d'une œuvre existante : ni nom, ni pose, ni couleurs signature) : le joueur qui conclut une grosse série
# charge un BALLON DE BASKET D'ÉNERGIE géant aux couleurs de son équipe et le lance sur l'adversaire. RÈGLE (écrite avant
# le code) :
#   - QUELLES SÉRIES : pour chaque joueur, sa plus longue série (points d'affilée sans panier de l'autre ; les contres ne
#     coupent rien ; la plus récente à égalité) si elle fait au moins 8 points — donc au plus 2 par vidéo (une par
#     joueur) ; si aucune n'atteint 8 mais qu'une série d'au moins 6 points existe : la plus longue du match (la plus
#     récente à égalité). Toujours au moins un super tir dès qu'une série de 6 points existe.
#   - QUAND : sur le DERNIER panier de la série, au vrai instant : le contact a['t'] est celui du panier, le HUD y passe
#     par le vrai chrono et le score y change, comme pour toute attaque.
#   - LE TEMPS : la charge dure environ 1,2 s ; or la place libre avant le dernier panier d'une série est de 0,1 à 0,7 s
#     (démo NBA : 0,14 et 0,15 s), même en prenant le plan précédent jusqu'à son contact. Le super tir prend donc le
#     TEMPS DU RALENTI : dès qu'il y a un super tir, il n'y a plus de ralenti (il rejouait le plus gros coup de la plus
#     grosse série, qui a toujours son super tir) ; chaque super tir insère SUPER_1093['avant'] (1,5 s) avant son contact
#     et ['apres'] (0,8 s) après, dans SA fenêtre (2,3 s : la durée du ralenti). Avec un seul super tir, seuls les paniers
#     entre l'ancien ralenti et le super tir avancent ; un second ajoute 2,3 s au temps fixe et l'échelle du montage
#     (durée 30–38 s) se recalcule. Les contacts gardent leur ordre et leur chrono ; deux fenêtres ne se chevauchent
#     jamais ; le gel du panier décisif tombe s'il est sur un super tir ; un 3 points qui suit ne prend rien sur lui.
#   - DÉROULÉ (S['supers']) : CHARGE de t0 à t_charge (≈ 1,2 s : position de tir à deux mains au-dessus de la tête, aura
#     aux couleurs de son équipe, sol fissuré, débris qui montent, foule qui se lève, caméra en contre-plongée qui
#     tourne, bandeau « SUPER SÉRIE 11-0 ») ; LANCER (0,14 s) ; le ballon d'énergie grossit et VOLE en comète (0,34 s)
#     jusqu'au contact t ; IMPACT (éclair, onde de choc, éclats, l'adversaire projeté en arrière) ; la barre d'énergie
#     de l'adversaire CHUTE DU TOTAL DE LA SÉRIE (la part prise depuis le premier panier de la série reste « en attente »
#     jusqu'à l'impact, puis tombe d'un coup) ; retour en garde avant t1.
#   - SON : grondement grave qui monte, souffle qui s'ouvre (aucune note aiguë), explosion sub-grave, rebonds du ballon
#     géant, clameur maximale ; la musique coupe pendant la charge, puis repart (drop) au contact.
#   - VERSION COURTE : le super tir (le plus gros s'il y en a deux) prend la place du « plus gros 3 points ou dunk ».
#   - 2D et 3D canvas : version simplifiée (bandeau, barre qui chute, le geste normal en fin de fenêtre) ; le spectacle
#     complet (aura, ballon d'énergie, comète, impact) est dans la scène gl.
SUPER_TIR_1093 = True                                # (les tests de l'ancien ralenti le coupent)
SUPER_1093 = {'serie': 8, 'garantie': SERIE_MIN, 'max': 2, 'avant': 1.5, 'apres': 0.8, 'vol': 0.34, 'lancer': 0.14}


def choix_supers_1093(att):
    """1093 : les séries qui déclenchent un super tir (règle ci-dessus), dans l'ordre du match → [{qui, pts, debut, fin}]
    (fin : l'indice du dernier panier de la série, celui du super tir)."""
    if not SUPER_TIR_1093:
        return []
    L = series(att)
    if not L:
        return []
    out = []
    for k in (0, 1):
        sk = [s for s in L if s['qui'] == k]
        if sk:
            b = max(sk, key=lambda s: (s['pts'], s['fin']))
            if b['pts'] >= SUPER_1093['serie']:
                out.append(b)
    if not out:
        b = max(L, key=lambda s: (s['pts'], s['fin']))
        if b['pts'] >= SUPER_1093['garantie']:
            out.append(b)
    return [dict(s) for s in sorted(out, key=lambda s: s['fin'])[:SUPER_1093['max']]]


def supers_1093(att, choix):
    """1093 : les instants de chaque super tir (une fois le montage posé) → S['supers']."""
    out = []
    for s in choix:
        a, d = att[s['fin']], att[s['debut']]
        tl = round(a['t'] - SUPER_1093['vol'], 3)
        out.append({'i': s['fin'], 'qui': s['qui'], 'victime': 1 - s['qui'], 'serie': s['pts'], 'debut': s['debut'],
                    't_debut': d['t'], 'cumul_avant': d['cumul'][s['qui']] - d['pts'], 't0': a['t0'],
                    't_charge': round(tl - SUPER_1093['lancer'], 3), 't_lacher': tl, 't': a['t'], 't1': a['t1']})
    return out


# 1094 (19/12/2026, Lucas : « Que les joueurs tombent au sol ou esquivent des coups […]. Les joueurs peuvent reculer quand
# ils prennent un coup. ») — LES ESQUIVES, FIDÈLES AU MATCH. RÈGLE (écrite avant le code) :
#   - SOURCE : chaque TIR MANQUÉ (2 ou 3 points ; jamais un lancer franc ; un tir contré est déjà un « contre ») d'un des
#     deux joueurs du duel, lu dans le jeu par jeu (tirs_manques_1094 : NBA, une action de tir à 0 point avec un seul
#     participant ; Europe, 2FGA / 3FGA, sauf le tir rejeté par un contre, AG, à 3 s près). Sans tirs manqués dans les
#     données : AUCUNE esquive.
#   - SENS : un tir manqué de A = une attaque de A ESQUIVÉE par B — A frappe, B esquive (buste qui tourne, recul, pas de
#     côté ou tête qui plonge, jamais deux fois de suite la même pour le même joueur), pas de point, pas d'énergie perdue,
#     une petite étiquette « ESQUIVE ! », un souffle (aucun choc).
#   - PLACE : entre deux actions du duel (attaques, dans l'ordre du jeu par jeu), AU PLUS UNE esquive : le tir manqué le
#     plus important de cet intervalle (importance_esquive_1094 : +2 au 4e quart-temps ou en prolongation, +1 si c'est un
#     3 points tenté, +1 si le duel est à 4 points ou moins, +0,5 dans les 2 dernières minutes du quart ; le plus récent à
#     égalité). Jamais après la dernière action d'un quart (le buzzer ne bouge pas).
#   - LE TEMPS : un tir manqué AVANT la première action d'un quart = l'esquive d'OUVERTURE, jouée dans la fin du bandeau du
#     quart (ESQ_1094['bandeau'] s, sans toucher au montage ; rien si un 3 points a pris la fin du bandeau ; les 2 plus
#     importantes au plus : sous le bandeau du quart, elles se voient moins). Les autres
#     PRENNENT du temps : chacune ajoute ESQ_1094['slot'] × l'échelle du montage juste avant l'action qui la suit ; elles
#     sont prises par importance décroissante tant que (1) il y en a au plus ESQ_1094['max'] (4) en tout et 2 par quart
#     (pas toutes au même moment), (2) l'échelle
#     des attaques reste au moins max(ECHELLE_MIN, 0,88 × l'échelle sans esquive) — les paniers ne sont jamais écrasés de
#     plus de 12 % et la vidéo reste dans 30–38 s — et (3) le rythme n'est pas déjà trop serré (échelle sans esquive au plancher
#     ECHELLE_MIN : aucune esquive payante, seulement celles d'ouverture).
#   - PANIERS ET CHRONO : les esquives ne changent ni l'ordre, ni le vrai chrono, ni le score d'aucun panier ; le HUD passe
#     toujours par le vrai chrono de chaque panier à son contact (l'esquive est entre deux paniers : le chrono y court
#     entre les deux) ; sans esquive retenue, les instants sont exactement ceux de 1093.
ESQ_1094 = {'slot': 0.55, 'coup': 0.55, 'max': 4, 'ouverture': 2, 'par_quart': 2, 'ecrase': 0.88, 'bandeau': 0.6, 'marge_bandeau': 0.02,
            'styles': ('buste', 'recul', 'cote', 'tete'), 'coups': ('direct', 'crochet', 'pied')}
ETIQUETTE_ESQUIVE_1094 = 'ESQUIVE !'

# 1094 (19/12/2026, Lucas : « Les joueurs peuvent reculer quand ils prennent un coup. », « que les joueurs tombent au
# sol ») — LE RECUL ET LES CHUTES. RÈGLE (écrite avant le code ; reculs_1094 la calcule, la scène gl la dessine) :
#   - À CHAQUE COUP REÇU (panier ou contre), le joueur touché RECULE pour de vrai sur le parquet, d'autant plus que le
#     coup est gros (RECUL_1094 : lancer franc 6 cm, 2 points et contre 28 cm, 3 points 50 cm, dunk 85 cm, boule de feu
#     90 cm + la roulade) : un petit saut en arrière (les deux pieds quittent le sol : rien ne glisse ; un simple pas sous
#     12 cm), puis il REVIENT EN GARDE EN AVANÇANT (des pas, pieds plantés), à 1,7 m/s au plus.
#   - LE TEMPS DISPONIBLE : jusqu'à la prochaine action (attaque ou esquive) moins 0,12 s — moins encore s'il en est
#     l'attaquant (debout au début de son geste) ; jamais au-delà de la fin du créneau d'un panier gelé (panier décisif)
#     ou rejoué au ralenti (le temps de la scène y saute) ; s'il manque, le recul est plus court (jamais rien n'est
#     poussé dans l'action suivante), et sous 0,2 s il n'y a pas de recul (le coup reçu capté seul).
#   - LES CHUTES : sur les gros coups — le DUNK, le PLUS GROS 3 POINTS de la vidéo (plus_gros_3_1094 : celui de la plus
#     grosse série en cours, au 4e quart-temps de préférence) et la BOULE DE FEU — il est PROJETÉ et TOMBE AU SOL :
#       · « sol » (1,3 s disponibles au moins) : projeté (0,3 s), au sol (0,12 à 0,6 s), il se relève (0,55 s : il
#         s'assoit en boule puis se redresse), puis revient ;
#       · « genou » (0,75 s au moins) : projeté plus court, un genou à terre, il se relève ;
#       · sinon : le gros recul seul ;
#       · la BOULE DE FEU : toujours projeté loin (0,28 s), il ROULE en arrière (roulade de 0,36 s qui le remet en boule
#         sur ses pieds) et se relève (0,2 s) ; s'il a le temps, il reste d'abord sonné au sol (0,45 s au plus) ; s'il n'a
#         pas le temps, les phases sont comprimées (jamais sous 70 %).
#   - LA DISTANCE RESTE COHÉRENTE : s'il n'a pas le temps de revenir avant la prochaine action, l'ATTAQUANT AVANCE vers
#     lui (« suivi » : il marche jusqu'à combler l'écart, 2,6 m/s au plus), puis tous deux reviennent ensemble (la
#     distance entre eux ne bouge plus) ; les gestes suivants visent les vraies positions (la scène corrige la distance
#     de frappe avec ces déplacements).
#   - Les instants des paniers, le chrono et le score ne bougent pas : seules les positions et les poses changent.
RECUL_1094 = {'lf': 0.06, '2': 0.28, 'contre': 0.28, '3': 0.5, 'dunk': 0.85, 'super': 0.9}
CHUTE_1094 = {'sol': 1.3, 'genou': 0.75, 'vol': 0.3, 'releve': 0.55, 'au_sol': (0.12, 0.6), 'marche': 1.6, 'retour_min': 0.25,
              'roulade': {'vol': 0.28, 'roule': 0.36, 'releve': 0.2, 'rayon': 0.22, 'sonne': 0.45, 'min': 0.7},
              'genou_vol': 0.22, 'genou_bas': 0.08, 'genou_releve': 0.3, 'suivi': 2.6, 'marge': 0.12}


# 1095 (20/12/2026, Lucas : « Il faut améliorer le son des attaques également. Inspire-toi des matchs de basket et des
# jeux de combat. ») — LES IMPACTS. RÈGLE (écrite avant le code ; impacts_1095 la calcule, la scène gl et le son la lisent) :
#   - chaque attaque a une CLASSE de coup, d'après le geste capté que la scène joue (le même choix : COUPS_1095 = COUPS_G
#     de la scène, même hache) : léger (direct, jab, lancer franc), moyen (crochet du droit, coude, contre, 3 points),
#     lourd (coup de pied, genou, dunk), énorme (boule de feu, K.O.) ;
#   - le son du coup suit le geste : direct = sec et rapide, crochet = plus lourd, coup de pied = « whomp » + claque,
#     genou / coude = craquement, contre = « block » mat (bloc 1095 de la bande-son) ;
#   - HIT-STOP : sur les coups moyens, lourds et énormes, un micro-silence de 30 à 60 ms AVANT l'impact (la musique, la
#     foule et les bruitages s'effacent, puis tout claque à l'instant du coup) et, dans la scène gl, un micro-gel de 2 ou 3
#     images À l'impact (les deux joueurs figés sur l'image du contact, puis ils rattrapent le temps en 0,15 s : aucun
#     instant d'attaque ne bouge) ; pas de gel d'image sur le panier décisif (déjà gelé), le ralenti, la boule de feu, ni
#     quand le coup fait tomber (la chute captée a son propre temps ; le micro-silence sonore, lui, reste).
HITSTOP_1095 = {'leger': (0.0, 0), 'moyen': (0.035, 2), 'lourd': (0.05, 3), 'enorme': (0.06, 3)}   # (silence s, images de gel)
RATTRAPE_1095 = 0.15                                 # après le gel : les poses rattrapent le temps en 0,15 s
COUPS_1095 = {'direct': ('DU_Direct', 'DU_Jab', 'DU_Droit'), 'crochet': ('DU_Coude', 'DU_Coude2', 'DU_Droit'),
              'pied': ('DU_PiedFace', 'DU_PiedCirc', 'DU_Croissant', 'DU_Genou')}
SON_GESTE_1095 = {'DU_Direct': 'direct', 'DU_Jab': 'direct', 'DU_Droit': 'crochet', 'DU_Coude': 'coude', 'DU_Coude2': 'coude',
                  'DU_PiedFace': 'pied', 'DU_PiedCirc': 'pied', 'DU_Croissant': 'pied', 'DU_Genou': 'genou'}
CLASSE_SON_1095 = {'direct': 'leger', 'crochet': 'moyen', 'coude': 'moyen', 'pied': 'lourd', 'genou': 'lourd', 'lf': 'leger',
                   'contre': 'moyen', '3': 'moyen', 'dunk': 'lourd', 'feu': 'enorme', 'ko': 'enorme'}


def hache_js(a, b=0):
    """1095 : la hache de la scène (basket/video_duel_scene.html, hache) — mêmes opérations 32 bits."""
    def imul(x, y):
        return ((x & 0xFFFFFFFF) * (y & 0xFFFFFFFF)) & 0xFFFFFFFF
    h = imul(int(a), 374761393) ^ imul(int(b) + 1013, 668265263)
    h = imul(h ^ (h >> 13), 1274126177)
    return ((h ^ (h >> 16)) & 0xFFFFFFFF) / 4294967296.0


def geste_capte_1095(a, i):
    """1095 : le geste capté que la scène gl joue pour le panier à 2 points i (planG : COUPS_G[variante], hache(i, 1090))."""
    if a['genre'] != '2':
        return None
    v = a.get('variante') or ('direct', 'crochet', 'pied')[int(hache_js(i, 41) * 3) % 3]
    L = COUPS_1095.get(v) or COUPS_1095['direct']
    return L[int(hache_js(i, 1090) * len(L)) % len(L)]


def impacts_1095(S):
    """1095 : la classe, le son et le hit-stop de chaque attaque (règle ci-dessus) → S['impacts'] (ordre du match)."""
    sup = {su['i'] for su in S.get('supers') or []}
    ral = (S.get('ralenti') or {}).get('i')
    chutes = {ev['i'] for ev in S.get('reculs') or [] if ev['type'] in ('sol', 'roulade', 'genou')}
    out = []
    for i, a in enumerate(S['attaques']):
        g = geste_capte_1095(a, i)
        son = 'feu' if i in sup else (SON_GESTE_1095.get(g, 'direct') if a['genre'] == '2' else a['genre'])
        classe = CLASSE_SON_1095[son]
        sil, gel = HITSTOP_1095[classe]
        if a.get('gel') or i == ral or i in sup or i in chutes:
            gel = 0                                      # (déjà gelé, au ralenti, la boule de feu, ou il tombe : la chute captée a son temps)
        # le gel et le rattrapage tiennent dans l'après du coup (le geste finit à sa place) : 2 images dès 0,15 s
        # d'après, 3 images dès 0,2 s ; le rattrapage dans les 85 % de l'après
        post = max(0.0, a['t1'] - a['t'] - (a.get('gel') or 0))
        gel = min(gel, int(0.45 * post * 30 + 1e-6))
        ratt = round(max(0.05, min(RATTRAPE_1095, 0.85 * post - gel / 30)), 4) if gel else 0.0
        out.append({'i': i, 't': a['t'], 'geste': g, 'son': son, 'classe': classe, 'silence': sil, 'gel': gel, 'rattrape': ratt})
    return out


# 1095 (20/12/2026, Lucas : 9 nouvelles animations, « chutes (Falling_Down, Shoulder_Hit_And_Fall) puis relevé
# (Getting_Up) pour les gros coups et la boule de feu ») : les chutes sont CAPTÉES (scène gl) ; la boule de feu projette
# (0,28 s de vol), le corps glisse sur le dos (0,3 s, 0,6 m), puis le relevé capté (0,5 s) ; la chute « sol » (dunk, plus
# gros 3 points) garde la règle de 1094 et gagne jusqu'à 0,3 s de relevé quand le temps le permet.
CHUTE_1095 = {'projete': {'vol': 0.28, 'glisse': 0.3, 'releve': 0.5, 'sonne': 0.3, 'min': 0.7, 'D2': 0.6}, 'releve_plus': 0.3}


def plus_gros_3_1094(att):
    """1094 : l'indice du « plus gros 3 points » de la vidéo (hors boule de feu) : la plus grosse série en cours, puis le
    4e quart-temps ou la prolongation, puis le plus tard ; None sans 3 points."""
    L = [i for i, a in enumerate(att) if a['genre'] == '3' and not a.get('super')]
    if not L:
        return None
    return max(L, key=lambda i: (serie_en_cours(att, i)[1], att[i]['q'] >= 4, i))


def _eo(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) * (1 - u)


def _lisse(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def offset_recul_1094(ev, x):
    """1094 : le recul (mètres, > 0 : en arrière) du joueur touché à l'instant x pour le coup ev (même calcul que la
    scène gl : rEvG)."""
    t = ev['t']
    if x <= t or x >= ev['tR1']:
        return 0.0
    r = ev['D'] * _eo((x - t) / max(1e-6, ev['t_out'] - t))
    if ev.get('D2'):
        r += ev['D2'] * _lisse((x - ev['t_roule0']) / max(1e-6, ev['t_roule1'] - ev['t_roule0']))
    if x > ev['tR0']:
        r *= 1 - _lisse((x - ev['tR0']) / max(1e-6, ev['tR1'] - ev['tR0']))
    return r


def offset_suivi_1094(ev, x):
    """1094 : l'avance (mètres, > 0 : vers l'adversaire) de l'attaquant qui suit le joueur projeté (même calcul que la
    scène gl)."""
    s = ev.get('suivi')
    if not s:
        return 0.0
    return min(s['F'] * _lisse((x - s['t0']) / max(1e-6, s['t1'] - s['t0'])), offset_recul_1094(ev, x))


def reculs_1094(S):
    """1094 : le recul et la chute de chaque coup reçu (règle ci-dessus) → S['reculs'] (ordre du match)."""
    att, esq = S['attaques'], S.get('esquives') or []
    sup = {su['i'] for su in S.get('supers') or []}
    actions = sorted([(a['t'], a['t0'], a['qui'], 'a') for a in att] + [(e['t'], e['t0'], e['qui'], 'e') for e in esq])
    gros3 = plus_gros_3_1094(att)
    C, R = CHUTE_1094, CHUTE_1094['roulade']
    out = []
    for i, a in enumerate(att):
        if a['pts'] <= 0 and a['genre'] != 'contre':
            continue
        v, t = 1 - a['qui'], a['t']
        nxt = next((x for x in actions if x[0] > t + 1e-6), None)
        t_lim = S['ko'] - 0.3
        if nxt is not None:
            tn, t0n, qn, kind = nxt
            t_lim = min(t_lim, tn - C['marge'] if qn != v else min(tn - C['marge'], t0n + 0.1))
            if kind == 'e':
                t_lim = min(t_lim, t0n + 0.05)
        # (le temps de la scène saute après un gel — la fin du créneau est rattrapée — et après un ralenti : rien au-delà)
        if a.get('gel'):
            t_lim = min(t_lim, a['t1'] - a['gel'] - 0.02)
        if S.get('ralenti') and S['ralenti']['i'] == i:
            t_lim = min(t_lim, a['t1'] - 0.02)
        avail = t_lim - t
        genre = 'super' if i in sup else a['genre']
        D = RECUL_1094[genre]
        ev = {'i': i, 'qui': v, 'par': a['qui'], 'genre': genre, 't': t, 'D': D, 'D2': 0.0, 'suivi': None}
        chute = None
        if genre == 'super':
            chute = 'roulade'
        elif genre == 'dunk' or i == gros3:
            chute = 'sol' if avail >= C['sol'] else 'genou' if avail >= C['genou'] else None
        if chute == 'roulade':
            # 1095 : la boule de feu PROJETTE au sol (chute captée), le corps GLISSE sur le dos (D2, juste après l'impact au
            # sol), reste un instant sonné, puis se RELÈVE (Getting_Up capté) — plus de roulade arrière construite
            R = CHUTE_1095['projete']
            base = R['vol'] + R['glisse'] + R['releve']
            k = max(R['min'], min(1.0, avail / base))
            sonne = max(0.0, min(R['sonne'], avail - base - 0.3)) if k >= 1.0 else 0.0
            t_out = t + R['vol'] * k
            ev.update(type='roulade', t_out=t_out, t_sol=t_out, t_roule0=t_out, D2=R['D2'])
            ev['t_roule1'] = ev['t_roule0'] + R['glisse'] * k
            ev['t_rel0'] = ev['t_roule1'] + sonne
            ev['t_debout'] = ev['t_rel0'] + R['releve'] * k
        elif chute == 'sol':
            t_out = t + C['vol']
            au_sol = max(C['au_sol'][0], min(C['au_sol'][1], avail - 1.25))
            ev.update(type='sol', t_out=t_out, t_sol=t_out, t_rel0=t_out + au_sol)
            # 1095 : le relevé capté (Getting_Up) prend plus de temps quand il y en a (0,55 à 0,85 s)
            ev['t_debout'] = ev['t_rel0'] + C['releve'] + max(0.0, min(CHUTE_1095['releve_plus'], avail - 1.25 - C['au_sol'][1] - 0.1))
        elif chute == 'genou':
            ev.update(type='genou', D=min(D, 0.6), t_out=t + C['genou_vol'], t_sol=t + C['genou_vol'] + 0.08)
            ev['t_rel0'] = ev['t_sol'] + C['genou_bas']
            ev['t_debout'] = ev['t_rel0'] + C['genou_releve']
        if chute:
            tot = ev['D'] + ev['D2']
            ev['tR0'] = ev['t_debout'] + 0.03
            ev['tR1'] = ev['tR0'] + max(C['retour_min'], tot / C['marche'])
            ev['h'] = 0.0
            if ev['tR1'] > t_lim:                        # pas le temps de revenir : l'attaquant avance vers lui
                F = offset_recul_1094(ev, t_lim)
                t0s, t1s = t + 0.3, max(t + 0.45, t_lim - 0.05)
                F = min(F, C['suivi'] * (t1s - t0s))
                if F > 0.05:
                    ev['suivi'] = {'qui': a['qui'], 'F': round(F, 3), 't0': round(t0s, 3), 't1': round(t1s, 3)}
        else:
            def duree(d):
                return (0.08 + 0.25 * d) + 0.02 + max(0.12, d / 1.7)
            if avail < 0.2:
                continue
            d = D
            if duree(d) > avail:
                lo, hi = 0.0, D
                for _ in range(30):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if duree(mid) <= avail else (lo, mid)
                d = lo
            if d < 0.02:
                continue
            ev.update(type='saut' if d >= 0.12 else 'pas', D=round(d, 4), t_out=t + 0.08 + 0.25 * d)
            ev['t_sol'] = ev['t_rel0'] = ev['t_debout'] = ev['t_out']
            ev['tR0'] = ev['t_out'] + 0.02
            ev['tR1'] = ev['tR0'] + max(0.12, d / 1.7)
            ev['h'] = round(0.05 + 0.08 * d, 4) if d >= 0.12 else 0.0
        # 1096 (20/12/2026, Lucas : « À voir si les personnes peuvent plus reculer par moment, comme prendre leurs
        # distances. ») : après un GROS coup (3 points, dunk, boule de feu, chute), il reste reculé plus longtemps et
        # revient plus lentement — seulement si le temps le permet avant la prochaine action (sinon rien ne change)
        if (genre in RECUL_LONG_1096['genres'] or chute) and not ev.get('suivi'):
            tot = ev['D'] + ev['D2']
            ret0 = ev['tR1'] - ev['tR0']
            ret1 = max(ret0, tot / RECUL_LONG_1096['marche'])
            if ev['tR0'] + ret1 > t_lim - 0.05:
                ret1 = ret0
            tenue = max(0.0, min(RECUL_LONG_1096['tenue'], t_lim - 0.05 - ev['tR0'] - ret1))
            ev['tR0'] += tenue
            ev['tR1'] = ev['tR0'] + ret1
            ev['long'] = round(tenue, 4)
        for kx in ('t_out', 't_sol', 't_rel0', 't_debout', 'tR0', 'tR1', 't_roule0', 't_roule1'):
            if kx in ev:
                ev[kx] = round(ev[kx], 4)
        ev['D'], ev['D2'] = round(ev['D'], 4), round(ev['D2'], 4)
        out.append(ev)
    return out


def styles_esquives_1094(S):
    """1094 : le style de chaque esquive (ESQ_1094['styles'] : buste, recul, côté, tête ; chaque joueur parcourt les
    styles dans un ordre fixé par le match, jamais deux fois de suite le même) et le coup du tireur (direct, crochet,
    coup de pied, de la même façon) ; l'étiquette « ESQUIVE ! »."""
    compte = {}
    for e in S.get('esquives') or []:
        for cle, L, champ in (('s', ESQ_1094['styles'], 'style'), ('c', ESQ_1094['coups'], 'coup')):
            qui = e['victime'] if cle == 's' else e['qui']
            n = compte.get((cle, qui), 0)
            compte[(cle, qui)] = n + 1
            e[champ] = L[(graine(f"{S['id']}|esquive|{cle}|{qui}") + n) % len(L)]
        e['etiquette'] = ETIQUETTE_ESQUIVE_1094
    return S


def echelle_1094(fixe, var):
    """L'échelle des attaques (règle de durée en tête du module : 30–38 s, entre ×0,55 et ×1,5) — le calcul de 1084,
    sorti en fonction (1094 : il sert aussi au choix des esquives)."""
    f = 1.0
    if var > 0:
        if fixe + var > DUREE_MAX:
            f = (DUREE_MAX - fixe) / var
        elif fixe + var < DUREE_MIN:
            f = (DUREE_MIN - fixe) / var
    return min(ECHELLE_MAX, max(ECHELLE_MIN, f))


def tirs_manques_1094(P, j1, j2):
    """1094 : les tirs manqués (hors lancers francs et tirs contrés) des deux joueurs du duel → [{q, reste, qui, valeur}]
    dans l'ordre du jeu par jeu ; [] si le jeu par jeu n'en a pas."""
    if not P or not P.get('L'):
        return []
    k = [cle_joueur(j1['id']), cle_joueur(j2['id'])]
    out = []
    dernier = None
    if P.get('genre') == 'nba':
        types = P.get('types') or {}
        for e in P['L']:
            if not isinstance(e, list) or len(e) < 6:
                continue
            q = int(e[0] or 0)
            reste = secondes(e[1])
            reste = dernier if reste is None else reste
            dernier = reste
            ids = [str(i) for i in (e[3] or [])]
            texte = str(types.get(str(e[4])) or '').lower()
            if q < 1 or int(e[5] or 0) != 0 or len(ids) != 1 or 'free throw' in texte or not TIRS_ESPN.search(texte):
                continue
            c = cle_joueur(ids[0])
            if c in k and reste is not None:
                va = e[10] if len(e) > 10 and e[10] in (2, 3) else (3 if 'three' in texte else 2)
                out.append({'q': q, 'reste': float(reste), 'qui': k.index(c), 'valeur': int(va)})
        return out
    rejets = []
    for e in P['L']:
        if isinstance(e, list) and len(e) >= 5 and str(e[4]).strip() == 'AG':
            rejets.append((int(e[0] or 0), secondes(e[1]), cle_joueur(e[3])))
    for e in P['L']:
        if not isinstance(e, list) or len(e) < 5:
            continue
        q = int(e[0] or 0)
        reste = secondes(e[1])
        reste = dernier if reste is None else reste
        dernier = reste
        ty, c = str(e[4]).strip(), cle_joueur(e[3])
        if q < 1 or ty not in ('2FGA', '3FGA') or c not in k or reste is None:
            continue
        if any(r[0] == q and r[2] == c and r[1] is not None and abs(r[1] - reste) <= 3 for r in rejets):
            continue                                     # le tir rejeté par un contre : c'est le contre qui le raconte
        out.append({'q': q, 'reste': float(reste), 'qui': k.index(c), 'valeur': 3 if ty == '3FGA' else 2})
    return out


def importance_esquive_1094(r, cum):
    """1094 : l'importance d'un tir manqué (règle ci-dessus) ; cum : le score du duel juste avant."""
    return (2.0 if r['q'] >= 4 else 0.0) + (1.0 if r['valeur'] == 3 else 0.0) + (1.0 if abs(cum[0] - cum[1]) <= 4 else 0.0) \
        + (0.5 if r['reste'] <= 120 else 0.0)


def choix_esquives_1094(att, rates, par_q, fixe, var, f_sans):
    """1094 : les esquives retenues (règle ci-dessus), sans leurs instants → [{avant (l'action qui suit), bandeau, qui
    (le tireur), victime (celui qui esquive), q, reste, chrono, valeur, importance}]."""
    if not rates:
        return []
    par_intervalle = {}
    for r in rates:
        L = par_q.get(r['q']) or []
        if not L:
            continue
        kk = sum(1 for i in L if att[i]['reste'] > r['reste'])   # actions du quart strictement avant le tir manqué
        if kk >= len(L):                                 # après la dernière action du quart : jamais (le buzzer ne bouge pas)
            continue
        if kk:
            cum = att[L[kk - 1]]['cumul']
        else:                                            # avant la première action du quart : le score d'avant le quart
            j = L[0]
            cum = [att[j]['cumul'][0] - (att[j]['pts'] if att[j]['qui'] == 0 else 0),
                   att[j]['cumul'][1] - (att[j]['pts'] if att[j]['qui'] == 1 else 0)]
        imp = importance_esquive_1094(r, cum)
        cle = (r['q'], kk)
        e = {'avant': L[kk], 'bandeau': kk == 0, 'qui': r['qui'], 'victime': 1 - r['qui'], 'q': r['q'], 'reste': r['reste'],
             'chrono': chrono_txt(r['reste']), 'valeur': r['valeur'], 'importance': imp}
        d = par_intervalle.get(cle)
        if d is None or (imp, -r['reste']) > (d['importance'], -d['reste']):
            par_intervalle[cle] = e
    cand = sorted(par_intervalle.values(), key=lambda e: (-e['importance'], e['q'] < 4, e['reste'], e['avant']))
    out = [e for e in cand if e['bandeau']][:ESQ_1094['ouverture']]
    seuil = max(ECHELLE_MIN, ESQ_1094['ecrase'] * f_sans)
    if f_sans > ECHELLE_MIN + 1e-9:
        n = 0
        for e in cand:
            if e['bandeau'] or len(out) >= ESQ_1094['max'] or sum(1 for x in out if x['q'] == e['q']) >= ESQ_1094['par_quart']:
                continue
            v2 = var + (n + 1) * ESQ_1094['slot']
            f2 = echelle_1094(fixe, v2)
            if f2 < seuil - 1e-9 or fixe + v2 * f2 > DUREE_MAX + 1e-6:
                break
            out.append(e)
            n += 1
    return sorted(out, key=lambda e: (e['q'], -e['reste']))


# 1096 (20/12/2026, Lucas, après écoute de la 1095 : « À voir si les personnes peuvent plus reculer par moment, comme
# prendre leurs distances. Inspire-toi des jeux de combat. ») — PRENDRE SES DISTANCES : LE JEU « NEUTRE ». RÈGLE (écrite
# avant le code ; neutre_1096 la calcule, la scène gl la dessine, offset_neutre_1096 / angle_tourne_1096 en sont le calcul
# de référence, le même que la scène) :
#   - OCCUPÉ / LIBRE : un joueur est OCCUPÉ pendant ses attaques ([t0, t1]), pendant un coup qu'il reçoit (de l'instant du
#     contact − NEUTRE_1096['garde'] jusqu'à la fin de sa réaction : fin du créneau de l'attaque ou fin de son recul de
#     reculs_1094), pendant qu'il suit un joueur projeté, pendant les esquives, le gel, le ralenti, la boule de feu (les deux
#     joueurs), là où le temps de la scène saute (fin du créneau d'un panier gelé, autour du ralenti), la fin de quart
#     (de la corne au bandeau du quart suivant), le balayage du bandeau (ses 0,34 premières
#     secondes : les lames couvrent l'écran), avant le premier quart et à partir du K.O. − 0,3 s.
#     Ailleurs, il est LIBRE : ce sont ses fenêtres « neutres » [a, b] (durée L).
#   - QUAND LE TEMPS LE PERMET (L ≥ NEUTRE_1096['min'] = 0,6 s), dans chaque fenêtre libre d'un joueur :
#       · RETRAIT RAPIDE (« backdash ») au début : un petit saut arrière (les deux pieds quittent le parquet), de D =
#         0,6 m (fenêtre de 0,6 s) à 1,2 m (fenêtre de 1,4 s et plus), en 0,24 à 0,32 s ; D × 1,1 s'il MÈNE le duel de 4
#         points ou plus (il garde ses distances), × 0,85 s'il est MENÉ de 4 points ou plus (pressé de revenir) ;
#       · puis il RELANCE : si la fenêtre finit sur SA PROPRE ATTAQUE, ou s'il est mené, par une AVANCÉE RAPIDE (« dash » :
#         un saut en avant rasant de 0,2 à 0,26 s) qui le pose à sa place juste au début de son geste (le dash avant le
#         coup) ; sinon par une AVANCÉE PRUDENTE (des pas, 1,1 m/s au plus) qui le remet en garde avant le coup qu'il va
#         recevoir ; entre les deux il tient sa distance au moins NEUTRE_1096['tenue'] s (sinon D diminue, jusqu'à 0,6 m ;
#         une avancée prudente qui ne tient pas même avec 0,6 m devient un dash ; sinon rien) ;
#       · celui qui DRIBBLE pendant le bandeau du quart ne saute pas : il RECULE EN DRIBBLANT (des pas, 1,3 m/s au plus,
#         0,8 m au plus, 0,3 m au moins) puis relance par un DASH jusqu'au début de sa première attaque.
#   - APRÈS UN GROS COUP SUBI (3 points, dunk, boule de feu, chute) : le joueur touché reste reculé plus longtemps
#     (jusqu'à RECUL_LONG_1096['tenue'] s de plus) et revient plus lentement (RECUL_LONG_1096['marche'] m/s), si le temps
#     le permet avant la prochaine action (reculs_1094 : sinon rien ne change).
#   - AVANT UN 3 POINTS : pendant le dribble (phases_tir3_1092 : de A à B, 0,25 s au moins), le tireur RECULE EN DRIBBLANT
#     pour prendre la distance de tir (1,5 m/s au plus, 0,7 m au plus), tire de là, puis revient après le contact (dash,
#     ou pas s'il a le temps) avant sa prochaine action ; s'il n'a pas le temps de revenir, le recul est plus court
#     (jamais sous 0,25 m : sinon rien).
#   - TOURNOIEMENT : dans une fenêtre où les DEUX sont libres (le dribbleur du bandeau compris) d'au moins 0,55 s, les deux
#     tournent l'un autour de l'autre (pas chassés latéraux : chaque pied posé reste à sa place au sol) : la paire pivote
#     autour de son milieu, de 0 à ±14–26° puis revient (profil sin², nul aux bords), le sens alterné d'une fenêtre à
#     l'autre ; chacun parcourt au plus NEUTRE_1096['tourne']['depl'] m de côté ; la CAMÉRA SUIT (elle pivote avec eux, et
#     recule quand ils s'éloignent).
#   - INVARIANTS : les instants des attaques, le chrono et le score ne bougent pas ; à chaque contact (et pendant tout ce
#     qui est occupé) le déplacement neutre et l'angle sont NULS : la distance de frappe est exactement celle d'avant
#     (seule exception voulue : le tireur d'un 3 points, reculé à l'instant où SON projectile touche — le touché, lui, est
#     à sa place) ;
#     on ne fait que reculer et revenir (jamais l'un dans l'autre) ; tout est déterministe (aucun hasard).
NEUTRE_1096 = {'min': 0.6, 'garde': 0.12, 'tenue': 0.08, 'marge': 0.03, 'D': (0.6, 1.2), 'mene': 4,
               'backdash': (0.24, 0.32), 'h_back': (0.07, 0.11), 'dash': (0.2, 0.26), 'h_dash': 0.05, 'avance': 1.1,
               'dribble': {'v': 1.3, 'max': 0.8}, 'tir3': {'v': 1.5, 'max': 0.7, 'min': 0.25, 'dribble_min': 0.25},
               'tourne': {'min': 0.55, 'deg': (14.0, 26.0), 'depl': 0.38, 'bord': 0.04}, 'voile': 0.34}
RECUL_LONG_1096 = {'tenue': 0.45, 'marche': 1.0, 'genres': ('3', 'dunk', 'super')}
DEMI_ECART_1096 = 248.4 / 340.0                       # le demi-écart des bassins en garde (m) : D3.sx / KG de la scène


def _forme_1096(m, u):
    """1096 : l'avancement d'un mouvement neutre (0 → 1) — un saut file presque à vitesse constante (vol), des pas sont
    lissés (départ et arrivée doux). Même calcul que la scène gl (neutreMG)."""
    u = min(1.0, max(0.0, u))
    l = u * u * (3 - 2 * u)
    return 0.65 * u + 0.35 * l if m['saut'] else l


def offset_neutre_1096(S, k, x):
    """1096 : le déplacement neutre (m, > 0 : en arrière) du joueur k à l'instant x (même calcul que la scène gl)."""
    d = 0.0
    for m in S.get('neutre') or []:
        if m['qui'] != k or x < m['t0']:
            continue
        if x >= m['t1']:
            d = m['d1']
            continue
        return m['d0'] + (m['d1'] - m['d0']) * _forme_1096(m, (x - m['t0']) / max(1e-6, m['t1'] - m['t0']))
    return d


def angle_tourne_1096(S, x):
    """1096 : l'angle (rad) dont la paire a pivoté autour de son milieu à l'instant x (même calcul que la scène gl)."""
    import math
    for w in S.get('tourne') or []:
        if w['t0'] < x < w['t1']:
            return w['angle'] * math.sin(math.pi * (x - w['t0']) / (w['t1'] - w['t0'])) ** 2
    return 0.0


def occupations_1096(S, tir3=()):
    """1096 : les intervalles OCCUPÉS de chaque joueur (règle ci-dessus) → {0: [(a, b)], 1: [(a, b)]} triés ; tir3 : les
    reculs du tireur avant un 3 points déjà posés (occupés aussi)."""
    att, G = S['attaques'], NEUTRE_1096['garde']
    rec = {ev['i']: ev for ev in S.get('reculs') or []}
    occ = {0: [], 1: []}
    deux = []
    for i, a in enumerate(att):
        k = a['qui']
        occ[k].append((a['t0'], a['t1']))
        ev = rec.get(i)
        occ[1 - k].append((a['t'] - G, max(a['t1'], ev['tR1'] if ev else a['t'] + 0.15)))
        if ev and ev.get('suivi'):
            occ[ev['suivi']['qui']].append((ev['suivi']['t0'], ev['tR1']))
    for su in S.get('supers') or []:
        ev = rec.get(su['i'])
        deux.append((su['t0'] - 0.05, max(su['t1'], ev['tR1'] if ev else su['t1'])))
    for e in S.get('esquives') or []:
        deux.append((e['t0'] - 0.05, e['t1'] + 0.05))
    for cle in ('gel', 'ralenti'):
        if S.get(cle):
            deux.append((S[cle]['t0'], S[cle]['t1']))
    # (le temps de la scène SAUTE à la fin du créneau d'un panier gelé, et il est rejoué autour d'un ralenti : rien n'y bouge)
    for a in att:
        if a.get('gel'):
            deux.append((a['t1'] - a['gel'] - 0.02, a['t1'] + 0.02))
    if S.get('ralenti'):
        r_ = S['ralenti']
        imp = r_.get('impact', att[r_['i']]['t'])
        deux.append((min(r_['t0'], imp - RALENTI_AVANT) - 0.02, max(r_['t1'], imp + RALENTI_APRES) + 0.02))
    R = S['rounds']
    for j, r in enumerate(R):
        deux.append((r['t_fin'], R[j + 1]['t0'] if j + 1 < len(R) else S['ko']))
        deux.append((r['t0'], r['t0'] + NEUTRE_1096['voile']))    # le balayage du bandeau (les lames couvrent l'écran)
    deux.append((-1.0, R[0]['t0']))
    deux.append((S['ko'] - 0.3, S['duree'] + 1.0))
    for m in tir3:
        occ[m['qui']].append((m['t0'], m['t1']))
    for k in (0, 1):
        occ[k] = sorted(occ[k] + deux)
    return occ


def libres_1096(S, tir3=()):
    """1096 : les fenêtres LIBRES [(a, b, fin)] de chaque joueur ; fin : 'attaque' si la fenêtre finit au début de sa
    propre attaque (le dash avant le coup), sinon 'autre'."""
    occ = occupations_1096(S, tir3)
    debuts = {k: {round(a['t0'], 6) for a in S['attaques'] if a['qui'] == k} for k in (0, 1)}
    out = {0: [], 1: []}
    for k in (0, 1):
        t = -1.0
        for a, b in occ[k]:
            if a > t + 1e-6:
                out[k].append((t, a, 'attaque' if round(a, 6) in debuts[k] else 'autre'))
            t = max(t, b)
    return out


def _ecart_duel_1096(S, k, t):
    """1096 : l'écart du duel (points de k − points de l'autre) juste avant l'instant t."""
    cum = [0, 0]
    for a in S['attaques']:
        if a['t'] < t:
            cum = a['cumul']
    return cum[k] - cum[1 - k]


def _dribbleur_bandeau_1096(S, k, a):
    """1096 : le joueur k dribble-t-il pendant le bandeau qui contient l'instant a (dribbleBandeauG de la scène) ?"""
    for r in S['rounds']:
        if r['t0'] - 1e-6 <= a < r['t_combat'] and dribbleur_1090(S, r) == k:
            return True
    return False


def neutre_1096(S):
    """1096 : les mouvements du jeu neutre (règle ci-dessus) → (S['neutre'] : [{qui, type, t0, t1, d0, d1, saut, h}],
    S['tourne'] : [{t0, t1, angle}])."""
    import math
    N, att = NEUTRE_1096, S['attaques']
    occ0 = occupations_1096(S)
    mv = []
    # 1. avant un 3 points : le tireur recule en dribblant, tire de là, puis revient avant sa prochaine action
    tir3 = []
    T3 = N['tir3']
    for i, a in enumerate(att):
        if a['genre'] != '3' or a.get('super'):
            continue
        A, B, _, _, _ = phases_tir3_1092(a)
        if B - A < T3['dribble_min']:
            continue
        k = a['qui']
        prochain = min([x for x, y in occ0[k] if x > a['t'] + 1e-6] + [S['ko'] - 0.3])
        Lr = prochain - (a['t'] + 0.06) - N['marge']
        D = min(T3['max'], T3['v'] * (B - A - 0.03))
        Td = N['dash'][0]
        if Lr >= D / N['avance'] + 0.05:                 # le temps de revenir à pas comptés
            ret = {'type': 'retour', 'saut': False, 'h': 0.0, 'dur': max(0.25, D / N['avance'])}
        else:                                            # sinon un dash (le recul raccourci s'il le faut)
            D = min(D, max(0.0, 4.5 * (Lr - 0.02)))
            ret = {'type': 'dash', 'saut': True, 'h': N['h_dash'], 'dur': max(Td, min(N['dash'][1], Lr))}
        if D < T3['min'] or Lr < Td:
            continue
        t_r0 = a['t'] + 0.06
        mv.append({'qui': k, 'type': 'recul_tir3', 't0': round(A + 0.03, 4), 't1': round(B, 4), 'd0': 0.0, 'd1': round(D, 4), 'saut': False, 'h': 0.0})
        mv.append({'qui': k, 'type': ret['type'], 't0': round(t_r0, 4), 't1': round(t_r0 + ret['dur'], 4), 'd0': round(D, 4), 'd1': 0.0,
                   'saut': ret['saut'], 'h': ret['h']})
        tir3.append({'qui': k, 't0': A, 't1': t_r0 + ret['dur'] + N['marge']})
    # 2. les fenêtres libres de chacun : retrait rapide, tenue, relance (dash ou avancée prudente) ; le dribbleur du bandeau
    lib = libres_1096(S, tir3)
    for k in (0, 1):
        for a, b, fin in lib[k]:
            L = b - a
            if L < N['min']:
                continue
            ecart = _ecart_duel_1096(S, k, a)
            mene, est_mene = ecart >= N['mene'], ecart <= -N['mene']
            if _dribbleur_bandeau_1096(S, k, a):
                Dr = N['dribble']
                D = min(Dr['max'], 0.45 + 0.5 * (L - 0.6))
                while D >= N['D'][0] * 0.5:
                    tr = D / Dr['v']
                    td = N['dash'][0] + (N['dash'][1] - N['dash'][0]) * min(1.0, max(0.0, (D - 0.6) / 0.6))
                    if 0.02 + tr + N['tenue'] + td <= L - N['marge']:
                        break
                    D -= 0.05
                else:
                    continue
                t0 = a + 0.02
                mv.append({'qui': k, 'type': 'recul_dribble', 't0': round(t0, 4), 't1': round(t0 + tr, 4), 'd0': 0.0, 'd1': round(D, 4), 'saut': False, 'h': 0.0})
                mv.append({'qui': k, 'type': 'dash', 't0': round(b - td, 4), 't1': round(b, 4), 'd0': round(D, 4), 'd1': 0.0, 'saut': True, 'h': N['h_dash']})
                continue
            D = N['D'][0] + 0.75 * (L - N['min'])
            D *= 1.1 if mene else 0.85 if est_mene else 1.0
            D = min(N['D'][1], max(N['D'][0], D))
            dash = fin == 'attaque' or est_mene
            choix = None
            for dsh in ((True,) if dash else (False, True)):     # l'avancée prudente d'abord (D diminue), sinon le dash
                Dd = D
                while Dd >= N['D'][0] - 1e-9:
                    f = (Dd - N['D'][0]) / (N['D'][1] - N['D'][0])
                    tb = N['backdash'][0] + (N['backdash'][1] - N['backdash'][0]) * f
                    tr = (N['dash'][0] + (N['dash'][1] - N['dash'][0]) * f) if dsh else max(0.25, Dd / N['avance'])
                    if 0.02 + tb + N['tenue'] + tr <= L - (0.0 if dsh and fin == 'attaque' else N['marge']):
                        choix = (Dd, tb, tr, dsh, f)
                        break
                    Dd -= 0.05
                if choix:
                    break
            if not choix:
                continue
            D, tb, tr, dsh, f = choix
            t0 = a + 0.02
            fin_r = b if (dsh and fin == 'attaque') else b - N['marge']
            mv.append({'qui': k, 'type': 'backdash', 't0': round(t0, 4), 't1': round(t0 + tb, 4), 'd0': 0.0, 'd1': round(D, 4), 'saut': True,
                       'h': round(N['h_back'][0] + (N['h_back'][1] - N['h_back'][0]) * f, 4)})
            mv.append({'qui': k, 'type': 'dash' if dsh else 'avance', 't0': round(fin_r - tr, 4), 't1': round(fin_r, 4), 'd0': round(D, 4), 'd1': 0.0,
                       'saut': dsh, 'h': N['h_dash'] if dsh else 0.0})
    mv.sort(key=lambda m: (m['t0'], m['qui']))
    S_ = dict(S, neutre=mv)
    # 3. le tournoiement : les fenêtres où les deux sont libres (le dribbleur du bandeau compris), d'au moins 0,55 s
    Tn = N['tourne']
    com = []
    for a0, b0, _ in lib[0]:
        for a1, b1, _ in lib[1]:
            a, b = max(a0, a1), min(b0, b1)
            if b - a >= Tn['min']:
                com.append((a, b))
    tourne = []
    for j, (a, b) in enumerate(sorted(com)):
        t0, t1 = a + Tn['bord'], b - Tn['bord']
        L = t1 - t0
        deg = min(Tn['deg'][1], Tn['deg'][0] + (Tn['deg'][1] - Tn['deg'][0]) * (L - Tn['min']) / 0.8)
        demi = max(DEMI_ECART_1096 + 0.5 * (offset_neutre_1096(S_, 0, t0 + u * L) + offset_neutre_1096(S_, 1, t0 + u * L)) for u in (0.25, 0.5, 0.75))
        ang = min(math.radians(deg), Tn['depl'] / demi)
        sens = 1 if (graine(f"{S['id']}|tourne") + j) % 2 == 0 else -1
        tourne.append({'t0': round(t0, 4), 't1': round(t1, 4), 'angle': round(sens * ang, 5)})
    return mv, tourne


def verifier_neutre_1096(S):
    """1096 : les invariants de la règle (déplacement et angle nuls à chaque contact et pendant ce qui est occupé, rien
    en avant de la garde) → liste des écarts (vide si tout va bien)."""
    out = []
    occ = occupations_1096(S)
    temps = [(a['t'], a['qui'] if a['genre'] == '3' else -1) for a in S['attaques']] + [(e['t'], -1) for e in S.get('esquives') or []]
    for t, tireur in temps:
        for k in (0, 1):
            if k != tireur and abs(offset_neutre_1096(S, k, t)) > 1e-9:
                out.append(('contact', k, t))
        if abs(angle_tourne_1096(S, t)) > 1e-9:
            out.append(('angle', t))
    L = S.get('neutre') or []
    for m in L:
        if min(m['d0'], m['d1']) < -1e-9:
            out.append(('en_avant', m))
    # (le recul du tireur avant un 3 points est dans sa propre attaque : du début du recul à la fin de son retour)
    spans = []
    for j, m in enumerate(L):
        if m['type'] == 'recul_tir3':
            r = next((x for x in L[j + 1:] if x['qui'] == m['qui']), None)
            spans.append((m['qui'], m['t0'], r['t1'] if r else m['t1']))
    for k in (0, 1):
        for a, b in occ[k]:
            for x in (a + 0.01, (a + b) / 2):
                if a + 0.01 < b and not any(q == k and u0 - 1e-6 <= x <= u1 + 1e-6 for q, u0, u1 in spans) \
                        and abs(offset_neutre_1096(S, k, x)) > 1e-9:
                    out.append(('occupe', k, x))
    return out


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
        if a.get('super'):                               # 1093 : le super tir a la sienne, plus longue
            n, sous, t1 = a['pts'], ETIQUETTE_SUPER_1093, t0 + DUREE_ETIQUETTE_SUPER_1093
        elif (a['genre'] == 'lf' and prec and prec['genre'] == 'lf' and prec['qui'] == a['qui'] and prec['t1'] >= t0 - 0.05
                and not prec.get('ralenti') and not prec.get('super')):
            n = prec['n'] + 1
            gros, sous, suite = f'+{n}', 'LANCERS FRANCS', True
        else:
            n = a['pts']
        out.append({'i': i, 'qui': a['qui'], 'cote': cote, 'genre': a['genre'], 'gros': gros, 'sous': sous, 'suite': suite,
                    'n': n, 't0': round(t0, 3), 't1': round(t1, 3), **({'super': True} if a.get('super') else {})})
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
        for su in S.get('supers') or []:             # 1093 : ni sur le bandeau du super tir (la charge)
            if not e.get('super') and e['t0'] < su['t0'] < e['t1']:
                e['t1'] = su['t0']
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
    # pas de sous-titre sur les bandeaux de round, ni pendant le ralenti (sauf le sien), ni après le K.O. ; 1093 : ni
    # pendant la charge d'un super tir (son bandeau « SUPER SÉRIE » parle)
    for s in out:
        for r in S['rounds']:
            if s['t0'] < r['t_fin'] < s['t1']:
                s['t1'] = r['t_fin']
        if ral and s['genre'] != 'ralenti' and s['t0'] < ral['t0'] < s['t1']:
            s['t1'] = ral['t0']
        for su in S.get('supers') or []:
            if s['t0'] < su['t0'] < s['t1']:
                s['t1'] = su['t0']
        s['t1'] = min(s['t1'], S['ko'])
    return [{'t0': round(s['t0'], 3), 't1': round(s['t1'], 3), 'texte': s['texte'], 'genre': s['genre']}
            for s in out if s['t1'] - s['t0'] > (0.05 if s['genre'] == 'serie' else 0.25)
            and not any(su['t0'] - 1e-6 <= s['t0'] < su['t'] for su in S.get('supers') or [])]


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


def scenario(m, j1, j2, att, proj, couleurs, numeros=None, lang='fr', rates=None):
    """Tout ce que la scène dessine (rien n'est tiré au hasard dans la page). 1094 : rates — les tirs manqués des deux
    joueurs (tirs_manques_1094) : les esquives."""
    comp = m.get('comp') if m.get('comp') in PERIODE else 'E'
    pts = [j1['pts'], j2['pts']]
    gagnant = None if pts[0] == pts[1] else (0 if pts[0] > pts[1] else 1)
    n_per = max([4] + [a['q'] for a in att])
    variantes(att, m.get('id'))                          # 1086 : variantes des gestes, plans de caméra
    plans(att)
    M = montage(att, n_per, gagnant, rates)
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
    S['arene'] = arene_1092(S)                           # 1092 : le thème de l'arène (rendu gl)
    if S.get('finish'):                                  # 1097 : la chute captée du perdant au coup final (selon le match)
        S['finish']['chute'] = CHUTE_FINALE_1097[graine(S['id']) % 2]
    for su in S['supers']:                               # 1093 : le bandeau de chaque super tir
        su['bandeau'] = f"SUPER SÉRIE {su['serie']}-0"
        su['nom'] = noms[su['qui']].upper()
    styles_esquives_1094(S)                              # 1094 : le geste de chaque esquive, l'étiquette
    S['reculs'] = reculs_1094(S)                         # 1094 : le recul et les chutes des coups reçus
    S['impacts'] = impacts_1095(S)                       # 1095 : classe, son et hit-stop de chaque coup
    S['neutre'], S['tourne'] = neutre_1096(S)            # 1096 : le jeu neutre (prendre ses distances, tournoyer)
    S['textes'] = textes(S)
    S['brouillon'] = list(brouillon_x(S))
    # 1086 : étiquettes en file d'attente, sous-titres du jeu par jeu, miniature (le plus gros coup)
    S['etiquettes'] = etiquettes(S)
    S['sous_titres'] = sous_titres(S)
    S['couverture'] = couverture(S)
    garde_fou(list(S['textes'].values()) + S['brouillon'] + [acc] + [s['texte'] for s in S['sous_titres']]
              + [e['gros'] + ' ' + e['sous'] for e in S['etiquettes']] + [su['bandeau'] + ' ' + su['nom'] for su in S['supers']]
              + [e['etiquette'] for e in S['esquives']])
    return S


# 1092 (19/12/2026, Lucas : « Fais tout pour améliorer les choses. ») : trois thèmes d'arène selon la compétition (sans
# logo), plus une variation déterministe par match (la graine) ; lus par la scène gl seulement (2D et 3D canvas : rien).
THEMES_ARENE_1092 = {'N': 'nba', 'E': 'euroleague', 'U': 'eurocup'}


def arene_1092(S):
    """1092 : {theme : nba | euroleague | eurocup, graine} — la compétition du match, et la graine du match (variation)."""
    return {'theme': THEMES_ARENE_1092.get(S.get('comp'), 'euroleague'), 'graine': graine(f"{S['id']}|arene") % 100000}


def couverture(S):
    """1086 : la miniature (cover) montre l'instant juste après l'impact du coup du ralenti, sinon du dernier 3 points ou
    dunk, sinon du dernier panier : {i, T} (T : temps de la scène).
    1092 : d'abord le PANIER DÉCISIF (gelé ou non, coup_decisif), sinon ce plus gros coup."""
    att = S['attaques']
    if not att:
        return None
    dec = coup_decisif(att, S.get('gagnant'))
    if dec is not None:
        return {'i': dec, 'T': round(att[dec]['t'] + 0.035, 3), 'decisif': True}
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
         # 1092 : la miniature — le score du duel (gagnant d'abord) et l'accroche courte
         'cover_score': (f"{S['points'][g]} – {S['points'][1 - g]}" if g is not None else f"{S['points'][0]} – {S['points'][1]}"),
         'cover_accroche': 'QUI A GAGNÉ LE DUEL ?',
         'ralenti': 'RALENTI',
         'super_tir': 'BOULE DE FEU',                               # 1093 (1094 : la boule de feu)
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
    for su in S.get('supers') or []:                     # 1093 : la salle se lève pendant la charge, explose à l'impact
        u = np.clip((t - su['t0']) / max(0.05, su['t'] - su['t0']), 0, 1)
        dans = (t >= su['t0']) & (t < su['t'])
        e[dans] += 0.9 * u[dans] ** 1.5
        dt = t - su['t']
        m = dt >= 0
        e[m] += 0.8 * np.exp(-dt[m] / 1.3)
    e[t >= impact_ko_1097(S)] += 1.0                     # 1097 : au coup final (avant : S['ko'] + 0,35)
    return np.minimum(1.0, e)


# ------------------------------------------------------------------------------------------------- 1088 : la bande-son
# 1088 (19/12/2026, Lucas : « Il faudrait voir pour améliorer la musique et un peu les bruitages. ») — LA BANDE-SON,
# REFAITE, toujours 100 % synthétisée ici (numpy seul : aucun fichier, aucun échantillon, aucune mélodie ni jingle
# existants) et toujours calée sur le montage (mêmes instants : coups, rounds, ralenti, gel, K.O., fin ; la version
# courte est remixée sur son propre montage : basket/video_duel_court.son_court).
#   STYLE : un morceau ORIGINAL de TRAP SPORTIVE ÉPIQUE à 145 BPM, en demi-tempo (caisse claire sur le 3e temps). Pourquoi :
#     le hip-hop est la musique des salles de basket ; le demi-tempo laisse de la place aux coups et à la foule ;
#     la basse 808 glissée donne le poids des impacts ; les charlestons en doubles croches, roulements et triolets
#     donnent la vitesse d'un montage nerveux ; les cuivres synthétiques et la cloche donnent le côté « combat épique ».
#     Sol mineur, progression i–VI–III–VII (Sol m, Mi♭, Si♭, Fa) ; au gros drop du K.O. : i–VI–VII–V (Ré majeur,
#     sensible Fa♯) ; motif de 4 mesures (appel, appel varié, appel transposé, réponse), répété et varié.
#   STRUCTURE (sections_son) : accroche (impact + drop immédiat, puis montée vers le ROUND 1) ; un couplet par round,
#     l'énergie monte d'un round à l'autre (couches ajoutées : R1 batterie + 808 + nappe filtrée ; R2 + motif pluck ;
#     R3 + cuivres et roulements ; R4 + cloche, charleston ouvert, crash, filtre grand ouvert) ; entre deux rounds :
#     chute (« downlifter », plongée de la 808) puis crash inversé ; montée (roulement, bruit et note qui montent, filtre
#     qui s'ouvre) à la fin du 3e quart vers le dernier quart (boom) ; gel : arrêt de bande puis montée vers la reprise
#     (boom) ; ralenti : break (filtre fermé, sub seul ; le cœur bat dans les effets) ; montée avant la sirène finale,
#     silence tendu (la réverbe sonne encore), GROS DROP au K.O. ; fiche plus calme ; fin : accord, queue de réverbe.
#     Chaque section repart sur un temps fort (grille de 145 BPM ancrée à l'instant du montage) ; les raccords hors
#     grille sont masqués par crash / impact / montée.
#   BRUITAGES (effets_son) : coups en couches (transitoire claquante + corps grave + queue), différents par type et
#     variante, hauteur et timbre légèrement variés à chaque coup (graine du match) ; 3 points : charge qui monte,
#     projectile qui traverse l'image (effet Doppler, panoramique), explosion et débris ; dunk : choc lourd, vibration
#     du cercle, panneau qui tremble ; contre : « smack » sec puis le ballon rejeté ; lancer franc : étincelle ;
#     basket : crissements de baskets, dribbles (calés sur le tempo), « swish » du filet, buzzer de fin de quart (onde
#     carrée filtrée), sifflet au début de chaque round ; gel, ralenti (cœur), K.O. (chute, confettis), fiche, fin.
#   FOULE (foule_son) : nappe multi-bandes + murmures modulés (suit l'excitation de la salle, la même règle que les
#     images), clameurs sur les gros coups, « OHHH » montants sur les séries et les contres, applaudissements
#     (impulsions déterministes), explosion de joie au K.O. ; stéréo large ; le coup est placé du côté du joueur touché.
#   MIXAGE (mixer_son) : trois bus (musique, effets, foule) mis chacun à leur sonie, compression légère, coupe du bas sur
#     la foule, la musique (et un peu la foule) s'efface sous les gros impacts (ducking), limiteur à crête vraie (×4) ;
#     −15 LUFS intégrés, crête ≤ −2,3 dBFS (vraie crête ≤ −1 dB après l'AAC, mesurée avec ffmpeg ebur128).
BPM_1088 = 145
GAMME_1088 = (0, 2, 3, 5, 7, 8, 10)                 # sol mineur naturel, degré 0 = sol 4 (MIDI 67)
ACCORDS_1088 = {'Gm': (31, (55, 58, 62, 67)), 'Eb': (27, (55, 58, 63, 67)), 'Bb': (34, (53, 58, 62, 65)),
                'F': (29, (53, 57, 60, 65)), 'D': (38, (54, 57, 62, 66))}          # (fondamentale 808, voix de la nappe)
PROGRESSIONS_1088 = {'base': ('Gm', 'Eb', 'Bb', 'F'), 'epique': ('Gm', 'Eb', 'F', 'D')}
# le motif (ORIGINAL) : (pas de double croche, degré de la gamme, durée en pas)
MOTIF_A_1088 = ((0, 4, 2), (2, 4, 1), (3, 2, 1), (4, 4, 2), (6, 5, 2), (8, 4, 1), (9, 2, 1), (10, 0, 2), (12, 1, 1), (13, 2, 3))
MOTIF_A2_1088 = ((0, 4, 2), (2, 4, 1), (3, 2, 1), (4, 4, 2), (6, 5, 2), (8, 4, 1), (9, 2, 1), (10, 0, 2), (12, 4, 1), (13, 5, 3))
MOTIF_B_1088 = ((0, 4, 2), (2, 4, 1), (3, 2, 1), (4, 4, 2), (6, 7, 2), (8, 6, 2), (10, 4, 2), (12, 3, 1), (13, 2, 1), (14, 1, 2))
MOTIF_B2_1088 = ((0, 4, 2), (2, 4, 1), (3, 2, 1), (4, 4, 2), (6, 7, 2), (8, 6, 2), (10, 4, 2), (12, 6, 1), (13, 7, 3))
KICKS_1088 = ((0, 10), (0, 3, 10), (0, 10, 13), (0, 3, 7, 10))
BASSES_1088 = {'simple': ((0, 10, 0, False), (10, 6, 0, False)),
               'a': ((0, 6, 0, False), (6, 4, 0, False), (10, 4, 0, False), (14, 2, 12, True)),
               'b': ((0, 3, 0, False), (3, 5, 0, False), (10, 3, 0, False), (13, 3, 7, True)),
               'c': ((0, 7, 0, False), (7, 3, 12, True), (10, 6, 0, True))}
NIVEAUX_BUS_1088 = {'musique': -16.5, 'effets': -17.5, 'foule': -24.0}   # sonie de chaque bus avant le mélange (LUFS)
FONDU_1088 = 0.008                                   # fondu des coupures (s)
# 1093 (19/12/2026, Lucas, après écoute : « Le son des sifflets n'est pas bon. Il faut mettre autre chose. ») — PLUS AUCUN
# SON TONAL AIGU. Le sifflet de l'arbitre et les sifflets de la foule étaient déjà coupés (19/12/2026) ; ce qu'on entend
# comme des « sifflets », ce sont les sons TONALS AIGUS qui restaient. Mesuré objectivement sur la démo NBA (chaque son
# posé sur une piste analysé SEUL, puis la bande-son entière : composantes_tonales_1093) — avant 1093, une composante
# tonale soutenue au-dessus de 1,5 kHz (> 60 ms) venait de : le crissement de baskets (sinusoïde 1,8–3,2 kHz et ses
# harmoniques, sur chaque déplacement et chaque pivot : LE sifflet), la charge du 3 points (FM qui monte), la note à
# 1 568 Hz de la « suspension », l'étincelle du lancer franc (FM 1,8–2,4 kHz), la frappe du bandeau de round (FM
# indice 5), l'anneau du gel (2 217 / 3 326 Hz pendant 0,8 s), les cloches FM de la fin, les partiels aigus du cercle
# (dunk, K.O.) ; dans la musique : le motif pluck (harmoniques jusqu'à 9 kHz), la cloche (FM de rapport 3,5, une octave
# au-dessus), les cuivres (harmoniques de l'attaque), la nappe (filtre ouvert jusqu'à 9 kHz), les montées (scies), le
# charleston et le crash (métal 808 : six carrés aux partiels tenus). Ce qui reste au-dessus de 1,5 kHz : du BRUIT (swish,
# souffles, foule, charleston, frottements) et des chocs brefs. Seule exception : le BUZZER de fin de quart (grave :
# deux carrés à 247 et 370 Hz, ses harmoniques sont celles d'une sirène de salle).
PLAFOND_TONAL_1093 = 1450.0                          # les partiels tenus restent sous 1,5 kHz (marge de 50 Hz)
TAU_AIGU_1093 = 0.012                                # au-dessus : un choc bref (−20 dB en 28 ms), jamais une note
TONAL_1093 = {'f_min': 1500.0, 'f_max': 12000.0, 'duree_max': 0.060, 'n': 2048, 'pas': 256, 'saillie_db': 10.0,
              'relatif_db': 30.0, 'absolu_db': -65.0, 'demi_voisinage': 12}


# 1095 (20/12/2026, Lucas : « Il faut changer la musique […] » ; il déteste les sons qui « sifflent ») — le détecteur
# reconnaît maintenant les TIMBRES RICHES (riches=True, pour la musique et le mélange) : un pic aigu qui appartient à
# une SÉRIE HARMONIQUE de fondamentale grave (60 Hz à 1,5 kHz) n'est pas un sifflet. Pour une fondamentale f0 = f / k
# (k = 2 … 20), la série est reconnue si au moins 3 autres harmoniques j·f0 (j = 1 … k + 2) sont des pics dans la même
# image (saillants de 6 dB, à moins de 25 dB du pic), dont un VOISIN (|j − k| ≤ 2), et si le pic ne dépasse pas de plus
# de 8 dB les harmoniques de sa moitié haute (j ≥ k/2) : une guitare saturée, un orgue à tirettes, des cuivres ou des
# scies passent ; une sinusoïde pure (aucun voisin harmonique) est toujours vue, y compris posée sur la musique (elle
# dépasse de loin la série qu'elle pourrait croiser). Par défaut (riches=False), le détecteur est STRICT, comme en 1093 :
# c'est ainsi qu'on contrôle le bus des EFFETS, qui reste sans aucune composante tonale aiguë.
HARMONIQUES_1095 = {'k_max': 20, 'f0_min': 60.0, 'f0_max': 1500.0, 'saillie_db': 6.0, 'ecart_db': 25.0, 'depasse_db': 8.0, 'min_autres': 3}


def composantes_tonales_1093(x, sr=48000, exclure=(), riches=False, **reglages):
    """1093 : les composantes TONALES AIGUËS SOUTENUES d'un son (mono ou stéréo, mélangé en mono) → [{t0, t1, duree, f,
    niveau_db, saillie_db}]. Spectre court terme (Hann 2 048, pas de 256, 48 kHz : 23 Hz, 5,3 ms) ; dans 1,5–12 kHz, un pic
    est TONAL s'il dépasse de 10 dB au moins la médiane de son voisinage (± 12 cases, ± 280 Hz : un bruit, un crash, un
    swish n'y arrivent pas ; une sinusoïde, ses harmoniques, une FM, si) et s'il est AUDIBLE (à moins de 30 dB du plus
    fort de l'image entre 300 Hz et 16 kHz, et au-dessus de −65 dBFS : 50 dB sous le programme à −15 LUFS, plus bas
    c'est inaudible — les sons d'avant 1093 étaient tous au-dessus de −53 dBFS dans le mélange) ; les pics sont suivis d'une image à l'autre (± 2
    cases ou 3 %, une image manquante tolérée : les glissandos et le vibrato restent une seule composante) ; une composante
    est retenue si elle dure plus de 60 ms (nombre d'images × pas, étalonné sur des sinusoïdes de 40 à 100 ms).
    exclure : des fenêtres (t0, t1) ignorées (le buzzer de fin de quart)."""
    import numpy as np
    p = dict(TONAL_1093, **reglages)
    x = np.asarray(x, np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    n, pas, hv = int(p['n']), int(p['pas']), int(p['demi_voisinage'])
    if len(x) < n:
        return []
    w = np.hanning(n)
    nf = 1 + (len(x) - n) // pas
    f = np.fft.rfftfreq(n, 1.0 / sr)
    b0, b1 = int(np.searchsorted(f, p['f_min'])), int(np.searchsorted(f, p['f_max']))
    r0, r1 = int(np.searchsorted(f, 300.0)), int(np.searchsorted(f, 16000.0))
    tc = (np.arange(nf) * pas + n / 2) / sr
    ok = np.ones(nf, bool)
    for a, b in exclure:
        ok &= ~((tc >= a) & (tc < b))
    par_image = {}
    for c0 in range(0, nf, 400):
        c1 = min(nf, c0 + 400)
        idx = (np.arange(c0, c1) * pas)[:, None] + np.arange(n)[None, :]
        D = 20 * np.log10(np.abs(np.fft.rfft(x[idx] * w, axis=1)) * 2 / w.sum() + 1e-12)
        ref = D[:, r0:r1].max(axis=1)
        med = np.median(np.lib.stride_tricks.sliding_window_view(D[:, b0 - hv:b1 + hv], 2 * hv + 1, axis=1), axis=2)
        B = D[:, b0:b1]
        m = ((B >= D[:, b0 - 1:b1 - 1]) & (B >= D[:, b0 + 1:b1 + 1]) & (B - med >= p['saillie_db'])
             & (B >= ref[:, None] - p['relatif_db']) & (B >= p['absolu_db']) & ok[c0:c1, None])
        if riches and m.any():                           # 1095 : les pics qui appartiennent à une série harmonique grave
            m &= ~_harmoniques_1095(D, f, m, b0, hv)
        for a, b in zip(*np.nonzero(m)):
            par_image.setdefault(c0 + int(a), []).append((b0 + int(b), float(B[a, b]), float(B[a, b] - med[a, b])))
    pistes, actives = [], []
    for fr in sorted(par_image):
        libres, suite = list(actives), []
        for bi, lv, sl in par_image[fr]:
            prox = [tr for tr in libres if fr - tr['der'] <= 2 and abs(bi - tr['bins'][-1]) <= max(2, 0.03 * bi)]
            if prox:
                tr = min(prox, key=lambda z: abs(bi - z['bins'][-1]))
                libres.remove(tr)
                tr['der'] = fr
                tr['bins'].append(bi)
                tr['lv'], tr['sl'] = max(tr['lv'], lv), max(tr['sl'], sl)
            else:
                tr = {'deb': fr, 'der': fr, 'bins': [bi], 'lv': lv, 'sl': sl}
            suite.append(tr)
        for tr in libres:
            (suite if fr - tr['der'] <= 2 else pistes).append(tr)
        actives = suite
    out = []
    for tr in pistes + actives:
        duree = (tr['der'] - tr['deb'] + 1) * pas / sr
        if duree > p['duree_max']:
            out.append({'t0': round((tr['deb'] * pas + n / 2) / sr, 3), 't1': round((tr['der'] * pas + n / 2) / sr, 3),
                        'duree': round(duree, 3), 'f': round(float(np.median(f[tr['bins']])), 1),
                        'niveau_db': round(tr['lv'], 1), 'saillie_db': round(tr['sl'], 1)})
    return sorted(out, key=lambda d: (d['t0'], d['f']))


def _harmoniques_1095(D, f, m, b0, hv):
    """1095 : parmi les pics candidats m (images × cases à partir de b0), ceux qui appartiennent à une série harmonique
    de fondamentale grave (règle avant HARMONIQUES_1095) → masque de même forme."""
    import numpy as np
    H = HARMONIQUES_1095
    df = f[1] - f[0]
    nb = D.shape[1]
    lo = max(2, int(H['f0_min'] / df) - 1)
    hi = nb - 2
    Dp = np.pad(D[:, lo:hi], ((0, 0), (hv, hv)), mode='edge')
    medw = np.median(np.lib.stride_tricks.sliding_window_view(Dp, 2 * hv + 1, axis=1), axis=2)
    pic = np.zeros_like(D, dtype=bool)
    C = D[:, lo:hi]
    pic[:, lo:hi] = (C >= D[:, lo - 1:hi - 1]) & (C >= D[:, lo + 1:hi + 1]) & (C - medw >= H['saillie_db'])
    A, Bc = np.nonzero(m)
    Bb = Bc + b0
    L = D[A, Bb]
    harm = np.zeros(len(A), dtype=bool)
    for k in range(2, H['k_max'] + 1):
        f0 = Bb / k
        valide = (f0 * df >= H['f0_min']) & (f0 * df < H['f0_max']) & ~harm
        if not valide.any():
            continue
        cnt = np.zeros(len(A), dtype=int)
        voisin = np.zeros(len(A), dtype=bool)
        haut = np.full(len(A), -1e9)
        for j in range(1, k + 3):
            if j == k:
                continue
            pos = j * f0
            tol = np.maximum(1, np.round(0.012 * pos)).astype(int)
            c0 = np.round(pos).astype(int)
            pres = np.zeros(len(A), dtype=bool)
            niv = np.full(len(A), -1e9)
            for dlt in range(-2, 3):
                c = np.clip(c0 + dlt, 0, nb - 1)
                ok = (np.abs(dlt) <= tol) & pic[A, c] & (D[A, c] >= L - H['ecart_db']) & (c0 + dlt < hi)
                pres |= ok
                niv = np.where(ok, np.maximum(niv, D[A, c]), niv)
            cnt += pres
            if abs(j - k) <= 2:
                voisin |= pres
            if j >= k / 2:
                haut = np.maximum(haut, niv)
        harm |= valide & (cnt >= H['min_autres']) & voisin & (L - haut <= H['depasse_db'])
    out = np.zeros_like(m)
    out[A[harm], Bc[harm]] = True
    return out


def fenetres_buzzer_1093(S, marge=0.06, queue=0.45):
    """1093 : les fenêtres du buzzer de fin de quart dans la bande-son complète (la seule exception tonale permise), sa
    queue de réverbération comprise (queue s après la fin du buzzer). 1094 : la corne de salle (duree_corne_1094) —
    elle n'a plus rien de tonal au-dessus de 1,5 kHz : l'exception n'est plus nécessaire (fenêtres gardées pour les tests)."""
    R = S['rounds']
    return [(r['t_fin'] - marge, r['t_fin'] + duree_corne_1094(r['q'], len(R)) + queue) for r in R]


def _hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _s_long(n):
    """Une longueur de FFT rapide ≥ n (puissance de 2)."""
    return 1 << max(1, int(n - 1).bit_length())


def _s_filtre(x, sr, lo=None, hi=None, ordre=2):
    """Filtre de Butterworth à phase nulle (domaine fréquentiel) : passe-haut lo, passe-bas hi (Hz) ; (n,) ou (n, c)."""
    import numpy as np
    x = np.asarray(x, np.float64)
    n = len(x)
    if n == 0:
        return x.copy()
    N = _s_long(n + 2048)
    f = np.fft.rfftfreq(N, 1.0 / sr)
    h = np.ones_like(f)
    if lo:
        h /= np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * ordre))
    if hi:
        h /= np.sqrt(1 + (f / hi) ** (2 * ordre))
    X = np.fft.rfft(x, N, axis=0)
    X *= h[:, None] if x.ndim == 2 else h
    return np.fft.irfft(X, N, axis=0)[:n]


def _s_conv(x, h):
    """Convolution par FFT, longueur de x conservée ; x (n,) ou (n, c), h (m,) ou (m, c)."""
    import numpy as np
    x, h = np.asarray(x, np.float64), np.asarray(h, np.float64)
    n = len(x)
    N = _s_long(n + len(h))
    X, H = np.fft.rfft(x, N, axis=0), np.fft.rfft(h, N, axis=0)
    if X.ndim == 2 and H.ndim == 1:
        H = H[:, None]
    elif X.ndim == 1 and H.ndim == 2:
        X = X[:, None]
    return np.fft.irfft(X * H, N, axis=0)[:n]


def _s_stereo(x, pan=0.0):
    """Mono → stéréo à puissance constante (pan −1 gauche … +1 droite, nombre ou tableau) ; stéréo : balance."""
    import numpy as np
    x = np.asarray(x, np.float64)
    if x.ndim == 2:
        if np.isscalar(pan) and pan:
            th = (max(-1.0, min(1.0, pan)) + 1) * np.pi / 4
            return x * (np.sqrt(2) * np.array([np.cos(th), np.sin(th)]))
        return x
    th = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(th), x * np.sin(th)], axis=1) * np.sqrt(2)


class _Piste:
    """Une piste stéréo où l'on pose des sons (instant en secondes, gain, panoramique)."""

    def __init__(self, n, sr=48000):
        import numpy as np
        self.n, self.sr = n, sr
        self.x = np.zeros((n, 2))

    def poser(self, t, s, gain=1.0, pan=0.0):
        i = int(round(t * self.sr))
        if i >= self.n or not gain or s is None or not len(s):
            return
        s = _s_stereo(s, pan)
        if i < 0:
            s, i = s[-i:], 0
        k = min(len(s), self.n - i)
        if k > 0:
            self.x[i:i + k] += s[:k] * gain


def _s_moy(v, w):
    """Moyenne glissante centrée sur w échantillons (bords prolongés)."""
    import numpy as np
    v = np.asarray(v, np.float64)
    w = max(1, int(w))
    if w == 1 or not len(v):
        return v.copy()
    p = np.concatenate([np.full(w // 2, v[0]), v, np.full(w - w // 2, v[-1])])
    c = np.concatenate([[0.0], np.cumsum(p)])
    return (c[w:w + len(v)] - c[:len(v)]) / w


def _s_retard(v, k):
    """v retardé de k échantillons (le début prolongé)."""
    import numpy as np
    k = int(k)
    if k <= 0 or k >= len(v):
        return v
    return np.concatenate([np.full(k, v[0]), v[:-k]])


def _s_courbe(points, n, sr, defaut, log=False, lisse=0.02):
    """Une courbe (n,) par segments linéaires entre les points (t, valeur) ; log : interpolée en log ; lissée."""
    import numpy as np
    if not points:
        return np.full(n, float(defaut))
    P = sorted(points, key=lambda p: p[0])
    t = np.array([p[0] for p in P], np.float64)
    t = t + np.arange(len(t)) * 1e-9                  # strictement croissant
    v = np.array([p[1] for p in P], np.float64)
    if log:
        v = np.log(np.maximum(v, 1e-6))
    y = np.interp(np.arange(n) / sr, t, v)
    if lisse:
        y = _s_moy(y, lisse * sr)
    return np.exp(y) if log else y


def _s_bruit_lent(rng, n, sr, freq):
    """Un bruit lent (variations à ~freq Hz), centré, écart-type ≈ 1."""
    import numpy as np
    k = max(4, int(n / sr * freq) + 4)
    pts = rng.standard_normal(k)
    y = np.interp(np.arange(n) / sr * freq, np.arange(k), pts)
    return _s_moy(y, sr / freq / 2) * 1.4


def _s_filtre_var(x, fc, sr, genre='pb', ordre=2, reso=0.0, larg=1.0, nfft=2048, pas=512, reponse=None):
    """Filtre qui varie dans le temps (TFCT, fenêtres de Hann en racine, recouvrement 75 %) : passe-bas 'pb' (résonance
    reso), passe-haut 'ph', passe-bande 'bande' (gaussien, larg octaves) ; fc : fréquence par échantillon ; reponse(f,
    i) → (trames, bins) remplace le gabarit (i : indices des échantillons au centre des trames)."""
    import numpy as np
    x = np.asarray(x, np.float64)
    mono = x.ndim == 1
    X = x[:, None] if mono else x
    n, c = X.shape
    if n == 0:
        return x.copy()
    fc = np.broadcast_to(np.asarray(fc, np.float64), (n,))
    w = np.sqrt(0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nfft) / nfft))
    P = np.concatenate([np.zeros((nfft, c)), X, np.zeros((nfft + pas, c))])
    nb = (len(P) - nfft) // pas + 1
    deb = np.arange(nb) * pas
    centres = np.clip(deb + nfft // 2 - nfft, 0, n - 1)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    lf = np.log2(np.maximum(f, 1.0))
    out = np.zeros_like(P)
    for b0 in range(0, nb, 128):
        d = deb[b0:b0 + 128]
        fr = P[d[:, None] + np.arange(nfft)[None, :]] * w[None, :, None]
        F = np.fft.rfft(fr, axis=1)
        if reponse is not None:
            H = reponse(f, centres[b0:b0 + 128])
        else:
            q = np.maximum(fc[centres[b0:b0 + 128]], 1.0)[:, None]
            if genre == 'pb':
                H = 1 / np.sqrt(1 + (f[None, :] / q) ** (2 * ordre))
                if reso:
                    H = H * (1 + reso * np.exp(-((lf[None, :] - np.log2(q)) ** 2) / (2 * 0.15 ** 2)))
            elif genre == 'ph':
                H = 1 / np.sqrt(1 + (q / np.maximum(f[None, :], 1.0)) ** (2 * ordre))
            else:
                H = np.exp(-((lf[None, :] - np.log2(q)) ** 2) / (2 * (larg / 2) ** 2))
        y = np.fft.irfft(F * H[:, :, None], nfft, axis=1) * w[None, :, None]
        for j, s0 in enumerate(d):
            out[s0:s0 + nfft] += y[j]
    out = out[nfft:nfft + n] / 2.0
    return out[:, 0] if mono else out


def _s_scie(f, sr, phase0=0.0):
    """Dent de scie à bande limitée (PolyBLEP), fréquence par échantillon."""
    import numpy as np
    dt = np.asarray(f, np.float64) / sr
    ph = (phase0 + np.cumsum(dt)) % 1.0
    y = 2 * ph - 1
    m = ph < dt
    t = ph[m] / dt[m]
    y[m] -= t + t - t * t - 1
    m = ph > 1 - dt
    t = (ph[m] - 1) / dt[m]
    y[m] -= t * t + t + t + 1
    return y


def _s_ir(d, sr, rng, sombre=0.4, predelai=0.014):
    """Réponse impulsionnelle stéréo synthétique (salle) : bruit qui décroît plus vite dans les aigus, réflexions."""
    import numpy as np
    k = int(d * sr)
    t = np.arange(k) / sr
    out = np.zeros((k, 2))
    for c in (0, 1):
        b = rng.standard_normal(k)
        bas, med, aigu = _s_filtre(b, sr, hi=600), _s_filtre(b, sr, lo=600, hi=4500), _s_filtre(b, sr, lo=4500)
        out[:, c] = (bas * 10 ** (-3 * t / d) + med * 10 ** (-3 * t / (0.8 * d))
                     + aigu * 10 ** (-3 * t / (0.4 * d)) * (1 - 0.5 * sombre))
    out *= np.minimum(1, t / 0.006)[:, None]
    i = int(predelai * sr)
    out = np.concatenate([np.zeros((i, 2)), out])[:k]
    for j in range(6):                                   # premières réflexions
        p = int(rng.uniform(0.005, 0.045) * sr)
        out[p, j % 2] += rng.uniform(0.25, 0.6) * (1 if j % 3 else -1) * np.sqrt(np.mean(out ** 2) * sr * 0.002)
    return out / np.sqrt((out ** 2).sum() / 2)


def _s_pingpong(x, d, fb, sr, n_echos=6):
    """Écho ping-pong (gauche, droite, …), échos assombris."""
    import numpy as np
    m = _s_filtre(x.mean(axis=1) if x.ndim == 2 else x, sr, lo=300, hi=5000)
    out = np.zeros((len(m), 2))
    k = int(d * sr)
    for j in range(1, n_echos + 1):
        s = j * k
        if s >= len(m):
            break
        out[s:, j % 2] += m[:-s] * fb ** j
    return out


def _s_pompe(temps, n, sr, prof, relache):
    """Le gain du sidechain : creusé de prof à chaque grosse caisse, remonte en ~relache s."""
    import numpy as np
    g = np.ones(n)
    att = 0.004
    k = int((relache * 5 + att) * sr)
    u = np.arange(k) / sr
    forme = 1 - prof * np.minimum(1, u / att) * np.exp(-np.maximum(0, u - att) / relache)
    for t in temps:
        i = int(t * sr) - int(att * sr)
        a, b = max(0, i), min(n, i + k)
        if b > a:
            g[a:b] = np.minimum(g[a:b], forme[a - i:b - i])
    return g


def _s_comp(x, sr, seuil_db, ratio, attaque=0.005, relache=0.15, cle=None, genou=6.0):
    """Compresseur (vectorisé) : niveau RMS sur 8 ms de la clé, genou doux, attaque rapide, maintien puis relâche."""
    import numpy as np
    c = x if cle is None else cle
    p = (c ** 2).mean(axis=1) if c.ndim == 2 else c ** 2
    lv = 10 * np.log10(np.maximum(_s_moy(p, int(0.008 * sr)), 1e-12))
    o = lv - seuil_db
    gr = np.where(o <= -genou / 2, 0.0, np.where(o >= genou / 2, o, (o + genou / 2) ** 2 / (2 * genou))) * (1 - 1 / ratio)
    w = max(1, int(relache * sr / 4))
    h = _s_retard(-min_glissant(-gr, w), w)              # maintien (fenêtre [i − 2w, i])
    gr = np.maximum(_s_moy(h, attaque * sr), _s_retard(_s_moy(h, relache * sr), relache * sr / 2))
    g = 10 ** (-gr / 20)
    return x * (g[:, None] if x.ndim == 2 else g)


def _s_crete_vraie(x):
    """L'enveloppe de crête vraie (suréchantillonnage ×4 par sinus cardinal fenêtré), max des canaux."""
    import numpy as np
    a = np.abs(x).max(axis=1)
    k = np.arange(-8, 8)
    for p in (0.25, 0.5, 0.75):
        h = np.sinc(k + p) * (0.5 + 0.5 * np.cos(np.pi * (k + p) / 8.5))
        h /= h.sum()
        for c in range(x.shape[1]):
            a = np.maximum(a, np.abs(np.convolve(x[:, c], h, 'same')))
    return a


def _s_limiteur(x, plafond, sr):
    """Limiteur à anticipation sur la crête vraie : gain = min glissant (±4 ms) du gain nécessaire, maintenu 40 ms,
    lissé (jamais au-dessus du gain nécessaire), puis écrêtage de sûreté."""
    import numpy as np
    besoin = np.minimum(1.0, plafond / np.maximum(_s_crete_vraie(x), 1e-12))
    w = max(2, int(0.004 * sr))
    g1 = min_glissant(besoin, w)
    r = int(0.02 * sr)
    g2 = _s_retard(min_glissant(g1, r), r)
    g = np.minimum(_s_moy(g2, w), g1)
    return np.clip(x * g[:, None], -plafond, plafond)


_PONDERATION_1088 = {}


def _s_lufs(x, sr=48000):
    """La sonie intégrée (BS.1770, comme lufs) en plus rapide : FFT de longueur 2^k (zéros en plus, sans effet sur les
    blocs mesurés), pondération K gardée en cache."""
    import numpy as np
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = x[:, None]
    n = len(x)
    blk, pas = int(0.4 * sr), int(0.1 * sr)
    if n < blk:
        return -70.0
    N = _s_long(n + 4096)
    if (N, sr) not in _PONDERATION_1088:
        _PONDERATION_1088.clear()
        _PONDERATION_1088[(N, sr)] = _ponderation_k(N, sr)[:, None]
    y = np.fft.irfft(np.fft.rfft(x, N, axis=0) * _PONDERATION_1088[(N, sr)], N, axis=0)[:n]
    c = np.concatenate([np.zeros((1, y.shape[1])), np.cumsum(y * y, axis=0)])
    d = np.arange(0, n - blk + 1, pas)
    zs = ((c[d + blk] - c[d]) / blk).sum(axis=1)
    lb = -0.691 + 10 * np.log10(np.maximum(zs, 1e-15))
    g1 = zs[lb > -70]
    if not len(g1):
        return -70.0
    rel = -0.691 + 10 * np.log10(g1.mean()) - 10
    return float(-0.691 + 10 * np.log10(zs[(lb > -70) & (lb > rel)].mean()))


def _s_master(x, sr):
    """→ (signal float32, sonie) : vers LUFS_CIBLE, crête vraie ≤ CRETE_DB − 0,3 dB (quatre passes au plus)."""
    import numpy as np
    plafond = 10 ** ((CRETE_DB - 0.3) / 20)
    x = np.asarray(x, np.float64)
    l = _s_lufs(x, sr)
    for _ in range(4):
        if l <= -69:
            break
        x = _s_limiteur(x * 10 ** ((LUFS_CIBLE - l) / 20), plafond, sr)
        l = _s_lufs(x, sr)
        if abs(l - LUFS_CIBLE) < 0.15:
            break
    return x.astype(np.float32), l


def _s_arret_bande(x, i0, k):
    """Arrêt de bande (le disque ralentit jusqu'à l'arrêt) sur k échantillons à partir de i0 (sur place)."""
    import numpy as np
    n = len(x)
    if i0 >= n or k < 16:
        return
    k = min(k, n - i0)
    u = np.arange(k) / k
    pos = np.cumsum((1 - u) ** 2)
    src = x[i0:i0 + int(pos[-1]) + 2].copy()
    j = np.arange(len(src))
    env = np.minimum(1, (1 - u) * 3)
    for c in range(x.shape[1]):
        x[i0:i0 + k, c] = np.interp(pos, j, src[:, c]) * env


# ---- les sons élémentaires (mono sauf mention ; rng : générateur déterministe)
def _f_t(sr, d):
    import numpy as np
    return np.arange(max(1, int(d * sr))) / sr


def _f_mix(*paires):
    """Somme de sons de longueurs différentes : _f_mix(son, gain, son, gain, …)."""
    import numpy as np
    L = max(len(s) for s in paires[0::2])
    out = np.zeros(L)
    for s, g in zip(paires[0::2], paires[1::2]):
        out[:len(s)] += s * g
    return out


def _f_norm(x, crete=1.0):
    import numpy as np
    m = float(np.abs(x).max()) if len(x) else 0.0
    return x * (crete / m) if m > 0 else x


def _f_corps(sr, f0, f1, d, tau, drive=2.0, tf=0.03):
    """Le corps grave d'un choc : sinus qui plonge de f0 à f1, saturé."""
    import numpy as np
    t = _f_t(sr, d)
    f = f1 + (f0 - f1) * np.exp(-t / tf)
    x = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / tau) * np.minimum(1, t / 0.0008)
    return np.tanh(drive * x) / np.tanh(drive)


def _f_claque(rng, sr, lo, hi, tau, d=0.12):
    """Un claquement : bruit filtré (lo-hi Hz) qui s'éteint en tau."""
    import numpy as np
    t = _f_t(sr, d)
    return _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=lo, hi=hi)) * np.exp(-t / tau)


def _f_transitoire(rng, sr, lo=2500, tau=0.0022):
    return _f_claque(rng, sr, lo, None, tau, 0.025)


def _f_queue(rng, sr, d, tau, hi=1500):
    import numpy as np
    t = _f_t(sr, d)
    return _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=40, hi=hi)) * np.exp(-t / tau) * np.minimum(1, t / 0.004)


def _f_souffle(rng, sr, d, f0, f1, monte=True, larg=1.3):
    """Un souffle (« whoosh ») : bruit en bande étroite dont le centre glisse de f0 à f1."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    x = _s_filtre_var(rng.standard_normal(k), f0 * (f1 / f0) ** u, sr, 'bande', larg=larg, nfft=1024, pas=256)
    e = (np.sin(np.pi * np.minimum(1, u * 1.1) / 2) ** 2 * np.minimum(1, (1 - u) * 25)) if monte else np.sin(np.pi * u) ** 1.5
    return _f_norm(x * e)


def _f_fm(sr, f, d, ratio, indice, tau_i, tau, att=0.001):
    """Synthèse FM (cloches, métal) : porteuse f, modulante ratio·f, indice qui s'éteint en tau_i."""
    import numpy as np
    t = _f_t(sr, d)
    return (np.sin(2 * np.pi * f * t + indice * np.exp(-t / tau_i) * np.sin(2 * np.pi * ratio * f * t))
            * np.exp(-t / tau) * np.minimum(1, t / att))


# batterie
def _f_kick(rng, sr):
    import numpy as np
    t = _f_t(sr, 0.5)
    f = 46 + 120 * np.exp(-t / 0.04) + 900 * np.exp(-t / 0.004)
    corps = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / 0.26) * np.minimum(1, t / 0.0015)
    clic = _s_filtre(rng.standard_normal(len(t)), sr, lo=2500) * np.exp(-t / 0.0018) * 0.12
    x = np.tanh(1.8 * (corps + clic)) / np.tanh(1.8)
    return x * np.minimum(1, (len(t) - np.arange(len(t))) / (0.03 * sr))


def _f_caisse(rng, sr):
    """Caisse claire + clap épais (trois éclats puis la queue)."""
    import numpy as np
    t = _f_t(sr, 0.5)
    corps = (0.55 * np.sin(2 * np.pi * 185 * t) + 0.3 * np.sin(2 * np.pi * 287 * t + 1)) * np.exp(-t / 0.055)
    fils = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=1800, hi=10000)) * np.exp(-t / 0.13) * 0.55
    e = sum((t >= d0) * np.exp(-np.maximum(0, t - d0) / 0.006) * 0.8 for d0 in (0, 0.008, 0.017))
    e = e + (t >= 0.026) * np.exp(-np.maximum(0, t - 0.026) / 0.11)
    clap = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=900, hi=2800)) * e * 0.8
    x = (corps + fils + clap) * np.minimum(1, t / 0.0006)
    return np.tanh(1.5 * x) / np.tanh(1.5)


def _f_metal(rng, sr, d, tau, lo, hi, echelle=1.0):
    """Métal (charleston, crash) : 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») — du BRUIT seulement.
    Avant : six carrés inharmoniques (le métal 808) dont les partiels tenaient des notes aiguës (jusqu'à 1 s sur le
    crash : des « sifflets ») ; maintenant trois bandes de bruit larges et superposées (le grain du métal, sans hauteur)."""
    import numpy as np
    t = _f_t(sr, d)
    for _ in range(6):                                   # (les tirages de l'ancienne phase : la suite aléatoire ne bouge pas)
        rng.uniform(0, 6.28)
    k = len(t)
    c = min(hi * 0.8, max(lo * 1.25, 9000.0 * echelle))
    x = (_f_norm(_s_filtre(rng.standard_normal(k), sr, lo=lo, hi=hi)) * 0.6
         + _f_norm(_s_filtre(rng.standard_normal(k), sr, lo=lo)) * 0.5
         + _f_norm(_s_filtre(rng.standard_normal(k), sr, lo=c / 1.6, hi=c * 1.6, ordre=1)) * 0.35)
    return x * np.exp(-t / tau) * np.minimum(1, t / 0.0015)


def _f_crash(rng, sr, d=2.4):
    import numpy as np
    a = np.stack([_f_metal(rng, sr, d, d / 3.2, 3500, 15000, 1.47 + 0.03 * c) for c in (0, 1)], axis=1)
    return a * np.minimum(1, np.arange(len(a)) / (0.002 * sr))[:, None]


def _f_boom(rng, sr, d=1.6, f0=88):
    """L'impact grave des drops : sub qui plonge, saturé, et un coup sourd."""
    import numpy as np
    t = _f_t(sr, d)
    f = 34 + (f0 - 34) * np.exp(-t / 0.22)
    s = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / (d / 3.2)) * np.minimum(1, t / 0.002)
    sourd = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, hi=220)) * np.exp(-t / 0.07) * 0.6
    return np.tanh(2.2 * (s + sourd)) / np.tanh(2.2)


def _f_inverse(x, d, sr):
    """Les d dernières secondes d'un son, à l'envers (crash inversé), entrée progressive."""
    import numpy as np
    k = min(len(x), int(d * sr))
    y = x[:k][::-1].copy()
    u = np.linspace(0, 1, k)
    return y * (u ** 1.5 if y.ndim == 1 else (u ** 1.5)[:, None])


def _f_montee_bruit(rng, sr, d):
    """Montée de bruit (« riser ») stéréo : bande qui monte de 300 Hz à 9 kHz, de plus en plus fort."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    x = _s_filtre_var(rng.standard_normal((k, 2)), 300 * 30 ** u, sr, 'bande', larg=1.4, nfft=1024, pas=256)
    return x / (np.abs(x).max() + 1e-9) * (u ** 2 * np.minimum(1, (1 - u) * k / (0.012 * sr)))[:, None]


def _f_montee_ton(sr, d, f0):
    """Montée : 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») — plus de scies (leurs harmoniques
    tenaient des notes jusqu'à 4,5 kHz pendant toute la montée) : un SINUS PUR qui monte d'une octave (sous 1,5 kHz :
    f0 ≤ 400 Hz) et un BRUIT dont le filtre s'ouvre (300 Hz → 5 kHz, sans résonance : aucune hauteur), trémolo qui
    accélère. Déterministe (graine tirée de f0 et d)."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    f = min(f0, 700.0) * 2 ** (u ** 1.3)
    rng = np.random.default_rng([1093, int(f0 * 10) % (2 ** 31), k % (2 ** 31)])
    souffle = _s_filtre_var(rng.standard_normal(k), 300 * (5000 / 300) ** (u ** 1.2), sr, 'pb', ordre=2, nfft=1024, pas=256)
    trem = 0.7 + 0.3 * np.sin(2 * np.pi * np.cumsum(8 + 22 * u) / sr)
    x = (0.55 * np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.8 * _f_norm(souffle)) * trem
    x = x * u ** 1.5 * np.minimum(1, (1 - u) * k / (0.012 * sr))
    return _f_norm(x)


def _f_chute(rng, sr, d):
    """Chute (« downlifter ») : bruit dont la bande descend, sinus qui plonge."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    b = _f_norm(_s_filtre_var(rng.standard_normal(k), 8000 * (250 / 8000) ** u, sr, 'bande', larg=1.5, nfft=1024, pas=256))
    s = np.sin(2 * np.pi * np.cumsum(500 * (45 / 500) ** u) / sr)
    return (b * 0.7 + s * 0.5) * (1 - u) ** 1.5 * np.minimum(1, u * k / (0.004 * sr))


# instruments
def _f_pluck(sr, midi, d, brillance=1.0):
    """Pluck (motif) : synthèse additive, les harmoniques aiguës s'éteignent plus vite ; stéréo (±4 cents)."""
    import numpy as np
    f = _hz(midi)
    t = _f_t(sr, d)
    # 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») : les harmoniques s'arrêtent SOUS 1,5 kHz (avant :
    # jusqu'à 9 kHz, des notes aiguës tenues) ; la mélodie est jouée une octave plus bas (musique, fin)
    H = max(1, min(22, int(PLAFOND_TONAL_1093 / f)))
    out = np.zeros((len(t), 2))
    for c, r in ((0, 0.9977), (1, 1.0023)):
        for h in range(1, H + 1):
            out[:, c] += (np.sin(2 * np.pi * h * f * r * t * (1 + 0.0004 * h * h) + 0.7 * h)
                          * np.exp(-t * (3.0 + 1.9 * h / brillance)) / h ** 1.1)
    e = np.minimum(1, t / 0.002) * np.minimum(1, (len(t) - np.arange(len(t))) / (0.02 * sr))
    return out * e[:, None] / H ** 0.3


def _f_cloche(sr, midi, d=0.9):
    """La cloche : 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») — avant, une FM de rapport 3,5 une
    octave au-dessus de la mélodie (bandes latérales tenues jusqu'à 12 kHz : des sifflets) ; maintenant une cloche de bois
    ADDITIVE (partiels 1 ; 2 ; 2,92 ; 4 légèrement inharmoniques, les aigus s'éteignent plus vite), à la hauteur de la
    mélodie, tous ses partiels SOUS 1,5 kHz."""
    import numpy as np
    t = _f_t(sr, d)
    f = _hz(midi)
    x = np.zeros(len(t))
    for r, a, tau in ((1.0, 1.0, 0.55), (2.0, 0.45, 0.30), (2.92, 0.3, 0.18), (4.0, 0.18, 0.12)):
        if f * r < PLAFOND_TONAL_1093:
            x += a * np.sin(2 * np.pi * f * r * t + r) * np.exp(-t / tau)
    return x * np.minimum(1, t / 0.002) * 0.8


def _f_cuivres(sr, voix, d):
    """Cuivres synthétiques (accord) : additif, le filtre s'ouvre à l'attaque (« stab ») ; stéréo."""
    import numpy as np
    t = _f_t(sr, d)
    fc = 500 + 3800 * (np.minimum(1, t / 0.02) * np.exp(-t / 0.16)) + 900
    out = np.zeros((len(t), 2))
    for c, r in ((0, 0.9965), (1, 1.0035)):
        for m in voix:
            f = _hz(m) * r
            vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.3)
            ph = 2 * np.pi * np.cumsum(f * vib) / sr
            # 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») : les cuivres restent SOUS 1,5 kHz (avant :
            # harmoniques jusqu'à 9 kHz sur l'attaque) ; ils sont joués une octave plus bas (musique, fin) pour rester pleins
            for h in range(1, max(1, min(24, int(PLAFOND_TONAL_1093 / f))) + 1):
                out[:, c] += np.sin(h * ph) / h / np.sqrt(1 + (h * f / fc) ** 4)
    e = np.minimum(1, t / 0.012) * np.minimum(1, (len(t) - np.arange(len(t))) / (0.06 * sr))
    return out * e[:, None] / (len(voix) * 1.5)


def _rendre_808(notes, n, sr):
    """La ligne de basse 808 d'un seul tenant (phase continue : aucun clic) : [(t0, durée, midi, glissé, vélocité,
    rampe en demi-tons)] ; glissé : la note part de la hauteur de la précédente (portamento 60 ms, sans réattaque)."""
    import numpy as np
    f = np.zeros(n)
    a = np.zeros(n)
    notes = sorted(notes, key=lambda x: x[0])
    for j, (t0, d, m, gl, vel, rampe) in enumerate(notes):
        i0, i1 = int(t0 * sr), min(n, int((t0 + d) * sr))
        if i1 <= i0 or i0 < 0:
            continue
        k = i1 - i0
        u = np.arange(k) / sr
        fr = np.full(k, _hz(m))
        if rampe:
            fr *= 2 ** (rampe / 12 * (np.arange(k) / k) ** 1.5)
        lie = j + 1 < len(notes) and notes[j + 1][3] and abs(notes[j + 1][0] - (t0 + d)) < 0.01
        if gl and j:
            fp = _hz(notes[j - 1][2])
            g = min(k, int(0.06 * sr))
            fr[:g] = fp * (fr[g - 1] / fp) ** ((np.arange(g) / g) ** 0.6)
        e = (0.72 + 0.28 * np.exp(-u / 0.12)) * np.exp(-u / 1.8) * vel
        if not gl:
            e *= np.minimum(1, u / 0.003)
        if not lie:
            e *= np.minimum(1, (k - np.arange(k)) / (0.02 * sr))
        f[i0:i1] = fr
        a[i0:i1] = e
    idx = np.where(f > 0, np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    f = f[idx]
    f[f <= 0] = 49.0
    ph = 2 * np.pi * np.cumsum(f) / sr
    a = _s_moy(a, 24)
    s = np.sin(ph) * a
    y = np.tanh(2.4 * s) / np.tanh(2.4) * 0.85 + 0.15 * s + 0.22 * np.sin(2 * ph) * a ** 2   # harmoniques : la 808 s'entend sur un téléphone
    return _s_filtre(y, sr, lo=28, hi=2200)


def _rendre_nappe(accords, amp, fc, n, sr, rng):
    """La nappe : 4 voix × 3 scies désaccordées par canal, filtre passe-bas résonant qui suit fc ; (n, 2)."""
    import numpy as np
    out = np.zeros((n, 2))
    act = np.nonzero(amp > 1e-4)[0]
    if not len(act) or not accords:
        return out
    a, b = int(act[0]), int(act[-1]) + 1
    b = min(n, a + 2 * ((b - a + 1) // 2))
    m = b - a
    F = np.zeros((4, m))
    for t0, t1, voix in sorted(accords, key=lambda x: x[0]):
        i0, i1 = max(a, int(t0 * sr)) - a, min(b, int(t1 * sr)) - a
        if i1 > i0:
            F[:, i0:i1] = np.array([_hz(v) for v in voix])[:, None]
    nz = np.nonzero(F[0] > 0)[0]
    if not len(nz):
        return out
    F[:, :nz[0]] = F[:, nz[0]:nz[0] + 1]
    idx = np.where(F[0] > 0, np.arange(m), 0)
    np.maximum.accumulate(idx, out=idx)
    F = F[:, idx]
    F = F[:, ::2]                                        # synthèse à 24 kHz (la nappe est filtrée sous 9 kHz), puis ×2
    h = sr / 2
    G, D = np.zeros(F.shape[1]), np.zeros(F.shape[1])
    for v in range(4):
        gv = 0.7 if v == 3 else 1.0
        for dt in (-0.011, 0.0, 0.007):
            G += _s_scie(F[v] * (1 + dt), h, rng.random()) * gv
        for dt in (-0.007, 0.0, 0.011):
            D += _s_scie(F[v] * (1 + dt), h, rng.random()) * gv
    y = np.stack([G, D], axis=1) * (amp[a:b:2] / 12)[:, None]
    y = _s_filtre_var(y, np.minimum(fc[a:b:2], 0.42 * h), h, 'pb', ordre=2, reso=0.5, nfft=1024, pas=256)
    out[a:a + 2 * len(y)] = _s_sur2(y)[:b - a]
    return _s_filtre(out, sr, hi=1150, ordre=8)          # 1093 : rien de tenu au-dessus de 1,15 kHz (pente raide)


def _s_sur2(y):
    """Suréchantillonnage ×2 (FFT, bords complétés de zéros) : (m, c) → (2m, c)."""
    import numpy as np
    m, z = len(y), 1024
    p = np.concatenate([np.zeros((z, y.shape[1])), y, np.zeros((z, y.shape[1]))])
    N = _s_long(len(p))
    Y = np.fft.rfft(p, N, axis=0)
    return np.fft.irfft(np.concatenate([Y, np.zeros((N // 2, y.shape[1]))]), 2 * N, axis=0)[2 * z:2 * z + 2 * m] * 2


def _degre_midi(d):
    return 67 + 12 * (d // 7) + GAMME_1088[d % 7]


def sections_son(S):
    """1088 : la structure du morceau, calée sur le montage → [{genre, t0, t1, ancre, E, …}] (secondes de vidéo).
    genre : accroche, round, montee, transition, pause (gel), break (ralenti), silence (avant le K.O.), drop (K.O.),
    carte, fin ; ancre : l'instant du premier temps fort de la grille de la section (≤ t0) ; E : l'énergie (couches) ;
    crash / boom : à t0 ; trou : un silence d'une double croche avant la chute ; prolonge : la batterie déborde (pour
    l'arrêt de bande du gel) ; prog : 'base' ou 'epique'."""
    R, ral, gel, ko = S['rounds'], S.get('ralenti'), S.get('gel'), S['ko']
    mesure = 4 * 60.0 / BPM_1095                      # 1095 : la mesure de la nouvelle musique (156 BPM)
    out = []

    def aj(genre, t0, t1, E=0.0, ancre=None, **kw):
        if t1 - t0 > 1e-3:
            out.append(dict(genre=genre, t0=round(t0, 4), t1=round(t1, 4), ancre=round(t0 if ancre is None else ancre, 4),
                            E=E, **kw))
            return out[-1]
        return None

    r0 = R[0]['t0']
    t_ac = mesure if r0 > mesure + 0.5 else r0 * 0.6
    aj('accroche', 0.0, t_ac, 4.0, crash=True, boom=True, prog='base')
    aj('montee', t_ac, r0, 3.0, ancre=0.0, trou=True)
    nR = len(R)
    for j, r in enumerate(R):
        E = (2.0, 2.6, 3.2, 4.0)[min(j, 3)]
        coupes = []
        if gel and r['t0'] <= gel['t0'] < r['t_fin']:
            coupes.append((gel['t0'], min(gel['t1'], r['t_fin']), 'pause'))
        if ral and r['t0'] <= ral['t0'] < r['t_fin']:
            coupes.append((ral['t0'], min(ral['t1'], r['t_fin']), 'break'))
        for su in S.get('supers') or []:                 # 1093 : la musique coupe pendant la charge du super tir
            if r['t0'] <= su['t0'] < r['t_fin']:
                coupes.append((su['t0'], min(su['t'], r['t_fin']), 'super'))
        coupes.sort()
        pieces = []
        t, ancre, kw = r['t0'], r['t0'], {'crash': True, 'boom': j == 0 or j == nR - 1 and nR > 1}
        if j:                                            # 1098 : la relance sous le bandeau (niveau 1 à 3 : Q1→Q2 … Q3→Q4)
            kw['relance'] = min(j, 3)
        for c0, c1, g in coupes:
            if c0 > t:
                pieces.append(dict(genre='round', t0=t, t1=c0, ancre=ancre, E=E, **kw, **({'prolonge': 0.6} if g == 'pause' else {})))
            pieces.append(dict(genre=g, t0=c0, t1=c1, ancre=c0, E=E))
            t, ancre = c1, c1
            kw = {'crash': True, 'boom': g in ('pause', 'super')}   # la reprise après le gel (1093 : le super tir) : un drop
        pieces.append(dict(genre='round', t0=t, t1=r['t_fin'], ancre=ancre, E=E, **kw))
        L = 2.6 if j == nR - 1 else (mesure if j == nR - 2 else 0.0)  # les montées : avant le dernier quart, avant la sirène
        p = pieces[-1]
        if L and p['t1'] - p['t0'] > 0.9:
            m0 = max(p['t0'] + 0.45, p['t1'] - L)
            if p['t1'] - m0 >= 0.6:
                pieces[-1] = dict(p, t1=m0)
                pieces.append(dict(genre='montee', t0=m0, t1=p['t1'], ancre=p['ancre'], E=E, trou=j == nR - 2))
        for p in pieces:
            p = dict(p)
            aj(p.pop('genre'), p.pop('t0'), p.pop('t1'), p.pop('E'), p.pop('ancre'), **p)
        if j + 1 < nR:
            # 1098 : fin_quart — le quart qui finit (la musique se tait sous le stinger, puis la prise d'élan)
            aj('transition', r['t_fin'], R[j + 1]['t0'], E, montee=j + 1 == nR - 1, fin_quart=min(j + 1, 3))
    fz = S.get('finish')
    if fz:
        # 1097 : le FINISH — la salle retient son souffle jusqu'au premier coup du combo, le combo sur le drop, SILENCE
        # TENDU de 0,3 s avant le coup final (la musique coupe net), l'impact et le ralenti sonore dans les effets, le
        # STINGER du K.O. quand « K.O. » claque, puis la FANFARE DE VICTOIRE (originale) sous la fiche
        c1 = fz['coups'][0]['t']
        aj('silence', R[-1]['t_fin'], c1)
        aj('drop', c1, fz['silence'][0], 4.5, crash=True, prog='epique')
        aj('tension', fz['silence'][0], fz['tc'])
        aj('finish', fz['tc'], S['carte'], 0.0, stinger=fz['ko_txt'])
        mesure_f = FANFARE_1097['pas'] * 60.0 / BPM_1095 / 4
        t_f = min(S['fin'], S['carte'] + mesure_f)
        aj('fanfare', S['carte'], t_f, 3.0)
        if S['fin'] - t_f >= 0.6:
            aj('carte', t_f, S['fin'], 2.8, prog='base')
        elif S['fin'] > t_f:
            out[-1]['t1'] = round(S['fin'], 4)
    else:
        aj('silence', R[-1]['t_fin'], ko + 0.35)
        aj('drop', ko + 0.35, S['carte'], 4.5, crash=True, boom=True, prog='epique')
        aj('carte', S['carte'], S['fin'], 2.8, ancre=ko + 0.35, prog='base')
    aj('fin', S['fin'], S['duree'] + 0.5, 0.0, crash=True, boom=True)
    return out


# ------------------------------------------------------------------------------------------------- 1095 : la musique
# 1095 (20/12/2026, Lucas : « Il faut changer la musique qui est en fond. Ça ne colle pas aux musiques de basket ou de
# combat. […] Inspire-toi des matchs de basket et des jeux de combat. ») — LA MUSIQUE, REFAITE ENTIÈREMENT : toujours
# 100 % synthétisée ici (numpy seul : aucun fichier, aucun échantillon), ORIGINALE (aucune mélodie connue, aucun jingle
# de salle reconnaissable, aucun thème de jeu existant : les phrases, les riffs et les motifs ci-dessous sont écrits
# pour ce module) et toujours calée sur le montage (mêmes sections : sections_son, et la version courte).
#   STYLE : « SALLE DE BASKET + JEU DE COMBAT ARCADE », 156 BPM, MI MINEUR.
#     côté basket — un groove hip-hop / funk de salle : grosse caisse et caisse claire puissantes (caisse sur les temps 2
#     et 4), CLAPS DE FOULE rythmés (motif original sur deux mesures : CLAPS_1095), ORGUE ÉLECTRIQUE À TIRETTES (synthèse
#     additive aux harmoniques des tirettes 16', 8', 5⅓', 4', 2⅔', 2', 1⅓', 1', percussion, clic de touche, cabine
#     tournante, saturation légère) qui joue de COURTES PHRASES MONTANTES pour chauffer la salle (ORGUE_1095) et des
#     accords piqués à contretemps, CUIVRES EN STABS (ensemble de scies, filtre qui s'ouvre à l'attaque), BASSE FUNK
#     « slap » (corde frappée, « pop » à l'octave, notes mortes) et 808 sous les drops ;
#     côté combat — GUITARE ÉLECTRIQUE SATURÉE synthétisée (accords de puissance quinte + octave, deux scies désaccordées
#     par corde, attaque de médiator, saturation forte, baffle 4×12 : pas de sinus), étouffée à la paume (palm-mute) en
#     croches puis en galop, accords ouverts aux temps forts ; SYNTHÉ AGRESSIF (arpèges de scies en doubles croches) ;
#     PERCUSSIONS TAIKO (membrane grave inharmonique + baguette) sur les rounds et les montées ; MONTÉE DRAMATIQUE avant le
#     K.O. (roulement, taiko qui gronde, trémolo de guitare, souffle qui monte) ; « HIT » ORCHESTRAL (accord court de
#     cordes et cuivres + timbale) aux gros coups (rounds, gel, boule de feu, K.O., fin).
#   HARMONIE : Mi m – Mi m – Do – Ré (base), Mi m – Do – La m – Si (tension, rounds 3 et 4), Mi m – Do – Ré – Si (drop).
#   STRUCTURE (sections_son, inchangée) : accroche percutante (hit orchestral + taiko + groove complet) puis montée vers le
#     ROUND 1 ; un couplet par round, l'énergie monte (R1 batterie, claps, basse slap, orgue ; R2 + guitare étouffée,
#     cuivres ; R3 + taiko, arpèges, accords ouverts ; R4 + galop de guitare, crash, charleston ouvert) ; entre deux rounds
#     roulement de taiko et chute ; BREAK au gel (arrêt de bande) et pendant la charge de la boule de feu (orgue grave,
#     battements de taiko, la musique à −14 dB au moins) ; DROP à l'impact du super pouvoir et au K.O. (hit orchestral) ;
#     fiche plus calme ; fin sur l'accord. Chaque section repart sur un temps fort de la grille (156 BPM, ancrée à
#     l'instant du montage).
#   RÈGLE ANTI-SIFFLET (Lucas déteste les sons qui « sifflent ») : aucune sinusoïde pure ni note quasi pure tenue au-dessus
#     de 1,5 kHz. Les timbres RICHES (guitare saturée, orgue à tirettes, cuivres, scies) ont des harmoniques aiguës, mais
#     elles appartiennent à une série harmonique dont la fondamentale est grave (sous 1,5 kHz) : ce ne sont pas des
#     composantes isolées (composantes_tonales_1093(riches=True) les reconnaît) ; le charleston, les crashs, les claps et
#     les montées sont du BRUIT.
#   MIXAGE : sidechain à la grosse caisse, la musique se CREUSE sous chaque coup (−9 dB, relâche 0,18 s) et se TAIT
#     pendant le hit-stop (le micro-silence avant les gros coups : impacts_1095) ; filtre de bus, compression douce.
BPM_1095 = 156
ACCORDS_1095 = {'Em': (40, (52, 55, 59, 64)), 'C': (36, (52, 55, 60, 64)), 'D': (38, (50, 54, 57, 62)),
                'Am': (45, (52, 57, 60, 64)), 'B': (35, (51, 54, 59, 63))}   # (fondamentale de la basse, voix de l'accord)
PROGRESSIONS_1095 = {'base': ('Em', 'Em', 'C', 'D'), 'tension': ('Em', 'C', 'Am', 'B'), 'epique': ('Em', 'C', 'D', 'B')}
GAMME_1095 = (0, 2, 3, 5, 7, 8, 10)                  # mi mineur naturel (degré 0 = mi 4, MIDI 64)
# les motifs ORIGINAUX : (pas de double croche dans la mesure, …)
KICKS_1095 = ((0, 7, 10), (0, 3, 8, 10), (0, 4, 8, 12), (0, 6, 8, 11, 14))
CLAPS_1095 = ((4, 7, 12), (4, 10, 12, 14))           # la foule qui tape dans ses mains, motif de deux mesures
BASSE_1095 = ((0, 0, 0), (3, 12, 1), (6, 0, 0), (8, 0, 2), (10, 10, 0), (12, 0, 0), (14, 12, 1))   # (pas, demi-tons, 0 corde / 1 pop / 2 note morte)
ORGUE_1095 = (((10, 0, 1), (11, 2, 1), (12, 3, 1), (13, 4, 1), (14, 6, 2)),                      # phrase 1 : montée, posée sur l'octave
              ((8, -2, 1), (9, -1, 1), (10, 0, 1), (11, 1, 1), (12, 2, 1), (13, 3, 1), (14, 4, 1), (15, 5, 1)))   # phrase 2 : la grande montée
TAIKO_1095 = (0, 3, 6, 8, 11, 12, 14)                # le taiko des rounds (première mesure)
NIVEAU_SUPER_1095 = 0.12                             # la musique pendant la charge de la boule de feu (≈ −18 dB)


def _hz2(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _degre_1095(d):
    return 64 + 12 * (d // 7) + GAMME_1095[d % 7]


def _m_env(n, sr, att, dec, sus=0.0, rel=0.012):
    """Enveloppe : attaque att, décroissance exponentielle (tau dec) vers sus, relâche en fin de note."""
    import numpy as np
    t = np.arange(n) / sr
    e = (sus + (1 - sus) * np.exp(-t / max(1e-4, dec))) * np.minimum(1, t / max(1e-4, att))
    return e * np.minimum(1, (n - np.arange(n)) / max(1, rel * sr))


def _m_filtre_mix(x, sr, fc_haut, fc_bas, env):
    """Un filtre qui s'ouvre à l'attaque, à bon compte : passe-bas clair (fc_haut) et sombre (fc_bas), mélangés par env."""
    return _s_filtre(x, sr, hi=fc_haut, ordre=2) * env + _s_filtre(x, sr, hi=fc_bas, ordre=2) * (1 - env)


def _m_orgue(sr, midi, d, perc=1.0, clic=1.0, graine_=0):
    """L'orgue électrique à tirettes (stéréo) : harmoniques des tirettes (16' 8' 5⅓' 4' 2⅔' 2' 1⅓' 1'), percussion (2⅔'
    qui s'éteint), clic de touche (bruit 4 ms), cabine tournante (trémolo + vibrato léger, déphasés gauche / droite),
    saturation légère. Riche : une vraie série harmonique, jamais une sinusoïde isolée dans l'aigu."""
    import numpy as np
    n = max(64, int(d * sr))
    t = np.arange(n) / sr
    f = _hz2(midi)
    tirettes = ((0.5, 0.55), (1.0, 1.0), (1.5, 0.45), (2.0, 0.75), (3.0, 0.42), (4.0, 0.38), (5.0, 0.12), (6.0, 0.16), (8.0, 0.11))
    rng = np.random.default_rng([1095, int(midi), int(graine_) % 1000])
    out = np.zeros((n, 2))
    for c, ph_l in ((0, 0.0), (1, 1.9)):
        vib = 1 + 0.0018 * np.sin(2 * np.pi * 6.3 * t + ph_l)
        ph = 2 * np.pi * np.cumsum(f * vib) / sr
        x = np.zeros(n)
        for h, a in tirettes:
            if f * h < 7000:
                x += a * np.sin(h * ph + rng.uniform(0, 6.28))
        x += perc * 0.55 * np.sin(3 * ph) * np.exp(-t / 0.18)                  # la percussion (2⅔')
        trem = 1 + 0.16 * np.sin(2 * np.pi * 6.3 * t + ph_l + 0.7)
        out[:, c] = np.tanh(0.55 * x * trem) / 0.55
    k = int(0.004 * sr)
    clic_ = _s_filtre(rng.standard_normal(k), sr, lo=900, hi=4500) * np.exp(-np.arange(k) / (0.0008 * sr)) * 0.5 * clic
    out[:k] += clic_[:, None]
    return out * _m_env(n, sr, 0.004, 99.0, 1.0, 0.025)[:, None] / 3.2


def _m_guitare(sr, racine, d, etouffee=True, graine_=0):
    """La guitare électrique SATURÉE (stéréo, doublée) : accord de puissance (racine, quinte, octave), deux scies
    désaccordées par corde, attaque de médiator ; étouffée à la paume (filtre fermé avant la saturation, note courte) ou
    ouverte (claire, tenue) ; saturation forte (tanh), puis le baffle 4×12 (coupe du grave et de l'extrême aigu, bosse de
    présence vers 2 kHz). Les harmoniques et les produits d'intermodulation forment un spectre dense : jamais une note
    isolée dans l'aigu."""
    import numpy as np
    n = max(64, int(d * sr))
    t = np.arange(n) / sr
    out = np.zeros((n, 2))
    for c in (0, 1):
        rng = np.random.default_rng([1095, 77, int(racine), c, int(etouffee), int(graine_) % 997])
        x = np.zeros(n)
        for m, a in ((racine, 1.0), (racine + 7, 0.85), (racine + 12, 0.6)):
            for cents in (-7.0 + 2 * c, 6.0 - 3 * c):
                f = _hz2(m) * 2 ** (cents / 1200) * (1 + 0.004 * np.exp(-t / 0.02))   # la corde pincée descend un peu
                x += a * _s_scie(f, sr, rng.random())
        pic = _s_filtre(rng.standard_normal(n), sr, lo=1500, hi=6000) * np.exp(-t / 0.004) * 0.8
        if etouffee:
            x = _s_filtre(x, sr, hi=650, ordre=2) * np.exp(-t / 0.055) + 0.4 * pic
            g = 9.0
        else:
            x = _s_filtre(x, sr, hi=3200, ordre=2) * (0.35 + 0.65 * np.exp(-t / 0.45)) + 0.5 * pic
            g = 7.0
        y = np.tanh(g * _s_filtre(x, sr, lo=110) / 3.0)
        N = _s_long(n + 4096)
        fr = np.maximum(np.fft.rfftfreq(N, 1.0 / sr), 1.0)
        baffle = (1 / np.sqrt(1 + (85 / fr) ** 4)) / np.sqrt(1 + (fr / 4800) ** 6) * (1 + 0.6 * np.exp(-0.5 * ((fr - 2100) / 700) ** 2))
        out[:, c] = np.fft.irfft(np.fft.rfft(y, N) * baffle, N)[:n]
    rel = 0.015 if etouffee else 0.04
    return out * (np.minimum(1, t / 0.0015) * np.minimum(1, (n - np.arange(n)) / (rel * sr)))[:, None] * 0.5


def _m_cuivres(sr, voix, d, graine_=0):
    """Les cuivres en STAB (stéréo) : un ensemble de scies (trois par note, désaccordées), le filtre qui s'ouvre à
    l'attaque (« blat ») puis se referme, un léger souffle ; court."""
    import numpy as np
    n = max(64, int(d * sr))
    t = np.arange(n) / sr
    rng = np.random.default_rng([1095, 33, int(graine_) % 997] + [int(v) for v in voix])
    out = np.zeros((n, 2))
    env_f = np.minimum(1, t / 0.012) * np.exp(-t / 0.09)
    for c in (0, 1):
        x = np.zeros(n)
        for m in voix:
            for cents in (-9.0, 0.0, 8.0):
                x += _s_scie(np.full(n, _hz2(m) * 2 ** ((cents + (3 if c else -3)) / 1200)), sr, rng.random())
        x = _m_filtre_mix(x, sr, 5200, 1100, env_f)
        out[:, c] = np.tanh(0.6 * x / len(voix))
    souffle = _s_filtre(rng.standard_normal(n), sr, lo=1200, hi=5000) * np.exp(-t / 0.03) * 0.15
    return (out + souffle[:, None]) * _m_env(n, sr, 0.006, 0.16, 0.35, 0.03)[:, None] * 0.9


def _m_scie(sr, midi, d, graine_=0):
    """Le synthé agressif (arpèges) : deux scies et un carré désaccordés, filtre qui claque à l'attaque."""
    import numpy as np
    n = max(64, int(d * sr))
    t = np.arange(n) / sr
    rng = np.random.default_rng([1095, 55, int(midi), int(graine_) % 997])
    f = _hz2(midi)
    x = (_s_scie(np.full(n, f * 1.004), sr, rng.random()) + _s_scie(np.full(n, f * 0.996), sr, rng.random())
         + 0.6 * (_s_scie(np.full(n, f), sr, 0.0) - _s_scie(np.full(n, f), sr, 0.5)))
    x = _m_filtre_mix(x, sr, 4200, 900, np.exp(-t / 0.05))
    return np.tanh(0.7 * x) * _m_env(n, sr, 0.002, 0.08, 0.2, 0.01)


def _m_basse(sr, midi, d, genre=0, graine_=0):
    """La basse funk « slap » : corde frappée (scie + carré, filtre qui s'ouvre puis se ferme vite), « pop » à l'octave
    (plus claire, petit claquement métallique bruité), note morte (étouffée, presque un bruit)."""
    import numpy as np
    n = max(64, int(d * sr))
    t = np.arange(n) / sr
    rng = np.random.default_rng([1095, 11, int(midi), int(genre), int(graine_) % 997])
    f = _hz2(midi)
    x = 0.7 * _s_scie(np.full(n, f), sr, 0.0) + 0.5 * (_s_scie(np.full(n, f), sr, 0.0) - _s_scie(np.full(n, f), sr, 0.45))
    clair = 2600 if genre == 1 else 1500
    x = _m_filtre_mix(x, sr, clair, 260, np.exp(-t / (0.03 if genre != 2 else 0.01)))
    claque = _s_filtre(rng.standard_normal(n), sr, lo=1800, hi=5500) * np.exp(-t / 0.003) * (0.6 if genre == 1 else 0.25)
    sub = np.sin(2 * np.pi * f * t) * 0.6
    y = np.tanh(1.6 * (x + sub)) + claque
    dec = 0.02 if genre == 2 else 0.35
    return y * _m_env(n, sr, 0.002, dec, 0.0 if genre == 2 else 0.25, 0.015) * 0.75


def _m_taiko(rng, sr, grave=1.0, d=0.7):
    """Le taiko : membrane grave (deux modes inharmoniques qui descendent, sous 200 Hz), coup de baguette, grondement."""
    import numpy as np
    t = _f_t(sr, d)
    f0 = rng.uniform(64, 72) * (1.0 if grave >= 1 else 1.35)
    m1 = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.35 * np.exp(-t / 0.03))) / sr) * np.exp(-t / 0.32)
    m2 = 0.45 * np.sin(2 * np.pi * np.cumsum(f0 * 1.59 * (1 + 0.3 * np.exp(-t / 0.02))) / sr) * np.exp(-t / 0.16)
    baguette = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=200, hi=2200)) * np.exp(-t / 0.008) * 0.55
    peau = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=60, hi=400)) * np.exp(-t / 0.09) * 0.4
    x = np.tanh(1.5 * (m1 + m2 + baguette + peau)) * np.minimum(1, t / 0.001)
    return _f_norm(x) * np.minimum(1, (len(t) - np.arange(len(t))) / (0.02 * sr))


def _m_claps(rng, sr, nb=11):
    """Les claps de la FOULE (stéréo) : une dizaine de mains (éclats de bruit 0,8–3 kHz), étalées sur 20 ms, panoramiques."""
    import numpy as np
    k = int(0.16 * sr)
    out = np.zeros((k, 2))
    for _ in range(nb):
        m = int(0.03 * sr)
        nz = _s_filtre(rng.standard_normal(m), sr, lo=rng.uniform(700, 1100), hi=rng.uniform(2400, 3600))
        e = nz * np.exp(-np.arange(m) / (rng.uniform(0.004, 0.009) * sr))
        o = int(rng.uniform(0, 0.02) * sr)
        th = (rng.uniform(-0.9, 0.9) + 1) * np.pi / 4
        out[o:o + m, 0] += e * np.cos(th)
        out[o:o + m, 1] += e * np.sin(th)
    return out / (np.abs(out).max() + 1e-9)


def _m_hit_orchestral(sr, racine=52, d=0.9, graine_=0):
    """Le « hit » orchestral (stéréo) : un accord court de cordes (ensemble de scies sur trois octaves) et de cuivres,
    une timbale, un éclat de bruit ; attaque franche, chute rapide, petite queue."""
    import numpy as np
    n = int(d * sr)
    t = np.arange(n) / sr
    rng = np.random.default_rng([1095, 99, int(racine), int(graine_) % 997])
    voix = (racine - 12, racine - 5, racine, racine + 3, racine + 7, racine + 12)
    out = np.zeros((n, 2))
    for c in (0, 1):
        x = np.zeros(n)
        for m in voix:
            for cents in (-11.0, -3.0, 6.0, 12.0):
                x += _s_scie(np.full(n, _hz2(m) * 2 ** ((cents + (4 if c else -4)) / 1200)), sr, rng.random())
        x = _m_filtre_mix(x, sr, 6000, 1400, np.exp(-t / 0.08))
        out[:, c] = np.tanh(0.5 * x / len(voix))
    timbale = np.sin(2 * np.pi * np.cumsum(_hz2(racine - 24) * (1 + 0.2 * np.exp(-t / 0.02))) / sr) * np.exp(-t / 0.35)
    eclat = _s_filtre(rng.standard_normal(n), sr, lo=300, hi=6000) * np.exp(-t / 0.012)
    env = _m_env(n, sr, 0.003, 0.16, 0.12, 0.05)
    return (out * env[:, None] + (0.9 * timbale + 0.5 * eclat)[:, None]) * 0.8


# 1097 (20/12/2026, Lucas : « Il faut améliorer le K.O. de la fin. ») — LA MUSIQUE DU FINISH (règle avant FINISH_1097) :
#   - le STINGER du K.O. (quand « K.O. » claque) : le hit orchestral (cordes + cuivres + timbale, accord de mi mineur sur
#     trois octaves), DEUX TAIKOS graves superposés, les CUIVRES en quinte et octave (mi 3, si 3, mi 4, si 4 : un accord
#     de puissance, pas de tierce qui frotte), un « boom » grave ; aucune note aiguë pure (scies riches, fondamentales
#     sous 500 Hz) ; puis une nappe d'orgue grave et un roulement de taiko qui monte vers la fanfare ;
#   - la FANFARE DE VICTOIRE (originale, écrite ici : aucun thème existant) sous la fiche, 24 doubles croches (2,3 s) à
#     156 BPM : trois accords de cuivres qui montent — do majeur (temps 1), ré majeur (en syncope), MI MAJEUR tenu (la
#     tierce majeure : la fin heureuse du morceau en mi mineur) — et une phrase de cuivre seul par-dessus (si, sol♯, si,
#     puis mi tenu : 494 à 659 Hz), taiko sur les accords, grosse caisse sur les temps, claps sur 2 et 4.
DUCK_1097 = {'prof': 1 - 10 ** (-11 / 20), 'tenue': 0.12, 'relache': 0.05}   # le creux de la musique sous un coup
FANFARE_1097 = {'pas': 24, 'accords': ((0, (48, 52, 55, 60), 0.3), (3, (50, 54, 57, 62), 0.26), (6, (52, 56, 59, 64), 1.55)),
                'phrase': ((6, 71, 0.18), (8, 68, 0.18), (10, 71, 0.18), (12, 76, 1.05)), 'taiko': (0, 3, 6, 14, 16, 18, 20)}


def finish_musique_1097(sr, ts, t1, g0):
    """1097 : le stinger du K.O. à ts, puis la nappe et le roulement jusqu'à t1 → [(piste, (instant, son), gain)]."""
    import numpy as np
    rng = np.random.default_rng([int(g0) % (2 ** 32), 1097, 1])
    out = [('perc', (ts, _m_hit_orchestral(sr, 52, 1.5, g0)), 1.0),
           ('taiko', (ts, _m_taiko(rng, sr, 1.0, 1.2)), 1.0), ('taiko', (ts + 0.012, _m_taiko(rng, sr, 1.0, 1.0)), 0.8),
           ('cuivres', (ts, _m_cuivres(sr, (52, 59, 64, 71), 1.3, g0)), 0.95),
           ('fx', (ts, _f_boom(rng, sr, 1.8, 58)), 0.8)]
    L = t1 - ts
    if L > 0.9:
        out.append(('orgue', (ts + 0.5, sum(_m_orgue(sr, m, L - 0.45, 0.0, 0.3, g0) for m in (40, 47, 52)) / 2.4), 0.35))
        s16 = 60.0 / BPM_1095 / 4
        k, t = 0, max(ts + 0.6, t1 - 0.62)
        while t < t1 - 0.04:                             # le roulement qui monte vers la fanfare
            out.append(('taiko', (t, _m_taiko(rng, sr, 0.6, 0.4)), 0.3 + 0.45 * (t - (t1 - 0.62)) / 0.62))
            t += s16
            k += 1
    return out


def fanfare_1097(sr, t0, t1, g0):
    """1097 : la fanfare de victoire (FANFARE_1097) de t0, coupée à t1 → [(piste, (instant, son), gain)]."""
    import numpy as np
    s16 = 60.0 / BPM_1095 / 4
    rng = np.random.default_rng([int(g0) % (2 ** 32), 1097, 2])
    F = FANFARE_1097
    out = []
    for st, voix, d in F['accords']:
        t = t0 + st * s16
        if t < t1 - 0.03:
            d = min(d, t1 - t + 0.15)
            out += [('cuivres', (t, _m_cuivres(sr, voix, d, g0)), 0.85), ('orgue', (t, sum(_m_orgue(sr, m - 12, d, 0.6, 0.5, g0) for m in voix[:3]) / 2.4), 0.4)]
            out.append(('basse', (t, _m_basse(sr, voix[0] - 12, min(d, 0.5), 0, g0)), 0.7))
    out.append(('perc', (t0, _m_hit_orchestral(sr, 48, 0.6, g0)), 0.6))
    for st, m, d in F['phrase']:
        t = t0 + st * s16
        if t < t1 - 0.03:
            out.append(('cuivres', (t, _m_cuivres(sr, (m - 12, m), min(d, t1 - t + 0.15), g0)), 0.55))
    for st in F['taiko']:
        t = t0 + st * s16
        if t < t1 - 0.03:
            out.append(('taiko', (t, _m_taiko(rng, sr, 1.0 if st in (0, 6) else 0.6, 0.6)), 0.8 if st in (0, 6) else 0.45))
    return out


# 1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») — la RELANCE sous le bandeau du round
# suivant (règle avant STINGER_1098) : UNE mesure (16 doubles croches) ORIGINALE, écrite ici, par niveau (1 : Q1→Q2,
# 2 : Q2→Q3, 3 : Q3→Q4) ; pas en doubles croches depuis l'apparition du bandeau (un pas en .5 : une triple croche).
#   kick / caisse / claps / roul (le roulement de fin de mesure) : les pas ; charley : la période (2 : croches,
#   1 : doubles croches) ; basse : (pas, note MIDI, 0 corde / 1 pop / 2 note morte) — mi, sol, la, si, ré qui montent
#   vers le round ; orgue : (pas, degré de mi mineur depuis mi 4, longueur) — le riff de stade qui monte ; guitare :
#   (pas, fondamentale, 1 étouffée / 0 accord ouvert) — mi, sol, la, si ; cuivres : (pas, voix) ; montee : le gain du
#   souffle qui monte (deuxième moitié de la mesure) ; prise : la prise d'élan avant le bandeau [(pas, gain)] (pas < 0 :
#   avant l'apparition du bandeau), prise_taiko : ses frappes de taiko.
RELANCE_1098 = {
    1: {'kick': (0, 6, 8, 11), 'caisse': (4, 12), 'roul': (13, 14, 15), 'claps': (4, 12), 'charley': 2,
        'basse': ((0, 40, 0), (3, 52, 1), (6, 43, 0), (8, 45, 0), (10, 47, 0), (12, 47, 1), (14, 50, 0)),
        'orgue': ((0, 0, 2), (2, 2, 1), (3, 3, 1), (4, 4, 3), (8, 4, 1), (9, 5, 1), (10, 6, 2), (12, 7, 4)),
        'guitare': (), 'taiko': (), 'cuivres': (), 'montee': 0.2,
        'prise': ((-2, 0.4), (-1, 0.55)), 'prise_taiko': ()},
    2: {'kick': (0, 3, 6, 8, 11, 14), 'caisse': (4, 12), 'roul': (12, 13, 14, 15), 'claps': (4, 7, 12), 'charley': 1,
        'basse': ((0, 40, 0), (2, 52, 1), (3, 40, 2), (6, 43, 0), (8, 45, 0), (10, 47, 0), (11, 59, 1), (12, 47, 0), (14, 50, 0)),
        'orgue': ((0, 2, 1), (1, 3, 1), (2, 4, 2), (4, 4, 1), (5, 5, 1), (6, 6, 2), (8, 7, 1), (9, 6, 1), (10, 7, 1), (11, 8, 1), (12, 9, 4)),
        'guitare': ((0, 40, 1), (2, 40, 1), (4, 40, 1), (6, 40, 1), (8, 43, 1), (10, 43, 1), (12, 45, 1), (14, 47, 1)),
        'taiko': (), 'cuivres': ((0, (52, 55, 59)),), 'montee': 0.3,
        'prise': ((-4, 0.3), (-3, 0.4), (-2, 0.52), (-1, 0.66)), 'prise_taiko': (-1,)},
    3: {'kick': (0, 3, 6, 8, 10, 11, 14), 'caisse': (4, 12), 'roul': (12, 12.5, 13, 13.5, 14, 14.5, 15, 15.5), 'claps': (4, 7, 12, 14),
        'charley': 1,
        'basse': ((0, 40, 0), (2, 52, 1), (3, 40, 2), (4, 40, 0), (6, 43, 0), (8, 45, 0), (10, 47, 0), (11, 59, 1), (12, 47, 0),
                  (14, 50, 0), (15, 62, 1)),
        'orgue': ((0, 0, 1), (1, 2, 1), (2, 3, 1), (3, 4, 1), (4, 4, 2), (6, 5, 1), (7, 6, 1), (8, 7, 2), (10, 7, 1), (11, 8, 1), (12, 9, 4)),
        'guitare': ((0, 40, 0), (4, 40, 1), (6, 40, 1), (7, 40, 1), (8, 43, 1), (10, 43, 1), (11, 43, 1), (12, 45, 1), (13, 45, 1),
                    (14, 47, 1), (15, 47, 1)),
        'taiko': (0, 3, 6, 8, 11, 12, 14), 'cuivres': ((0, (52, 55, 59)), (8, (55, 59, 62))), 'montee': 0.42,
        'prise': ((-4, 0.25), (-3.5, 0.32), (-3, 0.4), (-2.5, 0.48), (-2, 0.56), (-1.5, 0.64), (-1, 0.72), (-0.5, 0.8)),
        'prise_taiko': (-4, -2, -1)},
}
COUPE_1098 = 0.06                                    # 1098 : le fondu de la musique sous le stinger (après la sirène)
MARGE_1098 = 0.25                                    # 1098 : le round repart après la relance s'il dure encore au moins ça


class _Apres_1098:
    """1098 : une piste qui ignore les sons posés avant `des` (à 5 ms près : l'humanisation) — le round reprend à
    l'atterrissage de la relance, note pour note comme avant (mêmes tirages, mêmes instants)."""

    def __init__(self, piste, des):
        self.piste, self.des = piste, des

    def poser(self, t, s, gain=1.0, pan=0.0):
        if t >= self.des - 0.005:
            self.piste.poser(t, s, gain, pan)


def atterrissage_1098(sec, toujours=False):
    """1098 : l'instant où le round repart après la relance (la barre de mesure qui suit l'apparition du bandeau, sur la
    grille de la section) ; None si la section finit avant ou juste après (coupée par le montage, un gel, une boule de
    feu : moins de MARGE_1098 après la barre, la relance joue jusqu'à la coupure, sans crash), sauf toujours=True."""
    import math
    m = 4 * 60.0 / BPM_1095
    a0, t0 = sec['ancre'], sec['t0']
    t_ = a0 + m * (math.floor((t0 - a0) / m + 1e-6) + 1)
    return t_ if toujours or sec['t1'] >= t_ + MARGE_1098 else None


def musique(sections, n, graine_, sr=48000, impacts=(), silences=()):
    """1095 : la musique (stéréo, n échantillons) jouée sur une liste de sections (sections_son, ou celles de la version
    courte) — règle en tête du bloc 1095 ; impacts : les instants des coups (la musique se creuse dessous) ; silences :
    les hit-stops [(t, durée)] (la musique se tait juste avant le coup, puis claque avec lui)."""
    import numpy as np
    s16 = 60.0 / BPM_1095 / 4
    g0 = int(graine_) % (2 ** 32)

    def R(*k):
        return np.random.default_rng([g0, 1095] + [int(v) % (2 ** 32) for v in k])

    cache = {}

    def son(cle, fab):
        if cle not in cache:
            cache[cle] = fab()
        return cache[cle]

    P = {k: _Piste(n, sr) for k in ('kick', 'caisse', 'claps', 'charley', 'perc', 'basse', 'orgue', 'guitare', 'cuivres', 'synthe', 'taiko', 'fx')}
    kicks, notes808, arrets, silences_m, vol, fc_bus = [], [], [], [], [], []
    imp = np.sort(np.asarray(list(impacts), np.float64))

    def libre(t):                                        # pas de charleston ni de caisse claire sur un coup
        if not len(imp):
            return True
        j = int(np.searchsorted(imp, t))
        return all(not (-0.035 <= t - imp[q] <= 0.05) for q in (j - 1, j) if 0 <= q < len(imp))

    def poser_libre(piste, t, s, g, pan=0.0):
        if libre(t):
            P[piste].poser(t, s, g, pan)
    kick = son('kick', lambda: _f_kick(R(1), sr))
    caisse = son('caisse', lambda: _f_caisse(R(2), sr))
    hats = [son(('hat', v), lambda v=v: _f_metal(R(3, v), sr, 0.1, 0.022, 7000, 14000, 1 + 0.04 * v)) for v in range(4)]
    hat_o = son('hat_o', lambda: _f_metal(R(4), sr, 0.5, 0.18, 6500, 14000))
    claps = [son(('cl', v), lambda v=v: _m_claps(R(8, v), sr)) for v in range(3)]
    taikos = [son(('tk', v), lambda v=v: _m_taiko(R(9, v), sr, 1.0 if v < 2 else 0.6)) for v in range(3)]

    def crash():
        return son('crash', lambda: _f_crash(R(5), sr))

    def boom(d=1.6):
        return son(('boom', d), lambda: _f_boom(R(6), sr, d))

    def hit(rac=52, d=0.9):
        return son(('hit', rac, d), lambda: _m_hit_orchestral(sr, rac, d, g0))

    def accord(prog, b):
        return ACCORDS_1095[PROGRESSIONS_1095[prog][b % 4]]

    def groove(si, sec):
        t0, t1, a0, E = sec['t0'], sec['t1'], sec['ancre'], sec['E']
        fin_ev = t1 + sec.get('prolonge', 0.0)
        prog = sec.get('prog') or ('tension' if E >= 3.1 and E < 4.4 else 'base')
        rr = R(si, 7)
        k = max(0, int(np.ceil((t0 - a0) / s16 - 1e-6)))
        if E >= 3.8 or sec.get('boom'):
            P['perc'].poser(t0, hit(52, 0.9), 0.55)
        while True:
            tk = a0 + k * s16
            if tk >= fin_ev - 1e-6:
                break
            b, st = divmod(k, 16)
            rac, voix = accord(prog, b)
            hum = float(rr.uniform(-0.002, 0.002))
            dedans = tk < t1
            # batterie
            kp = KICKS_1095[b % 2] if E < 3.8 else KICKS_1095[2 + b % 2]
            if st in kp:
                kicks.append(tk)
                P['kick'].poser(tk, kick, 1.0 if st == 0 else 0.82)
            if st in (4, 12):
                poser_libre('caisse', tk + hum, caisse, 0.95)
            if E >= 3.0 and b % 4 == 3 and st >= 12:
                poser_libre('caisse', tk + hum, caisse, 0.25 + 0.1 * (st - 12))
            if st in CLAPS_1095[b % 2] and E >= 1.5:
                poser_libre('claps', tk + 0.006, claps[(b + st) % 3], 0.5 if st in (4, 12) else 0.62)
            if E >= 1:
                if E < 3.0:
                    if st % 2 == 0:
                        poser_libre('charley', tk + hum, hats[0], 0.55 if st % 4 == 0 else 0.4, 0.25 * (-1) ** (st // 2))
                else:
                    v = (0.62, 0.32, 0.48, 0.32)[st % 4] * (0.9 + 0.2 * float(rr.random()))
                    poser_libre('charley', tk + hum, hats[st % 2 + 1], v, 0.3 if st % 2 else -0.2)
                if E >= 3.8 and st == 14 and b % 2 == 1:
                    poser_libre('charley', tk, hat_o, 0.3, 0.2)
            if E >= 3.8 and st == 0 and b % 4 == 0 and tk > t0 + 0.01 and dedans:
                P['perc'].poser(tk, crash(), 0.3)
            # la basse slap (808 en dessous au plus fort)
            if E >= 1 and dedans:
                for s0, tr, genre in BASSE_1095:
                    if s0 == st and (E >= 2.4 or genre != 2):
                        m = rac + tr
                        P['basse'].poser(tk + hum, son(('ba', m, genre), lambda m=m, genre=genre: _m_basse(sr, m, 0.22 if genre != 2 else 0.06, genre, g0)),
                                         0.95 if genre == 0 else (0.8 if genre == 1 else 0.5))
                if E >= 4.4 and st == 0:
                    notes808.append((tk, 16 * s16, rac - 12 if rac - 12 >= 28 else rac, False, 0.9, 0))
            # l'orgue : accords piqués à contretemps, et les phrases montantes en fin de mesure paire
            if E >= 1.5 and dedans:
                if st in (6, 14) and (b % 2 == 0 or E < 2.4):
                    vv = tuple(voix[:3])
                    P['orgue'].poser(tk, son(('oa', vv), lambda vv=vv: sum(_m_orgue(sr, m, 0.12, 0.6, 0.6, g0) for m in vv) / 2.2), 0.5, 0.15)
                if b % 2 == 1:
                    ph = ORGUE_1095[(b // 2) % 2] if E >= 2.4 else ORGUE_1095[0]
                    for s0, dg, L in ph:
                        if s0 == st:
                            m = _degre_1095(dg) - (12 if E < 3.0 else 0) + (rac - 40 if rac >= 40 else rac - 28)
                            m = int(min(m, 79))
                            P['orgue'].poser(tk + hum, son(('op', m, L), lambda m=m, L=L: _m_orgue(sr, m, L * s16 * 0.92, 1.0, 1.0, g0)), 0.62, -0.1)
            # la guitare saturée : étouffée en croches (R2), accords ouverts aux temps forts (R3), galop (R4)
            if E >= 2.4 and dedans:
                gr = rac if rac >= 38 else rac + 12
                if E >= 3.8:
                    galop = st % 4 in (0, 2, 3)
                else:
                    galop = st % 2 == 0
                ouvert = E >= 3.0 and st == 0 and b % 2 == 0
                if ouvert:
                    P['guitare'].poser(tk, son(('go', gr), lambda gr=gr: _m_guitare(sr, gr, 1.1, False, g0)), 0.75)
                elif galop and not (E >= 3.0 and b % 2 == 0 and st < 8):
                    P['guitare'].poser(tk + hum, son(('gm', gr), lambda gr=gr: _m_guitare(sr, gr, 0.14, True, g0)), 0.6 if st % 4 == 0 else 0.48)
            # les cuivres en stabs
            if E >= 2.4 and dedans:
                vv = tuple(v + 12 for v in voix[:3]) if E >= 3.8 else tuple(voix[:3])
                if st == 0 and b % 2 == 0:
                    P['cuivres'].poser(tk, son(('cu', vv, 0.24), lambda vv=vv: _m_cuivres(sr, vv, 0.24, g0)), 0.6)
                elif E >= 3.0 and st == 14 and b % 2 == 1:
                    P['cuivres'].poser(tk, son(('cu', vv, 0.14), lambda vv=vv: _m_cuivres(sr, vv, 0.14, g0)), 0.5)
            # le synthé agressif (arpèges en doubles croches)
            if E >= 3.0 and dedans:
                arp = (voix[0] + 12, voix[2] + 12, voix[3] + 12, voix[1] + 24)
                m = arp[st % 4]
                P['synthe'].poser(tk, son(('sy', m), lambda m=m: _m_scie(sr, m, s16 * 0.9, g0)), 0.24 + 0.06 * (st % 4 == 0), 0.35 * (-1) ** st)
            # le taiko des rounds
            if E >= 3.0 and b % 4 == 0 and st in TAIKO_1095 and dedans:
                P['taiko'].poser(tk, taikos[(st // 3) % 3], 0.75 if st == 0 else 0.5, 0.2 * (-1) ** st)
            k += 1
        vol.extend([(t0, (E - 4) * 2.2), (t1 - 1e-4, (E - 4) * 2.2)])
        fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])

    def montee(si, sec):
        t0, t1, a0, E = sec['t0'], sec['t1'], sec['ancre'], sec['E']
        L = max(1e-3, t1 - t0)
        mi = t0
        if L >= 0.8 and E >= 2:                          # une longue montée : toutes les couches sur la première moitié
            mi = t0 + L / 2
            groove(si, dict(sec, t1=mi, prolonge=0.0))
        k = max(0, int(np.ceil((t0 - a0) / s16 - 1e-6)))
        rac = ACCORDS_1095['Em'][0]
        while True:
            tk = a0 + k * s16
            if tk >= t1 - 1e-6 or (sec.get('trou') and tk >= t1 - s16 - 1e-6):
                break
            u = (tk - t0) / L
            b, st = divmod(k, 16)
            if st % 4 == 0 and u < 0.8 and tk >= mi - 1e-6:
                kicks.append(tk)
                P['kick'].poser(tk, kick, 0.8)
            v = 0.25 + 0.6 * u
            if tk >= mi - 1e-6:                          # le roulement qui accélère, le taiko qui gronde, le trémolo
                if u < 0.35:
                    if st % 2 == 0:
                        poser_libre('caisse', tk, caisse, v)
                else:
                    poser_libre('caisse', tk, caisse, v)
                    if u >= 0.7:
                        poser_libre('caisse', tk + s16 / 2, caisse, v * 0.85)
                if st % 2 == 0 or u > 0.6:
                    P['taiko'].poser(tk, taikos[k % 3], 0.3 + 0.5 * u, 0.25 * (-1) ** k)
                if E >= 2:
                    P['guitare'].poser(tk, son(('gm', rac), lambda: _m_guitare(sr, rac, 0.14, True, g0)), 0.25 + 0.45 * u)
            k += 1
        if L >= 0.3:                                     # (un bout de montée trop court, coupé par le montage : rien)
            if E >= 1:
                notes808.append((mi, t1 - mi, rac - 12 if rac - 12 >= 28 else rac, False, 0.6, 12))
            P['fx'].poser(t0, _f_montee_bruit(R(si, 11), sr, L), 0.45)
            # l'orgue qui monte (gamme de mi mineur en doubles croches sur la dernière mesure, sous 1,5 kHz)
            n_o = min(12, int((t1 - max(mi, t1 - 16 * s16)) / s16))
            for j in range(n_o):
                m = _degre_1095(j) - 12
                P['orgue'].poser(t1 - (n_o - j) * s16, son(('op', m, 1), lambda m=m: _m_orgue(sr, m, s16 * 0.92, 1.0, 1.0, g0)), 0.3 + 0.3 * j / max(1, n_o))
        vol.extend([(mi, (min(E, 4) - 4) * 2.2), (t1 - 1e-4, 1.0)])
        fc_bus.extend([(mi, 20000), (t1 - 1e-4, 20000)])

    # 1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») — la fin de round (règle avant
    # STINGER_1098) : la musique se tait sous le stinger (coupes_fq), la prise d'élan, la RELANCE sous le bandeau, puis le
    # round qui repart sur le temps, inchangé
    coupes_fq = []
    caisses_r = [son(('cs1098', v), lambda v=v: _f_caisse(R(1098, v), sr)) for v in range(4)]

    def groove_apres(si, sec, des):                      # le round, à partir de l'atterrissage (mêmes tirages qu'avant)
        vrais, nk, n8 = dict(P), len(kicks), len(notes808)
        for k_ in vrais:
            P[k_] = _Apres_1098(vrais[k_], des)
        try:
            groove(si, sec)
        finally:
            P.update(vrais)
        kicks[nk:] = [t for t in kicks[nk:] if t >= des - 0.005]
        notes808[n8:] = [z for z in notes808[n8:] if z[0] >= des - 0.005]

    def relance(si, sec, niv, t_at):
        Rl = RELANCE_1098[niv]
        t0, t1, E = sec['t0'], sec['t1'], sec['E']
        tb = atterrissage_1098(sec, True) - 16 * s16     # la barre où commence la relance (l'apparition du bandeau)
        fin = min(t1, t_at) if t_at else t1
        gr_ = 0.85 + 0.075 * niv

        def ou(st):
            tk = tb + st * s16
            return tk if t0 - 1e-6 <= tk < fin - 1e-6 else None
        for st in Rl['kick']:
            if ou(st) is not None:
                kicks.append(ou(st))
                P['kick'].poser(ou(st), kick, (1.0 if st == 0 else 0.82) * gr_)
        for st in Rl['caisse']:
            if ou(st) is not None:
                poser_libre('caisse', ou(st), caisse, 0.95 * gr_)
        for k_, st in enumerate(Rl['roul']):
            if ou(st) is not None:
                poser_libre('caisse', ou(st), caisses_r[k_ % 4], (0.3 + 0.5 * k_ / max(1, len(Rl['roul']) - 1)) * gr_)
        for k_, st in enumerate(Rl['claps']):
            if ou(st) is not None:
                poser_libre('claps', ou(st) + 0.006, claps[k_ % 3], 0.55 * gr_)
        for st in range(0, 16, Rl['charley']):
            if ou(st) is not None:
                poser_libre('charley', ou(st), hats[st % 2 + (1 if Rl['charley'] == 1 else 0)], (0.5 if st % 4 == 0 else 0.34) * gr_,
                            0.25 * (-1) ** (st // 2))
        for st, m, genre in Rl['basse']:
            if ou(st) is not None:
                P['basse'].poser(ou(st), son(('ba', m, genre), lambda m=m, genre=genre: _m_basse(sr, m, 0.22 if genre != 2 else 0.06, genre, g0)),
                                 (0.95 if genre == 0 else (0.8 if genre == 1 else 0.5)) * gr_)
        for st, dg, Lo in Rl['orgue']:
            if ou(st) is not None:
                m = int(min(79, _degre_1095(dg)))
                P['orgue'].poser(ou(st), son(('op', m, Lo), lambda m=m, Lo=Lo: _m_orgue(sr, m, Lo * s16 * 0.92, 1.0, 1.0, g0)), 0.62 * gr_, -0.1)
        for st, gr, ferme in Rl['guitare']:
            if ou(st) is not None:
                if ferme:
                    P['guitare'].poser(ou(st), son(('gm', gr), lambda gr=gr: _m_guitare(sr, gr, 0.14, True, g0)), (0.6 if st % 4 == 0 else 0.5) * gr_)
                else:
                    P['guitare'].poser(ou(st), son(('go', gr), lambda gr=gr: _m_guitare(sr, gr, 1.1, False, g0)), 0.72 * gr_)
        for k_, st in enumerate(Rl['taiko']):
            if ou(st) is not None:
                P['taiko'].poser(ou(st), taikos[k_ % 3], (0.75 if st == 0 else 0.5) * gr_, 0.2 * (-1) ** k_)
        for st, vv in Rl['cuivres']:
            if ou(st) is not None:
                P['cuivres'].poser(ou(st), son(('cu', vv, 0.24), lambda vv=vv: _m_cuivres(sr, vv, 0.24, g0)), 0.6 * gr_)
        m0 = max(t0, tb + 8 * s16)
        if fin - m0 >= 0.1:                              # le souffle qui monte (deuxième moitié de la mesure)
            P['fx'].poser(m0, _f_montee_bruit(R(si, 1098), sr, fin - m0), Rl['montee'])
        if t_at and (niv >= 3 or E >= 3.8 or sec.get('boom')):   # l'atterrissage : le hit orchestral (Q3→Q4, rounds forts)
            P['perc'].poser(t_at, hit(52, 0.9), 0.55)
            if not sec.get('boom'):
                P['taiko'].poser(t_at, taikos[0], 0.9)
        vol.extend([(t0, (E - 4) * 2.2), (fin - 1e-4, (E - 4) * 2.2)])
        fc_bus.extend([(t0, 20000), (fin - 1e-4, 20000)])

    def fin_quart(si, sec):                              # la musique se tait sous le stinger, puis la prise d'élan
        Rl = RELANCE_1098[sec['fin_quart']]
        t0, t1, E = sec['t0'], sec['t1'], sec['E']
        p_min = t0 + 0.3                                 # (rien sous l'accord du stinger)
        p0 = max(p_min, t1 + min([st for st, _ in Rl['prise']] + list(Rl['prise_taiko']) + [0]) * s16)
        coupes_fq.append((t0, max(t0 + COUPE_1098 + 0.01, min(p0, t1))))
        for st, v in Rl['prise']:
            tk = t1 + st * s16
            if p_min - 1e-6 <= tk < t1 - 1e-6:
                poser_libre('caisse', tk, caisses_r[int(st * 2) % 4], v)
        for k_, st in enumerate(Rl['prise_taiko']):
            tk = t1 + st * s16
            if p_min - 1e-6 <= tk < t1 - 1e-6:
                P['taiko'].poser(tk, taikos[k_ % 3], 0.45 + 0.1 * k_, 0.2 * (-1) ** k_)
        if sec.get('montee'):
            # la 808 est d'un seul tenant (phase continue) : l'ancienne montée Q3→Q4 y posait une note ; la même, MUETTE
            # (vélocité 0), garde la phase de toutes les notes suivantes (drop, finish, fanfare, fin : inchangés)
            L_ = t1 - t0
            mi_ = t0 + L_ / 2 if L_ >= 0.8 and E >= 2 else t0
            if E >= 1:
                notes808.append((mi_, t1 - mi_, 28, False, 0.0, 12))
        vol.extend([(t0, (E - 4) * 2.2), (t1 - 1e-4, (E - 4) * 2.2)])
        fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])

    for si, sec in enumerate(sections):
        g, t0, t1 = sec['genre'], sec['t0'], sec['t1']
        L = t1 - t0
        rel = sec.get('relance') if g == 'round' else None     # 1098 : la relance sous le bandeau
        t_at = atterrissage_1098(sec) if rel else None
        t_cb = t_at if rel else t0                       # 1098 : le crash (et le boom) du round, à l'atterrissage
        if sec.get('crash') and t_cb is not None:
            P['perc'].poser(t_cb, crash(), 0.5)
        if sec.get('boom') and t_cb is not None:
            P['fx'].poser(t_cb, boom(), 0.85)
            P['taiko'].poser(t_cb, taikos[0], 0.9)
        if sec.get('coupe'):                             # un raccord de la version courte : masqué (crash, impact, souffle inversé)
            P['perc'].poser(t0, crash(), 0.45)
            P['fx'].poser(t0, boom(0.5), 0.55)
            P['fx'].poser(t0 - 0.3, _f_inverse(crash(), 0.3, sr), 0.3)
        if g in ('accroche', 'round', 'drop', 'carte'):
            if rel:                                      # 1098 : la relance, puis le round sur le temps (inchangé)
                relance(si, sec, int(min(3, rel)), t_at)
                if t_at is not None and t_at < t1 - 1e-6:
                    groove_apres(si, sec, t_at)
            else:
                groove(si, sec)
        elif g == 'transition' and sec.get('fin_quart') and L >= 0.3:   # 1098 : sous le stinger
            fin_quart(si, sec)
        elif L < 0.3 and g != 'fin':                     # un bout de section trop court (version courte) : la basse seule
            P['basse'].poser(t0, _m_basse(sr, 40, min(0.3, L + 0.05), 0, g0), 0.6)
        elif g == 'montee' or (g == 'transition' and sec.get('montee')):
            montee(si, sec)
        elif g == 'transition':
            P['fx'].poser(t0, _f_chute(R(si, 12), sr, min(0.9, L + 0.2)), 0.42)
            d = min(L, 0.7)
            P['fx'].poser(t1 - d, _f_inverse(crash(), d, sr), 0.4)
            a0 = sec['ancre']
            k = max(0, int(np.ceil((t0 - a0) / s16 - 1e-6)))
            while a0 + k * s16 < t1 - 0.12:              # le roulement de taiko (croches qui montent)
                tk = a0 + k * s16
                if k % 2 == 0:
                    P['taiko'].poser(tk, taikos[(k // 2) % 3], 0.35 + 0.35 * (tk - t0) / max(0.1, L), 0.3 * (-1) ** k)
                k += 1
            P['basse'].poser(t0, _m_basse(sr, 40, min(0.5, L), 0, g0), 0.7)
            vol.extend([(t0, (sec['E'] - 4) * 2.2 - 1), (t1 - 1e-4, (sec['E'] - 4) * 2.2 - 1)])
            fc_bus.extend([(t0, 20000), (t1 - 1e-4, 2400)])
        elif g == 'pause':
            d = min(0.45, 0.6 * L)
            arrets.append((t0, d))
            silences_m.append((t0 + d, t1))
            P['fx'].poser(t1 - (L - 0.1), _f_inverse(crash(), L - 0.1, sr), 0.45)
            P['fx'].poser(t1 - 0.8 * L, _f_montee_bruit(R(si, 13), sr, 0.8 * L), 0.3)
            fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])
        elif g in ('break', 'super'):                    # le break : orgue grave tenu, battements de taiko (la boule de feu : très bas)
            niv = 0.6 if g == 'break' else NIVEAU_SUPER_1095
            vv = (40, 47, 52)
            P['orgue'].poser(t0, sum(_m_orgue(sr, m, L + 0.05, 0.0, 0.3, g0) for m in vv) / 2.0, 0.55 * niv)
            notes808.append((t0, L, 28, False, 0.8 * niv, 0))
            tb = t0 + 0.05
            while tb < t1 - 0.1:
                P['taiko'].poser(tb, taikos[2], 0.45 * niv)
                tb += 2 * 60.0 / BPM_1095
            if g == 'break':
                d = min(0.8, L)
                P['fx'].poser(t1 - d, _f_inverse(crash(), d, sr), 0.4)
            fc_bus.extend([(t0, 900 if g == 'break' else 20000), (t1 - 1e-4, 900 if g == 'break' else 20000)])
        elif g == 'tension':                             # 1097 : le silence tendu avant le coup final (la musique coupe net)
            silences_m.append((t0, t1))
        elif g == 'finish':                              # 1097 : le stinger du K.O., puis une nappe grave qui attend la fanfare
            ts_ = sec.get('stinger', t0)
            for a_, b_, g_ in finish_musique_1097(sr, ts_, t1, g0):
                P[a_].poser(b_[0], b_[1], g_)
            notes808.append((ts_, min(1.6, max(0.2, t1 - ts_)), 28, False, 0.9, 0))
            kicks.append(ts_)
            vol.extend([(t0, 0.0), (t1 - 1e-4, 0.0)])
            fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])
        elif g == 'fanfare':                             # 1097 : la fanfare de victoire, courte et originale
            for a_, b_, g_ in fanfare_1097(sr, t0, t1, g0):
                P[a_].poser(b_[0], b_[1], g_)
            k_ = 0
            while t0 + k_ * 4 * s16 < t1 - 0.05:         # la grosse caisse sur chaque temps (sidechain)
                kicks.append(t0 + k_ * 4 * s16)
                P['kick'].poser(t0 + k_ * 4 * s16, kick, 0.9)
                if k_ % 2 == 1:
                    P['claps'].poser(t0 + k_ * 4 * s16, claps[k_ % 3], 0.6)
                k_ += 1
            notes808.append((t0, max(0.2, t1 - t0), 28, False, 0.8, 0))
            vol.extend([(t0, -0.5), (t1 - 1e-4, -0.5)])
            fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])
        elif g == 'silence':
            silences_m.append((t0, t1))
            k_ = int(L * sr)
            u = np.arange(k_) / max(1, k_)
            gr_ = _f_norm(_s_filtre(R(si, 14).standard_normal(k_), sr, lo=25, hi=90)) * u ** 1.2
            P['fx'].poser(t0, gr_, 0.6)
            d = min(L, 1.0)
            P['fx'].poser(t1 - d, _f_inverse(crash(), d, sr), 0.55)
            P['fx'].poser(t0, _f_montee_ton(sr, L, 98.0), 0.12)
            fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])
        elif g == 'fin':
            kicks.append(t0)
            P['kick'].poser(t0, kick, 1.0)
            P['perc'].poser(t0, hit(52, 1.6), 0.8)
            P['taiko'].poser(t0, taikos[0], 0.9)
            P['guitare'].poser(t0, _m_guitare(sr, 40, min(L, 2.0), False, g0), 0.7)
            P['orgue'].poser(t0, sum(_m_orgue(sr, m, min(L, 1.8), 0.8, 0.6, g0) for m in (52, 55, 59)) / 2.2, 0.5)
            notes808.append((t0, min(L, 2.2), 28, False, 0.9, 0))
            vol.extend([(t0, 0.0), (t1 - 1e-4, 0.0)])
            fc_bus.extend([(t0, 20000), (t1 - 1e-4, 20000)])
    # rendu, sidechain, effets, mélange
    sub = _rendre_808(notes808, n, sr)
    sc = _s_pompe(kicks, n, sr, 0.55, 0.1)
    basse = P['basse'].x * (0.65 + 0.35 * sc)[:, None]
    orgue = P['orgue'].x * (0.8 + 0.2 * sc)[:, None]
    guit = P['guitare'].x * (0.75 + 0.25 * sc)[:, None]
    cuiv = P['cuivres'].x * (0.85 + 0.15 * sc)[:, None]
    synth = P['synthe'].x * (0.6 + 0.4 * sc)[:, None]
    echo = _s_pingpong(orgue + synth * 0.5, 3 * s16, 0.35, sr, 4)
    # (l'équilibre : le grave — grosse caisse, 808, taiko — ne doit pas écraser l'orgue, les cuivres, la guitare et les
    # claps, qui portent l'identité du morceau ; mesuré sur la démo : chaque famille pèse dans sa bande)
    sec_ = (P['kick'].x * 0.7 + P['caisse'].x * 0.9 + P['claps'].x * 1.4 + P['charley'].x * 0.6 + P['perc'].x * 0.55
            + P['taiko'].x * 0.5 + basse * 0.6 + _s_stereo(sub * sc) * 0.35 + orgue * 1.6 + guit * 0.9 + cuiv * 2.2
            + synth * 0.9 + echo * 0.25)
    envoi = P['caisse'].x * 0.3 + P['claps'].x * 0.35 + orgue * 0.25 + cuiv * 0.35 + P['taiko'].x * 0.25 + P['perc'].x * 0.12 + guit * 0.08
    for arr in (sec_, envoi):                            # arrêts de bande, silences (avant la réverbe : la queue sonne encore)
        for t0, d in arrets:
            _s_arret_bande(arr, int(t0 * sr), int(d * sr))
    if silences_m:
        tt = np.arange(n) / sr
        m = np.ones(n)
        for a, b in silences_m:
            f_ = FONDU_1088 * 1.25
            m = np.minimum(m, np.interp(tt, [a - f_, a, b - f_, b], [1.0, 0.0, 0.0, 1.0], left=1.0, right=1.0))
        sec_ *= m[:, None]
        envoi *= m[:, None]
    ir = _s_ir(1.7, sr, R(98), sombre=0.45)
    fx = P['fx'].x
    if coupes_fq:                                        # 1098 : la musique se tait sous le stinger de fin de round
        tt = np.arange(n) / sr                           # (les queues des booms et des souffles du round aussi)
        m = np.ones(n)
        for a, b in coupes_fq:
            m = np.minimum(m, np.interp(tt, [a, a + COUPE_1098, b - 0.004, b], [1.0, 0.0, 0.0, 1.0], left=1.0, right=1.0))
        sec_ *= m[:, None]
        envoi *= m[:, None]
        fx = fx * m[:, None]
    humide = _s_conv(envoi + fx * 0.22, ir)
    coeur = (sec_ + humide * 0.5) * (10 ** (_s_courbe(vol, n, sr, 0.0, lisse=0.05) / 20))[:, None]
    fcb = _s_courbe(fc_bus, n, sr, 20000, log=True, lisse=0.03)
    if float(fcb.min()) < 17000:
        coeur = _s_filtre_var(coeur, fcb, sr, 'pb', ordre=2)
    # la musique se creuse sous chaque coup (−9 dB, 5 ms avant → relâche 0,18 s) et se tait pendant le hit-stop
    # 1097 (20/12/2026, Lucas : « pas assez combat ») : les coups PASSENT DEVANT la musique — creux plus marqué
    # (DUCK_1097 : −11 dB) TENU 120 ms après le coup, puis relâché (τ 50 ms)
    gi = np.zeros(n)
    if len(imp):
        k1, kh, k2 = int(0.005 * sr), int(DUCK_1097['tenue'] * sr), int(0.22 * sr)
        forme = np.concatenate([np.sin(np.linspace(0, np.pi / 2, k1)) ** 2, np.ones(kh), np.exp(-np.arange(k2) / (DUCK_1097['relache'] * sr))])
        for t in imp:
            i = int(t * sr) - k1
            a_, b_ = max(0, i), min(n, i + k1 + k2)
            if b_ > a_:
                gi[a_:b_] = np.maximum(gi[a_:b_], forme[a_ - i:b_ - i])
    mus = coeur * (1 - DUCK_1097['prof'] * gi)[:, None] + fx * (0.8 * (1 - 0.8 * gi))[:, None]
    mus = mus * porte_hitstop_1095(silences, n, sr, plancher=0.03)[:, None]
    mus = _s_filtre(mus, sr, lo=30, ordre=2)
    p = (mus ** 2).mean(axis=1)
    lv = 10 * np.log10(np.maximum(_s_moy(p, int(0.4 * sr)), 1e-12))
    seuil = float(np.percentile(lv[p > 1e-9], 90)) - 3 if (p > 1e-9).any() else -30
    return _s_comp(mus, sr, seuil, 1.5, 0.01, 0.15)


def porte_hitstop_1095(silences, n, sr, plancher=0.03, rampe=0.002):
    """1095 : le gain du HIT-STOP sonore (n,) : plancher (−30 dB par défaut) de t − durée à t (rampes de 2 ms, la remontée
    finit À l'instant du coup), 1 ailleurs."""
    import numpy as np
    g = np.ones(n)
    k = max(1, int(rampe * sr))
    for t, d in silences or ():
        if d <= 0:
            continue
        i0, i1 = int(round((t - d) * sr)), int(round(t * sr))
        a, b = max(0, i0), min(n, i1)
        if b <= a:
            continue
        u = np.arange(a, b)
        w = np.minimum(1, np.minimum((u - i0) / k, (i1 - u) / k))
        g[a:b] = np.minimum(g[a:b], 1 - (1 - plancher) * np.clip(w, 0, 1))
    return g


def _rng_coup(g0, *k):
    import numpy as np
    return np.random.default_rng([int(g0) % (2 ** 32), 1088] + [int(v) % (2 ** 32) for v in k])


def _f_coup_1088(rng, sr, genre, variante, p):
    """Le coup (mono) au moment de l'impact, selon le type et la variante ; p : facteur de hauteur du coup."""
    if genre == '2':
        if variante == 'crochet':
            return _f_mix(_f_corps(sr, 135 * p, 46 * p, 0.34, 0.095, 3.0, 0.035), 1.15, _f_claque(rng, sr, 650 * p, 2300 * p, 0.022), 0.55,
                          _f_transitoire(rng, sr, 2800), 1.2, _f_queue(rng, sr, 0.35, 0.07, 1200), 0.25)
        if variante == 'pied':
            return _f_mix(_f_corps(sr, 150 * p, 52 * p, 0.28, 0.075, 2.5), 0.9, _f_claque(rng, sr, 1500 * p, 5200 * p, 0.016), 1.1,
                          _f_transitoire(rng, sr, 3500), 1.3, _f_queue(rng, sr, 0.3, 0.06, 1500), 0.25)
        return _f_mix(_f_corps(sr, 175 * p, 60 * p, 0.22, 0.06, 2.4), 1.0, _f_claque(rng, sr, 1100 * p, 3600 * p, 0.012), 0.55,
                      _f_transitoire(rng, sr, 3000), 1.4, _f_queue(rng, sr, 0.25, 0.05, 1400), 0.2)
    if genre == '3':                                     # l'explosion du projectile, et ses débris
        import numpy as np
        k = int(0.7 * sr)
        imp = np.zeros(k)
        pos = (rng.exponential(0.18, 40) * sr).astype(int)
        pos = pos[pos < k]
        imp[pos] = rng.uniform(0.3, 1.0, len(pos)) * (-1) ** np.arange(len(pos))
        debris = _f_norm(np.convolve(imp, _s_filtre(rng.standard_normal(240), sr, lo=1500) * np.exp(-np.arange(240) / 40), 'same'))
        f0 = {'recul': 100, 'suspension': 125}.get(variante, 115) * p
        return _f_mix(_f_corps(sr, f0, 30 * p, 1.1, 0.22, 4.0, 0.06), 1.3, _f_queue(rng, sr, 1.0, 0.28, 2600), 0.85,
                      _f_transitoire(rng, sr, 2000), 1.5, _f_claque(rng, sr, 2500, 8000, 0.006, 0.05), 0.7, debris, 0.35)
    if genre == 'dunk':
        q = {'marteau': 0.88, 'envol': 1.08}.get(variante, 1.0) * p
        return _f_mix(_f_corps(sr, 100 * q, 28 * q, 1.0, 0.3, 4.2, 0.05), 1.4, _f_claque(rng, sr, 600 * q, 3000 * q, 0.03), 0.9,
                      _f_transitoire(rng, sr, 2200), 1.4, _f_cercle(rng, sr, q), 0.42, _f_panneau(rng, sr), 0.35)
    if genre == 'contre':
        x = _f_mix(_f_transitoire(rng, sr, 2000, 0.0015), 1.2, _f_claque(rng, sr, 1000 * p, 5000 * p, 0.008), 1.2,
                   _f_corps(sr, 260 * p, 130 * p, 0.09, 0.022, 2.0, 0.01), 0.6)
        return x
    import numpy as np                                   # lancer franc : une étincelle
    # 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») : l'étincelle n'est plus une note FM aiguë (1,8 à
    # 2,4 kHz tenus) mais un CRÉPITEMENT : un éclat de bruit et trois petits grésillements, sur le même petit corps grave
    lo = (1800 if variante == 'paume' else 2400) * p
    pt = _f_mix(_f_claque(rng, sr, lo, 8000, 0.012, 0.08), 0.7, _f_corps(sr, 210 * p, 95 * p, 0.1, 0.03, 1.5), 0.5,
                _f_transitoire(rng, sr, 3500, 0.003), 1.1)
    for j in range(3):
        d0 = int(rng.uniform(0.02, 0.09) * sr)
        tk = _f_claque(rng, sr, rng.uniform(2500, 4000), 9000, 0.004, 0.03) * 0.25
        pt = _f_mix(pt, 1.0, np.concatenate([np.zeros(d0), tk]), 1.0)
    return pt


def _f_cercle(rng, sr, p=1.0):
    """La vibration du cercle métallique (partiels inharmoniques, battements)."""
    import numpy as np
    t = _f_t(sr, 1.0)
    x = np.zeros(len(t))
    for f, a, tau in ((410, 1.0, 0.9), (1130, 0.7, 0.6), (2050, 0.5, 0.45), (3240, 0.35, 0.3), (4410, 0.25, 0.25)):
        f *= p
        if f >= PLAFOND_TONAL_1093:                      # 1093 : les partiels aigus ne tiennent plus (choc bref, pas de note)
            tau = TAU_AIGU_1093
        x += a * (np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) + np.sin(2 * np.pi * (f + 1.7) * t)) * np.exp(-t / tau)
    return _f_norm(x * np.minimum(1, t / 0.001))


def _f_panneau(rng, sr):
    """Le panneau qui tremble après le dunk."""
    import numpy as np
    t = _f_t(sr, 0.4)
    b = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=120, hi=1500))
    return _f_mix(b * np.abs(np.sin(2 * np.pi * 22 * t)) ** 3 * np.exp(-t / 0.12), 0.6, _f_corps(sr, 90, 60, 0.2, 0.05), 0.5)


def _f_charge(rng, sr, d, f0, f1):
    """La charge du projectile. 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») : plus de tonalité FM qui
    monte (une note aiguë jusqu'à 3,5 kHz) : un GRONDEMENT GRAVE qui monte (sinus de f0/4 à f1/6, toujours sous 200 Hz)
    et un SOUFFLE de bruit dont le filtre s'ouvre (250 Hz → 4 kHz, sans résonance), trémolo qui accélère."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    f = min(f0 / 4, 70.0) * (min(f1 / 6, 190.0) / min(f0 / 4, 70.0)) ** (u ** 1.3)
    ph = 2 * np.pi * np.cumsum(f) / sr
    gr = np.tanh(1.6 * (np.sin(ph) + 0.3 * np.sin(2 * ph))) * (0.8 + 0.2 * _s_bruit_lent(rng, k, sr, 9))
    trem = 0.65 + 0.35 * np.sin(2 * np.pi * np.cumsum(6 + 26 * u) / sr)
    souffle = _f_norm(_s_filtre_var(rng.standard_normal(k), 250 * 16 ** (u ** 1.4), sr, 'pb', ordre=2, nfft=1024, pas=256))
    return _f_norm((gr * 0.8 + 0.6 * souffle * trem) * u ** 1.6 * np.minimum(1, (1 - u) * k / (0.01 * sr)))


def _f_vol(rng, sr, d):
    """Le projectile qui traverse (Doppler : la bande et la tonalité descendent)."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    b = _f_norm(_s_filtre_var(rng.standard_normal(k), 3200 * (900 / 3200) ** u, sr, 'bande', larg=1.2, nfft=512, pas=128))
    s = np.sin(2 * np.pi * np.cumsum(700 * 0.5 ** u) / sr)          # 1093 : 1 400 → 700 Hz (sous 1,5 kHz)
    return (b + 0.3 * s) * np.sin(np.pi * np.minimum(1, u * 1.05)) ** 0.8


def _f_crissement(rng, sr):
    """Le pas sur le parquet. 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. Il faut mettre autre chose. »)
    — c'était LE « sifflet » qu'on entendait : une sinusoïde de 1,8 à 3,2 kHz et ses harmoniques, 80 à 180 ms. Maintenant
    un FROTTEMENT DE SEMELLE bruité, sans hauteur (« scrrr ») : un train irrégulier de micro-accroches (accroche-glisse du
    caoutchouc, intervalles tirés au hasard : aucune périodicité donc aucune note) dans une bande large 0,9–6 kHz, sur un
    souffle de frottement ; court (50 à 110 ms) et discret (crête 0,6)."""
    import numpy as np
    d = rng.uniform(0.05, 0.11)
    k = max(64, int(d * sr))
    t = np.arange(k) / sr
    imp = np.zeros(k)
    pos, i = [], 0
    while True:                                          # les accroches : 2 à 9 ms d'écart, jamais régulières
        i += int(rng.uniform(0.002, 0.009) * sr)
        if i >= k:
            break
        pos.append(i)
    imp[pos] = rng.uniform(0.4, 1.0, len(pos)) * np.where(rng.random(len(pos)) < 0.5, -1.0, 1.0)
    grain = np.convolve(imp, rng.standard_normal(int(0.0015 * sr)) * np.exp(-np.arange(int(0.0015 * sr)) / (0.0004 * sr)), 'same')
    lit = _s_filtre(rng.standard_normal(k), sr, lo=900, hi=6000)
    x = _s_filtre(_f_norm(grain) + 0.45 * _f_norm(lit), sr, lo=900, hi=6000)
    return _f_norm(x * np.minimum(1, t / 0.006) * np.minimum(1, (d - t) / 0.025)) * 0.6


def _f_rebond(rng, sr):
    """Un rebond de ballon sur le parquet."""
    return _f_mix(_f_corps(sr, 125, 95, 0.14, 0.03, 1.4, 0.01), 1.0, _f_fm(sr, rng.uniform(650, 900), 0.06, 1.0, 0.0, 1, 0.012), 0.35,
                  _f_claque(rng, sr, 300, 2000, 0.006, 0.04), 0.4)


def _f_filet(rng, sr):
    """Le « swish » du filet : un claquement de mailles puis un souffle aigu."""
    import numpy as np
    t = _f_t(sr, 0.35)
    s = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=2500, hi=9000)) * np.minimum(1, t / 0.03) * np.exp(-t / 0.08)
    return _f_mix(s, 1.0, _f_claque(rng, sr, 1500, 4000, 0.004, 0.03), 0.5)


def _f_buzzer(sr, d):
    """Le buzzer de la salle : deux carrés (bande limitée) filtrés comme un pavillon, un peu rugueux. 1094 : plus posé
    (remplacé par la corne de salle, _f_corne_1094) ; gardé comme étalon d'un son tonal aigu (test 1093)."""
    import numpy as np
    t = _f_t(sr, d)
    carre = lambda f: _s_scie(np.full(len(t), f), sr, 0.0) - _s_scie(np.full(len(t), f), sr, 0.5)   # noqa: E731
    x = carre(247) * 0.6 + carre(370) * 0.4
    x = _s_filtre(x, sr, lo=350, hi=3500) * (1 + 0.04 * np.sin(2 * np.pi * 50 * t))
    x = np.tanh(1.5 * _f_norm(x)) * np.minimum(1, t / 0.008) * np.minimum(1, (d - t) / 0.04)
    return x


# 1094 (19/12/2026, Lucas : « Il faut changer le buzzer à chaque fin de quart-temps et à la fin du match. ») — LA CORNE DE
# SALLE. L'ancien buzzer (deux carrés à 247 et 370 Hz) sonnait comme un réveil. Une vraie corne de salle : un accord grave
# de plusieurs anches (scies et impulsions à bande limitée, trois voix désaccordées de quelques cents par note : le
# battement épais d'un klaxon), une attaque nette (le son « s'arrache » : la hauteur monte de 4 % en 35 ms), les deux
# FORMANTS du pavillon (≈ 480 et 1 050 Hz) et sa coupure du grave, une saturation légère (le moteur de la corne), une
# rugosité à 60 Hz (le vibreur) ; puis TOUT ce qui est tonal est coupé au-dessus de 1,45 kHz (aucune note aiguë soutenue :
# PLAFOND_TONAL_1093), et l'éclat de la corne au-dessus est un BRUIT modulé par l'onde de la corne (une rugosité, pas une
# note). Fin de quart : 0,9 s, accord la♯2–ré3 (≈ 233 et 293 Hz) légèrement varié d'un quart à l'autre (hauteur ±1 %,
# formants, durée ±0,04 s). Fin du match : la CORNE FINALE, plus grave (fa2–la2–do3, ≈ 175, 220 et 262 Hz, une voix
# d'octave grave en plus), plus longue (1,8 s), qui fléchit à la fin, suivie de la clameur de la salle (foule_son).
CORNE_1094 = {'quart': {'d': 0.9, 'notes': (233.1, 293.7), 'gains': (1.0, 0.8)},
              'finale': {'d': 1.8, 'notes': (174.6, 220.0, 261.6, 87.3), 'gains': (1.0, 0.8, 0.55, 0.45)},
              'variation': ((0.0, 0.0, 0.0), (0.008, 25.0, 0.03), (-0.006, -20.0, -0.02), (0.004, 12.0, 0.04), (-0.01, -30.0, 0.0)),
              'coupure': 1450.0}


def duree_corne_1094(q, n_rounds):
    """1094 : la durée de la corne de la fin du quart q (la finale au dernier quart : 1,8 s)."""
    if q >= n_rounds:
        return CORNE_1094['finale']['d']
    return CORNE_1094['quart']['d'] + CORNE_1094['variation'][(q - 1) % len(CORNE_1094['variation'])][2]


def _f_corne_1094(rng, sr, finale=False, q=1):
    """1094 : la corne de salle (mono, crête 1) — fin de quart (q : la variation du quart) ou finale (règle ci-dessus)."""
    import numpy as np
    C = CORNE_1094['finale' if finale else 'quart']
    dv, fv, _ = (0.0, 0.0, 0.0) if finale else CORNE_1094['variation'][(q - 1) % len(CORNE_1094['variation'])]
    d = duree_corne_1094(99 if finale else q, 99 if finale else q + 1)
    n = int(d * sr)
    t = np.arange(n) / sr
    u = t / d
    hauteur = (1 + dv) * (1 - 0.04 * np.exp(-t / 0.012))                     # l'attaque qui « s'arrache »
    if finale:
        hauteur = hauteur * (1 - 0.022 * _lisse_np(np.clip((u - 0.72) / 0.28, 0, 1)))   # la corne finale fléchit
    x = np.zeros(n)
    for f0, g in zip(C['notes'], C['gains']):
        for cents, w in ((-9.0, 0.8), (0.0, 1.0), (7.0, 0.8)):
            f = f0 * 2 ** (cents / 1200) * hauteur * (1 + 0.0015 * np.sin(2 * np.pi * rng.uniform(4.5, 6.5) * t + rng.uniform(0, 6.28)))
            ph = rng.uniform(0, 1)
            scie = _s_scie(f, sr, ph)
            impulsion = scie - _s_scie(f, sr, (ph + 0.32) % 1.0)              # une impulsion de rapport 0,32 (anche)
            x += g * w * (0.6 * scie + 0.4 * impulsion)
    # le pavillon : coupure du grave, deux formants, puis le moteur (saturation légère) et le vibreur (60 Hz)
    N = _s_long(n + 4096)
    fr = np.maximum(np.fft.rfftfreq(N, 1.0 / sr), 1e-3)
    pav = (1 / np.sqrt(1 + (150.0 / fr) ** 4)) * (0.35 + np.exp(-0.5 * ((fr - (480 + fv)) / 120) ** 2)
                                                   + 0.7 * np.exp(-0.5 * ((fr - (1050 + 1.5 * fv)) / 170) ** 2))
    x = np.fft.irfft(np.fft.rfft(x, N) * pav, N)[:n]
    x = np.tanh(2.0 * _f_norm(x)) * (1 + 0.05 * np.sin(2 * np.pi * 60 * t))
    # tout le tonal sous 1,45 kHz (coupure douce de 1,25 à 1,45 kHz, rien au-dessus) ; l'éclat au-dessus : un bruit modulé
    fc = CORNE_1094['coupure']
    mur = np.clip((fc - fr) / 200.0, 0, 1) ** 2
    x = np.fft.irfft(np.fft.rfft(x, N) * mur, N)[:n]
    eclat = _s_filtre(rng.standard_normal(n), sr, lo=1700, hi=5200, ordre=3) * (np.abs(x) / (np.abs(x).max() + 1e-9))
    x = _f_norm(x) + 0.16 * _f_norm(eclat)
    env = np.minimum(1, t / 0.006) * np.minimum(1, (d - t) / (0.09 if finale else 0.05))
    return _f_norm(x * env)


def _lisse_np(u):
    return u * u * (3 - 2 * u)


# 1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») — LA FIN DE ROUND (fins des quarts 1
# à 3 ; la fin du match, la corne finale et le K.O. de 1097 ne changent pas). Ce qu'on entendait (la corne la♯2–ré3, qui
# frottait avec le mi mineur de la musique, la chute, le crash inversé et le roulement de taiko, puis le round qui
# repartait sous le bandeau) est remplacé par un moment écrit comme une fin de round de jeu de combat dans une salle de
# basket, ORIGINAL et synthétisé ici (numpy seul) :
#   1. le STINGER (effets, à la sirène t_fin : stinger_1098) — un ROULEMENT de caisse claire court qui monte (6 coups en
#      triples croches, de plus en plus forts et clairs, fini une double croche avant la sirène), une DOUBLE FRAPPE DE
#      TAIKO (une double croche avant la sirène, puis sur la sirène), et SUR LA SIRÈNE un ACCORD ORCHESTRAL court de MI
#      MINEUR (cordes : ensemble de scies, mi 2 – si 2 – mi 3 – sol 3 – si 3 – mi 4 ; cuivres en quinte et octave, filtre
#      qui s'ouvre puis se referme), la TIMBALE (mi 2 qui plonge) et un BOOM grave ; la salle CRIE ET APPLAUDIT (foule_son).
#      ANTI-SIFFLET STRICT (c'est un effet) : tout le tonal est coupé au-dessus de 1,45 kHz (PLAFOND_TONAL_1093), l'éclat
#      au-dessus est un BRUIT modulé par l'onde de l'accord (le grain de l'archet et du cuivre, pas une note) ; chaque coup
#      du roulement a un bruit neuf (des copies identiques en rafale feraient un peigne de raies).
#   2. LA CORNE DE QUART est SUPPRIMÉE : le stinger porte le signal de fin (avec la sirène à l'image : cadre rouge,
#      « FIN DU ROUND ») et une corne, même courte, frottait avec l'accord (la♯ contre mi : un triton). La corne FINALE de
#      fin de match (1094) reste telle quelle.
#   3. la musique se TAIT sous le stinger (fondu de 60 ms après la sirène : les queues des notes du round s'effacent) ;
#      une PRISE d'élan sur le dernier temps avant le bandeau (caisse claire, taiko au plus fort) ;
#   4. pendant le BANDEAU « ROUND N » : la RELANCE (dans musique : RELANCE_1098, atterrissage_1098), UNE MESURE calée sur la grille
#      du round (ancrée à l'apparition du bandeau, 156 BPM) — batterie et basse slap qui reprennent, RIFF D'ORGUE DE STADE
#      MONTANT (original), guitare saturée en montée (Q2→Q3, Q3→Q4), taiko (Q3→Q4), souffle qui monte ; puis CRASH et
#      départ du round SUR LE TEMPS (le premier temps de la deuxième mesure : la suite du round est inchangée, note pour
#      note). De plus en plus intense : Q1→Q2 (batterie, basse, orgue), Q2→Q3 (+ guitare étouffée, charleston en doubles
#      croches, stab de cuivres), Q3→Q4 (+ galop de guitare, taiko, roulement en triples croches, hit orchestral).
STINGER_1098 = {'avance': 4, 'roulement': 6, 'taikos': (3, 4), 'accord': (40, 47, 52, 55, 59, 64), 'cuivres': (52, 59, 64),
                'timbale': 40, 'gain': 1.3, 'foule': (1.5, 0.8, 1.7, 240, 0.55)}   # (en doubles croches de la grille à 156 BPM)


def _f_caisse_1098(rng, sr, v=1.0):
    """1098 : un coup de caisse claire du roulement (mono) : la peau (185 et 290 Hz, sous 1,5 kHz) et le timbre (BRUIT
    1,5–9 kHz, plus clair quand le roulement monte : v) ; un bruit neuf à chaque coup."""
    import numpy as np
    t = _f_t(sr, 0.14)
    peau = (0.6 * np.sin(2 * np.pi * 185 * t) + 0.35 * np.sin(2 * np.pi * 290 * t + 1.0)) * np.exp(-t / 0.03)
    fils = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=1500, hi=5000 + 4000 * v)) * np.exp(-t / (0.03 + 0.03 * v)) * 0.85
    x = (peau + fils) * np.minimum(1, t / 0.0005) * np.minimum(1, (len(t) - np.arange(len(t))) / (0.01 * sr))
    return np.tanh(1.4 * x) / np.tanh(1.4)


def _f_accord_1098(rng, sr, d=0.8):
    """1098 : l'accord orchestral court de mi mineur (stéréo, crête 1) — cordes, cuivres, timbale ; tout le tonal sous
    1,45 kHz, l'éclat au-dessus en bruit modulé (règle avant STINGER_1098)."""
    import numpy as np
    C = STINGER_1098
    n = max(64, int(d * sr))
    t = np.arange(n) / sr
    N = _s_long(n + 4096)
    fr = np.fft.rfftfreq(N, 1.0 / sr)
    mur = np.clip((PLAFOND_TONAL_1093 - fr) / 250.0, 0, 1) ** 2
    out = np.zeros((n, 2))
    for c in (0, 1):
        cordes = np.zeros(n)
        for m in C['accord']:
            for cents in (-12.0, -4.0, 5.0, 11.0):
                cordes += _s_scie(np.full(n, _hz2(m) * 2 ** ((cents + (3 if c else -3)) / 1200)), sr, rng.random())
        cordes = _m_filtre_mix(cordes, sr, 3200, 1100, np.exp(-t / 0.1))
        cuiv = np.zeros(n)
        for m in C['cuivres']:
            for cents in (-8.0, 0.0, 7.0):
                cuiv += _s_scie(np.full(n, _hz2(m) * 2 ** (cents / 1200)), sr, rng.random())
        cuiv = _m_filtre_mix(cuiv, sr, 2800, 650, np.minimum(1, t / 0.012) * np.exp(-t / 0.13))
        x = np.tanh(0.5 * cordes / len(C['accord'])) + 0.85 * np.tanh(0.6 * cuiv / len(C['cuivres']))
        x = np.fft.irfft(np.fft.rfft(x, N) * mur, N)[:n]                  # rien de tonal au-dessus de 1,45 kHz
        eclat = _s_filtre(rng.standard_normal(n), sr, lo=1700, hi=6000, ordre=3) * (np.abs(x) / (np.abs(x).max() + 1e-9))
        out[:, c] = _f_norm(x) + 0.14 * _f_norm(eclat)
    env = _m_env(n, sr, 0.004, 0.2, 0.2, min(0.15, d / 4))
    f_t = _hz2(C['timbale']) * (1 + 0.15 * np.exp(-t / 0.02))
    timbale = np.sin(2 * np.pi * np.cumsum(f_t) / sr) * np.exp(-t / 0.4) * np.minimum(1, (n - np.arange(n)) / (0.05 * sr))
    maillet = _f_norm(_s_filtre(rng.standard_normal(n), sr, lo=60, hi=900)) * np.exp(-t / 0.012) * 0.4
    return _f_norm(out * env[:, None] + (0.75 * timbale + maillet)[:, None])


def stinger_1098(rng, sr, d_accord=0.8):
    """1098 : le stinger de fin de round (stéréo, crête 1) et son avance (s) : x[0] tombe à t_fin − avance, l'accord, la
    deuxième frappe de taiko et le boom À la sirène (règle avant STINGER_1098)."""
    import numpy as np
    C = STINGER_1098
    s16 = 60.0 / BPM_1095 / 4
    av = C['avance'] * s16
    P = _Piste(int((av + max(d_accord, 1.4) + 0.05) * sr), sr)
    nr = C['roulement']
    for k in range(nr):                                  # le roulement qui monte (triples croches)
        u = k / max(1, nr - 1)
        P.poser(k * s16 / 2, _f_caisse_1098(rng, sr, u), 0.3 + 0.6 * u, 0.15 * (-1) ** k)
    for j, st in enumerate(C['taikos']):                 # la double frappe de taiko (la seconde sur la sirène)
        P.poser(st * s16, _m_taiko(rng, sr, 1.0, 0.9), 0.75 if j == 0 else 1.0, (-0.2, 0.2)[j])
    P.poser(av, _f_accord_1098(rng, sr, d_accord), 1.0)
    P.poser(av, _f_boom(rng, sr, 1.4, 72), 0.7)
    x = P.x
    return x / (np.abs(x).max() + 1e-9), av


def stingers_1098(S, n, sr=48000):
    """1098 : la piste des stingers de fin de round (n, 2), à sec, déjà au gain des effets (STINGER_1098['gain']), et
    leurs instants [(t_fin, avance)] — un par fin de quart 1 à 3, l'accord sur la sirène (règle avant STINGER_1098)."""
    g0 = graine(S['id']) + 1088
    B, sirenes = _Piste(n, sr), []
    R_ = S['rounds']
    for j, r in enumerate(R_[:-1]):
        ecart = R_[j + 1]['t0'] - r['t_fin']
        x, av = stinger_1098(_rng_coup(g0, 1098, r['q']), sr, min(0.9, max(0.45, ecart + 0.1)))
        B.poser(r['t_fin'] - av, x, STINGER_1098['gain'])
        sirenes.append((r['t_fin'], av))
    return B.x, sirenes


def part_stingers_1098(S, n, sr=48000):
    """1098 : la part des stingers dans le résultat d'effets_son (même réverbe, même porte du hit-stop : effets_son est
    linéaire en elle) → {'x': (n, 2), 'sirenes': [(t_fin, avance)]} — la version courte les rejoue entiers."""
    g0 = graine(S['id']) + 1088
    x, sirenes = stingers_1098(S, n, sr)
    ir = _s_ir(1.3, sr, _rng_coup(g0, 6), sombre=0.6)
    porte = porte_hitstop_1095(silences_son_1095(S), n, sr, plancher=0.0)
    return {'x': (x + _s_conv(x, ir) * 0.16) * porte[:, None], 'sirenes': sirenes}


def _f_sifflet(rng, sr, d=0.3):
    """Le sifflet de l'arbitre (la bille fait triller la note)."""
    import numpy as np
    t = _f_t(sr, d)
    tr = np.sin(2 * np.pi * 28 * t)
    x = np.sin(2 * np.pi * np.cumsum(3000 * (1 + 0.025 * tr)) / sr) * (0.7 + 0.3 * tr)
    x += _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=2500, hi=4500)) * 0.15
    return x * np.minimum(1, t / 0.015) * np.minimum(1, (d - t) / 0.04)


def _f_coeur(sr):
    return _f_mix(_s_filtre(_f_corps(sr, 62, 42, 0.18, 0.05, 2.0), sr, hi=220), 1.0,
                  _f_pad(_s_filtre(_f_corps(sr, 55, 38, 0.16, 0.045, 2.0), sr, hi=220), 0.13, sr), 0.7)


def _f_pad(x, d, sr):
    import numpy as np
    return np.concatenate([np.zeros(int(d * sr)), x])


def _f_ralentir(x, k=0.5):
    """Un son ralenti (plus long, plus grave) : lecture à la vitesse k."""
    import numpy as np
    m = int(len(x) / k)
    return np.interp(np.arange(m) * k, np.arange(len(x)), x)


# 1090 (19/12/2026, Lucas : « Il faut changer le bruit des coups et des paniers. Il faut retrouver les sons du basket. »)
# — LES BRUITAGES SONNENT BASKET D'ABORD. Toujours 100 % synthétisés ici (numpy seul, aucun échantillon, aucun fichier),
# déterministes (graine du match) et posés aux instants du montage (≤ 15 ms), avec la musique, la foule et le mixage de
# 1088 (≈ −15 LUFS intégrés, crête ≤ −2 dBFS, vraie crête ≤ −1 dB après l'AAC).
#   PANIER À 2 POINTS : le ballon qui part des doigts (petit « pop » de cuir, souffle du ballon qui tourne) puis, à
#     l'instant du panier, le « SWISH » du filet : claquement des mailles puis bruit filtré en bande qui GLISSE vers le
#     grave (150 à 250 ms), mailles qui frottent (modulation irrégulière), panoramique du côté du panier.
#   3 POINTS : le même départ, plus long : le ballon qui vole (souffle qui tourne et s'approche, du lâcher au panier),
#     un GROS swish (deux couches : le ballon dans le cercle, le filet qui fouette) + la clameur de la salle (foule).
#   DUNK : le CLAQUEMENT DU CERCLE (choc métallique bref puis résonance amortie, partiels INHARMONIQUES de 400 à
#     2 500 Hz qui battent), le PANNEAU qui vibre (grave qui tremble), le filet juste après.
#   CONTRE : le « SMACK » de la main sur le ballon (claque sèche + cuir), puis le ballon qui rebondit sur le parquet.
#   LANCER FRANC : un rebond de ballon avant le tir, puis un petit swish.
#   DRIBBLES : rebond réaliste (impact grave court, résonance du ballon gonflé vers 120–300 Hz, claquement du parquet),
#     posés sur les contacts au sol du dribble capté de la scène : pendant les bandeaux (sur le tempo) et dans le dribble
#     court avant chaque 3 points (TIR3_1090, mêmes fractions que la scène gl) ; un crissement de baskets au pivot.
#   Crissements de baskets sur les déplacements, buzzer de fin de quart, sifflet de début : ceux de 1088.
#   COMBAT : les impacts de 1088 restent un ACCENT DISCRET (−10 dB, IMPACT_COMBAT_1090), sauf le K.O. (inchangé).
TIR3_1090 = {'dribble': 0.30, 'pivot': 0.56, 'un': (0.75, 1.40), 'deux': (0.05, 1.40), 'seuil': 0.42}   # 1092 : remplacé par TIR3_1092
SOL_DRIBBLE_1090 = (0.5167, 1.2333)   # rebonds du dribble capté (DU_Dribble de algo/modeles/duel_mouvements.bin, en s)
IMPACT_COMBAT_1090 = 10 ** (-10 / 20)  # −10 dB sur les coups de poing / pied (accent discret), sauf le K.O.


def vol_1090(a):
    """La durée de vol du ballon (comme tempsAtt de la scène : 45 % de l'avant, entre 0,1 et 0,3 s)."""
    pre = max(0.08, a['t'] - a['t0'])
    return min(0.3, max(0.1, pre * 0.45))


def tir3_1090(a):
    """Les instants du dribble court et du pivot d'un 3 points (scène gl : tir3DuelG) → (rebonds, début du pivot).
    1092 : les phases de phases_tir3_1092 (0,5 s de dribble et 0,35 s de pivot quand la fenêtre le permet ; 1 rebond
    sinon) ; la tranche du dribble capté jouée : TIR3_1092 (deux rebonds si le dribble dure au moins « seuil »)."""
    A, B, _, _, deux = phases_tir3_1092(a)
    if B - A < 1e-6:                                     # 1092 : fenêtre trop courte, le tir directement (aucun rebond)
        return [], B
    tr = tranche_dribble_1092(B - A)
    reb = [A + (s - tr[0]) / (tr[1] - tr[0]) * (B - A) for s in SOL_DRIBBLE_1090 if tr[0] <= s <= tr[1]]
    return reb, B


def dribbleur_1090(S, r):
    """Qui dribble pendant le bandeau du quart r (scène gl : dribbleBandeauG) : le premier attaquant du quart.
    1092 : repéré par l'instant du coup (un 3 points peut commencer dans la fin du bandeau, fenetres_tir3_1092)."""
    for a in S['attaques']:
        if r['t_combat'] - 1e-6 <= a['t'] < r['t_fin']:
            return a['qui']
    return (r['q'] + 1) % 2


def debut_combat_1092(S, r):
    """1092 : l'instant où le combat du quart r commence vraiment : t_combat, ou plus tôt si son premier 3 points prend
    la fin du bandeau (les dribbles du bandeau s'arrêtent là, le dribble du 3 points prend la suite)."""
    t = r['t_combat']
    for a in S['attaques']:
        if r['t0'] <= a.get('t0', t) < t and a['t'] >= t - 1e-6:
            t = min(t, a['t0'])
    return t


def _f_rebond_1090(rng, sr, force=1.0):
    """Un rebond de ballon sur le parquet : impact grave court, résonance du ballon gonflé (120–300 Hz), claquement du
    parquet, un peu de « ping » du cuir."""
    import numpy as np
    t = _f_t(sr, 0.22)
    f0 = rng.uniform(150, 175)
    imp = np.sin(2 * np.pi * np.cumsum(f0 * 0.72 + f0 * 0.6 * np.exp(-t / 0.006)) / sr) * np.exp(-t / 0.028)
    res = sum(a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
              for f, a, tau in ((rng.uniform(205, 235), 0.55, 0.05), (rng.uniform(268, 296), 0.35, 0.035), (rng.uniform(125, 140), 0.3, 0.04)))
    parquet = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=700, hi=4200)) * np.exp(-t / 0.006)
    cuir = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=1800, hi=6000)) * np.exp(-t / 0.0025)
    x = 1.0 * imp + 0.7 * res + 0.55 * parquet + 0.35 * cuir
    return _f_norm(np.tanh(1.3 * x) * np.minimum(1, t / 0.0004)) * force


def _f_swish_1090(rng, sr, d=0.2, gros=False):
    """Le « swish » du filet : claquement des mailles, puis bruit filtré en bande dont le centre glisse vers le grave
    (d s, 150–250 ms ; gros : plus long, plus ample, le filet qui fouette en deuxième couche)."""
    import numpy as np
    k = int(d * sr)
    t = np.arange(k) / sr
    u = t / d
    f_hi, f_lo = (5200, 1900) if not gros else (4600, 1500)
    fc = f_hi * (f_lo / f_hi) ** (u ** 0.7)
    b = _f_norm(_s_filtre_var(rng.standard_normal(k), fc, sr, 'bande', larg=1.1, nfft=512, pas=128))
    mailles = 0.8 + 0.2 * np.clip(1 + _s_bruit_lent(rng, k, sr, 90) * 0.5, 0, 2)           # les mailles qui frottent
    env = np.minimum(1, t / 0.004) * np.exp(-t / (d * 0.42)) * np.minimum(1, 0.75 + t / 0.12)
    x = b * mailles * env * np.minimum(1, (k - np.arange(k)) / (0.02 * sr))
    snap = _f_norm(_s_filtre(rng.standard_normal(int(0.02 * sr)), sr, lo=3000, hi=9000)) * np.exp(-np.arange(int(0.02 * sr)) / sr / 0.0018)
    out = _f_mix(x, 1.0, snap, 0.9)
    if gros:                                                                            # le filet qui fouette
        d2 = 0.6 * d
        out = _f_mix(out, 1.0, _f_pad(_f_swish_1090(rng, sr, d2) * 0.55, 0.045, sr), 1.0,
                     _f_pad(_s_filtre(_f_corps(sr, 260, 190, 0.08, 0.025, 1.2), sr, lo=150), 0.0, sr), 0.25)
    return _f_norm(out)


def _f_lacher_1090(rng, sr):
    """Le ballon qui part des doigts : petit « pop » de cuir (grave court + claquement doux)."""
    import numpy as np
    t = _f_t(sr, 0.06)
    pop = np.sin(2 * np.pi * np.cumsum(240 + 160 * np.exp(-t / 0.004)) / sr) * np.exp(-t / 0.012)
    cuir = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=900, hi=3500)) * np.exp(-t / 0.004)
    return _f_norm(0.8 * pop + 0.5 * cuir)


def _f_vol_ballon_1090(rng, sr, d):
    """Le ballon qui vole et tourne (souffle doux qui s'approche, battement de la rotation ~11 Hz)."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    b = _f_norm(_s_filtre_var(rng.standard_normal(k), 700 * (1600 / 700) ** u, sr, 'bande', larg=1.4, nfft=512, pas=128))
    rot = 0.75 + 0.25 * np.sin(2 * np.pi * np.cumsum(np.full(k, rng.uniform(9, 13))) / sr)
    return b * rot * u ** 1.2 * np.minimum(1, (1 - u) * k / (0.012 * sr))


def _f_cercle_1090(rng, sr, force=1.0):
    """Le claquement du cercle : choc métallique bref, puis résonance amortie (partiels inharmoniques de 400 à 2 500 Hz,
    paires légèrement désaccordées qui battent), et le ressort du cercle (grave)."""
    import numpy as np
    t = _f_t(sr, 1.1)
    x = np.zeros(len(t))
    for f, a, tau in ((437, 1.0, 0.55), (689, 0.8, 0.42), (1013, 0.65, 0.34), (1427, 0.5, 0.26), (1871, 0.38, 0.2), (2390, 0.28, 0.15)):
        f *= rng.uniform(0.985, 1.015)
        if f >= PLAFOND_TONAL_1093:                      # 1093 : au-dessus de 1,5 kHz, le choc seulement (pas de note tenue)
            tau = TAU_AIGU_1093
        x += a * (np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) + 0.7 * np.sin(2 * np.pi * (f + rng.uniform(1.2, 3.0)) * t)) * np.exp(-t / tau)
    choc = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=1500, hi=7000)) * np.exp(-t / 0.004)
    ressort = np.sin(2 * np.pi * 112 * t) * np.exp(-t / 0.09) * np.minimum(1, t / 0.002)
    return _f_norm(_f_norm(x) * np.minimum(1, t / 0.0008) + 0.9 * choc + 0.45 * ressort) * force


def _f_panneau_1090(rng, sr):
    """Le panneau qui vibre après le dunk : coup sourd puis tremblement grave (battement ~20 Hz)."""
    import numpy as np
    t = _f_t(sr, 0.5)
    b = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=110, hi=1100))
    trem = np.abs(np.sin(2 * np.pi * rng.uniform(18, 23) * t)) ** 2
    sourd = np.sin(2 * np.pi * np.cumsum(95 + 60 * np.exp(-t / 0.01)) / sr) * np.exp(-t / 0.07)
    return _f_norm(b * trem * np.exp(-t / 0.15) * np.minimum(1, t / 0.003) + 0.8 * sourd)


def _f_smack_1090(rng, sr):
    """Le « smack » du contre : la paume qui claque sur le ballon (claque sèche + cuir + corps du ballon)."""
    import numpy as np
    t = _f_t(sr, 0.12)
    claque = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=1200, hi=6500)) * np.exp(-t / 0.0055)
    cuir = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=3500)) * np.exp(-t / 0.0015)
    corps = np.sin(2 * np.pi * np.cumsum(230 + 120 * np.exp(-t / 0.005)) / sr) * np.exp(-t / 0.03)
    return _f_norm(1.0 * claque + 0.6 * cuir + 0.55 * corps)


def sons_basket_1090(B, S, i, a, rc, pan, sr):
    """Pose les sons basket de l'attaque i sur la piste B (le panier, ou le contre) ; pan : côté du joueur touché."""
    import numpy as np
    g_, t = a['genre'], a['t']
    pre = max(0.08, t - a['t0'])
    if a.get('super'):                                   # 1093 : le super tir — le ballon lâché, puis le panier (gros swish)
        B.poser(t - SUPER_1093['vol'], _f_lacher_1090(rc, sr), 0.34, -pan * 0.6)
        B.poser(t, _f_swish_1090(rc, sr, float(rc.uniform(0.26, 0.3)), gros=True), 0.8, pan * 0.8)
        return
    if g_ == '2':
        tl = t - min(0.16, 0.8 * pre)
        B.poser(tl, _f_lacher_1090(rc, sr), 0.26, -pan * 0.6)
        B.poser(tl + 0.01, _f_vol_ballon_1090(rc, sr, t - tl - 0.02), 0.16, 0.0)
        if a['pts'] > 0:
            B.poser(t, _f_swish_1090(rc, sr, float(rc.uniform(0.17, 0.23))), 0.62, pan * 0.8)
    elif g_ == '3':
        vol = vol_1090(a)
        reb, tp = tir3_1090(a)
        for tr in reb:                                       # le dribble court capté, puis le pivot (crissement)
            B.poser(tr, _f_rebond_1090(rc, sr, 0.9), 0.4, -pan * 0.7)
        if phases_tir3_1092(a)[2] > tp:                      # 1092 : sans pivot (fenêtre trop courte), pas de crissement
            B.poser(tp, _f_crissement(rc, sr), 0.26, -pan * 0.9)
        B.poser(t - vol, _f_lacher_1090(rc, sr), 0.3, -pan * 0.6)
        fl = _f_vol_ballon_1090(rc, sr, vol - 0.012)
        B.poser(t - vol, _s_stereo(fl, np.linspace(-pan * 0.6, pan * 0.6, len(fl))), 0.3)
        B.poser(t, _f_swish_1090(rc, sr, float(rc.uniform(0.24, 0.28)), gros=True), 0.78, pan * 0.8)
    elif g_ == 'dunk':
        B.poser(t, _f_cercle_1090(rc, sr), 0.62, pan * 0.7)
        B.poser(t + 0.004, _f_panneau_1090(rc, sr), 0.42, pan * 0.5)
        B.poser(t + 0.03, _f_swish_1090(rc, sr, 0.19), 0.42, pan * 0.8)
    elif g_ == 'contre':
        B.poser(t, _f_smack_1090(rc, sr), 0.8, pan)
        tb = t + float(rc.uniform(0.26, 0.34))              # le ballon chassé retombe et rebondit
        B.poser(tb, _f_rebond_1090(rc, sr, 1.0), 0.45, pan * 1.2)
        B.poser(tb + 0.33, _f_rebond_1090(rc, sr, 0.6), 0.3, pan * 1.3)
    elif g_ == 'lf':
        B.poser(a['t0'], _f_rebond_1090(rc, sr, 0.85), 0.34, -pan * 0.5)
        if a['pts'] > 0:
            B.poser(t, _f_swish_1090(rc, sr, 0.16), 0.4, pan * 0.6)


def signature_1090(rc, sr, a):
    """Le son basket principal d'une attaque (mono), pour le ralenti : swish, cercle + panneau, smack."""
    g_ = a['genre']
    if g_ == 'dunk':
        return _f_mix(_f_cercle_1090(rc, sr), 1.0, _f_panneau_1090(rc, sr), 0.6, _f_pad(_f_swish_1090(rc, sr, 0.19), 0.03, sr), 0.6)
    if g_ == 'contre':
        return _f_smack_1090(rc, sr)
    return _f_swish_1090(rc, sr, 0.26 if g_ == '3' else 0.2, gros=(g_ == '3'))


# 1093 (19/12/2026, Lucas : « des super-pouvoirs sur une série de points ») — LE SON DU SUPER TIR (rien de tonal au-dessus
# de 1,5 kHz) : un GRONDEMENT GRAVE qui monte pendant la charge (sinus de 36 à 72 Hz saturé, bruit filtré sous 260 Hz qui
# s'ouvre), un SOUFFLE de bruit dont le filtre s'ouvre (300 Hz → 7 kHz), le lancer (souffle qui traverse, du tireur vers
# l'adversaire), le vol (rugissement de bruit grave), l'EXPLOSION sub-grave au contact (sub qui plonge, craquement large
# bande, débris, longue queue grave), puis les REBONDS DU BALLON GÉANT (le rebond du ballon joué 2,2 fois plus lent : plus
# grave, plus lourd), trois fois de plus en plus faibles.
def _f_grondement_1093(rng, sr, d):
    """Le grondement grave qui monte (mono) : sinus saturé 36 → 72 Hz + bruit sous 90 → 260 Hz, de plus en plus fort."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    ph = 2 * np.pi * np.cumsum(36 * 2 ** u) / sr
    sub = np.tanh(1.8 * np.sin(ph)) * (0.85 + 0.15 * _s_bruit_lent(rng, k, sr, 7))
    bruit = _f_norm(_s_filtre_var(rng.standard_normal(k), 90 * (260 / 90) ** u, sr, 'pb', ordre=2, nfft=1024, pas=256))
    return _f_norm((0.8 * sub + 0.7 * bruit) * u ** 1.4 * np.minimum(1, (1 - u) * k / (0.02 * sr)))


def _f_souffle_ouvert_1093(rng, sr, d, f0=300.0, f1=7000.0):
    """Un souffle de bruit dont le filtre passe-bas s'ouvre de f0 à f1 (sans résonance : aucune hauteur), crescendo."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    x = _s_filtre_var(rng.standard_normal(k), f0 * (f1 / f0) ** (u ** 1.6), sr, 'pb', ordre=2, nfft=1024, pas=256)
    return _f_norm(_f_norm(x) * u ** 1.8 * np.minimum(1, (1 - u) * k / (0.01 * sr)))


def _f_explosion_1093(rng, sr):
    """L'explosion du super tir (mono) : sub qui plonge, craquement large bande, débris, queue grave de 1,6 s."""
    import numpy as np
    k = int(0.9 * sr)
    imp = np.zeros(k)
    pos = (rng.exponential(0.22, 60) * sr).astype(int)
    pos = pos[pos < k]
    imp[pos] = rng.uniform(0.3, 1.0, len(pos)) * (-1) ** np.arange(len(pos))
    debris = _f_norm(np.convolve(imp, _s_filtre(rng.standard_normal(240), sr, lo=900) * np.exp(-np.arange(240) / 40), 'same'))
    return _f_mix(_f_boom(rng, sr, 2.4, 58), 1.25, _f_claque(rng, sr, 150, 9000, 0.045, 0.4), 0.95, _f_transitoire(rng, sr, 1500, 0.004), 1.0,
                  _f_queue(rng, sr, 1.6, 0.45, 700), 0.8, debris, 0.3)


# 1094 (19/12/2026, Lucas : « que le super pouvoir soit meilleur […] Ça peut être une balle de feu. ») — LE SON DE LA
# BOULE DE FEU (toujours rien de tonal au-dessus de 1,5 kHz) : l'EMBRASEMENT (« whoomp » : bruit dont le filtre s'ouvre puis
# se referme), le FEU QUI GRONDE pendant la charge (bruit grave filtré, modulé par des bouffées irrégulières de 3 à 9 Hz,
# qui s'ouvre de 280 à 950 Hz) avec ses CRÉPITEMENTS (micro-claquements bruités tirés au hasard, de plus en plus serrés),
# le grondement grave de 1093 dessous ; la PASSE DE FEU (un gros souffle) ; la boule qui traverse (feu et crépitements, du
# tireur vers l'adversaire) ; l'EXPLOSION sub-grave de 1093 avec une bouffée de feu ; puis le CRÉPITEMENT QUI S'ÉTEINT
# (1,6 s) et les braises. Plus de rebonds du ballon géant : le ballon a explosé.
FEU_1094 = {'poitrine': 0.2, 'embrase': 0.25, 'bras': 0.45}   # fractions de la charge (mêmes instants que la scène gl)


def _f_crepitement_1094(rng, sr, d, densite=(60.0, 160.0), decroit=False):
    """Des crépitements de feu (mono) : micro-claquements bruités (1,5–6 kHz, 1 à 4 ms) tirés au hasard, densité qui monte
    (ou qui s'éteint si decroit) — aucune périodicité, donc aucune note."""
    import numpy as np
    k = max(64, int(d * sr))
    x = np.zeros(k)
    t, i = 0.0, 0
    while True:
        u = t / d
        dens = densite[0] + (densite[1] - densite[0]) * ((1 - u) if decroit else u)
        t += rng.exponential(1.0 / max(1.0, dens))
        if t >= d:
            break
        i = int(t * sr)
        m = int(rng.uniform(0.001, 0.004) * sr)
        j = min(k, i + m)
        a = rng.uniform(0.25, 1.0) * (((1 - u) ** 1.5) if decroit else 1.0)
        x[i:j] += a * rng.standard_normal(j - i) * np.exp(-np.arange(j - i) / (0.25 * m + 1))
    return _f_norm(_s_filtre(x, sr, lo=1500, hi=6000))


def _f_feu_1094(rng, sr, d, f0=280.0, f1=950.0):
    """Le feu qui gronde (mono) : bruit filtré passe-bas qui s'ouvre de f0 à f1, modulé par des bouffées irrégulières."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    b = _s_filtre_var(rng.standard_normal(k), f0 * (f1 / f0) ** u, sr, 'pb', ordre=2, nfft=1024, pas=256)
    bouffees = np.clip(0.65 + 0.35 * _s_bruit_lent(rng, k, sr, 4.0) + 0.2 * _s_bruit_lent(rng, k, sr, 9.0), 0.15, 1.4)
    return _f_norm(_f_norm(b) * bouffees * np.minimum(1, u * k / (0.04 * sr)) * np.minimum(1, (1 - u) * k / (0.03 * sr)))


def _f_embrasement_1094(rng, sr, d=0.38):
    """L'embrasement (« whoomp ») : bruit dont le filtre s'ouvre (180 → 2 400 Hz) puis se referme (→ 600 Hz), et un corps grave."""
    import numpy as np
    k = int(d * sr)
    u = np.arange(k) / k
    fc = np.where(u < 0.3, 180 * (2400 / 180) ** (u / 0.3), 2400 * (600 / 2400) ** ((u - 0.3) / 0.7))
    b = _s_filtre_var(rng.standard_normal(k), fc, sr, 'pb', ordre=2, nfft=1024, pas=256)
    env = np.minimum(1, u * k / (0.015 * sr)) * np.exp(-u * d / 0.16)
    return _f_norm(_f_norm(b) * env + 0.5 * _f_corps(sr, 90, 45, d, 0.12, 1.8)[:k])


def sons_feu_1094(B, su, rs, pan, sr):
    """1094 : pose le son de la boule de feu su (S['supers']) sur la piste B ; pan : le côté de l'adversaire."""
    import numpy as np
    t0, tc, tl, t = su['t0'], su['t_charge'], su['t_lacher'], su['t']
    ti = t0 + FEU_1094['embrase'] * (tc - t0)
    B.poser(t0, _f_grondement_1093(rs, sr, t - t0), 0.8, -pan * 0.3)                        # le grondement grave de 1093
    B.poser(ti - 0.03, _f_embrasement_1094(rs, sr), 0.75, -pan * 0.4)                        # il s'embrase
    feu = _f_feu_1094(rs, sr, tl - ti) * np.linspace(0.55, 1.0, int((tl - ti) * sr) if int((tl - ti) * sr) > 63 else 64)
    B.poser(ti, feu, 0.7, -pan * 0.4)                                                         # le feu qui gronde
    B.poser(ti, _f_crepitement_1094(rs, sr, tl - ti, (40.0, 190.0)), 0.3, -pan * 0.4)
    B.poser(t0 + 0.05, _s_stereo(_f_souffle_ouvert_1093(rs, sr, tl - t0 - 0.05, 300.0, 5000.0), 0.0) * np.array([1.0, 0.92]), 0.3)
    B.poser(tc - 0.02, _f_souffle(rs, sr, tl - tc + 0.12, 200, 3200), 0.62, -pan * 0.6)      # la passe de feu
    vol = _f_feu_1094(rs, sr, t - tl + 0.02, 500.0, 1300.0) * 0.8 + _f_crepitement_1094(rs, sr, t - tl + 0.02, (150.0, 220.0)) * 0.35
    B.poser(tl, _s_stereo(vol, np.linspace(-pan * 0.8, pan * 0.8, len(vol))), 0.75)           # la boule de feu traverse
    B.poser(t, _f_explosion_1093(rs, sr), 1.15, pan * 0.5)                                    # l'explosion sub-grave
    # 1095 (Lucas : « boule de feu : garde les sons de 1094 mais plus énormes ») : un sub qui plonge plus bas et plus
    # longtemps, un craquement à l'impact, et les échos de l'explosion (ping-pong, assombris)
    # 1096 : l'impact de la boule de feu est un coup ÉNORME de 1096 (avant : le craquement 1,5–7 kHz de 1095)
    ex2 = _f_mix(_f_boom(rs, sr, 3.0, 48), 1.0, coup_combat_1096(rs, sr, 'feu', None, 0.9), 0.75)
    B.poser(t, ex2, 0.95, pan * 0.3)
    i0 = int(t * sr)
    if i0 < B.n:
        B.x += _s_pingpong(_s_place_1095(_f_norm(_f_explosion_1093(rs, sr)), i0, B.n), 0.21, 0.45, sr, 3) * 0.35
    B.poser(t + 0.01, _f_embrasement_1094(rs, sr, 0.6), 0.7, pan * 0.6)                        # la bouffée de feu
    B.poser(t + 0.04, _f_souffle(rs, sr, 0.6, 3000, 300, monte=False, larg=1.6), 0.4, pan)     # l'onde de choc
    B.poser(t + 0.12, _f_crepitement_1094(rs, sr, 1.6, (30.0, 230.0), decroit=True), 0.42, pan * 0.7)   # le feu qui s'éteint
    B.poser(t + 0.15, _f_feu_1094(rs, sr, 1.2, 700.0, 250.0) * np.linspace(1, 0, int(1.2 * sr)) ** 1.5, 0.35, pan * 0.6)


# 1094 : les sons des esquives (un souffle, aucun choc) et des chutes (le corps au parquet, les semelles qui se relèvent)
def sons_esquives_1094(B, S, g0, sr):
    """1094 : pour chaque esquive, le souffle du coup qui fend l'air près de la tête (aucun choc), le frottement de semelle
    de celui qui esquive, un petit « hop » de cuir."""
    for j, e in enumerate(S.get('esquives') or []):
        re = _rng_coup(g0, 1094, j)
        pan = 0.4 if e['qui'] == 0 else -0.4                     # du côté de celui qui esquive
        # (souffles en bande large : jamais une bande étroite qui tiendrait comme une note)
        B.poser(e['t'] - 0.13, _f_souffle(re, sr, 0.2, 450, 2600, larg=2.6), 0.55, pan * 0.7)
        B.poser(e['t'] - 0.05, _f_crissement(re, sr), 0.3, pan)
        B.poser(e['t'] + 0.04, _f_souffle(re, sr, 0.16, 2000, 600, monte=False, larg=2.6), 0.22, pan * 1.2)


def sons_chutes_1094(B, S, g0, sr):
    """1094 : pour chaque chute (S['reculs']), le corps qui frappe le parquet (grave sourd + claque de peau), la roulade
    (deux contacts), les semelles qui se relèvent ; pour chaque petit saut de recul, la réception (discrète)."""
    for j, ev in enumerate(S.get('reculs') or []):
        rc = _rng_coup(g0, 1095, j)
        pan = -0.4 if ev['qui'] == 0 else 0.4
        if ev['type'] in ('sol', 'roulade'):
            B.poser(ev['t_sol'], _f_mix(_f_corps(sr, 85, 32, 0.4, 0.1, 2.4), 1.0, _f_claque(rc, sr, 250, 2200, 0.018), 0.5,
                                         _f_panneau_1090(rc, sr), 0.15), 0.8, pan)
            if ev['type'] == 'roulade':
                for u in (0.35, 0.75):
                    B.poser(ev['t_roule0'] + u * (ev['t_roule1'] - ev['t_roule0']), _f_mix(_f_corps(sr, 95, 45, 0.2, 0.06, 1.8), 1.0,
                                                                                         _f_claque(rc, sr, 300, 1800, 0.01), 0.4), 0.45, pan)
            B.poser(ev['t_rel0'] + 0.05, _f_crissement(rc, sr), 0.28, pan)
            B.poser(ev['t_debout'] - 0.05, _f_crissement(rc, sr), 0.24, pan)
        elif ev['type'] == 'genou':
            B.poser(ev['t_sol'], _f_mix(_f_corps(sr, 110, 50, 0.22, 0.06, 2.0), 1.0, _f_claque(rc, sr, 300, 2000, 0.012), 0.4), 0.55, pan)
            B.poser(ev['t_debout'] - 0.05, _f_crissement(rc, sr), 0.22, pan)
        elif ev['type'] == 'saut' and ev['D'] >= 0.2:
            B.poser(ev['t_out'], _f_crissement(rc, sr), 0.2, pan)


# 1095 (20/12/2026, Lucas : « Il faut améliorer le son des attaques également. Inspire-toi des matchs de basket et des
# jeux de combat. ») — LES SONS DES ATTAQUES, FAÇON JEU DE COMBAT ARCADE (rien de tonal au-dessus de 1,5 kHz : bruits et
# chocs brefs ; le corps grave est un sinus qui plonge SOUS 200 Hz). Le coup est en COUCHES : « thump » grave (sinus qui
# plonge, saturé) + CLAQUE de peau / cuir (bruit filtré, très court) + CRAQUEMENT (coude, genou : éclats de bruit large
# bande en rafale de 15 ms) + QUEUE courte (bruit sourd) ; un « WHOMP » (bouffée de bruit grave dont le filtre s'ouvre
# puis se ferme) sous les coups de pied ; le CONTRE est un « BLOCK » mat (choc sourd, tout sous 1,2 kHz, et le cuir).
# Différenciés par geste (impacts_1095 : le geste capté que joue la scène) : direct = sec et rapide (80 ms) ; crochet
# = plus lourd (corps plus grave et plus long) ; coude = craquement ; coup de pied = whomp + claque ; genou =
# craquement + corps lourd. Un WHOOSH de mouvement précède chaque coup (plus court et plus aigu pour un coup léger, plus
# long et plus grave pour un coup lourd) et s'arrête avant le hit-stop. HIT-STOP : sur les coups moyens, lourds et
# énormes, la musique, la foule et les bruitages se taisent 30 à 60 ms avant l'impact (porte_hitstop_1095), puis tout
# claque à l'instant du coup (≤ 15 ms) — en phase avec le micro-gel d'images de la scène gl. La couche BASKET (filet,
# cercle, panneau, smack, rebonds : 1090) reste par-dessus pour les paniers. Les coups sont à PLEIN NIVEAU
# (IMPACT_COMBAT_1095) : ils doivent claquer (transitoires), la musique se creuse dessous. La boule de feu garde ses sons
# de 1094, en plus énorme (sub qui plonge, craquement, échos) ; le K.O. : impact énorme, échos ping-pong, puis le même
# impact RALENTI (plus grave, plus long : le ralenti sonore).
IMPACT_COMBAT_1095 = 1.0


def _f_craquement_1095(rng, sr, force=1.0):
    """Le craquement (coude, genou) : une rafale de 4 à 6 éclats de bruit large bande (1,5–7 kHz) en 15 ms."""
    import numpy as np
    k = int(0.06 * sr)
    x = np.zeros(k)
    t = 0.0
    for _ in range(int(rng.integers(4, 7))):
        i = int(t * sr)
        m = int(rng.uniform(0.0015, 0.004) * sr)
        j = min(k, i + m)
        x[i:j] += rng.uniform(0.5, 1.0) * rng.standard_normal(j - i) * np.exp(-np.arange(j - i) / (0.3 * m + 1))
        t += rng.uniform(0.0015, 0.0045)
    return _f_norm(_s_filtre(x, sr, lo=1500, hi=7000)) * force


def _f_whomp_1095(rng, sr, d=0.09):
    """Le « whomp » du coup de pied : bouffée de bruit grave dont le filtre s'ouvre (150 → 900 Hz) puis se referme."""
    import numpy as np
    k = int(d * sr)
    u = np.arange(k) / k
    fc = np.where(u < 0.35, 150 * (900 / 150) ** (u / 0.35), 900 * (200 / 900) ** ((u - 0.35) / 0.65))
    b = _s_filtre_var(rng.standard_normal(k), fc, sr, 'pb', ordre=2, nfft=512, pas=128)
    return _f_norm(_f_norm(b) * np.sin(np.pi * u) ** 0.7 + 0.6 * _f_corps(sr, 120, 60, d, 0.04, 2.0)[:k])


def _f_block_1095(rng, sr):
    """Le « block » mat du contre : choc sourd (tout sous 1,2 kHz) et le cuir."""
    import numpy as np
    t = _f_t(sr, 0.18)
    sourd = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=80, hi=1200)) * np.exp(-t / 0.022)
    return _f_norm(_f_mix(_f_corps(sr, 240, 115, 0.16, 0.035, 2.2), 1.0, sourd, 0.8, _f_claque(rng, sr, 500, 1800, 0.006, 0.05), 0.15))


def _f_coup_1095(rng, sr, son, variante, p):
    """1095 : le coup (mono, crête 1) selon le son du geste (impacts_1095 : direct, crochet, coude, pied, genou, contre,
    lf, 3, dunk) ; p : la hauteur (±1 demi-ton d'un coup à l'autre).
    1096 (20/12/2026, Lucas : « Le son pour les coups ne fonctionne pas. Trop métallique. ») : la recette de 1095 (sinus
    saturés, transitoires aigus, cercle dans le dunk, débris du 3 points) est remplacée par celle du bloc 1096
    (coup_combat_1096) ; l'ancienne reste lisible ci-dessous (_f_coup_1095_ancien, pour la mesure avant / après)."""
    return coup_combat_1096(rng, sr, son, variante, p)


def _f_coup_1095_ancien(rng, sr, son, variante, p):
    """1095 : l'ancienne recette (gardée pour la mesure avant / après de 1096 ; plus posée dans la bande-son)."""
    if son == 'direct':                                  # sec et rapide
        x = _f_mix(_f_corps(sr, 190 * p, 85 * p, 0.12, 0.032, 2.4), 0.9, _f_claque(rng, sr, 1800, 6000, 0.007, 0.06), 1.0,
                   _f_transitoire(rng, sr, 3200), 1.2, _f_queue(rng, sr, 0.1, 0.025, 1600), 0.15)
    elif son == 'crochet':                               # plus lourd
        x = _f_mix(_f_corps(sr, 140 * p, 55 * p, 0.3, 0.075, 3.2), 1.15, _f_claque(rng, sr, 900, 3800, 0.016), 0.8,
                   _f_transitoire(rng, sr, 2600), 1.1, _f_queue(rng, sr, 0.3, 0.07, 1200), 0.3)
    elif son == 'coude':                                 # le craquement
        x = _f_mix(_f_craquement_1095(rng, sr), 1.2, _f_corps(sr, 160 * p, 65 * p, 0.22, 0.05, 2.8), 0.9,
                   _f_claque(rng, sr, 1400, 5200, 0.01), 0.55, _f_queue(rng, sr, 0.2, 0.05, 1500), 0.2)
    elif son == 'pied':                                  # « whomp » + claque
        x = _f_mix(_f_whomp_1095(rng, sr), 0.9, _f_corps(sr, 115 * p, 45 * p, 0.38, 0.1, 3.6), 1.25,
                   _f_claque(rng, sr, 1200, 4800, 0.014), 1.0, _f_transitoire(rng, sr, 2800), 1.0, _f_queue(rng, sr, 0.35, 0.09, 1100), 0.35)
    elif son == 'genou':                                 # craquement + corps lourd
        x = _f_mix(_f_craquement_1095(rng, sr), 1.1, _f_corps(sr, 120 * p, 48 * p, 0.33, 0.085, 3.4), 1.2,
                   _f_claque(rng, sr, 1000, 4000, 0.012), 0.6, _f_queue(rng, sr, 0.3, 0.08, 1200), 0.3)
    elif son == 'contre':                                # le « block » mat
        x = _f_mix(_f_block_1095(rng, sr), 1.0, _f_transitoire(rng, sr, 2000, 0.0015), 0.25)
    elif son == '3':                                     # l'explosion du projectile (1088), plus de corps
        x = _f_mix(_f_coup_1088(rng, sr, '3', variante, p), 1.0, _f_corps(sr, 95 * p, 38 * p, 0.5, 0.14, 3.6), 0.7)
    elif son == 'dunk':                                  # le marteau : choc lourd et whomp
        x = _f_mix(_f_coup_1088(rng, sr, 'dunk', variante, p), 1.0, _f_whomp_1095(rng, sr, 0.12), 0.6)
    else:                                                # lancer franc : l'étincelle de 1093
        x = _f_coup_1088(rng, sr, 'lf', variante, p)
    return _f_norm(x)


def _f_whoosh_1095(rng, sr, classe, d):
    """Le whoosh du geste qui part : court et aigu (léger), plus long et plus grave (lourd) ; bande large (aucune note).
    1096 : plus grave (l'énergie sous 3 kHz), il monte toujours (whoosh_1096)."""
    return whoosh_1096(rng, sr, classe, d)


def _f_whoosh_1095_ancien(rng, sr, classe, d):
    """1095 : l'ancien whoosh (gardé pour la mesure avant / après de 1096)."""
    f0, f1 = {'leger': (700, 4200), 'moyen': (450, 3200), 'lourd': (220, 2600), 'enorme': (160, 2200)}[classe]
    return _f_souffle(rng, sr, max(0.04, d), f0, f1, larg=2.0)


def _s_place_1095(x, i0, n):
    """1095 : un son mono posé à l'échantillon i0 dans un signal de n échantillons (le reste à zéro)."""
    import numpy as np
    y = np.zeros(n)
    if 0 <= i0 < n:
        k = min(len(x), n - i0)
        y[i0:i0 + k] = x[:k]
    return y


def silences_son_1095(S):
    """1095 : les hit-stops sonores de la bande-son complète → [(instant du coup, durée du silence)] (coups, K.O.)."""
    out = [(m['t'], m['silence']) for m in (S.get('impacts') or impacts_1095(S)) if m['silence'] > 0]
    fz = S.get('finish')
    if fz:                                               # 1097 : les coups du combo, puis le coup final
        out += [(c['t'], HITSTOP_1095[c['classe']][0]) for c in fz['coups'] if HITSTOP_1095[c['classe']][0] > 0]
    out.append((impact_ko_1097(S), HITSTOP_1095['enorme'][0]))
    return sorted(out)


# 1096 (20/12/2026, Lucas, après écoute de la 1095 : « Le son pour les coups ne fonctionne pas. Trop métallique. Il faut
# vraiment que ça fasse combat. […] Inspire-toi des jeux de combat. ») — LES COUPS REFAITS, FAÇON JEU DE COMBAT ARCADE.
# CE QUI SONNAIT MÉTALLIQUE (mesuré son par son, coups isolés : partiels > 1 kHz saillants d'au moins 10 dB sur leur
# voisinage et leur durée tenue, résonance au-dessus de 1 kHz, part d'énergie sous 3 kHz — /tmp/a50w/coups_avant_apres.txt) :
#   - le DUNK portait le CERCLE de 1088 DANS LE COUP (partiels inharmoniques 410, 1 130, 2 050 Hz… qui battent) : un
#     partiel à 1 125 Hz tenu 571 ms, 50 dB au-dessus du bruit — une cloche ; et le K.O. (énorme), son écho ping-pong et
#     son ralenti sonore réutilisaient ce même coup de dunk (cercle grave à 307 et 845 Hz qui sonne 0,6 à 0,9 s) : la
#     couche « cercle » était posée sur des coups qui ne sont pas des paniers (le K.O., le ralenti, l'écho) ;
#   - le CORPS GRAVE de chaque coup était un sinus SATURÉ fort (tanh × 2,4 à 4,2) : presque un carré, une série
#     d'harmoniques impaires qui glisse (un « boïng » de tom électronique, pas un impact de chair), tenu 110 à 950 ms ;
#   - le 3 POINTS finissait sur 40 « débris » (cliquetis aigus > 1,5 kHz répartis sur 0,5 s) et une queue de bruit jusqu'à
#     2,6 kHz : une queue qui grésille et tinte (résonance au-dessus de 1 kHz : 449 ms) ;
#   - les TRANSITOIRES (bruit > 2,5–3,5 kHz, 2 ms, gain 1,0 à 1,5) et les CRAQUEMENTS (éclats 1,5–7 kHz) donnaient un « tic »
#     de plastique ou de métal, et tous les coups passaient par la grande réverbe de 1,3 s du bus des effets (le coup
#     « sonne » dans une halle).
# LA RECETTE (100 % synthèse, aucun échantillon ; aucun filtre résonant : Butterworth d'ordre 2 au plus, jamais de peigne —
# deux couches de bruit sont toujours des tirages INDÉPENDANTS, jamais une copie retardée de quelques ms) :
#   1. CORPS « charnu » : sinus dont la hauteur CHUTE (léger 150 → 85 Hz, moyen 120 → 62, lourd 95 → 46 Hz) mêlé à un bruit
#      filtré sous 150 Hz, 60 à 150 ms, saturé DOUCEMENT (tanh × 1,4) puis filtré sous 260 Hz (la saturation réchauffe
#      sans fabriquer d'harmoniques aiguës) ;
#   2. CHAIR : bruit filtré 150–650 Hz qui s'éteint (−60 dB) en 25 à 80 ms (le « thwack » mat entre le corps et la claque) ;
#   3. CLAQUE de chair / cuir : BRUIT ROSE filtré 300 Hz–3 kHz, attaque < 2 ms, éteinte (−60 dB) en 20 à 60 ms (−30 dB en
#      10 à 30 ms), AUCUNE résonance ;
#      une seconde petite claque (autre tirage) 3 à 9 ms plus tard pour la texture de la peau ;
#   4. CRUNCH sec (gros coups seulement) : 10 à 25 ms d'éclats de bruit (600 Hz–3,5 kHz), jamais au-delà ;
#   5. légère SATURATION chaude de l'ensemble (tanh × 1,5) puis passe-bas à 5 kHz (l'énergie reste sous 3 kHz) ;
#   6. RÉVERBE COURTE de salle discrète (0,2 s, sombre : sous 2,5 kHz) propre au coup — un bruit qui se renouvelle et suit
#      l'énergie du coup (une réponse de bruit FIGÉE garde ses pics : un léger tintement) ; la grande réverbe de 1,3 s du bus
#      des effets n'en reçoit plus qu'un soupçon (−14 dB : les coups, le « VS », la reprise du gel sont sur la piste des coups) ;
#   7. LOURD et ÉNORME : un MINI-ÉCHO (deux répétitions assombries sous 1,2 kHz, à 85 et 170 ms : un écho, jamais un peigne).
# TROIS POIDS nettement distincts (POIDS_1096, la classe de impacts_1095) : LÉGER (direct, jab, lancer franc) = vif et
# court (≈ 80 ms) ; MOYEN (crochet, coude, contre, 3 points) = plus de corps (≈ 130 ms) ; LOURD (coup de pied, genou, dunk)
# = énorme grave + crunch + mini-écho (≈ 200 ms) ; ÉNORME (K.O., boule de feu) au-delà. Variation DÉTERMINISTE par coup
# (le tirage du coup : hauteur ±1 demi-ton, bande et durée de la claque ±12 %, place de la seconde claque, grain du
# crunch). Le WHOOSH qui précède monte (bruit filtré en bande large qui s'ouvre) et s'arrête avant le HIT-STOP (gardé).
# Le CERCLE métallique n'est plus que sur le PANIER du dunk (couche basket de 1090), jamais dans un coup ; les couches
# basket (filet, cercle, panneau, rebonds) restent sur les paniers, PLUS DISCRÈTES derrière le coup (BASKET_1096 : −4 dB).
POIDS_1096 = {
    'leger': {'corps': (150.0, 85.0, 0.06, 0.018), 'chair': (0.025, 0.5), 'claque': (420.0, 3000.0, 0.022, 1.0), 'crunch': 0.0,
              'echo': 0.0, 'sub': 0.0, 'salle': 0.10, 'g_corps': 0.62},
    'moyen': {'corps': (120.0, 62.0, 0.11, 0.038), 'chair': (0.045, 0.7), 'claque': (340.0, 2600.0, 0.038, 0.95), 'crunch': 0.25,
              'echo': 0.0, 'sub': 0.25, 'salle': 0.13, 'g_corps': 0.8},
    'lourd': {'corps': (95.0, 46.0, 0.2, 0.075), 'chair': (0.065, 0.85), 'claque': (300.0, 2300.0, 0.055, 0.85), 'crunch': 0.55,
              'echo': 0.3, 'sub': 0.6, 'salle': 0.16, 'g_corps': 1.0},
    'enorme': {'corps': (82.0, 38.0, 0.26, 0.1), 'chair': (0.08, 0.95), 'claque': (280.0, 2100.0, 0.06, 0.8), 'crunch': 0.75,
               'echo': 0.42, 'sub': 1.0, 'salle': 0.2, 'g_corps': 1.1},
}
SON_POIDS_1096 = dict(CLASSE_SON_1095)               # le poids de chaque son (la classe du coup de impacts_1095)
BASKET_1096 = 10 ** (-4 / 20)                         # les couches basket des paniers, derrière le coup
SATURATION_1096 = 1.5                                 # la saturation chaude de l'ensemble (tanh)


def _f_rose_1096(rng, k):
    """Un bruit rose (−3 dB par octave), centré, crête 1."""
    import numpy as np
    k = max(16, int(k))
    N = _s_long(k)
    X = np.fft.rfft(rng.standard_normal(N))
    f = np.arange(len(X), dtype=np.float64)
    X[1:] /= np.sqrt(f[1:])
    X[0] = 0.0
    return _f_norm(np.fft.irfft(X, N)[:k])


def _f_corps_1096(rng, sr, f0, f1, d, tau, sub=0.0):
    """1096 : le corps grave « charnu » — sinus dont la hauteur chute (f0 → f1), bruit sous 150 Hz, saturation douce, puis
    passe-bas à 260 Hz (aucune harmonique aiguë) ; fin fondue à d."""
    import numpy as np
    t = _f_t(sr, d)
    f = f1 + (f0 - f1) * np.exp(-t / (0.22 * d))
    s = np.sin(2 * np.pi * np.cumsum(f) / sr + rng.uniform(-0.3, 0.3))
    b = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=30, hi=150))
    env = np.exp(-t / tau) * np.minimum(1, t / 0.0012) * np.minimum(1, (d - t) / (0.25 * d))
    x = (s + (0.35 + 0.4 * sub) * b) * env
    x = np.tanh(1.4 * x) / np.tanh(1.4)
    return _f_norm(_s_filtre(x, sr, hi=260))


def _f_chair_1096(rng, sr, d30, gain=1.0):
    """1096 : la chair — bruit filtré 150–650 Hz, éteint (−60 dB) en d30 s (le « thwack » mat)."""
    import numpy as np
    t = _f_t(sr, d30 * 1.6)
    return _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=150, hi=650)) * np.exp(-t * 6.9 / d30) * np.minimum(1, t / 0.0015) * gain


def _f_claque_1096(rng, sr, lo, hi, d30):
    """1096 : la claque de chair / cuir — bruit ROSE filtré lo–hi (Butterworth d'ordre 2 : aucune résonance), attaque
    < 2 ms (0,6 ms), éteinte (−60 dB) en d30 s ; une seconde petite claque (tirage indépendant) 3 à 9 ms plus tard."""
    import numpy as np
    t = _f_t(sr, d30 * 1.5)
    k = len(t)
    env = np.exp(-t * 6.9 / d30) * np.minimum(1, t / 0.0006)
    a = _f_norm(_s_filtre(_f_rose_1096(rng, k), sr, lo=lo, hi=hi)) * env
    j = int(rng.uniform(0.003, 0.009) * sr)
    b = _f_norm(_s_filtre(_f_rose_1096(rng, k), sr, lo=lo * 1.15, hi=hi * 0.85)) * env * rng.uniform(0.35, 0.5)
    out = np.zeros(k + j)
    out[:k] += a
    out[j:] += b
    return out


def _f_crunch_1096(rng, sr, d=None):
    """1096 : le crunch sec des gros coups — 10 à 25 ms d'éclats de bruit (grain de 0,4 ms), filtrés 600 Hz–3,5 kHz."""
    import numpy as np
    d = rng.uniform(0.01, 0.025) if d is None else d
    k = int((d + 0.01) * sr)
    imp = np.zeros(k)
    i = 0
    while True:
        i += int(rng.uniform(0.0008, 0.0035) * sr)
        if i >= int(d * sr):
            break
        imp[i] = rng.uniform(0.4, 1.0) * (1 if rng.random() < 0.5 else -1) * (1 - i / (d * sr)) ** 0.5
    g = int(0.0004 * sr)
    grain = rng.standard_normal(g) * np.exp(-np.arange(g) / (0.25 * g))
    return _f_norm(_s_filtre(np.convolve(imp, grain)[:k], sr, lo=600, hi=3500))


def _f_salle_1096(x, rng, sr, d=0.2, hi=2500.0):
    """1096 : la réverbe courte de salle d'un coup x (mono, −30 dB en d s, sombre : 120 Hz–2,5 kHz, pré-délai 7 ms) —
    un bruit TOUJOURS NOUVEAU qui suit l'énergie du coup (l'enveloppe d'une salle), pas une convolution par une réponse
    fixe : une réponse de bruit figée garde ses pics (des résonances fines qui tiennent, un léger tintement aigu) ; le
    bruit qui se renouvelle n'en a aucun. Même énergie qu'une convolution par une réponse d'énergie 1."""
    import numpy as np
    k = int(d * sr)
    t = np.arange(k) / sr
    h = np.exp(-t * 6.9 / d) * np.minimum(1, t / 0.004)
    h = np.concatenate([np.zeros(int(0.007 * sr)), h])
    h2 = h ** 2 / (h ** 2).sum()
    n = len(x) + len(h2)
    env = np.sqrt(np.maximum(_s_conv(np.concatenate([np.asarray(x, np.float64) ** 2, np.zeros(len(h2))]), h2), 0.0))
    b = _s_filtre(rng.standard_normal(n), sr, lo=120, hi=hi)
    b /= np.sqrt((b ** 2).mean()) + 1e-12
    return b * env


def _f_echo_1096(x, sr, gain):
    """1096 : le mini-écho des gros coups — deux répétitions assombries (sous 1,2 kHz) à 85 et 170 ms (un écho, pas un peigne)."""
    import numpy as np
    m = _s_filtre(x, sr, hi=1200)
    i1, i2 = int(0.085 * sr), int(0.17 * sr)
    out = np.zeros(len(x) + i2)
    out[:len(x)] += x
    out[i1:i1 + len(x)] += m * gain
    out[i2:i2 + len(x)] += m * gain * 0.45
    return out


def coup_combat_1096(rng, sr, son, variante, p, k=0):
    """1096 : un coup de combat (mono, crête 1) selon le son du geste (direct, crochet, coude, pied, genou, contre, 3,
    dunk, lf, ko, feu) et son POIDS (léger, moyen, lourd, énorme : POIDS_1096) ; p : la hauteur (±1 demi-ton) ; k : la
    variante déterministe (réservée : le tirage rng du coup fait déjà la variation). Règle en tête du bloc."""
    import numpy as np
    classe = SON_POIDS_1096.get(son, 'leger')
    W = POIDS_1096[classe]
    f0, f1, d, tau = W['corps']
    v = rng.uniform(0.88, 1.12)                                  # la variation du coup (bande, durées)
    lo, hi, d30, gc = W['claque']
    corps = _f_corps_1096(rng, sr, f0 * p, f1 * p, d * v, tau * v, W['sub'])
    chair = _f_chair_1096(rng, sr, W['chair'][0] * v, W['chair'][1])
    claque = _f_claque_1096(rng, sr, lo * v, min(3000.0, hi * v), d30 * v)
    couches = [corps, W['g_corps'], chair, 0.6, claque, 1.0 * gc]
    cr = W['crunch']
    if son == 'direct':                                          # sec : la claque devant
        couches[5] *= 1.5
    elif son == 'coude':                                         # le coude : un crunch, même au poids moyen
        cr = max(cr, 0.45)
    elif son == 'genou':                                         # le genou : le crunch le plus net
        cr = max(cr, 0.7)
    elif son == 'pied':                                          # le coup de pied : une bouffée d'air grave (« whomp ») en plus
        couches += [_f_whomp_1096(rng, sr, 0.1 * v), 0.45]
    elif son == 'contre':                                        # le contre : un « block » mat (claque plus sombre, plus de chair, sans crunch)
        couches[4] = _s_filtre(claque, sr, hi=1400)              # (le cuir étouffé : sous 1,4 kHz)
        couches[5] *= 0.7
        couches[3] *= 1.35
        cr = 0.0
    elif son == '3':                                             # le projectile dans la poitrine : une bouffée sourde (« pouf »)
        couches += [_f_pouf_1096(rng, sr, 0.09 * v), 0.6]
    elif son == 'dunk':                                          # le marteau : le plus gros des lourds (sans le cercle : il est sur le panier)
        couches[1] *= 1.15
        couches += [_f_whomp_1096(rng, sr, 0.13 * v), 0.4]
    elif son == 'lf':                                            # le lancer franc : une pichenette (petite, vive)
        couches[1] *= 0.7
        couches[3] *= 0.6
    elif son in ('ko', 'feu'):
        couches += [_f_whomp_1096(rng, sr, 0.16 * v), 0.5]
    if cr > 0:
        dc = int(rng.uniform(0.002, 0.006) * sr)
        couches += [np.concatenate([np.zeros(dc), _f_crunch_1096(rng, sr)]), 2.2 * cr]   # (court et clairsemé : −12 à −18 dB du coup)
    x = _f_norm(_f_mix(*couches))
    x = np.tanh(SATURATION_1096 * x) / np.tanh(SATURATION_1096)  # la saturation chaude
    x = _s_filtre(x, sr, hi=1800 if son == 'contre' else 5000)    # (le contre : mat, étouffé)
    if W['echo'] > 0:
        x = _f_echo_1096(x, sr, W['echo'])
    sal = _f_salle_1096(x, rng, sr, hi=800.0 if son == 'contre' else 2500.0)
    y = np.concatenate([x, np.zeros(len(sal) - len(x))]) + W['salle'] * sal
    return _f_norm(_s_filtre(y, sr, lo=28))


# 1097 (20/12/2026, Lucas, sur la 1096 : « C'est mieux pour le son mais ça ne fait pas assez combat. ») — LES COUPS
# « PUNCHY », FAÇON JEU DE COMBAT. Toujours 100 % synthèse, aucun filtre résonant (Butterworth d'ordre 2 au plus), aucun
# peigne, AUCUN PARTIEL AU-DESSUS DE 1 kHz TENU PLUS DE 40 ms (la règle anti-métal de 1096 reste) :
#   1. la BASE : le coup de 1096 (corps charnu qui chute, chair, claque, crunch, salle courte) ;
#   2. le SMACK : bruit BLANC filtré 1–4 kHz, TRÈS COURT (attaque 0,3 ms, −40 dB en 9 à 13 ms, coupé net à 15 ms) : le
#      claquement large bande qui donne la présence (un bruit de 15 ms ne peut pas porter de note) ;
#   3. le THUD : le corps MÉDIUM 200–600 Hz (bruit filtré, −60 dB en 45 à 95 ms selon le poids) : le coup dans la chair,
#      entre le grave du corps et la claque ;
#   4. le TRANSITOIRE renforcé : saturation douce de l'ensemble (tanh), PUIS les premières millisecondes gonflées
#      (+5 à +6 dB, décroissance 3 ms) : une attaque plus raide que celle de 1096 ;
#   5. une QUEUE TRÈS COURTE : au-delà de « queue » (léger 0,09 s, moyen 0,13, lourd 0,2, énorme 0,45) le coup s'éteint
#      en 40 ms (la salle de 1096 n'en garde que le début) ;
#   6. le DOUBLE IMPACT des coups lourds (et énormes) : le contact, puis l'ÉCRASEMENT 40 à 60 ms après (thud + corps plus
#      grave + crunch + petit smack, −2 dB) ;
#   7. le « WHOOMP » d'air juste avant le contact (whoomp_1097, posé par effets_son ; fini au contact ou au hit-stop) ;
#   8. le BUS DES COUPS (bus_coups_1097) : compresseur (attaque 4 ms : le transitoire passe, le corps remonte) puis
#      saturation douce ; la musique se creuse de −11 dB pendant 120 ms sous chaque coup (DUCK_1097) ;
#   9. TROIS POIDS toujours distincts (léger < moyen < lourd : durée, grave), variation déterministe d'un coup à l'autre.
POIDS_1097 = {'leger': {'smack': 0.95, 'thud': (0.75, 0.045), 'tr': 1.0, 'queue': 0.09, 'double': None},
              'moyen': {'smack': 0.9, 'thud': (0.95, 0.065), 'tr': 0.9, 'queue': 0.13, 'double': None},
              'lourd': {'smack': 0.85, 'thud': (1.05, 0.085), 'tr': 0.8, 'queue': 0.2, 'double': (0.05, 0.8)},
              'enorme': {'smack': 0.8, 'thud': (1.1, 0.095), 'tr': 0.75, 'queue': 0.45, 'double': (0.055, 0.85)}}
SMACK_1097 = {'lo': 1000.0, 'hi': 4000.0, 'max': 0.015}


def _f_smack_1097(rng, sr, d40=0.011):
    """1097 : le smack — bruit blanc filtré 1–4 kHz (Butterworth d'ordre 2), attaque 0,3 ms, −40 dB en d40 s, coupé net
    à 15 ms (SMACK_1097['max']) ; aucune résonance."""
    import numpy as np
    k = int(SMACK_1097['max'] * sr)
    t = np.arange(k) / sr
    b = _s_filtre(rng.standard_normal(k + 256), sr, lo=SMACK_1097['lo'], hi=SMACK_1097['hi'])[256:]
    env = np.minimum(1, t / 0.0003) * np.exp(-t * 4.6 / d40) * np.clip((SMACK_1097['max'] - t) / 0.0015, 0, 1)
    return _f_norm(b * env)


def _f_thud_1097(rng, sr, d60):
    """1097 : le thud — le corps médium (bruit filtré 200–600 Hz), attaque 1 ms, −60 dB en d60 s."""
    import numpy as np
    t = _f_t(sr, d60 * 1.2)
    b = _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=200, hi=600))
    return b * np.exp(-t * 6.9 / d60) * np.minimum(1, t / 0.001)


def coup_combat_1097(rng, sr, son, variante, p, k=0):
    """1097 : le coup « punchy » (mono, crête 1) — la base de 1096 + smack + thud + transitoire + queue courte (+ double
    impact des coups lourds). Règle en tête du bloc."""
    import numpy as np
    base = coup_combat_1096(rng, sr, son, variante, p, k)
    classe = SON_POIDS_1096.get(son, 'leger')
    W = POIDS_1097[classe]
    th = _f_thud_1097(rng, sr, W['thud'][1] * rng.uniform(0.9, 1.1))
    sm = _f_smack_1097(rng, sr, rng.uniform(0.009, 0.013))
    couches = [base, 1.0, th, W['thud'][0], sm, W['smack']]
    queue = W['queue']
    if W['double']:                                      # l'écrasement 40 à 60 ms après le contact
        dly, g = W['double']
        dly = float(np.clip(dly * rng.uniform(0.85, 1.15), 0.04, 0.06))
        ec = _f_norm(_f_mix(_f_thud_1097(rng, sr, 0.07), 1.0, _f_corps_1096(rng, sr, 72 * p, 40 * p, 0.14, 0.05, 0.5), 0.9,
                            _f_crunch_1096(rng, sr), 0.45, _f_smack_1097(rng, sr, 0.008), 0.5))
        couches += [np.concatenate([np.zeros(int(dly * sr)), ec]), g]
        queue = max(queue, dly + 0.12)
    x = _f_norm(_f_mix(*couches))
    x = np.tanh(1.6 * x) / np.tanh(1.6)                    # la saturation du coup
    t = np.arange(len(x)) / sr
    x = x * (1 + W['tr'] * np.exp(-t / 0.003))             # le transitoire gonflé (après la saturation : il reste raide)
    kq = int((queue + 0.04) * sr)
    if len(x) > kq:                                      # la queue très courte (s'éteint en 40 ms)
        x = x[:kq]
    x[int(queue * sr):] *= np.cos(np.linspace(0, np.pi / 2, len(x) - int(queue * sr))) ** 2
    return _f_norm(_s_filtre(x, sr, lo=28))


def whoomp_1097(rng, sr, d=0.07):
    """1097 : le « whoomp » d'air juste avant le contact — bruit 150 → 700 Hz (passe-bas qui s'ouvre), crescendo, fini net
    (posé pour finir au contact ou au hit-stop)."""
    import numpy as np
    k = max(64, int(d * sr))
    u = np.arange(k) / k
    b = _s_filtre_var(rng.standard_normal(k), 150 * (700 / 150) ** u, sr, 'pb', ordre=2, nfft=512, pas=128)
    return _f_norm(_f_norm(b) * u ** 1.5 * np.minimum(1, (1 - u) * k / (0.003 * sr)))


def bus_coups_1097(x, sr):
    """1097 : le bus des coups (stéréo) — compression (−14 dB sous la crête, 3:1, attaque 4 ms : le transitoire passe,
    relâche 90 ms), crête rendue, puis saturation douce (tanh)."""
    import numpy as np
    pk = float(np.abs(x).max())
    if pk < 1e-9:
        return x
    y = _s_comp(x, sr, 20 * math.log10(pk) - 14.0, 3.0, 0.004, 0.09)
    y = y * (pk / (float(np.abs(y).max()) + 1e-12))
    return np.tanh(1.3 * y / pk) / np.tanh(1.3) * pk


def _f_whomp_1096(rng, sr, d):
    """1096 : le « whomp » (bouffée d'air grave) — bruit dont le passe-bas s'ouvre (200 → 700 Hz) puis se referme ; filtre
    sans résonance."""
    import numpy as np
    k = int(d * sr)
    u = np.arange(k) / k
    fc = np.where(u < 0.35, 200 * (700 / 200) ** (u / 0.35), 700 * (220 / 700) ** ((u - 0.35) / 0.65))
    b = _s_filtre_var(rng.standard_normal(k), fc, sr, 'pb', ordre=2, nfft=512, pas=128)
    return _f_norm(_f_norm(b) * np.sin(np.pi * u) ** 0.7)


def _f_pouf_1096(rng, sr, d):
    """1096 : la bouffée sourde du projectile qui frappe la poitrine (bruit sous 900 Hz, attaque nette, 90 ms)."""
    import numpy as np
    t = _f_t(sr, d)
    return _f_norm(_s_filtre(rng.standard_normal(len(t)), sr, lo=90, hi=900)) * np.exp(-t / (0.3 * d)) * np.minimum(1, t / 0.001)


def whoosh_1096(rng, sr, classe, d):
    """1096 : le whoosh du geste qui part — bruit en bande large (2,2 octaves, aucune note) dont le centre MONTE, et qui
    monte en niveau ; plus court et plus clair pour un coup léger, plus long et plus grave pour un coup lourd."""
    f0, f1 = {'leger': (450, 2000), 'moyen': (330, 1600), 'lourd': (220, 1200), 'enorme': (160, 1000)}.get(classe, (330, 1600))
    return _f_souffle(rng, sr, max(0.04, d), f0, f1, larg=2.2)


def sons_neutre_1096(B, S, g0, sr):
    """1096 : le jeu neutre s'entend à peine — pour chaque saut (backdash, dash) : la semelle qui accroche au départ et
    une réception légère (petit grave mat + claque de semelle, sans résonance)."""
    for j, m in enumerate(S.get('neutre') or []):
        if not m['saut']:
            continue
        rn = _rng_coup(g0, 1096, j)
        pan = -0.35 if m['qui'] == 0 else 0.35
        B.poser(m['t0'] - 0.01, _f_crissement(rn, sr), 0.16, pan)
        B.poser(m['t1'], _f_mix(_f_corps_1096(rn, sr, 130.0, 80.0, 0.06, 0.02), 0.7, _f_claque_1096(rn, sr, 350.0, 2200.0, 0.02), 0.45), 0.22, pan)


# 1097 (20/12/2026, Lucas : « Il faut améliorer le K.O. de la fin. ») — LE SON DU FINISH (règle avant FINISH_1097) :
#   - le COMBO : chaque coup rapide a son whoosh, son whoomp d'air et son coup « punchy » (coup_combat_1097) ;
#   - avant le coup final : la musique coupe (silence tendu de 0,3 s : sections_son), un WHOOSH GRAVE QUI MONTE pendant
#     l'armé au ralenti (bruit dont la bande monte de 70 à 900 Hz, grondement sous 120 Hz qui enfle) ;
#   - l'IMPACT FINAL ÉNORME (impact_final_1097) : sub-grave qui plonge (62 → 28 Hz), claque charnue (chair + claque de
#     1096 + smack), crunch, écrasement, boom ; aucun métal (ni cercle, ni FM, ni partiel aigu tenu) ;
#   - l'ÉCHO DE SALLE LONG (2,4 s, sombre : sous 1,5 kHz, un bruit qui suit l'énergie de l'impact : aucune résonance) et
#     trois échos espacés assombris ; le RALENTI SONORE (le même impact lu à 0,4 : plus long et plus grave) ;
#   - la CHUTE du perdant : le corps au sol, le REBOND (plus léger), la GLISSADE (frottement bruité qui ralentit) ;
#   - le stinger du K.O. et la fanfare sont dans la musique ; la clameur maximale dans la foule ; les canons à confettis.
def whoosh_grave_1097(rng, sr, d):
    """1097 : le whoosh grave qui monte pendant l'armé du coup final (bande large qui monte de 70 à 900 Hz, crescendo,
    grondement sous 120 Hz) — fini net (le hit-stop suit)."""
    import numpy as np
    k = max(256, int(d * sr))
    u = np.arange(k) / k
    b = _s_filtre_var(rng.standard_normal(k), 70 * (900 / 70) ** (u ** 1.4), sr, 'bande', larg=2.0, nfft=2048, pas=256)
    gr = _f_norm(_s_filtre(rng.standard_normal(k), sr, lo=30, hi=120))
    x = _f_norm(b) * u ** 1.6 + 0.6 * gr * u ** 2.2
    return _f_norm(x * np.minimum(1, (1 - u) * k / (0.004 * sr)))


def impact_final_1097(rng, sr):
    """1097 : l'impact final énorme (mono, crête 1) — coup énorme punchy (double impact compris), sub-grave qui plonge,
    claque charnue, crunch, boom ; tout sous 4 kHz (le smack), rien de tonal au-dessus de 1 kHz."""
    import numpy as np
    coup = coup_combat_1097(rng, sr, 'ko', None, 0.85)
    t = _f_t(sr, 1.5)
    f = 28 + (62 - 28) * np.exp(-t / 0.18)
    sub = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / 0.42) * np.minimum(1, t / 0.002)
    sub = _s_filtre(np.tanh(1.3 * sub) / np.tanh(1.3), sr, hi=140)
    chair = _f_mix(_f_chair_1096(rng, sr, 0.1, 1.0), 1.0, _f_claque_1096(rng, sr, 260.0, 2200.0, 0.07), 0.8)
    x = _f_mix(coup, 1.0, sub, 0.95, chair, 0.45, _f_crunch_1096(rng, sr, 0.024), 0.3, _f_boom(rng, sr, 1.6, 55), 0.5)
    return _f_norm(_s_filtre(x, sr, lo=24))


def sons_finish_1097(B, I, S, fz, g0, sr, n):
    """1097 : les bruitages du finish (combo, whoosh grave, impact final, échos, ralenti sonore, chute, confettis)."""
    import numpy as np
    pan = 0.4 if S['gagnant'] == 0 else -0.4              # le coup tombe sur le perdant
    for j, c in enumerate(fz['coups']):
        rc = _rng_coup(g0, 1097, j)
        sil = HITSTOP_1095[c['classe']][0]
        dw = {'leger': 0.1, 'moyen': 0.14}.get(c['classe'], 0.14)
        B.poser(c['t'] - sil - 0.006 - dw, _f_whoosh_1095(rc, sr, c['classe'], dw), 0.45, -pan * 0.6)
        B.poser(c['t'] - sil - 0.06, whoomp_1097(rc, sr, 0.06), 0.3, -pan * 0.4)
        I.poser(c['t'], coup_combat_1097(rc, sr, c['son'], None, 2 ** ((2 * j - 1) / 12)), 0.95, pan * 0.8)
    tc, w0 = fz['tc'], fz['arme']
    rk = _rng_coup(g0, 5, 1097)
    sil = HITSTOP_1095['enorme'][0]
    B.poser(w0, whoosh_grave_1097(rk, sr, max(0.1, tc - sil - w0)), 0.8, -pan * 0.3)
    B.poser(tc - sil - 0.08, whoomp_1097(rk, sr, 0.08), 0.45, -pan * 0.3)
    imp = impact_final_1097(rk, sr)
    I.poser(tc, imp, 1.2, pan * 0.3)
    salle = _f_salle_1096(imp, rk, sr, d=2.4, hi=1500.0)  # l'écho de salle long (sombre)
    I.poser(tc, salle, 0.32)
    for j, (dt, gn) in enumerate(((0.21, 0.32), (0.42, 0.2), (0.66, 0.12))):   # trois échos espacés, assombris
        I.poser(tc + dt, _s_filtre(imp, sr, hi=1200 - 250 * j), gn, (-0.5, 0.5, -0.3)[j])
    I.poser(tc + 0.05, _f_ralentir(imp, 0.4), 0.55)       # le ralenti sonore : le même impact étiré, grave
    B.poser(tc + 0.04, _f_ralentir(_f_souffle(rk, sr, 0.35, 2500, 300, monte=False), 0.5), 0.3)
    # la chute : le corps au parquet, le rebond, la glissade
    pl = pan * 0.6
    B.poser(fz['sol'], _f_mix(coup_combat_1097(rk, sr, 'genou', None, 0.8), 1.0, _f_corps(sr, 70, 28, 0.5, 0.12, 3.0), 0.6), 0.85, pl)
    B.poser(fz['rebond'], _f_mix(_f_thud_1097(rk, sr, 0.08), 1.0, _f_corps_1096(rk, sr, 110.0, 60.0, 0.12, 0.04), 0.8,
                                 _f_smack_1097(rk, sr, 0.008), 0.3), 0.55, pl)
    dg = max(0.1, fz['repos'] - fz['rebond'])
    tg = _f_t(sr, dg)
    fr = _f_norm(_s_filtre(rk.standard_normal(len(tg)), sr, lo=250, hi=2200)) * (1 - tg / dg) ** 1.5 * np.minimum(1, tg / 0.01)
    fr = fr * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 9 * tg)))   # le frottement irrégulier du maillot sur le parquet
    B.poser(fz['rebond'] + 0.01, fr, 0.22, pl)
    for j in range(10):                                   # les canons à confettis
        B.poser(fz['confettis'] + 0.04 * j, _f_mix(_f_smack_1097(rk, sr, 0.006), 1.0, _f_claque(rk, sr, 800, 4000, 0.01), 0.6), 0.3,
                float(rk.uniform(-0.8, 0.8)))


def effets_son(S, n, sr=48000):
    """1088 : les bruitages (stéréo) — coups, basket, rounds, gel, ralenti, K.O., fiche, fin (règle en tête du bloc).
    1090 : les attaques sonnent BASKET d'abord (sons_basket_1090 : swish, ballon, cercle, panneau, smack, rebonds), les
    impacts de combat deviennent un accent discret (IMPACT_COMBAT_1090, −10 dB), sauf le K.O.
    1095 : les coups FAÇON JEU DE COMBAT (bloc 1095 ci-dessus : _f_coup_1095 à plein niveau, whoosh selon la classe,
    hit-stop) sur une piste à part (I : les impacts) ; tout se tait pendant les hit-stops (la porte s'ouvre à l'instant du
    coup : le coup n'est jamais coupé, les queues des coups précédents si).
    1098 : à la fin des quarts 1 à 3, le STINGER de fin de round (stingers_1098) à la place de la corne de quart."""
    import numpy as np
    g0 = graine(S['id']) + 1088
    B = _Piste(n, sr)
    I = _Piste(n, sr)                                     # 1095 : les impacts (jamais coupés par le hit-stop)
    att = S['attaques']
    ral, gel, ko = S.get('ralenti'), S.get('gel'), S['ko']
    noire = 60.0 / BPM_1095                               # 1095 : le tempo de la nouvelle musique (dribbles des bandeaux)
    imps = S.get('impacts') or impacts_1095(S)
    rg = _rng_coup(g0, 0)
    # l'accroche
    B.poser(0.0, _f_souffle(rg, sr, 0.5, 6000, 300, monte=False), 0.5)
    B.poser(0.0, _f_transitoire(rg, sr, 2000, 0.004), 0.8)
    I.poser(0.95, coup_combat_1097(_rng_coup(g0, 1), sr, 'crochet', None, 0.9), 0.75)    # « VS » (1096 : un coup de combat ; 1097 : punchy)
    B.poser(0.95 - 0.25, _f_souffle(rg, sr, 0.25, 500, 3500), 0.4)
    for r in S['rounds']:
        rr = _rng_coup(g0, 2, r['q'])
        # le bandeau qui balaie ; 1095 : bande plus large et sommet plus bas (400 → 5 200 Hz, 2 octaves) — la fin de
        # l'ancien balayage (bande de 1,3 octave à 7 kHz) ressortait comme une composante tonale de 64 ms (détecteur strict)
        B.poser(r['t0'] + 0.02, _f_souffle(rr, sr, 0.35, 400, 5200, larg=2.0), 0.6)
        # 1093 : la frappe du bandeau sans bandes latérales aiguës (avant : FM de rapport 2,76, indice 5 → notes jusqu'à 3,5 kHz)
        B.poser(r['t0'] + 0.12, _f_mix(_s_filtre(_f_fm(sr, 196, 1.6, 1.0, 1.6, 0.12, 0.55), sr, hi=900, ordre=4), 0.35, _f_corps(sr, 120, 40, 0.5, 0.14, 3.0), 0.8,
                                       _f_claque(rr, sr, 4000, None, 0.08, 0.3), 0.25), 0.6)
        t = r['t0'] + noire
        pd = -0.35 if dribbleur_1090(S, r) == 0 else 0.35                                  # 1090 : le côté du dribbleur
        tc = debut_combat_1092(S, r)                                                       # 1092 : un 3 points peut prendre la fin du bandeau
        while t < min(r['t_combat'], tc) - 0.12:                                          # les dribbles, sur le tempo
            B.poser(t, _f_rebond_1090(rr, sr, float(rr.uniform(0.85, 1.0))), 0.5, pd)   # 1090 : rebond réaliste (scène gl)
            t += noire
        for _ in range(2):
            B.poser(float(rr.uniform(r['t0'] + 0.2, max(r['t0'] + 0.25, r['t_combat'] - 0.1))), _f_crissement(rr, sr), 0.22,
                    float(rr.uniform(-0.7, 0.7)))
        # 19/12/2026 (Lucas : « le son des coups de sifflet n'est pas bon ») : plus de sifflet ; à la place, le ballon lâché
        # qui rebondit et s'arrête (trois rebonds de plus en plus courts et faibles) au début du combat du round.
        tb, dt_b, fb = r['t_combat'] - 0.05, 0.30, 1.0                                    # à la place exacte de l'ancien sifflet
        for _ in range(3 if tc >= r['t_combat'] - 1e-6 else 0):                           # 1092 : pas pendant le 3 points qui a pris le bandeau
            B.poser(tb, _f_rebond_1090(rr, sr, fb), 0.42 * fb, 0.0)
            tb += dt_b; dt_b *= 0.62; fb *= 0.72
        # 1094 : la corne de salle (fin de quart, variée d'un quart à l'autre ; la corne finale, plus grave et plus longue)
        fin_match = r['q'] >= len(S['rounds'])
        if fin_match:
            B.poser(r['t_fin'], _f_corne_1094(rr, sr, finale=True, q=r['q']), 0.8)
        # 1098 (20/12/2026, Lucas : « Il faut changer la musique de fin de quart-temps. ») : plus de corne de quart (le
        # STINGER de fin de round la remplace : stingers_1098, ajouté à la fin ; rr n'est plus tiré ensuite : rien
        # d'autre ne bouge)
    for i, a in enumerate(att):
        rc = _rng_coup(g0, 10, i)
        pan = 0.4 if a['qui'] == 0 else -0.4                     # le coup tombe sur l'autre (côté 0 à gauche)
        g_, v_ = a['genre'], a.get('variante')
        p = 2 ** (float(rc.uniform(-1, 1)) / 12)                   # ±1 demi-ton à chaque coup
        gn = 10 ** (float(rc.uniform(-1, 1)) / 20)
        pre = max(0.06, a['t'] - a['t0'])
        t = a['t']
        su = next((x for x in S.get('supers') or [] if x['i'] == i), None)
        if su:                                           # 1093 : le super tir (son propre son), puis le panier
            sons_feu_1094(B, su, _rng_coup(g0, 1093, i), pan, sr)      # 1094 : la boule de feu
            Bb = _Piste(n, sr)                                         # 1096 : le panier, derrière (BASKET_1096)
            sons_basket_1090(Bb, S, i, a, rc, pan, sr)
            B.x += Bb.x * BASKET_1096
            continue
        m_ = imps[i] if i < len(imps) else {'son': g_, 'classe': 'leger', 'silence': 0.0}
        if g_ != 'lf':
            if rc.random() < 0.75:
                B.poser(a['t0'] + float(rc.uniform(0, 0.4)) * pre, _f_crissement(rc, sr), 0.24, -pan * 1.4)
            # 1095 : le whoosh du geste (selon la classe), fini avant le hit-stop
            dw = {'leger': 0.11, 'moyen': 0.17, 'lourd': 0.24}.get(m_['classe'], 0.2)
            fin_w = t - m_['silence'] - 0.006
            dw = min(dw, max(0.04, fin_w - (t - pre)))
            B.poser(fin_w - dw, _f_whoosh_1095(rc, sr, m_['classe'], dw), 0.42 if m_['classe'] == 'leger' else 0.5, -pan * 0.6)
        coup = coup_combat_1097(rc, sr, m_['son'], v_, p) * IMPACT_COMBAT_1095   # 1095 : le coup de combat ; 1097 : « punchy »
        if g_ != 'lf':                                   # 1097 : le whoomp d'air juste avant le contact (fini au hit-stop)
            dwm = {'leger': 0.05, 'moyen': 0.065, 'lourd': 0.08}.get(m_['classe'], 0.07)
            B.poser(t - m_['silence'] - dwm, whoomp_1097(rc, sr, dwm), 0.3, -pan * 0.4)
        B, B_reste = I, B                                                     # (le coup et son choc vont sur la piste des impacts)
        if g_ == '3':
            vol = min(0.3, max(0.1, pre * 0.45))
            f0, f1 = {'recul': (180, 700), 'suspension': (260, 1100)}.get(v_, (220, 880))
            B_reste.poser(a['t0'], _f_charge(rc, sr, max(0.05, pre - vol), f0 * p, f1 * p), 0.32 * IMPACT_COMBAT_1090, -pan)
            if v_ == 'suspension':                       # 1093 : un souffle grave (avant : une note FM à 1 568 Hz)
                B_reste.poser(t - vol, _f_souffle(rc, sr, 0.5, 900, 300, monte=False, larg=1.6), 0.15 * IMPACT_COMBAT_1090, -pan)
            fl = _f_vol(rc, sr, vol)
            B_reste.poser(t - vol, _s_stereo(fl, np.linspace(-pan, pan, len(fl))), 0.5 * IMPACT_COMBAT_1090)
            B.poser(t, coup, 0.95 * gn, pan * 0.8)
            B.poser(t, _f_boom(rc, sr, 0.9, 70), 0.2, pan * 0.5)
        elif g_ == 'dunk':
            if v_ == 'moulin':
                B_reste.poser(t - pre * 0.9, _f_souffle(rc, sr, pre * 0.45, 250, 2500), 0.35, -pan)
            B_reste.poser(t - pre * 0.6, _f_souffle(rc, sr, pre * 0.6, 150, 3000 if v_ != 'envol' else 5000), 0.5)
            B.poser(t, coup, 1.05 * gn, pan * 0.7)
            B.poser(t, _f_boom(rc, sr, 1.4, 80), 0.3, pan * 0.4)
        elif g_ == 'contre':
            B.poser(t, coup, 0.95 * gn, pan)
            rej = _f_souffle(rc, sr, 0.3, 3000, 500, monte=False)
            B.poser(t + 0.03, _s_stereo(rej, np.linspace(pan, 0.95 if pan > 0 else -0.95, len(rej))), 0.25)
            if v_ == 'deux_mains':
                B.poser(t + 0.025, _f_claque(rc, sr, 1200, 5000, 0.008), 0.6, -pan)
        elif g_ == 'lf':
            B.poser(t, coup, 0.75 * gn, pan)
        else:
            B.poser(t, coup, 0.9 * gn, pan)
        B = B_reste
        # 1090 : le basket (swish, cercle, smack, rebonds) ; 1096 : plus discret, derrière le coup (BASKET_1096)
        Bb = _Piste(n, sr)
        sons_basket_1090(Bb, S, i, a, rc, pan, sr)
        B.x += Bb.x * BASKET_1096
    sons_esquives_1094(B, S, g0, sr)                      # 1094 : les esquives (souffle, aucun choc)
    sons_chutes_1094(B, S, g0, sr)                        # 1094 : les chutes au parquet, les relevés
    sons_neutre_1096(B, S, g0, sr)                        # 1096 : les sauts du jeu neutre (départ, réception)
    if gel:                                               # le gel : souffle qui retombe, souffle inversé, la reprise
        # 1093 (19/12/2026, Lucas : « Le son des sifflets n'est pas bon. ») : plus d'anneau aigu (2 217 et 3 326 Hz tenus
        # 0,8 s) : un souffle qui retombe et un « whoomp » grave (le temps qui s'arrête)
        rg3 = _rng_coup(g0, 3, 1093)
        B.poser(gel['t0'] + 0.03, _f_mix(_f_souffle(rg3, sr, min(0.6, gel['t1'] - gel['t0']), 2200, 250, monte=False, larg=1.6), 0.5,
                                          _f_corps(sr, 120, 55, 0.6, 0.22, 1.6), 0.6), 0.6)
        rgl = _rng_coup(g0, 3)
        B.poser(gel['t0'] + 0.2, _f_souffle(rgl, sr, gel['t1'] - gel['t0'] - 0.2, 200, 8000), 0.4)
        I.poser(gel['t1'], coup_combat_1097(rgl, sr, 'crochet', None, 0.8), 0.6)          # 1096 : un coup de combat ; 1097 : punchy
    if ral:                                               # le ralenti : aspiration, cœur, le coup rejoué grave
        a = att[ral['i']]
        rrl = _rng_coup(g0, 4)
        B.poser(ral['t0'], _f_ralentir(_f_souffle(rrl, sr, 0.6, 300, 3000), 0.5), 0.5)
        for j in range(3):
            B.poser(ral['t0'] + 0.25 + 0.62 * j, _f_coeur(sr), 0.9)
        tc = t_ralenti_impact(ral)
        # 1096 : le coup rejoué est le coup de combat (avant : le coup de 1088, cercle compris sur un dunk)
        son_r = imps[ral['i']]['son'] if ral['i'] < len(imps) else a['genre']
        lent = _f_ralentir(coup_combat_1096(_rng_coup(g0, 10, ral['i']), sr, 'ko' if son_r == 'feu' else son_r, a.get('variante'), 1.0), 0.5)
        I.poser(tc, lent, 0.9 * IMPACT_COMBAT_1090)                                     # 1096 : piste des coups
        B.poser(tc, _f_ralentir(signature_1090(_rng_coup(g0, 11, ral['i']), sr, a), 0.6), 0.75)   # 1090 : le panier, au ralenti
        B.poser(tc, _f_boom(rrl, sr, 2.0, 60), 0.45)
        B.poser(ral['t1'] - 0.3, _f_souffle(rrl, sr, 0.3, 4000, 400, monte=False), 0.4)
    # le K.O. : l'impact, le genou, la chute, les confettis
    rk = _rng_coup(g0, 5)
    fz = S.get('finish')
    if fz:                                                # 1097 : le finish (combo, ralenti, gel, projection)
        sons_finish_1097(B, I, S, fz, g0, sr, n)
    else:
        # 1095 : l'impact ÉNORME (marteau + craquement + sub qui plonge), ses ÉCHOS ping-pong, puis le RALENTI SONORE
        tko = ko + 0.35
        # 1096 : l'impact énorme est un coup de combat ÉNORME (avant : le coup de dunk de 1088, son CERCLE compris — un K.O.
        # qui tintait, dans ses échos et dans son ralenti) ; le sub qui plonge reste, les échos sont assombris (sous 1,2 kHz)
        enorme = _f_norm(_f_mix(coup_combat_1096(rk, sr, 'ko', None, 0.85), 1.0, _f_boom(rk, sr, 1.8, 60), 0.9))
        I.poser(tko, enorme, 1.15)
        I.x += _s_stereo(_f_echo_1096(_s_place_1095(enorme, int(tko * sr), n), sr, 0.35)[:n] - _s_place_1095(enorme, int(tko * sr), n), 0.0) * 0.5
        I.poser(tko + 0.06, _f_ralentir(coup_combat_1096(rk, sr, 'ko', None, 0.85), 0.42), 0.5)
        B.poser(tko + 0.04, _f_ralentir(_f_souffle(rk, sr, 0.35, 2500, 300, monte=False), 0.5), 0.35)
        B.poser(ko + 0.8, _f_mix(_f_corps(sr, 80, 30, 0.35, 0.1, 2.5), 1.0, _f_claque(rk, sr, 300, 1800, 0.02), 0.4), 0.7, 0.3)
        B.poser(ko + 1.85, _f_mix(_f_corps(sr, 70, 28, 0.5, 0.12, 3.0), 1.0, _f_claque(rk, sr, 200, 1500, 0.03), 0.5,
                                  _f_panneau(rk, sr), 0.2), 0.85, 0.3)
        for j in range(10):
            B.poser(ko + 0.95 + 0.04 * j, _f_mix(_f_transitoire(rk, sr, 1500, 0.003), 1.0, _f_claque(rk, sr, 800, 4000, 0.01), 0.6), 0.3,
                    float(rk.uniform(-0.8, 0.8)))
    # la fiche, la fin
    B.poser(S['carte'] + 0.1, _f_souffle(rk, sr, 0.4, 5000, 400, monte=False), 0.4)
    for j, dt in enumerate((0.3, 0.65)):
        B.poser(S['carte'] + dt, _f_mix(_f_corps(sr, 300, 180, 0.08, 0.02, 1.5), 1.0, _f_transitoire(rk, sr, 3000), 0.3), 0.45, (-0.3, 0.3)[j])
    # 1093 : la fin sur deux cloches de bois sous 1,5 kHz (avant : FM de rapport 3,5 à 784 et 1 175 Hz, bandes latérales aiguës)
    B.poser(S['fin'] + 0.15, _f_mix(_f_cloche(sr, 67, 1.2), 0.5, _f_cloche(sr, 74, 1.2), 0.35), 0.35)
    ir = _s_ir(1.3, sr, _rng_coup(g0, 6), sombre=0.6)
    B.x += stingers_1098(S, n, sr)[0]                     # 1098 : les stingers (même réverbe, même porte que le reste)
    # 1095 : le HIT-STOP — tout se tait 30 à 60 ms avant les gros coups (la réverbe aussi), les impacts claquent ensuite
    # (la porte s'ouvre À l'instant du coup : le coup lui-même n'est jamais coupé ; les queues des coups précédents, si)
    porte = porte_hitstop_1095(silences_son_1095(S), n, sr, plancher=0.0)
    # 1096 : les coups ont leur réverbe courte de salle (coup_combat_1096) : ils ne passent plus par la grande réverbe de
    # 1,3 s (un coup qui « sonne » dans une halle) ; un soupçon seulement (−14 dB par rapport à avant) pour la cohésion
    # 1097 : le bus des coups (compression qui laisse passer le transitoire, saturation douce)
    I.x = bus_coups_1097(I.x, sr)
    return (B.x + _s_conv(B.x, ir) * 0.16 + I.x + _s_conv(I.x, ir) * 0.032) * porte[:, None]


def _f_clameur(rng, sr, d, force):
    """Une clameur (stéréo) : la salle crie (formants, mille voix) ; plus de sifflets depuis le 19/12/2026."""
    import numpy as np
    k = int(d * sr)
    t = np.arange(k) / sr
    out = np.zeros((k, 2))
    for c in (0, 1):
        N = _s_long(k + 2048)
        f = np.maximum(np.fft.rfftfreq(N, 1.0 / sr), 1e-3)
        bp = lambda lo, hi, o: 1 / np.sqrt(1 + (lo / f) ** (2 * o)) / np.sqrt(1 + (f / hi) ** (2 * o))   # noqa: E731
        H = bp(300, 3800, 2) + 1.2 * bp(600, 900, 3) + 0.9 * bp(1000, 1400, 3) + 0.4 * bp(2300, 2900, 3)
        x = np.fft.irfft(np.fft.rfft(rng.standard_normal(k), N) * H, N)[:k]
        out[:, c] = _f_norm(x) * (1 + 0.25 * _s_bruit_lent(rng, k, sr, 12))
    e = np.minimum(1, t / 0.12) * np.exp(-t / (d / 2.5))
    out *= e[:, None]
    if force > 0.8:
        for _ in range(1 + int(force > 1.1)):
            dd = rng.uniform(0.5, 0.9)
            tw = _f_t(sr, dd)
            fw = rng.uniform(2400, 3400) + 200 * tw / dd
            # 19/12/2026 : les sifflets de la foule sont coupés (amplitude 0) ; les tirages restent pour ne rien décaler.
            s = np.sin(2 * np.pi * np.cumsum(fw * (1 + 0.01 * np.sin(2 * np.pi * 6 * tw))) / sr) * np.sin(np.pi * tw / dd) * 0.0
            i0 = int(rng.uniform(0.05, 0.4) * sr)
            j = min(k - i0, len(s))
            if j > 0:
                out[i0:i0 + j] += _s_stereo(s[:j], float(rng.uniform(-0.7, 0.7)))
    return out * force


def _f_ohhh(rng, sr, d, montant=True, voix=14):
    """Le « OHHH » de la salle : des voix (voyelle « o » : formants 500 / 850 Hz) qui montent ensemble ; stéréo large."""
    import numpy as np
    k = int(d * sr)
    t = np.arange(k) / sr
    u = t / d
    out = np.zeros((k, 2))
    for v in range(voix):
        f0 = rng.uniform(140, 270)
        mont = 2 ** ((rng.uniform(3, 5) if montant else -rng.uniform(1, 3)) / 12 * u ** 0.8)
        f = f0 * mont * (1 + 0.01 * np.sin(2 * np.pi * rng.uniform(4.5, 6) * t + rng.uniform(0, 6)))
        ph = 2 * np.pi * np.cumsum(f) / sr
        s = np.zeros(k)
        s1, s0, c2 = np.sin(ph), np.zeros(k), 2 * np.cos(ph)   # sin(h·ph) par récurrence (Tchebychev)
        for h in range(1, 9):
            fh = h * f0 * mont[k // 2]
            ga = np.exp(-((fh - 500) / 160) ** 2) + 0.7 * np.exp(-((fh - 850) / 200) ** 2) + 0.08 * np.exp(-((fh - 2500) / 400) ** 2) + 0.02
            s += ga * s1
            s1, s0 = c2 * s1 - s0, s1
        dep = int(rng.uniform(0, 0.08) * sr)
        ev = np.clip((t - dep / sr) / 0.25, 0, 1) * np.minimum(1, (d - t) / 0.3)
        out += _s_stereo(s * ev, float(rng.uniform(-0.8, 0.8)))
    souffle = np.stack([_s_filtre(rng.standard_normal(k), sr, lo=400, hi=1000) for _ in (0, 1)], axis=1)
    out = _f_norm(out.ravel()).reshape(out.shape) + _f_norm(souffle.ravel()).reshape(souffle.shape) * 0.25 * np.minimum(1, u / 0.3)[:, None]
    return out * np.minimum(1, (d - t) / 0.3)[:, None]


def _f_applaudissements(rng, sr, d, densite, force):
    """Applaudissements (stéréo) : des claquements de mains tirés au hasard (graine), quatre timbres."""
    import numpy as np
    k = int(d * sr)
    out = np.zeros((k, 2))
    noyaux = []
    for j in range(4):
        m = int(0.015 * sr)
        nz = _s_filtre(rng.standard_normal(m), sr, lo=700 + 400 * j, hi=3000 + 1500 * j)
        noyaux.append(_f_norm(nz * np.exp(-np.arange(m) / (0.0025 * sr))))
    N = _s_long(k + len(noyaux[0]))
    Hn = [np.fft.rfft(h, N) for h in noyaux]
    for c in (0, 1):
        X = 0
        for j in range(4):                               # quatre trains d'impulsions, une seule FFT inverse
            nb = int(densite * d / 4)
            pos = rng.integers(0, k, nb)
            imp = np.zeros(k)
            imp[pos] = rng.uniform(0.3, 1.0, nb) * np.exp(-pos / (d * sr / 1.6))
            X = X + np.fft.rfft(imp, N) * Hn[j]
        out[:, c] = np.fft.irfft(X, N)[:k]
    t = np.arange(k) / sr
    return out * (np.minimum(1, t / 0.08) * np.minimum(1, (d - t) / 0.3))[:, None] * force / max(1.0, np.sqrt(densite / 60))


def foule_son(S, n, sr=48000):
    """1088 : la foule (stéréo) — nappe multi-bandes + murmures (suit excitation(S, t)), clameurs, OHHH, applaudissements."""
    import numpy as np
    g0 = graine(S['id']) + 1089
    rf = _rng_coup(g0, 0)
    tt = np.arange(n) / sr
    tg = np.arange(0, n / sr + 0.02, 0.01)
    niv = 0.22 + 0.78 * np.interp(tt, tg, excitation(S, tg))     # (calculée toutes les 10 ms)
    gel, ral, ko = S.get('gel'), S.get('ralenti'), S['ko']
    if gel:
        niv[(tt >= gel['t0'] + 0.04) & (tt < gel['t1'])] *= 0.3
    if ral:
        niv[(tt >= ral['t0']) & (tt < ral['t1'])] *= 0.55
    fz = S.get('finish')
    if fz:                                               # 1097 : la salle retient son souffle jusqu'au combo, puis au coup final
        niv[(tt >= S['rounds'][-1]['t_fin'] + 0.3) & (tt < fz['coups'][0]['t'])] *= 0.35
        niv[(tt >= fz['silence'][0]) & (tt < fz['ko_txt'])] *= 0.25
    else:
        niv[(tt >= S['rounds'][-1]['t_fin'] + 0.3) & (tt < ko + 0.35)] *= 0.35      # la salle retient son souffle
    for su in S.get('supers') or []:                     # 1093 : pendant la charge, la salle retient son souffle puis monte
        m = (tt >= su['t0']) & (tt < su['t'])
        niv[m] *= 0.45 + 0.55 * np.clip((tt[m] - su['t0']) / max(0.05, su['t'] - su['t0']), 0, 1) ** 1.5
    niv *= np.interp(tt, [S['carte'], S['carte'] + 1.5], [1.0, 0.55])            # la fiche : la salle se calme
    niv = _s_moy(niv, 0.05 * sr)
    # la nappe et les murmures en une seule passe : un gabarit spectral qui bouge, trame par trame
    bandes = ((180, 600, 1.0), (600, 2000, 0.8), (2000, 5500, 0.3))
    murm = (330, 480, 690, 980, 1400, 2100)
    out = np.zeros((n, 2))
    f_ = np.fft.rfftfreq(2048, 1.0 / sr)
    gab = np.array([w / np.sqrt(1 + (lo / np.maximum(f_, 1)) ** 4) / np.sqrt(1 + (f_ / hi) ** 4) for lo, hi, w in bandes]
                   + [0.5 * np.exp(-(np.log2(np.maximum(f_, 1) / fc) ** 2) / (2 * 0.12 ** 2)) for fc in murm])
    for c in (0, 1):
        ng = n // 256 + 2                                # les poids, sur une grille de 256 échantillons
        Wt = np.array([1 + 0.25 * _s_bruit_lent(rf, ng, sr / 256, 0.5) for _ in bandes]
                      + [np.maximum(0, 0.4 + _s_bruit_lent(rf, ng, sr / 256, rf.uniform(3.5, 6.5))) ** 1.5 for _ in murm])
        out[:, c] = _s_filtre_var(rf.standard_normal(n), 0, sr, reponse=lambda f, i, Wt=Wt: Wt[:, i // 256].T @ gab)
    out = out / (np.sqrt((out ** 2).mean()) + 1e-12) * 0.25 * niv[:, None]
    F = _Piste(n, sr)
    att = S['attaques']
    F.poser(0.0, _f_clameur(_rng_coup(g0, 1), sr, 2.6, 1.0))
    for r in S['rounds']:
        F.poser(r['t0'] + 0.05, _f_clameur(_rng_coup(g0, 2, r['q']), sr, 1.2, 0.45))
    for r in S['rounds'][:-1]:                            # 1098 : la salle crie et applaudit au stinger de fin de round
        rs_, (dc, fc, da, de, fa) = _rng_coup(g0, 1098, r['q']), STINGER_1098['foule']
        F.poser(r['t_fin'] + 0.03, _f_clameur(rs_, sr, dc, fc), 0.9)
        F.poser(r['t_fin'] + 0.06, _f_applaudissements(rs_, sr, da, de, fa))
    for i, a in enumerate(att):
        rc = _rng_coup(g0, 10, i)
        g_ = a['genre']
        cote = -0.25 if a['qui'] == 0 else 0.25
        su = next((x for x in S.get('supers') or [] if x['i'] == i), None)
        if su:                                           # 1093 : la salle se lève (« OHHH » qui monte), clameur maximale
            ru = _rng_coup(g0, 1093, i)
            F.poser(su['t0'] + 0.1, _f_ohhh(ru, sr, max(0.4, su['t'] - su['t0'] - 0.05), montant=True, voix=18), 0.75)
            F.poser(su['t'] + 0.03, _f_clameur(ru, sr, 3.2, 1.5), 1.25, cote)
            F.poser(su['t'] + 0.08, _f_clameur(ru, sr, 2.4, 1.2), 0.8, -cote)
            F.poser(su['t'] + 0.5, _f_applaudissements(ru, sr, 2.0, 260, 0.6), 1.0, cote)
            continue
        run = serie_en_cours(att, i)[1] if a['pts'] > 0 else 0
        if g_ in ('3', 'dunk'):
            F.poser(a['t'] + 0.05, _f_clameur(rc, sr, 2.2 if g_ == 'dunk' else 1.8, 1.0 if g_ == 'dunk' else 0.9), 1.0, cote)   # 1090 : 3 pts, plus de clameur
        if g_ == 'contre':
            F.poser(a['t'] + 0.04, _f_ohhh(rc, sr, 0.9, montant=False), 0.55)
            F.poser(a['t'] + 0.05, _f_clameur(rc, sr, 1.0, 0.45), 1.0, cote)
        if run >= SERIE_MIN:
            F.poser(a['t'] + 0.02, _f_ohhh(rc, sr, 1.3, montant=True), min(1.0, 0.45 + 0.08 * (run - SERIE_MIN)))
        elif g_ == '2' and a['pts'] > 0:
            F.poser(a['t'] + 0.1, _f_applaudissements(rc, sr, 0.9, 120, 0.35), 1.0, cote)
        elif g_ == 'lf':
            F.poser(a['t'] + 0.08, _f_applaudissements(rc, sr, 0.5, 60, 0.2), 1.0, cote)
    if gel:
        F.poser(gel['t1'], _f_clameur(_rng_coup(g0, 3), sr, 1.6, 0.9))
    if ral:
        F.poser(ral['t1'], _f_clameur(_rng_coup(g0, 4), sr, 1.4, 0.8))
    for j, e in enumerate(S.get('esquives') or []):      # 1094 : la salle souffle à l'esquive (« ohh » qui retombe)
        re = _rng_coup(g0, 1094, j)
        F.poser(e['t'] + 0.03, _f_ohhh(re, sr, 0.7, montant=False, voix=8), 0.3, -0.2 if e['qui'] == 0 else 0.2)
    for j, ev in enumerate(S.get('reculs') or []):       # 1094 : la salle se lève quand il tombe
        if ev['type'] in ('sol', 'genou') and ev['genre'] != 'super':
            F.poser(ev['t_sol'] + 0.02, _f_clameur(_rng_coup(g0, 1095, j), sr, 1.4, 0.8), 0.8, -0.25 if ev['qui'] == 0 else 0.25)
    # 1094 : la corne finale, puis la CLAMEUR de la salle qui enfle jusqu'au K.O.
    rfin = _rng_coup(g0, 1094, 99)
    rk = _rng_coup(g0, 5)
    if fz:
        # 1097 : la clameur enfle sur le combo (« OHHH » qui monte à chaque coup), se tait au silence tendu, puis la
        # CLAMEUR MAXIMALE quand « K.O. » claque (deux clameurs, toute la salle debout), applaudissements nourris
        F.poser(S['rounds'][-1]['t_fin'] + 0.22, _f_clameur(rfin, sr, max(1.0, fz['silence'][0] - S['rounds'][-1]['t_fin'] - 0.2), 0.9), 0.6)
        for j, c in enumerate(fz['coups']):
            F.poser(c['t'] + 0.02, _f_ohhh(_rng_coup(g0, 1097, 50 + j), sr, 0.5, montant=True, voix=14), 0.35 + 0.15 * j)
        F.poser(fz['tc'] + 0.05, _f_ohhh(rk, sr, 0.9, montant=True, voix=18), 0.5)
        F.poser(fz['ko_txt'], _f_clameur(rk, sr, 4.2, 1.6), 1.3)
        F.poser(fz['ko_txt'] + 0.05, _f_clameur(_rng_coup(g0, 1097, 99), sr, 3.6, 1.4), 1.0, 0.3)
        F.poser(fz['ko_txt'] + 0.25, _f_applaudissements(rk, sr, 4.5, 460, 1.0))
        F.poser(fz['gagne'], _f_clameur(_rng_coup(g0, 1097, 98), sr, 2.0, 1.2), 0.8, -0.3)
    else:
        F.poser(S['rounds'][-1]['t_fin'] + 0.22, _f_clameur(rfin, sr, max(1.2, ko + 0.5 - S['rounds'][-1]['t_fin']), 1.0), 0.75)
        F.poser(ko + 0.38, _f_clameur(rk, sr, 4.0, 1.4))
        F.poser(ko + 0.4, _f_ohhh(rk, sr, 1.2, montant=True, voix=18), 0.6)
        F.poser(ko + 0.6, _f_applaudissements(rk, sr, 4.5, 420, 1.0))
    F.poser(S['carte'] + 0.1, _f_applaudissements(rk, sr, 4.0, 250, 0.45))
    F.poser(S['fin'], _f_applaudissements(rk, sr, 2.0, 150, 0.4))
    x = out + F.x
    x = x * porte_hitstop_1095(silences_son_1095(S), n, sr, plancher=0.1)[:, None]   # 1095 : la salle se tait au hit-stop
    return _s_filtre(x, sr, lo=170, ordre=2)                 # la coupe du bas : la place du kick et de la 808


def _s_niveau(x, cible, sr):
    """Le gain qui met x à la sonie cible (LUFS) ; 1 si silence."""
    l = _s_lufs(x, sr)
    return 1.0 if l <= -69 else 10 ** ((cible - l) / 20)


def mixer_son(mus, fx, foule, sr=48000, fondu_fin=0.4):
    """1088 : le mélange des trois bus (déjà mis à leur sonie) → (n, 2) float32 masterisé : compression légère des
    bus, ducking de la musique (−7 dB au plus) et de la foule (−3 dB) sous les gros impacts, limiteur, LUFS_CIBLE."""
    import numpy as np
    n = len(mus)
    fxc = _s_comp(fx, sr, -14.0, 2.5, 0.002, 0.08)
    fo = _s_comp(foule, sr, -22.0, 2.0, 0.01, 0.2)
    p = (_s_filtre(fxc, sr, lo=200) ** 2).mean(axis=1)    # la clé : les claquements (pas les queues graves des booms)
    lv = 10 * np.log10(np.maximum(_s_moy(p, int(0.01 * sr)), 1e-12))
    dk = np.clip((lv + 17.0) / 7.0, 0, 1)                 # 0 sous −17 dB (les gros impacts seulement), 1 au-dessus de −10 dB
    w = int(0.25 * sr)
    dk = _s_retard(-min_glissant(-dk, w // 2), w // 2)
    dk = np.maximum(_s_moy(dk, 0.004 * sr), _s_retard(_s_moy(dk, w), w // 2))
    gm = 10 ** (-7.0 * dk / 20)
    gf = 10 ** (-3.0 * dk / 20)
    x = mus * gm[:, None] + fxc + fo * gf[:, None]
    x = _s_filtre(_s_comp(x, sr, -12.0, 1.6, 0.01, 0.2), sr, lo=32, ordre=4)   # rien sous 32 Hz (marge)
    k = int(min(fondu_fin, n / sr / 4) * sr)
    if k > 1:
        x[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
    y, _ = _s_master(x, sr)
    return y


_PISTES_1088 = {}


def impacts_son(S):
    """Les instants des coups (vidéo) : la musique leur laisse la place (musique(impacts=…))."""
    out = [a['t'] for a in S['attaques']]
    if S.get('ralenti'):
        out.append(t_ralenti_impact(S['ralenti']))
    if S.get('finish'):                                  # 1097 : les coups du combo (la musique se creuse dessous aussi)
        out += [c['t'] for c in S['finish']['coups']]
    return sorted(out + [impact_ko_1097(S)])


def _cle_son(S):
    """La clé de cache de la bande-son : tout ce qui la détermine (instants, genres, variantes, graine)."""
    brut = json.dumps([S['id'], S['duree'], S['ko'], S['carte'], S['fin'], S['rounds'], S.get('ralenti'), S.get('gel'), S.get('supers'),
                       S.get('esquives'), S.get('reculs'), S.get('finish'),       # 1094 ; 1097 : le finish
                       [(a['t0'], a['t'], a['t1'], a['genre'], a.get('variante'), a['qui'], a['pts']) for a in S['attaques']]],
                      sort_keys=True, default=str)
    return hashlib.sha256(brut.encode()).hexdigest()


def pistes_son(S):
    """1088 : les trois bus de la bande-son complète, chacun à sa sonie (NIVEAUX_BUS_1088), + les sections et les gains
    (la version courte réutilise effets et foule et rejoue la musique avec le même gain) ; en cache (un seul match)."""
    import video_basket as VB
    cle = _cle_son(S)
    if cle in _PISTES_1088:
        return _PISTES_1088[cle]
    SR = VB.SR
    n = -(-(int(S['duree'] * SR) + SR // 2) // 4800) * 4800      # un multiple de 4800 (2^6·3·5²) : des FFT rapides
    secs = sections_son(S)
    mus = musique(secs, n, graine(S['id']) + 1088, SR, impacts_son(S), silences_son_1095(S))   # 1095 : + les hit-stops
    fx = effets_son(S, n, SR)
    st = part_stingers_1098(S, n, SR)                             # 1098 : la part des stingers dans les effets
    fo = foule_son(S, n, SR)
    gains = {'musique': _s_niveau(mus, NIVEAUX_BUS_1088['musique'], SR), 'effets': _s_niveau(fx, NIVEAUX_BUS_1088['effets'], SR),
             'foule': _s_niveau(fo, NIVEAUX_BUS_1088['foule'], SR)}
    P = {'cle': cle, 'n': n, 'sections': secs, 'gains': gains, 'musique': (mus * gains['musique']).astype('float32'),
         'effets': (fx * gains['effets']).astype('float32'), 'foule': (fo * gains['foule']).astype('float32'),
         'stingers': (st['x'] * gains['effets']).astype('float32'), 'sirenes': st['sirenes']}   # 1098
    _PISTES_1088.clear()
    _PISTES_1088[cle] = P
    return P


def bande_son(S):
    """1086, refaite en 1088 (voir le bloc ci-dessus) : la bande-son complète, toute synthétisée ici — la musique
    (trap épique originale, structure calée sur le montage), les bruitages, la foule, mélangés en bus et masterisés
    (≈ −15 LUFS intégrés, crête ≤ −2 dBFS). Déterministe : même scénario = même son. → (n, 2) float32, 48 kHz."""
    P = pistes_son(S)
    if P.get('maitre') is None:
        P['maitre'] = mixer_son(P['musique'], P['effets'], P['foule'])
    return P['maitre']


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


async def _rendre_async(S, url, base, apercu, n_ouvriers, journal, couverture_, args=('--disable-gpu',)):
    """Les scènes, rendues par plusieurs pages en parallèle (une page = un contexte = un processus de rendu) : chaque
    page prend la plus longue scène restante, la pousse image par image dans son ffmpeg (fichier temporaire .mp4
    renommé au succès). → [fichiers des scènes dans l'ordre]."""
    from playwright.async_api import async_playwright
    ff = __import__('video_basket').ffmpeg_bin()
    lw, lh = S.get('taille') or FORMATS['vertical']
    async with async_playwright() as p:
        b = await p.chromium.launch(args=list(args))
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
        morceaux = asyncio.run(_rendre_async(S, url, base, apercu, ouvriers or ouvriers_defaut(), journal, cover, args_navigateur(page)))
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
    S = scenario(m, a, b, att, proj, couleurs_duel(m, P), P.get('numeros') or {}, rates=tirs_manques_1094(P, a, b))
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
    # 1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») : gl par défaut ; 2d et 3d restent au choix, inchangées
    ap.add_argument('--rendu', choices=tuple(PAGES), default=RENDU_DEFAUT,
                    help='1090 : gl (défaut : vrais modèles 3D, WebGL, mouvements captés) ; 1087 : 2d ou 3d (la caméra tourne autour des joueurs)')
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
