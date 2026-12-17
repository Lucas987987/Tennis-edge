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
    if (r.get('stats') or {}).get('ALL'):
        try:
            fr = FE.feuille_reelle(r, False, P.get(r.get('id')))
        except (TypeError, ValueError, KeyError, IndexError, ZeroDivisionError):
            fr = None
        if fr:
            stats = [[fr[0][i][k] for k in ('aces', 'doubles_fautes', 'breaks')] for i in (0, 1)]
    texte = str(r.get('surface') or '')
    return {'id': r.get('id'), 'date': str(r['jour'])[:10], 'ordre': FE.ordre_tour(r.get('tour')),
            'h': h['nom'], 'a': a['nom'], 'h4': nom_court4(h.get('court'), h['nom']), 'a4': nom_court4(a.get('court'), a['nom']),
            'surf': SURF.get(FE.surface_de(texte), 'd'), 'salle': 1 if 'indoor' in texte.lower() else 0,
            'sets': sets, 'v': r['vainqueur'], 'stats': stats, 'circuit': FE.circuit_de(r.get('categorie'))}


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


def ligne(x, cote, rang, elo_adv):
    """[date, adversaire (4 lettres), rang adv., Elo adv., surface, salle, jeux du match, jeux gagnés, aces, doubles
    fautes, breaks, sets] vu du joueur (cote 0 = home de la feuille, 1 = away)."""
    s = x['sets']
    jm = sum(a + b for a, b in s)
    jg = sum((a if cote == 0 else b) for a, b in s)
    st = x['stats'][cote] if x['stats'] else [None, None, None]
    return [x['date'], x['a4'] if cote == 0 else x['h4'], rang, None if elo_adv is None else int(round(elo_adv)),
            x['surf'], x['salle'], jm, jg, st[0], st[1], st[2], len(s)]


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

    def rows_de(x, cote):
        adv = x['a'] if cote == 0 else x['h']
        e = PRE.get(x['id'], (None, None))[1 - cote] if x['date'] >= elo0 else None
        return ligne(x, cote, rang_frais(C, rangs(adv), x['date']), e)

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
    return {'paquet': 1066, 'genere_le': maintenant.isoformat(timespec='minutes'), 'jour': jour, 'n_niveau': N_NIVEAU,
            'elo_au': (etat or {}).get('dernier_match'), 'stats': list(ORDRE_STATS), 'suivi': suivi_lignes(D),
            'matchs': matchs, 'joueurs': {c: joueurs.get(c, []) for c in sorted(voulus)}}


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
    lignes = sum(len(v) for v in doc['joueurs'].values())
    pct = sum(1 for m in doc['matchs'].values() if any((v[1] if k in ('jm', 'st') else (v[0][1] or v[1][1])) for k, v in m['p'].items()))
    print(f"Match par match (1066) : {len(doc['matchs'])} matchs, {len(doc['joueurs'])} joueurs, {lignes} lignes, "
          f"{pct} matchs avec un % de l'algo · {brut} octets ({gz} compressé)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
