#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_forme_service_corrigee_par_circuit.py — LA FORME DU SERVICE CORRIGÉE, CIRCUIT PAR CIRCUIT (03/12/2026,
paquet 674, audit « circuits indépendants »).

POURQUOI. L'étude d'origine (etude_forme_service_corrigee.py, 04/11/2026) apprenait β sur les trois circuits ensemble
et décidait sur le total. La règle du projet : chaque circuit appris et jugé seul.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL. CHAQUE CIRCUIT SEUL (ATP, WTA, Challenger 'CH'), sur les mêmes
pronostics hors échantillon et le même découpage temporel que l'étude d'origine (semaine après semaine) :
  A. mécanique — la simulation rejouée avec les écarts de forme (aucun paramètre appris : le poids de la simulation
     est celui de l'algo), jugée sur les seuls matchs du circuit ;
  B. appris — z = logit p_algo + β·x, β appris sur les seules semaines PRÉCÉDENTES DE CE CIRCUIT (même Newton que
     l'origine), jugé à partir de la 4e semaine de ce circuit, sur ses seuls matchs.
  RETENU sur un circuit seulement si : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match ; plus de
  2 erreurs types ; même sens dans l'autre sens.
  ERREUR TYPE : par grappes de semaines (tous les matchs d'une semaine partagent le même β et les mêmes formes).
  AUTRE SENS : l'apprentissage semaine après semaine n'a pas deux périodes ; on coupe donc les semaines du circuit en
  deux moitiés (dans le temps). Mécanique : gain > 0 dans chacune des deux moitiés. Appris : β appris sur la 1re
  moitié jugé sur la 2e, et β appris sur la 2e jugé sur la 1re — les deux β du même signe et un gain > 0 des deux côtés.
  HONNÊTETÉ : les matchs d'avant le 04/11 ont déjà été regardés par circuit (gains publiés sans erreur type) ; ce
  rejeu n'est pas une preuve neuve sur ceux-là. L'Elo service / retour qui sert à corriger la forme reste l'outil
  commun de l'algo (η fixé ailleurs) : seul β est appris ici.
Aucune cote, aucun nom de joueur.

Usage : python simulateur/etude_forme_service_corrigee_par_circuit.py /tmp/sackmann .
Sortie : simulateur/rapport_forme_service_corrigee_par_circuit.json
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_forme_service as EF  # noqa: E402
import etude_forme_service_corrigee as EC  # noqa: E402

_lg, _sg, ll = EF._lg, EF._sg, EF.ll

PAQUET = 674
CIRCUITS = ('ATP', 'WTA', 'CH')
MIN_JUGES, MARGE, MIN_ET, SEMAINES_AVANT = 1000, 0.001, 2.0, 3
SORTIE = os.path.join(ICI, 'rapport_forme_service_corrigee_par_circuit.json')


def semaine(jour):
    return tuple(dt.date.fromisoformat(jour).isocalendar()[:2])


def beta(rows):
    """Même Newton que l'étude d'origine (25 pas, +1 au dénominateur)."""
    b = 0.0
    for _ in range(25):
        g = h = 0.0
        for r in rows:
            q = _sg(_lg(r['p']) + b * r['x'])
            g += (q - r['y']) * r['x']
            h += q * (1 - q) * r['x'] ** 2
        if h <= 0:
            break
        b -= g / (h + 1.0)
    return b


def bilan(rows, cle):
    """Gain moyen de log loss (algo − variante) et son erreur type par grappes de semaines."""
    n = len(rows)
    if not n:
        return {'matchs': 0}
    d = [ll(r['p'], r['y']) - ll(r[cle], r['y']) for r in rows]
    m = sum(d) / n
    G = {}
    for r, v in zip(rows, d):
        G[semaine(r['jour'])] = G.get(semaine(r['jour']), 0.0) + (v - m)
    k = len(G)
    et = math.sqrt(k / (k - 1) * sum(s * s for s in G.values())) / n if k > 1 else None
    et_simple = math.sqrt(sum((v - m) ** 2 for v in d) / (n - 1) / n) if n > 1 else None
    return {'matchs': n, 'semaines': k, 'log_loss_algo': round(sum(ll(r['p'], r['y']) for r in rows) / n, 5),
            'log_loss_avec_forme': round(sum(ll(r[cle], r['y']) for r in rows) / n, 5), 'gain': round(m, 5),
            'erreur_type': round(et, 5) if et else None,
            'erreur_type_sans_grappes': round(et_simple, 5) if et_simple else None,
            'erreurs_types': round(m / et, 2) if et else None}


def _moities(rows):
    S = sorted({semaine(r['jour']) for r in rows})
    coupe = S[len(S) // 2] if S else None
    return [r for r in rows if semaine(r['jour']) < coupe], [r for r in rows if semaine(r['jour']) >= coupe]


def _raisons(b, inverse_ok):
    R = []
    if b.get('matchs', 0) < MIN_JUGES:
        R.append(f"moins de {MIN_JUGES} matchs jugés ({b.get('matchs', 0)})")
    if (b.get('gain') if b.get('gain') is not None else -1) < MARGE:
        R.append('gain sous 0,001')
    if (b.get('erreurs_types') or 0) <= MIN_ET:
        R.append('gain à 2 erreurs types ou moins')
    if not inverse_ok:
        R.append("pas le même sens dans l'autre sens")
    return R


def juger_circuit(rows):
    """rows : les matchs d'UN circuit (jour, y, p, pm, x), triés par jour."""
    rows = sorted(rows, key=lambda r: r['jour'])
    A, B = _moities(rows)
    # A. mécanique
    bm, b1, b2 = bilan(rows, 'pm'), bilan(A, 'pm'), bilan(B, 'pm')
    ok = (b1.get('gain') or 0) > 0 and (b2.get('gain') or 0) > 0
    R = _raisons(bm, ok)
    mec = {'parametre_appris': None, 'jugement': bm,
           'autre_sens': {'gain_1re_moitie': b1.get('gain'), 'gain_2e_moitie': b2.get('gain'),
                          'matchs': [b1.get('matchs'), b2.get('matchs')]},
           'retenu': not R, 'raisons': R}
    # B. appris, semaine après semaine, sur les seules semaines précédentes du circuit
    S = sorted({semaine(r['jour']) for r in rows})
    J, dernier = [], None
    for i, w in enumerate(S):
        if i < SEMAINES_AVANT:
            continue
        b = beta([r for r in rows if semaine(r['jour']) < w])
        dernier = b
        for r in rows:
            if semaine(r['jour']) == w:
                J.append(dict(r, pb=_sg(_lg(r['p']) + b * r['x']), b=b))
    ba = bilan(J, 'pb')
    k1, k2 = beta(A), beta(B)
    i1 = bilan([dict(r, pb=_sg(_lg(r['p']) + k1 * r['x'])) for r in B], 'pb')
    i2 = bilan([dict(r, pb=_sg(_lg(r['p']) + k2 * r['x'])) for r in A], 'pb')
    ok = k1 * k2 > 0 and (i1.get('gain') or 0) > 0 and (i2.get('gain') or 0) > 0
    R = _raisons(ba, ok)
    app = {'beta_final': round(dernier, 4) if dernier is not None else None,
           'beta_toutes_semaines': round(beta(rows), 4) if rows else None, 'jugement': ba,
           'autre_sens': {'beta_1re_moitie': round(k1, 4), 'gain_sur_2e_moitie': i1.get('gain'),
                          'erreur_type_2e_moitie': i1.get('erreur_type'),
                          'beta_2e_moitie': round(k2, 4), 'gain_sur_1re_moitie': i2.get('gain'),
                          'erreur_type_1re_moitie': i2.get('erreur_type'),
                          'matchs': [len(A), len(B)]},
           'retenu': not R, 'raisons': R}
    return {'matchs': len(rows), 'decalage_moyen_abs': round(sum(abs(r['x']) for r in rows) / max(1, len(rows)), 4),
            'mecanique': mec, 'appris': app}


def lignes(archive, racine):
    """Mêmes lignes que l'étude d'origine (fonctions importées), une par pronostic hors échantillon."""
    import elo as E
    import elo_service_retour as SR
    import feuilles as FE
    with gzip.open(os.path.join(racine, 'simulateur', 'pronostics_hors_echantillon.jsonl.gz'), 'rt', encoding='utf-8') as f:
        L = [json.loads(l) for l in f if l.strip()]
    fiches = {r.get('id'): r for r in FE.lire(racine)}
    try:
        alias = dict(E.migrer_etat(json.load(open(os.path.join(racine, 'simulateur', 'elo_etat.json'),
                                                  encoding='utf-8'))).get('alias') or {})
    except (OSError, ValueError):
        alias = {}
    kc = lambda n: alias.get(E.cle(n), E.cle(n))
    try:
        w_sim = json.load(open(os.path.join(ICI, 'choix_simulation.json'), encoding='utf-8'))['combinaison']['poids']['simulation']
    except (OSError, ValueError, KeyError):
        w_sim = 0.2377
    FC = EC.FormeCorrigee(SR.matchs(archive, racine))
    rows = []
    for x in L:
        r = fiches.get(x.get('id'))
        if not r or x.get('gagnant') not in ('home', 'away') or x.get('p_sim') is None or x.get('p_algo') is None:
            continue
        j = dt.date.fromisoformat(x['jour'])
        sh, rh = FC.forme(kc((r.get('home') or {}).get('nom') or ''), j)
        sa, ra = FC.forme(kc((r.get('away') or {}).get('nom') or ''), j)
        dh, da = sh - ra, sa - rh
        if not (dh or da):
            continue
        ps2 = EF.p_sim_decale(x['p_sim'], x['circuit'], dh, da)
        pa2 = EF._sg(EF._lg(x['p_algo']) + w_sim * (EF._lg(ps2) - EF._lg(x['p_sim'])))
        rows.append({'jour': x['jour'], 'c': x['circuit'], 'y': int(x['gagnant'] == 'home'), 'p': x['p_algo'],
                     'pm': pa2, 'x': dh - da})
    return rows, w_sim


def main(argv):
    archive, racine = argv[1], (argv[2] if len(argv) > 2 else os.path.join(ICI, '..'))
    rows, w_sim = lignes(archive, racine)
    out = {c: juger_circuit([r for r in rows if r['c'] == c]) for c in CIRCUITS}
    for c, v in out.items():
        for nom in ('mecanique', 'appris'):
            t, b = v[nom], v[nom]['jugement']
            print(f"{c} {nom} : β {t.get('beta_final')} · jugés {b.get('matchs')} ({b.get('semaines')} sem.) · gain {b.get('gain')} ± "
                  f"{b.get('erreur_type')} ({b.get('erreurs_types')} e.t.) · autre sens {t['autre_sens']} · "
                  f"{'RETENU' if t['retenu'] else 'non retenu ' + str(t['raisons'])}")
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL. ')[1].split('Usage')[0].strip(),
           'poids_simulation': w_sim, 'periode': [min(r['jour'] for r in rows), max(r['jour'] for r in rows)],
           'resultats': out}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
