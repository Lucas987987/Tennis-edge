// Paquet 554 — paiement par carte (Stripe Checkout) : prix fixé par le serveur, accès immédiat exigé, webhook signé,
// montant revérifié, facture et accès comme un virement, jamais deux fois ; sans secrets Stripe : pas de bouton carte.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { verifierSignature, carteActive } from './stripe.js';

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

test('554 : signature Stripe — bonne, mauvaise, trop vieille', async () => {
  const c = '{"a":1}';
  assert.equal(await verifierSignature(WH, await signe(c), c), true);
  assert.equal(await verifierSignature(WH, await signe(c, 'whsec_autre'), c), false);
  assert.equal(await verifierSignature(WH, await signe(c), c + ' '), false);
  assert.equal(await verifierSignature(WH, await signe(c, WH, Math.floor(Date.now() / 1000) - 600), c), false);
  assert.equal(await verifierSignature(WH, 'n_importe_quoi', c), false);
  assert.equal(carteActive({ STRIPE_SECRET_KEY: 'sk_live_x', STRIPE_WEBHOOK_SECRET: 'whsec_y' }), true);
  assert.equal(carteActive({ STRIPE_SECRET_KEY: 'sk_live_x' }), false);
});

test('554 : sans secrets Stripe, pas de carte', async () => {
  const { env, mails } = monde(false);
  const c = await client(env, mails);
  const moi = await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json();
  assert.equal(moi.carte, null);
  assert.equal((await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c }), env)).status, 503);
  assert.equal((await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', body: '{}' }), env)).status, 404);
});

test('554 : carte → session au prix du serveur → webhook signé → accès, facture, jamais deux fois', async () => {
  const { env, mails, sessions, C } = monde();
  env.FACTURE_VENDEUR = JSON.stringify({ nom: 'Lucas Test EI', adresse: '1 rue du Court\n50100 Cherbourg', siret: '123 456 789 00012' });
  const c = await client(env, mails);
  const moi = await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json();
  assert.deepEqual(moi.carte, { test: true });
  // les deux cases d'abord
  let r = await worker.fetch(post('/compte/api/carte', { formule: 'trimestre', montant: '0.01' }, { Cookie: c }), env);
  assert.equal((await r.json()).erreur, 'sans_renonciation');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  assert.equal((await worker.fetch(post('/compte/api/carte', { formule: 'jour' }, { Cookie: c }), env)).status, 400);
  r = await (await worker.fetch(post('/compte/api/carte', { formule: 'trimestre', montant: '0.01' }, { Cookie: c }), env)).json();
  assert.equal(r.ok, true);
  assert.match(r.url, /^https:\/\/checkout\.stripe\.com\//);
  const p = sessions.at(-1).p;
  assert.equal(sessions.at(-1).auth, 'Bearer sk_test_abc');
  assert.equal(p.get('mode'), 'payment');
  assert.equal(p.get('line_items[0][price_data][unit_amount]'), '2499');      // prix du serveur (608 : promo fondateurs), pas celui du navigateur
  assert.equal(p.get('line_items[0][price_data][currency]'), 'eur');
  assert.equal(p.get('customer_email'), 'c@exemple.fr');
  assert.equal(p.get('success_url'), SITE + '/?paiement=ok#plus');
  const meta = { compte: p.get('metadata[compte]'), formule: 'trimestre', montant: '24.99', fondateur: '1' };
  assert.equal(p.get('metadata[montant]'), '24.99');
  assert.equal(p.get('metadata[fondateur]'), '1');
  // webhook : signature fausse → refus ; montant différent → rien ouvert, alerte
  const wh = async (corps, sig) => worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': sig ?? await signe(corps) }, body: corps }), env);
  assert.equal((await wh(evenement('cs_test_1', meta, 2499), 't=1,v1=00')).status, 400);
  assert.equal((await (await wh(evenement('cs_test_9', meta, 100))).json()).erreur, 'incoherent');
  let m2 = await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json();
  assert.equal(m2.compte.abonne, false);
  // le bon paiement : accès, facture « carte bancaire », e-mail « Paiement bien reçu »
  const corps = evenement('cs_test_1', meta, 2499);
  assert.equal((await (await wh(corps)).json()).ouvert, true);
  m2 = (await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json()).compte;
  assert.equal(m2.abonne, true);
  assert.equal(m2.paye, true);
  assert.equal(m2.demande, null);
  assert.equal(m2.factures.length, 1);
  assert.equal(m2.promo_longue, true);                                         // 608 : promo fondateurs utilisée
  assert.ok(Date.parse(m2.jusqu_au) > Date.now() + 85 * 86400e3);
  const f = JSON.parse(C.m.get(`factures/${m2.factures[0]}.json`));
  assert.equal(f.paiement.moyen, 'carte bancaire (Stripe)');
  assert.equal(f.paiement.reference, 'pi_cs_test_1');
  assert.equal(f.total, 24.99);
  assert.match(mails.at(-1).htmlContent, /Paiement bien reçu/);
  // Stripe renvoie le même événement : rien de plus
  assert.equal((await (await wh(corps)).json()).deja, true);
  assert.equal((await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json()).compte.factures.length, 1);
  // un second achat juste après (autre session) : prolongé, pas refusé comme doublon
  assert.equal((await (await wh(evenement('cs_test_2', meta, 2499))).json()).ouvert, true);
  assert.equal((await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json()).compte.factures.length, 2);
});

test('554 : sans vendeur (avant le SIRET, mode test) — accès ouvert sans facture', async () => {
  const { env, mails, sessions } = monde();
  const c = await client(env, mails, 'd@exemple.fr');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  await worker.fetch(post('/compte/api/carte', { formule: 'semaine' }, { Cookie: c }), env);
  const p = sessions.at(-1).p, meta = { compte: p.get('metadata[compte]'), formule: 'semaine', montant: '5.99', fondateur: '0' };
  const corps = evenement('cs_test_x', meta, 599);
  const r = await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), env);
  assert.equal((await r.json()).ouvert, true);
  const m = (await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json()).compte;
  assert.equal(m.abonne, true);
  assert.equal(m.factures.length, 0);
});

