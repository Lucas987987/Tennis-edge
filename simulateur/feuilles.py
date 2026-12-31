#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
feuilles.py — lecture des feuilles de match collectées (feuilles/AAAA-MM-JJ.jsonl.gz,
scripts/feuilles_match.py, source TennisApi) au même format que donnees.charger()
(archive Sackmann), pour prolonger les profils de service après juin 2026 et
comparer chaque match simulé à sa vraie feuille. 22/10/2026.

Correspondance des statistiques (période « ALL » = match entier) :
  firstServeAccuracy        1res balles dans le court / points de service
  firstServePointsAccuracy  points gagnés derrière la 1re / 1res balles dans le court
  secondServePointsAccuracy points gagnés derrière la 2e / points joués en 2e balle
  aces, doubleFaults, breakPointsSaved (sauvées / subies), serviceGamesTotal
"""
import datetime as dt
import glob
import gzip
import json
import os
import re

import donnees
import elo as E

CIRCUITS = {'atp': 'ATP', 'wta': 'WTA', 'challenger': 'CH', 'itf men': 'ITFH', 'itf women': 'ITF'}


def circuit_de(categorie):
    c = re.sub(r'\s+', ' ', str(categorie or '').strip().lower())
    if 'wta' in c and '125' in c:
        return 'WTA'
    if 'billie jean' in c or 'bjk' in c:          # 30/10/2026 : compétition par équipes féminine → WTA (Coupe Davis → ATP)
        return 'WTA'
    if 'davis' in c:                               # Coupe Davis → ATP (choix du 30/10/2026, gardé)
        return 'ATP'
    # 05/11/2026 (paquet 191) : une catégorie INCONNUE (exhibition, United Cup, nouvelle catégorie TennisApi…) n'est plus
    # rangée d'office en ATP — elle sort des bilans et des apprentissages ATP / WTA / Challenger.
    return CIRCUITS.get(c, 'AUTRE')


def surface_de(texte):
    t = str(texte or '').lower()
    if 'clay' in t:
        return 'Clay'
    if 'grass' in t:
        return 'Grass'
    return 'Hard'


def _v(st, k, i):
    x = (st.get(k) or [None] * 4)[i]
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def detail(st, cote):
    """Tuple donnees.DETAIL (svpt, in1, w1, w2, ace, df, bpf, bps, sg) d'un joueur ; None si incohérent.
    cote : 0 = home, 2 = away (index des valeurs dans les stats compactes)."""
    in1, svpt = _v(st, 'firstServeAccuracy', cote), _v(st, 'firstServeAccuracy', cote + 1)
    w1 = _v(st, 'firstServePointsAccuracy', cote)
    w2 = _v(st, 'secondServePointsAccuracy', cote)
    ace, df = _v(st, 'aces', cote), _v(st, 'doubleFaults', cote)
    bps, bpf = _v(st, 'breakPointsSaved', cote), _v(st, 'breakPointsSaved', cote + 1)
    sg = _v(st, 'serviceGamesTotal', cote)
    v = (svpt, in1, w1, w2, ace, df, bpf, bps, sg)
    if None in v[:6] or svpt < 20 or not 0 < in1 < svpt or not 0 <= w1 <= in1 or not 0 <= w2 <= svpt - in1:
        return None
    if not 0 <= ace <= w1 or not 0 <= df <= svpt - in1 - w2:
        return None
    bpf, bps, sg = (bpf or 0), (bps or 0), (sg or 0)
    if bps > bpf:
        return None
    return (svpt, in1, w1, w2, ace, df, bpf, bps, sg)


# ------------------------------------------------------------------ 05/11/2026 : corrections par le point par point
# Audit (audit_feuilles.py, 8 842 matchs) : chez TennisApi, balles de break et breaks sont SOUS-COMPTÉS dans 8,5 % des
# matchs (−3,6 % de breaks au total) et « serviceGamesTotal » est faux par joueur dans 47 % des cas (±1 en miroir).
# Quand le déroulé point par point du match est là (feuilles_points/, scripts/points_match.py) et qu'il concorde avec
# la feuille (mêmes jeux par set, points de service à ±2), on prend ses balles de break, breaks et jeux de service.
_POINTS = {}


def points(racine):
    """{id du match: [[set, jeu, serveur (1/2), 'HAH…']]} depuis feuilles_points/ (mis en cache)."""
    cle = os.path.abspath(racine)
    if cle not in _POINTS:
        out = {}
        for p in sorted(glob.glob(os.path.join(racine, 'feuilles_points', '*.jsonl.gz'))):
            try:
                with gzip.open(p, 'rt', encoding='utf-8') as f:
                    for l in f:
                        if l.strip():
                            x = json.loads(l)
                            if x.get('jeux'):
                                out[x.get('id')] = x['jeux']
            except (OSError, ValueError):
                continue
        _POINTS[cle] = out
    return _POINTS[cle]


def recompter(jeux):
    """Par joueur (0 = home, 1 = away) : points de service, jeux de service, breaks concédés, balles de break
    concédées, et jeux par set — depuis le point par point. Jeu décisif : service alterné, hors jeux de service."""
    svpt, sg, perdus, bpf = [0, 0], [0, 0], [0, 0], [0, 0]
    par_set = {}
    for s_, j, srv, pts in sorted(jeux, key=lambda g: (g[0], g[1])):
        if not pts or srv not in (1, 2):
            continue
        i = 0 if srv == 1 else 1
        ps = par_set.setdefault(s_, [0, 0])
        tb = len(pts) >= 7 and ps == [6, 6]
        a = b = 0
        for k, x in enumerate(pts):
            if tb:
                svpt[i if (k == 0 or ((k - 1) // 2) % 2 == 1) else 1 - i] += 1
                continue
            svpt[i] += 1
            if b >= 3 and b > a:
                bpf[i] += 1
            if (x == 'H') == (i == 0):
                a += 1
            else:
                b += 1
        g = 0 if pts[-1] == 'H' else 1
        ps[g] += 1
        if not tb:
            sg[i] += 1
            perdus[i] += g != i
    return {'svpt': svpt, 'sg': sg, 'breaks_concedes': perdus, 'bpf': bpf,
            'sets': [tuple(par_set[k]) for k in sorted(par_set)]}


def corriger(dh, da, jeux, sets):
    """(dh, da) avec bpf, bps et sg pris du point par point s'il concorde avec la feuille ; inchangés sinon."""
    if not (dh and da and jeux):
        return dh, da
    try:
        c = recompter(jeux)
    except (TypeError, ValueError, IndexError):
        return dh, da
    if c['sets'] != [tuple(x) for x in sets] or abs(c['svpt'][0] - dh[0]) > 2 or abs(c['svpt'][1] - da[0]) > 2:
        return dh, da
    nouveau = lambda d, i: d[:6] + (c['bpf'][i], c['bpf'][i] - c['breaks_concedes'][i], c['sg'][i])
    return nouveau(dh, 0), nouveau(da, 1)


