"""566 : la fiche joueur du tennis de table, nouvelle présentation (bandeau, forme en pastilles, barres, lignes)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_tt as P  # noqa: E402
import test_pages_tt as TPT  # noqa: E402


class TestFicheTT(unittest.TestCase):
    def test_fiche(self):
        cf = TPT.Coffre()
        L = [TPT.match(100 + k, 'Jan Kowalski', f'Adam Nowak{k}', 1 if k != 1 else 2, 0.62, TPT.T0 + 600 * k) for k in range(4)]
        P.publier(cf, L, TPT.MAINTENANT, None, journal=lambda *_: None)
        for cle, mots in (('site/algo/tennis-de-table/joueur/jan-kowalski.html', ('Forme récente', "Ce que l'algo annonçait", 'matchs suivis')),
                          ('site/algo/en/tennis-de-table/joueur/jan-kowalski.html', ('Recent form', 'What the algo announced', 'matches followed'))):
            j = cf.d[cle].decode()
            for m in ('class="fj-id"', 'class="fj-kpi"', 'class="fj-suivre"', 'data-cle="tt:Jan Kowalski"', 'class="fj-forme"',
                      'class="fj-duo fj-a"', 'class="fj-duo fj-r"', 'class="fj-verdict', '<ul class="fj-l">', '.fj-id{') + mots:
                self.assertIn(m, j, (cle, m))
            self.assertEqual(j.count('<i class="fj-p d">'), 2)          # la défaite : une pastille dans la forme, une dans la liste
            low = j.lower()
            for w in TPT.INTERDITS:
                self.assertNotIn(w, low, w)


if __name__ == '__main__':
    unittest.main()
