#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tendances.py — EN PROGRÈS OU EN BAISSE, CRITÈRE PAR CRITÈRE (05/12/2026, paquet 712, Lucas : « étudier les données de
chaque joueur pour savoir sur tous les critères s'il progresse ou régresse… il est passé de 51 % de premières balles
à 57 % sur les dernières semaines, il fait moins de fautes »).

Pour chaque joueur, ses FENETRE_J derniers jours (fenêtre récente) contre le reste de sa saison (avant la fenêtre),
d'après nos feuilles de match (tableaux principaux ATP, WTA, Challenger, matchs terminés, statistiques complètes) :
  pr  1res balles (sur les points de service)          ac  aces (par point de service)
  p1  points gagnés derrière la 1re balle              df  doubles fautes (par point de service)
  p2  points gagnés derrière la 2e balle               r1  points gagnés au retour de la 1re balle adverse
  bs  balles de break sauvées                          r2  points gagnés au retour de la 2e balle adverse
Une évolution n'est retenue que si elle dépasse le hasard : |z| ≥ Z_MIN, la variance étant mesurée ENTRE LES MATCHS
(les points d'un même match ne sont pas indépendants : avec un test point par point, le hasard seul « trouvait » 70 %
des évolutions — vérifié le 05/12 en mélangeant les dates des matchs), un écart d'au moins ECART_MIN points de %, au
moins MIN_MATCHS matchs et N_MIN points des deux côtés, SUR LA MÊME SURFACE (celle la plus jouée récemment).
Contrôle du 05/12/2026 (dates des matchs mélangées au sein de chaque joueur, 5 tirages) : 36 évolutions trouvées,
10 en moyenne dans un monde sans évolution — environ 7 sur 10 sont réelles : l'affichage dit « en progrès / en
baisse », jamais plus. Hors saison (peu de matchs récents), il y en a peu. Les chiffres sont bruts : un calendrier
d'adversaires plus faibles ou plus forts peut en expliquer une partie (c'est l'étude de l'algo qui les corrige).
INFORMATION DESCRIPTIVE : rien n'entre dans le % de l'algo. scripts/tops.py appelle ce module (tops_rangs.json,
« tendances ») ; les pages joueurs et les pages de match (abonnés Plus) les affichent.
"""
import collections
import datetime as dt
import math

FENETRE_J = 42
Z_MIN = 3.0
MIN_MATCHS = 6                       # matchs de chaque côté (fenêtre récente, reste de la saison)
ECART_MIN = 2.0                      # points de % (aces et doubles fautes : 1 point pour 100 points de service)
N_MIN = {'pr': 250, 'p1': 150, 'p2': 100, 'ac': 250, 'df': 250, 'r1': 150, 'r2': 100, 'bs': 30}
ORDRE = ('pr', 'p1', 'p2', 'ac', 'df', 'r1', 'r2', 'bs')
ECART_MIN_K = {'ac': 1.0, 'df': 1.0}


def compter(det, gagnant_est_moi):
    """(numérateur, dénominateur) par critère pour un joueur dans un match, depuis le détail de la feuille."""
    moi, lui = (det['w'], det['l']) if gagnant_est_moi else (det['l'], det['w'])
    svpt, in1, w1, w2, ace, df, bpf, bps, _ = moi
    o_svpt, o_in1, o_w1, o_w2 = lui[0], lui[1], lui[2], lui[3]
    if not svpt or not in1 or svpt <= in1 or not o_svpt or not o_in1 or o_svpt <= o_in1:
        return None
    return {'pr': (in1, svpt), 'p1': (w1, in1), 'p2': (w2, svpt - in1), 'ac': (ace, svpt), 'df': (df, svpt),
            'r1': (o_in1 - o_w1, o_in1), 'r2': ((o_svpt - o_in1) - o_w2, o_svpt - o_in1), 'bs': (bps, bpf)}


def accumuler(matchs, aujourdhui, fenetre=FENETRE_J):
    """matchs : [(clé du joueur, nom, date, comptes, surface)] → {clé: {'nom', 'surface', 'recent': {k: [(n, d)…]},
    'avant': {…}, 'mr', 'ma'}} — un couple par match (la variance se mesure ENTRE les matchs). Les deux côtés ne gardent
    que la surface la plus jouée dans la fenêtre récente : passer de la terre au dur change les aces sans que le joueur
    ait progressé."""
    lim = aujourdhui - dt.timedelta(days=fenetre)
    par = collections.defaultdict(list)
    for x in matchs:
        par[x[0]].append(x)
    out = {}
    for cle, L in par.items():
        rec = [x for x in L if x[2] > lim]
        if not rec:
            continue
        surf = collections.Counter(x[4] if len(x) > 4 else None for x in rec).most_common(1)[0][0]
        x_ = {'nom': L[0][1], 'surface': surf, 'recent': collections.defaultdict(list),
              'avant': collections.defaultdict(list), 'mr': 0, 'ma': 0}
        for _, _, jour, c, *sf in L:
            if (sf[0] if sf else None) != surf:
                continue
            cote = 'recent' if jour > lim else 'avant'
            x_['mr' if cote == 'recent' else 'ma'] += 1
            for k, (n, d) in c.items():
                if d > 0 and 0 <= n <= d:
                    x_[cote][k].append((n, d))
        out[cle] = x_
    return out


def _taux_var(L):
    """(taux, variance du taux, points) — estimateur par rapport, variance entre les matchs (un match où tout va bien
    ou mal compte pour un match, pas pour 80 points indépendants)."""
    N, D, m = sum(n for n, _ in L), sum(d for _, d in L), len(L)
    if not D or m < MIN_MATCHS:
        return None, None, D
    p = N / D
    v = sum((n - p * d) ** 2 for n, d in L) / D ** 2 * m / (m - 1)
    return p, v, D


def evolution(r, a, k):
    """(récent %, avant %, écart, z) ou None si trop peu de points ou sous le seuil du hasard."""
    pr_, vr, dr = _taux_var(r)
    pa_, va, da = _taux_var(a)
    if pr_ is None or pa_ is None or dr < N_MIN[k] or da < N_MIN[k]:
        return None
    se = math.sqrt(max(vr + va, 1e-12))
    z = (pr_ - pa_) / se
    e = 100 * (pr_ - pa_)
    if abs(z) < Z_MIN or abs(e) < ECART_MIN_K.get(k, ECART_MIN):
        return None
    return round(100 * pr_, 1), round(100 * pa_, 1), round(e, 1), round(z, 1)


def tendances(acc):
    """{clé: {'nom', 'mr', 'ma', 'ev': {k: [récent, avant, écart, z]}}} — joueurs avec au moins une évolution."""
    out = {}
    for cle, x in acc.items():
        ev = {}
        for k in ORDRE:
            e = evolution(x['recent'].get(k, []), x['avant'].get(k, []), k)
            if e:
                ev[k] = list(e)
        if ev:
            out[cle] = {'nom': x['nom'], 'mr': x['mr'], 'ma': x['ma'], 'surface': x.get('surface'), 'ev': ev}
    return out


def meilleur(k, e):
    """Une hausse est-elle un progrès ? (doubles fautes : non)."""
    return (e < 0) if k == 'df' else (e > 0)


def depuis_feuilles(R, P, en_match, circuits, principal, cle, aujourdhui):
    """Les comptes de chaque joueur depuis les feuilles de la saison (mêmes filtres que les tops)."""
    M = []
    for r in R:
        if not circuits.get(r.get('categorie')) or not principal(r) or r.get('vainqueur') not in (1, 2):
            continue
        if str((r.get('statut') or {}).get('texte') or '').lower() not in ('ended', 'finished', 'terminé'):
            continue
        m = en_match(r, r.get('jeux') or P.get(r.get('id')))
        if not m or not m.get('detail'):
            continue
        g = r['vainqueur'] - 1
        for i, cote in enumerate(('home', 'away')):
            j = r.get(cote) or {}
            c = compter(m['detail'], i == g)
            if c and j.get('nom'):
                M.append((cle(j['nom']), j['nom'], m['date'], c, m.get('surface')))
    return tendances(accumuler(M, aujourdhui))
