#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_residu_joueur.py — CERTAINS JOUEURS SONT-ILS TOUJOURS MAL JUGÉS PAR LA SIMULATION ? (06/12/2026, paquet 726,
Lucas : « Oui » au résidu par joueur).

POURQUOI. L'Elo corrige tout seul ses erreurs (il bouge selon résultat − attendu) ; le résidu par joueur dans son RÔLE
(favori / outsider) contre l'Elo est déjà en place (étude 04/11). Mais la SIMULATION, elle, ne se corrige pas par les
résultats : elle part des points de service et de retour (base ajustée aux adversaires + facteurs). Un joueur qui gagne
plus (ou moins) que ses statistiques ne le laissent prévoir — il gagne les points qui comptent, il se bat, ou au
contraire il « joue bien et perd » — reste mal jugé match après match. C'est ce qu'on mesure ici.

DONNÉES ET LIGNES : celles de l'étude 721 (etude_facteurs_circuits.lignes_feuilles : nos feuilles depuis 2023, Challenger
2024, variables connues avant le match). Pour chaque circuit, la simulation pure du match avec les GROUPES GARDÉS du
circuit (721), coefficients appris sur l'apprentissage seulement : p = probabilité du vrai vainqueur.

L'INDICE, connu avant le match. Pour chaque joueur, sur ses matchs PRÉCÉDENTS du même circuit (lignes déjà jouées) :
résidu = résultat (1 / 0) − probabilité de la simulation pour lui ; r_j = Σ résidus / (n + K), K = 20 (rappel vers 0).
Deux variantes fixées ici : V1 « toute l'histoire » (depuis 2023) ; V2 « 365 derniers jours ».
x = r(vainqueur) − r(perdant) ; correction z' = z + β·x, z = logit de la simulation (vu du vainqueur).

RÈGLE ÉCRITE LE 06/12/2026, AVANT TOUT RÉSULTAT, POUR CHAQUE CIRCUIT ET CHAQUE VARIANTE :
  β appris sur 2023–2024 (Challenger : 2024) ; jugé UNE SEULE FOIS depuis le 01/01/2025 ;
  RETENU si ≥ 1 000 matchs jugés, gain de log loss ≥ 0,001, ≥ 2 erreurs types, et même sens (gain positif en 2025 ET en
  2026, β réappris sur le jugement de même signe). Deux variantes × trois circuits = six essais : un retenu est proposé
  à Lucas en modèle fantôme (sur le % affiché) avant toute adoption. Rien n'entre dans l'algo par ce paquet.
  Publiés sans décider : Brier, quart des matchs aux écarts les plus marqués (joueur « qui gagne plus que prévu » :
  annoncé contre réel).

VÉRIFICATION AVEC LE VRAI ALGO (ajoutée le 06/12/2026 après le premier passage, qui a retenu V1 sur les trois
circuits ; règle écrite avant de la calculer) : l'Elo voit déjà une partie de « gagne plus que prévu ». Sur les matchs
du % réellement affiché (simulateur/pronostics_hors_echantillon.jsonl.gz, depuis le 27/07/2026), on applique le β de V1
appris sur 2023–2024 au logit du % affiché : COHÉRENT si gain > 0 et β réappris sur ces matchs > 0 ; CONTRAIRE si gain
< −2 erreurs types ; sinon NON CONCLUANT. Rien n'est décidé sur cette vérification (quatre mois).

