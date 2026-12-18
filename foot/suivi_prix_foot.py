#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
foot/suivi_prix_foot.py — paquet 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi » ; collecte foot acceptée
au paquet 1061 « pour de vraies courbes de prix », à lancer APRÈS le renouvellement du quota). LE SUIVI DU PRIX DE
RÉFÉRENCE 1 N 2 DES MATCHS DE FOOT DU SITE, chez le fournisseur payant du tennis et du basket (même clé, même client
scripts/oddspapi_v5.py), pour que les courbes de la fiche d'un match (foot/prix_direct_foot.py → /bc/foot_direct.json,
/bc/foot_mdj.json) aient un point toutes les quelques heures au lieu des 2 ou 3 photos par semaine de football-data.

Une INFORMATION, jamais un conseil : aucune sélection, aucun rendement. L'algo foot n'est pas touché (il reste
indépendant des prix) et RIEN n'entre dans foot/brut. La source n'est jamais nommée sur le site.

RÈGLE ÉCRITE AVANT LE CODE
  - Compétitions : les 7 championnats publiés (collecte_foot.DIVS : F1, E0, D1, I1, SP1, F2, E1) et les 3 coupes
    d'Europe du site (CL, EL, ECL). Programme : NOTRE calendrier (les matchs du site, site/algo/foot.json au coffre,
    lecture seule) — 0 requête pour savoir qui joue.
  - sonde (à la main, une fois, après le renouvellement ; 5 requêtes au plus, poste « sondes » du quota commun) :
    /sports (le football), /tournaments (l'identifiant de chaque compétition : catégorie + nom, une seule candidate
    sinon rien pour cette compétition ; variable FOOT_PRIX_TOURNOIS « E0=17,CL=7 » pour forcer), /markets (le marché
    1 N 2 du temps réglementaire par son nom) puis 1 à 2 lectures de prix à venir pour le CONFIRMER par sa forme
    (3 issues ; somme des inverses entre 1,00 et 1,15 ; ordre 1, N, 2 par les étiquettes home/draw/away, sinon par
    identifiant croissant). Tout est clair : prive/foot/cotes/oddspapi_config.json est écrit et la collecte peut
    démarrer. Sinon rien n'est écrit : suivi et avant ne font RIEN et ne dépensent rien. Rapport complet (privé) :
    prive/foot/cotes/oddspapi_sonde.json ; journal : codes de compétitions et nombres seulement.
  - suivi (4 passages par jour, foot_prix.yml) : les compétitions qui ont un match du site dans (30 min, SUIVI_H h] ;
    UNE requête par compétition (/fixtures/odds/main?tournamentId=…, référence seule), qui rend tous ses matchs.
    Aucune compétition proche : 0 requête.
  - avant (lancé par le worker chaque heure, à la minute 50, quand un coup d'envoi tombe dans 40 à 100 minutes) : UNE
    requête (fixtureIds groupés, toutes compétitions) pour les matchs qui commencent dans (5 min, AVANT_MIN min] et dont
    l'identifiant chez la source est déjà connu (appris par le suivi). Rien de connu : 0 requête.
  - Rattachement match du site ↔ match de la source : même compétition, coup d'envoi à TOL_H heures au plus, puis les
    noms (normalisés comme foot/espn_foot._norm : mots, préfixes, sigles, puis ressemblance) ; chaque match du site prend
    au plus une fiche et chaque fiche au plus un match, et seulement si la meilleure est nettement devant la suivante.
    Les noms rattachés sûrement sont appris (prive/foot/cotes/oddspapi_noms.json). Jamais deviné : sans rattachement
    sûr, rien pour ce match.
  - Points : dans la MÊME garde que les relevés de football-data (prive/foot/cotes/prix.json, format h : [[t, p1, pN,
    p2]], fonction foot/prix_direct_foot.ajouter : un point seulement si un prix a changé, jamais au coup d'envoi ou
    après, « vu » = dernière lecture). Un match suivi ici est marqué src = « op » : le relevé de football-data ne lui
    ajoute plus de point (sa photo, plus ancienne que notre lecture, ferait un faux mouvement).
  - Créneaux pour le worker : prive/foot/cotes/debuts_op.json {debuts : coups d'envoi des 48 h des matchs dont la fiche
    est connue}.
  - Quota : poste « foot » du quota commun (scripts/quota_oddspapi.py : 900 requêtes par mois, rang 4) ; la garde est
    regardée avant CHAQUE requête ; refus = arrêt propre. Au plus MAX_REQ requêtes par passage.
  - Activation automatique à partir du DEBUT (26/12/2026, date du renouvellement donnée par Lucas ; variable
    FOOT_PRIX_DEBUT pour la changer) : avant, suivi et avant ne font rien (0 requête).
  - COÛT ESTIMÉ (janvier) : environ 80 jours-compétition par mois × 3 à 4 passages ≈ 300 requêtes, + environ 100 relevés
    d'avant-match (un par heure de coups d'envoi) ≈ 400 à 450 par mois ; 900 au plus (la part).
  - Journal (public) : des nombres et des codes de compétitions — jamais un prix, une équipe, un nom de book ou de
    source. Le workflow le lance en plus sous scripts/discret.py.

