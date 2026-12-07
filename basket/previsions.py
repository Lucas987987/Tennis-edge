#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/previsions.py — paquet 752 (07/12/2026, Lucas : « est-ce que l'on peut mettre en place le visu sur les matchs et
les joueurs »). PRIVÉ jusqu'à la décision de lancement (point du 28/02/2027) : le fichier va au coffre R2
(site/algo/basket_admin.json) et le site ne le sert qu'à l'administrateur (/basket.json). Rien dans le dépôt.

Ce qu'il contient :
  - les matchs EuroLeague et EuroCup des 8 prochains jours (calendrier officiel) : % de victoire et score attendu du
    modèle par possessions (étude 747, retenu), et pour chaque joueur de la rotation : sa présence récente et ses
    18 statistiques attendues « s'il joue » ;
      · les 7 statistiques retenues par l'étude 748 (minutes, rebonds défensifs et totaux, pertes, fautes commises et
        provoquées, évaluation) : la prévision de l'algo et sa fourchette « 8 fois sur 10 » (couverture vérifiée) ;
      · les 11 autres : la moyenne de la saison (le témoin, qui fait aussi bien), avec la fourchette de ses matchs
        de la saison (10e–90e centile, descriptive) ;
  - les résultats des 7 derniers jours ;
  - chaque joueur de la saison en cours : moyennes des 18 statistiques par match et ses 5 derniers matchs.
Aucune cote. Les compositions ne sont pas connues avant le match (sonde du paquet 750) : « s'il joue ».

Usage : python basket/previsions.py [dossier brut] [sortie locale]   (R2 si les clés R2 sont là)
"""
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
import collecte as CO  # noqa: E402
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402

CLE_R2 = 'site/algo/basket_admin.json'
JOURS_AVANT, JOURS_APRES = 8, 7
URL_CAL = 'https://api-live.euroleague.net/v1/schedules?seasonCode={s}'
LIBELLES = {'minutes': 'Minutes', 'points': 'Points', 't2_reussis': 'Tirs à 2 réussis', 't2_tentes': 'Tirs à 2 tentés',
            't3_reussis': 'Tirs à 3 réussis', 't3_tentes': 'Tirs à 3 tentés', 'lf_reussis': 'Lancers réussis',
            'lf_tentes': 'Lancers tentés', 'rebonds_off': 'Rebonds offensifs', 'rebonds_def': 'Rebonds défensifs',
            'rebonds': 'Rebonds', 'passes': 'Passes', 'interceptions': 'Interceptions', 'pertes': 'Pertes de balle',
            'contres': 'Contres', 'fautes': 'Fautes commises', 'fautes_provoquees': 'Fautes provoquées', 'evaluation': 'Évaluation'}


# ------------------------------------------------------------------------------------------------- calendrier
def lire_calendrier(xml_txt, comp, saison):
    """Le calendrier officiel (XML, un <item> par match) → [{comp, saison, num, date, heure, dom, ext, noms, tour, joue}]."""
    try:
        racine = ET.fromstring(xml_txt)
    except ET.ParseError:
        return []
    out = []
    for it in racine.iter('item'):
        c = {x.tag.lower(): (x.text or '').strip() for x in it}
        num = CO.numero({'gamecode': c.get('gamecode') or c.get('game')})
        d = EP.date_de(c.get('date'))
        if not num or not d:
            continue
        out.append({'comp': comp, 'saison': saison, 'num': num, 'date': d, 'heure': c.get('startime') or c.get('time') or '',
                    'dom': c.get('homecode'), 'ext': c.get('awaycode'), 'nom_dom': c.get('hometeam'), 'nom_ext': c.get('awayteam'),
                    'tour': c.get('round') or 'RS', 'joue': c.get('played', '').lower() == 'true'})
    return out


def calendrier(saison):
    out = []
    for comp in CO.COMPETITIONS:
        code, txt = CO.http(URL_CAL.format(s=f'{comp}{saison}'))
        L = lire_calendrier(txt, comp, saison) if code == 200 else []
        print(f'Calendrier {comp}{saison} : {code}, {len(L)} matchs', flush=True)
        out += L
    return out


# ------------------------------------------------------------------------------------------------- prévisions
def regles():
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        J = json.load(f)['stats']
    return eq, J


def rotation(M, comp, saison, code, n=5):
    """Les joueurs de l'équipe sur ses n derniers matchs joués de la saison : {id: (nom, matchs joués sur n)}."""
    vus = [m for m in M if m['comp'] == comp and m['saison'] == saison and not m.get('futur') and code in m['joueurs']][-n:]
    out = {}
    for m in vus:
        for pid, v, nom in m['joueurs'][code]:
            o = out.setdefault(pid, [nom, 0])
            o[1] += 1
    return {pid: (nom, k, len(vus)) for pid, (nom, k) in out.items()}


