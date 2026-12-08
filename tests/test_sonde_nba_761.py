"""761 : sonde NBA (sources gratuites depuis GitHub) — fonctions pures seulement, aucun appel réseau."""
import datetime as dt
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import sonde_nba as S  # noqa: E402


def test_id_match():
    assert S.id_match(25, 1) == '0022500001' and S.id_match(10, 100) == '0021000100'


def test_noms_rapports():
    L = S.noms_rapports(dt.datetime(2026, 12, 8, 23, 40, tzinfo=dt.timezone.utc), heures=1)
    assert L[0] == 'Injury-Report_2026-12-08_06_30PM.pdf'                  # 18 h 40 à New York → 18 h 30
    assert 'Injury-Report_2026-12-08_06PM.pdf' in L and 'Injury-Report_2026-12-08_06_00PM.pdf' in L


def test_joueurs_feuille_et_forme():
    j = {'game': {'homeTeam': {'players': [{'played': '1', 'statistics': {'points': 3, 'assists': 1}},
                                           {'played': '0', 'status': 'INACTIVE', 'notPlayingReason': 'INACTIVE_INJURY'}]},
                  'awayTeam': {'players': []}}}
    f = S.joueurs_feuille(j)
    assert f['homeTeam'] == {'joueurs': 2, 'ont_joue': 1, 'inactifs': 1, 'raisons': ['INACTIVE_INJURY'], 'stats': ['assists', 'points']}
    assert S.forme({'a': [1, 2], 'b': 'x'}) == {'a': [2, 'int'], 'b': 'str'}


def test_workflow_sans_secret():
    w = (R / '.github/workflows/basket_sonde_nba.yml').read_text(encoding='utf-8')
    assert 'secrets.' not in w and 'contents: read' in w and 'workflow_dispatch' in w
