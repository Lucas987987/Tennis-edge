#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_invites_masters.py — TROIS PISTES ISSUES DE L'ÉTUDE DES GROSSES ERREURS (663) : LES GROS FAVORIS EN MASTERS 1000,
LES INVITÉS, LES JOUEURS À DOMICILE. (03/12/2026, paquet 664, Lucas : « Oui l'étude. Le favori invité, on peut valider
aussi. Ça ne m'étonne pas : à Roland-Garros ils prennent beaucoup de Français pour les gains du premier tour alors
qu'ils n'ont pas le niveau… Tu peux tester avec les nationalités aussi. »)

D'OÙ VIENNENT LES PISTES (663, gros favoris à 70 % ou plus, écart réel − annoncé) :
  Masters 1000 / WTA 1000 : −4,0 pts (2018–2022), −2,3 pts (2023–2026), confirmée ;
  favori invité (WC) : −12,0 pts puis −6,5 pts, mais ~300 matchs par période (sous le minimum de 500).

REJEU. Celui des études 654, 662 et 663 (archive depuis 2012 + résultats ITF hommes, Elo de production, notes lues
AVANT la mise à jour de chaque match), tableau principal, sans abandon ni équipes. BASE PLUS PROCHE DE LA PRODUCTION
que 663, pour ne pas redécouvrir ce qui est en place : Elo (part de la surface en place) + changement de surface
+ RETOUR D'ABSENCE (β de production par circuit ; beaucoup d'invités reviennent de blessure) + PENTE GRAND CHELEM
(1,235, ATP et WTA ; beaucoup d'invitations s'y donnent).

