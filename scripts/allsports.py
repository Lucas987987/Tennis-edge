#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
allsports.py — client d'AllSportsApi (RapidAPI, allsportsapi2.p.rapidapi.com), 26/11/2026.

Même auteur et mêmes réponses que TennisApi, avec son propre quota : formule Pro (requêtes
illimitées, 6 par seconde) activée par Lucas le 26/11/2026 pour un mois, puis retour possible
à la formule gratuite (100 par jour). Le quota de TennisApi n'est jamais touché.
1071 : en formule gratuite, chaque requête passe par le budget du jour (allsports_budget.py).

  • 5 requêtes par seconde au plus (pause entre deux requêtes) ;
  • un 429 (trop rapide) : une pause de 3 s et UNE nouvelle tentative ;
  • 401/403 (abonnement absent) ou quota restant ≤ réserve : arrêt propre (Arret) ;
  • budget de temps : arrêt propre quand il est dépassé, pour laisser le temps de publier.
Le journal ne montre jamais la clé.
"""
import datetime as dt
import gzip
import json
import os
import time
import urllib.error
import urllib.request

HOTE = 'allsportsapi2.p.rapidapi.com'
PAUSE = float(os.environ.get('ALLSPORTS_PAUSE', '0.2'))
RESERVE = int(os.environ.get('ALLSPORTS_RESERVE', '20'))


# 1033 (Lucas, 15/12/2026 : « on ne gardera pas la formule Pro » après le ~26/12) — la formule gratuite donne 100
# requêtes PAR JOUR, partagées entre le tennis de table, le badminton et les absents du foot (budget de 30, 1012).
# À partir de FIN_PRO (date UTC), tout bascule de lui-même, sans rien toucher :
#   • les collectes d'historique (feuilles anciennes, stats de l'année, tours du tennis de table) s'arrêtent ;
#   • la collecte quotidienne du tennis de table ne demande plus que les deux ligues suivies (International, Pologne) ;
#   • les pronostics du tennis de table et du badminton ne passent plus qu'une heure sur 3 (creneau_gratuit) ;
#   • un lancement à la main (workflow_dispatch) passe toujours.
# Budget estimé par jour : pronostics TT ≤ 32, badminton ≤ 16, foot ≤ 30, collectes ≤ 12 — sous les 100.
# Pro reprise ? Repousser FIN_PRO (ici, ou la variable ALLSPORTS_FIN_PRO).
# 1071 (18/12/2026, Lucas : « Adapte le ping pong et le badminton ») : la formule se décide maintenant ainsi (formule()) :
#   1. la variable de dépôt ALLSPORTS_FORMULE (pro | basic), si elle existe ;
#   2. sinon « basic » dès qu'une réponse a montré une limite de 100 requêtes par jour ou moins (en-tête
#      x-ratelimit-requests-limit, gardé au coffre par allsports_budget.py) ;
#   3. sinon la date : « basic » à partir du 27/12/2026 (la formule Pro court jusqu'au ~26/12 inclus).
# En formule gratuite, chaque requête passe par le budget du jour (allsports_budget.py : parts par consommateur,
# réserve de 10 %, alerte privée) ; en formule Pro, rien ne change.
FIN_PRO_DEFAUT = '2026-12-27'
FIN_PRO = os.environ.get('ALLSPORTS_FIN_PRO') or FIN_PRO_DEFAUT
DETECTION = {'basic': False, 'charge': False}     # 1071 : limite ≤ 100 vue dans un en-tête (ce passage ou gardée)
GRATUITE = ('basic', 'gratuite', 'gratuit', 'free')


def _maintenant(m=None):
    return m or dt.datetime.now(dt.timezone.utc)


def _detection_gardee():
    """1071 : la détection d'une limite ≤ 100 gardée au coffre (lue une fois par passage, seulement dans un workflow
    qui l'a demandé : ALLSPORTS_BUDGET_R2=1 ; jamais dans les tests)."""
    if not DETECTION['charge']:
        DETECTION['charge'] = True
        if os.environ.get('ALLSPORTS_BUDGET_R2') == '1':
            try:
                import allsports_budget as AB
                etat, _ = AB.lire(AB.store_depuis_env())
                DETECTION['basic'] = DETECTION['basic'] or bool(etat.get('basic_detecte'))
            except Exception:  # noqa: BLE001 — jamais bloquant
                pass
    return DETECTION['basic']


def formule(maintenant=None):
    """1071 : « pro » ou « basic » (variable ALLSPORTS_FORMULE, puis limite détectée, puis date)."""
    f = (os.environ.get('ALLSPORTS_FORMULE') or '').strip().lower()
    if f == 'pro':
        return 'pro'
    if f in GRATUITE:
        return 'basic'
    if _detection_gardee():
        return 'basic'
    return 'basic' if _maintenant(maintenant).date().isoformat() >= (os.environ.get('ALLSPORTS_FIN_PRO') or FIN_PRO) else 'pro'


def formule_gratuite(maintenant=None):
    return formule(maintenant) == 'basic'


def creneau_gratuit(toutes_les, minute_cron, maintenant=None, evenement=None):
    """Vrai si ce passage a droit à l'API. En formule gratuite : une heure sur « toutes_les » (UTC 0 h, 3 h, 6 h…).
    Un run planifié à h:minute_cron que GitHub retarde dans l'heure suivante garde son créneau ; le run suivant, qui
    ne part jamais avant (h+1):minute_cron, ne l'a pas — sans état à garder."""
    m = _maintenant(maintenant)
    if (evenement if evenement is not None else os.environ.get('GITHUB_EVENT_NAME')) == 'workflow_dispatch':
        return True
    if not formule_gratuite(m) or toutes_les <= 1:
        return True
    h = m.hour % toutes_les
    return h == 0 or (h == 1 and m.minute < minute_cron)


