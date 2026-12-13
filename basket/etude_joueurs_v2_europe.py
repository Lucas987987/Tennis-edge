#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_joueurs_v2_europe.py — paquet 916 (13/12/2026, Lucas : « joueurs v2 Europe »). La méthode des joueurs
NBA v2 (basket/nba/etude_joueurs_v2_nba.py, paquet 913) sur l'EuroLeague et l'EuroCup. Étude sportive seulement :
feuilles de match officielles, rien d'autre.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Le tenant : ce que le site affiche aujourd'hui pour chaque (compétition, statistique) — le candidat de l'étude 748
quand il est retenu (avec ou sans l'effet adversaire, selon son réglage), sinon la moyenne de la saison. Les
(compétition, statistique) dont le centre vient de l'étude 783 (branchement 788 : EuroLeague tirs à 2 tentés ;
EuroCup points, tirs à 2 tentés) ne sont PAS concernées : elles gardent 783.
Différence avec la NBA : aucun rapport de blessures avant le match en Europe. Les caractéristiques « coéquipiers
absents » n'existent donc pas ici ; tout le reste est repris, calculé avec les seuls matchs antérieurs :
  - le passé récent du joueur : oubli rapide (demi-vie 3 matchs), son dernier match, titulaire au dernier match et part
    de matchs titulaire (demi-vie 5), jours depuis son dernier match, matchs de l'équipe manqués juste avant, nouveau
    dans l'équipe ;
  - l'adversaire : ce qu'il concède par possession, stat par stat (demi-vie 20 matchs), rapporté à la compétition ;
  - le match : écart attendu (modèle par possessions 747), total attendu rapporté à la compétition, domicile.
