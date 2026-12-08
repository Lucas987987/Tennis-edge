#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/etude_promus.py — paquet 772 (08/12/2026, Lucas : « S'il y a des vraies différences dans comment se passe le
match, il faut que les chiffres soient cohérents par rapport à chaque compétition. » … « lance l'étude »).
Étude privée : rien de public, aucune cote, rien n'est intégré (basket/previsions.py n'est pas touché).

Constat du paquet 771 : les notes sont rangées par (compétition, club) ; un club qui ARRIVE dans une compétition
repart donc de zéro, alors que, souvent, on a ses chiffres dans l'autre compétition (ou dans la même, plus tôt).
En EuroLeague l'algo est nettement moins bon quand un club arrivant joue.

RÈGLE (écrite ici AVANT tout calcul de prévision ou de résultat ; elle ne bouge plus) :
  Seul comptage fait avant d'écrire la règle : le CALENDRIER (combien de clubs arrivent, combien de matchs ils
    jouent) — aucun score, aucune prévision. Il sert à fixer N et le seuil du nombre de matchs ci-dessous.
  Données et découpage : ceux du paquet 747. Notes construites depuis 2007-08.
  Club ARRIVANT dans une compétition, une saison donnée : il n'y a joué aucun match la saison d'avant (première
    saison, ou retour après au moins une saison d'absence).
  Témoin : le modèle commun actuel (demi-vie 24, réduction 0,5, poids de la moyenne 5, avantage 0,02, pente 1,2).
  Candidat P (« héritage ») : le même modèle, mêmes réglages, sauf les notes de départ d'un club arrivant.
    Source = ses DERNIÈRES notes connues : celle des deux compétitions où il a joué le plus récemment (l'autre
      compétition, ou la même s'il revient ; à égalité de saison : la même). Sans aucune note nulle part : rien ne
      change (il repart de zéro, comme le témoin).
    Note source = la note que le modèle afficherait (moyenne pondérée mélangée à la moyenne de ligue, poids 5), après
      une réduction (0,5) par saison écoulée depuis son dernier match dans la compétition d'origine.
    Conversion, pour l'attaque, la défense (points par possession) et le rythme :
      relatif = note source / moyenne de ligue de la compétition d'ORIGINE ;
      départ  = moyenne de ligue de la compétition d'ARRIVÉE × (1 + k × (relatif − 1) + décalage) ;
      parts de points (3, 2, lancers) : même conversion part par part (sans décalage), puis ramenées à un total de 1.
    Décalage de niveau (attaque et défense seulement ; nul pour le rythme, les parts et les retours dans la même
      compétition) : un club moyen d'EuroCup n'est pas un club moyen d'EuroLeague. Pour chaque sens (EuroCup →
      EuroLeague, EuroLeague → EuroCup) et chaque k : décalage = moyenne, pondérée par le nombre de matchs, de
      [ (note réelle du club sur toute sa saison d'arrivée / moyenne de ligue de cette saison) − 1 − k × (relatif − 1) ]
      sur les clubs arrivés en 2015-16 → 2019-20 (au moins 5 matchs avec feuille), « relatif » étant lu dans les
      notes du témoin.
    Les notes de départ entrent dans la moyenne pondérée du club avec un poids de w matchs fictifs (elles
      remplacent ce qui restait de ses anciennes notes dans la compétition d'arrivée), puis s'effacent comme des
      matchs ordinaires.
    Grille : k = 0,5, 0,75, 1,0 × w = 2, 5, 10 (9 réglages, rien d'autre). UN SEUL couple (k, w), commun aux deux
      compétitions : celui qui donne le plus petit log loss sur les matchs concernés (définis ci-dessous) de la
      validation 2015-16 → 2019-20, les deux compétitions ensemble ; à égalité, le premier dans l'ordre de la grille.
  Apprentissage (k, w, décalage) : 2015-16 → 2019-20 SEULEMENT.
  Période jugée — honnêteté : 2021-22 → 2025-26 a DÉJÀ servi à juger le modèle commun (747) et à repérer ce problème
    (771). On juge donc sur 2020-21 + 2021-22 → 2025-26, UNE SEULE FOIS, en exigeant plus de 3 erreurs types au lieu
    de 2. La saison en cours (2026-27) n'est pas jugée.
  Mesure : log loss de P(victoire à domicile) ; gain = log loss du témoin − log loss de P ; erreur type par les
    différences match par match ; seuls comptent les matchs où les DEUX modèles ont un % (le témoin n'en a pas pour
    le tout premier match d'un club sans note dans la compétition).
  Matchs CONCERNÉS : ceux où joue un club arrivant QUI HÉRITE (source trouvée), pendant TOUTE sa saison d'arrivée
    (N = toute la saison : c'est la définition du constat du 771 ; l'héritage ne change aucun autre match de cette
    saison-là). Un critère « gain ≥ 0,001 sur tous les matchs » dépendrait surtout de la rareté des arrivants : le
    critère porte donc sur les matchs concernés, avec un garde-fou sur l'ensemble.
  P est RETENU dans une compétition seulement si, dans cette compétition, sur la période jugée :
    - au moins 250 matchs concernés. (Le calendrier en compte au plus 284 en EuroLeague et 327 en EuroCup : le seuil
      de 300 d'abord envisagé était hors d'atteinte en EuroLeague quoi qu'il arrive ; 250 est fixé ici, avant tout
      résultat, et ne sera pas baissé. Sous 250 : ne peut PAS être retenu.) ;
    - gain ≥ 0,01 de log loss sur les matchs concernés ;
    - gain > 3 erreurs types sur les matchs concernés ;
    - gain strictement positif sur les matchs concernés de la validation de cette compétition (même sens) ;
    - gain positif pour plus de la moitié des clubs arrivants jugés (peu de clubs : un seul ne doit pas tout faire) ;
    - aucune perte sur l'ENSEMBLE des matchs jugés de la compétition : gain ≥ −0,0005.
  Chaque compétition est décidée séparément.
  Pour information seulement, jamais un critère : 2020-21 seule, 2021-22 → 2025-26 seule, les 10 premiers matchs
    du club arrivant, l'erreur type calculée par club, le sens du passage, et les premiers matchs que seul P prévoit.

Usage : python basket/etude_promus.py [dossier brut] [sortie json]
"""
import datetime as dt
import json
import math
import os
import re
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402

SORTIE = os.path.join(ICI, 'etude_promus.json')
COMPS = ('E', 'U')
NOM_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}

COMMUN = (24, 0.5, 5, 0.02, 1.2)               # demi-vie, réduction, poids de la moyenne, avantage, pente (paquet 747)
VALIDATION = EP.VALIDATION                      # 2015-16 → 2019-20
JUGER = (2020, 2025)                            # 2020-21 + 2021-22 → 2025-26
GRILLE_K = (0.5, 0.75, 1.0)
GRILLE_W = (2, 5, 10)
N_PREMIERS = None                               # None = toute la saison d'arrivée (voir la règle)
SEUIL_N = 250
SEUIL_GAIN = 0.01
SEUIL_ERREURS_TYPES = 3
SEUIL_ENSEMBLE = -0.0005
MIN_MATCHS_DECALAGE = 5


# ------------------------------------------------------------------------------------------------- conversion
def autre(c):
    return 'U' if c == 'E' else 'E'


def convertir(notes, ligue_origine, ligue_arrivee, k, decalage=(0.0, 0.0)):
    """Notes de départ dans la compétition d'arrivée (voir la règle).
    notes : {'att', 'def', 'rythme', 'parts'} dans la compétition d'origine ; ligue_* : {'ppp', 'rythme', 'parts'} ;
    decalage : (attaque, défense), en relatif. Renvoie un dict de même forme que `notes`."""
    d_att, d_def = decalage
    out = {'att': ligue_arrivee['ppp'] * (1 + k * (notes['att'] / ligue_origine['ppp'] - 1) + d_att),
           'def': ligue_arrivee['ppp'] * (1 + k * (notes['def'] / ligue_origine['ppp'] - 1) + d_def),
           'rythme': ligue_arrivee['rythme'] * (1 + k * (notes['rythme'] / ligue_origine['rythme'] - 1))}
    po, pa = np.asarray(ligue_origine['parts'], dtype=float), np.asarray(ligue_arrivee['parts'], dtype=float)
    p = pa * (1 + k * (np.asarray(notes['parts'], dtype=float) / po - 1))
    p = np.maximum(p, 1e-6)
    out['parts'] = p / p.sum()
    return out


def _valeur(moy, prior, m0, f):
    """Valeur affichée d'une moyenne pondérée après une réduction f supplémentaire (sans la modifier)."""
    return (moy.s * f + m0 * np.asarray(prior, dtype=float)) / (moy.w * f + m0)


def _ligue(L):
    """Moyennes de ligue d'une compétition, comme les lit le modèle ; None tant qu'elle n'a aucun match."""
    if L is None or L['ppp'].s is None or L['rythme'].s is None:
        return None
    return {'ppp': float(L['ppp'].valeur(1.05, 0)), 'rythme': float(L['rythme'].valeur(72.0, 0)),
            'parts': L['parts'].valeur([0.3, 0.5, 0.2], 0)}


def source_de(eq, derniere, c, code):
    """Compétition des dernières notes connues du club (la plus récente ; à égalité : la même), ou None."""
    best = None
    for x in (c, autre(c)):                                   # la même d'abord : elle gagne les égalités
        E = eq.get((x, code))
        if E is None or E['att'].s is None or E['def'].s is None or (x, code) not in derniere:
            continue
        if best is None or derniere[(x, code)] > derniere[(best, code)]:
            best = x
    return best


def heritage(k, w, decalage=None, journal=None, appliquer=True):
    """Fabrique la fonction à passer à EP.possessions_simulees(..., heritage=…).
    k : part de l'écart à la moyenne qu'on garde ; w : poids de départ (matchs fictifs) ;
    decalage : {(origine, arrivée): (attaque, défense)} en relatif (absent : 0) ;
    journal : liste où noter chaque arrivée ; appliquer=False : noter sans rien changer (lecture des notes du témoin)."""
    decalage = decalage or {}

    def f(eq, lg, saison_vue, derniere, c, code, saison, reduction, m0):
        x = source_de(eq, derniere, c, code)
        ligue_o, ligue_a = _ligue(lg.get(x)) if x else None, _ligue(lg.get(c))
        if x is None or ligue_o is None or ligue_a is None:
            if journal is not None:
                journal.append({'comp': c, 'saison': saison, 'club': code, 'source': None})
            return
        S = eq[(x, code)]
        fr = reduction ** max(0, saison - saison_vue.get(x, saison))     # saison de l'origine pas encore commencée
        notes = {'att': float(_valeur(S['att'], ligue_o['ppp'], m0, fr)),
                 'def': float(_valeur(S['def'], ligue_o['ppp'], m0, fr)),
                 'rythme': float(_valeur(S['rythme'], ligue_o['rythme'], m0, fr)) if S['rythme'].s is not None else ligue_o['rythme'],
                 'parts': _valeur(S['parts'], ligue_o['parts'], m0, fr) if S['parts'].s is not None else ligue_o['parts']}
        if journal is not None:
            journal.append({'comp': c, 'saison': saison, 'club': code, 'source': x, 'source_saison': derniere[(x, code)],
                            'rel_att': notes['att'] / ligue_o['ppp'], 'rel_def': notes['def'] / ligue_o['ppp']})
        if not appliquer:
            return
        dep = convertir(notes, ligue_o, ligue_a, k, decalage.get((x, c), (0.0, 0.0)) if x != c else (0.0, 0.0))
        E = {}
        for nom in ('att', 'def', 'rythme', 'parts'):
            mo = EP.Moy()
            mo.s, mo.w = np.asarray(dep[nom], dtype=float) * w, float(w)
            E[nom] = mo
        eq[(c, code)] = E
    return f


# ------------------------------------------------------------------------------------------------- décalage
def notes_reelles(M):
    """(comp, saison, club) -> (attaque relative, défense relative, matchs) : points par possession du club sur
    toute la saison, divisés par la moyenne de ligue de cette compétition × saison."""
    eqp, lig = {}, {}
    for m in M:
        st = m.get('stats')
        if not st:
            continue
        a, b = st
        po = (EP.possessions(a) + EP.possessions(b)) / 2
        if po <= 0:
            continue
        k = (m['comp'], m['saison'])
        L = lig.setdefault(k, [0.0, 0.0])
        L[0] += a['Points'] + b['Points']
        L[1] += 2 * po
        for code, pour, contre in ((m['dom'], a['Points'], b['Points']), (m['ext'], b['Points'], a['Points'])):
            x = eqp.setdefault(k + (code,), [0.0, 0.0, 0.0, 0])
            x[0] += pour
            x[1] += contre
            x[2] += po
            x[3] += 1
    out = {}
    for (c, s, code), (pour, contre, po, n) in eqp.items():
        moy = lig[(c, s)][0] / lig[(c, s)][1]
        out[(c, s, code)] = (pour / po / moy, contre / po / moy, n)
    return out


def apprendre_decalage(arrivees, reelles, k, periode=VALIDATION):
    """{(origine, arrivée): (attaque, défense)} : écart moyen (pondéré par les matchs) entre la note réelle de la
    saison d'arrivée et la note héritée sans décalage, sur les clubs arrivés pendant `periode` depuis l'autre compétition."""
    acc = {}
    for a in arrivees:
        x, c = a.get('source'), a['comp']
        if not x or x == c or not periode[0] <= a['saison'] <= periode[1]:
            continue
        r = reelles.get((c, a['saison'], a['club']))
        if not r or r[2] < MIN_MATCHS_DECALAGE:
            continue
        z = acc.setdefault((x, c), [0.0, 0.0, 0.0, 0])
        z[0] += r[2] * (r[0] - 1 - k * (a['rel_att'] - 1))
        z[1] += r[2] * (r[1] - 1 - k * (a['rel_def'] - 1))
        z[2] += r[2]
        z[3] += 1
    return {sens: (z[0] / z[2], z[1] / z[2]) for sens, z in acc.items()}, {sens: z[3] for sens, z in acc.items()}


# ------------------------------------------------------------------------------------------------- mesure
def concernes(M, arrivees, n_premiers=N_PREMIERS):
    """Pour chaque match : la liste des clubs arrivants QUI HÉRITENT et qui y jouent (parmi leurs n premiers matchs
    de la saison d'arrivée ; None = toute la saison). Liste vide = match non concerné."""
    herite = {(a['comp'], a['saison'], a['club']) for a in arrivees if a.get('source')}
    rang, out = {}, []
    for m in M:
        L = []
        for code in (m['dom'], m['ext']):
            k = (m['comp'], m['saison'], code)
            rang[k] = rang.get(k, 0) + 1
            if k in herite and (n_premiers is None or rang[k] <= n_premiers):
                L.append(code)
        out.append(L)
    return out


def proba(R, a=COMMUN[4]):
    return [None if x is None else EP.pente(x[0], a) for x in R]


def differences(M, PT, PC):
    """Log loss témoin − log loss candidat, match par match (nan si l'un des deux n'a pas de %)."""
    d = np.full(len(M), np.nan)
    for i, (m, a, b) in enumerate(zip(M, PT, PC)):
        if a is not None and b is not None:
            y = m['pd'] > m['pe']
            d[i] = EP.ll(a, y) - EP.ll(b, y)
    return d


def gain(d):
    d = np.asarray(d, dtype=float)
    d = d[~np.isnan(d)]
    n = len(d)
    if not n:
        return {'n': 0}
    se = float(d.std(ddof=1) / math.sqrt(n)) if n > 1 else float('inf')
    return {'n': int(n), 'gain': round(float(d.mean()), 5), 'erreur_type': round(se, 5)}


def par_club(M, d, C, masque):
    """Gain moyen par club arrivant (comp, saison, club) sur les matchs choisis ; et erreur type du gain par grappes."""
    acc = {}
    for m, x, L, g in zip(M, d, C, masque):
        if not g or np.isnan(x):
            continue
        for code in L:
            acc.setdefault((m['comp'], m['saison'], code), []).append(x)
    moy = {k: float(np.mean(v)) for k, v in acc.items()}
    n = len(moy)
    tot = np.array([sum(v) for v in acc.values()])
    nb = sum(len(v) for v in acc.values())
    se = float(tot.std(ddof=1) * math.sqrt(n) / nb) if n > 1 else None
    return moy, se


def verdict(juge_concernes, validation_concernes, juge_ensemble, clubs_positifs, clubs):
    """La règle écrite en tête, appliquée à une compétition : (retenu, raison)."""
    j = juge_concernes
    if j.get('n', 0) < SEUIL_N:
        return False, f"moins de {SEUIL_N} matchs concernés ({j.get('n', 0)}) : ne peut pas être retenu"
    if validation_concernes.get('gain', -1) <= 0:
        return False, 'gain non positif sur la validation'
    if j['gain'] < SEUIL_GAIN:
        return False, f'gain inférieur à {SEUIL_GAIN} sur les matchs concernés'
    if not j['gain'] > SEUIL_ERREURS_TYPES * j['erreur_type']:
        return False, f'gain inférieur à {SEUIL_ERREURS_TYPES} erreurs types'
    if not 2 * clubs_positifs > clubs:
        return False, 'gain positif pour la moitié des clubs arrivants ou moins'
    if juge_ensemble.get('gain', -1) < SEUIL_ENSEMBLE:
        return False, "perte sur l'ensemble des matchs de la compétition"
    return True, 'tous les critères passent'


def compter(M, arrivees, saisons):
    """Par compétition et par saison : clubs engagés, arrivants, venus de l'autre compétition (avec ses notes), de
    retour dans la même (avec ses anciennes notes), sans aucun historique."""
    clubs = {}
    for m in M:
        clubs.setdefault((m['comp'], m['saison']), set()).update((m['dom'], m['ext']))
    out = {}
    for c in COMPS:
        out[c] = {}
        for s in saisons:
            A = [a for a in arrivees if a['comp'] == c and a['saison'] == s]
            out[c][f'{s}-{str(s + 1)[2:]}'] = [len(clubs.get((c, s), ())), len(A),
                                              sum(1 for a in A if a.get('source') == autre(c)),
                                              sum(1 for a in A if a.get('source') == c),
                                              sum(1 for a in A if not a.get('source'))]
    return out


def etude(M, journal=print):
    y_sais = np.array([m['saison'] for m in M])
    y_comp = np.array([m['comp'] for m in M])
    val = (y_sais >= VALIDATION[0]) & (y_sais <= VALIDATION[1])
    jug = (y_sais >= JUGER[0]) & (y_sais <= JUGER[1])

    # 1) témoin, et lecture (sans rien changer) des notes sources de chaque arrivée
    arrivees = []
    RT = EP.possessions_simulees(M, *COMMUN[:4], heritage=heritage(1.0, 0, journal=arrivees, appliquer=False))
    PT = proba(RT)
    reelles = notes_reelles(M)
    C = concernes(M, arrivees)
    conc = np.array([bool(L) for L in C])
    journal(f'{len(arrivees)} arrivées, dont {sum(1 for a in arrivees if a.get("source"))} avec héritage', flush=True)

    # 2) grille (k, w) sur la validation, décalage appris pour chaque k
    essais, best = [], None
    for k in GRILLE_K:
        dec, nb = apprendre_decalage(arrivees, reelles, k)
        for w in GRILLE_W:
            PC = proba(EP.possessions_simulees(M, *COMMUN[:4], heritage=heritage(k, w, dec)))
            d = differences(M, PT, PC)
            g = gain(d[val & conc])
            essais.append({'k': k, 'w': w, 'validation_concernes': g})
            journal(f'  k {k}, w {w} : validation {g}', flush=True)
            if best is None or g['gain'] > best[0]:            # même matchs : plus grand gain = plus petit log loss
                best = (g['gain'], k, w, dec, nb, d, PC)
    _, k, w, dec, nb, d, PC = best

    # 3) jugement unique
    def ll_moy(P, masque):
        v = [EP.ll(p, m['pd'] > m['pe']) for m, p, g, x in zip(M, P, masque, d) if g and not np.isnan(x)]
        return round(sum(v) / len(v), 5) if v else None

    premiers10 = np.array([bool(L) for L in concernes(M, arrivees, 10)])
    src = {(a['comp'], a['saison'], a['club']): a['source'] for a in arrivees if a.get('source')}
    par = {}
    for c in COMPS:
        mc = y_comp == c
        jc, vc, je = gain(d[jug & mc & conc]), gain(d[val & mc & conc]), gain(d[jug & mc])
        moy_clubs, se_clubs = par_club(M, d, C, jug & mc)
        pos = sum(1 for v in moy_clubs.values() if v > 0)
        ok, raison = verdict(jc, vc, je, pos, len(moy_clubs))
        seul = [EP.ll(p, m['pd'] > m['pe']) for m, a, p, g in zip(M, PT, PC, jug & mc) if g and a is None and p is not None]
        info_sens = {}
        for nom, x in (('venus_de_l_autre_competition', autre(c)), ('retours_dans_la_meme', c)):
            ms = np.array([any(src.get((m['comp'], m['saison'], code)) == x for code in L) for m, L in zip(M, C)])
            info_sens[nom] = gain(d[jug & mc & ms])
        par[c] = {
            'competition': NOM_COMP[c],
            'validation_concernes': dict(vc, log_loss_temoin=ll_moy(PT, val & mc & conc), log_loss_heritage=ll_moy(PC, val & mc & conc)),
            'juge_concernes': dict(jc, log_loss_temoin=ll_moy(PT, jug & mc & conc), log_loss_heritage=ll_moy(PC, jug & mc & conc)),
            'juge_ensemble': dict(je, log_loss_temoin=ll_moy(PT, jug & mc), log_loss_heritage=ll_moy(PC, jug & mc)),
            'clubs_arrivants_juges': len(moy_clubs), 'clubs_gain_positif': pos,
            'pour_information': {
                '2020-21_seule': gain(d[jug & mc & conc & (y_sais == 2020)]),
                '2021-22_a_2025-26': gain(d[jug & mc & conc & (y_sais >= 2021)]),
                '10_premiers_matchs': gain(d[jug & mc & premiers10]),
                'erreur_type_par_club': None if se_clubs is None else round(se_clubs, 5),
                'par_sens': info_sens,
                'premiers_matchs_prevus_par_heritage_seul': {'n': len(seul), 'log_loss': round(sum(seul) / len(seul), 5) if seul else None},
                'gain_par_club': {f'{s}-{str(s + 1)[2:]} {code}': round(v, 4) for (_, s, code), v in sorted(moy_clubs.items())}},
            'retenu': ok, 'raison': raison}
    noms_sens = {('U', 'E'): 'EuroCup_vers_EuroLeague', ('E', 'U'): 'EuroLeague_vers_EuroCup'}
    return {'temoin': dict(zip(('demi_vie', 'reduction', 'poids_moyenne', 'avantage', 'pente'), COMMUN)),
            'clubs_arrivants': {'lecture': '[clubs engagés, arrivants, venus de l’autre compétition, de retour dans la même, sans historique]',
                                'par_competition': compter(M, arrivees, range(2008, 2027))},
            'grille': essais,
            'choisi': {'k': k, 'w': w,
                       'decalage': {noms_sens[s]: {'attaque': round(v[0], 4), 'defense': round(v[1], 4), 'clubs': nb[s]}
                                    for s, v in sorted(dec.items())}},
            'par_competition': par,
            'retenus': [c for c in COMPS if par[c]['retenu']]}


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    M = EP.charger(dossier)
    print(f'{len(M)} matchs', flush=True)
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        c747 = json.load(f)['candidat']
    assert (c747['demi_vie'], c747['reduction'], c747['poids_moyenne'], c747['avantage'], c747['pente']) == COMMUN
    E = etude(M)
    rap = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'paquet': 772,
           'regle': "P (héritage) = notes de départ d'un club arrivant reprises de ses dernières notes connues (autre "
                    "compétition, ou la même), converties à l'échelle de la compétition d'arrivée, k × l'écart à la moyenne "
                    "+ décalage de niveau appris, poids w ; (k, w) parmi 0,5/0,75/1 × 2/5/10 et décalage appris sur "
                    "2015-16 → 2019-20 seulement ; jugé UNE fois contre le modèle commun sur 2020-21 + 2021-22 → 2025-26 ; "
                    "retenu, compétition par compétition, si sur les matchs où joue un club arrivant qui hérite (toute sa "
                    "saison d'arrivée) : ≥ 250 matchs, gain ≥ 0,01, gain > 3 erreurs types, gain positif sur la validation, "
                    "gain positif pour plus de la moitié des clubs ; et gain ≥ −0,0005 sur l'ensemble des matchs ; "
                    "rien n'est intégré",
           **E}
    s = json.dumps(rap, ensure_ascii=False, indent=1)
    s = re.sub(r'\[\s+([^\[\]{}]*?)\s+\]', lambda m: '[' + re.sub(r'\s*\n\s*', ' ', m.group(1)) + ']', s)
    with open(sortie, 'w', encoding='utf-8') as f:
        f.write(s + '\n')
    print(json.dumps({'choisi': rap['choisi'], 'par_competition': rap['par_competition'], 'retenus': rap['retenus']},
                     ensure_ascii=False, indent=1), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
