#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_elo_sr_par_circuit.py — L'ELO SERVICE / RETOUR, REJOUÉ CIRCUIT PAR CIRCUIT (03/12/2026, paquet 667, Lucas :
« Fais le 3 », après l'audit « circuits indépendants »).

POURQUOI. L'étude du 04/11 (etude_elo_service_retour.py) a choisi η sur la log loss des TROIS circuits réunis (archive
2023–2024), appris β = 0,284 sur les trois circuits réunis (semaines précédentes) et jugé « positif » sur le total.
Le signal est en place en Challenger depuis le 23/11 (règle cumulée) avec ce β commun ; en direct depuis : −0,0056 ± 0,0044
sur 220 matchs. La règle du projet : chaque circuit appris ET jugé seul.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée. CHAQUE CIRCUIT SEUL :
  1. η de ce circuit : grille {0,001 ; 0,0015 ; 0,002 ; 0,003 ; 0,004}, meilleure log loss du vainqueur sur les
     matchs de CE circuit de l'archive 2023–2024 (notes d'avant chaque jour, les deux joueurs à 5 matchs ou plus) —
     jamais les matchs jugés.
  2. Les pronostics hors échantillon (simulateur/pronostics_hors_echantillon.jsonl.gz, 27/07 → 29/11/2026) de CE
     circuit : z = logit p_algo + β · (logit p_sr − logit p_algo) si les deux joueurs ont 5 matchs ou plus dans l'Elo
     service / retour ; β ∈ [0 ; 1] appris sur les semaines PRÉCÉDENTES de CE circuit seulement (dès la 4e semaine et
     100 matchs connus) ; chaque semaine jugée avec le β appris avant elle.
  3. RETENU sur ce circuit seulement si, sur ses matchs jugés : au moins 1 000 matchs ; gain de log loss ≥ 0,001 par
     match ; plus de 2 erreurs types.
  Publié à côté : le β commun en place (0,284) rejugé sur chaque circuit, et le bilan en direct depuis l'adoption
  (fantomes_circuits.json). Rien ne change dans l'algo par ce paquet : la décision (garder, régler ou retirer le signal
  en Challenger) revient à Lucas.
Aucune cote, aucun nom.

Usage : python simulateur/etude_elo_sr_par_circuit.py /tmp/sackmann .
Sortie : simulateur/rapport_elo_sr_par_circuit.json
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 667
CIRCUITS = ('ATP', 'WTA', 'CH')
GRILLE_ETA = (0.001, 0.0015, 0.002, 0.003, 0.004)
BETA_EN_PLACE, ETA_EN_PLACE = 0.284, 0.0015
MIN_MATCHS, MIN_JUGES, MARGE, ERREURS_TYPES = 5, 1000, 0.001, 2.0
SORTIE = os.path.join(ICI, 'rapport_elo_sr_par_circuit.json')


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def ll(p, y):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if y else 1 - p)


def log_loss_par_circuit(M, eta, debut, fin):
    """{circuit: (log loss du vainqueur, matchs)} sur [debut, fin[ — UN rejeu, notes mises à jour sur tout, score par circuit."""
    import elo_service_retour as SR
    el, jour, attente = SR.EloSR(eta), None, []
    tot = {c: [0.0, 0] for c in CIRCUITS}
    for x in M:
        d, _, _, g, p, c, s, st = x
        if d >= fin:
            break
        if d != jour:
            for y in attente:
                el.maj(*y)
            attente, jour = [], d
        if debut <= d and c in tot and el.connu(g) >= MIN_MATCHS and el.connu(p) >= MIN_MATCHS:
            q = min(max(el.proba(g, p, c, s, 2), 1e-6), 1 - 1e-6)
            tot[c][0] -= math.log(q)
            tot[c][1] += 1
        attente.append((g, p, c, s, st))
    return {c: (round(t / max(n, 1), 5), n) for c, (t, n) in tot.items()}


def apprendre_beta(R):
    import etude_elo_service_retour as ESR
    return ESR.apprendre_beta(R)


def juger_circuit(rows):
    """rows d'UN circuit (triés par jour) : β appris sur les semaines précédentes de ce circuit ; bilan jugé."""
    sem = lambda d: dt.date.fromisoformat(d).isocalendar()[:2]          # noqa: E731
    semaines = sorted({sem(r['jour']) for r in rows})
    for i, w in enumerate(semaines):
        avant = [r for r in rows if sem(r['jour']) < w and r['connu']]
        b = apprendre_beta(avant) if i >= 3 and len(avant) >= 100 else None
        for r in rows:
            if sem(r['jour']) == w:
                r['b'] = b
                r['p2'] = _sg(_lg(r['p']) + b * (_lg(r['psr']) - _lg(r['p']))) if (b is not None and r['connu']) else r['p']
                r['p_commun'] = (_sg(_lg(r['p']) + BETA_EN_PLACE * (_lg(r['psr_commun']) - _lg(r['p'])))
                                 if r['connu_commun'] else r['p'])
    J = [r for r in rows if r.get('b') is not None]
    if not J:
        return {'juges': 0, 'retenu': False, 'raisons': ['aucune semaine jugée']}

    def bilan(cle):
        v = [ll(r['p'], r['y']) - ll(r[cle], r['y']) for r in J]
        n = len(v)
        g = sum(v) / n
        et = math.sqrt(sum((a - g) ** 2 for a in v) / max(n - 1, 1)) / math.sqrt(n)
        return round(g, 5), round(et, 5)
    g, et = bilan('p2')
    gc, etc = bilan('p_commun')
    raisons = []
    if len(J) < MIN_JUGES:
        raisons.append(f'moins de {MIN_JUGES} matchs jugés ({len(J)})')
    if g < MARGE:
        raisons.append('gain sous 0,001')
    if not et or g <= ERREURS_TYPES * et:
        raisons.append('gain à 2 erreurs types ou moins')
    return {'juges': len(J), 'connus': sum(1 for r in J if r['connu']), 'beta_final': round(J[-1]['b'], 3),
            'betas_semaines': sorted({round(r['b'], 3) for r in J}),
            'gain': g, 'erreur_type': et, 'retenu': not raisons, 'raisons': raisons,
            'en_place_beta_commun_eta_commun': {'gain': gc, 'erreur_type': etc}}


