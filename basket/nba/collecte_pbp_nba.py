#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/collecte_pbp_nba.py — paquet 930 (13/12/2026, Lucas : « fais tout » : les projections NBA en direct).

Le direct de l'Europe n'affiche un % « au moins N » que parce qu'il a été VÉRIFIÉ sur le jeu par jeu des saisons passées
(études 807 et 810). Pour la NBA, il faut d'abord ce jeu par jeu : ce script le collecte, rien d'autre. Aucun modèle,
aucun %, rien de public, aucune cote.

Source : ESPN (public, sans clé, la même que basket/nba/collecte_nba.py) : le résumé d'un match
  https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=ID   → « plays ».
Stockage (reprenable), UN FICHIER PAR MOIS pour que le dépôt grossisse peu (un mois fini n'est plus jamais réécrit) :
  basket/nba/brut/pbp/NBA<saison>_<AAAA-MM>.json.gz = {saison, mois, maj, types: {id ESPN: texte}, matchs: {id: {e: {id
  équipe ESPN: code}, j: [[période, chrono « m:ss », code équipe, [ids des joueurs], type (id ESPN), points, score dom,
  score ext(, x, y, valeur du tir — pointsAttempted d'ESPN, à défaut les points marqués : 935/936, seulement pour un
  tir)], …]}}, vides: [ids sans jeu par jeu]}. Seuls les matchs joués déjà présents dans NBA<saison>.json.gz sont
  demandés, de 2021-22 à la saison en cours, du plus récent au plus ancien. Un match n'est marqué « sans jeu par jeu »
  que si ESPN a bien répondu (JSON lisible) sans actions et que le match a plus de 2 jours ; sinon il sera redemandé.
Lecture tolérante : un champ absent donne None (la sonde montre la forme réelle).

Usage : python basket/nba/collecte_pbp_nba.py [--minutes 35] [--de 2021] [--sonde DOSSIER]
"""
import argparse
import gzip
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import collecte_nba as CN  # noqa: E402

PAQUET = 930
DE = 2021


def dossier():
    return os.path.join(CN.BRUT, 'pbp')


def chemin(saison, mois):
    return os.path.join(dossier(), f'NBA{saison}_{mois}.json.gz')


def lire(saison, mois):
    try:
        with gzip.open(chemin(saison, mois), 'rt', encoding='utf-8') as f:
            d = json.load(f)
        for k, v in (('matchs', {}), ('vides', []), ('types', {})):
            d.setdefault(k, v)
        return d
    except (OSError, ValueError):
        return {'saison': saison, 'mois': mois, 'matchs': {}, 'vides': [], 'types': {}}


def ecrire(doc):
    os.makedirs(dossier(), exist_ok=True)
    tmp = chemin(doc['saison'], doc['mois']) + '.tmp'
    with gzip.GzipFile(tmp, 'wb', compresslevel=9, mtime=0) as f:
        f.write(json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'))
    os.replace(tmp, chemin(doc['saison'], doc['mois']))


def _n(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def equipes(j):
    """{id équipe ESPN: code} lu dans header.competitions[0].competitors (à défaut boxscore.teams)."""
    out = {}
    try:
        for c in ((j.get('header') or {}).get('competitions') or [{}])[0].get('competitors') or []:
            t = c.get('team') or {}
            if t.get('id') and t.get('abbreviation'):
                out[str(t['id'])] = t['abbreviation']
    except (AttributeError, IndexError, TypeError):
        pass
    for t in ((j.get('boxscore') or {}).get('teams') or []):
        tt = (t or {}).get('team') or {}
        if tt.get('id') and tt.get('abbreviation'):
            out.setdefault(str(tt['id']), tt['abbreviation'])
    return out


def reduire(j, types=None):
    """Réponse ESPN → {e, j} ; None si pas de jeu par jeu. `types` (dict) reçoit {id du type: texte}."""
    if not isinstance(j, dict):
        return None
    E = equipes(j)
    out = []
    for p in j.get('plays') or []:
        if not isinstance(p, dict):
            continue
        per = (p.get('period') or {}).get('number') if isinstance(p.get('period'), dict) else p.get('period')
        clk = (p.get('clock') or {}).get('displayValue') if isinstance(p.get('clock'), dict) else p.get('clock')
        tid = str(((p.get('team') or {}).get('id')) or '') if isinstance(p.get('team'), dict) else ''
        ids = [str(((a or {}).get('athlete') or {}).get('id')) for a in p.get('participants') or []
               if ((a or {}).get('athlete') or {}).get('id') is not None]
        ty = p.get('type') or {}
        if types is not None and ty.get('id') is not None and ty.get('text'):
            types.setdefault(str(ty['id']), str(ty['text'])[:40])
        e = [_n(per), str(clk or ''), E.get(tid, tid or None), ids, _n(ty.get('id')),
             _n(p.get('scoreValue')) if p.get('scoringPlay') else 0, _n(p.get('homeScore')), _n(p.get('awayScore'))]
        co = p.get('coordinate') if isinstance(p.get('coordinate'), dict) else None
        if p.get('shootingPlay') and co and co.get('x') is not None and co.get('y') is not None:
            va = _n(p.get('pointsAttempted')) or (_n(p.get('scoreValue')) if p.get('scoringPlay') else None)
            e += [co.get('x'), co.get('y'), va]                   # 935 : position du tir ; 936 : sa valeur (2, 3 ; 1 = lancer franc)
        out.append(e)
    return {'e': E, 'j': out} if out else None


def a_demander(saison):
    """[(id, mois « AAAA-MM », date)] des matchs joués, du plus récent au plus ancien."""
    d = CN.lire_saison(saison)
    L = [(k, str(m.get('date') or '')[:7], str(m.get('date') or '')) for k, m in (d.get('matchs') or {}).items()
         if m.get('pd') is not None and not m.get('etoiles') and m.get('date')]
    return sorted(L, key=lambda x: x[2], reverse=True)


def collecter(saisons, fin, get=CN.http, journal=print, aujourd_hui=None):
    import datetime as dt
    lim = ((aujourd_hui or dt.date.today()) - dt.timedelta(days=2)).isoformat()
    total, docs, sales = 0, {}, set()

    def doc_de(s, mois):
        if (s, mois) not in docs:
            docs[(s, mois)] = lire(s, mois)
        return docs[(s, mois)]

    def tout_ecrire():
        for k in sorted(sales):
            docs[k]['maj'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
            ecrire(docs[k])
        sales.clear()
    try:
        for s in saisons:
            n, ecrit = 0, 0
            L = [x for x in a_demander(s) if x[0] not in doc_de(s, x[1])['matchs'] and x[0] not in doc_de(s, x[1])['vides']]
            for g, mois, date in L:
                if time.time() > fin:
                    journal(f'Saison {s} : +{n} (arrêt : temps), RESTE {len(L) - n}')
                    return total + n, False
                try:
                    st, txt = get(f'{CN.BASE}/summary?event={g}')
                except CN.TropDeRequetes:
                    journal(f'Saison {s} : +{n} (arrêt : ESPN demande une pause), RESTE {len(L) - n}')
                    return total + n, False
                D = doc_de(s, mois)
                j = CN.lire_json(st, txt)
                r = reduire(j, D['types'])
                if r is None:
                    if (j is not None or st in (400, 404)) and date[:10] < lim:
                        D['vides'].append(g)                         # réponse lisible sans actions, match ancien
                        sales.add((s, mois))
                else:
                    D['matchs'][g] = r
                    sales.add((s, mois))
                    n += 1
                if n - ecrit >= 50:
                    tout_ecrire()
                    ecrit = n
            journal(f'Saison {s} : +{n}')
            total += n
        return total, True
    finally:
        tout_ecrire()


def sonde(dossier, get=CN.http):
    os.makedirs(dossier, exist_ok=True)
    s = max(int(f[3:7]) for f in os.listdir(CN.BRUT) if f.startswith('NBA') and f.endswith('.json.gz'))
    g = ((a_demander(s) or [[None]])[0])[0]
    if g is None:
        print('Sonde : aucun match joué')
        return 0
    st, txt = get(f'{CN.BASE}/summary?event={g}')
    j = CN.lire_json(st, txt)
    r = reduire(j, {})
    print(f'Sonde match {g} : statut {st} · clés {list(j)[:15] if j else None} · {len(r["j"]) if r else 0} actions · équipes {r and r["e"]}')
    if j:
        with open(os.path.join(dossier, f'pbp_espn_{g}.json'), 'w', encoding='utf-8') as f:
            json.dump({'plays_debut': (j.get('plays') or [])[:40], 'header': j.get('header')}, f, ensure_ascii=False)
    if r:
        print('  premières :', r['j'][:4], '· dernières :', r['j'][-3:])
    return 1 if r else 0


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--minutes', type=float, default=35)
    a.add_argument('--de', type=int, default=DE)
    a.add_argument('--sonde', default='')
    o = a.parse_args(argv)
    if o.sonde:
        return 0 if sonde(o.sonde) else 1
    saisons = sorted({int(f[3:7]) for f in os.listdir(CN.BRUT) if f.startswith('NBA') and f.endswith('.json.gz')
                      and int(f[3:7]) >= o.de}, reverse=True)
    n, fini = collecter(saisons, time.time() + 60 * o.minutes)
    print(f'Jeu par jeu NBA : +{n} matchs' + ('' if fini else ' — RESTE (relancer)'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
