#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_itf_points.py — LE POINT PAR POINT ITF AIDE-T-IL À PRÉVOIR LE CHALLENGER ? (06/12/2026, paquet 722, Lucas :
« Oui fais 1 puis 2 puis 3 »).

POURQUOI. Le paquet 337 a collecté le point par point des matchs ITF hommes des joueurs de Challenger
(historique/itf_points/, décembre 2024 → novembre 2026), parce que beaucoup de joueurs de Challenger jouent surtout des
ITF, dont l'Elo ne connaît que le RÉSULTAT. Aucun script de l'algo ne lit ce dossier ; l'étude promise n'a jamais été
faite. Ce qu'il apporte en plus du résultat : LA MANIÈRE. Un joueur qui gagne ses ITF 6-1 6-2 en dominant les points
n'est pas un joueur qui les gagne 7-6 au 3e set, et l'Elo (victoire / défaite) les voit presque pareils.

L'INDICE, connu avant le match. Pour chaque match ITF hommes relevé point par point (même identifiant TennisApi que le
résultat rejoué par l'Elo), part des points gagnés par le joueur (service + retour) MOINS la part attendue d'après l'Elo
juste avant ce match : attendu = 0,5 + a · (p_elo − 0,5), a = pente apprise au fil de l'eau sur les matchs ITF déjà vus
(moindres carrés cumulés, rien après le match). Pour un joueur au jour J : moyenne de ces écarts sur ses matchs ITF des
365 jours précédents, pondérée par les points, rapprochée de 0 avec K = 300 points fictifs. Il faut au moins
MIN_MATCHS_ITF = 3 matchs ITF relevés dans la fenêtre pour chacun des deux joueurs.
x = indice du vainqueur − indice du perdant (lignes vues du vainqueur ; le sens est appris).

CORRECTION ÉTUDIÉE (Challenger seul : c'est là que jouent les joueurs d'ITF) : z' = z + β·x, z = logit de l'Elo de
production rejoué (archive, puis nos feuilles, résultats ITF hommes compris, comme la production), sans les autres
signaux. Deux variantes fixées ici :
  V1 « tous » : tout match Challenger où les deux joueurs ont l'indice ;
  V2 « peu connus » : V1, seulement quand l'un des deux a moins de 40 matchs dans l'Elo avant ce match.

CONSTAT DU 06/12/2026 (premier passage) : TennisApi n'a AUCUN déroulé point par point pour les ITF de 2025 (relevés
« sans déroulé », champ vide) ; il n'existe que pour décembre 2024 et 2026. Le découpage d'abord écrit (appris sur 2025,
jugé sur 2026) était donc impossible : β appris sur 41 matchs. Ce premier passage a montré, sur 2026, un β réappris
NÉGATIF (le joueur le plus dominant en ITF gagne un peu MOINS souvent que l'Elo ne l'annonce). Ayant vu 2026, on ne
peut plus y juger quoi que ce soit : nouvelle règle, pour des matchs pas encore joués.

RÈGLE RÉÉCRITE LE 06/12/2026, AVANT TOUT MATCH JUGÉ, POUR CHAQUE VARIANTE :
  β appris sur les matchs Challenger de 2026 ; jugé UNE SEULE FOIS sur le 1er semestre 2027 (rien avant 1 000 matchs) ;
  RETENU si ≥ 1 000 matchs jugés, gain de log loss ≥ 0,001 par match, ≥ 2 erreurs types, et même sens sur les deux
  périodes (β réappris sur 2027 de même signe, gain positif sur 2026). Les deux variantes sont deux essais : une seule
  retenue de justesse sera proposée en modèle fantôme avant toute adoption. Rien n'entre dans l'algo par ce paquet.
  Publiés sans décider : couverture (part des matchs Challenger où l'indice existe), Brier, quart des matchs aux écarts
  les plus marqués (annoncé contre réel).
Limite connue : l'indice ne voit que les ITF de 2026 (fenêtres plus courtes en début d'année).

Rapport public : simulateur/rapport_itf_points.json (comptes et moyennes, aucun nom).
Usage : python simulateur/etude_itf_points.py /tmp/sackmann .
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

