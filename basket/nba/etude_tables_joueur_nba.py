#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_tables_joueur_nba.py — paquet 1168 (29/12/2026, Lucas : « Fais tout ce qu'il faut et regarde pour chaque
critère, 2 points, rebonds, etc. Mets en application les améliorations que tu as trouvées »). Les tables « au moins N »
de la fiche joueur NBA calculées POUR CHAQUE JOUEUR (volume × adresse), critère par critère. Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Suite de 1167 (3 points : précision nettement meilleure, calibration cassée par manque de recalage par seuil).
Tenant (par critère) : la table commune de la compétition, comme le site — part des matchs d'apprentissage du même décile
de valeur centrale v2 où le joueur atteint au moins N.
Candidat (par critère) : une loi binomiale négative propre au joueur, de moyenne μ et de dispersion r, puis un RECALAGE
PAR SEUIL p' = logistique(α_N + β_N · logit(p)) :
  3 points réussis : μ = c (λ3 · a3)^e, λ3 = valeur v2 des tirs à 3 points tentés, a3 = adresse du joueur à 3 points ;
  2 points réussis : μ = c (λ2 · a2)^e, λ2 = valeur v2 des tirs tentés moins celle des 3 points tentés (≥ 0), a2 = adresse
      à 2 points ;
  points : μ = c (2 λ2 a2 + 3 λ3 a3 + λL aL)^e, λL = valeur v2 des lancers francs tentés, aL = adresse aux lancers ;
  rebonds, passes : μ = c (valeur v2)^e (pas de volume naturel ; seule la forme de la loi et le recalage changent).
  Adresses : (réussis + K × adresse de la ligue) / (tentés + K), sommes avec oubli de demi-vie 40 matchs, toutes saisons,
  avant le match ; K = 100 (3 points), 150 (2 points), 50 (lancers).
  r, c, e : maximum de vraisemblance sur la grille de 1167 ; α_N, β_N : régression logistique ; tout appris sur
  l'apprentissage (2016-17 → 2019-20), puis figé.
