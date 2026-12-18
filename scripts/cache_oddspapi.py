#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cache_oddspapi.py — LE CACHE COMMUN DES RÉPONSES DU FOURNISSEUR DE PRIX. Paquet 1074 (18/12/2026, Lucas : « Oui je veux
bien que tu enlèves les doubles »).

LES DEUX DOUBLES (relevés par le paquet 1072, vérifiés dans le code et sur les données avant d'écrire ce module)
  1. /fixtures/odds/historical?fixtureId=<match>&bookmaker=pinnacle — la MÊME requête (même chemin, mêmes paramètres)
     est faite par scripts/fetch_clv.py (courbe complète de la référence, 4 passages par jour, poste tennis_clv) et par
     scripts/fetch_book_curves.py (courbes des books, 23 h 45, poste tennis_courbes, book « pinnacle »). fetch_clv n'en
     garde que le vainqueur (121/122) ; fetch_book_curves garde tout (limites, sets, marchés dérivés).
  2. /fixtures/settlement?fixtureId=<match> — la MÊME requête est faite par scripts/fetch_results_settlement.py
     (16 h et 22 h 30) et par scripts/fetch_set_results.py (steam_pipeline, 00 h 15), poste tennis_resultats ; les deux
     lisent la réponse avec la même fonction (oddspapi_v5.reglement_depuis, ex-settlement_result).

CE QUE DIT LA MESURE (courbes de la référence relevées par les deux scripts, novembre-décembre 2026, 1 412 matchs) :
la réponse historique n'est PAS figée dans le temps — le fournisseur éclaircit après coup les points d'avant-match
(une seconde demande, quelques heures plus tard, en a moins dans 47 % des matchs ; l'ouverture et la dernière valeur
avant le début sont les mêmes dans 99,9 % des cas) et la partie après le début s'allonge jusqu'à la fin du match. D'où
les règles ci-dessous : resservir une réponse ne retire rien à celui qui la relit à condition qu'elle soit FINALE.

RÈGLE ÉCRITE AVANT LE CODE
  1. Clés, au coffre R2 privé, jamais dans le dépôt public :
        prive/oddspapi/cache/historique/<book>/<match>.json.gz    (seul « pinnacle » y est rangé : le seul book demandé
                                                                   par deux scripts)
        prive/oddspapi/cache/reglement/<match>.json.gz
     Contenu : la réponse BRUTE du fournisseur (ou son code d'erreur 400/404/422), le chemin et les paramètres, l'heure
     de la demande, le poste qui l'a payée, le début du match, « finale » oui/non, et un journal des demandes (ajout
     seul, horodaté). Une réponse finale n'est JAMAIS remplacée ; une réponse incomplète l'est par la suivante.
     Écriture conditionnelle (ETag) : deux passages simultanés ne s'effacent pas.
  2. Réponse FINALE (resservie sans redemander) :
        historique  demandée au moins 2 h après le début, dont le dernier point (tous marchés du book) est postérieur au
                    début et vieux d'au moins 90 min au moment de la demande (mesure : 99 % des matchs n'ont jamais plus
                    de 55 min sans point pendant le jeu, le plus long relevé 2 h 04) — ou demandée 24 h après le début ;
                    sans aucun point du book (book absent, ou erreur 400/404/422) : demandée 6 h après le début (dernier
                    point le plus tardif relevé : 6 h 01), puis redemandée au plus une fois tous les 7 jours ;
        reglement   statut « Finished » avec vainqueur réglé et vainqueurs des deux premiers sets connus, ou statut
                    terminal sans vainqueur (annulé, abandon, forfait).
  3. Réponse INCOMPLÈTE (match pas réglé, courbe encore en cours) : resservie seulement dans la même passe — moins de
     30 min après la demande ; pour un règlement encore absent 12 h après le début (le fournisseur ne règle pas une partie
     des Challenger et des qualifications), 6 h : la passe de nuit (22 h 30 puis 00 h 15) ne demande alors qu'une fois.
     fetch_book_curves ne relit QUE des réponses finales (une courbe en cours lui ferait perdre la fin du match).
  4. Quota : chaque réponse resservie est comptée comme requête ÉCONOMISÉE pour le poste du script qui la relit
     (oddspapi_v5.noter_economie → quota_oddspapi, champ « economies ») ; les compteurs de consommation (conso) ne
     comptent toujours que les requêtes réellement envoyées : le recalage par les en-têtes reste juste.
  5. Jamais bloquant : sans coffre (secrets absents), coffre injoignable, objet illisible, ou ODDSPAPI_CACHE=off (la
     variable de dépôt du même nom, retour arrière), chaque script fait exactement ce qu'il faisait avant (il demande).
     Le cache ne touche à aucun fichier du dépôt : les variables COURBES_PRIVEES / DERIVES_PRIVES (retour au dépôt des
     courbes et des relevés dérivés) gardent leur sens, la sortie de fetch_book_curves étant la même que la réponse
     vienne du fournisseur ou du cache.
  6. Journaux d'Actions publics : des NOMBRES seulement (réponses resservies, demandées) — jamais un prix, un book, un
     joueur ni un identifiant de match.
  7. 1075 : purge automatique des entrées de plus de 90 jours (ODDSPAPI_CACHE_JOURS), une fois par jour au plus, en fin
     de passe de .github/workflows/fetch_book_curves.yml — voir purger() plus bas.
