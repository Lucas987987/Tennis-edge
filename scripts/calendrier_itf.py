#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
calendrier_itf.py — 1049 (16/12/2026, Lucas : « faire comme Tennis Explorer pour l'audience et le référencement, sans
cotes » : les résultats ITF et le CALENDRIER ITF à venir sur le site).

Le PROGRAMME ITF des prochains jours (hommes et femmes), tiré de TennisApi (déjà payé pour les feuilles de match) :
  1. pour chaque jour UTC d'aujourd'hui à aujourd'hui + 3 : l'index du jour (1 requête), puis les matchs des catégories
     « ITF Men » et « ITF Women » (1 requête par catégorie) ;
  2. garde les simples qui commencent ce jour-là, quel que soit leur état (à venir, en cours, terminés) : les matchs
     terminés du jour servent à la page « Résultats ITF du jour » avant le passage quotidien de resultats_itf.py ;
  3. écrit itf_a_venir.json (fiches au format de resultats_itf/ : joueurs, tournoi, tour, surface, début, état, score).

Aucune cote, aucun bookmaker, AUCUN pronostic : l'algo ne publie rien sur l'ITF (résultats et programme seulement).
Le fichier n'est PAS dans le dépôt (.gitignore) : pages.yml le refait au plus une fois par créneau de 2 heures
(actions/cache) et scripts/pages_itf.py le lit pour les pages ITF.

Budget : 4 jours × (1 + 2) = 12 requêtes par passage, au plus 12 passages par jour ≈ 150 requêtes (formule : 15 000/jour).
Arrêt si le quota restant annoncé passe sous ITF_RESERVE (défaut 1 500). La clé n'est jamais affichée, et le journal
(public) ne montre que des nombres : jamais un nom de joueur.
Un échec n'empêche jamais la publication : le fichier précédent est gardé (ou les pages n'ont pas de programme).

Usage : python scripts/calendrier_itf.py [racine]          Env : RAPIDAPI_KEY, ITF_CAL_BUDGET, ITF_RESERVE
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feuilles_match as FM  # noqa: E402
import resultats_itf as RI  # noqa: E402

FICHIER = 'itf_a_venir.json'
CATEGORIES = ('itf men', 'itf women')
JOURS = 4                                   # aujourd'hui → + 3 jours
BUDGET = int(os.environ.get('ITF_CAL_BUDGET', '20'))
RESERVE = int(os.environ.get('ITF_RESERVE', '1500'))


def matchs_du_document(doc, categorie, jour):
    """Fiches compactes (format resultats_itf/) des simples qui commencent ce jour UTC, quel que soit leur état."""
    out = []
    for e in (doc or {}).get('events') or []:
        if not e.get('id') or not e.get('startTimestamp') or not FM.est_simple(e):
            continue
        if FM.jour_utc(e['startTimestamp']).isoformat() != jour:
            continue
        h, a = (e.get('homeTeam') or {}).get('name'), (e.get('awayTeam') or {}).get('name')
        if not h or not a:
            continue
        out.append(RI.compacte(e, categorie))
    return out


def collecter(c, maintenant, voulues=CATEGORIES, jours=JOURS, journal=print):
    """→ (matchs, jours lus). Un jour dont l'index ne répond pas est simplement absent des jours lus."""
    vus, out, lus = set(), [], []
    for k in range(jours):
        d = (maintenant + dt.timedelta(days=k)).date()
        code, idx = c.get(f"/api/tennis/calendar/{d.day}/{d.month}/{d.year}/categories")
        if code != 200:
            journal(f"  {d} : index du jour indisponible (HTTP {code})")
            continue
        lus.append(d.isoformat())
        for cat in FM.categories_du_jour(idx, voulues):
            code, doc = c.get(f"/api/tennis/category/{cat['id']}/events/{d.day}/{d.month}/{d.year}")
            for m in matchs_du_document(doc, cat['nom'], d.isoformat()):
                if m['id'] not in vus:
                    vus.add(m['id'])
                    out.append(m)
    out.sort(key=lambda m: (m.get('debut') or 0, m['id']))
    return out, lus


def ecrire(racine, matchs, lus, maintenant):
    doc = {'maj': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'jours': lus, 'matchs': matchs}
    p = os.path.join(racine, FICHIER)
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    os.replace(p + '.tmp', p)
    return doc


CLE_COFFRE = 'prive/site/itf/a_venir.json'


def envoyer_coffre(racine, r2=None):
    """1051 (16/12/2026, run rouge : pages.yml ne doit contenir AUCUNE trace de l'API, Tennis_Edge_Lab/tests
    test_no_rapidapi_in_lab) — la collecte tourne dans son propre workflow (programme_itf.yml) et dépose le programme
    au coffre ; pages.yml le relit (tirer), sans clé d'API."""
    p = os.path.join(racine, FICHIER)
    if not os.path.exists(p):
        return False
    if r2 is None:
        import r2_io
        r2 = r2_io.client(quiet=True)
    if r2 is None:
        print('calendrier_itf : coffre absent — programme non déposé')
        return False
    with open(p, 'rb') as f:
        r2.put(CLE_COFFRE, f.read(), content_type='application/json')
    print('calendrier_itf : programme déposé au coffre')
    return True


def tirer(racine, r2=None):
    """1051 : le dernier programme ITF du coffre → itf_a_venir.json (hors dépôt). Rien au coffre : rien d'écrit."""
    if r2 is None:
        import r2_io
        r2 = r2_io.client(quiet=True)
    b = r2.get(CLE_COFFRE) if r2 is not None else None
    if not b:
        print('calendrier_itf : pas de programme au coffre — pages ITF avec les résultats seulement')
        return False
    doc = json.loads(b.decode('utf-8'))
    with open(os.path.join(racine, FICHIER), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(f"calendrier_itf : programme du coffre relu ({len(doc.get('matchs') or [])} matchs)")
    return True


def main(argv):
    if len(argv) > 1 and argv[1] == 'tirer':                     # 1051 : pages.yml, sans clé d'API
        try:
            tirer(argv[2] if len(argv) > 2 else '.')
        except Exception as e:  # noqa: BLE001 — jamais bloquant
            print(f'::warning::programme ITF non relu ({type(e).__name__})')
        return 0
    racine = argv[1] if len(argv) > 1 else '.'
    cle = os.environ.get('RAPIDAPI_KEY', '').strip()
    if not cle:
        print('calendrier_itf : RAPIDAPI_KEY absente — programme ITF non collecté')
        return 0
    maintenant = dt.datetime.now(dt.timezone.utc)
    c = FM.Client(cle, budget=BUDGET, reserve=RESERVE)
    try:
        L, lus = collecter(c, maintenant)
    except FM.QuotaAtteint as x:
        print(f'calendrier_itf : arrêt ({x}) — programme ITF précédent gardé')
        return 0
    if not lus:
        print(f'calendrier_itf : aucun jour lu ({c.n} requêtes, codes {c.codes}) — programme ITF précédent gardé')
        return 0
    ecrire(racine, L, lus, maintenant)
    par = {}
    for m in L:                                                # des nombres seulement (journal public)
        k = str((m.get('statut') or {}).get('type') or '?')
        par[k] = par.get(k, 0) + 1
    print(f"calendrier_itf : {len(L)} matchs ITF sur {len(lus)} jour(s) {par} — {c.n} requêtes, codes {c.codes}")
    if '--coffre' in argv:                                     # 1051 : programme_itf.yml
        try:
            envoyer_coffre(racine)
        except Exception as e:  # noqa: BLE001
            print(f'::warning::programme ITF non déposé ({type(e).__name__})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
