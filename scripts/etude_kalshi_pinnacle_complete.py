#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_kalshi_pinnacle_complete.py — 1099 (20/12/2026, Lucas : « On a des milliers de matchs. Refais l'étude complète. »)

ÉTUDE PRIVÉE. L'étude 1 « DÉVIGAGE » de scripts/polymarket_studies.py (rapport du 10/12 : 239 matchs, écart moyen
−0,06 pt) ne lisait que les partitions de relevés Kalshi encore présentes sur le runner : `r2_parts.py pull --kinds
ticks` ne rapatrie que 7 jours (R2_WINDOW_DAYS_TICKS) et archive_ticks.yml sort les partitions plus anciennes. Ici :
TOUT l'historique Kalshi tennis (coffre R2 parts/ticks/, manifeste _manifest_kx.json, depuis le 20/08/2026 ; repli
sur les Releases ticks-AAAA-MM pour une partition absente du coffre) et TOUTES les courbes du book sharp : historique
(coffre R2 parts/hist/, hist_book_*, privé depuis 1058) ET relevés live de toutes les dates (coffre R2 parts/live/
depuis le 15/10, et parts/live_match_* copiés avant par courbes_r2.py) — l'étude du 10/12 ne voyait du live que les 10
derniers jours (curves_parts.rebuild, RETAIN_DAYS). Les courbes sont filtrées dès la lecture : seules celles qui
peuvent s'apparier à un match Kalshi restent en mémoire (premier passage rapide sur les uid des relevés).

