#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/arena_proj_nba.py — paquet 927 (13/12/2026, Lucas : « On fait tout » : le défi « Bats la projection »).

Une question par jour (heure de Paris) dans l'Arena : « <joueur> marquera-t-il plus ou moins que la projection de
l'algo ? ». Le joueur est choisi par une règle fixe, sans regard sur le résultat : dans les matchs NBA OFFERTS du jour
(leurs projections sont déjà publiques dans la version libre, rien n'est donné de l'accès Plus), le joueur à la plus haute
projection de points, ni incertain ni absent ; à égalité, le match le plus tôt puis l'identifiant.

Fichier au coffre : arena/nba_proj.json (hors de site/, lu par le worker, workers/algo/arena.js) :
  {"genere_le": …, "questions": [{"id": "pj:<match>:<joueur>", "jour": "2026-12-15", "match", "debut", "nom", "equipe",
    "adv", "stat": "points", "v": projection en cours (tant que le match n'a pas commencé), "reel": points marqués (match
    fini), "annule": true (joueur absent, pas entré en jeu, match annulé)}]}
  - Tant que le match n'a pas commencé, v suit la projection du passage en cours (elle bouge avec le rapport des
    blessures) ; le worker garde, pour chaque joueur de l'Arena, la valeur MONTRÉE quand il a choisi : c'est elle qui juge
    son choix (plus : réel > v ; moins : réel < v ; égalité : ni bon ni mauvais).
  - La question d'un jour, une fois posée, ne change plus de joueur (sauf annulation).
  - Les questions de plus de GARDE_J jours sont retirées.
Gratuit, sans mise, sans gain d'argent : un jeu, pas un pari. Aucun %, aucune cote.
"""
import datetime as dt

CLE = 'arena/nba_proj.json'
GARDE_J = 21


def _jour_paris(iso):
    try:
        t = dt.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except ValueError:
        return None
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo('Europe/Paris')).date().isoformat()
    except Exception:  # noqa: BLE001 — sans base des fuseaux : UTC + 1 (hiver, saison NBA)
        return (t + dt.timedelta(hours=1)).date().isoformat()


def _pts(j):
    v = (j.get('s') or {}).get('points')
    return float(v[0]) if isinstance(v, list) and v and v[0] is not None else None


def _reel_points(j):
    r = j.get('r')
    if not isinstance(r, list) or len(r) < 2 or r[0] is None or r[1] is None or float(r[0]) <= 0:
        return None
    return float(r[1])


def choisir(matchs, jour, maintenant_iso=''):
    """La question du jour parmi les matchs offerts à venir (pas encore commencés) de ce jour (ou None)."""
    best = None
    for m in matchs:
        if (m.get('statut') != 'a_venir' or not m.get('offert') or _jour_paris(m.get('debut')) != jour
                or str(m.get('debut', '')) <= maintenant_iso):
            continue
        for c, a in (('dom', 'ext'), ('ext', 'dom')):
            for j in (m.get('joueurs') or {}).get(c) or []:
                p = _pts(j)
                if p is None or j.get('incertain'):
                    continue
                cle = (-p, m['debut'], str(j['id']))
                if best is None or cle < best[0]:
                    best = (cle, {'id': f"pj:{m['id']}:{j['id']}", 'jour': jour, 'match': m['id'], 'debut': m['debut'],
                                  'joueur': j['id'], 'nom': j.get('nom'), 'equipe': (m.get(c) or {}).get('nom'),
                                  'adv': (m.get(a) or {}).get('nom'), 'stat': 'points', 'v': round(p, 1)})
    return best[1] if best else None


def construire(doc, maintenant_iso, ancien=None):
    """Le fichier de l'Arena (dict). `ancien` : le fichier précédent (les questions déjà posées et leurs résultats)."""
    Q = {q['id']: dict(q) for q in ((ancien or {}).get('questions') or []) if q.get('id')}
    aujourd_hui = _jour_paris(maintenant_iso)
    limite = (dt.date.fromisoformat(aujourd_hui) - dt.timedelta(days=GARDE_J)).isoformat()
    Q = {k: q for k, q in Q.items() if q.get('jour', '') >= limite}
    M = {m['id']: m for m in doc.get('matchs') or []}
    for q in Q.values():                                      # mise à jour : projection en cours, puis résultat
        if q.get('reel') is not None or q.get('annule'):
            continue
        m = M.get(q['match'])
        if m is None:
            continue
        if m.get('statut') == 'annule':
            q['annule'] = True
            continue
        j = next((x for c in ('dom', 'ext') for x in (m.get('joueurs') or {}).get(c) or [] if x.get('id') == q['joueur']), None)
        if m.get('statut') == 'termine':
            r = _reel_points(j) if j else None
            if r is None:
                q['annule'] = True
            else:
                q['reel'] = r
        elif m.get('statut') == 'a_venir' and m.get('debut', '') > maintenant_iso:
            if j is None:                                    # annoncé absent : plus de projection
                q['annule'] = True
            elif _pts(j) is not None:
                q['v'] = round(_pts(j), 1)
    jours = {q['jour'] for q in Q.values() if not q.get('annule')}
    for jour in sorted({_jour_paris(m.get('debut')) for m in M.values() if m.get('statut') == 'a_venir' and m.get('debut', '') > maintenant_iso} - {None}):
        if jour in jours:
            continue
        q = choisir(list(M.values()), jour, maintenant_iso)
        if q and q['id'] not in Q:
            Q[q['id']] = q
    return {'genere_le': maintenant_iso, 'questions': sorted(Q.values(), key=lambda q: (q['jour'], q['id']))}


def envoyer(r2, doc, maintenant_iso):
    """Lit le fichier précédent au coffre, écrit le nouveau. Jamais bloquant pour l'appelant."""
    import json
    try:
        ancien = json.loads(r2.get(CLE) or b'null')
    except ValueError:
        ancien = None
    d = construire(doc, maintenant_iso, ancien)
    r2.put(CLE, json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type='application/json; charset=utf-8')
    return len(d['questions'])
