"""1046 — les vraies lignes joueurs NBA de la référence pour le radar des repères : catalogue des marchés (ligne =
handicap), noms par /players?playerIds, rattachement au document par le nom, une seule fois par match ; journal en
nombres seulement ; le radar ne lit que les lignes de CE match."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import cotes_basket as CB  # noqa: E402
import radar_reperes_nba as RR  # noqa: E402

N = dt.datetime(2026, 12, 16, 22, 7, tzinfo=dt.timezone.utc)
MARCHES = [{'marketId': 111678, 'marketName': 'Player Points', 'playerProp': True, 'handicap': 24.5, 'period': 'result',
            'outcomes': [{'outcomeId': 1, 'outcomeName': 'Over'}, {'outcomeId': 2, 'outcomeName': 'Under'}]},
           {'marketId': 111679, 'marketName': 'Player Points', 'playerProp': True, 'handicap': 25.5, 'period': 'result',
            'outcomes': [{'outcomeId': 1, 'outcomeName': 'Over'}, {'outcomeId': 2, 'outcomeName': 'Under'}]},
           {'marketId': 111762, 'marketName': 'Player Rebounds', 'playerProp': True, 'handicap': 7.5, 'period': 'result',
            'outcomes': [{'outcomeId': 1, 'outcomeName': 'Over'}, {'outcomeId': 2, 'outcomeName': 'Under'}]},
           {'marketId': 111900, 'marketName': 'Player Points', 'playerProp': True, 'handicap': 6.5, 'period': 'p1'},
           {'marketId': 101, 'marketName': 'Moneyline', 'playerProp': False, 'handicap': 0}]


def e(book, pid, mid, oid, prix, **k):
    return dict({'outcomeId': oid, 'playerId': pid, 'price': prix, 'active': True, 'bookmaker': book, 'marketId': mid}, **k)


def odds():
    return {'fixtureId': 'f1', 'odds': {
        'pinnacle': {'a': e('pinnacle', 7, 111678, 1, 1.80), 'b': e('pinnacle', 7, 111678, 2, 2.05),
                     'c': e('pinnacle', 7, 111679, 1, 2.30), 'd': e('pinnacle', 7, 111679, 2, 1.62),
                     'g': e('pinnacle', 8, 111762, 1, 1.90), 'h': e('pinnacle', 8, 111762, 2, 1.90),
                     'i': e('pinnacle', 9, 111762, 1, 1.90), 'j': e('pinnacle', 9, 111762, 2, 1.90),
                     'k': e('pinnacle', 7, 111900, 1, 1.9)},
        '18bet': {'x': e('18bet', 7, 111679, 1, 9.0)}}}


class Coffre:
    def __init__(self, d):
        self.d = {k: json.dumps(v).encode() for k, v in d.items()}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, b):
        self.d[k] = b

    def json(self, k):
        return json.loads(self.d[k])


def coffre():
    doc = {'matchs': [{'id': 'm1', 'comp': 'N', 'debut': '2026-12-17T00:30Z',
                       'joueurs': {'dom': [{'id': 'N:1', 'nom': 'Jayson Tatum'}, {'id': 'N:2', 'nom': 'Al Horford'}],
                                   'ext': [{'id': 'N:3', 'nom': 'Kyle Kuzma'}]}}]}
    return Coffre({CB.CLE_CONFIG: {'sport_id': 11}, RR.CLE_DOC: doc,
                   CB.CLE_DEBUTS: {'fixtures': {'f1': {'t': '2026-12-17T00:30:00Z', 'comp': 'nba'},
                                                'f2': {'t': '2026-12-18T00:30:00Z', 'comp': 'nba'},
                                                'e1': {'t': '2026-12-16T23:00:00Z', 'comp': 'euroleague'}}}})


def api_factice(appels):
    def api(c, p):
        appels.append((c, p))
        if c == '/markets':
            return MARCHES, 200
        if c == '/fixtures/odds':
            return odds(), 200
        if c == '/players':
            return [{'playerId': 7, 'playerName': 'Tatum, Jayson'}, {'playerId': 8, 'playerName': 'Horford, Al'},
                    {'playerId': 9, 'playerName': 'Inconnu, Joueur'}], 200
        return None, 404
    return api


def test_catalogue_et_statistiques():
    c = CB.catalogue_nba(MARCHES)
    assert set(c) == {'111678', '111679', '111762'}                      # ni quart-temps ni marché d'équipe
    assert c['111678'] == {'stat': 'points', 'h': 24.5, 'issues': {'1': 'Over', '2': 'Under'}}
    assert CB.stat_du_marche('Player Points + Rebounds + Assists') == 'pts_reb_pas'
    assert CB.stat_du_marche('Player 3-Pointers Made') == 't3_reussis'
    assert CB.stat_du_marche('Player Points + Rebounds') is None and CB.stat_du_marche('Player Steals') is None
    assert CB.nom_simple('Jokić, Nikola') == 'nikola jokic' and CB.nom_simple('Jaren Jackson Jr.') == 'jaren jackson'


def test_ligne_la_plus_equilibree_ou_principale():
    cat = CB.catalogue_nba(MARCHES)
    E = CB.entrees_reference(odds())
    assert all(x['bookmaker'] == 'pinnacle' for x in E)
    ch = CB.choisir_lignes(E, cat)
    assert ch[('7', 'points')] == (24.5, [1.80, 2.05])
    E2 = E + [e('pinnacle', 7, 111679, 1, 2.30, mainLine=True)]
    assert CB.choisir_lignes(E2, cat)[('7', 'points')][0] == 25.5


def test_lignes_nba_de_bout_en_bout():
    cf, appels, journal = coffre(), [], []
    st = CB.lignes_nba(cf, api_factice(appels), N, journal=journal.append)
    assert [c for c, _ in appels] == ['/markets', '/fixtures/odds', '/players']          # f2 trop loin, EuroLeague exclue
    assert appels[2][1] == {'playerIds': '7,8,9'}
    L = cf.json(CB.CLE_LIGNES_NBA)
    assert L['N:1']['points'] == 24.5 and L['N:2']['rebonds'] == 7.5 and 'N:3' not in L
    assert L['N:1']['debut'] == '2026-12-17T00:30:00Z' and L['_meta']['fixtures'] == {'f1': '2026-12-16T22:07:00Z'}
    assert st['lignes'] == 2 and st['non_relies'] == 1
    for interdit in ('Tatum', 'Horford', '24', '1.8', 'pinnacle'):
        assert interdit not in journal[0], interdit
    # deuxième passage : le match est déjà relevé, noms et catalogue en cache → aucune requête
    appels.clear()
    CB.lignes_nba(cf, api_factice(appels), N + dt.timedelta(minutes=30), journal=journal.append)
    assert appels == []
    # le lendemain, la ligne d'hier est retirée
    CB.lignes_nba(cf, api_factice([]), N + dt.timedelta(hours=12), journal=journal.append)
    assert 'N:1' not in cf.json(CB.CLE_LIGNES_NBA)


def test_sans_configuration_rien():
    appels = []
    assert CB.lignes_nba(Coffre({}), api_factice(appels), N, journal=lambda t: None) is None and appels == []


def test_radar_ne_lit_que_les_lignes_du_match():
    V = {'_meta': {}, 'N:1': {'debut': '2026-12-17T00:30:00Z', 'points': 24.5}, 'N:2': {'debut': '2026-12-16T00:30:00Z', 'points': 9.5}}
    assert RR.lignes_du_match(V, {'debut': '2026-12-17T00:30Z'}) == {'N:1': V['N:1']}
    assert RR.lignes_du_match(None, {'debut': '2026-12-17T00:30Z'}) == {}


def test_workflow():
    y = (R / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
    assert "cron: '7 16 * * *'" in y and "cron: '7 22 * * *'" in y and '          - lignes_nba\n' in y
    assert "startsWith(github.event.schedule, '7 ') && 'lignes_nba'" in y
    assert y.count("!startsWith(github.event.schedule, '7 ')") == 2


class CoffreEtag(Coffre):
    """1165 : avec get_with_etag et put(..., if_match / create_only) comme le vrai coffre."""
    def get_with_etag(self, k):
        return (self.d[k], 'e') if k in self.d else None

    def put(self, k, b, **_):
        self.d[k] = b


def test_1165_archive_des_lignes():
    base = coffre()
    cf = CoffreEtag({})
    cf.d = dict(base.d)
    journal = []
    st = CB.lignes_nba(cf, api_factice([]), N, journal=journal.append)
    cle = CB.PREFIXE_ARCHIVE_NBA + '2026-12.jsonl'
    L = [json.loads(x) for x in cf.d[cle].decode().splitlines()]
    assert sorted((x['joueur'], x['stat'], x['ligne']) for x in L) == [('N:1', 'points', 24.5), ('N:2', 'rebonds', 7.5)]
    assert all(x['type'] == 'ligne' and x['fixture'] == 'f1' and x['debut'] == '2026-12-17T00:30:00Z' and len(x['prix']) == 2 for x in L)
    assert st['archivees'] == 2 and journal[-1].endswith('2 archivée(s)')
    # second passage le lendemain : rien de nouveau, l'archive ne change pas (jamais effacée)
    avant = cf.d[cle]
    CB.lignes_nba(cf, api_factice([]), N + dt.timedelta(hours=12), journal=journal.append)
    assert cf.d[cle] == avant
    for interdit in ('Tatum', 'Horford', '24', 'pinnacle'):
        assert interdit not in journal[-1], interdit
