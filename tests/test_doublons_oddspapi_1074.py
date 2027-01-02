"""1074 (18/12/2026, Lucas : « Oui je veux bien que tu enlèves les doubles ») — le cache commun des réponses du
fournisseur de prix (scripts/cache_oddspapi.py) : la courbe de la référence (fetch_clv / fetch_book_curves) et le
règlement (fetch_results_settlement / fetch_set_results) ne sont demandés qu'UNE fois pour un même match, la sortie de
chaque script est identique à avant, et sans cache (absent, illisible, ODDSPAPI_CACHE=off) chacun fait comme avant.
Faux fournisseur qui compte les appels, faux coffre en mémoire ; tout dans tmp_path, aucun réseau, aucun fichier du
dépôt écrit. Ni yaml, ni PIL, ni sklearn, ni scipy."""
import datetime as dt
import gzip
import json
import os
import pathlib
import re
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import cache_oddspapi as CO  # noqa: E402
import oddspapi_v5 as ov  # noqa: E402
import quota_oddspapi as Q  # noqa: E402
import fetch_clv as FC  # noqa: E402
import fetch_book_curves as FB  # noqa: E402
import fetch_set_results as FS  # noqa: E402
import fetch_results_settlement as FR  # noqa: E402

CLIENT_REEL = CO._client

UTC = dt.timezone.utc
H = '/fixtures/odds/historical'
S = '/fixtures/settlement'
TABLE = {'121': {'marketName': 'Winner', 'handicap': 0.0, 'outcomes': {'121': '1', '122': '2'}},
         '12231': {'marketName': 'Total Sets Over Under', 'handicap': 2.5, 'outcomes': {'12231': 'Over', '12232': 'Under'}}}


# ================================================================================================= données d'essai
def _ms(d):
    return str(int(d.timestamp() * 1000))


def _serie(oid, mid, pts):
    return {_ms(t): {'outcomeId': oid, 'marketId': mid, 'price': p, 'limit': lim} for t, p, lim in pts}


def _historique(debut, fin, base=1.80, decal=0.0):
    """Une réponse /fixtures/odds/historical : vainqueur, set 1, set 2, total de sets ; points de debut-10 h à fin."""
    t = [debut - dt.timedelta(hours=10), debut - dt.timedelta(hours=3), debut - dt.timedelta(minutes=20), fin]
    h = [base + decal, base + 0.05 + decal, base - 0.02 + decal, 1.20]
    a = [round(1 / (1.04 - 1 / x), 3) for x in h]
    lim = [25, 50, 100, 100]
    return {'odds': {'pinnacle': {
        'o1': _serie(121, 121, list(zip(t, h, lim))),
        'o2': _serie(122, 121, list(zip(t, a, lim))),
        'o3': _serie(123, 123, list(zip(t[:3], [x + 0.1 for x in h[:3]], lim))),
        'o4': _serie(124, 123, list(zip(t[:3], [x + 0.1 for x in a[:3]], lim))),
        'o5': _serie(125, 125, list(zip(t[:3], [x + 0.2 for x in h[:3]], lim))),
        'o6': _serie(126, 125, list(zip(t[:3], [x + 0.2 for x in a[:3]], lim))),
        'o7': _serie(12231, 12231, list(zip(t[:3], [2.1, 2.15, 2.2], lim))),
        'o8': _serie(12232, 12231, list(zip(t[:3], [1.7, 1.68, 1.66], lim))),
    }}}


def _book(data, book):
    return {'odds': {book: data['odds']['pinnacle']}}


def _reglement(fini=True, sets=True):
    if not fini:
        return {'status': {'statusName': 'NotStarted', 'live': False, 'statusId': 0}, 'settlements': []}
    st = [{'marketId': 121, 'outcomeId': 121, 'status': 'WIN'}, {'marketId': 121, 'outcomeId': 122, 'status': 'LOSE'}]
    if sets:
        st += [{'marketId': 123, 'outcomeId': 124, 'status': 'WIN'}, {'marketId': 125, 'outcomeId': 125, 'status': 'WIN'}]
    return {'status': {'statusName': 'Finished', 'live': False, 'statusId': 2},
            'scores': {'result': {'participant1Score': 2, 'participant2Score': 1}}, 'settlements': st}


