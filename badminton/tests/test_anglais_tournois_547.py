"""547 : pages en anglais (/en/badminton/…) et une page par tournoi (« Syed Modi International 2026 »)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_badminton as P  # noqa: E402
from test_pages_badminton import Coffre, match, T0, NOW, INTERDITS  # noqa: E402

EN_INTERDITS = INTERDITS + ('market', 'odds', 'value', 'tipster', 'bet365')
SM = 'site/algo/badminton/'
EN = 'site/algo/en/badminton/'


def lot(n, base=100, tournoi='Syed Modi International, MS'):
    L = [match(base + k, 'Lee Zii Jia', f'Adv {k}', 1 if k % 3 else 2, 0.64, T0 + 600 * k) for k in range(n)]
    for x in L:
        x['tournoi'] = tournoi
    return L


class T(unittest.TestCase):
    def test_pages_anglaises_et_hreflang(self):
        cf = Coffre()
        P.publier(cf, lot(6), NOW, None, journal=lambda *_: None)
        m_fr, m_en = cf.d[SM + 'match/101.html'].decode(), cf.d[EN + 'match/101.html'].decode()
        self.assertIn('<html lang="en">', m_en)
        self.assertIn('Lee Zii Jia to win at 64%', m_en)
        self.assertIn("Syed Modi International · men's singles", m_en.replace('&#x27;', "'"))
        self.assertIn('href="/en/badminton/joueur/lee-zii-jia"', m_en)
        for h in (m_fr, m_en):
            self.assertIn('hreflang="fr" href="https://gamesetalgo.com/badminton/match/101"', h)
            self.assertIn('hreflang="en" href="https://gamesetalgo.com/en/badminton/match/101"', h)
        self.assertIn('<link rel="canonical" href="https://gamesetalgo.com/en/badminton/match/101">', m_en)
        self.assertIn('Lee Zii Jia gagnant à 64 %', m_fr)                       # le français ne bouge pas
        j_en = cf.d[EN + 'joueur/lee-zii-jia.html'].decode()
        self.assertIn('data-cle="bad:Lee Zii Jia"', j_en)
        self.assertIn('With Plus: a notification', j_en)
        self.assertIn('href="/badminton?lang=en"', j_en)
        for k in ('matchs', 'joueurs', 'tournois'):
            self.assertIn(EN + k + '.html', cf.d)
        for k, v in cf.d.items():
            if k.endswith('.html'):
                bas = v.decode().lower()
                for w in (EN_INTERDITS if '/en/' in k else INTERDITS):
                    self.assertNotIn(w, bas, (k, w))

    def test_page_tournoi_avec_l_annee(self):
        cf = Coffre()
        P.publier(cf, lot(6), NOW, None, journal=lambda *_: None)
        k = 'syed-modi-international-2026'
        t_fr, t_en = cf.d[SM + f'tournoi/{k}.html'].decode(), cf.d[EN + f'tournoi/{k}.html'].decode()
        self.assertIn('<h1>Syed Modi International 2026 : pronostics et résultats', t_fr)
        self.assertIn('vainqueur trouvé 4 fois sur 6', t_fr)
        self.assertIn('ne suffit pas à juger', t_fr)
        self.assertIn('<h1>Syed Modi International 2026: algo predictions and results', t_en)
        self.assertIn(f'href="/badminton/tournoi/{k}"', cf.d[SM + 'match/100.html'].decode())
        self.assertIn(f'href="/badminton/tournoi/{k}"', cf.d[SM + 'tournois.html'].decode())
        plan = cf.d[P.CLE_SITEMAP].decode()
        for u in (f'/badminton/tournoi/{k}', f'/en/badminton/tournoi/{k}', '/en/badminton/joueur/lee-zii-jia'):
            self.assertIn(f'<loc>https://gamesetalgo.com{u}</loc>', plan)
        self.assertIn('/en/badminton/match/105<', plan)                   # 1111 : match terminé avec ses faits, dans le plan (R4 réécrite)
        self.assertNotIn('<loc>https://gamesetalgo.com/en/badminton</loc>', plan)   # la page du jour : ?lang=en
        P.publier(cf, lot(6), NOW, None, journal=lambda *_: None)                   # rien deux fois
        self.assertEqual(json.loads(cf.d[P.CLE_ETAT])['tournois'][k]['n'], 6)
        self.assertEqual(P.nom_tournoi({'tournoi': 'India Open 2027, WS', 't': T0}), 'India Open 2027')

    def test_petit_tournoi_sans_page(self):
        cf = Coffre()
        P.publier(cf, lot(P.MIN_TOURNOI - 1), NOW, None, journal=lambda *_: None)
        self.assertFalse(any('/tournoi/' in k for k in cf.d))
        self.assertNotIn('/tournoi/', cf.d[SM + 'match/100.html'].decode())

    def test_rattrapage_d_un_etat_deja_rempli(self):
        """Un état d'avant 547 : les tournois relisent l'archive par lots, sans compter deux fois les matchs du passage ;
        les pages joueur déjà là reçoivent leur version anglaise par lots."""
        cf = Coffre()
        cle = 'prive/badminton/archive/{mois}.jsonl'
        L = lot(9)
        cf.put(cle.format(mois='2026-11'), b''.join(json.dumps(x).encode() + b'\n' for x in L[:8]))
        P.publier(cf, L[:8], NOW, cle, journal=lambda *_: None)
        E = json.loads(cf.d[P.CLE_ETAT])
        for k in ('tournois', 'tournois_ok', 'en_joueurs_ok', 'rattrapage_547'):    # comme avant 547
            E.pop(k, None)
        cf.put(P.CLE_ETAT, json.dumps(E).encode())
        for k in [k for k in cf.d if k.startswith('site/algo/en/')]:
            del cf.d[k]
        cf.put(cle.format(mois='2026-11'), b''.join(json.dumps(x).encode() + b'\n' for x in L))   # + le match du passage
        anc, anc_j = P.RATTRAPAGE_547, P.LOT_JOUEURS_EN
        P.RATTRAPAGE_547, P.LOT_JOUEURS_EN = 4, 2
        try:
            P.publier(cf, L[8:], NOW, cle, journal=lambda *_: None)
            E = json.loads(cf.d[P.CLE_ETAT])
            self.assertFalse(E.get('tournois_ok'))
            self.assertEqual(E['tournois']['syed-modi-international-2026']['n'], 4)
            for _ in range(3):
                P.publier(cf, [], NOW, cle, journal=lambda *_: None)
            E = json.loads(cf.d[P.CLE_ETAT])
            self.assertTrue(E['tournois_ok'] and E['en_joueurs_ok'])
            self.assertEqual(E['tournois']['syed-modi-international-2026']['n'], 9)
            self.assertEqual(E['joueurs']['lee-zii-jia']['n'], 9)
            self.assertIn(EN + 'match/100.html', cf.d)
            self.assertIn(EN + 'joueur/lee-zii-jia.html', cf.d)
            P.publier(cf, [match(300, 'Lee Zii Jia', 'Z', 1, 0.6, T0 + 9999) | {'tournoi': 'Syed Modi International, MS'}],
                      NOW, cle, journal=lambda *_: None)                            # ensuite : les matchs du passage
            self.assertEqual(json.loads(cf.d[P.CLE_ETAT])['tournois']['syed-modi-international-2026']['n'], 10)
        finally:
            P.RATTRAPAGE_547, P.LOT_JOUEURS_EN = anc, anc_j


if __name__ == '__main__':
    unittest.main()