"""
import datetime as dt
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

PAQUET = 1074
PREFIXE = 'prive/oddspapi/cache/'
CHEMINS = {'historique': '/fixtures/odds/historical', 'reglement': '/fixtures/settlement'}
APRES_DEBUT_H = 2.0          # historique : finale au plus tôt 2 h après le début…
CALME_MIN = 90               # … si plus aucun point depuis 90 min (et le dernier point est postérieur au début)
TOUJOURS_FINALE_H = 24.0     # historique : finale 24 h après le début, quoi qu'il arrive
VIDE_FINALE_H = 6.0          # sans aucun point du book : finale 6 h après le début…
VIDE_VALIDITE_J = 7.0        # … et redemandée au plus une fois par semaine
FRAIS_MIN = 30               # réponse incomplète : resservie dans la même passe seulement
REGLEMENT_LENT_H = 12.0      # règlement absent 12 h après le début : …
REGLEMENT_LENT_FRAIS_H = 6.0  # … réponse incomplète resservie 6 h (une demande par passe)
NEGATIFS = (400, 404, 422)   # erreurs de requête qui ne changent pas en redemandant (jamais 401/403/429 ni 5xx)
VOID_STATUSES = {'Cancelled', 'Canceled', 'Abandoned', 'Walkover', 'Retired'}   # = fetch_results_settlement
JOURNAL_MAX = 20
UTC = dt.timezone.utc


# ------------------------------------------------------------------------------------------------ petits outils
def _utc(d):
    """datetime (naïf = UTC), ISO ou None → datetime UTC conscient, ou None."""
    if d is None or d == '':
        return None
    if isinstance(d, str):
        try:
            d = dt.datetime.fromisoformat(d.replace('Z', '+00:00'))
        except ValueError:
            return None
    if not isinstance(d, dt.datetime):
        return None
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def _iso(d):
    return d.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ') if d else None


def _sur(x):
    return re.sub(r'[^A-Za-z0-9_.-]', '_', str(x))[:120] or '_'


def cle(nature, fid, book=None):
    if nature == 'historique':
        return f"{PREFIXE}historique/{_sur(book or 'pinnacle')}/{_sur(fid)}.json.gz"
    return f"{PREFIXE}reglement/{_sur(fid)}.json.gz"


def params(nature, fid, book=None):
    if nature == 'historique':
        return {'fixtureId': fid, 'bookmaker': book or 'pinnacle'}     # = oddspapi_v5.historical
    return {'fixtureId': fid}                                          # = oddspapi_v5.settlement (sans option)


# ------------------------------------------------------------------------------------------------ finale ou non
def dernier_point(data, book):
    """Le plus récent horodatage (UTC) de toutes les séries du book dans une réponse historique, ou None."""
    series = ((data or {}).get('odds') or {}).get(book) or {} if isinstance(data, dict) else {}
    plus = None
    for serie in (series.values() if isinstance(series, dict) else []):
        if not isinstance(serie, dict):
            continue
        for ts in serie.keys():
            try:
                t = int(ts)
            except (TypeError, ValueError):
                continue
            plus = t if plus is None or t > plus else plus
    return None if plus is None else dt.datetime.fromtimestamp(plus / 1000.0, UTC)


def historique_finale(data, statut, obtenu, debut, book='pinnacle'):
    """Règle 2 (historique). Rend (finale, vide)."""
    obtenu, debut = _utc(obtenu), _utc(debut)
    dernier = dernier_point(data, book) if isinstance(data, dict) else None
    vide = dernier is None
    if obtenu is None or debut is None:
        return False, vide
    if vide:
        return obtenu >= debut + dt.timedelta(hours=VIDE_FINALE_H), True
    if obtenu >= debut + dt.timedelta(hours=TOUJOURS_FINALE_H):
        return True, False
    return (obtenu >= debut + dt.timedelta(hours=APRES_DEBUT_H) and dernier >= debut
            and obtenu - dernier >= dt.timedelta(minutes=CALME_MIN)), False


def reglement_finale(data, statut=None):
    """Règle 2 (règlement)."""
    if not isinstance(data, dict):
        return False
    import oddspapi_v5 as ov
    r = ov.reglement_depuis(data)
    if r.get('status_name') in VOID_STATUSES:
        return True
    return bool(r.get('status_name') == 'Finished' and r.get('winner_from_market') is True
                and r.get('winner') in ('home', 'away') and r.get('set1') in ('home', 'away')
                and r.get('set2') in ('home', 'away'))


def reutilisable(doc, maintenant, partielle=True, apres=None):
    """Règles 2 et 3 : la réponse rangée peut-elle être resservie maintenant ?"""
    if not isinstance(doc, dict) or 'reponse' not in doc:
        return False
    obtenu = _utc(doc.get('obtenu_le'))
    maintenant = _utc(maintenant)
    if obtenu is None or maintenant is None or obtenu > maintenant + dt.timedelta(minutes=5):
        return False
    if apres is not None and obtenu <= _utc(apres):
        return False                                   # il faut une réponse plus récente que celle déjà lue
    if doc.get('finale'):
        if doc.get('vide'):
            return maintenant - obtenu <= dt.timedelta(days=VIDE_VALIDITE_J)
        return True
    if not partielle:
        return False
    frais = dt.timedelta(minutes=FRAIS_MIN)
    debut = _utc(doc.get('debut'))
    if doc.get('nature') == 'reglement' and debut is not None and obtenu - debut >= dt.timedelta(hours=REGLEMENT_LENT_H):
        frais = dt.timedelta(hours=REGLEMENT_LENT_FRAIS_H)
    return maintenant - obtenu <= frais


# ------------------------------------------------------------------------------------------------ le coffre
def _client():
    if os.environ.get('ODDSPAPI_CACHE', 'on').strip().lower() in ('off', '0', 'non', 'depot'):
        return None
    if not all(os.environ.get(n) for n in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT')):
        return None
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def _decode(brut):
    if brut is None:
        return None
    if isinstance(brut, (bytes, bytearray)):
        b = bytes(brut)
        if b[:2] == b'\x1f\x8b':
            b = gzip.decompress(b)
        brut = b.decode('utf-8')
    d = json.loads(brut)
    return d if isinstance(d, dict) else None


def _encode(doc):
    return gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), 6, mtime=0)


_AUTO = object()


class Cache:
    """Le cache d'un processus. Sans coffre : inactif (servir ne rend rien, demander ne fait que la requête)."""

    def __init__(self, cf=_AUTO, maintenant=None):
        self.cf = _client() if cf is _AUTO else cf
        self.maintenant = maintenant
        self.stats = {'resservies': 0, 'demandees': 0, 'ecrites': 0, 'illisibles': 0}

    def actif(self):
        return self.cf is not None

    def _now(self):
        return _utc(self.maintenant) if self.maintenant is not None else dt.datetime.now(UTC)

    def lire(self, nature, fid, book=None):
        """Le document rangé, ou None (absent, illisible, sans coffre). Jamais d'exception."""
        if self.cf is None:
            return None
        try:
            got = self.cf.get(cle(nature, fid, book))
            return _decode(got)
        except Exception:  # noqa: BLE001
            self.stats['illisibles'] += 1
            return None

    def servir(self, nature, fid, book=None, debut=None, partielle=True, apres=None, ov=None):
        """(réponse, 'cache') si une réponse rangée peut être resservie, sinon (None, None). Compte l'économie."""
        doc = self.lire(nature, fid, book)
        if doc is None or not reutilisable(doc, self._now(), partielle=partielle, apres=apres):
            return None, None
        if doc.get('chemin') != CHEMINS[nature] or doc.get('params', {}).get('bookmaker') != params(nature, fid, book).get('bookmaker'):
            return None, None                         # jamais une autre requête que celle qu'on allait faire
        self.stats['resservies'] += 1
        if ov is not None and hasattr(ov, 'noter_economie'):
            try:
                ov.noter_economie(1)
            except Exception:  # noqa: BLE001
                pass
        return doc.get('reponse'), 'cache'

    def demander(self, nature, fid, ov, book=None, debut=None, ranger=True):
        """La requête au fournisseur (identique à oddspapi_v5.historical / settlement), rangée au cache. Rend la réponse
        (None en cas d'échec, comme avant)."""
        data, statut = ov.api_get(CHEMINS[nature], params(nature, fid, book))
        self.stats['demandees'] += 1
        if ranger and self.cf is not None:
            negatif = data is None and statut in NEGATIFS and not getattr(ov, 'QUOTA_HIT', False)
            if isinstance(data, dict) or negatif:
                self.ranger(nature, fid, book, data, statut, debut, getattr(ov, 'CONSOMMATEUR', None))
        return data

    def ranger(self, nature, fid, book, data, statut, debut, poste, obtenu=None):
        """Range une réponse (règle 1). Une réponse finale déjà rangée n'est jamais remplacée. Rend True si écrit."""
        if self.cf is None:
            return False
        obtenu = _utc(obtenu) or self._now()
        if nature == 'historique':
            finale, vide = historique_finale(data, statut, obtenu, debut, book or 'pinnacle')
        else:
            finale, vide = reglement_finale(data, statut), False
        k = cle(nature, fid, book)
        for _ in range(4):
            try:
                etag, ancien = None, None
                if hasattr(self.cf, 'get_with_etag'):
                    got = self.cf.get_with_etag(k)
                    if got:
                        ancien, etag = _decode(got[0]), got[1]
                else:
                    ancien = _decode(self.cf.get(k))
                if isinstance(ancien, dict) and ancien.get('finale') and not ancien.get('vide'):
                    return False                      # finale : jamais remplacée
                journal = list((ancien or {}).get('journal') or [])
                journal.append({'le': _iso(obtenu), 'poste': poste, 'finale': finale, 'statut': statut})
                doc = {'module': PAQUET, 'nature': nature, 'chemin': CHEMINS[nature], 'params': params(nature, fid, book),
                       'debut': _iso(_utc(debut)), 'obtenu_le': _iso(obtenu), 'poste': poste, 'statut': statut,
                       'finale': bool(finale), 'vide': bool(vide), 'reponse': data, 'journal': journal[-JOURNAL_MAX:]}
                data_gz = _encode(doc)
                if etag:
                    self.cf.put(k, data_gz, if_match=etag, content_type='application/gzip')
                elif hasattr(self.cf, 'get_with_etag') and ancien is None:
                    self.cf.put(k, data_gz, create_only=True, content_type='application/gzip')
                else:
                    self.cf.put(k, data_gz, content_type='application/gzip')
                self.stats['ecrites'] += 1
                return True
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ != 'PreconditionFailed':
                    return False
        return False

    # ---------------------------------------------------------------------------------------- raccourcis
    def reglement(self, fid, ov, debut=None, apres=None):
        """Le résultat lu (oddspapi_v5.reglement_depuis) : resservi si possible, sinon demandé et rangé."""
        data, origine = self.servir('reglement', fid, debut=debut, apres=apres, ov=ov)
        if origine is None:
            data = self.demander('reglement', fid, ov, debut=debut)
        return ov.reglement_depuis(data)

    def ligne(self, qui):
        """Une ligne de journal : des nombres seulement."""
        s = self.stats
        etat = 'actif' if self.actif() else 'inactif (comportement d\'avant)'
        return (f"cache commun ({qui}) : {s['resservies']} réponse(s) resservie(s), {s['demandees']} demandée(s), "
                f"{s['ecrites']} rangée(s){', ' + str(s['illisibles']) + ' illisible(s)' if s['illisibles'] else ''} — {etat}")


