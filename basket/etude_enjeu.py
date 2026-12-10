#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_enjeu.py — paquet 749 (07/12/2026, Lucas : « un joueur qui ne joue pas n'est pas forcément blessé ; en
fonction de l'importance du match, il peut moins jouer ou être au repos. Il faut calibrer les matchs par ordre
d'importance » ; « On lance »). Étude privée : rien de public, aucune cote.

RÈGLE (proposée le 07/12/2026, acceptée par Lucas, écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Importance d'un match, connue AVANT le match (rien d'autre) :
    - phase : match à élimination (tableau à deux équipes : playoffs, play-in, Final Four, quarts…) = « élimination » ;
    - enjeu au classement (phase de groupe ou saison régulière) : avec les victoires et les matchs restants de chaque
      équipe du groupe, rang le meilleur et le pire encore possibles ; « plus d'enjeu » si, pour chaque ligne de
      qualification, l'équipe est déjà sûre d'être au-dessus ou déjà sûre d'être en dessous ; sinon « en course ».
      Lignes : EuroLeague à 16 équipes ou plus : 8 jusqu'en 2021-22, 6 et 10 depuis 2022-23 ; EuroCup en groupes de
      10 : 8 jusqu'en 2022-23, 2 et 6 depuis 2023-24 ; autres groupes : la moitié du groupe.
    - charge : au plus 2 jours depuis le match précédent de l'équipe (dans nos deux compétitions).
  1) DESCRIPTIF : minutes des joueurs et taux d'absence des joueurs réguliers selon l'importance.
  2) JOUEURS : les minutes prévues (étude 748) × un facteur par (rang du joueur dans la rotation × importance ×
     charge), appris sur 2008-09 → 2014-15. Retenu si l'erreur absolue moyenne des minutes baisse d'au moins 2 %, avec
     plus de 2 erreurs types (par match), en EuroLeague ET en EuroCup, et aussi sur la validation 2015-16 → 2019-20.
  3) ÉQUIPES : le % du paquet 747 corrigé par l'écart d'enjeu entre les deux équipes et l'écart de charge (deux
     coefficients appris sur 2008-09 → 2014-15). Retenu si la log loss baisse d'au moins 0,001 avec plus de 2 erreurs
     types sur au moins 1 000 matchs jugés, en EuroLeague ET en EuroCup, et aussi sur la validation.
  Jugement UNE SEULE FOIS sur 2021-22 → 2025-26 ; 2020-21 jamais jugée.

Usage : python basket/etude_enjeu.py [dossier brut] [sortie json]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_enjeu.json')
APPRENDRE = (2008, 2014)
VALIDATION, JUGER, EXCLUE = EP.VALIDATION, EP.JUGER, EP.EXCLUE


