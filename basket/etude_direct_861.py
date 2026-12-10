"""861 : LE % DE VICTOIRE EN DIRECT, DEUXIÈME ÉTUDE (Lucas, 10/12/2026 : « si c'est pour une meilleure étude, on lance »).

POURQUOI UNE DEUXIÈME ÉTUDE
L'étude 786 (basket/etude_direct.py) a été jugée le 8 décembre 2026 : le % en direct battait largement le % d'avant-match
mais sa calibration cassait (EuroLeague : 15 % annoncé pour 20 % observé, 35 % pour 42 %), avec un défaut noté sans
relancer : σ butait sur le haut de sa grille. Les saisons jugées en 786 (2020-21 à 2025-26) sont BRÛLÉES pour un
jugement : elles ne servent plus qu'à apprendre. Cette étude est donc jugée sur des matchs qui n'existent pas encore.

RÈGLE ÉCRITE AVANT DE CALCULER (10 décembre 2026, 23 h, heure de Paris) — elle ne change plus
Modèle (même famille que 786, deux corrections décidées d'avance) : à la fraction t du temps réglementaire écoulée, avec
l'écart courant c (domicile − extérieur) et le % p d'avant-match,
    P(domicile gagne) = Φ( c / (σ·(1 − t)^β) + Φ⁻¹(p)·(1 − t)^γ )
ce qui redonne exactement p à t = 0. En 786, le poids de l'avant-match était lié à β (γ = 1 − β) ; ici il devient libre.
Corrections : 1) grille de σ élargie (6 à 30 par 0,25 ; β de 0,30 à 0,80 par 0,05) ; 2) γ libre (0 à 1,50 par 0,05),
le seul ajout. Trois réglages par compétition, appris une fois par vraisemblance sur les instantanés de fin de 1er, 2e
et 3e quart-temps :
  - EuroLeague (E) et EuroCup (U) : saisons 2008-09 à 2025-26 ; p = le % de l'algo en production rejoué (comme 786) ;
  - NBA (N) : saisons 2015-16 à 2025-26 ; p = le modèle NBA rejoué au fil de l'eau (modele_nba.rejouer, sans les
    rapports d'absences).
Jugement : UNE SEULE FOIS par compétition, sur les matchs JOUÉS À PARTIR DU 11 DÉCEMBRE 2026 qui ont un % PUBLIÉ avant
le match (basket_suivi.json, nba_suivi.json : le vrai % de production, figé avant le coup d'envoi), avec les scores de
fin de quart-temps des feuilles officielles, dès qu'il y a au moins 1000 instantanés dans la compétition (environ 334
matchs). Avant ce seuil, le rapport ne donne QUE le nombre d'instantanés : aucun chiffre de performance n'est calculé,
pour ne pas être tenté de juger au bon moment. RETENU dans une compétition si, à la fois :
  1. le log loss est meilleur que le % d'avant-match seul ET que l'écart seul (p = 50 %), à plus de 3 erreurs types ;
  2. la calibration tient : dans chacune des 10 tranches de % (0-10, …, 90-100) qui ont au moins 30 instantanés, l'écart
     entre le taux observé et le % annoncé reste sous 3 erreurs types ET sous 5 points de %.
Retenu : la page de cette compétition montre « le % de l'algo en direct », jamais figé ni compté dans le bilan public
(seul le % d'avant-match l'est). Non retenu : rien ne change, et pas de troisième étude sur les mêmes matchs.
Compétitions toujours apprises et jugées à part. Calendrier attendu : NBA vers fin janvier 2027 ; EuroLeague et EuroCup
pas avant la saison 2027-28 (moins de 334 matchs d'ici la fin de la saison).

Note du 10/12/2026, avant tout jugement (aucun match jugé n'existait) : une première écriture ajoutait un facteur a
devant tout le z, avec μ = σ·Φ⁻¹(p)/a ; au premier apprentissage, a butait au bord de sa grille, parce que a et σ s'y
compensent exactement (seul leur rapport compte). Remplacé par γ ci-dessus, qui ajoute vraiment quelque chose.

Usage : python basket/etude_direct_861.py [--brut basket/brut] [--brut-nba basket/nba/brut] [--suivi basket_suivi.json]
        [--suivi-nba nba_suivi.json] [--coffre] [--sortie basket/rapport_direct_861.json]
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)

DEPUIS = '2026-12-11'                    # les matchs jugés : joués à partir de ce jour (après la règle)
SEUIL = 1000
SIGMAS = np.round(np.arange(6.0, 30.001, 0.25), 2)
BETAS = np.round(np.arange(0.30, 0.801, 0.05), 2)
GAMMAS = np.round(np.arange(0.0, 1.501, 0.05), 2)
APPRENDRE = {'E': (2008, 2025), 'U': (2008, 2025), 'N': (2015, 2025)}
SORTIE = os.path.join(ICI, 'rapport_direct_861.json')


def phi(z):
    return 0.5 * (1.0 + _erf(np.asarray(z, float) / math.sqrt(2.0)))


def phi_inv(p):
    from statistics import NormalDist
    return np.array([NormalDist().inv_cdf(min(max(float(x), 1e-6), 1 - 1e-6)) for x in np.atleast_1d(p)])


def p_direct(p0, c, t, sigma, beta, gamma):
    """Le % en direct (domicile), vectorisé. t dans [0, 1[ : fraction du temps réglementaire écoulée."""
    p0, c, t = np.asarray(p0, float), np.asarray(c, float), np.asarray(t, float)
    r = np.clip(1.0 - t, 1e-6, 1.0)
    return phi(c / (sigma * r ** beta) + phi_inv(p0) * r ** gamma)


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def apprendre(X):
    """(σ, β, γ) par vraisemblance sur X = [(p0, c, t, y)] (grille complète, déterministe)."""
    A = np.array(X, float)
    p0, c, t, y = A[:, 0], A[:, 1], A[:, 2], A[:, 3]
    z0 = phi_inv(p0)
    r = np.clip(1.0 - t, 1e-6, 1.0)
    best = None
    pre = {g: z0 * r ** g for g in GAMMAS}
    for s in SIGMAS:
        for b in BETAS:
            zc = c / (s * r ** b)
            for g in GAMMAS:
                p = np.clip(0.5 * (1.0 + _erf((zc + pre[g]) / math.sqrt(2.0))), 1e-6, 1 - 1e-6)
                v = float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
                if best is None or v < best[0]:
                    best = (v, float(s), float(b), float(g))
    return {'sigma': best[1], 'beta': best[2], 'gamma': best[3], 'll': round(best[0], 5), 'n': len(X),
            'au_bord': bool(best[1] in (SIGMAS[0], SIGMAS[-1]) or best[2] in (BETAS[0], BETAS[-1]) or best[3] in (GAMMAS[0], GAMMAS[-1]))}


def _erf(x):
    """erf vectorisé (Abramowitz-Stegun 7.1.26 raffiné : écart < 1,5e-7), sans scipy."""
    s = np.sign(x)
    x = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * x)
    y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-x * x)
    return s * y


def calibration(p, y):
    out = []
    for k in range(10):
        m = (p >= k / 10) & (p < (k + 1) / 10 if k < 9 else p <= 1.0)
        n = int(m.sum())
        if n < 30:
            out.append({'tranche': f'{10 * k}-{10 * k + 10}', 'n': n, 'compte': False})
            continue
        a, o = float(p[m].mean()), float(y[m].mean())
        et = math.sqrt(max(a * (1 - a), 1e-9) / n)
        e = (o - a) / et
        out.append({'tranche': f'{10 * k}-{10 * k + 10}', 'n': n, 'annonce': round(a, 4), 'observe': round(o, 4),
                    'ecart_et': round(e, 2), 'ok': bool(abs(e) < 3 and abs(o - a) < 0.05), 'compte': True})
    return out


def gain(a, b):
    d = np.asarray(a) - np.asarray(b)
    return float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))


def juger(J, reg):
    """J = [(p0, c, t, y)] prospectifs ; reg = réglages appris. Le verdict selon la règle."""
    A = np.array(J, float)
    p0, c, t, y = A[:, 0], A[:, 1], A[:, 2], A[:, 3]
    p = p_direct(p0, c, t, reg['sigma'], reg['beta'], reg['gamma'])
    pe = p_direct(np.full_like(p0, 0.5), c, t, reg['sigma'], reg['beta'], reg['gamma'])
    g0, e0 = gain(ll(p0, y), ll(p, y))
    ge, ee = gain(ll(pe, y), ll(p, y))
    cal = calibration(p, y)
    ok = g0 > 3 * e0 and ge > 3 * ee and all(x['ok'] for x in cal if x['compte'])
    return {'n': len(J), 'gain_ll_sur_avant_match': [round(g0, 4), round(e0, 4)], 'gain_ll_sur_ecart_seul': [round(ge, 4), round(ee, 4)],
            'calibration': cal, 'retenu': bool(ok)}


# ------------------------------------------------------------------------------------------------- les instantanés
def cumuls(quarts):
    """[[a1, b1], [a2, b2], …] (points de chaque quart) → écarts cumulés à la fin des quarts 1, 2, 3."""
    a = b = 0
    out = []
    for q in quarts[:3]:
        a += q[0]
        b += q[1]
        out.append(a - b)
    return out


def instantanes_eu(brut, comp, saisons=None, p0_de=None, depuis=None):
    """EuroLeague / EuroCup : [(p0, c, t, y, id, date)] aux fins de quart-temps des feuilles officielles.
    p0_de(m) : le % d'avant-match (rejoué pour l'apprentissage, publié pour le jugement) ; None → match écarté."""
    import etude_direct as ED
    import etude_possessions as EP
    out = []
    for f in sorted(glob.glob(os.path.join(brut, f'{comp}20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        s_ = int(d['saison'][1:])
        if saisons and not (saisons[0] <= s_ <= saisons[1]):
            continue
        F = d.get('feuilles') or {}
        for r in d.get('resultats') or []:
            if r.get('played') != 'true':
                continue
            try:
                pd_, pe = int(r['homescore']), int(r['awayscore'])
            except (KeyError, TypeError, ValueError):
                continue
            if pd_ == pe:
                continue
            jour = EP.date_de(r.get('date'))
            if depuis and (jour is None or jour.isoformat() < depuis):
                continue
            mid = f"{comp}{s_}_{r.get('gamenumber')}"
            p0 = p0_de(mid) if p0_de else None
            if p0 is None:
                continue
            fe = F.get(str(r.get('gamenumber')))
            q = ED.fins_de_quart(fe, pd_, pe) if fe else None
            if not q:
                continue
            for i, (a, b) in enumerate(list(zip(*q))[:3]):
                out.append((p0, a - b, (i + 1) / 4, float(pd_ > pe), mid, jour.isoformat() if jour else ''))
    return out


def apprentissage_eu(brut, comp):
    """Les instantanés d'apprentissage E/U, avec le % de production rejoué (exactement comme l'étude 786)."""
    import etude_direct as ED
    X = ED.preparer(brut)
    a, b = APPRENDRE[comp]
    return [(x[4], x[3], x[2], x[5]) for x in X if x[0] == comp and a <= x[1] <= b and x[2] < 1]


def quarts_nba(brut_nba, saisons):
    Q = {}
    for s in saisons:
        f = os.path.join(brut_nba, f'NBA{s}.json.gz')
        if not os.path.exists(f):
            continue
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for mid, m in (d.get('matchs') or {}).items():
            q = m.get('quarts')
            if isinstance(q, str):
                try:
                    q = json.loads(q)
                except ValueError:
                    q = None
            if q and len(q) >= 4:
                Q[str(mid)] = q
    return Q


def apprentissage_nba(brut_nba):
    sys.path.insert(0, os.path.join(ICI, 'nba'))
    import etude_nba as EN
    import modele_nba as MN
    M, _ = EN.charger(brut_nba)
    P, _ = MN.rejouer(M, None)
    a, b = APPRENDRE['N']
    Q = quarts_nba(brut_nba, range(a, b + 1))
    out = []
    for i, m in enumerate(M):
        if not (a <= m['saison'] <= b) or str(m['id']) not in Q:
            continue
        for k, c in enumerate(cumuls(Q[str(m['id'])])):
            out.append((float(P['p'][i]), c, (k + 1) / 4, float(m['pd'] > m['pe'])))
    return out


def jugement_nba(brut_nba, suivi, saison):
    sys.path.insert(0, os.path.join(ICI, 'nba'))
    import etude_nba as EN
    M, _ = EN.charger(brut_nba, [saison])
    Q = quarts_nba(brut_nba, [saison])
    out = []
    for m in M:
        x = suivi.get(f"N{saison}_{m['id']}")
        if not x or not isinstance(x.get('p_dom'), (int, float)) or str(x.get('debut', ''))[:10] < DEPUIS or str(m['id']) not in Q:
            continue
        for k, c in enumerate(cumuls(Q[str(m['id'])])):
            out.append((x['p_dom'] / 100.0, c, (k + 1) / 4, float(m['pd'] > m['pe'])))
    return out


def jugement_eu(brut, comp, suivi):
    def p0_de(mid):
        x = suivi.get(mid)
        return x['p_dom'] / 100.0 if x and isinstance(x.get('p_dom'), (int, float)) else None
    return [x[:4] for x in instantanes_eu(brut, comp, p0_de=p0_de, depuis=DEPUIS)]


# ------------------------------------------------------------------------------------------------- le passage
def lire_json(chemin):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def passage(rapport, apprentissages, jugements, maintenant=None):
    """Met à jour le rapport : apprend une fois (réglages gardés), compte les instantanés, juge UNE fois au seuil."""
    rapport = dict(rapport or {})
    rapport.setdefault('regle', __doc__.split('Usage')[0].strip())
    C = rapport.setdefault('competitions', {})
    quand = (maintenant or dt.datetime.now(dt.timezone.utc)).strftime('%Y-%m-%dT%H:%MZ')
    for comp in ('E', 'U', 'N'):
        x = C.setdefault(comp, {})
        if 'appris' not in x and apprentissages.get(comp):
            x['appris'] = apprendre(apprentissages[comp]())
        if 'verdict' in x:                                       # jugé une fois : on ne rejuge jamais
            continue
        J = jugements.get(comp, lambda: [])()
        x['instantanes'] = len(J)
        x['compte_le'] = quand
        if len(J) >= SEUIL and 'appris' in x:
            x['verdict'] = {**juger(J, x['appris']), 'juge_le': quand}
    rapport['mis_a_jour'] = quand
    return rapport


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--brut', default=os.path.join(ICI, 'brut'))
    ap.add_argument('--brut-nba', default=os.path.join(ICI, 'nba', 'brut'))
    ap.add_argument('--suivi', default='')
    ap.add_argument('--suivi-nba', default='')
    ap.add_argument('--coffre', action='store_true')
    ap.add_argument('--saison', type=int, default=2026)
    ap.add_argument('--sortie', default=SORTIE)
    a = ap.parse_args(argv)
    if a.coffre:
        sys.path.insert(0, os.path.join(RACINE, 'scripts'))
        import r2_io
        cf = r2_io.client(quiet=True)
        su = json.loads((cf.get('site/algo/basket_suivi.json') if cf else None) or b'{}')
        sn = json.loads((cf.get('site/algo/nba_suivi.json') if cf else None) or b'{}')
    else:
        su, sn = lire_json(a.suivi), lire_json(a.suivi_nba)
    rapport = lire_json(a.sortie)
    appr = {'E': lambda: apprentissage_eu(a.brut, 'E'), 'U': lambda: apprentissage_eu(a.brut, 'U'), 'N': lambda: apprentissage_nba(a.brut_nba)}
    jug = {'E': lambda: jugement_eu(a.brut, 'E', su), 'U': lambda: jugement_eu(a.brut, 'U', su), 'N': lambda: jugement_nba(a.brut_nba, sn, a.saison)}
    rapport = passage(rapport, appr, jug)
    with open(a.sortie, 'w', encoding='utf-8') as f:
        json.dump(rapport, f, ensure_ascii=False, indent=1)
    for comp, x in rapport['competitions'].items():
        ap_ = x.get('appris') or {}
        v = x.get('verdict')
        print(f"{comp} : appris σ={ap_.get('sigma')} β={ap_.get('beta')} γ={ap_.get('gamma')} (n={ap_.get('n')})"
              f" · jugement : {('RETENU' if v['retenu'] else 'NON RETENU') + ' le ' + v['juge_le'] if v else str(x.get('instantanes', 0)) + ' / ' + str(SEUIL) + ' instantanés'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
