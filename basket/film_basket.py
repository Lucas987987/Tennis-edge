#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""basket/film_basket.py — 1063 (17/12/2026, Lucas : « pour la vidéo basket, le même niveau de rendu que la nouvelle vidéo
foot »). Le MONTAGE et le FILM de « L'algo rejoue le match » (basket/video_basket.py) : 10 petits joueurs (5 contre 5),
le ballon et la caméra, image par image. La scène (basket/video_scene.html) ne fait que dessiner.

Rien ici ne touche au match type : le choix du match, la règle du match type, les scores, les marqueurs et le % de la
barre viennent de video_basket.scenario (inchangés). Ce module décide seulement QUELLES possessions on voit jouer et
COMMENT, avec une graine fixée par le match (la même vidéo à chaque lancement).

RÈGLE DU MONTAGE (écrite avant le code) :
  - Le match type compte 2 × N possessions (144 en Europe) : on ne peut pas toutes les jouer en ~33 s. La vidéo est un
    RÉSUMÉ DE TEMPS FORTS, comme à la télé : quelques extraits joués (passes, dribbles, tirs à 2 et à 3 points, lancers,
    contres, rebonds), et entre deux extraits un volet pendant lequel le tableau d'affichage avance (chrono et score
    défilent jusqu'au début de l'extrait suivant : chaque panier du match type passe au tableau, dans l'ordre).
  - Les extraits, dans l'ordre du match :
      1. L'OUVERTURE : le premier panier du match type, avec la possession adverse qui le précède (tir manqué ou perte
         de balle → rebond ou interception → contre-attaque) ;
      2. un TEMPS FORT du 2e quart-temps : le dernier panier à 3 points du quart-temps (sinon son dernier panier) ;
      3. un TEMPS FORT du 3e quart-temps, choisi de la même façon ;
      4. LA FIN DU MATCH : les trois dernières possessions, jouées d'affilée jusqu'à la sirène.
    LE GROS RUN : la plus longue série du match type (au moins 8 points de suite, la plus récente à égalité), si son
    dernier panier tombe après le 1er quart-temps et avant la fin du match, remplace le temps fort de son quart-temps
    (ou celui du 3e quart-temps s'il tombe dans le 4e) : on voit ce panier, puis son RALENTI, avec « SÉRIE 10-0 ».
    Le dernier panier de la fin du match a aussi son RALENTI (rejoué au ralenti juste après, chrono arrêté).
  - Fin de chaque quart-temps : la sirène et le bandeau (FIN DU 1er QT, MI-TEMPS, FIN DU 3e QT), le tableau montre le
    score exact du match type à ce moment ; à la sirène finale, TERMINÉ et une célébration légère du vainqueur.
  - Pendant un extrait, le chrono descend plus vite que la réalité (accéléré) mais passe exactement par l'instant de
    chaque possession jouée ; le tableau change au moment où le ballon passe dans le filet.
  - Si la vidéo dépasse 35 s, on retire d'abord le temps fort du 2e quart-temps (jamais l'ouverture ni la fin).
"""
import math
import random

IPS = 30
DT = 1.0 / IPS
PW, PL = 15.0, 28.0
RIMS = ((7.5, 1.575), (7.5, 26.425))         # l'équipe 0 attaque le panier du fond (Y = 0), l'équipe 1 celui du bas
ZR = 3.05
# durées (secondes de vidéo)
INTRO = 3.1                    # l'accroche, l'affiche, la caméra qui descend
SAUT = 0.35                    # après l'intro : le tableau rattrape le début du premier extrait
VOLET = 0.46
D_PREM, D_SUITE, D_LF = 1.95, 2.45, 1.95
QUEUE = 0.5
PAUSE_QT, PAUSE_MT = 1.15, 1.35
RALENTI_SRC, RALENTI_K = 0.74, 0.42          # le geste rejoué (temps du film) et sa vitesse
RALENTI = round(RALENTI_SRC / RALENTI_K, 3)
APRES_PANIER = 0.42                          # le ralenti commence 0,42 s après le panier
LEAD_G = 8.0                                 # secondes de jeu avant la première possession d'un extrait
FIN_MATCH, CARTE = 1.45, 5.2
DUREE_MAX = 35.0
# positions d'attaque (x, distance à la ligne de fond attaquée) : meneur, deux ailiers, intérieurs
SPOTS = [(7.5, 7.9), (1.7, 5.3), (13.3, 5.3), (1.0, 1.1), (10.0, 2.3)]
SPOTS2 = [(9.4, 7.5), (1.1, 1.6), (12.6, 6.9), (5.4, 2.4), (12.7, 3.3)]


def _lisse(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def s_proj(y):
    """L'échelle de la projection en 3/4 de la scène à la profondeur y (1 sur la ligne de fond du bas)."""
    return 1.0 / (1.0 + (1 / 0.72 - 1) * (1 - y / PL))


