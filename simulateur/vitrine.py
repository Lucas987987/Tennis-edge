#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vitrine.py — les données du site public de l'algorithme (23/10/2026) : algo/donnees.json.

Le site public (algo/index.html, en français et en anglais) montre :
  — chaque match des prochaines heures en entier : % de victoire, cote juste (1 / %), sets, scores
    probables, feuille prévue et scénario représentatif rejouable point par point ;
  — le MATCH DU JOUR, toujours choisi séparément par sa règle fixe, sans influencer les autres simulations ;
  — le BILAN PUBLIC : tous les matchs pronostiqués depuis le début du journal, sans tri, pertes comprises ;
  — la CALIBRATION : ce que l'algo annonçait contre ce qui s'est passé (en direct, et rejoué hors échantillon).

Préversion Plus : le détail complet (sets, scores, feuille, simulation) est publié pour TOUS les matchs afin
de tester le catalogue et les parcours. Si une offre payante est activée plus tard, les éléments réservés
devront être déplacés vers un service à accès contrôlé : un simple masquage visuel ne protégerait pas ce JSON.

Rien d'autre ne sort : ni cote de bookmaker, ni signal d'alerte, ni canal privé. L'algo est une source
indépendante : il ne regarde pas le marché, le site non plus.

Règle du MATCH DU JOUR (fixée le 23/10/2026, avant toute publication) : parmi les matchs du jour (heure de
Paris) pas encore commencés au premier passage, ATP et WTA d'abord (Challenger seulement s'il n'y a rien
d'autre) ; l'affiche la plus forte = la plus grande somme des Elo des deux joueurs. Une fois choisi, le match
du jour ne change plus de la journée. La confiance de l'algo n'entre JAMAIS dans le choix : sinon le bilan
serait trié.

Règle du BILAN (fixée le 23/10/2026) : chaque match ATP, WTA et Challenger du journal depuis le 21/10/2026
(début du journal, premier pronostic jamais modifié), jugé sur le DERNIER pronostic affiché avant le début du
match (à défaut, le premier). Abandons et forfaits exclus (ils ne jugent pas un pronostic).
Usage : python simulateur/vitrine.py [racine]
"""
import datetime as dt
import gzip
import json
import math
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join('algo', 'donnees.json')
DEBUT_BILAN = '2026-10-21'
CIRCUITS = ('ATP', 'WTA', 'CH')
VERSIONS = ('combinaison', 'simulation', 'stats')
BACS = [i / 10 for i in range(11)]
PARIS = dt.timezone(dt.timedelta(hours=2))          # remplacé par zoneinfo si disponible


def _paris():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo('Europe/Paris')
    except Exception:  # noqa: BLE001
        return PARIS


# joueur pas encore connu (« vainqueur du quart 1 ») : pas de pronostic public
PROVISOIRE = re.compile(r'^(?:W|L)(?:QF|SF|F|R\d+|Q)\d*$|^(?:TBD|TBA|Qualifier)$', re.I)


def connu(m):
    return not (PROVISOIRE.match(str(m.get('home') or '').strip()) or PROVISOIRE.match(str(m.get('away') or '').strip()))


def _lire(chemin, defaut=None):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def version(m):
    """Version affichée d'un pronostic : Simulation + Elo, sinon simulation, sinon Elo."""
    for k in VERSIONS:
        v = m.get(k)
        if isinstance(v, dict) and v.get('p_home') is not None:
            return k, v
    return None, None


def cote(p):
    return round(1 / p, 2) if p and p > 0.001 else None


def _utc(s):
    d = dt.datetime.fromisoformat(str(s))
    return d.replace(tzinfo=dt.timezone.utc) if d.tzinfo is None else d


def jour_paris(s):
    return _utc(s).astimezone(_paris()).date().isoformat()


def elo_de(etat, cle):
    j = ((etat or {}).get('joueurs') or {}).get(cle) or {}
    return float(j.get('elo') or 1200.0)


def choisir_match_du_jour(matchs, etat, maintenant, precedent=None, exclus=(), jour=None):
    """Règle fixe (voir l'en-tête). precedent : le choix déjà publié (gardé toute la journée).
    1001 (Lucas, 14/12/2026 : « Je veux tout pour l'Open ») : jour = la journée visée ; pendant l'Open d'Australie
    c'est la journée du défi (jour_defi), qui ouvre la veille à midi : le match offert bascule à midi sur la NUIT À
    VENIR au lieu de rester sur un match joué pendant la nuit. La règle du choix (somme des Elo) ne change pas.
    996 : exclus = les matchs DÉJÀ au défi de ce même jour (cela n'arrive que pendant un concours, quand le défi ouvre
    la veille : son % ne doit pas devenir public). Hors concours la liste est vide : rien ne change."""
    jour = jour or maintenant.astimezone(_paris()).date().isoformat()
    if precedent and precedent.get('jour') == jour and any(m['uid'] == precedent.get('uid') for m in matchs):
        return precedent
    exclus = set(exclus or ())
    du_jour = [m for m in matchs if jour_paris(m['debut']) == jour and _utc(m['debut']) > maintenant
               and m.get('circuit') in CIRCUITS and version(m)[1] and m['uid'] not in exclus]
    if not du_jour:
        return None
    principal = [m for m in du_jour if m['circuit'] in ('ATP', 'WTA')]
    pool = principal or du_jour
    cles = lambda m: (m.get('cles') or [None, None])
    m = max(pool, key=lambda x: (elo_de(etat, cles(x)[0]) + elo_de(etat, cles(x)[1]), x['uid']))
    return {'jour': jour, 'uid': m['uid'],
            'elo': [round(elo_de(etat, cles(m)[0])), round(elo_de(etat, cles(m)[1]))]}


# 02/12/2026 (paquet 642, Lucas : « je veux que l'on passe à 2 matchs du jour offerts ») — SECOND MATCH OFFERT, règle
# fixée avant publication, neutre comme le match du jour : parmi les mêmes matchs (du jour, heure de Paris, pas encore
# commencés), sans le match du jour ni les matchs déjà au défi du jour ; l'AUTRE grand circuit d'abord (match du jour
# ATP → la plus belle affiche WTA, et inversement), puis n'importe quel match ATP/WTA, puis un Challenger ; la plus
# grande somme des Elo. Gardé toute la journée. La confiance de l'algo n'entre JAMAIS dans le choix.
def choisir_match_offert(matchs, etat, maintenant, mdj, precedent=None, exclus=()):
    if not mdj:
        return None
    jour = mdj.get('jour') or maintenant.astimezone(_paris()).date().isoformat()
    if precedent and precedent.get('jour') == jour and precedent.get('uid') != mdj.get('uid') \
            and any(m['uid'] == precedent.get('uid') for m in matchs):
        return precedent
    par_uid = {m['uid']: m for m in matchs}
    c0 = (par_uid.get(mdj.get('uid')) or {}).get('circuit')
    du_jour = [m for m in matchs if jour_paris(m['debut']) == jour and _utc(m['debut']) > maintenant
               and m.get('circuit') in CIRCUITS and version(m)[1] and m['uid'] != mdj.get('uid') and m['uid'] not in set(exclus)]
    autre = [m for m in du_jour if m['circuit'] in ('ATP', 'WTA') and m['circuit'] != c0]
    principal = [m for m in du_jour if m['circuit'] in ('ATP', 'WTA')]
    pool = autre or principal or du_jour
    if not pool:
        return None
    cles = lambda m: (m.get('cles') or [None, None])  # noqa: E731
    m = max(pool, key=lambda x: (elo_de(etat, cles(x)[0]) + elo_de(etat, cles(x)[1]), x['uid']))
    return {'jour': jour, 'uid': m['uid'], 'elo': [round(elo_de(etat, cles(m)[0])), round(elo_de(etat, cles(m)[1]))]}


def offerts(doc):
    """Les uid offerts à tous aujourd'hui : le match du jour et le second match offert (642)."""
    return {x.get('uid') for x in ((doc or {}).get('match_du_jour'), (doc or {}).get('match_offert')) if isinstance(x, dict) and x.get('uid')}


# 29/11/2026 (paquet 556, Lucas : « l'Arena deviendrait un « Défie l'algo » ») — DÉFI DU JOUR : 5 matchs du jour (heure
# de Paris) proposés aux visiteurs connectés, qui choisissent le vainqueur avant le début. Règle fixée AVANT toute
# publication, neutre comme le match du jour : ATP, WTA et Challenger (jamais ITF), pas encore commencés, sans le match
# offert (son % est public) ; les plus belles affiches = la plus grande somme des Elo des deux joueurs. Une fois choisi,
# un match reste au défi toute la journée ; s'il en manque (premier passage tôt), les suivants complètent, sans jamais
# en retirer. La confiance de l'algo n'entre JAMAIS dans le choix. Le défi ne contient que l'affiche (aucun %) ; le
# choix de l'algo (le pronostic jugé, figé au début du match) et le vainqueur ne s'ajoutent qu'une fois le match JUGÉ.
DEFI_N = 5
DEFI_JOURS = 40


# 02/12/2026 (paquet 630, Lucas : « concours Open d'Australie : défi 100 % AO ») — pendant le tableau final d'un grand
# tournoi (heure de Paris), les matchs du défi sont pris D'ABORD à ce tournoi, avec la même règle neutre (somme des Elo),
# puis complétés par les autres s'il en manque. Le classement du concours (workers/algo/concours.js) ne compte que
# les matchs du tournoi. Mêmes dates et même motif que CONCOURS dans concours.js.
#
# 14/12/2026 (paquet 996, préparer l'Open d'Australie) — LA JOURNÉE DU DÉFI SUIT LE TOURNOI. Melbourne a 10 heures
# d'avance sur Paris : les matchs d'un jour J se jouent de 1 h à midi environ, heure de Paris. Avec une journée de défi
# de minuit à minuit, les 5 matchs étaient choisis vers minuit et commençaient pendant la nuit : un joueur français ne
# pouvait presque rien choisir, et les 30 choix jugés du concours étaient hors d'atteinte. Règle (écrite avant) :
# pendant un concours qui le demande (« ouvre_veille_h »), la journée J du défi OUVRE LA VEILLE À MIDI (heure de Paris)
# et dure jusqu'au lendemain midi : on choisit l'après-midi ou le soir, les matchs se jouent la nuit. Le jour noté
# reste le jour des matchs (heure de Paris), donc les dates du concours ne changent pas. Le premier jour ouvre le 16 à
# midi ; le dernier (le 31) va jusqu'à minuit, puis la journée redevient celle de Paris. Le choix des matchs reste la
# règle neutre (somme des Elo) ; les deux matchs qui seront offerts ce jour-là (même règle, calculée d'avance) restent
# hors du défi, comme d'habitude. Même règle dans workers/algo/concours.js (jourDefi).
# DÉCISION DE LUCAS du 14/12/2026 (« Exception pour l'Open. Je veux tout pour l'Open. ») : du 16 au 31 janvier, la journée
# ouverte la veille à midi et les matchs du tournoi avant le foot et le basket dans l'Arena sont validés comme exception.
# 1001 : les deux matchs offerts suivent la même journée (ils basculent à midi sur la nuit à venir).
CONCOURS_DEFI = ({'cle': 'ao-2027', 'motif': re.compile(r'australian open|open d.australie', re.I),
                  'du': '2027-01-17', 'au': '2027-01-31', 'ouvre_veille_h': 12},)


def concours_du_jour(jour):
    return next((c for c in CONCOURS_DEFI if c['du'] <= jour <= c['au']), None)


def jour_defi(maintenant):
    """996 : le jour du défi à cet instant (aaaa-mm-jj, heure de Paris) ; pendant un concours qui ouvre la veille, le
    jour suivant dès « 24 − ouvre_veille_h » heures (midi pour 12)."""
    j = maintenant.astimezone(_paris()).date().isoformat()
    for c in CONCOURS_DEFI:
        h = c.get('ouvre_veille_h')
        if not h:
            continue
        j2 = (maintenant + dt.timedelta(hours=h)).astimezone(_paris()).date().isoformat()
        if j2 != j and c['du'] <= j2 <= c['au']:
            return j2
    return j


def offerts_prevus(matchs, etat, jour):
    """996 : les deux matchs qui seront offerts le jour « jour » (match du jour et second match offert), calculés
    d'avance par leurs propres règles à 0 h, heure de Paris : ils ne vont pas au défi ouvert la veille."""
    d = dt.date.fromisoformat(jour)
    minuit = dt.datetime(d.year, d.month, d.day, tzinfo=_paris())
    m1 = choisir_match_du_jour(matchs, etat, minuit, None)
    m2 = choisir_match_offert(matchs, etat, minuit, m1, None, ())
    return {x.get('uid') for x in (m1, m2) if x}


