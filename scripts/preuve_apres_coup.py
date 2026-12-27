#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/preuve_apres_coup.py — paquet 1126 (26/12/2026). LA PREUVE : CE QUE L'ALGO AVAIT DIT, ET LA COTE APRÈS COUP.

Lucas, 26/12/2026 : « repérer quand l'algo met tel pourcentage, il réussit telle fois, et récupérer la cote après coup
[…] genre l'algo avait dit 70 %, c'est arrivé, là la cote elle était à 1,30 » ; et le radar : « la meilleure
pourcentage de chance avec une cote à 1,50, avec une cote à 2 ». PRIVÉ (Telegram et coffre) : rien ne va sur le site.
L'algo reste indépendant des cotes : elles sont lues APRÈS, seulement pour mesurer.

CE QUI EXISTAIT : /accuracy (public) dit combien de fois ça arrive ; l'étude 1108 compare Brier et log loss à la clôture.
Aucun ne donnait, tranche par tranche, la cote moyenne et ce que ça aurait donné. Mêmes échantillons que 1108
(etude_tennis_face_cloture.charger_echantillons), jamais mélangés : « figes » (publié avant le match) et « rejeu »
(hors échantillon). ATP, WTA, Challenger, chacun à part ; ITF exclu.

RÈGLE ÉCRITE AVANT DE LANCER (26/12/2026) — elle ne change plus
  A. TRANCHES : le favori de l'algo (≥ 50 %), par tranche de 10 points, par circuit : matchs, % annoncé, % arrivé, cote
     de clôture moyenne, % que disait la cote (marge retirée), et le résultat pour 100 € sur chaque match (IC95).
  B. RADAR : autour d'une cote visée (1,50 : 1,40–1,60 ; 2 : 1,85–2,15 ; 3 : 2,70–3,30), chaque jour et sur chaque
     circuit, le côté auquel l'algo donne le plus haut % (au moins deux côtés possibles ce jour-là).
     Mêmes colonnes, à côté de TOUS les côtés à cette cote.
  C. DÉSACCORD : le même favori de l'algo, selon que son % dépasse la cote d'au moins 5 points, est à moins de 5 points,
     ou est en dessous d'au moins 5 points.
  D. TRANCHES DE COTE (ajout du 26/12/2026 au soir, paquet 1128, Lucas : « je veux analyser par tranche de cote. 1.1 1.2
     1.3 etc. » ; écrit avant de lancer, mais APRÈS avoir lu A, B et C sur ces mêmes matchs) : 1,00–1,10, 1,10–1,20, …
     jusqu'à 2,00, puis 2,00–2,50, 2,50–3,00, 3,00–4,00, 4,00 et plus (borne basse comprise, borne haute exclue).
     « tous » : chaque côté de chaque match à cette cote (l'algo n'y choisit rien : c'est le repère).
     « favori » : seulement quand ce côté est le favori de l'algo. Le verdict porte sur « favori ».
  E. NOUVEAUX MATCHS SEULEMENT (ajout du 27/12/2026, paquet 1130, Lucas : « Oui ») : trois pistes repérées sur les matchs
     jusqu'au 20/12, fixées AVANT de voir la suite, suivies sur les seuls pronostics publiés avant le match (« figes »),
     matchs joués à partir du 27/12/2026, ATP, WTA et Challenger ensemble : le favori de l'algo à une cote de 1,20–1,30 ;
     le favori de l'algo à une cote de 1,90–2,00 ; le radar à 3. « tient » si n ≥ 200 et borne basse à 95 % au-dessus
     de 0 ; « ne tient pas » si n ≥ 200 sans cela ; sinon « trop tôt ». Aucune autre piste ne s'ajoute à cette liste.
  VERDICT d'une case : « prouvé » seulement si, dans CHACUN des deux échantillons, n ≥ 200 et la borne basse à 95 % du
     résultat pour 100 € est au-dessus de 0. « contre nous » si la borne haute est sous 0 dans un échantillon de
     n ≥ 200. Sinon « pas de preuve ». Beaucoup de cases sont regardées : même « prouvé » reste à confirmer sur les
     matchs suivants avant d'en parler. Les deux échantillons partagent une partie des matchs : ce n'est pas une double
     confirmation indépendante, c'est dit dans le message.
Journal public : des nombres de matchs seulement (scripts/discret.py).

Usage : python scripts/preuve_apres_coup.py --sortie DOSSIER (hors du dépôt) [--racine .] [--coffre] [--afficher]
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import etude_tennis_face_cloture as TF  # noqa: E402

PAQUET = 1126
ECH = ('figes', 'rejeu')
NOMS_ECH = {'figes': 'Publié avant le match', 'rejeu': 'Rejoué sans tricher'}
CIRCUITS = (TF.TOUS,) + TF.CIRCUITS
CIBLES = {'1,50': (1.40, 1.60), '2': (1.85, 2.15), '3': (2.70, 3.30)}
ECART = 0.05
COTES = [round(1 + i / 10, 1) for i in range(11)] + [2.5, 3.0, 4.0, float('inf')]   # 1128 : bornes des tranches de cote
N_VERDICT = 200
NOUVEAUX_DES = '2026-12-27'                          # 1130 : ne change plus
CLE_COFFRE = 'prive/etudes/preuve_apres_coup.json'
FAUX_PROCHE = 1e-9


def cotes_de(l: dict) -> tuple[float, float]:
    """Les deux cotes de clôture, retrouvées depuis le % sans marge et la marge gardés par l'étude 1108."""
    s = 1 + l['marge_pct'] / 100
    return 1 / (l['p_prop'] * s), 1 / ((1 - l['p_prop']) * s)


def cotes_cotes(lignes: list) -> list:
    """Les deux côtés de chaque match : jour, circuit, % de l'algo, % de la cote, cote, arrivé (0/1)."""
    out = []
    for l in lignes:
        ch, ca = cotes_de(l)
        base = {'jour': l['jour'], 'circuit': l['circuit']}
        out.append((dict(base, p=l['p_algo'], q=l['p_prop'], c=ch, y=l['y']),
                    dict(base, p=1 - l['p_algo'], q=1 - l['p_prop'], c=ca, y=1 - l['y'])))
    return out


def favoris(paires: list) -> list:
    return [h if h['p'] >= a['p'] else a for h, a in paires]


def mesure(L: list) -> dict:
    n = len(L)
    if not n:
        return {'n': 0}
    r = [100 * (x['y'] * x['c'] - 1) for x in L]
    m = sum(r) / n
    d = 1.96 * math.sqrt(sum((v - m) ** 2 for v in r) / (n - 1) / n) if n > 1 else None
    return {'n': n, 'annonce': round(100 * sum(x['p'] for x in L) / n, 1), 'arrive': round(100 * sum(x['y'] for x in L) / n, 1),
            'cote': round(sum(x['c'] for x in L) / n, 2), 'cote_dit': round(100 * sum(x['q'] for x in L) / n, 1),
            'pour100': round(m, 1), 'ic': [round(m - d, 1), round(m + d, 1)] if d is not None else None}


def par_tranche(paires: list) -> dict:
    G = collections.defaultdict(list)
    for x in favoris(paires):
        G[TF.tranche(x['p'])].append(x)
    return {k: mesure(G[k]) for k in sorted(G)}


def radar(paires: list) -> dict:
    out = {}
    cotes = [x for p in paires for x in p]
    for nom, (lo, hi) in CIBLES.items():
        L = [x for x in cotes if lo - FAUX_PROCHE <= x['c'] <= hi + FAUX_PROCHE]
        J = collections.defaultdict(list)
        for x in L:
            J[(x['jour'], x['circuit'])].append(x)
        out[nom] = {'radar': mesure([max(v, key=lambda x: x['p']) for v in J.values() if len(v) >= 2]), 'tous': mesure(L)}
    return out


def nom_cote(lo: float, hi: float) -> str:
    f = lambda v: f'{v:.2f}'.replace('.', ',')
    return f'{f(lo)} et plus' if math.isinf(hi) else f'{f(lo)}-{f(hi)}'


def par_cote(paires: list) -> dict:
    """1128 : chaque tranche de cote, tous les côtés puis les seuls favoris de l'algo."""
    fav = {id(x) for x in favoris(paires)}
    cotes = [x for p in paires for x in p]
    out = {}
    for lo, hi in zip(COTES, COTES[1:]):
        L = [x for x in cotes if lo - 1e-3 <= x['c'] < hi - 1e-3]      # la marge gardée est arrondie : 1,10 reste dans 1,10-1,20
        out[nom_cote(lo, hi)] = {'tous': mesure(L), 'favori': mesure([x for x in L if id(x) in fav])}
    return out


def desaccord(paires: list) -> dict:
    G = {'algo plus haut': [], 'd’accord': [], 'algo plus bas': []}
    for x in favoris(paires):
        e = x['p'] - x['q']
        G['algo plus haut' if e >= ECART else 'algo plus bas' if e <= -ECART else 'd’accord'].append(x)
    return {k: mesure(v) for k, v in G.items()}


def verdict(cases: list) -> str:
    """Une même case dans les deux échantillons (figés, rejeu)."""
    grandes = [c for c in cases if c and c.get('n', 0) >= N_VERDICT and c.get('ic')]
    if len(grandes) == len(ECH) and all(c['ic'][0] > 0 for c in grandes):
        return 'prouvé'
    if any(c['ic'][1] < 0 for c in grandes):
        return 'contre nous'
    return 'pas de preuve'


def nouveaux(lignes: list) -> dict:
    """1130 : les trois pistes fixées d'avance, sur les seuls matchs joués depuis NOUVEAUX_DES."""
    P = cotes_cotes([l for l in lignes if l['jour'] >= NOUVEAUX_DES])
    C = par_cote(P)
    pistes = {'Cote 1,20-1,30': C['1,20-1,30']['favori'], 'Cote 1,90-2,00': C['1,90-2,00']['favori'], 'Radar à 3': radar(P)['3']['radar']}
    for x in pistes.values():
        assez = x['n'] >= N_VERDICT and x.get('ic')
        x['verdict'] = 'trop tôt' if not assez else 'tient' if x['ic'][0] > 0 else 'ne tient pas'
    return {'depuis': NOUVEAUX_DES, 'matchs': len(P), 'pistes': pistes}


def message_nouveaux(doc: dict) -> str:
    """1130 : le premier Telegram privé du lundi, court."""
    x = doc['nouveaux']
    L = ['🆕 <b>Nouveaux matchs seulement</b> (tennis, privé)', f"{x['matchs']} matchs publiés à l'avance, avec une cote, depuis le 27/12/2026.", '']
    for nom, p in x['pistes'].items():
        signe = {'tient': '✅', 'ne tient pas': '❌'}.get(p['verdict'], '⏳')
        if not p['n']:
            L.append(f'{signe} <b>{nom}</b> : 0 / {N_VERDICT}')
            continue
        ic = f" (entre {_e(p['ic'][0])} et {_e(p['ic'][1])})" if p.get('ic') and p['n'] >= 30 else ''
        L.append(f"{signe} <b>{nom}</b> : {p['n']} / {N_VERDICT}, arrivé {_n(p['arrive'])} % (algo {_n(p['annonce'])} %) → {_e(p['pour100'])} pour 100 €{ic}, {p['verdict']}")
    return '\n'.join(L + ['', f'On juge à {N_VERDICT} matchs, pas avant. Rien ne va sur le site.'])


def calculer(echantillons: dict) -> dict:
    doc = {'paquet': PAQUET, 'echantillons': {}, 'verdicts': {}}
    for e in ECH:
        L = echantillons.get(e) or []
        doc['echantillons'][e] = {}
        for c in CIRCUITS:
            P = cotes_cotes([l for l in L if c == TF.TOUS or l['circuit'] == c])
            doc['echantillons'][e][c] = {'matchs': len(P), 'du': min((l['jour'] for l in L), default=None),
                                         'au': max((l['jour'] for l in L), default=None), 'tranches': par_tranche(P),
                                         'radar': radar(P), 'desaccord': desaccord(P), 'cotes': par_cote(P)}
    E = doc['echantillons']
    for c in CIRCUITS:
        V = {}
        for axe in ('tranches', 'desaccord'):
            for k in sorted({k for e in ECH for k in E[e][c][axe]}):
                V[f'{axe} {k}'] = verdict([E[e][c][axe].get(k) for e in ECH])
        for k in CIBLES:
            V[f'radar {k}'] = verdict([E[e][c]['radar'][k]['radar'] for e in ECH])
        for k in E[ECH[0]][c]['cotes']:                                  # 1128
            V[f'cote {k}'] = verdict([E[e][c]['cotes'][k]['favori'] for e in ECH])
        doc['verdicts'][c] = V
    doc['nouveaux'] = nouveaux(echantillons.get('figes') or [])                 # 1130
    return doc


def _n(v, d=0):
    return f'{v:.{d}f}'.replace('.', ',')


def _e(v):
    return f"{'+' if v > 0 else '-' if v < 0 else ''}{abs(v):.0f} €"


def _ligne(nom: str, x: dict) -> str:
    if not x.get('n'):
        return f'{nom} : aucun match'
    ic = f" (entre {_e(x['ic'][0])} et {_e(x['ic'][1])})" if x.get('ic') else ''
    return (f"{nom} : arrivé {_n(x['arrive'])} % sur {x['n']} (algo {_n(x['annonce'])} %, cote {_n(x['cote'], 2)} "
            f"= {_n(x['cote_dit'])} %) → {_e(x['pour100'])} pour 100 €{ic}")


def message(doc: dict) -> str:
    """Le Telegram privé : l'essentiel sur les trois circuits, puis ce qui passe ou casse par circuit."""
    L = ["🔎 <b>La preuve : la cote après coup</b> (tennis, privé)"]
    for e in ECH:
        x = doc['echantillons'][e][TF.TOUS]
        L += ['', f"<b>{NOMS_ECH[e]}</b> : {x['matchs']} matchs avec une cote" + (f", du {x['du']} au {x['au']}" if x['matchs'] else '')]
        if not x['matchs']:
            continue
        L += ["Quand l'algo dit…"] + [_ligne('• ' + k, v) for k, v in x['tranches'].items()]
        L += ['Le radar, meilleur % du jour à la cote…'] + [_ligne('• ' + k, v['radar']) for k, v in x['radar'].items()]
        L += ["Selon l'écart avec la cote"] + [_ligne('• ' + k, v) for k, v in x['desaccord'].items()]
    ok = [f'{c} · {k}' for c, V in doc['verdicts'].items() for k, v in V.items() if v == 'prouvé' and not k.startswith('cote ')]
    ko = [f'{c} · {k}' for c, V in doc['verdicts'].items() for k, v in V.items() if v == 'contre nous' and not k.startswith('cote ')]
    L += ['', '✅ <b>Prouvé</b> : ' + (', '.join(ok) if ok else 'rien pour le moment'),
          '❌ <b>Contre nous</b> : ' + (', '.join(ko) if ko else 'rien'),
          "« Prouvé » : au moins 200 matchs et un résultat au-dessus de 0 dans les deux séries, qui ont des matchs en commun. "
          "À confirmer sur les matchs suivants. Rien ne va sur le site."]
    return '\n'.join(x.replace('<100', '&lt;100') for x in L)


def message_cotes(doc: dict) -> str:
    """1128 : un second Telegram privé, une ligne courte par tranche de cote."""
    L = ["💶 <b>Par tranche de cote</b> (tennis, privé)", "Quand le favori de l'algo est à cette cote : ce qu'il disait, ce qui est arrivé, "
         "et le résultat pour 100 € à chaque fois. Entre crochets : tous les joueurs à cette cote, sans l'algo."]
    for e in ECH:
        x = doc['echantillons'][e][TF.TOUS]
        L += ['', f"<b>{NOMS_ECH[e]}</b> : {x['matchs']} matchs"]
        for k, v in x['cotes'].items():
            f, tous = v['favori'], v['tous']
            if not f.get('n'):
                continue
            ic = f" ({_e(f['ic'][0])} à {_e(f['ic'][1])})" if f.get('ic') and f['n'] >= 30 else ' (trop peu)'
            L.append(f"• {k} : algo {_n(f['annonce'])} %, arrivé {_n(f['arrive'])} % sur {f['n']} → {_e(f['pour100'])}{ic} [{_e(tous['pour100'])} sur {tous['n']}]")
    ok = [f"{c} · {k[5:]}" for c, V in doc['verdicts'].items() for k, v in V.items() if k.startswith('cote ') and v == 'prouvé']
    ko = [f"{c} · {k[5:]}" for c, V in doc['verdicts'].items() for k, v in V.items() if k.startswith('cote ') and v == 'contre nous']
    L += ['', '✅ <b>Prouvé</b> : ' + (', '.join(ok) if ok else 'rien pour le moment'), '❌ <b>Contre nous</b> : ' + (', '.join(ko) if ko else 'rien'),
          f"{len(COTES) - 1} tranches regardées, sur 3 circuits et ensemble : une ou deux peuvent être positives par hasard."]
    return '\n'.join(L)


def main(argv) -> int:
    def opt(nom, defaut=None):
        return argv[argv.index(nom) + 1] if nom in argv and argv.index(nom) + 1 < len(argv) else defaut
    racine, sortie = os.path.abspath(opt('--racine', TF.RACINE)), opt('--sortie')
    if not sortie or not TF.hors_depot(sortie, racine):
        raise SystemExit("::error::--sortie DOSSIER obligatoire, HORS du dépôt (résultat privé)")
    os.makedirs(sortie, exist_ok=True)
    ech, cpt = TF.charger_echantillons(racine)
    doc = calculer(ech)
    doc['comptes'] = cpt
    pj, pm = os.path.join(sortie, 'preuve_apres_coup.json'), os.path.join(sortie, 'resume.txt')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    m = message(doc)
    with open(pm, 'w', encoding='utf-8') as f:
        f.write(m)
    with open(os.path.join(sortie, 'nouveaux.txt'), 'w', encoding='utf-8') as f:      # 1130
        f.write(message_nouveaux(doc))
    mc = message_cotes(doc)
    with open(os.path.join(sortie, 'cotes.txt'), 'w', encoding='utf-8') as f:
        f.write(mc)
    for e in ECH:
        print(f"{e} : {len(ech.get(e) or [])} matchs reliés, {(cpt.get(e) or {}).get('sans_cloture', 0)} sans clôture")
    if '--afficher' in argv:
        print(m)
        print(mc)
        print(message_nouveaux(doc))
    if '--coffre' in argv:
        TF.vers_coffre({CLE_COFFRE: (pj, 'application/json')})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
