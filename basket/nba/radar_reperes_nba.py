#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/radar_reperes_nba.py — paquet 1043 (16/12/2026). LE RADAR PRIVÉ DES REPÈRES JOUEURS NBA.

LA DEMANDE (Lucas, 16/12/2026) : un radar privé qui, chaque jour, cherche tout seul les repères joueurs NBA du type de
l'appli MatchUp (pour un joueur et une statistique : réussite au-dessus d'un seuil sur la saison, les 5 / 10 / 20
derniers matchs, face à l'adversaire, contre ce style de défense), pour les mettre en valeur et gagner du temps.

100 % PRIVÉ : Telegram privé (TELEGRAM_CHAT_ID) et coffre R2 (prive/…) seulement. Rien sur le site public, rien dans le
dépôt. Le journal GitHub Actions est PUBLIC : ce script n'y écrit que des NOMBRES de repères — jamais un nom de joueur,
jamais un chiffre de joueur. Aucun conseil : un repère est une INFORMATION suivie, rien d'autre. NBA seulement (jamais
de tennis, jamais d'ITF). Aucun appel nouveau : tout est lu dans ce qui est déjà collecté et calculé.

RÈGLE ÉCRITE AVANT LE CODE (16/12/2026 — elle ne change plus ; son empreinte est gardée dans chaque repère figé)
=================================================================================================================
LE PIÈGE. Avec environ 300 joueurs × 5 statistiques × plusieurs fenêtres, des « 10 sur 10 » sortent chaque jour PAR
HASARD. Le radar NE CLASSE DONC PAS par taux de réussite. Il classe par ÉCART entre la PROJECTION de l'algo et le
SEUIL ; les séries (5 / 10 / 20 derniers matchs, saison, face à l'adversaire, style de défense) ne sont que du
CONTEXTE, et un repère n'est retenu que si la projection ET l'historique vont dans le même sens, avec un échantillon
suffisant.

  1. MATCHS : les matchs NBA à venir du document des prévisions (site/algo/nba.json au coffre, écrit par
     basket/nba/previsions_nba.py). Un match est examiné UNE SEULE FOIS, au premier passage où le document date de
     moins de 3 heures, où le match n'a pas commencé, et où
       - sa projection tient compte du rapport officiel des blessures de fin d'après-midi (« avec_absences ») ;
       - ou, à défaut (matchs de l'après-midi, rapport non transmis), il commence dans moins de 90 minutes.
  2. STATISTIQUES : points, rebonds, passes, points + rebonds + passes, tirs à 3 points réussis.
  3. PROJECTION : la valeur centrale des projections joueurs v2 en production (études 795 / 913 : « s » et « c » du
     document), avec sa fourchette « 8 fois sur 10 ». Seulement quand la valeur vient de l'algo (pas quand le
     document affiche la moyenne de la saison faute de mieux : il n'y aurait alors rien à mesurer).
  4. SEUIL : pour éviter la circularité (un seuil tiré de la projection ne mesurerait rien), le seuil est la MOYENNE DE
     LA SAISON du joueur, ramenée au demi-point (« x,5 ») le plus proche — ce que serait une ligne simple ; un seuil en
     « ,5 » n'est jamais égalé. CROCHET : si une vraie ligne est fournie un jour (champ `ligne`, lu dans
     prive/basket/radar/lignes.json : {"N:<id>": {"points": 24.5}}), elle REMPLACE le seuil ; rien d'autre ne change.
     AUCUN APPEL API ICI : depuis le paquet 1046, les vraies lignes de la référence sont relevées à part
     (scripts/cotes_basket.py, mode lignes_nba, 16 h 07 et 22 h 07 UTC) et seulement LUES ici, match par match.
  5. ÉCHANTILLON : au moins 20 matchs joués cette saison ET minutes stables : présent sur les 5 dernières feuilles de
     son équipe, pas annoncé incertain, et sur ses 10 derniers matchs une moyenne d'au moins 20 minutes avec un
     écart-type d'au plus 6 minutes.
  6. ÉCART : projection − seuil. SENS « plus » si la projection est au-dessus du seuil, « moins » si elle est en
     dessous. ÉCART RELATIF = écart / distance de la projection au bord de sa fourchette « 8 fois sur 10 » du côté du
     seuil (1 = le seuil est au bord de la fourchette). Il rend comparables des statistiques d'échelles différentes.
  7. RETENU si : écart relatif ≥ 0,25 ; écart absolu ≥ 1,5 (points), 1 (rebonds, passes), 2,5 (points + rebonds +
     passes), 0,5 (tirs à 3 points) ; ET l'historique va dans le même sens : « plus » = au-dessus du seuil plus d'une
     fois sur deux cette saison et au moins une fois sur deux sur les 10 derniers matchs ; « moins » = l'inverse.
  8. CLASSEMENT : par écart relatif décroissant, jamais par taux de réussite. Le message met en avant les 8 premiers
     (2 au plus par joueur) ; tous les retenus sont figés.
  9. FIGÉ à la détection dans le journal privé du coffre (prive/basket/radar/reperes_AAAA-MM.jsonl, une ligne par
     repère : joueur, statistique, seuil, projection, sens, contexte, empreinte de la règle). Une ligne figée n'est
     jamais modifiée ni retirée ; le jugement est une AUTRE ligne.
 10. JUGÉ après le match, sur la feuille de stats : « plus » réussi si le réel dépasse le seuil, « moins » réussi s'il
     reste en dessous ; égal au seuil (ligne entière) : compté à part ; joueur qui n'a pas joué ou match introuvable
     12 jours après : écarté (compté, dit).
 11. TÉMOIN : la moyenne d'une saison est tirée vers le haut par les gros matchs ; « sous sa moyenne » arrive donc plus
     d'une fois sur deux même sans rien savoir. Chaque jour, TOUS les cas examinés (échantillon suffisant, retenus ou
     non) sont figés avec leur seuil et jugés pareil : c'est le taux de base. Un bilan ne se lit que contre lui.
 12. BILAN par sens et par statistique : n, réussis, intervalle à 95 % (Wilson), témoin du même sens. RIEN n'est conclu
     avant 30 cas ; à partir de 30 : « au-dessus du témoin » si tout l'intervalle est au-dessus du taux du témoin,
     « en dessous du témoin » s'il est entièrement en dessous, « pas d'écart net » sinon. Sans vraie ligne ni prix,
     ce bilan dit si l'algo voit mieux que la moyenne de la saison — pas davantage.

