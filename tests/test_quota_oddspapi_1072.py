"""1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») — le quota commun du fournisseur de prix
(scripts/quota_oddspapi.py : mémoire unique au coffre privé, recalage par les en-têtes, parts mensuelles et priorités),
son branchement dans chaque consommateur (sans rien changer quand il n'y a pas de mémoire commune ou que le quota est
large), et la collecte foot (foot/suivi_prix_foot.py, foot_prix.yml, worker footPrixAvant).
Aucun réseau ; tout est en mémoire ou dans tmp_path : aucun fichier du dépôt n'est écrit. Ni yaml, ni PIL, ni sklearn,
ni scipy."""
import datetime as dt
import json
import pathlib
import re
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'foot'))
sys.path.insert(0, str(R / 'scripts'))
import cotes_basket as CB  # noqa: E402
import cotes_selection as CS  # noqa: E402
import oddspapi_v5 as ov  # noqa: E402
import prix_direct_foot as PDF  # noqa: E402
import quota_oddspapi as Q  # noqa: E402
import suivi_prix_foot as SF  # noqa: E402

UTC = dt.timezone.utc
N = dt.datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
WF = R / '.github' / 'workflows'


def _iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%SZ')


def _doc(restant, jours=10.0, conso=None, limite=50000, le=None):
    le = le or N - dt.timedelta(minutes=5)
    d = {'remaining': restant, 'limit': limite, 'reset_s': int(jours * 86400 + 300), 'le': _iso(le)}
    if conso is not None:
        d['conso'] = conso
    return d


class CF:
    """Coffre en mémoire (get/put seulement, comme les faux coffres des autres tests)."""
    def __init__(self, o=None):
        self.o = dict(o or {})
        self.ecrits = []

    def get(self, k):
        v = self.o.get(k)
        return json.dumps(v).encode() if isinstance(v, (dict, list)) else v

    def put(self, k, v, **_):
        self.o[k] = v
        self.ecrits.append(k)

    def json(self, k):
        v = self.o[k]
        return v if isinstance(v, (dict, list)) else json.loads(v)


class PreconditionFailed(Exception):
    pass


class CFEtag(CF):
    """Coffre avec ETag : la première écriture conditionnelle est refusée (un autre passage a écrit entre-temps)."""
    def __init__(self, o=None, refus=1):
        super().__init__(o)
        self.version, self.refus = 0, refus

    def get_with_etag(self, k):
        v = self.get(k)
        return None if v is None else (v, f'e{self.version}')

    def put(self, k, v, if_match=None, create_only=False, **_):
        if self.refus:
            self.refus -= 1
            self.version += 1                     # quelqu'un d'autre vient d'écrire
            raise PreconditionFailed(k)
        if if_match and if_match != f'e{self.version}':
            raise PreconditionFailed(k)
        self.version += 1
        super().put(k, v)


# ================================================================================================= 1. la règle
def test_parts_ecrites_avant_le_code_et_priorites():
    # 1074 (18/12/2026, Lucas : « Oui je veux bien que tu enlèves les doubles ») : l'économie des doubles supprimés est
    # rendue à une marge non attribuée (Q.MARGE) — le total reste le forfait de 50 000
    assert sum(p[1] for p in Q.PARTS.values()) + Q.RESERVE + Q.MARGE == Q.LIMITE_REF == 50000
    rang = {k: v[0] for k, v in Q.PARTS.items()}
    assert rang['tennis_capture'] < rang['tennis_clv'] < rang['tennis_courbes'] < rang['tennis_direct'] \
        < rang['basket'] < rang['foot'] < rang['selection'] == rang['sondes']
    assert rang['tennis_resultats'] == rang['basket']
    assert [k for k, v in Q.PARTS.items() if v[2]] == ['tennis_capture']           # seule la capture emprunte
    assert Q.CLE == CB.CLE_QUOTA == CS.CLE_QUOTA_BASKET == 'prive/basket/cotes/quota.json'
    assert Q.part('foot') == 900 and Q.part('foot', 100000) == 1800 and Q.reserve(25000) == 1250
    assert Q.poste_connu('inconnu') == 'sondes'
    src = (R / 'scripts' / 'quota_oddspapi.py').read_text(encoding='utf-8')
    assert 'RÈGLE ÉCRITE AVANT LE CODE' in src and '1072 (18/12/2026' in src
    i, j = src.index('RÈGLE ÉCRITE AVANT LE CODE'), src.index('import datetime')
    for p in Q.PARTS:
        assert p in src[i:j]                                                         # le tableau est dans la règle


