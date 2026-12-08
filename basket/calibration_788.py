#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/calibration_788.py — paquet 788 (08/12/2026, Lucas : brancher les valeurs attendues retenues par l'étude 783 et
refaire pour elles les % « au moins N », compétition par compétition, pour que la page reste calibrée). Aucune cote.

Pourquoi : l'étude 783 a retenu (seuil de 2 %) une meilleure valeur attendue pour quelques statistiques, dans UNE
compétition à la fois. Les % « au moins N » de la page (tables 758 et 764) ont été appris autour de la valeur affichée
jusqu'ici, les deux compétitions mélangées : changer la valeur sans refaire la table rendrait les % faux.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus) :
  Candidats : les (compétition, statistique) dont le centre est « retenu » par l'étude 783 (etude_precision.json,
    resume.centre_retenu) : EuroLeague tirs à 2 tentés ; EuroCup points, tirs à 2 réussis, tirs à 2 tentés, lancers
    réussis, lancers tentés, passes, interceptions. Rien d'autre n'est regardé. Chaque compétition À PART.
  Une statistique n'est BRANCHÉE dans une compétition que si les TROIS conditions sont vraies :
    (1) ÉTUDE 783, verdicts repris tels quels (jugés par 783 sur 2020-21 → 2025-26, on ne les rejuge pas) : centre
        retenu ET fourchette « 8 fois sur 10 » autour du nouveau centre retenue (couverture 79-82 % globale et par
        tranche de régularité) — c'est-à-dire a_brancher = {centre: vrai, fourchette: « nouveau »}. Sinon : pas
        branchée, et rien n'est calculé pour elle (lancers réussis d'EuroCup : centre retenu, fourchette non).
    (2) TABLE « AU MOINS N » calibrée autour du NOUVEAU centre, dans CETTE compétition :
        - valeur attendue = le nouveau centre de 783 (basket/etude_precision.py, prevoir_783, paramètres de la sortie
          json appris sur 2007-08 → 2019-20, rien n'est réappris), ARRONDI à une décimale, comme la page le reçoit ;
        - UNE SEULE loi par statistique, celle que la page utilise déjà pour elle (aucun choix entre candidats sur la
          période jugée) : table des écarts de l'étude 758 (quantiles 2 → 98 % de réel − attendu, par décile de la
          valeur attendue) pour les statistiques calibrées par 758 ; sinon la loi retenue par l'étude 764 (loi
          empirique entière, ou binomiale négative) ; une statistique sans % aujourd'hui n'en reçoit pas ;
        - table apprise sur 2015-16 → 2019-20 (comme 758, 764 et 787), avec les seules lignes de la compétition ;
        - jugée UNE SEULE FOIS sur 2021-22 → 2025-26 (le huis clos 2020-21 à part, pour information, comme 748 et
          787 ; il ne décide de rien), avec le critère et la grille des études 758 et 764, inchangés : pour chaque
          joueur des questions « au moins N », N entier autour de la valeur attendue arrondie (de −6 à +6 pour les
          points, de −3 à +3 pour les autres, N ≥ 1), probabilités rangées par tranches de 10 % ; CALIBRÉE si, dans
          chaque tranche d'au moins 200 questions, |% annoncé moyen − fréquence réelle| ≤ 3 points ;
        - au moins 1 000 cas (lignes joueur × match) jugés, sinon pas de verdict (pas branchée) ;
        - la table jugée est celle qui est écrite dans la sortie (arrondie), pas une version plus précise.
    (3) FOURCHETTE TELLE QU'AFFICHÉE : la fourchette 783 autour du nouveau centre, bornes arrondies à une décimale
        comme sur la page, couvre 75-85 % des cas sur 2021-22 → 2025-26 (la cible d'affichage du paquet 787).
  Fourchette « 1 fois sur 2 » : affichée seulement si 783 la dit affichable (48-52 % globale et par tranche) ET si,
    telle qu'affichée (arrondie), elle couvre 45-55 % sur 2021-22 → 2025-26. Sinon la statistique est branchée sans
    fourchette « 1 fois sur 2 ».
  Une statistique non branchée garde tout l'affichage actuel dans cette compétition : centre actuel, fourchettes 787,
    tables 758/764. Rien n'est rattrapé après coup (pas de deuxième loi, pas de seuil assoupli).
  À savoir (écrit avant) : les paramètres du centre ont été appris sur 2007-08 → 2019-20, qui contient la période où
    la table est apprise ; les écarts y sont donc un rien plus serrés qu'en vrai. Le jugement se fait hors de cette
    période : si cela suffit à décalibrer une table, elle échoue et n'est pas branchée.

NOTES D'EXÉCUTION (08/12/2026, écrites APRÈS le jugement ; la règle ci-dessus n'a pas été touchée, rien n'a été rejugé) :
  - Résultat : branchées = EuroLeague tirs à 2 tentés ; EuroCup points et tirs à 2 tentés. Les 5 autres gardent
    l'affichage actuel (raison de chacune dans la sortie, clé « non_branche »).
  - La condition (3) a compté : pour les petits nombres (tirs à 2 réussis, passes, interceptions, lancers tentés en
    EuroCup), la fourchette 783 a souvent un bas à 0,02 ou 0,04 : pour 783 un match à 0 est « dehors » (d'où ses
    80 %), mais la page arrondit ce bas à 0,0 et le match à 0 est « dedans » : telle qu'affichée, elle couvre 86 à
    93 %. Les tables « au moins N » de tirs à 2 réussis, passes et interceptions étaient calibrées : c'est la
    fourchette affichée seule qui les écarte. La règle s'applique telle quelle.
  - Pour information (mesuré après coup, ne décide de rien) : les fourchettes 787 actuellement affichées, mesurées
    de la même façon (bornes arrondies), couvrent elles aussi plus que leur étiquette pour ces statistiques en
    EuroCup (tirs à 2 réussis 86,1 %, passes 86,2 %, lancers tentés 85,4 %, lancers réussis 86,2 %, interceptions
    89,5 %) ; 787 les avait jugées sans l'arrondi. À traiter à part si Lucas le décide.
  - Lancers tentés d'EuroCup : une tranche dépasse 3 points (annoncé 82,7 %, réel 85,7 %) ; le « pire écart » écrit est
    calculé sur les valeurs arrondies des tranches, il peut donc s'afficher « 3.0 » alors que le critère (non
    arrondi, comme 758) est dépassé.
  - Le message de raison d'une table non calibrée a été reformulé après coup (texte seulement).

