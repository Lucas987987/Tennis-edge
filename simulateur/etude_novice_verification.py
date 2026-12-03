#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_novice_verification.py — LE NOVICE SUR LA SURFACE EST-IL SURESTIMÉ, MÊME AVEC CE QUI EST DÉJÀ EN PLACE ?
(03/12/2026, paquet 654, Lucas : « fais le » — vérification de l'étude 652.)

D'OÙ VIENT LA QUESTION. L'étude 652 (Elo seul, part de la surface en place) a trouvé en Challenger, sur les deux
périodes, qu'un joueur à moins de 5 matchs sur la surface est surestimé de 10 à 14 points, qu'il soit favori
(annoncé 60 %, réel 45–47 %) ou outsider (favori annoncé 69–70 %, réel 79 %). Retenu par la règle : « outsider novice »,
a = 1,4 (bord de la grille). Trois doutes avant toute mise en place :
  1. la FORME : « plus sûr de lui » est juste quand l'outsider est novice, faux quand c'est le favori ; un MALUS CONTRE
     LE NOVICE couvre les deux cas d'un seul paramètre ;
  2. ce qui est EN PLACE : le signal « changement de surface » (1er ou 2e match sur une surface depuis un changement,
     β Challenger −0,171) touche une partie des mêmes matchs ;
  3. SURFACE OU CIRCUIT : en Challenger, un novice sur la surface est souvent un joueur nouveau tout court.

REJEU. Celui des études 622 et 652, à l'identique (archive depuis 2012 + résultats ITF hommes, Elo de production, notes
lues AVANT la mise à jour de chaque match, sans abandon ni équipes, part de la surface EN PLACE), avec en plus, lus
avant le match : les matchs du joueur toutes surfaces (Elo) et le marqueur « changement de surface » (même définition
que etude_changement_surface.Suivi, sur tous les matchs rejoués).

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Base : z = logit(% Elo, part de la surface en place) + β_circuit · (nouveau_vainqueur − nouveau_perdant), β du signal
  « changement de surface » en place (ATP −0,172 ; WTA −0,114 ; Challenger −0,171).
  Novice = moins de 5 matchs sur la surface (surface connue). Deux groupes, jugés SÉPARÉMENT :
    rode    : novice sur la surface mais au moins 30 matchs toutes surfaces (vrai effet « surface ») ;
    nouveau : novice sur la surface et moins de 30 matchs au total (proche de ce que visent les signaux de
              documentation déjà en place en Challenger).
  CANDIDAT (par circuit et par groupe) : z' = z − δ · (x_vainqueur − x_perdant), x = 1 si le joueur est novice du groupe ;
  δ dans {0 ; 0,05 ; … ; 1,5} (δ > 0 : malus contre le novice), appris sur 2018–2022 (meilleure log loss des matchs
  concernés, x_v ≠ x_p), jugé UNE SEULE FOIS sur 2023 → mai 2026.
  RETENU seulement si, à la fois : au moins 1 000 matchs concernés jugés ; gain de log loss ≥ 0,001 par match concerné ;
  gain de plus de 2 erreurs types ; même sens dans l'autre sens (δ réappris sur 2023 → 2026 de même signe, appliqué à
  2018–2022, y gagne aussi).
  Publié aussi : favori annoncé / réel par cas (favori novice, outsider novice) avant et après correction, et le gain
  sur TOUS les matchs du circuit.
  Rien n'entre dans l'algo par ce paquet. Un groupe retenu est proposé à Lucas comme MODÈLE FANTÔME « novice sur la
  surface » sur ce circuit : suivi en direct avec tous les signaux en place (simulation, documentation, âge, absence…)
  et adopté seulement par la règle cumulée des fantômes (≥ 300 matchs concernés, gain − 2 erreurs types > 0).
Aucune cote, aucun nom : seuls des comptes, des taux et des log loss.