# 02/12/2026 (paquet 628, Lucas : Ivanovski-Faurel affichait 9/15 et 13/14 au lieu de 9/14 et 13/15) — sans point par
# point qui concorde, « serviceGamesTotal » reste celui de TennisApi, réparti à l'envers (±1, en miroir) dans près d'un
# match sur deux. Jeux de service joués = jeux de service gagnés (« serviceGamesWon ») + breaks subis : on inverse la
# répartition seulement si l'inverse concorde strictement mieux avec les breaks (le total des deux ne change jamais).
def miroir_jeux_service(st, dh, da):
    if not (dh and da):
        return dh, da
    wh, wa = _v(st, 'serviceGamesWon', 0), _v(st, 'serviceGamesWon', 2)
    if wh is None or wa is None:
        return dh, da
    sh, sa = dh[8], da[8]
    ph, pa = dh[6] - dh[7], da[6] - da[7]                      # breaks subis : balles de break subies − sauvées

    def ecart(xh, xa):
        return abs(xh - wh - ph) + abs(xa - wa - pa)
    if sa >= wh and sh >= wa and ecart(sa, sh) < ecart(sh, sa):
        return dh[:8] + (sa,), da[:8] + (sh,)
    return dh, da


def _sets(r):
    return [(a, b) for a, b in zip(r['score_home'].get('sets') or [], r['score_away'].get('sets') or [])
            if a is not None and b is not None]


