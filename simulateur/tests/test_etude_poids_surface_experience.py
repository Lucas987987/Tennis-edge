# -*- coding: utf-8 -*-
"""Tests de simulateur/etude_poids_surface_experience.py (paquet 622), sur données factices : aucune archive."""
import datetime as dt
import json
import math
import os
import random
import sys
import tempfile
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
import etude_poids_surface_experience as PS  # noqa: E402


def lignes(vrai_k, n=6000, graine=5, w_vrai=0.6):
    """Lignes factices : la réalité suit la part w_vrai · ns / (ns + vrai_k) (vrai_k = 0 : part fixe)."""
    rnd = random.Random(graine)
    rows = []
    for c in PS.CIRCUITS:
        for d in (dt.date(2019, 5, 1), dt.date(2021, 5, 1), dt.date(2024, 5, 1), dt.date(2025, 4, 1),
                  dt.date(2026, 1, 10)):
            for _ in range(n):
                g1, g2 = rnd.gauss(1500, 150), rnd.gauss(1500, 150)
                n1, n2 = rnd.choice((0, 1, 2, 4, 8, 30, 120)), rnd.choice((0, 1, 3, 6, 15, 60, 200))
                s1 = g1 + rnd.gauss(0, 250 / math.sqrt(n1 + 1))       # note de surface bruitée si peu de matchs
                s2 = g2 + rnd.gauss(0, 250 / math.sqrt(n2 + 1))
                r = (c, d, g1, s1, n1, g2, s2, n2, 1.0, True)
                p1 = PS.p_ligne(r, w_vrai, vrai_k)
                if rnd.random() < p1:
                    rows.append(r)
                else:
                    rows.append((c, d, g2, s2, n2, g1, s1, n1, 1.0, True))
    return rows


class TestPart(unittest.TestCase):
    def test_part_fixe_et_progressive(self):
        self.assertEqual(PS.part(0.4, 0, 0), 0.4)
        self.assertEqual(PS.part(0.6, 10, 0), 0.0)
        self.assertAlmostEqual(PS.part(0.6, 10, 10), 0.3)
        self.assertLess(PS.part(0.6, 10, 200), 0.6)

    def test_surface_inconnue_rien_ne_bouge(self):
        r = ('ATP', dt.date(2024, 1, 1), 1600, 1600, 0, 1500, 1500, 0, 1.0, False)
        self.assertAlmostEqual(PS.p_ligne(r, 0.2, 0), PS.p_ligne(r, 0.8, 30))

    def test_meme_proba_que_elo_de_production(self):
        """Avec k = 0 et la part en place, la ligne redonne exactement elo.Elo.proba."""
        try:
            import elo as E
        except ImportError:
            self.skipTest('elo.py absent')
        el = E.Elo(poids_surface=0.3, welo='norme', incertitude=5.0)
        rnd = random.Random(1)
        joueurs = list('abcdef')
        for _ in range(300):
            a, b = rnd.sample(joueurs, 2)
            el.maj(a, b, rnd.choice(('Hard', 'Clay', 'Grass', None)), False, rnd.uniform(0.5, 0.8))
        for s in ('Hard', 'Clay', 'Grass', None):
            r = PS.ligne_depuis_elo(el, 'ATP', dt.date(2024, 1, 1), 'a', 'b', s)
            self.assertAlmostEqual(PS.p_ligne(r, 0.3, 0), el.proba('a', 'b', s), places=9)


class TestRegle(unittest.TestCase):
    def test_effet_reel_retenu(self):
        j = PS.juger(lignes(15), 0.3)
        for c in PS.CIRCUITS:
            self.assertTrue(j[c]['retenu'], (c, j[c]['archive'].get('raisons')))
            self.assertGreater(j[c]['archive']['candidat']['k'], 0)
            self.assertEqual(j[c]['archive']['sens'], 'moins de surface pour un joueur peu rodé')

    def test_part_fixe_rien_retenu(self):
        j = PS.juger(lignes(0, graine=8), 0.3)
        for c in PS.CIRCUITS:
            self.assertFalse(j[c]['retenu'], c)

    def test_challenger_exige_le_controle_production(self):
        a = [r for r in lignes(15) if not (r[0] == 'CH' and r[1] >= dt.date(2025, 1, 1))]
        b = [r for r in lignes(0, graine=9) if r[0] == 'CH' and r[1] >= dt.date(2025, 1, 1)]
        j = PS.juger(a + b, 0.3)
        self.assertFalse(j['CH']['comme_en_production']['passe'])
        self.assertFalse(j['CH']['retenu'])

    def test_trop_peu_de_matchs(self):
        j = PS.juger(lignes(15, n=60), 0.3)
        self.assertFalse(j['WTA']['retenu'])

    def test_calibration_par_experience(self):
        cal = PS.calibration(lignes(15, n=300), 0.3, 0)
        self.assertEqual(set(cal), {'0_a_4', '5_a_19', '20_et_plus'})
        self.assertGreater(cal['0_a_4']['matchs'], 0)


class TestJournalEtRapport(unittest.TestCase):
    def test_entree_journal_sans_mots_interdits(self):
        with open(PS.GABARIT_JOURNAL, encoding='utf-8') as f:
            g = json.load(f)
        self.assertEqual(g['paquet'], PS.PAQUET)
        e = PS.entree_journal({'jugement': PS.juger(lignes(0, n=300), 0.3)}, g)
        texte = e['quoi'] + e['garde_fou']
        for mot in ('marché', 'Pinnacle', 'cote', 'pari', 'bookmaker'):
            self.assertNotIn(mot, texte)
        self.assertIn('Le % de victoire ne change pas', e['quoi'])

    def test_ajouter_au_journal_remplace(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'j.json')
            with open(p, 'w', encoding='utf-8') as f:
                json.dump({'changements': [{'paquet': 621}]}, f)
            PS.ajouter_au_journal(p, {'paquet': 622, 'quoi': 'a'})
            PS.ajouter_au_journal(p, {'paquet': 622, 'quoi': 'b'})
            with open(p, encoding='utf-8') as f:
                L = json.load(f)['changements']
            self.assertEqual([x['paquet'] for x in L], [621, 622])
            self.assertEqual(L[-1]['quoi'], 'b')

    def test_rien_en_production(self):
        with open(os.path.join(os.path.dirname(ICI), 'etude_poids_surface_experience.py'), encoding='utf-8') as f:
            src = f.read()
        self.assertIn("'en_production': False", src)
        self.assertIn('de_production', src)
        self.assertNotIn('Elo()', src)


if __name__ == '__main__':
    unittest.main()
