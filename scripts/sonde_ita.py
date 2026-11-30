#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sonde_ita.py — le classement universitaire américain (ITA) peut-il aider l'algo ? (30/11/2026, paquet 580, Lucas :
« tester avec le classement au lieu de récupérer les données des matchs »)

Contexte : une partie des joueurs que l'algo connaît mal sur les Challenger viennent des universités américaines
(Jordan Lee, Colson Wells, Ben Weintraub…) ; leurs matchs universitaires ne sont nulle part dans nos données. L'ITA
publie chaque semaine (en saison) son classement des 125 meilleurs en simple, hommes et femmes (Division I), sur
wearecollegetennis.com (site WordPress : articles lus par son interface publique /wp-json/wp/v2/posts).

SONDE SEULEMENT (aucune cote, rien ne change dans l'algo) :
  1. collecte des classements publiés (date, rang, joueur, université) → classements_ita/<date>_<h|f>.json ;
  2. combien de matchs de NOS circuits (ATP, Challenger, WTA) mettent en jeu un joueur classé ITA dans les 365 jours
     d'avant, par période. NOS FEUILLES SEULEMENT (pas d'archive Sackmann pour un travail nouveau) : feuilles anciennes
     (ATP et WTA depuis 2023, Challenger depuis 2024) + feuilles du jour. Mêmes périodes que l'étude 531 :
     apprentissage 01/07/2023 → 31/12/2024, jugement 01/01/2025 → 30/06/2026, puis « après ».
RÈGLE FIXÉE LE 30/11/2026, AVANT LA SONDE : l'étude (un bonus de niveau selon le rang ITA, appris puis jugé comme
d'habitude) n'est lancée que si, sur un même circuit, chaque période compte au moins 1 000 matchs concernés ; sinon
on s'arrête là (trop peu de cas pour juger quoi que ce soit).
Remarque : les classements récents (fin 2024 →) sont publiés sur une autre page (application à part) ; la sonde dit
combien de dates elle a pu lire, année par année.
Usage : python scripts/sonde_ita.py [racine]
Sortie : simulateur/sonde_ita.json ; le journal n'affiche que des nombres.
"""
import collections
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

API = 'https://wearecollegetennis.com/wp-json/wp/v2/posts'
UA = 'GameSetAlgo/1.0 (+https://gamesetalgo.com)'
DOSSIER = 'classements_ita'
SORTIE = os.path.join('simulateur', 'sonde_ita.json')
FENETRE_J = 365
APPRENTISSAGE = (dt.date(2023, 7, 1), dt.date(2024, 12, 31))
JUGEMENT = (dt.date(2025, 1, 1), dt.date(2026, 6, 30))
N_MIN = 1000


class Tables(HTMLParser):
    """Toutes les tables d'un article : [[ligne = [cellules texte]]]."""
    def __init__(self):
        super().__init__()
        self.tables, self._t, self._l, self._c = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self._t = []
        elif tag == 'tr' and self._t is not None:
            self._l = []
        elif tag in ('td', 'th') and self._l is not None:
            self._c = []

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self._c is not None and self._l is not None:
            self._l.append(re.sub(r'\s+', ' ', ''.join(self._c)).strip())
            self._c = None
        elif tag == 'tr' and self._l is not None and self._t is not None:
            if self._l:
                self._t.append(self._l)
            self._l = None
        elif tag == 'table' and self._t is not None:
            self.tables.append(self._t)
            self._t = None

    def handle_data(self, d):
        if self._c is not None:
            self._c.append(d)


def classement_simple(contenu):
    """Le classement en SIMPLE d'un article : [(rang, joueur, université)] ; la table dont l'en-tête dit « Player »."""
    p = Tables()
    p.feed(contenu or '')
    for t in p.tables:
        if not t:
            continue
        tete = [c.lower() for c in t[0]]
        if 'player' not in tete or 'rank' not in tete[0]:
            continue
        ip, isc = tete.index('player'), (tete.index('school') if 'school' in tete else None)
        out = []
        for l in t[1:]:
            if len(l) <= ip or not re.fullmatch(r'\d{1,3}', l[0] or ''):
                continue
            nom = html.unescape(l[ip])
            if '/' in nom or '&' in nom:                       # une paire de double, pas un joueur
                continue
            out.append((int(l[0]), nom, html.unescape(l[isc]) if isc is not None and len(l) > isc else None))
        if len(out) >= 20:
            return out
    return []


def sexe_du_titre(titre):
    t = titre.lower()
    if "women" in t:
        return 'f'
    if "men" in t:
        return 'h'
    return None


