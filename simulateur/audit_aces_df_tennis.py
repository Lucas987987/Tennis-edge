#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_aces_df_tennis.py — paquet 1224 (31/12/2026, Lucas : « lance tout »). AUDIT PAR TRANCHES des ACES et DOUBLES FAUTES
annoncés au tennis : la feuille de match annoncée (aces et doubles fautes attendus de chaque joueur, fiche figée au dernier
passage avant le match) contre la feuille réelle. L'audit 1216 contrôlait le % de victoire ; celui-ci les nombres.
Descriptif : rien ne change ; un écart net ouvre une étude avec sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Données : simulateur/journal_pronostics/fiches (clé « dernier », feuille annoncée) et Tennis_Edge_Lab/live/
pronostics_resultats.json (feuille réelle) ; matchs non interrompus, score valide ; une ligne par joueur et par match.
Tranches : circuit ; circuit × surface (dur, terre, intérieur si la surface le dit) ; format (2 ou 3 sets gagnants) ;
profil du joueur selon son nombre annoncé (tiers par circuit : bas, moyen, haut) ; match serré ou non (% du favori moins
ou plus de 65) ; mois (octobre, novembre, décembre).
Mesure par (statistique, tranche) : lignes, moyenne annoncée, moyenne réelle, écart relatif en % de l'annoncé, z (écart
moyen sur son erreur type, grappes de match). ÉCART NET si au moins 300 lignes ET |écart relatif| ≥ 10 % ET |z| ≥ 3 ET même
signe avant et après le 15/11/2026.
Sortie : simulateur/audit_aces_df_tennis.json.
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
PAQUET = 1224
SORTIE = os.path.join(ICI, 'audit_aces_df_tennis.json')
MOITIE = '2026-11-15'
STATS = (('aces', 'aces'), ('doubles_fautes', 'doubles_fautes'))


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
        fa, fr = d.get('feuille') or [], reel.get('feuille') or []
        if len(fa) != 2 or len(fr) != 2 or reel.get('interrompu') or reel.get('score_invalide'):
            continue
        s = str(f.get('surface') or '').lower()
        surf = 'terre' if 'clay' in s else ('interieur' if 'indoor' in s else 'dur')
        try:
            ph = float(d.get('p_home'))
        except (TypeError, ValueError):
            continue
        jour = str(f.get('debut') or '')[:10]
        for i in range(2):
            for cle, cle_r in STATS:
                a, r = fa[i].get(cle), fr[i].get(cle_r)
                if isinstance(a, (int, float)) and isinstance(r, (int, float)):
                    out.append({'uid': uid, 'stat': cle, 'jour': jour, 'circuit': f.get('circuit'), 'surface': surf,
                                'format': str(f.get('meilleur_des') or d.get('lignes', {}).get('meilleur_des') or ''),
                                'serre': max(ph, 1 - ph) < 0.65, 'a': float(a), 'r': float(r)})
    return out


def mesurer(L):
    n = len(L)
    if not n:
        return None
    ma, mr = sum(x['a'] for x in L) / n, sum(x['r'] for x in L) / n
    G = {}
    for x in L:
        G[x['uid']] = G.get(x['uid'], 0.0) + (x['r'] - x['a'])
    d = mr - ma
    k = {}
    for x in L:
        k[x['uid']] = k.get(x['uid'], 0) + 1
    se = math.sqrt(sum((G[u] - k[u] * d) ** 2 for u in G)) / n if n > 1 else 0.0
    return {'lignes': n, 'annonce': round(ma, 3), 'reel': round(mr, 3),
            'ecart_relatif_pct': round(100 * d / ma, 1) if ma > 0 else 0.0, 'z': round(d / se, 1) if se > 0 else 0.0}


def main(argv):
    racine = argv[1] if len(argv) > 1 else RACINE
    L = lignes(racine)
    seuils = {}
    for st, _ in STATS:
        for c in {x['circuit'] for x in L}:
            v = sorted(x['a'] for x in L if x['stat'] == st and x['circuit'] == c)
            if v:
                seuils[(st, c)] = (v[len(v) // 3], v[2 * len(v) // 3])
    G = {}
    for x in L:
        s1, s2 = seuils[(x['stat'], x['circuit'])]
        prof = 'bas' if x['a'] < s1 else ('moyen' if x['a'] < s2 else 'haut')
        m = x['jour'][5:7]
        T = {'circuit': x['circuit'], 'circuit_surface': f"{x['circuit']}_{x['surface']}",
             'format': f"{x['circuit']}_bo{x['format']}" if x['format'] else None,
             'profil': f"{x['circuit']}_{prof}", 'match': f"{x['circuit']}_{'serre' if x['serre'] else 'favori_net'}",
             'mois': {'10': 'octobre', '11': 'novembre', '12': 'decembre'}.get(m)}
        for fam, v in T.items():
            if v:
                G.setdefault((x['stat'], fam, v), []).append(x)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'lignes': len(L), 'tranches': {}, 'ecarts_nets': []}
    for (st, fam, v), X in sorted(G.items()):
        m = mesurer(X)
        a, b = mesurer([x for x in X if x['jour'] < MOITIE]), mesurer([x for x in X if x['jour'] >= MOITIE])
        m['moities_pct'] = [a['ecart_relatif_pct'] if a else None, b['ecart_relatif_pct'] if b else None]
        meme = bool(a and b and a['ecart_relatif_pct'] * m['ecart_relatif_pct'] > 0 and b['ecart_relatif_pct'] * m['ecart_relatif_pct'] > 0)
        m['ecart_net'] = bool(m['lignes'] >= 300 and abs(m['ecart_relatif_pct']) >= 10 and abs(m['z']) >= 3 and meme)
        res['tranches'].setdefault(st, {}).setdefault(fam, {})[v] = m
        if m['ecart_net']:
            res['ecarts_nets'].append({'stat': st, 'tranche': fam, 'valeur': v, **m})
    json.dump(res, open(SORTIE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"1224 : {len(L)} lignes, {len(res['ecarts_nets'])} écarts nets")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
