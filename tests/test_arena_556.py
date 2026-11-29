"""556 : Arena « Défie l'algo » — la page, ses règles, sa place dans le site et le déploiement."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_page_et_reglement():
    s = lire('algo/arena.html')
    for t in ("sans obligation d'achat", 'personnes majeures', 'au moins 30 choix jugés', "Ce jeu n'est pas un pari",
              'no purchase necessary', 'for adults', 'at least 30 judged picks', 'This game is not a bet',
              "sans les matchs ITF ni le match offert du jour", 'Seul le pseudo apparaît'):
        assert t in s, t
    for w in ('cote', 'marché', 'pinnacle', 'odds', 'value bet', 'workers.dev', 'github', 'leovegas', '4casters', 'bookmaker'):
        assert w not in s.lower(), w
    assert set(re.findall(r"fetch\('(/[^'+]+)", s)) <= {'/arena/api/'}
    assert "fetch('/arena/api/'+p" in s


def test_site_et_deploiement():
    w = lire('workers/algo/worker.js')
    assert "'/arena': 'arena.html'" in w and "if (url.pathname.startsWith('/arena/api/')) return apiArena(req, env, url);" in w
    assert 'gagnantDuMois(env)' in w
    assert 'cp algo/arena.html _site/algo/' in lire('.github/workflows/pages.yml')
    assert "await env.COFFRE.delete(`arena/u/${u.id}.json`)" in lire('workers/algo/comptes.js')
    assert "'arena', 'arena_choix'" in lire('workers/algo/ventes.js')
    v = lire('simulateur/vitrine.py')
    assert "'defi': defi" in v and 'DEFI_N = 5' in v