Usage : python foot/suivi_prix_foot.py <sonde|suivi|avant>
"""
import datetime as dt
import difflib
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
sys.path.insert(0, ICI)
import cotes_basket as CB  # noqa: E402 — lecture tolérante des réponses, coffre, Telegram, résumé (même fournisseur)
import prix_direct_foot as PDF  # noqa: E402 — la garde des points et son format

PAQUET = 1072
PREFIXE = 'prive/foot/cotes/'
CLE_CONFIG = PREFIXE + 'oddspapi_config.json'
CLE_SONDE = PREFIXE + 'oddspapi_sonde.json'
CLE_IDS = PREFIXE + 'oddspapi_ids.json'
CLE_NOMS = PREFIXE + 'oddspapi_noms.json'
CLE_DEBUTS = PREFIXE + 'debuts_op.json'
BOOK = 'pinnacle'
DEBUT = os.environ.get('FOOT_PRIX_DEBUT', '').strip() or '2026-12-26'
CHAMPIONNATS = ('F1', 'E0', 'D1', 'I1', 'SP1', 'F2', 'E1')     # collecte_foot.DIVS
COUPES = ('CL', 'EL', 'ECL')                                    # previsions_foot.COUPES
CODES = CHAMPIONNATS + COUPES
SUIVI_H = 18
AVANT_MIN = 150
TOL_H = 3
HORIZON_DEBUTS_H = 48
MAX_REQ = 12
MAX_SONDE = 5
UTC = dt.timezone.utc

# (catégorie, nom) — expressions écrites pour les noms usuels des catalogues ; une seule candidate, sinon rien
MOTIFS = {
    'F1': (r'^france$', r'^ligue\s*1\b'),
    'F2': (r'^france$', r'^ligue\s*2\b'),
    'E0': (r'^england$', r'^premier\s*league$'),
    'E1': (r'^england$', r'^championship$'),
    'D1': (r'^germany$', r'^bundesliga$'),
    'I1': (r'^italy$', r'^serie\s*a$'),
    'SP1': (r'^spain$', r'^(la\s*liga|laliga)\b'),
    'CL': (r'international|europe|uefa|world', r'^(uefa\s*)?champions\s*league$'),
    'EL': (r'international|europe|uefa|world', r'^(uefa\s*)?europa\s*league$'),
    'ECL': (r'international|europe|uefa|world', r'^(uefa\s*)?(europa\s*)?conference\s*league$'),
}
EXCLUS = re.compile(r'women|femin|youth|u\s*-?\s*\d\d|reserve|srl|simulat|e-?soccer|virtual|cyber|amateur|qualif|play-?off'
                    r'|cup|super\s*cup|2\.|ii\b', re.I)
NOM_1N2 = re.compile(r'^(1\s*x\s*2|full[\s-]*time[\s-]*result|match[\s-]*result|3[\s-]*way|1\s*n\s*2|fulltime\s*result)$', re.I)
NON_1N2 = re.compile(r'half|1st|2nd|corner|card|booking|minute|handicap|period|extra|overtime|penalt|double|draw\s*no|'
                     r'interval|goal|score|both|odd|even|total|over|under', re.I)


def _iso(d):
    return d.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def _quand(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def actif(maintenant, debut=None):
    """La collecte automatique ne démarre qu'à partir de DEBUT (date UTC)."""
    try:
        d = dt.date.fromisoformat(debut or DEBUT)
    except ValueError:
        return False
    return maintenant.astimezone(UTC).date() >= d


