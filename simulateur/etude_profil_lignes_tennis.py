#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
simulateur/etude_profil_lignes_tennis.py — paquet 1262 (01/01/2027, Lucas : « voir les différents % que l'algo estime »,
« fais le 1 », tennis). LE PROFIL DU MATCH : les lignes de forme de l'algo lues ENSEMBLE. Étude sportive seulement (aucune
cote) ; ne change pas le % de victoire.

LA QUESTION. « Au moins un tie-break », « le match va au set décisif » et « plus de 20,5 jeux » viennent de la même
distribution des scores : elles bougent ensemble. Leur FORME diffère d'un match à l'autre : des sets serrés (tie-breaks)
ou des matchs en dents de scie (un set chacun, sans tie-break). Quand le tie-break est haut pour un set décisif donné —
ou bas —, le résultat réel s'écarte-t-il de ce que chaque ligne annonce ?

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données : les fiches figées au dernier passage avant le match (simulateur/journal_pronostics/fiches, « dernier » :
lignes) et les feuilles réelles (Tennis_Edge_Lab/live/pronostics_resultats.json, « reel ») ; matchs au meilleur des 3
sets, non interrompus, score valide. Chaque circuit seul (ATP, WTA, Challenger), chaque ligne seule (tie_break,
set_decisif, total_plus_20.5 ; jamais combinées pour décider).
Forme du profil : δ = logit(p_tie_break) − logit(p_set_decisif), centré sur sa moyenne d'apprentissage du circuit.
  TENANT : logit(p') = a + b · logit(p_ligne) ;   PROFIL : logit(p') = a + b · logit(p_ligne) + c · δ.
APPRENTISSAGE : les matchs joués jusqu'au 31/12/2026 ; les coefficients sont FIGÉS dans la sortie au premier lancement
qui les apprend et ne sont plus réappris. JUGEMENT UNE SEULE FOIS, à partir du 01/03/2027, sur les matchs du
01/01/2027 au 28/02/2027 (ce sont des matchs à venir au moment où la règle est écrite) : gain = log loss du TENANT −
log loss du PROFIL. RETENU (circuit × ligne) si : au moins 1 000 matchs jugés ; gain ≥ 0,001 ; gain > 0 en janvier ET en
février ; gain > 2 erreurs types (grappes de match). Avant le 01/03/2027 : « en attente », rien n'est jugé.
Un (circuit × ligne) retenu serait proposé à Lucas en fantôme ; rien n'entre dans l'algo par ce paquet.