def test_vue_releve_absent_perime_ou_renouvele():
    assert Q.vue({}, N)['restant'] is None
    assert Q.vue(_doc(4000), N)['restant'] == 4000
    assert Q.vue(_doc(4000, jours=0.5, le=N - dt.timedelta(days=1)), N)['restant'] is None       # renouvelé depuis
    sans_reset = {'remaining': 4000, 'le': _iso(N - dt.timedelta(hours=13))}
    assert Q.vue(sans_reset, N)['restant'] is None
    assert Q.vue(dict(sans_reset, le=_iso(N - dt.timedelta(hours=11))), N)['restant'] == 4000
    assert Q.vue({'remaining': '4000', 'le': _iso(N)}, N)['restant'] is None
    d = dict(_doc(4000, jours=0.5, le=N - dt.timedelta(days=1)), conso={'foot': 10})
    assert Q.vue(d, N)['conso'] == {}                                                # nouvelle période : compteurs à zéro


def test_quota_large_tout_le_monde_passe_comme_avant():
    d = _doc(40000, jours=10)
    for p in Q.PARTS:
        x = Q.decider(d, p, 1, N)
        assert x['ok'] and x['plafond'] >= 1, p
    assert Q.decider({}, 'foot', 10 ** 6, N) == {'ok': True, 'plafond': None, 'raison': 'quota inconnu', 'plancher': None,
                                                 'reste_part': None}


def test_part_epuisee_arret_sauf_capture():
    d = _doc(40000, jours=10, conso={'foot': 900, 'basket': 1499, 'tennis_capture': 20000})
    x = Q.decider(d, 'foot', 1, N)
    assert not x['ok'] and x['raison'] == 'part du mois épuisée' and x['reste_part'] == 0
    assert Q.decider(d, 'basket', 1, N)['ok'] and not Q.decider(d, 'basket', 2, N)['ok']
    assert Q.decider(d, 'tennis_capture', 1, N)['ok']                                 # le cœur du CLV emprunte


def test_quota_serre_les_moins_prioritaires_s_arretent_d_abord():
    # 2 800 restants, 2 jours avant le renouvellement (la situation du 16/12) : seules les clôtures passent
    d = _doc(2800, jours=2)
    ok = {p: Q.decider(d, p, 1, N)['ok'] for p in Q.PARTS}
    assert ok['tennis_capture'] and not any(v for p, v in ok.items() if p != 'tennis_capture')
    assert Q.decider(d, 'foot', 1, N)['raison'] == 'restant gardé pour les postes prioritaires'
    # la capture ne s'arrête qu'au plancher dur
    assert Q.decider(_doc(Q.PLANCHER_DUR + 1, jours=2), 'tennis_capture', 1, N)['ok']
    x = Q.decider(_doc(Q.PLANCHER_DUR, jours=2), 'tennis_capture', 1, N)
    assert not x['ok'] and x['raison'] == 'réserve de sécurité atteinte'
    # les besoins des postes prioritaires baissent avec les jours restants et ce qu'ils ont déjà consommé
    d = _doc(9000, jours=2, conso={'tennis_capture': 16000, 'tennis_clv': 4000, 'tennis_courbes': 13500,
                                   'tennis_direct': 5500})
    assert Q.decider(d, 'foot', 1, N)['ok'] and Q.decider(d, 'sondes', 1, N)['ok']
    # en fin de période, un rang bas passe dès que le restant dépasse réserve + besoins prorata
    d = _doc(2500 + 1067 + 267 + 934 + 367 + 1, jours=2)
    assert Q.decider(d, 'tennis_direct', 1, N)['ok']


# ================================================================================================= 2. la mémoire
def test_fusion_garde_les_champs_du_basket_et_recale():
    avant = {'remaining': 3000, 'limit': 50000, 'reset_s': 86400 * 3, 'le': _iso(N - dt.timedelta(hours=1)),
             'conso': {'basket': 40}, 'autre': 'gardé'}
    d = Q.fusionner(avant, {'tennis_capture': 3, 'basket': 2, 'inconnu': 1, 'x': 0},
                    {'remaining': 2990, 'limit': 50000, 'reset_s': 86400 * 3 - 3600, 'brut': {'a': 'b'}}, N)
    assert d['remaining'] == 2990 and d['le'] == _iso(N) and d['reset_s'] == 86400 * 3 - 3600 and d['autre'] == 'gardé'
    assert d['conso'] == {'basket': 42, 'tennis_capture': 3, 'sondes': 1}
    assert d['jours'][N.date().isoformat()] == {'tennis_capture': 3, 'basket': 2, 'sondes': 1}
    assert d['periode_fin'] == _iso(N + dt.timedelta(seconds=86400 * 3 - 3600)) and d['module'] == 1072
    assert 'brut' not in d
    # renouvellement : nouvelle date de fin un mois plus tard → compteurs à zéro, période précédente gardée
    d2 = Q.fusionner(d, {'foot': 4}, {'remaining': 49990, 'limit': 50000, 'reset_s': 30 * 86400}, N + dt.timedelta(hours=2))
    assert d2['conso'] == {'foot': 4} and d2['periode_precedente']['conso']['basket'] == 42
    # sans relevé d'en-têtes : seuls les compteurs bougent
    d3 = Q.fusionner(d2, {'foot': 1}, {}, N + dt.timedelta(hours=3))
    assert d3['remaining'] == 49990 and d3['conso']['foot'] == 5
    # 8 jours gardés au plus
    d4 = dict(d3, jours={f'2026-12-0{i}': {'foot': 1} for i in range(1, 10)})
    assert len(Q.fusionner(d4, {'foot': 1}, {}, N)['jours']) == Q.JOURS_GARDES


