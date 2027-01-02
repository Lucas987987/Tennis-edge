// Paquet 1268 (02/01/2027, Lucas : « fais tout ») : le hockey (NHL) préparé mais MASQUÉ — /hockey et /hockey.json servis
// à l'administrateur seul tant que HOCKEY_EN_LIGNE est faux (aperçu privé), puis Plus / libre une fois lancé.
// À lancer avec : node workers/algo/test_hockey_1268.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, hockey, HOCKEY_EN_LIGNE, HOCKEY_ROUTES } from './worker.js';

const SITE = 'https://gamesetalgo.com';
const K = 'k'.repeat(40);
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: K, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const admin = (p) => new Request(SITE + p, { headers: { 'X-Cle': K } });
const visiteur = (p) => new Request(SITE + p);
const OBJ = { 'site/algo/hockey.html': '<!DOCTYPE html><title>NHL</title>', 'prive/hockey/apercu.json': '{"matchs":[{"id":1}],"apercu":1}',
  'site/algo/hockey_plus.json': '{"matchs":[{"id":1,"p":{}}]}', 'site/algo/hockey_libre.json': '{"matchs":[{"id":1,"verrou":true}]}' };

test('1268 : masqué par défaut', () => {
  assert.equal(HOCKEY_EN_LIGNE, false);
  assert.deepEqual([...HOCKEY_ROUTES], ['/hockey', '/hockey.html', '/hockey.json']);
});

test('1268 : un visiteur ne voit rien (404), ni la page ni les données', async () => {
  for (const p of HOCKEY_ROUTES) {
    const r = await publique(visiteur(p), p, env(OBJ));
    assert.equal(r.status, 404, p);
    assert.equal(await r.text(), 'Page introuvable.');
  }
});

test("1268 : l'administrateur voit la page (hors Google) et l'aperçu privé", async () => {
  const E = env(OBJ);
  const r = await publique(admin('/hockey'), '/hockey', E);
  assert.equal(r.status, 200);
  assert.match(r.headers.get('Content-Type'), /text\/html/);
  assert.equal(r.headers.get('X-Robots-Tag'), 'noindex, nofollow');
  assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
  assert.ok(r.headers.get('Content-Security-Policy'));
  const j = await publique(admin('/hockey.json'), '/hockey.json', E);
  assert.equal(j.status, 200);
  assert.equal(j.headers.get('X-Hockey'), 'apercu');
  assert.deepEqual(JSON.parse(await j.text()), { matchs: [{ id: 1 }], apercu: 1 });
});

test('1268 : aperçu pas encore écrit → un document vide, pas une erreur', async () => {
  const j = await publique(admin('/hockey.json'), '/hockey.json', env());
  assert.equal(j.status, 200);
  assert.deepEqual(JSON.parse(await j.text()), { matchs: [], joues: [], bilan: {} });
});

test('1268 : une fois lancé, Plus → complet, les autres → version libre', async () => {
  const E = env(OBJ);
  const a = await hockey(admin('/hockey.json'), '/hockey.json', E, true);
  assert.equal(a.headers.get('X-Acces'), 'plus');
  assert.equal(a.headers.get('X-Hockey'), null);
  assert.deepEqual(JSON.parse(await a.text()), { matchs: [{ id: 1, p: {} }] });
  const v = await hockey(visiteur('/hockey.json'), '/hockey.json', E, true);
  assert.equal(v.status, 200);
  assert.equal(v.headers.get('X-Acces'), 'libre');
  assert.deepEqual(JSON.parse(await v.text()), { matchs: [{ id: 1, verrou: true }] });
  const pg = await hockey(visiteur('/hockey'), '/hockey', E, true);
  assert.equal(pg.status, 200);
  assert.equal(pg.headers.get('X-Robots-Tag'), null);
});
