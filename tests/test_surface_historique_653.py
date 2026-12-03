# 03/12/2026 (paquet 653, Lucas : « les stats par surface ») — historique par surface dans « avant_match » :
# la surface parmi les conditions, réussite et après le 1er set sur la surface du match, bilan et stats réelles
# moyennes sur la surface (saison, 12 mois). Descriptif : rien n'entre dans le %.
import datetime as dt
import os
import re
import sys
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
import infos_avant_match as I  # noqa: E402

# (svpt, in1, w1, w2, ace, df, bpf, bps, sg)
DW = (60, 40, 30, 12, 8, 2, 4, 3, 10)      # vainqueur : 8 aces, 1 break subi sur 10 jeux de service
DL = (64, 38, 24, 10, 2, 4, 9, 5, 10)      # perdant : 4 breaks subis


def match(d, g, p, sets, surface='Hard', ab=False, detail=True):
    return {'date': d, 'circuit': 'ATP', 'surface': surface, 'nom_g': g, 'nom_p': p, 'sets': sets, 'complet': not ab,
            'abandon': ab, 'tournoi': 'Test', 'niveau': 'A', 'detail': {'w': DW, 'l': DL} if detail else None}


class TestSurface653(unittest.TestCase):
    def setUp(self):
        L = []
        d0 = dt.date(2026, 3, 1)
        for k in range(6):                                   # 6 victoires d'Alpha sur terre en 2026
            L.append(match(d0 + dt.timedelta(days=k), 'Alpha One', 'Beta Two', [(6, 3), (6, 4)], 'Clay'))
        L.append(match(dt.date(2026, 6, 1), 'Beta Two', 'Alpha One', [(6, 3), (3, 6), (6, 2)], 'Clay'))
        L.append(match(dt.date(2025, 12, 20), 'Alpha One', 'Beta Two', [(6, 1), (6, 1)], 'Clay', detail=False))
        for k in range(4):                                   # 4 défaites d'Alpha sur dur
            L.append(match(dt.date(2026, 8, 1) + dt.timedelta(days=k), 'Beta Two', 'Alpha One', [(6, 3), (6, 4)]))
        L.append(match(dt.date(2026, 9, 1), 'Alpha One', 'Beta Two', [(6, 3), (2, 0)], 'Clay', ab=True))
        self.H, self.F, self.k = I.rejouer(L)
        self.auj = dt.date(2026, 12, 3)

    def test_surface_dans_les_conditions(self):
        a = I.fiche_joueur(self.H, self.k('Alpha One'), self.auj, 'Clay')
        c = a['conditions']['surface']
        self.assertEqual(c['Clay'][:2], [8, 7])             # abandon exclu, comme les autres conditions
        self.assertEqual(c['Hard'][:2], [4, 0])

    def test_reperes_sur_la_surface(self):
        a = I.fiche_joueur(self.H, self.k('Alpha One'), self.auj, 'Clay')
        self.assertEqual((a['reussite_surface']['matchs'], a['reussite_surface']['victoires']), (8, 7))
        self.assertEqual(a['apres_set1_surface'], {'gagne': [7, 7], 'perdu': [0, 1]})
        self.assertEqual(a['apres_set1']['perdu'][1], 5)    # toutes surfaces : inchangé
        self.assertIsNone(I.fiche_joueur(self.H, self.k('Alpha One'), self.auj).get('par_surface'))

    def test_bilan_et_stats_par_surface(self):
        p = I.fiche_joueur(self.H, self.k('Alpha One'), self.auj, 'Clay')['par_surface']
        self.assertEqual((p['surface'], p['an']), ('Clay', 2026))
        s, d = p['saison'], p['12m']
        self.assertEqual((s['m'], s['v'], s['n_stats']), (7, 6, 7))          # 2025 hors saison, abandon exclu
        self.assertEqual((d['m'], d['v'], d['n_stats']), (8, 7, 7))          # 20/12/2025 dans les 12 mois, sans feuille
        # 6 matchs côté vainqueur (DW), 1 côté perdant (DL)
        self.assertAlmostEqual(s['ac'], round((6 * 8 + 2) / 7, 1))
        self.assertAlmostEqual(s['br'], round((6 * 4 + 1) / 7, 1))
        self.assertAlmostEqual(s['p1'], round(100 * (6 * 40 + 38) / (6 * 60 + 64), 1))
        self.assertAlmostEqual(s['ps'], round(100 * (6 * 42 + 34) / (6 * 60 + 64), 1))
        self.assertAlmostEqual(s['js'], round(100 * (1 - (6 * 1 + 4) / 70), 1))
        h = I.fiche_joueur(self.H, self.k('Alpha One'), self.auj, 'Grass')['par_surface']
        self.assertEqual(h['saison'], {'m': 0, 'v': 0, 'n_stats': 0})

    def test_construire_passe_la_surface_du_match(self):
        out = I.construire([{'uid': 'u1', 'home': 'Alpha One', 'away': 'Beta Two', 'surface': 'Hard', 'circuit': 'ATP'}],
                           self.H, self.F, self.k, self.auj)
        self.assertEqual(out['u1']['home']['par_surface']['surface'], 'Hard')
        self.assertEqual(out['u1']['away']['par_surface']['saison']['v'], 4)


def corps(nom):
    s = open(os.path.join(ICI, '..', 'algo', 'index.html'), encoding='utf-8').read()
    i = s.index(f'function {nom}(')
    return s[i:s.index('\nfunction ', i + 10)]


class TestPage653(unittest.TestCase):
    def test_bloc_sur_surface_et_peu_de_matchs(self):
        c = corps('rendSurfaceJoueurs')
        self.assertIn('par_surface', c)
        self.assertIn('peu de matchs', c)
        self.assertIn('SJ_MIN', open(os.path.join(ICI, '..', 'algo', 'index.html'), encoding='utf-8').read())
        self.assertNotRegex(c, r'(?i)march[ée]|pinnacle|value')

    def test_choix_toutes_surfaces_dans_les_questions(self):
        s = open(os.path.join(ICI, '..', 'algo', 'index.html'), encoding='utf-8').read()
        self.assertIn('id="qa-s"', s)
        for q in ('forme', 'apres_s1', 'style'):
            self.assertRegex(s, re.escape(f"add('{q}'") + r"[^\n]*")
        self.assertIn('reussite_surface', s)
        self.assertIn('apres_set1_surface', s)

    def test_surface_dans_les_conditions_affichees(self):
        c = corps('conditionsLignes')
        self.assertIn("'surface'", c)


if __name__ == '__main__':
    unittest.main()
