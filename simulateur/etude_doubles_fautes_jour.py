#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_doubles_fautes_jour.py — les DOUBLES FAUTES du match au tennis (paquet 1202, 30/12/2026, Lucas : « on fait tout et prends le temps
qu'il faut »).

LE CONSTAT. L'étude 1199 a trouvé des « jours à aces » (un facteur commun aux deux serveurs) en WTA et en Challenger. Le
vent, la chaleur et les balles pèsent aussi sur les doubles fautes : même question, même méthode. Les % « au moins N
doubles fautes » et les doubles fautes par joueur sont tirés de la simulation (taux de double faute sur 2e balle).

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs, profils, niveau ancré, forme du jour opposée (σ du circuit), découpage : exactement l'étude 243 / 1187
(archive Sackmann, au meilleur des 3, score complet, sans abandon, un match sur PAS[circuit], deux joueurs à au moins 10
matchs d'Elo ; apprendre 2019-2022, juger 2023 → juin 2026), avec en plus la feuille de stats (doubles fautes des deux joueurs)
quand elle est complète.
Loi des doubles fautes : pour chaque nœud de forme et chaque score possible (distribution exacte), points de service de chacun =
jeux servis × points moyens d'un jeu de service à son taux (jeu décisif : moitié des points chacun), doubles fautes
attendues λ = Σ points de service × (1 − 1re balle) × taux de double faute ; nombre ~ Poisson(κ · f · λ), mélangé sur les
scores, les nœuds de forme et 5 nœuds de Gauss-Hermite du facteur f.
Tenant : κ = 1, σ = 0 (la simulation telle qu'elle est ; les jours à aces de 1199 n'y changent rien). Candidat : κ dans 0,85 → 1,30 (pas de 0,05) et σ dans 0 → 0,50
(pas de 0,05), choisis ensemble par circuit (ATP, WTA, Challenger) sur l'apprentissage (log loss des questions).
Questions : « au moins N doubles fautes dans le match » pour tous les N où le % du tenant est entre 5 et 95 %.
JUGEMENT 1 (2023 → juin 2026), par circuit : RETENU-1 si au moins 1 000 matchs ET gain de log loss par question ≥ 0,002
ET z > 2 (grappes de match) ET pire tranche de 10 points (au moins 100 questions) pas pire que celle du tenant de plus
d'un point. Retenu : les doubles fautes de la simulation du site reçoivent κ et σ de ce circuit (un facteur f
tiré par match simulé) — étape de branchement à faire dans un paquet suivant, avec un contrôle que le % de victoire
reste ancré. JUGEMENT 2 sur les matchs suivis du 01/01/2027 au
31/03/2027 (au moins 300 matchs par circuit, mêmes conditions) ; retiré s'il n'y passe pas.
Sortie : simulateur/rapport_doubles_fautes_jour.json.

BRANCHEMENT (30/12/2026, après le verdict ; la règle ci-dessus ne change pas) : dans la simulation, le taux de double
faute est multiplié par κ · f (f tiré par match simulé, générateur à part) et la 2e balle gagnée est compensée pour garder
(1 − d) · w2j : le % de points gagnés au service ne change pas, donc le match non plus (contrôle « % de victoire ancré »,
tests/test_doubles_fautes_jour_1202.py). Le tenant (sans les jours à doubles fautes) est compté dans les mêmes simulations
et gardé dans la fiche (df_plus_sans_jour) pour le jugement 2.