def choisir_defi(matchs, etat, maintenant, mdj, ancien, resultats, racine=None, offert2=None):
    jour = jour_defi(maintenant)                                   # 996 : pendant un concours, ouvre la veille à midi
    ancien = ancien if isinstance(ancien, dict) else {}
    passes = {u: dict(x) for u, x in (ancien.get('passes') or {}).items() if isinstance(x, dict)}
    du_jour = [dict(x) for x in (ancien.get('matchs') or [])] if ancien.get('jour') == jour else []
    pris = {x['uid'] for x in du_jour}
    offert = {(mdj or {}).get('uid'), (offert2 or {}).get('uid')}             # 642 : les deux matchs offerts
    if jour != maintenant.astimezone(_paris()).date().isoformat():            # 996 : ceux qui seront offerts ce jour-là
        try:
            offert |= offerts_prevus(matchs, etat, jour)
        except Exception:  # noqa: BLE001 — jamais bloquant : le match du jour écarte de toute façon les matchs du défi
            pass
    cles = lambda m: (m.get('cles') or [None, None])  # noqa: E731
    pool = [m for m in matchs if m.get('circuit') in CIRCUITS and jour_paris(m['debut']) == jour and _utc(m['debut']) > maintenant
            and m['uid'] not in offert and m['uid'] not in pris and connu(m)]
    cc = concours_du_jour(jour)                                    # 630 : le grand tournoi d'abord
    hors = lambda x: 0 if cc and cc['motif'].search(str(x.get('tournoi') or '')) else 1  # noqa: E731
    pool.sort(key=lambda x: (hors(x), -(elo_de(etat, cles(x)[0]) + elo_de(etat, cles(x)[1])), x['uid']))
    for m in pool[:max(0, DEFI_N - len(du_jour))]:
        du_jour.append({'uid': m['uid'], 'home': m['home'], 'away': m['away'], 'tournoi': m.get('tournoi'),
                        'circuit': m['circuit'], 'debut': m['debut'], 'debut_utc': m.get('debut_utc')})
    for x in du_jour:
        passes.setdefault(x['uid'], {'jour': jour, 'home': x['home'], 'away': x['away'], 'tournoi': x.get('tournoi'),
                                     'circuit': x.get('circuit'), 'debut': x['debut']})
    juges = {m.get('uid'): m for m in (resultats or {}).get('matchs') or [] if m.get('uid') in passes}
    for u, x in passes.items():
        m = juges.get(u)
        if not m or 'gagnant' in x or x.get('annule'):
            continue
        reel = m.get('reel') or {}
        if reel.get('interrompu'):
            x['annule'] = True                     # abandon, forfait : ne juge personne
            continue
        if reel.get('gagnant') not in ('home', 'away'):
            continue
        p, _ = _juge(m)
        if p is None:
            continue
        x.update({'gagnant': reel['gagnant'], 'algo': 'home' if p > 0.5 else 'away', 'p_home': round(p, 3),
                  'score': reel.get('score')})
    if racine:
        forfaits_du_defi(passes, racine, maintenant)
    limite = (maintenant - dt.timedelta(days=DEFI_JOURS)).astimezone(_paris()).date().isoformat()
    passes = {u: x for u, x in passes.items() if str(x.get('jour')) >= limite}
    return {'jour': jour, 'n': DEFI_N, 'matchs': du_jour, 'passes': passes}


FORFAITS = ('walkover', 'canceled', 'cancelled')


def forfaits_du_defi(passes, racine, maintenant):
    """30/11/2026 (paquet 588) — un match du défi déclaré FORFAIT avant d'être joué (Molchanov – Juszczak, Trnava,
    29/11 : « Walkover ») n'a jamais de résultat jugé : il restait « en attente » 40 jours. Il est annulé (ne juge
    personne, comme un abandon) dès que notre feuille du match le dit forfait ou annulé."""
    attente = {u: x for u, x in passes.items() if 'gagnant' not in x and not x.get('annule') and x.get('debut')
               and not str(u).startswith(('tt:', 'bad:'))}
    if not attente:
        return 0
    try:
        import feuilles as FE
        depuis = min(str(x['debut'])[:10] for x in attente.values())
        depuis = (dt.date.fromisoformat(depuis) - dt.timedelta(days=1)).isoformat()
        idx = FE.Index(FE.lire(racine, depuis=depuis))
    except Exception as e:  # noqa: BLE001
        print(f'::warning::forfaits du défi non vérifiés : {type(e).__name__}')
        return 0
    n = 0
    for u, x in attente.items():
        r, _ = idx.trouver(str(x['debut'])[:10], x.get('home'), x.get('away'))
        texte = str(((r or {}).get('statut') or {}).get('texte') or '').lower()
        if r and any(k in texte for k in FORFAITS):
            x['annule'] = True
            x['raison'] = 'forfait'
            n += 1
    return n


def _feuille_prevue(v):
    f = ((v.get('match_simule') or {}).get('feuille')) or []
    out = []
    for j in f[:2]:
        out.append({k: round((j.get(k) or {}).get('moy'), 1) for k in
                    ('aces', 'doubles_fautes', 'breaks', 'premiere_pct', 'jeux_service_gagnes_pct')
                    if isinstance(j.get(k), dict) and j[k].get('moy') is not None})
    return out or None


SALLE_STATS = None      # 12/11/2026 (paquet 238) : décalages « en salle / plein air » des statistiques annoncées (salle_stats.json)
RECALAGE_STATS = None   # 04/11/2026 : recalage des statistiques annoncées (recalage_stats.py), seulement s'il est adopté
STATS_V2 = None         # 917 : statistiques annoncées v2 (forme récente), retenues par etude_stats_match_v2.py
HIST_V2 = None          # 917 : forme récente des joueurs (nos feuilles), lue une fois par passage


def decaler_salle(c, salle, fp, fq, dec=None):
    """12/11/2026 (paquet 238) — feuille prévue et fourchette décalées selon que le match se joue en salle (True) ou en
    plein air (False) ; inchangées si on ne le sait pas (None) ou si rien n'est réglé pour ce circuit. Appliqué AVANT
    le recalage appris en direct. Renvoie (fp, fq, appliqué ?, valeurs d'avant pour les statistiques touchées)."""
    dec = SALLE_STATS if dec is None else dec
    if not dec or not dec.get(c) or salle is None or not fp or not fq:
        return fp, fq, False, None
    import recalage_stats as RS
    fp2, fq2, ok = RS.decaler_feuille(dec, c, bool(salle), fp, fq)
    avant = [{k: [fp[i].get(k), (fq[i] or {}).get(k, [None, None])[0], (fq[i] or {}).get(k, [None, None])[1]] for k in dec[c]
              if isinstance(fp[i].get(k), (int, float)) and (fq[i] or {}).get(k)} for i in range(min(len(fp), len(fq)))] if ok else None
    return fp2, fq2, ok, avant


def recaler_feuille(c, fp, fq, coefs=None):
    """04/11/2026 — moyenne et fourchette 80 % recalées par circuit et statistique (recalage_stats.py) ; inchangées
    tant que le recalage n'est pas adopté (deux semaines gagnantes de suite)."""
    coefs = RECALAGE_STATS if coefs is None else coefs
    if not coefs or not (coefs.get(c)):
        return fp, fq
    import recalage_stats as RS
    fp2 = [dict(j) for j in fp] if fp else fp
    fq2 = [dict(j) for j in fq] if fq else fq
    for i in (0, 1):
        for k, co in coefs[c].items():
            m = fp2[i].get(k) if fp2 and len(fp2) > i else None
            q = fq2[i].get(k) if fq2 and len(fq2) > i else None
            if m is None or not q:
                continue
            m2, lo, hi = RS.recaler(co, k, float(m), float(q[0]), float(q[1]))
            fp2[i][k] = m2
            fq2[i][k] = [lo, hi]
    return fp2, fq2


def lire_stats_v2(racine):
    """917 : {circuit: {stat: {'coefficients', 'fourchettes'}}} pour les (circuit, statistique) RETENUS ; {} sinon."""
    try:
        with open(os.path.join(racine, 'simulateur', 'etude_stats_match_v2.json'), encoding='utf-8') as f:
            X = json.load(f)
        return {c: {k: {'coefficients': b['coefficients'], 'fourchettes': b['fourchettes']} for k, b in S.items() if b.get('retenu')}
                for c, S in (X.get('circuits') or {}).items() if any(b.get('retenu') for b in S.values())}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def v2_feuille(c, m, fp, fq, regles=None, hist=None):
    """917 : moyenne et fourchette 80 % v2 (annoncé recalé + forme récente du joueur et de l'adversaire, nos feuilles avant
    le jour du match) pour les (circuit, statistique) retenus. Inchangées si rien n'est retenu ou si l'historique manque."""
    regles = STATS_V2 if regles is None else regles
    hist = HIST_V2 if hist is None else hist
    if not regles or not regles.get(c) or hist is None or not fp or not fq or len(fp) < 2 or len(fq) < 2:
        return fp, fq
    import etude_stats_match_v2 as T2
    fp2, fq2 = [dict(j) for j in fp], [dict(j) for j in fq]
    jour = str(m.get('debut') or '')[:10]
    noms = (m.get('home'), m.get('away'))
    salle, cinq = int(bool(m.get('en_salle'))), int(m.get('meilleur_des') == 5)
    for i in (0, 1):
        for k, R in regles[c].items():
            a = fp2[i].get(k)
            if not isinstance(a, (int, float)) or not fq2[i].get(k):
                continue
            mj, nj = T2.forme(hist, noms[i], jour, k, adversaire=noms[1 - i])
            ma, na = T2.forme(hist, noms[1 - i], jour, k, subie=True, adversaire=noms[i])
            x = [1.0, float(a), T2.ramene(mj, nj, float(a)), T2.ramene(ma, na, float(a)), float(a) * salle, float(a) * cinq]
            ctr = float(T2.borner(k, sum(w * v for w, v in zip(R['coefficients'], x))))
            F = R['fourchettes']
            q = F['quantiles'][sum(1 for b in F['bornes'] if ctr >= b)]
            lo, hi = float(T2.borner(k, ctr + q[0])), float(T2.borner(k, ctr + q[1]))
            if k.endswith('_pct'):
                fp2[i][k], fq2[i][k] = round(ctr, 1), [round(lo, 1), round(hi, 1)]
            else:                                       # un compte : fourchette en entiers, comme le recalage
                lo_, hi_ = float(math.floor(lo + 0.5)), float(math.floor(hi + 0.5))
                fp2[i][k] = round(ctr, 1)
                fq2[i][k] = [min(lo_, fp2[i][k]), max(hi_, fp2[i][k])]     # relecture 917 : bas ≤ centre ≤ haut
    return fp2, fq2


def stats_plus(v, fp):
    """03/12/2026 (paquet 646) — « Demande à l'algo » : plus de n aces, doubles fautes, breaks, par joueur et dans le
    match, COMPTÉS dans les simulations (match_simule.plus_de). La feuille publiée est décalée (salle, recalage) : chaque
    courbe est décalée de la même quantité, pour que la réponse reste cohérente avec la moyenne affichée
    (P(X > n) publiée = P(X > n − δ) simulée, interpolée entre deux entiers ; δ = moyenne publiée − moyenne simulée)."""
    sim = v.get('match_simule') or {}
    P, F = sim.get('plus_de') or {}, sim.get('feuille') or []
    if not P or len(F) < 2 or not fp or len(fp) < 2:
        return None

    def decale(arr, d):
        if not arr:
            return None
        S = lambda t: 1.0 if t < 0 else (arr[t] if t < len(arr) else 0.0)  # noqa: E731
        out = []
        for n in range(0, len(arr) + int(max(0, math.ceil(d))) + 1):
            x = n - d
            lo = math.floor(x)
            p = S(lo) + (S(lo + 1) - S(lo)) * (x - lo)
            if p < 0.0005:
                break
            out.append(round(min(1.0, max(0.0, p)), 4))
        return out

    out = {}
    for k, (a, b, t) in P.items():
        ds = []
        for i in (0, 1):
            m_sim = (F[i].get(k) or {}).get('moy') if isinstance(F[i], dict) else None
            m_pub = fp[i].get(k) if isinstance(fp[i], dict) else None
            ds.append(float(m_pub) - float(m_sim) if m_sim is not None and m_pub is not None else 0.0)
        out[k] = {'j': [decale(a, ds[0]), decale(b, ds[1])], 'match': decale(t, ds[0] + ds[1])}
        if k == 'aces' and sim.get('plus_de_sans_aces_jour'):        # 1199 : le même décalage, sans les « jours à aces »
            out[k]['match_sans_jour'] = decale(sim['plus_de_sans_aces_jour'], ds[0] + ds[1])
        if k == 'doubles_fautes' and sim.get('plus_de_sans_df_jour'):   # 1202 : idem pour les doubles fautes
            out[k]['match_sans_jour'] = decale(sim['plus_de_sans_df_jour'], ds[0] + ds[1])
    return out