def bilan_direct(racine):
    try:
        with open(os.path.join(racine, 'simulateur', 'fantomes_circuits.json'), encoding='utf-8') as f:
            sem = json.load(f).get('semaine') or {}
    except (OSError, ValueError):
        return {}
    return {c: {k: (sem.get(f'elo_service_retour|{c}') or {}).get(k) for k in ('matchs_total', 'gain_total', 'erreur_type_total')}
            for c in CIRCUITS}


def main(argv):
    import elo as E
    import elo_service_retour as SR
    import etude_elo_service_retour as ESR
    import feuilles as FE
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    M = SR.matchs(archive, racine)
    # 1. η par circuit (archive 2023–2024)
    grille = {eta: log_loss_par_circuit(M, eta, dt.date(2023, 1, 1), dt.date(2025, 1, 1)) for eta in GRILLE_ETA}
    eta_c = {c: min(GRILLE_ETA, key=lambda e: (grille[e][c][0], e)) for c in CIRCUITS}
    print('η par circuit (log loss 2023–2024) :')
    for c in CIRCUITS:
        print(f"  {c:3s} " + ' · '.join(f"{e}: {grille[e][c][0]} (n={grille[e][c][1]})" for e in GRILLE_ETA) + f"  → η = {eta_c[c]}")
    # 2. pronostics hors échantillon
    with gzip.open(os.path.join(racine, 'simulateur', 'pronostics_hors_echantillon.jsonl.gz'), 'rt', encoding='utf-8') as f:
        L = [json.loads(l) for l in f if l.strip()]
    fiches = {r.get('id'): r for r in FE.lire(racine)}
    for r in FE.lire_archive(racine):
        fiches.setdefault(r.get('id'), r)
    try:
        alias = dict(E.migrer_etat(json.load(open(os.path.join(racine, 'simulateur', 'elo_etat.json'),
                                                  encoding='utf-8'))).get('alias') or {})
    except (OSError, ValueError):
        alias = {}
    k = lambda n: alias.get(E.cle(n), E.cle(n))                         # noqa: E731
    rows, req = [], []
    for x in L:
        r = fiches.get(x.get('id'))
        if not r or x.get('p_algo') is None or x.get('gagnant') not in ('home', 'away') or x.get('circuit') not in CIRCUITS:
            continue
        h, a = k((r.get('home') or {}).get('nom') or ''), k((r.get('away') or {}).get('nom') or '')
        sg = 3 if r.get('meilleur_des') == 5 else 2
        req.append((dt.date.fromisoformat(x['jour']), h, a, x['circuit'], ESR.surface(r.get('surface')), sg, x['id']))
        rows.append({'id': x['id'], 'jour': x['jour'], 'c': x['circuit'], 'y': int(x['gagnant'] == 'home'), 'p': float(x['p_algo'])})
    rep_commun = SR.rejouer(M, req, ETA_EN_PLACE)
    rep = {e: SR.rejouer(M, [q for q in req], e) for e in sorted(set(eta_c.values()))}
    out = {}
    for c in CIRCUITS:
        R = sorted([dict(r) for r in rows if r['c'] == c], key=lambda r: r['jour'])
        for r in R:
            psr, na, nb = rep[eta_c[c]][r['id']]
            r['psr'], r['connu'] = psr, (na >= MIN_MATCHS and nb >= MIN_MATCHS)
            psc, nac, nbc = rep_commun[r['id']]
            r['psr_commun'], r['connu_commun'] = psc, (nac >= MIN_MATCHS and nbc >= MIN_MATCHS)
        v = juger_circuit(R)
        v['eta'] = eta_c[c]
        v['matchs'] = len(R)
        out[c] = v
    direct = bilan_direct(racine)
    print('Jugement, chaque circuit seul (β appris sur les semaines précédentes de ce circuit) :')
    for c, v in out.items():
        print(f"  {c:3s} η = {v.get('eta')} · jugés {v['juges']} · β final {v.get('beta_final')} · gain {v.get('gain')} ± "
              f"{v.get('erreur_type')} · {'RETENU' if v['retenu'] else 'non retenu ' + str(v['raisons'])}")
        ec = v.get('en_place_beta_commun_eta_commun') or {}
        print(f"      en place (β 0,284 et η 0,0015 communs) rejugé ici : gain {ec.get('gain')} ± {ec.get('erreur_type')} · "
              f"en direct depuis l'adoption : {direct.get(c)}")
    verdict = {c: ('retenu' if v['retenu'] else 'non retenu') for c, v in out.items()}
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo par ce paquet",
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'grille_eta': {str(e): v for e, v in grille.items()}, 'eta_par_circuit': eta_c,
           'resultats': out, 'direct_depuis_adoption': direct, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
