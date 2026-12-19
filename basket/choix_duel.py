#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/choix_duel.py — 1087 (19/12/2026, Lucas : « un réel duel », « que tu puisses choisir par rapport aux stats les
bons duels », puis l'EuroLeague « et le reste des matchs »). LE DUEL DE LA SOIRÉE, CHOISI D'APRÈS LES DONNÉES.

La vidéo « Duel » (basket/video_duel.py, paquets 1084-1086) rejoue le vrai jeu par jeu de deux joueurs. Ce module
choisit QUELS deux joueurs : il note chaque duel possible de la soirée et garde le meilleur, avec une phrase qui dit
pourquoi. Il ne rend rien : il écrit le choix (<sortie>/duel_choix.json) que video_duel.py lit (--choix).

RÈGLE DU CHOIX (écrite avant le code ; elle ne regarde que des faits : jeu par jeu, feuille finale, projections
publiées avant le match) :
  - SOIRÉE (heure de Paris) :
      nba    : la nuit NBA qui finit le matin du jour J — les matchs NBA dont le début + 12 h tombe le jour J
               (début entre J−1 12 h et J 12 h) ;
      europe : le soir du jour J — les matchs d'EuroLeague (E) et d'EuroCup (U) qui commencent le jour J ; après minuit
               (jusqu'à 6 h), J est encore la veille.
    Seuls les matchs TERMINÉS comptent (statut « termine » et feuille finale : video_duel.termine).
  - CANDIDATS : un duel = un joueur de chaque équipe (jamais deux coéquipiers). Pour chaque match, les 3 meilleurs
    marqueurs de chaque équipe d'après la feuille finale (au moins 8 points ; à égalité le plus de minutes) : au plus
    9 duels par match. --joueur1 / --joueur2 (fiche admin) : le duel doit contenir ce joueur.
  - GARDE-FOU : pour chaque duel, la somme des points du jeu par jeu doit égaler les points de la feuille finale pour
    les DEUX joueurs (video_duel.verifier_points) ; sinon le duel est écarté et on passe au suivant. Sans jeu par jeu
    lisible, tous les duels du match sont écartés.
  - CRITÈRES et points de la note (poids fixés ici, avant toute mesure) :
      A. total             0,5 par point marqué à eux deux (70 points → 35)
      B. gros total        le plus gros total des deux : +6 dès 30 points, +12 dès 40 (« 40+ »), +18 dès 50
      C. inattendu         1 par point au-dessus de sa projection de points PUBLIÉE avant le match (suivi figé :
                           video_duel.projection_publiee ; le plus grand écart des deux, plafond 15). Sans projection
                           publiée : 0 (jamais recalculée ici)
      D. serré OU renversé le plus fort des deux : duel serré = 8 − écart de points entre les deux (0 au-delà de 8) ;
                           renversement = +8 si le perdant du duel a mené le duel au moins la moitié du temps de jeu,
                           +4 dès un tiers
      E. série             0,6 par point de la plus longue série d'un des deux au-delà de 5 (série de 11-0 → 3,6 ;
                           plafond 8) ; une série = ses paniers d'affilée sans panier de l'autre (video_duel.series)
      F. décisif tardif    +10 si un des deux marque le PANIER DÉCISIF DU MATCH (celui après lequel le vainqueur du match
                           mène jusqu'au bout, lu dans le score du jeu par jeu) au 4e quart-temps ou en prolongation ;
                           sinon +6 si le panier décisif DU DUEL (video_duel.coup_decisif) tombe au 4e ou en prolongation
      G. match serré       +6 si l'écart final du match ≤ 5, +3 s'il est ≤ 10 ; +4 en prolongation
      H. notoriété         0,2 × (moyenne de points de la saison du joueur 1 + celle du joueur 2) (28 + 22 → 10) ;
                           approchée sans jugement : la moyenne de ses matchs terminés présents dans les fichiers du
                           site (au moins 3, ce match exclu), sinon la valeur de saison de sa ligne de ce match
                           (s.points, calculée avant le match), sinon 0
      Pénalités :
      P1. sens unique      −10 si l'écart final du match ≥ 20, −5 s'il est ≥ 15
      P2. garbage time     −20 × la part des points des deux marqués au 4e quart-temps ou en prolongation alors que le
                           match avait au moins 20 points d'écart
    NOTE = A + B + C + D + E + F + G + H − P1 − P2 (arrondie au dixième). Le duel retenu est celui de plus forte note ;
    à égalité : le plus de points à eux deux, puis l'identifiant du match, puis les identifiants des joueurs.
  - POURQUOI CE DUEL (une phrase) : les 3 critères qui rapportent le plus (A ne compte que pour ce qu'il dépasse
    60 points à eux deux, H jamais), dits en mots dans l'ordre B, C, F, E, D, G, A :
    « Pourquoi ce duel : 42 points de Dončić, 10,5 au-dessus de sa projection, décisif à 3:15 du 4e. »
    (F : « décisif » quand le panier décisif du match est aussi celui du duel — le gel d'image de la vidéo — sinon
    « panier de la victoire » ; un joueur n'est nommé que si le morceau précédent ne parlait pas déjà de lui.)
    Elle passe le garde-fou des textes (video_duel.mots_refuses : aucun %, prix, conseil ni mot interdit).
  - UNE FOIS PAR SOIRÉE ET PAR COMPÉTITION (nba, europe) : état au coffre (prive/duel_auto_envoye.json :
    {nba: {soiree, match}, europe: {…}}), écrit par --marquer APRÈS l'envoi Telegram ; une seconde demande automatique
    pour la même soirée ne choisit rien (le worker, lui, ne lance qu'une fois : prive/duel_auto.json).

Journal (public) : jamais de nom ni de chiffre de joueur — le choix et la phrase vont dans le fichier, envoyé sur le
Telegram privé avec le brouillon X.

Usage :
  python basket/choix_duel.py --auto nba|europe [--soiree AAAA-MM-JJ] [--coffre | --source … --nba … --suivi …
         --suivi-nba …] [--pbp-dossier D] [--hors-ligne] [--sortie videos]
  python basket/choix_duel.py --match N2026_401… [--joueur1 …] [--joueur2 …] …        (fiche admin : un seul match)
  python basket/choix_duel.py --coffre --marquer videos/duel_choix.json                 (après l'envoi)
"""
import argparse
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(ICI, 'nba'), os.path.join(RACINE, 'scripts')):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import video_duel as V  # noqa: E402

PAQUET = 1087
ZONES = {'nba': ('N',), 'europe': ('E', 'U')}
N_PAR_EQUIPE, PTS_MIN = 3, 8
ETAT_ENVOYE = 'prive/duel_auto_envoye.json'
FICHIER_CHOIX = 'duel_choix.json'
# les poids de la note (règle en tête du module)
POIDS = {'total': 0.5, 'gros': ((50, 18), (40, 12), (30, 6)), 'inattendu': 1.0, 'inattendu_max': 15.0,
         'serre': 8.0, 'renverse': ((0.5, 8.0), (1 / 3, 4.0)), 'serie': 0.6, 'serie_seuil': 5, 'serie_max': 8.0,
         'decisif_match': 10.0, 'decisif_duel': 6.0, 'match_serre': ((5, 6.0), (10, 3.0)), 'prolongation': 4.0,
         'notoriete': 0.2, 'sens_unique': ((20, 10.0), (15, 5.0)), 'garbage': 20.0, 'garbage_ecart': 20}
ORDRE_PHRASE = ('gros', 'inattendu', 'decisif', 'serie', 'serre', 'match', 'total')


class ErreurChoix(Exception):
    """Aucun duel possible : le message ne contient ni nom ni chiffre de joueur."""


# ------------------------------------------------------------------------------------------------- l'heure de Paris
def _dimanche_dernier(annee, mois):
    d = dt.date(annee, mois + 1, 1) - dt.timedelta(days=1) if mois < 12 else dt.date(annee, 12, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def heure_paris(t):
    """Un instant UTC (datetime avec fuseau, ou naïf = UTC) → l'heure de Paris (datetime naïf). Heure d'été du dernier
    dimanche de mars 1 h UTC au dernier dimanche d'octobre 1 h UTC (règle européenne), sans base de fuseaux."""
    if t.tzinfo is not None:
        t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
    ete0 = dt.datetime.combine(_dimanche_dernier(t.year, 3), dt.time(1))
    ete1 = dt.datetime.combine(_dimanche_dernier(t.year, 10), dt.time(1))
    return t + dt.timedelta(hours=2 if ete0 <= t < ete1 else 1)


def _instant(debut):
    try:
        x = dt.datetime.fromisoformat(str(debut).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return x if x.tzinfo else x.replace(tzinfo=dt.timezone.utc)


def soiree_courante(zone, maintenant):
    """Le jour J (« AAAA-MM-JJ ») de la soirée en cours : nba = le jour de Paris ; europe = le jour de Paris 6 h plus tôt."""
    t = heure_paris(maintenant) - dt.timedelta(hours=6 if zone == 'europe' else 0)
    return t.date().isoformat()


def de_la_soiree(m, zone, soiree):
    """Le match est-il de cette soirée (règle en tête du module) ?"""
    if m.get('comp') not in ZONES[zone]:
        return False
    x = _instant(m.get('debut'))
    if x is None:
        return False
    p = heure_paris(x) + dt.timedelta(hours=12 if zone == 'nba' else 0)
    return p.date().isoformat() == soiree


# ------------------------------------------------------------------------------------------------- les candidats
def meilleurs(m, camp, n=N_PAR_EQUIPE):
    L = [j for j in V.joueurs(m) if j['camp'] == camp and j['pts'] >= PTS_MIN]
    return sorted(L, key=lambda j: (-j['pts'], -j['min'], j['rang']))[:n]


def candidats(m, j1='', j2=''):
    """[(joueur domicile, joueur extérieur)] : les 3 meilleurs marqueurs de chaque équipe, croisés ; avec un joueur
    imposé (fiche admin), ses duels seulement (contre les 3 meilleurs de l'autre équipe, ou l'autre joueur imposé)."""
    D, E = meilleurs(m, 'dom'), meilleurs(m, 'ext')
    imp = [V.resoudre(m, x) for x in (j1, j2) if str(x or '').strip()]
    for x in imp:
        L = D if x['camp'] == 'dom' else E
        if all(V.cle_joueur(y['id']) != V.cle_joueur(x['id']) for y in L):
            L.append(x)
    if len(imp) == 2 and imp[0]['camp'] == imp[1]['camp']:
        raise V.ErreurDuel('les deux joueurs du duel doivent être dans deux équipes différentes')
    out = [(a, b) for a in D for b in E]
    for x in imp:
        out = [c for c in out if any(V.cle_joueur(y['id']) == V.cle_joueur(x['id']) for y in c)]
    return out


# ------------------------------------------------------------------------------------------------- le score du match
def chronologie(P, comp):
    """Le score du match dans le jeu par jeu : [(écoulé, domicile, extérieur, joueur qui marque, q, reste)] à chaque
    changement de score (NBA : homeScore/awayScore ; Europe : POINTS_A/POINTS_B, vides hors paniers)."""
    out, sc, dernier = [], [0, 0], None
    if not P or not P.get('L'):
        return out
    for e in P['L']:
        if not isinstance(e, list) or len(e) < 7:
            continue
        try:
            q = int(e[0] or 0)
        except (TypeError, ValueError):
            continue
        if q < 1:
            continue
        reste = V.secondes(e[1])
        reste = dernier if reste is None else reste
        dernier = reste
        if P['genre'] == 'nba':
            a, b = (e[6], e[7]) if len(e) > 7 else (None, None)
            pid = str((e[3] or [''])[0]) if isinstance(e[3], list) and e[3] else ''
        else:
            a, b = e[5], e[6]
            pid = str(e[3] or '').strip()
        nv = [V._n(a), V._n(b)]
        if nv[0] is None and nv[1] is None:
            continue
        nv = [int(nv[0]) if nv[0] is not None else sc[0], int(nv[1]) if nv[1] is not None else sc[1]]
        if nv != sc:
            sc = nv
            out.append((V.ecoule(comp, q, reste or 0), sc[0], sc[1], pid, q, reste or 0))
    return out


def ecart_avant(chrono, ecoule):
    """L'écart du match (valeur absolue) juste avant l'instant donné (paniers du même instant exclus)."""
    e = 0
    for x in chrono:
        if x[0] >= ecoule - 1e-9:
            break
        e = abs(x[1] - x[2])
    return e


def panier_decisif_match(chrono, m):
    """Le panier décisif du match : le premier panier du vainqueur après lequel il mène jusqu'au bout →
    (joueur, q, reste) ou None (égalité, jeu par jeu qui ne finit pas sur le score de la feuille)."""
    pd, pe = int(m['pd']), int(m['pe'])
    if pd == pe or not chrono or (chrono[-1][1], chrono[-1][2]) != (pd, pe):
        return None
    g = 1 if pd > pe else 2
    p = 3 - g
    dernier = -1
    for i, x in enumerate(chrono):
        if x[g] <= x[p]:
            dernier = i
    for i in range(dernier + 1, len(chrono)):
        avant = chrono[i - 1] if i else (0, 0, 0)
        if chrono[i][g] > avant[g]:
            return chrono[i][3], chrono[i][4], chrono[i][5]
    return None


# ------------------------------------------------------------------------------------------------- notoriété
def moyenne_saison(docs, m, camp, j):
    """Moyenne de points de la saison, approchée (règle H) : ses matchs terminés des fichiers du site (au moins 3, ce
    match exclu), sinon la valeur de saison de sa ligne de ce match (s.points), sinon 0."""
    k = V.cle_joueur(j['id'])
    pts = []
    for x in V.matchs(docs):
        if x.get('id') == m.get('id') or x.get('comp') != m.get('comp') or x.get('statut') != 'termine':
            continue
        for c in ('dom', 'ext'):
            for y in (x.get('joueurs') or {}).get(c) or []:
                r = y.get('r') if isinstance(y.get('r'), list) else []
                if V.cle_joueur(y.get('id')) == k and len(r) > 1 and V._n(r[1]) is not None and (V._n(r[0]) or 0) > 0:
                    pts.append(float(r[1]))
    if len(pts) >= 3:
        return round(sum(pts) / len(pts), 1)
    for y in (m.get('joueurs') or {}).get(camp) or []:
        if V.cle_joueur(y.get('id')) == k:
            s = ((y.get('s') or {}).get('points'))
            if isinstance(s, list) and s and V._n(s[0]) is not None:
                return round(float(s[0]), 1)
    return 0.0


# ------------------------------------------------------------------------------------------------- les critères
def temps_mene(att, perdant, total):
    """La part du temps de jeu où le perdant du duel menait le duel (cumul strictement devant)."""
    if not att or total <= 0:
        return 0.0
    t_prec, cum, mene = 0.0, [0, 0], 0.0
    for a in att:
        t = float(a['ecoule'])
        if cum[perdant] > cum[1 - perdant]:
            mene += max(0.0, t - t_prec)
        t_prec, cum = t, a['cumul']
    if cum[perdant] > cum[1 - perdant]:
        mene += max(0.0, total - t_prec)
    return mene / total


def criteres(m, a, b, att, P, proj, moy):
    """Les faits du duel (tout ce que la note et la phrase utilisent)."""
    comp = m.get('comp') if m.get('comp') in V.PERIODE else 'E'
    pts = [a['pts'], b['pts']]
    gagnant = None if pts[0] == pts[1] else (0 if pts[0] > pts[1] else 1)
    n_per = max([4] + [x['q'] for x in att] + [x[4] for x in chronologie(P, comp)])
    total_jeu = sum(V.duree_periode(comp, q) for q in range(1, n_per + 1))
    chrono = chronologie(P, comp)
    S = V.series(att)
    best = max(S, key=lambda s: (s['pts'], s['fin']), default=None)
    ecarts = [None if proj[k] is None else round(pts[k] - proj[k], 1) for k in (0, 1)]
    # panier décisif du match (marqué par un des deux ?) et du duel
    dm = panier_decisif_match(chrono, m)
    dec_match = None
    if dm:
        for k, j in enumerate((a, b)):
            if V.cle_joueur(dm[0]) == V.cle_joueur(j['id']):
                dec_match = {'qui': k, 'q': dm[1], 'reste': dm[2], 'chrono': V.chrono_txt(dm[2])}
    idd = V.coup_decisif(att, gagnant)
    dec_duel = None
    if idd is not None:
        x = att[idd]
        dec_duel = {'qui': x['qui'], 'q': x['q'], 'reste': x['reste'], 'chrono': x['chrono']}
    # garbage time : points des deux marqués au 4e ou après, le match ayant au moins 20 points d'écart
    gt = sum(x['pts'] for x in att if x['pts'] > 0 and x['q'] >= 4 and ecart_avant(chrono, x['ecoule']) >= POIDS['garbage_ecart'])
    return {'pts': pts, 'gagnant': gagnant, 'total': sum(pts), 'max': max(pts), 'qui_max': 0 if pts[0] >= pts[1] else 1,
            'ecarts_proj': ecarts, 'proj': list(proj), 'ecart_duel': abs(pts[0] - pts[1]),
            'mene_perdant': round(temps_mene(att, 1 - gagnant, total_jeu), 3) if gagnant is not None else 0.0,
            'serie': {'qui': best['qui'], 'pts': best['pts']} if best else None,
            'decisif_match': dec_match, 'decisif_duel': dec_duel,
            'ecart_match': abs(int(m['pd']) - int(m['pe'])), 'prolongation': n_per > 4,
            'moyennes': list(moy), 'garbage': gt, 'part_garbage': round(gt / max(1, sum(pts)), 3)}


def _palier(v, paliers):
    for seuil, pts in paliers:
        if v >= seuil:
            return pts
    return 0.0


def noter(c):
    """La note (règle en tête du module) → (note, {critère: points})."""
    P = POIDS
    d = {'total': P['total'] * c['total'], 'gros': float(_palier(c['max'], P['gros']))}
    e = [x for x in c['ecarts_proj'] if x is not None]
    d['inattendu'] = min(P['inattendu_max'], P['inattendu'] * max([0.0] + e))
    serre = max(0.0, P['serre'] - c['ecart_duel'])
    renverse = 0.0 if c['gagnant'] is None else next((v for s, v in P['renverse'] if c['mene_perdant'] >= s - 1e-9), 0.0)
    d['serre'], d['renverse'] = (serre, 0.0) if serre >= renverse else (0.0, renverse)
    s = (c['serie'] or {}).get('pts', 0)
    d['serie'] = min(P['serie_max'], P['serie'] * max(0, s - P['serie_seuil']))
    dm, dd = c['decisif_match'], c['decisif_duel']
    d['decisif'] = P['decisif_match'] if dm and dm['q'] >= 4 else (P['decisif_duel'] if dd and dd['q'] >= 4 else 0.0)
    d['match'] = next((v for s_, v in P['match_serre'] if c['ecart_match'] <= s_), 0.0) + (P['prolongation'] if c['prolongation'] else 0.0)
    d['notoriete'] = P['notoriete'] * sum(c['moyennes'])
    d['sens_unique'] = -float(_palier(c['ecart_match'], P['sens_unique']))
    d['garbage'] = -P['garbage'] * c['part_garbage']
    d = {k: round(v, 2) + 0.0 for k, v in d.items()}
    return round(sum(d.values()), 1), d


def pourquoi(c, d, noms):
    """La phrase « Pourquoi ce duel : … » (règle en tête du module) ; passe le garde-fou. Un joueur est nommé la première
    fois qu'un morceau parle de lui ; le morceau suivant sur le même joueur ne le renomme pas."""
    v = V.virgule
    k_max = c['qui_max']
    e = c['ecarts_proj']
    dm = c['decisif_match'] if c['decisif_match'] and c['decisif_match']['q'] >= 4 else None
    poids = {}
    if d['gros'] > 0:
        poids['gros'] = d['gros']
    if d['inattendu'] > 0:
        poids['inattendu'] = d['inattendu']
    if d['decisif'] > 0:
        poids['decisif'] = d['decisif']
    if d['serie'] > 0:
        poids['serie'] = d['serie']
    if d['serre'] > 0 or d['renverse'] > 0:
        poids['serre'] = max(d['serre'], d['renverse'])
    if d['match'] > 0:
        poids['match'] = d['match']
    if c['total'] > 60 and 'gros' not in poids:
        poids['total'] = d['total'] - 30.0
    garde = sorted(poids, key=lambda k: -poids[k])[:3] or ['total']
    bouts, dernier = [], [None]

    def qui_dit(k):                                     # le nom, sauf si le morceau précédent parlait déjà de lui
        x = None if dernier[0] == k else noms[k]
        dernier[0] = k
        return x
    for cle in ORDRE_PHRASE:
        if cle not in garde:
            continue
        if cle == 'gros':
            dernier[0] = k_max
            bouts.append(f"{c['max']} points de {noms[k_max]}")
        elif cle == 'inattendu':
            k = max((i for i in (0, 1) if e[i] is not None), key=lambda i: e[i])
            n = qui_dit(k)
            bouts.append((f"{n} " if n else '') + f"{v(e[k])} au-dessus de sa projection")
        elif cle == 'decisif':
            x = dm or c['decisif_duel']
            n = qui_dit(x['qui'])
            per = 'de la prolongation' if x['q'] >= 5 else f"du {x['q']}e"
            if dm:                                       # « décisif » si c'est aussi le panier décisif du duel (le gel de la vidéo)
                dd = c['decisif_duel']
                mot = 'décisif' if dd and (dd['q'], round(dd['reste'])) == (dm['q'], round(dm['reste'])) else 'panier de la victoire'
                bouts.append(f"{mot} à {x['chrono']} {per}" if not n else
                             (f"panier décisif de {n}" if mot == 'décisif' else f"{n} marque le panier de la victoire") + f" à {x['chrono']} {per}")
            else:
                bouts.append(f"{noms[x['qui']]} passe devant pour de bon à {x['chrono']} {per}")
        elif cle == 'serie':
            n = qui_dit(c['serie']['qui'])
            bouts.append(f"série de {c['serie']['pts']}-0" + (f" de {n}" if n else ''))
        elif cle == 'serre':
            if d['serre'] >= d['renverse']:
                bouts.append(f"duel serré {max(c['pts'])}-{min(c['pts'])}" if c['ecart_duel'] else f"duel à égalité {c['pts'][0]}-{c['pts'][1]}")
                dernier[0] = None
            else:
                p = 1 - c['gagnant']
                dernier[0] = p
                bouts.append(f"{noms[p]} a longtemps mené le duel avant de céder")
        elif cle == 'match':
            em = c['ecart_match']
            bouts.append('match gagné après prolongation' if c['prolongation'] else f"match gagné de {em} point{'s' if em > 1 else ''}")
            dernier[0] = None
        elif cle == 'total':
            bouts.append(f"{c['total']} points à eux deux")
            dernier[0] = None
    phrase = 'Pourquoi ce duel : ' + ', '.join(bouts) + '.'
    V.garde_fou([phrase])
    return phrase


# ------------------------------------------------------------------------------------------------- le choix
def evaluer_match(docs, suivis, m, lire_pbp, j1='', j2=''):
    """Les duels notés d'un match (garde-fou passé) : [{match, joueur1, joueur2, note, detail, criteres, pourquoi}] ;
    → (duels, écartés)."""
    try:
        C = candidats(m, j1, j2)
    except V.ErreurDuel:
        return [], 0
    if not C:
        return [], 0
    P = lire_pbp(m)
    if not P:
        return [], len(C)
    comp = m.get('comp') if m.get('comp') in V.PERIODE else 'E'
    evs = V.evenements(P)
    suivi = suivis.get('N' if comp == 'N' else 'E') or {}
    out, ecartes = [], 0
    for a, b in C:
        att = V.attaques(evs, a, b, comp)
        try:
            V.verifier_points(att, a, b)                    # garde-fou : sinon le duel suivant
        except V.ErreurDuel:
            ecartes += 1
            continue
        proj = [V.projection_publiee(suivi, m, a), V.projection_publiee(suivi, m, b)]
        moy = [moyenne_saison(docs, m, 'dom', a), moyenne_saison(docs, m, 'ext', b)]
        c = criteres(m, a, b, att, P, proj, moy)
        note, d = noter(c)
        noms = [V.nom_court(a['nom']), V.nom_court(b['nom'])]
        try:
            phrase = pourquoi(c, d, noms)
        except V.ErreurDuel:
            ecartes += 1
            continue
        out.append({'match': str(m['id']), 'joueur1': a['id'], 'joueur2': b['id'], 'noms': noms, 'note': note, 'detail': d,
                    'criteres': c, 'pourquoi': phrase})
    return out, ecartes


def classer(duels):
    return sorted(duels, key=lambda x: (-x['note'], -x['criteres']['total'], x['match'], str(x['joueur1']), str(x['joueur2'])))


def choisir(docs, suivis, zone=None, soiree=None, mid=None, j1='', j2='', lire_pbp=None):
    """Le meilleur duel (soirée d'une zone, ou un seul match) → (choix, nombre de duels notés, nombre d'écartés).
    ErreurChoix si aucun."""
    lire_pbp = lire_pbp or (lambda m: V.lire_pbp(m, '', False))
    if mid is not None:
        m = V.trouver_match(docs, mid)
        if not m or not V.termine(m):
            raise ErreurChoix('match introuvable ou pas terminé')
        M = [m]
    else:
        M = [m for m in V.matchs(docs) if de_la_soiree(m, zone, soiree) and V.termine(m)]
        if not M:
            raise ErreurChoix('aucun match terminé pour cette soirée')
    tous, ecartes = [], 0
    for m in M:
        d, e = evaluer_match(docs, suivis, m, lire_pbp, j1, j2)
        tous += d
        ecartes += e
    if not tous:
        raise ErreurChoix('aucun duel ne passe le garde-fou (jeu par jeu incomplet ou absent)')
    L = classer(tous)
    return dict(L[0], zone=zone, soiree=soiree, classement=[{k: x[k] for k in ('match', 'joueur1', 'joueur2', 'note')} for x in L[:10]]), len(tous), ecartes


# ------------------------------------------------------------------------------------------------- état au coffre
def deja_envoye(etat, zone, soiree):
    x = (etat or {}).get(zone) if isinstance(etat, dict) else None
    return isinstance(x, dict) and x.get('soiree') == soiree


def marquer(etat, choix):
    """L'état après l'envoi : {zone: {soiree, match}} (rien pour un duel manuel, sans zone)."""
    etat = dict(etat) if isinstance(etat, dict) else {}
    if choix.get('zone') in ZONES and choix.get('soiree'):
        etat[choix['zone']] = {'soiree': choix['soiree'], 'match': choix.get('match')}
    return etat


def _coffre():
    import r2_io
    cf = r2_io.client(quiet=True)
    if cf is None:
        raise ErreurChoix('coffre R2 indisponible')
    return cf


def lire_etat(cf):
    try:
        return json.loads(cf.get(ETAT_ENVOYE) or b'{}')
    except (ValueError, TypeError):
        return {}


def lire_pbp_dossier(dossier):
    """Pour un essai sans réseau : <dossier>/<id du match>.json (résumé ESPN ou PlayByPlay officiel)."""
    def lire(m):
        f = os.path.join(dossier, f"{m.get('id')}.json")
        return V.lire_pbp(m, f, False) if os.path.exists(f) else None
    return lire


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--auto', default='', choices=['', 'nba', 'europe'])
    ap.add_argument('--soiree', default='', help='AAAA-MM-JJ ; vide = la soirée en cours (heure de Paris)')
    ap.add_argument('--match', default=None, help='un seul match (fiche admin) ; vide = le dernier match terminé')
    ap.add_argument('--joueur1', default='')
    ap.add_argument('--joueur2', default='')
    ap.add_argument('--source', default=os.path.join(RACINE, 'site', 'algo', 'basket.json'))
    ap.add_argument('--nba', default=os.path.join(RACINE, 'site', 'algo', 'nba.json'))
    ap.add_argument('--suivi', default=os.path.join(RACINE, 'site', 'algo', 'basket_suivi.json'))
    ap.add_argument('--suivi-nba', default=os.path.join(RACINE, 'site', 'algo', 'nba_suivi.json'))
    ap.add_argument('--coffre', action='store_true')
    ap.add_argument('--pbp-dossier', default='', help='essai : jeu par jeu des matchs dans ce dossier (<id>.json)')
    ap.add_argument('--hors-ligne', action='store_true')
    ap.add_argument('--sortie', default='videos')
    ap.add_argument('--marquer', default='', help='après l\'envoi : note la soirée au coffre (fichier de choix)')
    ap.add_argument('--maintenant', default='', help='essai : instant UTC ISO (sinon l\'horloge)')
    a = ap.parse_args(argv)
    try:
        if a.marquer:
            choix = V.charger_json(a.marquer)
            if not choix.get('zone'):
                print('Duel manuel : rien à noter.')
                return 0
            cf = _coffre()
            cf.put(ETAT_ENVOYE, json.dumps(marquer(lire_etat(cf), choix), ensure_ascii=False).encode())
            print('Soirée notée au coffre.')
            return 0
        maintenant = _instant(a.maintenant) if a.maintenant else dt.datetime.now(dt.timezone.utc)
        if a.coffre:
            C = V.lire_coffre()
            docs = [C['site/algo/basket.json'], C['site/algo/nba.json']]
            suivis = {'E': C['site/algo/basket_suivi.json'], 'N': C['site/algo/nba_suivi.json']}
        else:
            docs = [V.charger_json(a.source), V.charger_json(a.nba)]
            suivis = {'E': V.charger_json(a.suivi), 'N': V.charger_json(a.suivi_nba)}
        if a.pbp_dossier:
            lire = lire_pbp_dossier(a.pbp_dossier)
        else:
            lire = (lambda m: V.lire_pbp(m, '', not a.hors_ligne))
        if a.auto:
            soiree = a.soiree or soiree_courante(a.auto, maintenant)
            if a.coffre and deja_envoye(lire_etat(_coffre()), a.auto, soiree):
                print(f'Duel automatique ({a.auto}) déjà envoyé pour cette soirée : rien à faire.')
                return 0
            choix, n, e = choisir(docs, suivis, a.auto, soiree, lire_pbp=lire)
        else:
            choix, n, e = choisir(docs, suivis, mid=(a.match or '').strip(), j1=a.joueur1, j2=a.joueur2, lire_pbp=lire)
    except (ErreurChoix, V.ErreurDuel) as x:
        print(f'::warning::pas de duel choisi : {x}')
        return 0
    os.makedirs(a.sortie, exist_ok=True)
    f = os.path.join(a.sortie, FICHIER_CHOIX)
    with open(f + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump(choix, fh, ensure_ascii=False)
    os.replace(f + '.tmp', f)
    print(f"Duel choisi : match {choix['match']} · {n} duels notés · {e} écartés par le garde-fou")   # ni nom ni chiffre de joueur
    return 0


if __name__ == '__main__':
    sys.exit(main())