CLES_PLUS = ('gagnes_1re_pct', 'gagnes_2e_pct', 'jeux_service_gagnes_pct', 'balles_break_obtenues', 'breaks',
             'points_gagnes', 'points_service_pct')


def _feuille_plus(v):
    """06/11/2026 (paquet 214) — [{clé: [moyenne, 10e centile, 90e centile]}] par joueur, des 20 000 simulations, pour
    les statistiques que la feuille publiée ne montrait pas (points derrière la 1re et la 2e, jeux de service, balles
    de break, points). Affichage du direct seulement : ni recalage, ni suivi après match."""
    f = ((v.get('match_simule') or {}).get('feuille')) or []
    out = []
    for j in f[:2]:
        d = {}
        for k in CLES_PLUS:
            x = j.get(k)
            if isinstance(x, dict) and x.get('moy') is not None:
                d[k] = [round(x['moy'], 1), (round(x['p10'], 1) if x.get('p10') is not None else None),
                        (round(x['p90'], 1) if x.get('p90') is not None else None)]
        out.append(d)
    return out if len(out) == 2 and any(out) else None


def _feuille_fourchette(v):
    """29/10/2026 — fourchette 80 % (10e–90e centile des simulations) de chaque statistique annoncée, par joueur :
    sert à mesurer après le match si ce qui est annoncé tient (apres_match.py)."""
    f = ((v.get('match_simule') or {}).get('feuille')) or []
    out = []
    for j in f[:2]:
        out.append({k: [j[k]['p10'], j[k]['p90']] for k in ('aces', 'doubles_fautes', 'breaks', 'premiere_pct')
                    if isinstance(j.get(k), dict) and j[k].get('p10') is not None and j[k].get('p90') is not None})
    return out if len(out) == 2 and any(out) else None


def _scores_public(v):
    """Classement exact en priorité ; les fréquences simulées restent séparées."""
    exact = v.get('scores_exact') or {}
    sim = v.get('match_simule') or {}
    return (exact.get('scores') or v.get('scores_probables') or sim.get('scores') or [])[:3]


BIAIS_ANNEXES = None     # 05/11/2026 : biais des prévisions annexes (biais_annexes.py), lu par construire()


def ligne_match(m, complet):
    k, v = version(m)
    p = float(v['p_home'])
    out = {'uid': m['uid'], 'debut': m['debut'], 'debut_utc': m.get('debut_utc'),
           'horodatage': m.get('horodatage'), 'tournoi': m.get('tournoi'), 'circuit': m.get('circuit'),
           'surface': m.get('surface'), 'meilleur_des': m.get('meilleur_des', 3),
           'home': m['home'], 'away': m['away'], 'p_home': round(p, 3), 'version': k,
           'fiabilite': m.get('fiabilite'), 'cotes_justes': [cote(p), cote(1 - p)]}  # 26/11/2026 (paquet 463) : pastille « type de match » retirée
    if BIAIS_ANNEXES:                           # 05/11/2026 : points de vigilance (erreurs probables des prévisions annexes)
        import biais_annexes as BA
        vg = BA.vigilance(BIAIS_ANNEXES, m.get('circuit'), m.get('matchs_joues'), recales=RECALAGE_STATS)
        if vg:
            out['vigilance'] = vg
    if m.get('controle'):
        out['controle'] = m['controle']             # 29/10/2026 : modèle fantôme (Elo d'avant les changements)
    cb_ = m.get('combinaison') or {}
    if cb_.get('p_elo') is not None and cb_.get('p_simulation') is not None:
        # 29/10/2026 : les deux modèles avant mélange — suivi de leurs désaccords après le match (apres_match.py)
        out['modeles'] = {'p_elo': round(float(cb_['p_elo']), 4), 'p_simulation': round(float(cb_['p_simulation']), 4)}
    if m.get('activite'):
        out['activite'] = m['activite']             # 29/10/2026 : activité récente des deux joueurs (activite.py)
    if m.get('echanges'):
        out['echanges'] = m['echanges']             # 30/10/2026 : longueur des échanges (echanges_joueur.py)
    if m.get('entree'):
        out['entree'] = m['entree']                 # 30/10/2026 : statut d'entrée (invité, qualifié, tête de série)
    if m.get('forme_service'):
        out['forme_service'] = m['forme_service']   # 29/10/2026 : service / retour du moment (forme_service.py)
    if not complet:
        out['simulation_disponible'] = False
        return out
    d = m.get('direct') or {}
    sim = v.get('match_simule') or {}
    exact = v.get('scores_exact') or {}
    fp0, fq0, salle_ok, salle_avant = decaler_salle(m.get('circuit'), m.get('en_salle'), _feuille_prevue(v), _feuille_fourchette(v))
    fpr, fqr = recaler_feuille(m.get('circuit'), fp0, fq0)
    fpv, fqv = v2_feuille(m.get('circuit'), m, fpr, fqr)            # 917 : après le recalage
    out.update({
        'simulation_disponible': bool(d.get('a') and d.get('b') and sim.get('match_type')),
        'sets': v.get('sets'),
        'scores_probables': _scores_public(v),
        'scores_source': 'exact' if exact else 'repli_ancien_format',
        'distribution_scores': exact.get('distribution'),
        'scores_simules': (sim.get('scores') or [])[:3],
        'jeux_moyen': v.get('jeux_moyen'),
        'tiebreak': v.get('tiebreak'),
        'set1_home': v.get('set1_home'),
        'feuille_prevue': fpv,
        'stats_plus': stats_plus(v, fpv),   # 646 : « plus de n aces… » ; 917 : décalé sur la moyenne v2
        'feuille_fourchette': fqv,
        **({'feuille_prevue_avant_v2': fpr} if fpv is not fpr else {}),   # 917 : l'annoncé d'avant v2, figé dans la fiche
        # 12/11/2026 (paquet 238) : en salle ou en plein air (feuille du tournoi), et si le décalage a été appliqué
        'en_salle': m.get('en_salle'), 'salle_appliquee': salle_ok, **({'salle_brut': salle_avant} if salle_ok else {}),
        # 06/11/2026 (paquet 214) : les autres statistiques simulées, pour le duel des statistiques en direct
        'feuille_plus': _feuille_plus(v),
        # 04/11/2026 : valeurs avant recalage, gardées pour l'apprentissage (recalage_stats.py) une fois adopté
        **({'feuille_prevue_brute': fp0, 'feuille_fourchette_brute': fq0}
           if RECALAGE_STATS else {}),
        'simulation': ({'a': round(d['a'], 4), 'b': round(d['b'], 4),
                        'sets_gagnants': int(d.get('sets_gagnants') or (3 if m.get('meilleur_des') == 5 else 2)),
                        'tb_final': int(d.get('tb_final') or 7), 'n': int(sim.get('n') or 0),
                        'version': k, 'scenario': sim.get('match_type'),
                        'stabilite_score': sim.get('stabilite_score')}
                       if d.get('a') and d.get('b') else None),
    })
    return out


def ajouter_styles_descriptifs(lignes, document):
    """Ajoute seulement un descriptif par UID ; ne recalcule aucune sortie du modèle."""
    styles = (document or {}).get('matchs') or {}
    for ligne in lignes:
        bloc = styles.get(ligne.get('uid'))
        if bloc and bloc.get('descriptif_seulement') is True and len(bloc.get('joueurs') or []) == 2:
            # Les résidus du challenger restent hors du document public.
            ligne['styles_descriptifs'] = {'descriptif_seulement': True, 'joueurs': bloc['joueurs']}
    return lignes


def ajouter_rythme(lignes, document, alias=None):
    """28/10/2026 — durée prévue et profils de rythme / longueur / régularité (profil_rythme.py). Descriptif."""
    import elo as E
    import profil_rythme as PR
    profils = (document or {}).get('joueurs') or {}
    bases = (document or {}).get('bases_log_secondes_par_point') or {}
    refs = (document or {}).get('references_circuit') or {}
    if not profils or not bases:
        return lignes
    alias = alias or {}
    cle_c = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None
    champs = ('matchs', 'points_par_match', 'jeux_par_match', 'minutes_par_match', 'tiebreak_pct', 'trois_sets_pct',
              'rythme_pct')
    for ligne in lignes:
        joueurs = []
        for nom in (ligne.get('home'), ligne.get('away')):
            pf = profils.get(cle_c(nom))
            joueurs.append(dict({k: pf.get(k) for k in champs},
                                regularite=(pf.get('regularite') or {}).get('niveau'),
                                regularite_centile=(pf.get('regularite') or {}).get('centile')) if pf else None)
        prev = PR.prevision(ligne, profils, bases, cle_c)
        if prev or any(joueurs):
            ligne['rythme'] = {'descriptif_seulement': True, 'prevision': prev, 'joueurs': joueurs,
                               'reference': refs.get(ligne.get('circuit'))}     # repère du circuit (phrases du site)
    return lignes


def ajouter_points_defendre(lignes, doc):
    """1253 : ligne['points_defendre'] = [[points, tour, année] ou None (domicile), idem (extérieur)] pour le tournoi du
    match (même nom que l'édition de l'an dernier) ; rien si aucun des deux n'a de points à défendre ici."""
    import re as _re
    import unicodedata as _u
    J = (doc or {}).get('joueurs') or {}
    if not J:
        return lignes
    cle = lambda n: ' '.join(_re.findall(r'[a-z]+', _u.normalize('NFD', str(n or '')).encode('ascii', 'ignore').decode().lower()))
    for ligne in lignes:
        if ligne.get('circuit') not in ('ATP', 'WTA'):
            continue
        t = cle(ligne.get('tournoi'))
        out = []
        for nom in (ligne.get('home'), ligne.get('away')):
            x = next((l for l in J.get(cle(nom)) or [] if cle(l[1]) and cle(l[1]) in t), None)
            out.append([int(x[3]), x[2], str(x[0])[:4]] if x else None)
        if any(out):
            ligne['points_defendre'] = out
    return lignes


def _repartir(total, poids):
    """Entiers ≥ 0 de somme `total`, proportionnels à `poids` (plus forts restes)."""
    tot = sum(poids)
    if total <= 0 or tot <= 0:
        return [0] * len(poids)
    brut = [total * w / tot for w in poids]
    ent = [int(x) for x in brut]
    for i in sorted(range(len(poids)), key=lambda i: brut[i] - ent[i], reverse=True)[:total - sum(ent)]:
        ent[i] += 1
    return ent


def taux_duel(c):
    """12/11/2026 (paquet 251) — les parts qui décrivent un joueur dans les duels (None quand le dénominateur manque)."""
    r = lambda a, b, f=1.0: round(f * c.get(a, 0) / c[b], 4) if c.get(b) else None  # noqa: E731
    return {'filet_freq': r('montees', 'points_joues'), 'filet_reussite': r('montees_gagnees', 'montees'),
            'filet_concede': r('adv_montees_gagnees', 'adv_montees'),
            'amorti_freq': r('amortis_joues', 'points_joues'), 'amorti_reussite': r('amortis_reussis', 'amortis_joues'),
            'amorti_concede': r('adv_amortis_reussis', 'adv_amortis_joues'),
            'service_rapide': r('srv_rapides', 'srv_pts'), 'service_rapide_concede': r('adv_srv_rapides', 'adv_srv_pts'),
            'gagnants': r('gagnants_provoques', 'points_joues'), 'fautes': r('fautes_directes', 'points_joues')}


def moyennes_duel(doc):
    """{'m' | 'w': parts du circuit} sur tous les joueurs relevés (sommes des comptes)."""
    import collections
    S = collections.defaultdict(collections.Counter)
    for e in ((doc or {}).get('joueurs') or {}).values():
        S[e.get('circuit')].update(e.get('comptes') or {})
    return {g: taux_duel(v) for g, v in S.items() if g}


