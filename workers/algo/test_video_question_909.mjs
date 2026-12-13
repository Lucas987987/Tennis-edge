// Paquet 909 — la vidéo question du jour : lancée une fois par jour à partir de 12 h (heure de Paris), jusqu'à 15 h.
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoQuestion, VIDEO_QUESTION_AUTO } from './worker.js';

function coffre() {
  const m = new Map();
  return { m, async get(k) { return m.has(k) ? { text: async () => m.get(k) } : null; }, async put(k, v) { m.set(k, v); } };
}

test('909 : à midi, une fois par jour', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal(await videoQuestion(env, Date.UTC(2026, 11, 13, 10, 7)), 'hors_heure');      // 11 h 07 à Paris
  statut = 500;
  assert.equal(await videoQuestion(env, Date.UTC(2026, 11, 13, 11, 7)), 'refus_500');       // 12 h 07 : refus, on réessaie
  statut = 204;
  assert.equal(await videoQuestion(env, Date.UTC(2026, 11, 13, 12, 7)), 'lancee');
  assert.match(appels.at(-1).u, /video_question\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { essai: 'false' } });
  assert.equal(await videoQuestion(env, Date.UTC(2026, 11, 13, 13, 7)), 'deja');
  assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_QUESTION_AUTO)).jour, '2026-12-13');
  assert.equal(await videoQuestion(env, Date.UTC(2026, 11, 13, 14, 7)), 'hors_heure');      // 15 h 07
  assert.equal(await videoQuestion({ COFFRE: coffre() }, Date.UTC(2026, 11, 14, 11, 7)), 'sans_jeton');
});
