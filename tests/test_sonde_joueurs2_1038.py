"""1038 — sonde 2 des lignes joueurs NBA, match par match (la sonde 933 n'en trouvait pas dans les cotes principales) :
au plus 3 requêtes, arrêt au premier chemin qui répond, rien que des nombres dans le journal, rien de publié."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import cotes_basket as CB  # noqa: E402

N = dt.datetime(2026, 12, 16, 9, 0, tzinfo=dt.timezone.utc)


class Coffre:
    def __init__(self, d):
        self.d = {k: json.dumps(v).encode() for k, v in d.items()}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, b):
        self.d[k] = b


def coffre():
    return Coffre({CB.CLE_SONDE: {'noms': {'111628': 'Over Under Player Points (incl. overtime)', '111': 'Moneyline'}},
                   CB.CLE_DEBUTS: {'fixtures': {'f2': {'t': '2026-12-17T01:00:00Z', 'comp': 'nba'},
                                                'f1': {'t': '2026-12-17T00:30:00Z', 'comp': 'nba'},
                                                'e1': {'t': '2026-12-16T18:00:00Z', 'comp': 'euroleague'}}}})


def test_disponible_au_deuxieme_chemin():
    appels, journal, tg = [], [], []
    rep = {'fixtureId': 'f1', 'odds': {'pinnacle': {'111628': {'marketId': 111628, 'outcomes': [{'playerName': 'Joueur A', 'price': 1.9}]}},
                                        'bet365': [{'marketId': 111628, 'playerName': 'Joueur B'}, {'marketId': 111, 'playerName': None}]}}

    def api(chemin, params):
        appels.append((chemin, params))
        return (None, 404) if len(appels) == 1 else (rep, 200)
    cf = coffre()
    r = CB.sonde_joueurs2(cf, api, N, envoyer=tg.append, journal=journal.append)
    assert appels == [('/fixtures/odds', {'fixtureId': 'f1'}), ('/odds', {'fixtureId': 'f1'})]      # le plus proche, puis arrêt
    assert r['verdict'] == 'disponible' and r['essais'][-1]['selections_joueurs'] == 2
    assert r['essais'][-1]['par_book'] == {'pinnacle': 1, 'bet365': 1} and r['essais'][-1]['marches_joueurs_vus'] == ['111628']
    assert json.loads(cf.d[CB.PREFIXE + 'sonde_joueurs2.json'])['verdict'] == 'disponible'
    assert 'Joueur A' not in journal[0] and '1.9' not in journal[0] and '✅' in tg[0]


def test_absent_trois_requetes_au_plus():
    appels = []

    def api(chemin, params):
        appels.append(chemin)
        return None, 404
    r = CB.sonde_joueurs2(coffre(), api, N, envoyer=lambda t: None, journal=lambda t: None)
    assert len(appels) == 3 and r['verdict'] == 'absent'


def test_sans_match_aucune_requete():
    r = CB.sonde_joueurs2(Coffre({}), lambda c, p: (_ for _ in ()).throw(AssertionError('requête')), N, envoyer=lambda t: None, journal=lambda t: None)
    assert r is None
    y = (R / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
    assert '          - sonde_joueurs2\n' in y


def test_sonde3_forme_sans_nombre():
    """1042 : la forme des entrées des marchés joueurs, jamais un nombre dans le journal."""
    rep = {'fixtureId': 'f1', 'bookmakerOdds': {'pinnacle': {'markets': {'111628': {'marketId': 111628, 'outcomes': {
        '1': {'outcomeId': 1, 'players': {'0': {'playerId': 77, 'playerName': None, 'price': 1.87, 'line': 23.5}}}}}}}}}
    journal = []
    r = CB.sonde_joueurs3(coffre(), lambda c, p: (rep, 200), N, envoyer=lambda t: None, journal=journal.append)
    assert r['entrees'] == 1 and 'bookmakerOdds/pinnacle/markets/111628' in r['chemins']
    # 1043 : le journal public ne montre plus que des nombres de lignes (la forme reste au coffre, sans aucun texte)
    assert '1.87' not in journal[0] and '23.5' not in journal[0] and 'pinnacle' not in journal[0]
    assert 'entrées de marchés joueurs : 1' in journal[0]
    assert '1.87' not in json.dumps(r['exemples']) and 'pinnacle' not in json.dumps(r['exemples'])
