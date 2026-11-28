"""548 : la page d'un match de tennis de table À VENIR — jamais de %, puis la même adresse reçoit le résultat."""
import datetime as dt
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import pages_tt as P  # noqa: E402
from test_pages_tt import Coffre, match, T0, MAINTENANT as NOW, INTERDITS  # noqa: E402

SM, EN = 'site/algo/tennis-de-table/', 'site/algo/en/tennis-de-table/'
TS = int(NOW.timestamp())


def venir(i, h='Jan Kowalski', a='Piotr Nowak', dt_=3600):
    # des champs en trop (le %, le score) : la page ne doit JAMAIS les lire
    return {'id': i, 'ligue': 'Poland', 't': TS + dt_, 'tournoi': 'Liga Pro, MS', 'tour': 'Groupe', 'h': h, 'a': a,
            'statut': 'a_venir', 'p_h': 0.83, 'scores': [[3, 0, 0.47]], 'decisive': 0.2, 'offert': True}


def corps(cf, k):
    return cf.d[k].decode().split('<body')[1].split('<script')[0]


class T(unittest.TestCase):
    def test_page_sans_pourcentage(self):
        cf, U = Coffre(), []
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(700)], signaler=U.extend)
        for k in (SM + 'match/700.html', EN + 'match/700.html'):
            b = corps(cf, k)
            self.assertIsNone(re.search(r'\d+ ?%', b), k)
            self.assertNotIn('83', b)
            for w in ('gagnant à', 'to win at', 'favori', 'favourite', 'score le plus probable') + INTERDITS:
                self.assertNotIn(w, b.lower())
        fr = cf.d[SM + 'match/700.html'].decode()
        self.assertIn('Jan Kowalski – Piotr Nowak : pronostic', fr)
        self.assertIn('Qui va gagner ?', fr)
        self.assertIn('href="/tennis-de-table#match=700"', fr)
        self.assertIn('EventScheduled', fr)
        self.assertNotIn('noindex', fr)
        self.assertIn('Who will win?', cf.d[EN + 'match/700.html'].decode())
        self.assertIn('href="/tennis-de-table/match/700"', cf.d[SM + 'matchs.html'].decode())   # l'index : « Matchs à venir »
        self.assertIn('<loc>https://gamesetalgo.com/en/tennis-de-table/match/700</loc>', cf.d[P.CLE_SITEMAP].decode())
        self.assertIn('https://gamesetalgo.com/tennis-de-table/match/700', U)

    def test_refaite_seulement_si_elle_change(self):
        cf = Coffre()
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(701)])
        cf.d[SM + 'match/701.html'] = b'X'
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(701)])
        self.assertEqual(cf.d[SM + 'match/701.html'], b'X')
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(701, dt_=7200)])   # l'heure change
        self.assertNotEqual(cf.d[SM + 'match/701.html'], b'X')

    def test_deja_commence_ignore_puis_resultat(self):
        cf = Coffre()
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(702, dt_=-60)])
        self.assertNotIn(SM + 'match/702.html', cf.d)
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(703)])
        x = match(703, 'Jan Kowalski', 'Piotr Nowak', 1, 0.6, TS + 3600)
        P.publier(cf, [x], NOW, None, journal=lambda *_: None, a_venir=[venir(703)])
        h = cf.d[SM + 'match/703.html'].decode()
        self.assertIn('pronostic et résultat', h)                    # même adresse : le résultat a remplacé la page
        self.assertNotIn('703', json.loads(cf.d[P.CLE_ETAT])['a_venir'])

    def test_jamais_joue_page_non_indexee(self):
        cf = Coffre()
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(704)])
        plus_tard = NOW + dt.timedelta(days=P.A_VENIR_JOURS + 1)
        P.publier(cf, [], plus_tard, None, journal=lambda *_: None, a_venir=[])
        h = cf.d[SM + 'match/704.html'].decode()
        self.assertIn('noindex', h)
        self.assertIn('pas de résultat jugé', h)
        self.assertNotIn('704', json.loads(cf.d[P.CLE_ETAT])['a_venir'])

    def test_image_sans_chiffre(self):
        cf, vus = Coffre(), []

        def carte(h, a, sous, p_h, g, et):
            vus.append((p_h, g))
            return b'PNG'
        P.publier(cf, [], NOW, None, journal=lambda *_: None, a_venir=[venir(705)], carte=carte)
        self.assertEqual(vus, [(None, None)])
        self.assertEqual(cf.d['site/algo/partage/tt/705.png'], b'PNG')
        self.assertIn('content="https://gamesetalgo.com/partage/tt/705.png"', cf.d[SM + 'match/705.html'].decode())

    def test_pronostics_ne_passe_que_les_champs_permis(self):
        import pronostics_tt as PB
        L = PB.matchs_a_venir({'matchs': [venir(706), dict(venir(707), statut='termine')]}, NOW, P.CHAMPS_VENIR)
        self.assertEqual([m['id'] for m in L], [706])
        self.assertEqual(set(L[0]), set(P.CHAMPS_VENIR))


if __name__ == '__main__':
    unittest.main()
