#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bilan_derives.py — paquet 881 (11/12/2026). LES SETS ET LES JEUX DE CHAQUE JOUEUR FACE À CE QU'ANNONÇAIENT LES PRIX,
pour l'accès Plus (même règle que le bilan des vainqueurs, scripts/bilan_cotes.py).

La demande (Lucas, 11/12/2026, « 1-2 ») : les marchés dérivés par joueur — « quand il est donné gagnant en 2 sets à
2,50, ça arrive X % du temps ». Une INFORMATION, jamais un conseil : aucun « à jouer », aucune sélection, aucun gain
affiché. L'algo n'est pas touché (il reste indépendant des prix).

RÈGLE ÉCRITE AVANT LE CODE
  - Source : nos relevés des marchés dérivés (parts/hist_derives_*, scripts/marches_derives.py, depuis le 21/10/2026,
    une ligne par match), la référence seulement, jamais nommée. Prix retenu : le dernier avant le début (« cloture »),
    sinon celui de 30 min avant. Probabilité annoncée = prix rendu juste sur les deux issues (marge retirée).
  - Le match est retrouvé dans NOS résultats (scripts/joueurs_tous.py) chez le joueur 1, contre le même adversaire à
    2 jours près ; circuit principal et Challenger seulement (jamais d'ITF) ; matchs en 2 sets gagnants seulement ;
    abandons écartés (le score ne dit pas ce qui se serait passé).
  - Ligne entière tombée pile (jeux) : remboursée, le match est écarté de cette ligne.
  - Conventions (vérifiées sur les données le 29/10, etude_marches_derives.py) : handicap = celui du joueur 1 ; l'issue
    « 1 » gagne si (joueur 1 − joueur 2) + ligne > 0 ; « Over » = strictement plus que la ligne.
  - Par joueur, cinq lignes :
      · gagner 2-0 (handicap de sets −1,5 de son côté) : réel contre annoncé, et tranche par tranche de SON prix du 2-0
        (mêmes tranches que le bilan des vainqueurs) ;
      · perdre 0-2 (le 2-0 de l'adversaire) ;
      · match en 3 sets (plus de 2,5 sets) ;
      · total de jeux, ligne principale (celle dont le prix juste est le plus proche de 50 %) : part des matchs au-dessus
        de la ligne, ligne moyenne et jeux joués en moyenne ;
      · handicap de jeux, ligne principale, de SON côté : part des matchs où il le couvre, ligne moyenne ;
      · 882 : jeux du 1er set, ligne principale : part des 1ers sets au-dessus de la ligne, ligne et jeux moyens.
    Une case de moins de MIN_CASE (10) matchs n'est pas montrée ; moins de 30 : « peu de matchs ».
  - Tout le circuit (même accès Plus) : les mêmes cinq lignes par circuit (ATP, WTA, Challenger), le 2-0 tranche par
    tranche — la référence pour lire celles d'un joueur.
Sortie : ajoutée au bilan du joueur (clé « derives ») dans _site/bilan_cotes/<lettre>.json, et au fichier du circuit
(_site/bilan_cotes/circuit.json) — coffre privé, servi par le worker à l'accès Plus seulement.
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os
import re

import bilan_cotes as BCM

PAQUET = 881
REF = 'pinnacle'
GROUPES = ('ATP', 'WTA', 'Challenger')


def lire(racine):
    """{uid: ligne} de parts/hist_derives_* (la référence seulement ; pour un même match, la ligne la plus riche)."""
    E = {}
    try:                                    # 1014 : + les semaines parties au coffre (cache temporaire, archive_io)
        import archive_io
        fichiers = archive_io.chemins('parts/hist_derives_*', racine)
    except ImportError:                     # extrait partiel du dépôt sans le module : les fichiers locaux, comme avant
        fichiers = sorted(glob.glob(os.path.join(racine, 'parts', 'hist_derives_*')))
    for p in fichiers:
        try:
            f = gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')
            with f:
                for l_ in f:
                    try:
                        d = json.loads(l_)
                    except ValueError:
                        continue
                    if not isinstance(d, dict) or d.get('book') != REF or not isinstance(d.get('marches'), dict):
                        continue
                    u = d.get('uid')
                    # 1056 (17/12/2026, Lucas : « On doit garder toutes les informations […] ») : les lignes portent
                    # désormais TOUS les marchés ; on départage deux lignes d'un même match sur les seuls marchés lus ici,
                    # comme avant (résultats inchangés)
                    if u and _n_hist(d['marches']) >= _n_hist((E.get(u) or {}).get('marches') or {}):
                        E[u] = d
        except (OSError, EOFError):
            continue
    return E


# 1056 : les clés des marchés que ce bilan lit (celles d'avant le 17/12/2026 ; les autres sont ignorées)
_HIST = ('total_sets', 'handicap_sets', 'total_jeux', 'handicap_jeux', 'total_jeux_set1')


def _n_hist(M):
    return sum(1 for k in (M or {}) if str(k).split(' ')[0] in _HIST)


def prix(o):
    """Dernier prix avant le début, sinon celui de 30 min avant ; None."""
    for c in ('cloture', 'a_30min'):
        v = BCM._num((o or {}).get(c))
        if v and v > 1.0:
            return v
    return None


def juste(a, b):
    """Probabilité juste de l'issue au prix a (l'autre au prix b)."""
    return (1 / a) / (1 / a + 1 / b)


def paire(M, cle, i1, i2):
    """(prix i1, prix i2) d'une ligne, ou None."""
    x = M.get(cle) or {}
    a, b = prix(x.get(i1)), prix(x.get(i2))
    return (a, b) if a and b else None


def principale(M, type_, i1, i2):
    """(ligne, prix i1, prix i2) de la ligne principale d'un type : marquée principale des deux côtés, prix juste le plus
    proche de 50 % ; à défaut, toutes les lignes avec deux prix."""
    cands = []
    for k, x in M.items():
        t = k.split(' ')
        if t[0] != type_ or len(t) != 2:
            continue
        try:
            ligne = float(t[1])
        except ValueError:
            continue
        pp = paire(M, k, i1, i2)
        if pp:
            pr = bool((x.get(i1) or {}).get('principale') and (x.get(i2) or {}).get('principale'))
            cands.append((not pr, abs(juste(*pp) - 0.5), ligne, pp))
    if not cands:
        return None
    _, _, ligne, pp = min(cands)
    return ligne, pp[0], pp[1]


def score(sc):
    """« 6-4 3-6 7-6 » vu du joueur → [(ses jeux, jeux adverses)] ; None pour un abandon ou un score illisible."""
    s = str(sc or '')
    if not s or re.search(r'(?i)ab\.|ret|w/o|def', s):
        return None
    sets = [(int(a), int(b)) for a, b in re.findall(r'(\d+)-(\d+)', s)]
    gagnes = sum(1 for a, b in sets if a > b)
    perdus = len(sets) - gagnes
    if not sets or len(sets) > 3 or max(gagnes, perdus) != 2 or min(gagnes, perdus) > 1:
        return None
    return sets


def evenements(M, sets):
    """Du point de vue du joueur 1 (home), à partir des marchés M et du score vu de lui → {nom: (réel 0|1, p, prix)}."""
    sg = sum(1 for a, b in sets if a > b)
    sp = len(sets) - sg
    jh, ja = sum(a for a, _ in sets), sum(b for _, b in sets)
    ev = {}
    x = paire(M, 'handicap_sets -1.5', '1', '2')                 # joueur 1 gagne 2-0
    if x:
        ev['v20_h'] = (int(sg == 2 and sp == 0), juste(x[0], x[1]), x[0])
    x = paire(M, 'handicap_sets 1.5', '2', '1')                  # joueur 2 gagne 2-0
    if x:
        ev['v20_a'] = (int(sp == 2 and sg == 0), juste(x[0], x[1]), x[0])
    x = paire(M, 'total_sets 2.5', 'Over', 'Under')
    if x:
        ev['trois'] = (int(len(sets) == 3), juste(x[0], x[1]), x[0])
    x = principale(M, 'total_jeux', 'Over', 'Under')
    if x and jh + ja != x[0]:                                    # ligne entière tombée pile : remboursé, écarté
        ev['jeux'] = (int(jh + ja > x[0]), juste(x[1], x[2]), x[1], x[0], jh + ja)
    x = principale(M, 'total_jeux_set1', 'Over', 'Under')         # 882 : jeux du 1er set
    j1 = sets[0][0] + sets[0][1]
    if x and j1 != x[0]:
        ev['set1'] = (int(j1 > x[0]), juste(x[1], x[2]), x[1], x[0], j1)
    x = principale(M, 'handicap_jeux', '1', '2')
    if x and jh - ja + x[0] != 0:
        ev['hand_h'] = (int(jh - ja + x[0] > 0), juste(x[1], x[2]), x[1], x[0])
        ev['hand_a'] = (int(ja - jh - x[0] > 0), juste(x[2], x[1]), x[2], -x[0])
    return ev


def lignes(E, R):
    """Les matchs relevés retrouvés dans nos résultats → [(jour, clé joueur 1, clé joueur 2, groupe, événements)]."""
    out, vus = [], set()
    for d in E.values():
        try:
            jour = dt.date.fromisoformat(str(d.get('commence_time'))[:10])
        except ValueError:
            continue
        kh, ka = BCM._cle_resultats(d.get('home'), R), BCM._cle_resultats(d.get('away'), R)
        if not kh or not ka or kh == ka:
            continue
        m = next((x for x in R.hist[kh] if x[6] == ka and abs((dt.date.fromisoformat(x[0]) - jour).days) <= 2), None)
        if not m or m[1] not in ('A', 'C') or (m[0], frozenset((kh, ka))) in vus:
            continue
        sets = score(m[8])
        if not sets:
            continue
        vus.add((m[0], frozenset((kh, ka))))
        ev = evenements(d['marches'], sets)
        if ev:
            g = 'Challenger' if m[1] == 'C' else ('WTA' if kh in getattr(R, 'femmes', ()) else 'ATP')
            out.append((dt.date.fromisoformat(m[0]), kh, ka, g, ev))
    return out


def _cote(ev, cote):
    """Les événements vus d'un joueur (cote = 'h' joueur 1, 'a' joueur 2)."""
    o = 'a' if cote == 'h' else 'h'
    r = {}
    if f'v20_{cote}' in ev:
        r['v20'] = ev[f'v20_{cote}']
    if f'v20_{o}' in ev:
        r['p02'] = ev[f'v20_{o}']
    if 'trois' in ev:
        r['trois'] = ev['trois']
    if 'jeux' in ev:
        r['jeux'] = ev['jeux']
    if 'set1' in ev:
        r['set1'] = ev['set1']
    if f'hand_{cote}' in ev:
        r['hand'] = ev[f'hand_{cote}']
    return r


def _bloc(L):
    """L : [(événement)] d'un même type → {'c': case, 'tranches': [...] (2-0, 0-2 et 3 sets : les lignes de jeux sont
    toutes vers 50 %), et pour les jeux / le handicap : ligne moyenne}."""
    c = BCM._case([(x[0], x[1]) for x in L])
    if not c:
        return None
    b = {'c': c}
    T = []
    if len(L[0]) > 3:
        L_t = []
    else:
        L_t = L
    for i, nom in enumerate(BCM.NOMS_TRANCHES):
        t = BCM._case([(x[0], x[1]) for x in L_t if BCM.tranche(x[2]) == i])
        if t:
            T.append([nom] + t)
    if T:
        b['tranches'] = T
    if len(L[0]) > 3:
        b['ligne'] = round(sum(x[3] for x in L) / len(L), 1)
    if len(L[0]) > 4:
        b['joues'] = round(sum(x[4] for x in L) / len(L), 1)
    return b


TYPES = ('v20', 'p02', 'trois', 'jeux', 'hand', 'set1')


def par_joueur(LG):
    """→ {clé: {'n', 'depuis', 'jusqu', 'v20', 'p02', 'trois', 'jeux', 'hand'}} (un type absent sous MIN_CASE)."""
    par = collections.defaultdict(list)
    for jour, kh, ka, _, ev in LG:
        par[kh].append((jour, _cote(ev, 'h')))
        par[ka].append((jour, _cote(ev, 'a')))
    out = {}
    for k, M in par.items():
        b = {}
        for t in TYPES:
            x = _bloc([r[t] for _, r in M if t in r])
            if x:
                b[t] = x
        if b:
            M.sort(key=lambda x: x[0])
            b.update({'n': len(M), 'depuis': M[0][0].isoformat(), 'jusqu': M[-1][0].isoformat()})
            out[k] = b
    return out


def circuit(LG):
    """Tout le circuit : {groupe: {type: bloc}} (les deux joueurs de chaque match pour le 2-0, le match une fois pour
    les 3 sets et le total de jeux, le favori du handicap de jeux une fois)."""
    G = collections.defaultdict(lambda: collections.defaultdict(list))
    for _, _, _, g, ev in LG:
        for c in ('h', 'a'):
            if f'v20_{c}' in ev:
                G[g]['v20'].append(ev[f'v20_{c}'])
        for t in ('trois', 'jeux', 'set1'):
            if t in ev:
                G[g][t].append(ev[t])
        if 'hand_h' in ev:                                   # le côté qui rend des jeux (ligne négative)
            G[g]['hand'].append(ev['hand_h'] if ev['hand_h'][3] < 0 else ev['hand_a'])
    out = {}
    for g in GROUPES:
        b = {t: x for t in ('v20', 'trois', 'jeux', 'hand', 'set1') for x in [_bloc(G[g][t])] if x and G[g][t]}
        if b:
            out[g] = b
    return out


def depuis_racine(racine, R):
    """(par joueur, circuit) à partir des relevés et de nos résultats R."""
    LG = lignes(lire(racine), R)
    depuis_racine.n = len(LG)
    return par_joueur(LG), circuit(LG)


def fusionner(BC, D):
    """Ajoute le bilan des sets et des jeux (clé « derives ») au bilan de chaque joueur ; un joueur sans bilan des
    vainqueurs en reçoit un minimal (depuis, n, tranches vides)."""
    for k, d in D.items():
        b = BC.get(k)
        if b is None:
            b = BC[k] = {'depuis': int(d['depuis'][:4]), 'jusqu': d['jusqu'], 'n': 0, 'n_challenger': 0, 'tranches': [],
                         'favori': None, 'outsider': None}
        b['derives'] = d
    return BC
