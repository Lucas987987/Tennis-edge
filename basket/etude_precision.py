#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_precision.py — paquet 783 (08/12/2026, Lucas : « Le but est d'arriver à quelque chose de très précis :
pouvoir dire “tel joueur, ce soir, va marquer 12 points”. Je ne veux pas “17 points, entre 10 et 30” : la fourchette
est beaucoup trop large. Il faut une fourchette plus courte, un vrai indicateur. Étudie tout : les moments de la
saison, les profils, la progression des joueurs, les valeurs sûres contre les joueurs inconstants, les séries. »).
Étude privée : rien de public, aucune cote, rien n'est branché (basket/previsions.py n'est pas touché).

HONNÊTETÉ, posée avant tout : une fourchette « 8 fois sur 10 » ne peut devenir plus courte QUE si la prévision devient
meilleure OU si l'on sait pour QUI elle peut être plus courte (les joueurs réguliers). La rétrécir autrement la
rendrait fausse. Cette étude cherche toutes les façons honnêtes de la rétrécir et mesure de combien.

RÈGLE (écrite ici AVANT tout calcul d'effet ou de résultat ; elle ne bouge plus) :
  Seules choses regardées avant d'écrire la règle : les études 747 → 782 et leurs sorties, les champs des feuilles
    (dont « IsStarter » et le calendrier), le nom des tours et le temps de calcul des modèles existants (quelques
    secondes : aucune grille n'a été réduite).
  Données : celles du paquet 748 (joueurs qui ont JOUÉ, « s'il joue » ; même liste de lignes que EJ.rejouer). Les 18
    statistiques, EuroLeague (E) et EuroCup (U) TOUJOURS SÉPARÉMENT (tables, réglages, verdicts).
  Sans fuite du futur : tout ce qui sert à prévoir un match se calcule avec les matchs d'AVANT (et le calendrier,
    connu d'avance). Les titulaires du soir ne sont PAS connus avant le match : seules les titularisations passées
    servent.
  Découpage : apprentissage 2007-08 → 2019-20 ; réglages et choix du candidat faits en apprenant sur 2007-08 →
    2014-15 et en mesurant sur la validation 2015-16 → 2019-20 ; puis tout est réappris sur 2007-08 → 2019-20 et
    jugé UNE SEULE FOIS sur 2020-21 + 2021-22 → 2025-26. 2026-27 (en cours) jamais jugée : exemples seulement.
    Cette période jugée a déjà servi (747, 748, 771, 772, 782) : on exige plus de 3 erreurs types, et au moins
    1 000 cas par statistique et par compétition (sinon pas de verdict, on ne baisse pas le seuil).
  TÉMOIN partout = ce que le site affiche aujourd'hui (« prévision actuelle », P0) : la prévision de l'algo 748 pour
    les 7 statistiques retenues, la moyenne de la saison pour les 11 autres (basket/previsions.py, stats_ligne).

  PARTIE 1 — VALEUR CENTRALE. Notations : T = moyenne de la saison (témoin 748), A = prévision de l'algo 748 (ses
    réglages), n = matchs joués cette saison dans la compétition. Six familles de candidats, visant la MOYENNE
    (moindres carrés ; valeurs bornées à 0 sauf l'évaluation) :
    (a) RÉTRÉCISSEMENT (bayésien empirique). prévision = a priori + n / (n + K) × (base − a priori), base = T ou A.
        a priori = (passé du joueur + K0 × moyenne de son groupe) / (poids du passé + K0) ; passé = ses saisons
        précédentes dans la compétition (chaque nouvelle saison jouée, le passé pèse moitié moins) ; groupe, deux
        formes : (M) 6 tranches de minutes prévues (coupures 8, 13, 18, 23, 28) ; (P) profil 782 du joueur (9 profils
        + inconnu) × rang de rotation (banc < 12 min, rotation, clé ≥ 24 min ; case de moins de 300 cas → le rang
        seul). Grille : base T/A × K 0, 2, 5, 10, 20 × K0 3, 10, 30 × forme M/P.
    (b) MOMENT DE LA SAISON. P0 × facteur(phase × rang), phase = début / milieu / fin de saison régulière (tiers des
        matchs de saison régulière de l'équipe au calendrier) / phases suivantes (tout tour autre que la saison
        régulière). facteur = 1 + (Σ réel / Σ prévu − 1) × N / (N + K) (évaluation : écart moyen ajouté, même
        rétrécissement). K = 200, 1 000 ou 5 000.
    (c) TENDANCE. P0 + β1 × (moyenne des w derniers matchs de la saison − moyenne de la saison) + β2 × (même écart
        sur les minutes × taux par minute de la saison) ; défini à partir de 2w matchs joués (sinon 0) ; β appris par
        moindres carrés. w = 3, 5 ou 10.
    (d) MINUTES. Un modèle de minutes (régression ridge, variables standardisées) : moyenne de la saison, prévision
        748, saisons passées, 3 derniers matchs, dernier match, poids selon n, part de titularisations (5 derniers
        matchs, saison), écart attendu du match (modèle 747 : valeur absolue et signée, × minutes), enchaînement
        (≤ 2 jours depuis le dernier match de l'équipe), retour d'absence (matchs de l'équipe manqués juste avant),
        phase, domicile, rang. Puis statistique = P0 × minutes du modèle / minutes sous-entendues par P0 (rapport
        borné 0,5–2). Pénalité 1 ou 100.
    (e) PROFIL ET CONTEXTE. P0 × facteur(case), rétréci comme (b). Deux formes : (R) rang × classe d'écart attendu
        pour son équipe (< −8, −8 à −3, −3 à 3, 3 à 8, > 8 points) × domicile/extérieur ; (P) profil 782 × classe
        d'écart. K = 500, 2 000 ou 8 000.
    (f) COMBINAISON. Une seule régression ridge par statistique et par compétition, variables fixées ici : T, A,
        passé du joueur, moyenne du groupe (M), T et A × n/(n+3) et n/(n+10), passé × (1 − ces poids), moyennes des
        5 et 10 derniers matchs, minutes du modèle (d) × taux de la saison et × taux de l'algo, P0 × (phase ; écart
        attendu signé et absolu ; domicile ; profil 782 ; retour d'absence ; enchaînement), T si n = 0.
        Pénalité 1, 100 ou 10 000.
    Choix : pour chaque statistique et chaque compétition, le meilleur réglage de chaque famille puis LA famille au
      meilleur gain sur la validation. C'est ce seul candidat (C*) qui reçoit un verdict ; les cinq autres familles
      sont rapportées sur la période jugée pour information, jamais comme critère.
    Mesure : erreur absolue moyenne (EAM), gain = (EAM témoin − EAM candidat) / EAM témoin, erreur type par match
      (748). Biais et erreur quadratique rapportés pour information (un gain d'EAM obtenu en visant plus bas que la
      moyenne se verrait au biais).
    RETENU si : ≥ 1 000 cas, gain ≥ 2 % (le seuil exact du paquet 748 ; il est plus haut que 0,5 %, donc c'est lui
      qui s'applique), gain > 3 erreurs types, gain positif sur la validation. Second étage, pour information, qui ne
      branche rien : « GAIN RÉEL MAIS SOUS LE SEUIL » = mêmes conditions avec 0,5 % ≤ gain < 2 %.

  PARTIE 2 — FOURCHETTES PERSONNALISÉES « 8 fois sur 10 ».
    Témoin W0 = la méthode d'aujourd'hui (748) : quantiles 10 % et 90 % des écarts (réel − P0) par décile de la
      valeur attendue, rien d'autre ; réappris ici par compétition sur l'apprentissage (même échantillon que le
      candidat, pour comparer à armes égales). La fourchette réellement affichée aujourd'hui (tables 748 pour les 7
      retenues ; quantiles des matchs de la saison du joueur pour les 11 autres) est mesurée aussi, pour information.
    Régularité d'un joueur AVANT un match, statistique par statistique : r = (Σ λ^k z_k + K) / (Σ λ^k + K), où
      z = |réel − attendu| / écart absolu moyen de son décile de valeur attendue (z vaut 1 en moyenne), sur ses
      matchs précédents dans la compétition (plus récent = plus lourd, demi-vie en matchs), rétréci vers 1 (son
      groupe). r < 1 : plus régulier que les joueurs du même niveau attendu.
    Candidat : quantiles 10 % / 90 % des écarts par (décile de la valeur attendue × classe de régularité) ; case de
      moins de 150 cas → le décile seul. Deux formes : (R) 5 classes de r ; (RM) 3 classes de r × 2 classes de
      régularité des minutes (stables / instables). Grille : demi-vie 10 ou 30 matchs × K 5, 15 ou 40 × forme ;
      choisie sur la validation : la plus petite largeur moyenne parmi les réglages dont la couverture est dans la
      cible (globale et par tranche) ; à défaut, le plus petit écart maximal à la cible.
    Deux centres jugés, chacun avec les mêmes critères : (actuel) autour de P0 — la valeur affichée ne change pas ;
      (nouveau) autour de C*. Largeur = haut − bas après la borne à 0 (comme à l'affichage).
    RETENUE, par statistique et par compétition, si sur la période jugée : ≥ 1 000 cas ; couverture entre 79 % et
      82 % globalement ET dans chacune des trois tranches de régularité (réguliers / moyens / irréguliers = tiers de
      r, bornes apprises) ; largeur moyenne plus courte que celle de W0, de plus de 3 erreurs types (par match) ;
      plus courte aussi sur la validation. On rapporte : largeur médiane avant / après, part des cas où la fourchette
      rétrécit de plus de 25 % (et où elle s'élargit de plus de 25 % : un joueur irrégulier a une fourchette plus
      LARGE, c'est le prix de l'honnêteté), couverture de W0 par tranche.
    Ce qui se branche : si C* est RETENU et la fourchette (nouveau) retenue → les deux ; sinon la fourchette
      (actuel) si elle est retenue ; sinon rien.

  PARTIE 3 — FOURCHETTE « 1 fois sur 2 ». Mêmes tables, quantiles 25 % / 75 %. Affichable si couverture entre 48 % et
    52 % globalement et dans chaque tranche de régularité (période jugée).

  PARTIE 4 — VALEURS SÛRES, INCONSTANTS, SÉRIES (points ; définis ici).
    Étiquette (CV) : coefficient de variation des points par 40 minutes sur les 15 derniers matchs (≥ 5 minutes
      jouées, au moins 8 matchs), rétréci vers la moyenne de la compétition (poids 10). Étiquette (r) : la régularité
      r des points ci-dessus. « Valeur sûre » = tiers le plus bas, « inconstant » = tiers le plus haut (bornes
      apprises). L'étiquette VAUT QUELQUE CHOSE si, au match suivant, l'écart absolu standardisé z des inconstants
      dépasse celui des valeurs sûres d'au moins 0,05 (5 %) avec plus de 3 erreurs types sur la période jugée, et s'il
      est positif sur la validation.
    Séries : « au moins N lors de chacun de ses L derniers matchs » (L = 10, et 5 pour information) pour : points
      ≥ 5, 10, 15, 20 ; rebonds ≥ 5 ; passes ≥ 3 ; tirs à 3 réussis ≥ 1 et ≥ 2. On compare la fréquence réelle de
      « la série continue » à la probabilité que donnait la loi (valeur attendue P0 + écarts observés, par décile ;
      et la loi personnalisée). LA SÉRIE AJOUTE QUELQUE CHOSE si l'écart réel − annoncé atteint 3 points de % avec
      plus de 3 erreurs types (≥ 200 cas), et le même signe sur la validation. Sinon : elle ne dit rien de plus que
      la fourchette.

  Descriptif (ne décide de rien) : réel / prévu par moment de la saison et par rang ; écart au match suivant des
    joueurs « en progrès » / « stables » / « en recul » ; le constat 782 (annoncés à 13–17 points) selon n.
  Rien n'est intégré par cette étude. Aucune cote, nulle part.

NOTES D'EXÉCUTION (08/12/2026, écrites après coup ; la règle ci-dessus n'a pas été touchée) :
  - Mise au point avec --sans-jugement, puis une répétition à blanc où la « période jugée » était remplacée par la
    validation (le code du jugement a tourné sans regarder 2020-21 → 2025-26). Aucun réglage changé ensuite.
  - Ajout descriptif fait AVANT le jugement, après la répétition à blanc (elle montrait déjà que la régularité
    raccourcit très peu la fourchette) : « si_les_minutes_etaient_connues » — la fourchette qu'on aurait en
    connaissant à l'avance les minutes exactes du joueur. C'est un plafond, pas un candidat : il ne décide de rien.
  - Ajout descriptif fait APRÈS le jugement (ne change aucun verdict) : « controle_sans_serie » — les joueurs sans
    série à qui la loi annonçait la même probabilité ; il sépare l'effet propre de la série d'un défaut de la loi.
  - « Ce qui se branche » suit la règle à la lettre : un centre retenu ne se branche qu'avec sa fourchette (nouveau)
    retenue (sinon rien pour lui ; la fourchette (actuel) si elle est retenue).
  - Pour information, la clé « brancher_si_seuil_0_5 » garde les tables des « gains réels mais sous le seuil » dont la
    fourchette (nouveau) passe : rien n'y est retenu par la règle ; elle ne sert que si Lucas décide d'un seuil à 0,5 %.
  - Vérification faite : prevoir_783 (la fonction prête à brancher), relancée sur toute l'histoire à partir de la
    seule sortie json, redonne les mesures de l'étude sur la période jugée (couverture, largeur, EAM).
  - Petits nombres entiers (contres, interceptions, tirs à 3 réussis, lancers, rebonds offensifs…) : une fourchette
    par quantiles couvre forcément plus de 80 % (beaucoup de valeurs égales à 0 ou 1) ; la cible 79–82 % leur est
    hors d'atteinte, pour le témoin comme pour le candidat. La règle s'applique telle quelle : non retenues.

Usage : python basket/etude_precision.py [dossier brut] [sortie json] [--sans-jugement]
  --sans-jugement : mise au point du code ; la période jugée n'est ni calculée ni affichée, rien n'est écrit.
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402
import etude_questions as EQ  # noqa: E402
import etude_profils as PF  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_precision.json')
COMPS = ('E', 'U')
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
APPRENDRE = (2007, 2019)
SOUS_APPRENDRE = (2007, 2014)
VALIDATION = (2015, 2019)
JUGER = (2020, 2025)
EXEMPLES = 2026
NS, NOMS = EJ.NS, EJ.NOMS
IDX = {s: j for j, s in enumerate(NOMS)}
J_EVAL = IDX['evaluation']
PRINCIPALES = ('points', 'rebonds', 'passes', 't3_reussis', 'evaluation', 'minutes')

SEUIL_N = 1000
SEUIL_ET = 3
SEUIL_GAIN = 2.0                          # % d'EAM : le seuil du paquet 748
SEUIL_PETIT = 0.5                         # % d'EAM : étage « gain réel mais sous le seuil » (pour information)
CIBLE_80 = (79.0, 82.0)
CIBLE_50 = (48.0, 52.0)
K_PROFILS = 9                             # nombre de profils de joueurs choisi par l'étude 782

# ---- grilles (toutes écrites dans la règle)
A_BASES, A_K, A_K0, A_FORMES = ('T', 'A'), (0, 2, 5, 10, 20), (3, 10, 30), ('M', 'P')
B_K = (200, 1000, 5000)
C_W = (3, 5, 10)
D_LAMBDA = (1.0, 100.0)
E_FORMES, E_K = ('R', 'P'), (500, 2000, 8000)
F_LAMBDA = (1.0, 100.0, 10000.0)
FAMILLES = ('a', 'b', 'c', 'd', 'e', 'f')
LIB_FAMILLE = {'a': 'rétrécissement', 'b': 'moment de la saison', 'c': 'tendance', 'd': 'minutes',
               'e': 'profil et contexte', 'f': 'combinaison'}
COUPES_MINUTES = (8.0, 13.0, 18.0, 23.0, 28.0)
COUPES_ECART = (-8.0, -3.0, 3.0, 8.0)
MIN_CASE_GROUPE = 300
R_DEMI_VIES, R_K, R_FORMES = (10, 30), (5, 15, 40), ('R', 'RM')
MIN_CASE = 150
NIVEAUX = (0.10, 0.25, 0.75, 0.90)
# ---- partie 4
CV_FENETRE, CV_MIN_MATCHS, CV_MIN_MINUTES, CV_POIDS = 15, 8, 5.0, 10.0
SEUIL_ETIQUETTE = 0.05
SERIES = (('points', 5), ('points', 10), ('points', 15), ('points', 20), ('rebonds', 5), ('passes', 3),
          ('t3_reussis', 1), ('t3_reussis', 2))
SERIES_STATS = ('points', 'rebonds', 'passes', 't3_reussis')
SERIES_L = (10, 5)
SEUIL_SERIE_PTS, SEUIL_SERIE_N = 3.0, 200


# ================================================================================================= préparation
def complements(dossier):
    """Ce que EJ.charger_joueurs ne garde pas : les titulaires de chaque match joué et, par équipe, le nombre de matchs
    de saison régulière au calendrier (connu d'avance). Rend {'tit': {(comp, saison, num): {id}}, 'rs': {(comp,
    saison, code): n}}."""
    tit, rs = {}, {}
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20??.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        comp, saison = d['saison'][0], int(d['saison'][1:])
        for r in d.get('resultats') or []:
            if r.get('round') == 'RS':
                for code in (r.get('homecode'), r.get('awaycode')):
                    rs[(comp, saison, code)] = rs.get((comp, saison, code), 0) + 1
        for num, fe in (d.get('feuilles') or {}).items():
            s = set()
            for eq in fe.get('Stats') or []:
                for p in eq.get('PlayersStats') or []:
                    if p.get('IsStarter') == 1:
                        s.add(str(p.get('Player_ID') or '').strip())
            try:
                tit[(comp, saison, int(num))] = s
            except ValueError:
                pass
    return {'tit': tit, 'rs': rs}


def bases(M, regle_j):
    """Pour chaque ligne de EJ.rejouer (joueur × match) : réel v, témoin T (moyenne de la saison), prévision de l'algo
    A (réglage de chaque statistique), minutes sous-entendues par A, et la prévision actuelle P0 (A pour les
    statistiques retenues par l'étude 748, T sinon). Tableaux alignés."""
    par = {}
    for s in NOMS:
        x = regle_j[s]['reglage']
        par.setdefault((x['demi_vie'], x['poids_minutes']), []).append(s)
    B = None
    for (hv, m0), stats in sorted(par.items()):
        L = EJ.rejouer(M, None, hv, m0)
        if B is None:
            n = len(L)
            B = {'i': np.array([l[0] for l in L]), 'comp': np.array([l[1] for l in L]),
                 'saison': np.array([l[2] for l in L]), 'v': np.array([l[3] for l in L], dtype=float),
                 'T': np.array([l[4] for l in L], dtype=float), 'A': np.zeros((n, NS)), 'mnA': np.zeros((n, NS)),
                 'pid': [l[7] for l in L], 'nom': [l[8] for l in L]}
        assert len(L) == len(B['i'])
        p = np.array([l[5] for l in L], dtype=float)
        pa = np.array([l[6] for l in L], dtype=float)
        for s in stats:
            j = IDX[s]
            B['A'][:, j] = (pa if regle_j[s]['reglage']['adversaire'] else p)[:, j]
            B['mnA'][:, j] = p[:, 0]
        del L, p, pa
    ret = np.array([bool(regle_j[s].get('retenu')) for s in NOMS])
    B['retenue'] = ret
    B['P0'] = np.where(ret[None, :], B['A'], B['T'])
    B['mnref'] = np.where(ret[None, :], B['mnA'], B['T'][:, [0]])       # minutes sous-entendues par P0
    B['futur'] = np.array([bool(M[i].get('futur')) for i in B['i']])
    return B


class _Etat:
    """Ce qu'on garde d'un joueur dans une compétition, mis à jour après chaque match."""
    __slots__ = ('saison', 'n', 'somme', 'sp', 'wp', 'jeux')

    def __init__(self, saison):
        self.saison, self.n, self.somme = saison, 0, np.zeros(NS)
        self.sp, self.wp, self.jeux = np.zeros(NS), 0.0, []

    def rouler(self, saison):
        """Nouvelle saison jouée : la saison finie rejoint le passé, et le passé pèse moitié moins."""
        if saison != self.saison:
            self.sp, self.wp = 0.5 * (self.sp + self.somme), 0.5 * (self.wp + self.n)
            self.saison, self.n, self.somme = saison, 0, np.zeros(NS)


def contexte(M, B, C, R):
    """Un passage dans l'ordre des dates : pour chaque ligne de B, ce qu'on sait AVANT le match (rien du match
    lui-même). Ajoute les tableaux dans B. R : sortie de EP.possessions_simulees (écart attendu du match)."""
    n = len(B['i'])
    z18 = lambda: np.full((n, NS), np.nan)
    out = {'ns': np.zeros(n), 'Np': np.zeros(n), 'prev': z18(), 'm3': z18(), 'm5': z18(), 'm10': z18(),
           'd3': np.zeros((n, NS)), 'd5': np.zeros((n, NS)), 'd10': np.zeros((n, NS)),
           'q10s': z18(), 'q90s': z18(), 'dernier_min': np.full(n, np.nan), 'tit5': np.full(n, np.nan),
           'tits': np.full(n, np.nan), 'manques': np.zeros(n), 'charge': np.zeros(n), 'ecart': np.zeros(n),
           'dom': np.zeros(n), 'phase': np.ones(n, dtype=int), 'cv15': np.full(n, np.nan), 'n15': np.zeros(n),
           'code': [None] * n}
    for L in SERIES_L:
        out[f'min{L}'] = np.full((n, len(SERIES_STATS)), np.nan)
    js = [IDX[s] for s in SERIES_STATS]
    J, tcount, rscount, dernier = {}, {}, {}, {}
    t = 0
    for i, m in enumerate(M):
        st, futur = m.get('stats'), m.get('futur')
        if not m['joueurs'] or (not st and not futur):                 # même condition que EJ.rejouer
            continue
        c, s = m['comp'], m['saison']
        r = R[i] if R is not None else None
        ec = float(r[1]) if r else 0.0
        equipe = {pid: (code, k) for k, code in enumerate((m['dom'], m['ext'])) for pid, _, _ in m['joueurs'].get(code, [])}
        while t < n and B['i'][t] == i:
            pid = B['pid'][t]
            code, k = equipe[pid]
            out['code'][t] = code
            out['ecart'][t] = ec if k == 0 else -ec
            out['dom'][t] = 0.5 if m['tour'] in EP.NEUTRE else float(k == 0)
            d = dernier.get(code)
            out['charge'][t] = float(d is not None and (m['date'] - d).days <= 2)
            if m['tour'] != 'RS':
                out['phase'][t] = 3
            else:
                tot = C['rs'].get((c, s, code))
                if tot:
                    f = rscount.get((c, s, code), 0) / tot
                    out['phase'][t] = 0 if f < 1 / 3 else 1 if f < 2 / 3 else 2
            e = J.get((c, pid))
            if e is not None:
                e.rouler(s)
                out['ns'][t], out['Np'][t] = e.n, e.wp
                if e.wp > 0:
                    out['prev'][t] = e.sp / e.wp
                rec = [g for g in e.jeux[-CV_FENETRE:] if g[0] >= s - 1]
                if rec:
                    V = np.array([g[1] for g in rec])
                    out['m3'][t], out['m5'][t], out['m10'][t] = V[-3:].mean(axis=0), V[-5:].mean(axis=0), V[-10:].mean(axis=0)
                    out['dernier_min'][t] = V[-1, 0]
                    out['tit5'][t] = float(np.mean([g[2] for g in rec[-5:]]))
                    for L in SERIES_L:
                        if len(rec) >= L:
                            out[f'min{L}'][t] = V[-L:][:, js].min(axis=0)
                    ok = V[:, 0] >= CV_MIN_MINUTES
                    out['n15'][t] = ok.sum()
                    if ok.sum() >= CV_MIN_MATCHS:
                        p40 = 40 * V[ok, 1] / V[ok, 0]
                        if p40.mean() > 0:
                            out['cv15'][t] = p40.std(ddof=1) / p40.mean()
                    g = e.jeux[-1]
                    if g[0] == s and g[3] == code:
                        out['manques'][t] = max(0, tcount.get((c, s, code), 0) - g[4] - 1)
                if e.n:
                    Vs = np.array([g[1] for g in e.jeux[-e.n:]])
                    moy = e.somme / e.n
                    out['tits'][t] = float(np.mean([g[2] for g in e.jeux[-e.n:]]))
                    out['q10s'][t], out['q90s'][t] = np.quantile(Vs, [0.1, 0.9], axis=0)
                    for w in C_W:
                        if e.n >= 2 * w:
                            out[f'd{w}'][t] = Vs[-w:].mean(axis=0) - moy
            t += 1
        if futur:
            continue
        tit = C['tit'].get((c, s, m['num']), ())
        for code in (m['dom'], m['ext']):
            tc = tcount.get((c, s, code), 0)
            for pid, v, _ in m['joueurs'].get(code, []):
                e = J.get((c, pid))
                if e is None:
                    e = J[(c, pid)] = _Etat(s)
                e.rouler(s)
                e.n += 1
                e.somme = e.somme + v
                e.jeux.append((s, v, float(pid in tit), code, tc))
                if len(e.jeux) > 80:
                    del e.jeux[:-80]
            tcount[(c, s, code)] = tc + 1
            if m['tour'] == 'RS':
                rscount[(c, s, code)] = rscount.get((c, s, code), 0) + 1
            dernier[code] = m['date']
    assert t == n, (t, n)
    B.update(out)
    # dérivés simples
    B['rang'] = np.where(B['A'][:, 0] >= 24, 2, np.where(B['A'][:, 0] >= 12, 1, 0))
    B['tr_min'] = np.searchsorted(np.array(COUPES_MINUTES), B['A'][:, 0], side='right')
    B['cl_ecart'] = np.searchsorted(np.array(COUPES_ECART), B['ecart'], side='right')
    return B


def profils_782(M):
    """Les caractéristiques de profil (étude 782) de chaque joueur avant chaque match, et de quoi apprendre les centres."""
    avant, saisons_j, saisons_e, fin = PF.parcourir(M)
    UJ, _, _ = PF.unites_saison(saisons_j, saisons_e)
    ref_j = PF.references({k: [u[3] for u in L] for k, L in UJ.items()})
    return {'avant': avant, 'fin': fin, 'UJ': UJ, 'ref': ref_j}


def centres_profils(PR, periode):
    Z, _ = PF.matrice_z(PR['UJ'], PR['ref'], periode)
    return PF.kmoyennes(Z, K_PROFILS)[0]


def profil_lignes(M, B, PR, centres):
    """Numéro de profil 782 (0 à 8 ; −1 = inconnu) de chaque ligne, avec les centres donnés."""
    n = len(B['i'])
    out = np.full(n, -1)
    Z, où = [], []
    for t in range(n):
        i, pid = int(B['i'][t]), B['pid'][t]
        m = M[i]
        av = PR['avant'][i]
        if av and pid in av['jo']:
            car = av['jo'][pid][0]
        elif m.get('futur'):
            f = PR['fin']['jo'].get((m['comp'], pid))
            car = f[0] if f and f[1] == m['saison'] else None
        else:
            car = None
        z = PF.standardiser(car, PF.reference_avant(PR['ref'], m['comp'], m['saison']))
        if z is not None:
            Z.append(z)
            où.append(t)
    if Z:
        out[np.array(où)] = PF.affecter(np.array(Z), centres)
    return out


def masque(D, periode):
    return (D['saison'] >= periode[0]) & (D['saison'] <= periode[1]) & ~D['futur']


def sous(D, m):
    """Les lignes d'un masque (tableaux numpy et listes)."""
    idx = np.where(m)[0]
    out = {}
    for k, x in D.items():
        if isinstance(x, np.ndarray) and x.shape[:1] == (len(m),):
            out[k] = x[idx]
        elif isinstance(x, list) and len(x) == len(m):
            out[k] = [x[t] for t in idx]
        else:
            out[k] = x
    return out


# ================================================================================================= mesures
def gain_eam(y, p0, p1, grappe):
    """Gain relatif d'EAM du candidat p1 sur le témoin p0 ; erreur type par match (grappe)."""
    y, p0, p1 = (np.asarray(x, float) for x in (y, p0, p1))
    n = len(y)
    if n == 0:
        return {'n': 0}
    a, b = np.abs(y - p0), np.abs(y - p1)
    _, inv = np.unique(grappe, return_inverse=True)
    dm = np.bincount(inv, a - b)
    se = float(dm.std(ddof=1) * math.sqrt(len(dm))) if len(dm) > 1 else float('inf')
    tot = float(a.sum())
    if tot <= 0:
        return {'n': int(n)}
    return {'n': int(n), 'eam_temoin': round(float(a.mean()), 4), 'eam_candidat': round(float(b.mean()), 4),
            'gain_pct': round(100 * float((a - b).sum()) / tot, 3), 'erreur_type_pct': round(100 * se / tot, 3),
            'biais_temoin': round(float((y - p0).mean()), 3), 'biais_candidat': round(float((y - p1).mean()), 3),
            'reqm_temoin': round(float(np.sqrt(((y - p0) ** 2).mean())), 4),
            'reqm_candidat': round(float(np.sqrt(((y - p1) ** 2).mean())), 4)}


def gain_simple(y, p0, p1):
    a, b = np.abs(y - p0).sum(), np.abs(y - p1).sum()
    return float(100 * (a - b) / a) if a > 0 else -999.0


def moyenne_grappes(x, grappe):
    """Moyenne de x et son erreur type par grappe (match)."""
    x = np.asarray(x, float)
    if len(x) == 0:
        return float('nan'), float('nan')
    _, inv = np.unique(grappe, return_inverse=True)
    s = np.bincount(inv, x)
    k = np.bincount(inv)
    m = float(x.mean())
    se = float(np.sqrt(((s - m * k) ** 2).sum()) / len(x)) if len(s) > 1 else float('inf')
    return m, se


def verdict_centre(jug, val):
    """La règle de la partie 1 : 'retenu', 'petit' (gain réel mais sous le seuil) ou 'non'."""
    if not jug or jug.get('n', 0) < SEUIL_N or 'gain_pct' not in jug:
        return 'non'
    g, se = jug['gain_pct'], jug['erreur_type_pct']
    if not (g > SEUIL_ET * se and val is not None and val > 0):
        return 'non'
    return 'retenu' if g >= SEUIL_GAIN else 'petit' if g >= SEUIL_PETIT else 'non'


# ================================================================================================= partie 1 : familles
def borner(p, j):
    return p if j == J_EVAL else np.maximum(p, 0.0)


def moyenne_cases(y, case, nc, fit):
    """Somme, effectif et moyenne de y par case, sur les lignes d'apprentissage."""
    s = np.bincount(case[fit], y[fit], minlength=nc)
    k = np.bincount(case[fit], minlength=nc)
    return s, k, np.where(k > 0, s / np.maximum(k, 1), 0.0)


def groupe_a(X, j, fit, forme, pk):
    """Moyenne du groupe du joueur (formes M et P de la famille a) ; rend (valeur par ligne, table)."""
    y = X['v'][:, j]
    if forme == 'M':
        _, _, moy = moyenne_cases(y, X['tr_min'], len(COUPES_MINUTES) + 1, fit)
        return moy[X['tr_min']], {'forme': 'M', 'table': [round(float(x), 4) for x in moy]}
    _, _, mr = moyenne_cases(y, X['rang'], 3, fit)
    case = (X[pk] + 1) * 3 + X['rang']
    _, k, moy = moyenne_cases(y, case, (K_PROFILS + 1) * 3, fit)
    tab = np.where(k >= MIN_CASE_GROUPE, moy, np.tile(mr, K_PROFILS + 1))
    return tab[case], {'forme': 'P', 'table': [round(float(x), 4) for x in tab]}


def fam_a(X, j, fit, cfg, pk, ctx=None):
    base, K, K0, forme = cfg
    G, tab = groupe_a(X, j, fit, forme, pk)
    Np = X['Np']
    prev = np.where(Np > 0, np.nan_to_num(X['prev'][:, j]), 0.0)
    prior = (Np * prev + K0 * G) / (Np + K0)
    ns = X['ns']
    w = ns / (ns + K) if K > 0 else (ns > 0).astype(float)
    return borner(prior + w * (X[base][:, j] - prior), j), {'base': base, 'K': K, 'K0': K0, 'groupe': tab}


def facteur_cases(X, j, fit, case, nc, K):
    """P0 × facteur par case (évaluation : écart ajouté), rétréci par N / (N + K)."""
    y, p = X['v'][:, j], X['P0'][:, j]
    sy = np.bincount(case[fit], y[fit], minlength=nc)
    sp = np.bincount(case[fit], p[fit], minlength=nc)
    k = np.bincount(case[fit], minlength=nc)
    w = k / (k + K)
    if j == J_EVAL:
        d = np.where(k > 0, (sy - sp) / np.maximum(k, 1), 0.0) * w
        return p + d[case], {'ajout': [round(float(x), 4) for x in d]}
    f = 1 + (np.where(sp > 0, sy / np.where(sp > 0, sp, 1), 1.0) - 1) * w
    return borner(p * f[case], j), {'facteur': [round(float(x), 4) for x in f]}


def fam_b(X, j, fit, cfg, pk, ctx=None):
    p, tab = facteur_cases(X, j, fit, X['phase'] * 3 + X['rang'], 12, cfg)
    return p, {'K': cfg, **tab}


def fam_e(X, j, fit, cfg, pk, ctx=None):
    forme, K = cfg
    if forme == 'R':
        case, nc = X['rang'] * 10 + X['cl_ecart'] * 2 + (X['dom'] > 0.5), 30
    else:
        case, nc = (X[pk] + 1) * 5 + X['cl_ecart'], (K_PROFILS + 1) * 5
    p, tab = facteur_cases(X, j, fit, case.astype(int), nc, K)
    return p, {'forme': forme, 'K': K, **tab}


def _rapport(a, b):
    return np.where(b > 1.0, a / np.where(b > 1.0, b, 1.0), 0.0)


def fam_c(X, j, fit, cfg, pk, ctx=None):
    w = cfg
    d = X[f'd{w}']
    cols = [d[:, j]]
    if j != 0:
        cols.append(d[:, 0] * _rapport(X['T'][:, j], X['T'][:, 0]))
    A = np.column_stack(cols)
    ok = fit & (X['ns'] >= 2 * w)
    y = X['v'][:, j] - X['P0'][:, j]
    beta = np.linalg.lstsq(A[ok], y[ok], rcond=None)[0] if ok.sum() > len(cols) else np.zeros(len(cols))
    return borner(X['P0'][:, j] + A @ beta, j), {'w': w, 'beta': [round(float(b), 5) for b in beta]}


def ridge(A, y, lam):
    """Régression ridge sur variables standardisées ; rend (coefficients sur l'échelle d'origine, constante)."""
    mu, sd = A.mean(axis=0), A.std(axis=0)
    ok = sd > 1e-9
    Z = (A[:, ok] - mu[ok]) / sd[ok]
    ym = float(y.mean())
    b = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - ym))
    coef = np.zeros(A.shape[1])
    coef[ok] = b / sd[ok]
    return coef, ym - float(coef @ mu)


def _ou(a, b):
    """a, ou b quand a manque."""
    return np.where(np.isnan(a), b, a)


VAR_MINUTES = ['T', 'A', 'passe', 'm3', 'dernier', 'w3_T', 'w10_T', 'tit5', 'tit_saison', 'tit5_x_A', 'ecart_abs',
               'ecart_abs_x_A', 'ecart_x_A', 'charge', 'charge_x_A', 'manques', 'retour_x_A', 'debut_x_A', 'fin_x_A',
               'phases_x_A', 'domicile', 'rotation', 'cle', 'T_si_n0']


def variables_minutes(X):
    """Les variables du modèle de minutes (famille d), dans l'ordre de VAR_MINUTES."""
    T, A, ns = X['T'][:, 0], X['A'][:, 0], X['ns']
    tit5 = _ou(X['tit5'], 0.4)
    ec = X['ecart']
    man = np.minimum(X['manques'], 3)
    ph = X['phase']
    return np.column_stack([
        T, A, _ou(X['prev'][:, 0], T), _ou(X['m3'][:, 0], T), _ou(X['dernier_min'], T), T * ns / (ns + 3), T * ns / (ns + 10),
        tit5, _ou(X['tits'], tit5), tit5 * A, np.abs(ec), np.abs(ec) * A / 10, ec * A / 10, X['charge'], X['charge'] * A,
        man, (man > 0) * A, (ph == 0) * A, (ph == 2) * A, (ph == 3) * A, X['dom'], (X['rang'] == 1) * 1.0,
        (X['rang'] == 2) * 1.0, (ns == 0) * T])


def minutes_modele(X, fit, lam, ctx):
    """Minutes prévues par le modèle (d) pour toutes les lignes ; mis en cache dans ctx."""
    cle = ('minutes', lam)
    if cle not in ctx:
        A = variables_minutes(X)
        coef, b0 = ridge(A[fit], X['v'][fit, 0], lam)
        ctx[cle] = (np.maximum(A @ coef + b0, 0.0), coef, b0)
    return ctx[cle]


def fam_d(X, j, fit, cfg, pk, ctx):
    Mh, coef, b0 = minutes_modele(X, fit, cfg, ctx)
    par = {'penalite': cfg, 'coef': [round(float(c), 6) for c in coef], 'constante': round(b0, 6)}
    if j == 0:
        return Mh, par
    ref = X['mnref'][:, j]
    r = np.where(ref > 1.0, np.clip(Mh / np.where(ref > 1.0, ref, 1.0), 0.5, 2.0), 1.0)
    return borner(X['P0'][:, j] * r, j), par


VAR_COMBINE = (['T', 'A', 'passe', 'groupe', 'w3_T', 'w10_T', 'w3_A', 'w10_A', 'v3_passe', 'v10_passe', 'm5', 'm10',
                'minutes_x_taux_saison', 'minutes_x_taux_algo', 'P0_debut', 'P0_fin', 'P0_phases', 'P0_ecart',
                'P0_ecart_abs', 'P0_domicile'] + [f'P0_profil{q}' for q in range(K_PROFILS)]
               + ['T_si_n0', 'P0_retour', 'P0_charge'])


def variables_combine(X, j, G, Mh, pk):
    """Les variables de la combinaison (famille f), dans l'ordre de VAR_COMBINE."""
    T, A, P0, ns = X['T'][:, j], X['A'][:, j], X['P0'][:, j], X['ns']
    prev = _ou(X['prev'][:, j], T)
    w3, w10 = ns / (ns + 3), ns / (ns + 10)
    if j == 0:
        mt = ma = Mh
    else:
        rt, ra = _rapport(T, X['T'][:, 0]), _rapport(A, X['mnA'][:, j])
        mt = np.where(X['T'][:, 0] > 1.0, Mh * rt, T)
        ma = np.where(X['mnA'][:, j] > 1.0, Mh * ra, A)
    ph, ec, pr = X['phase'], X['ecart'], X[pk]
    cols = [T, A, prev, G, w3 * T, w10 * T, w3 * A, w10 * A, (1 - w3) * prev, (1 - w10) * prev, _ou(X['m5'][:, j], T),
            _ou(X['m10'][:, j], T), mt, ma, P0 * (ph == 0), P0 * (ph == 2), P0 * (ph == 3), P0 * ec / 10,
            P0 * np.abs(ec) / 10, P0 * X['dom']]
    cols += [P0 * (pr == q) for q in range(K_PROFILS)]
    cols += [(ns == 0) * T, P0 * (X['manques'] > 0), P0 * X['charge']]
    return np.column_stack(cols)


def fam_f(X, j, fit, cfg, pk, ctx):
    Mh, mcoef, mb0 = minutes_modele(X, fit, D_LAMBDA[0], ctx)
    G, tab = groupe_a(X, j, fit, 'M', pk)
    A = variables_combine(X, j, G, Mh, pk)
    coef, b0 = ridge(A[fit], X['v'][fit, j], cfg)
    return borner(A @ coef + b0, j), {'penalite': cfg, 'coef': [round(float(c), 6) for c in coef],
                                      'constante': round(b0, 6), 'groupe': tab['table']}


FAM = {'a': fam_a, 'b': fam_b, 'c': fam_c, 'd': fam_d, 'e': fam_e, 'f': fam_f}
GRILLE = {'a': [(b, k, k0, f) for b in A_BASES for k in A_K for k0 in A_K0 for f in A_FORMES],
          'b': list(B_K), 'c': list(C_W), 'd': list(D_LAMBDA),
          'e': [(f, k) for f in E_FORMES for k in E_K], 'f': list(F_LAMBDA)}


def choisir_centre(X, j, fit, val, pk, ctx):
    """Sur la validation : le meilleur réglage de chaque famille, puis la meilleure famille. Rend
    {'famille', 'reglages': {famille: réglage}, 'gains_validation': {famille: gain %}}."""
    y, p0 = X['v'][val, j], X['P0'][val, j]
    regl, gains = {}, {}
    for fam in FAMILLES:
        best = None
        for cfg in GRILLE[fam]:
            p, _ = FAM[fam](X, j, fit, cfg, pk, ctx)
            g = gain_simple(y, p0, p[val])
            if best is None or g > best[0] + 1e-12:
                best = (g, cfg)
        gains[fam], regl[fam] = round(float(best[0]), 3), best[1]
    fam = max(FAMILLES, key=lambda f: (gains[f], -FAMILLES.index(f)))
    return {'famille': fam, 'reglages': regl, 'gains_validation': gains}


def appliquer_centre(X, j, par, pk='prof_fin', Mh=None):
    """Fonction pure prête à brancher : la valeur centrale d'une famille à partir de ses paramètres appris (ceux de
    la sortie json, clé « brancher »), sans rien réapprendre. Mh : minutes du modèle (famille f)."""
    fam, p0 = par['famille'], X['P0'][:, j]
    if fam == 'a':
        g = par['groupe']
        case = X['tr_min'] if g['forme'] == 'M' else (X[pk] + 1) * 3 + X['rang']
        G = np.asarray(g['table'], float)[case]
        Np = X['Np']
        prev = np.where(Np > 0, np.nan_to_num(X['prev'][:, j]), 0.0)
        prior = (Np * prev + par['K0'] * G) / (Np + par['K0'])
        ns = X['ns']
        w = ns / (ns + par['K']) if par['K'] > 0 else (ns > 0).astype(float)
        return borner(prior + w * (X[par['base']][:, j] - prior), j)
    if fam in ('b', 'e'):
        if fam == 'b':
            case = X['phase'] * 3 + X['rang']
        elif par['forme'] == 'R':
            case = X['rang'] * 10 + X['cl_ecart'] * 2 + (X['dom'] > 0.5)
        else:
            case = (X[pk] + 1) * 5 + X['cl_ecart']
        case = np.asarray(case, dtype=int)
        if 'ajout' in par:
            return p0 + np.asarray(par['ajout'], float)[case]
        return borner(p0 * np.asarray(par['facteur'], float)[case], j)
    if fam == 'c':
        d = X[f"d{par['w']}"]
        cols = [d[:, j]] + ([d[:, 0] * _rapport(X['T'][:, j], X['T'][:, 0])] if j != 0 else [])
        return borner(p0 + np.column_stack(cols) @ np.asarray(par['beta'], float), j)
    if fam == 'd':
        m = np.maximum(variables_minutes(X) @ np.asarray(par['coef'], float) + par['constante'], 0.0)
        if j == 0:
            return m
        ref = X['mnref'][:, j]
        return borner(p0 * np.where(ref > 1.0, np.clip(m / np.where(ref > 1.0, ref, 1.0), 0.5, 2.0), 1.0), j)
    if fam == 'f':
        G = np.asarray(par['groupe'], float)[X['tr_min']]
        return borner(variables_combine(X, j, G, Mh, pk) @ np.asarray(par['coef'], float) + par['constante'], j)
    raise ValueError(fam)


def prevoir_783(M, regle_j, regle_eq, C, doc, matchs=None, avec_petits=False):
    """PRÊT À BRANCHER (rien ne l'appelle encore). M : les matchs joués + les matchs à venir (« futur », comme dans
    previsions.construire) ; C : complements(dossier brut) ; doc : la sortie json de cette étude. Rend, pour chaque
    ligne (indice du match, id du joueur) des matchs demandés (tous si matchs est None) et pour chaque statistique
    qui a quelque chose de retenu dans SA compétition :
        {stat: [valeur, bas 80 %, haut 80 %, bas 50 %, haut 50 %, régularité r, 1 si la valeur est le nouveau centre]}.
    Les autres statistiques n'y sont pas : elles gardent l'affichage actuel. avec_petits=True ajoute les « gains réels
    mais sous le seuil » (clé « brancher_si_seuil_0_5 ») : à n'utiliser que si Lucas décide d'un seuil de 0,5 %."""
    R = EP.possessions_simulees(M, regle_eq['demi_vie'], regle_eq['reduction'], regle_eq['poids_moyenne'], regle_eq['avantage'])
    D = bases(M, regle_j)
    contexte(M, D, C, R)
    D['prof_fin'] = profil_lignes(M, D, profils_782(M), np.asarray(doc['profils_centres'], float))
    out = {}
    for comp in COMPS:
        br = dict(doc['brancher'].get(comp) or {})
        if avec_petits:
            b2 = (doc.get('brancher_si_seuil_0_5') or {}).get(comp) or {}
            br['centres'] = {**(br.get('centres') or {}), **(b2.get('centres') or {})}
            br['fourchettes'] = {**(br.get('fourchettes') or {}), **(b2.get('fourchettes') or {})}
        fo_tout = br.get('fourchettes') or {}
        if not fo_tout:
            continue
        X = sous(D, D['comp'] == comp)
        if not len(X['i']):
            continue
        mi = br['minutes']
        Mh = np.maximum(variables_minutes(X) @ np.asarray(mi['modele']['coef'], float) + mi['modele']['constante'], 0.0)
        garde = np.ones(len(X['i']), dtype=bool) if matchs is None else np.isin(X['i'], list(matchs))
        reg_min = {}

        def regularite_minutes(nomc, hv, K):
            """Régularité des minutes autour du centre « actuel » (P0) ou « nouveau », même demi-vie et même K."""
            if (nomc, hv, K) not in reg_min:
                c = X['P0'][:, 0] if nomc == 'actuel' else appliquer_centre(X, 0, mi['centre_nouveau'], 'prof_fin', Mh)
                z = ecart_standardise(c, X['v'][:, 0] - c, mi['echelle_' + nomc])
                reg_min[(nomc, hv, K)] = regularite(*regularites(X['pid'], z, X['futur'], hv), K)
            return reg_min[(nomc, hv, K)]

        for s, fo in fo_tout.items():
            j = IDX[s]
            nouveau = fo['centre'] == 'nouveau'
            c = appliquer_centre(X, j, br['centres'][s], 'prof_fin', Mh) if nouveau else X['P0'][:, j]
            z = ecart_standardise(c, X['v'][:, j] - c, fo['echelle'])
            r = regularite(*regularites(X['pid'], z, X['futur'], fo['demi_vie']), fo['K'])
            rm = regularite_minutes(fo['centre'], fo['demi_vie'], fo['K']) if fo['table']['forme'] == 'RM' else None
            F = appliquer_fourchettes(fo['table'], c, r, rm, j == J_EVAL)
            for t in np.where(garde)[0]:
                out.setdefault((int(X['i'][t]), X['pid'][t]), {})[s] = [
                    float(c[t]), float(F[t, 0]), float(F[t, 3]), float(F[t, 1]), float(F[t, 2]), float(r[t]), int(nouveau)]
    return out


def charger_sortie(chemin=None):
    with open(chemin or SORTIE, encoding='utf-8') as f:
        return json.load(f)


# ================================================================================================= partie 2 : fourchettes
def bornes_deciles(c):
    """Les 9 coupures des déciles de la valeur attendue."""
    return np.quantile(np.asarray(c, float), np.linspace(0.1, 0.9, 9))


def decile(c, bornes):
    """Numéro de décile (0 à 9) : le premier dont la borne haute est ≥ c (comme la table du paquet 748)."""
    return np.searchsorted(np.asarray(bornes, float), c, side='left')


def echelle(c, e, fit):
    """Écart absolu moyen par décile de la valeur attendue : {'bornes': [9], 'echelle': [10]}."""
    b = bornes_deciles(c[fit])
    d = decile(c, b)
    s = np.bincount(d[fit], np.abs(e[fit]), minlength=10) / np.maximum(np.bincount(d[fit], minlength=10), 1)
    return {'bornes': [float(x) for x in b], 'echelle': [float(x) for x in s]}


def ecart_standardise(c, e, ech):
    """z = |écart| / écart absolu moyen du décile (1 si l'échelle du décile est nulle)."""
    s = np.asarray(ech['echelle'])[decile(c, ech['bornes'])]
    return np.where(s > 1e-9, np.abs(e) / np.where(s > 1e-9, s, 1.0), 1.0)


def regularites(cles, z, futur, demi_vie):
    """Pour chaque ligne (dans l'ordre des dates), la somme pondérée S des z PRÉCÉDENTS du même joueur (clé) et son
    poids W. z : (n,) ou (n, k). Une ligne « futur » lit sans rien ajouter. La régularité est (S + K) / (W + K)."""
    lam = 0.5 ** (1.0 / demi_vie)
    z = np.asarray(z, float)
    S, W = np.zeros_like(z), np.zeros(len(z))
    etat = {}
    for t in range(len(z)):
        e = etat.get(cles[t])
        if e is not None:
            S[t], W[t] = e[0], e[1]
        if futur[t]:
            continue
        if e is None:
            etat[cles[t]] = [z[t] * 1.0, 1.0]
        else:
            e[0] = e[0] * lam + z[t]
            e[1] = e[1] * lam + 1.0
    return S, W


def regularite(S, W, K):
    """r = (S + K) / (W + K) : 1 sans passé ; < 1 = plus régulier que les joueurs du même niveau attendu."""
    W = np.asarray(W, float)
    return (np.asarray(S, float) + K) / ((W[:, None] if np.ndim(S) == 2 else W) + K)


def classes(r, rm, tab):
    """Numéro de classe de régularité d'après la table (formes U, R, RM)."""
    cl = np.searchsorted(np.asarray(tab['coupes_r'], float), r, side='left')
    if tab['forme'] == 'RM':
        cl = cl * 2 + (np.asarray(rm) > tab['coupe_minutes'])
    return cl


def apprendre_fourchettes(c, e, r, rm, fit, forme, niveaux=NIVEAUX):
    """Table des quantiles de l'écart (réel − attendu) par décile de la valeur attendue × classe de régularité.
    forme 'U' : le décile seul (témoin, méthode 748) ; 'R' : 5 classes de r ; 'RM' : 3 classes de r × 2 de régularité
    des minutes. Une case de moins de MIN_CASE cas prend les quantiles de son décile."""
    c, e = np.asarray(c, float), np.asarray(e, float)
    tab = {'forme': forme, 'bornes': [float(x) for x in bornes_deciles(c[fit])], 'niveaux': list(niveaux)}
    if forme == 'U':
        tab['coupes_r'], ncl = [], 1
    elif forme == 'R':
        tab['coupes_r'], ncl = [float(x) for x in np.quantile(r[fit], [0.2, 0.4, 0.6, 0.8])], 5
    else:
        tab['coupes_r'], ncl = [float(x) for x in np.quantile(r[fit], [1 / 3, 2 / 3])], 6
        tab['coupe_minutes'] = float(np.median(rm[fit]))
    d = decile(c, tab['bornes'])[fit]
    cl = classes(r[fit] if r is not None else np.zeros(fit.sum()), rm[fit] if rm is not None else None, tab) \
        if forme != 'U' else np.zeros(int(fit.sum()), dtype=int)
    ef = e[fit]
    Q = []
    for a in range(10):
        da = d == a
        base = [float(x) for x in np.quantile(ef[da], niveaux)] if da.any() else [0.0] * len(niveaux)
        ligne = []
        for b in range(ncl):
            x = ef[da & (cl == b)]
            ligne.append([float(v) for v in np.quantile(x, niveaux)] if len(x) >= MIN_CASE else base)
        Q.append(ligne)
    tab['q'] = Q
    return tab


def appliquer_fourchettes(tab, c, r=None, rm=None, negatif=False):
    """Bornes de la fourchette pour chaque ligne : tableau (n, niveaux) de valeur attendue + quantile, borné à 0 sauf
    si negatif (l'évaluation)."""
    c = np.atleast_1d(np.asarray(c, float))
    d = np.minimum(decile(c, tab['bornes']), 9)
    cl = classes(np.atleast_1d(r), None if rm is None else np.atleast_1d(rm), tab) if tab['forme'] != 'U' \
        else np.zeros(len(c), dtype=int)
    out = c[:, None] + np.asarray(tab['q'], float)[d, cl]
    return out if negatif else np.maximum(out, 0.0)


def fourchette_783(tab, c, r=1.0, rm=1.0, negatif=False, niveau=80):
    """Fonction pure prête à brancher : (bas, haut) de la fourchette « 8 fois sur 10 » (niveau=80) ou « 1 fois sur 2 »
    (niveau=50) pour une valeur attendue c, une régularité r du joueur (et rm, celle de ses minutes, forme RM)."""
    b = appliquer_fourchettes(tab, [c], [r], [rm], negatif)[0]
    return (float(b[0]), float(b[3])) if niveau == 80 else (float(b[1]), float(b[2]))


def mesurer_fourchettes(F, y, tr, grappe=None):
    """Couverture 80 % et 50 % (globale et par tranche de régularité 0/1/2), largeur moyenne et médiane."""
    def cv(lo, hi, m=None):
        x = (lo <= y) & (y <= hi)
        return round(100 * float(x.mean() if m is None else x[m].mean()), 2) if (m is None or m.any()) else None
    l80, l50 = F[:, 3] - F[:, 0], F[:, 2] - F[:, 1]
    return {'n': int(len(y)), 'couverture_80': cv(F[:, 0], F[:, 3]),
            'couverture_80_tranches': [cv(F[:, 0], F[:, 3], tr == k) for k in range(3)],
            'couverture_50': cv(F[:, 1], F[:, 2]),
            'couverture_50_tranches': [cv(F[:, 1], F[:, 2], tr == k) for k in range(3)],
            'largeur_moyenne_80': round(float(l80.mean()), 3), 'largeur_mediane_80': round(float(np.median(l80)), 2),
            'largeur_mediane_80_tranches': [round(float(np.median(l80[tr == k])), 2) if (tr == k).any() else None for k in range(3)],
            'largeur_moyenne_50': round(float(l50.mean()), 3), 'largeur_mediane_50': round(float(np.median(l50)), 2),
            'largeur_mediane_50_tranches': [round(float(np.median(l50[tr == k])), 2) if (tr == k).any() else None for k in range(3)]}


def court(m):
    """L'essentiel d'une mesure (pour une sortie petite)."""
    return {k: m[k] for k in ('couverture_80', 'couverture_80_tranches', 'largeur_moyenne_80', 'largeur_mediane_80')}


def dans_cible(m, cible=CIBLE_80, cle='couverture_80'):
    v = [m[cle]] + list(m[cle + '_tranches'])
    return all(x is not None and cible[0] <= x <= cible[1] for x in v)


def ecart_cible(m, cible=CIBLE_80, cle='couverture_80'):
    v = [m[cle]] + [x for x in m[cle + '_tranches'] if x is not None]
    return max(max(cible[0] - x, x - cible[1], 0.0) for x in v)


def preparer_regularite(X, j, c, fit):
    """Échelle (sur fit), z de la statistique j autour du centre c, et sommes S, W pour chaque demi-vie."""
    e = X['v'][:, j] - c
    ech = echelle(c, e, fit)
    z = ecart_standardise(c, e, ech)
    return ech, {hv: regularites(X['pid'], z, X['futur'], hv) for hv in R_DEMI_VIES}


def tranches_r(r, fit):
    """Tiers de régularité (0 = réguliers, 1 = moyens, 2 = irréguliers) et leurs coupures apprises."""
    q = np.quantile(r[fit], [1 / 3, 2 / 3])
    return np.searchsorted(q, r, side='left'), [float(x) for x in q]


def choisir_fourchette(X, j, c, fit, val, SW, SWmin):
    """Le réglage (demi-vie, K, forme) de plus petite largeur moyenne sur la validation parmi ceux dans la cible."""
    y, e = X['v'][:, j], X['v'][:, j] - c
    essais = []
    for hv in R_DEMI_VIES:
        for K in R_K:
            r = regularite(*SW[hv], K)
            rm = regularite(*SWmin[hv], K)
            tr, _ = tranches_r(r, fit)
            for forme in R_FORMES:
                tab = apprendre_fourchettes(c, e, r, rm, fit, forme)
                F = appliquer_fourchettes(tab, c[val], r[val], rm[val], j == J_EVAL)
                m = mesurer_fourchettes(F, y[val], tr[val])
                essais.append(((hv, K, forme), m))
    ok = [x for x in essais if dans_cible(x[1])]
    if ok:
        cfg, m = min(ok, key=lambda x: x[1]['largeur_moyenne_80'])
    else:
        cfg, m = min(essais, key=lambda x: (ecart_cible(x[1]), x[1]['largeur_moyenne_80']))
    return cfg, m, bool(ok)


def fourchettes_finales(X, j, c, fit, cfg, SW, SWmin):
    """Table apprise sur fit avec le réglage choisi ; rend (table, bornes pour toutes les lignes, r, rm, tranche)."""
    hv, K, forme = cfg
    r, rm = regularite(*SW[hv], K), regularite(*SWmin[hv], K)
    tab = apprendre_fourchettes(c, X['v'][:, j] - c, r, rm, fit, forme)
    tr, coupes = tranches_r(r, fit)
    tab['tiers_r'] = coupes
    F = appliquer_fourchettes(tab, c, r, rm, j == J_EVAL)
    return tab, F, r, rm, tr


def fourchette_affichee(X, j, regle_j):
    """La fourchette affichée aujourd'hui (previsions.py) : table 748 pour une statistique retenue, quantiles 10/90 des
    matchs de la saison du joueur sinon. Rend (bas, haut)."""
    s = NOMS[j]
    c = X['P0'][:, j]
    if regle_j[s].get('retenu'):
        Q = regle_j[s]['fourchettes']
        hauts = np.array([q[1] for q in Q[:-1]])
        d = np.searchsorted(hauts, c, side='left')
        lo, hi = c + np.array([q[2] for q in Q])[d], c + np.array([q[3] for q in Q])[d]
    else:
        lo, hi = _ou(X['q10s'][:, j], c), _ou(X['q90s'][:, j], c)
    if j != J_EVAL:
        lo, hi = np.maximum(lo, 0), np.maximum(hi, 0)
    return lo, hi


def verdict_fourchette(m, m0, dl, se, val_plus_courte):
    """La règle de la partie 2. m : mesures du candidat ; m0 : celles du témoin W0 ; dl ± se : largeur moyenne gagnée."""
    return bool(m['n'] >= SEUIL_N and dans_cible(m) and dl > 0 and dl > SEUIL_ET * se and val_plus_courte)


# ================================================================================================= partie 4
def table_loi(c, e, cl, ncl, fit):
    """Quantiles 2 % → 98 % des écarts par décile × classe (pour P(au moins N)) ; case trop petite → le décile."""
    b = bornes_deciles(c[fit])
    d = decile(c, b)
    Q = {}
    for a in range(10):
        da = fit & (d == a)
        base = np.quantile(e[da], EQ.QS) if da.any() else np.zeros(len(EQ.QS))
        for k in range(ncl):
            x = e[da & (cl == k)]
            Q[(a, k)] = np.quantile(x, EQ.QS) if len(x) >= MIN_CASE else base
    return b, Q


def p_au_moins(b, Q, c, cl, n):
    """P(réel ≥ n) pour une valeur attendue c et une classe cl (même lecture que EQ.p_au_moins)."""
    q = Q[(int(min(decile(c, b), 9)), int(cl))]
    return EQ.p_au_moins([[-math.inf, math.inf] + list(q)], c, n)


def controle_serie(X, j, k, L, N, test, b, Q, cl, p_serie, y_serie, se_serie):
    """Descriptif ajouté APRÈS le jugement (ne change aucun verdict) : les joueurs SANS série à qui la loi annonçait la
    même probabilité (tranches de 5 points de %). Sépare ce qui vient de la série de ce qui vient de la loi : l'effet
    propre de la série = fréquence réelle en série − fréquence réelle, à probabilité annoncée égale, sans série."""
    mn = X[f'min{L}'][:, k]
    tem = np.where(test & ~np.isnan(mn) & (mn < N) & (X['P0'][:, j] >= 0.6 * N))[0]
    if len(tem) < 200:
        return {'n': int(len(tem))}
    pt = np.array([p_au_moins(b, Q, float(X['P0'][t, j]), cl[t], N) for t in tem])
    yt = (X['v'][tem, j] >= N).astype(float)
    bs, bt = np.minimum((p_serie * 20).astype(int), 19), np.minimum((pt * 20).astype(int), 19)
    ns = np.bincount(bs, minlength=20).astype(float)
    nt = np.bincount(bt, minlength=20).astype(float)
    ft = np.bincount(bt, yt, minlength=20) / np.maximum(nt, 1)
    ok = (ns > 0) & (nt >= 30)
    if ns[ok].sum() < 0.5 * ns.sum():
        return {'n': int(len(tem)), 'part_comparable_pct': round(100 * float(ns[ok].sum() / ns.sum()), 1)}
    w = ns[ok] / ns[ok].sum()
    reel_s = float(np.bincount(bs, y_serie, minlength=20)[ok].sum() / ns[ok].sum())
    reel_t = float((w * ft[ok]).sum())
    se_t = math.sqrt(float((w ** 2 * ft[ok] * (1 - ft[ok]) / nt[ok]).sum()))
    return {'n': int(len(tem)), 'part_comparable_pct': round(100 * float(ns[ok].sum() / ns.sum()), 1),
            'reel_en_serie_pct': round(100 * reel_s, 2), 'reel_sans_serie_meme_annonce_pct': round(100 * reel_t, 2),
            'effet_propre_pts': round(100 * (reel_s - reel_t), 2),
            'erreur_type_pts': round(100 * math.sqrt(se_serie ** 2 + se_t ** 2), 2)}


def etude_series(X, fit, test, lois):
    """Pour chaque série (statistique, seuil, longueur) : fréquence réelle de « la série continue » et probabilité
    annoncée par chaque loi, sur les lignes de test en série. lois : {nom: {stat: (bornes, Q, classes par ligne)}}."""
    out = []
    for L in SERIES_L:
        for s, N in SERIES:
            j, k = IDX[s], SERIES_STATS.index(s)
            en_serie = test & (X[f'min{L}'][:, k] >= N)
            idx = np.where(en_serie)[0]
            if len(idx) < 30:
                out.append({'stat': s, 'seuil': N, 'longueur': L, 'n': int(len(idx))})
                continue
            y = (X['v'][idx, j] >= N).astype(float)
            ligne = {'stat': s, 'seuil': N, 'longueur': L, 'n': int(len(idx)), 'reel_pct': round(100 * float(y.mean()), 2),
                     'attendu_moyen': round(float(X['P0'][idx, j].mean()), 2)}
            for nom, par in lois.items():
                b, Q, cl = par[s]
                p = np.array([p_au_moins(b, Q, float(X['P0'][t, j]), cl[t], N) for t in idx])
                m, se = moyenne_grappes(y - p, X['i'][idx])
                ligne[nom] = {'annonce_pct': round(100 * float(p.mean()), 2), 'ecart_pts': round(100 * m, 2),
                              'erreur_type_pts': round(100 * se, 2)}
                if nom == 'loi_par_decile':
                    ligne['controle_sans_serie'] = controle_serie(X, j, k, L, N, test, b, Q, cl, p, y, se)
            out.append(ligne)
    return out


def etude_etiquettes(X, fit, test, r_points, ech):
    """Les deux étiquettes « valeur sûre / inconstant » (CV rétréci des points par 40 minutes ; régularité r) : écart
    absolu standardisé z au match suivant, par tiers, sur les lignes de test."""
    j = IDX['points']
    c = X['P0'][:, j]
    z = ecart_standardise(c, X['v'][:, j] - c, ech)
    cvm = float(np.nanmean(X['cv15'][fit]))
    n15 = X['n15']
    cv = np.where(np.isnan(X['cv15']), np.nan, (n15 * np.nan_to_num(X['cv15']) + CV_POIDS * cvm) / (n15 + CV_POIDS))
    out = {}
    for nom, x in (('cv', cv), ('r', r_points)):
        ok = ~np.isnan(x)
        q = np.quantile(x[fit & ok], [1 / 3, 2 / 3])
        tr = np.where(ok, np.searchsorted(q, np.nan_to_num(x), side='left'), -1)
        lignes = []
        for k, lib in enumerate(('valeurs sûres', 'moyens', 'inconstants')):
            m = test & (tr == k)
            mz, se = moyenne_grappes(z[m], X['i'][m])
            lignes.append({'tiers': lib, 'n': int(m.sum()), 'z_moyen': round(mz, 4), 'erreur_type': round(se, 4),
                           'attendu_moyen': round(float(c[m].mean()), 2) if m.any() else None,
                           'ecart_absolu_moyen_points': round(float(np.abs(X['v'][m, j] - c[m]).mean()), 3) if m.any() else None})
        d = lignes[2]['z_moyen'] - lignes[0]['z_moyen']
        se = math.sqrt(lignes[2]['erreur_type'] ** 2 + lignes[0]['erreur_type'] ** 2)
        mm = test & (tr >= 0)
        cor = float(np.corrcoef(x[mm], z[mm])[0, 1]) if mm.sum() > 10 else None
        out[nom] = {'coupes': [round(float(v), 4) for v in q], 'tiers': lignes, 'ecart_inconstants_moins_surs': round(d, 4),
                    'erreur_type': round(se, 4), 'correlation_etiquette_z': round(cor, 4) if cor is not None else None}
    return out


# ================================================================================================= descriptif
def descriptif(X, m, C=None):
    """Réel / prévu par moment de la saison (et par rang) ; progression ; constat 13–17 points selon n."""
    out = {'phases': {}, 'progression': {}, 'annonces_13_17': {}}
    lib_ph = ('début de saison régulière', 'milieu', 'fin', 'phases suivantes')
    lib_rg = ('banc', 'rotation', 'clé')
    for s in ('minutes', 'points', 'rebonds', 'passes', 'evaluation'):
        j = IDX[s]
        d = {}
        for ph in range(4):
            a = m & (X['phase'] == ph)
            if not a.any():
                continue
            e, se = moyenne_grappes(X['v'][a, j] - X['P0'][a, j], X['i'][a])
            d[lib_ph[ph]] = {'n': int(a.sum()), 'reel_sur_prevu': round(float(X['v'][a, j].sum() / X['P0'][a, j].sum()), 4),
                             'ecart': round(e, 3), 'erreur_type': round(se, 3),
                             'par_rang': {lib_rg[k]: round(float(X['v'][a & (X['rang'] == k), j].sum()
                                                                / max(1e-9, X['P0'][a & (X['rang'] == k), j].sum())), 4)
                                          for k in range(3) if (a & (X['rang'] == k)).any()}}
        out['phases'][s] = d
    j = IDX['points']
    ok = m & (X['ns'] >= 10)
    if ok.sum() > 100:
        d5 = X['d5'][:, j]
        q = np.quantile(d5[ok], [1 / 3, 2 / 3])
        for k, lib in enumerate(('en recul (5 derniers matchs sous sa moyenne)', 'stable', 'en progrès (au-dessus)')):
            a = ok & (np.searchsorted(q, d5, side='left') == k)
            e, se = moyenne_grappes(X['v'][a, j] - X['T'][a, j], X['i'][a])
            out['progression'][lib] = {'n': int(a.sum()), 'ecart_5_derniers_vs_saison': round(float(d5[a].mean()), 2),
                                       'match_suivant_moins_moyenne_saison': round(e, 3), 'erreur_type': round(se, 3),
                                       'part_de_l_ecart_qui_reste_pct': round(100 * e / float(d5[a].mean()), 1)
                                       if abs(float(d5[a].mean())) > 0.2 else None}
    T = X['T'][:, j]
    for lib, a in (('tous', m & (T >= 13) & (T <= 17)), ('1 à 3 matchs joués', m & (T >= 13) & (T <= 17) & (X['ns'] >= 1) & (X['ns'] <= 3)),
                   ('4 à 8', m & (T >= 13) & (T <= 17) & (X['ns'] >= 4) & (X['ns'] <= 8)),
                   ('9 à 15', m & (T >= 13) & (T <= 17) & (X['ns'] >= 9) & (X['ns'] <= 15)),
                   ('16 et plus', m & (T >= 13) & (T <= 17) & (X['ns'] >= 16))):
        if a.sum() < 30:
            continue
        d = {'n': int(a.sum()), 'moyenne_saison': round(float(T[a].mean()), 2), 'reel': round(float(X['v'][a, j].mean()), 2)}
        if C is not None:
            d['nouvelle_valeur'] = round(float(C[a].mean()), 2)
        out['annonces_13_17'][lib] = d
    return out


def plancher_minutes(X, fit, test, stats=('points', 'rebonds', 'passes', 't3_reussis', 'evaluation')):
    """Descriptif, pour situer le plafond : la fourchette qu'on aurait si l'on connaissait À L'AVANCE les minutes
    exactes du joueur (impossible en vrai : c'est le match lui-même). Centre « oracle » = P0 × minutes réelles /
    minutes sous-entendues par P0 (rapport borné 0,2–3) ; même méthode de fourchette (décile seul)."""
    out = {}
    for s in stats:
        j = IDX[s]
        p0, y, ref = X['P0'][:, j], X['v'][:, j], X['mnref'][:, j]
        r = np.where(ref > 1.0, np.clip(X['v'][:, 0] / np.where(ref > 1.0, ref, 1.0), 0.2, 3.0), 1.0)
        d = {}
        for nom, c in (('actuelle', p0), ('minutes_connues', p0 * r)):
            t = apprendre_fourchettes(c, y - c, None, None, fit, 'U')
            F = appliquer_fourchettes(t, c[test], negatif=j == J_EVAL)
            d[nom] = {'couverture_80': round(100 * float(((F[:, 0] <= y[test]) & (y[test] <= F[:, 3])).mean()), 2),
                      'largeur_mediane_80': round(float(np.median(F[:, 3] - F[:, 0])), 2),
                      'largeur_moyenne_80': round(float((F[:, 3] - F[:, 0]).mean()), 3),
                      'largeur_mediane_50': round(float(np.median(F[:, 2] - F[:, 1])), 2),
                      'eam': round(float(np.abs(y[test] - c[test]).mean()), 4)}
        out[s] = d
    return out


def arr(x, n=3):
    return [arr(v, n) for v in x] if isinstance(x, (list, tuple, np.ndarray)) else round(float(x), n)


def table_json(tab):
    t = {k: v for k, v in tab.items() if k != 'q'}
    for k in ('bornes', 'coupes_r', 'tiers_r'):
        if k in t:
            t[k] = arr(t[k], 4)
    if 'coupe_minutes' in t:
        t['coupe_minutes'] = round(t['coupe_minutes'], 4)
    t['q'] = arr(tab['q'], 4)
    return t


# ================================================================================================= programme
def preparer(dossier):
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        rc = json.load(f)['candidat']
    M = EJ.charger_joueurs(dossier)
    C = complements(dossier)
    R = EP.possessions_simulees(M, rc['demi_vie'], rc['reduction'], rc['poids_moyenne'], rc['avantage'])
    D = bases(M, regle_j)
    contexte(M, D, C, R)
    PR = profils_782(M)
    cv, cf = centres_profils(PR, SOUS_APPRENDRE), centres_profils(PR, APPRENDRE)
    D['prof_val'] = profil_lignes(M, D, PR, cv)
    D['prof_fin'] = profil_lignes(M, D, PR, cf)
    return M, D, regle_j, cf


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    sans_jugement = '--sans-jugement' in argv
    dossier = args[0] if args else os.path.join(ICI, 'brut')
    sortie = args[1] if len(args) > 1 else SORTIE
    M, D, regle_j, centres = preparer(dossier)
    print(f"{len(M)} matchs, {len(D['i'])} lignes de joueurs", flush=True)
    out = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 783,
           'regle': "par statistique et par compétition, témoin = prévision affichée aujourd'hui (P0). Valeur centrale : "
                    "6 familles (rétrécissement, moment de la saison, tendance, minutes, profil et contexte, combinaison), "
                    "la meilleure sur la validation 2015-16 → 2019-20 est jugée une fois sur 2020-21 → 2025-26 ; retenue si "
                    "≥ 1000 cas, gain d'EAM ≥ 2 % (seuil du 748), > 3 erreurs types, positif en validation ; « gain réel mais "
                    "sous le seuil » si 0,5 % ≤ gain < 2 %. Fourchettes personnalisées (régularité du joueur) : retenues si "
                    "couverture 79–82 % globalement et par tiers de régularité, largeur moyenne plus courte que la méthode "
                    "actuelle (> 3 erreurs types), aussi en validation. Fourchette 1 fois sur 2 : 48–52 %.",
           'lecture': {'tranches': ['réguliers', 'moyens', 'irréguliers'],
                       'fourchette': "table : bornes = 9 coupures des déciles de la valeur attendue ; coupes_r = coupures de "
                                     "la régularité r ; q[décile][classe] = [q10, q25, q75, q90] de l'écart réel − attendu ; "
                                     "forme RM : classe = classe de r × 2 + (régularité des minutes > coupe_minutes)",
                       'regularite': "r = (Σ λ^k z_k + K) / (Σ λ^k + K), z = |réel − attendu| / echelle[décile], λ = 0,5^(1/demi-vie)"},
           'donnees': {'matchs': len(M), 'lignes': int(len(D['i']))},
           'stats': {c: {} for c in COMPS}, 'valeurs_sures': {}, 'series': {}, 'descriptif': {}, 'exemples': {},
           'brancher': {c: {} for c in COMPS}, 'brancher_si_seuil_0_5': {c: {} for c in COMPS}}
    resume = {'centre_retenu': [], 'centre_petit': [], 'fourchette_actuel': [], 'fourchette_nouveau': [], 'fourchette_50': []}
    for comp in COMPS:
        X = sous(D, D['comp'] == comp)
        n = len(X['i'])
        m_sous, m_val, m_app = masque(X, SOUS_APPRENDRE), masque(X, VALIDATION), masque(X, APPRENDRE)
        m_jug, m_ex = masque(X, JUGER), (X['saison'] == EXEMPLES)
        print(f"== {NOM_COMP[comp]} : {n} lignes · apprentissage {int(m_app.sum())} · validation {int(m_val.sum())}"
              + ('' if sans_jugement else f" · jugées {int(m_jug.sum())}"), flush=True)
        ctx_v, ctx_f = {}, {}
        Cnouv = np.zeros((n, NS))
        garde = {}
        for j, s in enumerate(NOMS):
            # ---------------- partie 1 : choix sur la validation, puis réapprentissage et jugement
            ch = choisir_centre(X, j, m_sous, m_val, 'prof_val', ctx_v)
            fam = ch['famille']
            pv, _ = FAM[fam](X, j, m_sous, ch['reglages'][fam], 'prof_val', ctx_v)
            val = gain_eam(X['v'][m_val, j], X['P0'][m_val, j], pv[m_val], X['i'][m_val])
            pf, par = FAM[fam](X, j, m_app, ch['reglages'][fam], 'prof_fin', ctx_f)
            Cnouv[:, j] = pf
            st = {'centre': {'famille': fam, 'libelle': LIB_FAMILLE[fam], 'reglage': ch['reglages'][fam],
                             'gains_validation_par_famille': ch['gains_validation'], 'validation': val,
                             '_reglages': ch['reglages']}}
            # ---------------- partie 2 : réglage des fourchettes sur la validation (deux centres)
            F = {}
            for nomc, cv_, cf_ in (('actuel', X['P0'][:, j], X['P0'][:, j]), ('nouveau', pv, pf)):
                ech_v, SW_v = preparer_regularite(X, j, cv_, m_sous)
                if j == 0:
                    SWm_v = SW_v
                    garde[('min_v', nomc)] = SW_v
                else:
                    SWm_v = garde[('min_v', nomc)]
                cfg, mv, okv = choisir_fourchette(X, j, cv_, m_sous, m_val, SW_v, SWm_v)
                t0 = apprendre_fourchettes(X['P0'][:, j], X['v'][:, j] - X['P0'][:, j], None, None, m_sous, 'U')
                tr_v, _ = tranches_r(regularite(*SW_v[cfg[0]], cfg[1]), m_sous)
                m0v = mesurer_fourchettes(appliquer_fourchettes(t0, X['P0'][m_val, j], negatif=j == J_EVAL), X['v'][m_val, j], tr_v[m_val])
                ech_f, SW_f = preparer_regularite(X, j, cf_, m_app)
                if j == 0:
                    SWm_f = SW_f
                    garde[('min_f', nomc)] = SW_f
                else:
                    SWm_f = garde[('min_f', nomc)]
                tab, FF, r, rm, tr = fourchettes_finales(X, j, cf_, m_app, cfg, SW_f, SWm_f)
                F[nomc] = {'cfg': cfg, 'val': mv, 'val_temoin': m0v, 'val_dans_cible': okv, 'tab': tab, 'F': FF, 'r': r,
                           'rm': rm, 'tr': tr, 'ech': ech_f, 'c': cf_}
            st['_F'] = F
            st['_par'] = par
            out['stats'][comp][s] = st
            print(f"  {s:18s} validation : {fam} ({LIB_FAMILLE[fam]}) {val.get('gain_pct')} % ± {val.get('erreur_type_pct')} · "
                  f"familles {ch['gains_validation']} · fourchette actuel {F['actuel']['cfg']} "
                  f"{F['actuel']['val']['largeur_moyenne_80']} contre {F['actuel']['val_temoin']['largeur_moyenne_80']} "
                  f"(couv. {F['actuel']['val']['couverture_80']} {F['actuel']['val']['couverture_80_tranches']})", flush=True)
        if sans_jugement:
            for s in NOMS:
                out['stats'][comp][s].pop('_F'), out['stats'][comp][s].pop('_par')
            continue
        # ================================================================ JUGEMENT (une seule fois)
        y_all = X['v']
        for j, s in enumerate(NOMS):
            st = out['stats'][comp][s]
            F, par = st.pop('_F'), st.pop('_par')
            ce = st['centre']
            fam = ce['famille']
            jug = gain_eam(y_all[m_jug, j], X['P0'][m_jug, j], Cnouv[m_jug, j], X['i'][m_jug])
            ce['juge'] = jug
            ce['verdict'] = verdict_centre(jug, ce['validation'].get('gain_pct'))
            # fourchettes : témoin W0 (méthode 748 autour de P0, réapprise sur l'apprentissage de la compétition)
            p0 = X['P0'][:, j]
            t0 = apprendre_fourchettes(p0, y_all[:, j] - p0, None, None, m_app, 'U')
            F0 = appliquer_fourchettes(t0, p0, negatif=j == J_EVAL)
            lo_a, hi_a = fourchette_affichee(X, j, regle_j)
            m10 = m_jug & (X['ns'] >= 10)
            aff = {'couverture_80': round(100 * float(((lo_a <= y_all[:, j]) & (y_all[:, j] <= hi_a))[m_jug].mean()), 2),
                   'couverture_80_a_partir_de_10_matchs': round(100 * float(((lo_a <= y_all[:, j]) & (y_all[:, j] <= hi_a))[m10].mean()), 2),
                   'largeur_mediane_80': round(float(np.median((hi_a - lo_a)[m_jug])), 2),
                   'largeur_moyenne_80': round(float((hi_a - lo_a)[m_jug].mean()), 3)}
            st['fourchette_affichee_aujourd_hui'] = aff
            st['fourchettes'] = {}
            for nomc in ('actuel', 'nouveau'):
                x = F[nomc]
                tr = x['tr']
                m1 = mesurer_fourchettes(x['F'][m_jug], y_all[m_jug, j], tr[m_jug])
                m0 = mesurer_fourchettes(F0[m_jug], y_all[m_jug, j], tr[m_jug])
                l0, l1 = (F0[:, 3] - F0[:, 0])[m_jug], (x['F'][:, 3] - x['F'][:, 0])[m_jug]
                dl, se = moyenne_grappes(l0 - l1, X['i'][m_jug])
                pos = l0 > 1e-9
                rel = np.where(pos, l1 / np.where(pos, l0, 1.0), 1.0)
                val_court = x['val']['largeur_moyenne_80'] < x['val_temoin']['largeur_moyenne_80']
                ok80 = verdict_fourchette(m1, m0, dl, se, val_court)
                ok50 = bool(m1['n'] >= SEUIL_N and dans_cible(m1, CIBLE_50, 'couverture_50'))
                # fourchette simple (décile seul) autour du même centre, pour information / repli
                c_ = x['c']
                t1 = apprendre_fourchettes(c_, y_all[:, j] - c_, None, None, m_app, 'U')
                m_s = mesurer_fourchettes(appliquer_fourchettes(t1, c_[m_jug], negatif=j == J_EVAL), y_all[m_jug, j], tr[m_jug])
                st['fourchettes'][nomc] = {
                    'reglage': {'demi_vie': x['cfg'][0], 'K': x['cfg'][1], 'forme': x['cfg'][2]},
                    'validation': {'candidat': court(x['val']), 'temoin': court(x['val_temoin']),
                                   'dans_cible': x['val_dans_cible'], 'plus_courte': bool(val_court)},
                    'juge': {'candidat': m1, 'temoin': m0, 'simple_meme_centre': court(m_s),
                             'gain_largeur_moyenne': round(dl, 4), 'erreur_type': round(se, 4),
                             'gain_largeur_pct': round(100 * dl / max(1e-9, float(l0.mean())), 2),
                             'part_retrecie_de_plus_de_25_pct': round(100 * float((rel < 0.75).mean()), 1),
                             'part_elargie_de_plus_de_25_pct': round(100 * float((rel > 1.25).mean()), 1)},
                    'retenue_80': ok80, 'affichable_50': ok50}
                if ok80:
                    resume['fourchette_' + nomc].append(f'{comp}:{s}')
                if ok50 and nomc == 'actuel':
                    resume['fourchette_50'].append(f'{comp}:{s}')
            if ce['verdict'] == 'retenu':
                resume['centre_retenu'].append(f'{comp}:{s}')
            elif ce['verdict'] == 'petit':
                resume['centre_petit'].append(f'{comp}:{s}')
            # ce qui se branche (règle)
            fo = st['fourchettes']
            if ce['verdict'] == 'retenu' and fo['nouveau']['retenue_80']:
                choix = 'nouveau'
            elif fo['actuel']['retenue_80']:
                choix = 'actuel'
            else:
                choix = None
            st['a_brancher'] = {'centre': choix == 'nouveau', 'fourchette': choix}
            if choix == 'nouveau':
                out['brancher'][comp].setdefault('centres', {})[s] = {'famille': fam, **par}
            if j == 0:                                   # régularité des minutes : sert aux tables de forme RM
                out['brancher'][comp]['minutes'] = {
                    'modele': {'coef': [round(float(c), 6) for c in ctx_f[('minutes', D_LAMBDA[0])][1]],
                               'constante': round(float(ctx_f[('minutes', D_LAMBDA[0])][2]), 6)},
                    'centre_nouveau': {'famille': fam, **par},
                    'echelle_actuel': {k: arr(v, 4) for k, v in F['actuel']['ech'].items()},
                    'echelle_nouveau': {k: arr(v, 4) for k, v in F['nouveau']['ech'].items()}}
            def entree(nomc):
                x = F[nomc]
                return {'centre': nomc, 'demi_vie': x['cfg'][0], 'K': x['cfg'][1],
                        'echelle': {'bornes': arr(x['ech']['bornes'], 4), 'echelle': arr(x['ech']['echelle'], 4)},
                        'table': table_json(x['tab']), 'affichable_50': fo[nomc]['affichable_50']}
            if choix:
                out['brancher'][comp].setdefault('fourchettes', {})[s] = entree(choix)
            if ce['verdict'] == 'petit' and fo['nouveau']['retenue_80']:
                # pour information : ce qui se brancherait si Lucas décidait d'un seuil de 0,5 % au lieu de 2 %
                b2 = out['brancher_si_seuil_0_5'][comp]
                b2.setdefault('centres', {})[s] = {'famille': fam, **par}
                b2.setdefault('fourchettes', {})[s] = entree('nouveau')
            a = st['fourchettes']['actuel']['juge']
            print(f"  {s:18s} centre {fam} : {jug.get('gain_pct')} % ± {jug.get('erreur_type_pct')} → {ce['verdict']:6s} · "
                  f"fourchette (actuel) médiane {a['temoin']['largeur_mediane_80']} → {a['candidat']['largeur_mediane_80']} "
                  f"({a['gain_largeur_pct']} %), couv. {a['candidat']['couverture_80']} {a['candidat']['couverture_80_tranches']} "
                  f"(témoin {a['temoin']['couverture_80']} {a['temoin']['couverture_80_tranches']}) → "
                  f"{'RETENUE' if st['fourchettes']['actuel']['retenue_80'] else 'non'} · 50 % : "
                  f"{a['candidat']['couverture_50']} largeur {a['candidat']['largeur_mediane_50']}", flush=True)
            st['_garde'] = F
        # ---------------- pour information : les six familles sur la période jugée (jamais un critère)
        for j, s in enumerate(NOMS):
            st = out['stats'][comp][s]
            regl = st['centre'].pop('_reglages')
            info = {}
            for f2 in FAMILLES:
                p2, _ = FAM[f2](X, j, m_app, regl[f2], 'prof_fin', ctx_f)
                g = gain_eam(y_all[m_jug, j], X['P0'][m_jug, j], p2[m_jug], X['i'][m_jug])
                info[f2] = {'libelle': LIB_FAMILLE[f2], 'reglage': regl[f2], 'gain_pct': g.get('gain_pct'),
                            'erreur_type_pct': g.get('erreur_type_pct'), 'biais_candidat': g.get('biais_candidat')}
            st['centre']['pour_information_familles_sur_la_periode_jugee'] = info
        # ---------------- partie 4 : valeurs sûres, séries (points ; centre actuel)
        jp = IDX['points']
        Fp = out['stats'][comp]['points']['_garde']['actuel']
        cfgp = Fp['cfg']
        vs = {}
        for nomp, fit, test in (('validation', m_sous, m_val), ('juge', m_app, m_jug)):
            ech, SW = preparer_regularite(X, jp, X['P0'][:, jp], fit)
            vs[nomp] = etude_etiquettes(X, fit, test, regularite(*SW[cfgp[0]], cfgp[1]), ech)
        for nom in ('cv', 'r'):
            a, b = vs['juge'][nom], vs['validation'][nom]
            a['vaut_quelque_chose'] = bool(a['ecart_inconstants_moins_surs'] >= SEUIL_ETIQUETTE
                                           and a['ecart_inconstants_moins_surs'] > SEUIL_ET * a['erreur_type']
                                           and b['ecart_inconstants_moins_surs'] > 0)
        out['valeurs_sures'][comp] = vs
        print(f"  étiquettes : CV {vs['juge']['cv']['ecart_inconstants_moins_surs']} ± {vs['juge']['cv']['erreur_type']} "
              f"({vs['juge']['cv']['vaut_quelque_chose']}) · r {vs['juge']['r']['ecart_inconstants_moins_surs']} ± "
              f"{vs['juge']['r']['erreur_type']} ({vs['juge']['r']['vaut_quelque_chose']})", flush=True)
        ser = {}
        for nomp, fit, test in (('validation', m_sous, m_val), ('juge', m_app, m_jug)):
            lois = {'loi_par_decile': {}, 'loi_personnalisee': {}}
            for s in SERIES_STATS:
                j = IDX[s]
                c = X['P0'][:, j]
                e = X['v'][:, j] - c
                lois['loi_par_decile'][s] = table_loi(c, e, np.zeros(n, dtype=int), 1, fit) + (np.zeros(n, dtype=int),)
                cfg = out['stats'][comp][s]['_garde']['actuel']['cfg']
                ech, SW = preparer_regularite(X, j, c, fit)
                r = regularite(*SW[cfg[0]], cfg[1])
                cl = np.searchsorted(np.quantile(r[fit], [0.2, 0.4, 0.6, 0.8]), r, side='left')
                lois['loi_personnalisee'][s] = table_loi(c, e, cl, 5, fit) + (cl,)
            ser[nomp] = etude_series(X, fit, test, lois)
        for a, b in zip(ser['juge'], ser['validation']):
            for nom in ('loi_par_decile', 'loi_personnalisee'):
                if nom in a:
                    x, xv = a[nom], b.get(nom)
                    x['la_serie_ajoute'] = bool(a['n'] >= SEUIL_SERIE_N and abs(x['ecart_pts']) >= SEUIL_SERIE_PTS
                                                and abs(x['ecart_pts']) > SEUIL_ET * x['erreur_type_pts']
                                                and xv is not None and xv['ecart_pts'] * x['ecart_pts'] > 0)
        out['series'][comp] = ser
        for a in ser['juge']:
            if a['longueur'] == 10 and 'reel_pct' in a:
                print(f"  série {a['stat']} ≥ {a['seuil']} × 10 : n {a['n']} · réel {a['reel_pct']} % · annoncé "
                      f"{a['loi_par_decile']['annonce_pct']} % (écart {a['loi_par_decile']['ecart_pts']} ± "
                      f"{a['loi_par_decile']['erreur_type_pts']}) · personnalisée {a['loi_personnalisee']['annonce_pct']} %", flush=True)
        # ---------------- descriptif (apprentissage et période jugée)
        out['descriptif'][comp] = {'apprentissage': descriptif(X, m_app), 'juge': descriptif(X, m_jug, Cnouv[:, jp]),
                                   'si_les_minutes_etaient_connues': plancher_minutes(X, m_app, m_jug)}
        # ---------------- exemples 2026-27 (jamais jugée) : dernier match joué de chaque joueur, points
        ex = []
        Fa = out['stats'][comp]['points']['_garde']['actuel']
        p0 = X['P0'][:, jp]
        t0 = apprendre_fourchettes(p0, X['v'][:, jp] - p0, None, None, m_app, 'U')
        F0 = appliquer_fourchettes(t0, p0)
        lo_a, hi_a = fourchette_affichee(X, jp, regle_j)
        dern = {}
        for t in np.where(m_ex & ~X['futur'])[0]:
            dern[X['pid'][t]] = t
        cand = [t for t in dern.values() if X['ns'][t] >= 6 and p0[t] >= 9]
        cand.sort(key=lambda t: Fa['r'][t])
        for t in cand[:4] + cand[-3:]:
            ex.append({'joueur': PF.joli_nom(X['nom'][t]), 'equipe': X['code'][t], 'matchs_saison': int(X['ns'][t]),
                       'points_attendus': round(float(p0[t]), 1), 'regularite_r': round(float(Fa['r'][t]), 3),
                       'tranche': out['lecture']['tranches'][int(Fa['tr'][t])],
                       'fourchette_affichee_aujourd_hui': [round(float(lo_a[t]), 1), round(float(hi_a[t]), 1)],
                       'fourchette_methode_actuelle': [round(float(F0[t, 0]), 1), round(float(F0[t, 3]), 1)],
                       'fourchette_personnalisee_80': [round(float(Fa['F'][t, 0]), 1), round(float(Fa['F'][t, 3]), 1)],
                       'fourchette_personnalisee_50': [round(float(Fa['F'][t, 1]), 1), round(float(Fa['F'][t, 2]), 1)]})
        out['exemples'][comp] = ex
        for s in NOMS:
            out['stats'][comp][s].pop('_garde', None)
    if sans_jugement:
        print('--sans-jugement : rien de jugé, rien d’écrit.', flush=True)
        return 0
    out['resume'] = resume
    out['profils_centres'] = arr(centres, 4)
    out['variables'] = {'minutes': VAR_MINUTES, 'combinaison': VAR_COMBINE}
    print('RÉSUMÉ :', json.dumps(resume, ensure_ascii=False), flush=True)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{sortie} : {os.path.getsize(sortie) // 1024} Ko', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
