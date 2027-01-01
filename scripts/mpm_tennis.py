#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mpm_tennis.py — 1066 (17/12/2026, Lucas : « construire pour de bon, réservé à l'accès Plus, la carte tennis 📈 Match par
match » de la maquette validée, sur le modèle de la carte du basket, paquet 935).

Écrit un JSON compact, réservé à l'accès Plus : pour chaque joueur (et joueuse) des matchs à venir publiés, ses derniers
matchs (date, adversaire en 4 lettres, classement et Elo de l'adversaire au moment du match, surface, salle, et les
statistiques : jeux du match, jeux gagnés, aces, doubles fautes, breaks réussis, sets), le face-à-face avec l'adversaire
du jour, et, pour chaque match, la valeur prévue par l'algo et ses % « plus de X,5 » quand l'algo les publie déjà.

RÈGLES ÉCRITES AVANT LE CODE
  - Matchs à venir : ceux du site (algo/donnees.json COMPLET, rapatrié du coffre par le workflow) des circuits ATP, WTA
    (WTA 125 compris) et Challenger, commencés depuis moins de DEJA_COMMENCE_H heures au plus. JAMAIS un match ITF :
    aucun pronostic, aucun % ITF.
  - Matchs passés : nos feuilles TennisApi (feuilles/, historique/feuilles/) et les résultats ITF (resultats_itf/,
    resultats_itf_femmes/ : des résultats seulement, descriptifs, comme « ses 10 derniers matchs » de la fiche).
    Matchs TERMINÉS seulement (statut « Ended ») : abandons, forfaits et disqualifications écartés (le score ne dit pas
    ce qu'aurait donné le match). Une même feuille (même identifiant) n'est comptée qu'une fois.
  - Statistiques : jeux du match, jeux gagnés et sets viennent du score ; un super tie-break (premier à 10 points) compte
    pour UN jeu, comme le veut l'usage. Aces, doubles fautes et breaks réussis viennent de la feuille (corrigés par le
    point par point quand il concorde : simulateur/feuilles.feuille_reelle, la lecture de l'algo). Absente : vide,
    jamais 0.
  - Par joueur : ses MAX_MATCHS derniers matchs (au plus RECUL_J jours) ; face-à-face avec l'adversaire du jour : les
    H2H_MAX derniers depuis 2018 (toutes nos feuilles).
  - Classement de l'adversaire : le dernier connu AVANT le jour du match (simulateur/classements.py : photos du jour,
    fiches des joueurs, export de l'archive), seulement s'il date de RANG_FRAIS_J jours au plus ; sinon, rien.
  - Elo de l'adversaire AU MOMENT du match : l'Elo de l'algo (simulateur/elo_etat.json, Elo général) DÉROULÉ À REBOURS,
    du plus récent au plus ancien, sur nos feuilles et résultats ITF antérieurs à sa date, avec la formule de production
    (K = 250 / (n + 5)^0,4 ; score pondéré « norme » si l'Elo en place l'utilise) : chaque match rend ce qu'il avait fait
    gagner ou perdre. C'est une ESTIMATION (un match absent de nos fichiers n'est pas rendu) ; un match joué après la
    date de l'Elo garde l'Elo du jour ; au-delà de RECUL_ELO_J jours, rien.
  - Niveau (filtre de la carte, écrit ici avant d'être appliqué) : N_NIVEAU = 100 points d'Elo.
      · « niveau proche » : Elo de l'adversaire de CE match passé à ±100 points de l'Elo de l'adversaire du jour ;
      · « mieux classés » : plus de 100 points au-dessus ; « moins bien classés » : plus de 100 points en dessous ;
      · Elo inconnu : dans « Tous » seulement.
    Pourquoi 100 : 100 points, c'est l'écart pour lequel l'Elo donne 64 % au mieux noté — un vrai écart de niveau, mais
    pas un autre monde. Sur l'Elo et les classements du 11/12/2026 (top 500, joueurs d'au moins 30 matchs), à un même
    rang l'Elo varie de ±69 points à l'ATP et ±81 à la WTA (écart type) : une bande plus étroite trierait surtout ce
    bruit. Et 30 places valent ≈ 90 points vers le 50e rang (ATP 89, WTA 103), ≈ 45-50 vers le 100e, ≈ 25-30 vers le
    150e-200e (Challenger) : 100 points rejoint les « 30 places » de la maquette dans le top 60 et reste assez large
    pour avoir des matchs dans chaque groupe plus bas. Le même N partout, connu à l'avance.
  - % de l'algo pour « plus de X,5 » : seulement depuis ce que l'algo publie déjà pour CE match :
      · jeux du match et jeux gagnés par chacun : les réponses « plus de n jeux » de « Demande à l'algo » (questions,
        calculées par simulateur/vitrine.py sur la distribution COMPLÈTE des scores du match, celle des lignes de
        simulateur/lignes_algo.py) ; jeux prévus : jeux_moyen (même distribution) ; jeux gagnés prévus : la somme des
        « plus de n » (espérance) ;
      · sets : le score en sets publié (2-0, 2-1… : sa loi exacte) ;
      · aces, doubles fautes, breaks réussis : les comptages « plus de n » des simulations (stats_plus, ceux de
        « Demande à l'algo »), et la feuille prévue (feuille_prevue) pour la valeur prévue.
    Une liste publiée qui s'arrête avant la fin de la queue : aucun % au-delà. La distribution des scores publiée sur le
    site (coupée sous 0,1 %) n'est JAMAIS relue : elle sous-compte les longs matchs.
    Sans cette source pour un match : la valeur prévue seule, aucun %. Le suivi déjà publié des lignes de jeux et du set
    décisif (bilan_lignes : annoncé contre arrivé, 30 matchs au moins) est repris tel quel, rien d'autre.
  - Aucun prix ni rien d'un bookmaker : des statistiques de jeu seulement. Journal (public) : des nombres seulement.

1068 (17/12/2026, Lucas : « le potentiel derrière la barre, le profil de style de l'adversaire, la saison précédente en
pâle ») — RÈGLES ÉCRITES AVANT LE CODE
  - POTENTIEL (partie pâle en pointillés au-dessus de la barre, la barre pleine restant le réalisé). Vérifié dans nos
    feuilles TennisApi (stats « ALL », 19 402 matchs terminés avec feuille du 01/01/2025 au 11/12/2026) : « breakPointsSaved »
    donne, par joueur, les balles de break SUBIES et SAUVÉES (présent dans 96 % des feuilles), « serviceGamesTotal » les
    jeux de service joués, « firstServeAccuracy » (total) les points de service. Lecture : celle de l'algo,
    simulateur/feuilles.py (detail → corriger par le point par point quand il concorde → sinon miroir_jeux_service).
      · « Breaks réussis » : potentiel = balles de break OBTENUES (= subies par l'adversaire) ; ligne « X balles de break
        par match · Y % converties » (Y = breaks / balles obtenues, sur les matchs affichés) ;
      · « Aces » et « Doubles fautes » : potentiel = jeux de service JOUÉS (la barre pâle a la même échelle que les aces :
        des points de service, 50 à 100 par match, écraseraient les barres) ; ligne « X aces (doubles fautes) par jeu de
        service · Y pour 100 points de service ».
      · Jeux de service : ceux de la feuille, gardés seulement s'ils concordent avec le score (jeux de service des deux
        = jeux du match − tie-breaks, vrai dans 99,3 % des feuilles mesurées) ; sinon rien (aucune approximation par la
        moitié des jeux). Point par point : exact ; sans lui, ±1 possible entre les deux joueurs (audit du paquet 628).
      · Jeux du match, jeux gagnés, sets : pas de potentiel (rien de « tenté » à montrer). Donnée absente : pas de partie
        pâle pour ce match, jamais inventée. Résultats ITF (sans feuille) : jamais de potentiel.
  - PROFIL DE STYLE de chaque adversaire, calculé sur SES matchs avec feuille complète (feuille cohérente et jeux de
    service concordants) des 365 jours AVANT le jour du match (strictement antérieurs : jamais le futur), au moins
    PROFIL_MIN = 8 matchs, sinon « profil inconnu ». Circuit de référence : celui de la majorité de ces matchs (ATP, WTA
    ou Challenger ; ITF femmes → WTA, ITF hommes → Challenger ; égalité : ATP puis Challenger puis WTA). Seuils FIGÉS
    ici = le quart du haut (75e centile) des joueurs de chaque circuit, mesuré le 17/12/2026 sur nos feuilles des 12
    derniers mois (joueurs d'au moins 8 matchs : ATP 156, Challenger 547, WTA 255) :
      · « gros serveur » : aces par jeu de service ≥ ATP 0,63 · Challenger 0,48 · WTA 0,32 ;
      · « bon relanceur » : breaks réussis par jeu de relance (jeux de service de l'adversaire) ≥ ATP 0,23 ·
        Challenger 0,29 · WTA 0,39 ;
      · « matchs serrés » : jeux par set (super tie-break exclu) ≥ ATP 10,1 · Challenger 9,9 · WTA 9,6 ;
      · « gaucher » : la main de feuilles/joueurs.json (fiches TennisApi, scripts/joueurs_infos.py) ; main inconnue :
        ni gaucher ni droitier (hors du filtre). La main ne change pas : pas de question de futur.
    Codes dans le JSON : 'S' gros serveur, 'R' bon relanceur, 'Z' matchs serrés, '?' profil inconnu (moins de 8 matchs),
    'g' gaucher, 'd' droitier. La carte n'en tire aucune conclusion sous 3 matchs.
  - SAISON : au tennis, l'année civile. Les matchs d'une année antérieure à celle du match du jour sont en pâle, avec un
    séparateur discret au changement d'année (fait dans la carte, rien à ajouter ici).
Sortie : le JSON (accès Plus), écrit par pages.yml dans _site/bilan_cotes/ → coffre privé prive/site/bilan_cotes/, servi
par le worker en /bc/mpm_tennis.json avec le contrôle de /bc/direct.json ; jamais sur GitHub Pages.
Usage : python scripts/mpm_tennis.py [racine] [sortie]
"""
import bisect
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SIMU = os.path.join(ICI, '..', 'simulateur')
if SIMU not in sys.path:
    sys.path.insert(0, SIMU)

MAX_MATCHS = 40
H2H_MAX = 10
RECUL_J = 540
RECUL_ELO_J = 400
RANG_FRAIS_J = 21
N_NIVEAU = 100
DEJA_COMMENCE_H = 6
CIRCUITS_SITE = ('ATP', 'WTA', 'CH')
ORDRE_STATS = ('jm', 'jg', 'ac', 'df', 'br', 'st')   # index 6 à 11 d'une ligne de match
PARTICULES = {'de', 'del', 'della', 'der', 'di', 'da', 'dos', 'das', 'du', 'van', 'von', 'le', 'la', 'al', 'el', 'mc'}
SURF = {'Hard': 'd', 'Clay': 't', 'Grass': 'g'}
# 1068 (17/12/2026, Lucas : « le potentiel derrière la barre, le profil de style de l'adversaire ») — règles en tête.
# Une ligne de match gagne 4 cases : 12 balles de break obtenues, 13 jeux de service joués, 14 points de service, 15 le
# profil de style de l'adversaire AVANT ce match (codes S, R, Z, ?, g, d).
PROFIL_MIN = 8
PROFIL_J = 365
SEUILS = {'ATP': {'S': 0.63, 'R': 0.23, 'Z': 10.1}, 'CH': {'S': 0.48, 'R': 0.29, 'Z': 9.9}, 'WTA': {'S': 0.32, 'R': 0.39, 'Z': 9.6}}
REF_CIRCUIT = {'ATP': 'ATP', 'CH': 'CH', 'WTA': 'WTA', 'ITF': 'WTA', 'ITFH': 'CH'}
ORDRE_CIRCUIT = ('ATP', 'CH', 'WTA')


# ------------------------------------------------------------------ lecture
def _jsonl(p):
    try:
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            return [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError, EOFError):
        return []


def lire_brut(racine, depuis):
    """Fiches brutes, les plus récentes sources d'abord (feuilles/ l'emporte sur historique/feuilles/), sans doublon d'id."""
    fichiers = [p for d in ('feuilles', os.path.join('historique', 'feuilles'))
                for p in sorted(glob.glob(os.path.join(racine, d, '*.jsonl.gz')), reverse=True)
                if os.path.basename(p)[:10] >= depuis]
    fichiers += [p for d in ('resultats_itf', 'resultats_itf_femmes')
                 for p in sorted(glob.glob(os.path.join(racine, d, '20??-??.jsonl.gz')), reverse=True)
                 if os.path.basename(p)[:7] >= depuis[:7]]
    vus, out = set(), []
    for p in fichiers:
        for r in _jsonl(p):
            i = r.get('id')
            if i is None or i in vus:
                continue
            vus.add(i)
            out.append(r)
    return out


def points(racine):
    """{id du match: point par point} (feuilles_points/ et historique/feuilles_points/), pour corriger les breaks."""
    out = {}
    for d in ('feuilles_points', os.path.join('historique', 'feuilles_points')):
        for p in sorted(glob.glob(os.path.join(racine, d, '*.jsonl.gz'))):
            for x in _jsonl(p):
                if x.get('jeux') and x.get('id') not in out:
                    out[x.get('id')] = x['jeux']
    return out


# ------------------------------------------------------------------ un match
def sets_du(r):
    """[(jeux home, jeux away)] ; un super tie-break (dernier set, 10 points ou plus) compte pour un jeu."""
    h = (r.get('score_home') or {}).get('sets') or []
    a = (r.get('score_away') or {}).get('sets') or []
    out = []
    for x, y in zip(h, a):
        if x is None or y is None:
            continue
        try:
            out.append((int(x), int(y)))
        except (TypeError, ValueError):
            return []
    if out:
        x, y = out[-1]
        if len(out) >= 3 and max(x, y) >= 10 and abs(x - y) >= 2:
            out[-1] = (1, 0) if x > y else (0, 1)
    return out


def termine(r):
    st = r.get('statut') or {}
    return r.get('vainqueur') in (1, 2) and str(st.get('texte') or '').lower() == 'ended' and st.get('code') in (100, None)


def nom_court4(court, nom=''):
    """« R. Carballés Baena » → « Carb » ; « Alex de Minaur » → « Mina » (4 lettres du nom de famille)."""
    s = str(court or '').strip()
    s = re.sub(r'^([A-ZÀ-Ý][\w\-]*\.\s*)+', '', s) if s else ''
    if not s:
        p = str(nom or '').split()
        s = ' '.join(p[1:]) if len(p) > 1 else (p[0] if p else '')
    mots = [w for w in s.split() if w]
    while len(mots) > 1 and mots[0].lower().strip('.') in PARTICULES:
        mots = mots[1:]
    w = ''.join(mots[:1])
    return (w[:1].upper() + w[1:4]) if w else ''


def normaliser(r, P, FE):
    """Fiche → {'id', 'date', 'ordre', 'h', 'a', 'h4', 'a4', 'surf', 'salle', 'sets', 'v', 'stats'} ou None."""
    if not termine(r) or not r.get('jour'):
        return None
    sets = sets_du(r)
    if not sets:
        return None
    h, a = r.get('home') or {}, r.get('away') or {}
    if not h.get('nom') or not a.get('nom'):
        return None
    stats = None
    svc = None
    if (r.get('stats') or {}).get('ALL'):
        try:
            fr = FE.feuille_reelle(r, False, P.get(r.get('id')))
        except (TypeError, ValueError, KeyError, IndexError, ZeroDivisionError):
            fr = None
        if fr:
            stats = [[fr[0][i][k] for k in ('aces', 'doubles_fautes', 'breaks')] for i in (0, 1)]
            svc = service(r, P.get(r.get('id')))       # 1068 : balles obtenues, jeux et points de service
            if svc:
                svc = [[fr[0][i]['balles_break_obtenues'], svc[i][0], svc[i][1]] for i in (0, 1)]
    texte = str(r.get('surface') or '')
    return {'id': r.get('id'), 'date': str(r['jour'])[:10], 'ordre': FE.ordre_tour(r.get('tour')),
            'h': h['nom'], 'a': a['nom'], 'h4': nom_court4(h.get('court'), h['nom']), 'a4': nom_court4(a.get('court'), a['nom']),
            'surf': SURF.get(FE.surface_de(texte), 'd'), 'salle': 1 if 'indoor' in texte.lower() else 0,
            'sets': sets, 'v': r['vainqueur'], 'stats': stats, 'circuit': FE.circuit_de(r.get('categorie')),
            'svc': svc, 'ids': [h.get('id'), a.get('id')]}


def service(r, jeux):
    """1068 : [(jeux de service joués, points de service)] de home puis away, lus comme l'algo (feuilles.feuille_reelle :
    detail → corriger par le point par point → sinon miroir) ; None si les jeux de service ne concordent pas avec le
    score (jeux de service des deux = jeux du match − tie-breaks) : jamais d'approximation."""
    import feuilles as FE
    st = (r.get('stats') or {}).get('ALL') or {}
    d0 = (FE.detail(st, 0), FE.detail(st, 2))
    dh, da = FE.corriger(d0[0], d0[1], jeux, FE._sets(r))
    if (dh, da) == d0:
        dh, da = FE.miroir_jeux_service(st, dh, da)
    if not dh or not da or dh[8] <= 0 or da[8] <= 0:
        return None
    s = FE._sets(r)
    if len(s) >= 3 and max(s[-1]) >= 10 and abs(s[-1][0] - s[-1][1]) >= 2:
        s = s[:-1]                                     # super tie-break : aucun jeu de service
    tb = sum(1 for a, b in s if max(a, b) >= 7 and abs(a - b) == 1 and min(a, b) >= 6)
    if dh[8] + da[8] != sum(a + b for a, b in s) - tb:
        return None
    return [(dh[8], dh[0]), (da[8], da[0])]


# ------------------------------------------------------------------ Elo au moment du match
def elo_a_rebours(M, etat, k, jusqu_au=None):
    """{id: (Elo home, Elo away) avant le match} — l'Elo en place déroulé à rebours (voir la règle en tête).
    M : matchs normalisés ; k : nom → clé de l'Elo ; jusqu_au : 'AAAA-MM-JJ' le plus ancien déroulé."""
    import elo as E
    J = (etat or {}).get('joueurs') or {}
    G = {c: float(v['elo']) for c, v in J.items() if isinstance(v, dict) and v.get('elo') is not None}
    N = {c: int(v.get('matchs') or 0) for c, v in J.items() if isinstance(v, dict)}
    date_elo = str((etat or {}).get('dernier_match') or '9999-12-31')
    welo = ((etat or {}).get('options') or {}).get('welo')
    out = {}
    for m in sorted(M, key=lambda x: (x['date'], x['ordre'], x['id'] or 0), reverse=True):
        if jusqu_au and m['date'] < jusqu_au:
            break
        h, a = k(m['h']), k(m['a'])
        if m['date'] > date_elo:
            out[m['id']] = (G.get(h), G.get(a))     # après la date de l'Elo : celui du jour
            continue
        if h not in G or a not in G or h == a:
            out[m['id']] = (G.get(h), G.get(a))
            continue
        w, l = (h, a) if m['v'] == 1 else (a, h)
        vs = m['sets'] if m['v'] == 1 else [(y, x) for x, y in m['sets']]
        part = E.part_jeux(vs)
        f = 1.0
        if welo == 'brut':
            f *= part if part is not None else E.PART_JEUX_MOY
        elif welo == 'norme' and part is not None:
            f *= part / E.PART_JEUX_MOY
        nw, nl = max(0, N.get(w, 0) - 1), max(0, N.get(l, 0) - 1)
        kw, kl = f * E.Elo._k(nw), f * E.Elo._k(nl)
        gw, gl = G[w], G[l]
        for _ in range(6):                          # point fixe : les notes d'avant qui donnent celles d'après
            e = 1 / (1 + 10 ** ((gl - gw) / 400))
            gw, gl = G[w] - kw * (1 - e), G[l] + kl * (1 - e)
        G[w], G[l], N[w], N[l] = gw, gl, nw, nl
        out[m['id']] = (gw, gl) if m['v'] == 1 else (gl, gw)
    return out


# ------------------------------------------------------------------ classement juste avant le match
def rang_frais(C, cles, jour, frais=RANG_FRAIS_J):
    d = dt.date.fromisoformat(jour).toordinal()
    for c in cles:
        L = C.h.get(c) if C else None
        if not L:
            continue
        i = bisect.bisect_left(L, (d, -1)) - 1
        if i >= 0 and d - L[i][0] <= frais:
            return L[i][1]
    return None


# ------------------------------------------------------------------ prévisions de l'algo pour un match
def survie(probas, debut=0, n_max=80):
    """[début, [% arrondis], coupée] : P(X > n) pour n = début, début + 1… (avant début : 100 ; après la fin : 0, sauf
    si la liste publiée s'arrête alors que la queue compte encore — coupée = 1 : au-delà, aucun %)."""
    if not isinstance(probas, list) or not probas:
        return None
    try:
        P = [float(x) for x in probas[:n_max]]
    except (TypeError, ValueError):
        return None
    coupe = 1 if P[-1] > 0.005 else 0
    q = [max(0, min(100, int(round(100 * x)))) for x in P]
    while q and q[-1] == 0 and not coupe:
        q.pop()
    o = 0
    while o < len(q) and q[o] == 100:
        o += 1
    return [debut + o, q[o:], coupe] if q else None


def _esp(probas):
    """Espérance d'un compte depuis sa survie P(X > n), n = 0, 1… (E[X] = somme des P(X > n))."""
    try:
        return round(sum(float(x) for x in probas), 1)
    except (TypeError, ValueError):
        return None


def previsions(m):
    """{'jm': [prévu, survie|None], 'st': …, 'jg'|'ac'|'df'|'br': [[prévu, survie], [prévu, survie]]} — rien d'inventé :
    jeux et sets depuis les réponses de « Demande à l'algo » (questions : calculées sur la distribution COMPLÈTE des
    scores, avant que le site n'en garde que les scores à 0,1 % et plus) et le score en sets ; aces, doubles fautes et
    breaks depuis la feuille prévue et les comptages des simulations (stats_plus)."""
    out = {}
    Q = m.get('questions') if isinstance(m.get('questions'), dict) else {}
    jmoy = (m.get('lignes_algo') or {}).get('jeux_moyen') or m.get('jeux_moyen')
    tot = Q.get('total')
    if isinstance(jmoy, (int, float)) or tot:
        sv = survie(tot, int(Q.get('total_debut') or 12)) if isinstance(tot, list) else None
        out['jm'] = [round(float(jmoy), 1) if isinstance(jmoy, (int, float)) else None, sv]
    S = m.get('sets') if isinstance(m.get('sets'), dict) else {}
    loi = {}
    for k, p in S.items():
        try:
            a, b = (int(x) for x in str(k).split('-'))
            loi[a + b] = loi.get(a + b, 0.0) + float(p)
        except (TypeError, ValueError):
            continue
    t = sum(loi.values())
    if loi and t > 0:
        hi = max(loi)
        out['st'] = [round(sum(v * p for v, p in loi.items()) / t, 1),
                     survie([sum(p for v, p in loi.items() if v > n) / t for n in range(hi + 1)])]
    QJ = Q.get('j') if isinstance(Q.get('j'), list) and len(Q.get('j')) == 2 else None
    if QJ and all(isinstance(x, dict) and isinstance(x.get('jeux_j'), list) for x in QJ):
        out['jg'] = [[_esp(x['jeux_j']), survie(x['jeux_j'])] for x in QJ]
    fp = m.get('feuille_prevue') if isinstance(m.get('feuille_prevue'), list) else None
    sp = m.get('stats_plus') or {}
    for c, k in (('ac', 'aces'), ('df', 'doubles_fautes'), ('br', 'breaks')):
        J = []
        for i in (0, 1):
            v = (fp[i] or {}).get(k) if fp and len(fp) > i and isinstance(fp[i], dict) else None
            s = ((sp.get(k) or {}).get('j') or [None, None])
            arr = s[i] if isinstance(s, list) and len(s) > i and isinstance(s[i], list) else None
            J.append([round(float(v), 1) if isinstance(v, (int, float)) else None, survie(arr) if arr and v is not None else None])
        if any(x[0] is not None for x in J):
            out[c] = J
    return out


def suivi_lignes(D):
    """Le suivi déjà publié (bilan_lignes) : {'jm': {'20.5': [n, annoncé, arrivé]}, 'st': [n, annoncé, arrivé]}."""
    B = ((D or {}).get('bilan_lignes') or {}).get('lignes') or {}
    out = {}
    for cle, x in B.items():
        if not isinstance(x, dict) or not x.get('conclusion_possible') or (x.get('n') or 0) < 30:
            continue
        v = [x['n'], x.get('prevu_pct'), x.get('reel_pct')]
        if cle.startswith('total_plus_'):
            out.setdefault('jm', {})[cle[len('total_plus_'):]] = v
        elif cle == 'set_decisif':
            out['st'] = v
    return out


# ------------------------------------------------------------------ construction
def _cle_fn(etat):
    import elo as E
    alias = dict((etat or {}).get('alias') or {})
    return lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731


def matchs_a_venir(D, maintenant):
    out = []
    for m in (D or {}).get('matchs') or []:
        if m.get('circuit') not in CIRCUITS_SITE or not m.get('uid') or not m.get('home') or not m.get('away'):
            continue                                   # jamais un match ITF
        if 'itf' in str(m.get('tournoi') or '').lower():
            continue
        try:
            d = dt.datetime.fromisoformat(str(m.get('debut_utc') or m.get('debut')).replace('Z', '+00:00'))
        except ValueError:
            continue
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        if d < maintenant - dt.timedelta(hours=DEJA_COMMENCE_H):
            continue
        out.append(m)
    return out


def ligne(x, cote, rang, elo_adv, pf=None):
    """[date, adversaire (4 lettres), rang adv., Elo adv., surface, salle, jeux du match, jeux gagnés, aces, doubles
    fautes, breaks, sets, balles de break obtenues, jeux de service, points de service, profil de l'adversaire] vu du
    joueur (cote 0 = home de la feuille, 1 = away). 1068 : les quatre dernières cases (vides si inconnues)."""
    s = x['sets']
    jm = sum(a + b for a, b in s)
    jg = sum((a if cote == 0 else b) for a, b in s)
    st = x['stats'][cote] if x['stats'] else [None, None, None]
    sv = (x.get('svc') or [None, None])[cote] or [None, None, None]
    return [x['date'], x['a4'] if cote == 0 else x['h4'], rang, None if elo_adv is None else int(round(elo_adv)),
            x['surf'], x['salle'], jm, jg, st[0], st[1], st[2], len(s), sv[0], sv[1], sv[2], pf]


# ------------------------------------------------------------------ 1068 : profil de style (règles en tête)
def mains_connues(racine, M, k):
    """{clé: 'g' | 'd'} depuis feuilles/joueurs.json (identifiants TennisApi des feuilles, puis le nom de la fiche)."""
    try:
        with open(os.path.join(racine, 'feuilles', 'joueurs.json'), encoding='utf-8') as f:
            J = json.load(f)
    except (OSError, ValueError):
        return {}
    code = {'gauche': 'g', 'droite': 'd'}
    out = {}
    for v in J.values() if isinstance(J, dict) else []:
        if isinstance(v, dict) and v.get('nom') and v.get('main') in code:
            out.setdefault(k(v['nom']), code[v['main']])
    for x in M:
        for nom, i in zip((x['h'], x['a']), x.get('ids') or ()):
            v = J.get(str(i)) if i is not None else None
            if isinstance(v, dict) and v.get('main') in code:
                out[k(nom)] = code[v['main']]
    return out


class Profils:
    """Profil de style d'un joueur un jour donné : ses matchs avec feuille complète des PROFIL_J jours AVANT ce jour."""

    def __init__(self, M, k, mains=None):
        par = {}
        for x in M:
            if not x.get('stats') or not x.get('svc'):
                continue
            n = [(a, b) for a, b in x['sets'] if a + b > 1]    # super tie-break (compté 1-0) exclu des jeux par set
            d = dt.date.fromisoformat(x['date']).toordinal()
            ref = REF_CIRCUIT.get(x['circuit'])
            if not ref:
                continue
            for i, nom in ((0, x['h']), (1, x['a'])):
                st, sv, so = x['stats'][i], x['svc'][i], x['svc'][1 - i]
                if st[0] is None or st[2] is None:
                    continue
                par.setdefault(k(nom), []).append((d, ref, st[0], sv[1], st[2], so[1], sum(a + b for a, b in n), len(n)))
        self.P = {}
        for c, L in par.items():
            L.sort(key=lambda t: t[0])
            cum, acc = [(0, 0, 0, 0, 0, 0, 0, 0, 0)], [0] * 9
            for t in L:
                for j, v in enumerate(t[2:]):
                    acc[j] += v
                acc[6] += t[1] == 'ATP'
                acc[7] += t[1] == 'CH'
                acc[8] += t[1] == 'WTA'
                cum.append(tuple(acc))
            self.P[c] = ([t[0] for t in L], cum)
        self.mains = mains or {}

    def mesures(self, c, jour):
        """[n, circuit, aces / jeu de service, breaks / jeu de relance, jeux par set] ou None (moins de PROFIL_MIN)."""
        x = self.P.get(c)
        if not x:
            return None
        d = dt.date.fromisoformat(jour).toordinal()
        lo, hi = bisect.bisect_left(x[0], d - PROFIL_J), bisect.bisect_left(x[0], d)
        if hi - lo < PROFIL_MIN:
            return None
        a, b = x[1][hi], x[1][lo]
        s = [a[j] - b[j] for j in range(9)]
        nb = dict(zip(ORDRE_CIRCUIT, s[6:9]))
        ref = max(ORDRE_CIRCUIT, key=lambda z: (nb[z], -ORDRE_CIRCUIT.index(z)))
        return [hi - lo, ref, round(s[0] / s[1], 3) if s[1] else None, round(s[2] / s[3], 3) if s[3] else None,
                round(s[4] / s[5], 2) if s[5] else None]

    def code(self, c, jour, m=None):
        m = self.mesures(c, jour) if m is None else m
        out = ''
        if m is None:
            out = '?'
        else:
            S_ = SEUILS[m[1]]
            for lettre, v in (('S', m[2]), ('R', m[3]), ('Z', m[4])):
                if v is not None and v >= S_[lettre]:
                    out += lettre
        return out + self.mains.get(c, '')


def construire(racine, maintenant=None, D=None, etat=None):
    import classements as CL
    import feuilles as FE
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    if D is None:
        try:
            with open(os.path.join(racine, 'algo', 'donnees.json'), encoding='utf-8') as f:
                D = json.load(f)
        except (OSError, ValueError):
            D = {}
    if etat is None:
        try:
            with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
                etat = json.load(f)
        except (OSError, ValueError):
            etat = {}
    k = _cle_fn(etat)
    A = matchs_a_venir(D, maintenant)
    voulus = {k(n) for m in A for n in (m['home'], m['away'])} - {None}
    paires = {frozenset((k(m['home']), k(m['away']))) for m in A}
    P = points(racine)
    M = [x for x in (normaliser(r, P, FE) for r in lire_brut(racine, '2018-01-01')) if x and x['circuit'] != 'AUTRE']
    jour0 = (maintenant.date() - dt.timedelta(days=RECUL_J)).isoformat()
    elo0 = (maintenant.date() - dt.timedelta(days=RECUL_ELO_J)).isoformat()
    utiles = [x for x in M if x['date'] >= jour0 and (k(x['h']) in voulus or k(x['a']) in voulus)]
    PRE = elo_a_rebours([x for x in M if x['date'] >= elo0], etat, k, elo0)
    try:
        C = CL.charger(None, racine)
    except Exception:  # noqa: BLE001 — sans classement, la carte reste utile
        C = None
    import elo as E
    rangs = lambda nom: [c for c in (E.cle(nom), k(nom)) if c]  # noqa: E731

    PF = Profils(M, k, mains_connues(racine, M, k))      # 1068 : profil de style, sur les matchs ANTÉRIEURS seulement

    def rows_de(x, cote):
        adv = x['a'] if cote == 0 else x['h']
        e = PRE.get(x['id'], (None, None))[1 - cote] if x['date'] >= elo0 else None
        return ligne(x, cote, rang_frais(C, rangs(adv), x['date']), e, PF.code(k(adv), x['date']))

    joueurs = {}
    for x in sorted(utiles, key=lambda y: (y['date'], y['ordre'], y['id'] or 0), reverse=True):
        for cote, nom in ((0, x['h']), (1, x['a'])):
            c = k(nom)
            if c in voulus and len(joueurs.setdefault(c, [])) < MAX_MATCHS:
                joueurs[c].append(rows_de(x, cote))
    h2h = {}
    for x in sorted(M, key=lambda y: (y['date'], y['ordre'], y['id'] or 0), reverse=True):
        pr = frozenset((k(x['h']), k(x['a'])))
        if pr in paires and len(h2h.setdefault(pr, [])) < H2H_MAX:
            h2h[pr].append(x)
    cours = {}
    for x in M:
        for nom, c4 in ((x['h'], x['h4']), (x['a'], x['a4'])):
            if k(nom) in voulus and c4:
                cours[k(nom)] = c4
    J = (etat or {}).get('joueurs') or {}
    jour = maintenant.date().isoformat()
    demain = (maintenant.date() + dt.timedelta(days=1)).isoformat()   # 1068 : aujourd'hui compris dans son profil
    matchs = {}
    for m in A:
        ch, ca = k(m['home']), k(m['away'])
        hx = []
        for c in (ch, ca):
            L = []
            for x in h2h.get(frozenset((ch, ca)), []):
                cote = 0 if k(x['h']) == c else 1
                L.append(rows_de(x, cote))
            hx.append(L)
        matchs[m['uid']] = {
            'k': [ch, ca], 'bo': int(m.get('meilleur_des') or 3), 'surf': SURF.get(m.get('surface'), 'd'),
            'salle': 1 if m.get('en_salle') else 0,
            'c4': [cours.get(ch) or nom_court4('', m['home']), cours.get(ca) or nom_court4('', m['away'])],
            'r': [rang_frais(C, rangs(n), (maintenant.date() + dt.timedelta(days=1)).isoformat(), 30) for n in (m['home'], m['away'])],
            'e': [int(round(J[c]['elo'])) if c in J and J[c].get('elo') is not None else None for c in (ch, ca)],
            'p': previsions(m), 'h': hx}
        mes = [PF.mesures(c, demain) for c in (ch, ca)]           # 1068 : profil du jour (tous ses matchs connus)
        matchs[m['uid']]['pf'] = [PF.code(c, demain, x) for c, x in zip((ch, ca), mes)]
        matchs[m['uid']]['pm'] = mes
    return {'paquet': 1068, 'genere_le': maintenant.isoformat(timespec='minutes'), 'jour': jour, 'n_niveau': N_NIVEAU,
            'elo_au': (etat or {}).get('dernier_match'), 'stats': list(ORDRE_STATS), 'suivi': suivi_lignes(D),
            'profil': {'min': PROFIL_MIN, 'jours': PROFIL_J, 'seuils': SEUILS},
            'matchs': matchs, 'joueurs': {c: joueurs.get(c, []) for c in sorted(voulus)}}


def version_libre(doc, D):
    """1259 (01/01/2027, Lucas : « il faut qu'on décolle ») — la vitrine de l'accès Plus : le même fichier réduit aux deux
    matchs offerts du jour (match du jour et second match offert, choisis par simulateur/vitrine.py, déjà ouverts à tous
    en entier), et aux seuls joueurs de ces matchs. Servi à tous par le worker en /bc/mpm_tennis_libre.json ; le fichier
    complet reste à l'accès Plus. Pendant l'Open d'Australie, le match offert bascule sur la nuit à venir (vitrine)."""
    off = {x.get('uid') for x in ((D or {}).get('match_du_jour'), (D or {}).get('match_offert')) if isinstance(x, dict) and x.get('uid')}
    M = {u: v for u, v in (doc.get('matchs') or {}).items() if u in off}
    J = doc.get('joueurs') or {}
    cles = sorted({c for v in M.values() for c in (v.get('k') or []) if c in J})
    base = {k: v for k, v in doc.items() if k not in ('matchs', 'joueurs')}
    return {**base, 'libre': 1, 'matchs': M, 'joueurs': {c: J[c] for c in cles}}


def ecrire(doc, sortie):
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    b = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    with open(sortie, 'wb') as f:
        f.write(b)
    return len(b), len(gzip.compress(b, 9))


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    sortie = argv[2] if len(argv) > 2 else os.path.join(racine, '_site', 'bilan_cotes', 'mpm_tennis.json')
    doc = construire(racine)
    brut, gz = ecrire(doc, sortie)
    try:                                                          # 1259 : la vitrine (les deux matchs offerts), à côté
        with open(os.path.join(racine, 'algo', 'donnees.json'), encoding='utf-8') as f:
            D = json.load(f)
    except (OSError, ValueError):
        D = {}
    lib = version_libre(doc, D)
    ecrire(lib, os.path.join(os.path.dirname(os.path.abspath(sortie)), 'mpm_tennis_libre.json'))
    print(f"Match par match offert (1259) : {len(lib['matchs'])} matchs, {len(lib['joueurs'])} joueurs")
    lignes = sum(len(v) for v in doc['joueurs'].values())
    pct = sum(1 for m in doc['matchs'].values() if any((v[1] if k in ('jm', 'st') else (v[0][1] or v[1][1])) for k, v in m['p'].items()))
    pf = sum(1 for m in doc['matchs'].values() for x in m.get('pf') or [] if x is not None and not x.startswith('?'))
    print(f"Match par match (1068) : {len(doc['matchs'])} matchs, {len(doc['joueurs'])} joueurs, {lignes} lignes, "
          f"{pct} matchs avec un % de l'algo, {pf} profils du jour connus · {brut} octets ({gz} compressé)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
