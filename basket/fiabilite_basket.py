#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/fiabilite_basket.py — paquet 764 (08/12/2026, Lucas : « un bloc fiabilité sur le bilan »). Décrit, sans rien
régler, la fiabilité du % de victoire du modèle retenu (étude 747, réglages figés dans etude_possessions.json) sur les
saisons JUGÉES 2021-22 → 2025-26 (jamais utilisées pour régler) : par tranche du % du favori, le % annoncé moyen et la
fréquence réelle de victoire du favori ; EuroLeague et EuroCup à part. Ajoute, pour les joueurs, la couverture des
fourchettes « 8 fois sur 10 » (étude 748) et la liste des statistiques dont le % « au moins N » est calibré (étude 758).
Aucune cote. Sortie : basket/fiabilite_basket.json, lue par basket/previsions.py et montrée dans le bilan de /basket.

Usage : python basket/fiabilite_basket.py [dossier brut] [sortie json]
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_possessions as EP  # noqa: E402

SORTIE = os.path.join(ICI, 'fiabilite_basket.json')
TRANCHES = ((50, 60), (60, 70), (70, 80), (80, 90), (90, 101))


def tranches(paires):
    """paires : [(p_favori en %, favori gagnant 0/1)] → [{de, a, n, annonce, reel}] (tranches vides omises)."""
    out = []
    for a, b in TRANCHES:
        L = [(p, y) for p, y in paires if a <= p < b]
        if L:
            out.append({'de': a, 'a': min(b, 100), 'n': len(L), 'annonce': round(sum(p for p, _ in L) / len(L), 1),
                        'reel': round(100 * sum(y for _, y in L) / len(L), 1)})
    return out


def favori(p_dom, pd, pe):
    """(% du favori, 1 si le favori a gagné)."""
    return (p_dom, int(pd > pe)) if p_dom >= 50 else (100 - p_dom, int(pe > pd))


def resume_joueurs():
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        J = json.load(f)['stats']
    try:
        with open(os.path.join(ICI, 'etude_questions.json'), encoding='utf-8') as f:
            Q = json.load(f)
    except (OSError, ValueError):
        Q = {}
    cov = [x.get('couverture_80_pct') for x in J.values() if x.get('couverture_80_pct') is not None]
    calib = {s for s, x in (Q.get('joueurs') or {}).items() if (x.get('fiabilite') or {}).get('calibree')}
    try:                                                  # 764 : + les statistiques calibrées par etude_calibration_stats
        with open(os.path.join(ICI, 'etude_calibration_stats.json'), encoding='utf-8') as f:
            calib |= {s for s, x in (json.load(f).get('stats') or {}).items() if x.get('calibree')}
    except (OSError, ValueError):
        pass
    calib = sorted(calib)
    return {'couverture_min': min(cov) if cov else None, 'couverture_max': max(cov) if cov else None,
            'stats': len(J), 'calibrees': calib}


def main(argv):
    dossier = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    sortie = argv[2] if len(argv) > 2 else SORTIE
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        rc = json.load(f)['candidat']
    M = EP.charger(dossier)
    R = EP.possessions_simulees(M, rc['demi_vie'], rc['reduction'], rc['poids_moyenne'], rc['avantage'])
    par = {'E': [], 'U': []}
    for m, r in zip(M, R):
        if r is None or not EP.dans(m, EP.JUGER) or m['pd'] == m['pe']:
            continue
        p = 100 * EP.pente(r[0], rc['pente'])
        par.setdefault(m['comp'], []).append(favori(p, m['pd'], m['pe']))
    out = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'periode': f'{EP.JUGER[0]}-{EP.JUGER[0] + 1 - 2000:02d} → {EP.JUGER[1]}-{EP.JUGER[1] + 1 - 2000:02d}',
           'equipes': {c: {'n': len(L), 'vainqueurs_pct': round(100 * sum(y for _, y in L) / len(L), 1) if L else None,
                           'tranches': tranches(L)} for c, L in par.items()},
           'joueurs': resume_joueurs()}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for c, x in out['equipes'].items():
        print(c, x['n'], x['vainqueurs_pct'], [(t['de'], t['n'], t['annonce'], t['reel']) for t in x['tranches']], flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
