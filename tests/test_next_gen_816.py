"""816 : les matchs Next Gen (Next Gen ATP Finals, Djeddah) sont hors algo — ni pronostic, ni bilan, ni Arena."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))
sys.path.insert(0, str(R / 'scripts'))
import matchs_tennisapi as MT  # noqa: E402
import pronostics_du_jour as PD  # noqa: E402


def test_reconnaissance():
    for n in ('ATP Next Gen Finals', 'Next Gen ATP Finals, Jeddah', 'NextGen Finals', 'Next-Gen', 'ATP Jeddah', 'ATP Djeddah'):
        assert PD.tournoi_hors_algo(n), n
    for n in ('ATP World Tour Finals Men Singles', 'ATP Paris', 'ATP Challenger Genova', 'WTA Finals Women Singles', None):
        assert not PD.tournoi_hors_algo(n), n


def test_pronostics_sans_next_gen(tmp_path):
    debut = (dt.datetime.utcnow() + dt.timedelta(hours=5)).strftime('%Y-%m-%dT%H:%M:%SZ')
    L = [{'commence_time': debut, 'home_team': 'Joao Fonseca', 'away_team': 'Learner Tien', 'sport_title': 'ATP Next Gen Finals'},
         {'commence_time': debut, 'home_team': 'Casper Ruud', 'away_team': 'Rafael Jodar', 'sport_title': 'ATP Paris'}]
    (tmp_path / 'matches_oddspapi.json').write_text(json.dumps(L), encoding='utf-8')
    S = [{'commence_time': debut, 'home_team': 'Jakub Mensik', 'away_team': 'Alex Michelsen', 'sport_title': 'ATP Jeddah',
          'tournoi_tennisapi': 'Next Gen ATP Finals, Jeddah'}]
    (tmp_path / 'matchs_tennisapi.json').write_text(json.dumps(S), encoding='utf-8')
    out = PD.matchs_a_venir(str(tmp_path), dt.datetime.utcnow())
    assert [(x['home'], x['away']) for x in out] == [('Casper Ruud', 'Rafael Jodar')]


def test_tennisapi_sans_next_gen():
    t0 = dt.datetime(2026, 12, 9, 8, tzinfo=dt.timezone.utc)
    def ev(i, nom):
        return {'id': i, 'startTimestamp': int((t0 + dt.timedelta(hours=3)).timestamp()), 'status': {'type': 'notstarted'},
                'homeTeam': {'name': 'A B'}, 'awayTeam': {'name': 'C D'}, 'tournament': {'name': nom, 'uniqueTournament': {}}}
    L = MT.matchs_du_document({'events': [ev(1, 'Next Gen ATP Finals, Jeddah, Saudi Arabia'), ev(2, 'Metz, France')]}, 'ATP', t0)
    assert [m['id'] for m in L] == ['tennisapi_2']


def test_bilan_et_arena():
    src = (R / 'simulateur' / 'pronostics_du_jour.py').read_text(encoding='utf-8')
    assert "if tournoi_hors_algo(r.get('tournoi')):" in src                     # un Next Gen déjà affiché n'entre pas au bilan
    assert 'next\\s*-?\\s*gen' in (R / 'arena' / 'tools' / 'import_matches.py').read_text(encoding='utf-8')