class Monde:
    """Trois matchs : f1 fini (commencé il y a 10 h), f2 en cours (40 min), f3 jamais réglé (20 h)."""

    def __init__(self):
        self.now = dt.datetime.now(UTC).replace(microsecond=0)
        n = self.now
        self.debuts = {'f1': n - dt.timedelta(hours=10), 'f2': n - dt.timedelta(minutes=40),
                       'f3': n - dt.timedelta(hours=20)}
        self.hist = {'f1': _historique(self.debuts['f1'], self.debuts['f1'] + dt.timedelta(hours=1, minutes=30)),
                     'f2': _historique(self.debuts['f2'], n - dt.timedelta(minutes=2), base=2.10),
                     'f3': _historique(self.debuts['f3'], self.debuts['f3'] + dt.timedelta(hours=2), base=1.55)}
        self.regl = {'f1': _reglement(), 'f2': _reglement(fini=False), 'f3': _reglement(fini=False)}
        self.appels = []

    def api_get(self, path, params=None, timeout=40, verbose=False):
        params = dict(params or {})
        self.appels.append((path, params.get('fixtureId'), params.get('bookmaker')))
        fid = params.get('fixtureId')
        if path == H:
            book = params.get('bookmaker')
            d = self.hist.get(fid)
            return (json.loads(json.dumps(d if book == 'pinnacle' else _book(d, book))), 200) if d else (None, 404)
        if path == S:
            return json.loads(json.dumps(self.regl[fid])), 200
        return None, 404

    def n(self, path, fid, book=None):
        return sum(1 for p, f, b in self.appels if p == path and f == fid and (book is None or b == book))

    def closing(self):
        out = {}
        for i, (fid, d) in enumerate(sorted(self.debuts.items())):
            ct = d.strftime('%Y-%m-%dT%H:%M:%SZ')
            pre = [p for p in self.hist[fid]['odds']['pinnacle']['o1'].items() if int(p[0]) <= int(_ms(d))]
            last_h = pre[-1][1]['price']
            last_a = [p for p in self.hist[fid]['odds']['pinnacle']['o2'].items() if int(p[0]) <= int(_ms(d))][-1][1]['price']
            out[f'{ct[:10]}_joueur_{i}a_joueur_{i}b'] = {
                'commence_time': ct, 'fixture_id': fid, 'home': f'Joueur {i}A', 'away': f'Joueur {i}B',
                'tournament': 'ATP Essai', 'date': ct[:10],
                'history': [{'mins_before': 30, 'home': last_h, 'away': last_a}]}
        return out


class Coffre:
    """Faux coffre R2 (get / get_with_etag / put conditionnel)."""

    class PreconditionFailed(Exception):
        pass

    def __init__(self):
        self.o, self.v, self.puts = {}, {}, []

    def get(self, k):
        return self.o.get(k)

    def get_with_etag(self, k):
        return None if k not in self.o else (self.o[k], f'e{self.v[k]}')

    def put(self, k, data, if_match=None, create_only=False, **_):
        if create_only and k in self.o:
            raise Coffre.PreconditionFailed(k)
        if if_match and (k not in self.o or if_match != f'e{self.v[k]}'):
            raise Coffre.PreconditionFailed(k)
        self.o[k] = bytes(data)
        self.v[k] = self.v.get(k, 0) + 1
        self.puts.append(k)

    def doc(self, k):
        return json.loads(gzip.decompress(self.o[k]))


class Casse(Coffre):
    def get(self, k):
        raise OSError('coffre injoignable')

    def get_with_etag(self, k):
        raise OSError('coffre injoignable')


