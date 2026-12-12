// Paquet 899 — clôtures du basket : le worker lance basket_cotes.yml (mode avant) 10 à 16 minutes avant chaque heure de
// début lue au coffre, une fois par heure ; sans fichier (sonde pas faite), rien.
import test from 'node:test';
import assert from 'node:assert/strict';
import { basketCotesAvant, viderCotesMemo, COTES_DEBUTS, COTES_AVANT } from './worker.js';

function coffre(init = {}) {
  const m = new Map(Object.entries(init).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, async get(k) { return m.has(k) ? { text: async () => m.get(k) } : null; }, async put(k, v) { m.set(k, v); } };
}

test('899 : une fois par heure de début, entre 10 et 16 minutes avant', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const C = coffre({ [COTES_DEBUTS]: { debuts: ['2026-12-15T19:00:00Z', '2026-12-16T00:30:00Z'] } });
  const env = { GH_TOKEN: 'g', COFFRE: C };
  viderCotesMemo();
  assert.equal(await basketCotesAvant(env, Date.UTC(2026, 11, 15, 18, 40)), 'rien');
  assert.equal(await basketCotesAvant(env, Date.UTC(2026, 11, 15, 18, 46)), 'lance');
  assert.match(appels.at(-1).u, /basket_cotes\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { mode: 'avant' } });
  assert.equal(await basketCotesAvant(env, Date.UTC(2026, 11, 15, 18, 47)), 'deja');
  statut = 500;
  assert.equal(await basketCotesAvant(env, Date.UTC(2026, 11, 16, 0, 16)), 'refus_500');
  statut = 204;
  assert.equal(await basketCotesAvant(env, Date.UTC(2026, 11, 16, 0, 17)), 'lance');
  assert.ok(JSON.parse(C.m.get(COTES_AVANT))['2026-12-16T00:30:00Z']);
});

test('899 : sans fichier des débuts ni jeton, rien', async () => {
  globalThis.fetch = async () => { throw new Error('ne doit pas appeler'); };
  viderCotesMemo();
  assert.equal(await basketCotesAvant({ GH_TOKEN: 'g', COFFRE: coffre() }, Date.UTC(2026, 11, 15, 18, 46)), 'rien');
  assert.equal(await basketCotesAvant({ COFFRE: coffre() }, Date.UTC(2026, 11, 15, 18, 46)), 'sans_jeton');
});
