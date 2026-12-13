#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/projections_suivi.py — paquet 920 (13/12/2026, Lucas : « fais tout » — un bilan public des projections des
joueurs). Commun à l'Europe (basket/previsions.py) et à la NBA (basket/nba/previsions_nba.py).

RÈGLE (fixée avant la première mesure) : pour chaque match à venir, la projection de chaque joueur PUBLIÉE avant le
match (valeur et fourchette « 8 fois sur 10 ») est figée dans le suivi — la dernière écrite avant le début, jamais
modifiée ensuite — pour minutes, points, rebonds, passes et points + rebonds + passes (NBA). Une fois le match joué,
chaque joueur qui a JOUÉ (minutes > 0) est compté : la valeur réelle est-elle dans la fourchette, en dessous de la
valeur centrale ? Les compteurs s'additionnent depuis DEPUIS ; les projections détaillées sont alors effacées du suivi
(seul un court résumé des 3 joueurs les plus attendus aux points est gardé pour le post du lendemain). Un joueur annoncé
mais qui ne joue pas n'est pas compté (« s'il joue »). Rien n'est trié : tous les joueurs qui ont joué comptent.
"""
DEPUIS = '2026-12-14'
STATS = ('minutes', 'points', 'rebonds', 'passes', 'pts_reb_pas')
NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
PARTS = {'pts_reb_pas': ('points', 'rebonds', 'passes')}
RESUME_N = 3


def _proj(j, s):
    v = (j.get('c') or {}).get(s) if s in PARTS else (j.get('s') or {}).get(s)
    return [float(v[0]), float(v[1]), float(v[2])] if isinstance(v, list) and len(v) >= 3 else None


def _reel(r, s):
    if not isinstance(r, list) or len(r) < len(NOMS18):
        return None
    if s in PARTS:
        vals = [r[NOMS18.index(p)] for p in PARTS[s]]
        return None if any(v is None for v in vals) else float(sum(vals))
    v = r[NOMS18.index(s)]
    return None if v is None else float(v)


def figer(x, m, maintenant_iso):
    """Ajoute à l'entrée de suivi x (un match à venir) les projections publiées de ses joueurs."""
    J = {}
    for c in ('dom', 'ext'):
        for j in (m.get('joueurs') or {}).get(c) or []:
            p = {s: _proj(j, s) for s in STATS}
            p = {s: v for s, v in p.items() if v}
            if p and j.get('id'):
                J[j['id']] = dict(p, nom=j.get('nom'))
    if J:
        x['joueurs'] = J
        x['joueurs_fige_le'] = maintenant_iso


def noter(S, doc):
    """Pour chaque match joué de doc dont le suivi porte des projections : compte les joueurs qui ont joué, garde le
    résumé des 3 plus attendus aux points, efface le détail. Rend le nombre de matchs notés."""
    n = 0
    for m in doc.get('matchs') or []:
        x = S.get(m.get('id'))
        if not x or m.get('statut') != 'termine' or not x.get('joueurs') or x.get('joueurs_note') or x.get('debut', '')[:10] < DEPUIS:
            continue
        reels = {j['id']: j.get('r') for c in ('dom', 'ext') for j in (m.get('joueurs') or {}).get(c) or [] if j.get('id')}
        if not any(reels.values()):
            continue
        comp = x.get('comp') or m.get('comp')
        resume = []
        for pid, P in x['joueurs'].items():
            r = reels.get(pid)
            if not r or not r[0] or r[0] <= 0:
                continue                                       # n'a pas joué : pas compté
            for s in STATS:
                if s not in P:
                    continue
                v = _reel(r, s)
                if v is None:
                    continue
                c, lo, hi = P[s]
                B = S.setdefault('_bilan_joueurs', {'depuis': DEPUIS})      # créé au premier joueur compté
                b = B.setdefault(comp, {}).setdefault(s, {'n': 0, 'dedans': 0, 'dessous': 0})
                b['n'] += 1
                b['dedans'] += int(lo <= v <= hi)
                b['dessous'] += int(v < c)
                pj = S.setdefault('_par_joueur', {}).setdefault(pid, {}).setdefault(s, [0, 0])   # 943 : par joueur
                pj[0] += 1
                pj[1] += int(lo <= v <= hi)
            if 'points' in P and _reel(r, 'points') is not None:
                resume.append([P.get('nom'), P['points'][0], P['points'][1], P['points'][2], _reel(r, 'points')])
        resume.sort(key=lambda z: -z[1])
        x['resume'] = resume[:RESUME_N]
        x['joueurs_note'] = True
        x.pop('joueurs', None)
        n += 1
    return n


def bilan(S):
    """{'depuis', comp: {stat: {'n', 'dedans_pct', 'dessous_pct'}}} pour la page."""
    B = S.get('_bilan_joueurs') or {}
    out = {'depuis': B.get('depuis', DEPUIS)}
    for comp, X in B.items():
        if comp == 'depuis' or not isinstance(X, dict):
            continue
        out[comp] = {s: {'n': b['n'], 'dedans_pct': round(100 * b['dedans'] / b['n'], 1), 'dessous_pct': round(100 * b['dessous'] / b['n'], 1)}
                     for s, b in X.items() if b.get('n')}
    return out


def hier(S, jour_min):
    """Les résumés des matchs notés qui ont commencé depuis jour_min (pour le post du lendemain)."""
    return [{'id': k, 'debut': x.get('debut'), 'comp': x.get('comp'), 'resume': x['resume']}
            for k, x in S.items() if not k.startswith('_') and x.get('resume') and str(x.get('debut', ''))[:10] >= jour_min]


MIN_JOUEUR = 10


def par_joueur(S, ids=None):
    """943 (13/12/2026, Lucas : « fiabilité par joueur ») : {id: {stat: [cas, dans la fourchette]}} des joueurs qui ont au
    moins MIN_JOUEUR cas (la page n'affiche qu'à partir de 30) ; `ids` : seulement ces joueurs (ceux du document)."""
    out = {}
    for pid, X in (S.get('_par_joueur') or {}).items():
        if ids is not None and pid not in ids:
            continue
        Y = {s: v for s, v in X.items() if v[0] >= MIN_JOUEUR}
        if Y:
            out[pid] = Y
    return out