@pytest.fixture
def env(monkeypatch):
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT', 'R2_HIST_MATERIALIZE', 'R2_V64_SHADOW',
              'ODDSPAPI_CACHE'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv('RAPIDAPI_KEY', 'essai')
    monkeypatch.setattr(ov, 'KEY', 'essai')
    monkeypatch.setattr(ov, 'QUOTA', {})
    monkeypatch.setattr(ov, 'QUOTA_HIT', False)
    monkeypatch.setattr(ov, '_CONSIGNATION_ARMEE', True)       # pas d'enregistrement atexit dans le processus des tests
    monkeypatch.setattr(ov, 'CONSO_PAR_POSTE', {})
    monkeypatch.setattr(ov, 'CONSOMMATEUR', 'sondes')
    monkeypatch.setattr(FC, 'COOLDOWN', 0)
    monkeypatch.setattr(FB, 'COOLDOWN', 0)
    monkeypatch.setattr(FS, 'COOL', 0)
    monkeypatch.setattr(FB, 'BOOKS', ['pinnacle', 'bet365'])
    monkeypatch.setattr(FB, 'NIVEAU1', ['pinnacle', 'bet365'])
    monkeypatch.setattr(FB, 'DERIVES_BOOKS', ['pinnacle'])
    return monkeypatch


def _installer(env, dossier, monde, coffre):
    """Un dossier de travail neuf (tmp_path), le faux fournisseur, le faux coffre (None = pas de cache)."""
    dossier.mkdir(parents=True, exist_ok=True)
    env.chdir(dossier)
    (dossier / 'closing_lines.json').write_text(json.dumps(monde.closing()), encoding='utf-8')
    (dossier / 'marches_oddspapi.json').write_text(json.dumps(TABLE), encoding='utf-8')
    env.setattr(ov, 'api_get', monde.api_get)
    env.setattr(ov, 'ECONOMIES_PAR_POSTE', {})
    env.setattr(CO, '_client', lambda: coffre)


def _lire_dossier(dossier):
    """Toutes les sorties des quatre scripts, normalisées (horodatages de passage et compteurs de requêtes retirés)."""
    out = {}
    for p in sorted(dossier.rglob('*')):
        if not p.is_file() or p.name == 'marches_oddspapi.json':
            continue
        rel = str(p.relative_to(dossier))
        txt = p.read_text(encoding='utf-8')
        if p.name == 'courbes_couverture.json':
            d = json.loads(txt)
            for k in ('ecrit_le', 'demandes', 'depuis_cache', 'quota_fin'):
                d.pop(k, None)
            txt = json.dumps(d, sort_keys=True)
        elif p.name == 'hist_curves_meta.json':
            d = json.loads(txt)
            d.pop('last_write', None)
            txt = json.dumps(d, sort_keys=True)
        elif p.name == 'resultats_oddspapi.json':
            d = json.loads(txt)
            for v in d.values():
                for k in ('resolved_at', 'arena_recheck_attempted', 'arena_confirmed_at'):
                    v.pop(k, None)
            txt = json.dumps(d, sort_keys=True)
        out[rel] = txt
    return out


def _quatre(ordre):
    for nom in ordre:
        {'clv': FC.main, 'courbes': FB.main, 'reglement': FR.main, 'sets': FS.main}[nom]()


# ================================================================================================= 1. la règle
def test_regle_ecrite_avant_le_code():
    src = (R / 'scripts' / 'cache_oddspapi.py').read_text(encoding='utf-8')
    assert 'RÈGLE ÉCRITE AVANT LE CODE' in src and '1074 (18/12/2026' in src
    assert src.index('RÈGLE ÉCRITE AVANT LE CODE') < src.index('import datetime')
    assert CO.CHEMINS == {'historique': H, 'reglement': S}
    assert CO.params('historique', 'f1') == {'fixtureId': 'f1', 'bookmaker': 'pinnacle'}      # = ov.historical
    assert CO.params('reglement', 'f1') == {'fixtureId': 'f1'}                                # = ov.settlement
    assert CO.cle('historique', 'id12', 'pinnacle') == 'prive/oddspapi/cache/historique/pinnacle/id12.json.gz'
    assert CO.cle('reglement', 'id/../x') == 'prive/oddspapi/cache/reglement/id_.._x.json.gz'
    assert CO.VOID_STATUSES == FR.VOID_STATUSES