def lire(racine, depuis=None, jusqu_au=None):
    """Toutes les fiches brutes (dicts) des partitions, filtrées par jour."""
    out = []
    for p in sorted(glob.glob(os.path.join(racine, 'feuilles', '*.jsonl.gz'))):
        jour = os.path.basename(p)[:10]
        if (depuis and jour < depuis) or (jusqu_au and jour > jusqu_au):
            continue
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                out.extend(json.loads(l) for l in f if l.strip())
        except (OSError, ValueError):
            continue
    return out


# 22/11/2026 (paquet 349) — NOMS DE TOURS TENNISAPI. Les feuilles donnent « Qualification Round 1 », « Round of 32 »,
# « Quarterfinals »… et non les codes de l'archive (Q1, R32, QF…) : jusqu'ici TOUS les matchs des feuilles recevaient le
# tour par défaut (6), d'où un ordre faux entre deux matchs du même jour (deux tours de qualifications le même jour,
# par exemple). Traduction vers les codes de donnees.ORDRE_TOURS ; un nom inconnu garde le défaut d'avant (6).
TOURS_TENNISAPI = {'qualification round 1': 'Q1', 'qualification round 2': 'Q2', 'qualification round 3': 'Q3',
                   'qualification final': 'Q2', 'qualifications': 'Q1', 'round of 128': 'R128', 'round of 64': 'R64',
                   'round of 32': 'R32', 'round of 16': 'R16', 'round robin': 'RR', 'quarterfinals': 'QF',
                   'quarterfinal': 'QF', 'semifinals': 'SF', 'semifinal': 'SF', 'final': 'F', '3rd place': 'BR'}


def code_tour(nom):
    """1243 : le code du tour (R32, QF…) seulement s'il est reconnu, sinon '' (l'ordre 6 par défaut ne dit rien)."""
    s = str(nom or '').strip()
    code = TOURS_TENNISAPI.get(s.lower(), s.upper()) if s else ''
    return code if code in donnees.ORDRE_TOURS else ''


def ordre_tour(nom):
    s = str(nom or '').strip()
    code = TOURS_TENNISAPI.get(s.lower(), s.upper())
    return donnees.ORDRE_TOURS.get(code, 6)


def en_match(r, jeux=None):
    """Fiche -> match au format donnees.charger() (gagnant/perdant = clés E.cle), ou None.
    jeux : point par point du match (05/11/2026), pour corriger balles de break, breaks et jeux de service."""
    if r.get('vainqueur') not in (1, 2) or not r.get('jour'):
        return None
    st = (r.get('stats') or {}).get('ALL') or {}
    d0 = (detail(st, 0), detail(st, 2))
    dh, da = corriger(d0[0], d0[1], jeux, _sets(r))
    if (dh, da) == d0:                                         # 628 : même correction que feuille_reelle
        dh, da = miroir_jeux_service(st, dh, da)
    g, p = (r['home'], r['away']) if r['vainqueur'] == 1 else (r['away'], r['home'])
    sg, sp = (r['score_home'], r['score_away']) if r['vainqueur'] == 1 else (r['score_away'], r['score_home'])
    sets = list(zip(sg.get('sets') or [], sp.get('sets') or []))
    jour = dt.date.fromisoformat(r['jour'])
    det = None
    if dh and da:
        det = {'w': dh, 'l': da} if r['vainqueur'] == 1 else {'w': da, 'l': dh}
    complet = str((r.get('statut') or {}).get('texte') or '').lower() in ('ended', 'finished', 'terminé')
    return {'date': jour, 'fin': jour, 'circuit': circuit_de(r.get('categorie')), 'surface': surface_de(r.get('surface')),
            'bo': r.get('meilleur_des') or (5 if len(sets) > 3 else 3),
            'gagnant': E.cle(g.get('nom')), 'perdant': E.cle(p.get('nom')), 'nom_g': g.get('nom') or '', 'nom_p': p.get('nom') or '',
            'stats': ({'w': (det['w'][0], det['w'][2] + det['w'][3]), 'l': (det['l'][0], det['l'][2] + det['l'][3])} if det else None),
            'sets': sets, 'complet': complet, 'detail': det, 'tournoi': r.get('tournoi') or '',
            'tour': ordre_tour(r.get('tour')), 'niveau': '', 'num': 0,
            'tour_code': code_tour(r.get('tour')),   # 1243 : le tour lu (vide s'il est inconnu), pour l'affichage
            'source': 'tennisapi', 'id': r.get('id'),
            # 22/11/2026 (paquet 336) : type de court tel que donné par TennisApi (« Hardcourt indoor »…), pour les études
            'sol_brut': r.get('surface') or ''}


