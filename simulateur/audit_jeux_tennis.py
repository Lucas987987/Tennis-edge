#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_jeux_tennis.py — paquet 1230 (31/12/2026, Lucas : « fais-le »). AUDIT PAR TRANCHES du TOTAL DE JEUX annoncé au
tennis (nombre moyen de jeux de la fiche figée au dernier passage) contre le total réel. L'étude 1186 avait vu les « plus
de X,5 jeux » un peu sous-annoncés (+1,1 point) sans qu'un recalage passe. Descriptif : rien ne change ; un écart net
ouvre une étude avec sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données : simulateur/journal_pronostics/fiches (« dernier » : jeux_moyen) et Tennis_Edge_Lab/live/pronostics_resultats.json
(« reel » : jeux) ; matchs non interrompus, score valide. Tranches : circuit ; circuit × surface (dur, terre, intérieur) ;
circuit × format (2 ou 3 sets gagnants) ; circuit × match serré ou non (% du favori moins ou plus de 65) ; mois.
Mesure : matchs, jeux annoncés, jeux réels, écart (jeux), z (écart moyen sur son erreur type). ÉCART NET si au moins
300 matchs ET |écart| ≥ 0,5 jeu ET |z| ≥ 3 ET même signe avant et après le 15/11/2026.
Sortie : simulateur/audit_jeux_tennis.json.
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
PAQUET = 1230
SORTIE = os.path.join(ICI, 'audit_jeux_tennis.json')
MOITIE = '2026-11-15'


def lignes(racine=RACINE):
    F = {}
    for f in sorted(glob.glob(os.path.join(racine, 'simulateur', 'journal_pronostics', 'fiches', '*.json.gz'))):
        F.update(json.load(gzip.open(f, 'rt', encoding='utf-8')))
    R = {m['uid']: m for m in json.load(open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'),
                                             encoding='utf-8'))['matchs']}
    out = []
    for uid, f in F.items():
        reel = ((R.get(uid) or {}).get('reel')) or {}
        d = f.get('dernier') or {}
        if reel.get('interrompu') or reel.get('score_invalide'):
            continue
        try:
            a, r, ph = float(d.get('jeux_moyen')), float(reel.get('jeux')), float(d.get('p_home'))
        except (TypeError, ValueError):
            continue
        s = str(f.get('surface') or '').lower()
        out.append({'jour': str(f.get('debut') or '')[:10], 'circuit': f.get('circuit'),
                    'surface': 'terre' if 'clay' in s else ('interieur' if 'indoor' in s else 'dur'),
                    'format': str(f.get('meilleur_des') or ''), 'serre': max(ph, 1 - ph) < 0.65, 'a': a, 'r': r})
    return out


def mesurer(L):
    n = len(L)
    if not n:
        return None
    d = [x['r'] - x['a'] for x in L]
    m = sum(d) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in d) / (n - 1)) if n > 1 else 0.0
    return {'matchs': n, 'annonce': round(sum(x['a'] for x in L) / n, 2), 'reel': round(sum(x['r'] for x in L) / n, 2),
            'ecart': round(m, 2), 'z': round(m / (sd / math.sqrt(n)), 1) if sd > 0 else 0.0}


def main(argv):
    L = lignes(argv[1] if len(argv) > 1 else RACINE)
    G = {}
    for x in L:
        c = x['circuit']
        T = {'circuit': c, 'circuit_surface': f"{c}_{x['surface']}", 'circuit_format': f"{c}_bo{x['format']}",
             'circuit_match': f"{c}_{'serre' if x['serre'] else 'favori_net'}",
             'mois': {'10': 'octobre', '11': 'novembre', '12': 'decembre'}.get(x['jour'][5:7])}
        for fam, v in T.items():
            if v:
                G.setdefault((fam, v), []).append(x)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'matchs': len(L),
           'tranches': {}, 'ecarts_nets': []}
    for (fam, v), X in sorted(G.items()):
        m = mesurer(X)
        a, b = mesurer([x for x in X if x['jour'] < MOITIE]), mesurer([x for x in X if x['jour'] >= MOITIE])
        m['moities'] = [a['ecart'] if a else None, b['ecart'] if b else None]
        meme = bool(a and b and a['ecart'] * m['ecart'] > 0 and b['ecart'] * m['ecart'] > 0)
        m['ecart_net'] = bool(m['matchs'] >= 300 and abs(m['ecart']) >= 0.5 and abs(m['z']) >= 3 and meme)
        res['tranches'].setdefault(fam, {})[v] = m
        if m['ecart_net']:
            res['ecarts_nets'].append({'tranche': fam, 'valeur': v, **m})
    json.dump(res, open(SORTIE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"1230 : {len(L)} matchs, {len(res['ecarts_nets'])} écarts nets")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