Modèle : minutes d'abord, puis chaque statistique, régression médiane (moindres écarts absolus, moindres carrés
repondérés, plancher 0,25, 30 tours), APPRISE SÉPARÉMENT pour chaque compétition. Les termes de contexte multiplient la
valeur du tenant (plus l'écart des minutes v2 au tenant). Sans grille ni réglage.
Découpage (celui de 747/748) : APPRENDRE sur 2010-11 → 2019-20 (notes depuis 2007-08) ; 2020-21 exclue ; JUGER UNE
SEULE FOIS sur 2021-22 → 2025-26 ; 2026-27 (en cours) jamais jugée, en information.
RETENU, par (compétition, statistique), si sur la période jugée : ≥ 1 000 cas ; gain d'erreur absolue moyenne sur le
tenant ≥ 1 % ET > 3 erreurs types (calculées match par match) ; ET fourchette 80 % v2 bonne (couverture 75-85 %) ; ET
table « au moins N » v2 calibrée (tranches de 10 % d'au moins 200 questions à 3 points au plus) — la page ne doit
jamais lire une table apprise autour d'un autre centre. Pour une statistique retenue, les corrections « séries » (791)
et les modèles du direct (807, 810), appris autour de l'ancien centre, ne sont plus appliqués.
Sortie : basket/etude_joueurs_v2_europe.json.

Usage : python basket/etude_joueurs_v2_europe.py [dossier brut]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, 'nba')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_joueurs as EJ  # noqa: E402
import etude_possessions as EP  # noqa: E402
import etude_nba as EN  # noqa: E402 — mesures communes (gain par grappes, fourchettes, tables, calibration)

PAQUET = 916
BRUT = os.path.join(ICI, 'brut')
SORTIE = os.path.join(ICI, 'etude_joueurs_v2_europe.json')
APPRENDRE, JUGER, EXCLUE, EN_COURS = (2010, 2019), (2021, 2025), 2020, 2026
MIN_CAS, SEUIL_Z, GAIN_MIN_PCT = 1000, 3.0, 1.0
NS, NOMS = EJ.NS, EJ.NOMS
IX = {n: k for k, n in enumerate(NOMS)}
DEC3, DEC5, DEC20, DEC_LIGUE = 0.5 ** (1 / 3), 0.5 ** (1 / 5), 0.5 ** (1 / 20), 0.5 ** (1 / 400)
NOMS_MIN = ('1', 'tenant', 'saison', 'recent3', 'dernier', 'titulaire_dernier', 'part_titulaire', 'ecart_abs',
            'ecart_abs_x_titulaire', 'domicile', 'retour', 'retour_x_tenant', 'repos_7j', 'nouveau', 'nouveau_x_tenant')
NOMS_STAT = ('1', 'tenant', 'saison', 'recent3', 'dernier', 'x_minutes_v2', 'x_adversaire', 'x_total', 'x_domicile',
             'x_ecart_abs', 'x_nouveau', 'x_retour')


def branches_783():
    try:
        with open(os.path.join(ICI, 'calibration_788.json'), encoding='utf-8') as f:
            C = json.load(f)['stats']
        return {(c, s) for c, S in C.items() for s, x in S.items() if x.get('branchee')}
    except (OSError, ValueError, KeyError):
        return set()


def titulaires(dossier):
    """{(comp, saison, numéro): {pid: 0/1}} — IsStarter des feuilles officielles."""
    out = {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        comp, saison = d['saison'][0], int(d['saison'][1:])
        for num, fe in (d.get('feuilles') or {}).items():
            T = {}
            for eq in fe.get('Stats') or []:
                for p in eq.get('PlayersStats') or []:
                    pid = str(p.get('Player_ID') or '').strip()
                    if pid:
                        T[pid] = int(bool(p.get('IsStarter')))
            out[(comp, saison, int(num))] = T
    return out


def tenants(M, regle_j):
    """{(indice, pid): (réel[18], témoin[18], tenant[18], algo[18])} — le tenant tel que le site l'affiche (748)."""
    par = {}
    for s, x in regle_j.items():
        par.setdefault((x['reglage']['demi_vie'], x['reglage']['poids_minutes']), []).append(s)
    out = {}
    for (hv, m0), stats in par.items():
        for (i, cp, sa, v, t, p, pa, pid, nom) in EJ.rejouer(M, None, hv, m0):
            d = out.get((i, pid))
            if d is None:
                d = out[(i, pid)] = [np.array(v, dtype=float), np.array(t, dtype=float), np.array(t, dtype=float), np.zeros(NS)]
            for s in stats:
                j = IX[s]
                if regle_j[s].get('retenu'):
                    d[2][j] = float((pa if regle_j[s]['reglage']['adversaire'] else p)[j])
                    d[3][j] = 1
    return out


class EtatEurope:
    """L'état « avant match » des caractéristiques v2 (sans absences), par compétition ; mis à jour APRÈS le match."""

    def __init__(self):
        self.J = {}
        self.nb_eq = collections.Counter()
        self.conc = {}
        self.ligue = {}
        self.total = {}

    def caracteristiques(self, m, code, pids, tit):
        c = m['comp']
        adv = m['ext'] if code == m['dom'] else m['dom']
        L = self.ligue.get(c)
        A = self.conc.get((c, adv))
        ratio = np.where(L > 0, A / np.maximum(L, 1e-9), 1.0) if (L is not None and A is not None) else np.ones(NS)
        out = {}
        for pid in pids:
            e = self.J.get((c, pid))
            if e is None:
                continue
            nouveau = int(e['equipe'] != code)
            manques = 0 if nouveau else max(0, self.nb_eq[(c, code)] - e['dernier_eq'] - 1)
            out[pid] = {'dernier': e['dernier'], 'recent3': e['n3'] / max(e['w3'], 1e-9), 'tit_dernier': e['tit'],
                        'part_tit': e['ts'] / max(e['tw'], 1e-9), 'repos': min(30, (m['date'] - e['jour']).days),
                        'retour': int(manques > 0), 'nouveau': nouveau, 'adversaire': ratio,
                        'domicile': int(code == m['dom'])}
        return out

    def maj(self, m, tit):
        c = m['comp']
        st = m.get('stats')
        tot = {}
        for code in (m['dom'], m['ext']):
            J = m['joueurs'].get(code) or []
            if not J:
                continue
            self.nb_eq[(c, code)] += 1
            tv = np.zeros(NS)
            for pid, v, nom in J:
                v = np.asarray(v, dtype=float)
                tv += v
                e = self.J.get((c, pid)) or {'n3': np.zeros(NS), 'w3': 0.0, 'ts': 0.0, 'tw': 0.0}
                t = tit.get(pid, 0)
                e.update(dernier=v, tit=t, jour=m['date'], equipe=code, dernier_eq=self.nb_eq[(c, code)] - 1,
                         n3=e['n3'] * DEC3 + v, w3=e['w3'] * DEC3 + 1.0, ts=e['ts'] * DEC5 + t, tw=e['tw'] * DEC5 + 1.0)
                self.J[(c, pid)] = e
            tot[code] = tv
        if st and len(tot) == 2:
            po = (EP.possessions(st[0]) + EP.possessions(st[1])) / 2
            if po > 0:
                for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
                    x = tot[adv] / po
                    k = (c, code)
                    self.conc[k] = x if k not in self.conc else self.conc[k] * DEC20 + x * (1 - DEC20)
                    self.ligue[c] = x if c not in self.ligue else self.ligue[c] * DEC_LIGUE + x * (1 - DEC_LIGUE)
        tt = float(m['pd'] + m['pe'])
        self.total[c] = tt if c not in self.total else self.total[c] * DEC_LIGUE + tt * (1 - DEC_LIGUE)


def passe(M, R, T, garder=None):
    """{(indice, pid): caractéristiques} pour les joueurs présents (feuille, ou rotation pour un match à venir)."""
    et = EtatEurope()
    out = {}
    for i, m in enumerate(M):
        tit = T.get((m['comp'], m['saison'], m['num']), {})
        r = R[i]
        if garder is None or i in garder:
            for code in (m['dom'], m['ext']):
                pids = [pid for pid, _, _ in m['joueurs'].get(code) or []]
                for pid, f in et.caracteristiques(m, code, pids, tit).items():
                    e = float(r[1]) if r else 0.0
                    f['ecart'] = e if code == m['dom'] else -e
                    lt = et.total.get(m['comp'])
                    f['total_rel'] = float(r[2]) / lt if (r and lt) else 1.0
                    out[(i, pid)] = f
        if not m.get('futur'):
            et.maj(m, tit)
    return out


def matrice(cles, TEN, F):
    n = len(cles)
    Z = {k: np.zeros(n) for k in ('tit_dernier', 'part_tit', 'repos', 'retour', 'nouveau', 'domicile', 'ecart', 'total_rel')}
    for k in ('dernier', 'recent3', 'adversaire', 'tenant', 'temoin', 'y'):
        Z[k] = np.zeros((n, NS))
    Z['ok'] = np.zeros(n, dtype=bool)
    for r, key in enumerate(cles):
        y, tem, ten, _ = TEN[key]
        Z['y'][r], Z['temoin'][r], Z['tenant'][r] = y, tem, ten
        f = F.get(key)
        if f is None:
            Z['dernier'][r] = Z['recent3'][r] = tem
            Z['adversaire'][r] = 1.0
            Z['total_rel'][r] = 1.0
            continue
        Z['ok'][r] = True
        for k in ('dernier', 'recent3', 'adversaire'):
            Z[k][r] = f[k]
        for k in ('tit_dernier', 'part_tit', 'repos', 'retour', 'nouveau', 'domicile', 'ecart', 'total_rel'):
            Z[k][r] = f[k]
    return Z


def x_minutes(Z):
    t0, tit, ea = Z['tenant'][:, 0], Z['part_tit'], np.abs(Z['ecart']) / 10.0
    return np.column_stack([np.ones(len(t0)), t0, Z['temoin'][:, 0], Z['recent3'][:, 0], Z['dernier'][:, 0], Z['tit_dernier'],
                            tit, ea, ea * tit, Z['domicile'], Z['retour'], Z['retour'] * t0, (Z['repos'] >= 7).astype(float),
                            Z['nouveau'], Z['nouveau'] * t0])


def x_stat(Z, s, m2):
    t = Z['tenant'][:, s]
    mf = m2 / np.maximum(Z['tenant'][:, 0], 1.0) - 1.0
    return np.column_stack([np.ones(len(t)), t, Z['temoin'][:, s], Z['recent3'][:, s], Z['dernier'][:, s], t * mf,
                            t * (Z['adversaire'][:, s] - 1.0), t * (Z['total_rel'] - 1.0), t * Z['domicile'],
                            t * np.abs(Z['ecart']) / 10.0, t * Z['nouveau'], t * Z['retour']])


def lad(X, y, tours=30, plancher=0.25):
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    for _ in range(tours):
        w = 1.0 / np.maximum(np.abs(y - X @ b), plancher)
        Xw = X * w[:, None]
        b = np.linalg.solve(X.T @ Xw + 1e-9 * np.eye(X.shape[1]), Xw.T @ y)
    return b


def predire(Z, coefs):
    out = np.zeros((len(Z['tenant']), NS))
    out[:, 0] = np.maximum(0.0, x_minutes(Z) @ np.array(coefs['minutes']))
    for s in range(1, NS):
        v = x_stat(Z, s, out[:, 0]) @ np.array(coefs[NOMS[s]])
        out[:, s] = v if NOMS[s] == 'evaluation' else np.maximum(0.0, v)
    return out


def apprendre(Z, ou):
    y = Z['y']
    co = {'minutes': lad(x_minutes(Z)[ou], y[ou, 0])}
    m2 = np.maximum(0.0, x_minutes(Z) @ co['minutes'])
    for s in range(1, NS):
        co[NOMS[s]] = lad(x_stat(Z, s, m2)[ou], y[ou, s])
    return {k: [round(float(v), 6) for v in c] for k, c in co.items()}


def gain(ref, nouv, y, grappe):
    er, en = np.abs(ref - y), np.abs(nouv - y)
    g, e, z = EN.gain_grappes(er - en, grappe)
    mr = float(er.mean()) if len(er) else 0.0
    return {'n': int(len(y)), 'eam_tenant': round(mr, 3), 'eam_v2': round(float(en.mean()), 3) if len(en) else None,
            'gain_pct': round(100 * g / mr, 2) if mr else 0.0, 'z': round(z, 1),
            'reel_au_dessous_v2_pct': round(100 * float((y < nouv).mean()), 1) if len(y) else None}


def couverture(Fq, c, y, negatif):
    """EN.couverture, sauf l'évaluation (peut être négative) : même calcul, sans plancher à 0."""
    return EN.couverture(Fq, c, y)


def etude(brut=BRUT, journal=print):
    t0 = time.time()
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    M = EJ.charger_joueurs(brut)
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    T = titulaires(brut)
    TEN = tenants(M, regle_j)
    F = passe(M, R, T)
    journal(f'{len(M)} matchs, {len(TEN)} cas, caractéristiques en {time.time() - t0:.0f} s')
    B783 = branches_783()
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Usage :')[0].rstrip(),
           'decoupage': {'apprendre': list(APPRENDRE), 'juger': list(JUGER), 'exclue': EXCLUE, 'en_cours_jamais_jugee': EN_COURS},
           'branches_783_exclues': sorted(f'{c}:{s}' for c, s in B783),
           'caracteristiques': {'minutes': list(NOMS_MIN), 'stat': list(NOMS_STAT)}, 'competitions': {}}
    for comp in ('E', 'U'):
        cles = [k for k in TEN if M[k[0]]['comp'] == comp]
        cles.sort()
        Z = matrice(cles, TEN, F)
        sa = np.array([M[i]['saison'] for i, _ in cles])
        grp = np.array([i for i, _ in cles])
        app = (sa >= APPRENDRE[0]) & (sa <= APPRENDRE[1]) & Z['ok']
        jg = (sa >= JUGER[0]) & (sa <= JUGER[1]) & Z['ok']
        enc = (sa == EN_COURS) & Z['ok']
        co = apprendre(Z, app)
        v2 = predire(Z, co)
        y, ten = Z['y'], Z['tenant']
        out = {'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum()), 'en_cours': int(enc.sum())},
               'coefficients': co, 'stats': {}}
        for s, nom in enumerate(NOMS):
            neg = nom == 'evaluation'
            b = {'juge': gain(ten[jg, s], v2[jg, s], y[jg, s], grp[jg])}
            if enc.any():
                b['info_2026_27_jamais_jugee'] = gain(ten[enc, s], v2[enc, s], y[enc, s], grp[enc])
            Fq = EN.apprendre_fourchettes(v2[app, s], y[app, s])
            b['fourchettes'] = Fq
            b['fourchettes_jugees'] = couverture(Fq, v2[jg, s], y[jg, s], neg)
            if neg:
                b['table'], b['table_jugee'] = None, {'calibree': False, 'note': 'évaluation : pas de table « au moins N »'}
            else:
                Tb = EN.apprendre_table(v2[app, s], y[app, s])
                b['table'] = Tb
                b['table_jugee'] = EN.juger_table(Tb, v2[jg, s], y[jg, s], nom in ('minutes', 'points'))
            jj = b['juge']
            exclue = (comp, nom) in B783
            b['exclue_783'] = exclue
            b['retenu'] = bool(not exclue and jj['n'] >= MIN_CAS and jj['gain_pct'] >= GAIN_MIN_PCT and jj['z'] > SEUIL_Z
                               and b['fourchettes_jugees']['bonne_80'] and (neg or b['table_jugee']['calibree']))
            if neg and b['retenu']:
                b['note'] = "évaluation : retenue pour le centre et la fourchette ; jamais de table « au moins N » (comme avant)"
            out['stats'][nom] = b
            journal(f"{comp} {nom:18s} EAM {jj['eam_tenant']} → {jj['eam_v2']} ({jj['gain_pct']:+.2f} %, z {jj['z']}) · couv. "
                    f"{b['fourchettes_jugees']['couverture_80']} · table {b['table_jugee'].get('calibree')} "
                    f"({b['table_jugee'].get('pire_ecart_tranche_pts')}) · {'783' if exclue else ('RETENU' if b['retenu'] else '—')}")
        res['competitions'][comp] = out
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    res = etude(argv[0] if argv else BRUT)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{SORTIE} : {os.path.getsize(SORTIE) // 1024} Ko, {res["temps_s"]} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