def test_consigner_conditionnel_et_jamais_bloquant():
    cf = CFEtag({Q.CLE: {'remaining': 3000, 'le': _iso(N), 'reset_s': 86400}}, refus=1)
    assert Q.consigner(cf, {'basket': 2}, {'remaining': 2998, 'limit': 50000, 'reset_s': 86000}, N) is True
    assert cf.json(Q.CLE)['conso'] == {'basket': 2} and cf.json(Q.CLE)['remaining'] == 2998
    cf = CF()
    assert Q.consigner(cf, {'foot': 1}, {}, N) is True and cf.json(Q.CLE)['conso'] == {'foot': 1}
    assert Q.consigner(None, {'foot': 1}, {}, N) is False

    class Casse:
        def get(self, k): raise OSError('panne')
        def put(self, *a, **k): raise OSError('panne')
    assert Q.consigner(Casse(), {'foot': 1}, {}, N) is False
    assert Q.consigner(CFEtag(refus=99), {'foot': 1}, {}, N, essais=3) is False


def test_consignation_a_la_sortie_du_processus(monkeypatch, capsys):
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    assert Q._client() is None and Q.consigner_process({'foot': 3}, {}) is False   # sans coffre : rien
    cf = CF()
    monkeypatch.setattr(Q, '_client', lambda: cf)
    assert Q.consigner_process({}, {}) is False                                     # rien dépensé : rien écrit
    assert Q.consigner_process({'tennis_capture': 2, 'tennis_direct': 1}, {'remaining': 7, 'reset_s': 60}) is True
    assert cf.json(Q.CLE)['conso'] == {'tennis_capture': 2, 'tennis_direct': 1}
    assert capsys.readouterr().out.strip() == 'quota commun : 3 requête(s) consignée(s)'
    monkeypatch.setenv('ODDSPAPI_CONSIGNER', '0')
    assert Q.consigner_process({'foot': 1}, {}) is False


def test_client_compte_chaque_requete_pour_son_poste(monkeypatch, tmp_path):
    import subprocess

    class Sortie:
        stdout = '{"ok": 1}\nHTTPSTATUS:200'

    def faux_curl(cmd, **_):
        p = cmd[cmd.index('-D') + 1]
        pathlib.Path(p).write_text('x-ratelimit-requests-remaining: 1234\nx-ratelimit-requests-limit: 50000\n'
                                   'x-ratelimit-requests-reset: 86400\n', encoding='utf-8')
        return Sortie()
    monkeypatch.setattr(subprocess, 'run', faux_curl)
    monkeypatch.setattr(ov, '_CONSIGNATION_ARMEE', True)          # pas d'enregistrement atexit dans le processus des tests
    monkeypatch.setattr(ov, 'CONSO_PAR_POSTE', {})
    monkeypatch.setattr(ov, 'CONSOMMATEUR', 'basket')
    monkeypatch.setenv('TMPDIR', str(tmp_path))
    assert ov._api_get_once('/sports')[1] == 200
    monkeypatch.setattr(ov, 'CONSOMMATEUR', 'foot')
    ov._api_get_once('/sports')
    assert ov.CONSO_PAR_POSTE == {'basket': 1, 'foot': 1} and ov.QUOTA['remaining'] == 1234
    src = (R / 'scripts' / 'oddspapi_v5.py').read_text(encoding='utf-8')
    assert "os.environ.get('ODDSPAPI_CONSOMMATEUR', '').strip() or 'sondes'" in src and 'atexit.register(_consigner_a_la_sortie)' in src


# ================================================================================================= 3. la garde
class FauxOV:
    def __init__(self, quota=None):
        self.QUOTA = quota or {}
        self.CONSO_PAR_POSTE = {}
        self.CONSOMMATEUR = 'sondes'


def test_garde_sans_memoire_ne_change_rien():
    o = FauxOV({'remaining': 5})                       # même un quota vivant très bas : sans mémoire commune, pas de décision
    g = Q.garde('tennis_courbes', ov=o, cf=None)
    assert g.peut(10 ** 6) and g.plafond() is None and o.CONSOMMATEUR == 'tennis_courbes' and not g.actif()
    assert Q.garde('foot', cf=CF(), ov=FauxOV()).peut(1000)


