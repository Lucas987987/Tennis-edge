#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
suivi_sigma_challenger.py — TEST EN DIRECT : la « forme du jour » (σ) du Challenger est-elle trop forte ?
(01/12/2026, paquet 611, Lucas : « on met en place, choix 2 ; 680 matchs, ça reste solide comme test »)

D'OÙ VIENT LA PISTE (1 371 matchs Challenger suivis du 22/10 au 30/11, prévision figée avant le début) :
  • le score des sets est bien prévu (6-0 4,3 % pour 4,1 % réels … 7-6 13,9 % pour 14,4 %) ;
  • mais les 3e sets manquent : « plus de 20,5 jeux » annoncé 48,8 % pour 52,7 % réels, set décisif 31,5 % pour 33,9 % ;
  • σ (écart type du niveau du jour, en logit du point au service) vaut 0,22 en Challenger ; un σ plus fort rend les
    matchs plus à sens unique. Grille sur ces 1 371 matchs (log loss moyenne des 6 lignes « plus de 18,5 … 23,5 jeux »,
    % de victoire inchangé grâce à l'ancrage) : 0,10 → 0,6598 · 0,13 → 0,6513 · 0,16 → 0,6466 · 0,19 → 0,6462 ·
    0,22 → 0,6499. σ CANDIDAT FIGÉ : 0,19. Ces 1 371 matchs ne comptent PAS dans le jugement.

RÈGLE ÉCRITE LE 01/12/2026, AVANT TOUT MATCH JUGÉ (ne pas la modifier après coup) :
  • matchs : Challenger, au meilleur des 3 sets, commencés à partir du 02/12/2026 ; prévision = dernier passage du
    journal (simulateur/journal_pronostics) avant le début (% affiché, points au service a et b, σ en place, tie-break) ;
    résultat dans pronostics_resultats.json : vainqueur connu, 2 ou 3 sets, sans abandon ni score interrompu ;
  • les deux versions sont recalculées à l'identique (distribution exacte, 13 nœuds de forme, ancrage sur le % affiché) :
    EN PLACE (σ du journal) et CANDIDAT (σ = 0,19) ; le % de victoire ne change pas ;
  • mesure principale : log loss moyenne des 6 lignes « plus de L jeux », L = 18,5 … 23,5 ; garde-fou : log loss du
    score en sets (2-0, 2-1, 1-2, 0-2) ;
  • décision à 680 MATCHS JUGÉS : σ = 0,19 RETENU si (1) la log loss des lignes baisse d'au moins 0,001, (2) d'au moins
    2 erreurs types (test apparié par match), (3) dans le même sens sur chaque moitié chronologique, (4) la log loss du
    score en sets ne monte pas de plus de 0,002 ; sinon ÉCARTÉ ;
  • rien ne change dans les pronostics : un σ retenu est proposé à Lucas, un paquet à part le met en place.
Sortie : simulateur/rapport_sigma_challenger.json (comptes et log loss, aucun nom, aucune cote).
Usage : python simulateur/suivi_sigma_challenger.py [racine]
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

DEBUT_JUGEMENT = '2026-12-02'
SIGMA_CANDIDAT = 0.19
N_DECISION, MARGE, MIN_ERREURS_TYPES, TOL_SETS = 680, 0.001, 2.0, 0.002
LIGNES = (18.5, 19.5, 20.5, 21.5, 22.5, 23.5)
SETS = ('2-0', '2-1', '1-2', '0-2')
SORTIE = os.path.join('simulateur', 'rapport_sigma_challenger.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-z))


def charger(racine):
    """[{debut, p, a, b, sigma, tb, total, sets}] des matchs Challenger jugeables commencés depuis DEBUT_JUGEMENT."""
    prev = {}
    for f in sorted(glob.glob(os.path.join(racine, 'simulateur', 'journal_pronostics', '*.jsonl.gz'))):
        if os.path.basename(f)[:10] < '2026-11-28':                 # prévisions faites jusqu'à 3 jours avant
            continue
        with gzip.open(f, 'rt', encoding='utf-8') as fh:
            for l in fh:
                try:
                    x = json.loads(l)
                except ValueError:
                    continue
                d, c = x.get('direct') or {}, x.get('combinaison') or {}
                if x.get('circuit') != 'CH' or x.get('meilleur_des') != 3 or not d.get('a') or not d.get('b') \
                        or c.get('p_home') is None:
                    continue
                if str(x.get('passage') or '9')[:19] > str(x.get('debut_utc') or '')[:19]:
                    continue                                    # dernier passage AVANT le début seulement
                prev[x['uid']] = {'debut': str(x.get('debut'))[:10], 'p': c['p_home'], 'a': d['a'], 'b': d['b'],
                                  'sigma': d.get('sigma') or 0.22, 'tb': d.get('tb_final')}
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            res = json.load(f)
    except (OSError, ValueError):
        res = {}
    out = []
    for m in res.get('matchs') or []:
        r, p = m.get('reel') or {}, prev.get(m.get('uid'))
        if not p or p['debut'] < DEBUT_JUGEMENT or r.get('interrompu') or r.get('score_invalide') \
                or r.get('gagnant') not in ('home', 'away'):
            continue
        sc = [tuple(int(v) for v in s.split('-')[:2]) for s in re.findall(r'\d+-\d+', r.get('score') or '')]
        if len(sc) not in (2, 3):
            continue
        out.append(dict(p, total=sum(a + b for a, b in sc),
                        sets=f"{sum(a > b for a, b in sc)}-{sum(a < b for a, b in sc)}"))
    return sorted(out, key=lambda x: x['debut'])


def distributions(x, sigma):
    """({total de jeux: proba}, {score en sets: proba}) — ancrés sur le % affiché, comme la production."""
    import distribution_exacte as DE
    import match_simule as MS
    import modele as M
    a, b = MS.ancrer_rapide(x['a'], x['b'], min(max(x['p'], 0.005), 0.995), 2, sigma, iterations=40)
    T, S = {}, {}
    for z, w in zip(M._Z, M._W):
        d = DE.distribution_match(_sg(_lg(a) + sigma * z), _sg(_lg(b) - sigma * z), 2, x.get('tb'))
        for score, pr in d.items():
            t = sum(g1 + g2 for g1, g2 in score)
            T[t] = T.get(t, 0.0) + w * pr
            k = f"{sum(g1 > g2 for g1, g2 in score)}-{sum(g1 < g2 for g1, g2 in score)}"
            S[k] = S.get(k, 0.0) + w * pr
    return T, S


def pertes(x, sigma):
    """(log loss moyenne des 6 lignes, log loss du score en sets) pour un match."""
    T, S = distributions(x, sigma)
    tot, ts = sum(T.values()), sum(S.values())
    ll = 0.0
    for L in LIGNES:
        p = min(max(sum(v for k, v in T.items() if k > L) / tot, 1e-6), 1 - 1e-6)
        ll -= math.log(p if x['total'] > L else 1 - p)
    return ll / len(LIGNES), -math.log(max(S.get(x['sets'], 0.0) / ts, 1e-6))


def juger(X, perte=pertes):
    """Compare en place et candidat sur les matchs X (déjà triés par date) ; décision à N_DECISION matchs."""
    lignes = []
    for x in X:
        l0, s0 = perte(x, x['sigma'])
        l1, s1 = perte(x, SIGMA_CANDIDAT)
        lignes.append((l0, l1, s0, s1))
    n = len(lignes)
    out = {'matchs_juges': n, 'decision_a': N_DECISION, 'sigma_candidat': SIGMA_CANDIDAT,
           'sigma_en_place': sorted({x['sigma'] for x in X}), 'debut_jugement': DEBUT_JUGEMENT}
    if not n:
        out['verdict'] = 'en cours'
        return out
    d = [l0 - l1 for l0, l1, _, _ in lignes]
    moy = sum(d) / n
    et = (math.sqrt(sum((v - moy) ** 2 for v in d) / (n - 1)) / math.sqrt(n)) if n > 1 else None
    h = n // 2
    g1 = sum(d[:h]) / h if h else None
    g2 = sum(d[h:]) / (n - h) if n - h else None
    sets = sum(s1 - s0 for _, _, s0, s1 in lignes) / n
    out.update({'log_loss_lignes_en_place': round(sum(l[0] for l in lignes) / n, 5),
                'log_loss_lignes_candidat': round(sum(l[1] for l in lignes) / n, 5),
                'gain': round(moy, 5), 'erreur_type': round(et, 5) if et else None,
                'gain_1re_moitie': round(g1, 5) if g1 is not None else None,
                'gain_2e_moitie': round(g2, 5) if g2 is not None else None,
                'log_loss_sets_en_place': round(sum(l[2] for l in lignes) / n, 5),
                'log_loss_sets_candidat': round(sum(l[3] for l in lignes) / n, 5),
                'ecart_sets': round(sets, 5),
                'plus_20_5_reel_pct': round(100 * sum(x['total'] > 20.5 for x in X) / n, 1)})
    if n < N_DECISION:
        out['verdict'] = f'en cours ({n}/{N_DECISION} matchs jugés)'
        return out
    raisons = []
    if moy < MARGE:
        raisons.append(f'gain {moy:+.4f} < {MARGE}')
    if not et or moy < MIN_ERREURS_TYPES * et:
        raisons.append('moins de 2 erreurs types')
    if not (g1 and g2 and g1 > 0 and g2 > 0):
        raisons.append('pas le même sens sur les deux moitiés')
    if sets > TOL_SETS:
        raisons.append(f'score en sets dégradé ({sets:+.4f})')
    out['verdict'] = 'RETENU : proposer σ = 0,19 à Lucas' if not raisons else 'ÉCARTÉ'
    out['raisons'] = raisons
    return out


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    X = charger(racine)
    R = juger(X)
    R['genere_le'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    R['regle'] = __doc__.split('RÈGLE ÉCRITE')[1].split('Sortie :')[0].strip()
    with open(os.path.join(racine, SORTIE), 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    print(f"σ Challenger : {R['matchs_juges']} matchs jugés depuis le {DEBUT_JUGEMENT} — {R['verdict']}")
    if R['matchs_juges']:
        print(f"  lignes de jeux : en place {R['log_loss_lignes_en_place']} · candidat {R['log_loss_lignes_candidat']} "
              f"(gain {R['gain']:+.4f} ± {R['erreur_type']}) · score en sets {R['ecart_sets']:+.4f}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
