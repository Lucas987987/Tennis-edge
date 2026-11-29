"""566 : la fiche joueur du badminton, nouvelle présentation (bandeau, forme en pastilles, barres, lignes)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
import test_pages_badminton as TPB  # noqa: E402


class TestFicheBad(unittest.TestCase):
    def test_fiche(self):
        cf = TPB.Coffre()
        L = [TPB.match(100 + k, 'Lee Zii Jia', f'Kento Momota{k}', 1 if k != 1 else 2, 0.64, TPB.T0 + 600 * k) for k in range(4)]
        P.publier(cf, L, TPB.NOW, None, journal=lambda *_: None)
        for cle in ('site/algo/badminton/joueur/lee-zii-jia.html', 'site/algo/en/badminton/joueur/lee-zii-jia.html'):
            j = cf.d[cle].decode()
            for m in ('class="fj-id"', '🏸 Badminton', 'data-cle="bad:Lee Zii Jia"', 'class="fj-forme"', 'class="fj-duo fj-a"', '<ul class="fj-l">'):
                self.assertIn(m, j, (cle, m))
            low = j.lower()
            for w in TPB.INTERDITS:
                self.assertNotIn(w, low, w)


if __name__ == '__main__':
    unittest.main()