def points_marques(ligne, doc, cle_c, moyennes=None):
    """12/11/2026 (paquet 249) — tiroir « Points marqués » : total de points prévu par les simulations (feuille_plus),
    aces et doubles fautes adverses de la feuille publiée, et, pour un joueur relevé au moins coups_joueurs.MIN_MATCHS
    fois, le reste réparti selon ses habitudes (coups_joueurs.json). DESCRIPTIF : ne change pas le % de victoire."""
    import coups_joueurs as CJ
    fp, fpl = ligne.get('feuille_prevue') or [], ligne.get('feuille_plus') or []
    if len(fp) < 2 or len(fpl) < 2 or not all((fpl[i] or {}).get('points_gagnes') for i in (0, 1)):
        return None
    J = (doc or {}).get('joueurs') or {}
    tot = [int(round(fpl[i]['points_gagnes'][0])) for i in (0, 1)]
    joueurs = []
    for i, nom in enumerate((ligne.get('home'), ligne.get('away'))):
        pg = fpl[i]['points_gagnes']
        aces = int(round(fp[i].get('aces') or 0))
        dfa = int(round(fp[1 - i].get('doubles_fautes') or 0))
        reste = max(tot[i] - aces - dfa, 0)
        j = {'total': tot[i], 'fourchette': [pg[1], pg[2]] if len(pg) > 2 else None, 'aces': aces,
             'doubles_fautes_adverses': dfa, 'echange': reste, 'detail': None}
        e = J.get(cle_c(nom)) if nom else None
        if e and (e.get('matchs') or 0) >= CJ.MIN_MATCHS:
            c = e['comptes']
            autres = [k for k in CJ.CATEGORIES if k not in ('aces', 'doubles_fautes_adverses')]
            n = _repartir(reste, [c.get(k, 0) for k in autres])
            det = dict(zip(autres, n), aces=aces, doubles_fautes_adverses=dfa)
            pj = tot[0] + tot[1]
            mt = round(pj * c['montees'] / c['points_joues']) if c.get('points_joues') else None
            mg = round(mt * c['montees_gagnees'] / c['montees']) if mt is not None and c.get('montees') else None
            j.update(detail={k: det[k] for k in CJ.CATEGORIES}, montees=mt, montees_gagnees=mg, matchs_releves=e['matchs'])
        else:
            j['matchs_releves'] = (e or {}).get('matchs') or 0
        joueurs.append(j)
    out = {'descriptif_seulement': True, 'joueurs': joueurs, 'min_matchs': CJ.MIN_MATCHS}
    # 12/11/2026 (paquet 251) : duel des coups, descriptif (études 250 et 251 : aucune valeur de prévision au-delà de l'algo)
    E_ = [J.get(cle_c(n)) if n else None for n in (ligne.get('home'), ligne.get('away'))]
    if all(j['detail'] for j in joueurs) and all(E_):
        g = E_[0].get('circuit')
        m = (moyennes if moyennes is not None else moyennes_duel(doc)).get(g)
        if m and E_[1].get('circuit') == g:
            out['duel'] = {'joueurs': [taux_duel(e['comptes']) for e in E_], 'circuit': m}
    return out


def ajouter_points_marques(lignes, doc, alias=None):
    import elo as E
    alias = alias or {}
    cle_c = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    moy = moyennes_duel(doc)
    for ligne in lignes:
        try:
            pm = points_marques(ligne, doc, cle_c, moy)
        except Exception as e:  # noqa: BLE001 — un descriptif ne bloque jamais la page
            print(f"::warning::points marqués non calculés ({ligne.get('uid')}) : {type(e).__name__}: {e}")
            pm = None
        if pm:
            ligne['points_marques'] = pm
    return lignes


def bilan_lignes(racine, resultats):
    """28/10/2026 : lignes figées avant le match (lignes_algo.journaliser) contre les scores réels."""
    import lignes_algo as MD
    scores = {}
    for m in (resultats or {}).get('matchs') or []:
        reel = m.get('reel') or {}
        if reel.get('interrompu') or reel.get('score_invalide') or not reel.get('score'):
            continue
        try:
            sets = [tuple(int(v.split('(')[0]) for v in s_.split('-')) for s_ in str(reel['score']).split()]
        except ValueError:
            continue
        scores[m['uid']] = sets
    return MD.bilan_lignes(racine, scores)


def _juge(m):
    """(p_home, gagnant) du pronostic jugé : dernier avant le match, sinon premier."""
    for bloc in ('dernier', 'premier'):
        b = m.get(bloc) or {}
        for k in VERSIONS:
            v = b.get(k)
            if isinstance(v, dict) and v.get('p_home') is not None and v.get('vainqueur_juste') is not None:
                return float(v['p_home']), k
    return None, None


def aligner_apres_match(apres, resultats):
    """738 (Lucas : « regarde s'il n'y a pas d'autres incohérences ») : le bilan après match (« Prévu contre arrivé »)
    prend son % dans la fiche figée au VRAI début du match ; le bilan de l'accueil, dans le dernier pronostic avant
    l'heure PRÉVUE. Quand le match commence en retard, les deux peuvent différer (1 cas sur 25, le favori change 1 fois
    sur 850) : la même carte affichait alors deux % différents. Le vainqueur annoncé et son % suivent désormais le bilan
    (règle unique, _juge) ; le reste de la fiche (scores, sets, lignes, durée) ne change pas. Modifie apres sur place."""
    par_uid = {m.get('uid'): m for m in (resultats or {}).get('matchs') or []}
    for uid, b in (apres or {}).items():
        m, E = par_uid.get(uid), (b or {}).get('ecarts') if isinstance(b, dict) else None
        g = ((b or {}).get('reel') or {}).get('gagnant') if isinstance(b, dict) else None
        if not m or not isinstance(E, dict) or 'p_vainqueur' not in E or g not in ('home', 'away'):
            continue
        p = _juge(m)[0]
        if p is None:
            continue
        E['p_vainqueur'] = round(p if g == 'home' else 1 - p, 4)
        E['vainqueur_juste'] = (p > 0.5) == (g == 'home')
        if isinstance(b.get('prevu'), dict):
            b['prevu']['p_home'] = round(p, 4)


def _mesures(points):
    """points : [(p annoncée pour le vainqueur RÉEL… non : p_home, y_home)]."""
    n = len(points)
    if not n:
        return None
    eps = 1e-6
    brier = sum((p - y) ** 2 for p, y in points) / n
    ll = -sum(y * math.log(max(p, eps)) + (1 - y) * math.log(max(1 - p, eps)) for p, y in points) / n
    ok = sum(1 for p, y in points if (p > 0.5) == (y == 1))
    return {'n': n, 'vainqueurs': ok, 'pct': round(100 * ok / n, 1), 'brier': round(brier, 4),
            'log_loss': round(ll, 4)}


def calibration(points, n_min=20):
    """Vu des DEUX joueurs : chaque match compte deux fois (p et 1 − p)."""
    deux = []
    for p, y in points:
        deux += [(p, y), (1 - p, 1 - y)]
    out = []
    for lo, hi in zip(BACS, BACS[1:]):
        s = [(p, y) for p, y in deux if lo <= p < hi or (hi == 1.0 and p == 1.0)]
        if len(s) >= n_min:
            out.append({'de': lo, 'a': hi, 'n': len(s), 'prevu': round(100 * sum(p for p, _ in s) / len(s), 1),
                        'reel': round(100 * sum(y for _, y in s) / len(s), 1)})
    return out


def _tranches(points, min_n=0):
    """24/11/2026 (paquet 423, Lucas : « fais ça ») : réussite par tranche de 5 points de confiance. Chaque point
    (p_oui, y) est lu du côté que l'algo jugeait le plus probable : confiance = max(p, 1 − p), « bon » = ce côté est
    arrivé. {« 65-70 » : {n, annonce_pct, bon, bon_pct}}. La page n'affiche une tranche qu'à partir de 100 matchs."""
    T = {}
    for p, y in points:
        c = max(p, 1 - p)
        i = min(int((c - 0.5) * 20 + 1e-9), 9)
        T.setdefault(f'{50 + 5 * i}-{55 + 5 * i}', []).append((c, int((p >= 0.5) == (y == 1))))
    out = {}
    for k in sorted(T, key=lambda x: int(x.split('-')[0])):
        L = T[k]
        if len(L) >= min_n:
            b = sum(x for _, x in L)
            out[k] = {'n': len(L), 'annonce_pct': round(100 * sum(c for c, _ in L) / len(L), 1), 'bon': b,
                      'bon_pct': round(100 * b / len(L), 1)}
    return out


# Projections montrées avec leur historique sur la fiche (paquet 423) ; les totaux de jeux attendent la correction du
# biais Challenger (étude 421 : annoncés 3 à 4 points trop bas).
PROJ_TRANCHES = ('set1_favori', 'sets_secs_favori', 'set_decisif', 'tie_break')


def reussite_tranches(racine, B):
    """Historique par tranche pour la fiche : vainqueur (même source que le bilan public) et projections de l'étude 421
    (figées avant le match). {projection: {circuit | « TOUS » : {tranche: [n, % annoncé, nombre de bons]}}} (compact)."""
    def compact(T):
        return {k: [x['n'], x['annonce_pct'], x['bon']] for k, x in (T or {}).items()}
    out = {'min_n': 100, 'vainqueur': dict({'TOUS': compact((B or {}).get('tranches'))},
                                           **{c: compact(v.get('tranches')) for c, v in ((B or {}).get('par_circuit') or {}).items()})}
    try:
        sys.path.insert(0, ICI)
        import etude_projections_tranches as EP
        par = {}
        for nom, circ, p, y in EP.evenements(racine):
            if nom in PROJ_TRANCHES or nom.startswith('handicap_favori_') and not nom.endswith('_bo5'):
                for c in ('TOUS', circ):
                    par.setdefault(nom, {}).setdefault(c, []).append((p, y))
        for nom, v in par.items():
            out[nom] = {c: compact(_tranches(pts)) for c, pts in v.items()}
    except Exception as e:  # noqa: BLE001
        print(f'::warning::historique des projections non calculé : {type(e).__name__}')
    return out


def _par_fiabilite(points_niv):
    """24/11/2026 (paquet 420, Lucas : « calcule le % de réussite par niveau de fiabilité ») : par niveau ANNONCÉ avant
    le match (tel qu'enregistré, jamais recalculé) : vainqueurs trouvés, % annoncé en moyenne pour le favori, n.
    Descriptif : rien n'est conclu sous 100 matchs (« assez » = False), la page le dit."""
    out = {}
    for niv in NIVEAUX_BILAN:            # 26/11/2026 (paquet 468) : seulement « normal » et « fragile » (anciens niveaux retirés)
        L = points_niv.get(niv) or []
        if L:
            out[niv] = dict(_mesures(L), confiance_pct=round(100 * sum(max(p, 1 - p) for p, _ in L) / len(L), 1),
                            assez=len(L) >= 100)
    return out


def fiabilite_reference(racine):
    """26/11/2026 (paquet 468) : tableau « fragile / normal » sur tous nos matchs terminés, classés hors échantillon
    (simulateur/note_par_match.py, reference_deux_niveaux, recalculé chaque lundi). Comptes et moyennes seulement."""
    d = (_lire(os.path.join(racine, 'simulateur', 'note_par_match.json')) or {}).get('reference_deux_niveaux')
    if not isinstance(d, dict) or not d.get('normal'):
        return None
    garder = ('n', 'vainqueurs', 'pct', 'confiance_pct', 'assez')
    niv = lambda x: {k: x[k] for k in garder if k in x} if isinstance(x, dict) else None
    return {'matchs': d.get('matchs'), 'calcule_le': d.get('calcule_le'),
            'normal': niv(d.get('normal')), 'fragile': niv(d.get('fragile')),
            'par_circuit': {c: {k: niv(v.get(k)) for k in ('normal', 'fragile') if v.get(k)}
                            for c, v in (d.get('par_circuit') or {}).items()}}


def bilan(resultats, debut=DEBUT_BILAN, seulement=None):
    lignes, points, par_c, par_jour = [], [], {}, {}
    par_f, par_cf = {}, {}
    for m in (resultats or {}).get('matchs') or []:
        if m.get('circuit') not in CIRCUITS or str(m.get('debut'))[:10] < debut or not connu(m):
            continue
        if seulement and not seulement(m):
            continue
        reel = m.get('reel') or {}
        if reel.get('interrompu') or reel.get('gagnant') not in ('home', 'away'):
            continue
        p, k = _juge(m)
        if p is None:
            continue
        y = 1 if reel['gagnant'] == 'home' else 0
        points.append((p, y))
        par_c.setdefault(m['circuit'], []).append((p, y))
        par_jour.setdefault(jour_paris(m['debut']), []).append((p, y))
        niv = (m.get('fiabilite') or {}).get('niveau')
        if niv in NIVEAUX_FIABILITE:
            par_f.setdefault(niv, []).append((p, y))
            par_cf.setdefault(m['circuit'], {}).setdefault(niv, []).append((p, y))
        lignes.append({'uid': m.get('uid'), 'debut': m['debut'], 'tournoi': m.get('tournoi'), 'circuit': m['circuit'],
                       'home': m['home'], 'away': m['away'], 'p_home': round(p, 3),
                       'gagnant': reel['gagnant'], 'score': reel.get('score'), 'juste': (p > 0.5) == (y == 1),
                       'fiabilite': m.get('fiabilite')})
    lignes.sort(key=lambda x: x['debut'], reverse=True)
    par_circuit = {}
    for c, v in par_c.items():
        jours_c = {}
        for x in lignes:
            if x['circuit'] == c:
                y = 1 if x['gagnant'] == 'home' else 0
                jours_c.setdefault(jour_paris(x['debut']), []).append((x['p_home'], y))
        par_circuit[c] = dict(_mesures(v), courbe=_courbe(jours_c),
                              derniers=[x for x in lignes if x['circuit'] == c][:40],
                              par_fiabilite=_par_fiabilite(par_cf.get(c) or {}), tranches=_tranches(v),
                              top_confiance=_top_confiance(v))                # 594
    return {'depuis': debut, 'global': _mesures(points), 'par_circuit': par_circuit,
            'par_fiabilite': _par_fiabilite(par_f), 'tranches': _tranches(points),
            'top_confiance': _top_confiance(points),                          # 594
            'calibration': calibration(points), 'courbe': _courbe(par_jour), 'derniers': lignes[:40]}


