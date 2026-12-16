#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/bilan_prix_basket.py — paquet 1042 (16/12/2026, Lucas : « la même carte pour le basket », qui « s'allume toute
seule » quand il y a assez de matchs). LE BILAN DE CHAQUE ÉQUIPE FACE À SES PRIX DE FIN, pour la carte « Leur passé à ce
prix » de la fiche d'un match de basket (accès Plus). Le pendant de scripts/bilan_cotes.py (tennis, paquet 875).

Une INFORMATION sur le passé, jamais un conseil : aucune sélection, aucun gain, aucun rendement. L'algo n'est pas
touché (son % ne dépend d'aucun prix). La source des prix n'est jamais nommée, et aucun prix ne sort d'ici : seulement
des tranches, des nombres de matchs et des pourcentages.

RÈGLE ÉCRITE AVANT LE CODE
  - Prix : la collecte privée du coffre (scripts/cotes_basket.py, prive/basket/cotes/AAAA-MM.json, depuis le
    12/12/2026) : NBA, EuroLeague, EuroCup. Le prix de fin d'un match = son dernier relevé, et seulement s'il est
    fiable (cotes_basket.fiable : pris au plus 35 minutes avant le début). Deux prix entre 1 et 100, dont la somme des
    inverses reste entre 1,00 et 1,15 (sinon ce n'est pas le prix du vainqueur du match : écarté).
  - Résultats : les feuilles du dépôt (basket/brut/E|U<saison>.json.gz, basket/nba/brut/NBA<saison>.json.gz).
  - RATTACHEMENT PRUDENT prix ↔ résultat : la même paire d'équipes, à 1 jour près (et à moins de 18 h d'écart entre
    l'heure du relevé et celle de la feuille : deux soirs de suite ne se confondent pas), sinon rien.
      · Un nom du fournisseur désigne une équipe si, parmi les équipes de la compétition vues dans les résultats à un
        an près, elle est la SEULE à partager le plus de mots avec lui (à égalité : la seule qui porte exactement ce
        nom), et si tous ses mots s'y retrouvent ou qu'au moins deux mots sont communs (« Istanbul » seul, « Tel
        Aviv » seul : rien).
      · Deux résultats possibles pour un même relevé : le plus proche en heure ; à égalité, rien. Un résultat ne sert
        qu'une fois.
  - Pour chaque équipe d'une compétition et chaque match rattaché : son prix de fin et le % qu'il annonçait, marge
    retirée (p = (1/c) / (1/c + 1/c_adversaire)).
  - Mêmes tranches et même forme de case que le tennis (bilan_cotes.NOMS_TRANCHES, bilan_cotes._case) :
    [matchs, victoires, % réel, % annoncé]. Une case de moins de 10 matchs n'est pas écrite (c'est ainsi que la carte
    « s'allume toute seule ») ; sous 30 : « peu de matchs », rien n'est conclu. Aussi : en favori, en outsider.
  - LE PRIX DU MOMENT : pour chaque match à venir (début dans les 72 h) ou commencé depuis moins de 72 h, la TRANCHE
    du dernier relevé d'avant le début de chaque équipe — jamais le prix lui-même (mêmes noms d'équipes que ci-dessus).
  - Sans accès Plus, le worker ne donne que « libre » : pour ces matchs, si la carte a quelque chose à montrer (oui ou
    non), et pour chaque équipe les noms des tranches qui ont au moins 10 matchs. Aucun bilan, aucune tranche du moment.

Le fichier va au coffre privé (prive/site/bilan_cotes/basket.json), que le worker ne sert qu'à l'accès Plus
(/bc/basket.json, workers/algo/worker.js : bilanCotes). Les journaux d'Actions sont publics : le workflow lance ce
script sous scripts/discret.py ; il n'écrit de toute façon aucun prix (des nombres, et les noms d'équipes non reconnus).

Usage : python basket/bilan_prix_basket.py [dossier brut] [--local DOSSIER des relevés] [--sortie FICHIER]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
import bilan_cotes as BC  # noqa: E402 — mêmes tranches, même forme de case que le tennis
import cotes_basket as CB  # noqa: E402 — fiable() : la règle de la collecte

