#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_minutes_240_nba.py — paquet 1252 (31/12/2026, Lucas : « il y a forcément 5 joueurs sur le terrain pendant 48
minutes… le total n'est pas bon » — vérifié sur une capture : 253,5 minutes prévues pour Charlotte ; « Lance l'étude »).

QUESTION : ramener à 240 les minutes prévues d'une équipe (les joueurs montrés sur le site) rend-il les projections
des joueurs plus justes ?

RÈGLES ÉCRITES AVANT LE CALCUL (ne changent pas après) :
  • Joueurs montrés « comme sur le site » : les joueurs des 5 dernières feuilles de l'équipe, moins les Out et Doubtful
    du rapport officiel du jour (étude 913, contrôle comme le site). Matchs jugés : saisons 2023, 2024 et 2025 qui ont
    un rapport. Base : les projections v2 (coefficients figés de basket/nba/etude_joueurs_v2_nba.json) de ces joueurs.
  • Minutes prévues d'un joueur montré qui n'a pas de ligne ce soir-là (il ne joue pas) : sa projection de minutes v2
    de son dernier match connu AVANT (rien d'après le match).
  • Total prévu de l'équipe T = somme des minutes prévues des joueurs montrés ; cible 240.
  • V1 « proportionnel » : minutes × 240 / T pour tous (vers le haut ou vers le bas).
    V2 « banc seulement » : si T > 240, l'excédent est retiré aux joueurs prévus à moins de 20 minutes, au prorata de
    leurs minutes (jamais sous 0) ; si T ≤ 240, rien ne change.
  • Les autres statistiques sont recalculées avec les minutes corrigées (même formule v2, terme « temps de jeu »).
  • Jugement sur les joueurs montrés qui ont joué, par erreur absolue moyenne (EAM), erreur type match par match,
    sur deux périodes : P1 = 2023, P2 = 2024 et 2025.
  • Une variante est RETENUE si, pour les minutes : gain d'EAM > 0 sur P1 ET sur P2, et sur l'ensemble 2023-2025 gain
    ≥ 1 % ET > 3 erreurs types. Si les deux le sont : le plus fort gain sur l'ensemble.
  • Pour la variante retenue, chaque autre statistique passe aux minutes corrigées seulement si son EAM baisse sur P1 ET
    P2 et si sa fourchette « 8 fois sur 10 » (celle de 913) couvre toujours 75 à 85 % sur l'ensemble jugé.
  • Rien de retenu : la production ne change pas.

Écrit basket/nba/etude_minutes_240_nba.json. Des nombres seulement dans le journal.
"""
import collections
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..'))
sys.path.insert(0, os.path.join(ICI, '..', '..', 'scripts'))

CIBLE = 240.0
SEUIL_BANC = 20.0
P1, P2 = (2023,), (2024, 2025)
GAIN_MIN_PCT, SEUIL_Z = 1.0, 3.0
SORTIE = os.path.join(ICI, 'etude_minutes_240_nba.json')


def corriger(m, variante):
    """m : minutes prévues des joueurs montrés d'une équipe (tableau) → minutes corrigées."""
    m = np.asarray(m, dtype=float)
    T = float(m.sum())
    if T <= 0:
        return m.copy()
    if variante == 'V1':
        return m * CIBLE / T
    if variante == 'V2':
        ex = T - CIBLE
        banc = m < SEUIL_BANC
        sb = float(m[banc].sum())
        if ex <= 0 or sb <= 0:
            return m.copy()
        out = m.copy()
        out[banc] = np.maximum(0.0, m[banc] - ex * m[banc] / sb)
        return out
    raise ValueError(variante)


def etude(brut=None, journal=print):
    import etude_nba as E
    import etude_joueurs_v2_nba as W
    import fantome_nba as F
    brut = brut or E.BRUT
    M, P, mu, J795 = W.charger_tout(brut)
    C = E.passe_joueurs(M, P)
    cand, affiche, aff = W.tenant_de(C, J795)
    with open(os.path.join(ICI, 'etude_joueurs_v2_nba.json'), encoding='utf-8') as f:
        J913 = json.load(f)
    coefs = J913['coefficients']
    R = F.charger_rapports(E.BLESSURES, M, '2099-01-01')
    # les joueurs montrés « comme sur le site » (913)
    cle, derniers, rot = {}, collections.defaultdict(list), {}
    for i, m in enumerate(M):
        if not m.get('exploitable'):
            continue
        for code in (m['dom'], m['ext']):
            rot[(i, code)] = {p for L in derniers[code][-5:] for p in L}
            derniers[code].append([j[0] for j in m['joueurs'][code]])
            for j in m['joueurs'][code]:
                cle[(code, E.cle_nom(j[1]))] = j[0]
    montres = {}

    def presents(i, code):
        m = M[i]
        if m['saison'] not in P1 + P2 or not R.get(m['jour']):
            return None
        lig = [x for x in R[m['jour']].get('lignes') or [] if x[0] == m['jour'] and x[1] == code]
        if not lig:
            return None
        hors = {cle.get((code, x[3])) for x in lig if x[4] in ('Out', 'Doubtful')}
        L = [q for q in rot.get((i, code), ()) if q not in hors]
        montres[(i, code)] = L
        return L

    Fp = W.passe_v2(M, P, mu, presents=presents)
    Zp = W.matrices(C, Fp, cand)
    v2 = W.predire(Zp, coefs)
    y = C['y'].astype(float)
    pid = np.array(C['pid'])
    mat = C['match'].astype(int)
    # minutes prévues de chaque joueur montré : sa ligne du soir, sinon sa dernière projection connue avant
    derniere = {}
    ligne = {}
    for r in np.argsort(mat, kind='stable'):
        ligne[(int(mat[r]), pid[r])] = r
    cible_r = {}
    for r in np.argsort(mat, kind='stable'):
        i = int(mat[r])
        code = M[i]['dom'] if int(C['camp'][r]) == 0 else M[i]['ext']
        cible_r[r] = (i, code)
    totaux = {}
    ordre = sorted({(int(mat[r]), pid[r]) for r in range(len(mat))})
    # passe chronologique : l'équipe d'un match est traitée avant de mettre à jour les « dernières » projections
    par_match = collections.defaultdict(list)
    for r in range(len(mat)):
        par_match[int(mat[r])].append(r)
    for i in sorted(set(par_match) | {k[0] for k in montres}):
        for code in (M[i]['dom'], M[i]['ext']):
            L = montres.get((i, code))
            if L is None:
                continue
            vals = []
            for q in L:
                r = ligne.get((i, q))
                if r is not None and Zp['ok'][r]:
                    vals.append((q, r, float(v2[r, 0])))
                elif q in derniere:
                    vals.append((q, None, derniere[q]))
            totaux[(i, code)] = vals
        for r in par_match.get(i, ()):
            if Zp['ok'][r]:
                derniere[pid[r]] = float(v2[r, 0])
    # minutes corrigées → statistiques recalculées
    res = {'regles': {'cible': CIBLE, 'seuil_banc': SEUIL_BANC, 'p1': P1, 'p2': P2, 'gain_min_pct': GAIN_MIN_PCT, 'seuil_z': SEUIL_Z},
           'equipes_matchs': len(totaux),
           'total_prevu': {'moyenne': round(float(np.mean([sum(v[2] for v in L) for L in totaux.values()])), 1) if totaux else None,
                           'mediane': round(float(np.median([sum(v[2] for v in L) for L in totaux.values()])), 1) if totaux else None},
           'variantes': {}}
    juges = np.array(sorted({v[1] for L in totaux.values() for v in L if v[1] is not None}), dtype=int)
    if not len(juges):
        res['verdict'] = {'retenue': None, 'texte': 'pas de matchs jugeables'}
        return res
    sa = np.array([M[int(mat[r])]['saison'] for r in juges])
    grappe = mat[juges]
    candidats = []
    for var in ('V1', 'V2'):
        mn = v2[:, 0].copy()
        for L in totaux.values():
            new = corriger([v[2] for v in L], var)
            for (q, r, _), x in zip(L, new):
                if r is not None:
                    mn[r] = x
        vc = v2.copy()
        vc[:, 0] = mn
        for s in range(1, W.S):
            vc[:, s] = np.maximum(0.0, W.x_stat(Zp, s, mn) @ np.array(coefs[W.NOMS[s]]))
        b = {'stats': {}}
        for s, nom in enumerate(W.NOMS):
            g = {}
            for k, sel in (('p1', np.isin(sa, P1)), ('p2', np.isin(sa, P2)), ('tout', np.ones(len(sa), bool))):
                rr = juges[sel]
                g[k] = W.gain_eam(v2[rr, s], vc[rr, s], y[rr, s], grappe[sel])
            Fq = J913['stats'][nom].get('fourchettes')
            cv = E.couverture(Fq, vc[juges, s], y[juges, s]) if Fq else None
            b['stats'][nom] = {'p1': g['p1'], 'p2': g['p2'], 'tout': g['tout'], 'couverture_80': cv and cv.get('couverture_80')}
        gm = b['stats']['minutes']
        ok = (gm['p1']['gain_pct'] > 0 and gm['p2']['gain_pct'] > 0 and gm['tout']['gain_pct'] >= GAIN_MIN_PCT
              and gm['tout']['z'] > SEUIL_Z)
        b['retenue_possible'] = bool(ok)
        res['variantes'][var] = b
        if ok:
            candidats.append((gm['tout']['gain_pct'], var))
        journal(f"{var} : minutes EAM {gm['tout']['eam_tenant']} → {gm['tout']['eam_v2']} ({gm['tout']['gain_pct']:+.2f} %, z {gm['tout']['z']}) "
                f"P1 {gm['p1']['gain_pct']:+.2f} % P2 {gm['p2']['gain_pct']:+.2f} %")
    k = max(candidats)[1] if candidats else None
    stats_ok = []
    if k:
        for nom, st in res['variantes'][k]['stats'].items():
            if nom == 'minutes':
                continue
            cv = st['couverture_80']
            if st['p1']['gain_pct'] > 0 and st['p2']['gain_pct'] > 0 and cv is not None and 75 <= cv <= 85:
                stats_ok.append(nom)
    res['verdict'] = {'retenue': k, 'stats_avec_minutes_corrigees': stats_ok,
                      'texte': (f'variante {k} retenue' if k else "rien n'est retenu : la production ne change pas")}
    return res


def main(argv):
    res = etude(argv[1] if len(argv) > 1 else None)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('Minutes ramenées à 240 (NBA) :', json.dumps({'equipes_matchs': res['equipes_matchs'], 'total_prevu': res['total_prevu'],
                                                        'verdict': res['verdict']}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
