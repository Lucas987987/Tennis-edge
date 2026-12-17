#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
marches_derives.py — total de sets, handicap de sets, total et handicap de jeux (21/10/2026).

La requête /fixtures/odds/historical que fetch_book_curves.py paie déjà pour
chaque (match, book) renvoie TOUS les marchés du book (sonde du 21/10 : 34 sur
Rune–Collignon). On n'en gardait que trois. Ce module garde aussi ceux qui
testent le moteur du simulateur (forme du jour) : 0 requête de plus.

Les points de cote ne portent pas la LIGNE (22,5 jeux, −1,5 set…), seulement
marketId ; la ligne vient de la table /markets de l'API, demandée UNE fois puis
gardée dans marches_oddspapi.json.

Format COMPACT (stockage) : pas de courbe complète, mais pour chaque ligne et
chaque issue : ouverture, cote 30 min avant le début, dernière cote d'avant-
match, nombre de points, et si la ligne était la « principale » à la fin.
Une ligne par (match, book) dans parts/hist_derives_<semaine>.jsonl.

1056 (17/12/2026, Lucas : « On doit garder toutes les informations que l'on relève sur les côtes..ça peut toujours
servir ») — resumer() garde désormais TOUS les marchés de la réponse, plus seulement TYPES :
  - TYPES : clés INCHANGÉES ('total_jeux 22.5', 'handicap_sets -1.5'…), lues telles quelles par bilan_derives.py et
    simulateur/etude_marches_derives.py ;
  - les autres : slug stable du marketName ('total_aces', 'participant_1_total_games', 'total_tie_breaks',
    'tie_break_first_set'…), suivi de ' <ligne>' si la ligne est numérique non nulle ou si le marché a plusieurs lignes
    dans la table ; la période est ajoutée ('_p1'…) seulement si un même nom existe sur plusieurs périodes ;
  - un marketId absent de la table est gardé sous 'marche_<id>', l'issue sous son outcomeId : rien ne se perd ;
  - une issue inconnue de la table est gardée sous son outcomeId ;
  - deux marketId différents qui tomberaient sur la même clé ET la même issue : le second prend 'clé~<id>'.
Même format compact par issue. cle_marche() sert aussi au relevé du jour de la sélection (scripts/cotes_selection.py).
"""
import datetime
import json
import os

TABLE = os.environ.get('MARCHES_TABLE', 'marches_oddspapi.json')
TYPES = {
    'Total Sets Over Under': 'total_sets',          # plus de 2,5 sets = match en 3 sets
    'Set Handicap': 'handicap_sets',                # −1,5 = gagner 2-0
    'Total Games Over Under': 'total_jeux',
    'Game Handicap': 'handicap_jeux',
    'Total Games First Set': 'total_jeux_set1',
}
AVANT_MIN = 30
# 1056 (17/12/2026, Lucas : « On doit garder toutes les informations […] ») : noms explicites des marchés hors TYPES
# (les autres prennent le slug de leur marketName ; celui-ci est le même, écrit pour qu'il ne bouge jamais)
EXPLICITES = {
    'Total Aces': 'total_aces',
    'Winner': 'winner',
}


def charger_table(chemin=TABLE, demander=None):
    """{marketId (str): {'marketName', 'handicap', 'outcomes': {outcomeId (str): nom}}}.
    Si le fichier manque et que `demander` est fourni (1 requête /markets), on l'écrit."""
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    if demander is None:
        return {}
    brut = demander() or []
    items = brut if isinstance(brut, list) else (brut or {}).get('markets', []) or []
    t = {}
    for x in items:
        if not isinstance(x, dict) or x.get('marketId') is None:
            continue
        t[str(x['marketId'])] = {
            'marketName': x.get('marketName'), 'handicap': x.get('handicap'), 'period': x.get('period'),
            'outcomes': {str(o.get('outcomeId')): o.get('outcomeName') for o in (x.get('outcomes') or [])
                         if isinstance(o, dict)}}
    if t:
        with open(chemin, 'w', encoding='utf-8') as f:
            json.dump(t, f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return t


def _dt(ms):
    return datetime.datetime.utcfromtimestamp(int(ms) / 1000.0)


def slug_marche(nom):
    """1056 : slug stable d'un marketName (« Participant 1 Total Games » → 'participant_1_total_games')."""
    import re
    import unicodedata
    s = unicodedata.normalize('NFD', str(nom or '').lower().strip())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '_', s).strip('_') or 'marche'


_INFOS = {'table': None, 'infos': None}


def _infos(table):
    """1056 : {nom: (nombre de lignes, nombre de périodes)} de la table (calculé une fois par table)."""
    if _INFOS['table'] is table and _INFOS['infos'] is not None:
        return _INFOS['infos']
    lignes, periodes = {}, {}
    for m in (table or {}).values():
        if not isinstance(m, dict):
            continue
        n = m.get('marketName')
        lignes.setdefault(n, set()).add(m.get('handicap'))
        periodes.setdefault(n, set()).add(m.get('period'))
    infos = {n: (len(lignes[n]), len(periodes[n])) for n in lignes}
    _INFOS.update(table=table, infos=infos)
    return infos


