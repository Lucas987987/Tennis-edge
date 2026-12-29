"""1180 : le fantôme du direct NBA — rejeu exact du modèle 1179 sur la saison, bilan privé, journal public en nombres."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
import fantome_direct_nba as FD  # noqa: E402


class Coffre(dict):
    def get(self, k):
        return dict.get(self, k)

    def put(self, k, v, content_type=None):
        self[k] = v


def _ligne(saison, jour, i, cur=2.0):
    inst = [[3.0 * (k + 1), 0, cur * (k + 1), 1.0 * k, 1.0 * k, 0.0] for k in range(7)]
    return {'saison': saison, 'jour': jour, 'i': str(i), 'prol': 0, 'inst': inst, 'ecart': [3] * 7,
            's0': [30.0, 18.0, 7.0, 5.0, 2.0], 'reel': [31.0, 2.0, 18.0, 7.0, 6.0, 2.0], 'conc': [True] * 6}


def test_1180_bilan_et_une_fois_par_jour():
    rows = [_ligne(2026, '2027-01-0%d' % (1 + i % 9), 1000 + i) for i in range(40)] + [_ligne(2026, '2026-11-01', 9)]
    cf, journal = Coffre(), []
    t = dt.datetime(2027, 1, 10, 12, tzinfo=dt.timezone.utc)
    assert FD.passage(cf, t, journal.append, rows=rows) == 'ok'
    B = json.loads(cf[FD.CLE_BILAN])['bilan']
    assert set(B) == {'points', 'rebonds', 'passes', 't3_reussis'}
    for b in B.values():
        assert b['depuis']['joueurs'] <= 40 and b['saison']['joueurs'] >= b['depuis']['joueurs']
        assert b['depuis']['verdict'].startswith('en cours')
    assert all(l.startswith('Fantôme direct NBA · ') and '%' not in l for l in journal)
    assert FD.passage(cf, t + dt.timedelta(hours=3), journal.append, rows=rows) == 'deja'