FENETRE_JUMEAU = 16
DOUBLONS_ECARTES = {}       # dernier appel de apres_archive : {écartées, gardées} (journal, contrôle)


def apres_archive(S, F, racine=None):
    """30/11/2026 (paquet 587, Lucas : « fais la correction ») — nos feuilles APRÈS la fin de l'archive S, sans celles
    qui y sont déjà. L'archive date chaque match du DÉBUT de son tournoi : un match de la 2e semaine d'un tournoi
    commencé avant sa dernière date (Roland-Garros 2026, Challengers du 01/06) était dans l'archive ET dans nos feuilles
    (126 matchs comptés deux fois, simulateur/rapport_doublons_fin_archive.json). Jumeau : même paire de joueurs (alias
    du classement + noms reliés comme l'Elo), feuille datée du début du tournoi de l'archive à +16 jours.
    Correction de données (aucun réglage) ; S vide : toutes les feuilles."""
    if not S:
        DOUBLONS_ECARTES.clear()
        DOUBLONS_ECARTES.update({'ecartees': 0, 'gardees': len(F)})
        return list(F)
    fin = max(m['date'] for m in S)
    apres = [m for m in F if m['date'] > fin]
    proches = [m for m in S if m['date'] >= fin - dt.timedelta(days=FENETRE_JUMEAU)]
    alias = {}
    if racine:
        try:
            with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
                alias = dict(E.migrer_etat(json.load(f)).get('alias') or {})
        except (OSError, ValueError):
            alias = {}
    connus = {}
    for m in proches:
        for n in (m.get('nom_g'), m.get('nom_p')):
            if n:
                connus.setdefault(E.cle(n), n)
    for k, v in E.unifier(connus, {n for m in apres for n in (m.get('nom_g'), m.get('nom_p')) if n}).items():
        alias.setdefault(k, v)
    ck = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    index = {}
    for m in proches:
        index.setdefault(frozenset((ck(m.get('nom_g')), ck(m.get('nom_p')))), []).append(m['date'])
    out, ecart = [], 0
    for m in apres:
        dates = index.get(frozenset((ck(m.get('nom_g')), ck(m.get('nom_p')))), ())
        if any(d0 <= m['date'] <= d0 + dt.timedelta(days=FENETRE_JUMEAU) for d0 in dates):
            ecart += 1
            continue
        out.append(m)
    DOUBLONS_ECARTES.clear()
    DOUBLONS_ECARTES.update({'ecartees': ecart, 'gardees': len(out)})
    return out


def lire_archive(racine, depuis=None, jusqu_au=None):
    """531 : les feuilles ANCIENNES (historique/archive_feuilles/AAAA/AAAA-MM-JJ.jsonl.gz, collecte_feuilles_anciennes.py,
    paquet 493 : ATP et WTA depuis 2023, Challenger depuis 2024, jusqu'au 31/05/2026), au même format que lire() — avec en
    plus « jeux », leur point par point compact."""
    out = []
    for p in sorted(glob.glob(os.path.join(racine, 'historique', 'archive_feuilles', '20*', '20*.jsonl.gz'))):
        jour = os.path.basename(p)[:10]
        if (depuis and jour < depuis) or (jusqu_au and jour > jusqu_au):
            continue
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                out.extend(json.loads(l) for l in f if l.strip())
        except (OSError, ValueError):
            continue
    return out


def archive_active(archive=None):
    """531 : les feuilles anciennes entrent-elles ? Oui si on le demande (archive=True) ou avec FE_ARCHIVE=1.
    Aucun fichier de l'algo ne le demande : l'étude etude_nos_donnees_2023.py lit l'archive elle-même. L'algo ne les lit PAS
    tant que l'étude ne les a pas validées (règle de Lucas : rien n'entre dans le % sans étude)."""
    return bool(archive) if archive is not None else os.environ.get('FE_ARCHIVE') == '1'


