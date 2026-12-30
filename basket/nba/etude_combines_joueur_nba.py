#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_combines_joueur_nba.py — paquet 1189 (30/12/2026, Lucas : « lance tous les points »). Les combinés NBA
rejugés avec les % propres au joueur (1182-1185) : rythme du match et concurrence entre coéquipiers (liens de la copule
1141), et lien EXACT « minutes d'abord » pour deux paris sur le même joueur. Outil privé ; aucune cote.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs jugés : saisons 2023-24 (période 1), 2024-25 + 2025-26 (période 2) — celles de 1141. Joueurs : au moins 15 minutes
ATTENDUES (v2), quelles que soient leurs minutes réelles (comme sur le site : on ne sait pas d'avance s'il jouera 10
minutes). Les huit types de 1141, un par match et par type, lignes au plus près du centre (n = arrondi du centre, ≥ 1).
% de chaque élément : joueur — la table du site (1185 : points, rebonds, passes) ; équipe — la loi de 1141.
Lien : deux éléments du même joueur — « minutes d'abord » : levier = Σ P(A | minutes) P(B | minutes) / (P(A) P(B)) sur les
10 scénarios (lois sans recalage), probabilité jointe = levier × produit des % du site (bornée par le plus petit) ; sinon
la copule gaussienne de 1141 (corrélations figées de etude_combines_nba.json). Référence : l'indépendance (produit des %
du site).
RETENU par type si gain de log loss sur l'indépendance ≥ 0,001 par combiné, au moins 1 000 combinés, même sens sur les
deux périodes, ET calibration ≤ 4 points (tranches de 10 % d'au moins 100 combinés) — la règle de 1141.
Contrôle affiché (sans effet sur le verdict) : la calibration des % simples du site sur ces joueurs NON filtrés par leurs
minutes réelles (les études 1168-1185 jugeaient les joueurs à au moins 10 minutes réelles).
Retenu : l'outil privé marque le type « jugé bon » ; non retenu : « non jugé bon » (comme aujourd'hui).
Sortie : basket/nba/etude_combines_joueur_nba.json.
"""
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_nba as E  # noqa: E402
import etude_combines_nba as K  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_minutes_dabord_nba as MD  # noqa: E402
import etude_minutes_dabord_simples_nba as MS  # noqa: E402

PAQUET = 1189
JUGER = {'periode_1': (2023,), 'periode_2': (2024, 2025)}
STATS = ('points', 'rebonds', 'passes')
SORTIE = os.path.join(ICI, 'etude_combines_joueur_nba.json')


def conditionnelles(L, b1, S, t, stats):
    """{stat: [[P(≥N | scénario k) pour N = 1..]] × 10} (lois sans recalage)."""
    b = {k: np.array([float(v)]) for k, v in b1.items()}
    out = {s: [] for s in stats}
    for Rk in S[t]:
        P = MS.pmfs_simples(L, b, np.array([0]), np.array([Rk]))
        for s in stats:
            out[s].append(MD.CB.au_moins(MS.pmf_de(P, s), T.N_SITE[s])[:, 0])
    return {s: np.array(v) for s, v in out.items()}


def etude(journal=print):
    t0 = time.time()
    D, bases, reel, centre = MD.donnees()
    S82 = json.load(open(MD.SORTIE, encoding='utf-8'))['site']
    S85 = dict(json.load(open(MS.SORTIE, encoding='utf-8'))['site'], branches=list(STATS))
    Rc = json.load(open(K.SORTIE, encoding='utf-8'))['correlations']
    yy, IXX = D['y_all'], MD.W.IX
    reel = {s_: yy[:, IXX[s_]] for s_ in STATS}
    D2 = MD.A.preparer(['points'])
    M, C = D2['M'], D2['C']
    # équipes (lois de 1141), indexées par l'identifiant du match
    brut = E.BRUT
    Mb, _ = E.charger(brut)
    _, eqs = E.etude_equipes(Mb, juger=False)
    tot, mu = np.asarray(eqs['total'], float), np.asarray(eqs['mu'], float)
    equipes, par_id = [], {}
    for i, m in enumerate(Mb):
        e = {'saison': m['saison'], 'bulle': m['bulle'], 'cd': (tot[i] + mu[i]) / 2, 'ce': (tot[i] - mu[i]) / 2,
             'pd': m['pd'], 'pe': m['pe'], 'ok': bool(np.isfinite(tot[i]) and np.isfinite(mu[i]))}
        equipes.append(e)
        par_id[str(m.get('id'))] = e
    _, joueurs_k = K.preparer(brut)
    lois = K.lois_apprises(equipes, joueurs_k, K.APPRENDRE)
    rng = np.random.default_rng(1189)
    # joueurs jugés : ≥ 15 minutes attendues, saisons jugées
    m0 = D['m0']
    toutes = sum(JUGER.values(), ())
    sel = np.isin(D['sa'], toutes) & D2['Z']['ok'] & (m0 >= 15)
    par_match = {}
    for r in np.flatnonzero(sel):
        par_match.setdefault(int(C['match'][r]), []).append(r)
    res, simples = {}, {s: ([], []) for s in STATS}
    for i, rows in par_match.items():
        e = par_id.get(str(M[i].get('id')))
        if not e or not e['ok']:
            continue
        per = 'periode_1' if M[i]['saison'] in JUGER['periode_1'] else 'periode_2'
        J = []
        for r in sorted(rows, key=lambda r: -m0[r]):
            b1 = {c: float(bases[c][r]) for c in MD.COMPOS}
            c1 = {k: float(D['centre'][k][r]) for k in ('points', 'rebonds', 'passes', 't3_reussis', 'deux_points')}
            if not all(math.isfinite(v) for v in list(b1.values()) + list(c1.values())):
                continue
            t = int(D['tr'][r])
            tab = MS.site_joueur(S85, S82, b1, c1, max(1.0, float(m0[r])))
            cond = conditionnelles(S82['lois'], b1, S82['scenarios'], t, STATS)
            J.append({'camp': int(C['camp'][r]), 'min': float(m0[r]), 'tab': tab, 'cond': cond,
                      'c': {s: c1[s] for s in STATS}, 'y': {s: float(reel[s][r]) for s in STATS}})
            for s in STATS:
                n = max(1, int(round(c1[s])))
                if n <= len(tab[s]):
                    simples[s][0].append(tab[s][n - 1]), simples[s][1].append(float(reel[s][r] >= n))
        dom = [j for j in J if j['camp'] == 0]
        ext = [j for j in J if j['camp'] == 1]
        if not dom or not ext:
            continue

        def jo(j, s, idj):
            n = max(1, int(round(j['c'][s])))
            p = j['tab'][s][n - 1] if n <= len(j['tab'][s]) else 0.0
            return {'g': 'jo', 's': s, 'camp': j['camp'], 'min': j['min'], 'id': idj, 'n': n, 'p': p, 'j': j,
                    'ok': j['y'][s] >= n}

        def eqel(v):
            if v == 'S':
                x = {'g': 'eq', 'v': 'S', 'n': 1, 'ok': e['pd'] - e['pe'] >= 1, 'centre': e['cd'] - e['ce']}
            else:
                c = e['cd'] + e['ce']
                x = {'g': 'eq', 'v': 'T', 'n': int(math.floor(c)) + 1, 'ok': e['pd'] + e['pe'] >= int(math.floor(c)) + 1, 'centre': c}
            x['p'] = K.p_element(lois, x)
            return x

        a = dom[0]
        win = eqel('S')
        types = {'T1': [jo(a, 'points', 'a'), win], 'T2': [jo(a, 'points', 'a'), eqel('T')],
                 'T4': [jo(a, 'points', 'a'), jo(a, 'passes', 'a')], 'T5': [jo(a, 'points', 'a'), jo(a, 'rebonds', 'a')],
                 'T6': [win, eqel('T')], 'T8': [jo(dom[0], 'points', 'a'), jo(ext[0], 'points', 'c')]}
        if len(dom) > 1:
            types['T3'] = [jo(dom[0], 'points', 'a'), jo(dom[1], 'points', 'b')]
            types['T7'] = [win, jo(dom[0], 'points', 'a'), jo(dom[1], 'points', 'b')]
        for typ, els in types.items():
            ps = [x['p'] for x in els]
            if not all(0.02 < p < 0.98 for p in ps):
                continue
            pi = float(np.prod(ps))
            if typ in ('T4', 'T5'):
                A_, B_ = els
                ca, cb = A_['j']['cond'][A_['s']][:, A_['n'] - 1], B_['j']['cond'][B_['s']][:, B_['n'] - 1]
                lev = float(np.mean(ca * cb) / max(np.mean(ca) * np.mean(cb), 1e-12))
                pj = min(lev * pi, min(ps))
            else:
                R = np.array([[K.rho(Rc, x, z) if x is not z else 1.0 for z in els] for x in els])
                pj = K.joint_copule(R, K.phi_inv(1 - np.array(ps)), rng, 4000)
            res.setdefault(typ, {'periode_1': [], 'periode_2': []})[per].append((pj, pi, all(x['ok'] for x in els)))
    out = {}
    for typ, d in sorted(res.items()):
        r = {'periodes': {}}
        tout = d['periode_1'] + d['periode_2']
        for per, Lp in d.items():
            if Lp:
                Aa = np.array(Lp, float)
                g = K.ll(Aa[:, 1], Aa[:, 2]) - K.ll(Aa[:, 0], Aa[:, 2])
                r['periodes'][per] = {'n': len(Lp), 'gain_ll': round(float(g.mean()), 5),
                                      'erreur_type': round(float(g.std(ddof=1) / math.sqrt(len(g))), 5)}
        Aa = np.array(tout, float)
        g = K.ll(Aa[:, 1], Aa[:, 2]) - K.ll(Aa[:, 0], Aa[:, 2])
        cal, pire = K.calibration(Aa[:, 0], Aa[:, 2])
        cal_i, pire_i = K.calibration(Aa[:, 1], Aa[:, 2])
        sens = all(x['gain_ll'] > 0 for x in r['periodes'].values()) and len(r['periodes']) == 2
        r.update(n=len(tout), gain_ll=round(float(g.mean()), 5), meme_sens=sens, realise=round(100 * float(Aa[:, 2].mean()), 1),
                 annonce_lien=round(100 * float(Aa[:, 0].mean()), 1), annonce_independance=round(100 * float(Aa[:, 1].mean()), 1),
                 calibration_lien=cal, pire_ecart_lien=pire, calibration_independance=cal_i, pire_ecart_independance=pire_i,
                 lien='minutes d’abord' if typ in ('T4', 'T5') else 'copule 1141')
        r['retenu'] = bool(r['gain_ll'] >= K.GAIN_MIN and r['n'] >= K.N_MIN and sens and pire <= K.CAL_TOL)
        out[typ] = r
    ctrl = {}
    for s, (p, h) in simples.items():
        cal, pire = K.calibration(np.array(p), np.array(h))
        ctrl[s] = {'n': len(p), 'annonce': round(100 * float(np.mean(p)), 2), 'realise': round(100 * float(np.mean(h)), 2),
                   'pire_tranche': pire, 'tranches': cal}
    res_ = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
            'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'types': out,
            'libelles': K.TYPES, 'retenus': [k for k, v in out.items() if v['retenu']],
            'controle_simples_sans_filtre_minutes': ctrl, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1189 : retenus {res_['retenus'] or 'aucun'} · {res_['temps_s']} s")
    return res_


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
