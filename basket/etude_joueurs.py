#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_joueurs.py — paquet 748 (07/12/2026, Lucas : « il faut absolument que l'on utilise toutes les statistiques
et qu'elles soient disponibles sur le site »). Étude privée : rien de public, aucune cote.

RÈGLE (proposée le 07/12/2026, acceptée par Lucas, écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Statistiques jugées, une par une : minutes, points, tirs à 2 réussis et tentés, tirs à 3 réussis et tentés, lancers
    francs réussis et tentés, rebonds offensifs, défensifs et totaux, passes, interceptions, pertes de balle, contres,
    fautes commises, fautes provoquées, évaluation (PIR).
  Joueurs jugés : ceux qui ont JOUÉ le match (minutes > 0). La source ne donne pas les compositions avant le match :
    l'étude prévoit « si ce joueur joue » ; les compositions seront à trouver avant tout usage en direct.
  Candidat : temps de jeu attendu × production par minute (moyennes pondérées, plus récent = plus lourd, rappelées
    vers la moyenne de la compétition) × rythme attendu du match (modèle par possessions du paquet 747) / rythme
    habituel du joueur, et, si le réglage le retient, × ce que l'adversaire concède de cette statistique par
    possession / la moyenne de la compétition.
  Témoin : la moyenne du joueur sur la saison en cours (même compétition) avant le match ; sans match cette saison,
    sa moyenne de la saison précédente. Un joueur sans ni l'un ni l'autre n'est pas jugé.
  Découpage (le même que le paquet 747) : réglages choisis stat par stat sur 2015-16 → 2019-20 (notes construites
    depuis 2007-08) ; 2020-21 jamais jugée ; jugement UNE SEULE FOIS sur 2021-22 → 2025-26.
  Mesure : erreur absolue moyenne (EAM). Gain = (EAM témoin − EAM candidat) / EAM témoin.
  Retenu, stat par stat, si : gain ≥ 2 %, gain > 2 erreurs types (erreur type calculée match par match, les joueurs
    d'un même match n'étant pas indépendants), gain positif en EuroLeague ET en EuroCup, et positif sur la validation.
  Fourchettes « 8 fois sur 10 » : quantiles 10 % et 90 % des écarts observés sur la validation, par tranche de la
    valeur prévue ; affichables sur le site seulement si, sur la période jugée, la valeur réelle tombe dedans entre
    75 % et 85 % du temps.
  Rien de tout cela ne touche le % de victoire d'équipe.

Usage : python basket/etude_joueurs.py [dossier brut] [sortie json]
"""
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

SORTIE = os.path.join(ICI, 'etude_joueurs.json')
VALIDATION, JUGER, EXCLUE = EP.VALIDATION, EP.JUGER, EP.EXCLUE

STATS = [('minutes', None), ('points', 'Points'), ('t2_reussis', 'FieldGoalsMade2'), ('t2_tentes', 'FieldGoalsAttempted2'),
         ('t3_reussis', 'FieldGoalsMade3'), ('t3_tentes', 'FieldGoalsAttempted3'), ('lf_reussis', 'FreeThrowsMade'),
         ('lf_tentes', 'FreeThrowsAttempted'), ('rebonds_off', 'OffensiveRebounds'), ('rebonds_def', 'DefensiveRebounds'),
         ('rebonds', 'TotalRebounds'), ('passes', 'Assistances'), ('interceptions', 'Steals'), ('pertes', 'Turnovers'),
         ('contres', 'BlocksFavour'), ('fautes', 'FoulsCommited'), ('fautes_provoquees', 'FoulsReceived'),
         ('evaluation', 'Valuation')]
NS = len(STATS)
NOMS = [s for s, _ in STATS]


def minutes(txt):
    try:
        m, s = str(txt).split(':')
        return int(m) + int(s) / 60
    except (ValueError, AttributeError):
        return 0.0


def charger_joueurs(dossier):
    """Matchs (ordre de EP.charger) avec, pour chaque équipe, les lignes des joueurs qui ont joué."""
    M = EP.charger(dossier)
    feuilles = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for r in d.get('resultats') or []:
            fe = (d.get('feuilles') or {}).get(str(r.get('gamenumber')))
            if fe:
                feuilles[(d['saison'], int(r.get('gamenumber') or 0))] = fe
    for m in M:
        fe = feuilles.get((m['comp'] + str(m['saison']), m['num']))
        m['joueurs'] = {}
        if not fe:
            continue
        for eq in fe.get('Stats') or []:
            for p in eq.get('PlayersStats') or []:
                mn = minutes(p.get('Minutes'))
                pid = str(p.get('Player_ID') or '').strip()
                code = p.get('Team')
                if mn <= 0 or not pid or code not in (m['dom'], m['ext']):
                    continue
                v = np.array([mn] + [float(p.get(k) or 0) for _, k in STATS[1:]])
                m['joueurs'].setdefault(code, []).append((pid, v, p.get('Player')))
    return M


class Pond:
    """Somme pondérée qui oublie : valeur = (Σ λ^k x) / (Σ λ^k w)."""
    __slots__ = ('s', 'w')

    def __init__(self, n):
        self.s, self.w = np.zeros(n), 0.0

    def ajouter(self, x, w, lam):
        self.s = self.s * lam + x
        self.w = self.w * lam + w


def rejouer(M, R_eq, demi_vie, m0):
    """Prévisions du candidat (sans et avec l'effet adversaire) et du témoin, pour chaque joueur ayant joué.
    R_eq : sortie de EP.possessions_simulees (rythme attendu = total attendu / points par possession…), ici on
    recalcule le rythme attendu à partir des moyennes d'équipe tenues ici. Renvoie une liste de lignes."""
    lam = 0.5 ** (1 / demi_vie)
    J = {}                 # (comp, pid) -> {'min': Pond(1), 'taux': Pond(NS), 'rythme': Pond(1)}
    saison = {}            # (comp, pid) -> {saison: [somme, n]}
    eq_r = {}              # (comp, code) -> Pond(1) rythme
    conc = {}              # (comp, code) -> Pond(NS) stats concédées par possession
    lg_taux = {}           # comp -> Pond(NS) taux par minute de la compétition
    lg_conc = {}           # comp -> Pond(NS) stats par possession
    lg_r = {}
    vu_saison = {}
    lignes = []
    for i, m in enumerate(M):
        c = m['comp']
        if vu_saison.get(c) != m['saison']:
            vu_saison[c] = m['saison']
            for (cc, _), x in J.items():           # nouvelle saison : la moitié de l'historique pèse
                if cc == c:
                    for p in x.values():
                        p.s, p.w = p.s * 0.5, p.w * 0.5
        LT = lg_taux.setdefault(c, Pond(NS))
        LC = lg_conc.setdefault(c, Pond(NS))
        LR = lg_r.setdefault(c, Pond(1))
        st = m.get('stats')
        futur = m.get('futur')                 # 752 : match à venir (prévision seule, aucune mise à jour)
        if not m['joueurs'] or (not st and not futur):
            continue
        if st:
            po = (EP.possessions(st[0]) + EP.possessions(st[1])) / 2
            mins = EP.minutes_de(st[0].get('Minutes')) / 5
            rythme = po * 40 / max(mins, 40) if po > 0 else None
        else:
            po, rythme = 0, None
        # rythme attendu du match : moyenne des deux équipes
        r_att = None
        if LR.w > 0:
            lr = float(LR.s[0] / LR.w)
            ra = [float(eq_r[(c, x)].s[0] / eq_r[(c, x)].w) if (c, x) in eq_r and eq_r[(c, x)].w > 0 else lr
                  for x in (m['dom'], m['ext'])]
            r_att = sum(ra) / 2
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            for pid, v, nom in m['joueurs'].get(code, []):
                k = (c, pid)
                x = J.get(k)
                sa = saison.get(k, {})
                temoin = None
                if m['saison'] in sa and sa[m['saison']][1] > 0:
                    temoin = sa[m['saison']][0] / sa[m['saison']][1]
                elif m['saison'] - 1 in sa and sa[m['saison'] - 1][1] > 0:
                    temoin = sa[m['saison'] - 1][0] / sa[m['saison'] - 1][1]
                if temoin is not None and x is not None and x['min'].w > 0 and LT.w > 0 and r_att:
                    mn = float(x['min'].s[0] / x['min'].w)
                    lt = LT.s / LT.w
                    taux = (x['taux'].s + m0 * lt) / (x['taux'].w + m0)
                    rp = float(x['rythme'].s[0] / x['rythme'].w) if x['rythme'].w > 0 else r_att
                    f_r = r_att / rp if rp > 0 else 1.0
                    pred = taux * mn * f_r
                    pred[0] = mn
                    # effet adversaire : ce qu'il concède par possession, rapporté à la compétition
                    A = conc.get((c, adv))
                    f_a = np.ones(NS)
                    if A is not None and A.w > 0 and LC.w > 0:
                        la = LC.s / LC.w
                        aa = (A.s + 10 * la) / (A.w + 10)
                        f_a = np.where(la > 0, aa / np.where(la > 0, la, 1), 1.0)
                        f_a[0] = 1.0
                    lignes.append((i, m['comp'], m['saison'], v, temoin, pred, pred * f_a, pid, nom))
        if futur:
            continue
        # mises à jour après le match
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            tot = np.zeros(NS)
            for pid, v, nom in m['joueurs'].get(code, []):
                k = (c, pid)
                x = J.setdefault(k, {'min': Pond(1), 'taux': Pond(NS), 'rythme': Pond(1)})
                x['min'].ajouter(np.array([v[0]]), 1.0, lam)
                x['taux'].ajouter(v, v[0], lam)                 # taux par minute (la 1re case n'est pas utilisée)
                if rythme:
                    x['rythme'].ajouter(np.array([rythme]), 1.0, lam)
                s_ = saison.setdefault(k, {}).setdefault(m['saison'], [np.zeros(NS), 0])
                s_[0] = s_[0] + v
                s_[1] += 1
                LT.ajouter(v, v[0], 0.999)
                tot += v
            if po > 0:
                conc.setdefault((c, adv), Pond(NS)).ajouter(tot / po, 1.0, lam)
                LC.ajouter(tot / po, 1.0, 0.999)
            if rythme:
                eq_r.setdefault((c, code), Pond(1)).ajouter(np.array([rythme]), 1.0, lam)
        if rythme:
            LR.ajouter(np.array([rythme]), 1.0, 0.995)
    return lignes


def dans(saison, periode):
    return periode[0] <= saison <= periode[1] and saison != EXCLUE


def evaluer(L, j, periode, avec_adv, comp=None):
    """Gain relatif d'EAM pour la stat j, erreur type par match."""
    par_match = {}
    et, ec = 0.0, 0.0
    n = 0
    for (i, cp, sa, v, t, p, pa, _, _) in L:
        if not dans(sa, periode) or (comp and cp != comp):
            continue
        c = (pa if avec_adv else p)[j]
        a, b = abs(v[j] - t[j]), abs(v[j] - c)
        et += a
        ec += b
        n += 1
        d = par_match.setdefault(i, [0.0, 0])
        d[0] += a - b
        d[1] += 1
    if not n or et == 0:
        return {'n': n}
    diffs = np.array([d[0] for d in par_match.values()])
    se_tot = diffs.std(ddof=1) * math.sqrt(len(diffs))          # erreur type de la somme des écarts (par match)
    return {'n': n, 'eam_temoin': round(et / n, 4), 'eam_candidat': round(ec / n, 4),
            'gain_pct': round(100 * (et - ec) / et, 2), 'erreur_type_pct': round(100 * se_tot / et, 2)}


def fourchettes(L, j, avec_adv):
    """Quantiles 10 % / 90 % des écarts (réel − prévu) sur la validation, par décile de la valeur prévue."""
    pv, ec = [], []
    for (i, cp, sa, v, t, p, pa, _, _) in L:
        if dans(sa, VALIDATION):
            c = (pa if avec_adv else p)[j]
            pv.append(c)
            ec.append(v[j] - c)
    pv, ec = np.array(pv), np.array(ec)
    bornes = np.quantile(pv, np.linspace(0, 1, 11))
    q = []
    for b0, b1 in zip(bornes[:-1], bornes[1:]):
        s = ec[(pv >= b0) & (pv <= b1)]
        q.append((float(b0), float(b1), float(np.quantile(s, 0.1)) if len(s) else 0.0, float(np.quantile(s, 0.9)) if len(s) else 0.0))
    return q


def couverture(L, j, avec_adv, Q, periode):
    dedans = n = 0
    for (i, cp, sa, v, t, p, pa, _, _) in L:
        if not dans(sa, periode):
            continue
        c = (pa if avec_adv else p)[j]
        lo, hi = Q[-1][2], Q[-1][3]
        for b0, b1, a, b in Q:
            if c <= b1:
                lo, hi = a, b
                break
        n += 1
        dedans += (c + lo) <= v[j] <= (c + hi)
    return round(100 * dedans / n, 1) if n else None


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    M = charger_joueurs(dossier)
    print(f"{len(M)} matchs, {sum(len(x) for m in M for x in m['joueurs'].values())} lignes de joueurs", flush=True)
    essais = {}
    for hv in (5, 10, 20, 40):
        for m0 in (20, 60, 150):
            L = rejouer(M, None, hv, m0)
            for j, s in enumerate(NOMS):
                for adv in (False, True):
                    if j == 0 and adv:
                        continue
                    r = evaluer(L, j, VALIDATION, adv)
                    cle = (s, hv, m0, adv)
                    essais[cle] = r.get('gain_pct', -999)
            print(f'  demi-vie {hv}, poids {m0} : {len(L)} lignes', flush=True)
    choix = {}
    for s in NOMS:
        best = max((k for k in essais if k[0] == s), key=lambda k: essais[k])
        choix[s] = {'demi_vie': best[1], 'poids_minutes': best[2], 'adversaire': best[3], 'gain_validation_pct': essais[best]}
    caches = {}
    out = {}
    for j, s in enumerate(NOMS):
        c = choix[s]
        cle = (c['demi_vie'], c['poids_minutes'])
        if cle not in caches:
            caches[cle] = rejouer(M, None, *cle)
        L = caches[cle]
        adv = c['adversaire']
        val = evaluer(L, j, VALIDATION, adv)
        tout = evaluer(L, j, JUGER, adv)
        par = {cp: evaluer(L, j, JUGER, adv, cp) for cp in ('E', 'U')}
        ok = bool(tout.get('n') and tout['gain_pct'] >= 2 and tout['gain_pct'] > 2 * tout['erreur_type_pct']
                  and par['E'].get('gain_pct', -1) > 0 and par['U'].get('gain_pct', -1) > 0 and val.get('gain_pct', -1) > 0)
        Q = fourchettes(L, j, adv)
        cv = couverture(L, j, adv, Q, JUGER)
        out[s] = {'reglage': c, 'validation': val, 'juge': tout, 'par_competition': par, 'retenu': ok,
                  'couverture_80_pct': cv, 'fourchette_affichable': bool(cv is not None and 75 <= cv <= 85),
                  'fourchettes': [[round(x, 2) for x in q] for q in Q]}
        print(f"{s:18s} gain {tout.get('gain_pct')} % ± {tout.get('erreur_type_pct')} · E {par['E'].get('gain_pct')} · "
              f"U {par['U'].get('gain_pct')} · val {val.get('gain_pct')} · EAM {tout.get('eam_temoin')} → {tout.get('eam_candidat')}"
              f" · {'RETENU' if ok else 'non'} · couverture {cv} %", flush=True)
    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': "par stat : gain d'EAM ≥ 2 %, > 2 erreurs types (par match), positif en EuroLeague et en EuroCup et sur "
                    "la validation 2015-16 → 2019-20 ; jugé une fois sur 2021-22 → 2025-26 ; fourchettes affichables si "
                    "couverture 75–85 %",
           'stats': out}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
