#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_coequipiers_incertains_europe.py — paquet 1226 (31/12/2026, Lucas : « lance tout »). EuroLeague (E) et
EuroCup (U) : les joueurs à GROS TEMPS DE JEU quand des coéquipiers de la rotation sont INCERTAINS. Les audits 1209 / 1210
montrent les gros temps de jeu sous-estimés aux points ; la projection européenne (v2) n'a aucune caractéristique
« coéquipiers absents » (pas de rapport de blessures en Europe). Le site marque pourtant déjà « incertain » un joueur de la
rotation qui n'a joué aucun des 2 derniers matchs (764, basket/previsions.py absents_recents), connu avant le match. Leur
temps de jeu se reporte-t-il sur les joueurs restants ? Étude sportive seulement.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Par compétition (jamais mélangées), critères dont la table du site vient de 1184. Minutes perdues d'une équipe avant un
match : somme, sur ses incertains (rotation = joueurs vus sur ses 5 derniers matchs de la saison ; incertain = aucun des
2 derniers), de leurs minutes moyennes sur ces 5 matchs (matchs joués). Ligne CONCERNÉE : joueur entré, minutes attendues
(v2) d'au moins 20, et au moins 20 minutes perdues dans son équipe. Tenant : la table du site (1184, puis 1191, puis 1210).
Candidat : logit(p') = logit(p) + δ(critère) sur les lignes concernées (les autres : rien), δ appris sur l'apprentissage
de 1173 (2010-11 → 2019-20, lignes concernées).
JUGEMENT 1 sur 2021-22 → 2025-26 (lignes concernées), par (compétition, critère) : RETENU-1 si au moins 1 000 lignes ET
gain de log loss ≥ 0,002 ET z > 2 (grappes de match) ET pire tranche pas pire que celle du tenant de plus d'un point.
Retenu : appliqué sur le site aux joueurs concernés (après 1210). JUGEMENT 2 : matchs du 31/12/2026 au 28/02/2027, à
partir du 01/03/2027 (au moins 500 lignes concernées), mêmes conditions ; retiré s'il n'y passe pas.
Sortie : basket/etude_coequipiers_incertains_europe.json.
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, 'nba')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_nba as E  # noqa: E402
import etude_tables_joueur_nba as T  # noqa: E402
import etude_lois_joueur_europe as LE  # noqa: E402
import etude_minutes_dabord_europe as MDE  # noqa: E402
import etude_joueur_moins_10_min_europe as M91  # noqa: E402
import etude_statut_rapport_nba as INC  # noqa: E402
import etude_tranches_minutes_europe as TM  # noqa: E402
import etude_joueurs as EJ  # noqa: E402
import etude_joueurs_v2_europe as XV  # noqa: E402

PAQUET = 1226
SORTIE = os.path.join(ICI, 'etude_coequipiers_incertains_europe.json')
MIN_V2, MIN_PERDUES = 20.0, 20.0
DU, AU = '2026-12-31', '2027-02-28'


def minutes_perdues(M):
    """{(indice de match, équipe): minutes perdues} avant chaque match (matchs antérieurs de la saison seulement)."""
    hist, out = {}, {}
    for i, m in enumerate(M):
        for code in (m['dom'], m['ext']):
            h = hist.get((m['comp'], m['saison'], code), [])
            der5, der2 = h[-5:], h[-2:]
            pres2 = {pid for j in der2 for pid, _ in j}
            mins = {}
            for j in der5:
                for pid, mn in j:
                    mins.setdefault(pid, []).append(mn)
            out[(i, code)] = float(sum(np.mean(v) for pid, v in mins.items() if pid not in pres2)) if len(h) >= 2 else 0.0
        for code in (m['dom'], m['ext']):
            J = (m.get('joueurs') or {}).get(code)
            if J and not m.get('futur'):
                hist.setdefault((m['comp'], m['saison'], code), []).append([(pid, float(v[0])) for pid, v, *_ in J])
    return out


def concernees(X, cles, M, MP):
    eq = []
    for i, pid in cles:
        code = next((c for c, J in (M[i].get('joueurs') or {}).items() if any(p == pid for p, *_ in J)), None)
        eq.append(MP.get((i, code), 0.0) if code else 0.0)
    eq = np.array(eq)
    return (np.nan_to_num(X['v2min'], nan=0.0) >= MIN_V2) & (eq >= MIN_PERDUES), eq