1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il signifie » ; « les repères dont le
seuil est la moyenne de la saison font perdre en fiabilité ») — LA RÈGLE CI-DESSUS NE CHANGE PAS (même empreinte) et
aucune ligne du journal n'est touchée. Ce qui s'ajoute (basket/radar_clarte.py) :
  - chaque repère s'écrit en tête « Nom : moins de 2,5 passes · l'algo attend 1,2 passe (fourchette 0–3) », suivi du
    type de seuil (« seuil = vraie ligne » / « seuil = moyenne de la saison (pas de ligne) »), de 2 à 3 phrases tirées
    des données déjà là (minutes attendues, rendement par 36 minutes, défense par poste, rythme, lieu, absents, séries)
    et de « Contre le repère : … » ; les séries se lisent dans le sens du repère (« sous 2,5 : 4 des 5 derniers ») ;
  - les données de l'analyse sont notées à la détection dans le repère (clé « analyse », en plus) ; la ligne « témoin »
    note « cas_ligne » (cas dont le seuil est une vraie ligne) et son jugement « n_ligne » — les comptes « n » d'avant
    restent les mêmes ;
  - message et pages : les repères sur vraie ligne d'abord, puis la section « Seuil = moyenne (non vérifiable par la
    CLV) » (5 au plus dans le message, « + N autres sur la page admin ») ; classement par écart relatif dans chaque
    section ; bilan séparé par type de seuil (n, réussite, Wilson, témoin du même type, rien avant 30 cas).
RÈGLE DE BASCULE PRÉ-ENREGISTRÉE (19/12/2026, proposée, DÉSACTIVÉE — Lucas décide) : quand chaque groupe (vraie ligne,
moyenne) compte au moins 30 repères jugés et un témoin d'au moins 30 cas, si le groupe « vraie ligne » est au-dessus
de son témoin (borne basse de Wilson > témoin) alors que le groupe « moyenne » ne l'est pas (borne basse de Wilson ≤
témoin), la section « moyenne » est retirée du message Telegram (elle reste détectée, figée, jugée et sur la page).
Exécutable (basket/radar_clarte.py, BASCULE et bascule()) mais elle n'agit que si RADAR_BASCULE_MOYENNE=on (défaut off).

SOURCES (aucune nouvelle) : site/algo/nba.json au coffre — projections « s » / « c », fourchettes, présence sur les 5
dernières feuilles, incertains du rapport officiel, face-à-face (« h2h »), historique de la saison (« jeux », 40
matchs au plus), tables « au moins N » calibrées (questions_comp), défense par poste (basket/defense_postes.py,
« defense_postes » et poste du joueur) ; feuilles des matchs joués (« r ») pour juger. Avec --brut : l'historique
complet de la saison lu dans les feuilles collectées (basket/nba/brut/NBA<saison>.json.gz), pour que la moyenne reste
celle de TOUTE la saison après le 40e match.

SORTIES : un message sur le Telegram privé par passage qui examine des matchs (un par soir en général ; un de plus les
jours de matchs l'après-midi) ; la page de l'admin au coffre privé (prive/site/Tennis_Edge_Lab/radar_reperes_nba.html,
lue par /lab/radar_reperes_nba.html avec la clé) et le bilan (prive/basket/radar/bilan.json).

Usage : python basket/nba/radar_reperes_nba.py [--brut DOSSIER] [--local DOSSIER] [--sans-telegram]
        (--local : un dossier à la place du coffre R2, pour les essais)
"""
import datetime as dt
import gzip
import hashlib
import html
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..'))
import post_offerts as PO  # noqa: E402 — coffre, envoi au Telegram privé, mots interdits (aucune dépendance)

PAQUET = 1043
COMP = 'N'
CLE_DOC = 'site/algo/nba.json'
PREFIXE = 'prive/basket/radar/'
PREFIXE_JOURNAL = PREFIXE + 'reperes_'
CLE_LIGNES = PREFIXE + 'lignes.json'                 # crochet : de vraies lignes, un jour (absent : rien ne change)
CLE_BILAN = PREFIXE + 'bilan.json'
CLE_PAGE = 'prive/site/Tennis_Edge_Lab/radar_reperes_nba.html'
CLE_FICHE = 'site/algo/nba_fiche.json'               # 1083 : lu seulement (rythme, profils de l'adversaire)
CLE_SURCOUCHE = 'site/algo/nba_absents.json'         # 1083 : lu seulement (absents lus par le worker, paquet 1081)

REGLE = {
    'stats': ['points', 'rebonds', 'passes', 'pts_reb_pas', 't3_reussis'],
    'seuil': 'moyenne de la saison ramenée au demi-point x,5 ; une ligne fournie la remplace',
    'matchs_saison_min': 20,
    'presence': [5, 5],
    'minutes_fenetre': 10, 'minutes_moyenne_min': 20.0, 'minutes_ecart_type_max': 6.0,
    'ecart_relatif_min': 0.25,
    'ecart_min': {'points': 1.5, 'rebonds': 1.0, 'passes': 1.0, 'pts_reb_pas': 2.5, 't3_reussis': 0.5},
    'historique': 'plus : saison > 50 % et 10 derniers >= 50 % ; moins : saison < 50 % et 10 derniers <= 50 %',
    'document_frais_h': 3, 'avant_debut_min': 90,
    'montres': 8, 'montres_par_joueur': 2,
    'jugement_jours_max': 12, 'conclusion_min': 30,
}
STATS = tuple(REGLE['stats'])
LIBELLES = {'points': 'points', 'rebonds': 'rebonds', 'passes': 'passes', 'pts_reb_pas': 'pts+reb+pas',
            't3_reussis': 'tirs à 3 pts'}
NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
IX = {s: i for i, s in enumerate(NOMS18)}
# feuille ESPN brute : [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, …]
BRUT = {'minutes': 3, 'points': 4, 't3_reussis': 7, 'rebonds': 13, 'passes': 14}
FEUILLE_MIN = 10                                    # joueurs au moins sur une feuille pour juger un match
TIERS = ('concède peu', 'dans la moyenne', 'concède beaucoup')
# aucun conseil, aucun prix : ces mots n'ont rien à faire dans le message (en plus de ceux du basket public)
MOTS_CONSEIL = ('à jouer', 'jouer', 'jouez', 'sûr', 'sûre', 'conseil', 'conseils', 'banco', 'coup sûr')


def empreinte(regle=None):
    return hashlib.sha256(json.dumps(regle or REGLE, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ outils
def _dt(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def _nombre(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fr(x, n=1):
    """12.5 → « 12,5 » ; 12.0 → « 12 »."""
    t = f'{float(x):.{n}f}'
    if '.' in t:
        t = t.rstrip('0').rstrip('.')
    return t.replace('.', ',')


def valeur(v18, stat):
    """La statistique lue dans les 18 valeurs d'une feuille (ordre de l'Europe) ; None si elle manque."""
    try:
        if stat == 'pts_reb_pas':
            return float(v18[IX['points']]) + float(v18[IX['rebonds']]) + float(v18[IX['passes']])
        return float(v18[IX[stat]])
    except (TypeError, ValueError, IndexError):
        return None


def seuil_de(moyenne, ligne=None):
    """(seuil, source). La moyenne de la saison ramenée au demi-point « x,5 » le plus proche (jamais égalé) ; une vraie
    ligne, si elle est fournie, la remplace telle quelle (crochet)."""
    if _nombre(ligne) and ligne > 0:
        return float(ligne), 'ligne'
    return math.floor(float(moyenne)) + 0.5, 'moyenne_saison'


def wilson(k, n, z=1.96):
    """Intervalle de Wilson à 95 % d'une proportion (bas, haut), en fractions."""
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    c, e = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - e), min(1.0, c + e)


