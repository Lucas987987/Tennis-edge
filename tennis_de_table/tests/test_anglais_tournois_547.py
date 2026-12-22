"""547 : pages en anglais (/en/tennis-de-table/…) et une page par compétition (« Liga Pro »)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_tt as P  # noqa: E402
from test_pages_tt import Coffre, match, T0, MAINTENANT, INTERDITS  # noqa: E402

EN_INTERDITS = INTERDITS + ('market', 'odds', 'value', 'tipster', 'bet365')
SM = 'site/algo/tennis-de-table/'
EN = 'site/algo/en/tennis-de-table/'


def lot(n, base=100):
    return [match(base + k, 'Jan Kowalski', f'Adv {k}', 1 if k % 3 else 2, 0.62, T0 + 600 * k) for k in range(n)]


def publier(cf, L, cle=None):
    P.publier(cf, L, MAINTENANT, cle, journal=lambda *_: None)


class T(unittest.TestCase):
    def test_pages_anglaises_et_hreflang(self):
        cf = Coffre()
        publier(cf, lot(6))
        m_fr, m_en = cf.d[SM + 'match/101.html'].decode(), cf.d[EN + 'match/101.html'].decode()
        self.assertIn('<html lang="en">', m_en)
        self.assertIn('Jan Kowalski to win at 62%', m_en)
        self.assertIn("Poland · Liga Pro · men's singles", m_en.replace('&#x27;', "'"))
        self.assertIn('href="/en/tennis-de-table/joueur/jan-kowalski"', m_en)
        self.assertIn('Game Set Algo · table tennis', m_en)
        for h in (m_fr, m_en):
            self.assertIn('hreflang="fr" href="https://gamesetalgo.com/tennis-de-table/match/101"', h)
            self.assertIn('hreflang="en" href="https://gamesetalgo.com/en/tennis-de-table/match/101"', h)
        self.assertIn('Jan Kowalski gagnant à 62 %', m_fr)
        j_en = cf.d[EN + 'joueur/jan-kowalski.html'].decode()
        self.assertIn('data-cle="tt:Jan Kowalski"', j_en)
        self.assertIn('With Plus: a notification', j_en)
        self.assertIn('href="/tennis-de-table?lang=en"', j_en)
        for k in ('matchs', 'joueurs', 'tournois'):
            self.assertIn(EN + k + '.html', cf.d)
        for k, v in cf.d.items():
            if k.endswith('.html'):
                bas = v.decode().lower()
                for w in (EN_INTERDITS if '/en/' in k else INTERDITS):
                    self.assertNotIn(w, bas, (k, w))

    def test_page_competition(self):
        cf = Coffre()
        publier(cf, lot(6))
        t_fr, t_en = cf.d[SM + 'tournoi/liga-pro.html'].decode(), cf.d[EN + 'tournoi/liga-pro.html'].decode()
        self.assertIn('<h1>Liga Pro : pronostics et résultats', t_fr)
        self.assertIn('simple messieurs : vainqueur trouvé 4 fois sur 6', t_fr)
        self.assertIn('Tennis de table · Pologne', t_fr)
        self.assertIn('<h1>Liga Pro: algo predictions and results', t_en)
        self.assertIn('href="/tennis-de-table/tournoi/liga-pro"', cf.d[SM + 'match/100.html'].decode())
        self.assertIn('href="/en/tennis-de-table/tournoi/liga-pro"', cf.d[EN + 'tournois.html'].decode())
        plan = cf.d[P.CLE_SITEMAP].decode()
        for u in ('/tennis-de-table/tournoi/liga-pro', '/en/tennis-de-table/tournoi/liga-pro'):
            self.assertIn(f'<loc>https://gamesetalgo.com{u}</loc>', plan)
        self.assertIn('/en/tennis-de-table/match/105<', plan)             # 1111 : match terminé avec ses faits, dans le plan (R4 réécrite)
        publier(cf, lot(6))                                                     # rien deux fois
        self.assertEqual(json.loads(cf.d[P.CLE_ETAT])['tournois']['liga-pro']['n'], 6)

    def test_rattrapage_d_un_etat_deja_rempli(self):
        cf = Coffre()
        cle = 'prive/tennis_de_table/archive/{mois}.jsonl'
        L = lot(9)
        cf.put(cle.format(mois='2026-11'), b''.join(json.dumps(x).encode() + b'\n' for x in L[:8]))
        publier(cf, L[:8], cle)
        E = json.loads(cf.d[P.CLE_ETAT])
        for k in ('tournois', 'tournois_ok', 'en_joueurs_ok', 'rattrapage_547'):
            E.pop(k, None)
        cf.put(P.CLE_ETAT, json.dumps(E).encode())
        for k in [k for k in cf.d if k.startswith('site/algo/en/')]:
            del cf.d[k]
        cf.put(cle.format(mois='2026-11'), b''.join(json.dumps(x).encode() + b'\n' for x in L))
        anc, anc_j = P.RATTRAPAGE_547, P.LOT_JOUEURS_EN
        P.RATTRAPAGE_547, P.LOT_JOUEURS_EN = 4, 1
        try:
            publier(cf, L[8:], cle)
            self.assertEqual(json.loads(cf.d[P.CLE_ETAT])['tournois']['liga-pro']['n'], 4)
            for _ in range(3):
                publier(cf, [], cle)
            E = json.loads(cf.d[P.CLE_ETAT])
            self.assertTrue(E['tournois_ok'] and E['en_joueurs_ok'])
            self.assertEqual(E['tournois']['liga-pro']['n'], 9)
            self.assertEqual(E['joueurs']['jan-kowalski']['n'], 9)
            self.assertIn(EN + 'joueur/jan-kowalski.html', cf.d)
            publier(cf, [match(300, 'Jan Kowalski', 'Z', 1, 0.6, T0 + 9999)], cle)
            self.assertEqual(json.loads(cf.d[P.CLE_ETAT])['tournois']['liga-pro']['n'], 10)
        finally:
            P.RATTRAPAGE_547, P.LOT_JOUEURS_EN = anc, anc_j


if __name__ == '__main__':
    unittest.main()
