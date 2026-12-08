#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/previsions.py — paquet 752 (07/12/2026, Lucas : « est-ce que l'on peut mettre en place le visu sur les matchs et
les joueurs »). PRIVÉ jusqu'à la décision de lancement (point du 28/02/2027) : le fichier va au coffre R2
(site/algo/basket_admin.json) et le site ne le sert qu'à l'administrateur (/basket.json). Rien dans le dépôt.

Ce qu'il contient (refonte 757, Lucas : « esthétique et simplicité pour retrouver les stats ») :
  - les matchs EuroLeague et EuroCup des 8 prochains jours et des 10 derniers jours (calendrier officiel, heure de
    début en UTC) : % de victoire et score attendu du modèle par possessions (étude 747, retenu ; pour un match joué,
    le % d'avant-match recalculé avec les seules données d'avant) ; pour chaque joueur : ses 18 statistiques
    attendues avec leur fourchette « 8 fois sur 10 » (prévision de l'algo pour les 7 retenues par l'étude 748,
    moyenne de la saison pour les 11 autres), sa présence récente et ses derniers face-à-face contre l'adversaire ;
    pour un match joué, ses vraies statistiques ;
  - les équipes de la saison (bilan, points marqués et encaissés), les classements des phases de groupes, le bilan
    de la saison (vainqueurs trouvés), et chaque joueur de la saison avec ses 40 derniers matchs (18 statistiques).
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
def questions_calibrees():
    """758 : les tables d'écarts des statistiques dont le « au moins N » est calibré (étude basket/etude_questions.py)."""
    try:
        with open(os.path.join(ICI, 'etude_questions.json'), encoding='utf-8') as f:
            Q = json.load(f)
    except (OSError, ValueError):
        return {}
    return {s: x['table'] for s, x in (Q.get('joueurs') or {}).items() if (x.get('fiabilite') or {}).get('calibree')}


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


JOURS_FINIS = 10
H2H_N, JEUX_N = 6, 40


def debut_utc(d, heure):
    """Date + heure du calendrier (heure de Paris) → ISO UTC (zoneinfo ; heure inconnue : 20:00)."""
    try:
        from zoneinfo import ZoneInfo
        h, mi = (int(x) for x in (heure or '20:00').split(':')[:2])
        t = dt.datetime(d.year, d.month, d.day, h, mi, tzinfo=ZoneInfo('Europe/Paris'))
        return t.astimezone(dt.timezone.utc).isoformat(timespec='minutes').replace('+00:00', 'Z')
    except Exception:  # noqa: BLE001
        return f'{d.isoformat()}T19:00Z'


def stats_ligne(regle_j, d, lignes_saison):
    """Les 18 statistiques d'un joueur : [valeur, bas, haut, 1 si prévision de l'algo / 0 si moyenne de la saison]."""
    st = {}
    for j, s in enumerate(EJ.NOMS):
        x = regle_j[s]
        if x.get('retenu') and s in d:
            lo, hi = fourchette(x['fourchettes'], d[s], s == 'evaluation')
            st[s] = [arrondi(d[s]), arrondi(lo), arrondi(hi), 1]
        else:
            vals = np.array([l[j] for l in lignes_saison]) if len(lignes_saison) else np.array([d['temoin'][j]])
            st[s] = [arrondi(d['temoin'][j]), arrondi(np.quantile(vals, 0.1)), arrondi(np.quantile(vals, 0.9)), 0]
    return st


