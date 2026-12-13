#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/notes_perf.py — paquet 935 (13/12/2026, Lucas : « note de performance des joueurs », sur le modèle de Sorare).

LA NOTE DE PERFORMANCE (0 à 100) d'un joueur sur un match : où se place son match parmi TOUS les matchs de joueurs des
saisons de référence de sa compétition (rang en pourcentage). 70 = mieux que 70 % des matchs de joueurs entrés en jeu.
  - NBA : à partir du « game score » (indice public de John Hollinger) : points + 0,4 × tirs réussis − 0,7 × tirs tentés
    − 0,4 × lancers francs manqués + 0,7 × rebonds offensifs + 0,3 × rebonds défensifs + interceptions + 0,7 × passes
    + 0,7 × contres − 0,4 × fautes − balles perdues ;
  - EuroLeague, EuroCup : à partir de l'évaluation officielle (PIR), chacune avec sa propre référence.
Référence FIGÉE (elle ne bouge plus d'un jour à l'autre) : saisons 2021-22 → 2025-26, joueurs entrés en jeu. Descriptif :
la note juge un match joué, elle ne prédit rien. Écrite dans basket/notes_ref.json : {comp: [101 seuils]} (seuil du
centile 0, 1, …, 100). La page (algo/basket.html, noteDe) et les pages Google calculent la même valeur et la même note.

Usage : python basket/notes_perf.py   (refait basket/notes_ref.json ; jamais en production)
"""
import bisect
import glob
import gzip
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, 'notes_ref.json')
SAISONS = (2021, 2022, 2023, 2024, 2025)
NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
IX = {s: i for i, s in enumerate(NOMS18)}


def valeur(comp, v):
    """La valeur notée d'une ligne (18 valeurs, ordre NOMS18) ; None si illisible ou joueur pas entré en jeu."""
    try:
        if v is None or not v[IX['minutes']] or float(v[IX['minutes']]) <= 0:
            return None
        if comp != 'N':
            e = v[IX['evaluation']]
            return None if e is None else float(e)
        g = lambda s: float(v[IX[s]])   # noqa: E731
        fgm, fga = g('t2_reussis') + g('t3_reussis'), g('t2_tentes') + g('t3_tentes')
        return (g('points') + 0.4 * fgm - 0.7 * fga - 0.4 * (g('lf_tentes') - g('lf_reussis')) + 0.7 * g('rebonds_off')
                + 0.3 * g('rebonds_def') + g('interceptions') + 0.7 * g('passes') + 0.7 * g('contres') - 0.4 * g('fautes') - g('pertes'))
    except (TypeError, ValueError, IndexError):
        return None


def note(seuils, x):
    """Valeur → note 0-100 (entier), par interpolation dans les 101 seuils."""
    if x is None or not seuils:
        return None
    if x <= seuils[0]:
        return 0
    if x >= seuils[-1]:
        return 100
    i = bisect.bisect_right(seuils, x) - 1
    a, b = seuils[i], seuils[i + 1]
    import math
    return int(math.floor((i + (x - a) / (b - a) if b > a else i) + 0.5))   # arrondi « au-dessus à 0,5 », comme Math.round de la page


_REF = {}


def references():
    if 'r' not in _REF:
        try:
            with open(SORTIE, encoding='utf-8') as f:
                _REF['r'] = json.load(f)
        except (OSError, ValueError):
            _REF['r'] = {}
    return _REF['r']


def note_de(comp, v):
    return note((references().get(comp) or {}).get('seuils'), valeur(comp, v))


def quantiles(V):
    V = sorted(V)
    n = len(V)
    return [round(V[min(n - 1, int(round(q / 100 * (n - 1))))], 2) for q in range(101)]


def construire():
    sys.path.insert(0, os.path.join(ICI, 'nba'))
    import previsions_nba as PN
    out = {'regle': __doc__.split('LA NOTE', 1)[1].split('Usage :')[0].strip(), 'saisons': list(SAISONS)}
    V = []
    for s in SAISONS:
        with gzip.open(os.path.join(ICI, 'nba', 'brut', f'NBA{s}.json.gz'), 'rt', encoding='utf-8') as f:
            d = json.load(f)
        for m in d['matchs'].values():
            if m.get('etoiles'):
                continue
            for L in (m.get('joueurs') or {}).values():
                for j in L:
                    x = valeur('N', PN.valeurs18(j))
                    if x is not None:
                        V.append(x)
    out['N'] = {'n': len(V), 'seuils': quantiles(V)}
    import etude_joueurs as EJ
    M = EJ.charger_joueurs(os.path.join(ICI, 'brut'))
    for comp in ('E', 'U'):
        W = [valeur(comp, v) for m in M if m['comp'] == comp and m['saison'] in SAISONS and not m.get('futur')
             for L in (m.get('joueurs') or {}).values() for _, v, _ in L]
        W = [x for x in W if x is not None]
        out[comp] = {'n': len(W), 'seuils': quantiles(W)}
    return out


if __name__ == '__main__':
    sys.path.insert(0, ICI)
    r = construire()
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    for c in ('N', 'E', 'U'):
        S = r[c]['seuils']
        print(c, r[c]['n'], 'médiane', S[50], 'centile 90', S[90], 'centile 99', S[99])


# ------------------------------------------------------------------------------------------------- 938 : note attendue
# NBA : étude basket/nba/etude_note_attendue_nba.py (retenue) — game score des valeurs centrales v2, fourchette apprise
# (écart réel − attendu, quantiles 10 % et 90 %). Europe : l'évaluation attendue (valeur et fourchette déjà publiées)
# convertie en note : la note est une fonction croissante de l'évaluation, sa médiane est la note de la médiane.
_ETUDE_938 = {}


def _regle_938():
    if 'r' not in _ETUDE_938:
        try:
            with open(os.path.join(ICI, 'nba', 'etude_note_attendue_nba.json'), encoding='utf-8') as f:
                d = json.load(f)
            _ETUDE_938['r'] = d.get('production') if d.get('retenu') else None
        except (OSError, ValueError):
            _ETUDE_938['r'] = None
    return _ETUDE_938['r']


def note_attendue(comp, s):
    """s : {stat: [centre, bas, haut, …]} d'un joueur avant son match → [note, note basse, note haute] ou None."""
    S = (references().get(comp) or {}).get('seuils')
    if not S or not s:
        return None
    c = lambda k: (s.get(k) or [None])[0]   # noqa: E731
    if comp != 'N':
        e = s.get('evaluation')
        if not e or len(e) < 3 or None in e[:3]:
            return None
        return [note(S, float(e[0])), note(S, float(e[1])), note(S, float(e[2]))]
    P = _regle_938()
    ks = ('points', 'tirs_reussis', 'tirs_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off', 'rebonds_def', 'interceptions', 'passes',
          'contres', 'fautes', 'pertes')
    if not P or any(c(k) is None for k in ks):
        return None
    g = (c('points') + 0.4 * c('tirs_reussis') - 0.7 * c('tirs_tentes') - 0.4 * (c('lf_tentes') - c('lf_reussis')) + 0.7 * c('rebonds_off')
         + 0.3 * c('rebonds_def') + c('interceptions') + 0.7 * c('passes') + 0.7 * c('contres') - 0.4 * c('fautes') - c('pertes'))
    return [note(S, g), note(S, g + P['q10']), note(S, g + P['q90'])]