# ------------------------------------------------------------------------------------------------- importance
def lignes_de(comp, saison, n):
    if comp == 'E' and n >= 16:
        return [6, 10] if saison >= 2022 else [8]
    if comp == 'U' and n == 8 and saison >= 2026:     # 848 : 4 groupes de 8, les 4 premiers en huitièmes de finale
        return [4]
    if comp == 'U' and n == 10:
        return [2, 6] if saison >= 2023 else [8]
    return [max(1, n // 2)]


def groupes(dossier):
    """{(saison, gamenumber): (clé du groupe, taille)} et la liste des matchs de chaque groupe (pour les matchs restants)."""
    cle_de, membres, matchs = {}, collections.defaultdict(set), collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for r in d.get('resultats') or []:
            g = (d['saison'], r.get('round'), str(r.get('group')))
            membres[g].update([r.get('homecode'), r.get('awaycode')])
            matchs[g].append(r)
            cle_de[(d['saison'], int(r.get('gamenumber') or 0))] = g
    return cle_de, {g: len(v) for g, v in membres.items()}, matchs


def importance(M, dossier):
    """Pose m['imp_dom'], m['imp_ext'] ('ko' | 'course' | 'rien') et m['charge_dom'], m['charge_ext'] (bool)."""
    cle_de, taille, matchs = groupes(dossier)
    total = {g: collections.Counter() for g in matchs}            # matchs programmés par équipe dans le groupe
    for g, R in matchs.items():
        for r in R:
            total[g][r.get('homecode')] += 1
            total[g][r.get('awaycode')] += 1
    joues = collections.defaultdict(collections.Counter)
    gagnes = collections.defaultdict(collections.Counter)
    dernier = {}
    for m in M:
        g = cle_de.get((m['comp'] + str(m['saison']), m['num']))
        n = taille.get(g, 2)
        for cote, eq in (('dom', m['dom']), ('ext', m['ext'])):
            k = (m['comp'], eq)
            m['charge_' + cote] = bool(k in dernier and (m['date'] - dernier[k]).days <= 2)
            if n <= 2:
                m['imp_' + cote] = 'ko'
                continue
            W, J_, T = gagnes[g], joues[g], total[g]
            w = W[eq]
            g_rest = T[eq] - J_[eq]
            autres = [o for o in T if o != eq]
            meilleur = 1 + sum(1 for o in autres if W[o] > w + g_rest)
            pire = 1 + sum(1 for o in autres if W[o] + (T[o] - J_[o]) >= w)
            libre = any(meilleur <= L < pire for L in lignes_de(m['comp'], m['saison'], n))
            m['imp_' + cote] = 'course' if libre else 'rien'
        if g is not None and taille.get(g, 2) > 2:
            joues[g][m['dom']] += 1
            joues[g][m['ext']] += 1
            gagnes[g][m['dom'] if m['pd'] > m['pe'] else m['ext']] += 1
        dernier[(m['comp'], m['dom'])] = dernier[(m['comp'], m['ext'])] = m['date']


def dans(s, p):
    return p[0] <= s <= p[1] and s != EXCLUE


# ------------------------------------------------------------------------------------------------- joueurs
def rang_rotation(mn):
    return 'cle' if mn >= 24 else 'rotation' if mn >= 12 else 'banc'


def etude_minutes(M, L):
    """L : lignes de EJ.rejouer (i, comp, saison, v, témoin, prévu, prévu adv, id, nom)."""
    def groupe(r):
        m = M[r[0]]
        eq = None
        for code in (m['dom'], m['ext']):
            if any(p[0] == r[7] for p in m['joueurs'].get(code, [])):
                eq = code
        cote = 'dom' if eq == m['dom'] else 'ext'
        return (rang_rotation(r[5][0]), m['imp_' + cote], m['charge_' + cote])
    G = [groupe(r) for r in L]
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0])
    for r, g in zip(L, G):
        if dans(r[2], APPRENDRE):
            a = acc[g]
            a[0] += r[3][0]
            a[1] += r[5][0]
            a[2] += 1
    facteur = {g: (a[0] / a[1] if a[1] > 0 and a[2] >= 200 else 1.0) for g, a in acc.items()}

    def juger(periode, comp=None):
        par = {}
        e0 = e1 = 0.0
        n = 0
        for r, g in zip(L, G):
            if not dans(r[2], periode) or (comp and r[1] != comp):
                continue
            y, p = r[3][0], r[5][0]
            a, b = abs(y - p), abs(y - p * facteur.get(g, 1.0))
            e0 += a
            e1 += b
            n += 1
            d = par.setdefault(r[0], 0.0)
            par[r[0]] = d + a - b
        if not n:
            return {'n': 0}
        diffs = np.array(list(par.values()))
        se = diffs.std(ddof=1) * math.sqrt(len(diffs))
        return {'n': n, 'eam_sans': round(e0 / n, 4), 'eam_avec': round(e1 / n, 4), 'gain_pct': round(100 * (e0 - e1) / e0, 2),
                'erreur_type_pct': round(100 * se / e0, 2)}
    val, tout = juger(VALIDATION), juger(JUGER)
    par = {c: juger(JUGER, c) for c in ('E', 'U')}
    ok = bool(tout.get('n') and tout['gain_pct'] >= 2 and tout['gain_pct'] > 2 * tout['erreur_type_pct']
              and par['E'].get('gain_pct', -1) > 0 and par['U'].get('gain_pct', -1) > 0 and val.get('gain_pct', -1) > 0)
    # descriptif : minutes réelles / prévues par groupe, sur la période jugée
    desc = collections.defaultdict(lambda: [0.0, 0.0, 0])
    for r, g in zip(L, G):
        if dans(r[2], JUGER):
            a = desc[g]
            a[0] += r[3][0]
            a[1] += r[5][0]
            a[2] += 1
    return {'facteurs_appris': {'/'.join(map(str, g)): round(f, 3) for g, f in sorted(facteur.items())},
            'validation': val, 'juge': tout, 'par_competition': par, 'retenu': ok,
            'descriptif_juge': {'/'.join(map(str, g)): {'n': a[2], 'reel_sur_prevu': round(a[0] / a[1], 3)}
                                for g, a in sorted(desc.items()) if a[1] > 0}}


