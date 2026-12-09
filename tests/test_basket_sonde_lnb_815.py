"""815 : sonde Betclic Élite (api-prod.lnb.fr) — fonctions pures et passage complet simulé, aucun appel réseau."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'lnb'))
import sonde_lnb as S  # noqa: E402

JETON = 'eyJ' + 'x' * 60


def test_extraire_jeton():
    assert S.extraire_jeton({'token': JETON}) == JETON
    assert S.extraire_jeton({'data': {'access_token': JETON}}) == JETON
    assert S.extraire_jeton({'token': 'court'}) is None and S.extraire_jeton(None) is None


def test_extraire_routes_et_scripts():
    js = ('fetch("https://api-prod.lnb.fr/match/getCalendarByDivision?x=1");a="altrstats/getMatchBoxscore";'
          'b="/competition/getMainCompetition";c="teams/logo.png"')
    r = S.extraire_routes(js)
    assert r == ['altrstats/getMatchBoxscore', 'competition/getMainCompetition', 'match/getCalendarByDivision']
    html = '<script src="/_next/static/chunks/a.js"></script><script defer src="https://cdn.x/b.js?v=2"></script>'
    assert S.scripts_page(html) == ['https://www.lnb.fr/_next/static/chunks/a.js', 'https://cdn.x/b.js?v=2']


def test_trouver_textes_elite():
    j = {'data': [{'name': 'Betclic ÉLITE', 'external_id': 200}, {'name': 'ÉLITE 2', 'external_id': 201}]}
    assert S.trouver(j, 'external_id') == [200, 201]
    assert [n for n in S.textes(j) if S.est_elite(n)] == ['Betclic ÉLITE']
    assert S.forme({'a': [1, 2], 'b': 'x'}) == {'a': [2, 'int'], 'b': 'str'}


def test_passage_complet_sans_jeton_ecrit(tmp_path, monkeypatch, capsys):
    def faux(url, headers=None, timeout=30, corps=None):
        if url.endswith('/api/token'):
            return 200, json.dumps({'token': JETON})
        if 'api-prod' in url:
            assert headers['Authorization'] == 'Bearer ' + JETON
            if 'getMainCompetition' in url:
                return 200, json.dumps({'data': [{'name': 'Betclic ÉLITE', 'external_id': 7}]})
            if 'getCalendar' in url:
                return 200, json.dumps({'data': [{'match_external_id': 99, 'home': 'A'}]})
            if 'getMatchBoxscore' in url:
                return 200, json.dumps({'players': [], 'quarter': [1]})
            return 404, ''
        if url.startswith('https://www.lnb.fr'):
            return 200, '<script src="/a.js"></script>' if not url.endswith('.js') else '"match/getCalendar" "match/getMatchBoxscore"'
        return 200, 'x'
    monkeypatch.setattr(S, 'brut', faux)
    monkeypatch.setattr(S, 'MAX_APPELS', 200)
    S.main(['--echantillon', str(tmp_path)])
    sortie = capsys.readouterr().out
    ech = (tmp_path / 'sonde_lnb.json').read_text(encoding='utf-8')
    assert JETON not in sortie and JETON not in ech                       # le jeton n'est jamais écrit
    assert 'jeton obtenu' in sortie and 'match/getCalendar' in sortie and "saisons avec l'élite : 2005" in sortie
    assert 'détail match/getMatchBoxscore?match_external_id' in sortie and "'quarter'" in sortie


def test_workflow_sans_secret():
    w = (R / '.github/workflows/basket_sonde_lnb.yml').read_text(encoding='utf-8')
    assert 'secrets.' not in w and 'contents: read' in w and 'workflow_dispatch' in w
    assert ': ' not in w.splitlines()[0][len('name: '):]
