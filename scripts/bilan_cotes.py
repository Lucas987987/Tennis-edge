#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bilan_cotes.py — paquet 875 (11/12/2026). LE BILAN DE CHAQUE JOUEUR FACE À SES COTES, pour l'accès Plus.

La demande (Lucas, 11/12/2026, après un post X : « A big part of my tennis strategy is looking at how players perform
to their historical odds. Is there anywhere else this information is available? ») : « donner l'information : quand
tel joueur a une cote de tant, il gagne tant de fois ». Une INFORMATION, jamais un conseil : aucun « à jouer », aucune
sélection, aucun gain ou rendement affiché. L'algo n'est pas touché (il reste indépendant des cotes).

RÈGLE ÉCRITE AVANT LE CODE
  - Source : historique/tennis_data.csv.gz (tennis-data.co.uk : ATP et WTA, circuit principal, depuis 2010 ; cote de
    CLÔTURE Pinnacle des deux joueurs), tenu à jour chaque semaine (scripts/maj_tennis_data.py). Pas de Challenger
    ni d'ITF (la source ne les couvre pas). Seuls les matchs terminés avec les deux cotes.
  - Pour chaque joueur et chaque match : sa cote de clôture, et le % qu'elle annonçait, marge retirée
    (p = (1/c) / (1/c + 1/c_adversaire)).
  - Tranches de SA cote : 1,01–1,25 · 1,25–1,50 · 1,50–1,80 · 1,80–2,20 · 2,20–3,00 · 3,00–5,00 · 5,00 et plus. Par
    tranche : matchs, victoires, % de victoires réel, % annoncé moyen. Aussi : en favori (cote < cote adverse) et en
    outsider, toutes surfaces puis surface par surface (dur, terre, gazon), et sur les 24 derniers mois.
  - Une case de moins de MIN_CASE (10) matchs n'est pas montrée ; moins de 30 : marquée « peu de matchs » (rien n'est
    conclu sous 30).
  - Noms : « Bublik A. » (source) relié à la page du joueur seulement si UNE seule page répond à ce nom de famille +
    initiale sur ce circuit (sinon rien : jamais de rapprochement douteux).
  - 875 B (Lucas : « récupère tout ce que tu peux, il nous faut un max d'informations ») : AUSSI nos propres clôtures
    (pipeline du Lab, depuis juin 2026 : closing_lines/closing_lines_AAAA-MM.jsonl et closing_lines.json, rapatriés du
    coffre privé ; cote de clôture des deux joueurs = clv_home/clv_away « close », sinon le dernier relevé avant le
    début), Challenger et WTA 125 compris. Le vainqueur, le niveau et la surface viennent de NOS résultats
    (scripts/joueurs_tous.py), le match étant retrouvé chez le joueur contre le même adversaire à 2 jours près ; un
    match déjà dans tennis-data (même paire à 2 jours près) n'est pas compté deux fois ; pas d'ITF.
  - En plus des tranches : en favori / en outsider par niveau (circuit principal, Challenger) et saison par saison.
  - 878 (Lucas : mouvement de la cote, marge des books, ouverture contre résultat, surcoté / sous-coté) — la cote de
    référence n'est jamais nommée ; la marge est la MOYENNE des books, sans nom :
      · mouvement : sa cote, ouverture → clôture (nos relevés seulement) : variation moyenne, part des matchs où elle
        baisse d'au moins 2 %, et son bilan quand elle baisse (ou monte) d'au moins 5 % ;
      · ouverture contre résultat : % annoncé à l'ouverture, à la clôture, et % réel, sur les mêmes matchs ;
      · marge : marge moyenne des books sur ses matchs (tennis-data : cotes moyennes AvgW / AvgL ; nos relevés :
        simulateur/marche_matchs.json.gz, privé) contre la marge moyenne de tous les matchs du même niveau ;
      · surcoté / sous-coté : victoires réelles contre victoires annoncées (somme des % de clôture) et l'écart en
        erreurs types z ; affiché à partir de FIABLE (30) matchs, « dans le hasard » sous |z| = 2.
  - 882 (Lucas : « 1-2-3-4 », avant l'Open d'Australie) : EN GRAND CHELEM — les matchs des quatre Grands Chelems
    (tableau final, qualifications exclues ; 5 sets chez les hommes) : en favori, en outsider et tranche par tranche, à
    côté du reste du circuit principal ; et dans le tableau de tout le circuit, « ATP Grand Chelem » et « WTA Grand
    Chelem ».
Les fichiers partent dans _site/bilan_cotes/ (→ coffre privé prive/site/bilan_cotes/, jamais GitHub Pages), un par
première lettre de la clé du joueur ; le worker ne les sert qu'à l'accès Plus (/bilan_cotes/<lettre>.json).
"""
import collections
import csv
import datetime as dt
import gzip
import io
import json
import os
import re
import unicodedata

PAQUET = 875
TRANCHES = (1.25, 1.50, 1.80, 2.20, 3.00, 5.00)
NOMS_TRANCHES = ('1,01–1,25', '1,25–1,50', '1,50–1,80', '1,80–2,20', '2,20–3,00', '3,00–5,00', '5,00+')
MIN_CASE = 10
FIABLE = 30
RECENT_MOIS = 24
SURFACES = ('Hard', 'Clay', 'Grass')
GC = re.compile(r'^(australianopen|frenchopen|rolandgarros|usopen|wimbledon)$')


def est_gc(tournoi, tour=''):
    """882 : un match du tableau final d'un Grand Chelem (« Q » = qualifications, exclues)."""
    return bool(GC.match(_norm(tournoi or ''))) and tour != 'Q'


def _norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)


