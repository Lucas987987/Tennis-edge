#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/etude_nba_vivant.py — paquet 797 (08/12/2026, Lucas : « Recalibre. […] L'avantage du terrain a baissé :
utilise cette information, que l'algo soit VIVANT et bouge avec ce qui se passe. Ne publie rien sur le site. »).
Étude privée : rien n'est branché, rien n'est publié. Étude sportive seulement : des résultats de matchs, des
feuilles de stats et des rapports de blessures, rien d'autre.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
POINT DE DÉPART ET HONNÊTETÉ. Le paquet 795 a jugé une fois 2021-22 → 2025-26 : son modèle par possessions bat l'Elo
(0,6200 contre 0,6264, 3,95 erreurs types) mais n'est pas calibré (pire tranche 5,2 points), et on y a VU que
l'avantage du terrain a baissé (58,0 % de victoires à domicile en 2015-2020, 55,5 % en 2021-2026). Les idées de ce
paquet viennent donc en partie de cette période. Le jugement d'ici sur 2021-22 → 2025-26 est un SECOND REGARD sur une
période déjà vue : il vaut moins qu'un premier. La seule preuve neuve sera le suivi « fantôme » de 2026-27 (bas de
cette règle). Pour limiter le biais : (1) tout est choisi sur 2015-16 → 2020-21 seulement ; (2) rien de ce qui est
« vivant » n'est réglé sur la période jugée : chaque coefficient est appris au fil de l'eau, sur le passé seul.

AU FIL DE L'EAU. Partout, chaque prévision ne voit que les matchs d'avant. Les notes, l'avantage du terrain et les
coefficients de l'écart et du total sont mis à jour après chaque match ; la pente du % est réapprise chaque jour sur
tous les matchs passés. Le calcul est celui du module de production basket/nba/modele_nba.py (le même code).

DÉCOUPAGE.
  - 2015-16 : amorçage, jamais dans une mesure ;
  - DÉVELOPPEMENT : mesures sur 2016-17 → 2020-21 (le mode --developpement ne charge AUCUN match après 2020-21) ;
  - JUGEMENT, UNE SEULE FOIS : 2021-22 → 2025-26 (second regard, voir plus haut) ;
  - 2026-27 (en cours, jamais jugée) : en information seulement.
  Saison régulière, play-in et phases finales sont jugés ensemble ; le détail est donné en information.
Tri des données : celui du 795 (30 franchises, feuilles « exploitables », bulle d'Orlando = terrain neutre).

RÉFÉRENCES (figées, reprises du 795 sans rien régler de nouveau ; leurs réglages ont été appris sur 2016-17 → 2019-20,
elles sont donc avantagées sur le développement, ce qui joue CONTRE les familles nouvelles) :
  - témoin Elo (K 20, terrain 60, retour 0,6 ; droite d'écart 0,04002 × différence + 0,3063 ; total = moyenne des
    totaux des deux équipes cette saison) ;
  - « 795 figé » : possessions (0,03 / 0,05 / 0,65), terrain fixe 2,5, repos −1,79 / +2,33, pente 0,13891, total + 1,63.

FAMILLES (six, dans cet ordre, fixées à l'avance). Chaque étape s'ajoute au modèle gardé jusque-là.
  F1. TERRAIN VIVANT — a) ligue : l'avantage du terrain du moteur est suivi en continu (gain constant sur l'écart
      réel moins l'écart prévu ; grille du gain : 0,002 / 0,005 / 0,01 / 0,02). b) par équipe (étape 7) : moyenne avec
      oubli, par équipe, de (écart réel − écart prévu) à domicile moins la même à l'extérieur, entrée comme une
      colonne de l'étage 1 dont le coefficient (le rétrécissement) est appris ; grille du gain : 0,02 / 0,05.
  F2. PENTE VIVANTE — P(domicile) = logistique(pente × écart attendu), pente réapprise chaque jour sur le passé, avec
      oubli (grille de la demi-vie, en matchs : 615 / 1230 / 2460 / 4920 / sans oubli). Pas d'ordonnée : le terrain
      vit dans l'écart attendu.
  F6. ÉCART ET TOTAL VIVANTS (« étage 1 ») — l'écart attendu devient une combinaison apprise en continu (moindres
      carrés avec oubli, même grille de demi-vie) des colonnes : terrain (son coefficient est l'avantage du terrain
      courant, en points), force (différence des notes sur terrain neutre), match la veille pour chacun. Le total
      attendu devient de même une combinaison de (1, total du moteur, phases finales) — le 795 surestimait le total
      des phases finales. Le total est gardé à part, sur son erreur absolue moyenne contre le total du 795 figé.
  F5. EMPILEMENT — on ajoute la différence d'un Elo « à l'écart » (K 8, terrain 60, retour 0,6 : réglages du 795).
  F4. CALENDRIER — a) repos et voyages : différence de jours de repos (plafonnés à 4), troisième match en quatre soirs,
      milliers de km depuis le match précédent (plafonnés à 4) ; b) phase de la saison : force × début de saison
      (les 20 premiers matchs), terrain et force en phases finales, équipe déjà éliminée, équipe au rang acquis
      (d'après les seules victoires, à partir de 60 % de la saison régulière).
  F3. QUI JOUE — d'après le rapport officiel d'avant-match (Out et Doubtful = absent, Questionable = moitié ; poids
      fixés à l'avance ; seulement si le rapport précède le coup d'envoi et si les deux équipes l'ont transmis, sinon
      AUCUNE correction mais le match reste jugé). Valeur d'un absent = ses minutes moyennes sur les 10 derniers
      matchs de l'équipe (0 pour un absent de longue date : il est déjà dans les notes), seules ou multipliées par
      son impact : production (« score de jeu » par minute, rappelé vers la ligue) et plus-minus par minute relatif
      à son équipe (fortement rétréci). Ces valeurs sont des colonnes de l'étage 1 : leurs coefficients partent de 0
      et sont appris au fil de l'eau à partir de 2021-22 (pas de rapports avant). Le développement ne peut donc pas
      juger cette famille ; il choisit seulement la définition de la valeur (minutes / + production / + plus-minus)
      avec un « oracle » : les joueurs de la rotation qui n'ont pas joué, connus APRÈS le match (jamais utilisé
      ailleurs). C'est aussi un second regard : le 795 a déjà vu 2,53 et 3,86 erreurs types sur 2023-24 → 2025-26.
  Ordre des étapes : 1 = F1a, 2 = F2, 3 = F6, 4 = F5, 5 = F4a, 6 = F4b, 7 = F1b, 8 = F3.

