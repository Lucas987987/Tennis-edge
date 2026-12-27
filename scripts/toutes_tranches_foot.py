#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/toutes_tranches_foot.py — paquet 1134 (27/12/2026). FOOT : TOUTES LES TRANCHES DE COTE, SEULES ET EN COMBINÉS.

Lucas, 27/12/2026 : « Regarde toutes les tranches […] des combinés sur le foot, sur les victoires, avec des cotes à 2, des
matchs nuls, de faire des choses par tranche […] analyse tout ce que tu peux, laisse rien de côté ». PRIVÉ (Telegram et
coffre) : rien ne va sur le site ; l'algo ne lit aucune cote.

RÈGLE ÉCRITE AVANT DE LANCER — elle ne change plus
  MATCHS : 22 championnats de football-data.co.uk, 2012-13 à aujourd'hui, lus en mémoire, jamais écrits.
  PARIS : victoire domicile, nul, victoire extérieur, gagne ou nul, pas de nul, 3 buts ou plus, 2 buts au plus.
  PRIX de fin, chacun à part : référence ; moyenne des books (le plus proche de ce qu'on trouve partout) ; meilleur prix
    (plafond : suppose un compte chez tous les books, sans limite).
  A. SEULS : pari × tranche de cote, tous championnats, puis championnat par championnat.
  B. COMBINÉS de 2, 3 et 4 matchs du même jour, même pari, même tranche ; chaque match sert une fois ; ordre tiré au sort (graine
     fixe). Et un combiné mélangé : une victoire de favori (cote sous 1,60) avec un nul.
  C. L'ALGO (7 championnats, saisons rejouées 2022-23 et après) : combinés de 2, 3 et 4 victoires du même jour par tranche de son %.
  ON CHOISIT sur 2012-13 → 2018-19, ON COMPTE sur 2019-20 → 2025-26, puis la saison 2026-27 à part. Pour C : 2022-24, puis 2024-26.
  TIENT : 200 paris au moins et borne basse à 95 % au-dessus de 0 dans CHACUNE des deux périodes. Beaucoup de cases sont
    regardées : le message rappelle que certaines tiennent par hasard, et dit ce que deviennent les 20 meilleures cases du passé.
Journal public : des nombres de matchs seulement (scripts/discret.py).

Usage : python scripts/toutes_tranches_foot.py --sortie DOSSIER (hors du dépôt) [--coffre] [--afficher]
"""
from __future__ import annotations

import collections
import csv
import io
import json
import math
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, 'foot')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import etude_tennis_face_cloture as TF  # noqa: E402
import styles_paris as SP  # noqa: E402

DIVS = ('E0', 'E1', 'E2', 'E3', 'EC', 'SC0', 'SC1', 'SC2', 'SC3', 'D1', 'D2', 'I1', 'I2', 'SP1', 'SP2', 'F1', 'F2', 'N1', 'B1', 'P1', 'T1', 'G1')
PREMIERE, CHARNIERE = 12, 19                      # 2012-13 ; on compte à partir de 2019-20
BORNES = (1.01, 1.10, 1.20, 1.30, 1.40, 1.50, 1.60, 1.70, 1.80, 1.90, 2.00, 2.20, 2.40, 2.70, 3.00, 3.25, 3.50, 3.75, 4.00, 4.50, 5.00, 6.00, 8.00, 1000.0)
PRIX = {'reference': (('PSCH', 'PSCD', 'PSCA'), ('PC>2.5', 'PC<2.5')), 'moyenne': (('AvgCH', 'AvgCD', 'AvgCA'), ('AvgC>2.5', 'AvgC<2.5')),
        'meilleur': (('MaxCH', 'MaxCD', 'MaxCA'), ('MaxC>2.5', 'MaxC<2.5'))}
# avant 2019-20 la source ne donne pas la moyenne ni le meilleur prix de FIN : on prend alors ceux relevés avant le match
AVANT = {'moyenne': (('BbAvH', 'BbAvD', 'BbAvA'), ('BbAv>2.5', 'BbAv<2.5')), 'meilleur': (('BbMxH', 'BbMxD', 'BbMxA'), ('BbMx>2.5', 'BbMx<2.5'))}
STYLES = ('Victoire à domicile', 'Match nul', "Victoire à l'extérieur", 'Gagne ou nul', 'Pas de nul', '3 buts ou plus', '2 buts au plus')
N_MIN = 200
CLE_COFFRE = 'prive/etudes/toutes_tranches_foot.json'
NOMS_PRIX = {'reference': 'prix de référence', 'moyenne': 'prix moyen des books', 'meilleur': 'meilleur prix (plafond)'}


def tranche(c: float) -> str | None:
    for lo, hi in zip(BORNES, BORNES[1:]):
        if lo - 1e-9 <= c < hi - 1e-9:
            f = lambda v: f'{v:.2f}'.replace('.', ',')   # noqa: E731
            return f'{f(lo)} et plus' if hi >= 1000 else f'{f(lo)}-{f(hi)}'
    return None


def _prix(r: dict, cols, bas: float) -> tuple | None:
    c = [SP._f(r.get(k)) for k in cols]
    return tuple(c) if all(x and x > 1 for x in c) and bas <= sum(1 / x for x in c) <= 1.25 else None


def paris_du_match(r: dict, prix: str) -> list:
    """[(style, cote, gagné)] à ce prix. Gagne ou nul / pas de nul : la mise répartie sur les deux issues."""
    bd, be = SP._f(r.get('FTHG')), SP._f(r.get('FTAG'))
    if bd is None or be is None:
        return []
    bas = 0.90 if prix == 'meilleur' else 0.97
    choix = [PRIX[prix]] + ([AVANT[prix]] if prix in AVANT else [])
    c = next((x for x in (_prix(r, ch[0], bas) for ch in choix) if x), None)
    b = next((x for x in (_prix(r, ch[1], bas) for ch in choix) if x), None)
    s = 0 if bd > be else 1 if bd == be else 2
    out = []
    if c:
        out += [(STYLES[i], c[i], s == i) for i in range(3)]
        double = lambda i, j: 1 / (1 / c[i] + 1 / c[j])   # noqa: E731
        out += [(STYLES[3], double(0, 1), s != 2), (STYLES[3], double(1, 2), s != 0), (STYLES[4], double(0, 2), s != 1)]
    if b:
        out += [(STYLES[5], b[0], bd + be > 2.5), (STYLES[6], b[1], bd + be < 2.5)]
    return [x for x in out if tranche(x[1])]


class Case:
    """Somme, carrés et nombre des retours : la mémoire ne grandit pas avec les matchs."""
    __slots__ = ('n', 's', 'q', 'g')

    def __init__(self):
        self.n, self.s, self.q, self.g = 0, 0.0, 0.0, 0

    def plus(self, cote, gagne):
        v = 100 * ((cote if gagne else 0) - 1)
        self.n += 1
        self.s += v
        self.q += v * v
        self.g += bool(gagne)

    def dire(self) -> dict:
        if not self.n:
            return {'n': 0}
        m = self.s / self.n
        return {'n': self.n, 'passe': round(100 * self.g / self.n, 1), 'pour100': round(m, 1), 'marge': round(1.96 * math.sqrt(max(self.q / self.n - m * m, 0) / self.n), 1)}


def periode(saison: int, charniere: int = CHARNIERE, en_cours: int | None = None) -> str:
    return 'en_cours' if saison == en_cours else 'choix' if saison < charniere else 'suite'


def combiner(jour: list, n: int, alea) -> list:
    """jour : [(match, cote, gagné)] ; un match ne sert qu'une fois."""
    L = list(jour)
    alea.shuffle(L)
    L = list({x[0]: x for x in L}.values())
    alea.shuffle(L)
    return [(math.prod(x[1] for x in L[i:i + n]), all(x[2] for x in L[i:i + n])) for i in range(0, len(L) - n + 1, n)]


def analyser(matchs, en_cours: int) -> dict:
    """matchs : itérable de (saison, div, jour, ligne CSV) → {prix: {case: {période: mesure}}}."""
    C = {p: collections.defaultdict(lambda: collections.defaultdict(Case)) for p in PRIX}
    J = {p: collections.defaultdict(list) for p in PRIX}
    F = {p: collections.defaultdict(lambda: ([], [])) for p in PRIX}
    n = 0
    for s, div, jour, r in matchs:
        n += 1
        per, m = periode(s, en_cours=en_cours), f'{div}|{jour}|{n}'
        for p in PRIX:
            for style, cote, g in paris_du_match(r, p):
                t = tranche(cote)
                C[p][f'{style}, {t}'][per].plus(cote, g)
                C[p][f'{style}, {t}, {div}'][per].plus(cote, g)
                J[p][(per, jour, style, t)].append((m, cote, g))
                if style == 'Match nul':
                    F[p][(per, jour)][1].append((m, cote, g))
                elif style.startswith('Victoire') and cote < 1.60:
                    F[p][(per, jour)][0].append((m, cote, g))
    alea = random.Random(1134)
    for p in PRIX:
        for (per, jour, style, t) in sorted(J[p]):
            L = J[p][(per, jour, style, t)]
            for k in (2, 3, 4):
                for cote, g in combiner(L, k, alea):
                    C[p][f'Combiné de {k}, {style}, {t}'][per].plus(cote, g)
        for (per, jour) in sorted(F[p]):
            fav, nuls = F[p][(per, jour)]
            pris = {x[0] for x in fav}
            nuls = [x for x in nuls if x[0] not in pris]
            alea.shuffle(nuls)
            for a, b in zip(fav, nuls):
                C[p]['Combiné de 2, un favori sous 1,60 et un nul'][per].plus(a[1] * b[1], a[2] and b[2])
    return {'matchs': n, 'cases': {p: {k: {q: c.dire() for q, c in v.items()} for k, v in C[p].items()} for p in PRIX}}


def tient(x: dict) -> bool:
    return all((x.get(q) or {}).get('n', 0) >= N_MIN and x[q]['pour100'] - x[q]['marge'] > 0 for q in ('choix', 'suite'))


def resumer(cases: dict) -> dict:
    """Combien de cases gagnent, ce qui tient, et ce que deviennent les 20 meilleures du passé."""
    K = {k: x for k, x in cases.items() if all((x.get(q) or {}).get('n', 0) >= N_MIN for q in ('choix', 'suite'))}
    ordre = sorted(K, key=lambda k: -K[k]['choix']['pour100'])[:20]
    moy = lambda q: round(sum(K[k][q]['pour100'] for k in ordre) / len(ordre), 1) if ordre else None   # noqa: E731
    return {'cases': len(K), 'positives_choix': sum(x['choix']['pour100'] > 0 for x in K.values()), 'positives_suite': sum(x['suite']['pour100'] > 0 for x in K.values()),
            'tient': sorted(k for k, x in K.items() if tient(x)),
            'top20': {'choix': moy('choix'), 'suite': moy('suite')},
            'constantes': sorted(K, key=lambda k: -min(K[k]['choix']['pour100'], K[k]['suite']['pour100']))[:8]}


# ─────────────────────────────────────────────────────────────────────────── l'algo en combinés
def analyser_algo(cas: list) -> dict:
    """cas : analyse_algo_cotes.cas_foot (style « Victoire », p, cote, gagne, jour, match)."""
    import analyse_algo_cotes as AC
    J, C, alea = collections.defaultdict(list), collections.defaultdict(lambda: collections.defaultdict(Case)), random.Random(1134)
    for x in cas:
        s = int(x['match'][:2])
        if x['style'] == 'Victoire' and x['p'] >= 0.40:
            J[('en_cours' if s >= 26 else 'choix' if s < 24 else 'suite', x['jour'], AC.tranche(x['p'], 10))].append((x['match'], x['cote'], x['gagne']))
    for (per, jour, t) in sorted(J):
        for x in J[(per, jour, t)]:
            C[f'Seul, algo {t}'][per].plus(x[1], x[2])
        for k in (2, 3, 4):
            for cote, g in combiner(J[(per, jour, t)], k, alea):
                C[f'Combiné de {k}, algo {t}'][per].plus(cote, g)
    return {k: {q: c.dire() for q, c in v.items()} for k, v in C.items()}


# ───────────────────────────────────────────────────────────────────────────── message
def _m(x) -> str:
    return f"{x['pour100']:+.0f} € ±{x['marge']:.0f} ({x['n']})" if x and x.get('n') else 'aucun'


def _cle(k):
    try:
        return float(k.split(', ')[-1].split('-')[0].split(' ')[0].replace(',', '.'))
    except ValueError:
        return 99.0


def message1(D: dict) -> str:
    L = ['📚 <b>Foot : toutes les tranches de cote</b> (privé)', f"{D['matchs']} matchs, 22 championnats, depuis 2012. Pour 100 € misés : 2012-19, puis 2019-26."]
    for p in PRIX:
        R = D['resume'][p]
        L += ['', f"<b>Au {NOMS_PRIX[p]}</b>", f"{R['cases']} cases regardées, {R['positives_suite']} positives depuis 2019.",
              f"Les 20 meilleures de 2012-19 : {R['top20']['choix']} €, puis {R['top20']['suite']} € ensuite.",
              '✅ Tient : ' + ('' if R['tient'] else 'rien'), *(f"• {k} : {_m(D['cases'][p][k]['choix'])}, puis {_m(D['cases'][p][k]['suite'])}, saison en cours {_m(D['cases'][p][k].get('en_cours'))}" for k in R['tient'][:12]),
              *([f"et {len(R['tient']) - 12} autres"] if len(R['tient']) > 12 else []),
              'Les plus régulières :'] + [f"• {k} : {_m(D['cases'][p][k]['choix'])}, puis {_m(D['cases'][p][k]['suite'])}" for k in R['constantes'][:5]]
    return '\n'.join(L + ['', 'Avec autant de cases, une ou deux peuvent tenir par hasard, surtout au meilleur prix : à confirmer sur la suite avant de jouer.'])


def message2(D: dict) -> str:
    X = D['cases']['moyenne']
    L = ['⚽ <b>Foot : tranche par tranche</b> (privé)', 'Au prix moyen des books, depuis 2019. Pour 100 € misés. À droite : en combiné de 2.']
    for s in STYLES:
        T = sorted((k for k in X if k.startswith(s + ', ') and tranche_seule(k, s) and (X[k].get('suite') or {}).get('n', 0) >= N_MIN), key=lambda k: _cle(k[len(s) + 2:]))
        if T:
            L += ['', f'<b>{s}</b>'] + [f"• {k[len(s) + 2:]} : passé {X[k]['suite']['passe']:.0f} % → {_m(X[k]['suite'])} | {_m((X.get('Combiné de 2, ' + k) or {}).get('suite'))}" for k in T]
    return '\n'.join(L + ['', f"Un favori sous 1,60 avec un nul : {_m((X.get('Combiné de 2, un favori sous 1,60 et un nul') or {}).get('suite'))}"])


def tranche_seule(k: str, s: str) -> bool:
    return k[len(s) + 2:] in TRANCHES


TRANCHES = {tranche(b) for b in BORNES[:-1]}


def message3(A: dict) -> str:
    L = ["🤖 <b>Les victoires de l'algo, seules et en combinés</b> (privé)", '7 championnats. Pour 100 € misés : 2022-24, puis 2024-26, puis saison en cours.']
    for k in sorted(A, key=lambda k: (k.split('algo ')[1], k.startswith('Combiné'), k)):
        x = A[k]
        if (x.get('suite') or {}).get('n', 0) >= 50:
            L.append(f"• {k} : {_m(x.get('choix'))}, puis {_m(x.get('suite'))}, puis {_m(x.get('en_cours'))}" + (' ✅' if tient(x) else ''))
    return '\n'.join(L)


# ─────────────────────────────────────────────────────────────────────────────── entrée
def lire(cpt: dict, fin: int):
    import collecte_foot as CO
    for a in range(PREMIERE, fin + 1):
        for div in DIVS:
            try:
                t = CO.telecharger(CO.URL_SAISON.format(s=f'{a:02d}{a + 1:02d}', d=div))
            except RuntimeError:
                cpt['manquants'] += 1
                continue
            cpt['fichiers'] += 1
            for r in csv.DictReader(io.StringIO((t or '').lstrip('\ufeff'))):
                r = {(k or '').strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
                j = CO.date_iso(r.get('Date') or '')
                if j:
                    yield a, div, j, r


def main(argv, aujourdhui=None) -> int:
    import datetime as dt
    sortie = argv[argv.index('--sortie') + 1] if '--sortie' in argv and argv.index('--sortie') + 1 < len(argv) else None
    if not sortie or not TF.hors_depot(sortie, RACINE):
        raise SystemExit('::error::--sortie DOSSIER obligatoire, HORS du dépôt (résultat privé)')
    os.makedirs(sortie, exist_ok=True)
    d = aujourdhui or dt.date.today()
    fin = d.year % 100 if d.month >= 7 else d.year % 100 - 1
    cpt = {'fichiers': 0, 'manquants': 0}
    D = analyser(lire(cpt, fin), fin)
    D['resume'] = {p: resumer(D['cases'][p]) for p in PRIX}
    import sans_les_pertes as SL
    foot, _ = SL.charger_foot()
    A = analyser_algo(foot)
    pj = os.path.join(sortie, 'toutes_tranches_foot.json')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(dict(D, paquet=1134, fichiers=cpt, algo=A), f, ensure_ascii=False)
    for i, t in enumerate((message1(D), message2(D), message3(A)), 1):
        with open(os.path.join(sortie, f'message{i}.txt'), 'w', encoding='utf-8') as f:
            f.write(t)
        if '--afficher' in argv:
            print(t + '\n')
    print(f"foot : {D['matchs']} matchs, {cpt['fichiers']} fichiers lus, {cpt['manquants']} manquants ; algo : {len(foot)} paris")
    if '--coffre' in argv:
        TF.vers_coffre({CLE_COFFRE: (pj, 'application/json')})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
