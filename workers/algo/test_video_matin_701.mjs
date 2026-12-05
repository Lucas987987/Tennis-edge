// Paquet 701 — la vidéo du matin lancée par le worker (plus par le cron de GitHub) : une fois par jour, de 7 h à 12 h UTC.
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoDuMatin, VIDEO_AUTO } from './worker.js';

function coffre() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } };
}

test('701 : lance une fois par jour, avec youtube et adresse, et réessaie après un refus', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body), auth: o.headers.Authorization }); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  const t = Date.UTC(2026, 11, 6, 7, 17);
  assert.equal(await videoDuMatin(env, Date.UTC(2026, 11, 6, 6, 7)), 'hors_heure');
  assert.equal(await videoDuMatin(env, Date.UTC(2026, 11, 6, 12, 7)), 'hors_heure');
  statut = 500;
  assert.equal(await videoDuMatin(env, t), 'refus_500');
  assert.equal(env.COFFRE.m.has(VIDEO_AUTO), false);                          // pas noté : l'heure suivante réessaie
  statut = 204;
  assert.equal(await videoDuMatin(env, t + 3600e3), 'lancee');
  assert.match(appels.at(-1).u, /\/actions\/workflows\/video_simulation\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { youtube: 'true', adresse: 'true' } });
  assert.equal(await videoDuMatin(env, t + 2 * 3600e3), 'deja');
  assert.equal(appels.length, 2);
  assert.equal(await videoDuMatin(env, Date.UTC(2026, 11, 7, 7, 17)), 'lancee');  // le lendemain
  assert.equal(await videoDuMatin({ COFFRE: coffre() }, t), 'sans_jeton');
});
