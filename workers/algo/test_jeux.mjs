// Paquet 568 — jeux d'Algo : classement du jour (meilleur score d'un compte confirmé, pseudo de l'Arena), plafonds,
// une seule écriture toutes les 3 s, pages et données servies par le site.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { PUBLICS } from './worker.js';
import { vue, JEUX, cleJour, ECART_MS, apiJeux } from './jeux.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; }, delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
function monde() {
  const C = r2(), mails = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) return new Response('{"ok":true}', { status: 200 });
    return new Response('x', { status: 404 });
  };
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' }, mails, C };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
async function compte(env, mails, email) {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), env);
  return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
}

test('568 : vue du classement (rangs, égalités, « mieux que »)', () => {
  const d = { scores: { a: { p: 'Ana', s: 12, le: '1' }, b: { p: 'Bo', s: 9, le: '2' }, c: { p: 'Cy', s: 12, le: '3' }, e: { p: 'Ed', s: 3, le: '4' } } };
  const v = vue(d, 'b');
  assert.deepEqual(v.top.map((x) => [x.rang, x.pseudo]), [[1, 'Ana'], [1, 'Cy'], [3, 'Bo'], [4, 'Ed']]);
  assert.deepEqual(v.moi, { rang: 3, score: 9, pseudo: 'Bo', mieux_que: 33 });
  assert.equal(vue(null, null).joueurs, 0);
});

test('789 : jeux retirés — l\'API répond 410, les pages renvoient vers l\'accueil', async () => {
  const { env } = monde();
  let r = await worker.fetch(get('/jeux/api/classement?jeu=pom'), env);
  assert.equal(r.status, 410);
  r = await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: 5 }), env);
  assert.equal(r.status, 410);
  for (const [c, cible] of [['/jeux', '/'], ['/plus-ou-moins', '/'], ['/algo-smash', '/'], ['/en/jeux', '/?lang=en'], ['/en/algo-smash', '/?lang=en']]) {
    r = await worker.fetch(get(c, { Accept: 'text/html' }), env);
    assert.equal(r.status, 301, c); assert.equal(r.headers.get('Location'), cible, c);
  }
  assert.equal((await worker.fetch(get('/jeu_stats.json'), env)).status, 410);
});

test('789 : pages des jeux plus servies par le site', () => {
  for (const c of ['/jeux', '/en/jeux', '/plus-ou-moins', '/en/plus-ou-moins', '/algo-smash', '/en/algo-smash', '/jeu_stats.json']) assert.ok(!PUBLICS[c], c);
  assert.equal(typeof apiJeux, 'function');                    // le module reste (classements passés), plus branché
});
