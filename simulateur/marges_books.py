#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
marges_books.py — LA MARGE DES BOOKMAKERS, SEMAINE PAR SEMAINE (05/12/2026, paquet 715, Lucas : « l'évolution des
marges sur les cotes de Winamax ; j'ai l'impression qu'elles ont augmenté en fin d'année »).

Marge d'un match = 1/cote home + 1/cote away − 1, à l'OUVERTURE (première cote relevée) et à la CLÔTURE (dernière
cote avant le début), vainqueur du match, depuis nos courbes (parts/hist_book_*, toutes les partitions restaurées).
Par semaine ISO, par book (Winamax et les books français, Pinnacle pour référence) et par circuit : nombre de
matchs, marge moyenne et médiane. Une semaine de moins de N_MIN matchs n'est pas commentée.
PRIVÉ : Telegram privé seulement ; le journal GitHub (public) n'affiche que des nombres de matchs. Rien n'est commité.
Usage : python simulateur/marges_books.py [racine] [--telegram]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os
import statistics as st
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
BOOKS = ('winamax.fr', 'unibet.fr', 'pmu', 'bet365.fr', 'pinnacle')
N_MIN = 20


def circuit(t):
    t = str(t or '')
    return 'CH' if 'Challenger' in t else 'WTA' if ('WTA' in t or 'Women' in t) else 'ITF' if 'ITF' in t else 'ATP'


def marges(r):
    """(ouverture, clôture) ou None."""
    ct = str(r.get('commence_time') or '')[:19]
    def bout(c, dernier):
        pts = [q for q in c or [] if q and len(q) > 1 and q[1] and float(q[1]) > 1 and str(q[0])[:19] < ct]
        return float(pts[-1 if dernier else 0][1]) if pts else None
    h0, a0 = bout(r.get('home_curve'), False), bout(r.get('away_curve'), False)
    h1, a1 = bout(r.get('home_curve'), True), bout(r.get('away_curve'), True)
    if not (h1 and a1):
        return None
    return ((1 / h0 + 1 / a0 - 1) if h0 and a0 else None), 1 / h1 + 1 / a1 - 1


def calculer(racine='.'):
    acc, vus = collections.defaultdict(lambda: ([], [])), set()
    fichiers = sorted(glob.glob(os.path.join(racine, 'parts', 'hist_book_*')))
    for p in fichiers:
        if p.endswith('.gz') and os.path.exists(p[:-3]):
            continue
        try:
            f = gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')
            with f:
                for l in f:
                    if not any(f'"book": "{b}"' in l for b in BOOKS):
                        continue
                    try:
                        r = json.loads(l)
                    except ValueError:
                        continue
                    b = r.get('book')
                    if b not in BOOKS or (r.get('uid'), b) in vus:
                        continue
                    vus.add((r.get('uid'), b))
                    m = marges(r)
                    if not m or not (0 <= m[1] < 0.5):
                        continue
                    d = dt.date.fromisoformat(str(r.get('commence_time'))[:10])
                    y, w, _ = d.isocalendar()
                    o, c = acc[(f'{y}-S{w:02d}', b, circuit(r.get('tournament')))]
                    c.append(m[1])
                    if m[0] is not None and 0 <= m[0] < 0.5:
                        o.append(m[0])
        except (OSError, EOFError):
            continue
    out = []
    for (sem, b, c), (o, cl) in sorted(acc.items()):
        out.append({'semaine': sem, 'book': b, 'circuit': c, 'n': len(cl),
                    'cloture_moy': round(100 * st.mean(cl), 2), 'cloture_med': round(100 * st.median(cl), 2),
                    'ouverture_moy': round(100 * st.mean(o), 2) if o else None})
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'partitions': len(fichiers),
            'lignes': out}


def message(doc, book='winamax.fr'):
    L = ['<b>📉 Marges des books, semaine par semaine (privé)</b>',
         f'<i>Marge = 1/cote1 + 1/cote2 − 1, vainqueur du match. Semaines d\'au moins {N_MIN} matchs.</i>']
    for b in (book, 'pinnacle'):
        for c in ('ATP', 'WTA', 'CH'):
            Lg = [x for x in doc['lignes'] if x['book'] == b and x['circuit'] == c and x['n'] >= N_MIN]
            if not Lg:
                continue
            L.append(f"\n<b>{b} · {c}</b> — semaine : clôture (ouverture) · matchs")
            L += [f"{x['semaine']} : {x['cloture_moy']:.1f} % ({format(x['ouverture_moy'], '.1f') if x['ouverture_moy'] is not None else '—'} %) · {x['n']}"
                  for x in Lg]
    autres = collections.defaultdict(list)
    for x in doc['lignes']:
        if x['book'] not in (book, 'pinnacle'):
            autres[x['book']].append(x)
    for b, Lg in autres.items():
        n = sum(x['n'] for x in Lg)
        if n >= N_MIN:
            moy = sum(x['cloture_moy'] * x['n'] for x in Lg) / n
            L.append(f"\n{b} : marge moyenne à la clôture {moy:.1f} % sur {n} matchs")
    return '\n'.join(L)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    racine = args[0] if args else '.'
    doc = calculer(racine)
    print(f"Marges : {doc['partitions']} partitions, {sum(x['n'] for x in doc['lignes'])} relevés (book × match).")
    if '--telegram' in argv and os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'):
        import telegram_envoi as TE
        if TE.envoyer(message(doc), html=True):
            print('Marges : envoyées sur le Telegram privé.')
    import telegram_envoi as TE_
    if not TE_.journal_public():
        print(message(doc))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
