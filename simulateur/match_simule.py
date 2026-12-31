#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
match_simule.py — le match joué AVANT l'heure, N fois, point par point.

Le moteur exact (modele.py) donne les probabilités du score. Ici, on rejoue le
match au hasard, point par point, avec le DÉTAIL de chaque service :

    1re balle dans le court ?  (f)        -> sinon 2e balle
    1re balle : ace ? (a)  point gagné ? (w1)
    2e balle  : double faute ? (d)  point gagné si la balle est jouée ? (w2j)

Ces taux viennent du profil de chaque joueur (profils_service.py) et de son
adversaire (un bon relanceur concède moins d'aces et gagne plus de points
derrière la 1re et la 2e balle). Le NIVEAU est ancré sur la probabilité de
victoire de la version indépendante choisie (Elo, simulation ou combinaison),
avec la même forme du jour que le moteur exact : le pourcentage de
victoire de la simulation retombe sur celui du pronostic (contrôlé par test).

Chaque simulation produit une feuille de match complète, comme les
statistiques en direct : aces, doubles fautes, % de 1re balle, points gagnés
derrière la 1re et la 2e balle, balles de break obtenues / converties, jeux
de service gagnés, points gagnés, jeux, tie-breaks, score set par set.
On en tire la moyenne et la fourchette à 80 % (10e–90e centile) de chaque
statistique, les scores les plus fréquents et un « match représentatif » : une
simulation réelle du vainqueur favori, la plus proche des médianes de ses victoires.