def charger(racine, depuis=None, jusqu_au=None, archive=None):
    """Matchs (format donnees.charger) des feuilles collectées, triés par date.
    531 : archive (voir archive_active) ajoute les feuilles anciennes ; une feuille récente l'emporte sur l'ancienne."""
    P = points(racine)
    out = [m for m in (en_match(r, P.get(r.get('id'))) for r in lire(racine, depuis, jusqu_au)) if m]
    if archive_active(archive):
        vus = {m['id'] for m in out if m.get('id') is not None}
        out += [m for m in (en_match(r, r.get('jeux') or P.get(r.get('id'))) for r in lire_archive(racine, depuis, jusqu_au))
                if m and m.get('id') not in vus]
    out.sort(key=lambda m: (m['date'], m['id'] or 0))
    return out


# ------------------------------------------------------------------ retrouver un de nos matchs
def _mots(n):
    return {w for w in donnees.norm(n) if len(w) >= 3}


class Index:
    """Retrouve la fiche d'un match (jour ± 1, deux joueurs) : clé complète des noms, sinon un mot
    commun (≥ 3 lettres) avec chacun des deux joueurs — « Fils A. » retrouve « Arthur Fils »."""

    def __init__(self, fiches):
        self.k, self.j = {}, {}
        for r in fiches:
            if not r.get('jour'):
                continue
            h, a = r['home'].get('nom'), r['away'].get('nom')
            self.k.setdefault((r['jour'], frozenset((E.cle(h), E.cle(a)))), []).append(r)
            self.j.setdefault(r['jour'], []).append(r)

    @staticmethod
    def _meme(nom, r_nom):
        return E.cle(nom) == E.cle(r_nom) or bool(_mots(nom) & _mots(r_nom))

    def trouver(self, jour, home, away):
        """(fiche, inverse) — inverse=True si la fiche a home et away échangés ; (None, False) sinon."""
        d0 = dt.date.fromisoformat(str(jour)[:10])
        jours = [(d0 + dt.timedelta(days=k)).isoformat() for k in (0, -1, 1)]
        for d in jours:
            c = self.k.get((d, frozenset((E.cle(home), E.cle(away))))) or []
            if len(c) == 1:
                return c[0], E.cle(c[0]['home'].get('nom')) != E.cle(home)
        for d in jours:
            c = []
            for r in self.j.get(d, []):
                rh, ra = r['home'].get('nom'), r['away'].get('nom')
                if self._meme(home, rh) and self._meme(away, ra):
                    c.append((r, False))
                elif self._meme(home, ra) and self._meme(away, rh):
                    c.append((r, True))
            if len(c) == 1:
                return c[0]
        return None, False


def feuille_reelle(r, inverse=False, jeux=None):
    """Feuille lisible (mêmes clés que match_simule.feuille_derivee) pour home puis away, ou None.
    jeux : point par point du match (05/11/2026), pour corriger balles de break, breaks et jeux de service."""
    st = (r.get('stats') or {}).get('ALL') or {}
    d0 = (detail(st, 0), detail(st, 2))
    dh, da = corriger(d0[0], d0[1], jeux, _sets(r))
    if (dh, da) == d0:                                         # 628 : pas de point par point qui concorde
        dh, da = miroir_jeux_service(st, dh, da)
    if not dh or not da:
        return None
    jh = sum(r['score_home'].get('sets') or [])
    ja = sum(r['score_away'].get('sets') or [])

    def f(d, o, jeux):
        sv, in1, w1, w2, ace, df, bpf, bps, sg = d
        out = {'aces': ace, 'doubles_fautes': df, 'premiere_pct': 100 * in1 / sv, 'gagnes_1re_pct': 100 * w1 / in1,
               'gagnes_2e_pct': 100 * w2 / (sv - in1), 'balles_break_obtenues': o[6], 'breaks': o[6] - o[7], 'jeux': jeux}
        # 05/11/2026 : points gagnés dans le match (au service + au retour) et jeux de service gagnés
        out['points_gagnes'] = (w1 + w2) + (o[0] - o[2] - o[3])
        if sg:
            out['jeux_service_gagnes_pct'] = 100 * (sg - (bpf - bps)) / sg
        return out
    out = [f(dh, da, jh), f(da, dh, ja)]
    return (out[::-1] if inverse else out), jh + ja
