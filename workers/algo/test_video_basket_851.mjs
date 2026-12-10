// Paquet 851 — le bouton 🎬 du site basket : POST /video/basket lance le workflow basket_video.yml (administrateur seul).
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoBasket, VIDEO_BASKET_MATCH, VIDEO_BASKET_JOUEUR } from './worker.js';

const CLE = 'x'.repeat(30);
function coffre() {
  const m = new Map();
  return { get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}
const req = (corps, entetes = { 'X-Cle': CLE }) => new Request('https://gamesetalgo.com/video/basket', {
  method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://gamesetalgo.com', ...entetes }, body: JSON.stringify(corps) });

test('851 : formats des identifiants', () => {
  for (const x of ['E2026_142', 'U2026_7', 'N2026_401937107']) assert.ok(VIDEO_BASKET_MATCH.test(x), x);
  for (const x of ['E2026', 'X2026_1', '../E2026_1', 'E2026_1;rm']) assert.ok(!VIDEO_BASKET_MATCH.test(x), x);
  for (const x of ['E:P003469', 'N:3157465']) assert.ok(VIDEO_BASKET_JOUEUR.test(x), x);
  for (const x of ['E:', 'P003469', 'E:a b', 'E:<x>']) assert.ok(!VIDEO_BASKET_JOUEUR.test(x), x);
});

test('851 : un match et un joueur lancent basket_video.yml, avec la langue', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  let r = await videoBasket(req({ type: 'match', id: 'E2026_142', langue: 'en' }), env);
  assert.equal(r.status, 202);
  assert.match(appels[0].u, /\/actions\/workflows\/basket_video\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { match: 'E2026_142', joueur: '', langue: 'en' } });
  r = await videoBasket(req({ type: 'joueur', id: 'E:P003469' }), env);
  assert.equal(r.status, 429);                                                // double clic : 20 s
  const env2 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  r = await videoBasket(req({ type: 'joueur', id: 'E:P003469', langue: 'zz' }), env2);
  assert.equal(r.status, 202);
  assert.deepEqual(appels[1].corps.inputs, { match: '', joueur: 'E:P003469', langue: 'fr' });
});

test('851 : refusé sans être administrateur, depuis une autre origine, ou avec un identifiant douteux', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await videoBasket(req({ type: 'match', id: 'E2026_1' }, {}), env)).status, 403);
  assert.equal((await videoBasket(req({ type: 'match', id: 'E2026_1' }, { 'X-Cle': CLE, Origin: 'https://exemple.com' }), env)).status, 403);
  assert.equal((await videoBasket(req({ type: 'match', id: 'E2026_1;x' }), env)).status, 400);
  assert.equal((await videoBasket(new Request('https://gamesetalgo.com/video/basket'), env)).status, 405);
  assert.equal((await videoBasket(req({ type: 'match', id: 'E2026_1' }), { CLE_PRIVEE: CLE })).status, 503);
  assert.equal(n, 0);
});
