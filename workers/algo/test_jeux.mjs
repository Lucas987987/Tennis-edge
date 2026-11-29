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

test('568 : jouer — sans compte on lit le classement, avec un compte confirmé on y entre (meilleur score gardé)', async () => {
  const { env, mails, C } = monde();
  let r = await (await worker.fetch(get('/jeux/api/classement?jeu=pom'), env)).json();
  assert.equal(r.ok, true); assert.equal(r.connecte, false); assert.equal(r.joueurs, 0);
  assert.equal((await worker.fetch(get('/jeux/api/classement?jeu=inconnu'), env)).status, 400);
  assert.equal((await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: 5 }), env)).status, 401);
  const c = await compte(env, mails, 'j@exemple.fr');
  for (const [s, code] of [[-1, 400], [1.5, 400], [JEUX.pom.max + 1, 400], ['7', 400]])
    assert.equal((await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: s }, { Cookie: c }), env)).status, code, String(s));
  assert.equal((await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: 5 }, { Cookie: c, Origin: 'https://ailleurs.example' }), env)).status, 403);
  r = await (await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: 9 }, { Cookie: c }), env)).json();
  assert.equal(r.record, true); assert.equal(r.moi.score, 9); assert.match(r.moi.pseudo, /^Joueur /);
  assert.equal((await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: 12 }, { Cookie: c }), env)).status, 429);   // 3 s entre deux scores
  const jour = r.jour, k = cleJour('pom', jour), d = JSON.parse(C.m.get(k));
  for (const x of Object.values(d.scores)) x.t -= ECART_MS + 1;
  C.m.set(k, JSON.stringify(d));
  r = await (await worker.fetch(post('/jeux/api/score', { jeu: 'pom', score: 4 }, { Cookie: c }), env)).json();
  assert.equal(r.record, false); assert.equal(r.moi.score, 9);                                     // le meilleur reste
  const c2 = await compte(env, mails, 'k@exemple.fr');
  r = await (await worker.fetch(post('/jeux/api/score', { jeu: 'smash', score: 40 }, { Cookie: c2 }), env)).json();
  assert.equal(r.ok, true); assert.equal(r.moi.rang, 1);
  r = await (await worker.fetch(get('/jeux/api/classement?jeu=pom', { Cookie: c2 }), env)).json();
  assert.equal(r.joueurs, 1); assert.equal(r.moi, null); assert.equal(r.top[0].score, 9);
  assert.ok(!JSON.stringify(r).includes('@'));                                                     // jamais d'adresse e-mail
});

test('568 : pages des jeux et joueurs du jeu servis par le site', () => {
  for (const c of ['/jeux', '/en/jeux', '/plus-ou-moins', '/en/plus-ou-moins', '/algo-smash', '/en/algo-smash']) assert.ok(PUBLICS[c], c);
  assert.equal(PUBLICS['/jeu_stats.json'], 'jeu_stats.json');
  assert.equal(typeof apiJeux, 'function');
});
