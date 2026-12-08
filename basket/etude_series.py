#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_series.py — paquet 791 (08/12/2026, Lucas : mettre les « séries » dans le % « au moins N »).
Étude privée, aucune cote.

Pourquoi : l'étude 783 (basket/etude_precision.py, clé « series ») a constaté qu'un joueur en série réussit plus souvent
que le % annoncé par la loi (au moins 5 points lors de ses 10 derniers matchs : 90,0 % réel contre 85,9 % annoncé en
EuroLeague), et qu'un joueur sans série, à % annoncé égal, ne montre pas cet écart. Piste écrite par 783 : mettre le
« plancher récent » dans la loi. Cette étude le fait et le juge.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Seules choses regardées avant d'écrire la règle : les études 758, 764, 783, 788 et leurs sorties, le code de la page
    (algo/basket.html, blocDemande) et de basket/previsions.py. Aucun chiffre de série n'a été calculé avant.
  CE QUI EST CORRIGÉ : le % « au moins N » tel que la page le pose avant un match. Pour chaque (compétition,
    statistique) : la valeur attendue que la page reçoit (ARRONDIE à une décimale) et la table que la page utilise —
    table 758 ou loi 764 (communes aux deux compétitions) pour les 16 statistiques calibrées ; et, pour les 3
    (compétition, statistique) branchées par le paquet 788 (EuroLeague tirs à 2 tentés ; EuroCup points et tirs à 2
    tentés), le nouveau centre de l'étude 783 avec la table de la compétition. Les lancers réussis et les contres n'ont
    pas de % : rien pour eux. EuroLeague et EuroCup TOUJOURS À PART (coefficients, verdicts).
  LA SÉRIE, connue avant le match : pour la question « au moins N », on regarde les L derniers matchs JOUÉS du joueur
    dans la compétition, pris dans la saison en cours et la saison précédente (pas plus loin), tous d'AVANT le match.
    k_L = nombre de ces matchs où il a atteint N ; n_L = nombre de ces matchs (L, ou moins s'il en a joué moins) ;
    p = le % de la loi (ramené entre 0,5 % et 99,5 %). Variable : x_L = (k_L − n_L × p) / L — ce qu'il a réussi de plus
    (ou de moins) que ce que le % d'aujourd'hui laissait attendre, sur ses L derniers matchs. Sans match passé, x = 0.
  CANDIDAT : logit(p corrigé) = logit(p) + Σ a_L × x_L. Aucune constante : quand la série ne dit rien (x = 0), le %
    ne change pas (il reste exactement celui de la loi, sans même le ramener entre 0,5 % et 99,5 %).
    TROIS variantes, pas une de plus : (V5) L = 5 seul ; (V10) L = 10 seul ; (V5+10) les deux ensemble.
    Coefficients a_L appris par maximum de vraisemblance (régression logistique, le logit de la loi en terme fixe),
    une question = une observation, par (compétition, statistique).
  GRILLE DE QUESTIONS : celle des études 758/764/788, inchangée — pour chaque ligne (joueur × match, « s'il joue »,
    mêmes lignes que EJ.rejouer), N entier autour de la valeur attendue arrondie : de −6 à +6 pour les points, les
    minutes et l'évaluation, de −3 à +3 pour les autres, N ≥ 1 (sauf l'évaluation).
  DÉCOUPAGE : les tables 758/764/788 ne sont pas réapprises (ce sont celles de la page). Choix de la variante :
    coefficients appris sur 2008-09 → 2014-15, mesurés sur 2015-16 → 2019-20 ; par (compétition, statistique), la
    variante au meilleur gain de log loss sur cette validation. Puis les coefficients de CETTE variante sont réappris
    sur 2008-09 → 2019-20 et jugés UNE SEULE FOIS sur 2020-21 + 2021-22 → 2025-26 (règle de Lucas pour toute nouvelle
    étude : la période 2021-26 a déjà servi, donc 2020-21 est ajoutée et le seuil est à plus de 3 erreurs types).
    2026-27 (en cours) jamais jugée.
  MESURE : log loss moyenne par question (les % ramenés entre 0,5 % et 99,5 %, pour la loi comme pour le corrigé) ;
    gain = log loss de la loi − log loss du corrigé. Erreur type du gain PAR GRAPPES, jamais par question (les
    questions d'une même ligne sont liées, les matchs d'un même joueur aussi) : calculée par match ET par joueur ; on
    retient la PLUS GRANDE des deux.
  RETENU, par (compétition, statistique), si les QUATRE conditions sont vraies sur la période jugée :
    (1) au moins 1 000 cas (lignes joueur × match) ;
    (2) gain de log loss > 3 erreurs types (la plus grande des deux) ;
    (3) gain positif sur la validation (variante choisie) ;
    (4) le % CORRIGÉ reste calibré au sens des études 758/764 : dans chaque tranche de 10 % d'au moins 200 questions,
        |% annoncé moyen − fréquence réelle| ≤ 3 points, dans la compétition seule.
    Sinon : NON RETENU, la page garde le % de la loi pour cette statistique dans cette compétition. Rien n'est
    rattrapé après coup (pas de quatrième variante, pas de seuil assoupli, pas de second jugement).
  Pour information seulement (ne décide de rien) : la calibration de la loi seule sur la même période, et le % annoncé,
    corrigé et réel selon la série sur 10 matchs (N atteint 10 fois sur 10 / jamais / entre les deux).
  À savoir (écrit avant) : les tables 758/764/788 ont été apprises sur 2015-16 → 2019-20 et les centres 783 sur
    2007-08 → 2019-20, périodes qui recouvrent l'apprentissage des coefficients : la loi y est un peu trop belle.
    Le jugement se fait hors de ces périodes ; si cela fausse un coefficient, il échoue et n'est pas retenu.
  En direct, la correction ne s'applique PAS (l'estimation en direct reste « en test », telle quelle).

