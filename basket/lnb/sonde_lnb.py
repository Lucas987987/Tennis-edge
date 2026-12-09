#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/lnb/sonde_lnb.py — paquet 815 (09/12/2026, Lucas : « Fais la faisabilité de la Betclic Élite »). Sonde lancée À LA
MAIN depuis GitHub : la source officielle du site lnb.fr (api-prod.lnb.fr, jeton anonyme de lnb.fr/api/token, sans clé)
répond-elle depuis un serveur GitHub, que donne-t-elle (calendrier, scores, quarts, feuilles de match, direct) et jusqu'où
remonte l'historique ? Rien n'est écrit dans le dépôt ; un échantillon (formes des réponses, jamais de données en masse)
part en artefact. Le jeton n'est JAMAIS écrit (ni journal, ni échantillon). Aucune cote.

  (a) jeton anonyme (lnb.fr/api/token, durée de vie connue : 15 min) ;
  (b) routes de l'API lues dans les scripts publics du site (le site les appelle lui-même) ;
  (c) saisons : getMainCompetition?year=… de 2005 à l'an prochain → quelles saisons de l'élite existent ;
  (d) matchs : les routes « calendrier / match / feuille / direct » essayées sur une saison récente et une ancienne ;
  (e) secours pour l'historique : basketball-reference et proballers répondent-ils (statut seulement).

Usage : python basket/lnb/sonde_lnb.py [--echantillon DOSSIER]
"""
import argparse
import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

SITE = 'https://www.lnb.fr'
API = 'https://api-prod.lnb.fr'
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
      'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'fr-FR,fr;q=0.9',
      'Origin': SITE, 'Referer': SITE + '/'}
PAGES = ('/', '/elite', '/elite/calendrier', '/elite/resultats', '/elite/classement', '/elite/statistiques')
MOTS_MATCHS = ('calend', 'match', 'game', 'score', 'box', 'pbp', 'play', 'live', 'direct', 'journee', 'round', 'fixture',
               'result')
PARAMS_ID = ('match_external_id', 'matchExternalId', 'match_id', 'matchId', 'external_id', 'id')
MAX_APPELS = 120


class Session:
    """Appels comptés, jeton gardé en mémoire seulement (jamais rendu, jamais écrit)."""

    def __init__(self, get=None):
        self._jeton = None
        self.appels = 0
        self._get = get or brut

    def jeton(self, journal):
        code, x = self._get(SITE + '/api/token', UA)
        self.appels += 1
        j = lire_json(code, x)
        self._jeton = extraire_jeton(j) if j is not None else (x.strip() if code == 200 and 20 <= len(x.strip()) < 4000
                                                                and ' ' not in x.strip() else None)
        journal.append(f"(a) jeton anonyme → {code}, réponse {('JSON, clés ' + ', '.join(sorted(j)[:8])) if isinstance(j, dict) else (str(len(x)) + ' caractères')}"
                       f", jeton {'obtenu' if self._jeton else 'ABSENT'}")
        return bool(self._jeton)

    def api(self, route, params=None, methode='GET'):
        if self.appels >= MAX_APPELS:
            return 'budget', ''
        self.appels += 1
        h = dict(UA)
        if self._jeton:
            h['Authorization'] = 'Bearer ' + self._jeton
        url = f"{API}/{route.lstrip('/')}"
        if methode == 'GET' and params:
            url += '?' + urllib.parse.urlencode(params)
        corps = json.dumps(params or {}).encode() if methode == 'POST' else None
        if corps is not None:
            h['Content-Type'] = 'application/json'
        return self._get(url, h, corps=corps)


def brut(url, headers=None, timeout=30, corps=None):
    time.sleep(0.3)
    try:
        req = urllib.request.Request(url, headers=headers or UA, data=corps, method='POST' if corps is not None else 'GET')
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, ''


def lire_json(code, x):
    try:
        return json.loads(x) if code == 200 and x else None
    except ValueError:
        return None


def extraire_jeton(j):
    """Le jeton dans la réponse de lnb.fr/api/token, quelle que soit la clé (token, access_token, data.token…)."""
    if isinstance(j, str):
        return j if len(j) >= 20 else None
    if isinstance(j, dict):
        for k in ('token', 'access_token', 'accessToken', 'jwt', 'bearer'):
            if isinstance(j.get(k), str) and len(j[k]) >= 20:
                return j[k]
        for v in j.values():
            t = extraire_jeton(v) if isinstance(v, dict) else None
            if t:
                return t
    return None


def forme(x, prof=0):
    """La forme d'un JSON (clés, types, longueurs), jamais les valeurs en masse."""
    if prof > 4:
        return '…'
    if isinstance(x, dict):
        return {k: forme(v, prof + 1) for k, v in list(x.items())[:30]}
    if isinstance(x, list):
        return [len(x), forme(x[0], prof + 1)] if x else [0]
    return type(x).__name__


