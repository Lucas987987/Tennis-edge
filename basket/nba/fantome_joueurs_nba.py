#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/fantome_joueurs_nba.py — paquet 1154 (29/12/2026, Lucas : « Lance tout »). LE FANTÔME DES JOUEURS NBA.

But : vérifier sur les VRAIS matchs de la saison ce que la fiche joueur annonce. Quand le site dit « 8 fois sur 10 :
1,7 – 8,6 », le réel tombe-t-il vraiment dedans 8 fois sur 10 ? Et la table « au moins N » dit-elle vrai ? Ça ne change
pas l'algo : ça repère le prochain défaut et donne un chiffre honnête. 100 % privé : coffre R2 (prive/nba/…) seulement ;
le journal GitHub Actions est PUBLIC, il ne reçoit que des NOMBRES d'ensemble (jamais un joueur, jamais un match).

RÈGLE ÉCRITE AVANT LE CODE (29/12/2026 — elle ne change plus)
=============================================================
  1. MOMENT : chaque match NBA à venir est figé UNE SEULE FOIS, au même moment que le radar (1043) : premier passage où le
     document des prévisions (site/algo/nba.json) a moins de 3 heures, où le match n'a pas commencé, et où sa projection
     tient compte du rapport des blessures, ou, à défaut, à moins de 90 minutes du début.
  2. CE QUI EST FIGÉ, pour chaque joueur dont la valeur vient de l'algo (pas la moyenne de saison) : points, rebonds,
     passes, tirs à 3 points réussis, points + rebonds + passes — la valeur centrale, la fourchette « 8 fois sur 10 », la
     fourchette « 1 fois sur 2 » si elle est affichée, et la table « au moins N » pour N = arrondi(centre) − 2 …
     arrondi(centre) + 2 (N ≥ 1), lue comme la page. Une ligne figée n'est jamais modifiée.
  3. JUGÉ sur la feuille du match : seulement les joueurs qui ont joué (au moins 1 minute). Fourchette : réussie si le
     réel est entre ses bornes, bornes comprises. Match sans feuille 12 jours après : écarté (compté).
  4. BILAN par statistique, sur la saison en cours : n ; dans la fourchette 8/10 et 1/2 ; au-dessus / au-dessous du
     centre ; erreur absolue moyenne ; tables : tranches de 10 points du % annoncé, calibration moyenne et pire tranche
     d'au moins 50 cas. RIEN n'est conclu avant 300 joueurs jugés pour une statistique. À partir de 300 : « écart net »
     si la part dans la fourchette 8/10 s'écarte de 80 de plus de 2 erreurs types (même chose pour 1/2 autour de 50, et
     pour une tranche de table de 50 cas ou plus de plus de 2 erreurs types) ; sinon « conforme ». Un écart net ne
     change rien tout seul : il ouvre une étude, avec sa propre règle écrite avant.

AJOUT 1176 (29/12/2026, écrit avant le code ; le reste ne change pas) : la page lit désormais le % « au moins N » propre au
joueur (j.t, études 1168-1175) quand il existe : la table figée suit la page (« lue comme la page », point 2) et chaque
ligne figée note sa source (6e élément : 'joueur' ou 'table'). Statistiques ajoutées : tirs à 2 points réussis et rebonds
défensifs. Le bilan donne en plus, par statistique, la calibration des seuls % propres au joueur (même règle : rien avant
300, pire tranche d'au moins 50 cas).
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
for d in (ICI, os.path.join(ICI, '..')):
    if d not in sys.path:
        sys.path.insert(0, d)
import radar_reperes_nba as R  # noqa: E402

PAQUET = 1154
STATS = ('points', 'rebonds', 'passes', 't3_reussis', 'pts_reb_pas', 't2_reussis', 'rebonds_def')
PREFIXE = 'prive/nba/fantome_joueurs/'
CLE_BILAN = 'prive/nba/fantome_joueurs_bilan.json'
JOURS_MAX = 12
CONCLURE = 300
TRANCHE_MIN = 50


def cle_mois(debut):
    return f"{PREFIXE}{str(debut)[:7]}.json"


def ligne_du_joueur(j, Q, stat):
    """[centre, bas80, haut80, bas50|None, haut50|None, [[N, p], …]] ou None."""
    x = ((j.get('c') or {}) if stat == 'pts_reb_pas' else (j.get('s') or {})).get(stat)
    if not (isinstance(x, (list, tuple)) and len(x) >= 4 and all(R._nombre(v) for v in x[:4]) and x[3] == 1):
        return None
    c = float(x[0])
    b50, h50 = (float(x[4]), float(x[5])) if len(x) >= 6 and R._nombre(x[4]) and R._nombre(x[5]) else (None, None)
    T = []
    q = (Q or {}).get(stat)
    tj = (j.get('t') or {}).get(stat)                          # 1176 : le % propre au joueur, comme la page
    for n in range(max(1, round(c) - 2), round(c) + 3):
        p = tj[n - 1] if isinstance(tj, list) and n <= len(tj) and R._nombre(tj[n - 1]) else (R.p_au_moins(q, c, n) if q else None)
        if p is not None:
            T.append([n, round(float(p), 4)])
    return [round(c, 2), float(x[1]), float(x[2]), b50, h50, T, 'joueur' if isinstance(tj, list) else 'table']


def figer(m, Q, quand):
    J = {}
    for camp in ('dom', 'ext'):
        for j in (m.get('joueurs') or {}).get(camp) or []:
            if not j.get('id'):
                continue
            L = {s: v for s in STATS if (v := ligne_du_joueur(j, Q, s)) is not None}
            if L:
                J[j['id']] = L
    return {'debut': m['debut'], 'fige': quand, 'avec_absences': bool(m.get('avec_absences')), 'j': J}


def lire(cf, cle):
    try:
        d = json.loads(cf.get(cle) or b'{}')
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError):
        return {}


