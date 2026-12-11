#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
marche_matchs.py — paquet 878 (11/12/2026). PRIVÉ. Ce que nos relevés disent de CHAQUE match (depuis juin 2026), pour
les infos de cotes des joueurs (scripts/bilan_cotes.py, accès Plus) :

  - la cote d'OUVERTURE de la référence (premier relevé de closing_lines, deux joueurs) — la clôture est déjà lue par
    bilan_cotes depuis closing_lines ;
  - la MARGE MOYENNE des books à la clôture : pour chaque book suivi (parts/hist_book_*, courbes du vainqueur du match),
    les deux dernières cotes relevées avant le début → marge = 1/cote1 + 1/cote2 − 1 ; moyenne sur les books, hors
    référence, bourses d'échange et books retirés (EXCLUS). Une marge hors de [0 ; 25 %] est ignorée (relevé douteux).

Sortie : simulateur/marche_matchs.json.gz = {uid: {"o": [cote ouverture home, away] | absent, "m": marge moyenne (%),
"nb": nombre de books}} — clés = uid de closing_lines. AU COFFRE PRIVÉ (coffre.py, groupe « marche »), jamais dans le
dépôt public ni sur le site : le site n'en montre que des moyennes par joueur, sans nom de book.
Écrit par carte_valeur.yml (qui rapatrie closing_lines et restaure les courbes), lu par pages.yml (bilan_cotes).

Usage : python scripts/marche_matchs.py [racine]
"""
import glob
import gzip
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
SORTIE = os.path.join('simulateur', 'marche_matchs.json.gz')
EXCLUS = ('pinnacle', 'betfair', 'matchbook', 'smarkets', '4casters', 'polymarket', 'kalshi', 'prophetx', 'sporttrade',
          'leovegas', 'novig', 'exchange')
MARGE_MAX = 0.25


def _t(s):
    return str(s or '').replace(' ', 'T')[:19]


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if 1.0 < v < 100 else None


def ouverture(e):
    """(home, away) du premier relevé de la référence avant le début, ou None."""
    debut = str(e.get('commence_time') or '')
    pts = [p for p in (e.get('history') or []) if isinstance(p, dict) and _num(p.get('home')) and _num(p.get('away'))
           and (not debut or str(p.get('t') or '') < debut)]
    if not pts:
        return None
    p = min(pts, key=lambda p: str(p.get('t')))
    return [float(p['home']), float(p['away'])]


def derniere(courbe, debut):
    pts = [(_t(q[0]), _num(q[1])) for q in courbe or [] if q and len(q) > 1 and _num(q[1]) and (not debut or _t(q[0]) < debut)]
    return max(pts)[1] if pts else None


def marges(racine, uids):
    """{uid: [marge par book]} à la clôture, depuis parts/hist_book_* (une ligne JSON par uid et par book)."""
    out, vus = {}, set()
    for p in sorted(glob.glob(os.path.join(racine, 'parts', 'hist_book_*'))):
        if p.endswith('.gz') and os.path.exists(p[:-3]):
            continue
        try:
            f = gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')
        except OSError:
            continue
        with f:
            for l_ in f:
                try:
                    r = json.loads(l_)
                except ValueError:
                    continue
                u, b = r.get('uid'), str(r.get('book') or '').lower()
                if u not in uids or not b or any(x in b for x in EXCLUS) or (u, b) in vus:
                    continue
                vus.add((u, b))
                d = _t(r.get('commence_time'))
                h, a = derniere(r.get('home_curve'), d), derniere(r.get('away_curve'), d)
                if h and a:
                    m = 1 / h + 1 / a - 1
                    if 0 <= m <= MARGE_MAX:
                        out.setdefault(u, []).append(m)
    return out


def construire(racine):
    import bilan_cotes as BC
    E = BC.lire_clotures_uid(racine)
    M = marges(racine, set(E))
    out = {}
    for u, e in E.items():
        x = {}
        o = ouverture(e)
        if o:
            x['o'] = o
        if M.get(u):
            x['m'] = round(100 * sum(M[u]) / len(M[u]), 2)
            x['nb'] = len(M[u])
        if x:
            out[u] = x
    return out


def main(argv):
    racine = argv[1] if len(argv) > 1 else '.'
    doc = construire(racine)
    os.makedirs(os.path.join(racine, 'simulateur'), exist_ok=True)
    with gzip.open(os.path.join(racine, SORTIE), 'wt', encoding='utf-8') as f:
        json.dump(doc, f, separators=(',', ':'), sort_keys=True)
    print(f"Marché des matchs : {len(doc)} matchs, {sum(1 for x in doc.values() if 'o' in x)} avec ouverture, "
          f"{sum(1 for x in doc.values() if 'm' in x)} avec marge des books.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