PAQUET = 1042
PREFIXE = CB.PREFIXE                                   # prive/basket/cotes/
CLE_SORTIE = 'prive/site/bilan_cotes/basket.json'
COMPS = {'nba': 'N', 'euroleague': 'E', 'eurocup': 'U'}
JOURS_MAX = 1                # rattachement : la même paire à 1 jour près
HEURES_MAX = 18              # … et à moins de 18 h entre le début du relevé et celui de la feuille
HORIZON_H = 72               # prix du moment : matchs qui commencent dans les 72 h
GARDE_H = 72                 # … et un match commencé reste 72 h, figé à son dernier relevé d'avant le début
EQUIPES_JOURS = 370          # équipes candidates d'un nom : vues dans les résultats de la compétition à 370 jours près
SOMME_MAX = 1.15             # 1/prix + 1/prix adverse au plus (au-delà : pas le prix du vainqueur)
UTC = dt.timezone.utc
MOIS = {m: i + 1 for i, m in enumerate(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'))}

# Mots qui ne désignent aucune équipe ; écritures d'un même mot ; noms à réécrire en entier.
GENERIQUES = {'bc', 'fc', 'bk', 'kk', 'sk', 'cb', 'as', 'bb', 'club', 'basket', 'basketball', 'the', 'de'}
SYNONYMES = {'milano': 'milan', 'munchen': 'munich', 'muenchen': 'munich', 'beograd': 'belgrade', 'venezia': 'venice',
             'olympiakos': 'olympiacos', 'pireus': 'piraeus', 'athina': 'athens', 'athenes': 'athens', 'bologne': 'bologna'}
REECRIRE = (('red star', 'crvena zvezda'), ('etoile rouge', 'crvena zvezda'))
# NBA : les noms des franchises (codes des feuilles du dépôt, comme basket/nba/etude_nba.NOMS_EQUIPES — vérifié par un test)
NOMS_NBA = {'ATL': ('Atlanta Hawks',), 'BOS': ('Boston Celtics',), 'BKN': ('Brooklyn Nets',), 'CHA': ('Charlotte Hornets',),
            'CHI': ('Chicago Bulls',), 'CLE': ('Cleveland Cavaliers',), 'DAL': ('Dallas Mavericks',), 'DEN': ('Denver Nuggets',),
            'DET': ('Detroit Pistons',), 'GS': ('Golden State Warriors',), 'HOU': ('Houston Rockets',), 'IND': ('Indiana Pacers',),
            'LAC': ('Los Angeles Clippers', 'LA Clippers'), 'LAL': ('Los Angeles Lakers', 'LA Lakers'),
            'MEM': ('Memphis Grizzlies',), 'MIA': ('Miami Heat',), 'MIL': ('Milwaukee Bucks',), 'MIN': ('Minnesota Timberwolves',),
            'NO': ('New Orleans Pelicans',), 'NY': ('New York Knicks',), 'OKC': ('Oklahoma City Thunder',), 'ORL': ('Orlando Magic',),
            'PHI': ('Philadelphia 76ers',), 'PHX': ('Phoenix Suns',), 'POR': ('Portland Trail Blazers',), 'SAC': ('Sacramento Kings',),
            'SA': ('San Antonio Spurs',), 'TOR': ('Toronto Raptors',), 'UTAH': ('Utah Jazz',), 'WSH': ('Washington Wizards',)}


# ------------------------------------------------------------------------------------------------- résultats
def _lire_gz(chemin):
    try:
        with gzip.open(chemin, 'rt', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, EOFError):
        return {}


def resultats_europe(dossier):
    """Les matchs joués d'EuroLeague (E) et d'EuroCup (U) : [{c, quand (UTC, à l'heure près), dom, ext, noms, gagne_dom}].
    L'heure des feuilles est une heure d'Europe centrale : on retire 1 h (à 1 h près l'été ; elle ne sert qu'à choisir
    le plus proche de deux matchs de la même paire)."""
    out = []
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20[0-9][0-9].json.gz'))):
        c = os.path.basename(f)[0]
        for r in _lire_gz(f).get('resultats') or []:
            if not isinstance(r, dict) or str(r.get('played') or '').lower() != 'true':
                continue
            m = re.match(r'^([A-Z][a-z]{2})\s+(\d{1,2}),\s*(\d{4})', str(r.get('date') or '').strip())
            h = re.match(r'^(\d{1,2}):(\d{2})', str(r.get('time') or '').strip())
            try:
                pd_, pe = int(r['homescore']), int(r['awayscore'])
                q = dt.datetime(int(m.group(3)), MOIS[m.group(1)], int(m.group(2)), int(h.group(1)) if h else 19,
                                int(h.group(2)) if h else 0, tzinfo=UTC) - dt.timedelta(hours=1)
            except (AttributeError, KeyError, TypeError, ValueError):
                continue
            if pd_ == pe or not r.get('homecode') or not r.get('awaycode') or r['homecode'] == r['awaycode']:
                continue
            out.append({'c': c, 'quand': q, 'dom': str(r['homecode']), 'ext': str(r['awaycode']),
                        'noms': {str(r['homecode']): (str(r.get('hometeam') or ''),), str(r['awaycode']): (str(r.get('awayteam') or ''),)},
                        'gagne_dom': pd_ > pe})
    return out


def resultats_nba(dossier):
    """Les matchs joués de NBA : même forme, c = « N » ; les noms viennent de NOMS_NBA (codes des feuilles)."""
    out = []
    for f in sorted(glob.glob(os.path.join(dossier, 'NBA20[0-9][0-9].json.gz'))):
        for b in (_lire_gz(f).get('matchs') or {}).values():
            if not isinstance(b, dict):
                continue
            q = _quand(b.get('date'))
            try:
                pd_, pe = int(b['pd']), int(b['pe'])
            except (KeyError, TypeError, ValueError):
                continue
            d, e = str(b.get('dom') or ''), str(b.get('ext') or '')
            if q is None or pd_ == pe or min(pd_, pe) < 50 or not d or not e or d == e:
                continue
            out.append({'c': 'N', 'quand': q, 'dom': d, 'ext': e, 'noms': {d: NOMS_NBA.get(d, ()), e: NOMS_NBA.get(e, ())}, 'gagne_dom': pd_ > pe})
    return out


def lire_resultats(brut):
    """Tous les résultats du dépôt : basket/brut (Europe) et basket/nba/brut (NBA), triés par date."""
    R = resultats_europe(brut) + resultats_nba(os.path.join(os.path.dirname(os.path.abspath(brut)), 'nba', 'brut'))
    R.sort(key=lambda r: (r['quand'], r['c'], r['dom']))
    return R


# ------------------------------------------------------------------------------------------------- noms d'équipes
def jetons(nom):
    """« Maccabi Playtika Tel-Aviv BC » → {'maccabi', 'playtika', 'tel', 'aviv'} (sans accents, sans mots génériques)."""
    s = unicodedata.normalize('NFD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    s = ' '.join(re.sub(r'[^a-z0-9]+', ' ', s).split())
    for a, b in REECRIRE:
        s = re.sub(rf'\b{a}\b', b, s)
    return {SYNONYMES.get(t, t) for t in s.split()} - GENERIQUES


def code_de(nom, equipes):
    """Le code de l'équipe que désigne un nom du fournisseur, parmi equipes ({code: (noms connus…)}), ou None.
    L'équipe doit être la seule à partager le plus de mots avec le nom (à égalité : la seule dont le nom est exactement
    celui-là) ; et tous les mots du nom doivent s'y retrouver, ou au moins deux mots être communs."""
    J = jetons(nom)
    if not J:
        return None
    S = {}
    for code, noms in (equipes or {}).items():
        for n in noms or ():
            V = jetons(n)
            x = (len(J & V), J == V, J <= V)
            if x[0] and x > S.get(code, (0, False, False)):
                S[code] = x
    if not S:
        return None
    haut = max(x[:2] for x in S.values())                   # le plus de mots communs ; à égalité, le nom exact d'abord
    mieux = [c for c, x in S.items() if x[:2] == haut]
    if len(mieux) != 1:
        return None
    return mieux[0] if S[mieux[0]][2] or haut[0] >= 2 else None


def _equipes(R):
    """{code: (noms…)} des équipes d'une liste de résultats."""
    E = collections.defaultdict(set)
    for r in R:
        for code, noms in r['noms'].items():
            E[code].update(n for n in noms if n)
    return {c: tuple(sorted(n)) for c, n in E.items()}


# ------------------------------------------------------------------------------------------------- prix
def _quand(iso):
    """« 2026-12-15T19:00:00Z », « 2026-12-15T19:00Z » → datetime UTC, ou None."""
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})', str(iso or ''))
    if not m:
        return None
    try:
        return dt.datetime(*(int(x) for x in m.groups()), tzinfo=UTC)
    except ValueError:
        return None


def _prix(p):
    """(prix home, prix away) d'un relevé, ou None s'ils ne sont pas ceux d'un vainqueur de match."""
    try:
        h, a = float(p['home']), float(p['away'])
    except (KeyError, TypeError, ValueError):
        return None
    if not (1.0 < h < 100 and 1.0 < a < 100) or not (1.0 <= 1 / h + 1 / a <= SOMME_MAX):
        return None
    return h, a


def dernier_releve(e):
    """Le dernier relevé d'avant le début d'un match : (prix home, prix away), ou None."""
    debut = _quand(e.get('commence_time'))
    pts = [(q, p) for p in (e.get('history') or []) if isinstance(p, dict) for q in [_quand(p.get('t'))] if q and debut and q <= debut]
    return _prix(max(pts, key=lambda x: x[0])[1]) if pts else None


def prix_de_fin(e):
    """Le prix de fin (home, away) d'un match, seulement s'il est fiable (règle de la collecte), ou None."""
    try:
        if not CB.fiable(e):
            return None
    except (KeyError, TypeError, AttributeError):
        return None
    return dernier_releve(e)


def entrees(docs):
    """[(identifiant, entrée)] des documents mensuels du coffre ({identifiant: entrée}), compétitions connues seulement."""
    out = []
    for d in docs or []:
        for fid, e in (d.items() if isinstance(d, dict) else ()):
            if isinstance(e, dict) and e.get('comp') in COMPS and _quand(e.get('commence_time')):
                out.append((str(fid), e))
    return out


def _index(R):
    """Les résultats rangés par (compétition, jour), et par compétition."""
    par_jour, par_comp = collections.defaultdict(list), collections.defaultdict(list)
    for i, r in enumerate(R):
        par_jour[(r['c'], r['quand'].date())].append((i, r))
        par_comp[r['c']].append(r)
    return par_jour, par_comp


def _equipes_autour(par_comp, c, debut, memo):
    """{code: (noms…)} des équipes de la compétition vues dans les résultats à EQUIPES_JOURS jours près du mois du match."""
    cle = (c, debut.year, debut.month)
    if cle not in memo:
        pivot = dt.datetime(debut.year, debut.month, 15, tzinfo=UTC)
        marge = dt.timedelta(days=EQUIPES_JOURS + 16)
        memo[cle] = _equipes([r for r in par_comp[c] if abs(r['quand'] - pivot) <= marge])
    return memo[cle]


def rattacher(E, R):
    """Prix de fin ↔ résultats (voir la règle). → (lignes, compte) ; ligne = (date, compétition, code du vainqueur, code
    du perdant, prix du vainqueur, prix du perdant) ; compte : des nombres, et les noms non reconnus (sans aucun prix)."""
    par_jour, par_comp = _index(R)
    memo = {}
    compte = {'entrees': len(E), 'commences': 0, 'fiables': 0, 'rattaches': collections.Counter(), 'inconnus': collections.Counter()}
    cands = []
    for fid, e in E:
        c, debut = COMPS[e['comp']], _quand(e['commence_time'])
        px = prix_de_fin(e)
        if px is None:
            continue
        compte['fiables'] += 1
        proches = [x for j in range(-JOURS_MAX, JOURS_MAX + 1) for x in par_jour.get((c, debut.date() + dt.timedelta(days=j)), ())]
        if not proches:
            continue                                        # pas encore de résultat ces jours-là : rien à dire
        compte['commences'] += 1
        eq = _equipes_autour(par_comp, c, debut, memo)
        kh, ka = code_de(e.get('home'), eq), code_de(e.get('away'), eq)
        for nom, k in ((e.get('home'), kh), (e.get('away'), ka)):
            if not k:
                compte['inconnus'][(c, str(nom or '?'))] += 1
        if not kh or not ka or kh == ka:
            continue
        for i, r in proches:
            if {r['dom'], r['ext']} == {kh, ka} and abs((r['quand'] - debut).total_seconds()) <= HEURES_MAX * 3600:
                cands.append((abs((r['quand'] - debut).total_seconds()), fid, i, kh, ka, px))
    # le plus proche d'abord ; un résultat et un relevé ne servent qu'une fois ; à égalité d'écart : rien
    cands.sort(key=lambda x: (x[0], x[1], x[2]))
    egal = collections.Counter((x[1], x[0]) for x in cands)
    pris_f, pris_r, lignes = set(), set(), []
    for ecart, fid, i, kh, ka, px in cands:
        if fid in pris_f or i in pris_r:
            continue
        pris_f.add(fid)
        if egal[(fid, ecart)] > 1:
            continue                                        # deux résultats aussi proches l'un que l'autre : rien
        pris_r.add(i)
        r = R[i]
        gagne_h = (r['dom'] == kh) == r['gagne_dom']
        lignes.append((r['quand'].date(), r['c'], kh if gagne_h else ka, ka if gagne_h else kh, px[0] if gagne_h else px[1], px[1] if gagne_h else px[0]))
        compte['rattaches'][r['c']] += 1
    lignes.sort()
    return lignes, compte


# ------------------------------------------------------------------------------------------------- bilans
def calculer(lignes):
    """{compétition: {code: bilan}} ; bilan = {n, depuis, jusqu, tranches: [[tranche, matchs, victoires, % réel, % annoncé]],
    favori, outsider} — une case de moins de 10 matchs n'est pas écrite, une équipe sans aucune case non plus."""
    par = collections.defaultdict(list)
    for d, c, kw, kl, cw, cl in lignes:
        pw = (1 / cw) / (1 / cw + 1 / cl)
        par[(c, kw)].append((d, cw, pw, 1, cw < cl))
        par[(c, kl)].append((d, cl, 1 - pw, 0, cl < cw))
    out = collections.defaultdict(dict)
    for (c, k), M in par.items():
        M.sort(key=lambda x: x[0])
        duo = lambda L: [(x[3], x[2]) for x in L]   # noqa: E731
        T = [BC._case(duo([x for x in M if BC.tranche(x[1]) == i])) for i in range(len(BC.NOMS_TRANCHES))]
        b = {'n': len(M), 'depuis': M[0][0].isoformat(), 'jusqu': M[-1][0].isoformat(),
             'tranches': [[BC.NOMS_TRANCHES[i]] + t for i, t in enumerate(T) if t],
             'favori': BC._case(duo([x for x in M if x[4]])), 'outsider': BC._case(duo([x for x in M if not x[4]]))}
        if b['tranches'] or b['favori'] or b['outsider']:
            out[c][k] = b
    return dict(out)


def du_moment(E, R, maintenant):
    """Le prix du moment : {« compétition|code 1|code 2 »: [[début, tranche 1, tranche 2], …]} (dans les deux ordres)
    pour les matchs à venir (HORIZON_H) ou commencés depuis moins de GARDE_H — la tranche, jamais le prix."""
    bas, haut = maintenant - dt.timedelta(hours=GARDE_H), maintenant + dt.timedelta(hours=HORIZON_H)
    par_comp, memo = _index(R)[1], {}
    out = collections.defaultdict(list)
    for _, e in E:
        debut = _quand(e['commence_time'])
        if not (bas < debut <= haut):
            continue
        px = dernier_releve(e)
        c = COMPS[e['comp']]
        eq = _equipes_autour(par_comp, c, debut, memo)
        kh, ka = code_de(e.get('home'), eq), code_de(e.get('away'), eq)
        if px is None or not kh or not ka or kh == ka:
            continue
        d = debut.strftime('%Y-%m-%dT%H:%MZ')
        th, ta = BC.NOMS_TRANCHES[BC.tranche(px[0])], BC.NOMS_TRANCHES[BC.tranche(px[1])]
        if not any(x[0] == d for x in out[f'{c}|{kh}|{ka}']):
            out[f'{c}|{kh}|{ka}'].append([d, th, ta])
            out[f'{c}|{ka}|{kh}'].append([d, ta, th])
    return {k: sorted(v) for k, v in sorted(out.items())}


def version_libre(equipes, actuel):
    """Ce que le worker donne sans accès Plus : si la carte a quelque chose à montrer pour chaque match du moment, et les
    noms des tranches écrites de chaque équipe. Aucun bilan, aucune tranche du moment."""
    a = lambda c, k, tr: any(t[0] == tr for t in ((equipes.get(c) or {}).get(k) or {}).get('tranches') or [])   # noqa: E731
    pret = {}
    for cle, L in actuel.items():
        c, k1, k2 = cle.split('|')
        pret[cle] = [[d, 1 if a(c, k1, t1) or a(c, k2, t2) else 0] for d, t1, t2 in L]
    cases = {f'{c}:{k}': [t[0] for t in b['tranches']] for c, B in sorted(equipes.items()) for k, b in sorted(B.items()) if b.get('tranches')}
    return {'pret': pret, 'cases': cases}


def construire(docs, R, maintenant):
    """Le document du coffre et le compte du rattachement."""
    E = entrees(docs)
    lignes, compte = rattacher(E, R)
    equipes = calculer(lignes)
    actuel = du_moment(E, R, maintenant)
    doc = {'paquet': PAQUET, 'maj': maintenant.strftime('%Y-%m-%dT%H:%MZ'), 'tranches': list(BC.NOMS_TRANCHES),
           'min_case': BC.MIN_CASE, 'fiable': BC.FIABLE, 'n': {c: compte['rattaches'].get(c, 0) for c in sorted(COMPS.values())},
           'equipes': equipes, 'actuel': actuel, 'libre': version_libre(equipes, actuel)}
    return doc, compte


def journal(doc, compte):
    """Les lignes du journal : des nombres, et les noms d'équipes non reconnus — jamais un prix."""
    n = doc['n']
    L = [f"bilan prix basket : {compte['entrees']} matchs relevés, {compte['fiables']} prix de fin fiables, "
         f"{compte['commences']} avec des résultats à 1 jour près, {sum(n.values())} rattachés "
         f"(NBA {n.get('N', 0)}, EuroLeague {n.get('E', 0)}, EuroCup {n.get('U', 0)})",
         f"bilan prix basket : {sum(len(B) for B in doc['equipes'].values())} équipes avec au moins une case, "
         f"{sum(len(b['tranches']) for B in doc['equipes'].values() for b in B.values())} tranches écrites, "
         f"{len(doc['actuel']) // 2} matchs du moment, {sum(1 for L_ in doc['libre']['pret'].values() for x in L_ if x[1]) // 2} avec une carte"]
    if compte['inconnus']:
        L.append(f"bilan prix basket : {len(compte['inconnus'])} noms non reconnus (rien de rattaché pour eux) : "
                 + ' ; '.join(f'{c} « {nom} » ×{k}' for (c, nom), k in compte['inconnus'].most_common(40)))
    return L


# ------------------------------------------------------------------------------------------------- coffre
def lire_coffre(cf):
    """Les documents mensuels du coffre (prive/basket/cotes/AAAA-MM.json)."""
    docs = []
    for x in cf.list(PREFIXE):
        cle = x[0] if isinstance(x, (tuple, list)) else x
        if re.search(r'/\d{4}-\d{2}\.json$', str(cle)):
            try:
                docs.append(json.loads(cf.get(cle) or b'{}'))
            except ValueError:
                pass
    return docs


def lire_local(dossier):
    docs = []
    for p in sorted(glob.glob(os.path.join(dossier, '[0-9][0-9][0-9][0-9]-[0-9][0-9].json'))):
        try:
            with open(p, encoding='utf-8') as f:
                docs.append(json.load(f))
        except (OSError, ValueError):
            pass
    return docs


def main(argv=None, maintenant=None, cf=None):
    args = list(sys.argv[1:] if argv is None else argv)

    def option(nom):
        if nom in args:
            i = args.index(nom)
            v = args[i + 1] if i + 1 < len(args) else None
            del args[i:i + 2]
            return v
        return None
    local, sortie = option('--local'), option('--sortie')
    brut = args[0] if args else os.path.join(ICI, 'brut')
    maintenant = maintenant or dt.datetime.now(UTC)
    if local:
        docs = lire_local(local)
    else:
        if cf is None:
            import r2_io
            cf = r2_io.client(quiet=True)
        if cf is None:
            print('::warning::bilan prix basket : coffre R2 indisponible, rien fait')
            return 0
        docs = lire_coffre(cf)
    doc, compte = construire(docs, lire_resultats(brut), maintenant)
    texte = json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    if sortie:
        with open(sortie, 'w', encoding='utf-8') as f:
            f.write(texte)
    elif cf is not None:
        cf.put(CLE_SORTIE, texte.encode('utf-8'))
    for l_ in journal(doc, compte):
        print(l_)
    return 0


if __name__ == '__main__':
    sys.exit(main())