Usage : python simulateur/etude_novice_verification.py /tmp/sackmann .
Sortie : simulateur/rapport_novice_verification.json
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 654
NOVICE, RODE = 5, 30
BETA_CHANGEMENT = {'ATP': -0.172, 'WTA': -0.114, 'CH': -0.171}       # fantomes_circuits.py, en place sur les trois
GROUPES = ('rode', 'nouveau')
GRILLE_D = tuple(round(0.05 * i, 2) for i in range(31))
MIN_JUGES, MARGE, ERREURS_TYPES = 1000, 0.001, 2.0
PERIODES = (('2018_2022', dt.date(2018, 1, 1), dt.date(2023, 1, 1)), ('2023_2026', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
SORTIE = os.path.join(ICI, 'rapport_novice_verification.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def llz(z):
    """Log loss du vainqueur pour un logit z (vainqueur = joueur A)."""
    return -math.log(min(max(_sg(z), 1e-12), 1 - 1e-12))


def groupe_de(ns, nt):
    """'rode' / 'nouveau' si le joueur est novice sur la surface, sinon None."""
    if ns >= NOVICE:
        return None
    return 'rode' if nt >= RODE else 'nouveau'


def x_de(r, g):
    """x_vainqueur − x_perdant pour le groupe g. r : dict de ligne (z, ns_v, nt_v, ns_p, nt_p)."""
    return int(groupe_de(r['ns_v'], r['nt_v']) == g) - int(groupe_de(r['ns_p'], r['nt_p']) == g)


def apprendre(R):
    """δ de la grille qui minimise la log loss des matchs concernés ; R : [(z, x)]."""
    C = [(z, xx) for z, xx in R if xx]
    if not C:
        return 0.0
    return min(GRILLE_D, key=lambda d: (round(sum(llz(z - d * xx) for z, xx in C), 9), d))


def gain(R, d):
    """Gain par match (log loss sans − avec) sur les matchs concernés de R, et son erreur type."""
    v = [llz(z) - llz(z - d * xx) for z, xx in R if xx]
    n = len(v)
    if not n:
        return {'matchs': 0}
    g = sum(v) / n
    et = math.sqrt(sum((a - g) ** 2 for a in v) / max(n - 1, 1)) / math.sqrt(n)
    return {'matchs': n, 'gain': round(g, 5), 'erreur_type': round(et, 5)}


def gain_tous(R, d):
    n = len(R)
    return round(sum(llz(z) - llz(z - d * xx) for z, xx in R) / n, 6) if n else None


def calibration(R, d):
    """Favori annoncé / réel selon que le novice du groupe est le favori ou l'outsider, avant et après la correction."""
    out = {}
    for cas in ('favori_novice', 'outsider_novice'):
        F = []
        for z, xx in R:
            if not xx:
                continue
            fav_v = z >= 0                       # le vainqueur était le favori (avant correction)
            nov_v = xx > 0                       # le vainqueur est le novice
            if (fav_v == nov_v) != (cas == 'favori_novice'):
                continue
            p0, p1 = _sg(z), _sg(z - d * xx)
            F.append((p0 if fav_v else 1 - p0, p1 if fav_v else 1 - p1, 1.0 if fav_v else 0.0))
        n = len(F)
        if n:
            out[cas] = {'matchs': n, 'favori_annonce_pct': round(100 * sum(a for a, _, _ in F) / n, 1),
                        'favori_corrige_pct': round(100 * sum(b for _, b, _ in F) / n, 1),
                        'favori_reel_pct': round(100 * sum(g for _, _, g in F) / n, 1)}
        else:
            out[cas] = {'matchs': 0}
    return out


def juger(A, J):
    """A, J : [(z, x)] sur 2018–2022 et 2023 → 2026 (tous les matchs du circuit), pour un groupe."""
    d = apprendre(A)
    gj = gain(J, d)
    dinv = apprendre(J)
    ginv = gain(A, dinv)
    out = {'delta': d, 'lecture': 'malus contre le novice' if d > 0 else 'aucun malus',
           'concernes_appris': sum(1 for _, x in A if x), 'jugement': gj, 'gain_tous_les_matchs_juges': gain_tous(J, d),
           'sens_inverse': {'delta': dinv, 'gain_sur_2018_2022': ginv},
           'calibration_2023_2026': calibration(J, d)}
    raisons = []
    if d == 0:
        raisons.append('aucun malus choisi sur 2018–2022 (δ = 0)')
    if gj.get('matchs', 0) < MIN_JUGES:
        raisons.append(f"moins de {MIN_JUGES} matchs concernés jugés ({gj.get('matchs', 0)})")
    else:
        if gj['gain'] < MARGE:
            raisons.append('gain jugé sous 0,001')
        if not gj['erreur_type'] or gj['gain'] <= ERREURS_TYPES * gj['erreur_type']:
            raisons.append('gain jugé à 2 erreurs types ou moins')
        if dinv <= 0 or ginv.get('gain', -1) <= 0 or d <= 0:
            raisons.append("pas de gain dans l'autre sens")
    if d == max(GRILLE_D):
        out['bord_de_grille'] = True
    out['retenu'] = not raisons
    out['raisons'] = raisons
    return out


def analyser(rows):
    """rows : dicts {c, d, z, ns_v, nt_v, ns_p, nt_p} (z = base avec changement de surface)."""
    out = {}
    for circ in BETA_CHANGEMENT:
        R = [r for r in rows if r['c'] == circ]
        out[circ] = {}
        for g in GROUPES:
            per = {nom: [(r['z'], x_de(r, g)) for r in R if a <= r['d'] < b] for nom, a, b in PERIODES}
            out[circ][g] = juger(per['2018_2022'], per['2023_2026'])
    return out


def rejeu(archive, racine):
    """Le rejeu 622 (etude_poids_surface_experience.rejeu) avec, en plus, matchs toutes surfaces et changement de
    surface lus avant chaque match ; renvoie (lignes, ITF hommes lus, part en place)."""
    import backtest_pronostic as BP
    import elo as E
    import etude_changement_surface as CS
    import etude_depart_itf as ED
    import etude_poids_surface_experience as EP
    M, n_itf = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    su = CS.Suivi()
    debut, fin = PERIODES[0][1], PERIODES[1][2]
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m.get('surface'), m['date']
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if c in BETA_CHANGEMENT and debut <= d < fin and not m.get('abandon') and m.get('niveau') != 'D':
            ln = EP.ligne_depuis_elo(el, c, d, g, p, s)
            if ln[9]:                                                       # surface connue
                z = _lg(EP.p_ligne(ln, el.poids_surface, 0))
                z += BETA_CHANGEMENT[c] * (su.nouveau(g, d, s) - su.nouveau(p, d, s))
                rows.append({'c': c, 'd': d, 'z': z, 'ns_v': ln[4], 'ns_p': ln[7],
                             'nt_v': el.matchs(g), 'nt_p': el.matchs(p)})
        su.jouer(g, d, s)
        su.jouer(p, d, s)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows, n_itf, el.poids_surface


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    import etude_poids_surface_experience as EP
    rows, n_itf, w_prod = rejeu(archive, racine)
    if not rows:
        print('::error::rejeu vide')
        return 1
    R = analyser(rows)
    retenus = []
    for circ, B in R.items():
        print(f'== {EP.NOM_CIRCUIT[circ]}')
        for g, v in B.items():
            j = v['jugement']
            print(f"  {g:8s} δ = {v['delta']} ({v['lecture']}{', bord de grille' if v.get('bord_de_grille') else ''}) · "
                  f"concernés appris {v['concernes_appris']} · jugés {j.get('matchs', 0)} · gain {j.get('gain')} ± "
                  f"{j.get('erreur_type')} · sur tous les matchs {v['gain_tous_les_matchs_juges']} · "
                  f"sens inverse δ = {v['sens_inverse']['delta']} gain {v['sens_inverse']['gain_sur_2018_2022'].get('gain')}")
            for cas, c in v['calibration_2023_2026'].items():
                if c.get('matchs'):
                    print(f"      {cas:16s} n={c['matchs']:5d}  favori annoncé {c['favori_annonce_pct']:.1f} % · corrigé "
                          f"{c['favori_corrige_pct']:.1f} % · réel {c['favori_reel_pct']:.1f} %")
            print(f"      retenu : {v['retenu']} {v['raisons']}")
            if v['retenu']:
                retenus.append(f'{EP.NOM_CIRCUIT[circ]} {g} (δ = {v["delta"]})')
    verdict = (('proposé à Lucas comme modèle fantôme : ' + ', '.join(retenus)) if retenus
               else 'rien de retenu : aucune correction, l’algo ne change pas')
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien n'entre dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'part_surface_en_place': w_prod, 'matchs_rejoues': len(rows), 'itf_hommes_dans_le_rejeu': n_itf,
           'resultats': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