def cle_source(nom):
    """« De Minaur A. » → ('deminaur', 'a') ; « Struff J.L. » → ('struff', 'j') ; None si illisible."""
    p = str(nom or '').strip().split()
    if len(p) < 2 or not re.match(r"^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ.\-']*\.?$", p[-1]):
        return None
    fam, ini = _norm(' '.join(p[:-1])), _norm(p[-1])[:1]
    return (fam, ini) if fam and ini else None


def cles_site(nom):
    """« Alex de Minaur » → {('minaur', 'a'), ('deminaur', 'a')} : chaque fin du nom peut être le nom de famille."""
    p = [x for x in re.split(r'\s+', str(nom or '').strip()) if x]
    if len(p) < 2:
        return set()
    ini = _norm(p[0])[:1]
    return {(_norm(' '.join(p[-k:])), ini) for k in range(1, len(p))} if ini else set()


def tranche(c):
    for i, b in enumerate(TRANCHES):
        if c < b:
            return i
    return len(TRANCHES)


def lire_source(chemin):
    """[(date, circuit, vainqueur, perdant, cote vainqueur, cote perdant, surface)] depuis le CSV de l'historique."""
    out = []
    try:
        f = gzip.open(chemin, 'rt', encoding='utf-8-sig', newline='')
    except OSError:
        return out
    with f:
        for r in csv.DictReader(f):
            try:
                d = dt.date.fromisoformat(str(r.get('date'))[:10])
                cw, cl = float(r['psw']), float(r['psl'])
            except (ValueError, TypeError, KeyError):
                continue
            if not (1.0 < cw < 100 and 1.0 < cl < 100) or r.get('circuit') not in ('ATP', 'WTA'):
                continue
            aw, al = _num(r.get('avgw')), _num(r.get('avgl'))           # 878 : cotes moyennes des books (marge)
            m = round(100 * (1 / aw + 1 / al - 1), 2) if aw and al and 0 <= 1 / aw + 1 / al - 1 <= 0.25 else None
            out.append((d, r['circuit'], r.get('vainqueur'), r.get('perdant'), cw, cl, (r.get('surface') or '').strip(), m, r.get('tournoi') or ''))
    return out


