#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_defendre_voyage.py — paquet 1260 (01/01/2027, Lucas : « il faut qu'on décolle », angles 6 et 7).
DEUX PISTES NEUVES POUR LE % DU TENNIS, CIRCUIT PAR CIRCUIT : LES POINTS À DÉFENDRE ET LE DÉCALAGE HORAIRE.

D'OÙ VIENNENT LES QUESTIONS.
  6. Points à défendre (paquet 1250, affichés sur les pages joueurs) : un joueur qui a beaucoup de points à défendre
     cette semaine (gagnés l'an dernier dans le même tournoi) joue-t-il mieux ou moins bien que ne le prévoit l'algo ?
  7. Voyage : un joueur qui arrive d'un tournoi lointain (plusieurs fuseaux horaires traversés) joue-t-il moins bien
     que prévu, surtout à son premier match ? Le CHANGEMENT DE SURFACE est déjà dans l'algo (signal en production,
     dans la base ci-dessous) : il n'est pas retesté.

CE QUE FAIT L'ÉTUDE. La base et le jugement sont EXACTEMENT ceux du paquet 674 (etude_pistes_par_circuit, importé) :
  BASE : l'Elo DE PRODUCTION rejoué sur l'archive depuis 2012 (+ ITF hommes du dépôt), lu AVANT chaque match et mis à
  jour APRÈS, pentes en place, signaux de calendrier déjà en production sur le circuit (changement de surface, retour
  d'absence, âge).
  CANDIDAT : z' = z_base + Σ β_j · x_j (ridge 1,0 sur les β standardisés, pas de constante, z_base non réappris),
  x_j = valeur du joueur « h » − valeur de son adversaire (orientation alphabétique des identifiants, comme le 674).

VARIABLES (fixées ici AVANT tout calcul ; connues avant le match : seulement des éditions et tournois PASSÉS) :
  FAMILLE « points_a_defendre » :
    defendre_log   = ln(1 + points estimés gagnés par le joueur dans l'ÉDITION PRÉCÉDENTE du même tournoi
                     (même identifiant sans l'année, tournoi_base ; édition de l'année d'avant)) ;
    defendre_titre = 1 s'il avait gagné ce tournoi l'an dernier, sinon 0.
    Points estimés (une ESTIMATION, dite comme telle) : catégorie × part du tour atteint.
      Catégorie : Grand Chelem (niveau G) 2000 ; Masters 1000 / WTA 1000 (niveau M, PM, W1000) 1000 ; autres tournois du
      circuit principal 375 (entre 250 et 500 : l'archive ne les distingue pas) ; Challenger (C) 100.
      Part du tour atteint : vainqueur 1 ; finale 0,65 ; demie 0,4 ; quart 0,2 ; 8e 0,1 ; R32 0,05 ; R64 0,025 ; R128
      0,005 ; qualifications et poules : 0. Absent l'an dernier : 0 point.
  FAMILLE « decalage_horaire » :
    fuseaux = fuseaux horaires traversés entre le lieu du tournoi PRÉCÉDENT du joueur (le dernier tournoi commencé
              avant celui-ci, s'il a commencé 28 jours avant au plus) et celui-ci : min(|Δ longitude|, 360 − |Δ
              longitude|) / 15, plafonné à 12, divisé par 12 (de 0 à 1). Lieux : feuilles/lieux_archive.json (paquet
              223) ; lieu inconnu ou pas de tournoi précédent dans les 28 jours : 0.
    decalage_premier_match = fuseaux au PREMIER match du joueur dans le tournoi, 0 ensuite ;
    decalage_tournoi       = fuseaux à tous ses matchs du tournoi.

RÈGLE ÉCRITE LE 01/01/2027, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée (la règle du paquet 674) :
  CHAQUE CIRCUIT SEUL (ATP, WTA, Challenger), CHAQUE FAMILLE SEULE (jamais combinées pour décider), appris sur les seuls
  matchs du circuit 2018–2022, jugé UNE SEULE FOIS sur ses seuls matchs 2023 → juin 2026 (fin de l'archive).
  RETENU sur un circuit seulement si, à la fois : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match (sur
  TOUS les matchs jugés du circuit) ; gain de plus de 2 erreurs types (la plus grande des deux : par match, et par
  semaine ISO) ; même sens dans l'autre sens (réappris sur 2023 → juin 2026, appliqué à 2018–2022, y gagne aussi).
  Matchs jugés : tous ceux du circuit sur la période, sans abandon ni forfait, sans compétition par équipes.
  PUBLIÉ AUSSI (ne décide rien) : la part des matchs où la variable n'est pas nulle, la couverture des lieux.
  Rien n'entre dans l'algo par ce paquet. Une famille retenue sur un circuit serait proposée à Lucas comme modèle fantôme
  sur ce seul circuit, avec un jugement sur les matchs à venir (règle écrite avant).
Aucune cote, aucun nom de joueur : seuls des comptes, des coefficients et des log loss.
Usage : python simulateur/etude_defendre_voyage.py /tmp/sackmann . [--lignes /tmp/lignes_1260.pkl]
Sortie : simulateur/etude_defendre_voyage.json
"""
import datetime as dt
import json
import math
import os
import pickle
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 1260
SORTIE = os.path.join(ICI, 'etude_defendre_voyage.json')
LIEUX = os.path.join(ICI, '..', 'feuilles', 'lieux_archive.json')
CATEGORIE = {'G': 2000, 'M': 1000, 'PM': 1000, 'W1000': 1000, 'C': 100}
CATEGORIE_AUTRE = 375
PART_TOUR = {'W': 1.0, 'F': 0.65, 'SF': 0.4, 'QF': 0.2, 'R16': 0.1, 'R32': 0.05, 'R64': 0.025, 'R128': 0.005}
ORDRE = ['R128', 'R64', 'R32', 'R16', 'QF', 'SF', 'F', 'W']
FENETRE_J, FUSEAUX_MAX = 28, 12
FAMILLES = {'points_a_defendre': ['defendre_log', 'defendre_titre'],
            'decalage_horaire': ['decalage_premier_match', 'decalage_tournoi']}
EXCLUS = ('D', 'F', 'O')                                  # compétitions par équipes, Finales, Jeux


def categorie(niveau):
    return CATEGORIE.get(str(niveau or ''), CATEGORIE_AUTRE)


def debut_tournoi(m):
    """Le début du tournoi (l'archive date chaque match du lundi ; decaler_par_tour peut avoir décalé 'date')."""
    f = m.get('fin')
    if f:
        return f - dt.timedelta(days=15 if m.get('niveau') == 'G' else 8)
    return m['date']


def tour_atteint(M):
    """{(tournoi_base, édition, joueur): (tour atteint, niveau)} : le tour le plus loin ; « W » pour le vainqueur de la finale."""
    out = {}
    for m in M:
        tb, tc = m.get('tournoi_base'), m.get('tour_code')
        if not tb or tc not in ORDRE or m.get('niveau') in EXCLUS:
            continue
        for j, gagne in ((m['gagnant'], True), (m['perdant'], False)):
            t = 'W' if (tc == 'F' and gagne) else tc
            k = (tb, m.get('edition'), j)
            if k not in out or ORDRE.index(t) > ORDRE.index(out[k][0]):
                out[k] = (t, m.get('niveau'))
    return out


def points_estimes(atteint):
    t, niveau = atteint
    return categorie(niveau) * PART_TOUR.get(t, 0.0)


def valeurs_defendre(m, j, T):
    a = T.get((m.get('tournoi_base'), (m.get('edition') or 0) - 1, j))
    if not a:
        return 0.0, 0.0
    return math.log1p(points_estimes(a)), 1.0 if a[0] == 'W' else 0.0


def fuseaux(l1, l2):
    if not l1 or not l2 or 'lon' not in l1 or 'lon' not in l2:
        return None
    d = abs(float(l1['lon']) - float(l2['lon'])) % 360
    return min(min(d, 360 - d) / 15.0, FUSEAUX_MAX) / FUSEAUX_MAX


def valeurs_decalage(M, lieux):
    """{id(match): {joueur: (premier_match, tournoi)}} et les comptes de couverture."""
    par_joueur = {}
    for m in M:
        if m.get('niveau') in EXCLUS:
            continue
        for j in (m['gagnant'], m['perdant']):
            par_joueur.setdefault(j, {}).setdefault(m.get('tournoi_id'), []).append(m)
    out, n_connu, n_total = {}, 0, 0
    for j, T in par_joueur.items():
        tournois = sorted(T.items(), key=lambda kv: (debut_tournoi(kv[1][0]), kv[0] or ''))
        prec = None
        for tid, ms in tournois:
            d0 = debut_tournoi(ms[0])
            f = 0.0
            if prec is not None and (d0 - debut_tournoi(prec[0])).days <= FENETRE_J and d0 > debut_tournoi(prec[0]):
                n_total += 1
                v = fuseaux(lieux.get(prec[0].get('tournoi')), lieux.get(ms[0].get('tournoi')))
                if v is not None:
                    n_connu += 1
                    f = v
            ms_o = sorted(ms, key=lambda m: (m.get('tour', 0), m.get('num', 0)))
            for i, m in enumerate(ms_o):
                out.setdefault(id(m), {})[j] = (f if i == 0 else 0.0, f)
            prec = ms
    return out, {'enchainements_de_tournois': n_total, 'lieux_connus_des_deux': n_connu}


def construire(archive, racine, journal=print):
    import etude_age as EA
    import etude_depart_itf as ED
    import etude_pistes_par_circuit as EP
    import pistes_observations as PO
    import styles_joueurs as ST
    t0 = time.time()
    M, n_itf = ED.matchs(archive, racine)
    sack = [m for m in M if m['circuit'] != 'ITFH']
    T = tour_atteint(sack)                                 # avant le rejeu (il peut décaler les dates)
    try:
        with open(LIEUX, encoding='utf-8') as f:
            lieux = json.load(f)
    except (OSError, ValueError):
        lieux = {}
    DEC, couverture = valeurs_decalage(sack, lieux)
    betas, tout = EP.signaux_en_place(racine)
    Z = EP.base_production(M, racine, EA.naissances(archive), betas)
    journal(f'base de production : {len(M)} matchs dont {n_itf} ITF hommes ; {len(Z)} à juger ({round(time.time() - t0)} s)')
    vus, doubles = set(), set()
    for m in sack:
        if id(m) in Z:
            u = PO.cle_match(m)
            (doubles if u in vus else vus).add(u)
    L = []
    for m in sack:
        i = id(m)
        if i not in Z or m['circuit'] not in EP.CIRCUITS or PO.cle_match(m) in doubles or m.get('niveau') in EXCLUS:
            continue
        y = int(m['gagnant'] <= m['perdant'])
        h, a = (m['gagnant'], m['perdant']) if y else (m['perdant'], m['gagnant'])
        dh, da = valeurs_defendre(m, h, T), valeurs_defendre(m, a, T)
        vh, va = DEC.get(i, {}).get(h, (0.0, 0.0)), DEC.get(i, {}).get(a, (0.0, 0.0))
        x = {'defendre_log': dh[0] - da[0], 'defendre_titre': dh[1] - da[1],
             'decalage_premier_match': vh[0] - va[0], 'decalage_tournoi': vh[1] - va[1]}
        L.append({'c': m['circuit'], 'd': m['date'], 'sem': ST._semaine(m['date']), 'y': y, 'z': Z[i] if y else -Z[i],
                  'sim': 0.0, 'x': x})
    meta = {'matchs_rejoues': len(M), 'itf_hommes': n_itf, 'lignes': len(L), 'cles_ambigues_ecartees': len(doubles),
            'lieux_connus': sum(1 for v in lieux.values() if 'lon' in v), 'couverture_decalage': couverture,
            'fin_de_l_archive': max(m['date'] for m in sack).isoformat(), 'betas_calendrier_en_place': betas,
            'signaux_en_place_par_circuit': tout, 'duree_construction_s': round(time.time() - t0)}
    return L, meta


def non_nuls(L, c, V, d0, d1):
    R = [r for r in L if r['c'] == c and d0 <= r['d'] < d1]
    return {v: round(sum(1 for r in R if abs(r['x'][v]) > 1e-12) / len(R), 4) if R else None for v in V}


def analyser(L):
    import etude_pistes_par_circuit as EP
    out = {}
    for c in EP.CIRCUITS:
        A, J = EP.bloc(L, c, EP.DEBUT, EP.COUPURE), EP.bloc(L, c, EP.COUPURE, EP.FIN)
        out[c] = {'matchs_appris': int(len(A['y'])), 'matchs_juges': int(len(J['y']))}
        if len(A['y']) < 50 or len(J['y']) < 50:
            out[c]['note'] = 'trop peu de matchs'
            continue
        for fam, V in FAMILLES.items():
            r = EP.juger_famille(A, J, V, avec_simulation=False, diagnostics=False)
            r['part_non_nulle_jugee'] = non_nuls(L, c, V, EP.COUPURE, EP.FIN)
            out[c][fam] = r
    return out


def lignes_journal(R):
    """Une ligne par circuit et par famille, chiffres seulement."""
    import etude_pistes_par_circuit as EP
    out = []
    for c, r in R.items():
        for fam in FAMILLES:
            v = r.get(fam)
            if not v:
                out.append(f"{EP.NOM_CIRCUIT.get(c, c)} · {fam} : {r.get('note', 'non jugé')}")
                continue
            j, i = v['jugement_2023_2026'], v['sens_inverse']['gain_sur_2018_2022']
            out.append(f"{EP.NOM_CIRCUIT.get(c, c)} · {fam} : gain {j.get('gain')} ± {j.get('erreur_type')} ({j.get('matchs')} matchs) · "
                       f"sens inverse {i.get('gain')} · β {v['parametres_appris_2018_2022']} · non nuls {v['part_non_nulle_jugee']} · "
                       f"{'RETENU' if v['retenu'] else 'non retenu'} {v.get('raisons') or ''}")
    return out


def main(argv):
    cache = argv[argv.index('--lignes') + 1] if '--lignes' in argv else None
    args = [a for a in argv[1:] if not a.startswith('--') and a != cache]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    if cache and os.path.exists(cache):
        with open(cache, 'rb') as f:
            L, meta = pickle.load(f)
    else:
        L, meta = construire(archive, racine)
        if cache:
            with open(cache, 'wb') as f:
                pickle.dump((L, meta), f)
    if not L:
        print('::error::aucune ligne')
        return 1
    R = analyser(L)
    for l in lignes_journal(R):
        print(l)
    retenus = {c: [f for f in FAMILLES if (R[c].get(f) or {}).get('retenu')] for c in R}
    retenus = {c: v for c, v in retenus.items() if v}
    verdict = ('RETENU par la règle : ' + ' ; '.join(f"{c} {', '.join(v)}" for c, v in retenus.items())
               + ' — proposé à Lucas comme modèle fantôme sur ce seul circuit') if retenus else 'NON RETENU : aucune famille ne passe la règle sur aucun circuit'
    print('Verdict :', verdict)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': 'RÈGLE ÉCRITE' + __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].rstrip(),
           'variables': 'VARIABLES' + __doc__.split('VARIABLES (')[1].split('RÈGLE ÉCRITE')[0].rstrip(),
           'source': 'archive Jeff Sackmann, CC BY-NC-SA 4.0, usage non commercial et attribution requis ; résultats ITF hommes du dépôt',
           'construction': meta, 'circuits': R, 'retenus': retenus, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
