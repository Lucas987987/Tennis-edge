"""551 : la page « Comment l'algo calcule » du badminton, en français et en anglais, en mots simples."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
from test_pages_badminton import Coffre, match, T0, NOW, INTERDITS  # noqa: E402


class T(unittest.TestCase):
    def test_page_methode(self):
        cf = Coffre()
        P.publier(cf, [match(10, 'A B', 'C D', 1, 0.6, T0)], NOW, None, journal=lambda *_: None)
        fr = cf.d[P.PREFIXE + 'methode.html'].decode()
        en = cf.d[P.prefixe('en') + 'methode.html'].decode()
        self.assertIn("<h1>Comment l'algo calcule</h1>", fr.replace('&#x27;', "'"))
        self.assertIn('65 000 matchs', fr)
        self.assertIn('<h1>How the algo computes</h1>', en)
        self.assertIn('hreflang="en" href="https://gamesetalgo.com/en/badminton/methode"', fr)
        self.assertIn('href="/badminton/methode"', cf.d[P.PREFIXE + 'match/10.html'].decode())
        self.assertIn('<loc>https://gamesetalgo.com/en/badminton/methode</loc>', cf.d[P.CLE_SITEMAP].decode())
        for h in (fr, en):
            for w in INTERDITS + ('market', 'odds'):
                self.assertNotIn(w, h.lower(), w)


if __name__ == '__main__':
    unittest.main()
