#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/video_foot.py — paquet 1059 (17/12/2026, Lucas : « On doit travailler sur les vidéos foot pour les partages »).

« L'ALGO REJOUE LE MATCH » AU FOOT : l'équivalent de la vidéo basket (basket/video_basket.py), en français seulement.
Vidéo verticale 1080×1920, 30 i/s, ~25–35 s, MP4 H.264 + son de stade, même rendu (navigateur + ffmpeg, la fonction
rendre de video_basket, scène foot/video_foot_scene.html) :
  1. l'affiche (les deux noms qui se percutent, compétition, heure de Paris ; « en rodage » pour une coupe) ;
  2. le MATCH TYPE sur un terrain vu en 3/4 : chrono de 0' à 90', les buts tombent minute par minute, le score évolue,
     mi-temps, fin du match ; la barre du % de l'algo (1N2) suit le match ;
  3. l'écran de fin : le % PUBLIÉ de l'algo (le favori avec son %, ou « match nul » si c'est l'issue publiée), le score
     le plus probable, les buts prévus, « les deux équipes marquent » et « plus de 2,5 buts » s'ils sont publiés,
     gamesetalgo.com/foot.
Aucun logo, aucun écusson, aucune marque : les deux équipes en texte.

RÈGLE DU MATCH TYPE (écrite avant le code ; rien ici ne touche aux % publiés) :
  - Le match type respecte les pronostics du document (site/algo/foot.json) :
      * si le 1N2 est publié, son issue la plus probable : le favori gagne (ou le match est nul si le nul est en tête) ;
      * plus de 2,5 buts : si c'est probable (% publié, sinon calculé sur les buts prévus) le match type a au moins
        3 buts, sinon au plus 2 (comme le tennis : s'il y a plus de chance que la moyenne d'un 3e set, la vidéo le montre) ;
      * les deux équipes marquent (seulement s'il est publié) : oui si ≥ 50 %, sinon non.
  - Son score final = le PREMIER score de la liste « scores » du document (les scores les plus probables, dans l'ordre)
    qui respecte tout cela ; s'il n'y en a aucun, le score le plus probable de la grille des buts prévus (loi de Poisson)
    qui le respecte. Si aucun score ne peut tout respecter, on lâche d'abord « les deux équipes marquent », puis
    « plus de 2,5 buts » (jamais l'issue du 1N2).
  - Les minutes des buts sont tirées au sort avec une graine fixée par l'identifiant du match (la même vidéo à chaque
    lancement), de 1' à 89' (ni 45', ni 90'), au moins 4 minutes entre deux buts (si le nombre de buts le permet), avec
    un poids qui croît au fil du match (plus de buts en 2e période, ~56 %) et deux bosses (fin de 1re période, dernières
    minutes). L'ordre des buteurs (quelle équipe marque en premier) est tiré avec la même graine.
  - Le % affiché à la fin est TOUJOURS le % publié. La barre pendant le match part du % publié et suit le score du match
    type (loi de Poisson des buts restants, l'écart de départ avec le % publié s'efface jusqu'à la 90e minute). Sans 1N2
    publié : pas de barre (aucun % non publié n'est montré).
  - Aucun prix, aucun conseil : tous les textes passent un garde-fou (mots interdits) ; s'il y en a un, rien ne part.

1062 (17/12/2026, Lucas : « une accroche dans la première seconde » et « une version au format X ») :
RÈGLE DE L'ACCROCHE (écrite avant le code) : une grosse question à l'écran dès la première image, tirée du seul
pronostic publié du match (déterministe : le même match donne toujours la même question). Notations : q1, qN, q2 le 1N2
publié ; « plus de 2,5 buts » = le % publié, sinon calculé sur les buts prévus (comme le match type) ; D et E les deux
équipes (domicile, extérieur), écrites comme sur le site. La PREMIÈRE règle qui s'applique donne la question :
  1. beaucoup de buts très probables (plus de 2,5 buts ≥ 62 %)      → « Un festival de buts entre D et E ? »
  2. 1N2 publié et le nul en tête                                    → « D – E : et si personne ne gagnait ? »
  3. 1N2 publié, outsider à domicile (q2 − q1 ≥ 8 points)            → « D peut-il faire tomber E ? »
  4. 1N2 publié, gros favori à domicile (q1 ≥ 60 %)                  → « E peut-il créer la surprise ? »
  5. 1N2 publié, favori à domicile (q1 − q2 ≥ 8 points)              → « D va-t-il tenir son rang ? »
  6. 1N2 publié, match serré (écart q1/q2 < 8 points)                → « D – E : qui va craquer ? »
  7. sans 1N2 : « les deux équipes marquent » publié ≥ 50 %          → « D et E vont-ils tous deux marquer ? »
     sans 1N2 : plus de 2,5 buts ≥ 50 %                              → « Un festival de buts entre D et E ? »
     sinon                                                           → « D – E : un match fermé ? »
  Chaque règle a des variantes de plus en plus courtes (sans les noms en dernier) : on prend la première qui tient en
  45 caractères (lisible en une seconde sur un téléphone). Jamais un %, un prix ni un mot de pari : la question passe le
  garde-fou des textes (sinon rien ne part). Le classement n'est pas dans la fiche du match : pas de « choc des sommets ».
  La question est aussi la première ligne du brouillon X et le début du titre du Short YouTube (mêmes limites qu'avant :
  post X ≤ 280, titre ≤ 100 ; sinon on retombe sur l'ancien texte). L'intro dure ACCROCHE_EN_PLUS (0,6 s) de plus.
FORMAT X (1062) : la même scène est rendue dans le même passage en 1080×1350 (4:5) : le terrain est le même dessin
décalé (aucun second calcul du stade ni des joueurs), le tableau, la barre du %, les bandeaux, l'intro et l'écran de fin
sont redisposés pour 1350 px de haut (rien n'est coupé). La verticale part pour Shorts/Reels, la 4:5 avec le brouillon X.

QUAND (le worker Cloudflare lance foot_video.yml) :
  - à la demande (bouton 🎬 de algo/foot.html, administrateur) : --match ID → Telegram privé (et Short YouTube si
    --youtube) ;
  - chaque jour où il y a des matchs foot publiés (worker, videoFootJour, état prive/video/foot_auto.json) : sans
    --match, l'AFFICHE DU JOUR tous championnats (règle de foot/post_foot.py, affiche_jour), seulement un match qui
    commence au moins 30 minutes plus tard → Telegram privé (vidéo + brouillon X), Short YouTube, Reel Instagram. Elle
    remplace l'ancienne vidéo « l'affiche de Ligue des champions du soir » (foot/video_cl.py, plus lancée seule) : un
    soir de Ligue des champions, l'affiche du jour est la plus belle affiche de Ligue des champions (règle).

Usage :
  python foot/video_foot.py [--match ID] [--coffre | --source foot.json] [--youtube] [--essai] [--sortie videos]
                            [--apercu 1.0,8.5,…] [--nom fichier] [--sans-son] [--maintenant ISO] [--sans-x]
  --essai : rend la vidéo, n'envoie rien. --apercu : quelques images PNG aux instants donnés, sans vidéo.
  1062 : deux fichiers, NOM.mp4 (verticale 1080×1920) et NOM_x.mp4 (4:5, 1080×1350) ; --sans-x : la verticale seule.
Journal (public) : l'identifiant du match, des comptes et des oui/non ; jamais un jeton.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import sys
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, "scripts"), os.path.join(RACINE, "basket")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import post_foot as PF  # noqa: E402

PARIS = PF.PARIS
SITE = "https://gamesetalgo.com"
CLE_DOC = "site/algo/foot.json"
CLE_YT = "prive/video/youtube_foot.json"
IPS = 30
MARGE_MIN = 30                       # la vidéo automatique : un match qui commence au moins 30 min plus tard
# chronologie de la vidéo (secondes)
# 1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo ») : avant chaque but, une vraie action (ACTION secondes où
# le chrono avance au ralenti, la dernière partie au ralenti 0,5×), puis la célébration (PAUSE_BUT, chrono arrêté) ; le
# jeu courant est un peu plus court (JEU_MT) pour rester autour de 33 s avec 3 buts.
INTRO, JEU_MT, PAUSE_BUT, PAUSE_MT, FIN_MATCH, CARTE = 3.2, 5.3, 1.5, 1.5, 1.3, 5.6
# 1062 (17/12/2026, Lucas : « une accroche dans la première seconde ») : la question occupe le début de l'intro, qui
# s'allonge de 0,6 s seulement (le reste de l'intro est resserré dans la scène) ; DECALE_INTRO : de combien les noms, le
# VS et « l'algo rejoue le match » arrivent plus tard qu'avant (la scène et le son s'en servent)
ACCROCHE_EN_PLUS, DECALE_INTRO = 0.6, 0.85
INTRO += ACCROCHE_EN_PLUS
ACCROCHE_MAX = 45                    # 1062 : caractères au plus (lisible en une seconde sur un téléphone)
SEUIL_FESTIVAL, ECART_NET, GROS_FAVORI = 0.62, 0.08, 0.60
X_L, X_H = 1080, 1350                # 1062 : la version X (4:5)
ACTION = 2.0                         # 1060 : l'action qui mène au but (le chrono couvre DELTA_ACTION minute pendant ce temps)
DELTA_ACTION = 0.6
ECART_REPRISE = 3.6                  # 1060 : au moins 3,6 s entre un engagement et le but suivant (l'action a le temps de se construire)
BUTS_MAX_PAUSE = 12.0                # 1060 : au-delà de 3 buts, actions et célébrations rétrécissent (12 s au plus en tout)
SLUGS = {"F1": "ligue-1", "E0": "premier-league", "D1": "bundesliga", "I1": "serie-a", "SP1": "liga",
         "F2": "ligue-2", "E1": "championship", "CL": "ligue-des-champions", "EL": "ligue-europa", "ECL": "conference-league"}
NOMS_COMP = {"F1": "Ligue 1", "E0": "Premier League", "D1": "Bundesliga", "I1": "Serie A", "SP1": "Liga", "F2": "Ligue 2",
             "E1": "Championship", "CL": "Ligue des champions", "EL": "Ligue Europa", "ECL": "Conference League"}
# le garde-fou des textes publics (mots coupés : ce fichier ne contient pas les mots eux-mêmes)
MOTS_INTERDITS = re.compile(r"(?<![\wÀ-ÿ])(" + "|".join(["co" + "tes?", "pa" + "ri", "pa" + "rier", "pa" + "riez",
                                                           "mar" + "ch[ée]s?", "pin" + "nacle", "va" + "lue", "mi" + "ses?",
                                                           "book" + "makers?", "b" + "ets?", "pa" + "rions"]) + r")(?![\wÀ-ÿ])", re.I)
TXT = {"rejoue": "L'ALGO REJOUE LE MATCH", "sous": "le match type, fidèle aux pronostics de l'algo", "bandeau": "L'ALGO REJOUE LE MATCH · MATCH TYPE",
       "but": "BUT !", "mt": "MI-TEMPS", "termine": "TERMINÉ", "p1": "1re période", "p2": "2e période",
       "barre": "Le % de l'algo pendant le match type", "nul": "nul", "match_nul": "MATCH NUL", "match_type": "Le match type",
       "avant": "AVANT LE MATCH, L'ALGO DONNE", "probable": "SCORE LE PLUS PROBABLE", "prevus": "BUTS PRÉVUS",
       "btts": "LES DEUX ÉQUIPES MARQUENT", "plus25": "PLUS DE 2,5 BUTS", "plus15": "PLUS DE 1,5 BUT", "plus35": "PLUS DE 3,5 BUTS",
       "rodage": "Coupes d'Europe en rodage : l'algo apprend encore", "en_rodage": "en rodage",
       "publie": "Le % est publié avant le match, puis comparé au résultat.", "paris": "(heure de Paris)",
       "tete": "GAME SET ALGO · FOOT", "adresse": "gamesetalgo.com/foot",
       # 1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo ») : les tirs sans but, le coup d'envoi
       "arret": "ARRÊT DU GARDIEN", "hors_cadre": "HORS CADRE", "envoi": "COUP D'ENVOI", "score_final": "SCORE FINAL"}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
ORDRE_PRINCIPAL = ("btts", "plus2.5", "plus1.5", "plus3.5")
LIB_PRINCIPAL = {"btts": "btts", "plus2.5": "plus25", "plus1.5": "plus15", "plus3.5": "plus35"}


# ------------------------------------------------------------------------------------------------- petits outils
def graine(mid) -> int:
    return int(hashlib.sha256(str(mid).encode()).hexdigest()[:8], 16)


def slug(txt: str, n: int = 90) -> str:
    """Comme foot/pages_foot.slug (le chemin de la page du match)."""
    t = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:n].strip("-")


def chemin_match(m: dict) -> str:
    """Le chemin de la page du match (même règle que foot/pages_foot.chemin_match)."""
    return f"/foot/match/{SLUGS.get(m['div'], 'ligue-1')}-{m['date']}-{slug(m['dom'], 50)}-{slug(m['ext'], 50)}"


def debut(m: dict) -> dt.datetime | None:
    return PF._debut(m)


def nb(x) -> str:
    # 1060 (17/12/2026, Lucas : « Reprend pour finir ») : arrondi comme toFixed(1) de la page foot (1,25 → 1,3 et non 1,2) :
    # la vidéo affiche exactement les buts prévus publiés sur le site
    import decimal
    return str(decimal.Decimal(float(x)).quantize(decimal.Decimal("0.1"), rounding=decimal.ROUND_HALF_UP)).replace(".", ",")


def pc(x) -> int:
    return int(round(100 * float(x)))


def poisson(k: int, l: float) -> float:
    return math.exp(-l) * l ** k / math.factorial(k) if l > 0 else (1.0 if k == 0 else 0.0)


def grille(lam: float, mu: float, n: int = 9) -> dict:
    """{(a, b): probabilité} des scores, loi de Poisson indépendante des buts prévus."""
    return {(a, b): poisson(a, lam) * poisson(b, mu) for a in range(n) for b in range(n)}


def issue(a: int, b: int) -> str:
    return "1" if a > b else "N" if a == b else "2"


def un_n_deux(m: dict) -> dict | None:
    q = (m.get("p") or {}).get("1n2")
    if isinstance(q, dict) and all(isinstance(q.get(k), (int, float)) for k in "1N2"):
        return {k: float(q[k]) for k in "1N2"}
    return None


def favori(m: dict) -> str | None:
    q = un_n_deux(m)
    return max("1N2", key=lambda r: q[r]) if q else None


# ------------------------------------------------------------------------------------------------- le match type
def contraintes(m: dict) -> list:
    """[(nom, test(a, b))] dans l'ordre où on les lâche si aucun score ne les respecte toutes (la dernière jamais)."""
    lam, mu = (float(x) for x in m["buts"])
    p = m.get("p") or {}
    G = grille(lam, mu)
    out = []
    if isinstance(p.get("btts"), (int, float)):
        oui = float(p["btts"]) >= 0.5
        out.append(("btts", lambda a, b, o=oui: (a >= 1 and b >= 1) == o))
    v = p.get("plus2.5")
    v = float(v) if isinstance(v, (int, float)) else sum(x for (a, b), x in G.items() if a + b >= 3)
    plus = v >= 0.5
    out.append(("plus2.5", lambda a, b, o=plus: (a + b >= 3) == o))
    f = favori(m)
    if f:
        out.append(("1n2", lambda a, b, f=f: issue(a, b) == f))
    return out


def score_type(m: dict) -> tuple[int, int, list]:
    """Le score final du match type (règle du module) et les contraintes respectées."""
    lam, mu = (float(x) for x in m["buts"])
    G = grille(lam, mu)
    ordre_grille = [s for s, _ in sorted(G.items(), key=lambda kv: (-kv[1], kv[0]))]
    doc = [(int(s[0]), int(s[1])) for s in (m.get("scores") or [])
           if isinstance(s, (list, tuple)) and len(s) >= 2 and all(isinstance(x, int) for x in s[:2])]
    C = contraintes(m)
    while True:
        tests = [t for _, t in C]
        for s in doc + ordre_grille:
            if all(t(*s) for t in tests):
                return s[0], s[1], [n for n, _ in C]
        if len(C) <= (1 if favori(m) else 0):            # l'issue du 1N2 n'est jamais lâchée (toujours possible seule)
            s = ordre_grille[0]
            return s[0], s[1], []
        C = C[1:]


# ------------------------------------------------------------------------------------------------- 1062 : l'accroche
def proba_plus25(m: dict) -> float:
    """Plus de 2,5 buts : le % publié, sinon calculé sur les buts prévus (même règle que le match type)."""
    v = (m.get("p") or {}).get("plus2.5")
    if isinstance(v, (int, float)):
        return float(v)
    lam, mu = (float(x) for x in m["buts"])
    return sum(x for (a, b), x in grille(lam, mu).items() if a + b >= 3)


def accroche(m: dict) -> dict:
    """1062 (17/12/2026, Lucas : « une accroche dans la première seconde ») : la question du début de la vidéo (règle
    écrite en tête du module). → {"texte", "regle", "seg"} ; seg = [[morceau, 0 | 1 | None]] pour colorer les noms."""
    D, E = str(m["dom"]), str(m["ext"])
    q = un_n_deux(m)
    btts = (m.get("p") or {}).get("btts")
    p25 = proba_plus25(m)
    festival = [f"Un festival de buts entre {D} et {E} ?", f"{D} – {E} : festival de buts ?", "Un festival de buts ?"]
    if p25 >= SEUIL_FESTIVAL:
        regle, V = "festival", festival
    elif q and favori(m) == "N":
        regle, V = "nul", [f"{D} – {E} : et si personne ne gagnait ?", "Et si personne ne gagnait ?"]
    elif q and q["2"] - q["1"] >= ECART_NET:
        regle, V = "outsider_domicile", [f"{D} peut-il faire tomber {E} ?", f"{D} peut-il créer l'exploit ?", "L'exploit à domicile ?"]
    elif q and q["1"] >= GROS_FAVORI:
        regle, V = "gros_favori", [f"{E} peut-il créer la surprise ?", f"Qui pour arrêter {D} ?", "La surprise est-elle possible ?"]
    elif q and q["1"] - q["2"] >= ECART_NET:
        regle, V = "favori_domicile", [f"{D} va-t-il tenir son rang ?", f"{D} va-t-il confirmer ?", "Le favori va-t-il confirmer ?"]
    elif q:
        regle, V = "serre", [f"{D} – {E} : qui va craquer ?", "Match serré : qui va craquer ?"]
    elif isinstance(btts, (int, float)) and float(btts) >= 0.5:
        regle, V = "btts", [f"{D} et {E} vont-ils tous deux marquer ?", "Les deux équipes vont-elles marquer ?"]
    elif p25 >= 0.5:
        regle, V = "festival", festival
    else:
        regle, V = "ferme", [f"{D} – {E} : un match fermé ?", "Un match fermé ?"]
    texte = next((v for v in V if len(v) <= ACCROCHE_MAX), V[-1])
    # les morceaux : chaque nom (le plus long d'abord, au cas où l'un contient l'autre) garde la couleur de son équipe
    seg, i = [], 0
    noms = sorted([(D, 0), (E, 1)], key=lambda x: -len(x[0]))
    while i < len(texte):
        trouve = next(((n, e) for n, e in noms if n and texte.startswith(n, i)), None)
        if trouve:
            seg.append([trouve[0], trouve[1]])
            i += len(trouve[0])
        else:
            if seg and seg[-1][1] is None:
                seg[-1][0] += texte[i]
            else:
                seg.append([texte[i], None])
            i += 1
    return {"texte": texte, "regle": regle, "seg": seg}


def poids_minute(g: int) -> float:
    """Poids d'un but à la minute g : croît au fil du match ; bosses en fin de 1re période et dans les dernières minutes."""
    w = 1.0 + 0.6 * g / 90
    if 40 <= g <= 44:
        w += 0.3
    if g >= 85:
        w += 0.4
    return w


MINUTES = [g for g in range(1, 90) if g != 45]
ECART_BUTS = 4


def minutes_buts(mid, a: int, b: int) -> list[tuple[int, int]]:
    """[(minute, équipe 0/1)] triés : tirage déterministe (graine = id du match), sans remise, poids poids_minute."""
    rng = random.Random(graine(mid))
    n = min(a + b, len(MINUTES))
    pool, mins = list(MINUTES), []
    for _ in range(n):
        w = [poids_minute(g) for g in pool]
        x = rng.random() * sum(w)
        k = 0
        while k < len(pool) - 1 and x > w[k]:
            x -= w[k]
            k += 1
        g = pool.pop(k)
        mins.append(g)
        reste = [x for x in pool if abs(x - g) >= ECART_BUTS]          # au moins 4 minutes entre deux buts (si possible)
        if len(reste) >= n - len(mins):
            pool = reste
    eq = [0] * a + [1] * b
    rng.shuffle(eq)
    return list(zip(sorted(mins), eq))


def proba_live(diff: int, lam_r: float, mu_r: float) -> list[float]:
    """[P(1), P(N), P(2)] du résultat final, l'écart actuel connu, buts restants de Poisson."""
    p = [0.0, 0.0, 0.0]
    for i in range(11):
        pi = poisson(i, lam_r)
        for j in range(11):
            d = diff + i - j
            p[0 if d > 0 else 1 if d == 0 else 2] += pi * poisson(j, mu_r)
    s = sum(p) or 1.0
    return [x / s for x in p]


# ------------------------------------------------------------------------------------------------- chronologie
class Chrono:
    """Minute de jeu → temps de la vidéo : intro, 45 minutes en JEU_MT s, le chrono s'arrête à chaque but (PAUSE_BUT)
    et à la mi-temps (PAUSE_MT), puis la fin du match et l'écran de fin.
    1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo ») : juste avant chaque but, la dernière fraction de
    minute (DELTA_ACTION) dure ACTION secondes : le temps de montrer l'action (passes, frappe, ralenti)."""

    def __init__(self, minutes: list[int]):
        n = len(minutes)
        k = min(1.0, BUTS_MAX_PAUSE / (n * (PAUSE_BUT + ACTION))) if n else 1.0
        self.pause_but = PAUSE_BUT * k
        self.action = ACTION * k
        # 1060 : moins de buts, des mi-temps un peu plus longues (un 0-0 dure encore ~26 s)
        self.jeu_mt = JEU_MT + 0.6 * max(0, 3 - n)
        self.v = 45.0 / self.jeu_mt                                  # minutes de jeu par seconde
        self.pauses = sorted([(float(g), self.pause_but) for g in minutes] + [(45.0, PAUSE_MT)])
        arrets = sorted({0.0, 45.0} | {float(g) for g in minutes})
        self.ralentis = []                                            # [(g - δ, g, durée)] : l'action avant chaque but
        ecart = ECART_REPRISE * max(0.6, k)
        for g in sorted(float(x) for x in minutes):
            avant = max(a for a in arrets if a < g)
            d = min(DELTA_ACTION, (g - avant) / 2)
            # un but peu après un engagement : l'action dure un peu plus (jamais moins que ACTION)
            self.ralentis.append((g - d, g, max(self.action, ecart - (g - d - avant) / self.v)))
        self.fin_jeu = self.video(90.0)
        self.duree = self.fin_jeu + FIN_MATCH + CARTE

    def video(self, g: float) -> float:
        g = min(max(g, 0.0), 90.0)
        t = INTRO + g / self.v + sum(d for q, d in self.pauses if q < g - 1e-9)
        for a, b, d in self.ralentis:
            t += min(1.0, max(0.0, (g - a) / (b - a))) * (d - (b - a) / self.v)
        return t

    def debut_pause(self, q: float) -> float:
        return self.video(q)

    def segments(self) -> list:
        """[[t0, t1, g0, g1]] : la scène retrouve la minute de jeu à chaque image (g constant pendant une pause)."""
        P = dict(self.pauses)
        pts = sorted({0.0, 90.0} | set(P) | {a for a, _, _ in self.ralentis})
        out = []
        for a, b in zip(pts, pts[1:]):
            t0 = self.video(a) + P.get(a, 0.0)
            out.append([round(t0, 4), round(self.video(b), 4), a, b])
            if b in P and b < 90:
                out.append([round(self.video(b), 4), round(self.video(b) + P[b], 4), b, b])
        return out

    def minute(self, t: float) -> float:
        for t0, t1, g0, g1 in self.segments():
            if t0 <= t <= t1:
                return g0 if t1 <= t0 else g0 + (g1 - g0) * (t - t0) / (t1 - t0)
        return 0.0 if t < INTRO else 90.0


def eo(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def courbe(m: dict, ch: Chrono, buts: list, n_images: int) -> list | None:
    """Le % de l'algo (1, N, 2) à chaque image du match type ; None si le 1N2 n'est pas publié (rien d'inventé)."""
    q = un_n_deux(m)
    if not q:
        return None
    lam, mu = (float(x) for x in m["buts"])
    pub = [q["1"], q["N"], q["2"]]
    p0 = proba_live(0, lam, mu)
    decal = [pub[i] - p0[i] for i in range(3)]

    def brut(g, nd, ne):
        r = max(0.0, 90.0 - g) / 90.0
        p = proba_live(nd - ne, lam * r, mu * r)
        p = [min(0.995, max(0.005, p[i] + decal[i] * r)) for i in range(3)]
        s = sum(p)
        return [x / s for x in p]
    tb = [(ch.video(g), e) for g, e in buts]
    out, cache = [], {}
    final = [0, 0]
    for _, e in buts:
        final[e] += 1
    fin = [1.0 if issue(*final) == k else 0.0 for k in "1N2"]
    for k in range(n_images):
        t = k / IPS
        if t < INTRO:
            v = pub
        elif t >= ch.fin_jeu:
            avant = brut(90.0, *final)
            u = eo((t - ch.fin_jeu) / 0.4)
            v = [avant[i] + (fin[i] - avant[i]) * u for i in range(3)]
        else:
            g = ch.minute(t)
            sc = [0, 0]
            dernier = None
            for (tg, e) in tb:
                if tg <= t:
                    sc[e] += 1
                    dernier = (tg, e)
            v = brut(g, *sc)
            if dernier and t - dernier[0] < 0.35:                   # le % glisse vers sa nouvelle valeur après un but
                tg, e = dernier
                cle = (tg, e)
                if cle not in cache:
                    sp = list(sc)
                    sp[e] -= 1
                    cache[cle] = brut(ch.minute(tg), *sp)
                u = eo((t - tg) / 0.35)
                v = [cache[cle][i] + (v[i] - cache[cle][i]) * u for i in range(3)]
        out.append([round(100 * x, 1) for x in v])
    return out


# ------------------------------------------------------------------------------------------------- 1060 : le film
# 1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo ») : le jeu n'est plus une errance de points dessinée dans
# le navigateur. Ici, image par image et avec la graine du match (la même vidéo à chaque lancement), on simule les 22
# joueurs et le ballon : passes entre coéquipiers (le ballon va de pied en pied), pressing, replis, pertes de balle, tirs
# arrêtés ou hors cadre (le score ne bouge pas), et avant chaque but du match type une vraie action (2 à 4 passes, centre
# ou frappe) : le ballon franchit la ligne exactement à la minute du but, le gardien plonge du mauvais côté. On calcule
# aussi la caméra (suivi doux du ballon, zoom 1,15–1,45×, ralenti 0,5× sur le but). La scène ne fait que dessiner.
# Rien ne change dans le match type : le score, les minutes et l'équipe de chaque but viennent de score_type/minutes_buts.
PW, PL = 68.0, 105.0
# 4-3-3 : (x, profondeur depuis sa propre ligne de but) ; 0 = gardien, 1-4 défense, 5-7 milieu, 8-10 attaque
FORM433 = [(34.0, 4.5), (10.0, 20.0), (26.0, 16.5), (42.0, 16.5), (58.0, 20.0), (19.0, 34.0), (34.0, 30.0), (49.0, 34.0),
           (12.0, 49.0), (34.0, 52.0), (56.0, 49.0)]
VOL_TIR = 0.42                       # durée (temps du film) de la frappe du but, ralentie à l'écran
RALENTI_AVANT, RALENTI_APRES = 0.95, 0.55
COUPE = 0.22                         # la coupure (volet) a lieu COUPE s avant chaque engagement après un but
VCOURSE = 17.0                       # m/s (temps du film) : les courses de l'action (le film est un résumé accéléré)
TIRS_MAX = 4                         # tirs sans but (arrêts, hors cadre) dans le match, au plus


def _lisse(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _Y(e: int, d: float) -> float:
    """Profondeur d depuis la ligne de but de l'équipe e → Y du terrain (l'équipe 0 défend en bas, Y = 105)."""
    return PL - d if e == 0 else d


def _D(e: int, y: float) -> float:
    return PL - y if e == 0 else y


def _X(e: int, x: float) -> float:
    return x if e == 0 else PW - x


def _s_proj(y: float) -> float:
    """L'échelle de la projection en 3/4 de la scène (sOf) à la profondeur y : 1 sur la ligne du bas, 0,6 au fond."""
    return 1.0 / (1.0 + (1 / 0.6 - 1) * (1 - y / PL))


def depart(e: int, engage: bool) -> list:
    """Les 11 de l'équipe e à l'engagement (dans leur moitié ; l'avant-centre au rond central s'ils engagent)."""
    out = []
    for i, (x, d) in enumerate(FORM433):
        dd = 4.0 if i == 0 else (50.5 if i >= 8 else min(d * 0.85, 40.0))   # 1060 : les attaquants sur la ligne médiane
        out.append([_X(e, x), _Y(e, dd)])
    if engage:
        out[9] = [34.0, _Y(e, 52.0)]
        out[8] = [_X(e, 29.0), _Y(e, 51.0)]
    return out


def film(mid, ch: Chrono, ev: list, lam: float, mu: float, n: int) -> dict:
    """Le film du match type : positions des 22 joueurs, du ballon et de la caméra à chaque image (voir plus haut)."""
    rng = random.Random(graine(mid) + 1060)
    dt0 = 1.0 / IPS
    t_mt, d_mt, fin_jeu = ch.video(45.0), PAUSE_MT, ch.fin_jeu
    ra = min(RALENTI_AVANT, 0.1 + 0.55 * ch.action)
    lents = [(v["t"] - ra, v["t"] + RALENTI_APRES) for v in ev]

    def taux(t):
        r = 1.0
        for a, b in lents:
            if a - 0.2 < t < b + 0.25:
                r = min(r, 1 - 0.5 * _lisse(min((t - a + 0.2) / 0.2, (b + 0.25 - t) / 0.25)))
        return r
    st = [0.0]
    for k in range(n + 1):
        st.append(st[-1] + taux(k * dt0) * dt0)

    def sim(t):
        x = min(max(t * IPS, 0.0), n - 1e-6)
        i = int(x)
        return st[i] + (st[i + 1] - st[i]) * (x - i)

    # engagements, coupures (volets), fêtes
    reprises, coupes, fetes = [(INTRO, 0)], [], []
    for i, v in enumerate(ev):
        fin_f = v["t"] + v["d"]
        bornes = [x for x in (t_mt, fin_jeu) if x >= v["t"] - 1e-6]
        prochain = min(bornes)
        if prochain - fin_f < 0.8:                        # la mi-temps ou la fin arrive : pas d'engagement entre deux
            fetes.append((v["t"], prochain if prochain == t_mt else n * dt0 + 1, v["e"], None))
        else:
            fetes.append((v["t"], fin_f - COUPE, v["e"], fin_f))
            reprises.append((fin_f, 1 - v["e"]))
            coupes.append(round(fin_f - COUPE, 3))
    reprises.append((t_mt + d_mt, 1))
    coupes.append(round(t_mt + 0.3, 3))
    reprises.sort()

    def phase(t):
        if t < INTRO:
            return ("avant", 0)
        if t_mt <= t < t_mt + d_mt:
            return ("mt", 1) if t >= t_mt + 0.3 else ("arret", None)
        for (a, b, e, r) in fetes:
            if a <= t < b:
                return ("fete", e)
            if r is not None and b <= t < r:
                return ("pose", 1 - e)
        if t >= fin_jeu:
            return ("fin", None)
        return ("jeu", None)

    # les buts : instants (temps du film) de la frappe et du franchissement de la ligne
    plans = []
    for i, v in enumerate(ev):
        sg = sim(v["t"])
        prec = max(r for r, _ in reprises if r <= v["t"] - 1e-6)
        plans.append({"i": i, "e": v["e"], "sg": sg, "ss": sg - VOL_TIR, "sb": max(sim(prec) + 0.02, sg - VOL_TIR - 3.3), "k": rng.choice([2, 3, 3, 4]),
                      "fait": False, "style": "centre" if rng.random() < 0.35 else "frappe", "issue": "but"})
    # les tirs sans but (arrêt ou hors cadre) : au milieu des fenêtres de jeu assez longues, sans toucher au score
    arrets_jeu = sorted([sim(t_mt), sim(fin_jeu)] + [p["sb"] for p in plans])
    fenetres = []
    for r, _ in reprises:
        a = sim(r)
        b = min([x for x in arrets_jeu if x > a + 1e-6], default=sim(fin_jeu))
        if b - a >= 2.6:
            fenetres.append((b - a, a, b))
    for _, a, b in sorted(fenetres, reverse=True)[:TIRS_MAX]:
        # 1060 (17/12/2026, Lucas : « Reprend pour finir ») : le dernier tir finit un peu plus tôt (son étiquette « arrêt »
        # ou « hors cadre » ne croise pas le bandeau TERMINÉ)
        sg = b - rng.uniform(0.55, 0.8) - (0.6 if abs(b - sim(fin_jeu)) < 1e-6 and b - a >= 3.4 else 0.0)
        e = 0 if rng.random() < lam / max(0.1, lam + mu) else 1
        plans.append({"i": None, "e": e, "sg": sg, "ss": sg - 0.5, "sb": max(a + 0.2, sg - 0.5 - 2.8), "k": rng.choice([2, 3]),
                      "fait": False, "style": "centre" if rng.random() < 0.25 else "frappe", "issue": "arret" if rng.random() < 0.55 else "hors"})
    plans.sort(key=lambda p: p["sb"])

    P = [list(p) for p in depart(0, True) + depart(1, False)]
    V = [[0.0, 0.0] for _ in range(22)]
    ph_j = [rng.uniform(0, 6.3) for _ in range(22)]
    B = {"m": "pied", "j": 9, "pos": [34.0, 52.5, 0.0], "next": 0.0, "dir": [0.0, -1.0], "al": 1.0, "dribble": [34.0, 52.5]}
    poss = {"e": 0, "fin": 0.0, "issue": "perte"}
    force, touches, poses, tirs = {}, [], [], []
    plan = [None]
    R = {"j": [], "b": [], "cam": []}
    cam = {"c": [34.0, 22.0, 0.62], "v": [0.0, 0.0, 0.0]}
    eq = lambda j: j // 11  # noqa: E731
    fete_j = {}

    def pos_ballon_pied(j):
        d = B["dir"]
        return [P[j][0] + d[0] * 0.75, P[j][1] + d[1] * 0.75, 0.0]

    def tvid(s):                                          # temps du film → temps de la vidéo
        lo, hi = 0, n
        while lo < hi:
            mi = (lo + hi) // 2
            if st[mi] < s:
                lo = mi + 1
            else:
                hi = mi
        return round(lo * dt0, 3)

    def attaque(e):                                       # sens de l'attaque de l'équipe e (en Y)
        return -1.0 if e == 0 else 1.0

    def ligne_adverse(e):
        return 0.0 if e == 0 else PL

    def proche(e, x, y, sauf=(), gk=False):
        best, dm = None, 1e9
        for j in range(11 * e, 11 * e + 11):
            if j in sauf or (j % 11 == 0 and not gk):
                continue
            d = math.hypot(P[j][0] - x, P[j][1] - y)
            if d < dm:
                best, dm = j, d
        return best, dm

    def lancer(s, t, j_de, cible, s1, h=0.0, z1=0.0, vers=None, genre="p", apres="reception"):
        a = list(B["pos"])
        d = math.hypot(cible[0] - a[0], cible[1] - a[1])
        vmax = 52.0 if genre == "t" or plan[0] is not None else 40.0   # une passe trop longue pour le temps : le receveur vient au ballon
        if vers is not None and d > vmax * (s1 - s) > 0:
            k = vmax * (s1 - s) / d
            cible = [a[0] + (cible[0] - a[0]) * k, a[1] + (cible[1] - a[1]) * k]
        B.update({"m": "vol", "a": a, "b": [cible[0], cible[1], z1], "s0": s, "s1": s1, "h": h, "vers": vers, "apres": apres})
        touches.append([round(t, 3), j_de, genre])
        if vers is not None:
            force[vers] = (cible[0], cible[1], max(13.0, force.get(vers, (0, 0, 0.0, 0))[2]), s1 + 0.05)

    def predit(j, cible, duree, vmax=11.0):
        dx, dy = cible[0] - P[j][0], cible[1] - P[j][1]
        d = math.hypot(dx, dy)
        k = min(1.0, vmax * duree * 0.85 / d) if d > 1e-6 else 0.0
        return [min(PW - 1.5, max(1.5, P[j][0] + dx * k)), min(PL - 1.0, max(1.0, P[j][1] + dy * k))]

    def passe_libre(s, t, j):
        """Une passe à un coéquipier (plus ou moins vers l'avant selon le plan de la possession)."""
        e = eq(j)
        cands, w = [], []
        for r in range(11 * e + 1, 11 * e + 11):
            if r == j:
                continue
            d = math.hypot(P[r][0] - P[j][0], P[r][1] - P[j][1])
            if d < 7 or d > 36:
                continue
            avance = (P[j][1] - P[r][1]) * -attaque(e)          # > 0 : vers le but adverse
            adv = min(math.hypot(P[o][0] - P[r][0], P[o][1] - P[r][1]) for o in range(11 * (1 - e), 11 * (1 - e) + 11))
            bientot = any(p["e"] == e and not p["fait"] and 0 < p["sb"] - s < 2.5 for p in plans)
            pa = 1.0 + max(-0.6, avance / 18.0) * (2.2 if bientot else 0.8) + min(adv, 10) / 8
            cands.append(r)
            w.append(max(0.05, pa))
        if not cands:
            cands, w = [r for r in range(11 * e + 1, 11 * e + 11) if r != j], None
        r = rng.choices(cands, weights=w)[0]
        lead = [P[r][0] + V[r][0] * 0.35 - attaque(e) * 0.0, P[r][1] + V[r][1] * 0.35 + attaque(e) * rng.uniform(1.0, 4.0)]
        d = math.hypot(lead[0] - B["pos"][0], lead[1] - B["pos"][1])
        fl = min(0.72, max(0.25, d / 30.0))
        cible = predit(r, lead, fl)
        lancer(s, t, j, cible, s + fl, h=(2.2 if d > 26 else 0.0), vers=r)

    def nouvelle_possession(e, s):
        p_tir = min(0.6, max(0.25, 0.42 * 2 * (lam if e == 0 else mu) / max(0.1, lam + mu)))
        prochain_plan = next((p["sb"] for p in plans if not p["fait"] and p["sb"] > s), 1e9)
        prochain_plan = min(prochain_plan, sim(t_mt) if s < sim(t_mt) else 1e9, sim(fin_jeu))
        issue = "perte"
        _ = p_tir
        fin = s + rng.uniform(1.6, 3.0)
        if prochain_plan - s < 3.0 and any(p["e"] != e for p in plans if not p["fait"] and p["sb"] > s):
            fin = min(fin, prochain_plan - 0.9)                   # l'équipe qui va marquer récupère le ballon à temps
        poss.update({"e": e, "fin": fin, "issue": issue, "limite": min(prochain_plan - 1.1, fin + 1.6)})

    def recevoir(j, s):
        B.update({"m": "pied", "j": j, "lisse": (s, list(B["pos"])), "next": s + rng.uniform(0.08, 0.26)})
        B["dribble"] = [min(PW - 3, max(3, P[j][0] + rng.uniform(-4, 4))), min(PL - 3, max(3, P[j][1] + attaque(eq(j)) * rng.uniform(2, 7)))]
        if eq(j) != poss["e"]:
            nouvelle_possession(eq(j), s)
        force.pop(j, None)

    def demarrer_plan(p, s, t):
        """L'action du but (ou d'un tir sans but) : une approche balle au pied, puis 2 à 4 passes jusqu'à la frappe ; les
        instants sont calculés d'après la longueur des passes pour que le ballon franchisse la ligne exactement à sg. Le
        tireur est l'attaquant qui atteint le mieux la zone de frappe ; chaque relais est le coéquipier qui peut rejoindre
        à temps son point de passe."""
        e = p["e"]
        gy = ligne_adverse(e)
        into = 1.0 if gy == 0 else -1.0                             # vers le terrain depuis la ligne adverse
        j0 = B["j"]
        b0 = list(B["pos"])
        T = p["ss"] - s
        k = max(0, min(p["k"], int((T - 0.2) / 0.45)))
        if p["style"] == "centre" and k < 2:
            p["style"] = "frappe"
        prof, dx_ = (rng.uniform(11, 17), rng.uniform(-4, 4)) if p["style"] == "frappe" else (rng.uniform(7, 10), rng.uniform(-3, 3))
        cand = [j for j in range(11 * e + 8, 11 * e + 11) if j != j0] if k else [j0]

        def zone(j):                                                 # la zone de frappe dans le couloir du tireur
            lo, hi = (22, 46) if p["style"] == "frappe" else (29, 39)
            return [min(hi, max(lo, P[j][0])) + dx_, gy + into * prof]
        tireur = min(cand, key=lambda j: math.hypot(P[j][0] - zone(j)[0], P[j][1] - zone(j)[1]))
        S_ = zone(tireur)
        if k == 0:                                                   # plus le temps de passer : il frappe d'où il est
            S_ = [b0[0], b0[1]]
        dmax = 0.85 * VCOURSE * max(0.2, T - 0.05)
        dS = math.hypot(S_[0] - P[tireur][0], S_[1] - P[tireur][1])
        if dS > dmax and k:                                          # trop loin : la frappe part d'un peu plus loin
            S_ = [P[tireur][0] + (S_[0] - P[tireur][0]) * dmax / dS, P[tireur][1] + (S_[1] - P[tireur][1]) * dmax / dS]
        # 1060 (17/12/2026, Lucas : « Reprend pour finir ») : une frappe lointaine reste crédible jusqu'à 42 m si elle passe
        # à côté, 38 m si le gardien l'arrête ; au-delà on ne la joue pas (et la foule ne s'enflamme pas pour rien, voir
        # « actions »)
        if p["issue"] != "but" and math.hypot(S_[0] - 34, S_[1] - gy) > (42 if p["issue"] == "hors" else 38):
            p["fait"] = True
            p["abandon"] = True
            return
        W = None
        if p["style"] == "centre":
            gauche = (S_[0] < 34) if rng.random() < 0.3 else (b0[0] < 34)
            W = [rng.uniform(5, 9) if gauche else rng.uniform(59, 63), gy + into * rng.uniform(10, 17)]
        n_inter = max(0, k - 1 - (1 if W else 0))
        signe = rng.choice((-1, 1))
        lat0 = rng.uniform(4, 8)

        def tracer(dep):
            """Les points de passe : des une-deux en zigzag entre le porteur (qui continue sa course) et un soutien,
            jusqu'au point d'où part la dernière passe (≈ 15 m du tireur) ou jusqu'à l'ailier qui centre."""
            fin_pt = W if W else S_
            dx, dy = dep[0] - fin_pt[0], dep[1] - fin_pt[1]
            dd = math.hypot(dx, dy) or 1.0
            ux, uy = dx / dd, dy / dd
            if W:
                dernier = list(W)
            else:
                r_ = min(15.0, dd)
                dernier = [fin_pt[0] + ux * r_ - uy * signe * lat0, fin_pt[1] + uy * r_ + ux * signe * lat0]
            pts = []
            for m in range(n_inter):
                f = (m + 1) / max(1, n_inter)
                z = 0.0 if m == n_inter - 1 else (6.0 if m % 2 == 0 else -6.0) * signe
                x = dep[0] + (dernier[0] - dep[0]) * f - uy * z
                y = dep[1] + (dernier[1] - dep[1]) * f + ux * z
                pts.append([min(63, max(5, x)), min(PL - 3, max(3, y))])
            if W:
                pts.append(list(W))
            if k:
                pts.append(list(S_))
            return pts

        def horaire(dep, pts):
            """(début de la 1re passe, vitesse) : passes à 30 m/s si le temps le permet (l'approche dure le reste)."""
            L = ([math.hypot(pts[0][0] - dep[0], pts[0][1] - dep[1])] + [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]) if pts else []
            tenue = 0.14 * max(0, k - 1) + (0.08 if not W else 0.0)
            besoin = sum(L) / 30.0 + tenue
            if besoin < T - 0.1:
                return p["ss"] - besoin, 30.0, L
            return s + 0.1, max(30.0, sum(L) / max(0.2, T - 0.1 - tenue)), L
        dep = b0
        for _ in range(2):                                           # l'approche fait avancer le porteur : on recalcule
            pts = tracer(dep)
            s_un, v, L = horaire(dep, pts)
            vb = [34 - b0[0], gy - b0[1]]
            nv = math.hypot(*vb) or 1.0
            av = max(0.0, min(nv - 24, 8.5 * (s_un - s)))
            dep = [b0[0] + vb[0] / nv * av, b0[1] + vb[1] / nv * av]
        B["dribble"] = dep
        # les receveurs : un soutien et le porteur en alternance (une-deux), l'ailier pour un centre, puis le tireur
        recv, pris, tt = [], {j0, tireur}, s_un
        arr = []
        for m in range(k):
            tt += max(0.22, L[m] / v)
            arr.append(tt)
            tt += 0.14
        soutien = None
        for m, q in enumerate(pts[:-1] if k else []):
            portee = 0.85 * VCOURSE * (arr[m] - s)
            if W and m == len(pts) - 2:                              # l'ailier qui centre
                dispo = [j for j in range(11 * e + 1, 11 * e + 11) if j not in pris]
            elif m % 2 == 1:                                         # le une-deux : le ballon revient au porteur
                dispo = [j0]
            elif soutien is not None:
                dispo = [soutien]
            else:
                dispo = [j for j in range(11 * e + 1, 11 * e + 11) if j not in pris]
            r = min(dispo, key=lambda j: max(0.0, math.hypot(P[j][0] - q[0], P[j][1] - q[1]) - portee) * 3 + math.hypot(P[j][0] - q[0], P[j][1] - q[1]))
            if m % 2 == 0 and soutien is None and not (W and m == len(pts) - 2):
                soutien = r
            pos_r = dep if r == j0 else P[r]
            dq = math.hypot(q[0] - pos_r[0], q[1] - pos_r[1])
            if dq > portee:
                q[0], q[1] = pos_r[0] + (q[0] - pos_r[0]) * portee / dq, pos_r[1] + (q[1] - pos_r[1]) * portee / dq
            pris.add(r)
            recv.append(r)
        if k:
            recv.append(tireur)
        etapes, tt = [], s_un
        for m, (q, r) in enumerate(zip(pts, recv)):
            a = tt + max(0.22, L[m] / v)
            if m == k - 1:
                a = p["ss"] if W else p["ss"] - 0.08
            etapes.append({"s": tt, "a": a, "r": r, "q": q, "c": bool(W) and m == k - 1})
            force[r] = (q[0], q[1], VCOURSE, a + 0.05)
            tt = a + 0.14
        side = rng.choice((-1, 1))
        p.update({"etapes": etapes, "tireur": tireur, "side": side, "gx": 34 + side * rng.uniform(1.7, 3.0),
                  "gz": rng.uniform(0.25, 1.6), "gy": gy, "into": into, "tire": False, "fait": True, "t0": t})
        plan[0] = p
        poss.update({"e": e, "fin": 1e9, "issue": "but"})

    def mouvement(j, cx, cy, vmax, dt, gain=2.6, acc=7.0):
        dx, dy = cx - P[j][0], cy - P[j][1]
        vx, vy = dx * gain, dy * gain
        sp = math.hypot(vx, vy)
        if sp > vmax:
            vx, vy = vx * vmax / sp, vy * vmax / sp
        a = min(1.0, acc * dt)
        V[j][0] += (vx - V[j][0]) * a
        V[j][1] += (vy - V[j][1]) * a
        P[j][0] += V[j][0] * dt
        P[j][1] += V[j][1] * dt

    def cibles(s, bx, by):
        """La place de chaque joueur selon le ballon et qui l'a : le bloc monte en attaque, se resserre en défense."""
        out = [None] * 22
        pe = poss["e"]
        pl = plan[0]
        for e in (0, 1):
            att = pe == e
            bd = _D(e, by)
            shift = 0.6 * (bd - 45) + (7 if att else -4)
            v_ligne = 7.5
            if pl is not None and not pl.get("tire"):               # l'action : le bloc qui attaque monte vite, l'autre recule
                shift += 16 if pl["e"] == e else -6
                v_ligne = VCOURSE if pl["e"] == e else 10.0
            dern = min(_D(1 - e, P[o][1]) for o in range(11 * (1 - e) + 1, 11 * (1 - e) + 11))
            hors_jeu = PL - dern + 0.5
            for i, (x0, d0) in enumerate(FORM433):
                j = 11 * e + i
                if i == 0:
                    xg = 34 + (bx - 34) * 0.13
                    dg = 2.5 + 8 * min(1.0, max(0.0, (bd - 35) / 50))
                    out[j] = (xg, _Y(e, dg), 6.0)
                    continue
                d = d0 + shift
                if not att:
                    c = 33 + shift
                    d = c + (d - c) * 0.8
                d = min(98.0, max(6.0 if i <= 4 else 9.0, d))
                if att and i >= 5:
                    d = min(d, hors_jeu)
                xb = _X(e, x0)
                x = 34 + (xb - 34) * (1.08 if att else 0.8) + (bx - 34) * (0.22 if att else 0.38)
                x += 1.3 * math.sin(0.8 * s + ph_j[j])
                d += 1.1 * math.sin(0.6 * s + 1.7 * ph_j[j])
                out[j] = (min(PW - 2, max(2, x)), _Y(e, d), v_ligne)
        # le pressing : les deux plus proches du ballon dans l'équipe qui défend
        de = 1 - pe
        ordre = sorted(range(11 * de + 1, 11 * de + 11), key=lambda j: math.hypot(P[j][0] - bx, P[j][1] - by))
        vers_but = attaque(de) * -1.0
        out[ordre[0]] = (bx, by + vers_but * 1.4, 9.5)
        out[ordre[1]] = (bx + (34 - bx) * 0.25, by + vers_but * 7.0, 8.5)
        return out

    def maj_ballon(s):
        """Le ballon en l'air, dans le filet ou sorti (temps du film s)."""
        pl = plan[0]
        if B["m"] == "vol":
            u = (s - B["s0"]) / max(1e-6, B["s1"] - B["s0"])
            a, b = B["a"], B["b"]
            if u >= 1.0:
                ap = B["apres"]
                if ap == "reception":
                    B["pos"] = [b[0], b[1], b[2]]
                    if b[2] > 1.0 and pl is not None and not pl["tire"] and not pl["etapes"]:
                        B.update({"m": "tete", "j": B["vers"], "lisse": None})       # la tête (le centre)
                    else:
                        recevoir(B["vers"], s)
                elif ap == "but":
                    B.update({"m": "filet", "s0": s, "a": [b[0], b[1], b[2]]})
                elif ap == "arret":
                    plan[0] = None
                    gk = 11 * (1 - poss["e"])
                    B.update({"m": "pied", "j": gk, "lisse": (s, list(B["pos"])), "next": s + 0.55, "garde": s + 0.55})
                    nouvelle_possession(eq(gk), s)
                    poss["fin"] = s + 1.5
                elif ap == "hors":
                    plan[0] = None
                    B.update({"m": "dehors", "s0": s, "pos": [b[0], b[1], b[2]], "al": 1.0})
            else:
                ue = u * (1.12 - 0.12 * u)
                z = a[2] + (b[2] - a[2]) * u + 4 * B["h"] * u * (1 - u)
                B["pos"] = [a[0] + (b[0] - a[0]) * ue, a[1] + (b[1] - a[1]) * ue, max(0.0, z)]
        elif B["m"] == "filet":
            u = s - B["s0"]
            a = B["a"]
            dans = -1.0 if a[1] < PL / 2 else 1.0
            B["pos"] = [a[0], a[1] + dans * 1.7 * _lisse(u / 0.12), max(0.0, a[2] * (1 - _lisse(u / 0.3)))]
        elif B["m"] == "dehors":
            u = s - B["s0"]
            B["al"] = max(0.0, 1 - u / 0.25)
            if u > 0.75:                                               # sortie de but : le gardien relance
                e = 1 - poss["e"]
                gk = 11 * e
                B.update({"m": "pied", "j": gk, "al": 1.0, "next": s + 0.35, "lisse": None, "dir": [0.0, attaque(e)],
                          "pos": [P[gk][0], P[gk][1] + attaque(e) * 0.8, 0.0]})
                nouvelle_possession(e, s)
                poss["fin"] = s + 1.5

    # ------------------------------------------------------------------ la boucle, image par image
    dernier_t = -1.0
    ph_prec = ph_saut = None
    for k in range(n):
        t = k * dt0
        s = st[k]
        dt = st[k] - st[k - 1] if k else 0.0
        ph, arg = phase(t)
        if ph in ("avant", "pose", "mt"):
            engage = arg
            base = depart(0, engage == 0) + depart(1, engage == 1)
            for j in range(22):
                P[j] = [base[j][0] + 0.25 * math.sin(1.3 * t + ph_j[j]), base[j][1] + 0.2 * math.sin(1.1 * t + 2 * ph_j[j])]
                V[j] = [0.0, 0.0]
            B.update({"m": "pied", "j": 11 * engage + 9, "pos": [34.0, 52.5, 0.0], "al": 1.0, "dir": [0.0, attaque(engage)],
                      "next": 1e9, "lisse": None, "dribble": [34.0, 52.5], "garde": 0.0})
            poss.update({"e": engage, "fin": 1e9, "issue": "perte"})
            force.clear()
            plan[0] = None
        elif ph == "jeu":
            if ph_prec in ("avant", "pose", "mt"):                  # coup d'envoi : passe en retrait
                e = poss["e"]
                B["next"] = s + 0.12
                nouvelle_possession(e, s)
            # le directeur de jeu
            p = next((q for q in plans if not q["fait"] and s >= q["sb"] and q["sg"] > s), None)
            if p and plan[0] is None and B["m"] == "pied":
                if eq(B["j"]) != p["e"]:
                    # l'équipe qui va marquer récupère le ballon : pressing haut, la passe en retrait est interceptée
                    # (le plus souvent dans la moitié adverse, donc près du but visé)
                    j = B["j"]
                    ea = eq(j)
                    der = [x for x in range(11 * ea + 1, 11 * ea + 8) if x != j and _D(ea, P[x][1]) < _D(ea, P[j][1]) - 4]
                    if der:
                        r0 = min(der, key=lambda x: math.hypot(P[x][0] - P[j][0], P[x][1] - P[j][1]))
                        mx, my = P[j][0] + (P[r0][0] - P[j][0]) * 0.6, P[j][1] + (P[r0][1] - P[j][1]) * 0.6
                    else:
                        mx, my = P[j][0], P[j][1]
                    r, _ = proche(p["e"], mx, my)
                    fl = min(0.55, max(0.25, math.hypot(P[r][0] - B["pos"][0], P[r][1] - B["pos"][1]) / 30))
                    lancer(s, t, j, predit(r, [mx, my], fl, VCOURSE), s + fl, vers=r)
                    poss["e"] = p["e"]
                else:
                    demarrer_plan(p, s, t)
            pl = plan[0]
            if pl is not None and B["m"] == "pied" and pl["etapes"] and s >= pl["etapes"][0]["s"]:
                et = pl["etapes"].pop(0)
                fl = max(0.22, et["a"] - s)
                cible = predit(et["r"], et["q"], fl, VCOURSE)
                lancer(s, t, B["j"], cible, s + fl, h=(3.2 if et["c"] else (1.2 if fl > 0.7 else 0.0)), z1=(1.7 if et["c"] else 0.0),
                       vers=et["r"], genre=("c" if et["c"] else "p"))
            elif pl is not None and not pl["tire"] and not pl["etapes"] and s >= pl["ss"] - 1e-9 and B["m"] in ("pied", "tete"):
                pl["tire"] = True
                gk = 11 * (1 - pl["e"])
                fin_vol = max(s + 0.15, pl["sg"])
                if pl["issue"] == "but":                                    # le gardien plonge du mauvais côté
                    lancer(s, t, pl["tireur"], [pl["gx"], pl["gy"]], fin_vol, h=0.35, z1=pl["gz"], genre="t", apres="but")
                    force[gk] = (34 - pl["side"] * 2.6, pl["gy"] + pl["into"] * 1.0, 8.5, 1e9)
                    poses.append([gk, tvid(s + 0.03), None, "plongeon", -pl["side"]])
                elif pl["issue"] == "arret":                                # le gardien plonge du bon côté et capte
                    cx = 34 + pl["side"] * rng.uniform(1.3, 2.4)
                    lancer(s, t, pl["tireur"], [cx, pl["gy"] + pl["into"] * 0.9], fin_vol, h=0.3, z1=rng.uniform(0.4, 1.1), genre="t", apres="arret")
                    force[gk] = (cx, pl["gy"] + pl["into"] * 0.9, 10.0, fin_vol + 0.6)
                    poses.append([gk, tvid(s + 0.03), tvid(fin_vol + 0.5), "plongeon", pl["side"]])
                    tirs.append([tvid(fin_vol), pl["e"], "arret"])
                else:                                                       # hors cadre : à côté du poteau ou au-dessus
                    haut = rng.random() < 0.35
                    cx = 34 + pl["side"] * (rng.uniform(0.5, 3.0) if haut else rng.uniform(4.8, 7.0))
                    lancer(s, t, pl["tireur"], [cx, pl["gy"] - pl["into"] * 5.0], fin_vol + 0.15, h=(1.4 if haut else 0.4), z1=(3.4 if haut else 0.5),
                           genre="t", apres="hors")
                    tirs.append([tvid(fin_vol - 0.05), pl["e"], "hors"])
            elif pl is None and B["m"] == "pied" and s >= B["next"]:
                j = B["j"]
                e = eq(j)
                if j % 11 == 0:                                       # le gardien relance long
                    r = rng.choice(range(11 * e + 5, 11 * e + 11))
                    cible = predit(r, [P[r][0], P[r][1] + attaque(e) * 4], 0.8)
                    lancer(s, t, j, cible, s + 0.8, h=6.0, vers=r, genre="g")
                elif poss["issue"] in ("perte", "fait") and s >= poss["fin"]:
                    adv, dadv = proche(1 - e, P[j][0], P[j][1])
                    if dadv < 4.0:                                     # le tacle
                        lancer(s, t, j, predit(adv, P[adv], 0.18), s + 0.18, vers=adv, genre="x")
                        touches.pop()
                    else:                                              # la passe interceptée
                        r = rng.choice([x for x in range(11 * e + 1, 11 * e + 11) if x != j])
                        mx, my = (P[j][0] + P[r][0]) / 2, (P[j][1] + P[r][1]) / 2
                        adv, _ = proche(1 - e, mx, my)
                        fl = min(0.7, max(0.3, math.hypot(P[adv][0] - B["pos"][0], P[adv][1] - B["pos"][1]) / 24))
                        lancer(s, t, j, predit(adv, [mx, my], fl), s + fl, vers=adv)
                else:
                    passe_libre(s, t, j)
            maj_ballon(s)
            # les joueurs
            C_ = cibles(s, B["pos"][0], B["pos"][1])
            for j in range(22):
                cx, cy, vm = C_[j]
                gain, acc = 2.6, 7.0
                if j in force:
                    fx, fy, fv, fs = force[j]
                    if s <= fs:
                        cx, cy, vm = fx, fy, fv
                        gain, acc = 5.0, 11.0
                    else:
                        force.pop(j)
                if B["m"] == "pied" and j == B["j"] and B.get("lisse") and j % 11:
                    cx, cy, vm = B["lisse"][1][0], B["lisse"][1][1], VCOURSE
                    gain, acc = 5.0, 11.0
                elif B["m"] == "pied" and j == B["j"]:
                    if j % 11 == 0 or B.get("garde", 0) > s:
                        cx, cy, vm = P[j][0], P[j][1], 2.0
                    elif plan[0] is not None and plan[0]["tireur"] == j:
                        q = [plan[0]["gx"], plan[0]["gy"]]
                        cx, cy, vm = P[j][0] + (q[0] - P[j][0]) * 0.15, P[j][1] + (q[1] - P[j][1]) * 0.15, 5.0
                    else:
                        cx, cy, vm = B.get("dribble", P[j])[0], B.get("dribble", P[j])[1], 8.5 if plan[0] is not None else 6.5
                mouvement(j, cx, cy, vm, dt, gain=gain, acc=acc)
        elif ph == "fete":
            e = arg
            pl = plan[0]
            tireur = pl["tireur"] if pl else 11 * e + 9
            if tireur not in fete_j:
                fete_j.clear()
                gy = ligne_adverse(e)
                into = 1.0 if gy == 0 else -1.0
                coin = [5.0 if P[tireur][0] < 34 else 63.0, gy + into * 5.0]
                fete_j[tireur] = coin
                poses.append([tireur, round(t + 0.3, 3), None, "joie", 0])
            coin = fete_j[tireur]
            for j in range(22):
                if j == tireur:
                    mouvement(j, coin[0], coin[1], 7.0, dt)
                elif eq(j) == e and j % 11:
                    a = ph_j[j]
                    mouvement(j, P[tireur][0] + 2.4 * math.cos(a), P[tireur][1] + 2.0 * math.sin(a), 7.5, dt, acc=3.0)
                elif j in force and j % 11 == 0:
                    fx, fy, fv, _ = force[j]
                    mouvement(j, fx, fy, fv, dt)
                else:
                    mouvement(j, P[j][0], P[j][1] + (attaque(eq(j)) * -0.6), 1.2, dt, acc=3.0)
            maj_ballon(s)
        else:                                                         # arrêt de jeu (mi-temps, fin) : tout ralentit
            for j in range(22):
                mouvement(j, P[j][0] + V[j][0] * 0.05, P[j][1] + V[j][1] * 0.05, 3.0, dt, acc=3.5)
            if B["m"] == "vol":
                B["pos"][2] = max(0.0, B["pos"][2] - 6 * dt)
            fete_j.clear()
        # fin d'une fête (l'engagement suit) : on oublie le plan
        if ph != "fete" and ph_prec == "fete":
            fete_j.clear()
            plan[0] = None
        if ph == "fin" and ph_prec != "fin":                          # les vainqueurs lèvent les bras
            sc = [sum(1 for v in ev if v["e"] == 0), sum(1 for v in ev if v["e"] == 1)]
            if sc[0] != sc[1]:
                w = 0 if sc[0] > sc[1] else 1
                for j in range(11 * w + 1, 11 * w + 11):
                    poses.append([j, round(t + 0.35 + 0.03 * (j % 11), 3), None, "joie", 0])
        # séparation : deux joueurs ne se superposent pas
        if ph in ("jeu", "fete", "arret", "fin"):
            for a_ in range(22):
                for b_ in range(a_ + 1, 22):
                    dx, dy = P[b_][0] - P[a_][0], P[b_][1] - P[a_][1]
                    d2 = dx * dx + dy * dy
                    if d2 < 1.9 and d2 > 1e-9:
                        d = math.sqrt(d2)
                        pousse = (1.38 - d) * 0.5
                        P[a_][0] -= dx / d * pousse
                        P[a_][1] -= dy / d * pousse
                        P[b_][0] += dx / d * pousse
                        P[b_][1] += dy / d * pousse
        for j in range(22):
            P[j][0] = min(PW + 3, max(-3, P[j][0]))
            P[j][1] = min(PL + 2.5, max(-2.5, P[j][1]))
        # le ballon au pied
        if B["m"] == "pied":
            j = B["j"]
            sp = math.hypot(*V[j])
            if sp > 0.8:
                B["dir"] = [B["dir"][0] * 0.8 + V[j][0] / sp * 0.2, B["dir"][1] * 0.8 + V[j][1] / sp * 0.2]
                nd = math.hypot(*B["dir"]) or 1.0
                B["dir"] = [B["dir"][0] / nd, B["dir"][1] / nd]
            pied = pos_ballon_pied(j)
            if j % 11 == 0 and B.get("garde", 0) > s:
                pied = [P[j][0], P[j][1] + 0.3, 0.9]
            L = B.get("lisse")
            if L:                                                     # le ballon roule jusqu'au pied (≤ 11 m/s), sans glisser d'un bond
                q = L[1]
                dx, dy, dz = pied[0] - q[0], pied[1] - q[1], pied[2] - q[2]
                d = math.hypot(dx, dy)
                pas = 11.0 * dt
                if d <= max(pas, 0.25):
                    B["lisse"] = None
                else:
                    q = [q[0] + dx / d * pas, q[1] + dy / d * pas, max(0.0, q[2] + dz * min(1.0, 6 * dt))]
                    B["lisse"] = (L[0], q)
                    pied = q
            B["pos"] = pied
        ph_prec = ph
        R["j"].append([round(c, 2) for p in P for c in p])
        R["b"].append([round(B["pos"][0], 2), round(B["pos"][1], 2), round(B["pos"][2], 2), round(B.get("al", 1.0), 2)])
        # ---------------------------------------------------------- la caméra
        bx, by = B["pos"][0], B["pos"][1]
        if ph == "avant":
            cible = [34.0, 18.0, 0.62] if t < INTRO - 1.15 else [34.0, 56.0, 1.18]
        elif ph in ("mt", "pose"):
            cible = [34.0, 54.0, 1.02 if ph == "mt" else 1.18]
        elif ph == "arret":
            cible = [34 + (bx - 34) * 0.6, by, 1.15]
        elif ph == "fete":
            tj = next(iter(fete_j)) if fete_j else 9
            cible = [34 + (P[tj][0] - 34) * 0.6, P[tj][1], 1.4]
        elif ph == "fin":
            cible = [34.0, 52.5 + (by - 52.5) * 0.4, 1.08]
        else:
            la = attaque(poss["e"]) * 6.0
            z = 1.24
            cible = [34 + (bx - 34) * 0.72, by + la, z]
            pl = plan[0]
            if pl is not None:                                        # l'action : la caméra devance le ballon vers la cage
                w = 0.85 if pl["tire"] else 0.35
                cible = [34 + (bx - 34) * 0.6 * (1 - w), by + (pl["gy"] + pl["into"] * 7.0 - by) * w, 1.36 if pl["issue"] != "but" or not pl["tire"] else 1.46]
            if taux(t) < 0.999:                                       # 1060 : le ralenti serre (≈ 1,3× à l'écran)
                cible[2] = 1.75
        if ph not in ("avant", "mt", "pose"):
            proche_but = plan[0] is not None or ph == "fete"
            cible[1] = min(100.0 if proche_but else 95.0, max(4.0 if proche_but else 10.0, cible[1]))
            # le fond du terrain paraît plus petit (perspective) : la caméra zoome un peu plus pour garder des joueurs lisibles
            # 1060 (17/12/2026, Lucas : « Reprend pour finir ») : sur le ralenti et la fête d'un but dans la cage du fond, elle
            # serre davantage (≈ 1,3× à l'écran au lieu de ≈ 1,0×) : le ballon dans le filet se voit sur un téléphone
            plafond = 2.05 if (taux(t) < 0.999 or ph == "fete") else 1.68
            cible[2] = min(plafond, cible[2] * (_s_proj(52.5) / _s_proj(cible[1])) ** (1.0 if plafond > 1.7 else 0.9))
        # 1060 (17/12/2026, Lucas : « Reprend pour finir ») : la visée elle-même glisse (filtre du 1er ordre) avant le ressort :
        # quand l'action démarre, la caméra accélère progressivement, sans à-coup
        if "vise" not in cam or (ph in ("pose", "mt") and ph_saut != ph):
            cam["vise"] = list(cible)
        else:
            cam["vise"] = [v_ + (c_ - v_) * min(1.0, 7.0 * dt0) for v_, c_ in zip(cam["vise"], cible)]
        cible = list(cam["vise"])
        if ph in ("pose", "mt") and ph_saut != ph:                    # sous le volet : la caméra saute
            cam["c"], cam["v"] = list(cible), [0.0, 0.0, 0.0]
        else:
            for i, w in enumerate((4.2, 3.8, 3.2)):
                if ph == "avant" and t >= INTRO - 1.15:
                    w *= 0.75
                a_ = w * w * (cible[i] - cam["c"][i]) - 2 * w * cam["v"][i]
                cam["v"][i] += a_ * dt0
                cam["c"][i] += cam["v"][i] * dt0
        ph_saut = ph
        R["cam"].append([round(cam["c"][0], 2), round(cam["c"][1], 2), round(cam["c"][2], 3)])
        dernier_t = t
    _ = dernier_t
    for p_ in poses:
        if p_[2] is None:
            p_[2] = round(n * dt0 + 1, 3)
    # les poses « joie » et « plongeon » s'arrêtent au volet suivant
    for p_ in poses:
        c = [x for x in coupes if x > p_[1]]
        if c and c[0] < p_[2]:
            p_[2] = c[0]
    return {"j": R["j"], "b": R["b"], "cam": R["cam"], "touches": touches, "poses": poses, "tirs": tirs,
            "coupes": coupes, "reprises": [round(r, 3) for r, _ in reprises], "lents": [[round(a, 3), round(b, 3)] for a, b in lents],
            # 1060 (17/12/2026, Lucas : « Reprend pour finir ») : seulement les actions réellement jouées (la montée de la foule)
            "actions": [[tvid(p["sb"]), tvid(p["sg"]) if p["i"] is None else round(ev[p["i"]]["t"], 3), p["e"], p["issue"]]
                        for p in plans if p["i"] is not None or (p.get("tireur") is not None and not p.get("abandon"))]}


# ------------------------------------------------------------------------------------------------- le scénario
def quand(m: dict) -> str:
    d = debut(m)
    if not d:
        return ""
    d = d.astimezone(PARIS)
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} · {d.hour:02d}h{d.minute:02d} {TXT['paris']}"


def principal(m: dict) -> str | None:
    p = m.get("p") or {}
    return next((k for k in ORDRE_PRINCIPAL if isinstance(p.get(k), (int, float))), None)


def scenario(m: dict) -> dict:
    """Tout ce que la scène dessine : rien n'est tiré au sort dans le navigateur (même vidéo à chaque lancement)."""
    if not (isinstance(m.get("buts"), (list, tuple)) and len(m["buts"]) == 2):
        raise ValueError(f"{m.get('id')} : pas de buts prévus")
    a, b, tenues = score_type(m)
    buts = minutes_buts(m["id"], a, b)
    ch = Chrono([g for g, _ in buts])
    ev, sc = [], [0, 0]
    for g, e in buts:
        sc[e] += 1
        ev.append({"g": g, "t": round(ch.video(g), 3), "e": e, "s": list(sc), "d": round(ch.pause_but, 3)})
    n_img = int(math.ceil(ch.duree * IPS))
    q = un_n_deux(m)
    f = favori(m)
    p = m.get("p") or {}
    sp = (m.get("scores") or [None])[0]
    sp = [int(sp[0]), int(sp[1])] if isinstance(sp, (list, tuple)) and len(sp) >= 2 and all(isinstance(x, int) for x in sp[:2]) else None
    div = str(m.get("div") or "")
    coupe = div in PF.COUPES
    tuiles = []
    if sp:
        tuiles.append(["probable", f"{sp[0]}-{sp[1]}"])
    tuiles.append(["prevus", f"{nb(float(m['buts'][0]))} – {nb(float(m['buts'][1]))}"])
    pr = None if q else principal(m)
    for k in ("btts", "plus2.5"):
        if isinstance(p.get(k), (int, float)) and k != pr:
            tuiles.append([LIB_PRINCIPAL[k], f"{pc(p[k])} %"])
    S = {"id": m["id"], "nom": "foot_" + slug(m["id"]) + "_fr", "comp": div, "comp_nom": m.get("comp") or NOMS_COMP.get(div, div),
         "rodage": bool(coupe or m.get("rodage")), "quand": quand(m), "noms": [str(m["dom"]), str(m["ext"])],
         "final": [a, b], "tenues": tenues, "ev": ev, "mt": [sum(1 for x in ev if x["g"] < 45 and x["e"] == 0), sum(1 for x in ev if x["g"] < 45 and x["e"] == 1)],
         "pub": None if not q else {"1": pc(q["1"]), "N": pc(q["N"]), "2": pc(q["2"])}, "fav": f,
         "principal": None if not pr else {"cle": LIB_PRINCIPAL[pr], "v": pc(p[pr])},
         "probable": sp, "prevus": [round(float(m["buts"][0]), 2), round(float(m["buts"][1]), 2)], "tuiles": tuiles,
         "courbe": courbe(m, ch, buts, n_img), "segs": ch.segments(), "intro": INTRO, "fin_jeu": round(ch.fin_jeu, 3),
         "fin_match": FIN_MATCH, "duree": round(ch.duree, 3), "t_mt": round(ch.video(45.0), 3), "d_mt": PAUSE_MT,
         "ips": IPS, "txt": TXT,
         # 1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo ») : le film (joueurs, ballon, caméra image par image)
         "film": film(m["id"], ch, ev, float(m["buts"][0]), float(m["buts"][1]), n_img), "action": round(ch.action, 3),
         # 1062 (17/12/2026, Lucas : « une accroche dans la première seconde ») : la question du début (règle en tête du
         # module) et le décalage de la suite de l'intro
         "accroche": accroche(m), "decale_intro": DECALE_INTRO}
    for t in textes(S):
        if MOTS_INTERDITS.search(t):
            raise ValueError(f"mot interdit dans un texte de la vidéo : {t!r}")
    return S


def textes(S: dict) -> list[str]:
    """Tous les textes que la vidéo peut afficher (pour le garde-fou)."""
    L = list(S["txt"].values()) + S["noms"] + [S["quand"], S["comp_nom"]] + [v for _, v in S["tuiles"]]
    if S.get("accroche"):                                          # 1062 : la question passe le même garde-fou
        L.append(S["accroche"]["texte"])
    return [str(x) for x in L]


# ------------------------------------------------------------------------------------------------- textes publics
def affiche(m: dict) -> str:
    return f"{m['dom']} – {m['ext']}"


def ligne_pronostic(m: dict) -> str:
    q = un_n_deux(m)
    if q:
        return f"Le % de l'algo : {m['dom']} {pc(q['1'])} %, nul {pc(q['N'])} %, {m['ext']} {pc(q['2'])} %."
    pr = principal(m)
    if pr:
        lib = {"btts": "les deux équipes marquent", "plus2.5": "plus de 2,5 buts", "plus1.5": "plus de 1,5 but", "plus3.5": "plus de 3,5 buts"}[pr]
        return f"Le % de l'algo : {lib} à {pc(m['p'][pr])} %."
    return ""


def textes_publics(m: dict, S: dict) -> dict:
    """Titre et description YouTube, texte X (post sans lien, le lien part en réponse), légende Telegram."""
    a, comp, lien = affiche(m), S["comp_nom"], SITE + chemin_match(m)
    # 1062 (17/12/2026, Lucas : « la même question peut servir de titre du Short YouTube et de première ligne du
    # brouillon X ») : la question de l'accroche d'abord, si elle tient dans les limites d'avant (titre ≤ 100, post ≤ 280)
    acc = (S.get("accroche") or {}).get("texte") or ""
    t_acc = []
    if acc:
        t_acc = [f"{acc} L'algo rejoue le match ⚽ #Shorts" if m["dom"] in acc and m["ext"] in acc else f"{a} · {acc} ⚽ #Shorts"]
    titre = next((t for t in (*t_acc, f"{a} : l'algo rejoue le match ⚽ #Shorts", f"{a} : le match rejoué ⚽ #Shorts", f"{a} ⚽ #Shorts")
                  if len(t) <= 100), a[:88].rstrip() + "… #Shorts")
    sp = S.get("probable")
    lignes = [ligne_pronostic(m)] + ([f"Score le plus probable : {m['dom']} {sp[0]}-{sp[1]} {m['ext']}."] if sp else [])
    desc = "\n".join([
        *([acc, ""] if acc else []),
        f"{a} · {comp}",
        "",
        "L'algorithme de Game Set Algo rejoue le match type : celui qui suit ses pronostics publiés (le favori gagne, "
        "le score le plus probable, les buts prévus).",
        *[x for x in lignes if x],
        *(["Pronostic en rodage sur les Coupes d'Europe."] if S["rodage"] else []),
        "",
        f"Le % de l'algo, le score le plus probable et les buts prévus : {lien}?source=youtube",
        "Chaque % est publié avant le match, puis comparé au résultat, erreurs comprises.",
        "",
        "Des probabilités, pas des certitudes.",
        "",
        "#football #foot #GameSetAlgo"])
    corps = (" ".join(x for x in lignes if x) + (" Coupes d'Europe : pronostic en rodage." if S["rodage"] else "")
             + f"\n\nLe % de l'algo, le score le plus probable et les buts prévus : {lien}?source=x")
    x = f"⚽ {a} · {comp}\n\nL'algo a rejoué le match : voici le match type, fidèle à ses pronostics 🎬\n" + corps
    if acc:
        PO = PF.PO
        for phrase in ("L'algo a rejoué le match : voici le match type, fidèle à ses pronostics 🎬", "L'algo a rejoué le match 🎬"):
            essai = f"{acc}\n⚽ {a} · {comp}\n\n{phrase}\n" + corps
            if PO.longueur_x(PO.scinder_x(essai)[0]) <= 280:
                x = essai
                break
    return {"titre": titre, "description": desc, "x": x, "lien": lien,
            "telegram": f"⚽ L'algo rejoue le match — {a} ({comp}) — vidéo verticale pour Shorts, Reels, TikTok",
            # 1062 : la version 4:5, envoyée juste avant le brouillon X
            "telegram_x": f"⚽ {acc or TXT['rejoue'].capitalize()} — {a} ({comp}) — version X (4:5), à poster avec le brouillon qui suit"}


def interdits(T: dict) -> list:
    """Les mots interdits des textes publics (liste vide : tout peut partir)."""
    return sorted({x.group(1).lower() for k in ("titre", "description", "x", "telegram", "telegram_x") if k in T
                   for x in MOTS_INTERDITS.finditer(T[k])})


# ------------------------------------------------------------------------------------------------- le son
def bande_son(S: dict):
    """Bande-son de stade (outils de video_basket.Sons) : la foule, le sifflet (coup d'envoi, mi-temps, fin), le filet
    et la clameur à chaque but."""
    import numpy as np
    import video_basket as VB
    B = VB.Sons(S["duree"], graine(S["id"]) + 2)
    SR = VB.SR
    tt = np.arange(B.n) / SR
    env = 0.34 + 0.10 * np.sin(2 * np.pi * 0.21 * tt) + 0.06 * np.sin(2 * np.pi * 0.57 * tt + 1)
    env[tt < S["intro"]] *= np.clip(tt[tt < S["intro"]] / S["intro"], 0.2, 1)
    fin = S["fin_jeu"] + S["fin_match"]
    env[tt >= fin] *= np.exp(-(tt[tt >= fin] - fin) / 2.5)
    B.fond(env)

    def sifflet(d=0.35):
        k = int(d * SR)
        x = np.arange(k) / SR
        s = np.sin(2 * np.pi * 2950 * x + 0.8 * np.sin(2 * np.pi * 27 * x)) * (0.65 + 0.35 * np.sin(2 * np.pi * 27 * x))
        return s * np.minimum(1, np.arange(k) / 300) * np.minimum(1, (k - np.arange(k)) / 900) * 0.6
    # 1062 (17/12/2026, Lucas : « une accroche dans la première seconde ») : un coup sourd sur la première image (la
    # question), un souffle quand elle monte se ranger ; les noms et le VS arrivent DECALE_INTRO s plus tard qu'avant
    o = S.get("decale_intro", 0.0)
    if S.get("accroche"):
        B.poser(0.0, B.coup(), 0.8)
        B.poser(o + 0.25, B.souffle(0.5), 0.35)
    B.poser(0.3 + o, B.souffle(), 0.6, -0.6)
    B.poser(0.55 + o, B.souffle(), 0.6, 0.6)
    B.poser(0.85 + o, B.coup(), 0.9)
    B.poser(S["intro"] + 0.05, sifflet(0.55), 0.5)
    # 1060 (17/12/2026, Lucas : « Améliore le rendu de la vidéo ») : des effets calés sur le film, tous synthétisés ici
    # (aucun fichier son, rien sous droits) : chaque frappe de balle, la foule qui monte pendant l'action d'un but, le
    # « oh » d'un arrêt ou d'un tir hors cadre, le sifflet de chaque engagement, un souffle à chaque volet, les petits
    # tics du compteur de l'écran de fin.
    Fm = S.get("film") or {}

    def frappe(f=1.0):
        x = np.arange(int(0.07 * SR)) / SR
        return (np.sin(2 * np.pi * (180 - 900 * x) * x) * np.exp(-x / 0.018) + 0.25 * B.rng.standard_normal(len(x)) * np.exp(-x / 0.006)) * f

    def montee(d):
        k = int(d * SR)
        b_ = np.convolve(B.bruit_rose(k), np.ones(5) / 5, "same")
        return b_ * np.linspace(0.1, 1.0, k) ** 2
    for tt_, j, genre in Fm.get("touches", []):
        pan = -0.25 if j < 11 else 0.25
        B.poser(tt_, frappe(), {"t": 0.55, "g": 0.4, "c": 0.35}.get(genre, 0.22), pan)
    for a_, t_but, e, issue in Fm.get("actions", []):
        if t_but - a_ > 0.3:
            B.poser(a_, montee(t_but - a_), 0.55 if issue == "but" else 0.35, -0.2 if e == 0 else 0.2)
    for t_, e, issue in Fm.get("tirs", []):
        B.poser(t_, B.clameur(1.5, 1.0), 0.55, -0.2 if e == 0 else 0.2)
    for r in Fm.get("reprises", [])[1:]:
        if abs(r - (S["t_mt"] + S["d_mt"])) > 0.05:
            B.poser(r, sifflet(0.3), 0.4)
    for c in Fm.get("coupes", []):
        B.poser(c - 0.24, B.souffle(0.5), 0.5, 0.5)
    for x in S["ev"]:
        pan = -0.3 if x["e"] == 0 else 0.3
        B.poser(max(0.0, x["t"] - 0.45), B.clameur(0.6, 0.6), 0.35, pan)
        B.poser(x["t"], B.filet(), 0.9, pan)
        B.poser(x["t"] + 0.03, B.clameur(2.6, 1.8), 0.8, pan)
        B.poser(x["t"] + 0.3, B.souffle(0.35), 0.35, pan)
    B.poser(S["t_mt"], sifflet(0.3), 0.5)
    B.poser(S["t_mt"] + 0.4, sifflet(0.6), 0.5)
    for k, d in enumerate((0.3, 0.3, 0.9)):
        B.poser(S["fin_jeu"] + 0.45 * k, sifflet(d), 0.5)
    B.poser(S["fin_jeu"] + 0.2, B.clameur(3.0, 1.4), 0.7)
    carte = S["fin_jeu"] + S["fin_match"]
    for k in range(11):                                            # le compteur du % (écran de fin)
        B.poser(carte + 1.0 + 0.085 * k, B.tic(), 0.5 * (1 - 0.05 * k))
    B.poser(carte + 1.9, B.ding(), 0.45)
    return B.fini()


# ------------------------------------------------------------------------------------------------- rendu et envois
def rendre(S: dict, sortie: str, apercu=None, son=True, journal=print, formats=("vertical", "x")) -> dict | None:
    """1062 (17/12/2026, Lucas : « une version au format X (4:5, 1080×1350) en plus de la verticale ») : les deux formats
    dans le même passage. À chaque image, la scène dessine le terrain une fois (verticale), le recopie décalé dans la
    toile 4:5, puis pose l'habillage propre à chaque format (window.images) ; deux ffmpeg (H.264 veryfast) reçoivent
    chacun leurs images, avec la même bande-son. Les outils du rendu basket (servir, ffmpeg_bin, ecrire_wav) sont repris
    sans les modifier. → {"vertical": chemin, "x": chemin} ; None pour --apercu (des images, base_x_… pour la 4:5)."""
    import base64
    import subprocess
    import time
    import video_basket as VB
    from playwright.sync_api import sync_playwright
    avec_x = "x" in formats
    os.makedirs(sortie, exist_ok=True)
    srv = VB.servir(RACINE)
    url = f"http://127.0.0.1:{srv.server_address[1]}/foot/video_foot_scene.html"
    base = os.path.join(sortie, S["nom"])
    t0 = time.monotonic()
    erreurs, procs = [], []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--disable-gpu"])
            pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            pg.on("pageerror", lambda e: erreurs.append(str(e)))
            pg.goto(url)
            pg.wait_for_function("window.charger !== undefined")
            duree = pg.evaluate("s => window.charger(s)", S)
            if erreurs:
                raise SystemExit("scène : " + erreurs[0])
            if apercu:
                for t in apercu:
                    v, x = pg.evaluate("t => window.images(t, 'image/png')", float(t))
                    for suffixe, data in (("", v), ("_x", x)):
                        if suffixe and not avec_x:
                            continue
                        with open(f"{base}{suffixe}_{float(t):05.1f}.png", "wb") as f:
                            f.write(base64.b64decode(data.split(",", 1)[1]))
                b.close()
                return None
            wav = base + ".wav"
            if son:
                VB.ecrire_wav(wav, bande_son(S))
            sorties = {"vertical": base + ".mp4"}
            if avec_x:
                sorties["x"] = base + "_x.mp4"
            for cle, mp4 in sorties.items():
                cmd = [VB.ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(IPS), "-c:v", "mjpeg", "-i", "-"]
                if son:
                    cmd += ["-i", wav, "-c:a", "aac", "-b:a", "160k", "-shortest"]
                cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4 + ".tmp.mp4"]
                procs.append((cle, mp4, subprocess.Popen(cmd, stdin=subprocess.PIPE)))
            n = int(math.ceil(duree * IPS))
            appel = "t => window.images(t)" if avec_x else "t => [window.image(t)]"
            for k in range(n):
                datas = pg.evaluate(appel, k / IPS)
                for (_, _, ff), data in zip(procs, datas):
                    ff.stdin.write(base64.b64decode(data.split(",", 1)[1]))
                if k % 150 == 0:
                    journal(f"  image {k}/{n}")
            for _, _, ff in procs:
                ff.stdin.close()
            if any(ff.wait() != 0 for _, _, ff in procs):
                raise SystemExit("ffmpeg a échoué")
            b.close()
    finally:
        srv.shutdown()
        for _, _, ff in procs:
            if ff.poll() is None:
                ff.kill()
    if erreurs:
        raise SystemExit("scène : " + erreurs[0])
    for _, mp4, _ in procs:
        os.replace(mp4 + ".tmp.mp4", mp4)
    if son and os.path.exists(base + ".wav"):
        os.remove(base + ".wav")
    journal(f"rendu : {len(procs)} format(s) en {time.monotonic() - t0:.0f} s")
    return {cle: mp4 for cle, mp4, _ in procs}


def chemins_rendus(r) -> tuple[str | None, str | None]:
    """1062 : (verticale, 4:5) depuis ce que rend le rendu (un chemin seul, comme avant, ou {"vertical", "x"})."""
    if isinstance(r, dict):
        return r.get("vertical"), r.get("x")
    return r, None


def lire_json(cf, cle: str) -> dict:
    try:
        brut = cf.get(cle) if cf is not None else None
        return json.loads(brut) if brut else {}
    except (ValueError, TypeError):
        return {}


def youtube(chemin: str, T: dict, mid: str, cf, auto: bool, maintenant: dt.datetime, environ=None, poster=None, journal=print):
    """Le Short YouTube : une fois par match ; le passage automatique, une fois par jour (état prive/video/youtube_foot.json)."""
    e = environ if environ is not None else os.environ
    if not all(e.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        journal("YouTube : secrets absents, rien envoyé")
        return None
    if cf is None:
        journal("::warning::YouTube : coffre R2 indisponible, rien envoyé")
        return None
    jour = maintenant.astimezone(PARIS).date().isoformat()
    etat = lire_json(cf, CLE_YT)
    ids = [x for x in etat.get("ids", []) if isinstance(x, str)]
    if mid in ids or (auto and etat.get("jour_auto") == jour):
        journal("YouTube : déjà publié (ce match, ou la vidéo automatique du jour), rien envoyé")
        return None
    if poster is None:
        import publier_youtube as PY
        meta = {"snippet": {"title": T["titre"], "description": T["description"], "categoryId": PY.SPORTS, "defaultLanguage": "fr",
                            "defaultAudioLanguage": "fr", "tags": ["football", "foot", "Game Set Algo", "algorithme", "statistiques"]},
                "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "embeddable": True}}
        poster = lambda c: PY.envoyer(c, meta, PY.jeton(e))  # noqa: E731
    vid = poster(chemin)
    etat = {**etat, "ids": (ids + [mid])[-40:], "dernier": {"jour": jour, "id": mid, "video": vid}}
    if auto:
        etat["jour_auto"] = jour
    cf.put(CLE_YT, json.dumps(etat).encode())
    journal(f"YouTube : Short publié (id {vid})")
    return vid


def passage(racine: str, cf, doc: dict, match_id: str = "", yt: bool = False, maintenant: dt.datetime | None = None,
            essai: bool = False, journal=print, rendre_fn=None, envois: dict | None = None, son: bool = True,
            sortie: str | None = None) -> str:
    """Une vidéo : le match demandé, ou l'affiche du jour (sans match). Renvoie rien / interdit / essai / envoye."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    jour = maintenant.astimezone(PARIS).date().isoformat()
    auto = not match_id
    if match_id:
        m = next((x for x in doc.get("matchs", []) if isinstance(x, dict) and str(x.get("id")) == match_id), None)
        if m is None or not m.get("p") or not (isinstance(m.get("buts"), (list, tuple)) and len(m["buts"]) == 2):
            journal(f"vidéo foot : match {match_id} introuvable ou sans pronostic publié, pas de vidéo")
            return "rien"
    else:
        m = PF.affiche_jour(doc, jour, maintenant, MARGE_MIN)
        if m is None:
            journal("vidéo foot : pas d'affiche publiée à venir aujourd'hui, pas de vidéo")
            return "rien"
    try:
        S = scenario(m)
    except ValueError as x:
        journal(f"::warning::vidéo foot : {m.get('id')} — {'mot interdit' if 'interdit' in str(x) else 'scénario impossible'}, rien n'est fait")
        return "interdit"
    T = textes_publics(m, S)
    if interdits(T):
        journal(f"::warning::vidéo foot : mots interdits {interdits(T)} — rien n'est fait")
        return "interdit"
    journal(f"vidéo foot : {m['id']} · {sum(S['final'])} buts · {S['duree']:.1f} s · {'affiche du jour' if auto else 'à la demande'}")
    dossier = sortie or os.path.join(racine, "videos")
    chemin, chemin_x = chemins_rendus((rendre_fn or (lambda S_, d: rendre(S_, d, son=son, journal=journal)))(S, dossier))
    if chemin_x and not os.path.isfile(chemin_x):
        chemin_x = None
    if not chemin or not os.path.isfile(chemin):
        journal("::warning::vidéo foot : rendu absent")
        return "rien"
    if essai:
        journal(f"vidéo foot (essai) : {chemin}" + (f" et {chemin_x}" if chemin_x else ""))
        return "essai"
    E = envois or {}
    PO = PF.PO
    import video_question as VQ
    envoi_video = E.get("telegram_video") or VQ.telegram_video
    ok_t = envoi_video(chemin, T["telegram"])
    ok_x = None
    if chemin_x:                                                 # 1062 : la 4:5 pour X, juste avant son brouillon
        ok_x = envoi_video(chemin_x, T["telegram_x"])
    (E.get("telegram_texte") or PO.envoyer_telegram)("📝 Brouillon pour X (vidéo foot) — à poster avec la vidéo\n\n"
                                                     + PO.brouillon_x(T["x"], "Et toi, tu vois quoi ?"))
    yid = None
    if yt:
        try:
            yid = youtube(chemin, T, m["id"], cf, auto, maintenant, environ=E.get("environ"), poster=E.get("youtube"), journal=journal)
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            journal(f"::warning::vidéo foot : YouTube impossible ({type(x).__name__})")
    if yt and auto:                                              # 1136 : l'affiche du jour aussi dans « Le vestiaire de l'algo »
        try:
            if E.get("vestiaire"):
                E["vestiaire"](chemin, m)
            elif not envois:
                import vestiaire as VE
                VE.envoyer_video(chemin, f"⚽ L'algo rejoue le match : {affiche(m)}\n\nLe match en entier : {T['lien']}?source=telegram")
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            journal(f"::warning::vidéo foot : vestiaire impossible ({type(x).__name__})")
    if yt and auto:                                              # comme le basket du matin : Reel Instagram aussi
        try:
            if E.get("instagram"):
                E["instagram"](chemin, m, T)
            else:
                import publier_instagram as PI
                PI.main(["", chemin, "foot", m["id"], affiche(m), T["lien"].replace("https://", "") + "?source=instagram"], cf=cf, maintenant=maintenant)
        except Exception as x:  # noqa: BLE001
            journal(f"::warning::vidéo foot : Instagram impossible ({type(x).__name__})")
    journal(f"vidéo foot : Telegram {'oui' if ok_t else 'non'}" + ("" if ok_x is None else f", version X {'oui' if ok_x else 'non'}")
            + f", YouTube {'oui' if yid else 'non'}")
    return "envoye"


def lire_coffre():
    import r2_io
    cf = r2_io.client(quiet=True) if os.environ.get("R2_ACCESS_KEY_ID") else None
    return cf


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--coffre", action="store_true")
    ap.add_argument("--youtube", action="store_true")
    ap.add_argument("--essai", action="store_true")
    ap.add_argument("--sortie", default="")
    ap.add_argument("--apercu", default="")
    ap.add_argument("--nom", default="")
    ap.add_argument("--sans-son", action="store_true")
    ap.add_argument("--maintenant", default="")
    ap.add_argument("--sans-x", action="store_true", help="1062 : la verticale seule (sans la version X 4:5)")
    a = ap.parse_args(argv)
    formats = ("vertical",) if a.sans_x else ("vertical", "x")
    maintenant = dt.datetime.fromisoformat(a.maintenant) if a.maintenant else dt.datetime.now(dt.timezone.utc)
    if maintenant.tzinfo is None:
        maintenant = maintenant.replace(tzinfo=dt.timezone.utc)
    cf = None
    if a.coffre:
        try:
            cf = lire_coffre()
        except Exception:  # noqa: BLE001
            cf = None
        if cf is None:
            print("::warning::vidéo foot : coffre R2 indisponible, rien fait")
            return 0
        doc = lire_json(cf, CLE_DOC)
    else:
        try:
            with open(a.source or os.path.join(RACINE, "site", "algo", "foot.json"), encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            doc = {}
    sortie = a.sortie or os.path.join(RACINE, "videos")
    apercu = [float(x) for x in a.apercu.split(",") if x.strip()]
    if apercu:                                                   # quelques images, sans vidéo ni envoi
        m = (next((x for x in doc.get("matchs", []) if str(x.get("id")) == a.match), None) if a.match
             else PF.affiche_jour(doc, maintenant.astimezone(PARIS).date().isoformat(), maintenant, MARGE_MIN))
        if not m:
            print("Aucun match.")
            return 0
        S = scenario(m)
        if a.nom:
            S["nom"] = a.nom
        rendre(S, sortie, apercu, son=False, formats=formats)
        return 0

    def rendu(S, d):
        if a.nom:
            S["nom"] = a.nom
        return rendre(S, d, son=not a.sans_son, formats=formats)
    passage(RACINE, cf, doc, a.match.strip(), a.youtube, maintenant, essai=a.essai, rendre_fn=rendu, sortie=sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