def associer(noms, femmes):
    """{(circuit, famille, initiale): clé du joueur du site} — seulement les noms qui ne désignent QU'UN joueur."""
    vus = collections.defaultdict(set)
    for k, nom in noms.items():
        circ = 'WTA' if k in femmes else 'ATP'
        for c in cles_site(nom):
            vus[(circ,) + c].add(k)
    return {c: next(iter(ks)) for c, ks in vus.items() if len(ks) == 1}


def _case(L):
    """[matchs, victoires, % réel, % annoncé] (ou None sous MIN_CASE)."""
    n = len(L)
    if n < MIN_CASE:
        return None
    v = sum(x[0] for x in L)
    return [n, v, round(100 * v / n, 1), round(100 * sum(x[1] for x in L) / n, 1)]


SURF_CODE = {'d': 'Hard', 'i': 'Hard', 't': 'Clay', 'g': 'Grass'}


def candidats(noms, femmes):
    """1044 : {(circuit, famille, initiale): {clés}} — TOUS les joueurs du site qui répondent à ce nom."""
    vus = collections.defaultdict(set)
    for k, nom in noms.items():
        circ = 'WTA' if k in femmes else 'ATP'
        for c in cles_site(nom):
            vus[(circ,) + c].add(k)
    return vus


def departager(cands, d, cs_adv, gagne, R):
    """1044 (Lucas : « pourquoi tous les joueurs n'ont pas ça ? » — Maria Timofeeva, « Timofeeva M. » comme Marina
    Timofeeva) : parmi les joueurs du site qui répondent au même « Nom I. », celui qui a joué CE match dans nos résultats
    (joueurs_tous) : même jour à 2 jours près, adversaire au même nom + initiale, même issue. Un seul, sinon personne
    (jamais de rapprochement douteux)."""
    ok = []
    for k in sorted(cands):
        for x in R.hist.get(k, ()):
            try:
                j = dt.date.fromisoformat(str(x[0])[:10])
            except ValueError:
                continue
            if abs((j - d).days) > 2 or int(x[7]) != gagne:
                continue
            adv = (getattr(R, 'noms', {}) or {}).get(x[6]) or x[5] or x[6]
            if cs_adv is None or cs_adv in cles_site(adv):
                ok.append(k)
                break
    return ok[0] if len(ok) == 1 else None


def lignes_source(lignes, noms, femmes, R=None):
    """tennis-data → [(date, clé vainqueur, clé perdant, cote vainqueur, cote perdant, surface, niveau 'A')].
    1044 : si R (nos résultats) est donné, un nom porté par plusieurs joueurs du site est départagé match par match."""
    lien = associer(noms, femmes)
    tous = candidats(noms, femmes) if R is not None else {}
    lignes_source.departages = 0
    out = []
    for x in lignes:
        d, circ, w, l, cw, cl, surf = x[:7]
        m = x[7] if len(x) > 7 else None
        cs_w, cs_l = cle_source(w), cle_source(l)
        kw = lien.get((circ,) + cs_w) if cs_w else None
        kl = lien.get((circ,) + cs_l) if cs_l else None
        if R is not None:
            if kw is None and cs_w and len(tous.get((circ,) + cs_w, ())) > 1:
                kw = departager(tous[(circ,) + cs_w], d, cs_l, 1, R)
                lignes_source.departages += kw is not None
            if kl is None and cs_l and len(tous.get((circ,) + cs_l, ())) > 1:
                kl = departager(tous[(circ,) + cs_l], d, cs_w, 0, R)
                lignes_source.departages += kl is not None
        if kw or kl:
            ex = {'m': m} if m is not None else {}
            if len(x) > 8 and est_gc(x[8]):                          # 882
                ex['gc'] = True
            out.append((d, kw, kl, cw, cl, surf, 'A', ex))
    return out


def lire_clotures(racine):
    """Nos clôtures (pipeline du Lab) : les entrées de closing_lines (archives mensuelles puis fichier chaud)."""
    return list(lire_clotures_uid(racine).values())


