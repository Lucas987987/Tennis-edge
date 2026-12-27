#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/analyse_algo_cotes.py — paquet 1132 (27/12/2026). CHAQUE % DE L'ALGO FACE AU RÉEL ET AUX COTES : FOOT, BASKET, JOUEURS.

Lucas, 27/12/2026 : « quand l'algo annonce 65 % quelles sont les cotes que l'on a et lesquels gagnent le plus. Faire
pareil avec toutes les tranches et les stats […] match nul 33 % est-ce que ça arrive plus souvent que 26 % et comparer
avec les cotes. » PRIVÉ (Telegram et coffre) : rien ne va sur le site ; l'algo ne lit aucune cote, elles ne servent
qu'à mesurer APRÈS. Pendant foot / basket de scripts/preuve_apres_coup.py (tennis).

RÈGLE ÉCRITE AVANT DE LANCER — elle ne change plus
  FOOT : les 7 championnats, saisons 2022-23 à 2025-26 rejouées sans tricher par la chaîne de production
    (foot/bilan_historique_foot.lignes_production), cotes de fin de football-data.co.uk (référence, sinon la moyenne des
    books), lues en mémoire. Paris : victoire (domicile et extérieur), match nul, gagne ou nul, pas de nul, au moins
    3 buts, 2 buts au plus. « Gagne ou nul » et « pas de nul » : prix obtenu en répartissant la mise sur les deux issues,
    1 / (1/a + 1/b). Tranches de 5 points du % de l'algo ; match nul : tranches de 2 points.
    1,5 et 3,5 buts, « les deux marquent » : pas de cotes de fin dans cette source, absents.
    ÉCART : le même pari selon que le % de l'algo dépasse celui de la cote (marge retirée) d'au moins 5 points, est à moins
    de 5 points, ou en dessous d'au moins 5 points.
  BASKET : % publiés et figés avant le match (suivis du site) contre le prix de fin relevé depuis le 12/12/2026
    (basket/bilan_prix_basket.py), le favori de l'algo, par tranche de 10 points ; NBA, EuroLeague, EuroCup.
  JOUEURS NBA : (a) tous les cas examinés avec une VRAIE ligne : combien passent au-dessus / en dessous, par
    statistique ; (b) les repères de l'algo sur vraie ligne : réussite et résultat au prix de la détection.
  Mesures et verdict : ceux de scripts/styles_paris.py (marge d'erreur par match ; « tient » = borne basse au-dessus de 0
    et deux moitiés positives de 200 matchs au moins). Beaucoup de cases : « tient » reste à confirmer sur la suite.
Journal public : des nombres de matchs seulement (scripts/discret.py).

Usage : python scripts/analyse_algo_cotes.py --sortie DOSSIER (hors du dépôt) [--coffre] [--afficher]
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import io
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, 'foot'), os.path.join(RACINE, 'basket')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import etude_tennis_face_cloture as TF  # noqa: E402
import styles_paris as SP  # noqa: E402

ECART = 0.05
CLE_COFFRE = 'prive/etudes/analyse_algo_cotes.json'
STATS = {'points': 'Points', 'rebonds': 'Rebonds', 'passes': 'Passes', 'pts_reb_pas': 'Points + rebonds + passes', 't3_reussis': 'Tirs à 3 points'}
ORDRE = ('Victoire', 'Match nul', 'Gagne ou nul', 'Pas de nul', 'Au moins 3 buts', '2 buts au plus')


def tranche(p: float, pas: int) -> str:
    k = min(int(100 * p / pas + 1e-9) * pas, 100 - pas)
    return f'{k}-{k + pas} %'


def cas(style, jour, match, p, q, cote, gagne, **plus) -> dict:
    return dict(SP.pari(style, jour, match, cote, cote if gagne else 0.0), p=float(p), q=float(q), gagne=bool(gagne), **plus)


