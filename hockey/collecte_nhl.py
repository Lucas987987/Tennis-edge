#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hockey/collecte_nhl.py — paquet 1264 (01/01/2027, Lucas : « je pense à intégrer la NHL », « c'est parti »). ÉTAPE 1 du
hockey : les DONNÉES, rien d'autre. Aucun modèle, aucun %, rien de publié, aucune cote.

Source : le service public de la NHL, api-web.nhle.com (celui du site NHL.com), sans clé. Il n'est ni documenté ni
garanti par la ligue : la SONDE (--sonde) vérifie d'abord depuis GitHub qu'il répond, et chaque lecture est défensive
(un champ absent ou renommé ne fait jamais tomber la collecte : le match est gardé sans ce champ).
  - calendrier d'une semaine : /v1/schedule/AAAA-MM-JJ  (gameWeek[].games[], nextStartDate) ;
  - feuille d'un match       : /v1/gamecenter/ID/boxscore (tirs, gardiens : titulaire, tirs contre, arrêts, temps de jeu).

Stockage (léger, reprenable) : hockey/brut/NHL<année de début>.json.gz = {saison, maj, matchs: {id: {date (jour de la
semaine NHL), debut (UTC), type (2 saison régulière, 3 phase finale), dom, ext (codes à 3 lettres), bd, be (buts), fin
("REG" / "OT" / "SO"), neutre, tirs: [dom, ext], gardiens: {dom: [[id, nom, titulaire, tirs contre, arrêts, secondes]],
ext: [...]}, joueurs: {dom: [[id, nom, poste, buts, passes, tirs, secondes]], ext: [...]} (paquet 1266 : buteurs et
passeurs, joueurs de champ ; une feuille déjà lue sans eux est relue une fois), essais_feuille}}} ; hockey/brut/etat.json = les saisons dont le calendrier est complet ;
hockey/brut/fil/NHL<année>.json.gz = {id: fil du match} (paquet 1266 : chaque tentative de tir avec sa position, son
type, la situation — 5 contre 5, supériorité… —, le tireur, le gardien et les passeurs ; chaque pénalité : de quoi
construire des buts attendus par tir) ; hockey/brut/a_venir.json = les matchs des 3 prochains jours (réécrit à chaque passage). Pas de présaison, pas de
match des étoiles (gameType 4+ et équipes hors des franchises ignorés).
Une victoire aux tirs au but compte UN but de plus au vainqueur dans le score officiel : « bd », « be » sont ceux du
service (score officiel) et « fin » dit comment le match s'est terminé ; le temps réglementaire se lit avec « fin ».

Ordre à chaque passage : les calendriers des 4 derniers jours et des 3 prochains (résultats de la nuit, matchs à
venir), puis l'historique des calendriers depuis la saison 2015-16, puis les feuilles de match manquantes du plus récent
au plus ancien, puis les fils de match manquants (une requête par match, /v1/gamecenter/ID/play-by-play), jusqu'à
--minutes. Politesse : une requête toutes les PAUSE secondes, 3 essais. Le journal (public)
ne montre que des comptes : aucun nom, aucune équipe.

