#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_profils_nos_donnees.py — paquet 588 (30/11/2026, Lucas : « Fais 1-2-3 »). Les PROFILS DE SERVICE peuvent-ils,
comme l'Elo (paquet 585), passer sur nos feuilles à la place de l'archive Sackmann depuis 2023 ?

RÈGLE ÉCRITE LE 30/11/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Deux historiques, mêmes réglages des profils que la production (simulateur/choix_simulation.json) :
    A (en place)  : l'archive jusqu'à sa fin, puis nos feuilles d'après (sans les doublons de fin d'archive, 587) ;
    B (candidat)  : l'historique B de l'étude 531 (simulateur/nos_donnees.py : l'archive avant 2023 — Challenger 2024 —
                    et l'ITF ; nos feuilles ensuite), puis nos feuilles d'après.
  Matchs jugés : les mêmes que l'étude 531 (présents dans les deux sources, même vainqueur, ATP / WTA / Challenger),
  avec la feuille réelle du match (nos feuilles : la même vérité pour A et B).
  Pour chaque joueur, son profil d'avant le match (tournois finis avant le jour du match) donne cinq taux au service :
  % de 1re balle (f), aces par 1re balle (a), points gagnés derrière la 1re (w1), doubles fautes par 2e balle (d),
  points gagnés quand la 2e est jouée (w2j). Mesure : log loss PAR BALLE de chaque taux face aux comptes réels du
  match. Un joueur n'est jugé que si son profil compte au moins 100 balles de service effectives dans A ET dans B.
  Apprentissage : du 01/07/2023 (Challenger : 01/07/2024) au 31/12/2024. Jugement : du 01/01/2025 au 31/05/2026.
  Décision (non-infériorité : le changement vient de la licence) : B remplace A si, pour chaque taux et chaque circuit
  avec au moins 1 000 matchs jugés, B n'est pas pire de plus de 0,001 par balle sur le jugement ET sur l'apprentissage.
  Sinon on garde A, et le rapport dit où B perd. Un circuit sous 1 000 matchs jugés ne décide rien.
  Les styles descriptifs (affichés seulement, sans effet sur le %) suivront la même décision.
Aucune cote. Seuls des comptes et des log loss sont affichés.

Usage : python simulateur/etude_profils_nos_donnees.py /tmp/sackmann [racine]
Sortie : simulateur/rapport_profils_nos_donnees.json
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
import nos_donnees as ND  # noqa: E402
import profils_service as PS  # noqa: E402

TAUX_JUGES = ('f', 'a', 'w1', 'd', 'w2j')
BALLES_MIN = 100
SEUIL, N_MIN = 0.001, 1000
SORTIE = os.path.join(ICI, 'rapport_profils_nos_donnees.json')


def reglages(racine):
    try:
        with open(os.path.join(racine, 'simulateur', 'choix_simulation.json'), encoding='utf-8') as f:
            r = (json.load(f).get('profils_hierarchiques') or {})
    except (OSError, ValueError):
        r = {}
    r = r if r.get('adopte') else {}
    return r.get('demi_vie', PS.DEMI_VIE), r.get('prior_mult', 1.0)


def pertes(evts, Q, F, cle, demi_vie, prior_mult):
    """{(j, côté): (n_eff, {taux: (somme des pertes, balles)})} — profils d'avant chaque match jugé."""
    P = PS.Profils(demi_vie, prior_mult)
    evts = sorted((m for m in evts if m.get('detail')), key=lambda m: m['fin'])
    out, i = {}, 0
    for q in sorted(Q, key=lambda q: q[1]):
        j, jour, g, p, c, s = q[:6]
        while i < len(evts) and evts[i]['fin'] < jour:
            m = evts[i]
            P.ajouter(m, cle(m['nom_g']), cle(m['nom_p']))
            i += 1
        det = F[j].get('detail')
        if not det:
            continue
        for cote, joueur, moi, adv in (('g', g, det['w'], det['l']), ('p', p, det['l'], det['w'])):
            prof, n_eff = P.profil(joueur, c, s, jour)
            v = PS.sommes_du_match(moi, adv)
            L = {}
            for k in TAUX_JUGES:
                num, den = PS._val(v, PS.TAUX[k][0]), PS._val(v, PS.TAUX[k][1])
                if den <= 0 or num < 0 or num > den:
                    continue
                x = min(max(prof[k], 1e-6), 1 - 1e-6)
                L[k] = (-(num * math.log(x) + (den - num) * math.log(1 - x)), den)
            out[(j, cote)] = (n_eff, L)
    return out


def comparer(Q, ra, rb):
    """{période: {circuit: {taux: {n, ll_A, ll_B, ecart}}}} — log loss par balle, joueurs connus des deux côtés."""
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    matchs = collections.defaultdict(set)
    for q in Q:
        for cote in ('g', 'p'):
            a, b = ra.get((q[0], cote)), rb.get((q[0], cote))
            if not a or not b or min(a[0], b[0]) < BALLES_MIN:
                continue
            for k in TAUX_JUGES:
                if k in a[1] and k in b[1]:
                    x = acc[(q[7], q[4], k)]
                    x[0] += a[1][k][0]
                    x[1] += b[1][k][0]
                    x[2] += a[1][k][1]
                    matchs[(q[7], q[4], k)].add(q[0])
    out = {}
    for (per, c, k), (la, lb, n) in sorted(acc.items()):
        if n <= 0:
            continue
        out.setdefault(per, {}).setdefault(c, {})[k] = {
            'n': len(matchs[(per, c, k)]), 'balles': int(n), 'll_A': round(la / n, 5), 'll_B': round(lb / n, 5),
            'ecart': round((lb - la) / n, 5)}
    return out


def decider(comp):
    detail, decisifs, perd = {}, 0, []
    for c in EN.CIRCUITS:
        for k in TAUX_JUGES:
            j = ((comp.get('jugement') or {}).get(c) or {}).get(k)
            a = ((comp.get('apprentissage') or {}).get(c) or {}).get(k)
            if not j or j['n'] < N_MIN or not a:
                detail[f'{c} {k}'] = 'pas assez de matchs jugés'
                continue
            decisifs += 1
            if j['ecart'] > SEUIL or a['ecart'] > SEUIL:
                perd.append(f'{c} {k}')
                detail[f'{c} {k}'] = 'B pire'
            else:
                detail[f'{c} {k}'] = 'B pas pire'
    if not decisifs:
        return 'pas assez de matchs : rien ne change', detail
    if perd:
        return 'garder Sackmann pour les profils (B pire : ' + ', '.join(perd) + ')', detail
    return 'profils de service sur nos feuilles depuis 2023', detail


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    S = donnees.charger(archive, 2016)
    F = EN.feuilles_toutes(racine)
    if not S or not F:
        print('::error::archive ou feuilles absentes')
        return 1
    fin = max(s['date'] for s in S)
    alias = EN.alias_communs(racine, S, F)
    cle = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    lien = EN.apparier(S, F, cle)
    Q, desaccords = EN.requetes(S, F, lien, cle)
    import feuilles as FE
    apres = [f for f in F if f['date'] > fin]
    A = S + FE.apres_archive(S, apres, racine)
    os.environ.pop('NOS_DONNEES', None)
    B = ND.historique(S, racine) + apres
    hl, pm = reglages(racine)
    print(f'Matchs jugés : {len(Q)} · historique A {len(A)} · B {len(B)} · demi-vie {hl} · rappel ×{pm}', flush=True)
    comp = comparer(Q, pertes(A, Q, F, cle, hl, pm), pertes(B, Q, F, cle, hl, pm))
    verdict, detail = decider(comp)
    for per in ('apprentissage', 'jugement'):
        for c, d in (comp.get(per) or {}).items():
            print(f'  {per:13s} {c:3s} ' + ' · '.join(f"{k} n={v['n']} {v['ll_A']:.4f}→{v['ll_B']:.4f} ({v['ecart']:+.4f})"
                                                     for k, v in d.items()))
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 588,
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'matchs_juges': len(Q), 'vainqueurs_en_desaccord': desaccords, 'comparaison': comp,
           'verdict': verdict, 'detail': detail}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