def mois_de_saison(maintenant):
    """Les mois de la saison en cours (octobre → juin)."""
    a = maintenant.year if maintenant.month >= 8 else maintenant.year - 1
    return [f'{a}-{m:02d}' for m in (10, 11, 12)] + [f'{a + 1}-{m:02d}' for m in range(1, 7)]


def juger(D, reels, maintenant):
    """Remplit le réel des matchs figés terminés (sur place) ; rend le nombre de matchs jugés ou écartés à ce passage."""
    k = 0
    for mid, f in D.items():
        if f.get('juge') or f.get('ecarte'):
            continue
        F = reels.get(mid)
        if F is not None:
            f['reel'] = {}
            for pid, L in f['j'].items():
                r = F.get(pid)
                mn = R.valeur(r, 'minutes') if r else None
                if not mn or mn < 1:
                    continue
                f['reel'][pid] = {s: R.valeur(r, s) for s in L}
            f['juge'] = maintenant.isoformat(timespec='seconds')
            k += 1
        else:
            d = R._dt(f.get('debut'))
            if d and maintenant - d > dt.timedelta(days=JOURS_MAX):
                f['ecarte'] = True
                k += 1
    return k


def _se(p, n):
    return math.sqrt(max(p * (1 - p), 1e-9) / n)


def bilan(tous):
    """{stat: {...}} sur les matchs jugés."""
    B = {}
    for s in STATS:
        n = in80 = in50 = n50 = dessus = dessous = 0
        err = 0.0
        tr, trj = {}, {}
        for f in tous:
            for pid, rr in (f.get('reel') or {}).items():
                L, v = f['j'].get(pid, {}).get(s), rr.get(s)
                if L is None or v is None:
                    continue
                c, b80, h80, b50, h50, T = L[:6]
                propre = len(L) > 6 and L[6] == 'joueur'
                n += 1
                in80 += int(b80 <= v <= h80)
                if b50 is not None:
                    n50 += 1
                    in50 += int(b50 <= v <= h50)
                dessus += int(v > c)
                dessous += int(v < c)
                err += abs(v - c)
                for N, p in T:
                    t = min(9, int(p * 10))
                    a = tr.setdefault(t, [0, 0.0, 0])
                    a[0] += 1
                    a[1] += p
                    a[2] += int(v >= N)
                    if propre:                                 # 1176 : les seuls % propres au joueur
                        b_ = trj.setdefault(t, [0, 0.0, 0])
                        b_[0] += 1
                        b_[1] += p
                        b_[2] += int(v >= N)
        if not n:
            B[s] = {'n': 0, 'verdict': f'en cours (0/{CONCLURE})'}
            continue
        tranches = [{'tranche': f'{10 * t}-{10 * t + 10}', 'n': a[0], 'annonce': round(100 * a[1] / a[0], 1),
                     'reel': round(100 * a[2] / a[0], 1)} for t, a in sorted(tr.items())]
        nt = sum(t['n'] for t in tranches)
        cal = sum(t['n'] * abs(t['annonce'] - t['reel']) for t in tranches) / nt if nt else 0.0
        grosses = [t for t in tranches if t['n'] >= TRANCHE_MIN]
        pire = max(grosses, key=lambda t: abs(t['annonce'] - t['reel'])) if grosses else None
        ecarts = []
        if n >= CONCLURE:
            if abs(in80 / n - 0.8) > 2 * _se(0.8, n):
                ecarts.append('fourchette 8/10')
            if n50 >= CONCLURE and abs(in50 / n50 - 0.5) > 2 * _se(0.5, n50):
                ecarts.append('fourchette 1/2')
            for t in grosses:
                p = t['annonce'] / 100
                if abs(t['reel'] / 100 - p) > 2 * _se(p, t['n']):
                    ecarts.append(f"table {t['tranche']}")
        verdict = (f'en cours ({n}/{CONCLURE})' if n < CONCLURE
                   else ('écart net : ' + ', '.join(ecarts) if ecarts else 'conforme'))
        B[s] = {'n': n, 'dans_80': in80, 'n_50': n50, 'dans_50': in50, 'au_dessus': dessus, 'au_dessous': dessous,
                'erreur_moyenne': round(err / n, 2), 'tables': tranches, 'calibration_moyenne_pts': round(cal, 2),
                'pire_tranche': pire, 'verdict': verdict}
        tj = [{'tranche': f'{10 * t}-{10 * t + 10}', 'n': a[0], 'annonce': round(100 * a[1] / a[0], 1),
               'reel': round(100 * a[2] / a[0], 1)} for t, a in sorted(trj.items())]
        if tj:
            nj = sum(t['n'] for t in tj)
            gj = [t for t in tj if t['n'] >= TRANCHE_MIN]
            B[s]['tables_joueur'] = {'n': nj, 'tables': tj,
                                     'calibration_moyenne_pts': round(sum(t['n'] * abs(t['annonce'] - t['reel']) for t in tj) / nj, 2),
                                     'pire_tranche': max(gj, key=lambda t: abs(t['annonce'] - t['reel'])) if gj else None}
    return B