def test_garde_suit_les_en_tetes_et_ses_propres_requetes():
    o = FauxOV()
    g = Q.garde('foot', ov=o, doc=_doc(40000, conso={'foot': 895}), maintenant=N)
    assert g.peut(5) and not g.peut(6) and g.raison == 'part du mois épuisée'
    o.CONSO_PAR_POSTE['foot'] = 3                       # ce processus a déjà fait 3 requêtes
    assert g.depense() == 3 and g.peut(2) and not g.peut(3)
    o.QUOTA['remaining'] = 2000                         # les en-têtes reçus en route font foi
    assert not g.peut(1) and g.raison == 'restant gardé pour les postes prioritaires'
    l = g.ligne('suivi des prix foot')
    assert l.startswith('::warning::suivi des prix foot : quota commun') and 'poste foot' in l and 'arrêt propre' in l


# ================================================================================================= 4. les consommateurs
def _src(p):
    return (R / p).read_text(encoding='utf-8')


def test_chaque_consommateur_est_branche():
    cc = _src('scripts/capture_closing.py')
    assert "Q.garde('tennis_capture', ov=ov)" in cc and "Q.garde('tennis_direct', ov=ov, doc=garde_capture.doc)" in cc
    assert "return [], '0 req (quota commun)'" in cc and "extended, garde_direct = False, None" in cc
    i = cc.index("garde_direct = None")
    assert cc.index("ov.ecriture_atomique(EXTENDED_STATE_FILE", i) > i          # la passe refusée n'avance pas l'état
    fb = _src('scripts/fetch_book_curves.py')
    assert "Q.garde('tennis_courbes', ov=ov)" in fb and 'if not garde.peut(1):' in fb and "ov.CONSOMMATEUR = 'tennis_courbes'" in fb
    assert "QUOTA_PLANCHER = int(os.environ.get('QUOTA_PLANCHER', '2000'))" in fb      # la règle du 27/10 reste
    assert "Q.garde('tennis_courbes', ov=ov)" in _src('scripts/rattrapage_derives.py')
    assert "Q.garde('tennis_clv', ov=ov)" in _src('scripts/fetch_clv.py')
    assert "Q.garde('tennis_resultats', ov=ov)" in _src('scripts/fetch_results_settlement.py')
    assert "Q.garde('tennis_resultats', ov=ov)" in _src('scripts/fetch_set_results.py')
    assert "_ov.CONSOMMATEUR = 'sondes'" in _src('scripts/health_check.py')
    assert "garde=Q.garde('selection', ov=ov, cf=r2)" in _src('scripts/cotes_selection.py')
    assert "garde = Q.garde('basket', ov=ov, cf=cf)" in _src('scripts/cotes_basket.py')
    assert "Q.garde('foot', ov=ov, cf=cf)" in _src('foot/suivi_prix_foot.py')


def test_capture_refusee_zero_requete(monkeypatch):
    import capture_closing as CC

    class Non:
        doc = {}
        raison = 'réserve de sécurité atteinte'
        def peut(self, n=1): return False
        def ligne(self, qui): return f'::warning::{qui} : quota commun — arrêt propre'
    monkeypatch.setattr(ov, 'KEY', 'x')
    monkeypatch.setattr(CC.Q, 'garde', lambda *a, **k: Non())
    monkeypatch.setattr(CC, 'load_active_tournaments', lambda: (_ for _ in ()).throw(AssertionError('rien après le refus')))
    assert CC.fetch_odds(dt.datetime(2026, 12, 18, 12, 0)) == ([], '0 req (quota commun)')


def test_basket_garder_quota_fusionne_et_garde_refuse():
    cf = CB_CF({CB.CLE_QUOTA: {'remaining': 5, 'conso': {'basket': 3}, 'module': 1072}})
    assert CB.garder_quota(cf, {'remaining': 2771, 'limit': 50000, 'reset_s': 3600}, N) is True
    d = json.loads(cf.o[CB.CLE_QUOTA])
    assert d['remaining'] == 2771 and d['conso'] == {'basket': 3} and d['module'] == 1072 and d['le'] == _iso(N)
    # suivi : la garde du quota commun arrête avant la première compétition (0 requête), sans toucher au coffre
    h3 = N + dt.timedelta(hours=3)
    cf = CB_CF({CB.CLE_CONFIG: {'book': CB.BOOK, 'tournois': {'nba': 1, 'euroleague': 2}, 'marche': {'id': 9, 'home': 1, 'away': 2}},
                CB.CLE_DEBUTS: {'fixtures': {'f1': {'t': _iso(h3), 'comp': 'nba'}}}})
    lignes = []

    def interdit(*_): raise AssertionError('aucune requête')
    g = Q.garde('basket', ov=FauxOV(), doc=_doc(2000, jours=5), maintenant=N)
    assert CB.suivi(cf, interdit, N, journal=lignes.append, environ={}, garde=g) == 'reserve'
    assert 'quota commun' in lignes[-1] and 'poste basket' in lignes[-1]


