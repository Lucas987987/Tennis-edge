#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
algo_joueurs.py — LES JOUEURS ET L'ALGO (04/12/2026, paquet 679, Lucas : « une rubrique les joueurs et l'algo : le joueur
le plus lisible pour l'algo, la plus longue série de bons pronostics, le Challenger le plus fou… »).

Uniquement nos pronostics PUBLIÉS (Tennis_Edge_Lab/live/pronostics_resultats.json : le % affiché avant le match, le
vainqueur réel), matchs terminés normalement (abandons exclus). Chaque circuit séparément (ATP, WTA, Challenger).
Descriptif : rien n'entre dans l'algo. Aucune cote, aucun mot de pari.

Catégories (top 15) :
  lisible        % de ses matchs où l'algo a trouvé le vainqueur — au moins MIN_MATCHS (20) matchs (Lucas) ;
  moins_lisible  le même, du plus bas ;
  fou            victoires réelles − victoires annoncées (somme des % que l'algo lui donnait) — il fait mentir l'algo ;
  croit_trop     victoires annoncées − victoires réelles — l'algo y croit trop ; ces deux-là aussi à 20 matchs ;
  serie          plus longue série de bons pronostics d'affilée sur ses matchs (dès 5) ;
  serie_cours    série en cours (dès 3) ;
  exploit        ses victoires avec le % le plus bas que l'algo lui donnait (une ligne par match).

Usage : python scripts/algo_joueurs.py algo/algo_joueurs.json [racine]
"""
import collections
import datetime as dt
import json
import os
import sys

MIN_MATCHS = 20
TOP_N = 15
MIN_SERIE, MIN_SERIE_COURS = 5, 3
CIRCUITS = ('ATP', 'WTA', 'CH')


def p_juge(m):
    """737 : le % jugé, le même que le bilan de l'accueil (simulateur/vitrine.py, _juge) : dernier avant le match,
    sinon premier ; à défaut l'ancien champ p_affiche (le premier)."""
    for bloc in ('dernier', 'premier'):
        b = m.get(bloc) or {}
        for k in ('combinaison', 'simulation', 'stats'):
            v = b.get(k)
            if isinstance(v, dict) and v.get('p_home') is not None and v.get('vainqueur_juste') is not None:
                return float(v['p_home'])
    b = m.get('premier') or {}                           # résultat sans jugement détaillé : le premier, comme avant
    for k in ('combinaison', 'simulation', 'stats'):
        if isinstance(b.get(k), dict) and b[k].get('p_home') is not None:
            return float(b[k]['p_home'])
    return m.get('p_affiche')
SOURCE = os.path.join('Tennis_Edge_Lab', 'live', 'pronostics_resultats.json')
# Matchs dont le % publié venait d'une ERREUR DE DONNÉES de notre côté (corrigée depuis) : ils restent dans le bilan et
# dans les séries (le pronostic a bien été publié), mais ne sont pas présentés comme l'« exploit » d'un joueur.
ERREURS_DONNEES = {
    '2026-11-16_sebastian_dominko_zachary_viiala': "un même joueur écrit de deux façons (Zach / Zachary Viiala) : compté "
                                                   "comme inconnu ; corrigé par le paquet 396 (journal des changements, paquet 401)",
}


def _identites(racine):
    """(clé canonique d'un nom, nom gardé, matchs connus aujourd'hui) — mêmes alias que l'Elo de production
    (simulateur/elo_etat.json : un joueur écrit de deux façons = un seul joueur)."""
    try:
        sys.path.insert(0, os.path.join(racine, 'simulateur'))
        import elo as E
        with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
            d = json.load(f)
        A, J = d.get('alias') or {}, d.get('joueurs') or {}
        canons = set(A.values())

        def ident(nom):
            k = E.cle(nom)
            kc = A.get(k, k)
            return kc, (J.get(kc) or {}).get('nom') or nom, (J.get(kc) or {}).get('matchs'), (k in A or kc in canons)
        return ident
    except Exception:  # noqa: BLE001 — sans l'état Elo : le nom tel quel
        return lambda nom: (nom, nom, None, False)


def matchs_publies(racine):
    """[(jour, circuit, home, away, p_home, home_gagne, tournoi, erreur de données)] triés, sans abandon.
    04/12/2026 (paquet 680) : un même match publié DEUX FOIS sous deux écritures d'un joueur (8 cas du 21 au 29/11) n'est
    compté qu'une fois (celui où l'algo connaissait le plus de matchs) ; les noms sont ceux de l'Elo (un joueur écrit de
    deux façons = un seul joueur) ; un match pronostiqué alors qu'un joueur était coupé en deux noms (moins de la moitié
    de ses matchs connus) est une erreur de données : jamais un « exploit »."""
    try:
        with open(os.path.join(racine, SOURCE), encoding='utf-8') as f:
            M = json.load(f).get('matchs') or []
    except (OSError, ValueError):
        return []
    ident = _identites(racine)
    groupes = {}
    for m in M:
        r = m.get('reel') or {}
        p = p_juge(m)                     # 737 : même % que le bilan de l'accueil (dernier avant le match)
        if r.get('gagnant') not in ('home', 'away') or r.get('interrompu') or p is None or m.get('circuit') not in CIRCUITS:
            continue
        if not m.get('home') or not m.get('away'):
            continue
        ih, ia = ident(m['home']), ident(m['away'])
        cle = (str(m.get('debut') or '')[:10], m.get('tournoi') or '', frozenset((ih[0], ia[0])))
        mj = [x if isinstance(x, (int, float)) else 0 for x in (m.get('matchs_joues') or [0, 0])[:2]] + [0, 0]
        coupe = any(i[3] and i[2] and i[2] - n >= 10 and n < 0.5 * i[2] for i, n in ((ih, mj[0]), (ia, mj[1])))
        x = (str(m.get('debut') or '')[:16], m['circuit'], ih[1], ia[1], float(p), r['gagnant'] == 'home',
             m.get('tournoi') or '', m.get('uid') in ERREURS_DONNEES or coupe)
        if cle not in groupes or sum(mj[:2]) > groupes[cle][0]:
            groupes[cle] = (sum(mj[:2]), x)
    return sorted(x for _, x in groupes.values())


def pays_des_joueurs(racine):
    """{nom: pays} depuis nos feuilles de match (le plus récent connu)."""
    out = {}
    try:
        sys.path.insert(0, os.path.join(racine, 'simulateur'))
        import feuilles as FE
        R = list(FE.lire_archive(racine)) + list(FE.lire(racine))
    except Exception:  # noqa: BLE001 — sans feuilles, pas de pays
        return out
    for r in R:
        for s in ('home', 'away'):
            j = r.get(s) or {}
            if j.get('nom') and j.get('pays'):
                out[j['nom']] = j['pays']
    return out


def par_joueur(M):
    """{circuit: {nom: [(jour, bon, p_lui, gagne, adversaire, tournoi, erreur de données)]}} dans l'ordre des matchs."""
    J = {c: collections.defaultdict(list) for c in CIRCUITS}
    for jour, c, h, a, p, hg, t, err in M:
        bon = (p >= 0.5) == hg
        J[c][h].append((jour, bon, p, hg, a, t, err))
        J[c][a].append((jour, bon, 1 - p, not hg, h, t, err))
    return J


def series(L):
    """(meilleure, début, fin, en cours) des bons pronostics d'affilée."""
    best, deb_b, fin_b, cur, deb = 0, None, None, 0, None
    for x in L:
        if x[1]:
            cur += 1
            deb = deb if cur > 1 else x[0]
            if cur > best:
                best, deb_b, fin_b = cur, deb, x[0]
        else:
            cur = 0
    return best, deb_b, fin_b, cur


def _r(x, d=1):
    return round(float(x), d)


def classer(Jc, pays):
    T = {k: [] for k in ('lisible', 'moins_lisible', 'fou', 'croit_trop', 'serie', 'serie_cours', 'exploit')}
    for nom, L in Jc.items():
        base = {'nom': nom, 'pays': pays.get(nom, '')}
        m = len(L)
        bons = sum(1 for x in L if x[1])
        v = sum(1 for x in L if x[3])
        att = sum(x[2] for x in L)
        if m >= MIN_MATCHS:
            pct = 100 * bons / m
            T['lisible'].append(dict(base, val=_r(pct), bons=bons, m=m))
            T['moins_lisible'].append(dict(base, val=_r(pct), bons=bons, m=m))
            if v - att > 0:
                T['fou'].append(dict(base, val=_r(v - att), v=v, att=_r(att), m=m))
            if att - v > 0:
                T['croit_trop'].append(dict(base, val=_r(att - v), v=v, att=_r(att), m=m))
        best, deb, fin, cur = series(L)
        if best >= MIN_SERIE:
            T['serie'].append(dict(base, val=best, deb=(deb or '')[:10], fin=(fin or '')[:10], m=m, en_cours=cur == best))
        if cur >= MIN_SERIE_COURS:
            T['serie_cours'].append(dict(base, val=cur, m=m))
        for jour, _, p, g, adv, t, err in L:
            if g and p < 0.5 and not err:                     # une erreur de données n'est pas un exploit
                T['exploit'].append(dict(base, val=_r(100 * p), adv=adv, tournoi=t, jour=jour[:10]))
    cle = {'lisible': lambda x: (-x['val'], -x['m'], x['nom']), 'moins_lisible': lambda x: (x['val'], -x['m'], x['nom']),
           'fou': lambda x: (-x['val'], x['m'], x['nom']), 'croit_trop': lambda x: (-x['val'], x['m'], x['nom']),
           'serie': lambda x: (-x['val'], x['nom']), 'serie_cours': lambda x: (-x['val'], x['nom']),
           'exploit': lambda x: (x['val'], x['jour'], x['nom'])}
    return {k: sorted(L, key=cle[k])[:TOP_N] for k, L in T.items() if L}


def construire(racine='.'):
    M = matchs_publies(racine)
    J = par_joueur(M)
    pays = pays_des_joueurs(racine)
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
            'depuis': M[0][0][:10] if M else None, 'min_matchs': MIN_MATCHS,
            'circuits': {c: {'matchs': sum(1 for x in M if x[1] == c), 'joueurs': len(J[c]),
                             'joueurs_20': sum(1 for L in J[c].values() if len(L) >= MIN_MATCHS),
                             'tops': classer(J[c], pays)} for c in CIRCUITS}}


def main(argv):
    sortie = argv[1] if len(argv) > 1 else os.path.join('algo', 'algo_joueurs.json')
    racine = argv[2] if len(argv) > 2 else '.'
    doc = construire(racine)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    for c, x in doc['circuits'].items():                      # journal public : des comptes seulement
        print(f"{c} : {x['matchs']} matchs publiés, {x['joueurs']} joueurs, {x['joueurs_20']} à 20 matchs ou plus, "
              f"{len(x['tops'])} catégories")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