def scripts_page(html):
    """Les scripts d'une page du site (les routes de l'API y sont écrites)."""
    src = re.findall(r'<script[^>]+src="([^"]+\.js[^"]*)"', html)
    return [s if s.startswith('http') else SITE + ('' if s.startswith('/') else '/') + s for s in src]


RE_ROUTE_API = re.compile(r'api-prod\.lnb\.fr/([A-Za-z][A-Za-z0-9_\-]*/[A-Za-z][A-Za-z0-9_\-]*)(?![A-Za-z0-9_\-]|\.\w)')
RE_ROUTE_REL = re.compile(r'["\'`]/?((?:altrstats|competition|match|matches|teams|team|person|stats|live|common|calendar|'
                          r'event|events|game|games|standing|standings|round|rounds|division|phase|season)/[a-zA-Z][A-Za-z0-9_\-]{2,60})(?![A-Za-z0-9_\-]|\.\w)')


def extraire_routes(texte):
    """Routes de l'API (« dossier/nom ») citées dans un script du site."""
    r = set(RE_ROUTE_API.findall(texte)) | set(RE_ROUTE_REL.findall(texte))
    return sorted(x for x in r if not x.lower().endswith(('.js', '.css', '.png', '.svg', '.jpg', '.webp')))


def trouver(obj, motif, prof=0, n=12):
    """Valeurs des clés dont le nom contient « motif » (ids de compétition, de match…), dans l'ordre, sans doublons."""
    out = []

    def visite(o, p):
        if p > 7 or len(out) >= n:
            return
        if isinstance(o, dict):
            for k, v in o.items():
                if motif in k.lower() and isinstance(v, (str, int)) and v not in out:
                    out.append(v)
                visite(v, p + 1)
        elif isinstance(o, list):
            for v in o[:400]:
                visite(v, p + 1)
    visite(obj, prof)
    return out[:n]


def textes(obj, n=40):
    """Les petits textes d'une réponse (noms de compétitions), pour reconnaître l'élite."""
    out = []

    def visite(o):
        if len(out) >= n:
            return
        if isinstance(o, dict):
            for v in o.values():
                visite(v)
        elif isinstance(o, list):
            for v in o[:200]:
                visite(v)
        elif isinstance(o, str) and 3 <= len(o) <= 60 and o not in out:
            out.append(o)
    visite(obj)
    return out


def est_elite(nom):
    n = str(nom).lower()
    return any(m in n for m in ('elite', 'élite', 'pro a', 'proa', 'jeep')) and not any(m in n for m in ('elite 2', 'élite 2', 'espoir', 'u21'))


# ------------------------------------------------------------------------------------------------- (b)
def sonde_routes(s, journal, ech):
    routes, scripts = set(), []
    for p in PAGES:
        code, html = s._get(SITE + p, UA)
        journal.append(f'(b) page {p} → {code}, {len(html)} caractères')
        routes |= set(extraire_routes(html))
        scripts += [u for u in scripts_page(html) if u not in scripts]
    lus = 0
    for u in scripts[:60]:
        code, js = s._get(u, UA)
        if code == 200:
            lus += 1
            routes |= set(extraire_routes(js))
    routes = sorted(routes)
    journal.append(f'(b) {lus} scripts lus sur {len(scripts)} → {len(routes)} routes : ' + ', '.join(routes[:80]))
    ech['routes'] = routes
    return routes


# ------------------------------------------------------------------------------------------------- (c)
def sonde_saisons(s, journal, ech, annee_max):
    saisons = {}
    for y in range(2005, annee_max + 1):
        code, x = s.api('competition/getMainCompetition', {'year': y})
        j = lire_json(code, x)
        noms = textes(j) if j is not None else []
        ids = trouver(j, 'external_id') if j is not None else []
        saisons[y] = {'code': code, 'elite': [n for n in noms if est_elite(n)][:3], 'ids': ids[:6]}
        if y in (2005, 2015, annee_max) and j is not None:
            ech.setdefault('formes', {})[f'getMainCompetition_{y}'] = forme(j)
    ok = [y for y, v in saisons.items() if v['elite']]
    journal.append(f"(c) saisons avec l'élite : {ok[0] if ok else '—'} → {ok[-1] if ok else '—'} ({len(ok)} saisons) ; "
                   f"codes : " + ' '.join(f'{y}:{v["code"]}' for y, v in saisons.items()))
    ech['saisons'] = saisons
    return saisons