def cles_comp(comp):
    """Les clés (indice, joueur) dans l'ordre des lignes de LE.donnees pour cette compétition."""
    regle_j = json.load(open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8'))['stats']
    M = EJ.charger_joueurs(XV.BRUT)
    TEN = XV.tenants(M, regle_j)
    return M, sorted(k for k in TEN if M[k[0]]['comp'] == comp)


def evaluer(X, Si, A, A10, crit, rows_app, rows_j, delta=None):
    D = X['D']
    D['dix'] = np.zeros(len(D['sa']), bool)
    D['dix'][rows_j] = True
    if delta is None:
        D['dix'][rows_app] = True
    B = MDE.bruts(X, Si['lois'], Si['scenarios'])
    R, dl_out = {}, {}
    for k in crit:
        def table(rows):
            Tb = TM.tables_site(X, Si, A, k, B, rows)
            if A10 and k in A10.get('delta', {}):
                dj = np.array([A10['delta'][k][str(t)] for t in D['tr'][rows]])
                Tb = np.minimum.accumulate(TM.decaler(Tb, dj[None, :]), axis=0)
            return Tb
        if delta is None:
            Ta = table(rows_app)
            pa = np.concatenate([Ta[N - 1] for N in LE.SEUILS[k]])
            ha = np.concatenate([(X['reel'][k][rows_app] >= N).astype(float) for N in LE.SEUILS[k]])
            dl = round(INC.apprendre_delta(pa, ha), 4) if len(pa) >= 500 else 0.0
        else:
            dl = delta[k]
        dl_out[k] = dl
        if len(rows_j) == 0:
            R[k] = {'n': 0, 'passe': False}
            continue
        Tj = table(rows_j)
        L0, L1, A0, A1, H = [], [], [], [], []
        for N in LE.SEUILS[k]:
            p0 = np.clip(Tj[N - 1], 1e-6, 1 - 1e-6)
            p1 = np.clip(TM.decaler(p0, dl), 1e-6, 1 - 1e-6)
            h = (X['reel'][k][rows_j] >= N).astype(float)
            L0.append(T.logloss(p0, h)), L1.append(T.logloss(p1, h)), A0.append(p0), A1.append(p1), H.append(h)
        g, _, z = E.gain_grappes(np.mean(L0, axis=0) - np.mean(L1, axis=0), D['C']['match'][rows_j])
        Hc = np.concatenate(H)
        v = {'n': int(len(rows_j)), 'gain': round(float(g), 5), 'z': round(float(z), 1),
             'pire_tranche_tenant': T.calibration(np.concatenate(A0), Hc), 'pire_tranche_candidat': T.calibration(np.concatenate(A1), Hc),
             'ecart_tenant_pts': round(100 * float(Hc.mean() - np.concatenate(A0).mean()), 2),
             'ecart_candidat_pts': round(100 * float(Hc.mean() - np.concatenate(A1).mean()), 2), 'delta': dl}
        v['passe'] = bool(T.passe(v))
        R[k] = v
    return R, dl_out


def etude(journal=print):
    t0 = time.time()
    DATA, _ = LE.donnees()
    J84 = json.load(open(MDE.SORTIE, encoding='utf-8'))
    A91, A10 = M91.actifs(), TM.actifs()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'jugement_1': {}, 'retenus': {}, 'site': {}, 'lignes': {}}
    for comp, X in DATA.items():
        crit = J84['branches'].get(comp) or []
        if not crit:
            continue
        M, cles = cles_comp(comp)
        assert len(cles) == len(X['D']['sa'])
        conc, _ = concernees(X, cles, M, minutes_perdues(M))
        MDE.preparer(X)
        D = X['D']
        entre = (X['reel_min'] > 0) & np.isfinite(X['v2min']) & conc
        app = np.flatnonzero(entre & (D['sa'] >= LE.APPRENDRE[0]) & (D['sa'] <= LE.APPRENDRE[1]))
        jg = np.flatnonzero(entre & (D['sa'] >= LE.JUGER[0]) & (D['sa'] <= LE.JUGER[1]))
        R, dl = evaluer(X, J84['site'][comp], A91.get(comp) or {}, (A10 or {}).get(comp), crit, app, jg)
        for v in R.values():
            v['passe_1'] = bool(v.pop('passe') and v['n'] >= 1000)
        res['jugement_1'][comp] = R
        res['retenus'][comp] = [k for k, v in R.items() if v['passe_1']]
        res['site'][comp] = {'delta': dl}
        res['lignes'][comp] = {'apprentissage': int(len(app)), 'jugement': int(len(jg))}
        journal(f"1226 {comp} : {len(jg)} lignes concernées · retenus {res['retenus'][comp] or 'aucun'} ({time.time() - t0:.0f} s)")
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def actifs(chemin=None):
    """{comp: {critère: δ}} retenus (jugement 2 compris) ; {} sinon."""
    try:
        X = json.load(open(chemin or SORTIE, encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    ret = {c: list(v) for c, v in (X.get('retenus') or {}).items() if v}
    try:
        Sx = json.load(open((chemin or SORTIE).replace('.json', '_suite.json'), encoding='utf-8'))
        if Sx.get('juge'):
            ret = {c: [k for k in v if k in (Sx.get('retenus') or {}).get(c, [])] for c, v in ret.items()}
    except (OSError, ValueError):
        pass
    return {c: {k: X['site'][c]['delta'][k] for k in v} for c, v in ret.items() if v}


def main():
    res = etude()
    json.dump(res, open(SORTIE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