# ------------------------------------------------------------------------------------------------ sonde
def trouver_sport(sports):
    for d in CB._dicts(sports):
        i, n = d.get('sportId', d.get('id')), CB._nom(d, 'sportName', 'name', 'slug')
        if i is not None and re.search(r'soccer|football', n, re.I) and not re.search(
                r'american|australian|aussie|e-?soccer|e-?football|futsal|beach|virtual|simulat|gaelic|canadian', n, re.I):
            return i
    return None


def trouver_tournois(tournois):
    """{code: [(id, nom, catégorie)]} — les candidates de chaque compétition (exclusions faites)."""
    out = {c: [] for c in CODES}
    vus = set()
    for d in CB._dicts(tournois):
        i, n = d.get('tournamentId', d.get('id')), CB._nom(d, 'tournamentName', 'name')
        if i is None or not n or (i, n) in vus:
            continue
        vus.add((i, n))
        cat = CB._nom(d, 'categoryName', 'countryName', 'category', 'country', 'categorySlug')
        nn = n.strip()
        for c, (mc, mn) in MOTIFS.items():
            if not re.search(mn, nn, re.I) or not re.search(mc, cat.strip(), re.I):
                continue
            if EXCLUS.search(re.sub(mn, '', nn, flags=re.I)) or re.search(r'women|youth|srl|simulat', cat, re.I):
                continue
            out[c].append((i, nn, cat))
    return out


def choisir_tournois(T, forcer=''):
    """({code: id} des compétitions à UNE candidate, ou forcées par FOOT_PRIX_TOURNOIS), [codes ambigus], [introuvables]."""
    choix, ambigus, absents = {}, [], []
    for c in CODES:
        L = T.get(c) or []
        if len(L) == 1:
            choix[c] = L[0][0]
        elif L:
            ambigus.append(c)
        else:
            absents.append(c)
    for x in str(forcer or '').split(','):
        k, _, v = x.partition('=')
        k, v = k.strip(), v.strip()
        if k in CODES and v:
            choix[k] = int(v) if v.isdigit() else v
            ambigus = [a for a in ambigus if a != k]
            absents = [a for a in absents if a != k]
    return choix, ambigus, absents


def marches_1n2(marches):
    """{marketId: nom} des marchés dont le nom est celui du 1 N 2 du temps réglementaire."""
    return {m: n for m, n in CB.noms_marches(marches).items() if NOM_1N2.search(n.strip()) and not NON_1N2.search(n)}


def _trois(fx, mid, book=BOOK):
    """Les entrées actives du marché mid pour le book (lignes secondaires écartées)."""
    return [v for v in CB._cotes_book(fx, book) if v.get('marketId') == mid and v.get('active', True)
            and v.get('marketActive', True) and v.get('mainLine') is not False and v.get('price') not in (None, 0)]


def confirmer_marche(fixtures, cands, book=BOOK, n_min=2):
    """(marketId, [issue 1, issue N, issue 2], ordre) — le candidat confirmé par la forme, ou None (jamais deviné)."""
    bons = []
    for mid in sorted(cands, key=str):
        n, ordres = 0, set()
        for fx in fixtures or []:
            L = _trois(fx, mid, book)
            ids = sorted({v.get('outcomeId') for v in L if v.get('outcomeId') is not None}, key=str)
            if len(ids) != 3:
                continue
            lab = {str(v.get('bookmakerOutcomeId') or '').lower(): v.get('outcomeId') for v in L}
            if {'home', 'draw', 'away'} <= set(lab):
                o, ordre = [lab['home'], lab['draw'], lab['away']], 'etiquettes'
            else:
                o, ordre = sorted(ids, key=lambda x: (not isinstance(x, int), x)), 'identifiants'
            p = {v.get('outcomeId'): v.get('price') for v in L}
            try:
                s = sum(1 / float(p[i]) for i in o)
            except (TypeError, ValueError, ZeroDivisionError, KeyError):
                continue
            if 1.0 <= s <= 1.15:
                n += 1
                ordres.add((tuple(o), ordre))
        if n >= n_min and len(ordres) == 1:
            (o, ordre), = ordres
            bons.append((mid, list(o), ordre))
    return bons[0] if len(bons) == 1 else None


