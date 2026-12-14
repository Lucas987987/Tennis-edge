// Paquet 977 (Lucas, 14/12/2026 : « quand telle équipe a tel % de chances de gagner, ça se produit réellement ? ») :
// /foot/decalages.json, servi comme /dc/jour.json (898) mais depuis prive/foot/decalages/ — Plus : la liste complète ;
// compte gratuit connecté : la version libre (le décalage offert) ; visiteur : 401 ; rien encore : 404 « vide ».
// Jamais en cache public. Le tennis n'est pas touché. À lancer avec : node workers/algo/test_foot_decalages_977.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { publique, DECALAGES, FOOT_DECALAGES, PAGES_FOOT, footDecalages, FOOT_DECALAGES_PUBLIC, decalagesJour } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const O = { 'prive/foot/decalages/jour.json': '{"liste":[1,2,3]}', 'prive/foot/decalages/libre.json': '{"offert":1,"total":3}',
  'prive/site/decalages/jour.json': '{"liste":["tennis"]}', 'prive/site/decalages/libre.json': '{"offert":"tennis"}' };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('977 : l’adresse, à part des pages Google du foot', () => {
  assert.equal(FOOT_DECALAGES, '/foot/decalages.json');
  assert.equal(PAGES_FOOT.test(FOOT_DECALAGES), false);
});

test('977 : Plus (clé) reçoit la liste complète du foot, sans cache public', async () => {
  const r = await footDecalages(new Request(SITE + FOOT_DECALAGES, { headers: { 'X-Cle': CLE } }), env(O));
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('X-Acces'), 'plus');
  assert.match(r.headers.get('Cache-Control'), /private, no-store/);
  assert.deepEqual(JSON.parse(await r.text()), { liste: [1, 2, 3] });
});

test('977 : abonné Plus connecté → la liste ; compte gratuit connecté → la version libre seulement', async () => {
  const E = env(O);
  const cp = await compte(E, 'a'.repeat(64), true), cg = await compte(E, 'b'.repeat(64), false);
  const rp = await footDecalages(new Request(SITE + FOOT_DECALAGES, { headers: { Cookie: cp } }), E);
  assert.equal(rp.headers.get('X-Acces'), 'plus');
  assert.deepEqual(JSON.parse(await rp.text()), { liste: [1, 2, 3] });
  const rg = await footDecalages(new Request(SITE + FOOT_DECALAGES, { headers: { Cookie: cg } }), E);
  assert.equal(rg.status, 200);
  assert.equal(rg.headers.get('X-Acces'), 'compte');
  assert.match(rg.headers.get('Cache-Control'), /private, no-store/);
  assert.deepEqual(JSON.parse(await rg.text()), { offert: 1, total: 3 });
});

test('977 : visiteur sans compte → 401, jamais la liste (aussi par le worker entier)', async () => {
  const r = await footDecalages(new Request(SITE + FOOT_DECALAGES), env(O));
  assert.equal(r.status, 401);
  assert.deepEqual(JSON.parse(await r.text()), { compte: false });
});

test('977 : pas encore de fichier → 404 « vide »', async () => {
  const r = await footDecalages(new Request(SITE + FOOT_DECALAGES, { headers: { 'X-Cle': CLE } }), env({}));
  assert.equal(r.status, 404);
  assert.deepEqual(JSON.parse(await r.text()), { vide: true });
});

test('977 : le tennis lit toujours son propre dossier', async () => {
  const r = await decalagesJour(new Request(SITE + DECALAGES, { headers: { 'X-Cle': CLE } }), env(O));   // 982 : la route est coupée
  assert.deepEqual(JSON.parse(await r.text()), { liste: ['tennis'] });
});

test('981 : rubrique retirée du site — l’adresse publique répond 404 « vide », même à un abonné Plus', async () => {
  assert.equal(FOOT_DECALAGES_PUBLIC, false);
  const r = await publique(new Request(SITE + FOOT_DECALAGES, { headers: { 'X-Cle': CLE } }), FOOT_DECALAGES, env(O));
  assert.equal(r.status, 404);
  assert.deepEqual(JSON.parse(await r.text()), { vide: true });
  const w = await worker.fetch(new Request(SITE + FOOT_DECALAGES), env(O), { waitUntil() {} });
  assert.equal(w.status, 404);
});
