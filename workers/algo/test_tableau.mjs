// Paquet 573 — l'Open d'Australie simulé en entier : /tableau_ao.json complet pour Plus, top 3 pour les autres
// (jamais le fichier complet, même en secours).
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { PUBLICS, RESERVES, LIBRES } from './worker.js';

const CLE = 'k'.repeat(40);
function monde() {
  const m = new Map();
  m.set('site/algo/tableau_ao.json', '{"complet":true}');
  m.set('site/algo/tableau_ao_libre.json', '{"complet":false}');
  const C = { m, get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e', text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; }, delete: async (k) => { m.delete(k); },
    list: async () => ({ objects: [], truncated: false }) };
  globalThis.fetch = async () => new Response('{"complet":true,"depuis_pages":true}', { status: 200 });
  return { CLE_PRIVEE: CLE, COFFRE: C };
}
const SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev';

test('573 : fichier réservé déclaré, jamais public', () => {
  assert.equal(RESERVES['/tableau_ao.json'], 'tableau_ao.json');
  assert.equal(LIBRES['/tableau_ao.json'], 'tableau_ao_libre.json');
  assert.ok(!('/tableau_ao.json' in PUBLICS) && !('/tableau_ao_libre.json' in PUBLICS));
});

test('573 : sans accès Plus → top 3 ; absent → 503, jamais le complet', async () => {
  const env = monde();
  const r = await worker.fetch(new Request(SITE + '/tableau_ao.json'), env);
  assert.equal(await r.text(), '{"complet":false}');
  assert.equal(r.headers.get('X-Acces'), 'libre');
  assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
  env.COFFRE.m.delete('site/algo/tableau_ao_libre.json');
  const r2 = await worker.fetch(new Request(SITE + '/tableau_ao.json'), env);
  assert.equal(r2.status, 503);
  assert.ok(!(await r2.text()).includes('true'));
});

test('573 : accès Plus (clé) → tableau complet', async () => {
  const env = monde();
  const r = await worker.fetch(new Request(DEV + '/tableau_ao.json', { headers: { 'X-Cle': CLE } }), env);
  assert.equal(await r.text(), '{"complet":true}');
  assert.equal(r.headers.get('X-Acces'), 'plus');
});
