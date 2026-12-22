#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/fiche_equipes.py — paquet 1110 (21/12/2026, Lucas : après la nouveauté « stats équipes » d'un concurrent, « fais le
maximum pour avoir toutes les informations possibles et inimaginables. Que tout soit clair et limpide. »).

L'onglet « Équipes » de la fiche d'un match basket (NBA, EuroLeague, EuroCup) — algo/basket.html, vueEquipes. Calculs SANS
réseau, à partir de nos seules collectes (feuilles de match officielles, jeu par jeu, positions des tirs). DESCRIPTIF :
rien de tout cela ne change le % de l'algo, qui reste la référence. Aucune cote, aucun conseil.

DEUX NIVEAUX, selon les conventions du site (fiche_plus 1067 : le complet à l'accès Plus, la version libre limitée aux
matchs ouverts) :
  1) GRATUIT — dans le document du basket (basket.json / nba.json, donc aussi *_libre et *_compte) :
       doc['equipes'][« comp:code »]['fe'] = {
         n        matchs de la saison comptés (NBA : saison régulière ; Europe : toute la saison de la compétition),
         nr       nombre d'équipes classées dans la compétition (rangs « sur nr »),
         r        {statistique: [valeur, rang]} (rang 1 = la meilleure ; rythme et volumes : 1 = le plus haut),
         f        {'5'|'10'|'20': [n, victoires, points pour, points contre]} (les 5, 10, 20 derniers matchs de la saison),
         lieu     {'D'|'E': [n, victoires, points pour, points contre]} (à domicile, à l'extérieur),
         serie    série en cours (+ victoires, − défaites de suite),
         repos    NBA : {'0'|'1'|'2': [n, victoires]} selon les jours de repos avant le match (0 = deux soirs de suite),
         cles     joueurs clés : [[id, nom, matchs, minutes, points, rebonds, passes, points sur ses 5 derniers]] (8 au plus),
         tiers    0, 1 ou 2 : son tiers au classement actuel (pour « face à ce niveau »)}
       et, pour chaque match du document, m['fe'] = {ff: face-à-face (10 dernières rencontres, bilan, écart moyen),
       repos: NBA, jours de repos de chaque équipe avant CE match}.
  2) PLUS — dans la fiche (site/algo/nba_fiche.json, basket_fiche.json ; version libre : seulement les matchs ouverts,
     offerts ou commencés, comme les joueurs) : fiche['eqm'][id du match à venir] = {
         niv      bilan contre chaque tiers du classement actuel (NBA : 1–10, 11–20, 21–30 ; Europe : tiers des équipes),
                  adv_tiers (le tiers de l'adversaire du soir), bornes (les rangs de chaque tiers),
         pro      bilan contre les équipes qui partagent un profil de l'adversaire du soir (règles écrites de fiche_plus 1067),
         avs      AVEC / SANS chaque joueur important : [[id, nom, avec, sans, matchs joués, minutes, points]] ;
                  avec/sans = [n, victoires, points pour, points contre] — moyennes ABSENTES sous MIN_AVS matchs,
         ec       fréquences passées : répartition des écarts, totaux et points de l'équipe « au moins X »,
         zones    tirs par zone (si les positions des tirs sont collectées et vérifiées) : répartition, réussite, ce que
                  l'adversaire concède dans chaque zone}.

RÈGLES (écrites avant le code, 21/12/2026) :
  - « Avec » un joueur = les matchs de son équipe cette saison où il a joué ; « sans » = ceux où il n'a pas joué, À PARTIR de
    son premier match avec cette équipe cette saison (un joueur arrivé en cours de saison n'est pas « absent » des matchs
    d'avant son arrivée). Joueurs : les AVS_N qui ont le plus joué (minutes totales) parmi ceux dont le dernier match de la
    saison est avec cette équipe, plus les absents et incertains annoncés de CE match (au moins 3 matchs joués). Sous
    MIN_AVS (10) matchs d'un côté : le nombre de matchs et le bilan seulement, jamais de moyenne ni de %.
  - Tiers : classement actuel de la compétition (victoires / matchs, puis écart de points, puis code) ; NBA : 10 par tiers
    (toute la ligue) ; Europe : un tiers des équipes classées (arrondi au-dessus). L'adversaire d'un match passé est rangé
    selon le classement ACTUEL (descriptif, dit sur la page).
  - Rangs : parmi les équipes de la compétition qui ont au moins MIN_RANG matchs avec feuille ; ex æquo = même rang.
  - Une statistique absente de nos collectes n'apparaît pas (Europe : pas de positions de tirs sans le fichier de la
    collecte 936 ; nulle part : points de contre-attaque, points de deuxième chance).
"""
import math

PAQUET = 1110
MIN_RANG = 3                       # matchs avec feuille pour être classé sur une statistique
MIN_AVS = 10                       # avec / sans : pas de moyenne ni de % sous 10 matchs d'un côté
AVS_N = 8                          # joueurs importants par équipe (minutes totales de la saison)
CLES_N = 8                         # joueurs clés listés (gratuit)
FF_N = 10                          # face-à-face : les 10 dernières rencontres
FORMES = (5, 10, 20)
DUREE = {'N': 48, 'E': 40, 'U': 40}
# statistiques classées : clé → sens (+1 : plus c'est haut, meilleur ; −1 : plus c'est bas, meilleur ; 0 : neutre, rang 1 =
# le plus haut). Les libellés sont dans algo/basket.html (FE_STATS), en français et en anglais.
STATS = (('pts', 1), ('pts_c', -1), ('off', 1), ('def', -1), ('net', 1), ('rythme', 0),
         ('t2', 1), ('t2_c', -1), ('t3', 1), ('t3_c', -1), ('t3t', 0), ('t3t_c', -1), ('lf', 1), ('lft', 1), ('lft_c', -1),
         ('ro', 1), ('ro_c', -1), ('rd', 1), ('pas', 1), ('pas_c', -1), ('bp', -1), ('bp_c', 1), ('int', 1), ('ctr', 1),
         ('ctr_c', -1))
CHAMPS = ('t2r', 't2t', 't3r', 't3t', 'lfr', 'lft', 'ro', 'rd', 'pas', 'int', 'bp', 'ctr')


def _r1(x):
    return None if x is None else round(float(x), 1)


# ------------------------------------------------------------------------------------------------ données d'entrée
def tot_europe(t):
    """Totaux officiels d'une équipe (feuille EuroLeague / EuroCup) → totaux normalisés ; None si illisibles."""
    try:
        return {'t2r': t['FieldGoalsMade2'], 't2t': t['FieldGoalsAttempted2'], 't3r': t['FieldGoalsMade3'],
                't3t': t['FieldGoalsAttempted3'], 'lfr': t['FreeThrowsMade'], 'lft': t['FreeThrowsAttempted'],
                'ro': t['OffensiveRebounds'], 'rd': t['DefensiveRebounds'], 'pas': t['Assistances'], 'int': t['Steals'],
                'bp': t['Turnovers'], 'ctr': t['BlocksFavour']}
    except (KeyError, TypeError):
        return None


def tot_nba(J):
    """Lignes ESPN d'une équipe (colonnes de basket/nba/etude_nba : 5 paniers, 6 tirs, 7-8 à 3 pts, 9-10 lancers, 11-12
    rebonds off/déf, 14 passes, 15 interceptions, 16 contres, 17 pertes) → totaux normalisés ; None si vide."""
    if not J:
        return None
    s = lambda c: sum(j[c] for j in J)   # noqa: E731
    return {'t2r': s(5) - s(7), 't2t': s(6) - s(8), 't3r': s(7), 't3t': s(8), 'lfr': s(9), 'lft': s(10), 'ro': s(11),
            'rd': s(12), 'pas': s(14), 'int': s(15), 'bp': s(17), 'ctr': s(16)}


def matchs_europe(M, poss, minutes_match):
    """basket/etude_joueurs.charger_joueurs → matchs normalisés (toutes saisons, EuroLeague et EuroCup), par date.
    Un match normalisé : {comp, saison, date, dom, ext, pd, pe, reg, T: {code: totaux} | None, po, mn, J: {code: [(id, nom,
    minutes, points, rebonds, passes)]}}."""
    out = []
    for m in M:
        if m.get('futur') or m.get('pd') is None:
            continue
        g = {'comp': m['comp'], 'saison': m['saison'], 'date': m['date'].isoformat() if hasattr(m['date'], 'isoformat') else str(m['date']),
             'dom': m['dom'], 'ext': m['ext'], 'pd': int(m['pd']), 'pe': int(m['pe']), 'reg': True, 'T': None, 'J': {}}
        st = m.get('stats')
        if st:
            a, b = tot_europe(st[0]), tot_europe(st[1])
            try:
                po, mn = (poss(st[0]) + poss(st[1])) / 2, minutes_match(st[0])
            except (KeyError, TypeError):
                po = mn = None
            if a and b and po:
                g.update({'T': {m['dom']: a, m['ext']: b}, 'po': po, 'mn': mn})
        for code, L in (m.get('joueurs') or {}).items():
            g['J'][code] = [(f"{m['comp']}:{pid}", nom, float(v[0]), float(v[1]), float(v[10]), float(v[11])) for pid, v, nom in L]
        out.append(g)
    out.sort(key=lambda g: (g['date'], g['comp']))
    return out


def matchs_nba(M):
    """basket/nba/etude_nba.charger → matchs normalisés (toutes saisons). reg : saison régulière."""
    out = []
    for m in M:
        g = {'comp': 'N', 'saison': m['saison'], 'date': m['jour'], 'dom': m['dom'], 'ext': m['ext'], 'pd': int(m['pd']),
             'pe': int(m['pe']), 'reg': m.get('type', 'reguliere') == 'reguliere', 'T': None, 'J': {}}
        if m.get('exploitable') and m.get('poss'):
            a, b = tot_nba(m['joueurs'][m['dom']]), tot_nba(m['joueurs'][m['ext']])
            if a and b:
                g.update({'T': {m['dom']: a, m['ext']: b}, 'po': m['poss'], 'mn': (m.get('minutes_equipe') or 240.0) / 5})
            g['J'] = {c: [(f'N:{j[0]}', j[1], float(j[3]), float(j[4]), float(j[13]), float(j[14])) for j in L]
                      for c, L in m['joueurs'].items()}
        out.append(g)
    out.sort(key=lambda g: g['date'])
    return out


# ------------------------------------------------------------------------------------------------ 1) gratuit
def _vue(g, code):
    """(points pour, points contre, à domicile ?) du point de vue de `code`."""
    dom = code == g['dom']
    return (g['pd'], g['pe'], True) if dom else (g['pe'], g['pd'], False)


def _bilan(L, code):
    """[n, victoires, points pour moyens, points contre moyens] sur les matchs L."""
    if not L:
        return [0, 0, None, None]
    P = [_vue(g, code) for g in L]
    return [len(P), sum(1 for a, b, _ in P if a > b), _r1(sum(a for a, _, _ in P) / len(P)), _r1(sum(b for _, b, _ in P) / len(P))]


def par_equipe(G, comp, saison):
    """{code: [matchs de la saison, par date]} (toutes phases)."""
    out = {}
    for g in G:
        if g['comp'] == comp and g['saison'] == saison:
            for c in (g['dom'], g['ext']):
                out.setdefault(c, []).append(g)
    return out


def classement(PE):
    """PE : {code: matchs} → [codes] du premier au dernier (victoires / matchs, écart de points, code) ; matchs comptés :
    ceux marqués reg (NBA : saison régulière)."""
    cle = {}
    for c, L in PE.items():
        R = [g for g in L if g['reg']]
        if not R:
            continue
        v = sum(1 for g in R if _vue(g, c)[0] > _vue(g, c)[1])
        dif = sum(_vue(g, c)[0] - _vue(g, c)[1] for g in R)
        cle[c] = (-v / len(R), -dif, c)
    return sorted(cle, key=lambda c: cle[c])


def tiers_de(ordre, comp):
    """{code: 0 | 1 | 2} et les bornes [[1, 10], [11, 20], [21, 30]]."""
    n = len(ordre)
    if not n:
        return {}, []
    t = 10 if comp == 'N' and n >= 21 else max(1, math.ceil(n / 3))
    T = {c: min(2, i // t) for i, c in enumerate(ordre)}
    bornes = [[1, min(t, n)], [t + 1, min(2 * t, n)], [2 * t + 1, n]]
    return T, [b for b in bornes if b[0] <= b[1]]


def mesures(PE, comp):
    """Statistiques de la saison de chaque équipe (matchs reg avec feuille) → {code: {stat: valeur}}."""
    out = {}
    for c, L in PE.items():
        A = [g for g in L if g['reg'] and g.get('T') and c in g['T']]
        if len(A) < MIN_RANG:
            continue
        S = dict.fromkeys(CHAMPS, 0.0)
        O = dict.fromkeys(CHAMPS, 0.0)
        pf = pc = po = mn = 0.0
        for g in A:
            adv = g['ext'] if c == g['dom'] else g['dom']
            a, b, _ = _vue(g, c)
            pf, pc, po, mn = pf + a, pc + b, po + g['po'], mn + g['mn']
            for k in CHAMPS:
                S[k] += g['T'][c][k]
                O[k] += g['T'][adv][k]
        n = len(A)
        pct = lambda r, t: round(100 * r / t, 1) if t else None   # noqa: E731
        out[c] = {'pts': _r1(pf / n), 'pts_c': _r1(pc / n), 'off': _r1(100 * pf / po), 'def': _r1(100 * pc / po),
                  'net': _r1(100 * (pf - pc) / po), 'rythme': _r1(DUREE.get(comp, 40) * po / mn) if mn else None,
                  't2': pct(S['t2r'], S['t2t']), 't2_c': pct(O['t2r'], O['t2t']), 't3': pct(S['t3r'], S['t3t']),
                  't3_c': pct(O['t3r'], O['t3t']), 't3t': _r1(S['t3t'] / n), 't3t_c': _r1(O['t3t'] / n),
                  'lf': pct(S['lfr'], S['lft']), 'lft': _r1(S['lft'] / n), 'lft_c': _r1(O['lft'] / n),
                  'ro': _r1(S['ro'] / n), 'ro_c': _r1(O['ro'] / n), 'rd': _r1(S['rd'] / n), 'pas': _r1(S['pas'] / n),
                  'pas_c': _r1(O['pas'] / n), 'bp': _r1(S['bp'] / n), 'bp_c': _r1(O['bp'] / n), 'int': _r1(S['int'] / n),
                  'ctr': _r1(S['ctr'] / n), 'ctr_c': _r1(O['ctr'] / n)}
    return out


def rangs(V):
    """V : {code: {stat: valeur}} → {code: {stat: [valeur, rang]}} (ex æquo : même rang)."""
    out = {c: {} for c in V}
    for k, sens in STATS:
        P = [(c, x[k]) for c, x in V.items() if x.get(k) is not None]
        P.sort(key=lambda t: (t[1] if sens == -1 else -t[1], t[0]))
        prec, r = None, 0
        for i, (c, v) in enumerate(P, 1):
            if v != prec:
                r, prec = i, v
            out[c][k] = [v, r]
    return out


def serie(L, code):
    s = 0
    for g in reversed(L):
        a, b, _ = _vue(g, code)
        v = a > b
        if s == 0 or (s > 0) == v:
            s += 1 if v else -1
        else:
            break
    return s


def jours_repos(L):
    """Jours de repos avant chaque match de la liste (même équipe, même saison) : None pour le premier."""
    import datetime as dt
    out, prec = [], None
    for g in L:
        d = dt.date.fromisoformat(g['date'][:10])
        out.append(None if prec is None else max(0, (d - prec).days - 1))
        prec = d
    return out


def derniers_clubs(G, comp, saison):
    """{id joueur: code de l'équipe de son dernier match de la saison dans la compétition}."""
    out = {}
    for g in G:
        if g['comp'] == comp and g['saison'] == saison:
            for c, J in (g.get('J') or {}).items():
                for x in J:
                    if x[2] > 0:
                        out[x[0]] = c
    return out


def joueurs_cles(L, code, n=CLES_N, dern=None):
    """Les joueurs de l'équipe cette saison (dernier match de la saison avec elle, si `dern` est donné) : [[id, nom,
    matchs, minutes, points, rebonds, passes, points sur ses 5 derniers]], par minutes moyennes ; au moins 3 matchs et un
    tiers des matchs de l'équipe avec feuille."""
    J = {}
    avec = [g for g in L if g.get('J') and code in g['J']]
    for g in avec:
        for (pid, nom, mn, pts, reb, pas) in g['J'][code]:
            if mn <= 0:
                continue
            J.setdefault(pid, [nom, []])[1].append((mn, pts, reb, pas))
            J[pid][0] = nom
    seuil = max(3, len(avec) // 3)
    out = []
    for pid, (nom, X) in J.items():
        if len(X) < seuil or (dern is not None and dern.get(pid, code) != code):
            continue
        k = len(X)
        moy = [sum(x[i] for x in X) / k for i in range(4)]
        d5 = X[-5:]
        out.append([pid, nom, k, _r1(moy[0]), _r1(moy[1]), _r1(moy[2]), _r1(moy[3]), _r1(sum(x[1] for x in d5) / len(d5))])
    out.sort(key=lambda x: (-x[3], x[0]))
    return out[:n]


def face_a_face(G, a, b, avant, comps, saison=None, n=FF_N):
    """Les rencontres a–b avant la date `avant`, dans les compétitions `comps` (toutes saisons connues) → {n, v (victoires
    de a), depuis (saison du plus ancien), der: [[date, comp, a à domicile 1|0, points de a, points de b]] (n dernières),
    e10 (écart moyen de a sur ces dernières), s: [n, victoires de a] cette saison} ou None."""
    L = [g for g in G if g['comp'] in comps and {g['dom'], g['ext']} == {a, b} and g['date'] < avant]
    if not L:
        return None
    P = [(g, *(_vue(g, a)[:2])) for g in L]
    der = P[-n:][::-1]
    S = [x for x in P if saison is not None and x[0]['saison'] == saison]
    return {'n': len(P), 'v': sum(1 for _, p, q in P if p > q), 'depuis': min(g['saison'] for g in L),
            'der': [[g['date'][:10], g['comp'], int(g['dom'] == a), p, q] for g, p, q in der],
            'e10': _r1(sum(p - q for _, p, q in der) / len(der)), 's': [len(S), sum(1 for _, p, q in S if p > q)]}


def comps_de(comp):
    """Compétitions du face-à-face : la NBA seule ; en Europe, EuroLeague et EuroCup confondues (comme fiche_plus 1067)."""
    return ('N',) if comp == 'N' else ('E', 'U')


def enrichir_libre(doc, G, comps, saison=None):
    import datetime as dt
    """Pose doc['equipes'][k]['fe'] (équipes des compétitions `comps`) et m['fe'] pour chaque match du document.
    → nombre d'équipes enrichies."""
    saison = saison if saison is not None else doc.get('saison')
    if saison is None:
        return 0
    E = doc.get('equipes') or {}
    n_eq = 0
    for comp in comps:
        PE = par_equipe(G, comp, saison)
        V = rangs(mesures(PE, comp))
        T, bornes = tiers_de(classement(PE), comp)
        DC = derniers_clubs(G, comp, saison)
        doc.setdefault('fe_regles', {})[comp] = {'paquet': PAQUET, 'nr': len(V), 'bornes': bornes, 'min_avs': MIN_AVS}
        for c, L in PE.items():
            e = E.get(f'{comp}:{c}')
            if e is None:
                continue
            R = [g for g in L if g['reg']]
            fe = {'n': len(R), 'nr': len(V), 'serie': serie(L, c),
                  'f': {str(k): _bilan(L[-k:], c) for k in FORMES if k == FORMES[0] or len(L) > FORMES[FORMES.index(k) - 1]},
                  'lieu': {'D': _bilan([g for g in R if g['dom'] == c], c), 'E': _bilan([g for g in R if g['ext'] == c], c)}}
            if c in V:
                fe['r'] = V[c]
            if c in T:
                fe['tiers'] = T[c]
            if comp == 'N':
                rep = {}
                for g, j in zip(L, jours_repos(L)):
                    if j is None or not g['reg']:
                        continue
                    x = rep.setdefault(str(min(j, 2)), [0, 0])
                    x[0] += 1
                    x[1] += int(_vue(g, c)[0] > _vue(g, c)[1])
                fe['repos'] = rep
            cl = joueurs_cles(L, c, dern=DC)
            if cl:
                fe['cles'] = cl
            e['fe'] = fe
            n_eq += 1
    for m in doc.get('matchs') or []:
        comp = m.get('comp')
        if comp not in comps:
            continue
        a, b = (m.get('dom') or {}).get('code'), (m.get('ext') or {}).get('code')
        jour = str(m.get('date') or '')[:10]
        if not a or not b or not jour:
            continue
        x = {}
        ff = face_a_face(G, a, b, jour, comps_de(comp), saison)
        if ff:
            x['ff'] = ff
        if comp == 'N':
            rp = {}
            for cote, code in (('dom', a), ('ext', b)):
                prec = [g['date'][:10] for g in G if g['comp'] == comp and g['saison'] == saison and code in (g['dom'], g['ext'])
                        and g['date'][:10] < jour]
                if prec:
                    rp[cote] = max(0, (dt.date.fromisoformat(jour) - dt.date.fromisoformat(max(prec))).days - 1)
            if rp:
                x['repos'] = rp
        if x:
            m['fe'] = x
    return n_eq


# ------------------------------------------------------------------------------------------------ 2) Plus
def _ids_annonces(m, cote):
    """Identifiants des absents / incertains annoncés pour ce match (NBA : rapport officiel ; partout : « incertain »,
    absent des 2 derniers matchs)."""
    out = set()
    for cle in ('absents', 'incertains'):
        for x in ((m.get(cle) or {}).get(cote) or []):
            if isinstance(x, (list, tuple)) and x and x[0]:
                out.add(str(x[0]))
    for j in ((m.get('joueurs') or {}).get(cote) or []):
        if j.get('incertain'):
            out.add(str(j.get('id')))
    return out


def avec_sans(L, code, annonces=(), n=AVS_N, min_avs=MIN_AVS, dern=None):
    """Voir la règle de l'en-tête. L : matchs de l'équipe cette saison (par date) ; dern : derniers_clubs (un joueur
    parti n'est plus « de l'équipe »)."""
    F = [g for g in L if g.get('J') and code in g['J']]                 # matchs avec feuille
    joue, premier, minutes_, stats = {}, {}, {}, {}
    for i, g in enumerate(F):
        for (pid, nom, mn, pts, _r, _p) in g['J'][code]:
            if mn <= 0:
                continue
            joue.setdefault(pid, set()).add(i)
            premier.setdefault(pid, i)
            minutes_[pid] = minutes_.get(pid, 0.0) + mn
            st = stats.setdefault(pid, [nom, 0, 0.0, 0.0])
            st[0] = nom
            st[1] += 1
            st[2] += mn
            st[3] += pts
    actuels = [p for p in minutes_ if (dern or {}).get(p, code) == code]
    choix = sorted(actuels, key=lambda p: (-minutes_[p], p))[:n]
    for p in sorted(set(annonces) - set(choix)):
        if p in stats and stats[p][1] >= 3:
            choix.append(p)
    out = []
    for p in choix:
        A = [F[i] for i in sorted(joue[p])]
        S = [g for i, g in enumerate(F) if i >= premier[p] and i not in joue[p]]
        couper = lambda b: b if b[0] >= min_avs else b[:2]   # noqa: E731
        nom, k, mn, pts = stats[p]
        out.append([p, nom, couper(_bilan(A, code)), couper(_bilan(S, code)), k, _r1(mn / k), _r1(pts / k)])
    return out


def niveaux(L, code, T):
    """Bilan contre chaque tiers du classement actuel : [[n, victoires] × 3] (matchs reg)."""
    out = [[0, 0], [0, 0], [0, 0]]
    for g in L:
        if not g['reg']:
            continue
        adv = g['ext'] if code == g['dom'] else g['dom']
        if adv not in T:
            continue
        a, b, _ = _vue(g, code)
        out[T[adv]][0] += 1
        out[T[adv]][1] += int(a > b)
    return out


def contre_profils(L, code, profils_de, cibles):
    """Bilan contre les équipes qui ont chacun des profils `cibles` (de l'adversaire du soir) : [[profil, n, victoires]]."""
    out = []
    for p in cibles:
        n = v = 0
        for g in L:
            if not g['reg']:
                continue
            adv = g['ext'] if code == g['dom'] else g['dom']
            if p in (profils_de(adv) or ()):
                a, b, _ = _vue(g, code)
                n += 1
                v += int(a > b)
        if n:
            out.append([p, n, v])
    return out


def seuils_autour(x, pas=5, k=2):
    """Paliers ronds autour d'une moyenne : (c − k·pas … c + k·pas), c = multiple de `pas` le plus proche."""
    c = int(round(x / pas) * pas)
    return [c + i * pas for i in range(-k, k + 1)]


def frequences(L, code, seuils_total, seuils_pts):
    """Fréquences passées (matchs reg de la saison) : écarts par tranches [V 15+, V 10-14, V 6-9, V 1-5, D 1-5, D 6-9,
    D 10-14, D 15+], totaux du match « au moins X », points de l'équipe « au moins X ». DESCRIPTIF."""
    R = [g for g in L if g['reg']]
    ec = [0] * 8
    for g in R:
        a, b, _ = _vue(g, code)
        d = abs(a - b)
        i = 0 if d >= 15 else 1 if d >= 10 else 2 if d >= 6 else 3
        ec[i if a > b else 7 - i] += 1
    return {'n': len(R), 'ec': ec,
            'tot': [[s, sum(1 for g in R if g['pd'] + g['pe'] >= s)] for s in seuils_total],
            'pts': [[s, sum(1 for g in R if _vue(g, code)[0] >= s)] for s in seuils_pts]}


def zones_attaque(comp, tirs, n_matchs, bloc):
    """Ce que chaque équipe TIRE par zone (basket/zones_tir.py, mêmes zones et même panier recalé) → {code: {zone:
    [tentés par match, réussite %, part des tirs %]}, '_raquette': {code: points par match dans la raquette}} ;
    {} si la vérification des positions a échoué."""
    import zones_tir as ZT
    if not bloc or not bloc.get('ok'):
        return {}
    cal = (bloc.get('verif') or {}).get('calage')
    avant = ZT._CALAGE.get(comp)
    if cal:
        ZT._CALAGE[comp] = {'hx': cal['hx'], 'hy': cal['hy']}
    try:
        A = {}
        for t in tirs:
            z = ZT.zone(comp, t['x'], t['y'], t.get('valeur'))
            if z is None or not t.get('equipe'):
                continue
            x = A.setdefault(t['equipe'], {}).setdefault(z, [0, 0])
            x[0] += 1
            x[1] += 1 if t.get('reussi') else 0
    finally:
        if avant is None:
            ZT._CALAGE.pop(comp, None)
        else:
            ZT._CALAGE[comp] = avant
    out, raq = {}, {}
    for e, Z in A.items():
        n = max(1, n_matchs.get(e, 1))
        tot = sum(x[0] for x in Z.values()) or 1
        out[e] = {z: [_r1(x[0] / n), round(100 * x[1] / x[0], 1) if x[0] else None, round(100 * x[0] / tot, 1)] for z, x in Z.items()}
        raq[e] = _r1(2 * sum(Z.get(z, [0, 0])[1] for z in ('cercle', 'raquette')) / n)
    out['_raquette'] = raq
    return out


def plus(doc, G, comps, saison=None, zones_att=None, profils_par_comp=None):
    """La partie Plus de l'onglet Équipes : {id du match à venir: {...}} (voir l'en-tête)."""
    saison = saison if saison is not None else doc.get('saison')
    out = {}
    if saison is None:
        return out
    cache = {}
    for m in doc.get('matchs') or []:
        comp = m.get('comp')
        if comp not in comps or m.get('statut') != 'a_venir':
            continue
        if comp not in cache:
            PE = par_equipe(G, comp, saison)
            T, bornes = tiers_de(classement(PE), comp)
            cache[comp] = (PE, T, derniers_clubs(G, comp, saison), bornes)
        PE, T, DC, bornes = cache[comp]
        a, b = (m.get('dom') or {}).get('code'), (m.get('ext') or {}).get('code')
        if a not in PE or b not in PE:
            continue
        x = {'niv': {}, 'avs': {}, 'ec': {}}
        prof = (profils_par_comp or {}).get(comp) or {}
        moy_tot = [sum(g['pd'] + g['pe'] for g in PE[c] if g['reg']) / max(1, sum(1 for g in PE[c] if g['reg'])) for c in (a, b)]
        moy_pts = [sum(_vue(g, c)[0] for g in PE[c] if g['reg']) / max(1, sum(1 for g in PE[c] if g['reg'])) for c in (a, b)]
        s_tot, s_pts = seuils_autour(sum(moy_tot) / 2), seuils_autour(sum(moy_pts) / 2)
        for cote, c, adv in (('dom', a, b), ('ext', b, a)):
            x['niv'][cote] = niveaux(PE[c], c, T)
            x['avs'][cote] = avec_sans(PE[c], c, _ids_annonces(m, cote), dern=DC)
            x['ec'][cote] = frequences(PE[c], c, s_tot, s_pts)
            if prof.get(adv):
                cp = contre_profils(PE[c], c, lambda e: prof.get(e), prof[adv])
                if cp:
                    x.setdefault('pro', {})[cote] = cp
        x['adv_tiers'] = {'dom': T.get(b), 'ext': T.get(a)}
        x['bornes'] = bornes                                            # les groupes du classement (1–10, 11–20, 21–30…)
        Z = (zones_att or {}).get(comp) or {}
        D_ = ((doc.get('zones_tir') or {}).get(comp) or {})
        if Z and D_.get('ok') and a in Z and b in Z:
            x['zones'] = {'dom': {'a': Z[a], 'c': (D_.get('defense') or {}).get(a) or {}, 'rq': (Z.get('_raquette') or {}).get(a)},
                          'ext': {'a': Z[b], 'c': (D_.get('defense') or {}).get(b) or {}, 'rq': (Z.get('_raquette') or {}).get(b)},
                          'ligue': D_.get('ligue') or {}, 'n': D_.get('n_equipes')}
        out[m['id']] = x
    return out


def profils_saison(G, comp, saison):
    """{code: [profils]} de la saison (règles écrites de basket/fiche_plus.py 1067, au moins 10 matchs) ; {} sinon."""
    import fiche_plus as FPL
    lignes = []
    for g in G:
        if g['comp'] != comp or g['saison'] != saison or not g['reg'] or not g.get('T'):
            continue
        for c, adv in ((g['dom'], g['ext']), (g['ext'], g['dom'])):
            O = g['T'][adv]
            lignes.append((comp, saison, c, g['po'], g['mn'], {'tpm': O['t3r'], 'fgm2': O['t2r'], 'fga2': O['t2t'], 'reb': O['ro'] + O['rd']}))
    PR = FPL.profils_equipes(lignes, {comp: DUREE.get(comp, 40)})
    return {k[2]: v['p'] for k, v in PR.items() if v.get('p')}


def ouverts(eqm, doc_libre):
    """La partie Plus pour la version libre de la fiche : seulement les matchs ouverts (à venir non verrouillés : offerts ou
    commencés), comme les joueurs de fiche_plus.version_libre."""
    ok = {m.get('id') for m in (doc_libre.get('matchs') or []) if m.get('statut') == 'a_venir' and not m.get('verrou')}
    return {k: v for k, v in (eqm or {}).items() if k in ok}


def attacher(fiche, fiche_libre, eqm, doc_libre):
    """Pose la partie Plus dans la fiche complète et, filtrée, dans la version libre. Fiche absente (fiche_plus en échec) :
    une fiche minimale, pour que l'onglet Équipes garde sa partie Plus. → (fiche, fiche_libre)."""
    if fiche is None:
        fiche = {'paquet': PAQUET, 'j': {}}
    if fiche_libre is None:
        fiche_libre = {'paquet': PAQUET, 'j': {}, 'acces': 'libre'}
    fiche['eqm'] = eqm
    fiche_libre = dict(fiche_libre)
    fiche_libre['eqm'] = ouverts(eqm, doc_libre)
    return fiche, fiche_libre