Usage : python simulateur/etude_doubles_fautes_jour.py /tmp/sackmann . [--entrees cache.pkl.gz] [--processus 2] [--parts dossier]
"""
import datetime as dt
import gzip
import json
import math
import os
import pickle
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_sigma_archive as ESA  # noqa: E402
import etude_conditions_du_jour as ECJ  # noqa: E402

PAQUET = 1202
SIGMA = {'ATP': 0.15, 'WTA': 0.15, 'CH': 0.22}
KAPPA = tuple(round(0.85 + 0.05 * i, 2) for i in range(10))
SIG_F = tuple(round(0.05 * i, 2) for i in range(11))
N_MAX = 60
MIN_JUGE = 1000
_ZC, _WC = ECJ._ZC, ECJ._WC
SORTIE = os.path.join(ICI, 'rapport_doubles_fautes_jour.json')


def entrees_avec_df(archive, racine, journal=True):
    """Copie exacte d'etude_sigma_archive.entrees (243), plus le total de doubles fautes du match (None sans feuille complète)."""
    import ajustement as AJ
    import donnees as DN
    import elo as E
    import etude_outsiders as EO
    import etude_signaux_reappris as ER
    import match_simule as MS
    import pronostics_du_jour as PJ
    with open(os.path.join(racine, 'simulateur', 'choix_simulation.json'), encoding='utf-8') as f:
        ch = json.load(f)
    n0, n0c = float(ch.get('n0') or AJ.N0), ch.get('n0_par_composante') or None
    amplif = PJ.charger_amplification_profils(racine) or {}
    fmt, gc = ER.pentes_en_place(racine)
    Mt = DN.charger(archive, 2018)
    Mt.sort(key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    k = E.cle
    el, bas = E.de_production(racine)

    def maj(m):
        g, p = k(m.get('nom_g')), k(m.get('nom_p'))
        if not g or not p or g == p:
            return
        if bas and m['circuit'] in ('CH', 'ITF'):
            el.presenter(g, bas)
            el.presenter(p, bas)
        el.maj(g, p, m['surface'], m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)

    for m in sorted((x for x in DN.charger(archive, 2012) if Mt and x['date'] < Mt[0]['date']),
                    key=lambda x: (x['date'], x.get('tour', 0), x.get('num', 0))):
        maj(m)
    T = sorted(dt.date(y, mo, 1) for y in range(2018, ESA.FIN.year + 1) for mo in (1, 4, 7, 10)
               if dt.date(2018, 10, 1) <= dt.date(y, mo, 1) < ESA.FIN)
    out, A, ti = [], None, -1
    for m in Mt:
        d = m['date']
        while ti + 1 < len(T) and d >= T[ti + 1]:
            ti += 1
            A = AJ.ajuster(Mt, T[ti], k, n0=n0, n0_par_composante=n0c)
            if journal:
                print(f"ajustement au {T[ti]} ({len(out)} matchs)", flush=True)
        g, p = k(m.get('nom_g')), k(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m['surface']
        if bas and c in ('CH', 'ITF'):
            el.presenter(g, bas)
            el.presenter(p, bas)
        sets = m.get('sets') or []
        if (A is not None and c in ESA.PAS and ESA.DEBUT <= d < ESA.FIN and m.get('bo') == 3 and m.get('complet') and not m.get('abandon')
                and m.get('niveau') != 'D' and 2 <= len(sets) <= 3 and sum(a > b for a, b in sets) == 2
                and int(m.get('num') or 0) % ESA.PAS[c] == 0 and el.matchs(g) >= 10 and el.matchs(p) >= 10):
            pg = EO._sg(ER.pente_du_match(m, fmt, gc) * EO._lg(el.proba(g, p, s)))
            pg = min(max(pg, 0.02), 0.98)
            cG, cP = MS.composantes_ajustees(A, g, p, c, s), MS.composantes_ajustees(A, p, g, c, s)
            if amplif.get(c):
                moy = MS.borner(A.taux('__moyen__', '__moyen__', c, s))
                cG, cP = MS.amplifier_composantes(cG, moy, amplif[c]), MS.amplifier_composantes(cP, moy, amplif[c])
            det = m.get('detail')
            ac = (det['w'][5] + det['l'][5]) if det and 'w' in det and 'l' in det else None
            out.append((d.isoformat(), c, dict(cG), dict(cP), pg, [tuple(x) for x in sets], ac))
        maj(m)
    return out


def points_jeu(p):
    """Points moyens d'un jeu de service gagné avec probabilité p au point."""
    q = 1 - p
    # P(jeu sans égalité, k points) puis égalités
    tot, pas_deuce = 0.0, 0.0
    from math import comb
    for k in (4, 5, 6):
        n_perdus = k - 4
        pk = comb(k - 1, 3) * (p ** 4 * q ** n_perdus + q ** 4 * p ** n_perdus)
        tot += k * pk
        pas_deuce += pk
    pd = 1 - pas_deuce                                   # arrivée à 3-3 (6 points joués)
    # depuis 40-40 : points jusqu'à 2 d'écart, espérance 2 / (p² + q²)
    tot += pd * (6 + 2 / (p * p + q * q))
    return tot


def lambdas(cA, cB, p_victoire, sigma):
    """[(poids, λ)] : doubles fautes attendues par (nœud de forme, score)."""
    import distribution_exacte as DE
    import match_simule as MS
    N = ECJ.noeuds(sigma, 0.0)
    la, lb = MS._lg(MS.p_service(cA)), MS._lg(MS.p_service(cB))
    dA, dB = cA.get('bp', 0.0), cB.get('bp', 0.0)
    f = lambda dd: sum(w * MS.victoire(MS._sg(la + dd + dz), MS._sg(lb - dd - dz), 2, None, dA, dB) for dz, _, w in N) - p_victoire  # noqa: E731
    dd = ECJ.ancrage(f)
    a, b = MS._sg(la + dd), MS._sg(lb - dd)
    out = []
    for dz, _, w in N:
        ca, cb = MS.ajuster(cA, MS._sg(MS._lg(a) + dz)), MS.ajuster(cB, MS._sg(MS._lg(b) - dz))
        pa, pb = MS.p_service(ca), MS.p_service(cb)
        ga, gb = points_jeu(pa), points_jeu(pb)
        ra, rb = (1 - ca['f']) * ca['d'], (1 - cb['f']) * cb['d']
        for score, pr in DE.distribution_match(pa, pb, 2, None, dA, dB).items():
            sa = sb = 0.0
            for x, y in score:
                tb = (max(x, y) == 7 and min(x, y) == 6)
                n = x + y - (1 if tb else 0)
                sa += n / 2 * ga + (6.0 if tb else 0.0)
                sb += n / 2 * gb + (6.0 if tb else 0.0)
            out.append((w * pr, sa * ra + sb * rb))
    return out


def _calcul(e):
    _, c, cG, cP, pg, sets, aces = e
    L = lambdas(cG, cP, pg, SIGMA[c])
    return (np.array([w for w, _ in L], dtype=float), np.array([l for _, l in L], dtype=float))


def queue_poisson(lam, nmax=N_MAX):
    """P(X ≥ N) pour N = 1..nmax, X ~ Poisson(λ), pour un tableau de λ : (len(lam), nmax)."""
    from math import lgamma
    lam = np.maximum(np.asarray(lam, dtype=float), 1e-12)[:, None]
    k = np.arange(nmax)[None, :]
    lg = np.array([lgamma(i + 1) for i in range(nmax)])[None, :]
    pmf = np.exp(-lam + k * np.log(lam) - lg)                  # P(X = 0..nmax-1)
    return np.clip(1 - np.cumsum(pmf, axis=1), 0.0, 1.0)      # P(X ≥ 1..nmax)


def probas(W, Lm, kappa, sig):
    """P(doubles fautes ≥ N), N = 1..N_MAX, d'un match (mélange sur scores × nœuds de forme × facteur f)."""
    fs = [(1.0, 1.0)] if sig <= 0 else [(math.exp(sig * z - sig * sig / 2), wc) for z, wc in zip(_ZC, _WC)]
    P = np.zeros(N_MAX)
    for fac, wc in fs:
        P += wc * (W[:, None] * queue_poisson(kappa * fac * Lm)).sum(axis=0)
    return np.clip(P / max(W.sum(), 1e-12), 1e-6, 1 - 1e-6)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    archive, racine = argv[1], argv[2]
    cache = argv[argv.index('--entrees') + 1] if '--entrees' in argv else None
    proc = int(argv[argv.index('--processus') + 1]) if '--processus' in argv else 2
    parts = argv[argv.index('--parts') + 1] if '--parts' in argv else None
    if cache and os.path.exists(cache):
        E = pickle.load(gzip.open(cache, 'rb'))
    else:
        E = entrees_avec_df(archive, racine)
        if cache:
            pickle.dump(E, gzip.open(cache, 'wb'))
    E = [e for e in E if e[6] is not None]
    print(f'{len(E)} matchs avec doubles fautes', flush=True)
    from multiprocessing import Pool
    R = []
    with Pool(proc) as pool:
        for i in range(0, len(E), 500):
            f = os.path.join(parts, f'part_{i:06d}.pkl') if parts else None
            if f and os.path.exists(f):
                R += pickle.load(open(f, 'rb'))
                continue
            r = pool.map(_calcul, E[i:i + 500], chunksize=10)
            if f:
                os.makedirs(parts, exist_ok=True)
                pickle.dump(r, open(f + '.tmp', 'wb'))
                os.replace(f + '.tmp', f)
            R += r
            print(f'{min(i + 500, len(E))}/{len(E)}', flush=True)
    res = juger(E, R)
    with open(SORTIE, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps({c: (v['kappa'], v['sigma_f'], v['gain'], v['z'], v['retenu']) for c, v in res['circuits'].items()}))
    return 0


def _questions(E, R, idx, kappa, sig, P0=None):
    """Pertes par question et par match : (log loss tenant, log loss candidat, p tenant, p candidat, réalisé, match)."""
    L0, L1, A0, A1, H, G = [], [], [], [], [], []
    Ns = np.arange(1, N_MAX + 1)
    for i in idx:
        W, Lm = R[i]
        p0 = P0[i] if P0 is not None else probas(W, Lm, 1.0, 0.0)
        m = (p0 >= 0.05) & (p0 <= 0.95)
        if not m.any():
            continue
        p1 = probas(W, Lm, kappa, sig)[m]
        q0 = p0[m]
        h = (E[i][6] >= Ns[m]).astype(float)
        L0.append(-(h * np.log(q0) + (1 - h) * np.log(1 - q0)))
        L1.append(-(h * np.log(p1) + (1 - h) * np.log(1 - p1)))
        A0.append(q0), A1.append(p1), H.append(h), G.append(np.full(len(h), i))
    c = lambda L: np.concatenate(L) if L else np.array([])  # noqa: E731
    return c(L0), c(L1), c(A0), c(A1), c(H), c(G)


def compresser(W, Lm, pas=0.025):
    """Les (poids, λ) d'un match regroupés par case de λ de largeur `pas` (λ moyen pondéré de la case)."""
    k = np.round(Lm / pas).astype(np.int64)
    u, inv = np.unique(k, return_inverse=True)
    w = np.bincount(inv, weights=W)
    lam = np.bincount(inv, weights=W * Lm) / np.maximum(w, 1e-300)
    return w, lam


def pire_tranche(p, h, n_min=100):
    pire = 0.0
    for t in range(10):
        m = (p >= t / 10) & ((p < (t + 1) / 10) if t < 9 else (p <= 1))
        if m.sum() >= n_min:
            pire = max(pire, abs(100 * (h[m].mean() - p[m].mean())))
    return round(pire, 2)


def juger(E, R):
    coupure = ESA.COUPURE.isoformat()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'grille': {'kappa': list(KAPPA), 'sigma_f': list(SIG_F)}, 'circuits': {}, 'retenus': {}}
    R = [compresser(W, Lm) for W, Lm in R]                   # λ regroupés au 1/40 près : même mélange, beaucoup plus vite
    P0 = {i: probas(R[i][0], R[i][1], 1.0, 0.0) for i in range(len(E))}
    for c in ('ATP', 'WTA', 'CH'):
        ia = [i for i, e in enumerate(E) if e[1] == c and e[0] < coupure]
        ij = [i for i, e in enumerate(E) if e[1] == c and e[0] >= coupure]
        if not ia or not ij:
            continue
        grille = {}
        for k in KAPPA:
            for sg in SIG_F:
                l0, l1, *_ = _questions(E, R, ia, k, sg, P0)
                grille[f'{k}|{sg}'] = round(float(l1.mean()), 6)
        kc, sc = min(((k, sg) for k in KAPPA for sg in SIG_F), key=lambda t: grille[f'{t[0]}|{t[1]}'])
        l0, l1, a0, a1, h, g = _questions(E, R, ij, kc, sc, P0)
        d = l0 - l1
        # gain par question, erreur type par grappes de match
        par = {}
        for x, gi in zip(d, g):
            par.setdefault(gi, []).append(x)
        s_m = np.array([sum(v) for v in par.values()])
        n_q = len(d)
        gain = float(d.mean()) if n_q else 0.0
        se = float(np.sqrt(len(s_m) * np.var(s_m, ddof=1)) / n_q) if len(s_m) > 1 else 0.0
        z = gain / se if se > 0 else 0.0
        v = {'matchs_apprentissage': len(ia), 'matchs_jugement': len(ij), 'questions_jugement': int(n_q),
             'kappa': kc, 'sigma_f': sc, 'gain': round(gain, 5), 'z': round(z, 1),
             'pire_tranche_tenant': pire_tranche(a0, h), 'pire_tranche_candidat': pire_tranche(a1, h),
             'biais_tenant_pts': round(100 * float(h.mean() - a0.mean()), 2), 'biais_candidat_pts': round(100 * float(h.mean() - a1.mean()), 2),
             'doubles_fautes_moyennes_reelles': round(float(np.mean([E[i][6] for i in ij])), 2)}
        v['retenu'] = bool(len(ij) >= MIN_JUGE and gain >= 0.002 and z > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1)
        res['circuits'][c] = v
        if v['retenu']:
            res['retenus'][c] = {'kappa': kc, 'sigma_f': sc}
    return res


DU_SUITE, AU_SUITE, LANCER_SUITE, MIN_SUITE = '2027-01-01', '2027-03-31', dt.date(2027, 4, 1), 300


def etude_suite(racine, juger_=True, aujourdhui=None):
    """Jugement 2 (règle) : matchs suivis du 01/01/2027 au 31/03/2027, à partir du 01/04/2027 ; tenant = « au moins N doubles
    fautes » sans les jours à doubles fautes (df_plus_sans_jour de la fiche), candidat = ce qui a été publié (df_plus)."""
    import glob as _g
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_SUITE:
        raise SystemExit('jugement prévu à partir du 2027-04-01 : rien n\'est calculé avant')
    X0 = json.load(open(SORTIE, encoding='utf-8'))
    F = {}
    for f in sorted(_g.glob(os.path.join(racine, 'simulateur', 'journal_pronostics', 'fiches', '*.json.gz'))):
        F.update(json.load(gzip.open(f, 'rt')))
    Rr = {m['uid']: m for m in json.load(open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'),
                                              encoding='utf-8'))['matchs']}
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': {}}
    for c in X0.get('retenus') or {}:
        L0, L1, A0, A1, H, G = [], [], [], [], [], []
        for uid, f in F.items():
            jour = str(f.get('debut') or '')[:10]
            if f.get('circuit') != c or not DU_SUITE <= jour <= AU_SUITE:
                continue
            d, r = f.get('dernier') or {}, (Rr.get(uid) or {}).get('reel') or {}
            p1, p0 = d.get('df_plus'), d.get('df_plus_sans_jour')
            if not p1 or not p0 or not r.get('feuille') or r.get('interrompu') or r.get('score_invalide'):
                continue
            y = sum(int(x.get('doubles_fautes') or 0) for x in r['feuille'])
            for N in range(1, min(len(p0), len(p1)) + 1):
                q0, q1 = min(max(float(p0[N - 1]), 1e-6), 1 - 1e-6), min(max(float(p1[N - 1]), 1e-6), 1 - 1e-6)
                if 0.05 <= q0 <= 0.95:
                    h = float(y >= N)
                    L0.append(-(h * math.log(q0) + (1 - h) * math.log(1 - q0)))
                    L1.append(-(h * math.log(q1) + (1 - h) * math.log(1 - q1)))
                    A0.append(q0), A1.append(q1), H.append(h), G.append(uid)
        n_m = len(set(G))
        d = np.array(L0) - np.array(L1)
        par = {}
        for x, gi in zip(d, G):
            par[gi] = par.get(gi, 0.0) + x
        sm = np.array(list(par.values()))
        gain = float(d.mean()) if len(d) else 0.0
        se = float(np.sqrt(len(sm) * np.var(sm, ddof=1)) / len(d)) if len(sm) > 1 else 0.0
        v = {'matchs': n_m, 'questions': len(d), 'gain': round(gain, 5), 'z': round(gain / se, 1) if se > 0 else 0.0,
             'pire_tranche_tenant': pire_tranche(np.array(A0), np.array(H)) if H else None,
             'pire_tranche_candidat': pire_tranche(np.array(A1), np.array(H)) if H else None}
        v['retenu'] = bool(n_m >= MIN_SUITE and gain >= 0.002 and v['z'] > 2
                           and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1)
        res['jugement_2'][c] = v
        if v['retenu']:
            res['retenus'][c] = X0['retenus'][c]
    return res


if __name__ == '__main__' and '--juger-suite' in sys.argv[1:]:
    _r = etude_suite(sys.argv[sys.argv.index('--juger-suite') + 1] if len(sys.argv) > sys.argv.index('--juger-suite') + 1 else '.')
    with open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8') as _f:
        json.dump(_r, _f, ensure_ascii=False, indent=1)
    sys.exit(0)

if __name__ == '__main__':
    sys.exit(main(sys.argv))
