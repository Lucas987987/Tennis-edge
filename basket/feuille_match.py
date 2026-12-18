#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/feuille_match.py — paquet 1073 (18/12/2026, Lucas : « après chaque match terminé, le résultat de l'équipe et les
stats des joueurs, avec à côté ce que l'algo avait annoncé », NBA ET Europe). LA FEUILLE DE MATCH COMPLÈTE d'un match
terminé, dans les fichiers du site (site/algo/basket.json par basket/previsions.py, site/algo/nba.json par
basket/nba/previsions_nba.py).

Jusqu'ici, un match terminé du fichier ne portait que les joueurs ENTRÉS EN JEU qui avaient une projection de l'algo
(« joueurs », avec « s » la projection et « r » les 18 valeurs réelles). La fiche de l'appli (algo/basket.html) montre
maintenant la feuille complète, équipe par équipe ; il lui manquait :
  * pour chaque joueur du fichier : « tit » (1 : dans le cinq de départ) et « pm » (le +/− de la feuille officielle) ;
  * « hors_proj » : {dom: [...], ext: [...]} les joueurs entrés en jeu SANS projection de l'algo (souvent un jeune
    entré en fin de match) — {id, nom, r (18 valeurs, même ordre), tit, pm}. Sans eux, les totaux de l'équipe ne
    redonnaient pas le score ;
  * « dnp » : {dom: [...], ext: [...]} les joueurs de la feuille qui n'ont PAS joué — {nom, raison, raison_en} (la
    raison n'existe qu'en NBA ; 1075 : traduite en français, « choix de l'entraîneur », « entorse de la cheville
    droite »…, avec sa version anglaise reconstruite pour l'appli en anglais).
