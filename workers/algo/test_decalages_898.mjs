// Paquet 898 (Lucas, 12/12/2026 : « les décalages du jour ») : /dc/jour.json — Plus : la liste complète ; compte gratuit :
// la version libre ; visiteur : 401 (on l'invite à créer un compte) ; rien encore : 404 « vide ». Jamais en cache public.
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, DECALAGES, decalagesJour, DECALAGES_PUBLIC } from './worker.js';

const CLE = 'k'.repeat(32);
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), json: async () => JSON.parse(m.get(k)) } : null) } };
}
const O = { 'prive/site/decalages/jour.json': '{"liste":[1,2]}', 'prive/site/decalages/libre.json': '{"offert":1}' };

test('898 : Plus reçoit la liste complète, sans cache public', async () => {
  const r = await decalagesJour(new Request('https://gamesetalgo.com' + DECALAGES, { headers: { 'X-Cle': CLE } }), env(O));
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('X-Acces'), 'plus');
  assert.match(r.headers.get('Cache-Control'), /private, no-store/);
  assert.deepEqual(JSON.parse(await r.text()), { liste: [1, 2] });
});

test('898 : visiteur sans compte → 401, jamais la liste', async () => {
  const r = await decalagesJour(new Request('https://gamesetalgo.com' + DECALAGES), env(O));
  assert.equal(r.status, 401);
  assert.deepEqual(JSON.parse(await r.text()), { compte: false });
});

test('898 : pas encore de fichier → 404 « vide »', async () => {
  const r = await decalagesJour(new Request('https://gamesetalgo.com' + DECALAGES, { headers: { 'X-Cle': CLE } }), env({}));
  assert.equal(r.status, 404);
  assert.deepEqual(JSON.parse(await r.text()), { vide: true });
});

test('982 : décalages retirés du site — /dc/jour.json répond 404 « vide », même à Plus', async () => {
  assert.equal(DECALAGES_PUBLIC, false);
  const r = await publique(new Request('https://gamesetalgo.com' + DECALAGES, { headers: { 'X-Cle': CLE } }), DECALAGES, env(O));
  assert.equal(r.status, 404);
  assert.deepEqual(JSON.parse(await r.text()), { vide: true });
});
