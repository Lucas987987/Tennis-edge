#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bilan_cotes.py — paquet 875 (11/12/2026). LE BILAN DE CHAQUE JOUEUR FACE À SES COTES, pour l'accès Plus.

La demande (Lucas, 11/12/2026, après un post X : « A big part of my tennis strategy is looking at how players perform
to their historical odds. Is there anywhere else this information is available? ») : « donner l'information : quand
tel joueur a une cote de tant, il gagne tant de fois ». Une INFORMATION, jamais un conseil : aucun « à jouer », aucune
sélection, aucun gain ou rendement affiché. L'algo n'est pas touché (il reste indépendant des cotes).

RÈGLE ÉCRITE AVANT LE CODE
  - Source : historique/tennis_data.csv.gz (tennis-data.co.uk : ATP et WTA, circuit principal, depuis 2010 ; cote de
    CLÔTURE Pinnacle des deux joueurs), tenu à jour chaque semaine (scripts/maj_tennis_data.py). Pas de Challenger
    ni d'ITF (la source ne les couvre pas). Seuls les matchs terminés avec les deux cotes.
  - Pour chaque joueur et chaque match : sa cote de clôture, et le % qu'elle annonçait, marge retirée
    (p = (1/c) / (1/c + 1/c_adversaire)).
  - Tranches de SA cote : 1,01–1,25 · 1,25–1,50 · 1,50–1,80 · 1,80–2,20 · 2,20–3,00 · 3,00–5,00 · 5,00 et plus. Par
    tranche : matchs, victoires, % de victoires réel, % annoncé moyen. Aussi : en favori (cote < cote adverse) et en
    outsider, toutes surfaces puis surface par surface (dur, terre, gazon), et sur les 24 derniers mois.
  - Une case de moins de MIN_CASE (10) matchs n'est pas montrée ; moins de 30 : marquée « peu de matchs » (rien n'est
    conclu sous 30).
  - Noms : « Bublik A. » (source) relié à la page du joueur seulement si UNE seule page répond à ce nom de famille +
    initiale sur ce circuit (sinon rien : jamais de rapprochement douteux).
Les fichiers partent dans _site/bilan_cotes/ (→ coffre privé prive/site/bilan_cotes/, jamais GitHub Pages), un par
première lettre de la clé du joueur ; le worker ne les sert qu'à l'accès Plus (/bilan_cotes/<lettre>.json).
"""
import collections
import csv
import datetime as dt
import gzip
import io
import json
import os
import re
import unicodedata

PAQUET = 875
TRANCHES = (1.25, 1.50, 1.80, 2.20, 3.00, 5.00)
NOMS_TRANCHES = ('1,01–1,25', '1,25–1,50', '1,50–1,80', '1,80–2,20', '2,20–3,00', '3,00–5,00', '5,00+')
MIN_CASE = 10
FIABLE = 30
RECENT_MOIS = 24
SURFACES = ('Hard', 'Clay', 'Grass')


def _norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)


def cle_source(nom):
    """« De Minaur A. » → ('deminaur', 'a') ; « Struff J.L. » → ('struff', 'j') ; None si illisible."""
    p = str(nom or '').strip().split()
    if len(p) < 2 or not re.match(r"^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ.\-']*\.?$", p[-1]):
        return None
    fam, ini = _norm(' '.join(p[:-1])), _norm(p[-1])[:1]
    return (fam, ini) if fam and ini else None


def cles_site(nom):
    """« Alex de Minaur » → {('minaur', 'a'), ('deminaur', 'a')} : chaque fin du nom peut être le nom de famille."""
    p = [x for x in re.split(r'\s+', str(nom or '').strip()) if x]
    if len(p) < 2:
        return set()
    ini = _norm(p[0])[:1]
    return {(_norm(' '.join(p[-k:])), ini) for k in range(1, len(p))} if ini else set()


def tranche(c):
    for i, b in enumerate(TRANCHES):
        if c < b:
            return i
    return len(TRANCHES)


def lire_source(chemin):
    """[(date, circuit, vainqueur, perdant, cote vainqueur, cote perdant, surface)] depuis le CSV de l'historique."""
    out = []
    try:
        f = gzip.open(chemin, 'rt', encoding='utf-8-sig', newline='')
    except OSError:
        return out
    with f:
        for r in csv.DictReader(f):
            try:
                d = dt.date.fromisoformat(str(r.get('date'))[:10])
                cw, cl = float(r['psw']), float(r['psl'])
            except (ValueError, TypeError, KeyError):
                continue
            if not (1.0 < cw < 100 and 1.0 < cl < 100) or r.get('circuit') not in ('ATP', 'WTA'):
                continue
            out.append((d, r['circuit'], r.get('vainqueur'), r.get('perdant'), cw, cl, (r.get('surface') or '').strip()))
    return out


