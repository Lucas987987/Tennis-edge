"""786 : collecte du « jeu par jeu » EuroLeague et EuroCup (live.euroleague.net/api/PlayByPlay), pour vérifier plus
tard sur des matchs passés l'estimation « au moins N » EN DIRECT (aujourd'hui marquée « en test » sur la page) : avec le
jeu par jeu, on connaît ce qu'avait chaque joueur à chaque instant du match.

Même politesse que basket/collecte.py (une requête toutes les 0,35 s, 2 nouvelles tentatives au plus), reprenable :
basket/brut/pbp_<saison>.json.gz = {saison, maj, complet, matchs: {gamecode: [événements réduits]}}. Seuls les matchs
joués présents dans basket/brut/<saison>.json.gz sont demandés. Saisons 2021-22 → en cours par défaut.
Événement réduit : [quart (1-4, 5 = prolongation), chrono restant « mm:ss », équipe, joueur, type, points A, points B].
Aucune clé, aucune cote ; rien de public.

Usage : python basket/collecte_pbp.py [--sonde DOSSIER] [--minutes 300] [--de 2021] [--a 2026]
"""
import argparse
import gzip
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte as CO  # noqa: E402

URL_PBP = 'https://live.euroleague.net/api/PlayByPlay?gamecode={g}&seasoncode={s}'
QUARTS = (('FirstQuarter', 1), ('SecondQuarter', 2), ('ThirdQuarter', 3), ('ForthQuarter', 4), ('FourthQuarter', 4), ('ExtraTime', 5))


def chemin(saison):
    return os.path.join(CO.BRUT, f'pbp_{saison}.json.gz')


def lire(saison):
    try:
        with gzip.open(chemin(saison), 'rt', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'saison': saison, 'matchs': {}, 'complet': False}


def ecrire(doc):
    os.makedirs(CO.BRUT, exist_ok=True)
    tmp = chemin(doc['saison']) + '.tmp'
    with gzip.open(tmp, 'wt', encoding='utf-8', compresslevel=9) as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, chemin(doc['saison']))


def _n(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def reduire(j):
    """Réponse PlayByPlay → [[quart, chrono, équipe, joueur, type, points A, points B], …] ; None si illisible/vide."""
    if not isinstance(j, dict):
        return None
    out = []
    for cle, q in QUARTS:
        for e in j.get(cle) or []:
            if not isinstance(e, dict):
                continue
            out.append([q, str(e.get('MARKERTIME') or '').strip(), str(e.get('CODETEAM') or '').strip(),
                        str(e.get('PLAYER_ID') or '').strip(), str(e.get('PLAYTYPE') or '').strip(),
                        _n(e.get('POINTS_A')), _n(e.get('POINTS_B'))])
    return out or None


def a_demander(saison):
    """Numéros des matchs joués de la saison (d'après la collecte des feuilles)."""
    d = CO.lire_saison(saison)
    return [n for n in (CO.numero(g) for g in d.get('resultats') or [] if CO.joue(g)) if n and str(n) in (d.get('feuilles') or {})]


def collecter(saison, en_cours, fin, get=CO.http, journal=print):
    doc = lire(saison)
    if doc.get('complet') and not en_cours:
        return 0, 'déjà complète'
    nums = a_demander(saison)
    n, vides = 0, 0
    for g in nums:
        if str(g) in doc['matchs']:
            continue
        if time.time() > fin:
            ecrire(doc)
            return n, 'arrêt (temps)'
        code, txt = get(URL_PBP.format(g=g, s=saison))
        j = CO.feuille_valide(txt) if code == 200 else None
        ev = reduire(j)
        if ev is None:
            vides += 1
            if vides <= 3:
                journal(f'  {saison} match {g} : rien de lisible ({code})')
            continue
        doc['matchs'][str(g)] = ev
        n += 1
        if n % 50 == 0:
            ecrire(doc)
    if en_cours and n == 0 and os.path.exists(chemin(saison)):
        # 1067 (17/12/2026) : la saison en cours passe désormais chaque jour (basket_quotidien.yml) ; sans match nouveau, le
        # fichier n'est pas réécrit (le dépôt ne grossit pas pour rien)
        return 0, f'{len(doc["matchs"])}/{len(nums)} matchs, rien de nouveau' + (f', {vides} illisibles' if vides else '')
    doc['complet'] = not en_cours and all(str(g) in doc['matchs'] for g in nums)
    doc['maj'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    ecrire(doc)
    return n, f'{len(doc["matchs"])}/{len(nums)} matchs' + (f', {vides} illisibles' if vides else '')


def sonde(dossier):
    """Un match par compétition (dernière saison complète) : forme de la réponse et réduction, dans DOSSIER."""
    os.makedirs(dossier, exist_ok=True)
    an = CO.saison_en_cours() - 1
    ok = 0
    for c in CO.COMPETITIONS:
        s = f'{c}{an}'
        nums = a_demander(s) or [1]
        code, txt = CO.http(URL_PBP.format(g=nums[0], s=s))
        j = CO.feuille_valide(txt)
        ev = reduire(j)
        print(f'{s} match {nums[0]} : statut {code} · clés {list(j)[:12] if j else None} · {len(ev) if ev else 0} événements')
        if j:
            print('  forme :', json.dumps(CO.forme(j), ensure_ascii=False)[:1500])
            with open(os.path.join(dossier, f'pbp_{s}_{nums[0]}.json'), 'w', encoding='utf-8') as f:
                f.write(txt[:400000])
        if ev:
            ok += 1
            print('  premiers :', ev[:3], '· derniers :', ev[-2:])
    return ok


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--sonde', default='')
    a.add_argument('--minutes', type=float, default=300)
    a.add_argument('--de', type=int, default=2021)
    a.add_argument('--a', type=int, default=None)
    o = a.parse_args(argv)
    if o.sonde:
        return 0 if sonde(o.sonde) else 2
    courant = CO.saison_en_cours()
    fin = time.time() + 60 * o.minutes
    total = 0
    for an in range(o.de, (o.a or courant) + 1):
        for c in CO.COMPETITIONS:
            n, etat = collecter(f'{c}{an}', an == courant, fin)
            total += n
            print(f'{c}{an} : +{n} · {etat}', flush=True)
            if time.time() > fin:
                print(f'Arrêt au bout de {o.minutes:g} min : {total} nouveaux matchs. Relancer pour continuer.')
                return 0
    print(f'Collecte jeu par jeu terminée : {total} nouveaux matchs.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
