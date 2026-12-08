"""568 : les jeux d'Algo — « Plus ou moins ? » (statistiques de la saison, scripts/jeu_stats.py) et « Algo Smash »,
leur page commune, les liens depuis l'accueil et l'Arena, la publication (pages.yml) et les routes du site."""
import gzip
import json
import os
import subprocess
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import jeu_stats as JS  # noqa: E402


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


def _ecrire(p, lignes):
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


def _stats(m, v, ac=10):
    return [{'matches': m, 'wins': v, 'aces': ac * m, 'doubleFaults': 2 * m, 'firstServePointsScored': 70, 'firstServePointsTotal': 100,
             'secondServePointsScored': 25, 'secondServePointsTotal': 50, 'opponentBreakPointsScored': 2, 'opponentBreakPointsTotal': 6,
             'breakPointsScored': 3, 'breakPointsTotal': 8, 'tiebreaksWon': 2, 'tiebreakLosses': 1, 'tournamentsWon': 1, 'groundType': 'Clay'}]


def test_joueurs_du_jeu(tmp_path):
    d = tmp_path / 'historique' / 'stats_annee'
    d.mkdir(parents=True)
    _ecrire(d / '2026.jsonl.gz', [
        {'an': 2026, 'id': 1, 'nom': 'Ana Pérez', 'stats': _stats(20, 15)},
        {'an': 2026, 'id': 2, 'nom': 'Bo Li', 'stats': _stats(4, 2)},               # trop peu de matchs cette année…
        {'an': 2026, 'id': 3, 'nom': 'Cy Do', 'stats': _stats(30, 20)},             # hors du top 150
        {'an': 2026, 'id': 4, 'nom': 'France', 'stats': []}])
    _ecrire(d / '2025.jsonl.gz', [{'an': 2025, 'id': 2, 'nom': 'Bo Li', 'stats': _stats(40, 30)}])   # … l'année d'avant
    _ecrire(d / 'classements.jsonl.gz', [
        {'id': 1, 'classements': [{'rankingClass': 'team', 'type': 6, 'ranking': 12}]},
        {'id': 2, 'classements': [{'rankingClass': 'team', 'type': 5, 'ranking': 40}]},
        {'id': 3, 'classements': [{'rankingClass': 'team', 'type': 5, 'ranking': 151}]}])
    J = JS.joueurs(str(tmp_path))
    assert [(j['n'], j['c'], j['r'], j['an']) for j in J] == [('Bo Li', 'ATP', 40, 2025), ('Ana Pérez', 'WTA', 12, 2026)]
    a = J[1]
    assert a['m'] == 20 and a['v'] == 15 and a['ac'] == 10.0 and a['ti'] == 1 and a['tb'] == [2, 1]
    sortie = tmp_path / 'jeu_stats.json'
    assert JS.main(['x', str(sortie), str(tmp_path)]) == 0
    assert json.loads(sortie.read_text(encoding='utf-8'))['descriptif_seulement'] is True


def test_publication_et_routes():
    # 789 (Lucas : « on va enlever les jeux de l'algo ») : plus publiés ; adresses → accueil (301), API → 410
    p = lire('.github', 'workflows', 'pages.yml')
    assert 'scripts/jeu_stats.py\n' in p                                   # gardé : pages_seo s'en sert (joueurs à suivre)
    assert 'python3 scripts/jeu_stats.py _site/algo/jeu_stats.json .' not in p
    assert 'cp algo/jeux.html algo/plus-ou-moins.html algo/algo-smash.html _site/algo/' not in p
    w = lire('workers', 'algo', 'worker.js')
    assert "'/plus-ou-moins': 'plus-ou-moins.html'" not in w and "'/jeux': 'jeux.html'" not in w and 'apiJeux' not in w
    assert "if (JEUX_RETIRES.has(url.pathname) || url.pathname.startsWith('/jeux/api/')) return jeuxRetires(url);" in w
    assert "'jeux', 'jeu_pom', 'jeu_smash', 'jeu_partage'" in lire('workers', 'algo', 'ventes.js')


def test_pages_des_jeux():
    pom, sm, hub = lire('algo', 'plus-ou-moins.html'), lire('algo', 'algo-smash.html'), lire('algo', 'jeux.html')
    for h in (pom, sm, hub):
        assert '/mascotte/' in h
        assert "/jeux/api/classement?jeu=" in h
        for mot in ('marché', 'pinnacle', 'bookmaker', 'workers.dev', 'github'):
            assert mot not in h.lower(), mot
        assert 'value' not in h and 'Value ' not in h                  # (setValueAtTime du son : une fonction du navigateur)
    assert "le % de l'algo" in pom and "le % de l'algo" in hub        # descriptif : le jeu ne change pas le %
    assert "fetch('/jeu_stats.json'" in pom and "body:JSON.stringify({jeu:'pom',score:n})" in pom
    assert "body:JSON.stringify({jeu:'smash',score:n})" in sm and "navigator.vibrate" in sm and "visibilitychange" in sm
    assert 'function top(' not in hub                              # window.top ne se remplace pas
    i = lire('algo', 'index.html')
    assert 'class="hero-carte hc-jeux"' not in i and 'href="/jeux"' not in i          # 789 : retirés de l'accueil
    assert 'id="l-jeux"' not in lire('algo', 'arena.html')


def test_script_python_311():
    r = subprocess.run([sys.executable, '-m', 'py_compile', os.path.join(R, 'scripts', 'jeu_stats.py')], capture_output=True)
    assert r.returncode == 0, r.stderr
