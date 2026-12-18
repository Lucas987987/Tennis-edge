// Paquet 1070 — les brouillons X des joueurs du basket européen lancés par le worker (basket_post_europe.yml), de 9 h à
// 14 h (heure de Paris), tant que l'état du jour du script n'est pas réglé.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { basketPostEurope, POST_EUROPE_ETAT } from './worker.js';

function coffre() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}

test('1070 : fenêtre de Paris, état du script, refus de GitHub, hors saison', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  // 18/12/2026 : Paris = UTC + 1
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 7, 7)), 'hors_heure');        // 8 h 07 à Paris
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 8, 7)), 'lance');             // 9 h 07 : pas d'état du jour
  assert.match(appels.at(-1).u, /\/actions\/workflows\/basket_post_europe\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main' });
  env.COFFRE.m.set(POST_EUROPE_ETAT, JSON.stringify({ jour: '2026-12-18', bilan: true }));
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 9, 7)), 'deja');              // 10 h 07 : bilan réglé
  statut = 500;
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 11, 7)), 'refus_500');        // 12 h 07 : le post du soir
  statut = 204;
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 12, 7)), 'lance');            // 13 h 07 : on réessaie
  env.COFFRE.m.set(POST_EUROPE_ETAT, JSON.stringify({ jour: '2026-12-18', bilan: true, soir: true }));
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 13, 7)), 'deja');
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 18, 14, 7)), 'hors_heure');       // 15 h 07
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 11, 19, 8, 7)), 'lance');             // lendemain : nouvel état
  assert.equal(await basketPostEurope(env, Date.UTC(2026, 7, 12, 9, 7)), 'hors_saison');
  assert.equal(await basketPostEurope({}, Date.UTC(2026, 11, 20, 9, 7)), 'sans_jeton');
  assert.equal(appels.length, 4);
});

test('1070 : branché au passage de chaque heure, sans secret au journal', () => {
  const w = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  const heure = w.split("if (c === '7 * * * *')")[1].split('\n')[1];
  assert.ok(heure.includes('basketPostEurope(env).catch(() => null)'));
  assert.ok(!/GH_TOKEN[^\n]*console\.log|console\.log[^\n]*GH_TOKEN/.test(w));
});