# ------------------------------------------------------------------------------------------------- le montage
def choix_extraits(ev, P, series):
    """Les extraits joués (règle du module) : [{'ev': [indices], 'role', 'ralenti': indice ou None, 'serie'}]."""
    n = len(ev)

    def q(i):
        return min(3, int(ev[i]['g'] // P))
    fin = list(range(max(0, n - 3), n))
    faits = [i for i, x in enumerate(ev) if x['pts'] > 0 and i < fin[0]]
    a = faits[0] if faits else 0
    c1 = [a - 1, a] if a > 0 and q(a - 1) == q(a) and ev[a - 1]['type'] != 'lf' and ev[a]['type'] != 'lf' else [a]
    run = None
    if series:
        s = max(series, key=lambda s: (s['pts'], s['fin']))
        if q(s['fin']) >= 1 and s['fin'] < fin[0] and s['fin'] > c1[-1]:
            run = s

    def meilleur(qq, apres):
        L = [i for i in faits if q(i) == qq and i > apres]
        L3 = [i for i in L if ev[i]['pts'] == 3]
        return (L3 or L or [None])[-1]
    out = [{'ev': c1, 'role': 'ouverture', 'ralenti': None, 'serie': None}]
    for qq in (1, 2):
        if run and (q(run['fin']) == qq or (qq == 2 and q(run['fin']) == 3)):
            out.append({'ev': [run['fin']], 'role': 'serie', 'ralenti': run['fin'], 'serie': run})
        else:
            i = meilleur(qq, out[-1]['ev'][-1])
            if i is not None:
                out.append({'ev': [i], 'role': 'temps_fort', 'ralenti': None, 'serie': None})
    der = [i for i in fin if ev[i]['pts'] > 0]
    out.append({'ev': fin, 'role': 'fin', 'ralenti': der[-1] if der else None, 'serie': None})
    propre = []
    for x in sorted(out, key=lambda x: x['ev'][0]):
        if not propre or x['ev'][0] > propre[-1]['ev'][-1]:
            propre.append(x)
    return propre


def _duree_possession(x, premiere):
    if x['type'] == 'lf':
        return D_LF if premiere else D_LF + 0.5
    return D_PREM if premiere else D_SUITE


def montage(ev, P, G, series):
    """Les plans de la vidéo, dans l'ordre ; remplit ev[i]['t'] (instant où le tableau change) et ev[i]['lent']."""
    def q(i):
        return min(3, int(ev[i]['g'] // P))
    extraits = choix_extraits(ev, P, series)
    while True:
        M = _assembler(ev, P, G, extraits, q)
        if M['duree'] <= DUREE_MAX:
            break
        tf = [x for x in extraits if x['role'] == 'temps_fort']
        if not tf:
            break
        extraits = [x for x in extraits if x is not tf[0]]
    return M


def _assembler(ev, P, G, extraits, q):
    plans, segs, pauses = [], [], []
    t, g = INTRO, 0.0
    tick = {}                                       # indice → instant (vidéo) où le tableau le montre

    def volet(g0, g1, t0, d, nom='volet'):
        segs.append([round(t0, 4), round(t0 + d, 4), g0, g1])
        for i, x in enumerate(ev):
            if g0 < x['g'] <= g1 and i not in tick:
                tick[i] = t0 + 0.06 + (d - 0.12) * (x['g'] - g0) / max(1e-6, g1 - g0)
        plans.append({'k': nom, 't0': round(t0, 4), 't1': round(t0 + d, 4), 'g0': g0, 'g1': g1})
        return t0 + d
    premier = True
    for X in extraits:
        I = X['ev']
        qq = q(I[0])
        # les fins de quart-temps avant cet extrait : volet jusqu'à la sirène, puis le bandeau
        for k in (1, 2, 3):
            if g < k * P <= ev[I[0]]['g'] - 0.5:
                t = volet(g, float(k * P), t, VOLET if not premier else SAUT, 'volet' if not premier else 'saut')
                premier = False
                g = float(k * P)
                d = PAUSE_MT if k == 2 else PAUSE_QT
                segs.append([round(t, 4), round(t + d, 4), g, g])
                pauses.append([round(t, 4), d, k - 1])
                plans.append({'k': 'pause', 't0': round(t, 4), 't1': round(t + d, 4), 'g0': g, 'g1': g, 'qt': k - 1})
                t += d
        # les instants (temps du film, depuis le début de l'extrait) de chaque possession jouée
        o, cur = [], 0.0
        for j, i in enumerate(I):
            cur += _duree_possession(ev[i], j == 0)
            o.append(cur)
        final = X['role'] == 'fin'
        L = o[-1] + (0.85 if final else QUEUE)
        q0 = qq * P
        # le chrono de l'extrait ne couvre aucune possession qu'on ne voit pas jouer (elles passent au tableau pendant le volet)
        g_s = max(q0 + 0.5, ev[I[0]]['g'] - LEAD_G, g, (ev[I[0] - 1]['g'] + 0.05) if I[0] > 0 else 0.0)
        g_e = float(G) if final else min(ev[I[-1]]['g'] + 1.6, (qq + 1) * P - 0.4,
                                         (ev[I[-1] + 1]['g'] - 0.05) if I[-1] + 1 < len(ev) else float(G))
        t = volet(g, g_s, t, SAUT if premier else VOLET, 'saut' if premier else 'volet')
        premier = False
        # le ralenti : après le panier rejoué
        tau, src = None, None
        if X['ralenti'] is not None:
            j = I.index(X['ralenti'])
            tau = o[j] + APRES_PANIER
            src = (o[j] - RALENTI_SRC + 0.12, o[j] + 0.12)
        knots = [(0.0, g_s)] + [(o[j], ev[i]['g']) for j, i in enumerate(I)] + [(L, g_e)]

        def g_de(u):
            for (u0, a0), (u1, a1) in zip(knots, knots[1:]):
                if u <= u1:
                    return a0 + (a1 - a0) * (u - u0) / max(1e-9, u1 - u0)
            return g_e
        t_c0 = t
        coupes = [0.0] + ([tau] if tau is not None else []) + [L]
        pts_u = sorted({0.0, L} | {u for u, _ in knots} | ({tau} if tau is not None else set()))
        for u0, u1 in zip(pts_u, pts_u[1:]):
            dec = RALENTI if (tau is not None and u0 >= tau - 1e-9) else 0.0
            segs.append([round(t_c0 + u0 + dec, 4), round(t_c0 + u1 + dec, 4), g_de(u0), g_de(u1)])
            if tau is not None and abs(u1 - tau) < 1e-9:
                segs.append([round(t_c0 + tau, 4), round(t_c0 + tau + RALENTI, 4), g_de(tau), g_de(tau)])
        for j, i in enumerate(I):
            tick[i] = t_c0 + o[j] + (RALENTI if tau is not None and o[j] >= tau else 0.0)
        _ = coupes
        plans.append({'k': 'extrait', 'role': X['role'], 'ev': I, 'o': o, 'L': L, 't0': round(t_c0, 4),
                      't1': round(t_c0 + L + (RALENTI if tau is not None else 0.0), 4), 'tau': tau, 'src': src,
                      'ralenti': X['ralenti'], 'serie': X['serie'], 'g0': g_s, 'g1': g_e, 'final': final})
        t = t_c0 + L + (RALENTI if tau is not None else 0.0)
        g = g_e
    fin_jeu = t
    # les possessions jamais jouées ni passées au tableau (aucune normalement) : à la fin du jeu
    for i in range(len(ev)):
        if i not in tick:
            tick[i] = fin_jeu
    for i, x in enumerate(ev):
        x['t'] = round(tick[i], 3)
    dernier = next(p for p in plans if p['k'] == 'extrait' and p['final'])
    for i, x in enumerate(ev):
        x['lent'] = i in dernier['ev']
    plans.append({'k': 'fin', 't0': round(fin_jeu, 4), 't1': round(fin_jeu + FIN_MATCH + CARTE, 4)})
    return {'plans': plans, 'segs': segs, 'pauses': pauses, 'fin_jeu': round(fin_jeu, 3),
            'duree': round(fin_jeu + FIN_MATCH + CARTE, 3), 'lent_debut': dernier['t0'],
            'ralentis': [[round(p['t0'] + p['tau'], 3), round(p['t0'] + p['tau'] + RALENTI, 3), p['ralenti']]
                         for p in plans if p['k'] == 'extrait' and p['tau'] is not None]}


# ------------------------------------------------------------------------------------------------- la simulation
def _n(dx, dy):
    d = math.hypot(dx, dy)
    return (dx / d, dy / d, d) if d > 1e-9 else (0.0, 0.0, 0.0)


class Sim:
    """Les 10 joueurs (0-4 : domicile, 5-9 : extérieur) et le ballon, pas à pas (1/30 s de film)."""

    def __init__(self, rng):
        self.rng = rng
        self.P = [[7.5, 14.0] for _ in range(10)]
        self.V = [[0.0, 0.0] for _ in range(10)]
        self.sig = 0.0
        self.B = {'m': 'sol', 'pos': [7.5, 14.0, 0.0], 'vel': [0.0, 0.0, 0.0], 'j': -1, 'drib': False, 'ph': 0.0}
        self.way = {j: [] for j in range(10)}
        self.garde = {}
        self.actions = []
        self.poses, self.sons, self.filets, self.cercles = [], [], [], []
        self.attaque = 0

    # -------------------------------------------------- outils
    def main(self, j, z=None):
        """La main du joueur j (où il tient le ballon)."""
        vx, vy = self.V[j]
        fx, fy, sp = _n(vx, vy)
        if sp < 1.0:
            R = RIMS[j // 5]
            fx, fy, _ = _n(R[0] - self.P[j][0], R[1] - self.P[j][1])
        return [self.P[j][0] + fx * 0.3 - fy * 0.22, self.P[j][1] + fy * 0.3 + fx * 0.22, 1.25 if z is None else z]

    def a(self, s, f):
        self.actions.append((s, len(self.actions), f))
        self.actions.sort(key=lambda x: (x[0], x[1]))

    def chemin(self, j, s, x, y, v):
        self.way[j].append((s, x, y, v))

    def libre(self, j, s):
        self.way[j].append((s, None, None, 0.0))

    def son(self, s, quoi, x=7.5, gain=1.0):
        self.sons.append([round(s, 4), quoi, round(x, 2), gain])

    # -------------------------------------------------- le ballon
    def vol(self, s, dest, duree, apex, apres=None, quoi='passe'):
        """Le ballon part de là où il est vers dest() (point fixe ou main d'un joueur, suivie jusqu'au bout)."""
        B = self.B
        B.update({'m': 'vol', 'a': list(B['pos']), 's0': s, 's1': s + duree, 'dest': dest, 'apex': apex, 'apres': apres, 'quoi': quoi, 'j': -1})

    def tenir(self, j, drib=False):
        self.B.update({'m': 'tenu', 'j': j, 'drib': drib})

    def lacher(self, vel):
        self.B.update({'m': 'sol', 'vel': list(vel), 'j': -1})

    def maj_ballon(self):
        B, s = self.B, self.sig
        if B['m'] == 'tenu':
            j = B['j']
            p = self.main(j)
            if B['drib']:
                sp = math.hypot(*self.V[j])
                avant = B['ph']
                B['ph'] += DT * (2.3 + sp * 0.09)
                p[2] = 0.12 + 0.95 * abs(math.cos(math.pi * B['ph']))
                if math.floor(B['ph'] + 0.5) != math.floor(avant + 0.5):
                    self.son(s, 'rebond', p[0], 0.8)
            B['pos'] = p
        elif B['m'] == 'vol':
            u = min(1.0, (s - B['s0']) / max(1e-6, B['s1'] - B['s0']))
            d = B['dest']() if callable(B['dest']) else B['dest']
            a = B['a']
            z0, z1 = a[2], d[2]
            hh = max(0.0, B['apex'] - (z0 + z1) / 2)
            B['pos'] = [a[0] + (d[0] - a[0]) * u, a[1] + (d[1] - a[1]) * u, z0 + (z1 - z0) * u + 4 * hh * u * (1 - u)]
            if u >= 1.0:
                f = B.get('apres')
                B['m'] = 'arrive'
                if f:
                    f()
                if B['m'] == 'arrive':
                    B['m'] = 'sol'
                    B['vel'] = [0.0, 0.0, -1.0]
        elif B['m'] == 'filet':
            u = min(1.0, (s - B['s0']) / 0.16)
            R = B['rim']
            B['pos'] = [R[0], R[1], ZR - 0.62 * u]
            if u >= 1.0:
                self.lacher([B['dx'], B['dy'], -2.6])
        if B['m'] == 'sol':
            v, p = B['vel'], B['pos']
            v[2] -= 9.81 * DT
            p[0] += v[0] * DT
            p[1] += v[1] * DT
            p[2] += v[2] * DT
            if p[2] < 0:
                p[2] = 0.0
                if v[2] < -1.2:
                    self.son(s, 'rebond', p[0], min(1.0, -v[2] / 5))
                    v[2] = -v[2] * 0.58
                    v[0] *= 0.82
                    v[1] *= 0.82
                else:
                    v[2] = 0.0
                    v[0] *= 0.9
                    v[1] *= 0.9
            p[0] = min(PW + 2.5, max(-2.5, p[0]))
            p[1] = min(PL + 2.5, max(-2.5, p[1]))

    # -------------------------------------------------- les joueurs
    def cible(self, j):
        w = None
        for x in self.way[j]:                                   # le dernier ordre déjà commencé (le plus récent)
            if x[0] <= self.sig and (w is None or x[0] >= w[0]):
                w = x
        if w and w[1] is not None:
            return w[1], w[2], w[3]
        if j in self.garde:                                     # défense homme à homme
            m = self.garde[j]
            R = RIMS[m // 5]
            ux, uy, d = _n(R[0] - self.P[m][0], R[1] - self.P[m][1])
            gd = 0.7 if d < 2.5 else 1.25
            b = self.B['pos']
            bx, by, _ = _n(b[0] - self.P[m][0], b[1] - self.P[m][1])
            return self.P[m][0] + ux * gd + bx * 0.35, self.P[m][1] + uy * gd + by * 0.35, 10.5
        return self.P[j][0], self.P[j][1], 3.0

    def pas(self):
        for j in range(10):
            tx, ty, vmax = self.cible(j)
            ux, uy, d = _n(tx - self.P[j][0], ty - self.P[j][1])
            v = min(vmax, d * 4.2)
            dvx, dvy = ux * v - self.V[j][0], uy * v - self.V[j][1]
            k = min(1.0, 8.0 * DT)
            self.V[j][0] += dvx * k
            self.V[j][1] += dvy * k
        for j in range(10):
            self.P[j][0] += self.V[j][0] * DT
            self.P[j][1] += self.V[j][1] * DT
        for a in range(10):                                     # deux joueurs ne se superposent pas
            for b in range(a + 1, 10):
                dx, dy = self.P[b][0] - self.P[a][0], self.P[b][1] - self.P[a][1]
                d2 = dx * dx + dy * dy
                if 1e-9 < d2 < 0.36:
                    d = math.sqrt(d2)
                    k = (0.6 - d) * 0.5
                    self.P[a][0] -= dx / d * k
                    self.P[a][1] -= dy / d * k
                    self.P[b][0] += dx / d * k
                    self.P[b][1] += dy / d * k
        for j in range(10):
            self.P[j][0] = min(PW + 1.2, max(-1.2, self.P[j][0]))
            self.P[j][1] = min(PL + 1.2, max(-1.2, self.P[j][1]))

    def avancer(self):
        while self.actions and self.actions[0][0] <= self.sig + 1e-9:
            _, _, f = self.actions.pop(0)
            f()
        self.pas()
        self.maj_ballon()
        self.sig += DT

    def etat(self):
        b = self.B['pos']
        return ([round(c, 3) for p in self.P for c in p], [round(b[0], 3), round(b[1], 3), round(max(0.0, b[2]), 3), self.B['j'] if self.B['m'] == 'tenu' else -1])

    # -------------------------------------------------- les placements
    def C(self, e, x, d):
        """(x, distance à la ligne de fond attaquée par e) → coordonnées du terrain."""
        return (x, d) if e == 0 else (PW - x, PL - d)

    def placer_demi(self, e):
        """Début d'un extrait : l'équipe e passe le milieu du terrain, le meneur dribble."""
        r = self.rng
        A, D = range(5 * e, 5 * e + 5), range(5 * (1 - e), 5 * (1 - e) + 5)
        sens = -1.0 if e == 0 else 1.0
        for k, j in enumerate(A):
            x, d = SPOTS[k]
            dd = 15.2 if k == 0 else d + 8.5 + r.uniform(-1.5, 1.5)
            self.P[j] = list(self.C(e, x + r.uniform(-0.6, 0.6), dd))
            self.V[j] = [0.0, sens * 6.5]
        for k, j in enumerate(D):
            x, d = SPOTS[k]
            self.P[j] = list(self.C(e, x * 0.85 + 7.5 * 0.15, d + 5.5 + r.uniform(-1, 1)))
            self.V[j] = [0.0, sens * 5.0]
        self.garde = {D[k]: A[k] for k in range(5)}
        self.way = {j: [] for j in range(10)}
        self.B.update({'m': 'tenu', 'j': A[0], 'drib': True, 'ph': 0.0})
        self.B['pos'] = self.main(A[0])

    def spots_lf(self, e, tireur):
        A, D = range(5 * e, 5 * e + 5), range(5 * (1 - e), 5 * (1 - e) + 5)
        out = {tireur: self.C(e, 7.5, 6.1)}
        aut = [j for j in A if j != tireur]
        for j, (x, d) in zip(aut, [(4.55, 2.9), (10.45, 2.9), (3.2, 8.6), (11.8, 8.6)]):
            out[j] = self.C(e, x, d)
        for j, (x, d) in zip(D, [(4.55, 1.9), (10.45, 1.9), (4.55, 3.9), (6.2, 9.6), (10.45, 3.9)]):
            out[j] = self.C(e, x, d)
        return out

    def placer_lf(self, e, tireur):
        for j, p in self.spots_lf(e, tireur).items():
            self.P[j] = list(p)
            self.V[j] = [0.0, 0.0]
        D = range(5 * (1 - e), 5 * (1 - e) + 5)
        self.garde = {}
        self.way = {j: [] for j in range(10)}
        self.B.update({'m': 'tenu', 'j': tireur, 'drib': False, 'ph': 0.0})
        self.B['pos'] = self.main(tireur)
        _ = D

    # -------------------------------------------------- une possession
    def possession(self, e, x, s_a, s_b, mode, info):
        """Planifie la possession de l'équipe e (événement x du match type), de s_a (elle a ou va avoir le ballon) à
        s_b (le ballon dans le filet, sur le cercle, ou intercepté). Renvoie le mode de la possession suivante."""
        r = self.rng
        self.attaque = e
        A, D = list(range(5 * e, 5 * e + 5)), list(range(5 * (1 - e), 5 * (1 - e) + 5))
        R = RIMS[e]
        self.garde = {D[k]: A[k] for k in range(5)}
        garde_inv = {A[k]: D[k] for k in range(5)}
        for j in range(10):
            self.way[j] = [w for w in self.way[j] if w[0] < s_a] + ([(s_a, None, None, 0.0)] if j not in info.get('garder', ()) else [])
        typ, pts = x['type'], x['pts']
        fait = pts > 0
        tireur = A[x.get('slot', 0) % 5]
        if typ == 'lf':
            sx, sy = self.C(e, 7.5, 6.1)
        elif x.get('x') is not None:
            sx, sy = x['x'], x['y']
        else:
            sx, sy = self.C(e, 7.5, 6.0)
        dist = math.hypot(sx - R[0], sy - R[1])
        genre = 'lf' if typ == 'lf' else ('perte' if typ == 'perte' else ('layup' if (typ == '2' and dist < 1.9) else 'tir'))
        if genre == 'layup':                               # le double-pas finit sous le cercle
            ux, uy, _ = _n(sx - R[0], sy - R[1])
            sx, sy = R[0] + ux * 1.0, R[1] + uy * 1.0
            dist = 1.0
        vol = {'lf': 0.62, 'layup': 0.34, 'tir': 0.46 + 0.032 * dist, 'perte': 0.32}[genre]
        s_arr = s_b - (0.05 if fait else 0.0)
        s_rel = s_arr - vol
        # ---- qui a le ballon, et quand
        pg = A[0]
        if mode == 'demi':
            meneur, s_ctrl = pg, s_a
        elif mode == 'lf':
            meneur, s_ctrl = tireur, s_a
        elif mode == 'vol':
            meneur, s_ctrl = info['porteur'], s_a
            self.tenir(meneur, True)
        elif mode in ('rebond', 'contre'):
            j0, s0 = info['porteur'], info['s_tenu']
            if j0 != pg and j0 != tireur:
                self.chemin(pg, s_a, *self.C(e, 3.2, 19.0), 12.0)
                self.a(s0 + 0.16, lambda: self.vol(self.sig, lambda: self.main(pg), 0.3, 1.9, apres=lambda: self.tenir(pg, True)))
                self.a(s0 + 0.16, lambda: self.son(self.sig, 'passe', self.P[j0][0], 0.5))
                meneur, s_ctrl = pg, s0 + 0.46
            else:
                meneur, s_ctrl = j0, s0
        else:                                              # 'remise' : après un panier adverse
            inb = A[4] if A[4] != tireur else A[3]
            Rd = RIMS[1 - e]
            bx = Rd[0] + (1.0 if r.random() < 0.5 else -1.0)
            by = (PL + 0.55) if e == 0 else -0.55
            self.chemin(inb, s_a, bx, by, 11.0)
            self.chemin(pg, s_a, *self.C(e, 5.6, 18.5), 13.0)
            self.a(s_a + 0.42, lambda: self.vol(self.sig, lambda: self.main(inb), 0.2, 0.9, apres=lambda: self.tenir(inb)))
            self.a(s_a + 0.66, lambda: self.vol(self.sig, lambda: self.main(pg), 0.36, 2.6, apres=lambda: self.tenir(pg, True)))
            self.a(s_a + 0.66, lambda: self.son(self.sig, 'passe', bx, 0.5))
            self.chemin(inb, s_a + 0.75, *self.C(e, *SPOTS[A.index(inb)]), 13.0)
            info['inb'] = inb
            meneur, s_ctrl = pg, s_a + 1.02
        # ---- les autres attaquants : à leurs places, puis un petit mouvement
        mi = s_a + max(0.5, 0.55 * (s_rel - s_a))
        inb = info.get('inb') if mode == 'remise' else None
        dep = s_a + {'demi': 0.0, 'rebond': 0.55, 'contre': 0.6}.get(mode, 0.25)
        for k, j in enumerate(A):
            if j in (meneur, inb) or genre == 'lf':
                continue
            self.chemin(j, dep, *self.C(e, *SPOTS[k]), 13.0)
            if j != tireur:
                self.chemin(j, mi, *self.C(e, *SPOTS2[k]), 6.0)
        if genre == 'lf':
            sp = self.spots_lf(e, tireur)
            for j, p in sp.items():
                if j != tireur:
                    self.chemin(j, s_a + 0.1, p[0], p[1], 7.0)
            self.chemin(tireur, s_a + 0.1, sx, sy, 7.0)
            self.garde = {}
            for j in D:
                self.chemin(j, s_a + 0.1, sp[j][0], sp[j][1], 7.0)
            if self.B['j'] != tireur:
                self.a(s_a + 0.35, lambda: self.vol(self.sig, lambda: self.main(tireur), 0.45, 2.2, apres=lambda: self.tenir(tireur)))
            self.a(s_rel - 0.75, lambda: self.tenir(tireur, True))
            self.a(s_rel - 0.18, lambda: self.tenir(tireur, False))
            self.son(s_a + 0.05, 'sifflet', 7.5, 0.6)
        # ---- la passe décisive (ou le tir après dribble)
        s_catch = s_rel - (0.3 if genre == 'tir' else 0.22)
        if genre == 'perte':
            recv = next(j for j in A if j not in (meneur, inb))
            vole = garde_inv[recv]
            self.chemin(meneur, s_ctrl, *self.C(e, 7.5 + r.uniform(-2, 2), 8.8), 10.0)
            s_p = s_b - 0.32
            pt = {}

            def passe_volee():
                a_, b_ = self.main(meneur), self.main(recv)
                pt['p'] = [a_[0] + (b_[0] - a_[0]) * 0.62, a_[1] + (b_[1] - a_[1]) * 0.62, 1.2]
                self.chemin(vole, self.sig - 0.01, pt['p'][0], pt['p'][1], 15.0)
                self.vol(self.sig, lambda: self.main(vole), 0.32, 1.6, apres=lambda: self.tenir(vole, True))
                self.son(self.sig, 'passe', a_[0], 0.5)
            self.a(s_p, passe_volee)
            self.libre(vole, s_b + 0.2)
            self.poses.append([vole, round(s_b - 0.15, 3), round(s_b + 0.35, 3), 'vol'])
            return 'vol', {'porteur': vole}
        if genre != 'lf':
            if meneur == tireur:
                fx, fy = sx, sy
                self.chemin(meneur, s_ctrl, fx, fy, 11.0 if genre == 'tir' else 12.0)
                self.a(s_rel - 0.16, lambda: self.tenir(tireur, False))
            else:
                fc = self.C(e, 7.5 + r.uniform(-1.8, 1.8), 8.6 + r.uniform(-0.6, 0.8))
                self.chemin(meneur, s_ctrl, fc[0], fc[1], 11.5)
                tb = s_catch - 0.62                          # le tireur part vers sa place
                self.chemin(tireur, max(s_a + 0.25, tb), sx, sy, 11.0)
                helper = None
                if s_catch - s_ctrl >= 1.05:
                    helper = next(j for j in A if j not in (meneur, tireur, inb))
                d_fp = 0.15 + 0.022 * math.hypot(fc[0] - sx, fc[1] - sy)
                s_fp = s_catch - d_fp
                if helper is not None:
                    s_h = s_ctrl + 0.5 * (s_fp - s_ctrl)
                    self.a(s_h, lambda: (self.vol(self.sig, lambda: self.main(helper), 0.3, 1.7, apres=lambda: self.tenir(helper)),
                                         self.son(self.sig, 'passe', self.P[meneur][0], 0.5)))
                    self.a(s_fp, lambda: (self.vol(self.sig, lambda: self.main(tireur), d_fp, 1.8, apres=lambda: self.tenir(tireur)),
                                          self.son(self.sig, 'passe', self.P[helper][0], 0.5)))
                else:
                    self.a(s_fp, lambda: (self.vol(self.sig, lambda: self.main(tireur), d_fp, 1.8, apres=lambda: self.tenir(tireur)),
                                          self.son(self.sig, 'passe', self.P[meneur][0], 0.5)))
                if genre == 'layup':
                    self.a(s_catch + 0.02, lambda: self.tenir(tireur, False))
        # ---- le tir
        ux, uy, _ = _n(R[0] - sx, R[1] - sy)
        defn = garde_inv[tireur]
        contre = (not fait and genre == 'tir' and dist < 5.0 and r.random() < 0.38) or (not fait and genre == 'layup' and r.random() < 0.55)
        if genre != 'lf':
            self.chemin(defn, s_rel - 0.45, sx + ux * (0.6 if contre else 1.05), sy + uy * (0.6 if contre else 1.05), 10.0)
            self.libre(defn, s_b + 0.25)
            self.poses.append([defn, round(s_rel - 0.1, 3), round(s_rel + 0.5, 3), 'contre' if contre else 'main'])
        self.poses.append([tireur, round(s_rel - 0.2, 3), round(s_rel + 0.32, 3), {'lf': 'lf', 'layup': 'layup', 'tir': 'tir'}[genre]])
        self.chemin(tireur, s_rel - 0.2, sx + (ux * 0.5 if genre == 'layup' else 0), sy + (uy * 0.5 if genre == 'layup' else 0), 2.5)
        self.libre(tireur, s_b + 0.15)
        z_main = {'lf': 2.35, 'layup': 2.75, 'tir': 2.6}[genre]
        apex = ZR + (0.25 if genre == 'layup' else 0.9 + 0.13 * dist)
        cote = e
        if contre:
            pb = [sx + ux * 0.75, sy + uy * 0.75, 2.95]
            s_c = s_rel + 0.14

            def tir_contre():
                self.B['pos'] = self.main(tireur, z_main)
                self.vol(self.sig, pb, 0.14, 3.1, apres=apres_contre)
                self.son(self.sig, 'tir', sx, 0.5)

            def apres_contre():
                vx, vy, _ = _n(-uy + 0.3 * (-ux), ux + 0.3 * (-uy))
                self.lacher([vx * 5.0, vy * 5.0, -3.5])
                self.son(self.sig, 'contre', pb[0], 1.0)
            self.a(s_rel, tir_contre)
            ramasseur = next(j for j in D if j != defn)
            s_r = s_c + 0.55

            def ramasser():
                self.vol(self.sig, lambda: self.main(ramasseur), 0.18, 0.8, apres=lambda: self.tenir(ramasseur))
            self.a(s_c + 0.12, lambda: self.chemin(ramasseur, self.sig, self.B['pos'][0] + self.B['vel'][0] * 0.3, self.B['pos'][1] + self.B['vel'][1] * 0.3, 11.0))
            self.a(s_r - 0.18, ramasser)
            self.libre(ramasseur, s_r + 0.1)
            return 'contre', {'porteur': ramasseur, 's_tenu': s_r, 'garder': (ramasseur,)}
        if fait:
            def tir_reussi():
                self.B['pos'] = self.main(tireur, z_main)
                self.vol(self.sig, [R[0], R[1], ZR + 0.12], s_arr - self.sig, apex, apres=dans_le_filet, quoi='tir')
                self.son(self.sig, 'tir', sx, 0.5)

            def dans_le_filet():
                self.B.update({'m': 'filet', 's0': self.sig, 'rim': R, 'dx': ux * -0.5 + r.uniform(-0.3, 0.3), 'dy': uy * -0.5 + r.uniform(-0.3, 0.3)})
                self.filets.append([round(self.sig, 4), cote, 1.0 if genre != 'layup' else 0.8])
                self.son(self.sig, 'filet', R[0], 1.0)
            self.a(s_rel, tir_reussi)
            if genre != 'lf':
                self.poses.append([tireur, round(s_b + 0.12, 3), round(s_b + 0.85, 3), 'joie'])
            self.chemin(tireur, s_b + 0.15, *self.C(e, 7.5 + (sx - 7.5) * 0.5, 13.0), 7.0)
            return 'remise', {}
        # tir manqué : le cercle, puis le rebond défensif
        rb = D[4] if r.random() < 0.6 else D[3]
        ang = math.atan2(-uy, -ux) + r.uniform(-1.0, 1.0)
        dr = r.uniform(1.6, 3.0)
        spot = [R[0] + math.cos(ang) * dr, R[1] + math.sin(ang) * dr]
        spot[1] = min(PL - 0.6, max(0.6, spot[1]))
        self.chemin(rb, s_b - 0.5, spot[0], spot[1], 11.0)
        self.poses.append([rb, round(s_b + 0.2, 3), round(s_b + 0.62, 3), 'rebond'])
        lutte = A[4] if A[4] != tireur else A[3]
        self.chemin(lutte, s_b - 0.4, spot[0] + 0.7, spot[1] + (0.5 if e == 0 else -0.5), 9.0)
        pc = [R[0] - ux * 0.22, R[1] - uy * 0.22, ZR + 0.1]

        def tir_rate():
            self.B['pos'] = self.main(tireur, z_main)
            self.vol(self.sig, pc, s_arr - self.sig, apex, apres=sur_le_cercle, quoi='tir')
            self.son(self.sig, 'tir', sx, 0.5)

        def sur_le_cercle():
            self.cercles.append([round(self.sig, 4), cote])
            self.son(self.sig, 'cercle', R[0], 1.0)
            self.vol(self.sig, lambda: self.main(rb, 2.55), 0.5, 4.1, apres=lambda: self.tenir(rb))
        self.a(s_rel, tir_rate)
        return 'rebond', {'porteur': rb, 's_tenu': s_b + 0.5, 'garder': (rb,)}


# ------------------------------------------------------------------------------------------------- le film
def cam_cible(bp, e, z_base=1.6):
    """Ce que vise la caméra pendant le jeu : le ballon, un peu devant lui vers le panier attaqué ; elle serre davantage
    sur le panier du fond (la perspective le rend plus petit)."""
    R = RIMS[e]
    sens = -1.0 if e == 0 else 1.0
    fy = min(23.5, max(4.5, bp[1] + sens * 2.6))
    z = z_base if abs(bp[1] - R[1]) < 11 else z_base - 0.22
    fx = 7.5 + (bp[0] - 7.5) * 0.42
    return [fx, fy, min(2.1, z * (s_proj(14.0) / s_proj(fy)) ** 0.85)]


class Ressort:
    """La caméra : la visée glisse (filtre du 1er ordre), puis un ressort amorti la suit (aucun à-coup)."""

    def __init__(self, c):
        self.saut(c)

    def saut(self, c):
        self.c, self.v, self.vise = list(c), [0.0, 0.0, 0.0], list(c)

    def suivre(self, cible, w=(3.6, 3.2, 2.6)):
        self.vise = [v + (c - v) * min(1.0, 6.0 * DT) for v, c in zip(self.vise, cible)]
        for i, wi in enumerate(w):
            a = wi * wi * (self.vise[i] - self.c[i]) - 2 * wi * self.v[i]
            self.v[i] += a * DT
            self.c[i] += self.v[i] * DT
        return [round(self.c[0], 3), round(self.c[1], 3), round(self.c[2], 4)]


def film(mid_graine, ev, M, n_images, gagnant):
    """Le film : pour chaque image de la vidéo, les 10 joueurs, le ballon, la caméra et le temps du film (sig, rate)."""
    rng = random.Random(mid_graine + 1063)
    sim = Sim(rng)
    J, Bl, CAM, SIG, RATE = [None] * n_images, [None] * n_images, [None] * n_images, [0.0] * n_images, [0.0] * n_images
    plans = M['plans']
    extraits = [p for p in plans if p['k'] == 'extrait']
    cam = Ressort([7.5, 13.5, 0.8])

    def k_de(t):
        return int(round(t * IPS))

    def poser(k, etat, c, sig, rate):
        if 0 <= k < n_images:
            J[k], Bl[k], CAM[k], SIG[k], RATE[k] = etat[0], etat[1], c, round(sig, 4), round(rate, 5)

    def preparer(p):
        """Les joueurs au début d'un extrait (le temps du film saute : aucun son perdu ni répété)."""
        sim.sig += 3.0
        sim.actions = []
        x0 = ev[p['ev'][0]]
        if x0['type'] == 'lf':
            sim.placer_lf(x0['e'], 5 * x0['e'] + x0.get('slot', 0) % 5)
        else:
            sim.placer_demi(x0['e'])
        sim.attaque = x0['e']

    # --- l'intro : les joueurs du premier extrait, immobiles ; la caméra descend sur eux
    prem = extraits[0]
    preparer(prem)
    c_fin = cam_cible(sim.B['pos'], sim.attaque)
    k_intro = k_de(prem['t0'])
    for k in range(k_intro):
        u = _lisse((k / IPS - (INTRO - 1.3)) / (1.3 + SAUT))
        c = [7.5 + (c_fin[0] - 7.5) * u, 13.6 + (c_fin[1] - 13.6) * u, 0.74 + (c_fin[2] - 0.74) * u]
        poser(k, sim.etat(), [round(c[0], 3), round(c[1], 3), round(c[2], 4)], sim.sig, 0.0)
    cam.saut(c_fin)
    suite = {}                                     # plan → ce qui continue sous la 1re moitié du volet suivant
    for pi in range(plans.index(prem), len(plans)):
        p = plans[pi]
        if p['k'] == 'extrait':
            if p is not prem:
                preparer(p)
                cam.saut(cam_cible(sim.B['pos'], sim.attaque))
            s0 = sim.sig
            I, o = p['ev'], p['o']
            debuts = [0.0] + o[:-1]
            prevu = [(s0 + debuts[j], s0 + o[j], ev[i]) for j, i in enumerate(I)]
            der = prevu[-1]
            faux = {'type': '2', 'pts': 0, 'e': 1 - der[2]['e'], 'x': None, 'y': None, 'slot': rng.randrange(5)}
            prevu.append((der[1], der[1] + D_SUITE + 3.0, faux))     # la possession d'après (jamais jusqu'au tir)
            n_sim = int(round(p['L'] * IPS)) + (0 if p['final'] else int(VOLET / 2 * IPS) + 2)
            frames, mode, info, idx = [], None, {}, 0
            for _ in range(n_sim + 1):
                while idx < len(prevu) and sim.sig >= prevu[idx][0] - 1e-6:
                    sa, sb, x = prevu[idx]
                    m_ = 'lf' if x['type'] == 'lf' else ('demi' if idx == 0 else mode)
                    mode, info = sim.possession(x['e'], x, sa, sb, m_, info)
                    idx += 1
                frames.append((sim.sig, sim.etat(), list(sim.B['pos']), sim.attaque))
                if len(frames) <= n_sim:
                    sim.avancer()
            lisses = [cam.suivre(cam_cible(bp, e_)) for (_, _, bp, e_) in frames]
            t0, tau = p['t0'], p['tau']
            k0, k_fin = k_de(t0), k_de(p['t1'])
            k_tau = k_de(t0 + tau) if tau is not None else None
            k_rfin = k_de(t0 + tau + RALENTI) if tau is not None else None
            if tau is not None:
                xr = ev[p['ralenti']]
                R = RIMS[xr['e']]
                sx = xr['x'] if xr.get('x') is not None else R[0]
                sy = xr['y'] if xr.get('y') is not None else R[1]
                fyr = R[1] + (sy - R[1]) * 0.42
                zr = min(2.5, 2.15 * (s_proj(14.0) / s_proj(fyr)) ** 0.7)
            for k in range(k0, k_fin):
                if tau is not None and k_tau <= k < k_rfin:
                    # le ralenti : le geste rejoué (positions interpolées dans le temps du film), caméra serrée
                    v = (k - k_tau) / max(1, k_rfin - k_tau)
                    q = (p['src'][0] + (p['src'][1] - p['src'][0]) * v) * IPS
                    a_ = min(len(frames) - 1, max(0, int(q)))
                    b_ = min(len(frames) - 1, a_ + 1)
                    w = q - a_
                    fa, fb = frames[a_][1], frames[b_][1]
                    jj = [round(x1 + (x2 - x1) * w, 3) for x1, x2 in zip(fa[0], fb[0])]
                    bb = [round(x1 + (x2 - x1) * w, 3) for x1, x2 in zip(fa[1][:3], fb[1][:3])] + [fa[1][3]]
                    c = [round(7.5 + (sx - 7.5) * 0.35, 3), round(fyr, 3), round(zr * (1 + 0.06 * v), 4)]
                    poser(k, (jj, bb), c, frames[a_][0] + (frames[b_][0] - frames[a_][0]) * w, DT * RALENTI_K)
                else:
                    q = k - k0 - ((k_rfin - k_tau) if (tau is not None and k >= k_rfin) else 0)
                    q = min(len(frames) - 1, max(0, q))
                    poser(k, frames[q][1], lisses[q], frames[q][0], DT)
            n_l = int(round(p['L'] * IPS))
            suite[pi] = [(frames[q][1], lisses[q], frames[q][0]) for q in range(n_l, len(frames))]
            if p['final']:
                fete(sim, gagnant, k_fin, n_images, poser, cam)
                break
        elif p['k'] == 'pause':
            # la pause : les joueurs rejoignent leur banc en marchant, le ballon au rond central
            sim.sig += 3.0
            sim.actions, sim.garde = [], {}
            sim.way = {j: [] for j in range(10)}
            for j in range(10):
                e = j // 5
                sim.P[j] = [rng.uniform(3.0, 12.0), rng.uniform(8.5, 19.5)]
                sim.V[j] = [0.0, 0.0]
                sim.chemin(j, sim.sig, -0.3 if e == 0 else PW + 0.3, (10.0 if e == 0 else 14.0) + (j % 5) * 0.9, 2.3)
            sim.B.update({'m': 'sol', 'pos': [7.5, 14.0, 0.0], 'vel': [0.0, 0.0, 0.0], 'j': -1})
            cpause = [7.5, 13.6, 1.08]
            cam.saut(cpause)
            k0, k1 = k_de(p['t0']), k_de(p['t1'])
            for k in range(k0, k1 + int(VOLET / 2 * IPS) + 2):
                et = sim.etat()
                if k < k1:
                    poser(k, et, cpause, sim.sig, DT)
                else:
                    suite.setdefault(pi, []).append((et, cpause, sim.sig))
                sim.avancer()
    # les volets : 1re moitié = la suite du plan d'avant, 2de moitié = la 1re image du plan d'après (la coupe est cachée)
    for pi, p in enumerate(plans):
        if p['k'] != 'volet':
            continue
        k0, k1 = k_de(p['t0']), k_de(p['t1'])
        km = (k0 + k1) // 2
        av = suite.get(pi - 1, [])
        for k in range(k0, km):
            if av:
                et, c, sg = av[min(len(av) - 1, k - k0)]
                poser(k, et, c, sg, DT)
        if k1 < n_images and J[k1] is not None:
            for k in range(km, k1):
                poser(k, (J[k1], Bl[k1]), CAM[k1], SIG[k1], 0.0)
    for k in range(n_images):                      # les trous éventuels (arrondis) : l'image d'avant
        if J[k] is None:
            src = k - 1 if k > 0 else next(q for q in range(n_images) if J[q] is not None)
            J[k], Bl[k], CAM[k], SIG[k], RATE[k] = J[src], Bl[src], CAM[src], SIG[src], 0.0
    return {'j': J, 'b': Bl, 'cam': CAM, 'sig': SIG, 'rate': RATE, 'poses': sim.poses, 'filets': sim.filets,
            'cercles': sim.cercles, 'sons_sig': sim.sons}


def fete(sim, gagnant, k0, n_images, poser, cam):
    """Après la sirène : le vainqueur se regroupe et saute (bras levés), le perdant rentre au banc ; le ballon roule."""
    s = sim.sig
    sim.actions, sim.garde = [], {}
    if sim.B['m'] in ('tenu', 'vol', 'filet', 'arrive'):
        sim.lacher([0.8, 0.4, 0.5])
    W = list(range(5 * gagnant, 5 * gagnant + 5))
    cx = min(11.0, max(4.0, sum(sim.P[j][0] for j in W) / 5))
    cy = min(21.0, max(7.0, sum(sim.P[j][1] for j in W) / 5))
    for k, j in enumerate(W):
        a = k * 2 * math.pi / 5
        sim.way[j] = [(s, cx + 1.0 * math.cos(a), cy + 0.8 * math.sin(a), 6.0)]
        for r in range(5):
            sim.poses.append([j, round(s + 0.3 + 0.62 * r + 0.07 * k, 3), round(s + 0.78 + 0.62 * r + 0.07 * k, 3), 'joie'])
    for j in range(10):
        if j not in W:
            sim.way[j] = [(s, -0.4 if j < 5 else PW + 0.4, 12.0 + (j % 5) * 0.8, 2.6)]
    cible = [cx, cy, min(1.75, 1.45 * (s_proj(14.0) / s_proj(cy)) ** 0.8)]
    for k in range(k0, n_images):
        poser(k, sim.etat(), cam.suivre(cible, (2.2, 2.2, 1.8)), sim.sig, DT)
        sim.avancer()


def sons_video(F, n_images):
    """Les sons du film (temps du film) aux instants de la vidéo, ralentis compris (une même frappe y revient, marquée
    « lente »). Chaque image couvre l'intervalle [sig, sig suivant) quand le film continue, [sig, sig + rate) sinon."""
    import bisect
    out = []
    sig, rate = F['sig'], F['rate']
    S = sorted(F['sons_sig'], key=lambda x: x[0])
    cles = [x[0] for x in S]
    for k in range(n_images):
        r = rate[k]
        if r <= 0:
            continue
        a = sig[k]
        b = sig[k + 1] if k + 1 < n_images and 0 < sig[k + 1] - a <= 1.5 * r else a + r
        i = bisect.bisect_left(cles, a - 1e-9)
        while i < len(S) and S[i][0] < b - 1e-9:
            s_, quoi, x, gain = S[i]
            out.append([round(k / IPS + (s_ - a) / max(1e-9, b - a) * DT, 4), quoi, x, gain, r < DT * 0.9])
            i += 1
    return out
