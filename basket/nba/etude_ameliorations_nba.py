#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_ameliorations_nba.py — paquet 1154 (29/12/2026, Lucas : « Lance tout »). Quatre pistes d'amélioration
des projections des joueurs NBA, chacune avec son propre verdict. Études sportives seulement.

RÈGLES (écrites ici AVANT tout calcul ; elles ne bougent plus)
=============================================================
Commun aux quatre : le tenant = les modèles v2 (913) des minutes et des statistiques, réappris sur les MÊMES saisons que
le candidat. APPRENDRE sur 2016-17 → 2025-26 (2020-21 exclue) ; JUGER UNE SEULE FOIS sur la saison en cours 2026-27, sur
toutes les lignes exploitables jouées à ce jour. Erreur absolue moyenne (EAM), z par grappes (les joueurs d'un match).
Statistiques jugées : points, rebonds, passes, 3 points réussis (sauf mention). Chaque statistique a son verdict ; « toutes
les lignes » veut dire toutes les lignes jugées de cette statistique.
Groupes de postes (fixés ici, calculés sur son passé avant le match, oubli de demi-vie 40 matchs, au moins 100 minutes,
sinon « ailier ») : « intérieur » si rebonds sur 36 minutes ≥ 9,0 et passes sur 36 < 6,0 ; sinon « meneur ou arrière » si
passes sur 36 ≥ 5,0 ; sinon « ailier ».

A. MEILLEURS JOUEURS. Pour chaque statistique, deux termes en plus dans le modèle de la statistique : max(0, t − q75) et
max(0, t − q95), t = la valeur du tenant de la statistique (le « tenant » de 795), q75 et q95 ses quantiles sur les lignes
d'apprentissage. Cas « meilleurs » : t ≥ q90 (apprentissage). RETENU (par statistique) si, sur les cas « meilleurs »
jugés (≥ 300) : EAM plus basse d'au moins 2 % ET z > 2 ; ET sur toutes les lignes : gain ≥ 0 %.

B. OCCASIONS DE REBOND (rebonds seulement). Un terme en plus dans le modèle des rebonds : occ = sa part captée × rebonds
attendus du match × minutes prévues / 48. Part captée = ses rebonds / (rebonds totaux de ses matchs × ses minutes / 48),
sommes avec oubli de demi-vie 20 matchs (au moins 100 minutes, sinon la moyenne de la ligue). Rebonds attendus du match =
moyenne des deux équipes de leurs rebonds totaux par match (les deux équipes réunies), oubli de demi-vie 15 matchs.
RETENU si, sur toutes les lignes de rebonds jugées : EAM plus basse d'au moins 1 % ET z > 2.

C. DÉFENSE PAR POSTE. Un terme en plus : t × (adv_poste − 1), adv_poste = ce que l'adversaire concède par possession au
GROUPE du joueur, rapporté à la ligue pour ce groupe (oubli de demi-vie 20 matchs de l'adversaire), en plus du terme
d'équipe existant. RETENU (par statistique) si, sur toutes les lignes jugées : EAM plus basse d'au moins 0,5 % ET z > 2.

D. ABSENCES PAR POSTE. Minutes : deux termes en plus, minutes perdues des absents du MÊME groupe / 10 et le même × part
de titularisations. Statistiques : un terme en plus, t × part perdue du même groupe (la part de la statistique de l'équipe
que faisaient ses absents du même groupe). Absents et parts : comme 913 (équipe avec oubli, absents = joueurs suivis qui ne
jouent pas). Chaîne complète jugée (minutes du candidat dans les statistiques du candidat). Cas « absence au poste » : au
moins 10 minutes perdues dans le même groupe. RETENU (minutes et chaque statistique) si, sur les cas « absence au poste »
jugés (≥ 300) : EAM plus basse d'au moins 2 % ET z > 2 ; ET sur toutes les lignes : gain ≥ 0 %.

Retenu : branché sur le site dans un paquet suivant (coefficients réappris sur 2016-17 → 2025-26), les tables et les
fourchettes suivent la nouvelle valeur centrale. Non retenu : rien ne change.
Sortie : basket/nba/etude_ameliorations_nba.json.
"""
import datetime as dt
import json
import os
import sys
import time
from collections import defaultdict

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_nba as E  # noqa: E402
import etude_joueurs_v2_nba as W  # noqa: E402

PAQUET = 1154
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025)
JUGER = 2026
STATS = ('points', 'rebonds', 'passes', 't3_reussis')
GROUPES = ('meneur', 'ailier', 'interieur')
SORTIE = os.path.join(ICI, 'etude_ameliorations_nba.json')
d_ = lambda h: 0.5 ** (1.0 / h)
DEC_PROFIL, DEC_CAPT, DEC_EQ, DEC_CONC = d_(40), d_(20), d_(15), d_(20)
K = {n: E.COL_STATS[W.IX[n]] for n in ('minutes', 'points', 'rebonds', 'passes', 't3_reussis')}


def groupe(pr):
    mn, rb, ps = pr
    if mn < 100:
        return 'ailier'
    r36, a36 = 36 * rb / mn, 36 * ps / mn
    if r36 >= 9.0 and a36 < 6.0:
        return 'interieur'
    return 'meneur' if a36 >= 5.0 else 'ailier'


def passe(M):
    """{(i, pid): {'g', 'capt', 'reb_att', 'advp': {stat: ratio}, 'mp_meme', 'part_meme': {stat: part}}} AVANT le match."""
    prof = {}                                   # pid → [min, reb, passes] avec oubli
    capt = {}                                   # pid → [reb, opportunités-minutes]
    rebm = {}                                   # équipe → [somme, poids] des rebonds totaux de ses matchs
    conc = {}                                   # équipe → {groupe: vecteur stats/possession}
    ligue = {}                                  # groupe → vecteur
    T = {}                                      # équipe → {pid: [minutes, vecteur stats]} (comme 913, oubli DEC5)
    eq_de = {}                                  # pid → dernière équipe
    lig_capt = [0.0, 0.0]
    out = {}
    for i, m in enumerate(M):
        if not m.get('exploitable'):
            continue
        dom, ext = m['dom'], m['ext']
        att = []
        for c in (dom, ext):
            s, w = rebm.get(c, (0.0, 0.0))
            att.append(s / w if w > 0 else None)
        att = [a for a in att if a is not None]
        reb_att = float(np.mean(att)) if att else 88.0
        lcap = lig_capt[0] / lig_capt[1] if lig_capt[1] > 0 else 0.1
        for code, adv in ((dom, ext), (ext, dom)):
            pres = {j[0] for j in m['joueurs'][code]}
            Tc = T.get(code, {})
            tot = {n: 0.0 for n in STATS}
            perdu_g = {g: {n: 0.0 for n in STATS} for g in GROUPES}
            mp_g = {g: 0.0 for g in GROUPES}
            for q, (mn, v) in Tc.items():
                for n in STATS:
                    tot[n] += v[n]
                if q not in pres and eq_de.get(q) == code:
                    g = groupe(prof.get(q, (0, 0, 0)))
                    mp_g[g] += mn
                    for n in STATS:
                        perdu_g[g][n] += v[n]
            for j in m['joueurs'][code]:
                pid = j[0]
                g = groupe(prof.get(pid, (0, 0, 0)))
                cp = capt.get(pid)
                ca = cp[0] / cp[1] if cp and cp[1] >= 100 * 88 / 48 / 10 else lcap
                advp = {}
                for n in STATS:
                    a = conc.get(adv, {}).get(g)
                    lg = ligue.get(g)
                    advp[n] = float(a[n] / lg[n]) if a is not None and lg is not None and lg[n] > 0 else 1.0
                out[(i, pid)] = {'g': g, 'capt': ca, 'reb_att': reb_att, 'advp': advp, 'mp_meme': mp_g[g],
                                 'part_meme': {n: (perdu_g[g][n] / tot[n] if tot[n] > 0 else 0.0) for n in STATS}}
        # ── mise à jour après le match
        reb_tot = sum(float(j[K['rebonds']]) for c in (dom, ext) for j in m['joueurs'][c])
        poss = max(float(m.get('poss') or 100.0), 60.0)
        for code, adv in ((dom, ext), (ext, dom)):
            s, w = rebm.get(code, (0.0, 0.0))
            rebm[code] = (s * DEC_EQ + reb_tot, w * DEC_EQ + 1.0)
            Tc = T.setdefault(code, {})
            for q in list(Tc):
                Tc[q][0] *= W.DEC5
                for n in STATS:
                    Tc[q][1][n] *= W.DEC5
            par_g = {g: {n: 0.0 for n in STATS} for g in GROUPES}
            for j in m['joueurs'][code]:
                pid, mn = j[0], float(j[K['minutes']])
                g = groupe(prof.get(pid, (0, 0, 0)))
                for n in STATS:
                    par_g[g][n] += float(j[K[n]])
                p = prof.get(pid, (0.0, 0.0, 0.0))
                prof[pid] = (p[0] * DEC_PROFIL + mn, p[1] * DEC_PROFIL + float(j[K['rebonds']]),
                             p[2] * DEC_PROFIL + float(j[K['passes']]))
                if mn > 0:
                    cp = capt.get(pid, (0.0, 0.0))
                    o = reb_tot * mn / 48.0
                    capt[pid] = (cp[0] * DEC_CAPT + float(j[K['rebonds']]), cp[1] * DEC_CAPT + o)
                    lig_capt[0] = lig_capt[0] * 0.9999 + float(j[K['rebonds']])
                    lig_capt[1] = lig_capt[1] * 0.9999 + o
                v = {n: float(j[K[n]]) for n in STATS}
                if pid in Tc:
                    Tc[pid][0] += mn
                    for n in STATS:
                        Tc[pid][1][n] += v[n]
                else:
                    Tc[pid] = [mn, v]
                eq_de[pid] = code
            for q in [q for q, (mn, _) in Tc.items() if mn < 0.3]:
                del Tc[q]
            # ce que ADV concède à chaque groupe de CODE
            cg = conc.setdefault(adv, {})
            for g in GROUPES:
                x = {n: par_g[g][n] / poss for n in STATS}
                cg[g] = x if g not in cg else {n: cg[g][n] * DEC_CONC + x[n] * (1 - DEC_CONC) for n in STATS}
                ligue[g] = x if g not in ligue else {n: ligue[g][n] * 0.999 + x[n] * 0.001 for n in STATS}
    return out


def etude(journal=print):
    t0 = time.time()
    M, P, mu, J795 = W.charger_tout()
    C = E.passe_joueurs(M, P)
    cand, _, _ = W.tenant_de(C, J795)
    Z = W.matrices(C, W.passe_v2(M, P, mu), cand)
    F = passe(M)
    n = len(C['match'])
    y = C['y'].astype(float)
    sa, gr = C['saison'], C['match']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    jg = (sa == JUGER) & Z['ok']
    f = [F.get((int(C['match'][r]), C['pid'][r])) for r in range(n)]
    okf = np.array([x is not None for x in f])
    app &= okf
    jg &= okf
    vide = {'g': 'ailier', 'capt': 0.1, 'reb_att': 88.0, 'advp': {s: 1.0 for s in STATS}, 'mp_meme': 0.0,
            'part_meme': {s: 0.0 for s in STATS}}
    f = [x or vide for x in f]
    X0 = W.x_minutes(Z)
    b0 = W.moindres_carres(X0[app], y[app, 0])
    p0 = np.maximum(0.0, X0 @ b0)

    def juge(q0, q1, s, ou):
        return W.gain_eam(q0[ou], q1[ou], y[ou, s], gr[ou]) if ou.sum() > 30 else None

    def modele(A, s):
        c = W.moindres_carres(A[app], y[app, s])
        return np.maximum(0.0, A @ c), c

    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLES' + __doc__.split('RÈGLES', 1)[1].split('Sortie :')[0].rstrip(),
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum())},
           'groupes_juges': {g: int(sum(1 for r in np.flatnonzero(jg) if f[r]['g'] == g)) for g in GROUPES}}
    base = {}
    for nom in STATS:
        s = W.IX[nom]
        base[nom] = modele(W.x_stat(Z, s, p0), s)[0]

    # A. meilleurs joueurs
    A = {}
    for nom in STATS:
        s = W.IX[nom]
        t = Z['tenant'][:, s]
        q75, q90, q95 = (float(np.quantile(t[app], q)) for q in (0.75, 0.90, 0.95))
        X1 = np.column_stack([W.x_stat(Z, s, p0), np.maximum(0, t - q75), np.maximum(0, t - q95)])
        q1, _ = modele(X1, s)
        top = jg & (t >= q90)
        h, tout = juge(base[nom], q1, s, top), juge(base[nom], q1, s, jg)
        if h:
            h['biais_tenant'] = round(float((base[nom][top] - y[top, s]).mean()), 3)
        A[nom] = {'seuil_meilleurs': round(q90, 2), 'meilleurs': h, 'tout': tout,
                  'retenu': bool(h and h['n'] >= 300 and h['gain_pct'] >= 2.0 and h['z'] > 2 and tout['gain_pct'] >= 0)}
    res['A_meilleurs'] = A

    # B. occasions de rebond
    s = W.IX['rebonds']
    occ = np.array([x['capt'] * x['reb_att'] for x in f]) * p0 / 48.0
    q1, _ = modele(np.column_stack([W.x_stat(Z, s, p0), occ]), s)
    h = juge(base['rebonds'], q1, s, jg)
    res['B_occasions_rebond'] = {'tout': h, 'retenu': bool(h and h['gain_pct'] >= 1.0 and h['z'] > 2)}

    # C. défense par poste
    Cc = {}
    for nom in STATS:
        s = W.IX[nom]
        t = Z['tenant'][:, s]
        adv = np.array([x['advp'][nom] for x in f])
        q1, _ = modele(np.column_stack([W.x_stat(Z, s, p0), t * (adv - 1.0)]), s)
        h = juge(base[nom], q1, s, jg)
        Cc[nom] = {'tout': h, 'retenu': bool(h and h['gain_pct'] >= 0.5 and h['z'] > 2)}
    res['C_defense_poste'] = Cc

    # D. absences par poste (chaîne complète)
    mpm = np.array([x['mp_meme'] for x in f]) / 10.0
    X1 = np.column_stack([X0, mpm, mpm * Z['part_tit']])
    b1 = W.moindres_carres(X1[app], y[app, 0])
    p1 = np.maximum(0.0, X1 @ b1)
    cas = jg & (mpm >= 1.0)
    Dd = {}
    h, tout = juge(p0, p1, 0, cas), juge(p0, p1, 0, jg)
    Dd['minutes'] = {'absence_au_poste': h, 'tout': tout,
                     'retenu': bool(h and h['n'] >= 300 and h['gain_pct'] >= 2.0 and h['z'] > 2 and tout['gain_pct'] >= 0)}
    for nom in STATS:
        s = W.IX[nom]
        t = Z['tenant'][:, s]
        pm = np.array([x['part_meme'][nom] for x in f])
        q1, _ = modele(np.column_stack([W.x_stat(Z, s, p1), t * pm]), s)
        h, tout = juge(base[nom], q1, s, cas), juge(base[nom], q1, s, jg)
        Dd[nom] = {'absence_au_poste': h, 'tout': tout,
                   'retenu': bool(h and h['n'] >= 300 and h['gain_pct'] >= 2.0 and h['z'] > 2 and tout['gain_pct'] >= 0)}
    res['D_absences_poste'] = Dd
    res['retenus'] = ([f'A:{k}' for k, v in A.items() if v['retenu']] + (['B:rebonds'] if res['B_occasions_rebond']['retenu'] else [])
                      + [f'C:{k}' for k, v in Cc.items() if v['retenu']] + [f'D:{k}' for k, v in Dd.items() if v['retenu']])
    res['temps_s'] = round(time.time() - t0, 1)
    journal(f"1154 : retenus {res['retenus'] or 'aucun'} · {res['temps_s']} s")
    return res


def main():
    res = etude()
    with open(SORTIE, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