def sonde(cf, api, maintenant, journal=print, garde=None, environ=None, envoyer=CB.envoyer_telegram):
    environ = os.environ if environ is None else environ
    faites = [0]

    def appel(chemin, params):
        if faites[0] >= MAX_SONDE or (garde is not None and not garde.peut(1)):
            return None, None
        faites[0] += 1
        return api(chemin, params)
    rapport = {'paquet': PAQUET, 'le': _iso(maintenant)}
    sports, _ = appel('/sports', None)
    sid = trouver_sport(sports)
    rapport['sport_id'] = sid
    config = None
    if sid is not None:
        tournois, _ = appel('/tournaments', {'sportId': sid})
        T = trouver_tournois(tournois)
        choix, ambigus, absents = choisir_tournois(T, environ.get('FOOT_PRIX_TOURNOIS', ''))
        rapport.update({'candidats': T, 'choix': choix, 'ambigus': ambigus, 'introuvables': absents})
        marches, _ = appel('/markets', {'sportId': sid})
        cands = marches_1n2(marches)
        rapport['marches_candidats'] = {str(k): v for k, v in cands.items()}
        fixtures = []
        for c in [x for x in ('E0', 'SP1', 'I1', 'D1', 'F1', 'E1', 'F2', 'CL', 'EL', 'ECL') if x in choix][:2]:
            data, st = appel('/fixtures/odds/main', {'tournamentId': choix[c], 'bookmakers': BOOK})
            F = CB._fixtures(data)
            rapport.setdefault('lectures', {})[c] = {'matchs': len(F), 'statut': st}
            fixtures += F
            if len(F) >= 2:
                break
        m = confirmer_marche(fixtures, cands) if cands else None
        if m and any(c in choix for c in CHAMPIONNATS):
            config = {'paquet': PAQUET, 'le': _iso(maintenant), 'sport_id': sid, 'book': BOOK, 'tournois': choix,
                      'marche': {'id': m[0], 'issues': m[1], 'ordre': m[2], 'nom': cands.get(m[0], '')}}
            CB._ecrire(cf, CLE_CONFIG, config)
    rapport['config'] = config
    rapport['requetes'] = faites[0]
    CB._ecrire(cf, CLE_SONDE, rapport)
    ch = sorted(c for c in (rapport.get('choix') or {}))
    ligne = (f"::warning::sonde prix foot : {'configuration écrite' if config else 'pas concluante, rien écrit'} — "
             f"sport {'trouvé' if sid is not None else 'introuvable'}, compétitions reconnues {len(ch)}/{len(CODES)} "
             f"({','.join(ch) or 'aucune'}), ambiguës {','.join(rapport.get('ambigus') or []) or 'aucune'}, "
             f"marché 1 N 2 {'confirmé (' + config['marche']['ordre'] + ')' if config else 'non confirmé'}, "
             f"{faites[0]} requête(s)")
    journal(ligne)
    CB._resume(['## Sonde du suivi des prix foot', '', ligne.replace('::warning::', '')])
    envoyer('⚽ ' + ligne.replace('::warning::', ''))
    return config


# ------------------------------------------------------------------------------------------------ rattachement
def _norm(nom):
    try:
        import espn_foot as ES
        return ES._norm(nom)
    except Exception:  # noqa: BLE001
        t = re.sub(r'[^a-z0-9]+', ' ', str(nom or '').lower())
        return ' '.join(t.split())