def _num(h):
    return isinstance(h, (int, float)) and not isinstance(h, bool)


def cle_marche(table, market_id, outcome_id):
    """1056 : (clé du marché, issue) d'un point de cote, pour TOUS les marchés.
    TYPES : clé historique inchangée ; autres : slug + ligne ; inconnu de la table : ('marche_<id>', outcomeId)."""
    m = (table or {}).get(str(market_id))
    if not isinstance(m, dict) or not m.get('marketName'):
        return f"marche_{market_id}", str(outcome_id)
    nom, h = m['marketName'], m.get('handicap')
    issue = (m.get('outcomes') or {}).get(str(outcome_id)) or str(outcome_id)
    if nom in TYPES:                                    # clés historiques : surtout ne pas changer (lecteurs existants)
        return (f"{TYPES[nom]} {h:g}" if _num(h) else TYPES[nom]), issue
    nl, np_ = _infos(table).get(nom, (1, 1))
    base = EXPLICITES.get(nom) or slug_marche(nom)
    if np_ > 1 and m.get('period') not in (None, '', 'result'):
        base += '_' + slug_marche(m['period'])
    if _num(h) and (h != 0 or nl > 1):
        base += f" {h:g}"
    return base, issue


def resumer(data, book, table, debut):
    """Marchés d'une réponse historique : {'total_jeux 22.5': {'Over': {...}, 'Under': {...}}, 'total_aces 6.5': …}.
    `debut` : datetime naïf UTC du début annoncé. 1056 : TOUS les marchés (voir l'en-tête), plus seulement TYPES."""
    series = ((data or {}).get('odds') or {}).get(book) or {}
    T = debut - datetime.timedelta(minutes=AVANT_MIN) if debut else None
    out = {}
    source = {}                                          # 1056 : (clé, issue) → marketId, pour ne jamais écraser
    for serie in series.values():
        if not isinstance(serie, dict) or not serie:
            continue
        pts = []
        meta = None
        for ts, q in serie.items():
            q = q or {}
            try:
                if q.get('price') is None:
                    continue
                pts.append((_dt(ts), float(q['price']), bool(q.get('mainLine'))))
                meta = meta or q
            except (TypeError, ValueError):
                continue
        if not pts or not meta or meta.get('marketId') is None:
            continue
        cle, issue = cle_marche(table, meta.get('marketId'), meta.get('outcomeId'))
        mid = str(meta.get('marketId'))
        if source.get((cle, issue), mid) != mid:        # 1056 : même clé, même issue, autre marché : gardé à part
            cle = f"{cle}~{mid}"
        source[(cle, issue)] = mid
        pts.sort()
        avant = [p for p in pts if debut is None or p[0] <= debut]
        a30 = [p for p in pts if T is not None and p[0] <= T]
        # 29/10/2026 : aussi 6 h et 2 h avant le début — pour juger la CLV à partir du moment de NOTRE pronostic (il est
        # fait quelques heures avant le match ; la juger depuis l'ouverture mesure surtout l'information arrivée entre-temps)
        a6h = [p for p in pts if debut is not None and p[0] <= debut - datetime.timedelta(hours=6)]
        a2h = [p for p in pts if debut is not None and p[0] <= debut - datetime.timedelta(hours=2)]
        out.setdefault(cle, {})[issue] = {
            'ouverture': pts[0][1],
            'ouverture_t': pts[0][0].strftime('%Y-%m-%dT%H:%M:%SZ'),     # 29/10/2026 : l'heure, pour la CLV au 1er pronostic
            'a_6h': a6h[-1][1] if a6h else None,
            'a_2h': a2h[-1][1] if a2h else None,
            'a_30min': a30[-1][1] if a30 else None,
            'cloture': avant[-1][1] if avant else None,
            'points': len(pts),
            'principale': avant[-1][2] if avant else pts[-1][2],
        }
    return out


def a_derives(marches):
    """1056 : True si au moins un marché des TYPES historiques est présent (ce que comptaient les bilans avant)."""
    t = set(TYPES.values())
    return any(str(k).split(' ')[0] in t for k in (marches or {}))


def n_derives(marches):
    """1056 : nombre de clés des TYPES historiques (l'ancien len(marches), pour départager deux lignes d'un même match)."""
    t = set(TYPES.values())
    return sum(1 for k in (marches or {}) if str(k).split(' ')[0] in t)


def ligne(uid, fid, book, m, debut, marches):
    return {'uid': uid, 'fixture_id': fid, 'book': book, 'commence_time': m.get('commence_time'),
            'home': m.get('home'), 'away': m.get('away'), 'tournament': m.get('tournament'),
            'marches': marches}