Usage : python hockey/collecte_nhl.py [--sonde] [--minutes 30] [--depuis 2015] [--racine .] [--jour AAAA-MM-JJ]
"""
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
BRUT = os.path.join(ICI, 'brut')
BASE = 'https://api-web.nhle.com/v1'
UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo collecte hockey ; lecture seule)', 'Accept': 'application/json'}
PAUSE, ESSAIS = 0.35, 3
TYPES = (2, 3)
FINS = ('REG', 'OT', 'SO')
DEPUIS = 2015
MIN_SAISON = 800                                   # une saison NHL : 1 230 à 1 312 matchs (868 en 2019-20, 952 en 2020-21)
# 1266 (Lucas : « prends toutes les données possibles ») : tout ce que la feuille donne, à la suite des 7 premières colonnes
CHAMPS_JOUEUR = ('plusMinus', 'pim', 'hits', 'blockedShots', 'powerPlayGoals', 'faceoffWinningPctg', 'shifts', 'giveaways',
                 'takeaways', 'points')
CHAMPS_GARDIEN = ('goalsAgainst', 'evenStrengthShotsAgainst', 'powerPlayShotsAgainst', 'shorthandedShotsAgainst',
                  'evenStrengthGoalsAgainst', 'powerPlayGoalsAgainst', 'shorthandedGoalsAgainst', 'pim', 'decision')
EVENEMENTS = {'goal': 'G', 'shot-on-goal': 'S', 'missed-shot': 'M', 'blocked-shot': 'B'}
FRANCHISES = frozenset(('ANA', 'ARI', 'BOS', 'BUF', 'CAR', 'CBJ', 'CGY', 'CHI', 'COL', 'DAL', 'DET', 'EDM', 'FLA', 'LAK',
                        'MIN', 'MTL', 'NJD', 'NSH', 'NYI', 'NYR', 'OTT', 'PHI', 'PIT', 'SEA', 'SJS', 'STL', 'TBL', 'TOR',
                        'UTA', 'VAN', 'VGK', 'WPG', 'WSH'))


# ------------------------------------------------------------------ réseau
class Client:
    def __init__(self, pause=PAUSE, essais=ESSAIS, ouvrir=None):
        self.pause, self.essais, self.n, self.erreurs = pause, essais, 0, 0
        self.ouvrir = ouvrir or (lambda url: urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40))
        self._dernier = 0.0

    def json(self, chemin):
        url = BASE + chemin
        for k in range(self.essais):
            attente = self.pause - (time.monotonic() - self._dernier)
            if attente > 0:
                time.sleep(attente)
            self._dernier = time.monotonic()
            self.n += 1
            try:
                with self.ouvrir(url) as r:
                    return json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
            except (urllib.error.URLError, TimeoutError, ValueError, OSError):
                pass
            time.sleep(2 * (k + 1))
        self.erreurs += 1
        return None


# ------------------------------------------------------------------ lecture (défensive)
def dico(x):
    return x if isinstance(x, dict) else {}


def liste(x):
    return x if isinstance(x, list) else []


def entier(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def nom(x):
    if isinstance(x, dict):
        return str(x.get('default') or next(iter(x.values()), '') or '')
    return str(x or '')


def nombre(x):
    if isinstance(x, bool):
        return int(x)
    if isinstance(x, (int, float)):
        return x
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def secondes(toi):
    try:
        m, s = str(toi).split(':')
        return int(m) * 60 + int(s)
    except (ValueError, AttributeError):
        return None


def saison_de(annee_debut):
    return f'{annee_debut}{annee_debut + 1}'


def annee_debut(saison):
    try:
        return int(str(saison)[:4])
    except (TypeError, ValueError):
        return None


def lire_semaine(j):
    """(matchs terminés [{...}], matchs à venir [{...}], nextStartDate) d'une page de calendrier."""
    finis, venir = [], []
    for jour in liste(dico(j).get('gameWeek')):
        d = str(dico(jour).get('date') or '')[:10]
        for g in liste(dico(jour).get('games')):
            g = dico(g)
            typ, gid = entier(g.get('gameType')), entier(g.get('id'))
            h, a = dico(g.get('homeTeam')), dico(g.get('awayTeam'))
            dom, ext = str(h.get('abbrev') or ''), str(a.get('abbrev') or '')
            if typ not in TYPES or gid is None or dom not in FRANCHISES or ext not in FRANCHISES:
                continue
            base = {'id': gid, 'saison': str(g.get('season') or ''), 'date': d, 'debut': str(g.get('startTimeUTC') or ''),
                    'type': typ, 'dom': dom, 'ext': ext, 'neutre': bool(g.get('neutralSite'))}
            etat = str(g.get('gameState') or '')
            bd, be = entier(h.get('score')), entier(a.get('score'))
            fin = str(dico(g.get('gameOutcome')).get('lastPeriodType') or '')
            if etat in ('OFF', 'FINAL') and bd is not None and be is not None and bd != be:
                finis.append({**base, 'bd': bd, 'be': be, 'fin': fin if fin in FINS else None})
            elif etat in ('FUT', 'PRE'):
                venir.append(base)
    return finis, venir, str(dico(j).get('nextStartDate') or '')[:10] or None


