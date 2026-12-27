#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/styles_paris.py — paquet 1131 (27/12/2026). QUELS STYLES DE PARIS PASSENT LE PLUS SOUVENT, COTES DE 1,30 À 2 ?

Lucas, 27/12/2026 : « Repère les styles de paris qui passe les plus souvent avec des cotes allant de 1.3 à 2 ». PRIVÉ
(Telegram et coffre) : rien ne va sur le site, et l'algo ne lit rien d'ici.

RÈGLE ÉCRITE AVANT DE LANCER — elle ne change plus
  - Cote de fin (clôture) de 1,30 à moins de 2,00, en trois tranches : 1,30–1,50, 1,50–1,70, 1,70–2,00. On ne compare
    que des styles de la MÊME tranche : une cote plus basse passe forcément plus souvent.
  - FOOT, les 7 championnats du site, saisons 2019-20 à aujourd'hui (football-data.co.uk, lu en mémoire, jamais écrit) :
    victoire à domicile, victoire à l'extérieur, au moins 3 buts, 2 buts au plus, handicap du favori, handicap de
    l'outsider. Clôture de référence, sinon la moyenne des books. Pas de cotes pour « les deux marquent » ni
    « gagne ou nul » : absents, c'est dit.
  - TENNIS, le vainqueur : historique/tennis_data.csv.gz (ATP et WTA depuis 2010), par circuit et surface.
  - TENNIS, les autres : relevés privés de clôture depuis le 21/10/2026, matchs suivis par le site (ATP, WTA, Challenger,
    abandons écartés) : 3 sets ou plus / 2 sets, gagner en 2 sets, prendre au moins un set, plus / moins de jeux,
    handicap de jeux du favori et de l'outsider, plus / moins de jeux au 1er set. Toutes les lignes entre 1,30 et 2 comptent.
  - Mesures : % passé (paris remboursés à part), % que demandait la cote pour ne rien perdre (moyenne de 1/cote), et
    résultat pour 100 €. Marge d'erreur à 95 % calculée PAR MATCH (plusieurs lignes d'un même match ne sont pas indépendantes).
  - Un style est classé à partir de 200 matchs. « tient » seulement si la borne basse est au-dessus de 0 ET si chacune des
    deux moitiés (dans l'ordre des dates) est positive, avec 200 matchs au moins chacune. Beaucoup de cases sont
    regardées : même « tient » reste à confirmer sur la suite.
Journal public : des nombres de matchs seulement (scripts/discret.py).

Usage : python scripts/styles_paris.py --sortie DOSSIER (hors du dépôt) [--racine .] [--coffre] [--afficher]
"""
from __future__ import annotations

import collections
import csv
import gzip
import io
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, 'foot'), os.path.join(RACINE, 'simulateur')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import etude_tennis_face_cloture as TF  # noqa: E402

TRANCHES = ((1.30, 1.50), (1.50, 1.70), (1.70, 2.00))
N_MIN = 200
PREMIERE_SAISON = 19
CLE_COFFRE = 'prive/etudes/styles_paris.json'
COLS_1N2 = (('PSCH', 'PSCD', 'PSCA'), ('AvgCH', 'AvgCD', 'AvgCA'))
COLS_BUTS = (('PC>2.5', 'PC<2.5'), ('AvgC>2.5', 'AvgC<2.5'))
COLS_HANDICAP = (('PCAHH', 'PCAHA'), ('AvgCAHH', 'AvgCAHA'))


def nom_tranche(t) -> str:
    return f'{t[0]:.2f}-{t[1]:.2f}'.replace('.', ',')


def _f(v):
    try:
        x = float(str(v if v is not None else '').strip().replace(',', '.'))
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def _cotes(r: dict, choix) -> tuple | None:
    """Le premier groupe de cotes complet et cohérent (marge de -3 à +20 %)."""
    for cols in choix:
        c = [_f(r.get(k)) for k in cols]
        if all(x and x > 1 for x in c) and 0.97 <= sum(1 / x for x in c) <= 1.20:
            return tuple(c)
    return None


def pari(style, jour, match, cote, retour) -> dict:
    """retour : ce que rend 1 € misé (0 perdu, 1 remboursé, la cote gagné ; entre les deux : moitié du pari)."""
    return {'style': style, 'jour': jour, 'match': match, 'cote': cote, 'retour': retour}


def retour_handicap(ecart: float, ligne: float, cote: float) -> float:
    """Handicap asiatique : une ligne en quart (0,25 / 0,75) est coupée en deux moitiés."""
    q = round(ligne * 4)
    lignes = (ligne,) if q % 2 == 0 else (ligne - 0.25, ligne + 0.25)
    t = 0.0
    for x in lignes:
        m = ecart + x
        t += cote if m > 1e-9 else 1.0 if abs(m) <= 1e-9 else 0.0
    return t / len(lignes)


# ───────────────────────────────────────────────────────────────────────────────── foot
def paris_foot(texte: str, date_iso) -> list:
    out = []
    for r in csv.DictReader(io.StringIO((texte or '').lstrip('\ufeff'))):
        r = {(k or '').strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
        j, bd, be = date_iso(r.get('Date') or ''), _f(r.get('FTHG')), _f(r.get('FTAG'))
        if not j or bd is None or be is None:
            continue
        m = f"{j}|{r.get('HomeTeam')}|{r.get('AwayTeam')}"
        c = _cotes(r, COLS_1N2)
        if c:
            out += [pari('Victoire à domicile', j, m, c[0], c[0] if bd > be else 0.0), pari("Victoire à l'extérieur", j, m, c[2], c[2] if be > bd else 0.0)]
        c = _cotes(r, COLS_BUTS)
        if c:
            out += [pari('Au moins 3 buts', j, m, c[0], c[0] if bd + be > 2.5 else 0.0), pari('2 buts au plus', j, m, c[1], c[1] if bd + be < 2.5 else 0.0)]
        c, x = _cotes(r, COLS_HANDICAP), _f(r.get('AHCh'))
        if c and x is not None and abs(x * 4 - round(x * 4)) < 1e-6 and x:
            for cote, ligne, e in ((c[0], x, bd - be), (c[1], -x, be - bd)):
                out.append(pari('Handicap du favori' if ligne < 0 else "Handicap de l'outsider", j, m, cote, retour_handicap(e, ligne, cote)))
    return out


def charger_foot(aujourdhui=None) -> tuple[list, dict]:
    import collecte_foot as CO
    import datetime as dt
    d = aujourdhui or dt.date.today()
    fin = d.year % 100 if d.month >= 7 else d.year % 100 - 1
    out, cpt = [], {'fichiers': 0, 'manquants': 0}
    for a in range(PREMIERE_SAISON, fin + 1):
        for div in CO.DIVS:
            try:
                t = CO.telecharger(CO.URL_SAISON.format(s=f'{a:02d}{a + 1:02d}', d=div))
            except RuntimeError:
                cpt['manquants'] += 1
                continue
            cpt['fichiers'] += 1
            out += paris_foot(t, CO.date_iso)
    return out, cpt


# ─────────────────────────────────────────────────────────────────────────────── tennis
SURFACES = {'hard': 'dur', 'clay': 'terre battue', 'grass': 'gazon'}


def paris_vainqueur(chemin: str) -> list:
    out = []
    with gzip.open(chemin, 'rt', encoding='utf-8-sig') as f:
        for i, r in enumerate(csv.DictReader(f)):
            c, s = _cotes(r, (('psw', 'psl'),)), SURFACES.get(str(r.get('surface') or '').strip().lower())
            if not c or not s:
                continue
            for cote, g in ((c[0], True), (c[1], False)):
                out.append(pari(f"Vainqueur {r['circuit']}, {s}", r['date'], str(i), cote, cote if g else 0.0))
    return out


def paris_derives(D: dict, R: dict) -> list:
    """Les relevés de clôture (marches_derives.py) contre le score en sets. Handicaps : ligne du joueur 1."""
    out = []
    for uid, d in D.items():
        S = R.get(uid)
        if not S:
            continue
        j = str(d.get('commence_time') or uid)[:10]
        sets = sum(a > b for a, b in S) - sum(b > a for a, b in S)
        jeux, ecart, set1 = sum(a + b for a, b in S), sum(a - b for a, b in S), S[0][0] + S[0][1]
        for cle, issues in (d.get('marches') or {}).items():
            nom, _, lg = str(cle).partition(' ')
            x = _f(lg)
            if nom not in ('total_sets', 'handicap_sets', 'total_jeux', 'handicap_jeux', 'total_jeux_set1') or x is None:
                continue
            for iss, q in (issues or {}).items():
                cote = _f((q or {}).get('cloture'))
                if not cote or cote <= 1:
                    continue
                if nom.startswith('total'):
                    v = {'total_sets': len(S), 'total_jeux': jeux, 'total_jeux_set1': set1}[nom]
                    if iss not in ('Over', 'Under') or (nom == 'total_sets' and x != 2.5):
                        continue
                    e = v - x if iss == 'Over' else x - v
                    style = {'total_sets': ('3 sets ou plus', 'Match en 2 sets'), 'total_jeux': ('Plus de jeux', 'Moins de jeux'),
                             'total_jeux_set1': ('Plus de jeux au 1er set', 'Moins de jeux au 1er set')}[nom][iss == 'Under']
                    ret = cote if e > 0 else 1.0 if e == 0 else 0.0
                else:
                    if iss not in ('1', '2'):
                        continue
                    ligne = x if iss == '1' else -x
                    if nom == 'handicap_sets':
                        if abs(ligne) != 1.5:
                            continue
                        style, v = ('Gagner 2 sets à 0' if ligne < 0 else 'Prendre au moins un set'), sets
                    else:
                        if not ligne:
                            continue
                        style, v = ('Handicap de jeux du favori' if ligne < 0 else "Handicap de jeux de l'outsider"), ecart
                    ret = retour_handicap(v if iss == '1' else -v, ligne, cote)
                out.append(pari(style, j, uid, cote, ret))
    return out


# ─────────────────────────────────────────────────────────────────────────────── mesures
def _moyenne(L: list) -> tuple:
    """(résultat pour 100 €, demi-largeur à 95 %) ; l'erreur est calculée par match (grappes)."""
    n = len(L)
    m = sum(100 * (x['retour'] - 1) for x in L) / n
    G = collections.defaultdict(float)
    for x in L:
        G[x['match']] += 100 * (x['retour'] - 1) - m
    k = len(G)
    return m, (1.96 * math.sqrt(sum(v * v for v in G.values()) * k / (k - 1)) / n if k > 1 else None)


def mesurer(L: list) -> dict:
    if not L:
        return {'n': 0, 'matchs': 0}
    L = sorted(L, key=lambda x: (x['jour'], x['match']))
    joues = [x for x in L if abs(x['retour'] - 1) > 1e-9]
    m, d = _moyenne(L)
    ids = list(dict.fromkeys(x['match'] for x in L))
    un = set(ids[:len(ids) // 2])
    moities = [[x for x in L if (x['match'] in un) == v] for v in (True, False)]
    mm = [_moyenne(h)[0] if h else None for h in moities]
    nm = (len(un), len(ids) - len(un))
    out = {'n': len(L), 'matchs': len(ids), 'passe': round(100 * sum(x['retour'] > 1 for x in joues) / len(joues), 1) if joues else None,
           'cote': round(sum(x['cote'] for x in L) / len(L), 2), 'demande': round(100 * sum(1 / x['cote'] for x in L) / len(L), 1),
           'pour100': round(m, 1), 'marge': round(d, 1) if d is not None else None, 'moities': [round(v, 1) if v is not None else None for v in mm]}
    out['tient'] = bool(d is not None and m - d > 0 and min(nm) >= N_MIN and all(v is not None and v > 0 for v in mm))
    return out


def tableau(paris: list) -> dict:
    out = {}
    for t in TRANCHES:
        G = collections.defaultdict(list)
        for x in paris:
            if t[0] - 1e-9 <= x['cote'] < t[1] - 1e-9:
                G[x['style']].append(x)
        out[nom_tranche(t)] = {s: mesurer(L) for s, L in sorted(G.items())}
    return out


def _n(v, d=0):
    return f'{v:.{d}f}'.replace('.', ',')


def message(titre: str, tab: dict, note: str) -> str:
    L = [f'🎯 <b>{titre}</b> (privé)', 'Du style qui passe le plus souvent au moins souvent. « il faut » : ce que la cote demande pour ne rien perdre.']
    tient = []
    for t, styles in tab.items():
        R = sorted(((s, x) for s, x in styles.items() if x['matchs'] >= N_MIN), key=lambda v: -v[1]['passe'])
        petits = [f"{s} ({x['matchs']})" for s, x in styles.items() if x['matchs'] < N_MIN]
        L += ['', f'<b>Cote {t}</b>']
        for s, x in R:
            L.append(f"• {s} : {_n(x['passe'])} % (il faut {_n(x['demande'])} %) sur {x['matchs']} → {x['pour100']:+.0f} € ±{x['marge']:.0f}{' ✅' if x['tient'] else ''}")
            if x['tient']:
                tient.append(f'{s} à {t}')
        if petits:
            L.append('Trop peu de matchs : ' + ', '.join(petits))
    return '\n'.join(L + ['', '✅ <b>Tient</b> : ' + (', '.join(tient) or 'rien pour le moment'), note])


def main(argv) -> int:
    def opt(nom, defaut=None):
        return argv[argv.index(nom) + 1] if nom in argv and argv.index(nom) + 1 < len(argv) else defaut
    racine, sortie = os.path.abspath(opt('--racine', RACINE)), opt('--sortie')
    if not sortie or not TF.hors_depot(sortie, racine):
        raise SystemExit('::error::--sortie DOSSIER obligatoire, HORS du dépôt (résultat privé)')
    os.makedirs(sortie, exist_ok=True)
    import etude_marches_derives as MD
    foot, cpt = charger_foot() if '--sans-foot' not in argv else ([], {})
    vainqueur = paris_vainqueur(os.path.join(racine, 'historique', 'tennis_data.csv.gz'))
    derives = paris_derives(MD.charger_derives(racine), MD.charger_resultats(racine))
    doc = {'paquet': 1131, 'fichiers_foot': cpt, 'foot': tableau(foot), 'tennis_vainqueur': tableau(vainqueur), 'tennis_autres': tableau(derives)}
    textes = {
        'foot.txt': message('Foot : ce qui passe le plus', doc['foot'], '7 championnats depuis 2019. Pas de cotes pour « les deux marquent » et « gagne ou nul ».'),
        'tennis_autres.txt': message('Tennis : sets, jeux, handicaps', doc['tennis_autres'], 'Matchs suivis depuis le 21/10/2026.'),
        'tennis_vainqueur.txt': message('Tennis : le vainqueur', doc['tennis_vainqueur'], 'ATP et WTA, de 2010 à la dernière cote connue.')}
    pj = os.path.join(sortie, 'styles_paris.json')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for nom, t in textes.items():
        with open(os.path.join(sortie, nom), 'w', encoding='utf-8') as f:
            f.write(t)
        if '--afficher' in argv:
            print(t + '\n')
    for nom, P in (('foot', foot), ('tennis vainqueur', vainqueur), ('tennis autres', derives)):
        print(f"{nom} : {len({x['match'] for x in P})} matchs, {len(P)} lignes")
    print(f"fichiers foot : {cpt.get('fichiers', 0)} lus, {cpt.get('manquants', 0)} manquants")
    if '--coffre' in argv:
        TF.vers_coffre({CLE_COFFRE: (pj, 'application/json')})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