test('555 : administration — état de Stripe et paiements par carte reçus', async () => {
  const { env, mails, sessions } = monde();
  const DEV = 'https://algo.tennis-edge.workers.dev';
  const adm = async () => (await worker.fetch(new Request(DEV + '/compte/admin/api/stripe', { headers: { 'X-Cle': CLE } }), env)).json();
  let o = await adm();
  assert.equal(o.etat, 'test');
  assert.equal(o.paiements.length, 0);
  assert.equal((await worker.fetch(new Request(SITE + '/compte/admin/api/stripe'), env)).status, 404);   // jamais sur le site public
  const c = await client(env, mails, 'e@exemple.fr');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c }), env);
  const p = sessions.at(-1).p, meta = { compte: p.get('metadata[compte]'), formule: 'mois', montant: p.get('metadata[montant]'), fondateur: p.get('metadata[fondateur]') };
  const cents = Math.round(Number(meta.montant) * 100), corps = evenement('cs_test_adm', meta, cents);
  await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), env);
  o = await adm();
  assert.equal(o.paiements.length, 1);
  assert.equal(o.paiements[0].email, 'e@exemple.fr');
  assert.equal(o.paiements[0].ok, true);
  assert.equal(o.paiements[0].test, true);
  assert.equal(o.paiements[0].formule, 'mois');
  assert.equal(o.paiements[0].montant, Number(meta.montant));
  assert.equal(o.mois.n, 0);                                                     // les tests ne comptent pas dans le réel
  delete env.STRIPE_WEBHOOK_SECRET;
  assert.equal((await adm()).etat, 'incomplet');
  delete env.STRIPE_SECRET_KEY;
  assert.equal((await adm()).etat, 'ferme');
});
