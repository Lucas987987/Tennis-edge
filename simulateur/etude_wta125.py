#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_wta125.py — paquet 649 (03/12/2026, Lucas : « oui lance. Maintenant que l'on diffuse on doit être sûr du résultat »).
Les % de l'algo sont-ils aussi justes sur les WTA 125 que sur le reste ? Les WTA 125 entrent sur le site depuis le paquet
644 ; leurs résultats nourrissaient déjà l'Elo (nos feuilles, comptées en WTA), mais aucun pronostic n'en avait été publié.

REJEU « COMME EN PRODUCTION » : historique B des études 531 / 592 (l'archive avant 2023 et l'ITF, nos feuilles ensuite, nos
résultats ITF), Elo de production (elo.de_production). Chaque match est pronostiqué avec le classement d'AVANT son jour
(les matchs du jour ne comptent qu'après) : rien ne regarde le futur. Mesure sur le % Elo du vainqueur, la composante
principale du % publié (le mélange avec la simulation et les corrections du site ne sont pas rejoués ici).

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Matchs jugés : nos feuilles terminées normalement (ni abandon, ni forfait), dont les deux joueuses ont au moins 5 matchs
  dans l'historique au moment du match (ce que la production juge « connu »). Groupes : WTA 125 (catégorie TennisApi),
  WTA principale, Challenger (pour comparer).
  Périodes : P1 du 01/01/2024 au 31/05/2025, P2 du 01/06/2025 à la dernière feuille.
  Mesures par groupe et période : matchs, vainqueurs trouvés, log loss, Brier, et la CALIBRATION : par tranche de 5 points
  du % donné à la favorite, % annoncé moyen contre part de victoires réelle ; écart global = victoires réelles − annoncé.
  Verdict pour les WTA 125 (au moins 300 matchs jugés dans CHAQUE période) :
    • |écart| ≤ 2 points sur P1 ET sur P2 → « les % tiennent sur les WTA 125 » ;
    • écart < −2 points sur les deux → « trop sûr de lui sur les WTA 125 » (la favorite gagne moins que prévu) ;
    • écart > +2 points sur les deux → « trop prudent sur les WTA 125 » ;
    • sinon → « pas net : à suivre en direct, rien ne change ».
  Rien ne change dans l'algo sans une décision de Lucas ; la WTA principale et le Challenger sont publiés pour comparer.
Aucune cote, aucun nom de joueuse : seuls des comptes, des log loss, des Brier et des taux sont publiés.

Usage : python simulateur/etude_wta125.py /tmp/sackmann [racine]
Sortie : simulateur/rapport_wta125.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

D = dt.date
P1 = (D(2024, 1, 1), D(2025, 5, 31))
P2_DEBUT = D(2025, 6, 1)
CONNU_MIN, N_MIN, ECART_MAX = 5, 300, 0.02
TRANCHES = [(0.50 + 0.05 * i, 0.55 + 0.05 * i) for i in range(9)] + [(0.95, 1.0001)]
GROUPES = ('WTA 125', 'WTA', 'CH')
SORTIE = os.path.join(ICI, 'rapport_wta125.json')


def periode(d):
    if P1[0] <= d <= P1[1]:
        return 'P1'
    if d >= P2_DEBUT:
        return 'P2'
    return None


def categories(racine):
    """{id de feuille: catégorie TennisApi} (« WTA 125 », « WTA », « Challenger »…)."""
    import feuilles as FE
    return {r.get('id'): str(r.get('categorie') or '') for r in FE.lire(racine) + FE.lire_archive(racine) if r.get('id') is not None}


def groupe(circuit, categorie):
    c = categorie.lower()
    if circuit == 'WTA' and 'wta' in c and '125' in c:
        return 'WTA 125'
    if circuit in ('WTA', 'CH'):
        return circuit
    return None


def requetes(F, cat, cle):
    """[(j, jour, gagnante, perdante, groupe, surface, sets gagnants, période)] des feuilles jugées."""
    out = []
    for j, f in enumerate(F):
        per = periode(f['date'])
        g_ = groupe(f['circuit'], cat.get(f.get('id'), ''))
        if per is None or g_ is None or not f.get('complet'):
            continue
        g, p = cle(f['nom_g']), cle(f['nom_p'])
        if not g or not p or g == p:
            continue
        out.append((j, f['date'], g, p, g_, f['surface'], 3 if f.get('bo') == 5 else 2, per))
    out.sort(key=lambda q: q[1])
    return out


def mesurer(L):
    """L = [p du vainqueur] → mesures (vainqueurs trouvés, log loss, Brier, calibration de la favorite)."""
    n = len(L)
    if not n:
        return {'n': 0}
    trouves = sum(1.0 if p > 0.5 else 0.5 if p == 0.5 else 0.0 for p in L)
    ll = sum(-math.log(min(max(p, 1e-6), 1 - 1e-6)) for p in L) / n
    brier = sum((1 - p) ** 2 for p in L) / n
    fav = [(max(p, 1 - p), p > 0.5) for p in L if p != 0.5]
    case = lambda q: min(len(TRANCHES) - 1, int((q - 0.5) * 20 + 1e-9))  # noqa: E731  (tranches de 5 points, sans arrondi flottant)
    tr = []
    for i, (a, b) in enumerate(TRANCHES):
        x = [(q, g) for q, g in fav if case(q) == i]
        if x:
            tr.append({'tranche': f"{round(100 * a)}–{min(100, round(100 * b))}", 'n': len(x),
                       'annonce': round(sum(q for q, _ in x) / len(x), 4), 'reel': round(sum(1 for _, g in x if g) / len(x), 4)})
    ann = sum(q for q, _ in fav) / len(fav) if fav else None
    reel = sum(1 for _, g in fav if g) / len(fav) if fav else None
    return {'n': n, 'vainqueurs_trouves': round(trouves / n, 4), 'log_loss': round(ll, 5), 'brier': round(brier, 5),
            'favorite_annoncee': round(ann, 4) if ann is not None else None, 'favorite_reelle': round(reel, 4) if reel is not None else None,
            'ecart': round(reel - ann, 4) if fav else None, 'calibration': tr}


def resultats(Q, r):
    acc = collections.defaultdict(list)
    for q in Q:
        x = r.get(q[0])
        if not x or min(x[1], x[2]) < CONNU_MIN:
            continue
        acc[(q[7], q[4])].append(x[0])
    return {per: {g: mesurer(acc.get((per, g), [])) for g in GROUPES} for per in ('P1', 'P2')}


def decider(R):
    a, b = R['P1']['WTA 125'], R['P2']['WTA 125']
    if a.get('n', 0) < N_MIN or b.get('n', 0) < N_MIN:
        return f"pas assez de matchs WTA 125 jugés (au moins {N_MIN} par période) : à suivre en direct, rien ne change"
    ea, eb = a['ecart'], b['ecart']
    if abs(ea) <= ECART_MAX and abs(eb) <= ECART_MAX:
        return 'les % tiennent sur les WTA 125'
    if ea < -ECART_MAX and eb < -ECART_MAX:
        return 'trop sûr de lui sur les WTA 125 (la favorite gagne moins que prévu)'
    if ea > ECART_MAX and eb > ECART_MAX:
        return 'trop prudent sur les WTA 125 (la favorite gagne plus que prévu)'
    return 'pas net : à suivre en direct, rien ne change'


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    import donnees
    import elo as E
    import etude_nos_donnees_2023 as EN
    import etude_sans_sackmann as ES
    import backtest_pronostic as BP
    S = donnees.charger(archive, 2016)
    F = EN.feuilles_toutes(racine)
    if not S or not F:
        print('::error::archive ou feuilles absentes')
        return 1
    itf = BP.resultats_itf(racine, {f.get('id') for f in F if f.get('id')})
    alias = EN.alias_communs(racine, S, F)
    cle = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    lien = EN.apparier(S, F, cle)
    B, _ = ES.historiques(S, F, itf, lien, cle)
    Q = requetes(F, categories(racine), cle)
    print(f"Historique : {len(B)} matchs · matchs jugés : {len(Q)} "
          f"({dict(collections.Counter(q[4] for q in Q))})", flush=True)
    R = resultats(Q, EN.rejouer_elo(B, Q, racine))
    verdict = decider(R)
    for per in ('P1', 'P2'):
        for g in GROUPES:
            v = R[per][g]
            if v.get('n'):
                print(f"  {per} {g:7s} n={v['n']:5d}  trouvés {100 * v['vainqueurs_trouves']:.1f} %  log loss {v['log_loss']:.4f}"
                      f"  Brier {v['brier']:.4f}  favorite : annoncé {100 * v['favorite_annoncee']:.1f} % · réel "
                      f"{100 * v['favorite_reelle']:.1f} % (écart {100 * v['ecart']:+.1f} pts)")
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 649,
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(), 'historique': len(B),
           'matchs_juges': dict(collections.Counter(q[4] for q in Q)), 'resultats': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