def absences(M):
    """Taux d'absence des joueurs réguliers (≥ 15 min de moyenne, ≥ 60 % des matchs de l'équipe cette saison)."""
    hist = collections.defaultdict(lambda: collections.defaultdict(list))   # (comp, saison, équipe) -> joueur -> [min]
    nb = collections.Counter()
    acc = collections.defaultdict(lambda: [0, 0])
    for m in M:
        for cote, code in (('dom', m['dom']), ('ext', m['ext'])):
            k = (m['comp'], m['saison'], code)
            presents = {p[0]: p[1][0] for p in m['joueurs'].get(code, [])}
            if presents and nb[k] >= 5 and dans(m['saison'], JUGER):
                for pid, mins in hist[k].items():
                    if len(mins) >= 0.6 * nb[k] and sum(mins) / len(mins) >= 15:
                        g = (m['imp_' + cote], m['charge_' + cote])
                        acc[g][0] += pid not in presents
                        acc[g][1] += 1
            if presents:
                nb[k] += 1
                for pid, mins in presents.items():
                    hist[k][pid].append(mins)
    return {'/'.join(map(str, g)): {'n': a[1], 'absents_pct': round(100 * a[0] / a[1], 1)} for g, a in sorted(acc.items()) if a[1]}


# ------------------------------------------------------------------------------------------------- équipes
def etude_equipes(M, P):
    S = {'ko': 1, 'course': 1, 'rien': 0}

    def x_de(m):
        return S[m['imp_dom']] - S[m['imp_ext']], int(m['charge_dom']) - int(m['charge_ext'])

    def ll_corr(periode, b, c, comp=None):
        out = []
        for m, p in zip(M, P):
            if p is None or not dans(m['saison'], periode) or (comp and m['comp'] != comp):
                continue
            x1, x2 = x_de(m)
            p = min(max(p, 1e-6), 1 - 1e-6)
            z = math.log(p / (1 - p)) + b * x1 + c * x2
            q = 1 / (1 + math.exp(-z))
            y = m['pd'] > m['pe']
            out.append((EP.ll(p, y), EP.ll(q, y), m))
        return out
    best = None
    for b in np.arange(-0.6, 0.61, 0.05):
        for c in np.arange(-0.6, 0.61, 0.05):
            r = ll_corr(APPRENDRE, b, c)
            s = sum(x[1] for x in r)
            if best is None or s < best[0]:
                best = (s, round(float(b), 2), round(float(c), 2))
    _, b, c = best

    def juger(periode, comp=None):
        r = ll_corr(periode, b, c, comp)
        if not r:
            return {'n': 0}
        d = np.array([x[0] - x[1] for x in r])
        return {'n': len(d), 'gain': round(float(d.mean()), 5), 'erreur_type': round(float(d.std(ddof=1) / math.sqrt(len(d))), 5)}
    val, tout = juger(VALIDATION), juger(JUGER)
    par = {k: juger(JUGER, k) for k in ('E', 'U')}
    ok = bool(tout.get('n', 0) >= 1000 and tout['gain'] >= 0.001 and tout['gain'] > 2 * tout['erreur_type']
              and par['E'].get('gain', -1) > 0 and par['U'].get('gain', -1) > 0 and val.get('gain', -1) > 0)
    # descriptif : victoires réelles contre prévues quand une seule équipe a de l'enjeu
    desc = collections.defaultdict(lambda: [0, 0.0, 0])
    for m, p in zip(M, P):
        if p is None or not dans(m['saison'], JUGER):
            continue
        cas = f"dom {m['imp_dom']} / ext {m['imp_ext']}"
        a = desc[cas]
        a[0] += m['pd'] > m['pe']
        a[1] += p
        a[2] += 1
    return {'coefficients': {'enjeu': b, 'charge': c}, 'validation': val, 'juge': tout, 'par_competition': par, 'retenu': ok,
            'descriptif_juge': {k: {'n': a[2], 'victoires_dom_pct': round(100 * a[0] / a[2], 1), 'prevu_pct': round(100 * a[1] / a[2], 1)}
                                for k, a in sorted(desc.items()) if a[2] >= 20}}


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    M = EJ.charger_joueurs(dossier)
    importance(M, dossier)
    c = collections.Counter((m['imp_dom'], m['charge_dom']) for m in M if dans(m['saison'], JUGER))
    print('Importance (domicile, période jugée) :', dict(c), flush=True)
    # équipes : le % du paquet 747 (mêmes réglages)
    try:
        with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
            rc = json.load(f)['candidat']
    except (OSError, ValueError, KeyError):
        rc = {'demi_vie': 24, 'reduction': 0.5, 'poids_moyenne': 5, 'avantage': 0.02, 'pente': 1.2}
    R = EP.possessions_simulees(M, rc['demi_vie'], rc['reduction'], rc['poids_moyenne'], rc['avantage'])
    P = [None if x is None else EP.pente(x[0], rc['pente']) for x in R]
    eq = etude_equipes(M, P)
    print('Équipes :', json.dumps({k: eq[k] for k in ('coefficients', 'validation', 'juge', 'par_competition', 'retenu')}, ensure_ascii=False), flush=True)
    # joueurs : minutes de l'étude 748 (mêmes réglages)
    try:
        with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
            rj = json.load(f)['stats']['minutes']['reglage']
    except (OSError, ValueError, KeyError):
        rj = {'demi_vie': 5, 'poids_minutes': 20}
    L = EJ.rejouer(M, None, rj['demi_vie'], rj['poids_minutes'])
    mi = etude_minutes(M, L)
    print('Minutes :', json.dumps({k: mi[k] for k in ('validation', 'juge', 'par_competition', 'retenu')}, ensure_ascii=False), flush=True)
    ab = absences(M)
    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': "importance connue avant le match (élimination, en course, plus d'enjeu ; charge ≤ 2 jours) ; minutes : "
                    "gain d'EAM ≥ 2 %, > 2 erreurs types ; équipes : log loss ≥ 0,001, > 2 erreurs types, ≥ 1000 matchs ; "
                    "positif en EuroLeague, en EuroCup et sur la validation ; jugé une fois sur 2021-22 → 2025-26",
           'repartition_juge': {f'{k[0]}/{k[1]}': v for k, v in c.items()},
           'equipes': eq, 'minutes': mi, 'absences_reguliers': ab}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, indent=1)
    print('Absences :', json.dumps(ab, ensure_ascii=False))
    print('Minutes réel / prévu :', json.dumps(mi['descriptif_juge'], ensure_ascii=False))
    print('Équipes descriptif :', json.dumps(eq['descriptif_juge'], ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