def lire_articles(recherche, maximum_pages=60, pause=0.5):
    """Articles WordPress (titre, date, contenu HTML) d'une recherche, page après page."""
    out = []
    for page in range(1, maximum_pages + 1):
        q = urllib.parse.urlencode({'search': recherche, 'per_page': 100, 'page': page, '_fields': 'date,title,content,link'})
        req = urllib.request.Request(f'{API}?{q}', headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                lot = json.loads(r.read().decode('utf-8'))
        except Exception as e:  # noqa: BLE001 — fin des pages (400) ou site indisponible
            if page == 1:
                print(f"  lecture impossible ({type(e).__name__})")
            break
        if not lot:
            break
        out += lot
        time.sleep(pause)
    return out


def collecter(racine):
    """{(date, sexe): [(rang, joueur, université)]} enregistrés dans classements_ita/."""
    vus = {}
    for recherche in ('Division I Men Singles Rankings', 'Division I Women Singles Rankings', 'DI Men Rankings', 'DI Women Rankings'):
        for a in lire_articles(recherche):
            titre = html.unescape(((a.get('title') or {}).get('rendered')) or '')
            if 'division ii' in titre.lower() or 'division iii' in titre.lower() or 'naia' in titre.lower() or 'juco' in titre.lower():
                continue
            s = sexe_du_titre(titre)
            if not s:
                continue
            L = classement_simple(((a.get('content') or {}).get('rendered')) or '')
            if L:
                vus[(str(a.get('date') or '')[:10], s)] = L
    os.makedirs(os.path.join(racine, DOSSIER), exist_ok=True)
    for (d, s), L in vus.items():
        with open(os.path.join(racine, DOSSIER, f'{d}_{s}.json'), 'w', encoding='utf-8') as f:
            json.dump({'date': d, 'sexe': s, 'simple': [{'rang': r, 'joueur': j, 'universite': u} for r, j, u in L]},
                      f, ensure_ascii=False)
    return vus


def index_classes(vus, cle):
    """{clé du joueur: [dates où il est classé]} (hommes et femmes séparés)."""
    out = {'h': collections.defaultdict(list), 'f': collections.defaultdict(list)}
    for (d, s), L in vus.items():
        jour = dt.date.fromisoformat(d)
        for _, j, _ in L:
            out[s][cle(j)].append(jour)
    for s in out:
        for k in out[s]:
            out[s][k].sort()
    return out


def classe_avant(dates, jour):
    return any(jour - dt.timedelta(days=FENETRE_J) <= d <= jour for d in dates or ())


def compter(matchs, idx, cle):
    """Matchs (ATP, Challenger : hommes ; WTA : femmes) dont un joueur était classé ITA dans les 365 jours d'avant."""
    c = collections.Counter()
    for m in matchs:
        circ = m.get('circuit')
        s = 'f' if circ == 'WTA' else 'h' if circ in ('ATP', 'CH') else None
        if not s:
            continue
        d = m['date']
        if not any(classe_avant(idx[s].get(cle(n)), d) for n in (m['nom_g'], m['nom_p'])):
            continue
        per = 'apprentissage' if APPRENTISSAGE[0] <= d <= APPRENTISSAGE[1] else 'jugement' if JUGEMENT[0] <= d <= JUGEMENT[1] \
            else 'apres' if d > JUGEMENT[1] else None
        if per:
            c[(per, circ)] += 1
    return c


def verdict(c):
    ok = [x for x in ('ATP', 'CH', 'WTA') if c.get(('apprentissage', x), 0) >= N_MIN and c.get(('jugement', x), 0) >= N_MIN]
    return {'etude_possible': bool(ok), 'circuits': ok}


def main(argv):
    import elo as E
    import feuilles as FE
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    vus = collecter(racine)
    par_an = collections.Counter((d[:4], s) for d, s in vus)
    idx = index_classes(vus, E.cle)
    M = FE.charger(racine, archive=True)
    c = compter(M, idx, E.cle)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': ("étude lancée seulement si, sur un même circuit, 1 000 matchs au moins avec un joueur classé ITA dans les "
                     "365 jours d'avant en 01/07/2023 → 31/12/2024 ET en 01/01/2025 → 30/06/2026 ; nos feuilles seules "
                     "(fixée le 30/11/2026, avant la sonde)"),
           'matchs_lus': len(M),
           'classements_lus': len(vus), 'classements_par_an': {f'{a} {s}': n for (a, s), n in sorted(par_an.items())},
           'joueurs_classes': {s: len(idx[s]) for s in idx},
           'matchs_concernes': {f'{p} {x}': n for (p, x), n in sorted(c.items())}, **verdict(c)}
    with open(os.path.join(racine, SORTIE), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
