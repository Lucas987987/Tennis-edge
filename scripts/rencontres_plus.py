#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rencontres_plus.py — 1049 (16/12/2026, Lucas : « faire comme Tennis Explorer… » : DES FACE-À-FACE PLUS COMPLETS).

Les pages face-à-face (scripts/pages_seo.py, paquets 550 et 618) ne connaissaient que les feuilles TennisApi (ATP, WTA
et Challenger depuis août 2018). On y ajoute, sans rien changer aux rencontres déjà connues :
  1. les rencontres ITF (resultats_itf/, resultats_itf_femmes/ : vainqueur et score, forfaits exclus), marquées « ITF » ;
  2. les rencontres du grand circuit ATP / WTA depuis 2010 de historique/tennis_data.csv.gz : le vainqueur, le tournoi,
     la surface et la date SEULEMENT (la source n'a pas le score). Les colonnes de prix du fichier ne sont JAMAIS lues,
     ni gardées, ni écrites : seules les colonnes de COLONNES sont extraites de chaque ligne.

Le rattachement « Nom I. » → joueur du site réutilise scripts/bilan_cotes.py (cle_source, cles_site, associer,
candidats, departager — paquets 875 et 1045) et reste SÛR :
  — un nom n'est relié à un joueur que si UN seul joueur connu (feuilles et ITF, même circuit) y répond ET si ce joueur
    est « ancré » : au moins une ligne de la source à son nom se retrouve dans nos propres résultats (même jour à
    2 jours près, adversaire au même nom + initiale, même issue). Un homonyme d'une autre époque (joueur retiré avant
    nos feuilles, jeune joueur ITF au même nom) n'est donc jamais relié ;
  — un nom porté par plusieurs joueurs est départagé ligne par ligne par nos résultats (departager), sinon écarté ;
  — une clé portée à la fois par un homme et une femme est écartée ;
  — au moindre doute, la rencontre n'est pas comptée.
Une rencontre de la source déjà connue (même paire, même jour à ± 2 jours) n'est pas comptée deux fois.

L'archive Jeff Sackmann (licence non commerciale) n'est PAS utilisée ici : ni lue, ni consultée pour départager.
"""
import collections
import csv
import datetime as dt
import glob
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bilan_cotes as BC  # noqa: E402

DOSSIERS_ITF = (('resultats_itf', False), ('resultats_itf_femmes', True))
COLONNES = ('date', 'circuit', 'vainqueur', 'perdant', 'tournoi', 'surface')   # jamais les colonnes de prix
ECART_J = 2
SURFACES = {'hard': 'Hard', 'clay': 'Clay', 'grass': 'Grass', 'carpet': 'Carpet'}


def _nom_court(n):
    n = str(n or '').strip()
    n = n[4:] if n.upper().startswith('ITF ') else n
    for fin in (' Men', ' Women'):
        n = n[:-len(fin)] if n.endswith(fin) else n
    return n.strip()


def rencontres_itf(racine, cle, surface_site):
    """[(paire, rencontre)] de tous les résultats ITF (hommes et femmes), un match (identifiant) une seule fois."""
    vus, out = set(), []
    for dos, fem in DOSSIERS_ITF:
        for f in sorted(glob.glob(os.path.join(racine, dos, '20??-??.jsonl.gz'))):
            try:
                with gzip.open(f, 'rt', encoding='utf-8') as fh:
                    lignes = [l for l in fh if l.strip()]
            except OSError:
                continue
            for l in lignes:
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                g = r.get('vainqueur')
                st = r.get('statut') or {}
                txt = str(st.get('texte') or '').lower()
                if r.get('id') in vus or g not in (1, 2) or not r.get('jour') or 'walkover' in txt:
                    continue
                if (st.get('type') or 'finished') != 'finished':
                    continue
                h, a = (r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom')
                kh, ka = cle(h), cle(a)
                sh, sa = (r.get('score_home') or {}).get('sets') or [], (r.get('score_away') or {}).get('sets') or []
                sets = [(x, y) for x, y in zip(sh, sa) if x is not None and y is not None]
                if not kh or not ka or kh == ka or not sets or '/' in str(h) + str(a):
                    continue
                vus.add(r.get('id'))
                ab = '' if txt in ('ended', 'finished', '') else ' ab.'
                out.append((frozenset((kh, ka)), {
                    'jour': str(r['jour'])[:10], 'circuit': 'ITF', 'tournoi': _nom_court(r.get('tournoi')), 'tour': r.get('tour') or '',
                    'surface': surface_site(r.get('surface')), 'score': ' '.join(f'{x}-{y}' if g == 1 else f'{y}-{x}' for x, y in sets) + ab,
                    'g': kh if g == 1 else ka, 'gn': h if g == 1 else a, 'pn': a if g == 1 else h, 'st': None,
                    'itf': True, 'fem': fem}))
    return out


def lire_source(chemin):
    """[(date, circuit, vainqueur « Nom I. », perdant « Nom I. », tournoi, surface)] — les colonnes de COLONNES seulement."""
    out = []
    try:
        f = gzip.open(chemin, 'rt', encoding='utf-8-sig', newline='')
    except OSError:
        return out
    with f:
        lecteur = csv.reader(f)
        try:
            tete = [str(c).strip().lower() for c in next(lecteur)]
            idx = [tete.index(c) for c in COLONNES]
        except (StopIteration, ValueError):
            return out
        for ligne in lecteur:
            try:
                d_, circ, w, l, tn, su = (ligne[i].strip() for i in idx)
                d = dt.date.fromisoformat(d_[:10])
            except (IndexError, ValueError):
                continue
            if circ in ('ATP', 'WTA') and w and l:
                out.append((d, circ, w, l, tn, SURFACES.get(su.lower(), '') or None))
    return out


class _Resultats:
    """Nos résultats au format attendu par bilan_cotes.departager (hist[clé] : jour en 0, nom et clé de l'adversaire
    en 5 et 6, gagné en 7), construits depuis les rencontres connues (feuilles et ITF) — jamais depuis l'archive Sackmann."""

    def __init__(self, R):
        self.hist = collections.defaultdict(list)
        self.noms, self.femmes, self.hommes = {}, set(), set()
        der = {}
        for paire, L in R.items():
            if len(paire) != 2:
                continue
            ka, kb = sorted(paire)
            for r in L:
                kg = r['g']
                kp = kb if kg == ka else ka
                for k, n, adv, kadv, g in ((kg, r['gn'], r['pn'], kp, 1), (kp, r['pn'], r['gn'], kg, 0)):
                    self.hist[k].append((r['jour'], '', '', '', '', adv, kadv, g))
                    if r['jour'] >= der.get(k, ''):
                        der[k], self.noms[k] = r['jour'], n
                    fem = r.get('fem') if r.get('itf') else r.get('circuit') == 'WTA'
                    (self.femmes if fem else self.hommes).add(k)