def p_au_moins(Q, centre, n):
    """Le % « au moins n » des tables calibrées du document (même lecture que la page : loi empirique, 764 / 918)."""
    try:
        loi, T = Q['loi'], Q['table']
        n = int(math.ceil(n))
        if n <= 0:
            return 1.0
        v = lambda t, c: (t[c] if c < len(t) else 0.0)   # noqa: E731

        def lire(c):
            if centre <= T[0][0]:
                return v(T[0], c)
            for a, b in zip(T, T[1:]):
                if centre <= b[0]:
                    return v(a, c) + (v(b, c) - v(a, c)) * (centre - a[0]) / (b[0] - a[0])
            return v(T[-1], c)
        if loi == 'empirique' or (loi == 'empirique_decalee' and centre <= T[-1][0]):
            return min(1.0, max(0.0, lire(n)))
        if loi == 'empirique_decalee':
            L = T[-1]
            S = lambda t: 1.0 if t <= 0 else (L[t] if t < len(L) else 0.0)   # noqa: E731
            x = n - (centre - L[0])
            hi = int(math.ceil(x))
            f = min(1.0, max(0.0, hi - x))
            return min(1.0, max(0.0, S(hi) * (1 - f) + S(hi - 1) * f))
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        pass
    return None


# ------------------------------------------------------------------------------------------------ historique
def historique_doc(doc):
    """{id du joueur: [(jour, adversaire, 18 valeurs)]} du plus récent au plus ancien — les « jeux » du document (40
    matchs au plus), seulement les matchs où le joueur a joué."""
    out = {}
    for pid, j in (doc.get('joueurs') or {}).items():
        L = []
        for x in j.get('jeux') or []:
            v = list(x[3:])
            if (valeur(v, 'minutes') or 0) > 0:
                L.append((str(x[0]), str(x[1]), v))
        out[pid] = L
    return out


def historique_brut(dossier, saison):
    """Le même historique, sur TOUTE la saison, lu dans les feuilles déjà collectées (basket/nba/brut). {} si le fichier
    manque ou est illisible (le document sert alors seul)."""
    try:
        with gzip.open(os.path.join(dossier, f'NBA{saison}.json.gz'), 'rt', encoding='utf-8') as f:
            M = (json.load(f) or {}).get('matchs') or {}
    except (OSError, ValueError, EOFError):
        return {}
    out = {}
    for m in M.values():
        try:
            if m.get('pd') is None or m.get('etoiles') or not m.get('joueurs') or not m.get('date'):
                continue
            jour = _dt(m['date'])
            jour = PO_ny(jour).date().isoformat()
            for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
                for j in m['joueurs'].get(code) or []:
                    if not (j[BRUT['minutes']] or 0) > 0:
                        continue
                    v = [None] * 18
                    for s, c in BRUT.items():
                        v[IX[s]] = j[c]
                    out.setdefault(f'{COMP}:{j[0]}', []).append((jour, adv, v))
        except (KeyError, TypeError, IndexError, AttributeError):
            continue
    for L in out.values():
        L.sort(key=lambda x: x[0], reverse=True)
    return out


def PO_ny(d):
    from zoneinfo import ZoneInfo
    return d.astimezone(ZoneInfo('America/New_York'))


def minutes_stables(H, joueur, regle=REGLE):
    """Règle 5 : assez de matchs cette saison, présent sur les dernières feuilles de l'équipe, pas incertain, minutes
    régulières sur les 10 derniers matchs."""
    if len(H) < regle['matchs_saison_min'] or joueur.get('incertain'):
        return False
    if list(joueur.get('presence') or []) != list(regle['presence']):
        return False
    mi = [valeur(v, 'minutes') for _, _, v in H[:regle['minutes_fenetre']]]
    if len(mi) < regle['minutes_fenetre'] or any(x is None for x in mi):
        return False
    moy = sum(mi) / len(mi)
    et = math.sqrt(sum((x - moy) ** 2 for x in mi) / len(mi))
    return moy >= regle['minutes_moyenne_min'] and et <= regle['minutes_ecart_type_max']


def serie(vals, seuil):
    """[au-dessus du seuil, matchs]."""
    return [sum(1 for x in vals if x > seuil), len(vals)]


def projection_de(joueur, stat):
    """(valeur centrale, bas 80, haut 80) de l'algo pour ce joueur, ou None (pas de projection, ou moyenne de saison)."""
    x = ((joueur.get('c') or {}) if stat == 'pts_reb_pas' else (joueur.get('s') or {})).get(stat)
    if not (isinstance(x, (list, tuple)) and len(x) >= 4 and all(_nombre(v) for v in x[:4]) and x[3] == 1):
        return None
    return float(x[0]), float(x[1]), float(x[2])


