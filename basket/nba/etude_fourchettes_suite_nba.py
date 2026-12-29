#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_fourchettes_suite_nba.py — paquet 1156 (29/12/2026, Lucas : « Oui »). Suite de 1155 : les fourchettes des
joueurs NBA selon leur régularité, avec une correction À MOITIÉ, jugée sur des matchs PAS ENCORE JOUÉS. Étude sportive
seulement.

RÈGLE (écrite ici le 29/12/2026 au matin, AVANT les matchs jugés ; elle ne bouge plus)
====================================================================================
Ce que 1155 a montré (saison 2026-27 à ce jour) : avec les fourchettes actuelles, les joueurs réguliers sont couverts
82 à 86 fois sur 100 et les irréguliers 74 à 77 ; mettre la dispersion du joueur EN ENTIER inverse le défaut.
Valeur centrale, tenant et dispersion s du joueur : exactement ceux de 1155 (etude_fourchettes_nba.py, rien n'est retouché).
Candidat « à moitié » : centre + d × quantiles 10 / 25 / 75 / 90 % des écarts (réel − centre) / d, par décile du centre,
avec d = racine(s × m) (moyenne géométrique de la dispersion du joueur et de l'écart absolu moyen m de son décile).
Apprentissage des quantiles sur 2016-17 → 2025-26 (2020-21 exclue), figés.
JUGER UNE SEULE FOIS sur les matchs NBA de saison régulière joués du 30/12/2026 au 31/01/2027 (jour de New York), en mode
--juger, lancé à partir du 01/02/2027 (avant : refus ; sans --juger : seulement le nombre de lignes, aucun résultat).
Statistiques : points, rebonds, passes, 3 points réussis.
RETENU (par statistique) si les trois : (1) score d'intervalle 80 % (comme 1155) plus bas d'au moins 1 % ET z > 2 ;
(2) couverture 80 % du candidat entre 78 et 82 %, couverture 50 % entre 47 et 53 % ; (3) dans chaque tiers de régularité
(réguliers / moyens / irréguliers, comme 1155), couverture 80 % du candidat entre 76 et 84 %. Au moins 2 000 lignes jugées.
Retenu : les fourchettes du site prennent d (paquet suivant). Non retenu : rien ne change, et pas de nouveau jugement sur
ces matchs.
Sortie : basket/nba/etude_fourchettes_suite_nba.json.

Usage : python basket/nba/etude_fourchettes_suite_nba.py [--juger]
"""
import datetime as dt
import json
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
import etude_fourchettes_nba as F5  # noqa: E402

PAQUET = 1156
DU, AU = '2026-12-30', '2027-01-31'
LANCER_LE = dt.date(2027, 2, 1)
MIN_LIGNES = 2000
SORTIE = os.path.join(ICI, 'etude_fourchettes_suite_nba.json')


def etude(juger, aujourdhui=None, journal=print):
    t0 = time.time()
    aujourdhui = aujourdhui or dt.date.today()
    if juger and aujourdhui < LANCER_LE:
        raise SystemExit(f'jugement prévu à partir du {LANCER_LE.isoformat()} : rien n\'est calculé avant')
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    y = C['y'].astype(float)
    gr = C['match']
    per = np.array([DU <= M[i]['jour'] <= AU and M[i].get('type') == 'reguliere' for i in gr], dtype=bool)
    jg = per & Z['ok']
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'lignes_a_ce_jour': int(jg.sum()), 'juge': False}
    if juger:
        app = np.isin(C['saison'], F5.APPRENDRE) & Z['ok']
        X0 = W.x_minutes(Z)
        p0 = np.maximum(0.0, X0 @ W.moindres_carres(X0[app], y[app, 0]))
        res['stats'] = {}
        for nom in F5.STATS:
            k = W.IX[nom]
            A = W.x_stat(Z, k, p0)
            c = np.maximum(0.0, A @ W.moindres_carres(A[app], y[app, k]))
            yk = y[:, k]
            _, dk = F5.deciles(c, app)
            e = yk - c

            def par_decile(v, f):
                return np.array([f(v[app & (dk == q)]) if (app & (dk == q)).any() else f(v[app]) for q in range(10)])
            qt = par_decile(e, lambda v: np.quantile(v, F5.QS))
            m = par_decile(np.abs(e), np.mean)
            s = F5.dispersion(C, c, yk, m[dk])
            dd = np.sqrt(np.maximum(s, 1e-6) * m[dk])
            qc = par_decile(e / dd, lambda v: np.quantile(v, F5.QS))
            T = np.maximum(0.0, c[:, None] + qt[dk])
            Cd = np.maximum(0.0, c[:, None] + dd[:, None] * qc[dk])
            o = jg
            s0, s1 = F5.score80(T[o, 0], T[o, 3], yk[o]), F5.score80(Cd[o, 0], Cd[o, 3], yk[o])
            g, _, z = E.gain_grappes(s0 - s1, gr[o])
            cov = lambda B, i, j, msk=None: round(100 * float(((B[o, i] <= yk[o]) & (yk[o] <= B[o, j]))[msk if msk is not None else slice(None)].mean()), 1)   # noqa: E731
            reg = s[o] / m[dk[o]]
            t1, t2 = np.quantile(reg, (1 / 3, 2 / 3))
            tiers = {'reguliers': reg <= t1, 'moyens': (reg > t1) & (reg <= t2), 'irreguliers': reg > t2}
            r = {'n': int(o.sum()), 'score80_tenant': round(float(s0.mean()), 3), 'score80_candidat': round(float(s1.mean()), 3),
                 'gain_pct': round(100 * g / float(s0.mean()), 2), 'z': round(z, 1),
                 'couverture80': [cov(T, 0, 3), cov(Cd, 0, 3)], 'couverture50': [cov(T, 1, 2), cov(Cd, 1, 2)],
                 'par_regularite': {t: [cov(T, 0, 3, msk), cov(Cd, 0, 3, msk)] for t, msk in tiers.items()}}
            r['retenu'] = bool(r['n'] >= MIN_LIGNES and r['gain_pct'] >= 1.0 and z > 2 and 78 <= r['couverture80'][1] <= 82
                               and 47 <= r['couverture50'][1] <= 53 and all(76 <= v[1] <= 84 for v in r['par_regularite'].values()))
            res['stats'][nom] = r
        res['juge'] = True
        res['retenus'] = [k for k, v in res['stats'].items() if v['retenu']]
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1156 fourchettes à moitié : {res['lignes_a_ce_jour']} lignes à ce jour"
            + (f" · retenus {res['retenus'] or 'aucun'}" if juger else ' · jugement à partir du 01/02/2027'))
    return res


def main(argv=None):
    res = etude('--juger' in (argv if argv is not None else sys.argv[1:]))
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
