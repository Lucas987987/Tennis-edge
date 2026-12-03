#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_profil_circuit.py — LE CIRCUIT HABITUEL D'UN JOUEUR ET SON EXPÉRIENCE PAR CIRCUIT DISENT-ILS QUELQUE CHOSE
QUE L'ELO NE DIT PAS ? (03/12/2026, paquet 662, Lucas : « catégoriser les joueurs selon qu'ils sont plus ATP ou
Challenger, calculer le poids de chaque circuit pour construire son expérience et son niveau ; on aurait un indicateur
indépendant, même si l'Elo fait en partie ce travail ».)

CE QUE L'ELO FAIT DÉJÀ. Une seule note par joueur pour l'ATP, le Challenger et l'ITF hommes (WTA et ITF femmes de même) :
battre des joueurs du Challenger rapporte selon LEUR note, donc le niveau d'un circuit est déjà « converti ». Ce qu'il
ne voit pas : (1) le circuit où le joueur joue D'HABITUDE (un habitué du Challenger qui monte jouer un ATP, un joueur
du circuit principal qui redescend) ; (2) la qualité de l'expérience accumulée (100 matchs d'ITF ne valent peut-être
pas 100 matchs d'ATP pour la régularité).

NIVEAU D'UN MATCH. Hommes : ATP 2, Challenger (et qualifications) 1, ITF 0. Femmes : WTA 2, WTA 125 1, ITF 0.

DEUX INDICATEURS, lus AVANT chaque match, sur tous les matchs rejoués (ITF compris) :
  H — écart au niveau HABITUEL : u = (niveau moyen de ses matchs des 365 derniers jours) − (niveau du match) ;
      u < 0 : il joue au-dessus de son circuit habituel ; u > 0 : il redescend. Connu si au moins 5 matchs sur 365 jours.
  X — expérience PONDÉRÉE PAR CIRCUIT : E = n(circuit principal) + w_CH · n(niveau 1) + w_ITF · n(ITF), tous ses matchs
      depuis 2012 ; signal ln(1 + E).

REJEU. Celui des études 622, 652 et 654, à l'identique (archive depuis 2012 + résultats ITF hommes, Elo de production,
notes lues AVANT la mise à jour de chaque match, sans abandon ni équipes, part de la surface en place, signal
« changement de surface » en place).

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Base : z = logit(% Elo, part de la surface en place) + β_circuit · (changement de surface), comme l'étude 654.
  Circuits jugés séparément : ATP, WTA, Challenger.
  CANDIDAT H : z' = z + β · (u_vainqueur − u_perdant), matchs où les deux u sont connus ; β dans {−1 ; −0,95 ; … ; 1}.
  CANDIDAT X : z' = z + β · (ln(1 + E_v) − ln(1 + E_p)) ; w_CH dans {0 ; 0,25 ; 0,5 ; 0,75 ; 1},
               w_ITF dans {0 ; 0,1 ; 0,25 ; 0,5 ; 1}, β dans {−0,5 ; −0,475 ; … ; 0,5}.
  Appris sur 2018–2022 (meilleure log loss), jugé UNE SEULE FOIS sur 2023 → mai 2026.
  Matchs concernés : H, écart |u_v − u_p| ≥ 0,1 ; X, tous les matchs du circuit.
  RETENU seulement si, à la fois : au moins 1 000 matchs concernés jugés ; gain de log loss ≥ 0,001 par match concerné ;
  gain de plus de 2 erreurs types ; même sens dans l'autre sens (réappris sur 2023 → 2026, β de même signe, appliqué à
  2018–2022, y gagne aussi) ; β ≠ 0.
  Publié aussi (descriptif) : favori annoncé / réel selon que le favori joue plus haut ou plus bas que son habitude que
  l'outsider (5 tranches de u_favori − u_outsider), et le poids appris de chaque circuit pour l'expérience.
  Rien n'entre dans l'algo par ce paquet. Un candidat retenu est proposé à Lucas comme MODÈLE FANTÔME sur ce circuit :
  suivi en direct avec tous les signaux en place (simulation, documentation, âge, absence…) et adopté seulement par
  la règle cumulée des fantômes (≥ 300 matchs concernés, gain − 2 erreurs types > 0).