class CB_CF:
    def __init__(self, o=None):
        self.o = {k: (json.dumps(v).encode() if isinstance(v, (dict, list)) else v) for k, v in (o or {}).items()}
    def get(self, k): return self.o.get(k)
    def put(self, k, v, **_): self.o[k] = v


def test_selection_garde_refuse_zero_requete():
    T = dt.datetime(2026, 12, 17, 9, 0, tzinfo=UTC)
    sel = {'jour': '2026-12-17', 'victoire': [{'rubrique': 'victoire', 'uid': '2026-12-17_a_b', 'debut': '2026-12-17T13:00:00+00:00',
                                               'home': 'A A', 'away': 'B B'}]}
    r2 = CB_CF({'prive/selection/2026-12-17.json': sel})
    appels, J = [], []

    class Non:
        raison = 'part du mois épuisée'
        def peut(self, n=1): return False
        def ligne(self, qui): return f'::warning::{qui} : quota commun — {self.raison} (poste selection), arrêt propre'
    st = CS.relever(r2, T, matches=[{'id': 'id1', 'commence_time': '2026-12-17T13:00:00Z', 'home_team': 'A A', 'away_team': 'B B'}],
                    closing={}, table={}, api=lambda *a: appels.append(a), quota=lambda: {}, journal=J.append, environ={},
                    garde=Non())
    assert st == ('quota', 0) and appels == [] and 'poste selection' in J[-1]


# ================================================================================================= 5. la collecte foot
ESPN_OK = True
CFG = {'paquet': 1072, 'sport_id': 10, 'book': 'pinnacle', 'tournois': {'F1': 34, 'E0': 17, 'CL': 7},
       'marche': {'id': 101, 'issues': [101, 102, 103], 'ordre': 'etiquettes'}}
J1 = N.replace(day=27)                                                           # 27/12/2026 : collecte active


def _o(oid, prix, lab, mid=101, ml=True):
    return {'marketId': mid, 'outcomeId': oid, 'bookmakerOutcomeId': lab, 'price': prix, 'active': True, 'mainLine': ml}


def _fx(fid, debut, p1, p2, prix=(2.1, 3.4, 3.6), tid=34):
    return {'fixtureId': fid, 'startTime': int(debut.timestamp()), 'tournament': {'tournamentId': tid},
            'participants': {'participant1Name': p1, 'participant2Name': p2},
            'odds': {'pinnacle': {'a': _o(101, prix[0], 'home'), 'b': _o(102, prix[1], 'draw'), 'c': _o(103, prix[2], 'away'),
                                  'd': _o(201, 1.5, 'home', mid=201)}}}


def _site(maintenant):
    k1, k2, k3 = (maintenant + dt.timedelta(hours=h) for h in (3, 3, 6))
    m = [{'id': f"F1:{k1.date()}:Paris SG:Lyon", 'div': 'F1', 'debut': k1.strftime('%Y-%m-%dT%H:%MZ'), 'dom': 'Paris SG', 'ext': 'Lyon'},
         {'id': f"F1:{k2.date()}:Lens:Nice", 'div': 'F1', 'debut': k2.strftime('%Y-%m-%dT%H:%MZ'), 'dom': 'Lens', 'ext': 'Nice'},
         {'id': f"E0:{k3.date()}:Man United:Arsenal", 'div': 'E0', 'debut': k3.strftime('%Y-%m-%dT%H:%MZ'), 'dom': 'Man United', 'ext': 'Arsenal'},
         {'id': f"D1:{k3.date()}:Bayern Munich:Dortmund", 'div': 'D1', 'debut': k3.strftime('%Y-%m-%dT%H:%MZ'), 'dom': 'Bayern Munich', 'ext': 'Dortmund'},
         {'id': f"I1:{k3.date()}:Roma:Lazio", 'div': 'I1', 'debut': (maintenant + dt.timedelta(hours=30)).strftime('%Y-%m-%dT%H:%MZ'), 'dom': 'Roma', 'ext': 'Lazio'}]
    return {'matchs': m, 'offerts': []}


def _api_foot(appels, maintenant):
    k1, k3 = maintenant + dt.timedelta(hours=3), maintenant + dt.timedelta(hours=6)

    def api(chemin, params):
        appels.append((chemin, dict(params or {})))
        if params.get('tournamentId') == 34 or 'fixtureIds' in params:
            return [_fx(501, k1, 'Paris Saint-Germain', 'Olympique Lyonnais'), _fx(502, k1, 'RC Lens', 'OGC Nice', (1.9, 3.5, 4.2))], 200
        if params.get('tournamentId') == 17:
            return [_fx(601, k3, 'Manchester United', 'Arsenal FC', tid=17), _fx(602, k3, 'Manchester City', 'Chelsea FC', tid=17)], 200
        return [], 200
    return api


