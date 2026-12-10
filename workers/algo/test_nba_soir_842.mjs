// Paquet 842 — les passages NBA du soir lancés par le worker (Cloudflare), plus par le cron de GitHub.
import test from 'node:test';
import assert from 'node:assert/strict';
import { nbaSoir } from './worker.js';

test('842 : à :05 et :35 de 22 h à 3 h UTC, hors juillet → septembre, workflow NBA lancé en mode normal', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g' };
  assert.equal(await nbaSoir(env, Date.UTC(2026, 11, 11, 0, 35)), 'lance');
  assert.match(appels.at(-1).u, /\/actions\/workflows\/basket_nba_collecte\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { mode: 'normal' } });
  for (const [h, m] of [[22, 5], [23, 35], [3, 35]]) assert.equal(await nbaSoir(env, Date.UTC(2026, 11, 10, h, m)), 'lance');
  for (const [h, m] of [[21, 35], [4, 5], [0, 6], [12, 5]]) assert.equal(await nbaSoir(env, Date.UTC(2026, 11, 10, h, m)), 'hors_heure');
  assert.equal(await nbaSoir(env, Date.UTC(2026, 7, 10, 0, 5)), 'hors_saison');
  statut = 500;
  assert.equal(await nbaSoir(env, Date.UTC(2026, 11, 11, 1, 5)), 'refus_500');
  assert.equal(await nbaSoir({}, Date.UTC(2026, 11, 11, 1, 5)), 'sans_jeton');
  assert.equal(appels.length, 5);                                             // 1 + 3 + le refus
});
