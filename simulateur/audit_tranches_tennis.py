#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_tranches_tennis.py — paquet 1211 (30/12/2026, Lucas : « lance tout »). AUDIT PAR TRANCHES du % de victoire au
tennis. La méthode qui a trouvé les gros défauts du basket (joueurs à moins de 10 minutes, nouveaux dans l'équipe) : un %
juste EN MOYENNE peut être faux pour une partie des matchs. Descriptif : rien ne change ; un écart net ouvre une étude avec
sa propre règle.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
% audité : le % de l'Elo de production avec sa pente par format (comme les études 243 / 1187 / 1199 : elo.de_production,
mis à jour après chaque match, pente_du_match), la part principale du % publié. Matchs : archive Sackmann ATP, WTA et
Challenger, score complet, sans abandon, deux joueurs à au moins 10 matchs d'Elo. Vu du FAVORI de l'Elo.
Tranches (connues avant le match) : circuit × surface ; niveau du tournoi ; tour (qualifications, premiers tours, 8e et
quarts, demies et finale) ; format (meilleur des 3 ou des 5) ; force du favori (50-60, 60-70, 70-80, 80-90, 90-100 %) ;
mains (gaucher contre droitier, selon qui est favori) ; statut d'entrée du favori ou de l'outsider (qualifié, invité,
repêché).
Mesure par (tranche) sur 2023 → juin 2026 : matchs, % annoncé moyen du favori, % réel, écart en points, z ; même mesure sur
2019-2022. ÉCART NET si, sur 2023-2026, au moins 300 matchs ET |écart| ≥ 2 points ET |z| ≥ 3 ET, sur 2019-2022, un écart de
même signe d'au moins 1 point.
Sortie : simulateur/audit_tranches_tennis.json.
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 1211
DEBUT, COUPURE, FIN = dt.date(2019, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1)
SORTIE = os.path.join(ICI, 'audit_tranches_tennis.json')


def lignes(archive, racine):
    import donnees as DN
    import elo as E
    import etude_outsiders as EO
    import etude_signaux_reappris as ER
    fmt, gc = ER.pentes_en_place(racine)
    M = DN.charger(archive, 2012)
    M.sort(key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    k = E.cle
    el, bas = E.de_production(racine)
    out = []
    for m in M:
        g, p = k(m.get('nom_g')), k(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m['surface'], m['date']
        if bas and c in ('CH', 'ITF'):
            el.presenter(g, bas)
            el.presenter(p, bas)
        if (c in ('ATP', 'WTA', 'CH') and DEBUT <= d < FIN and m.get('complet') and not m.get('abandon')
                and el.matchs(g) >= 10 and el.matchs(p) >= 10):
            pg = EO._sg(ER.pente_du_match(m, fmt, gc) * EO._lg(el.proba(g, p, s)))
            fav_g = pg >= 0.5
            out.append({'d': d.isoformat(), 'c': c, 's': s, 'niv': m.get('niveau') or '?', 'tour': int(m.get('tour') or 6),
                        'bo': int(m.get('bo') or 3), 'p': max(pg, 1 - pg), 'y': int(fav_g),
                        'main_f': (m.get('main_g') if fav_g else m.get('main_p')) or '?',
                        'main_o': (m.get('main_p') if fav_g else m.get('main_g')) or '?',
                        'ent_f': (m.get('entree_g') if fav_g else m.get('entree_p')) or '',
                        'ent_o': (m.get('entree_p') if fav_g else m.get('entree_g')) or ''})
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return out


def tranches(r):
    t = {'circuit_surface': f"{r['c']}_{r['s']}", 'niveau': f"{r['c']}_{r['niv']}", 'format': f"bo{r['bo']}"}
    tr = r['tour']
    t['tour'] = 'qualifs' if tr <= 1 else ('premiers_tours' if tr <= 4 else ('8e_quarts' if tr <= 6 else 'demies_finale'))
    t['tour'] = f"{r['c']}_{t['tour']}"
    t['force_favori'] = f"{r['c']}_{min(90, int(r['p'] * 100) // 10 * 10)}"
    mains = {'L': 'gaucher', 'R': 'droitier'}
    t['mains'] = f"{r['c']}_fav_{mains.get(r['main_f'], '?')}_contre_{mains.get(r['main_o'], '?')}"
    ent = {'Q': 'qualifie', 'WC': 'invite', 'LL': 'repeche'}
    t['entree_favori'] = f"{r['c']}_{ent.get(str(r['ent_f']).upper(), 'direct')}"
    t['entree_outsider'] = f"{r['c']}_{ent.get(str(r['ent_o']).upper(), 'direct')}"
    return t


def mesurer(R):
    n = len(R)
    if not n:
        return None
    pa = sum(r['p'] for r in R) / n
    re_ = sum(r['y'] for r in R) / n
    var = sum(r['p'] * (1 - r['p']) for r in R)
    z = (sum(r['y'] for r in R) - sum(r['p'] for r in R)) / math.sqrt(var) if var > 0 else 0.0
    return {'matchs': n, 'annonce_pct': round(100 * pa, 2), 'reel_pct': round(100 * re_, 2),
            'ecart_pts': round(100 * (re_ - pa), 2), 'z': round(z, 1)}


def audit(rows):
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'matchs': len(rows),
           'tranches': {}, 'ecarts_nets': []}
    groupes = {}
    for r in rows:
        per = 'juge' if r['d'] >= COUPURE.isoformat() else 'avant'
        for fam, v in tranches(r).items():
            groupes.setdefault((fam, v), {'juge': [], 'avant': []})[per].append(r)
    for (fam, v), G in sorted(groupes.items()):
        mj, ma = mesurer(G['juge']), mesurer(G['avant'])
        x = {'2023_2026': mj, '2019_2022': ma}
        net = bool(mj and mj['matchs'] >= 300 and abs(mj['ecart_pts']) >= 2 and abs(mj['z']) >= 3 and ma
                   and ma['ecart_pts'] * mj['ecart_pts'] > 0 and abs(ma['ecart_pts']) >= 1)
        x['ecart_net'] = net
        res['tranches'].setdefault(fam, {})[v] = x
        if net:
            res['ecarts_nets'].append({'tranche': fam, 'valeur': v, **mj, 'avant_ecart_pts': ma['ecart_pts']})
    return res


def main(argv):
    archive, racine = argv[1], argv[2]
    rows = lignes(archive, racine)
    res = audit(rows)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"1211 : {len(rows)} matchs, {len(res['ecarts_nets'])} écarts nets")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
