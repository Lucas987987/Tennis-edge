#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cotes_selection.py — LE RELEVÉ DES PRIX AU MOMENT DE LA SÉLECTION PRIVÉE (paquet 1056, 17/12/2026).

1056 (17/12/2026, Lucas : « On doit garder toutes les informations que l'on relève sur les côtes..ça peut toujours servir.
Fais les 3 points et je voudrais la possibilité de faire une image de chaque catégorie également »).

Pourquoi : la sélection privée « Confiance du jour » (simulateur/selection_du_jour.py) affiche, pour la Victoire, le prix
Pinnacle relevé par capture_closing.py ; les totaux de jeux et d'aces ne sont relevés que LA NUIT, après le début des
matchs (fetch_book_curves.py → parts/hist_derives_*). Ce script relève, le jour même et juste après que la sélection est
figée, TOUT ce que la source rend pour les matchs de la sélection.

RÈGLE ÉCRITE AVANT LE CODE
  - Quoi : les matchs de la sélection FIGÉE du jour (prive/selection/AAAA-MM-JJ.json, toutes rubriques, jambes du
    combiné comprises), pas encore commencés. Rien n'est demandé tant que la sélection n'est pas figée (avant 8 h).
  - Correspondance avec la source : l'identifiant du match (fixture) est cherché dans matches_oddspapi.json par l'uid
    des pronostics (« AAAA-MM-JJ_<slug home>_<slug away> », calculé comme simulateur/pronostics_du_jour.py), puis par
    les noms (mots triés, insensibles à l'ordre des joueurs) à moins de 18 h, puis de même dans closing_lines.json
    (champ fixture_id). Sans correspondance : rien n'est demandé (nouvel essai gratuit au passage suivant).
  - Combien : UNE requête /fixtures/odds/main par lot de 40 matchs (une sélection en compte au plus une douzaine : une
    seule requête), pour Pinnacle et les books déjà suivis. Si la liste élargie ne rend rien, UNE seconde requête avec
    la liste sûre (oddspapi_v5.DEFAULT_BOOKS). Un match demandé n'est JAMAIS redemandé le même jour (servi ou non) ;
    seul un match nouveau dans la sélection (ou qui vient de trouver sa correspondance) l'est. Exception : si la source
    ne répond pas du tout (panne, réponse illisible), le lot est retenté aux passages suivants, ECHECS_MAX fois par jour
    au plus.
    COÛT : 1 requête par jour (2 au pire), ≈ 30 à 60 par mois ; 6 au plus un jour de panne de la source.
  - Garde-fou de quota (clé partagée tennis/basket) : le dernier quota restant connu (au coffre : celui du suivi basket,
    prive/basket/cotes/quota.json, et celui de ce relevé, prive/selection/cotes/quota.json — le plus récent encore
    valable) ; sous la réserve (COTES_SELECTION_RESERVE, 1 500 par défaut, comme le basket), RIEN n'est demandé.
  - Rangement : TOUT ce qui revient (tous marchés, tous books) au coffre PRIVÉ, prive/selection/cotes/AAAA-MM-JJ.json ;
    clé de marché comme scripts/marches_derives.cle_marche (mêmes clés que parts/hist_derives_*), issue, prix, ligne
    principale (mainLine), heure du relevé. Jamais dans le dépôt.
  - Journal public (GitHub Actions) : des COMPTES seulement — aucun prix, aucun nom de book, aucun nom de joueur. Le
    workflow le lance en plus sous scripts/discret.py.
Usage : python scripts/cotes_selection.py [racine] [--drapeau FICHIER]
  --drapeau : FICHIER est créé si de nouveaux prix ont été rangés (le workflow régénère alors la vue privée).
"""
import datetime as dt
import json
import os
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

PAQUET = 1056
PARIS = ZoneInfo('Europe/Paris')
PREFIXE_SEL = 'prive/selection/'
PREFIXE = 'prive/selection/cotes/'
CLE_QUOTA = PREFIXE + 'quota.json'
CLE_QUOTA_BASKET = 'prive/basket/cotes/quota.json'     # le suivi basket garde le quota de la MÊME clé d'API
BOOKS = os.environ.get('COTES_SELECTION_BOOKS') or 'pinnacle,unibet,bwin,betsson,winamax.fr,unibet.fr,bet365.fr,pmu'
LOT = 40
RESERVE_DEFAUT = 1500
QUOTA_PERIME_H = 12
ECART_H = 18
RUBRIQUES = ('victoire', 'jeux', 'aces', 'variante')
ECHECS_MAX = 3              # essais par jour quand la source ne répond pas du tout (jamais quand elle répond, même vide)


# ------------------------------------------------------------------------------------------------ petits outils
def _utc(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _iso(d):
    return d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def slug(s):
    """Comme simulateur/nos_resultats.slug et fetch_book_curves._norm (mêmes uid partout)."""
    s = unicodedata.normalize('NFD', str(s or '').lower().strip())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '_', s).strip('_')


def cle_noms(nom):
    """Mots du nom, sans accents, triés : insensible à l'ordre des mots (comme simulateur/elo.cle)."""
    s = unicodedata.normalize('NFKD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    return ''.join(sorted(m for m in re.split(r'[^a-z]+', s) if m))


def uid_de(debut_utc, home, away):
    return f"{debut_utc.date().isoformat()}_{slug(home)}_{slug(away)}"


def _lire(r2, cle, defaut=None):
    try:
        b = r2.get(cle)
        return json.loads(b) if b else defaut
    except Exception:  # noqa: BLE001 — un objet illisible vaut un objet absent
        return defaut


def _ecrire(r2, cle, obj):
    r2.put(cle, json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode(), content_type='application/json')


# ------------------------------------------------------------------------------------------------ la sélection
def matchs_de_la_selection(sel):
    """{uid: {'uid', 'home', 'away', 'debut'}} : tous les matchs de la sélection figée (jambes du combiné comprises)."""
    out = {}
    L = [x for r in RUBRIQUES for x in (sel or {}).get(r) or []]
    L += ((sel or {}).get('combine') or {}).get('jambes') or []
    for x in L:
        if isinstance(x, dict) and x.get('uid') and x.get('home') and x.get('away') and x['uid'] not in out:
            out[x['uid']] = {'uid': x['uid'], 'home': x['home'], 'away': x['away'], 'debut': x.get('debut')}
    return out


# ------------------------------------------------------------------------------------------------ correspondance
class Correspondance:
    """Retrouve l'identifiant du match chez la source : matches_oddspapi.json puis closing_lines.json."""

    def __init__(self, matches=None, closing=None):
        self.par_uid, self.par_noms = {}, []
        L = matches if isinstance(matches, list) else list((matches or {}).values())
        sources = [('matches', m.get('id'), m.get('commence_time'), m.get('home_team'), m.get('away_team'))
                   for m in L if isinstance(m, dict)]
        sources += [('closing', v.get('fixture_id') or v.get('id'), v.get('commence_time') or v.get('date'),
                     v.get('home'), v.get('away')) for v in (closing or {}).values() if isinstance(v, dict)]
        for src, fid, ct, h, a in sources:
            d = _utc(ct)
            if not fid or not h or not a or d is None:
                continue
            self.par_uid.setdefault(uid_de(d, h, a), (str(fid), False, 'uid', src))
            self.par_noms.append((d, cle_noms(h), cle_noms(a), str(fid), src))

    def trouver(self, m):
        """(fixture_id, inverse, 'uid' | 'noms') ou None. inverse : le « home » de la source est l'« away » du match."""
        x = self.par_uid.get(m['uid'])
        if x:
            return x[0], x[1], x[2]
        d = _utc(m.get('debut'))
        h, a = cle_noms(m['home']), cle_noms(m['away'])
        best = None
        for t, sh, sa, fid, _ in self.par_noms:
            if {sh, sa} != {h, a} or h == a:
                continue
            ecart = abs((t - d).total_seconds()) if d else 0
            if d is not None and ecart > ECART_H * 3600:
                continue
            if best is None or ecart < best[0]:
                best = (ecart, fid, sh != h)
        return (best[1], best[2], 'noms') if best else None


# ------------------------------------------------------------------------------------------------ rangement compact
def _cotes_book(fx, book):
    o = ((fx or {}).get('odds') or {}).get(book) or {}
    return [v for v in (o.values() if isinstance(o, dict) else o) if isinstance(v, dict)]


def compacter(fx, table):
    """{book: {clé de marché: {issue: {'prix', 'principale'?, 'actif'?, 'autres'?}}}} — TOUT ce que la source rend."""
    import marches_derives as MD
    out = {}
    for book in sorted(((fx or {}).get('odds') or {}).keys()):
        B, source = {}, {}
        for v in _cotes_book(fx, book):
            if v.get('marketId') is None or v.get('price') in (None, ''):
                continue
            try:
                prix = float(v['price'])
            except (TypeError, ValueError):
                continue
            cle, issue = MD.cle_marche(table, v.get('marketId'), v.get('outcomeId'))
            mid = str(v.get('marketId'))
            if source.get((cle, issue), mid) != mid:          # même clé, même issue, autre marché : gardé à part
                cle = f"{cle}~{mid}"
            source[(cle, issue)] = mid
            e = {'prix': prix}
            if isinstance(v.get('mainLine'), bool):
                e['principale'] = v['mainLine']
            if v.get('active') is False or v.get('marketActive') is False:
                e['actif'] = False
            vieux = B.setdefault(cle, {}).get(issue)
            if vieux is None:
                B[cle][issue] = e
            elif vieux['prix'] != prix:                       # deux prix pour la même issue : aucun n'est jeté
                vieux.setdefault('autres', [])
                if prix not in vieux['autres']:
                    vieux['autres'].append(prix)
        if B:
            out[book] = B
    return out


def _fixtures(data):
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        return [x for x in data.get('fixtures') or [] if isinstance(x, dict)]
    return []


# ------------------------------------------------------------------------------------------------ quota
def reserve(environ=None):
    """La réserve : COTES_SELECTION_RESERVE (entier positif ou nul), sinon RESERVE_DEFAUT."""
    try:
        v = int(str((os.environ if environ is None else environ).get('COTES_SELECTION_RESERVE', '')).strip())
        return v if v >= 0 else RESERVE_DEFAUT
    except ValueError:
        return RESERVE_DEFAUT


def _valable(q, maintenant):
    """(heure, restant) d'un quota gardé s'il vaut encore (même règle que scripts/cotes_basket.quota_garde), sinon None."""
    q = q or {}
    le, r = _utc(q.get('le')), q.get('remaining')
    if not isinstance(r, int) or isinstance(r, bool) or le is None or le > maintenant:
        return None
    s = q.get('reset_s')
    if isinstance(s, int) and not isinstance(s, bool) and s >= 0:
        return (le, r) if maintenant < le + dt.timedelta(seconds=s) else None
    return (le, r) if maintenant - le <= dt.timedelta(hours=QUOTA_PERIME_H) else None


def quota_connu(r2, maintenant):
    """Le quota restant le plus récent encore valable (relevé basket ou celui-ci), sinon None."""
    v = [x for x in (_valable(_lire(r2, CLE_QUOTA_BASKET, {}), maintenant), _valable(_lire(r2, CLE_QUOTA, {}), maintenant))
         if x]
    return max(v)[1] if v else None


def garder_quota(r2, q, maintenant):
    r = (q or {}).get('remaining')
    if not isinstance(r, int) or isinstance(r, bool):
        return False
    try:
        _ecrire(r2, CLE_QUOTA, {'remaining': r, 'limit': q.get('limit'), 'reset_s': q.get('reset_s'), 'le': _iso(maintenant)})
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------------------------------------ le relevé
def _api_par_defaut(chemin, params):
    import oddspapi_v5 as ov
    return ov.api_get(chemin, params)


def _quota_par_defaut():
    import oddspapi_v5 as ov
    return dict(ov.QUOTA)


def relever(r2, maintenant, matches=None, closing=None, table=None, api=None, quota=None, journal=print, environ=None,
            books=BOOKS, books_surs=None, garde=None):
    """Le relevé du jour. Rend (statut, nouveaux) — statut : 'sans_selection', 'rien', 'reserve', 'ok' ; nouveaux : nombre
    de matchs dont les prix viennent d'être rangés. Journal : des comptes seulement."""
    jour = maintenant.astimezone(PARIS).date().isoformat()
    sel = _lire(r2, PREFIXE_SEL + jour + '.json')
    if not isinstance(sel, dict):
        journal('relevé de la sélection : pas de sélection figée aujourd\'hui, 0 requête')
        return 'sans_selection', 0
    cle_doc = PREFIXE + jour + '.json'
    doc = _lire(r2, cle_doc, None) or {}
    doc.setdefault('jour', jour)
    doc.setdefault('paquet', PAQUET)
    doc['selection_genere_le'] = sel.get('genere_le')
    for k in ('matchs', 'sans_fixture', 'non_servis'):
        doc.setdefault(k, {})
    doc.setdefault('traites', [])
    doc.setdefault('releves', [])
    M = matchs_de_la_selection(sel)
    traites = set(doc['traites'])
    a_faire, commences = [], 0
    for uid, m in M.items():
        if uid in traites:
            continue
        d = _utc(m.get('debut'))
        if d is not None and d <= maintenant:
            commences += 1                       # commencé : le prix d'avant-match n'est plus là (jamais un prix en direct)
            continue
        a_faire.append(m)
    if not a_faire:
        journal(f'relevé de la sélection : {len(M)} match(s), déjà relevé(s) ou commencé(s) ({commences}), 0 requête')
        return 'rien', 0
    C = Correspondance(matches, closing)
    lies, sans = [], 0
    for m in a_faire:
        t = C.trouver(m)
        if t is None:
            doc['sans_fixture'][m['uid']] = _iso(maintenant)
            sans += 1
        else:
            lies.append((m, t))
    if not lies:
        _ecrire(r2, cle_doc, doc)
        journal(f'relevé de la sélection : {sans} match(s) sans correspondance chez la source, 0 requête')
        return 'rien', 0
    mini, reste = reserve(environ), quota_connu(r2, maintenant)
    if reste is not None and reste < mini:
        doc['reserve'] = {'le': _iso(maintenant), 'restant': reste, 'reserve': mini}
        _ecrire(r2, cle_doc, doc)
        journal(f'::warning::relevé de la sélection : quota restant {reste} sous la réserve de {mini}, 0 requête')
        return 'reserve', 0
    # 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») : en plus de la réserve d'avant, le poste « selection »
    # du quota commun (scripts/quota_oddspapi.py ; garde fournie par main). Refus : 0 requête, nouvel essai plus tard.
    if garde is not None and not garde.peut(1):
        doc['reserve'] = {'le': _iso(maintenant), 'quota_commun': garde.raison}
        _ecrire(r2, cle_doc, doc)
        journal(garde.ligne('relevé de la sélection'))
        return 'quota', 0
    api = api or _api_par_defaut
    quota = quota or _quota_par_defaut
    if books_surs is None:
        try:
            import oddspapi_v5 as ov
            books_surs = ov.DEFAULT_BOOKS
        except Exception:  # noqa: BLE001
            books_surs = 'pinnacle,unibet,bwin,betsson'
    if table is None:
        import marches_derives as MD
        table = MD.charger_table()                # jamais de requête ici : la table est gardée au dépôt
    requetes, par_id, demandes, pannes = 0, {}, set(), 0
    fids = list(dict.fromkeys(t[0] for _, t in lies))
    for i in range(0, len(fids), LOT):
        lot = fids[i:i + LOT]
        data, _ = api('/fixtures/odds/main', {'fixtureIds': ','.join(lot), 'bookmakers': books})
        requetes += 1
        repondu = data is not None
        F = _fixtures(data)
        if not F and books != books_surs:          # liste élargie refusée : une seule autre requête, liste sûre
            data, _ = api('/fixtures/odds/main', {'fixtureIds': ','.join(lot), 'bookmakers': books_surs})
            requetes += 1
            repondu = repondu or data is not None
            F = _fixtures(data)
        if not repondu and int(doc.get('echecs') or 0) + 1 < ECHECS_MAX:
            pannes += 1                            # la source n'a pas répondu : ce lot sera retenté (borné)
        else:
            demandes.update(lot)
        for fx in F:
            if fx.get('fixtureId') is not None:
                par_id[str(fx['fixtureId'])] = fx
        q = quota() or {}
        r = q.get('remaining')
        if isinstance(r, int) and not isinstance(r, bool) and r < mini:
            journal(f'::warning::relevé de la sélection : quota restant {r} sous la réserve de {mini}, arrêt')
            break
    le = _iso(maintenant)
    nouveaux, non_servis = 0, 0
    for m, (fid, inverse, comment) in lies:
        if fid not in demandes:
            continue                              # lot pas demandé (arrêt sur la réserve) : nouvel essai plus tard
        doc['traites'].append(m['uid'])
        doc['sans_fixture'].pop(m['uid'], None)
        cotes = compacter(par_id.get(fid), table)
        if not cotes:
            doc['non_servis'][m['uid']] = le
            non_servis += 1
            continue
        doc['matchs'][m['uid']] = {'fixture_id': fid, 'correspondance': comment, 'inverse': inverse,
                                   'home': m['home'], 'away': m['away'], 'debut': m.get('debut'), 'releve_le': le,
                                   'cotes': cotes}
        nouveaux += 1
    if pannes:
        doc['echecs'] = int(doc.get('echecs') or 0) + 1
    doc['releves'].append({'le': le, 'requetes': requetes, 'matchs': nouveaux, 'non_servis': non_servis,
                           'sans_fixture': sans, 'sans_reponse': pannes})
    garder_quota(r2, quota() or {}, maintenant)
    _ecrire(r2, cle_doc, doc)
    journal(f'relevé de la sélection : {nouveaux} match(s) relevé(s), {non_servis} non servi(s), {sans} sans '
            f'correspondance, {commences} déjà commencé(s), {requetes} requête(s)'
            + (f', source muette ({pannes} lot(s), nouvel essai plus tard)' if pannes else ''))
    return 'ok', nouveaux


# ------------------------------------------------------------------------------------------------ lancement
def _json(chemin, defaut):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    drapeau = None
    if '--drapeau' in argv:
        i = argv.index('--drapeau')
        drapeau = argv[i + 1] if i + 1 < len(argv) else None
        args = [a for a in args if a != drapeau]
    racine = args[0] if args else os.path.join(ICI, '..')
    if not os.environ.get('RAPIDAPI_KEY'):
        print('relevé de la sélection : clé d\'API absente, 0 requête')
        return 0
    try:
        import r2_io
        r2 = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        r2 = None
    if r2 is None:
        print('::warning::relevé de la sélection : coffre indisponible, 0 requête')
        return 0
    import marches_derives as MD
    import oddspapi_v5 as ov
    import quota_oddspapi as Q                     # 1072 : le quota commun (poste « selection »)
    statut, nouveaux = relever(r2, dt.datetime.now(dt.timezone.utc),
                               matches=_json(os.path.join(racine, 'matches_oddspapi.json'), []),
                               closing=_json(os.path.join(racine, 'closing_lines.json'), {}),
                               table=MD.charger_table(os.path.join(racine, 'marches_oddspapi.json')),
                               garde=Q.garde('selection', ov=ov, cf=r2))
    if drapeau and nouveaux:
        with open(drapeau, 'w', encoding='utf-8') as f:
            f.write(str(nouveaux))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except Exception as e:  # noqa: BLE001 — jamais bloquant, et rien de privé dans le journal
        print(f'::warning::relevé de la sélection impossible ({type(e).__name__})')
        sys.exit(0)