def ouvrir(cf=_AUTO, maintenant=None):
    return Cache(cf=cf, maintenant=maintenant)


# ------------------------------------------------------------------------------------------------ purge (1075)
# 1075 (18/12/2026, Lucas : « ajoute une purge automatique des entrées de plus de 90 jours ») — RÈGLE ÉCRITE AVANT LE CODE
#   1. Une entrée du cache (une clé sous prive/oddspapi/cache/, et RIEN d'autre) est supprimée quand sa date a plus de
#      ODDSPAPI_CACHE_JOURS jours (variable de dépôt, défaut 90, jamais moins de 7) : la date du MATCH (« debut » du
#      document rangé), ou, si elle manque, la date de la demande (« obtenu_le »), ou, objet illisible, la date
#      d'écriture de l'objet au coffre. Sans aucune date connue : gardée.
#   2. Au plus une purge par jour (UTC) : l'état est au coffre, HORS du préfixe du cache (CLE_PURGE, jamais supprimé) ;
#      il garde aussi la date de match déjà lue de chaque entrée (avec son ETag) pour ne relire chaque jour que les
#      entrées nouvelles ou réécrites — au plus LECTURES_MAX lectures par purge ; au-delà, la date d'écriture sert.
#   3. Liste paginée du coffre (r2_io.R2.list_details), suppression objet par objet (r2_io.R2.delete). Jamais bloquante :
#      une erreur de liste arrête la purge sans rien supprimer (et sans marquer le jour : elle sera retentée) ; une
#      suppression qui échoue est comptée et la purge continue.
#   4. Journal public : des NOMBRES seulement (entrées examinées, supprimées, restantes) — jamais une clé ni un match.
PURGE_JOURS = 90
PURGE_JOURS_MIN = 7
CLE_PURGE = 'prive/oddspapi/cache_purge.json.gz'
LECTURES_MAX = 3000


