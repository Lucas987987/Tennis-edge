// 1055 — le worker lance le mode proche du basket chaque heure (minute 35) quand un match commence dans 20 min à 4 h
import test from 'node:test';
import assert from 'node:assert/strict';
import { basketCotesProche, COTES_PROCHE, COTES_DEBUTS } from './worker.js';

const coffre = (debuts) => { const m = new Map([[COTES_DEBUTS, JSON.stringify({ debuts })]]); return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } }; };
const avecFetch = async (rep, f) => { const f0 = globalThis.fetch, appels = []; globalThis.fetch = async (u, o) => { appels.push([u, JSON.parse(o.body)]); return { status: rep }; }; try { await f(); } finally { globalThis.fetch = f0; } return appels; };

test('hors minute 35 : rien, sans lecture', async () => {
  let lu = 0; const env = { GH_TOKEN: 'x', COFFRE: { get: async () => { lu++; return null; } } };
  assert.equal(await basketCotesProche(env, Date.parse('2026-12-17T18:34:00Z')), 'rien');
  assert.equal(lu, 0);
});

test('match dans 2 h : lancé une fois par heure', async () => {
  const C = coffre(['2026-12-17T20:00:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  const appels = await avecFetch(204, async () => {
    assert.equal(await basketCotesProche(env, Date.parse('2026-12-17T18:35:00Z')), 'lance');
    assert.equal(await basketCotesProche(env, Date.parse('2026-12-17T18:35:30Z')), 'deja');
    assert.equal(await basketCotesProche(env, Date.parse('2026-12-17T19:35:00Z')), 'lance');   // 25 min avant : encore un point
    assert.equal(await basketCotesProche(env, Date.parse('2026-12-17T19:45:00Z')), 'rien');
  });
  assert.equal(appels.length, 2);
  assert.deepEqual(appels[0][1], { ref: 'main', inputs: { mode: 'proche' } });
  assert.deepEqual(Object.keys(JSON.parse(C.m.get(COTES_PROCHE))), ['2026-12-17T18', '2026-12-17T19']);
});

test('match trop loin ou trop proche : rien', async () => {
  const C = coffre(['2026-12-17T23:00:00Z', '2026-12-17T18:50:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  const appels = await avecFetch(204, async () => { assert.equal(await basketCotesProche(env, Date.parse('2026-12-17T18:35:00Z')), 'aucun_match'); });
  assert.equal(appels.length, 0);
});
