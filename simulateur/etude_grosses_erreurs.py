#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_grosses_erreurs.py — PARTIR DES ERREURS : QU'ONT EN COMMUN LES GROS FAVORIS QUI PERDENT ?
(03/12/2026, paquet 663, Lucas : « On fait le 1 » — regarder le problème à l'envers.)

L'IDÉE. Jusqu'ici, chaque étude partait d'une hypothèse (un signal) puis la testait. Ici on part des ERREURS : les
matchs où l'Elo annonçait un favori à 70 % ou plus et où il a perdu. Pour une longue liste de caractéristiques
connues AVANT le match, on compare, chez les gros favoris qui l'ont, le % annoncé et le % réel. Une caractéristique
où le favori gagne nettement MOINS (ou plus) qu'annoncé, sur les DEUX périodes, est une piste ; aucune ne l'est sinon,
et alors les grosses erreurs sont du hasard (ce qui est aussi une réponse).

REJEU. Celui des études 654 et 662, à l'identique (archive depuis 2012 + résultats ITF hommes, Elo de production, notes
lues AVANT la mise à jour de chaque match, part de la surface en place, signal « changement de surface » en place).
Matchs regardés : ATP, WTA, Challenger, sans abandon ni équipes, favori annoncé à 70 % ou plus.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL — elle ne bouge plus une fois l'étude lancée :
  Pour chaque caractéristique (liste CARACTERISTIQUES, fixée ici), écart = % réel − % annoncé du favori, sur les gros
  favoris qui l'ont, et son erreur type √(Σ p(1 − p)) / n.
  REPÉRÉE sur 2018–2022 si : au moins 500 matchs ; |écart| ≥ 2 points ; |écart| > 2 erreurs types.
  CONFIRMÉE sur 2023 → mai 2026 (jugée UNE fois, seulement pour les repérées) si : au moins 300 matchs ; même sens ;
  |écart| ≥ 1,5 point ; |écart| > 2 erreurs types.
  Une caractéristique confirmée devient une PISTE : elle sera proposée à Lucas pour une étude dédiée avec la règle
  habituelle (gain de log loss ≥ 0,001 sur ≥ 1 000 matchs, même sens sur les deux périodes). Rien n'entre dans l'algo
  par ce paquet.
  Publié aussi : l'étalonnage des gros favoris par tranche (70–75, 75–80, 80–85, 85–90, 90 % et plus) et par circuit,
  et toutes les caractéristiques (repérées ou non) avec leurs chiffres.
  CORRECTION DU 03/12/2026 (Lucas : « on doit toujours analyser les circuits indépendamment ») : la 1re version repérait
  et confirmait sur les trois circuits MÉLANGÉS. Désormais tout (repérage, confirmation, étalonnage) se fait CIRCUIT PAR
  CIRCUIT (ATP, WTA, Challenger), avec les mêmes seuils ; aucun total mélangé ne décide de rien.
Aucune cote, aucun nom : seuls des comptes et des taux.

