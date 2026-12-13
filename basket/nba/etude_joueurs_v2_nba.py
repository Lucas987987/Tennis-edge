#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_joueurs_v2_nba.py — paquet 913 (13/12/2026, Lucas : « il faut connaître toutes les performances de
tous les joueurs, sur toutes les caractéristiques possibles » ; « fais tout ce qui est possible »). Étude sportive
seulement : des feuilles de stats, des résultats et des rapports de blessures, rien d'autre.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Point de départ : l'étude 795 (basket/nba/etude_nba.py) prévoit 16 statistiques par joueur QUI JOUE ; c'est ce que le
site affiche aujourd'hui (« le tenant » : son candidat quand il a été retenu, sinon la moyenne de la saison). Son
candidat ne regarde que le passé du joueur (moyennes avec oubli) et, pour quelques stats, le rythme de son équipe.

Idée testée, une seule : un modèle « v2 » qui part du tenant et ajoute le contexte du match, connu AVANT le match.
  Caractéristiques (toutes calculées avec les seuls matchs antérieurs, mises à jour après chaque match) :
    - le passé récent du joueur : moyenne avec oubli rapide (demi-vie 3 matchs), son dernier match, titulaire au
      dernier match et part de matchs titulaire (demi-vie 5), jours depuis son dernier match, matchs de l'équipe
      manqués juste avant (retour de blessure), nouveau dans l'équipe (transfert) ;
    - les coéquipiers absents : minutes habituelles perdues (somme, sur les joueurs de l'équipe absents de la feuille,
      de leurs minutes avec oubli, demi-vie 5 matchs de l'équipe) et, stat par stat, la part de la production de
      l'équipe qui manque (même oubli) ;
    - l'adversaire : ce qu'il concède, stat par stat, par possession (oubli, demi-vie 20 matchs), rapporté à la ligue ;
    - le match : écart attendu du modèle d'équipe 795 (risque de match plié, minutes des titulaires), rythme attendu
      rapporté à la ligue, domicile, match la veille.
  Disponibilité : qui joue n'est pas connu avant le match ; l'étude prend les présents de la feuille (comme 795, qui
  juge les joueurs QUI JOUENT). Sur le site, les présents sont la rotation moins les absents du rapport officiel
  (« Out » : ne joue pas 99,9 % du temps, étude 795). Les incertains restent une limite connue.
  Modèle : minutes d'abord (régression linéaire sur ces caractéristiques), puis chaque statistique (régression
  linéaire ; les termes de contexte multiplient la valeur du tenant, plus l'écart des minutes v2 au tenant).
  Ajustement aux moindres ÉCARTS ABSOLUS (régression médiane, moindres carrés repondérés, 30 tours) puisque le
  jugement porte sur l'erreur absolue : la valeur v2 est une VALEUR CENTRALE (le réel la dépasse une fois sur deux),
  plus la moyenne ; la part des réels au-dessus du centre est donnée en information. Sans grille ni réglage.

Découpage (écrit avant) :
  APPRENDRE sur 2016-17 → 2019-20, 2021-22 → 2022-23 (2015-16 : amorçage ; 2020-21, saison à part : jamais apprise,
  donnée en information) ; JUGER UNE SEULE FOIS sur 2023-24 → 2025-26 ; 2026-27 (en cours) jamais jugée.
Seuils (comme 795) : au moins 1 000 cas ; erreur type calculée MATCH PAR MATCH (les joueurs d'un match ne sont pas
indépendants).

A. LES 16 STATISTIQUES. Pour chaque statistique, v2 contre le tenant, sur la période jugée :
   RETENU si ≥ 1 000 cas, gain d'erreur absolue moyenne ≥ 1 % ET gain > 3 erreurs types.
   Fourchettes v2 (à la 787 : quantiles des écarts par décile du centre, 10-90 et 25-75 %, apprises sur l'apprentissage),
   bonnes si couverture jugée dans 75-85 % et 45-55 %. Tables « au moins N » v2 (loi empirique 758/764, 20 tranches),
   calibrées si chaque tranche de 10 % d'au moins 200 questions est à 3 points au plus. Une statistique retenue
   n'affiche sa fourchette (sa table) que si elle est bonne (calibrée), comme aujourd'hui.

B. LES COMBINAISONS (nouvelles) : points + rebonds + passes, points + rebonds, points + passes, rebonds + passes,
   contres + interceptions. Centre = somme des centres affichés (v2 si retenu, sinon le tenant). Fourchettes et tables
   apprises et jugées comme en A. Information : erreur moyenne contre la somme des moyennes de saison.
   AFFICHÉE si la fourchette 80 % est bonne ; table affichée si calibrée.

C. DOUBLE-DOUBLE et TRIPLE-DOUBLE (nouveaux) : au moins 10 dans 2 (3) des 5 catégories points, rebonds, passes,
   interceptions, contres. Modèle : régression logistique sur les centres affichés (points, rebonds, passes,
   interceptions, contres, et les minimums deux à deux de points, rebonds, passes). Témoin : la part de double-doubles
   (triple-doubles) du joueur cette saison avant le match, lissée vers celle de la ligue (2 matchs fictifs).
   AFFICHÉ si, sur la période jugée : ≥ 1 000 cas, calibré (tranches de 10 % d'au moins 200 cas à 3 points au plus) ET
   log loss plus bas que le témoin de plus de 3 erreurs types.

JOURNAL (avant le jugement, sans regarder 2023-24 → 2025-26)
  - Essai de code sur 2015-16 → 2017-18, puis une validation interne DANS l'apprentissage (apprendre 2016-17 →
    2019-20, mesurer 2021-22 → 2022-23) : moindres carrés (gains de −0,4 à +4,5 %) contre moindres écarts absolus
    (gains de +1,5 à +12,5 %). L'ajustement aux écarts absolus a été choisi là, puis la règle figée et le jugement
    lancé une seule fois.
  - Après le jugement (rien recalculé ni réglé) : pour les petites statistiques (contres, lancers, tirs à 3), le réel
    tombe souvent PILE sur un entier ; la bonne lecture de la valeur centrale est « la moitié des matchs finissent en
    dessous » (jugé : 48 à 54 % en dessous selon la statistique), pas « dépassée une fois sur deux ». Le relancer
    redonne les mêmes chiffres : ce n'est pas un second jugement.
  - Relecture indépendante (après le jugement) : aucune fuite d'ordre ni d'alignement ; rappel que les présents de la
    feuille ne sont pas connus avant le match. D'où un CONTRÔLE, information seulement (aucun verdict ne change) : les
    mêmes coefficients, avec les présents « comme sur le site » = joueurs des 5 dernières feuilles de l'équipe moins
    les « Out » et « Doubtful » du rapport officiel du jour (« controle_comme_le_site »). Le plancher de 0,25 de la
    régression médiane la rend proche d'une régression de Huber pour les petits écarts (sans effet sur le verdict).

Sortie : basket/nba/etude_joueurs_v2_nba.json (réglages figés, coefficients, verdicts). Le site ne change que pour ce
qui est retenu ou affiché.

Usage : python basket/nba/etude_joueurs_v2_nba.py [dossier brut] [sortie json]
"""
import collections
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import etude_nba as E  # noqa: E402

PAQUET = 913
SORTIE = os.path.join(ICI, 'etude_joueurs_v2_nba.json')
APPRENDRE = (2016, 2017, 2018, 2019, 2021, 2022)
JUGER = (2023, 2024, 2025)
A_PART, EN_COURS = (2020,), 2026
MIN_CAS, SEUIL_Z, GAIN_MIN_PCT = 1000, 3.0, 1.0
S = E.S
NOMS = E.NOMS_STATS
IX = {n: k for k, n in enumerate(NOMS)}
DEC3, DEC5, DEC20, DEC_LIGUE = 0.5 ** (1 / 3), 0.5 ** (1 / 5), 0.5 ** (1 / 20), 0.5 ** (1 / 400)
COMBOS = {'pts_reb_pas': ('points', 'rebonds', 'passes'), 'pts_reb': ('points', 'rebonds'),
          'pts_pas': ('points', 'passes'), 'reb_pas': ('rebonds', 'passes'), 'con_int': ('contres', 'interceptions')}
CAT_DD = ('points', 'rebonds', 'passes', 'interceptions', 'contres')
NOMS_MIN = ('1', 'tenant', 'saison', 'recent3', 'dernier', 'titulaire_dernier', 'part_titulaire', 'min_perdues',
            'min_perdues_x_titulaire', 'ecart_abs', 'ecart_abs_x_titulaire', 'domicile', 'veille', 'veille_x_titulaire',
            'retour', 'retour_x_tenant', 'repos_4j', 'nouveau', 'nouveau_x_tenant')
NOMS_STAT = ('1', 'tenant', 'saison', 'recent3', 'dernier', 'x_minutes_v2', 'x_part_perdue', 'x_adversaire', 'x_rythme',
             'x_domicile', 'x_veille', 'x_ecart_abs', 'x_nouveau')


# ------------------------------------------------------------------------------------------------ caractéristiques
def vecteur(j):
    return np.array([j[c] for c in E.COL_STATS], dtype=float)


class Etat:
    """L'état « avant match » nécessaire aux caractéristiques v2 ; mis à jour APRÈS chaque match exploitable."""

    def __init__(self):
        self.J = {}                                   # pid → dict du joueur
        self.T = collections.defaultdict(dict)        # équipe → {pid: [minutes avec oubli, vecteur avec oubli]}
        self.nb_eq = collections.Counter()            # équipe → nombre de feuilles exploitables vues
        self.conc = {}                                # équipe → stats concédées par possession (oubli)
        self.ligue = None                             # stats d'une équipe par possession (oubli lent)
        self.rythme = 98.0

    def caracteristiques(self, m, camp, presents):
        """Pour chaque joueur présent (ids) de l'équipe `camp` du match m : dict de caractéristiques (ou absent si le
        joueur n'a aucun passé)."""
        code = m['dom'] if camp == 0 else m['ext']
        adv = m['ext'] if camp == 0 else m['dom']
        jour = dt.date.fromisoformat(m['jour'])
        T = self.T.get(code, {})
        pres = set(presents)
        tot = np.zeros(S)
        perdu = np.zeros(S)
        min_perdues = 0.0
        for q, (mn, v) in T.items():
            tot += v
            if q not in pres:
                perdu += v
                min_perdues += mn
        part = np.where(tot > 0, perdu / np.maximum(tot, 1e-9), 0.0)
        if self.ligue is not None and adv in self.conc:
            ratio = np.where(self.ligue > 0, self.conc[adv] / np.maximum(self.ligue, 1e-9), 1.0)
        else:
            ratio = np.ones(S)
        veille = m.get('veille_dom' if camp == 0 else 'veille_ext', 0)
        out = {}
        for pid in presents:
            e = self.J.get(pid)
            if e is None:
                continue
            nouveau = int(e['equipe'] != code)
            manques = 0 if nouveau else max(0, self.nb_eq[code] - e['dernier_eq'] - 1)
            out[pid] = {'dernier': e['dernier'], 'recent3': e['n3'] / max(e['w3'], 1e-9), 'tit_dernier': e['tit'],
                        'part_tit': e['ts'] / max(e['tw'], 1e-9), 'repos': min(10, (jour - e['jour']).days),
                        'retour': int(manques > 0), 'nouveau': nouveau, 'min_perdues': min_perdues,
                        'part_perdue': part, 'adversaire': ratio, 'domicile': int(camp == 0), 'veille': int(veille),
                        'dd_saison': (e['dd'], e['td'], e['ns']) if e['saison'] == m['saison'] else (0, 0, 0)}
        return out

    def maj(self, m):
        """Après le match : joueurs, équipes, concessions, ligue."""
        if not m.get('exploitable'):
            return
        jour = dt.date.fromisoformat(m['jour'])
        tot = {}
        for code in (m['dom'], m['ext']):
            self.nb_eq[code] += 1
            T = self.T[code]
            for q in list(T):
                T[q][0] *= DEC5
                T[q][1] = T[q][1] * DEC5
            tv = np.zeros(S)
            for j in m['joueurs'][code]:
                x = vecteur(j)
                tv += x
                if j[0] in T:
                    T[j[0]][0] += x[0]
                    T[j[0]][1] = T[j[0]][1] + x
                else:
                    T[j[0]] = [x[0], x.copy()]
                e = self.J.get(j[0])
                if e is None or e['saison'] != m['saison']:
                    base = e or {'n3': np.zeros(S), 'w3': 0.0, 'ts': 0.0, 'tw': 0.0}
                    e = self.J[j[0]] = dict(base, saison=m['saison'], dd=0, td=0, ns=0)
                c10 = sum(int(x[IX[c]] >= 10) for c in CAT_DD)
                e.update(dernier=x, tit=int(j[2]), jour=jour, equipe=code, dernier_eq=self.nb_eq[code] - 1,
                         n3=e['n3'] * DEC3 + x, w3=e['w3'] * DEC3 + 1.0, ts=e['ts'] * DEC5 + int(j[2]),
                         tw=e['tw'] * DEC5 + 1.0, dd=e['dd'] + int(c10 >= 2), td=e['td'] + int(c10 >= 3), ns=e['ns'] + 1)
            for q in [q for q, (mn, _) in T.items() if mn < 0.3]:
                del T[q]
            tot[code] = tv
        poss = max(float(m['poss']), 60.0)
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            c = tot[adv] / poss
            self.conc[code] = c if code not in self.conc else self.conc[code] * DEC20 + c * (1 - DEC20)
            self.ligue = c if self.ligue is None else self.ligue * DEC_LIGUE + c * (1 - DEC_LIGUE)
        self.rythme = self.rythme * DEC_LIGUE + float(m['rythme']) * (1 - DEC_LIGUE)


def passe_v2(M, P, mu, garder=None, presents=None):
    """Une passe chronologique : {(indice du match, pid): caractéristiques} pour les joueurs présents des feuilles
    exploitables (ou des seuls indices `garder`), plus l'écart attendu (vu de l'équipe du joueur) et le rythme relatif.
    `presents(i, code)` : la liste des présents à utiliser à la place de la feuille (contrôle « comme sur le site »)."""
    et = Etat()
    out = {}
    for i, m in enumerate(M):
        if m.get('exploitable') and (garder is None or i in garder):
            for camp, code in ((0, m['dom']), (1, m['ext'])):
                pres = presents(i, code) if presents else None
                if pres is None:
                    pres = [j[0] for j in m['joueurs'][code]]
                for pid, f in et.caracteristiques(m, camp, pres).items():
                    f['ecart'] = float(mu[i]) if camp == 0 else -float(mu[i])
                    f['rythme_rel'] = float(P['rythme'][i]) / et.rythme
                    out[(i, pid)] = f
        if not m.get('faux'):                      # un match à venir (feuille fictive) ne met rien à jour
            et.maj(m)
    return out


def matrices(C, F, tenant):
    """Aligne les caractéristiques sur les cas de 795 (C) → dict de tableaux (n lignes). Lignes sans caractéristiques :
    ok = False (n'arrive que si le joueur n'a pas de passé, ce que 795 écarte déjà)."""
    n = len(C['match'])
    Z = {k: np.zeros(n) for k in ('tit_dernier', 'part_tit', 'repos', 'retour', 'nouveau', 'min_perdues', 'domicile',
                                   'veille', 'ecart', 'rythme_rel', 'dd_n', 'td_n', 'ns')}
    for k in ('dernier', 'recent3', 'part_perdue', 'adversaire'):
        Z[k] = np.zeros((n, S))
    ok = np.zeros(n, dtype=bool)
    tem = C['temoin'].astype(float)
    for r in range(n):
        f = F.get((int(C['match'][r]), C['pid'][r]))
        if f is None:
            Z['dernier'][r] = Z['recent3'][r] = tem[r]
            Z['adversaire'][r] = 1.0
            Z['rythme_rel'][r] = 1.0
            continue
        ok[r] = True
        for k in ('dernier', 'recent3', 'part_perdue', 'adversaire'):
            Z[k][r] = f[k]
        for k in ('tit_dernier', 'part_tit', 'repos', 'retour', 'nouveau', 'min_perdues', 'domicile', 'veille', 'ecart',
                  'rythme_rel'):
            Z[k][r] = f[k]
        Z['dd_n'][r], Z['td_n'][r], Z['ns'][r] = f['dd_saison']
    Z['ok'] = ok
    Z['tenant'] = tenant
    Z['temoin'] = tem
    return Z


def x_minutes(Z):
    t0 = Z['tenant'][:, 0]
    tit = Z['part_tit']
    ea = np.abs(Z['ecart']) / 10.0
    mp = Z['min_perdues'] / 10.0
    return np.column_stack([np.ones(len(t0)), t0, Z['temoin'][:, 0], Z['recent3'][:, 0], Z['dernier'][:, 0],
                            Z['tit_dernier'], tit, mp, mp * tit, ea, ea * tit, Z['domicile'], Z['veille'],
                            Z['veille'] * tit, Z['retour'], Z['retour'] * t0, (Z['repos'] >= 4).astype(float),
                            Z['nouveau'], Z['nouveau'] * t0])


def x_stat(Z, s, minutes_v2):
    t = Z['tenant'][:, s]
    mf = minutes_v2 / np.maximum(Z['tenant'][:, 0], 1.0) - 1.0
    return np.column_stack([np.ones(len(t)), t, Z['temoin'][:, s], Z['recent3'][:, s], Z['dernier'][:, s], t * mf,
                            t * Z['part_perdue'][:, s], t * (Z['adversaire'][:, s] - 1.0), t * (Z['rythme_rel'] - 1.0),
                            t * Z['domicile'], t * Z['veille'], t * np.abs(Z['ecart']) / 10.0, t * Z['nouveau']])


def predire(Z, coefs):
    """Valeurs attendues v2 (n × 16) avec les coefficients figés {'minutes': […], stat: […]}."""
    out = np.zeros((len(Z['tenant']), S))
    out[:, 0] = np.maximum(0.0, x_minutes(Z) @ np.array(coefs['minutes']))
    for s in range(1, S):
        out[:, s] = np.maximum(0.0, x_stat(Z, s, out[:, 0]) @ np.array(coefs[NOMS[s]]))
    return out


# 924 : « Pourquoi cette projection ? » — la valeur v2 décomposée terme à terme (avant le plancher à 0)
GROUPES_MIN = {'forme': (0, 1, 2, 3, 4, 5, 6), 'absents': (7, 8), 'ecart': (9, 10), 'domicile': (11,), 'veille': (12, 13),
               'retour': (14, 15), 'repos': (16,), 'nouveau': (17, 18)}
GROUPES_STAT = {'forme': (0, 1, 2, 3, 4), 'temps_de_jeu': (5,), 'absents': (6,), 'adversaire': (7,), 'rythme': (8,),
                'domicile': (9,), 'veille': (10,), 'ecart': (11,), 'nouveau': (12,)}


def decomposer(Z, coefs, stats=('minutes', 'points', 'rebonds', 'passes', 't3_reussis')):
    """[{stat: {'saison': moyenne de la saison, 'forme': …, 'absents': …, …}}] par ligne : la somme des termes = la valeur
    v2 avant le plancher à 0 ; « forme » = habitude et forme récente, moins la moyenne de la saison."""
    out = [dict() for _ in range(len(Z['tenant']))]
    Xm = x_minutes(Z) * np.array(coefs['minutes'])[None, :]
    m2 = np.maximum(0.0, Xm.sum(1))
    for s in stats:
        k = IX[s]
        if s == 'minutes':
            T, G = Xm, GROUPES_MIN
        else:
            T, G = x_stat(Z, k, m2) * np.array(coefs[s])[None, :], GROUPES_STAT
        base = Z['temoin'][:, k]
        for r in range(len(base)):
            d = {'saison': round(float(base[r]), 2)}
            for g, cols in G.items():
                v = float(T[r, list(cols)].sum()) - (float(base[r]) if g == 'forme' else 0.0)
                if abs(v) >= 0.005:
                    d[g] = round(v, 2)
            out[r][s] = d
    return out


def moindres_carres(X, y, tours=30, plancher=0.25):
    """Régression médiane (moindres écarts absolus) par moindres carrés repondérés, départ aux moindres carrés."""
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    for _ in range(tours):
        w = 1.0 / np.maximum(np.abs(y - X @ b), plancher)
        Xw = X * w[:, None]
        b = np.linalg.solve(X.T @ Xw, Xw.T @ y)
    return b


def apprendre(Z, y, ou):
    coefs = {'minutes': moindres_carres(x_minutes(Z)[ou], y[ou, 0])}
    m2 = np.maximum(0.0, x_minutes(Z) @ coefs['minutes'])
    for s in range(1, S):
        coefs[NOMS[s]] = moindres_carres(x_stat(Z, s, m2)[ou], y[ou, s])
    return {k: [round(float(v), 6) for v in c] for k, c in coefs.items()}


# ------------------------------------------------------------------------------------------------ mesures
def gain_eam(ref, nouv, y, grappe):
    er, en = np.abs(ref - y), np.abs(nouv - y)
    g, e, z = E.gain_grappes(er - en, grappe)
    mr = float(er.mean())
    return {'n': int(len(y)), 'eam_tenant': round(mr, 3), 'eam_v2': round(float(en.mean()), 3),
            'gain_pct': round(100 * g / mr, 2) if mr else 0.0, 'z': round(z, 1),
            'biais_v2': round(float((nouv - y).mean()), 3), 'reel_au_dessus_v2_pct': round(100 * float((y > nouv).mean()), 1),
            'reel_au_dessous_v2_pct': round(100 * float((y < nouv).mean()), 1)}


def regression_logistique(X, y, iters=40, l2=1e-4):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = E.sig(X @ w)
        g = X.T @ (y - p) - l2 * w
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        pas = np.linalg.solve(H, g)
        w = w + pas
        if np.abs(pas).max() < 1e-8:
            break
    return w


def x_dd(centres):
    c = [centres[:, IX[k]] for k in CAT_DD]
    p, r, a = c[0], c[1], c[2]
    return np.column_stack([np.ones(len(p))] + c + [np.minimum(p, r), np.minimum(p, a), np.minimum(r, a)])


def temoin_dd(Z, quoi, base):
    k = Z['dd_n'] if quoi == 'dd' else Z['td_n']
    return (k + 2.0 * base) / (Z['ns'] + 2.0)


def juge_proba(p, y, grappe):
    cal, ok, pire = E.calibration(p, y)
    return {'n': int(len(y)), 'log_loss': round(float(E.log_loss(p, y).mean()), 5), 'annonce_moyen_pct':
            round(100 * float(np.mean(p)), 2), 'reel_pct': round(100 * float(np.mean(y)), 2), 'calibre': ok,
            'pire_ecart_tranche_pts': pire, 'calibration': cal}


# ------------------------------------------------------------------------------------------------ étude
def charger_tout(brut=E.BRUT):
    import modele_nba as V
    M, _ = E.charger(brut)
    r = V.MOTEUR_795
    P = E.possessions(M, r['ke'], r['kt'], r['r'], ('fixe', 2.5), r['kl'], r['depart'])
    with open(os.path.join(ICI, 'etude_nba.json'), encoding='utf-8') as f:
        J = json.load(f)
    rep = J['equipes']['candidat']['reglages']['repos_points']
    mu = E.ecart_attendu(P, rep, M)
    return M, P, mu, J['joueurs']


def tenant_de(C, J795):
    """Le tenant : le candidat 795 (réglages figés) et ce que le site affiche pour chaque statistique."""
    cand = E.previsions_joueurs(C, J795['reglages'])
    aff = np.array([J795['stats'][n].get('centre_a_afficher') == 'candidat' for n in NOMS])
    tem = C['temoin'].astype(float)
    return cand, np.where(aff[None, :], cand, tem), aff


def etude(brut=E.BRUT, journal=print):
    t0 = time.time()
    M, P, mu, J795 = charger_tout(brut)
    C = E.passe_joueurs(M, P)
    cand, affiche, aff = tenant_de(C, J795)
    F = passe_v2(M, P, mu)
    Z = matrices(C, F, cand)
    journal(f'{len(C["match"])} cas, caractéristiques en {time.time() - t0:.0f} s')
    y = C['y'].astype(float)
    sa = C['saison']
    app = np.isin(sa, APPRENDRE) & Z['ok']
    jg = np.isin(sa, JUGER) & Z['ok']
    ap = np.isin(sa, A_PART) & Z['ok']
    enc = (sa == EN_COURS) & Z['ok']
    coefs = apprendre(Z, y, app)
    v2 = predire(Z, coefs)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('JOURNAL')[0].rstrip(),
           'journal': 'JOURNAL' + __doc__.split('JOURNAL', 1)[1].split('Sortie :')[0].rstrip(),
           'decoupage': {'apprendre': list(APPRENDRE), 'juger': list(JUGER), 'a_part_info': list(A_PART),
                         'en_cours_jamais_jugee': EN_COURS},
           'cas': {'apprentissage': int(app.sum()), 'juges': int(jg.sum()), 'a_part': int(ap.sum()),
                   'en_cours': int(enc.sum())},
           'caracteristiques': {'minutes': list(NOMS_MIN), 'stat': list(NOMS_STAT)}, 'coefficients': coefs,
           'stats': {}}
    centre_aff = affiche.copy()
    for s, nom in enumerate(NOMS):
        b = {'tenant': 'candidat_795' if aff[s] else 'moyenne_saison', 'juge': gain_eam(affiche[jg, s], v2[jg, s], y[jg, s], C['match'][jg]),
             'info_2020_21': gain_eam(affiche[ap, s], v2[ap, s], y[ap, s], C['match'][ap]),
             'info_2026_27_jamais_jugee': gain_eam(affiche[enc, s], v2[enc, s], y[enc, s], C['match'][enc]) if enc.any() else None}
        jj = b['juge']
        b['retenu'] = bool(jj['n'] >= MIN_CAS and jj['gain_pct'] >= GAIN_MIN_PCT and jj['z'] > SEUIL_Z)
        Fq = E.apprendre_fourchettes(v2[app, s], y[app, s])
        T = E.apprendre_table(v2[app, s], y[app, s])
        b['fourchettes'], b['table'] = Fq, T
        b['fourchettes_jugees'] = E.couverture(Fq, v2[jg, s], y[jg, s])
        b['table_jugee'] = {k: v for k, v in E.juger_table(T, v2[jg, s], y[jg, s], nom in E.LARGES).items()}
        if b['retenu']:
            centre_aff[:, s] = v2[:, s]
        res['stats'][nom] = b
        journal(f"{nom:14s} EAM {jj['eam_tenant']} → {jj['eam_v2']} ({jj['gain_pct']:+.2f} %, z {jj['z']}) "
                f"{'RETENU' if b['retenu'] else '—'} · couv. {b['fourchettes_jugees']['couverture_80']} % · table "
                f"{'ok' if b['table_jugee']['calibree'] else 'non'} ({b['table_jugee']['pire_ecart_tranche_pts']})")
    # B. combinaisons
    res['combinaisons'] = {}
    for cle, parts in COMBOS.items():
        ks = [IX[p] for p in parts]
        c = centre_aff[:, ks].sum(axis=1)
        yy = y[:, ks].sum(axis=1)
        tm = Z['temoin'][:, ks].sum(axis=1)
        Fq = E.apprendre_fourchettes(c[app], yy[app])
        T = E.apprendre_table(c[app], yy[app])
        fj = E.couverture(Fq, c[jg], yy[jg])
        tj = E.juger_table(T, c[jg], yy[jg], True)
        b = {'parts': list(parts), 'fourchettes': Fq, 'table': T, 'fourchettes_jugees': fj, 'table_jugee': tj,
             'info_contre_moyennes_saison': gain_eam(tm[jg], c[jg], yy[jg], C['match'][jg]),
             'affichee': bool(fj['n'] >= MIN_CAS and fj['bonne_80'])}
        res['combinaisons'][cle] = b
        journal(f"combinaison {cle:12s} couv. {fj['couverture_80']} / {fj['couverture_50']} % · table "
                f"{'ok' if tj['calibree'] else 'non'} ({tj['pire_ecart_tranche_pts']}) · {'AFFICHÉE' if b['affichee'] else '—'}")
    # C. double-double / triple-double
    res['doubles'] = {}
    c10 = sum((y[:, IX[k]] >= 10).astype(int) for k in CAT_DD)
    X = x_dd(centre_aff)
    for quoi, seuil in (('dd', 2), ('td', 3)):
        yy = (c10 >= seuil).astype(float)
        base = float(yy[app].mean())
        w = regression_logistique(X[app], yy[app])
        p = E.sig(X @ w)
        tm = temoin_dd(Z, quoi, base)
        d = E.log_loss(tm[jg], yy[jg]) - E.log_loss(p[jg], yy[jg])
        g, e, z = E.gain_grappes(d, C['match'][jg])
        jm, jt = juge_proba(p[jg], yy[jg], C['match'][jg]), juge_proba(tm[jg], yy[jg], C['match'][jg])
        b = {'coefficients': [round(float(v), 6) for v in w], 'part_ligue_apprentissage': round(base, 5),
             'juge_modele': jm, 'juge_temoin': jt, 'gain_log_loss': round(g, 6), 'z': round(z, 1),
             'affiche': bool(jm['n'] >= MIN_CAS and jm['calibre'] and z > SEUIL_Z)}
        if enc.any():
            b['info_2026_27_jamais_jugee'] = juge_proba(p[enc], yy[enc], C['match'][enc])
        res['doubles'][quoi] = b
        journal(f"{quoi} : log loss {jt['log_loss']} → {jm['log_loss']} (z {b['z']}) · calibré {jm['calibre']} "
                f"({jm['pire_ecart_tranche_pts']}) · {'AFFICHÉ' if b['affiche'] else '—'}")
    res['controle_comme_le_site'] = controle_comme_le_site(M, P, mu, C, cand, affiche, coefs, y)
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def controle_comme_le_site(M, P, mu, C, cand, affiche, coefs, y, blessures=E.BLESSURES):
    """Information (après le jugement) : gain jugé avec les présents « comme sur le site » (5 dernières feuilles de
    l'équipe moins les Out / Doubtful du rapport officiel du jour), sur les matchs jugés qui ont un rapport."""
    import fantome_nba as F
    R = F.charger_rapports(blessures, M, '2099-01-01')
    if not R:
        return None
    cle, derniers, rot = {}, collections.defaultdict(list), {}
    for i, m in enumerate(M):
        if not m.get('exploitable'):
            continue
        for code in (m['dom'], m['ext']):
            rot[(i, code)] = {p for L in derniers[code][-5:] for p in L}
            derniers[code].append([j[0] for j in m['joueurs'][code]])
            for j in m['joueurs'][code]:
                cle[(code, E.cle_nom(j[1]))] = j[0]
    nb = collections.Counter()

    def presents(i, code):
        m = M[i]
        if m['saison'] not in JUGER or not R.get(m['jour']):
            return None
        lig = [x for x in R[m['jour']].get('lignes') or [] if x[0] == m['jour'] and x[1] == code]
        if not lig:
            nb['equipe_absente_du_rapport'] += 1
            return None
        hors = {cle.get((code, x[3])) for x in lig if x[4] in ('Out', 'Doubtful')}
        nb['equipes_avec_rapport'] += 1
        return [q for q in rot.get((i, code), ()) if q not in hors]

    Fp = passe_v2(M, P, mu, presents=presents)
    Zp = matrices(C, Fp, cand)
    ok = np.isin(C['saison'], JUGER) & Zp['ok'] & np.array([M[int(C['match'][r])]['jour'] in R for r in range(len(C['match']))])
    vp = predire(Zp, coefs)
    out = {'cas': int(ok.sum()), 'equipes': dict(nb), 'stats': {}}
    for s, nom in enumerate(NOMS):
        g = gain_eam(affiche[ok, s], vp[ok, s], y[ok, s], C['match'][ok])
        out['stats'][nom] = {'gain_pct': g['gain_pct'], 'z': g['z'], 'eam_tenant': g['eam_tenant'], 'eam_v2': g['eam_v2']}
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    brut = argv[0] if argv else E.BRUT
    sortie = argv[1] if len(argv) > 1 else SORTIE
    res = etude(brut)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{sortie} : {os.path.getsize(sortie) // 1024} Ko, {res["temps_s"]} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
