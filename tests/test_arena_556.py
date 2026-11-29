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
    assert "'/arena': 'arena.html'" in w and "if (url.pathname.startsWith('/arena/api/'))" in w and 'return apiArena(req, env, url, async () =>' in w
    assert 'gagnantDuMois(env)' in w
    assert 'cp algo/arena.html _site/algo/' in lire('.github/workflows/pages.yml')
    assert "await env.COFFRE.delete(`arena/u/${u.id}.json`)" in lire('workers/algo/comptes.js')
    assert "'arena', 'arena_choix'" in lire('workers/algo/ventes.js')
    v = lire('simulateur/vitrine.py')
    assert "'defi': defi" in v and 'DEFI_N = 5' in v


def test_557_inscription_direct_flamme():
    a = lire('workers/algo/arena.js')
    assert 'if (nouveau) await inscrit(env, u, j.pseudo);' in a and 'if (nouveau) await inscrit(env, u, ps);' in a
    assert "nouveau joueur dans l'Arena" in a and 'export function mailArena' in a
    assert 'SERIE_MIN = 3' in a and 'CACHE_MIN = 1' in a and 'export function noterEnDirect' in a
    s = lire('algo/arena.html')
    assert 'function flamme(n)' in s and '🔴 En direct' in s and '},60000);' in s
    assert "live(new Request('https://interne/live/termines'), env, 'termines')" in lire('workers/algo/worker.js')