Usage : python simulateur/etude_grosses_erreurs.py /tmp/sackmann .
Sortie : simulateur/rapport_grosses_erreurs.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 663
BETA_CHANGEMENT = {'ATP': -0.172, 'WTA': -0.114, 'CH': -0.171}
SEUIL_FAVORI = 0.70
REPERE = {'n': 500, 'ecart': 0.02}
CONFIRME = {'n': 300, 'ecart': 0.015}
ERREURS_TYPES = 2.0
PERIODES = (('2018_2022', dt.date(2018, 1, 1), dt.date(2023, 1, 1)), ('2023_2026', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
TRANCHES = ((0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 1.01))
SORTIE = os.path.join(ICI, 'rapport_grosses_erreurs.json')

# caractéristique : libellé (F = le favori, O = l'outsider). Toutes connues avant le match.
CARACTERISTIQUES = {
    'circuit_ATP': 'match ATP', 'circuit_WTA': 'match WTA', 'circuit_CH': 'match Challenger',
    'grand_chelem': 'Grand Chelem', 'masters_1000': 'Masters 1000 / WTA 1000', 'meilleur_des_5': 'en 5 sets',
    'gazon': 'sur gazon', 'terre': 'sur terre battue', 'dur': 'sur dur',
    'premier_tour_F': '1er match du favori dans le tournoi', 'quart_ou_plus': 'quart de finale ou plus', 'finale': 'finale',
    'janvier': 'en janvier (reprise)', 'fin_saison': 'en octobre–novembre (fin de saison)',
    'F_repos_21j': 'le favori n’a pas joué depuis 21 jours ou plus', 'F_repos_60j': 'le favori n’a pas joué depuis 60 jours ou plus',
    'O_repos_21j': 'l’outsider n’a pas joué depuis 21 jours ou plus',
    'F_veille': 'le favori a joué la veille ou le jour même (tour précédent)',
    'F_match_long': 'le favori sort d’un match de 2 h 30 ou plus (3 jours max)',
    'F_set_decisif': 'le favori sort d’un match en set décisif (3 jours max)',
    'F_titre_recent': 'le favori a gagné un tournoi dans les 10 derniers jours',
    'F_defaite_precedente': 'le favori a perdu son match précédent',
    'O_qualifie': 'l’outsider sort des qualifications du tournoi',
    'O_invite': 'l’outsider est invité (WC)', 'F_invite': 'le favori est invité (WC)',
    'O_lancee_7j': 'l’outsider a gagné 3 matchs ou plus en 7 jours',
    'F_lance_7j': 'le favori a gagné 3 matchs ou plus en 7 jours',
    'O_monte_60j': 'l’Elo de l’outsider a pris 50 points ou plus en 60 jours',
    'F_baisse_60j': 'l’Elo du favori a perdu 50 points ou plus en 60 jours',
    'F_monte_60j': 'l’Elo du favori a pris 50 points ou plus en 60 jours',
    'O_peu_vu': 'l’outsider a moins de 20 matchs connus', 'F_peu_vu': 'le favori a moins de 20 matchs connus',
    'O_gaucher_F_droitier': 'outsider gaucher contre favori droitier',
    'F_haut_niveau': 'le favori est parmi les meilleurs Elo du circuit (≥ 2000)',
    'F_bas_niveau': 'le favori a un Elo modeste (< 1700)',
    'F_nouvelle_surface': 'le favori a moins de 5 matchs sur la surface',
    'O_nouvelle_surface': 'l’outsider a moins de 5 matchs sur la surface',
}


def _lg(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def jour_du(m):
    """Jour estimé du match : début du tournoi + un jour par tour (borné à la fin), comme donnees.dater_par_tour."""
    d = m['date'] + dt.timedelta(days=int(m.get('tour') or 0))
    f = m.get('fin')
    return min(d, f) if f and f >= m['date'] else d


class Suivi:
    """Ce qui est connu de chaque joueur avant le match."""
    def __init__(self):
        self.dernier = {}                                       # j → dict du dernier match
        self.gagnes = collections.defaultdict(collections.deque)   # j → jours des victoires récentes
        self.elo = collections.defaultdict(collections.deque)      # j → (jour, Elo) des 60 derniers jours
        self.tournoi = {}                                       # j → (id du tournoi, a joué les qualifs ?, matchs)
        self.titre = {}                                         # j → jour du dernier titre

    def victoires_7j(self, j, jour):
        q = self.gagnes[j]
        while q and (jour - q[0]).days > 7:
            q.popleft()
        return len(q)

    def tendance(self, j, jour, g):
        q = self.elo[j]
        while len(q) > 1 and (jour - q[1][0]).days >= 60:
            q.popleft()
        if not q or (jour - q[0][0]).days < 30:
            return 0.0
        return g - q[0][1]

    def jouer(self, j, jour, gagne, m, g_apres, tid, qualif, finale):
        sets = m.get('sets') or []
        bo = m.get('bo') or 3
        self.dernier[j] = {'jour': jour, 'gagne': gagne, 'minutes': m.get('minutes'),
                           'decisif': len(sets) >= bo and bo in (3, 5)}
        if gagne:
            self.gagnes[j].append(jour)
            if finale:
                self.titre[j] = jour
        self.elo[j].append((jour, g_apres))
        t = self.tournoi.get(j)
        if not t or t[0] != tid:
            t = (tid, False, 0)
        self.tournoi[j] = (tid, t[1] or qualif, t[2] + (0 if qualif else 1))   # (tournoi, qualifs jouées, matchs du tableau)


def caracteristiques(m, c, jour, F, O, su, el, ln):
    """Caractéristiques vraies du match (favori F, outsider O)."""
    out = set()
    out.add('circuit_' + c)
    nv, s = str(m.get('niveau') or ''), m.get('surface')
    if nv == 'G':
        out.add('grand_chelem')
    if nv in ('M', 'PM'):
        out.add('masters_1000')
    if (m.get('bo') or 3) == 5:
        out.add('meilleur_des_5')
    out |= {k for k, v in (('gazon', 'Grass'), ('terre', 'Clay'), ('dur', 'Hard')) if s == v}
    tour, tid = int(m.get('tour') or 0), m.get('tournoi_id')
    t = su.tournoi.get(F)
    if not t or t[0] != tid or t[2] == 0:
        out.add('premier_tour_F')
    if tour >= 8:
        out.add('quart_ou_plus')
    if tour == 10:
        out.add('finale')
    if jour.month == 1:
        out.add('janvier')
    if jour.month in (10, 11):
        out.add('fin_saison')
    for X, pre in ((F, 'F'), (O, 'O')):
        d = su.dernier.get(X)
        if d:
            ecart = (jour - d['jour']).days
            if ecart >= 21:
                out.add(pre + '_repos_21j')
            if ecart >= 60 and pre == 'F':
                out.add('F_repos_60j')
    d = su.dernier.get(F)
    if d:
        ecart = (jour - d['jour']).days
        if ecart <= 1:
            out.add('F_veille')
        if ecart <= 3 and (d.get('minutes') or 0) >= 150:
            out.add('F_match_long')
        if ecart <= 3 and d.get('decisif'):
            out.add('F_set_decisif')
        if not d['gagne']:
            out.add('F_defaite_precedente')
    if F in su.titre and 0 < (jour - su.titre[F]).days <= 10:
        out.add('F_titre_recent')
    to = su.tournoi.get(O)
    eo = str(m.get('entree_g' if O == m['_g'] else 'entree_p') or '').upper()
    ef = str(m.get('entree_g' if F == m['_g'] else 'entree_p') or '').upper()
    if (to and to[0] == tid and to[1]) or eo in ('Q', 'LL'):
        out.add('O_qualifie')
    if eo == 'WC':
        out.add('O_invite')
    if ef == 'WC':
        out.add('F_invite')
    if su.victoires_7j(O, jour) >= 3:
        out.add('O_lancee_7j')
    if su.victoires_7j(F, jour) >= 3:
        out.add('F_lance_7j')
    gF, gO = el._g(F), el._g(O)
    if su.tendance(O, jour, gO) >= 50:
        out.add('O_monte_60j')
    tf = su.tendance(F, jour, gF)
    if tf <= -50:
        out.add('F_baisse_60j')
    if tf >= 50:
        out.add('F_monte_60j')
    if el.matchs(O) < 20:
        out.add('O_peu_vu')
    if el.matchs(F) < 20:
        out.add('F_peu_vu')
    mo = m.get('main_g' if O == m['_g'] else 'main_p')
    mf = m.get('main_g' if F == m['_g'] else 'main_p')
    if mo == 'L' and mf == 'R':
        out.add('O_gaucher_F_droitier')
    if gF >= 2000:
        out.add('F_haut_niveau')
    if gF < 1700:
        out.add('F_bas_niveau')
    nsF, nsO = (ln[4], ln[7]) if F == m['_g'] else (ln[7], ln[4])
    if nsF < 5:
        out.add('F_nouvelle_surface')
    if nsO < 5:
        out.add('O_nouvelle_surface')
    return out


def rejeu(archive, racine):
    import backtest_pronostic as BP
    import elo as E
    import etude_changement_surface as CS
    import etude_depart_itf as ED
    import etude_poids_surface_experience as EP
    M, n_itf = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    cs = CS.Suivi()
    su = Suivi()
    debut, fin = PERIODES[0][1], PERIODES[1][2]
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m.get('surface'), m['date']
        jour = jour_du(m)
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if (c in BETA_CHANGEMENT and debut <= d < fin and not m.get('abandon') and m.get('niveau') != 'D'
                and int(m.get('tour') or 0) >= 4):
            ln = EP.ligne_depuis_elo(el, c, d, g, p, s)
            if ln[9]:
                z = _lg(EP.p_ligne(ln, el.poids_surface, 0)) + BETA_CHANGEMENT[c] * (cs.nouveau(g, d, s) - cs.nouveau(p, d, s))
                pg = _sg(z)
                pf = max(pg, 1 - pg)
                if pf >= SEUIL_FAVORI:
                    F, O = (g, p) if pg >= 0.5 else (p, g)
                    m['_g'] = g
                    rows.append({'c': c, 'd': d, 'p': pf, 'gagne': int(F == g),
                                 'k': sorted(caracteristiques(m, c, jour, F, O, su, el, ln))})
        cs.jouer(g, d, s)
        cs.jouer(p, d, s)
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
        tid, qualif, finale = m.get('tournoi_id'), int(m.get('tour') or 0) < 4, int(m.get('tour') or 0) == 10
        su.jouer(g, jour, True, m, el._g(g), tid, qualif, finale)
        su.jouer(p, jour, False, m, el._g(p), tid, qualif, finale)
    return rows, n_itf


def mesure(R):
    n = len(R)
    if not n:
        return {'matchs': 0}
    an = sum(r['p'] for r in R) / n
    re = sum(r['gagne'] for r in R) / n
    et = math.sqrt(sum(r['p'] * (1 - r['p']) for r in R)) / n
    return {'matchs': n, 'annonce_pct': round(100 * an, 1), 'reel_pct': round(100 * re, 1),
            'ecart_pts': round(100 * (re - an), 1), 'erreur_type_pts': round(100 * et, 2),
            '_e': re - an, '_et': et}


def propre(x):
    return {k: v for k, v in x.items() if not k.startswith('_')}


def analyser_circuit(A, J):
    """Repérage sur A (2018–2022) et confirmation sur J (2023 → 2026), un seul circuit."""
    out, pistes = {}, []
    for k, lib in CARACTERISTIQUES.items():
        if k.startswith('circuit_'):
            continue
        a = mesure([r for r in A if k in r['k']])
        rep = (a.get('matchs', 0) >= REPERE['n'] and abs(a['_e']) >= REPERE['ecart']
               and abs(a['_e']) > ERREURS_TYPES * a['_et'])
        j = mesure([r for r in J if k in r['k']])
        x = {'libelle': lib, '2018_2022': propre(a), '2023_2026': propre(j), 'reperee': bool(rep)}
        if rep:
            conf = (j.get('matchs', 0) >= CONFIRME['n'] and (j['_e'] > 0) == (a['_e'] > 0)
                    and abs(j['_e']) >= CONFIRME['ecart'] and abs(j['_e']) > ERREURS_TYPES * j['_et'])
            x['confirmee'] = bool(conf)
            if conf:
                pistes.append(k)
        out[k] = x
    return out, pistes


def analyser(rows):
    """Tout par circuit (ATP, WTA, Challenger), jamais mélangé."""
    out = {'circuits': {}, 'pistes': {}}
    for c in BETA_CHANGEMENT:
        A = [r for r in rows if r['c'] == c and PERIODES[0][1] <= r['d'] < PERIODES[0][2]]
        J = [r for r in rows if r['c'] == c and PERIODES[1][1] <= r['d'] < PERIODES[1][2]]
        et = {}
        for nom, R in (('2018_2022', A), ('2023_2026', J)):
            for lo, hi in TRANCHES:
                et.setdefault(f"{int(lo * 100)}–{min(int(hi * 100), 100)} %", {})[nom] = propre(
                    mesure([r for r in R if lo <= r['p'] < hi]))
        car, pistes = analyser_circuit(A, J)
        out['circuits'][c] = {'ensemble': {'2018_2022': propre(mesure(A)), '2023_2026': propre(mesure(J))},
                              'etalonnage': et, 'caracteristiques': car}
        out['pistes'][c] = pistes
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
    for c, B in R['circuits'].items():
        print(f"===== {noms[c]}")
        for nom in ('2018_2022', '2023_2026'):
            e = B['ensemble'][nom]
            print(f"Gros favoris {nom} : {e['matchs']} matchs · annoncé {e['annonce_pct']} % · réel {e['reel_pct']} % "
                  f"(écart {e['ecart_pts']:+.1f} ± {e['erreur_type_pts']})")
        for t, v in B['etalonnage'].items():
            a, j = v['2018_2022'], v['2023_2026']
            if a.get('matchs') and j.get('matchs'):
                print(f"  {t:9s} {a['annonce_pct']:5.1f} → {a['reel_pct']:5.1f} (n={a['matchs']:5d}) | "
                      f"{j['annonce_pct']:5.1f} → {j['reel_pct']:5.1f} (n={j['matchs']:5d})")
        tri = sorted(B['caracteristiques'].items(), key=lambda kv: -abs(kv[1]['2018_2022'].get('ecart_pts') or 0))
        for k, x in tri:
            a, j = x['2018_2022'], x['2023_2026']
            if not a.get('matchs'):
                continue
            etat = ('PISTE' if x.get('confirmee') else 'repérée, non confirmée' if x['reperee'] else '')
            print(f"  {x['libelle'][:60]:60s} {a['ecart_pts']:+5.1f} ± {a['erreur_type_pts']:.1f} (n={a['matchs']:5d}) | "
                  f"{(j.get('ecart_pts') or 0):+5.1f} ± {(j.get('erreur_type_pts') or 0):.1f} (n={j.get('matchs', 0):5d})  {etat}")
    lignes = [f"{noms[c]} : " + ', '.join(CARACTERISTIQUES[k] for k in P) for c, P in R['pistes'].items() if P]
    verdict = (('pistes à étudier, circuit par circuit : ' + ' ; '.join(lignes)) if lignes
               else 'aucune piste sur aucun circuit')
    print(f'Verdict : {verdict}')
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien n'entre dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(),
           'matchs_gros_favoris': len(rows), 'itf_hommes_dans_le_rejeu': n_itf, 'resultats': R, 'verdict': verdict}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
