// Paquet 852 — la vidéo basket du matin lancée par le worker (une fois par jour de Paris, Short YouTube compris).
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoBasketMatin, VIDEO_BASKET_AUTO } from './worker.js';

function coffre() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}

test('852 : une fois par jour, de 9 h à 13 h UTC, hors juillet → septembre', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 11, 11, 8, 7)), 'hors_heure');
  statut = 500;
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 11, 11, 9, 7)), 'refus_500');   // pas noté : l'heure suivante réessaie
  statut = 204;
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 11, 11, 10, 7)), 'lancee');
  assert.match(appels.at(-1).u, /\/actions\/workflows\/basket_video\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { match: '', joueur: '', langue: 'fr', youtube: 'true' } });
  assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_BASKET_AUTO)).jour, '2026-12-11');
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 11, 11, 11, 7)), 'deja');
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 11, 11, 14, 7)), 'hors_heure');
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 11, 12, 9, 7)), 'lancee');
  assert.equal(await videoBasketMatin(env, Date.UTC(2026, 7, 12, 9, 7)), 'hors_saison');
  assert.equal(await videoBasketMatin({}, Date.UTC(2026, 11, 13, 9, 7)), 'sans_jeton');
  assert.equal(appels.length, 3);
});