Usage : python basket/calibration_788.py [dossier brut] [sortie json]
"""
import datetime as dt
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_joueurs as EJ  # noqa: E402
import etude_questions as EQ  # noqa: E402
import etude_calibration_stats as ECS  # noqa: E402

SORTIE = os.path.join(ICI, 'calibration_788.json')
APPRENDRE, JUGER, HUIS_CLOS = (2015, 2019), (2021, 2025), 2020
SEUIL_N = 1000
CIBLE_80, CIBLE_50 = (75.0, 85.0), (45.0, 55.0)          # telle qu'affichée (cibles du paquet 787)
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
GRANDES = ('points', 'minutes', 'evaluation')            # grille ±6 (étude 758) ; ±3 pour les autres


def lois_en_production():
    """La loi « au moins N » que la page utilise aujourd'hui pour chaque statistique : 'ecarts' (table 758),
    'empirique' ou 'binomiale_negative' (764). Une statistique sans % aujourd'hui n'est pas dans le résultat."""
    with open(os.path.join(ICI, 'etude_questions.json'), encoding='utf-8') as f:
        Q = json.load(f)
    with open(os.path.join(ICI, 'etude_calibration_stats.json'), encoding='utf-8') as f:
        Q2 = json.load(f)
    out = {s: 'ecarts' for s, x in (Q.get('joueurs') or {}).items() if (x.get('fiabilite') or {}).get('calibree')}
    for s, x in (Q2.get('stats') or {}).items():
        if s not in out and x.get('calibree') and x.get('table'):
            out[s] = x['loi']
    return out


def candidats(doc783):
    """[(comp, stat, condition 1 remplie ?, verdicts 783)] pour les centres retenus par l'étude 783."""
    out = []
    for cle in doc783['resume']['centre_retenu']:
        comp, s = cle.split(':')
        st = doc783['stats'][comp][s]
        fo = st['fourchettes']['nouveau']
        ab = st.get('a_brancher') or {}
        v = {'centre': st['centre']['verdict'], 'gain_eam_pct': st['centre']['juge']['gain_pct'],
             'erreur_type_pct': st['centre']['juge']['erreur_type_pct'], 'n_juge_783': st['centre']['juge']['n'],
             'fourchette_80_retenue': bool(fo['retenue_80']), 'fourchette_50_affichable': bool(fo['affichable_50']),
             'couverture_80': fo['juge']['candidat']['couverture_80'],
             'couverture_80_tranches': fo['juge']['candidat']['couverture_80_tranches'],
             'couverture_50': fo['juge']['candidat']['couverture_50'],
             'couverture_50_tranches': fo['juge']['candidat']['couverture_50_tranches'],
             'largeur_mediane_80': fo['juge']['candidat']['largeur_mediane_80'],
             'largeur_mediane_50': fo['juge']['candidat']['largeur_mediane_50']}
        ok = bool(ab.get('centre')) and ab.get('fourchette') == 'nouveau' and v['centre'] == 'retenu' \
            and v['fourchette_80_retenue'] and s in ((doc783.get('brancher') or {}).get(comp) or {}).get('centres', {})
        out.append((comp, s, ok, v))
    return out