def test_activation_seulement_a_partir_du_26_12():
    assert SF.DEBUT == '2026-12-26' and not SF.actif(N) and SF.actif(J1)
    assert not SF.actif(dt.datetime(2026, 12, 25, 23, 59, tzinfo=UTC)) and SF.actif(dt.datetime(2026, 12, 26, 0, 0, tzinfo=UTC))
    cf = CF({SF.CLE_CONFIG: CFG, PDF.CLE_SITE: _site(N)})

    def interdit(*_): raise AssertionError('aucune requête avant le 26/12')
    J = []
    assert SF.suivi(cf, interdit, N, journal=J.append) == 'inactif' and SF.avant(cf, interdit, N, journal=J.append) == 'inactif'
    assert cf.ecrits == [] and 'inactif' in J[-1]
    assert SF.suivi(CF({PDF.CLE_SITE: _site(J1)}), interdit, J1, journal=J.append) == 'sans_config'   # sonde pas faite


def test_rattachement_des_noms_sur_et_jamais_devine():
    assert SF.ressemblance('Paris SG', 'Paris Saint-Germain') >= 0.85
    assert SF.ressemblance('Lyon', 'Olympique Lyonnais') >= 0.85
    assert SF.ressemblance('Man United', 'Manchester United') >= 0.85
    assert SF.ressemblance('Man United', 'Manchester City') < 0.6
    site = [{'id': 's1', 'div': 'E0', 'debut': N, 'dom': 'Man United', 'ext': 'Arsenal'}]
    lies, apprises = SF.relier(site, [_fx(601, N, 'Manchester United', 'Arsenal FC'), _fx(602, N, 'Manchester City', 'Chelsea')])
    assert set(lies) == {'s1'} and lies['s1']['fixtureId'] == 601 and apprises == {'Manchester United': 'Man United', 'Arsenal FC': 'Arsenal'}
    assert SF.relier(site, [_fx(601, N + dt.timedelta(hours=4), 'Manchester United', 'Arsenal')])[0] == {}     # trop loin
    assert SF.relier(site, [_fx(1, N, 'Manchester United', 'Arsenal'), _fx(2, N, 'Manchester United', 'Arsenal')])[0] == {}   # ambigu
    deux = [{'id': 'a', 'div': 'E0', 'debut': N, 'dom': 'Arsenal', 'ext': 'Chelsea'}, {'id': 'b', 'div': 'E0', 'debut': N, 'dom': 'Arsenal', 'ext': 'Chelsea'}]
    assert SF.relier(deux, [_fx(1, N, 'Arsenal', 'Chelsea')])[0] == {}                # une fiche pour deux matchs : aucun
    assert SF.relier(site, [_fx(601, N, 'Arsenal', 'Manchester United')])[0] == {}    # sens inverse : jamais retourné


def test_prix_1n2_reference_seule_et_coherente():
    assert SF.prix_1n2(_fx(1, N, 'a', 'b'), CFG) == [2.1, 3.4, 3.6]
    fx = _fx(1, N, 'a', 'b')
    fx['odds']['pinnacle']['e'] = _o(101, 2.3, 'home')                                # deux prix pour la même issue : ambigu
    assert SF.prix_1n2(fx, CFG) is None
    fx = _fx(1, N, 'a', 'b')
    fx['odds']['pinnacle']['e'] = _o(101, 2.3, 'home', ml=False)                      # ligne secondaire : ignorée
    assert SF.prix_1n2(fx, CFG) == [2.1, 3.4, 3.6]
    assert SF.prix_1n2(_fx(1, N, 'a', 'b', (1.1, 1.1, 1.1)), CFG) is None              # incohérent
    assert SF.prix_1n2({'odds': {'unibet': {}}}, CFG) is None