DÉVELOPPEMENT (2016-17 → 2020-21). À chaque étape : la valeur de grille au meilleur log loss, puis l'étape est
GARDÉE si elle baisse le log loss du modèle gardé jusque-là d'au moins 1 erreur type (calculée match par match).
Si l'étape 3 n'est pas gardée, les étapes 4 à 8 sont quand même essayées avec l'étage 1 (elles en ont besoin) et
l'entraînent avec elles si elles passent. Le total vivant est gardé si son erreur absolue moyenne bat celle du total
du 795 figé d'au moins 1 erreur type. Le modèle gardé à la fin du développement est le CANDIDAT « vivant » ; ses
réglages sont recopiés dans modele_nba.py et ne bougent plus. Aucun rattrapage si le candidat n'est pas calibré sur
le développement : on le dit.

JUGEMENT (2021-22 → 2025-26, une seule fois, second regard). Seuils : au moins 1 000 matchs ; un gain compte s'il
dépasse 3 erreurs types (match par match). Mesures : log loss, % de vainqueurs trouvés, calibration par tranches de
10 %, erreur de calibration moyenne pondérée, erreur absolue moyenne de l'écart et du total.
  J1. Le candidat « vivant » est RETENU si : ≥ 1 000 matchs, (log loss Elo − log loss candidat) > 3 erreurs types, ET
      calibré : dans chaque tranche de 10 % d'au moins 200 matchs, |% annoncé moyen − fréquence réelle| ≤ 3 points.
  J2. Absences : le candidat « vivant + absences » remplace le candidat s'il le bat de plus de 3 erreurs types sur
      toute la période jugée (tous les matchs, avec ou sans rapport) et s'il remplit lui aussi J1.
  J3. Par famille : le gain de chaque étape sur la période jugée (telle que construite au développement, y compris
      les étapes non gardées) est donné avec ses erreurs types ; « confirmée » au-dessus de 3. Une étape gardée
      au développement mais non confirmée reste dans le candidat (c'est le candidat entier qui est jugé en J1).
  En information : contre le 795 figé, saison régulière et phases finales à part, saison par saison, 2026-27.

FANTÔME 2026-27 (avant toute publication du %). Le % du modèle retenu est calculé et figé avant chaque match, jamais
affiché ; la règle de publication (au moins 1 000 matchs suivis) est écrite dans modele_nba.py (FANTOME_NBA_*,
bilan_fantome_nba). Les 340 matchs déjà joués de 2026-27 sont rejoués ici en information : ils ne comptent pas.

JOURNAL (ajouté après coup ; tout ce qui a changé depuis la règle est écrit ici)
  1. Premier passage de développement (--developpement : aucun match après 2020-21 chargé), règle appliquée telle
     quelle : AUCUNE étape gardée (étape 1 : −0,00043, z −0,99 ; 2 : −0,00017, z −0,34 ; 3 : −0,00020, z −0,55 ;
     4 : +0,00009 ; 5 : −0,00036 ; 6 : +0,00047 ; 7 : +0,00035 ; toutes sous 1 erreur type). Le candidat aurait été
     le 795 figé lui-même.
  2. DÉFAUT DE LA RÈGLE, corrigé AVANT tout jugement (aucun match de 2021-22 ou après n'a été chargé ni regardé
     entre-temps) : sur le développement, le 795 figé est jugé sur les saisons mêmes où ses constantes ont été
     apprises (terrain 2,5, repos, pente : 2016-17 → 2019-20). Un paramètre vivant, qui n'apprend que sur le passé, ne
     peut pas battre une constante ajustée après coup sur la même période ; il peut seulement faire aussi bien, et
     c'est ce qu'on voit (pertes de 0,0002 à 0,0004, moins d'une erreur type). Exiger « + 1 erreur type contre le 795
     figé » revenait donc à refuser d'avance ce que Lucas demande (un algo vivant). CORRECTION, la seule :
       - les étapes 1 à 3 (terrain vivant de la ligue, pente vivante, écart vivant) sont STRUCTURELLES : elles sont
         prises d'office, le développement ne choisit que leur valeur de grille, l'une après l'autre ; leur écart
         au 795 figé est donné pour information ; leur vraie épreuve est le jugement (J1, et J3 contre le 795 figé) ;
       - les étapes 4 à 7 gardent le critère écrit (+ 1 erreur type), mais contre le modèle vivant gardé
         jusque-là (comparaison loyale : les deux n'apprennent que sur le passé) ;
       - rien d'autre ne change (grilles, ordre, étape 8, total, jugement, seuils).
  3. Second passage de développement (toujours rien après 2020-21) : étape 1 → gain 0,002 ; étape 2 → demi-vie 615 ;
     étape 3 → « sans oubli », à 0,00004 de la demi-vie 4920 et 0,00008 de 2460 (du bruit). Un étage 1 sans oubli
     n'est plus vraiment vivant : en 2026 il ferait la moyenne de onze saisons. Or sur 2016-17 → 2020-21 l'avantage
     du terrain n'a presque pas bougé : le développement ne PEUT PAS départager les mémoires, il ne voit que du bruit.
     SECONDE (et dernière) CORRECTION, avant tout jugement, pour les grilles des étapes structurelles 1 à 3
     seulement : parmi les valeurs que la meilleure ne bat pas d'au moins 1 erreur type (comparaison match par
     match), on prend LA PLUS VIVANTE (le gain le plus grand, la demi-vie la plus courte). C'est la demande de Lucas
     (« que l'algo soit vivant ») traduite en règle de départage, et c'est là qu'entre, ouvertement, l'information
     vue au 795 (le terrain a baissé) : dans le choix d'une mémoire courte, pas dans un réglage sur la période jugée.
  4. Troisième passage de développement (rien après 2020-21) : étape 1 → gain 0,002 (0,005 est battu de plus d'une
     erreur type) ; étape 2 → demi-vie 615 ; étape 3 → demi-vie 1230 ; étape 4 (Elo à l'écart) gardée (z 1,05) ;
     étape 5 (repos, voyages) non gardée (z −0,86) ; étape 6 (phase) non gardée (z 0,80) ; étape 7 (terrain par
     équipe, gain 0,05) gardée (z 1,79) ; étape 8 : valeur « minutes + production + plus-minus » ; total vivant gardé
     (demi-vie 1230, z 1,32). Candidat calibré sur le développement (pire tranche 2,7 points). Réglages recopiés
     dans modele_nba.py (REGLAGES, REGLAGES_AVEC_ABSENCES) ; le script refuse de juger s'ils diffèrent.
  5. Avant le jugement, un seul contrôle sur les saisons jugées, sans aucune mesure de réussite : le nombre de matchs
     avec un rapport arrivé à temps par saison (1213 à 1238 sur ≈ 1320) et le bon déroulement du calcul.
  6. Le jugement a été lancé UNE fois. Verdict : AUCUN modèle retenu. Le « vivant » bat l'Elo (4,63 erreurs types) et
     divise presque par deux le défaut de calibration du 795 (erreur moyenne 1,58 point contre 2,50), mais sa tranche
     80-90 % est à 4,0 points (84,0 annoncé, 80,0 réel) : pas calibré au sens de la règle. Les absences apportent
     0,0045 de log loss (2,00 erreurs types : sous le seuil) et leur pire tranche est à 3,1 points.
  7. Diagnostic fait APRÈS le jugement (information : rien n'a été réglé ni rejugé) : les coefficients des absences
     partent de 0 et, les tout premiers jours de rapports, ils sont instables (le 22/10/2021, un % annoncé à 0,0 pour
     une équipe qui a gagné : ce seul match coûte 0,0016 de log loss moyen, un tiers du gain). C'est un défaut de
     démarrage de ma construction, sans effet sur l'état d'aujourd'hui (ces matchs ne pèsent plus rien), mais le
     verdict reste celui du jugement. Le fichier donne, en information, le gain hors 2021-22.
  8. Relancer le script redonne les mêmes chiffres : ce n'est pas un second jugement. Après le jugement, seuls ont
     été ajoutés ce journal, les blocs d'information « info_absences_hors_2021_22_apres_coup » et le fantôme rejoué
     du candidat avec absences ; aucun calcul jugé n'a changé.

Usage : python basket/nba/etude_nba_vivant.py [--developpement] [dossier brut] [dossier blessures] [sortie json]
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import etude_nba as E  # noqa: E402
import modele_nba as V  # noqa: E402

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, 'etude_nba_vivant.json')
PAQUET = 797

AMORCAGE = 2015
DEVELOPPEMENT = (2016, 2017, 2018, 2019, 2020)
JUGEMENT = (2021, 2022, 2023, 2024, 2025)
EN_COURS = 2026
MIN_CAS = 1000
SEUIL_Z = 3.0
SEUIL_Z_DEV = 1.0

GAINS_TERRAIN = (0.002, 0.005, 0.01, 0.02)
DEMI_VIES = (615, 1230, 2460, 4920, None)                    # None : sans oubli
GAINS_TERRAIN_EQUIPE = (0.02, 0.05)
VALEURS_ABSENTS = ('minutes', 'production', 'plus_minus')

ELO_795 = {'K': 20, 'H': 60, 'r': 0.6}
DROITE_ELO_795 = (0.04002, 0.3063)


# ================================================================================================ outils
def references(M):
    """Témoin Elo et « 795 figé », rejoués tels quels (aucun réglage nouveau)."""
    pe, de = E.elo(M, **ELO_795)
    tt = E.total_temoin(M)
    P = E.possessions(M, V.FIGE_795['ke'], V.FIGE_795['kt'], V.FIGE_795['r'], V.FIGE_795['terrain_moteur'])
    mu = E.ecart_attendu(P, V.FIGE_795['repos_fixe'], M)
    tot = P['rythme'] * (P['eff_dom'] + P['eff_ext']) / 100.0 + V.FIGE_795['total'][1]
    return {'elo': {'p': pe, 'mu': DROITE_ELO_795[0] * de + DROITE_ELO_795[1], 'total': tt},
            'fige_795': {'p': E.sig(V.FIGE_795['pente'][1] * mu), 'mu': mu, 'total': tot}}


def mesures(X, s, y, ecart, total, detail=True):
    """Mesures d'un modèle (X = {'p', 'mu', 'total'}) sur le masque s."""
    m = E.mesures_equipes(X['p'][s], X['mu'][s], X['total'][s], y[s], ecart[s], total[s])
    n = max(m['n'], 1)
    m['erreur_calibration_moyenne_pts'] = round(sum(t['n'] * abs(t['annonce'] - t['reel']) for t in m['calibration']) / n, 2)
    for t in m['calibration']:                                  # bruit attendu de la tranche (1 erreur type), pour lire l'écart
        f = t['reel'] / 100.0
        t['bruit_pts'] = round(100 * (max(f * (1 - f), 1e-9) / t['n']) ** 0.5, 1)
    if not detail:
        m.pop('calibration')
    return m


def gain(a, b, s, y):
    """Gain de log loss de b sur a (positif : b est meilleur), match par match."""
    g, e, z = E.gain_z(E.log_loss(a['p'][s], y[s]) - E.log_loss(b['p'][s], y[s]))
    return {'gain': round(g, 5), 'erreur_type': round(e, 5), 'z': round(z, 2)}


def gain_eam(a, b, s, vrai):
    g, e, z = E.gain_z(np.abs(a[s] - vrai[s]) - np.abs(b[s] - vrai[s]))
    return {'gain': round(g, 3), 'erreur_type': round(e, 3), 'z': round(z, 2)}


def cle(reg):
    return json.dumps(reg, sort_keys=True, default=list)


class Rejeux:
    """Rejoue un réglage une seule fois (mémoire par réglage)."""

    def __init__(self, M, rapports=None):
        self.M, self.rapports, self.memo, self.etats = M, rapports, {}, {}

    def __call__(self, reg):
        k = cle(reg)
        if k not in self.memo:
            self.memo[k], self.etats[k] = V.rejouer(self.M, self.rapports, reg)
        return self.memo[k]


def avec_colonnes(reg, cols, demi_vie, **plus):
    """Réglage + colonnes d'étage 1 (l'étage 1 est créé sur la base s'il n'existe pas encore)."""
    e1 = dict(reg['etage1']) if reg.get('etage1') else {'demi_vie': demi_vie, 'colonnes': list(V.BASE)}
    e1['colonnes'] = list(e1['colonnes']) + [c for c in cols if c not in e1['colonnes']]
    e1.update(plus)
    return dict(reg, etage1=e1)


# ================================================================================================ développement
def developpement(M, journal=print):
    """L'échelle des familles sur 2016-17 → 2020-21. Rend (bilan, réglages du candidat, réglages avec absences, etapes)."""
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    ecart = np.array([m['pd'] - m['pe'] for m in M], dtype=float)
    total = np.array([m['pd'] + m['pe'] for m in M], dtype=float)
    s = E.masque(M, DEVELOPPEMENT)
    J = Rejeux(M)
    ref = references(M)
    ll = lambda X: float(E.log_loss(X['p'][s], y[s]).mean())
    garde = V.reglages()
    etapes, demi_vie_e1 = [], None

    def etape(nom, famille, options, structurelle=False):
        nonlocal garde
        essais = [(ll(J(r)), lib, r) for lib, r in options]
        ordre = [lib for _, lib, _ in essais]                    # du plus vivant au moins vivant (étapes structurelles)
        essais.sort(key=lambda t: t[0])
        _, lib, r = essais[0]
        if structurelle:                                         # journal, point 3 : la plus vivante à moins de 1 erreur type
            proches = {l: gain(J(rr), J(r), s, y)['z'] < SEUIL_Z_DEV for _, l, rr in essais}
            lib = next(l for l in ordre if proches[l])
            r = next(rr for _, l, rr in essais if l == lib)
        g = gain(J(garde), J(r), s, y)
        ok = bool(structurelle or (g['gain'] > 0 and g['z'] >= SEUIL_Z_DEV))      # journal, point 2
        etapes.append({'etape': len(etapes) + 1, 'famille': famille, 'nom': nom, 'choix': lib, 'structurelle': structurelle,
                        'grille': {str(l): round(v, 5) for v, l, _ in essais}, 'log_loss_avant': round(ll(J(garde)), 5),
                        'log_loss_avec': round(ll(J(r)), 5), **g, 'gardee': ok, 'avant': garde, 'avec': r})
        journal(f"  étape {len(etapes)} {nom} : choix {lib}, gain {g['gain']:+.5f} (z {g['z']:+.2f}) → "
                f"{'structurelle' if structurelle else ('gardée' if ok else 'non gardée')}")
        if ok:
            garde = r
        return r

    etape('terrain vivant (ligue)', 'F1', [(g, dict(garde, terrain_moteur=('suivi', g))) for g in reversed(GAINS_TERRAIN)], True)
    etape('pente vivante', 'F2', [(h or 'sans oubli', dict(garde, pente=('vivante', h))) for h in DEMI_VIES], True)
    r3 = etape('écart vivant (étage 1)', 'F6', [(h or 'sans oubli', dict(garde, etage1={'demi_vie': h, 'colonnes': list(V.BASE)}))
                                                 for h in DEMI_VIES], True)
    base_vivante = garde
    demi_vie_e1 = r3['etage1']['demi_vie']
    etape('empilement : Elo à l\'écart', 'F5', [('elo', avec_colonnes(garde, V.ELO, demi_vie_e1))])
    etape('repos et voyages', 'F4', [('repos', avec_colonnes(garde, V.REPOS, demi_vie_e1))])
    etape('phase de la saison', 'F4', [('phase', avec_colonnes(garde, V.PHASE, demi_vie_e1))])
    etape('terrain par équipe', 'F1', [(g, avec_colonnes(garde, V.TERRAIN_EQUIPE, demi_vie_e1, gain_terrain_equipe=g))
                                        for g in GAINS_TERRAIN_EQUIPE])
    candidat = garde
    # F3 : l'oracle choisit seulement la définition de la valeur d'un absent
    essais = []
    for d in VALEURS_ABSENTS:
        r = dict(avec_colonnes(candidat, V.ABSENCES[d], demi_vie_e1), absences='oracle')
        essais.append((ll(J(r)), d, r))
    essais.sort(key=lambda t: t[0])
    _, d, r = essais[0]
    g = gain(J(candidat), J(r), s, y)
    avec_abs = dict(r, absences='rapport')
    etapes.append({'etape': 8, 'famille': 'F3', 'nom': 'qui joue (ORACLE : choix de la valeur seulement)', 'choix': d,
                    'grille': {l: round(v, 5) for v, l, _ in essais}, 'log_loss_avant': round(ll(J(candidat)), 5),
                    'log_loss_avec': round(essais[0][0], 5), **g, 'gardee': None, 'avant': candidat, 'avec': avec_abs})
    journal(f"  étape 8 qui joue (oracle) : valeur « {d} », gain d'oracle {g['gain']:+.5f} (z {g['z']:+.2f}) — ne prouve rien")
    # total vivant
    base_t = J(candidat)
    essais = []
    for h in DEMI_VIES:
        X = J(dict(candidat, total=('vivant', h)))
        essais.append((float(np.abs(X['total'][s] - total[s]).mean()), h, X))
    essais.sort(key=lambda t: t[0])
    _, ht, Xt = essais[0]
    gt = gain_eam(ref['fige_795']['total'], Xt['total'], s, total)
    total_garde = bool(gt['gain'] > 0 and gt['z'] >= SEUIL_Z_DEV)
    bilan_total = {'choix_demi_vie': ht or 'sans oubli', 'grille_eam': {str(h or 'sans oubli'): round(v, 3) for v, h, _ in essais},
                   'eam_795_fige': round(float(np.abs(ref['fige_795']['total'][s] - total[s]).mean()), 3),
                   'gain_eam_sur_795': gt, 'garde': total_garde}
    journal(f"  total vivant : demi-vie {ht}, gain d'EAM {gt['gain']:+.3f} (z {gt['z']:+.2f}) → {'gardé' if total_garde else 'non gardé'}")
    if total_garde:
        candidat = dict(candidat, total=('vivant', ht))
        avec_abs = dict(avec_abs, total=('vivant', ht))
    C = J(candidat)
    bilan = {'saisons_mesurees': list(DEVELOPPEMENT), 'n': int(s.sum()),
             'etapes': [{k: v for k, v in m.items() if k not in ('avant', 'avec')} for m in etapes],
             'total': bilan_total,
             'elo': mesures(ref['elo'], s, y, ecart, total, False), 'fige_795': mesures(ref['fige_795'], s, y, ecart, total),
             'candidat': mesures(C, s, y, ecart, total),
             'base_vivante_apres_etape_3': mesures(J(base_vivante), s, y, ecart, total, False),
             'gain_base_vivante_sur_795_fige_info': gain(ref['fige_795'], J(base_vivante), s, y),
             'gain_candidat_sur_elo': gain(ref['elo'], C, s, y), 'gain_candidat_sur_795_fige': gain(ref['fige_795'], C, s, y),
             'reglages_candidat': candidat, 'reglages_avec_absences': avec_abs}
    return bilan, candidat, avec_abs, etapes


# ================================================================================================ jugement
def par_saison(X, M, saisons, cle_):
    out = {}
    for sa in saisons:
        s = E.masque(M, (sa,))
        if s.any():
            out[str(sa)] = round(float(X[cle_][s].mean()), 4 if cle_ == 'pente' else 2)
    return out


def jugement(M, R, candidat, avec_abs, etapes, journal=print):
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    ecart = np.array([m['pd'] - m['pe'] for m in M], dtype=float)
    total = np.array([m['pd'] + m['pe'] for m in M], dtype=float)
    typ = np.array([m['type'] for m in M])
    J = Rejeux(M, R)
    ref = references(M)
    C, A = J(candidat), J(avec_abs)
    jg, cours = E.masque(M, JUGEMENT), E.masque(M, (EN_COURS,))

    def bloc(s, detail=True):
        b = {'elo': mesures(ref['elo'], s, y, ecart, total, detail), 'fige_795': mesures(ref['fige_795'], s, y, ecart, total, detail),
             'vivant': mesures(C, s, y, ecart, total, detail), 'vivant_absences': mesures(A, s, y, ecart, total, detail),
             'matchs_avec_rapport_a_temps': int(A['rapport'][s].sum())}
        for nom, X in (('vivant', C), ('vivant_absences', A)):
            b[f'gain_{nom}_sur_elo'] = gain(ref['elo'], X, s, y)
            b[f'gain_{nom}_sur_795_fige'] = gain(ref['fige_795'], X, s, y)
            b[f'gain_ecart_eam_{nom}_sur_elo'] = gain_eam(ref['elo']['mu'], X['mu'], s, ecart)
            b[f'gain_ecart_eam_{nom}_sur_795_fige'] = gain_eam(ref['fige_795']['mu'], X['mu'], s, ecart)
        b['gain_absences_sur_vivant'] = gain(C, A, s, y)
        b['gain_total_eam_vivant_sur_795_fige'] = gain_eam(ref['fige_795']['total'], C['total'], s, total)
        b['gain_total_eam_vivant_sur_temoin'] = gain_eam(ref['elo']['total'], C['total'], s, total)
        return b

    res = {'juge': bloc(jg)}
    j = res['juge']

    def j1(nom):
        m, g = j[nom], j[f'gain_{nom}_sur_elo']
        return bool(m['n'] >= MIN_CAS and g['z'] > SEUIL_Z and m['calibre'])
    abs_ok = bool(j['vivant']['n'] >= MIN_CAS and j['gain_absences_sur_vivant']['z'] > SEUIL_Z and j1('vivant_absences'))
    retenu = 'vivant_absences' if abs_ok else ('vivant' if j1('vivant') else None)
    res['verdict'] = {'J1_vivant': {'n': j['vivant']['n'], 'gain_log_loss_sur_elo': j['gain_vivant_sur_elo']['gain'],
                                    'z': j['gain_vivant_sur_elo']['z'], 'calibre': j['vivant']['calibre'],
                                    'pire_ecart_tranche_pts': j['vivant']['pire_ecart_tranche_pts'], 'retenu': j1('vivant')},
                      'J1_vivant_absences': {'gain_log_loss_sur_elo': j['gain_vivant_absences_sur_elo']['gain'],
                                             'z': j['gain_vivant_absences_sur_elo']['z'], 'calibre': j['vivant_absences']['calibre'],
                                             'pire_ecart_tranche_pts': j['vivant_absences']['pire_ecart_tranche_pts'],
                                             'remplit_J1': j1('vivant_absences')},
                      'J2_absences': dict(j['gain_absences_sur_vivant'], retenu=abs_ok),
                      'modele_retenu': retenu, 'second_regard': True}
    # J3 : chaque etape, telle que construite au développement
    res['familles'] = []
    for m in etapes:
        g = gain(J(m['avant']), J(m['avec']), jg, y)
        gc = gain(J(m['avant']), J(m['avec']), cours, y)
        res['familles'].append({'etape': m['etape'], 'famille': m['famille'], 'nom': m['nom'].replace(' (ORACLE : choix de la valeur seulement)', ' (rapports officiels)'),
                                'choix': m['choix'], 'gardee_au_developpement': m['gardee'], 'juge': g,
                                'confirmee': bool(g['z'] > SEUIL_Z), 'info_2026_27': gc})
        journal(f"  étape {m['etape']} {m['nom']} : jugé {g['gain']:+.5f} (z {g['z']:+.2f})")
    # information
    res['info_par_type'] = {'saison_reguliere': bloc(jg & (typ == 'reguliere'), False),
                            'play_in_et_finales': bloc(jg & (typ != 'reguliere'), False)}
    res['info_par_saison'] = {}
    for sa in JUGEMENT:
        s = E.masque(M, (sa,))
        res['info_par_saison'][str(sa)] = {
            'n': int(s.sum()), 'domicile_pct': round(100 * float(y[s].mean()), 1),
            **{f'log_loss_{k}': round(float(E.log_loss(X['p'][s], y[s]).mean()), 4)
               for k, X in (('elo', ref['elo']), ('fige_795', ref['fige_795']), ('vivant', C), ('vivant_absences', A))},
            'annonce_moyenne_vivant_pct': round(100 * float(C['p'][s].mean()), 1)}
    s3 = E.masque(M, (2023, 2024, 2025)) & A['rapport']
    res['info_absences_2023_2025_matchs_avec_rapport'] = {'n': int(s3.sum()), **gain(C, A, s3, y)}
    s4 = E.masque(M, (2022, 2023, 2024, 2025))                  # journal, point 7 : information d'après coup
    d = E.log_loss(C['p'], y) - E.log_loss(A['p'], y)
    pire = int(np.argmin(np.where(jg, d, 0.0)))
    res['info_absences_hors_2021_22_apres_coup'] = {
        'n': int(s4.sum()), **gain(C, A, s4, y),
        'pire_match_juge': {'jour': M[pire]['jour'], 'domicile': M[pire]['dom'], 'exterieur': M[pire]['ext'],
                            'p_vivant_pct': round(100 * float(C['p'][pire]), 1), 'p_vivant_absences_pct': round(100 * float(A['p'][pire]), 1),
                            'score': f"{M[pire]['pd']}-{M[pire]['pe']}", 'log_loss_perdu': round(float(-d[pire]), 2)},
        'note': 'diagnostic après le jugement : ne change aucun verdict'}
    res['info_2026_27_jamais_jugee'] = bloc(cours)
    res['vivant_par_saison'] = {'terrain_pts': par_saison(C, M, range(2016, 2027), 'terrain_pts'),
                                'pente': par_saison(C, M, range(2016, 2027), 'pente'),
                                'domicile_reel_pct': {str(sa): round(100 * float(y[E.masque(M, (sa,))].mean()), 1) for sa in range(2016, 2027)}}
    # fantôme : les matchs 2026-27 déjà joués, en information (ils ne comptent pas : avant FANTOME_NBA_DEPUIS)
    F = A if retenu == 'vivant_absences' else C
    suivi = {M[i]['id']: {'debut': V.FANTOME_NBA_DEPUIS, 'p_vivant': 100 * float(F['p'][i]), 'p_elo': 100 * float(ref['elo']['p'][i]),
                          'pd': M[i]['pd'], 'pe': M[i]['pe']} for i in np.nonzero(cours)[0]}
    for i in np.nonzero(cours)[0]:
        suivi[M[i]['id']]['p_vivant_absences'] = 100 * float(A['p'][i])
    bf = V.bilan_fantome_nba(suivi)
    bf['verdict'] = 'information seulement : matchs joués avant le début du fantôme, ils ne comptent pas'
    res['fantome_rejoue_2026_27_info'] = bf
    bf = V.bilan_fantome_nba(suivi, 'p_vivant_absences')
    bf['verdict'] = 'information seulement : matchs joués avant le début du fantôme, ils ne comptent pas'
    res['fantome_rejoue_2026_27_absences_info'] = bf
    et = J.etats[cle(avec_abs if retenu == 'vivant_absences' else candidat)]
    res['etat_vivant'] = V.etat_vivant(et)
    ex = []
    for i in list(np.nonzero(cours)[0][-3:]):
        m = M[i]
        ex.append({'jour': m['jour'], 'domicile': m['dom'], 'exterieur': m['ext'], 'p_domicile_pct': round(100 * float(F['p'][i]), 1),
                   'ecart_attendu': round(float(F['mu'][i]), 1), 'total_attendu': round(float(F['total'][i]), 1),
                   'p_795_fige_pct': round(100 * float(ref['fige_795']['p'][i]), 1), 'score_reel': f"{m['pd']}-{m['pe']}"})
    res['exemples_2026_27'] = ex
    return res


# ================================================================================================ sortie
def etude(brut=E.BRUT, blessures=E.BLESSURES, juger=True, journal=print):
    t0 = time.time()
    saisons = None if juger else [AMORCAGE] + list(DEVELOPPEMENT)
    M, _ = E.charger(brut, saisons)
    journal(f'{len(M)} matchs chargés ({"toutes saisons" if juger else "développement seul : rien après 2020-21"})')
    Mdev = [m for m in M if m['saison'] <= DEVELOPPEMENT[-1]]
    bilan, candidat, avec_abs, etapes = developpement(Mdev, journal)
    doc = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('JOURNAL')[0].rstrip(),
           'journal': 'JOURNAL' + __doc__.split('JOURNAL', 1)[1].split('Usage :')[0].rstrip(), 'juge': bool(juger),
           'decoupage': {'amorcage': AMORCAGE, 'developpement': list(DEVELOPPEMENT), 'jugement_second_regard': list(JUGEMENT),
                         'en_cours_jamais_jugee': EN_COURS},
           'developpement': bilan,
           'fantome': {'depuis': V.FANTOME_NBA_DEPUIS, 'matchs_minimum': V.FANTOME_NBA_MIN}}
    if juger:
        fige = cle(candidat) == cle(V.REGLAGES) and cle(avec_abs) == cle(V.REGLAGES_AVEC_ABSENCES)
        doc['reglages_du_module_conformes_au_developpement'] = bool(fige)
        if not fige:
            raise SystemExit('Les RÉGLAGES de modele_nba.py ne sont pas ceux du développement : jugement refusé.')
        R, _ = E.charger_rapports(blessures, M)
        doc.update(jugement(M, R, V.REGLAGES, V.REGLAGES_AVEC_ABSENCES, etapes, journal))
    doc['temps_de_calcul_s'] = round(time.time() - t0, 1)
    return doc


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    juger = '--developpement' not in argv
    argv = [a for a in argv if a != '--developpement']
    brut = argv[0] if len(argv) > 0 else E.BRUT
    blessures = argv[1] if len(argv) > 1 else E.BLESSURES
    sortie = argv[2] if len(argv) > 2 else SORTIE
    doc = etude(brut, blessures, juger)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'), default=list)
    print(f'{sortie} : {os.path.getsize(sortie) // 1024} Ko, {doc["temps_de_calcul_s"]} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
