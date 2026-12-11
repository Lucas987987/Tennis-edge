#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/projection.py — paquet 872 (11/12/2026, Lucas : « fais 1, 2, 3, 4 … il faut qu'on se différencie »).

Quatre outils DESCRIPTIFS de la saison, calculés chaque jour par basket/previsions.py et rangés dans basket.json :

1. PROJECTION DE FIN DE SAISON (saison régulière, groupe par groupe).
   Règle écrite avant le code :
   - matchs restants = le complément de l'aller-retour intégral du groupe (chaque club reçoit chaque autre club une
     fois : 2 × (n − 1) matchs par club, la règle déjà utilisée par previsions.enjeux_venir) ; un couple (domicile,
     extérieur) déjà joué n'est jamais rejoué ;
   - % de chaque match restant = le % du modèle par possessions de l'algo (le même que les pronostics, pente
     comprise), calculé avec les notes du jour (un match futur ne change pas les notes) ;
   - N_SIMS saisons simulées (graine fixée par le jour : la page ne bouge pas d'un rechargement à l'autre) ;
   - classement : victoires, puis victoires dans les confrontations directes entre clubs à égalité, puis écart de
     points général (les écarts des matchs simulés sont tirés au hasard : 1 + |N(0, SIGMA_ECART)|) ;
   - lignes de qualification : previsions.lignes_qualif (EuroLeague : top 6 en quarts, 7 à 10 en play-in ;
     EuroCup 2026-27 : 4 groupes de 8, les 4 premiers en huitièmes).
   Sortie par club : victoires actuelles, victoires attendues (moyenne, 10e et 90e centiles), % de finir dans chaque
   zone, % de finir 1er, % de finir à chaque place (tableau). Pas de projection quand le groupe est terminé.
   Ce n'est PAS un conseil : une projection du classement. Rien n'est conclu sur sa justesse avant la fin de la saison
   (n ≥ 30 clubs jugés).

2. ENJEU DE CHAQUE MATCH À VENIR : dans les mêmes simulations, la chance de chaque club de finir dans la première
   zone (top 6 / top 4) — et dans la zone play-in quand elle existe — s'il GAGNE ce match, et s'il le PERD.
   Retiré des matchs verrouillés de la version libre (on pourrait sinon en déduire le % du match).

3. CLASSEMENT DE L'ALGO (« force ») : le % moyen de victoire de chaque club contre chacun des autres clubs de sa
   compétition, sur terrain neutre, avec les notes du jour du modèle par possessions ; et l'attaque / la défense
   attendues de l'algo (points pour 100 possessions, contre un adversaire moyen de la compétition).

4. STATISTIQUES AVANCÉES (réelles, saison en cours, feuilles officielles) : rythme (possessions par 40 minutes),
   efficacité offensive et défensive (points marqués / encaissés pour 100 possessions), écart, les « quatre facteurs »
   (eFG%, pertes de balle pour 100 possessions, % de rebonds offensifs, lancers réussis par tir tenté) en attaque et
   en défense, rang de chaque valeur dans la compétition, et la tendance (écart des 5 derniers matchs − écart de la
   saison). possessions = tirs tentés + 0,44 × lancers tentés − rebonds offensifs + pertes (moyenne des deux équipes).