def defense(doc, pid, adv, stat):
    """Contexte « style de défense » (descriptif, basket/defense_postes.py) : ce que l'adversaire concède au groupe de
    poste du joueur — moyenne, rang, nombre d'équipes classées, tiers (0 concède peu … 2 concède beaucoup) — et les
    équipes du même tiers. None si le poste ou le classement manque."""
    D = (doc.get('defense_postes') or {}).get(COMP) or {}
    g = ((doc.get('joueurs') or {}).get(pid) or {}).get('poste')
    E = D.get('equipes') or {}
    try:
        moy, rang = E[adv][g][stat]
        n = int(D.get('n_equipes') or len(E))
        tiers = lambda r: min(2, (r - 1) * 3 // n)   # noqa: E731
        t = tiers(rang)
        return {'groupe': g, 'moyenne': moy, 'rang': rang, 'equipes': n, 'tiers': t,
                'memes': sorted(c for c, x in E.items() if g in x and stat in x[g] and tiers(x[g][stat][1]) == t)}
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def lignes_du_match(vraies, m, ecart_h=3):
    """1046 — les vraies lignes (scripts/cotes_basket.py lignes_nba) relevées pour CE match : l'heure de début notée avec
    la ligne doit tomber à moins de ecart_h heures de celle du match (jamais la ligne d'un autre soir)."""
    d = _dt(m.get('debut'))
    out = {}
    for pid, v in (vraies or {}).items():
        if pid == '_meta' or not isinstance(v, dict):
            continue
        dv = _dt(v.get('debut'))
        if d is not None and dv is not None and abs((dv - d).total_seconds()) <= ecart_h * 3600:
            out[pid] = v
    return out


# ------------------------------------------------------------------------------------------------ détection
def examiner(doc, m, H, lignes=None, regle=REGLE):
    """Les cas d'UN match à venir : (examinés, retenus). Un cas examiné = joueur à l'échantillon suffisant × statistique
    projetée par l'algo, avec son seuil ; un retenu = un repère complet (règles 6 et 7), non classé."""
    examines, retenus = [], []
    for camp, autre in (('dom', 'ext'), ('ext', 'dom')):
        adv = (m.get(autre) or {}).get('code')
        for j in (m.get('joueurs') or {}).get(camp) or []:
            pid = j.get('id')
            h = H.get(pid) or []
            if not pid or not j.get('nom') or not minutes_stables(h, j, regle):
                continue
            for stat in STATS:
                pr = projection_de(j, stat)
                vals = [valeur(v, stat) for _, _, v in h]
                if pr is None or any(x is None for x in vals):
                    continue
                proj, bas, haut = pr
                moyenne = sum(vals) / len(vals)
                ligne = ((lignes or {}).get(pid) or {}).get(stat)
                seuil, source = seuil_de(moyenne, ligne)
                examines.append([pid, stat, seuil])
                ecart = proj - seuil
                sens = 'plus' if ecart > 0 else 'moins'
                marge = (proj - bas) if sens == 'plus' else (haut - proj)
                if ecart == 0 or marge <= 0:
                    continue
                rel = abs(ecart) / marge
                S, D10 = serie(vals, seuil), serie(vals[:10], seuil)
                ts, t10 = S[0] / S[1], D10[0] / D10[1]
                accord = (ts > 0.5 and t10 >= 0.5) if sens == 'plus' else (ts < 0.5 and t10 <= 0.5)
                if rel < regle['ecart_relatif_min'] or abs(ecart) < regle['ecart_min'][stat] or not accord:
                    continue
                ctx = {'saison': S, 'd5': serie(vals[:5], seuil), 'd10': D10,
                       'd20': serie(vals[:20], seuil) if len(vals) >= 20 else None,
                       'face': serie([x for x in (valeur(r[2:], stat) for r in j.get('h2h') or []) if x is not None], seuil)}
                d = defense(doc, pid, adv, stat)
                if d:
                    memes = set(d.pop('memes'))
                    d['serie'] = serie([x for (_, a, _), x in zip(h, vals) if a in memes], seuil)
                    ctx['defense'] = d
                Q = ((doc.get('questions_comp') or {}).get(COMP) or {}).get(stat)
                p = p_au_moins(Q, proj, math.floor(seuil) + 1) if Q else None
                if p is not None:
                    ctx['au_dessus_pct'] = round(100 * p, 1)     # table « au moins N » calibrée (information)
                retenus.append({
                    'type': 'repere', 'id': f"{m['id']}|{pid}|{stat}", 'jour': m.get('date'), 'match': m['id'],
                    'debut': m.get('debut'), 'joueur': pid, 'nom': j['nom'], 'equipe': (m.get(camp) or {}).get('code'),
                    'adversaire': adv, 'stat': stat, 'seuil': seuil, 'source_seuil': source,
                    'ligne': float(ligne) if source == 'ligne' else None, 'moyenne': round(moyenne, 2),
                    'matchs': len(vals), 'projection': proj, 'bas80': bas, 'haut80': haut, 'sens': sens,
                    'ecart': round(ecart, 2), 'ecart_relatif': round(rel, 3), 'contexte': ctx})
    return examines, retenus


def classer(R, regle=REGLE):
    """Règle 8 : par écart relatif décroissant (jamais par taux de réussite) ; rang ; « montre » pour les premiers, 2 au
    plus par joueur."""
    R = sorted(R, key=lambda r: (-r['ecart_relatif'], -abs(r['ecart']), r['id']))
    vus, n = {}, 0
    for k, r in enumerate(R):
        r['rang'] = k + 1
        ok = n < regle['montres'] and vus.get(r['joueur'], 0) < regle['montres_par_joueur']
        r['montre'] = bool(ok)
        if ok:
            n += 1
            vus[r['joueur']] = vus.get(r['joueur'], 0) + 1
    return R


def a_examiner(doc, maintenant, deja, regle=REGLE):
    """Règle 1 : les matchs à venir à examiner à ce passage (jamais un match déjà au journal)."""
    g = _dt(doc.get('genere_le'))
    if g is None or not dt.timedelta(minutes=-5) <= maintenant - g <= dt.timedelta(hours=regle['document_frais_h']):
        return []                                             # document absent, daté du futur ou trop vieux : on attend
    out = []
    for m in doc.get('matchs') or []:
        d = _dt(m.get('debut'))
        if m.get('comp') != COMP or m.get('statut') != 'a_venir' or not m.get('id') or m['id'] in deja or d is None or d <= maintenant:
            continue
        if m.get('avec_absences') or d - maintenant <= dt.timedelta(minutes=regle['avant_debut_min']):
            out.append(m)
    return sorted(out, key=lambda m: (m['debut'], m['id']))


# ------------------------------------------------------------------------------------------------ jugement
def reels(doc):
    """{id du match terminé: {id du joueur: 18 valeurs}} — les feuilles des matchs joués du document."""
    out = {}
    for m in doc.get('matchs') or []:
        if m.get('statut') != 'termine' or m.get('comp') != COMP:
            continue
        F = {j['id']: j['r'] for c in ('dom', 'ext') for j in (m.get('joueurs') or {}).get(c) or []
             if j.get('id') and j.get('r')}
        if len(F) >= FEUILLE_MIN:                             # feuille pas encore collectée : on attend, on n'écarte pas
            out[m['id']] = F
    return out


def issue_de(sens, seuil, reel):
    if reel == seuil:
        return 'egal'
    return 'reussi' if (reel > seuil) == (sens == 'plus') else 'manque'


def juger(lignes, doc, maintenant, regle=REGLE):
    """Les lignes de jugement à AJOUTER (repères et témoins pas encore jugés dont le match est terminé, ou trop vieux)."""
    R = reels(doc)
    faits = {l['id'] for l in lignes if l.get('type') in ('jugement', 'temoin_juge')}
    quand = maintenant.isoformat(timespec='seconds')
    out = []
    for l in lignes:
        if l.get('id') in faits or l.get('type') not in ('repere', 'temoin'):
            continue
        F = R.get(l.get('match'))
        vieux = False
        try:
            vieux = (PO_ny(maintenant).date() - dt.date.fromisoformat(str(l.get('jour')))).days > regle['jugement_jours_max']
        except ValueError:
            pass
        if l['type'] == 'repere':
            if F is not None:
                x = valeur(F.get(l['joueur']) or [], l['stat']) if (valeur(F.get(l['joueur']) or [], 'minutes') or 0) > 0 else None
                out.append({'type': 'jugement', 'id': l['id'], 'juge_le': quand, 'reel': x,
                            'issue': 'ecarte' if x is None else issue_de(l['sens'], l['seuil'], x),
                            **({'raison': "n'a pas joué"} if x is None else {})})
            elif vieux:
                out.append({'type': 'jugement', 'id': l['id'], 'juge_le': quand, 'reel': None, 'issue': 'ecarte',
                            'raison': 'match introuvable'})
        else:
            if F is not None:
                n, nl = {}, {}
                typees = {(p_, s_) for p_, s_ in l.get('cas_ligne') or []}     # 1083 : cas dont le seuil est une vraie ligne
                for pid, stat, seuil in l.get('cas') or []:
                    v = F.get(pid) or []
                    x = valeur(v, stat) if (valeur(v, 'minutes') or 0) > 0 else None
                    if x is not None:
                        i = 0 if x > seuil else 1 if x < seuil else 2
                        n.setdefault(stat, [0, 0, 0])[i] += 1
                        if (pid, stat) in typees:
                            nl.setdefault(stat, [0, 0, 0])[i] += 1
                tj = {'type': 'temoin_juge', 'id': l['id'], 'juge_le': quand, 'n': n}
                if 'cas_ligne' in l:                                          # 1083 : le témoin par type de seuil
                    tj['n_ligne'] = nl
                out.append(tj)
            elif vieux:
                out.append({'type': 'temoin_juge', 'id': l['id'], 'juge_le': quand, 'n': {}, 'raison': 'match introuvable'})
    return out


# ------------------------------------------------------------------------------------------------ bilan
def verdict(k, n, taux_temoin, n_temoin, regle=REGLE):
    """Règle 12 : rien avant 30 cas (ni sans témoin de 30 cas) ; ensuite l'intervalle de Wilson contre le témoin."""
    if n < regle['conclusion_min'] or n_temoin < regle['conclusion_min'] or taux_temoin is None:
        return f"rien n'est conclu (moins de {regle['conclusion_min']} cas)"
    bas, haut = wilson(k, n)
    if bas > taux_temoin:
        return 'au-dessus du témoin'
    if haut < taux_temoin:
        return 'en dessous du témoin'
    return "pas d'écart net"


def bilan(lignes, regle=REGLE):
    """{figes, juges, ecartes, egaux, cases: [{sens, stat (ou « toutes »), montres, n, reussis, taux, ic, temoin, …}]}."""
    J = {l['id']: l for l in lignes if l.get('type') == 'jugement'}
    T = {}                                                   # témoin : {stat: [au-dessus, au-dessous, égal]}
    for l in lignes:
        if l.get('type') == 'temoin_juge':
            for s, c in (l.get('n') or {}).items():
                t = T.setdefault(s, [0, 0, 0])
                for i in range(3):
                    t[i] += c[i]
    T['toutes'] = [sum(t[i] for t in T.values()) for i in range(3)]
    R = [l for l in lignes if l.get('type') == 'repere']
    out = {'figes': len(R), 'juges': 0, 'ecartes': 0, 'egaux': 0, 'en_attente': 0, 'cases': []}
    acc = {}
    for r in R:
        j = J.get(r['id'])
        if not j:
            out['en_attente'] += 1
            continue
        if j['issue'] in ('ecarte', 'egal'):
            out['ecartes' if j['issue'] == 'ecarte' else 'egaux'] += 1
            continue
        out['juges'] += 1
        for cle in ((r['sens'], 'toutes', False), (r['sens'], r['stat'], False)) + (((r['sens'], 'toutes', True),) if r.get('montre') else ()):
            a = acc.setdefault(cle, [0, 0])
            a[0] += int(j['issue'] == 'reussi')
            a[1] += 1
    ordre = ['toutes'] + list(STATS)
    for (sens, stat, montres), (k, n) in sorted(acc.items(), key=lambda x: (x[0][0] != 'plus', x[0][2], ordre.index(x[0][1]))):
        t = T.get(stat) or [0, 0, 0]
        nt = t[0] + t[1]
        tt = (t[0] if sens == 'plus' else t[1]) / nt if nt else None
        bas, haut = wilson(k, n)
        out['cases'].append({'sens': sens, 'stat': stat, 'montres': montres, 'n': n, 'reussis': k,
                             'taux': round(100 * k / n, 1), 'ic': [round(100 * bas, 1), round(100 * haut, 1)],
                             'temoin': None if tt is None else round(100 * tt, 1), 'temoin_n': nt,
                             'verdict': verdict(k, n, tt, nt, regle)})
    return out


# ------------------------------------------------------------------------------------------------ textes
def _serie(x):
    return f'{x[0]}/{x[1]}' if x and x[1] else '—'


def _RC():
    """1083 : les phrases et le bilan par type de seuil (basket/radar_clarte.py), importés au besoin seulement (le
    relevé des lignes, scripts/cotes_basket.py, lit ce module sans le reste du dossier basket)."""
    import radar_clarte
    return radar_clarte


def ligne_repere(r):
    """1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il signifie ») : un repère en
    quelques lignes — tête, type de seuil, analyse, ce qui va contre, séries dans le sens du repère, nombres."""
    return _RC().bloc_texte(r)


def ligne_repere_1043(r):
    """Un repère en deux lignes (Telegram privé, page de l'admin) — l'écriture d'avant 1083, gardée pour mémoire."""
    c = r['contexte']
    fleche = '▲' if r['sens'] == 'plus' else '▼'
    mot = 'au-dessus' if r['sens'] == 'plus' else 'en dessous'
    seuil = f"seuil {fr(r['seuil'])}" + (' (ligne)' if r.get('source_seuil') == 'ligne' else f" (moyenne {fr(r['moyenne'])})")
    t = (f"{fleche} {r['nom']} ({r['equipe']} – {r['adversaire']}) · {LIBELLES[r['stat']]}\n"
         f"   projection {fr(r['projection'])} · {seuil} · {mot} de {fr(abs(r['ecart']))} "
         f"(écart relatif {fr(r['ecart_relatif'], 2)}) · fourchette {fr(r['bas80'])}–{fr(r['haut80'])}\n"
         f"   au-dessus du seuil : saison {_serie(c['saison'])} · 5 derniers {_serie(c['d5'])} · 10 derniers {_serie(c['d10'])}"
         + (f" · 20 derniers {_serie(c['d20'])}" if c.get('d20') else '')
         + (f" · face à l'adversaire {_serie(c['face'])}" if c.get('face') and c['face'][1] else ''))
    d = c.get('defense')
    if d:
        t += (f"\n   défense adverse : {d['rang']}e sur {d['equipes']} ({TIERS[d['tiers']]}) · contre ce type de défense "
              f"{_serie(d['serie'])}")
    if c.get('au_dessus_pct') is not None:
        t += f"\n   table « au moins {int(math.floor(r['seuil']) + 1)} » : {fr(c['au_dessus_pct'], 0)} %"
    return t


def lignes_bilan(B):
    out = []
    for c in B['cases']:
        qui = ('mis en avant' if c['montres'] else 'tous') if c['stat'] == 'toutes' else LIBELLES[c['stat']]
        tem = '—' if c['temoin'] is None else f"{fr(c['temoin'], 0)} % (n = {c['temoin_n']})"
        out.append(f"{'▲ plus' if c['sens'] == 'plus' else '▼ moins'} · {qui} : {c['reussis']}/{c['n']} "
                   f"({fr(c['taux'], 0)} %, intervalle {fr(c['ic'][0], 0)}–{fr(c['ic'][1], 0)} %) · témoin {tem} · {c['verdict']}")
    return out


def message(nouveaux, n_examines, n_matchs, juges, B, maintenant, BS=None, bascule=None):
    """Le message du Telegram privé : les repères (1083 : vraie ligne d'abord, puis la section « moyenne », 5 au plus),
    les jugements du passage, le bilan par type de seuil."""
    RC = _RC()
    n_l = sum(1 for r in nouveaux if RC.est_ligne(r))
    L = [f"🏀 Radar des repères NBA · {maintenant.astimezone(PO.PARIS).strftime('%d/%m %H:%M')}",
         f"{n_matchs} match(s) examiné(s), {n_examines} cas, {len(nouveaux)} repère(s) retenu(s) : {n_l} sur vraie ligne, "
         f"{len(nouveaux) - n_l} sur moyenne de la saison. Information seulement : classés par écart entre la projection "
         "de l'algo et le seuil dans chaque section, les séries ne sont que du contexte.", '']
    L += RC.sections_telegram(nouveaux, bascule) or ['Aucun repère retenu à ce passage.', '']
    if juges:
        ok = sum(1 for _, j in juges if j['issue'] == 'reussi')
        ko = sum(1 for _, j in juges if j['issue'] == 'manque')
        L.append(f"Jugés depuis le dernier passage : {ok} dans le sens du repère, {ko} contre, {len(juges) - ok - ko} écarté(s) ou égal(aux).")
        for r, j in [x for x in juges if x[0].get('montre')][:12]:
            signe = {'reussi': '✅', 'manque': '❌'}.get(j['issue'], '➖')
            reel = '—' if j.get('reel') is None else fr(j['reel'])
            L.append(f"{signe} {r['nom']} · {LIBELLES[r['stat']]} {'▲' if r['sens'] == 'plus' else '▼'} {fr(r['seuil'])} → {reel}")
        L.append('')
    L.append(f"Bilan : {B['figes']} figés, {B['juges']} jugés, {B['ecartes']} écartés, {B['en_attente']} en attente.")
    if BS is not None:                                       # 1083 : séparé par type de seuil
        L += RC.lignes_bilan_seuil(BS)
        if bascule:
            L.append(bascule['texte'])
    else:
        L += lignes_bilan(B) or [f"Rien n'est conclu avant {REGLE['conclusion_min']} cas."]
    L.append("Le témoin = tous les cas examinés du même type de seuil, retenus ou non (taux de base du même sens). "
             f"Rien n'est conclu avant {REGLE['conclusion_min']} cas.")
    return '\n'.join(L).strip()


def mots_interdits(texte, noms=()):
    """Les mots de conseil ou de prix trouvés dans le texte, hors noms de joueurs (liste vide : le message peut partir)."""
    import re
    t = texte or ''
    for n in sorted(set(noms), key=len, reverse=True):
        t = t.replace(n, '')
    motif = re.compile(r'(?<![\wÀ-ÿ])(' + '|'.join(re.escape(m) for m in PO.MOTS_INTERDITS + MOTS_CONSEIL) + r')(?![\wÀ-ÿ])', re.I)
    return sorted({m.group(1).lower() for m in motif.finditer(t)})


def page_admin(lignes, B, maintenant, BS=None, bascule=None):
    """La page de l'admin (coffre privé, lue dans le Lab) : le bilan, puis les repères des 14 derniers jours — 1083 :
    vraie ligne d'abord, puis la section repliée « Seuil = moyenne (non vérifiable par la CLV) » ; bilan par type."""
    e = html.escape
    RC = _RC()
    J = {l['id']: l for l in lignes if l.get('type') == 'jugement'}
    limite = (PO_ny(maintenant).date() - dt.timedelta(days=14)).isoformat()
    R = [l for l in lignes if l.get('type') == 'repere' and str(l.get('jour')) >= limite]

    def blocs(S):
        out = []
        for r in sorted(S, key=lambda r: (str(r.get('jour')), r.get('ecart_relatif') or 0), reverse=True):
            j = J.get(r['id'])
            etat = 'en attente' if not j else {'reussi': '✅ dans le sens du repère', 'manque': '❌ contre', 'egal': '➖ égal au seuil',
                                               'ecarte': '➖ écarté'}[j['issue']] + ('' if j.get('reel') is None else f" · réel {fr(j['reel'])}")
            out.append(f"<div class=\"r{'' if r.get('montre') else ' a'}\"><b>{e(str(r.get('jour')))} · n° {r.get('rang', '?')}</b> — {e(etat)}"
                       f"<pre>{e(ligne_repere(r))}</pre></div>")
        return ''.join(out)
    Li, Mo = RC.sections(R)
    bs = BS if BS is not None else RC.bilan_par_seuil(lignes)
    bil = ''.join(f'<li>{e(x)}</li>' for x in RC.lignes_bilan_seuil(bs)) + (f'<li>{e(bascule["texte"])}</li>' if bascule else '')
    bil += '<li><details><summary>Tous types confondus, par sens et par statistique</summary><ul>' + (
        ''.join(f'<li>{e(x)}</li>' for x in lignes_bilan(B)) or f"<li>Rien n'est conclu avant {REGLE['conclusion_min']} cas.</li>") + '</ul></details></li>'
    corps = (f'<h3>Seuil = vraie ligne ({len(Li)})</h3>' + (blocs(Li) or '<p>Aucun repère sur vraie ligne.</p>')
             + f'<details{"" if Li else " open"}><summary>Seuil = moyenne (non vérifiable par la CLV) ({len(Mo)})</summary>'
             + (blocs(Mo) or '<p>Aucun repère sur moyenne.</p>') + '</details>') if R else ''
    return ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Radar des repères NBA (privé)</title>'
            '<style>body{font:15px/1.45 system-ui,sans-serif;margin:16px;max-width:860px;background:#0f1419;color:#e6e9ee}'
            'pre{white-space:pre-wrap;margin:6px 0 0;font:13px/1.4 ui-monospace,monospace}.r{border:1px solid #2a3340;'
            'border-radius:8px;padding:10px;margin:10px 0}.a{opacity:.7}h1{font-size:20px}p,li{color:#b9c1cc}'
            'summary{cursor:pointer;font-weight:600}</style></head><body>'
            f'<h1>Radar des repères NBA — privé</h1><p>Mis à jour le {e(maintenant.astimezone(PO.PARIS).strftime("%d/%m/%Y %H:%M"))} '
            f'(heure de Paris) · règle {e(empreinte())} (paquet {PAQUET}). Information seulement : classement par écart entre la '
            'projection de l\'algo et le seuil ; les séries ne sont que du contexte ; le témoin est le taux de base de tous les cas examinés.</p>'
            f"<h2>Bilan</h2><p>{B['figes']} figés · {B['juges']} jugés · {B['ecartes']} écartés · {B['egaux']} égaux · {B['en_attente']} en attente</p>"
            f'<ul>{bil}</ul><h2>Repères des 14 derniers jours</h2>{corps or "<p>Aucun repère.</p>"}</body></html>')


