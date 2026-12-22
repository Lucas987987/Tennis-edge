# -*- coding: utf-8 -*-
"""1110 (21/12/2026, Lucas : « des paliers total du match, écart et points de chaque équipe, comme MatchUP NBA
“chaque palier et sa cote”, mais avec le % de l'algo et sa cote juste ») — LES PALIERS D'UN MATCH À VENIR.

Ce module est le CALCUL (le même pour l'étude et pour le site) : l'étude basket/etude_paliers_basket.py apprend les lois
et juge leur fiabilité sur des saisons jamais vues ; elle écrit basket/etude_paliers_basket.json (tables + verdicts) ;
basket/previsions.py (EuroLeague, EuroCup) et basket/nba/previsions_nba.py (NBA) appellent paliers() pour chaque match
à venir. Le % est celui de l'algo, jamais celui d'un book ; la « cote juste » est 1 / p. Aucun conseil.

Loi (règle de l'étude 1110, écrite le 21/12/2026 avant le code) : pour chaque compétition et chaque tranche de total
attendu (terciles de l'apprentissage), la loi des RÉSIDUS (réel − attendu) est gardée sous forme de 101 quantiles
(0 %, 1 %, …, 100 %) ; P(valeur ≥ s) = P(centre + résidu ≥ s − 0,5) (les scores sont entiers : correction de
continuité d'un demi-point), la fonction de répartition étant interpolée linéairement entre les quantiles.
  - total : centre = total attendu de l'algo (score attendu domicile + extérieur, avant arrondi) ;
  - écart (domicile − extérieur) : loi des résidus de l'écart, ANCRÉE sur le % affiché : le centre δ est choisi pour
    que P(écart ≥ 1) = % de victoire du domicile (le palier « gagne » dit exactement la même chose que le %) ;
  - points de chaque équipe : centre = score attendu de l'équipe (avant arrondi), loi propre au domicile / à l'extérieur.
Le bloc d'une famille n'est rempli que si l'étude l'a validé pour la compétition (valide: true) ; sinon seuils: [].

Sans dépendance lourde (numpy seulement, déjà utilisé par le basket)."""
import json
import math
import os

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
FICHIER = os.path.join(ICI, 'etude_paliers_basket.json')
PAQUET = 1110
REGLE = 'etude_paliers_basket 1110 (21/12/2026)'
FAMILLES = ('total', 'ecart', 'pts_dom', 'pts_ext')
# pas des seuils : environ un quart de l'écart type des résidus (appris sur la période d'apprentissage) — « lisibles »
PAS = {'E': {'total': 4, 'ecart': 3, 'pts': 3}, 'U': {'total': 4, 'ecart': 3, 'pts': 3},
       'N': {'total': 5, 'ecart': 3, 'pts': 3}}
N_SEUILS = 9                     # 7 à 9 seuils affichés (9 si tous restent entre P_MIN et P_MAX)
P_MIN, P_MAX = 3, 97             # % affichés : jamais 0-2 % ni 98-100 % (cote juste absurde)
NIV = np.linspace(0.0, 1.0, 101)  # niveaux des 101 quantiles
DEMI = 0.5                       # correction de continuité (scores entiers)


# ------------------------------------------------------------------------------------------------ la loi
def repartition(Q, x):
    """F(x) = P(résidu ≤ x) (101 quantiles Q, interpolation linéaire ; 0 sous le min, 1 au-dessus du max)."""
    Q = np.asarray(Q, dtype=float)
    return np.interp(x, Q, NIV, left=0.0, right=1.0)


def p_au_moins(Q, centre, s):
    """P(valeur ≥ s) pour une valeur entière = P(centre + résidu ≥ s − 0,5) ; s peut être un tableau."""
    return 1.0 - repartition(Q, np.asarray(s, dtype=float) - DEMI - float(centre))


def quantile(Q, u):
    """L'inverse de repartition : le résidu au niveau u (0 à 1)."""
    return float(np.interp(min(max(float(u), 0.0), 1.0), NIV, np.asarray(Q, dtype=float)))


def ancrer(Qe, p_dom):
    """Le centre δ de l'écart tel que P(δ + résidu ≥ 1 − 0,5) = p_dom (p_dom entre 0 et 1)."""
    return 1.0 - DEMI - quantile(Qe, 1.0 - float(p_dom))


