// Paquet 941 — alerte « seuil atteint » sur un joueur suivi (favori bk:s:<id>:<stat>:<N>), accès Plus seulement.
import test from 'node:test';
import assert from 'node:assert/strict';
import { lignesBasket, seuilsDe } from './notifs.js';

const T0 = Date.UTC(2026, 11, 14, 10);
const M = [{ comp: 'N', statut: 'a_venir', debut: '2026-12-15T00:30Z', dom: { code: 'BOS', nom: 'Boston Celtics' }, ext: { code: 'MIA', nom: 'Miami Heat' },
  joueurs: { dom: [{ id: 'N:1', nom: 'Jayson Tatum', s: { points: [27.5, 18, 37], rebonds: [7.9, 4, 12] }, c: { pts_reb_pas: [40.2, 30, 51] } }], ext: [] } }];

test('941 : lecture des favoris seuil', () => {
  assert.deepEqual(seuilsDe(['bk:s:N:1:points:25', 'bk:s:N:1:rebonds:9', 'bk:j:N:1', 'bk:s:E:P007:evaluation:-3']),
    { 'N:1': [['points', 25], ['rebonds', 9]], 'E:P007': [['evaluation', -3]] });
});

test('941 : une ligne quand la valeur de l\'algo atteint le seuil, Plus seulement', () => {
  const favs = new Set(['bk:s:N:1:points:25', 'bk:s:N:1:rebonds:9']);
  const L = lignesBasket(M, favs, true, 'fr', T0);
  assert.deepEqual(L, ["🎯 Jayson Tatum : l'algo attend 27,5 points (ton seuil : 25)"]);
  assert.deepEqual(lignesBasket(M, favs, false, 'fr', T0), []);
  assert.equal(lignesBasket(M, new Set(['bk:s:N:1:points:28']), true, 'fr', T0).length, 0);
  assert.deepEqual(lignesBasket(M, new Set(['bk:s:N:1:points:25']), true, 'en', T0), ['🎯 Jayson Tatum: the algo expects 27.5 points (your threshold: 25)']);
  for (const l of L) assert.ok(!/co[t]e|pa[r]i\b|odds/i.test(l));
});