def jours_purge(environ=None):
    """ODDSPAPI_CACHE_JOURS (défaut 90 ; illisible → 90 ; jamais moins de 7)."""
    environ = os.environ if environ is None else environ
    try:
        j = int(str(environ.get('ODDSPAPI_CACHE_JOURS') or '').strip() or PURGE_JOURS)
    except ValueError:
        return PURGE_JOURS
    return max(PURGE_JOURS_MIN, j)


def _date_doc(doc):
    """La date qui décide (règle 1) d'un document rangé : début du match, sinon heure de la demande."""
    if not isinstance(doc, dict):
        return None
    return _utc(doc.get('debut')) or _utc(doc.get('obtenu_le'))


def purger(cf, maintenant=None, jours=None, forcer=False, lectures_max=LECTURES_MAX):
    """La purge du cache commun (règle ci-dessus). Rend des nombres : {examinees, supprimees, restantes, lues,
    echecs, saute}. Ne lève jamais."""
    st = {'examinees': 0, 'supprimees': 0, 'restantes': 0, 'lues': 0, 'echecs': 0, 'saute': None}
    if cf is None:
        st['saute'] = 'sans coffre'
        return st
    if not (hasattr(cf, 'list_details') and hasattr(cf, 'delete')):
        st['saute'] = 'coffre sans liste détaillée ni suppression'
        return st
    maintenant = _utc(maintenant) or dt.datetime.now(UTC)
    jours = jours_purge() if jours is None else max(PURGE_JOURS_MIN, int(jours))
    limite = maintenant - dt.timedelta(days=jours)
    aujourdhui = maintenant.date().isoformat()
    try:
        etat = _decode(cf.get(CLE_PURGE)) or {}
    except Exception:  # noqa: BLE001
        etat = {}
    if etat.get('jour') == aujourdhui and not forcer:
        st['saute'] = 'déjà faite aujourd\'hui'
        return st
    connues = etat.get('dates') if isinstance(etat.get('dates'), dict) else {}
    try:
        objets = cf.list_details(PREFIXE)
    except Exception:  # noqa: BLE001
        st['saute'] = 'liste du coffre impossible'
        return st
    vues, nouvelles = set(), {}
    for o in objets:
        try:
            k, _taille, ecrit, etag = o[0], o[1], o[2], (o[3] if len(o) > 3 else '')
        except (TypeError, IndexError):
            continue
        if not isinstance(k, str) or not k.startswith(PREFIXE) or k.endswith('/') or k == PREFIXE:
            continue                                   # jamais rien hors du préfixe du cache
        st['examinees'] += 1
        suffixe = k[len(PREFIXE):]
        vues.add(suffixe)
        ecrit = _utc(ecrit)
        repere = etag or (_iso(ecrit) if ecrit else '')
        d = None
        deja = connues.get(suffixe)
        if isinstance(deja, list) and len(deja) == 2 and deja[0] == repere and repere:
            d = dt.datetime.fromtimestamp(deja[1], UTC) if isinstance(deja[1], (int, float)) else None
        elif st['lues'] < lectures_max:
            st['lues'] += 1
            try:
                d = _date_doc(_decode(cf.get(k)))
            except Exception:  # noqa: BLE001
                d = None
            d = d or ecrit
            if d is not None and repere:
                nouvelles[suffixe] = [repere, int(d.timestamp())]
        else:
            d = ecrit                                  # au-delà du plafond de lectures : la date d'écriture
        if d is not None and d < limite:
            try:
                cf.delete(k)
                st['supprimees'] += 1
                nouvelles.pop(suffixe, None)
                continue
            except Exception:  # noqa: BLE001
                st['echecs'] += 1
        st['restantes'] += 1
        if suffixe not in nouvelles and isinstance(deja, list) and deja[0] == repere:
            nouvelles[suffixe] = deja
    try:
        doc = {'module': 1075, 'jour': aujourdhui, 'jours': jours, 'le': _iso(maintenant),
               'bilan': {k: v for k, v in st.items() if k != 'saute'},
               'dates': {k: v for k, v in nouvelles.items() if k in vues}}
        cf.put(CLE_PURGE, _encode(doc), content_type='application/gzip')
    except Exception:  # noqa: BLE001
        st['echecs'] += 1
    return st


def ligne_purge(st):
    """Une ligne de journal : des nombres seulement."""
    if st.get('saute'):
        return f"purge du cache commun : rien à ce passage ({st['saute']})"
    return (f"purge du cache commun : {st['examinees']} entrée(s) examinée(s), {st['supprimees']} supprimée(s), "
            f"{st['restantes']} restante(s), {st['lues']} relue(s)"
            + (f", {st['echecs']} échec(s)" if st.get('echecs') else ''))


def main(argv=None):
    """python scripts/cache_oddspapi.py purger [--forcer] — jamais en erreur (code 0), des nombres seulement."""
    import argparse
    ap = argparse.ArgumentParser(description="Cache commun des réponses du fournisseur de prix (1074/1075).")
    ap.add_argument('action', choices=['purger'])
    ap.add_argument('--forcer', action='store_true', help="même si la purge du jour est déjà faite")
    a = ap.parse_args(argv)
    try:
        st = purger(_client(), forcer=a.forcer)
    except Exception as e:  # noqa: BLE001 — jamais bloquant
        print(f'purge du cache commun : interrompue ({type(e).__name__})')
        return 0
    print(ligne_purge(st))
    return 0


if __name__ == '__main__':
    sys.exit(main())