Étude sportive seulement : résultats et feuilles de match officielles, rien d'autre.
"""
import datetime as dt

import numpy as np

PAQUET = 872
N_SIMS = 20000
SIGMA_ECART = 11.0
TENDANCE_N = 5


# ------------------------------------------------------------------------------------------------ 1-2 : projection
def restants(codes, joues_paires):
    """Les couples (domicile, extérieur) du groupe pas encore joués (aller-retour intégral)."""
    return [(a, b) for a in codes for b in codes if a != b and (a, b) not in joues_paires]


def simuler(codes, bilan, h2h, matchs, lignes, n=N_SIMS, graine=0, suivis=(), classes=None):
    """codes : clubs ; bilan {code: [v, d, diff]} ; h2h {(a, b): victoires de a contre b} (matchs joués) ;
    matchs [(dom, ext, p_dom)] restants, dans l'ordre des dates ; lignes de qualification. suivis : couples (dom, ext)
    dont on veut l'enjeu (le premier match restant de ce couple). classes (NBA, paquet 873) : {nom: [codes]} — les
    matchs se jouent entre tous les clubs, le classement se fait dans chaque classe (conférence) ; par défaut une seule.
    → (par club, enjeux {(dom, ext): {...}})."""
    T, K = len(codes), len(matchs)
    ix = {c: i for i, c in enumerate(codes)}
    rng = np.random.default_rng(graine)
    v0 = np.array([bilan[c][0] for c in codes], np.float32)
    diff0 = np.array([bilan[c][2] for c in codes], np.float32)
    W0 = np.zeros((T, T), np.int16)
    for (a, b), w in h2h.items():
        if a in ix and b in ix:
            W0[ix[a], ix[b]] += w
    W = np.broadcast_to(W0, (n, T, T)).copy()
    if K:
        p = np.array([x[2] for x in matchs], np.float32)
        di = np.array([ix[x[0]] for x in matchs])
        ei = np.array([ix[x[1]] for x in matchs])
        U = rng.random((n, K), dtype=np.float32) < p
        D = np.zeros((K, T), np.float32)
        E = np.zeros((K, T), np.float32)
        D[np.arange(K), di] = 1
        E[np.arange(K), ei] = 1
        Uf = U.astype(np.float32)
        wins = v0 + Uf @ D + (1 - Uf) @ E
        del Uf
        mag = 1 + np.abs(rng.normal(0, SIGMA_ECART, (n, K)).astype(np.float32))
        sd = np.where(U, mag, -mag)
        del mag
        diff = diff0 + sd @ D - sd @ E
        del sd
        for k in range(K):
            W[:, di[k], ei[k]] += U[:, k]
            W[:, ei[k], di[k]] += ~U[:, k]
    else:
        U = np.zeros((n, 0), bool)
        wins = np.broadcast_to(v0, (n, T)).copy()
        diff = np.broadcast_to(diff0, (n, T)).copy()
    wins = np.rint(wins).astype(np.int32)
    place = np.zeros((n, T), np.int64)
    zones_de = {}
    for nom, membres in (classes or {'': codes}).items():
        sel = np.array([ix[c] for c in membres if c in ix])
        if not len(sel):
            continue
        w, Wc = wins[:, sel], W[:, sel][:, :, sel]
        egal = w[:, :, None] == w[:, None, :]
        h2 = (Wc * egal).sum(axis=2)
        cle = w * 1e7 + h2 * 1e4 + (diff[:, sel].astype(np.float64) + 5000) + rng.random((n, len(sel))) * 1e-3
        ordre = np.argsort(-cle, axis=1)
        pl = np.empty_like(ordre)
        pl[np.arange(n)[:, None], ordre] = np.arange(len(sel))[None, :]
        place[:, sel] = pl
        for c in membres:
            zones_de[c] = bornes(lignes, len(sel))
    par = {}
    for c, i in ix.items():
        if c not in zones_de:
            continue
        pl = place[:, i]
        zones = zones_de[c]
        dist = np.bincount(pl, minlength=zones[-1][1]) / n
        par[c] = {'v': int(bilan[c][0]), 'd': int(bilan[c][1]),
                  'v_att': round(float(wins[:, i].mean()), 1),
                  'v_bas': int(np.percentile(wins[:, i], 10)), 'v_haut': int(np.percentile(wins[:, i], 90)),
                  'premier': pct(dist[0]),
                  'zones': [pct(dist[a:b].sum()) for a, b in zones],
                  'places': [pct(x) for x in dist],
                  'rang_moy': round(float(pl.mean()) + 1, 1)}
    enj = {}
    for (a, b) in suivis:
        k = next((k for k, x in enumerate(matchs) if x[0] == a and x[1] == b), None)
        if k is None or a not in zones_de or b not in zones_de:
            continue
        g = U[:, k]
        if g.all() or not g.any():
            continue
        out = {}
        for c, gagne in ((a, g), (b, ~g)):
            pl = place[:, ix[c]]
            out[c] = {'gagne': [pct((pl[gagne] < hi).mean()) for _, hi in zones_de[c][:-1]],
                      'perd': [pct((pl[~gagne] < hi).mean()) for _, hi in zones_de[c][:-1]]}
        enj[(a, b)] = out
    return par, enj


def bornes(lignes, T):
    """Zones [début, fin) des places : [6, 10] sur 20 → [(0, 6), (6, 10), (10, 20)]."""
    L = [x for x in sorted(set(lignes)) if 0 < x < T]
    b = [0] + L + [T]
    return list(zip(b[:-1], b[1:]))


def pct(x):
    return round(100 * float(x), 1)


def noms_zones(comp, lignes, L='fr'):
    """Le nom de chaque zone, dans l'ordre (la dernière : éliminé)."""
    if comp == 'E' and lignes == [6, 10]:
        return ['Quarts de finale', 'Play-in', 'Éliminé'] if L == 'fr' else ['Playoffs', 'Play-in', 'Out']
    if comp == 'U' and lignes == [2, 6]:
        return ['Quarts de finale', 'Huitièmes', 'Éliminé'] if L == 'fr' else ['Quarter-finals', 'Eighth-finals', 'Out']
    if comp == 'N' and lignes == [6, 10]:                       # 873 : NBA, par conférence
        return ['Playoffs directs', 'Play-in', 'Éliminé'] if L == 'fr' else ['Playoffs', 'Play-in', 'Out']
    if comp == 'U' and lignes == [4]:
        return ['Huitièmes de finale', 'Éliminé'] if L == 'fr' else ['Eighth-finals', 'Out']
    q = 'Qualifié' if L == 'fr' else 'Qualified'
    return [q] * len(lignes) + ['Éliminé' if L == 'fr' else 'Out']