def lire_feuille(j):
    """{'tirs': [dom, ext], 'gardiens': {...}, 'fin': ...} d'une feuille de match ; {} si illisible."""
    j = dico(j)
    if not j:
        return {}
    out = {}
    h, a = dico(j.get('homeTeam')), dico(j.get('awayTeam'))
    sd, se = entier(h.get('sog')), entier(a.get('sog'))
    if sd is not None and se is not None:
        out['tirs'] = [sd, se]
    G = {}
    pb = dico(j.get('playerByGameStats'))
    for camp, cle in (('dom', 'homeTeam'), ('ext', 'awayTeam')):
        L = []
        for g in liste(dico(pb.get(cle)).get('goalies')):
            g = dico(g)
            tc, ar = entier(g.get('shotsAgainst')), entier(g.get('saves'))
            if (tc is None or ar is None) and isinstance(g.get('saveShotsAgainst'), str) and '/' in g['saveShotsAgainst']:
                ar, tc = (entier(x) for x in g['saveShotsAgainst'].split('/', 1))
            L.append([entier(g.get('playerId')), nom(g.get('name')), bool(g.get('starter')), tc, ar, secondes(g.get('toi'))]
                     + [g.get(c) if isinstance(g.get(c), (str, int, float)) else None for c in CHAMPS_GARDIEN])
        if L:
            G[camp] = L
    if G:
        out['gardiens'] = G
    J = {}                                                  # 1266 : les joueurs de champ (buts, passes, tirs, temps de jeu)
    for camp, cle in (('dom', 'homeTeam'), ('ext', 'awayTeam')):
        L = []
        for grp in ('forwards', 'defense'):
            for x in liste(dico(pb.get(cle)).get(grp)):
                x = dico(x)
                tirs = x.get('sog') if x.get('sog') is not None else x.get('shots')
                L.append([entier(x.get('playerId')), nom(x.get('name')), str(x.get('position') or ('D' if grp == 'defense' else 'F')),
                          entier(x.get('goals')), entier(x.get('assists')), entier(tirs), secondes(x.get('toi'))]
                         + [nombre(x.get(c)) for c in CHAMPS_JOUEUR])
        if L:
            J[camp] = L
    if J:
        out['joueurs'] = J
    pt = str(dico(j.get('periodDescriptor')).get('periodType') or dico(j.get('gameOutcome')).get('lastPeriodType') or '')
    if pt in FINS:
        out['fin'] = pt
    return out


def lire_fil(j):
    """1266 : le fil du match (play-by-play), gardé compact : chaque TENTATIVE de tir et chaque pénalité.
    tirs : [période, seconde de la période, camp ('dom'/'ext'), code (G but, S cadré, M raté, B contré), x, y, type de tir,
    situation (code NHL : gardien ext, patineurs ext, patineurs dom, gardien dom), tireur, gardien, passeur 1, passeur 2] ;
    penalites : [période, seconde, camp, minutes, type]. {} si illisible."""
    j = dico(j)
    ids = {entier(dico(j.get('homeTeam')).get('id')): 'dom', entier(dico(j.get('awayTeam')).get('id')): 'ext'}
    ids.pop(None, None)
    if not ids or not isinstance(j.get('plays'), list):
        return {}
    T, P = [], []
    for e in j['plays']:
        e = dico(e)
        d = dico(e.get('details'))
        per = entier(dico(e.get('periodDescriptor')).get('number'))
        sec = secondes(e.get('timeInPeriod'))
        camp = ids.get(entier(d.get('eventOwnerTeamId')))
        cle = str(e.get('typeDescKey') or '')
        if cle in EVENEMENTS and camp:
            T.append([per, sec, camp, EVENEMENTS[cle], nombre(d.get('xCoord')), nombre(d.get('yCoord')), d.get('shotType'),
                      str(e.get('situationCode') or '') or None, entier(d.get('shootingPlayerId') or d.get('scoringPlayerId')),
                      entier(d.get('goalieInNetId')), entier(d.get('assist1PlayerId')), entier(d.get('assist2PlayerId'))])
        elif cle == 'penalty' and camp:
            P.append([per, sec, camp, entier(d.get('duration')), d.get('descKey')])
    return {'tirs': T, 'penalites': P} if (T or P) else {}