def lire_marche(racine):
    """878 : simulateur/marche_matchs.json.gz (privé, scripts/marche_matchs.py) — {uid: {o, m, nb}} ; {} sans fichier."""
    try:
        with gzip.open(os.path.join(racine, 'simulateur', 'marche_matchs.json.gz'), 'rt', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, EOFError):
        return {}


def lire_clotures_uid(racine):
    """{uid: entrée} de closing_lines (archives mensuelles puis fichier chaud, le chaud gagne)."""
    import glob
    E = {}
    for p in sorted(glob.glob(os.path.join(racine, 'closing_lines', 'closing_lines_*.jsonl'))):
        try:
            with open(p, encoding='utf-8') as f:
                for l_ in f:
                    try:
                        r = json.loads(l_)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and isinstance(r.get('entry'), dict):
                        E[r.get('uid')] = r['entry']
        except OSError:
            continue
    try:
        with open(os.path.join(racine, 'closing_lines.json'), encoding='utf-8') as f:
            chaud = json.load(f)
        if isinstance(chaud, dict):
            E.update({k: v for k, v in chaud.items() if isinstance(v, dict)})
    except (OSError, ValueError):
        pass
    return E


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if 1.0 < v < 100 else None


def cloture(e):
    """(cote home, cote away) de clôture : clv_home/clv_away « close », sinon le dernier relevé avant le début."""
    h, a = _num((e.get('clv_home') or {}).get('close')), _num((e.get('clv_away') or {}).get('close'))
    if h and a:
        return h, a
    debut = str(e.get('commence_time') or '')
    pts = [p for p in (e.get('history') or []) if isinstance(p, dict) and str(p.get('t') or '') < debut and _num(p.get('home')) and _num(p.get('away'))]
    if not pts:
        return None
    p = max(pts, key=lambda p: str(p.get('t')))
    return float(p['home']), float(p['away'])


def _cle_resultats(nom, R):
    import profils_saison as PSA
    k = PSA.cle(nom)
    if k in R.hist:
        return k
    r = ' '.join(reversed(k.split()))
    return r if r in R.hist else None


def ouverture(e):
    """878 : (home, away) du premier relevé de la référence avant le début, ou None."""
    debut = str(e.get('commence_time') or '')
    pts = [p for p in (e.get('history') or []) if isinstance(p, dict) and _num(p.get('home')) and _num(p.get('away'))
           and (not debut or str(p.get('t') or '') < debut)]
    if not pts:
        return None
    p = min(pts, key=lambda p: str(p.get('t')))
    return float(p['home']), float(p['away'])


def lignes_lab(entrees, R, deja=(), marche=None):
    """Nos clôtures → [(date, clé vainqueur, clé perdant, cote vainqueur, cote perdant, surface, niveau)] ; le
    vainqueur, le niveau (A / C) et la surface d'après nos résultats R (joueurs_tous.Resultats). deja : {(date, frozenset
    des deux clés)} des matchs tennis-data (pas deux fois le même match)."""
    out, vus = [], set()
    marche = marche or {}
    items = entrees.items() if isinstance(entrees, dict) else ((None, e) for e in entrees)
    for uid, e in items:
        c = cloture(e)
        try:
            d = dt.date.fromisoformat(str(e.get('commence_time') or e.get('date'))[:10])
        except ValueError:
            continue
        kh, ka = _cle_resultats(e.get('home'), R), _cle_resultats(e.get('away'), R)
        if not c or not kh or not ka or kh == ka:
            continue
        m = next((x for x in R.hist[kh] if x[6] == ka and abs((dt.date.fromisoformat(x[0]) - d).days) <= 2), None)
        if not m or m[1] not in ('A', 'C'):
            continue
        paire = frozenset((kh, ka))
        if any((d + dt.timedelta(days=j), paire) in deja for j in range(-2, 3)) or (m[0], paire) in vus:
            continue
        vus.add((m[0], paire))
        jour = dt.date.fromisoformat(m[0])
        surf = SURF_CODE.get(m[4], '')
        o, mk = ouverture(e), (marche.get(uid) or {}) if uid else {}
        x = {}
        if o:
            x['oh'], x['oa'] = o
        if isinstance(mk.get('m'), (int, float)):
            x['m'] = float(mk['m'])
        gc = {'gc': True} if est_gc(m[2], m[3]) else {}           # 882
        if m[7]:
            out.append((jour, kh, ka, c[0], c[1], surf, m[1], dict({'ow': x.get('oh'), 'ol': x.get('oa'), 'm': x.get('m')}, **gc)))
        else:
            out.append((jour, ka, kh, c[1], c[0], surf, m[1], dict({'ow': x.get('oa'), 'ol': x.get('oh'), 'm': x.get('m')}, **gc)))
    return out