DOSSIER = os.path.join('historique', 'itf_points')
APPR, JUGE, FIN = dt.date(2026, 1, 1), dt.date(2027, 1, 1), dt.date(2027, 7, 1)
FENETRE_J, K_PTS, MIN_MATCHS_ITF, PEU_CONNU = 365, 300.0, 3, 40
MIN_JUGES, MARGE, MIN_ET = 1000, 0.001, 2.0
VARIANTES = ('V1_tous', 'V2_peu_connus')
SORTIE = os.path.join(ICI, 'rapport_itf_points.json')
PAQUET = 722


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 30.0), -30.0)))


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def parts(r):
    """(part des points gagnés par home, total de points) d'un relevé ITF : depuis les points au service des deux quand
    ils sont là ; sinon depuis le déroulé compact « jeux » ([set, jeu, serveur,
    'HAAH…'] : H = point de home, A = point de away ; jeux décisifs compris — la part totale ne dépend pas du serveur)."""
    s = r.get('service') or {}
    h, a = s.get('home') or [None, None], s.get('away') or [None, None]
    if None not in (h[0], h[1], a[0], a[1]) and h[1] and a[1]:
        return (h[0] + (a[1] - a[0])) / (h[1] + a[1]), h[1] + a[1]
    j = r.get('jeux')
    if isinstance(j, str):
        import ast
        try:
            j = ast.literal_eval(j)
        except (ValueError, SyntaxError):
            return None
    nh = na = 0
    for g in j or []:
        pts = g[-1] if isinstance(g, (list, tuple)) and g else ''
        if isinstance(pts, str):
            nh += pts.count('H')
            na += pts.count('A')
    tot = nh + na
    return (nh / tot, tot) if tot >= 40 else None