def apprendre(loi, att, reel):
    """La table de la loi, arrondie comme dans les études 758 (2 décimales) et 764 (4 décimales)."""
    if loi == 'ecarts':
        return [[round(x, 2) for x in t] for t in EQ.table_ecarts(att, reel)]
    if loi == 'empirique':
        return ECS.table_empirique(att, reel)
    if loi == 'binomiale_negative':
        return ECS.table_binomiale(att, reel)
    raise ValueError(loi)


def p_au_moins(loi, T, att, n):
    """P(réel ≥ n) : exactement les fonctions des études 758 et 764 (celles que la page reproduit)."""
    return EQ.p_au_moins(T, att, n) if loi == 'ecarts' else ECS.p_au_moins(loi, T, att, n)


def questions(lignes, loi, T, stat):
    """La grille des études 758/764 : [(p annoncé, arrivé 0/1)] pour des lignes (attendu, réel)."""
    larg, paires, memo = (6 if stat in GRANDES else 3), [], {}
    for a, y in lignes:
        base = int(round(a))
        for d in range(-larg, larg + 1):
            n = base + d
            if n < 1 and stat != 'evaluation':
                continue
            if (a, n) not in memo:
                memo[(a, n)] = p_au_moins(loi, T, a, n)
            paires.append((memo[(a, n)], int(y >= n)))
    return paires


def couverture(L, a, b):
    """% des lignes dont le réel tombe entre les bornes a et b (indices dans la ligne), bornes arrondies à 0,1."""
    if not L:
        return None
    return round(100 * sum(1 for x in L if round(x[a], 1) <= x[1] <= round(x[b], 1)) / len(L), 2)


def juger_un(comp, stat, loi, L):
    """L : [(saison, réel, centre arrondi, bas80, haut80, bas50, haut50)] de la compétition. Rend le bloc de sortie."""
    def per(p):
        return [x for x in L if p[0] <= x[0] <= p[1]]
    A, J, H = per(APPRENDRE), per(JUGER), per((HUIS_CLOS, HUIS_CLOS))
    T = apprendre(loi, [x[2] for x in A], [x[1] for x in A])
    fb = EQ.fiabilite(questions([(x[2], x[1]) for x in J], loi, T, stat))
    fh = EQ.fiabilite(questions([(x[2], x[1]) for x in H], loi, T, stat)) if H else None
    # la fourchette telle qu'affichée : lignes (saison, réel, centre, bas80, haut80, bas50, haut50)
    return {'loi': loi, 'table': T, 'n_appris': len(A), 'n_juge': len(J), 'fiabilite': fb,
            'pire_ecart': ECS.pire_ecart(fb), 'calibree': bool(fb['calibree'] and len(J) >= SEUIL_N),
            'huis_clos_2020_21': {'n': len(H), 'fiabilite': fh, 'pire_ecart': ECS.pire_ecart(fh) if fh else None},
            'fourchette_affichee': {'couverture_80': couverture(J, 3, 4), 'couverture_50': couverture(J, 5, 6),
                                    'couverture_80_huis_clos': couverture(H, 3, 4),
                                    'couverture_50_huis_clos': couverture(H, 5, 6),
                                    'largeur_mediane_80': round(float(np.median([round(x[4], 1) - round(x[3], 1) for x in J])), 2) if J else None,
                                    'largeur_mediane_50': round(float(np.median([round(x[6], 1) - round(x[5], 1) for x in J])), 2) if J else None},
            'eam_centre_juge': round(float(np.mean([abs(x[1] - x[2]) for x in J])), 4) if J else None}


