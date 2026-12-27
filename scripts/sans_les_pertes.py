#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/sans_les_pertes.py — paquet 1133 (27/12/2026). SI ON ENLÈVE LES GROSSES PERTES, EST-CE QU'ON GAGNE ?

Lucas, 27/12/2026 : « si on enlève tous les gros problèmes et les grosses pertes, du coup, on peut peut-être être gagnant ».
PRIVÉ (Telegram et coffre) : rien ne va sur le site ; l'algo ne lit aucune cote.

LE PIÈGE : enlever les pertes APRÈS les avoir vues fait gagner n'importe qui, sur ces matchs-là seulement. Ici on choisit ce
qu'on enlève sur les anciens matchs, puis on compte UNIQUEMENT sur les suivants.

RÈGLE ÉCRITE AVANT DE LANCER — elle ne change plus
  ZONES. Foot : pari (victoire, nul, gagne ou nul, pas de nul, 3 buts ou plus, 2 buts au plus) × tranche de 5 points du % de l'algo ×
    écart avec la cote (algo plus haut / d'accord / plus bas, 5 points). Tennis : tranche de cote (preuve_apres_coup.COTES) × écart,
    les deux joueurs de chaque match, circuits ensemble.
  ON CHOISIT sur : foot 2022-23 et 2023-24 ; tennis, la première moitié des matchs rejoués (par date).
  ON COMPTE sur : foot 2024-25 et 2025-26, puis à part la saison en cours 2026-27 ; tennis, la seconde moitié.
  DEUX FILTRES, pas un de plus :
    1. « sans les grosses pertes » : on enlève les zones à -5 € pour 100 € ou pire ;
    2. « zones gagnantes seulement » : on ne garde que les zones au-dessus de 0.
    Une zone de moins de 100 matchs dans la partie où l'on choisit est enlevée dans les deux cas.
  PRIX (foot) : on choisit toujours au prix de référence de fin ; on compte à ce prix, puis au MEILLEUR prix de fin parmi les books
    (MaxC*). Le meilleur prix suppose un compte partout et aucune limite : c'est un plafond, pas un résultat réaliste.
  GAGNANT : borne basse à 95 % (erreur par match) au-dessus de 0 sur 200 matchs au moins, au prix de référence. Sinon « pas gagnant ».
  BUNDESLIGA : la seule case qui « tenait » en 1132 (gagne ou nul, algo au moins 5 points sous la cote), comptée sur 2026-27, saison
    absente de 1132. Même critère ; sous 200 matchs : « trop tôt ».
  Les résultats 2024-26 toutes zones confondues étaient déjà connus (1132) ; la saison en cours, non : c'est elle qui compte le plus.
Journal public : des nombres de matchs seulement (scripts/discret.py).

Usage : python scripts/sans_les_pertes.py --sortie DOSSIER (hors du dépôt) [--coffre] [--afficher]
"""
from __future__ import annotations

import collections
import csv
import io
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, 'foot')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import analyse_algo_cotes as AC  # noqa: E402
import etude_tennis_face_cloture as TF  # noqa: E402
import preuve_apres_coup as PR  # noqa: E402
import styles_paris as SP  # noqa: E402

CHOIX, SUITE, EN_COURS = ('2223', '2324'), ('2425', '2526'), ('2627',)
GROSSE_PERTE, N_ZONE, N_VERDICT = -5.0, 100, 200
CLE_COFFRE = 'prive/etudes/sans_les_pertes.json'
MAX_1N2, MAX_BUTS = ('MaxCH', 'MaxCD', 'MaxCA'), ('MaxC>2.5', 'MaxC<2.5')
FILTRES = ('tout', 'sans les grosses pertes', 'zones gagnantes seulement')


# ───────────────────────────────────────────────────────────────────────────────── foot
def cotes_max(texte: str, date_iso) -> dict:
    """{(dom, ext): (jour, meilleurs prix 1N2 | None, meilleurs prix 2,5 buts | None)}. La somme peut passer sous 1 : on
    refuse seulement ce qui est clairement une erreur de saisie (sous 0,90)."""
    def lire(r, cols):
        c = [SP._f(r.get(k)) for k in cols]
        return tuple(c) if all(x and x > 1 for x in c) and 0.90 <= sum(1 / x for x in c) <= 1.20 else None
    out = {}
    for r in csv.DictReader(io.StringIO((texte or '').lstrip('\ufeff'))):
        r = {(k or '').strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
        d, a, b = date_iso(r.get('Date') or ''), (r.get('HomeTeam') or '').strip(), (r.get('AwayTeam') or '').strip()
        if d and a and b:
            out[(a, b)] = (d, lire(r, MAX_1N2), lire(r, MAX_BUTS))
    return out


def joindre(ref: list, meilleur: list) -> list:
    """Le meilleur prix posé sur chaque pari au prix de référence (même match, même pari, dans le même ordre)."""
    G = collections.defaultdict(list)
    for x in meilleur:
        G[(x['match'], x['style'])].append(x['cote'])
    rang = collections.Counter()
    out = []
    for x in ref:
        k = (x['match'], x['style'])
        i = rang[k]
        rang[k] += 1
        out.append(dict(x, cote_max=G[k][i] if i < len(G.get(k, ())) else None))
    return out


def charger_foot() -> tuple[list, dict]:
    import chaine_foot as CF
    import collecte_foot as CO
    R = CF.reglages()
    out, cpt = [], {'rejoues': 0, 'relies': 0, 'manquants': 0}
    for div in CO.DIVS:
        L = CF.rejouer_recale(div, CHOIX + SUITE + EN_COURS, R[div])
        K, M = {}, {}
        for s in sorted({l['s'] for l in L}):
            try:
                t = CO.telecharger(CO.URL_SAISON.format(s=s, d=div))
            except RuntimeError:
                cpt['manquants'] += 1
                continue
            K[s], M[s] = AC.cotes_saison(t, CO.date_iso), cotes_max(t, CO.date_iso)
        C = joindre(AC.cas_foot(L, K, div), AC.cas_foot(L, M, div))
        cpt['rejoues'] += len(L)
        cpt['relies'] += len({x['match'] for x in C})
        out += C
    return out, cpt


def zone_foot(x: dict) -> str:
    return f"{x['style']}, {AC.tranche(x['p'], 5)}, {AC.nom_ecart(x)}"


# ─────────────────────────────────────────────────────────────────────────────── tennis
def cas_tennis(lignes: list) -> list:
    out = []
    for i, paire in enumerate(PR.cotes_cotes(lignes)):
        for x in paire:
            out.append(AC.cas('Vainqueur', x['jour'], str(i), x['p'], x['q'], x['c'], x['y']))
    return out


def zone_tennis(x: dict) -> str:
    for lo, hi in zip(PR.COTES, PR.COTES[1:]):
        if lo - 1e-3 <= x['cote'] < hi - 1e-3:
            return f'cote {PR.nom_cote(lo, hi)}, {AC.nom_ecart(x)}'
    return 'hors tranche'


# ─────────────────────────────────────────────────────────────────────────────── filtre
def choisir(L: list, zone) -> dict:
    """{filtre: zones gardées}, appris sur L seulement ; 'tout' : None (rien n'est enlevé)."""
    G = collections.defaultdict(list)
    for x in L:
        G[zone(x)].append(x)
    m = {z: SP.mesurer(v) for z, v in G.items()}
    m = {z: v for z, v in m.items() if v['matchs'] >= N_ZONE}
    return {'tout': None, FILTRES[1]: {z for z, v in m.items() if v['pour100'] > GROSSE_PERTE}, FILTRES[2]: {z for z, v in m.items() if v['pour100'] > 0}}


def au_meilleur_prix(L: list) -> list:
    return [dict(x, cote=x['cote_max'], retour=x['cote_max'] if x['gagne'] else 0.0) for x in L if x.get('cote_max')]


def compter(L: list) -> dict:
    m = SP.mesurer(L)
    if m['matchs'] < N_VERDICT or m.get('marge') is None:
        return dict(m, verdict='trop tôt')
    return dict(m, verdict='gagnant' if m['pour100'] - m['marge'] > 0 else 'pas gagnant')


def essayer(choix: list, suites: dict, zone) -> dict:
    """{filtre: {'zones': n, 'choix': mesure, suite: {'prix': mesure, 'meilleur_prix': mesure}}}."""
    out = {}
    for f, garde in choisir(choix, zone).items():
        g = lambda L, garde=garde: L if garde is None else [x for x in L if zone(x) in garde]   # noqa: E731
        out[f] = {'zones': sorted(garde) if garde is not None else None, 'choix': SP.mesurer(g(choix))}
        for nom, L in suites.items():
            out[f][nom] = {'prix': compter(g(L)), 'meilleur_prix': compter(au_meilleur_prix(g(L)))}
    return out


def essayer_foot(L: list) -> dict:
    s = lambda S: [x for x in L if x['match'][:4] in S]   # noqa: E731
    return essayer(s(CHOIX), {'suite': s(SUITE), 'en_cours': s(EN_COURS)}, zone_foot)


def essayer_tennis(L: list) -> dict:
    ids = [m for _, m in sorted({(x['jour'], x['match']) for x in L})]
    un = set(ids[:len(ids) // 2])
    return essayer([x for x in L if x['match'] in un], {'suite': [x for x in L if x['match'] not in un]}, zone_tennis)


def bundesliga(L: list) -> dict:
    X = [x for x in L if x['div'] == 'D1' and x['style'] == 'Gagne ou nul' and AC.nom_ecart(x) == 'algo plus bas' and x['match'][:4] in EN_COURS]
    return {'prix': compter(X), 'meilleur_prix': compter(au_meilleur_prix(X))}


# ───────────────────────────────────────────────────────────────────────────── message
def _r(x: dict) -> str:
    if not x['n']:
        return 'aucun pari'
    marge = f" ±{x['marge']:.0f}" if x.get('marge') is not None else ''
    return f"{x['pour100']:+.1f} €{marge} ({x['matchs']} matchs)".replace('.', ',') + {'gagnant': ' ✅', 'trop tôt': ' ⏳'}.get(x.get('verdict'), '')


def _bloc(titre: str, A: dict, suites) -> list:
    out = ['', f'<b>{titre}</b>']
    for f in FILTRES:
        a = A[f]
        out.append(f"• <b>{f[0].upper() + f[1:]}</b>" + (f" ({len(a['zones'])} zones gardées)" if a['zones'] is not None else ''))
        out.append(f"   Là où on a choisi : {_r(a['choix'])}")
        for cle, nom in suites:
            out.append(f"   {nom} : {_r(a[cle]['prix'])}")
            if a[cle]['meilleur_prix']['n']:
                out.append(f"   {nom}, au meilleur prix : {_r(a[cle]['meilleur_prix'])}")
    return out


def message(F: dict, T: dict, B: dict) -> str:
    L = ['🧹 <b>Si on enlève les grosses pertes</b> (privé)', "On choisit ce qu'on enlève sur les anciens matchs, on compte sur les suivants. Résultat pour 100 €."]
    L += _bloc('Foot', F, (('suite', '2024-26'), ('en_cours', 'Saison en cours')))
    L += _bloc('Tennis', T, (('suite', 'Matchs suivants'),))
    L += ['', '<b>Bundesliga, gagne ou nul, algo sous la cote</b>', f"Saison en cours : {_r(B['prix'])}", f"Au meilleur prix : {_r(B['meilleur_prix'])}"]
    ok = [f'{s}, {f}, {n}' for s, A in (('foot', F), ('tennis', T)) for f in FILTRES for c, n in (('suite', 'matchs suivants'), ('en_cours', 'saison en cours')) if (A[f].get(c) or {}).get('prix', {}).get('verdict') == 'gagnant']
    return '\n'.join(L + ['', '✅ <b>Gagnant au prix de référence</b> : ' + ('; '.join(ok) or 'rien pour le moment'),
                          '⏳ : moins de 200 matchs, trop tôt. Le meilleur prix suppose un compte chez tous les books : un plafond, pas un résultat réaliste.'])


def main(argv) -> int:
    sortie = argv[argv.index('--sortie') + 1] if '--sortie' in argv and argv.index('--sortie') + 1 < len(argv) else None
    if not sortie or not TF.hors_depot(sortie, RACINE):
        raise SystemExit('::error::--sortie DOSSIER obligatoire, HORS du dépôt (résultat privé)')
    os.makedirs(sortie, exist_ok=True)
    foot, cpt = charger_foot()
    ech, _ = TF.charger_echantillons(RACINE)
    ten = cas_tennis(ech.get('rejeu') or [])
    F, T, B = essayer_foot(foot), essayer_tennis(ten), bundesliga(foot)
    pj = os.path.join(sortie, 'sans_les_pertes.json')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump({'paquet': 1133, 'comptes': cpt, 'foot': F, 'tennis': T, 'bundesliga': B}, f, ensure_ascii=False, indent=1)
    t = message(F, T, B)
    with open(os.path.join(sortie, 'message.txt'), 'w', encoding='utf-8') as f:
        f.write(t)
    if '--afficher' in argv:
        print(t)
    print(f"foot : {cpt['rejoues']} matchs rejoués, {cpt['relies']} reliés, {cpt['manquants']} fichiers manquants ; tennis : {len(ten) // 2} matchs")
    if '--coffre' in argv:
        TF.vers_coffre({CLE_COFFRE: (pj, 'application/json')})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
