// Paquet 1066 (17/12/2026, Lucas : « construire pour de bon, réservé à l'accès Plus, la carte tennis 📈 Match par
// match ») : /bc/mpm_tennis.json (scripts/mpm_tennis.py → coffre prive/site/bilan_cotes/mpm_tennis.json) est servi
// EXACTEMENT comme /bc/direct.json : 403 {"plus":false} sans accès Plus (sans compte ou compte gratuit), le fichier avec
// l'accès Plus, jamais en cache. La règle BILAN_COTES et /bc/direct.json ne changent pas.
// À lancer avec : node workers/algo/test_mpm_tennis_1066.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, MPM_TENNIS, BILAN_COTES, BC_MDJ } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const MPM = { paquet: 1066, genere_le: '2026-12-17T12:00+00:00', n_niveau: 100, stats: ['jm', 'jg', 'ac', 'df', 'br', 'st'],
  matchs: { 'u1': { k: ['a', 'b'], bo: 3, surf: 'd', salle: 1, r: [61, 48], e: [1700, 1750], p: { ac: [[3.9, [0, [90, 70, 45, 20], 0]], [2.1, null]] }, h: [[], []] } },
  joueurs: { a: [['2026-12-12', 'Font', 88, 1640, 'd', 1, 18, 12, 3, 2, 4, 2]], b: [] } };
const DIRECT = { matchs: { 'a|b': { d: '2026-12-18T10:30Z', j: [] } } };
const O = { 'prive/site/bilan_cotes/mpm_tennis.json': JSON.stringify(MPM), 'prive/site/bilan_cotes/direct.json': JSON.stringify(DIRECT) };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('1066 : une adresse à part, que la règle BILAN_COTES ne prend pas', () => {
  assert.equal(MPM_TENNIS, '/bc/mpm_tennis.json');
  assert.equal(BILAN_COTES.test(MPM_TENNIS), false);
  assert.ok(BILAN_COTES.test('/bc/direct.json') && BC_MDJ === '/bc/mdj.json');
});

test('1066 : accès Plus refusé sans Plus (sans compte, compte gratuit), comme /bc/direct.json', async () => {
  const E = env(O);
  const cg = await compte(E, 'b'.repeat(64), false);
  for (const h of [{}, { Cookie: cg }]) {
    for (const chemin of [MPM_TENNIS, '/bc/direct.json']) {
      const r = await publique(new Request(SITE + chemin, { headers: h }), chemin, E);
      assert.equal(r.status, 403, chemin);
      assert.equal(await r.text(), '{"plus":false}');
      assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
      assert.equal(r.headers.get('Vary'), 'Cookie');
    }
  }
  const hd = await publique(new Request(SITE + MPM_TENNIS, { method: 'HEAD' }), MPM_TENNIS, E);
  assert.equal(hd.status, 403);
});

test('1066 : servi avec un compte Plus, jamais en cache ; 404 tant que le fichier manque', async () => {
  const E = env(O);
  const cp = await compte(E, 'a'.repeat(64), true);
  const p = await publique(new Request(SITE + MPM_TENNIS, { headers: { Cookie: cp } }), MPM_TENNIS, E);
  assert.equal(p.status, 200);
  assert.equal(p.headers.get('Cache-Control'), 'private, no-store');
  assert.equal(p.headers.get('Vary'), 'Cookie');
  assert.match(p.headers.get('Content-Type'), /application\/json/);
  assert.deepEqual(JSON.parse(await p.text()), MPM);
  const d = await publique(new Request(SITE + '/bc/direct.json', { headers: { Cookie: cp } }), '/bc/direct.json', E);
  assert.equal(d.status, 200);                                  // /bc/direct.json : inchangé
  assert.deepEqual(JSON.parse(await d.text()), DIRECT);
  const E2 = env(), cp2 = await compte(E2, 'c'.repeat(64), true);
  const v = await publique(new Request(SITE + MPM_TENNIS, { headers: { Cookie: cp2 } }), MPM_TENNIS, E2);
  assert.equal(v.status, 404);
  assert.equal(await v.text(), '{}');
});