MÉTHODE — celle de l'étude 1, sans la recopier (polymarket_common : _lire_tick, shin_ph, MAX_SPREAD, _open) :
  • Kalshi : milieu de fourchette, relevés « actifs » seulement, fourchette ≤ MAX_SPREAD_PTS (10 par défaut) ;
    probabilité du home = moyenne de « home gagne » et de 1 − « away gagne » (un seul des deux s'il manque), comme
    polymarket_common.charger_pm.
  • Book sharp : dévigage de Shin (polymarket_common.shin_ph), cote home et cote away prises au même instant
    (dernière valeur connue de chacune).
  • Grille de 5 min (paramètre), valeurs « dernière connue » (aucune anticipation), avant le début prévu.
  • UNITÉ = LE MATCH : écart moyen par match, puis moyenne des matchs. Intervalle à 95 % par BOOTSTRAP PAR MATCH
    (tirage des matchs avec remise) ; l'intervalle normal sur les moyennes de match (celui de l'étude du 10/12, qui
    était déjà par match) et l'intervalle NAÏF par instant (instants supposés indépendants, trop étroit) sont gardés
    pour comparaison.
  • Écart signé de deux façons : sur la probabilité du « home » (convention de l'étude du 10/12 ; home et away étant
    arbitraires, un biais favori/outsider s'y annule en partie) et sur la probabilité du FAVORI (favori et tranche
    fixés par la MOYENNE des deux sources, pour ne favoriser aucune des deux). L'image montre l'écart côté favori.
  • Changements assumés par rapport à l'étude 1 (sinon des matchs manquaient) : courbes d'un même match présentes
    dans plusieurs partitions FUSIONNÉES (l'étude 1 gardait la première) ; appariement de repli quand l'uid exact
    manque (mêmes noms à ±1 jour, ou noms inversés : probabilité retournée) — le taux d'appariement est donné ;
    grille calée sur les minutes rondes ; relevés Kalshi réduits au dernier de chaque minute dès la lecture
    (mémoire bornée, sans effet sur une grille de 1 ou 5 min).
  • En direct (après l'heure prévue du début) : décrit à part, seulement aux instants où les DEUX sources ont bougé
    dans les FRAICHEUR_DIRECT_MIN dernières minutes (10), jusqu'à DIRECT_MAX_H heures (5) après le début prévu.
    Jamais mêlé au résultat principal (avant le début), qui reste comparable à l'étude du 10/12.
  • Avance de l'un sur l'autre (comme polymarket_leadlag) : corrélation des VARIATIONS sur la grille, décalages de
    −60 à +60 min (décalage < 0 : Kalshi bouge AVANT le book sharp), seuil du bruit = 95e centile du maximum obtenu
    en appariant chaque série Kalshi à un AUTRE match du MÊME JOUR (sur tout l'historique, deux matchs tirés au
    hasard ne se recouvrent presque jamais dans le temps). Grille de 1 min en plus si la résolution des deux sources
    le permet (écart médian entre deux relevés ≤ RESOLUTION_MAX_MIN, 2 min).

RÈGLE DU TITRE — ÉCRITE LE 20/12/2026 AVANT LE CODE, ELLE NE BOUGE PLUS (seuils en points de %) :
  0. moins de 30 matchs comparés (avant le début)            → « pas encore assez de matchs » (code trop_peu).
  1. « MÊME PRIX » seulement si, pour les DEUX écarts signés (côté favori ET côté home), |écart moyen| < 0,5 ET
     l'intervalle à 95 % bootstrap par match est tout entier dans ]−0,5 ; +0,5[, ET l'écart ABSOLU moyen par match
     est < 1 point                                           → « Tennis : Kalshi et Pinnacle donnent le même prix ».
  2. même condition sur les écarts signés, mais écart absolu ≥ 1 point
                                                             → « aucun écart systématique » (code sans_biais).
  3. un des deux écarts signés avec |écart moyen| ≥ 0,5 ET un intervalle qui exclut 0
                                                             → « ne donnent pas le même prix » (code ecart).
  4. sinon                                                   → « écart encore incertain » (code incertain).
  Ligne « avance » : sous le seuil du bruit → « aucune avance détectée » ; au-dessus mais à ±1 pas de grille →
  « bougent ensemble » ; sinon « X bouge en avance de N min ». Moins de 30 paires → « pas assez de matchs ».
  Image par circuit seulement si au moins 2 circuits (ATP, WTA, Challenger) ont ≥ 30 matchs ; même règle par circuit.
  ITF : jamais sur une image (règle du dépôt) ; décrit dans le rapport privé s'il y en a.

SORTIES (dossier --sortie, /tmp/etude_kalshi_complete par défaut ; JAMAIS dans le dépôt) :
  kalshi_pinnacle_complete.json   rapport PRIVÉ (au coffre : prive/etudes/kalshi_pinnacle_complete.json avec --coffre)
  resume.txt                      résumé texte (Telegram privé)
  legende.txt                     légende courte des images
  kalshi_pinnacle_tennis.png      image 1080 × 1080 pour X
  kalshi_pinnacle_circuits.png    image par circuit (si ≥ 2 circuits à ≥ 30 matchs)
Journal : ce script écrit des prix et des noms de book ; dans un workflow il passe TOUJOURS par scripts/discret.py.

1100 (20/12/2026, Lucas : « La même étude avec Polymarket, lancée en même temps ») — SOURCE AU CHOIX :
  --source kalshi (défaut : exactement l'étude 1099, mêmes fichiers, mêmes noms ; le rapport gagne seulement les champs
  "source": "kalshi" et "reference": "pinnacle") | polymarket | les_deux.
  • Polymarket : relevés parts/pm_ticks_* (polymarket_collector_scripts.py : une ligne par jeton, milieu de fourchette
    « mid », fourchette « spread », « market_type » match/set1/set2, « local_uid » / « local_side » déjà résolus à la
    découverte). Même lecture que Kalshi (polymarket_common._lire_tick, marché « match » seulement, fourchette ≤ 10 pts,
    les deux jetons moyennés), même appariement aux courbes, même grille, même Shin, même bootstrap par match, mêmes
    tableaux, même avance, MÊME RÈGLE DU TITRE (ci-dessus, écrite avant le code, appliquée telle quelle). Le circuit
    vient de la courbe (le relevé Polymarket ne le porte pas). Les relevés sans « match » sont écartés avant le
    décodage JSON (set1 / set2 / événements de service : ~70 % des lignes).
  • Rapport Polymarket : MÊME SCHÉMA JSON que le rapport Kalshi, avec "source": "polymarket" ; les clés historiques
    *_kalshi (partitions_kalshi, matchs_kalshi…) y désignent la source étudiée (schéma inchangé, rien de renommé).
  • les_deux : les courbes ne sont lues QU'UNE fois (filtre sur les uid des deux sources), puis les deux études, puis
    la COMPARAISON DIRECTE Polymarket ↔ Kalshi : mêmes matchs = les deux séries appariées à la MÊME courbe du book
    sharp (orientation et heure de début de la courbe), mêmes instants de grille ; écart = Kalshi − Polymarket
    (points de %), mêmes statistiques, même règle du titre (« même prix » …), avance (décalage < 0 : Polymarket bouge
    AVANT Kalshi). Dans ce rapport, les clés de « resolution » gardent leurs noms : « courbe » = Kalshi,
    « kalshi » = Polymarket. Un match sans courbe du book sharp n'entre pas dans la comparaison (dit dans le rapport).
  SORTIES en plus (même dossier) : polymarket_pinnacle_complete.json, resume_polymarket.txt, legende_polymarket.txt,
  polymarket_pinnacle_tennis.png, polymarket_pinnacle_circuits.png ; polymarket_kalshi_complete.json,
  resume_polymarket_kalshi.txt, legende_polymarket_kalshi.txt, polymarket_kalshi_tennis.png. Au coffre :
  prive/etudes/polymarket_pinnacle_complete.json et prive/etudes/polymarket_kalshi_complete.json.

1103 (21/12/2026, Lucas : « Il faut que ça se fasse automatiquement mais ça peut s'arrêter du jour au lendemain ») —
MISE À JOUR AUTOMATIQUE CHAQUE SEMAINE (le worker Cloudflare lance le workflow le lundi, source les_deux, auto true) et
GARDE-FOU DES SOURCES ARRÊTÉES. Règle écrite avant le code :
  • une source (Kalshi, Polymarket) est « arrêtée » si son dernier jour de relevés (donnees.dernier_jour_kalshi du
    rapport neuf ; à défaut, celui de l'édition précédente) a au moins ARRET_JOURS = 7 jours à la date de l'édition
    (--date, sinon aujourd'hui à Paris) ; sans aucune donnée (ni neuve ni précédente), elle n'est pas « arrêtée » (la
    section reste « bientôt ») ; la comparaison directe Polymarket ↔ Kalshi est arrêtée si l'une des deux l'est ;
  • une comparaison arrêtée GARDE SON ÉDITION PRÉCÉDENTE (relue au coffre, avec --coffre) : rien n'est recalculé pour
    elle au coffre, ni image ni Telegram détaillé ; le rapport gardé porte « arret_collecte » : {dernier_jour (AAAA-MM-
    JJ), constate_le} — la page payante affiche alors « Données arrêtées au JJ/MM/AAAA » pour cette section. Sans
    édition précédente, le rapport neuf est publié, marqué de la même façon ;
  • « changement » = pour une comparaison NON arrêtée, verdict (code) ou titre différent de l'édition précédente, ou
    pas d'édition précédente avec des matchs comparés. Fichiers en plus : resume_court.txt (une ligne par comparaison,
    les sources arrêtées : « collecte Kalshi sans données nouvelles depuis le JJ/MM/AAAA ») et envoi.txt (« tout » s'il
    y a un changement, sinon « court ») : en lancement automatique (--auto), le Telegram privé ne reçoit que le court
    résumé, sauf changement (alors tout, comme avant). Lancement à la main : tout, comme avant.

Usage : python scripts/etude_kalshi_pinnacle_complete.py [--racine .] [--sortie DIR] [--rapatrier] [--coffre]
        [--date JJ/MM/AAAA] [--source kalshi|polymarket|les_deux] [--auto]
"""
import argparse
import bisect
import collections
import datetime as dt
import functools
import json
import math
import os
import random
import re
import statistics as st
import subprocess
import sys
import unicodedata
import zlib
from array import array

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import polymarket_common as pc  # noqa: E402

# ── Paramètres (variables d'environnement, comme les études 1 à 3) ──────────────────────────────────────────────────
PAS_MIN = float(os.environ.get('GRILLE_MIN', '5'))
SEUIL_MEME_PRIX = float(os.environ.get('SEUIL_MEME_PRIX_PTS', '0.5'))
SEUIL_ABS = float(os.environ.get('SEUIL_ECART_ABSOLU_PTS', '1.0'))
N_MIN = int(os.environ.get('N_MIN_MATCHS', '30'))
N_MIN_TRANCHE = int(os.environ.get('N_MIN_TRANCHE', '8'))        # comme etude_devig (tranche affichée dès 8 matchs)
N_BOOT = int(os.environ.get('N_BOOTSTRAP', '2000'))
MAX_LAG_MIN = float(os.environ.get('MAX_LAG_MIN', '60'))
MIN_POINTS = int(os.environ.get('MIN_POINTS', '12'))
N_PERMUT = int(os.environ.get('N_PERMUT', '200'))
N_PERMUT_FIN = int(os.environ.get('N_PERMUT_FIN', '100'))
LEADLAG_MAX_H = float(os.environ.get('LEADLAG_MAX_H', '48'))
FRAICHEUR_DIRECT_MIN = float(os.environ.get('FRAICHEUR_DIRECT_MIN', '10'))
DIRECT_MAX_H = float(os.environ.get('DIRECT_MAX_H', '5'))
RESOLUTION_MAX_MIN = float(os.environ.get('RESOLUTION_MAX_MIN', '2'))
GRAINE = int(os.environ.get('GRAINE', '1099'))
SORTIE = os.environ.get('SORTIE_ETUDE', '/tmp/etude_kalshi_complete')
CLE_COFFRE = 'prive/etudes/kalshi_pinnacle_complete.json'
# 1100 (20/12/2026, Lucas : « La même étude avec Polymarket ») : rapports Polymarket au coffre privé
CLE_COFFRE_POLY = 'prive/etudes/polymarket_pinnacle_complete.json'
CLE_COFFRE_POLY_KALSHI = 'prive/etudes/polymarket_kalshi_complete.json'
SOURCES = ('kalshi', 'polymarket')

# 1100 (20/12/2026, Lucas : « La même étude avec Polymarket ») : libellés et noms de fichiers de chaque comparaison.
# a = la source étudiée, b = la référence ; écart = b − a. Les textes de « kalshi » sont ceux du 1099, au mot près.
_PIED_SHIN = 'Pinnacle sans marge : méthode de Shin. Données relevées par Game Set Algo, étude du {date}.'
SUJETS = {
    'kalshi': {'etude': 'kalshi_pinnacle_complete', 'source': 'kalshi', 'reference': 'pinnacle', 'a': 'Kalshi',
               'b': 'Pinnacle', 'b_long': 'Pinnacle (sans marge)', 'b_court': 'Pinnacle sans marge',
               'fichier': 'kalshi_pinnacle', 'resume': 'resume.txt', 'legende': 'legende.txt', 'pied': _PIED_SHIN},
    'polymarket': {'etude': 'polymarket_pinnacle_complete', 'source': 'polymarket', 'reference': 'pinnacle',
                   'a': 'Polymarket', 'b': 'Pinnacle', 'b_long': 'Pinnacle (sans marge)',
                   'b_court': 'Pinnacle sans marge', 'fichier': 'polymarket_pinnacle',
                   'resume': 'resume_polymarket.txt', 'legende': 'legende_polymarket.txt', 'pied': _PIED_SHIN},
    'polymarket_kalshi': {'etude': 'polymarket_kalshi_complete', 'source': 'polymarket', 'reference': 'kalshi',
                          'a': 'Polymarket', 'b': 'Kalshi', 'b_long': 'Kalshi', 'b_court': 'Kalshi',
                          'fichier': 'polymarket_kalshi', 'resume': 'resume_polymarket_kalshi.txt',
                          'legende': 'legende_polymarket_kalshi.txt',
                          'pied': 'Milieu de fourchette des deux plateformes, mêmes matchs et mêmes instants. '
                                  'Données relevées par Game Set Algo, étude du {date}.'},
}
_SUJET_PAR_ETUDE = {s['etude']: k for k, s in SUJETS.items()}


def sujet_de(x=None):
    """Sujet (dict de SUJETS) d'après une clé, un rapport (champ « etude ») ou un sujet ; Kalshi par défaut (1099)."""
    if isinstance(x, dict):
        if 'a' in x and 'fichier' in x:
            return x
        return SUJETS[_SUJET_PAR_ETUDE.get(x.get('etude'), 'kalshi')]
    return SUJETS.get(x or 'kalshi', SUJETS['kalshi'])

TRANCHES = ((0.50, 0.60, '50–60 %'), (0.60, 0.70, '60–70 %'), (0.70, 0.80, '70–80 %'),
            (0.80, 0.90, '80–90 %'), (0.90, 1.01, '90 %+'))
HORIZONS = ((24.0, 1e9, '> 24 h'), (6.0, 24.0, '6–24 h'), (1.0, 6.0, '1–6 h'), (0.0, 1.0, '< 1 h'))
CIRCUITS = ('ATP', 'WTA', 'Challenger', 'ITF')
CIRCUITS_IMAGE = ('ATP', 'WTA', 'Challenger')                    # ITF : jamais sur une image
_EPOCH = dt.datetime(1970, 1, 1)
_UID = re.compile(r'^(\d{4}-\d{2}-\d{2})_(.+)$')


def progres(n, quoi):
    """Repère lu par discret.py --pouls (numéro de bloc seulement dans le journal public)."""
    print(f'::progres::bloc {n}', flush=True)
    print(f'— {quoi}', flush=True)


# ════════════════════════════════════════════════════════════════════════════════════════════════ outils
def epoch(x):
    """Horodatage ISO (avec ou sans Z / fuseau nul) → secondes UTC ; None si illisible."""
    d = pc.dt(x)
    if d is None:
        return None
    if d.tzinfo is not None:
        d = d.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return (d - _EPOCH).total_seconds()


def minute(t):
    """Minute « fermée à droite » ]m − 60 s ; m] : le dernier relevé de chaque minute est EXACTEMENT la dernière valeur
    connue à la minute ronde m — réduire les relevés ainsi ne change aucune valeur d'une grille de 1 ou 5 min."""
    return math.ceil(t / 60.0)


def jour_de(t):
    return (_EPOCH + dt.timedelta(seconds=t)).strftime('%Y-%m-%d')


try:                                    # même normalisation que les collecteurs et les courbes
    from kalshi_collector import uid_nom  # noqa: E402
except Exception:  # noqa: BLE001 — repli identique (kalshi_collector.uid_nom)
    def uid_nom(nom):
        s = unicodedata.normalize('NFKD', str(nom or '')).encode('ascii', 'ignore').decode()
        s = re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()
        return re.sub(r'\s+', '_', s)


@functools.lru_cache(maxsize=200000)
def shin(oh, oa):
    """polymarket_common.shin_ph, mis en cache : les mêmes paires de cotes reviennent des milliers de fois."""
    return pc.shin_ph(oh, oa)


def circuit_de(event_ticker=None, tournoi=None):
    """Circuit d'après la série Kalshi (KXATPMATCH, KXWTAMATCH, KXATPCHALLENGERMATCH…), sinon le tournoi de la
    courbe (même découpage que fetch_book_curves.categorie ; WTA 125 compté avec la WTA)."""
    s = str(event_ticker or '').upper().split('-')[0]
    if s:
        if 'ITF' in s:
            return 'ITF'
        if 'CHALLENGER' in s:
            return 'Challenger'
        if s.startswith('KXWTA'):
            return 'WTA'
        if s.startswith('KXATP'):
            return 'ATP'
    t = str(tournoi or '').lower()
    if not t:
        return None
    if 'itf' in t:
        return 'ITF'
    if 'challenger' in t:
        return 'Challenger'
    if t.startswith('wta') or 'women' in t or '125' in t:
        return 'WTA'
    return 'ATP'


def tranche_de(pf):
    for lo, hi, lab in TRANCHES:
        if lo <= pf < hi:
            return lab
    return None


def horizon_de(heures):
    for lo, hi, lab in HORIZONS:
        if lo <= heures < hi:
            return lab
    return None


def valeur_avant(ts, ps, t):
    """Dernière valeur connue à t (escalier) et son horodatage ; (None, None) avant le premier point."""
    i = bisect.bisect_right(ts, t) - 1
    return (ps[i], ts[i]) if i >= 0 else (None, None)


# ════════════════════════════════════════════════════════════════════════════════════════════════ book sharp
def lignes_courbes(racine='.'):
    """Lignes brutes des courbes, en flux : tout l'historique (parts/hist_book_*, lu par oddspapi_v5 comme partout —
    le répertoire courant doit être la racine), puis TOUTES les partitions live du marché « match » (un point par
    ligne : parts/live_match_* et parts/live_ancien/live_match_*, copies d'avant le 15/10). L'étude du 10/12 lisait le
    live par curves_parts.rebuild, qui ne garde que 10 jours : ici, rien n'est écarté. Un point lu deux fois (même
    jour dans deux copies, .jsonl et .gz) est fusionné par horodatage dans charger_pinnacle."""
    import glob
    import oddspapi_v5 as ov
    try:
        for line in ov.open_curves('book_curves.jsonl', verbose=False):
            yield line
    except FileNotFoundError:
        print('⚠️ courbes : aucun historique (parts/hist_book_*)')
    except Exception as e:  # noqa: BLE001
        print(f'⚠️ courbes : historique illisible ({type(e).__name__})')
    for motif in ('parts/live_match_*.jsonl', 'parts/live_match_*.jsonl.gz',
                  'parts/live_ancien/live_match_*.jsonl', 'parts/live_ancien/live_match_*.jsonl.gz'):
        for p in sorted(glob.glob(os.path.join(racine, motif))):
            try:
                with pc._open(p) as f:
                    for line in f:
                        yield line
            except (OSError, EOFError, UnicodeDecodeError):
                print('⚠️ courbes : une partition live illisible (ignorée)')


_RE_UID = re.compile(r'"local_uid":\s*"([^"]+)"')


def uids_kalshi(fichiers):
    """Premier passage, rapide (sans décoder le JSON) : les uid présents dans les relevés Kalshi. Sert à ne garder en
    mémoire que les courbes qui peuvent s'apparier (le live couvre bien plus de matchs que Kalshi)."""
    out = set()
    for p in fichiers:
        try:
            with pc._open(p) as f:
                for line in f:
                    m = _RE_UID.search(line)
                    if m:
                        out.add(m.group(1))
        except (OSError, EOFError):
            continue
    return out


def garde_pour(kuids):
    """Filtre des courbes à garder : même uid qu'un match Kalshi, ou mêmes noms (dans un sens ou l'autre) à ±1 jour —
    exactement ce que l'Apparieur peut retrouver ensuite."""
    cles = set()
    for u in kuids:
        m = _UID.match(u)
        if m:
            cles.add((m.group(2), m.group(1)))

    def garder(uid, home, away):
        if uid in kuids:
            return True
        m = _UID.match(str(uid or ''))
        if not m:
            return False
        try:
            j = dt.date.fromisoformat(m.group(1))
        except ValueError:
            return False
        jours = [(j + dt.timedelta(days=k)).isoformat() for k in (-1, 0, 1)]
        noms = [m.group(2)]
        if home and away:
            noms.append(f'{uid_nom(away)}_{uid_nom(home)}')
        return any((n, d) in cles for n in noms for d in jours)
    return garder


def serie_shin(h, a):
    """{t: cote home}, {t: cote away} → (temps, probabilité home Shin), cotes prises à la dernière valeur connue."""
    ts, ps = array('d'), array('d')
    ch = ca = None
    for t in sorted(set(h) | set(a)):
        ch = h.get(t, ch)
        ca = a.get(t, ca)
        if ch is None or ca is None:
            continue
        p = shin(ch, ca)
        if p is not None and 0.0 < p < 1.0:
            ts.append(t)
            ps.append(p)
    return ts, ps


def charger_pinnacle(lignes, sharp=None, garder=None):
    """{uid: {'ct', 't', 'p', 'home', 'away', 'tournoi', 'n_rec'}} — courbes du book sharp, FUSIONNÉES par uid (points
    réunis par horodatage, toutes partitions et toutes sources confondues). Deux formes de ligne : une courbe entière
    (historique : home_curve / away_curve) ou un point (live : t, ho, ao). `garder(uid, home, away)` : filtre mémoire
    (garde_pour) ; les courbes écartées ne sont que comptées (jour du début)."""
    sharp = sharp or pc.SHARP
    brut, n_lignes, n_rec, hors = {}, 0, 0, {}
    for line in lignes:
        n_lignes += 1
        if sharp not in line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get('book') != sharp:
            continue
        uid, ct = r.get('uid'), epoch(r.get('commence_time'))
        if not uid or ct is None:
            continue
        n_rec += 1
        e = brut.get(uid)
        if e is None:
            if garder is not None and not garder(uid, r.get('home'), r.get('away')):
                hors[uid] = ct
                continue
            e = brut[uid] = {'h': {}, 'a': {}, 'n_rec': 0, 'n_live': 0}
        e['n_rec'] += 1
        e['ct'] = ct                                # la dernière écriture fait foi (match reprogrammé)
        e['home'], e['away'], e['tournoi'] = r.get('home'), r.get('away'), r.get('tournament')
        if 'home_curve' in r or 'away_curve' in r:
            for cle, champ in (('h', 'home_curve'), ('a', 'away_curve')):
                d = e[cle]
                for q in r.get(champ) or ():
                    try:
                        t, o = epoch(q[0]), float(q[1])
                    except (TypeError, ValueError, IndexError):
                        continue
                    if t is not None and o > 1:
                        d[t] = o
        else:
            e['n_live'] += 1
            t = epoch(r.get('t'))
            for cle, champ in (('h', 'ho'), ('a', 'ao')):
                try:
                    o = float(r.get(champ))
                except (TypeError, ValueError):
                    continue
                if t is not None and o > 1:
                    e[cle][t] = o
    out = {}
    for uid, e in brut.items():
        ts, ps = serie_shin(e['h'], e['a'])
        if len(ts) >= 2:
            out[uid] = {'ct': e['ct'], 't': ts, 'p': ps, 'home': e['home'], 'away': e['away'],
                        'tournoi': e['tournoi'], 'n_rec': e['n_rec']}
    tous = {u: e['ct'] for u, e in brut.items()}
    tous.update(hors)
    stats = {'lignes_lues': n_lignes, 'enregistrements': n_rec, 'matchs_avec_courbe': len(out),
             'matchs_fusionnes': sum(1 for e in brut.values() if e['n_rec'] - e['n_live'] > 1),
             'matchs_avec_live': sum(1 for e in brut.values() if e['n_live']),
             'matchs_book_vus': len(tous), 'matchs_ecartes_sans_kalshi': len(hors)}
    return out, stats, tous


# ════════════════════════════════════════════════════════════════════════════════════════════════ appariement
class Apparieur:
    """uid Kalshi → (uid de la courbe, retourner ?, mode). Modes, dans l'ordre : exact ; mêmes noms à ±1 jour
    (date) ; noms inversés le même jour ou à ±1 jour (inverse : probabilité home retournée). Plusieurs candidats
    au même rang → ambigu (rien)."""

    RANG = {'exact': 0, 'date': 1, 'inverse': 2}

    def __init__(self, pin):
        self.pin = pin
        self.par_noms = collections.defaultdict(list)
        self.par_inv = collections.defaultdict(list)
        for uid, e in pin.items():
            m = _UID.match(uid)
            if not m:
                continue
            self.par_noms[(m.group(2), m.group(1))].append(uid)
            if e.get('home') and e.get('away'):
                inv = f"{uid_nom(e['away'])}_{uid_nom(e['home'])}"
                if inv != m.group(2):
                    self.par_inv[(inv, m.group(1))].append(uid)
        self.cache = {}
        self.ambigus = 0

    def __call__(self, kuid):
        if kuid in self.cache:
            return self.cache[kuid]
        r = self._chercher(kuid)
        self.cache[kuid] = r
        return r

    def _chercher(self, kuid):
        if kuid in self.pin:
            return (kuid, False, 'exact')
        m = _UID.match(str(kuid or ''))
        if not m:
            return None
        try:
            j = dt.date.fromisoformat(m.group(1))
        except ValueError:
            return None
        voisins = [(j + dt.timedelta(days=k)).isoformat() for k in (-1, 1)]
        for mode, index, jours, flip in (('date', self.par_noms, voisins, False),
                                         ('inverse', self.par_inv, [m.group(1)] + voisins, True)):
            cands = sorted({u for d in jours for u in index.get((m.group(2), d), ())})
            if len(cands) == 1:
                return (cands[0], flip, mode)
            if len(cands) > 1:
                self.ambigus += 1
                return None
        return None


# ════════════════════════════════════════════════════════════════════════════════════════════════ Kalshi
def charger_kalshi(fichiers, apparieur, max_spread=None):
    """Relevés Kalshi en flux. Seuls les matchs appariés à une courbe sont gardés, réduits au dernier relevé de chaque
    minute (mémoire bornée). Renvoie (series, infos) :
      series = {uid_kalshi: {'t': array, 'p': array (proba home de la COURBE), 'pin': uid, 'mode', 'circuit'}}."""
    return charger_releves(fichiers, apparieur, max_spread, source='kalshi')


def charger_polymarket(fichiers, apparieur, max_spread=None):
    """1100 (20/12/2026, Lucas : « La même étude avec Polymarket ») : relevés Polymarket (parts/pm_ticks_*), marché
    « match » seulement, même lecture que Kalshi. Le circuit vient de la courbe appariée."""
    return charger_releves(fichiers, apparieur, max_spread, source='polymarket')


def charger_releves(fichiers, apparieur, max_spread=None, source='kalshi'):
    """Relevés d'une plateforme (1099 : Kalshi ; 1100 : Kalshi ou Polymarket, polymarket_common._lire_tick), en flux.
    Kalshi : statut actif seulement, circuit d'après event_ticker. Polymarket : market_type == « match » (lignes sans
    « "match" » écartées avant le décodage), circuit d'après le tournoi de la courbe appariée."""
    max_spread = pc.MAX_SPREAD if max_spread is None else max_spread
    poly = source == 'polymarket'
    pin = getattr(apparieur, 'pin', None) or {}
    cotes = {}                                       # (uid, side) -> [array t, array mid]
    vus = {}                                         # uid -> [relevés valides, circuit]
    dernier_brut = {}                                # (uid, side) -> t du relevé précédent (résolution)
    ecarts = []                                      # échantillon d'écarts entre relevés (minutes)
    n_lus = n_valides = n_ecarts = 0
    rng = random.Random(GRAINE)
    for p in fichiers:
        try:
            f = pc._open(p)
        except OSError:
            continue
        with f:
            for line in f:
                if '"local_uid"' not in line:
                    continue
                if poly and '"match"' not in line:       # 1100 : set1 / set2 écartés sans décoder (≈ 70 % des lignes)
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                n_lus += 1
                lu = pc._lire_tick(r, source)
                if lu is None:
                    continue
                m, sp = lu
                uid, side, t = r.get('local_uid'), r.get('local_side'), epoch(r.get('ts'))
                if not uid or side not in ('home', 'away') or t is None or m is None:
                    continue
                try:
                    m = float(m)
                except (TypeError, ValueError):
                    continue
                if not (0.0 < m < 1.0):
                    continue
                try:
                    sp = float(sp) if sp is not None else None
                except (TypeError, ValueError):
                    sp = None
                if sp is not None and sp > max_spread:
                    continue
                n_valides += 1
                v = vus.get(uid)
                if v is None:
                    v = vus[uid] = [0, None if poly else circuit_de(r.get('event_ticker'))]
                v[0] += 1
                k = (uid, side)
                tp = dernier_brut.get(k)
                if tp is not None and t > tp:            # échantillon uniforme (réservoir) sur toute la période
                    n_ecarts += 1
                    if len(ecarts) < 200000:
                        ecarts.append((t - tp) / 60.0)
                    else:
                        j = rng.randrange(n_ecarts)
                        if j < 200000:
                            ecarts[j] = (t - tp) / 60.0
                dernier_brut[k] = t
                if apparieur(uid) is None:
                    continue
                c = cotes.get(k)
                if c is None:
                    c = cotes[k] = [array('d'), array('d')]
                ts, ms = c
                if ts and t >= ts[-1] and minute(t) == minute(ts[-1]):
                    ts[-1], ms[-1] = t, m               # même minute : le dernier relevé l'emporte
                else:
                    ts.append(t)
                    ms.append(m)
    # Choix d'un seul uid Kalshi par courbe (exact > date > inverse, puis le plus de relevés)
    choix = {}
    for uid in {u for u, _ in cotes}:
        a = apparieur(uid)
        if a is None:
            continue
        cle_ = (Apparieur.RANG[a[2]], -vus[uid][0])
        if a[0] not in choix or cle_ < choix[a[0]][0]:
            choix[a[0]] = (cle_, uid)
    gardes = {uid for _, uid in choix.values()}
    if poly:                                         # 1100 : circuit d'après la courbe appariée (sinon « inconnu »)
        for uid, v in vus.items():
            a = apparieur(uid)
            if a is not None and v[1] is None:
                v[1] = circuit_de(None, (pin.get(a[0]) or {}).get('tournoi'))
    series, modes = {}, collections.Counter()
    for uid in sorted(gardes):
        pin_uid, flip, mode = apparieur(uid)
        ev = []
        for side in ('home', 'away'):
            c = cotes.get((uid, side))
            if c:
                ordre = sorted(range(len(c[0])), key=c[0].__getitem__)
                ev.extend((c[0][i], 0 if side == 'home' else 1, c[1][i]) for i in ordre)
        ev.sort()
        ts, ps = array('d'), array('d')
        ch = ca = None
        for t, s, m in ev:
            if s == 0:
                ch = m
            else:
                ca = m
            if ch is not None and ca is not None:
                p = (ch + (1.0 - ca)) / 2.0
            elif ch is not None:
                p = ch
            else:
                continue
            if flip:
                p = 1.0 - p
            if ts and minute(t) == minute(ts[-1]):
                ts[-1], ps[-1] = t, p
            else:
                ts.append(t)
                ps.append(p)
        if len(ts) >= 2:
            series[uid] = {'t': ts, 'p': ps, 'pin': pin_uid, 'mode': mode, 'circuit': vus[uid][1]}
            modes[mode] += 1
    matchs_kalshi = {u for u, v in vus.items() if v[0] >= 2}
    par_circuit = collections.Counter(vus[u][1] or 'inconnu' for u in matchs_kalshi)
    infos = {'partitions': len(fichiers), 'ticks_lus': n_lus, 'ticks_valides': n_valides,
             'matchs_kalshi': len(matchs_kalshi), 'matchs_kalshi_par_circuit': dict(par_circuit),
             'apparies': len(series), 'modes': dict(modes), 'ambigus': apparieur.ambigus,
             'ecart_median_releves_min': round(st.median(ecarts), 3) if ecarts else None}
    return series, infos


# ════════════════════════════════════════════════════════════════════════════════════════════════ comparaison
def instants(kt, kp, pt, pp, ct, pas_min=None, fraicheur_min=None, direct_max_h=None):
    """[(T, p_book, p_kalshi, phase)] sur la grille (minutes rondes). Avant le début : comme
    polymarket_common.instants_communs (dernière valeur connue, courbe limitée aux points < début).
    En direct : seulement si les deux sources ont bougé dans les `fraicheur_min` dernières minutes."""
    pas = (pas_min or PAS_MIN) * 60.0
    fr = (FRAICHEUR_DIRECT_MIN if fraicheur_min is None else fraicheur_min) * 60.0
    dmax = (DIRECT_MAX_H if direct_max_h is None else direct_max_h) * 3600.0
    out = []
    if len(kt) < 1 or len(pt) < 1:
        return out
    n_pre = bisect.bisect_left(pt, ct)                     # points de courbe strictement avant le début
    if n_pre >= 1:
        t0 = math.ceil(max(kt[0], pt[0]) / pas) * pas
        t1 = min(kt[-1], pt[n_pre - 1], ct - 1e-6)
        T = t0
        while T <= t1:
            a, _ = valeur_avant(kt, kp, T)
            b, _ = valeur_avant(pt, pp, T)
            if a is not None and b is not None:
                out.append((T, b, a, 'avant'))
            T += pas
    t0 = math.ceil(ct / pas) * pas
    t1 = min(kt[-1], pt[-1], ct + dmax)
    T = t0
    while T <= t1:
        a, ta = valeur_avant(kt, kp, T)
        b, tb = valeur_avant(pt, pp, T)
        if a is not None and b is not None and T - ta <= fr and T - tb <= fr and tb >= ct - fr:
            out.append((T, b, a, 'direct'))
        T += pas
    return out


class Cumul:
    """Par groupe et par match : [n, Σ écart home, Σ écart favori, Σ |écart|, n à < 1 pt] + sommes par instant."""

    def __init__(self):
        self.g = collections.defaultdict(dict)
        self.inst = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])   # n, Σh, Σh², Σf, Σf²

    def ajouter(self, groupe, uid, d_home, d_fav):
        m = self.g[groupe].get(uid)
        if m is None:
            m = self.g[groupe][uid] = [0, 0.0, 0.0, 0.0, 0]
        m[0] += 1
        m[1] += d_home
        m[2] += d_fav
        m[3] += abs(d_home)
        m[4] += 1 if abs(d_home) < 1.0 else 0
        s = self.inst[groupe]
        s[0] += 1
        s[1] += d_home
        s[2] += d_home * d_home
        s[3] += d_fav
        s[4] += d_fav * d_fav


def comparer(series, pin, pas_min=None):
    """Compare chaque match apparié ; renvoie (Cumul, données par match pour l'avance, compteurs)."""
    cumul = Cumul()
    matchs_ll = []
    n_av = n_di = 0
    sans_instant = 0
    for kuid, s in series.items():
        e = pin[s['pin']]
        ct = e['ct']
        circuit = s['circuit'] or circuit_de(None, e.get('tournoi')) or 'inconnu'
        mois = jour_de(ct)[:7]
        pts = instants(s['t'], s['p'], e['t'], e['p'], ct, pas_min)
        if not any(x[3] == 'avant' for x in pts):
            sans_instant += 1
        for T, p_b, p_k, phase in pts:
            d_home = (p_b - p_k) * 100.0
            p_moy = (p_b + p_k) / 2.0
            d_fav = d_home if p_moy >= 0.5 else -d_home
            pf = max(p_moy, 1.0 - p_moy)
            if phase == 'direct':
                n_di += 1
                cumul.ajouter('phase:direct', kuid, d_home, d_fav)
                continue
            n_av += 1
            for g in ('global', 'phase:avant', f'circuit:{circuit}', f'mois:{mois}',
                      f'tranche:{tranche_de(pf)}', f'horizon:{horizon_de((ct - T) / 3600.0)}'):
                cumul.ajouter(g, kuid, d_home, d_fav)
        if any(x[3] == 'avant' for x in pts):
            matchs_ll.append({'uid': kuid, 'ct': ct, 'jour': jour_de(ct), 'kt': s['t'], 'kp': s['p'],
                              'pt': e['t'], 'pp': e['p']})
    return cumul, matchs_ll, {'instants_avant': n_av, 'instants_direct': n_di, 'apparies_sans_instant': sans_instant}


# ════════════════════════════════════════════════════════════════════════════════════════════════ statistiques
def ic_normal(v):
    if len(v) < 2:
        return None
    m = st.mean(v)
    se = st.stdev(v) / math.sqrt(len(v))
    return [m - 1.96 * se, m + 1.96 * se]


def bootstrap(v, n_boot=None, graine=0):
    """Intervalle à 95 % par bootstrap PAR MATCH : `v` = une valeur par match, tirées avec remise."""
    if len(v) < 2:
        return None
    rng = random.Random(graine)
    n = len(v)
    moy = sorted(sum(rng.choices(v, k=n)) / n for _ in range(n_boot or N_BOOT))
    return [moy[int(0.025 * (len(moy) - 1))], moy[int(math.ceil(0.975 * (len(moy) - 1)))]]


def _r(x, k=3):
    return None if x is None else round(x, k)


def stats_groupe(cumul, groupe, n_boot=None):
    par_match = cumul.g.get(groupe) or {}
    if not par_match:
        return {'n_matchs': 0, 'n_instants': 0}
    graine = GRAINE + zlib.crc32(groupe.encode('utf-8'))
    out = {'n_matchs': len(par_match), 'n_instants': sum(m[0] for m in par_match.values())}
    s = cumul.inst[groupe]
    for nom, i, j in (('fav', 2, 3), ('home', 1, 1)):
        v = [m[i] / m[0] for m in par_match.values()]
        n = s[0]
        moy_i = s[j] / n
        var_i = max(s[j + 1] / n - moy_i * moy_i, 0.0) * n / max(n - 1, 1)
        se_i = math.sqrt(var_i / n) if n > 1 else None
        ib = bootstrap(v, n_boot, graine + i)
        icn = ic_normal(v)
        out[nom] = {'moyen': _r(st.mean(v)), 'median': _r(st.median(v)),
                    'ic_bootstrap_match': None if ib is None else [_r(x) for x in ib],
                    'ic_normal_match': None if icn is None else [_r(x) for x in icn],
                    'moyen_instants': _r(moy_i),
                    'ic_naif_instants': None if se_i is None else [_r(moy_i - 1.96 * se_i), _r(moy_i + 1.96 * se_i)]}
    va = [m[3] / m[0] for m in par_match.values()]
    ib = bootstrap(va, n_boot, graine + 7)
    out['absolu'] = {'moyen': _r(st.mean(va)), 'median': _r(st.median(va)),
                     'ic_bootstrap_match': None if ib is None else [_r(x) for x in ib]}
    out['part_instants_moins_1pt'] = _r(sum(m[4] for m in par_match.values()) / out['n_instants'], 4)
    out['part_moins_1pt_moyenne_par_match'] = _r(st.mean(m[4] / m[0] for m in par_match.values()), 4)
    return out


def tableau(cumul, prefixe, ordre=None, n_min=1, n_boot=None):
    cles = [g[len(prefixe) + 1:] for g in cumul.g if g.startswith(prefixe + ':')]
    if ordre:
        cles = [c for c in ordre if c in cles] + sorted(c for c in cles if c not in ordre)
    else:
        cles = sorted(cles)
    out = {}
    for c in cles:
        s = stats_groupe(cumul, f'{prefixe}:{c}', n_boot)
        if s['n_matchs'] >= n_min:
            out[c] = s
    return out


# ════════════════════════════════════════════════════════════════════════════════════════════════ règle du titre
def _dans(ic, s):
    return ic is not None and -s < ic[0] and ic[1] < s


def _exclut_zero(ic):
    return ic is not None and (ic[0] > 0 or ic[1] < 0)


def verdict(g, seuil=None, seuil_abs=None, n_min=None, sujet=None):
    """Règle écrite avant le code (en-tête). `g` = stats_groupe(...) du groupe jugé.
    1100 : `sujet` (SUJETS) ne change que les noms dans les textes ; Kalshi / Pinnacle par défaut (textes du 1099)."""
    seuil = SEUIL_MEME_PRIX if seuil is None else seuil
    seuil_abs = SEUIL_ABS if seuil_abs is None else seuil_abs
    n_min = N_MIN if n_min is None else n_min
    S = sujet_de(sujet)
    a, b = S['a'], S['b']
    n = g.get('n_matchs', 0)
    if n < n_min:
        return {'code': 'trop_peu', 'titre': f'Tennis : pas encore assez de matchs pour comparer {a} et {b}',
                'phrase': f'{n} match(s) comparé(s) : il en faut au moins {n_min}.'}
    signes = [g['fav'], g['home']]
    sans_biais = all(abs(x['moyen']) < seuil and _dans(x['ic_bootstrap_match'], seuil) for x in signes)
    f = g['fav']['moyen']
    if sans_biais and g['absolu']['moyen'] < seuil_abs:
        return {'code': 'meme_prix', 'titre': f'Tennis : {a} et {b} donnent le même prix',
                'phrase': f"Aucun écart systématique (moins de {fr_nb(seuil, 1)} point) et "
                          f"{fr_nb(g['absolu']['moyen'], 2)} point d'écart absolu en moyenne."}
    if sans_biais:
        return {'code': 'sans_biais', 'titre': f'Tennis : aucun écart systématique entre {a} et {b}',
                'phrase': f"Mais les deux prix diffèrent de {fr_nb(g['absolu']['moyen'], 1)} point en moyenne, "
                          f"dans un sens ou dans l'autre."}
    ecart = [x for x in signes if abs(x['moyen']) >= seuil and _exclut_zero(x['ic_bootstrap_match'])]
    if ecart:
        if ecart[0] is g['fav']:
            sens = 'plus haut' if f > 0 else 'plus bas'
            phrase = f"{S['b_long']} place le favori {fr_nb(abs(f), 1)} point {sens} que {a}."
        else:
            h = g['home']['moyen']
            phrase = (f"Écart de {fr_nb(abs(h), 1)} point sur le joueur cité en premier "
                      f"({S['b_court']} {'au-dessus' if h > 0 else 'en dessous'} de {a}).")
        return {'code': 'ecart', 'titre': f'Tennis : {a} et {b} ne donnent pas le même prix', 'phrase': phrase}
    return {'code': 'incertain', 'titre': f'Tennis : écart entre {a} et {b} encore incertain',
            'phrase': "L'intervalle à 95 % reste trop large pour conclure."}


def phrase_avance(ll, sujet=None):
    """Ligne « avance » de l'image (règle de l'en-tête). 1100 : noms d'après `sujet` (Kalshi / Pinnacle par défaut)."""
    S = sujet_de(sujet)
    a, b = S['a'], S['b']
    if not ll or ll.get('n_paires', 0) < N_MIN or ll.get('seuil_bruit_95') is None:
        return "Avance de l'un sur l'autre : pas encore assez de matchs pour la mesurer."
    lag, pas = ll['lag_optimal_min'], ll['grille_min']
    if ll['correlation_max'] <= ll['seuil_bruit_95']:
        return f"Aucune avance de {a} sur {b} détectée : son plus grand décalage reste sous le seuil du bruit."
    if abs(lag) <= pas:
        return f"{a} et {b} bougent ensemble : aucun décalage mesurable au-delà de {fr_nb(pas, 0)} min."
    if lag < 0:
        return f"{a} bouge en avance sur {b} d'environ {fr_nb(-lag, 0)} min (au-dessus du seuil du bruit)."
    return f"{b} bouge en avance sur {a} d'environ {fr_nb(lag, 0)} min (au-dessus du seuil du bruit)."


# ════════════════════════════════════════════════════════════════════════════════════════════════ avance (lead/lag)
try:
    import numpy as _np
except Exception:  # noqa: BLE001 — repli en Python pur (lent : petits volumes seulement)
    _np = None


def grille_vals(ts, ps, i0, i1, pas):
    """Valeurs « dernière connue » aux instants i·pas, i0 ≤ i ≤ i1 (array : mémoire bornée sur la grille de 1 min).
    i0·pas ≥ premier point : jamais de trou au début."""
    out = array('d')
    j, cur, n = 0, None, len(ts)
    for i in range(i0, i1 + 1):
        T = i * pas
        while j < n and ts[j] <= T:
            cur = ps[j]
            j += 1
        out.append(cur if cur is not None else float('nan'))
    return out


def correls_lags(x, y, kmax, numpy=True):
    """Corrélation de Pearson de x[i+k] et y[i] pour k = −kmax…kmax (absente si une des deux tranches est plate).
    k < 0 : x (Kalshi) bouge AVANT y (book sharp) — même convention que polymarket_leadlag.profil_lag.
    Avec numpy : toutes les sommes croisées d'un coup par FFT (zéros ajoutés : aucun repliement), le reste par sommes
    cumulées — mêmes nombres que la boucle en Python pur (vérifié par les tests)."""
    n = min(len(x), len(y))
    out = {}
    if numpy and _np is not None:
        if n < 3:
            return out
        X, Y = _np.asarray(x[:n], dtype=float), _np.asarray(y[:n], dtype=float)
        z = _np.zeros(1)
        cx, cy = _np.concatenate((z, _np.cumsum(X))), _np.concatenate((z, _np.cumsum(Y)))
        cx2, cy2 = _np.concatenate((z, _np.cumsum(X * X))), _np.concatenate((z, _np.cumsum(Y * Y)))
        ks = _np.arange(-kmax, kmax + 1)
        ks = ks[n - _np.abs(ks) >= 3]
        m = (n - _np.abs(ks)).astype(float)
        pos = ks >= 0
        xa, xb = _np.where(pos, ks, 0), _np.where(pos, n, n + ks)
        ya, yb = _np.where(pos, 0, -ks), _np.where(pos, n - ks, n)
        sa, sb = cx[xb] - cx[xa], cy[yb] - cy[ya]
        va = (cx2[xb] - cx2[xa]) - sa * sa / m
        vb = (cy2[yb] - cy2[ya]) - sb * sb / m
        L = 1 << int(2 * n - 1).bit_length()
        c = _np.fft.irfft(_np.fft.rfft(X, L) * _np.conj(_np.fft.rfft(Y, L)), L)
        sab = c[ks % L]
        for k, a, b, s1, s2, mm, s12 in zip(ks.tolist(), va.tolist(), vb.tolist(), sa.tolist(), sb.tolist(),
                                            m.tolist(), sab.tolist()):
            if a > 1e-15 and b > 1e-15:
                out[k] = (s12 - s1 * s2 / mm) / math.sqrt(a * b)
        return out
    for k in range(-kmax, kmax + 1):
        m = n - abs(k)
        if m < 3:
            continue
        a = x[k:n] if k >= 0 else x[0:n + k]
        b = y[0:n - k] if k >= 0 else y[-k:n]
        sa, sb = sum(a), sum(b)
        va = sum(u * u for u in a) - sa * sa / m
        vb = sum(u * u for u in b) - sb * sb / m
        if va <= 1e-15 or vb <= 1e-15:
            continue
        sab = sum(u * w for u, w in zip(a, b))
        out[k] = (sab - sa * sb / m) / math.sqrt(va * vb)
    return out


def lead_lag(matchs, pas_min, n_permut, max_lag_min=None, min_points=None, max_h=None, graine=None, numpy=True):
    """Profil de corrélation des variations par décalage, et seuil du bruit par appariements factices DU MÊME JOUR."""
    max_lag_min = MAX_LAG_MIN if max_lag_min is None else max_lag_min
    min_points = MIN_POINTS if min_points is None else min_points
    max_h = LEADLAG_MAX_H if max_h is None else max_h
    pas = pas_min * 60.0
    kmax = int(round(max_lag_min / pas_min))
    grilles = []
    for m in matchs:
        ct, lim = m['ct'], m['ct'] - max_h * 3600.0
        fin = int(math.floor((ct - 1e-6) / pas))
        g = {'jour': m['jour'], 'uid': m['uid']}
        for cote, ts, ps in (('k', m['kt'], m['kp']), ('p', m['pt'], m['pp'])):
            i0 = int(math.ceil(max(ts[0], lim) / pas))
            i1 = min(int(math.floor(ts[-1] / pas)), fin)
            g[cote] = (i0, grille_vals(ts, ps, i0, i1, pas)) if i1 >= i0 else None
        if g['k'] and g['p']:
            grilles.append(g)

    def paire(gk, gp):
        (a0, va), (b0, vb) = gk['k'], gp['p']
        i0, i1 = max(a0, b0), min(a0 + len(va) - 1, b0 + len(vb) - 1)
        if i1 - i0 < min_points:
            return None
        x = va[i0 - a0:i1 - a0 + 1]
        y = vb[i0 - b0:i1 - b0 + 1]
        if numpy and _np is not None:
            return _np.diff(_np.frombuffer(x, dtype=float)), _np.diff(_np.frombuffer(y, dtype=float))
        dx = [v - u for u, v in zip(x, x[1:])]
        dy = [v - u for u, v in zip(y, y[1:])]
        return dx, dy

    def profil(couples):
        acc = collections.defaultdict(list)
        n = 0
        for gk, gp in couples:
            pr = paire(gk, gp)
            if pr is None:
                continue
            n += 1
            for k, c in correls_lags(pr[0], pr[1], kmax, numpy).items():
                acc[k].append(c)
        return {k: sum(v) / len(v) for k, v in acc.items() if v}, n

    vrai, n = profil([(g, g) for g in grilles])
    res = {'grille_min': pas_min, 'n_paires': n, 'max_lag_min': max_lag_min}
    if not vrai or n == 0:
        res.update({'profil': {}, 'lag_optimal_min': None, 'correlation_max': None, 'seuil_bruit_95': None,
                    'concluant': False})
        return res
    best = max(vrai, key=lambda k: vrai[k])
    par_jour = collections.defaultdict(list)
    for g in grilles:
        par_jour[g['jour']].append(g)
    rng = random.Random(GRAINE if graine is None else graine)
    nul, n_faux = [], []
    for _ in range(max(0, n_permut)):
        couples = []
        for gs in par_jour.values():
            if len(gs) < 2:
                continue
            autres = gs[:]
            rng.shuffle(autres)
            couples.extend((b, a) for a, b in zip(gs, autres) if a['uid'] != b['uid'])
        if not couples:
            break
        pr, nf = profil(couples)
        if pr:
            nul.append(max(pr.values()))
            n_faux.append(nf)
    seuil = None
    if nul:
        nul.sort()
        seuil = nul[int(0.95 * (len(nul) - 1))]
    lag = best * pas_min
    res.update({'profil': {str(round(k * pas_min, 1)): round(v, 4) for k, v in sorted(vrai.items())},
                'lag_optimal_min': lag, 'correlation_max': round(vrai[best], 4),
                'seuil_bruit_95': None if seuil is None else round(seuil, 4),
                'n_appariements_factices': len(nul),
                'paires_factices_moyennes': round(st.mean(n_faux), 1) if n_faux else 0,
                'concluant': bool(seuil is not None and vrai[best] > seuil and abs(lag) > pas_min)})
    return res


def resolution(series, pin, kalshi_ecart_median):
    """Écart médian (min) entre deux points de courbe dans les 6 h avant le début, et entre deux relevés Kalshi."""
    ecarts = []
    for s in series.values():
        e = pin[s['pin']]
        ts = [t for t in e['t'] if e['ct'] - 6 * 3600 <= t < e['ct']]
        ecarts.extend((b - a) / 60.0 for a, b in zip(ts, ts[1:]) if b > a)
        if len(ecarts) > 400000:
            break
    med_b = round(st.median(ecarts), 3) if ecarts else None
    ok = (med_b is not None and kalshi_ecart_median is not None
          and med_b <= RESOLUTION_MAX_MIN and kalshi_ecart_median <= RESOLUTION_MAX_MIN)
    return {'ecart_median_courbe_min': med_b, 'ecart_median_kalshi_min': kalshi_ecart_median,
            'seuil_min': RESOLUTION_MAX_MIN, 'grille_1_min_possible': bool(ok)}


# ════════════════════════════════════════════════════════════════════════════════════════════════ texte
def fr_nb(x, d=2, signe=False):
    """Nombre à la française : virgule décimale, espace fine des milliers, vrai signe moins."""
    if x is None:
        return '—'
    s = f'{x:+,.{d}f}' if signe else f'{x:,.{d}f}'
    s = s.replace(',', ' ').replace('.', ',').replace('-', '−')
    return s


def fr_ent(n):
    return f'{int(n):,}'.replace(',', ' ')


def date_fr(d):
    return d.strftime('%d/%m/%Y')


def resume_texte(rap):
    """Résumé texte (Telegram privé). 1100 : noms et ligne d'appariement d'après le sujet du rapport."""
    S = sujet_de(rap)
    g = rap['global']
    v = rap['verdict']
    a = rap['appariement']
    L = [f"Étude complète {S['a']} ↔ {S['b']} (tennis) — {rap['date_etude']}", '',
         v['titre'], v['phrase'], '']
    if g.get('n_matchs'):
        f, h = g['fav'], g['home']
        L += [f"Matchs comparés (avant le début) : {fr_ent(g['n_matchs'])} · instants : {fr_ent(g['n_instants'])} "
              f"(grille {fr_nb(rap['parametres']['grille_min'], 0)} min)",
              f"Écart côté favori ({S['b_court']} − {S['a']}) : {fr_nb(f['moyen'], 2, True)} pt, médiane "
              f"{fr_nb(f['median'], 2, True)}, IC95 bootstrap par match [{fr_nb(f['ic_bootstrap_match'][0], 2, True)} ; "
              f"{fr_nb(f['ic_bootstrap_match'][1], 2, True)}] (naïf par instant [{fr_nb(f['ic_naif_instants'][0], 2, True)} ; "
              f"{fr_nb(f['ic_naif_instants'][1], 2, True)}])",
              f"Écart côté home (convention du 10/12) : {fr_nb(h['moyen'], 2, True)} pt, IC95 bootstrap "
              f"[{fr_nb(h['ic_bootstrap_match'][0], 2, True)} ; {fr_nb(h['ic_bootstrap_match'][1], 2, True)}], "
              f"IC normal par match [{fr_nb(h['ic_normal_match'][0], 2, True)} ; {fr_nb(h['ic_normal_match'][1], 2, True)}]",
              f"Écart absolu moyen : {fr_nb(g['absolu']['moyen'], 2)} pt (médiane {fr_nb(g['absolu']['median'], 2)}) · "
              f"instants à moins de 1 pt : {fr_nb(100 * g['part_instants_moins_1pt'], 1)} %", '']
    if 'communs' in a:                           # 1100 : comparaison directe Polymarket ↔ Kalshi
        L.append(f"Mêmes matchs : {fr_ent(a['communs'])} (appariés à la même courbe : Polymarket "
                 f"{fr_ent(a['polymarket_apparies'])}, Kalshi {fr_ent(a['kalshi_apparies'])}) ; "
                 f"{fr_ent(a['comparables_avant'])} avec au moins un instant commun avant le début.")
    else:
        L.append(f"Appariement : {fr_ent(a['apparies'])} / {fr_ent(a['matchs_kalshi'])} matchs {S['a']} "
                 f"({fr_nb(100 * a['taux'], 1)} %) — exact {a['modes'].get('exact', 0)}, date décalée "
                 f"{a['modes'].get('date', 0)}, noms inversés {a['modes'].get('inverse', 0)}, ambigus {a['ambigus']} ; "
                 f"{fr_ent(a['comparables_avant'])} avec au moins un instant commun avant le début.")
    for titre, cle in (('Par tranche du favori', 'par_tranche'), ('Par circuit', 'par_circuit'),
                       ('Avant / en direct', 'par_phase'), ('Par horizon avant le début', 'par_horizon'),
                       ('Par mois', 'par_mois')):
        t = rap.get(cle) or {}
        if not t:
            continue
        L += ['', titre + ' :']
        for k, s in t.items():
            if not s.get('n_matchs'):
                continue
            ib = s['fav']['ic_bootstrap_match']
            L.append(f"  {k} : {fr_ent(s['n_matchs'])} matchs · favori {fr_nb(s['fav']['moyen'], 2, True)} "
                     f"[{fr_nb(ib[0], 2, True) if ib else '—'} ; {fr_nb(ib[1], 2, True) if ib else '—'}] · "
                     f"absolu {fr_nb(s['absolu']['moyen'], 2)} · < 1 pt {fr_nb(100 * s['part_instants_moins_1pt'], 0)} %")
    L += ['', 'Avance (corrélation des variations) :']
    for cle, ll in (rap.get('lead_lag') or {}).items():
        if not ll or ll.get('lag_optimal_min') is None:
            L.append(f"  {cle} : {ll.get('raison', 'pas assez de paires') if ll else 'non calculé'}")
            continue
        L.append(f"  grille {fr_nb(ll['grille_min'], 0)} min · {fr_ent(ll['n_paires'])} matchs · maximum à "
                 f"{fr_nb(ll['lag_optimal_min'], 0, True)} min (corr. {fr_nb(ll['correlation_max'], 3, True)}) · seuil "
                 f"du bruit {fr_nb(ll['seuil_bruit_95'], 3, True) if ll['seuil_bruit_95'] is not None else '—'} · "
                 f"{'CONCLUANT' if ll['concluant'] else 'non concluant'}")
    L += ['', rap['phrase_avance'], MEMOIRE.get(S['etude'], '')]
    return '\n'.join(L).rstrip('\n')


# 1100 (20/12/2026, Lucas : « La même étude avec Polymarket ») : rappel en fin de résumé, par sujet
MEMOIRE = {
    'kalshi_pinnacle_complete': "Pour mémoire, étude du 10/12 : 239 matchs, −0,06 pt [−0,17 ; +0,04] (8 partitions).",
    'polymarket_pinnacle_complete': ("Pour mémoire : la section « Polymarket » de l'étude du 10/12 lisait en réalité "
                                     "les relevés Kalshi (PM_SOURCE=auto) ; ceci est la première étude sur les relevés "
                                     "Polymarket."),
    'polymarket_kalshi_complete': "Écart = Kalshi − Polymarket ; décalage < 0 : Polymarket bouge avant Kalshi.",
}


# ════════════════════════════════════════════════════════════════════════════════════════════════ images
FOND, CADRE, ENCRE, GRIS, GRIS2, BLEU, LIGNE = ((27, 27, 27), (42, 42, 42), (245, 245, 245), (170, 170, 170),
                                                (140, 140, 140), (47, 128, 237), (200, 200, 200))


def disponible():
    """Pillow présent ? (sans Pillow : pas d'image, le reste de l'étude tourne)."""
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


_POLICES = {}


def _police(racine, gras, taille):
    cle = (gras, taille)
    if cle in _POLICES:
        return _POLICES[cle]
    from PIL import ImageFont
    noms = ('barlow-600', 'barlow-500') if gras else ('barlow-400', 'barlow-500')
    essais = [os.path.join(racine, 'algo', 'polices', n + '.woff2') for n in noms]
    essais += ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if gras
               else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    for p in essais:
        try:
            _POLICES[cle] = ImageFont.truetype(p, taille)
            return _POLICES[cle]
        except (OSError, ValueError):
            continue
    try:
        _POLICES[cle] = ImageFont.load_default(size=taille)
    except TypeError:
        _POLICES[cle] = ImageFont.load_default()
    return _POLICES[cle]


def _ajuste(d, racine, texte, gras, taille, largeur, mini=18):
    while taille > mini and d.textlength(texte, font=_police(racine, gras, taille)) > largeur:
        taille -= 2
    return _police(racine, gras, taille)


def _lignes(d, texte, police, largeur):
    mots, out, cur = texte.split(' '), [], ''
    for m in mots:
        t = (cur + ' ' + m).strip()
        if cur and d.textlength(t, font=police) > largeur:
            out.append(cur)
            cur = m
        else:
            cur = t
    if cur:
        out.append(cur)
    return out


def image(chemin, racine, titre, ligne_ecart, ligne_n, rangees, ligne_avance, date_etude, axe=None, phrase=None,
          sujet=None):
    """PNG 1080 × 1080 au style de l'image du 10/12 : rangees = [(libellé, sous-libellé, moyen, [lo, hi], gras)] ;
    phrase = la phrase du verdict (règle du titre), sous le nombre de matchs.
    1100 : `sujet` donne les noms de l'axe et le pied (Kalshi / Pinnacle par défaut, textes du 1099)."""
    S = sujet_de(sujet)
    from PIL import Image, ImageDraw
    W = H = 1080
    im = Image.new('RGB', (W, H), FOND)
    d = ImageDraw.Draw(im)
    marge = 65
    larg = W - 2 * marge
    f = _ajuste(d, racine, titre, True, 46, larg, 30)
    y = 38
    for l in _lignes(d, titre, f, larg)[:2]:
        d.text((marge, y), l, font=f, fill=ENCRE)
        y += int(f.size * 1.18)
    y += 14
    f2 = _ajuste(d, racine, ligne_ecart, False, 30, larg, 20)
    d.text((marge, y), ligne_ecart, font=f2, fill=ENCRE)
    y += 54
    f3 = _ajuste(d, racine, ligne_n, False, 22, larg, 16)
    d.text((marge, y), ligne_n, font=f3, fill=GRIS)
    y += 42
    if phrase:
        d.text((marge, y), phrase, font=_ajuste(d, racine, phrase, False, 22, larg, 15), fill=ENCRE)
        y += 42
    leg = axe or 'Point = écart moyen · trait = intervalle à 95 % (bootstrap par match) · bande grise = ±1 point'
    d.text((marge, y), leg, font=_ajuste(d, racine, leg, False, 18, larg, 14), fill=GRIS2)
    # Échelle : ±1,5 point au moins, élargie par pas de 0,5 si un intervalle dépasse.
    ext = 1.5
    for _, _, m, ic, _ in rangees:
        for v in ([m] + list(ic or [])):
            if v is not None:
                ext = max(ext, math.ceil(abs(v) * 2 + 0.2) / 2.0)
    x0, x1 = 220, 1000
    zero = (x0 + x1) / 2.0
    ech = (x1 - x0) / (2 * ext)
    X = lambda v: zero + v * ech  # noqa: E731
    haut, bas = max(300, y + 60), 840
    d.rectangle([X(-1), haut, X(1), bas], fill=CADRE)
    d.line([zero, haut, zero, bas], fill=GRIS, width=2)
    n = max(len(rangees), 1)
    pas_y = (bas - haut) / n
    flab = _police(racine, False, 22)
    for i, (lab, sous, m, ic, gras) in enumerate(rangees):
        yc = haut + pas_y * (i + 0.5)
        for j, t in enumerate((lab, sous)):
            if t:
                w = d.textlength(t, font=flab)
                d.text((210 - w, yc - 26 + j * 25), t, font=flab, fill=ENCRE)
        if ic and ic[0] is not None and ic[1] is not None:
            d.line([X(ic[0]), yc, X(ic[1]), yc], fill=BLEU, width=4)
        if m is not None:
            r = 11 if gras else 8
            d.ellipse([X(m) - r, yc - r, X(m) + r, yc + r], fill=BLEU, outline=(10, 30, 60), width=2)
    fax = _police(racine, False, 20)
    v = -ext
    while v <= ext + 1e-9:
        t = '0' if abs(v) < 1e-9 else fr_nb(v, 1 if abs(v * 2) % 2 else 0, True).replace(',0', '')
        w = d.textlength(t, font=fax)
        d.text((X(v) - w / 2, bas + 10), t, font=fax, fill=GRIS)
        v += 0.5
    lx = f"Écart sur le % du favori : {S['b_long']} − {S['a']}, en points de %"
    fx = _ajuste(d, racine, lx, False, 20, larg, 14)
    d.text(((W - d.textlength(lx, font=fx)) / 2, bas + 40), lx, font=fx, fill=GRIS)
    fa = _ajuste(d, racine, ligne_avance, False, 21, larg, 14)
    d.text((marge, bas + 85), ligne_avance, font=fa, fill=ENCRE)
    pied = S['pied'].format(date=date_etude)
    fp = _ajuste(d, racine, pied, False, 17, larg, 12)
    d.text((marge, bas + 128), pied, font=fp, fill=GRIS2)
    d.text((marge, bas + 162), 'GAMESETALGO.COM', font=_police(racine, True, 24), fill=BLEU)
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    im.save(chemin, 'PNG', optimize=True)
    return chemin


def _rangee(lab, s, gras=False):
    return (lab, f"{fr_ent(s['n_matchs'])} matchs", s['fav']['moyen'], s['fav']['ic_bootstrap_match'], gras)


def images(rap, sortie, racine):
    """Image principale (+ image par circuit si au moins 2 circuits ont ≥ N_MIN matchs). Chemins produits.
    1100 : noms de fichiers et textes d'après le sujet du rapport ; comparaison Polymarket ↔ Kalshi : image principale
    seulement (polymarket_kalshi_tennis.png)."""
    S = sujet_de(rap)
    if not disponible():
        print('::warning::Pillow absent : aucune image produite (résumé texte seul)')
        return []
    g = rap['global']
    if not g.get('n_matchs'):
        return []
    f = g['fav']
    ib = f['ic_bootstrap_match'] or [None, None]
    ligne_ecart = (f"Écart moyen côté favori : {fr_nb(f['moyen'], 2, True)} point de %  (intervalle à 95 % : "
                   f"{fr_nb(ib[0], 2, True)} à {fr_nb(ib[1], 2, True)})")
    ligne_n = (f"{fr_ent(g['n_matchs'])} matchs · {fr_ent(g['n_instants'])} instants comparés "
               f"(grille de {fr_nb(rap['parametres']['grille_min'], 0)} min) · par tranche de % du favori")
    rangees = [_rangee(k, s) for k, s in rap['par_tranche'].items() if s['n_matchs'] >= N_MIN_TRANCHE]
    rangees.append(_rangee('Tous', g, True))
    out = [image(os.path.join(sortie, f"{S['fichier']}_tennis.png"), racine, rap['verdict']['titre'], ligne_ecart,
                 ligne_n, rangees, rap['phrase_avance'], rap['date_etude'], phrase=rap['verdict']['phrase'], sujet=S)]
    if S['reference'] != 'pinnacle':
        return out
    circ = [(c, rap['par_circuit'][c]) for c in CIRCUITS_IMAGE
            if rap['par_circuit'].get(c, {}).get('n_matchs', 0) >= N_MIN]
    if len(circ) >= 2:
        verdicts = {c: verdict(s)['code'] for c, s in circ}
        memes = [c for c, v in verdicts.items() if v == 'meme_prix']
        if len(memes) == len(circ):
            titre = f"Tennis : {S['a']} et {S['b']} au même prix sur chaque circuit"
        elif memes:
            titre = f"Tennis : même prix sur {' et '.join(memes)}, pas partout"
        else:
            titre = f"Tennis : {S['a']} et {S['b']}, circuit par circuit"
        libelles = (('meme_prix', 'Même prix'), ('sans_biais', 'Sans écart systématique'), ('ecart', 'Écart notable'),
                    ('incertain', 'Encore incertain'))
        phrase = ' · '.join(f"{lab} : {', '.join(c for c in verdicts if verdicts[c] == code)}"
                            for code, lab in libelles if code in verdicts.values())
        rc = [_rangee(c, s) for c, s in circ] + [_rangee('Tous', g, True)]
        ln = (f"{fr_ent(g['n_matchs'])} matchs · {fr_ent(g['n_instants'])} instants comparés "
              f"(grille de {fr_nb(rap['parametres']['grille_min'], 0)} min) · par circuit")
        out.append(image(os.path.join(sortie, f"{S['fichier']}_circuits.png"), racine, titre, ligne_ecart, ln, rc,
                         rap['phrase_avance'], rap['date_etude'], phrase=phrase, sujet=S))
    return out


# ════════════════════════════════════════════════════════════════════════════════════════════════ rapatriement
def rapatrier(racine, sources=('kalshi',)):
    """Tout l'historique nécessaire, en LECTURE SEULE (rien n'est réécrit au coffre) :
      1. relevés Kalshi du coffre (famille kx, toutes dates : fenêtre 0) ;
      2. repli : une partition kx indexée dans parts/ARCHIVE_INDEX.json (Release ticks-AAAA-MM) et toujours absente ;
      3. courbes du book sharp (parts/hist/hist_book_*, coffre privé depuis 1058).
    1100 (20/12/2026, Lucas : « La même étude avec Polymarket ») : `sources` dit quelles familles de relevés rapatrier
    (kalshi → kx, polymarket → pm, manifeste parts/ticks/_manifest_pm.json, depuis le 19/08/2026 ; même repli sur les
    Releases ticks-AAAA-MM).
    Journal : des nombres seulement."""
    parts = os.path.join(racine, 'parts')
    os.makedirs(parts, exist_ok=True)
    fams = tuple(f for s, f in (('kalshi', 'kx'), ('polymarket', 'pm')) if s in sources)
    out = {'kx_coffre': 0, 'kx_releases': 0, 'courbes': 0, 'pm_coffre': 0, 'pm_releases': 0}
    try:
        import r2_io
        c = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        c = None
    if c is None:
        print('::warning::coffre R2 absent : étude sur les seules copies locales (historique partiel)')
    else:
        for fam in fams:
            try:
                rep = r2_io.sync_from_r2((fam,), parts_dir=parts, days=0, only_missing=True, r2=c)
                out[f'{fam}_coffre'] = sum(1 for v in rep.values() if v == 'telecharge')
                err = sum(1 for v in rep.values() if v == 'erreur')
                if err:
                    print(f'::warning::{err} partition(s) de relevés ({fam}) non rapatriée(s) du coffre')
            except Exception as e:  # noqa: BLE001
                print(f'::warning::relevés du coffre ({fam}) non rapatriés ({type(e).__name__})')
    try:
        idx = json.load(open(os.path.join(parts, 'ARCHIVE_INDEX.json'), encoding='utf-8')).get('archives') or []
    except (OSError, ValueError):
        idx = []
    for a in idx:
        nom, rel = str(a.get('fichier') or ''), str(a.get('release') or '')
        fam = nom[:2]
        if fam not in fams or not nom.startswith(f'{fam}_ticks_') or not rel.startswith('ticks-'):
            continue
        p = os.path.join(parts, nom)
        if os.path.exists(p) or os.path.exists(p[:-3] if p.endswith('.gz') else p + '.gz'):
            continue
        r = subprocess.run(['gh', 'release', 'download', rel, '-p', nom, '-D', parts], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(p):
            out[f'{fam}_releases'] += 1
    if c is not None:
        try:
            rep = r2_io.materialize_hist('book', force=True, parts_dir=parts)
            out['courbes'] = sum(1 for v in rep.values() if v in ('telecharge', 'rafraichi'))
        except Exception as e:  # noqa: BLE001
            print(f'::warning::courbes du coffre non rapatriées ({type(e).__name__})')
        out['live'] = out['live_ancien'] = 0
        try:                                     # courbes live depuis le 15/10 (famille « live », toutes dates)
            rep = r2_io.sync_from_r2(('live',), parts_dir=parts, days=0, only_missing=True, r2=c,
                                     match=lambda n: n.startswith('live_match_'))
            out['live'] = sum(1 for v in rep.values() if v == 'telecharge')
        except Exception as e:  # noqa: BLE001
            print(f'::warning::courbes live du coffre non rapatriées ({type(e).__name__})')
        try:                                     # copies d'avant le 15/10 (courbes_r2.py : clé parts/<nom>)
            anc = os.path.join(parts, 'live_ancien')
            os.makedirs(anc, exist_ok=True)
            for cle, _taille in c.list('parts/live_match_'):
                nom = cle[len('parts/'):]
                if '/' in nom or not re.match(r'^live_match_\d{4}-\d{2}-\d{2}\.jsonl(\.gz)?$', nom):
                    continue
                if os.path.exists(os.path.join(anc, nom)):
                    continue
                if r2_io.get_object_to(cle, os.path.join(anc, nom)):
                    out['live_ancien'] += 1
        except Exception as e:  # noqa: BLE001
            print(f'::warning::anciennes courbes live non rapatriées ({type(e).__name__})')
    if 'pm' in fams:
        print(f"rapatriement polymarket : {out['pm_coffre']} + {out['pm_releases']} partition(s) de relevés")
    print(f"rapatriement : {out['kx_coffre']} + {out['kx_releases']} partition(s) de relevés, "
          f"{out['courbes']} partition(s) d'historique, {out.get('live', 0)} + {out.get('live_ancien', 0)} "
          f"partition(s) live")
    return out


def vers_coffre(chemins):
    """Rapport et images au coffre R2 PRIVÉ (jamais dans le dépôt public : ils contiennent des prix du book)."""
    try:
        import r2_io
        c = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        c = None
    if c is None:
        print('coffre R2 absent : rapport non envoyé (rien de publié non plus).')
        return 0
    n = 0
    for p in chemins:
        nom = os.path.basename(p)
        cle = {'kalshi_pinnacle_complete.json': CLE_COFFRE, 'polymarket_pinnacle_complete.json': CLE_COFFRE_POLY,
               'polymarket_kalshi_complete.json': CLE_COFFRE_POLY_KALSHI}.get(nom, f'prive/etudes/{nom}')
        typ = 'application/json' if nom.endswith('.json') else ('image/png' if nom.endswith('.png') else 'text/plain')
        try:
            with open(p, 'rb') as f:
                c.put(cle, f.read(), content_type=typ)
            n += 1
        except Exception:  # noqa: BLE001 — jamais bloquant
            print('::warning::un fichier de l\'étude n\'a pas pu être envoyé au coffre')
    print(f'{n} fichier(s) au coffre privé (prive/etudes/)')
    return n


# ════════════════════════════════════════════════════════════════════════════════════════════════ étude
def etudier(fichiers_kalshi, lignes, date_etude, n_boot=None, n_permut=None, n_permut_fin=None, numpy=True,
            source='kalshi'):
    """Toute l'étude en mémoire bornée ; renvoie le rapport (dict). 1100 : `source` = kalshi (défaut) ou polymarket."""
    return etudier_sources({source: fichiers_kalshi}, lignes, date_etude, n_boot, n_permut, n_permut_fin, numpy)[source]


def etudier_sources(fichiers_par_source, lignes, date_etude, n_boot=None, n_permut=None, n_permut_fin=None,
                    numpy=True, croiser=True):
    """1100 (20/12/2026, Lucas : « La même étude avec Polymarket, lancée en même temps ») : une ou deux sources.
    Les courbes ne sont lues qu'UNE fois (filtre sur les uid de toutes les sources demandées). Renvoie
    {'kalshi': rapport, 'polymarket': rapport, 'polymarket_kalshi': rapport de la comparaison directe} — la comparaison
    seulement si les deux sources sont demandées, ont des partitions et `croiser`."""
    sources = [s for s in SOURCES if s in fichiers_par_source]
    progres(1, 'courbes du book sharp')
    kuids = set()
    for s in sources:
        u = uids_kalshi(fichiers_par_source[s])
        print(f'  {len(u)} uid(s) dans les relevés {sujet_de(s)["a"]}')
        kuids |= u
    pin, st_pin, tous_book = charger_pinnacle(lignes, garder=garde_pour(kuids))
    print(f"  {st_pin['matchs_avec_courbe']} match(s) avec courbe ({st_pin['enregistrements']} enregistrements, "
          f"{st_pin['matchs_fusionnes']} fusionnés)")
    raps, series, ecarts, bloc = {}, {}, {}, 2
    for s in sources:
        rap, ser, ecm, bloc = _etude_source(s, fichiers_par_source[s], pin, st_pin, tous_book, date_etude, n_boot,
                                            n_permut, n_permut_fin, numpy, bloc)
        raps[s], series[s], ecarts[s] = rap, ser, ecm
    if croiser and len(sources) == 2 and all(fichiers_par_source[s] for s in sources):
        raps['polymarket_kalshi'] = etude_croisee(series['polymarket'], series['kalshi'], pin, date_etude,
                                                  ecarts['polymarket'], n_boot, n_permut, n_permut_fin, numpy, bloc)
    return raps


def _avance(matchs_ll, series, ref, ecart_median, n_permut, n_permut_fin, numpy, bloc, nom):
    """Avance sur la grille principale, puis grille de 1 min si la résolution le permet (comme le 1099)."""
    progres(bloc, f'avance {nom} (grille principale)')
    n_perm = N_PERMUT if n_permut is None else n_permut
    if numpy and _np is None and n_permut is None:
        n_perm = min(n_perm, 50)                 # Python pur : moins d'appariements factices (seuil moins fin, dit)
    ll = {'grille_principale': lead_lag(matchs_ll, PAS_MIN, n_perm, numpy=numpy)}
    res = resolution(series, ref, ecart_median)
    if numpy and _np is None:
        # sans numpy, la boucle en Python pur sur la grille de 1 min et ses appariements factices prendrait des heures
        ll['grille_1_min'] = {'raison': 'numpy absent : grille de 1 min non calculée'}
    elif res['grille_1_min_possible'] and PAS_MIN > 1:
        progres(bloc + 1, f'avance {nom} (grille de 1 min)')
        ll['grille_1_min'] = lead_lag(matchs_ll, 1.0, N_PERMUT_FIN if n_permut_fin is None else n_permut_fin,
                                      numpy=numpy)
    else:
        ll['grille_1_min'] = {'raison': (f"résolution insuffisante (écart médian courbe "
                                         f"{res['ecart_median_courbe_min']} min, {str(nom).split()[0].capitalize()} "
                                         f"{res['ecart_median_kalshi_min']} min ; seuil {RESOLUTION_MAX_MIN} min)")}
    return ll, res


def _parametres(n_boot, devigage='Shin (polymarket_common.shin_ph)'):
    return {'grille_min': PAS_MIN, 'fourchette_max_pts': round(pc.MAX_SPREAD * 100, 2),
            'seuil_meme_prix_pts': SEUIL_MEME_PRIX, 'seuil_ecart_absolu_pts': SEUIL_ABS,
            'n_min_matchs': N_MIN, 'n_bootstrap': n_boot or N_BOOT, 'max_lag_min': MAX_LAG_MIN,
            'fraicheur_direct_min': FRAICHEUR_DIRECT_MIN, 'direct_max_h': DIRECT_MAX_H,
            'leadlag_max_h': LEADLAG_MAX_H, 'devigage': devigage, 'book': pc.SHARP}


REGLE_TITRE = ("« même prix » seulement si |écart moyen| < 0,5 pt et IC95 bootstrap par match dans "
               "]−0,5 ; +0,5[ pour l'écart côté favori ET côté home, et écart absolu moyen < 1 pt ; "
               "sinon « aucun écart systématique », « pas le même prix » ou « encore incertain » "
               "(en-tête du script) ; moins de 30 matchs : « pas assez de matchs ».")


def _tableaux(cumul, n_boot):
    return {'par_tranche': tableau(cumul, 'tranche', [t[2] for t in TRANCHES], 1, n_boot),
            'par_circuit': tableau(cumul, 'circuit', list(CIRCUITS), 1, n_boot),
            'par_phase': tableau(cumul, 'phase', ['avant', 'direct'], 1, n_boot),
            'par_horizon': tableau(cumul, 'horizon', [h[2] for h in HORIZONS], 1, n_boot),
            'par_mois': tableau(cumul, 'mois', None, 1, n_boot)}


def _etude_source(source, fichiers, pin, st_pin, tous_book, date_etude, n_boot, n_permut, n_permut_fin, numpy, bloc):
    """Étude d'UNE source contre les courbes (méthode et rapport du 1099). Renvoie (rapport, séries, écart médian
    entre relevés, prochain numéro de bloc)."""
    S = sujet_de(source)
    progres(bloc, f'relevés {S["a"]}')
    app = Apparieur(pin)
    series, inf = charger_releves(fichiers, app, source=source)
    print(f"  {inf['ticks_lus']} relevés lus · {inf['matchs_kalshi']} matchs {S['a']} · {inf['apparies']} appariés")
    progres(bloc + 1, f'comparaison {S["a"]} sur la grille')
    cumul, matchs_ll, cpt = comparer(series, pin)
    progres(bloc + 2, f'statistiques {S["a"]} (bootstrap par match)')
    glob_ = stats_groupe(cumul, 'global', n_boot)
    jours_k = sorted({jour_de(v['t'][0]) for v in series.values()})
    deb_k = min(jours_k) if jours_k else None
    fin_k = max(jours_k) if jours_k else None
    dans_periode = sum(1 for ct in tous_book.values() if deb_k and deb_k <= jour_de(ct) <= (fin_k or deb_k))
    apparies_par_circuit = collections.Counter(v['circuit'] or 'inconnu' for v in series.values())
    rap = {
        'etude': S['etude'], 'source': S['source'], 'reference': S['reference'],
        'paquet': 1099 if source == 'kalshi' else 1100, 'date_etude': date_etude,
        'genere_le': dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds'),
        'parametres': _parametres(n_boot),
        'regle_titre': REGLE_TITRE,
        'donnees': {'partitions_kalshi': inf['partitions'], 'ticks_lus': inf['ticks_lus'],
                    'ticks_valides': inf['ticks_valides'], 'premier_jour_kalshi': deb_k, 'dernier_jour_kalshi': fin_k,
                    'courbes': st_pin, 'courbes_dans_la_periode_kalshi': dans_periode},
        'appariement': {'matchs_kalshi': inf['matchs_kalshi'], 'apparies': inf['apparies'],
                        'taux': round(inf['apparies'] / inf['matchs_kalshi'], 4) if inf['matchs_kalshi'] else 0.0,
                        'modes': inf['modes'], 'ambigus': inf['ambigus'],
                        'matchs_kalshi_par_circuit': inf['matchs_kalshi_par_circuit'],
                        'apparies_par_circuit': dict(apparies_par_circuit),
                        'comparables_avant': glob_.get('n_matchs', 0),
                        'comparables_direct': len(cumul.g.get('phase:direct') or {}),
                        'apparies_sans_instant_avant': cpt['apparies_sans_instant'],
                        'part_des_courbes_couvertes_par_kalshi': round(inf['apparies'] / dans_periode, 4)
                        if dans_periode else None},
        'global': glob_,
    }
    rap.update(_tableaux(cumul, n_boot))
    rap['verdict'] = verdict(glob_ if glob_.get('n_matchs') else {'n_matchs': 0}, sujet=S)
    rap['verdicts_par_circuit'] = {c: verdict(s)['code'] for c, s in rap['par_circuit'].items()}
    ll, res = _avance(matchs_ll, series, pin, inf['ecart_median_releves_min'], n_permut, n_permut_fin, numpy,
                      bloc + 3, S['a'])
    rap['resolution'] = res
    rap['lead_lag'] = ll
    rap['phrase_avance'] = phrase_avance(ll['grille_principale'], S)
    return rap, series, inf['ecart_median_releves_min'], bloc + 5


def etude_croisee(series_pm, series_kx, pin, date_etude, ecart_pm=None, n_boot=None, n_permut=None, n_permut_fin=None,
                  numpy=True, bloc=12):
    """1100 (20/12/2026, Lucas : « et si possible aussi Polymarket contre Kalshi ») : comparaison DIRECTE.
    Mêmes matchs = séries des deux plateformes appariées à la MÊME courbe du book sharp (déjà orientées sur le home de
    la courbe) ; heure de début = celle de la courbe. Référence = Kalshi : écart = Kalshi − Polymarket ; avance :
    décalage < 0 → Polymarket bouge avant Kalshi. Même grille, mêmes statistiques, même règle du titre."""
    S = SUJETS['polymarket_kalshi']
    progres(bloc, 'comparaison directe Polymarket ↔ Kalshi')
    kx_par_courbe = {s['pin']: s for s in series_kx.values()}
    ref, series = {}, {}
    for uid, s in series_pm.items():
        k = kx_par_courbe.get(s['pin'])
        if k is None or s['pin'] not in pin:
            continue
        e = pin[s['pin']]
        ref[s['pin']] = {'ct': e['ct'], 't': k['t'], 'p': k['p'], 'tournoi': e.get('tournoi')}
        series[uid] = dict(s, circuit=k.get('circuit') or s.get('circuit'))
    cumul, matchs_ll, cpt = comparer(series, ref)
    glob_ = stats_groupe(cumul, 'global', n_boot)
    rap = {
        'etude': S['etude'], 'source': S['source'], 'reference': S['reference'], 'paquet': 1100,
        'date_etude': date_etude,
        'genere_le': dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds'),
        'parametres': _parametres(n_boot, devigage='aucun : milieu de fourchette des deux plateformes'),
        'regle_titre': REGLE_TITRE,
        'ecart': 'Kalshi − Polymarket, en points de % (favori : moyenne des deux plateformes)',
        'donnees': {'polymarket_apparies': len(series_pm), 'kalshi_apparies': len(series_kx),
                    'premier_jour': min((jour_de(ref[s['pin']]['ct']) for s in series.values()), default=None),
                    'dernier_jour': max((jour_de(ref[s['pin']]['ct']) for s in series.values()), default=None)},
        'appariement': {'communs': len(series), 'polymarket_apparies': len(series_pm),
                        'kalshi_apparies': len(series_kx),
                        'part_des_polymarket': round(len(series) / len(series_pm), 4) if series_pm else None,
                        'part_des_kalshi': round(len(series) / len(series_kx), 4) if series_kx else None,
                        'apparies_par_circuit': dict(collections.Counter(v['circuit'] or 'inconnu'
                                                                         for v in series.values())),
                        'comparables_avant': glob_.get('n_matchs', 0),
                        'comparables_direct': len(cumul.g.get('phase:direct') or {}),
                        'apparies_sans_instant_avant': cpt['apparies_sans_instant'],
                        'note': 'un match sans courbe du book sharp n\'entre pas dans la comparaison'},
        'global': glob_,
    }
    rap.update(_tableaux(cumul, n_boot))
    rap['verdict'] = verdict(glob_ if glob_.get('n_matchs') else {'n_matchs': 0}, sujet=S)
    rap['verdicts_par_circuit'] = {c: verdict(s)['code'] for c, s in rap['par_circuit'].items()}
    ll, res = _avance(matchs_ll, series, ref, ecart_pm, n_permut, n_permut_fin, numpy, bloc + 1, 'Polymarket ↔ Kalshi')
    rap['resolution'] = res
    rap['lead_lag'] = ll
    rap['phrase_avance'] = phrase_avance(ll['grille_principale'], S)
    return rap


def ecrire(rap, sortie, racine, avec_images=True):
    """Rapport JSON, résumé, légende et images. 1100 : noms de fichiers d'après le sujet (Kalshi : noms du 1099).
    1103 : avec_images=False pour une édition précédente gardée (source arrêtée) : ni image ni envoi détaillé."""
    S = sujet_de(rap)
    os.makedirs(sortie, exist_ok=True)
    pj = os.path.join(sortie, f"{S['etude']}.json")
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, indent=1)
    txt = resume_texte(rap)
    pr = os.path.join(sortie, S['resume'])
    with open(pr, 'w', encoding='utf-8') as f:
        f.write(txt + '\n')
    g = rap['global']
    leg = rap['verdict']['titre']
    if g.get('n_matchs'):
        leg += (f" — {fr_ent(g['n_matchs'])} matchs, écart moyen {fr_nb(g['fav']['moyen'], 2, True)} pt "
                f"(étude complète du {rap['date_etude']})")
    pl = os.path.join(sortie, S['legende'])
    with open(pl, 'w', encoding='utf-8') as f:
        f.write(leg[:1000] + '\n')
    imgs = images(rap, sortie, racine) if avec_images else []
    return [pj, pr, pl] + imgs


# ════════════════════════════════════════════════════════════════════════════════════════════════ 1103 : édition auto
ARRET_JOURS = 7
CLES_COFFRE_RAPPORT = {'kalshi': CLE_COFFRE, 'polymarket': CLE_COFFRE_POLY, 'polymarket_kalshi': CLE_COFFRE_POLY_KALSHI}
NOMS_SOURCE = {'kalshi': 'Kalshi', 'polymarket': 'Polymarket'}


def _jour(x):
    try:
        return dt.date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError):
        return None


def jour_edition(date_etude):
    """« 21/12/2026 » → date (la date de l'édition) ; None si illisible."""
    try:
        return dt.datetime.strptime(str(date_etude)[:10], '%d/%m/%Y').date()
    except (TypeError, ValueError):
        return None


def dernier_jour_source(rap):
    """Le dernier jour de relevés d'un rapport de source (AAAA-MM-JJ) ou None."""
    return ((rap or {}).get('donnees') or {}).get('dernier_jour_kalshi')


def lire_precedents(cles, client=None):
    """{clé: édition précédente au coffre (dict) ou None}. Lecture seule ; coffre absent → rien."""
    out = {k: None for k in cles}
    c = client
    if c is None:
        try:
            import r2_io
            c = r2_io.client(quiet=True)
        except Exception:  # noqa: BLE001
            c = None
    if c is None:
        return out
    for k in cles:
        try:
            b = c.get(CLES_COFFRE_RAPPORT[k])
            d = json.loads(b) if b else None
            out[k] = d if isinstance(d, dict) else None
        except Exception:  # noqa: BLE001 — une édition illisible n'est pas gardée
            out[k] = None
    return out


def edition_auto(raps, precedents, jour):
    """1103 : la règle du garde-fou (docstring). → (rapports à publier, état par clé, changement).
    état[clé] = {'arretee', 'dernier_jour', 'garde_precedente', 'change', 'sources_arretees'}."""
    precedents = precedents or {}
    arret_src = {}
    for src in SOURCES:
        if src not in raps:
            continue
        dj = _jour(dernier_jour_source(raps[src])) or _jour(dernier_jour_source(precedents.get(src)))
        # aucune donnée, ni neuve ni précédente : pas « arrêtée » (la section reste « bientôt » sur la page)
        arret_src[src] = {'arretee': dj is not None and jour is not None and (jour - dj).days >= ARRET_JOURS,
                          'dernier_jour': dj.isoformat() if dj else None}
    final, etat, change = {}, {}, False
    for cle, neuf in raps.items():
        srcs = list(SOURCES) if cle == 'polymarket_kalshi' else [cle]
        arretees = [s_ for s_ in srcs if (arret_src.get(s_) or {}).get('arretee')]
        prec = precedents.get(cle)
        e = {'arretee': bool(arretees), 'sources_arretees': arretees, 'garde_precedente': False, 'change': False,
             'dernier_jour': None, 'jours_arret': {s_: arret_src[s_]['dernier_jour'] for s_ in arretees}}
        if arretees:
            jours = [arret_src[s_]['dernier_jour'] for s_ in arretees if arret_src[s_]['dernier_jour']]
            e['dernier_jour'] = min(jours) if jours else None
            base = prec if isinstance(prec, dict) and prec.get('global') is not None else neuf
            e['garde_precedente'] = base is prec
            r = dict(base)
            r['arret_collecte'] = {'dernier_jour': e['dernier_jour'], 'constate_le': jour.isoformat() if jour else None}
            final[cle] = r
        else:
            r = dict(neuf)
            r.pop('arret_collecte', None)
            final[cle] = r
            v, vp = r.get('verdict') or {}, ((prec or {}).get('verdict') or {})
            if prec is None:
                e['change'] = bool((r.get('global') or {}).get('n_matchs'))
            else:
                e['change'] = v.get('code') != vp.get('code') or v.get('titre') != vp.get('titre')
        change = change or e['change']
        etat[cle] = e
    return final, etat, change


def resume_court(final, etat, change, date_etude, auto=False):
    """1103 : le court résumé du Telegram privé (une ligne par comparaison, le garde-fou, ce qui est envoyé)."""
    L = [f"🔁 Étude complète Kalshi / Polymarket — {'édition automatique' if auto else 'édition'} du {date_etude}"]
    for cle in ('kalshi', 'polymarket', 'polymarket_kalshi'):
        if cle not in final:
            continue
        r, S = final[cle], SUJETS[cle]
        g = r.get('global') or {}
        chiffres = (f" ({fr_ent(g['n_matchs'])} matchs, écart moyen {fr_nb((g.get('fav') or {}).get('moyen'), 2, True)} pt)"
                    if g.get('n_matchs') else '')
        garde = ' — édition précédente gardée' if etat[cle]['garde_precedente'] else ''
        L.append(f"• {S['a']} ↔ {S['b']} : {(r.get('verdict') or {}).get('titre', '—')}{chiffres}{garde}")
    vus = set()
    for cle, e in etat.items():
        for s_ in e['sources_arretees']:
            if s_ in vus:
                continue
            vus.add(s_)
            d = _jour(e['jours_arret'].get(s_))
            quand = d.strftime('%d/%m/%Y') if d else '—'
            L.append(f"⚠️ collecte {NOMS_SOURCE[s_]} sans données nouvelles depuis le {quand} : l'édition précédente est "
                     f"gardée, la page payante affiche « Données arrêtées au {quand} ».")
    if auto:
        L.append('Verdict ou titre changé : tout est envoyé (images et résumés).' if change
                 else "Verdicts et titres inchangés depuis l'édition précédente : rien d'autre n'est envoyé "
                      "(rapport complet au coffre et sur /etudes/kalshi).")
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Étude complète Kalshi / Polymarket / book sharp (privée)')
    ap.add_argument('--racine', default='.')
    ap.add_argument('--sortie', default=SORTIE)
    ap.add_argument('--rapatrier', action='store_true')
    ap.add_argument('--coffre', action='store_true')
    ap.add_argument('--date', default=None, help='JJ/MM/AAAA (défaut : aujourd\'hui, heure de Paris)')
    # 1100 (20/12/2026, Lucas : « La même étude avec Polymarket ») : kalshi par défaut = l'étude 1099 inchangée
    ap.add_argument('--source', default='kalshi', choices=('kalshi', 'polymarket', 'les_deux'))
    # 1103 (21/12/2026, Lucas : « automatiquement mais ça peut s'arrêter du jour au lendemain ») : lancement du worker
    ap.add_argument('--auto', action='store_true')
    a = ap.parse_args(argv)
    racine = os.path.abspath(a.racine)
    sortie = os.path.abspath(a.sortie)
    sources = SOURCES if a.source == 'les_deux' else (a.source,)
    os.chdir(racine)                             # les lecteurs centraux (oddspapi_v5) lisent parts/ en relatif
    if a.rapatrier:
        rapatrier(racine, sources)
    import oddspapi_v5 as ov
    motifs = {'kalshi': pc.KX_GLOB, 'polymarket': pc.PM_GLOB}
    fichiers = {s: ov.load_partitions(motifs[s]) for s in sources}
    if a.date:
        date_etude = a.date
    else:
        try:
            from zoneinfo import ZoneInfo
            date_etude = date_fr(dt.datetime.now(ZoneInfo('Europe/Paris')))
        except Exception:  # noqa: BLE001
            date_etude = date_fr(dt.datetime.now(dt.timezone.utc))
    raps = etudier_sources(fichiers, lignes_courbes(racine), date_etude)
    # 1103 : garde-fou des sources arrêtées (édition précédente gardée) et changement de verdict ou de titre
    precedents = lire_precedents(list(raps)) if a.coffre else {}
    final, etat, change = edition_auto(raps, precedents, jour_edition(date_etude))
    os.makedirs(sortie, exist_ok=True)
    with open(os.path.join(sortie, 'resume_court.txt'), 'w', encoding='utf-8') as f:
        f.write(resume_court(final, etat, change, date_etude, a.auto) + '\n')
    with open(os.path.join(sortie, 'envoi.txt'), 'w', encoding='utf-8') as f:
        f.write(('tout' if change or not a.auto else 'court') + '\n')
    print(f"édition : {sum(1 for e in etat.values() if e['arretee'])} comparaison(s) arrêtée(s), "
          f"{sum(1 for e in etat.values() if e['garde_precedente'])} édition(s) précédente(s) gardée(s), "
          f"changement {'oui' if change else 'non'}")
    raps = final
    tous = []
    for cle, rap in raps.items():
        chemins = ecrire(rap, sortie, racine, avec_images=not etat[cle]['garde_precedente'])
        tous += chemins
        print(resume_texte(rap))
        g = rap['global']
        # Ligne de bilan en NOMBRES seulement (la seule utile si le journal était affiché tel quel)
        print(f"bilan : {inf_n(rap)} · {g.get('n_matchs', 0)} matchs comparés · {g.get('n_instants', 0)} instants · "
              f"{len(chemins)} fichier(s) écrits")
    if a.coffre:
        vers_coffre([p for p in tous if not os.path.basename(p).startswith('legende')]
                    + [os.path.join(sortie, 'resume_court.txt')])           # 1103 : le court résumé, au coffre privé aussi
    return 0


def inf_n(rap):
    if 'communs' in rap['appariement']:          # 1100 : comparaison directe
        return f"{rap['appariement']['communs']} matchs communs"
    return f"{rap['donnees']['partitions_kalshi']} partitions · {rap['appariement']['matchs_kalshi']} matchs relevés"


if __name__ == '__main__':
    sys.exit(main())
