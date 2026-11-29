"""552 : chaque SportsEvent des pages badminton (match jugé, match à venir, tournoi) est complet pour la Search Console."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
from test_pages_badminton import Coffre, match, T0, NOW  # noqa: E402

CHAMPS = ('name', 'startDate', 'endDate', 'location', 'description', 'image', 'eventStatus', 'eventAttendanceMode')


class T(unittest.TestCase):
    def test_evenements_complets(self):
        cf = Coffre()
        L = [match(10 + k, 'Lee Zii Jia', f'Adv {k}', 1, 0.6, T0 + 600 * k) for k in range(6)]
        venir = [{'id': 99, 't': int(NOW.timestamp()) + 3600, 'tournoi': L[0]['tournoi'], 'epreuve': 'simple messieurs',
                  'h': 'Lee Zii Jia', 'a': 'Adv 9'}]
        P.publier(cf, L, NOW, None, journal=lambda *_: None, a_venir=venir)
        vus = 0
        for k, v in cf.d.items():
            if not k.endswith('.html'):
                continue
            for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', v.decode(), re.S):
                x = json.loads(b)
                if x.get('@type') != 'SportsEvent':
                    continue
                vus += 1
                for c in CHAMPS:
                    self.assertTrue(x.get(c), (k, c))
                self.assertNotIn('offers', x)
                if '/match/' in x['url']:
                    self.assertTrue(x['performer'])
        self.assertGreaterEqual(vus, 2 * (6 + 1 + 1))          # matchs, à venir, tournoi — en français et en anglais


if __name__ == '__main__':
    unittest.main()