Seulement des faits de la feuille officielle (EuroLeague : live.euroleague.net, champs IsStarter, Plusminus, Minutes
« DNP » ; NBA : collecte ESPN, colonnes titulaire et +/−, liste « absents »). Rien n'entre dans un calcul de l'algo.
Accès : comme tout le reste d'un match terminé, ces champs sont publics (la version libre garde les matchs commencés
en entier, basket/previsions.py version_libre, 762).
Jamais bloquant : l'appelant entoure l'appel d'un try ; une feuille absente ou illisible ne change rien.
"""
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raisons_absence as RA  # noqa: E402 — 1075 : les raisons d'absence NBA en français

NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
# Europe : clés officielles de la feuille, dans l'ordre de NOMS18 (même table que basket/etude_joueurs.py STATS)
OFFICIELLES = (None, 'Points', 'FieldGoalsMade2', 'FieldGoalsAttempted2', 'FieldGoalsMade3', 'FieldGoalsAttempted3',
               'FreeThrowsMade', 'FreeThrowsAttempted', 'OffensiveRebounds', 'DefensiveRebounds', 'TotalRebounds',
               'Assistances', 'Steals', 'Turnovers', 'BlocksFavour', 'FoulsCommited', 'FoulsReceived', 'Valuation')
# NBA : une ligne de la collecte = [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast,
# stl, blk, to, pf, pm] (basket/nba/collecte_nba.py) → les 18 valeurs (même calcul que previsions_nba.valeurs18)
COL_NBA = {'minutes': 3, 'points': 4, 't2_reussis': (5, 7), 't2_tentes': (6, 8), 't3_reussis': 7, 't3_tentes': 8,
           'lf_reussis': 9, 'lf_tentes': 10, 'rebonds_off': 11, 'rebonds_def': 12, 'rebonds': 13, 'passes': 14,
           'interceptions': 15, 'pertes': 17, 'contres': 16, 'fautes': 18, 'fautes_provoquees': None, 'evaluation': None}
PM_NBA = 19


def _nb(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    return v if v == v else 0.0


def _arr(x):
    v = round(float(x), 1)
    return int(v) if v.is_integer() else v


def minutes(txt):
    """« 33:21 » → 33.35 ; « DNP », vide ou illisible → 0."""
    try:
        m, s = str(txt).split(':')
        return int(m) + int(s) / 60
    except (ValueError, AttributeError):
        return 0.0


# ------------------------------------------------------------------------------------------------------- Europe
def feuilles_europe(brut, cles):
    """{(comp, saison, num): feuille officielle} pour les matchs demandés (cles = {(comp, saison, num)})."""
    out = {}
    if not brut or not cles:
        return out
    for comp, saison in sorted({(c, s) for c, s, _ in cles}):
        f = os.path.join(brut, f'{comp}{saison}.json.gz')
        if not os.path.exists(f):
            continue
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError, EOFError):
            continue
        F = d.get('feuilles') or {}
        for (c, s, n) in cles:
            if c == comp and s == saison and isinstance(F.get(str(n)), dict):
                out[(c, s, n)] = F[str(n)]
    return out


def lignes_europe(fe, code):
    """Les lignes d'une équipe dans une feuille officielle : [{pid, nom, mn, r, tit, pm}] (mn = 0 : n'a pas joué)."""
    L = []
    for eq in (fe or {}).get('Stats') or []:
        for p in (eq or {}).get('PlayersStats') or []:
            if not isinstance(p, dict) or p.get('Team') != code:
                continue
            pid = str(p.get('Player_ID') or '').strip()
            if not pid:
                continue
            mn = minutes(p.get('Minutes'))
            r = [_arr(mn)] + [_arr(_nb(p.get(k))) for k in OFFICIELLES[1:]]
            L.append({'pid': pid, 'nom': str(p.get('Player') or '').strip(), 'mn': mn, 'r': r,
                      'tit': 1 if p.get('IsStarter') == 1 else 0, 'pm': _arr(_nb(p.get('Plusminus'))) if 'Plusminus' in p else None})
    return L


def completer_bloc(bloc, lignes_par_cote, prefixe):
    """Ajoute à un match terminé du fichier « tit », « pm » (joueurs déjà là), « hors_proj » et « dnp ».
    lignes_par_cote = {'dom': [{pid, nom, mn, r, tit, pm, raison?}], 'ext': [...]} ; prefixe = 'E', 'U' ou 'N'."""
    J = bloc.get('joueurs') or {}
    hors, dnp = {}, {}
    for c in ('dom', 'ext'):
        L = lignes_par_cote.get(c) or []
        if not L:
            continue
        connus = {str(j.get('id')): j for j in J.get(c) or [] if isinstance(j, dict)}
        H, N = [], []
        for x in L:
            jid = f"{prefixe}:{x['pid']}"
            if x['mn'] <= 0:
                if jid not in connus:
                    e = {'nom': x['nom']}
                    if x.get('raison'):
                        e['raison'] = x['raison']
                        if x.get('raison_en'):
                            e['raison_en'] = x['raison_en']   # 1075 : la même raison pour l'appli en anglais
                    N.append(e)
                continue
            j = connus.get(jid)
            if j is not None:
                if x.get('tit'):
                    j['tit'] = 1
                if x.get('pm') is not None:
                    j['pm'] = x['pm']
                continue
            e = {'id': jid, 'nom': x['nom'], 'r': x['r']}
            if x.get('tit'):
                e['tit'] = 1
            if x.get('pm') is not None:
                e['pm'] = x['pm']
            H.append(e)
        if H:
            hors[c] = sorted(H, key=lambda e: -(e['r'][0] or 0))
        if N:
            dnp[c] = N
    if hors:
        bloc['hors_proj'] = hors
    if dnp:
        bloc['dnp'] = dnp
    return bloc


def completer_europe(matchs, brut):
    """Les matchs TERMINÉS d'EuroLeague et d'EuroCup du fichier (id « E2026_17 ») : feuille complète. Rend le nombre de
    matchs complétés."""
    cibles = {}
    for b in matchs or []:
        if not isinstance(b, dict) or b.get('statut') != 'termine':
            continue
        try:
            comp, reste = str(b['id'])[0], str(b['id'])[1:]
            saison, num = reste.split('_')
            cibles[(comp, int(saison), int(num))] = b
        except (KeyError, ValueError, IndexError):
            continue
    F = feuilles_europe(brut, set(cibles))
    n = 0
    for k, b in cibles.items():
        fe = F.get(k)
        if not fe:
            continue
        codes = {'dom': (b.get('dom') or {}).get('code'), 'ext': (b.get('ext') or {}).get('code')}
        lignes = {c: lignes_europe(fe, code) for c, code in codes.items() if code}
        if any(lignes.values()):
            completer_bloc(b, lignes, k[0])
            n += 1
    return n


# ---------------------------------------------------------------------------------------------------------- NBA
def ligne_nba(j):
    """Une ligne de la collecte NBA → {pid, nom, mn, r, tit, pm}, ou None si illisible."""
    try:
        pid, nom = str(j[0]).strip(), str(j[1]).strip()
        r = []
        for s in NOMS18:
            c = COL_NBA[s]
            r.append(None if c is None else _arr(_nb(j[c[0]]) - _nb(j[c[1]]) if isinstance(c, tuple) else _arr(_nb(j[c]))))
    except (IndexError, TypeError):
        return None
    if not pid:
        return None
    pm = _arr(_nb(j[PM_NBA])) if len(j) > PM_NBA and j[PM_NBA] is not None else None
    return {'pid': pid, 'nom': nom, 'mn': float(r[0] or 0), 'r': r, 'tit': 1 if (len(j) > 2 and j[2]) else 0, 'pm': pm}


def completer_nba(bloc, brut_m):
    """Un match TERMINÉ de la NBA (bloc du fichier, match brut de la collecte : joueurs, absents)."""
    if not isinstance(bloc, dict) or not isinstance(brut_m, dict):
        return bloc
    lignes = {}
    for c in ('dom', 'ext'):
        code = brut_m.get(c)
        L = [x for x in (ligne_nba(j) for j in ((brut_m.get('joueurs') or {}).get(code) or []) if isinstance(j, list)) if x]
        for a in ((brut_m.get('absents') or {}).get(code) or []):
            if isinstance(a, list) and len(a) >= 2 and str(a[0]).strip():
                # 1075 (18/12/2026, Lucas : « les raisons d'absence NBA sont en anglais ») : la raison ESPN (« LEFT
                # HAMSTRING STRAIN ») est traduite ici (basket/raisons_absence.py) ; le texte anglais d'origine ne part
                # pas dans le fichier public (une raison non reconnue → « blessure » ou « absent »).
                fr, en = RA.traduire(a[2]) if len(a) > 2 and a[2] else ('', '')
                L.append({'pid': str(a[0]).strip(), 'nom': str(a[1]).strip(), 'mn': 0.0, 'r': None, 'tit': 0, 'pm': None,
                          'raison': fr, 'raison_en': en})
        lignes[c] = L
    return completer_bloc(bloc, lignes, 'N')


def completer_nba_doc(matchs, brut):
    """Les matchs TERMINÉS de la NBA du fichier (id « N2026_401937107 » = saison et numéro ESPN) : feuille complète, lue
    dans la collecte (basket/nba/brut/NBA<saison>.json.gz, qui garde les absents et leur raison). Rend le nombre de
    matchs complétés."""
    par_saison = {}
    for b in matchs or []:
        if not isinstance(b, dict) or b.get('statut') != 'termine' or not str(b.get('id', '')).startswith('N'):
            continue
        try:
            saison, mid = str(b['id'])[1:].split('_', 1)
            par_saison.setdefault(int(saison), []).append((mid, b))
        except ValueError:
            continue
    n = 0
    for saison, L in par_saison.items():
        f = os.path.join(brut or '', f'NBA{saison}.json.gz')
        if not os.path.exists(f):
            continue
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                S = (json.load(h) or {}).get('matchs') or {}
        except (OSError, ValueError, EOFError):
            continue
        for mid, b in L:
            m = S.get(mid)
            if isinstance(m, dict) and m.get('joueurs'):
                completer_nba(b, m)
                n += 1
    return n