def test_historique_finale():
    d0 = dt.datetime(2026, 12, 18, 10, 0, tzinfo=UTC)
    fini = _historique(d0, d0 + dt.timedelta(hours=1, minutes=30))
    f = lambda data, h: CO.historique_finale(data, 200, d0 + dt.timedelta(hours=h), d0)
    assert f(fini, 3.0) == (True, False)                         # 1 h 30 de calme, 3 h après le début
    assert f(fini, 2.9) == (False, False)                        # 1 h 24 seulement
    encours = _historique(d0, d0 + dt.timedelta(hours=2, minutes=50))
    assert f(encours, 3.0) == (False, False)
    assert f(encours, 24.0) == (True, False)                     # 24 h après : toujours finale
    avant = _historique(d0, d0 - dt.timedelta(minutes=5))        # aucun point après le début (début retardé ?)
    assert f(avant, 5.0) == (False, False)
    assert f({'odds': {}}, 5.9) == (False, True) and f({'odds': {}}, 6.0) == (True, True)
    assert f(None, 6.0) == (True, True)                          # erreur 404 : vide
    assert CO.historique_finale(fini, 200, d0 + dt.timedelta(hours=5), None) == (False, False)   # début inconnu


def test_reglement_finale():
    assert CO.reglement_finale(_reglement())
    assert not CO.reglement_finale(_reglement(sets=False))       # sets pas encore réglés : incomplet
    assert not CO.reglement_finale(_reglement(fini=False)) and not CO.reglement_finale(None)
    assert CO.reglement_finale({'status': {'statusName': 'Walkover'}, 'settlements': []})
    assert ov.reglement_depuis(_reglement()) == {'finished': True, 'winner': 'home', 'set1': 'away', 'set2': 'home',
                                                 'p1_sets': 2, 'p2_sets': 1, 'status_name': 'Finished',
                                                 'winner_from_market': True}


def test_settlement_result_inchange(monkeypatch):
    monkeypatch.setattr(ov, 'api_get', lambda path, params=None, **_: (_reglement(), 200) if path == S else (None, 404))
    assert ov.settlement_result('f1') == ov.reglement_depuis(_reglement())


def test_reutilisable_finale_passe_lente_et_apres():
    n = dt.datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ')
    doc = lambda **k: dict({'reponse': {}, 'nature': 'reglement', 'obtenu_le': iso(n - dt.timedelta(minutes=10)),
                            'debut': iso(n - dt.timedelta(hours=2)), 'finale': False}, **k)
    assert CO.reutilisable(doc(), n) and not CO.reutilisable(doc(), n, partielle=False)
    assert not CO.reutilisable(doc(obtenu_le=iso(n - dt.timedelta(minutes=31))), n)            # passe suivante
    lent = doc(obtenu_le=iso(n - dt.timedelta(hours=1, minutes=45)), debut=iso(n - dt.timedelta(hours=20)))
    assert CO.reutilisable(lent, n)                                # règlement absent depuis 18 h : une demande par passe
    assert not CO.reutilisable(dict(lent, obtenu_le=iso(n - dt.timedelta(hours=6, minutes=1))), n)
    fin = doc(finale=True, obtenu_le=iso(n - dt.timedelta(days=40)))
    assert CO.reutilisable(fin, n) and CO.reutilisable(fin, n, partielle=False)
    vide = doc(finale=True, vide=True, obtenu_le=iso(n - dt.timedelta(days=6)))
    assert CO.reutilisable(vide, n) and not CO.reutilisable(dict(vide, obtenu_le=iso(n - dt.timedelta(days=8))), n)
    assert not CO.reutilisable(fin, n, apres=n - dt.timedelta(days=39))                        # pas plus récente
    assert not CO.reutilisable(doc(obtenu_le=iso(n + dt.timedelta(hours=1))), n)               # futur : jamais
    assert not CO.reutilisable({'obtenu_le': iso(n)}, n) and not CO.reutilisable(None, n)