def ressemblance(a, b):
    """0 à 1 : mêmes mots normalisés, mots de l'un dans l'autre (préfixes de 3 lettres et plus, sigles), sinon difflib."""
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ma, mb = a.split(), b.split()
    court, long_ = (ma, mb) if len(ma) <= len(mb) else (mb, ma)
    sigle = ''.join(w[0] for w in long_)

    def pris(w):
        return any(w == x or (len(w) >= 3 and (x.startswith(w) or w.startswith(x)) and len(x) >= 3) for x in long_) \
            or (len(w) >= 2 and w in sigle)
    part = sum(1 for w in court if pris(w)) / len(court)
    return max(0.9 * part, difflib.SequenceMatcher(None, a, b).ratio())


def relier(site, fixtures, table=None, tol_h=TOL_H):
    """{id du site: fixture} — sûrs seulement ; et les paires de noms apprises {nom source: nom du site}."""
    table = table or {}
    notes = []
    for m in site:
        for fx in fixtures or []:
            pr = fx.get('participants') or {}
            p1, p2 = pr.get('participant1Name') or '', pr.get('participant2Name') or ''
            try:
                st = dt.datetime.fromtimestamp(int(fx.get('startTime')), UTC)
            except (TypeError, ValueError, OverflowError):
                continue
            if abs((st - m['debut']).total_seconds()) > tol_h * 3600 or not p1 or not p2:
                continue
            s1 = 1.0 if table.get(p1) == m['dom'] else ressemblance(p1, m['dom'])
            s2 = 1.0 if table.get(p2) == m['ext'] else ressemblance(p2, m['ext'])
            if min(s1, s2) < 0.3:
                continue
            notes.append(((s1 + s2) / 2, min(s1, s2), m['id'], str(fx.get('fixtureId')), fx, p1, p2, m))
    par_site = {}
    for n in notes:
        par_site.setdefault(n[2], []).append(n)
    sur = []
    for sid, L in par_site.items():
        L.sort(key=lambda x: -x[0])
        if L[0][0] >= 0.6 and (len(L) == 1 or L[0][0] - L[1][0] >= 0.15):
            sur.append(L[0])
    compte = {}
    for n in sur:
        compte[n[3]] = compte.get(n[3], 0) + 1
    out, apprises = {}, {}
    for moy, mini, sid, fid, fx, p1, p2, m in sur:
        if compte[fid] != 1:
            continue                                         # une fiche réclamée par deux matchs : aucun des deux
        out[sid] = fx
        if moy >= 0.8 and mini >= 0.6:
            apprises[p1], apprises[p2] = m['dom'], m['ext']
    return out, apprises


def prix_1n2(fx, config):
    """[p1, pN, p2] de la référence, ou None (absent, ambigu, incohérent)."""
    mid, o = config['marche']['id'], config['marche']['issues']
    P = {i: set() for i in o}
    for v in _trois(fx, mid, config.get('book', BOOK)):
        if v.get('outcomeId') in P:
            try:
                P[v['outcomeId']].add(round(float(v['price']), 3))
            except (TypeError, ValueError):
                pass
    if any(len(s) != 1 for s in P.values()):
        return None
    p = [PDF._prix(next(iter(P[i]))) for i in o]
    if any(x is None for x in p) or not 0.97 <= sum(1 / x for x in p) <= 1.5:
        return None
    return p


# ------------------------------------------------------------------------------------------------ programme (0 requête)
def matchs_site(doc, codes, maintenant, bas_min, haut_min):
    """[{id, div, debut, dom, ext}] des matchs du site des compétitions données, début dans (bas, haut] minutes."""
    out, vus = [], set()
    for m in (doc.get('matchs') if isinstance(doc, dict) else None) or []:
        if not isinstance(m, dict) or not isinstance(m.get('id'), str) or m['id'] in vus:
            continue
        div = m.get('div') or m['id'].split(':', 1)[0]
        if div not in codes or 'score' in m or m.get('fini') is True:
            continue
        d = _quand(m.get('debut'))
        if d is None or not (maintenant + dt.timedelta(minutes=bas_min) < d <= maintenant + dt.timedelta(minutes=haut_min)):
            continue
        dom, ext = m.get('dom'), m.get('ext')
        if not dom or not ext:
            parts = m['id'].split(':')
            if len(parts) >= 4:
                dom, ext = parts[2], parts[3]
        if not dom or not ext:
            continue
        vus.add(m['id'])
        out.append({'id': m['id'], 'div': div, 'debut': d, 'dom': dom, 'ext': ext})
    return out


