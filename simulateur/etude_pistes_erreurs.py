#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_pistes_erreurs.py — LES PISTES DE L'ÉTUDE DES GROSSES ERREURS, REFAITE CIRCUIT PAR CIRCUIT (03/12/2026, paquet 666).

D'OÙ VIENNENT LES PISTES. L'étude 663, refaite CIRCUIT PAR CIRCUIT (Lucas : « on doit toujours analyser les circuits
indépendamment »), confirme sur les deux périodes, chez les gros favoris (≥ 70 %), des caractéristiques déjà corrigées
(Grand Chelem, 5 sets, retour d'absence, Masters 1000 ATP) et quatre nouvelles :
  ATP        : le favori a perdu son match précédent (−2,9 puis −1,9 pts) ; l'outsider sort des qualifications du
               tournoi (−3,7 puis −2,7) ;
  Challenger : le favori a perdu son match précédent (−2,7 puis −2,3) ; c'est le 1er match du favori dans le tournoi
               (−2,6 puis −2,2) ; l'Elo de l'outsider a pris 50 points ou plus en 60 jours (−2,4 puis −2,1).
  WTA        : rien de nouveau.
Elles ont été trouvées chez les GROS favoris ; on teste ici des signaux SYMÉTRIQUES sur TOUS les matchs du circuit.

REJEU. Celui des études 663 et 664 (archive depuis 2012 + résultats ITF hommes, Elo de production, notes lues AVANT la
mise à jour de chaque match), tableau principal, sans abandon ni équipes. Base proche de la production : Elo (part de
la surface en place) + changement de surface + retour d'absence + pente Grand Chelem (ATP, WTA) + Masters 1000 ATP.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée. CHAQUE CIRCUIT SEUL :
  Signaux (x = valeur du vainqueur − valeur du perdant, chaque valeur 0 ou 1, connue avant le match) :
    perdu_precedent : le joueur a perdu son match précédent ;
    premier_match   : c'est son 1er match du tableau principal dans ce tournoi ;
    issu_qualifs    : il a joué les qualifications de ce tournoi (ou entrée Q / LL) ;
    elo_en_hausse   : son Elo a pris 50 points ou plus en 60 jours.
  Testés seulement là où ils sont des pistes : ATP {perdu_precedent, issu_qualifs} ; Challenger {perdu_precedent,
  premier_match, elo_en_hausse}. (Publiés aussi, sans décision, sur les autres circuits.)
  Candidat : z' = z + β · x, β dans {−0,5 ; −0,475 ; … ; 0,5}, appris sur 2018–2022 (meilleure log loss des matchs
  concernés, x ≠ 0), jugé UNE SEULE FOIS sur 2023 → mai 2026.
  RETENU seulement si : au moins 1 000 matchs concernés jugés ; gain ≥ 0,001 par match concerné ; plus de 2 erreurs
  types ; même sens dans l'autre sens (réappris sur 2023 → 2026, même signe, gain sur 2018–2022) ; β ≠ 0.
  Publié aussi : les signaux d'un même circuit appris ENSEMBLE (ils se recoupent : un joueur qui a perdu son match
  précédent joue souvent son 1er match du tournoi suivant) — gain du combiné sur tous les matchs jugés du circuit.
  Rien n'entre dans l'algo par ce paquet : un signal retenu est proposé à Lucas.
Aucune cote, aucun nom : seuls des comptes, des taux et des log loss.

