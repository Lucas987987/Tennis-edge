#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/defense_postes.py — paquet 935 (13/12/2026, Lucas : « la défense de l'adversaire par poste »).

DESCRIPTIF (comme les repères) : ce qu'une équipe CONCÈDE, match par match, aux joueurs adverses de chaque poste, sur la
saison en cours. Trois groupes de postes, les mêmes en NBA et en Europe (les sources n'ont pas toutes cinq postes) :
« Meneurs et arrières » (G, PG, SG, Guard), « Ailiers » (F, SF, PF, Forward), « Intérieurs » (C, Center). Un poste double
(« G-F ») compte pour le premier. Les joueurs sans poste connu ne comptent nulle part (la part connue est donnée).
Par équipe et par groupe : la moyenne par match des points, rebonds, passes, points + rebonds + passes et paniers à 3
points concédés à ce groupe, et la réussite au tir concédée ; rang parmi les équipes de sa compétition (1 = celle qui
concède le moins). Une équipe n'est classée qu'à partir de MIN_MATCHS matchs. Rien de prédit : le modèle des joueurs a
déjà sa propre « défense adverse » (étude 913) ; ceci la montre par poste.
"""
NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
IX = {s: i for i, s in enumerate(NOMS18)}
GROUPES = ('exterieurs', 'ailiers', 'interieurs')
STATS = ('points', 'rebonds', 'passes', 'pts_reb_pas', 't3_reussis')
MIN_MATCHS = 5
MIN_CONNUS = 50                  # % des joueurs entrés en jeu dont le poste est connu, au moins


def groupe(pos):
    p = str(pos or '').strip().upper().replace('/', '-').split('-')[0].strip()
    if not p:
        return None
    if p in ('C', 'CENTER', 'CENTRE', 'PIVOT') or p.startswith('CENT'):
        return 'interieurs'
    if p in ('F', 'SF', 'PF', 'FORWARD', 'AILIER') or p.startswith('FORW'):
        return 'ailiers'
    if p in ('G', 'PG', 'SG', 'GUARD', 'MENEUR', 'ARRIERE') or p.startswith('GUAR'):
        return 'exterieurs'
    return None


def _val(v, s):
    try:
        if s == 'pts_reb_pas':
            return float(v[IX['points']]) + float(v[IX['rebonds']]) + float(v[IX['passes']])
        return float(v[IX[s]])
    except (TypeError, ValueError, IndexError):
        return None


def calculer(matchs, poste_de):
    """matchs : [{comp, dom, ext, J: {code: [(pid, 18 valeurs)]}}] (joués, saison en cours) ; poste_de(comp, pid) → poste
    ou None. Rend {comp: {groupes, stats, equipes: {code: {n, g: {stat: [moyenne, rang], 'tir': [pct, rang]}}},
    ligue: {g: {stat: moyenne, 'tir': pct}}, part_connue}}."""
    acc, conn = {}, {}
    for m in matchs:
        c = m['comp']
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            L = (m.get('J') or {}).get(adv) or []
            if not L:
                continue
            S = {g: dict.fromkeys(STATS, 0.0) for g in GROUPES}
            T = {g: [0.0, 0.0] for g in GROUPES}
            for pid, v in L:
                mi = _val(v, 'minutes')
                if not mi or mi <= 0:
                    continue
                g = groupe(poste_de(c, pid))
                k = conn.setdefault(c, [0, 0])
                k[1] += 1
                if g is None:
                    continue
                k[0] += 1
                for s in STATS:
                    x = _val(v, s)
                    S[g][s] += x or 0.0
                r = [_val(v, 't2_reussis'), _val(v, 't3_reussis'), _val(v, 't2_tentes'), _val(v, 't3_tentes')]
                if None not in r:
                    T[g][0] += r[0] + r[1]
                    T[g][1] += r[2] + r[3]
            e = acc.setdefault(c, {}).setdefault(code, {'n': 0, 's': {g: dict.fromkeys(STATS, 0.0) for g in GROUPES},
                                                         't': {g: [0.0, 0.0] for g in GROUPES}})
            e['n'] += 1
            for g in GROUPES:
                for s in STATS:
                    e['s'][g][s] += S[g][s]
                e['t'][g][0] += T[g][0]
                e['t'][g][1] += T[g][1]
    out = {}
    for c, EQ in acc.items():
        if not conn.get(c) or conn[c][1] == 0 or 100 * conn[c][0] / conn[c][1] < MIN_CONNUS:
            continue                                              # postes trop peu connus (collecte pas encore passée) : rien
        classees = {k: x for k, x in EQ.items() if x['n'] >= MIN_MATCHS}
        R = {'groupes': list(GROUPES), 'stats': list(STATS), 'equipes': {}, 'ligue': {},
             'part_connue': round(100 * conn[c][0] / conn[c][1], 1) if conn.get(c, [0, 0])[1] else 0.0, 'min_matchs': MIN_MATCHS}
        for g in GROUPES:
            R['ligue'][g] = {}
            for s in STATS:
                V = {k: x['s'][g][s] / x['n'] for k, x in classees.items()}
                R['ligue'][g][s] = round(sum(V.values()) / len(V), 1) if V else None
                ordre = sorted(V, key=lambda k: (V[k], k))
                for i, k in enumerate(ordre):
                    R['equipes'].setdefault(k, {'n': classees[k]['n']}).setdefault(g, {})[s] = [round(V[k], 1), i + 1]
            P = {k: 100 * x['t'][g][0] / x['t'][g][1] for k, x in classees.items() if x['t'][g][1] > 0}
            tot = [sum(x['t'][g][0] for x in classees.values()), sum(x['t'][g][1] for x in classees.values())]
            R['ligue'][g]['tir'] = round(100 * tot[0] / tot[1], 1) if tot[1] else None
            for i, k in enumerate(sorted(P, key=lambda k: (P[k], k))):
                R['equipes'].setdefault(k, {'n': classees[k]['n']}).setdefault(g, {})['tir'] = [round(P[k], 1), i + 1]
        R['n_equipes'] = len(classees)
        out[c] = R
    return out


def poste_lecteur(chemin, normaliser=lambda x: x):
    """{pid: poste} lu dans un fichier de postes (collecte) → fonction poste_de(comp, pid du doc « C:pid »)."""
    import json
    try:
        with open(chemin, encoding='utf-8') as f:
            P = (json.load(f) or {}).get('joueurs') or {}
    except (OSError, ValueError):
        P = {}
    return lambda comp, pid: P.get(normaliser(str(pid).split(':', 1)[-1]))


def enrichir(doc, poste_de, comps, matchs=None):
    """935 : ajoute au document des prévisions (Europe ou NBA) doc['defense_postes'] (compétitions `comps`), le groupe de
    poste de chaque joueur (doc['joueurs'][id]['poste']) et la référence des notes de performance (doc['notes_ref']).
    `matchs` : tous les matchs JOUÉS de la saison en cours (forme de calculer) ; sans eux, ceux du document (les 10 derniers
    jours seulement : pour les essais). Jamais bloquant pour l'appelant (il l'entoure d'un try)."""
    M = list(matchs) if matchs is not None else []
    for m in ([] if matchs is not None else doc.get('matchs') or []):
        if m.get('statut') != 'termine' or m.get('comp') not in comps:
            continue
        J = {}
        for c in ('dom', 'ext'):
            code = (m.get(c) or {}).get('code')
            J[code] = [(j['id'], j.get('r')) for j in (m.get('joueurs') or {}).get(c) or [] if j.get('id') and j.get('r')]
        M.append({'comp': m['comp'], 'dom': m['dom']['code'], 'ext': m['ext']['code'], 'J': J})
    D = calculer(M, poste_de)
    doc['defense_postes'] = {c: D[c] for c in comps if c in D}
    for pid, j in (doc.get('joueurs') or {}).items():
        g = groupe(poste_de(j.get('comp'), pid))
        if g:
            j['poste'] = g
    import notes_perf as NP
    doc['notes_ref'] = {c: (NP.references().get(c) or {}).get('seuils') for c in comps if (NP.references().get(c) or {}).get('seuils')}
    return doc
