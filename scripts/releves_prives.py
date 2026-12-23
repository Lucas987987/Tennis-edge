#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
releves_prives.py — 1111 (22/12/2026, Lucas : « retire les autres relevés ») : NOS RELEVÉS QUITTENT LE DÉPÔT PUBLIC.
Suite du paquet 1109 (clv_history/, scripts/clv_prive.py) : même méthode, mêmes garde-fous. La comparaison avec les
cotes de clôture est privée ; le dépôt est PUBLIC. Le coffre R2 privé fait foi ; git ne reçoit plus aucune copie de :

  Famille        Fichiers du dépôt (avant 1111)                         Clé au coffre (convention existante)
  courbes        parts/hist_book_*, parts/hist_set1_*, parts/hist_set2_*  parts/hist/<nom> + manifeste hist (1058)
  derives        parts/hist_derives_*                                    prive/derives/<nom> (1057)
  pm_ticks       parts/pm_ticks_*                                        parts/ticks/<nom> + manifeste pm (R2 15/10)
  reliques       hist_book_2026-W38_2/_3, W39_2 (racine, aucun lecteur)  prive/releves_1111/reliques/<nom>
  alertes        odds_alerts_log/ (partitions mensuelles, MIGRATION.json) prive/odds_alerts_log/<nom>
                 et l'ancien odds_alerts_log.jsonl
  backtest       backtest_tennis.csv, tool_export.csv                    prive/<nom> (scripts/coffre.py : cle)
  money_flow     money_flow.jsonl                                        prive/money_flow.jsonl
  soft_openings  soft_openings.jsonl                                     prive/soft_openings.jsonl
  book_index     book_index.json, book_index.md, calibration_books.md    prive/<nom>
  book_lag       book_lag_report.json            (groupe existant de coffre.py, paquet 352)
  calibration    calibration_buckets_report.json (groupe existant de coffre.py, paquet 352)
  opening_value  opening_value_report.json ; drift : drift_report.json ; value_clv : value_clv_report.json
  pipeline_status pipeline_status.json ; rapport_backtest, rapport_match_simule, rapport_favori : simulateur/…
