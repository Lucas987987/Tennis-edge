#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
simulateur/etude_recalage_annonces_tennis.py — paquet 1186 (29/12/2026, Lucas : « même travail sur le tennis »). Les
probabilités annoncées du tennis tirées de la simulation du match (propres aux deux joueurs) sont-elles bien calées, et un
recalage (comme au basket) les rend-il plus justes ? Étude sportive seulement ; ne change pas le % de victoire.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données : les fiches figées au dernier passage avant le match (simulateur/journal_pronostics/fiches, clé « dernier ») et
les feuilles réelles (Tennis_Edge_Lab/live/pronostics_resultats.json, « reel ») ; matchs non interrompus, score valide.
Familles de questions :
  ACES — « au moins N aces dans le match » (aces_plus[N − 1]), tous les N dont le % annoncé est entre 5 et 95 % ;
  JEUX — « plus de X,5 jeux » (lignes.total_plus_X.5) ;
  TIE-BREAK — « au moins un tie-break » (lignes.tie_break) ; SET DÉCISIF — « le match va au set décisif »
  (lignes.set_decisif).
Tenant : le % annoncé. Candidat : logit(p') = a + b × logit(p), a et b par famille et par groupe de circuits (Challenger ;
ATP et WTA), appris sur les matchs joués avant le 01/12/2026.
JUGEMENT 1 UNE SEULE FOIS sur les matchs du 01/12/2026 au 28/12/2026 : RETENU-1 par famille si gain de log loss ≥ 0,002 ET
z > 2 (grappes de match) ET pire tranche de 10 points (au moins 100 questions) pas pire que celle du tenant de plus d'un
point. Retenu : appliqué aux fiches à venir ; JUGEMENT 2 sur les matchs du 29/12/2026 au 28/02/2027, à partir du 01/03/2027
(au moins 1 000 matchs), mêmes conditions ; retiré s'il n'y passe pas.
Sortie : simulateur/etude_recalage_annonces_tennis.json.
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
PAQUET = 1186
COUPURE, FIN = '2026-12-01', '2026-12-28'
FAMILLES = ('aces', 'jeux', 'tie_break', 'set_decisif')
SORTIE = os.path.join(ICI, 'etude_recalage_annonces_tennis.json')


def groupe(circuit):
    return 'CH' if circuit == 'CH' else 'TOP'


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def questions(F, R):
    """Liste de (famille, groupe, uid, jour, p annoncé, arrivé 0/1)."""
    out = []
    for uid, f in F.items():
        r = R.get(uid)
        reel = (r or {}).get('reel') or {}
        if not reel.get('feuille') or reel.get('interrompu') or reel.get('score_invalide'):
            continue
        d = f.get('dernier') or {}
        g, jour = groupe(f.get('circuit')), str(f.get('debut') or '')[:10]
        aces = sum(int(x.get('aces') or 0) for x in reel['feuille'])
        for N, p in enumerate(d.get('aces_plus') or [], 1):
            if 0.05 <= p <= 0.95:
                out.append(('aces', g, uid, jour, float(p), int(aces >= N)))
        L = d.get('lignes') or {}
        jeux = reel.get('jeux')
        if jeux is not None:
            for k, p in L.items():
                if k.startswith('total_plus_') and isinstance(p, (int, float)) and 0.05 <= p <= 0.95:
                    out.append(('jeux', g, uid, jour, float(p), int(jeux > float(k.split('_')[-1]))))
        sc = str(reel.get('score') or '')
        if isinstance(L.get('tie_break'), (int, float)) and sc:
            out.append(('tie_break', g, uid, jour, float(L['tie_break']), int(any(s in sc for s in ('7-6', '6-7')))))
        mb, sets = L.get('meilleur_des') or f.get('meilleur_des'), str(reel.get('sets') or '')
        if isinstance(L.get('set_decisif'), (int, float)) and mb and '-' in sets:
            a, b = (int(x) for x in sets.split('-'))
            out.append(('set_decisif', g, uid, jour, float(L['set_decisif']), int(a + b == int(mb))))
    return out