# ------------------------------------------------------------------------------------------------ coffre
class Dossier:
    """Un dossier à la place du coffre R2 (essais, --local) : mêmes méthodes que scripts/r2_io."""

    def __init__(self, racine):
        self.racine = racine

    def _p(self, cle):
        return os.path.join(self.racine, *cle.split('/'))

    def get(self, cle):
        try:
            with open(self._p(cle), 'rb') as f:
                return f.read()
        except OSError:
            return None

    def get_with_etag(self, cle):
        d = self.get(cle)
        return None if d is None else (d, hashlib.md5(d).hexdigest())

    def put(self, cle, data, **_):
        os.makedirs(os.path.dirname(self._p(cle)), exist_ok=True)
        with open(self._p(cle), 'wb') as f:
            f.write(data)

    def list(self, prefixe):
        out = []
        for d, _, F in os.walk(self.racine):
            for f in F:
                k = os.path.relpath(os.path.join(d, f), self.racine).replace(os.sep, '/')
                if k.startswith(prefixe):
                    out.append((k, os.path.getsize(os.path.join(d, f))))
        return sorted(out)


def cle_journal(jour):
    return f'{PREFIXE_JOURNAL}{str(jour)[:7]}.jsonl'


def lire_journal(cf):
    """({clé: (lignes, etag)}, toutes les lignes). Un fichier illisible arrête tout (jamais écrasé)."""
    F, tout = {}, []
    for cle, _ in sorted(cf.list(PREFIXE_JOURNAL)):
        if not cle.endswith('.jsonl'):
            continue
        g = cf.get_with_etag(cle)
        if not g:
            continue
        try:
            L = [json.loads(x) for x in g[0].decode('utf-8').splitlines() if x.strip()]
        except ValueError:
            raise SystemExit('::error::radar des repères NBA : journal du coffre illisible — rien écrit (jamais écrasé)')
        F[cle] = (L, g[1])
        tout += L
    return F, tout