def apprendre_quantiles(r, decimales=2):
    """Les 101 quantiles d'un échantillon de résidus (arrondis, croissants) ; None si moins de 30 résidus."""
    r = np.asarray(r, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 30:
        return None
    q = np.round(np.quantile(r, NIV), decimales)
    return [float(x) for x in np.maximum.accumulate(q)]


def tranche(bornes, total):
    """Indice de la tranche de total attendu (bornes = [t1, t2] : 3 tranches ; hors bornes → tranche extrême)."""
    i = 0
    for b in bornes or []:
        if float(total) > b:
            i += 1
    return i


# ------------------------------------------------------------------------------------------------ les seuils
def grille(ligne, pas, ecart=False, k=8):
    """Seuils candidats : multiples du pas autour de la ligne (k de chaque côté) ; pour l'écart, 0 est remplacé par 1
    (pas de match nul au basket : « écart ≥ 1 » = le domicile gagne)."""
    g0 = int(pas * round(float(ligne) / pas))
    out = []
    for j in range(-k, k + 1):
        s = g0 + j * pas
        if ecart and s == 0:
            s = 1
        if s not in out:
            out.append(s)
    return sorted(out)


def pct(p):
    """% affiché, entier (arrondi classique, ,5 vers le haut)."""
    return int(math.floor(100.0 * float(p) + 0.5))


def cote_juste(p_entier):
    """La cote juste 1/p du % AFFICHÉ (entier), à 2 décimales."""
    return round(100.0 / p_entier, 2) if p_entier else None


def seuils(Q, centre, ligne, pas, ecart=False, n=N_SEUILS):
    """[{s, p, cj}] : les n seuils de la grille les plus proches de la ligne dont le % affiché reste entre P_MIN et
    P_MAX, rangés par seuil croissant (p décroissant)."""
    G = grille(ligne, pas, ecart)
    P = p_au_moins(Q, centre, G)
    ok = [(s, pct(p)) for s, p in zip(G, P) if P_MIN <= pct(p) <= P_MAX]
    ok.sort(key=lambda x: (abs(x[0] - float(ligne)), x[0]))
    ok = sorted(ok[:n])
    return [{'s': int(s), 'p': p, 'cj': cote_juste(p)} for s, p in ok]


# ------------------------------------------------------------------------------------------------ le champ du match
_CACHE = {}


def charger(chemin=None):
    """Le fichier de l'étude (tables + verdicts) ; {} s'il manque ou est illisible."""
    chemin = chemin or FICHIER
    if chemin not in _CACHE:
        try:
            with open(chemin, encoding='utf-8') as f:
                _CACHE[chemin] = json.load(f)
        except (OSError, ValueError):
            _CACHE[chemin] = {}
    return _CACHE[chemin]


def _nombre(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def centres(T, centre_dom, centre_ext, p_dom):
    """Les centres des 4 familles pour un match : {famille: (table de quantiles, centre)} ; None si une table manque."""
    total = float(centre_dom) + float(centre_ext)
    i = tranche(T.get('bornes_total'), total)
    tab = T.get('tables') or {}
    try:
        Qt, Qe, Qd, Qx = (tab[f][i] for f in ('total', 'ecart', 'pts_dom', 'pts_ext'))
    except (KeyError, IndexError, TypeError):
        return None
    if not (Qt and Qe and Qd and Qx):
        return None
    return {'total': (Qt, total), 'ecart': (Qe, ancrer(Qe, p_dom)), 'pts_dom': (Qd, float(centre_dom)),
            'pts_ext': (Qx, float(centre_ext))}


def paliers(comp, centre_dom, centre_ext, p_dom, score_dom, score_ext, etude=None):
    """1110 : le champ `paliers` d'un match à venir, ou None (étude absente, compétition inconnue, données manquantes).
    centre_dom / centre_ext : score attendu de l'algo avant arrondi ; p_dom : % du domicile affiché (0 à 1) ;
    score_dom / score_ext : le score attendu AFFICHÉ (entiers, basket/score_affiche.py) → les lignes de l'algo.
    {regle, total: {ligne_algo, seuils: [{s, p, cj}], valide}, ecart: {…}, pts_dom: {…}, pts_ext: {…}} ;
    un bloc non validé par l'étude : valide false et seuils [] (rien ne s'affiche)."""
    E = charger() if etude is None else etude
    T = ((E or {}).get('competitions') or {}).get(comp)
    if not T or not all(_nombre(x) for x in (centre_dom, centre_ext, p_dom, score_dom, score_ext)):
        return None
    if not 0.0 < float(p_dom) < 1.0:
        return None
    C = centres(T, centre_dom, centre_ext, p_dom)
    if C is None:
        return None
    sd, se = int(round(float(score_dom))), int(round(float(score_ext)))
    lignes = {'total': sd + se, 'ecart': sd - se, 'pts_dom': sd, 'pts_ext': se}
    verdicts = T.get('valide') or {}
    pas = PAS.get(comp) or PAS['E']
    out = {'regle': E.get('regle_id') or REGLE}
    for f in FAMILLES:
        fam = 'pts' if f.startswith('pts') else f
        ok = bool(verdicts.get(fam))
        Q, c = C[f]
        b = {'ligne_algo': lignes[f], 'seuils': seuils(Q, c, lignes[f], pas[fam], ecart=(f == 'ecart')) if ok else [],
             'valide': ok}
        if not ok:      # le détail chiffré du refus reste dans basket/etude_paliers_basket.json (raisons)
            b['raison'] = "pas validé par l'étude 1110 (fiabilité insuffisante sur les saisons jugées)"
        out[f] = b
    return out


def ajouter(bloc, comp, centre_dom, centre_ext, p_dom, etude=None):
    """1110 : pose bloc['paliers'] sur un match À VENIR (score attendu affiché déjà dans bloc) ; jamais bloquant.
    Rend True si le champ a été posé."""
    try:
        if bloc.get('statut') != 'a_venir':
            return False
        P = paliers(comp, centre_dom, centre_ext, p_dom, bloc.get('score_dom'), bloc.get('score_ext'), etude)
        if P:
            bloc['paliers'] = P
            return True
    except Exception:  # noqa: BLE001 — jamais bloquant : le match garde l'affichage d'avant
        pass
    return False
