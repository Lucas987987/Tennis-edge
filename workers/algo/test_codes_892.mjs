// Paquet 892 — un seul code par compte et par campagne (la note du code).
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';

const CLE = 'k'.repeat(40);
function r2() {
  const m = new Map(), v = new Map();
  return {
    m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }),
  };
}
function monde() {
  const C = r2();
  C.m.set('site/algo/site.json', '{"plein":true}');
  C.m.set('site/algo/donnees.json', '{"plein":true,"tout":1}');
  C.m.set('site/algo/site_libre.json', '{"libre":true}');
  C.m.set('site/algo/site_admin.json', '{"interne":true}');
  const mails = [];
  globalThis.fetch = async (u, o) => {
    if (String(u).startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    return new Response('x', { status: 404 });
  };
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' }, mails, C };
}
const SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev';
const post = (chemin, corps, h = {}, base = SITE) => new Request(base + chemin, { method: 'POST',
  headers: { 'Content-Type': 'application/json', Origin: base, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}, base = SITE) => new Request(base + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);

test('892 : un seul code par compte et par campagne', async () => {
  const { env, mails } = monde();
  const creer = async (note, nombre) => (await (await worker.fetch(post('/compte/admin/api/codes', { formule: 'offert', jours: 35, validite: 30, nombre, note },
    { 'X-Cle': CLE }, DEV), env)).json()).codes;
  const X = await creer('Offre X décembre', 3), P = await creer('perso', 1), S = await creer('', 2);
  await worker.fetch(post('/compte/api/inscription', { email: 'g@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails[0], 'verifier') }), env));
  const essai = async (code, ck = c) => (await worker.fetch(post('/compte/api/code', { code }, { Cookie: ck }), env)).json();
  assert.equal((await essai(X[0])).ok, true);
  let o = await essai(X[1]);
  assert.equal(o.ok, false);
  assert.equal(o.erreur, 'code_campagne');
  // la même note, autrement écrite, reste la même campagne
  const X2 = await creer('  offre x   DÉCEMBRE ', 1);
  assert.equal((await essai(X2[0])).erreur, 'code_campagne');
  // une autre campagne passe ; les codes sans note forment une campagne
  assert.equal((await essai(P[0])).ok, true);
  assert.equal((await essai(S[0])).ok, true);
  assert.equal((await essai(S[1])).erreur, 'code_campagne');
  // le code refusé reste libre pour un autre compte
  await worker.fetch(post('/compte/api/inscription', { email: 'h@exemple.fr', mdp: 'motdepasse1' }), env);
  const c2 = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails[mails.length - 1], 'verifier') }), env));
  assert.equal((await essai(X[1], c2)).ok, true);
  const l = await (await worker.fetch(get('/compte/admin/api/codes', { 'X-Cle': CLE }, DEV), env)).json();
  assert.equal(l.codes.filter((x) => x.utilise_par === 'g@exemple.fr').length, 3);
});
