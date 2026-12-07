"""639 : une page publique par tableau simulé (Grands Chelems et 1000), hors Open d'Australie (page 540/572)."""
import os
import re
import sys
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
import pages_seo as P  # noqa: E402


def _t(cle):
    return next(t for t in P.tableaux_simules() if t['cle'] == cle)


class Pages(unittest.TestCase):
    def test_liste_et_chemins(self):
        cles = [t['cle'] for t in P.tableaux_simules()]
        self.assertNotIn('ao-2027', cles)                      # l'AO garde sa page complète
        self.assertEqual(len(cles), 16)
        self.assertEqual(_t('roland-garros-2027')['chemin'], '/grand-chelem/roland-garros-2027')
        self.assertEqual(_t('indian-wells-2027')['chemin'], '/tableau/indian-wells-2027')
        self.assertEqual(_t('doha-2027')['json'], '/tableau_doha-2027.json')

    def test_ouverture(self):
        self.assertEqual([t['cle'] for t in P.tableaux_ouverts('2026-12-02')], ['doha-2027', 'dubai-2027', 'indian-wells-2027'])
        self.assertIn('paris-2027', [t['cle'] for t in P.tableaux_ouverts('2027-09-01')])

    def test_matchs_du_tournoi(self):
        iw, pa = _t('indian-wells-2027'), _t('paris-2027')
        self.assertTrue(P._du_tableau(iw, {'circuit': 'ATP', 'tournoi': 'ATP Indian Wells', 'debut': '2027-03-05T18:00:00+00:00'}))
        self.assertFalse(P._du_tableau(iw, {'circuit': 'ATP', 'tournoi': 'ATP Indian Wells', 'debut': '2026-03-05T18:00:00+00:00'}))
        self.assertFalse(P._du_tableau(pa, {'circuit': 'CH', 'tournoi': 'ATP Challenger Paris', 'debut': '2027-11-02'}))
        self.assertTrue(P._du_tableau(_t('roland-garros-2027'), {'circuit': 'WTA', 'tournoi': 'WTA French Open', 'debut': '2027-05-30'}))

    def test_page(self):
        S = P.Site([])
        for L, mot in (('fr', 'le tableau simulé'), ('en', 'the full draw simulated')):
            h = P.page_tableau(_t('doha-2027'), S, L, '2026-12-02')
            self.assertIn(mot, h)
            self.assertIn('id="gc-sim" data-src="/tableau_doha-2027.json"', h)
            self.assertIn('WTA 1000', h)
            self.assertIn('56', h)
            self.assertIn("r.headers.get('X-Acces')==='plus'", h)
            texte = re.sub(r'<script.*?</script>', '', h, flags=re.S).lower()
            for interdit in ('marché', 'market', 'pinnacle', 'cote', 'odds', 'value'):
                self.assertNotIn(interdit, texte, (L, interdit))
        self.assertIn('Grand Chelem', P.page_tableau(_t('wimbledon-2027'), S, 'fr', '2027-05-01'))

    def test_colonnes_selon_le_tableau(self):
        js = P.GC_SIM_JS
        self.assertNotIn('X.cols', js)
        self.assertNotIn('k===6', js)
        self.assertIn('var T=b.tours||d.tours||[],K=T.length-1', js)
        self.assertIn("X.tout.replace('{n}'", js)
        self.assertEqual(P.GC_T['fr']['sim_x']['tout'], 'Voir les {n}')
        self.assertEqual(set(P.GC_T['en']['sim_x']['lab']), {'t2', 't3', 'h8', 'qf', 'df', 'f', 'titre'})

    def test_branchements(self):
        w = open(os.path.join(RACINE, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
        self.assertIn(r'tableau\/[a-z0-9-]{3,80}', w)
        v = open(os.path.join(RACINE, 'workers', 'algo', 'ventes.js'), encoding='utf-8').read()
        self.assertIn("'page_tableau'", v)
        y = open(os.path.join(RACINE, '.github', 'workflows', 'pages.yml'), encoding='utf-8').read()
        self.assertIn('simulateur/tableau_tournoi.py', y)
        self.assertIn('|tableau|actu)', P.HUMAIN_JS)   # 742 : + actus
        s = open(os.path.join(RACINE, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
        self.assertIn("for t in tableaux_ouverts(jour):", s)


if __name__ == '__main__':
    unittest.main()
