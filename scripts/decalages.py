#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
decalages.py — paquet 898 (12/12/2026). LES DÉCALAGES DU JOUR.

La demande (Lucas, 12/12/2026) : « mettre en avant la sélection du jour où on retrouve tous les décalages, d'un côté ou
de l'autre, pour les joueurs » — « tel joueur, dans telle situation, gagne 80 % des fois au lieu de 75 % ». Maquette
validée le jour même (« parfait c'est top, il faut le trouver facilement sur le site »).

RÈGLE ÉCRITE AVANT LE CODE
  - Matchs : ceux du site qui commencent dans les FENETRE_H prochaines heures, circuit principal et Challenger (jamais
    d'ITF), pour lesquels nos relevés donnent un prix du moment aux deux joueurs (bilan_cotes.lire_clotures_uid : la
    référence, dernier relevé). On n'en garde que la TRANCHE et la probabilité rendue juste (marge retirée) ; le prix
    lui-même n'est jamais écrit.
  - Situations d'un joueur pour CE match, lues dans son bilan face aux cotes (bilan_cotes + bilan_derives, accès Plus) :
      tr    sa tranche de prix du moment (« coté entre 1,25 et 1,50 ») ;
      sf    favori / outsider sur la surface du match (favori : la probabilité du moment ≥ 50 %) ;
      gc    favori / outsider en Grand Chelem (tableau final seulement) ;
      v20, p02, trois, jeux, hand, set1   les sets et les jeux (matchs en 2 sets gagnants seulement : jamais un Grand
            Chelem masculin).
    Une situation est un DÉCALAGE si elle compte au moins MIN_N matchs et si l'écart entre le réel et l'annoncé vaut
    au moins MIN_Z fois l'incertitude : z = (victoires − n·a) / √(n·a·(1 − a)), a = % annoncé. Les deux sens.
  - Au plus PAR_JOUEUR décalages par joueur (les plus nets) ; la liste est triée du plus net au moins net.
  - Le décalage OFFERT (comptes gratuits, post X) : le plus net du circuit principal, sinon du Challenger.
  - FIGÉ : un décalage entre dans le journal (coffre privé) la première fois qu'il est signalé, AVANT le début du match,
    avec sa probabilité du moment (vainqueur) ; il n'est plus jamais modifié ni retiré, même s'il ne passe plus le seuil.
  - JUGÉ après le match, dans nos résultats (joueurs_tous) : situations vainqueur → gagné ou perdu, contre la
    probabilité du moment ; sets et jeux → l'issue et la probabilité de clôture des marchés relevés (bilan_derives),
    sinon pas jugé. Abandon : écarté.
  - Le bilan public des décalages (« les décalages tiennent-ils ? ») : par sens (plus souvent, moins souvent) et par
    situation, réel contre annoncé ; « peu de cas » sous MIN_N. Rien n'est conclu avant 30.
  - Une INFORMATION, jamais un conseil : aucun « à jouer », aucune mise, aucun gain affiché. L'algo n'est pas touché.
"""
import datetime as dt
import json
import math
import os
import re

PAQUET = 898
FENETRE_H = 24
MIN_N = 30
MIN_Z = 2.0
PAR_JOUEUR = 2
JUGE_APRES_H = 4
GARDE_JOURS = 400
DERIVES = ('v20', 'p02', 'trois', 'jeux', 'hand', 'set1')
VAINQUEUR = ('tr', 'sf', 'gc')
GROUPES_BILAN = (('vplus', 'Vainqueur · plus souvent', 'Winner · more often'),
                 ('vmoins', 'Vainqueur · moins souvent', 'Winner · less often'),
                 ('sets', '2-0, 0-2 et 3 sets', '2-0, 0-2 and 3 sets'),
                 ('jeux', 'Jeux et 1er set', 'Games and first set'))
SURF = {'Hard': 'Hard', 'Clay': 'Clay', 'Grass': 'Grass'}


def cle(nom):
    import profils_saison as PSA
    return PSA.cle(nom)


def bilan_de(BC, nom):
    k = cle(nom)
    if k in BC:
        return k, BC[k]
    r = ' '.join(reversed(k.split()))
    return (r, BC[r]) if r in BC else (k, None)


def z_score(n, v, ann):
    """L'écart en nombre d'incertitudes (écart type d'une binomiale) ; ann en %."""
    a = min(max(float(ann) / 100, 0.01), 0.99)
    return (float(v) - n * a) / math.sqrt(n * a * (1 - a))


def du_moment(racine, maintenant):
    """{« clé 1|clé 2 »: (tranche 1, tranche 2, p 1, p 2)} : le dernier relevé de la référence avant le début, pour les
    matchs à venir ; p = probabilité rendue juste (marge retirée)."""
    import bilan_cotes as BCM
    bas = maintenant.strftime('%Y-%m-%dT%H:%M')
    haut = (maintenant + dt.timedelta(hours=FENETRE_H + 24)).strftime('%Y-%m-%dT%H:%M')
    out = {}
    for e in BCM.lire_clotures_uid(racine).values():
        debut = str(e.get('commence_time') or '')[:16]
        if not (bas < debut <= haut):
            continue
        pts = [p for p in (e.get('history') or []) if isinstance(p, dict) and BCM._num(p.get('home')) and BCM._num(p.get('away'))]
        kh, ka = cle(e.get('home')), cle(e.get('away'))
        if not pts or not kh or not ka:
            continue
        p = max(pts, key=lambda p: str(p.get('t')))
        ch, ca = float(p['home']), float(p['away'])
        ph = (1 / ch) / (1 / ch + 1 / ca)
        th, ta = BCM.NOMS_TRANCHES[BCM.tranche(ch)], BCM.NOMS_TRANCHES[BCM.tranche(ca)]
        out[f'{kh}|{ka}'] = (th, ta, ph, 1 - ph)
        out[f'{ka}|{kh}'] = (ta, th, 1 - ph, ph)
    return out


def _cas(c):
    return c if isinstance(c, (list, tuple)) and len(c) >= 4 and c[0] else None


def situations(b, tranche, p, m):
    """[(type, paramètre, case [n, v, réel %, annoncé %])] d'un joueur pour ce match (voir la règle)."""
    import bilan_cotes as BCM
    out = []
    for t in b.get('tranches') or []:
        if t[0] == tranche:
            out.append(('tr', tranche, t[1:5]))
    role = 'favori' if p >= 0.5 else 'outsider'
    sf = SURF.get(m.get('surface'))
    S = (b.get('surfaces') or {}).get(sf) if sf else None
    if S and _cas(S.get(role)):
        out.append(('sf', f'{role}|{sf}', S[role]))
    gc = BCM.est_gc(m.get('tournoi') or '', m.get('tour') or '')
    G = b.get('grand_chelem') or {}
    if gc and _cas(G.get(role)):
        out.append(('gc', role, G[role]))
    D = b.get('derives') or {}
    if int(m.get('meilleur_des') or 3) == 3:
        for t in DERIVES:
            x = D.get(t) or {}
            if _cas(x.get('c')):
                out.append((t, '', x['c']))
    return [(t, q, c) for t, q, c in out if _cas(c)]


def du_jour(BC, matchs, moment, maintenant):
    """La liste des décalages du jour (voir la règle), du plus net au moins net."""
    bas, haut = maintenant, maintenant + dt.timedelta(hours=FENETRE_H)
    L = []
    for m in matchs or []:
        if str(m.get('circuit') or '').upper() not in ('ATP', 'WTA', 'CH'):
            continue
        try:
            d = dt.datetime.fromisoformat(str(m.get('debut_utc') or '').replace('Z', '+00:00'))
        except ValueError:
            continue
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        if not (bas < d <= haut):
            continue
        for j, a in ((m.get('home'), m.get('away')), (m.get('away'), m.get('home'))):
            k, b = bilan_de(BC, j)
            x = moment.get(f'{cle(j)}|{cle(a)}')
            if not b or not x:
                continue
            tranche, _, p, _ = x
            P = []
            for t, q, c in situations(b, tranche, p, m):
                n, v, reel, ann = int(c[0]), int(c[1]), float(c[2]), float(c[3])
                if n < MIN_N:
                    continue
                z = z_score(n, v, ann)
                if abs(z) < MIN_Z:
                    continue
                P.append({'id': f"{m['uid']}|{k}|{t}|{q}", 'uid': m['uid'], 'debut': d.strftime('%Y-%m-%dT%H:%MZ'),
                          'tournoi': m.get('tournoi') or '', 'circuit': str(m.get('circuit')).upper(),
                          'joueur': j, 'adv': a, 'cle': k, 'type': t, 'q': q, 'n': n, 'v': v, 'reel': round(reel, 1),
                          'ann': round(ann, 1), 'pts': round(reel - ann, 1), 'z': round(z, 2), 'sens': '+' if z > 0 else '-',
                          'p0': round(p, 4) if t in VAINQUEUR else None, 'role': 'favori' if p >= 0.5 else 'outsider'})
            P.sort(key=lambda e: -abs(e['z']))
            L += P[:PAR_JOUEUR]
    L.sort(key=lambda e: (-abs(e['z']), e['debut']))
    return L


def offert(L):
    """Le décalage offert : le plus net du circuit principal, sinon du Challenger (L est trié)."""
    for e in L:
        if e['circuit'] in ('ATP', 'WTA'):
            return e
    return L[0] if L else None


# --------------------------------------------------------------------------------------------------- le journal
def figer(journal, L, maintenant):
    """Ajoute au journal les décalages nouveaux d'un match pas encore commencé. Rend le nombre d'ajouts."""
    E = journal.setdefault('entrees', {})
    n = 0
    t = maintenant.strftime('%Y-%m-%dT%H:%MZ')
    for e in L:
        if e['id'] in E or e['debut'] <= t:
            continue
        E[e['id']] = {**{k: e[k] for k in ('uid', 'debut', 'tournoi', 'circuit', 'joueur', 'adv', 'cle', 'type', 'q', 'n', 'v',
                                           'reel', 'ann', 'pts', 'z', 'sens', 'p0', 'role')}, 'fige': t}
        n += 1
    return n


def _resultat(R, joueur, adv, debut):
    """(gagné 0|1, score) dans nos résultats, à 2 jours près, ou None."""
    import bilan_cotes as BCM
    k, ka = BCM._cle_resultats(joueur, R), BCM._cle_resultats(adv, R)
    if not k or not ka:
        return None
    j0 = dt.date.fromisoformat(debut[:10])
    for x in R.hist.get(k, ()):
        try:
            if x[6] == ka and abs((dt.date.fromisoformat(x[0]) - j0).days) <= 2:
                return int(bool(x[7])), str(x[8] or '')
        except (ValueError, IndexError, TypeError):
            continue
    return None


def juger(journal, R, derives_lignes, maintenant):
    """Juge les décalages des matchs finis (voir la règle). derives_lignes : bilan_derives.lignes(E, R). Rend le nombre."""
    import bilan_cotes as BCM
    import bilan_derives as BDM
    lim = (maintenant - dt.timedelta(hours=JUGE_APRES_H)).strftime('%Y-%m-%dT%H:%MZ')
    D = {}
    for jour, kh, ka, _, ev in derives_lignes or []:
        D[(frozenset((kh, ka)), jour)] = (kh, ev)
    n = 0
    for e in (journal.get('entrees') or {}).values():
        if 'res' in e or e['debut'] > lim:
            continue
        r = _resultat(R, e['joueur'], e['adv'], e['debut'])
        if r is None:
            if e['debut'] < (maintenant - dt.timedelta(days=7)).strftime('%Y-%m-%dT%H:%MZ'):
                e['res'] = {'void': 'introuvable'}
                n += 1
            continue
        if re.search(r'(?i)\bret|\bab\b|w/o|\bdef', r[1]):
            e['res'] = {'void': 'abandon'}
            n += 1
            continue
        if e['type'] in VAINQUEUR:
            if e.get('p0') is None:
                continue
            e['res'] = {'r': r[0], 'p': e['p0']}
            n += 1
            continue
        k, ka = BCM._cle_resultats(e['joueur'], R), BCM._cle_resultats(e['adv'], R)
        j0 = dt.date.fromisoformat(e['debut'][:10])
        trouve = None
        for dj in (0, -1, 1, -2, 2):
            x = D.get((frozenset((k, ka)), j0 + dt.timedelta(days=dj)))
            if x:
                trouve = x
                break
        if not trouve:
            if e['debut'] < (maintenant - dt.timedelta(days=7)).strftime('%Y-%m-%dT%H:%MZ'):
                e['res'] = {'void': 'sans marché'}
                n += 1
            continue
        k1, ev = trouve
        vu = BDM._cote(ev, 'h' if k1 == k else 'a')
        if e['type'] in vu:
            e['res'] = {'r': int(vu[e['type']][0]), 'p': round(float(vu[e['type']][1]), 4)}
        else:
            e['res'] = {'void': 'sans marché'}
        n += 1
    return n


def nettoyer(journal, maintenant):
    lim = (maintenant - dt.timedelta(days=GARDE_JOURS)).strftime('%Y-%m-%d')
    E = journal.get('entrees') or {}
    for i in [i for i, e in E.items() if e['debut'][:10] < lim]:
        del E[i]


def _groupe(e):
    if e['type'] in VAINQUEUR:
        return 'vplus' if e['sens'] == '+' else 'vmoins'
    return 'sets' if e['type'] in ('v20', 'p02', 'trois') else 'jeux'


def _ligne(L):
    n = len(L)
    if not n:
        return None
    v = sum(e['res']['r'] for e in L)
    a = sum(e['res']['p'] for e in L)
    return {'n': n, 'v': v, 'reel': round(100 * v / n, 1), 'ann': round(100 * a / n, 1), 'peu': n < MIN_N}


def bilan(journal):
    """Le bilan des décalages jugés : par sens et par situation, réel contre annoncé."""
    J = [e for e in (journal.get('entrees') or {}).values() if 'r' in (e.get('res') or {})]
    depuis = min((e['fige'][:10] for e in (journal.get('entrees') or {}).values()), default=None)
    return {'depuis': depuis, 'n': len(J),
            'plus': _ligne([e for e in J if e['sens'] == '+']), 'moins': _ligne([e for e in J if e['sens'] == '-']),
            'groupes': [{'g': g, 'fr': fr, 'en': en, **(_ligne([e for e in J if _groupe(e) == g]) or {'n': 0})}
                        for g, fr, en in GROUPES_BILAN]}


def libre(L):
    """La version des comptes gratuits : le décalage offert en entier ; des autres, l'heure, le tournoi, le sens et
    l'écart seulement (ni joueur, ni situation)."""
    o = offert(L)
    return {'offert': o, 'total': len(L), 'plus': sum(1 for e in L if e['sens'] == '+'),
            'autres': [{'debut': e['debut'], 'tournoi': e['tournoi'], 'circuit': e['circuit'], 'sens': e['sens'], 'pts': e['pts']}
                       for e in L if e is not o]}


def construire(BC, matchs, racine, dossier, R=None, journal_prec=None, maintenant=None, journal=print):
    """Écrit dossier/{jour,libre,journal}.json (coffre privé). Rend la liste du jour."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    J = {}
    if journal_prec and os.path.isfile(journal_prec):
        try:
            with open(journal_prec, encoding='utf-8') as f:
                J = json.load(f) or {}
        except (OSError, ValueError):
            J = {}
    L = du_jour(BC, matchs, du_moment(racine, maintenant), maintenant)
    a = figer(J, L, maintenant)
    jg = 0
    if R is not None:
        try:
            import bilan_derives as BDM
            jg = juger(J, R, BDM.lignes(BDM.lire(racine), R), maintenant)
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            journal(f'::warning::décalages non jugés : {type(x).__name__} {x}')
    nettoyer(J, maintenant)
    B = bilan(J)
    maj = maintenant.strftime('%Y-%m-%dT%H:%MZ')
    os.makedirs(dossier, exist_ok=True)
    for nom, d in (('jour.json', {'maj': maj, 'liste': L, 'bilan': B}), ('libre.json', {'maj': maj, **libre(L), 'bilan': B}),
                   ('journal.json', J)):
        with open(os.path.join(dossier, nom), 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    journal(f'Décalages du jour : {len(L)} ({a} nouveaux figés, {jg} jugés, {B["n"]} au bilan)')
    return L
