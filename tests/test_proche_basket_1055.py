"""1055 — mode proche du basket : une requête pour les matchs qui commencent dans 20 min à 4 h, sous garde-fou de quota."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import cotes_basket as CB  # noqa: E402

N = dt.datetime(2026, 12, 17, 18, 35, tzinfo=dt.timezone.utc)


class Coffre:
    def __init__(self, d):
        self.d = {k: json.dumps(v).encode() for k, v in d.items()}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, b, **kw):
        self.d[k] = b if isinstance(b, bytes) else str(b).encode()


def debuts():
    t = lambda m: (N + dt.timedelta(minutes=m)).strftime('%Y-%m-%dT%H:%M:%SZ')  # noqa: E731
    return {'fixtures': {'a': {'t': t(90), 'comp': 'euroleague'}, 'b': {'t': t(10), 'comp': 'nba'},
                         'c': {'t': t(300), 'comp': 'nba'}, 'd': {'t': t(230), 'comp': 'nba'}}}


def test_matchs_proches():
    assert CB.a_suivre_proche(debuts(), N) == ['a', 'd']                        # ni à 10 min (avant), ni à 5 h


def test_une_requete_et_garde_fou(monkeypatch):
    appels = []
    monkeypatch.setattr(CB, 'demander', lambda cf, api, config, params, m, x, j: (appels.append(params) or ([], 200)))
    monkeypatch.setattr(CB, '_ranger', lambda *a, **k: 'ok')
    cf = Coffre({CB.CLE_CONFIG: {'tournois': {}}, CB.CLE_DEBUTS: debuts()})
    assert CB.proche(cf, None, N, journal=lambda t: None) == 'ok'
    assert appels == [{'fixtureIds': 'a,d'}]
    monkeypatch.setattr(CB, 'quota_garde', lambda cf, m: 10)
    assert CB.proche(cf, None, N, journal=lambda t: None) == 'reserve' and len(appels) == 1
    assert CB.proche(Coffre({}), None, N, journal=lambda t: None) == 'sans_config'


def test_workflow():
    y = (R / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
    assert '          - proche\n' in y and y.count("inputs.mode == 'proche'") == 2
    assert "'proche': proche}" in (R / 'scripts' / 'cotes_basket.py').read_text(encoding='utf-8')
