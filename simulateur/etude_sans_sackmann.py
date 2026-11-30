#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_sans_sackmann.py — paquet 592 (30/11/2026, Lucas : « faisons l'étude si tu penses que c'est nécessaire »).
L'algo peut-il se passer COMPLÈTEMENT de l'archive Sackmann (licence non commerciale) pour l'Elo ?

Depuis les paquets 585 et 591, l'Elo, l'Elo service / retour et les profils lisent nos feuilles depuis 2023 (Challenger :
2024) ; l'archive ne sert plus qu'à l'historique d'AVANT et à l'ITF femmes jusqu'en mai 2026. Question : sans elle, le
classement de départ est-il trop pauvre ?

RÈGLE ÉCRITE LE 30/11/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Deux historiques, même moteur, mêmes réglages (Elo de production, elo.de_production ; Elo service / retour avec son η
  appris sur la première période pour chacun) :
    B (en place)  : l'historique B de l'étude 531 (l'archive avant 2023 — Challenger 2024 — et l'ITF ; nos feuilles
                    ensuite) + nos résultats ITF hommes, et ITF femmes après la fin de l'archive, comme la production ;
    C (candidat)  : AUCUNE ligne de l'archive : nos feuilles (anciennes et du jour) + tous nos résultats ITF (hommes depuis
                    juin 2024, femmes depuis mai 2026). Un joueur jamais vu part du départ de production de son niveau.
  Matchs jugés : ceux de l'étude 531 (présents dans l'archive et nos feuilles, même vainqueur), ATP, WTA, Challenger,
  dont les deux joueurs ont au moins 5 matchs dans B (ce que la production jugerait) — AUCUN filtre sur C : son manque de
  connaissance est justement ce qu'on mesure.
  Périodes (après au moins un an de nos feuilles partout) : P1 du 01/01/2025 au 31/08/2025, P2 du 01/09/2025 au 31/05/2026.
  Mesure : log loss du vainqueur, circuit par circuit, pour l'Elo résultats et pour l'Elo service / retour.
  Décision (non-infériorité, le changement vient de la licence) : C remplace B si, pour les deux composantes et chaque
  circuit avec au moins 1 000 matchs jugés dans CHAQUE période, C n'est pas pire de plus de 0,001 sur P1 ET sur P2.
  Sinon on garde B, et le rapport dit où C perd (souvent : les joueurs que seule l'archive connaissait).
Aucune cote. Seuls des comptes et des log loss sont affichés.

Usage : python simulateur/etude_sans_sackmann.py /tmp/sackmann [racine]
Sortie : simulateur/rapport_sans_sackmann.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import donnees  # noqa: E402
import elo as E  # noqa: E402
import etude_nos_donnees_2023 as EN  # noqa: E402

D = dt.date
P1 = (D(2025, 1, 1), D(2025, 8, 31))
P2 = (D(2025, 9, 1), D(2026, 5, 31))
SEUIL, N_MIN, CONNU_MIN = 0.001, 1000, 5
ETAS = EN.ETAS
SORTIE = os.path.join(ICI, 'rapport_sans_sackmann.json')


def periode(d):
    if P1[0] <= d <= P1[1]:
        return 'P1'
    if P2[0] <= d <= P2[1]:
        return 'P2'
    return None


def evenements(lignes, cle, ordre_id='id'):
    out = []
    for m in lignes:
        g, p = cle(m.get('nom_g')), cle(m.get('nom_p'))
        if g and p and g != p:
            out.append(EN._evt(m['date'], m, g, p, m.get('gc', m.get('niveau') == 'G'), (m.get('tour', 0), m.get(ordre_id) or 0)))
    return out


def historiques(S, F, itf, lien, cle):
    """(B, C) : événements triés par jour."""
    fin = max(s['date'] for s in S)
    _, B = EN.sources(S, F, lien, cle)
    B = B + evenements([m for m in itf if m['circuit'] != 'ITF' or m['date'] > fin], cle)
    C = evenements(F, cle) + evenements(itf, cle)
    B.sort(key=lambda e: (e[0], e[1]))
    C.sort(key=lambda e: (e[0], e[1]))
    return B, C


def juges(Q):
    """Matchs de l'étude 531 replacés dans les périodes de cette étude."""
    return [q[:7] + (periode(q[1]),) for q in Q if periode(q[1])]


def comparer(Q, rb, rc):
    """{période: {circuit: {n, ll_B, ll_C, ecart (C − B), erreur_type}}} — seuls les joueurs connus de B filtrent."""
    acc = collections.defaultdict(list)
    for q in Q:
        b, c = rb.get(q[0]), rc.get(q[0])
        if not b or not c or min(b[1], b[2]) < CONNU_MIN:
            continue
        acc[(q[7], q[4])].append((EN._ll(b[0]), EN._ll(c[0])))
    out = {}
    for (per, circ), L in sorted(acc.items()):
        n = len(L)
        lb, lc = sum(x for x, _ in L) / n, sum(y for _, y in L) / n
        d = [y - x for x, y in L]
        md = sum(d) / n
        et = math.sqrt(sum((x - md) ** 2 for x in d) / max(n - 1, 1) / n) if n > 1 else None
        out.setdefault(per, {})[circ] = {'n': n, 'll_B': round(lb, 5), 'll_C': round(lc, 5), 'ecart': round(lc - lb, 5),
                                         'erreur_type': round(et, 5) if et is not None else None}
    return out


def decider(comp):
    detail, decisifs, perd = {}, 0, []
    for nom, cp in comp.items():
        for c in EN.CIRCUITS:
            a, b = (cp.get('P1') or {}).get(c), (cp.get('P2') or {}).get(c)
            if not a or not b or a['n'] < N_MIN or b['n'] < N_MIN:
                detail[f'{nom} {c}'] = 'pas assez de matchs jugés'
                continue
            decisifs += 1
            if a['ecart'] > SEUIL or b['ecart'] > SEUIL:
                perd.append(f'{nom} {c}')
                detail[f'{nom} {c}'] = 'C pire'
            else:
                detail[f'{nom} {c}'] = 'C pas pire'
    if not decisifs:
        return 'pas assez de matchs : rien ne change', detail
    if perd:
        return "garder l'archive pour l'historique d'avant (C pire : " + ', '.join(perd) + ')', detail
    return "l'Elo peut se passer de l'archive Sackmann", detail


def ll_periode(Q, r, per):
    L = [EN._ll(r[q[0]][0]) for q in Q if q[7] == per and q[0] in r]
    return sum(L) / len(L) if L else float('inf')


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    S = donnees.charger(archive, 2016)
    F = EN.feuilles_toutes(racine)
    if not S or not F:
        print('::error::archive ou feuilles absentes')
        return 1
    import backtest_pronostic as BP
    itf = BP.resultats_itf(racine, {f.get('id') for f in F if f.get('id')})
    alias = EN.alias_communs(racine, S, F)
    cle = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    lien = EN.apparier(S, F, cle)
    Q, _ = EN.requetes(S, F, lien, cle)
    Q = juges(Q)
    B, C = historiques(S, F, itf, lien, cle)
    print(f'Historique B : {len(B)} · C : {len(C)} · résultats ITF : {len(itf)} · matchs jugés : {len(Q)}', flush=True)
    comp = {'Elo résultats': comparer(Q, EN.rejouer_elo(B, Q, racine), EN.rejouer_elo(C, Q, racine))}
    meilleurs = {}
    for nom, ev in (('B', B), ('C', C)):
        res = {eta: EN.rejouer_sr(ev, Q, eta) for eta in ETAS}
        eta = min(ETAS, key=lambda e: ll_periode(Q, res[e], 'P1'))
        meilleurs[nom] = res[eta]
        print(f'η appris pour {nom} : {eta}', flush=True)
    comp['Elo service / retour'] = comparer(Q, meilleurs['B'], meilleurs['C'])
    verdict, detail = decider(comp)
    for nom, cp in comp.items():
        print(f'— {nom} (log loss B → C, écart C − B)')
        for per in ('P1', 'P2'):
            for c, v in (cp.get(per) or {}).items():
                print(f"  {per} {c:3s} n={v['n']:6d}  {v['ll_B']:.4f} → {v['ll_C']:.4f}  ({v['ecart']:+.4f} ± {v['erreur_type']})")
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 592,
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(), 'matchs_juges': len(Q),
           'historique_B': len(B), 'historique_C': len(C), 'resultats_itf': len(itf), 'comparaison': comp,
           'verdict': verdict, 'detail': detail}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