COURBE_N_MIN = 10        # la courbe démarre quand 10 matchs sont jugés (avant : un pourcentage sur 3 matchs)
TOP_PART, TOP_N_MIN = 0.30, 30


def _top_confiance(points, part=TOP_PART):
    """30/11/2026 (paquet 594, Lucas : « les % sur nos top 30 % de confiance, un tableau à part ») — les 30 % de matchs
    où le favori de l'algo avait le % le plus haut, contre les 70 % autres. Descriptif : le tri se fait sur le % ANNONCÉ
    avant le match (jamais sur le résultat). None sous 30 matchs."""
    if len(points) < TOP_N_MIN:
        return None
    conf = lambda py: max(py[0], 1 - py[0])  # noqa: E731
    tri = sorted(points, key=conf, reverse=True)
    k = max(1, math.ceil(len(tri) * part))

    def mes(L):
        if not L:
            return None
        m = _mesures(L)
        m['annonce_pct'] = round(100 * sum(conf(x) for x in L) / len(L), 1)
        return m
    return {'part_pct': round(100 * part), 'seuil_pct': round(100 * conf(tri[k - 1]), 1), 'haut': mes(tri[:k]),
            'reste': mes(tri[k:]), 'tous': mes(tri)}


def _courbe(par_jour):
    """Taux de vainqueurs trouvés cumulé jour après jour (Europe/Paris)."""
    cumul, out = [], []
    for j in sorted(par_jour):
        cumul += par_jour[j]
        if len(cumul) >= COURBE_N_MIN:
            mm = _mesures(cumul)
            out.append({'jour': j, 'n': mm['n'], 'pct': mm['pct'], 'v': mm['vainqueurs']})   # 698 : le compte exact (post Challenger de la semaine)
    return out


def rejoue(racine):
    """Calibration rejouée hors échantillon (entrainement_progressif.py : chaque semaine prédite avec un modèle
    entraîné sur les semaines d'avant). Version Simulation + Elo."""
    p = os.path.join(racine, 'simulateur', 'pronostics_hors_echantillon.jsonl.gz')
    points, jours = [], []
    try:
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            for l in f:
                r = json.loads(l)
                if r.get('circuit') in CIRCUITS and r.get('p_algo') is not None:
                    points.append((float(r['p_algo']), 1 if r['gagnant'] == 'home' else 0))
                    jours.append(r['jour'])
    except (OSError, ValueError):
        return None
    if not points:
        return None
    return {'du': min(jours), 'au': max(jours), 'global': _mesures(points), 'calibration': calibration(points)}


NIVEAUX_FIABILITE = ('fragile', 'normal', 'prudent', 'correct', 'solide')   # 464 : « normal » (deux niveaux mesurés)
NIVEAUX_BILAN = ('normal', 'fragile')     # 468 : le tableau public ne montre plus prudent / correct / solide


def perte_attendue(p):
    """Log loss MOYENNE attendue si la probabilité annoncée p est juste (entropie) : un match à 55 % « coûte »
    naturellement plus qu'un match à 85 %."""
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -(p * math.log(p) + (1 - p) * math.log(1 - p))


def par_niveau_fiabilite(matchs, cle='niveau'):
    """29/10/2026 — par niveau de fiabilité : vainqueurs trouvés, confiance annoncée et PERTE EXCÉDENTAIRE (log loss
    réelle − log loss attendue vu les probabilités annoncées). Comparer les niveaux sur le taux de vainqueurs trompe :
    les notes hautes vont souvent à des matchs serrés. Perte excédentaire ≈ 0 : l'annonce tient ; > 0 : plus d'erreur
    que prévu. Descriptif ; la règle de jugement de la note reste celle de rapport_validation_fiabilite.json."""
    par = {}
    for m in matchs:
        reel = m.get('reel') or {}
        niv = (m.get('fiabilite') or {}).get(cle)
        if reel.get('interrompu') or reel.get('gagnant') not in ('home', 'away') or niv not in NIVEAUX_FIABILITE:
            continue
        p, _ = _juge(m)
        if p is None:
            continue
        y = 1 if reel['gagnant'] == 'home' else 0
        q = min(max(p if y else 1 - p, 1e-6), 1 - 1e-6)
        par.setdefault(niv, []).append((max(p, 1 - p), (p >= .5) == (y == 1), -math.log(q), perte_attendue(p)))
    out = {}
    for niv in NIVEAUX_FIABILITE:
        L = par.get(niv) or []
        if L:
            n = len(L)
            out[niv] = {'n': n, 'vainqueurs_pct': round(100 * sum(x[1] for x in L) / n, 1),
                        'confiance_pct': round(100 * sum(x[0] for x in L) / n, 1),
                        'perte_excedentaire': round(sum(x[2] - x[3] for x in L) / n, 4),
                        'conclusion_possible': n >= 30}
    return out


def validation_fiabilite(resultats):
    """Cohorte strictement prospective de la fiabilité circuit.

    Une note recalculée sur un match déjà journalisé ne le fait pas entrer dans
    cette cohorte : la date du premier enregistrement doit elle aussi suivre
    l'activation. Les probabilités et le bilan historique restent inchangés.
    """
    sys.path.insert(0, ICI)
    from fiabilite import ACTIVE_LE, VERSION_FIABILITE

    def eligible(m):
        f = m.get('fiabilite') or {}
        return (f.get('version_fiabilite') == VERSION_FIABILITE
                and str(m.get('pronostique_le') or '')[:10] >= ACTIVE_LE)

    out = bilan(resultats, debut=ACTIVE_LE, seulement=eligible)
    out['par_niveau'] = par_niveau_fiabilite([m for m in resultats.get('matchs') or [] if eligible(m)])
    # 29/10/2026 : note v2 (sans la calibration) en fantôme, jugée seulement à partir du 30/10
    from fiabilite import ACTIVE_V2_LE, VERSION_V2
    out['v2'] = {'version': VERSION_V2, 'depuis': ACTIVE_V2_LE, 'par_niveau': par_niveau_fiabilite(
        [m for m in resultats.get('matchs') or [] if (m.get('fiabilite') or {}).get('version_v2') == VERSION_V2
         and str(m.get('pronostique_le') or '')[:10] >= ACTIVE_V2_LE], 'niveau_v2')}
    out.update({'version': VERSION_FIABILITE, 'depuis': ACTIVE_LE,
                'regle': "Premiers pronostics enregistrés après activation, portant la version circuit_v1 ; aucun ancien match recalculé."})
    return out


def qualite_donnees(racine, resultats=None):
    from qualite_donnees import auditer, couverture_pronostiques
    doc = _lire(os.path.join(racine, 'simulateur', 'profils_service.json'), {}) or {}
    out = auditer(doc)
    if out is not None:
        try:                                    # 29/10/2026 : joueurs actifs (30 derniers jours), le chiffre de tête
            from qualite_donnees import actifs
            out['actifs'] = actifs(doc, racine)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::joueurs actifs non calculés : {type(e).__name__}: {e}")
    if out is not None and resultats:
        # 28/10/2026 : couverture des joueurs réellement pronostiqués (mêmes matchs que le tableau des scores)
        matchs = [m for m in resultats.get('matchs') or [] if m.get('circuit') in CIRCUITS
                  and str(m.get('debut'))[:10] >= DEBUT_BILAN and connu(m)]

        def juge(m):
            reel = m.get('reel') or {}
            if reel.get('interrompu') or reel.get('gagnant') not in ('home', 'away'):
                return None
            p, _ = _juge(m)
            return None if p is None else (p, 1 if reel['gagnant'] == 'home' else 0)
        au_jour = documentation_au_jour(racine, matchs)
        out['pronostiques'] = couverture_pronostiques(doc, matchs, juge, au_jour)
        if out['pronostiques'] is not None and au_jour is not None:
            out['pronostiques']['source_tranches'] = dict(au_jour.sources)
    return out


def documentation_au_jour(racine, matchs, archive=None):
    """23/11/2026 (paquet 372) — documentation de chaque match AU JOUR DU MATCH : celle notée au pronostic (balles_min,
    depuis le paquet 368), sinon recalculée avec le MÊME compteur que la production (points de service cumulés avant
    le jour du match : archive Sackmann + feuilles). Sans archive Sackmann, None : le tableau garde l'ancienne mesure
    (balles d'aujourd'hui) et le dit (mesure_tranches)."""
    import collections as _co
    import donnees as DN
    archive = archive or os.environ.get('SACKMANN_DIR', '/tmp/sackmann')
    a_recalculer = [m for m in matchs if not isinstance(m.get('balles_min'), (int, float))]
    C, cache = None, {}
    if a_recalculer:
        if not DN.fichiers(archive, 2012):
            print('::warning::documentation au jour du match : archive Sackmann absente, ancienne mesure gardée')
            return None
        import elo as E_
        import etude_documentation as EDO
        C = EDO.Compteur(EDO.evenements(archive, racine))
        al = (_lire(os.path.join(racine, 'simulateur', 'elo_etat.json'), {}) or {}).get('alias') or {}
        jour_, n = None, None
        for m in sorted(a_recalculer, key=lambda m: str(m.get('debut'))):
            if str(m.get('debut'))[:10] != jour_:
                jour_ = str(m.get('debut'))[:10]
                n = EDO.fusionner(C.au(jour_), al)                    # paquet 375 : un joueur, pas une écriture
            cache[m.get('uid')] = int(min(EDO.balles(n, al, m['home']), EDO.balles(n, al, m['away'])))
    sources = _co.Counter()

    def f(m):
        b = m.get('balles_min')
        if isinstance(b, (int, float)):
            sources['note_au_pronostic'] += 1
            return b
        if m.get('uid') in cache:
            sources['recalculee'] += 1
            return cache[m.get('uid')]
        return None
    f.sources = sources
    return f


STATS_TEST = ('aces', 'doubles_fautes', 'premiere_pct', 'breaks', 'gagnes_1re_pct', 'gagnes_2e_pct', 'jeux', 'total_jeux')


def fiabilite_stats(racine, analyse=None):
    """29/10/2026 — ce qui est annoncé contre ce qui se passe : en direct (nos matchs, apres_match.analyser) par circuit,
    et le test sur matchs passés (rapport_match_simule.json, version ancrée sur l'Elo, la plus proche de la production).
    Même règle de fiabilité pour les deux (apres_match.fiabilite_stat)."""
    import apres_match as AM
    g = (analyse or {}).get('groupes') or {}
    direct = {k: {'matchs': v.get('matchs'), 'stats': v.get('stats') or {}, 'lignes': v.get('lignes') or {}}
              for k, v in g.items() if isinstance(v, dict)}
    test = None
    R = _lire(os.path.join(racine, 'simulateur', 'rapport_match_simule.json'), {}) or {}
    V = (R.get('versions') or {}).get('stats_seules') or {}
    if V:
        test = {'periode': R.get('periode'), 'matchs': R.get('matchs_simules'), 'stats': {}}
        for k in STATS_TEST:
            x = V.get(k) or {}
            if x.get('couverture_80_pct') is None:
                continue
            n = int(x.get('n') or 0)
            dans, sous, dessus = x['couverture_80_pct'], x.get('sous_p10_pct') or 0.0, x.get('au_dessus_p90_pct') or 0.0
            pos = [0] * round(n * dans / 100) + [-1] * round(n * sous / 100) + [1] * round(n * dessus / 100)
            fi = AM.fiabilite_stat(pos, [])['fiabilite'] if pos else 'rien'
            test['stats'][k] = {'n': n, 'dans_fourchette_pct': dans, 'sous_pct': sous, 'dessus_pct': dessus,
                                'erreur_moyenne': x.get('mae'), 'gain_vs_naif_pct': x.get('gain_vs_naif_pct'),
                                'correlation': x.get('correlation'), 'fiabilite': fi}
    # 11/11/2026 (paquet 225) : recalage case par case — variante en place et couverture depuis sa mise en place
    try:
        import recalage_stats as RS
        recal = RS.etat_pour_le_site(racine)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::état du recalage non lu : {type(e).__name__}: {e}')
        recal = None
    return {'en_direct': direct, 'test': test, 'recalage': recal}