FANTÔME ATP (paquet 727, décision de Lucas du 06/12/2026) : `--exporter` refait les lignes et écrit
simulateur/residus_joueurs.json (résidu V1 de chaque joueur ATP au jour du calcul, β figé de l'étude), relu par
pronostics_du_jour pour un % « avec le résidu » jamais affiché, jugé après chaque match (fantomes_circuits).
Relancé chaque lundi par le workflow « Pronostic ».

Rapport public : simulateur/rapport_residu_joueur.json (comptes et moyennes, aucun nom).
Usage : python simulateur/etude_residu_joueur.py /tmp/sackmann . /tmp/mcp
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import etude_facteurs_circuits as EFC  # noqa: E402

K_RES, FENETRE_J = 20.0, 365
MIN_JUGES, MARGE, MIN_ET = 1000, 0.001, 2.0
VARIANTES = ('V1_toute_histoire', 'V2_365_jours')
SORTIE = os.path.join(ICI, 'rapport_residu_joueur.json')
EXPORT = os.path.join(ICI, 'residus_joueurs.json')
BETA_FANTOME = {'ATP': 1.894}            # V1, appris sur 2023–2024 (rapport_residu_joueur.json), figé — paquet 727


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 30.0), -30.0)))


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


class Residus:
    def __init__(self, fenetre=None):
        self.f = fenetre
        self.h = collections.defaultdict(collections.deque)      # joueur -> (jour, résidu)
        self.s = collections.defaultdict(float)

    def indice(self, j, jour):
        q = self.h.get(j)
        if q is None:
            return 0.0
        while self.f and q and (jour - q[0][0]).days > self.f:
            self.s[j] -= q.popleft()[1]
        return self.s[j] / (len(q) + K_RES)

    def ajouter(self, j, jour, r):
        self.h[j].append((jour, r))
        self.s[j] += r


def etat_final(rows, c, v='V1_toute_histoire'):
    """{joueur: résidu rappelé vers 0} du circuit c, avec TOUS les matchs des lignes (pour les pronostics à venir)."""
    R = Residus(None if v == 'V1_toute_histoire' else FENETRE_J)
    fin = max((r['jour'] for r in rows if r['c'] == c), default=None)
    for r in rows:
        if r['c'] == c:
            R.ajouter(r['g'], r['jour'], 1 - r['pv'])
            R.ajouter(r['p'], r['jour'], -(1 - r['pv']))
    return {j: round(R.indice(j, fin), 6) for j in R.h} if fin else {}


def lignes_residus(rows):
    """rows : [{'c', 'jour', 'g', 'p', 'pv'}] triés par date (pv = proba simulée du vrai vainqueur) → ajoute x par
    variante, calculé AVANT le match ; les matchs d'un même jour ne se voient pas entre eux."""
    R = {v: Residus(None if v == 'V1_toute_histoire' else FENETRE_J) for v in VARIANTES}
    par_jour = collections.defaultdict(list)
    for r in rows:
        par_jour[(r['c'], r['jour'])].append(r)
    for (c, jour) in sorted(par_jour, key=lambda k: (k[1], k[0])):
        J = par_jour[(c, jour)]
        for r in J:
            r['x'] = {v: R[v].indice((c, r['g']), jour) - R[v].indice((c, r['p']), jour) for v in VARIANTES}
            r['nb'] = min(len(R['V1_toute_histoire'].h.get((c, r['g'])) or ()),
                          len(R['V1_toute_histoire'].h.get((c, r['p'])) or ()))
        for r in J:
            for v in VARIANTES:
                R[v].ajouter((c, r['g']), jour, 1 - r['pv'])
                R[v].ajouter((c, r['p']), jour, -(1 - r['pv']))      # perdant : 0 − (1 − pv)
    return rows


def apprendre_beta(Z, X, iterations=60):
    b = 0.0
    for _ in range(iterations):
        g = h = 0.0
        for z, x in zip(Z, X):
            q = _sg(z + b * x)
            g += (q - 1) * x
            h += q * (1 - q) * x * x
        if h < 1e-12:
            break
        pas = max(min(g / h, 50.0), -50.0)
        b -= pas
        if abs(pas) < 1e-9:
            break
    return b