def fourchette(Q, c, negatif=False):
    lo, hi = Q[-1][2], Q[-1][3]
    for b0, b1, a, b in Q:
        if c <= b1:
            lo, hi = a, b
            break
    if negatif:                                  # l'évaluation peut être négative
        return c + lo, c + hi
    return max(0.0, c + lo), max(0.0, c + hi)


def saison_joueur(M, comp, saison):
    """{id: {'nom', 'equipe', 'lignes': [(date, adversaire, v)]}} pour la saison en cours."""
    out = {}
    for m in M:
        if m['comp'] != comp or m['saison'] != saison or m.get('futur'):
            continue
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            for pid, v, nom in m['joueurs'].get(code, []):
                o = out.setdefault(pid, {'nom': nom, 'equipe': code, 'lignes': []})
                o['equipe'] = code
                o['lignes'].append((m['date'], adv, v))
    return out


def arrondi(x, n=1):
    return round(float(x), n)


def construire(M, cal, auj, regle_eq, regle_j):
    saison = CO.saison_en_cours(auj)
    noms_eq = {}
    for g in cal:
        noms_eq[(g['comp'], g['dom'])] = g['nom_dom']
        noms_eq[(g['comp'], g['ext'])] = g['nom_ext']
    joues = {(m['comp'], m['saison'], m['num']) for m in M}
    futurs = []
    for g in sorted(cal, key=lambda g: (g['date'], g['heure'])):
        if g['joue'] or (g['comp'], g['saison'], g['num']) in joues or not 0 <= (g['date'] - auj).days <= JOURS_AVANT:
            continue
        m = {'comp': g['comp'], 'saison': g['saison'], 'date': g['date'], 'num': g['num'], 'tour': g['tour'], 'dom': g['dom'],
             'ext': g['ext'], 'pd': 0, 'pe': 0, 'stats': None, 'futur': True, 'heure': g['heure'], 'joueurs': {}}
        rots = {}
        for code in (g['dom'], g['ext']):
            R = rotation(M, g['comp'], g['saison'], code)
            rots[code] = R
            m['joueurs'][code] = [(pid, np.zeros(EJ.NS), nom) for pid, (nom, k, n) in R.items()]
        m['rotations'] = rots
        futurs.append(m)
    tout = M + futurs
    # équipes
    R = EP.possessions_simulees(tout, regle_eq['demi_vie'], regle_eq['reduction'], regle_eq['poids_moyenne'], regle_eq['avantage'])
    eq_prev = {id(m): r for m, r in zip(tout, R)}
    # joueurs : une passe par réglage (demi-vie, poids) des statistiques
    par_reglage = {}
    for s, x in regle_j.items():
        par_reglage.setdefault((x['reglage']['demi_vie'], x['reglage']['poids_minutes']), []).append(s)
    prev = {}                                    # (id match, id joueur) -> {stat: valeur}
    for (hv, m0), stats in par_reglage.items():
        L = EJ.rejouer(tout, None, hv, m0)
        for (i, cp, sa, v, t, p, pa, pid, nom) in L:
            if not tout[i].get('futur'):
                continue
            d = prev.setdefault((i, pid), {'temoin': t})
            for s in stats:
                j = EJ.NOMS.index(s)
                d[s] = float((pa if regle_j[s]['reglage']['adversaire'] else p)[j])
    SJ = {c: saison_joueur(M, c, saison) for c in CO.COMPETITIONS}
    matchs = []
    for i, m in enumerate(tout):
        if not m.get('futur'):
            continue
        r = eq_prev.get(id(m))
        bloc = {'comp': m['comp'], 'date': m['date'].isoformat(), 'heure': m['heure'], 'tour': m['tour'],
                'dom': {'code': m['dom'], 'nom': noms_eq.get((m['comp'], m['dom']), m['dom'])},
                'ext': {'code': m['ext'], 'nom': noms_eq.get((m['comp'], m['ext']), m['ext'])}}
        if r:
            p = EP.pente(r[0], regle_eq['pente'])
            bloc.update({'p_dom': arrondi(100 * p), 'score_dom': arrondi((r[2] + r[1]) / 2, 0), 'score_ext': arrondi((r[2] - r[1]) / 2, 0)})
        joueurs = {}
        for cote, code in (('dom', m['dom']), ('ext', m['ext'])):
            L = []
            for pid, (nom, k, n) in m['rotations'].get(code, {}).items():
                d = prev.get((i, pid))
                if not d:
                    continue
                lignes = [x[2] for x in SJ[m['comp']].get(pid, {}).get('lignes', [])]
                st = {}
                for j, s in enumerate(EJ.NOMS):
                    x = regle_j[s]
                    if x.get('retenu') and s in d:
                        lo, hi = fourchette(x['fourchettes'], d[s], s == 'evaluation')
                        st[s] = [arrondi(d[s]), arrondi(lo), arrondi(hi), 1]
                    else:
                        vals = np.array([l[j] for l in lignes]) if lignes else np.array([d['temoin'][j]])
                        st[s] = [arrondi(d['temoin'][j]), arrondi(np.quantile(vals, 0.1)), arrondi(np.quantile(vals, 0.9)), 0]
                L.append({'id': pid, 'nom': nom, 'presence': [k, n], 'stats': st})
            L.sort(key=lambda x: -x['stats']['minutes'][0])
            joueurs[cote] = L
        bloc['joueurs'] = joueurs
        matchs.append(bloc)
    # résultats des 7 derniers jours
    resultats = []
    for m in M:
        if 0 <= (auj - m['date']).days <= JOURS_APRES and m['saison'] == saison:
            resultats.append({'comp': m['comp'], 'date': m['date'].isoformat(), 'dom': {'code': m['dom'], 'nom': noms_eq.get((m['comp'], m['dom']), m['dom'])},
                              'ext': {'code': m['ext'], 'nom': noms_eq.get((m['comp'], m['ext']), m['ext'])}, 'pd': m['pd'], 'pe': m['pe']})
    # joueurs de la saison
    joueurs = {}
    for c, S in SJ.items():
        for pid, o in S.items():
            V = np.array([l[2] for l in o['lignes']])
            joueurs[f'{c}:{pid}'] = {'nom': o['nom'], 'comp': c, 'equipe': o['equipe'],
                                     'equipe_nom': noms_eq.get((c, o['equipe']), o['equipe']), 'matchs': len(V),
                                     'moyennes': [arrondi(x) for x in V.mean(axis=0)],
                                     'derniers': [[l[0].isoformat(), l[1]] + [arrondi(x) for x in l[2]] for l in o['lignes'][-5:][::-1]]}
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'saison': saison,
            'stats': [{'cle': s, 'libelle': LIBELLES[s], 'retenue': bool(regle_j[s].get('retenu'))} for s in EJ.NOMS],
            'matchs': matchs, 'resultats': sorted(resultats, key=lambda x: x['date'], reverse=True), 'joueurs': joueurs}


def main(argv):
    brut = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    locale = argv[2] if len(argv) > 2 else ''
    auj = dt.datetime.now(dt.timezone.utc).date()
    t0 = time.time()
    M = EJ.charger_joueurs(brut)
    cal = calendrier(CO.saison_en_cours(auj))
    eq, J = regles()
    doc = construire(M, cal, auj, eq, J)
    data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    print(f"{len(doc['matchs'])} matchs à venir, {len(doc['resultats'])} résultats, {len(doc['joueurs'])} joueurs · "
          f"{len(data) // 1024} Ko · {time.time() - t0:.0f} s", flush=True)
    if locale:
        with open(locale, 'wb') as f:
            f.write(data)
    if os.environ.get('R2_ACCESS_KEY_ID'):
        import r2_io
        r2_io.client(quiet=True).put(CLE_R2, data, content_type='application/json; charset=utf-8')
        print('Envoyé au coffre (réservé à l’administrateur).', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
