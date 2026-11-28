"""539 : image de partage et bouton « Partager » des pages match du badminton."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
from test_pages_badminton import Coffre, match, T0, NOW as MAINTENANT, INTERDITS  # noqa: E402


class TestPartage(unittest.TestCase):
    def test_image_envoyee_et_annoncee(self):
        cf, vus = Coffre(), []

        def carte(h, a, sous, p_h, g, et):
            vus.append((h, a, sous, p_h, g, et))
            return b'PNG'
        L = [match(500, 'Lee Zii Jia', 'Adv A', 1, 0.62, T0), match(501, 'Lee Zii Jia', 'Adv B', 2, 0.7, T0 - 5 * 86400)]
        P.publier(cf, L, MAINTENANT, None, journal=lambda *_: None, carte=carte)
        self.assertEqual(cf.d.get('site/algo/partage/bad/500.png'), b'PNG')
        self.assertNotIn('site/algo/partage/bad/501.png', cf.d)               # plus de 3 jours : image générique
        h = cf.d['site/algo/badminton/match/500.html'].decode()
        self.assertIn('content="https://gamesetalgo.com/partage/bad/500.png"', h)
        self.assertIn('summary_large_image', h)
        self.assertIn('data-partage', h)
        self.assertIn('content="https://gamesetalgo.com/partage.png"', cf.d['site/algo/badminton/match/501.html'].decode())
        self.assertEqual(vus[0][3:], (0.62, 1, 'BADMINTON · simple messieurs'))
        bas = h.lower()
        for mot in INTERDITS:
            self.assertNotIn(mot, bas, mot)

    def test_carte_en_panne_jamais_bloquante(self):
        cf = Coffre()
        P.publier(cf, [match(600, 'A B', 'C D', 1, 0.6, T0)], MAINTENANT, None, journal=lambda *_: None,
                  carte=lambda *a: 1 / 0)
        self.assertIn('site/algo/badminton/match/600.html', cf.d)
        self.assertNotIn('site/algo/partage/bad/600.png', cf.d)


if __name__ == '__main__':
    unittest.main()