def projeter(M, saison, groupes_, proba, lignes_qualif, auj, suivis=(), n=N_SIMS):
    """La projection de chaque groupe de saison régulière de la saison en cours.
    groupes_ : (cle_de, taille, _) de etude_enjeu.groupes ; proba(comp, dom, ext) → % (0-1) du match restant.
    → ({comp: [{phase, groupe, lignes, zones_fr, zones_en, n_restants, equipes: {code: …}}]}, {(comp, dom, ext): enjeu})."""
    if not groupes_:
        return {}, {}
    cle_de, taille = groupes_[0], groupes_[1]
    G = {}
    for m in M:
        if m['saison'] != saison or m.get('futur'):
            continue
        g = cle_de.get((m['comp'] + str(m['saison']), m['num']))
        if not g or taille.get(g, 2) <= 2 or g[1] != 'RS':
            continue
        x = G.setdefault(g, {'bilan': {}, 'h2h': {}, 'paires': set()})
        for code, adv, pf, pc in ((m['dom'], m['ext'], m['pd'], m['pe']), (m['ext'], m['dom'], m['pe'], m['pd'])):
            b = x['bilan'].setdefault(code, [0, 0, 0])
            b[0 if pf > pc else 1] += 1
            b[2] += pf - pc
            if pf > pc:
                x['h2h'][(code, adv)] = x['h2h'].get((code, adv), 0) + 1
        x['paires'].add((m['dom'], m['ext']))
    graine = int(auj.strftime('%Y%m%d')) if isinstance(auj, dt.date) else 0
    out, enjeux = {}, {}
    for g, x in sorted(G.items(), key=lambda kv: (kv[0][0], str(kv[0][2]))):
        comp = g[0][0]
        codes = sorted(x['bilan'])
        R = restants(codes, x['paires'])
        if not R:
            continue
        matchs = [(a, b, float(proba(comp, a, b))) for a, b in R]
        lignes = lignes_qualif(comp, saison, len(codes))
        sv = [(a, b) for (c, a, b) in suivis if c == comp and a in x['bilan'] and b in x['bilan']]
        par, enj = simuler(codes, x['bilan'], x['h2h'], matchs, lignes, n=n, graine=graine, suivis=sv)
        out.setdefault(comp, []).append({'phase': g[1], 'groupe': str(g[2]), 'lignes': list(lignes), 'n_restants': len(R),
                                         'zones_fr': noms_zones(comp, list(lignes), 'fr'),
                                         'zones_en': noms_zones(comp, list(lignes), 'en'),
                                         'equipes': par})
        for (a, b), e in enj.items():
            enjeux[(comp, a, b)] = e
    return out, enjeux


