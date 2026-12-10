"""Paquet 839 : la remontée (838) rejugée contre le vrai % en direct du site, au début du 2e set. Étude privée."""
import datetime as dt
import json
import os
import sys
import unicodedata
import unittest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_remontee_live_839 as RL  # noqa: E402


class Remontee(unittest.TestCase):
    def test_regle_avant_verdict(self):
        doc = RL.__doc__
        self.assertLess(doc.index('RÈGLE'), doc.index('VERDICT'))
        for mot in ('juin → août 2026', '1 000', '3 erreurs types', 'même signe', 'début du 2e set', 'σ EN PLACE'):
            self.assertIn(mot, doc)

    def test_debut_du_2e_set(self):
        mom = [(0, 0, 2, 0, 1, 5, 8, 3, 6), (1, 0, 0, 0, 0, 20, 30, 15, 28), (1, 0, 2, 2, 0, 25, 38, 20, 36)]
        self.assertEqual(RL.debut_set2(mom), mom[1])
        self.assertIsNone(RL.debut_set2(mom[:1]))

    def test_mesures_jour_meme_exclu_et_fenetre(self):
        d = dt.date(2026, 10, 5)
        h = {'a': [(dt.date(2022, 1, 1), 's1p', 1, 0.2), (dt.date(2026, 3, 1), 's1p', 1, 0.3),
                   (dt.date(2026, 3, 2), 's1g', 0, 0.8), (d, 's1p', 1, 0.3)]}
        m = RL.mesures(h, 'a', d)
        self.assertAlmostEqual(m['s1p'], 0.7 / 11)
        self.assertAlmostEqual(m['s1g'], -0.8 / 11)

    def test_elo_de_production(self):
        src = open(os.path.join(R, 'simulateur/etude_remontee_live_839.py'), encoding='utf-8').read()
        self.assertIn('E.de_production(racine)', src)

    def test_rapport(self):
        d = json.load(open(os.path.join(R, 'simulateur/rapport_remontee_live_839.json'), encoding='utf-8'))
        for c in RL.CIRCUITS:
            b = d['circuits'][c]
            if b['verdict'] == 'RETENUE':
                self.assertGreaterEqual(b['matchs']['septembre →'], 1000)
                self.assertGreaterEqual(b['gain_log_loss_juge'], 0.001 - 1e-5)
                self.assertGreater(b['beta_juin_aout'] * b['beta_septembre'], 0)
            if b['matchs']['septembre →'] < 1000:
                self.assertTrue(b['verdict'].startswith('en attente'))
        self.assertFalse(any(d['circuits'][c]['verdict'] == 'RETENUE' for c in RL.CIRCUITS))

    def test_journal(self):
        J = json.load(open(os.path.join(R, 'simulateur/journal_changements.json'), encoding='utf-8'))['changements']
        e = [x for x in J if x.get('paquet') == 839]
        self.assertEqual(len(e), 1)
        t = ''.join(c for c in unicodedata.normalize('NFD', e[0]['quoi']) if unicodedata.category(c) != 'Mn').lower()
        for mot in ('marche', 'pinnacle', 'cote', 'value'):
            self.assertNotIn(mot, t)


if __name__ == '__main__':
    unittest.main()