def test_suivi_une_requete_par_competition_et_garde_commune():
    cf = CF({SF.CLE_CONFIG: CFG, PDF.CLE_SITE: _site(J1)})
    appels, J = [], []
    assert SF.suivi(cf, _api_foot(appels, J1), J1, journal=J.append) == 'ok'
    assert [a[1].get('tournamentId') for a in appels] == [34, 17]                    # F1 et E0 ; D1 pas configuré ; I1 trop loin
    assert all(a[1]['bookmakers'] == 'pinnacle' for a in appels)
    G = cf.json(PDF.CLE_GARDE)['matchs']
    ids = sorted(G)
    assert len(ids) == 3 and all(G[k]['src'] == 'op' for k in ids)
    psg = [k for k in ids if 'Paris SG' in k][0]
    assert G[psg]['h'][0][1:] == [2.1, 3.4, 3.6]
    I = cf.json(SF.CLE_IDS)
    assert {v[0] for v in I.values()} == {'501', '502', '601'}
    assert cf.json(SF.CLE_DEBUTS)['debuts'] == sorted({_iso(J1 + dt.timedelta(hours=3)), _iso(J1 + dt.timedelta(hours=6))})
    assert cf.json(SF.CLE_NOMS)['F1']['Paris Saint-Germain'] == 'Paris SG'
    # journal public : des nombres et des codes, ni équipe, ni prix, ni source
    for l in J:
        assert not re.search(r'(?i)paris|lyon|lens|nice|arsenal|manchester|pinnacle|oddspapi|\d+[.,]\d', l), l
    # même prix au passage suivant : pas de point de plus (seul « vu » avance)
    SF.suivi(cf, _api_foot(appels, J1), J1 + dt.timedelta(minutes=10), journal=J.append)
    assert len(cf.json(PDF.CLE_GARDE)['matchs'][psg]['h']) == 1
    # garde commune : refus avant toute requête
    n = len(appels)
    g = Q.garde('foot', ov=FauxOV(), doc=_doc(40000, conso={'foot': 900}), maintenant=J1)
    assert SF.suivi(cf, _api_foot(appels, J1), J1, journal=J.append, garde=g) == 'quota' and len(appels) == n
    assert 'part du mois épuisée' in J[-2]


def test_avant_une_requete_groupee_puis_rien():
    cf = CF({SF.CLE_CONFIG: CFG, PDF.CLE_SITE: _site(J1)})
    appels = []
    SF.suivi(cf, _api_foot(appels, J1), J1, journal=lambda *_: None)
    t = J1 + dt.timedelta(hours=1, minutes=50)                                        # 70 min avant les deux matchs de F1
    appels.clear()
    assert SF.avant(cf, _api_foot(appels, t), t, journal=lambda *_: None) == 'ok'
    assert len(appels) == 1 and sorted(appels[0][1]['fixtureIds'].split(',')) == ['501', '502']
    def interdit(*_): raise AssertionError('rien de proche : 0 requête')
    assert SF.avant(cf, interdit, J1 + dt.timedelta(hours=10), journal=lambda *_: None) == 'rien'


def test_releve_gratuit_ne_touche_plus_un_match_suivi():
    G = {'matchs': {'F1:2026-12-27:Paris SG:Lyon': {'d': '2026-12-27T15:00Z', 'h': [], 'src': 'op'},
                    'F1:2026-12-27:Lens:Nice': {'d': '2026-12-27T15:00Z', 'h': []}}}
    R_ = {'F1:2026-12-27:Paris SG:Lyon': (N, [2, 3, 4]), 'F1:2026-12-27:Lens:Nice': (N, [2, 3, 4]), 'E0:x': (N, [2, 3, 4])}
    assert set(PDF.sans_suivi_dedie(G, R_)) == {'F1:2026-12-27:Lens:Nice', 'E0:x'}
    assert 'sans_suivi_dedie(garde, lire_fixtures(texte))' in _src('foot/prix_direct_foot.py')


def _api_sonde(appels, marches=None, labels=True):
    k = N + dt.timedelta(days=1)

    def api(chemin, params):
        appels.append(chemin)
        if chemin == '/sports':
            return [{'sportId': 16, 'sportName': 'American Football'}, {'sportId': 10, 'sportName': 'Soccer'}], 200
        if chemin == '/tournaments':
            return [{'tournamentId': 17, 'tournamentName': 'Premier League', 'categoryName': 'England'},
                    {'tournamentId': 18, 'tournamentName': 'Premier League', 'categoryName': 'Wales'},
                    {'tournamentId': 19, 'tournamentName': 'Premier League 2', 'categoryName': 'England'},
                    {'tournamentId': 34, 'tournamentName': 'Ligue 1', 'categoryName': 'France'},
                    {'tournamentId': 35, 'tournamentName': 'Ligue 1 Women', 'categoryName': 'France'},
                    {'tournamentId': 7, 'tournamentName': 'UEFA Champions League', 'categoryName': 'International Clubs'},
                    {'tournamentId': 8, 'tournamentName': 'UEFA Champions League, Qualification', 'categoryName': 'International Clubs'},
                    {'tournamentId': 8, 'tournamentName': 'Serie A', 'categoryName': 'Italy'},
                    {'tournamentId': 9, 'tournamentName': 'Serie A', 'categoryName': 'Italy'}], 200
        if chemin == '/markets':
            return marches if marches is not None else [{'marketId': 101, 'marketName': '1X2'}, {'marketId': 104, 'marketName': '1X2 - 1st Half'},
                                                        {'marketId': 201, 'marketName': 'Match Result'}], 200
        F = [_fx(1, k, 'A', 'B'), _fx(2, k, 'C', 'D', (1.5, 4.2, 6.8))]
        if not labels:
            for f in F:
                for v in f['odds']['pinnacle'].values():
                    v['bookmakerOutcomeId'] = ''
        return F, 200
    return api