Seuils jugés : points 10, 15, 20, 25, 30 ; 2 points 2, 4, 6, 8 ; 3 points 1, 2, 3, 4 ; rebonds 4, 6, 8, 10, 12 ; passes
2, 4, 6, 8, 10. Matchs comptés : au moins 10 minutes. Mesure : log loss moyenne sur les seuils du critère ; z par
grappes (les joueurs d'un match) ; calibration = pire tranche de 10 points d'au moins 200 cas, tous seuils réunis.
DEUX JUGEMENTS, tous deux nécessaires pour une décision définitive :
  1. Saisons 2021-22 → 2025-26, tout de suite.
  2. Matchs de saison régulière du 30/12/2026 au 28/02/2027 (pas encore joués), mode --juger-suite, à partir du
     01/03/2027 (avant : refus ; au moins 3 000 lignes).
RETENU (par critère) si, dans chacun : gain de log loss ≥ 0,002 ET z > 2 ET pire tranche pas pire que celle du tenant de
plus d'un point.
Mise en application (décision de Lucas, 29/12/2026 : « mets en application ») : un critère qui passe le jugement 1 est
branché sur le site TOUT DE SUITE, comme exception assumée ; le jugement 2 décide ensuite : s'il ne passe pas, il est
retiré (retour à la table commune), sans nouveau jugement sur ces matchs.
Sortie : basket/nba/etude_tables_joueur_nba.json (coefficients figés pour le site) ; jugement 2 :
etude_tables_joueur_suite_nba.json.

Usage : python basket/nba/etude_tables_joueur_nba.py [--juger-suite | --compter-suite]

DÉCISION DE LUCAS APRÈS LE JUGEMENT 1 (29/12/2026, hors règle, écrite ici et non dans la règle) : « on valide le 2 points »
— gain 0,00199 pour un seuil de 0,002 (calibration dans la marge). Branché comme exception assumée, avec une ligne
« 2 points » sur la fiche (la fiche n'avait que les tirs réussis 2 + 3 points). Le jugement 2 s'applique à lui comme aux
autres : s'il n'y passe pas les trois conditions, il est retiré. Les passes (calibration moins bonne) restent non branchées.

CORRECTION DU CALCUL (30/12/2026, paquet 1190, aveu) : l'ajustement logistique (Platt) pouvait diverger (coefficients
jusqu'à 1e8). Il est rendu robuste (logistique_robuste : Newton amorti, coefficients bornés, logits bornés à ±10) et
l'étude est relancée sans toucher à la règle. Le 2 points passe désormais le jugement 1 par lui-même (l'exception de
Lucas n'est plus nécessaire) ; les passes ne passent toujours pas ici (calibration).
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
import etude_joueurs_v2_nba as W  # noqa: E402

PAQUET = 1168
APPRENDRE = (2016, 2017, 2018, 2019)
JUGER = (2021, 2022, 2023, 2024, 2025)
DU, AU = '2026-12-30', '2027-02-28'
LANCER_LE = dt.date(2027, 3, 1)
SEUILS = {'points': (10, 15, 20, 25, 30), 'deux_points': (2, 4, 6, 8), 't3_reussis': (1, 2, 3, 4),
          'rebonds': (4, 6, 8, 10, 12), 'passes': (2, 4, 6, 8, 10)}
N_SITE = {'points': 45, 'deux_points': 16, 't3_reussis': 10, 'rebonds': 20, 'passes': 16}   # seuils recalés pour le site
DEC = 0.5 ** (1 / 40)
EXCEPTIONS = {'deux_points': '29/12/2026, Lucas : « on valide le 2 points » (gain 0,00199 pour 0,002)'}
BRANCHABLES = ('t3_reussis', 'deux_points')                 # ceux que le site sait calculer (volume × adresse)
CLE_SITE = {'t3_reussis': 't3_reussis', 'deux_points': 't2_reussis', 'points': 'points', 'rebonds': 'rebonds',
            'passes': 'passes'}   # clé de la fiche
ADRESSE = {'t3_reussis': 't3', 'deux_points': 'deux'}
K = {'t3': 100.0, 'deux': 150.0, 'lf': 50.0}
GR_R = (1, 1.5, 2, 3, 4, 6, 9, 15, 30, 100)
GR_CE = tuple(round(0.80 + 0.05 * i, 2) for i in range(9))
GAIN_MIN, Z_MIN, MIN_SUITE = 0.002, 2.0, 3000
SORTIE = os.path.join(ICI, 'etude_tables_joueur_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_tables_joueur_suite_nba.json')


# ------------------------------------------------------------------------------------------------ lois
def nb_au_moins(N, mu, r):
    """P(Y ≥ N), binomiale négative de moyenne mu et dispersion r."""
    mu = np.maximum(mu, 1e-9)
    p0 = (r / (r + mu)) ** r
    cum, pk, f = p0.copy(), p0.copy(), mu / (r + mu)
    for k in range(1, N):
        pk = pk * (k - 1 + r) / k * f
        cum = cum + pk
    return np.clip(1 - cum, 1e-6, 1 - 1e-6)


def ajuster(y, base):
    yi = np.minimum(np.maximum(y, 0), 80).astype(int)
    lgy1 = np.array([math.lgamma(v + 1) for v in range(81)])[yi]
    best = None
    for r in GR_R:
        lgyr = np.array([math.lgamma(v + r) for v in range(81)])[yi] - math.lgamma(r)
        for c in GR_CE:
            for e in GR_CE:
                mu = np.maximum(c * np.maximum(base, 1e-6) ** e, 1e-6)
                ll = float(np.mean(lgyr - lgy1 + r * np.log(r / (r + mu)) + yi * np.log(mu / (r + mu))))
                if best is None or ll > best[0]:
                    best = (ll, r, c, e)
    return {'r': best[1], 'c': best[2], 'e': best[3]}


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


BORNE_COEF, BORNE_LOGIT = 25.0, 10.0


def logistique_robuste(A, h, w0, tours=60, ridge=1e-4):
    """Coefficients w de h ~ logistique(A w), maximum de vraisemblance par Newton AMORTI (pas réduit tant que la
    vraisemblance ne monte pas), petite pénalité, coefficients bornés. Correction du 30/12/2026 : le Newton simple
    divergeait quand les entrées saturaient (probabilités 0 ou 1) — coefficients de l'ordre de 10^8. En cas d'échec,
    renvoie w0 (aucune correction)."""
    w0 = np.asarray(w0, float)
    w = w0.copy()

    def vr(v):
        z = np.clip(A @ v, -35, 35)
        return float(np.sum(h * z - np.log1p(np.exp(z))) - 0.5 * ridge * np.sum((v - w0) ** 2))

    f = vr(w)
    for _ in range(tours):
        z = np.clip(A @ w, -35, 35)
        q = 1 / (1 + np.exp(-z))
        g = A.T @ (h - q) - ridge * (w - w0)
        H = (A * np.maximum(q * (1 - q), 1e-12)[:, None]).T @ A + ridge * np.eye(len(w))
        try:
            d = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        pas, ok = 1.0, False
        while pas > 1e-4:
            wn = np.clip(w + pas * d, -BORNE_COEF, BORNE_COEF)
            fn = vr(wn)
            if fn >= f - 1e-12:
                ok = True
                break
            pas /= 2
        if not ok:
            break
        fin = np.max(np.abs(wn - w)) < 1e-9
        w, f = wn, fn
        if fin:
            break
    if not np.all(np.isfinite(w)) or np.max(np.abs(w)) >= BORNE_COEF - 1e-9:
        return w0
    return w


def platt(p, h, tours=60):
    """(α, β) de la régression logistique h ~ logit(p) (robuste : voir logistique_robuste)."""
    x = np.clip(logit(p), -BORNE_LOGIT, BORNE_LOGIT)
    A = np.column_stack([np.ones(len(x)), x])
    w = logistique_robuste(A, np.asarray(h, float), [0.0, 1.0], tours)
    return float(w[0]), float(w[1])


def recaler(p, a, b):
    return np.clip(1 / (1 + np.exp(-(a + b * np.clip(logit(p), -BORNE_LOGIT, BORNE_LOGIT)))), 1e-6, 1 - 1e-6)


def logloss(p, h):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(h * np.log(p) + (1 - h) * np.log(1 - p))


def calibration(P, H):
    out = []
    for t in range(10):
        m = (P >= t / 10) & ((P < (t + 1) / 10) if t < 9 else (P <= 1))
        if m.sum() >= 200:
            out.append(abs(100 * (H[m].mean() - P[m].mean())))
    return round(max(out), 2) if out else None


# ------------------------------------------------------------------------------------------------ données
def adresses(C, Z, y, kr, kt, Kp, ok_app):
    """Adresse de chaque joueur avant chaque match (passé seulement), et l'adresse de la ligue (apprentissage)."""
    A = float(y[ok_app, kr].sum() / max(y[ok_app, kt].sum(), 1.0))
    a = np.zeros(len(y))
    etat = {}
    for r in np.argsort(C['match'], kind='stable'):
        pid = C['pid'][r]
        m_, t_ = etat.get(pid, (0.0, 0.0))
        a[r] = (m_ + Kp * A) / (t_ + Kp)
        if Z['ok'][r]:
            etat[pid] = (m_ * DEC + y[r, kr], t_ * DEC + y[r, kt])
    return a, A


def preparer():
    M, P, mu_, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu_), cand)
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    X0 = W.x_minutes(Z)
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    v2 = {}
    for s in ('points', 'rebonds', 'passes', 't3_reussis', 't3_tentes', 'tirs_reussis', 'tirs_tentes', 'lf_reussis', 'lf_tentes'):
        k = W.IX[s]
        A_ = W.x_stat(Z, k, p0)
        v2[s] = np.maximum(0.0, A_ @ W.moindres_carres(A_[app], y[app, k]))
    IX = W.IX
    reel = {'points': y[:, IX['points']], 'rebonds': y[:, IX['rebonds']], 'passes': y[:, IX['passes']],
            't3_reussis': y[:, IX['t3_reussis']], 'deux_points': y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']]}
    centre = {'points': v2['points'], 'rebonds': v2['rebonds'], 'passes': v2['passes'], 't3_reussis': v2['t3_reussis'],
              'deux_points': np.maximum(0.0, v2['tirs_reussis'] - v2['t3_reussis'])}
    dix = Z['ok'] & (y[:, 0] >= 10)
    ap = app & dix
    y2 = y.copy()
    y2[:, IX['tirs_reussis']] = y[:, IX['tirs_reussis']] - y[:, IX['t3_reussis']]       # 2 points réussis
    y2[:, IX['tirs_tentes']] = y[:, IX['tirs_tentes']] - y[:, IX['t3_tentes']]          # 2 points tentés
    a3, A3 = adresses(C, Z, y, IX['t3_reussis'], IX['t3_tentes'], K['t3'], ap)
    a2, A2 = adresses(C, Z, y2, IX['tirs_reussis'], IX['tirs_tentes'], K['deux'], ap)
    aL, AL = adresses(C, Z, y, IX['lf_reussis'], IX['lf_tentes'], K['lf'], ap)
    l3, l2, lL = v2['t3_tentes'], np.maximum(0.0, v2['tirs_tentes'] - v2['t3_tentes']), v2['lf_tentes']
    base = {'t3_reussis': l3 * a3, 'deux_points': l2 * a2, 'points': 2 * l2 * a2 + 3 * l3 * a3 + lL * aL,
            'rebonds': v2['rebonds'], 'passes': v2['passes']}
    return {'M': M, 'C': C, 'sa': sa, 'dix': dix, 'ap': ap, 'reel': reel, 'centre': centre, 'base': base,
            'ligue': {'t3': round(A3, 4), 'deux': round(A2, 4), 'lf': round(AL, 4)}}


def modele(D):
    """Ce qui est appris sur l'apprentissage, par critère : loi (r, c, e) et recalage par seuil."""
    ap, out = D['ap'], {}
    for st in SEUILS:
        F = ajuster(D['reel'][st][ap], D['base'][st][ap])
        mu = F['c'] * np.maximum(D['base'][st], 1e-6) ** F['e']
        rec = {}
        for N in range(1, N_SITE[st] + 1):
            p = nb_au_moins(N, mu[ap], F['r'])
            h = (D['reel'][st][ap] >= N).astype(float)
            if 0.002 < h.mean() < 0.998:
                rec[str(N)] = [round(v, 5) for v in platt(p, h)]
        out[st] = {'loi': F, 'recalage': rec}
    return out


def juger(D, Mo, sel):
    """{critère: mesures} sur les lignes sel (au moins 10 minutes)."""
    ap, C = D['ap'], D['C']
    jg = sel & D['dix']
    R = {}
    for st, Ns in SEUILS.items():
        c, yv = D['centre'][st], D['reel'][st]
        bornes = np.unique(np.quantile(c[ap], np.linspace(0.1, 0.9, 9)))
        dk = np.searchsorted(bornes, c, side='right')
        F = Mo[st]['loi']
        mu = F['c'] * np.maximum(D['base'][st], 1e-6) ** F['e']
        L0, L1, P0, P1, HH = [], [], [], [], []
        for N in Ns:
            h = (yv >= N).astype(float)
            tab = np.array([h[ap & (dk == q)].mean() if (ap & (dk == q)).any() else h[ap].mean() for q in range(len(bornes) + 1)])
            pt = np.clip(tab[dk], 1e-6, 1 - 1e-6)
            ab = Mo[st]['recalage'].get(str(N))
            pc = recaler(nb_au_moins(N, mu, F['r']), *ab) if ab else nb_au_moins(N, mu, F['r'])
            L0.append(logloss(pt[jg], h[jg]))
            L1.append(logloss(pc[jg], h[jg]))
            P0.append(pt[jg]), P1.append(pc[jg]), HH.append(h[jg])
        if jg.sum() <= 30:
            R[st] = {'n': int(jg.sum())}
            continue
        l0, l1 = np.mean(L0, axis=0), np.mean(L1, axis=0)
        g, _, z = E.gain_grappes(l0 - l1, C['match'][jg])
        H = np.concatenate(HH)
        R[st] = {'n': int(jg.sum()), 'seuils': list(Ns), 'logloss_tenant': round(float(l0.mean()), 5),
                 'logloss_candidat': round(float(l1.mean()), 5), 'gain': round(float(g), 5), 'z': round(float(z), 1),
                 'pire_tranche_tenant': calibration(np.concatenate(P0), H), 'pire_tranche_candidat': calibration(np.concatenate(P1), H),
                 'par_seuil': {str(N): round(float(a.mean() - b.mean()), 5) for N, a, b in zip(Ns, L0, L1)}}
    return R


def passe(v, minimum=0):
    if 'gain' not in v:
        return False
    pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
    return bool(v['n'] >= minimum and v['gain'] >= GAIN_MIN and v['z'] > Z_MIN and (pt is None or pc is None or pc <= pt + 1.0))


# ------------------------------------------------------------------------------------------------ pour le site
def criteres_actifs(chemin=None, chemin_suite=None):
    """{critère: {'loi', 'recalage', 'ligue', 'K'}} des critères à brancher sur le site : passés au jugement 1 et pas
    retirés par le jugement 2 (s'il a eu lieu). Fichier absent ou illisible : {} (le site garde la table commune)."""
    try:
        with open(chemin or SORTIE, encoding='utf-8') as f:
            X = json.load(f)
    except (OSError, ValueError):
        return {}
    retires = set()
    try:
        with open(chemin_suite or SORTIE_SUITE, encoding='utf-8') as f:
            S = json.load(f)
        if S.get('juge'):
            retires = set(S.get('a_retirer') or []) | {k for k in list(X.get('passent_1') or []) + list(EXCEPTIONS)
                                                        if k not in (S.get('retenus') or [])}
    except (OSError, ValueError):
        pass
    site = X.get('site') or {}
    out = {}
    for st in BRANCHABLES:
        if (st in (X.get('passent_1') or []) or st in EXCEPTIONS) and st not in retires and st in (site.get('modele') or {}):
            out[st] = dict(site['modele'][st], ligue=site['adresse_ligue'][ADRESSE[st]], K=site['K'][ADRESSE[st]],
                           table_commune=(site.get('tables_communes') or {}).get(st))
    return out


def adresse_par_ligne(match, pid, reussis, tentes, joue, ligue, Kp):
    """Adresse de chaque ligne avant son match (oubli de demi-vie 40, rétrécie vers la ligue), même calcul que l'étude."""
    a, etat = np.zeros(len(match)), {}
    for r in np.argsort(np.asarray(match), kind='stable'):
        m_, t_ = etat.get(pid[r], (0.0, 0.0))
        a[r] = (m_ + Kp * ligue) / (t_ + Kp)
        if joue[r]:
            etat[pid[r]] = (m_ * DEC + reussis[r], t_ * DEC + tentes[r])
    return a


def table_joueur(st, A, base):
    """[P(≥1), …, P(≥N_SITE)] du joueur pour le critère st (loi figée + recalage par seuil), décroissante."""
    F = A['loi']
    mu = np.array([F['c'] * max(float(base), 1e-6) ** F['e']])
    out, prec = [], 1.0
    for N in range(1, N_SITE[st] + 1):
        p = nb_au_moins(N, mu, F['r'])
        ab = (A.get('recalage') or {}).get(str(N))
        if ab:
            p = recaler(p, *ab)
        prec = min(prec, float(p[0]))
        out.append(round(prec, 4))
    return out


Q_FOURCHETTE = 0.85      # 2 points : queues à 15 % → 84 % des matchs 2021-26 dans la fourchette (90 % : trop large, 80 % : 77 %)


def fourchette_80(table, q=Q_FOURCHETTE):
    """(bas, haut) entiers : bas = plus grand N avec P(≥N) ≥ q, haut = nombre de N avec P(≥N) > 1 − q (couverture
    mesurée par l'étude, 'fourchettes_80')."""
    return sum(1 for p in table if p >= q), sum(1 for p in table if p > 1 - q)


def etude_passee(journal=print):
    t0 = time.time()
    D = preparer()
    Mo = modele(D)
    R = juger(D, Mo, np.isin(D['sa'], JUGER))
    for v in R.values():
        v['passe_1'] = passe(v)
    communes, fourch = {}, {}
    for st in BRANCHABLES:                                   # pour le site : table commune de repli, fourchette vérifiée
        c, yv, ap = D['centre'][st], D['reel'][st], D['ap']
        bornes = np.unique(np.quantile(c[ap], np.linspace(0.1, 0.9, 9)))
        dk = np.searchsorted(bornes, c, side='right')
        qs = [q for q in range(len(bornes) + 1) if (ap & (dk == q)).any()]   # 1195 : jamais de case vide (NaN)
        communes[st] = {'centres': [round(float(c[ap & (dk == q)].mean()), 3) for q in qs],
                        'au_moins': [[round(float((yv[ap & (dk == q)] >= N).mean()), 4) for N in range(1, N_SITE[st] + 1)]
                                     for q in qs]}
        jg = np.isin(D['sa'], JUGER) & D['dix']
        F = Mo[st]['loi']
        mu = F['c'] * np.maximum(D['base'][st][jg], 1e-6) ** F['e']
        P = []
        for N in range(1, N_SITE[st] + 1):
            ab = Mo[st]['recalage'].get(str(N))
            q = nb_au_moins(N, mu, F['r'])
            P.append(recaler(q, *ab) if ab else q)
        P = np.minimum.accumulate(np.array(P), axis=0)
        bas, haut = (P >= Q_FOURCHETTE).sum(axis=0), (P > 1 - Q_FOURCHETTE).sum(axis=0)
        y_ = yv[jg]
        fourch[st] = {'couverture_80': round(float(np.mean((y_ >= bas) & (y_ <= haut))), 4), 'n': int(jg.sum())}
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': R, 'passent_1': [k for k, v in R.items() if v['passe_1']],
           'site': {'adresse_ligue': D['ligue'], 'K': K, 'demi_vie': 40, 'modele': Mo, 'tables_communes': communes,
                    'fourchettes_80': fourch}, 'temps_s': round(time.time() - t0, 1)}
    journal(f"1168 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def etude_suite(juger_, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    D = preparer()
    sel = np.array([DU <= D['M'][i]['jour'] <= AU and D['M'][i].get('type') == 'reguliere' for i in D['C']['match']], dtype=bool)
    if not juger_:
        n = int((sel & D['dix']).sum())
        journal(f'1168 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/03/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    R = juger(D, p1['site']['modele'], sel)                     # le modèle FIGÉ du jugement 1
    for st, v in R.items():
        v['passe_2'] = passe(v, MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and (st in p1.get('passent_1', []) or st in EXCEPTIONS))
    branches = [k for k in BRANCHABLES if k in p1.get('passent_1', []) or k in EXCEPTIONS]
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [k for k, v in R.items() if v.get('retenu')],
           'a_retirer': [k for k in branches if not R.get(k, {}).get('retenu')]}
    journal(f"1168 jugement 2 : retenus {res['retenus'] or 'aucun'} · à retirer {res['a_retirer'] or 'aucun'}")
    return res


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if '--juger-suite' in a:
        res, f = etude_suite(True), SORTIE_SUITE
    elif '--compter-suite' in a:
        res, f = etude_suite(False), SORTIE_SUITE
    else:
        res, f = etude_passee(), SORTIE
    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