def associer(noms, femmes):
    """{(circuit, famille, initiale): clé du joueur du site} — seulement les noms qui ne désignent QU'UN joueur."""
    vus = collections.defaultdict(set)
    for k, nom in noms.items():
        circ = 'WTA' if k in femmes else 'ATP'
        for c in cles_site(nom):
            vus[(circ,) + c].add(k)
    return {c: next(iter(ks)) for c, ks in vus.items() if len(ks) == 1}


def _case(L):
    """[matchs, victoires, % réel, % annoncé] (ou None sous MIN_CASE)."""
    n = len(L)
    if n < MIN_CASE:
        return None
    v = sum(x[0] for x in L)
    return [n, v, round(100 * v / n, 1), round(100 * sum(x[1] for x in L) / n, 1)]


def calculer(lignes, noms, femmes, aujourdhui=None):
    """{clé du joueur: bilan} ; bilan = {depuis, jusqu, n, tranches: [[nom, n, v, % réel, % annoncé]], favori, outsider,
    surfaces: {Hard: {favori, outsider}}, recent: {favori, outsider}}."""
    aujourdhui = aujourdhui or dt.date.today()
    lien = associer(noms, femmes)
    limite = aujourdhui - dt.timedelta(days=int(RECENT_MOIS * 30.44))
    par = collections.defaultdict(list)
    for d, circ, w, l, cw, cl, surf in lignes:
        pw = (1 / cw) / (1 / cw + 1 / cl)
        for nom, c, p, gagne in ((w, cw, pw, 1), (l, cl, 1 - pw, 0)):
            cs = cle_source(nom)
            k = lien.get((circ,) + cs) if cs else None
            if k:
                par[k].append((d, c, p, gagne, surf, c < (cl if gagne else cw)))
    out = {}
    for k, M in par.items():
        M.sort(key=lambda x: x[0])
        T = [_case([(x[3], x[2]) for x in M if tranche(x[1]) == i]) for i in range(len(NOMS_TRANCHES))]
        b = {'depuis': M[0][0].year, 'jusqu': M[-1][0].isoformat(), 'n': len(M),
             'tranches': [[NOMS_TRANCHES[i]] + t for i, t in enumerate(T) if t],
             'favori': _case([(x[3], x[2]) for x in M if x[5]]), 'outsider': _case([(x[3], x[2]) for x in M if not x[5]])}
        S = {}
        for s in SURFACES:
            f, o = _case([(x[3], x[2]) for x in M if x[4] == s and x[5]]), _case([(x[3], x[2]) for x in M if x[4] == s and not x[5]])
            if f or o:
                S[s] = {'favori': f, 'outsider': o}
        if S:
            b['surfaces'] = S
        R = [x for x in M if x[0] >= limite]
        rf, ro = _case([(x[3], x[2]) for x in R if x[5]]), _case([(x[3], x[2]) for x in R if not x[5]])
        if rf or ro:
            b['recent'] = {'favori': rf, 'outsider': ro}
        if b['tranches'] or b['favori'] or b['outsider']:
            out[k] = b
    return out


def lettre(k):
    m = re.search(r'[a-z0-9]', str(k))
    return m.group(0) if m else '0'


def ecrire(bilans, dossier):
    """Un fichier par première lettre de la clé : {clé: bilan}. Rend le nombre de fichiers."""
    os.makedirs(dossier, exist_ok=True)
    par = collections.defaultdict(dict)
    for k, b in bilans.items():
        par[lettre(k)][k] = b
    for l_, d in par.items():
        with open(os.path.join(dossier, f'{l_}.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    return len(par)


def depuis_racine(racine, noms, femmes, aujourdhui=None):
    return calculer(lire_source(os.path.join(racine, 'historique', 'tennis_data.csv.gz')), noms, femmes, aujourdhui)
