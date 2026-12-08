#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_possessions.py — paquet 747 (07/12/2026). ÉTAPE 2 du projet basket : l'étude, rien de public.

RÈGLE (fixée avec Lucas le 07/12/2026, écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Données : basket/brut/ (paquet 739), EuroLeague (E) et EuroCup (U), saisons 2007-08 → 2025-26.
  Découpage :
    - apprendre sur 2007-08 → 2019-20 (2007-08 sert d'amorçage des notes : aucun match de 2007-08 n'est jugé) ;
    - 2020-21 exclue de tout jugement (saison à huis clos) : ses matchs mettent seulement les notes à jour ;
    - juger UNE SEULE FOIS sur 2021-22 → 2025-26 ; la saison en cours (2026-27) n'est pas jugée.
  Témoin : un Elo avec avantage du terrain (K, avantage, retour vers la moyenne à chaque saison, départ d'un nouveau
    club, pente du %), réglé sur 2008-09 → 2019-20.
  Candidat unique : une simulation par possessions. Pour chaque équipe, des moyennes pondérées (plus récent = plus
    lourd) de ses points par possession en attaque et en défense, de son rythme (possessions par 40 minutes) et de la
    part de ses points venue des tirs à 3, à 2 et des lancers francs ; le match est joué possession par possession
    (loi exacte des points, prolongation comprise) ; P(victoire) = P(points domicile > points extérieur).
    Ses réglages (demi-vie, retour vers la moyenne, poids de la moyenne, avantage du terrain, pente) sont choisis sur
    la validation interne 2015-16 → 2019-20, ses notes étant construites depuis 2007-08.
  Mesure : log loss de P(victoire de l'équipe à domicile) ; gain = log loss du témoin − log loss du candidat
    (positif : le candidat fait mieux), erreur type par les différences match par match.
  Retenu si, sur la période jugée : au moins 1 000 matchs jugés, gain ≥ 0,001, gain > 2 erreurs types, gain positif
    en EuroLeague ET en EuroCup, et gain positif aussi sur la validation interne. Verdict séparé pour chaque
    compétition qui a au moins 1 000 matchs jugés.
  Écart de points et total de points : DESCRIPTIFS seulement (erreur moyenne), jamais un critère.
  Aucune cote, nulle part. Rien n'est publié.

Match sur terrain neutre : le Final Four de l'EuroLeague (« FF ») — avantage du terrain nul.

Usage : python basket/etude_possessions.py [dossier brut] [sortie json]
"""
import datetime as dt
import gzip
import glob
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, 'etude_possessions.json')

AMORCE = 2007                       # saison de départ des notes, jamais jugée
APPRENDRE = (2008, 2019)            # réglage du témoin
VALIDATION = (2015, 2019)           # réglage du candidat
EXCLUE = 2020
JUGER = (2021, 2025)
NEUTRE = {'FF'}

MOIS = {m: i + 1 for i, m in enumerate(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'))}


# ------------------------------------------------------------------------------------------------- données
def date_de(s):
    try:
        m, j, a = s.replace(',', '').split()
        return dt.date(int(a), MOIS[m[:3]], int(j))
    except (ValueError, KeyError, AttributeError):
        return None


def minutes_de(txt):
    try:
        m, s = str(txt).split(':')
        return int(m) + int(s) / 60
    except (ValueError, AttributeError):
        return 200.0


def possessions(t):
    fga = t['FieldGoalsAttempted2'] + t['FieldGoalsAttempted3']
    return fga + 0.44 * t['FreeThrowsAttempted'] - t['OffensiveRebounds'] + t['Turnovers']


def charger(dossier):
    """Matchs joués avec feuille, triés par date : dicts {comp, saison, date, tour, dom, ext, pd, pe, stats}."""
    out = []
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        comp, saison = d['saison'][0], int(d['saison'][1:])
        for r in d.get('resultats') or []:
            if r.get('played') != 'true':
                continue
            fe = (d.get('feuilles') or {}).get(str(r.get('gamenumber')))
            date = date_de(r.get('date'))
            try:
                pd_, pe = int(r['homescore']), int(r['awayscore'])
            except (KeyError, ValueError):
                continue
            if date is None or pd_ == pe:
                continue
            st = None
            if fe and len(fe.get('Stats') or []) == 2:
                a, b = fe['Stats'][0].get('totr'), fe['Stats'][1].get('totr')
                if a and b and a.get('Points') == pd_ and b.get('Points') == pe:
                    st = (a, b)
                elif a and b and a.get('Points') == pe and b.get('Points') == pd_:
                    st = (b, a)
            out.append({'comp': comp, 'saison': saison, 'date': date, 'num': int(r.get('gamenumber') or 0),
                        'tour': r.get('round'), 'dom': r.get('homecode'), 'ext': r.get('awaycode'), 'pd': pd_, 'pe': pe,
                        'stats': st})
    out.sort(key=lambda m: (m['date'], m['comp'], m['num']))
    return out


def ll(p, y):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if y else 1 - p)


def pente(p, a):
    p = min(max(p, 1e-6), 1 - 1e-6)
    z = math.log(p / (1 - p)) * a
    return 1 / (1 + math.exp(-z))


# ------------------------------------------------------------------------------------------------- témoin : Elo
def elo(M, K, H, r, nouveau):
    """P(domicile) avant chaque match (même ordre que M)."""
    R = {}
    saison_vue = {}
    out = []
    for m in M:
        pool = R.setdefault(m['comp'], {})
        if saison_vue.get(m['comp']) != m['saison']:          # nouvelle saison : retour vers la moyenne
            if pool:
                moy = sum(pool.values()) / len(pool)
                for k in pool:
                    pool[k] = moy + r * (pool[k] - moy)
            saison_vue[m['comp']] = m['saison']
        moy = sum(pool.values()) / len(pool) if pool else 1500.0
        a = pool.setdefault(m['dom'], moy + nouveau)
        b = pool.setdefault(m['ext'], moy + nouveau)
        h = 0 if m['tour'] in NEUTRE else H
        p = 1 / (1 + 10 ** (-(a + h - b) / 400))
        out.append(p)
        s = 1.0 if m['pd'] > m['pe'] else 0.0
        pool[m['dom']] = a + K * (s - p)
        pool[m['ext']] = b - K * (s - p)
    return out


# ------------------------------------------------------------------------------------------------- candidat
class Moy:
    """Moyenne pondérée qui oublie (demi-vie en matchs) ; retour partiel vers la moyenne de la compétition à chaque saison."""
    __slots__ = ('s', 'w')

    def __init__(self):
        self.s, self.w = None, 0.0

    def ajouter(self, x, lam):
        x = np.asarray(x, dtype=float)
        self.s = x if self.s is None else self.s * lam + x
        self.w = self.w * lam + 1.0

    def valeur(self, prior, m0):
        if self.s is None:
            return np.asarray(prior, dtype=float)
        return (self.s + m0 * np.asarray(prior)) / (self.w + m0)

    def reduire(self, f):
        if self.s is not None:
            self.s, self.w = self.s * f, self.w * f


def puissance(v, n):
    """Loi de la somme de n tirages indépendants de la loi v (polynôme v^n), n entier ≥ 0."""
    out = np.array([1.0])
    base = v
    while n:
        if n & 1:
            out = np.convolve(out, base)
        n >>= 1
        if n:
            base = np.convolve(base, base)
    return out


def loi_points(ppp, parts, n):
    """Loi des points d'une équipe sur n possessions (n réel : mélange des deux entiers voisins).
    Une possession rapporte 3, 2, 1 ou 0 point ; parts = part des points venue de 3, 2, 1."""
    p3, p2, p1 = ppp * parts[0] / 3, ppp * parts[1] / 2, ppp * parts[2]
    p0 = max(1e-9, 1 - p3 - p2 - p1)
    v = np.array([p0, p1, p2, p3])
    v = v / v.sum()
    lo = int(math.floor(n))
    f = n - lo
    a = puissance(v, lo)
    if f < 1e-9:
        return a
    b = puissance(v, lo + 1)
    a = np.concatenate([a, np.zeros(len(b) - len(a))])
    return (1 - f) * a + f * b


def proba_victoire(ppp_a, parts_a, ppp_b, parts_b, n):
    """P(A > B), prolongation (5 minutes, n/8 possessions) jouée une fois puis 50/50 ; et espérance de A − B et A + B."""
    def un(nn):
        da, db = loi_points(ppp_a, parts_a, nn), loi_points(ppp_b, parts_b, nn)
        cb = np.cumsum(db)
        # P(A > B) = Σ_a P(A=a) P(B ≤ a−1)
        gagne = float(np.dot(da[1:], cb[:len(da) - 1] if len(cb) >= len(da) - 1 else np.concatenate([cb, np.ones(len(da) - 1 - len(cb))])))
        m = min(len(da), len(db))
        nul = float(np.dot(da[:m], db[:m]))
        return gagne, nul
    g, nul = un(n)
    g2, nul2 = un(max(1.0, n / 8))
    p = g + nul * (g2 + nul2 * 0.5)
    return p, n * (ppp_a - ppp_b), n * (ppp_a + ppp_b)


def possessions_simulees(M, demi_vie, reduction, m0, h, heritage=None):
    """P(domicile), écart et total attendus avant chaque match (None tant qu'une équipe n'a aucun match).
    heritage (paquet 772, optionnel) : fonction appelée juste avant le premier match d'un club qui ARRIVE dans une
    compétition (première saison, ou retour après au moins une saison d'absence) ; elle peut poser ses notes de
    départ dans `eq` (voir basket/etude_promus.py). Absent (None) : comportement d'origine, au bit près."""
    lam = 0.5 ** (1 / demi_vie)
    eq = {}                       # (comp, code) -> {att, def, rythme, parts}
    lg = {}                       # comp -> Moy des points par possession, rythme, parts
    saison_vue = {}
    derniere = {}                 # 772 : (comp, code) -> dernière saison jouée (ne sert que si heritage est donné)
    out = []
    for m in M:
        c = m['comp']
        if saison_vue.get(c) != m['saison']:
            for (cc, _), E in eq.items():
                if cc == c:
                    for x in E.values():
                        x.reduire(reduction)
            saison_vue[c] = m['saison']
        L = lg.setdefault(c, {'ppp': Moy(), 'rythme': Moy(), 'parts': Moy()})
        if heritage is not None:                               # 772 : notes de départ d'un club arrivant
            for code in (m['dom'], m['ext']):
                if derniere.get((c, code), -99) < m['saison'] - 1:
                    heritage(eq, lg, saison_vue, derniere, c, code, m['saison'], reduction, m0)
                derniere[(c, code)] = m['saison']
        A = eq.setdefault((c, m['dom']), {'att': Moy(), 'def': Moy(), 'rythme': Moy(), 'parts': Moy()})
        B = eq.setdefault((c, m['ext']), {'att': Moy(), 'def': Moy(), 'rythme': Moy(), 'parts': Moy()})
        res = None
        if L['ppp'].s is not None and A['att'].s is not None and B['att'].s is not None:
            lppp = float(L['ppp'].valeur(1.05, 0))
            lry = float(L['rythme'].valeur(72.0, 0))
            lparts = L['parts'].valeur([0.3, 0.5, 0.2], 0)
            hh = 0 if m['tour'] in NEUTRE else (h.get(c, 0.02) if isinstance(h, dict) else h)   # 773 : h par compétition possible (fantôme)
            pa = lppp * (float(A['att'].valeur(lppp, m0)) / lppp) * (float(B['def'].valeur(lppp, m0)) / lppp) * (1 + hh)
            pb = lppp * (float(B['att'].valeur(lppp, m0)) / lppp) * (float(A['def'].valeur(lppp, m0)) / lppp) * (1 - hh)
            n = (float(A['rythme'].valeur(lry, m0)) + float(B['rythme'].valeur(lry, m0))) / 2
            qa_, qb_ = A['parts'].valeur(lparts, m0), B['parts'].valeur(lparts, m0)
            res = proba_victoire(pa, qa_, pb, qb_, n) + ((pa, qa_, pb, qb_, n),)   # 758 : réglages du match (lois des points)
        out.append(res)
        st = m['stats']
        if not st:
            continue
        a, b = st
        po = (possessions(a) + possessions(b)) / 2
        if po <= 0:
            continue
        mins = minutes_de(a.get('Minutes')) / 5            # minutes d'équipe / 5 = minutes jouées
        ry = po * 40 / max(mins, 40)
        for X, Y, t in ((A, B, a), (B, A, b)):
            pts = t['Points']
            p3, p1 = 3 * t['FieldGoalsMade3'], t['FreeThrowsMade']
            parts = [p3 / pts, max(0.0, pts - p3 - p1) / pts, p1 / pts] if pts else [0.3, 0.5, 0.2]
            X['att'].ajouter(pts / po, lam)
            Y['def'].ajouter(pts / po, lam)
            X['rythme'].ajouter(ry, lam)
            X['parts'].ajouter(parts, lam)
            L['ppp'].ajouter(pts / po, 0.995)
            L['parts'].ajouter(parts, 0.995)
        L['rythme'].ajouter(ry, 0.995)
    return out


# ------------------------------------------------------------------------------------------------- jugement
def dans(m, periode):
    return periode[0] <= m['saison'] <= periode[1]


def comparer(M, pt, pc, periode, comp=None):
    """Gain (témoin − candidat) de log loss sur les matchs de la période (et de la compétition) où les deux ont un %."""
    d, n = [], 0
    for m, a, b in zip(M, pt, pc):
        if not dans(m, periode) or m['saison'] == EXCLUE or (comp and m['comp'] != comp) or b is None:
            continue
        y = m['pd'] > m['pe']
        d.append(ll(a, y) - ll(b, y))
        n += 1
    if not d:
        return {'n': 0}
    g = sum(d) / n
    se = (sum((x - g) ** 2 for x in d) / (n - 1)) ** 0.5 / n ** 0.5 if n > 1 else float('inf')
    return {'n': n, 'gain': round(g, 5), 'erreur_type': round(se, 5)}


def log_loss(M, P, periode, comp=None):
    v = [ll(p, m['pd'] > m['pe']) for m, p in zip(M, P)
         if p is not None and dans(m, periode) and m['saison'] != EXCLUE and (not comp or m['comp'] == comp)]
    return (round(sum(v) / len(v), 5), len(v)) if v else (None, 0)


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    M = charger(dossier)
    print(f'{len(M)} matchs ({sum(1 for m in M if m["stats"])} avec feuille)', flush=True)

    # 1) témoin : Elo réglé sur 2008-09 → 2019-20
    meilleur = None
    for K in (16, 20, 24, 28, 32, 40):
        for H in (40, 60, 80, 100, 120):
            for r in (0.5, 0.65, 0.8):
                for nv in (0, -50, -100):
                    P = elo(M, K, H, r, nv)
                    for a in (0.8, 0.9, 1.0, 1.1, 1.2):
                        l_, _ = log_loss(M, [pente(p, a) for p in P], APPRENDRE)
                        if meilleur is None or l_ < meilleur[0]:
                            meilleur = (l_, K, H, r, nv, a)
    _, K, H, r, nv, a_e = meilleur
    PT = [pente(p, a_e) for p in elo(M, K, H, r, nv)]
    print('Témoin Elo :', dict(K=K, avantage=H, retour=r, nouveau=nv, pente=a_e, log_loss_apprentissage=meilleur[0]), flush=True)

    # 2) candidat : réglé sur la validation 2015-16 → 2019-20
    best = None
    essais = []
    for hv in (8, 12, 16, 24, 40):
        for red in (0.5, 0.75):
            for m0 in (2, 5):
                for h in (0.01, 0.02, 0.03, 0.04):
                    R = possessions_simulees(M, hv, red, m0, h)
                    for a in (0.8, 0.9, 1.0, 1.1, 1.2):
                        Pc = [None if x is None else pente(x[0], a) for x in R]
                        l_, n_ = log_loss(M, Pc, VALIDATION)
                        essais.append((l_, hv, red, m0, h, a))
                        if best is None or l_ < best[0]:
                            best = (l_, hv, red, m0, h, a, R)
            print(f'  demi-vie {hv} : meilleur jusqu’ici {best[:6]}', flush=True)
    _, hv, red, m0, h, a_c, R = best
    PC = [None if x is None else pente(x[0], a_c) for x in R]
    print('Candidat :', dict(demi_vie=hv, reduction=red, poids_moyenne=m0, avantage=h, pente=a_c, log_loss_validation=best[0]), flush=True)

    # 3) jugement unique
    val = comparer(M, PT, PC, VALIDATION)
    tout = comparer(M, PT, PC, JUGER)
    par = {c: comparer(M, PT, PC, JUGER, c) for c in ('E', 'U')}
    ok = (tout['n'] >= 1000 and tout['gain'] >= 0.001 and tout['gain'] > 2 * tout['erreur_type']
          and par['E'].get('gain', -1) > 0 and par['U'].get('gain', -1) > 0 and val.get('gain', -1) > 0)
    separes = {}
    for c in ('E', 'U'):
        x = par[c]
        if x['n'] >= 1000:
            separes[c] = bool(x['gain'] >= 0.001 and x['gain'] > 2 * x['erreur_type'] and val.get('gain', -1) > 0)

    # 4) descriptif : écart et total (candidat), réussite des deux
    desc = {}
    for c in ('E', 'U'):
        ec, to, rt, rc, n = [], [], 0, 0, 0
        for m, x, pt in zip(M, R, PT):
            if x is None or not dans(m, JUGER) or m['comp'] != c:
                continue
            n += 1
            ec.append(x[1] - (m['pd'] - m['pe']))
            to.append(x[2] - (m['pd'] + m['pe']))
            y = m['pd'] > m['pe']
            rt += (pt >= 0.5) == y
            rc += (x[0] >= 0.5) == y
        desc[c] = {'n': n, 'ecart_erreur_moyenne': round(sum(map(abs, ec)) / n, 2), 'ecart_biais': round(sum(ec) / n, 2),
                   'total_erreur_moyenne': round(sum(map(abs, to)) / n, 2), 'total_biais': round(sum(to) / n, 2),
                   'vainqueurs_temoin_pct': round(100 * rt / n, 1), 'vainqueurs_candidat_pct': round(100 * rc / n, 1),
                   'log_loss_temoin': log_loss(M, PT, JUGER, c)[0], 'log_loss_candidat': log_loss(M, PC, JUGER, c)[0]}
    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': "apprendre 2007-08 → 2019-20 (2007-08 amorçage) ; 2020-21 exclue ; juger une fois 2021-22 → 2025-26 ; "
                    "retenu si ≥ 1000 matchs, gain ≥ 0,001, > 2 erreurs types, gain positif en EuroLeague et en EuroCup, "
                    "et gain positif sur la validation 2015-16 → 2019-20",
           'temoin': {'K': K, 'avantage': H, 'retour': r, 'nouveau': nv, 'pente': a_e},
           'candidat': {'demi_vie': hv, 'reduction': red, 'poids_moyenne': m0, 'avantage': h, 'pente': a_c},
           'validation': val, 'juge': tout, 'par_competition': par, 'retenu': ok, 'verdicts_separes': separes,
           'descriptif': desc}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: rap[k] for k in ('validation', 'juge', 'par_competition', 'retenu', 'verdicts_separes', 'descriptif')},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