# ------------------------------------------------------------------ stockage
def chemin_saison(racine, annee):
    return os.path.join(racine, 'hockey', 'brut', f'NHL{annee}.json.gz')


def lire_saison(racine, annee):
    try:
        with gzip.open(chemin_saison(racine, annee), 'rt', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d.get('matchs'), dict) else {'saison': saison_de(annee), 'matchs': {}}
    except (OSError, ValueError):
        return {'saison': saison_de(annee), 'matchs': {}}


def ecrire_saison(racine, annee, doc):
    os.makedirs(os.path.dirname(chemin_saison(racine, annee)), exist_ok=True)
    doc['maj'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    with gzip.open(chemin_saison(racine, annee), 'wt', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def chemin_fil(racine, annee):
    return os.path.join(racine, 'hockey', 'brut', 'fil', f'NHL{annee}.json.gz')


def lire_fils(racine, annee):
    try:
        with gzip.open(chemin_fil(racine, annee), 'rt', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_fils(racine, annee, doc):
    os.makedirs(os.path.dirname(chemin_fil(racine, annee)), exist_ok=True)
    with gzip.open(chemin_fil(racine, annee), 'wt', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def fils(client, docs, racine, limite, annees):
    """1266 : les fils de match manquants (après les feuilles), du plus récent au plus ancien ; 3 essais au plus."""
    lus = rates = 0
    for a in sorted(annees, reverse=True):
        doc = docs.setdefault(a, lire_saison(racine, a))
        F, change = lire_fils(racine, a), False
        for k in sorted(doc['matchs'], reverse=True):
            m = doc['matchs'][k]
            if k in F or m.get('essais_fil', 0) >= 3:
                continue
            if time.monotonic() >= limite:
                break
            f = lire_fil(client.json(f'/gamecenter/{k}/play-by-play'))
            if f:
                F[k], change = f, True
                m.pop('essais_fil', None)
                lus += 1
            else:
                m['essais_fil'] = m.get('essais_fil', 0) + 1
                rates += 1
        if change:
            ecrire_fils(racine, a, F)
        if time.monotonic() >= limite:
            break
    return lus, rates


def lire_etat(racine):
    try:
        with open(os.path.join(racine, 'hockey', 'brut', 'etat.json'), encoding='utf-8') as f:
            e = json.load(f)
        return e if isinstance(e, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_json(racine, nom_, doc):
    p = os.path.join(racine, 'hockey', 'brut', nom_)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)


def verser(docs, racine, finis):
    """Ajoute ou met à jour les matchs terminés ; garde la feuille déjà lue. Renvoie le nombre de nouveaux."""
    n = 0
    for m in finis:
        a = annee_debut(m['saison'])
        if a is None:
            continue
        doc = docs.setdefault(a, lire_saison(racine, a))
        k = str(m['id'])
        ancien = doc['matchs'].get(k, {})
        n += k not in doc['matchs']
        nouveau = {x: m[x] for x in ('date', 'debut', 'type', 'dom', 'ext', 'bd', 'be', 'neutre')}
        nouveau['fin'] = m.get('fin') or ancien.get('fin')
        for x in ('tirs', 'gardiens', 'joueurs', 'essais_feuille', 'essais_fil'):
            if x in ancien:
                nouveau[x] = ancien[x]
        doc['matchs'][k] = nouveau
    return n


# ------------------------------------------------------------------ passages
def parcourir_saison(client, annee, fin_max, docs, racine, limite):
    """Tout le calendrier d'une saison, semaine par semaine (du 1er septembre au 30 juin, ou jusqu'à fin_max)."""
    d, fin = dt.date(annee, 9, 1), min(dt.date(annee + 1, 6, 30), fin_max)
    nouveaux, pages = 0, 0
    while d <= fin and time.monotonic() < limite:
        j = client.json(f'/schedule/{d.isoformat()}')
        pages += 1
        if j is None:
            return nouveaux, pages, False
        finis, _, suivant = lire_semaine(j)
        nouveaux += verser(docs, racine, [m for m in finis if annee_debut(m['saison']) == annee])
        nd = dt.date.fromisoformat(suivant) if suivant else d + dt.timedelta(days=7)
        d = nd if nd > d else d + dt.timedelta(days=7)
    return nouveaux, pages, d > fin


def feuilles(client, docs, racine, limite, annees):
    """Les feuilles de match manquantes, du plus récent au plus ancien ; 3 essais au plus par match."""
    lues = ratees = 0
    for a in sorted(annees, reverse=True):
        doc = docs.setdefault(a, lire_saison(racine, a))
        for k in sorted(doc['matchs'], reverse=True):
            m = doc['matchs'][k]
            if ('gardiens' in m and 'joueurs' in m) or m.get('essais_feuille', 0) >= 3:
                continue                                    # 1266 : une feuille lue sans les joueurs est relue une fois
            if time.monotonic() >= limite:
                return lues, ratees
            f = lire_feuille(client.json(f'/gamecenter/{k}/boxscore'))
            if f.get('gardiens'):
                m.update({x: f[x] for x in ('tirs', 'gardiens', 'joueurs') if x in f})
                if not m.get('fin') and f.get('fin'):
                    m['fin'] = f['fin']
                m.pop('essais_feuille', None)
                lues += 1
            else:
                m['essais_feuille'] = m.get('essais_feuille', 0) + 1
                ratees += 1
    return lues, ratees


def chemins(j, motif=('goalie', 'starter', 'starting'), prefixe='', prof=0, out=None):
    """1268 : les CHEMINS des clés (jamais les valeurs) qui parlent de gardien ou de titulaire, jusqu'à 6 niveaux."""
    out = [] if out is None else out
    if prof > 6 or len(out) >= 40:
        return out
    if isinstance(j, dict):
        for k, v in j.items():
            c = f'{prefixe}.{k}' if prefixe else str(k)
            if any(m in str(k).lower() for m in motif) and c not in out:
                out.append(c)
            chemins(v, motif, c, prof + 1, out)
    elif isinstance(j, list) and j:
        chemins(j[0], motif, prefixe + '[0]', prof + 1, out)
    return out


def sonde(client, jour):
    """Vérifie que le service répond (calendrier du jour, d'une semaine de 2016, une feuille) : comptes seulement."""
    out = {}
    for nom_, d in (('calendrier_du_jour', jour), ('calendrier_2016', dt.date(2016, 1, 12))):
        j = client.json(f'/schedule/{d.isoformat()}')
        finis, venir, _ = lire_semaine(j) if j else ([], [], None)
        if venir and 'avant_match' not in out:           # 1268 : que dit la fiche d'avant-match sur les gardiens ?
            la = client.json(f"/gamecenter/{venir[0]['id']}/landing")
            out['avant_match'] = {'repond': la is not None, 'cles_gardien': chemins(la) if la else []}
        out[nom_] = {'repond': j is not None, 'termines': len(finis), 'a_venir': len(venir)}
        if finis and 'feuille' not in out:
            f = lire_feuille(client.json(f"/gamecenter/{finis[0]['id']}/boxscore"))
            out['feuille'] = {'repond': bool(f), 'tirs': 'tirs' in f, 'gardiens': sum(len(v) for v in f.get('gardiens', {}).values()),
                              'joueurs': sum(len(v) for v in f.get('joueurs', {}).values()),
                              'buts_des_joueurs': sum(j[3] or 0 for v in f.get('joueurs', {}).values() for j in v),
                              'titulaires': sum(1 for v in f.get('gardiens', {}).values() for g in v if g[2])}
            fi = lire_fil(client.json(f"/gamecenter/{finis[0]['id']}/play-by-play"))
            out['fil'] = {'repond': bool(fi), 'tentatives': len(fi.get('tirs', [])), 'buts': sum(1 for t in fi.get('tirs', []) if t[3] == 'G'),
                          'avec_position': sum(1 for t in fi.get('tirs', []) if t[4] is not None and t[5] is not None),
                          'penalites': len(fi.get('penalites', []))}
    return out


def passage(racine, minutes, depuis, jour, client=None, journal=print):
    client = client or Client()
    limite = time.monotonic() + 60 * minutes
    docs, etat = {}, lire_etat(racine)
    # 1. la nuit et les 3 prochains jours
    fr, venir = [], []
    for d in (jour - dt.timedelta(days=4), jour):
        j = client.json(f'/schedule/{d.isoformat()}')
        if j:
            f_, v_, _ = lire_semaine(j)
            fr += f_
            venir += v_
    n_recents = verser(docs, racine, fr)
    proches = sorted({m['id']: m for m in venir if jour.isoformat() <= m['date'] <= (jour + dt.timedelta(days=3)).isoformat()}.values(),
                     key=lambda m: (m['debut'], m['id']))
    ecrire_json(racine, 'a_venir.json', {'du': jour.isoformat(), 'au': (jour + dt.timedelta(days=3)).isoformat(), 'matchs': proches})
    # 2. l'historique des calendriers
    cour = jour.year if jour.month >= 9 else jour.year - 1
    complets = set(etat.get('saisons_completes') or [])
    n_hist = 0
    for a in range(depuis, cour):
        if str(a) in complets or time.monotonic() >= limite:
            continue
        n, pages, fini = parcourir_saison(client, a, jour, docs, racine, limite)
        n_hist += n
        if fini and len(docs.setdefault(a, lire_saison(racine, a))['matchs']) >= MIN_SAISON:
            complets.add(str(a))                   # une saison n'est « complète » qu'avec assez de matchs (service muet : non)
        journal(f'saison {a}-{a + 1} : {n} matchs ajoutés, {pages} pages' + (' · complète' if fini else ' · à reprendre'))
    # 2 bis. la saison en cours, jusqu'à aujourd'hui (jamais « complète » : reprise à chaque passage)
    if time.monotonic() < limite:
        n, pages, _ = parcourir_saison(client, cour, jour, docs, racine, limite)
        n_hist += n
        journal(f'saison en cours : {n} matchs ajoutés, {pages} pages')
    # 3. les feuilles de match
    annees = set(range(depuis, cour + 1))
    lues, ratees = feuilles(client, docs, racine, limite, annees)
    fl, fr_ = fils(client, docs, racine, limite, annees)          # 1266 : puis les fils de match
    for a, doc in docs.items():
        ecrire_saison(racine, a, doc)
    etat['saisons_completes'] = sorted(complets)
    etat['maj'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    ecrire_json(racine, 'etat.json', etat)
    tot = {a: lire_saison(racine, a)['matchs'] for a in annees}
    bilan = {'requetes': client.n, 'echecs': client.erreurs, 'recents': n_recents, 'historique': n_hist, 'a_venir': len(proches),
             'feuilles_lues': lues, 'feuilles_ratees': ratees, 'fils_lus': fl, 'fils_rates': fr_,
             'par_saison': {f'{a}-{a + 1}': [len(M), sum(1 for m in M.values() if 'gardiens' in m), sum(1 for m in M.values() if 'joueurs' in m),
                                             len(lire_fils(racine, a))] for a, M in sorted(tot.items()) if M}}
    journal('bilan : ' + json.dumps(bilan, ensure_ascii=False))
    return bilan


def main(argv):
    def opt(nom_, defaut):
        return argv[argv.index(nom_) + 1] if nom_ in argv else defaut
    racine = opt('--racine', os.path.dirname(ICI))
    jour = dt.date.fromisoformat(opt('--jour', dt.datetime.now(dt.timezone.utc).date().isoformat()))
    if '--sonde' in argv:
        r = sonde(Client(), jour)
        print('sonde : ' + json.dumps(r, ensure_ascii=False))
        return 0 if r.get('calendrier_du_jour', {}).get('repond') else 1
    b = passage(racine, float(opt('--minutes', '30')), int(opt('--depuis', str(DEPUIS))), jour)
    return 0 if b['requetes'] > b['echecs'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
