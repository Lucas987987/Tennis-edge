#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
infos_avant_match.py — trois repères DESCRIPTIFS par match du jour (06/11/2026, paquet 210, demande de Lucas après
Sofascore) : séries en cours, face-à-face, et RÉUSSITE PAR RAPPORT AUX CHANCES D'AVANT MATCH.

Archive Sackmann (2016 →) + feuilles TennisApi collectées depuis, rejouées dans l'ordre :
  — SÉRIE : victoires (ou défaites) de suite, et sets gagnés (ou perdus) de suite, matchs joués (forfaits exclus) ;
  — FACE-À-FACE : bilan de toutes les rencontres connues et les 5 dernières (date, tournoi, vainqueur, score) ;
  — RÉUSSITE : sur ses 40 derniers matchs des 12 derniers mois (abandons et forfaits exclus), victoires RÉELLES contre
    victoires ATTENDUES, l'attendu étant la probabilité Elo d'avant chaque match (le cœur du % de l'algo, point-in-time).
  — APRÈS LE 1er SET (11/11/2026, paquet 221) : sur ses matchs des 24 derniers mois (abandons exclus), part des
    matchs gagnés quand il a GAGNÉ le 1er set, et quand il l'a PERDU (remontées), à côté de la moyenne de son
    circuit sur la même période. Descriptif (l'étude du set décisif du 05/11 : aucun apport au-delà de l'Elo).
  — DANS CES CONDITIONS (11/11/2026, paquet 223) : victoires réelles et attendues par pays, continent, altitude, mois,
    salle, chaleur, vent, humidité (conditions_joueurs.py). Descriptif, rien n'entre dans le %.
    653 (03/12/2026, Lucas : « les stats par surface ») : la SURFACE s'ajoute aux conditions ; réussite et après le
    1er set aussi sur la surface du match ; et « par_surface » : bilan et stats réelles moyennes (aces, 1res balles,
    points et jeux de service gagnés, breaks) sur cette surface, cette saison et sur 12 mois. Descriptif.
    « +3,1 » = 3 victoires de plus que ses chances ne le laissaient prévoir. Descriptif : les études du 05/11/2026
    (set décisif, tie-breaks) ont montré que ce genre d'écart ne prédit pas le match suivant — rien n'entre dans le %.
745 (07/12/2026, Lucas) : les résultats ITF hommes et femmes (resultats_itf/) entrent dans ces repères (séries,
face-à-face, réussite, après le 1er set) comme dans l'Elo, et chaque joueur a son bloc « ses tournois ITF » (12 mois).
862 (10/12/2026, Lucas, après les plaintes sur TennisExplorer) : « ses résultats dans ce tournoi » — chaque édition
précédente du tournoi du match (même ville, même niveau : ATP / WTA ou Challenger / WTA 125, qualifs comprises), avec
son bilan, le tour atteint et le dernier match. Une édition : des matchs à moins de 10 jours d'écart, chacun un tour plus
loin que le précédent (sépare les semaines 1, 2 et 3 d'une même ville). Descriptif.
Sortie : simulateur/infos_avant_match.json {uid: {'home': {...}, 'away': {...}, 'face_a_face': {...}}}, fusionnée
dans algo/donnees.json par vitrine.py.
Usage : python simulateur/infos_avant_match.py /tmp/sackmann [racine]
"""
import collections
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

SORTIE = os.path.join(ICI, 'infos_avant_match.json')
REUSSITE_N, REUSSITE_J = 40, 365
SET1_J, SET1_MIN = 730, 8
H2H_N = 5


# ------------------------------------------------------------------ 745 : les résultats ITF (descriptif)
ITF_J, ITF_DERNIERS = 365, 5


def nom_tournoi_itf(n):
    """« ITF M15 Yanagawa City Men » → « M15 Yanagawa City »."""
    n = str(n or '').strip()
    if n.upper().startswith('ITF '):
        n = n[4:]
    for fin in (' Men', ' Women'):
        if n.endswith(fin):
            n = n[:-len(fin)]
    return n


def matchs_itf(racine, F, fin_archive=None, seulement_affichage=None):
    """745 (Lucas : « 1-2-3 ») — résultats ITF hommes et femmes (resultats_itf/, resultats_itf_femmes/), au format donnees
    (etude_itf_elo.match_itf, la même conversion que l'Elo de production) + tournoi et tour pour l'affichage.
    Écartés : forfaits ; un match déjà dans nos feuilles F (même identifiant) ; l'ITF femmes jusqu'à la fin de l'archive
    (déjà dedans). L'ITF femmes seulement si l'étude l'a adopté, comme l'Elo. Descriptif : rien n'entre dans le %."""
    sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
    try:
        import resultats_itf as RI
        import etude_itf_elo as EI
    except ImportError as e:
        print('ATTENTION résultats ITF non lus :', type(e).__name__, getattr(e, 'name', ''), file=sys.stderr)
        return []
    ids = {m.get('id') for m in F if m.get('id') is not None}
    brut = RI.lire_tout(racine)
    if EI.itf_femmes_adoptees(racine):
        brut += RI.lire_tout(racine, RI.DOSSIER_FEMMES)
    out = []
    for r in brut:
        m = EI.match_itf(r)
        if not m or m.get('id') in ids:
            continue
        if m['circuit'] == 'ITF' and fin_archive and m['date'] <= fin_archive:
            if seulement_affichage is not None:            # déjà rejoué par l'archive : seulement pour le bloc ITF
                m['tournoi'] = nom_tournoi_itf(r.get('tournoi'))
                m['tour_itf'] = r.get('tour')
                seulement_affichage.append(m)
            continue
        m['tournoi'] = nom_tournoi_itf(r.get('tournoi'))
        m['tour_itf'] = r.get('tour')
        out.append(m)
    return out


NIVEAUX_SORTIE = os.path.join(ICI, 'niveaux_joueurs.json')


NIVEAUX_ORDRE = [('tour', 'p'), ('tour', 'q'), ('ch', 'p'), ('ch', 'q'), ('itf', 'p'), ('itf', 'q')]


def niveaux_compacts(nv):
    """{'tour': {'p': [V, D], ...}, ...} → [V, D] × 6 dans l'ordre NIVEAUX_ORDRE (fichier plus léger)."""
    return [x for n, t in NIVEAUX_ORDRE for x in ((nv.get(n) or {}).get(t) or [0, 0])]


def ecrire_niveaux_joueurs(racine, der, H, aujourdhui):
    """746 : bilan par niveau (12 mois) de chaque joueur qui a joué en ATP, WTA, Challenger ou WTA 125 sur 12 mois,
    pour les pages joueurs (pages_seo.py) : {'ordre', 'joueurs': {clé du classement: [V, D] × 6}}. Mis dans git une
    fois par jour (workflow Pronostic)."""
    out = {}
    for j, L in der.items():
        nv = niveaux(L, aujourdhui)
        if nv and (nv.get('tour') or nv.get('ch')):
            out[j] = niveaux_compacts(nv)
    with open(NIVEAUX_SORTIE, 'w', encoding='utf-8') as f:
        json.dump({'genere_le': aujourdhui.isoformat(), 'ordre': ['_'.join(x) for x in NIVEAUX_ORDRE], 'joueurs': out},
                  f, ensure_ascii=False, separators=(',', ':'))
    print(f"Bilans par niveau : {len(out)} joueurs", flush=True)


# ------------------------------------------------------------------ 862 : ses résultats dans ce tournoi (descriptif)
ICI_EDITIONS, ICI_ECART_J = 6, 9
_ICI_PREFIXES = ('atp challenger ', 'wta 125 ', 'challenger ', 'atp ', 'wta ', 'itf ')
_ICI_SUFFIXES = (' qualifying', ' qualification', ' singles', ' men', ' women', ' masters', ' ch')
_ICI_ALIAS = {'french open': 'roland garros', 'toronto': 'canada', 'montreal': 'canada', 'queen s club': 'london',
}


def _nettoyer_tournoi(nom):
    """Nom lisible : sans circuit, sans pays, sans numéro de semaine (« ATP Challenger Nonthaburi 3 » → « Nonthaburi »)."""
    import re
    n = str(nom or '').split(',')[0].strip()
    bas = n.lower()
    for p in _ICI_PREFIXES:
        if bas.startswith(p):
            n, bas = n[len(p):], bas[len(p):]
            break
    fini = False
    while not fini:
        fini = True
        for f in _ICI_SUFFIXES:
            if bas.endswith(f):
                n, bas, fini = n[:-len(f)], bas[:-len(f)], False
        m = re.search(r'\s+\d+$', n)
        if m:
            n, bas, fini = n[:m.start()], bas[:m.start()], False
    return n.strip()


def cle_tournoi(nom):
    """Clé commune à l'archive, aux feuilles et au titre du pronostic : « Nonthaburi 3, Thailand », « Nonthaburi CH »,
    « ATP Challenger Nonthaburi 3 » → « nonthaburi » ; « Indian Wells Masters » et « Indian Wells, USA » → « indian wells »."""
    import re
    import unicodedata
    s = unicodedata.normalize('NFKD', _nettoyer_tournoi(nom)).encode('ascii', 'ignore').decode().lower()
    s = ' '.join(re.sub(r'[^a-z0-9]+', ' ', s).split())
    if 'final' in s and 'next gen' not in s:
        return 'finals'
    return _ICI_ALIAS.get(s, s)


def niveau_du_titre(titre):
    """Niveau du match du jour d'après son titre : 'ch' (Challenger, WTA 125), sinon 'tour'."""
    b = str(titre or '').lower()
    return 'ch' if b.startswith('atp challenger') or b.startswith('wta 125') or ' ch' == b[-3:] else 'tour'


def dans_ce_tournoi(L, titre, aujourdhui, n=ICI_EDITIONS):
    """862 : {nom, v, d, editions, ed: [n éditions, la plus récente d'abord]} ; None s'il n'y a jamais joué.
    L : ses matchs (rejouer, der) [(date, catégorie, qualif, tournoi, adversaire, gagné, score[, tour])].
    Chaque édition : {date (1er match), v, d, q (passé par les qualifs), tour (ordre du dernier tour joué), g, adv, score,
    titre (finale gagnée), en_cours (dernier match il y a moins de 10 jours)}."""
    cle, nv = cle_tournoi(titre), niveau_du_titre(titre)
    if not cle:
        return None
    R = sorted((e for e in L or [] if e[0] <= aujourdhui and niveau_de(e[1]) == nv and cle_tournoi(e[3]) == cle),
               key=lambda e: e[0])
    if not R:
        return None
    eds = []
    tr = lambda e: e[7] if len(e) > 7 else None   # noqa: E731
    for e in R:
        if eds:                 # même édition : moins de 10 jours après, et un tour plus loin (la poule des Finals se répète)
            p = eds[-1][-1]
            recule = tr(e) is not None and tr(p) is not None and (tr(e) < tr(p) or (tr(e) == tr(p) and cle != 'finals'))
            if (e[0] - p[0]).days <= ICI_ECART_J and not recule:
                eds[-1].append(e)
                continue
        eds.append([e])
    out = []
    for ed in reversed(eds[-n:]):
        der = ed[-1]
        tour = der[7] if len(der) > 7 else None
        out.append({'date': ed[0][0].isoformat(), 'v': sum(e[5] for e in ed), 'd': sum(1 - e[5] for e in ed),
                    'q': any(e[2] for e in ed), 'tour': tour, 'g': der[5], 'adv': der[4], 'score': der[6],
                    'titre': bool(der[5] and tour == 10 and cle != 'finals'),
                    'en_cours': (aujourdhui - der[0]).days <= ICI_ECART_J})
    return {'nom': _nettoyer_tournoi(titre), 'v': sum(e[5] for e in R), 'd': sum(1 - e[5] for e in R),
            'editions': len(eds), 'ed': out}


def ajouter_itf_affichage(itf, rows, k):
    """Matchs ITF femmes déjà comptés par l'archive (pas rejoués deux fois) : ajoutés au seul bloc « ses tournois ITF »."""
    for m in rows:
        sets = m.get('sets') or []
        if not sets:
            continue
        ab = not m.get('complet', True)
        sc = score_txt(sets) + (' ab.' if ab else '')
        sc_p = score_txt([(b, a) for a, b in sets]) + (' ab.' if ab else '')
        g, p = k(m['nom_g']), k(m['nom_p'])
        itf.setdefault(g, []).append((m['date'], m.get('tournoi'), m.get('tour_itf'), m['nom_p'], 1, sc, ab))
        itf.setdefault(p, []).append((m['date'], m.get('tournoi'), m.get('tour_itf'), m['nom_g'], 0, sc_p, ab))


# ------------------------------------------------------------------ 746 : catégorie du tournoi et bilan par niveau
GC_NOMS = ('australian open', 'roland garros', 'french open', 'wimbledon', 'us open')
DERNIERS_N, NIVEAUX_J = 10, 365


def etiquette_archive(m):
    """Catégorie d'un match de l'archive Sackmann (circuit du fichier + niveau du tournoi)."""
    c, n = m.get('circuit'), str(m.get('niveau') or '')
    if n == 'G':
        return 'GC'
    if n in ('D',):
        return 'Coupe'
    if n == 'O':
        return 'JO'
    if c in ('ATP', 'CH'):
        return {'M': 'ATP 1000', 'A': 'ATP', 'F': 'ATP Finals'}.get(n, 'CH' if c == 'CH' else 'ATP')
    if c in ('WTA', 'ITF'):
        if n.split('+')[0].isdigit():
            return 'W' + n.split('+')[0]
        return {'PM': 'WTA 1000', 'P': 'WTA 500', 'I': 'WTA 250', 'F': 'WTA Finals', 'C': 'WTA 125', 'W': 'WTA'}.get(n, 'WTA' if c == 'WTA' else 'ITF')
    return c or ''


def etiquette_itf(nom):
    """« ITF M25 Vic Men » / « M25 Vic » → « M25 » (« M15+H » → « M15 »)."""
    t = nom_tournoi_itf(nom).split(' ')[0] if nom else ''
    t = t.split('+')[0]
    return t if t[:1] in ('M', 'W') and t[1:].isdigit() else 'ITF'


def etiquette_tennisapi(cat, pts, nom):
    c, n = str(cat or '').lower(), str(nom or '').lower()
    if 'davis' in c or 'billie' in c or 'united cup' in n or 'laver' in n:
        return 'Coupe'
    if pts == 2000 or any(g in n for g in GC_NOMS):
        return 'GC'
    if c.startswith('challenger'):
        return f'CH {pts}' if pts in (50, 75, 100, 125, 175) else 'CH'
    if c == 'wta 125':
        return 'WTA 125'
    if c.startswith('itf'):
        return etiquette_itf(nom)
    if c in ('atp', 'wta'):
        return f'{c.upper()} {pts}' if pts in (250, 500, 1000) else c.upper()
    return str(cat or '')


def niveau_de(cat):
    """Grand niveau pour le bilan : 'tour' (ATP / WTA, Grand Chelem compris), 'ch' (Challenger, WTA 125), 'itf' ; None : équipes."""
    if not cat or cat == 'Coupe':
        return None
    if cat.startswith('CH') or cat == 'WTA 125':
        return 'ch'
    if cat == 'ITF' or (cat[:1] in ('M', 'W') and cat[1:].isdigit()):
        return 'itf'
    return 'tour'


def index_feuilles(racine):
    """{identifiant TennisApi: (catégorie, nom du tournoi)} d'après les fiches brutes et feuilles/tournois_infos.json."""
    import feuilles as FE
    try:
        with open(os.path.join(racine, 'feuilles', 'tournois_infos.json'), encoding='utf-8') as f:
            infos = json.load(f)
    except (OSError, ValueError):
        infos = {}
    out = {}
    for r in FE.lire(racine):
        pts = r.get('points_tournoi') or (infos.get(str(r.get('tournoi_id'))) or {}).get('points')
        nom = r.get('tournoi_unique') or r.get('tournoi') or ''
        out[r.get('id')] = (etiquette_tennisapi(r.get('categorie'), pts, nom), str(r.get('tournoi') or nom).split(',')[0].strip())
    return out


def etiqueter(tout, idx):
    """Pose m['_cat'] (catégorie) et m['_tn'] (nom court du tournoi) sur chaque match. Descriptif."""
    for m in tout:
        if m.get('source') == 'itf':
            m['_cat'] = etiquette_itf(m.get('tournoi'))
            m['_tn'] = ' '.join(nom_tournoi_itf(m.get('tournoi')).split(' ')[1:]) or m.get('tournoi')
        elif m.get('source') == 'tennisapi':
            cat, tn = idx.get(m.get('id')) or ({'CH': 'CH', 'ITFH': 'ITF', 'ITF': 'ITF'}.get(m.get('circuit'), m.get('circuit')), m.get('tournoi'))
            m['_cat'], m['_tn'] = cat, tn
        else:
            m['_cat'], m['_tn'] = etiquette_archive(m), m.get('tournoi')


def est_qualif(m):
    if m.get('source') == 'itf':
        return str(m.get('tour_itf') or '').lower().startswith('qualif')
    t = m.get('tour')                                     # ordre des tours (donnees.ORDRE_TOURS) : Q1–Q4 = 0 à 3
    return t is not None and t <= 3


def derniers(L, n=DERNIERS_N):
    """Les n derniers matchs (toutes catégories), du plus récent au plus ancien."""
    return [{'date': e[0].isoformat(), 'cat': e[1], 'q': e[2], 'tournoi': e[3], 'adv': e[4], 'g': e[5], 'score': e[6]}
            for e in sorted(L or [], key=lambda e: e[0], reverse=True)[:n]]


def niveaux(L, aujourdhui):
    """{'tour'|'ch'|'itf': {'p': [V, D] tableau principal, 'q': [V, D] qualifications}} sur 365 jours ; None si vide."""
    out = {}
    for e in L or []:
        nv = niveau_de(e[1])
        if nv is None or not 0 <= (aujourdhui - e[0]).days <= NIVEAUX_J:
            continue
        c = out.setdefault(nv, {'p': [0, 0], 'q': [0, 0]})['q' if e[2] else 'p']
        c[0 if e[5] else 1] += 1
    return out or None


def bloc_itf(L, aujourdhui):
    """{m, v, titres, finales, derniers: [5 plus récents]} sur les 365 derniers jours ; None sans match ITF."""
    R = [e for e in (L or []) if 0 <= (aujourdhui - e[0]).days <= ITF_J]
    if not R:
        return None
    J = [e for e in R if not e[6]]
    fin = [e for e in R if e[2] == 'Final']
    return {'m': len(R), 'v': sum(e[4] for e in R), 'titres': sum(e[4] for e in fin), 'finales': len(fin),
            'derniers': [{'date': e[0].isoformat(), 'tournoi': e[1], 'tour': e[2], 'adv': e[3], 'g': e[4], 'score': e[5]}
                         for e in sorted(R, key=lambda e: e[0], reverse=True)[:ITF_DERNIERS]],
            'sans_abandon': len(J)}


def score_txt(sets):
    return ' '.join(f'{a}-{b}' for a, b in sets or [])


def rejouer(tout, alias=None, lieux=None, itf=None, der=None):
    """Historique par joueur [(date, gagné, attendu|None, sets gagnés, sets perdus, adversaire, abandon)] et
    face-à-face {(a, b) trié: [(date, tournoi, vainqueur, score)]}.
    745 : itf (dict) reçoit, par joueur, ses matchs ITF [(date, tournoi, tour, adversaire, gagné, score vu par lui, abandon)].
    746 : der (dict) reçoit, par joueur, tous ses matchs [(date, catégorie, qualif, tournoi, adversaire, gagné, score vu par lui)]
    (catégories posées par etiqueter ; sans elles, rien)."""
    import elo as E
    alias = alias or {}
    k = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None   # noqa: E731
    el, jour, attente = E.Elo(), None, []
    H = collections.defaultdict(list)
    F = collections.defaultdict(list)
    for m in tout:
        d = m['date']
        if d != jour:
            for g, p, s, gc in attente:
                el.maj(g, p, s, gc, None)
            attente, jour = [], d
        g, p = k(m.get('nom_g')), k(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        s = m.get('surface')
        if m['circuit'] in ('CH', 'ITF', 'ITFH'):                    # 745 : ITF hommes aussi
            el.presenter(g, 1200.0)
            el.presenter(p, 1200.0)
        sets = m.get('sets') or []
        if sets:                                              # forfait (aucun jeu joué) : ni série ni réussite
            ab = bool(m.get('abandon')) or not m.get('complet', True)
            pe = None if ab else min(max(el.proba(g, p, s), 0.01), 0.99)
            sg = sum(1 for a, b in sets if a > b)
            sp = len(sets) - sg
            seq = tuple(1 if a > b else 0 for a, b in sets)       # sets du vainqueur, dans l'ordre
            ctx = lieux.cases_du_match(m) if lieux is not None and m.get('source') != 'itf' else None   # 11/11/2026 (paquet 223)
            if s and m.get('source') != 'itf':      # 745 : un résultat ITF n'a pas de lieu connu : hors « conditions »                                                 # 653 : la surface devient une condition comme les autres
                ctx = dict(ctx or {}, surface=s)
            det = m.get('detail') or {}                           # 653 : stats réelles (svpt, in1, w1, w2, ace, df, bpf, bps, sg)
            dw, dl = det.get('w'), det.get('l')
            H[g].append((d, 1, pe, sg, sp, p, ab, seq, m['circuit'], ctx, s, (dw, dl) if dw and dl else None))
            H[p].append((d, 0, None if pe is None else 1 - pe, sp, sg, g, ab, tuple(1 - x for x in seq), m['circuit'], ctx,
                         s, (dl, dw) if dw and dl else None))
            F[tuple(sorted((g, p)))].append((d, m.get('tournoi'), g, score_txt(sets) + (' ab.' if ab else '')))
            if der is not None and m.get('_cat') is not None:
                sc = score_txt(sets) + (' ab.' if ab else '')
                sc_p = score_txt([(b, a) for a, b in sets]) + (' ab.' if ab else '')
                q = est_qualif(m)
                tr = None if m.get('source') == 'itf' else m.get('tour')         # 862 : tour joué (ordre des tours)
                der.setdefault(g, []).append((d, m['_cat'], q, m.get('_tn'), m['nom_p'], 1, sc, tr))
                der.setdefault(p, []).append((d, m['_cat'], q, m.get('_tn'), m['nom_g'], 0, sc_p, tr))
            if itf is not None and m.get('source') == 'itf':
                sc = score_txt(sets) + (' ab.' if ab else '')
                sc_p = score_txt([(b, a) for a, b in sets]) + (' ab.' if ab else '')
                itf.setdefault(g, []).append((d, m.get('tournoi'), m.get('tour_itf'), m['nom_p'], 1, sc, ab))
                itf.setdefault(p, []).append((d, m.get('tournoi'), m.get('tour_itf'), m['nom_g'], 0, sc_p, ab))
        attente.append((g, p, s, m.get('niveau') == 'G'))
    return H, F, k


def sets_de_suite(L):
    """('gagnes' | 'perdus', n) : sets gagnés (ou perdus) de suite, du plus récent au plus ancien, dans l'ordre réel."""
    if not L:
        return None
    sens = L[-1][1]
    n = 0
    for e in reversed(L):
        for x in reversed(e[7]):
            if x != sens:
                return ('gagnes' if sens else 'perdus'), n
            n += 1
    return ('gagnes' if sens else 'perdus'), n


def surface_de(e):
    return e[10] if len(e) > 10 else None


def sur(L, surface):
    """653 : l'historique restreint à une surface (entrées sans surface écartées)."""
    return [e for e in L if surface_de(e) == surface]


def reussite(L, aujourdhui, mini=10):
    R = [e for e in L if e[2] is not None and (aujourdhui - e[0]).days <= REUSSITE_J][-REUSSITE_N:]
    if len(R) < max(1, mini):
        return None
    v = sum(e[1] for e in R)
    att = sum(e[2] for e in R)
    return {'matchs': len(R), 'victoires': v, 'attendu': round(att, 1), 'ecart': round(v - att, 1)}


def apres_set1(L, aujourdhui):
    """{'gagne': [matchs gagnés, matchs], 'perdu': [...]} après avoir gagné / perdu le 1er set, 24 derniers mois."""
    out = {'gagne': [0, 0], 'perdu': [0, 0]}
    for e in L:
        if e[6] or not e[7] or (aujourdhui - e[0]).days > SET1_J:
            continue
        c = out['gagne' if e[7][0] == 1 else 'perdu']
        c[0] += e[1]
        c[1] += 1
    return out


def moyennes_set1(H, aujourdhui):
    """Moyenne par circuit (ATP, WTA, CH) : un match compté une fois, du côté du joueur qui a gagné le 1er set."""
    acc = collections.defaultdict(lambda: [0, 0])
    for L in H.values():
        for e in L:
            if e[6] or not e[7] or e[7][0] != 1 or (aujourdhui - e[0]).days > SET1_J or len(e) < 9:
                continue
            acc[e[8]][0] += e[1]
            acc[e[8]][1] += 1
    return {c: round(v / n, 4) for c, (v, n) in acc.items() if c in ('ATP', 'WTA', 'CH') and n >= 100}


def bilan_stats(L):
    """653 (Lucas : « les stats par surface ») — bilan et statistiques RÉELLES moyennes d'une liste de matchs
    (abandons exclus) : m matchs, v victoires ; sur les matchs avec feuille (n_stats) : aces par match, % de 1res balles,
    % de points gagnés au service, % de jeux de service gagnés, breaks réussis par match. Descriptif."""
    M = [e for e in L if not e[6]]
    out = {'m': len(M), 'v': sum(e[1] for e in M)}
    S = [e[11] for e in M if len(e) > 11 and e[11]]
    out['n_stats'] = len(S)
    if not S:
        return out
    svpt = sum(a[0] for a, _ in S)
    in1 = sum(a[1] for a, _ in S)
    gagnes = sum(a[2] + a[3] for a, _ in S)
    J = [(a[8], a[6] - a[7]) for a, _ in S if a[8] and a[8] > 0 and 0 <= a[6] - a[7] <= a[8]]
    out['ac'] = round(sum(a[4] for a, _ in S) / len(S), 1)
    out['br'] = round(sum(max(0, b[6] - b[7]) for _, b in S) / len(S), 1)
    if svpt:
        out['p1'] = round(100 * in1 / svpt, 1)
        out['ps'] = round(100 * gagnes / svpt, 1)
    if J:
        out['js'] = round(100 * (1 - sum(x[1] for x in J) / sum(x[0] for x in J)), 1)
    return out


def par_surface(L, surface, aujourdhui):
    """653 : {surface, saison (année en cours), 12m (365 derniers jours)} sur la surface du match."""
    if not surface:
        return None
    Ls = sur(L, surface)
    return {'surface': surface, 'an': aujourdhui.year,
            'saison': bilan_stats([e for e in Ls if e[0].year == aujourdhui.year and e[0] <= aujourdhui]),
            '12m': bilan_stats([e for e in Ls if 0 <= (aujourdhui - e[0]).days <= 365])}


def fiche_joueur(H, j, aujourdhui, surface=None):
    L = H.get(j) or []
    if not L:
        return None
    der = L[-1][1]
    n = 0
    for e in reversed(L):
        if e[1] != der:
            break
        n += 1
    sens, ns = sets_de_suite(L)
    out = {'serie': {'type': 'victoires' if der else 'defaites', 'n': n, 'sets': sens, 'sets_n': ns},
           'reussite': reussite(L, aujourdhui), 'apres_set1': apres_set1(L, aujourdhui), 'conditions': conditions(L)}
    if surface:      # 653 : les mêmes repères sur la surface du match (choix « toutes surfaces / sur … »), et son bilan
        Ls = sur(L, surface)
        out['reussite_surface'] = reussite(Ls, aujourdhui, mini=1)
        out['apres_set1_surface'] = apres_set1(Ls, aujourdhui)
        out['par_surface'] = par_surface(L, surface, aujourdhui)
    return out


def conditions(L):
    """Bilans « dans ces conditions » (conditions_joueurs.bilans), pays rares (< 3 matchs) retirés pour la taille."""
    import conditions_joueurs as CJ
    b = CJ.bilans(L)
    if 'pays' in b:
        b['pays'] = {k: v for k, v in b['pays'].items() if v[0] >= 3}
    return b or None


def face_a_face(F, a, b):
    R = F.get(tuple(sorted((a, b)))) or []
    if not R:
        return None
    va = sum(1 for e in R if e[2] == a)
    return {'rencontres': len(R), 'home': va, 'away': len(R) - va,
            'derniers': [{'date': e[0].isoformat(), 'tournoi': e[1], 'vainqueur': 'home' if e[2] == a else 'away',
                          'score': e[3]} for e in reversed(R[-H2H_N:])]}


def construire(matchs, H, F, k, aujourdhui, itf=None, der=None):
    out = {}
    moy = moyennes_set1(H, aujourdhui)
    for m in matchs:
        a, b = k(m.get('home')), k(m.get('away'))
        if not a or not b or not m.get('uid'):
            continue
        su = m.get('surface')
        out[m['uid']] = {'home': fiche_joueur(H, a, aujourdhui, su), 'away': fiche_joueur(H, b, aujourdhui, su),
                         'face_a_face': face_a_face(F, a, b)}
        if der:                 # 746 : ses 10 derniers matchs (catégorie du tournoi) et son bilan par niveau (12 mois)
            for cote, j in (('home', a), ('away', b)):
                if out[m['uid']].get(cote) is not None:
                    out[m['uid']][cote]['derniers'] = derniers(der.get(j))
                    out[m['uid']][cote]['niveaux'] = niveaux(der.get(j), aujourdhui)
                    ici = dans_ce_tournoi(der.get(j), m.get('tournoi'), aujourdhui)   # 862 : ses éditions ici
                    if ici:
                        out[m['uid']][cote]['ici'] = ici
        if itf:                 # 745 : ses tournois ITF des 12 derniers mois (descriptif)
            bi = {'home': bloc_itf(itf.get(a), aujourdhui), 'away': bloc_itf(itf.get(b), aujourdhui)}
            if bi['home'] or bi['away']:
                out[m['uid']]['itf'] = bi
        c = m.get('circuit')
        if c in moy:            # 11/11/2026 (paquet 221) : P(gagner | 1er set gagné) moyenne du circuit ; perdu = 1 − ce chiffre
            out[m['uid']]['set1_circuit'] = {'circuit': c, 'gagne': moy[c], 'perdu': round(1 - moy[c], 4)}
    return out


def main(argv):
    archive = argv[1]
    racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
    import donnees
    import elo as E
    import feuilles as FE
    M = donnees.charger(archive, 2016)
    fin_sack = max(x['date'] for x in M) if M else None
    Fe = FE.apres_archive(M, FE.charger(racine), racine)     # 587 : sans les matchs déjà dans l'archive
    deja = []
    I = matchs_itf(racine, Fe, fin_sack, deja)    # 745 : résultats ITF, comme l'Elo de production
    print(f"Résultats ITF : {len(I)} matchs", flush=True)
    tout = sorted(M + Fe + I, key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    try:
        with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
            alias = dict(E.migrer_etat(json.load(f)).get('alias') or {})
    except (OSError, ValueError):
        alias = {}
    import conditions_joueurs as CJ
    try:                                          # 746 : catégorie de chaque tournoi
        etiqueter(tout, index_feuilles(racine))
    except Exception as x:  # noqa: BLE001 — descriptif, jamais bloquant
        print('ATTENTION catégories non posées :', type(x).__name__, x, file=sys.stderr)
    itf, der = {}, {}
    H, F, k = rejouer(tout, alias, CJ.Lieux(racine), itf, der)
    ajouter_itf_affichage(itf, deja, k)
    ecrire_niveaux_joueurs(racine, der, H, dt.datetime.now(dt.timezone.utc).date())
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics.json'), encoding='utf-8') as f:
            matchs = json.load(f).get('matchs') or []
    except (OSError, ValueError):
        matchs = []
    doc = construire(matchs, H, F, k, dt.datetime.now(dt.timezone.utc).date(), itf, der)
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump({'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'matchs': doc},
                  f, ensure_ascii=False, separators=(',', ':'))
    print(f"{len(doc)} matchs · {len(H)} joueurs rejoués")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