def bilan(Z, Zc, jours=None):
    ll = lambda z: -math.log(min(max(_sg(z), 1e-12), 1 - 1e-12))  # noqa: E731
    n = len(Z)
    if not n:
        return {'matchs': 0}
    D = [ll(a) - ll(b) for a, b in zip(Z, Zc)]
    g = sum(D) / n
    et = math.sqrt(sum((v - g) ** 2 for v in D) / max(n - 1, 1)) / math.sqrt(n)
    out = {'matchs': n, 'gain': round(g, 6), 'erreur_type': round(et, 6), 'erreurs_types': round(g / et, 2) if et else None,
           'brier_base': round(sum((1 - _sg(a)) ** 2 for a in Z) / n, 5), 'brier': round(sum((1 - _sg(b)) ** 2 for b in Zc) / n, 5)}
    if jours:
        an = {}
        for lab in ('2025', '2026'):
            Dy = [d for d, j in zip(D, jours) if str(j)[:4] == lab]
            an[lab] = round(sum(Dy) / len(Dy), 6) if Dy else None
        out['par_annee'] = an
    return out


def juger(rows, c, v):
    T = [r for r in rows if r['c'] == c]
    A = [r for r in T if r['jour'] < EFC.COUPURE]
    J = [r for r in T if r['jour'] >= EFC.COUPURE]
    b = apprendre_beta([_lg(r['pv']) for r in A], [r['x'][v] for r in A]) if A else 0.0
    bj = apprendre_beta([_lg(r['pv']) for r in J], [r['x'][v] for r in J]) if J else 0.0
    ZA, ZJ = [_lg(r['pv']) for r in A], [_lg(r['pv']) for r in J]
    appr = bilan(ZA, [z + b * r['x'][v] for z, r in zip(ZA, A)])
    juge = bilan(ZJ, [z + b * r['x'][v] for z, r in zip(ZJ, J)], [r['jour'] for r in J])
    an = juge.get('par_annee') or {}
    raisons = []
    if juge.get('matchs', 0) < MIN_JUGES:
        raisons.append('moins de 1 000 matchs jugés')
    if (juge.get('gain') or -1) < MARGE:
        raisons.append('gain sous 0,001')
    if (juge.get('erreurs_types') or 0) < MIN_ET:
        raisons.append('gain sous 2 erreurs types')
    if not (b * bj > 0 and all((an.get(a) or 0) > 0 for a in ('2025', '2026'))):
        raisons.append('pas le même sens (années ou β réappris)')
    S = sorted(zip(ZJ, [r['x'][v] for r in J]), key=lambda t: abs(t[1]))
    haut = [t for t in S[3 * len(S) // 4:] if t[1] != 0]
    ann = [(_sg(z) if x > 0 else 1 - _sg(z), 1.0 if x > 0 else 0.0) for z, x in haut]
    return {'beta_appris': round(b, 3), 'beta_reappris_jugement': round(bj, 3), 'apprentissage': appr, 'jugement': juge,
            'quart_le_plus_marque': {'matchs': len(ann),
                                     'qui_gagne_plus_que_prevu_annonce_pct': round(100 * sum(t[0] for t in ann) / len(ann), 1) if ann else None,
                                     'qui_gagne_plus_que_prevu_reel_pct': round(100 * sum(t[1] for t in ann) / len(ann), 1) if ann else None},
            'retenu': not raisons, 'raisons': raisons}


def verifier_algo(racine, rows, res, v='V1_toute_histoire'):
    """β de V1 (appris 2023–2024) appliqué au % réellement affiché depuis le 27/07/2026 (vu du vainqueur)."""
    import gzip
    try:
        with gzip.open(os.path.join(racine, 'simulateur', 'pronostics_hors_echantillon.jsonl.gz'), 'rt', encoding='utf-8') as f:
            H = {o.get('id'): o for o in (json.loads(l) for l in f if l.strip()) if o.get('id') is not None}
    except OSError:
        return {'note': 'pronostics hors échantillon absents'}
    out = {}
    for c in EFC.CIRCUITS:
        b = res[EFC.NOM[c]][v]['beta_appris']
        Z, X = [], []
        for r in rows:
            o = H.get(r.get('id'))
            if r['c'] != c or not o or o.get('p_algo') is None or o.get('gagnant') not in ('home', 'away'):
                continue
            pa = float(o['p_algo'])
            Z.append(_lg(pa if o['gagnant'] == 'home' else 1 - pa))
            X.append(r['x'][v])
        bj = apprendre_beta(Z, X) if Z else 0.0
        bl = bilan(Z, [z + b * x for z, x in zip(Z, X)])
        g, et = bl.get('gain'), bl.get('erreur_type')
        verdict = ('CONTRAIRE' if g is not None and et and g < -MIN_ET * et else
                   'COHÉRENT' if g is not None and g > 0 and bj > 0 else 'NON CONCLUANT')
        out[EFC.NOM[c]] = dict(bl, beta_fige=b, beta_reappris=round(bj, 3), verdict=verdict)
        print(f"  vrai algo {EFC.NOM[c]} : {bl} · β réappris {round(bj, 3)} → {verdict}", flush=True)
    return out


def main(argv):
    archive = argv[1] if len(argv) > 1 else '/tmp/sackmann'
    racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
    mcp = argv[3] if len(argv) > 3 else '/tmp/mcp'
    os.environ['FE_ARCHIVE'] = '1'
    import facteurs as F
    lignes = EFC.lignes_feuilles(F, archive, racine, mcp)
    rows = []
    for c in (tuple(BETA_FANTOME) if '--exporter' in argv else EFC.CIRCUITS):
        T = [x for x in lignes if x['circuit'] == c]
        A = [x for x in T if x['jour'] < EFC.COUPURE]
        coefs = F.apprendre(A, F.FIXES_PAR_CIRCUIT[c]) if A else {}
        for x in T:
            w, l = (x['a'], x['b']) if x['vainqueur'] == 0 else (x['b'], x['a'])
            rows.append({'c': c, 'jour': x['jour'], 'g': w, 'p': l, 'id': x.get('id'),
                         'pv': min(max(F.victoire_ligne(x, coefs), 1e-6), 1 - 1e-6)})
        print(f"{EFC.NOM[c]} : {len(T)} matchs simulés", flush=True)
    rows.sort(key=lambda r: r['jour'])
    if '--exporter' in argv:
        doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 727,
               'beta': BETA_FANTOME, 'k': K_RES,
               'circuits': {c: etat_final(rows, c) for c in BETA_FANTOME}}
        with open(EXPORT, 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        print('résidus exportés :', {c: len(v) for c, v in doc['circuits'].items()})
        return 0
    lignes_residus(rows)
    res = {EFC.NOM[c]: {v: juger(rows, c, v) for v in VARIANTES} for c in EFC.CIRCUITS}
    for c, V in res.items():
        for v, r in V.items():
            j = r['jugement']
            print(f"  {c:<10} {v:<18} β {r['beta_appris']} / {r['beta_reappris_jugement']} · jugés {j.get('matchs')} · gain "
                  f"{j.get('gain')} ({j.get('erreurs_types')} ET) {j.get('par_annee')} · {r['quart_le_plus_marque']} → "
                  f"{'RETENU' if r['retenu'] else 'non : ' + ', '.join(r['raisons'])}", flush=True)
    verif = verifier_algo(racine, rows, res)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 726, 'verification_vrai_algo': verif,
           'regle': ("Par circuit et variante : z' = z + β·x, x = écart de résidu (résultat − simulation) des deux joueurs, "
                     "rappelé vers 0 (K = 20). β appris sur 2023–2024 (Challenger 2024), jugé une fois depuis le 01/01/2025. "
                     "Retenu si ≥ 1 000 matchs, gain ≥ 0,001, ≥ 2 erreurs types, positif en 2025 et en 2026, β de même "
                     "signe. Un retenu passe en modèle fantôme avant toute adoption. Rien en production par ce paquet."),
           'circuits': res, 'en_production': False}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
