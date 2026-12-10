"""Paquet 838 : les bilans affichés (835-837) améliorent-ils l'algo, avant le match et en direct ? Études privées."""
import datetime as dt
import json
import os
import sys
import unicodedata
import unittest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))
sys.path.insert(0, os.path.join(R, 'basket'))
import etude_moments_838 as MO  # noqa: E402
import etude_clubs_838 as CL    # noqa: E402


def sans_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn').lower()


class Tennis(unittest.TestCase):
    def test_apres_premier_set(self):
        for bo in (3, 5):
            q = MO.q_set(0.65, bo)
            # P(match) = q·P(| set 1 gagné) + (1 − q)·P(| set 1 perdu)
            self.assertAlmostEqual(q * MO.apres_s1(q, bo, True) + (1 - q) * MO.apres_s1(q, bo, False), 0.65, places=5)
        self.assertAlmostEqual(MO.apres_s1(0.6, 3, False), 0.36)
        self.assertAlmostEqual(MO.apres_s1(0.6, 3, True), 0.84)

    def test_mesures_hors_fenetre(self):
        B, d = MO.Bilans(), dt.date(2024, 1, 10)
        B.ajouter('a', dt.date(2020, 1, 1), 's1p', 1, 0.2)          # plus de 3 ans avant : ignoré
        for _ in range(5):
            B.ajouter('a', dt.date(2023, 6, 1), 's1p', 1, 0.3)
        m = MO.Bilans.mesures(B, 'a', d)
        self.assertAlmostEqual(m['s1p'], 5 * 0.7 / 15)
        self.assertEqual(m['s1g'], 0.0)

    def test_elo_de_production_et_bilans_apres_chaque_match(self):
        src = open(os.path.join(R, 'simulateur/etude_moments_838.py'), encoding='utf-8').read()
        self.assertIn('E.de_production(racine)', src)
        corps = src[src.index('def lignes'):src.index('def _ll1')]
        # la mesure est lue AVANT d'ajouter le match, l'Elo mis à jour APRÈS : aucune fuite
        self.assertLess(corps.index('B.mesures(a, d)'), corps.index("B.ajouter(g, d"))
        self.assertLess(corps.index("B.ajouter(g, d"), corps.index('el.maj('))

    def test_regle_avant_calcul(self):
        doc = MO.__doc__
        self.assertLess(doc.index('RÈGLE'), doc.index('CONTRÔLE AJOUTÉ APRÈS'))
        for mot in ('2018–2022', '1 000', '3 erreurs types', 'même signe', 'ATP, WTA, Challenger séparés'):
            self.assertIn(mot, doc)

    def test_rapport(self):
        d = json.load(open(os.path.join(R, 'simulateur/rapport_moments_838.json'), encoding='utf-8'))
        C = d['circuits']
        self.assertEqual(set(C), {'ATP', 'WTA', 'CH'})
        for c in C.values():
            self.assertGreaterEqual(c['matchs']['2023 → juin 2026'], 1000)
            for moment, X in (('avant_match', MO.AVANT), ('direct_apres_1er_set', MO.DIRECT)):
                for x in X:
                    v = c[moment][x]
                    if v['retenue']:                     # chiffres arrondis à 5 décimales dans le rapport
                        self.assertGreaterEqual(v['gain_log_loss_juge'], 0.001 - 1e-5)
                        self.assertGreaterEqual(v['gain_log_loss_juge'], 3 * v['erreur_type'] - 3e-5)
                        self.assertGreater(v['beta_2018_2022'] * v['beta_2023_2026'], 0)
                    elif v['beta_2018_2022'] * v['beta_2023_2026'] > 0 and v['gain_log_loss_juge'] > 0.0011:
                        self.assertLess(v['gain_log_loss_juge'], 3 * v['erreur_type'] + 3e-5)


class Basket(unittest.TestCase):
    def test_quarts(self):
        fe = {'EndOfQuarter': [{'Quarter1': 20, 'Quarter2': 40, 'Quarter3': 60, 'Quarter4': 80},
                               {'Quarter1': 22, 'Quarter2': 41, 'Quarter3': 55, 'Quarter4': 70}]}
        self.assertEqual(CL.quarts(fe, 80, 70), ([20, 40, 60, 80], [22, 41, 55, 70]))
        self.assertEqual(CL.quarts(fe, 70, 80), ([22, 41, 55, 70], [20, 40, 60, 80]))
        self.assertIsNone(CL.quarts(fe, 81, 70))

    def test_fenetre_trois_saisons(self):
        c = CL.Club()
        c.ev += [(2015, 'serres', 1.0), (2017, 'serres', 0.5), (2019, 'serres', 0.5), (2019, 'q1', 3.0)]
        m = c.mesures(2019)
        self.assertAlmostEqual(m['serres'], 1.0 / 12)
        self.assertAlmostEqual(m['q1'], 3.0 / 11)

    def test_regle_et_rapport(self):
        for mot in ('2008-09', '2019-20', '1 000', '3 erreurs types', 'même signe', 'TOUJOURS séparées'):
            self.assertIn(mot, CL.__doc__)
        d = json.load(open(os.path.join(R, 'basket/etude_clubs_838.json'), encoding='utf-8'))
        for c in d['competitions'].values():
            for moment, X in (('avant_match', CL.AVANT), ('direct', CL.DIRECT)):
                for x in X:
                    v = c[moment][x]
                    if v['retenu']:
                        self.assertGreaterEqual(v['matchs'], 1000)
                        self.assertGreaterEqual(v['gain_log_loss_juge'], 0.001 - 1e-5)
                        self.assertGreater(v['b_appris'] * v['b_juge'], 0)
        self.assertFalse(any(c[m][x]['retenu'] for c in d['competitions'].values()
                             for m, X in (('avant_match', CL.AVANT), ('direct', CL.DIRECT)) for x in X))


class Journal(unittest.TestCase):
    def test_entree(self):
        J = json.load(open(os.path.join(R, 'simulateur/journal_changements.json'), encoding='utf-8'))['changements']
        e = [x for x in J if x.get('paquet') == 838]
        self.assertEqual(len(e), 1)
        t = sans_accents(e[0]['quoi'])
        for mot in ('marche', 'pinnacle', 'cote', 'value'):
            self.assertNotIn(mot, t)


if __name__ == '__main__':
    unittest.main()
