#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
plus_surs.py — « LES PLUS SÛRS DU JOUR » : tennis, basket, foot (14/12/2026, paquet 999).

LA DEMANDE (Lucas, 14/12/2026)
  « On ne peut pas battre les books, mais on peut identifier les paris les plus fiables : meilleur taux de réussite par
  rapport au % de chance. » puis « Je suis sûr qu'on peut exploiter nos données de bien meilleure façon. On ne peut pas
  battre les books sur tout, mais on peut repérer les meilleures choses. Et c'est ce cas-là que je veux mettre en avant
  sur le site. »
  Ce qui tient, mesuré et public, c'est la CALIBRATION de l'algo : quand il annonce X %, ça arrive à peu près X fois sur
  100. Ce module ne cherche donc ni un prix ni un avantage : il repère, parmi les pronostics publiés du jour, ceux dont
  le TYPE s'est le plus souvent réalisé dans le passé, et il le montre avec ses chiffres. Une information, pas un conseil.

RÈGLE ÉCRITE AVANT LE CODE (14/12/2026 — elle ne change plus ; son empreinte est gardée dans chaque pronostic figé)
  1. CANDIDATS : chaque pronostic publié d'un match pas encore commencé qui débute dans les 36 heures.
       tennis (ATP, WTA, Challenger ; JAMAIS d'ITF) : vainqueur ; nombre de jeux (plus / moins de X,5) ; écart de jeux du
         favori ; tie-break ; set décisif ; premier set ; aces du match (plus / moins de X,5) ;
       foot (chaque championnat et chaque Coupe d'Europe publiés) : victoire / nul et chaque autre pronostic publié du
         match (buts, les deux équipes marquent, double chance, écart, mi-temps, corners, cartons) ;
       basket (EuroLeague, EuroCup, NBA) : vainqueur.
     L'ISSUE ANNONCÉE est celle que l'algo donne à plus de 50 % (au foot, pour victoire / nul : la plus probable des
     trois). Hors victoire / nul, un pronostic à 50 % tout rond n'a pas d'issue annoncée : pas candidat.
  2. CAS COMPARABLES : seulement des pronostics FIGÉS AVANT LE MATCH puis jugés sur le résultat réel —
       tennis : le % affiché avant le match (Tennis_Edge_Lab/live/pronostics_resultats.json), le journal figé des
         lignes (simulateur/journal_pronostics/lignes_algo_v1.jsonl) et les fiches figées (aces) ;
       foot : le suivi figé au coup d'envoi (coffre prive/foot/suivi.json ; coupes jugées à 90 minutes) ;
       basket : les suivis figés (coffre site/algo/basket_suivi.json et site/algo/nba_suivi.json).
     Aucun rejeu, aucune saison recalculée après coup : un sport lancé depuis peu a peu de cas, et c'est dit.
     Un cas est comparable s'il a le même sport, le même pronostic, la même issue annoncée et la même TRANCHE de % de
     5 points (50-55, 55-60, …). Un match ne compte qu'UNE fois par case (six lignes de jeux du même match ne font pas
     six cas indépendants). Trois niveaux, du plus précis au plus large, on prend le PREMIER qui a au moins 100 cas :
       a. même circuit / championnat / coupe ET même classe de fiabilité (quand la note existe : tennis « fragile » ou
          non ; foot note ≥ 70 ou < 70) ;
       b. même circuit / championnat / coupe ;
       c. tout le sport (tous circuits, tous championnats et coupes, toutes compétitions de basket).
     Aucun niveau à 100 cas : le pronostic est ÉCARTÉ.
  3. RÉUSSITE MESURÉE de la case : n, réalisés, % annoncé moyen, % réalisé.
     CALIBRATION SAINE exigée : % réalisé ≥ % annoncé moyen − 2 points. On met en avant ce que l'algo tient, pas ce
     qu'il rate.
  4. CLASSEMENT PRUDENT : la borne basse de l'intervalle de Wilson à 95 % du % réalisé (elle punit les petites cases).
     Un pronostic n'est « sûr » que si cette borne atteint 60 % ; en dessous, il n'est pas montré, même un jour creux.
  5. UN pronostic par match : celui dont la borne est la plus haute (à égalité : le plus de cas, puis l'ordre
     vainqueur, jeux, écart, set décisif, tie-break, premier set, aces, puis l'ordre des pronostics du foot).
  6. LISTE : 10 pronostics au plus à la fois, 6 au plus par sport tant qu'un autre sport a de quoi remplir (sinon les
     places restantes reviennent au sport qui en a). Un pronostic montré est FIGÉ et reste montré jusqu'au début de
     son match ; il n'est jamais remplacé par un autre pronostic du même match.
  7. FIGÉ avant le match dans le coffre privé (prive/surs/journal.json) : pronostic, % de l'algo, n, réalisés, %
     annoncé et réalisé de la case, borne basse, niveau, heure, empreinte de la règle. Jamais modifié, jamais retiré.
  8. JUGÉ après le match sur le résultat réel (abandon, match annulé ou statistique jamais connue 7 jours après :
     écarté, compté, dit). BILAN PUBLIC « Les plus sûrs tiennent-ils ? » : par sport et au total — n, % annoncé par
     l'algo, réussite promise (moyenne des bornes basses), % réalisé. RIEN n'est conclu avant 30 pronostics jugés.
     Si ça ne tient pas, ça se voit.
  9. ACCÈS (comme le reste du site) : accès Plus : la liste entière ; compte gratuit : un pronostic offert en entier (le
     premier à commencer — jamais choisi selon sa réussite) et le nombre et les sports des autres ; visiteur : le bilan
     et une invitation à créer un compte.
 10. PRIVÉ SEULEMENT (Telegram privé, journal du coffre ; jamais le site) : pour le vainqueur au tennis et au basket,
     quand on l'a, le MEILLEUR prix d'un book français agréé ANJ (relevés du radar 984, simulateur/radar_valeur.py),
     noté une seule fois, la première fois qu'on l'a, face au PRIX JUSTE : Pinnacle sans marge au même relevé (mêmes
     fraîcheurs, même retrait de la marge que le radar) ; sans Pinnacle, la cote juste de la réussite mesurée de la
     catégorie (1 / borne basse de Wilson). ÉCART = prix français × probabilité juste − 1.
     SECONDE LISTE PRIVÉE « fiable ET bien payé » (Lucas, 14/12/2026, 19 h 32 : « On pourrait regarder les meilleures
     cotes par rapport au top % de chaque catégorie ») : les plus sûrs dont l'écart est positif, classés par cet écart.
     Elle est suivie par la CLV seule (prix français noté × probabilité juste de clôture Pinnacle − 1) ; le résultat
     réel est affiché, jamais jugé ; rien n'est conclu avant 30 CLV. Les autres pronostics et le foot n'ont pas de
     prix relevé : c'est dit, rien n'est inventé. « Fiable » ne veut pas dire « pas cher ».

SUR LE SITE : jamais de prix de bookmaker, jamais de conseil, aucune mise, aucun gain. La seule cote permise est la cote
juste de l'algo (1 / son %).

Coffre R2 :
  prive/surs/journal.json            le journal figé (privé : prix et CLV compris)
  prive/site/surs/jour.json          la liste entière et le bilan (servie à l'accès Plus par /surs/jour.json)
  prive/site/surs/libre.json         l'offert, le nombre et les sports des autres, le bilan (compte gratuit)
  prive/site/surs/visiteur.json      le bilan et les nombres (visiteur sans compte)

Usage :
  python simulateur/plus_surs.py [racine] [--telegram] [--local DOSSIER]   # le passage complet (pronostics du jour)
  python simulateur/plus_surs.py --prix tennis [--telegram] [--local DOSSIER]   # prix et CLV du tennis (courbes en direct)
"""
import datetime as dt
import glob
import gzip
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
if ICI not in sys.path:
    sys.path.insert(0, ICI)

PAQUET = 999
# ── LA RÈGLE (14/12/2026) — NE PAS MODIFIER : toute retouche change l'empreinte et ouvre un nouveau bilan ──────────
REGLE = {
    'paquet': 999,
    'ecrite_le': '2026-12-14',
    'fenetre_h': 36,
    'tranche_pts': 5,
    'n_min': 100,
    'tolerance_pts': 2.0,
    'z': 1.96,
    'borne_min': 0.60,
    'max_affiches': 10,
    'max_par_sport': 6,
    'un_par_match': 'borne la plus haute, puis le plus de cas, puis ordre des pronostics',
    'niveaux': ['competition+fiabilite', 'competition', 'sport'],
    'tennis': ['ATP', 'WTA', 'CH'],
    'fiab_tennis': 'fragile ou non',
    'fiab_foot_haute': 70,
    'offert': 'premier à commencer',
    'ecarte_jours': 7,
    'n_conclure': 30,
    'prix_juste': 'pinnacle sans marge au même relevé, sinon 1 / borne basse',
    'bien_paye': 'écart > 0, classé par écart, suivi par la CLV',
}
# ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
N_MIN, Z, N_CONCLURE = REGLE['n_min'], REGLE['z'], REGLE['n_conclure']
CIRCUITS = tuple(REGLE['tennis'])
PARIS = ZoneInfo('Europe/Paris')
CLE_JOURNAL = 'prive/surs/journal.json'
PREFIXE_SITE = 'prive/site/surs/'
CLES_FOOT = {'doc': 'site/algo/foot.json', 'suivi': 'prive/foot/suivi.json'}
CLES_BASKET = (('site/algo/basket_plus.json', 'site/algo/basket.json', 'site/algo/basket_suivi.json'),
               ('site/algo/nba_plus.json', 'site/algo/nba.json', 'site/algo/nba_suivi.json'))
PREFIXE_COTES_BASKET = 'prive/basket/cotes/'
COUPES_FOOT = {'CL': 'Ligue des champions', 'EL': 'Ligue Europa', 'ECL': 'Conference League'}
NOMS_BASKET = {'E': 'EuroLeague', 'U': 'EuroCup', 'N': 'NBA'}
COMPS_RADAR_BASKET = {'E': 'euroleague', 'U': 'eurocup', 'N': 'nba'}
NOMS_TENNIS = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
SPORTS = ('tennis', 'foot', 'basket')
EMOJI = {'tennis': '🎾', 'foot': '⚽', 'basket': '🏀'}
ORDRE_MARCHES = ('vainqueur', 'jeux', 'handicap', 'set_decisif', 'tie_break', 'set1', 'aces', '1n2')
SCORE_FOOT = {'btts': lambda x, y: x > 0 and y > 0, '1N': lambda x, y: x >= y, 'N2': lambda x, y: x <= y,
              '12': lambda x, y: x != y, 'dom_marque': lambda x, y: x > 0, 'ext_marque': lambda x, y: y > 0,
              'dom_sans_encaisser': lambda x, y: y == 0, 'ext_sans_encaisser': lambda x, y: x == 0,
              'ecart_dom2': lambda x, y: x - y >= 2, 'ecart_ext2': lambda x, y: y - x >= 2}


def empreinte(regle=None):
    return hashlib.sha256(json.dumps(regle or REGLE, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


# ───────────────────────────────────────────── outils ─────────────────────────────────────────────
def _utc(s):
    """Heure UTC avec fuseau, ou None."""
    try:
        d = dt.datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
    except (ValueError, TypeError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _iso(d):
    return d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _norm(s):
    s = unicodedata.normalize('NFD', str(s or '').lower().strip())
    return re.sub(r'[^a-z0-9]+', '_', ''.join(c for c in s if not unicodedata.combining(c))).strip('_')


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def tranche(p):
    """La tranche de 5 points du % annoncé : 0,62 → 12 (60-65). 100 % va dans la dernière."""
    pas = REGLE['tranche_pts']
    return min(int(round(p * 100, 6) // pas), 100 // pas - 1)


def wilson_bas(ok, n, z=Z):
    """Borne basse de l'intervalle de Wilson du taux ok / n (0 sans cas)."""
    if n <= 0:
        return 0.0
    p = ok / n
    return max(0.0, (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n))


def sets_du_score(score):
    out = []
    for s in str(score or '').split():
        try:
            a, b = s.split('(')[0].split('-')
            out.append((int(a), int(b)))
        except ValueError:
            continue
    return out


def tennis_permis(circuit, tournoi=''):
    """ATP, WTA, Challenger seulement ; jamais d'ITF, quel que soit le circuit écrit."""
    return circuit in CIRCUITS and not re.search(r'\bitf\b|\butr\b', str(tournoi or '').lower())


# ───────────────────────────────────────────── les cases (réussite mesurée) ─────────────────────────────────────────────
class Cases:
    """{(sport, niveau, compétition, fiabilité, pronostic, issue, tranche): [n, somme des % annoncés, réalisés]}.
    Un match ne compte qu'une fois par case."""

    def __init__(self):
        self.t = {}
        self.vus = set()

    @staticmethod
    def cles(sport, comp, fiab, marche, issue, p):
        b = tranche(p)
        out = []
        if fiab is not None:
            out.append((sport, 'competition+fiabilite', comp, fiab, marche, issue, b))
        out.append((sport, 'competition', comp, None, marche, issue, b))
        out.append((sport, 'sport', None, None, marche, issue, b))
        return out

    def ajouter(self, match, sport, comp, fiab, marche, issue, p, y):
        if not _num(p) or not 0 < p <= 1:
            return
        for k in self.cles(sport, comp, fiab, marche, issue, p):
            if (match, k) in self.vus:
                continue
            self.vus.add((match, k))
            x = self.t.setdefault(k, [0, 0.0, 0])
            x[0] += 1
            x[1] += p
            x[2] += int(bool(y))

    def mesure(self, sport, comp, fiab, marche, issue, p):
        """La première case (du niveau le plus précis au plus large) qui a au moins N_MIN cas, ou None :
        {n, ok, annonce, realise, borne, niveau}."""
        for k in self.cles(sport, comp, fiab, marche, issue, p):
            n, s, ok = self.t.get(k, (0, 0.0, 0))
            if n >= N_MIN:
                return {'n': n, 'ok': ok, 'annonce': s / n, 'realise': ok / n, 'borne': wilson_bas(ok, n), 'niveau': k[1]}
        return None


def saine(c):
    """Calibration saine : % réalisé ≥ % annoncé moyen − tolérance."""
    return c['realise'] + 1e-12 >= c['annonce'] - REGLE['tolerance_pts'] / 100


# ───────────────────────────────────────────── tennis ─────────────────────────────────────────────
def fiab_tennis(m):
    f = (m or {}).get('fiabilite')
    if not isinstance(f, dict) or not f.get('niveau'):
        return None
    return 'fragile' if f['niveau'] == 'fragile' else 'normale'


def annonces_lignes(lignes):
    """Les issues annoncées (> 50 %) des lignes d'un match : [(pronostic, issue, ligne, %, clé d'origine, sens)].
    sens = True si l'issue annoncée est le « oui » de la ligne figée."""
    out = []
    for k, p in (lignes or {}).items():
        if not _num(p) or p == 0.5 or not 0 <= p <= 1:
            continue
        oui = p > 0.5
        q = p if oui else 1 - p
        if k.startswith('total_plus_'):
            out.append(('jeux', 'plus' if oui else 'moins', k[len('total_plus_'):], q, k, oui))
        elif k.startswith('handicap_favori_') and not k.endswith('_bo5'):
            out.append(('handicap', 'oui' if oui else 'non', k[len('handicap_favori_'):], q, k, oui))
        elif k in ('tie_break', 'set_decisif'):
            out.append((k, 'oui' if oui else 'non', None, q, k, oui))
        elif k == 'set1_home':
            out.append(('set1', 'favori', None, q, k, oui))
    return out


def resultat_lignes(sets, lignes):
    """{clé de ligne: 0 / 1} sur le score réel (même calcul que simulateur/lignes_algo.resultat)."""
    if not sets or not lignes or lignes.get('favori') not in ('home', 'away'):
        return {}
    fav = 1 if lignes['favori'] == 'home' else -1
    bo = lignes.get('meilleur_des', 3)
    out = {}
    for k in lignes:
        if k.startswith('total_plus_'):
            out[k] = int(sum(a + b for a, b in sets) > float(k[len('total_plus_'):]))
        elif k.startswith('handicap_favori_') and not k.endswith('_bo5'):
            out[k] = int(fav * sum(a - b for a, b in sets) > float(k[len('handicap_favori_'):]))
    out['tie_break'] = int(any(max(a, b) == 7 and min(a, b) == 6 for a, b in sets))
    out['set_decisif'] = int(len(sets) == 2 * (bo // 2) + 1)
    out['set1_home'] = int(sets[0][0] > sets[0][1])
    return out


def _aces(S, feuille, fourchette, survie):
    """[(issue, ligne, %)] des lignes d'aces annoncées à plus de 50 % (mêmes lois que la sélection privée 589 / 648)."""
    loi = S.loi_aces(feuille, fourchette)
    if not loi:
        return []
    out = []
    for L in S.lignes_aces(loi[0]):
        p = S.p_aces(survie, loi, L)
        if p != 0.5:
            out.append(('plus' if p > 0.5 else 'moins', L, max(p, 1 - p)))
    return out


def _aces_reels(reel):
    fe = (reel or {}).get('feuille') or []
    if len(fe) != 2 or not all(_num((v or {}).get('aces')) for v in fe):
        return None
    return fe[0]['aces'] + fe[1]['aces']


def lire_lignes_figees(racine):
    """{uid: lignes} du journal figé des lignes (la première ligne de chaque match)."""
    out = {}
    try:
        with open(os.path.join(racine, 'simulateur', 'journal_pronostics', 'lignes_algo_v1.jsonl'), encoding='utf-8') as f:
            for l in f:
                try:
                    j = json.loads(l)
                except ValueError:
                    continue
                if j.get('uid') and isinstance(j.get('lignes'), dict):
                    out.setdefault(j['uid'], j['lignes'])
    except OSError:
        pass
    return out


def lire_fiches(racine):
    """{uid: bloc « dernier » de la fiche figée} (aces prévus, fourchette, simulations)."""
    out = {}
    for chemin in sorted(glob.glob(os.path.join(racine, 'simulateur', 'journal_pronostics', 'fiches', '*.json.gz'))):
        try:
            with gzip.open(chemin, 'rt', encoding='utf-8') as f:
                fiches = json.load(f)
        except (OSError, ValueError, EOFError):
            continue
        for uid, fi in (fiches or {}).items():
            d = (fi or {}).get('dernier')
            if isinstance(d, dict):
                out[uid] = d
    return out


def cas_tennis(C, resultats, lignes_figees=None, fiches=None):
    """Ajoute aux cases tous les pronostics de tennis figés avant le match et jugés."""
    import selection_du_jour as S
    for m in (resultats or {}).get('matchs') or []:
        r = m.get('reel') or {}
        if (r.get('gagnant') not in ('home', 'away') or r.get('interrompu') or r.get('score_invalide')
                or not tennis_permis(m.get('circuit'), m.get('tournoi')) or not m.get('uid')):
            continue
        uid, circ, fiab = m['uid'], m['circuit'], fiab_tennis(m)
        p = m.get('p_affiche')
        if _num(p) and p != 0.5:
            C.ajouter(uid, 'tennis', circ, fiab, 'vainqueur', 'favori', max(p, 1 - p), r['gagnant'] == ('home' if p > 0.5 else 'away'))
        lig = (lignes_figees or {}).get(uid)
        sets = sets_du_score(r.get('score'))
        if lig and sets:
            res = resultat_lignes(sets, lig)
            for marche, issue, _, q, k, oui in annonces_lignes(lig):
                if k in res:
                    C.ajouter(uid, 'tennis', circ, fiab, marche, issue, q, bool(res[k]) == oui)
        d = (fiches or {}).get(uid)
        reel = _aces_reels(r)
        if d and reel is not None:
            for issue, L, q in _aces(S, d.get('feuille'), d.get('fourchette'), d.get('aces_plus')):
                C.ajouter(uid, 'tennis', circ, fiab, 'aces', issue, q, reel > L if issue == 'plus' else reel < L)


def _v(x, en=False):
    """Une ligne (« 21.5 ») écrite en français (21,5) ou en anglais (21.5)."""
    s = str(x)
    return s if en else s.replace('.', ',')


def texte_tennis(marche, issue, ligne, nom_issue, favori):
    """{fr, en} du pronostic de tennis en mots."""
    if marche in ('vainqueur',):
        return {'fr': f'{nom_issue} gagne le match', 'en': f'{nom_issue} wins the match'}
    if marche == 'set1':
        return {'fr': f'{nom_issue} gagne le 1er set', 'en': f'{nom_issue} wins the first set'}
    if marche == 'jeux':
        return ({'fr': f'Plus de {_v(ligne)} jeux dans le match', 'en': f'More than {_v(ligne, 1)} games in the match'} if issue == 'plus'
                else {'fr': f'Moins de {_v(ligne)} jeux dans le match', 'en': f'Fewer than {_v(ligne, 1)} games in the match'})
    if marche == 'aces':
        return ({'fr': f'Plus de {_v(ligne)} aces dans le match', 'en': f'More than {_v(ligne, 1)} aces in the match'} if issue == 'plus'
                else {'fr': f'Moins de {_v(ligne)} aces dans le match', 'en': f'Fewer than {_v(ligne, 1)} aces in the match'})
    if marche == 'handicap':
        return ({'fr': f'{favori} gagne avec plus de {_v(ligne)} jeux d’écart', 'en': f'{favori} wins by more than {_v(ligne, 1)} games'}
                if issue == 'oui' else
                {'fr': f'{favori} ne gagne pas avec plus de {_v(ligne)} jeux d’écart', 'en': f'{favori} does not win by more than {_v(ligne, 1)} games'})
    if marche == 'tie_break':
        return ({'fr': 'Au moins un tie-break dans le match', 'en': 'At least one tie-break in the match'} if issue == 'oui'
                else {'fr': 'Aucun tie-break dans le match', 'en': 'No tie-break in the match'})
    if marche == 'set_decisif':
        return ({'fr': 'Le match va au set décisif', 'en': 'The match goes to a deciding set'} if issue == 'oui'
                else {'fr': 'Pas de set décisif', 'en': 'No deciding set'})
    return None


def _candidat(C, sport, comp, comp_nom, fiab, mid, home, away, debut, marche, issue, ligne, p, texte, **plus):
    """Le candidat complet (ou None : pas de case à 100 cas, calibration pas saine, borne sous le seuil)."""
    if texte is None or not _num(p) or not 0 < p <= 1:
        return None
    c = C.mesure(sport, comp, fiab, marche, issue, p)
    if not c or not saine(c) or c['borne'] + 1e-12 < REGLE['borne_min']:
        return None
    return {'id': f'{sport}|{mid}', 'sport': sport, 'comp': comp, 'comp_nom': comp_nom, 'match': mid, 'home': home, 'away': away,
            'debut': _iso(debut), 'marche': marche, 'issue': issue, 'ligne': ligne, 'texte': texte, 'p': round(p, 4),
            'n': c['n'], 'ok': c['ok'], 'annonce': round(c['annonce'], 4), 'realise': round(c['realise'], 4),
            'borne': round(c['borne'], 4), 'niveau': c['niveau'], **plus}


def dans_fenetre(debut, maintenant):
    return debut is not None and maintenant < debut <= maintenant + dt.timedelta(hours=REGLE['fenetre_h'])


def candidats_tennis(C, doc, maintenant):
    import selection_du_jour as S
    out = []
    for m in (doc or {}).get('matchs') or []:
        if not tennis_permis(m.get('circuit'), m.get('tournoi')) or m.get('verrou') or not _num(m.get('p_home')) or not m.get('uid'):
            continue
        debut = _utc(m.get('debut_utc') or m.get('debut'))
        if not dans_fenetre(debut, maintenant):
            continue
        circ, fiab, p = m['circuit'], fiab_tennis(m), m['p_home']
        base = (C, 'tennis', circ, NOMS_TENNIS.get(circ, circ), fiab, m['uid'], m.get('home'), m.get('away'), debut)
        plus = {'tournoi': m.get('tournoi'), 'uid': m['uid']}
        if p != 0.5:
            cote = 'home' if p > 0.5 else 'away'
            out.append(_candidat(*base, 'vainqueur', 'favori', None, max(p, 1 - p),
                                 texte_tennis('vainqueur', 'favori', None, m.get(cote), None), cote=cote, **plus))
        lig = m.get('lignes_algo') or {}
        favori = m.get(lig.get('favori')) if lig.get('favori') in ('home', 'away') else None
        for marche, issue, ligne, q, k, oui in annonces_lignes(lig):
            if marche == 'handicap' and not favori:
                continue
            nom = m.get('home' if oui else 'away') if marche == 'set1' else None
            extra = dict(plus)                               # ce qu'il faut garder pour juger plus tard
            if marche == 'set1':
                extra['cote'] = 'home' if oui else 'away'
            elif marche == 'handicap':
                extra['favori'] = lig['favori']
            elif marche == 'set_decisif':
                extra['meilleur_des'] = lig.get('meilleur_des') or m.get('meilleur_des') or 3
            out.append(_candidat(*base, marche, issue, ligne, q, texte_tennis(marche, issue, ligne, nom, favori), **extra))
        sv = ((m.get('stats_plus') or {}).get('aces') or {}).get('match')
        for issue, L, q in _aces(S, m.get('feuille_prevue'), m.get('feuille_fourchette'), sv):
            out.append(_candidat(*base, 'aces', issue, str(L), q, texte_tennis('aces', issue, str(L), None, None), **plus))
    return [x for x in out if x]


def juger_tennis(e, reels):
    """True / False, ou ('ecarte', raison), ou None (pas encore connu)."""
    m = reels.get(e.get('match'))
    r = (m or {}).get('reel') or {}
    if r.get('gagnant') not in ('home', 'away'):
        return None
    if r.get('interrompu') or r.get('score_invalide'):
        return ('ecarte', 'abandon')
    if e['marche'] == 'vainqueur':
        return r['gagnant'] == e.get('cote')
    if e['marche'] == 'aces':
        t = _aces_reels(r)
        if t is None:
            return None
        L = float(e['ligne'])
        return t > L if e['issue'] == 'plus' else t < L
    sets = sets_du_score(r.get('score'))
    if not sets:
        return None
    jeux, ecart = sum(a + b for a, b in sets), sum(a - b for a, b in sets)
    if e['marche'] == 'jeux':
        return jeux > float(e['ligne']) if e['issue'] == 'plus' else jeux < float(e['ligne'])
    if e['marche'] == 'tie_break':
        return any(max(a, b) == 7 and min(a, b) == 6 for a, b in sets) == (e['issue'] == 'oui')
    if e['marche'] == 'set_decisif':
        return (len(sets) == 2 * (int(e.get('meilleur_des') or 3) // 2) + 1) == (e['issue'] == 'oui')
    if e['marche'] == 'set1':
        return (sets[0][0] > sets[0][1]) == (e.get('cote') == 'home')
    if e['marche'] == 'handicap':
        fav = 1 if e.get('favori') == 'home' else -1
        return (fav * ecart > float(e['ligne'])) == (e['issue'] == 'oui')
    return None


# ───────────────────────────────────────────── foot ─────────────────────────────────────────────
def score_juge_foot(v):
    """Le score qui juge le temps réglementaire : le score final en championnat ; en coupe, le score à 90 minutes
    quand le match est allé en prolongation (None s'il n'est pas connu). Même règle que foot/reglementaire_foot.py."""
    ok = lambda s: (isinstance(s, (list, tuple)) and len(s) == 2  # noqa: E731
                    and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in s))
    final = v.get('score')
    if not ok(final):
        return None
    if v.get('div') not in COUPES_FOOT:
        return list(final)
    d = v.get('details') if isinstance(v.get('details'), dict) else {}
    if d.get('fin') not in ('ap', 'tab'):
        return list(final)
    s = d.get('s90')
    if ok(s) and s[0] <= final[0] and s[1] <= final[1]:
        return list(s)
    return [0, 0] if list(final) == [0, 0] else None


def _seuil(marche, prefixe):
    try:
        return float(marche[len(prefixe):])
    except ValueError:
        return None


def issue_foot(marche, v):
    """L'issue réelle d'un pronostic du suivi : '1' / 'N' / '2', True / False, ou None (pas jugeable)."""
    d = v.get('details') if isinstance(v.get('details'), dict) else {}
    if marche == '1n2' or marche in SCORE_FOOT or (marche.startswith('plus') and _seuil(marche, 'plus') is not None):
        s = score_juge_foot(v)
        if s is None:
            return None
        x, y = s
        if marche == '1n2':
            return '1' if x > y else ('N' if x == y else '2')
        return SCORE_FOOT[marche](x, y) if marche in SCORE_FOOT else x + y > _seuil(marche, 'plus')
    if marche.startswith('mt_') and isinstance(d.get('mt'), (list, tuple)) and len(d['mt']) == 2:
        a, b = d['mt']
        if marche == 'mt_1n2':
            return '1' if a > b else ('N' if a == b else '2')
        s = _seuil(marche, 'mt_plus')
        return None if s is None else a + b > s
    for cle in ('corners', 'jaunes'):
        if marche.startswith(cle + '_') and isinstance(d.get(cle), (list, tuple)) and len(d[cle]) == 2:
            a, b = d[cle]
            if marche == cle + '_le_plus':
                return '1' if a > b else ('N' if a == b else '2')
            s = _seuil(marche, cle + '_plus')
            return None if s is None else a + b > s
    return None


def annonce_foot(marche, p):
    """(issue annoncée, %) ou None. Victoire / nul et les pronostics à trois issues : la plus probable ; sinon le
    côté à plus de 50 %. Score exact et qualification : pas suivis ici."""
    if marche in ('score_exact', 'qualif'):
        return None
    if isinstance(p, dict):
        if not all(_num(p.get(r)) for r in '1N2'):
            return None
        r = max('1N2', key=lambda k: p[k])
        return (r, p[r]) if p[r] > 0 else None
    if not _num(p) or p == 0.5 or not 0 <= p <= 1:
        return None
    return ('oui', p) if p > 0.5 else ('non', 1 - p)


def fiab_foot(note):
    return None if not _num(note) else ('haute' if note >= REGLE['fiab_foot_haute'] else 'basse')


def cas_foot(C, suivi):
    for k, v in (suivi or {}).items():
        if k.startswith('_') or not isinstance(v, dict) or 'score' not in v or not isinstance(v.get('p'), dict):
            continue
        for marche, p in v['p'].items():
            a = annonce_foot(marche, p)
            if not a:
                continue
            o = issue_foot(marche, v)
            if o is None:
                continue
            y = (o == a[0]) if isinstance(o, str) else (o is (a[0] == 'oui'))
            C.ajouter(k, 'foot', v.get('div'), fiab_foot(v.get('fiab')), marche, a[0], a[1], y)


def _buts(s, en=False):
    if en:
        return 'goal' if s < 1 else 'goals'
    return 'but' if s < 2 else 'buts'


def texte_foot(marche, issue, dom, ext):
    """{fr, en} du pronostic de foot en mots, ou None quand l'issue annoncée ne se dit pas simplement (pas candidate)."""
    oui = issue == 'oui'
    if marche == '1n2':
        return {'1': {'fr': f'{dom} gagne', 'en': f'{dom} win'}, 'N': {'fr': 'Match nul', 'en': 'Draw'},
                '2': {'fr': f'{ext} gagne', 'en': f'{ext} win'}}[issue]
    if marche == 'mt_1n2':
        return {'1': {'fr': f'{dom} mène à la mi-temps', 'en': f'{dom} lead at half-time'},
                'N': {'fr': 'Égalité à la mi-temps', 'en': 'Level at half-time'},
                '2': {'fr': f'{ext} mène à la mi-temps', 'en': f'{ext} lead at half-time'}}[issue]
    for cle, fr, en in (('corners', 'corners', 'corners'), ('jaunes', 'cartons jaunes', 'yellow cards')):
        if marche == cle + '_le_plus':
            return {'1': {'fr': f'{dom} obtient le plus de {fr}', 'en': f'{dom} get more {en}'}, 'N': None,
                    '2': {'fr': f'{ext} obtient le plus de {fr}', 'en': f'{ext} get more {en}'}}[issue]
        s = _seuil(marche, cle + '_plus') if marche.startswith(cle + '_plus') else None
        if s is not None:
            return ({'fr': f'Plus de {_v(s)} {fr}', 'en': f'More than {_v(s, 1)} {en}'} if oui
                    else {'fr': f'Moins de {_v(s)} {fr}', 'en': f'Fewer than {_v(s, 1)} {en}'})
    if marche.startswith('mt_plus'):
        s = _seuil(marche, 'mt_plus')
        if s is None:
            return None
        if s < 1:
            return ({'fr': 'Au moins un but en 1re mi-temps', 'en': 'At least one goal in the first half'} if oui
                    else {'fr': 'Pas de but en 1re mi-temps', 'en': 'No goal in the first half'})
        return ({'fr': f'Plus de {_v(s)} {_buts(s)} en 1re mi-temps', 'en': f'More than {_v(s, 1)} {_buts(s, 1)} in the first half'} if oui
                else {'fr': f'Moins de {_v(s)} {_buts(s)} en 1re mi-temps', 'en': f'Fewer than {_v(s, 1)} {_buts(s, 1)} in the first half'})
    if marche.startswith('plus'):
        s = _seuil(marche, 'plus')
        if s is None:
            return None
        return ({'fr': f'Plus de {_v(s)} {_buts(s)} dans le match', 'en': f'More than {_v(s, 1)} {_buts(s, 1)} in the match'} if oui
                else {'fr': f'Moins de {_v(s)} {_buts(s)} dans le match', 'en': f'Fewer than {_v(s, 1)} {_buts(s, 1)} in the match'})
    T = {'btts': (('Les deux équipes marquent', 'Both teams score'), ('Au moins une équipe ne marque pas', 'At least one team fails to score')),
         '1N': ((f'{dom} gagne ou match nul', f'{dom} win or draw'), None),
         'N2': ((f'{ext} gagne ou match nul', f'{ext} win or draw'), None),
         '12': (('Pas de match nul', 'No draw'), None),
         'dom_marque': ((f'{dom} marque', f'{dom} score'), (f'{dom} ne marque pas', f'{dom} fail to score')),
         'ext_marque': ((f'{ext} marque', f'{ext} score'), (f'{ext} ne marque pas', f'{ext} fail to score')),
         'dom_sans_encaisser': ((f'{dom} n’encaisse pas de but', f'{dom} keep a clean sheet'), (f'{dom} encaisse au moins un but', f'{dom} concede')),
         'ext_sans_encaisser': ((f'{ext} n’encaisse pas de but', f'{ext} keep a clean sheet'), (f'{ext} encaisse au moins un but', f'{ext} concede')),
         'ecart_dom2': ((f'{dom} gagne par 2 buts ou plus', f'{dom} win by 2 goals or more'), None),
         'ecart_ext2': ((f'{ext} gagne par 2 buts ou plus', f'{ext} win by 2 goals or more'), None)}.get(marche)
    x = T[0 if oui else 1] if T else None
    return {'fr': x[0], 'en': x[1]} if x else None


def candidats_foot(C, doc, maintenant):
    out = []
    champs = (doc or {}).get('championnats') or {}
    for m in (doc or {}).get('matchs') or []:
        if m.get('fini') or m.get('attente') or not isinstance(m.get('p'), dict) or not m.get('id'):
            continue
        debut = _utc(m.get('debut'))
        if not dans_fenetre(debut, maintenant):
            continue
        div = m.get('div')
        nom = m.get('comp') or (champs.get(div) or {}).get('nom') or COUPES_FOOT.get(div) or div
        for marche, p in m['p'].items():
            a = annonce_foot(marche, p)
            if not a:
                continue
            out.append(_candidat(C, 'foot', div, nom, fiab_foot(m.get('fiab')), m['id'], m.get('dom'), m.get('ext'), debut,
                                 marche, a[0], None, a[1], texte_foot(marche, a[0], m.get('dom'), m.get('ext'))))
    return [x for x in out if x]


def juger_foot(e, suivi):
    v = (suivi or {}).get(e.get('match'))
    if not isinstance(v, dict) or 'score' not in v:
        return None
    o = issue_foot(e['marche'], v)
    if o is None:
        return None
    return (o == e['issue']) if isinstance(o, str) else (o is (e['issue'] == 'oui'))


# ───────────────────────────────────────────── basket ─────────────────────────────────────────────
def cas_basket(C, suivi):
    for k, x in (suivi or {}).items():
        if k.startswith('_') or not isinstance(x, dict) or not _num(x.get('pd')) or not _num(x.get('pe')) or x['pd'] == x['pe']:
            continue
        p = x.get('p_dom')
        if not _num(p) or p == 50:
            continue
        C.ajouter(k, 'basket', x.get('comp'), None, 'vainqueur', 'favori', max(p, 100 - p) / 100, (p > 50) == (x['pd'] > x['pe']))


def candidats_basket(C, doc, maintenant):
    out = []
    for m in (doc or {}).get('matchs') or []:
        p = m.get('p_dom')
        if m.get('statut') != 'a_venir' or not _num(p) or p == 50 or not m.get('id'):
            continue
        debut = _utc(m.get('debut'))
        if not dans_fenetre(debut, maintenant):
            continue
        nom = lambda c: ((m.get(c) or {}).get('usuel') or (m.get(c) or {}).get('nom') or '?')  # noqa: E731
        cote = 'home' if p > 50 else 'away'
        gagnant = nom('dom' if cote == 'home' else 'ext')
        out.append(_candidat(C, 'basket', m.get('comp'), NOMS_BASKET.get(m.get('comp'), m.get('comp')), None, m['id'], nom('dom'),
                             nom('ext'), debut, 'vainqueur', 'favori', None, max(p, 100 - p) / 100,
                             {'fr': f'{gagnant} gagne le match', 'en': f'{gagnant} win the game'}, cote=cote))
    return [x for x in out if x]


def juger_basket(e, suivi):
    x = (suivi or {}).get(e.get('match'))
    if not isinstance(x, dict) or not _num(x.get('pd')) or not _num(x.get('pe')):
        return None
    if x['pd'] == x['pe']:
        return ('ecarte', 'egalite')
    return (x['pd'] > x['pe']) == (e.get('cote') == 'home')


# ───────────────────────────────────────────── choisir, figer, juger ─────────────────────────────────────────────
def _rang_marche(m):
    return ORDRE_MARCHES.index(m) if m in ORDRE_MARCHES else len(ORDRE_MARCHES)


def cle_tri(x):
    return (-x['borne'], -x['n'], _rang_marche(x['marche']), x['debut'], x['id'], str(x.get('ligne') or ''))


def un_par_match(candidats):
    """Le pronostic le plus sûr de chaque match."""
    par = {}
    for x in sorted(candidats, key=cle_tri):
        par.setdefault(x['id'], x)
    return sorted(par.values(), key=cle_tri)


def choisir(deja, candidats):
    """Les nouveaux pronostics à figer : `deja` = les pronostics figés dont le match n'a pas commencé (ils gardent
    leur place). Au plus max_affiches à la fois ; max_par_sport par sport tant qu'un autre sport a de quoi remplir."""
    pris = {e['id'] for e in deja}
    libres = REGLE['max_affiches'] - len(deja)
    compte = {}
    for e in deja:
        compte[e['sport']] = compte.get(e['sport'], 0) + 1
    reste = [x for x in un_par_match(candidats) if x['id'] not in pris]
    out, attente = [], []
    for x in reste:
        if libres <= 0:
            break
        if compte.get(x['sport'], 0) >= REGLE['max_par_sport']:
            attente.append(x)
            continue
        out.append(x)
        compte[x['sport']] = compte.get(x['sport'], 0) + 1
        libres -= 1
    for x in attente:                                        # aucun autre sport n'a rempli : les places reviennent
        if libres <= 0:
            break
        out.append(x)
        libres -= 1
    return out


def figer(journal, nouveaux, maintenant):
    """Ajoute au journal les pronostics NOUVEAUX ; un pronostic déjà figé n'est jamais touché. Rend ceux ajoutés."""
    E = journal.setdefault('entrees', {})
    out = []
    for x in nouveaux:
        if x['id'] in E:
            continue
        E[x['id']] = {**x, 'fige_le': _iso(maintenant), 'regle': empreinte()[:12]}
        out.append(E[x['id']])
    return out


def juger(journal, maintenant, tennis=None, foot=None, basket=None):
    """Juge les pronostics figés dont le match a commencé (bloc « juge », écrit une fois) ; écarte ceux qui ne peuvent
    pas l'être (abandon) ou qui restent sans résultat ecarte_jours après le début. Un sport dont la source manque
    (None) n'est ni jugé ni écarté ce passage. Rend (jugés, écartés)."""
    sources = {'tennis': (juger_tennis, tennis), 'foot': (juger_foot, foot), 'basket': (juger_basket, basket)}
    n_j = n_e = 0
    for e in (journal.get('entrees') or {}).values():
        if 'juge' in e or 'ecarte' in e or e.get('sport') not in sources:
            continue
        debut = _utc(e.get('debut'))
        f, src = sources[e['sport']]
        if debut is None or debut > maintenant or src is None:
            continue
        r = f(e, src)
        if isinstance(r, tuple):
            e['ecarte'] = {'le': _iso(maintenant), 'raison': r[1]}
            n_e += 1
        elif r is None:
            if maintenant - debut > dt.timedelta(days=REGLE['ecarte_jours']):
                e['ecarte'] = {'le': _iso(maintenant), 'raison': 'sans_resultat'}
                n_e += 1
        else:
            e['juge'] = {'le': _iso(maintenant), 'ok': bool(r)}
            n_j += 1
    return n_j, n_e


# ───────────────────────────────────────────── bilan ─────────────────────────────────────────────
def _ligne_bilan(L):
    n = len(L)
    ok = sum(1 for e in L if e['juge']['ok'])
    return {'n': n, 'ok': ok, 'annonce': round(100 * sum(e['p'] for e in L) / n, 1),
            'promis': round(100 * sum(e['borne'] for e in L) / n, 1),
            'mesure': round(100 * sum(e['realise'] for e in L) / n, 1),
            'realise': round(100 * ok / n, 1), 'conclu': n >= N_CONCLURE}


def bilan(journal):
    """Le bilan PUBLIC : au total et par sport — n, % annoncé, réussite promise (borne basse), mesurée, % réalisé."""
    E = list((journal.get('entrees') or {}).values())
    J = [e for e in E if 'juge' in e]
    out = {'n': len(J), 'n_conclure': N_CONCLURE, 'figes': len(E), 'ecartes': sum(1 for e in E if 'ecarte' in e),
           'depuis': min((str(e.get('fige_le') or '')[:10] for e in E), default=None) or None, 'sports': {}}
    if J:
        out['tous'] = _ligne_bilan(J)
    for sp in SPORTS:
        L = [e for e in J if e.get('sport') == sp]
        if L:
            out['sports'][sp] = _ligne_bilan(L)
    return out


def bilan_prive(journal):
    """En plus, pour Lucas seulement : la CLV moyenne des pronostics dont on a noté un prix français."""
    out = {}
    for sp in SPORTS:
        V = [e['clv']['valeur'] for e in (journal.get('entrees') or {}).values() if e.get('sport') == sp and _num((e.get('clv') or {}).get('valeur'))]
        if V:
            out[sp] = {'n': len(V), 'clv_moyenne_pct': round(100 * sum(V) / len(V), 2), 'conclu': len(V) >= N_CONCLURE}
    return out


# ───────────────────────────────────────────── ce que voit le site ─────────────────────────────────────────────
CHAMPS_PUBLICS = ('sport', 'comp_nom', 'tournoi', 'home', 'away', 'debut', 'texte', 'n', 'ok', 'uid')


def carte(e):
    """La carte publique d'un pronostic figé : aucun prix de bookmaker, seulement la cote juste de l'algo."""
    c = {k: e[k] for k in CHAMPS_PUBLICS if e.get(k) is not None}
    c.update({'p': round(100 * e['p'], 1), 'realise': round(100 * e['realise'], 1), 'annonce': round(100 * e['annonce'], 1),
              'borne': round(100 * e['borne'], 1), 'cote_juste': round(1 / e['p'], 2), 'large': e.get('niveau') == 'sport'})
    return c


def a_montrer(journal, maintenant):
    """Les pronostics figés dont le match n'a pas commencé, du plus sûr au moins sûr."""
    return sorted((e for e in (journal.get('entrees') or {}).values()
                   if (_utc(e.get('debut')) or maintenant) > maintenant and 'ecarte' not in e and 'juge' not in e), key=cle_tri)


def vues(journal, maintenant):
    """Les trois documents du site : {'jour' (accès Plus), 'libre' (compte gratuit), 'visiteur'}."""
    L = a_montrer(journal, maintenant)[:REGLE['max_affiches']]
    B = bilan(journal)
    regle = {'n_min': N_MIN, 'tolerance_pts': REGLE['tolerance_pts'], 'borne_min': round(100 * REGLE['borne_min']),
             'fenetre_h': REGLE['fenetre_h']}
    base = {'maj': _iso(maintenant), 'paquet': PAQUET, 'regle': regle, 'bilan': B}
    sports = {}
    for e in L:
        sports[e['sport']] = sports.get(e['sport'], 0) + 1
    offert = min(L, key=lambda e: (e['debut'], e['id'])) if L else None
    autres = {}
    for e in L:
        if e is not offert:
            autres[e['sport']] = autres.get(e['sport'], 0) + 1
    return {'jour': {**base, 'liste': [carte(e) for e in L]},
            'libre': {**base, 'offert': carte(offert) if offert else None, 'total': len(L), 'autres': autres},
            'visiteur': {**base, 'compte': False, 'total': len(L), 'sports': sports}}


# ───────────────────────────────────────────── privé : prix et CLV (radar 984) ─────────────────────────────────────────────
def _radar():
    import radar_valeur as RV
    return RV


def _jetons(nom):
    return {t for t in _norm(nom).split('_') if len(t) >= 4}


def _ressemble(a, b):
    na, nb = _norm(a), _norm(b)
    return bool(na and nb) and (na == nb or na in nb or nb in na or bool(_jetons(a) & _jetons(b)))


def trouver_match(e, M):
    """(match du radar, issue 'home' / 'away' de notre pronostic chez lui) ou None. Tennis : même identifiant, sinon
    mêmes deux noms ; basket : même compétition, début à 3 heures près, noms qui se ressemblent. Deux matchs possibles :
    aucun (on ne devine pas)."""
    debut = _utc(e.get('debut'))
    if debut is None or e.get('cote') not in ('home', 'away'):
        return None
    sens = lambda m: m['debut'].replace(tzinfo=dt.timezone.utc)  # noqa: E731
    inverse = {'home': 'away', 'away': 'home'}
    if e['sport'] == 'tennis' and e.get('match') in M:
        m = M[e['match']]
        droit = _norm(m['noms'].get('home')) == _norm(e.get('home'))
        if droit or _norm(m['noms'].get('home')) == _norm(e.get('away')):
            return m, e['cote'] if droit else inverse[e['cote']]
    trouve = []
    for m in M.values():
        if m.get('sport') != e['sport']:
            continue
        ecart = abs((sens(m) - debut).total_seconds())
        h, a = m['noms'].get('home'), m['noms'].get('away')
        if e['sport'] == 'tennis':
            if ecart > 36 * 3600:
                continue
            if _norm(h) == _norm(e.get('home')) and _norm(a) == _norm(e.get('away')):
                trouve.append((m, e['cote']))
            elif _norm(h) == _norm(e.get('away')) and _norm(a) == _norm(e.get('home')):
                trouve.append((m, inverse[e['cote']]))
        else:
            if ecart > 3 * 3600 or m.get('comp') != COMPS_RADAR_BASKET.get(e.get('comp')):
                continue
            if _ressemble(h, e.get('home')) and _ressemble(a, e.get('away')):
                trouve.append((m, e['cote']))
            elif _ressemble(h, e.get('away')) and _ressemble(a, e.get('home')):
                trouve.append((m, inverse[e['cote']]))
    return trouve[0] if len(trouve) == 1 else None


def prix_du_moment(RV, m, issue, maintenant, borne=None):
    """Le MEILLEUR prix d'un book français (ANJ) pour l'issue, à son dernier relevé d'avant `maintenant`, face au prix
    juste : Pinnacle sans marge AU MÊME RELEVÉ (fraîcheurs et retrait de la marge du radar 984) quand on l'a, sinon la
    cote juste de la réussite mesurée de la catégorie (1 / borne basse de Wilson). ÉCART = prix français × probabilité
    juste − 1. {book, prix, t, ref ('pinnacle' | 'mesure'), p_ref, ecart, (pin, p_pin)} ; aucun prix français : None."""
    t0 = maintenant.astimezone(dt.timezone.utc).replace(tzinfo=None)
    if t0 >= m['debut']:
        return None
    R = RV.REGLE
    releves = []
    for book, par in m['cotes'].items():
        if book == RV.REF or not RV.book_francais(book):
            continue
        q = RV.dernier(par.get(issue) or [], t0)
        if q:
            releves.append((q[0], q[1], book))
    if not releves:
        return None
    t = max(x[0] for x in releves)                           # le relevé français le plus récent ; les autres au même moment
    memes = [x for x in releves if (t - x[0]).total_seconds() <= 60 * R['ecart_temps_max_min']]
    _, prix, book = max(memes, key=lambda x: (x[1], x[2]))
    out = {'book': book, 'prix': round(prix, 3), 't': RV._iso(t)}
    pin = RV.pinnacle_a(m, t + dt.timedelta(minutes=R['ecart_temps_max_min']))
    if pin and issue in pin and abs((pin[issue][0] - t).total_seconds()) <= 60 * R['ecart_temps_max_min']:
        out.update({'ref': 'pinnacle', 'pin': round(pin[issue][1], 3), 'p_pin': round(pin[issue][2], 5), 'p_ref': round(pin[issue][2], 5)})
    elif _num(borne) and 0 < borne < 1:
        out.update({'ref': 'mesure', 'p_ref': round(borne, 5)})
    else:
        return None
    out['ecart'] = round(prix * out['p_ref'] - 1, 5)
    return out


def noter_prix(journal, M, maintenant, sport):
    """Note, UNE seule fois (la première fois qu'on l'a), le meilleur prix français des pronostics « vainqueur » du
    sport pas encore commencés ; puis, une fois le match commencé, la CLV de ce prix contre la clôture Pinnacle juste.
    Rend (nouveaux prix, CLV notées)."""
    RV = _radar()
    nouveaux, n_clv = [], 0
    for e in (journal.get('entrees') or {}).values():
        if e.get('sport') != sport or e.get('marche') != 'vainqueur' or 'clv' in e:
            continue
        debut = _utc(e.get('debut'))
        if debut is None:
            continue
        x = trouver_match(e, M)
        if not x:
            continue
        m, issue = x
        if 'prix' not in e:
            if debut > maintenant:
                p = prix_du_moment(RV, m, issue, maintenant, e.get('borne'))
                if p:
                    e['prix'] = p
                    nouveaux.append(e)
            continue
        if debut <= maintenant:
            cl = RV.cloture(m, RV._dt(e['prix']['t']))
            if cl and issue in cl[0]:
                e['clv'] = {'p_cloture': round(cl[0][issue], 5), 'valeur': round(e['prix']['prix'] * cl[0][issue] - 1, 5),
                            't': RV._iso(cl[1])}
                n_clv += 1
            elif maintenant - debut > dt.timedelta(days=REGLE['ecarte_jours']):
                e['clv'] = {'sans_cloture': True}
    return nouveaux, n_clv


def bien_payes(journal, maintenant=None):
    """La SECONDE LISTE PRIVÉE « fiable ET bien payé » : les plus sûrs dont le meilleur prix français dépasse le prix
    juste (écart > 0), du plus grand écart au plus petit. Avec `maintenant` : seulement les matchs pas commencés."""
    L = [e for e in (journal.get('entrees') or {}).values()
         if _num((e.get('prix') or {}).get('ecart')) and e['prix']['ecart'] > 0
         and (maintenant is None or (_utc(e.get('debut')) or maintenant) > maintenant)]
    return sorted(L, key=lambda e: (-e['prix']['ecart'], e['id']))


def bilan_bien_payes(journal):
    """Le suivi de la seconde liste : la CLV (seule validation, rien avant 30) ; le résultat réel est AFFICHÉ, jamais
    jugé. {n, clv_n, clv_moyenne_pct, conclu, resultats: {n, ok}}."""
    L = bien_payes(journal)
    V = [e['clv']['valeur'] for e in L if _num((e.get('clv') or {}).get('valeur'))]
    J = [e for e in L if 'juge' in e]
    return {'n': len(L), 'clv_n': len(V), 'clv_moyenne_pct': round(100 * sum(V) / len(V), 2) if V else None,
            'conclu': len(V) >= N_CONCLURE, 'resultats': {'n': len(J), 'ok': sum(1 for e in J if e['juge']['ok'])}}


# ───────────────────────────────────────────── message privé ─────────────────────────────────────────────
def _pc(x, k=0):
    return f'{100 * x:.{k}f}'.replace('.', ',') + ' %'


def _c2(x):
    return f'{x:.2f}'.replace('.', ',')


def _quand(e):
    d = _utc(e.get('debut'))
    return d.astimezone(PARIS).strftime('%d/%m %H:%M') if d else '?'


def ligne_privee(e):
    t = (f"{_quand(e)} {EMOJI.get(e['sport'], '')} {e.get('comp_nom') or ''} · {e.get('home')} – {e.get('away')} : "
         f"<b>{e['texte']['fr']}</b> · algo {_pc(e['p'])} · {e['n']} cas, {_pc(e['realise'])} réalisés "
         f"(borne basse {_pc(e['borne'])}) · cote juste {_c2(1 / e['p'])}")
    p = e.get('prix')
    if p and _num(p.get('prix')):
        juste = (f"Pinnacle juste {_c2(1 / p['p_ref'])} ({_pc(p['p_ref'])})" if p.get('ref') == 'pinnacle'
                 else f"prix juste mesuré {_c2(1 / p['p_ref'])} (borne basse, pas de Pinnacle)")
        t += f"\n   💶 {p['book']} {_c2(p['prix'])} · {juste} · écart " + f"{100 * p['ecart']:+.1f} %".replace('.', ',')
    return t


def message(nouveaux, tarifes, journal, sans_prix=(), maintenant=None):
    """Le message Telegram PRIVÉ : les nouveaux pronostics figés, les prix qu'on vient de noter, la seconde liste
    « fiable ET bien payé » (classée par l'écart), les bilans. None si rien de nouveau."""
    if not nouveaux and not tarifes:
        return None
    T = []
    if nouveaux:
        T.append(f"<b>✅ Les plus sûrs — {len(nouveaux)} nouveau{'x' if len(nouveaux) > 1 else ''} (figé{'s' if len(nouveaux) > 1 else ''})</b>")
        T += [ligne_privee(e) for e in sorted(nouveaux, key=cle_tri)]
    deja = {e['id'] for e in nouveaux}
    reste = [e for e in tarifes if e['id'] not in deja]
    if reste:
        T.append('\n<b>💶 Les plus sûrs — meilleur prix français du moment</b>')
        T += [ligne_privee(e) for e in sorted(reste, key=cle_tri)]
    BP = bien_payes(journal, maintenant)
    if BP:
        T.append('\n<b>💎 Fiable ET bien payé</b> (meilleur prix français au-dessus du prix juste, du plus grand écart au plus petit)')
        for e in BP:
            p = e['prix']
            T.append(f"{_quand(e)} {EMOJI.get(e['sport'], '')} {e.get('home')} – {e.get('away')} : <b>{e['texte']['fr']}</b> · "
                     f"{p['book']} {_c2(p['prix'])} · prix juste {_c2(1 / p['p_ref'])} "
                     f"({'Pinnacle' if p.get('ref') == 'pinnacle' else 'réussite mesurée'}) · écart "
                     + f"{100 * p['ecart']:+.1f} %".replace('.', ',') + f" · borne basse {_pc(e['borne'])} sur {e['n']} cas")
    if sans_prix:
        T.append('Sans prix relevé : ' + ', '.join(sans_prix) + '.')
    B, P = bilan(journal), bilan_prive(journal)
    if B.get('tous'):
        T.append('\n<b>📒 Les plus sûrs tiennent-ils ?</b>')
        for nom, v in [('total', B['tous'])] + [(sp, B['sports'][sp]) for sp in SPORTS if sp in B['sports']]:
            clv = P.get(nom)
            T.append(f"{nom} : {v['ok']}/{v['n']} ({str(v['realise']).replace('.', ',')} % pour "
                     f"{str(v['promis']).replace('.', ',')} % promis, {str(v['annonce']).replace('.', ',')} % annoncés)"
                     + (f" · CLV {clv['clv_moyenne_pct']:+.2f} % sur {clv['n']}".replace('.', ',') if clv else '')
                     + ('' if v['conclu'] else f" — rien n'est conclu avant {N_CONCLURE}"))
    Q = bilan_bien_payes(journal)
    if Q['n']:
        T.append(f"💎 fiable et bien payé : {Q['n']} noté(s) · CLV "
                 + (f"{Q['clv_moyenne_pct']:+.2f} % sur {Q['clv_n']}".replace('.', ',') if Q['clv_n'] else 'pas encore connue')
                 + ('' if Q['conclu'] else f" — rien n'est conclu avant {N_CONCLURE}")
                 + (f" · résultats réels affichés, jamais jugés : {Q['resultats']['ok']}/{Q['resultats']['n']}" if Q['resultats']['n'] else ''))
    T.append("Privé. « Fiable » ne veut pas dire « pas cher » : une information, pas un conseil ; seule la CLV, sur au moins "
             f"{N_CONCLURE} cas, dira si un prix valait quelque chose.")
    return '\n'.join(T)


# ───────────────────────────────────────────── coffre ─────────────────────────────────────────────
class Dossier:
    """Un coffre de remplacement dans un dossier local (--local, tests) : mêmes get / put que r2_io.R2."""

    def __init__(self, racine):
        self.racine = racine

    def _p(self, cle):
        return os.path.join(self.racine, *cle.split('/'))

    def get_with_etag(self, cle):
        try:
            with open(self._p(cle), 'rb') as f:
                b = f.read()
        except OSError:
            return None
        return b, hashlib.md5(b).hexdigest()

    def get(self, cle):
        g = self.get_with_etag(cle)
        return g[0] if g else None

    def put(self, cle, data, if_match=None, create_only=False, **_):
        os.makedirs(os.path.dirname(self._p(cle)), exist_ok=True)
        with open(self._p(cle), 'wb') as f:
            f.write(data)


def _coffre(argv):
    if '--local' in argv:
        return Dossier(argv[argv.index('--local') + 1])
    try:
        sys.path.insert(0, os.path.join(RACINE, 'scripts'))
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def lire_json(cf, *cles):
    """Le premier document lisible parmi les clés, ou None (absent ou illisible)."""
    for cle in cles:
        try:
            b = cf.get(cle)
            if b:
                return json.loads(b)
        except Exception:  # noqa: BLE001
            continue
    return None


BLOCS = ('juge', 'ecarte', 'prix', 'clv')


def fusionner(notre, autre):
    """Deux journaux : un pronostic figé ne change jamais (celui du coffre gagne) ; un jugement, un prix ou une CLV que
    l'un des deux a déjà écrit est gardé (celui du coffre d'abord)."""
    E = {k: dict(v) for k, v in (autre.get('entrees') or {}).items()}
    for k, v in (notre.get('entrees') or {}).items():
        if k not in E:
            E[k] = dict(v)
            continue
        for bloc in BLOCS:
            if bloc in v and bloc not in E[k]:
                E[k][bloc] = v[bloc]
    return {**autre, **{k: v for k, v in notre.items() if k != 'entrees'}, 'entrees': E}


def lire_journal(cf):
    g = cf.get_with_etag(CLE_JOURNAL) if cf is not None else None
    if not g:
        return {'paquet': PAQUET, 'entrees': {}}, None
    try:
        j = json.loads(g[0])
        if not isinstance(j, dict) or not isinstance(j.get('entrees'), dict):
            raise ValueError
        return j, g[1]
    except ValueError:
        raise SystemExit('::error::plus sûrs : journal du coffre illisible — rien écrit (jamais écrasé)')


def ecrire_journal(cf, journal, etag, essais=4):
    """Écrit le journal seulement si le coffre n'a pas bougé depuis la lecture ; sinon relit, fusionne et réessaie
    (le passage des pronostics et celui des prix écrivent le même journal)."""
    for _ in range(essais):
        data = json.dumps(journal, ensure_ascii=False, separators=(',', ':')).encode()
        try:
            cf.put(CLE_JOURNAL, data, if_match=etag) if etag else cf.put(CLE_JOURNAL, data, create_only=True)
            return journal
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ != 'PreconditionFailed':
                raise
            autre, etag = lire_journal(cf)
            journal = fusionner(journal, autre)
    raise SystemExit('::error::plus sûrs : journal du coffre occupé — rien écrit ce passage')


def publier(cf, journal, maintenant):
    V = vues(journal, maintenant)
    for nom, doc in V.items():
        cf.put(PREFIXE_SITE + nom + '.json', json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode(),
               content_type='application/json')
    return V


# ───────────────────────────────────────────── passages ─────────────────────────────────────────────
def _lire_local(racine, *chemin):
    try:
        with open(os.path.join(racine, *chemin), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def sources(racine, cf):
    """Tous les documents du passage : pronostics du jour et suivis figés des trois sports. Un document absent vaut
    None (le sport n'est alors ni proposé ni jugé ce passage)."""
    return {'tennis_doc': _lire_local(racine, 'algo', 'donnees.json'),
            'tennis_res': _lire_local(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'),
            'tennis_lignes': lire_lignes_figees(racine), 'tennis_fiches': lire_fiches(racine),
            'foot_doc': lire_json(cf, CLES_FOOT['doc']), 'foot_suivi': lire_json(cf, CLES_FOOT['suivi']),
            'basket': [(lire_json(cf, a, b), lire_json(cf, s)) for a, b, s in CLES_BASKET]}


def apprendre(S):
    C = Cases()
    if S.get('tennis_res'):
        cas_tennis(C, S['tennis_res'], S.get('tennis_lignes'), S.get('tennis_fiches'))
    if S.get('foot_suivi'):
        cas_foot(C, S['foot_suivi'])
    for _, suivi in S.get('basket') or []:
        if suivi:
            cas_basket(C, suivi)
    return C


def tous_candidats(C, S, maintenant):
    out = []
    if S.get('tennis_doc'):
        out += candidats_tennis(C, S['tennis_doc'], maintenant)
    if S.get('foot_doc'):
        out += candidats_foot(C, S['foot_doc'], maintenant)
    for doc, _ in S.get('basket') or []:
        if doc:
            out += candidats_basket(C, doc, maintenant)
    return out


def matchs_basket_radar(cf, maintenant):
    RV = _radar()
    mois = {(maintenant + dt.timedelta(days=d)).strftime('%Y-%m') for d in (-REGLE['ecarte_jours'] - 1, 0, 2)}
    return RV.matchs_basket([lire_json(cf, f'{PREFIXE_COTES_BASKET}{m}.json') or {} for m in sorted(mois)])


def matchs_tennis_radar(chemin):
    RV = _radar()
    with open(chemin, encoding='utf-8') as f:
        return RV.matchs_tennis(RV.utiles(f))


def passage(cf, S, maintenant, envoyer=None, journal_txt=print, prix=None):
    """Le passage complet : cases, candidats, figés, jugés, prix du basket (et du tennis si les courbes sont là),
    documents du site, message privé. `prix` : {sport: {id: match du radar}} (tests) ; sinon lu au coffre."""
    journal, etag = lire_journal(cf)
    C = apprendre(S)
    cands = tous_candidats(C, S, maintenant)
    nouveaux = choisir(a_montrer(journal, maintenant), cands)
    figes = figer(journal, nouveaux, maintenant)
    reels = ({m['uid']: m for m in (S['tennis_res'].get('matchs') or []) if m.get('uid')} if S.get('tennis_res') else None)
    suivis_b = [s for _, s in S.get('basket') or [] if s]
    basket = {k: v for s in suivis_b for k, v in s.items()} if suivis_b else None
    n_j, n_e = juger(journal, maintenant, tennis=reels, foot=S.get('foot_suivi'), basket=basket)
    tarifes, n_clv = [], 0
    for sport in ('basket', 'tennis'):
        try:
            M = (prix or {}).get(sport)
            if M is None and prix is None:
                if sport == 'basket':
                    M = matchs_basket_radar(cf, maintenant)
                elif os.path.exists(os.environ.get('CURVES', 'book_curves_live.jsonl')):
                    M = matchs_tennis_radar(os.environ.get('CURVES', 'book_curves_live.jsonl'))
            if M:
                t, k = noter_prix(journal, M, maintenant, sport)
                tarifes += t
                n_clv += k
        except Exception as e:  # noqa: BLE001 — les prix ne bloquent jamais la liste du site
            journal_txt(f'::warning::plus sûrs : prix {sport} non lus ({type(e).__name__})')
    journal['maj'] = _iso(maintenant)
    if figes or n_j or n_e or tarifes or n_clv or etag is None:
        journal = ecrire_journal(cf, journal, etag)
    V = publier(cf, journal, maintenant)
    texte = message(figes, tarifes, journal, sans_prix=('foot', 'pronostics autres que le vainqueur') if figes else (),
                    maintenant=maintenant)
    if texte and envoyer:
        envoyer(texte)
    B = V['jour']['bilan']
    par = {sp: sum(1 for x in un_par_match(cands) if x['sport'] == sp) for sp in SPORTS}   # journal public : des nombres
    journal_txt(f"plus sûrs : {len(C.t)} cases apprises ; matchs candidats — tennis {par['tennis']}, foot {par['foot']}, "
                f"basket {par['basket']} ; {len(figes)} figé(s), {n_j} jugé(s), {n_e} écarté(s), {len(tarifes)} prix, {n_clv} CLV ; "
                f"à l'affiche {len(V['jour']['liste'])} ; journal {B['figes']} figés, {B['n']} jugés")
    return V


def passage_prix(cf, M, maintenant, sport, envoyer=None, journal_txt=print):
    """Le passage des prix (tennis : lancé là où les courbes en direct viennent d'être écrites)."""
    journal, etag = lire_journal(cf)
    if etag is None:
        journal_txt('plus sûrs (prix) : pas encore de journal, rien fait')
        return None
    tarifes, n_clv = noter_prix(journal, M, maintenant, sport)
    if tarifes or n_clv:
        journal = ecrire_journal(cf, journal, etag)
    texte = message([], tarifes, journal, maintenant=maintenant)
    if texte and envoyer:
        envoyer(texte)
    journal_txt(f'plus sûrs (prix {sport}) : {len(M)} matchs lus, {len(tarifes)} prix noté(s), {n_clv} CLV')
    return texte


def _envoi(argv):
    if '--telegram' not in argv:
        return None
    import telegram_envoi as TE
    return lambda t: TE.envoyer(t, html=True)


def main(argv):
    cf = _coffre(argv)
    if cf is None:
        print('::warning::plus sûrs : coffre R2 indisponible, rien fait (rien n\'est montré sans être figé)')
        return 0
    maintenant = _utc(os.environ.get('SURS_MAINTENANT')) or dt.datetime.now(dt.timezone.utc)
    if '--prix' in argv:
        i = argv.index('--prix')
        sport = argv[i + 1] if i + 1 < len(argv) else 'tennis'
        if sport == 'tennis':
            chemin = os.environ.get('CURVES', 'book_curves_live.jsonl')
            if not os.path.exists(chemin):
                print('plus sûrs (prix tennis) : courbes en direct absentes, rien fait')
                return 0
            M = matchs_tennis_radar(chemin)
        elif sport == 'basket':
            M = matchs_basket_radar(cf, maintenant)
        else:
            print(f'plus sûrs : pas de prix relevé pour « {sport} »')
            return 0
        passage_prix(cf, M, maintenant, sport, _envoi(argv))
        return 0
    ignores = {argv[argv.index('--local') + 1]} if '--local' in argv else set()
    args = [a for a in argv[1:] if not a.startswith('--') and a not in ignores]
    racine = args[0] if args else RACINE
    passage(cf, sources(racine, cf), maintenant, _envoi(argv))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
