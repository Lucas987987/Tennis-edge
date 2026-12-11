"""549 : recherche de joueur (tennis, tennis de table, badminton) — une case sur les pages, une page /recherche qui
ouvre directement la fiche si un seul joueur correspond ; elle ne lit que les listes publiques des fiches."""
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_page_recherche():
    s = lire('algo/recherche.html')
    for u in ("'/joueurs_pages.json'", "'/tt_joueurs.json'", "'/bad_joueurs.json'"):
        assert u in s
    assert set(re.findall(r"(?:fetch|lire)\('(/[^']+)'", s)) <= {'/joueurs_pages.json', '/tt_joueurs.json', '/bad_joueurs.json', '/joueurs_tous.json'}   # 866 : + joueurs « résultats seulement »
    assert 'if(auto&&R.length===1){compter();location.replace(' in s      # un seul joueur : sa fiche, tout de suite
    assert '<meta name="robots" content="noindex, follow">' in s
    for w in ('marché', 'pinnacle', 'cote', 'odds', 'workers.dev', 'github', 'leovegas', '4casters'):
        assert w not in s.lower(), w
    assert 'cp algo/recherche.html _site/algo/' in lire('.github/workflows/pages.yml')


def test_case_sur_les_pages():
    assert 'action="/recherche"' in PS.bloc_cherche('fr') and 'action="/en/recherche"' in PS.bloc_cherche('en')
    assert '{bloc_cherche(L)}</header>' in lire('scripts/pages_seo.py')
    for p in ('tennis_de_table/pages_tt.py', 'badminton/pages_badminton.py'):
        s = lire(p)
        assert '{cherche}</header>' in s and "CLE_RECHERCHE = 'site/algo/" in s
    for p in ('algo/index.html', 'algo/badminton.html', 'algo/tennis-de-table.html'):
        assert 'href="/recherche"' in lire(p), p