def calculer_cles(lignes, aujourdhui=None):
    """lignes : (date, clé vainqueur, clé perdant, cote vainqueur, cote perdant, surface, niveau[, extra]) — extra (878) :
    {'ow', 'ol' : cotes d'ouverture vainqueur / perdant, 'm' : marge moyenne des books en %}. Une clé peut être None
    (joueur sans page). → {clé: bilan} ; bilan = {depuis, jusqu, n, n_challenger, tranches, favori, outsider, surfaces,
    recent, niveaux, saisons, et 878 : mouvement, ouverture, marge, ecart}."""
    import math
    aujourdhui = aujourdhui or dt.date.today()
    limite = aujourdhui - dt.timedelta(days=int(RECENT_MOIS * 30.44))
    par = collections.defaultdict(list)
    ref = collections.defaultdict(list)                      # marge de tous les matchs, par niveau
    for x in lignes:
        d, kw, kl, cw, cl, surf, niv = x[:7]
        ex = (x[7] if len(x) > 7 else None) or {}
        pw = (1 / cw) / (1 / cw + 1 / cl)
        ow, ol = ex.get('ow'), ex.get('ol')
        po = (1 / ow) / (1 / ow + 1 / ol) if ow and ol else None
        if ex.get('m') is not None:
            ref[niv].append(ex['m'])
        for k, c, p, gagne, fav, o, p_o in ((kw, cw, pw, 1, cw < cl, ow, po), (kl, cl, 1 - pw, 0, cl < cw, ol, None if po is None else 1 - po)):
            if k:
                par[k].append((d, c, p, gagne, surf, fav, niv, o, p_o, ex.get('m'), bool(ex.get('gc'))))
    refm = {n: sum(v) / len(v) for n, v in ref.items() if v}
    out = {}
    for k, M in par.items():
        M.sort(key=lambda x: x[0])
        duo = lambda L: [(x[3], x[2]) for x in L]   # noqa: E731
        T = [_case(duo([x for x in M if tranche(x[1]) == i])) for i in range(len(NOMS_TRANCHES))]
        b = {'depuis': M[0][0].year, 'jusqu': M[-1][0].isoformat(), 'n': len(M), 'n_challenger': sum(1 for x in M if x[6] == 'C'),
             'tranches': [[NOMS_TRANCHES[i]] + t for i, t in enumerate(T) if t],
             'favori': _case(duo([x for x in M if x[5]])), 'outsider': _case(duo([x for x in M if not x[5]]))}
        for cle_, groupes in (('surfaces', [(s_, lambda x, s_=s_: x[4] == s_) for s_ in SURFACES]),
                              ('niveaux', [(n_, lambda x, n_=n_: x[6] == n_) for n_ in ('A', 'C')]),
                              ('saisons', [(str(a_), lambda x, a_=a_: x[0].year == a_) for a_ in sorted({x[0].year for x in M})])):
            G = {}
            for nom_g, f_ in groupes:
                fv, ou = _case(duo([x for x in M if f_(x) and x[5]])), _case(duo([x for x in M if f_(x) and not x[5]]))
                if fv or ou:
                    G[nom_g] = {'favori': fv, 'outsider': ou}
            if G:
                b[cle_] = G
        G_ = [x for x in M if x[10]]                          # 882 : en Grand Chelem, à côté du reste du circuit principal
        gf, go = _case(duo([x for x in G_ if x[5]])), _case(duo([x for x in G_ if not x[5]]))
        if gf or go:
            H_ = [x for x in M if x[6] == 'A' and not x[10]]
            b['grand_chelem'] = {'n': len(G_), 'favori': gf, 'outsider': go,
                                 'tranches': [[NOMS_TRANCHES[i]] + t for i in range(len(NOMS_TRANCHES))
                                              for t in [_case(duo([x for x in G_ if tranche(x[1]) == i]))] if t],
                                 'hors': {'favori': _case(duo([x for x in H_ if x[5]])), 'outsider': _case(duo([x for x in H_ if not x[5]]))}}
        Rc = [x for x in M if x[0] >= limite]
        rf, ro = _case(duo([x for x in Rc if x[5]])), _case(duo([x for x in Rc if not x[5]]))
        if rf or ro:
            b['recent'] = {'favori': rf, 'outsider': ro}
        # 878 : mouvement de sa cote (ouverture → clôture)
        O = [x for x in M if x[7]]
        if len(O) >= MIN_CASE:
            mv = [x[1] / x[7] - 1 for x in O]
            b['mouvement'] = {'n': len(O), 'moy': round(100 * sum(mv) / len(mv), 1),
                              'baisse_pct': round(100 * sum(1 for v in mv if v <= -0.02) / len(mv), 1),
                              'hausse_pct': round(100 * sum(1 for v in mv if v >= 0.02) / len(mv), 1),
                              'baisse_forte': _case(duo([x for x, v in zip(O, mv) if v <= -0.05])),
                              'hausse_forte': _case(duo([x for x, v in zip(O, mv) if v >= 0.05]))}
            P = [x for x in O if x[8] is not None]
            if len(P) >= MIN_CASE:
                n_ = len(P)
                v_ = sum(x[3] for x in P)
                b['ouverture'] = [n_, v_, round(100 * v_ / n_, 1), round(100 * sum(x[8] for x in P) / n_, 1), round(100 * sum(x[2] for x in P) / n_, 1)]
        # 878 : marge moyenne des books sur ses matchs, contre tous les matchs du même niveau
        Mg = [x for x in M if x[9] is not None]
        if len(Mg) >= MIN_CASE:
            r_ = sum(refm.get(x[6], x[9]) for x in Mg) / len(Mg)
            b['marge'] = [len(Mg), round(sum(x[9] for x in Mg) / len(Mg), 2), round(r_, 2)]
        # 878 : surcoté / sous-coté (victoires réelles contre annoncées à la clôture)
        if len(M) >= FIABLE:
            att = sum(x[2] for x in M)
            var = sum(x[2] * (1 - x[2]) for x in M)
            v_ = sum(x[3] for x in M)
            b['ecart'] = {'n': len(M), 'v': v_, 'att': round(att, 1), 'pts': round(100 * (v_ - att) / len(M), 1),
                          'z': round((v_ - att) / math.sqrt(var), 2) if var > 0 else 0.0}
        if b['tranches'] or b['favori'] or b['outsider']:
            out[k] = b
    return out


