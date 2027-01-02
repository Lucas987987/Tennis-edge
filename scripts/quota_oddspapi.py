#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
quota_oddspapi.py — LE QUOTA COMMUN DU FOURNISSEUR DE PRIX. Paquet 1072 (18/12/2026, Lucas : « Ok revois le quota
oddspapi »).

Une seule clé d'API, un seul forfait mensuel (50 000 requêtes par période : health_check.py, courbes_couverture.json ;
la période se renouvelle à la date que donnent les en-têtes de réponse, x-ratelimit-requests-reset — relevé du
11/12/2026 : le 20/12 vers 12 h 28 UTC), partagé par le tennis, le basket et, à partir du 26/12/2026, le foot. Avant ce
paquet, chaque consommateur gardait SA mémoire du quota (capture_state.json, courbes_couverture.json,
api_quota_state.json, prive/basket/cotes/quota.json, prive/selection/cotes/quota.json) et aucun ne savait ce que les
autres dépensaient. Ce module est la MÉMOIRE UNIQUE et la RÈGLE DE PARTAGE.

RÈGLE ÉCRITE AVANT LE CODE
  1. Mémoire : prive/basket/cotes/quota.json, au coffre R2 privé (le fichier que lisaient déjà le suivi du basket et le
     relevé de la sélection : on le FUSIONNE au lieu d'en créer un autre). Ses champs d'avant — remaining, limit,
     reset_s, le — gardent leur sens (le dernier relevé des en-têtes) : leurs lecteurs ne changent pas. S'ajoutent :
     module (1072), periode_fin (le + reset_s), conso {poste: requêtes de la période en cours}, jours {AAAA-MM-JJ:
     {poste: requêtes}} (8 derniers jours), periode_precedente, maj. Jamais dans le dépôt public.
  2. Recalage : à la fin de chaque processus qui a fait au moins une requête, oddspapi_v5 consigne ici (une écriture,
     conditionnelle à l'ETag pour ne jamais perdre l'écriture d'un autre passage) ses requêtes par poste ET le dernier
     relevé des en-têtes (x-ratelimit-requests-remaining / -limit / -reset). Le restant des en-têtes fait foi ; les
     compteurs par poste servent aux parts. Un renouvellement (date de fin dépassée, ou nouvelle date de fin plus de 2
     jours après l'ancienne) remet les compteurs à zéro.
  2 bis. 1074 : les requêtes ÉCONOMISÉES par le cache commun (une réponse resservie au lieu d'être redemandée) sont
     consignées à part, par poste : economies {poste: n} pour la période, economies_jours {AAAA-MM-JJ: {poste: n}} (8
     derniers jours), remis à zéro au renouvellement comme conso. Elles n'entrent dans aucune décision.
  3. Parts mensuelles (tableau PARTS ci-dessous, pour 50 000 requêtes ; elles suivent la limite des en-têtes si le
     forfait change) et rangs de priorité :
        rang 1    tennis_capture  clôtures (capture_closing, passes du jour)          16 000   peut dépasser sa part
        rang 1.1  tennis_clv      courbe complète de la référence (fetch_clv)          4 000
        rang 1.2  tennis_courbes  courbes des books (fetch_book_curves, rattrapage)   12 900   (13 500 avant 1074)
        rang 2    tennis_direct   prix direct du site Plus (passe étendue, J+1 à J+4)  5 500
        rang 3    tennis_resultats résultats (settlement, sets)                         4 300   (5 500 avant 1074)
        rang 3    basket          programme, suivi, proche, avant, lignes NBA          1 500
        rang 4    foot            suivi des prix 1 N 2 (nouveau, dès le 26/12/2026)      900
        rang 4    hockey          NHL : programme et clôtures (paquet 1268)              400   (pris sur la marge)
        rang 5    selection       relevé de la sélection du jour                         150
        rang 5    sondes          sondes à la main, contrôle du matin, scripts non rangés 450
                  RÉSERVE de sécurité                                                  2 500
                  MARGE non attribuée (paquet 1074, les doubles supprimés)             1 400   (1 800 avant 1268)
                                                                             total   50 000
     1074 (18/12/2026, Lucas : « Oui je veux bien que tu enlèves les doubles ») — le cache commun des réponses
     (scripts/cache_oddspapi.py) supprime deux doubles : la courbe de la référence que fetch_book_curves redemandait
     après fetch_clv (environ 45 % de ses requêtes « pinnacle » resservies, ≈ 600 par mois) et le règlement que
     fetch_set_results et fetch_results_settlement demandaient chacun pour le même match (≈ 1 200 à 1 500 par mois).
     L'économie est RENDUE à la marge : tennis_courbes −600, tennis_resultats −1 200 → MARGE 1 800, attribuée à aucun
     poste (ni part, ni plancher : les décisions des postes ne changent pas autrement) ; seule la capture (tennis_capture,
     le cœur du CLV, seule à pouvoir emprunter) peut s'en servir. tennis_clv garde sa part : ses économies (une courbe
     finale déjà relevée par les courbes des books, une réponse vide déjà finale) ne sont pas chiffrables d'avance, et
     la CLV ne doit jamais s'arrêter faute de part. Les requêtes économisées sont comptées À PART (champ « economies »,
     règle 2 bis), jamais dans la consommation.
  4. Décision avant de dépenser (decider) : un poste peut dépenser n requêtes si
       a) sa part du mois n'est pas épuisée (sauf tennis_capture, le cœur du CLV, qui peut emprunter ce que les autres
          n'ont pas pris) ;
       b) le restant ne passe pas sous son PLANCHER = la réserve de sécurité (PLANCHER_DUR = 300 pour tennis_capture
          seulement, qui seul peut entamer la réserve) + ce dont les postes de rang PLUS PRIORITAIRE ont encore besoin
          jusqu'à la fin de la période (pour chacun : le plus petit de « sa part moins ce qu'il a consommé » et « sa
          part au prorata des jours restants »).
     Quand le quota est large, rien ne change : les parts couvrent la consommation habituelle et le plancher est loin.
     Quand il se resserre, les postes s'arrêtent du moins prioritaire au plus prioritaire.
  5. Jamais bloquant : sans coffre, sans relevé, ou relevé périmé (renouvellement passé, ou plus de 12 h sans date de
     renouvellement), AUCUNE décision n'est prise — chaque consommateur fait exactement ce qu'il faisait avant. Un refus
     fait s'arrêter le consommateur proprement (0 requête, sortie normale) avec UNE ligne de journal : des nombres et le
     nom du poste, jamais un prix, un nom de book, de joueur ou d'équipe.
  6. Aucune multiplication de quota : une seule clé, un seul compte (aucune rotation de clés ici).