def defaites_favoris(racine, resultats, maintenant=None):
    """30/11/2026 (paquet 581, Lucas) — pourquoi le favori de l'algo a perdu : section INTERNE (administrateur seulement,
    retirée de la copie publique du dépôt). Descriptif : rien n'entre dans le % (voir defaites_favoris.py)."""
    try:
        import defaites_favoris as DF
        maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
        depuis = (maintenant - dt.timedelta(days=DF.JOURS_LISTE + DF.FATIGUE_JOURS + 2)).date().isoformat()
        return DF.analyser(resultats, DF.minutes_par_joueur(racine, depuis), maintenant)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::défaites des favoris non calculées : {type(e).__name__}')
        return None


def desaccords(racine, analyse=None):
    """29/10/2026 — quand l'Elo et la simulation ne désignent pas le même vainqueur : qui avait raison ? En direct (nos
    matchs, apres_match) par circuit, et la référence sur les pronostics hors échantillon (entraînement semaine après
    semaine, depuis juin). Descriptif : ce sont les arbres, jugés chaque semaine, qui apprennent quoi en faire."""
    g = (analyse or {}).get('groupes') or {}
    direct = {k: v['desaccord'] for k, v in g.items() if isinstance(v, dict) and v.get('desaccord')}
    ref = {}
    try:
        with gzip.open(os.path.join(racine, 'simulateur', 'pronostics_hors_echantillon.jsonl.gz'), 'rt', encoding='utf-8') as f:
            X = [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError):
        X = []
    for c in ('TOUS',) + CIRCUITS:
        L = [x for x in X if x.get('p_algo') is not None and (c == 'TOUS' or x.get('circuit') == c)]
        D_ = [x for x in L if (x['p_elo'] >= .5) != (x['p_sim'] >= .5)]
        if not D_:
            continue
        juste = lambda p, x: (p >= .5) == (x['gagnant'] == 'home')
        A_ = [x for x in L if (x['p_elo'] >= .5) == (x['p_sim'] >= .5)]
        ref[c] = {'matchs': len(L), 'desaccords': len(D_), 'part_pct': round(100 * len(D_) / len(L), 1),
                  'elo_pct': round(100 * sum(juste(x['p_elo'], x) for x in D_) / len(D_), 1),
                  'simulation_pct': round(100 * sum(juste(x['p_sim'], x) for x in D_) / len(D_), 1),
                  'affiche_pct': round(100 * sum(juste(x['p_algo'], x) for x in D_) / len(D_), 1),
                  'accord_pct': round(100 * sum(juste(x['p_algo'], x) for x in A_) / len(A_), 1) if A_ else None}
    return {'en_direct': direct, 'reference': ref} if (direct or ref) else None


def journal_changements(racine, analyse=None):
    """29/10/2026 — journal des changements du modèle (simulateur/journal_changements.json) + comparaison en direct du
    modèle fantôme (Elo en place contre Elo d'avant les changements, sur les mêmes matchs réels)."""
    doc = _lire(os.path.join(racine, 'simulateur', 'journal_changements.json'), {}) or {}
    if not doc:
        return None
    # 11/11/2026 (paquet 227) : le journal est PUBLIÉ sur le site. Une entrée de travail interne (champ « prive ») reste
    # dans le fichier, lue par les outils privés, mais n'est jamais publiée ; le repère dit que le filtre est passé.
    doc = dict(doc, changements=[c for c in doc.get('changements') or [] if not (isinstance(c, dict) and c.get('prive'))],
               entrees_internes_masquees=True)
    g = ((analyse or {}).get('groupes') or {})
    doc['fantome'] = {k: v['fantome'] for k, v in g.items() if isinstance(v, dict) and v.get('fantome')}
    # 29/10/2026 : un fantôme par changement (ITF hommes + femmes ensemble, ITF femmes seules, σ du Challenger)
    T = g.get('TOUS') or {}
    doc['fantomes'] = [dict(T[k], cle=k) for k in ('fantome', 'fantome_itf_femmes', 'fantome_sigma', 'fantome_forme_service', 'fantome_entree',
                                                 'fantome_serveuses_wta', 'fantome_elo_service_retour',
                                                 'fantome_forme_set', 'fantome_changement_surface',
                                                 'fantome_retour_absence', 'fantome_age',
                                                 'fantome_favori_outsider', 'fantome_favori_sous_estime',
                                                 'fantome_tiebreak', 'fantome_documentation_faible', 'fantome_format_match',
                                                 'fantome_grand_chelem', 'fantome_qualifs_grand_chelem',
                                                 'fantome_favori_moins_documente', 'fantome_favori_moins_doc_sous_500',
                                                 'fantome_favori_moins_doc_1500_3000') if T.get(k)]
    return doc


ABANDON_J = 90


def ajouter_abandons(lignes, racine, maintenant=None):
    """ligne['abandon_recent'] = [jours depuis le dernier abandon de home, de away] (≤ 90 jours, sinon None)."""
    import elo as E
    import feuilles as FE
    dern = {}
    for r in FE.lire(racine):
        txt = str((r.get('statut') or {}).get('texte') or '').lower()
        if 'retired' not in txt or r.get('vainqueur') not in (1, 2) or not r.get('jour'):
            continue
        perdant = r['away'] if r['vainqueur'] == 1 else r['home']
        k = E.cle(perdant.get('nom'))
        dern[k] = max(dern.get(k, ''), r['jour'])
    for x in lignes:
        try:
            j0 = _utc(x.get('debut_utc') or x['debut']).date()
        except (KeyError, TypeError, ValueError):
            continue
        v = []
        for n in (x.get('home'), x.get('away')):
            d = dern.get(E.cle(n))
            jours = (j0 - dt.date.fromisoformat(d)).days if d else None
            v.append(jours if jours is not None and 0 < jours <= ABANDON_J else None)
        if any(v):
            x['abandon_recent'] = v


def ajouter_pays(lignes, racine, alias=None):
    """04/11/2026 — ligne['pays'] = [code ISO alpha-3 de home, de away] (fiches TennisApi, la plus récente gagne) ;
    sert au drapeau du post X. Absent si aucun des deux n'est connu."""
    import elo as E
    import feuilles as FE
    alias = alias or {}
    k = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None
    pays = {}
    for r in sorted(FE.lire(racine), key=lambda r: r.get('jour') or ''):
        for cote in ('home', 'away'):
            j = r.get(cote) or {}
            code = str(j.get('pays') or '').upper()
            if j.get('nom') and len(code) == 3 and code.isalpha():
                pays[k(j['nom'])] = code
    for x in lignes:
        v = [pays.get(k(x.get('home'))), pays.get(k(x.get('away')))]
        if any(v):
            x['pays'] = v


ANNULES = ('walkover', 'canceled', 'cancelled', 'postponed')


def retirer_annules(matchs, racine, maintenant):
    """Matchs sans les forfaits / annulations / reports connus des feuilles TennisApi (jour du match ± 1)."""
    try:
        import feuilles as FE
        depuis = (maintenant.date() - dt.timedelta(days=2)).isoformat()
        fiches_ = FE.lire(racine, depuis=depuis)
        idx = FE.Index(fiches_)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::feuilles illisibles, forfaits non filtrés : {e}')
        return dedoublonner_site(matchs)
    try:
        import controle_donnees as CD
        idx_j = CD.ParJoueur(fiches_)
    except Exception:  # noqa: BLE001
        idx_j = None
    out = []
    for m in matchs:
        try:
            fi, _ = idx.trouver(str(m['debut'])[:10], m.get('home'), m.get('away'))
        except Exception:  # noqa: BLE001
            fi = None
        txt = str(((fi or {}).get('statut') or {}).get('texte') or '').lower()
        if txt in ANNULES:
            print(f"Retiré de la liste du jour ({txt}) : {m.get('home')} – {m.get('away')}")
            continue
        # 18/11/2026 (paquet 272) : pas de feuille pour la paire, mais un des joueurs joue un AUTRE adversaire à ± 3 h
        # de l'horaire annoncé (repêché, remplaçant) : le match annoncé n'aura pas lieu (ex. Carabelli – Meligeni Alves)
        if fi is None and m.get('debut') and _remplace(m, idx_j):
            print(f"Retiré de la liste du jour (adversaire remplacé) : {m.get('home')} – {m.get('away')}")
            continue
        out.append(m)
    return dedoublonner_site(out)


def _remplace(m, idx_j):
    try:
        return bool(idx_j and idx_j.remplace(m))
    except Exception:  # noqa: BLE001
        return False


def dedoublonner_site(matchs):
    """18/11/2026 (paquet 272) — un match reprogrammé (autre jour, autre uid) apparaissait deux fois : même paire à
    moins de 48 h, on garde l'horaire le plus récent connu (le dernier publié par la source), sinon le plus tardif."""
    import elo as E
    def cle(m):                          # même circuit, même tournoi, mêmes joueurs (clés Elo, sinon les noms)
        c = m.get('cles') or []
        j = frozenset(c) if len(c) == 2 and all(c) else frozenset((E.cle(m.get('home') or ''), E.cle(m.get('away') or '')))
        return (m.get('circuit'), str(m.get('tournoi') or '').lower(), j)
    jeter = set()
    G = {}
    for m in matchs:
        if m.get('home') and m.get('away') and m.get('debut'):
            G.setdefault(cle(m), []).append(m)
    for L in G.values():
        if len(L) < 2:
            continue
        L = sorted(L, key=lambda m: (not m.get('commence_garde'), str(m.get('debut'))))
        garde = L[-1]
        for m in L[:-1]:
            try:
                proche = abs((_utc(garde['debut']) - _utc(m['debut'])).total_seconds()) < 48 * 3600
            except (TypeError, ValueError):
                proche = False
            if proche:
                jeter.add(id(m))
                print(f"Doublon retiré (match reprogrammé) : {m.get('uid')} → {garde.get('uid')}")
    return [m for m in matchs if id(m) not in jeter]


GARDER_COMMENCES_H = 24


def premier_debut(l):
    """524 : la plus tôt des heures annoncées pour ce match (debut_annonce si connue, sinon debut), en UTC."""
    t = _utc(l['debut'])
    try:
        return min(t, _utc(l['debut_annonce'])) if l.get('debut_annonce') else t
    except (TypeError, ValueError):
        return t


def noter_debut_annonce(lignes, ancien_doc):
    """524 : garde, pour chaque match déjà publié, la PREMIÈRE heure annoncée (le programme la repousse souvent)."""
    avant = {l.get('uid'): l for l in (ancien_doc or {}).get('matchs') or [] if l.get('uid') and l.get('debut')}
    for l in lignes:
        a = avant.get(l.get('uid'))
        if not a or not l.get('debut'):
            continue
        try:
            p = premier_debut(a)
            if p < _utc(l['debut']):
                l['debut_annonce'] = p.strftime('%Y-%m-%dT%H:%M')
        except (TypeError, ValueError):
            continue
    return lignes