LE « DÉJÀ VU » DU PROFIL (descriptif, publié sur le site, ne change aucun %) : les matchs passés rangés par tranche de 10
points du % « au moins un tie-break » et du % « set décisif » annoncés ; par case : nombre de matchs, % annoncé moyen et
% réel du tie-break, du set décisif et de plus de 20,5 jeux. Une case n'est montrée qu'avec 30 matchs au moins, dans le
circuit ; sinon, tous circuits ensemble (dit comme tel). Recalculé à chaque lancement.
Sortie : simulateur/etude_profil_lignes_tennis.json (l'étude) et simulateur/profil_lignes_tennis.json (le déjà vu).
Usage : python simulateur/etude_profil_lignes_tennis.py [--jour AAAA-MM-JJ]
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
PAQUET = 1262
SORTIE = os.path.join(ICI, 'etude_profil_lignes_tennis.json')
SORTIE_SITE = os.path.join(ICI, 'profil_lignes_tennis.json')
LIGNES = ('tie_break', 'set_decisif', 'total_plus_20.5')
CIRCUITS = ('ATP', 'WTA', 'CH')
FIN_APPRENTISSAGE, DEBUT_JUGE, FIN_JUGE, JUGE_LE = '2026-12-31', '2027-01-01', '2027-02-28', '2027-03-01'
MOITIES = (('2027-01-01', '2027-01-31'), ('2027-02-01', '2027-02-28'))
N_MIN, GAIN_MIN, ERREURS_TYPES, RIDGE, N_CASE = 1000, 0.001, 2.0, 1e-3, 30
EPS = 1e-6


def lg(p):
    p = min(max(float(p), EPS), 1 - EPS)
    return math.log(p / (1 - p))


def lignes_jugees(F, R):
    """[{'c', 'jour', 'p': {ligne: %}, 'y': {ligne: 0/1}}] : matchs au meilleur des 3, feuille valide, trois lignes."""
    out = []
    for uid, f in F.items():
        reel = ((R.get(uid) or {}).get('reel')) or {}
        if not reel.get('feuille') or reel.get('interrompu') or reel.get('score_invalide'):
            continue
        L = ((f.get('dernier') or {}).get('lignes')) or {}
        mb = L.get('meilleur_des') or f.get('meilleur_des')
        sc, sets, jeux = str(reel.get('score') or ''), str(reel.get('sets') or ''), reel.get('jeux')
        if mb != 3 or not sc or '-' not in sets or jeux is None or f.get('circuit') not in CIRCUITS:
            continue
        if not all(isinstance(L.get(x), (int, float)) for x in LIGNES):
            continue
        try:
            a, b = (int(x) for x in sets.split('-'))
        except ValueError:
            continue
        out.append({'c': f['circuit'], 'jour': str(f.get('debut') or '')[:10], 'uid': uid,
                    'p': {x: float(L[x]) for x in LIGNES},
                    'y': {'tie_break': int('7-6' in sc or '6-7' in sc), 'set_decisif': int(a + b == 3),
                          'total_plus_20.5': int(float(jeux) > 20.5)}})
    return out


def ajuster(X, y, it=50):
    w = np.zeros(X.shape[1])
    w[1] = 1.0
    Rg = RIDGE * np.eye(X.shape[1])
    Rg[0, 0] = 0.0
    for _ in range(it):
        q = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        pas = np.linalg.solve((X * (q * (1 - q))[:, None]).T @ X + Rg, X.T @ (q - y) + Rg @ w)
        w -= pas
        if np.max(np.abs(pas)) < 1e-9:
            break
    return w


def pertes(z, y):
    return np.logaddexp(0, -(2 * y - 1) * np.clip(z, -30, 30))


def matrices(M, ligne, centre):
    zl = np.array([lg(m['p'][ligne]) for m in M])
    d = np.array([lg(m['p']['tie_break']) - lg(m['p']['set_decisif']) for m in M]) - centre
    un = np.ones(len(M))
    return np.column_stack([un, zl]), np.column_stack([un, zl, d]), np.array([m['y'][ligne] for m in M], float)


def apprendre(A):
    """{circuit: {ligne: {'tenant': [a, b], 'profil': [a, b, c], 'centre': δ moyen, 'n': n}}} — figés ensuite."""
    out = {}
    for c in CIRCUITS:
        M = [m for m in A if m['c'] == c]
        if len(M) < 200:
            out[c] = {'n': len(M), 'note': "trop peu de matchs pour apprendre"}
            continue
        centre = float(np.mean([lg(m['p']['tie_break']) - lg(m['p']['set_decisif']) for m in M]))
        out[c] = {'n': len(M), 'centre': round(centre, 6)}
        for x in LIGNES:
            Xt, Xp, y = matrices(M, x, centre)
            out[c][x] = {'tenant': [round(float(v), 6) for v in ajuster(Xt, y)], 'profil': [round(float(v), 6) for v in ajuster(Xp, y)]}
    return out


def juger(J, coefs):
    out, retenus = {}, {}
    for c in CIRCUITS:
        M, k = [m for m in J if m['c'] == c], coefs.get(c) or {}
        if 'centre' not in k:
            out[c] = {'n': len(M), 'note': k.get('note', 'non appris')}
            continue
        out[c] = {}
        for x in LIGNES:
            if len(M) < 2:
                out[c][x] = {'n': len(M), 'retenue': False}
                continue
            Xt, Xp, y = matrices(M, x, k['centre'])
            g = pertes(Xt @ np.array(k[x]['tenant']), y) - pertes(Xp @ np.array(k[x]['profil']), y)
            et = float(g.std(ddof=1) / math.sqrt(len(g)))
            mo = [np.array([a <= m['jour'] <= b for m in M]) for a, b in MOITIES]
            v = {'n': len(g), 'gain': round(float(g.mean()), 5), 'erreur_type': round(et, 5),
                 'gain_moities': [round(float(g[i].mean()), 5) if i.any() else 0.0 for i in mo]}
            v['retenue'] = bool(v['n'] >= N_MIN and v['gain'] >= GAIN_MIN and all(w > 0 for w in v['gain_moities'])
                                and v['gain'] > ERREURS_TYPES * et)
            out[c][x] = v
            if v['retenue']:
                retenus.setdefault(c, []).append(x)
    return out, retenus


def tranche(p):
    return min(9, max(0, int(p * 10)))


def deja_vu(M):
    C = {}
    for m in M:
        k = f"{tranche(m['p']['tie_break'])},{tranche(m['p']['set_decisif'])}"
        c = C.setdefault(k, [0, [0.0] * 3, [0] * 3])
        c[0] += 1
        for i, x in enumerate(LIGNES):
            c[1][i] += m['p'][x]
            c[2][i] += m['y'][x]
    return {k: [n, [round(100 * a / n, 1) for a in an], [round(100 * r / n, 1) for r in re]] for k, (n, an, re) in C.items()}


def charger(racine=RACINE):
    F = {}
    for f in sorted(glob.glob(os.path.join(racine, 'simulateur', 'journal_pronostics', 'fiches', '*.json.gz'))):
        F.update(json.load(gzip.open(f, 'rt')))
    with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
        R = {m['uid']: m for m in json.load(f)['matchs']}
    return lignes_jugees(F, R)


def etude(M, jour, ancien=None, journal=print):
    ancien = ancien or {}
    A = [m for m in M if m['jour'] <= FIN_APPRENTISSAGE]
    coefs = ancien.get('coefficients_figes')
    if not coefs and jour > FIN_APPRENTISSAGE:                 # appris une seule fois, après la fin de l'apprentissage
        coefs = apprendre(A)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'jour': jour,
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'matchs_apprentissage': {c: sum(1 for m in A if m['c'] == c) for c in CIRCUITS},
           'coefficients_figes': coefs, 'fige_le': ancien.get('fige_le') or (jour if coefs else None)}
    if jour < JUGE_LE or not coefs:
        res['statut'] = 'en attente' + (f" : jugement à partir du {JUGE_LE}" if coefs else " : apprentissage après le 31/12/2026")
        res['matchs_deja_joues_pour_le_jugement'] = {c: sum(1 for m in M if m['c'] == c and DEBUT_JUGE <= m['jour'] <= FIN_JUGE) for c in CIRCUITS}
    else:
        J = [m for m in M if DEBUT_JUGE <= m['jour'] <= FIN_JUGE]
        res['jugement'], res['retenus'] = juger(J, coefs)
        res['statut'] = ('RETENU : ' + ' ; '.join(f"{c} {', '.join(v)}" for c, v in res['retenus'].items()) + ' — proposé à Lucas en fantôme'
                         if res['retenus'] else 'NON RETENU : le profil n\'ajoute rien au % de chaque ligne')
    journal(f"1262 tennis : {res['statut']} · apprentissage {res['matchs_apprentissage']}")
    site = {'paquet': PAQUET, 'genere_le': res['genere_le'], 'n_case': N_CASE, 'lignes': list(LIGNES),
            'matchs': len(M), 'circuits': {c: deja_vu([m for m in M if m['c'] == c]) for c in CIRCUITS}, 'tous': deja_vu(M)}
    return res, site


def main(argv):
    jour = argv[argv.index('--jour') + 1] if '--jour' in argv else dt.date.today().isoformat()
    try:
        with open(SORTIE, encoding='utf-8') as f:
            ancien = json.load(f)
    except (OSError, ValueError):
        ancien = {}
    res, site = etude(charger(), jour, ancien)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    with open(SORTIE_SITE, 'w', encoding='utf-8') as f:
        json.dump(site, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