def test_une_finale_n_est_jamais_remplacee_et_journal_horodate():
    cf = Coffre()
    t0 = dt.datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    c = CO.ouvrir(cf=cf, maintenant=t0)
    k = CO.cle('reglement', 'f9')
    assert c.ranger('reglement', 'f9', None, _reglement(fini=False), 200, t0 - dt.timedelta(hours=1), 'tennis_resultats')
    assert not cf.doc(k)['finale']
    assert c.ranger('reglement', 'f9', None, _reglement(), 200, t0 - dt.timedelta(hours=1), 'tennis_resultats',
                    obtenu=t0 + dt.timedelta(minutes=5))
    d = cf.doc(k)
    assert d['finale'] and len(d['journal']) == 2 and d['journal'][0]['finale'] is False and d['poste'] == 'tennis_resultats'
    assert d['chemin'] == S and d['params'] == {'fixtureId': 'f9'} and d['module'] == 1074
    assert not c.ranger('reglement', 'f9', None, _reglement(fini=False), 200, t0, 'tennis_resultats')   # finale gardée
    assert cf.doc(k)['finale'] and len(cf.puts) == 2


# ================================================================================================= 2. les doubles
def test_courbe_de_reference_demandee_une_fois_entre_les_deux_scripts(env, tmp_path):
    m = Monde()
    cf = Coffre()
    _installer(env, tmp_path / 'avec', m, cf)
    _quatre(['clv', 'courbes'])
    # f1 (fini au moment de la demande de fetch_clv) : UNE requête pour les deux ; f2 (en cours) : redemandée par
    # fetch_book_curves (une réponse incomplète ne lui est jamais resservie) ; les autres books : comme avant
    assert m.n(H, 'f1', 'pinnacle') == 1 and m.n(H, 'f3', 'pinnacle') == 1 and m.n(H, 'f2', 'pinnacle') == 2
    assert m.n(H, 'f1', 'bet365') == 1
    assert ov.ECONOMIES_PAR_POSTE == {'tennis_courbes': 2}
    assert ov.CONSO_PAR_POSTE == {}                                   # le faux fournisseur court-circuite le compteur réseau
    couv = json.loads((tmp_path / 'avec' / 'courbes_couverture.json').read_text(encoding='utf-8'))
    assert couv['depuis_cache'] == 2 and couv['demandes'] == 4 and couv['paires_en_attente'] == 0
    k = CO.cle('historique', 'f1', 'pinnacle')
    assert cf.doc(k)['finale'] and cf.doc(k)['poste'] == 'tennis_clv' and cf.doc(k)['reponse'] == m.hist['f1']
    assert not cf.doc(CO.cle('historique', 'f2', 'pinnacle'))['finale']
    assert all(x.startswith('prive/oddspapi/cache/') for x in cf.o)
    assert not any(CO.cle('historique', 'f1', 'bet365') == x for x in cf.o)     # seul pinnacle est rangé
    # même chose sans cache : sorties IDENTIQUES, une requête de plus
    m2 = Monde()
    m2.now, m2.debuts, m2.hist = m.now, m.debuts, m.hist
    _installer(env, tmp_path / 'sans', m2, None)
    _quatre(['clv', 'courbes'])
    assert m2.n(H, 'f1', 'pinnacle') == 2 and ov.ECONOMIES_PAR_POSTE == {}
    assert _lire_dossier(tmp_path / 'avec') == _lire_dossier(tmp_path / 'sans')