Usage : python simulateur/etude_pistes_erreurs.py /tmp/sackmann .
Sortie : simulateur/rapport_pistes_erreurs.json
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 666
BETA_CHANGEMENT = {'ATP': -0.172, 'WTA': -0.114, 'CH': -0.171}
BETA_RETOUR_ABSENCE = {'ATP': (-0.5811, -0.8996), 'WTA': (-0.4034, -1.0571), 'CH': (-0.2545, -0.4953)}
PENTE_GC = {'ATP': 1.235, 'WTA': 1.235}
MASTERS_ATP = 0.15
SIGNAUX = ('perdu_precedent', 'premier_match', 'issu_qualifs', 'elo_en_hausse')
PISTES = {'ATP': ('perdu_precedent', 'issu_qualifs'), 'WTA': (), 'CH': ('perdu_precedent', 'premier_match', 'elo_en_hausse')}
GRILLE = tuple(round(-0.5 + 0.025 * i, 3) for i in range(41))
PERIODES = (('2018_2022', dt.date(2018, 1, 1), dt.date(2023, 1, 1)), ('2023_2026', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
SORTIE = os.path.join(ICI, 'rapport_pistes_erreurs.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def valeurs(su, j, jour, tid, entree, g):
    """{signal: 0/1} pour le joueur j avant le match."""
    d = su.dernier.get(j)
    t = su.tournoi.get(j)
    return {'perdu_precedent': int(bool(d) and not d['gagne']),
            'premier_match': int(not t or t[0] != tid or t[2] == 0),
            'issu_qualifs': int(bool(t and t[0] == tid and t[1]) or entree in ('Q', 'LL')),
            'elo_en_hausse': int(su.tendance(j, jour, g) >= 50)}


def rejeu(archive, racine):
    import backtest_pronostic as BP
    import elo as E
    import etude_changement_surface as CS
    import etude_depart_itf as ED
    import etude_grosses_erreurs as EG
    import etude_poids_surface_experience as EP
    import etude_retour_absence as ERA
    M, n_itf = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    cs, rt, su = CS.Suivi(), ERA.Retours(), EG.Suivi()
    debut, fin = PERIODES[0][1], PERIODES[1][2]
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m.get('surface'), m['date']
        jour = EG.jour_du(m)
        tour, tid = int(m.get('tour') or 0), m.get('tournoi_id')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if c in BETA_CHANGEMENT and debut <= d < fin and not m.get('abandon') and m.get('niveau') != 'D' and tour >= 4:
            ln = EP.ligne_depuis_elo(el, c, d, g, p, s)
            if ln[9]:
                z = _lg(EP.p_ligne(ln, el.poids_surface, 0))
                if m.get('niveau') == 'G' and c in PENTE_GC:
                    z *= PENTE_GC[c]
                if c == 'ATP' and str(m.get('niveau') or '') == 'M' and _sg(abs(z)) >= 0.70:
                    z -= MASTERS_ATP * (1 if z >= 0 else -1)
                z += BETA_CHANGEMENT[c] * (cs.nouveau(g, d, s) - cs.nouveau(p, d, s))
                xa = ERA.variables(rt.etat(g, d), rt.etat(p, d))
                b = BETA_RETOUR_ABSENCE[c]
                z += b[0] * xa[0] + b[1] * xa[1]
                vg = valeurs(su, g, jour, tid, str(m.get('entree_g') or '').upper(), el._g(g))
                vp = valeurs(su, p, jour, tid, str(m.get('entree_p') or '').upper(), el._g(p))
                rows.append({'c': c, 'd': d, 'z': z, 'x': {k: vg[k] - vp[k] for k in SIGNAUX}})
        cs.jouer(g, d, s)
        cs.jouer(p, d, s)
        rt.jouer(g, d)
        rt.jouer(p, d)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
        qualif, finale = tour < 4, tour == 10
        su.jouer(g, jour, True, m, el._g(g), tid, qualif, finale)
        su.jouer(p, jour, False, m, el._g(p), tid, qualif, finale)
    return rows, n_itf


def juger(A, J):
    import etude_invites_masters as EI
    return EI.juger(A, J, GRILLE)


def combine(RA, RJ, signaux):
    """Signaux appris ensemble (descente de coordonnées sur la grille) ; gain sur TOUS les matchs jugés du circuit."""
    import numpy as np
    import etude_profil_circuit as EPC
    if not signaux:
        return None
    za = np.array([r['z'] for r in RA], dtype=float)
    zj = np.array([r['z'] for r in RJ], dtype=float)
    XA = {k: np.array([r['x'][k] for r in RA], dtype=float) for k in signaux}
    XJ = {k: np.array([r['x'][k] for r in RJ], dtype=float) for k in signaux}
    b = {k: 0.0 for k in signaux}
    for _ in range(4):
        for k in signaux:
            off = za + sum(b[o] * XA[o] for o in signaux if o != k)
            b[k] = EPC.meilleur_beta(off, XA[k], GRILLE)
    dj = sum(b[k] * XJ[k] for k in signaux)
    v = EPC.ll_vec(zj) - EPC.ll_vec(zj + dj)
    n = len(v)
    return {'betas': b, 'matchs_juges': n, 'gain_tous': round(float(v.mean()), 5),
            'erreur_type': round(float(v.std(ddof=1) / math.sqrt(n)), 5)}


def analyser(rows):
    out = {}
    for c in BETA_CHANGEMENT:
        RA = [r for r in rows if r['c'] == c and PERIODES[0][1] <= r['d'] < PERIODES[0][2]]
        RJ = [r for r in rows if r['c'] == c and PERIODES[1][1] <= r['d'] < PERIODES[1][2]]
        sig = {}
        for k in SIGNAUX:
            v = juger([(r['z'], r['x'][k]) for r in RA], [(r['z'], r['x'][k]) for r in RJ])
            v['piste_du_circuit'] = k in PISTES[c]
            if not v['piste_du_circuit']:
                v['retenu'] = False
                v['raisons'] = ['publié sans décision : pas une piste de ce circuit']
            sig[k] = v
        out[c] = {'matchs_appris': len(RA), 'matchs_juges': len(RJ), 'signaux': sig,
                  'combine_des_pistes': combine(RA, RJ, PISTES[c])}
    return out


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    rows, n_itf = rejeu(archive, racine)
    if not rows:
        print('::error::rejeu vide')
        return 1
    R = analyser(rows)
    noms = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
    retenus = []
    for c, B in R.items():
        print(f"===== {noms[c]} (appris {B['matchs_appris']}, jugés {B['matchs_juges']})")
        for k, v in B['signaux'].items():
            j = v['jugement']
            print(f"  {k:16s}{' [piste]' if v['piste_du_circuit'] else '        '} β = {v['beta']:+.3f} · concernés jugés "
                  f"{j.get('matchs', 0):5d} · gain {j.get('gain')} ± {j.get('erreur_type')} · inverse β = "
                  f"{v['sens_inverse']['beta']:+.3f} gain {v['sens_inverse']['gain_sur_2018_2022'].get('gain')} · "
                  f"{'RETENU' if v['retenu'] else 'non'} {'' if v['retenu'] else v['raisons']}")
            if v['retenu']:
                retenus.append(f"{noms[c]} {k} (β = {v['beta']})")
        cb = B['combine_des_pistes']
        if cb:
            print(f"  combiné des pistes : β {cb['betas']} · gain sur tous les matchs jugés {cb['gain_tous']} ± {cb['erreur_type']}")
    verdict = ('proposé à Lucas : ' + ', '.join(retenus)) if retenus else 'rien de retenu : l’algo ne change pas'
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien n'entre dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'matchs_rejoues': len(rows), 'itf_hommes_dans_le_rejeu': n_itf, 'resultats': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