def ranger(cf, releves, maintenant):
    """Ajoute les relevés {id: (début, [p1, pN, p2])} à la garde commune ; marque src « op ». → points ajoutés."""
    garde = CB._lire(cf, PDF.CLE_GARDE, None)
    if garde is None and cf.get(PDF.CLE_GARDE):
        return None                                          # présente mais illisible : jamais réécrite par du vide
    garde = garde if isinstance(garde, dict) else {'paquet': PDF.PAQUET, 'matchs': {}}
    ajoutes, _ = PDF.ajouter(garde, releves, maintenant)
    for k in releves:
        e = (garde.get('matchs') or {}).get(k)
        if isinstance(e, dict):
            e['src'] = 'op'
    CB._ecrire(cf, PDF.CLE_GARDE, garde)
    return ajoutes


def _ids(cf, maintenant):
    D = CB._lire(cf, CLE_IDS, {}) or {}
    lim = maintenant - dt.timedelta(days=1)
    return {k: v for k, v in D.items() if isinstance(v, list) and len(v) >= 3 and (_quand(v[1]) or lim) > lim}


def ecrire_debuts(cf, ids, maintenant):
    deb = sorted({v[1] for v in ids.values() if maintenant < (_quand(v[1]) or maintenant)
                  <= maintenant + dt.timedelta(hours=HORIZON_DEBUTS_H)})
    CB._ecrire(cf, CLE_DEBUTS, {'paquet': PAQUET, 'maj': _iso(maintenant), 'debuts': deb})
    return deb


# ------------------------------------------------------------------------------------------------ modes
def _avant_tout(cf, maintenant, journal, qui):
    if not actif(maintenant):
        journal(f'suivi des prix foot ({qui}) : inactif jusqu\'au {DEBUT}, 0 requête')
        return None, 'inactif'
    config = CB._lire(cf, CLE_CONFIG)
    if not isinstance(config, dict) or not config.get('tournois') or not (config.get('marche') or {}).get('issues'):
        journal(f'suivi des prix foot ({qui}) : pas de configuration (lance la sonde), 0 requête')
        return None, 'sans_config'
    return config, None


def suivi(cf, api, maintenant, journal=print, garde=None, site=None):
    config, st = _avant_tout(cf, maintenant, journal, 'suivi')
    if config is None:
        return st
    site = site if site is not None else (CB._lire(cf, PDF.CLE_SITE, {}) or {})
    codes = [c for c in CODES if c in config['tournois']]
    proches = matchs_site(site, codes, maintenant, 30, SUIVI_H * 60)
    comps = [c for c in codes if any(m['div'] == c for m in proches)]
    ids = _ids(cf, maintenant)
    if not comps:
        ecrire_debuts(cf, ids, maintenant)
        journal(f'suivi des prix foot : aucune compétition avec un match dans les {SUIVI_H} h, 0 requête')
        return 'rien'
    table = CB._lire(cf, CLE_NOMS, {}) or {}
    releves, requetes, relies, sans, arret = {}, 0, 0, 0, None
    for c in comps:
        if requetes >= MAX_REQ:
            arret = f'plafond du passage ({MAX_REQ})'
            break
        if garde is not None and not garde.peut(1):
            arret = garde.raison
            journal(garde.ligne('suivi des prix foot'))
            break
        data, s = api('/fixtures/odds/main', {'tournamentId': config['tournois'][c], 'bookmakers': config.get('book', BOOK)})
        requetes += 1
        site_c = [m for m in proches if m['div'] == c]
        lies, apprises = relier(site_c, CB._fixtures(data), table.get(c))
        if apprises:
            table.setdefault(c, {}).update(apprises)
        for m in site_c:
            fx = lies.get(m['id'])
            if fx is None:
                sans += 1
                continue
            relies += 1
            ids[m['id']] = [str(fx.get('fixtureId')), _iso(m['debut']), c]
            p = prix_1n2(fx, config)
            if p:
                releves[m['id']] = (m['debut'], p)
    ajoutes = ranger(cf, releves, maintenant) if releves else 0
    CB._ecrire(cf, CLE_IDS, ids)
    CB._ecrire(cf, CLE_NOMS, table)
    deb = ecrire_debuts(cf, ids, maintenant)
    journal(f"suivi des prix foot : {len(comps)} compétition(s) proche(s) ({','.join(comps)}), {requetes} requête(s), "
            f"{relies} match(s) rattaché(s), {sans} sans rattachement sûr, {len(releves)} avec un prix, "
            f"{ajoutes if ajoutes is not None else 0} point(s) ajouté(s), {len(deb)} coup(s) d'envoi suivi(s)"
            + (f" — arrêt : {arret}" if arret else ''))
    return 'ok' if requetes else 'quota'


