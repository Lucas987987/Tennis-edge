#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hockey/modele_nhl.py — paquet 1265 (01/01/2027, Lucas : « prépare tout en attendant »). LE MODÈLE NHL, au fil de l'eau.
Aucune cote : seulement les résultats et les feuilles de match collectés (hockey/collecte_nhl.py).

Idée : des BUTS ATTENDUS pour chaque équipe sur 60 minutes, mis à jour après chaque match ; un score en 60 minutes tiré
de deux lois de Poisson (plus les matchs nuls un peu plus fréquents que l'indépendance ne le dit) ; puis la prolongation
et les tirs au but.
  λ_dom = exp(μ + h + att_dom − def_ext) × gardien_ext × veille ;  λ_ext = exp(μ + att_ext − def_dom) × gardien_dom × veille.
  - att, def : notes d'attaque et de défense, mises à jour après chaque match par un pas k sur la vraisemblance de
    Poisson (buts en 60 minutes, cage vide comprise) ; μ et h (avantage de la glace) suivent la ligue (pas k / 10) ;
    au début de chaque saison, att et def sont multipliées par r (retour vers la moyenne).
  - gardien : le titulaire CONNU (dans l'étude : celui de la feuille ; en production : le titulaire annoncé). Son % d'arrêts
    rétréci (arrêts + K × moyenne de l'équipe) / (tirs + K), comparé à celui de tous les gardiens de son équipe
    (mêmes oublis) : λ de l'adversaire × ((1 − s_gardien) / (1 − s_équipe))^γ. γ = 0 : pas d'effet gardien.
  - veille : une équipe qui a joué la veille marque × exp(−β) et encaisse × exp(+β). β = 0 : pas d'effet.
  - nuls en 60 minutes : les cases de la diagonale × (1 + δ), puis tout est renormalisé.
  - buts attendus (paquet 1268) : avec w > 0, les notes apprennent d'un mélange (1 − w) × buts + w × xG des 60 minutes
    (hockey/xg_nhl.py) : les occasions créées et concédées, moins aléatoires que les buts. w = 0 : les buts seuls.
  - prolongation et tirs au but (un nul en 60 minutes) : l'équipe à domicile gagne avec σ(a + b × (ln λ_dom − ln λ_ext)),
    a et b appris sur les nuls de la période d'apprentissage.
Sorties par match (%, tous pour l'équipe à domicile) : « 1n2 » (60 minutes : dom, nul, ext), « victoire » (prolongation
et tirs au but compris), « plus5.5 », « plus6.5 » (buts au score officiel : un match décidé en prolongation ou aux tirs
au but compte un but de plus), « dom_moins1.5 » (domicile gagnant de 2 buts ou plus : forcément en 60 minutes).
"""
import math

import numpy as np

N_MAX = 11
MARCHES = ('1n2', 'victoire', 'plus5.5', 'plus6.5', 'dom_moins1.5')
_FACT = np.array([math.factorial(i) for i in range(N_MAX)], float)


def poisson(l):
    k = np.arange(N_MAX)
    p = np.exp(-l) * l ** k / _FACT
    return p / p.sum()


def grille(ld, le, delta=0.0):
    g = np.outer(poisson(ld), poisson(le))
    if delta:
        g[np.diag_indices(N_MAX)] *= 1 + delta
    return g / g.sum()


def marches(ld, le, delta=0.0, ot=(0.0, 0.0)):
    """Les % d'un match depuis ses buts attendus en 60 minutes."""
    g = grille(ld, le, delta)
    i, j = np.indices(g.shape)
    pd, pn, pe = float(g[i > j].sum()), float(np.trace(g)), float(g[i < j].sum())
    q = 1 / (1 + math.exp(-(ot[0] + ot[1] * (math.log(ld) - math.log(le)))))
    off = (i + j) + (i == j)                                   # score officiel : un but de plus au vainqueur d'un nul
    return {'1n2': {'1': pd, 'N': pn, '2': pe}, 'victoire': pd + q * pn,
            'plus5.5': float(g[off > 5.5].sum()), 'plus6.5': float(g[off > 6.5].sum()),
            'dom_moins1.5': float(g[i - j >= 2].sum())}


def buts_60(m):
    """(buts dom, buts ext) en 60 minutes : un match décidé en prolongation ou aux tirs au but était nul."""
    bd, be = m['bd'], m['be']
    if m.get('fin') in ('OT', 'SO'):
        return min(bd, be), min(bd, be)
    return bd, be


def issues(m):
    """{pronostic: issue} d'un match joué (1n2 : '1' / 'N' / '2' ; les autres : 0 / 1)."""
    x, y = buts_60(m)
    off = m['bd'] + m['be']
    return {'1n2': '1' if x > y else ('N' if x == y else '2'), 'victoire': int(m['bd'] > m['be']),
            'plus5.5': int(off > 5.5), 'plus6.5': int(off > 6.5), 'dom_moins1.5': int(x - y >= 2)}


def titulaire(m, camp):
    """(id, tirs contre, arrêts) du gardien titulaire d'une équipe, ou None."""
    for g in ((m.get('gardiens') or {}).get(camp) or []):
        if len(g) >= 5 and g[2]:
            return g[0], g[3], g[4]
    return None


class Modele:
    def __init__(self, k=0.02, r=0.75, gamma=0.0, K=1000.0, beta=0.0, delta=0.0, oubli=0.999, w_xg=0.0):
        self.k, self.r, self.gamma, self.K, self.beta, self.delta, self.oubli = k, r, gamma, K, beta, delta, oubli
        self.w_xg = w_xg
        self.att, self.dfn = {}, {}
        self.mu, self.h = math.log(2.9), 0.15
        self.g = {}                      # gardien : [tirs, arrêts] avec oubli
        self.e = {}                      # équipe  : [tirs, arrêts] avec oubli (tous ses gardiens)
        self.dernier = {}                # équipe : dernier jour joué
        self.saison = None
        self.ot = (0.0, 0.0)

    def _sv(self, d, cle, prior):
        t, a = d.get(cle, (0.0, 0.0))
        return (a + self.K * prior) / (t + self.K)

    def facteur_gardien(self, equipe, gid):
        if not self.gamma or gid is None:
            return 1.0
        s_lg = 0.905
        s_eq = self._sv(self.e, equipe, s_lg)
        s_g = self._sv(self.g, gid, s_eq)
        return ((1 - s_g) / max(1e-6, 1 - s_eq)) ** self.gamma

    def lambdas(self, m, gid_dom=None, gid_ext=None):
        d, e, jour = m['dom'], m['ext'], m.get('date')
        ld = math.exp(self.mu + self.h + self.att.get(d, 0.0) - self.dfn.get(e, 0.0)) * self.facteur_gardien(e, gid_ext)
        le = math.exp(self.mu + self.att.get(e, 0.0) - self.dfn.get(d, 0.0)) * self.facteur_gardien(d, gid_dom)
        if self.beta and jour:
            for eq, signe in ((d, 1), (e, -1)):
                if veille(self.dernier.get(eq), jour):
                    ld *= math.exp(-self.beta * signe)
                    le *= math.exp(self.beta * signe)
        return max(0.2, min(ld, 9.0)), max(0.2, min(le, 9.0))

    def predire(self, m, gid_dom=None, gid_ext=None):
        ld, le = self.lambdas(m, gid_dom, gid_ext)
        return marches(ld, le, self.delta, self.ot), (ld, le)

    def nouvelle_saison(self, s):
        if s != self.saison:
            if self.saison is not None:
                self.att = {t: v * self.r for t, v in self.att.items()}
                self.dfn = {t: v * self.r for t, v in self.dfn.items()}
            self.saison = s

    def apprendre(self, m, lam, xg=None):
        x, y = buts_60(m)
        if self.w_xg and xg and xg.get('dom60') is not None and xg.get('ext60') is not None:
            x = (1 - self.w_xg) * x + self.w_xg * xg['dom60']
            y = (1 - self.w_xg) * y + self.w_xg * xg['ext60']
        ld, le = lam
        d, e, k = m['dom'], m['ext'], self.k
        self.att[d] = self.att.get(d, 0.0) + k * (x - ld)
        self.dfn[e] = self.dfn.get(e, 0.0) - k * (x - ld)
        self.att[e] = self.att.get(e, 0.0) + k * (y - le)
        self.dfn[d] = self.dfn.get(d, 0.0) - k * (y - le)
        self.mu += k / 10 * ((x - ld) + (y - le)) / 2
        self.h += k / 10 * ((x - ld) - (y - le)) / 2
        for camp, eq in (('dom', d), ('ext', e)):
            t = titulaire(m, camp)
            tirs = sum(g[3] for g in ((m.get('gardiens') or {}).get(camp) or []) if len(g) >= 5 and g[3] is not None)
            arrets = sum(g[4] for g in ((m.get('gardiens') or {}).get(camp) or []) if len(g) >= 5 and g[4] is not None)
            if t and t[1] is not None and t[2] is not None:
                a0 = self.g.get(t[0], (0.0, 0.0))
                self.g[t[0]] = (a0[0] * self.oubli + t[1], a0[1] * self.oubli + t[2])
            if tirs:
                b0 = self.e.get(eq, (0.0, 0.0))
                self.e[eq] = (b0[0] * self.oubli ** 2 + tirs, b0[1] * self.oubli ** 2 + arrets)
        if m.get('date'):
            self.dernier[d] = self.dernier[e] = m['date']


def veille(dernier, jour):
    if not dernier or not jour:
        return False
    try:
        import datetime as dt
        return (dt.date.fromisoformat(jour[:10]) - dt.date.fromisoformat(dernier[:10])).days == 1
    except ValueError:
        return False


def perte(marche, p, issue):
    eps = 1e-9
    if marche == '1n2':
        return -math.log(max(p[issue], eps))
    return -math.log(max(p if issue else 1 - p, eps))


class SuiviGardiens:
    """1268 — le GARDIEN PROBABLE d'une équipe avant un match, quand le titulaire n'est pas encore connu (règle écrite avant
    tout calcul, dans hockey/etude_xg_nhl.py) : parmi les gardiens titulaires de l'équipe sur ses 10 derniers matchs, celui
    qui a le plus de titularisations (égalité : le plus récent) ; SAUF si l'équipe a joué la veille et que ce gardien était
    titulaire la veille : alors l'autre gardien le plus utilisé des 10 derniers matchs, s'il a au moins 2 titularisations."""

    def __init__(self):
        self.titulaires = {}                             # équipe : [(jour, id)] du plus ancien au plus récent

    def probable(self, equipe, jour):
        L = self.titulaires.get(equipe, [])[-10:]
        if not L:
            return None
        n = {}
        for i, (_, g) in enumerate(L):
            c = n.setdefault(g, [0, -1])
            c[0] += 1
            c[1] = i
        rang = sorted(n.items(), key=lambda kv: (kv[1][0], kv[1][1]), reverse=True)
        choix = rang[0][0]
        d, g_veille = L[-1]
        if veille(d, jour) and g_veille == choix:
            autres = [(g, c) for g, c in rang if g != choix and c[0] >= 2]
            if autres:
                choix = autres[0][0]
        return choix

    def noter(self, equipe, jour, gid):
        if gid is not None:
            self.titulaires.setdefault(equipe, []).append((jour, gid))
            del self.titulaires[equipe][:-20]
