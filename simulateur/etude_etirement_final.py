#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_etirement_final.py — paquet 1217 (30/12/2026, Lucas : « continue les études »). L'audit 1216 montre le % final de
l'algo un peu trop PRUDENT hors échantillon : les favoris gagnent 66,9 % des matchs pour 65,3 % annoncés (7 747 matchs,
z 2,9 ; Challenger z 2,3, WTA z 2,1). Un mélange de deux % (simulation et Elo) tire mécaniquement vers 50 %. Faut-il
étirer le % final ?

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Matchs : pronostics_hors_echantillon.jsonl.gz, ceux avec un % de l'algo (p_algo). Candidat, par circuit (ATP, WTA,
Challenger) : p' = 1 / (1 + exp(−α · logit p_algo)). α appris sur les matchs joués avant le 15/10/2026 (meilleure log loss,
grille 0,90 → 1,40, pas de 0,02 ; à égalité, le plus proche de 1). JUGEMENT 1 sur les matchs du 15/10/2026 et après :
RETENU-1 si au moins 500 matchs ET gain de log loss ≥ 0,002 ET z > 2 (match par match) ET pire tranche de 10 points
(au moins 30 matchs) pas pire que celle du tenant de plus d'un point. Retenu : α appliqué au % final publié du circuit.
JUGEMENT 2 : matchs du 01/01 au 31/03/2027 du même fichier, à partir du 01/04/2027 ; mêmes critères (au moins 300 matchs).
Sortie : simulateur/rapport_etirement_final.json.
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
PAQUET = 1217
SORTIE = os.path.join(ICI, 'rapport_etirement_final.json')
EXPORT = os.path.join(ICI, 'pronostics_hors_echantillon.jsonl.gz')
COUPURE = '2026-10-15'
GRILLE = [round(0.90 + 0.02 * i, 2) for i in range(26)]
DU, AU, LANCER_LE = '2027-01-01', '2027-03-31', dt.date(2027, 4, 1)


def etirer(p, a):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return 1 / (1 + math.exp(-a * math.log(p / (1 - p))))


def ll(p, y):
    p = min(max(p, 1e-12), 1 - 1e-12)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def pire_tranche(P):
    """Plus grand |annoncé − réel| (points) par tranche de 10 points du % du favori, tranches d'au moins 30 matchs."""
    B = {}
    for p, y in P:
        f, yf = (p, y) if p >= 0.5 else (1 - p, 1 - y)
        B.setdefault(min(int(f * 10), 9), []).append((f, yf))
    w = [abs(100 * (sum(f for f, _ in L) - sum(v for _, v in L)) / len(L)) for L in B.values() if len(L) >= 30]
    return round(max(w), 2) if w else 0.0


def charger():
    out = []
    for l in gzip.open(EXPORT, 'rt', encoding='utf-8'):
        if l.strip():
            e = json.loads(l)
            if e.get('p_algo') is not None and e.get('gagnant') in ('home', 'away'):
                out.append((e['jour'], e['circuit'], float(e['p_algo']), int(e['gagnant'] == 'home')))
    return out


def juger(L, a, mini):
    d = [ll(p, y) - ll(etirer(p, a), y) for _, _, p, y in L]
    n = len(d)
    if n < 2:
        return {'n': n, 'retenu': False}
    g = sum(d) / n
    sd = math.sqrt(sum((x - g) ** 2 for x in d) / (n - 1))
    v = {'n': n, 'alpha': a, 'gain': round(g, 5), 'z': round(g / (sd / math.sqrt(n)), 1) if sd > 0 else 0.0,
         'pire_tranche_tenant': pire_tranche([(p, y) for _, _, p, y in L]),
         'pire_tranche_candidat': pire_tranche([(etirer(p, a), y) for _, _, p, y in L]),
         'annonce_favori_tenant_pct': round(100 * sum(max(p, 1 - p) for _, _, p, _ in L) / n, 2),
         'annonce_favori_candidat_pct': round(100 * sum(max(etirer(p, a), 1 - etirer(p, a)) for _, _, p, _ in L) / n, 2),
         'reel_favori_pct': round(100 * sum((y if p >= 0.5 else 1 - y) for _, _, p, y in L) / n, 2)}
    v['retenu'] = bool(n >= mini and g >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= v['pire_tranche_tenant'] + 1)
    return v


def actifs(chemin=None):
    """{circuit: α} retenus (jugement 2 compris s'il a eu lieu) ; {} sinon."""
    chemin = chemin or SORTIE
    try:
        X = json.load(open(chemin, encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    ret = dict(X.get('retenus') or {})
    try:
        S = json.load(open(chemin.replace('.json', '_suite.json'), encoding='utf-8'))
        if S.get('juge'):
            ret = {c: a for c, a in ret.items() if c in (S.get('retenus') or [])}
    except (OSError, ValueError):
        pass
    return ret


def etude():
    L = charger()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'circuits': {}, 'retenus': {}}
    for c in ('ATP', 'WTA', 'CH'):
        A = [x for x in L if x[1] == c and x[0] < COUPURE]
        J = [x for x in L if x[1] == c and x[0] >= COUPURE]
        crit = {a: sum(ll(etirer(p, a), y) for _, _, p, y in A) for a in GRILLE}
        a = min(GRILLE, key=lambda a_: (crit[a_], abs(a_ - 1)))
        v = juger(J, a, 500)
        v['n_apprentissage'] = len(A)
        res['circuits'][c] = v
        if v['retenu'] and a != 1.0:
            res['retenus'][c] = a
    return res


def etude_suite(juger_, aujourdhui=None):
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-04-01 : rien n'est calculé avant")
    X = json.load(open(SORTIE, encoding='utf-8'))
    L = [x for x in charger() if DU <= x[0] <= AU]
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': []}
    for c, a in (X.get('retenus') or {}).items():
        v = juger([x for x in L if x[1] == c], a, 300)
        res['jugement_2'][c] = v
        if v['retenu']:
            res['retenus'].append(c)
    return res


def main(argv):
    if '--juger-suite' in argv[1:]:
        r = etude_suite(True)
        json.dump(r, open(SORTIE.replace('.json', '_suite.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0
    r = etude()
    json.dump(r, open(SORTIE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({c: (v.get('alpha'), v.get('gain'), v.get('z'), v['retenu']) for c, v in r['circuits'].items()}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
