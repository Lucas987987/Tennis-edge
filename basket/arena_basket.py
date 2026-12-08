#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/arena_basket.py — paquet 767 (08/12/2026, Lucas : « ajouter le basket à l'Arena »).

Le fichier complet du basket (site/algo/basket.json : joueurs, statistiques…) est bien trop lourd pour être relu par le
worker à chaque visite de l'Arena. Ce module en tire un PETIT fichier, envoyé au coffre R2 sous arena/basket.json (hors
de site/ : jamais servi au public, il contient le % de l'algo avant le match), dans la forme même des fichiers du tennis
de table et du badminton lus par l'Arena (workers/algo/arena.js) :

  {"genere_le": …, "matchs": [{"id": "E2026_151", "comp": "E", "t": <début, secondes UTC>, "h": domicile, "a": extérieur,
    "tournoi": "EuroLeague" | "EuroCup", "statut": "a_venir" | "termine", "p_h": % de l'algo pour le domicile (0 à 1),
    "niveau": somme des % de victoires des deux équipes cette saison, "offert": true (match offert du jour, ou qui le
    sera), "g": 1 | 2 et "score": "88-79" une fois le match joué}]}

  - p_h : le % PUBLIÉ avant le match. À venir : celui du passage en cours (c'est lui que le suivi fige) ; joué : celui
    figé dans basket_suivi.json (à défaut, le % d'avant-match recalculé avec les seules données d'avant le match).
  - offert : les matchs offerts d'un jour ne sont décidés par previsions.py qu'une fois ce jour devenu « le prochain
    jour de match ». L'Arena, elle, choisit dès le matin : pour un jour dont les offerts ne sont pas encore décidés, on
    marque ici ceux que la MÊME règle fixe désignera (EuroLeague d'abord, plus belle affiche, le plus tôt). L'Arena
    ne prend jamais un match offert : son % est visible de tous avant le match.
  - pas de match nul au basket (prolongations) : g vaut 1 (domicile) ou 2 (extérieur) ; un score à égalité (erreur de
    la source) n'est jamais noté.

Aucune dépendance (ni numpy ni réseau) : previsions.py l'appelle juste avant ses envois au coffre.
"""
import datetime as dt
import json

CLE_ARENA = 'arena/basket.json'
NOMS_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
N_OFFERTS = 2                                    # comme previsions.N_OFFERTS


def _instant(iso):
    """'2026-12-09T19:00Z' → datetime UTC (None si illisible)."""
    try:
        t = dt.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def jour_paris(iso):
    from zoneinfo import ZoneInfo
    t = _instant(iso)
    return t.astimezone(ZoneInfo('Europe/Paris')).date().isoformat() if t else ''


def niveau(doc, m):
    """La « plus belle affiche » : somme des % de victoires des deux équipes cette saison (0,5 pour une équipe sans match).
    Même calcul que previsions.choisir_offerts."""
    E = doc.get('equipes') or {}
    t = 0.0
    for c in ('dom', 'ext'):
        e = E.get(f"{m['comp']}:{m[c]['code']}") or {}
        t += e.get('v', 0) / e['n'] if e.get('n') else 0.5
    return t


def cle_affiche(doc, m):
    """L'ordre de la règle fixe : EuroLeague d'abord, plus belle affiche, le plus tôt, puis l'identifiant."""
    return (m['comp'] != 'E', -niveau(doc, m), m['debut'], m['id'])


def offerts_prevus(doc, offerts, maintenant_iso, n=N_OFFERTS):
    """Les matchs offerts connus, plus ceux que la règle désignera pour les jours à venir pas encore décidés."""
    out = set(offerts or [])
    av = [m for m in doc['matchs'] if m.get('statut') == 'a_venir' and m.get('p_dom') is not None and m.get('debut')
          and m['debut'] > maintenant_iso]
    decides = {jour_paris(m['debut']) for m in doc['matchs'] if m['id'] in out and m.get('debut')}
    for jour in sorted({jour_paris(m['debut']) for m in av} - decides):
        du = sorted((m for m in av if jour_paris(m['debut']) == jour), key=lambda m: cle_affiche(doc, m))
        out.update(m['id'] for m in du[:n])
    return out


def version_arena(doc, suivi, offerts, maintenant_iso):
    """Le petit fichier lu par l'Arena (voir l'en-tête). Ne modifie ni doc ni suivi."""
    suivi = suivi or {}
    off = offerts_prevus(doc, offerts, maintenant_iso)
    matchs = []
    for m in doc.get('matchs') or []:
        t = _instant(m.get('debut'))
        if not t or not m.get('id') or m.get('comp') not in NOMS_COMP:
            continue
        fini = m.get('statut') == 'termine'
        p = m.get('p_dom')
        fige = suivi.get(m['id']) if isinstance(suivi.get(m['id']), dict) else None
        if fini and fige and fige.get('p_dom') is not None:
            p = fige['p_dom']                    # le % publié avant le match, figé
        x = {'id': m['id'], 'comp': m['comp'], 't': int(t.timestamp()), 'h': m['dom']['nom'], 'a': m['ext']['nom'],
             'tournoi': NOMS_COMP[m['comp']], 'statut': 'termine' if fini else 'a_venir', 'niveau': round(niveau(doc, m), 4)}
        if p is not None:
            x['p_h'] = round(float(p) / 100, 4)
        if m['id'] in off:
            x['offert'] = True
        if fini and m.get('pd') is not None and m.get('pe') is not None and m['pd'] != m['pe']:
            x['g'] = 1 if m['pd'] > m['pe'] else 2
            x['score'] = f"{int(m['pd'])}-{int(m['pe'])}"
        matchs.append(x)
    return {'genere_le': maintenant_iso, 'matchs': matchs}


def envoyer(r2, doc, suivi, offerts, maintenant_iso):
    """Envoie le fichier de l'Arena au coffre. Ne fait jamais échouer le passage du basket : rend False en cas de souci."""
    try:
        A = version_arena(doc, suivi, offerts, maintenant_iso)
        r2.put(CLE_ARENA, json.dumps(A, ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
               content_type='application/json; charset=utf-8')
        print(f"Arena : {len(A['matchs'])} matchs envoyés ({CLE_ARENA}).", flush=True)
        return True
    except Exception as x:  # noqa: BLE001 — l'Arena attendra le passage suivant
        print('Arena : envoi impossible :', type(x).__name__, flush=True)
        return False