def test_courbes_d_abord_puis_clv_relit_la_finale(env, tmp_path):
    m = Monde()
    cf = Coffre()
    _installer(env, tmp_path / 'a', m, cf)
    _quatre(['courbes', 'clv'])
    # f1, f3 : finales ; f2 (en cours) : réponse de la même passe (moins de 30 min), resservie à fetch_clv
    assert m.n(H, 'f1', 'pinnacle') == 1 and m.n(H, 'f2', 'pinnacle') == 1 and m.n(H, 'f3', 'pinnacle') == 1
    assert ov.ECONOMIES_PAR_POSTE == {'tennis_clv': 3}
    m2 = Monde()
    m2.now, m2.debuts, m2.hist = m.now, m.debuts, m.hist
    _installer(env, tmp_path / 'b', m2, None)
    _quatre(['courbes', 'clv'])
    assert _lire_dossier(tmp_path / 'a') == _lire_dossier(tmp_path / 'b')      # aucune valeur CLV ne change


def test_reglement_demande_une_fois_entre_les_deux_scripts(env, tmp_path):
    for ordre in (['clv', 'reglement', 'sets'], ['clv', 'sets', 'reglement']):
        m = Monde()
        cf = Coffre()
        d = tmp_path / ('avec_' + ordre[1])
        _installer(env, d, m, cf)
        _quatre(ordre)
        assert m.n(S, 'f1') == 1, ordre                               # réglé : une seule demande pour les deux
        assert m.n(S, 'f3') == 1, ordre                               # jamais réglé (20 h) : une demande par passe
        assert m.n(S, 'f2') == 1, ordre                               # en cours : fetch_set_results seul le demande
        assert sum(ov.ECONOMIES_PAR_POSTE.values()) == 2 and set(ov.ECONOMIES_PAR_POSTE) == {'tennis_resultats'}
        m2 = Monde()
        m2.now, m2.debuts, m2.hist = m.now, m.debuts, m.hist
        d2 = tmp_path / ('sans_' + ordre[1])
        _installer(env, d2, m2, None)
        _quatre(ordre)
        assert m2.n(S, 'f1') == 2 and m2.n(S, 'f3') == 2
        assert _lire_dossier(d) == _lire_dossier(d2), ordre
    sr = json.loads((tmp_path / 'avec_reglement' / 'set_results.json').read_text(encoding='utf-8'))
    assert list(sr.values()) == [{'match': 'home', 'set1': 'away', 'set2': 'home'}]


def test_repli_coffre_illisible_et_interrupteur(env, tmp_path):
    m = Monde()
    _installer(env, tmp_path / 'casse', m, Casse())
    _quatre(['clv', 'courbes', 'reglement', 'sets'])
    assert m.n(H, 'f1', 'pinnacle') == 2 and m.n(S, 'f1') == 2 and ov.ECONOMIES_PAR_POSTE == {}
    m2 = Monde()
    m2.now, m2.debuts, m2.hist = m.now, m.debuts, m.hist
    _installer(env, tmp_path / 'sans', m2, None)
    _quatre(['clv', 'courbes', 'reglement', 'sets'])
    assert _lire_dossier(tmp_path / 'casse') == _lire_dossier(tmp_path / 'sans')
    # ODDSPAPI_CACHE=off : aucun client, même avec les secrets
    env.setenv('ODDSPAPI_CACHE', 'off')
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        env.setenv(k, 'x')
    assert CLIENT_REEL() is None
    assert not CO.Cache(cf=CLIENT_REEL()).actif()
    env.delenv('ODDSPAPI_CACHE')
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        env.delenv(k)
    assert CLIENT_REEL() is None                                 # sans secrets : aucun client


