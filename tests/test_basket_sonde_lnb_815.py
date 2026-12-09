"""815 / 817 : sonde Betclic Élite (BasketAPI, compétition 156) — fonctions pures et passage simulé, aucun appel réseau."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'lnb'))
import sonde_lnb as S  # noqa: E402

CLE = 'cle-secrete-' + 'z' * 30


def ev(i, ts, quarts=True, prol=False, st='finished'):
    hs = {'current': 80, **({f'period{k}': 20 for k in range(1, 5)} if quarts else {}), **({'overtime': 9} if prol else {})}
    return {'id': i, 'startTimestamp': ts, 'status': {'type': st}, 'homeScore': hs, 'tournament': {'name': 'LNB Élite'}}


def test_resume_matchs_et_feuille():
    r = S.resume_matchs([ev(1, 10), ev(2, 20, prol=True), ev(3, 5, quarts=False), ev(4, 30, st='postponed')])
    assert (r['matchs'], r['finis'], r['avec_4_quarts'], r['prolongations'], r['premier_ts'], r['dernier_ts']) == (4, 3, 2, 1, 5, 30)
    f = S.resume_feuille({'home': {'players': [{'statistics': {'secondsPlayed': 900, 'points': 7}}, {}], 'missingPlayers': [{}]},
                          'away': {'players': []}})
    assert f['home'] == {'joueurs': 2, 'avec_stats': 1, 'cles_stats': ['points', 'secondsPlayed'], 'minutes': True, 'absents': 1}


def test_passage_simule_sans_cle_ecrite(tmp_path, monkeypatch, capsys):
    vus = []

    def faux(url, headers, timeout=40):
        assert headers['X-RapidAPI-Key'] == CLE and headers['X-RapidAPI-Host'] == S.HOTE
        vus.append(url)
        if url.endswith('/seasons'):
            return 200, json.dumps({'seasons': [{'id': 30, 'year': '26/27'}, {'id': 29, 'year': '25/26'},
                                                {'id': 20, 'year': '18/19'}, {'id': 10, 'year': '10/11'}]})
        if '/matches/last/0' in url:
            return 200, json.dumps({'events': [ev(100 + len(vus), 1000), ev(200 + len(vus), 2000, prol=True)], 'hasNextPage': True})
        if url.endswith('/lineups'):
            return 200, json.dumps({'home': {'players': [{'statistics': {'secondsPlayed': 1}}]}, 'away': {'players': []}})
        if '/matches/next/0' in url:
            return 200, json.dumps({'events': [{'id': 9, 'roundInfo': {'round': 11}}]})
        return 200, json.dumps({'event': {'homeScore': {'period1': 1}, 'time': {'played': 1}}})
    monkeypatch.setattr(S, 'brut', faux)
    monkeypatch.setenv('RAPIDAPI_KEY', CLE)
    S.main(['--echantillon', str(tmp_path)])
    sortie = capsys.readouterr().out
    ech = (tmp_path / 'sonde_lnb.json').read_text(encoding='utf-8')
    assert CLE not in sortie and CLE not in ech                              # la clé n'est jamais écrite
    assert '4 saisons : de 10/11 à 26/27' in sortie and '2 avec les 4 quarts, 1 prolongations' in sortie
    assert 'minutes : True' in sortie and 'journée 11' in sortie
    assert len(vus) <= S.BUDGET and '/tournament/156/' in vus[0]


def test_workflow():
    w = (R / '.github/workflows/basket_sonde_lnb.yml').read_text(encoding='utf-8')
    assert 'RAPIDAPI_KEY: ${{ secrets.RAPIDAPI_KEY }}' in w and 'contents: read' in w and 'workflow_dispatch' in w
    assert ': ' not in w.splitlines()[0][len('name: '):]