Usage : python scripts/quota_oddspapi.py [etat]   — l'état de la mémoire (nombres seulement), sans aucune requête.
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

PAQUET = 1072
CLE = 'prive/basket/cotes/quota.json'          # 1072 : la mémoire unique (fusionnée avec celle du basket, paquet 1051)
LIMITE_REF = 50000                              # le forfait mensuel pour lequel les parts sont écrites
JOURS_PERIODE = 30
RESERVE = 2500                                  # réserve de sécurité (au prorata de la limite)
# 1074 (18/12/2026, Lucas : « Oui je veux bien que tu enlèves les doubles ») : l'économie des doubles supprimés
# (tennis_courbes −600, tennis_resultats −1 200), attribuée à aucun poste — voir l'en-tête, règle 3
MARGE = 1400                                    # 1268 : 400 de la marge pour le hockey (NHL), voir l'en-tête
PLANCHER_DUR = 300                              # seul tennis_capture descend sous la réserve, jamais sous ce plancher
QUOTA_PERIME_H = 12                             # un relevé sans date de renouvellement n'est cru que 12 heures
JOURS_GARDES = 8

# poste: (rang, part mensuelle pour 50 000, peut emprunter au-delà de sa part, libellé)
PARTS = {
    'tennis_capture': (1.0, 16000, True, 'tennis — clôtures (passes du jour)'),
    'tennis_clv': (1.1, 4000, False, 'tennis — courbe complète de la référence'),
    'tennis_courbes': (1.2, 12900, False, 'tennis — courbes des books'),          # 1074 : 13 500 → 12 900
    'tennis_direct': (2.0, 5500, False, 'tennis — prix direct du site (passe étendue)'),
    'tennis_resultats': (3.0, 4300, False, 'tennis — résultats'),                 # 1074 : 5 500 → 4 300
    'basket': (3.0, 1500, False, 'basket'),
    'foot': (4.0, 900, False, 'foot'),
    'hockey': (4.0, 400, False, 'hockey (NHL)'),                                # 1268 : pris sur la marge (1 800 → 1 400)
    'selection': (5.0, 150, False, 'sélection du jour'),
    'sondes': (5.0, 450, False, 'sondes et contrôles'),
}
assert sum(p[1] for p in PARTS.values()) + RESERVE + MARGE == LIMITE_REF   # 1074 : + la marge non attribuée
UTC = dt.timezone.utc


