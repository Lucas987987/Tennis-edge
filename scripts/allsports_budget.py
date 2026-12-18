#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
allsports_budget.py — BUDGET DU JOUR D'ALLSPORTSAPI EN FORMULE GRATUITE (paquet 1071, 18/12/2026, Lucas : « Adapte le
ping pong et le badminton » pour que le site continue de fonctionner avec la formule gratuite).

LA FORMULE (allsports.formule) :
  • variable de dépôt ALLSPORTS_FORMULE = pro | basic : elle décide, toujours ;
  • sans elle : « basic » dès que l'en-tête x-ratelimit-requests-limit d'une réponse vaut 100 ou moins (vu une fois,
    gardé au coffre : basic_detecte), sinon « basic » à partir du 27/12/2026 (ALLSPORTS_FIN_PRO), « pro » avant.
  En formule Pro, ce module ne refuse rien et n'écrit rien (sauf la détection d'une limite ≤ 100) : rien ne change.

LE COMPTE (formule gratuite) : un seul fichier au coffre R2 privé, prive/allsports/quota.json, partagé par tous les
workflows (ALLSPORTS_BUDGET_R2=1 ; sans coffre, compte en mémoire pour le seul passage). Il tient les requêtes de la
période en cours par consommateur, et se recale sur les en-têtes de chaque réponse : x-ratelimit-requests-limit (la
limite), -remaining (le restant réel : ce que RapidAPI a compté en plus de nos comptes devient « externe ») et -reset
(secondes avant la remise à zéro). Remise à zéro : à l'heure donnée par -reset quand RapidAPI l'envoie (non vérifiable
d'ici : pas de réseau), sinon au changement de jour UTC. Écriture à chaque requête, avec contrôle de version (ETag) :
deux workflows en même temps ne s'écrasent pas.

RÉPARTITION (écrite AVANT le code ; parts en % de la limite du jour, 100 en formule gratuite), par priorité :
  (a) priorité 1 — le site du tennis de table et du badminton (programme du jour, résultats des matchs publiés, matchs
      offerts, et la collecte quotidienne de la veille qui nourrit l'Elo) :
        tt_pronostics 31 · bad_pronostics 20 · tt_collecte 6 · bad_collecte 3            = 60
  (b) priorité 2 — direct : il n'existe pas de direct du tennis de table ni du badminton (pas de point par point chez
      ce fournisseur, voir workers/algo/notifs.js, paquet 510) : direct 0
  (c) priorité 3 — absents du foot (foot/absents_foot.py, même fournisseur) : foot_absents 30
  (d) priorité 4 — collectes d'historique (feuilles anciennes, stats de l'année, tours du tennis de table), sondes :
      historique 0 — ARRÊTÉES en formule gratuite (le code reste ; ALLSPORTS_FORMULE=pro les relance)
  Réserve jamais dépensée : 10 (10 %). Total : 60 + 0 + 30 + 0 + 10 = 100.
  Une requête est refusée si son consommateur a dépensé sa part, ou si le restant estimé (limite − nos requêtes −
  externe) ne couvre plus la réserve PLUS ce qui reste des parts des priorités supérieures (un consommateur moins
  prioritaire ne peut jamais manger la part du site, même quand d'autres usages ont pris des requêtes).
  Consommateur : ALLSPORTS_CONSOMMATEUR (workflow), sinon le nom du script, sinon « historique ».

ALERTE : si le budget du jour est épuisé avant 20 h (heure de Paris) — le restant ne couvre plus la réserve, ou la part
d'un consommateur du site est dépensée — un message part sur le Telegram PRIVÉ, une fois par jour. Ni le message ni le
journal ne contiennent de nom de joueur ou d'équipe (des comptes seulement), jamais la clé.

Usage (workflow) : python scripts/allsports_budget.py creneau <toutes_les> <minute_cron>  → « passe=1 » ou « passe=0 »
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CLE = 'prive/allsports/quota.json'
LIMITE_BASIC = 100
RESERVE_PCT = 10
HEURE_ALERTE = 20                       # heure de Paris : épuisé avant → alerte
# 1071 : la répartition ci-dessus — {consommateur: (priorité, part en % de la limite du jour)}
PARTS = {
    'tt_pronostics': (1, 31),
    'bad_pronostics': (1, 20),
    'tt_collecte': (1, 6),
    'bad_collecte': (1, 3),
    'direct': (2, 0),
    'foot_absents': (3, 30),
    'historique': (4, 0),
}
SCRIPTS = {'pronostics_tt': 'tt_pronostics', 'pronostics_badminton': 'bad_pronostics',
           'collecte_tennis_de_table': 'tt_collecte', 'collecte_badminton': 'bad_collecte',
           'absents_foot': 'foot_absents'}
try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo('Europe/Paris')
except Exception:  # noqa: BLE001 — sans base des fuseaux : heure d'hiver
    PARIS = dt.timezone(dt.timedelta(hours=1))


def consommateur_par_defaut(environ=None, argv0=None):
    environ = os.environ if environ is None else environ
    c = (environ.get('ALLSPORTS_CONSOMMATEUR') or '').strip()
    if c:
        return c
    nom = os.path.splitext(os.path.basename(argv0 if argv0 is not None else (sys.argv[0] if sys.argv else '')))[0]
    return SCRIPTS.get(nom, 'historique')


def part_de(consommateur, limite=LIMITE_BASIC):
    _, pct = PARTS.get(consommateur, PARTS['historique'])
    return int(limite * pct // 100)


def store_depuis_env(environ=None):
    """Le coffre R2 privé si le workflow l'a demandé (ALLSPORTS_BUDGET_R2=1), sinon None (compte en mémoire)."""
    environ = os.environ if environ is None else environ
    if environ.get('ALLSPORTS_BUDGET_R2') != '1':
        return None
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001 — jamais bloquant
        return None


def _entier(ent, *noms):
    for n in noms:
        try:
            return int(float(ent[n]))
        except (KeyError, TypeError, ValueError):
            pass
    return None


def _iso(m):
    return m.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def etat_vide(m):
    return {'periode': m.astimezone(dt.timezone.utc).date().isoformat(), 'reset_le': None, 'limite': None,
            'restant': None, 'releve_le': None, 'par': {}, 'refus': {}, 'externe': 0, 'basic_detecte': None,
            'alerte': None}


def lire(store, cle=CLE):
    """(état, etag) — état {} si absent ou illisible."""
    if store is None:
        return {}, None
    try:
        if hasattr(store, 'get_with_etag'):
            got = store.get_with_etag(cle)
            brut, etag = (got if got else (None, None))
        else:
            brut, etag = store.get(cle), None
        return (json.loads(brut) if brut else {}), etag
    except Exception:  # noqa: BLE001 — coffre illisible : on repart d'un compte vide (l'en-tête recale)
        return {}, None


def rouler(etat, m):
    """Change de période si la remise à zéro est passée (heure de l'en-tête -reset, sinon jour UTC). Garde la limite et
    la détection. Renvoie l'état (nouveau dict si la période change)."""
    if not etat:
        return etat_vide(m)
    reset = etat.get('reset_le')
    if reset:
        nouvelle = m.timestamp() >= float(reset)
    else:
        nouvelle = etat.get('periode') != m.astimezone(dt.timezone.utc).date().isoformat()
    if not nouvelle:
        return etat
    neuf = etat_vide(m)
    neuf['limite'], neuf['basic_detecte'] = etat.get('limite'), etat.get('basic_detecte')
    if reset:                                   # prochaine remise prévue 24 h plus tard (l'en-tête la recalera)
        r = float(reset)
        while r <= m.timestamp():
            r += 86400
        neuf['reset_le'] = r
    return neuf


class Budget:
    """Compte des requêtes d'un consommateur, partagé au coffre. autoriser() avant chaque requête, noter() après."""

    def __init__(self, consommateur, store=None, maintenant=None, envoyer=None, journal=print, cle=CLE,
                 formule=None):
        self.consommateur = consommateur
        self.store, self.cle = store, cle
        self._maintenant = maintenant or (lambda: dt.datetime.now(dt.timezone.utc))
        self.envoyer = envoyer
        self.journal = journal
        self._formule = formule                 # forcer (tests) ; sinon allsports.formule()
        self.n = 0                              # requêtes de ce passage
        self.refus = 0
        brut, self.etag = lire(store, cle)
        self.etat = rouler(brut, self._maintenant())
        self._delta = {'par': {}, 'refus': {}}
        self._a_ecrire = False
        if self.etat.get('basic_detecte'):
            self._detection(True)

    # ------------------------------------------------------------------ formule
    def _detection(self, oui):
        try:
            import allsports as AS
            AS.DETECTION['basic'] = bool(oui)
            AS.DETECTION['charge'] = True
        except Exception:  # noqa: BLE001
            pass

    def formule(self):
        if self._formule:
            return self._formule
        import allsports as AS
        return AS.formule(self._maintenant())

    def basic(self):
        return self.formule() == 'basic'

    # ------------------------------------------------------------------ calculs
    def limite_jour(self):
        lim = self.etat.get('limite')
        return lim if isinstance(lim, int) and 0 < lim <= LIMITE_BASIC else LIMITE_BASIC

    def utilises(self):
        return sum(int(v) for v in (self.etat.get('par') or {}).values()) + int(self.etat.get('externe') or 0)

    def restant_estime(self):
        return self.limite_jour() - self.utilises()

    def reserve(self):
        return int(math.ceil(self.limite_jour() * RESERVE_PCT / 100))

    def proteges(self, consommateur=None):
        """Ce qui reste des parts des consommateurs PLUS prioritaires (jamais mangé par un moins prioritaire)."""
        p = PARTS.get(consommateur or self.consommateur, PARTS['historique'])[0]
        par = self.etat.get('par') or {}
        return sum(max(0, part_de(c, self.limite_jour()) - int(par.get(c, 0)))
                   for c, (pq, _) in PARTS.items() if pq < p)

    # ------------------------------------------------------------------ avant / après une requête
    def autoriser(self):
        """(vrai, '') ou (faux, raison). En formule Pro : toujours vrai."""
        m = self._maintenant()
        etat = rouler(self.etat, m)
        if etat is not self.etat:
            self.etat, self._a_ecrire = etat, True
        if not self.basic():
            return True, ''
        c = self.consommateur
        part = part_de(c, self.limite_jour())
        deja = int((self.etat.get('par') or {}).get(c, 0))
        if deja >= part:
            raison = (f'formule gratuite : {c} arrêté (aucune part)' if part == 0
                      else f'formule gratuite : part du jour de {c} dépensée ({deja}/{part})')
            return self._refuser(raison, global_=False, part=part)
        if self.restant_estime() - self.reserve() - self.proteges() <= 0:
            return self._refuser(f'formule gratuite : budget du jour épuisé (restant estimé {self.restant_estime()}, '
                                 f'réserve {self.reserve()}, parts prioritaires {self.proteges()})', global_=True,
                                 part=part)
        return True, ''

    def _refuser(self, raison, global_, part):
        c = self.consommateur
        self.refus += 1
        self.etat.setdefault('refus', {})[c] = int(self.etat['refus'].get(c, 0)) + 1
        self._delta['refus'][c] = self._delta['refus'].get(c, 0) + 1
        prio = PARTS.get(c, PARTS['historique'])[0]
        if part > 0 and (global_ or prio == 1):
            self.alerter(raison)
        self.sauver()
        return False, raison

    def noter(self, entetes=None, code=None):
        """Une requête partie : la compter, lire les en-têtes x-ratelimit-*, se recaler, écrire (formule gratuite)."""
        m = self._maintenant()
        etat = rouler(self.etat, m)
        if etat is not self.etat:
            self.etat = etat
        c = self.consommateur
        self.n += 1
        self.etat.setdefault('par', {})[c] = int(self.etat['par'].get(c, 0)) + 1
        self._delta['par'][c] = self._delta['par'].get(c, 0) + 1
        ent = {str(k).lower(): v for k, v in (entetes or {}).items()}
        lim = _entier(ent, 'x-ratelimit-requests-limit')
        rest = _entier(ent, 'x-ratelimit-requests-remaining')
        reset = _entier(ent, 'x-ratelimit-requests-reset')
        avant = bool(self.etat.get('basic_detecte'))
        if lim is not None and lim > 0:
            self.etat['limite'] = lim
            if lim <= LIMITE_BASIC and not avant:
                self.etat['basic_detecte'] = _iso(m)
                self._detection(True)
                self.journal(f'allsports : limite du fournisseur {lim} par jour — formule gratuite détectée')
            elif lim > LIMITE_BASIC and avant:
                self.etat['basic_detecte'] = None
                self._detection(False)
        if rest is not None:
            self.etat['restant'] = rest
            self.etat['releve_le'] = _iso(m)
            if lim is not None and lim > 0:
                nos = sum(int(v) for v in self.etat['par'].values())
                self.etat['externe'] = max(0, (lim - rest) - nos)     # ce que RapidAPI a compté en plus de nous
        if reset is not None and reset >= 0:
            self.etat['reset_le'] = m.timestamp() + reset
        if self.basic() or bool(self.etat.get('basic_detecte')) != avant:
            self.sauver()
        else:
            self._a_ecrire = True

    # ------------------------------------------------------------------ alerte
    def alerter(self, raison):
        m = self._maintenant()
        p = m.astimezone(PARIS)
        if p.hour >= HEURE_ALERTE or self.etat.get('alerte') == self.etat.get('periode'):
            return False
        self.etat['alerte'] = self.etat.get('periode')
        par = self.etat.get('par') or {}
        lim = self.limite_jour()
        parts = ', '.join(f'{c} {int(par.get(c, 0))}/{part_de(c, lim)}' for c in PARTS if part_de(c, lim) or par.get(c))
        rest = self.etat.get('restant')
        texte = (f"⚠️ AllSportsApi (formule gratuite) : budget du jour épuisé à {p.strftime('%H h %M')} (Paris).\n"
                 f"{raison}.\nUtilisé : {parts} ; externe {int(self.etat.get('externe') or 0)} ; "
                 f"restant d'après RapidAPI : {rest if rest is not None else '?'}/{lim}.\n"
                 f"Le site garde ses derniers pronostics et bilans ; reprise à la remise à zéro du quota.")
        envoyer = self.envoyer or envoyer_telegram
        try:
            ok = envoyer(texte)
        except Exception:  # noqa: BLE001 — jamais bloquant
            ok = False
        self.journal('allsports : budget du jour épuisé avant 20 h — alerte privée '
                     + ('envoyée' if ok else 'non envoyée'))
        return True

    # ------------------------------------------------------------------ coffre
    def sauver(self):
        """Écrit le compte au coffre (contrôle de version : en cas de course, relit, ajoute NOS requêtes, réécrit)."""
        self._a_ecrire = False
        if self.store is None:
            self._delta = {'par': {}, 'refus': {}}
            return True
        for _ in range(5):
            try:
                if hasattr(self.store, 'get_with_etag'):
                    kw = {'if_match': self.etag} if self.etag else {'create_only': True}
                    self.etag = self.store.put(self.cle, self._json(), content_type='application/json', **kw)
                else:
                    self.store.put(self.cle, self._json(), content_type='application/json')
                self._delta = {'par': {}, 'refus': {}}
                return True
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ != 'PreconditionFailed':
                    self.journal(f'allsports : compte du jour non écrit au coffre ({type(e).__name__})')
                    return False
                self._fusionner()
        self.journal('allsports : compte du jour non écrit au coffre (courses répétées)')
        return False

    def _fusionner(self):
        """Course perdue : l'état distant + nos requêtes non encore écrites ; l'en-tête le plus récent gagne."""
        distant, self.etag = lire(self.store, self.cle)
        distant = rouler(distant, self._maintenant())
        mien = self.etat
        for k in ('par', 'refus'):
            d = distant.setdefault(k, {})
            if distant.get('periode') == mien.get('periode'):
                for c, v in self._delta[k].items():
                    d[c] = int(d.get(c, 0)) + v
        if distant.get('periode') == mien.get('periode') and str(mien.get('releve_le') or '') > str(distant.get('releve_le') or ''):
            for k in ('restant', 'releve_le', 'externe', 'limite', 'reset_le'):
                distant[k] = mien.get(k)
        if mien.get('alerte') and mien.get('alerte') == distant.get('periode'):
            distant['alerte'] = mien['alerte']
        distant['basic_detecte'] = mien.get('basic_detecte') if mien.get('basic_detecte') is not None else distant.get('basic_detecte')
        self.etat = distant

    def _json(self):
        e = dict(self.etat, maj=_iso(self._maintenant()))
        return json.dumps(e, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')

    def fin(self):
        """Fin du passage : écrit ce qui reste à écrire (détection, remise à zéro), renvoie la ligne du journal."""
        if self._a_ecrire and self.basic():
            self.sauver()
        return self.bilan()

    def bilan(self):
        """Une ligne pour le journal Actions : des comptes seulement."""
        f = self.formule()
        if f != 'basic':
            return f'budget AllSportsApi : formule {f}, aucune limite appliquée ({self.n} requêtes ce passage)'
        c = self.consommateur
        par = self.etat.get('par') or {}
        rest = self.etat.get('restant')
        return (f"budget AllSportsApi : formule basic · {c} {int(par.get(c, 0))}/{part_de(c, self.limite_jour())} "
                f"aujourd'hui ({self.n} ce passage, {self.refus} refus) · tous {self.utilises()}/{self.limite_jour()} "
                f"(réserve {self.reserve()}) · restant RapidAPI {rest if rest is not None else '?'}")


def depuis_env(consommateur=None, store=None, journal=print):
    """Le budget d'un passage de workflow : consommateur et coffre lus dans l'environnement."""
    return Budget(consommateur or consommateur_par_defaut(), store=store if store is not None else store_depuis_env(),
                  journal=journal)


def envoyer_telegram(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        return False
    corps = urllib.parse.urlencode({'chat_id': chat, 'text': texte}).encode('utf-8')
    try:
        with urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=corps, timeout=20) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001 — jamais bloquant
        return False


def main(argv):
    """creneau <toutes_les> <minute_cron> : « passe=1 » si ce passage a droit à l'API (pour $GITHUB_OUTPUT)."""
    if len(argv) >= 4 and argv[1] == 'creneau':
        import allsports as AS
        ok = AS.creneau_gratuit(int(argv[2]), int(argv[3]))
        print(f'passe={1 if ok else 0}')
        print(f'allsports : formule {AS.formule()} — ' + ('passage permis' if ok else 'hors créneau, rien de demandé'),
              file=sys.stderr)
        return 0
    print('usage : allsports_budget.py creneau <toutes_les> <minute_cron>', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