NOTES D'EXÉCUTION : voir la clé « notes_d_execution » de la sortie (écrites après le jugement ; la règle ci-dessus
  n'a pas été touchée).

Usage : python basket/etude_series.py [dossier brut] [sortie json] [--sans-jugement]
"""
import datetime as dt
import json
import math
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_joueurs as EJ  # noqa: E402
import etude_questions as EQ  # noqa: E402
import etude_calibration_stats as ECS  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_series.json')
REGLAGE, VALIDATION = (2008, 2014), (2015, 2019)         # choix de la variante
APPRENDRE, JUGER = (2008, 2019), (2020, 2025)            # coefficients finals ; jugement (2020-21 comprise)
LONGUEURS = (5, 10)
VARIANTES = {'V5': (5,), 'V10': (10,), 'V5+10': (5, 10)}
EPS = 0.005                                              # % ramenés entre 0,5 % et 99,5 %
SEUIL_N, SEUIL_SE = 1000, 3.0
GRANDES = ('points', 'minutes', 'evaluation')            # grille ±6 (étude 758) ; ±3 pour les autres
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
NOTES = """
NOTES D'EXÉCUTION (08/12/2026, écrites APRÈS le jugement ; la règle n'a pas été touchée, rien n'a été rejugé) :
  - Mise au point avec --sans-jugement (validation seule), puis vérification sur des données fictives que la correction
    question par question (corriger, celle de la page) égale le calcul en colonnes. Le jugement a tourné UNE fois.
  - Résultat : 21 (compétition, statistique) RETENUES sur 32. EuroLeague (12) : minutes, points, tirs à 2 réussis et
    tentés, tirs à 3 réussis et tentés, rebonds offensifs, rebonds, passes, interceptions, fautes commises et
    provoquées. EuroCup (9) : points, tirs à 2 réussis et tentés, tirs à 3 réussis et tentés, lancers tentés, rebonds
    défensifs, passes, interceptions. La raison de chaque refus est dans la sortie (clé « non_retenus »).
  - Deux refus pour la calibration seule, malgré un gain net : lancers tentés en EuroLeague (gain 9,2 erreurs types,
    mais une tranche du % corrigé à 4,0 points) et rebonds offensifs en EuroCup (3,8 erreurs types, tranche à 3,6
    points). La règle s'applique telle quelle : la page garde pour eux le % de la loi.
  - Lecture : l'effet est fort là où la valeur attendue est la moyenne de la saison (points, tirs réussis, tirs à 3,
    passes : coefficient de 1,2 à 1,9 sur 10 matchs) et faible là où elle vient déjà d'une prévision qui pèse les
    matchs récents (prévision 748 : rebonds, fautes ; centres 783 : points d'EuroCup, tirs à 2 tentés).
  - Pour information : avec 2020-21 jugée et chaque compétition à part, la loi SEULE sort du critère pour les points
    (3,1 points) et les tirs à 3 réussis (3,6 points) en EuroLeague ; le % corrigé y revient (1,9 et 1,8 points).
"""


# ------------------------------------------------------------------------------------------------- la correction
def logit(p):
    return math.log(p / (1 - p))


def x_serie(valeurs, n, p, L):
    """x_L = (k_L − n_L × p) / L pour les valeurs de ses derniers matchs (la plus récente d'abord) ; p déjà borné."""
    v = list(valeurs)[:L]
    return (sum(1 for y in v if y >= n) - len(v) * p) / L


def corriger(p, coef, valeurs, n):
    """Le % corrigé, exactement comme la page le calcule : coef = [a_5, a_10] ; valeurs = ses 10 derniers matchs dans la
    compétition (saison en cours et précédente), le plus récent d'abord. Sans effet (z = 0) : p est rendu tel quel."""
    if not coef or not valeurs:
        return p
    q = min(1 - EPS, max(EPS, p))
    z = sum(a * x_serie(valeurs, n, q, L) for a, L in zip(coef, LONGUEURS) if a)
    if z == 0:
        return p
    return 1 / (1 + math.exp(-(logit(q) + z)))


# ------------------------------------------------------------------------------------------------- données
def lois_et_tables():
    """Ce que la page utilise : commun = {stat: (loi, table)} (758 puis 764) ; par_comp = {comp: {stat: (loi, table)}} (788)."""
    with open(os.path.join(ICI, 'etude_questions.json'), encoding='utf-8') as f:
        Q = json.load(f)
    with open(os.path.join(ICI, 'etude_calibration_stats.json'), encoding='utf-8') as f:
        Q2 = json.load(f)
    commun = {s: ('ecarts', x['table']) for s, x in (Q.get('joueurs') or {}).items() if (x.get('fiabilite') or {}).get('calibree')}
    for s, x in (Q2.get('stats') or {}).items():
        if s not in commun and x.get('calibree') and x.get('table'):
            commun[s] = (x['loi'], x['table'])
    par_comp = {}
    try:
        with open(os.path.join(ICI, 'calibration_788.json'), encoding='utf-8') as f:
            C = json.load(f)['stats']
        for comp, S in C.items():
            for s, x in S.items():
                if x.get('branchee') and x.get('table') and x.get('loi'):
                    par_comp.setdefault(comp, {})[s] = (x['loi'], x['table'])
    except (OSError, ValueError, KeyError):
        par_comp = {}
    return commun, par_comp


def p_loi(loi, T, att, n):
    """P(réel ≥ n) : exactement les fonctions des études 758 et 764 (celles que la page reproduit)."""
    return EQ.p_au_moins(T, att, n) if loi == 'ecarts' else ECS.p_au_moins(loi, T, att, n)


def historiques(M):
    """Pour chaque passage (match i, joueur) : ses 10 derniers matchs joués dans la compétition, saison en cours et
    saison précédente, tous d'avant. Rend (A, prec, ou) : A[t] = les 18 statistiques du passage t ; prec[t] = indices
    des 10 passages précédents (le plus récent d'abord, −1 = pas de match) ; ou[(i, pid)] = t."""
    A, prec, ou, H = [], [], {}, {}
    Lmax = max(LONGUEURS)
    for i, m in enumerate(M):
        if m.get('futur'):
            continue
        nouveaux = []
        for code in (m['dom'], m['ext']):
            for pid, v, _nom in m['joueurs'].get(code, []):
                h = H.setdefault((m['comp'], pid), [])
                der = [t for s, t in h[-Lmax:] if s >= m['saison'] - 1][::-1]
                ou[(i, pid)] = len(A)
                nouveaux.append(((m['comp'], pid), len(A)))
                A.append(np.asarray(v, np.float32))
                prec.append(der + [-1] * (Lmax - len(der)))
        for k, t in nouveaux:
            H[k].append((m['saison'], t))
    return np.array(A, np.float32).reshape(-1, EJ.NS), np.array(prec, np.int32).reshape(-1, Lmax), ou


def questions(stat, loi, T, att, reel, der):
    """La grille 758/764/788, en colonnes. att (arrondi au dixième), reel : par ligne ; der : (lignes × 10) valeurs des
    derniers matchs (nan = pas de match). Rend un dict de colonnes par question : ligne, n, p, y, k5, n5, k10, n10."""
    larg = 6 if stat in GRANDES else 3
    base = np.rint(att).astype(int)                       # comme int(round(a)) : arrondi au pair
    cols = {k: [] for k in ('ligne', 'n', 'p', 'y', 'k5', 'n5', 'k10', 'n10')}
    memo = {}
    la = np.arange(len(att))
    ok = ~np.isnan(der)
    for d in range(-larg, larg + 1):
        n = base + d
        g = np.ones(len(att), bool) if stat == 'evaluation' else n >= 1
        if not g.any():
            continue
        p = np.empty(int(g.sum()))
        for q, (a, nn) in enumerate(zip(att[g], n[g])):
            c = (float(a), int(nn))
            if c not in memo:
                memo[c] = p_loi(loi, T, c[0], c[1])
            p[q] = memo[c]
        at = (der[g] >= n[g][:, None]) & ok[g]
        cols['ligne'].append(la[g])
        cols['n'].append(n[g])
        cols['p'].append(p)
        cols['y'].append((reel[g] >= n[g]).astype(float))
        cols['k5'].append(at[:, :5].sum(1))
        cols['n5'].append(ok[g][:, :5].sum(1))
        cols['k10'].append(at.sum(1))
        cols['n10'].append(ok[g].sum(1))
    return {k: np.concatenate(v) if v else np.array([]) for k, v in cols.items()}


def variables(Qs, variante):
    """(décalage logit(p borné), matrice des x_L de la variante)."""
    q = np.clip(Qs['p'], EPS, 1 - EPS)
    X = np.stack([(Qs[f'k{L}'] - Qs[f'n{L}'] * q) / L for L in VARIANTES[variante]], 1)
    return np.log(q / (1 - q)), X


# ------------------------------------------------------------------------------------------------- apprentissage, mesure
def ajuster(dec, X, y, tours=50):
    """Maximum de vraisemblance de logit(p') = dec + X·a (Newton). Rend a (liste)."""
    a = np.zeros(X.shape[1])
    if not len(y):
        return [0.0] * X.shape[1]
    for _ in range(tours):
        mu = 1 / (1 + np.exp(-(dec + X @ a)))
        g = X.T @ (y - mu)
        Hs = (X * (mu * (1 - mu))[:, None]).T @ X + 1e-9 * np.eye(X.shape[1])
        pas = np.linalg.solve(Hs, g)
        a = a + pas
        if float(np.abs(pas).max()) < 1e-8:
            break
    return [float(v) for v in a]


def corrige_v(Qs, variante, coef):
    """Le % corrigé par question (vecteur), identique à corriger() : inchangé quand la série ne dit rien."""
    dec, X = variables(Qs, variante)
    z = X @ np.asarray(coef, float)
    return np.where(z == 0, Qs['p'], 1 / (1 + np.exp(-(dec + z))))


def log_loss_v(p, y):
    q = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(q) + (1 - y) * np.log(1 - q))


def moyenne_grappes(d, grappe):
    """Moyenne de d par question et son erreur type par grappes (estimateur du rapport Σd / Σn)."""
    _, inv = np.unique(grappe, return_inverse=True)
    s, n = np.bincount(inv, d), np.bincount(inv).astype(float)
    G, m = len(s), float(d.sum() / len(d))
    if G < 2:
        return m, float('inf')
    return m, float(math.sqrt(G / (G - 1) * float(((s - m * n) ** 2).sum())) / n.sum())


def fiabilite_v(p, y):
    """EQ.fiabilite en vecteurs (mêmes tranches, même critère non arrondi)."""
    k = np.minimum(9, (p * 10).astype(int))
    n, sp, sy = np.bincount(k, minlength=10), np.bincount(k, p, minlength=10), np.bincount(k, y, minlength=10)
    lignes, ok = [], True
    for t in range(10):
        if not n[t]:
            continue
        a, r = 100 * sp[t] / n[t], 100 * sy[t] / n[t]
        lignes.append({'tranche': f'{10 * t}-{10 * t + 10} %', 'n': int(n[t]), 'annonce': round(float(a), 1), 'reel': round(float(r), 1)})
        if n[t] >= 200 and abs(a - r) > 3:
            ok = False
    return {'calibree': ok, 'tranches': lignes, 'questions': int(len(p))}


def pire_ecart_v(p, y):
    """Plus grand |annoncé − réel| (points, non arrondi) parmi les tranches d'au moins 200 questions."""
    k = np.minimum(9, (p * 10).astype(int))
    n, sp, sy = np.bincount(k, minlength=10), np.bincount(k, p, minlength=10), np.bincount(k, y, minlength=10)
    e = [abs(100 * sp[t] / n[t] - 100 * sy[t] / n[t]) for t in range(10) if n[t] >= 200]
    return round(float(max(e)), 2) if e else None


def mesurer(Qs, g, variante, coef, match, joueur):
    """Sur les questions g : log loss de la loi et du corrigé, gain, erreurs types par match et par joueur, calibration."""
    Qg = {k: v[g] for k, v in Qs.items()}
    if not len(Qg['p']):
        return {'cas': 0, 'questions': 0}
    pc, y = corrige_v(Qg, variante, coef), Qg['y']
    lt, lc = log_loss_v(Qg['p'], y), log_loss_v(pc, y)
    d = lt - lc
    gain, se_m = moyenne_grappes(d, match[Qg['ligne']])
    _, se_j = moyenne_grappes(d, joueur[Qg['ligne']])
    se = max(se_m, se_j)
    joue = np.abs(pc - Qg['p']) >= 0.005
    out = {'cas': int(len(np.unique(Qg['ligne']))), 'questions': int(len(y)),
           'log_loss_loi': round(float(lt.mean()), 5), 'log_loss_corrige': round(float(lc.mean()), 5),
           'gain': round(gain, 6), 'erreur_type_par_match': round(se_m, 6), 'erreur_type_par_joueur': round(se_j, 6),
           'gain_en_erreurs_types': round(gain / se, 2) if se > 0 and math.isfinite(se) else None,
           'part_des_questions_ou_la_correction_joue_pct': round(100 * float(joue.mean()), 1),
           'fiabilite_loi': fiabilite_v(Qg['p'], y), 'pire_ecart_loi': pire_ecart_v(Qg['p'], y),
           'fiabilite_corrige': fiabilite_v(pc, y), 'pire_ecart_corrige': pire_ecart_v(pc, y), 'selon_la_serie': {}}
    plein = (Qg['n10'] == 10) & (Qg['k10'] == 10)
    jamais = (Qg['n10'] == 10) & (Qg['k10'] == 0)
    for nom, c in (('atteint_10_fois_sur_10', plein), ('jamais_atteint_sur_10', jamais), ('entre_les_deux_ou_moins_de_10_matchs', ~plein & ~jamais)):
        if c.sum():
            out['selon_la_serie'][nom] = {'questions': int(c.sum()), 'annonce_pct': round(100 * float(Qg['p'][c].mean()), 2),
                                          'corrige_pct': round(100 * float(pc[c].mean()), 2), 'reel_pct': round(100 * float(y[c].mean()), 2)}
    return out


def decider(val, jug):
    """(retenu ?, raison) d'après la règle."""
    if jug.get('cas', 0) < SEUIL_N:
        return False, f"moins de {SEUIL_N} cas jugés : pas de verdict"
    r = jug.get('gain_en_erreurs_types')
    if not (jug['gain'] > 0 and r is not None and r > SEUIL_SE):
        return False, f"gain de log loss {jug['gain']:.5f} = {r} erreurs types : pas au-dessus de {SEUIL_SE:g}"
    if not val.get('gain', 0) > 0:
        return False, "gain négatif ou nul sur la validation"
    if not jug['fiabilite_corrige']['calibree']:
        return False, (f"le % corrigé sort du critère de calibration (pire écart {jug['pire_ecart_corrige']} points dans une "
                       "tranche d'au moins 200 questions)")
    return True, 'les quatre conditions sont remplies'


def dans(s, p):
    return (s >= p[0]) & (s <= p[1])


def etudier(stat, comp, loi, T, lignes, A, prec, ou, juger):
    """lignes : [(i, pid, saison, attendu, réel)] de la compétition. Rend le bloc de sortie."""
    j = EJ.NOMS.index(stat)
    t = np.array([ou[(i, pid)] for i, pid, *_ in lignes])
    pr = prec[t]
    der = np.where(pr >= 0, A[np.maximum(pr, 0), j], np.nan)
    att = np.array([round(float(x[3]), 1) for x in lignes])
    reel = np.array([float(x[4]) for x in lignes])
    saison = np.array([x[2] for x in lignes])
    match = np.array([x[0] for x in lignes])
    _, joueur = np.unique(np.array([x[1] for x in lignes]), return_inverse=True)
    Qs = questions(stat, loi, T, att, reel, der)
    sq = saison[Qs['ligne']]
    bloc = {'loi': loi, 'variantes': {}}
    meilleur = None
    for v in VARIANTES:
        dec, X = variables(Qs, v)
        g = dans(sq, REGLAGE)
        coef = ajuster(dec[g], X[g], Qs['y'][g])
        m = mesurer(Qs, dans(sq, VALIDATION), v, coef, match, joueur)
        bloc['variantes'][v] = {'coef_2008_2014': [round(c, 4) for c in coef],
                                **{k: m.get(k) for k in ('cas', 'questions', 'log_loss_loi', 'log_loss_corrige', 'gain', 'gain_en_erreurs_types', 'pire_ecart_loi', 'pire_ecart_corrige')}}
        if m.get('questions') and (meilleur is None or m['gain'] > meilleur[1]['gain']):
            meilleur = (v, m)
    if meilleur is None:
        bloc.update({'retenu': False, 'raison': 'aucune donnée de validation'})
        return bloc
    v, val = meilleur
    dec, X = variables(Qs, v)
    g = dans(sq, APPRENDRE)
    brut = ajuster(dec[g], X[g], Qs['y'][g])
    coef = [round(c, 4) for c in brut]                     # le coefficient jugé est celui qui est écrit (arrondi)
    a = dict(zip(VARIANTES[v], coef))
    bloc.update({'variante': v, 'coef': [a.get(L, 0.0) for L in LONGUEURS], 'questions_apprises': int(g.sum()), 'validation': val})
    if not juger:
        return bloc
    jug = mesurer(Qs, dans(sq, JUGER), v, coef, match, joueur)
    ok, raison = decider(val, jug)
    bloc.update({'juge': jug, 'retenu': ok, 'raison': raison})
    return bloc


def lignes_communes(M, regle_j, stats):
    """{stat: [(i, comp, pid, saison, attendu, réel)]} avec la valeur attendue de la page (758 : algo pour les
    statistiques retenues par 748, moyenne de la saison pour les autres)."""
    par_reglage, out = {}, {}
    for s in stats:
        x = regle_j[s]['reglage']
        par_reglage.setdefault((x['demi_vie'], x['poids_minutes']), []).append(s)
    for (hv, m0), ss in par_reglage.items():
        L = EJ.rejouer(M, None, hv, m0)
        for s in ss:
            j = EJ.NOMS.index(s)
            algo, adv = bool(regle_j[s].get('retenu')), regle_j[s]['reglage']['adversaire']
            out[s] = [(r[0], r[1], r[7], r[2], float((r[6] if adv else r[5])[j]) if algo else float(r[4][j]), float(r[3][j])) for r in L]
    return out


def lignes_788(M, par_comp, regle_j, dossier):
    """{(comp, stat): [(i, pid, saison, nouveau centre, réel)]} pour les (compétition, statistique) du paquet 788."""
    if not any(par_comp.values()):
        return {}
    import etude_precision as EPR
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        regle_eq = json.load(f)['candidat']
    p783 = EPR.prevoir_783(M, regle_j, regle_eq, EPR.complements(dossier), EPR.charger_sortie())
    reel, out = {}, {}
    for (i, pid), d in p783.items():
        m = M[i]
        for s in (par_comp.get(m['comp']) or {}):
            if m.get('futur') or s not in d or d[s][6] != 1:
                continue
            if i not in reel:
                reel[i] = {p: v for code in (m['dom'], m['ext']) for p, v, _ in m['joueurs'].get(code, [])}
            out.setdefault((m['comp'], s), []).append((i, pid, m['saison'], d[s][0], float(reel[i][pid][EJ.NOMS.index(s)])))
    return out


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    juger = '--sans-jugement' not in argv
    dossier = args[0] if args else os.path.join(ICI, 'brut')
    sortie = args[1] if len(args) > 1 else SORTIE
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    commun, par_comp = lois_et_tables()
    M = EJ.charger_joueurs(dossier)
    A, prec, ou = historiques(M)
    LC = lignes_communes(M, regle_j, list(commun))
    L8 = lignes_788(M, par_comp, regle_j, dossier)
    out = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 791,
           'regle': __doc__.split('RÈGLE', 1)[1].split("NOTES D'EXÉCUTION")[0].strip(), 'notes_d_execution': NOTES.strip(),
           'periodes': {'choix_de_la_variante': 'appris 2008-09 → 2014-15, mesuré 2015-16 → 2019-20',
                        'coefficients': '2008-09 → 2019-20', 'jugee': '2020-21 + 2021-22 → 2025-26' if juger else None},
           'lecture': "coef = [a_5, a_10] ; logit(p corrigé) = logit(p) + a_5 × (k_5 − n_5 × p) / 5 + a_10 × (k_10 − n_10 × p) / 10",
           'stats': {'E': {}, 'U': {}}, 'retenus': {'E': {}, 'U': {}}, 'non_retenus': {'E': {}, 'U': {}}}
    for comp in ('E', 'U'):
        for s in EJ.NOMS:
            if s not in commun:
                continue
            if s in (par_comp.get(comp) or {}):
                loi, T = par_comp[comp][s]
                lignes, centre = L8.get((comp, s), []), 'etude_783_table_788'
            else:
                loi, T = commun[s]
                lignes, centre = [(i, pid, sa, a, y) for i, c, pid, sa, a, y in LC[s] if c == comp], 'page_758_764'
            bloc = etudier(s, comp, loi, T, lignes, A, prec, ou, juger)
            bloc['centre'] = centre
            out['stats'][comp][s] = bloc
            v = bloc.get('validation') or {}
            txt = f"{NOM_COMP[comp]:10s} {s:18s} {bloc.get('variante', '—'):6s} coef {bloc.get('coef')} · validation gain {v.get('gain')} ({v.get('gain_en_erreurs_types')} e.t.)"
            if juger and 'juge' in bloc:
                jg = bloc['juge']
                txt += (f" · JUGÉ {jg.get('cas')} cas, gain {jg.get('gain')} ({jg.get('gain_en_erreurs_types')} e.t.), pire écart loi "
                        f"{jg.get('pire_ecart_loi')} → corrigé {jg.get('pire_ecart_corrige')} · {'RETENU' if bloc['retenu'] else 'non'} ({bloc['raison']})")
                if bloc['retenu']:
                    out['retenus'][comp][s] = bloc['coef']
                else:
                    out['non_retenus'][comp][s] = bloc['raison']
            print(txt, flush=True)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
