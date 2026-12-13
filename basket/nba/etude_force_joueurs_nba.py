#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_force_joueurs_nba.py — paquet 914 (13/12/2026, Lucas : « fais le » — se servir des projections des
joueurs (913) pour améliorer le % du vainqueur NBA). Étude sportive seulement : feuilles de stats, résultats, rapports
officiels des blessures.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le % étudié est celui que le site affiche : le rejeu « avec absences » quand le rapport a servi, sinon « vivant »
(modele_nba, réglages actuels). Il connaît déjà les absents du rapport (minutes, production, plus-minus perdus).

Une seule idée : l'écart que donnent les JOUEURS. Pour chaque équipe, les présents « comme sur le site » = les joueurs
de ses 5 dernières feuilles, toujours dans l'équipe, moins les « Out » et « Doubtful » du rapport officiel du jour
quand il existe (sinon la rotation entière). Pour chaque présent : ses points et ses minutes attendus par le modèle
joueurs v2 (913, coefficients figés), calculés avec ces présents. Points de l'équipe = somme des points des présents
ramenée à 240 minutes (× 240 / somme des minutes attendues). Signal x = (points dom − points ext) − écart attendu par
le % affiché. Correction : p' = logistique(logit(p) + b × x / 10), un seul coefficient b.
  APPRENDRE b sur 2021-22 → 2022-23 (les rapports n'existent que depuis 2021-22) ; JUGER UNE SEULE FOIS sur
  2023-24 → 2025-26 ; 2026-27 (en cours) jamais jugée, en information. Matchs sans feuille exploitable : x = 0.
  RETENU si, sur la période jugée : ≥ 1 000 matchs ; log loss plus bas d'au moins 0,001 ; gain dans le même sens sur
  l'apprentissage ; ET la calibration vue du domicile n'est pas pire (pire tranche d'au moins 200 matchs, 911).
  Retenu : le site applique la correction aux matchs à venir (et rejoués) ; le suivi « depuis le lancement » la juge.
Sortie : basket/nba/etude_force_joueurs_nba.json.

Usage : python basket/nba/etude_force_joueurs_nba.py [dossier brut] [dossier blessures]
"""
import collections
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
import etude_calibration_nba as K  # noqa: E402

PAQUET = 914
APPRENDRE, JUGER, INFO = (2021, 2022), (2023, 2024, 2025), (2026,)
ROTATION_N = 5
SORTIE = os.path.join(ICI, 'etude_force_joueurs_nba.json')
HORS = ('Out', 'Doubtful')


def presents_comme_le_site(M, R):
    """{(indice, équipe): [pid]} — joueurs des ROTATION_N dernières feuilles de l'équipe (dernier maillot = l'équipe),
    moins les Out / Doubtful du rapport du jour (clé de nom → id d'après les feuilles ANTÉRIEURES)."""
    cle, derniers, maillot, out = {}, collections.defaultdict(list), {}, {}
    for i, m in enumerate(M):
        if m.get('exploitable'):
            for code in (m['dom'], m['ext']):
                rot = [p for p in dict.fromkeys(p for L in derniers[code][-ROTATION_N:] for p in L) if maillot.get(p) == code]
                lig = [x for x in ((R.get(m['jour']) or {}).get('lignes') or []) if x[0] == m['jour'] and x[1] == code]
                hors = {cle.get((code, x[3])) for x in lig if x[4] in HORS}
                out[(i, code)] = [p for p in rot if p not in hors]
            for code in (m['dom'], m['ext']):
                derniers[code].append([j[0] for j in m['joueurs'][code]])
                for j in m['joueurs'][code]:
                    cle[(code, E.cle_nom(j[1]))] = j[0]
                    maillot[j[0]] = code
    return out


def passe_presents(M, P, presents):
    """Comme etude_nba.passe_joueurs, mais une ligne pour chaque PRÉSENT annoncé (presents[(i, équipe)]) qui a un passé,
    joué ou non : de quoi calculer le candidat 795 et le témoin. L'état n'apprend que des feuilles réelles."""
    H, Hm, S = len(E.DEMI_VIES_TAUX), len(E.DEMI_VIES_MIN), E.S
    dec = np.array([0.5 ** (1.0 / h) for h in E.DEMI_VIES_TAUX])
    decm = np.array([0.5 ** (1.0 / h) for h in E.DEMI_VIES_MIN])
    rows = {k: [] for k in ('match', 'camp', 'temoin', 'num', 'den', 'minutes', 'ctx', 'ligue')}
    pids = []
    Et = {}
    Lnum, Lden = np.zeros(S), np.zeros(3)
    for i, m in enumerate(M):
        if not m['exploitable']:
            continue
        ry_att, ry = P['rythme'][i] / 100.0, m['rythme'] / 100.0
        lig = P['ligue'][i]
        prior = (Lnum[None, :] / Lden[:, None]) if Lden[0] > 0 else None
        maj = []
        for camp, code, score in ((0, m['dom'], m['pd']), (1, m['ext'], m['pe'])):
            eff_att = (P['eff_dom'][i] if camp == 0 else P['eff_ext'][i]) / lig
            eff = (100.0 * score / m['poss']) / lig
            fac_att = (1.0, ry_att, ry_att * eff_att)
            for pid in presents.get((i, code), ()):
                e = Et.get(pid)
                if e is None or prior is None:
                    continue
                if e['saison'] != m['saison']:
                    n_, prec = 0, (e['som'] / e['n'] if (e['n'] and e['saison'] == m['saison'] - 1) else None)
                    tem = prec
                else:
                    n_, tem = e['n'], (e['som'] / e['n'] if e['n'] else e['prec'])
                if tem is None:
                    continue
                rows['match'].append(i)
                rows['camp'].append(camp)
                rows['temoin'].append(tem)
                rows['num'].append(e['num'])
                rows['den'].append(e['den'])
                rows['minutes'].append(e['mn'] / e['mw'])
                rows['ctx'].append(fac_att)
                rows['ligue'].append(prior)
                pids.append(pid)
            fac = np.array((1.0, ry, ry * eff))
            for j in m['joueurs'][code]:
                x = np.array([j[c] for c in E.COL_STATS], dtype=float)
                maj.append((j[0], x, fac))
                Lnum += x
                Lden += x[0] * fac
        for pid, x, fac in maj:
            e = Et.get(pid)
            if e is not None and e['saison'] != m['saison']:
                e['prec'] = e['som'] / e['n'] if (e['n'] and e['saison'] == m['saison'] - 1) else None
                e['saison'], e['n'], e['som'] = m['saison'], 0, np.zeros(S)
            if e is None:
                e = Et[pid] = {'saison': m['saison'], 'n': 0, 'som': np.zeros(S), 'prec': None, 'num': np.zeros((H, S)),
                               'den': np.zeros((H, 3)), 'mn': np.zeros(Hm), 'mw': np.zeros(Hm)}
            e['n'] += 1
            e['som'] = e['som'] + x
            e['num'] = e['num'] * dec[:, None] + x[None, :]
            e['den'] = e['den'] * dec[:, None] + (x[0] * fac)[None, :]
            e['mn'] = e['mn'] * decm + x[0]
            e['mw'] = e['mw'] * decm + 1.0
        Lnum *= 0.999
        Lden *= 0.999
    C = {'match': np.array(rows['match'], dtype=np.int32), 'camp': np.array(rows['camp'], dtype=np.int8),
         'temoin': np.array(rows['temoin'], dtype=np.float32).reshape(-1, S),
         'num': np.array(rows['num'], dtype=np.float32).reshape(-1, H, S),
         'den': np.array(rows['den'], dtype=np.float32).reshape(-1, H, 3),
         'minutes': np.array(rows['minutes'], dtype=np.float32).reshape(-1, Hm),
         'ctx': np.array(rows['ctx'], dtype=np.float32).reshape(-1, 3),
         'ligue': np.array(rows['ligue'], dtype=np.float32).reshape(-1, 3, S), 'pid': pids}
    return C


def points_equipes(M, C, v2):
    """{indice: (points dom, points ext)} ramenés à 240 minutes, pour les matchs où les deux équipes ont des présents."""
    som = collections.defaultdict(lambda: np.zeros(2))
    ip, im = W.IX['points'], W.IX['minutes']
    for r in range(len(C['match'])):
        som[(int(C['match'][r]), int(C['camp'][r]))] += (v2[r, ip], v2[r, im])
    out = {}
    for i in {k[0] for k in som}:
        a, b = som.get((i, 0)), som.get((i, 1))
        if a is None or b is None or a[1] < 100 or b[1] < 100:
            continue
        out[i] = (a[0] * 240.0 / a[1], b[0] * 240.0 / b[1])
    return out


def signal(M, P, mu_model, R, coefs, J795):
    pres = presents_comme_le_site(M, R)
    C = passe_presents(M, P, pres)
    cand = E.previsions_joueurs(C, J795['reglages'])
    mu795 = E.ecart_attendu(P, J795_repos(), M)
    Fv = W.passe_v2(M, P, mu795, presents=lambda i, code: pres.get((i, code)))
    Z = W.matrices(C, Fv, cand)
    v2 = W.predire(Z, coefs)
    pts = points_equipes(M, C, v2)
    x = np.zeros(len(M))
    for i, (a, b) in pts.items():
        x[i] = (a - b) - mu_model[i]
    return x, pts


def J795_repos():
    with open(os.path.join(ICI, 'etude_nba.json'), encoding='utf-8') as f:
        return json.load(f)['equipes']['candidat']['reglages']['repos_points']


def corriger(p, x, b):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return 1.0 / (1.0 + np.exp(-(np.log(p / (1 - p)) + b * np.asarray(x) / 10.0)))


def etude(brut=E.BRUT, blessures=E.BLESSURES, journal=print):
    import fantome_nba as F
    t0 = time.time()
    M, P, _, J795 = W.charger_tout(brut)
    R = F.charger_rapports(blessures, M, '2099-01-01')
    X = F.rejouer_tout(M, R)
    (Pv, _), (Pa, _) = X['vivant'], X['absences']
    p = np.where(Pa['rapport'], Pa['p'], Pv['p'])
    mu_model = np.where(Pa['rapport'], Pa['mu'], Pv['mu'])
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        coefs = json.load(f)['coefficients']
    x, pts = signal(M, P, mu_model, R, coefs, J795)
    journal(f'signal calculé ({time.time() - t0:.0f} s), {len(pts)} matchs avec présents')
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    sa = np.array([m['saison'] for m in M])
    ok = np.array([m['pd'] != m['pe'] for m in M])
    app, jg, inf = ok & np.isin(sa, APPRENDRE), ok & np.isin(sa, JUGER), ok & np.isin(sa, INFO)
    b = E.pente_decalage(p[app], x[app] / 10.0, y[app])
    q = corriger(p, x, b)

    def m_(ou, pp):
        return K.mesures([float(v) for v in pp[ou]], [int(v) for v in y[ou]])
    a0, a1 = m_(app, p), m_(app, q)
    j0, j1 = m_(jg, p), m_(jg, q)
    d = E.log_loss(p[jg], y[jg]) - E.log_loss(q[jg], y[jg])
    g, e, z = E.gain_z(d)
    gain_j = round(j0['log_loss'] - j1['log_loss'], 5)
    gain_a = round(a0['log_loss'] - a1['log_loss'], 5)
    retenu = bool(j0['n'] >= K.MIN_MATCHS and gain_j >= K.MIN_GAIN and gain_a > 0
                  and j1['pire_ecart_tranche_pts'] <= j0['pire_ecart_tranche_pts'])
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Usage :')[0].rstrip(), 'b': round(b, 5),
           'signal': {'matchs_avec_presents': len(pts), 'ecart_type_juge': round(float(np.std(x[jg])), 2),
                      'moyenne_juge': round(float(np.mean(x[jg])), 2)},
           'apprentissage': {'avant': a0, 'apres': a1, 'gain_log_loss': gain_a},
           'juge': {'saisons': list(JUGER), 'avant': j0, 'apres': j1, 'gain_log_loss': gain_j,
                    'erreur_type': round(e, 5), 'z': round(z, 1)},
           'verdict': {'retenu': retenu}}
    if inf.any():
        res['info_2026_27_jamais_jugee'] = {'avant': m_(inf, p), 'apres': m_(inf, q)}
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    res = etude(*(argv[:2] or []))
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    j = res['juge']
    print(f"914 : b = {res['b']} · jugé {j['avant']['n']} matchs : log loss {j['avant']['log_loss']} → {j['apres']['log_loss']} "
          f"(gain {j['gain_log_loss']}, z {j['z']}) · apprentissage {res['apprentissage']['gain_log_loss']} · pire tranche "
          f"{j['avant']['pire_ecart_tranche_pts']} → {j['apres']['pire_ecart_tranche_pts']} · RETENU : {res['verdict']['retenu']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