Règles identiques à modele.py : avantage, tie-break à 7 à 6-6, set décisif à
10 points au meilleur des 5, premier serveur à pile ou face, service alterné
en comptant le tie-break comme un jeu. Bibliothèque standard seulement.
"""
import hashlib
import math
import random

import modele as M

# Index des compteurs par joueur dans une feuille simulée.
SVPT, IN1, W1, W2, ACE, DF, BPF, BPS, SG, SGW, PTS, JEUX = range(12)
ACE0 = 12   # 1199 : aces au taux d'avant les « jours à aces » (le suivi du jugement 2)
DF0 = 13    # 1202 : doubles fautes au taux d'avant les « jours à doubles fautes » (le suivi du jugement 2)
NOMS_STATS = ('points_service', 'premieres_dans', 'gagnes_1re', 'gagnes_2e', 'aces', 'doubles_fautes',
              'balles_break_subies', 'balles_break_sauvees', 'jeux_service', 'jeux_service_gagnes',
              'points_gagnes', 'jeux')


def _lg(x):
    x = min(max(x, 1e-6), 1 - 1e-6)
    return math.log(x / (1 - x))


def _sg(z):
    return 1 / (1 + math.exp(-z))


# ------------------------------------------------------------------ composantes
def composantes(serveur, relanceur, moy):
    """Taux du point quand `serveur` sert contre `relanceur`.

    serveur / relanceur / moy : dicts de profil {f, a, d, w1, w2j, ra, r1, r2j} (moy = circuit et surface).
    Le relanceur décale aces, w1 et w2j en logit par rapport à la moyenne du circuit."""
    a = _sg(_lg(serveur['a']) + _lg(relanceur['ra']) - _lg(moy['ra']))
    w1 = _sg(_lg(serveur['w1']) + _lg(relanceur['r1']) - _lg(moy['r1']))
    w2j = _sg(_lg(serveur['w2j']) + _lg(relanceur['r2j']) - _lg(moy['r2j']))
    return borner({'f': serveur['f'], 'a': a, 'w1': w1, 'd': serveur['d'], 'w2j': w2j})


def composantes_ajustees(adj, serveur, relanceur, circuit, surface):
    """Taux du point ajustés au niveau des adversaires rencontrés (ajustement.Ajuste)."""
    return borner(adj.taux(serveur, relanceur, circuit, surface))


def borner(c):
    c = dict(c)
    c['f'] = min(max(c['f'], 0.3), 0.95)
    c['d'] = min(max(c['d'], 0.0), 0.5)
    c['w1'] = min(max(c['w1'], 0.2), 0.99)
    c['w2j'] = min(max(c['w2j'], 0.1), 0.99)
    c['a'] = min(max(c['a'], 0.0), 0.95 * c['w1'])
    return c


def p_service(c):
    """P(le serveur gagne le point) à partir des composantes."""
    return c['f'] * c['w1'] + (1 - c['f']) * (1 - c['d']) * c['w2j']


def ajuster(c, p_cible):
    """Même profil, niveau déplacé : w1 et w2j décalés du même δ (logit) pour que p_service = p_cible.
    Les aces suivent w1 dans la même proportion (un joueur qui domine fait aussi plus d'aces)."""
    l1, l2 = _lg(c['w1']), _lg(c['w2j'])
    f, d = c['f'], c['d']
    lo, hi = -8.0, 8.0
    for _ in range(40):
        m = (lo + hi) / 2
        if f * _sg(l1 + m) + (1 - f) * (1 - d) * _sg(l2 + m) < p_cible:
            lo = m
        else:
            hi = m
    m = (lo + hi) / 2
    w1 = _sg(l1 + m)
    out = dict(c, w1=w1, w2j=_sg(l2 + m), a=min(c['a'] * w1 / c['w1'], 0.95 * w1))
    return out


def tenue(p, p_bp=None):
    """P(le serveur gagne son jeu) quand il gagne chaque point avec p, et p_bp sur BALLE DE BREAK
    (le relanceur est à un point du jeu). p_bp = p redonne modele.p_jeu (22/10/2026)."""
    q = p if p_bp is None else p_bp
    if q == p:
        return M.p_jeu(p)
    memo = {}
    # égalité : D = p² + p(1−p)·D + (1−p)·q·D  (avantage serveur puis point, ou balle de break sauvée)
    den = 1 - p * (1 - p) - (1 - p) * q
    deuce = p * p / den if den > 0 else 0.5

    def v(a, b):
        if a >= 4 and a - b >= 2:
            return 1.0
        if b >= 4 and b - a >= 2:
            return 0.0
        if a >= 3 and b >= 3 and a == b:
            return deuce
        if (a, b) in memo:
            return memo[(a, b)]
        x = q if (b >= 3 and b > a) else p
        memo[(a, b)] = r = x * v(a + 1, b) + (1 - x) * v(a, b + 1)
        return r
    return v(0, 0)


_SET_CACHE = {}


def set_issues_bp(pA, pB, qA, qB, a_sert_premier, cible_tb=7):
    """modele.set_issues avec une probabilité propre aux balles de break (qA, qB)."""
    cle = (pA, pB, qA, qB, a_sert_premier, cible_tb)
    if cle in _SET_CACHE:
        return _SET_CACHE[cle]
    hA, hB = tenue(pA, qA), tenue(pB, qB)
    etats, fin = {(0, 0): 1.0}, {}
    while etats:
        nouv = {}
        for (a, b), pr in etats.items():
            sert_a = ((a + b) % 2 == 0) == a_sert_premier
            if a == 6 and b == 6:
                t = M.p_tiebreak(pA, pB, sert_a, cible_tb)
                fin[(7, 6)] = fin.get((7, 6), 0.0) + pr * t
                fin[(6, 7)] = fin.get((6, 7), 0.0) + pr * (1 - t)
                continue
            w = hA if sert_a else 1 - hB
            for na, nb, x in ((a + 1, b, w), (a, b + 1, 1 - w)):
                if (na >= 6 and na - nb >= 2) or (nb >= 6 and nb - na >= 2):
                    fin[(na, nb)] = fin.get((na, nb), 0.0) + pr * x
                else:
                    nouv[(na, nb)] = nouv.get((na, nb), 0.0) + pr * x
        etats = nouv
    if len(_SET_CACHE) > 20000:
        _SET_CACHE.clear()
    _SET_CACHE[cle] = out = tuple((a, b, pr) for (a, b), pr in sorted(fin.items()))
    return out


def victoire(pA, pB, sets_gagnants=2, tb_final=None, dA=0.0, dB=0.0):
    """P(A gagne le match) seule — même calcul que modele.match()['victoire'], sans suivre les jeux
    (états : sets et serveur), donc bien plus rapide pour l'ancrage.
    dA, dB (22/10/2026) : décalage, en logit, du point de service sur balle de break."""
    if tb_final is None:
        tb_final = 10 if sets_gagnants == 3 else 7
    bp = bool(dA or dB)
    qA, qB = (_sg(_lg(pA) + dA), _sg(_lg(pB) + dB)) if bp else (pA, pB)
    tot = 0.0
    for a_premier in (True, False):
        etats = {(0, 0, a_premier): 0.5}
        while etats:
            nouv = {}
            for (sa, sb, srv), pr in etats.items():
                decisif = sa == sets_gagnants - 1 and sb == sets_gagnants - 1
                issues = (set_issues_bp(pA, pB, qA, qB, srv, tb_final if decisif else 7) if bp
                          else M.set_issues(pA, pB, srv, tb_final if decisif else 7))
                for a, b, x in issues:
                    na, nb = sa + (a > b), sb + (b > a)
                    m = pr * x
                    if na == sets_gagnants:
                        tot += m
                    elif nb < sets_gagnants:
                        k = (na, nb, srv if (a + b) % 2 == 0 else not srv)
                        nouv[k] = nouv.get(k, 0.0) + m
            etats = nouv
    return tot


def ancrer_rapide(pA, pB, p_cible, sets_gagnants=2, sigma=0.0, iterations=30, dA=0.0, dB=0.0):
    """Comme modele.ancrer_forme (même mélange de forme, mêmes 13 nœuds), avec victoire() rapide."""
    la, lb = _lg(pA), _lg(pB)
    noeuds = [(0.0, 1.0)] if sigma <= 0 else [(sigma * z, w) for z, w in zip(M._Z, M._W)]
    lo, hi = -6.0, 6.0
    for _ in range(iterations):
        d = (lo + hi) / 2
        v = sum(w * victoire(_sg(la + d + dz), _sg(lb - d - dz), sets_gagnants, None, dA, dB) for dz, w in noeuds)
        if v < p_cible:
            lo = d
        else:
            hi = d
    d = (lo + hi) / 2
    return _sg(la + d), _sg(lb - d)


def victoire_pure(cA, cB, sets_gagnants=2, sigma=0.0):
    """P(A gagne) de la simulation pure (limite exacte de n → ∞ simulations, même forme du jour)."""
    la, lb = _lg(p_service(cA)), _lg(p_service(cB))
    noeuds = [(0.0, 1.0)] if sigma <= 0 else [(sigma * z, w) for z, w in zip(M._Z, M._W)]
    dA, dB = cA.get('bp', 0.0), cB.get('bp', 0.0)
    return sum(w * victoire(_sg(la + dz), _sg(lb - dz), sets_gagnants, None, dA, dB) for dz, w in noeuds)


def noeuds_de_forme(cA, cB, p_victoire, sets_gagnants, sigma):
    """[(poids, composantes A, composantes B)] : niveau ancré sur p_victoire APRÈS la forme du jour
    (mêmes 13 nœuds que modele.match_forme). Le hasard de la simulation tire un nœud par match.

    p_victoire=None (22/10/2026) : SIMULATION PURE — aucun ancrage ; le match se joue avec les
    seuls taux des deux joueurs (service de l'un contre retour de l'autre) et c'est la
    simulation qui dit qui gagne."""
    pA0, pB0 = p_service(cA), p_service(cB)
    if p_victoire is None:
        a, b = pA0, pB0
    else:
        # 40 dichotomies gardent le résidu nettement sous la tolérance 1e-8 du
        # contrôle de la distribution exacte ; 30 laissaient certains matchs à 1,1e-8.
        a, b = ancrer_rapide(pA0, pB0, min(max(p_victoire, 0.005), 0.995), sets_gagnants, sigma,
                             iterations=40, dA=cA.get('bp', 0.0), dB=cB.get('bp', 0.0))
    if sigma <= 0:
        return [(1.0, ajuster(cA, a), ajuster(cB, b))]
    out = []
    for z, w in zip(M._Z, M._W):
        dz = sigma * z
        out.append((w, ajuster(cA, _sg(_lg(a) + dz)), ajuster(cB, _sg(_lg(b) - dz))))
    return out


# ------------------------------------------------------------------ un match
def un_match(cA, cB, sets_gagnants, tb_final, rnd, a_sert, tracer=False):
    """Joue un match. Avec tracer=True, ajoute la liste ordonnée des gagnants de chaque point."""
    C = (cA, cB)
    P = [(c['f'], c['a'], c['w1'], c['d'], c['w2j']) for c in C]
    # balles de break (22/10/2026) : points gagnés derrière la 1re et la 2e décalés de c['bp'] (logit)
    Pb = [(c['f'], min(c['a'], 0.95 * _sg(_lg(c['w1']) + c['bp'])), _sg(_lg(c['w1']) + c['bp']), c['d'],
           _sg(_lg(c['w2j']) + c['bp'])) if c.get('bp') else None for c in C]
    st = [[0] * 14, [0] * 14]                 # 1199 / 1202 : aces et doubles fautes aux taux d'avant les « jours à … »
    D0 = [c.get('d0', c['d']) for c in C]
    A0 = [min(c.get('a0', c['a']), c['w1']) for c in C]
    A0b = [min(A0[i], Pb[i][2]) if Pb[i] else None for i in (0, 1)]
    r = rnd.random
    sets, ss, breaks, ntb = [], [0, 0], [], 0
    trace = [] if tracer else None
    srv = 0 if a_sert else 1

    def point(s, bp=False):
        f, a, w1, d, w2j = Pb[s] if (bp and Pb[s]) else P[s]
        x = st[s]
        x[SVPT] += 1
        gagne = False
        if r() < f:
            x[IN1] += 1
            y = r()
            if y < ((A0b[s] if (bp and Pb[s]) else A0[s])):
                x[ACE0] += 1
            if y < a:
                x[ACE] += 1
                x[W1] += 1
                gagne = True
            elif y < w1:
                x[W1] += 1
                gagne = True
        else:
            y = r()
            if y < D0[s]:
                x[DF0] += 1
            if y < d:
                x[DF] += 1
            elif r() < w2j:
                x[W2] += 1
                gagne = True
        if tracer:
            trace.append(s if gagne else 1 - s)
        return gagne

    while ss[0] < sets_gagnants and ss[1] < sets_gagnants:
        g = [0, 0]
        decisif = ss[0] == sets_gagnants - 1 and ss[1] == sets_gagnants - 1
        while True:
            if g[0] == 6 and g[1] == 6:
                cible = tb_final if decisif else 7
                t = [0, 0]
                k = 0
                while True:
                    s = srv if ((k + 1) // 2) % 2 == 0 else 1 - srv
                    gagne = point(s)
                    v = s if gagne else 1 - s
                    t[v] += 1
                    st[v][PTS] += 1
                    k += 1
                    if t[v] >= cible and t[v] - t[1 - v] >= 2:
                        break
                g[v] += 1
                st[v][JEUX] += 1
                ntb += 1
                srv = 1 - srv
                break
            s, o = srv, 1 - srv
            ps = [0, 0]                       # points du serveur, du relanceur
            st[s][SG] += 1
            while True:
                bp = ps[1] >= 3 and ps[1] > ps[0]
                if bp:
                    st[s][BPF] += 1
                if point(s, bp):
                    ps[0] += 1
                    st[s][PTS] += 1
                    if bp:
                        st[s][BPS] += 1
                else:
                    ps[1] += 1
                    st[o][PTS] += 1
                if ps[0] >= 4 and ps[0] - ps[1] >= 2:
                    v = s
                    break
                if ps[1] >= 4 and ps[1] - ps[0] >= 2:
                    v = o
                    break
            if v == s:
                st[s][SGW] += 1
            else:
                breaks.append((len(sets), g[0], g[1], o))
            g[v] += 1
            st[v][JEUX] += 1
            srv = 1 - srv
            if (g[0] >= 6 or g[1] >= 6) and abs(g[0] - g[1]) >= 2:
                break
        sets.append((g[0], g[1]))
        ss[0 if g[0] > g[1] else 1] += 1
    out = ((0 if ss[0] > ss[1] else 1), sets, st, breaks, ntb)
    return out + (trace,) if tracer else out


# ------------------------------------------------------------------ N matchs
def graine(texte):
    return int(hashlib.sha256(str(texte).encode('utf-8')).hexdigest()[:12], 16)


# 03/12/2026 (paquet 646, Lucas : « fais le 3 pour les stats ») — « Demande à l'algo » : plus de n aces, doubles fautes,
# breaks (par joueur et dans le match), COMPTÉS dans les simulations, comme les jeux. survie(v)[n] = part des
# simulations où la statistique dépasse n (n = 0, 1, …), coupée quand elle passe sous 0,05 %.
CLES_PLUS_DE = ('aces', 'doubles_fautes', 'breaks')


def survie(v, p_min=0.0005):
    v = [int(round(x)) for x in v if x is not None]
    if not v:
        return None
    N, c = len(v), {}
    for x in v:
        c[x] = c.get(x, 0) + 1
    out, reste = [], N
    for n in range(0, max(v) + 1):
        reste -= c.get(n, 0)
        p = reste / N
        if p < p_min:
            break
        out.append(round(p, 4))
    return out


def plus_de(brut):
    """{statistique: [joueur A, joueur B, match]} des survies, sur les simulations brutes (sc, fa, fb, br, sets)."""
    out = {}
    for k in CLES_PLUS_DE:
        a = [x[1].get(k) for x in brut]
        b = [x[2].get(k) for x in brut]
        t = [x + y for x, y in zip(a, b) if x is not None and y is not None]
        out[k] = [survie(a), survie(b), survie(t)]
    return out


def _quantile(v, q):
    v = sorted(v)
    if not v:
        return None
    i = q * (len(v) - 1)
    lo = int(math.floor(i))
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def feuille_derivee(st_j, st_adv):
    """Statistiques lisibles d'un joueur (comme une feuille de match en direct)."""
    sv, in1 = st_j[SVPT], st_j[IN1]
    deux = sv - in1
    return {'aces': st_j[ACE], 'doubles_fautes': st_j[DF],
            'premiere_pct': 100 * in1 / sv if sv else None,
            'gagnes_1re_pct': 100 * st_j[W1] / in1 if in1 else None,
            'gagnes_2e_pct': 100 * st_j[W2] / deux if deux else None,
            'balles_break_obtenues': st_adv[BPF], 'breaks': st_adv[BPF] - st_adv[BPS],
            'balles_break_sauvees': st_j[BPS], 'balles_break_subies': st_j[BPF],
            'jeux_service_gagnes_pct': 100 * st_j[SGW] / st_j[SG] if st_j[SG] else None,
            # 26/11/2026 (paquet 455) : % de points gagnés au service, pour le duel service / retour du site
            'points_service_pct': 100 * (st_j[W1] + st_j[W2]) / sv if sv else None,
            'points_gagnes': st_j[PTS], 'jeux': st_j[JEUX]}


# 30/10/2026 — FOURCHETTE DU % DE 1RES BALLES TROP ÉTROITE : elle ne contenait que 70,3 % des cas sur 2 000 matchs
# passés (rapport_match_simule.json, 14,8 % en dessous, 14,8 % au-dessus ; visée : 80 %) et 65,5 % sur nos 58 premiers
# cas en direct. Cause mesurée (rapport_forme_du_jour.json) : la 1re balle d'un joueur varie d'un match à l'autre
# (σ ≈ 0,29 en logit) alors que la simulation la tient fixe dans un match. Correction de l'affichage seulement : la
# fourchette 10e–90e centile est élargie autour de son milieu ; facteur = 1,2816 / z(0,703) ≈ 1,23 (loi normale :
# une fourchette qui couvre 70,3 % au lieu de 80 % est 1,23 fois trop courte). Moyenne, probabilités et autres
# statistiques inchangées. Vérifiée au prochain test du lundi et en direct (apres_match, fiabilité des statistiques).
ELARGISSEMENT_FOURCHETTE = {'premiere_pct': 1.23}


def elargir(cle, r):
    k = ELARGISSEMENT_FOURCHETTE.get(cle)
    if not k or not r or r.get('p10') is None or r.get('p90') is None:
        return r
    m, d = (r['p10'] + r['p90']) / 2, k * (r['p90'] - r['p10']) / 2
    lo, hi = m - d, m + d
    if cle.endswith('_pct'):
        lo, hi = max(0.0, lo), min(100.0, hi)
    return dict(r, p10=round(lo, 1), p90=round(hi, 1))


CLES_FEUILLE = ('aces', 'doubles_fautes', 'premiere_pct', 'gagnes_1re_pct', 'gagnes_2e_pct',
                'balles_break_obtenues', 'breaks', 'jeux_service_gagnes_pct', 'points_gagnes', 'jeux',
                'points_service_pct')


CONTEXTE_COLS = ('sim_gazon', 'sim_terre', 'sim_wta', 'sim_5sets', 'elo_gazon', 'elo_terre', 'elo_wta', 'elo_5sets')


def contexte_match(surface, circuit, bo):
    """Indicateurs du contexte (22/10/2026) : gazon, terre, WTA, 5 sets."""
    return {'gazon': 1.0 if surface == 'Grass' else 0.0, 'terre': 1.0 if surface == 'Clay' else 0.0,
            'wta': 1.0 if circuit == 'WTA' else 0.0, '5sets': 1.0 if bo == 5 else 0.0}


def variables_contexte(ctx, z_elo, z_sim):
    return [z_sim * ctx['gazon'], z_sim * ctx['terre'], z_sim * ctx['wta'], z_sim * ctx['5sets'],
            z_elo * ctx['gazon'], z_elo * ctx['terre'], z_elo * ctx['wta'], z_elo * ctx['5sets']]


def melange_contexte(poids, ctx, p_elo, p_sim):
    """Mélange simulation + Elo dont les poids changent selon le contexte (poids['contexte'] = 8 corrections)."""
    ze = _lg(min(max(p_elo, 1e-6), 1 - 1e-6))
    zs = _lg(min(max(p_sim, 1e-6), 1 - 1e-6))
    z = poids['elo'] * ze + poids['simulation'] * zs
    c = poids.get('contexte')
    if c and ctx:
        z += sum(c.get(k, 0.0) * v for k, v in zip(CONTEXTE_COLS, variables_contexte(ctx, ze, zs)))
    return _sg(max(min(z, 30), -30))


# 22/10/2026 — EXCÈS DE CONFIANCE. Favori annoncé 80–90 % → gagne 79,9 % (2025 →). Correction de la
# probabilité finale, symétrique (même traitement pour le favori et l'outsider), en logit :
#   |z'| = |z| + Σ c_i · max(0, |z| − n_i), nœuds n_i = logit de 50, 60, 70, 80, 90 %.
# Une pente par tranche : on peut calmer les 80–90 % sans toucher aux 55 %. c appris sur 2024, jugé
# sur 2025 → (backtest_match_simule.calibration_combinaison).
CALIBRATION_NOEUDS = (0.0, 0.405465, 0.847298, 1.386294, 2.197225)


def variables_calibration(z):
    a = abs(z)
    s = 1.0 if z >= 0 else -1.0
    return [s * max(0.0, a - n) for n in CALIBRATION_NOEUDS]


def calibrer(p, c):
    """Probabilité corrigée (c = 5 pentes) ; c vide : inchangée. Toujours croissante : pente plancher 0,1."""
    if not c:
        return p
    z = _lg(min(max(p, 1e-6), 1 - 1e-6))
    a, out, debut, pente = abs(z), 0.0, 0.0, 1.0
    bornes = list(CALIBRATION_NOEUDS[1:]) + [float('inf')]
    for ci, fin_ in zip(c, bornes):                    # pente de chaque tranche = 1 + Σ c jusque-là
        pente += ci
        if a <= debut:
            break
        out += max(pente, 0.1) * (min(a, fin_) - debut)
        debut = fin_
    return _sg(max(min(out if z >= 0 else -out, 30), -30))


def amplifier(c, moyen, k):
    """22/10/2026 — la simulation est trop timide (favori annoncé 64 % → gagne 69 %) : l'écart de chaque
    taux du point à la moyenne du circuit (en logit) est multiplié par k. k = 1 : inchangé. Réglage choisi
    sur 2024, jugé sur 2025 → (backtest_match_simule.choisir_reglage)."""
    if not k or k == 1.0:
        return c
    out = dict(c)
    for x in ('f', 'a', 'w1', 'd', 'w2j'):
        if x in c and x in moyen:
            m = _lg(min(max(moyen[x], 1e-4), 1 - 1e-4))
            out[x] = _sg(m + k * (_lg(min(max(c[x], 1e-4), 1 - 1e-4)) - m))
    return borner(out)


def amplifier_composantes(c, moyen, ks):
    """12/11/2026 (paquet 240, etude_profils_amplification.py) — comme amplifier, mais un k PAR COMPOSANTE :
    ks = {'f': 0.92, 'w2j': 1.11, …} ; une composante absente de ks n'est pas touchée."""
    if not ks:
        return c
    out = dict(c)
    for x, k in ks.items():
        if x in c and x in moyen and k and k != 1.0:
            m = _lg(min(max(moyen[x], 1e-4), 1 - 1e-4))
            out[x] = _sg(m + float(k) * (_lg(min(max(c[x], 1e-4), 1 - 1e-4)) - m))
    return borner(out)


def melange(poids, p_elo, p_sim):
    """Combinaison simulation + Elo (backtest_match_simule.combinaison) : σ(a·logit p_elo + b·logit p_sim)."""
    z = poids['elo'] * _lg(min(max(p_elo, 1e-6), 1 - 1e-6)) + poids['simulation'] * _lg(min(max(p_sim, 1e-6), 1 - 1e-6))
    return _sg(max(min(z, 30), -30))


def appliquer_facteurs(c, d_service=0.0, d_aces=0.0, d_bp=0.0):
    """Facteurs du jour (facteurs.py) : décalages en logit des points gagnés au service (1re et 2e),
    des aces, et du point de service sur balle de break."""
    if not (d_service or d_aces or d_bp):
        return c
    out = dict(c, w1=_sg(_lg(c['w1']) + d_service), w2j=_sg(_lg(c['w2j']) + d_service), a=_sg(_lg(c['a']) + d_aces))
    out = borner(out)
    if d_bp:
        out['bp'] = c.get('bp', 0.0) + d_bp
    return out


def reglages_du_circuit(reglages, circuit):
    """22/11/2026 (paquet 336) : réglages communs + ceux propres au circuit (« par_circuit » : {'CH': {...}}), qui
    priment. Sans réglage propre, les réglages communs tels quels."""
    if not reglages:
        return reglages
    propres = (reglages.get('par_circuit') or {}).get(circuit)
    base = {k: v for k, v in reglages.items() if k != 'par_circuit'}
    if not propres:
        return base or None
    return dict(base, **propres)


def ajuster_df(c, fd):
    """1202 : taux de double faute × fd (borné à 0,6), 2e balle gagnée compensée pour garder (1 − d) · w2j ; d0 = taux d'avant."""
    d = c['d']
    d2 = min(max(d * fd, 0.0), 0.6)
    w2 = min(1.0, (1 - d) * c['w2j'] / (1 - d2))
    d2 = 1 - (1 - d) * c['w2j'] / w2 if w2 >= 1.0 else d2       # w2j plafonné à 1 : d ajusté pour garder le produit
    return dict(c, d=d2, w2j=w2, d0=d)


def appliquer_reglages(c, reglages):
    """Applique les réglages avant l'ancrage de la probabilité de victoire.

    ``jeux_delta`` est commun aux deux joueurs : il raccourcit ou allonge les
    échanges sans désigner un vainqueur. Le réancrage ultérieur neutralise son
    éventuel effet résiduel sur la probabilité de victoire.
    """
    if not reglages:
        return c
    out = dict(c)
    if reglages.get('ace_facteur'):
        out['a'] = out['a'] * reglages['ace_facteur']
    delta = float(reglages.get('jeux_delta') or 0.0)
    if delta:
        out = ajuster(borner(out), max(.15, min(.85, p_service(borner(out)) + delta)))
    return borner(out)


# 04/11/2026 (Lucas) — la vidéo montre le TYPE de match prévu : 3 sets si la probabilité de 3 sets de CE match dépasse
# la moyenne du circuit, tie-break si la probabilité d'au moins un tie-break dépasse la moyenne du circuit.
# 26/11/2026 (paquet 489) : seuils = ces moyennes, SANS marge (Lucas : « plus de chance que la moyenne → 3e set »).
# Moyennes réelles, matchs au meilleur des 3 sets depuis 2021 (etude_forme_video.py : ATP 13 853, WTA 15 387,
# Challenger 49 410 matchs) : (part des matchs en 3 sets, part des matchs avec au moins un tie-break).
MOYENNES_FORME = {'ATP': (0.366, 0.384), 'WTA': (0.344, 0.235), 'CH': (0.357, 0.317)}

# 27/11/2026 (paquet 490, Lucas : « si c'est plus probable que la moyenne d'avoir un 3e set, il y en a un dans la vidéo.
# Avec une marge ») — SEUILS DE LA VIDÉO = MOYENNE DE NOS PROPRES MATCHS SIMULÉS DU CIRCUIT + 3 POINTS. La moyenne de
# référence est celle de nos simulations (1 449 matchs publiés puis terminés, 08/2026 → 26/11/2026), et non la moyenne
# réelle du circuit : notre simulation donne en moyenne moins de 3 sets que la réalité en Challenger (31,6 % contre 34 %)
# et plus en ATP/WTA (38,7 % contre 35 % ; 37,2 % contre 34 %), si bien qu'avec la moyenne réelle presque aucune vidéo
# Challenger n'allait en 3 sets avec une marge, et presque toutes les vidéos ATP/WTA y allaient. Effet mesuré avec
# + 3 points : vidéos en 3 sets Challenger 40 % (réel 34 %), ATP 33 % (35 %), WTA 25 % (34 %) ; tie-break Challenger
# 35 % (30 %), ATP 40 % (48 %), WTA 21 % (25 %) ; et les matchs montrés en 3 sets finissent plus souvent en 3 sets
# que les autres (Challenger 39 % contre 30 %).
MOYENNES_SIMULEES = {'ATP': (0.387, 0.438), 'WTA': (0.372, 0.258), 'CH': (0.316, 0.301)}
MARGE_FORME = 0.03


def seuils_video(circuit):
    """(seuil 3 sets, seuil tie-break) de la vidéo : moyenne de nos matchs simulés du circuit + MARGE_FORME."""
    m = MOYENNES_SIMULEES.get(circuit)
    return (m[0] + MARGE_FORME, m[1] + MARGE_FORME) if m else None
# [Remplacé le 26/11/2026, paquet 489 : plus de marge, la moyenne seule.] Pas « juste au-dessus » (Lucas, 04/11/2026) : une marge au-dessus de la moyenne, calculée par le pronostic du jour
# (seuils_forme) pour que la part de vidéos en 3 sets / avec tie-break égale la part RÉELLE du circuit ; jamais sous la
# moyenne. Au 04/11 : 3 sets ATP 41,5 % (+5), WTA 39,9 % (+5,5), Challenger 35,7 % ; tie-break ATP 48,1 % (+10), WTA
# 27,9 % (+4,4), Challenger 31,7 %.


def simuler(cA, cB, p_victoire, sets_gagnants=2, n=20000, sigma=0.15, cle='', tb_final=None, garder=False,
            reglages=None, circuit=None, seuils_forme=None):
    """Le match joué n fois. cA, cB : composantes « au niveau du profil » (avant ancrage).

    reglages (facultatif, 22/10/2026) : {'ace_facteur': x, 'tau_f': t} — aces recalés et
    % de 1re balle qui varie d'un match à l'autre (écart en logit tiré par joueur et par
    simulation, comme une forme du jour propre à la 1re balle). ``jeux_delta``
    déplace les deux services avant réancrage pour challenger le total de jeux.

    Renvoie un résumé : victoire, sets, scores complets, jeux, tie-breaks, feuille de stats
    (moyenne et fourchette 80 %) pour chaque joueur, match type. garder=True : renvoie aussi
    les feuilles brutes (pour les tests et le backtest)."""
    if tb_final is None:
        tb_final = 10 if sets_gagnants == 3 else 7
    cA, cB = appliquer_reglages(cA, reglages), appliquer_reglages(cB, reglages)
    # 1228 (31/12/2026, décision de Lucas, audit 1224) : aces et doubles fautes recalés par circuit et surface ; même
    # mécanique que 1199 / 1202 (un ace reste un point gagné, la 2e balle compense la double faute) : le match ne bouge pas
    r28 = (reglages or {}).get('recal_1228') or {}
    if r28.get('aces'):
        cA = dict(cA, a=min(cA['a'] * r28['aces'], 0.98 * cA['w1']))
        cB = dict(cB, a=min(cB['a'] * r28['aces'], 0.98 * cB['w1']))
    if r28.get('df'):
        cA, cB = ajuster_df(cA, r28['df']), ajuster_df(cB, r28['df'])
    tau_f = float((reglages or {}).get('tau_f') or 0.0)
    noeuds = noeuds_de_forme(cA, cB, p_victoire, sets_gagnants, sigma)
    cum, tot = [], 0.0
    for w, _, _ in noeuds:
        tot += w
        cum.append(tot)
    rnd = random.Random(graine(cle))
    # 1199 (30/12/2026) : « jours à aces » — un facteur commun aux deux serveurs, tiré par match simulé (κ · f, f lognormal
    # de moyenne 1), sur les circuits où l'étude 1199 l'a retenu. Tiré d'un générateur À PART : les autres tirages (et
    # donc victoire, sets, jeux) restent identiques ; seul le taux d'aces sur 1re balle bouge, borné sous w1 (un ace reste
    # un point gagné sur 1re balle : rien ne change dans le score).
    aj = (reglages or {}).get('aces_jour') or None
    rnd_aces = random.Random(graine(f'{cle}|aces')) if aj else None
    aces0 = []
    # 1202 (30/12/2026) : « jours à doubles fautes » — même principe ; le taux de double faute est multiplié par κ · f et la
    # 2e balle gagnée est compensée ((1 − d) · w2j inchangé) : le % de points gagnés au service, donc le match, ne bouge pas
    dj = (reglages or {}).get('df_jour') or None
    rnd_df = random.Random(graine(f'{cle}|df')) if dj else None
    df0 = []
    vA, sets_c, scores_c, tbs, jeux = 0, {}, {}, 0, []
    set1A, remA, remB = 0, 0, 0
    F = [{k: [] for k in CLES_FEUILLE}, {k: [] for k in CLES_FEUILLE}]
    brut, traces = [], []
    for _ in range(n):
        x = rnd.random() * tot
        j = 0
        while j < len(cum) - 1 and x > cum[j]:
            j += 1
        _, ca, cb = noeuds[j]
        if tau_f > 0:
            ca = dict(ca, f=min(max(_sg(_lg(ca['f']) + rnd.gauss(0, tau_f)), 0.3), 0.95))
            cb = dict(cb, f=min(max(_sg(_lg(cb['f']) + rnd.gauss(0, tau_f)), 0.3), 0.95))
        if aj:
            sg_ = float(aj.get('sigma') or 0.0)
            fac = float(aj.get('kappa') or 1.0) * math.exp(sg_ * rnd_aces.gauss(0.0, 1.0) - sg_ * sg_ / 2)
            ca = dict(ca, a=min(ca['a'] * fac, 0.98 * ca['w1']), a0=ca['a'])
            cb = dict(cb, a=min(cb['a'] * fac, 0.98 * cb['w1']), a0=cb['a'])
        if dj:
            sd_ = float(dj.get('sigma') or 0.0)
            fd = float(dj.get('kappa') or 1.0) * math.exp(sd_ * rnd_df.gauss(0.0, 1.0) - sd_ * sd_ / 2)
            ca, cb = ajuster_df(ca, fd), ajuster_df(cb, fd)
        a_sert = rnd.random() < 0.5
        g, sets, st, br, ntb, trace = un_match(ca, cb, sets_gagnants, tb_final, rnd, a_sert, tracer=True)
        traces.append((0 if a_sert else 1, bytes(trace)))
        vA += g == 0
        a1 = sets[0][0] > sets[0][1]
        set1A += a1
        remA += g == 0 and not a1
        remB += g == 1 and a1
        ks = f"{sum(a > b for a, b in sets)}-{sum(b > a for a, b in sets)}"
        sets_c[ks] = sets_c.get(ks, 0) + 1
        sc = ' '.join(f"{a}-{b}" for a, b in sets)
        scores_c[sc] = scores_c.get(sc, 0) + 1
        tbs += ntb > 0
        jeux.append(sum(a + b for a, b in sets))
        fa, fb = feuille_derivee(st[0], st[1]), feuille_derivee(st[1], st[0])
        for k in CLES_FEUILLE:
            if fa[k] is not None:
                F[0][k].append(fa[k])
            if fb[k] is not None:
                F[1][k].append(fb[k])
        brut.append((sc, fa, fb, br, sets))
        if aj:
            aces0.append(st[0][ACE0] + st[1][ACE0])
        if dj:
            df0.append(st[0][DF0] + st[1][DF0])
    resume = lambda v: {'moy': round(sum(v) / len(v), 2), 'p10': round(_quantile(v, 0.1), 1),
                        'p90': round(_quantile(v, 0.9), 1)} if v else None
    top = sorted(scores_c.items(), key=lambda kv: -kv[1])
    out = {'n': n, 'victoire_A': round(vA / n, 4), 'set1_A': round(set1A / n, 4),
           'remontee': [round(remA / n, 4), round(remB / n, 4)],
           'sets': {k: round(v / n, 4) for k, v in sorted(sets_c.items(), key=lambda kv: (-int(kv[0][0]), kv[0]))},
           'scores': [[s, round(c / n, 4)] for s, c in top[:5]],
           'jeux': resume(jeux), 'tiebreak': round(tbs / n, 3),
           'feuille': [{k: elargir(k, resume(F[i][k])) for k in CLES_FEUILLE} for i in (0, 1)],
           'plus_de': plus_de(brut),                                       # 646
           **({'plus_de_sans_aces_jour': survie(aces0)} if aj else {}),     # 1199 : le tenant, pour le jugement 2
           **({'plus_de_sans_df_jour': survie(df0)} if dj else {}),         # 1202 : idem pour les doubles fautes
           'match_type': match_type(brut, traces,
                                    0 if (vA / n if p_victoire is None else p_victoire) >= .5 else 1,
                                    (seuils_forme or seuils_video(circuit)) if sets_gagnants == 2 else None)}
    if garder:
        out['_brut'] = brut
    return out


def a_un_tiebreak(sets):
    """Un set gagné 7-6 (ou 6-7) : il s'est joué au tie-break."""
    return any(max(a, b) == 7 and min(a, b) == 6 for a, b in sets)


def match_type(brut, traces=None, vainqueur=0, moyennes=None):
    """Match médoid RÉELLEMENT TIRÉ parmi les victoires du favori de la simulation.

    Le score exact modal fragmente les matchs en trois sets et uniformise les vidéos autour de
    quelques scores en deux sets. Ici, le choix porte sur le profil complet : sets, jeux et statistiques
    service–retour. Les médianes et écarts interquartiles sont calculés dans le sous-ensemble retenu ;
    chaque écart est normalisé pour qu'une statistique en pourcentage n'écrase pas les compteurs.
    Le premier index gagne les égalités : le résultat est déterministe à données identiques."""
    candidats = []
    for i, ligne in enumerate(brut):
        sc, fa, fb, br, sets = ligne
        w = 0 if sum(a > b for a, b in sets) > sum(a < b for a, b in sets) else 1
        if w == vainqueur:
            candidats.append((i, ligne))
    if not candidats:
        return None
    # 26–27/11/2026 (paquets 489–490, Lucas : « s'il y a plus de chance que la moyenne d'avoir un 3e set, il en faut un,
    # avec une marge » ; paquet 488 : « fidèle aux scénarios envisagés ») — DEUX ÉTAPES :
    #   1. la FORME vient des % du match : 3 sets si sa probabilité de 3 sets dépasse le seuil (seuils_video : moyenne
    #      de nos matchs simulés du circuit + 3 points), un tie-break si sa probabilité d'au moins un tie-break dépasse
    #      le sien ;
    #   2. dans ce nombre de sets, le SCÉNARIO le plus probable du favori, comme sur la fiche (scenarios_match.issue) :
    #      en 2 sets « sans trembler » ou « accrochés », en 3 sets « après avoir gagné le 1er » ou « remontée » ;
    #   puis le match aux jeux et statistiques médians. Sans seuils (format en 3 sets gagnants) : le scénario le plus
    #   probable du favori, tous nombres de sets confondus (règle du paquet 488).
    import scenarios_match as SM
    par = {}
    for c in candidats:
        g, rem = SM.issue([tuple(x) for x in c[1][4]], vainqueur)
        par.setdefault('remontee' if rem else g, []).append(c)
    groupes_3 = ('long', 'remontee')
    if moyennes:
        p3 = sum(1 for ligne in brut if len(ligne[4]) == 3) / len(brut)
        ptb = sum(1 for ligne in brut if a_un_tiebreak(ligne[4])) / len(brut)
        n_sets = 3 if p3 > moyennes[0] else 2
        tb = ptb > moyennes[1]
        regle = {'p_3_sets': round(p3, 4), 'p_tie_break': round(ptb, 4), 'seuil_3_sets': round(moyennes[0], 4),
                 'seuil_tie_break': round(moyennes[1], 4),
                 'regle': '3 sets / tie-break si le % du match dépasse la moyenne de nos matchs du circuit + 3 points, '
                          'puis le scénario le plus probable du favori'}
        permis = [k for k in par if (k in groupes_3) == (n_sets == 3)] or list(par)
    else:
        tot = {'net': len(par.get('net', [])), 'accroche': len(par.get('accroche', [])),
               'long': len(par.get('long', [])) + len(par.get('remontee', []))}
        pub = max(tot, key=lambda k: (tot[k], k == 'accroche'))
        n_sets = 3 if pub == 'long' else 2
        permis = [k for k in par if (k in groupes_3) == (n_sets == 3)] or list(par)
        tb = None
        regle = {'regle': 'scénario le plus probable du favori'}
    scen = max(permis, key=lambda k: (len(par[k]), k == 'accroche'))
    choisis = par[scen]
    avec_tb = sum(1 for c in choisis if a_un_tiebreak(c[1][4]))
    if tb is None:
        tb = 2 * avec_tb > len(choisis)
    part_forme = round(100.0 * sum(len(par[k]) for k in permis) / len(brut), 1)
    candidats = [c for c in choisis if a_un_tiebreak(c[1][4]) == tb] or choisis
    forme = dict(regle, sets=n_sets, tie_break=tb, scenario=scen,
                 part_sets_pct=round(100.0 * sum(1 for ligne in brut if len(ligne[4]) == n_sets) / len(brut), 1),
                 part_tie_break_pct=round(100.0 * avec_tb / len(choisis), 1) if choisis else 0.0,
                 part_forme_pct=part_forme, part_scenario_pct=round(100.0 * len(candidats) / len(brut), 1))
    groupe = [ligne for _, ligne in candidats]
    F = []
    for j in (0, 1):
        valeurs = [(ligne[1], ligne[2])[j] for ligne in groupe]
        F.append({k: [f[k] for f in valeurs if f[k] is not None] for k in CLES_FEUILLE})
    med = [{k: _quantile(F[i][k], 0.5) for k in CLES_FEUILLE} for i in (0, 1)]
    eiq = [{k: max((_quantile(F[i][k], 0.75) or 0) - (_quantile(F[i][k], 0.25) or 0), 1.0)
            for k in CLES_FEUILLE} for i in (0, 1)]
    total_jeux = [sum(a + b for a, b in ligne[4]) for ligne in groupe]
    nb_sets = [len(ligne[4]) for ligne in groupe]
    med_jeux, med_sets = _quantile(total_jeux, 0.5), _quantile(nb_sets, 0.5)
    eiq_jeux = max((_quantile(total_jeux, 0.75) or 0) - (_quantile(total_jeux, 0.25) or 0), 1.0)
    eiq_sets = max((_quantile(nb_sets, 0.75) or 0) - (_quantile(nb_sets, 0.25) or 0), 1.0)
    mesures = ('aces', 'doubles_fautes', 'premiere_pct', 'gagnes_1re_pct', 'gagnes_2e_pct',
               'breaks', 'points_gagnes', 'jeux', 'jeux_service_gagnes_pct')
    best, bd = None, None
    distances = []
    for i, (sc, fa, fb, br, sets) in candidats:
        dist = ((len(sets) - med_sets) / eiq_sets) ** 2
        dist += ((sum(a + b for a, b in sets) - med_jeux) / eiq_jeux) ** 2
        for j, f in ((0, fa), (1, fb)):
            for k in mesures:
                if f[k] is not None and med[j][k] is not None:
                    dist += ((f[k] - med[j][k]) / eiq[j][k]) ** 2
        distances.append(dist)
        if bd is None or dist < bd:
            best, bd = (i, sc, fa, fb, br, sets), dist
    i, sc, fa, fb, br, sets = best
    arr = lambda f: {k: (round(v, 1) if isinstance(v, float) else v) for k, v in f.items()}
    controle = surveillance_representativite((fa, fb), F, med, eiq, mesures, bd, distances)
    out = {'score': sc, 'sets': [list(s) for s in sets], 'breaks': [list(b) for b in br],
           'feuille': [arr(fa), arr(fb)], 'simulation_index': i,
           'selection': 'representatif', 'vainqueur': vainqueur,
           'representativite': controle, 'forme': forme}
    if traces is not None:
        premier, trace = traces[i]
        out.update({'premier_serveur': premier, 'points': ''.join(str(x) for x in trace)})
    return out


def surveillance_representativite(feuilles, distributions, med, eiq, mesures, distance, distances):
    """Diagnostic NON BLOQUANT du scénario choisi, dans les victoires simulées du favori.

    Une statistique est signalée seulement si son écart à la médiane dépasse deux EIQ et si
    son rang appartient aux 5 % extrêmes. Les rangs utilisent le milieu des ex æquo : une
    statistique constante vaut donc 50 %, au lieu de produire une fausse alerte."""
    ecarts = [{}, {}]
    alertes = []
    for j, f in enumerate(feuilles):
        for k in mesures:
            x = f[k]
            valeurs = distributions[j][k]
            if x is None or med[j][k] is None or not valeurs:
                continue
            ecart = abs(x - med[j][k]) / eiq[j][k]
            ecarts[j][k] = round(ecart, 3)
            n = len(valeurs)
            centile = 100 * (sum(v < x for v in valeurs) + .5 * sum(v == x for v in valeurs)) / n
            if ecart > 2 and (centile <= 5 or centile >= 95):
                alertes.append({'joueur': j, 'statistique': k, 'valeur': round(x, 2),
                                'mediane': round(med[j][k], 2), 'ecart_iqr': round(ecart, 3),
                                'centile': round(centile, 1)})
    dmed = _quantile(distances, .5) or 0.0
    return {'statut': 'a_surveiller' if alertes else 'ok', 'population': len(distances),
            'distance': round(distance, 4), 'distance_mediane': round(dmed, 4),
            'ratio_distance': round(distance / dmed, 4) if dmed else 0.0,
            'ecart_max_iqr': max((max(e.values()) for e in ecarts if e), default=0.0),
            'ecarts_iqr': ecarts, 'statistiques_atypiques': alertes}