def ajouter_au_journal(cf, F, ajouts):
    """Ajoute des lignes À LA FIN des fichiers du mois (les lignes existantes sont réécrites telles quelles, octet pour
    octet) ; n'écrit que si le coffre n'a pas bougé depuis la lecture. ajouts : {clé: [lignes]}."""
    for cle, L in ajouts.items():
        if not L:
            continue
        anciennes, etag = F.get(cle, ([], None))
        g = cf.get_with_etag(cle)
        if (g[1] if g else None) != etag:
            raise SystemExit('::error::radar des repères NBA : journal du coffre modifié pendant le passage — rien écrit')
        avant = g[0] if g else b''
        if avant and not avant.endswith(b'\n'):
            avant += b'\n'
        data = avant + ''.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n' for x in L).encode('utf-8')
        if etag:
            cf.put(cle, data, if_match=etag, content_type='application/x-ndjson; charset=utf-8')
        else:
            cf.put(cle, data, create_only=True, content_type='application/x-ndjson; charset=utf-8')
        F[cle] = (anciennes + L, None)


def _json(cf, cle):
    try:
        d = json.loads(cf.get(cle) or b'{}')
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError):
        return {}


# ------------------------------------------------------------------------------------------------ passage
def passage(cf, maintenant=None, envoyer=None, journal=print, brut=None):
    """Un passage : juge ce qui peut l'être, examine les matchs prêts, fige, écrit le bilan et la page, envoie le
    message. Rend 'attente' (document absent), 'rien' (aucun match prêt, rien de jugé), 'juge', 'envoye', 'retenu'
    (mot interdit) ou 'echec' (envoi impossible). `journal` ne reçoit que des NOMBRES (journal public)."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    doc = _json(cf, CLE_DOC)
    if not doc.get('matchs'):
        journal('radar des repères NBA : prévisions NBA absentes du coffre, rien fait')
        return 'attente'
    F, lignes = lire_journal(cf)
    quand = maintenant.isoformat(timespec='seconds')
    ajouts = {}
    par_id = {l['id']: l for l in lignes if l.get('type') in ('repere', 'temoin')}
    # 1. juger (les matchs joués du document)
    J = juger(lignes, doc, maintenant)
    for j in J:
        ajouts.setdefault(cle_journal(par_id[j['id']].get('jour')), []).append(j)
    # 2. examiner les matchs prêts (une seule fois : un match qui a sa ligne « témoin » est fait)
    deja = {l.get('match') for l in lignes if l.get('type') == 'temoin'}
    prets = a_examiner(doc, maintenant, deja)
    nouveaux, n_examines = [], 0
    if prets:
        H = historique_doc(doc)
        if brut:
            H.update(historique_brut(brut, doc.get('saison')))
        vraies = _json(cf, CLE_LIGNES)
        fiche = _json(cf, CLE_FICHE)                          # 1083 : rythme et profils de l'adversaire (lus seulement)
        surcouche = (_json(cf, CLE_SURCOUCHE).get('matchs') or {})   # 1083 : absents lus ensuite par le worker (1081)
        E = empreinte()
        tous = []
        for m in prets:
            lm = lignes_du_match(vraies, m)                   # 1046 : vraies lignes de CE match seulement
            ex, ret = examiner(doc, m, H, lm)
            n_examines += len(ex)
            for r in ret:                                     # 1083 : les données de l'analyse, notées à la détection
                try:
                    r['analyse'] = _RC().donnees_analyse(doc, m, r, COMP, fiche, H, surcouche.get(m['id']))
                except Exception:  # noqa: BLE001 — une analyse impossible ne retient jamais un repère
                    r['analyse'] = {}
            tous += ret
            cas_ligne = [[p_, s_] for p_, s_, _ in ex if _nombre((lm.get(p_) or {}).get(s_)) and (lm.get(p_) or {}).get(s_) > 0]
            ajouts.setdefault(cle_journal(m.get('date')), []).append(
                {'type': 'temoin', 'id': f"temoin|{m['id']}", 'fige_le': quand, 'jour': m.get('date'), 'match': m['id'], 'cas': ex,
                 'cas_ligne': cas_ligne})                     # 1083 : le type de seuil de chaque cas (témoin par type)
        for r in classer(tous):
            if r['id'] in par_id:
                continue
            r.update(fige_le=quand, regle=E, paquet=PAQUET)
            nouveaux.append(r)
            ajouts.setdefault(cle_journal(r.get('jour')), []).append(r)
    if not ajouts:
        journal('radar des repères NBA : aucun match prêt, rien à juger')
        return 'rien'
    ajouter_au_journal(cf, F, ajouts)
    lignes = lignes + [x for L in ajouts.values() for x in L]
    B = bilan(lignes)
    BS = _RC().bilan_par_seuil(lignes)                        # 1083 : bilan par type de seuil, et la règle de bascule
    BA = _RC().bascule(BS)
    cf.put(CLE_BILAN, json.dumps({'maj': quand, 'paquet': PAQUET, 'regle': REGLE, 'empreinte': empreinte(), 'bilan': B,
                                  'bilan_par_seuil': BS, 'bascule': dict(BA, empreinte=_RC().empreinte_bascule())},
                                 ensure_ascii=False).encode('utf-8'), content_type='application/json; charset=utf-8')
    cf.put(CLE_PAGE, page_admin(lignes, B, maintenant, BS, BA).encode('utf-8'), content_type='text/html; charset=utf-8')
    n_j = sum(1 for j in J if j['type'] == 'jugement')
    bref = (f"radar des repères NBA : {len(prets)} match(s) examiné(s), {n_examines} cas, {len(nouveaux)} repère(s) figé(s), "
            f"{n_j} jugé(s) ; journal {B['figes']} figés, {B['juges']} jugés")
    if not prets:                                             # le message accompagne une détection, pas chaque jugement
        journal(bref)
        return 'juge'
    # les jugements écrits depuis la détection précédente (les passages qui jugent seulement n'envoient rien)
    avant = max((l['fige_le'] for l in lignes if l.get('type') == 'temoin' and str(l.get('fige_le') or '') < quand), default=None)
    juges = [(par_id[j['id']], j) for j in lignes
             if j.get('type') == 'jugement' and j['id'] in par_id and avant is not None and str(j.get('juge_le')) > avant]
    texte = message(nouveaux, n_examines, len(prets), juges, B, maintenant, BS, BA)
    if mots_interdits(texte, [r['nom'] for r, _ in juges] + _RC().noms_cites(nouveaux)):
        journal('::warning::radar des repères NBA : message retenu (mot interdit dans le texte)')
        journal(bref)
        return 'retenu'
    if envoyer is not None and not envoyer(texte):
        journal('::warning::radar des repères NBA : envoi Telegram impossible (les repères sont figés, voir la page privée)')
        journal(bref)
        return 'echec'
    journal(bref)
    return 'envoye'


def main(argv):
    args = argv[1:]
    brut = args[args.index('--brut') + 1] if '--brut' in args else None
    if '--local' in args:
        cf = Dossier(args[args.index('--local') + 1])
    else:
        cf = PO._coffre()
    if cf is None:
        print('::warning::radar des repères NBA : coffre R2 indisponible, rien fait')
        return 0
    try:
        passage(cf, envoyer=None if '--sans-telegram' in args else PO.envoyer_telegram, brut=brut)
    except SystemExit as x:
        print(x)
        return 1
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement, jamais son texte
        print(f'::warning::radar des repères NBA : erreur {type(x).__name__}, rien envoyé')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