# ------------------------------------------------------------------------------------------------- (d)
def essayer(s, route, params):
    code, x = s.api(route, params)
    if code in (404, 405, 400):
        c2, x2 = s.api(route, params, 'POST')
        if c2 == 200:
            return c2, x2, 'POST'
    return code, x, 'GET'


def sonde_matchs(s, journal, ech, routes, saisons):
    avec = [y for y, v in sorted(saisons.items()) if v['ids']]
    choix = sorted({avec[-1], avec[-2] if len(avec) > 1 else avec[-1], avec[0]}) if avec else []
    candidates = [r for r in routes if any(m in r.lower() for m in MOTS_MATCHS)][:25]
    journal.append(f"(d) {len(candidates)} routes « matchs » à essayer, saisons {choix}")
    ids_match = []
    for y in choix:
        for cid in saisons[y]['ids'][:2]:
            for r in candidates:
                code, x, m = essayer(s, r, {'competition_external_id': cid, 'year': y})
                j = lire_json(code, x)
                if j is None:
                    continue
                ids = trouver(j, 'match') or trouver(j, 'external_id')
                ech.setdefault('formes', {})[f'{r}_{y}'] = forme(j)
                journal.append(f'(d) {r} ({m}, {y}, compétition {cid}) → 200, {len(x)} caractères, ids de match : {ids[:3]}')
                ids_match += [(y, i) for i in ids[:2] if (y, i) not in ids_match]
            if s.appels >= MAX_APPELS:
                break
    # le détail d'un match (feuille, quarts, direct) : chaque route « match » avec l'id d'un match ancien et récent
    vus = set()
    for y, mid in ids_match[:4]:
        for r in candidates:
            for p in PARAMS_ID:
                code, x, m = essayer(s, r, {p: mid})
                j = lire_json(code, x)
                if j is None:
                    continue
                cle = f'{r}?{p}'
                if cle not in vus:
                    vus.add(cle)
                    t = json.dumps(j).lower()
                    indices = [k for k in ('quarter', 'periode', 'period', 'q1', 'minutes', 'boxscore', 'players', 'joueurs',
                                           'play_by_play', 'actions', 'live', 'status', 'overtime', 'prolong') if k in t]
                    ech.setdefault('formes', {})[f'detail_{cle}_{y}'] = forme(j)
                    journal.append(f'(d) détail {cle} ({m}, match {mid} de {y}) → 200, {len(x)} caractères, contient : {indices}')
                break
            if s.appels >= MAX_APPELS:
                break
    journal.append(f'(d) appels à l\'API : {s.appels} (plafond {MAX_APPELS})')


# ------------------------------------------------------------------------------------------------- (e)
def sonde_secours(s, journal):
    for u in ('https://www.basketball-reference.com/international/france-lnb-pro-a/',
              'https://www.proballers.com/fr/basketball/ligue/3/france-jeep-elite'):
        code, x = s._get(u, UA)
        journal.append(f'(e) {u.split("/")[2]} → {code}, {len(x)} caractères')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--echantillon', default='/tmp/sonde_lnb')
    a = ap.parse_args(argv)
    os.makedirs(a.echantillon, exist_ok=True)
    journal, ech, s = [], {}, Session()
    annee_max = dt.date.today().year + 1
    etapes = [('a', lambda: s.jeton(journal))]
    etapes.append(('b', lambda: sonde_routes(s, journal, ech)))
    etapes.append(('c', lambda: sonde_saisons(s, journal, ech, annee_max)))
    etapes.append(('d', lambda: sonde_matchs(s, journal, ech, ech.get('routes', []), ech.get('saisons', {}))))
    etapes.append(('e', lambda: sonde_secours(s, journal)))
    for cle, f in etapes:
        try:
            f()
        except Exception as e:  # noqa: BLE001
            journal.append(f'({cle}) erreur {type(e).__name__} {e}')
    with open(os.path.join(a.echantillon, 'sonde_lnb.json'), 'w', encoding='utf-8') as f:
        json.dump({'journal': journal, **ech}, f, ensure_ascii=False, indent=1, default=str)
    print('\n'.join(journal))


if __name__ == '__main__':
    main()
