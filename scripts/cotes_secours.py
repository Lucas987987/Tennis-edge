#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cotes_secours.py — 1117 (23/12/2026, Lucas : « une alternative gratuite […] avec une recherche par heure »).

Relevé de SECOURS des cotes d'avant-match, tiré de TennisApi (abonnement déjà payé pour les feuilles de match), pour
garder un historique quand OddsPapi est arrêté. PRIVÉ : tout va au coffre R2, rien dans le dépôt, rien dans l'algo.

  1. la liste des matchs à venir : matchs_tennisapi.collecter (ATP, WTA, WTA 125, Challenger ; pas d'ITF) ;
  2. par match, /api/tennis/event/{id}/odds/1/all : TOUS les marchés renvoyés sont gardés (règle du 17/12/2026) ;
  3. 1118 (23/12/2026, Lucas : « juste utiliser mon autre api pour récupérer des cotes avec le quota disponible ») : un
     passage toutes les 5 min (boucle dans le run, lancé toutes les 30 min). Relevé dû : dernière heure → à chaque
     passage ; de 1 h à 6 h → 30 min ; de 6 h à 24 h → 1 h ; au-delà → 6 h ; les plus proches d'abord. S'il reste du
     quota, il sert à relire plus souvent les matchs des 24 h, les plus anciennement lus d'abord ;
  4. prive/cotes_secours/AAAA-MM-JJ.jsonl.gz (jour UTC du relevé, ajout seul) et prive/cotes_secours/etat.json.

ATTENTION : ce fournisseur donne les cotes d'UN bookmaker grand public, pas de Pinnacle. Ces relevés ne doivent JAMAIS
être mélangés aux courbes ni aux clôtures existantes (CLV, hypothèses gelées) : source « tennisapi_1 » sur chaque ligne.

QUOTA DISPONIBLE : (quota restant du jour − COTES_RESERVE) réparti sur les passages qui restent avant sa remise à zéro,
60 requêtes au plus par passage (part()). La réserve (5 000) reste au direct du site, aux pronostics et aux feuilles : si
elle est entamée, le relevé s'arrête. Un arrêt de quota n'est pas une panne (code 0).

Usage : python scripts/cotes_secours.py [minutes de boucle]     Env : RAPIDAPI_KEY, R2_*, COTES_RESERVE, TELEGRAM_*
"""
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feuilles_match as FM  # noqa: E402
import matchs_tennisapi as MT  # noqa: E402

PREFIXE = 'prive/cotes_secours/'
ETAT = PREFIXE + 'etat.json'
SOURCE = 'tennisapi_1'
RESERVE = int(os.environ.get('COTES_RESERVE', '5000'))
BUDGET = 700                                            # garde-fou du run entier (la vraie limite est part())
PAS_MIN = 5                                             # un passage toutes les 5 minutes
MAX_PASSAGE = 60
MARGE_MIN = 2                                           # un passage un peu en avance compte quand même


def decimale(x):
    """« 4/5 » → 1.8 ; « 1.8 » → 1.8 ; illisible → None."""
    try:
        s = str(x).strip()
        if '/' in s:
            a, b = s.split('/')
            v = 1 + float(a) / float(b)
        else:
            v = float(s)
        return round(v, 3) if v > 1 else None
    except (ValueError, ZeroDivisionError):
        return None


def marches(doc):
    out = []
    for m in (doc or {}).get('markets') or []:
        ch = [[c.get('name'), decimale(c.get('fractionalValue')), decimale(c.get('initialFractionalValue'))]
              for c in m.get('choices') or []]
        if ch:
            out.append({'id': m.get('marketId'), 'nom': m.get('marketName'), 'groupe': m.get('marketGroup'),
                        'periode': m.get('marketPeriod'), 'ligne': m.get('choiceGroup'), 'direct': bool(m.get('isLive')),
                        'suspendu': bool(m.get('suspended')), 'issues': ch})
    return out


def vainqueur(L):
    """([cote 1, cote 2], [ouverture 1, ouverture 2]) du marché « vainqueur du match », ou (None, None)."""
    for m in L:
        d = {str(c[0]): c for c in m['issues']}
        if m['direct'] or m['ligne'] or set(d) != {'1', '2'}:
            continue
        if m['id'] == 1 or FM.norm(m['nom']) in ('full time', 'match winner', 'winner', 'home/away'):
            v = [d['1'][1], d['2'][1]]
            return (v, [d['1'][2], d['2'][2]]) if all(v) else (None, None)
    return None, None


def part(restant, reset_s):
    """Requêtes permises à ce passage : le quota disponible réparti jusqu'à la remise à zéro."""
    if restant is None:                                 # quota pas encore lu : prudence
        return 10
    passages = max(1, (reset_s if reset_s is not None else 86400) / (PAS_MIN * 60))
    return max(0, min(MAX_PASSAGE, int((restant - RESERVE) / passages)))


def a_relever(matchs, etat, maintenant, limite=MAX_PASSAGE):
    """Les relevés dus, les plus proches d'abord, puis (quota en trop) les matchs des 24 h les plus anciennement lus."""
    dus, extra = [], []
    for m in matchs:
        debut = dt.datetime.fromisoformat(m['commence_time'].replace('Z', '+00:00'))
        h = (debut - maintenant).total_seconds() / 3600
        if h <= 0:
            continue
        der = (etat.get(m['id']) or {}).get('t')
        age = (maintenant - dt.datetime.fromisoformat(der)).total_seconds() / 60 if der else None
        pas = PAS_MIN if h <= 1 else 30 if h <= 6 else 60 if h <= 24 else 360
        if age is None or age >= pas - MARGE_MIN:
            dus.append((h, m))
        elif h <= 24 and age >= PAS_MIN - MARGE_MIN:
            extra.append((-age, h, m))
    dus.sort(key=lambda x: x[0])
    extra.sort(key=lambda x: x[:2])
    return ([m for _, m in dus] + [m for _, _, m in extra])[:max(0, limite)]


def ajouter(r2, cle, lignes, essais=5):
    import r2_io
    bloc = gzip.compress(('\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in lignes) + '\n').encode())
    for _ in range(essais):
        avant, etag = r2.get_with_etag(cle)
        try:
            if avant is None:
                r2.put(cle, bloc, create_only=True)
            else:
                r2.put(cle, avant + bloc, if_match=etag)     # blocs gzip concaténés : ajout seul
            return
        except r2_io.PreconditionFailed:
            continue
    raise RuntimeError('coffre occupé : relevé non écrit')


def circuit(m):
    t = m['sport_title']
    return 'Challenger' if 'Challenger' in t else t.split(' ')[0]


def telegram(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if tok and chat:
        try:
            urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage',
                                   urllib.parse.urlencode({'chat_id': chat, 'text': texte}).encode(), timeout=20).read()
        except Exception:  # noqa: BLE001 — jamais bloquant, et jamais le jeton dans le journal
            print('::warning::cotes de secours : message Telegram non envoyé')


def passage(c, r2, maintenant, matchs, envoyer=telegram):
    """True tant que la boucle peut continuer (False : quota arrêté)."""
    brut = r2.get(ETAT)
    try:
        doc = json.loads(brut) if brut else {}
    except ValueError:
        doc = {}
    etat = doc.get('matchs') or {}
    lignes, arret = [], None
    try:
        for m in a_relever(matchs, etat, maintenant, part(c.restant, c.reset_s)):
            code, rep = c.get(f"/api/tennis/event/{m['id'].split('_')[1]}/odds/1/all")
            if code not in (200, 204, 404):                    # panne passagère : on redemandera au prochain passage
                continue
            L = marches(rep)
            v, o = vainqueur(L)
            t = maintenant.isoformat(timespec='seconds')
            etat[m['id']] = {'t': t, 'debut': m['commence_time'], 'circuit': circuit(m), 'marches': len(L), 'v': bool(v)}
            if L:
                lignes.append({'t': t, 'source': SOURCE, 'id': m['id'], 'debut': m['commence_time'], 'tournoi': m['sport_title'],
                               'j1': m['home_team'], 'j2': m['away_team'], 'v': v, 'ouverture': o, 'marches': L})
    except FM.QuotaAtteint as e:
        arret = str(e)
    if lignes:
        ajouter(r2, f'{PREFIXE}{maintenant.date().isoformat()}.jsonl.gz', lignes)
    lim = (maintenant - dt.timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
    etat = {k: x for k, x in etat.items() if x['debut'] >= lim}
    # une fois par jour : la couverture, circuit par circuit (c'est elle qui dira si ce secours vaut le coup)
    jour = maintenant.date().isoformat()
    if etat and doc.get('bilan') != jour:
        par = {}
        for x in etat.values():
            p = par.setdefault(x['circuit'], [0, 0])
            p[0] += x['v']
            p[1] += 1
        envoyer('📉 Cotes de secours (TennisApi) — matchs avec une cote de vainqueur :\n'
                + '\n'.join(f'• {k} : {a} sur {b}' for k, (a, b) in sorted(par.items()))
                + f'\nQuota TennisApi restant : {c.restant}')
        doc['bilan'] = jour
    r2.put(ETAT, json.dumps({'maj': maintenant.isoformat(timespec='seconds'), 'bilan': doc.get('bilan'), 'matchs': etat},
                            ensure_ascii=False).encode(), content_type='application/json')
    print(f'cotes de secours : {len(matchs)} matchs à venir, {len(lignes)} relevés écrits, {c.n} requêtes depuis le début du run'
          + (f' — arrêt : {arret}' if arret else ''))
    return arret is None


def boucle(c, r2, minutes, heure=lambda: dt.datetime.now(dt.timezone.utc), dormir=time.sleep, envoyer=telegram):
    """La liste des matchs une fois, puis un passage toutes les PAS_MIN minutes. Rend le nombre de passages."""
    debut, n = heure(), 0
    try:
        matchs = MT.collecter(c, debut, jours=3)
    except FM.QuotaAtteint as e:
        print(f'cotes de secours : arrêt ({e}), rien relevé')
        return 0
    while True:
        t = heure()
        n += 1
        suite = passage(c, r2, t, matchs, envoyer)
        prochain = debut + dt.timedelta(minutes=PAS_MIN * n)
        if not suite or not matchs or prochain > debut + dt.timedelta(minutes=minutes):
            return n
        dormir(max(0, (prochain - heure()).total_seconds()))


def main(argv):
    import r2_io
    cle, r2 = os.environ.get('RAPIDAPI_KEY'), r2_io.client(quiet=True)
    if not cle or r2 is None:
        print('::warning::cotes de secours : clé TennisApi ou coffre R2 absent, rien fait')
        return 0
    boucle(FM.Client(cle, budget=BUDGET, reserve=RESERVE), r2, float(argv[1]) if len(argv) > 1 else 0)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
