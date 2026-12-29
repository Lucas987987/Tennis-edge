// Paquets 1157 et 1158 — le pass Open d'Australie : 4,99 € par carte, vendu du 29/12/2026 au 31/01/2027 (heure de Paris), tout Plus jusqu'au
// 01/02/2027 23:59 (Paris), jamais renouvelé, refusé à un accès payé en cours. Horloge FIXÉE.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { PASS_OPEN, passOuvert, FORMULES } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', WH = 'whsec_essai';
function r2() {
  const m = new Map(), v = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
function monde(stripe = true) {
  const C = r2(), mails = [], sessions = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u === 'https://api.stripe.com/v1/checkout/sessions') {
      const p = new URLSearchParams(o.body); sessions.push({ p, auth: o.headers.Authorization });
      return new Response(JSON.stringify({ id: 'cs_test_' + sessions.length, url: 'https://checkout.stripe.com/c/pay/cs_test_' + sessions.length }), { status: 200 });
    }
    if (u.startsWith('https://api.telegram.org/')) return new Response('{"ok":true}', { status: 200 });
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' };
  if (stripe) Object.assign(env, { STRIPE_SECRET_KEY: 'sk_test_abc', STRIPE_WEBHOOK_SECRET: WH });
  return { env, mails, sessions, C };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
async function signe(corps, secret = WH, t = Math.floor(Date.now() / 1000)) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const s = [...new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(`${t}.${corps}`)))].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `t=${t},v1=${s}`;
}
const evenement = (id, meta, montant, extra = {}) => JSON.stringify({ id: 'evt_' + id, type: 'checkout.session.completed',
  data: { object: { id, payment_status: 'paid', currency: 'eur', amount_total: montant, metadata: meta, payment_intent: 'pi_' + id, livemode: false, ...extra } } });
async function client(env, mails, email = 'c@exemple.fr') {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), env);
  return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
}


const vrai = Date.now;
let T = Date.parse('2027-01-15T10:00:00Z');
test.before(() => { Date.now = () => T; });
test.after(() => { Date.now = vrai; });

test('1157 : fenêtre de vente et réglages', () => {
  assert.equal(PASS_OPEN.prix, 4.99);
  assert.equal(passOuvert(Date.parse('2026-12-28T22:59:59Z')), false);
  assert.equal(passOuvert(Date.parse('2026-12-29T10:00:00Z')), true);            // 1158 : en vente dès le 29/12/2026
  assert.equal(passOuvert(Date.parse('2027-01-31T22:59:59Z')), true);            // 31/01 23:59 à Paris
  assert.equal(passOuvert(Date.parse('2027-01-31T23:00:00Z')), false);
  assert.ok('pass_open' in FORMULES);
});

test('1157 : pass → session à 4,99 € sans renouvellement → webhook → Plus jusqu’au 01/02 23:59 (Paris)', async () => {
  T = Date.parse('2027-01-15T10:00:00Z');
  const { env, mails, sessions, C } = monde();
  env.FACTURE_VENDEUR = JSON.stringify({ nom: 'Lucas Test EI', adresse: '1 rue du Court\n50100 Cherbourg', siret: '123 456 789 00012' });
  const c = await client(env, mails);
  const moi = await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json();
  assert.deepEqual(moi.pass_open, { prix: 4.99, fin: '2027-02-01T22:59:59Z' });
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  const r = await (await worker.fetch(post('/compte/api/carte', { formule: 'pass_open', renouveler: true, montant: '0.01' }, { Cookie: c }), env)).json();
  assert.equal(r.ok, true, JSON.stringify(r));
  const p = sessions.at(-1).p;
  assert.equal(p.get('mode'), 'payment', 'jamais d’abonnement pour le pass');
  assert.equal(p.get('line_items[0][price_data][unit_amount]'), '499');
  assert.equal(p.get('metadata[formule]'), 'pass_open');
  assert.match(p.get('line_items[0][price_data][product_data][name]'), /pass Open d’Australie 2027/);
  const id = 'cs_test_pass', corps = evenement(id, Object.fromEntries([...p.entries()].filter(([k]) => k.startsWith('metadata[')).map(([k, v]) => [k.slice(9, -1), v])), 499);
  const w = await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), env);
  assert.equal(w.status, 200);
  const compte = JSON.parse([...C.m.entries()].find(([k, v]) => k.startsWith('comptes/u/') && v.includes('c@exemple.fr'))[1]);
  assert.equal(compte.acces.formule, 'pass_open');
  assert.equal(compte.acces.jusqu_au, '2027-02-01T22:59:59.000Z');
  assert.equal(compte.acces.paye, true);
  assert.ok(mails.some((m) => /facture/i.test(m.subject || '')), 'facture envoyée');
  // un accès payé en cours : plus de pass
  const r2 = await (await worker.fetch(post('/compte/api/carte', { formule: 'pass_open' }, { Cookie: c }), env)).json();
  assert.equal(r2.erreur, 'deja_plus');
});

test('1157 : hors de la fenêtre de vente, refus ; montant faux, rien d’ouvert', async () => {
  T = Date.parse('2027-02-02T10:00:00Z');
  const { env, mails, C } = monde();
  const c = await client(env, mails, 'd@exemple.fr');
  const moi = await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json();
  assert.equal(moi.pass_open, null);
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  assert.equal((await (await worker.fetch(post('/compte/api/carte', { formule: 'pass_open' }, { Cookie: c }), env)).json()).erreur, 'pass_ferme');
  T = Date.parse('2027-01-20T10:00:00Z');
  const compte = JSON.parse([...C.m.entries()].find(([k, v]) => k.startsWith('comptes/u/') && v.includes('d@exemple.fr'))[1]);
  const corps = evenement('cs_faux', { compte: compte.id, formule: 'pass_open', montant: '0.99' }, 99);
  await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), env);
  const apres = JSON.parse(C.m.get(`comptes/u/${compte.id}.json`));
  assert.notEqual((apres.acces || {}).formule, 'pass_open');
});

test('1157 : la page propose le pass par carte, jamais renouvelé', async () => {
  const fs = await import('node:fs/promises');
  const h = await fs.readFile(new URL('../../algo/index.html', import.meta.url), 'utf8');
  assert.ok(h.includes("value=\"pass_open\"") && h.includes("f !== 'pass_open' && !!(document.getElementById('ab-auto')"));
  assert.ok(h.includes("Pass Open d'Australie 2027 : 4,99 €") && h.includes('Australian Open 2027 pass: €4.99'));
});
