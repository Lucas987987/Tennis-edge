"""741 : un « humain » = un vrai geste (toucher, clic, touche, molette) ; plus le défilement ni les 20 s visibles."""
import os
R = os.path.join(os.path.dirname(__file__), '..')


def test_signe_humain_partout():
    for f in ('algo/index.html', 'algo/badminton.html', 'algo/tennis-de-table.html', 'scripts/pages_seo.py'):
        s = open(os.path.join(R, f), encoding='utf-8').read()
        assert "'scroll'" not in s.split('isTrusted')[0][-400:] and "'wheel', 'scroll'" not in s and "'wheel','scroll'" not in s, f
        assert "++v>=4)go()" not in s and "++vis >= 4" not in s, f
        assert 'isTrusted' in s and 'webdriver' in s, f
