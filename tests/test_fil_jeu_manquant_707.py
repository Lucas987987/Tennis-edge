"""Paquet 707 — un jeu absent du point par point (2e set arrêté à 5-4, gagné 6-4) ne fait plus déclarer le match fini."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_fil_du_match import PREPARER, RACINE

SCENARIO = r"""
const M = await import(process.argv[2]);
M.ETAT.L = 'fr'; M.LIVE.filSt = {};
const m = { uid: 'u', home: 'Clara Burel', away: 'Teodora Kostovic', p_home: 0.55, simulation: { sets_gagnants: 2 } };
const J = []; let g = 0;
const jeu = (st, q) => { g++; J.push([st, g, g % 2 ? 1 : 2, q === 'H' ? 'HHHH' : 'AAAA', q === 'H' ? 1 : 2]); };
'HAHAHAHAHAAA'.split('').forEach(q => jeu(1, q));     // 1er set 5-7
'HAHAHAHAH'.split('').forEach(q => jeu(2, q));        // 2e set : le flux s'arrête à 5-4 (gagné 6-4)
'AAA'.split('').forEach(q => jeu(3, q));              // 3e set 0-3, en cours
const r = { inverse: false, x: { serveur: 'home', score_home: { sets: [5, 6, 0], gagnes: 1, point: '40' },
                                                 score_away: { sets: [7, 4, 3], gagnes: 1, point: '0' } } };
const dr = M.derouleLive(m, r, J);
const fil = M.filDuMatch(m, r, dr, [], false);
console.log(JSON.stringify({ tags: fil.map(x => x.tag), txt: fil.map(x => x.txt), dernier: dr.courbe[dr.courbe.length - 1].p,
  sets3: (dr.parSet[3] || []).map(x => x.sc), moments: dr.moments.filter(x => x.type === 'set').map(x => [x.set, x.qui, x.sc]) }));
"""


@unittest.skipUnless(shutil.which('node'), 'node absent')
class JeuManquant(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            prep, mod, sc = Path(d, 'prep.mjs'), Path(d, 'mod.mjs'), Path(d, 'sc.mjs')
            prep.write_text(PREPARER, encoding='utf-8')
            sc.write_text(SCENARIO, encoding='utf-8')
            subprocess.run(['node', str(prep), str(RACINE / 'algo' / 'index.html'), str(mod)], check=True)
            cls.S = json.loads(subprocess.run(['node', str(sc), mod.as_uri()], capture_output=True, text=True,
                                              check=True).stdout)

    def test_pas_de_fin_de_match(self):
        self.assertNotIn('match', self.S['tags'])
        self.assertTrue(0 < self.S['dernier'] < 1)

    def test_set_clos_au_score_officiel(self):
        self.assertIn([2, 0, '6-4'], self.S['moments'])
        self.assertEqual(self.S['sets3'], ['0-1', '0-2', '0-3'])
        self.assertTrue(any('6-4' in t for t in self.S['txt']), self.S['txt'])


if __name__ == '__main__':
    unittest.main()