def garder_commences(lignes, ancien_doc, maintenant, racine=None):
    """06/11/2026 (paquet 209) — un match COMMENCÉ disparaît des pronostics du passage suivant (la source des matchs à
    venir ne le donne plus) : Fritz – Alcaraz, en cours, n'était plus sur le site, ni ses scores en direct. On garde
    donc, tel qu'il était affiché (le dernier % d'avant match), chaque match de la version précédente du site qui a
    commencé depuis moins de 24 h (6 h jusqu'au paquet 217 ; 24 h pour garder les statistiques après le match) et que le nouveau passage n'a plus. Forfaits et annulations connus : retirés.
    Marqué « commence_garde » : validation_vitrine.py ne lui demande pas le nombre de simulations du passage en cours
    (il a été simulé, et contrôlé, au passage précédent)."""
    vus = {l.get('uid') for l in lignes}
    # 23/11/2026 (paquet 387) : la version précédente peut être la copie PUBLIQUE du dépôt (paquet 378 : matchs « à
    # l'affiche » seulement, marqués verrou, sans simulation) quand la version complète n'a pas été rapatriée (chaîne
    # courte du paquet, panne du coffre). Ces entrées ne sont jamais gardées : elles rendraient le site invalide.
    # 27/11/2026 (paquet 524, Lucas : « Ribeiro – Roncadelli n'apparaît plus sur le site alors qu'il y était tout à
    # l'heure ») : un match RETARDÉ par le programme (13 h → 17 h 30 → … → 21 h 30) qui commence AVANT sa dernière heure
    # annoncée disparaissait — la source ne le donne plus (il est en cours) et son « début » gardé était encore à venir.
    # On compte donc depuis la PREMIÈRE heure annoncée (debut_annonce, conservée d'un passage à l'autre) : un match
    # jamais encore dû qui disparaît (annulé, faux tableau) n'est toujours pas gardé.
    garde = [dict(l, commence_garde=True) for l in (ancien_doc or {}).get('matchs') or []
             if l.get('uid') and l['uid'] not in vus and l.get('debut') and not l.get('verrou')
             and maintenant - dt.timedelta(hours=GARDER_COMMENCES_H) < premier_debut(l) <= maintenant]
    if garde and racine:
        garde = retirer_annules(garde, racine, maintenant)
    return dedoublonner_site(sorted(lignes + garde, key=lambda l: (str(l.get('debut')), str(l.get('uid')))))   # paquet 272


