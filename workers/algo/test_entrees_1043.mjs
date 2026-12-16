// 1043 — matchs absents du site : lecture admin et sols donnés à la main
import test from 'node:test';
import assert from 'node:assert/strict';
import { adminEntrees, CLE_ENTREES, CLE_SURFACES } from './entrees.js';
import { pageAdmin } from './comptes.js';

const coffre = (init = {}) => {
  const m = new Map(Object.entries(init));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } };
};
const U = 'https://x.workers.dev/compte/admin/api/entrees';
const req = (method, body) => new Request(U, { method, headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });

test('autre chemin : rien', async () => {
  assert.equal(await adminEntrees(req('GET'), { COFFRE: coffre() }, new URL('https://x/compte/admin/api/matin')), null);
});

test('GET : relevé et sols donnés', async () => {
  const C = coffre({ [CLE_ENTREES]: JSON.stringify({ sur_site: 3, absents_total: 1 }), [CLE_SURFACES]: JSON.stringify({ atp_x: 'Clay' }) });
  const o = await (await adminEntrees(req('GET'), { COFFRE: C }, new URL(U))).json();
  assert.equal(o.ok, true);
  assert.equal(o.entrees.sur_site, 3);
  assert.deepEqual(o.surfaces, { atp_x: 'Clay' });
});

test('GET sans relevé : entrees null', async () => {
  const o = await (await adminEntrees(req('GET'), { COFFRE: coffre() }, new URL(U))).json();
  assert.equal(o.ok, true);
  assert.equal(o.entrees, null);
});

test('POST : donner puis retirer un sol', async () => {
  const C = coffre();
  let o = await (await adminEntrees(req('POST', { cle: 'atp_challenger_la_paz', sol: 'Clay' }), { COFFRE: C }, new URL(U))).json();
  assert.equal(o.ok, true);
  assert.deepEqual(JSON.parse(C.m.get(CLE_SURFACES)), { atp_challenger_la_paz: 'Clay' });
  o = await (await adminEntrees(req('POST', { cle: 'atp_challenger_la_paz', sol: '' }), { COFFRE: C }, new URL(U))).json();
  assert.deepEqual(JSON.parse(C.m.get(CLE_SURFACES)), {});
});

test('POST : sol ou tournoi invalides refusés', async () => {
  const C = coffre();
  assert.equal((await adminEntrees(req('POST', { cle: 'atp_x', sol: 'Carpet' }), { COFFRE: C }, new URL(U))).status, 400);
  assert.equal((await adminEntrees(req('POST', { cle: '../x', sol: 'Hard' }), { COFFRE: C }, new URL(U))).status, 400);
  assert.equal(C.m.has(CLE_SURFACES), false);
});

test('POST : autre origine refusée', async () => {
  const r = new Request(U, { method: 'POST', headers: { Origin: 'https://ailleurs.fr', 'Content-Type': 'application/json' }, body: '{"cle":"atp_x","sol":"Hard"}' });
  assert.equal((await adminEntrees(r, { COFFRE: coffre() }, new URL(U))).status, 403);
});

test('page admin : bloc et script valides', () => {
  const h = pageAdmin();
  assert.ok(h.includes('Matchs absents du site'));
  assert.ok(h.includes("/compte/admin/api/entrees"));
  for (const m of h.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(m[1]);
});

// 1045 : les décalages du jour à l'admin
import { adminDecalages, CLE_DECALAGES } from './entrees.js';
test('décalages : lecture admin', async () => {
  const C = coffre({ [CLE_DECALAGES]: JSON.stringify({ maj: '2026-12-16T12:00Z', liste: [{ joueur: 'A' }], bilan: { n: 3 } }) });
  const u = new URL('https://x.workers.dev/compte/admin/api/decalages');
  const o = await (await adminDecalages(new Request(u), { COFFRE: C }, u)).json();
  assert.equal(o.ok, true);
  assert.equal(o.jour.bilan.n, 3);
  assert.equal(await adminDecalages(new Request(u), { COFFRE: C }, new URL('https://x/compte/admin/api/entrees')), null);
  assert.equal((await adminDecalages(new Request(u, { method: 'POST' }), { COFFRE: C }, u)).status, 405);
  const h = pageAdmin();
  assert.ok(h.includes('Décalages du jour (privé)') && h.includes('/compte/admin/api/decalages'));
});

test('page admin : aucun id en double (1043 avait repris celui de l’entonnoir)', () => {
  const h = pageAdmin();
  const ids = [...h.matchAll(/\sid="([^"]+)"/g)].map(m => m[1]);
  const doubles = ids.filter((x, i) => ids.indexOf(x) !== i);
  assert.deepEqual(doubles, []);
  assert.ok(h.includes('id="ena"'));
});