def decider(v783, cond1, bloc):
    """(branchée ?, « 1 fois sur 2 » affichée ?, raison) d'après la règle."""
    if not cond1:
        return False, False, "étude 783 : centre retenu mais fourchette « 8 fois sur 10 » autour du nouveau centre non retenue"
    if bloc is None:
        return False, False, "pas de % « au moins N » aujourd'hui pour cette statistique : aucune loi à réapprendre"
    if bloc['n_juge'] < SEUIL_N:
        return False, False, f"moins de {SEUIL_N} cas jugés : pas de verdict"
    if not bloc['fiabilite']['calibree']:
        return False, False, ("table « au moins N » non calibrée autour du nouveau centre : au moins une tranche à plus de 3 points ("
                             + ', '.join(f"annoncé {t['annonce']} %, réel {t['reel']} %" for t in bloc['fiabilite']['tranches']
                                         if t['n'] >= 200 and abs(t['annonce'] - t['reel']) >= 2.95) + ')')
    c80, c50 = bloc['fourchette_affichee']['couverture_80'], bloc['fourchette_affichee']['couverture_50']
    if not (c80 is not None and CIBLE_80[0] <= c80 <= CIBLE_80[1]):
        return False, False, f"fourchette « 8 fois sur 10 » telle qu'affichée hors cible ({c80} %)"
    ok50 = bool(v783['fourchette_50_affichable'] and c50 is not None and CIBLE_50[0] <= c50 <= CIBLE_50[1])
    return True, ok50, 'les trois conditions sont remplies'


def lignes_783(M, p783, comp, stat):
    """[(saison, réel, centre arrondi, bas80, haut80, bas50, haut50)] des matchs joués de la compétition."""
    j = EJ.NOMS.index(stat)
    reel = {}
    out = []
    for (i, pid), d in p783.items():
        m = M[i]
        if m['comp'] != comp or m.get('futur') or stat not in d or d[stat][6] != 1:
            continue
        if i not in reel:
            reel[i] = {p: v for code in (m['dom'], m['ext']) for p, v, _ in m['joueurs'].get(code, [])}
        x = d[stat]
        out.append((m['saison'], float(reel[i][pid][j]), round(x[0], 1), x[1], x[2], x[3], x[4]))
    return out


def main(argv):
    import etude_precision as EPR
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    doc783 = EPR.charger_sortie()
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        regle_j = json.load(f)['stats']
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        regle_eq = json.load(f)['candidat']
    lois = lois_en_production()
    cands = candidats(doc783)
    M = EJ.charger_joueurs(dossier)
    p783 = EPR.prevoir_783(M, regle_j, regle_eq, EPR.complements(dossier), doc783)
    out = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 788,
           'regle': __doc__.split('RÈGLE', 1)[1].split("NOTES D'EXÉCUTION")[0].strip(),
           'notes_d_execution': __doc__.split("NOTES D'EXÉCUTION", 1)[1].split('Usage :')[0].strip(),
           'periodes': {'table_apprise': '2015-16 → 2019-20', 'jugee': '2021-22 → 2025-26',
                        'a_part_pour_information': '2020-21 (huis clos)',
                        'verdicts_783_repris': '2020-21 → 2025-26 (centre et fourchettes, jugés par 783)'},
           'lecture': {'ecarts': "table 758 : lignes [borne basse, borne haute, quantiles 2 % → 98 % de (réel − attendu)]",
                       'empirique': "table 764 : lignes [valeur attendue, P(≥1), P(≥2), …] ; interpoler selon la valeur attendue",
                       'binomiale_negative': "table 764 : lignes [valeur attendue, moyenne réelle, dispersion φ]"},
           'stats': {'E': {}, 'U': {}}, 'branche': {'E': [], 'U': []}, 'non_branche': {'E': {}, 'U': {}}}
    for comp, s, cond1, v783 in cands:
        loi = lois.get(s)
        bloc = None
        if cond1 and loi:
            bloc = juger_un(comp, s, loi, lignes_783(M, p783, comp, s))
        ok, ok50, raison = decider(v783, cond1, bloc)
        out['stats'][comp][s] = {'branchee': ok, 'affiche_50': ok50, 'raison': raison, 'etude_783': v783, **(bloc or {})}
        if ok:
            out['branche'][comp].append(s)
        else:
            out['non_branche'][comp][s] = raison
        fb = (bloc or {}).get('fiabilite')
        print(f"{NOM_COMP[comp]:10s} {s:14s} {'BRANCHÉE' if ok else 'non     '} · {raison}"
              + (f" · loi {loi} · {bloc['n_juge']} cas, {fb['questions']} questions · pire écart {bloc['pire_ecart']} · "
                 + ' '.join(f"{t['annonce']:.0f}/{t['reel']:.0f}" for t in fb['tranches'])
                 + f" · fourchette affichée {bloc['fourchette_affichee']['couverture_80']} % / {bloc['fourchette_affichee']['couverture_50']} %"
                 if bloc else ''), flush=True)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
