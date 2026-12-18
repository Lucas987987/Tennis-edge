# -*- coding: utf-8 -*-
"""1076 (18/12/2026, Lucas : « lorsqu'un % de matchs comme le 53-47, que ça ne fasse pas égalité sur le score
proposé ») — LE SCORE ATTENDU AFFICHÉ, EN ENTIERS, TOUJOURS DANS LE SENS DU %.

D'où venait l'égalité : le modèle par possessions (basket/previsions.py, et la NBA) donne un score attendu en
décimales, cohérent avec le % (marge_coherente 928). Chaque score était arrondi SÉPARÉMENT à l'entier : un écart
attendu de moins d'un point (87,2 – 86,9 pour 53 % / 47 %) donnait 87 – 87. Au basket, il n'y a pas de match nul.
Même chose quand le % affiché ne vient pas exactement du même calcul que le score (NBA : % corrigé par les joueurs
présents 914 ; match terminé : % PUBLIÉ figé avant le match) : l'arrondi pouvait même désigner l'autre vainqueur.

RÈGLE (une seule fonction, score_entier ; la même en JS dans algo/basket.html, scoreEntier1076) :
  1. chaque score est arrondi à l'entier le plus proche (exactement ,5 : vers le pair, comme round() de Python et
     comme avant) ; si le résultat désigne déjà le vainqueur du % avec au moins 1 point d'écart, il reste tel quel ;
  2. sinon (égalité, ou sens contraire au %) : écart affiché de 1 point en faveur du vainqueur du %, et le total
     affiché est l'entier impair le plus proche du total attendu non arrondi (à égale distance : le plus haut).
     Ex. 87,2 – 86,9 à 53 % : total 174,1 → 175 → 88 – 87 ;
  3. qui est le vainqueur du % : p_dom > 0,5 → domicile ; p_dom < 0,5 → extérieur ; p_dom exactement 0,5 (ou
     inconnu) → le signe de l'écart non arrondi, et à écart nul le domicile.
Rien ne change au % ni aux bilans (aucun bilan ne lit le score attendu ; le bilan public compte le % publié contre
le vainqueur). Pour un score déjà entier et déjà dans le sens du %, la fonction ne change rien (idempotente).
Sans dépendance : importable seul (les workflows en checkout partiel l'ajoutent à côté de post_offerts.py)."""
import math


def _nombre(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def arrondi_entier(x):
    """L'entier le plus proche ; exactement ,5 : vers le pair (round() de Python, comme les fichiers d'avant 1076)."""
    return int(round(float(x)))


def sens(sd, se, p_dom):
    """+1 si le % désigne le domicile vainqueur, −1 l'extérieur (règle 3 ; p_dom entre 0 et 1)."""
    if _nombre(p_dom) and float(p_dom) != 0.5:
        return 1 if float(p_dom) > 0.5 else -1
    d = float(sd) - float(se)
    return -1 if d < 0 else 1


def score_entier(sd, se, p_dom):
    """1076 : (domicile, extérieur) en entiers, jamais à égalité, toujours dans le sens du % (p_dom entre 0 et 1) ;
    None si un des deux scores manque."""
    if not (_nombre(sd) and _nombre(se)):
        return None
    sd, se = float(sd), float(se)
    s = sens(sd, se, p_dom)
    a, b = arrondi_entier(sd), arrondi_entier(se)
    if s * (a - b) >= 1:
        return a, b
    t = sd + se
    bas = 2 * math.floor((t - 1) / 2) + 1             # l'impair le plus haut ≤ total (écart de 1 : total impair)
    n = bas if t - bas < bas + 2 - t else bas + 2      # à égale distance : le plus haut
    return (n + s) // 2, (n - s) // 2


def p_affiche(m):
    """Le % affiché pour ce match, entre 0 et 1 : celui PUBLIÉ avant le match une fois terminé (comme la carte du
    site, pxP), sinon le % du moment ; None sans %."""
    p = m.get('p_publie') if m.get('statut') == 'termine' and _nombre(m.get('p_publie')) else m.get('p_dom')
    return float(p) / 100.0 if _nombre(p) else None


def score_match(m):
    """1076 : le score attendu affiché d'un match du fichier (domicile, extérieur), ou None."""
    return score_entier(m.get('score_dom'), m.get('score_ext'), p_affiche(m))


def aligner(m):
    """1076 : réécrit score_dom / score_ext d'un match du fichier en entiers cohérents avec le % affiché (même type
    flottant qu'avant : 87.0). Rend True si le score a changé."""
    sc = score_match(m)
    if sc is None:
        return False
    avant = (m.get('score_dom'), m.get('score_ext'))
    m['score_dom'], m['score_ext'] = float(sc[0]), float(sc[1])
    return avant != (m['score_dom'], m['score_ext'])


def texte(m, sep='-'):
    """« 88-87 » (ou avec un autre séparateur), ou None."""
    sc = score_match(m)
    return f'{sc[0]}{sep}{sc[1]}' if sc else None