def test_revérification_arena_exige_une_reponse_plus_recente(env, tmp_path):
    m = Monde()
    cf = Coffre()
    _installer(env, tmp_path / 'r', m, cf)
    FC.main()
    fid = 'f1'
    ancien = (m.now - dt.timedelta(hours=3)).isoformat()
    store = {fid: {'home': 'Joueur 0A', 'away': 'Joueur 0B', 'tournament': 'ATP Essai', 'winner': 'home',
                   'winner_name': 'Joueur 0A', 'set1': 'away', 'set2': 'home', 'provisional': True,
                   'resolved_at': ancien}}
    (tmp_path / 'r' / 'resultats_oddspapi.json').write_text(json.dumps(store), encoding='utf-8')
    c = CO.ouvrir(cf=cf)
    # réponse rangée juste après la lecture précédente (même passe) : pas « nouvelle » → redemandée
    c.ranger('reglement', fid, None, _reglement(), 200, m.debuts[fid], 'tennis_resultats',
             obtenu=m.now - dt.timedelta(hours=2, minutes=50))
    m.appels.clear()
    FR.main()
    assert m.n(S, fid) == 1
    st = json.loads((tmp_path / 'r' / 'resultats_oddspapi.json').read_text(encoding='utf-8'))
    assert st[fid]['provisional'] is False
    # réponse plus récente (rangée par fetch_set_results une heure après) : relue, aucune requête
    st[fid].update(provisional=True, resolved_at=ancien)
    st[fid].pop('arena_recheck_attempted')
    (tmp_path / 'r' / 'resultats_oddspapi.json').write_text(json.dumps(st), encoding='utf-8')
    k = CO.cle('reglement', fid)
    cf.o.pop(k)
    c.ranger('reglement', fid, None, _reglement(), 200, m.debuts[fid], 'tennis_resultats',
             obtenu=m.now - dt.timedelta(hours=1))
    m.appels.clear()
    FR.main()
    assert m.n(S, fid) == 0
    assert json.loads((tmp_path / 'r' / 'resultats_oddspapi.json').read_text(encoding='utf-8'))[fid]['provisional'] is False


# ================================================================================================= 3. le quota
def test_economies_comptees_a_part_de_la_consommation(monkeypatch, capsys):
    n = dt.datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    d = Q.fusionner({}, {'tennis_clv': 3}, {'remaining': 9000, 'limit': 50000, 'reset_s': 86400}, n,
                    economies={'tennis_courbes': 2, 'tennis_resultats': 4, 'inconnu': 1, 'x': 0})
    assert d['conso'] == {'tennis_clv': 3}
    assert d['economies'] == {'tennis_courbes': 2, 'tennis_resultats': 4, 'sondes': 1}
    assert d['economies_jours'][n.date().isoformat()]['tennis_resultats'] == 4
    d2 = Q.fusionner(d, {}, {'remaining': 49990, 'limit': 50000, 'reset_s': 30 * 86400}, n + dt.timedelta(days=2))
    assert d2['economies'] == {} and d2['periode_precedente']['economies']['tennis_resultats'] == 4   # renouvellement
    sans = Q.fusionner({}, {'foot': 1}, {}, n)
    assert 'economies' not in sans and 'economies_jours' not in sans                        # rien de plus sans cache
    # les décisions ne regardent jamais les économies
    doc = {'remaining': 40000, 'limit': 50000, 'reset_s': 10 * 86400, 'le': n.strftime('%Y-%m-%dT%H:%M:%SZ')}
    assert Q.decider(doc, 'tennis_resultats', 1, n) == Q.decider(dict(doc, economies={'tennis_resultats': 10 ** 6}),
                                                                 'tennis_resultats', 1, n)
    # consignation à la sortie : une ligne, des nombres seulement
    class CF:
        def __init__(self):
            self.o = {}

        def get(self, k):
            return self.o.get(k)

        def put(self, k, v, **_):
            self.o[k] = v

        def json(self, k):
            return json.loads(self.o[k])
    cf = CF()
    monkeypatch.setattr(Q, '_client', lambda: cf)
    assert Q.consigner_process({}, {}, economies={'tennis_courbes': 2}) is True
    assert cf.json(Q.CLE)['economies'] == {'tennis_courbes': 2} and cf.json(Q.CLE)['conso'] == {}
    assert capsys.readouterr().out.strip() == 'quota commun : 0 requête(s) consignée(s), 2 économisée(s) par le cache commun'
    assert any('économisée' in l for l in Q.etat(cf.json(Q.CLE), n))


