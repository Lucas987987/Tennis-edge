// 1054 — le worker lance le relevé des vraies lignes joueurs NBA à 15 h 45 et 21 h 45 UTC (une fois par créneau)
import test from 'node:test';
import assert from 'node:assert/strict';
import { basketLignesNBA, COTES_LIGNES } from './worker.js';

const coffre = () => { const m = new Map(); return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } }; };

test('hors créneau : rien, aucune lecture', async () => {
  const C = coffre(); let lu = 0; const env = { GH_TOKEN: 'x', COFFRE: { ...C, get: async () => { lu++; return null; } } };
  assert.equal(await basketLignesNBA(env, Date.parse('2026-12-17T21:30:00Z')), 'rien');
  assert.equal(await basketLignesNBA(env, Date.parse('2026-12-17T22:50:00Z')), 'rien');
  assert.equal(lu, 0);
});

test('21 h 45 : lancé une fois, puis déjà fait', async () => {
  const C = coffre(), env = { GH_TOKEN: 'x', COFFRE: C }, appels = [];
  const f0 = globalThis.fetch;
  globalThis.fetch = async (u, o) => { appels.push([u, JSON.parse(o.body)]); return { status: 204 }; };
  try {
    assert.equal(await basketLignesNBA(env, Date.parse('2026-12-17T21:46:00Z')), 'lance');
    assert.equal(await basketLignesNBA(env, Date.parse('2026-12-17T21:47:00Z')), 'deja');
    assert.equal(await basketLignesNBA(env, Date.parse('2026-12-18T15:45:00Z')), 'lance');
  } finally { globalThis.fetch = f0; }
  assert.equal(appels.length, 2);
  assert.ok(appels[0][0].endsWith('/actions/workflows/basket_cotes.yml/dispatches'));
  assert.deepEqual(appels[0][1], { ref: 'main', inputs: { mode: 'lignes_nba' } });
  assert.deepEqual(Object.keys(JSON.parse(C.m.get(COTES_LIGNES))).sort(), ['2026-12-17T21', '2026-12-18T15']);
});

test('sans jeton ou refus : rien de noté', async () => {
  assert.equal(await basketLignesNBA({ COFFRE: coffre() }, Date.parse('2026-12-17T21:50:00Z')), 'sans_jeton');
  const C = coffre(), f0 = globalThis.fetch;
  globalThis.fetch = async () => ({ status: 403 });
  try { assert.equal(await basketLignesNBA({ GH_TOKEN: 'x', COFFRE: C }, Date.parse('2026-12-17T21:50:00Z')), 'refus_403'); } finally { globalThis.fetch = f0; }
  assert.equal(C.m.has(COTES_LIGNES), false);
});
