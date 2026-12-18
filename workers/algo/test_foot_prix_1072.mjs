// 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») — le worker lance le relevé d'avant-match du foot
// (foot_prix.yml, mode avant) chaque heure à la minute 50 quand un coup d'envoi tombe dans 40 à 100 min, dès le 26/12/2026
import test from 'node:test';
import assert from 'node:assert/strict';
import { footPrixAvant, FOOT_PRIX_DEBUTS, FOOT_PRIX_LANCE } from './worker.js';

const coffre = (debuts) => { const m = new Map([[FOOT_PRIX_DEBUTS, JSON.stringify({ debuts })]]); return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } }; };
const avecFetch = async (rep, f) => { const f0 = globalThis.fetch, appels = []; globalThis.fetch = async (u, o) => { appels.push([u, JSON.parse(o.body)]); return { status: rep }; }; try { await f(); } finally { globalThis.fetch = f0; } return appels; };

test('hors minute 50 : rien, sans lecture', async () => {
  let lu = 0; const env = { GH_TOKEN: 'x', COFFRE: { get: async () => { lu++; return null; } } };
  assert.equal(await footPrixAvant(env, Date.parse('2026-12-27T13:49:00Z')), 'rien');
  assert.equal(lu, 0);
});

test('avant le 26/12/2026 : inactif, sans lecture ni lancement', async () => {
  let lu = 0; const env = { GH_TOKEN: 'x', COFFRE: { get: async () => { lu++; return null; } } };
  const appels = await avecFetch(204, async () => { assert.equal(await footPrixAvant(env, Date.parse('2026-12-25T13:50:00Z')), 'inactif'); });
  assert.equal(lu, 0); assert.equal(appels.length, 0);
});

test('coup d envoi dans 70 min : lancé une fois par heure, mode avant', async () => {
  const C = coffre(['2026-12-27T15:00:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  const appels = await avecFetch(204, async () => {
    assert.equal(await footPrixAvant(env, Date.parse('2026-12-27T13:50:00Z')), 'lance');
    assert.equal(await footPrixAvant(env, Date.parse('2026-12-27T13:50:40Z')), 'deja');
    assert.equal(await footPrixAvant(env, Date.parse('2026-12-27T14:50:00Z')), 'aucun_match');   // 10 min avant : trop tard
  });
  assert.equal(appels.length, 1);
  assert.match(appels[0][0], /foot_prix\.yml\/dispatches$/);
  assert.deepEqual(appels[0][1], { ref: 'main', inputs: { mode: 'avant' } });
  assert.deepEqual(Object.keys(JSON.parse(C.m.get(FOOT_PRIX_LANCE))), ['2026-12-27T13']);
});

test('trop loin, trop proche, sans fichier ou sans jeton : rien', async () => {
  const C = coffre(['2026-12-27T18:00:00Z', '2026-12-27T14:20:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  const appels = await avecFetch(204, async () => {
    assert.equal(await footPrixAvant(env, Date.parse('2026-12-27T13:50:00Z')), 'aucun_match');
    assert.equal(await footPrixAvant({ GH_TOKEN: 'x', COFFRE: { get: async () => null, put: async () => {} } }, Date.parse('2026-12-27T13:50:00Z')), 'aucun_match');
    assert.equal(await footPrixAvant({ COFFRE: C }, Date.parse('2026-12-27T13:50:00Z')), 'sans_jeton');
  });
  assert.equal(appels.length, 0);
});

test('refus de GitHub : rien n est noté (nouvel essai au passage suivant)', async () => {
  const C = coffre(['2026-12-27T15:00:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  await avecFetch(403, async () => { assert.equal(await footPrixAvant(env, Date.parse('2026-12-27T13:50:00Z')), 'refus_403'); });
  assert.equal(C.m.has(FOOT_PRIX_LANCE), false);
});
