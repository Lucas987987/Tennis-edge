// Paquet 871 — la carte du joueur de l'Arena (niveau, 12 mois, rangs, ses joueurs), calculée sans rien écrire de plus.
import test from 'node:test';
import assert from 'node:assert/strict';
import { carte, NIVEAU_PAS } from './arena.js';

test('871 : niveau sur 12 mois, rang de chaque mois, joueurs choisis le plus', () => {
  const passes = {
    a: { gagnant: 'home', home: 'Jannik Sinner', away: 'X', jour: '2026-12-01' },
    b: { gagnant: 'away', home: 'Y', away: 'Jannik Sinner', jour: '2026-12-02' },
    c: { gagnant: 'home', home: 'Jannik Sinner', away: 'Z', jour: '2026-12-03' },
    d: { gagnant: 'home', home: 'Iga Swiatek', away: 'W', jour: '2026-12-03' },
    e: { annule: true, home: 'Iga Swiatek', away: 'V', jour: '2026-12-04' },
  };
  const j = { choix: { a: { c: 'home' }, b: { c: 'away' }, c: { c: 'away' }, d: { c: 'home' }, e: { c: 'home' } } };
  const hist = [{ mois: '2026-11', moi: { n: 30, bons: 18, algo: 17, rang: 4 } }, { mois: '2026-10' }];
  const C = carte(j, passes, hist, '2026-12', { n: 4, bons: 3, algo: 4 }, 2);
  assert.equal(C.n, 34); assert.equal(C.bons, 21); assert.equal(C.algo, 21);
  assert.equal(C.niveau, 1 + Math.floor(21 / NIVEAU_PAS)); assert.equal(C.vers, 21 % NIVEAU_PAS);
  assert.deepEqual(C.mois, [{ mois: '2026-12', n: 4, bons: 3, rang: 2 }, { mois: '2026-11', n: 30, bons: 18, rang: 4 }]);
  assert.deepEqual(C.joueurs[0], { nom: 'Jannik Sinner', n: 2, bons: 2 });   // a et b gagnés, c perdu (choisi Z)
  assert.deepEqual(C.joueurs.map((x) => x.nom), ['Jannik Sinner', 'Iga Swiatek', 'Z']);
  assert.equal(carte({}, {}, [], '2026-12', { n: 0 }, null).n, 0);
});
