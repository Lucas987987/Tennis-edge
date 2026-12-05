#!/usr/bin/env python3
"""sonde_historique_classements.py — 05/12/2026 (paquet 711, Lucas : « un trou du 8 juin au 23 octobre ? »).

LE TROU : l'archive Sackmann s'arrête au classement du 8 juin 2026 ; notre photo quotidienne (classements_tennisapi.py,
top 500 de chaque circuit) n'a commencé que le 23 octobre. Entre les deux, le classement d'un joueur à la date d'un
match est celui du 8 juin. Au-delà du 500e rang, il l'est encore aujourd'hui.
LA QUESTION : TennisApi peut-il donner un classement PASSÉ (à une date, ou l'historique d'un joueur) ?
LECTURE SEULE, 12 requêtes au plus, rien n'est écrit. Le journal n'affiche que des codes, des nombres et des noms de
champs (jamais de clé).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feuilles_match as FM  # noqa: E402
import classements_tennisapi as CT  # noqa: E402

SINNER = 206570          # identifiant TennisApi d'un joueur du top 10 (fiche connue)
ESSAIS = ('/api/tennis/rankings/atp/2026-08-03', '/api/tennis/rankings/atp?date=2026-08-03',
          '/api/tennis/rankings/atp/history', '/api/tennis/rankings/type/5/2026-08-03',
          f'/api/tennis/team/{SINNER}/rankings', f'/api/tennis/team/{SINNER}/rankings/history',
          f'/api/tennis/team/{SINNER}/ranking-history', f'/api/tennis/player/{SINNER}/ranking-history',
          f'/api/tennis/team/{SINNER}/rankings/type/5', f'/api/tennis/team/{SINNER}/events/last/0')


def resume(doc):
    if isinstance(doc, list):
        return f'liste de {len(doc)}'
    if not isinstance(doc, dict):
        return type(doc).__name__
    out = []
    for k, v in list(doc.items())[:8]:
        out.append(f'{k}:{len(v)}' if isinstance(v, (list, dict)) else k)
    return ', '.join(out)


def main():
    c = FM.Client(os.environ['RAPIDAPI_KEY'], budget=12, reserve=500, pause=0.5)
    for p in ESSAIS:
        code, doc = c.get(p)
        cl = CT.lire_classement(doc) if code == 200 else {}
        dates = sorted({str(x.get(k)) for x in (doc or {}).get('rankings', []) if isinstance(x, dict)
                        for k in ('updatedAtTimestamp', 'date', 'week') if x.get(k)})[:3] if isinstance(doc, dict) else []
        print(f"{code} {p} : {len(cl)} joueurs lus · {resume(doc)}" + (f" · dates {dates}" if dates else ''))
    print('requêtes', c.n, 'quota restant', c.restant)
    return 0


if __name__ == '__main__':
    sys.exit(main())
