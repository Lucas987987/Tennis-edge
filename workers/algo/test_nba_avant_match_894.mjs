// Paquet 894 — un passage NBA juste avant chaque match (10 à 16 minutes avant), une fois par heure de début.
import test from 'node:test';
import assert from 'node:assert/strict';
import { nbaAvantMatch, viderDebutsMemo, NBA_DEBUTS, NBA_AVANT } from './worker.js';

function coffre(init = {}) {
  const m = new Map(Object.entries(init).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, async get(k) { return m.has(k) ? { text: async () => m.get(k) } : null; }, async put(k, v) { m.set(k, v); } };
}

test('894 : lancé une fois entre 10 et 16 minutes avant chaque début, jamais sur un passage fixe', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const C = coffre({ [NBA_DEBUTS]: { debuts: ['2026-12-13T00:30:00Z', '2026-12-13T03:00:00Z'] } });
  const env = { GH_TOKEN: 'g', COFFRE: C };
  viderDebutsMemo();
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 0, 10)), 'rien');          // 20 min avant
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 0, 16)), 'lance');         // 14 min avant
  assert.match(appels.at(-1).u, /basket_nba_collecte\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { mode: 'normal' } });
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 0, 17)), 'deja');
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 0, 22)), 'rien');          // 8 min avant : trop tard
  // 02 h 35 UTC est un passage fixe : rien ; la minute suivante lance
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 2, 35)), 'passage_fixe');
  statut = 500;
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 2, 46)), 'refus_500');    // non noté : on réessaie
  statut = 204;
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 11, 13, 2, 47)), 'lance');
  assert.ok(JSON.parse(C.m.get(NBA_AVANT))['2026-12-13T03:00:00Z']);
  assert.equal(await nbaAvantMatch(env, Date.UTC(2026, 7, 13, 2, 47)), 'hors_saison');
  assert.equal(await nbaAvantMatch({ COFFRE: C }, Date.UTC(2026, 11, 13, 2, 47)), 'sans_jeton');
  assert.equal(appels.length, 3);
});