def ligne_journal(s, b):
    """Une ligne pour le journal PUBLIC : des nombres d'ensemble seulement (pas de « x,y % »)."""
    if not b.get('n'):
        return f"Fantôme joueurs NBA · {s} : aucun joueur jugé"
    p = b.get('pire_tranche')
    pt = (f"pire tranche {p['tranche']} : annoncé {p['annonce']:.0f}, réel {p['reel']:.0f} sur 100 ({p['n']} cas)" if p
          else f'pas encore de tranche de {TRANCHE_MIN} cas')
    f50 = f" · fourchette 1/2 : {b['dans_50']}/{b['n_50']}" if b.get('n_50') else ''
    return (f"Fantôme joueurs NBA · {s} : {b['n']} joueurs · fourchette 8/10 : {b['dans_80']}/{b['n']}{f50} · "
            f"au-dessus du centre {b['au_dessus']}, au-dessous {b['au_dessous']} · erreur moyenne {b['erreur_moyenne']:.2f} · "
            f"tables : calibration moyenne {b['calibration_moyenne_pts']:.1f} pts, {pt} · {b['verdict']}")


def passage(cf, maintenant=None, journal=print):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    quand = maintenant.isoformat(timespec='seconds')
    doc = R._json(cf, R.CLE_DOC)
    if not doc.get('matchs'):
        journal('Fantôme joueurs NBA : prévisions absentes du coffre, rien fait')
        return 'attente'
    mois = mois_de_saison(maintenant)
    docs = {m: lire(cf, f'{PREFIXE}{m}.json') for m in mois}
    deja = {mid for D in docs.values() for mid in D}
    reels = R.reels(doc)
    change = set()
    nj = 0
    for m, D in docs.items():
        k = juger(D, reels, maintenant)
        if k:
            nj += k
            change.add(m)
    Q = (doc.get('questions_comp') or {}).get(R.COMP) or {}
    nf = 0
    for m in R.a_examiner(doc, maintenant, deja):
        f = figer(m, Q, quand)
        if not f['j']:
            continue
        mo = str(m['debut'])[:7]
        docs.setdefault(mo, {})[m['id']] = f
        change.add(mo)
        nf += 1
    for mo in sorted(change):
        cf.put(f'{PREFIXE}{mo}.json', json.dumps(docs[mo], ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
               content_type='application/json; charset=utf-8')
    tous = [f for D in docs.values() for f in D.values()]
    B = bilan(tous)
    cf.put(CLE_BILAN, json.dumps({'maj': quand, 'paquet': PAQUET, 'bilan': B}, ensure_ascii=False).encode('utf-8'),
           content_type='application/json; charset=utf-8')
    journal(f"Fantôme joueurs NBA : {len(tous)} matchs figés (dont {nf} à ce passage), "
            f"{sum(1 for f in tous if f.get('juge'))} jugés, {sum(1 for f in tous if f.get('ecarte'))} écartés ; "
            f"jugés à ce passage : {nj}")
    for s in STATS:
        journal(ligne_journal(s, B[s]))
    return 'ok'


def main(argv):
    args = argv[1:]
    cf = R.Dossier(args[args.index('--local') + 1]) if '--local' in args else R.PO._coffre()
    if cf is None:
        print('::warning::fantôme des joueurs NBA : coffre R2 indisponible, rien fait')
        return 0
    try:
        passage(cf)
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement
        print(f'::warning::fantôme des joueurs NBA : erreur {type(x).__name__}')
        return 1
    try:                                                       # 1180 : le fantôme du direct, une fois par jour
        import fantome_direct_nba as FD
        FD.passage(cf)
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement
        print(f'::warning::fantôme du direct NBA : erreur {type(x).__name__}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