def historique_arrete(nom, maintenant=None, journal=print):
    """Collectes d'historique : arrêtées en formule gratuite (elles mangeraient le quota du jour)."""
    if formule_gratuite(maintenant):
        f = (os.environ.get('ALLSPORTS_FORMULE') or '').strip().lower()
        pourquoi = ('variable ALLSPORTS_FORMULE' if f in GRATUITE else 'limite de 100 par jour détectée' if DETECTION['basic']
                    else f"depuis le {os.environ.get('ALLSPORTS_FIN_PRO') or FIN_PRO}")      # 1071 : la raison
        journal(f'{nom} : formule gratuite ({pourquoi}) — collecte de l\'historique arrêtée, aucune requête')
        return True
    return False


class Arret(Exception):
    pass


class Client:
    def __init__(self, cle, minutes=None, reserve=RESERVE, ouvrir=None, pause=PAUSE, horloge=time.monotonic,
                 dormir=time.sleep, hote=None, budget=None, consommateur=None):
        self.cle, self.reserve, self.pause = cle, reserve, pause
        # 1071 : le budget du jour (allsports_budget.Budget) ; sans budget donné, créé au premier appel pour cet hôte
        # (consommateur : celui donné, ALLSPORTS_CONSOMMATEUR, ou le nom du script). Une autre API : aucun budget.
        self.budget, self.consommateur, self._budget_pret = budget, consommateur, budget is not None
        self.hote = hote or HOTE          # 1012 : une autre API du même fournisseur (son propre quota), sans toucher au code
        self.ouvrir = ouvrir or urllib.request.urlopen
        self.horloge, self.dormir = horloge, dormir
        self.fin = horloge() + minutes * 60 if minutes else None
        self.n, self.restant, self.codes, self.octets, self.dernier = 0, None, {}, 0, None

    def _une(self, chemin):
        if self.dernier is not None and self.pause:
            attente = self.pause - (self.horloge() - self.dernier)
            if attente > 0:
                self.dormir(attente)
        self.dernier = self.horloge()
        self.n += 1
        req = urllib.request.Request(f"https://{self.hote}{chemin}", headers={
            'X-RapidAPI-Key': self.cle, 'X-RapidAPI-Host': self.hote, 'Accept': 'application/json'})
        brut, ent = b'', {}
        try:
            with self.ouvrir(req, timeout=40) as r:
                code = r.status
                ent = {k.lower(): v for k, v in dict(r.headers).items()}
                brut = r.read()
        except urllib.error.HTTPError as e:
            code = e.code
            ent = {k.lower(): v for k, v in dict(e.headers or {}).items()}
        except Exception as e:  # noqa: BLE001
            code = type(e).__name__
        self.codes[code] = self.codes.get(code, 0) + 1
        self.octets += len(brut or b'')
        try:
            self.restant = int(ent.get('x-ratelimit-requests-remaining'))
        except (TypeError, ValueError):
            pass
        if self.budget is not None:
            self.budget.noter(ent, code)          # 1071 : compte du jour, recalé sur les en-têtes x-ratelimit-*
        return code, brut

    def _budget(self):
        """1071 : le budget du jour, créé une fois (jamais bloquant : sans module ou sans coffre, rien ne change)."""
        if not self._budget_pret:
            self._budget_pret = True
            if self.hote == HOTE:
                try:
                    import allsports_budget as AB
                    self.budget = AB.depuis_env(self.consommateur)
                except Exception:  # noqa: BLE001
                    self.budget = None
        return self.budget

    def _permis(self):
        b = self._budget()
        if b is not None:
            ok, raison = b.autoriser()
            if not ok:
                raise Arret(raison)

    def get(self, chemin):
        """(code, json | None). Lève Arret (temps écoulé, abonnement absent, quota bas)."""
        if self.fin is not None and self.horloge() >= self.fin:
            raise Arret('temps du passage écoulé')
        if self.restant is not None and self.restant <= self.reserve:
            raise Arret(f'quota restant {self.restant} ≤ réserve {self.reserve}')
        self._permis()                            # 1071 : formule gratuite → part du consommateur et réserve
        code, brut = self._une(chemin)
        if code == 429:
            self.dormir(3)
            self._permis()
            code, brut = self._une(chemin)
        if code in (401, 403):
            raise Arret(f'{code} : abonnement absent ou clé refusée')
        if code == 429:
            raise Arret('429 répété : limite de requêtes')
        try:
            return code, (json.loads(brut.decode('utf-8', 'replace')) if brut else None)
        except ValueError:
            return code, None

    def bilan(self):
        return (f"{self.n} requêtes, codes {dict(sorted((str(k), v) for k, v in self.codes.items()))}, "
                f"{self.octets / 1e6:.1f} Mo, quota restant {self.restant}")


def lire_jsonl(p):
    try:
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            return [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError):
        return None


def ecrire_jsonl(p, lignes):
    """Écrit un .jsonl.gz reproductible (mtime 0), seulement si le contenu change."""
    os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
    txt = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n' for r in lignes)
    try:
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            if f.read() == txt:
                return False
    except OSError:
        pass
    with open(p + '.tmp', 'wb') as raw:
        with gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as g:
            g.write(txt.encode('utf-8'))
    os.replace(p + '.tmp', p)
    return True