def calculer(lignes, noms, femmes, aujourdhui=None):
    """tennis-data seul (lignes de lire_source) → {clé: bilan} (voir calculer_cles)."""
    return calculer_cles(lignes_source(lignes, noms, femmes), aujourdhui)


def tranches_du_moment(racine, maintenant=None, jours=3):
    """879 B (Lucas : « oui » à la vraie cote pour choisir la tranche) : pour chaque match À VENIR de nos relevés
    (closing_lines, dans les `jours` prochains jours), la TRANCHE de la cote de référence du moment de chaque joueur
    (dernier relevé) — jamais le prix lui-même. → {"clé joueur 1|clé joueur 2": [tranche 1, tranche 2]} (clés de nom
    comme le site : profils_saison.cle). Servi à l'accès Plus seulement (/bc/actuel.json)."""
    import profils_saison as PSA
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    lim_bas = maintenant.strftime('%Y-%m-%dT%H:%M')
    lim_haut = (maintenant + dt.timedelta(days=jours)).strftime('%Y-%m-%dT%H:%M')
    out = {}
    for e in lire_clotures_uid(racine).values():
        debut = str(e.get('commence_time') or '')[:16]
        if not (lim_bas < debut <= lim_haut):
            continue
        pts = [p for p in (e.get('history') or []) if isinstance(p, dict) and _num(p.get('home')) and _num(p.get('away'))]
        kh, ka = PSA.cle(e.get('home')), PSA.cle(e.get('away'))
        if not pts or not kh or not ka:
            continue
        p = max(pts, key=lambda p: str(p.get('t')))
        th, ta = NOMS_TRANCHES[tranche(float(p['home']))], NOMS_TRANCHES[tranche(float(p['away']))]
        out[f'{kh}|{ka}'] = [th, ta]
        out[f'{ka}|{kh}'] = [ta, th]
    return out