def liens(Rz):
    """→ (unique, plusieurs) : {(circuit, famille, initiale): clé} quand UN seul joueur répond au nom, et
    {(circuit, famille, initiale): {clés}} quand ils sont plusieurs. Une clé vue chez les hommes ET chez les femmes
    répond dans les deux circuits, mais n'est jamais reliée (doute)."""
    tous = BC.candidats(Rz.noms, Rz.femmes)
    doubles = Rz.femmes & Rz.hommes
    for c, ks in BC.candidats({k: Rz.noms[k] for k in doubles}, set()).items():      # aussi candidats côté ATP
        tous[c] |= ks
    unique = {c: k for c, k in BC.associer(Rz.noms, Rz.femmes).items() if len(tous[c]) == 1 and k not in doubles}
    plusieurs = {c: {k for k in ks if k not in doubles} for c, ks in tous.items() if len(ks) > 1}
    return unique, plusieurs


def rencontres_source(lignes, R):
    """Les lignes de la source dont LES DEUX joueurs sont reliés sans doute → [(paire, rencontre)], doublons écartés.
    rencontres_source.bilan : {'lignes', 'ancres', 'reliees', 'deja', 'ajoutees'}."""
    Rz = _Resultats(R)
    unique, plusieurs = liens(Rz)
    cles = [(BC.cle_source(w), BC.cle_source(l)) for _, _, w, l, _, _ in lignes]
    ancres = set()
    for (d, circ, _, _, _, _), (cw, cl) in zip(lignes, cles):   # 1er passage : les joueurs « ancrés » par nos résultats
        for moi, adv, gagne in ((cw, cl, 1), (cl, cw, 0)):
            k = unique.get((circ,) + moi) if moi else None
            if k and k not in ancres and BC.departager({k}, d, adv, gagne, Rz) == k:
                ancres.add(k)

    def relier(circ, moi, adv, d, gagne):
        if not moi:
            return None
        k = unique.get((circ,) + moi)
        if k:
            return k if k in ancres else None
        cands = plusieurs.get((circ,) + moi)
        return BC.departager(cands, d, adv, gagne, Rz) if cands else None

    jours = {p: [dt.date.fromisoformat(r['jour']) for r in L if r.get('jour')] for p, L in R.items()}
    out, pris = [], collections.defaultdict(list)
    n_rel = n_deja = 0
    for (d, circ, w, l, tn, su), (cw, cl) in zip(lignes, cles):
        kw, kl = relier(circ, cw, cl, d, 1), relier(circ, cl, cw, d, 0)
        if not kw or not kl or kw == kl:
            continue
        n_rel += 1
        p = frozenset((kw, kl))
        if any(abs((d - j).days) <= ECART_J for j in jours.get(p, ())) or any(abs((d - j).days) <= ECART_J for j in pris[p]):
            n_deja += 1
            continue
        pris[p].append(d)
        out.append((p, {'jour': d.isoformat(), 'circuit': circ, 'tournoi': tn, 'tour': '', 'surface': su, 'score': '',
                        'g': kw, 'gn': Rz.noms[kw], 'pn': Rz.noms[kl], 'st': None, 'sans_score': True}))
    rencontres_source.bilan = {'lignes': len(lignes), 'ancres': len(ancres), 'reliees': n_rel, 'deja': n_deja, 'ajoutees': len(out)}
    return out


def completer(R, racine, cle, surface_site):
    """Ajoute à R ({paire: [rencontres]}, celles des feuilles) les rencontres ITF puis celles de la source depuis 2010.
    → {'itf', 'source', 'debut_source', …} (des nombres, pour le journal)."""
    itf = rencontres_itf(racine, cle, surface_site)
    for p, r in itf:
        R.setdefault(p, []).append(r)
    src = rencontres_source(lire_source(os.path.join(racine, 'historique', 'tennis_data.csv.gz')), R)
    for p, r in src:
        R.setdefault(p, []).append(r)
    for p in R:
        R[p].sort(key=lambda x: x['jour'], reverse=True)
    bilan = dict(getattr(rencontres_source, 'bilan', {}))
    bilan.update({'itf': len(itf), 'source': len(src),
                  'debut_source': min((r['jour'] for _, r in src), default=None),
                  'debut_itf': min((r['jour'] for _, r in itf), default=None)})
    return bilan