# ------------------------------------------------------------------------------------------------ 3 : classement algo
def force(comps_codes, notes):
    """comps_codes {comp: [codes]} ; notes(comp, a, b) → (p_a sur terrain neutre, pts/poss attendus de a, de b).
    → {'comp:code': {'force': %, 'att': pts/100 poss, 'def': pts encaissés/100 poss, 'rang': r}}."""
    out = {}
    for comp, codes in comps_codes.items():
        L = []
        for a in codes:
            ps, at, de = [], [], []
            for b in codes:
                if a == b:
                    continue
                r = notes(comp, a, b)
                if r is None:
                    continue
                ps.append(r[0])
                at.append(r[1])
                de.append(r[2])
            if ps:
                L.append((a, float(np.mean(ps)), float(np.mean(at)), float(np.mean(de))))
        L.sort(key=lambda t: -t[1])
        for r, (a, p, at, de) in enumerate(L, 1):
            out[f'{comp}:{a}'] = {'force': pct(p), 'att': round(100 * at, 1), 'def': round(100 * de, 1), 'rang': r}
    return out


# ------------------------------------------------------------------------------------------------ 4 : stats avancées
def poss(t):
    return t['FieldGoalsAttempted2'] + t['FieldGoalsAttempted3'] + 0.44 * t['FreeThrowsAttempted'] - t['OffensiveRebounds'] + t['Turnovers']


def minutes_match(t):
    try:
        mn = float(str(t.get('Minutes') or '200:00').split(':')[0])
    except ValueError:
        mn = 200.0
    return max(mn / 5, 40.0)


CLES_AV = ('rythme', 'off', 'def', 'net', 'efg', 'tov', 'orb', 'ftr', 'efg_c', 'tov_c', 'orb_c', 'ftr_c')
PLUS_PETIT = frozenset(('def', 'tov', 'efg_c', 'orb_c', 'ftr_c'))      # plus c'est petit, meilleur est le rang


def stats_avancees(M, saison):
    """Europe : {'comp:code': {rythme, off, def, net, efg, tov, orb, ftr, efg_c, tov_c, orb_c, ftr_c, n, tendance, rangs}}."""
    lignes = []
    for m in M:
        if m['saison'] != saison or m.get('futur') or not m.get('stats'):
            continue
        a, b = m['stats']
        try:
            po = (poss(a) + poss(b)) / 2
        except (KeyError, TypeError):
            continue
        if po <= 0:
            continue
        mn = minutes_match(a)
        tot = lambda t: {'fgm': t['FieldGoalsMade2'] + t['FieldGoalsMade3'], 'fg3': t['FieldGoalsMade3'],   # noqa: E731
                         'fga': t['FieldGoalsAttempted2'] + t['FieldGoalsAttempted3'], 'tov': t['Turnovers'],
                         'orb': t['OffensiveRebounds'], 'drb': t['DefensiveRebounds'], 'ftm': t['FreeThrowsMade']}
        try:
            A, B = tot(a), tot(b)
        except KeyError:
            continue
        lignes.append((f"{m['comp']}:{m['dom']}", A, B, m['pd'], m['pe'], po, mn))
        lignes.append((f"{m['comp']}:{m['ext']}", B, A, m['pe'], m['pd'], po, mn))
    return avancees(lignes, 40)


def stats_avancees_nba(M, saison, comp='N'):
    """873 : la NBA (basket/nba/etude_nba.charger : matchs exploitables, lignes de feuille [id, nom, titulaire, min,
    pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]) ; saison régulière seulement ;
    rythme = possessions par 48 minutes."""
    lignes = []
    for m in M:
        if m['saison'] != saison or not m.get('exploitable') or m.get('type', 'reguliere') != 'reguliere' or not m.get('poss'):
            continue
        tot = {}
        for code in (m['dom'], m['ext']):
            J = m['joueurs'].get(code) or []
            s_ = lambda c: sum(j[c] for j in J)   # noqa: E731
            tot[code] = {'fgm': s_(5), 'fg3': s_(7), 'fga': s_(6), 'tov': s_(17), 'orb': s_(11), 'drb': s_(12), 'ftm': s_(9)}
        mn = m.get('minutes_equipe', 240.0) / 5
        A, B = tot[m['dom']], tot[m['ext']]
        lignes.append((f"{comp}:{m['dom']}", A, B, m['pd'], m['pe'], m['poss'], mn))
        lignes.append((f"{comp}:{m['ext']}", B, A, m['pe'], m['pd'], m['poss'], mn))
    return avancees(lignes, 48)