def charger_points(racine):
    """{id TennisApi: (nom home, nom away, part home, total)}."""
    out = {}
    for p in sorted(glob.glob(os.path.join(racine, DOSSIER, '20*.jsonl.gz'))):
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                for l in f:
                    if not l.strip():
                        continue
                    r = json.loads(l)
                    pt = parts(r)
                    if pt and r.get('id') is not None:
                        out[r['id']] = ((r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom'), pt[0], pt[1])
        except (OSError, ValueError):
            continue
    return out


class Domination:
    """Écart de part de points à l'attendu Elo, par joueur, sur 365 jours ; pente a apprise au fil de l'eau."""

    def __init__(self):
        self.h = collections.defaultdict(collections.deque)        # joueur -> (jour, écart × points, points)
        self.sxy = self.sxx = 0.0

    def pente(self):
        return self.sxy / self.sxx if self.sxx > 1e-9 else 0.25

    def ajouter(self, jour, g, p, p_elo_g, part_g, tot):
        a = self.pente()
        att = 0.5 + a * (p_elo_g - 0.5)
        e = part_g - att
        self.h[g].append((jour, e * tot, tot))
        self.h[p].append((jour, -e * tot, tot))
        d = p_elo_g - 0.5
        self.sxy += d * (part_g - 0.5)
        self.sxx += d * d

    def indice(self, j, jour):
        q = self.h.get(j)
        if not q:
            return None
        while q and (jour - q[0][0]).days > FENETRE_J:
            q.popleft()
        if len(q) < MIN_MATCHS_ITF:
            return None
        s = sum(x[1] for x in q)
        n = sum(x[2] for x in q)
        return s / (n + K_PTS)


def rejeu(archive, racine):
    """Lignes Challenger 2026 → : (date, z du vainqueur, x, nb de matchs Elo du moins connu), et la couverture."""
    import backtest_pronostic as BP
    import donnees as DN
    import elo as E
    import feuilles as FE
    M = DN.charger(archive, 2012)
    F = FE.apres_archive(M, FE.charger(racine), racine)
    itf = [m for m in BP.resultats_itf(racine) if m['circuit'] == 'ITFH']
    T = sorted(M + F + itf, key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    PTS = charger_points(racine)
    el, bas = E.de_production(racine)
    D, nb, rows, lies = Domination(), {}, [], 0
    for m in T:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m.get('surface'), m['date']
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        pg = min(max(el.proba(g, p, s), 1e-6), 1 - 1e-6)
        if c == 'CH' and APPR <= d < FIN and not m.get('abandon') and m.get('niveau') != 'D':
            ig, ip = D.indice(g, d), D.indice(p, d)
            rows.append({'d': d, 'z': _lg(pg), 'x': None if ig is None or ip is None else ig - ip,
                         'n_min': min(nb.get(g, 0), nb.get(p, 0))})
        if c == 'ITFH' and m.get('id') in PTS and not m.get('abandon'):
            nh, na, part_h, tot = PTS[m['id']]
            kh = E.cle(nh) if nh else None
            part_g = part_h if kh == g else (1 - part_h) if kh == p else None
            if part_g is not None:
                D.ajouter(d, g, p, pg, part_g, tot)
                lies += 1
        nb[g], nb[p] = nb.get(g, 0) + 1, nb.get(p, 0) + 1
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows, {'releves_itf': len(PTS), 'releves_lies_a_l_elo': lies, 'pente_finale': round(D.pente(), 3)}


def apprendre_beta(Z, X, iterations=60):
    b = 0.0
    for _ in range(iterations):
        g = h = 0.0
        for z, x in zip(Z, X):
            q = _sg(z + b * x)
            g += (q - 1) * x
            h += q * (1 - q) * x * x
        if h < 1e-12:
            break
        pas = max(min(g / h, 50.0), -50.0)
        b -= pas
        if abs(pas) < 1e-9:
            break
    return b


def bilan(Z, Zc):
    ll = lambda z: -math.log(min(max(_sg(z), 1e-12), 1 - 1e-12))  # noqa: E731
    n = len(Z)
    if not n:
        return {'matchs': 0}
    D = [ll(a) - ll(b) for a, b in zip(Z, Zc)]
    g = sum(D) / n
    et = math.sqrt(sum((v - g) ** 2 for v in D) / max(n - 1, 1)) / math.sqrt(n)
    return {'matchs': n, 'gain': round(g, 5), 'erreur_type': round(et, 5), 'erreurs_types': round(g / et, 2) if et else None,
            'brier_base': round(sum((1 - _sg(a)) ** 2 for a in Z) / n, 5),
            'brier': round(sum((1 - _sg(b)) ** 2 for b in Zc) / n, 5)}


def juger(rows, variante):
    R = [r for r in rows if r['x'] is not None and (variante == 'V1_tous' or r['n_min'] < PEU_CONNU)]
    A = [r for r in R if r['d'] < JUGE]
    J = [r for r in R if r['d'] >= JUGE]
    b = apprendre_beta([r['z'] for r in A], [r['x'] for r in A]) if A else 0.0
    bj = apprendre_beta([r['z'] for r in J], [r['x'] for r in J]) if J else 0.0
    appr = bilan([r['z'] for r in A], [r['z'] + b * r['x'] for r in A])
    juge = bilan([r['z'] for r in J], [r['z'] + b * r['x'] for r in J])
    raisons = []
    if juge.get('matchs', 0) < MIN_JUGES:
        raisons.append('moins de 1 000 matchs jugés')
    if juge.get('gain', -1) < MARGE:
        raisons.append('gain sous 0,001')
    if (juge.get('erreurs_types') or 0) < MIN_ET:
        raisons.append('gain sous 2 erreurs types')
    if not (b * bj > 0 and appr.get('gain', -1) > 0):
        raisons.append('pas le même sens sur les deux périodes')
    S = sorted(J, key=lambda r: abs(r['x']))
    haut = [r for r in S[3 * len(S) // 4:] if r['x'] != 0]
    ann = [(_sg(r['z']) if r['x'] > 0 else 1 - _sg(r['z']), 1.0 if r['x'] > 0 else 0.0) for r in haut]
    TJ = [r for r in rows if r['d'] >= JUGE and (variante == 'V1_tous' or r['n_min'] < PEU_CONNU)]
    return {'beta_appris_2026': round(b, 3), 'beta_reappris_2027': round(bj, 3),
            'couverture_jugee_pct': round(100 * len(J) / len(TJ), 1) if TJ else None,
            '2026 (apprentissage)': appr, '1er semestre 2027 (jugement)': juge,
            'quart_le_plus_marque': {'matchs': len(ann),
                                     'plus_dominant_annonce_pct': round(100 * sum(t[0] for t in ann) / len(ann), 1) if ann else None,
                                     'plus_dominant_reel_pct': round(100 * sum(t[1] for t in ann) / len(ann), 1) if ann else None},
            'retenu': not raisons, 'raisons': raisons}


REGLE = ("Challenger : z' = z + β·x, x = écart de domination en ITF (part des points gagnés moins l'attendu Elo, 365 "
         "jours, ≥ 3 matchs ITF relevés chacun). β appris sur 2026, jugé une fois sur le 1er semestre 2027 (pas de "
         "déroulé ITF en 2025 chez TennisApi). Retenu si ≥ 1 000 matchs "
         "jugés, gain ≥ 0,001, ≥ 2 erreurs types, même sens sur les deux périodes. Rien en production par ce paquet.")


def main(argv):
    archive = argv[1] if len(argv) > 1 else '/tmp/sackmann'
    racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
    rows, info = rejeu(archive, racine)
    res = {v: juger(rows, v) for v in VARIANTES}
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET, 'regle': REGLE,
           'donnees': dict(info, matchs_challenger=len(rows),
                           dernier_jour=str(max(r['d'] for r in rows)) if rows else None),
           'variantes': res, 'en_production': False}
    with open(os.path.join(racine, 'simulateur', 'rapport_itf_points.json'), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