def avant(cf, api, maintenant, journal=print, garde=None):
    config, st = _avant_tout(cf, maintenant, journal, 'avant')
    if config is None:
        return st
    ids = _ids(cf, maintenant)
    a_faire = {k: v for k, v in ids.items() if v[2] in config['tournois']
               and maintenant + dt.timedelta(minutes=5) < (_quand(v[1]) or maintenant) <= maintenant + dt.timedelta(minutes=AVANT_MIN)}
    if not a_faire:
        journal('suivi des prix foot (avant) : aucun match connu proche du coup d\'envoi, 0 requête')
        return 'rien'
    if garde is not None and not garde.peut(1):
        journal(garde.ligne('suivi des prix foot (avant)'))
        return 'quota'
    fids = sorted({v[0] for v in a_faire.values()})
    data, s = api('/fixtures/odds/main', {'fixtureIds': ','.join(fids), 'bookmakers': config.get('book', BOOK)})
    par_id = {str(fx.get('fixtureId')): fx for fx in CB._fixtures(data)}
    releves = {}
    for k, v in a_faire.items():
        fx = par_id.get(v[0])
        p = prix_1n2(fx, config) if fx else None
        if p:
            releves[k] = (_quand(v[1]), p)
    ajoutes = ranger(cf, releves, maintenant) if releves else 0
    journal(f'suivi des prix foot (avant) : {len(a_faire)} match(s), 1 requête, {len(releves)} avec un prix, '
            f'{ajoutes if ajoutes is not None else 0} point(s) ajouté(s)')
    return 'ok'


def main(argv):
    mode = (argv[1] if len(argv) > 1 else 'suivi').strip() or 'suivi'
    import r2_io
    cf = r2_io.client(quiet=True)
    if cf is None:
        print('::warning::suivi des prix foot : coffre R2 indisponible, rien fait')
        return 0
    import oddspapi_v5 as ov
    import quota_oddspapi as Q
    os.environ.setdefault('ODDS_RETRIES', '1')
    if not ov.KEY:
        print('::warning::suivi des prix foot : clé du fournisseur absente, rien fait')
        return 0
    api = lambda chemin, params: ov.api_get(chemin, params)  # noqa: E731
    maintenant = dt.datetime.now(UTC)
    if mode == 'sonde':
        sonde(cf, api, maintenant, garde=Q.garde('sondes', ov=ov, cf=cf))
    elif mode == 'avant':
        avant(cf, api, maintenant, garde=Q.garde('foot', ov=ov, cf=cf))
    else:
        suivi(cf, api, maintenant, garde=Q.garde('foot', ov=ov, cf=cf))
    print(f'suivi des prix foot : {ov.REQUETES_RESEAU} requête(s)')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except Exception as e:  # noqa: BLE001 — jamais bloquant, rien de privé dans le journal
        print(f'::warning::suivi des prix foot impossible ({type(e).__name__})')
        sys.exit(0)
