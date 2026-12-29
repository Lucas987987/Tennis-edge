#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cotes_basket.py — COLLECTE PRIVÉE DES COTES DE CLÔTURE DU BASKET (12/12/2026, paquet 899).

Lucas : « Pourquoi pas pour la collecte » (les décalages du jour au basket plus tard : il faut d'abord savoir ce que les
cotes annonçaient). Même fournisseur que le tennis (odds-api1 sur RapidAPI, client scripts/oddspapi_v5.py, même clé),
même book de référence. RIEN n'est publié : tout va au coffre privé R2, sous prive/basket/cotes/. Aucun conseil, aucun
pari : une collecte, pour des bilans plus tard (rien n'est conclu avant 30 matchs par situation).

RÈGLE
-----
Trois modes (python scripts/cotes_basket.py <mode>) :
  • sonde (à la main, une fois) : 3 à 5 requêtes. Trouve le sport basket (/sports), les compétitions NBA, EuroLeague
    et EuroCup (/tournaments), les noms des marchés (/markets) et regarde les cotes à venir de chaque compétition
    (/fixtures/odds/main) pour reconnaître le marché VAINQUEUR DU MATCH (prolongation comprise, 2 issues) :
      1. par son nom (moneyline, vainqueur prolongation comprise…) ;
      2. sinon par la forme des cotes : le seul marché à 2 issues dont l'écart entre les deux cotes varie vraiment
         d'un match à l'autre (handicaps et totaux restent autour de 1,90 / 1,90).
    Si tout est clair, écrit la config (prive/basket/cotes/config.json) : la collecte démarre seule. Sinon, rien
    n'est écrit et le résumé dit ce qui manque. Le verdict part sur le Telegram privé (sans aucun secret).
  • programme (2 fois par jour) : une requête par compétition : les matchs à venir avec leurs cotes du moment (un point
    de la courbe) et la liste des heures de début des 48 prochaines heures (prive/basket/cotes/debuts.json), que le
    worker lit pour lancer le mode avant.
  • avant (lancé par le worker 10 à 16 minutes avant chaque heure de début) : UNE requête pour tous les matchs qui
    commencent dans les 30 minutes : leur cote juste avant le match (la clôture).
Coût : environ 6 requêtes par jour pour le programme, 1 par heure de début ; quelques centaines par mois.
Données : prive/basket/cotes/AAAA-MM.json (mois du début), une entrée par match (clé : identifiant du fournisseur) :
{comp, commence_time, home, away, history: [{t, home, away}]} — même forme que les clôtures du tennis. Une clôture
n'est fiable que si son dernier point est pris au plus CLOTURE_MAX_MIN minutes avant le début (fiable()).
Sans config (sonde pas encore faite ou pas concluante), programme et avant ne font rien et ne dépensent rien.

14/12/2026 (paquet 984, le radar de valeur privé : simulateur/radar_valeur.py) — LES BOOKS FRANÇAIS DANS LA MÊME REQUÊTE.
programme et avant demandent, dans la MÊME requête (0 requête de plus : la liste des books est un paramètre), les prix
des books français que ce fournisseur sert déjà au tennis (BOOKS_FR). Ils sont rangés À PART dans l'entrée du match :
fr: {book: [{t, home, away}]} — « history » (la référence) ne change pas de forme. Garde-fou : si la réponse élargie ne
contient AUCUN prix de la référence alors que des matchs sont attendus, la demande est refaite avec la référence seule
(1 requête, une seule fois) et les books français sont coupés COUPE_JOURS jours (prive/basket/cotes/books_fr.json).

1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») — MODE « suivi » : PLUS DE POINTS SUR LA COURBE DU PRIX,
AU MOINDRE COÛT (la courbe en direct de chaque équipe : basket/prix_direct_basket.py). La même clé sert au tennis et le
quota du mois est serré (il restait environ 2 800 requêtes le 16/12/2026).
RÈGLE ÉCRITE AVANT LE CODE
  - Quand : 4 fois par jour, à 0 h 11, 8 h 11, 14 h 11 et 21 h 11 UTC (basket_cotes.yml), ENTRE les deux passages du
    programme (10 h 41 et 17 h 41, qui demandent déjà les trois compétitions) : avec eux, un point toutes les 3 h environ
    de 8 h à minuit UTC, sans payer deux fois la même heure.
  - Quoi : SEULEMENT les compétitions qui ont un match dans les SUIVI_H heures (lu dans debuts.json, déjà au coffre :
    0 requête pour le savoir) ; une requête par compétition, qui rend tous ses matchs. Aucun match dans les 24 h : 0 requête.
  - Garde-fou : le quota restant est lu dans les en-têtes de chaque réponse (oddspapi_v5.QUOTA['remaining']) et gardé au
    coffre (prive/basket/cotes/quota.json, écrit après chaque mode). Sous la réserve (RESERVE_DEFAUT = 1 500, réglable
    par la variable d'environnement COTES_BASKET_RESERVE), le suivi S'ARRÊTE : aucune requête si le dernier relevé connu
    est déjà sous la réserve, et arrêt entre deux compétitions si une réponse l'y fait passer. Le programme et le mode
    avant (les prix de fin) ne sont pas touchés. Le suivi reprend seul au renouvellement du quota.
  - Les points s'ajoutent à « history » exactement comme ceux du programme (même requête, même rangement).
  - COÛT ESTIMÉ : NBA 4 requêtes par jour (un match presque chaque nuit), EuroLeague et EuroCup 4 par jour de match
    (environ 2 à 3 jours par semaine chacune) → 6 à 7 requêtes par jour en moyenne, 12 au plus (les trois compétitions
    le même jour), environ 200 par mois. Hors saison : 0.
  - Journal public : des nombres et des noms de compétitions seulement.
"""
import datetime as dt
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

PAQUET = 899
PREFIXE = 'prive/basket/cotes/'
CLE_CONFIG = PREFIXE + 'config.json'
CLE_DEBUTS = PREFIXE + 'debuts.json'
CLE_SONDE = PREFIXE + 'sonde.json'
BOOK = 'pinnacle'
COMPETITIONS = ('nba', 'euroleague', 'eurocup')
HORIZON_H = 48              # heures de début gardées pour le worker
AVANT_MIN = 30              # mode avant : matchs qui commencent dans les 30 minutes
CLOTURE_MAX_MIN = 35        # une clôture fiable : dernier point au plus 35 minutes avant le début
BOOKS_FR = ('winamax.fr', 'unibet.fr', 'pmu')   # 984 : opérateurs ANJ que le fournisseur sert déjà au tennis
CLE_BOOKS_FR = PREFIXE + 'books_fr.json'        # 984 : {coupe_jusqua} si la demande élargie ne répond pas
CLE_QUOTA = PREFIXE + 'quota.json'              # 1051 : {remaining, limit, reset_s, le} — le dernier quota lu dans les en-têtes
SUIVI_H = 24                # 1051 : mode suivi — seulement les compétitions qui ont un match dans les 24 heures
RESERVE_DEFAUT = 1500       # 1051 : sous ce quota restant, le suivi ne demande plus rien (COTES_BASKET_RESERVE pour le régler)
QUOTA_PERIME_H = 12         # 1051 : un quota gardé sans heure de renouvellement n'est cru que 12 heures
COUPE_JOURS = 7
NOMS_MARCHE = re.compile(r'money\s*line|\bml\b|incl(?:uding|\.)?\s*(?:ot|overtime)\b|vainqueur.*prolong|winner.*\b(?:ot|overtime)\b', re.I)
NON_MARCHE = re.compile(r'half|quarter|1st|2nd|3rd|4th|handicap|spread|total|over|under|odd|even|race|period|mi-temps|quart', re.I)
EXCLUS_COMP = re.compile(r'women|femmes|wnba|g[\s-]*league|summer|all[\s-]*star|srl|simulated|esports?|2k|ebasket|nbl\b|cup\s*final\s*four', re.I)
MOTIFS_COMP = {'nba': re.compile(r'\bnba\b', re.I), 'euroleague': re.compile(r'euro\s*league', re.I),
               'eurocup': re.compile(r'euro\s*cup', re.I)}


# ------------------------------------------------------------------------------------------------- lecture tolérante
def _dicts(x):
    """Tous les dictionnaires d'une réponse JSON, à toute profondeur."""
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _dicts(v)
    elif isinstance(x, list):
        for v in x:
            yield from _dicts(v)


def _nom(d, *cles):
    for k in cles:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ''


def trouver_sport(sports):
    """→ identifiant du sport basket (nom contenant « basket », hors e-sport), ou None."""
    for d in _dicts(sports):
        i, n = d.get('sportId', d.get('id')), _nom(d, 'sportName', 'name', 'slug')
        if i is not None and re.search(r'basket', n, re.I) and not re.search(r'e-?sport|3x3|ebasket', n, re.I):
            return i
    return None


def trouver_tournois(tournois):
    """→ {comp: [(id, nom, pays/catégorie)]} : les candidats NBA, EuroLeague, EuroCup (féminines, G League, etc. exclues).
    Le premier de chaque liste est le choix : nom exact d'abord (« NBA », « EuroLeague », « EuroCup »), puis le plus court."""
    out = {c: [] for c in COMPETITIONS}
    vus = set()
    for d in _dicts(tournois):
        i, n = d.get('tournamentId', d.get('id')), _nom(d, 'tournamentName', 'name')
        if i is None or not n or (i, n) in vus:
            continue
        cat = _nom(d, 'categoryName', 'countryName', 'category', 'country')
        if EXCLUS_COMP.search(n) or EXCLUS_COMP.search(cat):
            continue
        for c, m in MOTIFS_COMP.items():
            if m.search(n) and not (c == 'nba' and re.search(r'euro', n, re.I)):
                out[c].append((i, n, cat))
                vus.add((i, n))
    exact = {'nba': 'nba', 'euroleague': 'euroleague', 'eurocup': 'eurocup'}
    for c in out:
        out[c].sort(key=lambda t: (re.sub(r'[\s-]', '', t[1].lower()) != exact[c], len(t[1])))
    return out


def noms_marches(marches):
    """→ {marketId: nom} lu dans /markets (forme tolérante)."""
    out = {}
    for d in _dicts(marches):
        i, n = d.get('marketId'), _nom(d, 'marketName', 'marketNameEn', 'name')
        if i is not None and n and i not in out:
            out[i] = n
    return out


def _cotes_book(fx, book):
    o = (fx.get('odds') or {}).get(book) or {}
    return [v for v in (o.values() if isinstance(o, dict) else o) if isinstance(v, dict)]


def marches_candidats(fixtures, book=BOOK):
    """→ {marketId: {'n', 'home', 'away', 'ecart', 'marge'}} : les marchés à 2 issues du book, par match.
    home/away : l'outcomeId le plus vu sous l'étiquette « home » / « away » (sinon le plus petit / le plus grand) ;
    ecart : médiane de |ln(cote home / cote away)| ; marge : médiane de 1/h + 1/a − 1."""
    par = defaultdict(lambda: {'n': 0, 'h': Counter(), 'a': Counter(), 'e': [], 'm': []})
    for fx in fixtures or []:
        groupes = defaultdict(list)
        for v in _cotes_book(fx, book):
            if v.get('marketId') is None or v.get('price') in (None, 0) or not v.get('active', True) or not v.get('marketActive', True):
                continue
            groupes[v['marketId']].append(v)
        for mid, L in groupes.items():
            if len({v.get('outcomeId') for v in L}) != 2:
                continue
            lab = {str(v.get('bookmakerOutcomeId') or '').lower(): v for v in L}
            if 'home' in lab and 'away' in lab:
                h, a = lab['home'], lab['away']
            else:
                h, a = sorted(L, key=lambda v: (v.get('outcomeId') is None, v.get('outcomeId')))[:2]
            try:
                ph, pa = float(h['price']), float(a['price'])
            except (TypeError, ValueError):
                continue
            if ph <= 1 or pa <= 1:
                continue
            p = par[mid]
            p['n'] += 1
            p['h'][h.get('outcomeId')] += 1
            p['a'][a.get('outcomeId')] += 1
            p['e'].append(abs(math.log(ph / pa)))
            p['m'].append(1 / ph + 1 / pa - 1)
    med = lambda L: sorted(L)[len(L) // 2] if L else 0.0
    return {mid: {'n': p['n'], 'home': p['h'].most_common(1)[0][0], 'away': p['a'].most_common(1)[0][0],
                  'ecart': round(med(p['e']), 3), 'marge': round(med(p['m']), 4)} for mid, p in par.items()}


def choisir_marche(cands, noms=None, n_min=3):
    """→ (marketId, outcome home, outcome away, raison) ou None. Par le nom d'abord (et il faut qu'il ait la forme
    d'un marché vainqueur), sinon par la forme seule : écart médian ≥ 0,30 et au moins 3 fois celui de tout autre."""
    noms = noms or {}
    ok = {m: c for m, c in cands.items() if c['n'] >= n_min and 0 <= c['marge'] <= 0.12}
    par_nom = [m for m in ok if NOMS_MARCHE.search(noms.get(m, '')) and not NON_MARCHE.search(re.sub(NOMS_MARCHE, '', noms.get(m, '')))]
    par_nom = [m for m in par_nom if ok[m]['ecart'] >= 0.15]
    if len(par_nom) == 1:
        m = par_nom[0]
        return m, ok[m]['home'], ok[m]['away'], f"nom « {noms.get(m)} »"
    tri = sorted(ok, key=lambda m: -ok[m]['ecart'])
    if tri and ok[tri[0]]['ecart'] >= 0.30 and (len(tri) == 1 or ok[tri[0]]['ecart'] >= 3 * ok[tri[1]]['ecart']):
        m = tri[0]
        return m, ok[m]['home'], ok[m]['away'], f"forme des cotes (écart {ok[m]['ecart']} contre {ok[tri[1]]['ecart'] if len(tri) > 1 else '—'})"
    return None


# ------------------------------------------------------------------------------------------------- données
def _iso(ts):
    try:
        return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    except (TypeError, ValueError, OverflowError):
        return str(ts) if ts else ''


def _quand(iso):
    try:
        return dt.datetime.strptime(str(iso)[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def cotes_match(fx, config, diag=None):
    """(cote home, cote away) du marché vainqueur choisi, ou None.
    1010 (15/12/2026 : le radar a vu « Unibet 2,10 » sur Maccabi - Zalgiris quand l'appli affichait 1,83 en « Face à face
    - Match » et 1,92 en « 1 N 2 - Temps réglementaire ») : si le book donne PLUSIEURS prix différents pour la même issue
    sous ce marché (deux marchés du book rangés sous le même identifiant, ou des lignes secondaires), on ne devine plus
    lequel est le bon : None. `diag` (dict) reçoit l'heure du dernier changement de prix donnée par le fournisseur
    (« chg », changedAt) et le nombre de prix vus par issue (« n »), pour le message privé du radar."""
    mid, oh, oa = config['marche']['id'], config['marche']['home'], config['marche']['away']
    H, A, chg = [], [], []
    for v in _cotes_book(fx, config.get('book', BOOK)):
        if v.get('marketId') != mid or not v.get('active', True) or not v.get('marketActive', True):
            continue
        if v.get('mainLine') is False:
            continue                                             # 1010 : une ligne secondaire n'est pas le prix du match
        lab = str(v.get('bookmakerOutcomeId') or '').lower()
        if v.get('outcomeId') == oh or (lab == 'home' and v.get('outcomeId') != oa):
            H.append(v.get('price'))
        elif v.get('outcomeId') == oa or lab == 'away':
            A.append(v.get('price'))
        else:
            continue
        if isinstance(v.get('changedAt'), (int, float)):
            chg.append(v['changedAt'])
    try:
        hs, as_ = {round(float(x), 3) for x in H}, {round(float(x), 3) for x in A}
    except (TypeError, ValueError):
        return None
    if diag is not None:
        diag['n'] = [len(H), len(A)]
        if chg:
            diag['chg'] = _iso(max(chg) / 1000)
    if len(hs) != 1 or len(as_) != 1:
        return None                                              # absent, ou ambigu (1010)
    h, a = hs.pop(), as_.pop()
    return (h, a) if h > 1 and a > 1 else None


def comp_de(fx, config):
    tid = (fx.get('tournament') or {}).get('tournamentId')
    for c, i in (config.get('tournois') or {}).items():
        if str(i) == str(tid):
            return c
    return None


def books_demandes(config, etat, maintenant):
    """984 : la liste des books d'une requête — la référence, plus les books français tant qu'ils ne sont pas coupés."""
    ref = config.get('book', BOOK)
    q = _quand((etat or {}).get('coupe_jusqua'))
    return ref if q and maintenant < q else ','.join((ref,) + tuple(b for b in BOOKS_FR if b != ref))


def demander(cf, api, config, params, maintenant, attendu, journal=print):
    """984 : UNE requête /fixtures/odds/main (référence + books français). Si des matchs sont attendus et que la réponse
    élargie n'a aucun prix de la référence : une seconde requête, référence seule, et les books français sont coupés
    COUPE_JOURS jours. Rend (matchs, statut)."""
    ref = config.get('book', BOOK)
    demandes = books_demandes(config, _lire(cf, CLE_BOOKS_FR, {}), maintenant)
    data, st = api('/fixtures/odds/main', {**params, 'bookmakers': demandes})
    F = _fixtures(data)
    if demandes != ref and attendu and not any(_cotes_book(f, ref) for f in F):
        _ecrire(cf, CLE_BOOKS_FR, {'coupe_jusqua': (maintenant + dt.timedelta(days=COUPE_JOURS)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                   'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'statut': st})
        journal(f'::warning::cotes basket : la demande élargie aux books français ne répond pas (statut {st}) — '
                f'référence seule pendant {COUPE_JOURS} jours')
        data, st = api('/fixtures/odds/main', {**params, 'bookmakers': ref})
        F = _fixtures(data)
    return F, st


def enregistrer_fr(e, fx, config, t):
    """984 : le prix du moment de chaque book français qui cote le match, rangé à part (fr: {book: [{t, home, away}]})."""
    for b in BOOKS_FR:
        dg = {}
        c = cotes_match(fx, {**config, 'book': b}, dg)
        if not c:
            continue
        H = e.setdefault('fr', {}).setdefault(b, [])
        if not H or H[-1]['t'][:16] != t[:16]:
            H.append({'t': t, 'home': c[0], 'away': c[1], **({'chg': dg['chg']} if dg.get('chg') else {})})   # 1010


def enregistrer(mois, fixtures, config, maintenant):
    """Ajoute un point {t, home, away} à chaque match à venir (un seul point par minute). mois : {AAAA-MM: {fid: entrée}}.
    Un match déjà commencé n'est plus touché (sa clôture ne bouge plus). Rend le nombre de points ajoutés."""
    n, t = 0, maintenant.strftime('%Y-%m-%dT%H:%M:%SZ')
    for fx in fixtures or []:
        fid, c = fx.get('fixtureId'), comp_de(fx, config)
        debut = _iso(fx.get('startTime'))
        q, cotes = _quand(debut), cotes_match(fx, config)
        if not fid or not c or not q or not cotes or q <= maintenant:
            continue
        pr = fx.get('participants') or {}
        M = mois.setdefault(debut[:7], {})
        e = M.setdefault(str(fid), {'comp': c, 'history': []})
        e.update({'comp': c, 'commence_time': debut, 'home': pr.get('participant1Name') or e.get('home', ''),
                  'away': pr.get('participant2Name') or e.get('away', '')})
        enregistrer_fr(e, fx, config, t)                       # 984 : même relevé, même heure que la référence
        if e['history'] and e['history'][-1]['t'][:16] == t[:16]:
            continue
        e['history'].append({'t': t, 'home': cotes[0], 'away': cotes[1]})
        n += 1
    return n


def fiable(e):
    """Vrai si le dernier point de l'entrée a été pris au plus CLOTURE_MAX_MIN minutes avant le début."""
    q, h = _quand(e.get('commence_time')), e.get('history') or []
    d = _quand(h[-1]['t']) if h else None
    return bool(q and d and dt.timedelta(0) <= q - d <= dt.timedelta(minutes=CLOTURE_MAX_MIN))


def debuts(fixtures, config, maintenant, prec=None):
    """→ {maj, debuts: [heures de début distinctes, 48 h], fixtures: {fid: {t, comp}}} — gardés : les matchs encore à venir
    déjà connus (prec) que cette réponse ne contient plus (cote retirée un moment)."""
    F = {}
    for fid, x in ((prec or {}).get('fixtures') or {}).items():
        q = _quand(x.get('t'))
        if q and maintenant - dt.timedelta(minutes=5) < q <= maintenant + dt.timedelta(hours=HORIZON_H):
            F[fid] = x
    for fx in fixtures or []:
        fid, c, debut = fx.get('fixtureId'), comp_de(fx, config), _iso(fx.get('startTime'))
        q = _quand(debut)
        if fid and c and q and maintenant < q <= maintenant + dt.timedelta(hours=HORIZON_H):
            F[str(fid)] = {'t': debut, 'comp': c}
    return {'maj': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'debuts': sorted({x['t'] for x in F.values()}), 'fixtures': F}


def a_capturer(D, maintenant):
    """Identifiants des matchs qui commencent dans les AVANT_MIN prochaines minutes (ou depuis moins de 2 minutes)."""
    out = []
    for fid, x in ((D or {}).get('fixtures') or {}).items():
        q = _quand(x.get('t'))
        if q and maintenant - dt.timedelta(minutes=2) <= q <= maintenant + dt.timedelta(minutes=AVANT_MIN):
            out.append(fid)
    return sorted(out)


# ------------------------------------------------------------------------------------------------- coffre et réseau
def _lire(cf, cle, defaut=None):
    try:
        b = cf.get(cle)
        return json.loads(b) if b else defaut
    except (ValueError, TypeError):
        return defaut


def _ecrire(cf, cle, obj):
    cf.put(cle, json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode())


def _fixtures(data):
    return data if isinstance(data, list) else (data or {}).get('fixtures', []) if isinstance(data, dict) else []


def envoyer_telegram(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat):
        return False
    import urllib.parse
    import urllib.request
    try:
        corps = urllib.parse.urlencode({'chat_id': chat, 'text': texte, 'disable_web_page_preview': 'true'}).encode()
        with urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=corps, timeout=20) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def _resume(lignes):
    p = os.environ.get('GITHUB_STEP_SUMMARY')
    if p:
        with open(p, 'a', encoding='utf-8') as f:
            f.write('\n'.join(lignes) + '\n')


def sonde(cf, api, maintenant, envoyer=envoyer_telegram, journal=print):
    """Le mode sonde (voir la règle). api(chemin, params) → (data, status). Rend la config écrite, ou None."""
    L = [f'## Sonde des cotes basket ({maintenant:%d/%m/%Y %H:%M} UTC)', '']
    sports, st = api('/sports', None)
    sid = trouver_sport(sports)
    if sid is None:
        L.append(f'❌ Sport basket introuvable (statut {st}).')
        _resume(L)
        journal('\n'.join(L))
        envoyer('🏀 Sonde des cotes basket : sport basket introuvable chez le fournisseur.')
        return None
    L.append(f'Sport basket : identifiant {sid}')
    tournois, _ = api('/tournaments', {'sportId': sid})
    T = trouver_tournois(tournois)
    marches, _ = api('/markets', {'sportId': sid})
    noms = noms_marches(marches)
    choix, fixtures, compte = {}, [], {}
    for c in COMPETITIONS:
        cand = T.get(c) or []
        L.append(f"- {c} : {', '.join(f'{n} [{i}]' for i, n, _ in cand[:4]) or 'introuvable'}")
        if not cand:
            continue
        choix[c] = cand[0][0]
        data, st = api('/fixtures/odds/main', {'tournamentId': cand[0][0], 'bookmakers': BOOK})
        F = _fixtures(data)
        compte[c] = (len(F), sum(1 for f in F if _cotes_book(f, BOOK)))
        L.append(f'  matchs à venir : {compte[c][0]}, cotés par le book de référence : {compte[c][1]} (statut {st})')
        fixtures += F
    cands = marches_candidats(fixtures)
    L += ['', 'Marchés à 2 issues (n, écart, marge, nom) :']
    for m, c in sorted(cands.items(), key=lambda kv: -kv[1]['ecart'])[:8]:
        L.append(f"- {m} : n={c['n']} écart={c['ecart']} marge={c['marge']} « {noms.get(m, '?')} »")
    m = choisir_marche(cands, noms)
    config = None
    if m and choix:
        config = {'paquet': PAQUET, 'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'sport_id': sid, 'book': BOOK,
                  'tournois': choix, 'marche': {'id': m[0], 'home': m[1], 'away': m[2], 'raison': m[3], 'nom': noms.get(m[0], '')}}
        _ecrire(cf, CLE_CONFIG, config)
        L += ['', f"✅ Marché vainqueur : {m[0]} ({m[3]}). Config écrite : la collecte démarre."]
    else:
        L += ['', '⚠️ Marché vainqueur pas reconnu avec certitude : rien écrit, la collecte ne démarre pas.']
    _ecrire(cf, CLE_SONDE, {'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'sport_id': sid, 'tournois': T, 'compte': compte,
                            'candidats': {str(k): v for k, v in cands.items()}, 'noms': {str(k): v for k, v in noms.items()},
                            'config': config})
    _resume(L)
    journal('\n'.join(L))
    comps = ', '.join(f'{c} {compte.get(c, (0, 0))[1]}/{compte.get(c, (0, 0))[0]}' for c in choix) or 'aucune'
    envoyer('🏀 Sonde des cotes basket\n' + (f'✅ Tout est bon, la collecte démarre (matchs à venir cotés : {comps}).' if config
             else f'⚠️ Pas concluant (compétitions : {comps}). Envoie le résumé du lancement à Claude.'))
    return config


# ------------------------------------------------------------------------------------------------- 933 : lignes joueurs
# 13/12/2026 (paquet 933, Lucas : « fais tout » — valider en PRIVÉ les projections des joueurs NBA contre les lignes
# joueurs du book de référence, comme la CLV des matchs). Avant de construire une collecte, on vérifie que le fournisseur
# donne ces lignes : mode « sonde_joueurs », à lancer UNE fois à la main, 1 requête (les noms des marchés viennent de la
# sonde déjà faite, prive/basket/cotes/sonde.json). Verdict dans prive/basket/cotes/sonde_joueurs.json et sur le Telegram
# privé (sans secret). Rien n'est collecté ni publié ici.
MARCHE_JOUEUR = re.compile(r'player|joueur', re.I)        # un marché joueur dit « player » (ou « joueur ») dans son nom
NON_JOUEUR = re.compile(r'team|équipe|equipe|half|quarter|1st|2nd|3rd|4th', re.I)
CLE_SONDE_J = PREFIXE + 'sonde_joueurs.json'


def marches_joueurs(noms):
    """{marketId: nom} des marchés qui ressemblent à des lignes joueurs (points, rebonds, passes d'un joueur)."""
    return {k: n for k, n in (noms or {}).items() if MARCHE_JOUEUR.search(n) and not NON_JOUEUR.search(n)}


def lire_sonde_joueurs(fixtures, mj, book=BOOK):
    """Ce que les cotes NBA du book contiennent : les marketId vus, ceux des lignes joueurs, et les champs qui portent un
    nom de joueur."""
    vus, champs, avec = Counter(), Counter(), 0
    for fx in fixtures or []:
        L = _cotes_book(fx, book)
        ici = {str(v.get('marketId')) for v in L if v.get('marketId') is not None}
        vus.update(ici)
        if ici & set(map(str, mj)):
            avec += 1
        for v in L:
            champs.update(k for k in v if re.search(r'player|participant|name', k, re.I))
    return {'matchs': len(fixtures or []), 'matchs_avec_lignes_joueurs': avec, 'marches_vus': dict(vus.most_common(60)),
            'marches_joueurs_vus': sorted(set(vus) & set(map(str, mj))), 'champs_noms': dict(champs)}


def sonde_joueurs(cf, api, maintenant, envoyer=envoyer_telegram, journal=print):
    config, S = _lire(cf, CLE_CONFIG), _lire(cf, CLE_SONDE, {}) or {}
    if not config or not (config.get('tournois') or {}).get('nba'):
        journal('lignes joueurs : pas de config NBA (la sonde des cotes d\'abord), rien fait')
        return None
    mj = marches_joueurs(S.get('noms') or {})
    data, st = api('/fixtures/odds/main', {'tournamentId': config['tournois']['nba'], 'bookmakers': config.get('book', BOOK)})
    r = lire_sonde_joueurs(_fixtures(data), mj, config.get('book', BOOK))
    r.update({'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'statut': st, 'marches_joueurs_connus': {str(k): v for k, v in mj.items()}})
    ok = r['matchs_avec_lignes_joueurs'] > 0
    r['verdict'] = 'disponible' if ok else 'absent'
    _ecrire(cf, CLE_SONDE_J, r)
    L = [f'## Sonde des lignes joueurs NBA ({maintenant:%d/%m/%Y %H:%M} UTC)', '',
         f"Marchés « joueur » connus du fournisseur : {len(mj)} ({', '.join(list(mj.values())[:6]) or 'aucun'})",
         f"Matchs NBA cotés : {r['matchs']} ; avec des lignes joueurs : {r['matchs_avec_lignes_joueurs']} (statut {st})",
         f"Marchés vus : {', '.join(list(r['marches_vus'])[:15])}", '',
         '✅ Lignes joueurs disponibles : la collecte peut être construite.' if ok else
         '⚠️ Pas de lignes joueurs dans les cotes principales NBA de ce fournisseur (seul chemin connu de cette offre).']
    _resume(L)
    journal('\n'.join(L))
    envoyer('🏀 Sonde des lignes joueurs NBA : ' + ('✅ disponibles.' if ok else '⚠️ absentes chez ce fournisseur.')
            + ' Envoie le résumé du lancement à Claude.')
    return r


# 1038 (16/12/2026 : la sonde 933 n'a trouvé aucune ligne joueur dans les cotes PRINCIPALES ; Lucas veut un radar des
# repères joueurs NBA) — SONDE 2 : les lignes joueurs ne sont souvent servies que match par match, tous marchés confondus.
# Un match NBA à venir (debuts.json, déjà au coffre) ; on essaie, dans l'ordre, au plus ESSAIS_J chemins « un match, tous
# les marchés » et on s'arrête au premier qui répond. On compte les sélections qui portent un nom de joueur, par book,
# et les marchés joueurs connus. Le journal (public) et le Telegram ne montrent que des NOMBRES et des noms de chemins.
ESSAIS_J = (('/fixtures/odds', 'fixtureId'), ('/odds', 'fixtureId'), ('/fixtures/odds', 'fixtureIds'))


def compter_joueurs(data, mj):
    """(sélections avec un nom de joueur, {book: n}, marchés joueurs connus vus) — parcourt toute la réponse."""
    mj = set(map(str, mj or {}))
    n, par_book, vus = 0, Counter(), set()

    def voir(x, book=None):
        nonlocal n
        if isinstance(x, dict):
            for k, v in x.items():
                b = book
                if k == 'odds' and isinstance(v, dict):
                    for bk, w in v.items():
                        voir(w, str(bk))
                    continue
                if k in ('playerName', 'player') and isinstance(v, str) and v.strip():          # pas participantName (les équipes)
                    n += 1
                    par_book[b or '?'] += 1
                if k == 'marketId' and str(v) in mj:
                    vus.add(str(v))
                voir(v, b)
        elif isinstance(x, list):
            for y in x:
                voir(y, book)
    voir(data)
    return n, dict(par_book.most_common(20)), sorted(vus)


def sonde_joueurs2(cf, api, maintenant, envoyer=envoyer_telegram, journal=print):
    S = _lire(cf, CLE_SONDE, {}) or {}
    mj = marches_joueurs(S.get('noms') or {})
    D = _lire(cf, CLE_DEBUTS, {}) or {}
    nba = sorted(((x.get('t'), fid) for fid, x in (D.get('fixtures') or {}).items() if x.get('comp') == 'nba'
                  and (_quand(x.get('t')) or maintenant) > maintenant), key=lambda z: str(z[0]))
    if not nba:
        journal('lignes joueurs (sonde 2) : aucun match NBA à venir connu (lance d\'abord le mode programme)')
        return None
    fid = nba[0][1]
    essais, trouve = [], None
    for chemin, cle in ESSAIS_J:
        data, st = api(chemin, {cle: fid})
        n, pb, vus = compter_joueurs(data, mj)
        essais.append({'chemin': chemin, 'param': cle, 'statut': st, 'reponse': data is not None, 'selections_joueurs': n,
                       'par_book': pb, 'marches_joueurs_vus': vus})
        if data is not None and st == 200:
            trouve = essais[-1]
            break
    ok = bool(trouve and trouve['selections_joueurs'] > 0)
    r = {'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'essais': essais, 'verdict': 'disponible' if ok else 'absent'}
    _ecrire(cf, PREFIXE + 'sonde_joueurs2.json', r)
    L = [f'## Sonde 2 des lignes joueurs NBA, match par match ({maintenant:%d/%m/%Y %H:%M} UTC)', '']
    for e in essais:
        L.append(f"{e['chemin']} ({e['param']}) : statut {e['statut']} ; sélections avec un joueur : {e['selections_joueurs']} ; "
                 f"marchés joueurs connus vus : {len(e['marches_joueurs_vus'])} ; books : {', '.join(f'{k} {v}' for k, v in e['par_book'].items()) or 'aucun'}")
    L += ['', '✅ Lignes joueurs disponibles match par match : le radar peut les suivre.' if ok else
          '⚠️ Pas de lignes joueurs non plus match par match : le radar partira des projections de l\'algo.']
    _resume(L)
    journal('\n'.join(L))
    envoyer('🏀 Sonde 2 des lignes joueurs NBA : ' + ('✅ disponibles match par match.' if ok else '⚠️ absentes.') + ' Envoie le résumé du lancement à Claude.')
    return r


# 1042 (16/12/2026 : la sonde 2 voit 282 marchés joueurs connus dans la réponse « un match, tous les marchés », mais aucun
# champ playerName rempli) — SONDE 3 : la FORME de ces entrées, pour savoir où est le joueur. 1 requête. Le journal (public)
# ne montre que des noms de champs, des types et des textes courts ; jamais un nombre (« <nombre> » à la place).
def _forme(x, prof=0, max_prof=5):
    if prof > max_prof:
        return '…'
    if isinstance(x, dict):
        return {(f'<clé {i}>' if prof else str(k)[:40]): _forme(v, prof + 1, max_prof) for i, (k, v) in enumerate(list(x.items())[:25])}
    if isinstance(x, list):
        return [_forme(x[0], prof + 1, max_prof), f'… {len(x)} élément(s)'] if x else []
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        return '<nombre>'
    return '<texte>'            # 1043 : la sonde 3 avait laissé passer des textes (prix fractionnaires, noms de books)


def entrees_joueurs(data, mj):
    """[(chemin, entrée)] des dict dont marketId est un marché joueur connu."""
    mj, out = set(map(str, mj or {})), []

    def voir(x, chemin):
        if isinstance(x, dict):
            if str(x.get('marketId')) in mj:
                out.append(('/'.join(chemin), x))
            for k, v in x.items():
                voir(v, chemin + [str(k)[:30]])
        elif isinstance(x, list):
            for i, y in enumerate(x[:400]):
                voir(y, chemin + ['[]'])
    voir(data, [])
    return out


def sonde_joueurs3(cf, api, maintenant, envoyer=envoyer_telegram, journal=print):
    S = _lire(cf, CLE_SONDE, {}) or {}
    mj = marches_joueurs(S.get('noms') or {})
    D = _lire(cf, CLE_DEBUTS, {}) or {}
    nba = sorted(((x.get('t'), fid) for fid, x in (D.get('fixtures') or {}).items() if x.get('comp') == 'nba'
                  and (_quand(x.get('t')) or maintenant) > maintenant), key=lambda z: str(z[0]))
    if not nba:
        journal('lignes joueurs (sonde 3) : aucun match NBA à venir connu')
        return None
    data, st = api('/fixtures/odds', {'fixtureId': nba[0][1]})
    E = entrees_joueurs(data, mj)
    chemins = Counter(c for c, _ in E)
    textes = Counter(k for _, e in E for k, v in e.items() if isinstance(v, str))
    r = {'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'statut': st, 'entrees': len(E), 'chemins': dict(chemins.most_common(10)),
         'champs_texte': dict(textes.most_common(20)), 'forme_haut': _forme(data, max_prof=3),
         'exemples': [_forme(e) for _, e in E[:3]]}
    _ecrire(cf, PREFIXE + 'sonde_joueurs3.json', r)
    L = [f'## Sonde 3 : forme des lignes joueurs NBA ({maintenant:%d/%m/%Y %H:%M} UTC)', '',
         f"statut {st} ; entrées de marchés joueurs : {len(E)} ; chemins distincts : {len(chemins)} ; "
         f"champs texte : {len(textes)} (détail au coffre privé seulement)"]   # 1043 : plus rien d'autre dans le journal public
    _resume(L)
    journal('\n'.join(L))
    envoyer(f"🏀 Sonde 3 des lignes joueurs NBA : {len(E)} entrées lues. Envoie le résumé du lancement à Claude.")
    return r


# 1043 (16/12/2026 : la sonde 3 trouve 77 162 entrées de marchés joueurs pour un match NBA, rangées par book, avec un
# playerId (un nombre) et un marketId, mais aucun nom de joueur) — SONDE 4 : 1) quels books et quels marchés (le nom du
# marché porte-t-il la ligne, « 24.5 » ?) ; 2) où lire le nom d'un playerId (au plus 4 chemins essayés, arrêt au premier
# qui répond). 5 requêtes au plus. Détail au coffre (prive/basket/cotes/sonde_joueurs4.json) ; le journal public ne
# montre que des nombres et des oui/non ; Telegram privé : le verdict et des noms de marchés, jamais un prix.
ESSAIS_NOMS = (('/players', 'playerId'), ('/participants', 'participantId'), ('/players', 'fixtureId'),
               ('/fixtures/players', 'fixtureId'))
_LIGNE = re.compile(r'\d+(?:[.,]5)\b')


def nom_du_joueur(data, pid):
    """Nom d'un playerId dans une réponse quelconque : un dict qui porte cet id sous une clé « …id » et un texte sous une
    clé « …name »."""
    pid = str(pid)
    trouve = []

    def voir(x):
        if trouve:
            return
        if isinstance(x, dict):
            ids = [k for k, v in x.items() if 'id' in str(k).lower() and str(v) == pid]
            noms = [v for k, v in x.items() if 'name' in str(k).lower() and isinstance(v, str) and v.strip()]
            if ids and noms:
                trouve.append(noms[0])
                return
            for v in x.values():
                voir(v)
        elif isinstance(x, list):
            for y in x[:2000]:
                voir(y)
    voir(data)
    return trouve[0] if trouve else None


def lire_entrees4(data, mj):
    """Entrées des marchés joueurs, par book : {book: [entrée]} (book lu dans l'entrée, sinon dans le chemin)."""
    par_book = {}
    for chemin, e in entrees_joueurs(data, mj):
        b = e.get('bookmaker') or (chemin.split('/')[1] if chemin.startswith('odds/') and chemin.count('/') >= 1 else '?')
        par_book.setdefault(str(b), []).append(e)
    return par_book


def sonde_joueurs4(cf, api, maintenant, envoyer=envoyer_telegram, journal=print):
    S = _lire(cf, CLE_SONDE, {}) or {}
    noms = S.get('noms') or {}
    mj = marches_joueurs(noms)
    D = _lire(cf, CLE_DEBUTS, {}) or {}
    nba = sorted(((x.get('t'), fid) for fid, x in (D.get('fixtures') or {}).items() if x.get('comp') == 'nba'
                  and (_quand(x.get('t')) or maintenant) > maintenant), key=lambda z: str(z[0]))
    if not nba:
        journal('lignes joueurs (sonde 4) : aucun match NBA à venir connu')
        return None
    fid = nba[0][1]
    data, st = api('/fixtures/odds', {'fixtureId': fid})
    PB = lire_entrees4(data, mj)
    ref = PB.get(BOOK) or []
    toutes = [e for L in PB.values() for e in L]
    joueurs = sorted({str(e.get('playerId')) for e in toutes if e.get('playerId') is not None})
    par_marche = Counter(str(e.get('marketId')) for e in (ref or toutes))
    marches = [{'marketId': k, 'nom': noms.get(k) or noms.get(int(k)) if k.isdigit() else noms.get(k), 'n': n}
               for k, n in par_marche.most_common(40)]
    ligne_dans_nom = any(_LIGNE.search(str(m['nom'] or '')) for m in marches)
    champs_ligne = sorted({k for e in toutes[:5000] for k in e if re.search(r'line|handicap|point|total', str(k), re.I)})
    essais, nom_trouve = [], None
    pid0 = str((ref or toutes or [{}])[0].get('playerId')) if toutes else None
    for chemin, cle in ESSAIS_NOMS if pid0 else ():
        d2, s2 = api(chemin, {cle: fid if cle == 'fixtureId' else pid0})
        n2 = nom_du_joueur(d2, pid0) if d2 is not None else None
        essais.append({'chemin': chemin, 'param': cle, 'statut': s2, 'nom_trouve': bool(n2)})
        if n2:
            nom_trouve = n2
            break
    exemples = [{'playerId': e.get('playerId'), 'marketId': e.get('marketId'),
                 'marche': noms.get(str(e.get('marketId'))) or noms.get(e.get('marketId')), 'mainLine': e.get('mainLine')}
                for e in (ref or toutes)[:8]]
    r = {'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'fixture': fid, 'statut': st,
         'par_book': {b: len(L) for b, L in sorted(PB.items(), key=lambda z: -len(z[1]))}, 'reference': len(ref),
         'joueurs': len(joueurs), 'marches': marches, 'ligne_dans_nom': ligne_dans_nom, 'champs_ligne': champs_ligne,
         'essais_noms': essais, 'nom_exemple': nom_trouve, 'exemples': exemples}
    _ecrire(cf, PREFIXE + 'sonde_joueurs4.json', r)
    ok = bool(ref) and bool(nom_trouve)
    L = [f'## Sonde 4 des lignes joueurs NBA ({maintenant:%d/%m/%Y %H:%M} UTC)', '',
         f'statut {st} ; books avec des lignes joueurs : {len(PB)} ; entrées : {len(toutes)} ; '
         f'référence présente : {"oui" if ref else "non"} ({len(ref)} entrées) ; joueurs distincts : {len(joueurs)}',
         f'marchés joueurs distincts : {len(par_marche)} ; ligne dans le nom du marché : {"oui" if ligne_dans_nom else "non"} ; '
         f'champs de ligne dans les entrées : {len(champs_ligne)}']
    for e in essais:
        L.append(f"nom du joueur par {e['chemin']} ({e['param']}) : statut {e['statut']} ; trouvé : {'oui' if e['nom_trouve'] else 'non'}")
    L += ['', '✅ Lignes joueurs de référence lisibles, noms retrouvés.' if ok else
          '⚠️ Il manque encore la référence ou les noms : détail au coffre.']
    _resume(L)
    journal('\n'.join(L))
    top = ', '.join(str(m['nom'] or m['marketId']) for m in marches[:6])
    envoyer(f"🏀 Sonde 4 lignes joueurs NBA : référence {'présente' if ref else 'absente'} ({len(ref)} entrées), "
            f"{len(joueurs)} joueurs, noms {'trouvés' if nom_trouve else 'introuvables'}. Marchés : {top}. "
            "Envoie le résumé du lancement à Claude.")
    return r


# 1046 (16/12/2026, sonde 4 : 139 books, 82 882 entrées pour un match NBA, la référence en a 38 ; ni ligne ni nom dans
# l'entrée ; /players attend « playerIds ») — LES VRAIES LIGNES JOUEURS NBA POUR LE RADAR DES REPÈRES.
# RÈGLE ÉCRITE AVANT LE CODE
#   - Quand : deux fois par jour (basket_cotes.yml, 16 h 07 et 22 h 07 UTC, avant le passage du radar de 22 h 35), pour
#     chaque match NBA qui commence dans les LIGNES_H heures et n'a pas encore été relevé : UNE requête /fixtures/odds,
#     plus UNE requête /players pour les joueurs dont le nom n'est pas déjà connu (cache au coffre). Le catalogue des
#     marchés (ligne = « handicap » du marché, statistique, issues) est demandé UNE fois puis gardé au coffre.
#   - Quoi : la référence seulement (BOOK) ; statistiques du radar : points, rebonds, passes, points + rebonds +
#     passes, tirs à 3 points réussis, match entier (jamais une mi-temps ou un quart-temps). Si la référence propose
#     plusieurs lignes pour un même joueur et une même statistique : celle marquée principale, sinon la plus équilibrée.
#   - Qui : le joueur est relié à l'identifiant du document des prévisions NBA (celui que lit le radar) par son nom
#     (« Tatum, Jayson » → « Jayson Tatum », accents, ponctuation et suffixes retirés), et seulement si UN joueur du
#     document répond à ce nom : jamais de rapprochement douteux.
#   - Où : prive/basket/radar/lignes.json {"N:<id>": {"debut", "points": 24.5, …, "prix": {stat: [plus, moins]}}}, lu
#     par basket/nba/radar_reperes_nba.py (la ligne REMPLACE le seuil « moyenne de la saison ») seulement pour le match
#     qui commence à cette heure-là ; une ligne est retirée GARDE_LIGNES_H heures après le début.
#   - Journal public : des nombres seulement, jamais un nom, une ligne ou un prix.
CLE_LIGNES_NBA = 'prive/basket/radar/lignes.json'
CLE_MARCHES_NBA = 'prive/basket/radar/marches.json'
CLE_NOMS_NBA = 'prive/basket/radar/noms_fournisseur.json'
# 1165 (29/12/2026, Lucas : « Fais-le » — archiver toutes les lignes joueurs NBA pour étudier plus tard les plus / moins de
# chaque joueur contre la ligne). RÈGLE ÉCRITE AVANT LE CODE : chaque ligne reliée à un joueur du site au moment du relevé
# (statistique, ligne, prix [plus, moins] de la référence) est AUSSI ajoutée, une fois, à prive/basket/radar/archive_lignes_
# AAAA-MM.jsonl (mois du début du match) ; jamais modifiée ni effacée. 0 requête de plus (ce sont les lignes déjà reçues).
# Privé : coffre seulement ; le journal public ne reçoit que le nombre de lignes archivées.
PREFIXE_ARCHIVE_NBA = 'prive/basket/radar/archive_lignes_'
LIGNES_H = 7
GARDE_LIGNES_H = 8
_PERIODE = re.compile(r'half|quarter|1st|2nd|3rd|4th|first|period|\bq[1-4]\b|\bh[12]\b', re.I)


def stat_du_marche(nom):
    """Nom d'un marché joueur → statistique du radar, ou None."""
    n = str(nom or '').lower()
    if not n or _PERIODE.search(n):
        return None
    trois = bool(re.search(r'3[- ]?p(?:oin)?t|three', n))
    pt, rb, pa = bool(re.search(r'\bpoints?\b|\bpts\b', n)), 'rebound' in n, 'assist' in n
    if trois:
        return 't3_reussis' if not (rb or pa) else None
    if pt and rb and pa:
        return 'pts_reb_pas'
    if pt + rb + pa != 1 or re.search(r'steal|block|turnover|double|triple', n):
        return None
    return 'points' if pt else 'rebonds' if rb else 'passes'


def catalogue_nba(marches):
    """/markets → {marketId: {stat, h (la ligne), issues: {outcomeId: nom}}} des marchés joueurs du radar."""
    out = {}
    for d in _dicts(marches):
        i, n = d.get('marketId'), _nom(d, 'marketName', 'marketNameEn', 'name')
        if i is None or not n or str(i) in out:
            continue
        if d.get('playerProp') is False or (d.get('playerProp') is None and not MARCHE_JOUEUR.search(n)):
            continue
        per = str(d.get('period') or '')
        if per and per.lower() not in ('result', 'fulltime', 'full time', 'match', 'ot', 'overtime') and _PERIODE.search(per + ' ' + re.sub(r'^p(\d)$', r'q\1', per)):
            continue
        st = stat_du_marche(n)
        try:
            h = float(d.get('handicap'))
        except (TypeError, ValueError):
            continue
        if st is None or h <= 0:
            continue
        iss = {str(o.get('outcomeId')): _nom(o, 'outcomeName', 'name') for o in _dicts(d.get('outcomes') or [])
               if o.get('outcomeId') is not None}
        out[str(i)] = {'stat': st, 'h': h, 'issues': iss}
    return out


def _instant(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def nom_simple(n):
    """« Tatum, Jayson » / « Jayson Tatum Jr. » → « jayson tatum »."""
    n = str(n or '').strip()
    if ',' in n:
        a, b = n.split(',', 1)
        n = f'{b} {a}'
    n = unicodedata.normalize('NFD', n).encode('ascii', 'ignore').decode().lower()
    m = [x for x in re.findall(r'[a-z]+', n) if x not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return ' '.join(m)


def noms_du_document(doc, maintenant, h=36):
    """{nom simple: identifiant} des joueurs des matchs NBA à venir du document ; un nom porté par deux joueurs : écarté."""
    vus = defaultdict(set)
    for m in (doc or {}).get('matchs') or []:
        d = _instant(m.get('debut'))
        if m.get('comp') not in (None, 'N', 'nba', 'NBA') or d is None or not (maintenant - dt.timedelta(hours=3) < d <= maintenant + dt.timedelta(hours=h)):
            continue
        for camp in ((m.get('joueurs') or {}).values() if isinstance(m.get('joueurs'), dict) else []):
            for j in camp or []:
                if j.get('id') and j.get('nom'):
                    vus[nom_simple(j['nom'])].add(j['id'])
    return {k: next(iter(v)) for k, v in vus.items() if k and len(v) == 1}


def entrees_reference(data, book=BOOK):
    """Les entrées de la référence dans la réponse /fixtures/odds d'un match."""
    o = ((data or {}).get('odds') or {}).get(book) if isinstance(data, dict) else None
    if isinstance(o, dict):
        return [v for v in o.values() if isinstance(v, dict)]
    return [d for d in _dicts(data) if d.get('bookmaker') == book and d.get('marketId') is not None]


def choisir_lignes(E, cat):
    """{(playerId, stat): (ligne, [prix plus, prix moins])} — la ligne principale, sinon la plus équilibrée."""
    par = defaultdict(lambda: defaultdict(dict))
    principale = set()
    for e in E:
        c = cat.get(str(e.get('marketId')))
        pid = e.get('playerId')
        try:
            prix = float(e.get('price'))
        except (TypeError, ValueError):
            continue
        if not c or not pid or str(pid) == '0' or e.get('active') is False or prix <= 1:
            continue
        nom_issue = str(c['issues'].get(str(e.get('outcomeId'))) or '').lower()
        sens = 'plus' if nom_issue.startswith('over') else 'moins' if nom_issue.startswith('under') else str(e.get('outcomeId'))
        par[(str(pid), c['stat'])][c['h']][sens] = prix
        if e.get('mainLine') is True:
            principale.add((str(pid), c['stat'], c['h']))
    out = {}
    for (pid, st), H in par.items():
        def ecart(h):
            v = list(H[h].values())
            return abs(1 / v[0] - 1 / v[1]) if len(v) == 2 else 9
        cand = [h for h in H if (pid, st, h) in principale] or sorted(H, key=lambda h: (ecart(h), h))
        h = cand[0]
        out[(pid, st)] = (h, [H[h].get('plus'), H[h].get('moins')])
    return out


def cle_doc_nba():
    """La clé du document des prévisions NBA, prise chez le radar qui le lit déjà (lecture seule, jamais écrit ici)."""
    sys.path.insert(0, os.path.join(ICI, '..', 'basket', 'nba'))
    import radar_reperes_nba as RR
    return RR.CLE_DOC


def lignes_nba(cf, api, maintenant, envoyer=envoyer_telegram, journal=print, garde=None):
    config = _lire(cf, CLE_CONFIG)
    if not config or not config.get('sport_id'):
        journal('lignes joueurs NBA : pas de configuration, rien fait')
        return None
    D = _lire(cf, CLE_DEBUTS, {}) or {}
    L = _lire(cf, CLE_LIGNES_NBA, {}) or {}
    meta = L.pop('_meta', {}) or {}
    faits = {f: t for f, t in (meta.get('fixtures') or {}).items() if (_instant(t) or maintenant) > maintenant - dt.timedelta(days=2)}
    L = {k: v for k, v in L.items() if isinstance(v, dict) and (_instant(v.get('debut')) or maintenant) > maintenant - dt.timedelta(hours=GARDE_LIGNES_H)}
    a_faire = sorted(fid for fid, x in (D.get('fixtures') or {}).items() if x.get('comp') == 'nba' and fid not in faits
                     and (_quand(x.get('t')) or maintenant) > maintenant and _quand(x.get('t')) <= maintenant + dt.timedelta(hours=LIGNES_H))
    st_ = {'matchs': len(a_faire), 'requetes': 0, 'lignes': 0, 'non_relies': 0, 'sans_nom': 0, 'echecs': 0}
    if a_faire:
        cat = _lire(cf, CLE_MARCHES_NBA) or {}
        if not cat:
            marches, _s = api('/markets', {'sportId': config['sport_id']})
            st_['requetes'] += 1
            cat = catalogue_nba(marches)
            if cat:
                _ecrire(cf, CLE_MARCHES_NBA, cat)
        noms = _lire(cf, CLE_NOMS_NBA, {}) or {}
        site = noms_du_document(_lire(cf, cle_doc_nba(), {}), maintenant)
        for fid in a_faire:
            if garde is not None and not garde.peut(2):              # 1072 : le poste « basket » du quota commun
                journal(garde.ligne('lignes joueurs NBA'))
                break
            data, s = api('/fixtures/odds', {'fixtureId': fid})
            st_['requetes'] += 1
            if s != 200 or data is None:
                st_['echecs'] += 1
                continue
            E = entrees_reference(data)
            choix = choisir_lignes(E, cat)
            manque = sorted({p for p, _ in choix} - set(noms))
            if manque:
                d2, s2 = api('/players', {'playerIds': ','.join(manque)})
                st_['requetes'] += 1
                for x in _dicts(d2):
                    if x.get('playerId') is not None and _nom(x, 'playerName'):
                        noms[str(x['playerId'])] = _nom(x, 'playerName')
            debut = (D['fixtures'][fid] or {}).get('t')
            archive = []
            for (p, stat), (h, prix) in sorted(choix.items()):
                if p not in noms:
                    st_['sans_nom'] += 1
                    continue
                k = site.get(nom_simple(noms[p]))
                if not k:
                    st_['non_relies'] += 1
                    continue
                e = L.setdefault(k, {})
                if e.get('debut') != debut:
                    e.clear()
                    e['debut'] = debut
                e['fixture'] = fid                                    # 1076 : le match du fournisseur (ligne de fin, CLV)
                e[stat] = h
                e.setdefault('prix', {})[stat] = prix
                st_['lignes'] += 1
                archive.append({'type': 'ligne', 'releve_le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'fixture': fid,
                                'debut': debut, 'joueur': k, 'stat': stat, 'ligne': h, 'prix': prix, 'paquet': 1165})
            if archive:                                               # 1165 : l'archive, jamais modifiée
                try:
                    _ajouter_jsonl(cf, f"{PREFIXE_ARCHIVE_NBA}{str(debut or maintenant.isoformat())[:7]}.jsonl", archive)
                    st_['archivees'] = st_.get('archivees', 0) + len(archive)
                except Exception as x:  # noqa: BLE001 — l'archive ne bloque jamais le relevé ; journal : le type seulement
                    journal(f'lignes joueurs NBA : archive non écrite ({type(x).__name__})')
            faits[fid] = maintenant.strftime('%Y-%m-%dT%H:%M:%SZ')
        _ecrire(cf, CLE_NOMS_NBA, noms)
    L['_meta'] = {'maj': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'fixtures': faits, 'paquet': 1046}
    _ecrire(cf, CLE_LIGNES_NBA, L)
    t = (f"lignes joueurs NBA : {st_['matchs']} match(s) relevé(s), {st_['lignes']} ligne(s) reliée(s), "
         f"{st_['non_relies']} non reliée(s), {st_['sans_nom']} sans nom, {st_['echecs']} échec(s), {st_['requetes']} requête(s), "
         f"{st_.get('archivees', 0)} archivée(s)")
    _resume([t])
    journal(t)
    return st_


# 1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment, qui d'après les stats des joueurs […] détecte » ; la
# CLV est la seule validation) — LA LIGNE DE FIN DES REPÈRES NBA DU RADAR PRIVÉ (CLV des lignes).
# RÈGLE ÉCRITE AVANT LE CODE
#   - Quoi : pour chaque repère NBA figé par le radar (basket/nba/radar_reperes_nba.py) dont le seuil est une VRAIE ligne,
#     la ligne et ses deux prix [plus, moins] AU MOMENT DE LA DÉTECTION sont ceux de prive/basket/radar/lignes.json (un
#     seul relevé par match, celui que le radar a lu) ; la ligne de FIN est relevée ici, au plus près du début du match.
#     Les lignes ne servent qu'à JUGER : jamais à produire un repère (l'algo reste indépendant des prix).
#   - Quand : pendant le mode proche (lancé par le worker à la 35e minute de chaque heure s'il y a un match proche), pour
#     les matchs NBA qui commencent dans plus de FIN_FENETRE_MIN[0] et au plus FIN_FENETRE_MIN[1] minutes et qui ont au
#     moins un repère « ligne » pas encore relevé : UNE requête /fixtures/odds par match (tous les joueurs signalés du
#     match d'un coup), aucune requête /players (noms déjà en cache depuis le relevé lignes_nba), une seule fois par
#     repère. Avec des passages d'heure en heure, chaque match tombe une fois dans la fenêtre d'une heure.
#   - Quota : poste « basket » du quota commun (scripts/quota_oddspapi.py), garde.peut(1) avant chaque requête ; coût ≈ 1
#     requête par match NBA qui a un repère « ligne » : 5 à 8 par soirée de matchs, ≈ 150 à 230 par mois en saison.
#   - Où : prive/basket/radar/clv_AAAA-MM.jsonl, une ligne « ligne_fin » par repère, jamais modifiée : ligne et prix à la
#     détection, ligne principale de fin et ses prix, et les prix de fin À LA LIGNE de la détection quand la référence la
#     propose encore ; joueur plus proposé : ligne de fin vide (« plus proposée »). La CLV elle-même est calculée par
#     basket/radar_joueurs.py (rubrique privée de l'administrateur).
#   - Journal public : des nombres seulement, jamais un nom, une ligne ou un prix.
PREFIXE_CLV_NBA = 'prive/basket/radar/clv_'
FIN_FENETRE_MIN = (15, 75)


def toutes_lignes(E, cat):
    """{(playerId, stat): {ligne: {'plus': prix, 'moins': prix}}} — toutes les lignes de la référence (pour lire le prix
    de fin à la ligne de la détection, même quand la ligne principale a bougé)."""
    par = defaultdict(lambda: defaultdict(dict))
    for e in E:
        c = cat.get(str(e.get('marketId')))
        pid = e.get('playerId')
        try:
            prix = float(e.get('price'))
        except (TypeError, ValueError):
            continue
        if not c or not pid or str(pid) == '0' or e.get('active') is False or prix <= 1:
            continue
        nom_issue = str(c['issues'].get(str(e.get('outcomeId'))) or '').lower()
        sens = 'plus' if nom_issue.startswith('over') else 'moins' if nom_issue.startswith('under') else None
        if sens:
            par[(str(pid), c['stat'])][c['h']][sens] = prix
    return par


def _jsonl(cf, cle):
    """(lignes, etag) d'un journal du coffre ; ([], None) s'il n'existe pas. Illisible : arrêt (jamais écrasé)."""
    g = cf.get_with_etag(cle)
    if not g:
        return [], None
    try:
        return [json.loads(x) for x in g[0].decode('utf-8').splitlines() if x.strip()], g[1]
    except ValueError:
        raise SystemExit('::error::ligne de fin NBA : journal du coffre illisible — rien écrit (jamais écrasé)')


def _ajouter_jsonl(cf, cle, nouvelles):
    """Ajoute des lignes à la fin d'un journal (les lignes existantes restent octet pour octet), sous condition d'ETag."""
    g = cf.get_with_etag(cle)
    avant = g[0] if g else b''
    if avant and not avant.endswith(b'\n'):
        avant += b'\n'
    data = avant + ''.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n' for x in nouvelles).encode('utf-8')
    if g:
        cf.put(cle, data, if_match=g[1], content_type='application/x-ndjson; charset=utf-8')
    else:
        cf.put(cle, data, create_only=True, content_type='application/x-ndjson; charset=utf-8')


def reperes_a_relever(lignes_radar, faits, maintenant, fenetre=FIN_FENETRE_MIN):
    """Les repères « ligne » du radar NBA, pas encore relevés, dont le match commence dans la fenêtre."""
    out = []
    for r in lignes_radar:
        if r.get('type') != 'repere' or r.get('source_seuil') != 'ligne' or r.get('id') in faits or r.get('ligne') is None:
            continue
        d = _instant(r.get('debut'))
        if d is not None and fenetre[0] * 60 < (d - maintenant).total_seconds() <= fenetre[1] * 60:
            out.append(r)
    return out


def lignes_fin_nba(cf, api, maintenant, journal=print, garde=None):
    """Relève la ligne de FIN des repères NBA « ligne » dont le match approche (règle ci-dessus). Rend les compteurs."""
    st_ = {'reperes': 0, 'matchs': 0, 'requetes': 0, 'releves': 0, 'plus_proposes': 0, 'echecs': 0}
    config = _lire(cf, CLE_CONFIG)
    if not config or not config.get('sport_id'):
        journal('ligne de fin NBA : pas de configuration, 0 requête')
        return st_
    cle_doc = cle_doc_nba()                                       # importe aussi le radar (lecture seule)
    import radar_reperes_nba as RR
    _, lignes_radar = RR.lire_journal(cf)
    faits = set()
    for cle, _ in sorted(cf.list(PREFIXE_CLV_NBA)):
        if cle.endswith('.jsonl'):
            L_, _e = _jsonl(cf, cle)
            faits |= {x.get('id') for x in L_ if x.get('type') == 'ligne_fin'}
    R = reperes_a_relever(lignes_radar, faits, maintenant)
    st_['reperes'] = len(R)
    if not R:
        journal('ligne de fin NBA : aucun repère à relever, 0 requête')
        return st_
    L = _lire(cf, CLE_LIGNES_NBA, {}) or {}
    meta = L.get('_meta') or {}
    D = (_lire(cf, CLE_DEBUTS, {}) or {}).get('fixtures') or {}
    cat = _lire(cf, CLE_MARCHES_NBA) or {}
    noms = _lire(cf, CLE_NOMS_NBA, {}) or {}
    if not cat:
        journal('ligne de fin NBA : catalogue des marchés absent, 0 requête')
        return st_

    def fixtures_de(r):
        e = L.get(r['joueur']) or {}
        d = _instant(r.get('debut'))
        de = _instant(e.get('debut'))
        if e.get('fixture') and d is not None and de is not None and abs((de - d).total_seconds()) <= 3 * 3600:
            return [str(e['fixture'])]
        return sorted(f for f, x in D.items() if x.get('comp') == 'nba' and d is not None and _quand(x.get('t'))
                      and abs((_quand(x.get('t')) - d).total_seconds()) <= 600)
    voulus = sorted({f for r in R for f in fixtures_de(r)})
    st_['matchs'] = len(voulus)
    site = noms_du_document(_lire(cf, cle_doc, {}), maintenant)
    resultats = {}
    for fid in voulus:
        if garde is not None and not garde.peut(1):                # le poste « basket » du quota commun
            journal(garde.ligne('ligne de fin NBA'))
            break
        data, s = api('/fixtures/odds', {'fixtureId': fid})
        st_['requetes'] += 1
        if s != 200 or data is None:
            st_['echecs'] += 1
            continue
        E = entrees_reference(data)
        principal, toutes = choisir_lignes(E, cat), toutes_lignes(E, cat)
        par_doc = {}
        for p in {p for p, _ in principal} | {p for p, _ in toutes}:
            k = site.get(nom_simple(noms.get(p))) if noms.get(p) else None
            if k:
                par_doc[k] = p
        resultats[fid] = (principal, toutes, par_doc)
    quand = maintenant.strftime('%Y-%m-%dT%H:%M:%SZ')
    ajouts = {}
    for r in R:
        fids = [f for f in fixtures_de(r) if f in resultats]
        if not fids:
            continue                                               # match pas relevé (quota, échec) : rien d'écrit
        stat, h_det = r['stat'], float(r['ligne'])
        p = fid = None
        for f in fids:
            if r['joueur'] in resultats[f][2]:
                fid, p = f, resultats[f][2][r['joueur']]
                break
        principal, toutes, _ = resultats[fid or fids[0]]
        h_fin, prix_fin = principal.get((p, stat), (None, None)) if p else (None, None)
        alt = (toutes.get((p, stat)) or {}).get(h_det) if p else None
        e = L.get(r['joueur']) or {}
        prix_det = (e.get('prix') or {}).get(stat) if e.get(stat) == h_det else None
        x = {'type': 'ligne_fin', 'id': r['id'], 'releve_le': quand, 'match': r.get('match'), 'debut': r.get('debut'),
             'joueur': r['joueur'], 'stat': stat, 'sens': r['sens'], 'fige_le': r.get('fige_le'),
             'ligne_det': h_det, 'prix_det': prix_det, 'releve_det_le': (meta.get('fixtures') or {}).get(fid or fids[0]),
             'ligne_fin': h_fin, 'prix_fin': prix_fin,
             'prix_fin_ligne_det': [alt.get('plus'), alt.get('moins')] if alt else None, 'paquet': 1076}
        if h_fin is None:
            x['raison'] = 'plus proposée'
            st_['plus_proposes'] += 1
        else:
            st_['releves'] += 1
        ajouts.setdefault(f"{PREFIXE_CLV_NBA}{str(r.get('jour') or quand)[:7]}.jsonl", []).append(x)
    for cle, nouvelles in sorted(ajouts.items()):
        _ajouter_jsonl(cf, cle, nouvelles)
    t = (f"ligne de fin NBA : {st_['reperes']} repère(s) à relever, {st_['matchs']} match(s), {st_['releves']} relevé(s), "
         f"{st_['plus_proposes']} plus proposé(s), {st_['echecs']} échec(s), {st_['requetes']} requête(s)")
    _resume([t])
    journal(t)
    return st_


def programme(cf, api, maintenant, journal=print):
    config = _lire(cf, CLE_CONFIG)
    if not config:
        journal('cotes basket : pas de config (lance la sonde), rien à faire')
        return 'sans_config'
    fixtures = []
    connus = {x.get('comp') for x in ((_lire(cf, CLE_DEBUTS, {}) or {}).get('fixtures') or {}).values()
              if (_quand(x.get('t')) or maintenant) > maintenant}
    for c, tid in (config.get('tournois') or {}).items():
        F, st = demander(cf, api, config, {'tournamentId': tid}, maintenant, c in connus, journal)   # 984
        journal(f'cotes basket : {c} → {len(F)} matchs (statut {st})')
        fixtures += F
    return _ranger(cf, config, fixtures, maintenant, journal, avec_debuts=True)


# 1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») — le mode suivi (règle dans l'en-tête du fichier)
def reserve(environ=None):
    """La réserve de quota du suivi : COTES_BASKET_RESERVE (un entier positif), sinon RESERVE_DEFAUT."""
    try:
        v = int(str((os.environ if environ is None else environ).get('COTES_BASKET_RESERVE', '')).strip())
        return v if v >= 0 else RESERVE_DEFAUT
    except ValueError:
        return RESERVE_DEFAUT


def quota_garde(cf, maintenant):
    """Le quota restant gardé au coffre s'il vaut encore (même période, relevé récent), sinon None."""
    q = _lire(cf, CLE_QUOTA, {}) or {}
    le, r = _quand(q.get('le')), q.get('remaining')
    if not isinstance(r, int) or isinstance(r, bool) or le is None or le > maintenant:
        return None
    s = q.get('reset_s')
    if isinstance(s, int) and not isinstance(s, bool) and s >= 0:
        return r if maintenant < le + dt.timedelta(seconds=s) else None      # le quota s'est renouvelé depuis
    return r if maintenant - le <= dt.timedelta(hours=QUOTA_PERIME_H) else None


def garder_quota(cf, q, maintenant):
    """Range au coffre le dernier quota lu dans les en-têtes (rien si aucun n'a été lu). Jamais bloquant.
    1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») : ce fichier est devenu la mémoire du quota COMMUN
    (scripts/quota_oddspapi.py) : les quatre champs d'avant sont réécrits, les autres (comptes par poste, fin de
    période…) sont gardés tels quels."""
    r = (q or {}).get('remaining')
    if not isinstance(r, int) or isinstance(r, bool):
        return False
    try:
        doc = _lire(cf, CLE_QUOTA, {}) or {}
        doc = dict(doc) if isinstance(doc, dict) else {}
        doc.update({'remaining': r, 'limit': q.get('limit'), 'reset_s': q.get('reset_s'),
                    'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ')})
        _ecrire(cf, CLE_QUOTA, doc)
        return True
    except Exception:  # noqa: BLE001
        return False


def competitions_proches(D, maintenant, heures=SUIVI_H):
    """Les compétitions qui ont un match dans les `heures` prochaines heures, d'après debuts.json (dans l'ordre fixe)."""
    vus = set()
    for x in ((D or {}).get('fixtures') or {}).values():
        q = _quand((x or {}).get('t'))
        if q and maintenant < q <= maintenant + dt.timedelta(hours=heures):
            vus.add(x.get('comp'))
    return [c for c in COMPETITIONS if c in vus]


def suivi(cf, api, maintenant, journal=print, quota=None, environ=None, garde=None):
    """Le mode suivi. quota() → le quota restant lu dans les en-têtes de la dernière réponse (None s'il n'est pas connu).
    Rend 'sans_config', 'rien' (aucun match dans les 24 h), 'reserve' (rien demandé), sinon 'ok'."""
    config = _lire(cf, CLE_CONFIG)
    if not config:
        journal('cotes basket (suivi) : pas de config, rien à faire')
        return 'sans_config'
    comps = [c for c in competitions_proches(_lire(cf, CLE_DEBUTS, {}), maintenant) if (config.get('tournois') or {}).get(c) is not None]
    if not comps:
        journal(f'cotes basket (suivi) : aucune compétition avec un match dans les {SUIVI_H} h, 0 requête')
        return 'rien'
    mini, reste = reserve(environ), quota_garde(cf, maintenant)
    fixtures, faites = [], 0
    for c in comps:
        if reste is not None and reste < mini:
            journal(f'::warning::cotes basket (suivi) : quota restant {reste} sous la réserve de {mini}, arrêt après {faites} compétition(s)')
            break
        if garde is not None and not garde.peut(1):                 # 1072 : le poste « basket » du quota commun
            journal(garde.ligne(f'cotes basket (suivi), après {faites} compétition(s)'))
            break
        F, st = demander(cf, api, config, {'tournamentId': config['tournois'][c]}, maintenant, True, journal)
        faites += 1
        journal(f'cotes basket (suivi) : {c} → {len(F)} matchs (statut {st})')
        fixtures += F
        r = quota() if quota else None
        if isinstance(r, int) and not isinstance(r, bool):
            reste = r
    if not faites:
        return 'reserve'
    return _ranger(cf, config, fixtures, maintenant, journal, avec_debuts=True)


def avant(cf, api, maintenant, journal=print):
    config = _lire(cf, CLE_CONFIG)
    if not config:
        journal('cotes basket : pas de config, rien à faire')
        return 'sans_config'
    D = _lire(cf, CLE_DEBUTS, {})
    ids = a_capturer(D, maintenant)
    if not ids:
        journal('cotes basket : aucun match dans les 30 minutes')
        return 'rien'
    F, st = demander(cf, api, config, {'fixtureIds': ','.join(ids)}, maintenant, True, journal)   # 984
    journal(f'cotes basket : {len(ids)} matchs à clôturer (statut {st})')
    return _ranger(cf, config, F, maintenant, journal, avec_debuts=False)


# 1055 (17/12/2026, Lucas : « oui, fais pareil » — plus de points sur la courbe du prix, et lancés à l'heure) : le mode
# PROCHE, lancé par le worker chaque heure quand un match commence dans les PROCHE_H heures : UNE requête par passage
# (les identifiants des matchs proches, quelle que soit la compétition, comme le mode avant), sous le même garde-fou
# de quota que le suivi. Environ 4 à 8 requêtes les soirs de match, ≈ 150 à 200 par mois.
PROCHE_H = 4


def a_suivre_proche(D, maintenant, h=PROCHE_H):
    """Identifiants des matchs qui commencent dans plus de 20 minutes (le mode avant prend la suite) et moins de h heures."""
    out = []
    for fid, x in ((D or {}).get('fixtures') or {}).items():
        q = _quand(x.get('t'))
        if q and maintenant + dt.timedelta(minutes=20) < q <= maintenant + dt.timedelta(hours=h):
            out.append(fid)
    return sorted(out)


def proche(cf, api, maintenant, journal=print, environ=None):
    config = _lire(cf, CLE_CONFIG)
    if not config:
        journal('cotes basket (proche) : pas de config, rien à faire')
        return 'sans_config'
    ids = a_suivre_proche(_lire(cf, CLE_DEBUTS, {}), maintenant)
    if not ids:
        journal(f'cotes basket (proche) : aucun match dans les {PROCHE_H} h, 0 requête')
        return 'rien'
    mini, reste = reserve(environ), quota_garde(cf, maintenant)
    if reste is not None and reste < mini:
        journal(f'::warning::cotes basket (proche) : quota restant {reste} sous la réserve de {mini}, rien demandé')
        return 'reserve'
    F, st = demander(cf, api, config, {'fixtureIds': ','.join(ids)}, maintenant, True, journal)
    journal(f'cotes basket (proche) : {len(ids)} matchs à moins de {PROCHE_H} h (statut {st})')
    return _ranger(cf, config, F, maintenant, journal, avec_debuts=False)


def _ranger(cf, config, fixtures, maintenant, journal, avec_debuts):
    mois_vus = sorted({_iso(f.get('startTime'))[:7] for f in fixtures if f.get('startTime')} - {''})
    mois = {m: _lire(cf, f'{PREFIXE}{m}.json', {}) or {} for m in mois_vus}
    n = enregistrer(mois, fixtures, config, maintenant)
    for m, M in mois.items():
        if M:
            _ecrire(cf, f'{PREFIXE}{m}.json', M)
    if avec_debuts:
        _ecrire(cf, CLE_DEBUTS, debuts(fixtures, config, maintenant, _lire(cf, CLE_DEBUTS, {})))
    journal(f'cotes basket : {n} points ajoutés')
    return 'ok'


def main(argv):
    mode = (argv[1] if len(argv) > 1 else 'programme').strip() or 'programme'
    import r2_io
    cf = r2_io.client(quiet=True)
    if cf is None:
        print('::warning::cotes basket : coffre R2 indisponible, rien fait')
        return 0
    import oddspapi_v5 as ov
    os.environ.setdefault('ODDS_RETRIES', '1')
    if not ov.KEY:
        print('::warning::cotes basket : clé du fournisseur absente, rien fait')
        return 0
    api = lambda chemin, params: ov.api_get(chemin, params)
    maintenant = dt.datetime.now(dt.timezone.utc)
    # 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») — le quota commun (scripts/quota_oddspapi.py), poste
    # « basket » (rang 3, 1 500 requêtes par mois) : toutes les requêtes du basket y comptent ; les modes de collecte
    # s'arrêtent proprement (0 requête) quand la part est épuisée ou que le restant est gardé pour les postes plus
    # prioritaires (clôtures et courbes du tennis, prix direct du tennis). Les sondes à la main ne sont pas bloquées.
    # Sans mémoire commune : rien ne change (la réserve COTES_BASKET_RESERVE d'avant reste en place).
    import quota_oddspapi as Q
    garde = Q.garde('basket', ov=ov, cf=cf)
    if not mode.startswith('sonde') and not garde.peut(1):
        print(garde.ligne(f'cotes basket ({mode})'))
        print(f"cotes basket : {ov.REQUETES_RESEAU} requête(s)")
        return 0
    if mode == 'suivi':                                         # 1051 : plus de points sur la courbe, sous garde-fou de quota
        suivi(cf, api, maintenant, quota=lambda: (ov.QUOTA or {}).get('remaining'), garde=garde)
    elif mode == 'lignes_nba':                                  # 1072 : la garde suit chaque match (1 à 2 requêtes chacun)
        lignes_nba(cf, api, maintenant, garde=garde)
    else:
        {'sonde': sonde, 'avant': avant, 'sonde_joueurs': sonde_joueurs, 'sonde_joueurs2': sonde_joueurs2, 'sonde_joueurs3': sonde_joueurs3, 'sonde_joueurs4': sonde_joueurs4, 'lignes_nba': lignes_nba, 'proche': proche}.get(mode, programme)(cf, api, maintenant)   # 933 ; 1038 ; 1042 ; 1043 ; 1046 ; 1055
    if mode == 'proche':                                        # 1076 : la ligne de fin des repères NBA « ligne » (CLV)
        try:
            lignes_fin_nba(cf, api, maintenant, garde=garde)
        except (Exception, SystemExit) as x:  # noqa: BLE001 — jamais bloquant ; journal public : le type de l'erreur seulement
            print(f'::warning::ligne de fin NBA : erreur {type(x).__name__}')
    q = ov.QUOTA or {}
    garder_quota(cf, q, maintenant)                             # 1051 : le garde-fou du suivi lit ce relevé au passage suivant
    print(f"cotes basket : {ov.REQUETES_RESEAU} requête(s) ; quota restant {q.get('remaining', '?')}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
