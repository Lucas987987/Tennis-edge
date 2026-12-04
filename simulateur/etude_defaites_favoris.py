#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_defaites_favoris.py — POURQUOI NOS FAVORIS ONT PERDU, CIRCUIT PAR CIRCUIT (04/12/2026, paquet 688, Lucas : « On va
pouvoir étudier pourquoi les favoris ont perdu »).

Matière : tous les pronostics PUBLIÉS et jugés depuis le lancement (Tennis_Edge_Lab/live/pronostics_resultats.json) —
le % affiché avant le match, le résultat, la feuille de match réelle contre la feuille prévue (diagnostic). Les causes et
les repères sont ceux de defaites_favoris.py (paquet 581), mais ici : TOUTE la période (pas 30 jours) et CHAQUE CIRCUIT
SÉPARÉMENT (la section 581 mélangeait les circuits pour les repères d'avant-match).

RÈGLE ÉCRITE LE 04/12/2026, AVANT TOUT CALCUL — elle ne bouge plus :
  Favori = joueur à qui l'algo donnait plus de 50 %. Matchs interrompus (abandon, forfait) mis à part et comptés.
  1. BILAN par circuit : favoris, défaites, défaites attendues Σ(1 − p), écart et erreur type √Σ p(1 − p). Par tranche
     (50–60, 60–70, 70–80, 80 % et plus) : une tranche d'au moins 100 matchs est SIGNALÉE si |réel − annoncé| > 2 erreurs
     types. Descriptif.
  2. SIGNATURE D'UNE DÉFAITE (pendant le match) : pour chaque cause mesurée, sa part dans les défaites et sa part dans les
     victoires des favoris (même mesure). Descriptif : une cause aussi fréquente dans les victoires n'explique rien.
  3. REPÈRES CONNUS AVANT LE MATCH (annonce serrée, favori / outsider peu documenté, fiabilité fragile, simulation contre,
     Elo contre, fatigue) : sur TOUS les favoris du circuit qui ont le repère, % annoncé, % gagné, écart, erreur type
     √Σ p(1 − p) / n.
       • moins de 300 favoris avec le repère : TROP TÔT, rien n'est dit ;
       • au moins 300, |écart| ≥ 3 points et > 2 erreurs types : PISTE — proposée à Lucas pour une étude sur l'archive
         (apprendre 2018–2022, juger une fois 2023 → juin 2026, au moins 1 000 matchs, gain de log loss ≥ 0,001 à plus de
         2 erreurs types et même sens dans les deux périodes, ce circuit seul) ;
       • sinon : RIEN (le repère ne trompe pas l'algo sur ce circuit).
  Rien ne change dans l'algo par ce paquet. Aucune cote, aucun nom : des comptes et des taux.

Usage : python simulateur/etude_defaites_favoris.py [racine]     Sortie : simulateur/rapport_defaites_favoris.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import defaites_favoris as DF  # noqa: E402

CIRCUITS = ('ATP', 'WTA', 'CH')
TRANCHES = ((0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.01))
N_TRANCHE, N_REPERE, ECART_REPERE = 100, 300, 3.0
SORTIE = 'rapport_defaites_favoris.json'


def _se(ps):
    return math.sqrt(sum(p * (1 - p) for p in ps))


def etudier(resultats, minutes=None):
    par = {c: {'fav': [], 'interrompus': 0} for c in CIRCUITS}
    for m in (resultats or {}).get('matchs') or []:
        c = m.get('circuit')
        r = m.get('reel') or {}
        fv = DF.favori(m)
        if c not in par or not fv or r.get('gagnant') not in ('home', 'away'):
            continue
        if r.get('interrompu'):
            par[c]['interrompus'] += 1
            continue
        cote, p = fv
        gagne = r['gagnant'] == cote
        pm = DF.pendant_match(m, cote) if not gagne else {k: v for k, v in DF.pendant_match(m, cote).items() if k != 'rien_d_anormal'}
        par[c]['fav'].append({'p': p, 'gagne': gagne, 'avant': list(DF.avant_match(m, cote, p, minutes)), 'pendant': list(pm)})
    out = {}
    for c, d in par.items():
        F = d['fav']
        if not F:
            continue
        ps = [x['p'] for x in F]
        att, defa = sum(1 - p for p in ps), sum(1 for x in F if not x['gagne'])
        se = _se(ps)
        tr = []
        for a, b in TRANCHES:
            T = [x for x in F if a <= x['p'] < b]
            if not T:
                continue
            ann, reel, s_ = sum(x['p'] for x in T) / len(T), sum(x['gagne'] for x in T) / len(T), _se([x['p'] for x in T]) / len(T)
            tr.append({'tranche': f'{int(a * 100)}-{min(100, int(b * 100))}', 'n': len(T), 'annonce_pct': round(100 * ann, 1), 'reel_pct': round(100 * reel, 1),
                       'erreur_type_pts': round(100 * s_, 1), 'signalee': len(T) >= N_TRANCHE and abs(reel - ann) > 2 * s_})
        D, V = [x for x in F if not x['gagne']], [x for x in F if x['gagne']]
        causes = collections.Counter(k for x in D for k in x['pendant'])
        causes_v = collections.Counter(k for x in V for k in x['pendant'])
        sig = {k: {'defaites_pct': round(100 * causes[k] / len(D), 1) if D else None, 'victoires_pct': round(100 * causes_v[k] / len(V), 1) if V else None}
               for k in sorted(set(causes) | set(causes_v), key=lambda k: -causes[k])}
        rep = {}
        for k in DF.AVANT_MATCH:
            R = [x for x in F if k in x['avant']]
            if not R:
                rep[k] = {'n': 0, 'verdict': 'trop tôt'}
                continue
            ann, reel = sum(x['p'] for x in R) / len(R), sum(x['gagne'] for x in R) / len(R)
            s_ = _se([x['p'] for x in R]) / len(R)
            ec = 100 * (reel - ann)
            v = 'trop tôt' if len(R) < N_REPERE else ('piste' if abs(ec) >= ECART_REPERE and abs(reel - ann) > 2 * s_ else 'rien')
            rep[k] = {'n': len(R), 'annonce_pct': round(100 * ann, 1), 'gagne_pct': round(100 * reel, 1), 'ecart_pts': round(ec, 1),
                      'erreur_type_pts': round(100 * s_, 1), 'verdict': v}
        out[c] = {'favoris': len(F), 'defaites': defa, 'defaites_attendues': round(att, 1), 'ecart_defaites': round(defa - att, 1),
                  'erreur_type_defaites': round(se, 1), 'interrompus': d['interrompus'], 'tranches': tr, 'signature': sig, 'reperes': rep}
    return out


def texte(R):
    L = []
    for c in CIRCUITS:
        x = R.get(c)
        if not x:
            continue
        L.append(f"== {c} : {x['favoris']} favoris, {x['defaites']} défaites pour {x['defaites_attendues']} attendues "
                 f"(écart {x['ecart_defaites']:+.1f} ± {x['erreur_type_defaites']:.1f}) · {x['interrompus']} matchs interrompus à part")
        for t in x['tranches']:
            L.append(f"   {t['tranche']} % : {t['n']} matchs, annoncé {t['annonce_pct']} %, réel {t['reel_pct']} % (± {t['erreur_type_pts']})"
                     + (' ← SIGNALÉE' if t['signalee'] else ''))
        L.append('   signature d\'une défaite (part des défaites / part des victoires) :')
        for k, v in x['signature'].items():
            L.append(f"     {k:<22} {v['defaites_pct']} % / {v['victoires_pct']} %")
        L.append('   repères connus avant le match (n, annoncé → gagné, écart ± erreur type, verdict) :')
        for k, v in x['reperes'].items():
            L.append(f"     {k:<22} n={v['n']}" + (f", {v['annonce_pct']} → {v['gagne_pct']} %, {v['ecart_pts']:+.1f} ± {v['erreur_type_pts']} pts" if v['n'] else '') + f" · {v['verdict']}")
    pistes = [f"{c} : {k}" for c in CIRCUITS for k, v in ((R.get(c) or {}).get('reperes') or {}).items() if v['verdict'] == 'piste']
    L.append('Verdict : ' + ('pistes à étudier sur l\'archive — ' + ' ; '.join(pistes) if pistes else 'aucune piste : rien ne change dans l\'algo'))
    return '\n'.join(L), pistes


def main(argv):
    racine = argv[1] if len(argv) > 1 else '.'
    with open(os.path.join(racine, 'Tennis_Edge_Lab/live/pronostics_resultats.json'), encoding='utf-8') as f:
        res = json.load(f)
    try:
        minutes = DF.minutes_par_joueur(racine)
    except Exception:                                    # sans feuilles : le repère « fatigue » reste vide
        minutes = None
    R = etudier(res, minutes)
    t, pistes = texte(R)
    print(t)
    with open(os.path.join(ICI, SORTIE), 'w', encoding='utf-8') as f:
        json.dump({'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 688,
                   'regle': __doc__.split('RÈGLE')[1].split('Usage')[0].strip(), 'circuits': R, 'pistes': pistes}, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main(sys.argv)