Aucune cote, aucun nom : seuls des comptes, des taux et des log loss.

Usage : python simulateur/etude_profil_circuit.py /tmp/sackmann .
Sortie : simulateur/rapport_profil_circuit.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 662
BETA_CHANGEMENT = {'ATP': -0.172, 'WTA': -0.114, 'CH': -0.171}       # en place (fantomes_circuits.py)
JUGES = ('ATP', 'WTA', 'CH')
FENETRE_J, MIN_HABITUDE, SEUIL_H = 365, 5, 0.1
GRILLE_H = tuple(round(-1 + 0.05 * i, 3) for i in range(41))
GRILLE_X = tuple(round(-0.5 + 0.025 * i, 3) for i in range(41))
W_CH = (0.0, 0.25, 0.5, 0.75, 1.0)
W_ITF = (0.0, 0.1, 0.25, 0.5, 1.0)
MIN_JUGES, MARGE, ERREURS_TYPES = 1000, 0.001, 2.0
PERIODES = (('2018_2022', dt.date(2018, 1, 1), dt.date(2023, 1, 1)), ('2023_2026', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
TRANCHES = ((-9, -0.5), (-0.5, -0.1), (-0.1, 0.1), (0.1, 0.5), (0.5, 9))
SORTIE = os.path.join(ICI, 'rapport_profil_circuit.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def niveau(m):
    """2 circuit principal, 1 Challenger / WTA 125 (et qualifications classées Challenger), 0 ITF ; None : équipes."""
    c, nv = m.get('circuit'), str(m.get('niveau') or '')
    if nv == 'D':
        return None
    if c in ('ATP', 'WTA'):
        return 2
    if c == 'CH':
        return 1
    if c == 'ITF':
        return 1 if nv == 'C' else 0          # WTA 125 (archive femmes) ; le reste de l'ITF femmes : 0
    if c == 'ITFH':
        return 0
    return None


class Profil:
    """Pour chaque joueur : ses matchs des 365 derniers jours (niveau) et ses matchs par niveau depuis le début."""
    def __init__(self):
        self.recent = collections.defaultdict(collections.deque)      # joueur → deque[(jour, niveau)]
        self.somme = collections.defaultdict(int)                      # joueur → somme des niveaux récents
        self.cumul = collections.defaultdict(lambda: [0, 0, 0])       # joueur → [n ITF, n niveau 1, n principal]

    def _purger(self, j, jour):
        q = self.recent[j]
        while q and (jour - q[0][0]).days > FENETRE_J:
            self.somme[j] -= q.popleft()[1]

    def habitude(self, j, jour):
        """Niveau moyen de ses matchs des 365 derniers jours (None si moins de 5)."""
        self._purger(j, jour)
        q = self.recent[j]
        return self.somme[j] / len(q) if len(q) >= MIN_HABITUDE else None

    def experience(self, j):
        return tuple(self.cumul[j])

    def jouer(self, j, jour, nv):
        self.recent[j].append((jour, nv))
        self.somme[j] += nv
        self.cumul[j][nv] += 1


def ll(z):
    return -math.log(min(max(_sg(z), 1e-12), 1 - 1e-12))


def _np():
    import numpy as np
    return np


def ll_vec(z):
    np = _np()
    return np.logaddexp(0, -z)                # −ln σ(z)


def meilleur_beta(z, x, grille):
    np = _np()
    if not len(z):
        return 0.0
    tot = [(round(float(ll_vec(z + b * x).sum()), 7), abs(b), b) for b in grille]
    return min(tot)[2]


def gain(z, x, b, masque=None):
    """Gain par match (log loss sans − avec) et erreur type, sur les matchs du masque."""
    np = _np()
    if masque is not None:
        z, x = z[masque], x[masque]
    n = len(z)
    if not n:
        return {'matchs': 0}
    v = ll_vec(z) - ll_vec(z + b * x)
    g = float(v.mean())
    et = float(v.std(ddof=1) / math.sqrt(n)) if n > 1 else 0.0
    return {'matchs': int(n), 'gain': round(g, 5), 'erreur_type': round(et, 5)}


def decider(b, gj, binv, ginv):
    raisons = []
    if b == 0:
        raisons.append('aucun effet choisi sur 2018–2022 (β = 0)')
    if gj.get('matchs', 0) < MIN_JUGES:
        raisons.append(f"moins de {MIN_JUGES} matchs concernés jugés ({gj.get('matchs', 0)})")
    else:
        if gj['gain'] < MARGE:
            raisons.append('gain jugé sous 0,001')
        if not gj['erreur_type'] or gj['gain'] <= ERREURS_TYPES * gj['erreur_type']:
            raisons.append('gain jugé à 2 erreurs types ou moins')
    if b == 0 or binv == 0 or (b > 0) != (binv > 0) or ginv.get('gain', -1) <= 0:
        raisons.append("pas de gain dans l'autre sens")
    return raisons


def periode(rows, nom):
    _, a, b = next(p for p in PERIODES if p[0] == nom)
    return [r for r in rows if a <= r['d'] < b]


def juger_h(A, J):
    np = _np()

    def vec(R):
        R = [r for r in R if r['uv'] is not None and r['up'] is not None]
        z = np.array([r['z'] for r in R], dtype=float)
        x = np.array([r['uv'] - r['up'] for r in R], dtype=float)
        return z, x, np.abs(x) >= SEUIL_H
    za, xa, ma = vec(A)
    zj, xj, mj = vec(J)
    b = meilleur_beta(za, xa, GRILLE_H)
    gj = gain(zj, xj, b, mj)
    binv = meilleur_beta(zj, xj, GRILLE_H)
    ginv = gain(za, xa, binv, ma)
    raisons = decider(b, gj, binv, ginv)
    lecture = ('un joueur qui joue AU-DESSUS de son circuit habituel est surestimé par l’Elo' if b > 0 else
               'un joueur qui joue au-dessus de son circuit habituel est SOUS-estimé par l’Elo' if b < 0 else 'aucun effet')
    return {'beta': b, 'lecture': lecture, 'matchs_connus_appris': int(len(za)), 'concernes_appris': int(ma.sum()),
            'jugement': gj, 'gain_tous_les_matchs_juges': gain(zj, xj, b).get('gain'),
            'sens_inverse': {'beta': binv, 'gain_sur_2018_2022': ginv},
            'bord_de_grille': abs(b) == max(GRILLE_H), 'retenu': not raisons, 'raisons': raisons,
            'constat_2023_2026': constat(J, b)}


def constat(J, b):
    """Favori annoncé / réel par tranche de u_favori − u_outsider (u < 0 : joue au-dessus de son habitude)."""
    out = []
    R = [r for r in J if r['uv'] is not None and r['up'] is not None]
    for lo, hi in TRANCHES:
        F = []
        for r in R:
            fav_v = r['z'] >= 0
            d = (r['uv'] - r['up']) if fav_v else (r['up'] - r['uv'])
            if not (lo <= d < hi):
                continue
            p0 = _sg(r['z'])
            p1 = _sg(r['z'] + b * (r['uv'] - r['up']))
            F.append((p0 if fav_v else 1 - p0, p1 if fav_v else 1 - p1, 1.0 if fav_v else 0.0))
        n = len(F)
        lib = f"u_favori − u_outsider dans [{lo if lo > -9 else '−∞'} ; {hi if hi < 9 else '+∞'}["
        out.append({'tranche': lib, 'matchs': n} if not n else
                   {'tranche': lib, 'matchs': n, 'favori_annonce_pct': round(100 * sum(a for a, _, _ in F) / n, 1),
                    'favori_corrige_pct': round(100 * sum(c for _, c, _ in F) / n, 1),
                    'favori_reel_pct': round(100 * sum(g for _, _, g in F) / n, 1)})
    return out


def _x_exp(R, wch, witf):
    np = _np()

    def lnE(e):
        return math.log(1 + e[2] + wch * e[1] + witf * e[0])
    return np.array([lnE(r['ev']) - lnE(r['ep']) for r in R], dtype=float)


def appris_x(R):
    np = _np()
    z = np.array([r['z'] for r in R], dtype=float)
    best = None
    for wch in W_CH:
        for witf in W_ITF:
            x = _x_exp(R, wch, witf)
            b = meilleur_beta(z, x, GRILLE_X)
            s = round(float(ll_vec(z + b * x).sum()), 7)
            cle = (s, abs(b), -wch, -witf)
            if best is None or cle < best[0]:
                best = (cle, wch, witf, b)
    return best[1], best[2], best[3]


def juger_x(A, J):
    np = _np()
    wch, witf, b = appris_x(A)
    zj = np.array([r['z'] for r in J], dtype=float)
    gj = gain(zj, _x_exp(J, wch, witf), b)
    wch_i, witf_i, binv = appris_x(J)
    za = np.array([r['z'] for r in A], dtype=float)
    ginv = gain(za, _x_exp(A, wch_i, witf_i), binv)
    raisons = decider(b, gj, binv, ginv)
    return {'w_challenger': wch, 'w_itf': witf, 'beta': b,
            'lecture': ('plus d’expérience pondérée = plus fort que l’Elo ne le dit' if b > 0 else
                        'plus d’expérience pondérée = moins fort que l’Elo ne le dit' if b < 0 else 'aucun effet'),
            'jugement': gj, 'sens_inverse': {'w_challenger': wch_i, 'w_itf': witf_i, 'beta': binv, 'gain_sur_2018_2022': ginv},
            'bord_de_grille': abs(b) == max(GRILLE_X), 'retenu': not raisons, 'raisons': raisons}


def profils_types(rows):
    """Descriptif : part des matchs jugés selon le profil habituel des deux joueurs (2023 → 2026)."""
    out = {}
    for c in JUGES:
        R = [r for r in periode(rows, '2023_2026') if r['c'] == c and r['uv'] is not None and r['up'] is not None]
        if not R:
            continue
        nv_match = 2 if c in ('ATP', 'WTA') else 1
        hab = collections.Counter()
        for r in R:
            for u in (r['uv'], r['up']):
                h = u + nv_match
                hab['principal (≥ 1,5)' if h >= 1.5 else 'intermédiaire (0,5 à 1,5)' if h >= 0.5 else 'ITF (< 0,5)'] += 1
        tot = sum(hab.values())
        out[c] = {k: round(100 * v / tot, 1) for k, v in sorted(hab.items())}
    return out


def rejeu(archive, racine):
    import backtest_pronostic as BP
    import elo as E
    import etude_changement_surface as CS
    import etude_depart_itf as ED
    import etude_poids_surface_experience as EP
    M, n_itf = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    su = CS.Suivi()
    pr = Profil()
    debut, fin = PERIODES[0][1], PERIODES[1][2]
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m.get('surface'), m['date']
        nv = niveau(m)
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if c in BETA_CHANGEMENT and nv is not None and debut <= d < fin and not m.get('abandon'):
            ln = EP.ligne_depuis_elo(el, c, d, g, p, s)
            if ln[9]:
                z = _lg(EP.p_ligne(ln, el.poids_surface, 0))
                z += BETA_CHANGEMENT[c] * (su.nouveau(g, d, s) - su.nouveau(p, d, s))
                hv, hp = pr.habitude(g, d), pr.habitude(p, d)
                rows.append({'c': c, 'd': d, 'z': z,
                             'uv': None if hv is None else hv - nv, 'up': None if hp is None else hp - nv,
                             'ev': pr.experience(g), 'ep': pr.experience(p)})
        su.jouer(g, d, s)
        su.jouer(p, d, s)
        if nv is not None:
            pr.jouer(g, d, nv)
            pr.jouer(p, d, nv)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows, n_itf, el.poids_surface


def analyser(rows):
    out = {}
    for c in JUGES:
        R = [r for r in rows if r['c'] == c]
        A, J = periode(R, '2018_2022'), periode(R, '2023_2026')
        out[c] = {'matchs_appris': len(A), 'matchs_juges': len(J), 'H_niveau_habituel': juger_h(A, J),
                  'X_experience_ponderee': juger_x(A, J)}
    return out


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    rows, n_itf, w_prod = rejeu(archive, racine)
    if not rows:
        print('::error::rejeu vide')
        return 1
    R = analyser(rows)
    types = profils_types(rows)
    retenus = []
    noms = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
    for c, B in R.items():
        print(f"== {noms[c]} (appris {B['matchs_appris']}, jugés {B['matchs_juges']})")
        h = B['H_niveau_habituel']
        j = h['jugement']
        print(f"  H niveau habituel : β = {h['beta']}{' (bord de grille)' if h['bord_de_grille'] else ''} — {h['lecture']}")
        print(f"      concernés jugés {j.get('matchs', 0)} · gain {j.get('gain')} ± {j.get('erreur_type')} · "
              f"sur tous les matchs {h['gain_tous_les_matchs_juges']} · sens inverse β = {h['sens_inverse']['beta']} "
              f"gain {h['sens_inverse']['gain_sur_2018_2022'].get('gain')}")
        for t in h['constat_2023_2026']:
            if t.get('matchs'):
                print(f"      {t['tranche']:34s} n={t['matchs']:6d}  favori annoncé {t['favori_annonce_pct']:.1f} % · "
                      f"corrigé {t['favori_corrige_pct']:.1f} % · réel {t['favori_reel_pct']:.1f} %")
        print(f"      retenu : {h['retenu']} {h['raisons']}")
        x = B['X_experience_ponderee']
        j = x['jugement']
        print(f"  X expérience pondérée : w_CH = {x['w_challenger']}, w_ITF = {x['w_itf']}, β = {x['beta']}"
              f"{' (bord de grille)' if x['bord_de_grille'] else ''} — {x['lecture']}")
        print(f"      jugés {j.get('matchs', 0)} · gain {j.get('gain')} ± {j.get('erreur_type')} · sens inverse "
              f"w_CH = {x['sens_inverse']['w_challenger']}, w_ITF = {x['sens_inverse']['w_itf']}, β = {x['sens_inverse']['beta']} "
              f"gain {x['sens_inverse']['gain_sur_2018_2022'].get('gain')}")
        print(f"      retenu : {x['retenu']} {x['raisons']}")
        if c in types:
            print(f"  Profils habituels des joueurs des matchs jugés : {types[c]}")
        for k, v in (('H niveau habituel', h), ('X expérience pondérée', x)):
            if v['retenu']:
                retenus.append(f"{noms[c]} {k} (β = {v['beta']})")
    verdict = (('proposé à Lucas comme modèle fantôme : ' + ', '.join(retenus)) if retenus
               else 'rien de retenu : l’Elo fait déjà ce travail, l’algo ne change pas')
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien n'entre dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'part_surface_en_place': w_prod, 'matchs_rejoues': len(rows), 'itf_hommes_dans_le_rejeu': n_itf,
           'profils_habituels_pct': types, 'resultats': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
