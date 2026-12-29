#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_t3_volume_nba.py — paquet 1167 (29/12/2026, Lucas : « Fais la meilleure étude possible »). Les tables
« au moins N tirs à 3 points réussis » de la fiche joueur à partir du VOLUME de tirs et de l'ADRESSE du joueur. Étude
sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Pourquoi : 1165 a montré un vrai profil par joueur ; 1166 (un écart par joueur) l'a mal suivi, surtout pour les joueurs à
valeur centrale très basse qui tirent pourtant à 3 points. Idée : la table ne regarde que la valeur centrale des réussis ;
le nombre de tirs TENTÉS et l'adresse du joueur disent la forme de la loi.
Tenant : la table de 1165 / 1166 (part des matchs d'apprentissage du même décile de valeur centrale v2 des réussis avec au
moins N réussis).
Candidat « volume × adresse » :
  λ = valeur v2 (913) des tirs à 3 points TENTÉS (minutes puis tentés, comme toutes les statistiques v2) ;
  a = adresse du joueur avant le match = (réussis + 100 × A) / (tentés + 100), sommes avec oubli de demi-vie 40 matchs,
      toutes saisons, A = adresse de la ligue sur l'apprentissage ;
  μ = c × (λ × a)^e ; réussis ~ binomiale négative de moyenne μ et de dispersion r (des tentés qui varient d'un match à
      l'autre, chacun réussi avec la probabilité a : la loi des réussis est encore une binomiale négative) ;
  r, c, e appris par maximum de vraisemblance (grille : r ∈ {1, 1,5, 2, 3, 4, 6, 9, 15, 30, 100}, c ∈ 0,80 … 1,20,
      e ∈ 0,80 … 1,20 par pas de 0,05) sur l'apprentissage, puis figés. P(au moins N) lu sur cette loi.
Information (ne décide rien) : la même loi avec μ = valeur centrale v2 des RÉUSSIS (sans le volume ni l'adresse), pour voir
ce qui vient de la forme de la loi et ce qui vient du volume et de l'adresse.
Valeurs v2 apprises sur 2016-17 → 2019-20 ; matchs comptés : au moins 10 minutes. N = 1, 2, 3. Log loss ; z par grappes.
DEUX JUGEMENTS, tous deux nécessaires :
  1. Saisons 2021-22 → 2025-26 (jamais vues par l'apprentissage), tout de suite.
  2. Matchs de saison régulière du 30/12/2026 au 31/01/2027 (pas encore joués), mode --juger-suite, à partir du 01/02/2027
     (avant : refus).
RETENU (par N) si, dans CHACUN des deux : log loss plus basse d'au moins 0,002 ET z > 2 ; pire tranche de 10 points d'au
moins 200 cas pas pire que celle du tenant de plus d'un point ; au moins 2 000 lignes dans le jugement 2.
Retenu : les tables « au moins N » des 3 points de la fiche prennent cette loi (paquet suivant). Sinon rien ne change.
Sortie : basket/nba/etude_t3_volume_nba.json (et etude_t3_volume_suite_nba.json pour le jugement 2).

Usage : python basket/nba/etude_t3_volume_nba.py [--juger-suite]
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

PAQUET = 1167
APPRENDRE = (2016, 2017, 2018, 2019)
JUGER = (2021, 2022, 2023, 2024, 2025)
DU, AU = '2026-12-30', '2027-01-31'
LANCER_LE = dt.date(2027, 2, 1)
NS = (1, 2, 3)
DEC, K_ADR = 0.5 ** (1 / 40), 100.0
GR_R = (1, 1.5, 2, 3, 4, 6, 9, 15, 30, 100)
GR_CE = tuple(round(0.80 + 0.05 * i, 2) for i in range(9))
GAIN_MIN, Z_MIN, MIN_SUITE = 0.002, 2.0, 2000
SORTIE = os.path.join(ICI, 'etude_t3_volume_nba.json')
SORTIE_SUITE = os.path.join(ICI, 'etude_t3_volume_suite_nba.json')


def nb_logpmf(y, mu, r):
    """log P(Y = y) d'une binomiale négative de moyenne mu, dispersion r (y entier ≥ 0)."""
    mu = np.maximum(mu, 1e-6)
    lg = np.vectorize(math.lgamma)
    return lg(y + r) - math.lgamma(r) - lg(y + 1) + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))


def nb_au_moins(N, mu, r):
    mu = np.maximum(mu, 1e-9)
    q = r / (r + mu)
    p0 = q ** r
    cum, pk = p0.copy(), p0.copy()
    for k in range(1, N):
        pk = pk * (k - 1 + r) / k * (mu / (r + mu))
        cum = cum + pk
    return np.clip(1 - cum, 1e-6, 1 - 1e-6)


def ajuster(y, base):
    """(r, c, e) du maximum de vraisemblance sur la grille."""
    yi = np.minimum(y, 20).astype(int)
    best = None
    lgy1 = np.array([math.lgamma(v + 1) for v in range(21)])[yi]
    for r in GR_R:
        lgyr = np.array([math.lgamma(v + r) for v in range(21)])[yi] - math.lgamma(r)
        for c in GR_CE:
            for e in GR_CE:
                mu = np.maximum(c * np.maximum(base, 1e-6) ** e, 1e-6)
                ll = float(np.mean(lgyr - lgy1 + r * np.log(r / (r + mu)) + yi * np.log(mu / (r + mu))))
                if best is None or ll > best[0]:
                    best = (ll, r, c, e)
    return {'r': best[1], 'c': best[2], 'e': best[3], 'logvrais_moy': round(best[0], 5)}


def logloss(p, h):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(h * np.log(p) + (1 - h) * np.log(1 - p))


def calibration(p, h):
    out = []
    for t in range(10):
        m = (p >= t / 10) & ((p < (t + 1) / 10) if t < 9 else (p <= 1))
        if m.sum() >= 200:
            out.append(abs(100 * (h[m].mean() - p[m].mean())))
    return round(max(out), 2) if out else None


def calcul(sel_juge):
    M, P, mu_, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu_), cand)
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    X0 = W.x_minutes(Z)
    p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
    kr, kt = W.IX['t3_reussis'], W.IX['t3_tentes']
    Ar, At = W.x_stat(Z, kr, p0), W.x_stat(Z, kt, p0)
    c_r = np.maximum(0.0, Ar @ W.moindres_carres(Ar[app], y[app, kr]))
    lam = np.maximum(0.0, At @ W.moindres_carres(At[app], y[app, kt]))
    dix = Z['ok'] & (y[:, 0] >= 10)
    ap = app & dix
    A_lig = float(y[ap, kr].sum() / max(y[ap, kt].sum(), 1.0))
    adr = np.zeros(len(sa))
    etat = {}
    for r in np.argsort(C['match'], kind='stable'):               # l'adresse avant le match, passé seulement
        pid = C['pid'][r]
        m_, t_ = etat.get(pid, (0.0, 0.0))
        adr[r] = (m_ + K_ADR * A_lig) / (t_ + K_ADR)
        if Z['ok'][r]:
            etat[pid] = (m_ * DEC + y[r, kr], t_ * DEC + y[r, kt])
    base_vol, base_ctr = lam * adr, c_r
    F_vol, F_ctr = ajuster(y[ap, kr], base_vol[ap]), ajuster(y[ap, kr], base_ctr[ap])
    mu_vol = F_vol['c'] * np.maximum(base_vol, 1e-6) ** F_vol['e']
    mu_ctr = F_ctr['c'] * np.maximum(base_ctr, 1e-6) ** F_ctr['e']
    bornes = np.unique(np.quantile(c_r[ap], np.linspace(0.1, 0.9, 9)))
    dk = np.searchsorted(bornes, c_r, side='right')
    jg = sel_juge(M, C, sa) & dix
    out = {'ajustement': {'volume_adresse': F_vol, 'centre_seul': F_ctr, 'adresse_ligue': round(A_lig, 4)}, 'N': {}}
    for N in NS:
        h = (y[:, kr] >= N).astype(float)
        tab = np.array([h[ap & (dk == q)].mean() if (ap & (dk == q)).any() else h[ap].mean() for q in range(len(bornes) + 1)])
        p_t = np.clip(tab[dk], 1e-6, 1 - 1e-6)
        p_v = nb_au_moins(N, mu_vol, F_vol['r'])
        p_c = nb_au_moins(N, mu_ctr, F_ctr['r'])
        if jg.sum() <= 30:
            out['N'][str(N)] = {'n': int(jg.sum())}
            continue
        l_t, l_v, l_c = logloss(p_t[jg], h[jg]), logloss(p_v[jg], h[jg]), logloss(p_c[jg], h[jg])
        g, _, z = E.gain_grappes(l_t - l_v, C['match'][jg])
        gc, _, zc = E.gain_grappes(l_t - l_c, C['match'][jg])
        out['N'][str(N)] = {'n': int(jg.sum()), 'logloss_tenant': round(float(l_t.mean()), 5),
                            'logloss_volume_adresse': round(float(l_v.mean()), 5), 'gain': round(float(g), 5), 'z': round(float(z), 1),
                            'pire_tranche_tenant': calibration(p_t[jg], h[jg]), 'pire_tranche_candidat': calibration(p_v[jg], h[jg]),
                            'info_centre_seul': {'logloss': round(float(l_c.mean()), 5), 'gain': round(float(gc), 5), 'z': round(float(zc), 1),
                                                 'pire_tranche': calibration(p_c[jg], h[jg])}}
    return out


