// 1084 (19/12/2026, Lucas : « des vidéos verticales DUEL ») — le bouton 🥊 Duel de la fiche d'un match terminé :
// POST /video/duel lance le workflow basket_duel.yml. Administrateur seulement : un non-admin est refusé, rien ne part.
// Ne lit que worker.js (copie partielle du déploiement : workers/algo seulement).
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoDuel, VIDEO_DUEL } from './worker.js';

const CLE = 'y'.repeat(30);
function coffre() {
  const m = new Map();
  return { get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}
const req = (corps, entetes = { 'X-Cle': CLE }) => new Request('https://gamesetalgo.com/video/duel', {
  method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://gamesetalgo.com', ...entetes }, body: JSON.stringify(corps) });

test('1084 : refusé sans être administrateur (aucun appel à GitHub)', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await videoDuel(req({ id: 'N2026_401999901' }, {}), env)).status, 403);                       // sans clé
  assert.equal((await videoDuel(req({ id: 'N2026_401999901' }, { 'X-Cle': 'z'.repeat(30) }), env)).status, 403);   // mauvaise clé
  assert.equal((await videoDuel(req({ id: 'N2026_401999901' }, { 'X-Cle': CLE, Origin: 'https://exemple.com' }), env)).status, 403);
  assert.equal((await videoDuel(new Request('https://gamesetalgo.com/video/duel'), env)).status, 405);
  assert.equal(n, 0);
});

test('1084 : identifiants vérifiés, jeton exigé', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await videoDuel(req({ id: 'N2026_1;rm' }), env)).status, 400);
  assert.equal((await videoDuel(req({ id: 'E2026_150', joueur1: '<x>' }), env)).status, 400);
  assert.equal((await videoDuel(req({ id: 'E2026_150' }), { CLE_PRIVEE: CLE })).status, 503);
  assert.equal(n, 0);
});

test('1084 : un administrateur lance basket_duel.yml (match, joueurs), puis 20 s de garde', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal(VIDEO_DUEL, '/video/duel');
  let r = await videoDuel(req({ id: 'N2026_401999901', joueur1: 'N:4432816', joueur2: '' }), env);
  assert.equal(r.status, 202);
  assert.match(appels[0].u, /\/actions\/workflows\/basket_duel\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { match: 'N2026_401999901', joueur1: 'N:4432816', joueur2: '' } });
  r = await videoDuel(req({ id: 'E2026_150' }), env);
  assert.equal(r.status, 429);
  assert.equal(appels.length, 1);
});
