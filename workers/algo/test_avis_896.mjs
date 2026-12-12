// Paquet 896 — question de fin d'accès Plus ; jours de visite des comptes.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { noterVisite, avisDemande } from './comptes.js';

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

test('896 : jours de visite, une fois par jour', () => {
  const u = {};
  assert.equal(noterVisite(u, Date.UTC(2026, 11, 12, 9)), true);
  assert.equal(noterVisite(u, Date.UTC(2026, 11, 12, 22)), false);
  assert.equal(noterVisite(u, Date.UTC(2026, 11, 13, 1)), true);
  assert.deepEqual(u.jours_vus, ['2026-12-12', '2026-12-13']);
  assert.equal(u.jours_total, 2);
  for (let k = 0; k < 120; k++) noterVisite(u, Date.UTC(2027, 0, 1) + k * 86400e3);
  assert.equal(u.jours_vus.length, 90);
  assert.equal(u.jours_total, 122);
});

test('896 : la question seulement après un accès Plus terminé, une seule réponse', async () => {
  const t0 = Date.UTC(2026, 11, 12);
  assert.equal(avisDemande({ verifie: true, acces: { formule: 'offert', jusqu_au: '2026-12-10T00:00:00Z' } }, t0), true);
  assert.equal(avisDemande({ verifie: true, acces: { formule: 'offert', jusqu_au: '2026-12-20T00:00:00Z' } }, t0), false);   // encore Plus
  assert.equal(avisDemande({ verifie: true }, t0), false);                                                                  // jamais eu Plus
  assert.equal(avisDemande({ verifie: true, acces: { jusqu_au: '2026-12-10T00:00:00Z' }, avis_plus: { choix: 'prix' } }, t0), false);
  const { env, mails } = monde();
  await worker.fetch(post('/compte/api/inscription', { email: 'av@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails[0], 'verifier') }), env));
  // /moi note la visite
  const moi = await (await worker.fetch(new Request('https://gamesetalgo.com/compte/api/moi', { headers: { Cookie: c } }), env)).json();
  assert.equal(moi.compte.jours_total, 1);
  assert.equal(moi.compte.actifs_30j, 1);
  const r = (x) => worker.fetch(post('/compte/api/avis', x, { Cookie: c }), env).then((y) => y.json());
  assert.equal((await r({ choix: 'nimporte' })).erreur, 'requete');
  const o = await r({ choix: 'prix', texte: 'un peu cher\u0007 pour moi ' + 'x'.repeat(400) });
  assert.equal(o.ok, true);
  assert.equal(o.compte.avis_plus.choix, 'prix');
  assert.equal(o.compte.avis_plus.texte.length, 300);
  assert.ok(!/\u0007/.test(o.compte.avis_plus.texte));
  assert.equal(o.compte.avis_demande, false);
  assert.equal((await r({ choix: 'valeur' })).compte.avis_plus.choix, 'prix');   // une seule réponse
  assert.equal((await worker.fetch(post('/compte/api/avis', { choix: 'prix' }), env)).status, 401);
  const l = await (await worker.fetch(get('/compte/admin/api/liste', { 'X-Cle': CLE }, DEV), env)).json();
  const x = l.comptes.find((y) => y.email === 'av@exemple.fr');
  assert.equal(x.avis_plus.choix, 'prix');
  assert.equal(x.jours_total, 1);
});