def passe(v, minimum=0):
    if 'gain' not in v:
        return False
    pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
    return bool(v['n'] >= minimum and v['gain'] >= GAIN_MIN and v['z'] > Z_MIN and (pt is None or pc is None or pc <= pt + 1.0))


def etude_passee(journal=print):
    t0 = time.time()
    R = calcul(lambda M, C, sa: np.isin(sa, JUGER))
    for v in R['N'].values():
        v['passe_1'] = passe(v)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'jugement_1': R,
           'passent_1': [n for n, v in R['N'].items() if v['passe_1']], 'temps_s': round(time.time() - t0, 1)}
    journal(f"1167 jugement 1 : passent {res['passent_1'] or 'aucun'} · {res['temps_s']} s")
    return res


def etude_suite(juger, aujourdhui=None, journal=print):
    aujourdhui = aujourdhui or dt.date.today()
    if juger and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')

    def sel(M, C, sa):
        return np.array([DU <= M[i]['jour'] <= AU and M[i].get('type') == 'reguliere' for i in C['match']], dtype=bool)
    if not juger:
        M, P, _, _ = W.charger_tout()
        C = E.passe_joueurs(M, P)
        n = int(sel(M, C, None).sum())
        journal(f'1167 jugement 2 : {n} lignes à ce jour, jugement à partir du 01/02/2027')
        return {'paquet': PAQUET, 'juge': False, 'lignes_a_ce_jour': n}
    p1 = json.load(open(SORTIE, encoding='utf-8'))
    R = calcul(sel)
    for n, v in R['N'].items():
        v['passe_2'] = passe(v, MIN_SUITE)
        v['retenu'] = bool(v['passe_2'] and n in p1.get('passent_1', []))
    res = {'paquet': PAQUET, 'juge': True, 'jugement_2': R, 'retenus': [n for n, v in R['N'].items() if v.get('retenu')]}
    journal(f"1167 jugement 2 : retenus {res['retenus'] or 'aucun'}")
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
