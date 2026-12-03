#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_surface_novice.py — QUAND UN JOUEUR N'A PRESQUE JAMAIS JOUÉ SUR LA SURFACE, LES % TIENNENT-ILS ?
(03/12/2026, paquet 652, Lucas : « l'étude ciblée sur les joueuses presque jamais vues sur une surface ».)

D'OÙ VIENT LA QUESTION. L'étude 622 a publié, sans décider, la calibration selon l'expérience sur la surface du moins
rodé des deux joueurs (2023 → mai 2026, Elo seul, part de la surface en place). Pour « 0 à 4 matchs sur la surface » :
  WTA 72 matchs : favorite annoncée 71,5 %, réelle 59,7 % (trop sûr de lui) ;
  ATP 126 matchs : 70,5 % → 75,4 % ; Challenger 3 561 matchs : 67,9 % → 71,8 % (trop prudent).
Deux sens opposés, et la WTA sur 72 matchs seulement : il faut savoir QUI est le novice. Un favori qui découvre la
surface et un outsider qui la découvre ne devraient pas se tromper dans le même sens.

REJEU. Celui de l'étude 622, à l'identique (etude_poids_surface_experience.rejeu : archive depuis 2012 + résultats ITF
hommes, Elo de production, notes lues AVANT la mise à jour de chaque match, sans abandon ni équipes). Le % étudié est
celui de l'Elo avec la part de la surface EN PLACE.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Cas (surface connue, « novice » = 0 à 4 matchs sur la surface avant le match) :
    favori_novice   : le favori de l'Elo est novice, l'outsider ne l'est pas ;
    outsider_novice : l'outsider est novice, le favori ne l'est pas ;
    deux_novices    : les deux le sont.
  Publié pour chaque circuit (ATP, WTA, Challenger), chaque cas et chaque période (2018–2022, 2023 → mai 2026) : matchs,
  favori annoncé, favori réel, écart (réel − annoncé) avec son intervalle à 95 %, log loss.
  CANDIDAT (une correction par circuit et par cas) : p' = σ(a · logit p), a dans {0,6 ; 0,7 ; … ; 1,4} (a < 1 : moins
  sûr ; a > 1 : plus sûr), choisi sur 2018–2022 (meilleure log loss), jugé UNE SEULE FOIS sur 2023 → mai 2026.
  RETENU seulement si, à la fois : au moins 1 000 matchs jugés dans le cas ; gain de log loss ≥ 0,001 par match ;
  gain de plus de 2 erreurs types ; même sens dans l'autre sens (a réappris sur 2023 → 2026, appliqué à 2018–2022,
  y gagne aussi). Sinon : rien ne change, le rapport dit pourquoi.
  Rien n'entre dans l'algo par ce paquet : un cas retenu est proposé à Lucas.
Limite écrite : l'Elo seul. Le % publié contient aussi la simulation et le signal « changement de surface » (paquet du
04/11), qui touche en partie les mêmes matchs ; un cas retenu serait vérifié avec lui avant toute mise en place.
Aucune cote, aucun nom : seuls des comptes, des taux et des log loss.

