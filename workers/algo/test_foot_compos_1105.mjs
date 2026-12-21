// 1105 (21/12/2026, Lucas : « Creuse ces pistes ») — le worker lance foot_compos.yml (mode avant) toutes les 15 minutes
// (minutes 7, 22, 37, 52) quand un coup d'envoi tombe dans 45 à 60 min ou dans 15 à 30 min : les compositions
// officielles du foot lues avant le coup d'envoi, pour l'archive sans fuite. Horloge FIXÉE dans chaque test.
import test from 'node:test';
import assert from 'node:assert/strict';
import { footComposAvant, FOOT_COMPOS_DEBUTS, FOOT_COMPOS_LANCE } from './worker.js';

const coffre = (debuts) => { const m = new Map(debuts ? [[FOOT_COMPOS_DEBUTS, JSON.stringify({ debuts })]] : []); return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } }; };
const avecFetch = async (rep, f) => { const f0 = globalThis.fetch, appels = []; globalThis.fetch = async (u, o) => { appels.push([u, JSON.parse(o.body)]); return { status: rep }; }; try { await f(); } finally { globalThis.fetch = f0; } return appels; };

test('hors des minutes 7, 22, 37, 52 : rien, sans lecture', async () => {
  let lu = 0; const env = { GH_TOKEN: 'x', COFFRE: { get: async () => { lu++; return null; } } };
  for (const h of ['2026-12-27T13:50:00Z', '2026-12-27T13:08:00Z', '2026-12-27T13:00:00Z'])
    assert.equal(await footComposAvant(env, Date.parse(h)), 'rien');
  assert.equal(lu, 0);
});

test('coup d envoi dans 53 min : lancé une fois par quart d heure, mode avant', async () => {
  const C = coffre(['2026-12-27T15:00:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  const appels = await avecFetch(204, async () => {
    assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:07:00Z')), 'lance');
    assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:07:40Z')), 'deja');
    assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:22:00Z')), 'aucun_match');   // 38 min : entre les deux fenêtres
    assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:37:00Z')), 'lance');         // 23 min : second essai
    assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:52:00Z')), 'aucun_match');   // 8 min : trop tard
  });
  assert.equal(appels.length, 2);
  assert.match(appels[0][0], /foot_compos\.yml\/dispatches$/);
  assert.deepEqual(appels[0][1], { ref: 'main', inputs: { mode: 'avant' } });
  assert.deepEqual(Object.keys(JSON.parse(C.m.get(FOOT_COMPOS_LANCE))).sort(), ['2026-12-27T14:07', '2026-12-27T14:37']);
});

test('trop loin, sans fichier, fichier illisible ou sans jeton : rien', async () => {
  const appels = await avecFetch(204, async () => {
    assert.equal(await footComposAvant({ GH_TOKEN: 'x', COFFRE: coffre(['2026-12-27T18:00:00Z']) }, Date.parse('2026-12-27T14:07:00Z')), 'aucun_match');
    assert.equal(await footComposAvant({ GH_TOKEN: 'x', COFFRE: coffre(null) }, Date.parse('2026-12-27T14:07:00Z')), 'aucun_match');
    const bad = { get: async () => ({ text: async () => 'pas du json' }), put: async () => {} };
    assert.equal(await footComposAvant({ GH_TOKEN: 'x', COFFRE: bad }, Date.parse('2026-12-27T14:07:00Z')), 'aucun_match');
    assert.equal(await footComposAvant({ COFFRE: coffre(['2026-12-27T15:00:00Z']) }, Date.parse('2026-12-27T14:07:00Z')), 'sans_jeton');
  });
  assert.equal(appels.length, 0);
});

test('refus de GitHub : rien n est noté ; vieux états purgés après 2 jours', async () => {
  const C = coffre(['2026-12-27T15:00:00Z']), env = { GH_TOKEN: 'x', COFFRE: C };
  await avecFetch(403, async () => { assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:07:00Z')), 'refus_403'); });
  assert.equal(C.m.has(FOOT_COMPOS_LANCE), false);
  C.m.set(FOOT_COMPOS_LANCE, JSON.stringify({ '2026-12-20T10:07': 'x' }));
  await avecFetch(204, async () => { assert.equal(await footComposAvant(env, Date.parse('2026-12-27T14:07:00Z')), 'lance'); });
  assert.deepEqual(Object.keys(JSON.parse(C.m.get(FOOT_COMPOS_LANCE))), ['2026-12-27T14:07']);
});
