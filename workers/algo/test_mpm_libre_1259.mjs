// Paquet 1259 (01/01/2027, Lucas : « il faut qu'on décolle ») : /bc/mpm_tennis_libre.json, la vitrine de 📈 Match par
// match (les deux matchs offerts du jour et leurs joueurs), servie à TOUS, sans compte, cache court ; /bc/mpm_tennis.json
// garde son contrôle Plus.
// À lancer avec : node workers/algo/test_mpm_libre_1259.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, MPM_TENNIS, MPM_TENNIS_LIBRE, BILAN_COTES } from './worker.js';

const SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: 'k'.repeat(40), COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const LIB = { libre: 1, matchs: { u1: { k: ['a', 'b'] } }, joueurs: { a: [], b: [] } };

test('1259 : la vitrine servie à tous, sans compte, cache court', async () => {
  assert.equal(MPM_TENNIS_LIBRE, '/bc/mpm_tennis_libre.json');
  assert.equal(BILAN_COTES.test(MPM_TENNIS_LIBRE), false);
  const E = env({ 'prive/site/bilan_cotes/mpm_tennis_libre.json': JSON.stringify(LIB), 'prive/site/bilan_cotes/mpm_tennis.json': '{"matchs":{}}' });
  const r = await publique(new Request(SITE + MPM_TENNIS_LIBRE), MPM_TENNIS_LIBRE, E);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Cache-Control'), 'public, max-age=120');
  assert.deepEqual(JSON.parse(await r.text()), LIB);
  const p = await publique(new Request(SITE + MPM_TENNIS), MPM_TENNIS, E);   // le fichier complet : toujours l'accès Plus
  assert.equal(p.status, 403);
});

test('1259 : fichier pas encore écrit → une vitrine vide, pas une erreur', async () => {
  const r = await publique(new Request(SITE + MPM_TENNIS_LIBRE), MPM_TENNIS_LIBRE, env());
  assert.equal(r.status, 200);
  assert.deepEqual(JSON.parse(await r.text()), { libre: 1, matchs: {}, joueurs: {} });
});