Usage : python simulateur/etude_surface_novice.py /tmp/sackmann .
Sortie : simulateur/rapport_surface_novice.json
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 652
NOVICE = 5                                     # moins de 5 matchs sur la surface
CAS = ('favori_novice', 'outsider_novice', 'deux_novices')
GRILLE_A = tuple(round(0.6 + 0.1 * i, 1) for i in range(9))
MIN_JUGES, MARGE, ERREURS_TYPES = 1000, 0.001, 2.0
PERIODES = (('2018_2022', dt.date(2018, 1, 1), dt.date(2023, 1, 1)), ('2023_2026', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
SORTIE = os.path.join(ICI, 'rapport_surface_novice.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def ll(p):
    return -math.log(min(max(p, 1e-12), 1 - 1e-12))


def cas_de(p_v, ns_v, ns_p):
    """p_v : % du vainqueur ; ns : matchs sur la surface du vainqueur, du perdant. Renvoie le cas ou None."""
    fav_v = p_v >= 0.5
    ns_fav, ns_out = (ns_v, ns_p) if fav_v else (ns_p, ns_v)
    nf, no = ns_fav < NOVICE, ns_out < NOVICE
    if nf and no:
        return 'deux_novices'
    if nf:
        return 'favori_novice'
    if no:
        return 'outsider_novice'
    return None


def corrige(p, a):
    return _sg(a * _lg(p))


def mesurer(P):
    """P = [% du vainqueur] → matchs, favori annoncé / réel, écart et son intervalle à 95 %, log loss."""
    F = [(max(p, 1 - p), 1.0 if p > 0.5 else 0.5 if p == 0.5 else 0.0) for p in P]
    n = len(F)
    if not n:
        return {'matchs': 0}
    ann = sum(q for q, _ in F) / n
    reel = sum(g for _, g in F) / n
    d = [g - q for q, g in F]
    md = sum(d) / n
    et = math.sqrt(sum((x - md) ** 2 for x in d) / max(n - 1, 1) / n) if n > 1 else 0.0
    return {'matchs': n, 'favori_annonce_pct': round(100 * ann, 1), 'favori_reel_pct': round(100 * reel, 1),
            'ecart_pts': round(100 * md, 1), 'intervalle_95_pts': [round(100 * (md - 1.96 * et), 1), round(100 * (md + 1.96 * et), 1)],
            'log_loss': round(sum(ll(p) for p in P) / n, 5)}


def meilleur_a(P):
    return min(GRILLE_A, key=lambda a: (round(sum(ll(corrige(p, a)) for p in P), 9), abs(a - 1)))


def gain(P, a):
    d = [ll(p) - ll(corrige(p, a)) for p in P]
    n = len(d)
    if not n:
        return {'matchs': 0}
    g = sum(d) / n
    et = math.sqrt(sum((x - g) ** 2 for x in d) / max(n - 1, 1)) / math.sqrt(n)
    return {'matchs': n, 'gain': round(g, 5), 'erreur_type': round(et, 5)}


def juger(A, J):
    """A, J : % du vainqueur sur 2018–2022 et 2023 → 2026, pour un circuit et un cas."""
    out = {'mesure': {'2018_2022': mesurer(A), '2023_2026': mesurer(J)}}
    if not A or not J:
        out.update({'retenu': False, 'raisons': ['pas assez de matchs']})
        return out
    a = meilleur_a(A)
    gj = gain(J, a)
    ainv = meilleur_a(J)
    ginv = gain(A, ainv)
    out['candidat'] = {'a': a, 'lecture': 'moins sûr de lui' if a < 1 else 'plus sûr de lui' if a > 1 else 'inchangé'}
    out['jugement'] = gj
    out['sens_inverse'] = {'a': ainv, 'gain_sur_2018_2022': ginv}
    raisons = []
    if a == 1.0:
        raisons.append('aucune correction choisie sur 2018–2022 (a = 1)')
    if gj['matchs'] < MIN_JUGES:
        raisons.append(f"moins de {MIN_JUGES} matchs jugés ({gj['matchs']})")
    else:
        if gj['gain'] < MARGE:
            raisons.append('gain jugé sous 0,001')
        if not gj['erreur_type'] or gj['gain'] <= ERREURS_TYPES * gj['erreur_type']:
            raisons.append('gain jugé à 2 erreurs types ou moins')
        if ginv.get('gain', -1) <= 0 or (ainv - 1) * (a - 1) <= 0:
            raisons.append("pas de gain dans l'autre sens")
    out['retenu'] = not raisons
    out['raisons'] = raisons
    return out


def analyser(rows, w_prod):
    """rows : lignes du rejeu 622 (circuit, date, g_v, s_v, ns_v, g_p, s_p, ns_p, f, surface connue)."""
    import etude_poids_surface_experience as EP
    groupes = {}
    for r in rows:
        if not r[9]:
            continue
        p = EP.p_ligne(r, w_prod, 0)
        c = cas_de(p, r[4], r[7])
        if c is None:
            continue
        per = next((nom for nom, a, b in PERIODES if a <= r[1] < b), None)
        if per:
            groupes.setdefault((r[0], c, per), []).append(p)
    out = {}
    for circ in EP.CIRCUITS:
        out[circ] = {c: juger(groupes.get((circ, c, '2018_2022'), []), groupes.get((circ, c, '2023_2026'), [])) for c in CAS}
    return out


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    import etude_poids_surface_experience as EP
    rows, n_itf, w_prod = EP.rejeu(archive, racine)
    if not rows:
        print('::error::rejeu vide')
        return 1
    R = analyser(rows, w_prod)
    retenus = []
    for circ, B in R.items():
        print(f'== {EP.NOM_CIRCUIT[circ]}')
        for c, v in B.items():
            for per in ('2018_2022', '2023_2026'):
                m = v['mesure'][per]
                if m.get('matchs'):
                    print(f"  {c:16s} {per}  n={m['matchs']:5d}  favori annoncé {m['favori_annonce_pct']:.1f} % · réel "
                          f"{m['favori_reel_pct']:.1f} %  écart {m['ecart_pts']:+.1f} pts {m['intervalle_95_pts']}")
            if v.get('candidat'):
                print(f"    candidat a = {v['candidat']['a']} ({v['candidat']['lecture']}) · jugé : {v['jugement']} · "
                      f"retenu : {v['retenu']} {v.get('raisons')}")
            if v.get('retenu'):
                retenus.append(f'{EP.NOM_CIRCUIT[circ]} {c}')
    verdict = ('proposé à Lucas : ' + ', '.join(retenus)) if retenus else 'rien de retenu : aucune correction, l’algo ne change pas'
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
