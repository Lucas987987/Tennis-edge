"""787 : DES FOURCHETTES VRAIES POUR LES 18 STATISTIQUES, « 8 FOIS SUR 10 » ET « 1 FOIS SUR 2 », PAR COMPÉTITION.

Pourquoi : l'étude 783 a montré que la fourchette affichée pour les 11 statistiques « moyenne de la saison » (points,
passes, tirs…) est trop courte : les quantiles 10-90 % des matchs du joueur cette saison ne couvrent que 65 % des cas
pour les points en EuroLeague et 56 % en EuroCup, sous l'étiquette « 8 fois sur 10 ». Lucas voulait des fourchettes
plus courtes : la seule fourchette courte honnête est la fourchette « 1 fois sur 2 » (une chance sur deux d'y tomber).

RÈGLE ÉCRITE AVANT (8 décembre 2026)
------------------------------------
- Centre : celui affiché aujourd'hui, inchangé (la prévision de l'algo pour les 7 statistiques retenues par l'étude 748,
  avec ses réglages ; sinon la moyenne de la saison du joueur, ou de la saison d'avant au tout début).
- Fourchette = centre + quantiles des écarts (réel − centre), par décile du centre, CHAQUE COMPÉTITION À PART : 10 et
  90 % pour « 8 fois sur 10 », 25 et 75 % pour « 1 fois sur 2 ». Appris sur 2015-16 → 2019-20 (comme l'étude 748),
  jugé une fois sur 2021-22 → 2025-26 (huis clos 2020-21 à part, comme 748).
- Affichée si la couverture jugée tombe dans 75-85 % (8 fois sur 10) et dans 45-55 % (1 fois sur 2), par compétition et
  par statistique. Sinon la page n'affiche pas cette fourchette pour cette statistique dans cette compétition.
- Rien ne change dans les % « au moins N » (tables 758/764, déjà vérifiées) ni dans la valeur affichée.

789 (correction, notée sans rien réapprendre) : la page reçoit le centre arrondi au dixième, et un bas de 0,04 affiché
0,0 englobait les matchs à 0. Les bornes sont maintenant arrondies vers l'intérieur (bas vers le haut, haut vers le bas)
et la couverture est AUSSI mesurée sur l'objet affiché (couverture_80_affichee, couverture_50_affichee). « 1 fois sur 2 »
n'est affichée que si cette couverture affichée tombe dans 45-55 %. Pour « 8 fois sur 10 », les petits nombres
(interceptions, contres) couvrent plus de 85 % une fois affichés (un intervalle de nombres entiers ne peut pas faire
80 %) : la fourchette reste affichée, car l'ancienne (65 % pour les points) était pire, et le bilan de la page donne la
couverture réelle affichée, sans l'arrondir à « 80 % ».

Usage : python basket/fourchettes_787.py [dossier brut] [sortie json]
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
import etude_possessions as EP  # noqa: E402

SORTIE = os.path.join(ICI, 'fourchettes_787.json')
APPRENDRE, JUGER, EXCLUE = EP.VALIDATION, EP.JUGER, EP.EXCLUE
NIVEAUX = (0.10, 0.25, 0.75, 0.90)
CIBLE_80, CIBLE_50 = (75.0, 85.0), (45.0, 55.0)


def table(c, e):
    """[[borne basse, borne haute, q10, q25, q75, q90] × 10 déciles du centre]."""
    b = np.quantile(c, np.linspace(0, 1, 11))
    out = []
    for b0, b1 in zip(b[:-1], b[1:]):
        s = e[(c >= b0) & (c <= b1)]
        q = np.quantile(s, NIVEAUX) if len(s) else np.zeros(4)
        out.append([round(float(b0), 3), round(float(b1), 3)] + [round(float(x), 3) for x in q])
    return out


def bornes(T, c, negatif=False):
    """(bas 80, bas 50, haut 50, haut 80) pour un centre c."""
    L = T[-1]
    for x in T:
        if c <= x[1]:
            L = x
            break
    v = [c + L[2], c + L[3], c + L[4], c + L[5]]
    return v if negatif else [max(0.0, y) for y in v]


def haut(x):
    return math.ceil(round(float(x) * 10, 6)) / 10


def bas(x):
    return math.floor(round(float(x) * 10, 6)) / 10


def couverture(T, c, y, negatif=False, affichee=False):
    if affichee:                                  # 789 : ce que la page montre (centre et bornes au dixième)
        B = np.array([(lambda b: [haut(b[0]), haut(b[1]), bas(b[2]), bas(b[3])])(bornes(T, round(float(x), 1), negatif)) for x in c])
    else:
        B = np.array([bornes(T, x, negatif) for x in c])
    c80 = float(((B[:, 0] <= y) & (y <= B[:, 3])).mean())
    c50 = float(((B[:, 1] <= y) & (y <= B[:, 2])).mean())
    return round(100 * c80, 2), round(100 * c50, 2), round(float(np.median(B[:, 3] - B[:, 0])), 2), round(float(np.median(B[:, 2] - B[:, 1])), 2)


def main():
    dossier = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, 'brut')
    sortie = sys.argv[2] if len(sys.argv) > 2 else SORTIE
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        RJ = json.load(f)['stats']
    M = EJ.charger_joueurs(dossier)
    caches, out = {}, {}
    for j, s in enumerate(EJ.NOMS):
        rg = RJ[s]['reglage']
        cle = (rg['demi_vie'], rg['poids_minutes'])
        if cle not in caches:
            caches[cle] = EJ.rejouer(M, None, *cle)
        L = caches[cle]
        algo = bool(RJ[s].get('retenu'))
        neg = s == 'evaluation'
        out[s] = {'centre': 'algo' if algo else 'moyenne de la saison'}
        for comp in ('E', 'U'):
            def tri(per):
                c, y = [], []
                for (i, cp, sa, v, t, p, pa, _, _) in L:
                    if cp != comp or not (per[0] <= sa <= per[1]) or sa == EXCLUE:
                        continue
                    c.append(((pa if rg['adversaire'] else p) if algo else t)[j])
                    y.append(v[j])
                return np.array(c), np.array(y)
            ca, ya = tri(APPRENDRE)
            cj, yj = tri(JUGER)
            T = table(ca, ya - ca)
            c80, c50, l80, l50 = couverture(T, cj, yj, neg)
            a80, a50, _, _ = couverture(T, cj, yj, neg, affichee=True)
            out[s][comp] = {'table': T, 'n_appris': int(len(ca)), 'n_juge': int(len(cj)), 'couverture_80': c80, 'couverture_50': c50,
                            'largeur_mediane_80': l80, 'largeur_mediane_50': l50,
                            'couverture_80_affichee': a80, 'couverture_50_affichee': a50,
                            'affiche_80': CIBLE_80[0] <= c80 <= CIBLE_80[1], 'affiche_50': CIBLE_50[0] <= a50 <= CIBLE_50[1]}
            print(f"{comp} {s:18s} {out[s]['centre'][:5]} 80 % : {c80} / affichée {a80} (largeur {l80}) · 50 % : {c50} / affichée {a50} (largeur {l50})", flush=True)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 787,
           'regle': __doc__.split('Usage')[0].strip(), 'stats': out}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
