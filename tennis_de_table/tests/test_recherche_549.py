"""549 : la liste des fiches du tennis de table (nom → adresse), pour la recherche de joueur ; et la case de recherche."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_tt as P  # noqa: E402
from test_pages_tt import Coffre, match, T0, MAINTENANT as NOW, INTERDITS  # noqa: E402


class T(unittest.TestCase):
    def test_liste_des_fiches(self):
        cf = Coffre()
        L = [match(10 + k, 'Łukasz Kowalski', f'Adv {k}', 1, 0.6, T0 + 600 * k) for k in range(3)]
        P.publier(cf, L, NOW, None, journal=lambda *_: None)
        self.assertEqual(json.loads(cf.d[P.CLE_RECHERCHE]), {'Łukasz Kowalski': 'lukasz-kowalski'})
        h = cf.d['site/algo/tennis-de-table/match/10.html'].decode()
        self.assertIn('<form class="ch" action="/recherche" role="search">', h)
        self.assertIn('<form class="ch" action="/en/recherche" role="search">', cf.d['site/algo/en/tennis-de-table/match/10.html'].decode())
        for w in INTERDITS:
            self.assertNotIn(w, h.lower())


if __name__ == '__main__':
    unittest.main()
