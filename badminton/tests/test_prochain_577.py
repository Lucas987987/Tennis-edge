"""577 (Lucas : « un lien qui redirige vers le prochain match du joueur ») : la page d'un joueur montre son prochain match
(page sans %) avec un bouton ; elle est refaite quand ce prochain match change ou passe."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
from test_pages_badminton import Coffre, match, T0, NOW  # noqa: E402


class T(unittest.TestCase):
    def test_prochain_match_sur_la_page_joueur(self):
        cf = Coffre()
        L = [match(10 + k, 'Jan Kowalski', f'Adv {k}', 1, 0.6, T0 + 600 * k) for k in range(6)]
        venir = [{'id': 99, 't': int(NOW.timestamp()) + 3600, 'tournoi': L[0]['tournoi'], 'h': 'Adv 9', 'a': 'Jan Kowalski'}]
        P.publier(cf, L, NOW, None, journal=lambda *_: None, a_venir=venir)
        pages = {k: v.decode() for k, v in cf.d.items() if k.endswith('.html') and '/joueur/' in k and 'kowalski' in k}
        self.assertTrue(pages)
        for k, h in pages.items():
            self.assertIn('/match/99"', h, k)
            self.assertTrue('Voir le match →' in h or 'See the match →' in h, k)
            self.assertIn('Adv 9', h)
            for mot in ('cote', 'odds', 'marché', 'value'):
                self.assertNotIn(mot, h.lower().replace('data-value', ''), (k, mot))
        # deux heures plus tard, le match est passé : la page est refaite, sans le lien
        import datetime as dt
        cf2 = cf
        P.publier(cf2, [], NOW + dt.timedelta(hours=2), None, journal=lambda *_: None, a_venir=[])
        h = next(v.decode() for k, v in cf2.d.items() if k.endswith('.html') and '/joueur/' in k and 'kowalski' in k and '/en/' not in k)
        self.assertNotIn('/match/99"', h)


if __name__ == '__main__':
    unittest.main()