# ------------------------------------------------------------------------------------------------ petits outils
def _iso(d):
    return d.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def _quand(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _entier(x):
    return x if isinstance(x, int) and not isinstance(x, bool) else None


def poste_connu(poste):
    return poste if poste in PARTS else 'sondes'


def charger(cf):
    """Le document de la mémoire commune ({} s'il est absent ou illisible). Jamais d'exception."""
    if cf is None:
        return {}
    try:
        brut = cf.get(CLE)
        d = json.loads(brut) if brut else {}
    except Exception:  # noqa: BLE001
        return {}
    return d if isinstance(d, dict) else {}


def vue(doc, maintenant):
    """{restant, limite, fin, conso} — restant None si le relevé n'est pas utilisable (absent, futur, périmé)."""
    doc = doc if isinstance(doc, dict) else {}
    le, r, s = _quand(doc.get('le')), _entier(doc.get('remaining')), _entier(doc.get('reset_s'))
    fin = _quand(doc.get('periode_fin'))
    if fin is None and le is not None and s is not None and s >= 0:
        fin = le + dt.timedelta(seconds=s)
    restant = r
    if r is None or le is None or le > maintenant + dt.timedelta(minutes=5):
        restant = None
    elif fin is not None and maintenant >= fin:
        restant = None                                          # renouvelé depuis : le relevé ne vaut plus
    elif fin is None and maintenant - le > dt.timedelta(hours=QUOTA_PERIME_H):
        restant = None
    conso = doc.get('conso') if isinstance(doc.get('conso'), dict) else {}
    if fin is not None and maintenant >= fin:
        conso = {}
    lim = _entier(doc.get('limit'))
    return {'restant': restant, 'limite': lim if lim and lim > 0 else LIMITE_REF, 'fin': fin,
            'conso': {k: v for k, v in conso.items() if _entier(v) is not None}}


def part(poste, limite=LIMITE_REF):
    return int(round(PARTS[poste_connu(poste)][1] * limite / LIMITE_REF))


def reserve(limite=LIMITE_REF):
    return int(round(RESERVE * limite / LIMITE_REF))


def decider(doc, poste, n, maintenant, restant=None, conso_en_plus=None):
    """{ok, plafond, raison, plancher, reste_part} — plafond None : aucune décision (pas de relevé utilisable)."""
    poste = poste_connu(poste)
    v = vue(doc, maintenant)
    if restant is None:
        restant = v['restant']
    if restant is None:
        return {'ok': True, 'plafond': None, 'raison': 'quota inconnu', 'plancher': None, 'reste_part': None}
    conso = dict(v['conso'])
    for k, x in (conso_en_plus or {}).items():
        conso[k] = conso.get(k, 0) + (x or 0)
    lim = v['limite']
    jours = JOURS_PERIODE if v['fin'] is None else max(0.0, (v['fin'] - maintenant).total_seconds() / 86400)
    jours = min(jours, JOURS_PERIODE)
    rang, _, emprunt, _ = PARTS[poste]
    besoin = 0
    for p, (rg, _, _, _) in PARTS.items():
        if rg < rang:
            pp = part(p, lim)
            besoin += max(0, min(pp - conso.get(p, 0), int(pp * jours / JOURS_PERIODE)))
    plancher = (PLANCHER_DUR if emprunt else reserve(lim)) + besoin
    marge = restant - plancher
    reste_part = part(poste, lim) - conso.get(poste, 0)
    plafond = max(0, marge if emprunt else min(marge, reste_part))
    ok = plafond >= n
    if ok:
        raison = 'ok'
    elif not emprunt and reste_part < n:
        raison = 'part du mois épuisée'
    elif besoin:
        raison = 'restant gardé pour les postes prioritaires'
    else:
        raison = 'réserve de sécurité atteinte'
    return {'ok': ok, 'plafond': plafond, 'raison': raison, 'plancher': plancher, 'reste_part': reste_part}


# ------------------------------------------------------------------------------------------------ écriture
def fusionner(doc, conso_par_poste, q, maintenant, economies=None):
    """Le document après ajout des requêtes d'un passage et de son relevé d'en-têtes (sans écrire).
    1074 : economies {poste: n} — les requêtes évitées par le cache commun, comptées à part (règle 2 bis)."""
    doc = dict(doc) if isinstance(doc, dict) else {}
    q = q if isinstance(q, dict) else {}
    r, lim, s = _entier(q.get('remaining')), _entier(q.get('limit')), _entier(q.get('reset_s'))
    fin_doc = _quand(doc.get('periode_fin'))
    if fin_doc is None:
        le0, s0 = _quand(doc.get('le')), _entier(doc.get('reset_s'))
        if le0 is not None and s0 is not None:
            fin_doc = le0 + dt.timedelta(seconds=s0)
    fin_new = maintenant + dt.timedelta(seconds=s) if (r is not None and s is not None and s >= 0) else None
    renouvele = fin_doc is not None and (maintenant >= fin_doc or (fin_new is not None and fin_new - fin_doc > dt.timedelta(days=2)))
    conso = dict(doc.get('conso') or {}) if isinstance(doc.get('conso'), dict) else {}
    eco = dict(doc.get('economies') or {}) if isinstance(doc.get('economies'), dict) else {}
    if renouvele:
        doc['periode_precedente'] = {'fin': _iso(fin_doc), 'conso': conso}
        if eco:
            doc['periode_precedente']['economies'] = eco       # 1074
        conso = {}
        eco = {}
    if r is not None:
        doc.update({'remaining': r, 'limit': lim if lim is not None else doc.get('limit'), 'reset_s': s,
                    'le': _iso(maintenant)})
        if fin_new is not None:
            doc['periode_fin'] = _iso(fin_new)
        elif renouvele:
            doc.pop('periode_fin', None)
    elif renouvele:
        doc.pop('periode_fin', None)
    jour = maintenant.astimezone(UTC).date().isoformat()
    jours = dict(doc.get('jours') or {}) if isinstance(doc.get('jours'), dict) else {}
    for p, n in (conso_par_poste or {}).items():
        n = _entier(n)
        if not n or n <= 0:
            continue
        p = poste_connu(p)
        conso[p] = (_entier(conso.get(p)) or 0) + n
        j = dict(jours.get(jour) or {})
        j[p] = (_entier(j.get(p)) or 0) + n
        jours[jour] = j
    doc['conso'] = conso
    doc['jours'] = {k: jours[k] for k in sorted(jours)[-JOURS_GARDES:]}
    # 1074 : les requêtes économisées (cache commun), à part de la consommation ; champs écrits seulement s'il y en a
    ej = dict(doc.get('economies_jours') or {}) if isinstance(doc.get('economies_jours'), dict) else {}
    for p, n in (economies or {}).items():
        n = _entier(n)
        if not n or n <= 0:
            continue
        p = poste_connu(p)
        eco[p] = (_entier(eco.get(p)) or 0) + n
        j = dict(ej.get(jour) or {})
        j[p] = (_entier(j.get(p)) or 0) + n
        ej[jour] = j
    if eco or 'economies' in doc:
        doc['economies'] = eco
    if ej:
        doc['economies_jours'] = {k: ej[k] for k in sorted(ej)[-JOURS_GARDES:]}
    doc['module'] = PAQUET
    doc['maj'] = _iso(maintenant)
    return doc


def consigner(cf, conso_par_poste, q, maintenant=None, essais=5, economies=None):
    """Écrit au coffre les requêtes d'un passage et son relevé d'en-têtes. Écriture conditionnelle (ETag) quand le
    coffre la permet : deux passages simultanés ne s'effacent pas. Rend True si c'est écrit ; jamais d'exception."""
    if cf is None:
        return False
    maintenant = maintenant or dt.datetime.now(UTC)
    for _ in range(max(1, essais)):
        try:
            etag = None
            if hasattr(cf, 'get_with_etag'):
                got = cf.get_with_etag(CLE)
                brut, etag = (got if got else (None, None))
            else:
                brut = cf.get(CLE)
            try:
                doc = json.loads(brut) if brut else {}
            except (TypeError, ValueError):
                doc = {}
            doc = fusionner(doc if isinstance(doc, dict) else {}, conso_par_poste, q, maintenant, economies=economies)
            data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
            if etag:
                cf.put(CLE, data, if_match=etag, content_type='application/json; charset=utf-8')
            elif hasattr(cf, 'get_with_etag') and brut is None:
                cf.put(CLE, data, create_only=True, content_type='application/json; charset=utf-8')
            else:
                cf.put(CLE, data, content_type='application/json; charset=utf-8')
            return True
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ != 'PreconditionFailed':
                return False
    return False


def _client():
    if not all(os.environ.get(n) for n in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT')):
        return None                                  # sans secrets : aucun client (et rien de mis en cache chez r2_io)
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def consigner_process(conso_par_poste, q, economies=None):
    """Appelé par oddspapi_v5 à la fin du processus : une écriture, une ligne de journal (des nombres seulement).
    1074 : economies — les requêtes évitées par le cache commun (comptées à part)."""
    if os.environ.get('ODDSPAPI_CONSIGNER', '1') == '0':
        return False
    total = sum(n for n in (conso_par_poste or {}).values() if _entier(n))
    eco = sum(n for n in (economies or {}).values() if _entier(n))
    if not total and not eco and _entier((q or {}).get('remaining')) is None:
        return False
    cf = _client()
    if cf is None:
        return False
    ok = consigner(cf, conso_par_poste, q, economies=economies) if eco else consigner(cf, conso_par_poste, q)
    print(f"quota commun : {total} requête(s) consignée(s)" + (f", {eco} économisée(s) par le cache commun" if eco else '')
          + ('' if ok else ' — écriture impossible'))
    return ok


# ------------------------------------------------------------------------------------------------ garde
_AUTO = object()


class Garde:
    """La garde d'un poste pour un processus : lit la mémoire une fois, puis tient compte des en-têtes reçus en route
    (ov.QUOTA) et des requêtes déjà faites par ce processus (ov.CONSO_PAR_POSTE). Sans mémoire commune utilisable :
    toujours d'accord (comportement d'avant)."""

    def __init__(self, poste, cf=_AUTO, ov=None, maintenant=None, doc=None):
        self.poste = poste_connu(poste)
        self.ov = ov
        if ov is not None:
            try:
                ov.CONSOMMATEUR = self.poste
            except Exception:  # noqa: BLE001
                pass
        if doc is None:
            cf = _client() if cf is _AUTO else cf
            doc = charger(cf)
        self.doc = doc if isinstance(doc, dict) else {}
        self.maintenant = maintenant
        self.depart = self._compte()
        self.raison = ''

    def _compte(self):
        try:
            return int((getattr(self.ov, 'CONSO_PAR_POSTE', None) or {}).get(self.poste, 0))
        except (TypeError, ValueError):
            return 0

    def depense(self):
        return max(0, self._compte() - self.depart)

    def actif(self):
        m = self.maintenant or dt.datetime.now(UTC)
        return vue(self.doc, m)['restant'] is not None

    def decision(self, n=1):
        m = self.maintenant or dt.datetime.now(UTC)
        v = vue(self.doc, m)
        if v['restant'] is None:
            return {'ok': True, 'plafond': None, 'raison': 'sans mémoire commune', 'plancher': None, 'reste_part': None}
        dep = self.depense()
        r = _entier((getattr(self.ov, 'QUOTA', None) or {}).get('remaining')) if self.ov is not None else None
        restant = r if r is not None else v['restant'] - dep
        return decider(self.doc, self.poste, n, m, restant=restant, conso_en_plus={self.poste: dep})

    def peut(self, n=1):
        d = self.decision(n)
        self.raison = d['raison']
        return d['ok']

    def plafond(self):
        return self.decision(0)['plafond']

    def ligne(self, qui):
        """La ligne de journal d'un arrêt : des nombres et le poste seulement."""
        d = self.decision(1)
        return (f"::warning::{qui} : quota commun — {d['raison']} (poste {self.poste}, plancher {d['plancher']}, "
                f"reste de la part {d['reste_part']}), arrêt propre")


def garde(poste, ov=None, cf=_AUTO, maintenant=None, doc=None):
    return Garde(poste, cf=cf, ov=ov, maintenant=maintenant, doc=doc)


# ------------------------------------------------------------------------------------------------ état (lecture)
def etat(doc, maintenant):
    """Les lignes de l'état (nombres et postes seulement)."""
    v = vue(doc, maintenant)
    out = [f"quota commun : restant {v['restant'] if v['restant'] is not None else 'inconnu'} sur {v['limite']}"
           + (f", fin de période {_iso(v['fin'])}" if v['fin'] else '')]
    eco = doc.get('economies') if isinstance(doc, dict) and isinstance(doc.get('economies'), dict) else {}
    if v['fin'] is not None and maintenant >= v['fin']:
        eco = {}
    for p in PARTS:
        d = decider(doc, p, 1, maintenant)
        out.append(f"  {p} : {v['conso'].get(p, 0)} / {part(p, v['limite'])} — "
                   + ('libre' if d['plafond'] is None else f"plafond {d['plafond']}, {d['raison']}")
                   + (f" — {eco[p]} économisée(s) par le cache commun" if _entier(eco.get(p)) else ''))   # 1074
    return out


def main(argv):
    cf = _client()
    if cf is None:
        print('::warning::quota commun : coffre indisponible')
        return 0
    for l in etat(charger(cf), dt.datetime.now(UTC)):
        print(l)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
