#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recalage_aces_df_1228.py — paquet 1228 (31/12/2026). DÉCISION DE LUCAS (« il faut l'appliquer »), hors règle d'étude,
signalée comme telle : deux recalages tirés de l'audit 1224 (feuilles annoncées contre réelles, octobre → décembre 2026).
  - Challenger sur terre : aces annoncés 2,615 par joueur et par match, réels 3,034 (+16,0 %, 1 006 lignes, z 4,6, même
    sens avant et après le 15/11) : écart net de l'audit.
  - ATP, toutes surfaces : doubles fautes annoncées 2,475, réelles 1,715 (−30,7 %, z −8,7) sur 288 lignes seulement, sous
    les 300 de l'audit : appliqué quand même par décision de Lucas.
Les réglages 1199 (Challenger κ 1,05 sur les aces) et 1202 (ATP κ 0,95 sur les doubles fautes) n'étaient pas encore en
place sur ces matchs ; le facteur appliqué en plus d'eux est donc réel / annoncé divisé par leur κ, arrondi au centième :
Challenger terre aces × 1,10 (retiré, voir plus bas) ; ATP doubles fautes × 0,73.
CORRECTION DU 31/12/2026 (paquet 1231, avant toute application) : deux tournois Challenger étiquetés « terre » étaient en
réalité sur dur (Charlottesville, en salle ; San Salvador, en extérieur) et Florence, sur terre, était étiquetée « dur ».
Surfaces corrigées, l'écart des aces des Challengers sur terre tombe à +6,8 % (836 lignes, z 1,9 : plus un écart net),
déjà couvert pour l'essentiel par 1199 (κ 1,05) : le recalage Challenger terre est RETIRÉ ; seul reste celui des doubles
fautes ATP.
Mécanique (match_simule.simuler) : le taux d'aces sur 1re balle est multiplié (borné sous la 1re balle gagnée : un ace reste
un point gagné), le taux de double faute est multiplié avec la 2e balle gagnée compensée (ajuster_df de 1202) : le % de
points gagnés au service, donc la victoire, les sets et les jeux, ne bougent pas ; seuls les aces et les doubles fautes
annoncés (feuille et « au moins N ») changent.

JUGEMENT 2 (écrit ici avant, il ne bouge plus) : à partir du 01/04/2027, sur les matchs du 01/01 au 31/03/2027 (fiches
figées au dernier passage contre feuilles réelles, matchs non interrompus), pour chaque recalage : au moins 300 lignes
joueur ET |écart relatif| de la feuille annoncée (recalée) plus petit que celui de la feuille sans recalage (annoncé ÷
facteur) ; sinon il est retiré tout seul.
Sortie du jugement : simulateur/recalage_aces_df_1228_suite.json.
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
PAQUET = 1228
SUITE = os.path.join(ICI, 'recalage_aces_df_1228_suite.json')
RECALAGES = {
    'ATP_doubles_fautes': {'circuit': 'ATP', 'surface': None, 'stat': 'doubles_fautes', 'facteur': 0.73,
                           'audit': {'lignes': 288, 'annonce': 2.475, 'reel': 1.715, 'kappa_deja': 0.95}},
}
DU, AU, LANCER_LE = '2027-01-01', '2027-03-31', dt.date(2027, 4, 1)


def actifs(chemin=None):
    """{nom: recalage} en place (retirés si le jugement 2 a eu lieu et a échoué)."""
    out = dict(RECALAGES)
    try:
        S = json.load(open(chemin or SUITE, encoding='utf-8'))
        if S.get('juge'):
            out = {k: v for k, v in out.items() if k in (S.get('retenus') or [])}
    except (OSError, ValueError):
        pass
    return out


def surface_cle(s):
    s = str(s or '').lower()
    return 'Clay' if 'clay' in s or 'terre' in s else ('Grass' if 'grass' in s else 'Hard')


def facteurs(circuit, surface, A=None):
    """{'aces': x, 'df': y} pour un match (1.0 sans recalage) ; {} si rien ne s'applique."""
    out = {}
    for v in (actifs() if A is None else A).values():
        if v['circuit'] == circuit and (v['surface'] is None or v['surface'] == surface_cle(surface)):
            out['aces' if v['stat'] == 'aces' else 'df'] = v['facteur']
    return out


def etude_suite(juger_, aujourdhui=None):
    import audit_aces_df_tennis as AD
    aujourdhui = aujourdhui or dt.date.today()
    if juger_ and aujourdhui < LANCER_LE:
        raise SystemExit("jugement prévu à partir du 2027-04-01 : rien n'est calculé avant")
    L = [x for x in AD.lignes(RACINE) if DU <= x['jour'] <= AU]
    res = {'paquet': PAQUET, 'juge': bool(juger_), 'jugement_2': {}, 'retenus': []}
    for nom, v in RECALAGES.items():
        X = [x for x in L if x['circuit'] == v['circuit'] and x['stat'] == v['stat']
             and (v['surface'] is None or {'terre': 'Clay'}.get(x['surface'], 'Hard') == v['surface'])]
        n = len(X)
        if not n:
            res['jugement_2'][nom] = {'lignes': 0, 'retenu': False}
            continue
        ma, mr = sum(x['a'] for x in X) / n, sum(x['r'] for x in X) / n
        e1, e0 = abs(mr - ma) / ma, abs(mr - ma / v['facteur']) / (ma / v['facteur'])
        ok = bool(n >= 300 and e1 < e0)
        res['jugement_2'][nom] = {'lignes': n, 'ecart_recale_pct': round(100 * e1, 1), 'ecart_sans_pct': round(100 * e0, 1),
                                  'retenu': ok}
        if ok:
            res['retenus'].append(nom)
    return res


def main(argv):
    if '--juger-suite' in argv[1:]:
        r = etude_suite(True)
        json.dump(r, open(SUITE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f"1228 jugement 2 : retenus {r['retenus'] or 'aucun'}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