NATIONALITÉ ET PAYS DU TOURNOI. Nationalité : code CIO de l'archive. Pays du tournoi : l'archive ne le donne pas ; il
est pris comme la nationalité la plus fréquente parmi les INVITÉS de ce tournoi sur toutes ses éditions (au moins
3 invités et au moins la moitié de la même nationalité ; sinon pays inconnu et personne n'est « à domicile »). C'est
une donnée géographique fixe (les invitations vont surtout aux joueurs du pays), pas un résultat.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Forme commune : z' = z + β · x ; β appris sur 2018–2022 (meilleure log loss sur la grille), jugé UNE SEULE FOIS sur
  2023 → mai 2026, gain mesuré sur les matchs CONCERNÉS (x ≠ 0).
  A  masters_gros_favori : Masters 1000 / WTA 1000, favori annoncé à 70 % ou plus ; x = −signe(z) (β > 0 : le favori
     est ramené vers 50 %) ; β dans {0 ; 0,025 ; … ; 0,5}. ATP et WTA ensemble.
  B  invite : x = invité_vainqueur − invité_perdant ; β dans {−0,5 ; −0,475 ; … ; 0,5} (β < 0 : l'invité est
     surestimé). Trois circuits ensemble.
  B2 invite_favori : l'invité est le favori annoncé (et l'autre n'est pas invité) ; x = −signe(z) ; β dans {0 ; … ; 1}.
     Trois circuits ensemble.
  C  domicile : x = domicile_vainqueur − domicile_perdant ; β dans {−0,5 ; … ; 0,5} (β > 0 : l'Elo sous-estime le
     joueur à domicile). Trois circuits ensemble ; et C_local_invite : seulement les invités À DOMICILE
     (x = invité local_v − invité local_p), β dans {−0,5 ; … ; 0,5}.
  RETENU seulement si : au moins 1 000 matchs concernés jugés ; gain ≥ 0,001 par match concerné ; gain de plus de
  2 erreurs types ; même sens dans l'autre sens (réappris sur 2023 → 2026, même signe, gain sur 2018–2022) ; β ≠ 0.
  Publié aussi (descriptif) : chaque piste par circuit ; l'invité selon qu'il est local ou étranger, favori ou
  outsider (annoncé / réel) ; le joueur à domicile favori ou outsider.
  Rien n'entre dans l'algo par ce paquet. Une piste retenue est proposée à Lucas comme MODÈLE FANTÔME (suivi en direct
  avec tous les signaux en place, adopté seulement par la règle cumulée : ≥ 300 matchs concernés, gain − 2 erreurs
  types > 0).
  CORRECTION DU 03/12/2026 (Lucas : « on doit toujours analyser les circuits indépendamment », règle du projet depuis
  le début) : la 1re version décidait sur des circuits MÉLANGÉS (A : ATP + WTA ; B, C : les trois). C'était une erreur.
  La DÉCISION se prend maintenant CIRCUIT PAR CIRCUIT (par_circuit), avec les mêmes critères ; le total mélangé n'est
  plus qu'un descriptif. Les chiffres par circuit sont ceux de la 1re version (calculés en même temps).
Aucune cote, aucun nom : seuls des comptes, des taux et des log loss.

Usage : python simulateur/etude_invites_masters.py /tmp/sackmann .
Sortie : simulateur/rapport_invites_masters.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 664
BETA_CHANGEMENT = {'ATP': -0.172, 'WTA': -0.114, 'CH': -0.171}
BETA_RETOUR_ABSENCE = {'ATP': (-0.5811, -0.8996), 'WTA': (-0.4034, -1.0571), 'CH': (-0.2545, -0.4953)}   # production
PENTE_GC = {'ATP': 1.235, 'WTA': 1.235}                                                                   # production
SEUIL_FAVORI = 0.70
MIN_INVITES_PAYS, PART_PAYS = 3, 0.5
GRILLE_SYM = tuple(round(-0.5 + 0.025 * i, 3) for i in range(41))
GRILLE_POS = tuple(round(0.025 * i, 3) for i in range(21))
GRILLE_POS1 = tuple(round(0.025 * i, 3) for i in range(41))
PISTES = {'A_masters_gros_favori': GRILLE_POS, 'B_invite': GRILLE_SYM, 'B2_invite_favori': GRILLE_POS1,
          'C_domicile': GRILLE_SYM, 'C_local_invite': GRILLE_SYM}
PERIODES = (('2018_2022', dt.date(2018, 1, 1), dt.date(2023, 1, 1)), ('2023_2026', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
SORTIE = os.path.join(ICI, 'rapport_invites_masters.json')


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def pays_des_tournois(M):
    """{tournoi_base: code CIO} : nationalité la plus fréquente des invités du tournoi (toutes éditions)."""
    C = collections.defaultdict(collections.Counter)
    for m in M:
        b = m.get('tournoi_base')
        if not b:
            continue
        for e, pz in (('entree_g', 'pays_g'), ('entree_p', 'pays_p')):
            if str(m.get(e) or '').upper() == 'WC' and m.get(pz):
                C[b][m[pz]] += 1
    out = {}
    for b, c in C.items():
        n = sum(c.values())
        pz, k = c.most_common(1)[0]
        if n >= MIN_INVITES_PAYS and k / n >= PART_PAYS:
            out[b] = pz
    return out


def variables(r):
    """{piste: x} pour une ligne r (z, wc_v, wc_p, dom_v, dom_p, masters)."""
    z = r['z']
    sgn = 1.0 if z >= 0 else -1.0
    fav = _sg(abs(z))
    x = {'A_masters_gros_favori': (-sgn if r['masters'] and fav >= SEUIL_FAVORI else 0.0),
         'B_invite': float(r['wc_v'] - r['wc_p']),
         'C_domicile': float(r['dom_v'] - r['dom_p']),
         'C_local_invite': float(r['wc_v'] * r['dom_v'] - r['wc_p'] * r['dom_p'])}
    wc_fav = (r['wc_v'] and not r['wc_p'] and z >= 0) or (r['wc_p'] and not r['wc_v'] and z < 0)
    x['B2_invite_favori'] = -sgn if wc_fav else 0.0
    return x


def juger(A, J, grille):
    """A, J : [(z, x)] ; mêmes critères que les études 662 (decider)."""
    import numpy as np
    import etude_profil_circuit as EPC

    def vec(R):
        z = np.array([a for a, _ in R], dtype=float)
        x = np.array([b for _, b in R], dtype=float)
        return z, x, x != 0
    za, xa, ma = vec(A)
    zj, xj, mj = vec(J)
    b = EPC.meilleur_beta(za[ma], xa[ma], grille) if ma.any() else 0.0
    gj = EPC.gain(zj, xj, b, mj)
    binv = EPC.meilleur_beta(zj[mj], xj[mj], grille) if mj.any() else 0.0
    ginv = EPC.gain(za, xa, binv, ma)
    raisons = EPC.decider(b, gj, binv, ginv)
    return {'beta': b, 'concernes_appris': int(ma.sum()), 'jugement': gj,
            'sens_inverse': {'beta': binv, 'gain_sur_2018_2022': ginv},
            'bord_de_grille': abs(b) == max(abs(g) for g in grille), 'retenu': not raisons, 'raisons': raisons}


def constat(R, filtre):
    """% annoncé / réel du joueur visé (filtre(r) → 'v', 'p' ou None)."""
    F = []
    for r in R:
        qui = filtre(r)
        if qui is None:
            continue
        p = _sg(r['z']) if qui == 'v' else 1 - _sg(r['z'])
        F.append((p, 1.0 if qui == 'v' else 0.0))
    n = len(F)
    if not n:
        return {'matchs': 0}
    return {'matchs': n, 'annonce_pct': round(100 * sum(a for a, _ in F) / n, 1),
            'reel_pct': round(100 * sum(b for _, b in F) / n, 1)}


def descriptifs(J):
    def un_seul(cle_v, cle_p, cond=lambda r, qui: True):
        def f(r):
            if r[cle_v] and not r[cle_p] and cond(r, 'v'):
                return 'v'
            if r[cle_p] and not r[cle_v] and cond(r, 'p'):
                return 'p'
            return None
        return f
    fav = lambda r, qui: (r['z'] >= 0) == (qui == 'v')                # noqa: E731
    out = {}
    for c in ('ATP', 'WTA', 'CH', 'tous'):
        R = [r for r in J if c == 'tous' or r['c'] == c]
        loc = lambda r, qui: bool(r['dom_' + qui])                     # noqa: E731
        etr = lambda r, qui: r['pays_tournoi'] is not None and not r['dom_' + qui]   # noqa: E731
        out[c] = {
            'invite_local': constat(R, un_seul('wc_v', 'wc_p', loc)),
            'invite_etranger': constat(R, un_seul('wc_v', 'wc_p', etr)),
            'invite_favori': constat(R, un_seul('wc_v', 'wc_p', fav)),
            'invite_outsider': constat(R, un_seul('wc_v', 'wc_p', lambda r, q: not fav(r, q))),
            'domicile_favori': constat(R, un_seul('dom_v', 'dom_p', fav)),
            'domicile_outsider': constat(R, un_seul('dom_v', 'dom_p', lambda r, q: not fav(r, q))),
        }
    return out


def rejeu(archive, racine):
    import backtest_pronostic as BP
    import elo as E
    import etude_changement_surface as CS
    import etude_depart_itf as ED
    import etude_poids_surface_experience as EP
    import etude_retour_absence as ERA
    M, n_itf = ED.matchs(archive, racine)
    PT = pays_des_tournois(M)
    el, bas = E.de_production(racine)
    cs, rt = CS.Suivi(), ERA.Retours()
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
        if (c in BETA_CHANGEMENT and debut <= d < fin and not m.get('abandon') and m.get('niveau') != 'D'
                and int(m.get('tour') or 0) >= 4):
            ln = EP.ligne_depuis_elo(el, c, d, g, p, s)
            if ln[9]:
                z = _lg(EP.p_ligne(ln, el.poids_surface, 0))
                if m.get('niveau') == 'G' and c in PENTE_GC:
                    z *= PENTE_GC[c]
                z += BETA_CHANGEMENT[c] * (cs.nouveau(g, d, s) - cs.nouveau(p, d, s))
                xa = ERA.variables(rt.etat(g, d), rt.etat(p, d))
                b = BETA_RETOUR_ABSENCE[c]
                z += b[0] * xa[0] + b[1] * xa[1]
                pt = PT.get(m.get('tournoi_base'))
                rows.append({'c': c, 'd': d, 'z': z, 'masters': str(m.get('niveau') or '') in ('M', 'PM'),
                             'wc_v': int(str(m.get('entree_g') or '').upper() == 'WC'),
                             'wc_p': int(str(m.get('entree_p') or '').upper() == 'WC'),
                             'pays_tournoi': pt,
                             'dom_v': int(bool(pt) and m.get('pays_g') == pt),
                             'dom_p': int(bool(pt) and m.get('pays_p') == pt)})
        cs.jouer(g, d, s)
        cs.jouer(p, d, s)
        rt.jouer(g, d)
        rt.jouer(p, d)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows, n_itf, len(PT)


def analyser(rows):
    for r in rows:
        r['x'] = variables(r)
    per = {nom: [r for r in rows if a <= r['d'] < b] for nom, a, b in PERIODES}
    out = {}
    for k, grille in PISTES.items():
        circs = ('ATP', 'WTA') if k.startswith('A_') else ('ATP', 'WTA', 'CH')
        A = [(r['z'], r['x'][k]) for r in per['2018_2022'] if r['c'] in circs]
        J = [(r['z'], r['x'][k]) for r in per['2023_2026'] if r['c'] in circs]
        v = juger(A, J, grille)
        v['circuits'] = list(circs)
        v['par_circuit'] = {c: juger([(r['z'], r['x'][k]) for r in per['2018_2022'] if r['c'] == c],
                                     [(r['z'], r['x'][k]) for r in per['2023_2026'] if r['c'] == c], grille)
                            for c in circs}
        out[k] = v
    return out, descriptifs(per['2023_2026'])


LIB = {'A_masters_gros_favori': 'Masters 1000 / WTA 1000, gros favori', 'B_invite': 'invité (WC)',
       'B2_invite_favori': 'invité favori', 'C_domicile': 'à domicile', 'C_local_invite': 'invité à domicile'}


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    archive = args[0] if args else '/tmp/sackmann'
    racine = args[1] if len(args) > 1 else os.path.join(ICI, '..')
    rows, n_itf, n_pays = rejeu(archive, racine)
    if not rows:
        print('::error::rejeu vide')
        return 1
    R, D = analyser(rows)
    print(f'Matchs rejoués : {len(rows)} · tournois dont le pays est connu : {n_pays}')
    retenus = []
    for k, v in R.items():
        j = v['jugement']
        print(f"== {LIB[k]} ({'+'.join(v['circuits'])}) : β = {v['beta']}{' (bord de grille)' if v['bord_de_grille'] else ''} · "
              f"concernés appris {v['concernes_appris']} · jugés {j.get('matchs', 0)} · gain {j.get('gain')} ± {j.get('erreur_type')} · "
              f"sens inverse β = {v['sens_inverse']['beta']} gain {v['sens_inverse']['gain_sur_2018_2022'].get('gain')}")
        print(f"   (mélangé, descriptif seulement : {v['retenu']} {v['raisons']})")
        for c, w in v['par_circuit'].items():
            jj = w['jugement']
            print(f"   {c:3s} β = {w['beta']:+.3f} · jugés {jj.get('matchs', 0):5d} · gain {jj.get('gain')} ± {jj.get('erreur_type')} · "
                  f"inverse β = {w['sens_inverse']['beta']:+.3f} · {'RETENU' if w['retenu'] else 'non'}")
        v['melange_descriptif_seulement'] = True
        for c, w in v['par_circuit'].items():                      # 03/12 : la décision, circuit par circuit
            if w['retenu']:
                retenus.append(f"{LIB[k]} — {c} (β = {w['beta']})")
    print('Descriptif 2023 → 2026 (joueur visé : annoncé → réel) :')
    for c, T in D.items():
        print('  ' + c + ' : ' + ' · '.join(f"{k} {x['annonce_pct']}→{x['reel_pct']} (n={x['matchs']})"
                                              for k, x in T.items() if x.get('matchs')))
    verdict = (('proposé à Lucas comme modèle fantôme : ' + ', '.join(retenus)) if retenus
               else 'rien de retenu : l’algo ne change pas')
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien n'entre dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'matchs_rejoues': len(rows), 'itf_hommes_dans_le_rejeu': n_itf, 'tournois_pays_connu': n_pays,
           'resultats': R, 'descriptif_2023_2026': D, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
