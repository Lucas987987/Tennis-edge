"""750 : sonde des compositions (blessures EuroLeague, API officielle, BasketAPI)."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import sonde_compositions as S  # noqa: E402


def test_texte_et_statuts():
    h = '<html><script>x=1</script><h2>Partizan</h2><p>Carlik <b>Jones</b> is out with a knee injury.</p><p>Bob is questionable.</p></html>'
    T = S.texte_de_page(h)
    assert T == ['Partizan', 'Carlik Jones is out with a knee injury.', 'Bob is questionable.']
    assert S.statut_de(T[1]) == 'absent' and S.statut_de(T[2]) == 'incertain' and S.statut_de('Smith returned to action') == 'disponible'


def test_relier():
    J = {'PAR': {'JONES, CARLIK': 'P1', 'JONES, TYRIQUE': 'P2'}}
    r = S.relier('Carlik Jones is out', J)
    assert [x['id'] for x in r] == ['P1']


def test_budget_et_europeen():
    assert S.BUDGET_RAPID <= 20
    assert S.europeen({'tournament': {'name': 'Euroleague, Regular Season'}})
    assert not S.europeen({'tournament': {'name': 'ACB'}})
    w = (R / '.github/workflows/basket_sonde_compositions.yml').read_text(encoding='utf-8')
    assert 'secrets.RAPIDAPI_KEY' in w and 'contents: read' in w


def test_repli_par_competitions_759(monkeypatch):
    import json as js
    appels = []

    def faux(url, headers=None, pause=0.6):
        appels.append(url)
        if '/matches/' in url and '/tournament/' not in url:
            return 204, ''
        if url.endswith('/tournament/138/seasons'):
            return 200, js.dumps({'seasons': [{'id': 77, 'year': '26/27', 'name': 'Euroleague 26/27'}]})
        ev = lambda i, st: {'id': i, 'status': {'type': st}, 'tournament': {'name': 'Euroleague'}, 'homeTeam': {'name': 'A'},
                            'awayTeam': {'name': 'B'}, 'startTimestamp': 1}
        if url.endswith('/season/77/matches/next/0'):
            return 200, js.dumps({'events': [ev(5, 'notstarted')]})
        if url.endswith('/season/77/matches/last/0'):
            return 200, js.dumps({'events': [ev(3, 'finished'), ev(4, 'finished')]})
        if url.endswith('/lineups'):
            return 200, js.dumps({'confirmed': False, 'home': {'players': [{'player': {'name': 'x'}}], 'missingPlayers': [{'player': {'name': 'y'}, 'reason': 1}]}, 'away': {}})
        return 200, '{}'
    monkeypatch.setattr(S, 'get', faux)
    monkeypatch.setenv('RAPIDAPI_KEY', 'essai')
    J = []
    out = S.sonde_rapid(J)
    assert sum('/matches/' in u and '/tournament/' not in u for u in appels) == 2          # deux jours vides puis repli
    assert any(u.endswith('/match/5/lineups') for u in appels) and any(u.endswith('/match/4/lineups') for u in appels)
    assert out['a_venir_lineups']['home']['absents'][0]['nom'] == 'y'
    assert out['requetes'] <= S.BUDGET_RAPID and not any('141' in u for u in appels)