# ───────────────────────────────────────────────────────────────────────────────── foot
def cotes_saison(texte: str, date_iso) -> dict:
    """{(dom, ext): (jour, cotes 1N2 | None, cotes 2,5 buts | None)}."""
    out = {}
    for r in csv.DictReader(io.StringIO((texte or '').lstrip('\ufeff'))):
        r = {(k or '').strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
        d, a, b = date_iso(r.get('Date') or ''), (r.get('HomeTeam') or '').strip(), (r.get('AwayTeam') or '').strip()
        if d and a and b:
            out[(a, b)] = (d, SP._cotes(r, SP.COLS_1N2), SP._cotes(r, SP.COLS_BUTS))
    return out


def cas_foot(lignes: list, cotes: dict, div: str) -> list:
    """Les paris d'un championnat : lignes du rejeu × cotes {saison: cotes_saison()}."""
    out = []
    for l in lignes:
        x = (cotes.get(l['s']) or {}).get((l['dom'], l['ext']))
        if not x:
            continue
        jour, c3, cb = x
        m, p, r = f"{l['s']}|{l['dom']}|{l['ext']}", l['p'], l['r']
        if c3:
            s = sum(1 / v for v in c3)
            C, Q = dict(zip('1N2', c3)), {k: 1 / v / s for k, v in zip('1N2', c3)}
            t = p['1'] + p['N'] + p['2']
            P = {k: p[k] / t for k in '1N2'}
            out += [cas('Victoire', jour, m, P[k], Q[k], C[k], r == k, div=div) for k in '12']
            out.append(cas('Match nul', jour, m, P['N'], Q['N'], C['N'], r == 'N', div=div))
            for style, a, b in (('Gagne ou nul', '1', 'N'), ('Gagne ou nul', 'N', '2'), ('Pas de nul', '1', '2')):
                out.append(cas(style, jour, m, P[a] + P[b], Q[a] + Q[b], 1 / (1 / C[a] + 1 / C[b]), r in (a, b), div=div))
        if cb:
            s, v, o = 1 / cb[0] + 1 / cb[1], float(p['plus'][2.5]), float(l['tot']) > 2.5
            out += [cas('Au moins 3 buts', jour, m, v, 1 / cb[0] / s, cb[0], o, div=div), cas('2 buts au plus', jour, m, 1 - v, 1 / cb[1] / s, cb[1], not o, div=div)]
    return out


def charger_foot() -> tuple[list, dict]:
    import bilan_historique_foot as BH
    import collecte_foot as CO
    out, cpt = [], {'rejoues': 0, 'relies': 0, 'manquants': 0}
    for div in CO.DIVS:
        L = BH.lignes_production(div)
        K = {}
        for s in sorted({l['s'] for l in L}):
            try:
                K[s] = cotes_saison(CO.telecharger(CO.URL_SAISON.format(s=s, d=div)), CO.date_iso)
            except RuntimeError:
                cpt['manquants'] += 1
        C = cas_foot(L, K, div)
        cpt['rejoues'] += len(L)
        cpt['relies'] += len({x['match'] for x in C})
        out += C
    return out, cpt


def mesure(L: list) -> dict:
    m = SP.mesurer(L)
    if L:
        m['passe'] = round(100 * sum(x['gagne'] for x in L) / len(L), 1)      # jamais par le retour : une cote répartie peut valoir 1,00
        m['annonce'] = round(100 * sum(x['p'] for x in L) / len(L), 1)
        m['cote_dit'] = round(100 * sum(x['q'] for x in L) / len(L), 1)
    return m


def ranger(L: list, cle) -> dict:
    G = collections.defaultdict(list)
    for x in L:
        G[cle(x)].append(x)
    return {k: mesure(G[k]) for k in sorted(G, key=lambda k: (int(k.split('-')[0]) if k[:1].isdigit() else 0, k))}


def nom_ecart(x) -> str:
    e = x['p'] - x['q']
    return 'algo plus haut' if e >= ECART else 'algo plus bas' if e <= -ECART else 'd’accord'


def analyser_foot(L: list) -> dict:
    out = {}
    for s in ORDRE:
        X = [x for x in L if x['style'] == s]
        t = lambda x, s=s: tranche(x['p'], 2 if s == 'Match nul' else 5)   # noqa: E731
        out[s] = {'tranches': ranger(X, t), 'ecart': ranger(X, nom_ecart),
                  'championnats': {d: {'tranches': ranger([x for x in X if x['div'] == d], t), 'ecart': ranger([x for x in X if x['div'] == d], nom_ecart)}
                                   for d in sorted({x['div'] for x in X})}}
    return out


# ─────────────────────────────────────────────────────────────────────────────── basket
def _code(x):
    return str((x or {}).get('code') or '') if isinstance(x, dict) else str(x or '')


def cas_basket(suivis: list, docs: list, lignes: list) -> list:
    """% figés × prix de fin. lignes : bilan_prix_basket.rattacher → (date, comp, vainqueur, perdant, cote v., cote p.)."""
    equipes = {}
    for d in docs:
        for m in (d or {}).get('matchs') or []:
            equipes[m.get('id')] = (_code(m.get('dom')), _code(m.get('ext')))
    idx = {}
    for j, c, w, l, cw, cl in lignes:
        idx.setdefault((c, frozenset((w, l))), []).append((j, w, cw, cl))
    out = []
    for S in suivis:
        for k, x in (S or {}).items():
            if str(k).startswith('_') or not isinstance(x, dict) or x.get('p_dom') is None or 'pd' not in x or x['pd'] == x['pe']:
                continue
            d, e = equipes.get(k, ('', ''))
            try:
                q = dt.datetime.fromisoformat(str(x.get('debut')).replace('Z', '+00:00')).date()
            except ValueError:
                continue
            L = [y for y in idx.get((x.get('comp'), frozenset((d, e))), []) if abs((y[0] - q).days) <= 1]
            gagnant = d if x['pd'] > x['pe'] else e
            if not d or not e or len(L) != 1 or L[0][1] != gagnant:
                continue
            _, w, cw, cl = L[0]
            p = x['p_dom'] / 100
            fav = d if p >= 0.5 else e
            cote, autre = (cw, cl) if fav == w else (cl, cw)
            out.append(cas({'N': 'NBA', 'E': 'EuroLeague', 'U': 'EuroCup'}.get(x['comp'], x['comp']), q.isoformat(), str(k), max(p, 1 - p),
                           (1 / cote) / (1 / cote + 1 / autre), cote, fav == w))
    return out


# ────────────────────────────────────────────────────────────────────────────── joueurs
def analyser_joueurs(journal: list, fins: list) -> dict:
    """(a) témoins sur vraie ligne : {stat: [au-dessus, en dessous, égal]} ; (b) repères sur vraie ligne, au prix lu."""
    T = {s: [0, 0, 0] for s in STATS}
    J = {l['id']: l for l in journal if l.get('type') == 'jugement'}
    for l in journal:
        if l.get('type') == 'temoin_juge':
            for s, c in (l.get('n_ligne') or {}).items():
                for i in range(3):
                    T.setdefault(s, [0, 0, 0])[i] += c[i]
    F = {l.get('id'): l for l in fins if l.get('type') == 'ligne_fin'}
    G, sans_prix = collections.defaultdict(list), 0
    for r in journal:
        j = J.get(r.get('id')) if r.get('type') == 'repere' and r.get('source_seuil') == 'ligne' else None
        if not j or j['issue'] not in ('reussi', 'manque', 'egal'):
            continue
        prix = (F.get(r['id']) or {}).get('prix_det') or []
        cote = SP._f(prix[0 if r['sens'] == 'plus' else 1]) if len(prix) == 2 else None
        if not cote or cote <= 1:
            sans_prix += 1
            cote = None
        G[(r['stat'], r['sens'])].append({'ok': j['issue'], 'cote': cote, 'jour': r.get('jour'), 'match': str(r.get('match'))})
    R = {}
    for (s, sens), L in sorted(G.items()):
        joues = [x for x in L if x['ok'] != 'egal']
        prix = [SP.pari(s, x['jour'], x['match'], x['cote'], x['cote'] if x['ok'] == 'reussi' else 1.0 if x['ok'] == 'egal' else 0.0) for x in L if x['cote']]
        R[f'{s}|{sens}'] = {'n': len(joues), 'reussis': sum(x['ok'] == 'reussi' for x in joues), 'au_prix': SP.mesurer(prix)}
    return {'lignes': T, 'reperes': R, 'sans_prix': sans_prix}


# ───────────────────────────────────────────────────────────────────────────── messages
def _n(v, d=0):
    return f'{v:.{d}f}'.replace('.', ',')


def _l(nom, x) -> str:
    marge = f" ±{x['marge']:.0f}" if x.get('marge') is not None else ''
    return (f"• {nom} : arrivé {_n(x['passe'])} % sur {x['n']} (cote {_n(x['cote'], 2)} = {_n(x['cote_dit'])} %) → {x['pour100']:+.0f} €{marge}"
            f"{' ✅' if x['tient'] else ''}")


def messages_foot(A: dict, cpt: dict) -> list:
    L1 = ["⚽ <b>Foot : quand l'algo dit…</b> (privé)", f"{cpt.get('relies', 0)} matchs rejoués sans tricher, 4 saisons, 7 championnats. Résultat pour 100 € à chaque fois."]
    L2 = ["⚽ <b>Foot : quand l'algo n'est pas d'accord avec la cote</b> (privé)"]
    ok = []
    for s, a in A.items():
        T = {k: x for k, x in a['tranches'].items() if x['matchs'] >= SP.N_MIN}
        L1 += ['', f'<b>{s}</b>'] + [_l(k, x) for k, x in T.items()]
        L2 += ['', f'<b>{s}</b>'] + [_l(k, x) for k, x in a['ecart'].items() if x['matchs'] >= SP.N_MIN]
        ok += [f'{s}, {k}' for y in ('tranches', 'ecart') for k, x in a[y].items() if x.get('tient')]
        ok += [f'{s}, {d}, {k}' for d, v in a['championnats'].items() for y in ('tranches', 'ecart') for k, x in v[y].items() if x.get('tient')]
    L2 += ['', '✅ <b>Tient</b> : ' + ('; '.join(ok) or 'rien pour le moment'),
           'Beaucoup de cases sont regardées, championnat par championnat aussi : ce qui tient est à confirmer sur les matchs suivants.']
    return ['\n'.join(L1), '\n'.join(L2)]


def message_basket(B: dict, J: dict) -> str:
    L = ["🏀 <b>Basket : l'algo face aux cotes</b> (privé)", 'Prix relevés depuis le 12/12 : encore peu de matchs, rien à conclure sous 200.']
    for c, T in B.items():
        L += ['', f'<b>{c}, le favori de l\'algo</b>'] + [_l(k, x) for k, x in T.items()]
    if not B:
        L += ['', 'Aucun match relié à un prix pour le moment.']
    L += ['', '<b>Joueurs NBA : tous les cas avec une vraie ligne</b>']
    for s, (h, b, e) in J['lignes'].items():
        if h + b:
            L.append(f'• {STATS.get(s, s)} : au-dessus {_n(100 * h / (h + b))} %, en dessous {_n(100 * b / (h + b))} % sur {h + b}')
    if not any(h + b for h, b, _ in J['lignes'].values()):
        L.append('Aucun cas jugé pour le moment.')
    L += ['', "<b>Joueurs NBA : les repères de l'algo</b>"]
    for k, x in J['reperes'].items():
        s, sens = k.split('|')
        if x['n']:
            pr = x['au_prix']
            L.append(f"• {STATS.get(s, s)}, {'plus' if sens == 'plus' else 'moins'} : {x['reussis']} sur {x['n']}" + (f" → {pr['pour100']:+.0f} € sur {pr['n']} avec un prix" if pr['n'] else ''))
    if not J['reperes']:
        L.append('Aucun repère jugé pour le moment.')
    return '\n'.join(L)


# ─────────────────────────────────────────────────────────────────────────────── entrée
def lire_coffre() -> dict:
    """Tout ce qui est privé : suivis, documents, prix et journaux du basket. Coffre absent : vide."""
    import r2_io
    cf = r2_io.client(quiet=True)
    vide = {'suivis': [], 'docs': [], 'lignes': [], 'journal': [], 'fins': []}
    if cf is None:
        return vide

    def js(cle):
        try:
            return json.loads(cf.get(cle) or b'{}')
        except Exception:  # noqa: BLE001 : un fichier illisible ne bloque pas le reste
            return {}

    def jsonl(prefixe):
        out = []
        for x in cf.list(prefixe):
            cle = x[0] if isinstance(x, (tuple, list)) else x
            if not str(cle).endswith('.jsonl'):
                continue
            for li in (cf.get(cle) or b'').decode('utf-8').splitlines():
                try:
                    out.append(json.loads(li))
                except ValueError:
                    pass
        return out
    import bilan_prix_basket as BP
    R = BP.lire_resultats(os.path.join(RACINE, 'basket', 'brut'))
    lignes, _ = BP.rattacher(BP.entrees(BP.lire_coffre(cf)), R)
    return {'suivis': [js('site/algo/basket_suivi.json'), js('site/algo/nba_suivi.json')], 'docs': [js('site/algo/basket.json'), js('site/algo/nba.json')],
            'lignes': lignes, 'journal': jsonl('prive/basket/radar/reperes_'), 'fins': jsonl('prive/basket/radar/clv_')}


def main(argv) -> int:
    sortie = argv[argv.index('--sortie') + 1] if '--sortie' in argv and argv.index('--sortie') + 1 < len(argv) else None
    if not sortie or not TF.hors_depot(sortie, RACINE):
        raise SystemExit('::error::--sortie DOSSIER obligatoire, HORS du dépôt (résultat privé)')
    os.makedirs(sortie, exist_ok=True)
    foot, cpt = charger_foot()
    C = lire_coffre()
    bas = cas_basket(C['suivis'], C['docs'], C['lignes'])
    A = analyser_foot(foot)
    B = {c: ranger([x for x in bas if x['style'] == c], lambda x: tranche(x['p'], 10)) for c in ('NBA', 'EuroLeague', 'EuroCup') if any(x['style'] == c for x in bas)}
    J = analyser_joueurs(C['journal'], C['fins'])
    pj = os.path.join(sortie, 'analyse_algo_cotes.json')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump({'paquet': 1132, 'comptes': cpt, 'foot': A, 'basket': B, 'joueurs_nba': J}, f, ensure_ascii=False, indent=1)
    for i, t in enumerate(messages_foot(A, cpt) + [message_basket(B, J)], 1):
        with open(os.path.join(sortie, f'message{i}.txt'), 'w', encoding='utf-8') as f:
            f.write(t)
        if '--afficher' in argv:
            print(t + '\n')
    print(f"foot : {cpt['rejoues']} matchs rejoués, {cpt['relies']} reliés, {cpt['manquants']} fichiers manquants")
    print(f"basket : {len(C['lignes'])} matchs avec un prix, {len(bas)} reliés à un % figé ; joueurs : {len(C['journal'])} lignes de journal")
    if '--coffre' in argv:
        TF.vers_coffre({CLE_COFFRE: (pj, 'application/json')})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
