"""933 : sonde des lignes joueurs NBA (scripts/cotes_basket.py, mode sonde_joueurs) — 1 requête, rien de publié."""
import json
import pathlib
import sys
import datetime as dt

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import cotes_basket as CB  # noqa: E402


class Coffre(dict):
    def get(self, k):
        return super().get(k)

    def put(self, k, b):
        self[k] = b


NOMS = {'1': 'Moneyline (incl. OT)', '2': 'Total Points', '3': 'Player Points', '4': 'Player Rebounds', '5': 'Player Assists',
        '6': 'Team Total Points Home', '7': 'Points Handicap', '8': 'Player Points Over/Under'}


def test_marches_joueurs():
    assert set(CB.marches_joueurs(NOMS)) == {'3', '4', '5', '8'}


def test_sonde_joueurs():
    cf = Coffre({CB.CLE_CONFIG: json.dumps({'tournois': {'nba': 99}, 'book': 'pinnacle'}).encode(),
                 CB.CLE_SONDE: json.dumps({'noms': NOMS}).encode()})
    appels, msgs = [], []
    fx = [{'odds': {'pinnacle': {'a': {'marketId': 1, 'price': 1.8}, 'b': {'marketId': 3, 'price': 1.9, 'playerName': 'X'}}}},
          {'odds': {'pinnacle': {'a': {'marketId': 1, 'price': 2.1}}}}]

    def api(ch, p):
        appels.append((ch, p))
        return fx, 200
    r = CB.sonde_joueurs(cf, api, dt.datetime(2026, 12, 14, 12, tzinfo=dt.timezone.utc), envoyer=msgs.append, journal=lambda *_: None)
    assert len(appels) == 1 and appels[0][1]['tournamentId'] == 99
    assert r['verdict'] == 'disponible' and r['matchs_avec_lignes_joueurs'] == 1 and r['champs_noms'] == {'playerName': 1}
    assert json.loads(cf[CB.CLE_SONDE_J])['marches_joueurs_vus'] == ['3']
    assert CB.CLE_SONDE_J.startswith('prive/') and 'disponibles' in msgs[0]
    fx[:] = fx[1:]
    assert CB.sonde_joueurs(cf, api, dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc), envoyer=msgs.append, journal=lambda *_: None)['verdict'] == 'absent'
    assert CB.sonde_joueurs(Coffre(), api, dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc), journal=lambda *_: None) is None


def test_workflow():
    w = (R / '.github/workflows/basket_cotes.yml').read_text(encoding='utf-8')
    assert '          - sonde_joueurs\n' in w