def avancees(lignes, duree):
    """lignes : (clé 'comp:code', totaux de l'équipe, totaux de l'adversaire, points pour, points contre, possessions
    du match, minutes de jeu), dans l'ordre des dates. Totaux : fgm, fg3, fga, tov, orb, drb, ftm."""
    acc = {}
    for k, S_, O_, pf, pc, po, mn in lignes:
        x = acc.setdefault(k, {'n': 0, 'po': 0.0, 'mn': 0.0, 'pf': 0, 'pc': 0, 'nets': [],
                               'S': dict.fromkeys(('fgm', 'fg3', 'fga', 'tov', 'orb', 'drb', 'ftm'), 0.0),
                               'O': dict.fromkeys(('fgm', 'fg3', 'fga', 'tov', 'orb', 'drb', 'ftm'), 0.0)})
        x['n'] += 1
        x['po'] += po
        x['mn'] += mn
        x['pf'] += pf
        x['pc'] += pc
        x['nets'].append(100 * (pf - pc) / po)
        for c in x['S']:
            x['S'][c] += S_[c]
            x['O'][c] += O_[c]
    out = {}
    for k, x in acc.items():
        S, O = x['S'], x['O']
        if not x['po'] or not S['fga'] or not O['fga']:
            continue
        e = {'n': x['n'], 'rythme': round(duree * x['po'] / x['mn'], 1),
             'off': round(100 * x['pf'] / x['po'], 1), 'def': round(100 * x['pc'] / x['po'], 1)}
        e['net'] = round(e['off'] - e['def'], 1)
        e['efg'] = round(100 * (S['fgm'] + 0.5 * S['fg3']) / S['fga'], 1)
        e['tov'] = round(100 * S['tov'] / x['po'], 1)
        e['orb'] = round(100 * S['orb'] / max(1, S['orb'] + O['drb']), 1)
        e['ftr'] = round(100 * S['ftm'] / S['fga'], 1)
        e['efg_c'] = round(100 * (O['fgm'] + 0.5 * O['fg3']) / O['fga'], 1)
        e['tov_c'] = round(100 * O['tov'] / x['po'], 1)
        e['orb_c'] = round(100 * O['orb'] / max(1, O['orb'] + S['drb']), 1)
        e['ftr_c'] = round(100 * O['ftm'] / O['fga'], 1)
        if x['n'] >= 2 * TENDANCE_N:
            e['tendance'] = round(float(np.mean(x['nets'][-TENDANCE_N:])) - e['net'], 1)
        out[k] = e
    par_comp = {}
    for k in out:
        par_comp.setdefault(k.split(':')[0], []).append(k)
    for comp, ks in par_comp.items():
        for c in CLES_AV:
            tri = sorted(ks, key=lambda k: out[k][c] if c in PLUS_PETIT else -out[k][c])
            for r, k in enumerate(tri, 1):
                out[k].setdefault('rangs', {})[c] = r
    return out


# ------------------------------------------------------------------------------------------------ 873 : la veille
def memoriser(suivi, projection, jour):
    """873 : garde au suivi (clé « _projection ») la chance de la première zone de chaque club, et rend celle de la
    VEILLE (le dernier calcul du jour précédent) : {'comp:code|groupe': %} — pour dire qui a gagné ou perdu des chances
    (post X de l'administrateur, appli). Modifie suivi."""
    cur = {f'{comp}:{c}': x['zones'][0] for comp, G in (projection or {}).items() for g in G for c, x in g['equipes'].items()}
    P = suivi.get('_projection') if isinstance(suivi.get('_projection'), dict) else {}
    if P.get('jour') != jour:
        P = {'jour': jour, 'veille': P.get('actuel') or {}, 'actuel': cur}
    else:
        P['actuel'] = cur
    suivi['_projection'] = P
    return P['veille']