def ajuster(p, h):
    x, a, b = logit(p), 0.0, 1.0
    for _ in range(40):
        q = 1 / (1 + np.exp(-(a + b * x)))
        w = np.maximum(q * (1 - q), 1e-9)
        g = np.array([np.sum(h - q), np.sum((h - q) * x)])
        H = np.array([[np.sum(w), np.sum(w * x)], [np.sum(w * x), np.sum(w * x * x)]]) + 1e-6 * np.eye(2)
        d = np.linalg.solve(H, g)
        a, b = a + d[0], b + d[1]
        if np.max(np.abs(d)) < 1e-9:
            break
    return [round(float(a), 5), round(float(b), 5)]


def ll(p, h):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(h * np.log(p) + (1 - h) * np.log(1 - p))


def calib(p, h, mini=100):
    pire = 0.0
    for t in range(10):
        m = np.minimum(9, (p * 10).astype(int)) == t
        if m.sum() >= mini:
            pire = max(pire, abs(100 * (h[m].mean() - p[m].mean())))
    return round(pire, 2)


def gain_grappes(d, grappe):
    u, inv = np.unique(grappe, return_inverse=True)
    s = np.bincount(inv, weights=d)
    n = np.bincount(inv)
    tot, N = s.sum(), len(d)
    g = tot / N
    se = math.sqrt(max(np.sum((s - n * g) ** 2), 1e-18)) / N
    return float(g), float(g / se) if se > 0 else 0.0


def etude(journal=print):
    t0 = time.time()
    F = {}
    for f in sorted(glob.glob(os.path.join(ICI, 'journal_pronostics', 'fiches', '*.json.gz'))):
        F.update(json.load(gzip.open(f, 'rt')))
    R = {m['uid']: m for m in json.load(open(os.path.join(RACINE, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'),
                                             encoding='utf-8'))['matchs']}
    Q = questions(F, R)
    fam = np.array([q[0] for q in Q])
    grp = np.array([q[1] for q in Q])
    uid = np.array([q[2] for q in Q])
    jour = np.array([q[3] for q in Q])
    p = np.array([q[4] for q in Q])
    h = np.array([q[5] for q in Q], float)
    app, jg = jour < COUPURE, (jour >= COUPURE) & (jour <= FIN)
    coef, res_f = {}, {}
    for f_ in FAMILLES:
        coef[f_] = {}
        p1 = p.copy()
        for g in ('CH', 'TOP'):
            m = (fam == f_) & (grp == g)
            if (m & app).sum() >= 200:
                coef[f_][g] = ajuster(p[m & app], h[m & app])
                a, b = coef[f_][g]
                p1[m] = 1 / (1 + np.exp(-(a + b * logit(p[m]))))
        m = (fam == f_) & jg
        if m.sum() < 100:
            res_f[f_] = {'questions': int(m.sum()), 'passe_1': False}
            continue
        g_, z = gain_grappes(ll(p[m], h[m]) - ll(p1[m], h[m]), uid[m])
        v = {'questions': int(m.sum()), 'matchs': int(len(np.unique(uid[m]))), 'gain': round(g_, 5), 'z': round(z, 1),
             'pire_tranche_tenant': calib(p[m], h[m]), 'pire_tranche_candidat': calib(p1[m], h[m]),
             'biais_tenant_pts': round(100 * float(h[m].mean() - p[m].mean()), 2),
             'biais_candidat_pts': round(100 * float(h[m].mean() - p1[m].mean()), 2)}
        v['passe_1'] = bool(v['gain'] >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1.0)
        res_f[f_] = v
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'questions': {'apprentissage': int(app.sum()), 'jugees': int(jg.sum())}, 'jugement_1': res_f,
           'retenus': [k for k, v in res_f.items() if v.get('passe_1')], 'site': {'coefficients': coef},
           'temps_s': round(time.time() - t0, 1)}
    journal(f"1186 tennis : retenus {res['retenus'] or 'aucun'}")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
