#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_kalshi_volume.py — l'algo est-il plus proche du prix Kalshi sur les matchs où peu d'argent est échangé ?
(30/11/2026, paquet 581, Lucas : « Pars sur A »). ÉTUDE PRIVÉE : rien ne change dans l'algo, qui reste indépendant
des prix ; le détail part au coffre R2 privé (lisible dans le Lab), le journal et le dépôt n'ont que des comptes.

RÈGLE ÉCRITE LE 30/11/2026, AVANT D'AVOIR LU UN SEUL VOLUME — elle ne bouge plus :
  Matchs : ATP, WTA, Challenger jugés en direct (Tennis_Edge_Lab/live/pronostics_resultats.json : % affiché figé avant
    le début, résultat connu, match non interrompu) qui ont un marché Kalshi pour chacun des deux joueurs.
  Prix Kalshi : dernier relevé AVANT l'heure de début (registre Kalshi, sinon notre heure), fourchette ≤ 10 points ;
    p = moyenne du milieu « home gagne » et de 1 − milieu « away gagne » (une seule des deux si l'autre manque).
  Argent échangé : somme des volumes cumulés (contrats) des deux marchés à ce même relevé.
  Périodes : APPRENTISSAGE 22/10/2026 → 20/11/2026 (début des % en direct) ; JUGEMENT 21/11/2026 → jour du calcul.
  Groupes : tiers du volume (faible, moyen, fort), seuils calculés circuit par circuit sur l'apprentissage, appliqués
    tels quels au jugement.
  Mesure : écart de log loss = log loss de l'algo − log loss du prix Kalshi, moyenne par groupe.
  Conclusion « l'algo est relativement meilleur sur les matchs peu échangés » pour un circuit seulement si ce circuit
    a au moins 1 000 matchs dans CHAQUE période ET écart(faible) + 0,001 ≤ écart(fort) sur les DEUX périodes.
    Le contraire (écart(fort) + 0,001 ≤ écart(faible) deux fois) est noté de la même façon. Sinon : pas de conclusion.
  Sans conclusion possible, les chiffres restent au coffre comme observation, sans rien en tirer.

Usage : python scripts/etude_kalshi_volume.py [racine] [--rapatrier] [--jusqu-au AAAA-MM-JJ]
Sorties : simulateur/sonde_kalshi_volume.json (comptes seulement) ; /tmp/etude_kalshi_volume.json (détail, pour le coffre).
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

APPRENTISSAGE = ('2026-10-22', '2026-11-20')
JUGEMENT_DEBUT = '2026-11-21'
MAX_FOURCHETTE = 0.10
N_MIN = 1000
MARGE = 0.001
CIRCUITS = ('ATP', 'WTA', 'CH')
SORTIE_COMPTES = os.path.join('simulateur', 'sonde_kalshi_volume.json')
SORTIE_DETAIL = '/tmp/etude_kalshi_volume.json'


def _iso(s):
    """Horodatage → « AAAA-MM-JJTHH:MM:SS » (UTC, sans fuseau) pour comparer des textes."""
    s = str(s or '').replace(' ', 'T').replace('Z', '')
    if '+' in s[10:]:
        s = s[:10] + s[10:].split('+')[0]
    return (s + ':00:00')[:19] if len(s) >= 16 else None


def partitions(racine):
    """Partitions des relevés Kalshi ; le .jsonl l'emporte sur le .gz du même jour (jamais lus deux fois)."""
    vus = {}
    for p in sorted(glob.glob(os.path.join(racine, 'parts', 'kx_ticks_*.jsonl*'))):
        base = os.path.basename(p).split('.jsonl')[0]
        if base not in vus or p.endswith('.jsonl'):
            vus[base] = p
    return [vus[k] for k in sorted(vus)]


def rapatrier(racine):
    """Relevés Kalshi depuis le début de l'apprentissage, lus au coffre R2 (lecture seule : seuls les fichiers absents
    du disque sont téléchargés, rien n'est réécrit). Sans les secrets : les copies git seules."""
    try:
        import r2_io
        c = r2_io.client(quiet=True)
        if c is None:
            print('  coffre R2 absent : copies git seules')
            return 0
        os.makedirs(os.path.join(racine, 'parts'), exist_ok=True)
        jours = (dt.date.today() - dt.date.fromisoformat(APPRENTISSAGE[0])).days + 1
        rep = r2_io.sync_from_r2(('kx',), parts_dir=os.path.join(racine, 'parts'), days=jours, only_missing=True, r2=c)
        n = sum(1 for v in rep.values() if v == 'telecharge')
        print(f'  {n} partition(s) rapatriée(s) du coffre')
        return n
    except Exception as e:  # noqa: BLE001
        print(f'  rapatriement impossible ({type(e).__name__}) : copies git seules')
        return 0


def debuts(racine, resultats):
    """{uid: heure de début} : registre Kalshi, sinon notre heure."""
    out = {m['uid']: _iso(m.get('debut')) for m in resultats if m.get('uid')}
    try:
        import market_registry as MR
        for m in MR.load('kalshi', racine):
            if m.get('local_uid') in out and m.get('commence'):
                out[m['local_uid']] = _iso(m['commence']) or out[m['local_uid']]
    except Exception as e:  # noqa: BLE001
        print(f"  registre Kalshi illisible ({type(e).__name__}) : heures du site")
    return out


def avant_debut(fichiers, debut):
    """{uid: {side: (ts, mid, fourchette, volume)}} : dernier relevé avant le début, pour les uid de `debut`."""
    out = collections.defaultdict(dict)
    for p in fichiers:
        try:
            f = gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')
        except OSError:
            continue
        with f:
            for l in f:
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                uid, side, ts = r.get('local_uid'), r.get('local_side'), _iso(r.get('ts'))
                d0 = debut.get(uid)
                if not d0 or side not in ('home', 'away') or not ts or ts >= d0:
                    continue
                if r.get('status') not in (None, 'active', 'open'):
                    continue
                prev = out[uid].get(side)
                if prev is None or ts > prev[0]:
                    out[uid][side] = (ts, r.get('mid'), r.get('spread'), r.get('volume'))
    return out


def prix_et_volume(cotes):
    """(p home, volume) depuis les derniers relevés des deux marchés, ou None."""
    ps, vol, n_vol = [], 0, 0
    for side, (ts, mid, sp, v) in cotes.items():
        try:
            mid = float(mid)
            sp = float(sp) if sp is not None else None
        except (TypeError, ValueError):
            continue
        if not 0 < mid < 1 or (sp is not None and sp > MAX_FOURCHETTE):
            continue
        ps.append(mid if side == 'home' else 1 - mid)
        if isinstance(v, (int, float)):
            vol += v
            n_vol += 1
    if not ps or not n_vol:
        return None
    return sum(ps) / len(ps), vol


def ll(p, y):
    q = min(max(p if y else 1 - p, 1e-6), 1 - 1e-6)
    return -math.log(q)


def periode(jour, fin):
    if APPRENTISSAGE[0] <= jour <= APPRENTISSAGE[1]:
        return 'apprentissage'
    if JUGEMENT_DEBUT <= jour <= fin:
        return 'jugement'
    return None


def tiers(vols):
    v = sorted(vols)
    if len(v) < 3:
        return None
    return v[len(v) // 3], v[2 * len(v) // 3]


def groupe(vol, seuils):
    return 'faible' if vol < seuils[0] else 'moyen' if vol < seuils[1] else 'fort'


def etudier(lignes, fin):
    """lignes : [{jour, circuit, p_algo, p_kalshi, volume, y}] → détail par circuit et verdict."""
    out = {}
    for c in CIRCUITS:
        L = [x for x in lignes if x['circuit'] == c]
        app = [x for x in L if periode(x['jour'], fin) == 'apprentissage']
        jug = [x for x in L if periode(x['jour'], fin) == 'jugement']
        s = tiers([x['volume'] for x in app])
        d = {'matchs': {'apprentissage': len(app), 'jugement': len(jug)}, 'seuils_volume': list(s) if s else None}
        if s:
            for nom, P in (('apprentissage', app), ('jugement', jug)):
                g = collections.defaultdict(list)
                for x in P:
                    g[groupe(x['volume'], s)].append(ll(x['p_algo'], x['y']) - ll(x['p_kalshi'], x['y']))
                d[nom] = {k: {'n': len(v), 'ecart_log_loss': round(sum(v) / len(v), 4)} for k, v in g.items() if v}
        ok = d['matchs']['apprentissage'] >= N_MIN and d['matchs']['jugement'] >= N_MIN
        verdict = 'pas_de_conclusion'
        if ok and all(k in (d.get(n) or {}) for n in ('apprentissage', 'jugement') for k in ('faible', 'fort')):
            e = [(d[n]['faible']['ecart_log_loss'], d[n]['fort']['ecart_log_loss']) for n in ('apprentissage', 'jugement')]
            if all(f + MARGE <= h for f, h in e):
                verdict = 'algo_relativement_meilleur_sur_les_matchs_peu_echanges'
            elif all(h + MARGE <= f for f, h in e):
                verdict = 'algo_relativement_meilleur_sur_les_matchs_tres_echanges'
        d['conclusion_possible'], d['verdict'] = ok, verdict
        out[c] = d
    return out


def main(argv):
    args = [a for i, a in enumerate(argv[1:], 1) if not a.startswith('--') and argv[i - 1] != '--jusqu-au']
    racine = args[0] if args else os.path.join(ICI, '..')
    fin = dt.date.today().isoformat()
    if '--jusqu-au' in argv:
        fin = argv[argv.index('--jusqu-au') + 1]
    if '--rapatrier' in argv:
        rapatrier(racine)
    with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
        R = [m for m in json.load(f).get('matchs') or []
             if m.get('circuit') in CIRCUITS and isinstance(m.get('p_affiche'), (int, float))
             and (m.get('reel') or {}).get('gagnant') in ('home', 'away') and not (m.get('reel') or {}).get('interrompu')]
    debut = debuts(racine, R)
    fichiers = partitions(racine)
    cotes = avant_debut(fichiers, debut)
    lignes, manque = [], collections.Counter()
    for m in R:
        jour = str(m.get('debut'))[:10]
        if not periode(jour, fin):
            manque['hors_periodes'] += 1
            continue
        pv = prix_et_volume(cotes.get(m['uid']) or {})
        if not pv:
            manque['sans_prix_avant_le_debut'] += 1
            continue
        lignes.append({'jour': jour, 'circuit': m['circuit'], 'p_algo': m['p_affiche'], 'p_kalshi': pv[0],
                       'volume': pv[1], 'y': int(m['reel']['gagnant'] == 'home')})
    detail = etudier(lignes, fin)
    comptes = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'jusqu_au': fin,
               'partitions_lues': len(fichiers), 'matchs_juges': len(R), 'ecartes': dict(manque),
               'par_circuit': {c: {**d['matchs'], 'conclusion_possible': d['conclusion_possible']} for c, d in detail.items()}}
    with open(os.path.join(racine, SORTIE_COMPTES), 'w', encoding='utf-8') as f:
        json.dump(comptes, f, ensure_ascii=False, indent=1)
    with open(SORTIE_DETAIL, 'w', encoding='utf-8') as f:
        json.dump({**comptes, 'regle': __doc__.split('RÈGLE ÉCRITE')[1].split('Usage')[0].strip(), 'detail': detail},
                  f, ensure_ascii=False, indent=1)
    print(json.dumps(comptes, ensure_ascii=False, indent=1))      # des comptes seulement
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
