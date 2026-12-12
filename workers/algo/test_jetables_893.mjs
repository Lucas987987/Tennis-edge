// Paquet 893 — pas d'inscription avec une adresse e-mail jetable ; un filleul à adresse jetable ne rapporte rien.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { jetable } from './comptes.js';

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

test('893 : adresses jetables', async () => {
  assert.equal(jetable('a@yopmail.com'), true);
  assert.equal(jetable('a@YOPMAIL.FR'), true);
  assert.equal(jetable('a@x.mailinator.com'), true);          // sous-domaine
  for (const d of ['gamelug.com', 'epaiy.com', 'lazago.com', 'linuzer.com']) assert.equal(jetable('a@' + d), true);   // vus dans les comptes (12/12)
  assert.equal(jetable('a@gmail.com'), false);
  assert.equal(jetable('a@notyopmail.com'), false);           // pas un simple suffixe de texte
  assert.equal(jetable('a@orange.fr'), false);
  const { env } = monde();
  const r = await worker.fetch(post('/compte/api/inscription', { email: 'faux@yopmail.com', mdp: 'motdepasse1' }), env);
  assert.equal(r.status, 400);
  assert.equal((await r.json()).erreur, 'email_jetable');
  const ok = await (await worker.fetch(post('/compte/api/inscription', { email: 'vrai@exemple.fr', mdp: 'motdepasse1' }), env)).json();
  assert.notEqual(ok.erreur, 'email_jetable');
});