Les registres de gel du Lab (Tennis_Edge_Lab/registry/*) et les jeux de données tiers publics (historique/…,
Tennis_Edge_Lab/cache/archive…) RESTENT dans le dépôt (preuve d'antériorité, décision 352 ; données publiques).

MARQUEUR (un par famille) : prive/releves_1111/_migration_<famille>.json, posé par scripts/coffre_releves_1111.py une
fois TOUT ce que l'historique git contenait recopié et vérifié (sha256, lignes). Tant qu'il manque, AUCUN rédacteur
n'écrit (garde-fou d'ordre, comme fetch_clv en 1109) : « verrou » et « tirer --ecrivain » sortent en 1, le workflow
saute l'écriture (rien n'est perdu : reprise au passage suivant).

ACTIONS (des NOMBRES seulement dans le journal public — jamais un nom de fichier, une cote, un book ni un joueur) :
  verrou F[,G…]              sortie 0 si le coffre est joignable et que les marqueurs de ces familles sont posés.
  tirer F[,G…] [--ecrivain] [--jours N] [--mois N]
                             lecteurs : rapatrie les fichiers (absents : repli propre, le lecteur voit « fichier
                             absent ») ; fichiers exclus de git sur le runner (.git/info/exclude). --ecrivain : sortie 1
                             si coffre injoignable, lecture incomplète ou marqueur absent ; note la version tirée
                             (.releves_1111/, ignoré) pour l'envoi. --jours / --mois : seulement les partitions récentes.
  envoyer F[,G…]             rédacteurs : chaque fichier changé depuis le tirage part au coffre. Ajout seul (partitions,
                             journaux .jsonl) : FUSION par lignes, écriture conditionnelle reprise 5 fois, RELECTURE
                             (chaque ligne locale doit y être). Fichier réécrit (csv, json, md) : écrit seulement si le
                             coffre n'a pas bougé depuis le tirage (If-Match), sinon fusion à trois voies (git merge-file)
                             et, en cas de conflit réel, la version du coffre est gardée (rien d'écrasé, sortie 1).
                             Un fichier qui n'a PAS été tiré dans ce run n'est jamais envoyé par-dessus le coffre.
                             Sans marqueur : rien n'est écrit (sortie 1).
  etat                       nombres seulement.

Pour courbes et derives, les rédacteurs et lecteurs restent ceux de 1057-1058 (scripts/courbes_privees.py,
scripts/derives_prives.py, r2_io.materialize_hist) : ce module leur ajoute le verrou de migration.

Usage : python scripts/releves_prives.py verrou F | tirer F [--ecrivain] [--jours N] [--mois N] | envoyer F | etat
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import r2_io  # noqa: E402

PAQUET = 1111
PREFIXE = 'prive/releves_1111/'                       # marqueurs, reliques, copies de sûreté de la migration
ETAT = '.releves_1111'                                # dossier local du runner (ignoré par git) : versions tirées
ESSAIS = 5
PARTS = 'parts'

_SEM = r'(?P<a>\d{4})-(?:W(?P<w>\d{2})|(?P<m>\d{2}))(?:_\d+)?\.jsonl(?:\.gz)?'
FAMILLES = {
    'courbes': {'type': 'parties', 'regex': re.compile(r'^hist_(?:book|set1|set2)_' + _SEM + '$'),
                'prefixe': r2_io.FAMILIES['hist']['prefix'], 'manifeste': 'hist',
                'motifs': ('parts/hist_book_*', 'parts/hist_set1_*', 'parts/hist_set2_*')},
    'derives': {'type': 'parties', 'regex': re.compile(r'^hist_derives_\d{4}-W\d{2}(?:_\d+)?\.jsonl(?:\.gz)?$'),
                'prefixe': 'prive/derives/', 'manifeste': None, 'motifs': ('parts/hist_derives_*',)},
    'pm_ticks': {'type': 'parties',
                 'regex': re.compile(r'^pm_ticks_(?P<jour>\d{4}-\d{2}-\d{2})(?:_\d+)?\.jsonl(?:\.gz)?$'),
                 'prefixe': r2_io.FAMILIES['pm']['prefix'], 'manifeste': 'pm', 'motifs': ('parts/pm_ticks_*',)},
    'reliques': {'type': 'figes', 'prefixe': PREFIXE + 'reliques/',
                 'fichiers': ('hist_book_2026-W38_2.jsonl.gz', 'hist_book_2026-W38_3.jsonl.gz',
                              'hist_book_2026-W39_2.jsonl.gz')},
    'alertes': {'type': 'dossier', 'dossier': 'odds_alerts_log', 'prefixe': 'prive/odds_alerts_log/',
                'regex': re.compile(r'^odds_alerts_log_(?P<mois>\d{4}-\d{2})(?:_(\d+))?\.jsonl$'),
                'annexes': ('MIGRATION.json',), 'ancien': 'odds_alerts_log.jsonl'},
    'backtest': {'type': 'entiers', 'fichiers': ('backtest_tennis.csv', 'tool_export.csv')},
    'money_flow': {'type': 'entiers', 'fichiers': ('money_flow.jsonl',)},
    'soft_openings': {'type': 'entiers', 'fichiers': ('soft_openings.jsonl',)},
    'book_index': {'type': 'entiers', 'fichiers': ('book_index.json', 'book_index.md', 'calibration_books.md')},
    'book_lag': {'type': 'entiers', 'fichiers': ('book_lag_report.json',)},
    'calibration': {'type': 'entiers', 'fichiers': ('calibration_buckets_report.json',)},
    'opening_value': {'type': 'entiers', 'fichiers': ('opening_value_report.json',)},
    'drift': {'type': 'entiers', 'fichiers': ('drift_report.json',)},
    'value_clv': {'type': 'entiers', 'fichiers': ('value_clv_report.json',)},
    'pipeline_status': {'type': 'entiers', 'fichiers': ('pipeline_status.json',)},
    'rapport_backtest': {'type': 'entiers', 'fichiers': ('simulateur/rapport_backtest.json',)},
    'rapport_match_simule': {'type': 'entiers', 'fichiers': ('simulateur/rapport_match_simule.json',)},
    'rapport_favori': {'type': 'entiers', 'fichiers': ('simulateur/rapport_favori_moins_documente.json',)},
}
# chemins exclus de git (bloc .gitignore « releves_1111 » et .git/info/exclude des runners)
EXCLUSIONS = ('/parts/hist_book_*', '/parts/hist_set1_*', '/parts/hist_set2_*', '/parts/hist_derives_*',
              '/parts/pm_ticks_*', '/hist_book_*.jsonl.gz', '/odds_alerts_log/', '/odds_alerts_log.jsonl',
              '/backtest_tennis.csv', '/tool_export.csv', '/money_flow.jsonl', '/soft_openings.jsonl',
              '/book_index.json', '/book_index.md', '/calibration_books.md', '/book_lag_report.json',
              '/calibration_buckets_report.json', '/opening_value_report.json', '/drift_report.json',
              '/value_clv_report.json', '/pipeline_status.json', '/simulateur/rapport_backtest.json',
              '/simulateur/rapport_match_simule.json', '/simulateur/rapport_favori_moins_documente.json',
              '/' + ETAT + '/')


# 1111 : état du dépôt AVANT le paquet (chemin : taille en octets), retiré par SUPPRIMER_1111.txt. Sert à la migration
# (chaque chemin doit être retrouvé dans l'historique git) et au garde-fou des tests : un de ces chemins n'a le droit
# d'être dans le dépôt qu'absent ou identique à cet état (un fichier qui revient = relevés republiés).
AVANT_1111 = {
    'parts/hist_book_2026-W47.jsonl': 72052,
    'parts/hist_book_2026-W48.jsonl.gz': 27332128,
    'parts/hist_book_2026-W48_2.jsonl.gz': 27469067,
    'parts/hist_book_2026-W48_3.jsonl.gz': 26702764,
    'parts/hist_book_2026-W48_4.jsonl.gz': 17496796,
    'parts/hist_book_2026-W48_5.jsonl.gz': 7134160,
    'parts/hist_book_2026-W49.jsonl.gz': 9969033,
    'parts/hist_book_2026-W49_2.jsonl.gz': 13464158,
    'parts/hist_book_2026-W49_3.jsonl.gz': 10890584,
    'parts/hist_book_2026-W49_4.jsonl.gz': 13126213,
    'parts/hist_book_2026-W49_5.jsonl.gz': 5300723,
    'parts/hist_book_2026-W50.jsonl': 842165,
    'parts/hist_derives_2026-W43.jsonl.gz': 1797567,
    'parts/hist_derives_2026-W44.jsonl': 2671044,
    'parts/hist_derives_2026-W45.jsonl': 1448914,
    'parts/hist_derives_2026-W46.jsonl': 11526,
    'parts/hist_derives_2026-W47.jsonl': 0,
    'parts/hist_derives_2026-W48.jsonl.gz': 1345895,
    'parts/hist_derives_2026-W49.jsonl': 2907430,
    'parts/hist_derives_2026-W50.jsonl': 10149,
    'parts/hist_set1_2026-W47.jsonl': 30411,
    'parts/hist_set1_2026-W48.jsonl.gz': 13342888,
    'parts/hist_set1_2026-W48_2.jsonl.gz': 9433535,
    'parts/hist_set1_2026-W49.jsonl.gz': 11649113,
    'parts/hist_set1_2026-W49_2.jsonl.gz': 4466116,
    'parts/hist_set1_2026-W50.jsonl': 78714,
    'parts/hist_set2_2026-W47.jsonl': 40837,
    'parts/hist_set2_2026-W48.jsonl.gz': 14468153,
    'parts/hist_set2_2026-W48_2.jsonl.gz': 12401504,
    'parts/hist_set2_2026-W48_3.jsonl.gz': 3273547,
    'parts/hist_set2_2026-W49.jsonl.gz': 12936944,
    'parts/hist_set2_2026-W49_2.jsonl.gz': 4541551,
    'parts/hist_set2_2026-W50.jsonl': 99126,
    'parts/pm_ticks_2026-12-03.jsonl.gz': 699390,
    'parts/pm_ticks_2026-12-04.jsonl.gz': 6632601,
    'parts/pm_ticks_2026-12-05.jsonl.gz': 6652528,
    'parts/pm_ticks_2026-12-06.jsonl.gz': 17640626,
    'parts/pm_ticks_2026-12-07.jsonl.gz': 8822486,
    'parts/pm_ticks_2026-12-08.jsonl.gz': 13455157,
    'parts/pm_ticks_2026-12-09.jsonl.gz': 12181917,
    'parts/pm_ticks_2026-12-10.jsonl.gz': 2918047,
    'hist_book_2026-W38_2.jsonl.gz': 10728082,
    'hist_book_2026-W38_3.jsonl.gz': 8322472,
    'hist_book_2026-W39_2.jsonl.gz': 12327905,
    'odds_alerts_log/MIGRATION.json': 1075,
    'odds_alerts_log/odds_alerts_log_2026-06.jsonl': 163312,
    'odds_alerts_log/odds_alerts_log_2026-07.jsonl': 114328,
    'odds_alerts_log/odds_alerts_log_2026-08.jsonl': 434565,
    'odds_alerts_log/odds_alerts_log_2026-09.jsonl': 485262,
    'odds_alerts_log/odds_alerts_log_2026-10.jsonl': 718172,
    'odds_alerts_log/odds_alerts_log_2026-11.jsonl': 665104,
    'odds_alerts_log/odds_alerts_log_2026-12.jsonl': 185557,
    'odds_alerts_log.jsonl': 1550794,
    'backtest_tennis.csv': 114708,
    'tool_export.csv': 112269,
    'money_flow.jsonl': 53254,
    'soft_openings.jsonl': 6343,
    'book_index.json': 4373,
    'book_index.md': 1690,
    'calibration_books.md': 1392,
    'book_lag_report.json': 79824,
    'calibration_buckets_report.json': 47096,
    'opening_value_report.json': 681,
    'drift_report.json': 46559,
    'value_clv_report.json': 314,
    'pipeline_status.json': 6125,
    'simulateur/rapport_backtest.json': 8360,
    'simulateur/rapport_match_simule.json': 62294,
    'simulateur/rapport_favori_moins_documente.json': 16967,
}


def _sha(data):
    return hashlib.sha256(data or b'').hexdigest()


def _lire(p):
    try:
        with open(p, 'rb') as f:
            return f.read()
    except OSError:
        return None


def familles(spec):
    """'a,b' → ['a', 'b'] ; ValueError si une famille est inconnue."""
    out = [x.strip() for x in str(spec or '').split(',') if x.strip()]
    if not out or any(x not in FAMILLES for x in out):
        raise ValueError(spec)
    return out


def famille_de(chemin):
    """Famille d'un chemin du dépôt (relatif, « / »), ou None."""
    nom = os.path.basename(chemin)
    for f, spec in FAMILLES.items():
        t = spec['type']
        if t in ('entiers', 'figes') and chemin in spec['fichiers']:
            return f
        if t == 'dossier' and (chemin == spec['ancien'] or (chemin.startswith(spec['dossier'] + '/') and '/' not in
                               chemin[len(spec['dossier']) + 1:] and (spec['regex'].match(nom) or nom in spec['annexes']))):
            return f
        if t == 'parties' and chemin.startswith(PARTS + '/') and '/' not in chemin[len(PARTS) + 1:] and spec['regex'].match(nom):
            return f
    return None


def chemins_git(fam):
    """Chemins (pathspecs git) d'une famille."""
    spec = FAMILLES[fam]
    if spec['type'] == 'parties':
        return list(spec['motifs'])
    if spec['type'] == 'dossier':
        return [spec['dossier'] + '/', spec['ancien']]
    return list(spec['fichiers'])


def cle_marqueur(fam):
    return PREFIXE + f'_migration_{fam}.json'


def cle_entier(chemin):
    """Même clé que scripts/coffre.py (prive/<nom>) : les groupes book_lag et calibration (paquet 352) gardent la leur."""
    import coffre as C
    return C.cle(chemin)


def est_jsonl(nom):
    return str(nom).endswith('.jsonl')


# ── fusions (ajout seul) ─────────────────────────────────────────────────────────────────────────────────────────────
def lignes(nom, octets):
    if octets is None:
        return []
    if str(nom).endswith('.gz'):
        return r2_io.gz_line_list(octets)
    return [x for x in octets.split(b'\n') if x.strip()]


def manquantes(nom, ref, octets):
    """Lignes de octets absentes de ref (même nom, même forme)."""
    vues = set(lignes(nom, ref))
    return [x for x in lignes(nom, octets) if x not in vues]


def fusion(nom, distant, local):
    """Version qui contient distant ET les lignes de local (jamais plus courte que distant)."""
    if distant is None:
        return local
    if local is None or local == distant or distant.startswith(local):
        return distant
    if local.startswith(distant) and (str(nom).endswith('.gz') or not distant or distant.endswith(b'\n')):
        return local
    if str(nom).endswith('.gz'):
        return r2_io.merge_gz(distant, local)
    vues = set(distant.splitlines())
    ajout = [x for x in local.splitlines() if x.strip() and x not in vues]
    tete = distant if distant.endswith(b'\n') or not distant else distant + b'\n'
    return tete + b''.join(x + b'\n' for x in ajout)


def _type(nom):
    if str(nom).endswith('.gz'):
        return 'application/gzip'
    if est_jsonl(nom):
        return 'application/x-ndjson'
    return 'text/csv' if str(nom).endswith('.csv') else 'application/json'


def envoyer_ajout(r2, cle, nom, data):
    """Fusionne data dans la copie du coffre (écriture conditionnelle), puis RELIT. Rend (ok, octets, etag). Jamais
    d'exception."""
    try:
        for _ in range(ESSAIS):
            got = r2.get_with_etag(cle)
            try:
                cible = fusion(nom, got[0] if got else None, data)
            except r2_io.DivergentData:
                return False, None, None
            if got is not None and cible == got[0]:
                break
            try:
                r2.put(cle, cible, create_only=got is None, if_match=got[1] if got else None, content_type=_type(nom))
                break
            except r2_io.PreconditionFailed:
                continue
        else:
            return False, None, None
        got = r2.get_with_etag(cle)
        if got is None or manquantes(nom, got[0], data):
            return False, None, None
        return True, got[0], got[1]
    except Exception:  # noqa: BLE001
        return False, None, None


# ── marqueurs ────────────────────────────────────────────────────────────────────────────────────────────────────────
def marqueur(r2, fam):
    """Contenu du marqueur (dict) ou None."""
    try:
        got = r2.get(cle_marqueur(fam)) if r2 is not None else None
        d = json.loads(got.decode('utf-8')) if got else None
        return d if isinstance(d, dict) and d.get('paquet') == PAQUET else None
    except Exception:  # noqa: BLE001
        return None


def verrou(r2, fams):
    """True si le coffre est joignable et que chaque famille est migrée (marqueur posé)."""
    return r2 is not None and all(marqueur(r2, f) is not None for f in fams)


# ── état local du runner ─────────────────────────────────────────────────────────────────────────────────────────────
def _etat_chemin(racine):
    return os.path.join(racine, ETAT, 'tires.json')


def lire_etat(racine='.'):
    try:
        with open(_etat_chemin(racine), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_etat(racine, etat):
    try:
        r2_io._write_atomic(_etat_chemin(racine), json.dumps(etat, sort_keys=True).encode('utf-8'))
    except OSError:
        pass


def _base_chemin(racine, rel):
    return os.path.join(racine, ETAT, 'base', rel.replace('/', '__'))


def exclure(racine='.'):
    """Les fichiers rapatriés ne sont jamais republiés par ce runner (.git/info/exclude, jamais commité)."""
    p = os.path.join(racine, '.git', 'info', 'exclude')
    if not os.path.isdir(os.path.dirname(p)):
        return False
    deja = (_lire(p) or b'').decode('utf-8', 'replace').splitlines()
    manque = [e for e in EXCLUSIONS if e not in deja]
    if manque:
        with open(p, 'a', encoding='utf-8') as f:
            f.write('\n# relevés au coffre privé (scripts/releves_prives.py, paquet 1111)\n' + '\n'.join(manque) + '\n')
    return True


# ── listes (ce que chaque famille a sur le disque et au coffre) ──────────────────────────────────────────────────────
def _date_nom(fam, nom):
    """Date (jour) d'une partition, pour --jours / --mois : jour, lundi de la semaine ISO, 1er du mois ; None sinon."""
    spec = FAMILLES[fam]
    m = spec.get('regex').match(os.path.basename(nom)) if spec.get('regex') else None
    if not m:
        return None
    g = m.groupdict()
    try:
        if g.get('jour'):
            return dt.date.fromisoformat(g['jour'])
        if g.get('mois'):
            return dt.date.fromisoformat(g['mois'] + '-01')
        if g.get('w'):
            return dt.date.fromisocalendar(int(g['a']), int(g['w']), 1)
        if g.get('m'):
            return dt.date.fromisoformat(f"{g['a']}-{g['m']}-01")
    except ValueError:
        return None
    return None


def _recent(fam, nom, jours=None, mois=None, aujourd_hui=None):
    if not jours and not mois:
        return True
    d = _date_nom(fam, nom)
    if d is None:
        return True
    auj = aujourd_hui or dt.datetime.now(dt.timezone.utc).date()
    if mois:
        a, m = auj.year, auj.month - (int(mois) - 1)
        while m <= 0:
            a, m = a - 1, m + 12
        return d >= dt.date(a, m, 1)
    return d >= auj - dt.timedelta(days=int(jours) + 7)      # une semaine ISO de marge pour les partitions hebdomadaires


def liste_coffre(r2, fam):
    """{nom: taille} des fichiers de la famille au coffre (parties, figes, dossier)."""
    spec = FAMILLES[fam]
    pre = spec['prefixe']
    out = {}
    for k, taille in r2.list(pre):
        n = k[len(pre):]
        if not n or '/' in n:
            continue
        if spec['type'] == 'figes' and n in spec['fichiers']:
            out[n] = int(taille or 0)
        elif spec['type'] == 'dossier' and (spec['regex'].match(n) or n in spec['annexes']):
            out[n] = int(taille or 0)
        elif spec['type'] == 'parties' and spec['regex'].match(n):
            out[n] = int(taille or 0)
    return out


def preferes(noms):
    """{base: nom à lire} — le .jsonl.gz quand les deux formes existent (même règle que partitions_privees)."""
    out = {}
    for n in sorted(noms):
        b = n[:-3] if n.endswith('.gz') else n
        if n.endswith('.gz') or b not in out:
            out[b] = n
    return out


def _dossier_local(racine, fam):
    spec = FAMILLES[fam]
    if spec['type'] == 'dossier':
        return os.path.join(racine, spec['dossier'])
    if spec['type'] == 'parties':
        return os.path.join(racine, PARTS)
    return os.path.join(racine, PREFIXE.rstrip('/'), 'reliques')    # figes : jamais rapatriées dans le dépôt


def locaux(racine, fam):
    """Chemins relatifs des fichiers de la famille présents sur le disque."""
    spec = FAMILLES[fam]
    if spec['type'] == 'entiers':
        return [f for f in spec['fichiers'] if os.path.exists(os.path.join(racine, f))]
    d = _dossier_local(racine, fam)
    if spec['type'] == 'figes' or not os.path.isdir(d):
        return []
    rel = os.path.relpath(d, racine)
    return sorted(f'{rel}/{n}' for n in os.listdir(d) if spec['regex'].match(n))


# ── tirer ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def tirer(r2, fam, racine='.', ecrivain=False, jours=None, mois=None, aujourd_hui=None):
    """Rapatrie la famille. Rend {'coffre', 'ecrits', 'gardes', 'echecs', 'marqueur'}. Une copie locale d'un fichier en
    ajout seul est FUSIONNÉE (jamais une ligne locale perdue) ; un fichier réécrit est remplacé par celui du coffre."""
    spec = FAMILLES[fam]
    st = {'coffre': 0, 'ecrits': 0, 'gardes': 0, 'echecs': 0, 'marqueur': False}
    exclure(racine)
    if spec['type'] == 'figes' or r2 is None:
        return st
    st['marqueur'] = marqueur(r2, fam) is not None
    etat = lire_etat(racine)
    tires = etat.setdefault(fam, {})
    if spec['type'] == 'entiers':
        for rel in spec['fichiers']:
            try:
                got = r2.get_with_etag(cle_entier(rel))
            except Exception:  # noqa: BLE001
                st['echecs'] += 1
                continue
            if got is None:
                tires[rel] = {'etag': None, 'sha256': None}       # absent du coffre : le rédacteur pourra le créer
                continue
            p = os.path.join(racine, rel)
            local = _lire(p)
            neuf = fusion(rel, got[0], local) if est_jsonl(rel) else got[0]
            if neuf != local:
                os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
                r2_io._write_atomic(p, neuf)
                st['ecrits'] += 1
            else:
                st['gardes'] += 1
            if ecrivain:
                r2_io._write_atomic(_base_chemin(racine, rel), got[0])
            tires[rel] = {'etag': got[1], 'sha256': _sha(neuf)}
            st['coffre'] += 1
        ecrire_etat(racine, etat)
        return st
    try:
        au_coffre = liste_coffre(r2, fam)
    except Exception:  # noqa: BLE001 — coffre indisponible : copies locales seulement
        st['echecs'] += 1
        return st
    d = _dossier_local(racine, fam)
    os.makedirs(d, exist_ok=True)
    rel_d = os.path.relpath(d, racine)
    if spec['type'] == 'dossier':
        choix = {n: n for n in au_coffre if spec['regex'].match(n) and _recent(fam, n, jours, mois, aujourd_hui)}
        choix.update({n: n for n in au_coffre if n in spec['annexes']})
    else:
        choix = preferes([n for n in au_coffre if _recent(fam, n, jours, mois, aujourd_hui)])
    for n in sorted(choix.values()):
        p = os.path.join(d, n)
        local = _lire(p)
        try:
            got = r2.get_with_etag(spec['prefixe'] + n)
            if got is None:
                st['echecs'] += 1
                continue
            neuf = got[0] if n in spec.get('annexes', ()) else fusion(n, got[0], local)
        except Exception:  # noqa: BLE001
            st['echecs'] += 1
            continue
        if neuf != local:
            r2_io._write_atomic(p, neuf)
            st['ecrits'] += 1
        else:
            st['gardes'] += 1
        tires[f'{rel_d}/{n}'] = {'etag': got[1], 'sha256': _sha(neuf)}
        st['coffre'] += 1
    ecrire_etat(racine, etat)
    return st


# ── envoyer (rédacteurs) ─────────────────────────────────────────────────────────────────────────────────────────────
def _fusion3(notre, base, leur):
    import coffre as C
    return C.fusion3(notre, base, leur)


def _envoyer_entier(r2, rel, data, vu, racine):
    """Fichier réécrit : If-Match sur la version tirée ; sinon fusion à trois voies ; conflit : coffre gardé."""
    k = cle_entier(rel)
    if est_jsonl(rel):
        return envoyer_ajout(r2, k, rel, data)[0]
    etag = vu.get('etag')
    base = _lire(_base_chemin(racine, rel)) if etag else b''
    for _ in range(ESSAIS):
        try:
            r2.put(k, data, create_only=not etag, if_match=etag or None, content_type=_type(rel))
            return r2.get(k) == data
        except r2_io.PreconditionFailed:
            got = r2.get_with_etag(k)
            if got is None:
                etag, base = None, b''
                continue
            if got[0] == data:
                return True
            fus, ok = _fusion3(data, base or b'', got[0])
            if not ok:
                return False                              # conflit réel : la version du coffre est gardée
            data, base, etag = fus, got[0], got[1]
        except Exception:  # noqa: BLE001
            return False
    return False


def envoyer(r2, fam, racine='.'):
    """Rend (code, bilan). code 1 : coffre absent, marqueur absent ou fichier de ce passage non sauvegardé."""
    spec = FAMILLES[fam]
    st = {'envoyes': 0, 'inchanges': 0, 'ignores': 0, 'echecs': 0}
    etat = lire_etat(racine)
    tires = etat.get(fam) or {}
    changes = []
    for rel in locaux(racine, fam):
        data = _lire(os.path.join(racine, rel)) or b''
        vu = tires.get(rel)
        if vu is not None and vu.get('sha256') == _sha(data):
            st['inchanges'] += 1
        else:
            changes.append((rel, data, vu))
    if spec['type'] == 'entiers' and st['inchanges'] and r2 is not None:
        # passage du rédacteur noté même sans changement (prive/_vu/…, paquet 705 : controle_prive ne le croit pas périmé)
        import coffre as C
        for rel in spec['fichiers']:
            vu = tires.get(rel)
            if vu and vu.get('etag') and vu.get('sha256') == _sha(_lire(os.path.join(racine, rel)) or b''):
                C.vu(r2, rel)
    if not changes:
        return 0, st
    if r2 is None or marqueur(r2, fam) is None:       # avant la migration vérifiée : jamais d'écriture (ordre des lignes)
        st['echecs'] = len(changes)
        return 1, st
    try:
        au_coffre = liste_coffre(r2, fam) if spec['type'] != 'entiers' else {}
    except Exception:  # noqa: BLE001
        st['echecs'] = len(changes)
        return 1, st
    maj_manifeste = {}
    for rel, data, vu in changes:
        nom = os.path.basename(rel)
        if spec['type'] == 'entiers':
            if vu is None:
                try:
                    present = r2.get_with_etag(cle_entier(rel)) is not None
                except Exception:  # noqa: BLE001
                    present = True
                if present:                           # pas tiré dans ce run : jamais par-dessus le coffre
                    st['ignores'] += 1
                    continue
                vu = {'etag': None}
            ok = _envoyer_entier(r2, rel, data, vu, racine)
            if ok:
                got = r2.get_with_etag(cle_entier(rel))
                if got is not None:
                    if got[0] != data:                # fusionné avec un autre passage : la copie locale le reprend
                        r2_io._write_atomic(os.path.join(racine, rel), got[0])
                    r2_io._write_atomic(_base_chemin(racine, rel), got[0])
                    tires[rel] = {'etag': got[1], 'sha256': _sha(got[0])}
        else:
            if vu is None and nom in au_coffre and nom in spec.get('annexes', ()):
                st['ignores'] += 1
                continue
            ok, v, etag = envoyer_ajout(r2, spec['prefixe'] + nom, nom, data)
            if ok:
                if v != data:                         # fusionné avec un autre passage : la copie locale le reprend
                    r2_io._write_atomic(os.path.join(racine, rel), v)
                tires[rel] = {'etag': etag, 'sha256': _sha(v)}
                man = spec.get('manifeste')
                if man and r2_io.FAMILIES[man]['regex'].match(nom):
                    maj_manifeste[nom] = r2_io.entry_for(man, nom, v, etag, len(lignes(nom, v)))
        st['envoyes' if ok else 'echecs'] += 1
    if maj_manifeste:
        try:
            r2_io.save_manifest(r2, spec['manifeste'], maj_manifeste)
        except Exception:  # noqa: BLE001 — copies au coffre, vérifiées ; le manifeste suivra au passage suivant
            st['echecs'] += 1
    etat[fam] = tires
    ecrire_etat(racine, etat)
    return (1 if st['echecs'] else 0), st


def etat(r2, fams, racine='.'):
    out = {'familles': len(fams), 'migrees': 0, 'coffre': 0, 'octets': 0, 'locaux': 0}
    for f in fams:
        out['locaux'] += len(locaux(racine, f))
        if r2 is None:
            continue
        out['migrees'] += int(marqueur(r2, f) is not None)
        if FAMILLES[f]['type'] != 'entiers':
            try:
                L = liste_coffre(r2, f)
            except Exception:  # noqa: BLE001
                continue
            out['coffre'] += len(L)
            out['octets'] += sum(L.values())
    return out


# ── journaux de preuve : retrait du seul champ pin_cotes (paquet 1111) ──────────────────────────────────────────────
_PIN = re.compile(r'"pin_cotes"\s*:\s*')


def _fin_valeur(t, i):
    """Index juste après la valeur JSON qui commence en t[i] (liste, objet, nombre, null…)."""
    v, j = json.JSONDecoder().raw_decode(t, i)
    return v, j


def retirer_pin_cotes_ligne(ligne):
    """Retire la clé pin_cotes d'une ligne JSON quand sa valeur n'est pas nulle ; tout le reste est gardé OCTET POUR
    OCTET (texte, ordre des clés, espaces). Rend (ligne, retiré ?). Vérifié : l'objet relu est l'objet d'origine sans
    cette clé ; sinon la ligne est rendue telle quelle (ValueError)."""
    m = _PIN.search(ligne)
    if not m:
        return ligne, False
    v, fin = _fin_valeur(ligne, m.end())
    if v is None:
        return ligne, False                           # « null » : aucune valeur, la ligne ne change pas
    debut = m.start()
    avant = ligne[:debut].rstrip()
    if avant.endswith(','):                           # « , "pin_cotes": [...] »
        coupe_debut = len(avant) - 1
        coupe_fin = fin
    else:                                             # première clé : « "pin_cotes": [...], »
        coupe_debut = debut
        reste = ligne[fin:]
        sep = len(reste) - len(reste.lstrip())
        coupe_fin = fin + sep + (1 if reste.lstrip().startswith(',') else 0)
        reste2 = ligne[coupe_fin:]
        coupe_fin += len(reste2) - len(reste2.lstrip(' '))
    neuf = ligne[:coupe_debut] + ligne[coupe_fin:]
    a, b = json.loads(ligne), json.loads(neuf)
    a.pop('pin_cotes', None)
    if a != b or list(a) != list(b):
        raise ValueError('retrait de pin_cotes non vérifiable')
    return neuf, True


def retirer_pin_cotes_texte(texte):
    """(texte, nombre de lignes changées) — lignes séparées par « \\n », sauts de ligne gardés."""
    out, n = [], 0
    for l in texte.split('\n'):
        if '"pin_cotes"' in l:
            l2, ch = retirer_pin_cotes_ligne(l)
            n += int(ch)
            out.append(l2)
        else:
            out.append(l)
    return '\n'.join(out), n


# ── ligne de commande ────────────────────────────────────────────────────────────────────────────────────────────────
def _opt(argv, nom):
    if nom in argv[:-1]:
        try:
            return int(argv[argv.index(nom) + 1])
        except ValueError:
            return None
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    action = argv[0] if argv else ''
    if action not in ('verrou', 'tirer', 'envoyer', 'etat'):
        print(__doc__)
        return 2
    try:
        fams = familles(argv[1]) if action != 'etat' else (familles(argv[1]) if len(argv) > 1 and not argv[1].startswith('-')
                                                             else list(FAMILLES))
    except (ValueError, IndexError):
        print(__doc__)
        return 2
    r2 = r2_io.client(quiet=True)
    R = '' if r2 else ', R2 absent'
    if action == 'verrou':
        ok = verrou(r2, fams)
        print(f"Relevés privés{R} : {len(fams)} famille(s), migration {'vérifiée' if ok else 'PAS encore vérifiée'} — "
              f"{'écriture permise' if ok else 'écriture sautée à ce passage (rien n est perdu)'}")
        return 0 if ok else 1
    if action == 'etat':
        e = etat(r2, fams)
        print(f"Relevés privés{R} : {e['migrees']}/{e['familles']} famille(s) migrée(s), {e['coffre']} partition(s) au "
              f"coffre ({e['octets'] / 1e6:.1f} Mo), {e['locaux']} fichier(s) sur ce runner")
        return 0
    if action == 'tirer':
        ecrivain = '--ecrivain' in argv
        tot = {'coffre': 0, 'ecrits': 0, 'gardes': 0, 'echecs': 0}
        marques = 0
        for f in fams:
            st = tirer(r2, f, '.', ecrivain, _opt(argv, '--jours'), _opt(argv, '--mois'))
            for k in tot:
                tot[k] += st[k]
            marques += int(st['marqueur'])
        print(f"Relevés privés{R} : {tot['coffre']} fichier(s) du coffre, {tot['ecrits']} écrit(s) sur ce runner, "
              f"{tot['gardes']} déjà à jour, {tot['echecs']} échec(s), {marques}/{len(fams)} marqueur(s) de migration")
        if r2 is None or tot['echecs'] or marques < len(fams):
            print("::warning::relevés privés : coffre R2 indisponible, incomplet ou pas encore migré — lecture partielle")
            if ecrivain:
                print("::warning::relevés privés : écriture sautée à ce passage (rien n'est perdu, reprise au passage suivant)")
                return 1
        return 0
    code = 0
    tot = {'envoyes': 0, 'inchanges': 0, 'ignores': 0, 'echecs': 0}
    for f in fams:
        c, st = envoyer(r2, f, '.')
        code = max(code, c)
        for k in tot:
            tot[k] += st[k]
    print(f"Relevés privés{R} : {tot['envoyes']} fichier(s) envoyé(s) et vérifié(s) au coffre, {tot['inchanges']} "
          f"inchangé(s), {tot['ignores']} non tiré(s) dans ce run (jamais envoyés par-dessus le coffre), "
          f"{tot['echecs']} échec(s)")
    if code:
        print(f"::error::relevés privés : {tot['echecs']} fichier(s) de ce passage NON sauvegardé(s) au coffre (ou "
              f"migration pas encore vérifiée) — rien n'est écrasé ; reprise au passage suivant")
    return code


if __name__ == '__main__':
    sys.exit(main())