def construire(M, cal, auj, regle_eq, regle_j, groupes_=None):
    saison = CO.saison_en_cours(auj)
    noms_eq, heure_de = {}, {}
    for g in cal:
        noms_eq[(g['comp'], g['dom'])] = g['nom_dom']
        noms_eq[(g['comp'], g['ext'])] = g['nom_ext']
        heure_de[(g['comp'], g['num'])] = g['heure']
    joues = {(m['comp'], m['saison'], m['num']) for m in M}
    futurs = []
    for g in sorted(cal, key=lambda g: (g['date'], g['heure'])):
        if g['joue'] or (g['comp'], g['saison'], g['num']) in joues or not -1 <= (g['date'] - auj).days <= JOURS_AVANT:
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
    R = EP.possessions_simulees(tout, regle_eq['demi_vie'], regle_eq['reduction'], regle_eq['poids_moyenne'], regle_eq['avantage'])
    recents = {i for i, m in enumerate(tout) if m.get('futur') or (m['saison'] == saison and 0 <= (auj - m['date']).days <= JOURS_FINIS)}
    par_reglage = {}
    for s, x in regle_j.items():
        par_reglage.setdefault((x['reglage']['demi_vie'], x['reglage']['poids_minutes']), []).append(s)
    prev = {}
    for (hv, m0), stats in par_reglage.items():
        for (i, cp, sa, v, t, p, pa, pid, nom) in EJ.rejouer(tout, None, hv, m0):
            if i not in recents:
                continue
            d = prev.setdefault((i, pid), {'temoin': t})
            for s in stats:
                j = EJ.NOMS.index(s)
                d[s] = float((pa if regle_j[s]['reglage']['adversaire'] else p)[j])
    # historique de chaque joueur (toutes saisons) : face-à-face ; et matchs de la saison en cours
    hist = {}
    for m in M:
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            for pid, v, nom in m['joueurs'].get(code, []):
                hist.setdefault(pid, []).append((m['date'], m['comp'], m['saison'], code, adv, 'D' if code == m['dom'] else 'E', v, nom))
    saison_de = {}
    for pid, L in hist.items():
        for x in L:
            if x[2] == saison:
                saison_de.setdefault((x[1], pid), []).append(x)
    matchs, bilan = [], {}
    for i, m in enumerate(tout):
        if i not in recents:
            continue
        r = R[i]
        fini = not m.get('futur')
        bloc = {'id': f"{m['comp']}{m['saison']}_{m['num']}", 'comp': m['comp'], 'date': m['date'].isoformat(),
                'heure': m.get('heure') or heure_de.get((m['comp'], m['num']), ''), 'tour': m['tour'],
                'statut': 'termine' if fini else 'a_venir',
                'dom': {'code': m['dom'], 'nom': noms_eq.get((m['comp'], m['dom']), m['dom'])},
                'ext': {'code': m['ext'], 'nom': noms_eq.get((m['comp'], m['ext']), m['ext'])}}
        bloc['debut'] = debut_utc(m['date'], bloc['heure'])
        if r:
            p = EP.pente(r[0], regle_eq['pente'])
            bloc.update({'p_dom': arrondi(100 * p), 'score_dom': arrondi((r[2] + r[1]) / 2, 0), 'score_ext': arrondi((r[2] - r[1]) / 2, 0)})
        if fini:
            bloc.update({'pd': m['pd'], 'pe': m['pe']})
        joueurs = {}
        for cote, code, adv in (('dom', m['dom'], m['ext']), ('ext', m['ext'], m['dom'])):
            L = []
            if fini:
                presents = [(pid, nom, v) for pid, v, nom in m['joueurs'].get(code, [])]
            else:
                presents = [(pid, nom, None) for pid, (nom, k, n) in m['rotations'].get(code, {}).items()]
            for pid, nom, v in presents:
                d = prev.get((i, pid))
                if not d:
                    continue
                avant = [x for x in saison_de.get((m['comp'], pid), []) if x[0] < m['date']]
                e = {'id': f"{m['comp']}:{pid}", 'nom': nom, 's': stats_ligne(regle_j, d, [x[6] for x in avant])}
                if fini:
                    e['r'] = [arrondi(x) for x in v]
                else:
                    k, n = m['rotations'][code][pid][1:]
                    e['presence'] = [k, n]
                    h2h = [x for x in hist.get(pid, []) if x[4] == adv and x[0] < m['date']][-H2H_N:][::-1]
                    e['h2h'] = [[x[0].isoformat(), x[5]] + [arrondi(y) for y in x[6]] for x in h2h]
                L.append(e)
            L.sort(key=lambda x: -x['s']['minutes'][0])
            joueurs[cote] = L
        bloc['joueurs'] = joueurs
        matchs.append(bloc)
    # bilan de la saison : % d'avant-match (recalculé avec les seules données d'avant chaque match)
    for m, r in zip(M, R[:len(M)]):
        if m['saison'] != saison or r is None:
            continue
        p = EP.pente(r[0], regle_eq['pente'])
        b = bilan.setdefault(m['comp'], {'n': 0, 'ok': 0})
        b['n'] += 1
        b['ok'] += (p >= 0.5) == (m['pd'] > m['pe'])
    # équipes de la saison
    equipes = {}
    for m in M:
        if m['saison'] != saison:
            continue
        for code, pf, pc in ((m['dom'], m['pd'], m['pe']), (m['ext'], m['pe'], m['pd'])):
            e = equipes.setdefault(f"{m['comp']}:{code}", {'nom': noms_eq.get((m['comp'], code), code), 'v': 0, 'd': 0, 'pour': 0, 'contre': 0, 'n': 0})
            e['n'] += 1
            e['v' if pf > pc else 'd'] += 1
            e['pour'] += pf
            e['contre'] += pc
    for e in equipes.values():
        e['pour'], e['contre'] = arrondi(e['pour'] / e['n']), arrondi(e['contre'] / e['n'])
    # classements : la dernière phase de groupes de la saison, groupe par groupe
    classements = {}
    if groupes_:
        cle_de, taille, _ = groupes_
        par_g = {}
        for m in M:
            g = cle_de.get((m['comp'] + str(m['saison']), m['num']))
            if m['saison'] != saison or not g or taille.get(g, 2) <= 2:
                continue
            for code, pf, pc in ((m['dom'], m['pd'], m['pe']), (m['ext'], m['pe'], m['pd'])):
                x = par_g.setdefault(g, {}).setdefault(code, [0, 0, 0])
                x[0 if pf > pc else 1] += 1
                x[2] += pf - pc
        for g, T in par_g.items():
            comp = g[0][0]
            lignes = sorted(([c, v, d, diff] for c, (v, d, diff) in T.items()), key=lambda x: (-x[1], -x[3]))
            classements.setdefault(comp, []).append({'phase': g[1], 'groupe': g[2], 'lignes': lignes})
    # joueurs de la saison : tous leurs matchs (40 derniers)
    joueurs = {}
    for (comp, pid), L in saison_de.items():
        joueurs[f'{comp}:{pid}'] = {'nom': L[-1][7], 'comp': comp, 'equipe': L[-1][3], 'equipe_nom': noms_eq.get((comp, L[-1][3]), L[-1][3]),
                                    'jeux': [[x[0].isoformat(), x[4], x[5]] + [arrondi(y) for y in x[6]] for x in L[-JEUX_N:][::-1]]}
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'saison': saison,
            'stats': [{'cle': s, 'libelle': LIBELLES[s], 'retenue': bool(regle_j[s].get('retenu'))} for s in EJ.NOMS],
            'matchs': matchs, 'equipes': equipes, 'classements': classements, 'bilan': bilan, 'joueurs': joueurs,
            'questions': questions_calibrees()}


def main(argv):
    brut = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    locale = argv[2] if len(argv) > 2 else ''
    auj = dt.datetime.now(dt.timezone.utc).date()
    t0 = time.time()
    M = EJ.charger_joueurs(brut)
    cal = calendrier(CO.saison_en_cours(auj))
    eq, J = regles()
    try:
        import etude_enjeu as EE
        gr = EE.groupes(brut)
    except Exception as x:  # noqa: BLE001 — sans classement plutôt que rien
        print('Classements indisponibles :', type(x).__name__, flush=True)
        gr = None
    doc = construire(M, cal, auj, eq, J, gr)
    data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    print(f"{len(doc['matchs'])} matchs (à venir et terminés), {len(doc['joueurs'])} joueurs · "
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
