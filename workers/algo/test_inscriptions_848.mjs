// Paquet 848 — d'où viennent les inscriptions : l'origine est gardée au compte, montrée dans /compte/admin, jamais inventée.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { ORIGINE, listeComptes, pageAdmin } from './comptes.js';

const CLE = 'k'.repeat(32);
function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { body: m.get(k), text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; }, delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
const SITE = 'https://gamesetalgo.com';
const post = (chemin, corps) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE }, body: JSON.stringify(corps) });

test('848 : l\'origine valide est gardée, une origine farfelue est ignorée', async () => {
  const C = r2();
  globalThis.fetch = async () => new Response('{}', { status: 201 });
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' };
  assert.equal((await worker.fetch(post('/compte/api/inscription', { email: 'a@exemple.fr', mdp: 'motdepasse1', origine: 'google:match' }), env)).status, 200);
  assert.equal((await worker.fetch(post('/compte/api/inscription', { email: 'b@exemple.fr', mdp: 'motdepasse1', origine: '<script>:x' }), env)).status, 200);
  const L = await listeComptes(env);
  const o = Object.fromEntries(L.map((c) => [c.email, c.origine]));
  assert.deepEqual(o, { 'a@exemple.fr': 'google:match', 'b@exemple.fr': null });
  assert.ok(ORIGINE.test('x:basket') && ORIGINE.test('pages:basket') && !ORIGINE.test('x') && !ORIGINE.test('X:Basket'));
});

test('848 : la page d\'administration montre les inscriptions', () => {
  const h = pageAdmin();
  assert.match(h, /📈 Inscriptions/);
  assert.match(h, /function inscriptions\(T\)/);
  assert.match(h, /Par source/);
});
