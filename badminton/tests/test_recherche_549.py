"""549 : la liste des fiches du badminton (nom → adresse), pour la recherche de joueur ; et la case de recherche."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
from test_pages_badminton import Coffre, match, T0, NOW, INTERDITS  # noqa: E402


class T(unittest.TestCase):
    def test_liste_des_fiches(self):
        cf = Coffre()
        L = [match(10 + k, 'Lee Zii Jia', f'Adv {k}', 1, 0.6, T0 + 600 * k) for k in range(3)]
        L += [match(20 + k, 'Chen Q / Jia Y F', f'X{k} / Y{k}', 1, 0.7, T0 + 900 * k, 'double dames') for k in range(3)]
        P.publier(cf, L, NOW, None, journal=lambda *_: None)
        self.assertEqual(json.loads(cf.d[P.CLE_RECHERCHE]), {'Lee Zii Jia': 'lee-zii-jia', 'Chen Q': 'chen-q', 'Jia Y F': 'jia-y-f'})
        h = cf.d['site/algo/badminton/match/10.html'].decode()
        self.assertIn('<form class="ch" action="/recherche" role="search">', h)
        self.assertIn('<form class="ch" action="/en/recherche" role="search">', cf.d['site/algo/en/badminton/match/10.html'].decode())
        for w in INTERDITS:
            self.assertNotIn(w, h.lower())


if __name__ == '__main__':
    unittest.main()