def test_noter_economie_par_poste(monkeypatch):
    monkeypatch.setattr(ov, '_CONSIGNATION_ARMEE', True)
    monkeypatch.setattr(ov, 'ECONOMIES_PAR_POSTE', {})
    monkeypatch.setattr(ov, 'CONSOMMATEUR', 'tennis_courbes')
    ov.noter_economie()
    monkeypatch.setattr(ov, 'CONSOMMATEUR', 'tennis_resultats')
    ov.noter_economie(2)
    assert ov.ECONOMIES_PAR_POSTE == {'tennis_courbes': 1, 'tennis_resultats': 2}


def test_parts_rendues_a_la_marge():
    assert sum(p[1] for p in Q.PARTS.values()) + Q.RESERVE + Q.MARGE == Q.LIMITE_REF == 50000
    assert Q.part('tennis_courbes') == 12900 and Q.part('tennis_resultats') == 4300 and Q.MARGE + Q.part('hockey') == 1800   # 1268 : 400 de la marge au hockey
    assert Q.part('tennis_clv') == 4000 and Q.part('tennis_capture') == 16000        # le cœur du CLV ne perd rien
    src = (R / 'scripts' / 'quota_oddspapi.py').read_text(encoding='utf-8')
    i, j = src.index('RÈGLE ÉCRITE AVANT LE CODE'), src.index('import datetime')
    assert 'MARGE non attribuée' in src[i:j] and '1074 (18/12/2026' in src[i:j]


# ================================================================================================= 4. branchements, journaux
def test_branchements_et_workflows():
    s = lambda p: (R / p).read_text(encoding='utf-8')
    assert "cache.servir('historique', fid, book='pinnacle'" in s('scripts/fetch_clv.py')
    assert "partielle=False" in s('scripts/fetch_book_curves.py') and "if book == 'pinnacle':" in s('scripts/fetch_book_curves.py')
    assert "cache_rep.servir('reglement'" in s('scripts/fetch_set_results.py')
    assert s('scripts/fetch_results_settlement.py').count('cache.reglement(') == 3
    assert not re.search(r'\br\s*=\s*ov\.settlement_result\(', s('scripts/fetch_results_settlement.py') + s('scripts/fetch_set_results.py'))
    wf = R / '.github' / 'workflows'
    for f in ('fetch_clv.yml', 'fetch_book_curves.yml', 'fetch_results_settlement.yml', 'steam_pipeline.yml'):
        t = (wf / f).read_text(encoding='utf-8')
        assert "ODDSPAPI_CACHE: ${{ vars.ODDSPAPI_CACHE || 'on' }}" in t, f
        assert ': ' not in re.search(r'^name:(.*)$', t, re.M).group(1).strip(), f
        assert 'scripts/discret.py --' in t, f
    for f in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        assert 'rapidapi' not in (wf / f).read_text(encoding='utf-8').lower()


def test_ligne_de_journal_des_nombres_seulement():
    c = CO.ouvrir(cf=Coffre())
    c.stats.update(resservies=3, demandees=7, ecrites=7, illisibles=1)
    l = c.ligne('courbes des books')
    assert re.fullmatch(r"cache commun \(courbes des books\) : 3 réponse\(s\) resservie\(s\), 7 demandée\(s\), "
                        r"7 rangée\(s\), 1 illisible\(s\) — actif", l)
    assert not re.search(r'(?i)pinnacle|oddspapi|rapidapi|\d+[.,]\d', l)
    assert 'inactif' in CO.ouvrir(cf=None).ligne('x')