def live_reevaluation(racine):
    """06/11/2026 — σ de la forme du jour lue pendant le match, par circuit (0 = circuit retiré) : la page s'en sert
    pour réévaluer le % en direct (simulateur/etude_live_reevaluation.py, suivi chaque semaine)."""
    try:
        with open(os.path.join(racine, 'simulateur', 'live_reevaluation.json'), encoding='utf-8') as f:
            e = json.load(f)
        return {'sigma': {c: (float(e['sigma'].get(c, 0.0)) if e['en_place'].get(c) else 0.0)
                          for c in ('ATP', 'WTA', 'CH')}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {'sigma': {'ATP': 0.0, 'WTA': 0.0, 'CH': 0.0}}



_PROFIL_1262 = {}


def profil_1262(racine, circuit, mk):
    """1262 (01/01/2027, Lucas : « voir les différents % que l'algo estime ») — le « déjà vu » du PROFIL du match
    (simulateur/etude_profil_lignes_tennis.py → simulateur/profil_lignes_tennis.json) : nos matchs passés (au meilleur des
    3) dont les % « au moins un tie-break » et « set décisif » annoncés tombaient dans les mêmes tranches de 10 points ;
    ce qu'on annonçait et ce qui est arrivé (tie-break, set décisif, plus de 20,5 jeux). Dans le circuit avec 30 matchs
    au moins, sinon tous circuits (« tous »). Descriptif : ne change aucun %. {"n", "tous", "an", "re", "t"} ou None."""
    if racine not in _PROFIL_1262:
        try:
            with open(os.path.join(racine, 'simulateur', 'profil_lignes_tennis.json'), encoding='utf-8') as f:
                _PROFIL_1262[racine] = json.load(f)
        except (OSError, ValueError):
            _PROFIL_1262[racine] = {}
    T = _PROFIL_1262[racine] or {}
    tb, sd = (mk or {}).get('tie_break'), (mk or {}).get('set_decisif')
    if not T or (mk or {}).get('meilleur_des', 3) != 3 or not isinstance(tb, (int, float)) or not isinstance(sd, (int, float)):
        return None
    t = [min(9, max(0, int(tb * 10))), min(9, max(0, int(sd * 10)))]
    k, n_min = f"{t[0]},{t[1]}", int(T.get('n_case') or 30)
    for tous, tab in ((False, (T.get('circuits') or {}).get(circuit) or {}), (True, T.get('tous') or {})):
        c = tab.get(k)
        if isinstance(c, list) and len(c) == 3 and c[0] >= n_min:
            return {'n': c[0], 'tous': tous, 'an': c[1], 're': c[2], 't': t}
    return None


def construire(racine, maintenant=None):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    global BIAIS_ANNEXES
    BIAIS_ANNEXES = _lire(os.path.join(racine, 'simulateur', 'biais_annexes.json'), {}) or None
    pron = _lire(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics.json'), {}) or {}
    etat = _lire(os.path.join(racine, 'simulateur', 'elo_etat.json'), {})
    sys.path.insert(0, ICI)
    import elo as E
    etat = E.migrer_etat(etat)
    ancien_doc = _lire(os.path.join(racine, SORTIE), {}) or {}
    precedent = ancien_doc.get('match_du_jour')
    matchs = [m for m in pron.get('matchs') or [] if m.get('circuit') in CIRCUITS and version(m)[1] and connu(m)]
    # 06/11/2026 (paquet 195) : un match ANNULÉ avant d'être joué (forfait, annulé, reporté d'après la feuille TennisApi)
    # sort de la liste du jour — Berrettini – Alcaraz (forfait) restait affiché et dans les classements. Le choix du
    # match du jour n'est pas modifié : il se fait, comme avant, parmi les matchs qui auront vraiment lieu.
    matchs = retirer_annules(matchs, racine, maintenant)
    d0 = ancien_doc.get('defi') if isinstance(ancien_doc.get('defi'), dict) else {}
    # 996 : un match déjà au défi de CE jour (défi ouvert la veille, pendant un concours) ne devient pas le match du jour.
    # Hors concours, rien n'est écarté : le choix du match du jour ne change pas.
    aujourdhui = maintenant.astimezone(_paris()).date().isoformat()
    veille_ouverte = bool((concours_du_jour(aujourdhui) or {}).get('ouvre_veille_h')) and d0.get('jour') == aujourdhui
    mdj = choisir_match_du_jour(matchs, etat, maintenant, precedent,
                                [x.get('uid') for x in d0.get('matchs') or []] if veille_ouverte else (),
                                jour=jour_defi(maintenant))      # 1001 : pendant l'Open, la nuit à venir dès midi
    deja_defi = [x.get('uid') for x in d0.get('matchs') or []] if mdj and d0.get('jour') == mdj.get('jour') else []
    offert2 = choisir_match_offert(matchs, etat, maintenant, mdj, ancien_doc.get('match_offert'), deja_defi)   # 642
    # 05/11/2026 : le match du jour de la VEILLE, pour la carte bilan du matin (scripts/video_simulation.py --bilan)
    veille = (precedent if precedent and (not mdj or precedent.get('jour') != mdj.get('jour'))
              else ancien_doc.get('match_du_jour_veille'))
    a_venir = sorted((m for m in matchs if _utc(m['debut']) > maintenant - dt.timedelta(hours=3)),
                     key=lambda m: (m['debut'], m['uid']))
    lignes = [ligne_match(m, complet=True) for m in a_venir]
    # Bloc descriptif calculé hors du moteur de probabilité : simple fusion par UID.
    styles_doc = _lire(os.path.join(racine, 'simulateur', 'styles_descriptifs.json'), {}) or {}
    styles = styles_doc.get('matchs') or {}
    ajouter_styles_descriptifs(lignes, styles_doc)
    # 13/11/2026 (paquet 252) : style de jeu d'après les coups (styles_jeu.py, Match Charting Project) ; descriptif
    jeu_doc = (_lire(os.path.join(racine, 'simulateur', 'styles_jeu.json'), {}) or {}).get('matchs') or {}
    for ligne in lignes:
        b_ = jeu_doc.get(ligne.get('uid'))
        if b_ and b_.get('descriptif_seulement') is True and len(b_.get('joueurs') or []) == 2:
            ligne['styles_jeu'] = b_
    rythme_doc = _lire(os.path.join(racine, 'simulateur', 'profil_rythme.json'), {}) or {}
    try:
        import elo as E
        alias = dict(E.migrer_etat(etat).get('alias') or {})
    except Exception:
        alias = {}
    ajouter_rythme(lignes, rythme_doc, alias)
    # 12/11/2026 (paquet 249) : points marqués et comment (coups_joueurs.json, Match Charting Project) ; descriptif
    ajouter_points_marques(lignes, _lire(os.path.join(racine, 'simulateur', 'coups_joueurs.json'), {}) or {}, alias)
    # 06/11/2026 (paquet 210) : séries, face-à-face, réussite par rapport aux chances (infos_avant_match.py) ; descriptif
    avant = (_lire(os.path.join(racine, 'simulateur', 'infos_avant_match.json'), {}) or {}).get('matchs') or {}
    for ligne in lignes:
        if avant.get(ligne.get('uid')):
            ligne['avant_match'] = avant[ligne['uid']]
    # 1253 (31/12/2026) : les points à défendre ICI (simulateur/points_defendre.json : ce que chaque joueur a marqué dans
    # ce tournoi l'an dernier, barème officiel, estimation) ; descriptif, jamais dans le %
    ajouter_points_defendre(lignes, _lire(os.path.join(racine, 'simulateur', 'points_defendre.json'), {}) or {})
    # 04/11/2026 — vitesse du court (vitesse_courts.py : CPI officiel quand il existe, sinon estimé) ; information seule
    vit_doc = _lire(os.path.join(racine, 'simulateur', 'vitesse_courts.json'), {}) or {}
    if vit_doc.get('tournois'):
        import vitesse_courts as VC
        for ligne in lignes:
            try:
                v_ = VC.vitesse_du_match(vit_doc, ligne.get('circuit'), ligne.get('tournoi'),
                                         dt.date.fromisoformat(str(ligne.get('debut'))[:10]))
            except (ValueError, TypeError):
                v_ = None
            if v_:
                ligne['vitesse_court'] = {k: v_.get(k) for k in ('cpi_estime', 'cpi_officiel', 'classe', 'annee', 'points')}
                # 05/11/2026 : historique du tournoi pour le visuel (jauge + courbe des éditions)
                h_ = VC.historique(vit_doc, ligne.get('circuit'), ligne.get('tournoi'), v_.get('annee'))
                if len(h_) >= 2:
                    ligne['vitesse_court']['historique'] = h_
    # 28/10/2026 — lignes de paris calculées par l'algo (distribution exacte) et duel service ↔ retour
    import lignes_algo as MD
    duel = MD.Duel.charger(racine)
    cle_c = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None
    try:                                    # 05/11/2026 : ligne tie-break corrigée sur les circuits où c'est adopté
        import fantomes_circuits as FCI
        tb_adopte = (FCI.lire(racine) or {}).get('tiebreak') or []
    except Exception:  # noqa: BLE001
        tb_adopte = []
    for ligne in lignes:
        mk = MD.lignes(ligne.get('distribution_scores'), ligne.get('p_home', 0.5), ligne.get('meilleur_des') or 3)
        mk = MD.appliquer_tiebreak(mk, ligne.get('circuit'), tb_adopte)
        if mk:
            ligne['lignes_algo'] = mk
            pf = profil_1262(racine, ligne.get('circuit'), mk)     # 1262 : le « déjà vu » du profil (descriptif ; hors de
            if pf:                                                 # lignes_algo, que d'autres scripts parcourent clé par clé)
                ligne['profil_lignes'] = pf
        du = duel.match(cle_c(ligne.get('home')), cle_c(ligne.get('away')), ligne.get('circuit'), ligne.get('surface'))
        if du:
            ligne['duel'] = du
    try:
        MD.journaliser(lignes, racine, maintenant)
    except OSError as e:
        print(f'::warning::journal des lignes non écrit : {e}')
    # 28/10/2026 — documentation des joueurs (balles de service effectives, comme la production)
    try:
        from qualite_donnees import balles_par_nom
        b_de = balles_par_nom(_lire(os.path.join(racine, 'simulateur', 'profils_service.json'), {}) or {},
                              [n for x in lignes for n in (x.get('home'), x.get('away'))])
        for ligne in lignes:
            ligne['documentation'] = [b_de(ligne.get('home')), b_de(ligne.get('away'))]
    except Exception as e:  # noqa: BLE001
        print(f'::warning::documentation des joueurs non calculée : {type(e).__name__}: {e}')
    # 06/11/2026 (paquet 196) — fourchette à 80 % autour du % : incertitude sur le NIVEAU des joueurs (fourchette.py) ;
    # information seule, le % ne change pas. Contrôle du 06/11 : la clôture Pinnacle tombe dedans 72 % du temps
    # (760 matchs) et l'écart algo / clôture grandit avec la largeur (5,3 → 7,7 points du tiers étroit au tiers large).
    try:
        import fourchette as FO
        mj = {m['uid']: m.get('matchs_joues') for m in a_venir}
        for ligne in lignes:
            s_ = ligne.get('simulation') or {}
            fo = FO.fourchette(ligne.get('p_home'), s_.get('a'), s_.get('b'), ligne.get('documentation'),
                               mj.get(ligne['uid']), s_.get('sets_gagnants') or 2, s_.get('tb_final'), graine=ligne['uid'])
            if fo:
                ligne['fourchette'] = list(fo)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::fourchettes non calculées : {type(e).__name__}: {e}')
    resultats = _lire(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), {})
    # 28/10/2026 — fiches figées (premier et dernier pronostic avant le match), évolution, bilans après match
    apres, analyse_am = {}, None
    # 29/10/2026 — abandon récent (≤ 90 jours) : 3,1 % d'abandon au match suivant contre 1,5 % (19 502 joueurs-matchs)
    try:
        ajouter_abandons(lignes, racine)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::abandons récents non calculés : {type(e).__name__}: {e}')
    try:
        ajouter_pays(lignes, racine, alias)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::pays des joueurs non calculés : {type(e).__name__}: {e}')
    # 07/11/2026 (paquet 216) — cartes des joueurs (note, six attributs, surfaces, identité) ; descriptif seulement
    try:
        import cartes_joueurs as CJ
        CJ.ajouter_cartes(lignes, racine, etat)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::cartes des joueurs non calculées : {type(e).__name__}: {e}')
    # 11/11/2026 (paquet 220) — météo et conditions du lieu (tiroir de la fiche) ; dit ce qui entre dans le %
    try:
        import meteo_match as MM
        MM.ajouter_meteo(lignes, racine)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::météo des matchs non calculée : {type(e).__name__}: {e}')
    try:
        import apres_match as AM
        facteurs_doc = _lire(os.path.join(racine, 'simulateur', 'facteurs.json'), {}) or {}
        version_m = AM.version_modele(etat, facteurs_doc)
        fiches = AM.figer(lignes, racine, maintenant, version_m)
        for ligne in lignes:
            ev = AM.evolution(fiches.get(ligne['uid']), ligne, version_m)
            if ev:
                ligne['evolution'] = ev
        B = AM.bilans(racine, resultats)
        apres = AM.pour_le_site(B, jours=3, maintenant=maintenant)
        analyse_am = AM.analyser(B)
        with open(os.path.join(racine, AM.SORTIE_ANALYSE), 'w', encoding='utf-8') as f:
            json.dump(analyse_am, f, ensure_ascii=False, indent=1)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::après-match non calculé : {type(e).__name__}: {e}')
    for l_ in lignes:                           # 26/11/2026 (paquet 456) : heure du calcul de CE match (images et textes)
        l_.setdefault('calcule_le', pron.get('genere_le'))
    noter_debut_annonce(lignes, ancien_doc)                             # 524 : première heure annoncée
    lignes = garder_commences(lignes, ancien_doc, maintenant, racine)   # les matchs gardés gardent leur heure de calcul
    bilan_tout = bilan(resultats)
    aligner_apres_match(apres, resultats)        # 738 : « l'algo lui donnait » = le % du bilan, sur la même carte
    try:                                         # 556 : « Défie l'algo » (Arena)
        defi = choisir_defi(matchs, etat, maintenant, mdj, ancien_doc.get('defi'), resultats, racine, offert2)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::défi du jour non calculé : {type(e).__name__}: {e}')
        defi = ancien_doc.get('defi')
    return {'defi': defi, 'genere_le': maintenant.isoformat(timespec='seconds'), 'pronostics_du': pron.get('genere_le'),
            'simulations': pron.get('simulations') or 20000, 'match_du_jour': mdj, 'match_du_jour_veille': veille,
            'match_offert': offert2,
            'qualite_horodatages': pron.get('qualite_horodatages'),
            'styles_descriptifs_source': ({'archive_jusqu_au': styles_doc.get('archive_jusqu_au'),
                                           'feuilles_recentes': styles_doc.get('feuilles_recentes'),
                                           'regle': styles_doc.get('regle')} if styles else None),
            'matchs': lignes, 'bilan': bilan_tout, 'apres_match': apres,
            # 24/11/2026 (paquet 423) : historique de l'algo par tranche de %, affiché sur la fiche (règle : 100 matchs)
            'reussite_tranches': reussite_tranches(racine, bilan_tout),
            # 23/11/2026 (paquet 389, Lucas) : le même bilan sur les 30 derniers jours (le modèle d'aujourd'hui)
            'bilan_30j': bilan(resultats, max(DEBUT_BILAN, (maintenant - dt.timedelta(days=29)).astimezone(_paris()).date().isoformat())),
            # 1053 (16/12/2026, Lucas : « 7 derniers jours » sur le tableau des scores) : le même bilan sur 7 jours
            'bilan_7j': bilan(resultats, max(DEBUT_BILAN, (maintenant - dt.timedelta(days=6)).astimezone(_paris()).date().isoformat())),
            'controle_scenarios': controle_scenarios(racine),
            'journal_changements': journal_changements(racine, analyse_am),
            'bilan_lignes': bilan_lignes(racine, resultats),
            'fiabilite_stats': fiabilite_stats(racine, analyse_am),
            'desaccords': desaccords(racine, analyse_am),
            'defaites_favoris': defaites_favoris(racine, resultats, maintenant),   # 581 : interne
            'validation_fiabilite': validation_fiabilite(resultats),
            'fiabilite_reference': fiabilite_reference(racine),
            'qualite_donnees': qualite_donnees(racine, resultats),
            'rejoue': rejoue(racine),
            'live_reevaluation': live_reevaluation(racine)}


DISTRIBUTION_P_MIN = 0.001


def questions(D_):
    """05/11/2026 — « Demande à l'algo » : réponses calculées sur la distribution COMPLÈTE (avant compactage), pour
    chaque joueur j (0 = home) : sans perdre de set, au moins un set, 1er set et match, plus de n jeux (n = 0…24),
    victoire avec plus de n jeux d'écart (n = 0…15) ; pour le match : plus de n jeux (n = 12…45), au moins un tie-break."""
    tot = sum(float(r['probabilite']) for r in D_ or [])
    if not tot:
        return None
    out = {'j': [{'deux': 0.0, 'un_set': 0.0, 's1m': 0.0, 'jeux_j': [0.0] * 25, 'ecart': [0.0] * 16} for _ in (0, 1)],
           'total': [0.0] * 34, 'total_debut': 12, 'tb': 0.0}
    for r in D_:
        q, sc, v = float(r['probabilite']) / tot, [tuple(x) for x in r['score']], r.get('vainqueur')
        jeux = [sum(h[i] for h in sc) for i in (0, 1)]
        if any(max(h) == 7 and min(h) == 6 for h in sc):
            out['tb'] += q
        for n in range(34):
            if jeux[0] + jeux[1] > 12 + n:
                out['total'][n] += q
        for j in (0, 1):
            o = out['j'][j]
            sets_j = sum(h[j] > h[1 - j] for h in sc)
            o['deux'] += q if v == j and sets_j == len(sc) else 0.0
            o['un_set'] += q if sets_j >= 1 else 0.0
            o['s1m'] += q if v == j and sc[0][j] > sc[0][1 - j] else 0.0
            for n in range(25):
                if jeux[j] > n:
                    o['jeux_j'][n] += q
            for n in range(16):
                if v == j and jeux[j] - jeux[1 - j] > n:
                    o['ecart'][n] += q
    r4 = lambda x: round(x, 4)
    for o in out['j']:
        for k in ('deux', 'un_set', 's1m'):
            o[k] = r4(o[k])
        o['jeux_j'], o['ecart'] = [r4(x) for x in o['jeux_j']], [r4(x) for x in o['ecart']]
    out['total'], out['tb'] = [r4(x) for x in out['total']], r4(out['tb'])
    return out


def scenarios(D_, sets=None):
    """11/11/2026 (paquet 221) — « Scénarios du match » : voir simulateur/scenarios_match.py (paquet 222)."""
    import scenarios_match as SM
    return SM.scenarios(D_, sets)


def controle_scenarios(racine):
    """11/11/2026 (paquet 222) — contrôle des scénarios sur nos matchs réels (scenarios_match.controle), résumé."""
    try:
        import scenarios_match as SM
        c = SM.controle(racine)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::contrôle des scénarios non calculé : {type(e).__name__}: {e}')
        return None
    return {'matchs': c['matchs'], 'groupes': c['groupes']} if c.get('matchs') else None


def compacter(doc, p_min=DISTRIBUTION_P_MIN):
    """29/10/2026 — la distribution exacte compte ~1 470 scores par match (6,6 Mo sur 7,6 Mo pour le fichier) ; le site
    n'en lit aucune ligne. Tout ce qui s'en sert (lignes de l'algo, rythme, fiches figées) tourne AVANT, sur la
    distribution complète. On publie les scores à 0,1 % et plus, plus la masse restante (« distribution_reste ») :
    la somme publiée reste exactement 1 (contrôlée par validation_vitrine)."""
    for m in doc.get('matchs') or []:
        D_ = m.get('distribution_scores')
        if not D_:
            continue
        if m.get('distribution_reste') is not None and m.get('scenarios'):
            # 25/11/2026 (paquet 454) : match COMMENCÉ gardé de la version précédente (garder_commences) — sa distribution
            # est déjà coupée (scores sous 0,1 %, surtout les 3 sets) ; ses scénarios et questions, calculés au passage
            # précédent sur la distribution complète, sont gardés tels quels. Avant : recalculés sur la distribution
            # coupée (Kicker – Moller, 25/11 : « Kicker en 3 sets : 0 % » pour 13 % au score en sets).
            continue
        m['questions'] = questions(D_)          # 05/11/2026 : sur la distribution complète, avant de la couper
        m['scenarios'] = scenarios(D_, m.get('sets'))   # paquet 221 ; paquet 325 : cohérents avec le score en sets
        garde = [r for r in D_ if float(r['probabilite']) >= p_min] or D_[:1]
        m['distribution_scores'] = garde
        m['distribution_reste'] = round(1.0 - sum(float(r['probabilite']) for r in garde), 12)
    return doc


# 29/11/2026 (paquet 574, Lucas : « Bruno (2002) Oliveira ») — la source des matchs ajoute parfois l'année de naissance
# au milieu du nom pour séparer deux homonymes. Elle est retirée des noms AFFICHÉS (home, away) du site seulement :
# l'identifiant du match (uid) et la chaîne ne changent pas (l'algo reconnaissait déjà le joueur : elo.cle ignore
# l'année).
ANNEE_NOM = re.compile(r'\s*\((?:19|20)\d{2}\)\s*')


def nom_affiche(n):
    return re.sub(r'\s+', ' ', ANNEE_NOM.sub(' ', n)).strip() if isinstance(n, str) and ANNEE_NOM.search(n) else n


def noms_affiches(x):
    """Dans tout le document du site, les valeurs « home » et « away » sans l'année de naissance."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ('home', 'away') and isinstance(v, str):
                x[k] = nom_affiche(v)
            else:
                noms_affiches(v)
    elif isinstance(x, list):
        for v in x:
            noms_affiches(v)
    return x


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    global RECALAGE_STATS
    try:                                # 04/11/2026 : recalage des statistiques annoncées, s'il est adopté
        import recalage_stats as RS
        RECALAGE_STATS = RS.lire_coefs(racine)
        global SALLE_STATS
        SALLE_STATS = RS.decalages_salle(racine, RS.salle_retiree(racine)) or None
    except Exception as e:  # noqa: BLE001
        print(f'::warning::recalage des statistiques non lu : {type(e).__name__}: {e}')
        RECALAGE_STATS = None
    global STATS_V2, HIST_V2
    try:                                # 917 : statistiques annoncées v2 (forme récente), seulement ce qui est retenu
        STATS_V2 = lire_stats_v2(racine) or None
        if STATS_V2:
            import etude_stats_match_v2 as T2
            HIST_V2 = T2.historique(racine)
    except Exception as e:  # noqa: BLE001 — l'annoncé d'avant plutôt que rien
        print(f'::warning::statistiques v2 non lues : {type(e).__name__}: {e}')
        STATS_V2, HIST_V2 = None, None
    doc = noms_affiches(construire(racine))
    from validation_vitrine import valider
    valider(doc, int(os.environ.get('SIMULATIONS', '20000')))
    compacter(doc)
    valider(doc, int(os.environ.get('SIMULATIONS', '20000')))
    os.makedirs(os.path.join(racine, 'algo'), exist_ok=True)
    destination = os.path.join(racine, SORTIE)
    temporaire = destination + '.tmp'
    with open(temporaire, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(temporaire, destination)
    b = (doc['bilan'] or {}).get('global') or {}
    print(f"Site public : {len(doc['matchs'])} matchs · match du jour {(doc['match_du_jour'] or {}).get('uid')} · "
          f"bilan {b.get('vainqueurs')}/{b.get('n')} ({b.get('pct')} %)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
