"""891 (12/12/2026, Lucas : « Il faudrait que l'on garde les informations de chaque quart temps ») : un match fini garde
le score de chaque quart-temps (EuroLeague / EuroCup : feuille officielle ByQuarter ; NBA : champ « quarts » de la
collecte), seulement si la somme des quarts redonne le score final ; la carte du match fini l'affiche (tableQuarts)."""
import gzip
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import previsions as P  # noqa: E402
import previsions_nba as PN  # noqa: E402


def test_europe(tmp_path):
    d = {'saison': 'E2026', 'resultats': [
        {'gamenumber': '1', 'homescore': '80', 'awayscore': '75', 'played': 'true'},
        {'gamenumber': '2', 'homescore': '90', 'awayscore': '88', 'played': 'true'},
        {'gamenumber': '3', 'homescore': '70', 'awayscore': '60', 'played': 'true'}],
        'feuilles': {
            '1': {'ByQuarter': [{'Team': 'A', 'Quarter1': 20, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 20},
                                {'Team': 'B', 'Quarter1': 15, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 20}]},
            '2': {'ByQuarter': [{'Team': 'A', 'Quarter1': 20, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 18, 'Extra1': 12},
                                {'Team': 'B', 'Quarter1': 20, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 18, 'Extra1': 10}]},
            '3': {'ByQuarter': [{'Team': 'A', 'Quarter1': 1, 'Quarter2': 1, 'Quarter3': 1, 'Quarter4': 1},
                                {'Team': 'B', 'Quarter1': 1, 'Quarter2': 1, 'Quarter3': 1, 'Quarter4': 1}]}}}
    with gzip.open(tmp_path / 'E2026.json.gz', 'wt', encoding='utf-8') as h:
        json.dump(d, h)
    Q = P.quarts_matchs(str(tmp_path), {('E', 2026, 1), ('E', 2026, 2), ('E', 2026, 3)})
    assert Q[('E', 2026, 1)] == [[20, 15], [20, 20], [20, 20], [20, 20]]
    assert Q[('E', 2026, 2)][-1] == [12, 10]                 # la prolongation en dernier
    assert ('E', 2026, 3) not in Q                           # la somme ne fait pas le score : rien plutôt que faux
    assert P.quarts_matchs(None, {('E', 2026, 1)}) == {}


def test_nba():
    m = {'pd': 100, 'pe': 90, 'quarts': [[25, 20], [25, 20], [25, 25], [25, 25]]}
    assert PN.quarts_valides(m) == m['quarts']
    assert PN.quarts_valides({'pd': 100, 'pe': 90, 'quarts': [[1, 1]] * 4}) is None
    assert PN.quarts_valides({'pd': 100, 'pe': 90}) is None


def test_page():
    s = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    assert "fini && (m.quarts || []).length ? tableQuarts(m, { quarts: m.quarts, a: m.pd, b: m.pe })" in s
    assert "r['quarts'] = m['quarts']" in (R / 'basket' / 'nba' / 'etude_nba.py').read_text(encoding='utf-8')