def test_sonde_ecrit_la_config_seulement_si_tout_est_clair():
    cf, appels, J, T = CF(), [], [], []
    c = SF.sonde(cf, _api_sonde(appels), N, journal=J.append, environ={}, envoyer=T.append)
    assert c is not None and c['sport_id'] == 10 and c['marche'] == {'id': 101, 'issues': [101, 102, 103], 'ordre': 'etiquettes', 'nom': '1X2'}
    assert c['tournois'] == {'F1': 34, 'E0': 17, 'CL': 7}                            # Serie A ambiguë : pas prise
    assert len(appels) <= SF.MAX_SONDE and cf.json(SF.CLE_CONFIG) == c and cf.json(SF.CLE_SONDE)['ambigus'] == ['I1']
    assert J[-1].startswith('::warning::sonde prix foot : configuration écrite') and 'I1' in J[-1]
    assert not re.search(r'(?i)premier league|ligue 1|pinnacle|oddspapi', J[-1])
    # forcer une compétition ambiguë par la variable de dépôt
    c = SF.sonde(CF(), _api_sonde([]), N, journal=J.append, environ={'FOOT_PRIX_TOURNOIS': 'I1=9'}, envoyer=T.append)
    assert c['tournois']['I1'] == 9
    # sans étiquettes : ordre par identifiant croissant
    assert SF.sonde(CF(), _api_sonde([], labels=False), N, journal=J.append, environ={}, envoyer=T.append)['marche']['ordre'] == 'identifiants'
    # marché pas reconnu par son nom : rien écrit, la collecte ne démarre pas
    cf = CF()
    assert SF.sonde(cf, _api_sonde([], marches=[{'marketId': 101, 'marketName': 'Winner'}]), N, journal=J.append, environ={},
                    envoyer=T.append) is None
    assert SF.CLE_CONFIG not in cf.o and 'pas concluante' in J[-1]
    # garde « sondes » refusée : aucune requête
    appels = []
    g = Q.garde('sondes', ov=FauxOV(), doc=_doc(2000, jours=2), maintenant=N)
    assert SF.sonde(CF(), _api_sonde(appels), N, journal=J.append, garde=g, environ={}, envoyer=T.append) is None and appels == []


# ================================================================================================= 6. workflows, worker
def test_workflows_et_worker():
    fp = (WF / 'foot_prix.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name:(.*)$', fp, re.M).group(1)
    assert ': ' not in nom and "cron: '23 6,11,15,19 * * *'" in fp and '/scripts/quota_oddspapi.py' in fp and '/foot/*.py' in fp
    assert 'python scripts/discret.py -- python foot/suivi_prix_foot.py' in fp and 'foot/prix_direct_foot.py --construire' in fp
    for m in ('sonde', 'suivi', 'avant'):
        assert f'- {m}' in fp
    for f in WF.glob('*.yml'):
        n = re.search(r'^name:(.*)$', f.read_text(encoding='utf-8'), re.M)
        assert n is None or ': ' not in n.group(1), f.name
    assert '/scripts/quota_oddspapi.py' in (WF / 'basket_cotes.yml').read_text(encoding='utf-8')
    assert '/scripts/quota_oddspapi.py' in (WF / 'pronostics_quotidien.yml').read_text(encoding='utf-8')
    hc = (WF / 'health_check.yml').read_text(encoding='utf-8')
    assert 'R2_ACCESS_KEY_ID: ${{ secrets.R2_ACCESS_KEY_ID }}' in hc
    for f in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        assert not re.search(r'(?i)rapidapi', (WF / f).read_text(encoding='utf-8')), f
    for f in list((R / 'Tennis_Edge_Lab').glob('*.py')) + list((R / 'Tennis_Edge_Lab').glob('*.js')):
        assert not re.search(r'(?i)rapidapi', f.read_text(encoding='utf-8', errors='replace')), f.name
    dep = (WF / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_foot_prix_1072.mjs' in dep and (R / 'workers' / 'algo' / 'test_foot_prix_1072.mjs').exists()
    w = _src('workers/algo/worker.js')
    assert "export async function footPrixAvant(" in w and "FOOT_PRIX_DEPUIS = Date.parse('2026-12-26T00:00:00Z')" in w
    i = w.index("if (c === '* * * * *')")
    assert 'footPrixAvant(env' in w[i:i + 3000] and "workflows/foot_prix.yml/dispatches" in w