def lettre(k):
    m = re.search(r'[a-z0-9]', str(k))
    return m.group(0) if m else '0'


def ecrire(bilans, dossier):
    """Un fichier par première lettre de la clé : {clé: bilan}. Rend le nombre de fichiers."""
    os.makedirs(dossier, exist_ok=True)
    par = collections.defaultdict(dict)
    for k, b in bilans.items():
        par[lettre(k)][k] = b
    for l_, d in par.items():
        with open(os.path.join(dossier, f'{l_}.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    return len(par)


def circuit_ml(rows):
    """881 (Lucas, « 1-2 ») : tout le circuit, accès Plus — rows : [(groupe ATP|WTA|Challenger, cote vainqueur, cote
    perdant[, Grand Chelem])] ; les deux joueurs de chaque match comptent. → {groupe: [[tranche, matchs, victoires, % réel,
    % annoncé]]} (une tranche sous MIN_CASE n'est pas montrée). 882 : aussi « ATP Grand Chelem », « WTA Grand Chelem »."""
    G = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        g, cw, cl = r[:3]
        pw = (1 / cw) / (1 / cw + 1 / cl)
        for g_ in (g, g + ' Grand Chelem') if len(r) > 3 and r[3] else (g,):
            G[g_][tranche(cw)].append((1, pw))
            G[g_][tranche(cl)].append((0, 1 - pw))
    out = {}
    for g in ('ATP', 'WTA', 'Challenger', 'ATP Grand Chelem', 'WTA Grand Chelem'):
        T = [[NOMS_TRANCHES[i]] + c for i in range(len(NOMS_TRANCHES)) for c in [_case(G[g][i])] if c]
        if T:
            out[g] = T
    return out


def depuis_racine(racine, noms, femmes, aujourdhui=None, R=None):
    """tennis-data + (si R, les résultats de joueurs_tous) nos propres clôtures, sans double compte. 881 : aussi le
    tableau de tout le circuit (depuis_racine.circuit)."""
    brut = lire_source(os.path.join(racine, 'historique', 'tennis_data.csv.gz'))
    A = lignes_source(brut, noms, femmes, R)                  # 1044 : noms partagés départagés par nos résultats
    B = []
    if R is not None:
        deja = {(x[0], frozenset((x[1], x[2]))) for x in A if x[1] and x[2]}
        B = lignes_lab(lire_clotures_uid(racine), R, deja, lire_marche(racine))
    depuis_racine.sources = {'tennis_data': len(A), 'lab': len(B), 'departages': getattr(lignes_source, 'departages', 0)}
    depuis_racine.circuit = circuit_ml([(x[1], x[4], x[5], est_gc(x[8])) for x in brut] +
                                       [('Challenger' if x[6] == 'C' else ('WTA' if x[1] in femmes or x[2] in femmes else 'ATP'), x[3], x[4],
                                         bool(x[7].get('gc'))) for x in B])
    return calculer_cles(A + B, aujourdhui)
